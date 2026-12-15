# ConcurrentHashMap: Weakly Consistent Iterators and Concurrent Updates in Java

When one thread traverses a `Map` while another thread adds, updates, or removes entries, two separate questions must be answered: **are the operations safe to run concurrently?** and **which version of the data does the iterator observe?** In Java, `ConcurrentHashMap<K,V>` is designed for concurrent access and updates by multiple threads, yet **its iterators do not provide an atomic snapshot of the entire map**.

An iterator from `ConcurrentHashMap` is called a **weakly consistent iterator**. It can traverse the map while other threads modify its contents **without throwing `ConcurrentModificationException` solely due to concurrent updates**. However, the observed results may include some newer updates and miss others; you must not assume the iterator records the exact map state at a single point in time.

~~~java
ConcurrentHashMap<String, Integer> counts =
    new ConcurrentHashMap<>();

counts.put("A", 1);
counts.put("B", 2);

Iterator<String> cursor = counts.keySet().iterator();

// While cursor exists, another thread may do:
counts.put("C", 3);

// Iterating cursor does not fail-fast just because the map changed,
// yet it cannot be asserted that cursor definitely sees "C".
while (cursor.hasNext()) {
    String key = cursor.next();
    System.out.println(key);
}
~~~

This is an **illustrative snippet**, requiring imports for `ConcurrentHashMap` and `Iterator`. Print order and whether `"C"` is observed are **not deterministic output**. The key takeaway is the contract: **no fail-fast, no snapshot, no guaranteed traversal order**.

This lesson falls under **ConcurrentHashMap** and focuses on **weakly consistent iterators under concurrent updates**, the `keySet`/`values`/`entrySet` views, `Spliterator`, per-key happens-before relationships, limitations of `size` and aggregations, atomic update patterns, removal via iterators, taking snapshots properly, production design, and testing. The APIs presented date from Java 8 or are labeled by version, and **remain current in modern Java**.

## 1. What does "weakly consistent" actually guarantee?

Per the official `ConcurrentHashMap` documentation:

- Retrievals such as `get` generally **do not block** and may overlap with `put` and `remove`.
- Iterators, Spliterators, and Enumerations of the map reflect elements from the state of the hash table **at some point at or since the creation of the iterator/enumeration**.
- They **do not throw `ConcurrentModificationException`** when the map is updated.
- **Each iterator is designed to be used by only one thread at a time**.
- Aggregate status methods such as `size`, `isEmpty`, and `containsValue` under concurrent write load may reflect **transient states**, suitable for monitoring/estimation rather than business control flow requiring exact snapshots.

**The word "weakly" does not mean arbitrary behavior or data corruption.** The map still upholds concurrency guarantees for individual operations; the "weakness" lies in **whole-traversal consistency** while the surrounding world is changing.

### 1.1. May see new updates, but is not required to see all of them

Suppose the map initially holds three keys `A`, `B`, `C`. An iterator is created, then:

~~~text
Traversing thread:  create iterator ---- read A ---- read ... ---- finish
Writing thread:                      put(D) --- remove(B) --- replace(C)
~~~

A traversal might encounter `D` or not, might encounter `B` before or after `remove(B)` takes effect, and might read either the old or new value of `C` depending on when each operation is observed. Never write tests expecting a single exact result set across all concurrent schedules.

**Do not assert the opposite either:** that the iterator ignores all changes made after creation. That would be a **snapshot iterator**, not `ConcurrentHashMap`'s contract.

### 1.2. No element ordering guarantee

`ConcurrentHashMap` is a hash map, not a `SortedMap` or a structure with a fixed encounter order. `entrySet().iterator()` may yield keys in an order different from `put` order. Resizing, updates, table layout, and scheduling make ordering unsuitable as an application contract.

~~~java
for (String key : map.keySet()) {
    // Do not rely on keys appearing in insertion order.
}
~~~

This is illustrative code; `map` is a previously created `ConcurrentHashMap`. If you simply need **sorted data after writers stop**, copy or collect values and use `TreeMap`, `TreeSet`, or `List.sort`. Sorting the selected values **does not turn a traversal under concurrent writes into a complete snapshot**.

### 1.3. No ConcurrentModificationException does not mean transactional results

`ConcurrentModificationException` is typically used as a *fail-fast* mechanism trying to detect unauthorized structural modifications while iterating a collection lacking concurrent support. Weakly consistent iterators **do not use this fail-fast guarantee**, yet that does not mean traversal equals a database query with snapshot isolation.

If a workflow must observe **all and only records existing at time T**, `ConcurrentHashMap` + iterator alone is insufficient.

## 2. Comparison with fail-fast and snapshot iterators

| Iterator kind | Example | When source is updated concurrently | Fixed snapshot? |
| --- | --- | --- | --- |
| **Weakly consistent** | `ConcurrentHashMap.keySet().iterator()` | Does not throw `ConcurrentModificationException` merely due to concurrent updates; may reflect partial changes | **No** |
| **Fail-fast, best-effort** | `HashMap.keySet().iterator()` | May throw `ConcurrentModificationException`; not a concurrency safety mechanism | **No** |
| **Snapshot-style** | Some `CopyOnWriteArrayList` iterators | Traverses the array state at iterator creation; later changes do not appear in the iterator | **Yes**, per that collection's contract |
| **Copy when quiescent** | `new HashMap<>(concurrentMap)` after all writers finish | The copy is unaffected by later edits on the original map | **Yes at copy time if no concurrent writers exist**, under controlled context |

This is a **semantic comparison table**, not advice to switch every program to another collection. `CopyOnWriteArrayList` fits read-mostly/rarely-written workloads, but incurs copy cost on updates and does not simply replace a key-value map.

### 2.1. Fail-fast is not a synchronization lock

