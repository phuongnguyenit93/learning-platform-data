# Building a Processing Pipeline with BlockingQueue and ExecutorService

## 1. Context of the Comprehensive Lab

A service receives many independent jobs: transaction validation, record transformation, or processing requests arriving from another system. Jobs are generated faster than a single thread can process them. If a new thread is spawned per job or all jobs are kept in an unbounded list, the application easily suffers from thread explosion, growing queues, and rising latency under overload.

The foundational solution is the **producer–consumer** pattern:

- **Producer** creates jobs and puts them into a bounded-capacity queue.
- **`BlockingQueue`** holds pending jobs while providing waiting/backpressure mechanics.
- **Consumer** takes jobs from the queue and processes them.
- **`ExecutorService`** manages the worker thread lifecycle instead of creating threads manually per item.
- **`Future`** lets the coordinator know whether workers have finished or failed.
- `AtomicBoolean`, `AtomicInteger`, and `AtomicLong` safely share status flags and aggregate counters across threads.

These are all concurrency foundations introduced in Java 5 that **remain valuable in modern Java**. This lesson avoids deprecated thread-management APIs, does not rely on `Thread.stop()`, and does not equate `shutdownNow()` with forcibly killing any task.

The lab builds a standalone Java program: submitting 60 jobs into an `ArrayBlockingQueue` of capacity 8, using 3 consumers running in an `ExecutorService`, doubling each job's value, and summing the results.

## 2. Objectives and Acceptance Criteria

After completion, you should be able to:

1. Explain how `BlockingQueue` coordinates producers and consumers.
2. Distinguish `put/take` from `offer/poll` and their timeout variants.
3. Choose a bounded queue to prevent unbounded backlog growth.
4. Initialize and manage a worker group through `ExecutorService`.
5. Handle producer completion without leaving consumers waiting forever.
6. Use `Future.get()` to receive failures and verify worker completion.
7. Configure timeouts, cancellation, and shutdown procedures.
8. Reason about happens-before and cross-thread visibility.
9. Distinguish throughput, concurrency, and queue depth.
10. Write tests for success, overload, processing failures, and interruption.

**Expected result** of the sample program: accept and process all 60 jobs; each job has a value equal to its ID from 1 to 60; the doubled sum is `3660`. Consumer processing order is non-deterministic, yet the sum must be exact.

## 3. Producer–Queue–Consumer Architecture

```mermaid
flowchart LR
    P["Producer: main thread"] -->|offer(timeout)| Q["ArrayBlockingQueue<br/>capacity = 8"]
    Q -->|poll(timeout)| C1["Worker 1"]
    Q -->|poll(timeout)| C2["Worker 2"]
    Q -->|poll(timeout)| C3["Worker 3"]
    C1 --> A["Atomic counters"]
    C2 --> A
    C3 --> A
    E["ExecutorService: fixed pool 3"] -.-> C1
    E -.-> C2
    E -.-> C3
    F["Future results + deadline"] -.-> E
```

The queue is the boundary between job generation speed and processing speed:

- When consumers are fast, the queue is often empty; `poll(timeout)` waits without spinning the CPU.
- When the producer is fast, the queue gradually fills; `offer(timeout)` may have to wait for space.
- If the system cannot free space within the configured duration, the producer sees failure and applies a rejection policy instead of holding jobs unboundedly.
- Once the producer signals completion and the queue is empty, consumers can exit.

In this program, the producer runs on the main thread. Three consumer tasks run in a fixed pool; individual `Job`s are not passed directly to `ExecutorService.submit()`. Consequently, the bounded queue is the sole location holding pending job backlog in the lab.

## 4. What Operations Does BlockingQueue Provide?

`BlockingQueue<E>` belongs to `java.util.concurrent`. Common methods have different semantics when the queue is full or empty.

| Purpose | Non-blocking | Unbounded Wait | Timed Wait |
| --- | --- | --- | --- |
| Add element | `add(e)` (may throw exception), `offer(e)` (returns false) | `put(e)` | `offer(e, timeout, unit)` |
| Remove element | `remove()` (may throw exception), `poll()` (returns null) | `take()` | `poll(timeout, unit)` |

For a design with timeout policies, we use:

```java
boolean accepted =
        queue.offer(job, 2, TimeUnit.SECONDS);

Job job = queue.poll(200, TimeUnit.MILLISECONDS);
```

