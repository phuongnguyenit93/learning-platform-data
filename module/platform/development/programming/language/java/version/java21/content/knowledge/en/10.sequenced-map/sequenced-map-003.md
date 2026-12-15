# firstEntry, lastEntry, and Results When the Map Is Empty

In Java 21, `SequencedMap<K, V>` represents a map with a well-defined **encounter order** and allows accessing mappings at both ends. The two methods `firstEntry()` and `lastEntry()` return the first or last mapping according to that order. If the map is empty, both return `null`.

The returned value is an unmodifiable `Map.Entry` snapshot that cannot be modified using `setValue()`. Calling `firstEntry()` or `lastEntry()` only reads the mapping without removing it from the map. If you need to retrieve and simultaneously remove the mapping at one end, use `pollFirstEntry()` or `pollLastEntry()`.

`firstEntry()` and `lastEntry()` were already present on `NavigableMap` previously. What is new in Java 21 is that `SequencedMap` brings two-ended access into a common interface for ordered maps, including `LinkedHashMap`.

## 1. SequencedMap and Encounter Order

`SequencedMap<K, V>` belongs to `java.util`, extends `Map<K, V>`, and specifies the iteration order of mappings. This order determines which mapping is considered first and which mapping is considered last.

Some related implementations and map types:

- `LinkedHashMap<K, V>` maintains encounter order. By default, it is the insertion order of mappings; constructors with `accessOrder = true` can maintain access order.
- `SortedMap<K, V>` and `NavigableMap<K, V>` maintain order according to the natural ordering of keys or a provided `Comparator`. `TreeMap` is a common implementation.
- `HashMap<K, V>` does not implement `SequencedMap`; you should not rely on its iteration order to determine the first or last mapping.

Therefore, "first" and "last" do not necessarily have the same meaning across all implementations. For a default `LinkedHashMap`, they are the mappings by insertion order. For an access-order `LinkedHashMap`, encounter order reflects the current access order. For `TreeMap`, first and last depend on key ordering by comparator.

## 2. Syntax and Contract of firstEntry/lastEntry

The two methods have the signatures:

```java
Map.Entry<K, V> firstEntry();
Map.Entry<K, V> lastEntry();
```

- `firstEntry()` returns the first mapping according to encounter order.
- `lastEntry()` returns the last mapping according to encounter order.
- If the map is empty, both return `null`.
- If the map has at least one mapping, the method returns a non-null `Map.Entry`, even if the key or value of that mapping is `null` and the implementation permits nulls.
- The returned entry is an unmodifiable snapshot; `setValue()` is not supported.
- Both methods do not modify the map.

Example with `LinkedHashMap`:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

public class SequencedMapEndsDemo {
    public static void main(String[] args) {
        SequencedMap<String, Integer> stock = new LinkedHashMap<>();
        stock.put("apple", 12);
        stock.put("orange", 8);
        stock.put("pear", 5);

        Map.Entry<String, Integer> first = stock.firstEntry();
        Map.Entry<String, Integer> last = stock.lastEntry();

        System.out.println(first.getKey() + " = " + first.getValue());
        System.out.println(last.getKey() + " = " + last.getValue());
        System.out.println(stock);
    }
}
```

Output:

```text
apple = 12
pear = 5
{apple=12, orange=8, pear=5}
```

The map still retains all three mappings after both calls. Because the variable is declared as `SequencedMap`, the compiler recognizes `firstEntry()` and `lastEntry()` through the interface type.

## 3. Behavior When the Map Is Empty

Unlike `SequencedCollection.getFirst()` and `getLast()`, the two methods of `SequencedMap` do not throw `NoSuchElementException` when the map is empty. They return `null`:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

public class EmptySequencedMapDemo {
    public static void main(String[] args) {
        SequencedMap<String, Integer> stock = new LinkedHashMap<>();

        Map.Entry<String, Integer> first = stock.firstEntry();
        Map.Entry<String, Integer> last = stock.lastEntry();

        System.out.println(first); // null
        System.out.println(last);  // null
    }
}
```

When an empty map is a valid state, check for a null result before accessing the key or value:

```java
static <K, V> void printEnds(SequencedMap<K, V> map) {
    Map.Entry<K, V> first = map.firstEntry();
    if (first == null) {
        System.out.println("Empty map");
        return;
    }

    Map.Entry<K, V> last = map.lastEntry();
    System.out.println("First: " + first.getKey() + " -> " + first.getValue());
    System.out.println("Last: " + last.getKey() + " -> " + last.getValue());
}
```

