# LinkedHashSet and Element Insertion Order

## Objectives

`LinkedHashSet` is a `Set` implementation that preserves element iteration order according to insertion order. Since Java 21, this class also implements `SequencedSet`, making it possible to operate directly on elements at the front and back, retrieve first/last elements, remove from either end, and obtain a reverse-ordered view.

This lesson explains how `LinkedHashSet` maintains order, the difference between adding a new element and re-adding an existing element, and how to use the `SequencedSet` APIs in Java 21. The content focuses on current Java 21 behavior.

## 1. What Is `LinkedHashSet`?

`LinkedHashSet` is a `Set` implementation: each element appears only once according to `equals()` and `hashCode()`. The main difference compared to `HashSet` is that `LinkedHashSet` maintains a defined encounter order, which by default is the order in which elements were first inserted into the set.

```java
import java.util.LinkedHashSet;
import java.util.Set;

class LinkedHashSetIntro {
    public static void main(String[] args) {
        Set<String> languages = new LinkedHashSet<>();

        languages.add("Java");
        languages.add("Kotlin");
        languages.add("Scala");

        System.out.println(languages); // [Java, Kotlin, Scala]

        for (String language : languages) {
            System.out.println(language);
        }
    }
}
```

The loop iterates in the order `Java`, `Kotlin`, `Scala`, corresponding to the order in which the elements were first added. Therefore, `LinkedHashSet` is suitable when an application simultaneously needs to:

- Avoid storing duplicate elements.
- Preserve the order in which elements are encountered.
- Iterate over data in a stable, predictable order.

`LinkedHashSet` typically uses a hash table for lookup and uniqueness management while maintaining links between entries to preserve order. This linked structure incurs extra memory overhead compared to `HashSet`, in exchange for a defined iteration order. Iterating over a `LinkedHashSet` takes time proportional to the number of elements, without depending directly on the hash table's capacity.

## 2. How Is Insertion Order Maintained?

When calling `add()` with an element not yet in the set, the element is appended to the end of the encounter order. If the element already exists, the set does not add a duplicate and the current order remains unchanged.

```java
import java.util.LinkedHashSet;

class InsertionOrderDemo {
    public static void main(String[] args) {
        var names = new LinkedHashSet<String>();

        names.add("An");
        names.add("Binh");
        names.add("Chi");
        names.add("Binh"); // already exists, position unchanged

        System.out.println(names); // [An, Binh, Chi]
    }
}
```

The second call `names.add("Binh")` neither adds another `Binh` nor moves it to the end. The `add()` method returns `false` if the element was already present, and `true` if a new element was actually added to the set.

When creating a `LinkedHashSet` from a collection, the initial iteration order of the source collection is used as the insertion order. Thus, if the source is a `List`, the list order is preserved:

```java
import java.util.LinkedHashSet;
import java.util.List;

var source = List.of("Red", "Green", "Blue");
var colors = new LinkedHashSet<>(source);

System.out.println(colors); // [Red, Green, Blue]
```

If the source collection has no guaranteed encounter order, you should not assume its order is a stable business order. `LinkedHashSet` preserves the order it receives when iterating over the source; it does not automatically sort elements by name, number, or any other criterion.

## 3. Distinguishing `LinkedHashSet`, `HashSet`, and `TreeSet`

The `Set` implementations serve different purposes:

| Implementation | Encounter Order | When to Use |
|---|---|---|
| `HashSet` | No guaranteed iteration order | Only uniqueness and hash-based set operations are needed |
| `LinkedHashSet` | Insertion order | Need deduplication while preserving the order elements were added |
| `TreeSet` | Natural ordering or comparator order | Need to iterate over elements according to sorting criteria |

Example with the same data:

```java
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.TreeSet;
import java.util.List;

var source = List.of("C", "A", "B");

var hashSet = new HashSet<>(source);
var linkedHashSet = new LinkedHashSet<>(source);
var treeSet = new TreeSet<>(source);

System.out.println(linkedHashSet); // [C, A, B]
System.out.println(treeSet);       // [A, B, C]
System.out.println(hashSet);       // no guaranteed order
```

