# Distinguishing Virtual Threads, Carrier Threads, and Platform Threads

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to handle bottlenecks or leaks. Modern Java has two primary thread models: **platform threads** bound to OS threads and **virtual threads** managed by the JVM and scheduled onto platform threads. A platform thread actively executing a virtual thread is called a **carrier thread**.

These three terms describe distinct roles. A platform thread is a thread backed by an OS thread. A carrier thread is a platform thread currently carrying/executing a virtual thread. A virtual thread is a lighter-weight `Thread` object that can be mounted onto a carrier when running and unmounted when paused at supported blocking operations. A virtual thread is not permanently bound to one carrier throughout its lifetime.

Virtual threads make the one-task-per-thread model feasible for high-concurrency I/O workloads. They do not add CPU cores, do not give the database extra connections, and do not eliminate socket, file descriptor, heap, or downstream limits. Properly understanding the relationship between these three thread concepts is the foundation for selecting an execution model and setting appropriate resource budgets.

## 1. What Is a Platform Thread?

A **platform thread** is a Java thread implemented by the JVM using an operating system thread. When a platform thread is created, the JVM asks the OS to create a corresponding thread; that thread has a native stack and is scheduled by the OS scheduler onto logical CPUs.

Example of creating a platform thread:

```java
Thread worker = Thread.ofPlatform()
    .name("report-worker")
    .start(() -> generateReport());

worker.join();
```

Platform threads are well suited for long-running work, interacting with native code, or tasks requiring explicit worker counts. They are also a common choice for pools processing CPU-bound tasks with a worker count close to effective CPU capacity.

### Characteristics of Platform Threads

- Each platform thread typically corresponds to one OS thread.
- The OS scheduler directly schedules the native thread onto a CPU.
- Native stacks carry memory and OS resource costs.
- Blocking I/O or lock waits usually keep the OS thread in a waiting state.
- Practical thread count is limited by memory, OS limits, stack configuration, and scheduler capacity.
- Thread pools enable worker reuse and limit concurrent threads.

When a platform thread blocks, that OS thread remains allocated and cannot run another Java task while waiting. If an application has tens of thousands of concurrent waiting I/O tasks, a one-platform-thread-per-task model can consume excessive native threads and stacks.

## 2. What Is a Virtual Thread?

A **virtual thread** is a Java thread managed by the JVM and scheduled onto a pool of platform threads. A virtual thread is still a `java.lang.Thread` object, having its own stack trace, name, state, interruption, and ThreadLocal. The difference is that it does not require a dedicated OS thread for its entire lifetime.

Example of creating a virtual thread:

```java
Thread task = Thread.ofVirtual()
    .name("load-customer")
    .start(() -> loadCustomer());

task.join();
```

Or using an executor that creates one virtual thread per task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> loadCustomer());
    executor.submit(() -> loadOrders());
}
```

`newVirtualThreadPerTaskExecutor()` creates a new virtual thread for every submitted task. This executor is not a pool that reuses a fixed set of virtual threads. When the executor is closed, it stops accepting new tasks and waits for submitted tasks to finish according to `ExecutorService` semantics.

Virtual threads are designed for tasks with substantial I/O or synchronization wait time. When a virtual thread performs a blocking operation that the JVM can park/unmount, the carrier thread is returned to the scheduler to run another virtual thread. Consequently, the number of virtual threads can far exceed the number of carriers.

## 3. What Is a Carrier Thread?

A **carrier thread** is the platform thread that the scheduler uses to run a virtual thread at a given time. Carrier is a role played by a platform thread, not a third independent Java thread type.

Basic relationship:

```text
Virtual thread A ── mount ──> Carrier platform thread 1
Virtual thread B ── mount ──> Carrier platform thread 2

Virtual thread A ── unmount on supported park/block
Carrier 1          ── used by scheduler for virtual thread C

