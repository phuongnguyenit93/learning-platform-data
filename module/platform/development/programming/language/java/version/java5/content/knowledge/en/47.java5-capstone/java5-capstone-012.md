# Comparing Data Protection with Locks, Atomics, and Concurrent Collections

When multiple threads read and update data concurrently, choose synchronization mechanisms based on the **invariants the application must uphold**. `Atomic` fits a single variable or an immutable state replaced via CAS; `Lock` fits when multiple steps or multiple fields must change as an in-memory transaction; concurrent collections protect container structure and API-guaranteed operations. None of these mechanisms automatically makes objects stored inside them thread-safe.

This lesson belongs to the **Comprehensive Practice** chapter of module `JAVA_VERSION_JAVA5`. The module organizes Java 5 foundations still practical in modern Java, including `Lock`, atomic variables, and concurrent collections. The content uses an inventory problem to compare correctness, scalability, contention cost, and testing. Only APIs applicable today are used; utilities added in later Java versions are noted explicitly.

## 1. Start from Invariants, Not from APIs

An invariant is a condition that must always hold for business state. For example, an inventory item has:

- `available`: quantity available to sell.
- `reserved`: quantity reserved for orders.
- `total`: total quantity under management.

Without stock receipts or shipments, the invariant may be:

\[
available \ge 0,\quad reserved \ge 0,\quad available + reserved = total
\]

Suppose two concurrent requests each reserve 7 units when only 10 remain in stock. The valid outcome is that only one request succeeds; the other must fail. If both threads read 10 and both write 3, the application could report success twice while only 3 units remain. That is a lost update and breaks the invariant.

Before picking a tool, answer:

1. How many variables must be read/updated together?
2. Does an operation need to be atomic on a single key or across multiple keys?
3. Must invariants hold across multiple objects or collections?
4. Is the load predominantly reads or writes? What is the expected contention level?
5. Are waiting, timeouts, cancellation, or multi-condition coordination needed?

## 2. Three Tool Groups Addressing Three Different Scopes

| Mechanism | Primary Protection Scope | Best Suited When | Limitations to Remember |
| --- | --- | --- | --- |
| `AtomicInteger`, `AtomicLong`, `AtomicReference` | A single value or state reference updated via CAS | Counters, sequences, flags, immutable state | Does not automatically protect invariants spanning multiple independent variables |
| `Lock`, `ReentrantLock`, `ReadWriteLock` | A critical section that may span multiple operations | Multiple fields must change together, operations need wait conditions | Must unlock properly; risk of contention or deadlock |
| `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `BlockingQueue`, and other concurrent collections | Collection structure and API-guaranteed operations | Registries, caches, queues, maps accessed by many threads | Does not make mutable objects inside thread-safe; separate operations do not form transactions |

APIs in `java.util.concurrent` were introduced in Java 5 and remain the foundation of modern Java concurrency. Several utilities were added in later versions, such as `LongAdder` and `ConcurrentHashMap` `compute` methods in Java 8.

## 3. Atomic: Updating a Single Value with CAS

CAS (compare-and-set) checks whether the current value still equals the value the thread read. If so, it replaces it with the new value atomically; if another thread updated it first, CAS fails and the caller must re-read and retry.

`AtomicInteger` fits a single quantity:

```java
private final AtomicInteger available = new AtomicInteger(10);

