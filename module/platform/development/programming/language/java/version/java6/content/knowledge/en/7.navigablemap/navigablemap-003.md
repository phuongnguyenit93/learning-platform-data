# Key-Returning Query Variants in NavigableMap

## 1. When You Only Need to Know Which Key Matches

`NavigableMap<K, V>` stores key–value mappings according to an ordering of **keys**. In addition to finding an entry containing both key and value, it provides methods that return only the key matching a query target:

```java
K lowerKey(K key);
K floorKey(K key);
K ceilingKey(K key);
K higherKey(K key);
```

These are illustrative API signatures. The return type is `K`, not `V`, and not `Map.Entry<K, V>`.

For example, consider a tier table where keys are minimum scores and values are tier names. If you only need to know which score threshold has been reached to highlight it in the UI, `floorKey(score)` gives the result directly. If the tier name is also needed, you can choose an entry-returning query to express that requirement properly.

The key-returning variants remain part of the current API; see [NavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

## 2. Four Relations to Distinguish

With the natural ordering of integer keys:

| Method | Finds key k | When no key matches |
| --- | --- | --- |
| `lowerKey(x)` | Greatest key satisfying `k < x` | `null` |
| `floorKey(x)` | Greatest key satisfying `k <= x` | `null` |
| `ceilingKey(x)` | Least key satisfying `k >= x` | `null` |
| `higherKey(x)` | Least key satisfying `k > x` | `null` |

`floor/ceiling` allow equality with the target; `lower/higher` exclude equality. All four observe the data without removing keys from the map and without modifying mappings. Each method's contract is specified in [NavigableMap: key-returning queries](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

Suppose the keys are `[0, 50, 100, 200]`:

- For target 135, which is not in the map: `lowerKey` and `floorKey` are both 100; `ceilingKey` and `higherKey` are both 200.
- For target 100, which already exists: `lowerKey` is 50, `floorKey` is 100, `ceilingKey` is 100, and `higherKey` is 200.

The query target does not have to be an existing key. It only needs to be valid with respect to the map's comparison rule.

## 3. Choosing by Program Intent

### Level Reached: floorKey

If each key is the **minimum score to enter a tier**, `floorKey(score)` finds the highest threshold not exceeding the current score.

With 135 points, the threshold is 100. `ceilingKey(135)` instead finds 200, which may be an unattained target; using the wrong method will assign the wrong tier.

### Next Milestone: higherKey or ceilingKey

If "next" must be distinct from and higher than the target under consideration, use `higherKey`. If "from this milestone onward" allows the milestone itself, use `ceilingKey`.

For example, at key 100:

- Milestone not lower than 100: `ceilingKey(100)` is 100.
- Milestone higher than 100: `higherKey(100)` is 200.

### Previous Milestone: lowerKey or floorKey

Similarly, "before the milestone" is a strict relation; "not after the milestone" allows equality. With ordered timestamps or versions, picking the wrong inequality sign is a boundary bug that may stay hidden if tests only use targets between two keys.

`ceilingKey` does not mean "nearest key by distance". It searches only in one direction. If you truly need the smallest distance, you must examine both sides along with a rule for ties in distance.

## 4. Complete Example Running on Java 17+

Save the file as `NavigableMapKeyQueries.java`:

```java
import java.util.NavigableMap;
import java.util.NoSuchElementException;
import java.util.TreeMap;

public class NavigableMapKeyQueries {
    private static void printNeighbors(NavigableMap<Integer, String> map,
                                       int query) {
        System.out.println(query
                + " -> lower=" + map.lowerKey(query)
                + ", floor=" + map.floorKey(query)
                + ", ceiling=" + map.ceilingKey(query)
                + ", higher=" + map.higherKey(query));
    }

    private static void showEmptyEndpoint(NavigableMap<Integer, String> map,
                                          boolean first) {
        String name = first ? "firstKey" : "lastKey";
        try {
            Integer key = first ? map.firstKey() : map.lastKey();
            System.out.println("empty " + name + "=" + key);
        } catch (NoSuchElementException expected) {
            System.out.println("empty " + name + "=NoSuchElementException");
        }
    }

    public static void main(String[] args) {
        NavigableMap<Integer, String> levels = new TreeMap<>();
        levels.put(0, "basic");
        levels.put(50, "bronze");
        levels.put(100, "silver");
        levels.put(200, "gold");

        System.out.println("keys=" + levels.navigableKeySet());
        for (int query : new int[] {-5, 0, 35, 50, 135, 200, 250}) {
            printNeighbors(levels, query);
        }

        Integer reached = levels.floorKey(135);
        if (reached != null) {
            System.out.println("reached key=" + reached);
            System.out.println("reached value=" + levels.get(reached));
        }
        System.out.println("firstKey=" + levels.firstKey());
        System.out.println("lastKey=" + levels.lastKey());
        System.out.println("size after queries=" + levels.size());

        NavigableMap<Integer, String> descending = levels.descendingMap();
        System.out.println("descending keys=" + descending.navigableKeySet());
        printNeighbors(descending, 135);
        printNeighbors(descending, 100);

        NavigableMap<Integer, String> middle =
                levels.subMap(50, true, 200, false);
        System.out.println("middle keys=" + middle.navigableKeySet());
        System.out.println("middle floorKey(40)=" + middle.floorKey(40));
        System.out.println("middle ceilingKey(150)=" + middle.ceilingKey(150));

        NavigableMap<Integer, String> nullableValues = new TreeMap<>();
        nullableValues.put(10, null);
        Integer found = nullableValues.floorKey(10);
        System.out.println("null-value key=" + found);
        System.out.println("null-value value=" + nullableValues.get(found));
        System.out.println("null-value containsKey="
                + nullableValues.containsKey(found));

        NavigableMap<Integer, String> empty = new TreeMap<>();
        System.out.println("empty floorKey=" + empty.floorKey(10));
        System.out.println("empty ceilingKey=" + empty.ceilingKey(10));
        showEmptyEndpoint(empty, true);
        showEmptyEndpoint(empty, false);
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 NavigableMapKeyQueries.java
java NavigableMapKeyQueries
```

Exact output:

```text
keys=[0, 50, 100, 200]
-5 -> lower=null, floor=null, ceiling=0, higher=0
0 -> lower=null, floor=0, ceiling=0, higher=50
35 -> lower=0, floor=0, ceiling=50, higher=50
50 -> lower=0, floor=50, ceiling=50, higher=100
135 -> lower=100, floor=100, ceiling=200, higher=200
200 -> lower=100, floor=200, ceiling=200, higher=null
250 -> lower=200, floor=200, ceiling=null, higher=null
reached key=100
reached value=silver
firstKey=0
lastKey=200
size after queries=4
descending keys=[200, 100, 50, 0]
135 -> lower=200, floor=200, ceiling=100, higher=100
100 -> lower=200, floor=100, ceiling=100, higher=50
middle keys=[50, 100]
middle floorKey(40)=null
middle ceilingKey(150)=null
null-value key=10
null-value value=null
null-value containsKey=true
empty floorKey=null
empty ceilingKey=null
empty firstKey=NoSuchElementException
empty lastKey=NoSuchElementException
```

### Things to Check in the Output

The number of mappings after all queries is still 4. Key-returning methods do not remove data.

When the target is exactly 50 or 200, the two inclusive methods return that target itself. When the target is 35 or 135, the pair of results on each side match because no key equals the target.

At the two ends outside the data, only the side where keys still exist has a result. For example, target -5 has no lower key, but has a key not less than it, which is 0.

## 5. firstKey and lastKey: Two Endpoints Without a Query Target

`NavigableMap` also inherits `firstKey()` and `lastKey()` from `SortedMap`:

- `firstKey()`: the first key according to the map's order.
- `lastKey()`: the last key according to the map's order.
- Both throw `NoSuchElementException` when the map is empty.

They take no arguments. Do not infer from `floorKey`'s rule that every key-returning query signals emptiness with `null`. See [SortedMap.firstKey/lastKey](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedMap.html).

In the natural-order example, the two endpoints are 0 and 200. With reversed order, the two endpoints change according to the map's order. They also only read data.

If you need to retrieve and remove the first/last mapping, the corresponding entry-returning APIs are `pollFirstEntry()` or `pollLastEntry()`. There is no `pollFirstKey()` method on the `NavigableMap` interface.

## 6. Returning a Key Differs from Returning a Value or Entry

Consider the mapping:

```text
100 -> silver
```

`floorKey(135)` returns 100. Only then does `get(100)` return `"silver"`.

When both key and value are needed, an entry query can be clearer. Illustrative snippet, assuming `levels` is `NavigableMap<Integer, String>`:

```java
java.util.Map.Entry<Integer, String> entry = levels.floorEntry(135);
if (entry != null) {
    Integer threshold = entry.getKey();
    String levelName = entry.getValue();
    // Su dung ca nguong va ten hang.
}
```

Entries returned from navigation queries describe the mapping at the time of the call; they are not a way to automatically track subsequent changes. The `NavigableMap` documentation describes these entries as snapshots of mappings and notes that they do not support modifying the map via `setValue`. See [NavigableMap entry contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

There is no need to force every query to return an entry if only the key is used. Choose the return form matching the data the caller actually needs.

## 7. Distinguishing Two Kinds of Null

### No Matching Key

In a map without null keys, `floorKey(-5)` returning null means no key satisfies the search relation.

You must check before auto-unboxing:

```java
// levels la NavigableMap<Integer, String>.
Integer key = levels.floorKey(-5);
if (key != null) {
    int threshold = key;
    // Dung threshold.
}
```

Writing `int key = levels.floorKey(-5);` can throw `NullPointerException` due to unboxing null.

### Key Exists but Mapped Value Is Null

In the program, the `nullableValues` map contains `10 -> null`. `floorKey(10)` still returns 10 because the key exists; `get(10)` returns null because that is the stored value.

Therefore, `get(key) == null` does not always prove the key is absent if the map permits null values. `containsKey` can distinguish the two under controlled access state. See [Map.get](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#get(java.lang.Object)).

In a design that allows null keys via a suitable comparator, returning a null key can also be ambiguous with not finding a key. To keep the meaning "null means no result" simple, the examples use non-null keys and `TreeMap` with natural ordering.

Do not apply `TreeMap`'s support for null values to every other implementation of `NavigableMap`; you must check the specific class contract.

## 8. Reversed Order and Ranges Change Results

### Querying on descendingMap

The reversed view of the example has the key order:

```text
200, 100, 50, 0
```

For target 135:

- `floorKey(135)` returns 200.
- `ceilingKey(135)` returns 100.

This is not a bug: the relations are evaluated according to the comparator of the map being called. For target 100, `lowerKey(100)` is 200, while `higherKey(100)` is 50.

If business code needs "the highest arithmetic threshold reached", ensure the map uses an appropriate order. Do not switch to a reversed view and keep the arithmetic interpretation of the method names. See [NavigableMap.descendingMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

### Querying on subMap

In the program:

```java
NavigableMap<Integer, String> middle =
        levels.subMap(50, true, 200, false);
```

The view contains only keys `[50, 100]`. Therefore:

- `middle.floorKey(40)` returns null; key 0 of the backing map is outside the view.
- `middle.ceilingKey(150)` returns null; key 200 is excluded by the upper bound.

Queries do not automatically cross the range boundary to fetch keys from the backing map. A null result on a view does not prove the backing map has no matching neighbor.

## 9. Notes for Real-World Code

### Keys Must Be Comparable

`TreeMap` sorts by natural ordering or a configured comparator. The query target must be valid for that rule; non-comparable types or unsupported nulls can cause exceptions. The comparator must also be designed consistently with `equals` to fully comply with the map contract. See [TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

### Returning a Key Does Not Reserve or Lock Data

After `K key = map.floorKey(x)`, the map does not guarantee that key will continue to exist indefinitely. If an intervening change occurs, a later `get(key)` might read a new value or find the mapping gone.

`TreeMap` is not synchronized. Multi-threaded code needs an appropriate access protocol; replacing a key query with an entry query does not turn `TreeMap` into a thread-safe structure either.

### Do Not Use Neighbor Queries to Replace Every Traversal

Navigation methods express locating a key around a target. When you want to traverse all keys, iterating over `navigableKeySet()` or a range view is usually clearer than repeatedly calling `higherKey`.

Likewise, finding a key strictly equal to an input is a job for `containsKey` or `get`; `floorKey` finding a key does not mean the input itself existed in the map.

## 10. Testing and Practice

A test suite should include targets equal to a key, lying between two keys, lower than all keys, higher than all keys, and an empty map. With custom orderings or bounded views, dedicated test cases must cover them.

1. With keys `[10, 30, 60]`, compute the four results for targets 30 and 31 before running.
2. Create a map where key 30 maps to null. Explain why `floorKey(31)` still produces a result even though `get` returns null.
3. Obtain `subMap(10, false, 60, false)`, query `lowerKey(30)` and `higherKey(30)`. Compare with the backing map.
4. Write a function selecting the threshold for "reached", then change the requirement to "next higher target". Keep a test case equal to the threshold to catch using the wrong equality condition.
5. For a `descendingMap`, write out the key order first and then predict the results. Explain them using the comparator, not merely arithmetic magnitude.
