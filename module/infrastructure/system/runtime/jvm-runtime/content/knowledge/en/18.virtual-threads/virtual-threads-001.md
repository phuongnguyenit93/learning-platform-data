# What Are Virtual Threads and the Challenge of Scaling I/O-Bound Tasks

A server application typically handles many concurrent requests. Each request may need to wait on a database, call another HTTP service, read a file, or wait on a queue. In the traditional model, applications usually bind each concurrent task to a platform thread. A platform thread is a Java thread mapped nearly one-to-one with an operating system thread. This approach is straightforward, but a large number of threads can consume significant native stack memory, scheduling overhead, and OS resources, even when most threads are merely waiting on I/O.

A **virtual thread** is a lightweight thread managed by the JVM and scheduled onto a set of platform threads called carrier threads. When a virtual thread executes a runtime-supported blocking operation, the JVM can temporarily unmount the virtual thread from its carrier so the carrier can run another virtual thread. When the wait operation completes, the virtual thread can be rescheduled and mounted onto a carrier to continue.

As a result, an application can use the thread-per-task or thread-per-request programming model with a very large number of I/O-waiting tasks without creating one platform thread per task. Virtual threads do not make the CPU run faster and do not add processing capacity to databases, sockets, or external services. They help use platform threads more efficiently when many tasks spend most of their time waiting.

This lesson belongs to the Virtual Threads section of the RUNTIME_JVM_RUNTIME module. It focuses on the challenge of scaling I/O-bound tasks, how virtual threads work, resource limits, and observability on JDKs that support virtual threads.

## Objectives

After this lesson, you will be able to:

- Explain the scaling problem of the one-platform-thread-per-I/O-task model.
- Distinguish between platform threads, virtual threads, and carrier threads.
- Describe the mounting, unmounting, and scheduling of virtual threads.
- Create and manage virtual threads using standard APIs starting in Java 21.
- Choose virtual threads for suitable workloads and recognize cases where CPU-bound tasks are not accelerated.
- Limit external resources with backpressure and semaphores instead of pooling virtual threads.
- Explain pinning and the differences across JDK versions.
- Diagnose virtual threads using thread dumps, JFR, and JDK tools.

## 1. The thread-per-request problem when tasks primarily wait on I/O

Imagine a service that receives a request, queries a database, calls a payment service, and returns a result. The CPU processing might take only a few milliseconds, while total I/O wait time can reach tens or hundreds of milliseconds.

With the traditional thread-per-request model:

1. The server receives a request and assigns it to a platform thread.
2. The thread executes application logic.
3. When making synchronous database or HTTP service calls, the thread may block while waiting.
4. During the wait, that thread cannot handle another request.
5. When I/O completes, the thread resumes execution and returns the response.

This model is easy to write because processing code can follow a sequential control flow. However, if there are tens of thousands of concurrent requests and each holds a platform thread while waiting, the application requires a huge number of OS threads.

### 1.1. The cost of a large number of platform threads

Platform threads require operating system resources. Common costs include:

- Each thread has a native stack with a size configured or allocated according to the runtime and OS mechanisms.
- The OS must manage and schedule a large number of threads.
- Context switching among many threads can increase CPU overhead.
- Thread pools are bounded; when all workers are waiting on I/O, new requests may have to queue.
- Increasing the number of threads does not make databases or external services process faster.

This is especially noticeable in workloads with a high ratio of I/O wait time. If each request uses CPU briefly but holds a thread for a long wait, thread resources become a bottleneck before the CPU is truly busy.

### 1.2. Why not just increase the thread pool size?

Increasing the pool can raise concurrency up to a point. But if it grows too large:

- Stacks and metadata for many platform threads increase memory consumption.
- The OS has to schedule more threads.
- Context switching increases.
- Downstream resources such as connection pools or request limits can become bottlenecks.

Reducing the pool, on the other hand, can force many requests to wait inside the application even though the system still has capacity to handle other tasks. Thread management must be separated from actual resource limits.

## 2. Platform threads and virtual threads

