# Lost Updates When Multiple Threads Modify the Same Object

When multiple threads concurrently read and update an entity, each individual operation may complete normally yet the final result is still wrong. This situation is called a **lost update**: a write based on stale data overwrites the result that another thread just saved.

With Spring Data KeyValue, repositories and `KeyValueTemplate` provide APIs to read/write entities through an adapter. Using a Map that supports concurrent access can protect the Map structure against certain competing operations, but it does not automatically make a read-modify-write sequence into an atomic operation. To avoid lost updates, the application must choose a synchronization mechanism matching the execution scope and the guarantees of the adapter/backend.

## How Does a Lost Update Occur?

Suppose a warehouse has a product with an initial quantity of 10. Two concurrent requests want to deduct stock:

- Thread A deducts 2 items.
- Thread B deducts 3 items.

If both threads read the value 10 before either writes back, the sequence can happen as follows:

| Step | Thread A | Thread B | Stored value |
|---|---|---|---:|
| 1 | Read quantity = 10 |  | 10 |
| 2 |  | Read quantity = 10 | 10 |
| 3 | Compute 10 - 2 = 8 |  | 10 |
| 4 |  | Compute 10 - 3 = 7 | 10 |
| 5 | Write quantity = 8 |  | 8 |
| 6 |  | Write quantity = 7 | 7 |

The final result is 7, whereas the correct business result should be 5. Thread A's update was overwritten by Thread B's write.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant S as KeyValue store
    participant B as Thread B
    A->>S: Read quantity = 10
    B->>S: Read quantity = 10
    A->>A: Compute 10 - 2 = 8
    B->>B: Compute 10 - 3 = 7
    A->>S: Write quantity = 8
    B->>S: Write quantity = 7
    Note over S: Final result 7; A's update is lost
~~~

This is a business-level bug, not necessarily a Map write error. Both writes may succeed according to the API contract, yet the application failed to coordinate operations based on the same data version.

## Distinguishing Map Structure Safety from Business Operation Safety

These concepts are often confused:

| Concept | What is protected | What is NOT automatically protected |
|---|---|---|
| Thread-safe Map | Map structure and individual operations per implementation contract | The sequence of reading an entity, computing a new value, and writing back |
| Per-key atomic operation | A single key update executed as an atomic unit | Business rules spanning multiple keys |
| Lock around read-modify-write | Threads adhering to the lock cannot interleave in the same update section | Writers bypassing the lock or other instances not sharing the lock |
| Optimistic concurrency | Detects that a record changed since read if the backend supports atomic checking | Automatic conflict resolution or multi-key transactions |
| Transaction | Group of operations guaranteed by the backend per transaction contract | Guarantees not provided by the backend or operations outside the transaction |

For example, `ConcurrentHashMap` supports concurrent map operations better than `HashMap`, yet the following code can still lose updates:

~~~java
Inventory current = map.get(id);
Inventory changed = current.decrease(2);
map.put(id, changed);
~~~

Between `get` and `put`, another thread can read the same old value and write a different result. Thread safety of individual calls does not make the entire sequence atomic.

With `MapKeyValueAdapter`, you must distinguish the concurrency capabilities of the underlying Map from the semantics of operations through `KeyValueTemplate`. The adapter or underlying Map may protect structural access operations, but the application should not assume `findById` plus object mutation and `update` are locked as a single unit. Check the implementation and version in use before relying on a specific guarantee.

## Why Is Read-Modify-Write Prone to Lost Updates?

A thread typically executes three steps:

1. **Read:** fetch the current entity from the store.
2. **Modify:** compute the new state in memory.
3. **Write:** write the modified entity back to the store.

If two threads interleave these three steps, both can compute from the same stale state. The final write may replace the entire previous object or value, including fields that the later-writing thread did not intend to change.

The issue can also appear when two threads update two different properties of the same entity. If each thread reads a full copy and writes back the entire object, the later write can lose the property change the other thread just performed.

With mutable objects held in memory, multiple threads holding references to a single instance can also lead to data races as soon as fields are modified, even before `update` is called. Sharing a single object reference should not be used as a synchronization mechanism.

## Approach 1: Lock Around the Entire Read-Modify-Write Operation

If the application runs in a single JVM and all updates for an ID go through the same service, per-ID locking can be used. The lock must cover reading, computing, and writing:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;
import java.util.stream.IntStream;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final KeyValueOperations operations;

    private final Lock[] locks = IntStream.range(0, 64)
            .mapToObj(index -> new ReentrantLock())
            .toArray(Lock[]::new);

    public InventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Inventory decrease(String id, int amount) {
        Lock lock = locks[Math.floorMod(id.hashCode(), locks.length)];
        lock.lock();

        try {
            Inventory current = operations.findById(id, Inventory.class);

            if (current == null) {
                throw new IllegalArgumentException("Inventory not found: " + id);
            }

            Inventory changed = current.decrease(amount);
            operations.update(changed);
            return changed;
        } finally {
            lock.unlock();
        }
    }
}
~~~

This example uses a fixed array of locks (striped locks). Multiple IDs may share a lock if their hashes fall into the same stripe; this reduces parallelism slightly but avoids keeping a lock object per ID. Validate input IDs and amounts, and ensure all threads updating the same ID go through the same locking mechanism.

The locks in this example are only effective within a single process. If the application has multiple instances, each instance has its own lock array; two instances can still read and write the same key simultaneously. In that case, backend coordination or a properly designed distributed lock is required.

## Approach 2: Use Per-Key Atomic Operations

If working directly with a `ConcurrentMap`, methods like `compute` can read the current value, compute the new value, and replace the entry as a single atomic operation per key:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Inventory> inventories = new ConcurrentHashMap<>();

