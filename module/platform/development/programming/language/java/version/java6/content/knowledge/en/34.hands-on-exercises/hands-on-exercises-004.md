# Ordered Indexing and Concurrent Updates with ConcurrentSkipListMap

## 1. Practice Goals

Java applications often manage records ordered by **timestamp**, increasing ID, or ranking criteria while multiple threads concurrently insert, read, update, and remove entries. Sharing a `TreeMap` directly across threads is unsafe; using `ConcurrentHashMap` makes per-key operations thread-safe but **lacks key ordering and range queries** like `NavigableMap`.

**`java.util.concurrent.ConcurrentSkipListMap<K,V>`** combines both requirements: a map ordered by **comparator or natural ordering** that supports concurrent updates and key-based queries across threads. It is the standard implementation of `ConcurrentNavigableMap<K,V>`, still supported and maintained in Java SE 26.

The hands-on exercise **"Ordered Indexing and Concurrent Updates with ConcurrentSkipListMap"** (parent topic **Hands-on Practice**, module **Java 6**) guides you through designing an **in-memory ordered event index** with multiple producers and consumers. It adheres strictly to modern Java practices, avoiding legacy patterns and false consistency assumptions.

After this lesson, you can:
1. Design a **totally ordered** key: `(epochMillis, sequence)`, avoiding lost records when two events share the same timestamp.
2. Use `firstKey`/`lastKey` and `lowerKey`/`floorKey`/`ceilingKey`/`higherKey` to locate adjacent entries.
3. Run **half-open** `[fromInclusive,toExclusive)` queries via `subMap` and understand *backed views*.
4. Use `headMap`, `tailMap`, `descendingMap`, `navigableKeySet`, `pollFirstEntry`, and `pollLastEntry`.
5. Distinguish single-key update safety from **multi-key/multi-map transactions**, which `ConcurrentSkipListMap` does not guarantee automatically.
6. Apply `putIfAbsent`, `replace(key,expected,newValue)`, `remove(key,expected)`, `compute`, `computeIfAbsent`, and `merge` with proper semantics.
7. Understand why **remapping functions may be invoked multiple times** even though the final map update remains correct.
8. Understand **weakly consistent iterators**: non-fail-fast under concurrent writes, yet not atomic snapshots.
9. Build a **complete Java 17+ program** with **8 producer threads × 800 = 6,400 events**, counters, and a four-consumer drain.
10. Run **93/93 PASS checks** on OpenJDK 24, passing across 6 independent process runs, verifying invariants independent of interleaving timing.
11. Articulate when not to use this structure instead of a database index, durable queue, or transactional snapshot store.

**Primary sources:** Oracle Java SE 26 Javadocs for `ConcurrentSkipListMap`, `ConcurrentNavigableMap`, `NavigableMap`, and `ConcurrentMap`. Code uses only the Java SE standard library, compiles with `javac --release 17`, and requires no external dependencies or repository changes.

## 2. Nature: ConcurrentSkipListMap Is a Concurrent Ordered Map

`ConcurrentSkipListMap<K,V>`:
- Maintains mappings in **key order**: natural ordering or a `Comparator<? super K>` supplied at construction.
- Executes `get`, `put`, `remove`, and variants in **expected average `O(log n)` time**.
- Allows multiple threads to read/write concurrently without an external `synchronized(map)` around individual operations.
- Implements `ConcurrentNavigableMap` with **range views** (`subMap`/`headMap`/`tailMap`) that also support concurrent updates.
- Provides **weakly consistent** iterators and spliterators rather than `TreeMap`-style fail-fast behavior.
- **Disallows `null` keys and `null` values**, like most concurrent collections.

A skip list organizes data into multiple linked layers so sequential searches can skip ahead. However, you should never rely on layer counts, node shapes, or internal layout of a JVM implementation in business code. Follow the JDK contract.

### 2.1. Comparing Alternatives

| Structure | Thread-safe for concurrent writes? | Sorted keys? | Range queries? | Best Fit |
| --- | --- | --- | --- | --- |
| `HashMap` | No | No | No | Single-threaded or externally synchronized data |
| `TreeMap` | Not automatically | Yes | Yes | Single-threaded index or under external lock |
| `Collections.synchronizedSortedMap(TreeMap)` | Wrapper lock on single ops | Yes | Yes, but traversal requires guarding | Small workloads needing shared lock |
| `ConcurrentHashMap` | Yes | No | Not ordered | High-throughput key lookup/update |
| **`ConcurrentSkipListMap`** | **Yes** | **Yes** | **Yes** | Concurrent ordered index and range queries |

**Do not assume `ConcurrentSkipListMap` is faster than `ConcurrentHashMap`.** If ordering and ranges are unnecessary, concurrent hash maps are simpler. A skip list maintains sorted structure with pointer/node and comparator overhead; real throughput depends on workload and JVM.

### 2.2. Not Every "Concurrent" Action Forms a Transaction

A single `put` or `remove` handles one mapping according to the map's concurrency semantics. However:

```java
index.put(eventKey, event);
counts.merge("events", 1L, Long::sum);
```

These two lines are **two separate steps**, not a joint transaction. Between them, a reader may observe the inserted event before the counter increments. If the thread terminates after the first line, the counter can remain permanently skewed without recovery. The example uses counters to teach per-key atomic updates and asserts consistency **only after all producers finish**. In production, when strong cross-index consistency is needed, use database transactions or explicit commit/lock/coordination.

## 3. Designing the Index Key: Timestamp Alone Is Not Enough

A common mistake is writing:

```java
ConcurrentSkipListMap<Long, Event> byTimestamp =
        new ConcurrentSkipListMap<>();
```

and using `event.timestampMillis()` as the key. If two events share the **same timestamp**, the later write overwrites the earlier record. Millisecond clocks easily collide when multiple threads emit events concurrently.

### 3.1. Totally Ordered Composite Key

In the demo file:

```java
public record EventKey(long epochMillis, long sequence)
        implements Comparable<EventKey> {
    @Override
    public int compareTo(EventKey other) {
        int byTime = Long.compare(epochMillis, other.epochMillis);
        return byTime != 0
                ? byTime
                : Long.compare(sequence, other.sequence);
    }
}
```

This **snippet** illustrates the logic; the runnable file in Section 12 uses the same design. Benefits:
- Orders by timestamp first, then by sequence.
- Multiple events with identical timestamps remain **distinct keys** if `sequence` is unique.
- Using `Long.compare` instead of `a - b` avoids arithmetic overflow during comparison.
- `record` is immutable, reducing the risk of mutating keys after insertion.
- `compareTo(a,b)==0` when both components match, consistent with the record's `equals`.

**Architectural requirement:** `sequence` must be unique **within the stored keyspace**. In the demo, producer ID and event index guarantee uniqueness. In multi-process production systems, a local `AtomicLong` does not guarantee cluster-wide uniqueness; use an appropriate ID generator (composite source ID, deterministic ordered UUID, database sequence, or collision-checked Snowflake-style keys).

### 3.2. Why Must the Comparator Be Consistent with `equals`?

`ConcurrentSkipListMap` determines key placement and equality using natural ordering or its comparator. If `compare(a,b)==0` while `!a.equals(b)`, the map treats the two keys as the same mapping, causing surprising behavior relative to `Map`'s `equals` contract.

Never write a comparator that checks only `epochMillis` when storing hundreds of events per millisecond.

### 3.3. Never Mutate a Key After Insertion

Using a mutable POJO key with a timestamp setter and modifying fields after insertion corrupts the sorted structure relative to the logical key. Use an immutable `record EventKey` or `final class` and create a **new mapping** when changing timestamps.

## 4. Initialization and Key Ordering

Common ways to construct:

```java
ConcurrentSkipListMap<EventKey, Event> index =
        new ConcurrentSkipListMap<>();
```

Natural ordering requires `EventKey implements Comparable<EventKey>` and mutually comparable keys.

Or:

```java
ConcurrentSkipListMap<Integer, String> descendingKeys =
        new ConcurrentSkipListMap<>(Comparator.reverseOrder());
```

Requires importing `Comparator` and `ConcurrentSkipListMap`. With a reversed comparator, `firstKey()` is the **first key according to the comparator** (e.g., largest number), not the numerically smallest value. All `lower/floor/ceiling/higher` calls are interpreted under the map's ordering.

### 4.1. Navigation API Table

Assume the stabilized key set is `10, 20, 30, 40`:

| Method | Result for 25 | Meaning |
| --- | ---: | --- |
| `lowerKey(25)` | 20 | Greatest key **strictly less than** 25 |
| `floorKey(25)` | 20 | Greatest key **less than or equal to** 25 |
| `ceilingKey(25)` | 30 | Least key **greater than or equal to** 25 |
| `higherKey(25)` | 30 | Least key **strictly greater than** 25 |
| `firstKey()` | 10 | First according to comparator |
| `lastKey()` | 40 | Last according to comparator |