Starting with Java 21, virtual threads are a standard Java feature. Both types of threads use the `java.lang.Thread` API and can run `Runnable` or `Callable` via executors, but how the JVM schedules and maps them to the operating system differs.

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Relationship to OS thread | Usually mapped one-to-one with an OS thread | Scheduled by the JVM onto carrier platform threads |
| Management | Primarily relies on OS threads and the JVM | JVM manages lifecycle and scheduler |
| Creation cost | Relatively higher; limited by OS resources | Significantly lighter; can be created in large numbers |
| Supported blocking I/O | OS thread is blocked while waiting | Many blocking operations can unmount the virtual thread, yielding the carrier |
| Best suited for | CPU-bound work, native-bound threads, or OS thread requirements | Many concurrent tasks primarily waiting on I/O |
| CPU speedup | Not applicable | Does not make a single CPU-bound task run faster |

A virtual thread is still a `Thread` object. You can call `Thread.currentThread()`, get its name, inspect its state, and use interruption. The difference lies in how the runtime executes and schedules the thread.

### 2.1. What is a carrier thread?

A carrier thread is a platform thread that the JVM uses to run a virtual thread at a given moment. One carrier can sequentially run many virtual threads over the lifetime of an application.

A virtual thread is not permanently bound to a carrier. When a virtual thread performs a blocking operation where the JVM can detach it from its carrier, the carrier is freed to run another virtual thread. When the virtual thread is ready to continue, the scheduler can mount it onto another carrier.

This means:

- Do not assume a virtual thread always runs on the same OS thread.
- A virtual thread's thread-local variables belong to the virtual thread, not the carrier.
- Native code that requires thread affinity must be examined carefully.
- The number of virtual threads can be much larger than the number of carrier threads.

## 3. Mount, unmount, and scheduler

Virtual threads are created and managed by the JVM. When the scheduler selects one for execution, the JVM mounts the virtual thread onto a carrier platform thread. When the virtual thread finishes or enters a blocking operation that supports unmounting, the JVM can return the carrier to the scheduler.

Conceptual diagram:

~~~text
Request / Task
     |
     v
Virtual thread created
     |
     v
Scheduler selects virtual thread
     |
     v
Mount onto carrier platform thread
     |
     v
Run Java code
     |
     +---- unmountable blocking operation ----+
     |                                        |
     v                                        v
I/O waiting                              Carrier released
     |                                        |
     v                                        v
I/O completes                       Scheduler runs another virtual thread
     | 
     v
Virtual thread ready
     |
     v
Mount onto an available carrier
     |
     v
Resume execution
     |
     v
Task completes -> TERMINATED
~~~

This is a conceptual model. Actual mechanics depend on the scheduler and the specific blocking API.

### 3.1. The virtual thread scheduler

HotSpot uses an internal scheduler to schedule virtual threads onto carrier platform threads. The default scheduler is built on a work-stealing mechanism. The number of carriers used in parallel is typically adjusted based on available processors and JVM options.

Normal applications do not need to manage carrier threads themselves. You should not build a separate platform thread pool just to act as a virtual thread scheduler unless there is a special requirement that has been measured and well understood.

The scheduler can run many more virtual threads than the number of carriers. When a virtual thread blocks in an unmountable way, the carrier is used for another virtual thread. This is what enables scalability for I/O-waiting workloads.

### 3.2. Virtual thread stacks

Virtual threads do not require a large, fixed native stack like the traditional platform thread model. A virtual thread's stack frames are managed in a JVM-friendly way and can be stored as stack chunks on the heap when the virtual thread is not mounted.

Because stack chunks reside on the heap, a large number of virtual threads still consumes memory. Virtual threads are lighter than platform threads, but they are not free. Creating millions of tasks that hold many objects or large data in local variables can still grow the heap significantly.

## 4. Creating virtual threads with standard APIs

Java 21 provides direct APIs for creating virtual threads.

### 4.1. Thread.startVirtualThread

~~~java
public class VirtualThreadHello {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.startVirtualThread(() -> {
            System.out.println("Hello from " +
                    Thread.currentThread());
        });

        thread.join();
    }
}
~~~

`startVirtualThread` creates a virtual thread, starts executing the task, and returns the `Thread` object.

### 4.2. Thread.ofVirtual

`Thread.Builder` allows configuring a name or properties before starting:

~~~java
public class NamedVirtualThreads {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.ofVirtual()
                .name("request-handler")
                .start(() -> handleRequest());

        thread.join();
    }

    static void handleRequest() {
        System.out.println(
                Thread.currentThread().getName() +
                " virtual=" +
                Thread.currentThread().isVirtual()
        );
    }
}
~~~

