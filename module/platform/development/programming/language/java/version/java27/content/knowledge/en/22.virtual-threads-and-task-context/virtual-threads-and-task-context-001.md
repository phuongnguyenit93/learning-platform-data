# Virtual Threads, Platform Threads, and the Thread-per-Task Model

Java allows multiple tasks to run concurrently through `Thread` and the APIs in `java.util.concurrent`. When building a service with thousands of requests waiting on data from a database, HTTP, or other systems, choosing **one thread per task** can keep code simple, but it consumes significant resources if every thread is bound to an operating system thread.

**Virtual threads** solve this scalability problem. The feature was finalized in **Java 21 (JEP 444)** and continues to be supported in Java 27. It allows you to keep a blocking, sequential, easy-to-follow programming model per request, while the JVM manages multiplexing many virtual threads onto a smaller number of **platform threads** responsible for executing them.

This lesson clarifies four ideas:

1. Platform threads and virtual threads differ in how they are scheduled and how they use resources.
2. **Thread-per-task** means each task has its own lifecycle bound to a thread, rather than borrowing a thread from a pool and returning it.
3. Virtual threads improve **capacity to serve many concurrent tasks** (*throughput*) when there is substantial waiting time, rather than making CPU computations themselves faster.
4. The number of virtual threads can be very large, but **databases, HTTP services, memory, and external resources still have limits**. Therefore, concurrency must be controlled at the right resource.

The examples use standard, stable APIs without needing to enable preview features in Java 27.

## 1. The problem with using platform thread-per-task

Suppose a service receives requests to look up customer profiles. Each request performs:

```text
Receive request -> call database -> wait for I/O -> process result -> return response
```

The actual CPU processing may be short, but the time spent waiting for the database or HTTP is much longer. One traditional implementation approach uses **one platform thread** per request:

```java
Thread requestThread = Thread.ofPlatform().start(() -> {
    // One task serving one request.
    handleRequest();
});
```

`handleRequest()` is a hypothetical application method, not a Java API. If thousands of concurrent requests all create platform threads, each thread is bound to an OS thread and consumes operating system resources, stack memory, and scheduling overhead. Beyond a certain load threshold, this model becomes difficult to scale.

Traditional solutions commonly use a **thread pool**:

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newFixedThreadPool(32)) {
    executor.submit(() -> handleRequest());
    // Additional tasks are queued if all threads are busy.
}
```

A pool maintains only a reusable number of threads, avoiding creating too many OS threads. However, for tasks waiting on I/O, pool threads can remain occupied while waiting. When the number of requests exceeds the number of threads, remaining requests must wait to be scheduled. A pool addresses resource limits by restricting concurrency, at the cost of potentially affecting throughput and queue latency.

Virtual threads make it possible to keep synchronous programming like `handleRequest()` without dedicating an OS thread for the entire lifetime of a request.

## 2. What is a platform thread?

A **platform thread** is a `java.lang.Thread` instance bound to a thread managed by the operating system. The JVM relies on the OS to schedule that thread for execution.

```java
Thread worker = Thread.ofPlatform()
    .name("report-platform")
    .start(() -> {
        System.out.println(Thread.currentThread().isVirtual()); // false
    });

worker.join();
```

Key characteristics:

- Each platform thread is bound to an OS thread for its entire lifetime.
- It has relatively higher overhead for the thread and its stack compared to a virtual thread.
- It can be daemon or non-daemon; threads created by `Thread.ofPlatform()` default to non-daemon unless configured otherwise.
- Suitable for long-lived tasks, bounded counts, specialized tasks, and CPU-bound work when the thread count is controlled.
- Platform thread pools remain very suitable for many problems, especially when you want to bound the amount of concurrent CPU work.

Seeing `Thread` does not automatically mean it is a virtual thread: how it is created determines the thread type. In current Java, traditional `Thread` constructors create **platform threads**; to create virtual threads, use the APIs dedicated to them.

## 3. What is a virtual thread and how does the JVM schedule it?

A virtual thread is also a `java.lang.Thread`, but it is not permanently bound to an OS thread. The JVM can **mount** a virtual thread onto a **carrier thread** (a platform thread), let it run a segment of code, and then **unmount** it when a supported blocking operation can suspend the virtual thread.

```mermaid
flowchart TD
    A["Virtual thread A: handling request"] --> C["Carrier thread 1"]
    B["Virtual thread B: handling request"] --> D["Carrier thread 2"]
    C --> E{"A waiting on unmount-supported I/O?"}
    E -- "Yes" --> F["Suspend A; return carrier to scheduler"]
    F --> G["Carrier can run another virtual thread"]
    G --> H["A's I/O completes"]
    H --> I["Scheduler resumes A on an available carrier"]