Querying key **20**:
- `lowerKey(20)==10`.
- `floorKey(20)==20`.
- `ceilingKey(20)==20`.
- `higherKey(20)==30`.

If no matching key exists, `lowerKey`/`floorKey`/`ceilingKey`/`higherKey` return **`null`**. Meanwhile, `firstKey`/`lastKey` throw `NoSuchElementException` on an empty map, whereas `firstEntry`/`lastEntry` return `null` when empty. Do not call `firstKey()` unguarded on a map that another consumer might drain concurrently.

## 5. Time-Range Indexing: Half-Open `subMap`

Use `subMap(fromKey,fromInclusive,toKey,toInclusive)` to obtain a range view. A very useful convention is the half-open interval `[startInclusive,endExclusive)`, preventing double-counting of events falling on the boundary between adjacent windows.

Example:

```java
EventKey from = new EventKey(startMillis, Long.MIN_VALUE);
EventKey to = new EventKey(endMillis, Long.MIN_VALUE);

ConcurrentNavigableMap<EventKey, Event> window =
        index.subMap(from, true, to, false);
```

This is a snippet assuming `startMillis`/`endMillis` and `index` are declared. It creates a **view**, not a copy.

**Precondition for this sentinel:** In this exercise, sequence IDs are **non-negative**, so `Long.MIN_VALUE` always precedes any valid sequence at that timestamp. If `Long.MIN_VALUE` itself can be a valid sequence, revisit boundary inclusivity for your use case. For millisecond timestamps, clarify units and timezone; `Instant.toEpochMilli()` is usually easier to reason about than timezone-less local date/time strings.

### 5.1. Inclusive/Exclusive Ranges

| Expression | Interval under comparator |
| --- | --- |
| `subMap(from,true,to,false)` | `[from,to)` |
| `subMap(from,true,to,true)` | `[from,to]` |
| `subMap(from,false,to,true)` | `(from,to]` |
| `headMap(to,false)` | keys `< to` |
| `tailMap(from,true)` | keys `>= from` |

Ensure `fromKey <= toKey` **according to the map's comparator**. With a reverse comparator, numerically larger keys appear **earlier**, so `subMap` bounds must follow that comparator rather than direct numeric comparison.

### 5.2. Range View Is a Backed View, Not a Snapshot

When you create `window=index.subMap(...)`:
- `window.put(k,value)` for `k` inside the range mutates the **original index**.
- `index.remove(k)` is reflected in `window`.
- Putting a key outside the range through `window` typically throws **`IllegalArgumentException`**.
- `window`'s iterator is also **weakly consistent** under concurrent writers.
- If code needs a fixed snapshot, copy it **during a controlled quiescent write phase** or use external transactions/coordination.

Never present a live view as if it were a "point-in-time database transaction result" while writers are actively mutating it.

### 5.3. Equal Endpoints

Per `NavigableMap`:
- `subMap(key,true,key,true)` can contain at most that key.
- `subMap(key,true,key,false)` is empty.
- `fromKey > toKey` under the comparator → `IllegalArgumentException`.

The test file verifies all three cases.

## 6. Backed Views, Descending Order, and Snapshots

### 6.1. Returned Views Are Still Concurrent Maps

`descendingMap()` returns a **reversed view**; `navigableKeySet()` returns a `NavigableSet` backed by the map; `headMap/tailMap/subMap` return bounded views.

```java
var descending = index.descendingMap();
var keys = index.navigableKeySet();
```

Both are linked to the original map. `descending.put(k,v)` updates the original. `keys.remove(k)` removes the corresponding mapping. Do not call `keys.add(k)` because a key set does not support inserting keys without values.

For performance, the `ConcurrentSkipListMap` Javadoc explicitly notes that **ascending views/iterators are typically faster than descending ones**. If you only need a few recent keys, consider `lastEntry`/`lowerEntry` or a bounded range; avoid full descending scans on every request.

### 6.2. Entries Are Snapshots and Do Not Support `setValue`

`Map.Entry<K,V>` instances returned by `firstEntry()`/`lastEntry()`/`entrySet()` and views represent a **snapshot of the mapping at the moment of creation**. Entries **do not support `setValue`**.

```java
Map.Entry<EventKey, Event> before = index.firstEntry();
index.put(before.getKey(), newerEvent);

// before.getValue() does not automatically become newerEvent.
// before.setValue(newerEvent) -> UnsupportedOperationException.
```

This is a snippet requiring `newerEvent`. To update the map, call `index.put`, `replace`, `compute`, or `merge`.

**Note:** If the value itself is a **mutable object**, the snapshot entry only retains a reference to that object at that time; it does not deep-copy the object's contents. The demo uses an immutable `record Event` to avoid this pitfall.

### 6.3. `List.copyOf` Only Captures a Point-in-Time Collection Once Quiescent

`List.copyOf(index.values())` constructs an immutable list **by traversing**. If the map is concurrently mutated, that list is not guaranteed to be an atomic point-in-time snapshot. In the demo, copying happens only after all producers complete via `Future.get`, so counts and value order are **stable**.

To obtain consistent snapshots while writers stay active, use an external commit version, business-level lock, or transactional storage.

## 7. Single-Mapping and Conditional Update Operations

`ConcurrentSkipListMap` implements useful `ConcurrentMap` methods:

| API | Meaning | Important Return Value |
| --- | --- | --- |
| `putIfAbsent(k,v)` | Insert only if key absent | Previous value or `null` |
| `replace(k,old,new)` | Compare `old` then swap to `new` | Boolean success/failure |
| `replace(k,new)` | Replace only if already present | Previous value or `null` |
| `remove(k,expected)` | Delete only if current value matches | Boolean |
| `compute(k,f)` | Compute new mapping from key and old value | New value or `null` if deleted |
| `computeIfAbsent(k,f)` | Compute value if absent | Existing/new value or `null` |
| `computeIfPresent(k,f)` | Compute value if present | New value or `null` if deleted |
| `merge(k,value,f)` | Combine increment/delta or insert new | New value or `null` if deleted |

### 7.1. Avoid Manual Read-Modify-Write

**Incorrect under concurrent writers:**

```java
Long old = counters.get("orders");
counters.put("orders", old == null ? 1L : old + 1L);
```

Two threads can both read `old=10` and both write `11`, losing an increment.

**Correct approach:**

```java
counters.merge("orders", 1L, Long::sum);
```

or:

```java
counters.compute("orders", (key, old) ->
        old == null ? 1L : old + 1L);
```

These snippets require a `ConcurrentSkipListMap<String,Long>` named `counters`. For competing updates on the same key, the map coordinates the mapping outcome per its concurrency contract; the test program proves zero lost increments across 6,400 updates after workers finish.

### 7.2. Two Compare-and-Set Variants for Values

```java
boolean updated =
        counters.replace("orders", expectedOldValue, newValue);
```

If the current value differs from `expectedOldValue`, the method returns `false`. This provides value-based **optimistic updates**. When retrying, re-read the value and recompute the proposal in a bounded loop. Never retry infinitely under heavy contention or with non-idempotent value updates.

`remove(key,expectedValue)` is likewise a conditional deletion, useful when deleting a record **only if it still holds the version the caller observed**. It is not a transaction spanning two separate maps.

## 8. Crucial Warning: `compute`/`merge` Callbacks Can Run Multiple Times

**This is the most frequently misunderstood detail.** In the Java SE 26 Javadoc of `ConcurrentSkipListMap` itself:
- `computeIfAbsent` does not guarantee the mapping function is applied **exactly once**.
- `computeIfPresent` does not guarantee the remapping function is applied **once atomically**.
- `compute` does not guarantee the remapping function is applied **once atomically**.
- `merge` does not guarantee the remapping function is applied **once atomically**.

When multiple threads modify the same key concurrently, the implementation may re-invoke the remapping function against the updated value after contention. Never confuse **the final mapping update outcome** with **how many times the Java callback executes**.

### 8.1. Wrong: Side Effects Inside a Remapping Function

```java
counters.merge("orders", 1L, (oldValue, delta) -> {
    chargeCustomer(); // WRONG: may be called repeatedly.
    return oldValue + delta;
});
```

This is an **anti-pattern** (`chargeCustomer()` is undefined in the snippet). Never put here:
- Payment charges.
- Sending email/SMS/webhooks.
- Making HTTP requests.
- Inserting a database record.
- Allocating irreversible business IDs with external side effects.
- Enqueuing another event solely because the remapping function ran.

In these cases the callback can re-run on contention, causing duplicate side effects even when the final map value is correct.

