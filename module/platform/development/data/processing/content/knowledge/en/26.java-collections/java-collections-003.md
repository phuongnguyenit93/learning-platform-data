# Limits of Modifying a Collection During Traversal

> **Collections in Java · DATA_PROCESSING** — A data pipeline typically starts with a `List` of input records, uses a `Set` to detect duplicates, a `Map` for reference lookups, and another `Map` for grouping/aggregation. While traversing these collections, adding, removing, or replacing elements can leave the iterator inconsistent, throw `ConcurrentModificationException`, skip data, or produce wrong aggregates. **“Concurrent” in the exception name does not always mean multiple threads**: the error can happen inside a single thread. This lesson explains the exact boundaries of modifying collections during traversal, safe API choices in Java 17, and the impact on **normalization, filtering, transformation, joining, deduplication, aggregation, batch, streaming, distributed processing, and result verification** in the **DATA_PROCESSING** module.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **structural modification of a collection** from **replacing an element's value** and **mutating the contents of an object** inside the collection.
2. Explain why `for-each` uses an `Iterator`, why adding/removing elements directly during traversal often triggers `fail-fast` iterators, and why this mechanism **is not guaranteed to catch every bug**.
3. Use `Iterator.remove()`, `ListIterator.remove()/set()/add()`, and `Collection.removeIf()` properly; identify when you must switch to **filtering into a new collection**.
4. Know the limits of `List.replaceAll()`, `Map.Entry.setValue()`, `keySet()/values()/entrySet()` views, and `subList()`.
5. Follow the Stream API's **non-interference** and **stateless behavior** requirements, especially with `stream()`, `parallelStream()`, `forEach()`, `peek()`, and collectors.
6. Distinguish **unmodifiable** collections, **read-only views**, **snapshots**, **synchronized collections**, and **concurrent collections**; avoid confusing “no exception thrown” with “consistent data.”
7. Write Java 17 programs handling sources with invalid, duplicate, filtered, unmatched, joined, and grouped records **without violating traversal modification contracts**.
8. Design state for batch, micro-batch, streaming, and distributed pipelines so record updates/deletes, retractions, checkpoints, retries, and publication do not break invariants.
9. Establish tests proving **input coverage, filter outputs, duplicate counts, groups, amounts, collection structure, and concurrency behavior**.
10. Pick the right approach per need: **in-place removal**, **new collection creation**, **snapshotting before traversal**, **short-scoped locking**, or **concurrent data structures**.

## 2. Opening Scenario: Removing Invalid Rows from a List

Suppose a stage receives:

```java
List<String> eventIds = new ArrayList<>(
    List.of("E01", "INVALID", "E02", "E03")
);
```

An error-prone way to write it:

```java
// WRONG: iterating via an implicit Iterator while removing via List.
for (String id : eventIds) {
    if ("INVALID".equals(id)) {
        eventIds.remove(id);
    }
}
```

The syntax `for (String id : eventIds)` is conceptually equivalent to:

```java
Iterator<String> iterator = eventIds.iterator();
while (iterator.hasNext()) {
    String id = iterator.next();
    // body ...
}
```

When `eventIds.remove(id)` is called, the program structurally modifies the `ArrayList` **outside the control path of the active iterator**. The iterator's subsequent call may detect that the collection was modified and throw `ConcurrentModificationException`.

**Key point:** do not rely on the exception **definitely** being thrown. Detection is a **best-effort** mechanism; an example that happens not to throw is still an unsafe design. It can end loops early, miss elements, or fail when data or implementations change.

### 2.1. Two Quick Fixes

**If the intent is to remove directly from the held collection:**

```java
eventIds.removeIf("INVALID"::equals);
```

**If you want to keep the original for auditing and use a new list:**

```java
List<String> validIds = eventIds.stream()
    .filter(id -> !"INVALID".equals(id))
    .toList();
```

In Java 17, `Stream.toList()` returns a list **that does not support structural modification**, which is great for passing results cleanly across stages. If a mutable list is needed, create one explicitly:

```java
List<String> mutable = new ArrayList<>(validIds);
```

Both approaches are valid in their proper contexts, yet they are **not equivalent in side effects**: `removeIf` mutates the original list, whereas `filter(...).toList()` leaves the source list untouched.

## 3. What Counts as a Structural Modification?

For many implementations like `ArrayList`, a structural modification is a change capable of affecting how an iterator traverses the structure, particularly **adding/removing elements** or changing size.

| Operation | Example | Usually Structural for `ArrayList`? | During Traversal |
|---|---|---|---|
| Add element | `list.add(x)` | **Yes** | Do not call directly outside iterator |
| Remove by element/index | `list.remove(x)` | **Yes** | Use iterator/removeIf or appropriate alternative |
| Clear all | `list.clear()` | **Yes if content changes** | Do not use during an active traversal |
| Replace element at index | `list.set(i,x)` | **No**, in `ArrayList` | Does not change size, yet check semantics |
| Mutate object field | `order.setAmount(...)` | Collection structure may not change | Still a side effect; easily corrupts state |
| Reorder | `Collections.sort(list)` | Does not necessarily change size | Do not assume an active iterator stays consistent |
| Add/remove via `ListIterator` | `it.add(x)`, `it.remove()` | Yes, managed by iterator | Supported per list/iterator contract |
| Replace via `ListIterator` | `it.set(x)` | Does not change size | Supported after valid `next()/previous()` |
| Replace map value | `entry.setValue(v)` | Does not change key count in `HashMap` | Valid if entry/map supports it |
| Add/remove map key | `map.put(newKey,v)`, `map.remove(k)` | **Yes** for `HashMap` | Avoid while traversing a view of the same map |

**Do not extrapolate `ArrayList` rules to every `Collection`.** `LinkedList`, `HashSet`, `HashMap`, immutable, synchronized, and concurrent collections have distinct iterator and mutation contracts. Read the API docs of the concrete type in use.

### 3.1. Replacing Element Values Can Still Break Business Semantics

```java
// List size does not change, yet inner objects can mutate.
// If Order is mutable, this can skew aggregations.
for (Order order : orders) {
    order.setAmount(order.getAmount().add(fee));
}
```

Absence of `ConcurrentModificationException` **does not prove** the result is right. If another stream or worker reads `amount` concurrently, it might observe pre- or post-mutation data. If the object is a key in a `HashMap`/`HashSet` and fields used in `equals/hashCode` are mutated, subsequent lookups or deduplication can break.

**Pipeline recommendation:** prefer immutable `record`/value objects and create new records during normalization/enrichment instead of mutating objects shared across stages.

### 3.2. Fail-Fast Is a Warning Mechanism, Not a Lock

Many iterators of `ArrayList`, `HashMap`, and `HashSet` are designed **fail-fast**, often by tracking a structural modification counter. However:

- The exception can happen with just **one thread**.
- The exception may **fail to trigger** under some execution schedules.
- Fail-fast **does not guarantee thread safety** or data safety.
- `try/catch (ConcurrentModificationException)` and continuing is not a correctness fix.
- Never design algorithms assuming “if the iterator didn't throw, the input was consistent.”

## 4. Using `Iterator.remove()` When Immediate Deletion During Traversal Is Needed

`Iterator.remove()` removes the **last element returned by `next()`**, following the iterator's contract. This is the standard way for many mutable collections.

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02", "DROP", "E03")
);

