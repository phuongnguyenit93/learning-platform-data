# The Role of Java 21 Virtual Threads in I/O-Waiting Work

## 1. Why Does Data Processing Involve So Much I/O Waiting?

In **DATA_PROCESSING**, pipelines do not only run filtering, `map`, `join`, and `groupingBy` in memory. They must also **wait** for databases to return rows, enrichment APIs to respond, object storage to read data blocks, brokers to acknowledge writes, or external verification services. This wait time is often orders of magnitude longer than the CPU time needed to transform each record.

Suppose a job receives 1,000 orders and calls an API to enrich region codes. Each request takes roughly 30 ms across network and remote service, while Java's result merging takes only a tiny fraction of that time:

- **Sequential calls** force later requests to wait until earlier ones finish.
- Spawning excessive **platform threads** to block waiting increases stack, scheduler, and OS resource overhead.
- **Java 21 virtual threads** let you express each I/O-waiting task using **sequential-style blocking code**, while the JVM can suspend the virtual thread and yield its carrier platform thread to other work whenever it hits a supported blocking point.
- However, if the backend API handles only 20 concurrent requests, spawning 2,000 virtual threads **does not increase API capacity**; you still need concurrency limits and rate throttling.

**Core idea:** virtual threads help **scale the number of concurrent waiting tasks** without requiring the same number of platform threads. They **do not make individual RPCs faster, do not add CPU cores, and do not automatically provide backpressure, transactions, safe retries, or exactly-once results**.

### 1.1. Lesson Objectives

After this lesson, you will be able to:

1. Explain virtual threads, platform threads, carrier threads, and I/O waiting in Java 21.
2. Use `Executors.newVirtualThreadPerTaskExecutor()` and `Thread.startVirtualThread(...)`.
3. Choose virtual threads for **I/O-bound** workloads, distinguishing them from CPU-bound and event-loop/non-blocking models.
4. Explain when a virtual thread **unmounts**, when **pinning** occurs in Java 21, and why blocking inside `synchronized` is harmful.
5. Design **I/O concurrency bounds, timeouts, cancellation, and admission/backpressure** outside virtual thread counts.
6. Write Java 21 code for parallel enrichment, collecting `Future` results, verifying errors, and aggregating with Java Collections / Stream API.
7. Connect virtual threads to batch, micro-batch, streaming, distributed processing, checkpoints, retries, and idempotency.
8. Design fault testing, metric tracking, and production observability so virtual threads raise throughput **without breaking pipeline correctness**.

**Version scope:** stable APIs presented here target **JDK 21**. Certain execution behaviors around pinning may change in later JDK releases; the sections below always state clearly that those are properties to evaluate **in Java 21**, not claims for all future JDKs.

## 2. How Do Blocking I/O, CPU Work, and Concurrency Differ?

A thread running Java code may be:

- **Computing on CPU:** parsing data, computing hashes, normalizing strings, joining in memory, aggregating.
- **Waiting on I/O:** awaiting an HTTP response, reading a socket, executing a database driver call, or performing storage operations.
- **Waiting on synchronization:** waiting on a lock, semaphore, queue, or progress condition.
- **Sleeping or awaiting a timer:** `Thread.sleep(...)`, delay/retry backoff.

Key distinction: a task "existing" does not mean it is "using CPU."

### 2.1. Example Order Enrichment Workflow

~~~mermaid
flowchart LR
    A["Validated input / chosen revision"] --> B["Prepare request"]
    B --> C["Blocking remote I/O"]
    C --> D["Receive response and validate schema"]
    D --> E["Join/enrich onto Order"]
    E --> F["Stream filter/group/sum"]
    F --> G["Quality gate + publication"]
~~~

Step `C` may dominate wall-clock time while consuming negligible CPU. Virtual threads allow keeping many such waiting tasks alive without holding a platform thread per task **when the blocking point supports JDK unmounting**.

In `D/E/F`, CPU execution is still required. If 100 virtual threads run heavy CPU transformations concurrently, they still share the physical cores; virtual threads do not turn 8 cores into 100 cores.

### 2.2. Concurrency Is Not Parallelism

| Concept | Meaning in a Pipeline |
| --- | --- |
| **Concurrency** | Multiple tasks making progress over time, interleaved across wait periods |
| **Parallelism** | Multiple computations literally executing simultaneously on separate cores |
| **Throughput** | Requests or records completed per unit of time |
| **Latency** | Time for a single request from start to completion |
| **Outstanding requests** | Requests accepted and not yet completed |
| **Backpressure** | Mechanism slowing or pausing upstream intake when downstream is overloaded |

Virtual threads primarily lower the thread overhead of running **many concurrent blocking-style tasks**. Real gains depend on I/O implementations, remote capacity, queueing, and core count.

### 2.3. Estimating Concurrency from Throughput and Wait Time

An approximate steady-state sizing relationship is:

\[
\text{concurrent in-flight}\approx
\text{throughput}\times\text{average latency}.
\]

For instance, if a system needs 200 requests/second and each waits 0.25 seconds on average, roughly 50 concurrent I/O requests is a reasonable baseline to measure. This is **not** an SLA guarantee: tail latency, rate limits, connections, CPU, and backpressure can shift safe operating limits substantially.

A remote service allowing only 12 connections or 100 QPS remains bounded even if the JVM hosts thousands of virtual threads.

## 3. How Do Java 21 Virtual Threads Work?

### 3.1. Platform Threads vs. Virtual Threads

A **platform thread** is a `java.lang.Thread` tied to an OS-provided thread; its practical cost and limits are governed by OS/JVM stacks and schedulers.

A **virtual thread** is also a `java.lang.Thread` at the Java API level, managed by the JVM/JDK so task counts can exceed active platform threads. Virtual threads do not stay bound to a single platform thread for their entire lifetime.

Conceptual view:

~~~text
Virtual tasks (blocking-style):
  VT-01  ---- CPU ---- [waiting on I/O] ------ CPU -> done
  VT-02  ---- CPU ---------- [waiting] ------- CPU -> done
  VT-03  -------- [waiting] ----- CPU -------- CPU -> done
  VT-04  ---- CPU ---------------- [waiting] --------- done
                           |
Carrier platform threads:  [P0] [P1] ... [Pn]
                           JVM scheduler
~~~

When a virtual thread runs Java code, it is **mounted** onto a **carrier** (the platform thread executing it). Upon hitting a blocking operation integrated with the JDK virtual-thread scheduler, the virtual thread can **unmount**, preserving its continuation state and **yielding the carrier** to another virtual thread. When ready to resume, it may be mounted onto **a different carrier**; never assume a virtual thread stays on the same carrier.

**Do not infer:** that every blocking call in every library unmounts automatically. Native/foreign calls or pinned sections can hold the carrier while waiting; verify actual libraries and runtimes.

### 3.2. Virtual Threads Still Have Identity and Stack Traces

A virtual thread still supports:

- `Thread.currentThread()` and `isVirtual()` checks.
- Stack traces and exceptions like normal Java execution.
- Interruption, `join`, and standard thread APIs.
- `ThreadLocal`, though storing large values across many virtual threads can raise memory consumption.
- Naming and metadata for diagnostics.

Virtual threads are always **daemon threads** in Java 21; never rely on a still-running virtual thread to keep the JVM alive. Use `join`, `Future.get`, or structured executor shutdown lifecycles. Never try to make a virtual thread non-daemon like a platform thread.

### 3.3. "One Virtual Thread per Task" Is Not a "Virtual Thread Pool"

Virtual threads are lightweight enough to **create per logical task**, such as one request or enrichment call. Idiomatic pattern:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future =
            executor.submit(() -> blockingLookup("O01"));

    String result = future.get();
    System.out.println(result);
}
~~~

`newVirtualThreadPerTaskExecutor()` spawns a fresh virtual thread for every submitted task; it is **not a fixed pool of 8 or 32 virtual threads**. To bound concurrency against an external API or database, use a **Semaphore / admission policy / connection pool** instead of pooling a tiny set of virtual threads and mistaking that for full backpressure.

In the snippet above, `blockingLookup` is an assumed application method. A **standalone runnable** Java 21 example with full methods and data appears in Section 9.

## 4. Two Common APIs for Creating Virtual Threads in Java 21

### 4.1. Starting a Virtual Thread Directly

~~~java
Thread task = Thread.startVirtualThread(() -> {
    System.out.println(
            "Running on virtual: "
                    + Thread.currentThread().isVirtual());
});

task.join(); // Wait for task completion.
~~~

`Thread.startVirtualThread(Runnable)` creates and starts a virtual thread. This code can run inside a `main` declaring `throws InterruptedException`. When naming is helpful:

~~~java
Thread task = Thread.ofVirtual()
        .name("enrich-order-O01")
        .start(() -> doBlockingWork());

task.join();
~~~

`doBlockingWork()` is a placeholder here, not a complete program. Note that `join()` waits for lifecycle completion yet **does not propagate exceptions thrown by the `Runnable`** the way `Future.get()` wraps them in `ExecutionException`. When managing results and errors across multiple tasks, using an executor with `Future` or explicit failure propagation is much easier to verify.

### 4.2. Using `ExecutorService` and `Future`

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<Integer> f1 = executor.submit(() -> {
        Thread.sleep(50);
        return 10;
    });

    Future<Integer> f2 = executor.submit(() -> {
        Thread.sleep(50);
        return 20;
    });

    int sum = Math.addExact(f1.get(), f2.get());
    System.out.println(sum); // 30
}
~~~

In JDK 21, `ExecutorService` supports `close()` and works with `try-with-resources`; `close()` waits for tasks to complete per contract. It is not an unconditional global timeout: if a task hangs forever inside a driver unresponsive to interrupts, closing the executor can also stall.

`Future.get()`:

- Waits if the result is not yet ready.
- Throws `ExecutionException` if the `Callable` failed; inspect `getCause()`.
- Throws `InterruptedException` if the **waiting thread** is interrupted.
- Offers `get(timeout, unit)` to bound result waiting time.

**Never call `future.get()` right after each `submit()` inside the same loop** when you intend for multiple I/O tasks to wait concurrently; doing so unintentionally serializes requests. Submit a bounded batch first, then collect results or use a completion service.

### 4.3. Virtual Threads Should Not Be Pooled for Reuse

A virtual thread exits when its task completes. "Pooling virtual threads" like a small pool of platform threads undermines the **thread-per-task** model. Bound system resources at **remote request, connection, memory/queue, and time levels** rather than forcing logical tasks onto a tiny reused set of virtual workers.

## 5. Which Waiting Operations Are Good Fits?

### 5.1. Readable Blocking-Style Code

~~~java
// Illustrative snippet: synchronous HttpClient with an existing request.
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException(
            "Unexpected HTTP status " + response.statusCode());
}

String body = response.body();
~~~

With virtual threads, developers keep straightforward `try/catch`, local variables, and sequential control flow. For JDK-supported networking operations, virtual threads generally yield their carrier while waiting. Still, **underlying libraries, TLS, native code, or locking** can affect real behavior; never assume every wait unmounts solely from method names.

### 5.2. Physical I/O Still Has Real Limits

| Resource | What Do Virtual Threads Help With? | What Still Must Be Managed? |
| --- | --- | --- |
| HTTP API | Many concurrent blocking-style calls | Rate limits, connection pools, timeouts, retries |
| Database query | Reduces platform thread cost while waiting | Connection pool, transactions, isolation, query capacity |
| Object storage | Many concurrent downloads/waits | Bandwidth, request quotas, memory buffers |
| Socket read/write | Thread-per-task style data waiting | Open sockets, file descriptors, connection health |
| Broker ACK | Simplifies synchronous ACK-waiting code | Producer semantics, idempotency, partition ordering |
| `Thread.sleep` | Virtual thread waits without pinning carrier where supported | Does not speed up clocks; only simulates latency |
| CPU-heavy parsing | Adds zero CPU capacity | Core count, CPU pool, and algorithms |

In Java 21, some blocking operations inside libraries or drivers may not yield carriers cleanly. Benchmark the real system with your exact driver/JDK version instead of assuming all JDBC implementations scale identically on virtual threads.

### 5.3. Situations Where Virtual Threads Are Not the Answer

- A heavy CPU hashing/JSON loop: virtual threads add no cores.
- A database allowing at most 12 connections: 10,000 virtual threads will mostly **queue waiting for connections**.
- An API limited to 100 QPS: you need a rate limiter, not 10,000 simultaneous requests.
- A stateful stream needing watermarks, event-time windows, and checkpoints: virtual threads are not a streaming engine.
- Output allowed to publish only once: virtual threads do not provide dedup, idempotency, or transactions.
- Tasks mutating shared state: virtual threads do not eliminate data races.

## 6. Comparing with `CompletableFuture`, Reactive, and Platform-Thread Pools

| Approach | Strength | Trade-off |
| --- | --- | --- |
| **Virtual threads + blocking API** | Sequential control flow, clear stack traces, easy `try/catch`, high wait concurrency | Requires resource bounds, pinning checks, interruption care |
| **Platform thread pool + blocking API** | Mature ecosystem, fits moderate concurrency/CPU jobs | Heavy I/O waiting ties up platform threads and OS/stack memory |
| **`CompletableFuture` / async callbacks** | Composes async dependencies, avoids blocking threads with non-blocking APIs | Long callback/error/cancellation chains can hurt readability |
| **Reactive / non-blocking event loop** | Efficient end-to-end non-blocking stack with built-in backpressure contracts | Requires non-blocking discipline throughout; different programming model |
| **Java Stream / `parallelStream`** | Clean transformations/aggregations over finite sets | Not I/O orchestration; does not spawn virtual threads or checkpoints |

There is no rule saying "virtual threads are always better than async." If an application already runs an effective reactive pipeline with proper backpressure, there is no reason to rewrite it just for virtual threads. Virtual threads are an **execution option** enabling blocking-style APIs at high wait concurrency, while business semantics and load bounds must still be designed explicitly.

### 6.1. Do Not Blindly Use `parallelStream()` for Bulk HTTP Enrichment

~~~java
// Avoid defaulting to parallelStream for thousands of
// blocking RPCs without quotas/timeouts.
List<Enriched> rows = orders.parallelStream()
        .map(this::blockingRemoteLookup)
        .toList();
~~~

`parallelStream()` uses stream parallelism (typically backed by the common `ForkJoinPool`), not one virtual thread per record. Blocking inside those tasks can starve common pool resources for unrelated work. Bound outbound concurrency, timeouts, error handling, keyed correlation, and downstream capacity instead.

A clearer pattern is **throttled I/O in virtual tasks**, followed by **the Stream API for CPU processing/grouping on the gathered results**.

### 6.2. Structured Concurrency in Java 21 Is a Preview Feature

Java 21 ships Structured Concurrency as a **preview API** (e.g., `StructuredTaskScope`), **not a finalized default API** of Java 21. This lesson uses stable `ExecutorService`/`Future` APIs so examples compile and run on standard JDK 21 without preview flags.

The core idea of structured concurrency—**binding child task lifetimes to a lexical scope**—makes failure/cancellation propagation and observability cleaner. When selecting APIs in projects, always verify JDK version, preview status, and build/runtime flag policies.

## 7. Pinning: A Critical Issue to Understand on JDK 21

### 7.1. What Is Pinning?

In Java 21, certain conditions **pin** a virtual thread to its carrier thread so that when it blocks, the carrier **cannot be released** via normal unmounting. The most common cause in Java 21 is a virtual thread executing a blocking operation **inside a `synchronized` block** or native/foreign frames.

~~~java
private final Object monitor = new Object();

void riskyBlockingCall() throws InterruptedException {
    synchronized (monitor) {
        // Java 21: waiting inside synchronized can
        // pin the carrier for the blocking duration.
        Thread.sleep(500);
    }
}
~~~

This code is not "wrong because of `synchronized`" in every situation; the problem is **long blocking while holding a monitor** under Java 21 pinning conditions. Briefly holding a lock to update in-memory fields differs vastly from holding a lock across an entire remote RPC.

### 7.2. Separating Critical Sections from I/O

Whenever possible, snapshot required state inside the monitor and perform I/O **outside**:

~~~java
RequestSnapshot snapshot;

synchronized (monitor) {
    snapshot = readImmutableRequestSnapshot();
}

// Never hold the monitor while waiting on a remote service.
RemoteResult result = blockingRemoteLookup(snapshot);

synchronized (monitor) {
    applyIfStillCurrent(result);
}
~~~

These two `synchronized` blocks **do not create a transaction spanning the RPC**. If state can change in between, `applyIfStillCurrent` must enforce version/epoch/idempotency checks rather than dropping the lock and hoping state is not stale.

### 7.3. `ReentrantLock` and Native Blocking

On JDK 21, `java.util.concurrent.locks` mechanisms are typically preferable over monitors around unavoidable longer waits to prevent `synchronized` pinning, yet **you should avoid holding any lock across an RPC whenever redesign is possible**. Long-held locks still cause contention and deadlock risks even if carriers unmount.