Blocking methods can throw `InterruptedException` while waiting. This is part of the task cancellation/termination contract, not an error to ignore.

`BlockingQueue` does not accept `null` elements. This allows `poll()` to use `null` to signal no element was retrieved before timeout. Never use `null` as a sentinel to stop workers.

## 5. Choosing ArrayBlockingQueue and Queue Capacity

`ArrayBlockingQueue<E>` is a queue with a fixed capacity set at construction:

```java
BlockingQueue<Job> queue =
        new ArrayBlockingQueue<Job>(8);
```

With capacity 8, at most 8 `Job`s reside in the queue at any instant. Jobs already taken by consumers are currently being processed and no longer count toward queued items. Thus, the **total in-flight** limit must account for both the queue and running workers.

Other queue options still used today:

| Queue | Characteristics | When Suitable |
| --- | --- | --- |
| `ArrayBlockingQueue` | Fixed capacity, array-backed | Clear backlog cap, predictable memory |
| `LinkedBlockingQueue` | Configurable capacity; huge default | When wanting a linked queue with explicit capacity |
| `SynchronousQueue` | Holds zero elements; direct handoff | When producer requires immediate consumer handoff |
| `PriorityBlockingQueue` | Prioritized by comparator; not element-count bounded | When priority policy and separate admission control exist |

Do not treat an "unbounded" queue as infinite physical memory: the heap is still finite, and an overly long backlog can cause `OutOfMemoryError`. For network inputs or untrusted loads, always cap backlog and pick an appropriate rejection mechanism.

`ArrayBlockingQueue` offers a fairness option, though fairness does not improve throughput by default. Do not enable it out of habit without measuring contention and actual fairness needs.

## 6. Why Use ExecutorService Instead of Creating Threads Manually?

`ExecutorService` separates **task definition** from **thread management**. It provides key capabilities:

- Running `Runnable`/`Callable` tasks on reusable workers.
- Returning `Future` to await results, observe failures, and request cancellation.
- Accepting `shutdown()` or `shutdownNow()` to terminate the pool lifecycle.
- `awaitTermination()` to wait a bounded time for remaining tasks to finish.

Example:

```java
ExecutorService workers =
        Executors.newFixedThreadPool(3);
```

This creates a fixed pool of 3 workers. In this lesson, we **submit exactly 3 long-lived consumer tasks**, rather than submitting each incoming job individually. That matters: `newFixedThreadPool` uses an unbounded internal queue by default; pushing millions of `Job`s directly into `submit()` could accumulate work in the executor's internal queue uncontrollably.

Therefore, backlog in this pipeline is bounded by `ArrayBlockingQueue`; the executor simply runs a fixed number of consumers.

## 7. Job Contract and Processing Result

Each job contains:

- `id`: identifier for debugging cross-reference.
- `value`: integer input value.

Simulated processing output is `value * 2`. With `id` running from 1 to 60, the expected sum is:

\[
2 \times \sum_{i=1}^{60} i = 2 \times \frac{60 \times 61}{2} = 3660
\]

`Job` is immutable: all fields are `final`, initialized in the constructor, with no setters. Consumers never mutate a `Job` passed between threads.

The example performs trivial CPU work combined with `Thread.sleep()` to simulate I/O latency. In real applications, `process(job)` might query a database, write a file, or run a transformation; appropriate timeouts should be configured for each dependency.

## 8. Deciding the Pipeline Completion Policy

There are several ways to inform consumers that the producer has no more data:

- Enqueue one **poison pill** per consumer.
- Close a channel/stream using an abstraction with a completion concept.
- Use a producer-finished flag and have consumers `poll(timeout)`, exiting when no jobs remain.

This lab uses the third approach with `AtomicBoolean producerDone`.

Rules:

1. The producer sets `producerDone = true` **only after no more jobs will be added**.
2. If a consumer gets a job, it processes it.
3. If `poll()` returns `null`, the consumer checks `producerDone` and `queue.isEmpty()`.
4. When the producer is done and the queue is empty, the consumer exits.
5. The coordinator calls `Future.get()` to verify consumers genuinely completed, rather than trusting the flag alone.

This works for a **single directly coordinated producer** where no source adds jobs after the flag is set. With multiple producers, you need a count of active producers or a queue-closing protocol; a single boolean flag can make consumers exit prematurely.

