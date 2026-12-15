# SequencedCollection, SequencedSet, and SequencedMap

> **Scope:** Java 27 — **Modern Collections** chapter. This lesson covers the three interfaces `java.util.SequencedCollection`, `SequencedSet`, and `SequencedMap`, how **encounter order** is managed, head/tail operations, reverse-ordered views, and choosing suitable implementations. These are official APIs introduced in **JDK 21 via JEP 431** and continue to apply in Java 27 without requiring any preview features.

## 1. The problem Sequenced Collections solve

The Java Collections Framework already had multiple structures that preserve order:

- `List` has element positions, accessed by index.
- `Deque` supports operations at both ends.
- `LinkedHashSet` preserves insertion order of unique elements.
- `SortedSet`/`NavigableSet` iterate elements by comparator or natural ordering.
- `LinkedHashMap` preserves the order of mappings; `SortedMap` maintains key order.

Before JDK 21, however, there was no **common interface** expressing "this collection has a defined traversal order, a first/last element, and can be traversed in reverse". Accessing the first element used `get(0)` on `List`, `getFirst()` on `Deque`, and `first()` on `SortedSet`. This caused API fragmentation and prevented a method accepting `Collection<E>` from explicitly stating that ordering is part of its contract.

**Sequenced Collections** unify these operations through three interfaces:

| Interface | Nature | Ordered Unit |
| --- | --- | --- |
| `SequencedCollection<E>` | Collection with a defined encounter order | Element `E` |
| `SequencedSet<E>` | Set with unique elements and an encounter order | Unique element `E` |
| `SequencedMap<K, V>` | Map with a defined encounter order | Mapping `K → V` |

**Encounter order** is the order of elements/mappings observed by ordered operations on the collection—particularly iterators, ordered streams, and operations at both ends. This order is **not synonymous** with physical layout in memory.

## 2. Position of the three interfaces in the Java Collections Framework

Conceptual hierarchy (showing only representative interfaces and implementations):

~~~text
Iterable<E>
└── Collection<E>
    ├── SequencedCollection<E>
    │   ├── List<E>          → ArrayList, LinkedList, ...
    │   ├── Deque<E>         → ArrayDeque, LinkedList, ...
    │   └── SequencedSet<E>  → LinkedHashSet, TreeSet, ...
    │       └── SortedSet<E> → NavigableSet<E>
    └── Set<E>               → HashSet, ...
        └── SequencedSet<E>  (also extends Set<E>)

Map<K,V>
└── SequencedMap<K,V>
    ├── SortedMap<K,V>       → NavigableMap<K,V> → TreeMap
    └── LinkedHashMap<K,V>   (implements directly)
~~~

`SequencedSet` extends **both** `Set` and `SequencedCollection`. `SequencedMap` extends `Map`; it does **not** extend `SequencedCollection` because a map holds mappings, not an independent collection of elements.

Common implementations:

| Concrete Type | Sequenced Interface | Ordering Rule |
| --- | --- | --- |
| `ArrayList` | `List` → `SequencedCollection` | Position in list |
| `ArrayDeque` | `Deque` → `SequencedCollection` | Deque order |
| `LinkedHashSet` | `SequencedSet` | Typically insertion order |
| `TreeSet` | `SortedSet` → `SequencedSet` | Comparator order |
| `LinkedHashMap` | `SequencedMap` | Typically insertion order; configurable to access-order |
| `TreeMap` | `SortedMap` → `SequencedMap` | Comparator order |
| `HashSet` | No `SequencedSet` | No encounter order guaranteed |
| `HashMap` | No `SequencedMap` | No encounter order guaranteed |

**Do not infer ordering guarantees from test runs.** A `HashMap` may happen to print a consistent order across a few runs yet offers no ordering contract to rely upon. When order is a business requirement, choose types and interfaces that explicitly declare it.

## 3. SequencedCollection<E>: the common interface for ordered collections

`SequencedCollection<E>` extends `Collection<E>` and adds common operations:

~~~java
interface SequencedCollection<E> extends Collection<E> {
    SequencedCollection<E> reversed();
    void addFirst(E e);
    void addLast(E e);
    E getFirst();
    E getLast();
    E removeFirst();
    E removeLast();
}
~~~

This is an outline of **the primary signatures**, not a declaration to recreate in a project. These added methods are standard APIs built into `java.util`.

### 3.1. Reading both ends with getFirst/getLast

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> stages = new ArrayList<>(
        List.of("receive", "validate", "publish"));

System.out.println(stages.getFirst()); // receive
System.out.println(stages.getLast());  // publish
~~~

If the collection is **empty**, `getFirst()` and `getLast()` throw `NoSuchElementException`. Do not confuse this with `SequencedMap.firstEntry()`, which returns `null` when the map is empty.