public boolean reserveOne() {
    for (;;) {
        int current = available.get();
        if (current <= 0) {
            return false;
        }
        if (available.compareAndSet(current, current - 1)) {
            return true;
        }
        // CAS thất bại: thread khác đã thay đổi số lượng.
        // Đọc lại và thử với trạng thái mới.
    }
}
```

With a single `available` variable, CAS preserves `available >= 0`: only the thread winning CAS deducts the quantity. No broad critical section lock is required around this operation.

## 4. CAS Loops Need Termination Conditions and Safe Arithmetic

A CAS loop may retry multiple times under high contention. Calculations must rely on the freshly read value, never on a stale snapshot. If the operation cannot succeed per business rules, check the condition before attempting CAS.

CAS retries do not guarantee a specific thread wins within a bounded number of attempts. Under high contention, many threads may repeatedly read and fail CAS, burning CPU. If the critical section is large or controlled waiting is needed, a lock can be simpler and more efficient.

Avoid arithmetic that can overflow without an explicit policy. For inventory quantities, reject negative or zero amounts and ensure valid ranges:

```java
public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    for (;;) {
        int current = available.get();
        if (current < quantity) {
            return false;
        }
        int updated = current - quantity;
        if (available.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

CAS solves atomicity of the updated variable. It does not record transaction history, guarantee a request is processed once across network retries, or replace business-layer idempotency keys.

## 5. When Is Atomic Insufficient?

Suppose inventory must update two fields simultaneously:

```java
available -= quantity;
reserved += quantity;
```

If both fields are separate atomic variables, each individual update is atomic yet the pair is not. An interleaving reader could observe `available` decreased before `reserved` increased, temporarily violating the invariant.

You cannot solve this merely by swapping each `int` for `AtomicInteger`. You must protect the multi-field operation with one shared mechanism, or encapsulate state inside an immutable object and swap a single reference.

## 6. AtomicReference for an Immutable State Object

`AtomicReference<T>` can manage a reference to an immutable object. When all fields to update reside in the same object, CAS swaps the reference atomically:

```java
final class StockState {
    final int available;
    final int reserved;

    StockState(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

private final AtomicReference<StockState> state =
    new AtomicReference<StockState>(new StockState(10, 0));

public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    for (;;) {
        StockState current = state.get();
        if (current.available < quantity) {
            return false;
        }

        StockState updated = new StockState(
            current.available - quantity,
            current.reserved + quantity
        );

        if (state.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

Both fields change together from the perspective of threads reading `state`: they see either the old object or the new object, never a half-updated object. The key requirement is that `StockState` must remain immutable after publication. If its fields point to mutable objects modified externally, `AtomicReference` alone is insufficient.

On the other hand, every successful update allocates a new state object; under high contention, failed CAS attempts create extra temporary allocations. Measure allocation and retries before choosing this pattern for write-heavy workloads.

## 7. AtomicReference and ABA

CAS normally compares the current reference against an expected reference. If state changes from A to B and back to A, CAS can see A again and succeed despite intermediate changes. This is the ABA problem.

When state semantics depend on history or versioning, embed a version into the state or use `AtomicStampedReference` to compare both reference and stamp. Not every CAS loop suffers from ABA; add versioning only when invariants must detect intermediate transitions.

## 8. Atomic Update Functions May Be Invoked Multiple Times

Methods like `updateAndGet`, `getAndUpdate`, and `accumulateAndGet` are convenient for CAS-based updates. When contention causes CAS to fail, the function may be re-invoked.

Consequently, update functions must have zero external side effects:

```java
AtomicInteger count = new AtomicInteger();
int newValue = count.updateAndGet(current -> current + 1);
```

Never send emails, write to a database, increment another counter, or publish messages inside the update lambda. If CAS retries, side effects can run multiple times even though only one state update commits.

## 9. LongAdder for High-Contention Writer Metrics

`LongAdder` is designed for statistical counters updated concurrently by many threads. It spreads contention across multiple cells and sums them on `sum()`:

```java
private final LongAdder requests = new LongAdder();

public void recordRequest() {
    requests.increment();
}

public long requestCountSnapshot() {
    return requests.sum();
}
```

This suits throughput metrics, request counts, or event counts. `sum()` during concurrent updates is not an atomic linearizable snapshot like `AtomicLong.get()`. Never use `LongAdder` for balances, inventory counts requiring exact checks, or any business invariant needing an instantaneously consistent value.

## 10. Locks Protect Multiple Operations as a Critical Section

When multiple fields must be read and updated together, `Lock` groups operations into a critical section:

```java
private final Lock lock = new ReentrantLock();
private int available = 10;
private int reserved = 0;

public boolean reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    lock.lock();
    try {
        if (available < quantity) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    } finally {
        lock.unlock();
    }
}
```

While holding the lock, other threads using the same lock cannot interleave between the two updates. The invariant `available + reserved` holds across the entire critical section for all threads obeying the same lock.

## 11. Why Must unlock Be Inside finally?

If code throws an exception or returns early before unlocking, the lock can remain held forever and block other threads from progressing. The standard pattern is:

```java
lock.lock();
try {
    // Đọc và cập nhật trạng thái được bảo vệ.
} finally {
    lock.unlock();
}
```

Only the thread that acquired the lock may unlock it. Never call `unlock()` when not holding the lock. Keep critical sections short; avoid calling networks, databases, uncontrolled callbacks, or awaiting external tasks while holding a lock.

## 12. Lock, synchronized, and Choosing Appropriately

`synchronized` remains a current Java synchronization mechanism. It fits simple critical sections with clear lexical scope and automatically releases the monitor when exiting the block/method, even on exceptions.

A `Lock` like `ReentrantLock` is useful when extra capabilities are needed:

- `tryLock()` to attempt lock acquisition without waiting indefinitely.
- `tryLock(timeout, unit)` to bound wait duration.
- `lockInterruptibly()` to allow cancellation if the thread is interrupted.
- `Condition` to manage multiple condition queues on one lock.
- Optional fairness policies in certain implementations.

Do not convert every `synchronized` block into `ReentrantLock` out of habit. Pick the simplest API that meets synchronization requirements.

## 13. tryLock and Timeouts

When an operation cannot wait indefinitely, `tryLock` enforces a deadline:

```java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
```

Timed methods can throw `InterruptedException`; callers must follow interrupt policy, usually propagating the exception or restoring interrupt status if caught without propagation. Lock timeout does not guarantee the entire request finishes within its deadline if post-lock code waits on other resources.

## 14. ReentrantReadWriteLock for Read-Heavy Workloads

`ReentrantReadWriteLock` provides a read lock allowing concurrent readers and a write lock excluding other readers and writers. It can help when:

- Reads are far more frequent than writes.
- Read critical sections are long enough that lock cost matters.
- Read data is shareable and writers are rare.

Do not assume a read-write lock is always faster than a `ReentrantLock`. For very short critical sections, read/write lock bookkeeping overhead can outweigh benefits. Benchmark under representative workloads and monitor writer starvation/fairness per configuration.

## 15. Condition for State Coordination

`Condition` lets threads wait for a predicate associated with a lock. For example, a consumer waiting for stock:

```java
private final Lock lock = new ReentrantLock();
private final Condition stockAvailable = lock.newCondition();
private int available;

public void awaitStock() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (available == 0) {
            stockAvailable.await();
        }
        available--;
    } finally {
        lock.unlock();
    }
}