Native methods, foreign calls, or underlying library internals can also pin or block carriers; never assume all drivers and SDKs behave identically.

### 7.4. Observing Pinning Properly

On Java 21, use:

- **Java Flight Recorder (JFR)**, specifically the `jdk.VirtualThreadPinned` event.
- **`-Djdk.tracePinnedThreads=full`** to diagnose eligible pinning sites (can produce verbose logs).
- Monitoring thread/CPU usage, latency, waiting tasks, and pool saturation alongside pinned event counts.

A single isolated pinning log does not automatically prove a severe bottleneck. Examine **pinning duration, frequency, carrier saturation, and impact on throughput/latency**. JDK versions after Java 21 may change monitor implementation details; always verify against your exact target runtime.


## 8. Concurrency Limits, Timeouts, Cancellation, and Backpressure

### 8.1. You Can Spawn Thousands of Virtual Threads, Yet Remote Services Remain Bounded

`Executors.newVirtualThreadPerTaskExecutor()` does not limit how many tasks get submitted. Reading one million records and spawning one million waiting `Future` tasks still allocates task objects, stacks, payloads, timeouts, and queue metadata; even though virtual threads are lightweight, memory and downstream capacity remain finite.

Distinguish four separate bounds:

| What to Bound | Common Tool | Do Not Confuse With |
| --- | --- | --- |
| Active RPCs hitting an API | `Semaphore` or connection pool | Total virtual threads created |
| Accepted but incomplete tasks | Bounded admission, in-flight batch/window | Limiting only RPCs inside tasks |
| Requests per second | Rate limiter / token bucket, quota | Semaphore active concurrency |
| Total wait duration | Connect/read/request timeouts, global deadline | Timeout on a single `Future.get` |

### 8.2. Semaphore Bounding Active I/O

~~~java
Semaphore remoteCapacity = new Semaphore(16);

void callRemoteSafely() throws InterruptedException {
    remoteCapacity.acquire();
    try {
        performBlockingIo();
    } finally {
        remoteCapacity.release();
    }
}
~~~

`performBlockingIo()` is an assumed application method. The semaphore prevents more than 16 tasks from **simultaneously holding permits** for the remote operation; it **does not stop** a producer from submitting one million tasks that all pile up at `acquire()`. For true backpressure, bound **before submission** or maintain a bounded window of active Futures.

If acquiring a permit needs a timeout, use `tryAcquire(timeout, TimeUnit)` and handle expiration; never proceed with I/O without holding a permit.

### 8.3. Bounded Admission on the Producer Side

~~~java
Semaphore admitted = new Semaphore(64);
List<Future<?>> submitted = new ArrayList<>();

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    for (Order order : orders) {
        admitted.acquire(); // Applies backpressure to the producer.
        try {
            submitted.add(executor.submit(() -> {
                try {
                    processOrder(order);
                } finally {
                    admitted.release();
                }
            }));
        } catch (RuntimeException failedSubmit) {
            admitted.release();
            throw failedSubmit;
        }
    }

    for (Future<?> f : submitted) {
        f.get(); // Never mask task failures.
    }
}
~~~

This snippet assumes `Order`, `orders`, and `processOrder` are defined. It caps **incomplete tasks** at 64 by acquiring permits **before submission**. However, the `submitted` list still retains every Future for the whole job. For millions of tasks, **drain and discard completed Futures** via `ExecutorCompletionService`, bounded batches, or a bounded completion queue rather than retaining all Futures in RAM.

### 8.4. `Future.get(timeout)` Does Not Automatically Stop I/O

~~~java
try {
    Result value = future.get(2, TimeUnit.SECONDS);
    consume(value);
} catch (TimeoutException timeout) {
    future.cancel(true); // Requests task interruption.
    throw timeout;
}
~~~

`get(timeout)` limits **how long the calling thread waits**, without necessarily closing open sockets. `cancel(true)` merely requests interruption, which works only if the running operation cooperates. Configure HTTP/JDBC/SDK timeouts at the I/O layer itself and release permits/resources in `finally`.

Calling `get(2s)` sequentially across 100 Futures does **not** give a 2-second whole-job deadline. Establish a single `deadline` via `System.nanoTime()` and compute remaining time on each wait, as shown in `main` below.

### 8.5. Interruption Must Make Tasks Stop Cooperatively

If a method cannot declare `throws InterruptedException`:

~~~java
try {
    doInterruptibleIo();
} catch (InterruptedException stop) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If the method permits `throws InterruptedException`, let it propagate after `finally` cleanup. **Never swallow interruption** and keep retrying forever; otherwise the coordinator cannot cancel the task.

### 8.6. Retries Cannot Be Separated from Deadlines and Idempotency

- Retry only eligible errors, such as specific transient failures; never retry every response unconditionally.
- Enforce retry budgets: max attempts, time budget, backoff, and jitter.
- Respect remote API rate limits and `Retry-After` headers.
- Do not hold active-I/O permits during backoff sleeps if the policy bounds active RPCs.
- Use stable idempotency keys whenever RPCs or sinks have side effects.
- Distinguish retrying **the same logical operation** from creating a brand-new business action.
- Stop once the deadline expires or the caller cancels.
- Monitor queue wait, timeouts, and HTTP 429s, lowering concurrency when needed.

Virtual threads make **waiting code concise**, not retry business semantics automatic.

## 9. Standalone Java 21: I/O Enrichment and Stream API Aggregation

The program below uses **JDK 21** with zero external libraries or network dependencies. `Thread.sleep(40)` **simulates I/O wait time**, not an HTTP/JDBC benchmark. Each `CONFIRMED` order runs on a virtual thread; a `Semaphore(3)` caps active simulated RPCs at three. After collecting `Future` results, the pipeline aggregates by tenant/zone using Java Streams and Collectors.

### 9.1. Sample Dataset and Expected Results

All amounts are in **USD cents**; each row is a normalized current-state order pinned to a source cut. Out of 10 rows, **9 are `CONFIRMED`** and **1 is `CANCELED`**.

| ID | Tenant | Region | Amount cents | Status |
| --- | --- | --- | ---: | --- |
| O01 | A | HCM | 1000 | CONFIRMED |
| O02 | A | HN | 2000 | CONFIRMED |
| O03 | A | HCM | 0 | CONFIRMED |
| O04 | B | HN | 3000 | CONFIRMED |
| O05 | B | HCM | 1500 | CONFIRMED |
| O06 | A | HCM | 700 | CANCELED |
| O07 | B | HN | 4000 | CONFIRMED |
| O08 | A | HN | 1000 | CONFIRMED |
| O09 | B | HCM | 500 | CONFIRMED |
| O10 | A | HCM | 500 | CONFIRMED |

Simulated remote enrichment maps `HCM → SOUTH` and `HN → NORTH`. Expected results:

| GroupKey (tenant,zone,currency) | Sum cents | Count |
| --- | ---: | ---: |
| A,NORTH,USD | 3000 | 2 |
| A,SOUTH,USD | 1500 | 3 |
| B,NORTH,USD | 7000 | 2 |
| B,SOUTH,USD | 2000 | 2 |
| **Total** | **13500** | **9** |

Order `O03` with amount `0` still increments count. `O06` (`CANCELED`) must not contribute to `CONFIRMED` revenue.

### 9.2. Code for `VirtualThreadEnrichmentExample.java`

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

public final class VirtualThreadEnrichmentExample {
    private VirtualThreadEnrichmentExample() {}

    enum Status { CONFIRMED, CANCELED }