### 3.2. Adding and removing at both ends

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers = new ArrayList<>(List.of(2, 3));

numbers.addFirst(1);
numbers.addLast(4);

System.out.println(numbers);              // [1, 2, 3, 4]
System.out.println(numbers.removeFirst()); // 1
System.out.println(numbers.removeLast());  // 4
System.out.println(numbers);              // [2, 3]
~~~

**Modification operations are optional operations.** Just because a class implements `SequencedCollection` does not mean it always permits `addFirst`, `addLast`, `removeFirst`, or `removeLast`.

~~~java
import java.util.List;

List<String> fixed = List.of("A", "B");
System.out.println(fixed.getFirst()); // A
System.out.println(fixed.getLast());  // B

// fixed.addFirst("Z"); // UnsupportedOperationException
// fixed.removeLast();  // UnsupportedOperationException
~~~

The comments above denote calls that throw exceptions **at runtime**, not calls that fail to compile.

### 3.3. Differences between getFirst and removeFirst

| Method | Modifies Data? | Empty Collection |
| --- | --- | --- |
| `getFirst()` | No | `NoSuchElementException` |
| `getLast()` | No | `NoSuchElementException` |
| `removeFirst()` | Yes, if supported | `NoSuchElementException` (or UOE if unsupported) |
| `removeLast()` | Yes, if supported | `NoSuchElementException` (or UOE if unsupported) |
| `addFirst(e)` | Yes, if supported | Unrelated to emptiness; may throw UOE |
| `addLast(e)` | Yes, if supported | Unrelated to emptiness; may throw UOE |

`UnsupportedOperationException` (UOE) signals that an optional operation is not permitted by the implementation. A collection may support reading head/tail elements while forbidding insertions/removals.

## 4. reversed(): a reverse-ordered view, not a snapshot

`reversed()` returns a **reverse-ordered view**: the observed order is the reverse of the source collection. This method does not require copying all elements into a new collection.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B", "C"));
List<String> reverse = source.reversed();

System.out.println(source);  // [A, B, C]
System.out.println(reverse); // [C, B, A]

source.add("D");
System.out.println(reverse); // [D, C, B, A]

reverse.removeFirst();       // Removes D from source
System.out.println(source);  // [A, B, C]
~~~

Because the example uses `ArrayList`, modifications are reflected bidirectionally. **Do not assume** every implementation allows modifying the view or shares identical rules for observing changes: the general API states that if a view allows modification, writes pass through to the backing collection, while visibility of changes from the backing collection depends on the implementation.

### 4.1. Reversed endpoints

For a reverse view:

- `reverse.getFirst()` corresponds to `original.getLast()`.
- `reverse.getLast()` corresponds to `original.getFirst()`.
- If supported, `reverse.addFirst(x)` appends to the **end** of the original collection's encounter order.
- If supported, `reverse.removeLast()` removes from the **front** of the original collection.

Ordered operations on the view—such as iterator, `forEach`, `stream`, and `toArray`—all observe the reversed order.

~~~java
import java.util.LinkedHashSet;

var tags = new LinkedHashSet<String>();
tags.add("urgent");
tags.add("review");
tags.add("done");

tags.reversed().forEach(System.out::println);
// done
// review
// urgent
~~~

### 4.2. A view does not automatically guarantee thread safety

A reverse view lives directly over the source data. Do not treat `reversed()` as a "thread-safe snapshot". With mutable collections, modifying during iteration can trigger `ConcurrentModificationException` in some implementations or depend on iterator contracts. Fail-fast is not a synchronization mechanism.

When you need an **independent reverse-ordered snapshot**:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B", "C"));
List<String> snapshot = List.copyOf(source.reversed());

source.add("D");
System.out.println(snapshot); // [C, B, A]
~~~

`List.copyOf` creates a collection that disallows structural updates, yet performs a **shallow** copy: if elements are mutable objects, mutations to those objects remain observable from both places.

### 4.3. Parallel streams and encounter order

A `SequencedCollection` source has an encounter order. With sequential streams, traversal generally respects that order; with parallel streams, `forEach` does not guarantee execution order per element, even if the source is ordered.

~~~java
import java.util.List;

List<String> values = List.of("A", "B", "C");

values.reversed()
        .parallelStream()
        .forEachOrdered(System.out::println);
// C
// B
// A
~~~

If output order is genuinely required in a parallel stream, use `forEachOrdered` or a terminal operation with an appropriate order-preserving contract. Enforcing order can reduce parallel throughput.

## 5. SequencedSet<E>: unique and encounter-ordered

`SequencedSet<E>` combines the contracts of `Set<E>` and `SequencedCollection<E>`:

