# Iteration Order Dependencies on Data Structures

> **Chapter:** The for-each Loop  
> **Scope:** Understanding the order in which elements are iterated using enhanced `for` in Java 5 and modern Java; distinguishing structures that preserve insertion order, index order, sorted order, and structures that do not guarantee order.  
> **Core principle:** The `for-each` loop **does not sort** data by itself; the observed order comes from the array, `Iterable`, and the contract of the data structure being iterated.

Java 5 introduced the enhanced `for` loop (often called **for-each**) to iterate over arrays and objects implementing `Iterable`. This remains a very common syntax in modern Java. However, looking at a `for (T value : collection)` snippet **is not enough to conclude** in what order values appear. To know the order, you must check the actual data type and its specification.

For example, all three loops below are valid, yet have different contracts:

```java
for (String name : namesList) { /* ... */ }
for (String name : namesHashSet) { /* ... */ }
for (String name : namesTreeSet) { /* ... */ }
```

With `List`, the loop follows the element order of the list; with `HashSet`, iteration order **is not guaranteed**; with `TreeSet`, iteration order follows the set's comparator. This knowledge directly affects display output, report generation, testing, data export, and API design.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why the same for-each syntax yields different orders with `List`, `Set`, `Map`, and other structures.
2. Distinguish **positional order**, **insertion order**, **access order**, **sorted order**, and **unspecified order**.
3. Predict the iteration output of arrays, `ArrayList`, `LinkedHashSet`, `TreeSet`, `LinkedHashMap`, and `TreeMap`.
4. Iterate over `Map` properly via `entrySet()`, `keySet()`, or `values()` without mistakenly assuming every map has an order.
5. Recognize easy-to-confuse exceptions: `PriorityQueue`, `Set.of(...)`, `Map.of(...)`, access-order maps, and concurrent structures.
6. Choose structures and write appropriate tests when a program genuinely requires a stable order.

## 2. How Does for-each Iterate?

### 2.1. Arrays: Index Order from Start to End

With arrays, enhanced `for` iterates over elements in ascending index order, starting from `0`:

```java
int[] scores = {30, 10, 20};

for (int score : scores) {
    System.out.print(score + " ");
}
// 30 10 20
```

This order is determined by the **array**, not because for-each sorts the scores. If writing a traditional loop equivalent in order, we go from index `0` to `scores.length - 1`:

```java
for (int i = 0; i < scores.length; i++) {
    System.out.print(scores[i] + " ");
}
```

If you need to iterate **in reverse**, enhanced for-each does not provide indices or a reverse mode; use an index-based `for` loop or create an appropriate reverse traversal.

### 2.2. `Iterable`: Order Comes from `Iterator`

For an object implementing `Iterable<T>`, for-each relies on the iterator provided by the object. Conceptually, this can be understood as:

```java
for (String name : names) {
    System.out.println(name);
}

// Về mặt duyệt, tương đương:
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

This is an illustration; in a complete program, `names` must be declared and `java.util.Iterator` imported. The compiler handles arrays differently from `Iterable`, yet **does not alter the order** of the iterator.

A class implementing `Iterable<T>` itself may provide an iterator moving from end to start, following BFS/DFS, or following a domain convention. Therefore, `Iterable` **defines iterability**, rather than itself guaranteeing insertion order or ascending order.

### 2.3. Not Every Object Can Use for-each Directly

```java
Map<String, Integer> ages = Map.of("An", 20);

// for (var item : ages) { } // Không hợp lệ: Map không phải Iterable