`isVirtual()` returns `true` for virtual threads and `false` for platform threads. Thread names are useful for logging and diagnostics.

### 4.3. Creating many virtual threads

~~~java
for (int i = 0; i < 10_000; i++) {
    int taskId = i;
    Thread.startVirtualThread(() -> process(taskId));
}
~~~

This example shows that you can create many virtual threads without creating 10,000 corresponding platform threads. However, creating many tasks at once does not mean external resources can handle all of them simultaneously. Applications still need to limit concurrency when downstream systems have limits.

## 5. Thread-per-task with ExecutorService

In real applications, it is usually best to use `ExecutorService` to manage tasks and work lifecycles. Java 21 provides:

~~~java
Executors.newVirtualThreadPerTaskExecutor()
~~~

This executor creates a virtual thread for each submitted task. It is not a pool that reuses a fixed number of virtual threads.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.List;

public class RequestFanOut {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<String>> results = List.of(
                    executor.submit(() -> callService("profile")),
                    executor.submit(() -> callService("inventory")),
                    executor.submit(() -> callService("pricing"))
            );

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        }
    }

    static String callService(String name) throws InterruptedException {
        Thread.sleep(100);
        return "response from " + name;
    }
}
~~~

`try-with-resources` closes the `ExecutorService` upon leaving scope. For this executor, closing waits for submitted tasks to finish according to `ExecutorService` rules; tasks can be interrupted if `shutdownNow` or an appropriate cancellation mechanism is used.

### 5.1. Why shouldn't you pool virtual threads?

Virtual threads are designed around a one-thread-per-task model. The cost of creating a virtual thread is significantly lower than that of a platform thread, so pooling them for reuse is usually unnecessary.

If you pool a small number of virtual threads like a traditional platform thread pool:

- Tasks may have to wait for an idle virtual thread even though creating a new one is very cheap.
- Pooling obscures the thread-per-task model.
- Thread reuse can cause `ThreadLocal` state to persist longer than expected.

Create a virtual thread per task and use semaphores, rate limiters, or connection pools to limit the resources that actually need limiting.

## 6. I/O-waiting tasks are the primary use case

Virtual threads are especially useful when tasks spend significant time waiting:

- Making synchronous HTTP service calls.
- Querying databases via drivers that perform blocking I/O.
- Reading/writing sockets.
- Waiting on a `BlockingQueue` or synchronization primitives.
- Waiting for another task to complete.

When a blocking operation supports JVM unmounting, the virtual thread can yield its carrier. Thus, a small number of carriers can serve a large number of waiting tasks.

### 6.1. Request processing model example

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public class RequestServerModel {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    public void onRequest(Request request) {
        executor.submit(() -> {
            User user = loadUser(request.userId());
            Payment payment = callPaymentService(user);
            saveResult(payment);
        });
    }

    public void close() {
        executor.close();
    }
}
~~~

Processing code remains sequential and easy to read. When `loadUser` or `callPaymentService` performs supported blocking I/O, the virtual thread can unmount during the wait, letting the carrier run other tasks.

This example only illustrates the pattern. A production server needs executor lifecycle management, exception handling, timeouts, task cancellation, backpressure, and resource limits.

### 6.2. Why can a synchronous model still scale?

With asynchronous callbacks, an application can free threads while waiting on I/O, but control flow can get split across many callbacks or stages. Virtual threads allow writing sequential synchronous logic while the JVM handles yielding carriers across many waiting tasks.

This does not turn I/O into non-blocking at every layer. Some APIs still have blocking semantics; the difference is that the JVM can manage the wait without holding a carrier in many cases.

## 7. Virtual threads do not make CPU-bound tasks faster

Virtual threads primarily improve scalability when many tasks wait. If a task computes continuously without blocking, the virtual thread still needs CPU time on a carrier.

Example:

~~~java
long checksum = 0;
for (long i = 0; i < 10_000_000_000L; i++) {
    checksum += i;
}
~~~

A large number of virtual threads running CPU-bound loops will contend for the same finite number of carriers. They do not create additional CPU cores and can complicate scheduling.

For CPU-bound work:

- Use a worker count appropriate for available CPUs.
- Consider `ForkJoinPool` or a fixed thread pool depending on workload characteristics.
- Measure throughput and CPU saturation before increasing concurrency.
- Separate CPU-bound tasks from I/O-bound tasks if they have different resource policies.

