# Choosing a Mutable Collection Structure When Data Updates Are Needed

Java 9 added factory methods such as `List.of()`, `Set.of()`, and `Map.of()` to create concise, readable collections. These collections do not allow structural changes after creation. When a program needs to add, remove, or replace elements at runtime, choose a mutable collection, such as `ArrayList`, `HashSet`, or `HashMap`.

Choosing the right structure depends on how the data is used: use `List` when ordering is needed and duplicates are allowed; use `Set` when unique elements are required; use `Map` when looking up values by key. Then choose an implementation with the appropriate update capabilities.

## 1. Distinguishing Unmodifiable Collections and Mutable Collections

An *unmodifiable* collection does not allow structural changes through operations such as `add`, `remove`, `clear`, or `put`. Calling an unsupported mutating operation typically results in `UnsupportedOperationException`.

Example:

```java
List<String> languages = List.of("Java", "Kotlin");
languages.add("Scala");
```

The code compiles, but at runtime `add()` throws `UnsupportedOperationException`. `List.of()` creates an unmodifiable list; declaring the variable as `List<String>` does not make the collection mutable.

You should also distinguish *unmodifiable* from deep immutability. The collection prevents structural changes, but if the elements inside are mutable objects, the state of those objects can still change through other references. Collection unmodifiability does not automatically make all elements immutable.

## 2. Java 9 Factory Methods

Java 9 provides static factory methods to create unmodifiable collections:

| Factory method | Return type | Key characteristics |
| --- | --- | --- |
| `List.of(e1, e2, ...)` | `List<E>` | Preserves order, allows duplicate elements |
| `Set.of(e1, e2, ...)` | `Set<E>` | No duplicate elements |
| `Map.of(k1, v1, ...)` | `Map<K,V>` | Stores key-value pairs; keys cannot duplicate |

These factories do not accept `null`. `Set.of()` throws `IllegalArgumentException` if there are duplicate elements; `Map.of()` throws `IllegalArgumentException` if there are duplicate keys. These errors occur immediately when creating the collection, helping invalid input data get caught early.

`List.of()` still allows duplicate elements because `List` represents an ordered sequence. `Set.of()` requires each element to be unique. `Map.of()` requires each key to be unique; values may duplicate.

For maps with many key-value pairs, `Map.ofEntries(Map.entry(...), ...)` can be used. These factory methods are suited for fixed data, small configurations, or initial values that the program does not need to modify later.

## 3. Creating a Mutable Copy from a Factory Collection

If you already have initial data from `List.of()`, `Set.of()`, or `Map.of()` but need to update it later, create a new mutable collection using the constructor of an appropriate implementation:

```java
List<String> editableList = new ArrayList<>(List.of("Java", "Kotlin"));
Set<String> editableSet = new HashSet<>(Set.of("red", "blue"));
Map<String, Integer> editableMap = new HashMap<>(Map.of("A", 1, "B", 2));
```

The three new variables can be updated:

```java
editableList.add("Scala");
editableList.set(0, "Java 9");

editableSet.add("green");
editableSet.remove("red");

editableMap.put("C", 3);
editableMap.remove("A");
```

The constructor receives the source collection and copies the elements or mapping pairs into the new collection. Changing the structure of the new collection does not modify the source collection's structure. This is a shallow copy: if the elements are mutable objects, the new collection and source collection still hold references to the same objects.

There is no need to create a copy if the data is truly read-only throughout its usage lifecycle. Keeping the collection unmodifiable clearly expresses intent and prevents other code from accidentally altering its structure.

## 4. Choosing an Implementation by How Data Is Updated

**When a mutable List is needed:** `ArrayList` is the suitable default choice for most cases requiring an ordered sequence, allowing duplicates, indexed access, and appending elements at the end. Insertions/removals in the middle may shift many elements.

**When a mutable Set is needed:**

- `HashSet` is suitable when only uniqueness and hash-based lookup/insertion/removal are needed; do not rely on iteration order.
- `LinkedHashSet` preserves insertion order during traversal, useful when deduplicating while retaining input order.
- `TreeSet` maintains sorted order by natural ordering or a `Comparator`; maintaining order incurs comparison cost.

**When a mutable Map is needed:**

