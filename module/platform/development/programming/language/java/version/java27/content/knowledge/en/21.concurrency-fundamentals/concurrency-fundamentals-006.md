# ConcurrentHashMap, Concurrent Collections, and Blocking Queues

In Java 27, multiple threads can concurrently read and mutate application state. When threads share a **Map**, **List**, **Set**, or queue, the question is not merely "which structure runs fast?" but also **which operations are safe, what behaviors are guaranteed, and how load is coordinated between threads**.

Java provides concurrent data structures in **java.util.concurrent**, notably:

- **ConcurrentHashMap<K, V>**: a map designed for concurrent access and updates, featuring atomic per-key update operations.
- **Concurrent collections**: collections with specialized concurrency contracts, such as **CopyOnWriteArrayList**, **ConcurrentLinkedQueue**, and **ConcurrentSkipListMap**.
- **BlockingQueue<E>**: a queue capable of **waiting** when empty or out of capacity, commonly used to connect producers and consumers.

Choosing the right data structure reduces the need for manual locking, yet does not automatically turn every sequence of business operations into an atomic transaction. This lesson covers stable APIs that continue to apply in Java 27; examples use generics and modern Java capabilities without relying on legacy mechanisms.

## 1. The problem: ordinary collections do not guarantee concurrency safety

Consider a counter using **HashMap**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();

void record(String category) {
    counts.put(category, counts.getOrDefault(category, 0) + 1);
}
~~~

If multiple threads call **record("email")** concurrently, the following sequence can happen:

~~~text
Thread A                  Thread B
--------                  --------
read email = 5
                          read email = 5
compute 5 + 1
                          compute 5 + 1
write email = 6
                          write email = 6

Result: 6 instead of 7.
~~~

This is a **lost update**: an increment is lost because the read–compute–write operation is not atomic. With **HashMap**, the problem runs even deeper: concurrent structural modifications themselves are not supported under the synchronization contract the application needs. You cannot simply split the code into multiple **get()** and **put()** calls and hope they coordinate properly on their own.

A **thread-safe collection** generally protects the operations defined by its contract, yet **sequences of multiple calls** are not necessarily atomic. Distinguish:

- **Atomicity:** an operation or combination of operations is treated as uninterrupted within its guaranteed scope.
- **Visibility:** updates by one thread are observed by another thread under appropriate synchronization relationships.
- **Ordering:** happens-before/after ordering constraints between actions.
- **Coordination:** when producers wait, when consumers are woken up, and when to stop.

Different concurrent collections address different needs; no single structure fits every situation.

## 2. Common Map and collection choices

| Need | Option to Consider | Key Notes |
|---|---|---|
| Map read/written by multiple threads | **ConcurrentHashMap** | Has atomic per-key operations; iteration is not a consistent whole-Map snapshot |
| Map needing key ordering and concurrent access | **ConcurrentSkipListMap** | Sorted by natural order/comparator; different cost profile from HashMap |
| Unordered concurrent Set | **ConcurrentHashMap.newKeySet()** | Set operations backed by ConcurrentHashMap mechanics |
| Ordered concurrent Set | **ConcurrentSkipListSet** | Ordered with navigational operations |
| List with heavy reads, very rare writes | **CopyOnWriteArrayList** | Modifications typically copy the backing array; iterators are snapshots |
| Set with heavy reads, very rare writes | **CopyOnWriteArraySet** | Fits relatively small datasets with infrequent updates |
| Non-blocking concurrent queue when empty | **ConcurrentLinkedQueue** | **poll()** returns null when empty; does not wait |
| Non-blocking concurrent deque | **ConcurrentLinkedDeque** | Supports double-ended operations; does not wait |
| Producer–consumer queue needing waiting | **BlockingQueue** | **put()/take()** may block; choose capacity intentionally |
| Standard List/Map wrapped in a single shared lock | **Collections.synchronizedList/Map** | Iteration and compound operations may require external locking |

These structures serve different contracts. Choosing **ConcurrentHashMap** does not mean "replace every Map"; choosing **BlockingQueue** does not mean every multi-threaded application needs a queue.

## 3. ConcurrentHashMap: basic operations

**ConcurrentHashMap<K, V>** implements **ConcurrentMap<K, V>** and supports concurrent access without requiring callers to lock the entire Map for ordinary calls.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, String> status = new ConcurrentHashMap<>();

status.put("order-1", "NEW");
status.put("order-2", "PROCESSING");

System.out.println(status.get("order-1")); // NEW

status.remove("order-2");
System.out.println(status.containsKey("order-2")); // false
~~~

In a single-threaded program, operations look like an ordinary Map. The benefit appears when multiple threads access the same Map instance.

### Null keys or null values are not allowed

ConcurrentHashMap does not accept **null** as a key or value. This has an important meaning in concurrent processing:

~~~java
ConcurrentHashMap<String, Integer> values =
        new ConcurrentHashMap<>();

// values.put(null, 1);    // Throws NullPointerException.
// values.put("a", null);  // Throws NullPointerException.
~~~

**get(key)** returns null when there is no mapping for that key. Because null values are forbidden, a null result is unambiguous and never confused with "the key exists with a null value."

If business logic needs to represent an absent value, choose an appropriate alternative model: remove the key, use a type with explicit state, or structure the business state separately.