~~~java
interface SequencedSet<E> extends Set<E>, SequencedCollection<E> {
    SequencedSet<E> reversed();
}
~~~

`reversed()` is overridden with a specialized return type `SequencedSet<E>` so callers do not lose the fact that "this is still a set". Elements remain **unique** under set semantics.

### 5.1. LinkedHashSet: insertion order and repositioning elements

~~~java
import java.util.LinkedHashSet;

LinkedHashSet<String> workflow = new LinkedHashSet<>();
workflow.add("draft");
workflow.add("review");
workflow.add("publish");

System.out.println(workflow); // [draft, review, publish]

workflow.add("review");       // Already exists: position unchanged
System.out.println(workflow); // [draft, review, publish]

workflow.addFirst("publish"); // Moves existing element to the front
System.out.println(workflow); // [publish, draft, review]

workflow.addLast("draft");    // Moves existing element to the end
System.out.println(workflow); // [publish, review, draft]
~~~

This is a notable feature in modern Java: `LinkedHashSet.addFirst` and `addLast` **apply not only to new elements**. When an element already exists, they reposition that element within the encounter order while keeping the set duplicate-free.

Regular `LinkedHashSet.add(e)` does not reposition an existing element.

### 5.2. TreeSet: order determined by comparator

~~~java
import java.util.TreeSet;

TreeSet<Integer> scores = new TreeSet<>();
scores.add(30);
scores.add(10);
scores.add(20);

System.out.println(scores);                   // [10, 20, 30]
System.out.println(scores.getFirst());        // 10
System.out.println(scores.getLast());         // 30
System.out.println(scores.reversed());        // [30, 20, 10]
~~~

`TreeSet` is a `SequencedSet` because it has a defined order. However, that order is determined by `Comparable` or a `Comparator`, **not caller-chosen positions**:

~~~java
import java.util.TreeSet;

var scores = new TreeSet<Integer>();
scores.add(10);
scores.add(20);

// scores.addFirst(5); // UnsupportedOperationException
// scores.addLast(30); // UnsupportedOperationException
~~~

The `addFirst`/`addLast` methods still exist on the interface, but a sorted set refuses to force an element to the front/back contrary to its comparator. To insert into a sorted set, use `add` and let the comparator decide placement.

### 5.3. SequencedSet equals/hashCode ignores order

`SequencedSet` follows the `Set.equals`/`Set.hashCode` contract:

~~~java
import java.util.LinkedHashSet;
import java.util.List;

var a = new LinkedHashSet<>(List.of("A", "B"));
var b = new LinkedHashSet<>(List.of("B", "A"));

System.out.println(a.equals(b)); // true
System.out.println(a.reversed().equals(b.reversed())); // true
~~~

Two sets with different encounter orders are still considered equal if they have the same set of elements. Therefore, **ordering is not part of a set's equality contract**. If business logic needs order included in equality, store the data in an order-sensitive type (such as `List`) or define a dedicated domain value object.

## 6. SequencedMap<K,V>: map with first and last mappings

`SequencedMap<K,V>` extends `Map<K,V>` and adds these methods:

~~~java
interface SequencedMap<K,V> extends Map<K,V> {
    SequencedMap<K,V> reversed();

    Map.Entry<K,V> firstEntry();
    Map.Entry<K,V> lastEntry();
    Map.Entry<K,V> pollFirstEntry();
    Map.Entry<K,V> pollLastEntry();

    V putFirst(K key, V value);
    V putLast(K key, V value);

    SequencedSet<K> sequencedKeySet();
    SequencedCollection<V> sequencedValues();
    SequencedSet<Map.Entry<K,V>> sequencedEntrySet();
}
~~~

These signatures are an **abbreviated overview**; use the interfaces built into the JDK rather than redeclaring them.

### 6.1. Reading first/last mappings

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

LinkedHashMap<String,Integer> inventory = new LinkedHashMap<>();
inventory.put("A", 10);
inventory.put("B", 20);
inventory.put("C", 30);

Map.Entry<String,Integer> first = inventory.firstEntry();
Map.Entry<String,Integer> last = inventory.lastEntry();

System.out.println(first); // A=10
System.out.println(last);  // C=30
~~~

Unlike `SequencedCollection.getFirst()`, `SequencedMap.firstEntry()` and `lastEntry()` **return `null` when the map is empty**. The returned `Map.Entry` is a **snapshot of the mapping at the time of the call** and does not support `setValue()` to mutate the map. This snapshot covers only the key/value pair; it does not deep-copy nested key/value objects.

### 6.2. pollFirstEntry/pollLastEntry remove mappings

~~~java
import java.util.LinkedHashMap;

var queue = new LinkedHashMap<String, Integer>();
queue.put("job-A", 1);
queue.put("job-B", 2);
queue.put("job-C", 3);