Iterator<String> iterator = ids.iterator();
while (iterator.hasNext()) {
    String id = iterator.next();
    if ("DROP".equals(id)) {
        iterator.remove();
    }
}
System.out.println(ids);
// [E01, E02, E03]
```

### 4.1. Rules You Must Not Forget

1. You must call `next()` (or the corresponding retrieval method on a specialized iterator) before calling `remove()`.
2. On a normal `Iterator`, you may call `remove()` **only once per `next()` call**.
3. Calling `remove()` before `next()` or twice in a row typically throws `IllegalStateException` if removal is supported.
4. Not every iterator allows removal. An iterator over an immutable list or a `CopyOnWriteArrayList` snapshot throws `UnsupportedOperationException`.
5. If **another thread/iterator** concurrently modifies the collection, calling `Iterator.remove()` on the current iterator **does not automatically make the collection thread-safe**.
6. Iterators created earlier elsewhere may become invalid after this removal.

### 4.2. When Does It Fit?

`Iterator.remove()` is useful when:

- You already have a loop and want to remove a few elements from a mutable collection.
- The deletion decision depends on complex checks or requires logging per-row reasons.
- You need sequential, single-threaded manipulation on a collection owned exclusively by the current stage.

**Do not** mutate in place if the source is still needed for auditing, replay, reconciliation, or concurrent reading by another stage.

## 5. `ListIterator` for Controlled Addition, Deletion, or Replacement

`ListIterator` extends `Iterator` for `List`, allowing bidirectional traversal and supporting:

- `remove()`: removes the last returned element per contract.
- `set(x)`: replaces the last element returned by `next()/previous()`.
- `add(x)`: inserts an element at the iterator's current cursor position.

Example:

```java
List<String> stages = new ArrayList<>(
    List.of("parse", "join")
);

ListIterator<String> it = stages.listIterator();
while (it.hasNext()) {
    String stage = it.next();
    if ("parse".equals(stage)) {
        it.set("normalize");
        it.add("validate");
    }
}

System.out.println(stages);
// [normalize, validate, join]
```

After `next()` receives `"parse"`:

1. `set("normalize")` replaces the just-traversed element.
2. `add("validate")` inserts the element after the traversed position, before `"join"`.
3. The next `next()` advances to `"join"` per cursor position after `add()`; it does not revisit the newly inserted element.

### 5.1. State Constraints of `ListIterator`

- `set()` is valid only after a matching `next()/previous()` and before any `remove()/add()` invalidates the last-returned reference.
- `add()` does not require a prior `next()`, yet works only if the list supports addition.
- `set()` and `add()` still mutate the original data; unsuitable if you want a **pure functional** pipeline.
- `List.of(...)` returns an unmodifiable list, so `ListIterator.set/add/remove` will not work as on `ArrayList`.
- Adding/removing can cause **another iterator** on the same list to fail-fast.

### 5.2. When to Avoid `ListIterator`?

If one input record can yield **0, 1, or many output records** (*flatMap*), building a new collection is usually easier to verify:

```java
List<OutputRow> expanded = source.stream()
    .flatMap(row -> transformToMany(row).stream())
    .toList();
```

`OutputRow` and `transformToMany` are illustrative names. In join and normalization pipelines, producing new output explicitly expresses **fan-out**, whereas inserting into the list currently being traversed risks reprocessing newly inserted elements or causing infinite loops if conditions are poorly managed.

## 6. `removeIf()`, `replaceAll()`, and Filtering into a New Collection

### 6.1. `removeIf`: In-Place Removal by Predicate

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02", "DROP", "E03")
);
ids.removeIf("DROP"::equals);
System.out.println(ids);
// [E01, E02, E03]
```

This is a concise option for bulk deletion **when mutating the source list is allowed**. The predicate should **not modify that list itself**, perform abnormal I/O, or depend on uncontrolled mutable state.

**Note:** `removeIf` does not turn a `List.of(...)` into a mutable list; if removal is needed, construct `new ArrayList<>(original)`. How an unmodifiable collection rejects operations depends on the implementation's contract and predicate behavior; do not rely on a specific exception as a data-validation mechanism.

### 6.2. `replaceAll`: Replace Each Value Without Changing Size

```java
List<String> statuses = new ArrayList<>(
    List.of(" paid ", " cancelled ")
);
statuses.replaceAll(s ->
    s.strip().toUpperCase(Locale.ROOT)
);
System.out.println(statuses);
// [PAID, CANCELLED]
```

`replaceAll` fits when **each input maps to exactly one output** of the same cardinality, and the stage owns that mutable list. The `UnaryOperator` must not intentionally add/remove elements from the list while `replaceAll` is running.

In data processing, it is usually better to create a newly typed result list:

```java
List<String> normalized = rawStatuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

Leaving the original untouched preserves raw data for reconciliation, debugging, and replay.

### 6.3. Two-Phase “Identify Then Apply”

When removal conditions are complex, you can collect the **set of identifiers to remove** first, then modify the collection in a **separate phase**.

```java
Set<String> expiredIds = sessions.entrySet().stream()
    .filter(e -> e.getValue().expired())
    .map(Map.Entry::getKey)
    .collect(Collectors.toSet());

// After traversal/collection finishes:
expiredIds.forEach(sessions::remove);
```

`sessions` and the value type having `expired()` are illustrative here. This avoids **traversing the map while removing** directly inside the loop, though if **concurrent writers** exist, state can change between the two phases. When conditional deletion must be guarded by version, use locks, transactions, or atomic `computeIfPresent` rather than assuming two phases are automatically transactional.

### 6.4. Filter into a New Collection Instead of Deleting In Place

```java
List<Order> accepted = source.stream()
    .filter(this::isAccepted)
    .toList();
```

Building a new list helps when:

- You must keep input data and classify rejected rows.
- Another stage may concurrently read the source.
- You want to compare input/output counts to detect dropped records.
- You want immutable state that is easy to checkpoint and retry.
- Distributed pipelines require events with clear identity/lineage.

**`filter` does not remove from source.** This is an important semantic difference, not mere syntax.

## 7. When Traversing a `Map` or `Set`

### 7.1. Do Not Add/Remove Keys Directly Inside an `entrySet` Loop

```java
Map<String, Integer> counts = new HashMap<>();
counts.put("P0", 3);
counts.put("P1", 0);
counts.put("P2", 5);

// WRONG: removing keys directly from HashMap while iterating entrySet.
for (Map.Entry<String, Integer> e : counts.entrySet()) {
    if (e.getValue() == 0) {
        counts.remove(e.getKey());
    }
}
```

`entrySet()`, `keySet()`, and `values()` on many `Map`s are **views backed by the source map**. Removing via `counts.remove(...)` while the view's iterator is active can make the iterator fail-fast.

**Correct when the map is mutable and the iterator supports it:**

```java
Iterator<Map.Entry<String, Integer>> it =
    counts.entrySet().iterator();
while (it.hasNext()) {
    if (it.next().getValue() == 0) {
        it.remove();
    }
}
```

**Or simply when the goal is only to drop entries:**

```java
counts.entrySet().removeIf(e -> e.getValue() == 0);
```

Whether `removeIf` works depends on whether the concrete collection/view supports modification.

### 7.2. `Map.Entry.setValue` Is Not Adding/Removing Keys

```java
Map<String, Integer> quota = new LinkedHashMap<>();
quota.put("P0", 1);
quota.put("P1", 2);

