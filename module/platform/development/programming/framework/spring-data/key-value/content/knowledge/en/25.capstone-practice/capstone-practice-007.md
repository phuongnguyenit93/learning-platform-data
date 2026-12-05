# Simulating Lost Updates Under Concurrent Data Modifications

A common concurrency bug in storage-backed applications is a **lost update**: two threads read the same stale value, each computes a new result from that snapshot, and the later write overwrites the earlier write's result. Both write commands may succeed, yet one business change is lost.

In Spring Data KeyValue, this situation can arise when two requests concurrently read an entity through a repository or KeyValueTemplate, modify a property, and call `update`. A single `put` operation may be safe at the Map structure level, but the **read → compute → write** sequence does not automatically become an atomic operation.

This practice exercise builds an inventory store with an initial quantity of 100. Two threads concurrently reserve 10 items each. The right result must be 80; if both write from the 100 snapshot, the final result may be 90. After reproducing the bug with a deterministic concurrency test, you will compare single-process locking against atomic compare-and-set at the storage layer.

## Objectives

After this lesson, you will be able to:

- Explain a lost update using a concrete execution schedule.
- Distinguish a thread-safe operation from an atomic read-modify-write.
- Use CountDownLatch to reproduce a race condition deterministically.
- Verify lost updates through a Spring Context and a real MapKeyValueAdapter.
- Understand why both update commands succeed while one change is still lost.
- Apply single-process locking and state its limitations clearly.
- Design version-based optimistic compare-and-set on storage supporting atomicity.
- Write tests demonstrating both the bug and its mitigation.

## 1. Business Context: Two Reservation Requests

Suppose the `stock-items` keyspace has an entity:

| Property | Initial Value |
|---|---:|
| ID | SKU-1 |
| quantity | 100 |
| version | 0 |

Two requests arrive nearly simultaneously:

- Request A reserves 10 items.
- Request B reserves 10 items.

If processed sequentially, the state will be:

\[
100 - 10 - 10 = 80
\]

However, if both read quantity = 100 before writing, each thread computes 90:

\[
A: 100 - 10 = 90
\]

\[
B: 100 - 10 = 90
\]

Then the two threads sequentially write 90. The final value is 90 instead of 80. Both requests can receive success responses even though the system recorded only one reservation.

### Execution Schedule Causing Lost Update

| Time | Thread A | Thread B | quantity in Map |
|---|---|---|---:|
| T0 | Read entity | — | 100 |
| T1 | — | Read entity | 100 |
| T2 | Compute 100 - 10 = 90 | — | 100 |
| T3 | — | Compute 100 - 10 = 90 | 100 |
| T4 | Write 90 | — | 90 |
| T5 | — | Write 90 | 90 |

*Both writes succeed; the result of one update is overwritten.*

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Spring Data KeyValue
    A->>S: findById(SKU-1)
    S-->>A: quantity=100, version=0
    B->>S: findById(SKU-1)
    S-->>B: quantity=100, version=0
    A->>A: Compute quantity=90
    B->>B: Compute quantity=90
    A->>S: update(SKU-1, quantity=90)
    S-->>A: Write succeeded
    B->>S: update(SKU-1, quantity=90)
    S-->>B: Write succeeded
    Note over S: Final value 90, instead of 80
~~~

## 2. Preparing the Entity and Repository

The entity uses a dedicated keyspace and has a version property to observe update counts:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("stock-items")
public class StockItem {

    @Id
    private String id;

    private int quantity;

    // Application-managed version field in this practice exercise.
    private long version;

    protected StockItem() {
    }

    public StockItem(String id, int quantity, long version) {
        this.id = id;
        this.quantity = quantity;
        this.version = version;
    }

    public String getId() {
        return id;
    }

    public int getQuantity() {
        return quantity;
    }

    public long getVersion() {
        return version;
    }
}
~~~

The entity provides no setters. When updating, the program creates a new snapshot rather than mutating the object held inside the Map. This keeps the exercise focused on conflicts between read/write operations and avoids having two threads accidentally mutate a single mutable object via a shared reference.

