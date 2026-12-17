# Comparing Platform Threads and Virtual Threads Under Resource Limits

Platform threads and virtual threads are both Java threads that applications can use to execute tasks, yet they have different resource management models. A platform thread typically stays bound to an OS thread for most of its lifetime; a virtual thread is managed by the JVM and can be mounted onto a platform thread (carrier) while executing, then unmounted when performing JVM-supported blocking operations.

Virtual threads help the thread-per-task model scale cleanly for workloads heavy in waiting operations such as sockets, databases, or file I/O. However, virtual threads do not add CPU cores, do not automatically increase database connection counts, and do not remove file descriptor limits, memory limits, or downstream rate limits. If an application spawns thousands of tasks that all wait on a 50-connection pool, the true limit remains 50 connections.

This lab compares platform threads against virtual threads under the same workload, then places resource limits at the right boundaries: capping accepted in-flight requests, capping concurrent calls to dependencies, timeouts, backpressure, and telemetry. You will observe scheduler/carriers, blocking, pinning by JDK version, heap/native memory, and latency as load increases.

## 1. How Do Platform Threads and Virtual Threads Differ?

### 1.1. Platform Threads

A platform thread is a Java thread mapped by the JVM to a native/OS thread. The OS scheduler decides which threads run on CPUs. Each thread typically requires a native stack and corresponding OS resources.

Characteristics:

- Practical concurrency is constrained by the OS, native memory, stack size, and scheduler overhead.
- A thread blocked on I/O or a monitor typically continues holding its OS thread while waiting.
- Thread pools help reuse a bounded number of threads.
- Well-suited for many CPU-bound workloads, bounded worker pools, and native/thread-affinity libraries.

### 1.2. Virtual Threads

A virtual thread is a lightweight Java thread managed by the JVM. It is not permanently bound to an OS thread. When executing Java code, a virtual thread is mounted onto a platform thread called a **carrier thread**. When performing a JVM-supported blocking operation, the virtual thread can unmount from its carrier so the carrier can run another virtual thread.

~~~mermaid
flowchart TD
    V1["Virtual thread A"] --> M["JVM scheduler"]
    V2["Virtual thread B"] --> M
    V3["Virtual thread C"] --> M
    M --> C1["Carrier platform thread 1"]
    M --> C2["Carrier platform thread 2"]
    C1 --> CPU1["CPU core / OS scheduler"]
    C2 --> CPU2["CPU core / OS scheduler"]
    V1 -. "supported blocking: unmount" .-> M
~~~

This diagram illustrates multiplexing many virtual threads onto a pool of carriers. A virtual thread does not own a fixed carrier; a carrier can run many different virtual threads over time.

Characteristics:

- Significantly more virtual threads can be created than platform threads in many I/O-bound workloads.
- When a virtual thread unmounts, its carrier can execute another virtual thread while the prior task waits.
- Virtual thread stacks and states are managed by the JVM, largely stored in the heap as stack chunks as needed; they do not require a dedicated fixed-size native stack like platform threads.
- Virtual threads still consume memory, CPU, object state, and task resources.

Virtual threads were standardized in JDK 21 (JEP 444). Verify your application's minimum JDK version before adopting this API.

### 1.3. Quick Comparison

| Criterion | Platform Thread | Virtual Thread |
|---|---|---|
| Management | JVM + OS thread | JVM scheduler, mounted onto carriers |
| OS thread mapping | Typically 1:1 for lifetime | Many virtual threads share carriers |
| Creation cost | Relatively higher | Significantly lower for suitable workloads |
| Blocking I/O | Typically holds OS thread | Many JDK blocking APIs can unmount |
| CPU-bound | Runs on OS thread | Also runs on carrier; does not add cores |
| Large scale | Limited earlier by OS/native memory | Scales higher, yet still bounded by heap and dependencies |
| Thread pool | Typically pooled for reuse | Typically one virtual thread per task |
| DB/API limits | Pools and admission control | Still must be explicitly bounded by pools/semaphores/rate limiters |

