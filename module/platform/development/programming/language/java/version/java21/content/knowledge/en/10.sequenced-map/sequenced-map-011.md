# Applying Ordered Maps to Access History, Queues, and Caches

`SequencedMap<K, V>` in Java 21 represents a map with a well-defined encounter order and supports operations at both the beginning and the end. In addition to storing key-value mappings like `Map`, this interface lets you place a mapping at the beginning or end, read/remove mappings at both ends, and create a reverse-ordered view using `reversed()`.

These capabilities fit data structures that must preserve order, such as event histories, keyed job queues, and LRU (Least Recently Used) caches. Each problem has its own ordering rules: histories typically keep chronological occurrence order, queues typically dequeue the oldest item first, and LRU orders by most recent access. You must choose the right implementation mode and understand that a map cannot store multiple mappings with the same key.

## 1. SequencedMap and Ordered Operations

`SequencedMap<K, V>` belongs to the `java.util` package and was added in Java 21. This interface extends `Map<K, V>` while providing a contract for the encounter order of mappings.

Key methods:

| Method | Meaning |
|---|---|
| `putFirst(key, value)` | Inserts or updates a mapping at the beginning of the encounter order |
| `putLast(key, value)` | Inserts or updates a mapping at the end of the encounter order |
| `firstEntry()` | Reads the first mapping without removing it |
| `lastEntry()` | Reads the last mapping without removing it |
| `pollFirstEntry()` | Retrieves and removes the first mapping |
| `pollLastEntry()` | Retrieves and removes the last mapping |
| `reversed()` | Creates a map view with reversed encounter order |

Additionally, `sequencedKeySet()`, `sequencedValues()`, and `sequencedEntrySet()` provide views in the exact order of the map. They are useful when you want to iterate over keys, values, or entries while preserving encounter order.

Declaration example:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

class Main {
    public static void main(String[] args) {
        SequencedMap<String, Integer> scores = new LinkedHashMap<>();

        scores.putLast("An", 85);
        scores.putLast("Bình", 92);
        scores.putFirst("Chi", 88);

        System.out.println(scores); // {Chi=88, An=85, Bình=92}
        System.out.println(scores.firstEntry()); // Chi=88
        System.out.println(scores.lastEntry());  // Bình=92
    }
}
```

`LinkedHashMap` is a common implementation when controllable encounter order is needed. Declaring the variable as `SequencedMap` makes the source code depend on the interface's contract rather than depending directly on the full implementation-specific API.

## 2. Using SequencedMap to Store Access History

An access history typically needs to preserve the order in which events occurred. A mapping can use an event ID as the key and event details or information as the value. When a new event arrives, append it to the end using `putLast`.

```java
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.SequencedMap;

record AccessEvent(String resource, Instant accessedAt) {}

class AccessHistory {
    private final SequencedMap<Long, AccessEvent> events =
            new LinkedHashMap<>();

    void record(long eventId, AccessEvent event) {
        events.putLast(eventId, event);
    }