Virtual threads and platform threads can coexist in the same application. Choose the thread type based on the nature of the work rather than blindly converting all threads to virtual threads.

## 8. Limiting resources with backpressure

Virtual threads make it easy to create many concurrent tasks, but they do not increase limits on databases, external APIs, or file descriptors. If 50,000 virtual threads simultaneously query a database that allows only 100 connections, the application still needs to limit concurrent queries.

### 8.1. Using a Semaphore to limit concurrency

~~~java
import java.util.concurrent.Semaphore;

public class DatabaseGate {
    private final Semaphore permits = new Semaphore(100);

    public Result query(Query query) throws InterruptedException {
        permits.acquire();
        try {
            return executeDatabaseQuery(query);
        } finally {
            permits.release();
        }
    }
}
~~~

A virtual thread waiting for a permit can park without holding a carrier in most cases. The `Semaphore` limits the number of concurrently running queries, while virtual threads handle managing the large number of waiting tasks.

In real applications, ensure permits are always released in `finally`. Choose timeouts or cancellation policies if waiting for a permit takes too long.

### 8.2. Distinguishing concurrency from throughput

- **Concurrency** is the number of tasks active or waiting at the same time.
- **Throughput** is the number of tasks completed per unit of time.
- **Latency** is the time a single task takes to complete.

Increasing concurrency can boost throughput when resources have spare capacity, but beyond a point it only lengthens queues and increases latency. Virtual threads lower the cost of managing waiting tasks; they do not remove system throughput limits.

### 8.3. Resources that should be limited individually

Apply backpressure according to actual resources:

- Connection pools for databases.
- Semaphores or bulkheads for downstream HTTP calls.
- Rate limits for APIs with quotas.
- Bounded queues or admission control when the system is overloaded.
- Limits on tasks holding file descriptors or native resources.

Do not use platform thread counts as an indirect limit for every resource. When migrating to virtual threads, that implicit limit disappears and can expose downstream bottlenecks.

## 9. Pinning: when a virtual thread cannot yield its carrier

In many blocking operations, a virtual thread can unmount from its carrier. However, there are situations where it becomes **pinned**: the virtual thread continues occupying its carrier while waiting, preventing the carrier from running other virtual threads.

Pinning can reduce scaling benefits if it occurs frequently or lasts a long time.

### 9.1. synchronized on JDK 21 to JDK 23

In JDK 21–23, a virtual thread can be pinned if it performs a blocking operation while holding an intrinsic monitor, such as inside a `synchronized` block or `synchronized` method. In this case, the JVM cannot unmount the virtual thread from the carrier via the normal mechanism.

Example:

~~~java
class LegacyClient {
    synchronized Response callRemote() throws IOException {
        return blockingHttpCall();
    }
}
~~~

If `blockingHttpCall` waits on the network while the monitor is held, the virtual thread can pin the carrier on these JDK versions.

In code targeting JDK 21–23, avoid holding a monitor across long I/O calls. You can narrow the `synchronized` region to protect only short state updates, then perform I/O outside the monitor if semantics permit.

### 9.2. JDK 24 and later and JEP 491

JDK 24 implements JEP 491, improving synchronization so that virtual threads can unmount even while holding a monitor inside a `synchronized` block or method. This eliminates most pinning scenarios previously tied to intrinsic monitors on earlier JDKs.

However, you still need to watch out for native method execution or foreign function calls where a virtual thread cannot unmount while blocked. Certain native operations or platform-dependent system activities can also hold a carrier.

Therefore, when diagnosing pinning, always specify the JDK version. Recommendations for JDK 21–23 should not be applied verbatim to JDK 24 and later.

### 9.3. How does pinning affect performance?

If many virtual threads are pinned simultaneously during long wait operations:

- Carrier threads become occupied.
- Other virtual threads have a harder time getting scheduled to run.
- Throughput can drop despite a high virtual thread count.
- Latency increases because the scheduler lacks available carriers.

A brief pin is not necessarily a problem. Look at duration, frequency, and correlation with load before changing designs.

## 10. ThreadLocal and context in virtual threads

Virtual threads support `ThreadLocal` and `InheritableThreadLocal` just like platform threads. Because each virtual thread usually corresponds to one task, using `ThreadLocal` to store request context or transaction info can be easier to reason about than a platform thread pool that reuses workers.

