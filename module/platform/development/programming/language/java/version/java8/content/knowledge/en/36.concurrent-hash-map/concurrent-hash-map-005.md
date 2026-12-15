# ConcurrentHashMap.mappingCount and Size Observation Limits

## 1. Objective: counting mappings in a map with concurrent updaters

`java.util.concurrent.ConcurrentHashMap<K,V>` is used when multiple threads read and modify a key–value mapping table concurrently. A seemingly simple question often arises in applications: **"How many elements does the map currently contain?"**

There are two directly related methods:

```java
int countAsInt = map.size();
long countAsLong = map.mappingCount();
```

Both methods reflect the **number of key–value mappings** in `ConcurrentHashMap`, differing in the integer range returned. More importantly, while threads are adding or removing entries, this is **not a consistent snapshot** of the entire map to use as a condition gating another change.

This lesson focuses specifically on **"mappingCount and size observation limits"** under the **"ConcurrentHashMap"** topic of Java 8. These APIs and usage warnings remain valid in modern JDKs; remarks about internal data structures will be marked as **implementation details**, not turned into API contracts.

After this lesson you can:

1. Explain that `mappingCount()` returns `long` while `size()` returns `int`, and the meaning of the `Integer.MAX_VALUE` cap.
2. Understand that a **"mapping" is the number of mapped keys**, not the number of `put` calls, requests, events, or the sum of counter values.
3. Correctly interpret the Java API warning: under concurrent updates, `mappingCount` is an **estimate**; aggregate-status methods reflect transient states.
4. Distinguish a single size read from a **consistent snapshot** and an **atomic check-then-act** sequence.
5. Write a multithreaded test that reliably reproduces a quota bug using `mappingCount() < max` followed by `put`.
6. Choose how to enforce cardinality limits with coordination; use atomic per-key operations within their proper scope.
7. Use `mappingCount` properly for metrics/gauges and distinguish it from the `ConcurrentHashMap<String,LongAdder>` histogram pattern.
8. Understand why iterating `keySet`, `entrySet`, or counting via a stream while the map changes **does not automatically create an exact snapshot**.
9. Write runnable Java 17+ code and verify stdout for quiescent states, mapping count changes, quota races, barriers, and histograms.
10. Make clear decisions when a business rule **must be strictly exact**, rather than assuming a "looks right" count is enough.

## 2. Official definition of mappingCount

On `ConcurrentHashMap<K,V>`, the API provides the method:

```java
public long mappingCount()
```

Per modern Java Javadoc, it returns the number of mappings currently present; this method should be used instead of `size()` when the number of mappings **may exceed the `int` range**. **The returned value is an estimate**; the actual count may differ if insertions or deletions occur concurrently. The method has been provided since **Java 8**.

Separate the two clauses:

- **Numeric range:** `long` holds numbers larger than `int`, so it can represent larger cardinalities.
- **Observation consistency:** returning `long` **does not turn the result into an atomic snapshot**. While concurrent updates continue, the number read remains only an estimate.

These are two independent properties. A wider numeric return type **does not imply** higher point-in-time accuracy.

### 2.1. Why not just use size()?

`size()` has the signature:

```java
public int size()
```

For `ConcurrentHashMap`, the API specifies that if the map contains **more than `Integer.MAX_VALUE` mappings**, `size()` returns **`Integer.MAX_VALUE`**, i.e., `2_147_483_647`, rather than overflowing an `int` that cannot fit the true count.

This differs from `mappingCount()`, which returns `long`. However, this does not mean applications should try to allocate billions of entries: memory, indexing, and practical data structures have other limits. **You do not need to allocate billions of entries to test this specification**; just understand the API contract.

Comparison table:

| Feature | `size()` | `mappingCount()` |
| --- | --- | --- |
| Return type | `int` | `long` |
| Primary declaration | `Map.size()` and `ConcurrentHashMap` override | Method on `ConcurrentHashMap` |
| Value when total mappings exceed `Integer.MAX_VALUE` | Returns `Integer.MAX_VALUE` per `ConcurrentHashMap` spec | Can represent larger counts as `long` |
| When there are no concurrent updates | Can read the mapping count of a quiescent map | Can read the mapping count of a quiescent map |
| While threads are adding/removing | May reflect a transient state | **Estimate**; may differ from actual mappings at the desired instant |
| Guarantees a consistent whole-map snapshot? | No | No |
| Suitable as a quota check-then-put condition? | No, without coordination | No, without coordination |
| Use as an approximate monitoring gauge? | Yes, within `int` range | Yes, often more sensible when `long` is needed |

**Choosing `mappingCount` is not to "fix size() races"**—it is to use an API with an appropriate numeric range and a clear consistency caveat.

### 2.2. size() is on Map; mappingCount() is not

`Map<K,V>` and `ConcurrentMap<K,V>` declare `size()` but **do not declare `mappingCount()`**. Therefore:

```java
ConcurrentHashMap<String, Integer> concrete = new ConcurrentHashMap<>();
long n = concrete.mappingCount(); // Valid.
```

However, a variable declared as `Map<String,Integer>` or `ConcurrentMap<String,Integer>` cannot call `mappingCount()` directly at compile time, even if the runtime implementation is `ConcurrentHashMap`.

If your API truly needs `mappingCount` semantics, use the concrete type where appropriate or design a dedicated observation interface. **Do not blindly cast `(ConcurrentHashMap<?,?>)map`** without a guarantee on the implementation.

## 3. What does a "Mapping" actually count?

`ConcurrentHashMap` stores a relation of **at most one value per key at a time**. Thus:

- `put("A",10)` into a map without `A`: creates **1 mapping**.
- `put("B",20)`: adds a new key: total **2 mappings**.
- `replace("A",11)`: only updates key `A`'s value: total stays **2 mappings**.
- `put("A",12)` when `A` already exists: replaces the value, does not create a second key.
- `remove("B")`: removes `B`'s mapping: total drops to **1 mapping**.
- `putIfAbsent("A",...)` when `A` already exists: does not increase cardinality.
- `clear()` after all writers stop: empty map, count 0.

Example, when there are no other writers:

```java
ConcurrentHashMap<String,Integer> map = new ConcurrentHashMap<>();
map.put("A", 10);
map.put("B", 20);

System.out.println(map.mappingCount()); // 2

map.replace("A", 11);
System.out.println(map.mappingCount()); // Still 2.

map.remove("B");
System.out.println(map.mappingCount()); // 1.
```

In this example, all operations run sequentially on one thread with no concurrent updates, so the values are deterministic.

### 3.1. Not the count of put operations

A map where the same key receives `put` 10,000 times can still have only **1 mapping**. `mappingCount` is **not an event counter** and not the total number of update operations ever executed.

If you need to track "how many requests arrived," "how many API calls occurred," or "how many Kafka events were processed," maintain a separate **event count** mechanism; do not use map cardinality as a substitute.

### 3.2. ConcurrentHashMap forbids null keys/values

