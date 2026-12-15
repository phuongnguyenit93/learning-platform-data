# Thread Safety and the Java Memory Model Still Apply to Virtual Threads

Virtual threads change how the JVM manages and schedules threads, but they do not change Java's thread safety rules. A virtual thread still reads and writes shared memory, can still create data races, and still requires synchronization when multiple tasks access mutable state.

The rules of the Java Memory Model (JMM) continue to apply: visibility, atomicity, and ordering must still be guaranteed using mechanisms such as `synchronized`, `volatile`, locks, atomic variables, or concurrent data structures. Unmounting a virtual thread from one carrier thread and mounting it onto another carrier does not automatically create a happens-before relationship.

## 1. Virtual Threads Do Not Change the Java Memory Model

A virtual thread is a `Thread` object scheduled by the JVM on platform threads. While running, it can be mounted on a carrier thread; when performing a blocking operation that can unmount, it temporarily yields the carrier so other tasks can run.

Mounting and unmounting are scheduling details. A program must not rely on them to infer that written data will automatically become visible in another thread. Memory rules still depend on the relationships defined by the JMM:

- **Visibility:** one thread sees another thread's writes when an appropriate synchronization relationship exists.
- **Atomicity:** an operation that must be treated as indivisible must be protected by an appropriate mechanism.
- **Ordering:** the compiler, CPU, and JVM may reorder operations if doing so does not change the behavior guaranteed by the JMM; happens-before relationships are required when observed order matters.

A dedicated virtual thread per request isolates the control flow and task-local data. It does not automatically protect singletons, caches, collections, or mutable objects referenced by multiple tasks.

## 2. Data Races Still Occur with Virtual Threads

The following example has a race condition bug:

~~~java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
~~~

The `value++` operator is not an atomic operation. Fundamentally, it reads the value, adds one, and writes the result. If two virtual threads execute this operation concurrently, both can read the same stale value and overwrite each other's result.

~~~java
var counter = new Counter();

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<?>> tasks = IntStream.range(0, 10_000)
            .mapToObj(ignored -> executor.submit(counter::increment))
            .toList();

    for (Future<?> task : tasks) {
        task.get();
    }
}

System.out.println(counter.value()); // Not guaranteed to be 10_000
~~~

Waiting for all `Future`s to complete ensures the tasks have finished before reading the result, but it does not make the counter increments atomic. Synchronization must be placed at the shared update operation.

## 3. Protecting Mutable State with synchronized

`synchronized` still provides mutual exclusion and memory visibility as before. Virtual threads contending for the same monitor must still follow the same locking rules:

~~~java
final class SafeCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int value() {
        return value;
    }
}
~~~

When a thread exits a `synchronized` block or method on a monitor, that unlock operation happens-before a subsequent lock on the same monitor. Therefore, updates are serialized and a thread that acquires the lock later can observe previous writes.

The same object can be used as a lock inside a block:

~~~java
final class Inventory {
    private final Object lock = new Object();
    private int available = 10;

    boolean reserve(int quantity) {
        synchronized (lock) {
            if (quantity <= 0 || available < quantity) {
                return false;
            }
            available -= quantity;
            return true;
        }
    }
}
~~~

It is important that all read and write paths requiring coordination use the same synchronization rule. If one method reads `available` outside the lock while another updates it inside the lock, locking on one side only is not enough to guarantee visibility and consistency.

## 4. Using volatile When Visibility Is Needed Without Compound Operations

`volatile` is suitable when one thread publishes a value and other threads only need to observe the new value, provided the operation does not require an atomic read-modify-write sequence.

~~~java
final class StopSignal {
    private volatile boolean stopped;

    void requestStop() {
        stopped = true;
    }

    void runTask() {
        while (!stopped) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Perform a short unit of work.
    }
}
~~~

A write to a `volatile` field happens-before subsequent reads of that same field. Thus, `runTask()` can observe the stop request published via `requestStop()`.

However, `volatile` does not make `value++` atomic:

~~~java
private volatile int count;

void increment() {
    count++; // Still a read-modify-write operation; updates can be lost.
}
~~~

If atomic updates to a single value are needed, use `AtomicInteger`, `AtomicLong`, or an appropriate locking mechanism.

## 5. Atomics and Concurrent Data Structures

For simple counters, `AtomicInteger` provides atomic update operations:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Integer>> tasks = IntStream.range(0, 10_000)
            .mapToObj(ignored -> executor.submit(
                    () -> {
                        return counter.incrementAndGet();
                    }))
            .toList();

    for (Future<?> task : tasks) {
        task.get();
    }
}

System.out.println(counter.get()); // 10000
~~~

If there are many contended updates and only the final sum is needed, `LongAdder` can reduce contention in some workloads:

~~~java
LongAdder requests = new LongAdder();

void recordRequest() {
    requests.increment();
}

long totalRequests() {
    return requests.sum();
}
~~~

`LongAdder.sum()` is not an atomic snapshot with respect to ongoing concurrent updates; it is suitable for statistics and aggregation, and does not replace `AtomicLong` when a linearizable value is needed for business logic.

When multiple tasks operate on a shared map or set, consider `ConcurrentHashMap` or an appropriate concurrent structure. These collections provide concurrency guarantees for their documented operations, but they do not automatically make a sequence of multiple separate operations an atomic transaction.

For example, the following check-then-act pattern is unsafe when multiple threads run concurrently:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

With `ConcurrentHashMap`, use a combined operation like `putIfAbsent()` if that is the intent:

~~~java
map.putIfAbsent(key, value);
~~~

## 6. Happens-Before When Starting and Waiting for Tasks

The JMM defines synchronization relationships that do not depend on whether a thread is a platform or virtual thread:

| Relationship | Guarantee |
|---|---|
| Data writes before `Thread.start()` | Happens-before operations in the started thread |
| Operations in a thread before it terminates | Happens-before another thread detects thread termination via a successful `join()` |
| Monitor unlock | Happens-before a subsequent lock on the same monitor |
| Write to a `volatile` field | Happens-before a subsequent read of the same field |
| Actions before submitting a task to an `Executor` | Happens-before the task's actions |
| Actions in a task | Happens-before retrieving the result successfully via `Future.get()` |

For example, after `Future.get()` returns successfully, the receiving thread can observe the writes made by the task before completion according to `Future`'s memory consistency guarantees. However, if multiple tasks update a shared mutable variable, they still need coordination to avoid races among those tasks themselves.

Do not use `Thread.sleep()` or `Thread.yield()` to try to make a write visible in another thread. Those two calls do not establish a happens-before relationship.

## 7. Data Sharing and Thread Confinement

A simple way to reduce the need for synchronization is to let each task own its own mutable data:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Result> result = executor.submit(() -> {
        var localBuffer = new StringBuilder();
        localBuffer.append("request data");
        return process(localBuffer.toString());
    });

    Result value = result.get();
}
~~~

`localBuffer` is only used by that task, so no lock is needed to protect it. This approach is called thread confinement: mutable state is confined to a single thread or task and is not shared concurrently.

When data needs to be passed between tasks, prefer passing immutable objects or copies with clear ownership. If sharing a mutable object, clearly define who is allowed to read, who is allowed to write, and which synchronization mechanism protects it.

Virtual threads fit the one-task-per-thread model, but `ThreadLocal` should not be used as a way to pool resources. The number of virtual threads can be large, so storing a large object or expensive resource in each `ThreadLocal` can significantly increase memory usage and the number of retained resources. Use bounded pools or pass dependencies explicitly when resources need to be shared.

## 8. Safe Publication and Immutable Objects

An object must be published to other threads safely. Common approaches include:

- Assigning the reference to a `volatile` field.
- Writing and reading the reference under the same monitor.
- Placing the object into a concurrent collection according to that collection's guarantees.
- Passing the object through a synchronization mechanism such as `Executor` and receiving the result via `Future`.
- Initializing the object before calling `Thread.start()` for the thread that receives the object.

