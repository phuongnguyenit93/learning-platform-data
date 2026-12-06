# Distinguishing Concurrency, Parallelism, and Asynchrony

> **Chapter:** Concurrency and Parallelism  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. State the exact meaning of **concurrency**, **parallelism**, and **asynchrony**; avoid using the three terms as synonyms.
2. Distinguish between **having multiple tasks making progress**, **executing simultaneously on multiple processing units**, and **a call that does not wait immediately for the result**.
3. Explain the difference between **synchronous/asynchronous** and **blocking/non-blocking**, including the case where an asynchronous API still has a worker performing thread-blocking I/O.
4. Write Java 17 using `ExecutorService`, `Future`, and `CompletableFuture`; compare results with the sequential approach without depending on task completion order.
5. Identify stages suited for I/O-bound concurrency versus CPU-bound parallelism, and choose worker/in-flight/rate limits based on resources.
6. Prevent race conditions, deadlocks, lost updates, unbounded queues, duplicate-adding retries, order changes, and incomplete report emission errors.
7. Apply these concepts in batch, streaming, and distributed processing with state, checkpoints, backpressure, and result reconciliation.

## 2. Problem Statement: Transaction Enrichment Pipeline

Suppose a job processes one million `PAID` transactions. Each record needs to:

1. Parse and validate `amount`, `customerId`, and `eventTime`.
2. Fetch `customerTier` from the customer profile service.
3. Transform the data and accumulate `SUM/COUNT` by `(businessDay,customerTier)`.
4. Write the report to the sink after verification.

```mermaid
flowchart LR
    S[(Transaction source)] --> V["Parse / validate"]
    V --> L["Customer profile lookup"]
    L --> T["Transform / groupBy"]
    T --> M["Merge / finalize"]
    M --> O[(Report sink)]
    L --- A[(External service)]
```

If each external service call takes 100 milliseconds and the program waits for one record to finish before moving to the next, network wait time can dominate most of the work. We can manage multiple lookup requests in flight to utilize the time while other requests are waiting.

If the parse/transform step is very CPU-heavy, multiple processing cores can split the record set into chunks and compute them at the same time. If the lookup API can return an object representing **a result that will be available in the future**, the coordinating thread does not need to wait immediately at the call site.

Those are three related—but **not identical**—concerns: concurrency, parallelism, and asynchrony.

## 3. Three Core Concepts

| Concept | Question it answers | Characteristic |
|---|---|---|
| **Concurrency** | Can the system manage and make progress on **multiple tasks within the same period**? | Tasks may interleave; they do not necessarily run at the exact same instant |
| **Parallelism** | Do multiple tasks **execute at the same time** on different processing units? | Overlapping execution in time; typically utilizes multiple CPU cores/devices |
| **Asynchrony** | Must the caller **wait for the result at the call site**, or can it continue and receive the result later? | The call initiates the work and returns; the result can be delivered via a future, callback, or event |

**Concurrency** is a way of structuring work so that multiple activities can coexist and make progress. A single-core CPU can interleave tasks: sometimes processing A, sometimes processing B, or switching to B while A waits for I/O.

**Parallelism** is the situation where multiple activities actually execute at the same time. On a multi-core machine, two computation tasks can run on two different cores. Parallelism is one way to achieve concurrency, but concurrency does not guarantee parallelism.

**Asynchrony** is a property of the **interaction between the caller and the result**. A function can return a `CompletableFuture` right after sending a request, while the work continues elsewhere. Using a `Future` type by itself does not prove that multiple cores are computing simultaneously or that the I/O is non-blocking.

### One-sentence takeaways

- **Concurrency:** multiple tasks are **in progress**.
- **Parallelism:** multiple tasks are **truly executing simultaneously**.
- **Asynchrony:** the caller **receives the result later, without waiting immediately upon initiation**.

Do not claim that every multi-threaded algorithm is faster, every async API runs on multiple cores, or every pipeline with multiple partitions executes in parallel.

## 4. Timeline View

### 4.1. Sequential: finish A before starting B

```text
Time →
Main thread: [ Task A CPU / I/O wait ][ Task B CPU / I/O wait ]
             A completes              B starts
```

This is a sequential processing flow and is typically **synchronous** if function A only returns after producing the final result.

### 4.2. Concurrency via interleaving on a single execution unit

```text
Time →
CPU/Core 1: [A1][B1][A2][B2][A3][B3]
             ↑       ↑
           switching between tasks
```

A and B are both within the system's active work window, but they are not running on the CPU at the exact same instant. Interleaving may come from the scheduler or an event-loop/cooperative-scheduling mechanism depending on the runtime.

### 4.3. Parallelism across multiple processing units

```text
Time →
CPU/Core 1: [ A1 ][ A2 ][ A3 ][ A4 ]
CPU/Core 2: [ B1 ][ B2 ][ B3 ][ B4 ]
             | two CPUs work together |
```

In practice, the runtime/OS can migrate tasks across cores, pause threads, or throttle resources. Therefore, seeing two `Thread`s in Java is **not enough** to prove that two tasks actually ran in parallel at every moment.

### 4.4. Asynchrony: initiate now and receive the result later

```text
Time →
Caller:  [send request A] [do work B] [...wait if needed] [read result A]
Service:             [ process A ... return result ]
```

The caller can continue independent work while A is not yet finished. If you call `join()` immediately after `supplyAsync()` and do nothing else, the program still **blocks the calling thread at `join`**; it does not exploit much of the benefit of an asynchronous structure.

