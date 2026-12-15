# Limitations of Unmodifiable Views When Source Data Can Still Change

In Java 21, `Collections.unmodifiableList`, `unmodifiableSet`, `unmodifiableMap`, and corresponding wrappers create an **unmodifiable view**: code holding the view cannot use the view's API to change the collection structure. However, the view remains linked to the original collection. If another place still holds a reference to the original collection and modifies it, those changes will appear when reading through the view.

Therefore, an unmodifiable view does not mean an independent immutable copy. One must also distinguish between the inability to modify the collection's structure and the ability of objects stored inside to mutate their state. This lesson focuses on those limitations and how to choose an appropriate solution when exposing read-only data.

## 1. An Unmodifiable View Is a Wrapper Reading Through Original Data

`Collections.unmodifiableList(source)` creates a view that forbids modifications through the view, while still reading data from `source`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("Java");

List<String> view = Collections.unmodifiableList(source);

System.out.println(view); // [Java]

source.add("Kotlin");
System.out.println(view); // [Java, Kotlin]

view.add("Scala"); // UnsupportedOperationException
```

`source.add("Kotlin")` succeeds because `source` is still a mutable `ArrayList`. `view` displays the new element because it reads from that same collection. `view.add("Scala")` is rejected because the wrapper does not allow modification through the view.

This is the core characteristic of a view:

- Does not create an independent snapshot of elements at call time.
- Reading through the view sees changes that the original collection permits.
- Cannot use the view's modification methods to alter the original collection.
- Any other reference to the original collection can still modify the data according to its permissions.

The wrappers `unmodifiableSet`, `unmodifiableMap`, `unmodifiableSortedSet`, `unmodifiableNavigableMap`, and other variants follow the same principle. For maps, modifying mappings through the original reference is reflected through the view, including the `keySet()`, `values()`, and `entrySet()` views provided by the unmodifiable map.

## 2. Modification Paths Blocked Through the View

An unmodifiable wrapper blocks operations that mutate the collection through the wrapper itself. This applies to direct modification methods, iterators, and subviews.

For `List`, the following operations are disallowed:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

view.add("C");
view.remove("A");
view.set(0, "X");
view.clear();
view.sort(String::compareTo);
view.replaceAll(String::toLowerCase);
view.removeIf(String::isBlank);
```

Each call attempting to modify the view throws `UnsupportedOperationException`. The illustrated lines are independent cases; one call throwing an exception terminates the current execution flow. Iterators and list iterators obtained from the view also do not allow modifying the collection:

```java
var iterator = view.iterator();
iterator.next();
iterator.remove(); // UnsupportedOperationException

var listIterator = view.listIterator();
listIterator.next();
listIterator.set("X"); // UnsupportedOperationException
listIterator.add("C"); // UnsupportedOperationException
```

For `Map`, update operations through the wrapper such as `put`, `remove`, `clear`, `putAll`, `replace`, `replaceAll`, `compute`, `computeIfAbsent`, `computeIfPresent`, and `merge` are all unsupported. The `keySet`, `values`, and `entrySet` views also do not allow removing or updating mappings.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> source = new HashMap<>();
source.put("A", 1);

Map<String, Integer> view = Collections.unmodifiableMap(source);

view.put("B", 2);                  // UnsupportedOperationException
view.keySet().remove("A");         // UnsupportedOperationException
view.values().clear();             // UnsupportedOperationException
var entryIterator = view.entrySet().iterator();
entryIterator.next();
entryIterator.remove();             // UnsupportedOperationException
```

The modification calls in the map example are also independent cases; stop or catch exceptions after each call if you want to observe individual results.

An entry obtained from `entrySet()` of an unmodifiable map also cannot use `setValue()` to update the mapping:

```java
Map.Entry<String, Integer> entry = view.entrySet().iterator().next();
entry.setValue(99); // UnsupportedOperationException
```

Query operations such as `get`, `containsKey`, `size`, iterating elements, and reading entries continue to work normally. They read the current state of the original collection through the wrapper.

## 3. Changes from the Original Collection Still Appear in the View

An unmodifiable view only restricts access along one reference path. It does not revoke modification rights from other places holding the original collection.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> source = new HashMap<>();
source.put("A", 1);

Map<String, Integer> readOnly = Collections.unmodifiableMap(source);

source.put("B", 2);
source.remove("A");

System.out.println(readOnly); // {B=2}
```