Some think: "`HashMap` throws an error if modified during iteration, so multithreaded use is safe if we catch the exception." That is **wrong**. The `ConcurrentModificationException` documentation warns that fail-fast is best-effort and **must not be used to rely on program correctness**.

If multiple threads mutate an unsynchronized `HashMap`, you have data races and collection corruption bugs. Never treat the exception as a data-protection mechanism. Choose `ConcurrentHashMap` when supported concurrent operations are needed; choose another synchronization mechanism when strong consistency is required.

### 2.2. Iterator snapshot differs from whole-system snapshot

Even when copying a map after stopping writers, the copy reflects only **that map's data**; it does not lock database transactions or snapshot external systems. If `V` holds mutable objects and threads keep mutating those objects' contents, a **shallow copy** still shares references to the same mutable values.

Therefore distinguish:
- **Mapping-structure snapshot:** the set of key → value reference mappings is copied.
- **Deep content snapshot:** mutable values must also be copied/frozen under explicit rules.
- **Multi-resource snapshot:** requires system-level consistency protocols/transactions/versioning.

## 3. Which views provide weakly consistent iterators?

`ConcurrentHashMap` provides three fundamental views backed directly by the map:

| View | Traverses what? | Changes when map changes? | Iterator/Spliterator |
| --- | --- | --- | --- |
| `keySet()` | Keys `K` | Yes | Weakly consistent |
| `values()` | Values `V` | Yes | Weakly consistent |
| `entrySet()` | `Map.Entry<K,V>` pairs | Yes | Weakly consistent |

**Views are live and backed by the map**, not pre-copied lists. `map.put` and `map.remove` changes can be reflected in the view when observed; removals through a view also remove mappings from the map.

~~~java
ConcurrentHashMap<String, Integer> map =
    new ConcurrentHashMap<>();

map.put("alpha", 1);

Set<String> keys = map.keySet();
map.put("beta", 2);

System.out.println(keys.contains("beta")); // true
~~~

This is an illustration requiring `Set` and `ConcurrentHashMap` imports. Calling `contains` after `put` completes on the same thread confirms the view is a backed view.

### 3.1. `keySet()`

`keySet()` returns `ConcurrentHashMap.KeySetView<K,V>`. For the variant without a default mapped value for additions, operations like `add`/`addAll` are unsupported. However, **`remove`, `clear`, `removeAll`, `retainAll`, and `Iterator.remove` are supported** and mutate the underlying map.

~~~java
ConcurrentHashMap<String, Integer> map =
    new ConcurrentHashMap<>();
map.put("obsolete", 1);

Iterator<String> it = map.keySet().iterator();
String key = it.next();
it.remove();

System.out.println(map.containsKey(key)); // false
~~~

This is a single-threaded illustration, since the map has only one key. `Iterator.remove` is called **after `next` returns a key**, per the `Iterator` contract. Do not claim "`ConcurrentHashMap` iterators do not support remove" — the `keySet` Javadoc explicitly states support.

### 3.2. `values()`

`values()` is a `Collection<V>` backed by the map. It can contain **multiple equal values** from distinct keys; it is not a `Set<V>`. Its iterator is still weakly consistent and supports mapping removal via `Iterator.remove`/`Collection.remove` per contract.

~~~java
Collection<Integer> view = map.values();

for (Integer value : view) {
    // Observes values without direct access to key K.
}
~~~

If you need to know which mapping produced a value, use `entrySet` or `forEach((key,value) -> ...)` instead of trying to look up the key with a second scan (which can change between scans).

### 3.3. `entrySet()`

`entrySet()` lets you read `key` and `value` together as a pair:

~~~java
for (Map.Entry<String, Integer> entry : map.entrySet()) {
    String key = entry.getKey();
    Integer value = entry.getValue();
    // Use the pair observed at this iteration step.
}
~~~

Each entry reflects a mapping returned by the iterator at observation time, but **does not turn all entries in the loop into a consistent picture**. If a writer modifies an already-visited key, the old entry you hold does not automatically represent the latest current mapping. When business decisions depend on **current state**, use an atomic check/update operation directly on the map.

**Note on `setValue`:** bulk operations on `ConcurrentHashMap`'s `Map.Entry` do not support `setValue` per Javadoc. For concurrent edits, prefer `compute`/`merge`/`replace` on the map; do not rely on mutating an entry obtained from bulk results to alter global state atomically.

### 3.4. Java for-each is also iterator traversal

~~~java
for (String key : map.keySet()) {
    // An iterator is created and used implicitly by for-each.
}
~~~

`for-each` does not create a snapshot. If `map` changes during the loop, it still carries the view's weakly consistent behavior. Switching from `while(iterator.hasNext())` to for-each **does not change the consistency contract**.

## 4. Spliterator and Streams from ConcurrentHashMap

`Spliterator` splits work for streams or parallel algorithms. Spliterators of `ConcurrentHashMap` views report the `Spliterator.CONCURRENT` characteristic, indicating the source **permits concurrent updates** under the observation rules documented in the API.

Per Javadoc:

- `keySet().spliterator()` has `CONCURRENT`, `DISTINCT`, `NONNULL`.
- `values().spliterator()` has `CONCURRENT` and `NONNULL`, **without `DISTINCT`** since multiple keys can share the same value.
- `entrySet().spliterator()` has `CONCURRENT`, `DISTINCT`, `NONNULL`.

~~~java
Spliterator<String> keys =
    map.keySet().spliterator();

boolean concurrent =
    keys.hasCharacteristics(Spliterator.CONCURRENT);
~~~

This is an illustration; requires `java.util.Spliterator`. On `ConcurrentHashMap`'s `keySet`, `concurrent` is true.

### 4.1. `CONCURRENT` does not imply a fixed `SIZED`