### 8.2. Right: Pure, Retry-Safe Functions

```java
counters.merge("orders", 1L, Long::sum);

counters.compute("orders", (key, oldValue) ->
        oldValue == null ? 1L : oldValue + 1L);
```

Functions are pure over their inputs, so results do not depend on invocation count. Business side effects should run **after the update is confirmed** via a workflow with explicit idempotency keys or transactions.

### 8.3. Counting Callback Attempts for Debugging Is Also a Side Effect

The test file counts entries into remapping functions with `AtomicInteger` **solely to observe retry attempts in the JVM test**. It **never** uses that attempt count as a business counter and **never** asserts it equals the operation count. If you do not need to measure retries, keep lambdas free of side effects.

### 8.4. Null Return Values Mean Different Things by Operation

| Method | Remapping function returns `null` | Meaning |
| --- | --- | --- |
| `compute(k,f)` | `null` | Remove existing mapping, or keep absent |
| `computeIfPresent(k,f)` | `null` | Remove existing mapping |
| `computeIfAbsent(k,f)` | `null` | Do not insert mapping |
| `merge(k,v,f)` | `null` | Remove existing mapping if present |

You cannot store `null` as a value in `ConcurrentSkipListMap` because the map **forbids `null` keys/values**; however, returning `null` from a callback signals deletion or no mapping per contract.

## 9. Weakly Consistent Iterators: True vs False

Current Javadoc describes `ConcurrentSkipListMap` iterators and spliterators as **weakly consistent**. Unlike fail-fast iterators in non-concurrent collections, they can traverse while the map is concurrently modified without throwing `ConcurrentModificationException`.

However:
- Not guaranteed to observe **every** concurrent insertion.
- Not guaranteed to observe **every** removal as a single snapshot.
- Stream/collection view counts are not guaranteed to match a single consistent instant alongside other reads.
- Traversed elements remain ordered by the corresponding view's key order (ascending or descending).
- Lack of exceptions does not imply transaction or snapshot isolation.

### 9.1. Avoid Asserting Exact Entry Counts During Concurrent Writes

Suitable test pattern:
1. Preseed 800 keys.
2. Create an iterator.
3. Have a writer insert keys `800..1599` and remove 200 even keys from `0..398`.
4. Traverse the iterator concurrently, confirming it does not throw and observed keys stay ordered.
5. **After the writer `Future` completes**, assert the stabilized entry count equals `800+800-200 = 1,400`.

Never assert the iterator always observes exactly 800, 1,400, or 1,600 entries: weak consistency permits differences depending on interleaving.

### 9.2. Distinguishing Logic Bugs from Weak Consistency

Consider pagination:
- Page 1 reads `first N keys`.
- A writer inserts a new record before the cursor.
- Page 2 reads `higherKey(lastRead)`.

You can **miss** the record inserted behind the cursor between pages; that is the semantics of a **live ordered index**. If you need stable pagination "like a database snapshot", use versioned snapshots, DB transactions, or application-level snapshot coordination.

## 10. Atomic `pollFirstEntry` to "Claim Earliest Work"

`pollFirstEntry()` removes and returns the first mapping per the comparator, each invocation acting as a contention-safe single-key removal. `pollLastEntry()` acts symmetrically at the opposite end.

```java
Map.Entry<EventKey, Event> item = index.pollFirstEntry();
if (item != null) {
    Event event = item.getValue();
    // Handle this event.
}
```

This is a snippet assuming `index` is declared. If the map is empty, it returns `null`.

### 10.1. Multiple Consumers Can Poll Without Duplicates

In the program:
- All producers **have finished**, with no further inserts.
- Four consumers concurrently call `pollFirstEntry()` until `null`.
- Removed event IDs are collected into a `ConcurrentLinkedQueue`.
- After consumers finish, verify all 6,400 IDs are present and unique and the map is empty.

This proves concurrent removal **never hands the same mapping to two pollers** in this fixture. However, it does **not** prove end-to-end exactly-once processing:
- If a consumer crashes after polling and before persisting results, the event can be lost.
- There is no automatic ack/retry/visibility timeout.
- There is no persistence across JVM restarts.
- There is no blocking `take()` or automatic capacity backpressure.

For a reliable work queue, use a durable queue, task state/lease, idempotency, and recovery. `ConcurrentSkipListMap` fits an **in-memory ordered work index**, not a durable message broker.

### 10.2. Polling While Producers Are Still Running

If producers are still writing, observing `pollFirstEntry()==null` at one instant **does not prove no future events will arrive**. In the demo, producers complete via `Future.get` before draining starts, so `null` can safely terminate consumers. In production with continuous producers, use coordination signaling/conditions/queues/workflow completion rather than spinning or exiting on a single empty poll.

## 11. Memory, Performance, and Operational Limits

### 11.1. Expected `O(log n)` Does Not Mean Constant-Time

`get`/`put`/`remove` have expected `O(log n)` cost. Actual performance depends on key distributions, comparator cost, contention, allocation, and GC.

`size()` on `ConcurrentSkipListMap` can be **O(n)** and inaccurate under concurrent updates. `containsValue()` is also linear and may be imprecise during concurrent writes; the Javadoc warns of this. Do not scrape `size()` at high frequency on indexes with millions of keys without measuring overhead.

### 11.2. Ascending Is Usually Cheaper Than Descending

Ascending key-ordered views and iterators are generally better optimized than descending ones, per the class Javadoc. Use `descendingMap()` when reversed results are needed, but profile if it lies on a hot path. Do not assume `descendingMap` makes a copy; it remains backed/live.

### 11.3. Bulk Operations Are Not Atomic

`putAll`, `equals`, `toArray`, `containsValue`, and `clear` are examples of bulk operations that are **not guaranteed atomic** relative to concurrent writers/readers. An iterator may observe a partial `putAll` batch. If deleting an entire range must be transactional, `headMap(cutoff).clear()` is just a series of individual removals, not a single atomic step.

### 11.4. Resource Limits

An in-memory index can grow unboundedly unless you:
- Set retention/TTL.
- Evict old data under control.
- Bound producers/concurrency.
- Bound payload sizes.
- Apply backpressure and quotas.
- Monitor heap/GC/retained key counts.
- Support recovery from durable storage on restart.

The map does not manage TTL, persist to disk, or replicate across JVMs. `pollFirstEntry` and range cleanups are purely memory operations, not database transactions.

## 12. Hands-On Practice: Multi-Producer / Multi-Consumer Event Index

The standalone Java program `ConcurrentSkipListIndexDemo.java` implements:
- `record EventKey(epochMillis,sequence)` as a comparable key.
- `record Event(id,category,payload)` as an immutable value.
- Ordered navigation on a small index for boundary tests.
- Bounded range view `[startInclusive,endExclusive)` and live writes.
- Reverse comparator, descending views, snapshot entries/`List.copyOf`.
- `null` key/value rejection.
- Key-set spliterator characteristics `CONCURRENT`/`SORTED`/`ORDERED`/`NONNULL`.
- `putIfAbsent`, CAS-style `replace/remove`, `compute`, and `merge`.
- 8 producer threads synchronized with `CountDownLatch`, each inserting 800 events (6,400 total).
- Category counters (`even`/`odd`) via `merge` and total counter (`all`) via `compute`.
- Range query returning exactly 1,600 events across 4 of 16 time buckets (after producers complete).
- 4 consumer threads calling `pollFirstEntry`, verifying 6,400 unique IDs.
- A weak iterator running concurrently with a writer: reader never assumes an exact observed count.
- `Future.get(timeout)` deadlines and `shutdown`/`awaitTermination` in `finally` so no thread pool leaks.

**Standalone execution:** Uses only the Java SE standard library; runs no database, opens no network connections, modifies no repository files, and needs no Maven/Gradle.

### 12.1. Complete File `ConcurrentSkipListIndexDemo.java`


