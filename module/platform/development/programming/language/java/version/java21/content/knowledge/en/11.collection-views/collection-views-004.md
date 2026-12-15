# Creating `unmodifiableSequencedCollection`, `unmodifiableSequencedSet`, and `unmodifiableSequencedMap`

## Objectives

Java 21 adds `Collections.unmodifiableSequencedCollection()`, `Collections.unmodifiableSequencedSet()`, and `Collections.unmodifiableSequencedMap()` to create views that disallow modification over sequenced collections. These views preserve the encounter order contract of the underlying collection while blocking mutating operations through the view reference.

The crucial point is that **an unmodifiable view is not synonymous with an immutable snapshot**. If code still holds a reference to the underlying collection and modifies it, those changes still appear when reading through the view. This lesson guides you through creating the three view types, using the front/back and reverse APIs, handling indirect mutation paths, and creating ordered copies when independent data is required.

## 1. Sequenced Collections and Unmodifiable Views

Java 21 introduces interfaces with an explicit encounter order:

- `SequencedCollection<E>` represents a collection with a well-defined iteration order and supports front/back operations.
- `SequencedSet<E>` adds `Set` uniqueness to an ordered collection.
- `SequencedMap<K, V>` represents a map with an encounter order of mappings and provides ordered views for keys, values, and entries.

The corresponding unmodifiable methods reside in `java.util.Collections`:

| Method | Return type | Underlying object to pass |
|---|---|---|
| `unmodifiableSequencedCollection(collection)` | `SequencedCollection<E>` | A `SequencedCollection` |
| `unmodifiableSequencedSet(set)` | `SequencedSet<E>` | A `SequencedSet` |
| `unmodifiableSequencedMap(map)` | `SequencedMap<K, V>` | A `SequencedMap` |

These methods are present in Java 21 as stable APIs and do not require enabling preview features. They create wrappers so users can read data under the sequenced contract without being able to alter the structure through the wrapper.

## 2. Creating an Unmodifiable Sequenced Collection

`Collections.unmodifiableSequencedCollection()` accepts a `SequencedCollection` and returns a view that does not allow modifying the collection through that view.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.SequencedCollection;

class UnmodifiableSequencedCollectionExample {
    public static void main(String[] args) {
        SequencedCollection<String> source =
                new ArrayList<>(List.of("Java", "Kotlin", "Scala"));

        SequencedCollection<String> view =
                Collections.unmodifiableSequencedCollection(source);

        System.out.println(view);           // [Java, Kotlin, Scala]
        System.out.println(view.getFirst()); // Java
        System.out.println(view.getLast());  // Scala

        // view.add("Groovy"); // UnsupportedOperationException
    }
}
```

`view` can still be used for reading, iterating, checking size, and accessing elements at both ends. Operations that mutate the collection such as `add`, `addFirst`, `addLast`, `remove`, `removeFirst`, `removeLast`, `clear`, or `removeIf` throw `UnsupportedOperationException` when invoked through the view.

Because the return type is `SequencedCollection`, code can use APIs such as `getFirst()`, `getLast()`, and `reversed()` without needing to know whether the underlying collection is an `ArrayList` or another sequenced implementation.

## 3. Creating an Unmodifiable Sequenced Set

When you need both to preserve encounter order and ensure elements are not duplicated, use `Collections.unmodifiableSequencedSet()`:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class UnmodifiableSequencedSetExample {
    public static void main(String[] args) {
        SequencedSet<String> source =
                new LinkedHashSet<>(List.of("red", "green", "blue"));

        SequencedSet<String> view =
                Collections.unmodifiableSequencedSet(source);

        System.out.println(view);            // [red, green, blue]
        System.out.println(view.getFirst()); // red
        System.out.println(view.getLast());  // blue

        // view.addFirst("black"); // UnsupportedOperationException
        // view.addLast("white");  // UnsupportedOperationException
    }
}
```

`LinkedHashSet` is a suitable choice when insertion order is needed. The wrapper preserves the encounter order of the underlying set and blocks mutating operations through the view, including `add`, `addFirst`, `addLast`, `remove`, `removeFirst`, `removeLast`, `clear`, and conditional removal operations.

The set still adheres to uniqueness rules based on `equals()` and `hashCode()`. The wrapper does not change how two duplicate elements are determined; it only restricts mutability through the view reference.

## 4. Creating an Unmodifiable Sequenced Map

`Collections.unmodifiableSequencedMap()` creates a view that prevents modifying a `SequencedMap`. With `LinkedHashMap`, the default encounter order is insertion order:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.SequencedMap;

