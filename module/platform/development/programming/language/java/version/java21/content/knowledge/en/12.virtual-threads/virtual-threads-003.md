# Virtual thread mount, unmount, and resume lifecycle

A virtual thread in Java 21 is not permanently bound to a platform thread. When it needs to run, the virtual thread scheduler attaches (mounts) the virtual thread onto a platform thread acting as a carrier. When the virtual thread waits on a blocking operation for which the JDK supports unmounting, the runtime detaches (unmounts) it from the carrier so the carrier can run another virtual thread. When the wait condition is satisfied, the virtual thread becomes runnable again and is mounted onto an available carrier.

The mount and unmount cycle can repeat many times throughout the lifetime of a virtual thread. The virtual thread's identity, call stack, and Java state are preserved across these transitions. Understanding this lifecycle helps explain why virtual threads can wait on I/O at a lower cost, while also identifying situations that cause the carrier to be held.

## 1. Virtual threads and carrier threads

A virtual thread is a `Thread` object scheduled by the runtime on top of platform threads. A platform thread currently executing a virtual thread is called a **carrier thread**.

Three concepts to distinguish:

- **Virtual thread:** represents the application's execution flow. It holds state, call stack, thread name, and Java properties such as `ThreadLocal`.
- **Carrier thread:** a platform thread executing the virtual thread's code while the virtual thread is mounted.
- **Scheduler:** the scheduler that distributes runnable virtual threads onto available carrier threads.

In JDK 21, the default scheduler is built on a `ForkJoinPool` in FIFO mode. This is a JDK implementation detail; applications should rely on the virtual thread contract rather than depending on a specific carrier or internal scheduling algorithm.

A virtual thread is not tied to one carrier for life. It can run on carrier A, unmount when waiting, and resume on carrier B. Carriers are reused to execute other virtual threads; the runtime does not create a separate platform thread each time a virtual thread starts or resumes running.

## 2. How do mount and unmount happen?

**Mount** occurs when the scheduler picks a runnable virtual thread and attaches it to an available carrier. The carrier executes the next segment of the virtual thread's code.

**Unmount** occurs when a virtual thread enters a wait operation where the runtime can suspend the virtual thread independently of the carrier. The runtime saves the virtual thread's continuation state, detaches it from the carrier, and returns the carrier to the scheduler. The carrier can then run another virtual thread.

When the wait event completes—such as sleep time expiring, socket data becoming ready, or an element appearing in a queue—the virtual thread returns to a runnable state. The scheduler picks a carrier to mount it back. The chosen carrier does not have to be the one that ran the virtual thread previously.

```mermaid
flowchart TD
    A[Virtual thread is created] --> B[Thread.start or executor receives task]
    B --> C[Scheduler places virtual thread on run queue]
    C --> D[Mount onto carrier]
    D --> E[Execute Java code]
    E --> F{Wait operation that can unmount?}
    F -->|No| E
    F -->|Yes| G[Unmount from carrier]
    G --> H[Virtual thread waits for event]
    H --> I[Event completes or times out]
    I --> C
    E --> J[Task finishes]
    J --> K[Virtual thread TERMINATED]
```

The diagram depicts the normal flow. If a virtual thread is pinned while performing a blocking operation, the unmount step may not occur; the carrier remains held until the operation completes.

## 3. Lifecycle from start to termination

A virtual thread typically goes through the following stages:

1. **NEW:** the virtual thread has been created but not yet started.
2. **Scheduled:** after `start()` or when an executor starts the task, the virtual thread becomes runnable work for the scheduler.
3. **Mounted and executing:** the virtual thread runs on a carrier.
4. **Unmounted and waiting:** upon encountering a blocking operation supporting unmount, the virtual thread suspends without occupying the carrier.
5. **Runnable again:** the wait event completes; the virtual thread is put back onto the run schedule.
6. **Mounted and resumed:** the scheduler may mount the virtual thread onto the same carrier as before or a different carrier.
7. **TERMINATED:** the `run` method or task ends, and the virtual thread does not continue running.

Mount/unmount steps can repeat many times between start and termination. A virtual thread does not necessarily unmount: a short or purely computational task may run continuously on a carrier until completion.

## 4. Example: virtual thread unmounts while sleeping and resumes afterward