for (Map.Entry<String, Integer> e : quota.entrySet()) {
    e.setValue(e.getValue() * 10);
}
System.out.println(quota);
// {P0=10, P1=20}
```

With a mutable `LinkedHashMap`, `setValue` updates the **value of an existing key** without changing the key count. However:

- Not every map or entry allows `setValue`; for example, entries on an immutable map do not support it.
- Updating values while **another thread reads** does not make the operation concurrently safe.
- Never mutate the **key itself** used for hashing/comparison while the key sits in the map.
- Do not call `map.put(newKey,...)` inside the loop assuming it is safe just because `entrySet` is used.

### 7.3. `Map.forEach` Also Has Its Own Contract

```java
// Avoid adding/removing keys on the same HashMap inside the action:
map.forEach((key, value) -> {
    if (shouldDrop(key, value)) {
        map.remove(key);
    }
});
```

`forEach` is not a “special loop that permits arbitrary mutation.” On `HashMap`, structural changes inside the action can trigger fail-fast errors; on concurrent maps, traversal behavior differs, yet you must still define the desired result set.

### 7.4. `HashSet` and Key Structure

`HashSet` uses set semantics; when removing during traversal, use the set's iterator or `removeIf` appropriately. **Do not modify fields participating in `equals/hashCode` of a mutable element once it is inside the set.**

Dangerous example:

```java
// Assume MutableKey.hashCode() depends on field id:
Set<MutableKey> keys = new HashSet<>();
MutableKey key = new MutableKey("E01");
keys.add(key);
key.setId("E02");  // may break subsequent contains/remove
```

This is not necessarily a structural modification of `HashSet`, yet it breaks the **hash invariant**. For deduplication, use immutable keys like `String` or `record EventKey(String source,String eventId)`.

## 8. `subList`, Backed Views, and Source Data Lifetime

`List.subList(from,to)` typically returns a **view backed by the original list**, not an independent snapshot.

```java
List<String> all = new ArrayList<>(
    List.of("E01", "E02", "E03", "E04")
);
List<String> page = all.subList(1, 3);
// page views [E02, E03] within all.
```

If you structurally modify `all` outside `page`, the subsequent behavior of `page` is **undefined by contract**, often throwing `ConcurrentModificationException`. Never treat `subList` as an independent copy.

**To obtain a snapshot of a slice:**

```java
List<String> pageSnapshot =
    List.copyOf(all.subList(1, 3));
```

If data can be mutated during copying, this copy is **not atomic by itself**; you need synchronization or immutable source data.

### 8.1. Map Views Are Backed by the Underlying Map

`map.keySet()` and `map.values()` reflect changes when the underlying map changes. Saving into a variable:

```java
Set<String> keys = map.keySet();
```

is not a stable snapshot if the map continues being updated. If you need a fixed key set at processing time:

```java
Set<String> keysSnapshot = Set.copyOf(map.keySet());
```

However, `Set.copyOf` has set semantics and does not guarantee iteration order. If output requires stable sorting, use `new TreeSet<>(map.keySet())` with an appropriate comparator or sort before publishing.

### 8.2. Immutable Collection Does Not Mean Deep Immutability

`List.of(...)`, `List.copyOf(...)`, and `Stream.toList()` disallow structural modification through standard APIs. Yet if elements are mutable objects, those objects themselves **can still change values**.

```java
record Holder(List<String> items) { }

List<String> mutableItems = new ArrayList<>(
    List.of("E01")
);
Holder holder = new Holder(mutableItems);
mutableItems.add("E02");

// holder.items() still sees [E01, E02] because the record holds the reference.
```

To make a record hold an element-list snapshot, copy inside the constructor:

```java
record Holder(List<String> items) {
    Holder {
        items = List.copyOf(items);
    }
}
```

Even this is a **shallow copy** with mutable element objects. For pipelines, use immutable records for individual rows and snapshot lists at ownership handoffs.

## 9. Stream API: Non-Interference and Stateless Requirements

The Stream API traverses a source once through a chain of operations such as:

```java
List<NormalizedOrder> normalized = rawOrders.stream()
    .map(this::normalize)
    .filter(this::valid)
    .toList();
```

For many stream sources **not designed for concurrent modification**, stream behavioral parameters (`map`, `filter`, `peek`, `forEach`...) must be **non-interfering** with the source and normally **stateless**.

### 9.1. Example Violating Non-Interference

```java
// WRONG: filter mutates the very source the stream is traversing.
List<String> ids = new ArrayList<>(
    List.of("E01", "DROP", "E02")
);
List<String> result = ids.stream()
    .filter(id -> {
        if ("DROP".equals(id)) {
            ids.remove(id); // interferes with stream source
        }
        return true;
    })
    .toList();
```

There is no guarantee the bug will be clearly caught; the root problem is code relying on **mutating the source while the pipeline uses that source**.

**Correct:**

```java
List<String> result = ids.stream()
    .filter(id -> !"DROP".equals(id))
    .toList();
```

If the intent is to delete from `ids`, finish traversal first or call `ids.removeIf(...)` in a separate phase.

### 9.2. Side Effects in `peek` Are Not Output Design

```java
List<String> accepted = new ArrayList<>();

// WRONG, especially dangerous with parallelStream:
source.parallelStream()
    .filter(this::isValid)
    .peek(accepted::add)
    .count();
```

Problems:

- `ArrayList.add` is unsafe when called concurrently by multiple threads.
- `peek` is meant for observation/debugging and **should not** govern pipeline correctness.
- Certain stream optimizations can cause intermediate operations not to execute the way you assume (e.g., counting on sized sources without cardinality-changing ops).
- Side-effect order and execution schedules can vary.

**Correct:**

```java
List<String> accepted = source.parallelStream()
    .filter(this::isValid)
    .toList();
```

The framework takes responsibility for constructing/combining the terminal result. If aggregation is needed, use `collect`/`reduce` with compliant accumulators/combiners rather than appending into a shared `ArrayList` from each thread.

### 9.3. Mutable Counter Variables Inside Lambdas

```java
// UNSAFE with parallel stream:
int[] counter = {0};
source.parallelStream().forEach(x -> counter[0]++);
```

`counter[0]++` consists of read, increment, and write—**not an atomic update**. Even with `AtomicInteger`, continuous side effects hinder reproducibility, cause contention, and do not solve grain, dedup, or join issues.

**Correct for counting elements:**

```java
long count = source.parallelStream()
    .filter(this::isValid)
    .count();
```

**Correct for grouping:**

```java
Map<String, Long> byRegion =
    source.parallelStream()
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
            this::regionOf,
            Collectors.counting()
        ));
```

With parallel aggregation, you must verify that accumulators/combiners preserve business meaning. For instance, `AVG` must combine `(sum,count)`, never average per-partition averages when record counts differ.

### 9.4. `Stream.toList()` in Java 17

`Stream.toList()` (since Java 16) returns a `List` **unmodifiable** via `add/remove/set`. This helps lock stage results after transformation.

```java
List<String> normalized = raw.stream()
    .map(String::strip)
    .toList();

// normalized.add("E03"); // UnsupportedOperationException
List<String> working = new ArrayList<>(normalized);
working.removeIf(String::isBlank);
```

Conversely, never assume `Collectors.toList()` always returns a mutable `ArrayList`: the API does not guarantee concrete list type, mutability, or thread safety. When an explicitly mutable list is needed, use:

```java
List<String> working = raw.stream()
    .map(String::strip)
    .collect(Collectors.toCollection(ArrayList::new));
