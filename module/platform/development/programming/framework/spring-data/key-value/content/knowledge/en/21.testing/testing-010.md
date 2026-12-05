# Reproducing Lost Updates and Race Conditions with Multiple Threads

The Spring Data KeyValue Map adapter can use ConcurrentHashMap to protect individual Map operations from concurrent access. That does not make a business sequence consisting of reading, computing, and then writing atomic. Two threads can still read the same stale value, compute new results, and sequentially overwrite each other. This is a lost update scenario.

Another race condition appears when the application checks that an ID does not exist before inserting. If two threads both check before either writes, both can observe the ID as unused. This is a check-then-act bug, also known as time-of-check to time-of-use (TOCTOU).

Both scenarios can be reproduced using multiple threads and Java synchronization utilities such as CountDownLatch or CyclicBarrier. Tests should control interleaving order explicitly rather than relying on Thread.sleep(), since sleeping only alters race probabilities and makes tests flaky.

## 1. Distinguishing Thread-Safety from Business Atomicity

By default, MapKeyValueAdapter uses ConcurrentHashMap as its backing Map. This allows operations such as get, put, remove, or containsKey to execute safely under the concurrent Map contract. If the application supplies a custom Map that does not support concurrent access, the same guarantee cannot be assumed.

However, a business operation often consists of multiple steps:

~~~text
Read current value
       |
       v
Compute new value
       |
       v
Write new value
~~~

If two threads interleave, both can read the same value before either writes. Each individual Map operation remains thread-safe, yet the overall sequence is not atomic.

Example of a counter starting at 0:

~~~text
Thread A reads 0           Thread B reads 0
      |                          |
      v                          v
Computes 0 + 1 = 1         Computes 0 + 1 = 1
      |                          |
      v                          v
Writes 1                   Writes 1
      \                          /
       \                        /
        v                      v
              Final value = 1
~~~

Two increments were requested, yet the value only increased by one. One update was lost.

Concepts to distinguish:

| Concept | Meaning |
|---|---|
| Thread-safe operation | A single operation can be invoked concurrently without corrupting internal structure |
| Atomic operation | An operation observed as an indivisible step that cannot be interleaved |
| Atomic read-modify-write | Reading, computing, and writing executed as a single atomic unit |
| Isolation | One operation or test is not skewed by other concurrent state |
| Lost update | A write based on stale data overwrites the result of another update |
| TOCTOU | Checking a condition and acting on it are separated, creating a window for another thread to interleave |

## 2. Why Does ConcurrentHashMap Not Automatically Prevent Lost Updates?

Suppose the store holds:

~~~java
Map<String, Counter> counters = new ConcurrentHashMap<>();
~~~

The following code can lose updates:

~~~java
Counter current = counters.get("C-1");
int nextValue = current.getValue() + 1;
counters.put("C-1", new Counter("C-1", nextValue));
~~~

ConcurrentHashMap protects individual get and put calls. The two calls are not combined into a single transaction. Another thread can run after get and before put.

In Spring Data KeyValue, the same issue can arise in this flow:

1. Call KeyValueOperations.findById to read the entity.
2. Compute the new state in the service.
3. Call KeyValueOperations.update to write the entity.

Repositories or templates standardize the data-access API; they do not automatically turn a read-modify-write sequence into an atomic operation on the Map adapter.

A specific detail of the Map adapter is that it typically holds object references directly. Two reads of the same ID can return the exact same instance held by the Map. If two threads mutate fields directly on that same object, the program also suffers a data race on the object itself. Lost-update tests should capture scalar values before synchronization and instantiate a new object when writing, isolating the lost-update read-modify-write scenario clearly.

## 3. Preparing the Counter Entity

The following entity stores a counter value by ID:

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("counters")
public class Counter {

    @Id
    private String id;

    private int value;

    protected Counter() {
    }

    public Counter(String id, int value) {
        this.id = id;
        this.value = value;
    }

    public String getId() {
        return id;
    }

    public int getValue() {
        return value;
    }

    public void setValue(int value) {
        this.value = value;
    }
}
~~~

Repository:

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CounterRepository
        extends KeyValueRepository<Counter, String> {
}
~~~

In the following examples, either CounterRepository or KeyValueOperations can be used. To highlight template behavior, the integration test example uses KeyValueOperations directly.

## 4. Reproducing Lost Updates Deterministically

A good concurrency test forces both threads to finish reading the old value before allowing either thread to write. CountDownLatch fits this well:

- `bothRead` counts how many threads have read the snapshot.
- `allowWrites` holds threads back after reading.
- The main test waits for both threads to reach the sync point, then opens the write gate.

This way, the test does not depend on machine speed or Thread.sleep().

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import com.example.keyvalue.counter.Counter;

@SpringBootTest
class LostUpdateIntegrationTest {

    @Autowired
    private KeyValueOperations operations;

    @BeforeEach
    void setUp() {
        operations.delete(Counter.class);
        operations.insert(new Counter("C-1", 0));
    }

    @AfterEach
    void cleanUp() {
        operations.delete(Counter.class);
    }

    @Test
    void twoReadModifyWriteOperationsCanLoseOneIncrement()
            throws Exception {

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<Void> increment = () -> {
                Counter snapshot = operations.findById(
                        "C-1", Counter.class).orElseThrow();

                int observedValue = snapshot.getValue();
                bothRead.countDown();

                if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out waiting to write");
                }

                Counter replacement =
                        new Counter("C-1", observedValue + 1);
                operations.update("C-1", replacement);
                return null;
            };

            Future<Void> first = pool.submit(increment);
            Future<Void> second = pool.submit(increment);

            assertThat(bothRead.await(5, TimeUnit.SECONDS)).isTrue();
            allowWrites.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            Counter result = operations.findById(
                    "C-1", Counter.class).orElseThrow();

