# Choosing Platform Threads or Virtual Threads by Workload Characteristics

Java has two common thread implementations: **platform threads** bound to an operating system thread, and **virtual threads** managed by the JVM. Both execute Java code, have stacks, interrupt status, and participate in the Java Memory Model. The key differences lie in creation/usage cost, how I/O waits are handled, concurrency scaling, and how CPU resources are allocated.

Virtual threads are particularly useful when an application handles very many independent tasks that spend most of their time waiting on I/O or parkable operations. A virtual thread can pause without holding a carrier platform thread, letting the carrier execute another virtual thread. This lets applications use a readable thread-per-request model while serving high concurrency.

Platform threads remain appropriate for CPU-bound work, bounded thread counts, tasks tied to specific native resources or libraries, and places requiring direct control over parallel worker counts. Virtual threads do not make the CPU faster and do not make external resources infinite.

This lesson explains how to choose based on workload characteristics, describes the scheduler and carriers, details pinning limits by JDK version, covers resource management, and outlines how to measure before migrating a service to virtual threads.

## 1. How do platform threads and virtual threads differ?

A **platform thread** is a Java thread mapped nearly one-to-one to a native operating-system thread. When a platform thread runs or blocks, an OS thread is dedicated to it. Creating and maintaining large numbers of platform threads consumes native resources, stack memory, and OS scheduling overhead.

A **virtual thread** is a thread managed by the Java runtime. It does not need to keep a dedicated OS thread throughout its lifecycle. When running, it executes on a platform thread called a **carrier thread**. When a virtual thread performs a runtime-supported blocking operation, it can unmount from its carrier; the carrier then runs another virtual thread. When the wait condition completes, the virtual thread is scheduled back onto a carrier.

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Mapping to OS thread | Usually one-to-one | Many virtual threads multiplexed onto fewer carrier threads |
| Creation cost | Higher, with dedicated native resources and stack | Significantly lower in suitable workloads |
| Typical count | Usually bounded by CPU and resources | Can be created in very large numbers |
| Supported blocking I/O | Holds OS thread while blocked | Usually unmounts to yield carrier |
| CPU-bound work | Runs on OS thread; fits bounded pools | Still needs CPU and carrier; does not increase compute capacity |
| Scheduling | Primarily by OS scheduler | JVM scheduler picks carrier; OS scheduler allocates CPU time to carrier |
| Stack | OS thread native stack | Logical stack managed by JVM, storable as stack chunks on heap |
| Best suited for | Bounded workers, CPU parallelism, specialized native interaction | Many concurrent tasks primarily waiting on I/O |

Virtual threads were standardized in Java 21 via JEP 444. Other JVMs may offer similar mechanisms whose implementation details do not necessarily match HotSpot.

### 1.1. Virtual threads are not a smaller thread pool

A virtual thread represents a distinct execution flow with its own stack and state. It is not a task reused inside a worker like a traditional thread pool.

The common pattern is creating one virtual thread per task:

~~~java
Thread.startVirtualThread(() -> handleRequest());
~~~

Or using an executor that creates a virtual thread per task:

~~~java
try (var executor =
         java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
~~~

This executor manages task lifecycle and submission; it does not reuse a fixed group of virtual threads. Do not create a small pool of virtual threads just to mimic a platform thread pool unless an explicit business limit is enforced via semaphores or backpressure mechanisms.

## 2. Quick selection rules by workload

Start from the time tasks spend on CPU versus waiting:

- If each task spends most of its time waiting on databases, HTTP, sockets, files, or queues and many concurrent tasks must be served, virtual threads are usually a good fit.
- If each task primarily computes, compresses, encrypts, processes images, or runs CPU-bound algorithms, concurrent running threads should stay close to available CPUs; a bounded platform thread pool is usually more suitable.
- For mixed workloads, you can use virtual threads for orchestration and blocking I/O, while offloading CPU-bound segments to a bounded platform-thread executor.
- If native libraries or drivers have behavior tightly coupled to OS threads, verify compatibility and measure pinning before migrating.

### 2.1. Selection matrix

| Workload characteristics | Starting choice | Reason |
|---|---|---|
| Tens of thousands of concurrent requests, each waiting on multiple I/O calls | Virtual threads | Supported I/O waits can yield carriers |
| API gateway calling multiple downstream services | Virtual threads, with concurrency limits | Readable blocking model; still must protect downstream |
| Heavy compute batch processing across all cores | Bounded platform thread pool | Controls runnable worker count per CPU |
| A few long-running background tasks consuming CPU continuously | Platform threads | Small count, explicit CPU management |
| Mixed tasks: heavy I/O, short CPU bursts | Virtual threads; heavy CPU routed to separate pool | Avoids CPU-bound tasks holding carriers too long |
| Native library requiring thread affinity | Platform threads or specialized testing | Must guarantee native contract |
| App currently uses a bounded thread pool to protect the database | Can switch workers to virtual threads while keeping database limits | Resource limits remain necessary |
| Workload with low task concurrency | Either can work | Thread cost may not be the deciding factor |

No single I/O-to-CPU ratio dictates the choice. Consider wait durations, concurrent task count, CPU quota, connection limits, and service latency requirements.

## 3. Virtual thread scheduler and carriers

Virtual threads do not run directly on CPUs on their own. The JVM uses a scheduler to assign runnable virtual threads onto carrier platform threads. In HotSpot, the default scheduler is implemented on top of `ForkJoinPool` in work-stealing mode.

Conceptual view:

~~~text
Many virtual threads
   VT-1   VT-2   VT-3   VT-4   ... VT-N
     \      |      /      |
      \     |     /       |
       JVM virtual-thread scheduler
                 |
       Carrier platform threads
          C1      C2      C3
           |       |       |
        OS thread OS thread OS thread
           |       |       |
                CPU cores
~~~

Virtual thread count can vastly exceed carrier count. When VT-1 blocks on an unmountable operation, the scheduler can use that carrier to run VT-2 instead of leaving the carrier idle waiting.

### 3.1. Carrier threads

A carrier is a platform thread executing a virtual thread at a given moment. A virtual thread can run on a different carrier after unmounting and being rescheduled. Therefore, do not assume a virtual thread always runs on the same OS thread.

This has consequences for code using carrier-level `ThreadLocal`, native thread-local storage, or libraries assuming stable thread identity. A virtual thread's `ThreadLocal` stays with the virtual thread, but native data bound to the carrier can have different semantics.

### 3.2. Parallelism and carrier count

HotSpot exposes system properties to tune the scheduler, such as:

- `jdk.virtualThreadScheduler.parallelism`: target parallelism level of the scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: limit on carrier platform threads the scheduler can create in certain compensation scenarios.

Defaults are typically based on the processor count recognized by the JVM. These properties are HotSpot/JDK implementation details; consult documentation for your exact version before tuning.

Increasing parallelism is not a way to create extra CPUs. If a container only has a quota equivalent to two CPUs, increasing runnable carriers can raise context switching and CPU contention without boosting throughput. Check CPU quota, cpuset, and actual CPU utilization first.

## 4. When do virtual threads yield carriers?

The main benefit of virtual threads arises when waiting on blocking operations that the JVM can coordinate with. In supported cases, the runtime saves the virtual thread's stack state, unmounts it from the carrier, and lets the carrier run another task.

Typically suitable situations include:

- Waiting on socket I/O via Java APIs integrated with virtual threads.
- Waiting on queues or synchronizers in the JDK concurrent libraries.
- Sleeping or parking.
- Waiting on certain runtime-managed blocking operations.

When the operation finishes or a wakeup signal arrives, the virtual thread transitions back to runnable and the scheduler assigns it to a carrier to continue.

Not every method named blocking will unmount. A native call or third-party library may block directly on the carrier. Check the API, JDK version, and pinning events rather than inferring solely from method names.

### 4.1. Thread-per-request example

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Executors;

public class FetchService {
    private final HttpClient client = HttpClient.newHttpClient();

    public void serveRequests() {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (URI uri : requestUris()) {
                executor.submit(() -> fetch(uri));
            }
        }
    }

    private String fetch(URI uri) throws Exception {
        var request = HttpRequest.newBuilder(uri).GET().build();
        var response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        return response.body();
    }

    private Iterable<URI> requestUris() {
        return java.util.List.of(
            URI.create("https://service-a.example"),
            URI.create("https://service-b.example"));
    }
}
~~~