If an empty map represents invalid input data, you can throw a business exception at the appropriate layer. If an empty map is normal, returning or displaying an empty state is usually clearer. Do not call `getKey()` or `getValue()` before confirming the entry is non-null.

## 4. Distinguishing an Empty Map from a Mapping with Null Key/Value

Some implementations such as `LinkedHashMap` allow null keys and null values. Therefore, you must not confuse an entry containing null with the empty-map case.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

SequencedMap<String, String> values = new LinkedHashMap<>();
values.put(null, null);

Map.Entry<String, String> first = values.firstEntry();

System.out.println(values.isEmpty());       // false
System.out.println(first == null);         // false
System.out.println(first.getKey());        // null
System.out.println(first.getValue());      // null
```

The map has one mapping, so `firstEntry()` returns a non-null `Map.Entry` object. The key and value inside the entry may be null. The condition `entry == null` indicates that the map has no first/last mapping; it does not indicate a null key or value.

Not every implementation allows nulls. `TreeMap` with natural ordering does not accept null keys; support for null values depends on the implementation. Always examine the contract of the specific map rather than inferring from the general interface.

## 5. The Returned Entry Is a Snapshot, Not a Way to Modify the Map

`firstEntry()` and `lastEntry()` return an entry snapshot at the time of the call. Do not use `setValue()` to update the mapping:

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 9);

Map.Entry<String, Integer> first = scores.firstEntry();

// Unsupported: entry snapshot does not allow setValue.
// first.setValue(10); // throws UnsupportedOperationException

// Update the map using the map's API:
scores.put("An", 10);
```

An entry snapshot holds the key/value observed at the time the entry was retrieved. If the map changes afterward, you should not treat the old entry as a live view of the current mapping. Call `firstEntry()` or `lastEntry()` again if you need to observe the new state.

## 6. Distinguishing firstEntry/lastEntry from pollFirstEntry/pollLastEntry

The two pairs of methods serve different purposes:

| Method | Result | Removes mapping from map? | When map is empty |
|---|---|---|---|
| `firstEntry()` | First entry | No | Returns `null` |
| `lastEntry()` | Last entry | No | Returns `null` |
| `pollFirstEntry()` | First entry | Yes | Returns `null` |
| `pollLastEntry()` | Last entry | Yes | Returns `null` |

Example of retrieving and removing the first mapping:

```java
SequencedMap<String, Integer> queue = new LinkedHashMap<>();
queue.put("job-1", 1);
queue.put("job-2", 2);

Map.Entry<String, Integer> peeked = queue.firstEntry();
System.out.println(peeked); // job-1=1
System.out.println(queue.size()); // 2

Map.Entry<String, Integer> removed = queue.pollFirstEntry();
System.out.println(removed); // job-1=1
System.out.println(queue.size()); // 1
```

The name `poll` denotes an operation that removes an element from the map, so only use it when you want to remove the mapping. If you only need to inspect the first/last mapping, use `firstEntry()` or `lastEntry()` to leave the data intact.

## 7. Using with LinkedHashMap and TreeMap

### LinkedHashMap

`LinkedHashMap` is a common choice when you need to preserve mapping order by insertion time:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, String> headers = new LinkedHashMap<>();
headers.put("Content-Type", "application/json");
headers.put("Accept", "application/json");
headers.put("Cache-Control", "no-cache");

System.out.println(headers.firstEntry()); // Content-Type=application/json
System.out.println(headers.lastEntry());  // Cache-Control=no-cache
```

`LinkedHashMap` can also be created in access-order mode. In that case, encounter order changes according to the access operations defined by `LinkedHashMap`, so first/last reflect the current order rather than the initial insertion order. If business logic requires stable insertion order, use the default insertion-order mode.

### TreeMap

`TreeMap` maintains mappings in key order. When viewed through `SequencedMap`, the first/last methods retrieve mappings at the two ends of the sorted order:

```java
import java.util.SequencedMap;
import java.util.TreeMap;

SequencedMap<Integer, String> priorities = new TreeMap<>();
priorities.put(30, "Low");
priorities.put(10, "High");
priorities.put(20, "Normal");