### A safe Map does not mean values are safe

~~~java
ConcurrentHashMap<String, java.util.ArrayList<String>> groups =
        new ConcurrentHashMap<>();

groups.put("team", new java.util.ArrayList<>());

// Two threads concurrently calling groups.get("team").add(...)
// can still run into issues because ArrayList is not thread-safe.
~~~

ConcurrentHashMap protects **the Map structure and Map operations** according to its contract; it does not automatically make mutable value objects thread-safe. Prefer immutable values, atomic values, or a concurrent structure matching each key's needs.

## 4. Atomic updates: avoid get() then put() on the same key

The following snippet is **not safe enough** to increment a counter when multiple threads update concurrently:

~~~java
// NOT atomic even though counts is a ConcurrentHashMap:
int current = counts.getOrDefault("email", 0);
counts.put("email", current + 1);
~~~

Two separate Map calls do not form an atomic read–modify–write transaction.

ConcurrentMap provides composite operations with clearer semantics:

| Method | Purpose |
|---|---|
| **putIfAbsent(key, value)** | Adds mapping only if the key has no value yet |
| **replace(key, oldValue, newValue)** | Replaces if the current value matches the expected value |
| **remove(key, value)** | Removes if the current value matches |
| **computeIfAbsent(key, function)** | Computes value if absent |
| **computeIfPresent(key, function)** | Recomputes if a mapping already exists |
| **compute(key, function)** | Recomputes based on key and current value (may be null if absent) |
| **merge(key, value, function)** | Combines existing value with the provided value |

### Using merge() to count

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> counts =
        new ConcurrentHashMap<>();

static void record(
        ConcurrentHashMap<String, Integer> counts,
        String category) {
    counts.merge(category, 1, Integer::sum);
}
~~~

**merge(category, 1, Integer::sum)** means:

- If the key is absent, use the initial value **1**.
- If already present, combine the old value with **1** via **Integer.sum(...)**.
- The per-key update is coordinated atomically per ConcurrentHashMap's contract.

Example:

~~~java
record(counts, "email");
record(counts, "email");
record(counts, "audit");

System.out.println(counts.get("email")); // 2
System.out.println(counts.get("audit")); // 1
~~~

With multiple threads, **merge** avoids the lost updates seen in the **get() + put()** example.

**Note:** **Integer** still has numeric limits and addition can overflow if counts grow too large. When required by the value domain, consider **Long**, **AtomicLong**, or **LongAdder**.

### putIfAbsent() for one-time initialization per key

~~~java
ConcurrentHashMap<String, String> routes =
        new ConcurrentHashMap<>();

String previous = routes.putIfAbsent("health", "/health");

System.out.println(previous); // null if inserted successfully for the first time
~~~

Its strength is performing check-and-insert as **one Map operation**, rather than disjoint **containsKey()** then **put()** calls.

### replace(key, expected, updated)

~~~java
routes.put("health", "/health");

boolean changed = routes.replace(
        "health", "/health", "/healthz");

System.out.println(changed);             // true
System.out.println(routes.get("health")); // /healthz
~~~

This expresses a conditional update similar to *compare-and-set* scoped to a single Map entry, not a multi-key transaction.

## 5. computeIfAbsent() and creating shared values

A common need is initializing a value once per key and sharing it among threads. Example creating a counter per category:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

void record(String category) {
    counts.computeIfAbsent(
            category,
            ignored -> new LongAdder()
    ).increment();
}
~~~

**computeIfAbsent()** guarantees establishing the new key mapping using the Map's atomic mechanism. **LongAdder.increment()** is a concurrent operation suited for multiple threads incrementing the counter without updating the Map entry itself on every increment.

When **computeIfAbsent()** sees a value already exists, it returns that value without creating a new one. If the mapping function returns **null**, the Map establishes no mapping for the key.

### Do not perform long blocking work inside mapping functions

A design flaw:

~~~java
// Do not use computeIfAbsent for long-blocking network work:
cache.computeIfAbsent(
        key,
        ignored -> fetchFromRemoteService()
);
~~~

If **fetchFromRemoteService()** is slow, executing the mapping function can impact other updates depending on internal structure and contention. With ConcurrentHashMap, keep remapping functions **short, clear, and free of hazardous interactions**.

Important:

- **Do not update the same Map recursively inside a mapping/remapping function.** Some forms of recursion may be detected and throw **IllegalStateException**; cyclic dependencies can also easily cause confusion or deadlocks.
- **Do not place side effects that cannot safely repeat** inside a remapping function without fully understanding the contract in use.
- **Do not treat value initialization as a transaction for external work** such as sending HTTP requests or writing to a database.
- If you need to cache asynchronous results or deduplicate heavy I/O tasks, design a dedicated class managing lifecycle and errors rather than using the Map as a lock over the whole process.

**compute/merge** operations are powerful tools for **a single key**; maintaining invariants across **multiple keys** requires a different synchronization design or data model.

## 6. LongAdder, AtomicLong, and concurrent counters

**AtomicLong** and **LongAdder** are both useful tools, with key differences.

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

AtomicLong exactCounter = new AtomicLong();
exactCounter.incrementAndGet();

LongAdder highThroughputCounter = new LongAdder();
highThroughputCounter.increment();

