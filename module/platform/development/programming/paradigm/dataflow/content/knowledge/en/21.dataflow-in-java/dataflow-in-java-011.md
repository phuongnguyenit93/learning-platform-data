# Virtual Threads in JDK 21 and Limits on Compute-Heavy Work

> **Key idea:** Virtual threads in JDK 21 make the thread-per-task concurrency model practical, especially when tasks frequently wait on I/O. They do not make CPUs run faster and do not replace dataflow design, load limiting, or backpressure. For compute-heavy work, throughput remains bounded by CPU cores; spawning millions of virtual threads adds no compute capacity and can exhaust memory, queues, or downstream resources.

This lesson belongs to the **Dataflow in Java** chapter of the **DATAFLOW_PROGRAMMING** module. It places virtual threads inside the task graph model: sources generate work, operators transform or invoke services, edges pass results, schedulers decide where tasks run, and sinks persist outcomes. The focus is on understanding virtual threads, carrier threads, blocking, and pinning in JDK 21; distinguishing I/O-bound from CPU-bound work; picking executors per workload; bounding in-flight tasks; and combining CompletableFuture without losing concurrency control.

## 1. What Problem Do Virtual Threads Solve?

Server applications typically handle many concurrent requests. One request might:

1. Read a message from a queue.
2. Query a database.
3. Call another HTTP service.
4. Transform the result.
5. Write data or return a response.

For most of the time spent waiting on databases or networks, traditional threads still occupy a platform thread. Platform threads map directly to OS threads and carry substantial creation, stack, and scheduling costs. If every request holds a platform thread, concurrent request counts are quickly capped by memory and OS thread management limits.

Virtual threads are lightweight threads managed by the JVM. JDK 21 finalized this feature so applications can create many threads for many tasks without tying up a dedicated platform thread while tasks wait on supported I/O operations.

~~~mermaid
flowchart TD
    R["Incoming requests"] --> V["Virtual thread per task"]
    V --> I["Blocking I/O"]
    I --> C["Carrier platform thread"]
    C --> S["JVM virtual-thread scheduler"]
    S --> D["Database / HTTP service"]
~~~

When a virtual thread hits a blocking operation from which the JDK can unmount it, the carrier thread is released to run another virtual thread. Once I/O completes, the virtual thread resumes on an available carrier.

Crucial point: virtual threads lower concurrency management overhead while tasks wait; they do not increase the number of CPU instructions hardware can execute simultaneously.

### Learning Objectives

After this lesson, you will be able to:

1. Explain virtual threads and carrier threads in JDK 21.
2. Identify I/O-bound and CPU-bound workloads.
3. Choose virtual threads for blocking I/O and suitable executors for CPU work.
4. Understand pinning when virtual threads block inside certain code regions.
5. Bound in-flight tasks, queues, and downstream resources.
6. Combine virtual threads with CompletableFuture per stage.
7. Preserve ordering, cancellation, timeout, and failure semantics in pipelines.

## 2. Virtual Threads vs. Platform Threads

Java has two common thread types:

| Characteristic | Platform thread | Virtual thread |
| --- | --- | --- |
| Scheduled by | OS, coordinated with JVM | JVM scheduler on carrier threads |
| Relationship to OS thread | Usually mapped 1:1 to an OS thread | Mounted onto and unmounted from carriers |
| Creation cost | Higher | Substantially lower |
| Best suited for | Long-lived CPU workers, bounded thread pools | High-concurrency tasks frequently waiting on I/O |
| Should it be pooled? | Usually yes, to cap workers | Generally no; create one virtual thread per task |
| CPU execution capacity | Bounded by CPU cores | Also bounded by CPU cores |

A virtual thread is still a Java Thread object. Familiar APIs such as Thread.currentThread(), interrupt(), and join() still apply. However, do not assume virtual threads share the same cost or scheduling behavior as platform threads.

### 2.1. Creating Virtual Threads

You can start one directly:

~~~java
Thread thread = Thread.ofVirtual()
    .name("lookup-", 0)
    .start(() -> callBlockingService());

thread.join();
~~~

Or use an executor following the thread-per-task model:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customer =
        executor.submit(() -> loadCustomer(customerId));

    Customer result = customer.get();
}
~~~

Executors.newVirtualThreadPerTaskExecutor() spawns a fresh virtual thread for every submitted task. It is not a fixed-worker pool. Closing the executor waits for submitted tasks to finish per ExecutorService lifecycle rules.

### 2.2. Do Not Pool Virtual Threads Like Platform Threads

A platform thread pool reuses a fixed set of workers to avoid creating too many OS threads. With virtual threads, the design model is creating one virtual thread per task and letting it terminate when done.

There is no reason to create a small pool of 100 virtual threads to reuse. To limit concurrent calls to a database or API, limit those resources via semaphores, connection pools, rate limiters, or admission control. Number of virtual threads and allowed concurrent operations are two separate concepts.

## 3. Carrier Threads and Mount/Unmount Mechanics

A virtual thread does not run directly on its own OS thread. When executing, it is mounted onto a platform thread called a carrier thread.

Conceptually:

1. The scheduler picks a runnable virtual thread.
2. The virtual thread mounts onto a carrier.
3. The JVM runs the virtual thread's code on that carrier.
4. If the virtual thread hits an unmount-capable blocking operation, it yields the carrier.
5. Once the operation finishes, the virtual thread becomes runnable again and is scheduled to resume.

~~~mermaid
sequenceDiagram
    participant V as Virtual thread
    participant C as Carrier thread
    participant IO as I/O service
    V->>C: Mount and execute
    C->>IO: Start blocking I/O
    Note over V,C: Virtual thread unmounts
    C->>C: Run another virtual thread
    IO-->>V: I/O completes
    Note over V,C: Virtual thread becomes runnable
    V->>C: Mount on an available carrier
    C-->>V: Continue task
~~~

Carrier threads are reused across many virtual threads over time. Therefore, do not tie business state to carrier threads or assume a virtual thread always resumes on the same OS thread.

### 3.1. Blocking Can Free the Carrier

Many blocking operations in JDK APIs, particularly network I/O operations, integrate so virtual threads unmount while waiting. This lets an application keep many waiting requests alive without dedicating a platform thread to each.

However, not every native library, foreign call, or blocking primitive can unmount. Verify the libraries in use and measure in realistic environments.

## 4. Distinguishing I/O-Bound and CPU-Bound Workloads

This is the single most important decision when adopting virtual threads.

| Workload type | Most time spent on | Examples | Typically suitable strategy |
| --- | --- | --- | --- |
| **I/O-bound** | Waiting on network, database, file, or service | HTTP calls, DB queries, socket reads | Virtual thread per task |
| **CPU-bound** | Continuous computation | Compression, encryption, image processing, scoring | CPU-bounded platform thread pool |
| **Mixed** | Alternating compute and I/O waits | Validate, enrich via API, compute price | Split stages by workload type |

A single request can mix both I/O-bound and CPU-bound steps, such as reading a customer profile from a database and then running a scoring algorithm. Never assume an entire request falls under one workload profile.

### 4.1. I/O-Bound

A task might spend 5 ms on CPU and 200 ms waiting on a database. While waiting, the virtual thread can unmount, freeing the carrier for another task.

With many such concurrent requests, virtual threads increase concurrent in-flight requests without requiring an equal number of platform threads.

### 4.2. CPU-Bound

A continuously computing task that never blocks holds its carrier while running. A virtual thread does not yield its carrier simply because it has run for a long time or other virtual threads are waiting.

If a machine has 8 usable CPU cores, parallel CPU execution remains bounded near 8 cores' capacity depending on load and runtime. Creating 100,000 virtual threads running CPU loops does not turn 8 cores into 100,000 cores.

### 4.3. Approximate Capacity Formula