```

### 9.5. Java Stream Differs from Streaming Event-Processing Systems

`java.util.stream.Stream` is an API for processing an in-JVM element source, usually finite. It **lacks built-in** checkpoints, broker offsets, event-time watermarks, distributed state, or retry/ack mechanisms.

A continuous stream-processing system may use Java Collections **inside operators**, yet must still manage (either itself or via the engine):

- Snapshot/keyed state.
- Ordering and event time.
- Checkpoints, source progress, and sink commits.
- Idempotency on replay.
- Backpressure and worker state on failover.

Thus the rule “do not modify a collection while a stream traverses it” is only **one part** of pipeline correctness, not the entirety of streaming guarantees.

## 10. Concurrent Collections: No CME Still Permits Inconsistent Reads

### 10.1. `Collections.synchronizedList` and Iteration

`Collections.synchronizedList` provides a synchronized wrapper for supported operations. However, **iterating via iterator still requires external synchronization** on the wrapper's monitor:

```java
List<String> shared = Collections.synchronizedList(
    new ArrayList<>()
);

shared.add("E01");
shared.add("E02");

synchronized (shared) {
    for (String id : shared) {
        process(id);
    }
}
```

Precondition: every writer must use the **exact same wrapper/synchronization protocol**, never modifying the backing list through a raw reference. Holding a lock across a slow network call creates bottlenecks; if holding the lock during processing is unnecessary, **take a brief snapshot**:

```java
List<String> snapshot;
synchronized (shared) {
    snapshot = List.copyOf(shared);
}
snapshot.forEach(this::process);
```

`process` in both snippets is an illustrative business method. The snapshot does not reflect elements added after copying; that is **intentional** and must fit stage semantics. For mutable elements, deep-copy or use immutable data.

### 10.2. `ConcurrentHashMap` and Weakly Consistent Iterators

`ConcurrentHashMap` supports concurrent access per its contract. View iterators are typically **weakly consistent**, not fail-fast.

```java
ConcurrentHashMap<String, Long> counts =
    new ConcurrentHashMap<>();
counts.put("Bắc", 10L);

for (Map.Entry<String, Long> e : counts.entrySet()) {
    // Another thread may be putting/removing.
    // No guarantee this is a whole-map atomic snapshot.
    observe(e);
}
```

`observe` is an illustrative function.

What **must not be inferred**:

- No `ConcurrentModificationException` ≠ consistent snapshot.
- An iterator may observe **a subset** of ongoing updates, not necessarily all of them or in business chronological order.
- Aggregating `counts.values().stream().mapToLong(...).sum()` while writers update may not correspond to **a single logical point in time** across the entire map.
- A concurrent map does not inherently provide exactly-once semantics, cross-key transactions, event-time ordering, or durable idempotency.

To produce reconcilable reports, you need **snapshot/checkpoint boundaries**, locks/publication protocols, or versioned state models—not merely swapping `HashMap` for `ConcurrentHashMap`.

### 10.3. Using Atomic Updates at the Right Grain

A sound way to accumulate per-key counts in a concurrent map:

```java
ConcurrentHashMap<String, Long> eventCounts =
    new ConcurrentHashMap<>();

eventCounts.merge("Bắc", 1L, Long::sum);
```

`merge` updates a **single key** without an unsynchronized manual read-then-write. However:

- A redelivered event can still `merge` twice without **eventId deduplication**.
- Two group keys that must change atomically together (such as a region-transfer retraction) are not solved by two separate `merge` calls.
- The remapping function must obey the concurrent map's contract, avoiding recursive/dependent updates to the same map to prevent errors or deadlocks/contention.
- In-RAM state is not durable across restarts.

### 10.4. `CopyOnWriteArrayList`: Snapshot Iterators

`CopyOnWriteArrayList` creates a fresh copy of its backing array on certain mutating operations; iterators work on a **snapshot at the time the iterator was created**.

```java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>(List.of("A", "B"));

Iterator<String> it = listeners.iterator();
listeners.add("C");

List<String> observed = new ArrayList<>();
it.forEachRemaining(observed::add);

