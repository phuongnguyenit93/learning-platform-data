# Bounding Buffers, Queues, and Concurrent Tasks

A system that runs fast with few requests can become very slow or unstable when many requests arrive simultaneously. The cause is not just CPU-heavy algorithms: **oversized buffers, unbounded queues, and excessive concurrent tasks** can exhaust memory, connections, or user wait budgets.

In the **CODE_QUALITY_FUNDAMENTALS** module, we examine the properties that make source code reliable, understandable, and easy to change. In the **Performance and Resources** chapter, good design makes explicit: **how much work the system accepts, how much pending work it holds, how much runs concurrently, and how it responds when capacity runs out**.

This lesson distinguishes three types of limits, analyzes **backpressure**, illustrates solutions in Java 17 and JUnit 5, and shows how to test so the system does not degrade silently as load grows.

## 1. Why Adding Queues and Threads Rarely Fixes Overload

Suppose a service receives requests to generate reports. Each report processes data and calls a dependency. As request counts climb, a team might think:

- "Let's increase thread count to handle more requests."
- "Let's grow the queue so we don't have to reject customers."
- "Let's store every request in memory and process them later."

These approaches can help under **certain conditions**, but they do not manufacture additional CPU capacity, memory, database connections, or external service quotas.

When incoming work **continuously exceeds completion capacity**, backlogs grow. A larger queue delays when rejections happen while increasing wait times and retained memory. Raising concurrency too far makes tasks contend for resources and **reduces actual throughput**.

Simple model:

~~~mermaid
flowchart LR
    A["Incoming requests"] --> B{"Admission control"}
    B -- "Accepted" --> C["Bounded queue"]
    B -- "Overloaded" --> D["Reject / ask caller to retry"]
    C --> E["Bounded worker pool"]
    E --> F["CPU / DB / Dependent APIs"]
    F --> G["Complete and release resources"]
~~~

**Four questions that need clear answers:** who gets admitted, who waits, who runs, and who handles capacity exhaustion.

## 2. Distinguishing Buffers, Queues, and Concurrency

| Concept | What Is Bounded | Examples | Without a Bound |
| --- | --- | --- | --- |
| **Buffer** | Data held temporarily in memory or storage. | Byte arrays during file upload, HTTP response buffers, log buffers. | Memory can grow with payload size or arrival count. |
| **Queue** | Tasks or messages accepted but **not yet processed**. | List of jobs waiting for workers. | Wait times and queued object counts grow unchecked. |
| **Concurrency** | Work actively executing or holding resources simultaneously. | 8 running DB queries, 4 reports generating. | Can exhaust threads, connections, CPU, or dependency quotas. |
| **Input limit** | Data size or item count a single request may carry. | Max 20 MiB file, max 500 items per list. | One huge request can consume far more resources than planned. |

A **buffer** can hold bytes rather than tasks. A **queue** can be a buffer holding unstarted tasks. **Thread count** does not strictly equal active load: one task may call several dependencies, while an async model can have many requests waiting on I/O without occupying dedicated threads.

### Limits at Different Layers

Example of a file-processing service:

~~~text
HTTP request
  -> file size limit
  -> chunked read buffer
  -> queue of accepted tasks
  -> file-processing workers
  -> DB / external service connection pool
~~~

Limits at each layer serve distinct purposes. Bounding workers does not replace a file size limit; bounding the queue does not replace limiting open connections.

## 3. Running Example: Report Generation Service

Suppose a service handles report generation requests with these **hypothetical** characteristics:

- Each report takes an average of **200 ms execution time** under standard load.
- For now, **4 workers** run in parallel.
- The queue holds at most **50 waiting reports**.
- A traffic spike sends **30 requests/second** to the service for a period.
- Other limits such as DB, GC, report duration variance, and ingestion overhead are temporarily set aside.

If each worker finishes one task every 0.2 seconds on average, **ideal throughput is roughly 4 / 0.2 = 20 reports/second** under these assumptions.

At 30 arriving reports/second, backlog grows by roughly **10 reports/second** once steady state is reached. An empty 50-slot queue can fill up in around 5 seconds if the burst sustains that gap.