This example illustrates task organization. In real applications, do not submit unbounded work without backpressure, deadlines, downstream limits, and exception handling. The virtual-thread executor does not automatically limit concurrent requests.

### 4.2. Blocking does not mean CPU is held

When a virtual thread unmounts successfully, it does not hold the carrier while waiting. However, the request still occupies other resources: heap objects, request contexts, buffers, connections, or semaphore slots. Virtual threads lower thread-waiting costs; they do not erase the state cost of each request.

## 5. CPU-bound and I/O-bound workloads need different management

### 5.1. CPU-bound

Example:

~~~java
long checksum = 0;
for (long i = 0; i < 1_000_000_000L; i++) {
    checksum += transform(i);
}
~~~

This code requires continuous CPU. A virtual thread cannot unmount merely because computation is CPU-intensive. It continues occupying its carrier and CPU until it finishes, yields, or hits a wait point.

If you create tens of thousands of virtual threads running heavy computations simultaneously, the scheduler still has finite carriers and CPU has a finite quota. Tasks will contend with each other, raising latency and potentially reducing throughput.

For CPU-bound workloads, use a platform-thread executor with workers bounded to CPU count and measure load. Example:

~~~java
int processors = Runtime.getRuntime().availableProcessors();

var cpuExecutor = java.util.concurrent.Executors
    .newFixedThreadPool(processors);
~~~

This is a starting point, not an optimal formula. Account for container CPU quotas, task durations, secondary blocking, and other services sharing the same CPUs.

### 5.2. I/O-bound

Example of a request calling multiple dependencies sequentially:

~~~java
Result handleRequest(Request request) throws Exception {
    User user = userClient.load(request.userId());
    Account account = accountClient.load(user.accountId());
    return reportClient.create(user, account);
}
~~~

If each call waits on the network, a traditional platform thread is held during the wait. With virtual threads and unmountable APIs, carriers can serve other tasks during wait periods. Code keeps a sequential structure that is easy to read and handle exceptions in.

### 5.3. Mixed workloads

A request may call a database and then perform a heavy CPU calculation. You can keep orchestration on a virtual thread while offloading heavy computation to a bounded platform-thread executor:

~~~java
var cpuExecutor = Executors.newFixedThreadPool(
    Runtime.getRuntime().availableProcessors());

try (var virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Result> result = virtualExecutor.submit(() -> {
        Data data = loadFromDatabase();
        return cpuExecutor.submit(() -> compute(data)).get();
    });
}
~~~

This example only illustrates resource separation. In production, manage lifecycles of both executors, deadlines, cancellation, and exceptions. Avoid blocking virtual threads waiting on the CPU pool if the design could create wait cycles or worker exhaustion; enforce explicit queue limits and timeouts.

## 6. Do not use virtual thread pools to limit concurrency

An important difference from traditional thread pools is that virtual threads are normally created per task. If the goal is limiting concurrent requests to a database, limit database access directly rather than limiting virtual thread count.

Example:

~~~java
import java.util.concurrent.Semaphore;

final class DatabaseGateway {
    private final Semaphore permits = new Semaphore(40);

    Result query(Query query) throws Exception {
        permits.acquire();
        try {
            return executeQuery(query);
        } finally {
            permits.release();
        }
    }