```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NavigableSet;
import java.util.Set;
import java.util.Spliterator;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentSkipListIndexDemo {
    private static int passed;

    public record EventKey(long epochMillis, long sequence)
            implements Comparable<EventKey> {
        @Override
        public int compareTo(EventKey other) {
            int time = Long.compare(epochMillis, other.epochMillis);
            return time != 0 ? time : Long.compare(sequence, other.sequence);
        }
    }

    public record Event(long id, String category, String payload) {}

    static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    static boolean rejects(Class<? extends Throwable> expected, Runnable work) {
        try {
            work.run();
            return false;
        } catch (Throwable actual) {
            if (!expected.isInstance(actual)) {
                throw new AssertionError("Wrong exception " + actual, actual);
            }
            return true;
        }
    }

    static <T> List<T> snapshot(Iterable<T> source) {
        ArrayList<T> copy = new ArrayList<>();
        for (T value : source) copy.add(value);
        return List.copyOf(copy);
    }

    static void await(CountDownLatch latch) {
        try {
            if (!latch.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("Worker start timeout");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new AssertionError("Worker interrupted", interrupted);
        }
    }

    static void readAndNavigate() {
        ConcurrentSkipListMap<EventKey, Event> index =
                new ConcurrentSkipListMap<>();
        EventKey a = new EventKey(100, 1);
        EventKey b = new EventKey(100, 2);
        EventKey c = new EventKey(101, 1);
        EventKey d = new EventKey(102, 1);
        EventKey e = new EventKey(103, 1);
        index.put(d, new Event(4, "late", "D"));
        index.put(a, new Event(1, "early", "A"));
        index.put(e, new Event(5, "late", "E"));
        index.put(c, new Event(3, "middle", "C"));
        index.put(b, new Event(2, "early", "B"));

        check("key-record-has-total-order",
                a.compareTo(b) < 0 && b.compareTo(c) < 0
                        && c.compareTo(d) < 0);
        check("sorted-first-key", index.firstKey().equals(a));
        check("sorted-last-key", index.lastKey().equals(e));
        check("natural-comparator-is-null", index.comparator() == null);
        check("get-by-composite-key", index.get(c).payload().equals("C"));
        check("ascending-key-order",
                snapshot(index.navigableKeySet())
                        .equals(List.of(a, b, c, d, e)));
        check("descending-key-order",
                snapshot(index.descendingKeySet())
                        .equals(List.of(e, d, c, b, a)));
        check("lower-key-strict", index.lowerKey(c).equals(b));
        check("floor-key-inclusive", index.floorKey(c).equals(c));
        check("ceiling-key-inclusive", index.ceilingKey(c).equals(c));
        check("higher-key-strict", index.higherKey(c).equals(d));
        check("lower-key-null-at-beginning", index.lowerKey(a) == null);
        check("higher-key-null-at-end", index.higherKey(e) == null);

        EventKey low = new EventKey(100, Long.MIN_VALUE);
        EventKey high = new EventKey(102, Long.MIN_VALUE);
        ConcurrentNavigableMap<EventKey, Event> window =
                index.subMap(low, true, high, false);
        check("time-window-half-open-100-through-101",
                snapshot(window.navigableKeySet())
                        .equals(List.of(a, b, c)));
        check("time-window-values-sorted",
                snapshot(window.values()).stream()
                        .map(Event::payload).toList()
                        .equals(List.of("A", "B", "C")));
        EventKey inRange = new EventKey(101, 2);
        window.put(inRange, new Event(6, "middle", "F"));
        check("submap-is-backed-write-through",
                index.containsKey(inRange));
        index.remove(inRange);
        check("parent-removal-reflects-in-submap",
                !window.containsKey(inRange));
        check("out-of-range-write-rejected",
                rejects(IllegalArgumentException.class,
                        () -> window.put(e, new Event(6, "bad", "X"))));
        check("headmap-exclusive",
                snapshot(index.headMap(c, false).navigableKeySet())
                        .equals(List.of(a, b)));
        check("tailmap-inclusive",
                snapshot(index.tailMap(c, true).navigableKeySet())
                        .equals(List.of(c, d, e)));
        check("equal-endpoints-both-inclusive",
                index.subMap(c, true, c, true).size() == 1);
        check("equal-endpoints-half-open-empty",
                index.subMap(c, true, c, false).isEmpty());
        check("descending-map-is-backed",
                index.descendingMap().get(d).equals(index.get(d)));
        EventKey p = new EventKey(104, 1);
        index.descendingMap().put(p, new Event(7, "late", "P"));
        check("descending-view-write-through",
                index.lastKey().equals(p));
        index.remove(p);

        Map.Entry<EventKey, Event> firstSnapshot = index.firstEntry();
        index.put(a, new Event(100, "changed", "A2"));
        check("entry-snapshot-not-live-value",
                firstSnapshot.getValue().payload().equals("A"));
        check("entry-snapshot-reflects-old-key",
                firstSnapshot.getKey().equals(a));
        check("entry-setvalue-unsupported",
                rejects(UnsupportedOperationException.class,
                        () -> firstSnapshot.setValue(
                                new Event(200, "invalid", "Y"))));
        List<Event> copied = List.copyOf(index.values());
        index.remove(a);
        check("copied-snapshot-independent",
                copied.size() == 5
                        && copied.stream().anyMatch(
                        event -> event.payload().equals("A2")));
        check("entryset-backed-view",
                index.entrySet().size() == 4);

        check("null-key-rejected",
                rejects(NullPointerException.class,
                        () -> index.put(null, new Event(8, "bad", "N"))));
        check("null-value-rejected",
                rejects(NullPointerException.class,
                        () -> index.put(a, null)));
        check("null-lookup-rejected",
                rejects(NullPointerException.class, () -> index.get(null)));
        check("null-boundary-rejected",
                rejects(NullPointerException.class,
                        () -> index.tailMap(null, true)));

        int characteristics = index.navigableKeySet()
                .spliterator().characteristics();
        check("spliterator-concurrent",
                (characteristics & Spliterator.CONCURRENT) != 0);
        check("spliterator-sorted",
                (characteristics & Spliterator.SORTED) != 0);
        check("spliterator-ordered",
                (characteristics & Spliterator.ORDERED) != 0);
        check("spliterator-nonnull",
                (characteristics & Spliterator.NONNULL) != 0);

        ConcurrentSkipListMap<Integer, String> reverse =
                new ConcurrentSkipListMap<>(Comparator.reverseOrder());
        reverse.put(1, "one");
        reverse.put(3, "three");
        reverse.put(2, "two");
        check("custom-comparator-first-key", reverse.firstKey() == 3);
        check("custom-comparator-last-key", reverse.lastKey() == 1);
        check("custom-comparator-descending-reverses-back",
                snapshot(reverse.descendingKeySet()).equals(
                        List.of(1, 2, 3)));
        check("reverse-submap-follows-comparator",
                snapshot(reverse.subMap(3, true, 1, true)
                        .navigableKeySet()).equals(List.of(3, 2, 1)));
        check("natural-comparator-separate-from-reverse",
                reverse.comparator() != null);
    }

    static void atomicIndividualUpdates() {
        ConcurrentSkipListMap<String, Long> counters =
                new ConcurrentSkipListMap<>();
        check("putifabsent-creates-once",
                counters.putIfAbsent("orders", 1L) == null);
        check("putifabsent-does-not-overwrite",
                counters.putIfAbsent("orders", 7L) == 1L);
        check("replace-conditional-rejects-stale",
                !counters.replace("orders", 2L, 9L));
        check("replace-conditional-success",
                counters.replace("orders", 1L, 9L));
        check("replace-has-new-value",
                counters.get("orders") == 9L);
        check("remove-conditional-rejects-stale",
                !counters.remove("orders", 1L));
        check("remove-conditional-success",
                counters.remove("orders", 9L));
        check("remove-really-deleted",
                !counters.containsKey("orders"));

        check("merge-inserts-when-absent",
                counters.merge("counter", 1L, Long::sum) == 1L);
        check("merge-updates-when-present",
                counters.merge("counter", 2L, Long::sum) == 3L);
        check("compute-reads-and-updates",
                counters.compute("counter",
                        (k, old) -> old + 4L) == 7L);
        check("computeifpresent-updates",
                counters.computeIfPresent("counter",
                        (k, old) -> old * 2L) == 14L);
        check("computeifpresent-absent-returns-null",
                counters.computeIfPresent("missing",
                        (k, old) -> old + 1) == null);
        check("computeifabsent-creates",
                counters.computeIfAbsent("new",
                        k -> 11L) == 11L);
        check("computeifabsent-keeps-existing",
                counters.computeIfAbsent("new",
                        k -> 99L) == 11L);
        check("compute-null-removes-mapping",
                counters.compute("new", (k, v) -> null) == null
                        && !counters.containsKey("new"));
        check("merge-null-removes-mapping",
                counters.merge("counter", 1L,
                        (left, right) -> null) == null
                        && !counters.containsKey("counter"));
        check("computeifabsent-null-stays-absent",
                counters.computeIfAbsent("missing",
                        k -> null) == null
                        && !counters.containsKey("missing"));
    }

    static void concurrentIndexAndCounters() throws Exception {
        final int producers = 8;
        final int perProducer = 800;
        final int expected = producers * perProducer;
        final long epoch = 2_000L;
        ConcurrentSkipListMap<EventKey, Event> index =
                new ConcurrentSkipListMap<>();
        ConcurrentSkipListMap<String, Long> byCategory =
                new ConcurrentSkipListMap<>();
        ConcurrentSkipListMap<String, Long> total =
                new ConcurrentSkipListMap<>();
        AtomicInteger mergeFunctionAttempts = new AtomicInteger();
        AtomicInteger computeFunctionAttempts = new AtomicInteger();
        ExecutorService workers = Executors.newFixedThreadPool(producers);
        CountDownLatch gate = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();
        try {
            for (int worker = 0; worker < producers; worker++) {
                final int producer = worker;
                futures.add(workers.submit(() -> {
                    await(gate);
                    for (int i = 0; i < perProducer; i++) {
                        long id = (long) producer * perProducer + i;
                        long timestamp = epoch + (i % 16);
                        String category = i % 2 == 0 ? "even" : "odd";
                        EventKey key = new EventKey(timestamp, id);
                        Event old = index.putIfAbsent(
                                key, new Event(id, category, "p-" + id));
                        if (old != null)
                            throw new AssertionError("Duplicate key");
                        byCategory.merge(category, 1L, (left, right) -> {
                            mergeFunctionAttempts.incrementAndGet();
                            return left + right;
                        });
                        total.compute("all", (keyText, previous) -> {
                            computeFunctionAttempts.incrementAndGet();
                            return previous == null ? 1L : previous + 1L;
                        });
                    }
                }));
            }
            gate.countDown();
            for (Future<?> future : futures) {
                future.get(30, TimeUnit.SECONDS);
            }
        } finally {
            workers.shutdownNow();
            if (!workers.awaitTermination(10, TimeUnit.SECONDS))
                throw new AssertionError("Producer pool did not terminate");
        }

        check("concurrent-write-no-lost-index-events",
                index.size() == expected);
        check("concurrent-write-all-count-exact",
                total.get("all") == (long) expected);
        check("concurrent-merge-even-count-exact",
                byCategory.get("even") == expected / 2);
        check("concurrent-merge-odd-count-exact",
                byCategory.get("odd") == expected / 2);
        check("concurrent-merge-function-can-be-retried",
                mergeFunctionAttempts.get() >= expected - 2);
        check("concurrent-compute-function-can-be-retried",
                computeFunctionAttempts.get() >= expected);
        check("first-index-timestamp-correct",
                index.firstKey().epochMillis() == epoch);
        check("last-index-timestamp-correct",
                index.lastKey().epochMillis() == epoch + 15);

        EventKey previous = null;
        Set<Long> seenIds = new HashSet<>();
        boolean ascending = true;
        for (Map.Entry<EventKey, Event> entry : index.entrySet()) {
            if (previous != null && previous.compareTo(entry.getKey()) >= 0)
                ascending = false;
            previous = entry.getKey();
            seenIds.add(entry.getValue().id());
        }
        check("all-concurrent-keys-traversed-in-order", ascending);
        check("unique-event-identities",
                seenIds.size() == expected);
        check("last-key-seen-matches-lastentry",
                previous.equals(index.lastKey()));

        ConcurrentNavigableMap<EventKey, Event> middle =
                index.subMap(new EventKey(epoch + 4, Long.MIN_VALUE),
                        true, new EventKey(epoch + 8, Long.MIN_VALUE),
                        false);
        check("middle-time-window-count",
                middle.size() == expected / 4);
        check("middle-window-only-4-through-7",
                middle.keySet().stream().allMatch(k ->
                        k.epochMillis() >= epoch + 4
                        && k.epochMillis() < epoch + 8));
        check("time-range-reversed-rejected",
                rejects(IllegalArgumentException.class,
                        () -> index.subMap(
                                new EventKey(epoch + 8, 0), true,
                                new EventKey(epoch + 4, 0), true)));
        check("full-key-collision-protection",
                new EventKey(epoch + 4, 1).compareTo(
                        new EventKey(epoch + 4, 2)) != 0);

        ExecutorService consumers = Executors.newFixedThreadPool(4);
        ConcurrentLinkedQueue<Long> removed = new ConcurrentLinkedQueue<>();
        AtomicInteger actualRemovals = new AtomicInteger();
        try {
            List<Future<?>> drain = new ArrayList<>();
            for (int t = 0; t < 4; t++) {
                drain.add(consumers.submit(() -> {
                    for (;;) {
                        Map.Entry<EventKey, Event> item =
                                index.pollFirstEntry();
                        if (item == null) return;
                        removed.add(item.getValue().id());
                        actualRemovals.incrementAndGet();
                    }
                }));
            }
            for (Future<?> f : drain) f.get(30, TimeUnit.SECONDS);
        } finally {
            consumers.shutdownNow();
            if (!consumers.awaitTermination(10, TimeUnit.SECONDS))
                throw new AssertionError("Consumer pool did not terminate");
        }
        check("atomic-pollfirst-all-events-drained",
                actualRemovals.get() == expected);
        check("atomic-pollfirst-no-duplicate-removals",
                new HashSet<>(removed).size() == expected);
        check("atomic-pollfirst-map-empty-after-drain",
                index.isEmpty());
        check("pollfirst-returns-null-when-empty",
                index.pollFirstEntry() == null);
        check("polllast-returns-null-when-empty",
                index.pollLastEntry() == null);
    }

    static void concurrentIterationIsWeaklyConsistent() throws Exception {
        ConcurrentSkipListMap<Integer, Integer> mutable =
                new ConcurrentSkipListMap<>();
        for (int i = 0; i < 800; i++) mutable.put(i, i);
        Iterator<Map.Entry<Integer, Integer>> iterator =
                mutable.entrySet().iterator();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService writer = Executors.newSingleThreadExecutor();
        Future<?> result;
        try {
            result = writer.submit(() -> {
                await(start);
                for (int i = 800; i < 1_600; i++) {
                    mutable.put(i, i);
                }
                for (int i = 0; i < 400; i += 2) {
                    mutable.remove(i);
                }
            });
            start.countDown();
            int prior = Integer.MIN_VALUE;
            int visited = 0;
            while (iterator.hasNext()) {
                Map.Entry<Integer, Integer> entry = iterator.next();
                if (entry.getKey() <= prior)
                    throw new AssertionError("Out of key order");
                prior = entry.getKey();
                visited++;
            }
            result.get(30, TimeUnit.SECONDS);
            check("weak-iterator-iterated-with-concurrent-write",
                    visited > 0);
            check("weak-iterator-maintained-key-order",
                    prior >= 0);
            check("weak-iterator-final-map-complete",
                    mutable.size() == 1_400);
            check("weak-iterator-post-join-max-key",
                    mutable.lastKey() == 1_599);
            check("weak-iterator-removed-expected-even-keys",
                    !mutable.containsKey(0)
                            && !mutable.containsKey(398)
                            && mutable.containsKey(399));
            check("weak-iterator-new-keys-present",
                    mutable.containsKey(800)
                            && mutable.containsKey(1_599));
            check("weak-iterator-snapshot-after-quiescence",
                    snapshot(mutable.navigableKeySet()).size() == 1_400);
        } finally {
            writer.shutdownNow();
            if (!writer.awaitTermination(10, TimeUnit.SECONDS))
                throw new AssertionError("Writer pool did not terminate");
        }
    }

    static void pollAndSetViews() {
        ConcurrentSkipListMap<Integer, String> map =
                new ConcurrentSkipListMap<>();
        map.put(3, "third");
        map.put(1, "first");
        map.put(2, "second");
        NavigableSet<Integer> keys = map.navigableKeySet();
        check("navigablekeyset-backed", keys.contains(2));
        check("keyset-remove-updates-map",
                keys.remove(2) && !map.containsKey(2));
        check("pollfirst-removes-smallest",
                map.pollFirstEntry().getKey() == 1);
        check("polllast-removes-largest",
                map.pollLastEntry().getKey() == 3);
        check("pollfirst-last-empty-map", map.isEmpty());
        check("pollfirst-last-null-when-empty",
                map.pollFirstEntry() == null
                        && map.pollLastEntry() == null);
    }

    public static void main(String[] args) throws Exception {
        readAndNavigate();
        atomicIndividualUpdates();
        concurrentIndexAndCounters();
        concurrentIterationIsWeaklyConsistent();
        pollAndSetViews();
        System.out.println("passed=" + passed);
    }
}
```

