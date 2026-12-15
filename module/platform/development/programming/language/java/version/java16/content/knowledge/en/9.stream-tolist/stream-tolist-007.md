# Comparing `Stream.toList()` and `Collectors.toUnmodifiableList()` on Null Handling

`Stream.toList()` and `Collectors.toUnmodifiableList()` both produce unmodifiable lists, but their policies regarding `null` elements differ. `Stream.toList()` retains the elements emitted by the stream, including `null`. `Collectors.toUnmodifiableList()` rejects `null` and throws `NullPointerException` if the collector receives it.

That difference determines which API fits your data. If `null` is a value that needs to be kept, use `Stream.toList()`. If `null` violates the data contract and must be rejected immediately upon collecting, use `Collectors.toUnmodifiableList()`. Neither allows modifying the list structure after creation.

## 1. Two APIs with the same unmodifiability but different null policies

Example with a stream emitting a null element:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> withNull = Stream.of("An", null, "Chi").toList();
System.out.println(withNull); // [An, null, Chi]

List<String> withoutNull = Stream.of("An", null, "Chi")
    .collect(Collectors.toUnmodifiableList());
// Throws NullPointerException when the collector receives null
```

Both pipelines share the same data source. The first pipeline completes and keeps null in the result. The second pipeline fails because the collector has a contract that rejects null.

| Criterion | `stream.toList()` | `stream.collect(Collectors.toUnmodifiableList())` |
| --- | --- | --- |
| Available since | Java 16 | Java 10 |
| Result | Unmodifiable `List<T>` | Unmodifiable `List<T>` |
| `null` elements | Retained in the result | Rejected; throws `NullPointerException` |
| Mutators like `add`, `set`, `remove` | Throws `UnsupportedOperationException` | Throws `UnsupportedOperationException` |
| Encounter order | Preserved if the stream has an encounter order | Accumulates in encounter order if the stream is ordered |
| Expressed intent | Collect stream elements into an unmodifiable list | Collect an unmodifiable list and enforce no nulls |

Key point to remember: *unmodifiable* is about list mutability; null policy is a separate property. You cannot infer that an unmodifiable list must necessarily reject null.

## 2. `Stream.toList()` retains null in the result

`Stream.toList()` collects the elements emitted by the pipeline. If the stream emits a null element, that element remains present in the list:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> values = Stream.of("Java", null, "Stream").toList();

System.out.println(values.size()); // 3
System.out.println(values.get(1) == null); // true
System.out.println(values); // [Java, null, Stream]
```

This list is unmodifiable. You can read the null element, check `value == null`, iterate over the list, or create a new stream from the list. Operations that modify structure—such as `add`, `remove`, `set`, and `clear`—still throw `UnsupportedOperationException`:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> values = Stream.of("Java", null, "Stream").toList();
values.add("API"); // UnsupportedOperationException
```

If you need a stream with exactly one null element, specify the type explicitly:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> oneNull = Stream.of((String) null).toList();
System.out.println(oneNull); // [null]
```

This differs from an empty stream:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> empty = Stream.<String>empty().toList();
System.out.println(empty); // []
```

An empty stream emits no elements; a stream of a single null element emits one element whose value is null.

## 3. `Collectors.toUnmodifiableList()` rejects null

The contract of `Collectors.toUnmodifiableList()` states that the collector does not accept null values. When a null element is passed to the collector, collection throws `NullPointerException`:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Bình")
    .collect(Collectors.toUnmodifiableList());
// NullPointerException
```

This is a suitable choice when the resulting list must, by contract, contain non-null values. The collector both collects the data and enforces the API-defined null policy.

Do not treat this exception as a substitute for data validation at system boundaries. If you need a specific error message, logging of invalid records, or handling per business rules, validate before calling the collector.

## 4. Distinguishing collector errors from pipeline errors

`NullPointerException` can arise in several places. You need to determine whether null was rejected by the collector or misused in an intermediate operation.

**Case where the collector rejects null:**

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> values = Stream.of("An", null, "Chi")
    .collect(Collectors.toUnmodifiableList());
// NullPointerException when the collector receives the null element
```

**Case where a mapper dereferences null before the collector receives the element:**

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> normalized = Stream.of(" An ", null, " Chi ")
    .map(String::trim)
    .collect(Collectors.toUnmodifiableList());
// NullPointerException when String::trim is called on null
```