public void addStock(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    lock.lock();
    try {
        available += quantity;
        stockAvailable.signalAll();
    } finally {
        lock.unlock();
    }
}
```

Always check the predicate inside a `while` loop, never `if`, because threads can experience spurious wakeups or the condition can change before the thread reacquires the lock. Call `signal()`/`signalAll()` after the related state has been updated under the same lock.

## 16. ConcurrentHashMap Protects Map Structure

`ConcurrentHashMap` allows concurrent map access by many threads without wrapping the entire map in an external lock for every basic operation:

```java
private final ConcurrentMap<String, String> sessions =
    new ConcurrentHashMap<String, String>();

public void register(String sessionId, String userId) {
    sessions.put(sessionId, userId);
}

public String findUser(String sessionId) {
    return sessions.get(sessionId);
}
```

Operations like `get`, `put`, `remove`, and `putIfAbsent` carry the map's concurrency guarantees. `ConcurrentHashMap` forbids `null` keys and values; this allows `null` to unambiguously indicate an absent mapping in query operations.

## 17. Use putIfAbsent Instead of Check-Then-Act

The pattern below is unsafe under concurrent execution:

```java
if (!sessions.containsKey(sessionId)) {
    sessions.put(sessionId, userId);
}
```

Two threads can both see the key absent and both call put, making the outcome depend on write ordering. Use a single atomic operation:

```java
String existing = sessions.putIfAbsent(sessionId, userId);
if (existing == null) {
    // Thread này đã thêm mapping.
} else {
    // Mapping đã tồn tại.
}
```

`putIfAbsent` turns the check-and-insert decision into a single map operation. If multiple keys must change or the map coordinates with external state, this operation does not create a transaction spanning those resources.

## 18. compute and computeIfAbsent per Key

Java 8 added methods such as `compute`, `computeIfAbsent`, `computeIfPresent`, and `merge` to `ConcurrentMap`/`ConcurrentHashMap`. They are useful when updating mappings per key:

```java
ConcurrentMap<String, AtomicInteger> stockBySku =
    new ConcurrentHashMap<String, AtomicInteger>();

