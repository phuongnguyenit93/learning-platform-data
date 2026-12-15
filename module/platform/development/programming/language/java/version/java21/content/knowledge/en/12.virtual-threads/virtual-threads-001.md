# The virtual thread, platform thread, and carrier thread model

Java 21 provides virtual threads as a lightweight kind of `java.lang.Thread` managed by the Java runtime. To understand how they work, it is necessary to distinguish three concepts: a **virtual thread** is a logical thread of the application, a **platform thread** is a Java thread bound to an OS thread, and a **carrier thread** is a platform thread currently executing a virtual thread.

Virtual threads help the thread-per-task programming model scale better for applications with many I/O-waiting tasks. The JVM manages scheduling virtual threads onto a pool of carrier platform threads; a virtual thread is not permanently bound to a single carrier for its entire lifetime.

## 1. Three types of threads in the Java 21 model

| Concept | Role | Relationship to OS thread |
|---|---|---|
| Virtual thread | Represents a Java task; scheduled and suspended/resumed by the JVM | Does not own a dedicated OS thread throughout its lifetime |
| Platform thread | Traditional Java thread, suitable for tasks that need to execute directly on an OS thread | Bound to an OS thread |
| Carrier thread | Platform thread used by the JVM scheduler to run a virtual thread at a given point in time | Is itself a platform thread acting as a carrier |

A carrier is not a separate `Thread` type that the application needs to create. It is the role of a platform thread while executing a virtual thread. When the virtual thread is unmounted, the carrier can be used to run another virtual thread.

## 2. Relationship between virtual threads and carrier threads

A virtual thread is scheduled by the JVM scheduler and mounted onto a carrier platform thread to run. At any given moment, a virtual thread runs on only one carrier. When a virtual thread performs a blocking operation that the JVM can handle by unmounting, the virtual thread is suspended and the carrier is released to run another task.

```text
Application virtual threads
  V1       V2       V3       V4       ...
   \        |        /        |
    \       |       /         |
     JVM virtual-thread scheduler
             |
     Carrier platform threads
       C1          C2          C3
        |           |           |
     OS thread   OS thread   OS thread
```

A virtual thread may be mounted onto one carrier, then unmounted while waiting for I/O, and later remounted onto a different carrier when it can resume. Therefore, you should not assume that a virtual thread always runs on the same platform thread.

The JVM does not need to create a new OS thread for every virtual thread. A smaller number of carrier platform threads can serve a much larger number of virtual threads, especially when tasks frequently wait on I/O.

## 3. How do platform threads and virtual threads differ?

Platform threads are the traditional choice. Each platform thread is bound to an OS thread, so the number of concurrent threads is significantly constrained by operating system resources and the stack/native resource cost of each thread.

A virtual thread is a `Thread` object managed by the JVM. A virtual thread's stack is managed in a way that allows the runtime to suspend and resume the thread without holding a dedicated OS thread throughout the wait time. This makes creating many threads for many blocking tasks feasible.

Example of creating and identifying the two thread types using the Java 21 API:

```java
static void printThreadKind(String label) {
    Thread current = Thread.currentThread();
    System.out.printf(
            "%s: name=%s, virtual=%s%n",
            label, current.getName(), current.isVirtual());
}

static void compareThreadKinds() throws InterruptedException {
    Thread platform = Thread.ofPlatform()
            .name("platform-example")
            .start(() -> printThreadKind("platform"));

    Thread virtual = Thread.ofVirtual()
            .name("virtual-example")
            .start(() -> printThreadKind("virtual"));

    platform.join();
    virtual.join();
}
```

`Thread.isVirtual()` returns `false` for a platform thread and `true` for a virtual thread. In code running inside a virtual thread, `Thread.currentThread()` returns that virtual thread itself; the application does not need to access the carrier to interact with the current thread.

## 4. Why is the carrier released when a virtual thread waits?

Suppose a request needs to call an HTTP service and wait for a response. With a platform thread, the OS thread is typically held during the wait. With a virtual thread, compatible blocking APIs can cause the JVM to unmount the virtual thread from its carrier while waiting.

```text
Virtual thread V1 runs on carrier C1
          |
          | calls HTTP and waits for response
          v
V1 unmounts from C1
          |
          +---- C1 is used to run V2
          |
          v
HTTP response arrives
          |
          v
V1 is rescheduled and mounted onto an available carrier
```

When I/O completes, the virtual thread is woken up and the scheduler puts it back into execution. It may resume on a different carrier. This is the mechanism that enables many I/O-waiting tasks to coexist without holding an OS thread for each task.

Not every blocking call is guaranteed to release the carrier. The ability to unmount depends on the type of operation and the execution state; certain cases can cause the virtual thread to be pinned to its carrier.

## 5. The scheduler and the number of carriers

The JVM has a virtual-thread scheduler to distribute runnable virtual threads onto carrier platform threads. In the default Java 21 implementation, the scheduler uses a mechanism based on `ForkJoinPool` and a pool of worker platform threads.

The number of virtual threads can be larger than the number of carriers because most virtual threads may be waiting. However, the number of virtual threads actually running simultaneously still depends on the number of carriers and available CPU cores. Virtual threads do not increase the machine's number of processing cores.

Carriers are an implementation detail managed by the JVM. Typical applications do not need to create, hold references to, or coordinate carriers manually. Create and manage tasks using thread/executor APIs; let the JVM handle mounting, unmounting, and scheduling.