```

The diagram only illustrates the principle; it is **not a guarantee** that a virtual thread will stay attached to a specific carrier. A virtual thread may be resumed on a different carrier after unblocking.

Important points:

- A virtual thread **still consumes CPU** when running code; virtual threads do not turn one CPU into many CPUs.
- During supported blocking I/O waits, the JVM can release the carrier to run another virtual thread.
- Not **every** blocking operation or native call can unmount; cases of pinning or blocking OS threads still need to be monitored.
- `Thread.currentThread()` inside a task returns the executing **virtual thread**, not the underlying carrier thread.
- Virtual threads have their own stack and state data; "lightweight" does not mean zero cost.

The goal of virtual threads is to scale the number of tasks that can be **active or waiting** in an application, especially in request/response models that perform heavy blocking I/O.

## 4. Comparing platform threads and virtual threads

| Criterion | Platform thread | Virtual thread |
|---|---|---|
| API type | `Thread` | `Thread` |
| Who schedules directly? | Operating system | JVM scheduler, via platform carrier threads |
| Bound to OS thread | For its entire lifetime | Only while mounted; can unmount when waiting |
| Per-thread cost | Relatively high | Significantly lower across many workloads |
| Reasonable count | Strongly limited by OS and resources | Can be much larger, though still bounded by real resources |
| Suitable task types | Controlled CPU-bound work, long-lived workers, special-purpose threads | Many independent tasks, mostly waiting on I/O |
| Requires new async APIs? | No | No; familiar blocking code can be written |
| Daemon thread? | Configurable | Always daemon |
| Priority | Configurable within JVM/OS limits | Fixed, cannot be customized |
| Pool to reuse threads? | Often useful | **No**; create a new one per task |

Virtual threads are a **complementary** solution, not a replacement for all platform threads. A program can use both for different parts of its workload.

## 5. Creating and inspecting virtual threads with the Thread API

### Creating directly and waiting for completion

```java
public class VirtualThreadBasics {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.ofVirtual()
            .name("customer-lookup")
            .start(() -> {
                System.out.println(
                    "virtual=" + Thread.currentThread().isVirtual()
                );
                System.out.println(
                    "name=" + Thread.currentThread().getName()
                );
            });

        task.join();
        System.out.println("Task completed");
    }
}
```

Example output:

```text
virtual=true
name=customer-lookup
Task completed
```

`Thread.ofVirtual()` provides a `Thread.Builder.OfVirtual`. `start(Runnable)` creates and starts the thread. `join()` causes the calling thread to wait until the virtual thread finishes; the call can throw `InterruptedException`.

Shorthand form:

```java
Thread task = Thread.startVirtualThread(() -> doWork());
task.join();
```

`doWork()` is a hypothetical application method. Another way is to create the thread in an unstarted state:

```java
Thread task = Thread.ofVirtual().unstarted(() -> doWork());
task.start();
task.join();
```

`Thread.ofPlatform().start(...)` has a similar API, making the choice of thread type explicit.

### Naming for easier observability

```java
var factory = Thread.ofVirtual()
    .name("request-", 0)
    .factory();

Thread first = factory.newThread(() -> System.out.println("A"));
Thread second = factory.newThread(() -> System.out.println("B"));

first.start();
second.start();

first.join();
second.join();
```

A factory configured with a prefix and sequence number makes tasks easier to identify when debugging. Unless named, a virtual thread defaults to an empty name; do not treat the default name as a business ID.

### Virtual threads are daemon

```java
Thread thread = Thread.ofVirtual()
    .start(() -> {
        // Work may still be running when main finishes.
        doWork();
    });