    record Order(
            String orderId, String tenantId, String region,
            String currency, long amountCents, Status status) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || currency == null || currency.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException(
                        "Invalid normalized order");
            }
        }
    }

    record OrderKey(String tenantId, String orderId) {}

    record Batch(String sourceCut, List<Order> rows) {
        Batch {
            if (sourceCut == null || sourceCut.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing source cut");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    record EnrichedOrder(Order order, String zone) {
        EnrichedOrder {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(zone, "zone");
        }
    }

    record GroupKey(
            String tenantId, String zone, String currency) {}

    record Totals(long sumCents, long count) {
        Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);
    private static final Map<String, String> ZONES =
            Map.of("HCM", "SOUTH", "HN", "NORTH");

    private static Order row(
            String id, String tenant, String region,
            long cents, Status status) {
        return new Order(
                id, tenant, region, "USD", cents, status);
    }

    private static Batch sample() {
        return new Batch("orders-cut-2026-11-29", List.of(
                row("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                row("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                row("O03", "A", "HCM", 0,
                        Status.CONFIRMED),
                row("O04", "B", "HN", 3000,
                        Status.CONFIRMED),
                row("O05", "B", "HCM", 1500,
                        Status.CONFIRMED),
                row("O06", "A", "HCM", 700,
                        Status.CANCELED),
                row("O07", "B", "HN", 4000,
                        Status.CONFIRMED),
                row("O08", "A", "HN", 1000,
                        Status.CONFIRMED),
                row("O09", "B", "HCM", 500,
                        Status.CONFIRMED),
                row("O10", "A", "HCM", 500,
                        Status.CONFIRMED)));
    }

    private static void validateCurrentEntities(
            Batch batch) {
        Set<OrderKey> ids = new HashSet<>();
        for (Order order : batch.rows()) {
            if (!ids.add(new OrderKey(
                    order.tenantId(), order.orderId()))) {
                throw new IllegalStateException(
                        "Duplicate current entity");
            }
        }
    }

    // Tasks run on virtual threads.
    // Semaphore limits to at most 3 active RPCs.
    private static EnrichedOrder enrich(
            Order order,
            Semaphore capacity,
            AtomicInteger activeIo,
            AtomicInteger maxActiveIo,
            AtomicInteger virtualCalls)
            throws InterruptedException {

        if (!Thread.currentThread().isVirtual()) {
            throw new IllegalStateException(
                    "Expected virtual thread");
        }
        virtualCalls.incrementAndGet();

        capacity.acquire();
        try {
            int active = activeIo.incrementAndGet();
            maxActiveIo.accumulateAndGet(active, Math::max);
            try {
                // Replace with a remote client with timeouts
                // when deploying in a real system.
                Thread.sleep(40);
                String zone = ZONES.get(order.region());
                if (zone == null) {
                    throw new IllegalArgumentException(
                            "Unknown region");
                }
                return new EnrichedOrder(order, zone);
            } finally {
                activeIo.decrementAndGet();
            }
        } finally {
            capacity.release();
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args)
            throws Exception {

        Batch input = sample();
        validateCurrentEntities(input);

        List<Order> eligible = input.rows().stream()
                .filter(o ->
                        o.status() == Status.CONFIRMED)
                .toList();

        Semaphore capacity = new Semaphore(3);
        AtomicInteger activeIo = new AtomicInteger();
        AtomicInteger maxActiveIo = new AtomicInteger();
        AtomicInteger virtualCalls = new AtomicInteger();

        List<EnrichedOrder> enriched = new ArrayList<>();
        List<Future<EnrichedOrder>> futures =
                new ArrayList<>();

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Submit first, await later: enables concurrent I/O
            // waiting instead of serializing submissions.
            for (Order order : eligible) {
                futures.add(executor.submit(() ->
                        enrich(order, capacity, activeIo,
                                maxActiveIo, virtualCalls)));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);

            try {
                for (Future<EnrichedOrder> future : futures) {
                    long remaining =
                            deadline - System.nanoTime();
                    if (remaining <= 0L) {
                        throw new TimeoutException(
                                "Enrichment deadline exceeded");
                    }
                    enriched.add(future.get(
                            remaining, TimeUnit.NANOSECONDS));
                }
            } finally {
                for (Future<?> future : futures) {
                    if (!future.isDone()) {
                        future.cancel(true);
                    }
                }
            }
        }

        Map<GroupKey, Totals> grouped =
                enriched.stream().collect(
                    Collectors.groupingBy(
                        item -> new GroupKey(
                            item.order().tenantId(),
                            item.zone(),
                            item.order().currency()),
                        Collectors.reducing(
                            ZERO,
                            item -> new Totals(
                                item.order().amountCents(), 1L),
                            Totals::plus)));

        Totals total = grouped.values().stream()
                .reduce(ZERO, Totals::plus);

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "NORTH", "USD"),
                    new Totals(3000L, 2L),
                new GroupKey("A", "SOUTH", "USD"),
                    new Totals(1500L, 3L),
                new GroupKey("B", "NORTH", "USD"),
                    new Totals(7000L, 2L),
                new GroupKey("B", "SOUTH", "USD"),
                    new Totals(2000L, 2L));

        check(input.rows().size() == 10,
                "Unexpected source count");
        check(eligible.size() == 9
                        && enriched.size() == 9,
                "Unexpected eligible/enriched counts");
        check(grouped.equals(expected),
                "Wrong group totals");
        check(total.equals(new Totals(13500L, 9L)),
                "Wrong overall sum/count");
        check(virtualCalls.get() == eligible.size(),
                "Not all tasks used virtual threads");
        check(maxActiveIo.get() >= 1
                        && maxActiveIo.get() <= 3
                        && activeIo.get() == 0,
                "I/O concurrency limit violated");

        System.out.println(
                "RAW_ROWS=" + input.rows().size());
        System.out.println(
                "ELIGIBLE_ROWS=" + eligible.size());
        System.out.println(
                "ENRICHED_ROWS=" + enriched.size());
        System.out.println(
                "TOTAL_SUM_CENTS=" + total.sumCents());
        System.out.println(
                "TOTAL_COUNT=" + total.count());
        System.out.println(
                "GROUPS=" + grouped.size());
        System.out.println(
                "VIRTUAL_LOOKUPS=" + virtualCalls.get());
        System.out.println("IO_LIMIT_RESPECTED=true");
        System.out.println(
                "ACTIVE_IO_AFTER=" + activeIo.get());

        Comparator<GroupKey> byGroup =
                Comparator.comparing(GroupKey::tenantId)
                        .thenComparing(GroupKey::zone)
                        .thenComparing(GroupKey::currency);

        grouped.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(byGroup))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.3. Running on JDK 21

Save the code as `VirtualThreadEnrichmentExample.java`:

~~~text
javac VirtualThreadEnrichmentExample.java
java VirtualThreadEnrichmentExample
~~~

The code uses **stable Java 21 APIs**, requiring no `--enable-preview` or external libraries. Do not compile with JDK 17 because it lacks `Executors.newVirtualThreadPerTaskExecutor()` and these standard virtual thread APIs.

### 9.4. Expected Output

~~~text
RAW_ROWS=10
ELIGIBLE_ROWS=9
ENRICHED_ROWS=9
TOTAL_SUM_CENTS=13500
TOTAL_COUNT=9
GROUPS=4
VIRTUAL_LOOKUPS=9
IO_LIMIT_RESPECTED=true
ACTIVE_IO_AFTER=0
GroupKey[tenantId=A, zone=NORTH, currency=USD]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=A, zone=SOUTH, currency=USD]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=B, zone=NORTH, currency=USD]=Totals[sumCents=7000, count=2]
GroupKey[tenantId=B, zone=SOUTH, currency=USD]=Totals[sumCents=2000, count=2]
CHECKS=PASS
~~~

Task completion order and `maxActiveIo` can vary across runs; the output intentionally omits printing them. The program gathers Futures in submission order and then **explicitly sorts `GroupKey`** for reproducible verification.

### 9.5. What the Program Actually Proves

- Exactly 9 tasks executed on virtual threads, with zero dropped or duplicated records after filtering.
- The semaphore bounded the **active I/O region** at 3 and released every permit after completion.
- `Future.get()` retrieved results or errors under a **shared deadline**, cancelling running tasks if waiting failed.
- Aggregation operated on enriched results via `groupingBy + reducing`, avoiding concurrent updates to a shared `HashMap` from multiple virtual threads.
- `Math.addExact` guarded against `long` overflow in sum/count math.
- `CHECKS=PASS` reflects the **fixture assertions**, not STEP 6 academic Content QA.

**Do not infer:** that all networking libraries unmount carriers, that a specific throughput target was benchmarked, or that durable source snapshots, checkpoints, idempotent sinks, multi-key transactions, watermarks, or distributed ownership exist here.

## 10. Applying with a Real HTTP Client: Blocking-Style Yet Bounded

The `Thread.sleep` stub in Section 9 only simulates waiting. In real systems, enrichment can use Java's `HttpClient` and **blocking** `HttpClient.send` inside a virtual thread.

### 10.1. Connect Timeout and Request Timeout

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

final class RemoteLookup {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    String fetch(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Unexpected HTTP status: "
                            + response.statusCode());
        }
        return response.body();
    }
}
~~~

This is a **standalone HTTP illustration component**, not part of `VirtualThreadEnrichmentExample.java`. The caller must validate URIs, verify response schemas, apply retry policies, and bound concurrency. `HttpClient` can be shared per API design rather than creating a new client per order; creating one per record wastes connection and TLS resources.

Two distinct timeouts:

- `connectTimeout` bounds connection establishment per the client contract.
- `HttpRequest.timeout` bounds request processing per the `java.net.http` contract.