### 12.2. Compiling and Running (Java 17+)

Save the source above in **`ConcurrentSkipListIndexDemo.java`** inside a separate test directory. With Windows PowerShell:

```powershell
javac --release 17 -encoding UTF-8 ConcurrentSkipListIndexDemo.java
java ConcurrentSkipListIndexDemo
```

Linux/macOS:

```bash
javac --release 17 -encoding UTF-8 ConcurrentSkipListIndexDemo.java
java ConcurrentSkipListIndexDemo
```

The code uses no preview features. `record`, `List.copyOf`, `List.toList()`, and the concurrency APIs used in the file are available with `--release 17`. In a named module, these classes belong to `java.base`, which is read by default; if moving the demo from the unnamed package to a module, assign a package name and structure the source tree per JPMS conventions.

### 12.3. **Verified** Stdout on OpenJDK 24

```text
PASS key-record-has-total-order
PASS sorted-first-key
PASS sorted-last-key
PASS natural-comparator-is-null
PASS get-by-composite-key
PASS ascending-key-order
PASS descending-key-order
PASS lower-key-strict
PASS floor-key-inclusive
PASS ceiling-key-inclusive
PASS higher-key-strict
PASS lower-key-null-at-beginning
PASS higher-key-null-at-end
PASS time-window-half-open-100-through-101
PASS time-window-values-sorted
PASS submap-is-backed-write-through
PASS parent-removal-reflects-in-submap
PASS out-of-range-write-rejected
PASS headmap-exclusive
PASS tailmap-inclusive
PASS equal-endpoints-both-inclusive
PASS equal-endpoints-half-open-empty
PASS descending-map-is-backed
PASS descending-view-write-through
PASS entry-snapshot-not-live-value
PASS entry-snapshot-reflects-old-key
PASS entry-setvalue-unsupported
PASS copied-snapshot-independent
PASS entryset-backed-view
PASS null-key-rejected
PASS null-value-rejected
PASS null-lookup-rejected
PASS null-boundary-rejected
PASS spliterator-concurrent
PASS spliterator-sorted
PASS spliterator-ordered
PASS spliterator-nonnull
PASS custom-comparator-first-key
PASS custom-comparator-last-key
PASS custom-comparator-descending-reverses-back
PASS reverse-submap-follows-comparator
PASS natural-comparator-separate-from-reverse
PASS putifabsent-creates-once
PASS putifabsent-does-not-overwrite
PASS replace-conditional-rejects-stale
PASS replace-conditional-success
PASS replace-has-new-value
PASS remove-conditional-rejects-stale
PASS remove-conditional-success
PASS remove-really-deleted
PASS merge-inserts-when-absent
PASS merge-updates-when-present
PASS compute-reads-and-updates
PASS computeifpresent-updates
PASS computeifpresent-absent-returns-null
PASS computeifabsent-creates
PASS computeifabsent-keeps-existing
PASS compute-null-removes-mapping
PASS merge-null-removes-mapping
PASS computeifabsent-null-stays-absent
PASS concurrent-write-no-lost-index-events
PASS concurrent-write-all-count-exact
PASS concurrent-merge-even-count-exact
PASS concurrent-merge-odd-count-exact
PASS concurrent-merge-function-can-be-retried
PASS concurrent-compute-function-can-be-retried
PASS first-index-timestamp-correct
PASS last-index-timestamp-correct
PASS all-concurrent-keys-traversed-in-order
PASS unique-event-identities
PASS last-key-seen-matches-lastentry
PASS middle-time-window-count
PASS middle-window-only-4-through-7
PASS time-range-reversed-rejected
PASS full-key-collision-protection
PASS atomic-pollfirst-all-events-drained
PASS atomic-pollfirst-no-duplicate-removals
PASS atomic-pollfirst-map-empty-after-drain
PASS pollfirst-returns-null-when-empty
PASS polllast-returns-null-when-empty
PASS weak-iterator-iterated-with-concurrent-write
PASS weak-iterator-maintained-key-order
PASS weak-iterator-final-map-complete
PASS weak-iterator-post-join-max-key
PASS weak-iterator-removed-expected-even-keys
PASS weak-iterator-new-keys-present
PASS weak-iterator-snapshot-after-quiescence
PASS navigablekeyset-backed
PASS keyset-remove-updates-map
PASS pollfirst-removes-smallest
PASS polllast-removes-largest
PASS pollfirst-last-empty-map
PASS pollfirst-last-null-when-empty
passed=93
```