- `HashMap` is suitable for key-based lookup, insertion, and removal; iteration order is not guaranteed.
- `LinkedHashMap` preserves insertion order; access-order configuration also supports cases needing access ordering.
- `TreeMap` maintains key order by natural ordering or a `Comparator`.

Choose the structure based on actual data requirements. Do not pick `TreeSet` or `TreeMap` merely because you want a mutable collection; `HashSet` or `HashMap` is usually simpler when sorting is not needed. Similarly, do not use `List` if the core requirement is uniqueness by key.

## 5. APIs Often Confused Regarding Mutability

**`Arrays.asList()` creates a fixed-size list.** You can use `set()` to replace elements, but `add()` and `remove()` are not supported. Therefore, it is not the choice for a list that needs to grow or shrink in size:

```java
List<String> values = java.util.Arrays.asList("A", "B");
values.set(0, "X"); // supported
// values.add("C"); // UnsupportedOperationException
```

If a resizable list is needed, you can create `new ArrayList<>(Arrays.asList(...))` or use `new ArrayList<>(List.of(...))`.

**`List.copyOf()` creates an unmodifiable list.** This API has been available since Java 10. It creates an unmodifiable copy of the input collection; later structural changes to the source collection are not reflected in the copy. This is still a shallow copy with respect to element objects.

**`Stream.toList()` returns an unmodifiable list.** This API has been available since Java 16. If stream results need to be updated, explicitly create a mutable collection:

```java
List<String> editable = names.stream()
        .filter(name -> !name.isBlank())
        .collect(java.util.stream.Collectors.toCollection(ArrayList::new));
```

`Collectors.toList()` makes no guarantees on the implementation, mutability, serializability, or thread-safety of the returned list. When updatability is a program requirement, `Collectors.toCollection(ArrayList::new)` expresses intent more clearly.

## 6. Complete Example

The following program demonstrates an unmodifiable factory collection and its corresponding mutable copies. Create the file `MutableCollections.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class MutableCollections {
    public static void main(String[] args) {
        List<String> fixedList = List.of("Java", "Kotlin");
        try {
            fixedList.add("Scala");
        } catch (UnsupportedOperationException ex) {
            System.out.println("List.of: unmodifiable");
        }

        List<String> editableList = new ArrayList<>(fixedList);
        editableList.set(0, "Java 9");
        editableList.add("Scala");
        System.out.println("List: " + editableList);

        Set<String> editableSet = new HashSet<>(Set.of("red", "blue"));
        editableSet.add("green");
        editableSet.remove("red");
        System.out.println("Set contains green: " + editableSet.contains("green"));
        System.out.println("Set size: " + editableSet.size());

        Map<String, Integer> editableMap = new HashMap<>(Map.of("A", 1, "B", 2));
        editableMap.put("C", 3);
        editableMap.remove("A");
        System.out.println("Map contains C: " + editableMap.containsKey("C"));
        System.out.println("Map size: " + editableMap.size());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 MutableCollections.java
java MutableCollections
```

Stdout output:

```text
List.of: unmodifiable
List: [Java 9, Kotlin, Scala]
Set contains green: true
Set size: 2
Map contains C: true
Map size: 2
```

The example shows that `List.of()` does not allow adding elements, whereas an `ArrayList` created from that list can replace and add elements. `HashSet` and `HashMap` can likewise receive initial data from factory methods and then continue adding or removing data.

## 7. Collection Selection Workflow During Design

1. Determine whether the data needs structural changes after initialization or is read-only.
2. If read-only, consider `List.of()`, `Set.of()`, `Map.of()`, or an appropriate unmodifiable collection-creation API.
3. If updates are needed, choose the right abstraction: `List`, `Set`, or `Map`.
4. Choose the implementation based on ordering, uniqueness, sorting, and access-pattern requirements.
5. If starting from an unmodifiable collection, create a mutable copy using the corresponding constructor.
6. Check intermediate APIs such as `Arrays.asList()`, `List.copyOf()`, and `Stream.toList()` so you do not confuse a readable list with a modifiable list.

Choose a mutable collection when business logic requires adding, removing, or replacing data. Choose an unmodifiable collection when data needs to remain stable after initialization. Expressing intent accurately right at collection creation prevents `UnsupportedOperationException` and clarifies responsibility for data updates.