var removed = queue.pollFirstEntry();

System.out.println(removed);        // job-A=1
System.out.println(queue.keySet()); // [job-B, job-C]
~~~

`pollFirstEntry()` and `pollLastEntry()` are optional mutations; when supported by the map, they return a snapshot entry for the removed mapping, or `null` if empty. Do not call `firstEntry()` if you intend to remove the element.

### 6.3. putFirst/putLast: inserting or repositioning mappings

~~~java
import java.util.LinkedHashMap;

var tasks = new LinkedHashMap<String, String>();
tasks.put("a", "open");
tasks.put("b", "pending");
tasks.put("c", "done");

tasks.putFirst("c", "review"); // Updates value and moves c to front
System.out.println(tasks.keySet()); // [c, a, b]

tasks.putLast("a", "ready");  // Updates value and moves a to end
System.out.println(tasks.keySet()); // [c, b, a]
~~~

When the key already exists, `putFirst`/`putLast` replaces the value and **repositions** the mapping. They return the **previous value** associated with the key, or `null` if there was no prior mapping (or if mapped to `null`—check `containsKey` if distinction is needed).

In a default insertion-order `LinkedHashMap`, calling `put` with an existing key **does not reposition** it, unlike `putFirst`/`putLast`.

### 6.4. TreeMap: putFirst/putLast are unsupported

~~~java
import java.util.TreeMap;

var ranks = new TreeMap<Integer,String>();
ranks.put(30, "third");
ranks.put(10, "first");
ranks.put(20, "second");

System.out.println(ranks.firstEntry()); // 10=first
System.out.println(ranks.lastEntry());  // 30=third

// ranks.putFirst(5, "new"); // UnsupportedOperationException
// ranks.putLast(40, "new"); // UnsupportedOperationException
~~~

`TreeMap` sorts by key; mappings cannot be placed at arbitrary positions. This follows the same rule as `TreeSet.addFirst`/`addLast`. When ordering is determined by a comparator, use regular `put`.

## 7. Sequenced views of a map

`SequencedMap` provides three view-returning APIs whose types express ordering:

| API | Return Type | Meaning |
| --- | --- | --- |
| `sequencedKeySet()` | `SequencedSet<K>` | Keys in encounter order |
| `sequencedValues()` | `SequencedCollection<V>` | Values in mapping encounter order |
| `sequencedEntrySet()` | `SequencedSet<Map.Entry<K,V>>` | Key/value pairs in encounter order |

Example:

~~~java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String,Integer> map = new LinkedHashMap<>();
map.put("first", 10);
map.put("second", 20);
map.put("third", 30);

System.out.println(map.sequencedKeySet().getFirst()); // first
System.out.println(map.sequencedValues().getLast());  // 30
System.out.println(map.sequencedEntrySet().getFirst()); // first=10

System.out.println(map.reversed().sequencedKeySet());
// [third, second, first]
~~~

### 7.1. Views are backed by the map, not copies

With `LinkedHashMap`, these views track the source mappings. If the map changes, views reflect changes according to the implementation's contract; if a view supports removal, removing through the view affects the map.

~~~java
import java.util.LinkedHashMap;

var map = new LinkedHashMap<String,Integer>();
map.put("alpha", 1);
map.put("beta", 2);

var keys = map.sequencedKeySet();
keys.removeFirst();

System.out.println(map); // {beta=2}
~~~

**Do not use** `sequencedKeySet().addFirst(...)` to insert a new key, `sequencedValues().addLast(...)` to add a value, or `sequencedEntrySet().addFirst(...)` to add an entry: **add** operations on these views are unsupported. Adding/repositioning mappings must go through `map.put`, `putFirst`, or `putLast` where supported by the implementation.

### 7.2. firstEntry vs. sequencedEntrySet().getFirst()

`map.firstEntry()` is specified to return a **snapshot entry**, so calling `entry.setValue(...)` is disallowed. By contrast, `map.sequencedEntrySet().getFirst()` returns an entry obtained from the view; whether it writes through to the map **depends on the implementation** and is not guaranteed solely by `SequencedMap`.

Therefore, the explicit way to update a value is `map.put(key, newValue)` or `map.replace(key, newValue)`. Do not rely on `Map.Entry.setValue` from an entry whose backing connection is uncertain.

### 7.3. Reversing the map also reverses key/value/entry views

~~~java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String,Integer> original = new LinkedHashMap<>();
original.put("A", 1);
original.put("B", 2);

SequencedMap<String,Integer> reverse = original.reversed();

System.out.println(reverse.firstEntry()); // B=2
System.out.println(reverse.sequencedKeySet()); // [B, A]

