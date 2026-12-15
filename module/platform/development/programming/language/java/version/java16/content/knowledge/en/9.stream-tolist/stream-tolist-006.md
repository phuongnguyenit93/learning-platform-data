# Comparing `toList()` and `Collectors.toList()` on Mutability Contracts

`Stream.toList()` and `stream.collect(Collectors.toList())` both collect the elements of a pipeline into a `List`, but their mutability contracts differ. `Stream.toList()` was added in Java 16 and **guarantees that the resulting list is unmodifiable**. In contrast, `Collectors.toList()` does not promise whether the resulting list is mutable or unmodifiable, nor does it promise a specific implementation type.

Therefore, when you only need to read the result, `Stream.toList()` expresses that intent clearly. When you need to add, remove, replace, or sort elements after collecting, request a specific mutable collection type with `Collectors.toCollection(ArrayList::new)` or create a copy with `new ArrayList<>(result)`.

## 1. Two collection approaches with different contracts

Example of the same pipeline using two terminal operations:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("An", "Bình", "Chi");

List<String> readOnlyNames = source.stream()
    .filter(name -> !name.isBlank())
    .toList();

List<String> collectedNames = source.stream()
    .filter(name -> !name.isBlank())
    .collect(Collectors.toList());
```

Both variables have the declared type `List<String>`. However, the `List` interface type does not represent mutability in Java's type system. To know whether the result can be modified, you must read the contract of the terminal operation that produced it.

| Criterion | `stream.toList()` | `stream.collect(Collectors.toList())` |
| --- | --- | --- |
| Available since | Java 16 | Java 8 |
| Result type | `List<T>` | `List<T>` |
| Mutability | Guaranteed unmodifiable | No guarantee of mutable or unmodifiable |
| Calling mutators | Always throws `UnsupportedOperationException` | Must not rely on the call succeeding or failing |
| Implementation type | Not guaranteed | Not guaranteed |
| Encounter order | Preserves order if the stream has an encounter order | Collector preserves order per collector contract if the stream is ordered |
| When explicit collection choice is needed | Use a mutable copy | Use `Collectors.toCollection(factory)` |

## 2. The contract of `Stream.toList()`

The Javadoc specifies that the list returned by `Stream.toList()` is unmodifiable. Every call to a mutator method on the list throws `UnsupportedOperationException`, even when that operation would not alter the contents in a particular case.

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

System.out.println(names.get(0)); // An
System.out.println(names.size()); // 3
System.out.println(names.contains("Bình")); // true

names.add("Dung"); // UnsupportedOperationException
```

Read operations such as `get`, `size`, `contains`, iterating with loops, and creating new streams all work normally. Operations that alter structure or element values—such as `add`, `remove`, `set`, `clear`, `replaceAll`, `removeIf`, and `sort`—are all unsupported.

The contract also does not guarantee a concrete implementation class. Do not cast the result to `ArrayList`, do not rely on internal class names in a debugger, and do not use list identity to drive logic. The list may be value-based; use `equals()` when comparing contents.

## 3. The contract of `Collectors.toList()`

`Collectors.toList()` creates a collector that accumulates stream elements into a `List`. However, the API documentation explicitly states there are no guarantees on:

- The concrete implementation type of the `List`.
- The mutability of the list.
- Serializability.
- Thread-safety of the list.

Some OpenJDK versions commonly return `ArrayList`, so code like the following may work in your current environment:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .collect(Collectors.toList());

names.add("Dung"); // May run on some implementations, but is not guaranteed by the API
```

Do not turn the observed behavior of one JDK into an assumption of your application. If the program must modify the list, calling `add()` on the result of `Collectors.toList()` depends on a property not guaranteed by the contract. That can cause code to work in a development environment yet fail or behave differently when changing JDKs or implementations.

## 4. When a mutable list is needed, explicitly request `ArrayList`

`Collectors.toCollection(Supplier)` lets you specify the collection to create. If you want an `ArrayList` where you can add, remove, and replace elements, pass `ArrayList::new`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> editableNames = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .collect(Collectors.toCollection(ArrayList::new));

editableNames.add("Dung"); // Valid
editableNames.set(0, "Anh"); // Valid
editableNames.remove("Bình"); // Valid
```

Here, `ArrayList` is the collection type specified directly by the factory. The program can rely on `ArrayList`'s mutable contract rather than guessing what collection type a collector happens to pick.

If you already have a result from `Stream.toList()` and want to create a separate working list, use the copy constructor:

```java
import java.util.ArrayList;
import java.util.List;

List<String> result = List.of("An", "Bình", "Chi").stream().toList();
List<String> editableCopy = new ArrayList<>(result);

editableCopy.add("Dung");
editableCopy.remove("Bình");

System.out.println(result);       // [An, Bình, Chi]
System.out.println(editableCopy); // [An, Chi, Dung]
```

The two lists have separate structures. This is a shallow copy: if elements are mutable objects, both lists can still reference the same objects. If you need to isolate object state as well, you must copy each element or convert to an appropriate immutable type.