Repository:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface StockItemRepository
        extends CrudRepository<StockItem, String> {
}
~~~

The repository provides `findById`, `save`, and CRUD operations. In this simulation, writes use `KeyValueOperations.update(id, entity)` to make the write to the keyspace explicit after both threads have read the same snapshot.

## 3. Creating a Spring Context Using the Real MapKeyValueAdapter

Use Map repositories configuration so Spring creates the repository proxy and KeyValueTemplate:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = StockItemRepository.class)
@Import(SynchronizedInventoryService.class)
public class InventoryTestConfiguration {
}
~~~

The integration test will inject:

- `StockItemRepository` to read the entity.
- `KeyValueOperations` to call update explicitly by ID.
- `KeyValueAdapter` to confirm the configuration uses the real MapKeyValueAdapter if needed.

Do not mock the repository in this practice exercise. The goal is to observe lost updates along the real path from repository/template to the Map adapter.

## 4. Building the Reservation Operation

The basic business algorithm reads the entity, checks quantity, creates a new snapshot, and writes it back:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final KeyValueOperations operations;

    public InventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public StockItem reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Reservation amount must be greater than 0"
            );
        }

        StockItem current = operations.findById(id, StockItem.class)
            .orElseThrow(() -> new StockItemNotFoundException(id));

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            current.getId(),
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        operations.update(id, updated);
        return updated;
    }
}
~~~

The two business exceptions can be declared simply:

~~~java
public class StockItemNotFoundException extends RuntimeException {
    public StockItemNotFoundException(String id) {
        super("Item not found: " + id);
    }
}

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String id) {
        super("Insufficient stock for item: " + id);
    }
}
~~~

The algorithm above works when requests are processed sequentially. It lacks any mechanism protecting the window between reading the entity and writing the entity. Two requests can both pass the quantity check based on the same snapshot.

## 5. Reproducing Lost Updates with CountDownLatch

To test race conditions reliably, do not rely on `Thread.sleep` and hope two threads interleave at the right moment. Use two CountDownLatches:

- `bothRead` opens only when both threads have read and computed from the snapshot.
- `allowWrites` holds both threads until the test confirms both have read the stale data.

This gives the test deterministic control over the faulty interleaving.

### Integration Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(InventoryTestConfiguration.class)
class LostUpdateIntegrationTest {

    @Autowired
    private StockItemRepository stockItems;

    @Autowired
    private KeyValueOperations operations;

    @Autowired
    private KeyValueAdapter adapter;

    @Autowired
    private SynchronizedInventoryService synchronizedInventory;

    @AfterEach
    void cleanUp() {
        stockItems.deleteAll();
    }

    @Test
    void contextUsesTheRealMapKeyValueAdapter() {
        assertTrue(adapter instanceof MapKeyValueAdapter);
    }

    @Test
    void twoConcurrentReservationsLoseOneUpdate() throws Exception {
        operations.insert(new StockItem("SKU-1", 100, 0));

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Void> reserveTen = () -> {
            StockItem snapshot = stockItems.findById("SKU-1")
                .orElseThrow();

            StockItem updated = new StockItem(
                snapshot.getId(),
                snapshot.getQuantity() - 10,
                snapshot.getVersion() + 1
            );

            // Signal to the test that this thread has read and computed from the stale snapshot.
            bothRead.countDown();

            if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timed out waiting for permission to write"
                );
            }