```

Virtual threads are always daemon threads and **do not keep the JVM running** if all non-daemon threads have finished. Therefore, do not fire and forget important work without a waiting mechanism, lifecycle management, or shutdown coordination.

`Thread.join()`, `Future.get()`, or `ExecutorService.close()` help the caller wait for tasks, though each has a different contract regarding errors and task cancellation.

## 6. Thread-per-task: each task has an independent lifecycle

**Thread-per-task** is a model for organizing work: for each independent unit of work (such as an HTTP request, a call to an external service, or a concurrent job), create a new thread, let it complete the task, and then terminate.

Comparison:

```text
Platform-thread pool:
  Task 1 -> Worker A ------> Worker A processes Task 4
  Task 2 -> Worker B ------> Worker B processes Task 5
  Task 3 -> Worker C ------> Worker C processes Task 6
  Multiple tasks reuse a finite set of workers.

Virtual thread-per-task:
  Task 1 -> VirtualThread 1 -> finishes
  Task 2 -> VirtualThread 2 -> finishes
  Task 3 -> VirtualThread 3 -> finishes
  Task 4 -> VirtualThread 4 -> finishes
  A new virtual thread is created for each task.
```

In the virtual thread-per-task model, **there is no virtual thread pool** to reuse individual virtual threads after a request. The JVM manages the underlying carriers/scheduler; the application does not need to reuse virtual threads itself.

Java provides a direct API:

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> processOrder("O-101"));
    executor.submit(() -> processOrder("O-102"));
}
```

`processOrder` is an example application method. Each `submit` creates a new virtual thread to execute the corresponding task.

**Note:** `newVirtualThreadPerTaskExecutor()` **does not limit the number of threads created**. If a huge number of tasks are submitted, the system can hold very many virtual threads and associated resources. Incoming traffic and dependent resources must be throttled at the appropriate layers.

## 7. Using ExecutorService and Future properly

`Executors.newVirtualThreadPerTaskExecutor()` returns an `ExecutorService`. In Java 27, `ExecutorService` implements `AutoCloseable`, so it can be used in try-with-resources.

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ExecutionException;

public class TwoLookups {
    static String lookup(String name, long waitMillis)
            throws InterruptedException {
        Thread.sleep(waitMillis); // Simulate I/O wait time.
        return name + ": virtual=" + Thread.currentThread().isVirtual();
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> customer = executor.submit(
                () -> lookup("customer", 150)
            );
            Future<String> inventory = executor.submit(
                () -> lookup("inventory", 100)
            );

            System.out.println(customer.get());
            System.out.println(inventory.get());
        }
    }
}
```

Output according to the order in which the two `Future`s are read:

```text
customer: virtual=true
inventory: virtual=true
```

Both tasks can run concurrently, but the caller chooses the **order of printing results** by calling `customer.get()` first. Do not infer that the customer task always finishes before inventory.

API semantics:

- `submit(Callable<T>)` starts a task and returns a `Future<T>`.
- `Future.get()` waits for the result and can throw `ExecutionException` if the task fails.
- `InterruptedException` indicates the waiting thread was interrupted.
- `ExecutorService.close()` performs an orderly shutdown and **waits for submitted tasks to complete** per the API contract.

`close()` must not be misunderstood as "close immediately and cancel all tasks." It waits, so an infinitely hanging task can prevent the try-with-resources block from exiting in time. Real applications need timeouts on I/O calls and clear cancellation designs.

### How Thread.join and Future.get differ

`Thread.join()` waits for the thread to terminate, but **does not automatically propagate exceptions thrown inside a Runnable to the calling thread**. Conversely, `Future.get()` surfaces errors from a `Callable` via `ExecutionException`.

If you need results or need to handle errors from concurrent tasks in one place, using `Future<T>` is usually clearer than creating `Thread` instances directly and sharing result variables.

## 8. Complete example: multiple I/O-waiting tasks

Place all of the following code in `VirtualThreadTaskDemo.java` and run it with JDK 27. The example makes no real network or database calls; `Thread.sleep` simulates waiting operations so lifecycle and results are easy to inspect.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadTaskDemo {

    record Request(String id, long delayMillis) {}

    record Result(String id, String response, boolean virtualThread) {}

    static Result fetch(Request request) throws InterruptedException {
        Thread.sleep(request.delayMillis());

        return new Result(
            request.id(),
            "OK-" + request.id(),
            Thread.currentThread().isVirtual()
        );
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        List<Request> requests = List.of(
            new Request("A", 140),
            new Request("B", 80),
            new Request("C", 110)
        );

        var results = new ArrayList<Result>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var futures = new ArrayList<Future<Result>>();

            for (var request : requests) {
                futures.add(executor.submit(() -> fetch(request)));
            }

            // Read results in submission order, not completion order.
            for (var future : futures) {
                results.add(future.get());
            }
        }

        for (var result : results) {
            System.out.println(
                result.id() + ": " + result.response()
                    + ", virtual=" + result.virtualThread()
            );
        }
    }
}
```