**This illustrates average capacity, not a performance guarantee.** Execution times follow a distribution, and workers can block on dependencies, scheduling, and GC, causing throughput to fluctuate. Real systems must **measure under representative load**.

Crucially, if the queue is full and the service keeps accepting unlimited requests, neither wait times nor retained resources remain under control.

## 4. Why Unbounded Queues Are Dangerous

An unbounded queue can create the illusion that the application "never drops a request" because task submission keeps succeeding. Yet accepting into memory **does not mean the work is done or will succeed**.

Common risks:

1. **Memory pressure:** every queued task holds objects, parameters, closures, buffer references, contexts, or large payloads.
2. **Rising latency:** tasks wait a long time even if actual execution is brief.
3. **Stale work:** a task waiting several minutes may no longer matter to the user.
4. **Poor recovery:** when dependencies slow down, work arrives faster than it drains.
5. **Cascading failures:** tight memory and rising GC can slow down the rest of the application.
6. **False durability guarantees:** tasks held solely in RAM vanish if the process crashes.

In Java, note that **`Executors.newFixedThreadPool(n)`** uses a shared queue that is **unbounded by default configuration** in typical usage. Even with fixed workers, waiting `Runnable`s can pile up massively if callers submit faster than workers finish.

**`Executors.newCachedThreadPool()`** behaves differently: it can spawn many new threads as demand rises, so understand thread limits and resource impact before using it under uncontrolled load.

Neither factory is always wrong: they can fit workloads already bounded upstream. The problem is **not knowing where the real limit sits**.

## 5. Bound Buffers by Retained Data Volume, Not Just Item Count

A 100-item queue does not imply small memory usage. If each task retains a reference to a 1 MiB byte array, 100 tasks hold roughly **100 MiB of raw data**, before counting objects, overhead, and copies.

Conversely, 100 tasks holding only a short ID use far less memory. Therefore:

- Determine **average and worst-case sizes** of retained objects.
- Prefer queuing **minimal IDs or metadata** instead of capturing an entire file inside a closure.
- Bound **item count** and, where needed, **total retained bytes**.
- Read large data **in streams/chunks** when feasible, instead of loading everything before checking limits.
- Avoid holding request contexts, streams, connections, or sensitive data beyond their needed lifetime.

Memory-inflating pattern:

~~~java
// Each lambda retains a reference to the entire file contents.
byte[] fileBytes = readEntireFile();
executor.execute(() -> parseFile(fileBytes));
~~~

An alternative design stores the file in a controlled repository, then queues only a **jobId** or safe reference path. When a worker runs, it opens the file, reads incrementally, and closes resources promptly. However, that shifts responsibility to storage: you must enforce storage quotas, retention TTLs, cleanup, and file access controls.

## 6. Bounding Workers with `ThreadPoolExecutor`

Java provides **`ThreadPoolExecutor`** to configure thread counts and fixed-capacity queues. The Java 17 example below accepts **validated** tasks into a bounded worker pool.

~~~java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedTaskExecutor {
    private final ThreadPoolExecutor executor;

    public BoundedTaskExecutor(int workers, int waitingCapacity) {
        if (workers <= 0 || waitingCapacity <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(waitingCapacity),
                new ThreadPoolExecutor.AbortPolicy());
    }

    // true: task accepted, NOT guaranteed completed.
    // false: executor rejected because it is full, shutting down, or stopped.
    public boolean trySubmit(Runnable task) {
        Objects.requireNonNull(task, "task");
        try {
            executor.execute(task);
            return true;
        } catch (RejectedExecutionException rejected) {
            return false;
        }
    }

    // For observability only; do not make admission decisions
    // from getQueue().size() since it can change immediately.
    public int queuedTasks() {
        return executor.getQueue().size();
    }

    public int activeWorkers() {
        return executor.getActiveCount();
    }

    public void shutdown() {
        executor.shutdown();
    }

    public boolean awaitTermination(long timeout, TimeUnit unit)
            throws InterruptedException {
        return executor.awaitTermination(timeout, unit);
    }
}
~~~

In this example:

- **`workers`** is both core **and** maximum thread count; at most that many tasks run concurrently in the executor as configured.
- **`ArrayBlockingQueue`** holds at most **`waitingCapacity`** waiting tasks in the queue.
- **`AbortPolicy`** throws `RejectedExecutionException` when a task cannot be accepted.
- **`trySubmit`** converts rejection into a boolean so the admission layer handles it explicitly.
- **`queuedTasks`** and **`activeWorkers`** are approximate observability readings, not atomic capacity checks.
- **`shutdown`** initiates executor shutdown; it does not by itself guarantee all tasks have finished.

This bounds resources **within a single process**. If the app runs across 5 replicas, each replica has its own executor, so total concurrent work can be five times higher. When a dependency has a system-wide quota, account for replica count and any other callers sharing it.

### Note on Task Failures

Bounded threads and queues **do not automatically handle exceptions inside a `Runnable`**. An accepted task can still fail later. For business jobs, design **job IDs, completion/failure states, logging, and result notifications**. Never return HTTP 200 "completed" just because `trySubmit` returned `true`.

For jobs that must survive process crashes, an in-memory queue is insufficient: consider **durable job stores**, outboxes, or brokers with acknowledgments and idempotent handling per contract.

## 7. Testing Full-Queue Behavior

Testing only "submit a task and it succeeds" does not prove limits work. You must force workers to stay busy, fill the queue, and verify new submissions are rejected **without corrupting accepted tasks**.