System.out.println(exactCounter.get());      // 1
System.out.println(highThroughputCounter.sum()); // 1
~~~

| Criterion | AtomicLong | LongAdder |
|---|---|---|
| Goal | Single atomic value | Counter with heavy concurrent updates |
| Incrementing | **incrementAndGet()**, **getAndIncrement()** | **increment()**, **add(long)** |
| Reading | **get()** reads an atomic value at a point in time | **sum()** sums current internal cells |
| Snapshot behavior under concurrent updates | Reads one atomic variable | **sum()** is not an atomic snapshot across concurrent updates |
| Sequential ID generation | Can work with **getAndIncrement()** | Unsuitable when unique IDs/sequences per increment are needed |

**LongAdder.sum()** is a good choice for statistics or metrics where reading mid-update does not require a single atomic point-in-time snapshot. Once updating threads have finished and been properly **join()**-ed, reading the sum reflects those updates.

Example per-key counter:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> totals =
        new ConcurrentHashMap<>();

String category = "downloads";

totals.computeIfAbsent(
        category, ignored -> new LongAdder()
).increment();
~~~

No extra synchronization is required merely to increment a properly shared **LongAdder** concurrently.

## 7. Iterators and views of ConcurrentHashMap

Collection views such as **keySet()**, **values()**, and **entrySet()** allow traversing ConcurrentHashMap data.

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<>();

scores.put("A", 10);
scores.put("B", 20);

for (var entry : scores.entrySet()) {
    System.out.println(
            entry.getKey() + "=" + entry.getValue());
}
~~~

When other threads modify the Map concurrently, ConcurrentHashMap iterators are **weakly consistent**: they may reflect some updates occurring during traversal, do not provide a whole-Map atomic snapshot, and do not fail-fast with **ConcurrentModificationException** solely due to concurrent updates.

### Do not rely on iteration order

ConcurrentHashMap **does not guarantee insertion order or key order**. If key ordering is required, consider **ConcurrentSkipListMap**; if a consistently ordered snapshot at a business point in time is needed, copy under an appropriate synchronization boundary.

### size() is not a coordination condition

~~~java
if (!scores.isEmpty()) {
    // Does not guarantee a specific key is still present.
}
~~~

While a Map is changing, **size()**, **isEmpty()**, or **containsValue()** may not represent a stable state suitable for multi-step decisions requiring atomicity.

For large-scale size estimates, ConcurrentHashMap provides **mappingCount()** returning a **long**, though the result may still be an estimate under concurrent updates. Do not use it as a locking or synchronization mechanism.

### Can you take a snapshot?

~~~java
Map<String, Integer> copy = Map.copyOf(scores);
~~~

The result is an unmodifiable Map per its API, yet copying from a concurrently updating source **does not automatically guarantee an atomic point-in-time snapshot**. If the entire dataset must correspond to one business version, use application-level versioning or synchronization.

## 8. Sets and bulk operations of ConcurrentHashMap

### Creating a concurrent Set

~~~java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

Set<String> processedIds = ConcurrentHashMap.newKeySet();

processedIds.add("task-1");
processedIds.add("task-2");

boolean firstTime = processedIds.add("task-1");

System.out.println(firstTime); // false
~~~

**newKeySet()** provides a concurrent Set, useful for tracking marked IDs. **add()** returns true when the Set changed because the element was not already present.

If the goal is for **only one thread to claim the right to mark a key**, you can use:

~~~java
if (processedIds.add(taskId)) {
    // This thread was the first to add taskId successfully.
}
~~~

However, **marking as processed** and **actually completing the task** are two different states. If work fails after adding the key, design appropriate retry or undo state handling.

### Bulk operations

ConcurrentHashMap also offers methods such as:

- **forEach(...)** to apply an action across mappings.
- **search(...)** to find a matching result.
- **reduce(...)** to aggregate data.

Several overloads accept a **parallelismThreshold** to enable parallel execution once size reaches the threshold.

Example traversing sequentially via threshold configuration:

~~~java
ConcurrentHashMap<String, Integer> values =
        new ConcurrentHashMap<>();

values.put("one", 1);
values.put("two", 2);

values.forEach(
        Long.MAX_VALUE,
        (key, value) -> System.out.println(key + "=" + value)
);
~~~

A large threshold like **Long.MAX_VALUE** is used when you do not want parallel splitting. This is not a snapshot or transaction API: if the Map mutates concurrently, observed results follow the weakly consistent contract.

In parallel bulk operations, avoid order dependencies, avoid unsafe side effects, and ensure aggregation operations suit parallel execution.

## 9. Concurrent collections: variants beyond ConcurrentHashMap

**java.util.concurrent** offers collections and queues with different goals. Understanding the **concurrency strategy** matters more than memorizing class names.

### CopyOnWriteArrayList: optimized for heavy reads, rare writes

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
        new CopyOnWriteArrayList<>();

listeners.add("A");
listeners.add("B");

Iterator<String> iterator = listeners.iterator();

listeners.add("C");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Output:

~~~text
A
B
~~~

The iterator here is backed by a snapshot of the array at the moment the iterator was created. Adding **"C"** afterward does not appear in this traversal.

Characteristics:

- Reading and iterating are very convenient when changes are rare.
- Structural modifications typically copy the underlying array, so cost grows with list size.
- Iterators are snapshots and **do not support the iterator's remove() operation**.
- The array snapshot copies only **references**; mutable element objects still require their own safety contract.

**CopyOnWriteArraySet** shares similar properties for Sets, fitting small lists of listeners, callbacks, or rarely modified registries.

### When should you avoid CopyOnWriteArrayList?

If multiple threads continually call **add()**, **remove()**, or modify a large list, array-copying overhead on updates can far outweigh snapshot-iteration benefits. Measure with realistic workloads.

## 10. ConcurrentLinkedQueue and ConcurrentLinkedDeque

**ConcurrentLinkedQueue<E>** is a non-blocking FIFO concurrent queue suited for callers that want to insert or retrieve elements **without waiting**.

~~~java
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> events =
        new ConcurrentLinkedQueue<>();

events.offer("created");
events.offer("modified");

System.out.println(events.poll()); // created
System.out.println(events.poll()); // modified
System.out.println(events.poll()); // null
~~~

Key points:

- **offer(e)** adds a valid element without waiting for capacity like a bounded queue.
- **poll()** returns an element or **null** if none is available at call time.
- The queue rejects **null** elements so that null unambiguously represents "no element available" on poll.
- Iterators are weakly consistent, not fixed snapshots of the whole queue.

**ConcurrentLinkedDeque<E>** allows operations at both ends, such as **offerFirst()**, **offerLast()**, **pollFirst()**, and **pollLast()**.

~~~java
import java.util.concurrent.ConcurrentLinkedDeque;

ConcurrentLinkedDeque<String> deque =
        new ConcurrentLinkedDeque<>();

deque.offerFirst("priority");
deque.offerLast("normal");

System.out.println(deque.pollFirst()); // priority
System.out.println(deque.pollLast());  // normal
~~~

A non-blocking concurrent queue **does not provide capacity-based backpressure on its own**. If producers outpace consumers over a sustained period, backlogged items can grow and create memory pressure. When waiting and bounded counts are needed, look at BlockingQueue.

## 11. ConcurrentSkipListMap and ConcurrentSkipListSet

When an application needs both concurrent access and **deterministic key ordering**, **ConcurrentSkipListMap** can be used:

~~~java
import java.util.concurrent.ConcurrentSkipListMap;

ConcurrentSkipListMap<Integer, String> tasks =
        new ConcurrentSkipListMap<>();

tasks.put(20, "medium");
tasks.put(10, "high");
tasks.put(30, "low");

System.out.println(tasks.firstKey()); // 10
System.out.println(tasks.lastKey());  // 30

tasks.forEach((priority, task) ->
        System.out.println(priority + ": " + task));
~~~

Traversal output by key:

~~~text
10: high
20: medium
30: low
~~~

**ConcurrentSkipListMap** is a **ConcurrentNavigableMap**, supporting navigational operations like **firstEntry()**, **higherKey()**, and **subMap()** per its contract.

**ConcurrentSkipListSet** provides an ordered Set built on the same design.

This choice typically has a different cost profile from ConcurrentHashMap because it maintains key ordering. Do not choose it just because traversal order looks "nicer" if the problem does not require ordered access.

## 12. Collections.synchronizedMap/List vs. dedicated concurrent collections

Java also has wrappers such as:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> names =
        Collections.synchronizedList(new ArrayList<>());

Map<String, Integer> counts =
        Collections.synchronizedMap(new HashMap<>());
~~~

These wrappers synchronize individual access calls on the wrapper's lock. However, **iteration or combining multiple calls** may still require the caller to hold the same lock across the entire operation block.

Example iterating over a synchronized list:

~~~java
synchronized (names) {
    for (String name : names) {
        System.out.println(name);
    }
}
~~~

Without proper synchronization during iteration, concurrent updates can cause unexpected behavior or iterator exceptions depending on the case.

Comparison:

| Aspect | synchronizedMap wrapper | ConcurrentHashMap |
|---|---|---|
| Access mechanism | Typically synchronized on a single wrapper lock | Dedicated concurrent mechanism |
| Traversal during concurrent updates | Usually needs external synchronization | Weakly consistent iterator |
| null key/value | Depends on backing Map, e.g., HashMap allows null | Not allowed |
| Atomic operations | Depends on wrapper contract and shared lock usage | Has atomic per-key operations |
| Multi-step business sequences | Can hold the lock across the whole sequence | Does not automatically form a multi-key transaction |

A synchronized wrapper remains valuable when an application needs a simple lock mechanism and can hold the same lock for the business invariant. Do not assume replacing it with ConcurrentHashMap preserves the synchronization properties of an entire multi-operation block.

## 13. What is BlockingQueue?

**BlockingQueue<E>** is an interface in **java.util.concurrent** extending **Queue<E>**, adding operations that can **wait**:

- **put(e)**: waits if the queue cannot yet accept another element.
- **take()**: waits if the queue has no elements yet.
- **offer(e, timeout, unit)**: waits up to the specified duration to insert an element.
- **poll(timeout, unit)**: waits up to the specified duration to retrieve an element.

Example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

queue.put("A");
queue.put("B");

// queue.put("C") will wait until space opens up,
// unless interrupted.