If each task takes an average $t_{cpu}$ seconds of CPU and $N$ effective cores are available, ideal CPU throughput is bounded near:

\[
Throughput_{max} \approx \frac{N}{t_{cpu}}
\]

This is only a simplified upper bound excluding memory bandwidth, lock contention, garbage collection, scheduling, and OS overhead. Increasing virtual thread counts never increases $N$.

## 5. Why Virtual Threads Do Not Speed Up Compute-Heavy Work

Virtual threads are a concurrency model, not a mechanism to increase compute power.

For CPU-bound tasks:
- Non-blocking code keeps virtual threads mounted on carriers.
- Many CPU-bound virtual threads contend for the same pool of carriers.
- Creating and scheduling excessive tasks adds scheduling overhead.
- Other I/O-bound tasks may wait longer for carriers if carriers are monopolized.
- Task, future, and payload memory still grows with submitted task counts.

Ineffective example:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Image image : images) {
        executor.submit(() -> computeExpensiveTransform(image));
    }
}
~~~

With millions of images, the program spawns huge numbers of virtual threads and tasks simultaneously. CPU stays capped while queued task objects, futures, inputs, and outputs drive up memory usage.

A better strategy is:
1. Bound the number of CPU workers.
2. Keep queues at a finite capacity.
3. Admit only as much work as the system can comfortably process.
4. Forward results downstream as capacity opens.
5. Measure CPU utilization, queue wait, and latency to tune.

## 6. Choosing the Right Executor per Stage

Do not share one executor across every stage if stages have different profiles.

| Stage | Suggested executor | Reason |
| --- | --- | --- |
| Blocking HTTP/database | Virtual-thread-per-task executor | Tasks unmount while waiting on I/O |
| CPU transform | Fixed/bounded platform-thread executor | Caps workers to CPU capacity |
| Periodic scheduling | Appropriate scheduled executor | Manages execution timing |
| Per-key ordered work | Serial executor or partitioned workers | Preserves per-key ordering |
| Downstream-limited tasks | Executor paired with admission control | Prevents exhausting connections/rate limits |

### 6.1. Bounded CPU Executor

Example creating a fixed-worker CPU pool with a bounded queue:

~~~java
int cpuWorkers = Runtime.getRuntime().availableProcessors();
int queueCapacity = 500;

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    Thread.ofPlatform().name("cpu-", 0).factory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

A bounded queue lets the system reject or throttle when producers submit faster than CPU speed. AbortPolicy throws RejectedExecutionException; callers handle it via bounded retries, overload errors, or pausing intake.

Do not swap a bounded queue for an unbounded one unless explicit memory bounds and admission policies exist.

### 6.2. Do Not Let CPU Stages Monopolize I/O Executors

If a long-running CPU stage runs on the same executor serving blocking I/O, it can delay requests waiting for carriers or workers to resume. Separating executors by workload limits blast radius and eases stage-level observability.

## 7. Pinning in JDK 21

A virtual thread can become **pinned** to its carrier in certain execution contexts. When pinned, a virtual thread cannot unmount during blocking operations, keeping its carrier occupied.

In JDK 21, common causes are executing blocking operations while holding a synchronized monitor, or executing inside native/foreign calls where the JVM cannot safely unmount.

Example:

~~~java
synchronized (lock) {
    return blockingHttpCall();
}
~~~

If blockingHttpCall() waits for a long time, the virtual thread may stay pinned while holding the monitor. Many such tasks reduce carriers available for other virtual threads.

### 7.1. Reducing Pinning Risk

- Never hold monitors across slow I/O calls.
- Keep synchronized critical sections short.
- Perform I/O outside synchronized blocks.
- Consider ReentrantLock for locked regions where tasks may block, after verifying lock semantics and usage.
- Inspect native/foreign libraries that may pin carriers during blocking.
- Monitor pinning with Java Flight Recorder and load testing.

Example separating I/O from a critical section:

~~~java
Request request;

synchronized (lock) {
    request = createRequestFromSharedState();
}

Response response = blockingHttpCall(request);

