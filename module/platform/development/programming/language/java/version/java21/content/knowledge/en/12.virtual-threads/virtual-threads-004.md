# Relationship between virtual thread count and operating system thread count

A virtual thread is a `Thread` object managed by the JVM, whereas an operating system thread (OS thread) is a thread scheduled for execution by the operating system. In Java 21, a large number of virtual threads can be multiplexed onto a smaller pool of platform threads acting as carriers. Therefore, the application's virtual thread count does not need to equal the process's OS thread count.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), three concepts must be distinguished: virtual thread, carrier thread, and platform thread. This distinction helps explain why applications can create many concurrent tasks without creating one OS thread per task, while avoiding the expectation that virtual threads increase CPU core count or remove limits of databases, sockets, and external services.

## Three types of threads to distinguish

| Concept | Managed by | Role |
| --- | --- | --- |
| Virtual thread | JVM | Represents a Java task; can exist in large numbers and suspend while waiting on I/O or supported blocking operations |
| Platform thread | JVM and operating system | Java thread bound to an OS thread; can execute application code or act as a carrier for a virtual thread |
| Carrier thread | Platform thread managed by the virtual-thread scheduler | Executes a virtual thread's code while the virtual thread is mounted on the carrier |

A carrier thread is not a separate Java `Thread` type. It is a platform thread performing work on behalf of a virtual thread. When a virtual thread is mounted, the virtual thread's Java code runs on that carrier. When the virtual thread suspends and is unmounted, the carrier can run another virtual thread.

In addition to threads serving the application, a JVM process also has internal platform/OS threads for tasks such as garbage collection, JIT compilation, and runtime services. Thus, the process's total OS thread count also includes threads that do not directly process application tasks.

## Relationship between virtual threads and OS threads

In the traditional platform thread model, one Java platform thread typically corresponds to one OS thread. If an application creates a platform thread for each I/O-waiting task, those OS threads remain alive while waiting. A large number of OS threads can increase memory overhead, scheduling cost, and context switching.

With virtual threads, the relationship is no longer one-to-one:

- A virtual thread is mounted on a carrier platform thread while running Java code.
- A single carrier can sequentially execute many different virtual threads over time.
- When a virtual thread waits on a JDK-supported blocking operation, the JVM typically unmounts it from its carrier. The carrier is freed to run another virtual thread.
- When the wait condition completes, the virtual thread can be remounted on a suitable carrier; it does not have to return to the exact previous carrier.
- Many virtual threads can exist at the same time while the number of carriers and OS threads is significantly smaller.

```text
                JVM
   +----------------------------------+
   | Virtual-thread scheduler         |
   |                                  |
   |  Virtual threads                 |
   |  [V1] [V2] [V3] [V4] [V5] ...     |
   |     \\  |   /     \\              |
   |      \\ |  /       \\             |
   |   Carrier A       Carrier B      |
   +-------|---------------|----------+
           |               |
        OS thread       OS thread
           |               |
        CPU cores / OS scheduler
```

The diagram only illustrates the multiplexing relationship over time. It does not mean each virtual thread is permanently bound to one carrier, or that each carrier is always busy. When a virtual thread unmounts, the carrier can switch to another task.

## Why can the virtual thread count be larger than the OS thread count?

The difference lies in wait time. A task sending an HTTP request or querying a database may spend most of its time waiting for a response. If that task runs on a platform thread, the OS thread is typically held during the wait. If it runs on a virtual thread and the blocking operation is supported by the JDK, the virtual thread can suspend without holding a carrier for the entire wait time.