## 5. Four Easily Confused Axes: Synchronous, Asynchronous, Blocking, Non-blocking

**Synchronous/asynchronous** describes **how the caller receives the result**. **Blocking/non-blocking** describes whether an operation forces **the calling thread to wait**. The two axes are related but not identical.

| Situation | Calling interface | Is any thread blocked? | What to watch out for |
|---|---|---|---|
| `profileClient.get(id)` waits for HTTP response and returns profile | Synchronous | The calling thread is blocked while waiting | Easy to write; throughput can be dominated by I/O |
| `CompletableFuture.supplyAsync(() -> blockingGet(id), pool)` | Asynchronous to the caller | **The worker in the pool is still blocked** by `blockingGet` | An async wrapper does not turn an I/O library into non-blocking |
| Non-blocking HTTP client returning `CompletableFuture` | Asynchronous | May not hold a dedicated worker waiting for the entire request duration | The caller can still block if it calls `get()`/`join()` |
| Event loop receives events and runs short callbacks | Event-driven asynchronous | The event-loop thread must not be blocked for long | Long CPU/blocking callbacks can stall all other events |

**Example:** `Thread.sleep(100)` does not use CPU for computation during 100 ms, yet the sleeping thread **cannot perform other work** until it wakes up. A truly asynchronous I/O mechanism can register a completion handler and leave the thread free to serve other tasks.

### "Non-blocking" also has multiple meanings

In I/O APIs, non-blocking usually means the operation does not need to hold a thread waiting for data. In concurrent algorithms, a **non-blocking algorithm** (lock-free/wait-free) refers to progress guarantees under contention, not "making an async HTTP call." When discussing design, clarify which meaning is intended.

## 6. Choosing Execution Strategy Based on CPU-bound vs. I/O-bound Nature

| Stage | Example | Common bottleneck | Design direction |
|---|---|---|---|
| **CPU-bound** | Complex parsing, encryption, hashing, heavy transform | CPU / processing cores | Independent data partitioning, parallel reduction, controlled worker count |
| **I/O-bound** | DB reads, profile API calls, file/network waits | Latency and connections/quota | Async I/O or bounded concurrency, batching/caching/backpressure |
| **Memory-bound** | `groupBy` on millions of keys, global dedup | Heap, GC, memory bandwidth | Partial aggregation, partitioning, spill; do not just add threads |
| **Disk-bound** | External sort, writing many runs | IOPS and disk throughput | Throttle I/O, tune batch sizes, measure spill |
| **Sink-bound** | Slow database/remote API writes | Transaction/connection/write latency | Bounded queue, batch writes, idempotent publish |

A single pipeline can have **multiple bottleneck types across different stages**. Choosing the worker count for CPU-bound parsing differs from choosing the in-flight request count for I/O-bound HTTP calls. Do not set a single `parallelism=100` and expect every stage to improve.

### Why should I/O and CPU be measured separately?

If computation takes only 1 ms while a network request takes 100 ms, 10 requests can benefit from overlapping wait times (if both service and client support it). Conversely, if each task takes 100 ms of **actual CPU**, adding more tasks than cores can increase contention and reduce performance.

Concurrent execution does not automatically reduce the latency of **a single** request. It primarily allows **multiple requests to be in processing/waiting states simultaneously**, increasing throughput until a resource limit is reached.

## 7. Java 17 Tools and Key Semantics

| Tool | Role | What it does NOT guarantee by itself |
|---|---|---|
| `Thread` | Execution unit scheduled by the runtime/OS | Dedicated CPU core or better speed |
| `ExecutorService` | Manages worker pool and task submission | Bounded queues by default; protection against duplicate/commit failures |
| `Future<T>` | Represents a task's result; allows checking/waiting/canceling | Convenient async chaining or non-blocking if `get()` is called |
| `CompletableFuture<T>` | Represents a result and completion/callback processing pipeline | Non-blocking I/O inside workers; safety when sharing mutable state |
| `CompletionStage` | Interface describing processing steps upon result completion | How the executor/scheduler behaves as a checkpoint protocol |
| `parallelStream()` | Allows the Stream API to process splittable source chunks | Guaranteed speedup, side-effect safety, or ordering in `forEach` |
| `ForkJoinPool` | Executor optimized for certain divide-and-conquer and work-stealing tasks | Suitability for long blocking I/O tasks |
| `Semaphore` / bounded queue | Limits concurrent resource usage | Per-second rate limiting or protection against duplicate source data |
| `AtomicLong` / `ConcurrentHashMap` | Safer updates for certain shared state | Atomicity across multiple fields or entire business transactions |

In Java 17, `ExecutorService` typically has an explicit lifecycle; close resources with `shutdown` and monitor termination. `ExecutorService` is not yet an `AutoCloseable` with `close()` for `try (var pool = ...)` syntax as in newer Java versions: **do not copy Java 21+ examples assuming they work on Java 17**.

## 8. Complete Java 17 Example: Sequential, Concurrent Tasks, and Async Future

The program below simulates customer tier lookup using a **blocking** function. It does not call a real API: `Thread.sleep` merely creates a synthetic wait to illustrate the different ways of organizing requests.

Contract:

- Three customer keys are already validated and contain no duplicate records.
- Results per key are **deterministic**, independent of scheduling.
- The output list must preserve **input order** even if tasks run/complete out of order.
- The "async" part returns a `CompletableFuture` to the caller; internally it still uses worker threads and sleep, so **it is not true non-blocking I/O**.
- `parallelStream()` illustrates a simple CPU reduction; the runtime may have many or few CPU cores.

Save as `ConcurrencyParallelAsyncExample.java` and run with Java 17:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.LongStream;

public class ConcurrencyParallelAsyncExample {
    // Simulates a network call that blocks the executing thread.
    static String blockingLookup(String customerId)
            throws InterruptedException {
        Thread.sleep(80);
        return customerId + ":GOLD";
    }

    // 1. Sequential: caller waits for each result before making the next call.
    static List<String> sequential(List<String> ids)
            throws InterruptedException {
        List<String> results = new ArrayList<>();
        for (String id : ids) {
            results.add(blockingLookup(id));
        }
        return List.copyOf(results);
    }

    // 2. Multiple tasks: submit all, then retrieve Futures in input order.
    // The pool may run tasks concurrently or in parallel depending on threads/cores.
    static List<String> concurrent(
            List<String> ids, ExecutorService pool)
            throws InterruptedException, ExecutionException {
        List<Future<String>> pending = new ArrayList<>();
        for (String id : ids) {
            pending.add(pool.submit(() -> blockingLookup(id)));
        }

        List<String> results = new ArrayList<>();
        for (Future<String> future : pending) {
            results.add(future.get()); // Caller blocks here if not yet done.
        }
        return List.copyOf(results);
    }

    // 3. Asynchronous to the caller: returns a future for the entire list.
    static CompletableFuture<List<String>> asynchronous(
            List<String> ids, ExecutorService pool) {
        List<CompletableFuture<String>> pending = ids.stream()
            .map(id -> CompletableFuture.supplyAsync(() -> {
                try {
                    return blockingLookup(id);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new CompletionException(ex);
                }
            }, pool))
            .toList();

        CompletableFuture<Void> allDone =
            CompletableFuture.allOf(
                pending.toArray(new CompletableFuture<?>[0])
            );
        return allDone.thenApply(ignored ->
            pending.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }

    public static void main(String[] args) throws Exception {
        List<String> ids = List.of("c-01", "c-02", "c-03");
        List<String> baseline = sequential(ids);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<String> fromTasks = concurrent(ids, pool);

            // Call returns a future; does not yet force the caller to wait for the result.
            CompletableFuture<List<String>> pending =
                asynchronous(ids, pool);

            // Caller can do independent work while lookups are running.
            long cpuSequential =
                LongStream.rangeClosed(1, 10_000).sum();
            long cpuParallel =
                LongStream.rangeClosed(1, 10_000).parallel().sum();

            // Only here does the caller wait, with an explicit deadline.
            List<String> fromAsync = pending.get(3, TimeUnit.SECONDS);

            if (!baseline.equals(fromTasks)
                    || !baseline.equals(fromAsync)
                    || cpuSequential != 50_005_000L
                    || cpuParallel != cpuSequential) {
                throw new AssertionError("RESULT_MISMATCH");
            }

            System.out.println("Sequential: " + baseline);
            System.out.println("Concurrent: " + fromTasks);
            System.out.println("Async: " + fromAsync);
            System.out.println("CPU sum: " + cpuParallel);
            System.out.println("Reconciled: true");
        } finally {
            pool.shutdownNow();
            // In production: add termination waiting and task logging.
        }
    }
}
```

Expected business output:

```text
Sequential: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
Concurrent: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
Async: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
CPU sum: 50005000
Reconciled: true
```

**Do not state a fixed runtime duration** for the example: timing depends on the scheduler, CPU, and environment load. Results must match in **value**, though task start/finish times can vary. For CPU-parallel work, using multiple tasks can still be no faster than sequential processing due to overhead.

### What happens with only one worker?

If you replace `newFixedThreadPool(2)` with `newFixedThreadPool(1)`, tasks are still **submitted independently** with representing `Future`s, but the `blockingLookup` calls are processed one by one by the same worker. The caller may not wait immediately at submission time, yet **no two lookup functions execute simultaneously on two workers of that pool**.

Thus `submit` and `CompletableFuture` express how **coordination and result retrieval** work, while the number of cores/workers and operation characteristics determine the actual degree of overlap and parallelism.

## 9. Reading the True Meaning of `Future` and `CompletableFuture`

### `Future.get()` is not "non-blocking"

`ExecutorService.submit` usually returns a `Future` immediately. However:

```java
Future<String> future = pool.submit(() -> blockingLookup("c-01"));
String result = future.get(); // Can block the caller until done.
```

If the caller has no other work, calling `get()` immediately after each submission turns the coordinating thread into "submit one task, wait for completion, submit the next task," reducing overlap potential.

### `CompletableFuture` chaining

Instead of fetching the result immediately, you can register the next stage:

```java
CompletableFuture<String> enriched =
    CompletableFuture.supplyAsync(
        () -> "c-01:GOLD", pool
    ).thenApply(value -> value + ":ENRICHED");