`ConcurrentHashMap` **does not allow `null` as a key or value**. Thus:

```java
ConcurrentHashMap<String,Integer> map = new ConcurrentHashMap<>();
map.put("A", null);  // NullPointerException.
```

This is an **intentionally failing snippet**, not a happy-path pattern. `get(key) == null` indicates no mapping existed for that key at read time, but does not guarantee **another thread cannot insert that mapping immediately afterward**.

If you need to distinguish "not loaded," "absent," and "error," use a structured status value rather than stuffing null into `ConcurrentHashMap`.

### 3.3. A value can itself be a counter object

With:

```java
ConcurrentHashMap<String, LongAdder> events = new ConcurrentHashMap<>();

events.computeIfAbsent("java", k -> new LongAdder()).increment();
events.computeIfAbsent("java", k -> new LongAdder()).increment();
events.computeIfAbsent("kotlin", k -> new LongAdder()).increment();
```

the map holds **2 mappings** (two keys `"java"`, `"kotlin"`) yet has counted **3 events**. `mappingCount() == 2`, while the two `LongAdder` values sum to 2+1=3 when no concurrent updates are occurring.

These are two different measurement axes:

```text
Mapping count    = number of keys currently present = 2.
java event count = events.get("java").sum()         = 2.
kotlin events    = events.get("kotlin").sum()       = 1.
Total events     = 3.
```

The `ConcurrentHashMap<String,LongAdder>` pattern is also mentioned in the Javadoc as a way to build a concurrently updatable frequency table. Note, however, that `LongAdder.sum()` **does not provide an atomic snapshot** while threads are incrementing counters; it is useful for statistics that tolerate approximate live values during updates.

## 4. ConcurrentHashMap is thread-safe, yet aggregate count is not a snapshot

A misleading statement is: "ConcurrentHashMap is thread-safe, so `mappingCount` must be the exact element count at an instant."

**Thread-safety does not imply every aggregate method is linearizable like a whole-map transaction.**

`ConcurrentHashMap` provides safety guarantees for map operations in a multithreaded environment. Per-key operations have specific guarantees; for instance, `putIfAbsent` is atomic with respect to **that key's mapping**.

However, **observing the total number of mappings in the whole map** is an aggregate status. The Javadoc notes that methods such as `size`, `isEmpty`, and `containsValue` are typically useful only when the map is **not undergoing concurrent updates**. While entries are being added or removed, they reflect transient states suitable for monitoring or estimation, **not for controlling program logic**.

### 4.1. Why can a map change right after measurement?

Imagine:

```text
Thread A                            Thread B
-----------------------------------------------------------
reads mappingCount() -> 100
                                    put("new", value)
                                    completes update
prints "Current count=100"
-----------------------------------------------------------
Map at print time may contain 101 mappings.
```

Even assuming `100` was completely exact **at the moment Thread A read it**, it is **no longer exact a moment later**. This is the **time-of-check to time-of-use (TOCTOU)** problem, independent of how `mappingCount` is implemented internally.

### 4.2. Why is it already an estimate even while counting?

In a system where many writers concurrently modify different keys, obtaining a whole-map "same instant" snapshot requires stronger coordination.

Do not design business algorithms assuming `mappingCount` shares a **common linearization point with every put/remove** or locks the whole map. The method's contract explicitly calls it an **estimate when concurrent insertions/deletions occur**; the API does not promise a fixed error bound, does not promise monotonicity if writers freely add/remove, and does not let you observe a consistent entry list alongside the count.

**Note:** A single test run might always return a "looks right" number because scheduling had little contention. That **does not invalidate** the limit described in the API. To test quota races, use deterministic ordering controls rather than hoping to trigger a nondeterministic internal mismatch.

### 4.3. Do not confuse "estimate" with "meaningless random number"

`mappingCount` is still useful for:

- Monitoring dashboards showing roughly how many live keys the map holds.
- Metrics/gauges for time-series charts.
- Estimating capacity needs, analyzing load, or detecting anomalies.
- Assertions after the application **knows for certain no concurrent mutations remain**, e.g., after awaiting all writers.

What to avoid is turning an approximate count into a gate for **access control, strict quotas, billing, or invariants that must never be violated**.

## 5. Check then update are two separate actions

A common bug when trying to cap a map at 1 mapping:

```java
if (map.mappingCount() < 1) {
    map.put(newKey, value);
}
```

This snippet is **unsafe when multiple threads concurrently add different keys**. Why? Both threads can read **0** and both be allowed to call `put`.

Diagram:

```text
Map is initially empty. Desired limit = 1.

Thread A                             Thread B
----------------------------------------------------------------
mappingCount() -> 0
                                     mappingCount() -> 0
check 0 < 1 -> true
                                     check 0 < 1 -> true
put("A", 1)
                                     put("B", 2)
----------------------------------------------------------------
Final map has 2 mappings, exceeding quota 1.
```

This can happen **even when both `mappingCount()` reads were exact at that moment**, because no mutation occurred between the two reads. The bug is that **the condition and the write are not coordinated atomically**.

### 5.1. This is not a bug specific to mappingCount

Changing it to:

```java
if (map.size() < 1) {
    map.put(newKey, value);
}
```

is equally wrong. Or:

```java
if (map.isEmpty()) {
    map.put(newKey, value);
}
```

also fails to stop two threads from both seeing empty and adding two keys. `isEmpty()` is neither a lock nor an exclusive guard over future operations.

No count read automatically makes a **subsequent write** part of a single shared transaction.

### 5.2. Atomic per key is not atomic across the whole map

`map.putIfAbsent(key,value)` ensures only one value is installed for **one specific key** under contention. However:

```java
map.putIfAbsent("A", 1);
map.putIfAbsent("B", 2);
```

touches two different keys; each operation can succeed concurrently and both can increase cardinality. You cannot enforce a **total mapping limit** merely by using `putIfAbsent` when two writers do not contend on the same key.

Similarly, `compute(key,...)` and `computeIfAbsent(key,...)` provide atomic coordination per **key** for that individual update, not a whole-map transaction around a `mappingCount` check.

## 6. Enforcing a mapping limit properly requires coordinating writers

If the system runs **inside a single JVM** and has a controlled set of write APIs, an easy-to-reason-about solution for a small cardinality quota is **routing every key-count change through a shared synchronization lock**.

Illustrative example:

```java
static boolean putIfRoom(
        ConcurrentHashMap<String, Integer> map,
        Object admissionLock,
        int max,
        String key,
        int value) {

    synchronized (admissionLock) {
        if (map.containsKey(key)) {
            map.put(key, value); // Replaces value, cardinality does not increase.
            return true;
        }

        if (map.mappingCount() >= max) {
            return false;       // Rejects adding a new key.
        }

        map.put(key, value);     // Writes under the same lock.
        return true;
    }
}
```

Conditions for this example to hold:

1. **Every operation that changes cardinality** of the map must respect the same `admissionLock` (adds, removes, `clear`, view mutations, etc.).
2. The same process/JVM holds the shared map and lock.
3. No rogue writer calls `map.put` bypassing this lock.
4. Once inside the synchronized block, compliant writers cannot concurrently alter the mapping count, giving the check and insertion a clear critical section.
5. If exact cardinality must hold **across multiple servers**, a `synchronized` lock in one JVM is insufficient; you need a centralized coordinator/transaction suited to distributed systems.

This approach can **reduce throughput** of quota-checked writes because it funnels them through a single shared lock. That is an intentional trade-off: an **exact whole-map rule** requires whole-map coordination or an admission/counter model with sufficient guarantees.

### 6.1. When should you not use a whole-map synchronized lock?

If the map experiences extremely high update rates, a shared lock can become a bottleneck. Consider:

- A **quota manager** maintaining its own state and performing atomic reservation/release alongside mutation through a unified API.
- A `Semaphore` to cap **concurrent active tasks**; note that capping concurrent tasks **is not automatically equal** to capping total stored keys.
- A sharded/partitioned design with per-partition caps and exact total computation as needed.
- Database transactions, unique constraints, and proper quota accounting when data must stay consistent across multiple JVMs.
- A single-writer/single-owner queue for mapping tables requiring strong consistency.
- A cache with built-in eviction/capacity policies from a dedicated library if the problem is truly a bounded cache.

**Do not use `LongAdder` alone as an "exact quota ticket"** under contention: `LongAdder`'s total sum is not an atomic snapshot during updates, nor is it automatically tied to map mutations.

### 6.2. How to reserve quota before commit and roll back?

A strict system must specify the order: **reserve capacity → write mapping → confirm**, plus **release** on removal or write failure. If there are side effects outside the JVM (DB, other APIs), error handling/rollback/idempotency must live at the transaction layer. The `synchronized` example here is solely responsible for guarding a **single-process** map, not distributed business workflows.

If you only want to limit **concurrently executing requests**, a `Semaphore` with `tryAcquire`/`release` in `finally` may make sense. However, returning a permit when a request finishes does not mean a key was removed from the map. Name metrics and quotas after what they actually measure.

## 7. When can observed counts be considered exact?

In a **quiescent** situation — when no concurrent updates remain and you have a mechanism proving it — the mapping count can be read as the cardinality of that stable state.

Example:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);

ConcurrentHashMap<Integer,Integer> map = new ConcurrentHashMap<>();
List<CompletableFuture<Void>> tasks = new ArrayList<>();

for (int worker = 0; worker < 4; worker++) {
    final int w = worker;
    tasks.add(CompletableFuture.runAsync(() -> {
        for (int i = 0; i < 100; i++) {
            map.put(w * 100 + i, i);
        }
    }, pool));
}

CompletableFuture.allOf(
        tasks.toArray(new CompletableFuture[0])).join();

// Assuming no new writers or other mutations:
long n = map.mappingCount(); // 400.
int size = map.size();       // 400.
pool.shutdown();
```

This is a method-body example with imports from `java.util.*` and `java.util.concurrent.*`. Each worker uses 100 distinct keys; all 400 `put` operations succeed. `CompletableFuture.allOf(...).join()` on the coordinator thread waits for all workers to finish before reading.

**The key is not "sleeping long enough"**—it is **having a guarantee that update tasks have finished** and no other writer is modifying the map.

### 7.1. Why `Thread.sleep` is not a barrier

`Thread.sleep(100)` only pauses the calling thread. It does not prove all writer tasks finished or that no other writer remains. Heavily loaded CI machines can make writers slower than expected.

Use `CompletableFuture.allOf(...).join()`, `CountDownLatch`, `Phaser`, `ExecutorService.awaitTermination`, or an appropriate coordination mechanism instead of relying on arbitrary sleep durations.

### 7.2. Do not turn one quiescent reading into a permanent promise

Right after the barrier completes, if another task is still allowed to add or remove keys, the just-read value can become stale. "Reading accurately when the system is quiet" does not ensure it remains accurate afterward.

To produce an **immutable snapshot** of all keys/values, you need a snapshot/copy architecture under a protocol with no concurrent relevant mutations during the snapshot, or an explicit versioning/coordination mechanism.

## 8. Weakly consistent iterators do not replace a consistent snapshot

`ConcurrentHashMap.keySet()`, `values()`, `entrySet()`, and their iterators/spliterators are designed for concurrent environments. They are **weakly consistent**: traversal may see table states from different points in time, and does not throw `ConcurrentModificationException` merely because the map is modified concurrently.

Example:

```java
ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
map.put("A", 1);

Set<String> keys = map.keySet();
map.put("B", 2);

System.out.println(keys.contains("B")); // true in this quiescent example.
```

`keySet()` is a **live view backed by the map**, not a fixed copy taken at the moment of the call.

### 8.1. Counting with a stream does not create a snapshot

An anti-pattern:

```java
long counted = map.entrySet().stream().count();
```

The result has type `long`, but **does not guarantee a snapshot**, because the source is a concurrent view that can change during traversal. Calling `stream().count()` can also have varying costs/optimizations depending on the spliterator, so never treat it as an "always-exact cardinality method."

If business logic demands an entry list from a single instant, you must **block relevant writers** or use a dedicated snapshot model; streams do not replace transactions.

### 8.2. A single traversal and mappingCount may disagree

Suppose one thread iterates `keySet` while another continuously adds/removes keys. The iterator may reflect mappings at different times, while `mappingCount` is read at a separate moment. No contract guarantees:

```java
map.mappingCount() == numberOfElementsSeenDuringIteration
```

while concurrent mutations are happening.

Do not write tests asserting "stream count must always equal mappingCount" under concurrent load; such tests will be flaky and test something the API never promised.

### 8.3. containsValue is not a reliable whole-map constraint check

`containsValue(value)` on `ConcurrentHashMap` searches across the table, and the Javadoc warns that **aggregate status methods**, including `containsValue`, reflect transient states when writers exist.

If you need to check and enforce a unique-value constraint, a key-indexed map model alone may be wrong; consider maintaining a reverse index/constraint for values or using a transaction guaranteeing uniqueness. Never call `containsValue` before `put` and treat it as an atomic unique-value guarantee.

## 9. Other observation methods and TOCTOU risks

| Method | Meaning | What must not be inferred when writers exist |
| --- | --- | --- |
| `mappingCount()` | `long` mapping count, estimate during updates | "There are exactly N keys at a whole-map transactional instant" |
| `size()` | `int` mapping count, capped at `Integer.MAX_VALUE` | "Safe to use as a quota check before adding a key" |
| `isEmpty()` | Checks whether table is empty at one observation | "After this call nobody can add/remove" |
| `containsKey(k)` | Checks mapping for **one key** | "The key will still exist when the next action runs" |
| `get(k)` | Reads value for key at lookup time | "The value will not change before I use it" |
| `containsValue(v)` | Searches for value somewhere in the table | "Can enforce a whole-map unique-value constraint via check-then-put" |
| `keySet().iterator()` | Weakly consistent key traversal | "This is a list of keys from a single snapshot" |
| `entrySet().size()` | Size of view, delegates to map | "Gives an independent count more accurate than mappingCount" |

**Not all of these APIs share the same per-key contract.** `get(k)` and `putIfAbsent(k,v)` have guarantees for **the same key**. However, per-key guarantees do not compose into an atomic check-then-act over **the entire key set** without coordination.

### 9.1. isEmpty and the meaning of "currently no data"

When `map.isEmpty()` returns true, a `put` from another thread can happen immediately afterward. When waiting for "all producers finished and no items remain in the queue," `map.isEmpty()` alone is **insufficient** as a termination condition; you need a producer-completion/ownership signal or explicit shutdown protocol.

### 9.2. Checking for a key before changing state

Instead of:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

for the same key, use:

```java
map.putIfAbsent(key, value);
```

so the operation for that key is atomic per `ConcurrentMap`'s contract. Whole-map quotas, as explained, require separate coordination.

## 10. LongAdder and mapping count: two measurements not to mix

An application uses `ConcurrentHashMap<String, LongAdder>` as a histogram:

```java
ConcurrentHashMap<String, LongAdder> freqs =
        new ConcurrentHashMap<>();

