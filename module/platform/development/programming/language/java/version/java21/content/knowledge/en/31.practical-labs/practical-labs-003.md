# Designing Double-Ended APIs with SequencedCollection, Set, and Map

Java 21 introduces **Sequenced Collections** to represent collections with a well-defined encounter order and provide uniform operations at both ends. When designing APIs, you can use `SequencedCollection<E>` for sequences of elements, `SequencedSet<E>` for ordered unique elements, and `SequencedMap<K,V>` for ordered mappings.

This lab builds three components: a bounded-capacity history, an ordered set of tags, and an ordered mapping registry. Each API supports reading, adding, or removing at the front and back, while distinguishing reverse views from snapshots to avoid accidentally letting callers mutate internal state.

## 1. Design Requirements

Suppose a service needs to store recent operation history, maintain tag priority order, and register endpoints in processing order. The API must support:

- Reading the first and last elements.
- Adding or moving an element to the front or back when supported by the implementation.
- Removing the first or last element.
- Iterating in reverse order without manually reversing the collection.
- Preserving the distinct semantics of List, Set, and Map.
- Clearly specifying whether a collection is mutable or immutable, and whether a view is writable or read-only.
- Not relying on the iteration order of `HashSet` or `HashMap`.

## 2. Choosing the Right Interface and Implementation

| Need | Recommended Interface | Common Implementation |
|---|---|---|
| Sequence of elements, duplicates allowed, double-ended operations | `SequencedCollection<E>`, or `Deque<E>` if queue API is needed | `ArrayDeque`, `LinkedList` |
| Unique elements, preserving insertion or priority order | `SequencedSet<E>` | `LinkedHashSet` |
| Unique keys, preserving mapping order | `SequencedMap<K,V>` | `LinkedHashMap` |
| Order determined by a comparator | `SequencedSet<E>` / `SequencedMap<K,V>` via `SortedSet` / `SortedMap` | `TreeSet`, `TreeMap` |

`HashSet` and `HashMap` do not provide a stable encounter order, making them unsuitable if an API needs ordered operations at both ends. `LinkedHashSet` and `LinkedHashMap` fit adjustable insertion order.

`TreeSet` and `TreeMap` are also sequenced collections, but their order is governed by a comparator or natural ordering. Operations that arbitrarily place elements at the front or back—such as `addFirst`, `addLast`, `putFirst`, and `putLast`—are incompatible with sorted order and may throw `UnsupportedOperationException`.

## 3. Double-Ended Operations in the Java 21 API

`SequencedCollection<E>` provides common operations:

| Method | Meaning | When Empty or Unsupported |
|---|---|---|
| `addFirst(e)` | Adds an element at the start of encounter order | May throw `UnsupportedOperationException` if writes are unsupported |
| `addLast(e)` | Adds an element at the end of encounter order | May throw `UnsupportedOperationException` if writes are unsupported |
| `getFirst()` | Reads the first element | Throws `NoSuchElementException` if empty |
| `getLast()` | Reads the last element | Throws `NoSuchElementException` if empty |
| `removeFirst()` | Removes and returns the first element | Throws `NoSuchElementException` if empty |
| `removeLast()` | Removes and returns the last element | Throws `NoSuchElementException` if empty |
| `reversed()` | Returns a reverse-ordered view | Does not mutate the original data at call time |

For `SequencedSet<E>`, front/back operations preserve uniqueness. For `SequencedMap<K,V>`, the corresponding operations act on mappings:

| SequencedSet | SequencedMap | Meaning |
|---|---|---|
| `addFirst(e)` | `putFirst(k, v)` | Places the element/mapping at the front |
| `addLast(e)` | `putLast(k, v)` | Places the element/mapping at the end |
| `getFirst()` | `firstEntry()` | Reads the first element/mapping |
| `getLast()` | `lastEntry()` | Reads the last element/mapping |
| `removeFirst()` | `pollFirstEntry()` | Removes and returns the first element/mapping |
| `removeLast()` | `pollLastEntry()` | Removes and returns the last element/mapping |
| `reversed()` | `reversed()` | Reverse view with reversed encounter order |