reverse.putFirst("C", 3); // With LinkedHashMap: adds C at the end of original
System.out.println(original.sequencedKeySet()); // [A, B, C]
~~~

Reversing order does not alter key-value associations; it only changes the view direction and order-related operations. When `reversed()` is used on a modifiable map, changes through the view can write back to the backing map.

## 8. Insertion order, access order, and sorted order

Distinguish three kinds of ordering from the outset:

| Order Type | Example | When Does It Change? |
| --- | --- | --- |
| Insertion-order | Default `LinkedHashSet`, `LinkedHashMap` | On adding new elements; or repositioning via `addFirst/addLast`, `putFirst/putLast` |
| Access-order | `LinkedHashMap` created with `accessOrder=true` | Certain access operations such as `get` can change position |
| Sorted-order | `TreeSet`, `TreeMap` | Determined by `Comparator`/`Comparable` |

### 8.1. LinkedHashMap with access-order

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

LinkedHashMap<String,Integer> lastAccess = new LinkedHashMap<>(
        16, 0.75f, true);

lastAccess.put("A", 1);
lastAccess.put("B", 2);
lastAccess.put("C", 3);

lastAccess.get("A"); // A moves to the end (most recently accessed)

System.out.println(lastAccess.sequencedKeySet());
// [B, C, A]
~~~

In an access-order map, `get` can alter encounter order; this is key for LRU caches, yet can also affect active iterators. Reading an entry is no longer always a "non-structural observation" in iterator terms.

**Do not infer from the interface name that every SequencedMap is an LRU map.** `SequencedMap` only requires a defined encounter order; it does not define caching, synchronization, eviction, or TTL policies.

### 8.2. Sorted-order and comparator consistency

`TreeSet`/`TreeMap` use the comparator to place elements and determine which keys/elements count as duplicates in sort order. If the comparator is inconsistent with `equals`, the collection may not satisfy the general `Set`/`Map` contract.

A practical rule: for domain keys, pick `Comparable`/`Comparator` so that `compare(a,b)==0` reflects the expected key-uniqueness concept. Do not use a comparator purely to force display sorting if doing so collapses distinct business keys.

## 9. Ordering and equality

Do not confuse **encounter order** with the **`equals` contract**.

| Type | Does `equals()` Consider Position? | Example |
| --- | --- | --- |
| `List` | Yes, compares element by position | `[A,B]` differs from `[B,A]` |
| `Set`/`SequencedSet` | No, compares element membership | `{A,B}` equals `{B,A}` |
| `Map`/`SequencedMap` | No, compares mappings | Two maps with identical key/value pairs are equal even with different order |
| `SequencedCollection` in general | Does not specify `equals`/`hashCode` itself | Depends on subtype/implementation contract |

~~~java
import java.util.LinkedHashMap;
import java.util.List;

System.out.println(List.of("A", "B").equals(List.of("B", "A")));
// false

var first = new LinkedHashMap<String,Integer>();
first.put("A", 1);
first.put("B", 2);

var second = new LinkedHashMap<String,Integer>();
second.put("B", 2);
second.put("A", 1);

System.out.println(first.equals(second)); // true
~~~

If order is part of the business value (such as a schedule or workflow step sequence), use a structure and `equals` that respects order—typically a `List` or a value object wrapping an immutable list.

## 10. When should an API accept SequencedCollection instead of List?

If a method only needs:

- A defined traversal order.
- Head/tail access.
- Forward or reverse traversal.
- No indexing, middle insertions, or list-specific algorithms.

Then accepting `SequencedCollection<E>` makes the API more general:

~~~java
import java.util.SequencedCollection;

public final class EventPrinter {
    private EventPrinter() {}

    public static <E> void printLatestFirst(
            SequencedCollection<E> events) {
        for (E event : events.reversed()) {
            System.out.println(event);
        }
    }
}
~~~

This method accepts `ArrayList`, `ArrayDeque`, `LinkedHashSet`, and `TreeSet`, provided the input satisfies `SequencedCollection<E>`. Requiring `List<E>` would unnecessarily exclude other ordered collections.

**Do not replace List with SequencedCollection in every API.** If logic requires `get(index)`, `subList`, positional random access, or list equality semantics, `List` expresses the requirement accurately.

Similarly:

- Accept `SequencedSet<E>` when you need **uniqueness and ordering**.
- Accept `SequencedMap<K,V>` when you need **ordered mappings**.
- Accept `SortedSet<E>`/`SortedMap<K,V>` when you require **comparator-sorted order**.
- Accept `Deque<E>` when you need queue/deque operation contracts (`peek`/`poll`/`offer`), not just "being ordered".

### 10.1. Do not cast arbitrarily