Do not use `HashSet` when program logic depends on iteration order. Also do not use `TreeSet` merely to preserve insertion order, because `TreeSet` sorts by a comparator or natural ordering rather than insertion history.

## 4. `LinkedHashSet` in Java 21 and `SequencedSet`

Java 21 introduces the sequenced collections hierarchy, in which `SequencedSet` extends `Set` and provides a contract for sets with a well-defined encounter order. `LinkedHashSet` implements `SequencedSet`, so variables can be declared using the interface to access first/last operations.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class SequencedSetDeclaration {
    public static void main(String[] args) {
        SequencedSet<String> names = new LinkedHashSet<>();

        names.add("An");
        names.add("Binh");
        names.add("Chi");

        System.out.println(names.getFirst()); // An
        System.out.println(names.getLast());  // Chi
    }
}
```

Declaring with `SequencedSet` keeps code dependent on the ordered behavior contract rather than directly tied to a specific implementation. When features specific to `LinkedHashSet` are needed, the concrete type can be declared; when only sequenced set operations are needed, the interface is the appropriate choice.

Important methods of `SequencedSet` include:

| Method | Behavior |
|---|---|
| `addFirst(e)` | Adds `e` at the beginning; if already present, moves it to the beginning |
| `addLast(e)` | Adds `e` at the end; if already present, moves it to the end |
| `getFirst()` | Returns the first element |
| `getLast()` | Returns the last element |
| `removeFirst()` | Removes and returns the first element |
| `removeLast()` | Removes and returns the last element |
| `reversed()` | Returns a view with reversed encounter order |

These operations are available on `LinkedHashSet` starting in Java 21 and do not require enabling preview features.

## 5. Moving Elements with `addFirst()` and `addLast()`

Unlike `add()`, `addFirst()` and `addLast()` explicitly express the desired position in the encounter order. If the element already exists, it is moved to the beginning or end accordingly without creating a duplicate.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class AddAtEndsDemo {
    public static void main(String[] args) {
        SequencedSet<String> names = new LinkedHashSet<>();
        names.add("An");
        names.add("Binh");
        names.add("Chi");
        names.add("Dung");

        names.addFirst("Chi");
        System.out.println(names); // [Chi, An, Binh, Dung]

        names.addLast("An");
        System.out.println(names); // [Chi, Binh, Dung, An]
    }
}
```

After `addFirst("Chi")`, `Chi` is moved to the front. After `addLast("An")`, `An` is moved to the end. `Set` uniqueness is preserved across both operations.

Recommended usage:

- `add()` when you want to add a new element in normal insertion order.
- `addFirst()` when an element needs to be prioritized at the front of the encounter order.
- `addLast()` when you want to move an element to the end of the encounter order.

## 6. Reading and Removing Elements at Both Ends

`getFirst()` and `getLast()` let you read both ends directly without traversing the entire set. `removeFirst()` and `removeLast()` both retrieve and remove the element at the respective position.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class ReadRemoveEndsDemo {
    public static void main(String[] args) {
        SequencedSet<String> queue = new LinkedHashSet<>();
        queue.add("Task-1");
        queue.add("Task-2");
        queue.add("Task-3");

        System.out.println(queue.getFirst()); // Task-1
        System.out.println(queue.getLast());  // Task-3

        String completed = queue.removeFirst();
        String deferred = queue.removeLast();

        System.out.println(completed); // Task-1
        System.out.println(deferred);  // Task-3
        System.out.println(queue);     // [Task-2]
    }
}
```

If the set is empty, `getFirst()`, `getLast()`, `removeFirst()`, and `removeLast()` throw `NoSuchElementException`. When data may be empty, check `isEmpty()` before calling or design appropriate exception handling.

```java
if (!queue.isEmpty()) {
    String first = queue.removeFirst();
    System.out.println(first);
}
```

Do not assume these methods return `null` when the set is empty; their contract is to throw an exception if there is no element at the requested position.

## 7. Iterating in Reverse Order with `reversed()`

`reversed()` returns a `SequencedSet` view whose encounter order is the reverse of the original set. This view is backed by the original set: changes through the view are reflected in the original set and vice versa.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class ReversedViewDemo {
    public static void main(String[] args) {
        SequencedSet<String> names = new LinkedHashSet<>();
        names.add("An");
        names.add("Binh");
        names.add("Chi");

        SequencedSet<String> reverseView = names.reversed();
        System.out.println(reverseView); // [Chi, Binh, An]

        reverseView.remove("Binh");
        System.out.println(names); // [An, Chi]
    }
}
```