            operations.update(snapshot.getId(), updated);
            return null;
        };

        try {
            Future<Void> first = executor.submit(reserveTen);
            Future<Void> second = executor.submit(reserveTen);

            assertTrue(
                bothRead.await(5, TimeUnit.SECONDS),
                "Both threads must finish reading before allowing writes"
            );

            // Both hold snapshot quantity=100 and both computed 90.
            allowWrites.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            StockItem result = stockItems.findById("SKU-1")
                .orElseThrow();

            assertEquals(90, result.getQuantity());
            assertEquals(1, result.getVersion());
            assertNotEquals(80, result.getQuantity());
        } finally {
            // Prevent threads from hanging if an assertion or Future fails.
            allowWrites.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void synchronizedServicePreventsLostUpdateInOneJvm() throws Exception {
        operations.insert(new StockItem("SKU-1", 100, 0));

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Void> reserveTen = () -> {
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Did not receive start signal");
            }
            synchronizedInventory.reserve("SKU-1", 10);
            return null;
        };

        try {
            Future<Void> first = executor.submit(reserveTen);
            Future<Void> second = executor.submit(reserveTen);
            start.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            StockItem result = stockItems.findById("SKU-1")
                .orElseThrow();

            assertEquals(80, result.getQuantity());
            assertEquals(2, result.getVersion());
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Expected results of the simulation test:

| Assertion | Value |
|---|---:|
| Initial stock | 100 |
| Quantity reserved per thread | 10 |
| Correct stock if sequential | 80 |
| Actual stock after lost update | 90 |
| Final version | 1 |

Version incremented only from snapshot 0 to 1 in both threads. The second write replaced the first entity with an object also carrying version 1. This shows that **simply storing a version field does not automatically detect conflicts**.

The test forces both threads to read before writing, so it does not depend on whether the OS scheduler happens to trigger a race. It cleanly models two updates based on the same initial state.

## 6. Why Can a Thread-Safe Map Still Lose Updates?

Two concepts must be distinguished:

- **Thread-safe primitive:** a single operation such as reading a key or putting a value does not corrupt internal data structures when called concurrently by multiple threads.
- **Atomic read-modify-write:** the entire sequence of reading a value, computing, and writing the new value executes as an uninterruptible unit.

A concurrent Map can protect individual put operations. Yet two threads can still both read 100, both compute 90, and sequentially put 90. Neither write fails, yet one decrement is lost.

In this exercise, `operations.update(id, entity)` writes a new entity at the corresponding key. KeyValueOperations does not automatically turn `findById → compute → update` into a compare-and-set. The thread-safety behavior of primitives also depends on the specific adapter and storage backend.

### Three Things Not to Confuse

| Concept | Guarantee |
|---|---|
| Thread-safe Map | Individual Map operations follow the implementation's concurrency guarantees |
| Atomic update | Read, check, and conditional write form a single atomic operation |
| Transaction | A group of operations has commit/rollback boundaries governed by the transaction manager and resource |

Do not infer business-level atomicity merely because the backend uses ConcurrentHashMap or because a service method is annotated with `@Transactional`.

## 7. Mitigation 1: Single-Process Locking

For an application running as a single instance where all write paths go through the same service bean, you can use synchronized to serialize reservations:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SynchronizedInventoryService {

    private final KeyValueOperations operations;

    public SynchronizedInventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public synchronized StockItem reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Reservation amount must be greater than 0"
            );
        }

        StockItem current = operations.findById(id, StockItem.class)
            .orElseThrow(() -> new StockItemNotFoundException(id));

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            current.getId(),
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        operations.update(id, updated);
        return updated;
    }
}
~~~

When two threads call the same singleton service instance, only one thread enters the method at a time. The second request reads after the first request has written, so two reservations yield quantity 80.

You can test this service with two concurrent Futures and verify:

- Final quantity equals 80.
- Final version equals 2.
- Neither request writes from snapshot version 0 after the other has finished.

### Limitations of synchronized

- Locks only within the same JVM.
- Protects only calls going through the same monitor object.
- Does not protect direct writes through another repository or template.
- Does not synchronize across multiple application instances.
- A synchronized method locks the entire instance, which can reduce throughput when many independent keys exist.

In-memory locks suit practice exercises or single-process applications with clear control boundaries. They are not a distributed synchronization solution.

## 8. Mitigation 2: Version-Based Compare-and-Set

For systems with multiple writers or multiple instances, storage must provide an atomic conditional write operation.

Idea:

1. Read the entity with its current version, e.g. 4.
2. Compute the new entity with version 5.
3. Ask storage to write only if the current version is still 4.
4. If another writer has changed the version, the operation fails.
5. The caller re-reads and retries, or returns a conflict.

