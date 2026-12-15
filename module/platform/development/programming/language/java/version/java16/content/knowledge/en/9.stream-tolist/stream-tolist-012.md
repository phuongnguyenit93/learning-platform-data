# Do Not Depend on a Specific Implementation Class of the Resulting List

`Stream.toList()` returns an unmodifiable `List<T>`. The API contract does not promise that the resulting object is an `ArrayList`, `LinkedList`, or any particular implementation class. Therefore, use the result through the `List` interface and rely only on behaviors guaranteed by the Java API.

If the program genuinely needs a concrete implementation—such as a mutable `ArrayList` for frequent additions, removals, or indexed access—request that collection type right at collection time using `Collectors.toCollection(ArrayList::new)`. Do not cast the result of `toList()` or inspect internal class names to control logic.

## 1. The public contract is `List<T>`, not `ArrayList<T>`

The signature of `Stream.toList()` is:

```java
default List<T> toList()
```

The public return type is `List<T>`. The Javadoc specifies that the resulting list is unmodifiable, but does not specify an implementation class. This allows the JDK to choose an internal representation suited to the pipeline, data source, and optimizations of each version.

Example:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .toList();

System.out.println(names);       // [An, Bình, Chi]
System.out.println(names.get(0)); // An
System.out.println(names.size()); // 3
```

This code only uses operations provided by the `List` interface. This is a stable usage pattern because the program depends on the public contract rather than implementation details of a particular JDK.

Do not infer that because one current JDK version returns a certain internal class, every Java version or every Stream implementation must return that same class.

## 2. Do not cast the result to `ArrayList`

The following code is unsafe:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

ArrayList<String> editableNames = (ArrayList<String>) names;
// May throw ClassCastException at runtime
```

The compiler allows casting from `List<String>` to `ArrayList<String>` because the two types have a compatible inheritance/interface relationship for a runtime check. However, the actual object returned is not guaranteed by the API to be an `ArrayList`. If the runtime class is not `ArrayList`, the cast throws `ClassCastException`.

Even if the cast happens to succeed on one JDK, the code still depends on an implementation detail. Changing JDKs, pipeline optimizations, or Stream implementations can invalidate that assumption.

Keep the declared type as `List<T>` if the program only needs the `List` contract:

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");

List<String> names = source.stream().toList();
```

If an `ArrayList` is needed, create an `ArrayList` explicitly as shown in section 6.

## 3. Do not use class names or `getClass()` for business decisions

Do not write logic depending on the internal class name or runtime class of the list:

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");

List<String> names = source.stream().toList();

// Do not use conditions like these to decide processing logic:
// if (names instanceof ArrayList<?>) { ... }
// if (names.getClass().getName().contains("Immutable")) { ... }
```

Such checks do not express business requirements. They merely identify a specific implementation or a class name that may change. If a mutable list is needed, request a mutable collection right where it is created. If an unmodifiable list is needed, rely on the contract of the chosen API.

In the rare case where the program genuinely needs an additional property, express that property through an appropriate type or contract. For example, `RandomAccess` is a marker interface for lists supporting efficient random access; `List` in general does not promise that every implementation shares the same performance profile. If an algorithm relies heavily on indexed access, explicitly choose `ArrayList` or redesign the algorithm for the data requirements.

## 4. Use interfaces in variables, parameters, and return types

When a concrete implementation is not needed, declare using the interface:

```java
import java.util.List;

class NameService {
    List<String> findNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .toList();
    }
}
```

The method advertises that the result is `List<String>`. Callers can read, iterate, get the size, or create subsequent streams without knowing the implementation class.

Using interfaces reduces coupling between components:

- The data producer can change its collection strategy or internal implementation without forcing callers to change code.
- Consumers only need to understand the `List` contract.
- Tests can verify published contents and behavior rather than a specific class name.
- Source code is less tied to a specific JDK version or Stream implementation.

If the API needs to return a mutable collection, document that clearly in Javadoc. The return type `List<T>` by itself does not communicate mutability, so the method contract must describe that part.

## 5. Distinguishing the `List` contract from properties of the result object

Not depending on implementation does not mean every behavior is unspecified. Properties defined by the API can still be relied upon:

| Property | Can be relied on? | Explanation |
| --- | --- | --- |
| Return type is `List<T>` | Yes | This is the type declared in the method signature. |
| List is unmodifiable | Yes | Mutator methods throw `UnsupportedOperationException`. |
| Encounter order | Conditionally | If the stream has an encounter order, the list preserves that order. |
| Actual class is `ArrayList` | No | The API does not promise a concrete implementation. |
| Can be cast to `ArrayList` | No | Depends on the runtime class and may throw `ClassCastException`. |
| Serializable | Not guaranteed | Do not infer serializability from the `List` type. |
| Identity of result object | Should not rely on | The result may be value-based; identity-dependent operations are unreliable. |
| Index access speed like `ArrayList` | No | `List` does not guarantee all implementations have the same performance characteristics. |