In the second example, the exception occurs inside the `String::trim` mapping function. The collector never receives a null value from the mapper. Switching the terminal operation to `toList()` will not fix this error either, because the mapper still attempts to call `trim()` on null.

If you want to skip null before calling methods on elements, filter them out beforehand:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> normalized = Stream.of(" An ", null, " Chi ")
    .filter(Objects::nonNull)
    .map(String::trim)
    .collect(Collectors.toUnmodifiableList());

System.out.println(normalized); // [An, Chi]
```

## 5. Processing data before using a null-rejecting collector

When business logic does not allow null, you can choose how to handle it based on requirements.

**Filter out null elements:** suitable when null can be ignored without distorting the meaning of the result.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Bình", null, "Chi")
    .filter(Objects::nonNull)
    .collect(Collectors.toUnmodifiableList());

System.out.println(names); // [An, Bình, Chi]
```

**Reject null with a clear message:** suitable when null is invalid data and must raise an error at a validation step.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Bình")
    .map(name -> Objects.requireNonNull(name, "Name must not be null"))
    .collect(Collectors.toUnmodifiableList());
```

Here `Objects.requireNonNull` throws an exception with the specified message before the collector receives the element. If there is no null, the collector proceeds to build the unmodifiable list.

**Transform null into a domain value:** suitable when you need to preserve element count and positions without letting null appear in the result.

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> displayNames = Stream.of("An", null, "Chi")
    .map(name -> name == null ? "(not entered)" : name)
    .collect(Collectors.toUnmodifiableList());

System.out.println(displayNames); // [An, (not entered), Chi]
```

Do not choose filtering merely to silence collector errors if null represents a state that must be preserved. Policy must come from the meaning of the data.

## 6. If you need to keep null yet still want a mutable collection

`Stream.toList()` keeps null but returns an unmodifiable list. If you need both to keep null and to add, remove, or replace elements, specify a mutable collection:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> editable = Stream.of("An", null, "Chi")
    .collect(Collectors.toCollection(ArrayList::new));

editable.add("Dung"); // Valid
editable.set(1, "Bình"); // Valid
System.out.println(editable); // [An, Bình, Chi, Dung]
```

`Collectors.toCollection(ArrayList::new)` makes both requirements clear: the resulting collection is a mutable `ArrayList`, and `ArrayList` accepts null. `Collectors.toList()` does not guarantee mutability or implementation class, so do not use it just because a current JDK happens to return `ArrayList`.

## 7. Choosing an API based on the data contract

| Requirement | Appropriate collection approach | Result |
| --- | --- | --- |
| Keep null, read-only list | `stream.toList()` | Unmodifiable, keeps null. |
| Reject null, read-only list | `collect(Collectors.toUnmodifiableList())` | Unmodifiable, throws NPE on null. |
| Drop null, read-only list | `filter(Objects::nonNull).toList()` | Unmodifiable, no nulls remaining. |
| Fail on null with specific message | `map(value -> Objects.requireNonNull(value, "Name must not be null")).collect(Collectors.toUnmodifiableList())` | Throws NPE at validation step if null is encountered. |
| Keep null and need to modify list | `collect(Collectors.toCollection(ArrayList::new))` | Mutable `ArrayList`, allows null. |
| Disallow null and need to modify list | Validate/filter first then `collect(Collectors.toCollection(ArrayList::new))` | Mutable `ArrayList`, data sanitized per chosen policy. |

When designing APIs, document both separate properties in method documentation: whether the returned list is modifiable and whether null elements are allowed. The return type `List<T>` does not express these two aspects completely.

## 8. Key takeaways

- `Stream.toList()` has been available since Java 16, returns an unmodifiable list, and keeps null if the stream emits null.
- `Collectors.toUnmodifiableList()` has been available since Java 10, returns an unmodifiable list, yet rejects null with `NullPointerException`.
- Both throw `UnsupportedOperationException` when mutators are called on the resulting list.
- NPE can occur inside a mapper before the collector receives data; distinguish the cause from the stack trace.
- Filter null when business logic permits dropping elements; use `requireNonNull` when null violates the contract.
- If mutability and null allowance are needed, specify `ArrayList` via `Collectors.toCollection(ArrayList::new)`.

Choose the API based on both null policy and mutability requirements. `Stream.toList()` fits when you want to preserve stream elements in an unmodifiable list; `Collectors.toUnmodifiableList()` fits when null must be rejected right in the collection step.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toUnmodifiableList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList())
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
