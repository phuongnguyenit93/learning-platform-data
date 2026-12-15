# SequencedCollection, SequencedSet, and SequencedMap in Java 21

Java 21 adds three interfaces—SequencedCollection, SequencedSet, and SequencedMap—to model collections that have a clearly defined encounter order. They provide a unified set of operations for working with the first and last elements or mappings, while also allowing a reverse-ordered view to be obtained.

An important point is that encounter order does not have to be insertion order. LinkedHashSet and LinkedHashMap can preserve insertion order, LinkedHashMap also has an access-order mode, while TreeSet and TreeMap maintain order according to a comparator. All of these types can represent their order through the corresponding sequenced interfaces.

## 1. Why are Sequenced Collections needed?

Before Java 21, ordered collection types provided different APIs. List could access elements by index, Deque had operations at both ends, and LinkedHashSet and LinkedHashMap maintained an encounter order but lacked a shared API contract for the first and last positions.

The new interfaces standardize the concepts of order and two-ended operations:

- **SequencedCollection** describes a collection with a well-defined element encounter order.
- **SequencedSet** combines Set characteristics with a well-defined element encounter order.
- **SequencedMap** describes a map with a well-defined encounter order of mappings.

As a result, code can accept a common interface type and operate on the beginning, end, or reverse-ordered view without depending on a concrete implementation class.

## 2. Relationships between the interfaces

The three interfaces form extensions of Collection and Map:

~~~text
Collection
    |
    +-- SequencedCollection
            |
            +-- List
            |
            +-- Deque
            |
            +-- SequencedSet
                    |
                    +-- SortedSet

Map
    |
    +-- SequencedMap
            |
            +-- SortedMap
~~~

The diagram only shows the main relationships related to ordering. Other subinterfaces such as NavigableSet and NavigableMap inherit from SortedSet and SortedMap, so they also receive the sequenced contract.

Familiar implementation classes can be used through these interfaces:

| Concrete type | Sequenced interface | Encounter order |
|---|---|---|
| ArrayList | SequencedCollection via List | Order of elements in the list |
| LinkedList | SequencedCollection via List and Deque | Order of elements in the list/deque |
| ArrayDeque | SequencedCollection via Deque | Front-to-back order of the deque |
| LinkedHashSet | SequencedSet | Insertion order |
| TreeSet | SequencedSet via NavigableSet | Comparator order |
| LinkedHashMap | SequencedMap | Insertion order or access order depending on configuration |
| TreeMap | SequencedMap via NavigableMap | Key order according to comparator |

Not every Collection, Set, or Map is sequenced. HashSet and HashMap do not guarantee an encounter order, so you cannot rely on them for a stable first/last order.

## 3. SequencedCollection: operations at the beginning and end

SequencedCollection extends Collection and adds the following methods:

| Method | Meaning |
|---|---|
| addFirst(E element) | Adds an element at the beginning of encounter order |
| addLast(E element) | Adds an element at the end of encounter order |
| getFirst() | Retrieves the first element without removing it |
| getLast() | Retrieves the last element without removing it |
| removeFirst() | Retrieves and removes the first element |
| removeLast() | Retrieves and removes the last element |
| reversed() | Returns a view with reversed encounter order |

Example with ArrayList:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SequencedCollection;

public class CollectionExample {
    public static void main(String[] args) {
        SequencedCollection<String> tasks =
                new ArrayList<>(List.of("build", "test", "deploy"));

        tasks.addFirst("compile");
        tasks.addLast("monitor");

        System.out.println(tasks.getFirst()); // compile
        System.out.println(tasks.getLast());  // monitor

        for (String task : tasks.reversed()) {
            System.out.println(task);
        }

        String removed = tasks.removeFirst();
        System.out.println("Removed: " + removed);
    }
}
~~~

The code depends only on SequencedCollection. The same style can be used with other implementations that support the corresponding operations.

List is also a SequencedCollection, so the first/last methods can be used instead of computing the last index manually. Deque already had two-ended operations previously; now it participates in the same SequencedCollection contract.

