# Virtual Threads, Carrier Threads, and the Scheduler

## 1. What problem do virtual threads solve?

Server applications typically handle many concurrent requests. A single request may spend most of its time waiting on a database, HTTP service, socket, queue, or timer. If each request occupies a platform thread for the entire wait duration, the number of operating system threads to manage can grow large, bringing memory, context-switch, and scheduling overhead.

A **virtual thread** is a thread managed by the JVM with significantly lower creation and maintenance cost than creating one platform thread per task. Java can maintain a very large number of virtual threads while using a smaller set of platform threads as **carrier threads** to execute them on the CPU.

Virtual threads fit the *thread-per-task* model: each request or task has its own thread, code can be written in a familiar sequential style, and when a task waits in a JVM-supported blocking operation, the virtual thread can yield its carrier so another task can run.

Virtual threads do not make CPUs faster and do not turn a CPU-bound task into infinitely parallel execution. The greatest benefit typically appears in workloads with many concurrent tasks that spend most of their time waiting on I/O or other resources.

## 2. Distinguishing virtual threads, carrier threads, and platform threads

| Concept | Managed by | Role |
|---|---|---|
| Virtual thread | JVM | Represents a Java task; has its own stack and state, and can be mounted/unmounted from a carrier |
| Carrier thread | Used by JVM scheduler; itself a platform thread | Provides the execution thread to run a virtual thread on the CPU |
| Platform thread | Created by JVM and scheduled by OS | Thread bound to an OS thread; can run Java code or act as a carrier |

A carrier thread is essentially a platform thread used by the scheduler to execute virtual threads. It is not a third kind of operating system thread.

### 2.1. The M:N model

Virtual threads use an **M:N** mapping model: many virtual threads are multiplexed onto a smaller group of carrier platform threads. The OS schedules the carriers; the JVM scheduler decides which virtual thread runs on which carrier.

```mermaid
flowchart TB
    subgraph V[Java virtual threads]
      V1[Virtual thread A]
      V2[Virtual thread B]
      V3[Virtual thread C]
      V4[Virtual thread D]
      V5[Virtual thread E]
    end
    subgraph S[JVM virtual-thread scheduler]
      Q[Queue and scheduling]
    end
    subgraph C[Carrier platform threads]
      C1[Carrier 1]
      C2[Carrier 2]
    end
    OS[Operating system scheduler]
    V1 --> Q
    V2 --> Q
    V3 --> Q
    V4 --> Q
    V5 --> Q
    Q --> C1
    Q --> C2
    C1 --> OS
    C2 --> OS
```

The diagram illustrates a single point in time. A virtual thread is not permanently pinned to one carrier across its entire lifecycle. It can run on one carrier, unmount while waiting, and then be mounted onto another carrier when resuming.

### 2.2. Virtual thread stacks

Platform threads typically have a stack tied to an operating system thread. Virtual threads use a stack managed via the JVM's continuation mechanism; stack chunks can be stored on the heap and grow as needed. Virtual threads do not need to reserve a large, fixed native stack region per task the way platform threads usually do.

This reduces overhead when there are very many waiting threads. However, virtual threads still require memory for objects, stack chunks, `ThreadLocal`, and task state. Creating millions of virtual threads does not mean zero cost.

## 3. Lifecycle and states of a virtual thread

A virtual thread has a Java lifecycle similar to a regular thread:

1. Created but not yet running (`NEW`).
2. `start()` is called and it enters the scheduler.
3. Mounted onto a carrier for execution.
4. Can unmount upon entering a wait/blocking operation supported by the runtime.
5. Remounted by the scheduler when ready to resume.
6. Terminates (`TERMINATED`) when `run()` finishes or exits via an exception.

`Thread.State` values such as `RUNNABLE`, `WAITING`, or `TIMED_WAITING` are still used. However, the Java thread state does not fully indicate whether a virtual thread is sitting in the scheduler queue or mounted on a carrier. When investigating, combine thread dumps, JFR, and carrier information.