JUnit 5 example using `CountDownLatch` to deterministically hold workers busy:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedTaskExecutorTest {
    @Test
    void rejectsWhenWorkersAndWaitingQueueAreFull()
            throws InterruptedException {

        BoundedTaskExecutor bounded = new BoundedTaskExecutor(2, 1);
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        Runnable blocked = () -> {
            started.countDown();
            try {
                release.await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            assertTrue(bounded.trySubmit(blocked));
            assertTrue(bounded.trySubmit(blocked));
            assertTrue(started.await(5, TimeUnit.SECONDS));

            // Both workers are busy; one final waiting slot.
            assertTrue(bounded.trySubmit(() -> {}));
            assertEquals(1, bounded.queuedTasks());

            // No capacity left: must reject.
            assertFalse(bounded.trySubmit(() -> {}));
            assertEquals(1, bounded.queuedTasks());
        } finally {
            release.countDown();
            bounded.shutdown();
            assertTrue(bounded.awaitTermination(5, TimeUnit.SECONDS));
        }
    }
}
~~~

**Significance of the test:** before filling the queue, we already know both workers are actively waiting on `release`. This avoids guessing with `Thread.sleep`. The next two assertions verify the 1-task waiting capacity and the rejection behavior.

This test checks small-unit configuration; on very slow CI runners, fixed timeouts can still fail due to environment stalls. Design stable tests and investigate timeouts rather than ignoring failure signals.

A complete test suite should also cover: invalid config values, shutdown behavior, tasks throwing exceptions, shutting down with pending jobs, and concurrent submissions from multiple callers.

## 8. When Limits Are Reached: Backpressure and Overload Policies

**Backpressure** prevents upstream work generators from continuing to push faster than downstream stages can admit or process. It can occur at APIs, queues, streams, thread pools, or dependencies.

Common options:

| Policy | Behavior | When Appropriate | Risks to Check |
| --- | --- | --- | --- |
| **Reject early** | Refuse more work when full; return overload status. | APIs where callers can retry, or optional work. | Needs clear contract; avoid retry storms. |
| **Bounded wait** | Wait only up to a duration or deadline. | Fast recovery expected and callers tolerate waiting. | Waiting still holds threads/connections; never wait forever. |
| **CallerRuns** | Submitter thread runs the task when the pool is full, per handler rules. | Some internal pipelines that naturally slow producers. | Can block HTTP/event-loop threads or trigger side effects in unexpected contexts. |
| **Degrade service** | Drop non-essential features or serve allowed cached data. | Recommendations, thumbnails, low-priority public data. | Unacceptable if it breaks monetary rules, permissions, or sensitive data. |
| **Intentional shedding** | Discard droppable data under explicit policy. | Certain metrics, low-priority logs, replaceable updates. | Dangerous if silently dropping orders, payments, or mandatory tasks. |
| **Durable queue** | Persist work to external storage for later worker processing. | Critical jobs requiring crash recovery. | Still needs size bounds, access control, retries, and deduplication. |

**No single option is "always best".** Choose based on product priorities: whether work can be rejected, whether loss is acceptable, maximum user wait tolerance, and side-effect semantics.

### What Can HTTP Return on Rejection?

A public API may use:

- **429 Too Many Requests** when limits apply per user, API key, tenant, or rate policy.
- **503 Service Unavailable** when the system temporarily lacks capacity due to overload or dependencies.
- **Retry-After** only when grounded in a reasonable retry hint; never promise "guaranteed success in 1 second".

Specific status codes are part of the API contract. **Never turn a full queue into HTTP 200** saying "done" when the task was neither processed nor accepted.

## 9. Why `CallerRunsPolicy` Is Not Automatically Safe

`ThreadPoolExecutor` offers **`CallerRunsPolicy`**, which normally makes the thread calling `execute` run the `Runnable` itself when the executor is not shut down and cannot accept more tasks.

This can **slow down the producer**, creating natural backpressure in an internal pipeline. However, it also shifts where execution occurs:

~~~text
Normal flow:
HTTP thread -> enqueue -> worker thread runs task

When CallerRuns triggers:
HTTP thread -> runs task directly
~~~

If the task takes several seconds, the HTTP thread stays occupied, causing timeouts or reducing how many concurrent requests the server handles. On an event loop, running blocking work directly can stall many unrelated connections.

Furthermore, once the executor has shut down, `CallerRunsPolicy` may **drop rejected tasks without running them** per Java's handler semantics; never treat it as a guarantee that every task ran.

Choose `CallerRuns` only when you understand the **caller's context, executor lifecycle, deadlines, and side effects**. For latency-sensitive HTTP services, explicit rejection is usually easier to reason about.

## 10. Limiting Concurrent Calls to a Dependency with `Semaphore`

Bounding one pool's workers does not necessarily bound all calls to the same dependency: other endpoints or services may use separate pools. One mechanism to **cap in-flight operations** right before a dependency is a `Semaphore`.

Java 17 example for an inventory gateway:

~~~java
import java.util.Objects;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedInventoryGateway {
    @FunctionalInterface
    public interface InventoryClient {
        String load(String productCode);
    }

    public static final class TooBusyException extends RuntimeException {
        public TooBusyException() {
            super("Inventory dependency is busy");
        }
    }

    private final Semaphore permits;
    private final InventoryClient client;

    public LimitedInventoryGateway(int maxConcurrentCalls,
                                   InventoryClient client) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        this.permits = new Semaphore(maxConcurrentCalls);
        this.client = Objects.requireNonNull(client);
    }

    public String load(String productCode) throws InterruptedException {
        Objects.requireNonNull(productCode);

        // Never let callers wait indefinitely for a permit.
        if (!permits.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new TooBusyException();
        }

        try {
            return client.load(productCode);
        } finally {
            permits.release();
        }
    }
}
~~~

Here:

- `Semaphore` limits **concurrent `client.load` calls holding permits within this instance**.
- Callers wait at most **150 ms** for a permit; this number is illustrative and must match real deadlines.
- When no permit is acquired, the method throws a dedicated overload exception instead of blindly calling the dependency.
- **`finally`** ensures the permit is released whether the client succeeds or throws.
- **`InterruptedException`** propagates to the caller instead of being swallowed.

**Note:** `Semaphore` does not automatically bound how many callers wait for permits ahead of it. If thousands of HTTP threads concurrently enter `tryAcquire` with a timeout, they still consume memory and threads. Admission control is also needed upstream.

`Semaphore` also limits only **a single instance**; with multiple replicas, total calls to Inventory can exceed the per-instance cap. Protecting a shared quota requires per-replica budgeting or an appropriate distributed rate/concurrency limiter.

### Why `release` Must Be Inside `finally`

If `release` is only called after `client.load` succeeds, a runtime exception leaks a permit. After enough failures, all permits stay permanently held and no new calls proceed.