Key difference to remember: `SequencedMap.firstEntry()` and `lastEntry()` return `null` when the map is empty; `pollFirstEntry()` and `pollLastEntry()` also return `null` when no mapping exists. `SequencedCollection.getFirst()` and `getLast()` throw `NoSuchElementException` when empty.

## 4. Lab A: Building a Bounded-Capacity History

Requirement: store up to N events from oldest to newest. When adding a new event at the end exceeds capacity, evict the oldest event from the front. Callers need snapshots in both directions.

`ArrayDeque` is a good choice because it supports efficient double-ended operations, allows duplicates, and disallows `null`.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class RecentHistory<E> {
    private final Deque<E> events = new ArrayDeque<>();
    private final int capacity;

    public RecentHistory(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void record(E event) {
        events.addLast(Objects.requireNonNull(event, "event"));
        while (events.size() > capacity) {
            events.removeFirst();
        }
    }

    public Optional<E> oldest() {
        return Optional.ofNullable(events.peekFirst());
    }

    public Optional<E> newest() {
        return Optional.ofNullable(events.peekLast());
    }

    public Optional<E> removeOldest() {
        return Optional.ofNullable(events.pollFirst());
    }

    public Optional<E> removeNewest() {
        return Optional.ofNullable(events.pollLast());
    }

    public List<E> oldestFirstSnapshot() {
        return List.copyOf(events);
    }

    public List<E> newestFirstSnapshot() {
        return List.copyOf(events.reversed());
    }
}
```

`record()` appends at the end because the newest event must be at the end of encounter order. When capacity is exceeded, `removeFirst()` evicts the oldest event. `peekFirst()` and `peekLast()` return `null` when empty, so they are wrapped in `Optional`.

The snapshot methods use `List.copyOf(...)`: the caller receives an independent list, cannot modify the returned list, and cannot alter internal history. Since `ArrayDeque` forbids `null`, `List.copyOf` encounters no issues with null elements.

## 5. Using SequencedCollection as a Generic Parameter Type

If an API only needs to read encounter order and create a reversed snapshot, it does not need to depend on `Deque` or a specific implementation:

```java
import java.util.List;
import java.util.SequencedCollection;

static <E> List<E> reverseSnapshot(SequencedCollection<E> source) {
    return List.copyOf(source.reversed());
}
```

This method accepts different sequenced implementations, such as `ArrayList`, `LinkedList`, or `ArrayDeque`. The more general the parameter type, the more reusable the API; only use `Deque` when queue/stack operations such as `offer`, `poll`, or `push` are also needed.

## 6. Lab B: Ordered Set of Unique Tags

Requirement: manage a record's set of tags. Duplicate tags are not allowed, but callers can move an existing tag to the front or back to change its priority order.

`LinkedHashSet` implements `SequencedSet`. When an element already exists in the set, `addFirst` or `addLast` repositions that element to the front or back instead of creating a duplicate.

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.SequencedSet;

public final class OrderedTags<E> {
    private final SequencedSet<E> tags = new LinkedHashSet<>();

    public void prioritize(E tag) {
        tags.addFirst(Objects.requireNonNull(tag, "tag"));
    }

    public void addLowestPriority(E tag) {
        tags.addLast(Objects.requireNonNull(tag, "tag"));
    }

    public E highestPriority() {
        return tags.getFirst();
    }

    public E lowestPriority() {
        return tags.getLast();
    }

    public E removeHighestPriority() {
        return tags.removeFirst();
    }

    public E removeLowestPriority() {
        return tags.removeLast();
    }

    public List<E> snapshot() {
        return List.copyOf(tags);
    }

    public List<E> reverseSnapshot() {
        return List.copyOf(tags.reversed());
    }
}
```

Example:

```java
OrderedTags<String> tags = new OrderedTags<>();
tags.addLowestPriority("java");
tags.addLowestPriority("database");
tags.addLowestPriority("observability");
tags.prioritize("database");

System.out.println(tags.snapshot());
// [database, java, observability]
```

`"database"` already existed, so it was moved to the front. The set still contains only one `"database"` element.

Do not rely on `Set.equals()` to check order. `Set` equality checks membership only; two sets with the same elements in different encounter orders are still equal under the `Set` contract.

## 7. Lab C: Ordered Registry Using SequencedMap

Requirement: store handlers in priority order. Support registering mappings at the front/back, reading the highest/lowest priority mapping, removing mappings at either end, and viewing in reverse order.

`LinkedHashMap` is the right implementation for adjustable order. The external API uses `SequencedMap<K,V>` to clearly express the ordering contract.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.SequencedMap;

public final class OrderedRegistry<K, V> {
    public record Mapping<K, V>(K key, V value) {}

    private final SequencedMap<K, V> entries = new LinkedHashMap<>();

    public void registerFirst(K key, V value) {
        entries.putFirst(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(value, "value"));
    }

    public void registerLast(K key, V value) {
        entries.putLast(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(value, "value"));
    }

    public Optional<Mapping<K, V>> first() {
        return Optional.ofNullable(copy(entries.firstEntry()));
    }

    public Optional<Mapping<K, V>> last() {
        return Optional.ofNullable(copy(entries.lastEntry()));
    }

    public Optional<Mapping<K, V>> removeFirst() {
        return Optional.ofNullable(copy(entries.pollFirstEntry()));
    }

    public Optional<Mapping<K, V>> removeLast() {
        return Optional.ofNullable(copy(entries.pollLastEntry()));
    }

    public List<K> keysOldestFirst() {
        return List.copyOf(entries.sequencedKeySet());
    }

    public List<Mapping<K, V>> newestFirstSnapshot() {
        List<Mapping<K, V>> result = new ArrayList<>();
        for (Map.Entry<K, V> entry
                : entries.reversed().sequencedEntrySet()) {
            result.add(new Mapping<>(entry.getKey(), entry.getValue()));
        }
        return List.copyOf(result);
    }

    public SequencedMap<K, V> newestFirstReadOnlyView() {
        return Collections.unmodifiableSequencedMap(entries.reversed());
    }

    private Mapping<K, V> copy(Map.Entry<K, V> entry) {
        return entry == null ? null : new Mapping<>(entry.getKey(), entry.getValue());
    }
}
```

`registerFirst` and `registerLast` use `putFirst`/`putLast`. If the key already exists, the mapping is updated and repositioned to the front or back. `firstEntry`/`lastEntry` read the mappings at both ends; `pollFirstEntry`/`pollLastEntry` remove and return the mapping, or `null` if the map is empty.

`Mapping` is a snapshot of a key/value pair, preventing callers from holding a `Map.Entry` tied to the internal map. This is a shallow copy: if the key or value is a mutable object, the record still holds a reference to that object. `newestFirstSnapshot()` creates an independent list in reverse order. `newestFirstReadOnlyView()` returns a view that prevents caller writes while still reflecting updates to the backing map; it is a live view, not a snapshot.

Usage example:

```java
OrderedRegistry<String, String> registry = new OrderedRegistry<>();
registry.registerLast("search", "SearchHandler");
registry.registerLast("billing", "BillingHandler");
registry.registerFirst("health", "HealthHandler");

System.out.println(registry.keysOldestFirst());
// [health, search, billing]

registry.registerFirst("billing", "NewBillingHandler");
System.out.println(registry.keysOldestFirst());
// [billing, health, search]

System.out.println(registry.newestFirstSnapshot());
// [Mapping[key=search, value=SearchHandler],
//  Mapping[key=health, value=HealthHandler],
//  Mapping[key=billing, value=NewBillingHandler]]
```

## 8. Reverse Views and Snapshots Have Different Contracts

`reversed()` returns a view with reversed encounter order. For mutable collections that support the corresponding operations, changes through the view are reflected in the original collection and vice versa.

| Return Strategy | Reflects Subsequent Updates? | Can Caller Write? | When to Use |
|---|---|---|---|
| `source.reversed()` | Yes, because it is a backed view | Possibly, depending on collection and operation | Caller is permitted to mutate directly through the view |
| `Collections.unmodifiableSequencedCollection(source.reversed())` | Yes, still a live view | No, blocked by wrapper | Want to expose a read-only view that reflects new state |
| `List.copyOf(source.reversed())` | No | No | Want to return an immutable snapshot at call time |
| `new LinkedHashMap<>(map.reversed())` | No | Copy can be mutable | Want to create an independent map preserving reversed order |

`reversed().reversed()` returns the original collection under the Sequenced Collections contract. Do not call `Collections.reverse(...)` if the goal is merely to provide reverse iteration order: that method mutates the list in place, whereas `reversed()` creates a view.

## 9. Views of SequencedMap

`SequencedMap` provides three views with encounter order:

- `sequencedKeySet()` returns a `SequencedSet<K>` in key order.
- `sequencedValues()` returns a `SequencedCollection<V>` in mapping order.
- `sequencedEntrySet()` returns a `SequencedSet<Map.Entry<K,V>>` in entry order.

These views are backed by the map. Removing a key via `sequencedKeySet()` or removing an entry via `sequencedEntrySet()` mutates the underlying map if the operation is supported. Do not expose mutable views outside the owning class if callers are not allowed to alter state.

Example creating a key snapshot in priority order:

```java
List<String> keys = List.copyOf(registryMap.sequencedKeySet());
List<String> reverseKeys =
        List.copyOf(registryMap.reversed().sequencedKeySet());
```

`Map.equals()` ignores encounter order. To test or display mapping order, iterate `sequencedEntrySet()` or convert keys/entries into a `List` snapshot.

## 10. Testing Double-Ended Operation Contracts

Tests should verify both data and encounter order. Example with JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedMap;
import java.util.SequencedSet;
import org.junit.jupiter.api.Test;

class SequencedApiTest {
    @Test
    void listReverseViewUsesReverseOrderAndWritesThrough() {
        List<String> original =
                new ArrayList<>(List.of("A", "B", "C"));
        List<String> reversed = original.reversed();

        assertIterableEquals(List.of("C", "B", "A"), reversed);
        reversed.addFirst("D");
        assertIterableEquals(List.of("A", "B", "C", "D"), original);
        assertSame(original, reversed.reversed());
    }

    @Test
    void sequencedSetRepositionsAnExistingElement() {
        SequencedSet<String> tags = new LinkedHashSet<>();
        tags.addLast("A");
        tags.addLast("B");
        tags.addLast("C");

        tags.addFirst("B");

        assertIterableEquals(List.of("B", "A", "C"),
                new ArrayList<>(tags));
    }

    @Test
    void sequencedMapCanMoveAnExistingMappingToTheEnd() {
        SequencedMap<String, Integer> map = new LinkedHashMap<>();
        map.putLast("A", 1);
        map.putLast("B", 2);
        map.putLast("C", 3);

        map.putLast("B", 20);

        assertIterableEquals(List.of("A", "C", "B"),
                new ArrayList<>(map.sequencedKeySet()));
        assertEquals(20, map.get("B"));
        assertEquals(map, map.reversed());
    }
}
```

The first test confirms that a `List`'s reverse view has reversed order and writes through to the original list. The set test confirms that a duplicate element is repositioned without creating a duplicate entry. The map test confirms that an existing mapping can be moved to the end and that `Map.equals()` is still not an order assertion.

For `Set` and `Map`, always convert encounter order into a list or use `assertIterableEquals`. `assertEquals(setA, setB)` and `assertEquals(mapA, mapB)` only verify equality per the Set/Map contract, not iteration order.

## 11. Implementation-Specific Limitations

Not every `SequencedCollection` supports every write operation:

- `List.of(...)` is immutable; write operations through its view are also rejected.
- `Arrays.asList(...)` allows replacing elements but does not support resizing; `set` works while `addFirst` or `removeLast` does not.
- `ArrayDeque` supports double-ended operations but does not allow `null`.
- `LinkedHashSet` and `LinkedHashMap` allow adjusting encounter order via front/back methods.
- `TreeSet` and `TreeMap` maintain sorted order; an element cannot be arbitrarily inserted at the front or back if that position violates the comparator.
- Unmodifiable wrappers preserve read/reverse capabilities while blocking write operations through the wrapper.

The `addFirst`, `addLast`, `putFirst`, and `putLast` operations can be optional operations. API designs should clearly document which operations implementations are required to support and handle `UnsupportedOperationException` at the appropriate boundaries.

## 12. Null, Empty, and API Errors

Choose a null policy upfront. `ArrayDeque` forbids null; `LinkedHashSet` and `LinkedHashMap` may allow null depending on the implementation. The examples in this article proactively reject null with `Objects.requireNonNull` to avoid confusing null with an empty result.

For collections:

- Use `getFirst()`/`getLast()` if an empty collection is an error condition under the contract; they throw `NoSuchElementException`.
- Use `Deque`'s `peekFirst()`/`peekLast()` if you want `null` when empty, which can then be wrapped in `Optional` if nulls are not stored.
- Use `pollFirst()`/`pollLast()` to remove safely when empty without throwing `NoSuchElementException`.

For maps, `firstEntry`, `lastEntry`, `pollFirstEntry`, and `pollLastEntry` return `null` when the map is empty. If a map allows null values, clearly distinguish a missing entry from an entry with a null value; a snapshot record or `Optional<Mapping<K,V>>` makes that distinction explicit.

## 13. Thread Safety and View Ownership

`ArrayDeque`, `LinkedHashSet`, and `LinkedHashMap` do not become thread-safe merely by implementing Sequenced interfaces. Reverse views and map views also share the backing collection, so concurrent reads and writes still require appropriate synchronization.

In production APIs:

- Keep mutable collections inside the owning class if callers do not need write access.
- Return an immutable snapshot when callers only need data as of the call time.
- Only return a backed view when callers should see live updates and read/write permissions are clearly defined.
- If shared across multiple threads, use locks or appropriate concurrent data structures; do not assume a reverse view provides synchronization.
- Do not iterate a collection while another thread structurally modifies it if the implementation does not support concurrent modification.

## 14. Choosing the Right API for Each Problem

| Problem | Choice | Reason |
|---|---|---|
| Bounded history of N events | `Deque<E>` / `ArrayDeque<E>` | Append at end, evict from front, efficient reads at both ends |
| Unique priority list | `SequencedSet<E>` / `LinkedHashSet<E>` | Maintains uniqueness and allows moving elements to front/back |
| Ordered mapping registry | `SequencedMap<K,V>` / `LinkedHashMap<K,V>` | Manages mappings and repositions at either end |
| Comparator-ordered data | `SortedSet`/`SortedMap` via Sequenced interfaces | Order governed by comparator, no arbitrary repositioning |
| Caller needs stable data as of return time | Snapshot via `List.copyOf` or ordered copy | Prevents caller from observing subsequent mutations |
| Caller needs a view always reflecting new data | `reversed()` or unmodifiable sequenced wrapper | Live view sharing the backing collection |

## 15. Self-Practice Exercises

1. Extend `RecentHistory<E>` with `removeNewest()` and methods returning the first/last events without modifying history.
2. Add `moveToFront(E)` to `OrderedTags<E>`; if the tag is absent, add it, and if present, move it to the front.
3. Add `moveToEnd(K,V)` to `OrderedRegistry<K,V>` and define its behavior when the key already exists.
4. Write a test proving `reversed().reversed()` returns the original collection.
5. Write a test confirming mutations via the reverse view update the backing collection.
6. Write a test with `List.of(...)` confirming write operations throw `UnsupportedOperationException`.
7. Experiment with `TreeSet`/`TreeMap` and document why front/back add/put operations conflict with comparator order.
8. Replace an API returning a mutable view with an immutable snapshot, then compare behavior when the backing collection changes.

## 16. Compiling with Java 21

Sequenced Collections were finalized in Java 21 via JEP 431. The interfaces and methods in this article are final APIs and do not require enabling Preview.

```bash
javac --release 21 -d out src/RecentHistory.java
```

When compiling a real project, set toolchain/release to 21 and run on JDK 21. When running on newer JDKs, Sequenced Collections APIs remain standard APIs; check the corresponding runtime documentation for other changes outside the scope of this lab.

## 17. References

- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — Deque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Deque.html)
- [Java SE 21 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html)
- [Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Java SE 21 API — Collections](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html)