for (String event : List.of("java", "java", "kotlin")) {
    freqs.computeIfAbsent(event, k -> new LongAdder()).increment();
}
```

After the loop with no other writers:

- `freqs.mappingCount()` = **2**: there are 2 groups/keys.
- `freqs.get("java").sum()` = **2**: times `"java"` event was seen.
- `freqs.get("kotlin").sum()` = **1**.
- Total events counted = **3**.

**Important warning:** While other threads are still calling `increment()`, `LongAdder.sum()` is not an atomic snapshot across all counter cells. For monitoring/rate statistics, an approximate value is usually acceptable. For financial/audit numbers, use a data source or transaction with proper guarantees.

### 10.1. "Stable mappings" does not mean immutable values

`mappingCount()` can stay at 2 while:

```java
freqs.get("java").increment();
freqs.get("java").increment();
```

raises the `"java"` frequency from 2 to 4. The map **did not change cardinality**, yet **the contents of the value object** changed.

For a map containing any mutable objects, `mappingCount` says nothing about the consistency of fields inside those objects. Map thread safety does not automatically protect mutable objects stored inside.

### 10.2. computeIfAbsent is not a global capacity counter

`computeIfAbsent(key, mappingFunction)` coordinates value creation for **that specific key**. It is unaware of and does not block total cardinality from exceeding a threshold. If 1,000 different keys arrive and each thread inserts one key, all of them can create mappings unless another quota policy governs them.

In modern Java, a mapping function passed to `ConcurrentHashMap.computeIfAbsent` should be **short** and must not attempt to modify other mappings of the same map during computation; the Javadoc states constraints and warnings regarding map operations inside callbacks. Use it to **create an initial value**, not as a multi-key transaction.

## 11. Why mappingCount returning long does not mean the map "holds infinite entries"

`long` has a larger range than `int`, yet **numeric type limits** differ from **physical resource limits** and implementation structure.

A map with billions of mappings requires substantial memory for keys, values, entry structures, and capacity. In a real JVM, you are also bound by:

- Heap limits, garbage collector, object headers, allocator overhead.
- Table capacity limits, hash distribution, and resizing.
- Key/value storage costs, key distribution, update contention.
- Time to traverse/destroy/serialize/back up huge datasets.
- Thread count and object allocation/removal rates.
- Storage platform limits and other clients' resource constraints.

**Do not allocate billions of entries to test `size()` saturation.** The Javadoc already defines `size()` behavior past `Integer.MAX_VALUE`; tests should focus on logic using small, controlled multithreaded tests.

### 11.1. Be careful when converting back to int

If a library or UI only accepts `int`:

```java
long observed = map.mappingCount();

int shown = observed > Integer.MAX_VALUE
        ? Integer.MAX_VALUE
        : (int) observed;
```

This is an intentional **saturating conversion**; appropriate only if the UI/API wants to display "at least this cap." If exact reporting in large ranges is required, update the contract to pass `long` instead of truncating.

**Do not cast `(int) observed` directly** when the number can exceed `Integer.MAX_VALUE`: narrowing conversion drops high bits and produces wrong results. Also do not assume every JSON/JavaScript library handles 64-bit integers accurately: when passing very large counts across language boundaries, define the serialization contract clearly.

## 12. Measuring size for monitoring and telemetry

For a **gauge** (time-series graph of current mappings), `mappingCount()` is well suited because:

- It does not require iterating all entries in application code.
- It returns `long`, avoiding the `int` interface cap.
- It is designed to give a useful observation even when writers are active.
- Metrics generally do not need per-entry exactness at a single instant.

Example:

```java
long approxEntries = map.mappingCount();
metrics.gauge("cache.entries", approxEntries);
```

This is **illustrative code**; `map` and `metrics` are provided by the application. Do not confuse this measurement with total requests processed or records stored in a database.

### 12.1. Name the metric accurately

Names like `active_mappings_estimate` or `in_memory_registry_keys` (documented as "approximate under concurrent updates") prevent operators from misreading it as an exact transactional figure.

If a metric risks being interpreted as financial, billing, or strict quota data, document the **observation limits** clearly and keep a separate authoritative data source.

### 12.2. Gauges vs. event counters

- **Cardinality gauge:** number of keys currently stored — can rise or fall.
- **Event counter:** total events seen — normally increases monotonically with events, unaffected by key removals.
- **Histogram:** frequency distribution across labels — can use `LongAdder` as values and read sums.
- **Quota reservation:** occupied slots per admission rules — needs its own consistency guarantees.

Do not take `mappingCount()` and derive request rate by subtracting two samples if both inserts and removals occurred between samples; that difference only reflects **net cardinality change**, not events processed.

## 13. Bulk operations and observed counts

`ConcurrentHashMap` provides bulk operations such as `forEach`, `search`, `reduce`, and `reduceToLong`/`reduceEntriesToLong`. They can be suitable for summarizing data in a live map, but **do not guarantee all data is observed in a single atomic snapshot** if the map is still updating.

Illustrative example:

```java
long totalValue = map.reduceValuesToLong(
        Long.MAX_VALUE,
        value -> (long) value,
        0L,
        Long::sum);