However, the number of virtual threads can be very large. If each virtual thread retains many objects in `ThreadLocal`, total memory usage can increase significantly.

Key considerations:

- Do not use `ThreadLocal` to store large caches across millions of virtual threads.
- Clean up `ThreadLocal` data when the task lifecycle ends if references might be retained for a long time.
- Check `InheritableThreadLocal` inheritance when spawning child virtual threads.
- Consider Scoped Values on supported JDKs, according to the standardization status of your JDK version, when passing context down a call structure.

Do not use `ThreadLocal` to identify a carrier thread. A virtual thread can move to a different carrier after unmounting and remounting.

## 11. Interruption, timeouts, and cancellation of virtual threads

Virtual threads still support interruption. When a task is waiting in an interruptible operation, an interrupt can wake it up and cause the API to throw `InterruptedException` or terminate the operation per the API contract.

Example:

~~~java
Thread task = Thread.startVirtualThread(() -> {
    try {
        performBlockingWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cleanup();
    }
});

// When needing to request the task to stop:
task.interrupt();
~~~

Interruption is a cooperative cancellation signal, not a forced termination command. Application code must handle `InterruptedException` properly, restore the interrupt status if not propagating the exception to the caller, and release resources in `finally` or `try-with-resources`.

For server requests, set timeouts on downstream operations and define clear cancellation policies. Virtual threads lower waiting costs, but tasks must not wait indefinitely and hold request references or resources forever.

## 12. Virtual threads are daemon threads

Virtual threads are always daemon threads. The JVM can exit when no non-daemon platform threads are running, even if virtual threads have not finished.

Therefore, do not launch a background virtual thread and assume it will keep the JVM alive. If work must finish before the program exits, hold the `Future`, join the thread, or manage tasks through an `ExecutorService` and close the executor properly.

## 13. Observing and diagnosing virtual threads

Traditional thread tools were designed when platform thread counts were relatively small. With tens of thousands or millions of virtual threads, you need tools capable of observing virtual threads and distinguishing them from carriers.

### 13.1. Checking in Java code

~~~java
Thread current = Thread.currentThread();

System.out.println("name = " + current.getName());
System.out.println("virtual = " + current.isVirtual());
System.out.println("state = " + current.getState());
~~~

`isVirtual()` is available starting in Java 21. `Thread.State` still uses standard Java thread states, but that state does not fully describe whether a virtual thread is mounted or unmounted.

### 13.2. Thread dumps on JDK 21+

HotSpot provides a dump command that can record virtual threads as well:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Replace PID with the target process ID. Text format can also be used if supported by the version:

~~~bash
jcmd <pid> Thread.dump_to_file threads.txt
~~~

Check the command and options with:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

Traditional thread dumps may not adequately represent a large number of virtual threads. Use the virtual-thread-aware dump mechanism of your running JDK and note format differences between versions.

### 13.3. Java Flight Recorder

JFR can record virtual-thread-related events, depending on the JDK and recording configuration:

- `jdk.VirtualThreadStart`: a virtual thread starts.
- `jdk.VirtualThreadEnd`: a virtual thread ends.
- `jdk.VirtualThreadPinned`: a virtual thread was pinned for a duration.
- `jdk.VirtualThreadSubmitFailed`: the scheduler failed to submit a virtual thread in certain error scenarios.

Example of starting a recording on HotSpot:

~~~bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=60s filename=virtual-threads.jfr
~~~

Open the recording with JDK Mission Control to inspect virtual thread lifecycles and pinning events if recorded. Event names, thresholds, and data fields depend on the JDK; check recording metadata before concluding no events occurred.

### 13.4. Distinguishing virtual threads from carriers

When reading diagnostic data, ask:

- Which virtual thread is executing the request?
- Which carrier platform thread is running it at the time of the snapshot?
- Is the virtual thread `RUNNABLE`, waiting on I/O, parked, or pinned?
- Are many virtual threads waiting on the same downstream resource?
- Is a carrier held in a native call or an unmountable blocking operation?

If many virtual threads are waiting on the same database or API, the root cause may be downstream overload rather than the virtual thread scheduler.

## 14. When should you use virtual threads?

Virtual threads are well-suited when:

- The application handles many concurrent requests.
- Each request frequently waits on I/O for significant periods.
- Existing code uses blocking APIs and you want to keep a readable sequential structure.
- The cost of creating and managing platform threads is a limitation.
- External resources can be independently bounded via semaphores, pools, or rate limiters.

Virtual threads are not automatically the better choice in every scenario:

- CPU-bound work needs a worker count matched to core count.
- Native libraries or foreign functions hold carriers for long durations.
- The application depends on thread affinity or APIs requiring a specific OS thread.
- Code retains large `ThreadLocal` data across a very large number of tasks.
- The workload is not thread-bound and shows no measurable benefit from migrating.

## 15. Process for migrating an application to virtual threads

When migrating an existing service, proceed step by step:

1. **Identify the workload:** categorize request CPU time, I/O time, lock time, and wait time.
2. **Check the JDK:** use JDK 21 or later for standard virtual threads; note pinning differences between JDK 21–23 and JDK 24+.
3. **Test thread-per-task:** replace the request-handling executor with `newVirtualThreadPerTaskExecutor` in a test environment.
4. **Audit libraries:** identify whether database drivers, HTTP clients, logging, and native libraries have special blocking or pinning behavior.
5. **Bound downstream calls:** apply connection pools, semaphores, rate limiters, and timeouts for actual resources.
6. **Audit ThreadLocal:** evaluate context size, inherited data, and reference retention.
7. **Measure before and after:** compare throughput, p95/p99 latency, CPU, heap, platform thread count, virtual thread count, and downstream utilization.
8. **Observe pinning:** use JFR or suitable JDK tools to check whether carriers are held for long periods.
9. **Test cancellation and shutdown:** verify interruption, timeouts, exceptions, and executor closing work properly.
10. **Roll out in stages:** start with a suitable workload group, monitor, and expand.

Do not just compare thread counts before and after. The goal is to improve concurrency capacity and latency while keeping the system stable.

## 16. Common misconceptions

1. **"A virtual thread is a lighter OS thread."** Incorrect. Virtual threads are scheduled by the JVM onto carrier platform threads; they do not have their own OS thread throughout their lifecycle.
2. **"Virtual threads make CPU-bound code run faster."** Incorrect. They primarily reduce the overhead of managing waiting tasks; CPU remains a finite resource.
3. **"You can create infinite virtual threads with zero memory cost."** Incorrect. Virtual threads, stack chunks, local variables, and objects retained by tasks all consume memory.
4. **"You should pool virtual threads like platform threads."** Usually unnecessary. Create one virtual thread per task; limit resources using semaphores or backpressure mechanisms.
5. **"Virtual threads always unmount when blocking."** Incorrect. Some native operations, foreign functions, or runtime-dependent activities can pin the carrier.
6. **"`synchronized` always pins virtual threads on every JDK."** Incorrect. JDK 21–23 have pinning cases when blocking inside a monitor; JDK 24 with JEP 491 eliminates most `synchronized`-related pinning.
7. **"A carrier thread and a virtual thread share the same `ThreadLocal`."** Incorrect. `ThreadLocal` is bound to the `Thread` object; do not use it to store carrier state.
8. **"`Thread.State` indicates whether a virtual thread is mounted or unmounted."** Incorrect. `Thread.State` does not fully represent mount status.
9. **"Virtual threads don't need timeouts because waiting is cheap."** Incorrect. Tasks waiting indefinitely still hold objects, context, and potentially application resources.
10. **"Virtual threads automatically limit database queries."** Incorrect. Applications must still limit downstream connections and concurrency.
11. **"Background virtual threads will keep the JVM alive."** Incorrect. Virtual threads are daemon threads; task lifecycles must be managed explicitly.

## Conclusion

Virtual threads are lightweight threads managed by the JVM and scheduled onto carrier platform threads. When executing a blocking operation that supports unmounting, a virtual thread can yield its carrier so the JVM can run another task. This enables the thread-per-task model to scale much better for applications with many I/O-waiting requests while keeping synchronous code readable.

Virtual threads do not increase CPU capacity and do not remove limits on databases, HTTP services, or OS resources. Create virtual threads per task, bound downstream resources with backpressure, handle timeouts and interruption, and check pinning behavior for your JDK version. Thread dumps and JFR help inspect virtual threads, carriers, and wait points. Evaluating throughput, latency, CPU, heap, and downstream load will show whether migration actually improves scalability.