**Actual QA:** `javac --release 17 -encoding UTF-8` succeeded; `java ConcurrentSkipListIndexDemo` achieved **93/93 PASS**. Afterward, the entire program was re-run across five independent process runs, all five passing **93/93 PASS**. No sleep was used to govern concurrency outcomes; every phase uses `CountDownLatch` and `Future.get(30,SECONDS)`.

### 12.4. Why Are the 6,400 Events Truly Concurrent?

The producer threads wait together on a `CountDownLatch gate`, then:
1. Compute a unique sequence via `producer*800 + i`.
2. Compute a timestamp across 16 repeating buckets `base + (i % 16)`.
3. Call `index.putIfAbsent(key,event)`.
4. Call `byCategory.merge(category,1L,...)`.
5. Call `total.compute("all",...)`.

Because the 8 threads interleave arbitrarily per JVM scheduling, **what is asserted at the end** is:
- `index.size()==6400`.
- `total.get("all")==6400L`.
- `byCategory.get("even")==3200L`.
- `byCategory.get("odd")==3200L`.
- `seenIds.size()==6400`.
- Keys iterate in **ascending order** once producers stop.
- Range `[base+4,base+8)` has **1600 events**.

**Do not view the 3 maps as a single transaction**: each producer updates `index` first and the counters afterward. The fixture uses `Future.get` to guarantee all steps finished before checking. If a production application needs a *consistent point-in-time snapshot* across maps, add coordination or transactions.

### 12.5. Explaining the 4 Consumers

Consumers do not poll while producers are still writing; this is intentional so `null` termination does not race with future insertions. Each consumer:
- Polls the smallest remaining entry via `pollFirstEntry()`.
- Records the ID into a `ConcurrentLinkedQueue`.
- Stops when the map is empty.
- The driver awaits completion via `Future.get`.

Verified results:
- `actualRemovals.get()==6400`.
- `new HashSet<>(removed).size()==6400`.
- `index.isEmpty()==true`.
- `pollFirstEntry()==null` after draining.
- `pollLastEntry()==null` after draining.

This proves **atomic extraction within the fixture**, not exactly-once durable business processing.

## 13. Analyzing Key Test Groups

| Group | Sample Assertions | What Is Verified |
| --- | --- | --- |
| Total key order | `key-record-has-total-order` | Timestamp tie-break via sequence |
| Navigation | `lower-key-strict`, `ceiling-key-inclusive` | Exact floor/ceiling/lower/higher semantics |
| View ordering | `ascending-key-order`, `descending-key-order` | Ascending/descending keys |
| Time window | `time-window-half-open-100-through-101` | Half-open range |
| Backed view | `submap-is-backed-write-through` | Writing to `subMap` updates base map |
| Range protection | `out-of-range-write-rejected` | Out-of-bounds throws `IllegalArgumentException` |
| Snapshots | `entry-snapshot-not-live-value` | Entry preserves mapping at creation time |
| Immutability | `entry-setvalue-unsupported` | Entry does not support `setValue` |
| Null policy | `null-key-rejected`, `null-value-rejected` | Map rejects `null` |
| Spliterator | `spliterator-concurrent`, `spliterator-sorted` | Concurrent, ordered traversal |
| Custom comparator | `custom-comparator-first-key` | First per comparator, not numeric order |
| Conditional updates | `replace-conditional-success`, `remove-conditional-success` | Compare-and-update for one mapping |
| Remapping | `merge-updates-when-present`, `compute-null-removes-mapping` | New values and delete semantics |
| Concurrent writes | `concurrent-write-no-lost-index-events` | 6,400 unique keys |
| Concurrent counters | `concurrent-merge-even-count-exact`, `concurrent-write-all-count-exact` | Zero lost increments after join |
| Bounded query | `middle-time-window-count` | 4/16 buckets = 1,600 |
| Concurrent drain | `atomic-pollfirst-no-duplicate-removals` | No mapping claimed twice |
| Weak iterator | `weak-iterator-iterated-with-concurrent-write` | Traverses while writer mutates map |
| Post-join stability | `weak-iterator-final-map-complete` | Final size accurate after writer finishes |
| Key set view | `keyset-remove-updates-map` | Backed key set mutates map |

### 13.1. Assertions You Must **Not** Write

Do not assert:
- "The remapping function is guaranteed to execute exactly once."
- "The iterator sees all concurrent writes."
- "The map size mid-write equals the counter committed at that exact instant."
- "Four consumers drain events globally in strict cross-thread chronological order."
- "Polling an event guarantees it was processed successfully in the database."

None of these are guaranteed by the class contract and can cause flaky unit tests or broken production logic.

## 14. Practical Index API Design

### 14.1. A Simple Interface

An application might organize:

```java
public interface OrderedEventIndex {
    void append(Event event, long epochMillis, long sequence);
    List<Event> between(long fromInclusive, long toExclusive);
    Event peekEarliest();
    Event pollEarliest();
}
```