## 4. reversed() returns a reverse-ordered view

reversed() should not be understood as creating a new collection by copying and reversing the elements. The method returns a view whose encounter order is the reverse of the original collection.

~~~java
List<String> original =
        new ArrayList<>(List.of("A", "B", "C"));

SequencedCollection<String> reverse = original.reversed();

System.out.println(reverse.getFirst()); // C
System.out.println(reverse.getLast());  // A

reverse.addFirst("D");

System.out.println(original); // [A, B, C, D]
System.out.println(reverse);  // [D, C, B, A]
~~~

The view and the original collection both reflect the underlying data. Operations through the view are interpreted in reverse order: adding to the beginning of the view corresponds to adding to the end of the original collection. Modifiability still depends on the backing collection; if the collection does not support a mutating operation, the view cannot make that operation valid either.

You can use reversed() to traverse from back to front without creating a copy or altering the storage order of the original collection.

## 5. SequencedSet: Set with an encounter order

SequencedSet extends both SequencedCollection and Set. Therefore, it has a defined encounter order while still preserving the rule that each element appears only once.

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

public class SequencedSetExample {
    public static void main(String[] args) {
        SequencedSet<String> roles =
                new LinkedHashSet<>(List.of("reader", "editor", "admin"));

        roles.addFirst("guest");
        roles.addLast("auditor");

        System.out.println(roles.getFirst()); // guest
        System.out.println(roles.getLast());  // auditor

        System.out.println(roles.reversed());
    }
}
~~~

In the example, LinkedHashSet maintains insertion order and provides first/last operations. The Set still cannot contain two equal elements according to the implementation's equals/hashCode rules.

SequencedSet is useful when an application needs both properties: Set membership checking and processing elements by first/last position. The reversed() view of a SequencedSet is still a SequencedSet.

### SortedSet is also sequenced

Starting in Java 21, SortedSet extends SequencedSet. This means sorted sets like TreeSet have a clear encounter order defined by their comparator, and can retrieve the first/last elements or a reverse-ordered view.

~~~java
import java.util.SequencedSet;
import java.util.TreeSet;

SequencedSet<Integer> numbers =
        new TreeSet<>(java.util.List.of(8, 2, 5));

System.out.println(numbers.getFirst()); // 2
System.out.println(numbers.getLast());  // 8
System.out.println(numbers.reversed()); // [8, 5, 2]
~~~

The order of TreeSet is determined by its comparator. Therefore, operations that request arbitrary insertion at the beginning or end such as addFirst and addLast do not fit the sorting contract and may throw UnsupportedOperationException. Use add to insert a value and let the comparator determine its position.

## 6. SequencedMap: operations on the first and last mappings

SequencedMap extends Map and adds operations based on encounter order:

| Method | Meaning |
|---|---|
| putFirst(K key, V value) | Places a mapping at the beginning of encounter order |
| putLast(K key, V value) | Places a mapping at the end of encounter order |
| firstEntry() | Retrieves the first mapping without removing it |
| lastEntry() | Retrieves the last mapping without removing it |
| pollFirstEntry() | Retrieves and removes the first mapping |
| pollLastEntry() | Retrieves and removes the last mapping |
| sequencedKeySet() | View of keys in encounter order |
| sequencedValues() | View of values in encounter order |
| sequencedEntrySet() | View of entries in encounter order |
| reversed() | View of the map with reversed mapping order |

Example with LinkedHashMap:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

public class SequencedMapExample {
    public static void main(String[] args) {
        SequencedMap<String, Integer> scores = new LinkedHashMap<>();

        scores.putLast("An", 9);
        scores.putLast("Binh", 8);
        scores.putFirst("Chi", 10);

        Map.Entry<String, Integer> first = scores.firstEntry();
        Map.Entry<String, Integer> last = scores.lastEntry();

        System.out.println(first); // Chi=10
        System.out.println(last);  // Binh=8

        scores.sequencedEntrySet().forEach(System.out::println);

        Map.Entry<String, Integer> removed = scores.pollLastEntry();
        System.out.println("Removed: " + removed);

        scores.reversed().forEach((name, score) ->
                System.out.println(name + ": " + score));
    }
}
~~~

