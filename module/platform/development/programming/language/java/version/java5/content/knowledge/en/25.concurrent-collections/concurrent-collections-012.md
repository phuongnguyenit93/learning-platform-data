# Selecting Concurrent Collections by Read/Write Ratio and Ordering

## 1. There is no single concurrent collection suitable for every workload

When multiple threads concurrently read and update data, choosing a collection just because its name contains "Concurrent" is not enough. Each structure is optimized for a different access pattern: some suit maps that are concurrently read and written, some suit nearly read-only lists, some maintain sorted key order, and some are used for passing messages between producers and consumers.

The decision should start with two questions:

1. **What is the read/write ratio?** Is data read continuously while rarely changing, or do many threads update it frequently?
2. **What ordering must be preserved?** No ordering needed, ordering by key, by FIFO, by list index, or by insertion time?

Only then should you consider data size, types of atomic operations, traversal style, memory limits, backpressure, and cost when contention rises.

The concurrent utilities foundation was introduced in Java 5 and remains a vital part of modern Java. `ConcurrentHashMap`, `CopyOnWriteArrayList`, `CopyOnWriteArraySet`, `ConcurrentLinkedQueue`, and `BlockingQueue` belong to the Java 5 foundation; `ConcurrentSkipListMap` and `ConcurrentSkipListSet` were added in Java 6. Several convenient APIs presented in this lesson such as `computeIfAbsent`, `ConcurrentHashMap.newKeySet()`, and `LongAdder` belong to Java 8. These APIs remain supported in modern Java. This lesson focuses on practical choices; `Hashtable` and `Vector` are not the focus of new designs.

After this lesson, you will be able to:

- Classify workloads by read/write ratio and ordering requirements.
- Choose an appropriate concurrent map, set, list, or queue.
- Distinguish FIFO ordering, sorted key ordering, index ordering, and collections that make no ordering guarantees.
- Understand weakly consistent iterators and snapshot iterators.
- Use atomic operations such as `putIfAbsent`, `replace`, `remove(key, value)`, and modern mapping APIs.
- Recognize when a concurrent collection is insufficient to protect multi-operation invariants.
- Weigh memory, contention, queue capacity, and backpressure.
- Validate choices using benchmarks representative of real load.

## 2. Criteria to determine before choosing

The read/write ratio is very important, though not the only criterion. Two workloads both having 95% reads may still require different structures if one workload needs key ordering and the other only needs fast lookup.

| Criterion | Question to answer | Impact on selection |
| --- | --- | --- |
| Read/write ratio | How many get/contains calls vs. put/remove calls? | Read-mostly may fit CopyOnWrite; mixed read/write usually considers ConcurrentHashMap |
| Ordering | Is FIFO, insertion order, sorted key, or index order needed? | Choose queue, skip-list, list, or unordered structure |
| Atomic operation | Need to update one key or multiple keys simultaneously? | Concurrent maps support atomic operations within defined scopes; multi-key invariants need additional synchronization |
| Iteration semantics | Need a fixed snapshot or accept seeing data changes during traversal? | Copy-on-write gives snapshot iterators; most concurrent collections use weakly consistent iterators |
| Data size | Does the collection usually have dozens of elements or millions? | Copy-on-write is very costly for writes on large lists; queues/maps must account for heap |
| Contention | Do many threads write to the same key or to independent keys? | Contention on a hot key can become a bottleneck even when the map supports concurrency |
| Backpressure | Can producers be faster than consumers? | Choose a bounded BlockingQueue or another limiting mechanism |
| Null semantics | Does the application use null as a valid value? | Many concurrent maps/queues forbid null to avoid ambiguity when querying |
| Failure model | Can elements be reprocessed or do operations have side effects? | Requires idempotency, retries, and transactions outside the collection |

A useful rule: **choose according to the dominant operations and the data contract that must be upheld**, then measure performance. Do not choose based solely on a single read/write ratio number while ignoring ordering, iteration, and atomicity.

## 3. Quick selection map