## 2. Virtual Threads Are Not a New Thread Pool

A key principle is never pooling virtual threads for reuse. Virtual threads are designed around creating one thread per task and letting it terminate when the task completes.

Creating the executor:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
~~~

Each submitted task runs on its own virtual thread. This executor is not a fixed-size pool and does not automatically cap concurrent tasks.

For platform threads, a fixed pool is the familiar choice:

~~~java
try (var executor = Executors.newFixedThreadPool(100)) {
    executor.submit(() -> handleRequest());
}
~~~

If you adopt virtual threads yet wrap them in a small pool just to reuse threads, you lose the thread-per-task model's benefits and introduce unnecessary queueing. Bound the **protected resource** instead of capping virtual threads with an arbitrary pool.

## 3. Scheduler, Carriers, and Scalability

HotSpot uses a scheduler to assign virtual threads onto carrier platform threads. The default scheduler is implemented atop a ForkJoinPool whose parallelism typically relates to available processors.

Certain properties can influence the HotSpot scheduler, for example:

- `jdk.virtualThreadScheduler.parallelism`
- `jdk.virtualThreadScheduler.maxPoolSize`

These are HotSpot implementation properties and may change across JDKs. Do not tune them to turn virtual threads into a business-concurrency cap. Measure carrier utilization, CPU, and actual blocking types first.

### 3.1. When a Virtual Thread Blocks

With a JVM-supported blocking operation, a virtual thread can unmount:

1. The virtual thread calls a blocking API such as supported socket I/O or `Thread.sleep()`.
2. The JVM saves the necessary state of the virtual thread.
3. The virtual thread unmounts from its carrier.
4. The carrier returns to the scheduler to run another virtual thread.
5. Once the operation finishes, the virtual thread becomes eligible to remount and resume.

This lets workloads with thousands of waiting tasks run atop a much smaller number of carriers.

### 3.2. When a Virtual Thread Does Not Block

If a virtual thread performs continuous computation, it keeps occupying its carrier while running. Virtual threads do not make computation run faster than available CPU cores allow.

CPU-bound workload example:

~~~java
long result = 0;
for (long i = 0; i < 1_000_000_000L; i++) {
    result += i * 31;
}
~~~

Running thousands of copies of this loop on virtual threads creates zero extra CPU capacity. It can force the scheduler to juggle more tasks while total throughput stays capped by CPU.

For CPU-bound tasks, a fixed platform-thread pool sized according to measured CPU availability is typically an appropriate baseline. For I/O-bound tasks, virtual threads can raise concurrency without allocating an OS thread per request.

## 4. Blocking, Pinning, and JDK Versions

Not every blocking operation allows a virtual thread to unmount. When a virtual thread cannot unmount while waiting, its carrier remains pinned; this is called **pinning**.

### 4.1. JDK 21 through JDK 23

On HotSpot releases prior to JDK 24, two common cases can pin a virtual thread:

- Blocking while executing inside a `synchronized` method or block and holding a monitor.
- Executing inside a native method or certain native/foreign calls.

If many virtual threads pin carriers for long intervals, the scheduler can run short of carriers to execute other virtual threads. This erodes much of the scalability benefit of virtual threads.

### 4.2. JDK 24 and Newer

JEP 491 in JDK 24 changed how monitors are managed so virtual threads can unmount when blocking inside `synchronized` methods/blocks in cases that previously pinned. This eliminates most intrinsic-monitor pinning cases.

Native methods and foreign functions can still pin virtual threads because the JVM cannot always detach native execution state from a carrier. Further details still depend on the JDK and implementation.

Therefore, when reading pinning warnings, always note the JDK vendor and version. Never apply conclusions from JDK 21–23 blindly to JDK 24+ without verification.

### 4.3. Reducing Pinning

- Prefer upgrading to a JDK with appropriate support when application and dependencies allow.
- On JDK 21–23, avoid holding monitors across long blocking operations.
- Shorten synchronized critical sections.
- Avoid invoking blocking native/foreign code from virtual threads when alternatives exist.
- Audit third-party libraries for holding monitors during I/O.
- Use JFR to verify whether pinning is actually significant.