System.out.println(queue.take()); // A
System.out.println(queue.take()); // B
~~~

Calls to **put()** and **take()** can throw **InterruptedException**; the code must be inside a method declaring or handling that exception.

### BlockingQueue does not allow null

Do not insert **null** into a BlockingQueue. The **null** value is reserved as the return value of methods like **poll()** when no element can be retrieved, rather than representing a valid item.

BlockingQueue also **has no standard close() method**. Stopping consumers must be designed at the application level, such as via a cancellation signal, interruption, or a dedicated termination message type.

## 14. Four groups of BlockingQueue methods

BlockingQueue provides closely related operations that differ in **how they react when the queue is full or empty**:

| Goal | Throws exception immediately if impossible | Returns special value immediately | Waits indefinitely | Waits with timeout |
|---|---|---|---|---|
| Insert element | **add(e)** | **offer(e)** returns false | **put(e)** | **offer(e, time, unit)** |
| Retrieve and remove element | **remove()** | **poll()** returns null | **take()** | **poll(time, unit)** |
| Inspect head of queue | **element()** | **peek()** returns null | N/A | N/A |

Notes:

- The "throws exception" column represents inability due to a full/empty queue; other argument errors can still occur on other methods.
- **put/take** are blocking operations that accept **InterruptedException**.
- **offer(timeout)** returns false if time expires before inserting; **poll(timeout)** returns null if time expires before retrieving.
- Zero-argument **remove()** throws **NoSuchElementException** if the queue is empty; **add(e)** on a bounded queue can throw **IllegalStateException** when out of capacity.
- **peek()** inspects the head without removing the element.

Timed wait example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);
queue.put("first");

boolean accepted = queue.offer(
        "second", 100, TimeUnit.MILLISECONDS);

System.out.println(accepted); // false if no consumer takes an element
~~~

The outcome depends on whether another thread consumes an element during the wait window. This example illustrates timeout behavior when a queue has no concurrent consumer.

## 15. Common BlockingQueue implementations

| Implementation | Capacity | Ordering / Characteristics | Best Fit |
|---|---|---|---|
| **ArrayBlockingQueue** | Fixed, specified at creation | FIFO; optional fairness setting at creation | Pipelines needing a clear backlog limit |
| **LinkedBlockingQueue** | Optionally bounded; default constructor has very large capacity | FIFO | Multi-producer/consumer queues needing flexibility |
| **PriorityBlockingQueue** | No finite capacity limit set by constructor capacity | Priority order via Comparable/Comparator | Taking work by priority rather than FIFO |
| **DelayQueue** | Typically unbounded | Elements can be taken only once delay expires; requires **Delayed** | Work eligible to run after a delay deadline |
| **SynchronousQueue** | Stores no elements, capacity 0 | Producer hands directly off to waiting consumer | Direct handoff with zero backlog |
| **LinkedTransferQueue** | Typically unbounded | FIFO; supports **transfer()** waiting for consumer receipt | Communication needing direct handoff on certain operations |
| **LinkedBlockingDeque** | Optionally bounded capacity | Double-ended queue; implements **BlockingDeque** | Blocking inserts/removals at head or tail |

### ArrayBlockingQueue: controlling load via capacity

~~~java
BlockingQueue<String> tasks = new ArrayBlockingQueue<>(100);
~~~

At most 100 elements can wait in the queue per the declared capacity. When the queue is full, **put()** waits until a consumer removes an element.

A constructor with a **fair** parameter adjusts the servicing policy for waiting threads; fairness can reduce throughput on some workloads. Do not enable it thinking "fair" automatically guarantees business-level ordering across all tasks.

### LinkedBlockingQueue: beware the unbounded default constructor

~~~java
import java.util.concurrent.LinkedBlockingQueue;

BlockingQueue<String> bounded =
        new LinkedBlockingQueue<>(1000);
~~~

For **new LinkedBlockingQueue<>()** without an explicit capacity, the default limit is **Integer.MAX_VALUE**. In practice, the queue can accumulate backlog until it causes memory pressure long before hitting the theoretical limit. With uncontrolled producers, specify capacity intentionally.

### PriorityBlockingQueue and DelayQueue

These queues have special retrieval rules. **PriorityBlockingQueue** does not guarantee insertion-order retrieval when priorities are equal; **DelayQueue** only returns elements whose delay has expired under the **Delayed** contract.

A priority queue **does not automatically bound pending work**. If you need both priority and load limits, design additional application-level admission controls.

### SynchronousQueue: not a storage queue

~~~java
import java.util.concurrent.SynchronousQueue;

SynchronousQueue<String> handoff = new SynchronousQueue<>();
~~~

This queue holds no backlog: each successful insertion must pair with a matching removal. **put()** may wait for a consumer to receive; **take()** may wait for a producer to supply.

SynchronousQueue is especially useful when you need a **handoff** point rather than a buffer storing pending work.

## 16. Backpressure: producer faster than consumer

A familiar scenario:

~~~text
Producer creates 1,000 tasks/sec
             |
             v
           Queue
             |
             v
Consumer processes 100 tasks/sec
~~~

If the queue has no effective bound, backlogged tasks grow over time. If the queue has bounded capacity, producers must **wait, reject, or throttle** when space runs out.