AtomicInteger stock = stockBySku.computeIfAbsent(
    "SKU-100",
    sku -> new AtomicInteger(10)
);
```

`computeIfAbsent` guarantees installing the key's mapping per the map contract. Mapping functions should be short, simple, and never perform recursive updates on the same map. Never place slow I/O or business side effects inside the function.

## 19. Concurrent Collections Do Not Protect Mutable Objects Inside

The map below has a thread-safe structure, yet each stored `ArrayList` value remains mutable and not thread-safe:

```java
ConcurrentMap<String, List<String>> tags =
    new ConcurrentHashMap<String, List<String>>();
```

Two threads fetching the list for one key and calling `add()` can cause race conditions. Options:

- Use a concurrent collection as the value if operations fit, e.g., `CopyOnWriteArrayList` for read-heavy, write-rare workloads.
- Use a dedicated lock per value or around updates.
- Replace values with immutable objects and update via `compute`.
- Design data ownership so a single owner thread manages mutable state.

Container thread-safety and element thread-safety are two separate concerns.

## 20. Compound Operations Across Multiple Keys

Even though each `ConcurrentHashMap` operation is thread-safe, a sequence of operations may not be atomic:

```java
int from = balances.get(source).get();
int to = balances.get(target).get();
balances.get(source).set(from - amount);
balances.get(target).set(to + amount);
```

This code does not protect the total-balance invariant across two accounts. Other threads can read or update in between; using a concurrent map and atomic values does not turn a transfer into a transaction.

If the domain requires updating two accounts together, use a shared synchronization strategy—such as locking the pair of accounts in deterministic lock order, a ledger lock, or a data store transaction. Never treat concurrent collections as a replacement for transactions.

## 21. ConcurrentLinkedQueue and BlockingQueue

Choose a collection based on problem semantics:

| Collection | Characteristics | Example |
| --- | --- | --- |
| `ConcurrentLinkedQueue` | Non-blocking lock-free queue, unbounded capacity, thread-safe operations | Event queue when producers/consumers need not block on full/empty |
| `ArrayBlockingQueue` | Bounded queue, put/take can block | Capping backlog and applying backpressure |
| `LinkedBlockingQueue` | Optionally bounded or huge default capacity per constructor | Producer/consumer pipelines |
| `CopyOnWriteArrayList` | Copies internal array on every write; iterators read snapshots | Listener lists read frequently, modified rarely |

Never use an unbounded queue when producers outpace consumers over long periods if the system needs bounded memory. `BlockingQueue` expresses waiting on full/empty and backpressure explicitly.

## 22. Weakly Consistent Iterators and Snapshots

Iterators of many concurrent collections are weakly consistent: they do not throw `ConcurrentModificationException` merely because the map changes concurrently, and may reflect some updates occurring during traversal. They do not necessarily represent a single point-in-time snapshot.

If a report requires a consistent point-in-time view, construct a snapshot under a suitable synchronization strategy or use a data source with snapshot semantics. Never iterate over `ConcurrentHashMap` to assert a global invariant while writers are still modifying it.

## 23. Memory Visibility and Happens-Before

Synchronization does more than prevent simultaneous writes; it ensures visibility and operation ordering.

- Unlocking a `Lock` happens-before a subsequent successful lock on the same lock.
- Writing a volatile variable happens-before subsequent reads of that volatile per the Java Memory Model.
- Atomic variables carry memory effects defined by their APIs; CAS both updates atomically and establishes corresponding visibility guarantees.
- Concurrent collection operations have API-documented memory consistency effects; actions prior to inserting an object into the collection become visible to a thread removing that object.

Never rely on thread execution timing or log order to infer visibility. Use proper publication and synchronization mechanisms.

## 24. Choosing Lock Granularity

A global lock is simple yet can block unrelated keys. Overly fine-grained locks increase complexity and deadlock risk.

| Design | Advantage | Risk |
| --- | --- | --- |
| One lock for entire service | Easy to preserve wide invariants | High contention, limited throughput |
| One lock per SKU | Independent SKUs progress in parallel | Must manage lock lifecycle and multi-SKU ops |
| Striped locks | Bounded lock count, lower contention than global lock | Unrelated keys can hash to the same stripe |
| Atomic per value | Lock-free for independent updates | Hard to keep invariants across multiple values |
| Concurrent map + immutable value | Concurrent lookups and clean mapping updates | Multi-key updates still need coordination |

Choose granularity according to invariant scope. Never optimize contention before identifying the exact data scope requiring consistency.

## 25. Deadlock When Coordinating Multiple Locks

Deadlock can occur if thread A holds lock X and waits for Y while thread B holds Y and waits for X. When multiple resources must be locked, define a global ordering—for example, always lock by ascending account ID.

Preventive measures:

- Hold locks briefly.
- Never invoke callbacks or external code while holding locks.
- Use consistent lock acquisition ordering.
- Use `tryLock` with timeouts when appropriate and define clean rollback.
- Monitor thread dumps and lock contention in operations.

Timeouts alone do not solve deadlock if code mishandles partially acquired locks.

## 26. Lock Fairness and Throughput

`ReentrantLock` can be created with a fairness policy:

```java
Lock fairLock = new ReentrantLock(true);
Lock throughputLock = new ReentrantLock(false);
```

A fair lock tries to favor longer-waiting threads per the implementation's queue, yet can lower throughput and does not guarantee OS thread scheduling. A non-fair lock often lets a newly arriving thread acquire the lock ahead of queued threads, boosting throughput while risking longer waits for some threads.

Never enable fairness merely out of an intuitive desire for "fairness". Measure throughput and tail latency under representative contested loads.

## 27. CopyOnWriteArrayList for Read-Heavy Lists

`CopyOnWriteArrayList` creates a fresh copy of its internal array on updates. Iterators observe a snapshot from creation time and require no external lock while iterating:

```java
private final CopyOnWriteArrayList<Runnable> listeners =
    new CopyOnWriteArrayList<Runnable>();