for (Map.Entry<String, Integer> item : ages.entrySet()) {
    System.out.println(item.getKey() + ": " + item.getValue());
}
```

`Map` can be iterated through collection views such as `entrySet()` or `keySet()`. **The order of a view depends on the map's ordering contract**, not on the for-each syntax.

## 3. Four Easily Confused Ordering Categories

| Order Type | Meaning | Representative Structures |
| --- | --- | --- |
| **Index/Positional order** | Elements are iterated according to existing positions from the start of the list to the end | Arrays, `List` such as `ArrayList` |
| **Insertion order** | Elements/keys inserted earlier are iterated earlier; has specific rules for replacement or removal/re-insertion | `LinkedHashSet`, `LinkedHashMap` in default mode |
| **Sorted order** | Elements/keys are iterated according to natural ordering or a `Comparator` | `TreeSet`, `TreeMap` |
| **Unspecified order** | The API makes no promise about order; observed results may differ across environments, runs, or after structural changes | `HashSet`, `HashMap`, `Set.of(...)` |

**Unspecified order does not mean random.** A `HashSet` might repeatedly print the exact same sequence in a given environment; that is still **not** an API guarantee. You should not treat an order observed during testing as a program contract.

Furthermore, **insertion order** differs from **sorted order**. Data added in the order `["C", "A", "B"]` may be iterated strictly as `C, A, B` in a structure preserving insertion order, yet become `A, B, C` in a naturally sorted structure.

## 4. Arrays and `List`: Positional Iteration Order

Common `List` implementations such as `ArrayList` and `LinkedList` maintain element order by index. Elements may be duplicated, and methods such as `add(index, element)` can shift the positions of subsequent elements.

Complete example in `ListOrderDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ListOrderDemo {
    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>();
        tasks.add("Kiểm tra");
        tasks.add("Triển khai");
        tasks.add("Theo dõi");

        for (String task : tasks) {
            System.out.println(task);
        }
        // Kiểm tra
        // Triển khai
        // Theo dõi

        tasks.add(1, "Duyệt thay đổi");
        System.out.println(tasks);
        // [Kiểm tra, Duyệt thay đổi, Triển khai, Theo dõi]
    }
}
```

`List` guarantees positional element order, yet **does not always guarantee addition timestamp order** if the program actively inserts at other positions, sorts the list, or removes elements. Specifically, `Collections.sort(...)` or `List.sort(...)` changes order according to a comparator; the next for-each follows **the list's new order**.

### When Reversal Is Needed

With a `List`, the direct and clear approach is using an index:

```java
for (int i = tasks.size() - 1; i >= 0; i--) {
    System.out.println(tasks.get(i));
}
```

The approach above fits lists with efficient random access like `ArrayList`. For large linked lists, calling `get(i)` repeatedly can be expensive; you can use `ListIterator` from the end:

```java
ListIterator<String> cursor = tasks.listIterator(tasks.size());
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

The snippet above requires importing `java.util.ListIterator` and an existing `tasks` variable. Main point: to get a different order, choose an **appropriate traversal method** rather than assuming for-each will infer your intent.

## 5. `Set`: Uniqueness Does Not Mean Ordered

`Set` guarantees no two elements are equal under its rules; **the `Set` interface itself does not specify a universal iteration order**. Different implementations provide different contracts.

### 5.1. `HashSet`: Do Not Rely on Observed Order

```java
Set<String> tags = new HashSet<>();
tags.add("java");
tags.add("api");
tags.add("generic");

for (String tag : tags) {
    System.out.println(tag);
}
// Không nên ghi một thứ tự đầu ra cố định cho đoạn này.
```

The example assumes imports for `java.util.Set` and `java.util.HashSet`. `HashSet` does not promise iterator order; order can depend on how elements distribute in the hash table and vary by implementation conditions.

Just because elements have hash codes or strings were added in a certain sequence **does not grant the iterator any ordering guarantee**. When business requirements need repeatable, stable data output, do not rely directly on `HashSet`'s order.

### 5.2. `LinkedHashSet`: Insertion Order

`LinkedHashSet` maintains the order in which elements were first inserted into the set. Re-adding an already present element does not move it to the end.

Complete example in `SetOrderDemo.java`:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;

