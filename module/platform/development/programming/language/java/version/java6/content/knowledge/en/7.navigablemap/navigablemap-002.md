# lowerEntry, floorEntry, ceilingEntry, and higherEntry

## 1. When You Need Both the Key and Data of a Neighboring Element

Suppose a service plan table has three keys by capacity tier:

```text
10 -> BASIC
20 -> PLUS
30 -> PRO
```

A customer enters 25. An exact lookup with `get(25)` finds no plan with the exact key 25. Yet the business logic might want:

- The largest plan not exceeding 25: key 20, value PLUS.
- The smallest plan providing at least 25: key 30, value PRO.

`NavigableMap<K,V>` supports neighbor queries ordered by key. The group of methods ending in `Entry` returns a **key–value pair**, letting you know both which key was selected and which data was selected.

Illustrative declaration inside a method:

```java
NavigableMap<Integer, String> plans = new TreeMap<>();
Map.Entry<Integer, String> candidate = plans.floorEntry(25);
```

You need to import `NavigableMap`, `TreeMap`, and `Map` from `java.util`. In this snippet the map is still empty, so `candidate` is `null`; the full program below populates data before querying.

A useful way to learn this is: **define the search side → decide whether equality with the target key is accepted → receive an Entry or no result → use the key and value according to business rules**. The APIs in this article still apply in modern Java; the standalone example uses Java 17 or later.

## 2. Four Methods Differ in Two Decisions

Suppose the map uses the ascending natural order of integer keys:

| Method | Condition on result key k with target x | Which candidate to pick among qualifying keys |
| --- | --- | --- |
| `lowerEntry(x)` | k < x | Greatest key |
| `floorEntry(x)` | k ≤ x | Greatest key |
| `ceilingEntry(x)` | k ≥ x | Least key |
| `higherEntry(x)` | k > x | Least key |