Virtual thread A ── may be remounted on Carrier 2 or another carrier
```

A carrier executes only one virtual thread at a time. When a virtual thread unmounts, the carrier can pick up another virtual thread. When the virtual thread resumes running, the scheduler may mount it onto a different carrier than before.

### A Carrier Is Not Another Name for a Virtual Thread

- A virtual thread is the task/thread unit created and managed by the application.
- A carrier is the OS-backed platform thread used to execute the virtual thread.
- A carrier can execute many different virtual threads at different points in time.
- A virtual thread does not permanently own a carrier.
- A platform thread running code directly without a mounted virtual thread is simply a regular platform thread, not a carrier at that moment.

Inside code running on a virtual thread, `Thread.currentThread()` returns the virtual thread. Java does not provide a public, stable API for applications to directly retrieve the current carrier thread running it; do not rely on internal JDK APIs to infer the carrier.

## 4. Comparing the Three Terms

| Attribute | Platform Thread | Carrier Thread | Virtual Thread |
|---|---|---|---|
| Nature | Java thread bound to an OS thread | Platform thread actively running a virtual thread | Java thread managed by the JVM |
| Dedicated OS thread | Yes | Yes, because a carrier is a platform thread | No fixed dedicated OS thread |
| Who schedules it | OS scheduler | OS scheduler for the carrier; JVM scheduler selects the virtual thread | JVM scheduler selects a carrier to mount onto |
| Lifetime | Often persists across many tasks if used as a worker | Exists with the scheduler/worker pool | Usually bound to one task and terminates when the task ends |
| Supported blocking | OS thread usually blocks | Carrier is freed when virtual thread unmounts successfully | Can park/unmount to yield the carrier |
| Stack | OS thread's native stack | Platform carrier's native stack | JVM-managed stack/chunks, dynamically expandable |
| Appropriate scale | Typically bounded by resources | Much smaller than virtual thread count | Can be very large, still bounded by memory and workload |
| Use cases | Worker pools, CPU-bound, native integration | Scheduler infrastructure; applications rarely manage directly | High concurrency, especially blocking I/O |

A carrier thread is always a platform thread. However, not every platform thread is a carrier; a thread created by the application with `Thread.ofPlatform()` is an ordinary platform thread.

## 5. Mount and Unmount

When a virtual thread starts executing, the JVM scheduler mounts it onto a carrier. Application code runs on the carrier, yet `Thread.currentThread()` still represents the virtual thread.

When the virtual thread reaches a parkable point, such as `Thread.sleep`, `LockSupport.park`, or supported JDK blocking I/O operations, the JVM can save the virtual thread's execution state and unmount it from the carrier. The carrier returns to the scheduler and can run another virtual thread.

When the wait condition is satisfied, the virtual thread transitions back to runnable. The scheduler chooses a carrier to mount it onto and resumes from the parked point.

### Example: Two Virtual Threads Waiting on I/O Concurrently

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> first = executor.submit(() -> callServiceA());
    Future<String> second = executor.submit(() -> callServiceB());

    String a = first.get();
    String b = second.get();
    combine(a, b);
}
```

If the calls use blocking APIs supported by virtual threads, each virtual thread can unmount while waiting for I/O. A small number of carriers can take turns executing many virtual threads. The number of live virtual threads does not equal the number of running OS threads.

Not every blocking call is guaranteed to unmount. Native/foreign calls, certain runtime sections, and pinning scenarios can hold the carrier. Verify behavior for the specific JDK and APIs in use.

## 6. The Virtual Thread Scheduler

The JVM has a scheduler that distributes runnable virtual threads onto carrier platform threads. In HotSpot, the default scheduler is implemented on top of an internal work-stealing `ForkJoinPool`. This is runtime infrastructure, not the `ForkJoinPool.commonPool()` that applications typically use directly.

Some HotSpot-related system properties include:

- `jdk.virtualThreadScheduler.parallelism`: target parallelism level of the scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: limit on the number of carrier platform threads the scheduler can use under certain conditions.

Defaults and detailed behaviors depend on the JDK/vendor. Do not tune these properties based solely on virtual thread count. First measure CPU, wait time, pinning, throughput, and downstream resources.

### Carrier Count Is Not Virtual Thread Count

A service may have 20,000 live virtual threads but only a few dozen carrier platform threads. A large fraction of virtual threads may be parked waiting on I/O, semaphores, or timers. Conversely, if many virtual threads are runnable and CPU-bound, they compete on the finite set of carriers.

The scheduler does not create additional CPU cores. Increasing parallelism can increase native thread count and contention against container quotas; if CPU is already saturated, adding carriers can increase context switching and memory without improving throughput.

## 7. Blocking I/O and Virtual Thread Benefits

The thread-per-request model with platform threads is often limited when each request spends most of its time waiting on databases, HTTP, or sockets. Virtual threads allow keeping sequential, readable code while letting the JVM unmount threads at supported blocking points.

Example of handling a request sequentially:

```java
public OrderView getOrder(long id) throws Exception {
    Customer customer = customerClient.loadCustomer(id);
    List<OrderLine> lines = orderRepository.loadLines(id);
    Inventory inventory = inventoryClient.check(lines);
    return assemble(customer, lines, inventory);
}
```

If each call waits on I/O, the virtual thread can park instead of occupying a carrier for the entire wait. The code retains a straightforward sequential structure and standard exception flow.

### Not All I/O Is Identical

- JDK socket/networking APIs integrated with virtual threads can unmount when blocking.
- Some filesystem operations or native libraries may use different mechanisms and do not necessarily yield the carrier the same way.
- JDBC drivers may block in native or synchronized code; behavior depends on the driver and JDK.
- Legacy libraries may assume fixed threads or use ThreadLocal in ways unsuitable for virtual threads.

Benchmark with the actual driver, client, and JDK. Do not infer that every method named `read`, `execute`, or `connect` releases the carrier.

## 8. CPU-Bound Tasks and Parallelism Limits

Virtual threads do not make CPU-bound tasks run faster simply because there are many threads. A heavy computation with no blocking points continues occupying a carrier while executing. Creating tens of thousands of virtual threads for parallel computation causes most of them to wait on the scheduler while total compute capacity remains bounded by effective CPUs.

For CPU-bound workloads:

- Use a finite number of platform thread workers, usually starting near available CPU count and benchmarking.
- Split tasks into large enough chunks to amortize scheduling overhead.
- Avoid creating millions of CPU-bound tasks simultaneously.
- Monitor CPU quota/throttling, run queues, GC, and throughput.

Example of using a platform executor for CPU-bound work:

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(workers);
```

This is a starting point, not an optimal formula. Container quotas, CPU affinity, GC/JIT, and background workloads can shift the ideal worker count. If the workload is mostly I/O-bound, virtual threads can simplify concurrency; if mostly CPU-bound, limit parallelism by CPU.

## 9. Pinning: When a Virtual Thread Holds Its Carrier

**Pinning** occurs when a virtual thread cannot unmount from its carrier at a blocking point, keeping the carrier occupied while the virtual thread waits. Pinning reduces the scheduler's ability to reuse carriers.

Key scenarios to watch depend on the JDK:

- On JDK 21–23, blocking inside `synchronized` can pin a virtual thread in some situations because it cannot unmount while holding a monitor.
- Starting in JDK 24, JEP 491 changes monitor implementation so virtual threads can unmount in most cases using `synchronized`; thus, the old advice to avoid all `synchronized` purely because of virtual threads is no longer accurate for newer JDKs.
- Native methods or foreign function calls can pin a carrier when a virtual thread blocks inside that call.
- Certain runtime/JDK-specific situations can still hold carriers; consult JFR and the documentation of the running version.

Do not automatically replace every `synchronized` with `ReentrantLock`. Alternative locks have their own overhead, semantics, and risks. Only change when profiling confirms pinning or lock contention actually causes problems, factoring in the JDK version.

### Detecting Pinning

JFR can record the `jdk.VirtualThreadPinned` event on supported JDKs. On some older JDK versions, the diagnostic flag `-Djdk.tracePinnedThreads=full` can help print stacks during pinning; availability and status of this flag depend on the version. Prefer JFR and tools supported by your current JDK.

When pinning appears, identify the stack trace, pin duration, blocking API, and frequency. Short, rare pinning events are not necessarily an issue; many carriers held for long periods can leave the scheduler short of capacity to serve runnable virtual threads.

## 10. ThreadLocal in Virtual Threads

Virtual threads have their own `ThreadLocal` just like platform threads. When code running inside a virtual thread calls `Thread.currentThread()`, it gets the virtual thread and accesses ThreadLocal on that thread. The carrier's ThreadLocal does not automatically become the virtual thread's ThreadLocal.

This allows existing ThreadLocal-based code to continue working per virtual thread, with one trade-off: if hundreds of thousands of virtual threads are created and each holds a large context object, total heap can grow substantially.

Example:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
    new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(RequestContext.from(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

With one-off per-task virtual threads, ThreadLocal values generally become unreachable when the thread/task completes and no references remain. However, if a task stores the context in static collections, callbacks, or other objects, data can still live longer. Do not put connections, transactions, or native buffers into ThreadLocal expecting virtual threads to automatically manage their lifecycle.

### ThreadLocal Is Not a Resource Limit

Do not use ThreadLocal to allocate one database connection per virtual thread if the number of virtual threads can far exceed the number of connections. Connections are finite resources requiring separate pools/semaphores/bulkheads. Reserve ThreadLocal for small metadata with clear scope and deterministic cleanup.

## 11. Thread Count, Stacks, and Memory Footprint

Platform threads typically have native stacks bound to OS threads. Virtual threads use JVM-managed stacks stored as chunks that can grow on demand; these chunks are managed alongside the heap and can be reclaimed when no longer needed by the virtual thread. Thus, virtual threads do not need to reserve a large fixed native stack per thread like platform threads.

However, virtual threads are not free. Each live virtual thread can retain:

- The `Thread` object and scheduler state.
- Stack chunks and live local variables.
- ThreadLocal/InheritableThreadLocal values.
- Task closures, request contexts, payloads, and futures.
- Borrowed resources like buffers, transactions, or handles.

One million parked virtual threads can still hold one million task contexts and stack states. If each task retains 64 KiB of data, that data alone comes to roughly 61 GiB. Virtual threads reduce OS thread/stack costs but do not eliminate heap and working-set budgets.

### Do Not Compare Thread Counts Directly

Dashboards may display platform thread and virtual thread counts differently. A JVM with few carriers and many virtual threads is normal. Measure:

- Live virtual thread count and runnable/parked counts if tools provide them.
- Carrier/platform thread count and CPU utilization.
- Heap/stack chunks, ThreadLocal contexts, and task queues.
- In-flight task counts and payload sizes.
- Wait times and tasks blocked at dependencies.

## 12. Virtual Threads Do Not Replace Resource Pools

Virtual threads make representing waiting tasks cheaper, but external resources remain finite:

| Resource | Why Limits Are Still Needed |
|---|---|
| Database connections | Databases and connection pools only support a finite number of connections |
| HTTP connections / downstream concurrency | Target services have rate limits, sockets, and finite capacity |
| File descriptors | OS sets limits on file/socket handles |
| Native buffers / direct memory | Off-heap memory and pools have dedicated budgets |
| CPU | Effective CPUs and container quotas do not scale with virtual threads |
| Heap | Tasks, stack chunks, contexts, and payloads still occupy heap |
| Rate limits | External APIs enforce requests/second or concurrent request limits |
| Locks and transactions | Contention and lock/transaction hold durations can still bottleneck |

Do not create a virtual thread pool to bound virtual thread count; create virtual threads per task and bound specific resources using semaphores, connection pools, rate limiters, or admission control.

## 13. Limiting Concurrency with Semaphores

For example, a service may create many virtual threads while allowing at most 20 tasks to access the database simultaneously:

```java
import java.util.concurrent.Semaphore;