public void addListener(Runnable listener) {
    listeners.add(listener);
}

public void notifyListeners() {
    for (Runnable listener : listeners) {
        listener.run();
    }
}
```

Suitable for listener registries with frequent reads/iterations and rare modifications. Unsuitable for large lists with frequent writes because every write copies the backing array. Listener callbacks also need their own error and duration policies; a thread-safe collection does not make arbitrary callbacks safe.

## 28. Illustrative Design: Inventory Item with One Lock

When the invariant spans `available` and `reserved`, a `ReentrantLock` is simple and easy to verify:

```java
public final class InventoryItem {
    private final Lock lock = new ReentrantLock();
    private int available;
    private int reserved;

    public InventoryItem(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = initialStock;
        this.reserved = 0;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        lock.lock();
        try {
            if (available < quantity) {
                return false;
            }
            available -= quantity;
            reserved += quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }

    public int[] snapshot() {
        lock.lock();
        try {
            return new int[] { available, reserved };
        } finally {
            lock.unlock();
        }
    }
}
```

`snapshot` also acquires the same lock so the two fields are never read at different points in time. The returned array is a fresh copy of two primitive values, so callers cannot mutate internal state.

## 29. Illustrative Design: Map of SKU to Atomic Counter

If each SKU only tracks an independent quantity and invariants never span multiple SKUs, a concurrent map paired with atomic values works well:

```java
public final class StockRegistry {
    private final ConcurrentMap<String, AtomicInteger> stockBySku =
        new ConcurrentHashMap<String, AtomicInteger>();

    public AtomicInteger registerIfAbsent(String sku, int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }

        AtomicInteger candidate = new AtomicInteger(initialStock);
        AtomicInteger existing = stockBySku.putIfAbsent(sku, candidate);
        return existing == null ? candidate : existing;
    }

    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        AtomicInteger stock = stockBySku.get(sku);
        if (stock == null) {
            return false;
        }