~~~java
import java.util.HashSet;
import java.util.SequencedSet;
import java.util.Set;

Set<String> unknownOrder = new HashSet<>();
unknownOrder.add("A");

// Do not do this:
// SequencedSet<String> ordered = (SequencedSet<String>) unknownOrder;
// Throws ClassCastException at runtime.
~~~

To **create an insertion-ordered collection from input**, pick an explicit implementation:

~~~java
import java.util.LinkedHashSet;
import java.util.SequencedSet;
import java.util.Set;

Set<String> input = Set.of("A", "B", "C");
SequencedSet<String> ordered = new LinkedHashSet<>(input);
~~~

In this example, `ordered` iterates in whatever encounter order `input`'s iterator provided, yet `Set.of` promises no input order, so do not expect `A,B,C` reliably. If `A,B,C` order is needed, supply the source data via `List.of("A", "B", "C")`.

## 11. Unmodifiable sequenced views and snapshots

Since JDK 21, `Collections` provides wrappers that preserve sequenced interfaces:

- `Collections.unmodifiableSequencedCollection(...)`.
- `Collections.unmodifiableSequencedSet(...)`.
- `Collections.unmodifiableSequencedMap(...)`.

They create **unmodifiable views**, not automatic data copies.

### 11.1. Unmodifiable views still reflect backing data changes

~~~java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.SequencedSet;

LinkedHashSet<String> source = new LinkedHashSet<>();
source.add("A");

SequencedSet<String> readOnly =
        Collections.unmodifiableSequencedSet(source);

source.add("B");
System.out.println(readOnly); // [A, B]

// readOnly.addFirst("C"); // UnsupportedOperationException
~~~

The wrapper blocks mutations through itself, yet callers holding `source` can still modify the backing collection. Therefore, **unmodifiable is not synonymous with an immutable snapshot**.

### 11.2. Creating an order-preserving snapshot for SequencedSet

When you need a snapshot disallowing modification via the set interface while preserving encounter order at copy time:

~~~java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.SequencedSet;

LinkedHashSet<String> original = new LinkedHashSet<>();
original.add("A");
original.add("B");

SequencedSet<String> snapshot =
        Collections.unmodifiableSequencedSet(
                new LinkedHashSet<>(original));

original.add("C");
System.out.println(snapshot); // [A, B]
~~~

Here `snapshot` has its own **private backing copy**; external code holds no mutable reference to that backing copy. Still, the inner elements remain shallow references: `SequencedSet<MutableObject>` requires evaluating deep copies or using immutable value objects.

### 11.3. Ordered snapshot for maps

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.SequencedMap;

LinkedHashMap<String,Integer> original = new LinkedHashMap<>();
original.put("A", 1);
original.put("B", 2);

SequencedMap<String,Integer> snapshot =
        Collections.unmodifiableSequencedMap(
                new LinkedHashMap<>(original));

original.put("C", 3);
System.out.println(snapshot.sequencedKeySet()); // [A, B]
~~~

`Map.copyOf(original)` is an appropriate immutable map when order **does not** matter, but `Map.copyOf` makes no promise to preserve encounter order and does not return `SequencedMap`. If order is part of the contract, snapshotting with `LinkedHashMap` + an unmodifiable sequenced wrapper expresses that clearly.

### 11.4. Differences in ordering between List.of, Set.of, and Map.of

- `List.of(...)` returns an unmodifiable `List`; `List` has encounter order, so `getFirst`/`getLast`/`reversed` reads are supported.
- `Set.of(...)` returns a `Set` with no guaranteed encounter order and is **not** exposed as `SequencedSet`.
- `Map.of(...)` returns a `Map` with no guaranteed encounter order and is **not** exposed as `SequencedMap`.

**Do not** build ordering assumptions into config data just because a map/set factory happened to iterate in a particular order on one run.

## 12. Empty cases and exceptions to remember

| Call | When Collection/Map is Empty | If Operation is Unsupported |
| --- | --- | --- |
| `SequencedCollection.getFirst()` | `NoSuchElementException` | Not applicable |
| `SequencedCollection.getLast()` | `NoSuchElementException` | Not applicable |
| `SequencedCollection.removeFirst/Last()` | `NoSuchElementException` if operation is supported | `UnsupportedOperationException` |
| `SequencedMap.firstEntry()/lastEntry()` | `null` | Not applicable |
| `SequencedMap.pollFirstEntry()/pollLastEntry()` | `null` if supported | `UnsupportedOperationException` |
| `SequencedCollection.addFirst/addLast(e)` | Inserts if supported | `UnsupportedOperationException` |
| `SequencedMap.putFirst/putLast(k,v)` | Inserts if supported | `UnsupportedOperationException` |