Commands:

```shell
javac --release 27 VirtualThreadTaskDemo.java
java VirtualThreadTaskDemo
```

Expected output:

```text
A: OK-A, virtual=true
B: OK-B, virtual=true
C: OK-C, virtual=true
```

What can be observed:

1. Each `submit` executes in its own virtual thread.
2. The `fetch` code remains in a **blocking, sequential** style.
3. `Thread.sleep` causes the task to wait; the JVM can use the carrier for other tasks instead of forcing each request to hold its own OS thread.
4. Collecting results in `Future` order does not mean the tasks ran sequentially.
5. All `Future`s are processed and the executor closes before the application exits.

This is a **functional exercise**, not a benchmark. Do not measure virtual thread performance using only a few `sleep` tasks and conclude that virtual threads are always faster than platform threads across all workloads.

## 9. Throughput vs. latency: what do virtual threads solve?

Two metrics are often confused:

- **Latency:** the duration for an individual request to complete.
- **Throughput:** the number of requests completed per unit of time under a given load.

Suppose a request takes 10 ms of computation and 190 ms waiting on I/O. If many requests arrive at once, a small thread pool may have to queue them because workers occupy slots while waiting. Virtual threads reduce the constraint of "one OS thread occupied per waiting request," allowing more requests to be in-flight.

However, a single request still has to wait for I/O to finish. Virtual threads **do not automatically shrink 190 ms of network latency down to a few ms**, do not speed up the database, and do not replace caching, query optimization, or connection sizing.

### When are virtual threads usually beneficial?

- HTTP servers with many independent requests, where each request accesses a database or other services.
- Applications performing many socket/network I/O waits.
- Per-request distributed task processing (*fan-out*), where each branch can be written in clear blocking style.
- Workloads with high concurrency and a significant proportion of waiting time.

### When is the benefit unclear or unsuitable?

- Long-running CPU-bound computations (encryption, rendering, large matrix processing).
- Very small task counts easily handled by the existing architecture.
- Workloads dependent on native blocking operations unable to release the carrier.
- Systems with only a few database connections or strictly bottlenecked by downstream services; creating more virtual threads does not expand that resource's capacity.

Do not choose technology based solely on comparing "virtual threads are faster to create." Benchmark under realistic load, observing latency, throughput, CPU, memory, connection pools, and failure behavior.

## 10. Do not pool virtual threads; limit scarce resources instead

A common mistake is creating a pool of only 20 virtual threads and reusing them like platform threads just because the database allows at most 20 connections. This conflates two different kinds of limits.

- **Virtual thread:** the execution unit of a task; should be created fresh per task.
- **Connection pool or Semaphore:** controls how many concurrent tasks are allowed to use a scarce resource.

Example limiting at most three concurrent tasks using a simulated resource:

```java
import java.util.concurrent.Semaphore;

final class LimitedService {
    private final Semaphore permits = new Semaphore(3);

    String call(String requestId) throws InterruptedException {
        permits.acquire();
        try {
            // Simulate accessing a resource that only allows 3 tasks.
            Thread.sleep(100);
            return "OK-" + requestId;
        } finally {
            permits.release();
        }
    }
}
```

`LimitedService.call` can be invoked from many virtual threads via `newVirtualThreadPerTaskExecutor()`. At most three calls execute concurrently in the region between `acquire` and `release`; the remaining tasks wait for a permit.

**Distinction to keep in mind:** a `Semaphore` only limits the number of tasks *inside* the resource; **it does not limit the total number of accepted tasks or total virtual threads created**. If incoming work is unbounded, you still need *admission control*, bounded queues, timeouts, and caller-side rejection/throttling.

With a connection pool that already enforces connection limits, you can use the pool's connection management directly instead of creating a redundant semaphore. Ensure limits are enforced at the actual bottlenecked resource.

## 11. Interruption, cancellation, and timeouts

Virtual threads use the same `Thread` **interrupt** mechanism as platform threads. For the system to stop requests that are no longer needed, tasks should respond to interrupts when waiting or at appropriate checkpoints.