public class SetOrderDemo {
    public static void main(String[] args) {
        Set<String> insertion = new LinkedHashSet<>();
        insertion.add("C");
        insertion.add("A");
        insertion.add("B");
        insertion.add("A"); // Đã có, không tạo phần tử mới

        System.out.println(insertion); // [C, A, B]

        Set<String> sorted = new TreeSet<>(insertion);
        System.out.println(sorted);    // [A, B, C]
    }
}
```

If `"A"` is removed and then added back, that element will appear at the end of `LinkedHashSet`'s insertion order. This is useful when you need to deduplicate while preserving **first-appearance order** in input data.

### 5.3. `TreeSet`: Order by Comparator or Natural Ordering

`TreeSet` is a sorted `NavigableSet`. With `String`, if no comparator is passed, it uses the natural ordering of strings (as defined by `String.compareTo`), **not user-locale alphabetical dictionary order**.

```java
Set<Integer> values = new TreeSet<>();
values.add(20);
values.add(5);
values.add(10);

for (Integer value : values) {
    System.out.print(value + " ");
}
// 5 10 20
```

You can change the rule with a comparator:

```java
Set<Integer> descending = new TreeSet<>(
        java.util.Comparator.reverseOrder());
descending.add(20);
descending.add(5);
descending.add(10);
System.out.println(descending); // [20, 10, 5]
```

With a sorted set, **the comparator also determines whether two elements are considered duplicates**: if the comparator returns `0` for two values, the set treats them as the same element under the sorting rule. Therefore, a comparator inconsistent with `equals` can produce surprising behavior. Do not mutate properties used for sorting on an element currently inside a `TreeSet`.

### 5.4. `EnumSet`: Enum Declaration Order

`EnumSet` (introduced in Java 5) is a specialized set for an enum type and iterates elements in **the declaration order of the enum constants**, regardless of the order of `add` calls:

```java
import java.util.EnumSet;

enum Stage { DRAFT, REVIEW, APPROVED }

public class EnumSetOrderDemo {
    public static void main(String[] args) {
        EnumSet<Stage> stages = EnumSet.noneOf(Stage.class);
        stages.add(Stage.APPROVED);
        stages.add(Stage.DRAFT);
        stages.add(Stage.REVIEW);

        for (Stage stage : stages) {
            System.out.println(stage);
        }
        // DRAFT
        // REVIEW
        // APPROVED
    }
}
```

This is a reliable rule to use when representing a set of states/capabilities defined by an enum; there is no need to convert to a `TreeSet` to get declaration order.

## 6. `Map`: Iterating by Key, Value, or Key–Value Pair

`Map` does not directly implement `Iterable`, yet provides collection views:

- `keySet()`: set of keys, used when only keys are needed.
- `values()`: collection of values, which may contain duplicate values.
- `entrySet()`: set of `Map.Entry<K,V>`, used when both keys and values are needed simultaneously.

Example of iterating over a map in `MapIterationDemo.java`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class MapIterationDemo {
    public static void main(String[] args) {
        Map<String, Integer> stock = new LinkedHashMap<>();
        stock.put("C", 30);
        stock.put("A", 10);
        stock.put("B", 20);

        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + "=" + entry.getValue());
        }
        // C=30
        // A=10
        // B=20

        for (String key : stock.keySet()) {
            System.out.println(key);
        }
        // C, A, B (mỗi dòng một khóa)

        for (Integer quantity : stock.values()) {
            System.out.println(quantity);
        }
        // 30, 10, 20 (mỗi dòng một giá trị)
    }
}
```

All three views of the same `LinkedHashMap` have orders corresponding to the map's entry iteration order. For an **unspecified-order** map like `HashMap`, calling `entrySet()` does not make the data ordered.

Normally, if both key and value are needed, use `entrySet()` so both values are readily available on each iteration, rather than iterating `keySet()` and repeatedly calling `map.get(key)`.

## 7. `HashMap`, `LinkedHashMap`, and `TreeMap`

All these classes implement `Map<K,V>` yet have different ordering rules.