Beyond these exceptions, conditions such as disallowed nulls, incompatible element types, or faulty comparators can still throw implementation-specific exceptions.

### 12.1. Checking emptiness before reading

~~~java
import java.util.NoSuchElementException;
import java.util.SequencedCollection;

public final class FirstElement {
    public static <E> E requireFirst(SequencedCollection<E> items) {
        if (items.isEmpty()) {
            throw new NoSuchElementException("No elements");
        }
        return items.getFirst();
    }
}
~~~

This example illustrates a collection used within a single control flow without concurrent modification. For mutable concurrent collections, state can change between `isEmpty()` and `getFirst()`; design atomic operations or exception handling matching that collection's API.

## 13. Practical example: deduplicated task queue

Goal: store unique task IDs, allow prioritizing a task by moving it to the front, process in order, and inspect a reversed view:

~~~java
import java.util.LinkedHashSet;
import java.util.Objects;
import java.util.SequencedSet;

public final class TaskQueue {
    private final SequencedSet<String> pending = new LinkedHashSet<>();

    public void submit(String taskId) {
        pending.add(Objects.requireNonNull(taskId, "taskId"));
    }

    public void prioritize(String taskId) {
        taskId = Objects.requireNonNull(taskId, "taskId");
        if (!pending.contains(taskId)) {
            throw new IllegalArgumentException("Unknown task: " + taskId);
        }
        pending.addFirst(taskId);
    }

    public String takeNext() {
        return pending.removeFirst();
    }

    public SequencedSet<String> newestFirstView() {
        return java.util.Collections.unmodifiableSequencedSet(
                pending.reversed());
    }
}
~~~

Usage example:

~~~java
TaskQueue queue = new TaskQueue();
queue.submit("A");
queue.submit("B");
queue.submit("C");

queue.prioritize("C");
System.out.println(queue.takeNext()); // C
System.out.println(queue.newestFirstView()); // [B, A]
~~~

This is a single-threaded model illustrating the `SequencedSet` contract. `newestFirstView()` is a **read-only view**, **not a snapshot**; method names should reflect actual system semantics. If concurrent processing is required, select suitable structures/operations and manage synchronization. `LinkedHashSet` itself is not thread-safe.

If you need a queue allowing duplicate IDs, `SequencedSet` would be wrong because `Set` deduplicates; consider `Deque`. If strict FIFO without repositioning is needed, do not expose `prioritize`.

## 14. Practical example: ordered configuration and reversed preview

Suppose a system displays configuration steps in encounter order, allows moving items to the front/end, yet read APIs must prevent callers from mutating directly:

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.SequencedMap;

public final class OrderedSettings {
    private final LinkedHashMap<String,String> settings =
            new LinkedHashMap<>();

    public void putAtEnd(String key, String value) {
        settings.putLast(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(value, "value"));
    }

    public void putAtStart(String key, String value) {
        settings.putFirst(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(value, "value"));
    }

    public SequencedMap<String,String> snapshot() {
        return Collections.unmodifiableSequencedMap(
                new LinkedHashMap<>(settings));
    }

    public Map.Entry<String,String> first() {
        return settings.firstEntry();
    }
}
~~~

Example:

~~~java
OrderedSettings config = new OrderedSettings();
config.putAtEnd("locale", "vi-VN");
config.putAtEnd("theme", "dark");
config.putAtStart("theme", "light");

System.out.println(config.snapshot().sequencedKeySet());
// [theme, locale]

System.out.println(config.first());
// theme=light
~~~

Here `snapshot()` copies the map structure before wrapping; callers cannot mutate the internal map through the return value. Because values are immutable `String`s, a shallow copy suffices for this model.

## 15. Quick comparison with existing APIs

| Requirement | Modern API to Consider | Notes |
| --- | --- | --- |
| Read first/last element of a list | `list.getFirst()/getLast()` | Consistent with sequenced APIs |
| Traverse a List from the end | `list.reversed()` | Reverse view, does not copy |
| Traverse an ordered Set from the end | `sequencedSet.reversed()` | No need to convert to List |
| Move a `LinkedHashSet` element to the front | `set.addFirst(element)` | Can reposition an existing element |
| Move a `LinkedHashMap` mapping to the end | `map.putLast(key,value)` | Can reposition an existing key |
| Get the last key of an ordered map | `map.lastEntry()` | Returns entry snapshot or null |
| View ordered and reversible keys | `map.sequencedKeySet()` | View, does not copy automatically |
| Create a read-only view preserving order | `Collections.unmodifiableSequencedMap(...)` | View; copy backing first if a snapshot is needed |
| Need sorted-order | `TreeSet`/`TreeMap` | Do not force position with addFirst/putFirst |
| Need random access by index | `List` | SequencedCollection has no index |