```java
Thread task = Thread.ofVirtual().start(() -> {
    try {
        Thread.sleep(10_000);
        System.out.println("Completed");
    } catch (InterruptedException exception) {
        // Terminate the task in a controlled manner.
        Thread.currentThread().interrupt();
        System.out.println("Cancelled on interrupt signal");
    }
});

task.interrupt();
task.join();
```

The example prints the cancellation line when the interrupt is handled in `Thread.sleep`; scheduling timing may vary, but interruption remains the signal a task must be designed to respect.

### Cancelling a Future

```java
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> {
        Thread.sleep(10_000);
        return "done";
    });

    try {
        System.out.println(future.get(100, TimeUnit.MILLISECONDS));
    } catch (TimeoutException exception) {
        future.cancel(true); // Request task interruption if running.
        System.out.println("Timed out, cancellation requested");
    }
}
```

`Future.get(timeout, unit)` only bounds **how long the caller waits for the result**; by itself it does not guarantee the task has been cancelled. `cancel(true)` requests an interrupt; the task stops promptly only if its operations respond appropriately to interruption. For real I/O, verify whether each API/client supports timeouts, cancellation, and resource release.

`InterruptedException` is not a technical error to be silently swallowed. Typically you should propagate it or restore the interrupt status after handling, then finish the work cleanly.

Note: the example uses `ExecutorService.close()` to wait for task completion. With a task stuck indefinitely and ignoring interrupts, the caller still risks waiting a long time. Designing timeouts at the **I/O call** level is essential in real applications.

## 12. Per-task state and ThreadLocal

Each virtual thread has its own identity and execution stack. Even though the carrier may change, `Thread.currentThread()` still returns the same virtual thread throughout the task's lifecycle.

Java supports `ThreadLocal` on virtual threads:

```java
public class RequestContextExample {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    static void handle(String requestId) {
        REQUEST_ID.set(requestId);
        try {
            process();
        } finally {
            REQUEST_ID.remove();
        }
    }

    static void process() {
        System.out.println("Processing request: " + REQUEST_ID.get());
    }

    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.ofVirtual()
            .start(() -> handle("REQ-001"));
        task.join();
    }
}
```

`ThreadLocal` is attached to **the task's virtual thread**, not stored on the carrier thread. Do not design logic that depends on a virtual thread "remaining mounted on its initial OS thread."

However, when a system can run very many virtual threads, each thread holding multiple `ThreadLocal` values with large objects can consume substantial memory. Avoid heavy per-thread caches and use `try/finally` to clean up state properly.

Modern Java also provides **`ScopedValue`** for passing immutable context along a call scope, and this API has been finalized since Java 25. It has its own contract, distinct from `ThreadLocal`. Since this lesson's topic is the thread-per-task model, choosing a context propagation mechanism is covered in depth in the dedicated lesson on task context rather than assuming one mechanism automatically replaces every case of the other.

## 13. Pinning: what needs updating for Java 27

When a virtual thread is running in a section of code where it cannot be unmounted from its carrier and blocks, **the carrier can be held**. This condition is called *pinning*. Pinning does not necessarily make logic wrong, but if it occurs frequently and for long durations, it can limit scalability.

Older advice for Java 21–23 stated that blocking inside `synchronized` could cause pinning, and recommended replacing it with `ReentrantLock` solely to avoid pinning.

**In Java 27, that blanket advice is no longer accurate.** JDK 24 integrated **JEP 491 — Synchronize Virtual Threads without Pinning**: synchronization operations using Java monitors (`synchronized`, monitor waits) were improved so virtual threads can release their carriers in cases that previously pinned due to monitors.

```java
private final Object lock = new Object();

void update() {
    synchronized (lock) {
        // synchronized remains a valid synchronization mechanism in Java 27.
        updateState();
    }
}
```

There is no need to automatically replace every `synchronized` with `ReentrantLock` just because you are using virtual threads on JDK 27.

That does **not** mean all blocking is safe for throughput:

- Pinning can still happen in **native methods** or foreign function operations.
- An I/O call or library unable to release the carrier in all situations can limit scalability.
- Holding a lock too long while waiting on the network still forces **other tasks contending for the same lock to wait**, even though the monitor itself no longer causes the old type of pinning.
- Locking and pinning are two distinct issues: eliminating pinning does not automatically solve contention, deadlocks, or overly long transactions.