class UnmodifiableSequencedMapExample {
    public static void main(String[] args) {
        SequencedMap<String, Integer> source = new LinkedHashMap<>();
        source.put("An", 85);
        source.put("Binh", 92);
        source.put("Chi", 78);

        SequencedMap<String, Integer> view =
                Collections.unmodifiableSequencedMap(source);

        System.out.println(view);                 // {An=85, Binh=92, Chi=78}
        System.out.println(view.firstEntry());    // An=85
        System.out.println(view.lastEntry());     // Chi=78
        System.out.println(view.sequencedKeySet()); // [An, Binh, Chi]

        // view.put("Dung", 90);       // UnsupportedOperationException
        // view.putFirst("Dung", 90);  // UnsupportedOperationException
        // view.putLast("Dung", 90);   // UnsupportedOperationException
    }
}
```

Beyond `put`, `remove`, `clear`, and standard map update operations, the wrapper also blocks methods that alter the order or contents of a sequenced map such as `putFirst`, `putLast`, `pollFirstEntry`, and `pollLastEntry`.

The views `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` likewise do not allow modifying the underlying map through those views. Entries obtained through these views do not allow calling `setValue()` to change a value in the map.

## 5. Reversed Views Still Retain Unmodifiable Restrictions

The sequenced interfaces provide `reversed()` to create a view with reversed encounter order. When called through an unmodifiable wrapper, the reversed view remains protected from modification operations:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class UnmodifiableReversedViewExample {
    public static void main(String[] args) {
        SequencedSet<String> source =
                new LinkedHashSet<>(List.of("A", "B", "C"));
        SequencedSet<String> view =
                Collections.unmodifiableSequencedSet(source);

        SequencedSet<String> reversed = view.reversed();
        System.out.println(reversed); // [C, B, A]

        // reversed.removeFirst(); // UnsupportedOperationException
        // reversed.addLast("D"); // UnsupportedOperationException
    }
}
```

`reversed()` changes the encounter order direction; it does not create an independent collection. The reversed view remains linked to the underlying collection and still disallows modifications through the wrapper. If the underlying collection changes through another reference, both the original view and the reversed view reflect the new order accordingly.

Similarly, `SequencedMap.reversed()` allows reading the map in reverse order. The key, value, and entry views remain views that cannot be used to modify the map through the unmodifiable wrapper.

## 6. An Unmodifiable View Is Not an Immutable Snapshot

This is the most important distinction when using `Collections.unmodifiable...` methods. The wrapper does not copy the underlying collection. If the caller still keeps the original reference, any changes through that reference will be visible through the view.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.SequencedCollection;

class BackedViewExample {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        SequencedCollection<String> view =
                Collections.unmodifiableSequencedCollection(source);

        source.add("C");
        System.out.println(view); // [A, B, C]

        // view.add("D"); // UnsupportedOperationException
    }
}
```

`view` cannot add `D` itself, yet `source` can still add `C`; therefore, `view` displays `C`. This is a **read-only view linked to the underlying collection**, not an isolated immutable copy.

If you want data structurally independent of the source, copy it first before wrapping:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.SequencedCollection;

class SequencedCollectionSnapshotExample {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        SequencedCollection<String> snapshot =
                Collections.unmodifiableSequencedCollection(new ArrayList<>(source));

        source.add("C");
        System.out.println(snapshot); // [A, B]
    }
}
```

With sets and maps, use ordered implementations such as `LinkedHashSet` and `LinkedHashMap` when encounter order needs to be preserved:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedMap;
import java.util.SequencedSet;

class OrderedSnapshotExamples {
    public static void main(String[] args) {
        SequencedSet<String> sourceSet =
                new LinkedHashSet<>(List.of("A", "B"));

        SequencedMap<String, Integer> sourceMap = new LinkedHashMap<>();
        sourceMap.put("A", 1);
        sourceMap.put("B", 2);

        SequencedSet<String> setSnapshot =
                Collections.unmodifiableSequencedSet(new LinkedHashSet<>(sourceSet));
        SequencedMap<String, Integer> mapSnapshot =
                Collections.unmodifiableSequencedMap(new LinkedHashMap<>(sourceMap));

        System.out.println(setSnapshot);
        System.out.println(mapSnapshot);
    }
}
```

These copies are structurally independent of the source collections. This is still a **shallow copy**: if set elements, map keys/values, or objects inside the collection have mutable state, those objects can still be mutated through another reference. To achieve deeply immutable data, use immutable elements or perform a deep copy appropriate for the data model.

## 7. Indirect Modification Paths to Watch Out For

When reviewing an unmodifiable view, do not check only `add()` or `put()` calls. Check every path that can alter structure or entries:

| Object | Modification paths blocked through view |
|---|---|
| `SequencedCollection` | `add`, `addFirst`, `addLast`, `remove`, `removeFirst`, `removeLast`, `clear`, `removeIf`, `Iterator.remove` |
| `SequencedSet` | Modification operations of `Set` and `SequencedCollection`, including adding/removing at both ends |
| `SequencedMap` | `put`, `putFirst`, `putLast`, `remove`, `clear`, `replace`, `replaceAll`, `compute`, `merge`, `pollFirstEntry`, `pollLastEntry` |
| Map views | Modification operations via `sequencedKeySet`, `sequencedValues`, `sequencedEntrySet`; `Map.Entry.setValue` on returned entries |

Mutator operations invoked on an unmodifiable wrapper throw `UnsupportedOperationException`, even if the call would not actually change the contents. Do not rely on adding an already-existing element or removing a nonexistent element from a set/map to avoid the exception.

For example, an iterator cannot be used to remove elements from a view:

```java
import java.util.SequencedCollection;