That is how queues implement **backpressure**: work creation rate is constrained by downstream ingestion or processing capacity.

### Three common strategies

1. **Wait:** use **put()** when producers are allowed to block, suitable for pipelines with well-defined stall semantics.
2. **Timed wait:** use **offer(e, timeout, unit)**, then return an error or retry under a bounded policy.
3. **No wait:** use **offer(e)** and handle false, e.g., reject the request or record state for later reprocessing.

~~~java
import java.util.concurrent.TimeUnit;

boolean accepted = queue.offer(
        task, 250, TimeUnit.MILLISECONDS);

if (!accepted) {
    // Queue is overloaded per timeout policy;
    // return feedback or route to a bounded retry mechanism.
}
~~~

Do not **silently drop tasks** when **offer()** returns false if the application has a zero-data-loss contract. Establish an explicit resolution: bounded retry, durable persistence, caller error reporting, or load shedding elsewhere.

### remainingCapacity() does not reserve space

~~~java
if (queue.remainingCapacity() > 0) {
    // No guarantee another thread won't take the slot before put/offer.
}
~~~

Call **offer()** or **put()** directly instead of checking then acting under the assumption that both steps are atomic.

## 17. Producer–consumer pattern with BlockingQueue

Each producer creates work and places it on the queue. One or more consumers take work to process:

~~~text
 Producer A ----\
                 \
 Producer B ------> BlockingQueue (capacity N)
                 /             |
 Producer C ----/              v
                          Consumer 1
                          Consumer 2
~~~

Benefits:

- Producers and consumers do not need to call each other directly.
- Pending task count is controlled if the queue is bounded.
- Consumers can call **take()** to wait without writing manual busy loops.
- Multiple threads can access the queue without separate locks for normal queue operations.

Still, you need a **shutdown protocol** and a **policy for failed task processing**. Putting a task on the queue does not guarantee successful completion; if the process terminates or a consumer throws an error, work may remain unfinished.

## 18. Complete example: two consumers, bounded queue, and ConcurrentHashMap

The following example uses stable APIs on Java 27:

- **ArrayBlockingQueue** with capacity 3 to limit queued tasks.
- Two **virtual threads** acting as consumers.
- **ConcurrentHashMap<String, LongAdder>** counting processed tasks by category.
- A dedicated **Stop** message, avoiding null as a "poison pill."
- After consumers have **join()**-ed, the program prints deterministic final totals.