Use a profiler/JDK Flight Recorder and realistic loads to detect sections that block or pin for long periods. Avoid mechanically applying guidelines that were only accurate for JDK 21–23 to Java 27.

## 14. Thread-per-task does not eliminate concurrency bugs by itself

Virtual threads are still threads; the rules for **data races**, visibility, mutual exclusion, and happens-before do not change.

Unsafe example if multiple tasks update the same variable:

```java
// Wrong if called concurrently without proper synchronization:
private int completed;

void onTaskFinished() {
    completed++;
}
```

`completed++` is not an atomic operation. If you need a shared counter, use an appropriate mechanism such as `AtomicInteger`, `LongAdder`, or protect it with a lock:

```java
import java.util.concurrent.atomic.AtomicInteger;

private final AtomicInteger completed = new AtomicInteger();

void onTaskFinished() {
    completed.incrementAndGet();
}
```

Shared mutable data structures such as `HashMap` and `ArrayList` also require synchronization strategies or replacement with appropriate concurrent structures if updated concurrently.

Additionally, if a task spawns multiple child tasks and returns a result before the child tasks finish, the application can **lose lifecycle cohesion for the work**. Organize task creation, waiting, and cancellation within clear scopes. Do not just start a thread and hope the JVM will wait for it before exiting.

## 15. Observing and operating virtual threads

In a real service, if the number of virtual threads is large, logging every thread name or generating stack traces indiscriminately can bloat logs. JDK tools support observing threads and virtual-thread-related events.

Several inspection approaches:

- **JDK Flight Recorder (JFR):** monitor application activity, virtual-thread events, and operations causing long pinning/waiting under appropriate configurations.
- **Thread dumps and `jcmd`:** inspect threads and stacks, taking advantage of newer capabilities designed for large numbers of virtual threads.
- **Application metrics:** monitor in-flight requests, latency, throughput, CPU, heap, connection pools, timeouts, error rates, and queues.
- **Load testing:** increase concurrency according to realistic scenarios and watch downstream bottlenecks instead of just counting total threads.

Do not treat every virtual thread in a waiting state as an incident; for I/O-heavy applications, having many tasks waiting is normal. What matters is **what** they are waiting on, how long it takes, and whether they are holding scarce resources.

On Java 27, avoid relying on old advice claiming `jdk.tracePinnedThreads` must be enabled to find `synchronized` pinning bugs. Diagnostic practices depend on the JDK version; use JFR and current documentation.

## 16. Migration pattern: from worker pool to thread-per-task

A request-handling method might already use a fixed pool:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

ExecutorService pool = Executors.newFixedThreadPool(64);

// Each request is a task submitted to the pool.
pool.submit(() -> handleRequest());
```

If tasks mostly wait on I/O, a transition step might be:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
```

However, **the second example is not completely equivalent in lifecycle**: try-with-resources in a very narrow scope will wait for the task as soon as the block ends. In a server, the executor may be managed at application scope, or created within the fan-out scope of a request depending on the goal. Do not wrap the entire lifecycle of an HTTP server in a try block that closes right after the first submission.

### Pre-deployment checklist

1. **Assess the workload:** do tasks wait heavily on I/O and have enough concurrency to benefit?
2. **Maintain per-request/task boundaries:** is there an owner responsible for waiting, cancelling, and reporting errors?
3. **Separate threads from resource limits:** DB pools, HTTP rate limits, semaphores, queues/admission control.
4. **Set timeouts and cancellation:** including timeouts at client, database, RPC, and coordination layers.
5. **Ensure thread safety:** preserve visibility/atomicity rules for shared data.
6. **Check libraries and native code:** avoid assuming every blocking call releases the carrier.
7. **Do not pool virtual threads:** use thread-per-task instead of trying to reuse a small set of virtual threads.
8. **Control ThreadLocal:** avoid storing large payloads and clean up context in the proper scope.
9. **Measure in a realistic environment:** throughput, latency, CPU, heap, DB connections, and error counts.
10. **Verify you are running JDK 27:** do not blindly apply pinning guidance only valid for older JDKs.

The new model often reduces the complexity of asynchronous callbacks when making multiple blocking calls, but it **does not** make a synchronous library thread-safe if it was not already thread-safe.

## 17. Practice exercises

### Exercise 1 — Create both thread types