## 5. `toList()` and `toUnmodifiableList()` are not completely identical

`Collectors.toUnmodifiableList()` also creates an unmodifiable list, but has an important difference regarding null:

| API | Is the list modifiable? | Accepts `null` elements? |
| --- | --- | --- |
| `stream.toList()` | No | Yes |
| `stream.collect(Collectors.toUnmodifiableList())` | No | No; throws `NullPointerException` |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | Yes | Yes |

Example:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> allowsNull = Stream.of("An", null, "Chi").toList();
// [An, null, Chi]

List<String> rejectsNull = Stream.of("An", null, "Chi")
    .collect(Collectors.toUnmodifiableList());
// Throws NullPointerException
```

If the goal is simply an unmodifiable list and data may contain null, `Stream.toList()` is suitable. If data policy requires rejecting null, `Collectors.toUnmodifiableList()` expresses that clearly. If mutability and null acceptance are needed, choose `ArrayList` via `toCollection`.

## 6. Impact when migrating code from `Collectors.toList()` to `Stream.toList()`

The two calls look equivalent in syntax and return type, but a direct replacement can change program behavior. Check every place where the result is used after collecting.

**Before migration:**

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of(" An ", "Bình ", "Chi");

List<String> names = source.stream()
    .map(String::trim)
    .collect(Collectors.toList());

names.add("Dung");
names.sort(String::compareTo);
```

**If the result only needs to be read after migration:**

```java
import java.util.List;

List<String> source = List.of(" An ", "Bình ", "Chi");

List<String> names = source.stream()
    .map(String::trim)
    .toList();

names.forEach(System.out::println);
```

**If the result still needs to be modified:**

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of(" An ", "Bình ", "Chi");

List<String> names = new ArrayList<>(source.stream()
    .map(String::trim)
    .toList());

names.add("Dung");
names.sort(String::compareTo);
```

When auditing source code, watch for direct calls like `add`, `remove`, `set`, `sort`, `replaceAll`, `removeIf`, and `clear`, as well as other methods that accept a list and mutate it. Do not look only for mutators right after the line that creates the list; a list can be passed through multiple layers before being modified.

If the project needs to run on Java 8 through Java 15, `Stream.toList()` is not yet in those versions' APIs. In that case, continue using compatible collectors and choose `toCollection(ArrayList::new)` if mutability is needed. From Java 16 onward, you can use `Stream.toList()` when an unmodifiable contract is appropriate.

## 7. Choosing an API based on program requirements

| Need | Recommended API | Reason |
| --- | --- | --- |
| Collect results for reading only | `stream.toList()` | Clear unmodifiable contract, concise syntax. |
| Collect results then add/remove/replace/sort | `collect(Collectors.toCollection(ArrayList::new))` | Guarantees the created collection is a mutable `ArrayList`. |
| Already have an unmodifiable list and need a working copy | `new ArrayList<>(result)` | Creates an independent mutable structure. |
| Need an unmodifiable list and must reject null | `collect(Collectors.toUnmodifiableList())` | Collector explicitly expresses a no-null policy. |
| Need a different collection type | `collect(Collectors.toCollection(factory))` | Explicitly specifies the implementation suited to business needs. |

When designing methods, clearly document the result contract. The return type `List<T>` does not tell callers whether the list is mutable. If a method returns an unmodifiable list, state that in Javadoc. If callers are allowed to modify it, return a mutable collection by contract or provide an intentional mutable copy.

Example of a method returning a read-only result:

```java
import java.util.List;

class NameService {
    /** Returns an unmodifiable list of normalized names. */
    List<String> normalizedNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .toList();
    }
}
```

If the contract allows callers to modify the result, the method can create an `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

class EditableNameService {
    List<String> normalizedNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .collect(Collectors.toCollection(ArrayList::new));
    }
}
```

In these examples, `source` is assumed not to contain null because the pipeline calls `isBlank()` and `trim()` directly on elements. If input data can contain null, define a null policy and handle it before calling those methods.

## 8. Key takeaways

- `Stream.toList()` has been available since Java 16 and always returns an unmodifiable list.
- `Collectors.toList()` does not promise that the result is mutable, unmodifiable, or of any specific implementation class.
- A JDK currently returning `ArrayList` for `Collectors.toList()` is not an API guarantee.
- If mutability is needed, choose `Collectors.toCollection(ArrayList::new)` or `new ArrayList<>(result)`.
- When replacing `Collectors.toList()` with `Stream.toList()`, audit all mutating operations at every place that consumes the result.
- The declared type `List<T>` does not express the mutability contract by itself; document it clearly in method documentation.

Choose the terminal operation based on how the program will use the result. `Stream.toList()` fits read-only lists; `Collectors.toCollection(...)` fits when you need a specific collection with known mutability behavior. Explicit choices keep code stable across JDK versions and easier for maintainers to understand.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Collectors.html)
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toList(), toUnmodifiableList(), and toCollection() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [List – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