synchronized (lock) {
    applyResponse(response);
}
~~~

Splitting like this is only valid if business rules tolerate state changing during the I/O call. If invariants must hold across the entire operation, design transactions/versioning or proper protocols rather than merely dropping locks.

### 7.2. Do Not Eliminate Every synchronized Block

Pinning does not mean synchronized is always wrong. Short, non-blocking synchronized sections remain appropriate. The problem is holding a monitor across operations that may block for long durations.

In JDK 21, JFR provides the `jdk.VirtualThreadPinned` event to help detect prolonged pinning. Combine this event with thread dumps and profiling to identify root causes.

## 8. Virtual Threads Do Not Automatically Create Backpressure

newVirtualThreadPerTaskExecutor() spawns one virtual thread per submitted task. It places no limit on queued tasks or simultaneous database requests.

If a producer emits 1 million tasks and submits all immediately:
- Huge numbers of virtual threads can be created.
- Many requests, payloads, and futures sit in memory.
- Connection pools or API quotas can be exhausted.
- Slow downstream causes pending tasks to pile up.
- Latency and shutdown duration climb.

Backpressure requires a mechanism bounding admitted work against processing capacity.

~~~mermaid
flowchart LR
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded in-flight tasks"]
    Q --> V["Virtual threads"]
    V --> D["Database / HTTP"]
    D --> R["Results"]
    R --> S["Sink"]
    A -. "Capacity full: wait or reject" .-> P
~~~

### 8.1. Ways to Limit Load

- **Bounded in-flight:** submit at most $K$ incomplete tasks.
- **Semaphore:** bound concurrent operations against a resource.
- **Connection pool:** bound physical DB connections.
- **Rate limiter:** bound requests per unit time.
- **Bounded queue:** bound items awaiting processing.
- **Admission control:** reject or defer work beyond capacity.
- **Deadline/timeout:** drop tasks whose useful window expired.

Avoid merely placing a semaphore inside each task while submitting infinitely. That still creates masses of virtual threads waiting on permits. To bound both memory and thread counts, acquire capacity before submission or use a finite in-flight window.

## 9. Example: Bounding In-Flight I/O Tasks

The following example allows at most `maxInFlight` submitted-but-incomplete requests. ExecutorCompletionService retrieves results in completion order, letting the producer submit another item as each slot frees.

~~~java
static void processBounded(
    List<Request> requests,
    int maxInFlight
) throws Exception {
    if (maxInFlight <= 0) {
        throw new IllegalArgumentException("maxInFlight must be positive");
    }

    try (ExecutorService ioExecutor =
             Executors.newVirtualThreadPerTaskExecutor()) {

        CompletionService<Response> completed =
            new ExecutorCompletionService<>(ioExecutor);

        Iterator<Request> input = requests.iterator();
        int inFlight = 0;

        while (input.hasNext() || inFlight > 0) {
            while (input.hasNext() && inFlight < maxInFlight) {
                Request request = input.next();
                completed.submit(() -> blockingFetch(request));
                inFlight++;
            }

            Response response = completed.take().get();
            persist(response);
            inFlight--;
        }
    }
}
~~~

Key properties of this example:
- At most `maxInFlight` I/O tasks are running or waiting.
- The producer reads more inputs only when a slot opens.
- Results are handled in completion order.
- If source ordering must be preserved, attach sequence numbers/indices and add a bounded reorder buffer before the sink.
- If a task fails, `get()` throws ExecutionException; callers must define retries, DLQ, or pipeline abort.

The requests list here is already in memory. For large or infinite sources, replace it with an iterator/cursor/streaming source and keep only a bounded in-flight window and result buffer.

### 9.1. When to Use Semaphore

A Semaphore helps protect a shared resource, such as capping calls to an API at 40. Acquire a permit before calling the API and always release in finally.

~~~java
Semaphore apiPermits = new Semaphore(40);