`Thread.sleep` is an easily observable example of a wait operation that can unmount a virtual thread. The following example creates a virtual thread for a task and checks thread identity before and after sleeping:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadLifecycle {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> result = executor.submit(() -> {
                Thread current = Thread.currentThread();
                System.out.println("Virtual: " + current.isVirtual());

                Thread.sleep(500); // Virtual thread can unmount while waiting

                // Still the same virtual thread after being remounted.
                if (Thread.currentThread() != current) {
                    throw new IllegalStateException("Thread identity changed");
                }

                return "Task completed";
            });

            System.out.println(result.get());
        }
    }
}
```

During the sleep period, the virtual thread waits for the timeout and the carrier can run other tasks. Once 500 ms elapse, the virtual thread is put back on the run schedule by the scheduler and resumes from the statement after `Thread.sleep`.

The `current` variable still references the same virtual thread. The fact that the carrier may change does not change the result of `Thread.currentThread()` in application code: this method returns the executing virtual thread, not the carrier.

`Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread per submitted task; it does not create a pool to reuse virtual threads. This is the appropriate model for virtual threads: create threads per task and let the scheduler manage execution.

## 5. Operations that typically allow unmounting

Many blocking operations in the JDK library have been integrated so virtual threads can yield the carrier while waiting. Common examples include:

- `Thread.sleep(...)`: waits until sleep duration elapses or interrupted.
- `LockSupport.park(...)`: suspends until unparked or another wakeup condition occurs.
- Blocking socket operations in `java.net` APIs supported for virtual threads, such as waiting to receive data or connect.
- Synchronization constructs built on parking, such as waiting to take an element from a `BlockingQueue` or waiting on a semaphore.

When an operation is supported, the virtual thread can unmount while waiting and the carrier is freed for other work. This is especially useful for servers handling many requests with large I/O wait times.

You should not infer that every call labeled "blocking" is guaranteed to unmount. Behavior depends on the API and how the implementation carries out the operation. When evaluating a library, check the virtual thread compatibility of that specific API and measure on realistic workloads.

## 6. Resuming execution does not mean starting a new thread

When a virtual thread unmounts, the runtime does not terminate the task and create another thread to run the rest. The virtual thread remains the same `Thread` object and keeps its execution state to continue at the point where it paused.

This has several consequences:

- Local variables and the call stack of the waiting method are preserved.
- Control flow resumes where the blocking operation returns or throws an exception.
- `Thread.currentThread()` continues to return the same virtual thread.
- `ThreadLocal` belongs to the virtual thread and is not replaced merely because the virtual thread moved to another carrier.
- The carrier is freed while the virtual thread is actually unmounted; the virtual thread still exists and may hold heap resources or other application resources.

A virtual thread may hold a socket, a database connection, or a business object while waiting. Unmounting frees the carrier; it does not automatically close sockets, return connections to a pool, or release business resources. The application must still manage resource lifecycles properly.

## 7. Thread.State does not directly represent mount and unmount

Java does not add separate `Thread.State` values such as `MOUNTED` or `UNMOUNTED`. Virtual threads still use the standard states:

| State | General meaning |
|---|---|
| `NEW` | Not yet started |
| `RUNNABLE` | Executing or eligible to be executed by the scheduler |
| `BLOCKED` | Waiting to acquire an intrinsic monitor |
| `WAITING` | Waiting indefinitely for an action by another thread |
| `TIMED_WAITING` | Waiting for a specified period of time |
| `TERMINATED` | Finished execution |

You should not use `Thread.getState()` to deduce exactly which carrier a virtual thread is mounted on or which carrier is occupied. Java thread states describe execution status at a general level; mount/unmount is an internal runtime scheduling mechanism.

`Thread.getState()` is also meant for monitoring, not as a synchronization mechanism. If you need to wait for a task to finish, use `join`, `Future.get`, or an appropriate synchronization mechanism rather than polling thread state.

## 8. Pinning: cases where a virtual thread cannot unmount in Java 21

A virtual thread only releases its carrier if the runtime can separate the wait from the platform thread. In Java 21, there are cases where a virtual thread becomes **pinned** to its carrier. In that case, the virtual thread cannot unmount; if it performs a blocking operation, the carrier is also held for the entire wait duration.

Two important cases in Java 21:

1. The virtual thread is executing inside a `synchronized` block or `synchronized` method.
2. The virtual thread is executing a native method or foreign function.

Example of monitor pinning in Java 21:

```java
Object lock = new Object();

Thread virtual = Thread.ofVirtual().start(() -> {
    synchronized (lock) {
        try {
            Thread.sleep(500); // In Java 21, the virtual thread is pinned here
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
});

virtual.join();
```