System.out.println(observed); // [A, B]
System.out.println(listeners); // [A, B, C]
```

Ordinary CME does not occur on snapshot iterators, yet:

- The old iterator **does not** see the newly added C.
- `Iterator.remove()` on a `CopyOnWriteArrayList` iterator is **unsupported**.
- Copy overhead makes this structure fit **read-heavy, write-rare** scenarios like config/listener lists; it is unsuitable for continuously updating millions of events or window state.

### 10.5. When a Consistent Multi-Key Snapshot Is Required

Copying a `ConcurrentHashMap` into `new HashMap<>(...)` while writers are still updating **does not turn the result into a point-in-time linearizable snapshot**. When reports must ensure all groups/counts/sums reflect the same cut, use one of:

- A lock or read/write lock guarding **all related invariants**, copying quickly and releasing the lock.
- Double-buffering with an **atomic swap** of immutable state.
- Consistent checkpointing from a streaming engine's state backend.
- Database transactions with suitable isolation.
- Versioned snapshots/MVCC publishing a generation after reconciliation.

Choose based on latency/throughput, business semantics, and scalability; no single Java collection solves distributed consistency automatically.

## 11. Traversing Multiple Related Collections: Problems Larger Than CME

### 11.1. Reference Joins When Data Changes Mid-Flight

Suppose enriching payment events:

```java
Map<String, String> customerRegion = new HashMap<>();
customerRegion.put("C01", "Bắc");
customerRegion.put("C02", "Nam");
```

If another stage changes `C01 → "Nam"` while the batch runs, half the batch uses the old reference and half uses the new one. No CME is needed for a bug: `HashMap.put` replacing an existing key's value does not alter structure, yet join results become **inconsistent**.

Solutions:

- Use an **immutable reference snapshot** for the whole batch/generation.
- For time-varying data, use a **temporal join** over validity `[validFrom,validTo)` or contracted reference versions.
- When updating reference snapshots, build/publish a new generation or apply corrections with lineage.
- Never assign a default region to mask missing lookup data.

### 11.2. Dedup State When Inputs Contain Updates

`Set<String> seenIds` detects eventIds already seen in RAM, yet:

- If the same eventId appears across two partitions, global deduplication in the proper scope is required.
- If the same ID arrives with a different payload, you must detect **CONFLICT**, not drop silently.
- Under parallel execution, `HashSet.add` is unsafe when called concurrently by multiple threads.
- If streaming replays after a crash, in-RAM `seenIds` can be lost; checkpoints/unique constraints/idempotency are required.
- If key TTL is shorter than the replay window, older events can be double-counted.
- If records are updates to the same `orderId`, distinct eventIds **do not** solve selecting the business version and retracting prior contributions.

A concurrent set can make a single `add` atomic within a JVM, yet does not prove source, output, and checkpoints achieve exactly-once.

### 11.3. Aggregating While Mutating the Same `Map` Being Traversed

Wrong direction:

```java
for (Map.Entry<GroupKey, Totals> e : totals.entrySet()) {
    // May create a new key while traversing totals itself.
    totals.put(computeNewKey(e.getKey()), e.getValue());
}
```

If a new key is inserted, the map iterator can fail-fast. Even if only existing keys are overwritten, calculations can become non-deterministic as values shift mid-pass. Separate into two stages:

```java
Map<GroupKey, Totals> next = new HashMap<>();
for (Map.Entry<GroupKey, Totals> e : totals.entrySet()) {
    GroupKey key = computeNewKey(e.getKey());
    next.merge(key, e.getValue(), Totals::merge);
}
// Verify and swap the whole state after traversal completes.
```

`GroupKey`, `Totals`, and `computeNewKey` are illustrative types/functions. If new groups can converge, `merge` needs the right associative combination; for money, avoid `double` when exactness is required.

### 11.4. Shared Queues/Buffers Are Not Arbitrary Lists

In multi-threaded streaming workers, for producer→consumer flows, use the proper abstraction such as `BlockingQueue` with capacity, backpressure, cancellation, and ack policies. Repeatedly iterating and removing by index from a shared `ArrayList` easily causes races and O(n) element shifting.

**A thread-safe queue also does not guarantee consistent source ACK and sink commit**; that is a separate data-layer contract.

## 12. Java 17 Program: Processing a Pipeline Without Interfering with Source Collections

The program below is standalone using standard Java 17. It covers:

1. Demonstrating safe update patterns for mutable collections: `Iterator.remove`, `removeIf`, `ListIterator.set/add`, and `Map.Entry.setValue`.
2. Declaring the source with `List.of` so **raw events cannot be accidentally deleted**.
3. Using the `Stream API` to parse/normalize and classify errors **without modifying source**.
4. Using `LinkedHashMap` for global deduplication by eventId **while iterating a different list**, avoiding mutation of the traversed collection.
5. Using `filter(...).toList()` and an immutable `Map.of` reference snapshot to keep stage outputs distinct.
6. Grouping `(businessDate,region)` from event time using `ZoneId.of("Asia/Ho_Chi_Minh")` and exact `BigDecimal` addition.
7. Reconciling all branches and verifying both filtering paths (stream and `removeIf` on a copy) produce the same set.

### 12.1. Sample Dataset

All timestamps below are **UTC**; business dates use `Asia/Ho_Chi_Minh` (UTC+7 in these sample timestamps). The source has 12 rows:

| Event | Customer | Status | Amount (VND) | Event time UTC | Result |
|---|---|---|---:|---|---|
| E01 | C01 | PAID | 100000 | 01/11 09:00 | Bắc, 01/11 |
| E02 | C02 | PAID | 80000 | 01/11 09:01 | Nam, 01/11 |
| E03 | C01 | CANCELLED | 40000 | 01/11 09:03 | FILTERED |
| E04 | C02 | PAID | `"bad"` | 01/11 09:04 | INVALID |
| E05 | C01 | PAID | 50000 | 01/11 18:00 | Bắc, 02/11 |
| E06 | C02 | PAID | 70000 | 01/11 18:15 | Nam, 02/11 |
| `" e02 "` | C02 | `" paid "` | 80000 | 01/11 09:01 | DUPLICATE E02 |
| E07 | C99 | PAID | 20000 | 01/11 09:02 | UNMATCHED |
| E08 | C01 | PAID | 30000 | 02/11 04:00 | Bắc, 02/11 |
| E09 | C02 | PAID | 60000 | 01/11 20:00 | Nam, 02/11 |
| E10 | C01 | PAID | 20000 | 01/11 10:00 | Bắc, 01/11 |
| E11 | C02 | PAID | 90000 | 02/11 05:00 | Nam, 02/11 |

After normalization, the dataset must yield **11 parsed valid, 1 invalid, 1 duplicate, 10 unique, 1 filtered, 9 paid, 1 unmatched, 8 included**. The report has four groups and total revenue **500,000 VND**.

### 12.2. Standalone Java 17 Code

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class SafeCollectionIterationDemo {
    record RawEvent(
        String eventId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String customerId, String status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Event event) implements ParseResult {}
    record Bad(String eventId, String reason)
        implements ParseResult {}

    record Included(Event event, String region) {}
    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final Map<String, String> REGIONS = Map.of(
        "C01", "Bắc", "C02", "Nam"
    );

    static String normalize(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) {
            return new Bad("?", "NULL_ROW");
        }
        String id = normalize(raw.eventId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id.isBlank()) {
            return new Bad("?", "MISSING_EVENT_ID");
        }
        if (customer.isBlank()) {
            return new Bad(id, "MISSING_CUSTOMER");
        }
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip()
        );
        if (amount.signum() <= 0) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank()) {
            return new Bad(id, "MISSING_TIME");
        }
        try {
            Instant time = OffsetDateTime.parse(
                raw.occurredAtText().strip()
            ).toInstant();
            return new Good(
                new Event(id, customer, status, amount, time)
            );
        } catch (DateTimeParseException ex) {
            return new Bad(
                id, "INVALID_OR_MISSING_OFFSET"
            );
        }
    }

    static RawEvent raw(
        String id, String customer, String status,
        String amount, String time
    ) {
        return new RawEvent(
            id, customer, status, amount, time
        );
    }

    static void demonstrateSafeMutation() {
        List<String> viaIterator = new ArrayList<>(
            List.of("E01", "DROP", "E02", "DROP", "E03")
        );
        Iterator<String> it = viaIterator.iterator();
        while (it.hasNext()) {
            if ("DROP".equals(it.next())) {
                it.remove();
            }
        }
        System.out.println(
            "iteratorRemoved=" + viaIterator
        );

        List<String> viaRemoveIf = new ArrayList<>(
            List.of("E01", "DROP", "E02", "DROP", "E03")
        );
        viaRemoveIf.removeIf("DROP"::equals);
        System.out.println(
            "removeIf=" + viaRemoveIf
        );

        List<String> stages = new ArrayList<>(
            List.of("parse", "join")
        );
        ListIterator<String> edit = stages.listIterator();
        while (edit.hasNext()) {
            String stage = edit.next();
            if ("parse".equals(stage)) {
                edit.set("normalize");
                edit.add("validate");
            }
        }
        System.out.println(
            "listIterator=" + stages
        );

        Map<String, Integer> quota = new LinkedHashMap<>();
        quota.put("P0", 1);
        quota.put("P1", 2);
        for (Map.Entry<String, Integer> entry
                : quota.entrySet()) {
            entry.setValue(entry.getValue() * 10);
        }
        System.out.println("mapValues=" + quota);
    }

    public static void main(String[] args) {
        demonstrateSafeMutation();

        // Source is an unmodifiable list. Retain raw for audit.
        List<RawEvent> source = List.of(
            raw("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:00Z"),
            raw("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:00Z"),
            raw("E03", "C01", "CANCELLED", "40000",
                "2026-11-01T09:03:00Z"),
            raw("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            raw("E05", "C01", "PAID", "50000",
                "2026-11-01T18:00:00Z"),
            raw("E06", "C02", "PAID", "70000",
                "2026-11-01T18:15:00Z"),
            raw(" e02 ", "C02", " paid ", "80000",
                "2026-11-01T09:01:00Z"),
            raw("E07", "C99", "PAID", "20000",
                "2026-11-01T09:02:00Z"),
            raw("E08", "C01", "PAID", "30000",
                "2026-11-02T04:00:00Z"),
            raw("E09", "C02", "PAID", "60000",
                "2026-11-01T20:00:00Z"),
            raw("E10", "C01", "PAID", "20000",
                "2026-11-01T10:00:00Z"),
            raw("E11", "C02", "PAID", "90000",
                "2026-11-02T05:00:00Z")
        );

        // Do not mutate source inside lambdas.
        List<ParseResult> parsed = source.stream()
            .map(SafeCollectionIterationDemo::parse)
            .toList();

        List<Bad> invalid = parsed.stream()
            .filter(p -> p instanceof Bad)
            .map(p -> (Bad) p)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(p -> p instanceof Good)
            .map(p -> ((Good) p).event())
            .toList();

        // Traverse "valid"; mutate only a separate map.
        // Do not modify the collection currently being traversed.
        Map<String, Event> uniqueById = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event previous = uniqueById.putIfAbsent(
                event.eventId(), event
            );
            if (previous == null) {
                continue;
            }
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + event.eventId()
                );
            }
            duplicates++;
        }

        List<Event> unique =
            List.copyOf(uniqueById.values());

        // Compare creating a filtered copy vs. removing from a mutable COPY.
        List<Event> paid = unique.stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        List<Event> paidInPlace = new ArrayList<>(unique);
        paidInPlace.removeIf(
            e -> !"PAID".equals(e.status())
        );
        boolean filterEquivalent =
            paid.equals(paidInPlace);

        List<Event> unmatched = paid.stream()
            .filter(e -> !REGIONS.containsKey(
                e.customerId()
            ))
            .toList();

        List<Included> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    REGIONS.get(e.customerId())
                )
                .map(region -> new Included(e, region))
                .stream()
            )
            .toList();

        // Data being grouped is not modified inside the stream.
        Map<GroupKey, Totals> report =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    e.event().occurredAt()
                        .atZone(BUSINESS_ZONE).toLocalDate(),
                    e.region()
                ),
                e -> new Totals(
                    1L, e.event().amountVnd()
                ),
                Totals::merge,
                () -> new TreeMap<>(
                    Comparator.comparing(
                        GroupKey::businessDate
                    ).thenComparing(GroupKey::region)
                )
            ));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        int filtered = unique.size() - paid.size();
        System.out.printf(
            "sourceRows=%d valid=%d invalid=%d " +
            "duplicates=%d unique=%d filtered=%d " +
            "paid=%d unmatched=%d included=%d " +
            "groups=%d%n",
            source.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), filtered,
            paid.size(), unmatched.size(),
            included.size(), report.size()
        );
        System.out.println(
            "filterEquivalent=" + filterEquivalent
        );

        report.forEach((key, total) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.businessDate(), key.region(),
                total.count(),
                total.revenue().toPlainString()
            )
        );
        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString()
        );
        invalid.forEach(b ->
            System.out.println(
                "REJECT " + b.eventId() + " " + b.reason()
            )
        );
        unmatched.forEach(e ->
            System.out.println(
                "UNMATCHED " + e.eventId()
            )
        );

        // Reconcile stage boundaries and monetary amounts.
        if (!filterEquivalent
                || source.size() != valid.size()
                    + invalid.size()
                || valid.size() != duplicates
                    + unique.size()
                || unique.size() != filtered
                    + paid.size()
                || paid.size() != unmatched.size()
                    + included.size()
                || reportCount != included.size()
                || revenue.compareTo(
                    new BigDecimal("500000")
                ) != 0
                || report.size() != 4) {
            throw new AssertionError(
                "RECONCILIATION_FAILED"
            );
        }
    }
}
```