class IteratorMutationAttempt {
    static void removeFirst(SequencedCollection<String> view) {
        var iterator = view.iterator();
        if (iterator.hasNext()) {
            iterator.next();
            // iterator.remove(); // UnsupportedOperationException
        }
    }
}
```

With a map, values also cannot be modified via entries obtained from the view:

```java
import java.util.SequencedMap;

class EntryMutationAttempt {
    static void changeFirst(SequencedMap<String, Integer> view) {
        var entry = view.sequencedEntrySet().getFirst();
        // entry.setValue(100); // UnsupportedOperationException
    }
}
```

## 8. Choosing the Right Wrapper Method

Choose the method based on the data type contract the code needs to expose:

| Requirement | Recommended API |
|---|---|
| Ordered collection allowing duplicate elements | `unmodifiableSequencedCollection()` |
| Ordered set disallowing duplicate elements | `unmodifiableSequencedSet()` |
| Ordered map for key-value pairs | `unmodifiableSequencedMap()` |
| Only need an unmodifiable list and want a structural copy | Consider `List.copyOf()` |
| Need a set/map snapshot preserving insertion order | Copy into `LinkedHashSet`/`LinkedHashMap`, then wrap with an unmodifiable sequenced wrapper |

Do not pass an arbitrary `Set` to `unmodifiableSequencedSet()` if it does not implement `SequencedSet`; similarly, a map must be a `SequencedMap` and a collection must be a `SequencedCollection`. If the source does not yet have a sequenced contract, choose or convert to an ordered implementation before wrapping.

## 9. Limitations on Thread Safety and Immutability

An unmodifiable wrapper only restricts operations through the wrapper. It does not:

- Make the underlying collection immutable if another place still holds a mutable reference.
- Make elements, keys, or values immutable.
- Automatically synchronize access across multiple threads.
- Prevent another thread from modifying the underlying collection through a separate reference.

If the underlying collection is shared across multiple threads and may be modified, design appropriate synchronization for both updates and accesses. An unmodifiable wrapper is not a substitute for locks, concurrent collections, or safe publication rules.

## 10. Combined Example: Exposing Ordered Read-Only Configuration

A class can keep internal mutable collections to build data, while exposing only unmodifiable sequenced views to the rest of the application:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.SequencedMap;
import java.util.SequencedSet;

class ApplicationCatalog {
    private final LinkedHashSet<String> featureNames = new LinkedHashSet<>();
    private final LinkedHashMap<String, Integer> limits = new LinkedHashMap<>();

    private final SequencedSet<String> featureView =
            Collections.unmodifiableSequencedSet(featureNames);
    private final SequencedMap<String, Integer> limitView =
            Collections.unmodifiableSequencedMap(limits);

    void addFeature(String name) {
        featureNames.add(name);
    }

    void setLimit(String name, int limit) {
        limits.put(name, limit);
    }

    SequencedSet<String> features() {
        return featureView;
    }

    SequencedMap<String, Integer> limits() {
        return limitView;
    }
}
```

This class controls write operations through `addFeature()` and `setLimit()`, while callers receive `SequencedSet` and `SequencedMap` that cannot be modified through the returned API. The views still update when the class adds data to the underlying collections, so callers always see the latest state in encounter order.

If you want callers to receive a point-in-time snapshot, create an ordered copy inside the getter instead of returning the view directly:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class FeatureSnapshotExample {
    private final LinkedHashSet<String> featureNames = new LinkedHashSet<>();

    SequencedSet<String> featureSnapshot() {
        return Collections.unmodifiableSequencedSet(
                new LinkedHashSet<>(featureNames));
    }
}
```

Choosing between a view and a snapshot is part of the API contract: a view reflects new updates from the owner; a snapshot preserves the structure at creation time.

## Conclusion

In Java 21, `Collections.unmodifiableSequencedCollection()`, `unmodifiableSequencedSet()`, and `unmodifiableSequencedMap()` create ordered views that block modification operations through the wrapper. They preserve encounter order and provide sequenced APIs such as front/back access or `reversed()`. Because the wrapper remains linked to the underlying collection, changes made through the original reference appear in the view. When an independent snapshot is needed, copy into an ordered implementation before wrapping; also remember that shallow copying does not make internal elements deeply immutable or thread-safe.