Add an **end-to-end deadline** if the logical operation also waits on permits, JSON parsing, joins, and sink writes. When network calls fail, attach `orderId, sourceCut, attempt` to **PII-safe logs**, rather than printing a stack trace and publishing incomplete data.

### 10.2. HTTP 200 Does Not Guarantee Usable Data

An HTTP 200 response can still:

- Violate JSON schema, version, or required fields.
- Return a region or currency missing from the valid reference map.
- Carry an older revision than a record already processed.
- Return the same entity ID belonging to a different tenant.
- Have a checksum or business timestamp incompatible with the source cut.

Therefore the pipeline should:

1. Check status and network timeouts.
2. Parse and validate payload.
3. Verify ID/version, tenant, reference data, and policy.
4. Return an **immutable enrichment value**.
5. Join with input by **stable `OrderKey`**, never by task completion order.
6. Reconcile that all required records were enriched.
7. Publish only after quality gates pass.

Scaling concurrency with virtual threads **never eliminates any of those checks**.

### 10.3. Status Codes and Retries

| Status | Typical Approach |
| --- | --- |
| 200 + valid data | Accept, attach reference version |
| 200 + invalid schema | Reject/quarantine or fail job per contract |
| 400/401/403 | Typically request/auth errors; do not blindly retry |
| 404 | Could be valid missing dimension or error; define explicitly |
| 408/429/5xx | Bounded retry, respecting `Retry-After` and deadlines |
| Connect timeout | Inspect remote/pool health, retry within budget |
| Read/request timeout | Remote may have already processed request; enforce idempotency |
| Caller interrupted | Stop cooperatively, clean up, never continue silently |
| Partial success 8/9 orders | Never mark report complete if contract requires all 9 |

Every retry adds load to the remote service. Under remote overload, immediate retries across many virtual threads trigger a **retry storm**. Backoff, jitter, circuit breakers, and admission bounds matter far more than spawning 100,000 threads.

### 10.4. Head-of-Line Blocking When Collecting Futures in Submit Order

Section 9 collects `Future` instances in submission order. A slow first request makes the thread calling `get` wait even after later requests have already finished. This **does not serialize submitted I/O**, yet causes head-of-line blocking at the **collection step**.

To process responses as they arrive, use `ExecutorCompletionService` (or an equivalent async completion mechanism) and **attach `OrderKey` plus sequence** to every result so it joins the right record. When output requires deterministic business ordering, sort by authoritative key/sequence before publication—never use completion order as business order.

## 11. JDBC, Connection Pools, and Other Blocking Operations

### 11.1. More Virtual Threads Do Not Create More Database Connections

Suppose a database pool has 16 connections. When 500 virtual threads call `dataSource.getConnection()`:

- At most 16 queries actively hold connections if the pool caps at 16 (ignoring reserved/separate pools).
- Remaining tasks wait for connections or hit pool timeouts.
- CPU or database locks can become the bottleneck.
- Transactions holding connections too long inflate queue wait times.

Never raise `maximumPoolSize` to 500 merely because you have 500 virtual threads. Size pools based on database capacity, query duration, transaction isolation, and real workloads.

### 11.2. JDBC Pattern with Clear Connection Ownership

~~~java
Connection connection = dataSource.getConnection();
try (connection;
     PreparedStatement statement = connection.prepareStatement(
             "SELECT region FROM reference_region WHERE id = ?")) {

    statement.setString(1, regionId);

    try (ResultSet rows = statement.executeQuery()) {
        if (!rows.next()) {
            throw new IllegalStateException(
                    "Unknown region");
        }
        return rows.getString(1);
    }
}
~~~

This snippet **belongs inside a method returning `String`** with `dataSource` and `regionId` already in scope. Handle `SQLException` per the caller's contract. `try-with-resources` cleanly closes `ResultSet`, `PreparedStatement`, and `Connection` (for pooled connections, `close` returns the physical connection to the pool per `DataSource` semantics).

**Never** share one mutable `Connection` unsafely across multiple virtual threads; connection/transaction ownership belongs to a single logical operation. Storing `ThreadLocal<Connection>` across thousands of virtual threads also complicates lifecycle cleanup; explicit method passing with `try-with-resources` is much cleaner.

### 11.3. Virtual Thread Compatibility Depends on the Driver

Java 21 provides JDK-supported I/O waiting mechanisms, yet JDBC drivers vary in their use of `synchronized`, native paths, or blocking internals. Always verify:

- Does the specific driver and version block efficiently on virtual threads?
- Does `JFR jdk.VirtualThreadPinned` show substantial pinning?
- Is connection pool wait time rising?
- Are deadlocks or long-held transactions tying up connections?
- Does the driver genuinely support query cancellation?
- Do query timeouts and socket/network timeouts trigger properly?
- When a client times out, can the remote query keep running and holding resources?

Never assume "JDBC code looks like HTTP" and claim every driver unmounts carriers cleanly.

### 11.4. Never Hold Locks or Transactions Too Long

If a task holds an internal lock while waiting on a 30-second SQL query, other tasks stall and transactions/connections risk breaching SLAs. Keep critical sections tiny; guard post-I/O state updates with **version checks / CAS / transactions** to reject stale results.

## 12. Batch Processing: Parallelizing Wait Time While Preserving Correctness

In batch jobs, enrichment lookups are often independent per record or per reference key. Virtual threads allow sending many remote requests concurrently without changing output definitions.

### 12.1. Data-Safe Pipeline Steps

~~~text
Source snapshot / manifest
    -> parse + validate
    -> dedup / current revision selection
    -> filter eligible records
    -> bounded I/O fan-out via virtual threads
    -> validate response by stable OrderKey
    -> regroup / join / aggregate
    -> reconcile counts, sums, keys
    -> stage + atomic/versioned publish
~~~

**Never fan out before deduplicating** if duplicates trigger side effects or wasted API calls, unless the contract explicitly dictates otherwise. With source partitions, know which partition/cut each record belongs to before merging results.

### 12.2. Correlate Responses by Key, Never by Completion Order

If `O02` takes 300 ms remotely while `O03` takes 20 ms, `O03` finishes first. Never pair:

~~~text
input[0] + firstCompletedResponse
input[1] + secondCompletedResponse
~~~

when "first completed" has no tie to input index. Return `EnrichedOrder(order, remoteData)` or `Map<OrderKey, RemoteValue>`, and verify response ID/tenant match the request.

In Section 9's example, each `Future` is stored in submission order and closes over its own `Order`, preserving exact pairing. At large scale, use a completion queue carrying `OrderKey` to eliminate head-of-line blocking without retaining all Futures in memory.

### 12.3. Publish Only When All Required Data Is Present

Suppose 9 orders need enrichment, 8 succeed, and 1 times out. If the reporting contract requires all `CONFIRMED` orders enriched, never publish `count=8` labeled `FINAL` for a source cut holding 9 orders.

Possible policies:

- **Fail whole batch:** skip committing a new version, retain previously published snapshot.
- **Quarantine / dead letter:** only if business rules tolerate partial output with transparent counters.
- **Default / fallback:** only when fallback reference data is explicitly defined, versioned, and quality-checked.
- **Retry later / backfill:** preserve logical batch/run ID and source cut so versions never collide.

You may store a reconciliation ledger (`expected=9, enriched=8, failed=1`) and quality gate; that accounting explains the gap rather than turning an incomplete report into a valid one.

### 12.4. Separate CPU Stages from Blocking Stages When Needed

After HTTP/JDBC returns responses, heavy JSON parsing, complex joins, or massive aggregations can saturate CPU. Virtual threads do not add CPU cores. Route heavy compute to a dedicated CPU-oriented executor/partition stage with bounded parallelism, keeping virtual threads focused on blocking I/O. Never launch two hundred thousand virtual tasks for a 100% CPU-bound calculation expecting linear speedup.

### 12.5. Reproducibility Does Not Come Automatically from Virtual Threads

For the same source cut and rule/reference version, changing:

- virtual thread counts;
- response completion order;
- `Semaphore` permits from 3 to 8;
- source partition / worker instance counts;

must never alter **business output** when aggregation and sources are well-defined. If output changes, inspect for races, completion-order dependencies, nondeterministic predicates, missing/duplicate records, or floating-point merge order issues.

## 13. Streaming and Micro-Batch: Virtual Threads Are Not a Streaming Engine

A streaming pipeline may use virtual threads within each micro-batch for enrichment or sink I/O, yet it still needs:

- **Source offsets and checkpoints** to track durable progress.
- **Keyed state** to retain latest revisions and active contributions.
- **Windows / timers / watermarks** for event-time semantics.
- **Allowed lateness / corrections** to revise emitted results.
- **Backpressure** when source rate outpaces remote services.
- **Sink transactions / idempotency** to avoid duplicates on checkpoint failure.

### 13.1. A Micro-Batch Is Not Automatically a Final Snapshot

~~~text
Micro-batch 1: HCM +1000
Micro-batch 2: HCM +500
Current HCM = 1500
~~~

If two micro-batches carry **new, non-overlapping contributions**, summing works. If micro-batch 2 carries a **current-value snapshot `HCM=500`** after a correction, summing corrupts the state. Virtual threads let batch I/O calls overlap; they do not decide whether records are deltas or snapshots.

### 13.2. Source Replay and Duplicate Enrichment

An at-least-once stream may replay `E01` after a restart:

~~~text
Attempt 1: E01 -> remote enrichment -> sink writes
Source checkpoint not yet committed
Attempt 2: E01 -> remote enrichment -> sink writes again
~~~

If the remote call is **read-only**, repeating it costs extra capacity without necessarily mutating state. If it is a `POST` creating a business action or an append-only sink, replay **doubles the effect**. Use stable event/operation IDs, dedup/transactions, and endpoint idempotency per contract.

Cancelling a virtual thread never rolls back an already-sent server request. When retrying after a timeout, late responses from both attempts can arrive; use **revision/epoch/version guards** to reject stale updates.

### 13.3. Event-Time Windows

For a window:

\[
W=[startInclusive,endExclusive),
\]

events are bucketed by **event time** and business time zone, never by virtual-thread completion order. A slow remote enrichment may finish after the watermark; define explicitly when events count, when `PRELIMINARY`/`FINAL` emit, and how corrections work.

For example, order `O01` has `eventTime=10:03` while enrichment finishes at `10:12`; for `[10:00, 10:10)`, never assign `O01` into `[10:10, 10:20)` based on **processing completion time**.

### 13.4. Backpressure Driven by Remote Latency

If a stream receives 1,000 events/s while the remote API sustains 200 requests/s, backlog grows at roughly the gap unless rate-regulated. Virtual threads can hide queueing beneath thousands of waiting tasks. Enforce:

- Caps on admitted/in-flight tasks.
- Bounded queues and engine-level source pausing/throttling.
- Batching or key-cached enrichment when semantics allow.
- Circuit breakers or audited fallbacks on remote outages.
- Monitoring queue age and consumer lag to detect SLA breaches.

Never let **stream lag** grow unboundedly and assume the system is healthy just because CPU looks low.

### 13.5. Never Share Unprotected Mutable State Across Virtual Threads

~~~java
// Wrong if concurrent tasks mutate a shared HashMap.
Map<String, Long> totals = new HashMap<>();
for (Order order : orders) {
    Thread.startVirtualThread(() ->
            totals.merge(
                    order.region(), order.amountCents(),
                    Long::sum));
}
~~~

`HashMap` is unsafe for concurrent writes, and this loop does not even `join` the threads. Return **immutable results/Futures** and merge in a single owner stage, or use an appropriate state backend/collector/concurrent map matching consistency requirements. `ConcurrentHashMap` makes individual map operations atomic, yet never provides multi-key transactions or offset checkpoints.

## 14. Distributed Processing: Carriers Exist Only Within One JVM

A processing cluster has 10 workers; each worker has its own JVM carrier threads and virtual tasks. Virtual threads **never migrate tasks across nodes, partition sources, or coordinate distributed state**.

### 14.1. Protecting Source Partition Ownership

Suppose worker A owns P0 and worker B owns P1. If A times out and the coordinator reassigns P0 to C, both A and C may send remote requests. You need:

- Logical partition/run/`sourceCut` IDs.
- Owner epoch/lease with fencing at commit time.
- Selecting **one committed partial per logical partition**.
- Matching reference/rule versions across merged partials.
- Source manifests verifying zero gaps or double counts.
- Idempotent sinks and matching checkpoint/replay protocols.

**A virtual thread finishing a task does not prove its worker still holds publication authority.**

### 14.2. Retried Partials Must Never Be Summed Twice

~~~text
P0 attempt-A => Totals(sum=5000,count=4)
P0 attempt-B => Totals(sum=5000,count=4)
~~~

Summing both doubles `P0`. `Totals::plus` is associative, **not idempotent**. The coordinator must select a single authoritative partial; a retry of the same logical partition is never a fresh contribution.

### 14.3. Distributed Joins and External Enrichment

Enriching orders across keys/windows requires:

- Selecting the proper entity revision before enriching.
- Pinning reference data version/as-of timestamp when workers query remote services at different times.
- Separating valid missing-reference outcomes from HTTP/network failures.
- Avoiding version drift mid-job across workers via pinned reference snapshots or temporal join rules.
- Carrying `OrderKey`, `sourceCut`, and `referenceVersion` in results for verification independent of completion order.
- Reconciling join cardinality: 1:N joins expand rows and must not inflate order counts.

### 14.4. Fencing Writers After Lease Loss

Worker A with epoch 41 pauses. Worker B takes over with epoch 42 and commits v2. Worker A wakes up, its virtual threads still holding responses, and attempts to write v1. Enforce epoch/version guards or conditional transactions at the **commit boundary**; merely checking "worker alive" on a scheduler dashboard is insufficient.

### 14.5. Node Scaling and Virtual Threads Are Two Control Layers

- **Node count:** determines aggregate CPU/network/memory and owned partitions.
- **Intra-node carrier scheduling:** governs how virtual threads execute locally.
- **Cluster-wide API quotas:** may require distributed rate limiters beyond local semaphores.
- **DB connection pools:** bounded both **per node** and **cluster-wide across the database**.
- **Sink commits:** require one authoritative result despite multiple attempts.

If each node allows 100 concurrent RPCs and autoscales from 5 to 20 nodes, downstream jumps from 500 to 2,000 concurrent RPCs. **Local semaphores do not protect global quotas** without cluster-wide rate/connection coordination.

## 15. Operational Observability: Measure Bottlenecks Instead of Counting Threads

Virtual threads can keep CPU utilization low while queues grow, DB pools exhaust connections, or downstream throws HTTP 429s. Monitoring must reflect **logical operations and physical resources**, not just `Thread` object counts.

### 15.1. Essential Metrics

| Group | Suggested Metrics | Question Answered |
| --- | --- | --- |
| **Admission** | `admitted_tasks`, `rejected_tasks` | Are we accepting more than capacity? |
| **Backpressure** | `in_flight_tasks`, `queue_depth`, `queue_age_p95` | Is the producer properly throttled? |
| **I/O capacity** | `active_remote_requests`, `semaphore_wait_time` | Are permits the bottleneck? |
| **Network** | `connect_timeout_count`, `request_timeout_count` | At which phase do network timeouts happen? |
| **Remote API** | `http_status_429/5xx`, `retry_attempts` | Is there overload or a retry storm? |
| **Database** | `pool_active`, `pool_pending`, `pool_timeout` | Are we starving for connections? |
| **Latency** | `end_to_end_p95/p99`, `remote_latency_p95/p99` | Is latency from queues or remote I/O? |
| **Cancellation** | `cancel_requested`, `interrupted_tasks`, `unfinished_tasks` | Do tasks stop cleanly on deadline? |
| **Virtual threads** | `virtual_tasks_started/completed/failed` | Are incomplete tasks leaking? |
| **Pinning** | JFR `jdk.VirtualThreadPinned` durations/count | Are carriers held by monitor/native blocking? |
| **Resources** | Heap, GC, open file descriptors, CPU | Which physical resource is capped? |
| **Correctness** | `expected/enriched/failed`, `sum_diff`, `count_diff` | Is output missing or double-counted? |
| **Publication** | `source_cut`, `result_version`, `commit_success` | Was the right version committed? |
| **Streaming** | `source_lag`, `watermark_lag`, `late_corrections` | Is data missing windows or lagging badly? |

Separating **queue-wait time** from **active I/O time** is crucial. If a request takes 3 seconds with 2.5 seconds spent waiting on a permit, spawning more virtual threads will not make the API faster; it only buffers more waiting tasks.

### 15.2. Trace by Logical Operation, Never by Carrier Thread

A virtual thread can mount on one carrier and resume on another. Never use carrier thread IDs as business keys, partition IDs, request IDs, or idempotency keys.

Useful trace fields include:

~~~text
traceId
logicalOperationId / eventId
tenantId (if logging policy permits)
sourceCut / sourcePartition / sourceOffset
orderId or safe hash per policy
attemptId
remoteEndpoint / referenceVersion
deadline / latency / status
resultVersion / publicationId
~~~