Response callApi(Request request) throws Exception {
    apiPermits.acquire();
    try {
        return blockingApiCall(request);
    } finally {
        apiPermits.release();
    }
}
~~~

When running on virtual threads, waiting for a permit can yield the carrier. Still, producers must bound submitted task counts to avoid spawning huge numbers of virtual threads waiting on the semaphore.

## 10. Bounding CPU Stages with Platform Thread Pools

For compute-heavy work, use an executor with a fixed worker count near available CPU cores. Example:

~~~java
int workers = Runtime.getRuntime().availableProcessors();

try (ExecutorService cpuExecutor =
         Executors.newFixedThreadPool(workers)) {

    List<Future<Score>> futures = records.stream()
        .map(record -> cpuExecutor.submit(() -> computeScore(record)))
        .toList();

    for (Future<Score> future : futures) {
        consume(future.get());
    }
}
~~~

This is a minimal example, yet `newFixedThreadPool` uses an unbounded queue. For fast producers or large record counts, prefer `ThreadPoolExecutor` with a bounded queue as shown earlier and handle rejections.

If CPU task durations vary wildly, benchmark worker counts and partitioning strategies. More workers than cores do not automatically boost throughput; they can add context switching, cache misses, and contention.

### 10.1. Can Parallel Streams Replace CPU Executors?

Parallel streams are an option for splittable computations with valid combining rules. They typically use the shared ForkJoinPool. Do not use parallel streams to orchestrate blocking I/O or replace pipelines needing explicit queues, cancellation, rate limits, and backpressure.

When isolating CPU load from other tasks, dedicated executors offer tighter control. When using parallel streams, ensure associative reductions and no unsafe shared mutable state.

## 11. Combining Virtual Threads and CPU Executors in One Pipeline

A realistic graph can separate stages by workload:

~~~mermaid
flowchart LR
    S["Input source"] --> C["CPU validation / transform"]
    C --> V["Virtual-thread I/O enrichment"]
    V --> A["CPU aggregation"]
    A --> K["Sink"]
~~~

Example using CompletableFuture:

~~~java
CompletableFuture<EnrichedOrder> pipeline =
    CompletableFuture
        .supplyAsync(
            () -> normalizeAndScore(order),
            cpuExecutor
        )
        .thenCompose(normalized ->
            CompletableFuture.supplyAsync(
                () -> blockingCustomerLookup(normalized),
                ioExecutor
            )
        );
~~~

- CPU transforms run on the bounded platform executor.
- Blocking lookups run on the virtual-thread-per-task executor.
- thenCompose chains asynchronous stages and flattens nested CompletionStages.
- If any stage fails, the combined future completes exceptionally unless recovered.

Do not omit the executor from supplyAsync for blocking or CPU tasks unintentionally. Overloads without an executor default to the common pool, causing contention with other work.

### 11.1. Where Do Continuations Run?

thenApply or thenCompose without the Async suffix may run on the thread that completed the prior stage or the calling thread if already done. Never assume non-async continuations always run on a separate executor.

If a continuation performs heavy CPU work or blocking I/O, choose the target executor explicitly via thenApplyAsync/thenComposeAsync.

~~~java
CompletableFuture<Result> result =
    fetchAsync(request, ioExecutor)
        .thenApplyAsync(this::computeResult, cpuExecutor);
~~~

### 11.2. Errors and Timeouts

Use exceptionally, handle, or whenComplete as appropriate:
- exceptionally: convert errors into fallbacks/alternative results.
- handle: inspect both result and error to map into a new result.
- whenComplete: observe completion, typically for logging/metrics.

Timing out a CompletableFuture does not guarantee underlying I/O stopped. Use timeouts in client/socket/database APIs alongside cancellation and interruption where libraries support them; never assume orTimeout cancels running side effects automatically.

## 12. Ordering When Multiple Virtual Threads Process the Same Key

Spawning a virtual thread per event allows multiple events for the same entity to run concurrently. If order matters to business logic, enforce ordering at the right boundary.

Example:

~~~text
OrderCreated(order-42, version=1)
PaymentCaptured(order-42, version=2)
OrderShipped(order-42, version=3)
~~~

If all three events are submitted independently, OrderShipped could finish before PaymentCaptured. Virtual threads do not automatically preserve per-key ordering.

Options:
- Partition the source by entity key and process sequentially within each partition.
- Use serial executors/actor mailboxes per key or key group.
- Attach sequences/versions and reject or buffer out-of-order events.
- Parallelize only across independent keys.
- Use optimistic version checks or transactions when multiple workers update shared state.

Never spawn a thread per event assuming the scheduler preserves source order.

## 13. Cancellation, Interruption, and Deadlines

Virtual threads follow Java's standard Thread interruption model. When a task is cancelled or a request expires, code must respond to interrupts and close resources properly.

Example:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
~~~

Never swallow InterruptedException and keep running as if nothing happened. Restoring the interrupt flag lets higher layers observe the stop request.

A pipeline should define:
- Overall request deadline.
- Per-dependency timeouts.
- Cancellation propagation across stages.
- Resource cleanup on task cancellation.
- Idempotency for side effects that may have been dispatched before timeout.

A timeout never proves a remote server did not execute an operation. For writes or payments, use idempotency keys or status queries before retrying.

## 14. ThreadLocal and Context in Virtual Threads

Virtual threads support ThreadLocal, yet creating huge thread counts raises overhead if every thread retains large objects or private caches.

Consider:
- Never place large caches inside ThreadLocal.
- Never use ThreadLocal as a business state store.
- Clear temporary values when done.
- Pass context explicitly via parameters or appropriate context abstractions.
- Check whether logging/tracing/security libraries store context in ThreadLocal.

A virtual thread is not a shared carrier holding application-wide state. Data placed in a virtual thread's ThreadLocal belongs to that virtual thread; never expect it to persist across different tasks.

## 15. Virtual Threads vs. Reactive Streams

Virtual threads and Reactive Streams solve related but distinct problems.

| Aspect | Virtual threads | Reactive Streams |
| --- | --- | --- |
| Model | Thread-per-task | Publisher/Subscriber and demand |
| Waiting on I/O | Can block sequentially; virtual thread unmounts | Typically expressed as non-blocking callbacks/operators |
| Backpressure | Not built-in; needs admission control | Built-in demand protocol via request(n) |
| Code style | Close to sequential imperative code | Asynchronous operator pipelines |
| Resource limits | Semaphores, bounded queues, connection pools | Demand, buffer limits, concurrency limits |
| Best suited for | High-concurrency blocking I/O tasks | Asynchronous data streams with explicit demand |

You can use virtual threads to invoke a blocking API inside a service orchestrated by Reactive Streams, provided you avoid blocking event-loop threads. Offload blocking work to an appropriate scheduler/executor and keep concurrency bounded.

Virtual threads do not turn a data source into a demand-driven stream. If a producer emits infinitely fast, the program still needs bounded queues and admission caps.

## 16. Downstream Resources Are the Real Limit

Virtual threads make creating many waiting tasks cheap, yet databases and external services retain finite capacities.

Examples:
- A database allows only 100 connections.
- A partner API allows only 500 requests/second.
- Object storage has throughput limits.
- Memory fits only so many active payloads.

If 50,000 virtual threads simultaneously query a database with 100 connections, 49,900 tasks wait for connections. Although lighter than platform threads, they still retain stack state, request contexts, and payload data.

Size concurrency to downstream capacity, not to how many virtual threads the JVM can create.

### 16.1. Queueing and Latency

When arrival rates exceed service rates for sustained periods, queues grow. Adding threads only changes how waiting tasks are represented; it does not fix throughput imbalances.

Monitor:
- Arrival rate and completion rate.
- In-flight count.
- Queue wait time.
- Service time and tail latency.
- Connection pool wait time.
- Rejection/timeout rates.
- Memory occupied by waiting requests and responses.

## 17. Observability and Diagnostics