There is no need to write array-reversal algorithms or dump elements into an `ArrayList` just to traverse a `LinkedHashSet` in reverse when `reversed()` satisfies the contract. However, longstanding APIs like `Collections.reverse` or `NavigableSet.descendingSet` **remain valid** in appropriate contexts; the goal is picking the API that clearly expresses intent, not dismissing older APIs as "legacy".

## 16. Common mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| `SequencedCollection` means always mutable | `UnsupportedOperationException` | Treat mutation as optional; pick the right implementation/wrapper |
| `reversed()` creates a copy | View remains linked to backing collection | Copy explicitly when a snapshot is needed |
| Using `HashSet`/`HashMap` when encounter order matters | Order is not guaranteed | Use `LinkedHashSet`/`LinkedHashMap` or sorted types |
| Expecting `TreeSet.addFirst`/`TreeMap.putFirst` to reorder | Throws UOE | Sorted order is determined by comparator |
| Calling `getFirst()` on an empty collection | `NoSuchElementException` | Check emptiness or handle exception per contract |
| Expecting `firstEntry()` to throw like `getFirst()` | Fails to handle `null` | Handle `null` for empty maps |
| Calling `firstEntry().setValue(...)` | Snapshot entry does not modify map | Use `put`/`replace` |
| Adding keys via `sequencedKeySet().addFirst` | Unsupported operation | Insert via the map |
| Assuming `Set.equals` checks encounter order | Equality ignores order changes | Use a list/value object if order is part of equality |
| Using `Map.copyOf` expecting a SequencedMap | Order has no contract | Copy into `LinkedHashMap` and wrap in sequenced view |
| Modifying collection while iterating reverse view | May hit ConcurrentModificationException | Avoid unsynchronized concurrent edits |
| Treating `SequencedMap` as a concurrent LRU cache | Race conditions and missing eviction policy | Design dedicated caching/synchronization |

## 17. Design and review checklist

- [ ] Identify the business ordering: insertion-order, access-order, or sorted-order.
- [ ] Choose `SequencedCollection` when encounter order is needed without indexing.
- [ ] Choose `SequencedSet` when an ordered set of unique elements is needed.
- [ ] Choose `SequencedMap` when ordered key-value mappings are needed.
- [ ] Never assume `HashSet`/`HashMap` or `Set.of`/`Map.of` have a fixed encounter order.
- [ ] Treat `addFirst/addLast` and `putFirst/putLast` as optional mutations.
- [ ] Never force explicit positions on sorted collections against their comparator.
- [ ] Treat `reversed()` as a view, not a snapshot and not inherently thread-safe.
- [ ] Account for empty collections/maps and the difference between `NoSuchElementException` and `null`.
- [ ] Use `sequencedKeySet/Values/EntrySet` when read APIs need to express encounter order.
- [ ] Update maps only through map APIs, not by relying on writable `Map.Entry` snapshots.
- [ ] When returning data to callers, decide explicitly between live view, unmodifiable view, and snapshot.
- [ ] Remember the shallow-copy caveat when elements or value objects are mutable.
- [ ] When using parallel streams, choose terminal operations matching ordering requirements.
- [ ] Test scenarios where elements/keys already exist before calling `addFirst/putLast`.
- [ ] With multiple threads, enforce thread safety and memory visibility per the implementation contract, not by relying on sequenced interfaces.

## 18. Official documentation sources

- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431) — motivation, design, and introduction of the three interfaces in JDK 21.
- [Java SE 27 API — SequencedCollection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedCollection.html) — encounter order, head/tail get/add/remove, reversed views.
- [Java SE 27 API — SequencedSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedSet.html) — interface combining Set and SequencedCollection; Set equality.
- [Java SE 27 API — SequencedMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedMap.html) — first/last entries, putFirst/putLast, and ordered views.
- [Java SE 27 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashSet.html) — insertion-order, addFirst/addLast, and repositioning.
- [Java SE 27 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashMap.html) — insertion-order/access-order and putFirst/putLast.
- [Java SE 27 API — TreeSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeSet.html) — sorted-order, sequenced operations, and limitations.
- [Java SE 27 API — TreeMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeMap.html) — sorted-order and unsupported putFirst/putLast.
- [Java SE 27 API — Collections](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html) — unmodifiableSequencedCollection/Set/Map wrappers.
- [Java SE — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/27/core/creating-sequenced-collections-sets-and-maps.html) — official guide to sequenced APIs.

**Conclusion:** Sequenced interfaces let Java express encounter order directly in API types and provide unified head/tail operations alongside reverse-ordered views. Choosing the right implementation based on **how order is determined**, distinguishing **views from snapshots**, and treating mutation as **optional** are the three most important principles when using these APIs in Java 27.