## 9. Complete Java Program

Create a file named `BoundedPipelineDemo.java`. The code uses Java 5-compatible syntax while utilizing concurrency APIs still supported in modern JDKs.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public final class BoundedPipelineDemo {

    private static final int JOB_COUNT = 60;
    private static final int WORKER_COUNT = 3;
    private static final int QUEUE_CAPACITY = 8;

    private static final class Job {
        final int id;
        final long value;

        Job(int id, long value) {
            this.id = id;
            this.value = value;
        }
    }

    public static void main(String[] args) throws Exception {
        final BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(QUEUE_CAPACITY);

        final AtomicBoolean producerDone = new AtomicBoolean(false);
        final AtomicReference<Throwable> firstFailure =
                new AtomicReference<Throwable>();

        final AtomicInteger processed = new AtomicInteger();
        final AtomicLong doubledSum = new AtomicLong();

        ExecutorService executor =
                Executors.newFixedThreadPool(WORKER_COUNT);

        List<Future<Integer>> workers =
                new ArrayList<Future<Integer>>();

        long startNanos = System.nanoTime();
        boolean succeeded = false;

        try {
            // Chỉ submit số consumer cố định.
            for (int i = 0; i < WORKER_COUNT; i++) {
                workers.add(executor.submit(
                        newConsumer(queue, producerDone,
                                firstFailure, processed, doubledSum)));
            }

            // Producer chạy ở main thread: tạo 60 job.
            for (int id = 1; id <= JOB_COUNT; id++) {
                if (firstFailure.get() != null) {
                    throw new IllegalStateException(
                            "Consumer failed", firstFailure.get());
                }

                Job job = new Job(id, id);

                // Chờ tối đa 2 giây để được nhận vào queue.
                boolean accepted =
                        queue.offer(job, 2, TimeUnit.SECONDS);

                if (!accepted) {
                    throw new TimeoutException(
                            "Queue full when submitting job " + id);
                }
            }

            // Không còn nguồn nào đưa job vào queue.
            producerDone.set(true);

            // Deadline dùng chung cho toàn bộ Future.get().
            long waitStart = System.nanoTime();
            long waitBudget = TimeUnit.SECONDS.toNanos(15);
            int completedByWorkers = 0;

            for (Future<Integer> future : workers) {
                long elapsed = System.nanoTime() - waitStart;
                long remaining = waitBudget - elapsed;

                if (remaining <= 0L) {
                    throw new TimeoutException(
                            "Consumers did not finish in time");
                }

                completedByWorkers +=
                        future.get(remaining, TimeUnit.NANOSECONDS);
            }

            if (firstFailure.get() != null) {
                throw new IllegalStateException(
                        "Consumer failed", firstFailure.get());
            }

            if (processed.get() != JOB_COUNT ||
                    completedByWorkers != JOB_COUNT) {
                throw new IllegalStateException(
                        "Missing or duplicate processed jobs");
            }

            // Kiểm tra kết quả tính toán của ví dụ.
            if (doubledSum.get() != 3660L) {
                throw new IllegalStateException(
                        "Unexpected sum: " + doubledSum.get());
            }

            long elapsedNanos = System.nanoTime() - startNanos;

            System.out.printf(Locale.US,
                    "OK: accepted=%d, processed=%d, " +
                    "doubledSum=%d, elapsedMs=%.2f%n",
                    JOB_COUNT,
                    processed.get(),
                    doubledSum.get(),
                    elapsedNanos / 1_000_000.0);

            succeeded = true;

        } finally {
            // Thông báo dừng sinh job kể cả khi producer lỗi.
            producerDone.set(true);

            if (!succeeded) {
                // Yêu cầu interrupt những consumer còn chạy.
                for (Future<Integer> future : workers) {
                    future.cancel(true);
                }
            }

            shutdownExecutor(executor);
        }
    }

    private static Callable<Integer> newConsumer(
            final BlockingQueue<Job> queue,
            final AtomicBoolean producerDone,
            final AtomicReference<Throwable> firstFailure,
            final AtomicInteger processed,
            final AtomicLong doubledSum) {

        return new Callable<Integer>() {
            public Integer call() throws Exception {
                int localCount = 0;

                try {
                    while (true) {
                        if (firstFailure.get() != null) {
                            throw new IllegalStateException(
                                    "Another consumer has failed");
                        }

                        Job job = queue.poll(
                                200, TimeUnit.MILLISECONDS);

                        if (job == null) {
                            // Không còn job và producer đã dừng.
                            if (producerDone.get() && queue.isEmpty()) {
                                return Integer.valueOf(localCount);
                            }
                            continue;
                        }

                        long output = transform(job);

                        doubledSum.addAndGet(output);
                        processed.incrementAndGet();
                        localCount++;
                    }
                } catch (RuntimeException failure) {
                    firstFailure.compareAndSet(null, failure);
                    throw failure;
                }
            }
        };
    }

    private static long transform(Job job)
            throws InterruptedException {

        // Mô phỏng thao tác I/O ngắn, có thể bị interrupt.
        Thread.sleep(10L);
        return job.value * 2L;
    }

    private static void shutdownExecutor(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Some workers did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This is a self-contained example with no dependencies outside the JDK. Methods like `Math.addExact()`, lambdas, streams, or virtual threads are unnecessary to understand the lesson; the code uses the exact Java 5 primitives that still apply.

**Intentional limitation of the example:** `transform()` always succeeds unless interrupted, so the consumer failure branch is designed to illustrate propagation without being actively triggered by the sample data. In real systems, business errors must be classified as retryable vs. permanent, with retry budgets and dead-letter strategies rather than simply aborting the whole pipeline.

## 10. Compiling and Running

Use a modern JDK to compile the source file:

```text
javac -encoding UTF-8 BoundedPipelineDemo.java
java BoundedPipelineDemo
```

Sample output:

```text
OK: accepted=60, processed=60, doubledSum=3660, elapsedMs=215.64
```

The `elapsedMs` figure is illustrative only. It varies with machine speed, CPU load, scheduler behavior, and `Thread.sleep()` delays. Do not treat sample timing numbers as benchmark baselines.

Conditions that **must hold on every successful run**:

- `accepted = 60` because the producer placed all jobs into the queue.
- `processed = 60` because no job was lost or skipped.
- `doubledSum = 3660` per the mathematical formula.
- Every consumer `Future` completed.
- The executor was shut down and worker resources were released.

**Job processing order and consumer completion order are non-deterministic.** Only the total and counts are deterministic invariants.

## 11. Why Call offer(timeout) Instead of put()?

`put(job)` waits until space becomes available, unless interrupted. If all consumers block indefinitely on I/O or die due to errors, the producer can stay blocked in `put()` with no business time limit.

In the example:

```java
boolean accepted = queue.offer(job, 2, TimeUnit.SECONDS);

if (!accepted) {
    throw new TimeoutException("Backpressure timeout");
}
```

When the queue remains full for over two seconds, the program chooses **fail-fast**: reject further job acceptance, report an error, and clean up.

In production, other policies may be used:

- Retry with backoff and a total time limit.
- Return HTTP 429/503 with an appropriate retry policy.
- Pause reading from upstream when the protocol permits.
- Write to a durable broker if jobs must be persisted reliably.
- Spill to a bounded disk-backed queue.

Never call `offer(job)` and ignore a false return, as that silently drops work. Never grow capacity until running out of memory just to avoid queueing; real processing throughput must be measured first.

## 12. Why Do Consumers Use poll(timeout) Instead of take()?

`take()` waits until a job arrives or the thread is interrupted. Without a sentinel or channel-closing mechanism, consumers can wait forever after the producer finishes.

Here:

```java
Job job = queue.poll(200, TimeUnit.MILLISECONDS);

if (job == null) {
    if (producerDone.get() && queue.isEmpty()) {
        return Integer.valueOf(localCount);
    }
    continue;
}
```

The 200 ms timeout lets consumers periodically check the completion signal. `poll(timeout)` waits via the queue's blocking mechanism, not a busy-wait loop. However, it introduces a maximum completion-detection latency of roughly one poll cycle under normal conditions.

You can pick a shorter or longer timeout depending on shutdown requirements and overhead. If consumers need to wake up immediately upon stream closure, consider a sentinel protocol or a channel abstraction with explicit close/cancel support.

Note the pattern has exactly one producer and adds no jobs after setting `producerDone`. Violating that contract can cause consumers to see an empty queue and exit before a new job is added.

## 13. How Future Delivers Results and Failures

`ExecutorService.submit(Callable<T>)` returns a `Future<T>`. It allows:

- `get()`: wait indefinitely until the task completes, or throw an error.
- `get(timeout, unit)`: wait at most the specified duration.
- `cancel(true)`: request interrupting a running task.
- `isDone()`: check if the task has finished, whether via success, failure, or cancellation.

In this lesson, each consumer returns the number of jobs it processed. The coordinator sums those counts to reconcile with the shared atomic counter. If a consumer throws an exception, `Future.get()` throws `ExecutionException`, preserving the original cause in `getCause()`.

`Future.get()` does not guarantee a task produced a valid result just because `isDone() == true`: the task may have been cancelled or failed with an error. Call `get()` and handle `ExecutionException`, `CancellationException`, `TimeoutException`, and `InterruptedException` per contract.

## 14. One Overall Deadline Instead of Per-Future Timeouts

If there are 100 Futures and you call `get(10, SECONDS)` on each one, total worst-case wait time can be far greater than 10 seconds.

The sample code uses a single shared budget:

```java
long start = System.nanoTime();
long budget = TimeUnit.SECONDS.toNanos(15);

for (Future<Integer> future : workers) {
    long remaining = budget - (System.nanoTime() - start);

    if (remaining <= 0) {
        throw new TimeoutException("Overall deadline exceeded");
    }

    future.get(remaining, TimeUnit.NANOSECONDS);
}
```

`System.nanoTime()` measures elapsed time within the same JVM; it is not a wall-clock timestamp. Subtracting two readings works for practical durations smaller than the range of `long`.

The deadline covers **waiting for consumers after the producer finishes**, excluding time spent under producer backpressure in the example. If the system requirement is "the entire pipeline must finish within 15 seconds", capture the deadline timestamp at the start of the request and share that budget across both offer and Future.get.

## 15. Visibility and Happens-Before Guarantees of BlockingQueue

The Java Memory Model defines synchronization rules ensuring threads observe data published by other threads.

With `BlockingQueue`, producer actions **before placing** an object into the queue happen-before consumer actions **after removing** that object from the queue. This properly publishes `Job`'s state without placing a manual lock around every field of the job.

In addition:

- `Job` uses `final` fields and is never mutated after construction.
- `AtomicBoolean` guarantees visibility when the producer signals completion.
- `AtomicInteger` and `AtomicLong` provide atomic read/update operations per the API contract.
- Actions of a completed task happen-before a caller invoking `Future.get()` successfully retrieves its result.

Do not assume a pair of reads `processed.get()` and `doubledSum.get()` forms a **consistent point-in-time snapshot** while consumers are still running. For example, a consumer might update the sum before incrementing the count. Once all Futures have completed, the values are final and safe to reconcile.

## 16. How Do Atomic Counters Differ from Synchronized Collections?

`AtomicInteger` and `AtomicLong` fit simple single-variable updates such as `incrementAndGet()` and `addAndGet()`. They do not automatically turn multi-variable computations into transactions.

If each worker updates a shared unsynchronized `HashMap` or `ArrayList`, race conditions still occur; standalone atomic counters do not protect those data structures.

In the sample pipeline, workers only update atomic counters and keep a local `localCount`. If results must be grouped by channel or state:

- You can use `ConcurrentHashMap` with appropriate atomic update operations.
- You can have each worker return an immutable summary result and merge them on the main thread after `Future.get()`.
- You can use a dedicated aggregator consumer with its own queue and backpressure policy.

The second option is often easiest to test when results are complex maps or reports. Do not wrap every job in a global `synchronized` block if doing so defeats parallel execution.

## 17. Proper Interruption and Cancellation

`InterruptedException` is the standard signal telling a task that a thread has been asked to stop while waiting. Both `poll(timeout)` and `Thread.sleep()` in the example are interruptible.

In `Callable.call()`, the method declares `throws Exception`, so `InterruptedException` propagates to the executor, which records the Future's failure/cancellation state. Never catch the exception and keep looping forever as if no stop signal arrived.

If catching to clean up inside a worker:

```java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Thoát theo chính sách shutdown.
    return;
}
```

In other cases where a method cannot throw `InterruptedException`, restore the interrupt flag after catching if the signal is not handled at that layer.

`Future.cancel(true)` and `ExecutorService.shutdownNow()` **request** an interrupt; they cannot guarantee stopping code holding a lock, CPU loops that ignore interrupts, or non-interruptible I/O. Production designs need dependency timeouts and cooperative cancellation.

## 18. Safe Shutdown Procedure

`ExecutorService` uses threads that do not automatically vanish just because the main method has finished generating work. You must terminate the executor lifecycle:

1. Stop accepting new tasks.
2. Signal that the producer has finished or cancelled.
3. On success, wait for consumers to drain the queue and retrieve Future results.
4. Call `shutdown()` to reject further tasks.
5. Wait via `awaitTermination(timeout, unit)`.
6. If the timeout expires, call `shutdownNow()` and check whether workers stopped.
7. If the coordinating thread is interrupted, request shutdown, restore the interrupt flag, and exit per policy.

`shutdownExecutor()` in the code applies this sequence with bounded waits. If a task gets stuck inside an external library and cannot stop, an operational runbook is needed at the process level to diagnose the hang.

Never use `Thread.stop()`, `Thread.suspend()`, or `Thread.resume()`. These are deprecated and can corrupt program invariants.

On modern JDKs, `ExecutorService` offers additional lifecycle conveniences; regardless of syntax, understand that closing an executor involves waiting for or cancelling running tasks. The example keeps lifecycle handling explicit for learning clarity.

## 19. Poison Pill: An Alternative Design

Another design has the producer enqueue a special sentinel after finishing all work:

```java
final Job poisonPill = new Job(-1, -1L);

for (int i = 0; i < workerCount; i++) {
    queue.put(poisonPill);
}
```

A consumer stops upon encountering the exact sentinel object:

```java
Job job = queue.take();

if (job == poisonPill) {
    return;
}

process(job);
```

This is a **condensed illustration**, not a drop-in replacement you can paste into the main program without adjusting the rest of the logic. You must ensure:

- Enqueue **one poison pill per consumer** if each consumer consumes one.
- Enqueue pills only after all producers have stopped adding real jobs.
- Never use a valid job value that could collide with the sentinel.
- Never hang forever when the queue is full and all workers have died from errors.
- Handle interrupts or timeouts when sending pills.
- Prevent pills from being processed as business data.

If a consumer fails and leaves the pool, there may not be enough workers left to consume all pills. Therefore, sentinels must be designed alongside a failure policy; they are not always simpler than a completion flag with timed polling.

## 20. Multiple Producers and Data Ordering

With multiple producers, a single `AtomicBoolean` set to `true` by one producer is insufficient to declare all producers finished. Consumers could see an empty queue and exit while another producer is about to enqueue a job.

You can use a `CountDownLatch` counting producers or an `AtomicInteger activeProducers`:

- Set the producer count before starting.
- Each producer decrements the counter in `finally` when it will truly emit no more jobs.
- Consumers exit only when all producers have finished and the queue is empty.
- Add a shared failure mechanism and coordinated cancellation if any producer aborts with an error.

`BlockingQueue` guarantees safety when multiple producers/consumers enqueue and dequeue concurrently, yet does not guarantee consumers **finish processing** in dequeue order. A worker picking up job A first may finish after job B.

If a report requires stable output ordering, attach a sequence number and sort/merge by sequence after processing. Never rely on worker log order to infer input order.

## 21. Why Not Use an Unbounded Queue?

Suppose a producer receives 1,000 jobs/s while consumers only process 700 jobs/s. The backlog grows by roughly 300 jobs/s:

\[
Q(t) \approx (1000 - 700) \times t
\]

After 10 minutes, the backlog can grow to roughly 180,000 jobs if there is no cap or rejection mechanism. Each job may retain payloads, buffers, context, or object graphs, raising heap usage and GC pressure.

A bounded queue turns insufficient processing capacity into **observable, controllable backpressure**. However, capacity 8 in the demo is not the right configuration for every system.

Choose capacity based on:

- Producer and consumer rates under normal and peak load.
- Average and maximum size of each job.
- Maximum acceptable queueing delay.
- Memory budget reserved for backlog.
- Retry/rejection strategy and upstream backpressure.
- End-to-end latency SLOs, not just throughput.

Do not use a huge capacity to hide slow consumers. Measure queue wait, service time, and saturation points.

## 22. Measuring Pipeline Throughput and Latency

Useful metrics:

| Metric | Meaning | Where Measured |
| --- | --- | --- |
| `accepted_total` | Jobs admitted to the queue | After successful `offer()` |
| `rejected_total` | Jobs rejected | When `offer()` times out/fails |
| `processed_total` | Jobs completed | After successful `transform()` |
| `failed_total` | Jobs failed | In error-handling branch |
| `queue_depth` | Elements currently waiting | `queue.size()` |
| `queue_wait` | Time from enqueue to dequeue | Monotonic timestamp per job |
| `service_time` | Consumer processing time | Around `transform()` |
| `end_to_end_latency` | Total time job spends in system | From receipt to completion |
| `active_workers` | Consumers currently processing | Dedicated instrumentation |

`queue.size()` is only an instantaneous snapshot. Never use it in a check-then-act pattern such as `if (queue.size() < capacity) queue.add(job)` because another producer can insert a job in between. Use `offer()` to act atomically per queue contract.

Use `System.nanoTime()` for durations within one JVM; use calendar timestamps for logs/tracing. When reading latency, look at histograms/p95/p99 rather than averages alone.

Alert when queue depth climbs continuously, rejections spike, queue wait breaches SLOs, or consumers fail. An empty queue does not prove system health if upstream stopped sending due to an outage.

## 23. Testing Correctness and Race Conditions

| Scenario | Expected |
| --- | --- |
| 60 jobs, 3 consumers, queue capacity 8 | All 60 jobs processed, sum 3660 |
| Only 1 consumer | Result still exact; elapsed time may increase |
| Capacity 1 | Stronger backpressure, zero lost jobs |
| Fast producer, slow consumers | `offer(timeout)` can intentionally fail |
| Queue empty before producer finishes | Consumers keep waiting, do not exit early |
| Producer sets `producerDone=true` after sending all | Consumers drain queue then exit |
| Consumer throws exception during processing | `Future.get()` receives error, never reports success |
| Consumer interrupted during `poll()` | Task terminates per policy |
| Overall timeout waiting for Futures | Remaining tasks cancelled, pool shut down |
| Two consumers finish out of order | Aggregate total remains exact |
| Duplicate or missing jobs | Verify count/sum and track IDs if required |
| Sustained load | Queue stays within capacity; process memory stays relatively stable |

In unit tests, do not rely on `Thread.sleep()` as a clock to verify ordering. Use `CountDownLatch` or barriers to force controlled interleavings. Run tests repeatedly on multi-core machines to uncover race conditions that may not trigger in a single run.

When verifying **exactly-once effect**, checking counts and sums is not enough: two distinct errors can cancel out in a sum. Add synchronized tracking of processed IDs or domain-appropriate idempotency keys.

## 24. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Submitting every job to an unbounded fixed pool | Executor's internal queue grows unchecked | Bounded queue/admission control or fixed consumer pattern |
| Calling `put()` unboundedly everywhere | Producer can hang if consumers die | Timeouts, failure signals, and stop policy |
| Calling non-timed `poll()` in a tight loop | Busy spin burns CPU | `poll(timeout)` or `take()` with shutdown protocol |
| Using `queue.size()` for atomic decisions | Race between check and add | `offer()` |
| Setting completion flag before finishing sends | Consumers exit early, dropping jobs | Close only after all producers finish |
| Using `null` as a poison pill | BlockingQueue forbids null | Distinct sentinel object |
| One poison pill for multiple consumers | One worker stops, others wait forever | One pill per worker or completion protocol |
| Sharing an unsynchronized `HashMap` | Race conditions and corrupted results | Concurrent collection or merge after Futures |
| Swallowing `InterruptedException` | Workers cannot be cancelled | Exit or restore interrupt flag |
| Treating `shutdownNow()` as forcible termination | Non-cooperative tasks keep running | Dependency timeouts and interrupt-aware code |
| Never calling `Future.get()` | Consumer failures go unnoticed | Inspect results and exception causes |
| Measuring throughput from `submit()` count | Counts submissions instead of completions | Track `processed_total` separately |
| Enlarging queue to fix slow consumers | Higher heap/latency without fixing capacity | Profiling and backpressure |
| Treating atomic counters as multi-variable transactions | Inconsistent mid-flight snapshots | Read after workers finish or synchronize |

## 25. Extension Exercises

**Exercise 1.** Change `WORKER_COUNT` from 3 to 1. Does the sum change? Why might elapsed time change?

**Hint:** Ordering, scheduling, and concurrency change; the computation is an independent sum and must remain unchanged.

**Exercise 2.** Change `QUEUE_CAPACITY` from 8 to 1. Analyze producer wait time in `offer()` and consumer processing time.

**Hint:** A tiny queue triggers backpressure earlier; record queue wait metrics separately to distinguish it from service time.

**Exercise 3.** Have `transform()` throw `IllegalStateException` when `job.id == 17`. What happens to `Future.get()`, `firstFailure`, and shutdown?

**Hint:** Success is never reported; already processed data is partial. If retries are needed, add an idempotent retry policy.

**Exercise 4.** Replace `poll(timeout)` with poison pills. Design safe pill delivery when the producer fails and the queue is full.

**Hint:** Account for worker count, send limits, interruption, and the possibility that no workers remain to drain pills.

**Exercise 5.** Add multiple producers using `CountDownLatch` and prove consumers do not exit before all producers finish.

**Hint:** Each producer decrements the latch in `finally`; never rely on a flag from the first producer.

**Exercise 6.** Add a `failed_total` counter and per-ID results. How do you distinguish retryable from permanent errors?

**Hint:** Define retry budgets, deadlines, dead-letter handling, and business idempotency.

**Exercise 7.** Measure p95 queue wait by storing `enqueueNanos` in Job. Can that value serve as a timestamp across JVMs?

**Hint:** No. `nanoTime()` has an arbitrary origin and is only valid for elapsed time within the same JVM.

**Exercise 8.** If consumers rely on mutable state outside Job, why doesn't `BlockingQueue` protect updates made after enqueue?

**Hint:** Happens-before only guarantees publishing actions prior to `put/offer`; further mutations to shared objects require separate synchronization.

## 26. Pre-Production Checklist

1. Does the queue have an explicit capacity and memory budget?
2. Are all jobs constructed and safely published before enqueueing?
3. Are producer and consumer counts, plus pipeline ownership for closing, defined?
4. Is the `offer()` policy on a full queue defined (wait, retry, reject, or durable enqueue)?
5. Are timeouts and cancellations propagated to all dependencies?
6. Do consumers handle interrupts without swallowing the signal?
7. Are Future success, failure, and cancellation outcomes handled distinctly?
8. Is there an overall deadline instead of unbounded stacked timeouts?
9. Are `shutdown()`/`shutdownNow()`/`awaitTermination()` used properly across the lifecycle?
10. Is worker concurrency bounded against CPU, I/O, and downstream capacity?
11. Are failed jobs handled via retry/dead-letter/idempotency policies?
12. Are shared queues and collections guaranteed thread-safe?
13. Are `accepted_total` and `processed_total` tracked distinctly?
14. Are queue depth, queue wait, service time, and latency histograms measured?
15. Are high load, timeouts, consumer failures, and multi-producer races tested?
16. If the process crashes, is losing in-memory-only queued jobs acceptable?
17. If durability is required, is there an external storage/broker beyond an in-memory queue?
18. Are error handling, alerts, and backlog caps documented against SLOs?

## 27. References

- [Java SE 26 API — BlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `put`, `take`, `offer`, `poll`, happens-before, and queue semantics.
- [Java SE 26 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded array-backed blocking queue.
- [Java SE 26 API — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, shutdownNow, awaitTermination.
- [Java SE 26 API — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancellation, and memory consistency.
- [Java SE 26 API — AtomicBoolean](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): shared state with visibility.
- [Java SE 26 API — AtomicInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic counter.
- [Java SE 26 API — TimeUnit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html): timeout units.
- [Java Language Specification, `17](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): threads and the Java Memory Model.

**Takeaway:** `BlockingQueue` safely exchanges work between producers and consumers; bounded queues provide backpressure and cap backlogs. `ExecutorService` manages workers, `Future` carries results and failures, and atomic primitives aid status publication and result counting. A sound pipeline needs a completion contract, timeouts, interruption handling, failure policies, and clean shutdown—not just a queue and several threads.