Useful signals when operating virtual threads:

- Live virtual thread counts and task completion counts.
- Carrier utilization and CPU utilization.
- Time spent waiting on I/O versus CPU time.
- Requests waiting on connections/permits.
- Pinning events and associated stack traces.
- Queue depth, in-flight counts, and rejection rates.
- p50/p95/p99 latencies.
- Timeouts, cancellations, and retry counts.
- Allocation rates, heap usage, and garbage collection.

Use Java Flight Recorder, thread dumps, and profilers to distinguish tasks waiting on I/O, pinned on monitors, or consuming CPU. A thread dump containing many virtual threads does not automatically mean failure; correlate with states, wait times, and throughput.

## 18. Common Mistakes

### 18.1. Using Virtual Threads for Every Computation

CPU-bound tasks are not accelerated by virtual threads. Use a CPU executor with finite workers.

### 18.2. Submitting Unbounded Tasks Because Virtual Threads Are Cheap

Tasks, payloads, futures, and contexts still consume memory. Bound in-flight work and admission.

### 18.3. Confusing Virtual Threads with Backpressure

Virtual threads do not throttle producers to consumer speed. Use bounded queues, semaphores, or demand protocols.

### 18.4. Holding synchronized Across Slow Service Calls

In JDK 21, blocking while holding a monitor can pin a virtual thread to its carrier. Shrink critical sections or adjust synchronization designs.

### 18.5. Using the Common Pool for Blocking I/O

Blocking tasks starve other work sharing the ForkJoinPool. Choose and pass explicit executors.

### 18.6. Assuming Completion Order Matches Submission Order

Tasks running concurrently can finish out of order. Use partitioning, sequences, or reorder buffers when ordering matters.

### 18.7. Treating Timeouts as Proof Side Effects Never Happened

Remote services may have processed requests before client timeouts fire. Use idempotency and state queries.

### 18.8. Storing Large Data in ThreadLocal

High virtual thread counts amplify context and memory costs. Pass required data explicitly.

## 19. Workflow for Designing a Dataflow Using Virtual Threads

1. **Draw the graph:** identify sources, operators, edges, and sinks.
2. **Classify stages:** I/O-bound, CPU-bound, or mixed.
3. **Choose executors:** virtual threads for blocking I/O; bounded platform pools for CPU work.
4. **Define capacities:** limit connections, API rates, queues, and in-flight tasks.
5. **Preserve ordering:** identify keys, partitions, and sequences/versions.
6. **Define failures:** retries, timeouts, cancellation, fallbacks, and DLQs.
7. **Check for pinning:** locate blocking inside synchronized/native calls.
8. **Audit context:** ThreadLocal, tracing, and security contexts.
9. **Load-test:** measure throughput, latency, CPU, memory, queues, and downstream waits.
10. **Stress-test limits:** ramp load smoothly, observe saturation and rejections.
11. **Tune:** adjust concurrency/windows/queues to real capacities.
12. **Verify edge cases:** restarts, cancellations, dependency errors, and duplicate side effects.

Every stage should carry an operational contract: executor type, concurrency limit, queue capacity, timeout, retry policy, ordering, and metrics.

## 20. Applied Example: Processing Orders with I/O and CPU Work

A pipeline receives orders and executes:
- Structural validation and risk scoring (CPU).
- Customer info lookup from an external service (I/O).
- Shipping fee calculation (CPU).
- Writing results to a database (I/O).

Requirements:
1. CPU stages run with a finite worker count.
2. HTTP lookups use virtual threads.
3. No more than 80 lookups in flight simultaneously.
4. Every request has a deadline.
5. Events for the same order preserve version order.
6. When the database/API overloads, the pipeline slows intake or rejects in a controlled way.

Design the graph and answer:

1. Why not use a single virtual-thread executor for every stage?
2. Should the limit of 80 sit before submission, inside the task, or at the HTTP client?
3. If a semaphore is inside the task while 100,000 tasks are submitted immediately, what problem remains?
4. When a lookup times out, can you assume the service never processed the request?
5. How do you ensure event version 3 never overwrites before version 2?
6. When the CPU queue fills, what should the producer do?
7. Which metrics reveal whether the bottleneck is CPU, database, or API?

<details>
<summary>Suggested Solution</summary>

Use a bounded platform executor for CPU steps to cap workers to machine capacity. Use a virtual-thread-per-task executor for blocking HTTP I/O, while bounding in-flight counts before submission or via an admission window. A semaphore inside tasks limits actual API calls, yet unbounded submission still spawns vast numbers of virtual threads waiting on permits and retaining request contexts.

A timeout only indicates the client stopped waiting; the remote service may have received or executed the request. Use idempotency keys and status queries for side effects. Preserve per-order ordering via partitioning/serial processing or sequence/version checks. When the CPU queue fills, block the producer within bounds, return overload responses, or spill to durable backlogs per contract; never divert to unbounded queues. Monitor CPU utilization/queue wait, connection pool wait, API latency/rate limits, in-flight counts, and p99 to locate bottlenecks.

</details>

### Self-Check Questions

1. **Which workloads suit virtual threads best?** High-concurrency tasks frequently waiting on blocking I/O.
2. **Do virtual threads speed up CPU-bound tasks?** No; CPU throughput remains bounded by cores and hardware capacity.
3. **What is a carrier thread?** The platform thread a virtual thread mounts onto to execute.
4. **What is pinning?** When a virtual thread cannot unmount from its carrier in certain contexts such as blocking while holding a monitor in JDK 21.
5. **Should virtual threads be pooled?** Generally no; create one virtual thread per task.
6. **Do virtual-thread executors provide backpressure?** No; admission control and in-flight limits are required.
7. **Why separate CPU and I/O executors?** To bound CPU workers and prevent compute work from impacting I/O-waiting stages.
8. **Where do non-Async CompletableFuture continuations run?** Possibly on the thread completing the prior stage or the calling thread if already complete.
9. **Do timeouts cancel remote side effects?** Not guaranteed; use client timeouts/cancellation and idempotency.
10. **Are virtual threads Reactive Streams?** No; they follow a thread-per-task model without a built-in demand protocol.

## 21. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Virtual thread** | Lightweight JVM-managed thread suited for high-concurrency waiting tasks |
| **Platform thread** | Thread mapped to an OS thread |
| **Carrier thread** | Platform thread executing a mounted virtual thread |
| **Mount/unmount** | Attaching a virtual thread to a carrier and detaching when possible |
| **Pinning** | Virtual thread held on a carrier across an un-unmountable region |
| **I/O-bound** | Work spent primarily waiting on I/O |
| **CPU-bound** | Work spent primarily consuming CPU |
| **Thread-per-task** | Creating a dedicated thread per task |
| **Admission control** | Regulating new task intake according to capacity |
| **In-flight** | Admitted tasks not yet completed |
| **Backpressure** | Throttling upstream rate to downstream capacity |
| **Bounded queue** | Queue with finite capacity |
| **ForkJoinPool** | Pool for executing and splitting tasks, often used in parallel computations |
| **Idempotency key** | Stable identifier recognizing retried requests |
| **Deadline** | Final timestamp by which a result remains useful |
| **Reactive Streams** | Publisher/Subscriber protocol with demand and backpressure |

## 22. Conclusion

Virtual threads in JDK 21 make the thread-per-task model viable at scale, particularly when tasks regularly wait on blocking I/O. They reduce platform-thread overhead and allow clearer sequential code organization, yet create no extra CPU capacity, do not cap submitted task counts, and do not provide built-in backpressure.

Classify workloads before selecting executors: virtual threads for blocking I/O, bounded platform pools for CPU-bound work, and admission control for every finite resource. Monitor pinning, queues, downstream capacity, ordering, cancellation, and timeouts. Combined properly, virtual threads become a practical execution option in dataflow graphs without losing load control or program semantics.