    private Result executeQuery(Query query) {
        return new Result();
    }
}
~~~

The semaphore caps concurrent tasks entering the database section. Other virtual threads can wait for permits; in an appropriate JDK implementation, they can park without holding carriers.

In practice, use a connection pool with proper limits and connection wait deadlines. The semaphore is purely illustrative; avoid creating two independent limit layers if the connection pool already provides needed caps and timeouts.

### 6.1. Resources that still must be limited

Virtual threads do not infinitely expand:

- Database connections.
- HTTP connections or concurrent downstream requests.
- File descriptors and socket buffers.
- Memory for requests, responses, and object graphs.
- External API rate limits.
- CPU, disk throughput, and network bandwidth.

Use connection pools, semaphores, bounded queues, rate limiters, timeouts, and backpressure at the exact resource boundaries.

### 6.2. Why not pool virtual threads?

Virtual threads are designed to be cheaply created and terminate after one task. Pooling them breaks the thread-per-task model and adds unnecessary lifecycle and queue management. If you need to cap a resource, bound that resource rather than reusing virtual threads.

Platform threads are still commonly pooled because creating OS threads is costly and worker counts must be controlled.

## 7. Pinning: when a virtual thread cannot unmount

A virtual thread is **pinned** when it is running on a carrier, yet the runtime cannot detach it from the carrier at a blocking point. The carrier stays held throughout the wait. If many virtual threads pin together, available carriers drop and the scheduler may not achieve desired concurrency.

On JDK 21–23, major pinning cases include:

- A virtual thread performing a blocking operation while holding a monitor inside a `synchronized` block/method, or blocking while waiting to acquire a monitor.
- A virtual thread executing a native or foreign function call that blocks while still attached to the carrier.

Monitor-induced pinning was addressed in JDK 24 via JEP 491. Native/foreign calls and special cases still require verification per JDK and API.

### 7.1. Pinning example on JDK 21–23

~~~java
final class LegacyClient {
    synchronized Response callRemote() throws Exception {
        return blockingNetworkCall();
    }
}
~~~

If a virtual thread invokes this method and the network operation blocks while the monitor is held, on JDK 21–23 the virtual thread can be pinned to its carrier. Many requests hitting this region together can starve the carrier pool of capacity for other tasks.

The usual design fix is avoiding holding monitors during I/O:

~~~java
final class Client {
    private final Object lock = new Object();
    private CachedValue cached;

    Response callRemote() throws Exception {
        Config config;
        synchronized (lock) {
            config = snapshotConfig();
        }

        return blockingNetworkCall(config);
    }
}
~~~

This example moves I/O outside `synchronized`. If results must be synchronized or duplicate loads prevented, design a dedicated protocol. Do not remove a lock if it protects a required invariant.

### 7.2. JDK 24 and JEP 491

JEP 491 alters monitor synchronization in HotSpot so virtual threads can unmount when blocking inside `synchronized` constructs. Consequently, the old advice "never block inside `synchronized` because it will pin virtual threads" no longer applies to monitor pinning on JDK 24 and later.

However, monitor contention still exists. If thread A holds a monitor while waiting on I/O, thread B still cannot enter a `synchronized` region using the same monitor. JEP 491 frees the carrier for the blocking thread; it does not shorten critical sections or remove serialization.

### 7.3. Native and foreign calls

A native method or foreign function may execute outside blocking mechanisms the JVM knows how to unmount. When such a call blocks, the virtual thread may keep its carrier. Check library documentation, JFR pinning events, and behavior on your exact OS/JDK.

If a native call can block for a long time, consider running it on a bounded platform-thread executor to protect the carrier scheduler. This isolation also makes it easier to enforce timeouts and limit concurrent native calls.

## 8. ThreadLocal and thread-bound state

Virtual threads can have their own `ThreadLocal`. Yet because millions of virtual threads can be created in a workload, avoid storing large objects or heavy contexts in `ThreadLocal` unnecessarily.