Virtual threads are daemon threads. Therefore, a running virtual thread will not keep the JVM alive by itself once all non-daemon platform threads have terminated. Applications need platform threads or an appropriate lifecycle mechanism to keep the process running.

## 4. Creating virtual threads in Java

Virtual threads were standardized in Java 21. They can be created directly with a builder:

```java
public class VirtualThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.ofVirtual()
                .name("report-worker")
                .start(() -> System.out.println(
                        "virtual=" + Thread.currentThread().isVirtual()));

        thread.join();
    }
}
```

Or using the convenience factory:

```java
Thread thread = Thread.startVirtualThread(() -> processRequest());
thread.join();
```

`Thread.currentThread().isVirtual()` indicates whether the current thread is a virtual thread.

### 4.1. Using ExecutorService in a one-task-per-thread model

In applications, a common approach is `Executors.newVirtualThreadPerTaskExecutor()`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class TaskExecutorDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> first = executor.submit(() -> loadCustomer("C-100"));
            Future<String> second = executor.submit(() -> loadCustomer("C-200"));

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }

    static String loadCustomer(String id) throws InterruptedException {
        // Illustrates an interruptible wait operation.
        Thread.sleep(100);
        return "customer=" + id;
    }
}
```

This executor creates a new virtual thread for each submitted task. It is not a pool reusing a fixed number of virtual threads. When closing the executor with try-with-resources, it stops accepting new tasks and waits for submitted tasks to finish per the `ExecutorService.close()` contract.

### 4.2. Thread-per-request server pattern

A server can accept connections and hand each connection off to a virtual thread:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadServer {
    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(8080);
             ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            while (true) {
                Socket accepted = server.accept();
                executor.submit(() -> {
                    try (Socket client = accepted) {
                        handle(client);
                    } catch (IOException e) {
                        // Log or handle errors for this connection.
                    }
                });
            }
        }
    }

    static void handle(Socket client) throws IOException {
        // Read request, call services, and write response.
    }
}
```

This example focuses on concurrency structure; a production server needs protocol handling, timeouts, connection limits, error handling, and shutdown. Using virtual threads does not eliminate the need to limit external resources such as database connections or concurrent requests allowed.

## 5. Carrier threads and the virtual-thread scheduler

### 5.1. What does the scheduler do?

The virtual-thread scheduler is the JDK component that dispatches runnable virtual threads onto carrier platform threads. The scheduler coordinates putting tasks into execution, handling unmounted tasks, and rescheduling tasks when they are ready to continue.

In modern HotSpot/JDK, the default scheduler is implemented using a dedicated `ForkJoinPool` in a mode suited for virtual threads. This is an implementation detail, not an API for applications to control individual virtual threads.

Key points:

- The scheduler has a target parallelism level, typically based on available CPUs.
- Carriers are platform threads; the OS schedules carriers onto CPUs.
- When a virtual thread unmounts, the carrier can run another virtual thread.
- The scheduler does not create a dedicated platform thread for each virtual thread.
- Applications generally do not need to manage carriers or write their own scheduler.

### 5.2. The scheduler vs. the application's ExecutorService

`ExecutorService` is the application API for submitting and managing tasks. `newVirtualThreadPerTaskExecutor()` creates a virtual thread per task. The scheduler is the underlying runtime mechanism that picks carriers to execute those virtual threads.

```text
Application code
    |
    v
ExecutorService: one virtual thread per task
    |
    v
Virtual-thread scheduler (JDK)
    |
    v
Carrier platform threads
    |
    v
Operating system / CPU
```

Avoid building a small pool of virtual threads just to reuse threads the way you would with platform threads. Virtual threads are designed to be created per task and then terminate. If you need to limit the number of tasks accessing a resource, limit that resource using a semaphore, connection pool, or bulkhead mechanism.

### 5.3. Scheduler properties

HotSpot provides several system properties for tuning the scheduler, commonly:

- `jdk.virtualThreadScheduler.parallelism`: the target parallelism level of the scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: the upper bound on the carrier pool in the corresponding implementation.

Example startup configuration:

```bash
java -Djdk.virtualThreadScheduler.parallelism=8 \
     -jar app.jar
```

These are JDK implementation properties, not a way to limit the number of virtual threads. Do not increase parallelism merely because the virtual thread count is high. Measure CPU, wait times, pinning, throughput, and resource limits before tuning.

## 6. Mount and unmount: how virtual threads yield carriers

When a virtual thread is mounted, its continuation is running on a carrier. If the virtual thread invokes a blocking operation integrated by the JDK to support virtual threads, the runtime can save the necessary stack state, unmount the virtual thread from its carrier, and let the carrier execute another virtual thread.

When the wait completes, the virtual thread becomes runnable and the scheduler can mount it onto a carrier, possibly a different one than before.

```mermaid
sequenceDiagram
    participant V as Virtual thread A
    participant S as Scheduler
    participant C as Carrier thread
    participant IO as I/O resource
    S->>C: Mount virtual thread A
    C->>V: Execute Java code
    V->>IO: Blocking read / wait
    V->>S: Unmount and park
    Note over C: Carrier is available for other work
    S->>C: Mount virtual thread B
    C->>V: Later resume virtual thread A
    V->>IO: Continue after I/O completion
```

Unmounting does not mean the task is canceled. The virtual thread still exists, retains its logical state, and resumes from the wait point when the condition is ready.

### 6.1. Blocking operations that usually unmount

The JDK integrates virtual thread support for many common wait operations, for example:

- `Thread.sleep()`.
- `LockSupport.park()` and park-based synchronization mechanisms.
- Many I/O operations in Java networking APIs.
- Waiting on synchronization/queue structures implemented by the JDK to support virtual threads.

Unmounting capability depends on the API and JDK version. A native library or external API may block the carrier rather than unmounting the virtual thread. Do not infer that every call labeled "blocking" automatically frees the carrier.

### 6.2. CPU-bound tasks do not yield the carrier automatically

If a virtual thread runs a long computation loop without waiting or parking, it continues occupying the carrier while executing. The virtual-thread scheduler does not turn a CPU-bound computation into a non-occupying task.

For CPU-bound tasks, total useful parallelism remains bounded by CPU core count and processing capacity. If too many CPU-bound tasks are created, they still contend for carriers and CPUs. Consider an executor bounded appropriately to CPU count for heavy computation parts.

## 7. Pinning: when a virtual thread holds its carrier while waiting

**Pinning** occurs when a virtual thread cannot unmount from its carrier in a wait situation. If that operation blocks, the carrier is held as well, reducing the number of carriers available to run other virtual threads.

Pinning does not violate Java program semantics, but if it occurs frequently or for long durations, it can starve the scheduler of carriers and degrade scalability.

### 7.1. Synchronization via `synchronized` in JDK 21–23

In JDK 21 through JDK 23, a virtual thread can be pinned when it blocks while holding an intrinsic monitor, such as inside a `synchronized` block or synchronized method. If the code performs blocking I/O while holding the monitor, the carrier can be held for the entire wait duration.

Example to avoid on these JDKs if `writeToRemote()` can block for a long time:

```java
class Session {
    synchronized void sendReport() throws IOException {
        // May block on I/O while holding the monitor.
        writeToRemote();
    }

    private void writeToRemote() throws IOException {
        // Send data over socket.
    }
}
```

For JDK 21–23, you can redesign the critical section so the monitor is not held while waiting on I/O, or consider `ReentrantLock` where appropriate. `ReentrantLock` uses a park/unpark mechanism that can allow virtual threads to unmount while waiting for the lock.

Do not remove synchronization arbitrarily. Correctness when accessing shared state must be preserved.

### 7.2. Changes starting in JDK 24

JEP 491, introduced in JDK 24, changes how virtual threads interact with intrinsic monitors. Virtual threads can unmount when blocking inside `synchronized` without being pinned solely because they hold a monitor as in earlier versions.