// thenApply runs after the source future completes.
// It does not necessarily run on a new thread.
```

`thenApply` can run directly on the thread that completed the previous stage, or on the calling thread if the future is already done; **it does not guarantee a separate thread**. `thenApplyAsync` typically schedules work via an executor; if no executor is passed, behavior depends on `CompletableFuture`'s default mechanism. When resource limits and instrumentation are needed, pass an explicit executor for heavy stages.

### Combining dependent and independent tasks

| Case | Suitable combinator | Meaning |
|---|---|---|
| B needs A's result | `thenApply`/`thenCompose` | Start B after A succeeds |
| A and B are independent; both needed | `thenCombine`/`allOf` | Do not force sequential execution unnecessarily |
| Whichever of A or B finishes first suffices | `applyToEither`/`anyOf` with clear contract | Decide how to handle the remaining future |
| A step fails | `handle`/`exceptionally`/`whenComplete` | Distinguish recovery, error transformation, and observation only |
| Need final result at a boundary | `get(timeout)` or `join()` | This can be a **blocking point** for the caller |

Do not confuse `allOf` with "results are automatically collected into a list": `allOf` returns `CompletableFuture<Void>`, so you must read results from the individual component futures after all complete.

## 10. Asynchronous Does Not Mean Non-blocking I/O

In the complete Java example:

```java
CompletableFuture.supplyAsync(
    () -> blockingLookup("c-01"), pool
);
```

The caller does not wait for `blockingLookup`, but **a worker in the pool is held for 80 ms**. If 50,000 requests are submitted to a 2-thread pool, the queue can grow huge and cause mass timeouts. An async wrapper does not create infinite capacity.

### With a truly asynchronous HTTP client

Java 17 provides `java.net.http.HttpClient`, where `sendAsync` returns `CompletableFuture<HttpResponse<T>>`. Example illustrating the **API signature**:

```java
// request and client must be configured beforehand.
CompletableFuture<HttpResponse<String>> response =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
```

Production code must import `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, and handle timeouts/status codes/bodies, cancellation, rate limits, sensitive data, and credential provisioning. `sendAsync` avoids blocking the caller at send time, but response handling and callbacks still consume resources; it does not mean the backend cannot be overloaded.

Do not use `Thread.sleep` inside an event loop or on a completion-handling thread for multiple requests as an ad-hoc "pacing" mechanism: it holds the thread and can delay other callbacks. Rate limiting should be designed as a dedicated throttling layer.

## 11. CPU Parallelism with the Java Stream API

Aggregations over **independent** parts can leverage `parallel()`:

```java
long sequentialSum =
    LongStream.rangeClosed(1, 10_000).sum();

long parallelSum =
    LongStream.rangeClosed(1, 10_000)
        .parallel()
        .sum();

if (sequentialSum != parallelSum) {
    throw new AssertionError("SUM_MISMATCH");
}
```

`parallel()` is a **request for splittable execution**, not a command guaranteeing N cores are always running. For a small set like 10,000 numbers, splitting/merging overhead may exceed the benefit.

### Conditions for a correct reduction

With `reduce(identity, accumulator, combiner)`, `identity` must be a neutral element and the combining operation must be compatible and associative per the Stream API contract. For example, summing `long` integers without overflow is associative and commutative under exact arithmetic.

With `BigDecimal` used to sum money, exact addition is suitable for partial aggregation; keep scale/rounding per the contract. With `double`, changing how parts are split and the addition order can alter the last digits due to floating-point rounding error.

### Counterexample: side effects on a shared `ArrayList`

```java
// WRONG: ArrayList is not safe for concurrent writes from multiple threads.
List<Long> unsafe = new ArrayList<>();
LongStream.range(0, 10_000)
    .parallel()
    .forEach(unsafe::add);
```

Bugs may manifest as missing elements, altered order, inconsistent state, or tests occasionally passing by chance. Use an **appropriate collector/reduction** instead of mutating a shared mutable collection.

```java
List<Long> safe = LongStream.range(0, 10_000)
    .parallel()
    .boxed()
    .toList();
// With a source that has an encounter order like LongStream.range,
// toList() preserves encounter order in the result.
```

**Note:** `forEach` order on a parallel stream is not guaranteed to follow encounter order; `forEachOrdered` can preserve order but adds coordination constraints, reducing parallel speedup for some stages.

## 12. Race Conditions, Shared State, and Business Atomicity

A **race condition** occurs when correctness depends on the interleaving schedule of unsynchronized accesses to shared state.

Unsafe example:

```java
// Wrong idea: multiple tasks perform read-modify-write together.
long current = total;
total = current + amount;
```

Two tasks can read the same old value, compute the same new total, and overwrite each other, losing one addition. `volatile` only solves certain visibility/memory-ordering guarantees; it **does not automatically make the read–add–write sequence above atomic**.

### Choosing the right state ownership model

| Model | Usage | Benefits / Limitations |
|---|---|---|
| **Thread confinement** | Each worker builds its own `Map<Key,Stats>` and returns a partial | Easy to verify; requires merging and managing key cardinality |
| **Keyed ownership** | Updates for the same `paymentId` or `customerId` go to the same state owner | Fits dedup, CDC, and per-key ordering; watch out for skew |
| **Immutable state** | `record` or object not modified after creation | Easy to pass across tasks; multiple states still need atomic commit |
| **Atomic counter** | `AtomicLong`/`LongAdder` for a single simple metric | Does not replace multi-field transactions or group updates |
| **Concurrent collection** | `ConcurrentHashMap` for designed concurrent access | Coordinating across multiple keys/fields requires its own protocol |
| **Lock/transaction** | Synchronize a complex state-update region | Can cause contention/deadlock; lock ordering must be defined |

**In a `SUM/COUNT` aggregation pipeline**, the easiest option to verify is usually per-worker local state followed by a merge:

```text
Worker A: Map<Key, (sum,count)>  \
                                 → merge by Key → output
Worker B: Map<Key, (sum,count)>  /
```

If the source mutates (`UPSERT/DELETE`), you need before/after images, versions, and updates for both old and new keys. `ConcurrentHashMap` alone cannot guarantee correctness if a correction must simultaneously subtract from group A and add to group B.

### When is there a risk of deadlock?

If task A holds lock X and waits for lock Y, while task B holds lock Y and waits for lock X, neither can make progress. Similarly, a task in a small pool calling `Future.get()` to wait on another task **queued in the same saturated pool** can deadlock the system.

Reduce risk by using a fixed lock order, avoiding long I/O while holding locks, avoiding blocking waits on an executor lacking capacity to run dependencies, and inspecting deadlocks/thread dumps when symptoms appear.

## 13. Bounded Concurrency: Controlling What Is Running and Waiting

**Having multiple tasks in progress does not mean you can hold unlimited tasks.** If a source produces 10,000 batches/sec while the pool processes 1,000 batches/sec, the queue grows by the difference until RAM is exhausted or latency violates SLA.

Three distinct limits:

| Limit | Meaning | Example |
|---|---|---|
| **Worker count** | Number of tasks actually executed concurrently by the pool | 4 worker threads |
| **Max in-flight** | Number of tasks submitted but not yet collected, including queued ones | At most 8 tasks |
| **Rate limit** | Number of requests or quota per unit of time | 20 requests/second |

Limiting workers **does not automatically bound the queue**: `Executors.newFixedThreadPool` uses an unbounded queue by default. Limiting in-flight tasks **does not automatically limit rate/sec** if tasks finish very quickly.

### Bounded chunk processing pattern with `CompletionService`

The snippet below is an **outline**, assuming the application has already defined `Chunk`, `Partial`, `chunks`, `processChunk`, and `merge`:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<Partial> done =
    new ExecutorCompletionService<>(pool);
int inFlight = 0;

try {
    for (Chunk chunk : chunks) {
        if (inFlight == 8) {
            merge(done.take().get());
            inFlight--;
        }
        done.submit(() -> processChunk(chunk));
        inFlight++;
    }
    while (inFlight > 0) {
        merge(done.take().get());
        inFlight--;
    }
} finally {
    pool.shutdownNow();
}
```

This snippet illustrates **bounded submission** in a finite job, not a standalone runnable program. A real system must add deadlines, cancellation, handling of `ExecutionException` and `InterruptedException`, waiting for executor termination, chunk byte limits, and result staging/commit.

`done.take()` is a **blocking** operation when no task has completed yet. This does not contradict running tasks concurrently in the pool: the coordinator can deliberately block to **apply backpressure** to the source without building an unbounded queue.

### Backpressure

`Backpressure` is the mechanism of slowing down or pausing incoming data intake when downstream cannot keep up. For a data pipeline:

```mermaid
flowchart LR
    S[(Source)] --> Q["Bounded queue / admission"]
    Q --> W["Worker pool"]
    W --> M["Merge / sink"]
    M -. "when slow" .-> B["Backpressure"]
    B -. "slow down reading" .-> S
```

Do not use `Thread.sleep` inside workers to fake backpressure if the upstream queue keeps growing without bound. Control must be applied at admission points, queues, byte counts, connections, and both source and sink rates.

## 14. Completion Order Differs from Business Order

Suppose three transactions are read from a file in order `e-01, e-02, e-03`. The lookup tasks complete in order `e-03, e-01, e-02`. If results are written immediately as callbacks run, the output file can become scrambled.

Policy depends on the contract:

- **Output is a keyed sum map:** partial order usually does not matter if the merge operation is correct and there is no duplicate replay.
- **Output requires preserving source order:** attach `sourceOrdinal`, `chunkIndex`, or offset; after processing, sort/re-emit by this order using a **bounded buffer**.
- **First-wins/last-wins:** choose by business order/version, **not** by "whichever future completes first."
- **Top K:** use a total comparator with a deterministic tie-breaker so results do not vary across runs.
- **Time-based reports:** assign tumbling windows by `eventTime`, not by task completion time.

If the first task is very slow while thousands of subsequent tasks finish, a reorder buffer can grow rapidly. Therefore, preserving output order alongside concurrency requires **bounding pending tasks/bytes** and defining a timeout/skip/error policy.

### `CompletableFuture.allOf` and output order

In the Section 8 example, the list of futures is created in input order; after `allOf` completes, the code iterates over **the original list of futures**. Thus the result does not depend on the order in which futures finish. If you replace that with emitting immediately inside each `whenComplete`, you must manage ordering explicitly when the business logic requires it.

## 15. Errors, Timeouts, Cancellation, and Retries

A concurrent pipeline has more failure points than a simple sequential loop: each task can time out individually, the source can replay, the sink can partially write, and callbacks can throw exceptions.

| Situation | Response to consider |
|---|---|
| `Future.get()` throws `ExecutionException` | Identify the root error in the task; do not treat the task as succeeded |
| `CompletableFuture.join()` throws `CompletionException` | Trace the cause; do not silently convert it into a business value |
| `get(timeout)` throws `TimeoutException` | The deadline expired at the caller; the background task **does not necessarily stop automatically** |
| `cancel(true)` on `Future` | Sends a cancel/interrupt request when supported; the worker must cooperate with interruption |
| `CompletableFuture.cancel` | Marks the future as canceled per contract; **does not guarantee** the underlying task/remote request is interrupted or aborted |
| HTTP `429`/`503` | Backoff + jitter, load shedding, retry budget; respect quotas |
| Task writes output then crashes | Retries can double-write; idempotency keys/transactions are needed |
| One partial fails | Fail the whole batch or route to side output per policy; never publish incomplete results as complete |

### Do not use fallbacks to hide business/operational errors

For example, enriching `customerTier` fails because the service returns 503. Automatically assigning `tier="UNKNOWN"` and adding revenue into the UNKNOWN group can corrupt the report. **Customer not found** and **unable to look up due to network error** are two different situations.

### Async composition and error handling

```java
CompletableFuture<String> checked =
    CompletableFuture.supplyAsync(
        () -> "c-01:GOLD", pool
    ).thenApply(value -> {
        if (value.isBlank()) {
            throw new IllegalStateException("EMPTY_PROFILE");
        }
        return value;
    });