This is a **design snippet**, not standalone runnable code because it requires defining `Event`, importing `List`, an implementation, and a null/duplicate-key policy. In the implementation:
- `append` uses `putIfAbsent` to avoid overwriting on duplicate sequence.
- `between` creates a `subMap` view and may copy to a list, documenting its consistency guarantees.
- `peekEarliest` uses `firstEntry` (`null` if empty).
- `pollEarliest` uses `pollFirstEntry` (`null` if empty).

If an event is updated, never mutate the value in place expecting snapshot entries to preserve history; use an immutable `record Event` and replace the mapping per version.

### 14.2. Consistency Choices

| Need | Built into `ConcurrentSkipListMap`? | How to Handle |
| --- | --- | --- |
| Thread-safe single-key `put/remove` | Yes | Use directly |
| Reading key ranges per comparator | Yes | `subMap` backed view |
| Consistent full-range snapshot under concurrent writes | **No** | Application coordination, copy when quiescent, or transactional store |
| Transaction updating index and counters in separate maps | **No** | DB transaction / explicit lock / commit protocol |
| Exactly-once durable dequeue | **No** | Durable queue + ack/idempotency |
| Automatic TTL eviction | **No** | Maintenance job, scheduled cleanup/eviction policy |
| Persistence and crash recovery | **No** | Database/event log/storage layer |
| Global ordering across multiple JVMs | **No** | Distributed sequencing/consensus/partitioning policy |

Choose structures based on consistency, reliability, and throughput needs — not simply because the class name starts with `Concurrent`.

### 14.3. Durable Data and Replay

For critical business events, keep the source of truth in a database or log. `ConcurrentSkipListMap` can serve as a **materialized in-memory view** rebuilt from events. On JVM restart:
- Clear the in-memory index.
- Load snapshot/checkpoint if available.
- Replay events with idempotency keys.
- Verify sequence uniqueness and ordering invariants.
- Signal "index ready" only after building a valid state.

Never use Java serialization of the map as a substitute for a schema-versioned transaction log with recovery guarantees.

## 15. Query Pagination, Time, and Key Collisions

### 15.1. Cursor by Composite Key

Pagination over a live ordered index should use the full `(timestamp,sequence)` key as the cursor. After the first page, `higherKey(lastSeenKey)` finds the next available mapping. Using only the timestamp as a cursor easily skips records sharing the same millisecond.

Still, **a cursor over a live index does not create snapshot isolation**. An event inserted before `lastSeenKey` between pages can be missed. If pagination must never miss/duplicate records against a "frozen" dataset, use snapshot versions or database read transactions.

### 15.2. Clock Sources and Timestamp Order

- `System.currentTimeMillis()` is wall-clock time; it can jump on NTP sync or clock adjustments.
- `Instant.now()` is wall-clock time suitable for business timestamps, not inherently monotonic.
- `System.nanoTime()` measures elapsed intervals within one JVM, not a shared epoch timestamp.
- Never assume "an event inserted later always has a larger timestamp."
- When strict insertion ordering is required, assign sequence numbers from a source with clear ordering guarantees.

### 15.3. Ranges for Retention

One approach to purging expired entries:

```java
var expired = index.headMap(cutoffKey, false);
expired.clear();
```

This is a **snippet**. Calling `clear()` on a range view **does not guarantee atomic removal of the entire range** while writers are active. An item can still be inserted into that window while cleanup runs. For strict invariants, use versioning/locking/retention protocols; for best-effort eviction, document eventual semantics and batch limits to avoid large spikes.

## 16. ConcurrentSkipListMap and Mutable Data

The map is thread-safe for **mapping operations**. It **does not protect fields inside a mutable value object** when multiple threads mutate that object directly.

**Avoid:**

```java
record Holder(MutableStatus status) {}
// Multiple threads calling holder.status().setCount(...)
// without synchronization on MutableStatus.
```

This is an **anti-pattern** (`MutableStatus` is an illustrative name). Never assume storing an object in a concurrent map makes field mutations inside that object atomic.

**Prefer:**
- Immutable value `record Event`.
- Replacing the whole value via `replace`/`compute`/`merge` with pure remapping functions.
- For very hot mutable counters, `LongAdder` at an appropriate metrics layer, while understanding map ordering and consistency separately.
- Never let a mutable key affect the comparator.

### 16.1. Value Replacement Can Happen Between Read and Use

A reader:
```java
Event read = index.get(key);
```

receives a reference to an immutable record representing the value at one instant. A producer can `replace` the mapping right after `get`; the reader continues holding the old reference. This is a snapshot at the **single value reference level**, not a whole-index transaction. When versioning must be enforced:
- Add a `version` field to the immutable value.
- Use `replace(key,expectedOld,newValue)`.
- Retry with bounded backoff.
- Treat conflicts as valid outcomes.

## 17. Benchmarking and Testing Concurrency Properly

### 17.1. Never Use Single-Run Wall Time as Performance Proof

The program in this lesson intentionally verifies **correctness**, without printing throughput or ops/sec, which depend heavily on CPU, JIT, GC, and scheduler. For reliable performance benchmarks:
- Use JMH or a JVM-aware benchmark harness.
- Warm up before measuring.
- Vary thread counts, key distributions, read/write ratios, map sizes, and contention.
- Guard against dead-code elimination and false sharing.
- Measure p50/p95/p99 latency alongside mean throughput.
- Compare `ConcurrentHashMap` and `ConcurrentSkipListMap` on workloads that genuinely require ordered operations.
- Measure memory pressure and GC allocations.

Never claim "this map's `O(log n)` always takes X nanoseconds," because big-O describes expected asymptotic scaling, not a latency SLA.

### 17.2. Reproducible Concurrency Tests

The demo file:
- Uses `CountDownLatch` to start producers simultaneously.
- Uses `ExecutorService` and `Future.get(30,SECONDS)` to propagate exceptions and await completion.
- Closes pools in `finally` with `shutdownNow`/`awaitTermination`.
- Never uses `sleep` to assume exact thread scheduling.
- Checks invariants after **quiescence**.
- Does not assert a fixed traversal count for an iterator under concurrent mutation.
- Passes across **6 independent process runs** (initial run plus five verification runs).

More advanced testing can employ race detectors, OpenJDK JCStress, model-based testing, or linearizability harnesses; they complement rather than replace the API specification.

## 18. Common Mistakes

**1. Using `HashMap` from multiple threads without synchronization.**  
Unsafe; choose the appropriate concurrent collection.

**2. Using `TreeMap` and assuming it is thread-safe because it is sorted.**  
False. Sorted and thread-safe are orthogonal properties.

**3. Picking `ConcurrentHashMap` and expecting `subMap`/`floorKey`.**  
It does not provide ordered-key navigation.

**4. Picking `ConcurrentSkipListMap` for all lookups when sorting is unnecessary.**  
Not optimal by default; measure against your workload.

**5. Using a timestamp alone as the key.**  
Events in the same millisecond overwrite one another. Add a tie-breaker ID.

**6. Writing `compareTo` by subtracting `long`s.**  
Can overflow and break ordering; use `Long.compare`.

**7. Having a comparator return 0 for distinct keys.**  
The map treats them as the same mapping, risking data loss.

**8. Mutating a key field after insertion.**  
Corrupts the sorted invariant.

**9. Assuming `firstKey()` is always the numeric minimum even with a reverse comparator.**  
It is first according to the comparator.

**10. Not handling `null` from `lowerKey/ceilingKey/higherKey` at boundaries.**  
Can cause `NullPointerException`.

**11. Calling `firstKey`/`lastKey` on an empty map.**  
Throws `NoSuchElementException`; use entry variants when appropriate.

**12. Thinking `subMap` returns a deep snapshot.**  
It is a backed live view.

**13. Inserting an out-of-range key through `subMap`.**  
Throws `IllegalArgumentException`.

**14. Ordering endpoints numerically on a reversed map.**  
Bounds must follow the active comparator.

**15. Treating `descendingMap` as an independent copy.**  
It is a view of the original map.

**16. Getting a `Map.Entry` and calling `setValue`.**  
Snapshot entries do not support setters.

**17. Using mutable values and assuming the map locks their internal fields.**  
No; thread safety applies only to mapping operations.

**18. Allowing `null` keys or values.**  
`ConcurrentSkipListMap` forbids both.

**19. Doing `get` then `put` to increment a counter.**  
Loses increments under contention.

**20. Putting side effects inside `compute`/`merge` lambdas.**  
Functions may be called multiple times; unsafe for charges/emails/DB writes.

**21. Assuming `computeIfAbsent` runs its factory only once.**  
Not guaranteed by Javadoc, especially under contention.

**22. Returning `null` in a callback expecting to store a `null` value.**  
`null` means remove or omit the mapping depending on the method.