Therefore, for JDK 24 and later, there is no need to replace `synchronized` with `ReentrantLock` just to avoid monitor-induced pinning. Still, keep critical sections short and avoid holding locks during long I/O waits because doing so can make other threads wait for the lock, even if the carrier is not pinned under the old mechanism.

### 7.3. Native and foreign functions

A virtual thread can be pinned when executing a native method or foreign function where the runtime cannot detach the continuation from the carrier. If a native call blocks, the carrier may be held until the call returns.

When using JNI or the Foreign Function & Memory API, inspect the blocking characteristics of the native library and measure held carriers. If a native call may wait for a long time, consider offloading it to a separate, bounded platform-thread executor.

### 7.4. How to handle pinning

- Avoid performing long blocking I/O inside `synchronized` regions on JDK 21–23.
- Do not hold monitors or locks longer than necessary.
- Check whether native/foreign calls block the carrier.
- Offload blocking native operations to a bounded platform-thread executor if needed.
- Use JFR to identify actual pinning rather than changing code across the board based on guesswork.

## 8. Resource limits: many virtual threads do not mean infinite resources

Virtual threads reduce thread overhead, but they do not increase database connections, file descriptors, HTTP connections, or the processing capacity of dependent services.

For instance, an application might spawn tens of thousands of virtual threads, while the database allows a much smaller number of concurrent connections. If all virtual threads hold or wait for connections simultaneously, the system can still exhaust connection pools or overload the database.

Limit real resources explicitly:

```java
import java.util.concurrent.Semaphore;

class DatabaseGateway {
    private final Semaphore permits = new Semaphore(40);

    String query(String sql) throws InterruptedException {
        permits.acquire();
        try {
            return executeQuery(sql);
        } finally {
            permits.release();
        }
    }

    private String executeQuery(String sql) {
        // Execute query using database client.
        return "result";
    }
}
```

A virtual thread waiting on `Semaphore.acquire()` can park and yield its carrier if the wait path is supported by the JDK. The semaphore limits the number of concurrent tasks entering the resource; it does not limit the number of virtual threads created.

In real applications, connection pools often already enforce connection limits. Avoid stacking multiple layers of limits without understanding wait behavior and timeouts.

## 9. Do not pool virtual threads like platform threads

With platform threads, thread pools usually reduce OS thread creation/destruction overhead and cap concurrency. Virtual threads are designed to be lightweight and created per task. Therefore, the recommended pattern is typically:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    // Each task gets its own virtual thread.
}
```

Do not create a small pool of virtual threads just to keep them alive and feed them tasks sequentially. Doing so can negate the benefits of thread-per-task and complicate lifecycle management.

However, pools or semaphores are still needed for finite resources, such as:

- Database connection pools.
- Request limits to external services.
- Platform thread executors for potentially blocking native calls.
- Bounded executors for CPU-bound tasks.

Distinguishing "thread pooling" from "resource pooling" is a key principle when adopting virtual threads.

## 10. ThreadLocal and data bound to virtual threads

Virtual threads support `ThreadLocal` and `InheritableThreadLocal` like platform threads. But because very many virtual threads can be created, each `ThreadLocal` value can significantly increase object count and memory if used broadly.

For example, storing a large object in a `ThreadLocal` per request can create a large footprint as virtual thread count rises. Keep only truly necessary data and avoid heavy per-thread caches.

Considerations:

- `ThreadLocal` can still be useful for short-lived state bound to a task.
- Clean up data or call `remove()` when the value's lifecycle does not automatically end with the task.
- Check `InheritableThreadLocal` inheritance, since values may be copied or referenced when creating virtual threads.
- For context data that only needs to be propagated within a call scope, consider Scoped Values on supported JDKs; this API was standardized in Java 25.
- Do not use `ThreadLocal` as a global caching mechanism across millions of virtual threads.

## 11. Cancellation and interrupting virtual threads

Virtual threads support `interrupt()` following the Java model. An interrupt is a signal requesting that a task stop or cancel a wait operation; it does not forcibly halt CPU-bound code.

Example:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } catch (InterruptedException e) {
        // Record stop request and terminate task.
        Thread.currentThread().interrupt();
    } finally {
        releaseTaskResources();
    }
});

// In another coordinating thread:
worker.interrupt();
```