Conversely, never release if **`tryAcquire` failed**, as that inflates available permits past the cap. Putting `if (!permits.tryAcquire(...))` before `try/finally` keeps both cases cleanly separated.

## 11. Choose Queue Capacity and Concurrency with Evidence

There is no universal formula like "8 CPU cores means queue 1,000, workers 100". Decisions must reflect **real load, resources, and latency targets**.

Variables to measure:

| Variable | What to Observe | Impact on Limits |
| --- | --- | --- |
| **Arrival rate** | Average and burst task arrival rates. | Shows the pressure generated by producers. |
| **Service time** | Average, p95, and p99 execution duration under rising load. | Shows how long each worker stays occupied. |
| **Throughput** | Actual completed items per second. | Shows true capacity, not merely acceptance rate. |
| **Queue wait time** | How long a task waits before starting. | Bounds latency and reveals backlog buildup. |
| **Memory per waiting job** | Data size and retained object references. | Determines safe queue/byte limits. |
| **Dependency capacity** | Connection pools, quotas, rate limits, sustainable dependency RPS. | Prevents concurrency from overwhelming downstream systems. |
| **SLO/latency budget** | Maximum wait users tolerate. | Excessively long queues produce stale, useless work. |
| **Burst duration** | Short spikes vs. multi-minute surges. | Separates short burst absorption from sustained under-capacity. |

**Do not set queue size by dividing memory limit by object size and calling it done.** If requests wait past their deadline, accepted work still becomes wasted even while memory remains available.

### Little's Law and Proper Usage

Under relatively stable conditions, Little's Law expresses the relationship:

\[
L = \lambda W
\]

Where:

- **L** is the average number of items inside the system.
- **λ** is the steady-state arrival/completion rate.
- **W** is the average time an item spends in the system.

Keep measurement boundaries consistent: if **L** counts both waiting and running work, **W** must cover both waiting and execution time. If measuring only the queue, both quantities must apply strictly to the queue.

Little's Law **does not create capacity**. It highlights the cost of holding large backlogs: if throughput stays constant while queued items rise, average time in the system tends to rise proportionally.

## 12. Bounding Wait Times and Task Lifecycles

An accepted task might sit for minutes before its turn comes. By then, the user may have cancelled or the result deadline may have passed.

Design should specify:

1. **Deadline:** by what timestamp must the task produce a result?
2. **Queue timeout:** should a task be skipped or cancelled if it waited too long?
3. **Execution timeout:** once running, are dependency calls time-bounded?
4. **Cancellation:** if the caller stops waiting, does the task continue or receive a cancel signal?
5. **Retries:** on retry, is sufficient total time budget left?
6. **Shutdown:** when the service stops, what happens to queued and running tasks?

An HTTP-layer timeout **does not automatically cancel** a `Runnable` already submitted to a thread pool. If the system genuinely requires aborting work, design explicit cancellation mechanisms and ensure tasks check interruption/cancellation at safe points.

Similarly, calling **`CompletableFuture.cancel`** cannot be assumed to interrupt running tasks on every executor. Understand actual executor behavior and side effects before promising cancellation.

For tasks writing data or processing payments, mid-flight cancellation also requires **transactions, idempotency, or reconciliation**, not merely interrupting threads.

## 13. Why Virtual Threads Do Not Eliminate the Need for Limits

Modern Java supports **virtual threads** (Java 21+). Virtual threads can handle many I/O-waiting tasks with lower per-thread cost than platform threads in suitable scenarios.

However:

- Many virtual threads can still generate **many concurrent calls** to databases or external APIs.
- Connection pools, rate limits, and memory remain finite resources.
- Large requests or long-lived objects still consume memory.
- Unbounded queues and missing admission control still cause backlogs.
- Certain pinning cases or incompatible blocking constructs can reduce efficiency; measure in real environments.

Therefore, **virtual threads improve concurrency implementation, not concurrency limit policies**. Tools like `Semaphore` or dependency limits remain essential to protect downstream services.