Save as **WorkQueueDemo.java**:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class WorkQueueDemo {
    private WorkQueueDemo() {}

    private sealed interface Message permits Job, Stop {}

    private record Job(String category) implements Message {}

    private enum Stop implements Message {
        INSTANCE
    }

    private static void consume(
            BlockingQueue<Message> queue,
            ConcurrentHashMap<String, LongAdder> totals) {

        try {
            while (true) {
                Message message = queue.take();

                if (message == Stop.INSTANCE) {
                    return;
                }

                Job job = (Job) message;

                totals.computeIfAbsent(
                        job.category(),
                        ignored -> new LongAdder()
                ).increment();
            }
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        BlockingQueue<Message> queue = new ArrayBlockingQueue<>(3);

        ConcurrentHashMap<String, LongAdder> totals =
                new ConcurrentHashMap<>();

        Thread first = Thread.ofVirtual()
                .name("consumer-1")
                .start(() -> consume(queue, totals));

        Thread second = Thread.ofVirtual()
                .name("consumer-2")
                .start(() -> consume(queue, totals));

        String[] jobs = {
                "email", "audit", "email",
                "report", "audit", "email"
        };

        for (String category : jobs) {
            queue.put(new Job(category));
        }

        // Two consumers => send two stop signals.
        queue.put(Stop.INSTANCE);
        queue.put(Stop.INSTANCE);

        first.join();
        second.join();

        System.out.println("email=" + totals.get("email").sum());
        System.out.println("audit=" + totals.get("audit").sum());
        System.out.println("report=" + totals.get("report").sum());
    }
}
~~~

Output:

~~~text
email=3
audit=2
report=1
~~~

**Mechanism explanation:**

1. The producer in **main()** calls **put()**. If the queue fills up, main waits until consumers take tasks.
2. Both consumers call **take()** to receive Messages. The queue delivers each taken element to **one consumer**, not broadcasting copies to both.
3. **Job** and **Stop** are distinct variants of a sealed interface, avoiding special strings that could collide with business data.
4. Upon seeing **Stop.INSTANCE**, a consumer exits its loop. With two consumers, the producer sends **two Stop items**.
5. **computeIfAbsent()** ensures each category has one shared LongAdder; **increment()** supports concurrent increments.
6. **join()** waits for both consumers to terminate. Only afterward is **sum()** called to print final results with no remaining concurrent consumer updates.
7. Virtual threads are Java's modern threading mechanism suited for many I/O-waiting tasks; **they do not alter collection safety**. This example uses virtual threads simply to demonstrate compatibility with BlockingQueue.

The example is intentionally simple: tasks only increment counters without real I/O or business errors. If the **main** thread is interrupted between sending tasks and Stop signals, a real application needs controlled cancellation/shutdown to avoid leaving consumers waiting forever. With real tasks, you must also define retries, dead-lettering, processing order, and work-loss tolerance on shutdown.

## 19. Stopping consumers: interruption, stop flags, and poison pills

**BlockingQueue has no standard close().** A consumer blocked in **take()** can wait indefinitely if no producers remain and no stop mechanism exists.

### Approach 1: using interruption

~~~java
Thread consumer = Thread.ofVirtual().start(() -> {
    try {
        while (true) {
            String work = queue.take();
            System.out.println("Work: " + work);
        }
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
    }
});

// At the stop control site:
consumer.interrupt();
~~~

A waiting **take()** call can be woken via **InterruptedException**. When a method decides not to propagate the exception, it should normally restore the interrupt status with **Thread.currentThread().interrupt()**, then exit or escalate cancellation upward.

Avoid this loop:

~~~java
// Flawed cancellation design:
// while (true) {
//     try {
//         process(queue.take());
//     } catch (InterruptedException ignored) {
//         // Ignores cancellation and keeps waiting forever.
//     }
// }
~~~

If intentionally continuing after an interrupt, have an explicit policy; accidentally swallowing cancellation signals makes programs hard to shut down.

### Approach 2: poison pill or termination message

**WorkQueueDemo** used **Stop.INSTANCE**. With multiple consumers, enough signals or an alternative termination protocol must ensure every consumer knows when to stop.

Points to consider:

- Send termination messages **after** all relevant producers have finished submitting tasks to process.
- Never confuse a termination signal with valid business data.
- If a consumer can die from an unhandled error, sending N poison pills does not automatically guarantee all remaining consumers stop.
- With bounded queues, sending a poison pill can itself block if the queue is full; shutdown paths must be designed to avoid deadlock.
- With multiple active producers, one producer sending Stop prematurely can cause consumers to exit while other producers still have tasks.

### Approach 3: poll(timeout) with a stop signal

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean running = new AtomicBoolean(true);

while (running.get()) {
    String work = queue.poll(200, TimeUnit.MILLISECONDS);

    if (work != null) {
        process(work);
    }
}
~~~

This pattern assumes **queue** and **process(...)** already exist, and the loop sits inside a method that handles or declares **InterruptedException**. When another thread sets **running.set(false)**, the consumer notices on a subsequent wakeup.

**AtomicBoolean** safely shares the stop flag across threads, though this loop does not automatically guarantee draining remaining queued tasks before exiting. Define the goal: stop immediately or drain backlog.

## 20. Memory consistency and data visibility rules

The contracts of concurrent structures cover not only avoiding exceptions, but also the **Java Memory Model**.

For example, **BlockingQueue** provides important memory consistency guarantees: actions in a producer thread occurring **before placing an object into a BlockingQueue** are guaranteed to *happen-before* actions subsequent to **accessing or removing that object** from the queue in another thread, per the API contract.

Consequently, the following task handoff is a safe exchange pattern when used properly:

~~~java
record Task(String text) {}

BlockingQueue<Task> queue = new ArrayBlockingQueue<>(10);

// Producer:
queue.put(new Task("ready"));

// Consumer:
Task task = queue.take();
System.out.println(task.text());
~~~

Yet that rule **does not make a Task with unsynchronized mutable fields safe for arbitrary mutations after queueing**. The straightforward design is creating an immutable object and not mutating its state after publication.

For **ConcurrentHashMap**, its synchronization rules guarantee that when a thread reads a value placed into the Map via an appropriate path, the value's published state has the required happens-before relationship with that read. Still, subsequent updates to mutable fields inside the value must be protected under the value's own contract.

### Thread.join() to await completion

~~~java
Thread worker = Thread.ofVirtual().start(() -> {
    // Write data to be published.
});

worker.join();

// After join succeeds, actions of the worker
// happen-before subsequent actions of this thread.
~~~

When reading final task results, **join()** or an equivalent completion synchronization mechanism establishes the necessary ordering and visibility.

Do not use **Thread.sleep(...)** as a "wait just to be sure" substitute for synchronization: a fixed sleep does not prove another thread finished.

## 21. Testing concurrent collections

Race conditions rarely show up when running single-threaded or adding a few **sleep()** calls. Use **CountDownLatch** to coordinate threads starting work and verify outcomes.

Standalone example **ConcurrentCounterTest.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;

public class ConcurrentCounterTest {
    public static void main(String[] args)
            throws InterruptedException {

        int workers = 4;
        int incrementsPerWorker = 1_000;

        ConcurrentHashMap<String, Integer> counts =
                new ConcurrentHashMap<>();

        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);

        List<Thread> threads = new ArrayList<>();

        for (int i = 0; i < workers; i++) {
            Thread worker = Thread.ofPlatform().start(() -> {
                ready.countDown();

                try {
                    start.await();

                    for (int j = 0; j < incrementsPerWorker; j++) {
                        counts.merge("event", 1, Integer::sum);
                    }
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                }
            });

            threads.add(worker);
        }

        ready.await();
        start.countDown();

        for (Thread worker : threads) {
            worker.join();
        }

        int actual = counts.getOrDefault("event", 0);
        int expected = workers * incrementsPerWorker;

        System.out.println("expected=" + expected);
        System.out.println("actual=" + actual);
    }
}
~~~

Output without unintended interrupts:

~~~text
expected=4000
actual=4000
~~~

