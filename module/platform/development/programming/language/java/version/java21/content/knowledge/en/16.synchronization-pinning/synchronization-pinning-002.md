# Distinguishing Lock Contention, Blocking, and Carrier Pinning

When running applications with virtual threads on Java 21, three phenomena that are often confused are **lock contention**, **blocking**, and **carrier pinning**. They are related, but they describe different problems: contention refers to competing for access to a synchronized resource, blocking refers to a thread having to wait, and pinning refers to a virtual thread being unable to detach from its carrier to yield the carrier to another task.

Properly distinguishing these three concepts helps identify the root cause reducing scalability. A waiting virtual thread does not necessarily keep a carrier occupied; a carrier only loses its ability to serve other virtual threads when a blocking operation occurs during a pinning situation or inside an operation that cannot unmount.

## 1. The Three Concepts and Their Relationships

| Concept | Description | Primary Impact |
|---|---|---|
| Lock contention | Multiple threads need the same lock; one thread holds the lock while others must wait | Increases wait time and reduces parallelism of the protected code section |
| Blocking | A thread pauses while waiting for I/O, a timer, a lock, a queue, a semaphore, or another condition | The task cannot proceed until the awaited condition is resolved |
| Carrier pinning | A virtual thread cannot unmount from its carrier platform thread at that point | If the virtual thread blocks while pinned, the carrier is also held and cannot run other virtual threads |

Contention can lead to blocking, but not all blocking is caused by lock contention. Pinning is also not synonymous with contention: a virtual thread can be pinned while executing inside a `synchronized` region without any other thread contending for the lock. Conversely, a virtual thread can wait for a lock through a mechanism that supports unmounting without holding a carrier while waiting.

## 2. Lock Contention: Multiple Threads Competing for the Same Lock

Lock contention occurs when multiple threads want to enter a code region protected by the same lock. Only the thread holding the lock may pass through the critical section; the remaining threads must wait until the lock is released.

```java
import java.util.concurrent.locks.ReentrantLock;

final class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity = 100;

    void reserve(int amount) {
        lock.lock();
        try {
            if (quantity >= amount) {
                quantity -= amount;
            }
        } finally {
            lock.unlock();
        }
    }
}
```

If multiple virtual threads call `reserve()` concurrently, they compete for the same `ReentrantLock`. Waiting for the lock increases latency; the longer the critical section, the longer other threads must wait.

Contention is an issue of competition level and lock hold duration. Using virtual threads does not eliminate the serialization limit created by a single lock. If a critical section protects a slow operation such as an HTTP call or database query, other threads may end up queuing for a long time.

## 3. Blocking: A Thread Is Waiting for a Condition

Blocking describes a waiting state; by itself it does not indicate whether the carrier is released. A virtual thread can wait on `Thread.sleep`, blocking I/O, `BlockingQueue.take()`, or `LockSupport.park()`; for operations supported by the JVM and libraries, the virtual thread is typically unmounted from its carrier during the wait.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

static void consume(BlockingQueue<String> queue) throws InterruptedException {
    // If the queue is empty, the virtual thread waits until an element is available.
    String message = queue.take();
    process(message);
}

