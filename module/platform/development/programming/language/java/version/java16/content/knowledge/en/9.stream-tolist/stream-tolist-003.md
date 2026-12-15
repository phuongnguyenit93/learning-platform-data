# The Unmodifiable Contract and `UnsupportedOperationException` When Modifying the List

`Stream.toList()` has been available since Java 16 and returns an *unmodifiable list*. By API contract, any call to a method that modifies this list throws `UnsupportedOperationException`. This rule applies when attempting to add, remove, replace, or sort elements.

This helps express program intent clearly: the pipeline produces a list result for reading and passing along. If the recipient needs to modify the list, deliberately create a mutable collection, such as `new ArrayList<>(result)` or `Collectors.toCollection(ArrayList::new)`.

## 1. The contract of `Stream.toList()`

Basic example:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .toList();

System.out.println(names); // [An, Bình, Chi]
```

You can read the list using operations such as `size()`, `get()`, and `contains()`, iterate with `for` or `forEach()`, and create new streams from it. However, you cannot use this list to alter the set of elements.

The Javadoc for `Stream.toList()` explicitly specifies that the returned list is unmodifiable and calling any mutator method always results in `UnsupportedOperationException`. The API makes no guarantees about the concrete implementation class or serializability of the list. Therefore, declare and use it through the `List<T>` interface:

```java
import java.util.List;

List<String> source = List.of("An", "", "Bình");

List<String> result = source.stream()
    .filter(String::isBlank)
    .toList();
```

Do not cast `result` to `ArrayList`, and do not rely on internal class names shown by a debugger. The implementation class is a detail decided by the JDK.

The current Javadoc also states that the returned instance may be *value-based*. Do not rely on the list's identity via `==`, `System.identityHashCode()`, or by using the list itself as a monitor for `synchronized`; identity-dependent operations are not guaranteed to be reliable.

## 2. Which operations throw `UnsupportedOperationException`?

The following operation groups modify the list and are therefore unsupported:

| Operation group | Examples | Purpose |
| --- | --- | --- |
| Adding elements | `add(e)`, `add(index, e)`, `addAll(...)` | Adds one or more elements. |
| Removing elements | `remove(e)`, `remove(index)`, `removeAll(...)`, `retainAll(...)`, `clear()` | Removes elements or empties the list. |
| Replacing elements | `set(index, e)`, `replaceAll(...)` | Writes another value into an existing position. |
| In-place sorting | `sort(comparator)` | Changes element order directly on the list. |
| Conditional removal | `removeIf(predicate)` | Removes elements matching a condition. |

For example, all of the following statements are invalid on a list obtained from `toList()`:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

names.add("Dung");                 // UnsupportedOperationException
names.remove("An");                // UnsupportedOperationException
names.set(0, "Anh");               // UnsupportedOperationException
names.replaceAll(String::toUpperCase); // UnsupportedOperationException
names.sort(String::compareTo);      // UnsupportedOperationException
names.clear();                     // UnsupportedOperationException
```

The statements in the example are shown individually; in practice, the program stops at the first call that throws an exception if that exception is not handled.

The `Stream.toList()` contract explicitly states that mutator methods always throw an exception. Therefore, you should not rely on a call making no actual change to the data and expect it to succeed. For example, `removeIf(...)` with a predicate matching no elements is still a mutator method and is not a way to test whether a list is modifiable.

## 3. Cannot modify the list through an iterator or view

The list does not become mutable when accessed through an intermediate object. The list's iterator does not support removing elements; `ListIterator` likewise does not support adding or replacing elements:

```java
import java.util.List;
import java.util.ListIterator;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

var iterator = names.iterator();
iterator.next();
iterator.remove(); // UnsupportedOperationException

ListIterator<String> listIterator = names.listIterator();
listIterator.next();
listIterator.set("Anh"); // UnsupportedOperationException
listIterator.add("Dung"); // UnsupportedOperationException
```

Similarly, `subList(from, to)` creates a view over a slice of the list. If the underlying list is unmodifiable, this view also does not allow modifying elements:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi", "Dung").stream().toList();
List<String> firstTwo = names.subList(0, 2);

System.out.println(firstTwo); // [An, Bình]
firstTwo.clear();             // UnsupportedOperationException
```

Do not try to modify the list via an iterator, `subList`, or another API that takes a `List` as input. Those approaches still operate under the same unmodifiable contract.

## 4. Unmodifiable does not mean deeply immutable

`unmodifiable` describes structural mutability of the list: elements cannot be added, removed, or replaced. It does not automatically make each object inside the list immutable.

For example, `StringBuilder` can mutate its own state. The list does not allow replacing elements, yet still allows calling methods on the object returned by `get()`:

```java
import java.util.List;
import java.util.stream.Stream;

StringBuilder message = new StringBuilder("Hello");
List<StringBuilder> messages = Stream.of(message).toList();

messages.get(0).append(" Java"); // Valid: modifies the StringBuilder object
System.out.println(messages.get(0)); // Hello Java