In this example, `doOneUnitOfWork()` must have interrupt checks or a wait operation capable of throwing `InterruptedException`. When catching `InterruptedException`, the interrupt status is normally cleared; restore the flag if you need to propagate the stop signal upward.

Do not swallow interrupts and continue running indefinitely. For tasks in `ExecutorService`, design timeouts, cancellation, and cleanup so virtual threads can terminate properly.

## 12. Measuring and diagnosing virtual threads

### 12.1. Java Flight Recorder

JFR provides events related to virtual thread lifecycles and states. Depending on the JDK version and recording configuration, you can observe:

- Virtual thread starts and ends.
- Virtual thread mounts/unmounts.
- Virtual thread pinning while waiting.
- Park durations or scheduler-related events.

On JDK 21, the `jdk.VirtualThreadPinned` event can help detect virtual threads pinned longer than the configured threshold. You can record a session:

```bash
jcmd 24680 JFR.start name=virtual-threads settings=profile duration=120s filename=virtual-threads.jfr
```

Open the file in Java Mission Control, filter for `jdk.VirtualThreadPinned` events, and inspect stack traces to locate code holding carriers. Specific events and detail levels depend on the JDK, recording template, and event thresholds.

### 12.2. Tracing pinning on JDK 21–23

On certain HotSpot JDK 21–23 builds, you can use:

```bash
java -Djdk.tracePinnedThreads=full -jar app.jar
```

This option helps print stack traces when a virtual thread is pinned in runtime-recognized cases. It is a version-dependent diagnostic tool; JFR is generally more suitable for analysis over time. Flag behavior and availability may change in newer JDKs.

### 12.3. Thread dumps with virtual threads

Traditional thread dumps such as `jstack` or `jcmd Thread.print` were primarily designed around platform threads and may not fully display millions of virtual threads.

JDK 21 introduces a new dump command to record virtual thread information:

```bash
jcmd 24680 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

You can use `-format=text` if you prefer plain text. The exact command name, options, and support level should be verified with:

```bash
jcmd 24680 help Thread.dump_to_file
```

Thread dumps help identify where virtual threads are waiting, along with stack traces, carriers, and related states depending on format. With a huge number of threads, dump files can be large and take time to generate; collect them purposefully.

### 12.4. Inspecting application metrics

When evaluating virtual threads, monitor concurrently:

- Active virtual thread count and completed task count.
- Carrier count and CPU utilization.
- Wait times on I/O, semaphores, monitors, and connection pools.
- Number of pinning events and pin durations.
- Latency p50/p95/p99, throughput, and timeout rates.
- Heap usage, allocation rate, and `ThreadLocal` value count if memory growth appears.

A high virtual thread count by itself is not an issue. What matters is understanding where they are waiting, how many tasks are actually running on CPUs, and which resource is becoming the bottleneck.

## 13. When should virtual threads be used?

| Workload type | Are virtual threads suitable? | Reason |
|---|---|---|
| Many requests waiting on database or HTTP | Usually suitable | Preserves sequential code model while freeing carriers during supported waits |
| Many socket connections with blocking operations | Usually suitable | JDK networking APIs support virtual threads across many I/O paths |
| Primarily CPU-bound computation tasks | Does not yield automatic parallel speedup | CPU remains the limiting resource; parallelism must be controlled |
| Tasks calling long-blocking native libraries | Needs evaluation | Native calls can pin carriers |
| Tasks holding monitors during blocking on JDK 21–23 | Needs design review | Can pin carriers while holding the monitor |
| Tasks needing connection or rate limits | Suitable if backed by separate resource limits | Virtual threads do not replace connection pools or semaphores |

Virtual threads are a concurrency model choice. Deciding to use them should be based on workload, I/O libraries, resource limits, and application observability.

## 14. Process for migrating an application to virtual threads

1. **Identify the workload:** find I/O-heavy requests/tasks that can adopt the thread-per-task model.
2. **Check the JDK version:** virtual threads were standardized in Java 21; note pinning differences between JDK 21–23 and JDK 24 and later.
3. **Audit libraries:** determine whether I/O uses JDK APIs, native calls, or libraries that might block carriers.
4. **Switch the executor:** try `newVirtualThreadPerTaskExecutor()` for suitable tasks.
5. **Bound external resources:** keep connection pools, semaphores, rate limits, and timeouts aligned with dependent system capacity.
6. **Review ThreadLocal:** evaluate footprint, inherited data, and cleanup.
7. **Check pinning:** use JFR and tools suited to your JDK version.
8. **Measure performance:** compare latency, throughput, CPU, memory, carrier counts, and timeouts under representative load.
9. **Verify shutdown/cancellation:** ensure tasks are interrupted or finish cleanly, resources are closed, and the executor shuts down.
10. **Roll out incrementally:** monitor production metrics and roll back if a confirmed regression occurs.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Each virtual thread has its own OS thread | Many virtual threads share a group of carrier platform threads |
| A carrier thread is a completely different thread type from a platform thread | A carrier is simply a platform thread currently running a virtual thread |
| A virtual thread stays bound to one carrier | It can mount and unmount, then resume on a different carrier |
| Blocking I/O always holds the carrier | Many JDK APIs can unmount virtual threads; native/foreign calls and certain pinning scenarios can still hold carriers |
| `synchronized` always pins virtual threads on all JDKs | Monitor pinning is an issue on JDK 21–23; JDK 24 improves this via JEP 491 |
| Virtual threads make CPU-bound code faster | CPU remains the bottleneck; virtual threads primarily help wait-heavy workloads |
| Virtual threads should be pooled like platform threads | The standard pattern is one virtual thread per task; limit resources separately |
| Infinite virtual threads can be created with zero memory cost | Stack chunks, `ThreadLocal`, objects, and task state still consume heap |
| Increasing virtual threads increases database connections | Connection pools and semaphores control concurrent connections |
| Traditional thread dumps always show all virtual threads | Use `Thread.dump_to_file` on supported JDKs to capture appropriate virtual thread dumps |

## 16. Self-check questions

1. How do virtual threads differ from platform threads in management and mapping to OS threads?
2. What is a carrier thread and why is it essentially a platform thread?
3. What does the M:N model mean for the scheduler?
4. Under what situations do mounting and unmounting occur?
5. Why shouldn't a virtual thread's TLAB or stack chunk be confused with a dedicated OS stack per virtual thread?
6. Why are virtual threads suited for I/O-bound workloads yet do not automatically speed up CPU-bound workloads?
7. What is pinning and how does it affect carrier availability?
8. How does JDK 24 change monitor pinning compared to JDK 21–23?
9. Why can native/foreign calls still pin a carrier?
10. How should database connections be bounded when there are very many virtual threads?
11. What risks does `ThreadLocal` carry when each request gets its own virtual thread?
12. How do JFR and `Thread.dump_to_file` help investigate virtual threads?

## 17. Takeaways

Virtual threads are lightweight Java threads scheduled by the JVM onto carrier platform threads in an M:N model. Carriers are scheduled by the OS; virtual threads mount when running and unmount when waiting on supported operations, allowing carriers to be used for other tasks. The scheduler is an underlying runtime component, distinct from the `ExecutorService` used by applications to create tasks. Virtual threads are particularly helpful for I/O-bound workloads, but they do not make CPU or external resources infinite. Check pinning behavior for your JDK version, bound connections/rates with dedicated mechanisms, and use JFR/thread dumps to pinpoint where virtual threads are waiting.