| Implementation | Iteration Order When Traversing `entrySet()` | Common Use Cases |
| --- | --- | --- |
| `HashMap` | **Unspecified** | Key–value lookup when order does not matter |
| Default `LinkedHashMap` | **Insertion order** of keys | Reports or processing needing to reproduce addition order |
| Access-order configured `LinkedHashMap` | **Access order**, from least-recently accessed to most-recently accessed | Foundation for some cache models |
| `TreeMap` | **Sorted order of keys** by natural ordering or comparator | Summary tables, key range lookups, sorted data export |
| `EnumMap` | **Enum constant declaration order** | Mappings using an enum as key |

### 7.1. `HashMap`: Do Not Test Based on Print Order

```java
Map<String, Integer> map = new HashMap<>();
map.put("C", 3);
map.put("A", 1);
map.put("B", 2);

for (Map.Entry<String, Integer> entry : map.entrySet()) {
    System.out.println(entry.getKey());
}
// Không có thứ tự được API bảo đảm.
```

The fact that keys happen to print alphabetically in one run does not prove `HashMap` always sorts. Changing data, hash table capacity, or implementation details can alter the order.

### 7.2. Default `LinkedHashMap`: Key Insertion Order

```java
Map<String, Integer> events = new LinkedHashMap<>();
events.put("LOGIN", 1);
events.put("UPDATE", 2);
events.put("LOGOUT", 3);
events.put("LOGIN", 4); // Cập nhật giá trị, không đổi vị trí khóa

System.out.println(events.keySet());
// [LOGIN, UPDATE, LOGOUT]
```

If `"LOGIN"` is removed and then re-inserted, this key becomes a new entry at the end of the insertion order.

### 7.3. `LinkedHashMap` in Access-Order: Read Operations Also Affect Order

This case easily causes logic bugs if code assumes an “ordered” map is always insertion-order:

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class AccessOrderDemo {
    public static void main(String[] args) {
        Map<String, Integer> cache = new LinkedHashMap<>(
                16, 0.75f, true); // true: access-order

        cache.put("A", 1);
        cache.put("B", 2);
        cache.put("C", 3);
        System.out.println(cache.keySet()); // [A, B, C]

        cache.get("A"); // A vừa được truy cập
        System.out.println(cache.keySet()); // [B, C, A]
    }
}
```

In access-order mode, eligible operations like `get` can move the accessed entry to the end of the order; in particular, calling `get` for a key while iterating over the map can structurally modify the ordering and cause the fail-fast iterator to throw `ConcurrentModificationException`. Therefore, do not iterate using `entrySet()` while simultaneously accessing keys via `get` on the same access-order map.

### 7.4. `TreeMap`: Order by Key

```java
import java.util.Map;
import java.util.TreeMap;