Risks include:

- Each virtual thread can hold its own copy of the value.
- Values are retained until the thread terminates and associated references are collected.
- `ThreadLocal` is not automatically cleared after every request as some expect from thread pools.
- Legacy libraries may use `ThreadLocal` to cache large buffers or retain context without a clear lifecycle.

With platform thread pools, `ThreadLocal` values can persist across multiple tasks due to worker reuse; contexts must be cleared or replaced properly. With virtual threads, lifetimes are shorter, yet huge thread counts can raise total retained values significantly.

### 8.1. Do not use ThreadLocal to bind to a carrier

A virtual thread's `ThreadLocal` travels with the virtual thread when it unmounts and remounts on a different carrier. Do not use a platform carrier's `ThreadLocal` to store business state assuming the virtual thread will always return to the same carrier.

Native thread-local storage may bind to the OS thread rather than the virtual thread. If a native library relies on that state, verify semantics when running on virtual threads.

## 9. Thread identity, synchronization, and shared state

A virtual thread is still a Java `Thread`. It can use `synchronized`, `Lock`, `Condition`, `volatile`, `Atomic` classes, `ThreadLocal`, and `interrupt` according to their respective Java contracts.

However, do not use thread identity or name as a business key. A virtual thread can switch carriers, and the scheduler does not guarantee affinity to a specific OS thread.

### 9.1. synchronized still carries monitor semantics

Virtual threads do not alter the Java Memory Model. If multiple virtual threads access shared mutable state, proper synchronization is still required. JDK 24 eliminates monitor pinning in cases handled by JEP 491, yet lock contention and deadlocks can still occur.

### 9.2. Do not hold locks while waiting on dependencies

Even without `synchronized` carrier pinning on JDK 24, holding locks while calling databases or HTTP services can still:

- Serialize many requests.
- Cause lock owners to hold critical sections for a very long time.
- Create lock-order cycles or deadlocks.
- Make other threads wait for long durations.
- Increase tail latency.

Move I/O outside critical sections whenever semantics allow. If a lock must be held, measure hold durations and waiter counts.

## 10. APIs for creating and managing virtual threads

Common APIs starting in Java 21:

~~~java
// Create and immediately start a virtual thread.
Thread thread = Thread.startVirtualThread(() -> doWork());

// Create Thread and start manually.
Thread thread2 = Thread.ofVirtual()
    .name("request-", 0)
    .unstarted(() -> doWork());
thread2.start();

// Thread factory creating virtual threads.
ThreadFactory factory = Thread.ofVirtual()
    .name("worker-", 0)
    .factory();

// Executor creating one virtual thread per task.
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> doWork());
}
~~~

Checking thread type:

~~~java
if (Thread.currentThread().isVirtual()) {
    // Running on a virtual thread.
}
~~~

Points to remember:

- Virtual threads are always daemon threads.
- A virtual thread cannot be changed to non-daemon.
- Virtual threads do not have thread priorities the way platform threads do; priority requests are not an appropriate way to steer the scheduler.
- Do not rely on execution ordering among virtual threads.
- Virtual threads have no fixed affinity to a carrier.
- Thread names remain helpful for logs, though millions of thread names should not generate uncontrolled log volume.

### 10.1. Executor lifecycle

An executor creating virtual threads per task still needs closing and waiting for tasks to finish. Use `try-with-resources` where appropriate:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(this::load);
    String value = future.get();
}
~~~

In long-lived services, executors may be managed along the service lifecycle. Define shutdown, cancellation, and deadlines explicitly; do not create a new executor per request without good reason.

## 11. Cancellation, timeouts, and deadlines

Virtual threads do not change cancellation principles. Interruption remains a cooperative signal. If a task waits in an interruptible API, it can be woken up; if running CPU-bound code or a native call ignoring interrupts, the task needs its own stopping mechanism.

~~~java
Future<Response> future = executor.submit(this::callRemote);

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException e) {
    future.cancel(true);
    throw e;
}
~~~