## 6. Thread-per-task example with virtual threads

`Executors.newVirtualThreadPerTaskExecutor()` creates a new virtual thread for each task submitted to the executor. This usage embodies the thread-per-task model:

```java
import java.util.concurrent.Executors;

public class VirtualThreadExample {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var profile = executor.submit(() -> loadProfile(42));
            var orders = executor.submit(() -> loadOrders(42));

            System.out.println(profile.get());
            System.out.println(orders.get());
        }
    }

    static String loadProfile(int userId) {
        // Replace with an I/O call, such as querying a profile service.
        return "profile-" + userId;
    }

    static String loadOrders(int userId) {
        // Replace with an I/O call, such as querying an order service.
        return "orders-" + userId;
    }
}
```

The executor closes upon exiting the `try` block and waits for submitted tasks to complete. `Future.get()` waits for the result; in real applications, data-loading methods typically call a database or a blocking HTTP client.

There is no need to create a pool to reuse virtual threads. The appropriate model is one virtual thread per task. If you need to limit the number of database connections, requests to external services, or concurrency levels, limit those resources using a connection pool, semaphore, or appropriate backpressure mechanism.

## 7. A virtual thread is not a carrier thread

Some common misconceptions:

- `Thread.currentThread()` inside a virtual thread task returns the virtual thread, not the carrier.
- A virtual thread can be mounted onto different carriers at different times; do not store business state in a carrier's `ThreadLocal`.
- `ThreadLocal` is attached to the virtual thread and preserves per-thread semantics. However, creating very large numbers of virtual threads can increase memory usage if each thread holds large data in `ThreadLocal`.
- A carrier thread is not a unit of work that the application should use to distribute requests. The application's unit of work is the virtual thread or the task submitted to an executor.
- A virtual thread is still a real thread in the Java model: it can be interrupted and has a name, state, stack trace, and thread properties per the Java API.

## 8. Pinning: when a virtual thread holds a carrier while blocking

In Java 21, a virtual thread can become pinned to its carrier when performing a blocking operation inside a `synchronized` region or while executing a native method. When pinned, the virtual thread cannot unmount via the normal mechanism; the carrier is held for the duration of that blocking operation.

Example of a synchronized region containing a blocking call:

```java
synchronized (lock) {
    callBlockingService();
}
```

If `callBlockingService()` waits for a long time, the virtual thread may hold the carrier for that entire duration. A short `synchronized` region without blocking operations is usually not a problem; care is needed when holding a monitor while waiting on I/O or a long wait.

When locking around potentially blocking code is needed in Java 21, you can consider `ReentrantLock` after properly evaluating synchronization semantics and ensuring it is always unlocked in `finally`. Do not replace `synchronized` mechanically; first determine whether pinning actually impacts your workload.

Pinning events can be observed using Java Flight Recorder with the `jdk.VirtualThreadPinned` event. Pinning diagnostics and behavior must be viewed according to the exact JDK version running: the `synchronized` behavior described here is that of Java 21; newer JDK versions have changed the monitor pinning mechanism.

## 9. When should you choose virtual threads or platform threads?

| Need | Typically suitable choice |
|---|---|
| Many concurrent requests, mostly waiting on database/HTTP | Virtual threads, one thread per task |
| Sequential-style blocking code needing higher I/O scalability | Virtual threads |
| Heavy CPU-bound tasks | Pool bounded by CPU capacity; virtual threads do not make computations run faster |
| Work requiring control over finite resources such as connections or API quotas | Virtual threads combined with resource limits |
| Integrating native libraries or blocking regions that can pin carriers | Measure and evaluate; may need to adjust synchronization or use platform threads depending on the case |

Virtual threads primarily improve scalability and throughput for workloads with significant wait times. They do not inherently make a database query faster, do not reduce the latency of an individual I/O operation, and do not eliminate limits of connection pools, memory, or dependent services.

## 10. Design principles

1. Use virtual threads as the unit of work; do not use carrier threads as an application abstraction.
2. Do not pool virtual threads; create one virtual thread per task or use `newVirtualThreadPerTaskExecutor()`.
3. Limit external resources using dedicated mechanisms; do not limit the number of virtual threads merely to mimic a platform thread pool.
4. Avoid holding a monitor or calling native code during long blocking waits when running Java 21; measure pinning before changing the design.
5. Do not assume a virtual thread always runs on the same carrier.
6. Do not use virtual threads to speed up CPU-bound work; performance still depends on core count and algorithms.
7. Measure throughput, latency, CPU, heap, connection count, and concurrency under realistic load before deployment.

## 11. Using with Java 21

Virtual Threads were finalized in Java 21 via JEP 444. APIs such as `Thread.ofVirtual()`, `Thread.isVirtual()`, and `Executors.newVirtualThreadPerTaskExecutor()` can be used directly without enabling Preview.

```bash
javac --release 21 -d out src/VirtualThreadExample.java
java -cp out VirtualThreadExample
```

Set the compiler release or toolchain to Java 21 to ensure source code uses the APIs of the target version. Do not add `--enable-preview` for virtual threads.

## 12. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Oracle — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle — Java Flight Recorder Events](https://docs.oracle.com/en/java/javase/21/docs/specs/jfr/jfr-event-reference.html)