The view reflects both mapping additions and removals. This may be desirable if the application needs to expose a read-only perspective that closely tracks live updates. However, if the requirement is to publish a stable state at creation time, an unmodifiable view directly over a modifiable collection does not meet that requirement.

A view can be created from another view. For example, `Collections.unmodifiableList(source).subList(0, n)` still depends on the original list; structurally modifying the original list can affect the subview and iterators. Do not treat layering another view as creating an independent copy.

## 4. Unmodifiable Does Not Mean Immutable Elements

The wrapper blocks structural changes to the collection, yet does not automatically make objects stored inside immutable. If an element is a mutable object, readers can still call methods that mutate that object's state.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class Task {
    private boolean completed;

    void complete() {
        completed = true;
    }

    boolean isCompleted() {
        return completed;
    }
}

List<Task> source = new ArrayList<>();
source.add(new Task());

List<Task> view = Collections.unmodifiableList(source);

view.get(0).complete();
System.out.println(view.get(0).isCompleted()); // true
```

`view.get(0).complete()` does not change the count or positions of elements in the list; it mutates the `Task` object referenced by the list. An unmodifiable view cannot prevent that action.

The same applies to maps: `unmodifiableMap` prevents changing mappings via `put` or `entry.setValue`, yet if a value is a mutable object, readers can still invoke methods that mutate the value object.

Therefore, distinguish the following:

| Property | Guaranteed by unmodifiable view? |
|---|---|
| No adding/removing/replacing elements via view | Yes |
| No updating mappings via view | Yes |
| No seeing changes from original collection | No |
| No mutating element object state | No |
| Thread-safe under concurrent multi-threaded access | Not guaranteed automatically |
| Deep immutability of the entire object graph | No |

To make data truly stable, you must control both the original collection and the objects reachable from it. You can use immutable elements, create defensive copies of individual elements, or expose only unmodifiable DTOs/values.

## 5. Comparing Unmodifiable Views with `List.copyOf` and `Map.copyOf`

Java provides factories `List.copyOf`, `Set.copyOf`, and `Map.copyOf` to create unmodifiable collections. Unlike `Collections.unmodifiableX(source)`, `copyOf` methods produce results whose contents do not reflect subsequent collection changes in the input source.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

| Criterion | `Collections.unmodifiableList(source)` | `List.copyOf(source)` |
|---|---|---|
| Purpose | Creates a view disallowing modification via the view | Creates an unmodifiable list from source contents at call time |
| Subsequent structural source changes | Reflected in view | Not reflected in result |
| Modification through result | Blocked | Blocked |
| Accepts null elements | Depends on source collection; wrapper does not strip null | No; throws `NullPointerException` if null element present |
| Mutable elements | Still mutable via element reference | Still mutable via element reference |

`Set.copyOf` and `Map.copyOf` share the same purpose of creating unmodifiable collections independent of source structural changes. `Set.copyOf` does not accept null elements; `Map.copyOf` does not accept null keys or null values.

Note that "copy" here copies the collection structure and element/key/value references. It does not automatically deep-copy each object. If a mutable element is held in both source and result, mutating that object is still visible from both places.

### Creating a Defensive Copy Then Wrapping as Unmodifiable

When you need to retain `null` in a collection, or want explicit control over the implementation choice, copy the source first and then wrap the copy:

```java
List<String> source = new ArrayList<>();
source.add("A");
source.add(null);

List<String> independentReadOnly =
        Collections.unmodifiableList(new ArrayList<>(source));

source.add("B");