firstEntry() and lastEntry() do not remove the mapping. pollFirstEntry() and pollLastEntry() both return the corresponding mapping and remove it from the map. The entries returned by these first/last retrieval methods are snapshots of the mapping at the time of the call and do not support setValue.

The views sequencedKeySet(), sequencedValues(), and sequencedEntrySet() maintain the order corresponding to the map. These are views backed by the underlying map, so supported modifications through a view also affect the map.

## 7. SortedMap and key order

SortedMap extends SequencedMap starting in Java 21. With TreeMap, encounter order is the key order defined by the comparator, not the order of put calls.

~~~java
import java.util.SequencedMap;
import java.util.TreeMap;

SequencedMap<String, Integer> inventory = new TreeMap<>();
inventory.put("pear", 4);
inventory.put("apple", 7);
inventory.put("orange", 3);

System.out.println(inventory.firstEntry()); // apple=7
System.out.println(inventory.lastEntry());  // pear=4
System.out.println(inventory.reversed());   // reversed key order
~~~

TreeMap can provide firstEntry(), lastEntry(), the views, and reversed() in comparator order. However, putFirst() and putLast() cannot force a key into an arbitrary position while preserving the sorting invariant, so these operations are unsupported and may throw UnsupportedOperationException. Use put() to add or update a mapping.

This shows that sequenced is not synonymous with insertion-ordered. It means that encounter order is well-defined and can be observed or reversed through a common API.

## 8. Handling empty collections and unsupported operations

The methods for retrieving or removing elements at either end of a SequencedCollection behave as follows when the collection is empty:

- getFirst() and getLast() throw NoSuchElementException if there are no elements.
- removeFirst() and removeLast() also throw NoSuchElementException if the collection is empty.
- firstEntry(), lastEntry(), pollFirstEntry(), and pollLastEntry() return null if the map has no corresponding mapping.

Do not use null to infer that a map is definitely empty if the implementation allows null values; check the entry result or map state according to your required logic.

Mutating operations such as addFirst(), addLast(), removeFirst(), removeLast(), putFirst(), and putLast() may throw UnsupportedOperationException when the implementation or view does not support modification. SortedSet and SortedMap are typical examples where operations that force first/last placement are incompatible with comparator ordering. Unmodifiable collections or read-only views also disallow modification.

Therefore, a SequencedCollection or SequencedMap reference type does not by itself guarantee that all mutating operations are supported. Check the implementation contract and modifiability of the specific collection.

## 9. When should each interface be used?

| Need | Type to use |
|---|---|
| Ordered sequence of elements, duplicates allowed | SequencedCollection |
| Set without duplicate elements that needs first/last order | SequencedSet |
| Key-value mapping with a defined encounter order | SequencedMap |
| Need to preserve element insertion order | LinkedHashSet via SequencedSet |
| Need to preserve mapping insertion order | LinkedHashMap via SequencedMap |
| Need comparator order and first/last operations | TreeSet or TreeMap via sequenced interfaces |
| Need reverse traversal without copying data | reversed() |

When designing an API, declare parameter types at the sequenced interface level if the logic only needs the ordering contract and two-ended operations. Choose the concrete implementation based on insertion order, sorting, performance, and modifiability requirements.

## 10. Key takeaways

- SequencedCollection, SequencedSet, and SequencedMap are standard APIs starting in Java 21.
- SequencedCollection standardizes first/last operations and reverse-ordered views.
- SequencedSet preserves the no-duplicates rule of Set.
- SequencedMap provides operations on the first/last mappings along with ordered key, value, and entry views.
- Encounter order can be insertion order, access order, or comparator order; not every sequenced collection is insertion-ordered.
- reversed() returns a reverse-ordered view, not an independent copy.
- Empty collections, unmodifiable collections, and sorted collections have their own limitations for retrieving, removing, or inserting at either end.

Sequenced interfaces help Java code clearly express the order an application relies on, while providing the same way to operate on both ends across different data structures.