```

This snippet requires `map` of type `ConcurrentHashMap<?, Integer>` and assumes non-null values (true for `ConcurrentHashMap`). `Long.MAX_VALUE` is used here for `parallelismThreshold` to disable parallelism in the bulk operation; **it does not make the read an atomic snapshot**.

### 13.1. ParallelismThreshold is not mappingCount precision

Bulk APIs use `parallelismThreshold` to decide how to split processing, which may rely on an **estimated** element count. This governs execution performance and does not alter `mappingCount()`'s consistency contract.

Do not set `parallelismThreshold=1` expecting "faster and more accurate counting." A parallel bulk reduction can equally observe a map changing between traversal branches.

### 13.2. Getting an exact snapshot requires an explicit protocol

There are three common architectural choices depending on workload:

1. **Quiescence:** pause or coordinate writers, wait for in-flight updates to finish, then read and copy/snapshot.
2. **Ownership:** a single actor/owner or transactional service manages writes and serves consistent state.
3. **Versioning/transaction:** maintain consistent versions and query against a specific version, e.g., in a database with suitable snapshot isolation.

Merely copying `new HashMap<>(concurrentMap)` while writers remain active **does not turn the data into a single-instant snapshot**; the copy can gather values observed at different times. If snapshot correctness is mandatory, define a writer-coordination protocol or use a transactional store.

## 14. Distinguishing per-key atomicity from global consistency

APIs such as:

```java
map.putIfAbsent(key, value);
map.compute(key, (k, old) -> newValue);
map.replace(key, oldValue, newValue);
map.remove(key, expectedValue);
```

provide atomic update contracts **for the specified key's mapping**. This is very powerful for caches, registries, and per-key state machines.

Example reducing races on the same key:

```java
ConcurrentHashMap<String,Integer> map = new ConcurrentHashMap<>();
Integer previous = map.putIfAbsent("A", 1);
```

If multiple threads contend on key `"A"`, at any instant the map holds at most one `"A"` mapping. Yet this says nothing about a rule like **"at most 100 keys across the entire map"** when threads contend on different keys.

### 14.1. Global quotas cannot be derived from per-key atomics

A sequence:

```text
read global count
  -> inspect a key
  -> compute something
  -> put key
```

does not become whole-map atomic simply because the last step uses `compute` or `putIfAbsent`. You need a shared coordinator or transaction that **every write path capable of changing cardinality obeys**.

### 14.2. Mutable values and mapping count are independent

If a value holds a mutable object, two threads can mutate that object concurrently without touching `put`/`remove`. `ConcurrentHashMap` protects the mapping structure, **not every field inside a value automatically**.

Use immutable values, atomic fields, locks, or concurrent data structures when multiple threads must mutate value state.

## 15. Test design: assert what the API actually promises

### 15.1. Normal test without writers

```java
ConcurrentHashMap<String,Integer> map = new ConcurrentHashMap<>();

map.put("A", 10);
map.put("B", 20);

assert map.mappingCount() == 2;
assert map.size() == 2;

map.replace("A", 11);
assert map.mappingCount() == 2;