private final Semaphore databasePermits = new Semaphore(20);

public Result loadWithDatabaseLimit() throws InterruptedException {
    databasePermits.acquire();
    try {
        return repository.load();
    } finally {
        databasePermits.release();
    }
}
```

The semaphore bounds the number of tasks inside the database access section. It does not by itself bound the number of virtual threads waiting for a permit. If a producer creates unbounded virtual threads, millions of threads can park on the semaphore and still hold tasks/contexts on the heap.

### Limiting Admission Before Creating Tasks

If you need to limit the total number of running and waiting tasks, place admission control before creating virtual threads or submitting tasks. You can use a semaphore with timeout at the request-ingestion layer, a bounded queue, or a rate limiter. Distinguish among:

- **Resource concurrency limit:** limits concurrent tasks using a dependency.
- **Task admission limit:** limits total accepted and live tasks.
- **Rate limit:** limits tasks/requests accepted per unit of time.

These three limits solve different problems and may need to work together.

Example of simple admission control:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

public final class VirtualTaskSubmitter {
    private final Semaphore inFlight;
    private final ExecutorService executor;

    public VirtualTaskSubmitter(ExecutorService executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.executor = executor;
        this.inFlight = new Semaphore(maxInFlight);
    }

    public boolean trySubmit(Runnable action) {
        if (!inFlight.tryAcquire()) {
            return false;
        }
        try {
            executor.execute(() -> {
                try {
                    action.run();
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RuntimeException rejected) {
            inFlight.release();
            throw rejected;
        }
    }
}
```

This example assumes the executor rejects tasks before the wrapper begins running and does not cover cancellation of queued tasks. If adding cancellation or shutdown that returns unstarted tasks, a stateful wrapper is needed so the permit is released exactly once even if `run()` never starts. In web systems, `trySubmit` can signal overload so the caller returns 429/503 instead of creating more virtual threads.