// handle/exceptionally can add error handling per contract.
// Do not return a default value if failure would skew metrics.
```

Do not call `exceptionally(ex -> "GOLD")` just to keep the job green when there is no valid rule for that fallback. A "successful" report with wrong numbers is usually more dangerous than a job with an observable failure.

## 16. Batch, Streaming, and Distributed: How Do the Three Concepts Apply?

| Criterion | Single-JVM Batch | Streaming | Multi-machine Distributed |
|---|---|---|---|
| **Concurrency** | Multiple chunks/tasks managed by executor | Multiple events/partitions/windows progressing | Multiple tasks and network transfers progressing together |
| **Parallelism** | Multiple CPU chunks running across cores | Multiple operators/partitions computing simultaneously | Multiple nodes/cores truly executing tasks |
| **Asynchrony** | API lookups return `Future`; coordinator handles results later | Async I/O, callbacks, event-driven operators | RPC/shuffle/checkpoint/completion without blocking caller at call site |
| State | Partial maps then merge | Keyed/window state, TTL, watermark | Partition state, checkpoint, shuffle |
| Risks | Races, large queues, missing partials | Backpressure, late events, replay, out-of-order | Network, skew, node failure, duplicate attempts |
| Verification | Compare against sequential run on same snapshot | Compare by window, lateness, and changelog | Compare partial/global and checkpoint/sink consistency |

### Batch

A finite source can be split into `[start,end)` chunks, processed concurrently via `ExecutorService`, and then merged. For correctness, each record must belong to exactly one chunk, all workers must use the same schema and rules, and the merge operation must preserve semantics. If the file is very large, do not `collect(toList())` everything first just so you can call `parallelStream()`.

### Streaming

An unbounded stream has no "finished reading everything" point. Concurrency can occur across partitions, keys, or time windows; asynchronous I/O helps overlap customer profile wait times; parallelism spans multiple operators/tasks.

However, the `[10:00,10:05)` window must use **event time and watermarks** per contract. An enrichment request finishing late **must not turn** a 10:04 event into a 10:06 window event. Async I/O can alter completion order and extend wait times before watermarks or checkpoints, so in-flight items and state must be managed.

### Distributed systems

Multiple machines truly execute in parallel, while also amplifying problems **absent in a single-machine loop**: network latency, retries due to node death, data shuffle, partition skew, and unsynchronized state across nodes.

One worker running 20 requests/sec may be safe, but 30 workers sharing the same quota can generate **600 requests/sec** against the profile service. Concurrency and rate limits must be evaluated **cluster-wide**, not just per thread pool on a single node.

Do not equate Java's `parallelStream()` with Spark/Flink or a distributed engine: Java Streams do not automatically provide global shuffle, checkpoints, event-time watermarks, or cross-machine commit protocols.

## 17. Quantifying Effectiveness: Latency, Throughput, and Speedup Limits

### Latency is not throughput

- **Latency:** how long it takes for a single record/request to produce a result.
- **Throughput:** how many records/requests are processed per unit of time.
- **Concurrency / in-flight:** how many tasks are currently running or waiting to complete.
- **Utilization:** how heavily CPU/connections/disk/memory are used.

For example, a lookup request has an average wait time `L=0.1 seconds`. One sequential blocking worker can complete roughly 10 requests/sec under ideal conditions. With 4 in-flight requests served independently, theoretical throughput can be higher, but it will be bounded by rate limits, network, server, callback handling, queues, and source. **Do not infer from "4 workers" that individual request latency drops by four times.**

From a steady-state approximation:

\[
\text{inFlight}\approx \text{throughput}\times\text{latency}.
\]

This relationship is commonly associated with **Little's law** when measured over the same work set and steady-state interval—not a formula allowing unbounded queues. If latency rises under overload, increasing in-flight tasks can trigger a vicious cycle: larger queues, more missed deadlines, and retries pushing load even higher.

### Amdahl's law and the sequential fraction

If a fraction `f` of the work is strictly sequential and the rest can be split evenly across `P` cores ideally:

\[
\operatorname{Speedup}(P)\le
\frac{1}{f+(1-f)/P}.
\]

With `f=0.2` and `P=4`:

\[
\operatorname{Speedup}(4)\le
\frac{1}{0.2+0.8/4}=2.5.
\]

This is an **ideal upper bound** before accounting for scheduling, serialization, merging, GC, and I/O. If a pipeline spends 20% of its time in a sequential section or a non-parallelizable sink, four cores will not make the entire job four times faster.

### Measure before increasing concurrency

Record `records_in/s`, `records_out/s`, `p50/p95/p99_latency`, `active_workers`, `in_flight`, `queue_depth`, `CPU_utilization`, `GC_pause`, `rate_limit_rejected`, `retry_count`, `sink_commit_latency`, and `result_mismatch_count`.

Run benchmarks on **the same data, same filter rules, and same reference snapshot**; report both result accuracy and cost. A high-throughput configuration that introduces group discrepancies from races/retries does not count as optimized.

## 18. Safe Design Checklist

| Question | Must be answered before implementation |
|---|---|
| Is the stage slow due to CPU or I/O wait? | Use measured metrics rather than guesses |
| Can the input be split independently? | Chunks/partitions covering the source, dedup, and clear keys |
| Which part must preserve order? | Lock down source order, tie-break, window/event time |
| Who owns the state? | Task-local, keyed owner, or safe concurrent data structure |
| Is the merge operation correct? | `SUM/COUNT`, `AVG(sum,count)`, distinct/join/top K each have specific rules |
| Which thread does an async task block? | Caller, worker, event loop, and `get()/join()` points |
| Is total task count bounded? | Workers, in-flight, queue bytes, timeouts |
| Are external system quotas bounded? | Rate limit, connections, cluster-wide retry budget |
| What happens when a task fails? | Fail, retry, quarantine, partial results, and timeouts |
| Does a canceled task actually stop? | Interruption/cancellation/cooperative cleanup |
| Can retries produce duplicate results? | Idempotency keys, partial IDs, checkpoints, transactions |
| When is output published? | Only when all tasks finish, reconciliation PASSes, and commit succeeds |
| Is it reproducible? | Input snapshot, schema/version, timezone, reference snapshot |

**Mental model:** choose the **execution model** first, then lock down **resource limits**, **state ownership**, **error contracts**, and **reconciliation checks**. Do not start with a thread count and work backward to architecture.

## 19. Common Misconceptions

| Wrong claim | Why it is wrong | Correct understanding |
|---|---|---|
| "Having multiple threads means parallel execution." | The OS may run only one thread at a time | Multiple threads enable concurrency; parallelism also depends on cores and scheduling |
| "Async is always non-blocking." | `supplyAsync` may just offload blocking I/O to a worker | The caller does not block immediately, but the worker may still block |
| "Calling `Future.get()` is async." | `get()` can block the caller | A Future is a result handle; async benefit depends on how it is used |
| "`parallelStream()` is always faster." | Overhead and resource limits can outweigh gains | Benchmark on real load with a valid reduction |
| "A task-local `HashMap` is still dangerous." | If no two threads mutate it concurrently, there is no race on that map | Thread confinement is often simple and safe |
| "`volatile` makes `count++` atomic." | Read–add–write is multiple operations | Use atomic updates or a suitable single owner |
| "`ConcurrentHashMap` guarantees all business updates are atomic." | Two keys/fields may require a transaction | Design atomicity around the entire business change |
| "Task completion order equals input order." | Latency varies per task | Attach ordinal/chunkId and reorder when needed |
| "4 threads means at most 4 tasks in memory." | The pool's queue may be unbounded | Enforce separate max in-flight/queue caps |
| "Retrying read requests is harmless so no control is needed." | It can still exhaust quotas and amplify errors | Use backoff, deadlines, and a retry budget |
| "One task succeeding means the report is complete." | Other chunks may fail or still be running | Wait for all required tasks and reconcile before commit |
| "Parallel streaming is like parallel batch." | Streams also involve lateness, windows, and replays | Manage event time, watermarks, checkpoints, and state |

## 20. Verification Matrix When Moving from Sequential to Concurrent/Async

| Case | What to verify |
|---|---|
| Empty input | Returns empty result properly; sends no unnecessary requests |
| Single record | Runs properly at concurrency=1; no deadlock |
| N records, worker=1 vs. worker=2/4 | Business values match |
| Out-of-order completion | Output preserves order if required by contract |
| Two records with same key | Keyed merge/dedup is accurate; no lost updates |
| Task throws exception | Partial output is never treated as a completed success |
| Task hangs / exceeds deadline | Job has a timeout path; does not hold resources indefinitely |
| `Future.cancel` does not stop remote call | Do not assume task stopped; handle late completions |
| Queue exceeds worker capacity | Backpressure enforces in-flight and byte limits |
| `429`/`503` | Bounded retries; no retry storm |
| Sink commits before checkpoint | Replay does not double-write deltas |
| Multi-key update | Atomic/transactional protocol avoids half-old/half-new state |
| `SUM/AVG` across chunks | Per-key results match single-pass oracle |
| `COUNT(DISTINCT)` across chunks | Do not wrongly sum local distinct counts |
| Out-of-order event times | Assign windows by timestamp, not completion time |
| Worker changes timezone/default locale | Parsing and grouping rules remain unchanged |
| Workers scale across multiple nodes | Global quota and idempotency still hold |
| Re-run on same snapshot | Canonical per-key results remain unchanged |

### Pipeline-wide reconciliation, not just final totals

Suppose the source has `recordsRead` records, completely validated and routed:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

If `recordsAccepted` contains deduplicated payments, after filtering:

\[
\mathrm{recordsAcceptedUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

For grouping by customer where each PAID payment contributes to exactly one group:

\[
\sum_k \mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

When moving to concurrent processing, these invariants must hold **regardless of worker count or completion order**. With replays, corrections, or one-to-many joins, adjust scope and equations to fit the business logic.

### Property-based / metamorphic testing

Given a valid input set `R`, split it into non-overlapping `R_1,...,R_n` and compare:

\[
\mathrm{Direct}(R)
=\mathrm{Merge}(\mathrm{Partial}(R_1),...,\mathrm{Partial}(R_n)).
\]

Changing chunk size, worker count, completion order, and merge order (when merging is commutative) must still yield the same result. If first-wins or stable sorting is required, tests must also preserve ordinals/tie-breakers rather than comparing `SUM` alone.

## 21. Process for Choosing an Execution Model

1. **Define business requirements:** grouping keys, ordering, outputs, latency, and completeness needs.
2. **Measure bottlenecks:** CPU, I/O wait, queues, network, memory, GC, sink.
3. **Partition data properly:** identify independent tasks/partitions/chunks and dependencies needing a merge.
4. **Choose concurrency:** coordinate multiple tasks in the same stage when suitable for source and deadlines.
5. **Choose parallelism:** increase workers for CPU-bound work when cores are available and computation splits safely.
6. **Choose asynchrony:** use futures/callbacks/non-blocking I/O when the caller has other useful work or needs to overlap multiple I/O operations; spot hidden blocking points.
7. **Bound resources:** workers, in-flight, queue bytes, connections, rates, timeouts, and cluster-wide retries.
8. **Clarify state ownership:** task-local + merge, per-key owner, or safe concurrent update protocol.
9. **Design failure/recovery:** cancellation, idempotent retries, staging/checkpoints, and publish only when all conditions are met.
10. **Reconcile before optimizing:** compare against a sequential/oracle version, verify per-key results, and benchmark end-to-end.

The output of the design step should be an execution diagram, task boundaries, state/merge rules, limits, failure policies, and verification metrics. **Do not start by asking "how many threads do we need?" before knowing whether you are addressing I/O wait or CPU load.**

## 22. Practice Exercises

**Exercise 1 — Concept Classification.** One program runs on a single CPU core and interleaves three requests; another splits encryption into four chunks running on four cores; an API returns a `CompletableFuture` but uses a worker making a blocking HTTP call. For each case, identify concurrency, parallelism, asynchrony, and which thread is blocked.

**Exercise 2 — Java 17 and Performance.** Run `ConcurrencyParallelAsyncExample` with pools of 1, 2, and 4 workers, measuring total time from start to identical output. Explain why the output stays constant while runtime varies; add a simulated API with uneven latencies while still preserving output order.

**Exercise 3 — Async Composition.** Two independent requests fetch `CustomerProfile` and `RiskLevel`; a third request may only run after both arrive. Use `thenCombine`/`thenCompose` to express the dependency, add timeouts, and handle `404` differently from `503`. Never turn a lookup failure into valid data.

**Exercise 4 — Race Condition.** Use `parallelStream().forEach` to update a shared `HashMap<String, BigDecimal>`. Build a test demonstrating the risk of wrong results. Replace it with `Collectors.toMap` using a merge function or worker-local partial maps, then compare per customer against the sequential version.

**Exercise 5 — Bounded Concurrency.** A source generates 5,000 tasks/sec while a worker pool processes 3,000 tasks/sec. Calculate the backlog growth rate if the queue is unbounded. Design max in-flight, backpressure, and timeouts; explain why four threads do not automatically cap the queue.

**Exercise 6 — CPU-bound vs. I/O-bound.** A parsing step takes 4 ms CPU/record, while an API lookup waits 100 ms with a quota of 50 requests/sec. Propose a diagram with justified worker/queue/rate limits, indicating where to batch/cache and where to apply parallel reduction. Do not assume higher concurrency can bypass the quota.

**Exercise 7 — Streaming and Event Time.** A payment event has `eventTime=10:04`, but its async lookup only finishes at 10:08. Which 5-minute tumbling window should receive this event? Describe how watermarks, late events, async in-flight items, and checkpoints interact; handle the case where the window has already finalized.

**Exercise 8 — Retries and Exactly-Once at the Sink.** Chunk A writes a partial `sum=100` and then the worker crashes before checkpointing. A new task retries and sends the same partial. Distinguish concurrency from idempotency, and design `chunkId/attemptId` plus a commit protocol so the final report does not add 200.

**Exercise 9 — Parallel Arithmetic.** Given three floating-point values `1e16`, `-1e16`, and `1`. Compare both parenthesizations when adding as `double`, then propose summing money with `BigDecimal`; explain the condition for results to be independent of partitioning.

**Exercise 10 — Reading Deadlock Signs.** A task in a single-thread pool submits a child task **to the same pool**, then calls `Future.get()` waiting for the child. Explain why it can hang, then propose removing the blocking wait, restructuring dependencies, or using an appropriate executor.

### Summary

**Concurrency** is structuring multiple tasks to make progress together; **parallelism** is truly executing multiple tasks at the same time; **asynchrony** is initiating work without waiting immediately for the result at the call site. They can be combined, but they do not replace one another. In `DATA_PROCESSING`, choose execution strategies based on CPU/I/O characteristics, keep state and merge operations sound, bound in-flight work and queues, manage ordering–timeouts–retries, and reconcile results before concluding that a pipeline has been safely optimized.