The contract can be expressed as a dedicated abstraction:

~~~java
public interface VersionedStockStore {

    boolean replaceIfVersionMatches(
        String id,
        long expectedVersion,
        StockItem replacement
    );
}
~~~

The service uses the boolean outcome to detect conflicts:

The snippet below illustrates the orchestration flow. `loadStock`, `versionedStore`, and `ConcurrentStockUpdateException` are application-specific collaborators/types that must be defined and injected; they are not part of the standard Spring Data KeyValue API.

~~~java
public StockItem reserveWithRetry(
        String id,
        int amount,
        int maxAttempts) {

    for (int attempt = 0; attempt < maxAttempts; attempt++) {
        StockItem current = loadStock(id);

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            id,
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        boolean changed = versionedStore.replaceIfVersionMatches(
            id,
            current.getVersion(),
            updated
        );

        if (changed) {
            return updated;
        }
    }

    throw new ConcurrentStockUpdateException(id);
}
~~~

In this example, `replaceIfVersionMatches` must be executed atomically by storage. Do not implement it as two separate commands like:

~~~text
if (get(id).version == expectedVersion) {
    put(id, replacement);
}
~~~

Another writer can still write between the get and put calls. In that case, the version check no longer protects the data.

### Examples of Atomic Storage Primitives

- With an adapter-owned ConcurrentMap, you can use `compute` on the exact key to compare the version and replace the value within the same atomic computation.
- With a relational database, use a conditional update statement such as `UPDATE ... WHERE id = ? AND version = ?`; the updated row count tells whether compare-and-set succeeded.
- With Redis, use a Lua script or appropriate transaction/conditional-write primitive to check the version and write in a single atomic operation.

This is a backend-specific capability. The standard KeyValueAdapter interface does not provide a universal compare-and-set contract across all adapters.

### Role of the version Field and @Version

A version field is useful for detecting stale snapshots, but **having a version field or adding the @Version annotation does not automatically guarantee optimistic locking**. The adapter must perform the comparison and write atomically, and report conflicts when versions do not match.

The default MapKeyValueAdapter with put-style update operations does not automatically provide version-based compare-and-set for the read-modify-write sequence above. If optimistic locking protection is required, use an adapter/storage that supports it and test conflict behavior explicitly.

## 9. Comparing Strategies

| Strategy | Protection Scope | Strengths | Limitations |
|---|---|---|---|
| No locking | Does not protect read-modify-write | Simple, high throughput when uncontended | Can lose updates |
| synchronized | One object in one JVM | Easy to understand and apply | Does not protect multiple instances or writers outside the service |
| Per-key lock in JVM | One key in one process | Different keys can still run in parallel | Not a distributed lock |
| Atomic compare-and-set | Per backend atomic capabilities | Detects when another writer changed version | Requires adapter/storage supporting atomic primitives |
| Database transaction / optimistic locking | Per transaction manager and database | Suitable for durable data and multiple writers | Must be configured properly; may require retries |

Choose a strategy based on where the application runs, writer count, consistency requirements, and the actual capabilities of the adapter. No single annotation or Map type solves every concurrency scenario automatically.

## 10. Extension Exercises

After reproducing the lost update, complete the following parts:

### Exercise A — Confirm Reproducibility of the Bug

- Keep both CountDownLatches so both threads read the same snapshot.
- Run two reservations of 10 units each.
- Verify that both update operations complete.
- Verify that the result is 90 instead of 80.
- Verify that the final version is 1 instead of 2.

### Exercise B — Fix with Single-Process Locking

- Call the same operation via SynchronizedInventoryService.
- Submit two concurrent calls.
- Verify that the result is 80 and version is 2.
- Call across multiple different keys to observe how a synchronized method serializes the entire service instance.

### Exercise C — Design Compare-and-Set

- Define VersionedStockStore.
- Build an implementation using storage atomic primitives.
- When the version mismatches, do not overwrite the newer entity.
- Retry with the fresh snapshot or throw ConcurrentStockUpdateException.
- Test two writers with the same expectedVersion: only one writer may succeed.