**23. Relying on iterator counts as atomic snapshots during concurrent mutation.**  
No; weak consistency is not transaction isolation.

**24. Expecting the iterator to throw `ConcurrentModificationException` on writes.**  
That is not the contract of concurrent skip-list iterators.

**25. Treating `size()` as O(1) across millions of keys.**  
It can be O(n), unsuitable for hot-loop scraping.

**26. Treating `containsValue()` as a fast indexed lookup.**  
It has linear cost and can reflect stale intermediate state during concurrent updates.

**27. Treating `putAll` as an atomic bulk transaction.**  
Atomicity is not guaranteed.

**28. Treating `headMap(...).clear()` as a single atomic range transaction.**  
Not guaranteed.

**29. Polling an entry and assuming durable processing succeeded.**  
Polling only removes from memory; handle ack and recovery separately.

**30. Stopping consumers on `null` while producers are still active.**  
`null` only reflects emptiness at the call instant, not future arrivals.

**31. Assuming updating one map atomically updates counters in another map.**  
There are no cross-map transactions.

**32. Copying a list while writers run and calling it a consistent snapshot.**  
The copy can observe mixed versions of state.

**33. Leaving map size/retention unbounded.**  
Can lead to heap bloat and GC pressure.

**34. Using `System.nanoTime` as epoch milliseconds.**  
Wrong: `nanoTime` only measures relative JVM duration.

**35. Sharing uncoordinated ID namespaces across processes.**  
Can cause composite key collisions.

**36. Designing live pagination while promising never to miss concurrent inserts.**  
Impossible from a weak view; requires snapshots/versioning.

**37. Running the test fixture inside a production service.**  
Never do so; the fixture spawns threads and drains a test index — run only in an isolated JVM.

**38. Ignoring timeouts and shutdown on test executors.**  
Risks hanging tests or leaking background threads.

## 19. Production Deployment Checklist

- [ ] Use `ConcurrentSkipListMap` when key ordering or range queries are genuinely needed.
- [ ] If only key lookups are needed, evaluate `ConcurrentHashMap`.
- [ ] Use immutable keys with a comparator consistent with `equals`.
- [ ] Do not use timestamps alone when collisions are possible.
- [ ] Standardize timestamp units/timezone and ID uniqueness.
- [ ] Use `subMap` with explicit inclusive/exclusive flags, respecting comparator bounds.
- [ ] Remember range views, descending views, and key sets are backed by the map.
- [ ] Never mutate `Map.Entry` snapshots via `setValue`.
- [ ] Use immutable values/records or separate synchronization for mutable payloads.
- [ ] Use `putIfAbsent`/`replace`/`remove(key,expected)` for conditional updates.
- [ ] Keep `merge`/`compute` pure and retry-safe without business side effects.
- [ ] Never run HTTP/DB/email/payment calls inside a remapping lambda.
- [ ] Never assume `computeIfAbsent` runs its factory exactly once.
- [ ] Accept weak consistency for concurrent iteration or add snapshot coordination.
- [ ] Never treat `size` as a constant-time operation.
- [ ] Never treat `putAll`/`clear` as transactions.
- [ ] Distinguish single-mapping atomicity from cross-map transactions.
- [ ] Define retention, memory limits, and TTL/eviction policies.
- [ ] When polling, implement ack/lease/replay for critical data.
- [ ] Never stop consumers on a single empty poll while producers remain open.
- [ ] Run concurrency tests across multiple interleavings and target JDKs.
- [ ] Use JMH or dedicated benchmarks to measure real performance.
- [ ] Document consistency and durability guarantees of your index API.
- [ ] Never open network sockets or alter real data when running the fixture.

## 20. Review Questions

**1. Which two requirements does `ConcurrentSkipListMap` solve together?**  
Concurrent updates and sorted-key navigation/range queries.

**2. Does it guarantee `O(1)` for `get/put`?**  
No; expected average cost is `O(log n)`.

**3. If only key lookup is needed, which class should be compared?**  
`ConcurrentHashMap`.

**4. Why is a timestamp alone unsuitable as a key for high-volume events?**  
Multiple events can share the same timestamp and overwrite each other.

**5. How do you avoid overflow when comparing two `long`s in a comparator?**  
Use `Long.compare`.

**6. What should `compare(a,b)==0` be consistent with?**  
`equals(a,b)` to match `Map` semantics.

**7. What interval is `subMap(start,true,end,false)`?**  
`[start,end)` according to the comparator.

**8. Is `subMap` a copy or a backed view?**  
A backed live view.

**9. What happens when writing an out-of-range key into `subMap`?**  
`IllegalArgumentException`.

**10. Does `firstKey()` on an empty map return `null`?**  
No; it throws `NoSuchElementException`. `firstEntry()` returns `null`.

**11. How do `higherKey` and `ceilingKey` differ?**  
`higherKey` is strictly greater; `ceilingKey` is greater-than-or-equal.

**12. Does `descendingMap()` create an independent copy?**  
No, it is a reverse-order view backed by the original.

**13. Is `Map.Entry.setValue` supported?**  
No, not on the returned snapshot entries.

**14. Can `null` keys or values be stored?**  
No.

**15. Why is `get` followed by `put` unsafe for incrementing?**  
Risk of lost updates across threads.

**16. What does `merge("x",1L,Long::sum)` protect?**  
Per-mapping updates under concurrency; the callback may still be retried.

**17. Is the `merge` function guaranteed to run only once?**  
No, per the `ConcurrentSkipListMap` Javadoc.

**18. Should you send an email inside a `computeIfAbsent` function?**  
No; the callback can run multiple times.

**19. What does returning `null` from `compute` mean?**  
Delete the mapping or leave it absent.

**20. Is a weakly consistent iterator an atomic snapshot?**  
No, it may see partial concurrent changes and is not fail-fast.

**21. Is `size()` always constant-time?**  
No, it can be linear in the number of entries.

**22. Do `putAll` and `clear` have atomic bulk semantics?**  
Not guaranteed.

**23. Does `pollFirstEntry` imply exactly-once durable processing?**  
No. It only retrieves and removes a mapping in memory.

**24. Why does the producer/consumer fixture poll only after producer `Future`s finish?**  
So `null` cleanly signals the end of that batch without racing against future insertions.

**25. How many records do 8 producers × 800 events produce?**  
6,400 when keys are unique and error-free, as verified.

**26. How many events fall into 4 out of 16 buckets?**  
1,600 under the fixture's uniform distribution.

**27. How many assertions did the demo pass?**  
93 assertions across 6 process runs on OpenJDK 24.

**28. How should you handle a transaction spanning the index and counters in another map?**  
Use explicit coordination or a transactional database, not individual map concurrency alone.

**29. When paginating over a live map, are you guaranteed never to miss concurrent inserts?**  
No. Snapshots or versioning are needed if that is required.

**30. Why prefer an immutable `Event` record?**  
Reduces data-race risks on value contents and keeps snapshot entries easy to reason about.

## 21. Current Official Documentation

- [Oracle Java SE 26 — `ConcurrentSkipListMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): class contract, expected average O(log n), weak iterators, callback retry warning, null restrictions, size/bulk behavior, ordered views.
- [Oracle Java SE 26 — `ConcurrentNavigableMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentNavigableMap.html): range views, navigational API, concurrent ordered map.
- [Oracle Java SE 26 — `NavigableMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/NavigableMap.html): inclusive/exclusive bounds, `floor/ceiling/higher/lower`, snapshots, and descending views.
- [Oracle Java SE 26 — `ConcurrentMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): conditional updates, `compute/merge` semantics.
- [Oracle Java SE 26 — `Map`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): map contract, key equality, mutation methods.
- [Oracle Java SE 26 — `Comparator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): ordering consistency.
- [Oracle Java SE 26 — `ExecutorService`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): bounded worker pools, shutdown.
- [Oracle Java SE 26 — `Future`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): waiting for completion and propagating worker failures.
- [Oracle Java SE 26 — `CountDownLatch`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinated startup.
- [Oracle Java SE 26 — `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): collecting drained event IDs safely.
- [Oracle Java SE 26 — `LongAdder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): metrics alternative under high contention.

**Key Takeaway:** `ConcurrentSkipListMap` is a **concurrent ordered index**, not a database transaction engine. Sort via `Comparator`/`Comparable`, use composite keys to avoid collisions, query ranges through backed views, update single mappings with concurrent methods, and keep remapping functions **pure and retry-safe**. Iterators are weakly consistent, bulk operations are not atomic, `size()` can be linear, and the map provides no built-in durability, TTL, or acknowledgments. Any requirement for consistent snapshots, multi-map transactions, or exactly-once processing needs explicit additional mechanisms.