static void example() {
    BlockingQueue<String> queue = new LinkedBlockingQueue<>();
    Thread consumer = Thread.startVirtualThread(() -> {
        try {
            consume(queue);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    });

    queue.add("order-42");
}
```

When `take()` has to wait, the virtual thread can yield its carrier so the carrier can run another virtual thread. When an item arrives, the virtual thread is woken up and can be mounted onto an available carrier. This is why virtual-thread-friendly blocking I/O scales better than the one-platform-thread-per-task model.

Not every blocking call can unmount. Native methods, foreign functions, or libraries that block in ways unsupported by the runtime can hold the carrier. You need to look at the specific type of operation rather than drawing conclusions solely from the fact that the code waits.

## 4. Carrier Pinning: A Virtual Thread Cannot Unmount

Carrier pinning occurs when a virtual thread must remain attached to its current carrier. In Java 21, key cases include:

- The virtual thread is executing inside a `synchronized` block or `synchronized` method.
- The virtual thread is executing a native method or foreign function.

Pinning by itself does not mean the carrier is blocked. If the virtual thread is running a short piece of code, the carrier is still executing normal work. Scalability problems arise when a virtual thread is pinned and then performs a blocking operation: the virtual thread cannot unmount, so the carrier is also held during the wait.

Java 21 example:

```java
final class RemoteConfig {
    private final Object lock = new Object();

    String refresh() {
        synchronized (lock) {
            // Holding the monitor while calling a blocking operation.
            return callRemoteService();
        }
    }
}
```

If `callRemoteService()` waits on the network while the virtual thread is inside the `synchronized` region, the virtual thread is pinned to the carrier for that blocking duration. The carrier cannot be reused to run another virtual thread until the waiting operation finishes and the virtual thread exits the pinned region.

This is a case to watch out for when running on Java 21. A short `synchronized` region with no blocking operations typically causes no significant issue; there is no need to remove `synchronized` from all code just because an application uses virtual threads.

## 5. Does Lock Contention Always Cause Carrier Pinning?

The two phenomena should not be equated. Contention indicates that a thread must wait for a lock; pinning indicates that a virtual thread cannot unmount from its carrier. The impact depends on the lock mechanism, the type of waiting operation, and the JDK version.

With `ReentrantLock`, the waiting mechanism based on `LockSupport.park()` can allow a virtual thread to unmount while waiting for the lock. Therefore, multiple virtual threads contending for a `ReentrantLock` can still cause latency and serialize work, but the waiting threads do not necessarily hold carriers.

In Java 21, monitor-based synchronization (`synchronized`) is a source of pinning to check. In particular, if code holds a monitor while performing I/O or another blocking operation, the carrier can be held. When seeing lock contention, measure and determine whether virtual threads are actually pinned; a contention metric alone does not prove carrier pinning.

## 6. Comparing synchronized and ReentrantLock in Java 21

| Criterion | `synchronized` on Java 21 | `ReentrantLock` |
|---|---|---|
| Mechanism | JVM monitor | Explicit lock in `java.util.concurrent.locks` |
| Lock contention | Threads not holding the monitor must wait | Threads not holding the lock must wait |
| Unmount capability while waiting | Can encounter pinning in JDK 21 monitor/`synchronized` scenarios | Park-based waiting usually allows virtual threads to unmount |
| Lock release | Automatic when exiting the `synchronized` block/method | Must call `unlock()` in `finally` |
| Prefer when | Short critical sections, simple logic, no long blocking | Capabilities like `tryLock` or `lockInterruptibly` are needed, or confirmed monitor pinning on JDK 21 must be avoided |

Example of using `ReentrantLock` to avoid holding a monitor while waiting for a service:

```java
import java.util.concurrent.locks.ReentrantLock;

final class ConfigService {
    private final ReentrantLock lock = new ReentrantLock();

    String refresh() {
        lock.lock();
        try {
            return callRemoteService();
        } finally {
            lock.unlock();
        }
    }
}
```

`ReentrantLock` does not eliminate contention. If one thread holds the lock during a network call, other threads still must wait for the lock. The difference is that virtual threads waiting for the lock can unmount via the park mechanism; however, the thread holding the lock is still performing a blocking operation and must be designed carefully.

Do not mechanically replace every `synchronized` with `ReentrantLock`. Converting increases responsibility for managing `unlock` and can alter semantics. Only consider it after confirming a pinning problem or when specific lock features are needed.

## 7. How to Diagnose Carrier Pinning

Do not infer pinning merely from the number of virtual threads or increased response time. Gather evidence from the runtime:

1. Record a Java Flight Recorder (JFR) trace during a representative workload.
2. Inspect the `jdk.VirtualThreadPinned` event and its accompanying stack trace to identify where the virtual thread was pinned.
3. Check whether pinning occurred inside a `synchronized` block/method or a native/foreign call.
4. Correlate pinning duration with throughput, latency, CPU utilization, and the number of busy carriers.
5. Modify a specific code region and re-run the same workload to compare.

Example of launching an application with JFR recording:

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true -jar app.jar
```

You can view the pinning events in the recording using the `jfr` tool:

```bash
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
```

The `jdk.VirtualThreadPinned` event records pinning cases that meet the event configuration criteria; the absence of events does not by itself prove that every blocking operation can unmount. JFR can be configured for deeper investigation. Java 21 also provides the diagnostic option `-Djdk.tracePinnedThreads=full` to print a stack trace when a virtual thread is pinned in a blocking scenario. This option is tied to JDK 21; when using newer JDKs, prioritize checking JFR and diagnostic documentation for the exact runtime rather than assuming this option still exists.

## 8. JDK Version Affects Monitor Pinning

The `synchronized` section above describes Java 21 behavior. Keep version boundaries clear when applying this to your current environment: starting in JDK 24, JEP 491 changed the mechanism so virtual threads can unmount when blocked inside a `synchronized` method or block. Therefore, Java 21 monitor pinning warnings should not be applied verbatim to JDK 24 and later.

Native methods and foreign functions can still cause virtual threads to be pinned. When upgrading JDKs, check documentation and JFR on the actual runtime rather than relying on assumptions from Java 21.

## 9. Design Principles to Reduce Impact

- Keep critical sections short; only protect state update operations that require atomicity.
- Avoid HTTP calls, database queries, queue waits, or sleeps while holding a `synchronized` monitor on Java 21.
- Avoid performing native/foreign calls that may block on virtual thread execution paths when avoidable.
- If waiting on a lock is necessary, consider park-based lock APIs such as `ReentrantLock`, after verifying synchronization requirements and measuring in practice.
- Separate lock contention from carrier pinning in dashboards and performance analysis; one increases latency, while the other can occupy carriers.
- Do not use `Thread.sleep()` or locks to throttle external resources; use semaphores, connection pools, or appropriate backpressure mechanisms.
- Measure on the exact JDK version and production-like workload before optimizing.

## 10. Quick Identification Table

| Symptom | Likely Cause | Next Check |
|---|---|---|
| Multiple threads waiting on the same lock; long critical section | Lock contention | Identify the lock owner and shorten the critical section |
| Virtual thread waits on I/O or queue; carrier is released | Unmountable blocking | Check whether the blocking API is supported by the runtime |
| JFR records `jdk.VirtualThreadPinned` with stack trace in `synchronized`/native | Carrier pinning | Inspect which blocking operation occurs inside the pinned region |
| Low throughput despite many virtual threads; a single lock is shared | Contention/serialization | Reduce sharing scope or change data design |
| Carrier busy for a long time while virtual thread waits on native call | Pinning due to native/foreign call | Consider an alternative API or isolate the operation on platform threads |

## 11. Usage and Verification for Java 21

Virtual threads are a final feature in Java 21 via JEP 444. You can use `Thread.startVirtualThread`, `Executors.newVirtualThreadPerTaskExecutor`, `ReentrantLock`, and JFR without enabling Preview features.

```bash
javac --release 21 -d out src/PinningDemo.java
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true -cp out PinningDemo
jfr print --events jdk.VirtualThreadPinned pinning.jfr
```

When deploying on a JDK newer than Java 21, verify runtime changes, especially the monitor pinning change from JDK 24. Do not generalize a Java 21-specific behavior into a rule for all Java versions.

## 12. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [Java SE 21 API — ReentrantLock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE 21 API — LockSupport](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 — Java Flight Recorder Event Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/jfr/jfr-event-reference.html)