## 14. Do Not Pool Virtual Threads, Yet Still Bound Work

Virtual threads are designed for a one-thread-per-task model; reusing a fixed virtual thread pool typically does not bring the same benefits as platform thread pools. Virtual thread creation cost is low, and reusing them can make context/thread-local state harder to manage.

However, "do not pool virtual threads" does not mean "submit unbounded tasks." You must limit admitted tasks, payload sizes, dependency concurrency, and wait times. If tasks can accumulate, apply admission control or bounded-capacity queues at the appropriate layer.

### Common Architectural Patterns

- I/O-bound requests: one virtual thread per request/task.
- CPU-bound computation: bounded platform-thread executor.
- Database: connection pool and/or semaphore limiting concurrent queries.
- HTTP downstream: connection pool, concurrency limit, and rate limit.
- Tasks needing durability: message broker with bounded retention/quota and controlled consumer rate.
- Request overload: admission control, deadlines, and explicit rejection responses.

## 15. Interruption, Cancellation, and Timeouts

Virtual threads support interruption like other Java threads. When a task is cancelled, `Future.cancel(true)` can send an interrupt to the executing thread. Tasks must respect interrupts and use I/O APIs with proper cancellation semantics.

A caller timeout does not automatically stop the work. For instance, `future.get(2, SECONDS)` may throw `TimeoutException` upon expiry, but the task keeps running if the caller does not cancel and the task does not check interrupts.

When using virtual threads for heavy I/O:

- Set an overall deadline for the request and individual timeouts for each dependency.
- Propagate cancellation when a client disconnects or a request expires.
- Use `finally` to release semaphores, connections, buffers, and contexts.
- Do not release native resources after task timeout if the underlying operation is still running.
- Track cancelled tasks that continue running or waiting on dependencies.

## 16. Observing Virtual Threads and Carriers

Tools that only inspect platform threads may not accurately reflect virtual threads. Traditional `ThreadMXBean` does not support full monitoring/management of virtual threads; do not use thread counts from this API as the total number of live virtual threads.

### Thread Dumps

Modern JDKs can produce virtual-thread-aware thread dumps using `jcmd`:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Format and dump capabilities depend on the JDK version. Thread dumps help inspect where virtual threads are running, parked, or waiting; at very large scales, dump files can become huge and expensive to produce.

### Java Flight Recorder