`final` fields have special JMM initialization guarantees: if an object is properly constructed and does not allow `this` to escape before the constructor completes, other threads can observe the initialized `final` values even if the reference is published via an unsynchronized path. However, this guarantee does not replace safe publication for other mutable state of the object and does not make a mutable object thread-safe.

A `record` has `final` components and is well-suited for representing data by value, but a record's immutability is shallow. If a component contains a mutable `List` or another mutable object, the contents of that component can still change after the record is created.

## 9. synchronized, ReentrantLock, and Pinning on Java 21

On Java 21, a virtual thread can be pinned to its carrier thread when executing a blocking operation inside a `synchronized` block or `synchronized` method, or while executing a native method. Pinning is a scalability and performance issue; it does not invalidate the mutual exclusion or happens-before guarantees provided by monitors.

An example to check on the Java 21 runtime:

~~~java
synchronized (lock) {
    remoteClient.callBlockingService();
}
~~~

If the call inside the block waits for a long time, the carrier thread can be held while the virtual thread is pinned. Keep critical sections short and avoid slow I/O calls while holding an intrinsic monitor if correctness can be preserved by restructuring the operation.

`ReentrantLock` can be useful in an appropriate design because waiting for the lock is based on parking, allowing the virtual thread to wait without necessarily holding a carrier. However, replacing `synchronized` with `ReentrantLock` does not automatically fix race conditions and does not eliminate all forms of pinning, such as native calls. Always release the lock in `finally`:

~~~java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

According to JEP 491, starting in JDK 24, virtual threads are no longer pinned solely due to blocking inside a `synchronized` block or method. If an application runs on JDK 21, monitor pinning must still be evaluated according to Java 21 behavior; if running on a newer JDK, use documentation and diagnostic tools for the exact runtime version. Native methods and other pinning cases still need to be checked separately.

## 10. How to Verify Thread Safety Before Deployment

When migrating a processing path to virtual threads, review:

1. **Shared state:** identify which singletons, caches, collections, counters, and mutable objects are accessed by multiple tasks.
2. **Synchronization rules:** check whether all read/write paths of the same state use the same protection mechanism.
3. **Atomicity:** look for read-modify-write sequences like `count++`, check-then-update on maps, or updates to multiple fields that must remain consistent.
4. **Visibility:** determine whether data is published via `volatile`, a monitor, a concurrent collection, `Executor`/`Future`, or which happens-before mechanism.
5. **Thread confinement:** keep buffers, builders, and temporary data within the task scope whenever possible.
6. **Per-thread resources:** check whether `ThreadLocal` holds large objects, connections, or resources that must be closed.
7. **Pinning:** on Java 21, check blocking inside `synchronized` and native methods; measure on the actual deployment runtime.
8. **Contention testing:** use representative concurrent load, verify business invariants, and observe race conditions, deadlocks, starvation, and contention levels.

Do not rely on running tests multiple times without seeing errors to conclude that code is thread-safe. Race conditions can depend on execution scheduling and may only appear under specific load or timing. Rely on the JMM, synchronization constructs, and purposeful testing.

## 11. Key Takeaways

- Virtual threads are still Java threads and follow the same Java Memory Model.
- Mounting, unmounting, or switching carriers does not automatically create visibility or happens-before.
- `synchronized`, `volatile`, atomics, and concurrent collections remain the tools for guaranteeing thread safety.
- One virtual thread per task does not automatically make shared singletons, caches, or mutable state safe.
- `Future.get()`, `Thread.start()`, `join()`, and other synchronization mechanisms have happens-before guarantees defined by the JMM.
- On Java 21, monitor pinning can affect performance when blocking inside `synchronized`; pinning does not alter the correctness of the locking mechanism.

Thread-safe design for virtual threads is fundamentally thread-safe design for Java: define data ownership, protect shared state, and rely on guaranteed happens-before relationships.