inventories.compute(productId, (id, current) -> {
    if (current == null) {
        throw new IllegalArgumentException("Inventory not found: " + id);
    }

    return current.decrease(amount);
});
~~~

For this approach to be safe and straightforward, `Inventory.decrease` should return a new object rather than mutating a shared mutable object. `ConcurrentHashMap.compute` coordinates mapping updates for that key; it does not turn operations on a separate `KeyValueTemplate` into a `compute` API.

`KeyValueOperations` does not provide a uniform contract across all adapters for atomic read-modify-write operations. If atomic updates are needed, check whether the backend has a corresponding API and integrate via an appropriate adapter or repository extension. Do not access the adapter's internal Map via reflection or treat internal structures as public API.

## Approach 3: Optimistic Concurrency with Versioning

When conflicts are infrequent, optimistic concurrency can be used: each entity carries a version; upon reading, the application records the current version; upon updating, the backend only accepts the write if the version still matches the value read.

General workflow:

1. Read the entity with version (v).
2. Compute the new entity and version (v+1).
3. Request the backend to replace the value only if the stored version is still (v).
4. If the version changed, reject the update and return a conflict.
5. The application re-reads, recomputes, or asks the caller to handle the conflict.

~~~text
replaceIfVersionMatches(
    keyspace = "inventories",
    id = "SKU-42",
    expectedVersion = 7,
    newValue = Inventory(quantity = 5, version = 8)
)
~~~

This is pseudocode describing the desired contract, not a standard method name of `KeyValueOperations`. The backend must perform the version check and the new write within a single atomic operation. If you only read the version in the application and then call a normal `update`, two threads can still both pass the check and cause a lost update.

Spring Data provides the `@Version` annotation for version metadata, but do not assume every `KeyValueAdapter` enforces optimistic locking merely because the entity has this annotation. Verify the documentation and implementation of the specific adapter, including the exception type on version conflict and whether the check is atomic in the backend.

## Approach 4: Pessimistic Locks or Serialized Updates

For high-contention data or strict business invariants, backend locking or serialization of all mutation commands may be required:

- **Distributed lock:** instances acquire a per-key lock from a shared locking system. Leases/timeouts, dead instance handling, and fencing tokens are needed if stale operations could continue after lease expiration.
- **Backend transaction/row lock:** if the backend supports transactions and record locking, perform reading, checking, and writing within the same transaction.
- **Single-writer/queue:** route update commands for the same key through a queue or single worker to process sequentially.

Not every key-value store supports transactions, locking, or compare-and-set. `KeyValueTemplate` is a data access abstraction; it does not independently provide distributed guarantees that the backend lacks.

## Choosing a Mechanism by Environment

| Scenario | Potentially suitable mechanism | Limitations to remember |
|---|---|---|
| Single JVM, all updates go through one service | Per-ID lock or striped lock | Does not protect writers bypassing the service |
| Single key in ConcurrentMap and simple update | `compute` or equivalent atomic operation | Atomic only within key and implementation scope |
| Multiple instances, low contention | Optimistic version/CAS in backend | Backend must check and write atomically |
| Multiple instances, high contention | Distributed lock or single-writer | Must handle leases, timeouts, failover, and ordering |
| Multiple changes must succeed/fail together | Backend-supported transaction | Do not infer transactions from repository/template APIs |

If data is only used within a single process and can be recreated, the Map adapter may suffice for examples or testing. If multiple instances concurrently update business data, separate Maps in each process are not a shared store; a centralized backend or distributed synchronization mechanism is required.

## Things to Avoid

1. Do not assume `ConcurrentHashMap` makes every `get`-modify-`put` sequence atomic.
2. Do not hold a mutable entity and let multiple threads modify its fields without synchronization.
3. Do not lock only the write step; the lock must cover reading and computing as well when using read-modify-write.
4. Do not use local `synchronized` or `ReentrantLock` to protect data accessed concurrently by multiple JVMs.
5. Do not build optimistic locking with two separate calls (read version then write) if the backend lacks an atomic conditional write.
6. Do not automatically retry indefinitely on conflict; retries need limits, backoff, and assurance that the operation can be safely recomputed.
7. Do not assume `@Version` is enforced identically by all adapters.

In particular, retrying a stock deduction command must recompute from the latest value. Do not resubmit an object already computed from a stale snapshot, or the retry can still overwrite newer data.

## Testing Lost Updates

Concurrency tests should actively force interleaving to reproduce bugs. One approach is using two threads and a barrier/latch to force both to read the same initial value before allowing writes. Then verify the final result equals the sum of business changes.

In the initial quantity 10 example, two operations subtracting 2 and 3 must yield 5 if both are applied. If the result is 7 or 8, at least one update was lost.

Scenarios worth testing:

- Two threads modifying the same ID.
- Two threads modifying different IDs to confirm the lock does not unnecessarily block the entire store.
- One thread reading while another thread updates.
- A writer bypassing the service lock to confirm the limits of local locks.
- Two instances updating simultaneously if the deployment environment has multiple replicas.
- Optimistic conflicts and maximum retry counts.
- Errors occurring between computation and writing.

Beyond the final value, verify business invariants—such as non-negative quantities or balances not being deducted twice. A test that only checks that a method throws no exceptions is insufficient to prove no updates were lost.

## Conclusion

Lost updates happen when multiple threads compute from a stale state and overwrite each other's results. A thread-safe Map only protects operations promised by its implementation; it does not automatically make read-modify-write sequences through a Repository or `KeyValueTemplate` atomic. Within a single JVM, the entire read-modify-write section can be locked; with direct Map operations, atomic per-key operations can be used; when multiple instances access concurrently, optimistic CAS, distributed locks, transactions, or a single-writer actually supported by the backend are required. Test by actively inducing contention and verifying business invariants.