public class TreeMapOrderDemo {
    public static void main(String[] args) {
        Map<Integer, String> byYear = new TreeMap<>();
        byYear.put(2026, "Hoàn thành");
        byYear.put(2024, "Khởi động");
        byYear.put(2025, "Triển khai");

        for (Map.Entry<Integer, String> entry : byYear.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
        // 2024: Khởi động
        // 2025: Triển khai
        // 2026: Hoàn thành
    }
}
```

`TreeMap` sorts **by key**, not by value. To sort entries by value, create a list of entries and apply an appropriate comparator; `TreeMap` itself does not solve this requirement via `entrySet()`.

### 7.5. `EnumMap`: Enum Constant Declaration Order

`EnumMap` (Java 5) is a specialized map for enum keys, and its views are iterated in the order the enum constants are declared:

```java
import java.util.EnumMap;
import java.util.Map;

enum Level { LOW, MEDIUM, HIGH }

public class EnumMapOrderDemo {
    public static void main(String[] args) {
        Map<Level, String> labels = new EnumMap<>(Level.class);
        labels.put(Level.HIGH, "Cao");
        labels.put(Level.LOW, "Thấp");

        for (Map.Entry<Level, String> entry : labels.entrySet()) {
            System.out.println(entry.getKey());
        }
        // LOW
        // HIGH
    }
}
```

## 8. `Queue` and `Deque`: Iteration Order Can Differ from Retrieval Order

A very common misconception is thinking `PriorityQueue` is always iterated in priority order because `poll()` retrieves elements by priority. These are **two different contracts**.

### 8.1. `PriorityQueue`: Iterator Is Not Guaranteed to Follow Priority

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueOrderDemo {
    public static void main(String[] args) {
        Queue<Integer> queue = new PriorityQueue<>();
        queue.add(30);
        queue.add(10);
        queue.add(20);

        // Chỉ minh họa: không được giả định for-each in 10, 20, 30.
        for (Integer value : queue) {
            System.out.println(value);
        }

        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 10 20 30
    }
}
```

`PriorityQueue` uses a heap structure. Its iterator **does not guarantee** ascending element sequence by comparator; `peek()` and `poll()` are what follow priority rules. If you only need to view priority order without draining the original queue, you can create a copy of the `PriorityQueue` and repeatedly `poll()` from the copy. If you need sorted order and repeated traversal, consider a sorted collection structure suitable for your duplicate requirements.

### 8.2. `ArrayDeque`: From Head to Tail of the Deque

`ArrayDeque` has an iterator traversing from **head to tail**, while `descendingIterator()` traverses in reverse.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

public class DequeOrderDemo {
    public static void main(String[] args) {
        Deque<String> pending = new ArrayDeque<>();
        pending.addLast("B");
        pending.addFirst("A");
        pending.addLast("C");

        for (String item : pending) {
            System.out.print(item + " ");
        }
        // A B C

        System.out.println();
        Iterator<String> backwards = pending.descendingIterator();
        while (backwards.hasNext()) {
            System.out.print(backwards.next() + " ");
        }
        // C B A
    }
}
```

**Conclusion from the two examples:** you cannot infer from “this is a Queue” that its iterator will always follow the same order as `poll()`. Read the contract of each implementation.

## 9. Modern Factory Collections: `List.of` Differs from `Set.of` and `Map.of`

The factory methods `List.of(...)`, `Set.of(...)`, and `Map.of(...)` were introduced in Java 9; they are very common today. Their ordering rules **are not the same**:

```java
List<String> list = List.of("C", "A", "B");
Set<String> set = Set.of("C", "A", "B");
Map<String, Integer> map = Map.of("C", 3, "A", 1, "B", 2);

System.out.println(list); // [C, A, B]
// Không giả định thứ tự in của set hoặc map.
```

| API | Iteration Order Guarantee | Notes |
| --- | --- | --- |
| `List.of(...)` | Preserves element order by argument position | Unmodifiable structure; does not accept `null` |
| `Set.of(...)` | Unspecified | Unmodifiable; does not accept `null` or duplicate elements |
| `Map.of(...)` | Unspecified | Unmodifiable; does not accept `null` keys/values or duplicate keys |
| `List.copyOf(collection)` | Creates a list ordered by the source collection's traversal at copy time | If the source lacks a deterministic order, the resulting list also has no expected ordering rule from the source |
| `Set.copyOf(collection)` | Unspecified | May deduplicate elements; source order does not become a guarantee |
| `Map.copyOf(map)` | Unspecified | Does not automatically preserve `LinkedHashMap`'s insertion-order contract |

For example, `List.copyOf(hashSet)` creates a list with an order **fixed to the elements read during that copy pass**, but because `HashSet` does not guarantee iteration order, the result must not be treated as a sorted list. If a fixed output order is required, **sort explicitly** after copying or use a source whose ordering contract meets the requirement.

## 10. For-each and Modifying a Collection During Iteration

Iteration order is meaningful when a collection has a stable state during the traversal. Many iterators of standard collections are **fail-fast**, capable of throwing `ConcurrentModificationException` if the collection is structurally modified in a way not supported by the iterator during iteration:

```java
List<String> names = new ArrayList<>(List.of("A", "B", "C"));

// Không nên làm:
// for (String name : names) {
//     if (name.equals("B")) {
//         names.remove(name); // Có thể gây ConcurrentModificationException
//     }
// }
```

When wanting to remove elements conditionally, you can use the modern `removeIf` API (Java 8) if the collection supports it:

```java
names.removeIf("B"::equals);
System.out.println(names); // [A, C]
```

Or use `Iterator.remove()` itself when that iterator supports it:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("A")) {
        iterator.remove();
    }
}
```

The two examples above require importing the corresponding types; the `removeIf` method and method references are Java 8 additions. Fail-fast is a mechanism to help catch bugs in common cases, **not** a guarantee to detect all concurrent modifications. Handling multithreading requires synchronization or collections designed for concurrent access.

**Note on ordering:** modifying structure during iteration does not only risk throwing an exception; it can also invalidate the assumption of “iterating over a fixed list”. With an access-order `LinkedHashMap`, even `get()` can update the order and affect an active iterator.

## 11. Concurrent Collections: Do Not Confuse Order with Snapshots and Consistency

The `java.util.concurrent` APIs introduced by Java 5 continue to play an important role. However, **each concurrent collection type has its own iterator rules**:

- `ConcurrentHashMap`: does not guarantee iteration order; iterator is **weakly consistent**, may reflect some concurrent updates, and does not throw `ConcurrentModificationException` under a normal fail-fast mechanism.
- `CopyOnWriteArrayList`: has positional element order like a `List`, but the iterator uses an **array snapshot** at the time the iterator was created; subsequent changes do not appear in that traversal.
- `ConcurrentSkipListMap`: concurrent map sorted by key; iterator is weakly consistent and traverses according to the map's sorting rules.

Example of snapshot iteration:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();
        values.add("A");
        values.add("B");

