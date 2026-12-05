# Choosing Synchronization Locks or Atomic Operations at the Appropriate Layer

In the **SPRING_DATA_KEY_VALUE** module, multiple requests or threads can concurrently read and update an entity through repositories, `KeyValueTemplate`, and a Map-backed adapter. `ConcurrentHashMap` helps the mapping structure withstand concurrent access, but a business workflow often consists of multiple steps such as reading a balance, checking conditions, and writing a new value. That sequence of operations does not automatically become atomic merely because the adapter uses a thread-safe Map.

When designing concurrent updates, choose a mechanism at the right scope: use atomic operations for a single key if provided by the backend; use synchronization locks inside the JVM when all writers reside in the same process; or use transactions, compare-and-set, or distributed locks in the backend when multiple instances update data concurrently. The choice depends on the sharing scope and the invariants the business logic must protect.

## 1. Distinguishing Thread-Safe, Atomic, and Transaction

These three concepts are related but not synonymous:

| Concept | Guarantee | Example |
|---|---|---|
| Thread-safe | Multiple threads access the structure or object in supported ways without corrupting internal state | `ConcurrentHashMap` for concurrent Map operations |
| Atomic operation | An operation is observed as an indivisible unit not interleaved by competing operations within the guaranteed scope | `ConcurrentHashMap.compute(key, ...)` updating one mapping |
| Transaction | A group of operations managed under guarantees such as commit/rollback and isolation supported by the backend | A transaction updating multiple records in a transactional database |

For example, `ConcurrentHashMap.put(key, value)` is a safe operation on the Map structure. However, the sequence `get` → check → `put` consists of multiple separate operations. Another thread can update the same key after the initial read and before the final write.

```text
Thread A                         Thread B
--------                         --------
Read quantity = 10
                                 Read quantity = 10
Check sufficient stock
                                 Check sufficient stock
Write quantity = 7
                                 Write quantity = 6

Final result: 6
One deduction was overwritten.
```

If the requests deduct 3 and 4 units respectively, the correct result should be 3. A result of 6 shows that the read-modify-write operation was not protected as a single unit.

## 2. Why Is ConcurrentHashMap Not Enough for Business Logic?

`ConcurrentHashMap` is designed for multiple threads operating concurrently on a mapping structure. It provides methods such as `putIfAbsent`, `replace`, `remove(key, value)`, and `compute` with atomic guarantees scoped to the corresponding mapping.

However, Spring Data KeyValue's Map adapter provides an abstraction via `KeyValueAdapter`, `KeyValueOperations`, and `KeyValueTemplate`. Repositories typically execute separate save, read, or delete calls. Do not infer that every sequence of repository calls is combined into an atomic operation on the underlying Map.

The following example still has a race condition:

```java
public void decreaseStock(String id, int amount) {
    InventoryItem item = repository.findById(id).orElseThrow();

    if (item.getQuantity() < amount) {
        throw new InsufficientStockException();
    }

    item.setQuantity(item.getQuantity() - amount);
    repository.save(item);
}
```

Two threads can read the same initial quantity, both pass the check, and then overwrite each other's results. `findById` and `save` may both execute safely on the Map, yet the rule "must not sell more than available stock" is still violated.

## 3. Choosing a Mechanism by Update Scope

Before choosing a lock or atomic operation, determine the scope of the invariant:

| Scope | Mechanisms to consider | Limitations |
|---|---|---|
| One value in one Map and one key | `compute`, `merge`, `putIfAbsent`, CAS | Applies only if using the Map/backend's atomic API |
| One entity in one JVM | `synchronized` or `ReentrantLock` around the entire read-check-write | Coordinates only writers using the same lock within that process |
| Multiple entities in one JVM | A business-level lock or per-ID locks; with multiple locks, lock acquisition order must be controlled | Can reduce concurrency or cause deadlocks if poorly designed |
| Multiple application instances | Transactions, conditional updates, CAS, or distributed locks supported by the backend | Requires guarantees provided and properly configured by the backend |
| Updates needing multi-step rollback | Transaction manager/backend with appropriate transaction support | In-memory Map adapters do not automatically provide durable transactions |

Do not use distributed locks for every minor operation. Conversely, a `synchronized` block in a service cannot protect data shared across multiple JVMs.

## 4. Using Atomic Operations When Updating a Single Mapping

If the application directly owns a `ConcurrentHashMap` for a local data structure, `compute` can be used to perform a per-key update in a single operation:

```java
ConcurrentHashMap<String, Integer> stockBySku = new ConcurrentHashMap<>();

void decrease(String sku, int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    stockBySku.compute(sku, (key, current) -> {
        if (current == null) {
            throw new UnknownSkuException(key);
        }
        if (current < amount) {
            throw new InsufficientStockException();
        }
        return current - amount;
    });
}
```

`compute` executes the update function for that key's mapping under `ConcurrentHashMap`'s atomic mechanism. If the remapping function throws an exception, the mapping is not replaced since no value is returned.

The function inside `compute` should be brief, perform no I/O, avoid calling back into complex updates on the same Map, and not hold locks for long. External calls outside the Map such as HTTP requests or backend queries should not be placed inside the remapping function.

This example illustrates the Java API of an application-owned Map. Do not access or mutate the internal Map of `MapKeyValueAdapter` via reflection or unsupported means. If `KeyValueOperations`/repositories do not expose a corresponding conditional atomic operation, you cannot assume `save` has `compute` semantics.

## 5. Using CAS for a Single Independently Updatable Value

For a single numeric variable in memory, `AtomicInteger` or `AtomicLong` provides compare-and-set (CAS). A thread only writes the new value if the current value still equals the value it read.

```java
AtomicInteger stock = new AtomicInteger(10);

boolean decreaseStock(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    while (true) {
        int current = stock.get();
        if (current < amount) {
            return false;
        }

        int updated = current - amount;
        if (stock.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

If another thread changes `stock` after the read, `compareAndSet` returns `false`; the loop re-reads and retries. This mechanism fits primitive state or a single reference. It does not automatically update a multi-field entity or multiple keyspaces.

Atomic classes only manage state in process memory. They do not write data to a backend, share values across instances, or provide persistence across restarts.

## 6. Synchronization Locks in a Single JVM

When business logic consists of multiple read, check, and write steps, `synchronized` or `ReentrantLock` can be used to protect the entire critical section. All writers that can affect the same invariant must share the same locking mechanism.

Simple example locking the entire method:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    public synchronized void decreaseStock(String id, int amount) {
        InventoryItem item = repository.findById(id).orElseThrow();

        if (amount <= 0 || item.getQuantity() < amount) {
            throw new InsufficientStockException();
        }

        item.setQuantity(item.getQuantity() - amount);
        repository.save(item);
    }
}
```

If `InventoryService` is a Spring singleton in one application context, `synchronized` on this instance serializes calls to the method on the same instance. This approach is easy to understand, but all IDs share a single lock, so updates to two unrelated items must wait for each other.

A service lock only works if every write path to the same data goes through the same instance and follows the same locking rule. Another component calling the repository directly without acquiring the lock can still corrupt the invariant.

## 7. Using Per-ID Locks to Reduce Contention