### Exercise D — Examine Multi-Instance Limits

- Describe what happens if two JVMs use two separate synchronized locks.
- Explain why each JVM thinks it holds an exclusive lock.
- Choose an atomic mechanism on shared storage or an appropriate distributed coordination mechanism.
- Do not use a local Map to conclude that a multi-instance system is protected.

## 11. Capstone Acceptance Criteria

| Criterion | Required Outcome |
|---|---|
| Spring Context | Repository proxy and real MapKeyValueAdapter are created |
| Initial data | SKU-1 has quantity 100, version 0 |
| Race reproduction | Both threads read the snapshot before writing |
| Lost update | Two reservations of 10 yield 90, version 1 |
| Analysis | Accurately explains the read-compute-write schedule and which update was lost |
| Local lock | Two reservations through the same synchronized service yield 80, version 2 |
| CAS design | Version comparison and write must be atomic at the backend |
| Testing | Uses timeouts, releases latches in finally, and cleans up data |
| Guarantee scope | Clearly states JVM locks do not protect multiple instances |
| Adapter limits | Does not claim default MapKeyValueAdapter provides optimistic CAS |

The capstone is complete when you can run the bug-reproduction test, explain why the test deterministically forces both threads to read the same snapshot, and prove a mitigation strategy with an independent test.

## 12. Common Mistakes When Simulating Concurrency

**Using Thread.sleep to create a race.** Results depend on the scheduler and may not reproduce reliably. Use CountDownLatch, CyclicBarrier, or equivalent synchronization tools.

**Checking only that both Futures complete.** Two successful operations do not prove data correctness. Read the final state and compare it against the expected sequential result.

**Adding only a version field.** Without atomic version comparison and write, two writers can still write the same new version.

**Assuming ConcurrentHashMap solves lost updates.** Thread-safe Map primitives do not mean read-modify-write is safe.

**Using synchronized and assuming the cluster is safe.** Monitors only apply within the same JVM and the same shared instance.

**Checking version then putting in two separate commands.** This is still check-then-act and has a race between the two steps.

**Relying on @Transactional with the Map adapter.** MapKeyValueAdapter does not magically gain transaction rollback or compare-and-set just because a method carries the annotation.

**Forgetting to release latches when a test fails.** Put latch releases and executor shutdown inside finally to prevent hanging threads.

**Reusing a mutable object just read.** Two threads may share the reference. Creating a new snapshot clearly models value replacement and avoids side effects from shared mutation.

## 13. Self-Check

1. When does a lost update occur?
2. Why can two individually successful put operations still lose an update?
3. How does CountDownLatch help tests reproduce race conditions deterministically?
4. With initial quantity 100 and two reservations of 10, why can the result be 90?
5. What does it mean when the version field increments from 0 to 1 in both threads?
6. Within what scope does synchronized protect?
7. Why must compare-and-set be executed atomically by storage?
8. Does @Version automatically guarantee optimistic locking for every KeyValueAdapter?
9. Why does an in-JVM lock fail to protect two application instances?
10. When should you return a conflict instead of retrying?

**Answer hints:** a lost update happens when multiple writers base updates on the same stale snapshot; atomic puts do not span read-calculate-write; latches block writers until both have finished reading; both threads compute 90 so the last write remains 90; both incrementing version from 0 to 1 shows no conflict was detected; synchronized protects the same object monitor within one JVM; compare-and-set must combine check and write; @Version takes effect only if the persistence implementation supports it; each JVM has its own monitor; retries should be bounded, while returning conflict is appropriate when retrying is impossible or undesirable.

## Conclusion

Lost updates happen when multiple threads read the same snapshot and write new values computed from that stale snapshot. With Spring Data KeyValue, `findById` and `update` are separate operations; MapKeyValueAdapter does not automatically turn a read-modify-write sequence into an atomic update. Reproduce the bug with CountDownLatch, confirm the wrong result with assertions, and then choose local locking for a single process or atomic compare-and-set at the backend when protecting multiple writers. A version field helps only when storage actually checks and updates it in a single atomic operation.