map.remove("B");
assert map.mappingCount() == 1;
```

This is an **illustrative snippet**; Java `assert` only takes effect when the JVM runs with `-ea`. A complete program uses `require(...)` throwing `AssertionError` even when JVM assertions are disabled.

### 15.2. Testing a broken quota with barriers, not luck

- Map starts empty, max quota 1.
- Both writers read `mappingCount` before **either writer adds a key**.
- Use `CountDownLatch(2)` to record both have read.
- Use another `CountDownLatch(1)` to open the gate for both writers to proceed to `put`.
- Wait for both to finish with `CompletableFuture.join()`.
- Both observed 0, so both add distinct keys; final count = **2**.

This test **does not depend on machine speed** and does not need to force `mappingCount`'s internal estimate to be stale. It proves that even exact reads are **insufficient** to enforce an atomic business rule.

### 15.3. Testing a guarded quota

With a shared `Object admissionLock`, have two writers concurrently try to add two keys when max quota = 1. Both go through `synchronized`; only one adds a new key, while the other sees count 1 and is rejected.

The test does not need to assert "writer A must win," because scheduler order is not guaranteed. Only assert **accepted == 1** and **mappingCount == 1**.

### 15.4. Testing after workers finish

Create 4 workers, each inserting 100 distinct keys. After `CompletableFuture.allOf(...).join()`, cardinality is 400. Do not assert exact counts while workers are running, because the documentation does not promise a snapshot. This also illustrates the difference between **final post-barrier value** and **in-flight live value**.

## 16. Complete Java 17+ program

The following program includes:

- Observing `mappingCount` and `size` in a quiescent state.
- Replacing values and removing keys to see how cardinality changes.
- Demonstrating `keySet()` is a live view.
- Reproducing the check-then-put quota bug with 2 writers using latches.
- Fixing the quota within **a single JVM with all writers going through one lock**.
- 4 workers inserting 400 keys total and checking after a completion barrier.
- Using `LongAdder` in a frequency table, separating key count from event count.
- Verifying `null` values are rejected.
- Cleaning up `ExecutorService` in `finally`.

Create the file **`MappingCountObservationDemo.java`**:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class MappingCountObservationDemo {
    static void require(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    // Single-JVM quota demo: EVERY mutation changing cardinality
    // must pass through this admissionLock so the condition is guarded.
    static boolean putIfRoom(
            ConcurrentHashMap<String, Integer> map,
            Object admissionLock,
            int max,
            String key,
            int value) {
        synchronized (admissionLock) {
            if (map.containsKey(key)) {
                map.put(key, value);
                return true;
            }
            if (map.mappingCount() >= max) {
                return false;
            }
            map.put(key, value);
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String,Integer> stable =
                new ConcurrentHashMap<>();
        stable.put("A", 10);
        stable.put("B", 20);

        require(stable.mappingCount() == 2, "stable count");
        System.out.println("quiescentMappingCount=" +
                stable.mappingCount());
        System.out.println("quiescentSize=" + stable.size());

        stable.replace("A", 11);
        System.out.println("afterReplaceCount=" +
                stable.mappingCount());

        stable.remove("B");
        System.out.println("afterRemoveCount=" +
                stable.mappingCount());

        Set<String> liveKeys = stable.keySet();
        stable.put("C", 30);
        System.out.println("liveKeySetSeesC=" +
                liveKeys.contains("C"));

        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            // Two writers read 0, then both add different keys:
            // check-then-put does NOT protect max=1 quota.
            ConcurrentHashMap<String,Integer> naive =
                    new ConcurrentHashMap<>();
            CountDownLatch sampled = new CountDownLatch(2);
            CountDownLatch proceed = new CountDownLatch(1);

            CompletableFuture<Long> readerA =
                    CompletableFuture.supplyAsync(() -> {
                        long seen = naive.mappingCount();
                        sampled.countDown();
                        await(proceed);
                        if (seen < 1) {
                            naive.put("threadA", 1);
                        }
                        return seen;
                    }, pool);

            CompletableFuture<Long> readerB =
                    CompletableFuture.supplyAsync(() -> {
                        long seen = naive.mappingCount();
                        sampled.countDown();
                        await(proceed);
                        if (seen < 1) {
                            naive.put("threadB", 1);
                        }
                        return seen;
                    }, pool);

            await(sampled);
            proceed.countDown();
            long a = readerA.join();
            long b = readerB.join();

            require(a == 0 && b == 0
                    && naive.mappingCount() == 2,
                    "TOCTOU quota broken");
            System.out.println("observedA=" + a);
            System.out.println("observedB=" + b);
            System.out.println("naiveLimitOneActualCount=" +
                    naive.mappingCount());

            // All new writers go through the same lock.
            ConcurrentHashMap<String,Integer> admitted =
                    new ConcurrentHashMap<>();
            Object lock = new Object();

            CompletableFuture<Boolean> one =
                    CompletableFuture.supplyAsync(
                            () -> putIfRoom(
                                    admitted, lock, 1, "one", 1),
                            pool);
            CompletableFuture<Boolean> two =
                    CompletableFuture.supplyAsync(
                            () -> putIfRoom(
                                    admitted, lock, 1, "two", 2),
                            pool);

            int accepted = (one.join() ? 1 : 0)
                    + (two.join() ? 1 : 0);

            require(accepted == 1
                    && admitted.mappingCount() == 1,
                    "coordinated admission");

            System.out.println("coordinatedAccepted=" + accepted);
            System.out.println("coordinatedCount=" +
                    admitted.mappingCount());

            // Wait for 4 workers, 100 distinct keys each.
            ConcurrentHashMap<Integer,Integer> concurrent =
                    new ConcurrentHashMap<>();
            List<CompletableFuture<Void>> tasks = new ArrayList<>();

            for (int w = 0; w < 4; w++) {
                final int worker = w;
                tasks.add(CompletableFuture.runAsync(() -> {
                    for (int i = 0; i < 100; i++) {
                        concurrent.put(worker * 100 + i, i);
                    }
                }, pool));
            }

            CompletableFuture.allOf(
                    tasks.toArray(new CompletableFuture[0])).join();
            require(concurrent.mappingCount() == 400
                    && concurrent.size() == 400,
                    "join observed 400");

            System.out.println("afterWorkersMappingCount=" +
                    concurrent.mappingCount());
            System.out.println("afterWorkersSize=" +
                    concurrent.size());

            concurrent.clear();
            System.out.println("afterClearCount=" +
                    concurrent.mappingCount());
        } finally {
            pool.shutdown();
            require(pool.awaitTermination(
                    5, TimeUnit.SECONDS), "pool shutdown");
        }

        // 2 event types -> 2 mappings, yet 3 total events.
        ConcurrentHashMap<String,LongAdder> counts =
                new ConcurrentHashMap<>();
        for (String key : List.of("java", "java", "kotlin")) {
            counts.computeIfAbsent(
                    key, k -> new LongAdder()).increment();
        }

        require(counts.mappingCount() == 2, "distinct keys");
        System.out.println("histogramKeys=" +
                counts.mappingCount());
        System.out.println("javaEvents=" +
                counts.get("java").sum());
        System.out.println("kotlinEvents=" +
                counts.get("kotlin").sum());

        boolean rejectedNull = false;
        try {
            stable.put("oops", null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }
        System.out.println("nullValueRejected=" + rejectedNull);
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run:

```bash
javac MappingCountObservationDemo.java
java MappingCountObservationDemo
```

**Exact stdout (tested on a modern JDK, independent of which thread wins):**

```text
quiescentMappingCount=2
quiescentSize=2
afterReplaceCount=2
afterRemoveCount=1
liveKeySetSeesC=true
observedA=0
observedB=0
naiveLimitOneActualCount=2
coordinatedAccepted=1
coordinatedCount=1
afterWorkersMappingCount=400
afterWorkersSize=400
afterClearCount=0
histogramKeys=2
javaEvents=2
kotlinEvents=1
nullValueRejected=true
ALL CHECKS PASSED
```

### 16.1. Reading the quiescent state group

`quiescentMappingCount=2` and `quiescentSize=2` show that without concurrent writers, both APIs report cardinality 2. Replacing `A`'s value does not increase key count, so `afterReplaceCount=2`. Removing `B` leaves one key, so `afterRemoveCount=1`.

`liveKeySetSeesC=true` confirms `keySet()` is a live view backed by the map, not an immutable snapshot: adding `C` after obtaining the view still makes `keys.contains("C")` true.

### 16.2. Reading the broken quota group

`observedA=0` and `observedB=0` is **not** an estimation bug in `mappingCount`. When both read, the map truly was empty. Because both acted on the stale observation after the barrier, they both inserted two distinct keys. `naiveLimitOneActualCount=2` violates the `max=1` rule.

This is the deepest lesson of the topic: **Even a perfectly exact size read does not make check-then-act atomic.**

### 16.3. Reading the coordinated quota group

`coordinatedAccepted=1` and `coordinatedCount=1` occur because both writers share the same lock and there is no mutation path bypassing the lock. We do not need to know whether `"one"` or `"two"` was accepted; the program only needs to enforce **cardinality at most 1**.

In real environments, if another writer calls `admitted.put("third",3)` directly outside the lock, the assumption breaks. Therefore architectures must restrict raw write access and provide a single mutation API when strict business rules apply.

### 16.4. Reading the post-barrier group

`afterWorkersMappingCount=400` and `afterWorkersSize=400` are read after all four workers finished, each inserting 100 distinct keys. This **does not prove** `mappingCount` is always exact while writers run; it illustrates reading the count in a coordinated quiescent state.

After `clear()` with no other writers, `afterClearCount=0`.

### 16.5. Reading the histogram group

`histogramKeys=2` because there are two distinct keys. `javaEvents=2` and `kotlinEvents=1` because three events were counted. Do not use `mappingCount()` for total event count.

`nullValueRejected=true` reiterates the difference between `ConcurrentHashMap` and maps allowing nulls: this one forbids null keys/values.

## 17. Things not to infer from the measured counts

### 17.1. Current count does not tell how many tasks are running

If a map stores futures or task handles, `mappingCount` counts **keys still in the map**, not **tasks actually executing**. A task may have finished without being removed yet; another task may be running outside the map. To track "tasks currently running," maintain managed lifecycle state and dedicated metrics.

### 17.2. Count is not queue depth

`ConcurrentHashMap` is a map, not a queue. Having 100 keys mapped to pending work does not mean 100 tasks are queued in a `BlockingQueue`. If you need queue depth, read the queue's API and understand the concurrency observation limits of that queue type as well.

### 17.3. Count does not reflect memory footprint

Two maps with the same key count can consume different amounts of RAM due to key/value sizes, table capacity, hash distribution, and retention. To monitor memory, measure actual heap/GC/allocations rather than multiplying `mappingCount * assumedBytes` and treating that as exact.

### 17.4. Count of 0 does not prove the system is quiescent

If producers can still insert into the map, a count of 0 reflects only **one observation**. To shut down a pipeline safely, combine signals for "no active producers," "all running tasks completed," and "buffers empty" under a designed protocol. `isEmpty()` or `mappingCount() == 0` alone is not a shutdown barrier.

### 17.5. Low count does not guarantee good throughput

Correctness of `equals/hashCode`, hash distribution quality, value sizes, mutation frequency, contention, and GC effects all influence performance. Never optimize a system based solely on mapping count.

## 18. OpenJDK implementation note: do not code against internal fields

In some OpenJDK implementations, `ConcurrentHashMap` tracks counts using internal fields/striped accumulation to reduce contention when many threads update concurrently. You may see names such as **`baseCount`** and striped counter structures in the source code.

These are **implementation details**, **not public API contracts**. They can change across JDK versions or JVM vendors. The important takeaway is not memorizing cell-summing formulas or private fields, but knowing:

- `mappingCount()`'s contract returns `long`.
- Under concurrent insertions/deletions, the result is an **estimate**.
- No whole-map snapshot or atomic check-then-act is promised.
- Applications must rely on public APIs and a proper protocol for consistency requirements.

Never use reflection to read private counters, mutate internal fields, or analyze `mappingCount` from one source version and treat it as a permanent guarantee. Accessing private data can also be restricted by Java module encapsulation and is inappropriate for production.

## 19. Common mistakes and fixes

### Mistake 1. Thinking mappingCount is strictly exact because it returns long

**Wrong:** type `long` says nothing about snapshots or linearizability. **Fix:** treat it as an estimate during updates; apply separate coordination if exact transactional numbers are needed.

### Mistake 2. Using size() because "the map only has a few thousand keys"

`size()` may fit ordinary code, yet still does not make check-then-put atomic when writers exist. **Fix:** pick the API by numeric range and enforce a proper quota protocol.

### Mistake 3. Thinking mappingCount equals the number of puts

A key updated 100 times is still 1 mapping. **Fix:** separate event counter metrics from cardinality gauges.

### Mistake 4. Treating LongAdder.sum as mapping count

`LongAdder` is a value counter, not a key count. **Fix:** `mappingCount` counts distinct keys, `sum()` counts that value's accumulated total and still has snapshot limits during concurrent increments.

### Mistake 5. Reading mappingCount then calling put to enforce max

TOCTOU: multiple writers read the same old count and all insert. **Fix:** atomic admission guard/lock/capacity reservation across all mutation paths.

### Mistake 6. Using putIfAbsent on different keys thinking global quota is enforced

`putIfAbsent` is only atomic for **that key**. **Fix:** a shared coordinator or storage transaction for whole-map cardinality.

### Mistake 7. Holding a synchronized lock for one writer while another calls put directly

A single bypass breaks the entire quota guarantee. **Fix:** encapsulate the map inside a service and restrict raw map access; every add/remove/clear must follow the same policy.

### Mistake 8. Using JVM synchronized to cap data across multiple servers

Each JVM has its own lock and cannot stop other servers from writing to a central resource. **Fix:** use a transaction/distributed coordinator with an appropriate contract.

### Mistake 9. Thinking keySet() returns a snapshot

`keySet()` is a view backed by the map. **Fix:** when an exact snapshot is needed, use a quiescence/transaction protocol and copy after coordinating writers.

### Mistake 10. Replacing mappingCount with stream.count() to "count more accurately"

`stream()` is backed by a weakly consistent source. **Fix:** never treat any traversal as a whole-map snapshot while writers are changing data.

### Mistake 11. Asserting stream.count == mappingCount in stress tests

While the map is updating, the two observations can come from different points in time. **Fix:** assert genuine workflow invariants and post-barrier counts.

### Mistake 12. Using isEmpty() as a producer/consumer stop condition

Empty at one moment does not mean no more work is arriving. **Fix:** protocol to stop producers, drain in-flight work, and then inspect state.

### Mistake 13. Using containsValue to enforce uniqueness

Read-then-write is not atomic; a concurrent writer can insert that value. **Fix:** design a value index/constraint or appropriate transaction.

### Mistake 14. Casting long directly to int for a UI

Can overflow/narrow incorrectly. **Fix:** use a `long` contract or an intentional saturating conversion with a clear label.

### Mistake 15. Trying to allocate billions of mappings to test Integer.MAX_VALUE

Unnecessary, risks OOM or environment disruption. **Fix:** check the Javadoc contract and test logic on small data.

### Mistake 16. Using Thread.sleep to wait for writers to finish

Sleep duration is not a completion barrier. **Fix:** latches, future completion, `awaitTermination`, or an equivalent protocol.

### Mistake 17. Using a global volatile int incremented manually for exact cardinality

`volatile` provides visibility, yet `count++` is not atomic. **Fix:** if building a cardinality counter, use an atomic update protocol aligned with every mutation and rollback.

### Mistake 18. Thinking ConcurrentHashMap protects mutable values

It manages map concurrency, not making value objects immutable or synchronized. **Fix:** use thread-safe values, immutable records, or proper locking.

### Mistake 19. Removing a key without releasing quota reservation

If the system uses an independent counter/reservation, actual cardinality and reservations can drift. **Fix:** design all insert/remove/failure paths within the same protocol and test rollbacks.

### Mistake 20. Using mappingCount for billing or security decisions

An aggregate estimate is insufficient for amounts, license seats, or strict access-control gates. **Fix:** an authoritative source of truth with transactions or auditable snapshots.

### Mistake 21. Ignoring resource usage because mappingCount "looks low"

A map with few keys but huge payloads can still exhaust RAM. **Fix:** measure heap/capacity/GC/retention and actual object sizes.

### Mistake 22. Relying on private fields of one OpenJDK build to prove correctness

Internal counting details can change. **Fix:** rely on the public API/Javadoc and a well-designed concurrency protocol.

## 20. Practice exercises and answers

**Exercise 1.** What type does `mappingCount()` return, and since which Java version?

**Answer:** `long`; available since **Java 8**. It is a method on `ConcurrentHashMap`, not on the `Map` interface.

**Exercise 2.** What does `size()` return if the number of mappings exceeds `Integer.MAX_VALUE`?

**Answer:** Per `ConcurrentHashMap` Javadoc, it returns `Integer.MAX_VALUE`, because its return type is `int`. No need to allocate over 2 billion keys to verify the spec.

**Exercise 3.** Why might `mappingCount` not match the true cardinality while two threads are putting/removing?

**Answer:** It is an aggregate observation on a mutating map; the Javadoc explicitly states the result is an estimate and may differ when concurrent insertions/deletions occur.

**Exercise 4.** Without concurrent writers, can both APIs read the exact mapping count?

**Answer:** They can read the cardinality of a quiescent map, provided the size fits in `int` for `size()`. However, you must know no other writers exist, and the reading can go stale as soon as a new writer starts.

**Exercise 5.** Execute `put("A",1)` then `put("A",2)` on an initially empty map: what is `mappingCount`?

**Answer:** **1** mapping, because both calls use the same key `A`; the second `put` replaces the value.

**Exercise 6.** A map has 2 keys `"java"`, `"kotlin"` pointing to `LongAdder`s with sums 100 and 50. What is `mappingCount`?

**Answer:** **2**, while total events across values is 150 when no concurrent updates are occurring. The two numbers are not interchangeable.

**Exercise 7.** Two threads both read `mappingCount()==0` and both add distinct keys if count is less than 1. Can there end up being 2 keys?

**Answer:** Yes. **Check and put are not atomic**, even when both initial reads were exact.

**Exercise 8.** Does switching `mappingCount` to `size` fix the race?

**Answer:** No. They are still two separate operations; a coordinator covering all mutation paths is needed.

**Exercise 9.** Does using `putIfAbsent` for keys `A` and `B` prevent the count from exceeding 1?

**Answer:** No. `putIfAbsent` only gives atomic guarantees per **single key**, not for a whole-map quota.

**Exercise 10.** What condition is required for the `putIfRoom` example with `synchronized` to uphold the quota?

**Answer:** **Every writer capable of changing cardinality in the same JVM** must pass through the same lock, including removals/`clear` and view operations if any; no mutation may bypass it.

**Exercise 11.** Can that JVM lock enforce a distributed quota across 3 servers?

**Answer:** No. Each JVM has an independent lock; synchronization at a shared data-source layer—such as transactions/constraints or a coordinator meeting requirements—is needed.

**Exercise 12.** Does `keySet()` return a live view or a snapshot?

**Answer:** A **live view** backed by the map. In the quiescent example, adding a key after obtaining the view still makes `keys.contains(key)` true.

**Exercise 13.** Is `entrySet().stream().count()` guaranteed to be more accurate than `mappingCount()` while writers are active?

**Answer:** No. Weakly consistent traversal does not produce a whole-map snapshot; the two reads may also occur at different instants.

**Exercise 14.** Why is `map.isEmpty()==true` insufficient as a shutdown condition?

**Answer:** Another thread can still add mappings after the check. You must know producers have stopped and in-flight work has finished.

**Exercise 15.** Why can 400 be safely asserted after `allOf().join()` in the 4-worker test?

**Answer:** Because each worker wrote 100 unique keys and all workers completed. No relevant updates remain after the barrier, so cardinality is stable.

**Exercise 16.** A metric aims to measure "number of requests processed." Is using `mappingCount` right?

**Answer:** No. `mappingCount` is the map's current cardinality. Request counts require an event counter or another authoritative metric.

**Exercise 17.** If a UI only accepts `int` while `mappingCount` returns a huge `long`, what should you do?

**Answer:** Preferably update the UI contract to `long` if true counts are needed. If the UI accepts saturation, use an intentional saturating conversion with clear labeling, never a direct narrowing cast.

**Exercise 18.** Is `LongAdder.sum()` on a frequency map an atomic snapshot of concurrent increments?

**Answer:** No. It suits statistics, not guaranteeing a linearizable snapshot of all ongoing updates.

**Exercise 19.** Can you obtain the exact mapping count and contents of every mapping by calling `mappingCount` and then iterating `entrySet` while the map is updating?

**Answer:** There is no shared snapshot guarantee. You need a protocol to pause/coordinate writes or an appropriate snapshot/transaction system.

**Exercise 20.** If business logic requires "never exceed 500 keys even under concurrent load," what is the right design?

**Answer:** Use an admission/quota mechanism that is atomic across all relevant mutations (e.g., a global `synchronized` guard in a single JVM when all writers comply, or a transaction/coordinator in a distributed system). Never rely solely on `if (mappingCount() < 500) put(...)`.

## 21. Production checklist

- [ ] Understand `ConcurrentHashMap.mappingCount()` returns `long`, while `size()` returns `int`.
- [ ] Know `size()` saturates at `Integer.MAX_VALUE` per `ConcurrentHashMap` specification.
- [ ] Do not confuse `long` bit-width with atomic snapshot capability.
- [ ] Explicitly document `mappingCount` as an **estimate while the map undergoes concurrent inserts/removes**.
- [ ] Use `mappingCount` as a **gauge/cardinality observation**, not as a source of truth for quotas/security/billing.
- [ ] Distinguish **mapping count** from put/update count, event count, active task count, and memory consumption.
- [ ] Know `LongAdder.sum` does not automatically provide a snapshot while multiple threads increment.
- [ ] Do not use `map.mappingCount() < max` followed by `put` to enforce capacity.
- [ ] Do not expect per-key `putIfAbsent`/`computeIfAbsent` to enforce global cardinality automatically.
- [ ] When exact quotas are required, coordinate **all** write paths that alter key count.
- [ ] If multiple JVMs share data, manage quotas in a shared coordinator rather than local `synchronized` only.
- [ ] Do not use `isEmpty` alone to conclude a workflow has finished.
- [ ] Do not treat `keySet`/`entrySet`/`stream.count` as a consistent snapshot while the map changes.
- [ ] When exact post-batch counts are needed, use a completion barrier proving writers finished.
- [ ] Have tests reproducing TOCTOU via latches instead of sleeps/lucky races.
- [ ] Have tests verifying `replace` leaves cardinality unchanged, `remove` decreases count, and histograms separate keys from events.
- [ ] Do not allocate billions of entries just to test `int` limits.
- [ ] Have a clear policy converting `long` for `int`-only interfaces, avoiding narrowing overflow.
- [ ] Do not rely on private fields of a specific OpenJDK build; rely on Javadoc and public APIs.
- [ ] Track latency, heap, GC, request counts, and cardinality according to each metric's true meaning.

## 22. Official documentation still applicable

1. [Oracle Java SE 26 — ConcurrentHashMap: mappingCount, size, aggregate status method warnings, weakly consistent iterators, null rules, and LongAdder frequency maps](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
2. [Oracle Java SE 26 — ConcurrentMap: atomic putIfAbsent and per-key update operations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html)
3. [Oracle Java SE 26 — LongAdder: sum is not an atomic snapshot under concurrent updates](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
4. [Oracle Java SE 26 — CountDownLatch: designing tests with synchronization signals](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
5. [Oracle Java SE 26 — CompletableFuture: allOf and join to await completed workers](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
6. [Oracle Java SE 26 — ExecutorService: managing thread pool lifecycle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
7. [Oracle Java SE 26 — Map: size interface and key/value contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
8. [OpenJDK source — ConcurrentHashMap.java: implementation details for reference, not API guarantees](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/util/concurrent/ConcurrentHashMap.java)

**Key takeaway:** `mappingCount()` lets you **observe the mapping count as a `long`**, but while the map undergoes concurrent updates, it is an **estimate**, not an atomic snapshot, and cannot serve as a guard for **read-then-write** quota logic. When business rules require strict limits or exact statistics, design a **writer-coordination protocol** or a transactional data source meeting those requirements; when approximate monitoring is all you need, `mappingCount()` is the right tool.