Create one platform thread and one virtual thread; have each print `Thread.currentThread().isVirtual()`. Call `join()` to wait for both threads to finish. Predict the value printed by each thread.

### Exercise 2 — Multiple waiting tasks

Use `Executors.newVirtualThreadPerTaskExecutor()` to run five `Thread.sleep(100)` tasks. Return a `Future<Integer>` for each task and collect results in submission order. Why does calling `Future.get()` in order not force the tasks to execute sequentially?

### Exercise 3 — Limiting to three connections

Suppose 100 requests need to access a service that allows at most 3 concurrent calls. Use `Semaphore(3)` inside the service access method. Explain why 100 virtual threads can still be created even though only 3 calls actually enter the permitted region.

### Exercise 4 — Timeouts

A `Future.get(100, MILLISECONDS)` call throws `TimeoutException`. Is the task automatically stopped? If you want to request cancellation, what method do you call? What principle must the task follow?

### Exercise 5 — CPU-bound computation

There are 100 tasks performing continuous CPU computation with no I/O wait. Why does creating 100 virtual threads not make an 8-core machine execute 100 computations truly in parallel?

### Exercise 6 — Pinning update

Contrast the advice "every blocking operation inside `synchronized` causes pinning" with Java 27. Which JEP changed this? In what kind of code can pinning still occur?

### Exercise 7 — Virtual thread lifecycle

Why is the following program unreliable if you want to guarantee the task always finishes before the JVM exits?

```java
public static void main(String[] args) {
    Thread.ofVirtual().start(() -> saveImportantData());
}
```

`saveImportantData()` is an illustrative application method. State at least two safer ways to manage the lifecycle.

### Suggested answers

1. The platform thread prints `false`, and the virtual thread prints `true`.
2. Submitting creates separate threads; `get` only waits for the corresponding result and does not control the order in which tasks start or finish.
3. The semaphore limits entry to the resource, not the number of virtual threads created by the scheduler.
4. No; the timeout only ends the caller's wait for the result. Call `future.cancel(true)` and design the task to respect interruption.
5. CPU capacity is still limited by the number of cores and threads contend for CPU time; virtual threads primarily help when there is significant waiting time.
6. JDK 24's JEP 491 improved Java monitors to avoid the old form of pinning. Native methods or foreign functions can still cause pinning.
7. Virtual threads are daemon threads and do not keep the JVM alive; you can call `join()` or manage them via an `ExecutorService` with `Future.get()` and close the executor at the right lifecycle boundary.

## 18. Summary

Virtual threads and platform threads are both represented by `java.lang.Thread`, but they differ in how they associate with OS threads. Platform threads are relatively expensive resources useful for managing bounded workers; virtual threads are lighter execution units scheduled by the JVM onto carriers, suited for large numbers of independent tasks with substantial waiting time.

**Thread-per-task** leverages virtual threads so each task gets its own lifecycle and execution stack, reducing the need to turn blocking code into callbacks or manage pools solely to avoid holding OS threads while waiting. However, it does not eliminate the need to limit resources, protect shared data, manage cancellation, or monitor performance.

In Java 27, prefer `Thread.ofVirtual()` or `Executors.newVirtualThreadPerTaskExecutor()` for appropriate I/O-bound tasks, while keeping in mind that JDK 24 resolved most `synchronized`-related pinning. Choose the right scope for managing tasks, use timeouts and downstream limits, and measure actual effectiveness instead of assuming "virtual" is always faster.

## References

- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): platform/virtual thread concepts, thread creation, thread-per-task, and server examples.
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): `Thread.ofVirtual`, `Thread.ofPlatform`, `startVirtualThread`, `isVirtual`, lifecycle, and daemon behavior.
- [Java SE 27 API — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor` and executor factories.
- [Java SE 27 API — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `shutdown`, `close`, and lifecycle management.
- [Java SE 27 API — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): results, cancellation, interruption, and timeouts.
- [Java SE 27 API — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting concurrent tasks accessing a resource.
- [Java SE 27 API — ThreadLocal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): per-thread state and lifecycle responsibilities.
- [Oracle Java SE 27 — Scoped Values](https://docs.oracle.com/en/java/javase/27/core/scoped-values.html): immutable scoped context model in current Java.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): design and finalization of virtual threads in JDK 21.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor pinning improvements since JDK 24.