messages.set(0, new StringBuilder("Other")); // UnsupportedOperationException
```

The two operations differ in nature:

- `messages.get(0).append(...)` invokes a method on the referenced object. The list structure does not change.
- `messages.set(0, ...)` replaces the object stored at index 0. This is a list-modifying operation and is rejected.

If business requirements demand deeply immutable data, using `toList()` alone is insufficient. Design the elements to be immutable, or create independent copies of each element using copying logic appropriate for the data type.

## 5. Distinguishing unmodifiable list, unmodifiable view, and immutable object

These concepts are related, though not identical:

| Concept | Can structure be modified through that object? | Can data change from elsewhere? |
| --- | --- | --- |
| List from `Stream.toList()` | No | The state of mutable element objects can still change. |
| View from `Collections.unmodifiableList(source)` | No | Yes. If other code modifies `source`, the view reflects those changes. |
| Mutable list such as `ArrayList` | Yes | Can be modified via the list itself or another reference to an element. |
| Immutable object / deeply immutable structure | No observable state to modify | No, provided all internal state is also immutable. |

Example of an unmodifiable view:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An", "Bình"));
List<String> view = Collections.unmodifiableList(source);

// view.add("Chi"); // UnsupportedOperationException
source.add("Chi");  // Valid: source is still mutable

System.out.println(view); // [An, Bình, Chi]
```

A view only blocks modifications made through `view`; it does not freeze the underlying collection. `Stream.toList()` is a terminal operation that collects stream elements into an unmodifiable list result, so this contract should not be equated with a wrapper view created around a mutable collection to which other code still holds a reference.

## 6. When modification is needed, create a mutable list

If you need to add, remove, replace, or sort results after collecting, choose one of the following two approaches.

**Approach 1: Collect directly into an `ArrayList`.** Use `Collectors.toCollection(ArrayList::new)` when you want the pipeline to produce a mutable collection from the start:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> editableNames = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .collect(Collectors.toCollection(ArrayList::new));

editableNames.add("Dung"); // Valid
editableNames.set(0, "Anh"); // Valid
```

**Approach 2: Copy the collected result.** Use the `ArrayList(Collection)` constructor when you want to keep the original result unmodifiable and create a separate working copy:

```java
import java.util.ArrayList;
import java.util.List;

List<String> result = List.of("An", "Bình", "Chi").stream().toList();
List<String> editableCopy = new ArrayList<>(result);

editableCopy.remove("Bình"); // Valid
editableCopy.add("Dung");    // Valid

System.out.println(result);       // [An, Bình, Chi]
System.out.println(editableCopy); // [An, Chi, Dung]
```

This is a *shallow copy*: the new list has its own structure, but if elements are mutable objects, both lists can still hold references to the same objects. If you need a deep copy, you must copy each element according to the rules of its data type.

Do not choose `Collectors.toList()` merely hoping to get an `ArrayList`. That collector's contract does not guarantee the implementation type or mutability. When mutability is needed, `Collectors.toCollection(ArrayList::new)` expresses the requirement more clearly.

## 7. How should `UnsupportedOperationException` be handled?

`UnsupportedOperationException` is an unchecked exception in the `RuntimeException` hierarchy. When an exception occurs on an operation modifying a list from `toList()`, review the data requirements and how the collection is created.

- If the result is read-only, keep the list as is and remove the modifying call.
- If the result needs to be modified, create a mutable `ArrayList` before modifying it.
- If an API receives a `List<T>` from elsewhere, read that API's contract; the `List<T>` reference type alone does not indicate whether the list is mutable.
- Do not use `try/catch (UnsupportedOperationException)` to probe mutability before deciding control flow. Determine the collection type right where it is created.

For example, a method can make ownership and mutability clear through variable names or API documentation:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of("An", "Bình");
List<String> readOnlyResult = source.stream().toList();
List<String> workingCopy = new ArrayList<>(readOnlyResult);

System.out.println(readOnlyResult);
workingCopy.add("Chi");
System.out.println(workingCopy);
```

Both variables share the same `List<String>` interface, but their usage contracts are clearly expressed through how they are initialized.

## 8. Key takeaways for modern Java

- `Stream.toList()` has been available since Java 16 and is a terminal operation.
- The returned list is unmodifiable; all mutator methods throw `UnsupportedOperationException`.
- Read operations continue to work normally.
- Iterator, `ListIterator`, and `subList` do not open another path for modification.
- The state of mutable objects inside can still change; unmodifiable does not mean deeply immutable.
- Do not rely on the implementation class, serializability, or identity of the returned list.
- Use `ArrayList` or `Collectors.toCollection(...)` if the business logic requires a mutable collection.

Choose `Stream.toList()` when you want to turn pipeline results into an unmodifiable list. If you need to change the set of elements, express that clearly with a mutable collection. Choosing the right collection makes the contract between the data producer and the data consumer easy to understand and maintain.

## References

- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collection – Unmodifiable Collections, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html)
- [Collectors.toCollection() and Collectors.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Collections.unmodifiableList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List))