| Primary need | Typically suitable choice | Ordering/iteration | Costs to note |
| --- | --- | --- | --- |
| Map for concurrent lookup and updates, no ordering needed | `ConcurrentHashMap` | No ordering guaranteed; weakly consistent iterator | Contention when multiple threads update the same key or hot data region |
| Map needing sorted keys and range queries | `ConcurrentSkipListMap` | Sorted by natural order/comparator; weakly consistent iterator | Operations typically have logarithmic cost |
| Set needing concurrently sorted elements | `ConcurrentSkipListSet` | Sorted; weakly consistent iterator | Cost of maintaining order on additions/removals |
| Very read-heavy, very write-rare list; readers need a snapshot when traversing | `CopyOnWriteArrayList` | Preserves index order; snapshot iterator | Each write usually copies the array, costing O(n) |
| Read-mostly set, rarely changing | `CopyOnWriteArraySet` | Traverses over a snapshot | Additions/removals can cost O(n) and element comparisons |
| FIFO queue without blocking when retrieving | `ConcurrentLinkedQueue` | FIFO; weakly consistent iterator | Unbounded; size() is unsuitable for load control |
| Producer-consumer needing waiting and bounded backlog | `ArrayBlockingQueue` or bounded `LinkedBlockingQueue` | FIFO | put/offer may wait or reject when full |
| Producer-consumer needing priority | `PriorityBlockingQueue` | By priority/comparator, not FIFO | Unbounded with standard constructors |
| Direct handoff between producer and consumer | `SynchronousQueue` | Stores no elements | Each transfer requires a receiving party to handshake |

This table is a starting point, not an absolute performance ranking. JVM configuration, core count, thread count, key distribution, collection size, and contention rate can all alter results.

## 4. ConcurrentHashMap: the common choice for concurrently accessed maps

`ConcurrentHashMap<K, V>` fits when many threads need to look up, insert, replace, or remove mappings without maintaining element order. It is usually the first choice for internal caches, registries, per-key counters, and shared state tables.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class ConcurrentMapExample {
    private final ConcurrentMap<String, Integer> values =
            new ConcurrentHashMap<String, Integer>();

    public void register(String key, Integer value) {
        Integer previous = values.putIfAbsent(key, value);
        if (previous == null) {
            System.out.println("registered");
        } else {
            System.out.println("already exists");
        }
    }

    public Integer find(String key) {
        return values.get(key);
    }

    public boolean replace(String key, Integer expected, Integer next) {
        return values.replace(key, expected, next);
    }
}
~~~

Key characteristics to remember:

- Read accesses typically do not need to lock the entire map and can proceed concurrently with updates.
- Multiple update operations can proceed concurrently, though contention on the same key or hot region still has a cost.
- No iteration order is guaranteed.
- Iterators are weakly consistent: they do not throw `ConcurrentModificationException` merely because the map changes, may reflect some updates occurring during traversal, and are not fixed snapshots.
- Neither null keys nor null values are allowed.
- The map's atomic operations protect only the scope specified by each method's contract.

Do not use ConcurrentHashMap if business logic requires iterating in ascending key order; using `ConcurrentSkipListMap` expresses the ordering requirement more clearly. Also do not use it as a transaction engine across multiple mappings.

## 5. ConcurrentSkipListMap and ConcurrentSkipListSet: when sorted order is needed

`ConcurrentSkipListMap<K, V>` implements `ConcurrentNavigableMap`. Keys are maintained according to natural ordering or a comparator. It is suitable when an application needs both concurrent access and range queries, finding nearest keys, or ascending/descending traversal.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

public final class OrderedConcurrentMapExample {
    private final ConcurrentNavigableMap<Long, String> events =
            new ConcurrentSkipListMap<Long, String>();

    public void add(long timestamp, String event) {
        events.put(Long.valueOf(timestamp), event);
    }