        Iterator<String> snapshot = values.iterator();
        values.add("C");

        while (snapshot.hasNext()) {
            System.out.print(snapshot.next() + " ");
        }
        // A B

        System.out.println();
        for (String value : values) {
            System.out.print(value + " ");
        }
        // A B C
    }
}
```

For concurrent processing, an iterator having sorted order or positional order does not necessarily show **every change during iteration**. Distinguish three questions:

1. Do the elements have a comparison order or positional order?
2. Which version(s) of the data does the iterator observe?
3. Does the collection allow concurrent access/modification, and what consistency guarantees does it make?

You should not deduce that using `ConcurrentHashMap` will make for-each print in insertion order, or that it will reflect the exact same data snapshot when multiple threads update concurrently.

## 12. Comparing for-each with Stream and Ordering Requirements

Java 8 added the Stream API. Although `for-each` and `stream().forEach(...)` look similar, **they should not be treated as identical ordering mechanisms**, especially when running in parallel.

```java
List<String> values = List.of("C", "A", "B");

for (String value : values) {
    System.out.print(value + " ");
}
// C A B: List có thứ tự theo vị trí.

System.out.println();
values.parallelStream().forEach(System.out::print);
// KHÔNG bảo đảm thứ tự C A B.

System.out.println();
values.parallelStream().forEachOrdered(System.out::print);
// CAB: giữ encounter order của nguồn List.
```

`forEachOrdered` is meaningful when the stream source has an **encounter order**. If the source is an unordered `HashSet` or `HashMap`, calling `forEachOrdered` does not automatically create ascending order or insertion order for the source.

If genuine sorting is desired, use `sorted()` on a stream or create a list copy and call `sort(...)` with an appropriate comparator:

```java
List<String> ordered = values.stream()
        .sorted()
        .toList(); // Stream.toList(): Java 16+