If each operation affects only a single entity, independent per-ID locks can be used so two different items can still be updated concurrently. A simple option is using a fixed number of lock stripes:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;
    private final ReentrantLock[] stripes = new ReentrantLock[64];

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
        Arrays.setAll(stripes, ignored -> new ReentrantLock());
    }

    public void decreaseStock(String id, int amount) {
        if (id == null || id.isBlank() || amount <= 0) {
            throw new IllegalArgumentException("Invalid stock request");
        }

        ReentrantLock lock = lockFor(id);
        lock.lock();
        try {
            InventoryItem item = repository.findById(id).orElseThrow();
            if (item.getQuantity() < amount) {
                throw new InsufficientStockException();
            }

            item.setQuantity(item.getQuantity() - amount);
            repository.save(item);
        } finally {
            lock.unlock();
        }
    }

    private ReentrantLock lockFor(String id) {
        int index = Math.floorMod(id.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

Different IDs may hash to the same stripe and wait for each other, but the number of locks is bounded so there is no need to allocate a lock object for every ID. `finally` ensures the lock is released even when the repository or business rules throw an exception.

This is still an in-JVM lock. If the application runs multiple instances, each instance has its own lock array; two instances can update the same ID simultaneously without knowing about each other.

## 8. Managing Timeouts and Interruption with ReentrantLock

In some flows, waiting indefinitely for a lock is inappropriate. `tryLock` allows bounding the wait time:

```java
ReentrantLock lock = lockFor(id);
boolean acquired = lock.tryLock(2, TimeUnit.SECONDS);

if (!acquired) {
    throw new ConcurrentUpdateException("Resource is busy");
}

try {
    // Read, check, and update inside the critical section
} finally {
    lock.unlock();
}
```

Because `tryLock(timeout, unit)` can throw `InterruptedException`, the calling method must handle interruption properly. If the exception cannot be propagated upward, restore the interrupt flag before exiting:

```java
try {
    if (!lock.tryLock(2, TimeUnit.SECONDS)) {
        throw new ConcurrentUpdateException("Resource is busy");
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException(ex);
}
```

The snippet above only illustrates waiting for the lock; once the lock is acquired, place `unlock()` in `finally`. Do not call `unlock()` if the thread never acquired the lock.

## 9. Protecting Mutable Objects, Not Just the Map Structure

`ConcurrentHashMap` protects mappings, but does not automatically make objects stored inside thread-safe. If multiple threads can modify the same mutable entity instance, fields of the entity can still be read/written in an interleaved manner.

One way to reduce risk is using immutable entities or creating new updated instances:

```java
public record InventoryItem(String id, int quantity) {

    public InventoryItem decrease(int amount) {
        if (amount <= 0 || quantity < amount) {
            throw new InsufficientStockException();
        }
        return new InventoryItem(id, quantity - amount);
    }
}
```

The service reads the entity, creates a new instance, and saves it:

```java
InventoryItem current = repository.findById(id).orElseThrow();
InventoryItem updated = current.decrease(amount);
repository.save(updated);
```

Creating a new object avoids directly mutating fields of a shared object. However, if two threads read the same version and both save two new objects, the later write can still overwrite the earlier write. Immutability solves shared mutable state, but does not solve lost updates on its own.

## 10. Controlling Lost Updates with Versioning or Compare-and-Set

A common strategy is attaching a version to the entity. On update, the application expects the version to still equal the value read; if the version has changed, the operation must be retried or report a conflict.

```java
public record InventoryItem(
        String id,
        int quantity,
        long version
) {
}
```

Conceptual flow:

1. Read the entity with `version = 5`.
2. Compute the new state and request a write conditioned on the version still being `5`.
3. The backend writes only if the condition holds, incrementing the version to `6`.
4. If the version is no longer `5`, report a conflict or re-read and retry per policy.

The decisive point is that checking the version and writing the new value must be performed atomically by the backend. Simply adding a `version` field to an entity and calling `findById` and `save` separately does not automatically create optimistic locking for every KeyValueAdapter. If the backend or adapter does not support conditional updates/CAS, a version only helps application-level detection and does not prevent race conditions.

## 11. When Guarantees Are Needed Across Multiple Instances

JVM locks like `synchronized` and `ReentrantLock` only coordinate threads within the same process. When an application runs multiple replicas—each with its own locks accessing a shared backend—coordination is needed at the backend or distributed system scope.

Options may include:

- **Conditional update/CAS:** the backend updates only if the version or current value still matches.
- **Transaction:** grouping multiple operations in a transaction with appropriate isolation.
- **Atomic command/script:** performing check and update in a single atomic command provided by the backend.
- **Distributed lock:** instances acquire a shared lock via a supporting service; requires leases, timeouts, and handling cases where a client loses lock ownership.

With distributed locks, consider lock expiration while work is still running. An old instance might continue writing after its lease expired and another instance already acquired the lock. For critical business logic, fencing tokens or conditional writes may be needed so the backend rejects stale writers.

Map adapters stored in each process's memory do not provide shared locks across replicas. If the application requires multiple instances to update data concurrently, choose an appropriate backend and synchronization mechanism instead of relying on identical keyspace names.

## 12. Do Not Assume @Transactional Protects Map Adapters

`@Transactional` only provides transactions when there is a suitable transaction manager and operations participate in that transaction. Not every `KeyValueAdapter` supports rollback, isolation, or multi-entity transactions.

With the Map adapter, do not infer that:

- Two repository calls in the same method automatically roll back together.
- A read-then-write operation is locked atomically.
- `@Transactional` prevents other threads from updating the same key.
- A transaction in one JVM can coordinate multiple application instances.

If business logic needs to update multiple entities—such as transferring funds, deducting inventory, and recording history—in an atomic unit, use a backend with transactions/atomic operations meeting those requirements. If data is only temporary single-process state, application-level locks can be used while accepting limitations on durability and sharing scope.

## 13. Avoiding Deadlocks and Overly Broad Critical Sections

When a business operation needs to lock multiple IDs, two threads can deadlock if they acquire locks in different orders:

```text
Thread A: lock item-1 -> wait for item-2
Thread B: lock item-2 -> wait for item-1
```

To reduce this risk:

1. Acquire multiple locks in a consistent order, e.g., sort IDs before locking.
2. Keep critical sections short and avoid HTTP calls, sending emails, or unnecessary I/O while holding a lock.
3. Use timeouts if business rules allow rejecting when a resource is busy.
4. Always unlock in `finally`.
5. Do not invoke code that might acquire another lock in an uncontrolled order.

Locking the entire service or the entire Map usually reduces concurrency unnecessarily. Choose the smallest lock scope that still fully protects the invariant.

## 14. Testing Concurrent Updates

Concurrency testing should coordinate threads to create deliberate contention and verify invariants after all work completes. Avoid arbitrary `Thread.sleep` calls because they do not guarantee two threads reach the exact contention point.

Example using `CountDownLatch` to start multiple tasks nearly simultaneously:

```java
int workers = 8;
CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);
ExecutorService executor = Executors.newFixedThreadPool(workers);

List<Future<?>> tasks = new ArrayList<>();
for (int i = 0; i < workers; i++) {
    tasks.add(executor.submit(() -> {
        ready.countDown();
        start.await();
        inventoryService.decreaseStock("sku-1", 1);
        return null;
    }));
}

ready.await();
start.countDown();
for (Future<?> task : tasks) {
    task.get();
}
executor.shutdown();
```

After running, the test should read back the quantity and verify the total number of valid updates. For instance, if initial stock is 8 and there are 8 requests deducting one unit each, the final result must be 0; if there are more requests than stock, only the accepted requests should be deducted.

Scenarios worth testing:

- Multiple threads updating the same ID.
- Multiple threads updating different IDs.
- Two competing operations when remaining quantity equals exactly one request.
- A failed operation does not alter data.
- Every lock is released when an exception occurs.
- If running multiple instances, test backend coordination mechanisms rather than testing only in-JVM locks.

## 15. Choosing a Strategy by Real-World Requirements

| Scenario | Recommended choice | Reason |
|---|---|---|
| Local counter in one JVM | `AtomicLong` or `LongAdder` depending on read-accuracy needs | Efficient in-memory value updates |
| Single mapping needing atomic update | `ConcurrentHashMap.compute` on an app-owned Map | Combines read and update for one key |
| Single entity needing read-check-write in one JVM | Per-ID lock around the entire workflow | Protects multi-step invariants |
| Multiple entities needing to change together | Backend transaction/atomic operation | Needs guarantees across the entire group of operations |
| Multiple replicas updating concurrently | CAS, conditional update, transaction, or distributed lock | Coordinates at shared scope |
| Map adapter used only for testing/demos | JVM locks may be used if multiple threads write | Temporary single-process data |
| Business data needing durability | Backend with proper persistence, transactions, and backups | In-memory Maps do not satisfy durability |

## 16. Checklist Before Choosing Locks or Atomic Operations

| Question | What to determine |
|---|---|
| Updating a single value or multiple steps? | Choose an atomic operation or a lock surrounding the entire critical section |
| Is the scope one key or multiple keys? | Identify the atomic unit to protect |
| How many JVMs/instances? | Local lock vs. distributed mechanism |
| Do all writers share the same mechanism? | Avoid write paths bypassing locks or CAS |
| Is the entity mutable? | Use immutable/copy-update or object protection mechanisms |
| Is there a risk of lost updates? | Consider versioning and atomic conditional writes |
| Does rollback across multiple operations matter? | Check the backend's actual transaction support |
| Could locks be held for a long time? | Set timeouts, keep critical sections short, and unlock in `finally` |
| Are there multiple locks? | Enforce a lock acquisition order to prevent deadlocks |
| Must data survive restarts? | Choose a durable backend; atomic ops in RAM do not create durability |

In Spring Data KeyValue, `ConcurrentHashMap` helps Map-backed storage withstand concurrent access at the data structure level. When business logic needs to protect a read-check-write sequence, use atomic operations if provided by the adapter/backend; if running only in a single JVM, synchronization locks around the entire critical section can be used; if multiple instances update concurrently, backend transactions, CAS, conditional updates, or distributed locks are needed. Choosing the mechanism according to the invariant's scope prevents lost updates while preserving appropriate concurrency.