For example, an application needs to call multiple independent services. Each task can be represented by a virtual thread:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadExample {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> first = executor.submit(() -> callService("A"));
            Future<String> second = executor.submit(() -> callService("B"));
            Future<String> third = executor.submit(() -> callService("C"));

            System.out.println(first.get());
            System.out.println(second.get());
            System.out.println(third.get());
        }
    }

    private static String callService(String name) throws InterruptedException {
        Thread.sleep(500); // Illustrates a wait interval
        return "Completed service " + name
                + "; virtual=" + Thread.currentThread().isVirtual();
    }
}
```

`newVirtualThreadPerTaskExecutor()` creates one virtual thread for each submitted task. `Thread.sleep()` is a blocking operation that can yield the carrier in the case of a virtual thread. While one task is sleeping, the carrier can execute another task. `Thread.currentThread().isVirtual()` indicates whether the current thread is a virtual thread.

The example uses `Thread.sleep()` to illustrate the waiting mechanism, not to fully simulate network behavior. In real applications, JDK I/O APIs supporting virtual threads allow virtual threads to unmount while waiting. A native library or unsupported blocking operation may keep the carrier occupied.

## The scheduler and carrier thread count in Java 21

The virtual-thread scheduler decides which virtual thread runs on a carrier. In the JDK 21 implementation, the scheduler uses a `ForkJoinPool` in a scheduling mode suited for virtual threads. Implementation defaults in JDK 21 include:

- Default parallelism equals the number of available processors seen by the JVM, viewable via `Runtime.getRuntime().availableProcessors()`.
- Default maximum pool size is 256 carrier threads.
- System properties `jdk.virtualThreadScheduler.parallelism` and `jdk.virtualThreadScheduler.maxPoolSize` can alter the JDK implementation's scheduler limits.

These are implementation details of JDK 21, not a guarantee that every JVM or every Java version must use the same algorithm and numbers. Normally, there is no need to tune scheduler properties upfront. Measure realistic load and identify bottlenecks before changing configuration.

The number of carriers is not created by multiplying the number of virtual threads. The scheduler can use a pool of carriers to run many virtual threads over time. A waiting virtual thread that has unmounted does not need a dedicated carrier to continue existing.

## Virtual thread count does not equate to CPU parallelism

Virtual threads help manage many concurrent tasks, especially when tasks frequently wait on I/O. They do not create additional CPU cores and do not make a heavy computation run faster merely because the computation is placed in a virtual thread.

| Type of work | Impact of virtual threads |
| --- | --- |
| Many concurrent HTTP calls, mostly waiting for responses | Can increase concurrency capacity at lower thread cost |
| Many DB queries waiting for results | Can represent each task with a virtual thread, but must still respect connection pool and DB limits |
| Prolonged CPU-bound computation | Does not increase CPU capacity; parallelism remains limited by core count and scheduler |
| Tasks waiting on native APIs or code regions with pinning | Carriers may be held while waiting, reducing scalability |

If an application performs mostly CPU-bound computation, choose a level of parallelism aligned with the core count and measure throughput. Creating a very large number of virtual threads for CPU-heavy computations does not increase processing capacity and may increase scheduling or memory overhead.

## Virtual threads do not eliminate external resource limits

Creating virtual threads is much cheaper than creating a large number of platform threads, but that does not mean you can open unlimited connections or send unlimited requests to other services. Each task can still hold data, buffers, request contexts, sockets, or other application resources.

For example, an application might create 20,000 virtual threads to call a service, while the connection pool only has 100 connections. At a given moment, many tasks still have to wait their turn to use a connection. Sending too many concurrent requests can overload a database or external service.

Limit the actual resources that need protection:

- Use a connection pool to control the number of DB connections.
- Use a `Semaphore` to limit concurrent operations to a service when needed.
- Use appropriate timeouts, rate limiters, and retry policies to prevent accumulating tasks waiting too long.
- Monitor memory, sockets, file descriptors, and work queues; virtual threads still have costs to store task state and data.

Example using a semaphore to limit concurrent requests:

```java
import java.util.concurrent.Semaphore;

public class ServiceGate {
    private final Semaphore permits = new Semaphore(100);

    public String callProtectedService() throws InterruptedException {
        permits.acquire();
        try {
            return performRemoteCall();
        } finally {
            permits.release();
        }
    }