### 12.3. Expected Output

```text
iteratorRemoved=[E01, E02, E03]
removeIf=[E01, E02, E03]
listIterator=[normalize, validate, join]
mapValues={P0=10, P1=20}
sourceRows=12 valid=11 invalid=1 duplicates=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
filterEquivalent=true
2026-11-01 | Bắc | count=2 | revenue=120000
2026-11-01 | Nam | count=1 | revenue=80000
2026-11-02 | Bắc | count=2 | revenue=80000
2026-11-02 | Nam | count=3 | revenue=220000
reportCount=8 reportRevenue=500000
REJECT E04 INVALID_AMOUNT
UNMATCHED E07
```

### 12.4. Walkthrough of Source and Results

**Stage 1 — Raw and parse**

```text
sourceRows = 12
valid = 11
invalid = 1: E04 has amount="bad"
```

`source` keeps all **12 rows**, including the invalid E04, enabling traceability or rerun. `parsed` and subsequent stage lists are new outputs without deleting source data.

**Stage 2 — Dedup and filter**

```text
valid = 11
duplicates = 1 (second E02 with identical payload after normalization)
unique = 10
filtered = 1 (E03 CANCELLED)
paid = 9
```

`uniqueById` is updated while traversing **the `valid` list**, not while traversing `uniqueById.entrySet()`. Therefore `putIfAbsent` inside that loop is not a bug of mutating the collection currently being traversed.

**Stage 3 — Join and missing-reference classification**

```text
paid = 9
unmatched = 1: E07 / customer C99
included = 8
```

The reference snapshot `REGIONS` is an immutable `Map.of`. No other thread changes C01's region between grouping E01 and E10. When a customer is missing, the program places it in a separate `unmatched` bucket rather than assigning a default region.

**Stage 4 — Grouping by business date**

```text
2026-11-01 Bắc:
  E01 100000 + E10 20000 = 120000 (2)

2026-11-01 Nam:
  E02 80000 = 80000 (1)

2026-11-02 Bắc:
  E05 50000 + E08 30000 = 80000 (2)

2026-11-02 Nam:
  E06 70000 + E09 60000 + E11 90000
  = 220000 (3)

SUM(count) = 2 + 1 + 2 + 3 = 8
SUM(revenue) = 120000 + 80000 + 80000 + 220000
             = 500000 VND
```

E05 at `2026-11-01T18:00:00Z` corresponds to 01:00 on 02/11 in `Asia/Ho_Chi_Minh`, so it belongs to **02/11**, not 01/11. Business time differs from worker execution time and system default time zones.

### 12.5. Why Did the Example Deliberately Avoid `parallelStream` for the Whole Pipeline?

- The dataset has only 12 rows; `parallelStream` offers no clear performance benefit.
- The program needs to illustrate classification, deduplication, and reconciliation in an easily verifiable logical order.
- `LinkedHashMap` in the dedup loop is **single-thread-local** mutable state, which cannot be shared across workers if converted to a parallel stream without changing the design.
- When processing multiple partitions in parallel, you need partial-state combination and **global** deduplication before summing money; you cannot simply change `valid.stream()` to `valid.parallelStream()` and have lambdas mutate a shared map.

### 12.6. Program Limitations

1. Both source and results reside in RAM; the program has **no** persistence, broker, checkpoints, or real transactional sink.
2. `List.of` only holds immutable record references; records holding `BigDecimal` and `Instant` are appropriate immutable types here. With mutable elements, an unmodifiable list **does not guarantee deep immutability**.
3. Deduplication by eventId is single-JVM. With multi-partition/cluster sources, you must enforce **global key ownership** or use a recoverable state store/unique constraint.
4. Same ID with different payload triggers `CONFLICTING_EVENT_ID`; it does not arbitrarily pick the latest without a business version contract.
5. `CANCELLED` is a filtered event in this PAID KPI example, not a refund/retraction of a previously settled payment.
6. `REGIONS` is fixed in one snapshot; real systems may require temporal joins or versioned references.
7. `TreeMap` serves only to provide reproducible print order. It does not change grouping correctness, yet avoids relying on unguaranteed `HashMap` order.
8. The `Iterator.remove`, `ListIterator`, and `Map.Entry.setValue` snippets operate on mutable collections **owned by the code itself**. They cannot be applied to arbitrary immutable/concurrent sources.
9. Never use `try/catch ConcurrentModificationException` to “recover” a loop; design interference out from the start.
10. This is a STEP 4 illustrative example; it has not undergone compilation, benchmarking, or academic QA per STEP 6 procedures.

## 13. From Java Collections to Batch, Micro-Batch, and Streaming

### 13.1. Batch: Avoid Mutating a Manifest List While Traversing It

A batch job has a manifest of files/partitions:

```text
manifest = [P0, P1, P2, P3]
```

If a worker finishes P1 and calls `manifest.remove("P1")` inside the manifest loop, the program risks both fail-fast iterators and losing the list of **inputs that must complete** for reconciliation.

Better design:

- An immutable input manifest per run/snapshot.
- A separate progress table: `partitionId → STAGED/ACCEPTED/FAILED`.
- Each attempt writes its own partial into staging.
- The coordinator accepts only one winner per logical partition.
- Publish when `acceptedPartitions == manifestPartitions` and reconciliation passes.