System.out.println(priorities.firstEntry()); // 10=High
System.out.println(priorities.lastEntry());  // 30=Low
```

First and last here are determined by natural ordering or a comparator, not the order of `put` calls. `TreeMap` also already had `firstEntry()` and `lastEntry()` via `NavigableMap`; Java 21 allows using these sequenced operations through the common `SequencedMap` type.

## 8. Working Through the SequencedMap Type and reversed()

When a method needs to accept multiple kinds of maps with encounter order, declare the parameter as `SequencedMap<K, V>`:

```java
static <K, V> void logEnds(SequencedMap<K, V> map) {
    Map.Entry<K, V> first = map.firstEntry();
    Map.Entry<K, V> last = map.lastEntry();

    if (first == null) {
        System.out.println("No mappings");
        return;
    }

    System.out.println("First: " + first);
    System.out.println("Last: " + last);
}
```

The method can accept `LinkedHashMap`, `TreeMap`, or another implementation that implements `SequencedMap`. A variable declared as `Map<K, V>` cannot directly call `firstEntry()` and `lastEntry()`, because `Map` does not declare these two methods. Declare variables with the interface that reflects the exact capabilities the method needs.

`SequencedMap.reversed()` provides a view with reversed encounter order. The first mapping of the reversed view corresponds to the last mapping of the original map:

```java
SequencedMap<String, Integer> values = new LinkedHashMap<>();
values.put("A", 1);
values.put("B", 2);
values.put("C", 3);

SequencedMap<String, Integer> reversed = values.reversed();

System.out.println(values.firstEntry());   // A=1
System.out.println(values.lastEntry());    // C=3
System.out.println(reversed.firstEntry()); // C=3
System.out.println(reversed.lastEntry());  // A=1
```

`reversed()` returns a view; it does not create an independent copy. Supported modifications through the view are reflected on the original map. If you only need the last mapping, calling `lastEntry()` directly is usually simpler than creating a reversed view and taking `firstEntry()`.

## 9. Common Errors and How to Handle Them

| Situation | Cause | How to handle |
|---|---|---|
| `firstEntry()` returns null | Map is empty | Check for a null entry before calling `getKey()` or `getValue()` |
| `lastEntry()` returns null | Map is empty | Handle the case where there is no last mapping |
| Confusing a null entry with a null key/value | Checking the data inside the entry instead of checking the entry itself | Check `entry == null`; the entry can be non-null even when key or value is null |
| `cannot find symbol: firstEntry()` | Variable declared as `Map` or compiler older than Java 21 for `SequencedMap` | Use `SequencedMap` or `NavigableMap` appropriately and JDK 21 |
| Mapping disappears after reading | Called `pollFirstEntry()` or `pollLastEntry()` | Use `firstEntry()`/`lastEntry()` if you only need to read |
| `setValue()` throws `UnsupportedOperationException` | Returned entry is an unmodifiable snapshot | Update the mapping with `map.put(key, value)` or an appropriate mutating API |
| First/last does not match insertion order | Map uses a comparator or access-order | Identify the implementation's encounter order and configure accordingly |

If the map can be modified concurrently by other threads, an entry snapshot only reflects the state at the time of the call. Checking `isEmpty()` followed by retrieving the entry does not automatically form an atomic operation; synchronization or an appropriate concurrency mechanism is required based on application needs.

## 10. Checklist When Using firstEntry/lastEntry

- The declared variable type supports `SequencedMap` or `NavigableMap`.
- You understand the encounter order: insertion order, access order, or comparator order.
- Check whether the entry result is null before reading key/value if the map may be empty.
- Distinguish a null entry (empty map) from an entry containing a null key or value.
- Remember that the returned entry is a snapshot that cannot be modified with `setValue()`.
- Use `firstEntry()`/`lastEntry()` to read and `pollFirstEntry()`/`pollLastEntry()` to retrieve and simultaneously remove.
- Do not assume a map declared as `Map<K, V>` can call `SequencedMap` APIs.
- Consider synchronization if the map may be modified concurrently.

`firstEntry()` and `lastEntry()` provide a way to read mappings at both ends of a sequenced map. When the map is empty, both return `null`; when the map has a mapping containing a null key or value, the entry is still a non-null object. Properly distinguishing these two states, understanding snapshots, and choosing correctly between read operations and poll operations help avoid bugs when working with `SequencedMap` in Java 21.