`reversed()` does not create an independent copy. If you only need to iterate in reverse, you can use the view directly. If you need a new set with an independent reversed order, create a copy:

```java
var reversedCopy = new LinkedHashSet<>(names.reversed());
```

After creating `reversedCopy`, modifying one set does not modify the other. However, the elements inside remain references to the same objects; copying the collection does not deep-copy each element.

## 8. Iteration Order Does Not Change Set Equality Semantics

According to the `Set` contract, two sets are considered equal if they contain the same elements, regardless of iteration order. Therefore, two `LinkedHashSet` instances with the same elements in different insertion orders are still equal according to `equals()`.

```java
import java.util.LinkedHashSet;
import java.util.List;

class SetEqualityDemo {
    public static void main(String[] args) {
        var first = new LinkedHashSet<>(List.of("A", "B", "C"));
        var second = new LinkedHashSet<>(List.of("C", "B", "A"));

        System.out.println(first);        // [A, B, C]
        System.out.println(second);       // [C, B, A]
        System.out.println(first.equals(second)); // true
    }
}
```

Encounter order affects iteration, streams, and string representation, but does not become part of `Set.equals()`. If business logic requires comparing order as well, compare two lists created from the encounter order, such as `List.copyOf(first)` and `List.copyOf(second)`.

## 9. Choosing `LinkedHashSet` for Practical Scenarios

A common use case is removing duplicate data while preserving the first occurrence, such as a list of codes imported from multiple sources:

```java
import java.util.LinkedHashSet;
import java.util.List;

class UniqueInEncounterOrder {
    static List<String> uniqueCodes(List<String> input) {
        return List.copyOf(new LinkedHashSet<>(input));
    }

    public static void main(String[] args) {
        var input = List.of("A12", "B08", "A12", "C31", "B08");
        System.out.println(uniqueCodes(input)); // [A12, B08, C31]
    }
}
```

`LinkedHashSet` removes repeated occurrences and preserves the position of the first occurrence. `List.copyOf` creates an unmodifiable list from that encounter order. This is a useful technique when a list result is needed while deduplicating in input order.

Choose `LinkedHashSet` when insertion order is part of the application's behavior. If order does not matter, `HashSet` may be more suitable because it does not need to maintain ordering links. If sorted order is needed, use `TreeSet` or sort in a separate step.

## 10. Usage Notes

- **Uniqueness depends on `equals()` and `hashCode()`:** for custom objects, implement these two methods consistently so the set identifies duplicate elements as intended.
- **Mutating fields involved in `hashCode()` while an object is in the set is dangerous:** the set may fail to find or remove the element as expected. Use keys whose state remains stable while stored in the set.
- **`LinkedHashSet` does not auto-sort:** its order is encounter order, not alphabetical or value order.
- **`reversed()` is a backed view:** make a copy if independent data is needed.
- **Not automatically synchronized:** `LinkedHashSet` is not a thread-safe collection. If multiple threads modify it concurrently, use appropriate synchronization or choose a concurrent data structure that meets the requirements.
- **Do not confuse `add()` with `addFirst()`/`addLast()`:** adding an existing element with `add()` does not change its position; the first/last methods can move an existing element.

## Conclusion

`LinkedHashSet` preserves `Set` uniqueness while maintaining insertion order for predictable iteration. In Java 21, it implements `SequencedSet`, providing `addFirst()`, `addLast()`, `getFirst()`, `getLast()`, `removeFirst()`, `removeLast()`, and `reversed()`. Choose `LinkedHashSet` when encounter order is meaningful, distinguish regular insertion from moving elements at either end, and remember that iteration order does not alter `Set` equality rules.