Do not reflexively replace every `synchronized` with `ReentrantLock`. On JDK 24+, monitor pinning has been addressed; lock choice should rest on semantics, contention, and timeout/interruptibility needs.

## 5. Resource Limits Still Apply

Virtual threads reduce the cost of waiting threads, yet they do not eliminate the resources tasks consume.

| Resource | Real Limit | Protection |
|---|---|---|
| Database connections | Connection pool size, DB capacity | Pool, semaphore, timeout |
| HTTP connections | Connection pool, remote capacity | Connection limits, per-host limits |
| File descriptors | OS process limit | Connection/file lifecycle, admission control |
| Memory per request | Heap, buffers, payloads, context | Request size limit, bounded in-flight work |
| Downstream rate | API quota, service capacity | Rate limiter, retry budget |
| CPU | Core count, container quota | CPU pool, admission control, load shedding |
| Native memory | Direct buffers, TLS, native libraries | Pool sizing, metrics, process memory budget |
| Queues | Heap and latency budget | Bounded queues, backpressure |

An application can spawn 100,000 virtual threads, yet it cannot open 100,000 database connections if the pool holds 100 connections and the DB saturates even earlier.

## 6. Concurrency vs. Parallelism

- **Concurrency:** multiple tasks making progress over a time period, interleaving waiting and running.
- **Parallelism:** multiple tasks executing simultaneously across multiple CPU cores.

Virtual threads make high-concurrency models easier to scale for I/O-bound work. They do not increase parallelism for CPU-bound code.

Examples:

- 10,000 requests waiting on remote responses: virtual threads can give each request its own execution flow without 10,000 OS threads.
- 10,000 requests computing CPU-intensive hashes: core count and CPU quota remain the primary bottleneck.

Never treat live virtual thread count as a direct proxy for throughput. Measure active work, queues, wait durations, CPU, and dependency utilization.

## 7. Limiting Concurrency at the Right Boundaries

Distinguish at least two kinds of limits:

1. **Admission control:** caps total system-wide in-flight requests/tasks accepted concurrently to protect heap, queues, and latency.
2. **Resource concurrency limit:** caps concurrent operations hitting a specific resource such as a DB connection or downstream API.

A semaphore placed inside a task caps concurrent DB operations, yet it does not cap how many virtual threads are created and left waiting on that semaphore. Under uncontrolled ingress load, tens of thousands of waiting virtual threads can still retain request contexts, payloads, and stack state in the heap.

### 7.1. Admission Control Before Submission

Example capping total accepted in-flight tasks:

~~~java
import java.util.concurrent.*;

final class RequestDispatcher {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(500);

    void submit(Runnable requestTask) {
        if (!inFlight.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Too many requests in flight");
        }

        try {
            executor.submit(() -> {
                try {
                    requestTask.run();
                } finally {
                    inFlight.release();
                }
            });
        } catch (RuntimeException e) {
            inFlight.release();
            throw e;
        }
    }

    void close() {
        executor.close();
    }
}
~~~

Permits are acquired prior to submission, capping total accepted tasks at 500. In real applications, decide how to return HTTP 429/503, retry timings, and shutdown lifecycles. If the executor is closed or submission fails, the permit is released.

This is an illustrative example. Server frameworks may already provide admission control, request limits, or lifecycles; avoid layering two overlapping limits without understanding their semantics.

### 7.2. Capping a Specific Resource with a Semaphore

Example allowing at most 40 concurrent dependency calls:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class RemoteGateway {
    private final Semaphore permits = new Semaphore(40);

    Response callRemote(Request request) throws Exception {
        if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException(
                    "Remote capacity is exhausted");
        }

        try {
            return performRemoteCall(request);
        } finally {
            permits.release();
        }
    }
}
~~~

The semaphore protects the dependency, not overall ingress. If 5,000 virtual threads invoke this method, at most 40 enter the remote call concurrently while the rest wait on permits. Upstream admission control is still necessary to bound waiting tasks.