        for (;;) {
            int current = stock.get();
            if (current < quantity) {
                return false;
            }
            if (stock.compareAndSet(current, current - quantity)) {
                return true;
            }
        }
    }
}
```

The example returns `AtomicInteger` from `registerIfAbsent` for illustration; production APIs should avoid letting callers mutate counters arbitrarily. You can return a facade exposing only `reserve`, `getAvailable`, and allowed operations. `putIfAbsent` resolves races when registering the same SKU, while CAS protects that SKU's quantity.

## 30. When Must Multiple SKUs Be Coordinated?

An order spanning multiple SKUs needs to reserve all of them or none. Calling `reserve()` sequentially might reserve the first SKU and fail on the second; the application must roll back the already-reserved item. During rollback, other threads could observe intermediate states without shared coordination.

Design options:

- Use an order-transaction lock updating all SKUs inside one critical section.
- Acquire per-SKU locks in a fixed global order, check stock sufficiency, then update; roll back if needed.
- Move reservation into a database transaction when the database is the durable source of truth across multiple processes.
- Use a reservation state machine and idempotency keys to handle retries and network errors.

Atomics and concurrent maps protect individual in-JVM operations; they do not provide distributed transactions or durable transactions across process restarts.

## 31. Testing Race Conditions and Invariants

Concurrency tests must verify business results and invariants after multiple threads act concurrently:

1. Initialize inventory with a known quantity.
2. Spawn multiple concurrent workers calling reserve with total demand exceeding stock.
3. Count successful requests.
4. Confirm total reserved quantity does not exceed initial stock.
5. Check `available` is non-negative and `available + reserved` remains constant.
6. Repeat across multiple contention levels and multiple runs.

Use `CountDownLatch` or barriers so threads start nearly simultaneously; avoid tests that accidentally run sequentially due to scheduling.

## 32. Testing Multiple Approaches Under the Same Workload

Compare three implementations under the same contract:

| Implementation | Contract to Test |
| --- | --- |
| CAS on `AtomicInteger` | Never over-reserves stock; final counter exact |
| `ReentrantLock` protecting two fields | Invariant `available + reserved = total` always holds in locked snapshots |
| `ConcurrentHashMap` + atomic per SKU | Non-negative per SKU; per-SKU sum exact; no cross-SKU atomicity claimed |

Tests should include:

- Multiple threads updating the same key.
- Multiple threads updating independent keys.
- Concurrent registration of the same key.
- Snapshots taken while writers run.
- Zero, negative, or over-stock quantities.
- Exceptions inside critical sections and subsequent threads still acquiring the lock.
- Timeouts/interrupts while waiting on locks.

Never use `Thread.sleep()` to simulate desired race orderings; use latches/barriers and invariant assertions.

## 33. Benchmarking After Ensuring Data Correctness

Benchmarks must keep workload, data, thread counts, and read/write ratios constant. Measure throughput alongside latency percentiles; monitor allocation, CPU, and contention. A solution with high throughput yet poor tail latency or broken invariants is invalid.

JMH suits micro-comparing small JVM operations; end-to-end service benchmarks need load testing and real runtime observation. Run multiple forks and avoid concurrent measurements competing for CPU on the same host.

Never conclude concurrent collections are always faster than locks or atomics always beat every option. Outcomes depend on contention levels, critical section length, key count, workload, and JVM implementation.

## 34. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Atomic for independent variables sharing an invariant | Other threads observe half-updated states | Use a shared lock or immutable state via AtomicReference |
| Using `ConcurrentHashMap` and mutating values unsafely | Races inside values | Use thread-safe values, immutables, or locks |
| Using check-then-act with `containsKey` then `put` | Two threads both pass the check | Use `putIfAbsent` or `computeIfAbsent` |
| Assuming concurrent iterators are snapshots | Reports can mix different points in time | Build snapshots under a consistent strategy |
| Using LongAdder for business balances | `sum()` is not a linearizable snapshot during updates | Use AtomicLong or locks per invariant |
| Side effects inside CAS update lambdas | Side effects can execute repeatedly | Keep functions pure; run side effects after commit |
| Forgetting unlock in finally | Other threads can block indefinitely | Use try/finally |
| Performing I/O while holding a lock | Long critical sections, rising contention | Move I/O outside synchronized regions |
| Locking multiple resources without ordering | Deadlocks | Define a global lock order |
| Locks that are too coarse | Reduced throughput | Scope to invariant boundaries; measure before optimizing |
| Locks that are too fine | Hard to preserve cross-object invariants | Define transaction boundaries first |
| Confusing in-JVM atomicity with database transactions | Data loss on process crash or across instances | Use durable transactions/idempotency at storage layer |

## 35. Practical Exercises

### Exercise 1: Choosing Atomic or Lock

**Question:** A metric simply increments by one per request. Which mechanism fits?

**Answer:** `AtomicLong` or `LongAdder` depending on snapshot and contention needs. If instantaneous linearizable reads are needed, use `AtomicLong`; for high-writer metrics where aggregated snapshots suffice, consider `LongAdder`.

### Exercise 2: Protecting a Multi-Field Invariant

**Question:** Both `available` and `reserved` must update together. Are two separate `AtomicInteger`s enough?

**Answer:** No. Each variable is individually atomic, yet the paired update is not. Use a shared lock or an `AtomicReference` pointing to an immutable state object.

### Exercise 3: Concurrent Key Registration

**Question:** Why is `containsKey()` followed by `put()` unsafe?

**Answer:** Two threads can both observe the key missing. Use `putIfAbsent()` or `computeIfAbsent()` to make the per-key decision an atomic map operation.

### Exercise 4: Mutable Values

**Question:** Does `ConcurrentHashMap<String, ArrayList<String>>` make the `ArrayList`s thread-safe?

**Answer:** No. The map protects its own structure and map operations; inner lists need separate synchronization or replacement with suitable collections/values.

### Exercise 5: Transferring Between Two Accounts

**Question:** Each balance is an `AtomicLong` inside a `ConcurrentHashMap`. Is that enough for atomic money transfers?

**Answer:** No. The two balances can be observed in an intermediate state. Use a shared lock in deterministic order or a data store transaction.

### Exercise 6: CAS Update Function

**Question:** Should you send a message inside an `updateAndGet()` lambda?

**Answer:** No. The lambda may be re-invoked when CAS fails; side effects could repeat. Compute only the new value inside the lambda and emit messages after the update succeeds under an idempotent design.

### Exercise 7: Collection Iterators

**Question:** Does iterating a `ConcurrentHashMap` while writers update produce an exact point-in-time snapshot?

**Answer:** No. Iterators are weakly consistent; explicit snapshots or coordination are required if reports need a consistent point in time.

## 36. Selection Rules for Modern Java

1. Write down invariants and in-memory transaction boundaries before picking APIs.
2. Use atomic variables for a single independent value or an immutable state replaced via CAS.
3. Use `AtomicReference` when multiple fields can be packaged into one immutable object.
4. Use `LongAdder` for multi-writer metrics when linearizable snapshots are unnecessary.
5. Use `Lock` or `synchronized` when multiple operations must uphold a shared invariant.
6. Use `try/finally` to always release locks; consider timeouts/interrupts when cancellation is needed.
7. Use concurrent collections for container structure and API-protected operations.
8. Never assume mutable objects stored inside concurrent collections are automatically thread-safe.
9. Use `putIfAbsent`, `compute`, or atomic operations instead of check-then-act.
10. Never treat multiple map operations as a multi-key transaction.
11. Define lock ordering when acquiring multiple locks and keep critical sections brief.
12. Test invariants under contention, then benchmark under the same workload before choosing an approach.

`Atomic`, `Lock`, and concurrent collections complement one another. Choosing the right protection scope prevents data races, avoids over-broad locking, and keeps designs verifiable. For business state spanning multiple fields or resources, protect invariants at the right transaction boundary rather than merely swapping each variable for an atomic class.

## API Reference Documentation

- [Lock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [ReentrantLock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AtomicInteger — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [AtomicReference — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [LongAdder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [ConcurrentHashMap — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [BlockingQueue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java Concurrency Utilities](https://docs.oracle.com/en/java/javase/25/core/java-concurrency.html)