**CountDownLatch** holds workers at a shared starting gate, increasing concurrent contention; it does not guarantee all threads execute each step at the exact same instant.

Here, **merge()** updates atomically per key. After **join()** completes, the checked value reflects all uninterrupted worker increments. Writing the same test with **get() + put()** can expose lost updates, though whether a race manifests in any single run still depends on execution scheduling.

### What else should be tested?

- Multiple threads updating the same key.
- Multiple keys updated concurrently.
- Producer faster than consumer and a full queue.
- Consumer waiting on an empty queue.
- Timeouts with **offer/poll**.
- Interrupts while threads are waiting.
- System shutdown while tasks remain queued.
- Task failures, retries, and duplicate handling.
- Not assuming ordering guarantees beyond what the structure actually provides.

Concurrency tests should focus on **invariants and contracts**, not exact log-line ordering across threads.

## 22. Common design mistakes

| Mistake | Problem | Improvement |
|---|---|---|
| Using **HashMap** for concurrent writes by multiple threads | No suitable concurrent update contract | Choose ConcurrentHashMap or synchronize at an appropriate boundary |
| Using **get() + put()** to increment counters | Lost updates because two calls are non-atomic | Use **merge/compute** or **LongAdder** |
| Assuming values inside ConcurrentHashMap are automatically thread-safe | Only the Map is protected per Map contract | Use immutable/atomic/concurrent values |
| Inserting **null** into ConcurrentHashMap or BlockingQueue | Neither accepts null | Model absent states explicitly |
| Using **size()** as an exact coordination condition | Size may change immediately or be an estimate | Use atomic operations, latches, or business protocols |
| Treating ConcurrentHashMap's iterator as a snapshot | Iterator is weakly consistent | Design a dedicated mechanism if consistent snapshots are needed |
| Using CopyOnWriteArrayList under continuous writes | Array-copy cost on modifications | Choose a structure suited to the workload |
| Using ConcurrentLinkedQueue while expecting **take()** | Non-blocking queues lack take | Use BlockingQueue when waiting is required |
| Using unbounded queues with fast producers | Backlog can grow and exhaust memory | Choose bounded queues and backpressure |
| Ignoring a false return from **offer()** | Tasks can be silently lost | Handle rejection, retry, or persist durably |
| Checking **remainingCapacity()** then inserting | Race between check and action | Call **offer/put** directly |
| Catching **InterruptedException** and ignoring it | Hard to shut down the system | Respect cancellation; restore interrupt or propagate |
| Assuming BlockingQueue has **close()** | API lacks a standard close | Design a shutdown protocol |
| Sending one poison pill for multiple consumers | Some consumers keep waiting | Send enough signals or use another stop mechanism |
| Sending Stop while other producers are still active | Consumers may exit prematurely | Define clear termination criteria across all producers |
| Using **Thread.sleep()** to await results | Does not prove task completion | Use **join()**, Futures, or completion synchronization |
| Using virtual threads to "fix" race conditions | Thread type does not alter shared-data contracts | Use proper concurrent structures and synchronization protocols |
| Doing long-blocking I/O in remapping functions | Can hurt throughput and create cyclic dependencies | Separate fast computation from I/O; design async caching separately |

## 23. Data structure selection checklist

Before introducing a collection into concurrent code, answer:

1. How many **threads** access it concurrently, and are they mostly reading or writing?
2. Do you need a **key-based Map**, **Set**, **ordered List**, **Deque**, or **work handoff queue**?
3. Must atomicity cover **individual calls**, **a single key**, or **multiple steps across multiple keys**?
4. Are values mutable? If so, what internal mechanism protects them?
5. Do you need a **consistent snapshot**, or is a weakly consistent iterator sufficient?
6. Is **key ordering**, **priority ordering**, or **FIFO** required?
7. Can producers generate data faster than consumers over sustained periods?
8. When a queue is full, should producers **block**, **time out**, **reject**, or **retry**?
9. If consumers wait indefinitely or threads are interrupted, how does the application stop?
10. With multiple consumers, are stop signals sufficient and timed properly?
11. Can queued work fail or require retries? How are duplicates and task losses handled?
12. Are **size()/isEmpty()/remainingCapacity()** being used unsafely as coordination conditions?
13. Must data survive process termination? If so, in-memory collections do not replace durable storage.
14. Have races, timeouts, interrupts, shutdown, and overload/backpressure been tested under realistic workloads?

## Conclusion

**ConcurrentHashMap** fits Maps accessed and updated by many threads, especially when **putIfAbsent**, **compute**, or **merge** express the exact per-key atomicity required. **LongAdder** is a common choice for heavily updated counters; **CopyOnWriteArrayList**, **ConcurrentLinkedQueue**, and **ConcurrentSkipListMap** serve distinct access patterns.

**BlockingQueue** solves a different problem: producer–consumer coordination via blocking operations, timeouts, and optional capacity bounds for backpressure. The queue protects its own access operations per its contract, but does not automatically handle shutdown, retries, task loss, or business-level transactions.

In Java 27, choose based on **required atomicity granularity, visibility rules, read/write frequency, capacity, and task lifecycle protocols**. Using the right concurrent collection is often simpler than manual locking, yet ultimate correctness always depends on the contract **of the entire business operation**, not merely the collection's class name.