### 7.3. When a Connection Pool Already Exists

A connection pool already bounds active connections. You do not always need a second semaphore with the exact same limit. Inspect:

- Pool maximum size.
- Connection acquisition timeout.
- Pool pending/awaiting count.
- DB server capacity.
- Transaction duration.
- Retries and connection leaks.

A separate semaphore can help enforce a stricter cap than the pool or partition quotas by tenant/operation. However, two inconsistent limits can create double queueing and hard-to-explain latency.

## 8. Timeouts, Deadlines, and Cancellation

Virtual threads make waiting cheaper to scale, yet unbounded waits still retain task state and request context. Every external boundary should enforce an appropriate timeout or deadline.

### 8.1. Layered Timeouts

Example for a request with a 2-second deadline:

- Admission wait: up to 100 ms.
- Connection acquisition: up to 200 ms.
- Remote call: up to remaining deadline budget.
- Retry: only if time budget remains.

Do not set independent timeouts per layer without tracking the total deadline. A request waiting 2 seconds at every layer can stretch multiple times beyond the intended deadline.

### 8.2. Interruption

Virtual threads support interruption under Java thread semantics. Supported JDK blocking operations respond to interrupts by ending the wait and throwing `InterruptedException` or an appropriate exception.

When catching `InterruptedException`, unless propagating interruption via another API, usually restore the interrupt flag:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Never swallow an interrupt and keep waiting indefinitely. Ensure resources are released inside `finally` or try-with-resources.

### 8.3. Cancellation Is Not Forcibly Killing a Thread

`Future.cancel(true)` or interruption asks a task to stop cooperatively. Code that ignores interrupts or sits in uninterruptible native calls may keep running. Build cancellation paths and timeouts into dependency clients.

## 9. Memory and Thread Count

Platform threads typically require native stack reservations and OS resources. Virtual threads have a significantly smaller footprint in many scenarios, yet tens or hundreds of thousands of virtual threads still carry cost.

Memory factors for virtual threads:

- Thread objects and scheduler state.
- Stack chunks when running or suspended.
- Local variables still reachable on the stack.
- ThreadLocal/InheritableThreadLocal values.
- Request context, payloads, and object graphs.
- Futures, callbacks, and queue entries.

### 9.1. ThreadLocal

Virtual threads support `ThreadLocal`, yet per-thread large-cache patterns become very expensive when creating many virtual threads.

Avoid:

- Attaching large buffers to ThreadLocals on every request thread.
- Using ThreadLocal as a global cache.
- Retaining request context after tasks finish.
- Using InheritableThreadLocal to copy large object graphs unnecessarily.

Whenever data can be passed explicitly via method parameters or context scopes, consider doing so. Scoped Values were introduced across newer JDK releases; check support status and API stability for your baseline before adopting.

### 9.2. Stacks and Local Variables

Virtual threads can unmount and preserve stack state on the heap. Local variables referencing large payloads keep those payloads alive while the thread waits. Hence, waiting virtual threads are not free.

Release references early when no longer needed, avoiding holding entire request bodies inside stack frames awaiting remote responses.

## 10. Lab — Comparing Platform Threads and Virtual Threads

The experiment below simulates an I/O-bound workload: each task sleeps 25 ms while a semaphore limits concurrent downstream operations to 100. We compare a fixed pool of 100 platform threads against a virtual-thread-per-task executor.