System.out.println(independentReadOnly); // [A, null]
```

The `ArrayList` copy is no longer altered when `source` changes. The wrapper prevents users from modifying the copy's structure through `independentReadOnly`. This is still a shallow defensive copy: if elements are mutable objects, the copy and source still hold references to the same objects.

For an ordered map in Java 21, you can copy to `LinkedHashMap` and then wrap with `Collections.unmodifiableSequencedMap`:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> source = new LinkedHashMap<>();
source.put("A", 1);
source.put("B", 2);

SequencedMap<String, Integer> independentReadOnly =
        Collections.unmodifiableSequencedMap(new LinkedHashMap<>(source));
```

The result preserves the encounter order at copy time and does not reflect subsequent structural changes to `source`. The APIs `unmodifiableSequencedCollection`, `unmodifiableSequencedSet`, and `unmodifiableSequencedMap` are ordered wrappers provided in Java 21; they remain views over the passed-in object, so if a modifiable collection is passed directly, changes through the original reference are still reflected.

## 6. Choosing a Solution by Data Requirement

| Requirement | Appropriate approach |
|---|---|
| Want recipients unable to modify collection, yet still see source updates | `Collections.unmodifiableList(source)` or corresponding wrapper |
| Want result not to reflect source structural changes after creation time | `List.copyOf`, `Set.copyOf`, `Map.copyOf` |
| Need to keep `null` in an independent copy | Copy into a suitable implementation then wrap with `Collections.unmodifiableX` |
| Need to preserve map order in Java 21 | Copy into `LinkedHashMap` or an appropriate ordered implementation, then use `unmodifiableSequencedMap` |
| Need element state to also remain unchanged | Use immutable elements or create appropriate deep defensive copies/DTOs |
| Need to share data across multiple threads | Choose a concurrent data structure or separate synchronization mechanism; unmodifiable wrappers do not replace concurrency control |

If the goal is to expose read-only data from a service, decide upfront whether the API intends to provide a live view or a snapshot. A live view is appropriate when callers need to observe continuously updating state; a snapshot is appropriate when callers need a stable result to process or store.

## 7. Iterators, Concurrent Modification, and Thread Safety

Because a view reads from the original collection, another reference structurally modifying the source during iteration can affect iterators. With fail-fast collections like `ArrayList` or `HashMap`, the iterator may throw `ConcurrentModificationException` when it detects structural changes made outside that iterator.

Fail-fast is only a best-effort bug-detection mechanism, not a synchronization guarantee or cross-thread data protection. `Collections.unmodifiableList` and `Collections.unmodifiableMap` do not automatically make the original collection thread-safe. One thread can still modify the source while another thread reads the view.

If safe sharing is required:

- Use a concurrent collection matching the access pattern, or synchronize all read/write paths under the same rule.
- If only a stable state needs to be published, create a snapshot/defensive copy under appropriate synchronization and expose the copy.
- Do not assume that an unmodifiable wrapper makes mutable objects inside thread-safe.

## 8. Checklist Before Exposing an Unmodifiable View

- [ ] Decided whether a live view or an independent snapshot is needed.
- [ ] If using `Collections.unmodifiableX(source)`, controlled other references that can modify `source`.
- [ ] Understood that changes from the source will appear in the view.
- [ ] Checked whether recipients can mutate the state of element or value objects.
- [ ] Considered nulls: `copyOf` rejects null, whereas unmodifiable wrappers retain the source's rules.
- [ ] Copied the structure before wrapping if an independent defensive copy is needed.
- [ ] Chosen immutable elements or a deep copy strategy if the entire object graph needs protection.
- [ ] Established separate synchronization/concurrency rules when sharing across multiple threads.

## References

- [Collections — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): `unmodifiableX` wrappers, including collection, list, set, map, and sequenced collection.
- [List — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): contracts of `List.copyOf` and unmodifiable list factories.
- [Set — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html): contract of `Set.copyOf`.
- [Map — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): contract of `Map.copyOf` and map views.
- [ArrayList — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html): fail-fast iterators and best-effort limits of concurrent modification detection.