Keep high-cardinality fields in controlled logs/traces—**never put `orderId` into metric labels for every request**. Logging sensitive fields and response bodies must obey system security policies.

### 15.3. Thread Dumps and JFR

With large numbers of virtual threads, legacy thread dumps may be unwieldy. Pair JFR / virtual-thread diagnostics with:

- Stack traces of slow tasks and exception causes.
- Active request counts, queue depths, and remote pool wait times.
- `synchronized` sites holding monitors across blocking calls in Java 21.
- GC pauses, CPU utilization, and allocation rates.
- Frequency and duration of impactful pinning events.

**Never look at "1 million virtual threads created" and assume the system is healthy.** If 900,000 tasks timed out or sit stalled in queues, throughput and correctness may both be failing.

## 16. Designing Sound Performance Experiments

### 16.1. Never Use `Thread.sleep` as a Network Benchmark

`Thread.sleep(40)` helps simulate waiting and test cancellation/permits; it does not measure:

- Connection setup / TLS handshakes.
- HTTP/2 multiplexing or keep-alive reuse.
- Network bandwidth, packet loss, or retransmissions.
- Remote CPU, quotas, or rate limits.
- JDBC connection acquisition, queries, or transactions.
- Serialization, payload sizes, or socket buffer pressure.

For production claims, measure with **real clients/drivers** against an equivalent target endpoint authorized for load testing.

### 16.2. Comparison Protocol

Compare three setups:

1. Blocking calls on a concurrency-bounded platform-thread executor.
2. Blocking calls on a virtual-thread-per-task executor with the **same remote concurrency limit**.
3. If a non-blocking/reactive client exists, an equivalent reactive setup.

Hold constant:

- Input dataset, source cut, and expected outputs.
- Remote endpoint, connection pool, timeouts, and retry policy.
- Remote concurrency/rate limits and payloads.
- Machine, JDK/runtime, and CPU/memory limits.
- Warmup and repeated measurement runs.
- Backpressure, queueing, and steady-state measurement windows.

Record throughput, p50/p95/p99 latency, CPU, heap/GC, open connections, pool wait, errors, 429s, and reconciliation results. **Compare wall-clock times only when correctness and failure semantics match.**

### 16.3. Signals to Lower Concurrency

- `remoteLatency_p99` climbs sharply as in-flight count increases.
- HTTP 429/503, DB pool timeouts, or connection resets spike.
- Throughput plateaus while outstanding requests and heap keep rising.
- GC pauses lengthen because many tasks retain payloads/buffers.
- Queue age breaches SLA or source lag grows.
- JFR reveals long carrier pinning stalling virtual tasks.
- Timeouts spark retry storms, compounding load.

Optimal concurrency is often far smaller than the number of virtual threads the JVM can allocate. Sizing is an **end-to-end** problem, not a thread-creation contest.

### 16.4. `ThreadLocal` and Context Propagation

Virtual threads support `ThreadLocal`, yet creating massive numbers of virtual threads that each allocate heavy contexts inflates memory substantially.

- Avoid attaching large caches to `ThreadLocal` on short-lived one-off virtual threads.
- Never assume caller context automatically propagates across every executor boundary.
- Verify how tracing/security context propagates in your specific libraries/frameworks.
- Never stash `Connection` or transaction state in `ThreadLocal` without guaranteed cleanup.
- When using `InheritableThreadLocal` or builder inheritance, audit which data **may be inherited**, its lifecycle, and security boundaries.

`ScopedValue` in Java 21 is a preview API, not a stable default solution for this lesson. Passing immutable request context explicitly via parameters and records remains simple and easy to test.

## 17. Test Matrix for Virtual Threads and Pipeline Correctness

| Scenario | Pass Criterion |
| --- | --- |
| Run on JDK 21 | Virtual thread APIs compile without preview flags |
| Call `Thread.startVirtualThread` | `isVirtual() == true` inside task |
| `Executors.newVirtualThreadPerTaskExecutor` | Each submitted task runs on a virtual thread |
| Task succeeds | `Future.get` returns exact value |
| Task throws exception | `Future.get` throws `ExecutionException`; error not lost |
| Waiting caller interrupted | Interruption not swallowed; clean teardown |
| `Future.get` timeout | Never assumes remote task stopped |
| `cancel(true)` during sleep/interrupt | Task stops cooperatively and releases permit |
| Uncooperative driver on cancel | Request timeout/alert fires; does not hang outside policy |
| Sample `main` output | 10 inputs, 9 enriched, sum `13500`, count `9` |
| Order with `amount=0` | Count increases by 1, sum by 0 |
| `CANCELED` order | Excluded from `CONFIRMED` revenue |
| HCM/HN region enrichment | Maps to SOUTH/NORTH per reference |
| Source has duplicate `(tenant,orderId)` | Preflight/dedup/validation blocks run |
| Remote returns wrong order ID/tenant | Never joins to wrong entity |
| Remote returns invalid region | Fails/quarantines per contract |
| Semaphore with 3 permits | Never exceeds 3 active I/O operations |
| Exception inside permitted region | Permit released in `finally` |
| Producer submits too fast | Bounded admission/queue exerts backpressure |
| One million Futures | Not all retained in RAM; bounded completion window |
| HTTP 429/503 | Retries respect budget, backoff, and rate limits |
| HTTP 400/401 | Never retried unconditionally |
| Request/connect timeouts | Distinguished and monitored |
| Lost ACK after side effect | Stable idempotency key prevents duplicates |
| `synchronized` + I/O in Java 21 | Tested/JFR-checked for pinning and mitigated |
| Blocking in native library | Verified for runtime compatibility |
| Small JDBC pool | Pending tasks never overload database |
| CPU-heavy work | No expectation of speedup solely from many virtual threads |
| `parallelStream` doing blocking RPCs | Avoided as a disguised virtual-thread executor |
| Completion order varies | Business output by key/source sequence stays exact |
| Source partition P2 missing | Source manifest gate FAILS |
| Retry same source partition | Never merges two committed partials |
| Old worker loses lease | Fencing blocks stale commit |
| At-least-once stream replay | Dedup/checkpoint/sink idempotency holds |
| Event time in prior window, late enrichment | Never shifted to later window |
| Late correction after `FINAL` | Result version/side output per policy |
| Consumer reading output | Never sees uncommitted staging/partial data |
| Oversized `ThreadLocal` | Memory/GC and lifecycle monitored |
| `ExecutorService.close` with stuck tasks | Never treats close as timeout; driver timeouts exist |
| Multi-node scaling | Global remote concurrency/rate quotas respected |

### 17.1. Invariants to Verify

**Count conservation (after validation/filtering):**

\[
ExpectedEligible=EnrichedSuccess+EnrichedFailed+EnrichedPending.
\]

When the contract requires full completion before publication:

\[
EnrichedFailed=0,\quad EnrichedPending=0.
\]

**Grain and key conservation:**

- Each eligible `OrderKey` appears at most once in committed results for a given source cut/revision.
- Never pair `O02`'s response to `O03` merely because `O03` finished earlier.
- Each current-state order contributes once to `(sum, count)` at the output grain.

**Resource conservation:**

- Held permits remain non-negative and never exceed the limit.
- After all tasks finish or cancel cooperatively, `activeIo == 0`.
- Every acquired permit is released once, never leaked after exceptions.

**Publication conservation:**

- One logical result version commits solely through the authoritative mechanism.
- Stale attempts or replays never duplicate side effects or overwrite newer versions.
- Source manifest coverage and group sums/counts pass verification before publishing.

## 18. Fault Injection: Real Failures to Test Beyond Simulated Delays

### 18.1. Network Timeout After Server Processing

Delay response past client timeout after the remote side already executed the side effect.

**Expectation:** retry using **the same idempotency key** if supported; otherwise query transaction status to prevent duplicate business effects. Never treat `cancel(true)` as server rollback.

### 18.2. One Very Slow Request in a Group

One of 9 requests takes 10 seconds while others finish under 100 ms; whole-job deadline is 5 seconds.

**Expectation:** timeout is reported; pending Futures are requested to cancel; permits/connections clean up cooperatively; **never publish 8/9** when the contract requires 9/9. Test both submit-order and completion-order collection.

### 18.3. Remote Returns 429 Under Higher Concurrency

Raise `Semaphore` permits from 3 to 200, triggering remote rate limiting.

**Expectation:** circuit breakers, rate limiters, and retry budgets respond; throughput is not misread merely because virtual threads scaled; no retry storm occurs.