Example requires JDK 21 or newer:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class ThreadModelComparison {
    private static final int TASKS = 5_000;
    private static final int DOWNSTREAM_LIMIT = 100;

    private static void run(
            String label,
            ExecutorService executor) throws Exception {

        Semaphore downstream = new Semaphore(DOWNSTREAM_LIMIT);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        AtomicInteger virtualTasks = new AtomicInteger();
        Future<?>[] futures = new Future<?>[TASKS];

        long started = System.nanoTime();

        for (int i = 0; i < TASKS; i++) {
            futures[i] = executor.submit(() -> {
                if (Thread.currentThread().isVirtual()) {
                    virtualTasks.incrementAndGet();
                }

                boolean acquired = false;
                try {
                    downstream.acquire();
                    acquired = true;

                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);

                    // Simulate a waiting I/O operation.
                    Thread.sleep(25);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    if (acquired) {
                        active.decrementAndGet();
                        downstream.release();
                    }
                }
            });
        }

        for (Future<?> future : futures) {
            future.get();
        }

        long elapsed = System.nanoTime() - started;
        System.out.printf(
                "%s: tasks=%d, elapsed_ms=%.1f, "
                + "peak_downstream=%d, virtual_tasks=%d%n",
                label,
                TASKS,
                elapsed / 1_000_000.0,
                peak.get(),
                virtualTasks.get());
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService platform =
                     Executors.newFixedThreadPool(100)) {
            run("platform", platform);
        }

        try (ExecutorService virtual =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            run("virtual", virtual);
        }
    }
}
~~~

Compile and run:

~~~bash
javac ThreadModelComparison.java
java ThreadModelComparison
~~~

### 10.1. Reading the Output

- Both modes keep `peak_downstream` at or below 100.
- The platform executor uses at most 100 worker platform threads.
- The virtual executor creates one virtual thread per submitted task.
- Virtual threads waiting on permits or `Thread.sleep()` can unmount from carriers on supported operations.
- Elapsed time depends on machine, JDK, scheduler, and load; there is no single fixed number to expect.

This experiment illustrates the model; it does not prove virtual threads are always faster. With a semaphore limit of 100 and a simulated 25 ms operation, dependency capacity is the primary throughput cap. If the workload were CPU-bound, results would look very different.

### 10.2. Limitations of the Example

- `Thread.sleep()` simulates waiting; it does not replace real network/database I/O.
- The Future array and 5,000 tasks introduce heap overhead; do not submit unboundedly in production.
- A single shared semaphore simulates one dependency quota.
- It does not measure request p99, CPU throttling, GC, or real connection pools.
- Never draw general performance conclusions from a single run.

## 11. Extended Lab — Independent Admission and Downstream Limits

Modify the experiment to enforce two semaphores:

- `inFlightLimit`: caps total accepted requests, e.g., 500.
- `downstreamLimit`: caps active dependency operations, e.g., 40.

Processing flow:

~~~mermaid
flowchart TD
    A["Request arrives"] --> B{"Admission permit available?"}
    B -- "No" --> R["Reject / load shed"]
    B -- "Yes" --> C["Create task"]
    C --> D{"Downstream permit available?"}
    D -- "Not yet" --> W["Wait with timeout"]
    D -- "Yes" --> E["Call dependency"]
    E --> F["Release downstream permit"]
    W --> D
    F --> G["Complete task"]
    G --> H["Release admission permit"]
~~~

Key points:

- The admission permit is acquired before submitting the task.
- The downstream permit is acquired only when the task is ready to use the dependency.
- Every permit must be released inside `finally`.
- If submission fails, release the admission permit immediately.
- When permits are unavailable, the system must wait with a bound or reject cleanly.

Do not hold a downstream permit while executing work unrelated to the dependency. Never hold a monitor while waiting on a semaphore.

## 12. Virtual Threads with Server Request-per-Thread

One benefit of virtual threads is writing synchronous code in familiar control flow:

~~~java
Response handle(Request request) {
    User user = userService.load(request.userId());
    Account account = accountService.load(user.accountId());
    return remoteClient.fetch(account.reference());
}
~~~

With virtual threads, supported blocking calls yield the carrier while waiting. Code stays sequential and easier to debug than many callback chains, yet every request still needs timeouts, cancellation, and resource limits.

### 12.1. Not Every Task Needs to Be a Virtual Thread

Keep platform thread pools for:

- CPU-bound work requiring bounded parallelism.
- Native libraries with thread affinity or virtual-thread incompatibility.
- Components needing explicit worker caps.
- Long-running tasks holding carriers or specialized native resources.

Use virtual threads for:

- Request-per-thread workloads with heavy blocking I/O.
- Many independent tasks waiting on remote responses.
- High-concurrency workloads with relatively low CPU per task.

Both models can coexist inside one application.

## 13. Thread Pinning and JFR

To detect pinning on supporting JDKs, capture JFR:

~~~bash
jcmd <pid> JFR.start name=virtual-thread-check settings=profile duration=2m filename=virtual-thread-check.jfr
~~~

In JMC, inspect the `jdk.VirtualThreadPinned` event if present in your JDK/recording settings:

- Which thread was pinned.
- Event duration.
- Stack trace at the pinning site.
- Event frequency and time range.

On some JDK 21–23 releases, the diagnostic option `-Djdk.tracePinnedThreads=full` prints stacks when pinning is detected. This is a version-dependent diagnostic tool; check documentation for your running JDK and avoid leaving verbose logging enabled long-term in production.

JDK 24+ alters monitor pinning per JEP 491. Remaining pinning events should be analyzed per your exact runtime; native/foreign calls remain an area to watch.

## 14. Thread Dumps with Virtual Threads

Traditional thread dumps can become unwieldy when a process hosts massive numbers of virtual threads. On JDK 21+, use the dedicated command:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
~~~

Check syntax:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

Command availability and format depend on the JDK. Dump files can grow large when many virtual threads exist; store and handle them carefully.

When analyzing:

- Locate virtual threads waiting on dependencies or semaphores.
- Identify stack frames retaining payloads/context while waiting.
- Group by endpoint/task name if threads are meaningfully named.
- Look for pinned threads if dump/JFR provides matching data.
- Correlate with executor, connection pool, and queue metrics.

Do not merely count total threads. Thousands of waiting virtual threads can be completely normal when admission and memory are controlled; a few dozen platform threads blocked on a critical resource can stall a service completely.

## 15. Observing with Metrics

To compare both models, collect the same metric set:

| Category | Metrics |
|---|---|
| Request | In-flight requests, arrival rate, rejections, timeouts |
| Latency | p50, p95, p99, and queue wait |
| Executor | Active workers, queued tasks, task completions |
| Virtual threads | Live virtual thread count, start/end, pinning if available |
| CPU | Process CPU, container throttling, carrier utilization |
| Memory | Heap used/after-GC, RSS, native memory |
| GC | Pause count/duration, allocation rate, live set |
| Dependency | Active/pending connections, pool wait, remote latency |
| OS | File descriptors, socket count, thread count |

Metrics must share a synchronized time base to align with JFR. Never use thread count as the sole proxy for concurrency or throughput.

### 15.1. Bottleneck Signals at Each Layer

- Virtual threads climbing rapidly while heap climbs: missing admission control or heavy request contexts.
- Pending DB acquisitions rising while active connections hit pool max: database pool is the bottleneck.
- CPU near quota while latency rises even without I/O waits: CPU-bound or throttling.
- Long pinning events and carrier exhaustion: check native/foreign calls or older JDKs holding monitors across blocking calls.
- File descriptors nearing limit: cap connections/sockets and close resources properly.
- Queues growing continuously: offered load exceeds capacity; add backpressure/load shedding.

## 16. Fair Benchmarking

Comparing platform and virtual threads requires equivalent workloads. Hold constant:

- JDK vendor/version/build.
- CPU model, core count, and container quota.
- Heap size, GC, and JVM flags.
- Application build and dependencies.
- Input/payload distribution.
- Request rate, concurrency, and duration.
- Database/API capacity.
- Timeouts, retries, and connection pools.
- JFR/logging settings.

### 16.1. Do Not Compare Single Runs

Run multiple trials and alternate test order to reduce warm-up, cache, and host noise bias. Record latency/throughput distributions, not just averages. For micro-level benchmarks, consider JMH; for end-to-end services, use load generators and system metrics.

### 16.2. Separating CPU-Bound and I/O-Bound Workloads

Create at least two test classes:

1. **I/O-bound:** tasks waiting on sockets/databases or simulated blocking of steady duration.
2. **CPU-bound:** tasks executing continuous computation without blocking.