Because elements may be added or removed during traversal, a top-level spliterator cannot simultaneously promise an exact immutable size via `SIZED` while permitting updates via `CONCURRENT` under the general contract. Do not use `estimateSize()` as an exact item count once writers modify the map.

### 4.2. `parallelStream()` does not turn data into a snapshot

~~~java
long howMany =
    map.keySet().parallelStream().count();
~~~

This is illustrative code. Under concurrent writes, `howMany` is **not an exact record count at a specific instant**. Stream pipelines can observe mutating state; results also depend on the source and implementation optimizations.

In particular, **never allow two threads to concurrently call `tryAdvance`, `forEachRemaining`, or `trySplit` on the same `Spliterator` object**; per the general contract, a spliterator itself is not thread-safe. Parallel stream algorithms handle splitting and handing off spliterators properly, unlike a developer sharing one mutable spliterator instance across threads.

### 4.3. When ordered output is needed

You can snapshot at a quiescent point and then sort:

~~~java
List<String> sorted = new ArrayList<>(map.keySet());
Collections.sort(sorted);
~~~

This is an illustrative snippet; if writers are still running, creating the list **does not mean an atomic snapshot**. Only when quiescence is guaranteed will the list contain fixed data for sorting. Calling `sorted()` in a stream likewise **cannot cure missing/mixed versions** observed during a live traversal.

## 5. Why do per-key reads have guarantees while whole-map traversal is not atomic?

`ConcurrentHashMap` is designed with **concurrency guarantees at the mapping-operation level**. Per the Javadoc, an update operation on **a key** has a **happens-before** relationship with a non-null retrieval for that key when the retrieval reports the corresponding updated value.

~~~java
map.put("order-7", "PAID");

String state = map.get("order-7");
// When "PAID" is read, get has a happens-before relationship
// with the corresponding update per the contract.
~~~

This is an illustration assuming `map` is `ConcurrentHashMap<String,String>`. Per-key visibility guarantees publish mapping results properly; **they are not an atomic transaction across thousands of keys**.

### 5.1. Example of lacking a multi-key atomic snapshot

Suppose a writer thread needs to update both:

~~~java
map.put("accountA", 100);
map.put("accountB", 200);
~~~

If another thread reads `get("accountA")` and `get("accountB")` during concurrent writes, the reader can observe **one key already updated and the other still old**, even though each `put` individually is safe. `ConcurrentHashMap` does not automatically provide two-key transactions.

An iterator observes element by element over multiple instants as well: the result is a collection of **individual observations**, not necessarily corresponding to one shared logical timestamp.

### 5.2. Do not use `containsValue` or `size` as transaction guards

~~~java
if (map.size() == expectedCount) {
    // Does not mean the state of all keys has stabilized.
}
~~~

This is an illustration. If writers can add/remove right after `size` is called, the count no longer constrains state when the next step runs. Even an exact `size` result at one instant does not guarantee **no subsequent writer**.

`mappingCount()` returns a `long` estimate of the mapping count, useful when the map exceeds the `int` range, yet under concurrent updates it is **not a snapshot count**. `isEmpty()` and `containsValue()` have similar limits when guarding whole-map logic.

## 6. Single-threaded iterator, multi-threaded map: do not confuse them

A common misconception:

> "`ConcurrentHashMap` is thread-safe, so three threads can call `iterator.next()` concurrently on **the same iterator**."

**Incorrect.** The Javadoc states **iterators are designed to be used by only one thread at a time**. The map allows multiple threads to read and write; **the traversal cursor state of an individual iterator** is not guaranteed safe when shared arbitrarily.

**Supported by design:**

~~~text
Reader thread:   owns Iterator I -------- traverses I
Writer thread A: put(k,v), remove(k)
Writer thread B: compute(k,f), merge(k,v,f)
~~~

**Do not do this without external synchronization:**

~~~text
Reader thread A: I.hasNext(), I.next()
Reader thread B: I.hasNext(), I.next()  [same Iterator I]
~~~

If multiple threads need to traverse the map simultaneously, each thread can create its **own iterator** or use suitable bulk/Stream operations. Each iterator remains weakly consistent; having multiple iterators **does not synchronize map snapshots** across them.

### 6.1. `hasNext()` / `next()` loop and change timing

Even if the iterator throws no concurrent modification error, `hasNext` and `next` do not turn the entire loop into a transaction. Writers can alter the map structure between calls; that is precisely why weak consistency is part of the contract.

A design aiming to prove "I traversed every key that existed at the start" cannot deduce that solely from a `hasNext/next` loop on a map with active writers.

## 7. Concurrent updates during traversal: which operations are atomic?

`ConcurrentHashMap` supports several atomic operations per **individual key**:

| Operation | Intent |
| --- | --- |
| `putIfAbsent(key,value)` | Insert when key has no mapping |
| `remove(key,expectedValue)` | Remove **only if** current mapping matches `expectedValue` |
| `replace(key,oldValue,newValue)` | Replace **only if** current mapping matches `oldValue` |
| `computeIfAbsent(key,f)` | Compute value when mapping is missing; atomic per key |
| `computeIfPresent(key,f)` | Transform existing mapping; atomic per key |
| `compute(key,f)` | Compute new mapping from key's state |
| `merge(key,value,fn)` | Combine values for a key via atomic remapping |

These APIs **remain in use in modern Java**. They avoid non-atomic `get`-then-`put` sequences when multiple threads modify the same key.

### 7.1. Choosing `merge` for event counting

~~~java
ConcurrentHashMap<String, Integer> counts =
    new ConcurrentHashMap<>();

counts.merge("requests", 1, Integer::sum);
counts.merge("requests", 1, Integer::sum);

// counts.get("requests") == 2 when no other writers exist.
~~~