This lesson uses Java 17 for `ThreadPoolExecutor`/`Semaphore` examples; when upgrading to Java 21 with virtual threads, you must still design **capacity limits, timeouts, and backpressure**.

## 14. Monitoring to Tell Whether the System Is Truly Overloaded

Limits only help if the team can observe their behavior. Signals to track:

| Metric | Question It Answers |
| --- | --- |
| **Active workers / running tasks** | How much work is running relative to the cap? |
| **Queue depth & queue utilization** | How full is the queue right now? |
| **Queue wait p50/p95/p99** | How long do tasks wait before starting? |
| **Rejection count/rate** | How much work is rejected, and by which endpoint or tenant? |
| **Throughput & completion rate** | How much work actually finishes, not just enters? |
| **Failure/timeout/cancellation rate** | How much work fails, expires, or is cancelled? |
| **Heap/GC, thread count, connection utilization** | Are limits actually protecting system resources? |
| **Dependency latency/error rate** | Is a slow dependency driving queue growth? |
| **Oldest waiting age** | Is any item sitting in the queue excessively long? |

Seeing **queue depth = 0** is not automatically healthy: the system might have zero traffic, or it might be rejecting everything before enqueueing. Always read multiple signals together.

Conversely, a **nearly full queue** is not always an outage during a brief burst if wait times stay within SLO. Yet if queues stay full and rejections climb, inspect true capacity and admission policies.

**Alerts** should tie to SLO or operational impact, not a single isolated technical threshold.

## 15. Testing Overload and Failure Paths

Beyond unit tests for full queues, verify at the integration or load-test level:

### Scenarios to Verify

| Scenario | Expected Outcome |
| --- | --- |
| Idle / zero load | Accepts and completes tasks normally. |
| Near-capacity load | Latency and resources stay within budget. |
| Brief burst above capacity | Bounded queue grows safely without exhausting resources. |
| Sustained overload | Rejects or degrades per contract without holding unbounded work. |
| Abnormally slow dependency | Concurrent calls to the dependency stay within budget. |
| Task throws exception | Fails visibly with observable status rather than vanishing silently. |
| Client timeout / request cancel | Task behavior and side effects follow cancellation policy. |
| Executor shutting down | Stops accepting tasks as if they would be processed. |
| Multiple replicas under load | Aggregate dependency usage stays controlled. |
| Critical job & process crash | Recovery mechanism operates if required by contract. |

Do not run uncontrolled stress tests in production merely to prove limits exist. Use suitable environments, bounded load scenarios, and comparable metrics.

### Common Testing Oversights

- Asserting **`submit` returned** without verifying completion or outcome status.
- Measuring only **execution time** while ignoring **time spent in the queue**.
- Firing 100 requests in a test without ensuring **they actually run concurrently**.
- Letting a test run a few seconds and claiming "the thread pool has no deadlocks" without proper detection.
- Skipping **rejection** checks, leaving all tests green while workers silently drop tasks.
- Increasing workers to raise throughput in a tiny test without **measuring p99 and DB impact**.

A solid test needs an **oracle**: what limit must not be exceeded, what success rate is required, when rejections must occur, and what post-failure data state is expected.

## 16. Trade-Offs When Sizing Queues and Concurrency

| Choice | Benefit | Risk |
| --- | --- | --- |
| **Very small queue** | Detects overload early, holds little memory, keeps wait times short. | Rejects more during brief bursts even when recovery would be quick. |
| **Larger controlled queue** | Absorbs brief bursts, reduces transient rejections. | Raises tail latency and retained backlog. |
| **More workers** | Can boost throughput if resources exist and tasks wait on I/O. | Increases CPU/DB contention, GC, context switching, and dependency load. |
| **Fewer workers** | Protects dependencies and caps active work. | Queues form more easily when demand exceeds capacity. |
| **Long permit waits** | Avoids rejection when capacity frees up soon. | Burns request time budget and upstream resources. |
| **Early rejection** | Keeps the system healthy and failure behavior predictable. | Callers must back off or retry carefully. |

Treat limits as **part of the operational contract**, tuned with real data and verified changes rather than arbitrary constants.

## 17. Ten-Step Limit Design Workflow for a Use Case