Virtual threads typically show clearer advantages on high-concurrency I/O-bound workloads. For CPU-bound workloads, core count and CPU quota govern most throughput; a properly sized platform pool may be simpler and more effective.

### 16.3. Do Not Increase Load Unboundedly

A load test must apply controlled offered load. Step up request rate gradually and observe where:

- p99 begins climbing sharply.
- Queue/pending counts grow.
- Rejections/timeouts appear.
- CPU, heap, or dependencies hit thresholds.

The saturation point reveals real capacity. Virtual threads allow accepting more concurrent tasks, yet without load shedding they can turn an obvious bottleneck into a massive pile of waiting tasks in the heap.

## 17. Common Design Mistakes with Virtual Threads

### 17.1. Using Virtual Threads Instead of Semaphores

Mistake: spawning a virtual thread per request and letting all of them hit the database concurrently.

Consequence: DB connection pool exhausts, pending acquisitions spike, requests retain contexts on the heap, and latency rises.

Fix: keep virtual threads for the request-per-task model while enforcing limits via connection pools, semaphores, rate limiters, and admission control.

### 17.2. Creating Unbounded Queues

The virtual-thread-per-task executor spawns a thread for every submitted task. It does not bound waiting tasks. If producers outpace consumers, memory and latency still climb.

Fix: bounded ingress, admission semaphores, bounded queues at appropriate boundaries, timeouts, and load shedding.

### 17.3. Holding Monitors Across Blocking Calls

On JDK 21–23, this can pin carriers. On JDK 24+, monitor pinning is improved, yet long critical sections still create thread contention.

Fix: do not hold locks while making network/DB calls or waiting on futures unless state protection strictly requires it.

### 17.4. Using ThreadLocal as a Large Cache

With massive numbers of virtual threads, per-thread caches multiply memory by request count.

Fix: use explicitly scoped and bounded caches; clear context; favor immutable data or explicitly passed context objects.

### 17.5. Assuming Virtual Threads Solve CPU Saturation

Virtual threads add zero CPU cores. If tasks compute continuously, they still occupy carriers and the scheduler cannot push more CPU instructions than physical capacity allows.

Fix: profile hot paths, optimize algorithms, bound CPU parallelism, and check container throttling.

## 18. Capstone Scenario: I/O-Heavy Service with a Low-Quota Database

Suppose a service receives 4,000 concurrent requests. Each request:

1. Reads user context.
2. Queries the database.
3. Calls an HTTP dependency.
4. Combines results and returns a response.

The database permits only 60 connections from this service; the HTTP dependency has a quota of 150 concurrent requests.

### 18.1. Design Questions

- Should you spawn one virtual thread per request?
- Where should the admission limit sit?
- Do DB and HTTP need independent quotas?
- How long should connection waits be bounded?
- If dependencies overload, return errors or queue?
- How much memory do payloads/request contexts retain?

### 18.2. A Bounded Design

~~~mermaid
flowchart TD
    A["HTTP ingress"] --> B{"In-flight < 500?"}
    B -- "No" --> X["Reject / 503"]
    B -- "Yes" --> C["Virtual thread per request"]
    C --> D{"DB permit < 60?"}
    D -- "No" --> W1["Wait with deadline"]
    D -- "Yes" --> E["DB call"]
    E --> F["Release DB permit"]
    F --> G{"HTTP permit < 150?"}
    G -- "No" --> W2["Wait with deadline"]
    G -- "Yes" --> H["HTTP call"]
    H --> I["Release HTTP permit"]
    I --> J["Response"]
    W1 --> D
    W2 --> G
~~~

The numbers 500/60/150 are purely illustrative. Actual capacities must come from load testing, memory budgets, pool sizing, and dependency quotas.

### 18.3. Investigation Steps When p99 Rises