Under multiple writers, each `merge` call is an atomic operation on that key's mapping, avoiding lost updates like:

~~~java
// ANTI-PATTERN: two threads may read the same value and overwrite each other.
Integer current = counts.get("requests");
counts.put("requests", current == null ? 1 : current + 1);
~~~

In the counter-example, two threads can both read `current=0/1` and write identical results, losing increments.

### 7.2. `LongAdder` for frequency maps under high contention

A pattern cited by Oracle:

~~~java
ConcurrentHashMap<String, LongAdder> frequencies =
    new ConcurrentHashMap<>();

frequencies
    .computeIfAbsent("events", key -> new LongAdder())
    .increment();
~~~

Illustrative snippet requiring `java.util.concurrent.atomic.LongAdder`. `computeIfAbsent` creates a `LongAdder` for the key if absent; `increment` updates the counter. `LongAdder` is often used for frequency statistics under high contention.

However, **`sum()` during ongoing updates is not an atomic snapshot**. It works great for metrics/estimates; if business logic must lock exact quantities for billing, design a different consistency mechanism.

### 7.3. Remapping functions must be short and free of cyclic dependencies

`compute`/`merge` methods may need to coordinate per-key updates. Never place long blocking I/O, non-idempotent retry actions, or recursive map updates inside callbacks where lock contention or illegal recursive updates can happen. The documentation restricts remapping functions from modifying other mappings in inappropriate ways.

Heavy work should be performed **outside** the mapping function whenever possible, followed by a short atomic update to publish the result under appropriate conditions.

## 8. Removing during traversal: `Iterator.remove` and `remove(key,expectedValue)`

### 8.1. `Iterator.remove` is supported on views

For `ConcurrentHashMap.keySet()`, `values()`, and `entrySet()`, the Javadoc clearly states views support removing mappings via `Iterator.remove`. This is **not** a read-only iterator:

~~~java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();

map.put("expired", "OLD");
Iterator<String> cursor = map.keySet().iterator();

while (cursor.hasNext()) {
    if ("expired".equals(cursor.next())) {
        cursor.remove();
    }
}
~~~

The snippet above illustrates removing a mapping during a traversal with no other writers. When other threads modify the same key, **removing based solely on a previously observed value may no longer match** the currently stored value.

### 8.2. Removing by observed value under a race

Suppose the iterator read:

~~~text
key = "order-1"
observedValue = "EXPIRED"
~~~

Immediately afterward, another thread changes the key's mapping to `"ACTIVE"`. If the reader removes unconditionally by key, it can delete the new state.

Clearer approach:

~~~java
boolean removed =
    map.remove("order-1", "EXPIRED");
~~~

`remove(key,expectedValue)` removes only if the current value **still matches** the expected value when the operation executes. This is a **conditional atomic update** useful for cleanup sweeps over expired entries while other threads may renew them.

**Note:** a key can return to the exact same old value after multiple changes (*ABA problem*). If business logic must distinguish historical versions rather than value equality alone, include a version/generation inside the value or use a suitable CAS model. `remove(key,expectedValue)` checks current equality, **not mutation history**.

### 8.3. Do not treat each read entry as a "current lock"

When traversing `entrySet`:

~~~java
for (Map.Entry<String, Integer> entry : map.entrySet()) {
    String key = entry.getKey();
    Integer observed = entry.getValue();

    // If conditional replacement is needed:
    map.replace(key, observed, observed + 1);
}
~~~

This is an illustrative snippet. `replace(key,old,new)` can return false if the mapping was removed or modified after the iterator read it. If an update is mandatory, implement a retry/re-read policy or compute inside `compute`, rather than assuming the operation always succeeds.

## 9. `forEach` and bulk operations do not create whole-map transactions either

Java 8 added dedicated bulk operations such as:

~~~java
map.forEach((key, value) -> use(key, value));
map.forEach(Long.MAX_VALUE, (key, value) -> use(key, value));
~~~

This is **illustrative code**; `use` is application-defined. The no-threshold call uses `Map.forEach`; the overload taking `parallelismThreshold` is `ConcurrentHashMap`'s own bulk API.

`ConcurrentHashMap`'s bulk operations are designed to run safely on maps undergoing concurrent updates. However:

- A `forEach`/`search`/`reduce` call under concurrent updates **does not reflect an atomic snapshot**.
- You must not rely on **callback ordering**, even when running sequentially, because the map has no fixed encounter order.
- When running in parallel, transformations/reductions must be **associative and commutative** for order-independent results, and should avoid side effects unless callbacks are specifically designed for them.
- Bulk `Map.Entry` objects do not support `setValue`; use map mutation methods instead of trying to mutate via bulk entries.

### 9.1. `parallelismThreshold` is not a consistency lock

~~~java
map.forEach(
    Long.MAX_VALUE,
    (key, value) -> record(key, value)
);
~~~

`Long.MAX_VALUE` suppresses parallelism per contract, yet **does not lock the map**. Other writers can still update the map while callbacks are invoked. Changing the threshold to `1` for maximal parallelism eligibility does not strengthen snapshot consistency; it only affects task splitting and overhead.

### 9.2. An aggregation can mix points in time

Suppose each account holds points, and a writer updates multiple accounts while a reader calls `reduceValues`. The reader can sum some accounts **before the update** and others **after the update**. That is an **in-flight indicator**, not the sum of a uniform transactional state.

For monitoring metrics, this property is usually acceptable. For invoices, reconciliation, or banking invariants, a different atomic snapshot/transaction/coordination mechanism is required.

## 10. Taking snapshots properly when exact results are needed

### 10.1. Simple: stop or coordinate all writers before copying

~~~java
// Only after ensuring NO writers modify the map
// during the copy window:
Map<String, Integer> snapshot = new HashMap<>(map);
~~~