If no key qualifies, the method returns `null`. All four only search and read; they do not remove mappings. This contract is specified in [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

With the map at the beginning of the article:

| Query | lowerEntry | floorEntry | ceilingEntry | higherEntry |
| --- | --- | --- | --- | --- |
| Target 20, already in map | 10→BASIC | 20→PLUS | 20→PLUS | 30→PRO |
| Target 25, not in map | 20→PLUS | 20→PLUS | 30→PRO | 30→PRO |
| Target 5, before all keys | null | null | 10→BASIC | 10→BASIC |
| Target 35, after all keys | 30→PRO | 30→PRO | null | null |

Two pairs to remember:

- `lower/higher` exclude a key equal to the target.
- `floor/ceiling` allow a key equal to the target.

If you only test target 25, it might look as if `lowerEntry` behaves like `floorEntry`. Target 20 reveals the difference. Therefore, proper test cases must include both existing keys and targets lying between two keys.

## 3. Choosing the Right Method from the Business Question

### Not Exceeding a Limit

"Choose the plan with the highest key that does not exceed the budget" corresponds to `floorEntry(limit)`. If a key equal to the budget exists, it is eligible to be selected.

If the requirement is "must be strictly less than the limit", use `lowerEntry(limit)`.

### Meeting at Least a Level

"Choose the smallest plan with capacity sufficient for the requirement" corresponds to `ceilingEntry(required)`. If a plan has the exact required capacity, there is no need to jump to a larger plan.

If the requirement is "must be higher than this version", use `higherEntry(version)`.

### Effective Version by Timestamp

If the key is the effective start time and the value is the configuration, `floorEntry(time)` finds the configuration with the latest start time not after the queried time.

That reasoning is only sufficient if the business model specifies that a configuration remains effective until the next threshold or indefinitely. If there are expiration dates, outage windows, or revocation statuses, you must inspect additional fields in the Entry; finding the nearest preceding key alone does not prove the configuration is still valid.

### "Nearest" Must Have an Explicit Meaning

The four methods find neighbors by side and equality condition; they do not automatically choose the value with the smallest arithmetic distance across both sides. If you want "absolutely nearest", you must additionally define distance and tie-breaking rules and compare the qualifying candidates.

## 4. Reading an Entry Safely

`Map.Entry<K,V>` represents a key and value pair. Use `getKey()` to read the key and `getValue()` to read the value. Do not confuse these two fields just because they may share the same data type.

There are two distinct states:

1. `entry == null`: no key satisfies the requirement.
2. `entry != null` but `entry.getValue() == null`: a key was found, and that mapping currently holds a null value in a map implementation that permits nulls.

`TreeMap` allows null values. Therefore, do not use the value alone to conclude whether a mapping was found. See the specifications of [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

Illustrative snippet:

```java
Map.Entry<Integer, String> result = plans.ceilingEntry(25);
if (result == null) {
    System.out.println("Khong co goi phu hop");
} else {
    System.out.println("Khoa=" + result.getKey());
    System.out.println("Gia tri=" + result.getValue());
}
```

This snippet requires an initialized `plans` variable; do not call `getKey/getValue` before checking for null. If the key or value uses a boxed type such as `Integer`, also watch out for auto-unboxing, which can throw an error if the read value itself is null.

## 5. Complete Java Program

The example uses strings so the printed output is deterministic. The `show` method intentionally distinguishes `none` from an Entry whose value is null.

Save the file as `EntryNavigationDemo.java`:

```java
import java.util.Comparator;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class EntryNavigationDemo {
    static String show(Map.Entry<Integer, String> entry) {
        return entry == null
                ? "none"
                : entry.getKey() + ":" + entry.getValue();
    }

    public static void main(String[] args) {
        NavigableMap<Integer, String> plans = new TreeMap<>();
        plans.put(10, "BASIC");
        plans.put(20, "PLUS");
        plans.put(30, "PRO");

        System.out.println("get.25=" + plans.get(25));
        System.out.println("lower.20="
                + show(plans.lowerEntry(20)));
        System.out.println("floor.20="
                + show(plans.floorEntry(20)));
        System.out.println("ceiling.20="
                + show(plans.ceilingEntry(20)));
        System.out.println("higher.20="
                + show(plans.higherEntry(20)));
        System.out.println("floor.25="
                + show(plans.floorEntry(25)));
        System.out.println("ceiling.25="
                + show(plans.ceilingEntry(25)));
        System.out.println("floor.5="
                + show(plans.floorEntry(5)));
        System.out.println("ceiling.35="
                + show(plans.ceilingEntry(35)));
        System.out.println("size.after.lookups=" + plans.size());

        Map.Entry<Integer, String> saved = plans.floorEntry(25);
        plans.put(20, "PLUS_V2");
        System.out.println("saved=" + show(saved));
        System.out.println("fresh="
                + show(plans.floorEntry(25)));

        try {
            saved.setValue("EDITED");
        } catch (UnsupportedOperationException ex) {
            System.out.println("entry.setValue=UnsupportedOperationException");
        }

        plans.put(saved.getKey(), "EDITED");
        System.out.println("after.put="
                + show(plans.floorEntry(25)));

        plans.put(40, null);
        Map.Entry<Integer, String> withNull =
                plans.ceilingEntry(35);
        System.out.println("null.value.entry=" + show(withNull));
        System.out.println("null.value.is.absent="
                + (withNull == null));

        NavigableMap<Integer, String> descending =
                new TreeMap<>(Comparator.reverseOrder());
        descending.putAll(plans);
        System.out.println("descending.lower.20="
                + show(descending.lowerEntry(20)));
        System.out.println("descending.higher.20="
                + show(descending.higherEntry(20)));

        NavigableMap<Integer, String> empty = new TreeMap<>();
        System.out.println("empty.floor="
                + show(empty.floorEntry(20)));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 EntryNavigationDemo.java
java EntryNavigationDemo
```

Stdout:

```text
get.25=null
lower.20=10:BASIC
floor.20=20:PLUS
ceiling.20=20:PLUS
higher.20=30:PRO
floor.25=20:PLUS
ceiling.25=30:PRO
floor.5=none
ceiling.35=none
size.after.lookups=3
saved=20:PLUS
fresh=20:PLUS_V2
entry.setValue=UnsupportedOperationException
after.put=20:EDITED
null.value.entry=40:null
null.value.is.absent=false
descending.lower.20=30:PRO
descending.higher.20=10:BASIC
empty.floor=none
```

Verify each group:

- The `get.25` line shows that exact lookup differs from neighbor queries.
- For target 20, the inclusive methods return the PLUS plan itself.
- `size.after.lookups=3` proves that queries do not remove elements from the map.
- `saved` and `fresh` demonstrate the difference between a previously obtained Entry and a fresh query after an update.
- The entry with key 40 exists even though its value is null.
- In a descending map, `lower/higher` must be read according to the comparator.

## 6. Returned Entries Are Snapshots of the Mapping

Entries returned by these four methods are snapshots of the mapping at the time of the call. They do not support modifying the map via `setValue`. This is specified by [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html), not an optional usage choice of the example.

In the program:

1. `saved` receives the pair `20 -> PLUS`.
2. The map is updated to `20 -> PLUS_V2`.
3. `saved` still holds the pair it received; a new query returns the new value.
4. `saved.setValue(...)` is not a path for updating the map.
5. To replace the mapping at the selected key, operate on the map using `put`.

Do not deduce behavior solely from the `Map.Entry` type. Entries obtained while iterating over `entrySet()` of some maps may have different update capabilities; you must check how the Entry was created and its corresponding contract. See [Map.Entry](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.Entry.html).

"Mapping snapshot" also does not mean deep-copying the value object. If V is a mutable object, the Entry and the map may still reference that same object. Using `String` in the example keeps replacing a mapping distinct from mutating internal state inside an object.

## 7. Every Relationship Follows Key Order

In a naturally ascending map, "less than" on integer keys matches arithmetic intuition. However, if `Comparator.reverseOrder()` is used, the order is:

```text
40 -> 30 -> 20 -> 10
```

Then:

- `lowerEntry(20)` returns key 30: it is the element immediately before 20 in descending order.
- `higherEntry(20)` returns key 10: it comes immediately after 20 in that order.

A comparator defines an ordering relation, not a distance calculation. When keys are objects, the comparator also decides when two keys are considered equivalent in the sorted map. It must be designed consistently with key semantics and equality. See [Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

Do not write a helper method named "smaller plan" that silently assumes every passed-in map is ascending. Either state the ordering precondition explicitly or design the method around the actual comparator.

## 8. Entry or Key, Single Lookup or Multi-Element Traversal?

If only the key is needed, use `lowerKey/floorKey/ceilingKey/higherKey`. If both key and value are needed, use the `Entry` group to receive the result pair in the same query.

Avoid a step that finds a key and then immediately forgets the selected key and calls `get` with the original target: `floorKey(25)` finds 20, whereas `get(25)` still yields nothing.

Navigation methods are suited for locating a single mapping. If you need to process an entire range of many elements, consider range views and iteration mechanisms instead of repeatedly re-querying each element with a new lookup at every step.

An obtained Entry is not a lock protecting the data. If a map is shared across multiple threads, finding an Entry and updating later does not automatically become an atomic operation. `TreeMap` is not synchronized; concurrency design must be handled at a level matching the update requirements.

## 9. Common Mistakes

- **Using higherEntry when equality is allowed:** a key matching the target is skipped; `ceilingEntry` expresses that condition.
- **Using lowerEntry to get the configuration starting at the exact query time:** the result steps back to the previous configuration; `floorEntry` is needed if equality is allowed.
- **Reading getValue before checking the Entry:** no candidate causes `NullPointerException`.
- **Treating a null value as no Entry:** can overlook a real key in a map implementation that permits null values.
- **Calling setValue on a navigation Entry:** not the way to modify a mapping; update through the map according to its contract.
- **Assuming queries automatically remove results:** the four methods studied here do not delete elements.
- **Assuming "less than" means arithmetically smaller:** check the comparator, especially with reversed-order maps.

## 10. Practice

With the naturally ascending map `{100=A, 200=B, 350=C}`:

1. How do `lowerEntry(200)` and `floorEntry(200)` differ?
2. Do `ceilingEntry(250)` and `higherEntry(250)` produce the same result?
3. Which query finds the highest level not exceeding 250?
4. What does `floorEntry(50)` return?
5. If you retrieve the Entry at key 200 and then the map changes its value to B2, does the retrieved Entry automatically become B2?

Guidance: (1) 100→A and 200→B respectively; (2) both 350→C because exact key 250 does not exist; (3) `floorEntry(250)`; (4) null; (5) no, a new query is needed to get the current mapping.

When selecting a method, first write out the key condition using <, ≤, ≥, or >, then verify the search side and the case where no result exists.
