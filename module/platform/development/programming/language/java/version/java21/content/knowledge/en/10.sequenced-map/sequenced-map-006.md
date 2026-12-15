# sequencedKeySet, sequencedValues, and sequencedEntrySet

In Java 21, SequencedMap provides three methods to obtain ordered views of keys, values, and entries: sequencedKeySet(), sequencedValues(), and sequencedEntrySet(). Each view preserves the same encounter order as the map, while exposing first/last and reverse-order operations through the corresponding sequenced interfaces.

These views are connected to the backing map. When the map changes, the contents and order observed by the view also change; when a supported removal operation is performed through a view, the corresponding mapping is removed from the map.

## 1. The Three Views and Return Types

The three methods have different return types because keys, values, and entries have distinct rules:

| Method | Return type | Characteristics |
|---|---|---|
| sequencedKeySet() | SequencedSet<K> | Set of unique keys in the map's encounter order |
| sequencedValues() | SequencedCollection<V> | Values in encounter order; values may be duplicated |
| sequencedEntrySet() | SequencedSet<Map.Entry<K, V>> | Set of entries in encounter order; each key appears at most once |

All three methods belong to java.util.SequencedMap, available since Java 21. The difference from keySet(), values(), and entrySet() is that the return types of the sequenced methods directly express the ordering contract and allow calling operations from SequencedSet or SequencedCollection.

All three views use the same order defined by the map. If the map is a LinkedHashMap in insertion order, they reflect insertion order. If the map is a TreeMap, they reflect key order by comparator. Therefore, the order of the views is not always the order in which put calls were made.

## 2. Obtaining and Iterating Over the Views

The following example uses LinkedHashMap so the encounter order is easy to observe:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedCollection;
import java.util.SequencedMap;
import java.util.SequencedSet;

public class SequencedMapViews {
    public static void main(String[] args) {
        SequencedMap<String, Integer> scores = new LinkedHashMap<>();
        scores.put("An", 9);
        scores.put("Binh", 8);
        scores.put("Chi", 10);

        SequencedSet<String> keys = scores.sequencedKeySet();
        SequencedCollection<Integer> values = scores.sequencedValues();
        SequencedSet<Map.Entry<String, Integer>> entries =
                scores.sequencedEntrySet();

        System.out.println(keys);    // [An, Binh, Chi]
        System.out.println(values);  // [9, 8, 10]
        System.out.println(entries); // [An=9, Binh=8, Chi=10]

        System.out.println(keys.getFirst());     // An
        System.out.println(values.getLast());    // 10
        System.out.println(entries.getFirst());  // An=9
    }
}
~~~

keys and entries are sets, so they contain no duplicate elements according to Set rules. values is a collection, not a set: if multiple keys map to the same value, that value appears multiple times in the view.

The views can also be iterated using a loop or Stream like standard collections. The iteration order is the map's encounter order at the time of iteration.

## 3. Operations at the Beginning and End

Because the return types are sequenced, you can use first/last methods on each view:

~~~java
SequencedSet<String> keys = scores.sequencedKeySet();
SequencedCollection<Integer> values = scores.sequencedValues();
SequencedSet<Map.Entry<String, Integer>> entries =
        scores.sequencedEntrySet();

String firstKey = keys.getFirst();
Integer lastValue = values.getLast();
Map.Entry<String, Integer> firstEntry = entries.getFirst();

System.out.println(firstKey);
System.out.println(lastValue);
System.out.println(firstEntry);
~~~

Removal operations at both ends also affect the backing map:

~~~java
String removedKey = keys.removeFirst();
Integer removedValue = values.removeLast();
Map.Entry<String, Integer> removedEntry = entries.removeFirst();
~~~

Each of the statements above removes the corresponding element from the view and deletes the associated mapping from the map. With sequencedValues(), if multiple entries have the same value, removeFirst() or removeLast() removes the mapping corresponding to the first or last occurrence of that value in encounter order.

The removal statements in the example are separate operations. When run sequentially on the same map, each statement sees the order and contents resulting from the previous statement's changes.

## 4. The Views Are Backed Views

A view is not an independent copy. You can hold a view and continue updating the map:

~~~java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 9);
scores.put("Binh", 8);

SequencedSet<String> keys = scores.sequencedKeySet();
SequencedCollection<Integer> values = scores.sequencedValues();

scores.putLast("Chi", 10);

System.out.println(keys);   // [An, Binh, Chi]
System.out.println(values); // [9, 8, 10]

keys.remove("Binh");

System.out.println(scores); // {An=9, Chi=10}
~~~

When inserting or updating a mapping through the map, the views reflect those changes. When removing a key through keys, the corresponding mapping is removed from scores, and the values and entry views reflect the result as well.

This is useful when a method only needs to read or remove keys, values, or entries in order without needing to receive or directly manipulate the entire map.