    void printOldestFirst() {
        for (var entry : events.sequencedEntrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }

    void printNewestFirst() {
        for (var entry : events.reversed().sequencedEntrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
```

In this example:

- `putLast` appends the new event at the end of the history.
- `sequencedEntrySet()` iterates from oldest event to newest.
- `reversed().sequencedEntrySet()` iterates from newest to oldest.
- The key is the event ID, so each event needs a unique ID if you want to keep all records.

If you call `putLast` with an existing key, the map still holds only one mapping for that key; the existing mapping is repositioned to the end according to the two-ended operation contract. Therefore, do not reuse keys if the goal is to store multiple independent events.

### 2.1. Limiting the Number of History Records

Some screens only need to keep the N most recent events. You can bound the size by appending the new mapping and removing the first mapping when exceeding the limit:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

class RecentHistory<K, V> {
    private final int limit;
    private final SequencedMap<K, V> entries = new LinkedHashMap<>();

    RecentHistory(int limit) {
        if (limit < 1) {
            throw new IllegalArgumentException("limit must be greater than 0");
        }
        this.limit = limit;
    }

    void record(K id, V event) {
        entries.putLast(id, event);

        while (entries.size() > limit) {
            entries.pollFirstEntry();
        }
    }

    SequencedMap<K, V> newestFirst() {
        return entries.reversed();
    }
}
```

This approach keeps at most `limit` mappings in recording order. If a key already exists, `putLast` updates and moves that mapping to the end, so this policy suits histories with unique identifiers where you want to re-record a key as a new activity.

If you need to store multiple accesses to the same resource, use a distinct event ID as the key or use a queue/list structure. Do not use the resource name as the key if repeated accesses must all be stored as separate records.

## 3. Using SequencedMap as a Keyed Queue

A job queue typically processes in FIFO order: jobs are enqueued at the back and dequeued from the front. You can represent a queue using `SequencedMap` when each job has a unique key, such as a job ID.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

record Job(String id, String description) {}

class JobQueue {
    private final SequencedMap<String, Job> jobs = new LinkedHashMap<>();

    void enqueue(Job job) {
        jobs.putLast(job.id(), job);
    }

    Job peekNext() {
        Map.Entry<String, Job> first = jobs.firstEntry();
        return first == null ? null : first.getValue();
    }

    Job dequeue() {
        Map.Entry<String, Job> first = jobs.pollFirstEntry();
        return first == null ? null : first.getValue();
    }
}
```

In the example:

- `enqueue` adds a job to the back of the queue.
- `peekNext` reads the first job without removing it.
- `dequeue` retrieves and removes the first job.
- `firstEntry()` and `pollFirstEntry()` return `null` when the map is empty.

The methods that read/remove entries at both ends return a `Map.Entry` representing the mapping at the time of the call; treat this entry as read-only data and do not use `setValue` to update the map. If you need to update the value, call `put` with the corresponding key.

### 3.1. Moving Priority Jobs to the Front

You can use `putFirst` to place a job at the front of the queue:

```java
jobs.putLast("job-101", new Job("job-101", "Generate report"));
jobs.putLast("job-102", new Job("job-102", "Send notification"));
jobs.putFirst("job-urgent", new Job("job-urgent", "Restore service"));
```

When dequeuing with `pollFirstEntry()`, `job-urgent` will be taken first. This approach fits a simple single-level priority such as pushing an urgent task to the front.

This is not a general priority queue. `putFirst` only specifies placement at the front; it does not automatically compare job priorities, deadlines, or weights. If you need sorting across multiple priority levels or continuous priority updates, design explicit placement rules or choose a specialized data structure.

### 3.2. Duplicate Keys and Queue Model Limitations

A map holds at most one mapping per key. If you call `putLast` with an existing key, the old mapping is updated and repositioned at the end; it does not create an additional queue element.

This matters when multiple jobs of the same kind can be enqueued:

- If each job has a unique ID, `SequencedMap` can represent an ID-based queue.
- If the key represents the job type and the same type can appear multiple times, enqueue calls will overwrite the mapping with the same key.
- If you need to store duplicate elements or only need FIFO, `Queue`/`Deque` is usually a better model.

`SequencedMap` is suitable when you need both to maintain order and to perform fast lookups by key, such as canceling or updating a job by ID.

## 4. Using LinkedHashMap as an LRU Cache

LRU (Least Recently Used) is a policy that evicts the least-recently accessed item when the cache exceeds capacity. In an LRU cache, the map order is typically maintained from least-recently used at the beginning to most-recently used at the end.

`LinkedHashMap` supports access order via the constructor with `accessOrder = true`:

```java
new LinkedHashMap<K, V>(initialCapacity, loadFactor, true)
```

In this mode, operations that access a mapping such as `get` move the accessed mapping to the end of the encounter order. Consequently:

- `firstEntry()` is the least-recently accessed mapping.
- `lastEntry()` is the most-recently accessed mapping.
- `pollFirstEntry()` retrieves and removes the LRU mapping.

Capacity-bounded cache example:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

class LruCache<K, V> {
    private final int capacity;
    private final SequencedMap<K, V> entries;

    LruCache(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be greater than 0");
        }

        this.capacity = capacity;
        this.entries = new LinkedHashMap<>(16, 0.75f, true);
    }

    V get(K key) {
        return entries.get(key);
    }

    void put(K key, V value) {
        entries.put(key, value);

        if (entries.size() > capacity) {
            entries.pollFirstEntry();
        }
    }

    int size() {
        return entries.size();
    }
}
```

When a new mapping is inserted, it appears at the end of the access order. If the size exceeds `capacity`, `pollFirstEntry()` evicts the mapping at the front, i.e., the least-recently accessed mapping.

This is a simple LRU example to illustrate using `SequencedMap` with an access-order `LinkedHashMap`. Production applications also need to consider multithreaded synchronization, loading data on cache miss, expiration (TTL), memory limits based on value size, and hit/miss statistics.

### 4.1. Illustrating LRU Ordering

Suppose a cache has capacity 3 and sequentially receives the following operations:

| Operation | Order from LRU to MRU |
|---|---|
| Add A, B, C | A, B, C |
| Access A | B, C, A |
| Add D | C, A, D |
| Access C | A, D, C |
| Add E | D, C, E |

LRU is the element at the front. After adding D, B is evicted because it is the least-recently accessed element. After accessing C and adding E, A is evicted.

You can observe the state using `firstEntry()` and `lastEntry()`:

```java
var leastRecent = entries.firstEntry();
var mostRecent = entries.lastEntry();
```

Note: the table example illustrates the LRU policy. In a real cache, mapping read or write operations must be designed consistently so every relevant access updates the order according to the desired policy.

## 5. Distinguishing Insertion-Order and Access-Order

`LinkedHashMap` has two common encounter-order modes:

| Mode | Order | Use case |
|---|---|---|
| Insertion-order | By the order mappings were first inserted | Histories, configurations, result lists |
| Access-order | By access order, from least recent to most recent | LRU caches |

With insertion-order, updating the value of an existing key with `put` does not automatically move the mapping out of its current position. If you want to explicitly move a mapping to one end, use `putFirst` or `putLast`.

With access-order, mapping access operations can alter the encounter order. Therefore, iterating over the map while performing `get` on the same map can alter the ordering structure and cause `ConcurrentModificationException` with fail-fast iterators. If you need to iterate for processing, avoid accessing the map in ways that alter order inside that loop, or iterate over an appropriate copy.

Do not choose access-order for every kind of history. If the requirement is to preserve occurrence order regardless of whether a user reopens an item, insertion-order is usually clearer and semantically accurate.

## 6. reversed() and Ordered Views

`SequencedMap.reversed()` returns a map view whose encounter order is the reverse of the original map. This view is linked to the backing map; changes through the view are reflected in the original map and vice versa according to the SequencedMap contract.

Example reading newest history first:

```java
SequencedMap<Long, String> history = new LinkedHashMap<>();
history.putLast(1L, "Login");
history.putLast(2L, "Open report");
history.putLast(3L, "Download file");

for (var entry : history.reversed().sequencedEntrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Output starts with the mapping with key `3`, then `2` and `1`. There is no need to create a new map just to reverse the iteration order.

Ordered views can be used directly:

- `sequencedKeySet()`: ordered set of keys.
- `sequencedValues()`: ordered collection of values.
- `sequencedEntrySet()`: ordered set of entries.

These views are tied to the backing map. If you need a snapshot for stable iteration while the map continues to change, make an appropriate copy before processing.

## 7. SequencedMap with SortedMap and TreeMap

`TreeMap` also implements `SequencedMap`, but its encounter order is determined by natural ordering or a `Comparator`. `reversed()` creates a view in the reverse comparison order.

With sorted maps, `putFirst` and `putLast` cannot force a key into an arbitrary position because doing so would violate sorted order; these operations throw `UnsupportedOperationException`. Insertion is still done with `put`, and the position is determined by the comparator.

Therefore:

- Use `LinkedHashMap` when the application needs to control insertion order or access order.
- Use `TreeMap` when you need order by key or comparator.
- Use `SequencedMap` as the reference type when you only need ordered operations and do not want to depend on a specific implementation.

Do not use `TreeMap` as a chronological occurrence history if keys are not designed to sort in the exact business sequence.

## 8. Handling Empty Maps, Entries, and Modifiability

Unlike `SequencedCollection.getFirst()`, `SequencedMap.firstEntry()`, `lastEntry()`, `pollFirstEntry()`, and `pollLastEntry()` return `null` when the map is empty.

```java
Map.Entry<String, Integer> first = scores.firstEntry();

if (first == null) {
    System.out.println("Map has no data");
} else {
    System.out.println(first.getKey() + " = " + first.getValue());
}
```

`pollFirstEntry()` and `pollLastEntry()` remove the returned mapping. `firstEntry()` and `lastEntry()` only read the mapping.

Modifiability also depends on the implementation. An unmodifiable map may throw `UnsupportedOperationException` when calling `putFirst`, `putLast`, or removal methods. A reversed view does not automatically make a map modifiable either.

Entries returned from first/last methods are snapshots that do not support updating the mapping via `setValue`. To change a value, use `put(key, newValue)` or the corresponding update API on the map.

## 9. Thread Safety and Consistency

`SequencedMap` only specifies ordering and two-ended operations; the interface does not guarantee thread safety. `LinkedHashMap` and its views are not automatically synchronized when accessed by multiple threads.

In a job queue or cache shared across multiple threads, a compound operation such as:

1. Read the first mapping.
2. Remove the first mapping.
3. Update processing state.

must be protected as a consistent unit if the application requires not losing or duplicating jobs. Merely checking `isEmpty()` and then calling `pollFirstEntry()` does not form an atomic operation.

You can use a shared synchronization lock around map operations if load and application architecture permit. For concurrent queues or caches at large scale, consider specialized data structures or libraries with appropriate concurrency contracts. Do not treat fail-fast iterators as a synchronization mechanism.

## 10. Common Errors

| Issue | Cause | How to handle |
|---|---|---|
| Using a map without encounter order for history | `Map` in general does not guarantee iteration order | Use an ordered implementation such as `LinkedHashMap` |
| Using duplicate keys to store multiple events or jobs | A map has only one mapping per key | Generate a separate ID per record or use Queue/Deque |
| Calling `pollFirstEntry` without handling an empty map | An empty map returns `null` | Check the result before accessing key/value |
| Using an insertion-order map as LRU | Reading a key does not move the mapping to the end | Use access-order `LinkedHashMap` |
| Using `putFirst`/`putLast` with `TreeMap` | Comparator determines key positions | Use `put` and let the map sort |
| Assuming a reversed view is a copy | Confusing a view with an independent structure | Create a new map from the view if a snapshot is needed |
| Assuming SequencedMap is multithread-safe | The interface does not provide synchronization | Use a lock or appropriate concurrency structure |

## 11. Choosing a Model for Each Problem

| Problem | How order is organized | Typical methods | Suggested implementation |
|---|---|---|---|
| Access/event history | Old at front, new at back | `putLast`, `reversed()`, `pollFirstEntry()` to cap history | Insertion-order `LinkedHashMap` |
| Job queue with unique IDs | New jobs at back, take from front | `putLast`, `firstEntry`, `pollFirstEntry` | `LinkedHashMap` |
| Task needing priority processing | Push task to front | `putFirst`, `pollFirstEntry` | `LinkedHashMap` |
| LRU cache | Least recently accessed at front, most recently accessed at back | `get`, `firstEntry`, `pollFirstEntry` | Access-order `LinkedHashMap` |
| Key-sorted map | By natural order or comparator | `firstEntry`, `lastEntry`, `reversed()` | `TreeMap` |

An ordered map can serve many problems, but each problem's policy must be clearly defined. Histories need to preserve occurrence order; queues need enqueue/dequeue rules; LRU needs to update order whenever a mapping is accessed. Choosing the right implementation and two-ended operations lets the code express that policy directly.

## References

- [Oracle Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Oracle Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Oracle Java SE 21 API — TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