A timeout on a `Future` does not automatically guarantee the downstream system stopped processing. Propagate deadlines to HTTP clients/database drivers if supported, and close or cancel resources per library contracts.

Across a chain of dependencies, use an overall deadline rather than setting a full separate timeout for every step. If each step is allowed 500 ms, three sequential steps can push total latency beyond 1.5 seconds. Compute remaining time from a monotonic deadline.

## 12. Observing virtual threads and pinning

Do not evaluate virtual threads solely by thread counts in a traditional thread dump. Use virtual-thread-aware tools and matching JDK events.

### 12.1. Java Flight Recorder

JFR can provide events such as:

- `jdk.VirtualThreadStart`.
- `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned`.
- `jdk.VirtualThreadSubmitFailed` on versions providing this event.
- Thread CPU load, socket I/O, monitor contention, and other runtime events.

Event lists and default settings vary across JDKs. Inspect metadata before relying on an event:

~~~shell
jfr metadata recording.jfr
jfr summary recording.jfr
~~~

You can record a profile session:

~~~shell
jcmd <pid> JFR.start name=virtual-thread-analysis settings=profile duration=120s filename=virtual-thread-analysis.jfr
~~~

Then filter events if present in the recording:

~~~shell
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadStart,jdk.VirtualThreadEnd virtual-thread-analysis.jfr
~~~

`VirtualThreadPinned` events can provide stacks and pinning durations, depending on version and settings. Seeing no events does not prove absence of pinning: the recording might not have enabled the event, the recording threshold might not match, or the JDK might not provide that event.

### 12.2. Thread dumps

You can use virtual-thread-specific diagnostic commands if supported by the JDK:

~~~shell
jcmd <pid> help Thread.dump_to_file
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Syntax, format, and virtual-thread listing support depend on the JDK. Check help on the running process. JSON thread dumps can hold vast numbers of threads; control timing, storage, and file processing.

Thread dumps help locate waiting virtual threads, task stacks, lock owners, and execution states. JFR adds timelines and durations; read both sources alongside application metrics.

### 12.3. Metrics to monitor

- Live virtual threads and running task count.
- Carrier count and carrier CPU utilization.
- Pinning event count and total pinning duration.
- Queue depth and wait times in database/HTTP pools.
- Requests waiting on semaphores or rate limiters.
- Heap occupancy, allocation rate, and GC pauses.
- p50/p95/p99 latency, timeouts, and error rates.
- CPU quota and throttling inside containers.

An application with hundreds of thousands of waiting virtual threads can operate normally if heap and downstream systems are controlled. A high thread count alone does not prove a leak or a blocked scheduler.

## 13. Migrating platform-thread applications to virtual threads

Do not replace every `ExecutorService` with a virtual-thread executor in one shot and draw performance conclusions from a single test. Migrate along workload boundaries:

1. Identify which pools primarily handle blocking I/O.
2. Identify which pools bound CPU or protect resources.
3. Verify whether libraries support virtual threads and interrupts/timeouts.
4. Locate `synchronized` held across blocking operations on JDK 21–23.
5. Audit native/foreign calls and `ThreadLocal`.
6. Switch one representative workload to thread-per-task.
7. Keep connection, rate, and concurrency limits at resource boundaries.
8. Measure throughput, latency, heap, CPU, GC, and pinning.
9. Expand incrementally and watch errors/timeouts.

### 13.1. Do not delete every pool

Several pools still play vital roles:

- CPU executors limiting parallel compute tasks.
- Database connection pools limiting connections.
- HTTP connection pools managing connections and per-client limits.
- Schedulers managing periodic tasks.
- Executors for native calls limiting calls that can pin carriers.

Virtual threads change how task concurrency is represented. They do not eliminate the need to bound resources and schedule specialized workloads.

### 13.2. Auditing third-party libraries

Legacy libraries may:

- Block inside native methods.
- Use `ThreadLocal` to cache large buffers.
- Assume stable thread identity.
- Hold monitors during I/O.
- Use overly broad `synchronized` or locks.
- Fail to respond to interrupts or timeouts.

You do not need to discard a library immediately upon spotting these patterns. Measure on your exact JDK and workload, then choose whether to upgrade, configure, or isolate blocking parts.

## 14. Benchmarking virtual threads fairly

A flawed benchmark can lead to inverted conclusions. In particular, comparing a 200-platform-thread pool against one million virtual threads without keeping the same workload, connection limits, and CPU quota is meaningless.

Principles:

- Use a representative workload with I/O wait times matching production.
- Keep database, HTTP, and rate-limiter limits identical.
- Use the same CPU quota, heap size, JDK, and collector.
- Include warmup and multiple runs.
- Measure throughput, p95/p99, CPU, heap, allocation, and GC.
- Record concurrent task counts, carrier counts, and pinning.
- Separate CPU-bound and I/O-bound tests.
- Do not use `Thread.sleep` as a full proxy for network/database if the goal is measuring stacks, drivers, or connection pools.

### 14.1. Benchmark questions to answer

| Metric | What to understand |
|---|---|
| Throughput | Are more requests processed? |
| p95/p99 latency | Did tail latency improve or worsen? |
| CPU usage | Did thread overhead drop, or did scheduling simply rise? |
| Heap/GC | Do many virtual threads and request contexts increase heap pressure? |
| Carrier utilization | Are carriers pinned or running CPU-bound tasks too long? |
| Downstream saturation | Are database/HTTP services getting overloaded? |
| Timeouts/errors | Does high concurrency raise errors and retries? |

A system might boost throughput via virtual threads yet overload downstream services because a platform thread pool previously capped requests accidentally. That is not a reason to revert to a costlier thread model; it is a signal to set explicit concurrency limits at resource boundaries.

## 15. Example model choices for three services

### 15.1. REST service calling multiple dependencies

Characteristics:
- Each request calls a database and two HTTP services.
- Most time is spent on network waits.
- High request concurrency is needed.

Starting choice: virtual thread per request. Keep connection pools, timeouts, rate limiters, and bulkheads for each dependency. Measure pinning if running JDK 21–23 or using native clients.

### 15.2. Image-processing service

Characteristics:
- Each task performs decode, resize, and encode.
- CPU consumption is nearly continuous.
- Worker count should track CPU and memory bandwidth.

Starting choice: bounded platform thread pool or dedicated compute executor. Virtual threads do not add cores; spawning thousands of virtual threads for heavy computations may merely increase runnable queues and memory overhead.

### 15.3. Worker reading messages and calling an API

Characteristics:
- Worker receives a message, calls an API, and waits for response.
- Includes a brief CPU processing step.
- Broker and downstream have limits.

Starting choice: virtual thread per message or work unit, while capping in-flight messages to match broker/downstream capacity. If the transform step is heavy, move it to a separate CPU executor.

## 16. Final decision table