    public void printRange(long from, long to) {
        for (Map.Entry<Long, String> entry :
                events.subMap(Long.valueOf(from), true,
                              Long.valueOf(to), true).entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
~~~

APIs such as `firstKey`, `lastKey`, `lowerKey`, `floorKey`, `ceilingKey`, `higherKey`, and `subMap` enable ordered queries without copying and sorting the entire map.

`ConcurrentSkipListSet<E>` provides a similar option for a sorted set of unique elements.

Trade-offs:

- Search, insertion, and deletion typically have expected logarithmic complexity.
- Maintaining order makes update operations generally more expensive than hash maps that do not require ordering.
- Iterators are weakly consistent, not snapshots.
- Keys must have a consistent comparison order; a comparator inconsistent with equality can make map/set semantics hard to predict.
- ConcurrentSkipListMap does not allow null keys/values; ConcurrentSkipListSet also does not accept null per its sorting semantics.

Choose skip-list structures when ordering is a functional requirement: price-level books, event schedules by timestamp, indexes by score, or registries needing range queries. If you only need get by key and do not need ordering, ConcurrentHashMap is usually simpler.

## 6. CopyOnWriteArrayList: a read-mostly list

`CopyOnWriteArrayList<E>` fits when the number of reads and traversals vastly exceeds the number of additions/removals. Each write creates a new backing array containing the post-update state; readers holding an old iterator continue traversing the snapshot array unaffected by new writes.

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public final class ListenerRegistry {
    private final CopyOnWriteArrayList<String> listeners =
            new CopyOnWriteArrayList<String>();

    public void register(String listener) {
        listeners.addIfAbsent(listener);
    }

    public void notifyListeners() {
        Iterator<String> iterator = listeners.iterator();
        while (iterator.hasNext()) {
            notifyOne(iterator.next());
        }
    }

    private void notifyOne(String listener) {
        System.out.println("notify " + listener);
    }
}
~~~

Benefits:

- Reading by index and traversing snapshots require no external locks.
- Iterators do not throw ConcurrentModificationException due to concurrent updates.
- Readers see a stable snapshot from the time the iterator was created.
- Fits listener registries, rarely changing configurations, small subscriber lists, and read-mostly routing tables.

Costs:

- Adding, removing, or replacing an element creates an array copy, typically O(n).
- Multiple concurrent writers may contend on the write path.
- Snapshot iterators do not see elements added after the iterator was created.
- Iterator modification methods such as remove/set/add are not supported.
- The snapshot array holds references to elements until old iterators are no longer used; long-lived snapshots can retain objects longer than expected.

Do not use CopyOnWriteArrayList for logs, queues, or lists with millions of elements that are frequently updated. The high read ratio must be large enough and the list size small enough for copying costs to be acceptable.

## 7. CopyOnWriteArraySet: small and very rarely changing sets

`CopyOnWriteArraySet<E>` uses the copy-on-write foundation to provide a concurrently safe Set. It is useful for small sets that are frequently traversed and rarely added to/removed from, such as lists of components registered to receive notifications.

~~~java
import java.util.concurrent.CopyOnWriteArraySet;

public final class ActiveClients {
    private final CopyOnWriteArraySet<String> clients =
            new CopyOnWriteArraySet<String>();

    public void connect(String id) {
        clients.add(id);
    }

    public void disconnect(String id) {
        clients.remove(id);
    }

    public void broadcastStatus() {
        for (String id : clients) {
            System.out.println("status for " + id);
        }
    }
}
~~~

Each iterator traverses a snapshot; modifications after iterator creation do not alter the elements seen by that iterator. Adding requires determining whether the element already exists and can cost O(n) because existing elements must be checked before creating a new array.

If the set is large or updated frequently, consider `ConcurrentHashMap.newKeySet()` or `ConcurrentSkipListSet` if sorted order is needed. `ConcurrentHashMap.newKeySet()` is a convenient API available since Java 8; on older runtimes, ConcurrentHashMap with a dummy value or a baseline-compatible abstraction can be used. Do not apply copy-on-write to large sets merely because snapshot iterators are convenient.

## 8. ConcurrentLinkedQueue: non-blocking FIFO, unbounded capacity

`ConcurrentLinkedQueue<E>` is a concurrently safe FIFO queue suitable when producers and consumers need to enqueue/dequeue without retrieval operations blocking like BlockingQueue.

~~~java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

public final class PendingEvents {
    private final Queue<String> queue =
            new ConcurrentLinkedQueue<String>();

    public void publish(String event) {
        queue.offer(event);
    }

    public String pollNext() {
        return queue.poll();
    }
}
~~~

Characteristics:

- Preserves FIFO order according to enqueue order established by the queue.
- `offer` and `poll` do not wait for space or elements.
- Iterators are weakly consistent, not snapshots.
- Null is not allowed because null is used to represent an empty queue in poll/peek operations.
- Has no bounded capacity; if producers are faster than consumers, the backlog can grow until out of memory.
- `size()` must traverse nodes and may not reflect an exact snapshot when the queue changes concurrently; do not use it as an admission control mechanism.

Choose ConcurrentLinkedQueue when you want a non-blocking FIFO queue and the system has another load-limiting mechanism. If consumers need to wait for elements to arrive, producers need to wait when the queue is full, or backpressure is needed, choose BlockingQueue.

## 9. BlockingQueue: when waiting and backpressure are needed

`BlockingQueue<E>` fits the producer-consumer model. It adds waiting operations:

- `put(e)` waits when a bounded queue is full.
- `take()` waits when the queue is empty.
- `offer(e, timeout, unit)` waits up to a timeout to insert an element.
- `poll(timeout, unit)` waits up to a timeout to retrieve an element.

Commonly used implementations:

| Implementation | Ordering | Capacity | When suitable |
| --- | --- | --- | --- |
| `ArrayBlockingQueue` | FIFO | Bounded, fixed | Need clear bounds on backlog and memory |
| `LinkedBlockingQueue` | FIFO | Can be bounded; default capacity is very large | Producer-consumer needing linked structure and configurable capacity |
| `PriorityBlockingQueue` | By comparator/priority | Unbounded with standard constructors | Processing tasks by priority level |
| `DelayQueue` | By delay expiration time | Unbounded with standard constructors | Retrieving only elements whose delay has expired |
| `SynchronousQueue` | Does not store a queue | Capacity of 0 in handoff terms | Producer and consumer hand off directly |

Bounded queue example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public final class WorkBuffer {
    private final BlockingQueue<String> queue =
            new ArrayBlockingQueue<String>(200);

    public boolean submit(String work) throws InterruptedException {
        return queue.offer(work, 100, TimeUnit.MILLISECONDS);
    }

    public String next() throws InterruptedException {
        return queue.take();
    }
}
~~~

When the queue is full, the producer receives false after 100 ms and can return an overload error, retry with backoff, or persist work to durable storage. This is more explicit backpressure than using an unbounded queue and letting the heap grow steadily.

Do not choose PriorityBlockingQueue if FIFO is required; also do not treat a very large default queue as a resource limit. Set capacity according to memory budget, processing speed, and acceptable wait times.

## 10. Understanding iterators: snapshot, weakly consistent, and fail-fast

Traversal semantics are a collection selection criterion independent of the read/write ratio.

| Iterator type | Examples | Meaning |
| --- | --- | --- |
| Snapshot | CopyOnWriteArrayList, CopyOnWriteArraySet | Traverses the array state at the time the iterator was created; does not see subsequent changes |
| Weakly consistent | ConcurrentHashMap, ConcurrentSkipListMap, ConcurrentLinkedQueue, BlockingQueue implementations | May reflect some concurrent changes; does not throw ConcurrentModificationException merely because the collection changes |
| Fail-fast best-effort | Standard ArrayList, HashMap | May throw ConcurrentModificationException when detecting structural modification outside the iterator; not a synchronization mechanism |

Weakly consistent does not mean the iterator returns random data or corrupts structure. It means the iterator is designed to continue traversing safely while the collection changes, without promising a fixed snapshot. If business logic needs a point-in-time consistent report, a snapshot/copy or synchronization is needed to establish clear read boundaries.

Snapshots also have costs. CopyOnWrite iterators retain the old array for as long as the iterator remains referenced; if many readers hold iterators for a long time, old arrays may not be reclaimed yet.

Do not use fail-fast exceptions as a way to detect races. They are only a best-effort detection mechanism of unsynchronized collections; a correct program must protect shared access using appropriate concurrency primitives.

## 11. Atomic operations on ConcurrentMap

A sequence of individually safe operations does not mean the sequence of multiple calls is atomic. Example:

~~~java
Integer value = map.get(key);
if (value == null) {
    map.put(key, initialValue);
}
~~~

Two threads can both read null and then both put. If you need "create mapping only if absent," use `putIfAbsent`:

~~~java
V previous = map.putIfAbsent(key, candidate);
if (previous == null) {
    // Thread này đã cài candidate cho key.
} else {
    // Mapping đã tồn tại; dùng previous.
}
~~~

Other conditional operations:

- `remove(key, value)` removes the mapping only if the key is currently mapped to the corresponding value.
- `replace(key, oldValue, newValue)` replaces if the mapping is still equal to oldValue.
- `replace(key, value)` replaces the value when the key already has a mapping.
- `putIfAbsent(key, value)` installs the mapping if the key is absent.

These methods are useful for conditional single-mapping updates. However, if invariants span multiple keys or multiple collections, ConcurrentMap does not automatically turn those operations into a transaction.

Since Java 8, `ConcurrentHashMap` and `ConcurrentMap` also offer methods such as `computeIfAbsent`, `compute`, `merge`, and `computeIfPresent`. They are useful for updating a mapping by key in one synchronized operation per the API contract. Mapping functions should be short, non-blocking, and should not update the same map in a way that causes recursion or deadlock.

## 12. Counters and accumulators: do not use get then put to increment numbers

The following snippet has a race:

~~~java
Integer current = counts.get(key);
counts.put(key, Integer.valueOf(current.intValue() + 1));
~~~

Two threads can read the same value and overwrite each other's result. Using ConcurrentHashMap does not make this read-modify-write atomic.

If an accurate counter per key is needed, an `AtomicLong` can be stored:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class KeyedCounter {
    private final ConcurrentHashMap<String, AtomicLong> counters =
            new ConcurrentHashMap<String, AtomicLong>();

    public long increment(String key) {
        AtomicLong counter = counters.get(key);

        if (counter == null) {
            AtomicLong candidate = new AtomicLong();
            AtomicLong existing =
                    counters.putIfAbsent(key, candidate);
            counter = (existing == null) ? candidate : existing;
        }

        return counter.incrementAndGet();
    }
}
~~~

This is a pattern compatible with basic ConcurrentHashMap/AtomicLong APIs. It uses putIfAbsent to select a single counter for the key; all threads then increment the same AtomicLong.

In Java 8+, `computeIfAbsent` can simplify the mapping initialization part:

~~~java
AtomicLong counter = counters.computeIfAbsent(
        key, new java.util.function.Function<String, AtomicLong>() {
            public AtomicLong apply(String value) {
                return new AtomicLong();
            }
        });
long result = counter.incrementAndGet();
~~~

For statistics updated by many threads that do not require an instantaneously consistent read on every increment, `LongAdder` typically offers better throughput than AtomicLong under high contention. It is read via `sum()`; the result of sum during concurrent updates is not a globally atomic snapshot. Choose based on semantics, not benchmarks alone.

Note that value objects inside ConcurrentHashMap must themselves be thread-safe if multiple threads mutate them concurrently. The map protects the key → value mapping, not mutable fields of the value.

## 13. When multi-operation invariants are needed, use locks at the business scope

A concurrent collection only guarantees the operations exposed by its API. For example, "check balance then deduct money" involves multiple steps and must be protected as a single unit. Storing accounts in ConcurrentHashMap does not automatically make that workflow atomic.

One option is per-account locking or a separate synchronization management structure:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;

public final class AccountRegistry {
    private final ConcurrentHashMap<String, Account> accounts =
            new ConcurrentHashMap<String, Account>();
    private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<String, ReentrantLock>();

    public boolean withdraw(String id, long amount) {
        ReentrantLock lock = lockFor(id);
        lock.lock();
        try {
            Account account = accounts.get(id);
            if (account == null || account.balance() < amount) {
                return false;
            }
            account.debit(amount);
            return true;
        } finally {
            lock.unlock();
        }
    }

    private ReentrantLock lockFor(String id) {
        ReentrantLock lock = locks.get(id);
        if (lock == null) {
            ReentrantLock candidate = new ReentrantLock();
            ReentrantLock existing = locks.putIfAbsent(id, candidate);
            lock = (existing == null) ? candidate : existing;
        }
        return lock;
    }

    public interface Account {
        long balance();
        void debit(long amount);
    }
}
~~~

The example illustrates per-key locking; a production implementation also needs to manage lock lifecycles, avoid removing locks while another thread holds/references them, validate amounts, and define semantics when multiple accounts must be updated in the same transaction.

If the entire collection needs protection under a single invariant, `ReentrantReadWriteLock` can be used: multiple readers can hold the read lock concurrently, while writers need the exclusive write lock. All access paths must adhere to the same lock; locking only writers while letting readers read outside the lock is insufficient. For read-mostly workloads with small data, an immutable snapshot published via a volatile reference is sometimes simpler.

## 14. Ordering to preserve: choose the right semantics

"Ordered" has several different meanings:

| Requirement | Suitable structure | What must not be inferred |
| --- | --- | --- |
| Ascending/descending key order | ConcurrentSkipListMap/Set | Not insertion order |
| FIFO by enqueue | ConcurrentLinkedQueue, ArrayBlockingQueue, LinkedBlockingQueue | Does not guarantee processing completion order with multiple consumers |
| Priority order | PriorityBlockingQueue | Not FIFO; equal-priority elements may have no stable order |
| Index order | CopyOnWriteArrayList | Iterator is a snapshot, does not reflect updates after creation |
| No ordering needed | ConcurrentHashMap | Iteration order is unstable and not guaranteed |

For example, a FIFO queue with three consumers may dequeue A, then B, then C, yet the consumer processing C finishes faster than A and completes first. If business logic requires completion order, you need a single sequential consumer, key-based partitioning, or a sequencing/commit mechanism at the processing layer.

ConcurrentHashMap cannot replace LinkedHashMap if business logic requires insertion order. If both insertion order and concurrent updates are needed, define the contract clearly and consider a specialized structure or lock protecting a standard map; do not naively pair a concurrent map with an ordering list without a synchronization protocol between the two structures.

## 15. Null rules and mutable values

Many concurrent maps and queues forbid null:

- ConcurrentHashMap does not accept null keys or null values.
- ConcurrentSkipListMap does not accept null keys/values.
- ConcurrentLinkedQueue and standard BlockingQueue implementations do not accept null elements.
- CopyOnWriteArrayList and CopyOnWriteArraySet can hold null per their collection semantics.

Forbidding null in maps/queues helps distinguish "no mapping/element present" from a valid null value. For example, `ConcurrentHashMap.get(key)` returning null can be interpreted as having no mapping for the key.

Do not use null as a "not yet loaded" signal in a concurrent map. Use a separate state/holder, a Future, or an explicit result type. For mutable values, remember:

- ConcurrentHashMap protects map structure and mapping operations per contract.
- AtomicReference/AtomicLong protect operations on the atomic variable itself.
- A value object with multiple fields needing its own invariants still requires synchronization.
- A CopyOnWriteArrayList snapshot only fixes the reference array, without freezing internal state of referenced objects.

If a list contains mutable objects and a thread mutates one of those objects, readers traversing the snapshot can still observe internal object changes according to that object's memory visibility rules. A snapshot iterator is not a deep copy.

## 16. Selection matrix by read/write ratio and ordering

| Read/write profile | Ordering | Initial suggestion | Why |
| --- | --- | --- | --- |
| Read-heavy, write-light | No order needed, lookup by key | ConcurrentHashMap | Fits shared maps with mixed reads/writes |
| Extremely read-heavy, small list, rare writes | Preserve index order and snapshot on traversal | CopyOnWriteArrayList | Readers traverse snapshots without external locks |
| Read-heavy, small set, rare updates | Set, snapshot iteration | CopyOnWriteArraySet | Simple for rarely changing registries |
| Mixed read/write, need sorted keys/range queries | Sorted order | ConcurrentSkipListMap/Set | Ordering is a core functional requirement |
| Many producers/consumers, no blocking needed | FIFO | ConcurrentLinkedQueue | Non-blocking handoff, though no capacity limit |
| Producers/consumers need to wait when empty/full | FIFO and bounded | ArrayBlockingQueue or LinkedBlockingQueue(capacity) | Provides backpressure |
| Continuous updates to the same key | No ordering needed | ConcurrentHashMap + atomic value/compute | Reduces lost updates with appropriate atomic operations |
| Multiple operations must be consistent together | Any required ordering | Collection + appropriate lock/transaction | Concurrent collections do not create multi-operation transactions |

Treat this as a shortlist for benchmarking. For instance, ConcurrentHashMap may fit better than ConcurrentSkipListMap when lookups dominate and ordering is unnecessary; however, if range queries are a primary requirement, sorting a copied list on every read can be more expensive than maintaining a sorted map.

## 17. Benchmark with real workloads, not just measuring get()

A benchmark that merely runs many get() calls on a pre-populated map is insufficient to pick a collection for a system with writers. Realistic load distributions must be simulated:

1. **Read/write ratio:** test multiple levels, e.g., 99/1, 90/10, 70/30, and 50/50.
2. **Thread count:** test from few threads up to expected production concurrency levels.
3. **Key distribution:** uniform or with a few hot keys; hot keys can sharply increase contention.
4. **Collection size:** test scales close to production data, including growth.
5. **Operation mix:** get, put, remove, iteration, range query, contains, and compound updates.
6. **Ordering:** measure the cost of maintaining sorted order or snapshot copies if the application actually needs them.
7. **Latency percentiles:** p50/p95/p99 and maximum, not just average throughput.
8. **Allocation/GC:** CopyOnWrite can allocate many new arrays; queues/maps also have distinct allocation profiles.
9. **Backpressure:** measure producer wait/rejection and queue depth when consumers slow down.
10. **Warm-up:** JIT and GC make early-phase results differ from steady state.

In Java, use JMH for controlled microbenchmarks when comparing structures. Avoid writing naive loops and taking wall-clock timings because JIT optimizations, dead-code elimination, and warm-up can skew results. Benchmarks must verify outcomes and use representative data; ultimately, measure inside the application under integrated load as well.

## 18. Common collection selection mistakes

| Wrong choice | Consequence | Adjustment |
| --- | --- | --- |
| Using CopyOnWriteArrayList for continuously updated lists | Heavy array copying and allocation | Pick a concurrent structure suited to the write rate |
| Using ConcurrentHashMap when sorted keys are required | No guaranteed key order | Use ConcurrentSkipListMap |
| Using ConcurrentLinkedQueue as a bounded buffer | Queue can grow without limit | Use a bounded BlockingQueue or admission control |
| Using PriorityBlockingQueue expecting FIFO | Tasks are taken by priority | Pick a FIFO queue or add sequence semantics |
| Using get then put to increment a counter | Lost updates | Appropriate AtomicLong/LongAdder or compute |
| Thinking a weakly consistent iterator is a snapshot | Reports may observe changes mid-traversal | Copy a snapshot or synchronize if a consistent point is required |
| Thinking CopyOnWrite snapshots deep-copy objects | Fields inside objects can still change | Use immutable objects or separate synchronization |
| Protecting only the map without protecting mutable values | Races inside value objects | Use atomics/locks for internal state |
| Using ConcurrentLinkedQueue's size() for admission control | Expensive and can become stale immediately | Use a bounded queue/permit/counter with a clear protocol |
| Thinking concurrent collections create multi-key transactions | Business invariants can be broken | Use locks, transactions, or partitioned design |
| Choosing a collection solely by read/write ratio | Ignores ordering, iteration, memory, and failures | Fully specify the workload before benchmarking |

## 19. Case study exercise

A service has three shared data structures:

- A registry of 40 listeners; listeners are registered or removed rarely, yet every event must traverse all listeners.
- A cache of 500,000 keys; many threads read and update mappings, no ordering needed.
- A queue of 10,000 jobs; producers can outpace consumers and must block or reject on overload.

**Questions:**

1. Which collection suits the listener registry? Why?
2. Which collection suits the cache? If values are concurrently incremented counters, what else is needed?
3. Which collection suits the job queue to cap the backlog?
4. If the cache needs to query all keys within a range, does the map choice change?
5. If a listener iterator is created before a new listener registers, will that iterator see the new listener?
6. If three consumers pull jobs in FIFO order, can job completion in enqueue order be guaranteed?
7. Why does a low queue size not necessarily mean the system has few jobs being processed?
8. If a consistent snapshot of the entire cache is needed for generating a report, is a weakly consistent iterator enough?

### Guided answers

1. CopyOnWriteArrayList or CopyOnWriteArraySet depending on whether duplicates are allowed; 40 listeners and rare writes fit read-mostly workloads.
2. ConcurrentHashMap; if values are counters, use AtomicLong/LongAdder or appropriate atomic updates. ConcurrentHashMap does not automatically make value objects thread-safe.
3. ArrayBlockingQueue or LinkedBlockingQueue with capacity 10,000; choose put/offer with timeout to express backpressure.
4. May switch to ConcurrentSkipListMap if range queries and sorted keys are frequent requirements; weigh update costs.
5. No, for a CopyOnWrite iterator created beforehand; the iterator traverses the old snapshot.
6. No. The queue may dequeue in FIFO order, yet multiple consumers process and complete out of that order.
7. Jobs may already have been dequeued and reside in in-flight batches/tasks; queue depth must be measured alongside active/in-flight work.
8. No. A snapshot/copy created under a synchronization protocol or another consistent snapshot mechanism is required.

## 20. Checklist before finalizing a collection

1. **Measure read/write ratio:** do average and burst ratios differ?
2. **Determine ordering:** FIFO, sorted key, index, insertion, or no ordering needed?
3. **Choose data type:** does map, set, list, or queue accurately reflect business operations?
4. **Define iteration:** does snapshot or weakly consistent meet requirements?
5. **Determine atomicity:** single-key operation or multi-key/multi-field invariant?
6. **Check values:** are mutable objects inside thread-safe?
7. **Bound memory:** are collections, queues, snapshots, and in-flight data bounded?
8. **Backpressure:** how do producers behave when consumers are slow?
9. **Null semantics:** does the API forbid null and is the application relying on null as a state?
10. **Ordering during processing:** is dequeue order enough or is completion/commit order needed?
11. **Contention:** are there hot keys or writers concentrated on the same data region?
12. **Benchmark:** have operation mix, thread count, key distribution, allocation, and latency percentiles been measured?
13. **Operations:** are metrics for queue depth, update rate, retries, rejections, and GC in place?
14. **Java baseline:** are the APIs used included in the target JDK runtime version?

Choosing a concurrent collection is choosing a contract for access, ordering, and data visibility when multiple threads operate simultaneously. ConcurrentHashMap fits mixed read/write maps without ordering; skip-lists serve sorted keys and range queries; copy-on-write suits read-mostly lists/sets needing snapshot iterators; concurrent queues serve producer-consumer workflows, among which bounded BlockingQueues help provide backpressure. When business operations exceed the atomic scope provided by the collection, add locks or transactions at the proper scope. Finally, benchmark with representative workloads to confirm the choice in modern Java.