Do not delete partitions from the manifest to mark completion. **“Remaining work list”** can be a derived collection; **“source scope to cover”** should remain immutable.

### 13.2. Micro-Batch: Stages Need Explicit State and Checkpoints

Micro-batching can use Lists/Maps for a bounded batch, yet state persists across batches:

```text
batch 1: add E01 to dedup state
checkpoint not committed
crash
batch 1 replay: E01 reappears
```

Even if every Java loop is valid, results can still be double-counted unless state and source position are checkpointed/committed consistently. Separate clearly:

- **Collection traversal safety:** traversal is free from interference.
- **Processing state safety:** dedup/aggregate updates behave properly on replay.
- **Publication safety:** idempotent or transactional sinks do not double-add duplicates.
- **Recovery safety:** checkpoints align with offsets and result versions.

### 13.3. Streaming: Collections in a State Backend Have Different Lifecycles from Local Lists

A keyed aggregation operator may hold:

```text
seenEventIds
orderId → latestVersion
(window,region) → (sum,count)
timers + watermark
sourcePosition
```

If a worker iterates an open window map to emit output while simultaneously deleting TTL-expired state, it can make the iterator unsafe or **drop unpublished groups**. Instead use:

- Snapshotting the list of due keys, then committing/evicting per protocol.
- Engine timer/event-time state APIs rather than rotating an unsynchronized HashMap manually.
- Version/mutationIds for proper updates/retractions.
- Consistent checkpoints on failover.
- Event-time-based lateness/state TTL rules, not merely when a collection happens to be scanned.

**A watermark is not an iterator cursor.** A watermark represents event-time progression per engine policy, whereas an iterator cursor is merely a traversal position in a JVM data structure.

### 13.4. Distributed: A Local Collection Does Not Become Cluster-Wide State

A `ConcurrentHashMap` on Worker A does not automatically know Worker B already received eventId E02. Upon repartitioning/rescaling:

- Route by eventId or key ownership.
- Transfer/restore state from checkpoints.
- Fence old writers that lost ownership.
- Deduplicate across partitions if the same eventId arrives from multiple sources.
- Accept only one result per logical task across retries/speculation.
- Merge partials with valid associative operations and consistent output generations.

“Deleting from a list while iterating it” and “double-counting on node crash” are bugs at different layers, yet both corrupt reports. Protect against **both**.

## 14. Verification When Mutating Collections

### 14.1. JVM-Level Checks

| Scenario | Execution | What to Verify |
|---|---|---|
| Removing in `for-each` via `list.remove` | Controlled illustrative test | Broken design; never rely on an exception definitely throwing |
| Using `Iterator.remove` | Remove 2 `DROP` elements | Retains exact E01/E02/E03 |
| `Iterator.remove` before `next` | Out-of-order call | May receive `IllegalStateException` per contract |
| Removing twice per `next` | `it.remove(); it.remove();` | Invalid |
| `removeIf` on mutable list | Exclude elements by predicate | Same result as pure filter |
| `ListIterator.set/add` | Replace parse, add validate | Stable order [normalize, validate, join] |
| `Map.Entry.setValue` on mutable map | Multiply quota by 10 | Key set unchanged |
| `Map.remove` while traversing `entrySet` | Anti-pattern to keep out of production | Do not rely on CME as the sole test |
| `subList` and parent mutation | Structural modification of parent | Do not treat view as snapshot |
| `Stream.toList()` | Attempt `add/remove` | Output list is unmodifiable |
| `List.copyOf` | Copy from mutable source | Does not reflect post-copy structural edits to source |
| `CopyOnWriteArrayList` | Add after creating iterator | Old iterator does not see new element |
| Concurrent update | Multiple writers/readers on `HashMap` | Reject unsynchronized design |
| `ConcurrentHashMap` | Writer changes keys while reader iterates | No CME does not mean consistent snapshot |
| Stream side effect | Writing shared `ArrayList` in `parallelStream` | Replace with collector/immutable output |
| Stream stateful behavior | Shared counter inside `map/filter` | Result must not depend on thread schedule |

**Never use “must throw ConcurrentModificationException” as sole proof.** The API allows best-effort detection; proper tests verify **results, invariants, snapshots, synchronization protocols, and reproducibility**.

### 14.2. Data Pipeline Reconciliation

For the demo:

```text
sourceRows = valid + invalid
12         = 11 + 1

valid = duplicates + unique
11    = 1 + 10

unique = filtered + paid
10     = 1 + 9

paid = unmatched + included
9    = 1 + 8

SUM(report.count) = included = 8

SUM(report.revenue)
  = 120000 + 80000 + 80000 + 220000
  = 500000 VND
```

Branches are **mutually exclusive** along pipeline order. Never record one event as both `INVALID` and `FILTERED` and count both as distinct events.

### 14.3. Verifying the Source Was Not Mutated

When preserving an immutable raw snapshot is required, include tests verifying:

- Source size before and after the pipeline is identical.
- Content by `(eventId, payload, sourcePosition)` is unchanged.
- Invalid/filtered/unmatched rows carry full reasons.
- No method accepts an external mutable `List` and unexpectedly removes elements.
- Group results are independent of input order unless the contract defines tie-breaking.
- Replaying an eventId does not inflate contributions after properly scoped deduplication.

You can hash/canonicalize the source to compare, yet you must use the real **input snapshot/version**; two runs over the same truncated source can still produce matching hashes of what was read.

### 14.4. Concurrency and Load Testing

If collections are shared across threads, test:

- Producer faster than consumer, full queues, and backpressure.
- Abnormally slow workers and cancellation.
- Lock contention, deadlocks, and long critical sections.
- Concurrent structural modifications during active readers.
- Snapshots captured at the authoritative cut point.
- Concurrent multi-key updates and cross-key atomicity requirements.
- Retries after timeouts or uncertain commits.
- State rebalancing, checkpoints, and stale writers.
- Zero dropped events, zero double-counts, and adherence to memory/quota bounds.

Concurrency testing is not merely “ran 1,000 times with no CME.” Use invariants, stress tests, contention/latency measurements, race analyzers, and verified protection protocols.

## 15. Choosing an Approach Based on Requirements

| Requirement | Tool / Approach | Caveat |
|---|---|---|
| Remove elements from mutable list mid-loop | `Iterator.remove()` | Once per `next`, not thread-safe |
| Remove by predicate on mutable collection | `removeIf(...)` | Predicate must not mutate the same source |
| Replace/insert in list with control | `ListIterator.set/add/remove` | Follows cursor state and list support |
| Replace entry value in mutable map | `Map.Entry.setValue` | Do not add/remove keys; avoid uncoordinated concurrent updates |
| Filter while preserving raw input | `stream().filter(...).toList()` | New output, source intact |
| Normalize each row into a new row | `map(...).toList()` | Prefer immutable records |
| One input producing multiple outputs | `flatMap(...)` | Guard grain/fan-out |
| Snapshot list/map structure before processing | `List.copyOf`, copy map/set | Shallow; requires lock/trustworthy cut |
| Shared list with locking | `Collections.synchronizedList` + synchronized traversal | Writers must use the same wrapper/monitor |
| Shared map with per-key updates | `ConcurrentHashMap.merge/compute` | Does not guarantee multi-key snapshots |
| Read-heavy, write-rare listener list | `CopyOnWriteArrayList` | Snapshot iterator, high write copy cost |
| Global dedup across workers | Key shuffle, keyed state/unique sink | Not just local `HashSet` |
| Cross-key consistent reporting | Checkpoints, transactions, immutable snapshots/generations | Individual concurrent collections do not suffice |
| Window/CDC/retraction state | Engine state API, versioning/idempotency | Requires watermarks, TTL, checkpoints |