    private String performRemoteCall() {
        // Call remote service; replace with the application's actual client.
        return "response";
    }
}
```

The semaphore limits the number of tasks holding a permit, regardless of whether those tasks run on platform threads or virtual threads. Set the limit based on service capacity and connection pool size, not simply on how many virtual threads can be created.

## Pinning in Java 21 can keep carriers occupied

A virtual thread only frees its carrier when it can unmount at a supported blocking point. In Java 21, there are two important cases that can pin a virtual thread to its carrier:

- The virtual thread performs a blocking operation while holding an intrinsic lock, such as inside a `synchronized` block.
- The virtual thread performs a blocking operation while inside a native method or calling native code.

When pinned, the virtual thread cannot unmount from its carrier during that blocking call. The carrier is held back, so the scheduler cannot use that carrier to run another virtual thread. In Java 21, the scheduler does not automatically increase parallelism to compensate for this pinning case.

Example of a region at risk of pinning if the inner call blocks for a long time:

```java
public synchronized String load() throws InterruptedException {
    return blockingOperation();
}
```

If `blockingOperation()` waits long on I/O while the monitor is still held, the virtual thread may be pinned on the carrier. Not every entry into `synchronized` causes pinning; the issue occurs when a virtual thread blocks while holding the monitor.

When investigating, you can use Java Flight Recorder and monitor the `jdk.VirtualThreadPinned` event. If events show a synchronized region causing prolonged pinning, consider narrowing the lock-held region or moving the blocking operation outside the synchronized region while preserving data synchronization correctness. Do not replace every `synchronized` just because the application uses virtual threads; base decisions on metrics and synchronization correctness.

## Counting threads in the JVM and counting OS threads are two different things

When observing an application, verify which type of thread the tool is counting:

- OS tools typically report the JVM process's OS thread count. This number includes carrier/platform threads and internal JVM threads.
- The number of existing virtual threads can be much larger than the OS thread count, because virtual threads are managed by the JVM and can unmount while waiting.
- `ThreadMXBean` in Java 21 reports platform thread counts; do not use `getThreadCount()` alone to infer the total number of virtual threads.
- Java Flight Recorder supports observing virtual thread activity and related events, helping distinguish running, waiting, and pinning time.

Thus, if the OS shows that the process only has a moderate number of carrier/platform threads, that does not prove the application only has that many Java tasks. Conversely, a very large number of virtual threads does not prove they are all running in parallel on the CPU.

When measuring performance, observe concurrently the active task count, wait times, throughput, latency, CPU usage, connection count, and resource limits. A single thread count metric is insufficient to conclude whether the application is utilizing virtual threads effectively.

## Do not use virtual threads as a thread pool

Virtual threads are designed for one thread per task, rather than creating a pool of virtual threads for reuse. Creating a new virtual thread has low cost; load limiting should rely on semaphores, connection pools, or throttling mechanisms aligned with the resource.

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (int i = 0; i < 1_000; i++) {
        int taskId = i;
        executor.submit(() -> process(taskId));
    }
}
```

This executor creates a virtual thread for each task. When closing the executor in try-with-resources, the program waits for submitted tasks to complete. In real applications, handle results, errors, task cancellation, and limits on requests to external resources. There is no need to place a fixed-size pool just to reuse virtual threads.

## Selection and verification workflow

1. **Determine whether the work is mostly waiting or computing.** Virtual threads are most useful for many concurrent tasks with significant I/O wait time.
2. **Choose the one-task-per-virtual-thread model.** Use `Thread.startVirtualThread`, `Thread.ofVirtual()`, or `Executors.newVirtualThreadPerTaskExecutor()` depending on task management needs.
3. **Identify resources that need limiting.** Set limits at connection pools, semaphores, rate limiters, or API clients instead of arbitrarily limiting virtual thread count.
4. **Check blocking points and pinning.** Specifically review `synchronized` blocks holding locks during waits and native calls; use JFR to find hot spots.
5. **Observe the right thread type.** Distinguish virtual thread count, platform/carrier thread count, and OS thread count; do not use one metric for all.
6. **Measure under realistic load.** Compare throughput, latency, CPU, memory, and service limits before and after the change.
7. **Deploy with the appropriate JDK.** Virtual Threads are a stable feature as of Java 21; examples in this lesson do not require enabling preview.

The virtual thread count can be larger than the OS thread count because the JVM suspends and unmounts waiting virtual threads, then reuses carriers to execute other tasks. Carrier/platform threads remain the threads bound to OS threads, while virtual threads are lightweight units of work scheduled by the JVM. Understanding this relationship properly helps leverage Java 21 concurrency while keeping CPU, memory, and external resources under control.