JFR on virtual-thread-supporting JDKs can record events such as:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned`.
- `jdk.VirtualThreadSubmitFailed`.
- Related thread park, socket I/O, monitor, and execution sample events.

Event names, default configurations, and fields depend on the JDK version. Use JFR to inspect lifecycle, pinning, and wait durations, then correlate with CPU, queues, dependency latency, and heap.

Example of recording JFR for a bounded duration:

```bash
jcmd <PID> JFR.start name=virtual-thread-profile settings=profile duration=120s filename=virtual-threads.jfr
```

### Metrics to Monitor

| Group | Metrics | Purpose |
|---|---|---|
| Virtual threads | Started, live, terminated, failed submit | Observe creation rate, live count, and scheduler errors |
| Carrier/platform | Carrier count, active/runnable, CPU usage | Check whether scheduler has enough carriers and CPU |
| Pinning | `VirtualThreadPinned` event count and duration | Detect carriers held during blocking |
| I/O | Database/HTTP latency, connection wait, socket wait | Identify where virtual threads park on dependencies |
| Admission | In-flight tasks, rejections, semaphore wait, queue age | Detect excessive task creation or resource waiting |
| Memory | Heap live set, stack chunks, ThreadLocal/context size, RSS | Detect contexts/payloads retaining excessive memory |
| CPU | CPU usage, quota, throttling, run queue | Distinguish I/O wait from CPU saturation |

## 17. Common Misconceptions

| Misconception | Reality |
|---|---|
| Virtual threads are OS threads | Virtual threads are managed by the JVM and run on carrier platform threads |
| A carrier thread is a separate thread type | A carrier is a platform thread acting in the role of running a virtual thread |
| A virtual thread always runs on the same carrier | A virtual thread can unmount and remount onto a different carrier |
| Creating many virtual threads makes the CPU faster | Parallel CPU power remains bounded by CPU cores/quotas and the carrier scheduler |
| Virtual threads cost zero memory | Thread objects, stack chunks, ThreadLocals, tasks, and payloads still occupy heap |
| Virtual threads eliminate connection pools | Databases/sockets/downstreams still have finite capacity |
| `ThreadLocal` belongs to the carrier | ThreadLocal is accessed via `Thread.currentThread()`, which in virtual thread code is the virtual thread |
| Every blocking call unmounts | Native/foreign calls and certain pinning scenarios can hold the carrier |
| All `synchronized` must be avoided | Pinning behavior depends on JDK; JDK 24 significantly improves monitor pinning |
| Using virtual threads eliminates the need for backpressure | Admission control and resource limits remain essential |

## 18. Combined Example: Service Calling Multiple Dependencies

An API needs to fetch customer profile, orders, and inventory from three services. Each request may spend most of its time waiting on I/O. Virtual threads allow writing a readable sequential flow or running independent calls concurrently without dedicating a platform thread to each request.

The design needs separate limits:

1. One virtual thread per request or task, with an overall admission limit to avoid unbounded task creation.
2. Semaphores or connection pools limiting concurrent database queries.
3. HTTP client with connection pooling and concurrency limits matched to downstream service capacity.
4. Overall deadline and individual timeouts per dependency.
5. Cancellation and cleanup when clients disconnect or requests expire.
6. CPU-bound transformations running on an executor with bounded platform workers.
7. Monitoring virtual thread live counts, carrier utilization, pinning, queue waits, dependency latency, heap, and CPU throttling.

If the service receives 10,000 concurrent requests while the database only allows 50 concurrent queries, the remaining 9,950 tasks may wait for a permit. That can be acceptable briefly, but if requests arrive continuously without an admission limit, parked virtual threads and retained contexts keep growing. Database concurrency limits protect the database; admission limits protect heap, latency, and the entire service.

## 19. Process for Choosing and Validating a Thread Model

1. **Classify the workload:** CPU-bound, I/O-bound, or mixed; measure CPU time and wait time.
2. **Identify the JDK:** virtual thread support version, pinning behavior, and library/driver APIs.
3. **Choose the execution unit:** platform pool for CPU-bound; virtual-thread-per-task for suitable blocking workloads.
4. **Set resource budgets:** CPU, heap, task admission, database connections, HTTP concurrency, file descriptors, and native buffers.
5. **Set deadlines/cancellation:** prevent tasks from outliving requests and holding resources after timeouts.
6. **Verify context:** whether ThreadLocal, TCCL, MDC, and transaction propagation behave properly per task.
7. **Measure the scheduler:** carrier count/utilization, live/parked virtual threads, pinning, and JFR events.
8. **Load test:** step up concurrency, inspecting throughput, p95/p99, CPU, heap, connection wait, and downstream latency.
9. **Stress/soak test:** verify backlogs, task cancellation, shutdown, bursts, and sustained workloads.
10. **Tune based on evidence:** adjust admission limits, dependency concurrency, or carrier settings when metrics point to specific bottlenecks.

Do not pick maximum virtual thread count purely from CPU core count. Identify the resource that actually constrains the system and set thresholds at that layer.

## 20. Key Takeaways

- Platform threads are Java threads bound to OS threads; carrier threads are platform threads currently executing virtual threads.
- Virtual threads are JVM-managed Java threads without a permanently bound OS thread across their lifetime.
- The JVM mounts virtual threads onto carriers to execute and can unmount them when parked on supported blocking operations.
- A virtual thread can resume on a different carrier; a carrier is not a fixed identity of a virtual thread.
- Virtual threads are especially useful for I/O-bound concurrency; CPU-bound tasks still require finite parallelism aligned with CPU.
- Pinning can hold carriers; `synchronized` behavior changes substantially from JDK 24 onward, while native/foreign calls still require scrutiny.
- ThreadLocal belongs to the running virtual thread, but millions of large contexts can still inflate heap usage.
- Virtual threads do not replace connection pools, semaphores, rate limits, deadlines, admission control, or backpressure.
- Traditional ThreadMXBean does not fully reflect virtual threads; use JDK-appropriate thread dumps/JFR and runtime metrics.
- Budgets must account for task count, stack chunks, contexts, CPU, carriers, connections, sockets, file descriptors, and memory.

Distinguishing virtual threads, carrier threads, and platform threads enables choosing the right execution model. Virtual threads lower the cost of maintaining many waiting tasks, carriers supply actual execution capacity, and platform threads remain vital OS-backed units for CPU work and native integration. A system achieves efficiency only when pairing its thread model with resource limits, admission control, and operational observability.