These properties are independent of one another. For example, a list can be unmodifiable yet still allow `null` elements; unmodifiable does not mean the implementation class must be a specific immutable collection class.

## 6. When you genuinely need `ArrayList`, create the right collection type

If the program requires a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("An", "Bình", "Chi");

ArrayList<String> names = source.stream()
    .filter(name -> !name.isBlank())
    .collect(Collectors.toCollection(ArrayList::new));

names.add("Dung"); // Valid
names.set(0, "Anh"); // Valid
```

The supplier `ArrayList::new` explicitly specifies the implementation to create. The result has type `ArrayList<String>` and can use the properties published by `ArrayList`.

If you already have a list from `toList()` and want to create a mutable working copy, use the copy constructor:

```java
import java.util.ArrayList;
import java.util.List;

List<String> readOnlyNames = List.of("An", "Bình", "Chi").stream().toList();
ArrayList<String> editableNames = new ArrayList<>(readOnlyNames);

editableNames.add("Dung");
```

The two approaches differ in when the collection is created:

- `toCollection(ArrayList::new)` collects the pipeline directly into an `ArrayList`.
- `new ArrayList<>(readOnlyNames)` copies an existing collection into a new mutable list.

The copy constructor only creates a shallow copy. If elements are mutable objects, both lists can still reference those same objects.

## 7. `Collectors.toList()` also does not guarantee `ArrayList`

Do not treat `Collectors.toList()` as an alternative way to request an `ArrayList`. That collector's contract does not guarantee implementation type, mutability, serializability, or thread-safety of the result.

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("An", "Bình", "Chi");

List<String> names = source.stream()
    .collect(Collectors.toList());
```

The result type is still `List<String>`. Some JDK implementations may commonly return `ArrayList`, but that is not an API promise. If code needs to rely on mutability or a specific collection class, choose `toCollection(...)`.

Similarly, `Stream.toList()` should not be treated as a way to request a specific immutable class. The API only promises an unmodifiable list and the behaviors described in the Javadoc.

## 8. Do not rely on list identity

The current Javadoc notes that the result from `Stream.toList()` may be *value-based*. Therefore, do not use the list's identity as part of program logic:

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");

List<String> first = source.stream().toList();
List<String> second = source.stream().toList();

// Do not use first == second to compare contents.
// Do not use System.identityHashCode(first) as a business identifier.
// Do not use synchronized (first) as a synchronization lock.
```

If you need to compare contents, use `equals()`:

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");
List<String> first = source.stream().toList();
List<String> second = source.stream().toList();

boolean sameContents = first.equals(second);
```

If a synchronization lock is needed, create a dedicated lock object with a stable, explicitly managed identity. Do not use a value-based list as a monitor.

## 9. Test the contract, not implementation details

Tests should verify what the API guarantees: contents, ordering when the source has an encounter order, and disallowing modification. They should not check the runtime class or internal class names.

Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class StreamToListTest {
    @Test
    void returnsExpectedUnmodifiableList() {
        List<String> result = List.of("An", "Bình", "Chi").stream()
            .filter(name -> !name.isBlank())
            .toList();

        assertEquals(List.of("An", "Bình", "Chi"), result);
        assertThrows(UnsupportedOperationException.class,
            () -> result.add("Dung"));
    }
}
```

This test does not care what class implements the list internally. If the JDK changes the implementation while still meeting the contract, the test remains valid.

Avoid assertions like `assertInstanceOf(ArrayList.class, result)` or comparing `result.getClass().getName()`. They turn an internal detail into an artificial application requirement.

## 10. Choosing an API by requirement

| Requirement | Approach | Contract obtained |
| --- | --- | --- |
| Only need a list for reading | `stream.toList()` | Unmodifiable `List<T>`. |
| Need a mutable `ArrayList` | `collect(Collectors.toCollection(ArrayList::new))` | Specific `ArrayList<T>`, modifiable. |
| Already have a result and need a mutable working copy | `new ArrayList<>(result)` | New `ArrayList` with an independent structure. |
| Only need a `List`, without depending on specific mutability | Declare `List<T>` and document the method contract | Callers are not coupled to an implementation. |
| Need sorted order | Use `sorted(comparator)` before `toList()` | Result ordered by comparator; list remains unmodifiable. |

## 11. Key takeaways

- `Stream.toList()` returns `List<T>`; there is no guarantee that the result is an `ArrayList` or any specific class.
- Use methods published by `List` and rely on the unmodifiable contract of `toList()`.
- Do not cast, inspect class names, or write tests that depend on internal implementations.
- Do not assume the result is serializable or has `ArrayList` performance characteristics.
- Avoid identity-dependent operations because the result may be value-based.
- If a concrete implementation is required, request it via `Collectors.toCollection(factory)` or create an appropriate copy.

Let the public API determine the level of coupling in your source code. When only a list is needed, working through `List<T>` keeps the program resilient to implementation changes. When specific features of `ArrayList` or another collection are needed, request that type explicitly where the data is created.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [List – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [ArrayList – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html)
- [Collectors.toCollection() and Collectors.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