### 18.4. Task Fails After Acquiring a Permit

Make `enrich` throw an exception after `activeIo.incrementAndGet()`.

**Expectation:** `finally` runs `activeIo.decrementAndGet()` and `capacity.release()`; the Future surfaces the exception to the caller, and the batch never silently succeeds.

### 18.5. Pinning While Holding a Monitor

Place a long blocking wait inside `synchronized` on JDK 21 across many concurrent virtual threads.

**Expectation:** observe JFR/trace pinning and carrier saturation when load exposes it. Fix by shrinking critical sections, moving I/O outside locks or choosing proper locking, and guarding stale state with versions.

### 18.6. JDBC Pool Exhaustion

Set pool to 10 connections; drive 500 concurrent virtual-thread tasks.

**Expectation:** admission/pool timeouts and overload handling trigger; queries do not run unboundedly; zero connection leaks; no open transactions left hanging after caller timeout.

### 18.7. Worker Lease Reassignment

Worker A (epoch 41) pauses; Worker B (epoch 42) takes over and commits; Worker A resumes with completed responses.

**Expectation:** commit authority rejects A, preserving B's v2; local task success never equals valid commit permission.

### 18.8. Streaming Replay and Late Event

Replay an event after checkpoint failure; then deliver a late older-event-time record after the window emitted `FINAL`.

**Expectation:** replay is not double-counted; correction follows event time and allowed lateness; only consistent versions publish. Virtual threads do not alter these rules.

## 19. Exercises with Answers

### 19.1. Do Virtual Threads Make a Remote API Respond Faster?

**Answer:** Not directly. They let more I/O-waiting tasks make concurrent progress with fewer platform threads, raising throughput when the remote service still has capacity. Single-RPC latency depends primarily on the remote service, network, queueing, and load policies.

### 19.2. With 8 CPU Cores and 10,000 Network-Waiting Requests, Do You Need 10,000 Platform Threads?

**Answer:** No. Virtual threads represent many waiting tasks while the JVM schedules across fewer carrier threads. You must still bound outstanding remote requests, connections, memory, and request rates.

### 19.3. Why Use `newVirtualThreadPerTaskExecutor` Instead of a Pool of 8 Virtual Threads?

**Answer:** Virtual threads are designed **per task**, rather than pooling a small fixed set for reuse like platform workers. To throttle external RPC concurrency, use a `Semaphore`, connection pool, or admission policy.

### 19.4. Is a `Semaphore` Inside Tasks Sufficient Backpressure?

**Answer:** No. It bounds tasks **currently holding permits**, yet producers can still submit one million Futures/virtual threads waiting on `acquire()`. Apply bounded admission before submission and drain Futures in a bounded window.

### 19.5. Does `Future.get(2, SECONDS)` Timing Out Prove the Server Did Nothing?

**Answer:** No. The client knows only that no response arrived within 2 seconds. The server may have processed it while the response was lost or delayed. For side effects, use idempotency keys or status checks before retrying.

### 19.6. Why Must Java 21 Pay Attention to I/O Inside `synchronized`?

**Answer:** On JDK 21, a virtual thread can pin its carrier when blocking inside a monitor. Holding carriers during waits reduces scalability. Keep critical sections short and test pinning on your exact JDK and driver.

### 19.7. Does Switching `synchronized` to `ReentrantLock` Solve Everything?

**Answer:** No. It can avoid one cause of Java 21 pinning where appropriate, yet long-held locks still cause contention, stale state, and deadlocks. Move I/O out of locks when possible and validate version/epoch before applying results.

### 19.8. Is `parallelStream().map(this::httpCall)` Equivalent to Virtual Threads?

**Answer:** No. Parallel streams use Stream API parallelism rather than spawning a virtual thread per element. Heavy blocking I/O needs dedicated executors, concurrency limits, and timeouts.

### 19.9. Should `O03` with `0` Cents Count as an Order?

**Answer:** Yes, if its status is `CONFIRMED` and business rules count all valid orders. The sample prints `TOTAL_COUNT=9`, including `O03`, with `TOTAL_SUM_CENTS=13500`.

### 19.10. With 16 DB Connections, Will 1,000 Virtual Threads Run 1,000 SQL Queries at Once?

**Answer:** No. The connection pool and database capacity remain the bottleneck. Most tasks will wait for connections; size pools/admission and timeouts instead of raising connections blindly.

### 19.11. `O02`'s Enrichment Finishes After `O03`; May We Pair `O03`'s Response to `O02`?

**Answer:** No. Join by `OrderKey`/request ID or keep `Future`→`Order`/`Result` pairing; completion order is not business identity or order.

### 19.12. Why Is an 8/9 Successful Enrichment Batch Not Ready for `FINAL`?

**Answer:** If the contract requires all 9 orders enriched, 1 timed-out order means incomplete data. Fail, retry cleanly, quarantine, or use an approved fallback; never silently publish `count=8`.

### 19.13. Why Don't Virtual Threads Provide Exactly-Once Semantics?

**Answer:** End-to-end exactly-once relies on source offsets, state checkpoints, dedup/idempotency, sink transactions, commit protocols, and consumer guarantees. Thread scheduling never determines whether replayed events or side effects duplicate.

### 19.14. A Late Event Has `eventTime=10:03` While Enrichment Finishes at `10:12`. Which Window Does It Belong To?

**Answer:** For event-time window `[10:00, 10:10)`, it belongs to `10:00–10:10`. Whether it triggers a correction or side output depends on watermarks and allowed lateness, not when the virtual thread finished.

### 19.15. When Should You Keep Platform Threads or Reactive Stacks?

**Answer:** For CPU-bound workloads with moderate task counts, a platform-thread pool suffices. If an existing reactive/non-blocking stack already runs well with solid backpressure, there is no need to rewrite solely for new virtual threads. Choose based on APIs, workload, latency, resources, and operational cost.

## 20. Checklist for Deploying Virtual Threads in `DATA_PROCESSING`

Before going to production, verify:

- **Version:** Is the runtime truly Java 21+? Are preview APIs confused with stable APIs?
- **Workload:** Is the stage predominantly I/O-waiting or CPU-bound?
- **Driver/client:** Are blocking calls compatible with virtual threads on the real runtime/driver?
- **Pinning:** Does blocking occur inside `synchronized` or native calls on JDK 21?
- **Ownership:** Which record/request does each task represent, and does it have a stable logical operation ID?
- **Source:** Is input validated, deduplicated, reduced to current revisions, and pinned to a source cut?
- **Join:** Are remote responses matched by `OrderKey`, never completion order?
- **Admission:** Are incomplete tasks bounded before submission?
- **Capacity:** Are active connections/RPCs and cluster-wide rate limits enforced?
- **Timeouts:** How are connect, request, queue wait, and global deadlines configured?
- **Cancellation:** Do tasks cooperate with interruption and release permits/connections in `finally`?
- **Retries:** Are budgets, backoff/jitter, circuit breakers, and stable idempotency keys in place?
- **Failures:** Does `Future.get()` observe failures without silently dropping rows?
- **Numerics:** Are sum/count, `amount=0`, overflow, currency, and grouping grain correct?
- **Parallelism:** Do CPU-heavy stages use bounded executors/parallelism instead of unbounded fan-out?
- **Memory:** Are completed Futures released, and are `ThreadLocal`, heap/GC, and queue depth monitored?
- **Streaming:** Are source offsets, checkpoints, watermarks, late corrections, and state TTLs specified?
- **Distributed:** Are partition ownership, partial retries, fencing, and manifest coverage verified?
- **Publication:** Does the sink enforce versions, commit markers, idempotency, and quality gates before `FINAL`?
- **Observability:** Are active I/O, queue wait, JFR pinning, 429s, timeouts, p95/p99, errors, and lag measured?
- **Testing:** Does fault injection cover timeouts, cancellation, pool exhaustion, lost ACKs, replays, and stale writers?
- **Performance:** Were workloads benchmarked and outputs reconciled before comparing throughput?

**Conclusion:** **Java 21 virtual threads** bring readable **blocking-style** code to large volumes of **I/O-waiting** work, allowing the JVM to yield carrier platform threads across supported wait points. This is a major step forward for HTTP/JDBC enrichment and parallel I/O, yet **it never replaces CPU cores, connection pools, quotas, timeouts, backpressure, checkpoints, or sink transactions**. In **DATA_PROCESSING**, treat virtual threads strictly as an **execution mechanism**, while upholding invariants for **source cuts, grain, dedup, keyed correctness, quality gates, and authoritative publication**. Only when both **resource throttling** and **data correctness** are verified can a pipeline scale safely.