            assertThat(result.getValue()).isEqualTo(1);
        } finally {
            allowWrites.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

This test intentionally asserts the incorrect outcome of an unprotected read-modify-write. Both threads read 0, each builds a replacement with value 1, and both write. The final result is 1 instead of 2.

The test is only meaningful when both threads share the same KeyValueOperations and the same adapter/store. If each thread receives its own application context or store, they do not contend on the same data.
The example assumes the test context has configured KeyValueOperations with a Map adapter and shares a single store across both tasks.

### Why Create a New Replacement Object?

The Map adapter may return the same object reference on reads. If the test merely called `snapshot.setValue(snapshot.getValue() + 1)` on the same instance, both threads would race reading and writing the same object's field. The outcome would then also depend on a field-level data race.

In the test above, each thread reads an int value into a local variable before waiting. Once the gate opens, each thread creates a new Counter and writes back to the same ID. This cleanly isolates the lost-update window at the read-modify-write level.

### Do Not Use Sleep to Force a Race

The following does not guarantee both threads read the old value:

~~~java
Thread.sleep(100);
~~~

Faster or slower machines, varying system load, or different thread scheduling can cause the test to randomly PASS or FAIL. CountDownLatch and CyclicBarrier directly express the synchronization condition the test requires.

## 5. Reproducing a Check-Then-Put Race Condition

A creation operation often intends:

~~~text
If ID does not exist:
    write entity
Else:
    report duplicate
~~~

If the check step and write step are two independent operations, two threads can both see the ID as missing:

~~~text
Thread A: contains(id) -> false
Thread B: contains(id) -> false
Thread A: put(id, A)
Thread B: put(id, B)
~~~

The Map ends up with only one entry at that ID, yet both threads may have concluded the ID was free. The later write can replace the earlier write.

The test below places a synchronization gate right after the check step. It accurately simulates the TOCTOU window of a contains-then-put sequence:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import com.example.keyvalue.counter.Counter;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

class CheckThenPutRaceTest {

    @Test
    void twoWritersCanBothObserveAnUnusedId() throws Exception {
        MapKeyValueAdapter adapter =
                new MapKeyValueAdapter(KeySpaceStore.create());

        CountDownLatch bothChecked = new CountDownLatch(2);
        CountDownLatch allowPut = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<Boolean> attempt =
                    () -> {
                        boolean absent =
                                !adapter.contains("C-1", "counters");

                        bothChecked.countDown();
                        if (!allowPut.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Timed out waiting to put");
                        }

                        if (absent) {
                            adapter.put(
                                    "C-1",
                                    new Counter("C-1", 1),
                                    "counters");
                        }
                        return absent;
                    };

            Future<Boolean> first = pool.submit(attempt);
            Future<Boolean> second = pool.submit(attempt);

            assertThat(bothChecked.await(5, TimeUnit.SECONDS)).isTrue();
            allowPut.countDown();

            assertThat(first.get(5, TimeUnit.SECONDS)).isTrue();
            assertThat(second.get(5, TimeUnit.SECONDS)).isTrue();
            assertThat(adapter.get("C-1", "counters")).isNotNull();
            assertThat(adapter.count("counters")).isEqualTo(1);
        } finally {
            allowPut.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Both futures return true because both threads checked before either wrote. Two puts to the same key then execute; the Map keeps only one entry, and the final value depends on write order.

This test intentionally exercises the contains/put primitives to control interleaving. It proves that two separate operations do not form an atomic insert-if-absent operation. When testing the `KeyValueTemplate.insert` path directly, you can use an adapter test double that pauses after contains, or write a contended integration test repeated multiple times and verify the adapter's contract. Never conclude that a sequence is atomic just because a stress test failed to reproduce the race.

## 6. Why Unique IDs Do Not Solve Every Race

Generating random IDs or UUIDs reduces the chance that two valid requests pick the same key. However, if business rules require a user-chosen code to be unique, random IDs cannot replace uniqueness checks.

For example:

- Two requests both create product code SKU-100.
- Both verify the keyspace does not contain SKU-100 yet.
- Both write.

If the backend only provides check-then-put, both can believe they succeeded. Using unique keys only prevents collisions between independently generated IDs; it does not resolve contention on the same business ID.

For queries, unique IDs also do not isolate tests or requests from other data in the same keyspace. A `findAll` query can still see every entry.

## 7. Race Conditions When Mutating Object References Directly

MapKeyValueAdapter typically stores object references. If two threads read the same Counter and mutate it directly:

~~~java
Counter counter = operations.findById("C-1", Counter.class)
        .orElseThrow();

counter.setValue(counter.getValue() + 1);
operations.update("C-1", counter);
~~~

Both threads can access the `value` field on the same instance simultaneously. The `int` field `value` is not volatile and addition is not atomic. The outer Map being a ConcurrentHashMap does not make fields inside Counter thread-safe.

Ways to reduce risk:

- Use immutable entities or create replacement objects instead of mutating shared objects.
- Do not hold mutable entities across threads without synchronization rules.
- Encapsulate read-modify-write in an atomic store primitive.
- Use version checks or compare-and-set if supported by the adapter.

Creating a replacement object avoids data races on the old object, but does not prevent lost updates by itself. If two threads both read snapshot 0 and write replacement 1, one update is still lost.

## 8. Single-JVM Solution: Locking the Entire Read-Modify-Write

If the application runs as a single instance and all update paths go through the same service instance, you can use synchronized or a Lock to guard the entire read, compute, and write sequence.

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CounterService {

    private final KeyValueOperations operations;
    private final Object counterLock = new Object();

    public CounterService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public int increment(String id) {
        synchronized (counterLock) {
            Counter current = operations.findById(
                    id, Counter.class).orElseThrow();

            Counter updated =
                    new Counter(id, current.getValue() + 1);

            operations.update(id, updated);
            return updated.getValue();
        }
    }
}
~~~

The lock must span both the read and the write. If only the update call is locked, two threads can still read the same old value before acquiring the lock.

The example above uses one shared lock for all counters. If there are many independent IDs under high load, a per-ID locking strategy may be needed; in that case, manage lock lifecycles carefully so you do not create an unboundedly growing Map of locks.

Limitations of synchronized:

- Only synchronizes threads sharing the same monitor within the same JVM.
- Does not protect against another service instance or another process.
- Does not protect if other code writes directly via KeyValueOperations bypassing CounterService.
- Does not provide durable transactions or rollback.

Therefore, this is suitable for a single-process application with a controlled write path, not a distributed locking mechanism.

## 9. Using Atomic Backend Primitives

If the backend offers atomic operations such as increment, compare-and-set, or put-if-absent, encapsulate those operations in the adapter or a dedicated infrastructure port.

Example capability contract:

~~~java
public interface AtomicCounterStore {

    int increment(String keyspace, String id);

    boolean insertIfAbsent(
            String keyspace,
            String id,
            Counter initialValue
    );
}
~~~

The service simply requests one atomic business operation:

~~~java
public int increment(String id) {
    return atomicCounterStore.increment("counters", id);
}
~~~

The implementation must use a primitive that the backend genuinely guarantees to be atomic. Example with a dedicated ConcurrentMap:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

private final ConcurrentMap<String, AtomicInteger>
        counters = new ConcurrentHashMap<>();

public int increment(String id) {
    return counters
            .computeIfAbsent(
                    id,
                    ignored -> new AtomicInteger())
            .incrementAndGet();
}
~~~

This is an example for a dedicated store, not an API provided out of the box by KeyValueOperations or MapKeyValueAdapter. If using Redis, a database, or another backend, the implementation must call that system's appropriate atomic/transaction command.

Do not assume you can grab MapKeyValueAdapter's internal Map and call compute across arbitrary keyspaces. The KeyValueAdapter contract does not provide a general atomic read-modify-write method.

## 10. Optimistic Locking and Versions

Another strategy is optimistic locking: each entity carries a version; an update succeeds only if the current version in the store still equals the version the caller read.

Desired flow:

~~~text
Read entity with version 5
        |
        v
Compute new value, expected version 5
        |
        v
UPDATE if version is still 5
        |
    +---+---+
    |       |
    v       v
 Success  Conflict:
          another thread wrote first
~~~

To prevent lost updates, checking the version and writing the new value must be a single atomic conditional operation in the backend. Merely adding an `@Version` field to an entity does not guarantee the adapter executes compare-and-set.

Before relying on optimistic locking, verify:

- Whether the adapter supports versioning.
- When the version is initialized and incremented.
- Whether the backend can atomically check the old version and write the new version.
- Which exception conflicts are translated into.
- Whether the service retries or returns a conflict error to the caller.

The default Map adapter should not be treated as an optimistic locking system simply because an entity has `@Version`. An implementation or additional mechanism that genuinely guards conditional updates is required.

## 11. Do Not Confuse Repository Save with Atomic Update

Repository save chooses insert or update based on entity newness according to EntityInformation. That decision resolves basic persistence semantics, not multi-thread contention.

For example, two threads read the same Product, modify two different fields, and call save. If each thread writes a full-entity snapshot, the second write can overwrite the field the first thread just updated. This is also a lost update, even though the ID did not change and both saves succeeded.

If the application only needs to change one field, consider an atomic field-level update operation in the backend instead of reading the whole entity and rewriting the entire snapshot. If the backend does not support it, use locking or conditional versioning.

## 12. Testing the Synchronization Solution

After adding a protection mechanism, write a test proving the final result equals the total number of completed operations.

Example with the synchronized service, running two threads incrementing the same counter:

~~~java
@Autowired
private KeyValueOperations operations;

@Autowired
private CounterService counterService;

@Test
void synchronizedServiceKeepsBothIncrements() throws Exception {
    operations.delete(Counter.class);
    operations.insert(new Counter("C-1", 0));

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> first = pool.submit(
                () -> counterService.increment("C-1"));
        Future<Integer> second = pool.submit(
                () -> counterService.increment("C-1"));

        first.get(5, TimeUnit.SECONDS);
        second.get(5, TimeUnit.SECONDS);

        Counter result = operations.findById(
                "C-1", Counter.class).orElseThrow();

        assertThat(result.getValue()).isEqualTo(2);
    } finally {
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        operations.delete(Counter.class);
    }
}
~~~

This test assumes both tasks invoke the same CounterService instance. If the test creates two separate service instances, each has a different monitor and synchronized does not protect them from each other.

For atomic backend primitives, similar tests should invoke multiple increments concurrently and assert the final value equals the total successful calls. Beyond the final value, also check failed operation counts, retries, and conflict exceptions if the API exposes those states.

## 13. Writing Stable Multi-Threaded Contention Tests

A concurrency test can fail with timeouts or deadlocks if executors and latches are not managed carefully. Apply these principles:

1. Use CountDownLatch or CyclicBarrier to control synchronization points.
2. Set timeouts on await and Future.get so tests never hang indefinitely.
3. Release latches in finally to unblock threads even if assertions fail.
4. Call shutdownNow and await executor termination.
5. Retrieve Future results so exceptions in worker threads are rethrown to the test thread.
6. Clean up the keyspace before and after tests.
7. Do not run multiple tests sharing the same keyspace in parallel without isolation.

To test more threads, increase worker counts and iterations while keeping synchronization explicit. Stress tests add evidence of load handling; barrier-based tests remain essential for deterministically reproducing known interleavings.

## 14. Other Race Conditions to Recognize

| Scenario | Contention Window | Possible Consequence |
|---|---|---|
| Check-then-put | Between contains and put | Two callers both think the ID does not exist |
| Read-modify-write | Between read and update | Lost update |
| Delete-then-insert | Between delete and insert | Another thread reads transient state or claims the ID |
| Read-then-delete | Between read and delete | Deletes an object already updated by another thread |
| Query-then-act | Between conditional query and action | Data changes after checking the condition |
| Shared mutable entity | While multiple threads mutate the same object | Data race and inconsistent state |

For each business flow, identify which invariants must hold and which points must execute atomically. Not every operation needs a lock; only protect sequences whose correctness depends on no updates interleaving in between.

## 15. Scope of Guarantees by Adapter Type

| Mechanism | Multiple Threads in One JVM | Multiple Instances/JVMs | Notes |
|---|---|---|---|
| ConcurrentHashMap | Individual Map operations are thread-safe | Store is not shared | Does not automatically make read-modify-write atomic |
| synchronized in service | Yes, if sharing the same instance/monitor | No | Every write path must use the same lock |
| AtomicInteger/ConcurrentMap primitive | Yes, within that store | No if store is not shared | Atomic within the scope of the primitive and its key |
| Distributed lock | Possible | Possible | Requires leases, timeouts, fencing, and proper error handling |
| Backend transaction/CAS | Per backend guarantees | Per backend guarantees | Suitable when conditional updates across instances are needed |

The Map adapter is an in-memory store for a single process. If an application runs multiple replicas, each replica normally has its own Map. A Java lock on replica A does not stop replica B from updating its data; the two replicas may not even share the same dataset.

When shared state across multiple instances is required, use a shared backend with appropriate atomic semantics. Do not try to stretch synchronized or static locks into a distributed mechanism.

## 16. Common Mistakes When Writing Concurrency Tests

### Using Thread.sleep hoping a race appears

Sleep does not guarantee interleaving. Use a barrier or latch to force threads to the same point.

### Only asserting that no exception occurred

Both writes can succeed while still losing an update. Assert the final value and the count of completed operations.

### Using two different adapters in a lost-update test

Two adapters with separate stores do not contend on the same data. Ensure all threads share the same adapter/store.

### Mutating the same object reference directly

The Map adapter can return the same instance to multiple callers. To test lost updates at the read-modify-write level, capture values before synchronization and write replacement objects.

### Forgetting to retrieve Future results

Exceptions in worker threads may go unobserved if the test does not call get or join. Always collect results so errors propagate to the test thread.

### Not releasing latches when a test fails

A worker thread may block indefinitely. Set timeouts and release latches inside finally.

### Assuming ConcurrentHashMap guarantees unique inserts via contains then put

Two separate operations are not atomic. Use putIfAbsent, compute, an equivalent primitive, or synchronization covering the full sequence.

### Assuming @Version solves races automatically

Versions only protect if the adapter enforces atomic conditional checking and updating. Verify the implementation before relying on it.

## 17. Checklist for Reproducing and Handling Race Conditions

- [ ] Identified the business invariants to protect.
- [ ] Identified which operation sequences must be atomic.
- [ ] Test shares a single adapter/store when reproducing contention.
- [ ] Test controls interleaving with latches or barriers.
- [ ] Test does not use sleep as a synchronization mechanism.
- [ ] Test sets timeouts on latches and Futures.
- [ ] Executor is shut down in finally.
- [ ] Exceptions from worker threads propagate to the test thread.
- [ ] Lost-update test captures snapshots before opening the write gate.
- [ ] Check-then-put test verifies both threads observe the ID as absent.
- [ ] Distinguished thread-safe Map operations from business atomicity.
- [ ] synchronized is used only within one JVM and one shared lock.
- [ ] Adapter is verified to support CAS, versioning, or atomic primitives before relying on them.
- [ ] Multi-instance concurrent access to the backend has been evaluated.

## 18. Self-Check Exercises

1. Why does ConcurrentHashMap not prevent lost updates when code performs get, computes, and then puts?
2. What happens if two threads both read a Counter with value 0 and write a replacement with value 1?
3. How does CountDownLatch help reproduce lost updates deterministically?
4. Why is Thread.sleep not an appropriate synchronization tool in concurrency tests?
5. How can check-then-put create a race condition when two requests use the same ID?
6. Why do unique IDs not replace atomic insert-if-absent?
7. Which threads does synchronized inside a service instance protect, and which does it not?
8. When are backend atomic primitives or compare-and-set needed?
9. Why is merely adding @Version insufficient to claim the Map adapter prevents lost updates?
10. Why does a JVM lock fail to protect shared data across multiple replicas?

**Hint:** Run the lost-update test with two workers, then update the service to lock the entire read-modify-write and re-run. Compare the final values. Next, replace the lock with an atomic store primitive to observe the difference in scope of guarantees.

## References

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Java ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java CountDownLatch API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java Concurrency Utilities](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html)