| Question | If yes | Recommended direction |
|---|---|---|
| Do tasks mostly wait on I/O or supported synchronizers? | Yes | Prefer trying virtual threads |
| Need thousands or tens of thousands of concurrent tasks? | Yes | Virtual threads usually fit |
| Do tasks continuously consume CPU? | Yes | Use a bounded platform thread pool |
| Does a native library require OS thread affinity? | Yes | Test thoroughly; consider isolating on platform threads |
| Need to limit database/downstream access? | Yes | Use connection pools, semaphores, or rate limiters |
| Does code hold `synchronized` while blocking? | Yes | Check JDK; JDK 21–23 can pin, JDK 24 handles monitor pinning |
| Do `ThreadLocal`s hold large objects? | Yes | Assess total memory as virtual thread count rises |
| Lack metrics on pinning and latency? | Yes | Collect JFR/metrics before tuning the scheduler |

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Virtual threads are faster than platform threads in every workload | The main benefit is scalability for many waiting tasks; CPU-bound work does not speed up automatically |
| A virtual thread always holds one OS thread | Virtual threads are multiplexed onto carriers and can unmount |
| Virtual threads use no CPU | When running, they consume CPU through carriers |
| Creating millions of virtual threads is always free | Every thread and task still has stack state, objects, context, and resources |
| Virtual threads solve database connection limits | Connection pools and downstream services still need limits |
| Virtual threads should be pooled like platform threads | Usually create one virtual thread per task; bound resources where used |
| Every blocking call unmounts | Native/foreign calls and unintegrated APIs can hold carriers |
| `synchronized` always pins virtual threads on every JDK | JDK 24 addresses monitor pinning via JEP 491; JDK 21–23 requires attention |
| JDK 24 eliminates all pinning | Native/foreign calls and special cases still require inspection |
| Virtual threads always run on the same carrier | The scheduler can remount them onto different carriers |
| `ThreadLocal` is always cheap because virtual threads are light | Values in `ThreadLocal` still consume heap per thread |
| Raising scheduler parallelism creates extra CPU | More carriers do not increase CPU quota or core count |
| High virtual thread count equals a thread leak | Must inspect lifecycle, states, heap, progress, and pending tasks |

## 18. Selection and rollout workflow

Before choosing a thread model for a service:

1. **Classify workload:** ratios of CPU, I/O wait, lock wait, and native calls.
2. **Measure actual concurrency:** concurrent requests/tasks, wait times, and tail latency.
3. **Identify limiting resources:** CPU, database, HTTP, file descriptors, heap, and rate limits.
4. **Check JDK:** virtual threads are stable from Java 21; pinning behavior differs between JDK 21–23 and JDK 24+.
5. **Audit dependencies:** native calls, `ThreadLocal`, `synchronized`, and interrupt support.
6. **Choose model:** virtual threads for high I/O-bound concurrency; bounded platform pools for compute-bound or native workers.
7. **Add backpressure:** connection pools, semaphores, bounded queues, rate limiters, and deadlines.
8. **Pilot rollout:** switch a rollback-safe endpoint or worker group.
9. **Observe:** JFR, thread dumps, CPU, heap, GC, pinning, p95/p99, and downstream metrics.
10. **Expand:** scale up only when results improve and dependencies stay within limits.

## 19. Takeaways

- Platform threads map nearly one-to-one to OS threads; virtual threads are multiplexed by the JVM onto carrier platform threads.
- Virtual threads help high concurrency with many runtime-supported blocking operations.
- When a virtual thread unmounts, its carrier can run other tasks; the virtual thread keeps its own state and stack.
- CPU-bound tasks still require CPU and carriers; bounded platform pools are typically suitable for controlling compute parallelism.
- Do not pool virtual threads just to save creation cost; creating one virtual thread per task is the standard model.
- Limit databases, HTTP, file descriptors, memory, and rates at resource boundaries rather than relying on worker thread counts.
- JDK 21–23 can pin virtual threads when blocking inside `synchronized` or native/foreign calls; JEP 491 in JDK 24 addresses monitor pinning.
- JDK 24 does not eliminate all pinning and does not eliminate monitor contention.
- A virtual thread's `ThreadLocal` follows the virtual thread, yet values still consume heap; native thread-locals can bind to the carrier.
- Use JFR pinning events, virtual-thread-aware thread dumps, CPU/heap/GC, and downstream metrics to evaluate.
- Choose a thread model based on workload, resource limits, and measurements—not a blanket rule that "virtual is always better."

When choosing between platform threads and virtual threads, start by asking whether tasks consume CPU or spend most of their time waiting. Virtual threads let you express many waiting tasks with a thread-per-task model; platform thread pools remain the right tool for bounding CPU-bound work or native libraries. Combining that choice with backpressure and proper measurement helps services scale concurrency while keeping latency and resources within bounds.