## 16. Common Mistakes

1. **“`ConcurrentModificationException` happens only with two threads.”** A single thread removing directly during for-each can hit it too.
2. **“No exception means it's safe.”** Fail-fast is only best-effort.
3. **“Once using an `Iterator`, calling `list.remove` is fine.”** You must use `iterator.remove` when mutating through the iterator.
4. **“`Iterator.remove()` can be called as many times as you like.”** Only once after each valid `next`.
5. **“Every Iterator allows remove.”** Iterators over immutable/snapshot lists can reject it.
6. **“`ListIterator.add` does not affect traversal order.”** The cursor shifts; understand where the new element lands.
7. **“`Map.Entry.setValue` adds a new key.”** It replaces the value of the current key.
8. **“`keySet` is a copy of keys.”** It is normally a backed view.
9. **“`subList` is an independent list.”** It is normally backed directly by the parent list.
10. **“`List.copyOf` makes every inner object immutable.”** It is only a shallow copy.
11. **“`Stream.toList()` returns a mutable ArrayList.”** The result does not support modification.
12. **“`Collectors.toList()` guarantees returning a mutable ArrayList.”** No such guarantee exists.
13. **“Mutating source inside `filter` is fine for convenience.”** Violates non-interference.
14. **“`peek` is suitable for mandatory output writes.”** Side effects may be optimized away/skipped in some cases.
15. **“`parallelStream` allows multiple threads to add to an `ArrayList` together.”** Unsafe.
16. **“Just switching `HashMap` to `ConcurrentHashMap` yields a consistent snapshot.”** The iterator is weakly consistent.
17. **“`ConcurrentHashMap.merge` solves exactly-once.”** It neither deduplicates events nor commits source/sink.
18. **“With `synchronizedList`, for-each needs no synchronized block.”** Traversal normally requires manual locking.
19. **“`CopyOnWriteArrayList` exposes new elements to an existing iterator.”** Its iterator is a snapshot.
20. **“Copying a `ConcurrentHashMap` while writers run is a transactional snapshot.”** No such guarantee exists.
21. **“Changing a Map value does not affect join logic.”** References can shift mid-batch.
22. **“Mutating a key inside a HashSet is harmless.”** Can break `hashCode/equals`.
23. **“Deleting invalid rows from the raw source is enough error handling.”** Loses lineage and reconciliation capability.
24. **“Using iterators properly makes distributed processing right.”** You still need checkpoints, idempotency, and output commits.
25. **“Every expired window state can be evicted immediately.”** Must consider allowed lateness, corrections, and source replays.
26. **“Matching totals prove there were no traversal bugs.”** Dates/regions may be wrong, or dropped and double-counted items may cancel out.
27. **“Non-structural mutation is consistently visible to all threads.”** Data races and visibility issues still apply.
28. **“`removeIf` on an immutable source acts like filter.”** To get a new result, use filter/copy.
29. **“Removing finished partitions from the manifest marks completion.”** Breaks audit scope; track progress separately.
30. **“Catch CME and retry endlessly.”** Masks races without restoring state to a consistent point.

## 17. Practice Exercises

1. Why can `for-each` + `list.remove(x)` fail even when the program runs on a single thread?
2. Distinguish **structural modification**, replacing an element via `set`, and mutating an object field; which does `ArrayList` fail-fast track?
3. Rewrite a `for-each` loop removing `CANCELLED` statuses using `Iterator.remove` and `removeIf`.
4. If `iterator.remove` is called before `next`, how does the iterator contract react?
5. Why should `ConcurrentModificationException` not be used as a test condition for “race-free”?
6. Use `ListIterator.set` and `add` to transform `[parse,join]` into `[normalize,validate,join]`.
7. Can `ListIterator.add` be used on `List.of(...)`? Why or why not?
8. While traversing `HashMap.entrySet()`, replace values of current keys without adding/removing keys.
9. Why is `map.remove(key)` inside `for (Entry e : map.entrySet())` a risky design?
10. Distinguish `List.copyOf(list)` from `Collections.unmodifiableList(list)` when the original list continues changing.
11. After creating `subList(1,3)`, if the parent deletes an element outside the view, what consequences can occur?
12. How do `Stream.toList()` and `Collectors.toCollection(ArrayList::new)` differ regarding mutability of the result?
13. Why does modifying source inside `filter` violate non-interference even in a sequential stream?
14. If `parallelStream().forEach(sharedArrayList::add)` runs, which invariants can break?
15. Which terminal operation computes a stream's `count` instead of incrementing a shared mutable variable?
16. Why can group count reports still be inconsistent even when `ConcurrentHashMap` throws no CME?
17. Using `Collections.synchronizedList`, how must locks be held during traversal? When should a brief snapshot be taken?
18. Why is `CopyOnWriteArrayList` good for listener lists yet poor for continuously changing state?
19. In the demo, why is updating `uniqueById` while iterating `valid` permitted even though both are collections?
20. Recompute the branches `12 source → 11 valid → 10 unique → 9 paid → 8 included`.
21. From the UTC timestamps, determine the `Asia/Ho_Chi_Minh` dates of E05 and E09.
22. Recompute revenue for the four groups: 01/11 Bắc, 01/11 Nam, 02/11 Bắc, and 02/11 Nam.
23. If you traverse `Map<GroupKey,Totals>` and insert new groups directly into the map, what risk occurs? Write a solution using a new map.
24. If reference `C01→region` changes mid-run, why can the pipeline produce wrong results without throwing CME?
25. One E02 arrives in two partitions. Does each worker's local `HashSet` ensure global deduplication?
26. Streaming state recorded E01, yet the source offset rolled back. Why does simply using a concurrent collection fail to stop E01 from being summed twice?
27. Design a pure functional normalization stage from `List<RawEvent>` to `List<NormalizedEvent>` with a separate error branch.
28. How long must dedup ID retention be if the system allows 30-day replays while state TTL is only seven days?
29. When publishing a report from concurrent state, how do you verify all groups belong to the same checkpoint or generation?
30. Write a test verifying the raw snapshot does not change before/after filtering/aggregation.
31. If a source uses a `record` whose field holds `List<MutableItem>`, why does the record not provide deep immutability?
32. In parallel aggregation by `(day,region)`, why is an associative partial merge required along with sufficient state for AVG?
33. A concurrent map holds two values while each worker moves 100 from group A to B. How do you ensure readers never see a temporary change in total money if the contract requires a consistent snapshot?
34. Once a partition completes, should it be removed from the manifest or tracked in a separate progress table? Explain source reconciliation.
35. Propose a production checklist covering iteration safety, thread ownership, snapshot/reference versioning, dedup, checkpoints, sink idempotency, and report reconciliation.

**Takeaway:** **Limits of modifying a collection during traversal** go beyond “avoiding `ConcurrentModificationException`.” For standard mutable collections, additions/removals must go through an **appropriate iterator**, `removeIf`, or a separate phase; to preserve raw inputs, use **`filter/map/flatMap` producing new outputs** instead of mutating sources. With the Stream API, keep behavioral parameters **non-interfering/stateless**; across multiple threads, use locks, immutable snapshots, concurrent collections, or checkpoints within proper scope rather than relying on the absence of exceptions. In **DATA_PROCESSING**, safe traversal alone is not enough: for normalization, filtering, joining, deduplication, and aggregation to hold across batch/streaming/distributed execution, maintain **source lineage, consistent state/offsets, idempotency, and per-group reconciliation before publication**.