System.out.println(ordered); // [A, B, C]
```

**Distinguish three concepts:** `for-each` is an iteration syntax; a stream has an *encounter order* depending on its source and intermediate steps; `sorted()` is an **explicit sorting** operation.

## 13. Choosing a Structure When Business Requirements Need Order

No single structure is best for every problem. Choose according to the **output contract** before choosing the traversal approach:

| Requirement | Appropriate Choice | Why |
| --- | --- | --- |
| Keep item order and allow duplicates | `ArrayList<T>` or suitable `List<T>` | Has positional order; preserves duplicates |
| Deduplicate while preserving first appearance | `LinkedHashSet<T>` | Preserves insertion order; duplicate elements are not re-added |
| Only need a unique set, order irrelevant | `HashSet<T>` | No need to maintain an ordering contract |
| Set of elements always iterated by comparator | `TreeSet<T>` | Iterates in sorted order |
| Map lookup and output in key insertion order | Default `LinkedHashMap<K,V>` | Preserves insertion order |
| Map iterated by ascending key / comparator | `TreeMap<K,V>` | Sorted map |
| Set or map with enum keys | `EnumSet<E>` or `EnumMap<E,V>` | Iterates in enum declaration order |
| Process elements by priority level | `PriorityQueue<T>` with `poll()` | Retrieval operation obeys priority order |
| Only need sorting when exporting a report | Create a `List<T>` copy and call `sort(...)` | Avoids turning source data into another structure unnecessarily |

### Practical Example: Outputting a Unique List of Codes in Received Order

A service receives request codes: `["REQ-3", "REQ-1", "REQ-3", "REQ-2"]`. If the requirement is **deduplicating and preserving first-appearance order**, `LinkedHashSet` matches directly:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class RequestOrderDemo {
    public static void main(String[] args) {
        List<String> input = List.of(
                "REQ-3", "REQ-1", "REQ-3", "REQ-2");

        Set<String> unique = new LinkedHashSet<>(input);

        for (String code : unique) {
            System.out.println(code);
        }
        // REQ-3
        // REQ-1
        // REQ-2
    }
}
```

If business logic changes to **outputting in ascending order of request code**, you can use `TreeSet` or sort a deduplicated list. Do not just change how the loop is written: change **how the data is represented or processed** to satisfy the new contract.

## 14. Common Mental Pitfalls

| Claim | Correct Understanding |
| --- | --- |
| “For-each automatically iterates in ascending order.” | False: it follows array index order or the object's iterator. |
| “Because `HashSet` prints A, B, C, it sorts.” | Never rely on observed order; the API does not guarantee it. |
| “`Set` is always unordered.” | False: `LinkedHashSet` preserves insertion order, `TreeSet` sorts, and `EnumSet` follows enum declaration. |
| “`LinkedHashMap` always preserves insertion order.” | Check configuration; access-order can alter order upon access. |
| “Using `Map.entrySet()` guarantees map order.” | No; the view follows the underlying map's contract. |
| “Iterating `PriorityQueue` gives `poll()` order.” | False: the iterator does not guarantee priority order; `poll()` applies priority rules. |
| “`Set.of` preserves argument order like `List.of`.” | No guarantee; unlike `List.of`. |
| “A stable iteration order once means guaranteed every time.” | False: rely on API contracts, not a single test run's output. |
| “`parallelStream().forEach(...)` has the same order as for-each.” | False: parallel stream's `forEach` does not guarantee encounter order. |
| “Fail-fast iterators always catch every concurrent modification.” | False: fail-fast is a best-effort bug-detection mechanism, not a thread-safety guarantee. |

## 15. Practice Exercises

### Exercise 1 — Predict the Order

```java
List<String> list = new ArrayList<>(List.of("B", "A", "C"));
Set<String> hash = new HashSet<>(list);
Set<String> linked = new LinkedHashSet<>(list);
Set<String> tree = new TreeSet<>(list);
```

**Requirement:** State which structures have a guaranteed order when iterated with for-each; explain the results without stating a fixed order for `hash`.

**Suggested answer:** `list` → B, A, C; `linked` → B, A, C; `tree` → A, B, C; `hash` has no ordering contract.

### Exercise 2 — Deduplicate in Appearance Order

Input is `List.of("API", "Java", "API", "Enum", "Java")`. Write code to remove duplicates while keeping first-appearance order. Then explain why `HashSet` is not a choice that clearly expresses the requirement.

**Hint:**