1. Check in-flight requests and rejections.
2. Check pending DB acquisitions and active connections.
3. Check HTTP dependency latency/quotas.
4. Check waiting virtual thread counts and retained heap.
5. Capture JFR to inspect pinning, thread parks, CPU, and GC.
6. Take appropriate thread dumps to inspect waiting stacks.
7. Cross-check timeouts/deadlines and retries.
8. Identify the bottleneck before raising concurrency.

If the DB pool is saturated, raising virtual thread counts will not fix the problem. You may need tighter admission control, shorter transactions, query optimization, or controlled DB capacity expansion.

## 19. Operational Checklist

- [ ] Verified JDK supports virtual threads (JDK 21+).
- [ ] Classified workload as CPU-bound vs. I/O-bound.
- [ ] Measured baseline platform-thread implementation.
- [ ] Measured virtual-thread implementation under identical workload.
- [ ] Placed admission limits before spawning excessive tasks.
- [ ] Bounded DB/API/socket concurrency independently.
- [ ] Enforced timeouts/deadlines on all dependency waits.
- [ ] Released permits in `finally` even on exceptions/interrupts.
- [ ] Verified queues and pending counts do not grow unboundedly.
- [ ] Audited ThreadLocal usage and per-request memory.
- [ ] Checked pinning behavior for the target JDK version.
- [ ] Captured JFR/thread dumps during problem windows.
- [ ] Measured CPU throttling, heap, RSS, and file descriptors.
- [ ] Executed controlled load tests and recorded p95/p99.
- [ ] Implemented load shedding and cancellation policies.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Virtual threads are just smaller OS threads | Virtual threads are JVM-managed and multiplexed onto carrier platform threads |
| 100,000 virtual threads run in parallel on 100,000 cores | Parallelism remains limited by CPU cores and scheduler |
| Virtual threads make CPU-bound code faster | They primarily improve concurrency for workloads with blocking |
| `newVirtualThreadPerTaskExecutor()` caps task count | It creates a virtual thread per task and is not a fixed-size pool |
| Connection pools can be removed with virtual threads | DB/API/sockets still have their own capacities and quotas |
| A semaphore inside tasks caps total accepted requests | It only caps the protected section; waiting tasks can still be spawned |
| Thousands of virtual threads use zero memory | Threads, stack chunks, locals, contexts, and task state still consume heap |
| Platform thread pools are always obsolete | Pools remain well-suited for CPU-bound work and deliberate worker caps |
| Every blocking call unmounts | Native/foreign calls and certain JDK-dependent cases can pin carriers |
| synchronized always pins virtual threads in every JDK | JDK 24 improved monitor pinning via JEP 491 |
| Replacing synchronized with ReentrantLock is always better | Base choices on semantics, contention, and JDK version |
| ThreadLocal has identical cost with many virtual threads | Per-virtual-thread caches can multiply memory rapidly |
| Raising scheduler parallelism solves DB bottlenecks | DB connections/quotas remain separate limits |
| Low thread count means a healthy system | Queues, wait durations, CPU, memory, and dependency metrics describe capacity |
| One benchmark proves virtual threads are faster | Equivalent workloads, multiple runs, and distribution analysis are required |

## Takeaways

Platform threads are typically backed by OS threads and native stacks; virtual threads are JVM-managed, mounted onto carriers while running, and able to unmount during supported blocking operations. Virtual threads scale concurrency for I/O-bound workloads, yet they add no CPU cores and do not cap submitted task counts automatically.

Sound design separates admission control from resource concurrency limits. Cap total requests before spawning excessive tasks; cap DB/API/sockets at each dependency boundary; apply timeouts, deadlines, cancellation, backpressure, and load shedding. An inner semaphore does not stop thousands of tasks from piling up if ingress has no bound.

When comparing models, hold JDK, workload, CPU quota, heap, dependency capacity, and logging identical. Measure throughput, p95/p99, queues, pending connections, CPU, heap, RSS, and file descriptors. Check pinning per JDK version: JDK 21–23 may pin when blocking inside synchronized; JDK 24 addresses monitor pinning under JEP 491, though native/foreign calls still require care. Choose platform or virtual threads based on workload traits and real resource limits rather than raw thread count alone.