`Thread.sleep` normally allows unmounting. However, in Java 21, the virtual thread holds the `synchronized` monitor, so it cannot unmount during the sleep. The carrier must wait along with the virtual thread.

Pinning does not make the program produce incorrect results. The issue is that if many virtual threads frequently block while pinned, the number of available carriers drops and concurrency scalability is affected.

### Note on JDK versions

Monitor pinning is a behavior to understand specifically when running **Java 21**. Starting in JDK 24, JEP 491 changes synchronization so that a virtual thread can unmount when blocked inside a `synchronized` block or method; therefore, the Java 21 monitor pinning warning should not be applied as a general rule to newer JDKs. Native methods and foreign functions can still pin a virtual thread when a blocking operation cannot be detached from the carrier.

For projects targeting Java 21, avoid holding monitors while performing I/O or prolonged wait operations if the critical section can be redesigned. There is no need to replace every `synchronized` with `ReentrantLock`: choose the locking mechanism based on required semantics and consider the actual JDK version running.

## 9. Identifying and reducing the impact of pinning

Java Flight Recorder provides the `jdk.VirtualThreadPinned` event to record cases where a virtual thread is pinned long enough according to the event's configured threshold. JFR can be used when investigating carriers being held in workloads with many virtual threads.

When pinning is found in Java 21, you should:

1. Identify the stack trace and the `synchronized` section or native/foreign call causing pinning.
2. Check whether the virtual thread performs I/O, sleep, or long waits inside the pinned region.
3. Narrow the critical section so it only protects the necessary state updates.
4. Move I/O or wait operations outside the monitor-held region if data correctness can be preserved.
5. Check native libraries and third-party libraries if the stack trace goes through native code.
6. Re-measure throughput, latency, and carrier usage after adjustments.

Not every mount or unmount needs manual tracking. Only investigate deeply when profiling indicates that pinning or carrier wait time is a bottleneck.

## 10. Virtual threads do not increase CPU capacity or external resources

Unmounting helps when tasks wait on I/O or a synchronization condition: the carrier can run another task instead of sitting idle. However, virtual threads do not inherently make a CPU-bound computation run faster.

The scheduler does not time-slice running virtual threads by preemptively suspending a virtual thread after a fixed CPU slice. A long-running computational task can continue occupying a carrier until it completes or yields via an appropriate mechanism. If the application is primarily compute-intensive, the number of carriers remains a finite resource and must be benchmarked like ordinary CPU-bound tasks.

Virtual threads also do not raise database connection pool limits, the number of sockets a target system accepts, or external service quotas. If tens of thousands of virtual threads simultaneously wait to acquire a small number of connections, they can still keep many tasks alive and put pressure on the system. Use pools, semaphores, timeouts, and backpressure to bound external resources according to actual capacity.

## 11. Usage principles

- Create virtual threads per task using `Thread.ofVirtual()` or `Executors.newVirtualThreadPerTaskExecutor()`.
- Let the scheduler manage carriers; do not depend on a specific carrier or assume a virtual thread always returns to the same carrier.
- Use JDK APIs that support virtual threads for common blocking operations.
- With Java 21, avoid prolonged blocking inside `synchronized` or native/foreign calls because this can pin carriers.
- Use JFR to investigate pinning when bottlenecks appear, instead of inferring from `Thread.State`.
- Limit external resources such as connection pools and service requests using appropriate mechanisms.
- Do not use virtual threads as a way to speed up CPU-bound tasks or as a thread pool to be reused.

## 12. Summary

Mounting attaches a virtual thread onto a carrier to execute; unmounting detaches a virtual thread from its carrier when it waits on an operation that can suspend independently; resuming puts the virtual thread back onto the run schedule to continue with its original call stack and identity. A virtual thread may move across multiple carriers during its lifetime.

In Java 21, blocking inside `synchronized` or native/foreign calls can pin a virtual thread and hold its carrier. This behavior must be clearly distinguished by version: JDK 24 changed monitor pinning via JEP 491, while native/foreign blocking still requires attention. When designing and operating applications, focus on wait operations, resource hold durations, and the unmounting capability of the APIs in use.

## References

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — virtual thread design and behavior finalized in Java 21, including scheduler, mount/unmount, and pinning.
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html) — API to create, start, inspect, and manage virtual threads.
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()`.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — changes to monitor pinning starting in JDK 24; used to distinguish Java 21 behavior from newer JDKs.
- [JDK Flight Recorder Runtime Events](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html) — runtime diagnostic tools, including monitoring virtual thread events.