```java
List<String> input = List.of("API", "Java", "API", "Enum", "Java");
Set<String> uniqueInOrder = new LinkedHashSet<>(input);
System.out.println(uniqueInOrder); // [API, Java, Enum]
```

### Exercise 3 — Iterate Over `Map` by Key

You receive a `Map<Integer, String>` with keys `30`, `10`, `20`. Create an appropriate view/structure to print each key–value pair in ascending key order, even if the source map does not guarantee order.

**Hint:**

```java
Map<Integer, String> source = new HashMap<>();
source.put(30, "C");
source.put(10, "A");
source.put(20, "B");

Map<Integer, String> sortedByKey = new TreeMap<>(source);
for (Map.Entry<Integer, String> entry : sortedByKey.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
// 10=A, 20=B, 30=C (mỗi mục một dòng)
```

### Exercise 4 — Is Priority Level the Same as Iteration Order?

Create a `PriorityQueue<Integer>` and add `9`, `1`, `5`. Compare the for-each order with the sequence of `poll()` results. Which conclusion is the stable contract?

**Suggested answer:** No order can be asserted from for-each. Under natural ordering, repeated `poll()` calls return 1, 5, 9 in sequence.

### Exercise 5 — Why Does Access-Order Change Order?

Initialize `new LinkedHashMap<String, Integer>(16, 0.75f, true)`, add A, B, C, then `get("A")`. Predict `keySet()`. Explain why reading a key again inside a loop can be unsafe.

**Suggested answer:** The order after access is B, C, A. The access call can modify the ordering structure, invalidating an active iterator and causing `ConcurrentModificationException`.

### Exercise 6 — Properly Testing an Ordering Requirement

Write a test for a function returning a list of codes in first-appearance order, and also write a test for a function returning only a unique **set** of codes with **no ordering requirement**. How should the two tests compare data?

**Suggested answer:** For the API guaranteeing order, check both order and elements, such as comparing against an expected `List`. For the API without an ordering guarantee, compare the set of elements or count and set membership; do not write assertions depending on `HashSet`'s print order.

## 16. Checklist Before Moving On

- [ ] I know for-each follows index order for arrays and iterator order for `Iterable`.
- [ ] I distinguish positional order, insertion order, access order, and sorted order.
- [ ] I do not infer a stable order from `HashSet`, `HashMap`, `Set.of`, or `Map.of`.
- [ ] I know `LinkedHashSet` and `LinkedHashMap` preserve insertion order by default, while `TreeSet` and `TreeMap` iterate by comparator.
- [ ] I know `EnumSet` and `EnumMap` iterate in enum constant declaration order.
- [ ] I understand `Map` must be iterated via collection views and view order comes from the underlying map.
- [ ] I do not confuse `PriorityQueue`'s iterator order with `poll()` order.
- [ ] I check `LinkedHashMap`'s access-order configuration before assuming read operations do not affect order.
- [ ] I distinguish collection modification errors during iteration from iteration order issues, and recognize snapshot/weakly consistent iterators in concurrent environments.
- [ ] I choose structures based on **the API's ordering requirements** before writing a for-each loop or test assertion.

## References

- [Java Language Specification — §14.14.2 Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): how the language defines enhanced for with arrays and `Iterable`.
- [Java SE API — `Iterable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): iterator contract.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): positionally ordered collection.
- [Java SE API — `HashSet`, `LinkedHashSet`, and `TreeSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashSet.html): different ordering contracts of sets; see each class's documentation as well.
- [Java SE API — `HashMap`, `LinkedHashMap`, and `TreeMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html): insertion order and access order; see each class's documentation as well.
- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) and [`EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): enum declaration order.
- [Java SE API — `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): distinguishing iterator and `poll()`.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) and [`CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): iterator consistency under concurrent access.
- [Java SE API — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): encounter order, `forEach`, `forEachOrdered`, and `sorted`.

> **Remember:** **For-each only iterates; the data structure determines the order a program may rely on.** If business requirements need a deterministic order, choose a collection with the matching contract or sort explicitly before outputting results.