This is an **illustrative snippet**; `map` is `ConcurrentHashMap<String,Integer>`. After the copy finishes, subsequent `put/remove` calls on the original map do not alter the **mapping structure** of `snapshot`.

However, if writers keep updating while the `new HashMap<>(map)` constructor reads the map, the copy is likewise built from weakly consistent observations; it is **not an atomic snapshot at T** merely because it was saved into a separate `HashMap`.

### 10.2. Blocking writers with a coordination protocol

If the application controls all writers, you can design a lock/quiescence protocol so all writers pause during the snapshot. Crucially, **every writer must participate in that protocol**. Simply putting `synchronized(snapshot)` or locking only on the reader while writers ignore the lock **has no effect**.

For larger systems, consider:
- Building a new immutable dataset and swapping the **reference atomically**.
- Appropriate versioned data, epochs, or generations.
- Database MVCC/transactional snapshots when authoritative data lives in a database.
- Event logs/snapshot logs for auditing and recovery.

Each choice trades off synchronization, memory, and latency. By default, `ConcurrentHashMap` prioritizes concurrent per-key updates and weak traversal, **not whole-map transactions**.

### 10.3. Distinguish shallow vs. deep snapshots

~~~java
Map<String, MutableProfile> snapshot =
    new HashMap<>(liveProfiles);
~~~

This is **pseudocode**; `MutableProfile` is an application type. The copy holds **the same profile references**: if another thread mutates fields inside `MutableProfile`, the copy's contents can still change. With immutable values (`String`, `Integer`, immutable records...) or proper deep copying, that risk is lower.

### 10.4. Do not use a snapshot to check a condition and update the live map without CAS

Suppose you copy the map, decide key `K` is at version 2, and intend to replace it with version 3. Before your update, another writer advances `K` to version 4. An unconditional `put(K,version3)` can overwrite newer data.

Use `replace(K,expectedVersion,newValue)` or `compute` checking version at update time, or a suitable transaction. Taking snapshots for **consistent reads** and atomic updates for **safe writes** are two separate problems.

## 11. Complete Java program: controlling update timing while an iterator exists

Save the program below as **`WeakIteratorConcurrentMapDemo.java`**. The code uses Java 8 APIs and compiles and runs on **JDK 17+**. It demonstrates:

1. `keySet()` is a backed view and `put` updates are reflected.
2. `Iterator.remove` is supported on views.
3. An iterator starts reading, **pauses**, a writer updates/adds/removes entries, and then the iterator **resumes** without throwing `ConcurrentModificationException`.
4. Not asserting the exact number of entries observed by the iterator, since it is **weakly consistent**.
5. Checking map state **after the writer completes**, making those checks deterministic.
6. Four tasks updating the same key via `merge`, checking the atomic result after `Future.get`.
7. `remove(key,expectedValue)`/`replace(key,old,new)` guarding conditional updates.
8. Copying a snapshot once **writers stopped**, then verifying the copy does not pick up subsequent mappings.
9. `keySet` spliterator reporting `CONCURRENT`, `DISTINCT`, `NONNULL` flags.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.Spliterator;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class WeakIteratorConcurrentMapDemo {

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Integer> small =
                new ConcurrentHashMap<>();
        small.put("alpha", 1);

        Set<String> view = small.keySet();
        small.put("beta", 2);

        System.out.println("viewReflectsPut="
                + view.contains("beta"));

        Iterator<String> removeCursor = view.iterator();
        while (removeCursor.hasNext()) {
            if ("alpha".equals(removeCursor.next())) {
                removeCursor.remove();
            }
        }
        System.out.println("iteratorRemove="
                + !small.containsKey("alpha"));
        System.out.println("remainingKeys="
                + new TreeSet<>(view));
        System.out.println("spliteratorConcurrent="
                + view.spliterator().hasCharacteristics(
                    Spliterator.CONCURRENT));

        ConcurrentHashMap<Integer, Integer> live =
                new ConcurrentHashMap<>();
        for (int i = 0; i < 1000; i++) {
            live.put(i, i);
        }

        CountDownLatch iteratorStarted =
                new CountDownLatch(1);
        CountDownLatch writerFinished =
                new CountDownLatch(1);

        ExecutorService pool =
                Executors.newFixedThreadPool(2);

        try {
            Future<Integer> reader = pool.submit(() -> {
                Iterator<Map.Entry<Integer, Integer>> it =
                        live.entrySet().iterator();

                int seen = 0;
                // Initial data exists; writer has NOT started yet.
                if (it.hasNext()) {
                    Map.Entry<Integer, Integer> entry = it.next();
                    if (entry.getKey() == null
                            || entry.getValue() == null) {
                        throw new AssertionError("null entry");
                    }
                    seen++;
                }

                // Writer may proceed only after this point.
                iteratorStarted.countDown();
                writerFinished.await();

                while (it.hasNext()) {
                    Map.Entry<Integer, Integer> entry = it.next();
                    if (entry.getKey() == null
                            || entry.getValue() == null) {
                        throw new AssertionError("null entry");
                    }
                    seen++;
                }
                return seen;
            });

            Future<Void> writer = pool.submit(
                    (Callable<Void>) () -> {
                        try {
                            iteratorStarted.await();

                            for (int i = 0; i < 1000; i++) {
                                live.computeIfPresent(
                                    i, (key, old) -> old + 1);
                            }
                            for (int i = 1000; i < 1500; i++) {
                                live.put(i, i);
                            }
                            for (int i = 0; i < 200; i++) {
                                live.remove(i);
                            }
                        } finally {
                            writerFinished.countDown();
                        }
                        return null;
                    });

            // Reader already obtained iterator before map changed.
            // Do not assert exact entry count observed by reader.
            int observed = reader.get();
            writer.get();

            System.out.println("readerFinished=true");
            System.out.println("observedAtLeastOne="
                    + (observed >= 1));
            System.out.println("finalSize=" + live.size());
            System.out.println("updated200=" + live.get(200));
            System.out.println("removed0="
                    + !live.containsKey(0));
            System.out.println("inserted1499="
                    + (live.get(1499) == 1499));

            // After the writer above, nobody modifies live during
            // the copy, so the copy is a mapping snapshot.
            Map<Integer, Integer> copy = new HashMap<>(live);
            live.put(2000, 2000);

            System.out.println("copySize=" + copy.size());
            System.out.println("copyHasNew="
                    + copy.containsKey(2000));
            System.out.println("liveHasNew="
                    + live.containsKey(2000));

            ConcurrentHashMap<String, Integer> hits =
                    new ConcurrentHashMap<>();
            List<Future<?>> tasks = new ArrayList<>();

            for (int worker = 0; worker < 4; worker++) {
                tasks.add(pool.submit(() -> {
                    for (int n = 0; n < 250; n++) {
                        hits.merge("events", 1, Integer::sum);
                    }
                }));
            }
            for (Future<?> task : tasks) {
                task.get();
            }

            System.out.println("atomicHits="
                    + hits.get("events"));

            ConcurrentHashMap<String, String> states =
                    new ConcurrentHashMap<>();
            states.put("job", "PENDING");

            System.out.println("wrongRemove="
                    + states.remove("job", "RUNNING"));
            System.out.println("conditionalReplace="
                    + states.replace(
                        "job", "PENDING", "DONE"));
            System.out.println("staleRemove="
                    + states.remove("job", "PENDING"));
            System.out.println("currentRemove="
                    + states.remove("job", "DONE"));

        } finally {
            pool.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 WeakIteratorConcurrentMapDemo.java
java WeakIteratorConcurrentMapDemo
~~~

**Expected output independent of how many elements the iterator encountered during map changes**:

~~~text
viewReflectsPut=true
iteratorRemove=true
remainingKeys=[beta]
spliteratorConcurrent=true
readerFinished=true
observedAtLeastOne=true
finalSize=1300
updated200=201
removed0=true
inserted1499=true
copySize=1300
copyHasNew=false
liveHasNew=true
atomicHits=1000
wrongRemove=false
conditionalReplace=true
staleRemove=false
currentRemove=true
~~~

### Detailed program analysis

**View and iterator.remove group:** `keySet` is backed by the map, so `contains("beta")` is true after `put`. The iterator removes `alpha` with no other writers, leaving only `beta`, printed via `TreeSet` to avoid hash-order dependence.

**Weakly consistent group:** `live` initially has 1000 mappings. The reader creates an iterator, reads one entry, and signals via `iteratorStarted`. The writer awaits that signal, updates keys 0–999, inserts 500 keys 1000–1499, and removes 200 keys 0–199. The reader awaits `writerFinished` and resumes traversing the same iterator created **before the updates occurred**. Traversal completes without throwing `ConcurrentModificationException`. `observedAtLeastOne=true` is the minimum guarantee because the reader read one entry **before the writer started**; the lesson **neither prints nor asserts the total entry count seen during traversal**, as that result is not guaranteed by contract.

**Post-writer state group:** by now all writer operations are done. There are `1000 + 500 - 200 = 1300` mappings. Key 200 was not removed and incremented from 200 to 201. Key 0 was removed. Key 1499 was added. These checks occur **after quiescence**, so they are deterministic rather than a live-write snapshot test.

**Copy group:** `copy` is created after the writer finished and before `put(2000,2000)`. `copy` has 1300 mappings and lacks key 2000; `live` subsequently contains key 2000. The copy is independent **in mapping structure**, without automatically deep-copying mutable values.

**Atomic merge group:** four tasks each invoke `hits.merge("events",1,Integer::sum)` 250 times. All `Future.get` calls finish before printing `atomicHits=1000`, demonstrating atomic per-key updates rather than unsynchronized `get`-then-`put`.

**Conditional update group:** initial status is `PENDING`. `remove("job","RUNNING")` is false, `replace("job","PENDING","DONE")` is true, `remove("job","PENDING")` is false, and `remove("job","DONE")` is true. These prevent deleting/replacing a value that no longer matches expectations, fitting readers that observed data earlier.

**Reproducibility:** there is no `Thread.sleep` or hash-order dependence in expected stdout. Latches dictate **when the writer is allowed to update**, and `Future.get` confirms task completion. The program demonstrates weak consistency **without forcing a nondeterministic traversal count into a flaky assertion**.

## 12. Common mistakes and fixes

### Mistake 1 — Interpreting weakly consistent as a snapshot at iterator creation

Some changes made after iterator creation can still be seen. Do not record expected counts or key sets based solely on creation time. If a fixed picture is required, coordinate writers or use a dedicated snapshot architecture.

### Mistake 2 — Thinking the iterator immediately sees all new updates

There is no such guarantee. The iterator may skip newly added keys or see old keys under certain execution schedules. Never rely on one traversal to guarantee processing every event in a multi-writer system.

### Mistake 3 — Thinking no ConcurrentModificationException means a whole-map transaction

Lack of fail-fast is a traversal property, not atomic consistency across all mappings. A loop can read data from multiple points in time.

### Mistake 4 — Sharing one iterator across multiple threads calling next

A thread-safe map **does not make** an individual iterator safe when multiple threads advance its cursor concurrently. Keep each iterator to one thread, or establish an explicit coordination protocol.

### Mistake 5 — Using HashMap with concurrent writers and catching ConcurrentModificationException

Fail-fast is not synchronization; choose a concurrent structure or protect data with proper locks/transactions.

### Mistake 6 — Using size/isEmpty/containsValue to guard invariants

Under concurrent updates, aggregate status methods reflect transient states. Use them for metrics, not as a transactional barrier without synchronization.

### Mistake 7 — Using mappingCount as an exact snapshot

`mappingCount` returns a `long` estimate under concurrent changes. It does not solve "all mappings at time T."

### Mistake 8 — Using get then put for counters

Two threads can overwrite each other's increments. Use `merge`, `compute`, or `AtomicInteger`/`LongAdder` depending on data type and contention.

### Mistake 9 — Using Iterator.remove to delete a key whose value has changed

If a writer updated the value after you observed it, unconditional removal by key can delete the new record. Use `remove(key,expectedValue)` when guarding by value equality; use versions when preventing ABA.

### Mistake 10 — Thinking keySet is a copy

`keySet`, `values`, and `entrySet` are backed views; operations on views can affect the map and vice versa. If an immutable list is needed, copy after quiescence as required.

### Mistake 11 — Thinking view iterators do not support remove

Current `ConcurrentHashMap` Javadoc states `Iterator.remove` is supported on views. Do not apply a rule from another collection without reading the contract.

### Mistake 12 — Calling entry.setValue inside bulk operations

The Javadoc notes bulk operations on `Map.Entry` do not support `setValue`. For updates, use `compute`/`merge`/`replace` on the map; note that observed values may be stale.

### Mistake 13 — Claiming parallelStream creates a snapshot

`parallelStream` and `Spliterator.CONCURRENT` process a concurrent source without locking input data. Results under concurrent updates may differ from any single point-in-time state.

### Mistake 14 — Measuring size from an iterator and comparing to size() under write load

Between `iterator` and `size()`, the map can change. Disagreement between the two is not necessarily an implementation bug. If invariants must be exact, stop writers or redesign.

### Mistake 15 — Mutating mutable value objects while forgetting content protection

The map protects the key → value reference mapping, not turning every field inside the value thread-safe. Prefer immutable values, `AtomicInteger`, synchronized state, or suitable concurrent structures.

### Mistake 16 — Running compute/merge callbacks for too long

Remapping functions should be short and clear, avoiding blocking I/O and recursive map updates. An atomic per-key operation can hold internal resources affecting other updates.

### Mistake 17 — Thinking locking only the reader creates a snapshot

If writers do not share the same lock/protocol, a reader holding its own lock **does not stop** the map from changing. You must ensure all write sources pause or use versioned snapshots by design.

### Mistake 18 — Demanding iterator output follow put order

`ConcurrentHashMap` defines no traversal order. For stable presentation, sort a copy after stopping writers, though sorting does not cure missing snapshot consistency while writes continue.

### Mistake 19 — Using null as a data sentinel inside the map

`ConcurrentHashMap` **forbids null keys and null values**. `get(key)==null` indicates no mapping was returned at lookup time; do not use null as a business value stored in the map. To represent "no data yet," use a sentinel object or appropriate status structure.

### Mistake 20 — Assuming a concurrent cache provides event delivery guarantees

Iterators do not guarantee catching every key inserted while running. When **every event must be processed once**, use a queue/event log, offsets/acks, or an appropriate delivery/transaction mechanism. Never scan a mutating `ConcurrentHashMap` and treat it as a reliable event stream.

## 13. Application scenarios: when should you use weakly consistent iterators?

| Problem | Suitable? | Reason |
| --- | --- | --- |
| Displaying approximate status of active sessions | **Maybe** | Tolerates a few recently arrived/departed sessions not appearing |
| Monitoring cache entry counts | **Maybe** | Tolerates estimates under write load |
| Cleanup sweep using `remove(key,expected)` | **Yes**, with sensible policy | Each removal is guarded by current value |
| Best-effort per-key statistics | **Maybe** | Does not require whole-map atomic totals |
| Financial reconciliation needing exact records at T | **Insufficient** | Needs transactions/snapshots or data versioning |
| Regulatory snapshot export with no omissions/duplicates | **Insufficient** | Weakly consistent does not guarantee a consistent view |
| Emitting an event once per newly added key | **Insufficient** | Iterator may miss new additions during traversal |
| Deciding "no tasks left" solely via `isEmpty` | **Insufficient** while writers run | New tasks may arrive after check, and aggregate status is transient |
| Sorting key list once writers finish | **Yes** | Copy at quiescence and sort |
| Using each key as an atomically updated counter | **Yes** | `merge`/`compute` prevent per-key lost updates |

**Design question to ask:** "If I miss a recent update, or observe a mix of versions across two keys, does it break business correctness?" If **yes**, weakly consistent iterators may not suffice and a stronger consistency protocol is needed.

### 13.1. TTL/cleanup sweeps are a common case

An internal cache map might hold record versions containing `lastSeen` and `expiry`. One thread traverses entries and proposes removing expired ones, while a writer updates records to extend TTL.

Recommended pattern:

~~~java
for (Map.Entry<String, Session> entry : sessions.entrySet()) {
    Session observed = entry.getValue();

    if (observed.expiredAt(now)) {
        sessions.remove(entry.getKey(), observed);
    }
}
~~~

This is **pseudocode**; `Session` is an application-defined domain type, and `now`/`sessions` are externally provided; `Session` should be immutable or properly synchronized. `remove(key,observed)` guards via value equality.

However, if `Session` is mutable and `equals` ignores version, the guard may be insufficient. To delete based on record version, attach a version to the value and guard atomically; watch out for **ABA** (returning to an equal old state). A weak scan can also skip a session just added or just expired; run periodic sweeps or use an expiration queue as required, never treating one scan as proof "every expired item has been removed."

### 13.2. Monitoring and reporting

Dashboards can tolerate entry counts shifting within milliseconds, especially when operators only need trends. `size`/`mappingCount` or bulk reductions work **for observability** if labeled approximate/transient under concurrent writes.

When locking end-of-day figures for accounting, close the write window or snapshot from a transactional datastore before summing. Never let "did not throw ConcurrentModificationException" become an excuse to trust an uncoordinated report as exact.

## 14. Writing reliable concurrency tests

### 14.1. Do not hardcode observed entry counts during live writes

A test like the following is **unstable**:

~~~java
Iterator<Integer> it = map.keySet().iterator();
writer.start();
// Wrong: asserting count traversed by it == final size
// on every run while writer keeps updating.
~~~

This is a non-standalone illustration. Scheduling, table layout, resizing, and writer timing can make traversal observe different subsets while still obeying the contract.

### 14.2. Test what is guaranteed

Tests should verify:

1. An iterator can keep traversing when the map is modified after creation **without throwing `ConcurrentModificationException`**.
2. Every returned key/value is non-null, since `ConcurrentHashMap` stores no null mappings.
3. `put`/`remove`/`replace` and conditional updates produce exact results once **quiescent**.
4. `Iterator.remove` on views actually removes mappings in a race-free scenario.
5. `merge`/`compute` update keys atomically across competing workers; final totals are checked after `Future.get`.
6. A snapshot copy created after writers stop does not change structurally when the original map resumes edits.
7. `Spliterator.CONCURRENT` is reported on views, without asserting `SIZED` or ordering.
8. For concurrency demo outputs, **only assert invariants guaranteed by the API**, never entry order or weakly consistent iterator counts.

### 14.3. Use latches instead of sleep

`CountDownLatch` lets you ensure the reader created and began using the iterator before the writer modifies the map. Use `Future.get` to await worker completion. `Thread.sleep` merely delays for a duration and **does not guarantee** a thread reached the desired point.

A flaky test should never be "fixed" by increasing sleep time; clarify barriers, happens-before edges, and assertions instead.

### 14.4. Distinguish correctness tests from performance tests

One exception-free execution does not prove every schedule is correct. Use stress tests and specialized tools like **jcstress** (for memory/concurrency scenarios) when deep verification is needed, though the primary lesson is **never writing postconditions stronger than the contract**.

When optimizing throughput, measure realistic workloads using JMH or proper benchmarking tools: reader/writer ratios, key distributions, contention, resizing, core counts, GC, and map size. Never claim `ConcurrentHashMap` is "always faster than every structure" based on one small test.

## 15. Code review and production checklist

- [ ] Is traversed data modified by other writers? If so, can the product tolerate **weakly consistent** traversal?
- [ ] Does the author understand iterators **do not snapshot** and do not guarantee seeing every add/remove?
- [ ] Does traversal rely on key/entry ordering? If sorting is needed, is a copy taken at the right time?
- [ ] Is map thread-safety confused with thread-safety of **a single iterator instance**?
- [ ] Is it understood that `keySet`/`values`/`entrySet` are backed views, not copies?
- [ ] Is `ConcurrentModificationException` being caught for control flow instead of proper concurrency design?
- [ ] Is `Iterator.remove` called properly after `next`, and could it delete a fresher value from another writer?
- [ ] When deleting based on observations, have `remove(key,expectedValue)` and version/ABA been considered?
- [ ] When incrementing counters, are `merge`/`compute`/`LongAdder` used instead of non-atomic `get+put`?
- [ ] Are `size`/`mappingCount` under write load mistaken for exact snapshot counts?
- [ ] Do bulk `forEach/search/reduce` callbacks depend on ordering or race-sensitive side effects?
- [ ] Are `Spliterator`/`parallelStream` misunderstood as creating fixed snapshots?
- [ ] Are mutable `V` objects protected after their references are placed in the map?
- [ ] When auditing/reconciliation is required, is there a writer-pause protocol, versioning, or database snapshot?
- [ ] When copying the map, is it guaranteed **no writers run during the copy**, or is a weakly consistent copy acceptable?
- [ ] Is null handling explicit, never passing null keys/values into `ConcurrentHashMap`?
- [ ] Do tests use latches/Futures instead of sleep and avoid asserting order or iterator counts under write load?
- [ ] Is there a rate-limit/cleanup policy when a scan may miss newly inserted entries?
- [ ] Does the snapshot/coordination mechanism govern **all writers**, not just readers?
- [ ] Has it been verified whether the system genuinely needs strong consistency or only best-effort monitoring?

**Remember:** `ConcurrentHashMap` allows multiple threads to update mappings safely, while iterators from `keySet`/`values`/`entrySet` are **weakly consistent**: not fail-fast on concurrent updates, may reflect partial changes, and **do not represent an atomic point-in-time view of the whole map**. Each iterator belongs to one thread; meanwhile `compute`/`merge`/`replace`/`remove(key,expectedValue)` perform **per-key atomic** updates. When business logic demands exact snapshots, coordinate writers or choose an appropriate data/transaction model. These principles **still apply in modern Java**.

## Official documentation

- [Oracle Java SE 26 — ConcurrentHashMap: weakly consistent iterators, views, per-key happens-before, aggregate status, bulk operations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Oracle Java SE 26 — Spliterator: CONCURRENT, NONNULL, DISTINCT, and per-Spliterator thread-safety limits](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html)
- [Oracle Java SE 26 — Iterator: next, remove, and traversal protocol](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Iterator.html)
- [Oracle Java SE 26 — ConcurrentMap: putIfAbsent, remove(key,value), replace, and atomicity](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html)
- [Oracle Java SE 26 — LongAdder: frequency counters and sum behavior under concurrency](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Oracle Java SE 26 — ConcurrentModificationException: fail-fast is best-effort](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ConcurrentModificationException.html)