## 5. Reversing Order with reversed()

Sequenced views have a reversed() method. This method returns a view in the reverse encounter order and remains linked to the original data structure:

~~~java
SequencedSet<String> keys = scores.sequencedKeySet();
SequencedCollection<Integer> values = scores.sequencedValues();
SequencedSet<Map.Entry<String, Integer>> entries =
        scores.sequencedEntrySet();

System.out.println(keys.reversed());
System.out.println(values.reversed());
System.out.println(entries.reversed());
~~~

For a map with order [An, Binh, Chi], the reversed views observe keys [Chi, Binh, An], values, and entries in the corresponding order. There is no need to copy elements into a new collection just to iterate in reverse.

The map also has reversed(). The reversed view of the map and the reversed views of keys, values, and entries all express the same encounter order direction:

~~~java
SequencedMap<String, Integer> reverseMap = scores.reversed();

System.out.println(reverseMap.sequencedKeySet());
System.out.println(reverseMap.sequencedValues());
System.out.println(reverseMap.sequencedEntrySet());
~~~

Because these are views, supported modifications through a reversed view still affect the backing map. The first/last direction is interpreted according to the order exposed by the view.

## 6. Modifying Data Through the Map and Through Views

Views allow observing and removing elements, but do not provide enough data to construct a new mapping. Consequently, adding elements through the views is not supported:

~~~java
keys.add("Dung"); // UnsupportedOperationException
values.add(7);    // UnsupportedOperationException
entries.add(Map.entry("Dung", 7)); // UnsupportedOperationException
~~~

To add a mapping, call put, putFirst, or putLast on the map. To replace a key's value, call put(key, newValue):

~~~java
scores.putLast("Dung", 7);
scores.put("An", 10);
~~~

After these statements, any retained views reflect the new contents and encounter order. With sequencedEntrySet(), you should not rely on Map.Entry.setValue() to modify the map because support for that operation depends on the contract of the returned entry. Calling map.put(key, value) is the clear way to update a mapping.

Removal operations through views may still be unsupported if the backing map is an immutable map or a read-only view. A sequenced return type does not imply that the map is modifiable.

## 7. Duplicate Values and Removal Operations

One point to note is that sequencedValues() is a SequencedCollection, not a SequencedSet. A map can have multiple keys sharing the same value:

~~~java
SequencedMap<String, String> states = new LinkedHashMap<>();
states.put("job-1", "READY");
states.put("job-2", "RUNNING");
states.put("job-3", "READY");

SequencedCollection<String> values = states.sequencedValues();
System.out.println(values); // [READY, RUNNING, READY]

values.removeFirst();
System.out.println(states); // {job-2=RUNNING, job-3=READY}
~~~

removeFirst() removes the first occurrence of READY in encounter order, namely the entry with key job-1. The job-3 entry remains. Similarly, removeLast() removes the last occurrence of the selected value.

When you need to know exactly which key will be removed, operate through sequencedEntrySet() or obtain the key at the beginning/end and call map.remove(key). You should not infer the key solely from a value if values may be duplicated.

## 8. Notes on Ordering and Map State

- **Order depends on the implementation:** LinkedHashMap uses insertion order, LinkedHashMap configured with access-order can change encounter order after access operations, and TreeMap sorts by key comparator.
- **Views do not freeze the order:** when the backing map changes, the view continues to reflect the new state. Do not treat a view as a snapshot at the time the method was called.
- **No adding through views:** key set, values, and entry set cannot create a new mapping on their own; add through the map.
- **Removal depends on modifiability:** immutable maps or read-only views do not support removal through views.
- **Empty collections:** the getFirst() and getLast() methods of a view throw NoSuchElementException if the view has no elements.
- **Values can duplicate:** sequencedValues() retains each occurrence in order and does not deduplicate values.

With TreeMap, sequenced views follow comparator order. Reversing a view flips the iteration direction; it does not turn the map into an insertion-order map.

## 9. Choosing a View by Purpose

| Purpose | Appropriate view |
|---|---|
| Iterate over or retrieve the first/last key | sequencedKeySet() |
| Iterate over values in order, including duplicates | sequencedValues() |
| Process keys and values together in order | sequencedEntrySet() |
| Remove the first/last key | sequencedKeySet().removeFirst() or removeLast() |
| Remove the first/last occurrence of a value | sequencedValues().removeFirst() or removeLast() |
| Remove the first/last mapping and receive both key and value | sequencedEntrySet().removeFirst() or removeLast() |
| Iterate in reverse | Call reversed() on the view or map |
| Insert or update a mapping | Call put, putFirst, or putLast on the map |

When an API only needs to work with an ordered list of keys, sequence of values, or set of entries, accept the corresponding view type directly. This keeps the code's intent clear and takes advantage of the first/last operations standardized by SequencedMap since Java 21.