1. **Identify the work and constrained resource.** CPU, memory, DB connections, external APIs, file descriptors, or user time budget?
2. **Classify the work.** Must it be synchronous? Can it be rejected, cancelled, retried, or intentionally dropped?
3. **Set input limits.** Element counts, byte limits, and object sizes retained per task.
4. **Set concurrency limits.** Start from measured capacity of the slowest downstream component, not just CPU core count.
5. **Set queue and wait-time limits.** Size for bursts and SLOs; never default to unbounded without justification.
6. **Pick the full-capacity policy.** Explicit rejection, bounded wait, graceful degradation, or durable queues per requirements.
7. **Protect failure paths.** Timeouts, interruption, exceptions, shutdown, retries, idempotency, and task state.
8. **Emit observability signals.** Queue depth, age, rejections, completions, latency, memory, and dependency errors.
9. **Test under representative load.** Measure baseline, burst, sustained overload, and dependency degradation.
10. **Adjust on evidence.** Raise limits only when metrics prove it improves outcomes without shifting failure elsewhere.

### Code Review Checklist

- **Where are unstarted tasks stored?** In-memory queue, broker, DB, or stream?
- **What are the queue and buffer limits?** Is total byte volume bounded?
- **At most how many tasks call the same dependency concurrently?** Are there multiple executors or replicas?
- **Who gets rejected when full?** What signal do they receive? Could it trigger retry storms?
- **Do waiting tasks have deadlines?** When expired, are tasks prevented from executing uselessly?
- **Can tasks vanish silently?** Rejection handlers, `Runnable` exceptions, shutdown, or crashes?
- **Does the API confuse "accepted" with "completed"?**
- **Do metrics, logs, and tests prove the limits work?**

## 18. Practice Scenarios

### Scenario A — Unbounded Queue to Avoid Errors

An API uses **`Executors.newFixedThreadPool(4)`** and continuously receives thousands of tasks per second. Each task retains a large byte array. Seeing that `execute` rarely fails, the team concludes the system is stable.

**Question:** Why is this conclusion weak?

**Hint:** The queue can keep accumulating tasks, retaining memory and inflating wait times. Bound task counts, payload sizes, and overload responses; measure completed throughput rather than submission rate.

### Scenario B — Raising Workers from 20 to 200

A service has a DB connection pool capped at 30, yet the app raises workers to 200 to "utilize CPU". Many workers block waiting for connections, and p99 spikes.

**Question:** Where is the primary issue?

**Hint:** Adding threads does not create more connections or DB capacity. Inspect dependency latency, cap concurrent DB-calling tasks, and track pool wait and actual throughput.

### Scenario C — `CallerRuns` on HTTP Threads

When the pool fills up, request threads execute 5-second jobs directly. The API previously responded in 100 ms.

**Question:** What can happen?

**Hint:** `CallerRuns` shifts tasks onto request threads, driving up response times and starving other incoming requests. Check deadlines and contracts, and consider explicit rejection or stateful background processing.

### Scenario D — Limit of 10 Tasks per Replica

An application runs 8 replicas, each capping concurrent external service calls at 10. The dependency allows at most 30 concurrent calls total.

**Question:** Is the per-instance limit enough?

**Hint:** No. Aggregate demand can reach 80 concurrent calls. Allocate budgets per replica or introduce appropriate coordination or shared quotas.

### Scenario E — HTTP Timed Out, Worker Still Ran

A customer submits a report request, HTTP times out, yet the job remains queued and later writes the report to storage.

**Question:** Is this necessarily a bug?

**Hint:** It depends on the contract. If the API accepts async work and returns a job ID, continuing may be right. If the contract promises cancellation on client disconnect, explicit cancellation is needed. What matters is never confusing "accepted", "processing", "completed", and "cancelled".

---

**Key Takeaway:** **Buffers, queues, and concurrent tasks must all be bounded appropriately** for memory, dependency capacity, and time budgets. Limits are not meant to reject as much as possible, but to **control overload, prevent unbounded work retention, and keep failure behavior predictable**. Combine admission control, backpressure, timeouts, observability, and testing before ever increasing thread counts or queue sizes.
