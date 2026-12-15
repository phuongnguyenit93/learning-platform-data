# Pipeline with Backpressure Using LinkedBlockingDeque — Java 17+ Hands-On Practice

## 1. Real-World Scenario and Goals

A Java service receives data from HTTP, files, or a message broker. Producers generate work quickly, while consumers must call a database, process images, or send slower RPCs. If producers continue enqueuing unboundedly, the backlog can grow indefinitely and cause:

- Retaining thousands of payloads in heap, increasing GC time and risking `OutOfMemoryError`.
- Queue waiting latency so large that results are no longer useful by the time they are processed.
- Upstream requests acknowledged as "accepted" when there is actually no capacity to serve them within deadline.
- Threads and futures piling up before or after the queue, masking the real bottleneck.

**Backpressure** is the mechanism that forces upstream to react to downstream processing capacity: **wait when full**, **reject under control**, **throttle**, or hand off to an appropriately designed durable channel.

Within a single JVM, `java.util.concurrent.LinkedBlockingDeque<E>` offers a **bounded-capacity** constructor and blocking/timed operations. It fits simple producer–consumer pipelines well, including two-stage pipelines. The APIs below belong to `java.base`, remain in use in **Java SE 25**, and the sample code **compiles with Java 17**.

After this lesson, you can:
1. Distinguish `putLast`, `offerLast`, `offerLast(timeout)`, and `takeFirst`.
2. Create a **bounded** queue and prove that a producer blocks when the queue is full.
3. Use timeouts to respond to overload without silently dropping work.
4. Build two workers consuming jobs and shutting down cleanly using STOP markers.
5. Chain two bounded queues to observe backpressure **propagating upstream** across multiple stages.
6. Handle interruption, races, worker failures, retries, idempotency, and durability limits.
7. Monitor queue depth, offer timeouts, queue latency, and downstream saturation.

## 2. Structure of a Bounded Pipeline

~~~text
   Producer (may be faster than consumer)
      |
      | putLast(job) or offerLast(job, timeout)
      v
   +-------------------------------------+
   | LinkedBlockingDeque<Job>(capacity=2)|
   |    [Job 1]  [Job 2]                 |
   +-------------------------------------+
          |
          | takeFirst() -> frees 1 slot
          v
   Consumer / bounded worker pool
          |
          v
   Database / file / API / output sink

   If deque is full: producer must wait or receive false.
   If deque is empty: consumer takeFirst() will wait.
~~~

This mechanism slows down the thread calling `putLast` itself rather than creating an unbounded in-memory buffer. However, **capacity only limits elements currently sitting in the deque**. It does not count jobs already taken and being processed by consumers, pending `Future`s in another thread pool, HTTP requests, or bytes buffered upstream.

### Bounded vs Unbounded

~~~java
LinkedBlockingDeque<String> bounded = new LinkedBlockingDeque<>(128);
LinkedBlockingDeque<String> riskyDefault = new LinkedBlockingDeque<>();
~~~

This is an **in-method snippet**, not a standalone file; it requires importing `LinkedBlockingDeque`. The no-arg constructor defaults to capacity `Integer.MAX_VALUE`; in practice it does not prevent the queue from growing until heap exhaustion. Always pass **capacity ≥ 1** (zero or negative throws `IllegalArgumentException`), chosen based on payload memory, latency, and downstream budget.

One slot holds **one object reference to a job**: if each job retains a 10 MB byte array, 128 slots can retain huge object graphs. Never treat a "128-element" queue as a 128-byte budget.

## 3. Why Deque Instead of Queue?

`LinkedBlockingDeque` implements `BlockingDeque`, `BlockingQueue`, and `Deque`; it has a **head** and a **tail**. The default direction for a FIFO pipeline:

~~~text
putLast(A) -> [A]
putLast(B) -> [A, B]
putLast(C) -> [A, B, C]

takeFirst() -> A
takeFirst() -> B
takeFirst() -> C
~~~

You can use `putFirst` or `offerFirst` for urgent insertions, and `takeLast` to remove from the tail, but **those choices alter ordering**. A queue used at both ends **still shares a single capacity**; there is no separate quota for the head and separate quota for the tail.

If both ends are not needed, `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` can also fit. The key distinction here is choosing `LinkedBlockingDeque` to support FIFO while retaining the option for intentional priority/retry handling if required.

## 4. Operations That Apply Backpressure

Ways to handle a **full queue**:

| Method | If space available | If full |
| --- | --- | --- |
| `addLast(e)` | Adds at tail | Throws `IllegalStateException` |
| `offerLast(e)` | Returns `true` | Returns `false` immediately |
| `putLast(e)` | Adds at tail | **Waits** for space or interruption |
| `offerLast(e,t,unit)` | Returns `true` | Waits until deadline, then `false` |
| `addFirst(e)` | Adds at head | Throws `IllegalStateException` |
| `offerFirst(e)` | Returns `true` | Returns `false` immediately |
| `putFirst(e)` | Adds at head | Waits for space or interruption |
| `offerFirst(e,t,unit)` | Returns `true` | Waits until deadline, then `false` |

When the **queue is empty**:

| Method | If work available | If empty |
| --- | --- | --- |
| `takeFirst()` | Removes and returns head | **Waits** or throws `InterruptedException` |
| `pollFirst()` | Removes/returns | Returns `null` immediately |
| `pollFirst(t,unit)` | Removes/returns | Waits until deadline, then `null` |
| `removeFirst()` | Removes/returns | `NoSuchElementException` |
| `peekFirst()` | Inspects without removing | Returns `null` |
| `takeLast()` | Removes and returns tail | Waits or interrupted |

`BlockingQueue.put(e)` is equivalent to `putLast(e)`; `take()` is equivalent to `takeFirst()` on a `BlockingDeque`. The API **forbids null elements**; `putLast(null)` throws `NullPointerException`. Consequently, `null` from `pollFirst(timeout)` means "no element became available within the timeout," not a valid null job.

### Choosing an API by SLA

- **Background ETL** that can wait: `putLast` produces a clear backpressure signal.
- **HTTP ingress with a deadline**: `offerLast(job,100,TimeUnit.MILLISECONDS)` avoids hanging threads for too long.
- **Best-effort telemetry**: `offerLast(job)` and count dropped/rejected items if policy allows.
- **Critical transactions**: do not acknowledge success merely because an item entered an in-memory deque; commit/ack durably first, or use a durable broker.

~~~java
boolean accepted = queue.offerLast(job, 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Reject overload or route to a durable queue per policy.
}
~~~

This is an **in-method snippet** assuming `queue`/`job`, importing `TimeUnit`, and handling `InterruptedException`. `false` is meaningful overload feedback; **never silently drop the job** and return success to the caller. Retries must also be bounded with backoff, otherwise they cause a retry storm.

## 5. Exercise 1 — Full Queue, Blocked Producer, Timeout, and Interrupt

Goal: prove that `putLast` actually blocks when capacity is exhausted and resumes once `takeFirst` frees a slot, while also testing `offerLast` and interruption.

**File `DequeBackpressureBasics.java` — standalone Java 17+ program:**

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DequeBackpressureBasics {
    public static void main(String[] args) throws Exception {
        LinkedBlockingDeque<String> deque = new LinkedBlockingDeque<>(1);
        deque.putLast("first");
        System.out.println("bounded queue full: " + (deque.size() == 1));
        System.out.println("offerLast rejects immediately: "
                + !deque.offerLast("second"));
        System.out.println("offerLast times out on full queue: "
                + !deque.offerLast("second", 100, TimeUnit.MILLISECONDS));

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            CountDownLatch started = new CountDownLatch(1);
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    deque.putLast("second");
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(interrupted);
                }
            });
            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Producer did not start");
            }

            boolean blocked;
            try {
                future.get(100, TimeUnit.MILLISECONDS);
                blocked = false;
            } catch (TimeoutException expected) {
                blocked = true;
            }
            System.out.println("putLast waits for a slot: " + blocked);
            System.out.println("first item consumed: "
                    + "first".equals(deque.takeFirst()));
            future.get(2, TimeUnit.SECONDS);
            System.out.println("producer resumed: " + future.isDone());
            System.out.println("second item consumed: "
                    + "second".equals(deque.takeFirst()));
            System.out.println("queue drained: " + deque.isEmpty());
        } finally {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Executor did not terminate");
            }
        }

        LinkedBlockingDeque<String> interruptedQueue =
                new LinkedBlockingDeque<>(1);
        interruptedQueue.putLast("reserved");
        AtomicBoolean sawInterrupt = new AtomicBoolean();
        CountDownLatch entered = new CountDownLatch(1);
        Thread blockedProducer = new Thread(() -> {
            entered.countDown();
            try {
                interruptedQueue.putLast("not-inserted");
            } catch (InterruptedException expected) {
                sawInterrupt.set(true);
                Thread.currentThread().interrupt();
            }
        }, "interruptible-producer");
        blockedProducer.start();
        if (!entered.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Interrupt test did not start");
        }
        blockedProducer.interrupt();
        blockedProducer.join(2000);
        if (blockedProducer.isAlive()) {
            throw new IllegalStateException("Producer failed to stop");
        }
        System.out.println("blocked putLast handles interruption: "
                + sawInterrupt.get());
        System.out.println("interrupted item was not inserted: "
                + (interruptedQueue.size() == 1
                && "reserved".equals(interruptedQueue.peekFirst())));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 DequeBackpressureBasics.java
java DequeBackpressureBasics
~~~

**Exact stdout** verified on OpenJDK 24.0.2 with `javac --release 17`:

~~~text
bounded queue full: true
offerLast rejects immediately: true
offerLast times out on full queue: true
putLast waits for a slot: true
first item consumed: true
producer resumed: true
second item consumed: true
queue drained: true
blocked putLast handles interruption: true
interrupted item was not inserted: true
~~~

### Timeline Explanation

~~~text
t0: queue capacity=1; putLast(first) -> [first]
t1: offerLast(second) -> false, queue unchanged
t2: timed offerLast(second,100ms) -> false after deadline
t3: worker calls putLast(second), must wait
t4: main Future.get(100ms) -> TimeoutException, worker not finished yet
t5: main takeFirst() -> first, frees one slot
t6: worker resumes putLast(second) -> [second]
t7: main takeFirst() -> second; queue empty
~~~

`Future.get(timeout)` only **times out waiting for the result**; it **does not cancel the worker**. In the test, after taking `first`, we still call `future.get` to verify the producer finishes. The interrupt test at the end uses a separate deque that stays full with no consumer, so the interrupted thread is waiting for space; it handles `InterruptedException` and exits. Never use `Thread.stop()` or spin-waits.

**Test determinism:** the `CountDownLatch` instances establish execution boundaries, and queue-full is an intentional state. Still, a very slow runtime or stalled CI host could affect a 100 ms timeout; adjust test deadlines for your environment rather than treating timings as absolute scheduler promises.

## 6. Exercise 2 — Multiple Consumers, Deadline Overload, Graceful Shutdown

A realistic pipeline may have one producer and two consumers. The queue is a `BlockingDeque<Job>` of capacity 2; consumer threads are held back initially to exercise overload before being released to process. The producer submits exactly 6 jobs with IDs 1..6.

**Main protocol:**
1. Start two fixed consumers held at `mayConsume.await()`.
2. Enqueue 1, 2, filling the queue; verify `offerLast` for job 3 returns `false` both immediately and after the deadline.
3. Release `mayConsume`; enqueue 3..6 via timed `offerLast`, checking each result.
4. Wait on `CountDownLatch completed` to confirm all 6 jobs pass through the demo processing logic.
5. Enqueue **two non-null STOP markers** at the **tail** of the deque, one per consumer.
6. Wait on worker `Future`s, shut down the executor, and verify the queue is empty.

### File BoundedPipelineDemo.java

~~~java
import java.util.Set;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedPipelineDemo {
    private record Job(int id, boolean stop) {}
    private static final Job STOP = new Job(-1, true);
    private static final int WORKERS = 2;
    private static final int TOTAL = 6;

    public static void main(String[] args) throws Exception {
        BlockingDeque<Job> queue = new LinkedBlockingDeque<>(2);
        CountDownLatch mayConsume = new CountDownLatch(1);
        CountDownLatch completed = new CountDownLatch(TOTAL);
        Set<Integer> ids = ConcurrentHashMap.newKeySet();
        AtomicInteger duplicates = new AtomicInteger();
        AtomicInteger stopSignals = new AtomicInteger();
        ExecutorService consumers = Executors.newFixedThreadPool(WORKERS);
        boolean successful = false;
        try {
            Future<?>[] workers = new Future<?>[WORKERS];
            for (int i = 0; i < workers.length; i++) {
                workers[i] = consumers.submit(() -> {
                    try {
                        mayConsume.await();
                        while (true) {
                            Job job = queue.takeFirst();
                            if (job.stop()) {
                                stopSignals.incrementAndGet();
                                return;
                            }
                            if (!ids.add(job.id())) {
                                duplicates.incrementAndGet();
                            }
                            completed.countDown();
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                });
            }

            queue.putLast(new Job(1, false));
            queue.putLast(new Job(2, false));
            System.out.println("configured capacity: 2");
            System.out.println("prefill reaches capacity: "
                    + (queue.size() == 2));
            System.out.println("immediate overload rejected: "
                    + !queue.offerLast(new Job(3, false)));
            System.out.println("deadline overload rejected: "
                    + !queue.offerLast(new Job(3, false),
                            100, TimeUnit.MILLISECONDS));

            mayConsume.countDown();
            for (int id = 3; id <= TOTAL; id++) {
                boolean accepted = queue.offerLast(
                        new Job(id, false), 3, TimeUnit.SECONDS);
                if (!accepted) {
                    throw new IllegalStateException("Job " + id + " not accepted");
                }
            }
            boolean completedInTime = completed.await(5, TimeUnit.SECONDS);
            if (!completedInTime) {
                throw new IllegalStateException("Processing deadline exceeded");
            }
            for (int i = 0; i < WORKERS; i++) {
                boolean sent = queue.offerLast(STOP, 3, TimeUnit.SECONDS);
                if (!sent) {
                    throw new IllegalStateException("Could not send STOP");
                }
            }
            for (Future<?> worker : workers) {
                worker.get(5, TimeUnit.SECONDS);
            }
            consumers.shutdown();
            successful = consumers.awaitTermination(5, TimeUnit.SECONDS);

            boolean allIds = ids.equals(Set.of(1, 2, 3, 4, 5, 6));
            System.out.println("all six accepted jobs completed: "
                    + completedInTime);
            System.out.println("exactly ids 1..6 seen: " + allIds);
            System.out.println("no duplicate processing: "
                    + (duplicates.get() == 0));
            System.out.println("one stop signal per worker: "
                    + (stopSignals.get() == WORKERS));
            System.out.println("queue empty after shutdown: "
                    + queue.isEmpty());
            System.out.println("workers terminated: " + successful);
        } finally {
            mayConsume.countDown();
            if (!successful) {
                consumers.shutdownNow();
                if (!consumers.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Workers stuck on shutdown");
                }
            }
        }
    }
}
~~~

Commands:

~~~bash
javac --release 17 BoundedPipelineDemo.java
java BoundedPipelineDemo
~~~

**Exact stdout** on OpenJDK 24.0.2:

~~~text
configured capacity: 2
prefill reaches capacity: true
immediate overload rejected: true
deadline overload rejected: true
all six accepted jobs completed: true
exactly ids 1..6 seen: true
no duplicate processing: true
one stop signal per worker: true
queue empty after shutdown: true
workers terminated: true
~~~

### Result Explanation

- `queue.size()==2` while consumers are waiting proves the queue is full.
- A failed `offerLast` **does not lose an already-accepted job**: in the demo, job 3 is rejected on the first attempts and then submitted **exactly once** after releasing consumers.
- `ConcurrentHashMap.newKeySet()` lets both consumers record IDs safely; `AtomicInteger` counts duplicates and stop markers.
- `CountDownLatch completed` decrements after each job passes through the demo handler; production should only mark completion once the business operation has a clear outcome.
- `STOP` is a `record Job(-1,true)`, not `null`, enqueued after all 6 jobs complete and no producer submits further work.
- `ExecutorService.shutdown()` is called after sending `STOP`; a worker blocked in `takeFirst()` does not exit solely because the executor was shut down.
- `shutdownNow()` inside `finally` is **emergency cleanup if the test fails**, not a normal shutdown path that guarantees no job loss.

**Important caveat:** `takeFirst` only ensures a queue element is removed by **one consumer**, **not** that its business side effect happens once. A consumer can crash after `takeFirst` before committing to the DB; the job is already removed and can be lost. Durable exactly-once-like behavior requires a persistent broker/transactional outbox, acknowledgments, idempotent processing, and reconciliation.

## 7. Exercise 3 — Backpressure Propagating Across Two Stages

A single bounded queue does not represent a multi-stage pipeline. Connect **two deques of capacity 1**:

~~~text
Producer
   | input.putLast(d)
   v
[Input queue, capacity=1]        [c]
   |
Stage A: takeFirst -> transform -> output.putLast
   |  took b, but BLOCKED because output is full
   v
[Output queue, capacity=1]       [a]
   |
Stage B held waiting
   |
   v
Final consumer
~~~

The sequence is built deterministically with latches:
- Stage A places `a` into `output`.
- Stage B is not yet allowed to consume, so `output` stays full.
- Stage A takes `b` and attempts to place it into `output`, becoming **blocked**.
- The producer puts `c` into `input`, filling `input`.
- A second producer attempts to put `d` into `input` and becomes **blocked**, even though it never interacts directly with Stage B.
- Once Stage B is allowed to run, pressure drains from downstream upward, and all four items finish in FIFO order.

### File TwoStageBackpressureDemo.java

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class TwoStageBackpressureDemo {
    public static void main(String[] args) throws Exception {
        LinkedBlockingDeque<String> input = new LinkedBlockingDeque<>(1);
        LinkedBlockingDeque<String> output = new LinkedBlockingDeque<>(1);
        CountDownLatch forwardedFirst = new CountDownLatch(1);
        CountDownLatch secondTaken = new CountDownLatch(1);
        CountDownLatch downstreamAllowed = new CountDownLatch(1);
        CountDownLatch upstreamStarted = new CountDownLatch(1);
        List<String> results = new ArrayList<>();
        ExecutorService executor = Executors.newFixedThreadPool(3);
        boolean finished = false;
        try {
            Future<?> stageOne = executor.submit(() -> {
                try {
                    for (int index = 0; index < 4; index++) {
                        String item = input.takeFirst();
                        if (index == 1) secondTaken.countDown();
                        output.putLast(item);
                        if (index == 0) forwardedFirst.countDown();
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(interrupted);
                }
            });
            Future<?> stageTwo = executor.submit(() -> {
                try {
                    downstreamAllowed.await();
                    for (int i = 0; i < 4; i++) {
                        results.add(output.takeFirst());
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(interrupted);
                }
            });

            input.putLast("a");
            if (!forwardedFirst.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First forwarding timed out");
            }
            input.putLast("b");
            if (!secondTaken.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Second forwarding did not start");
            }
            input.putLast("c");
            Future<?> upstream = executor.submit(() -> {
                upstreamStarted.countDown();
                try {
                    input.putLast("d");
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(interrupted);
                }
            });
            if (!upstreamStarted.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Upstream producer did not start");
            }
            System.out.println("downstream buffer full: "
                    + (output.size() == 1));
            System.out.println("upstream buffer full: "
                    + (input.size() == 1));
            boolean blocked;
            try {
                upstream.get(150, TimeUnit.MILLISECONDS);
                blocked = false;
            } catch (TimeoutException expected) {
                blocked = true;
            }
            System.out.println("upstream blocked by downstream: " + blocked);

            downstreamAllowed.countDown();
            upstream.get(3, TimeUnit.SECONDS);
            stageOne.get(3, TimeUnit.SECONDS);
            stageTwo.get(3, TimeUnit.SECONDS);
            executor.shutdown();
            finished = executor.awaitTermination(3, TimeUnit.SECONDS);
            System.out.println("producer resumed after release: "
                    + upstream.isDone());
            System.out.println("FIFO across two stages: "
                    + results.equals(List.of("a", "b", "c", "d")));
            System.out.println("both buffers drained: "
                    + (input.isEmpty() && output.isEmpty()));
            System.out.println("all threads terminated: " + finished);
        } finally {
            downstreamAllowed.countDown();
            if (!finished) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Threads did not stop");
                }
            }
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 TwoStageBackpressureDemo.java
java TwoStageBackpressureDemo
~~~

**Exact stdout** verified on OpenJDK 24.0.2, `javac --release 17`:

~~~text
downstream buffer full: true
upstream buffer full: true
upstream blocked by downstream: true
producer resumed after release: true
FIFO across two stages: true
both buffers drained: true
all threads terminated: true
~~~

The line `upstream blocked by downstream: true` is the **proof of backpressure propagation**: the last producer is not blocked by Stage B directly, but because Stage B is slow → `output` queue fills → Stage A cannot forward `b` → `input` queue fills → producer cannot insert `d`.

**Only one Stage A and one Stage B** run here, so the example keeps simple FIFO order. With multiple concurrent consumers, **dequeue order** may be FIFO while **completion order** can differ. Use per-key ordering/partitioning or a sequence-aware sink when business rules require ordering.

## 8. Designing Shutdown for Long-Running Pipelines

`LinkedBlockingDeque` **has no `close()` to mark end-of-stream**; a worker in `takeFirst()` can wait indefinitely when no more jobs arrive. Calling `ExecutorService.shutdown()` only stops accepting **new task submissions into the executor**; it **does not wake up** a worker blocked on a separate deque.

Safe shutdown protocol using STOP markers:

~~~text
RUNNING
   |
   +-> Stop accepting new jobs (admission closed)
   |
   +-> Wait until all producers stop sending to the queue
   |
   +-> Wait for or ensure accepted jobs are processed/acked
   |
   +-> putLast(STOP) / offerLast(STOP, deadline)
       one marker for EACH worker
   |
   +-> Worker receives STOP from takeFirst and exits
   |
   +-> Future.get / executor.shutdown / awaitTermination
   |
   +-> Check remaining queue + outstanding business work
   v
TERMINATED
~~~

A STOP marker is also called a **poison pill** in some producer–consumer designs. It is **never `null`**; use a sentinel object/record with an explicit field. With two consumers, place **two markers at the tail** so both workers can terminate. Do not push STOP to the head with `putFirst` while jobs still need draining, because STOP could overtake pending work.

**Do not send STOP while producers are still allowed to write new jobs**: a job could be enqueued after the marker, after workers have already exited. Use a barrier/lifecycle flag to block new admissions before stopping. When the deque is full, sending a marker may also wait; use a bounded deadline and a fallback plan.

If a worker dies before receiving a marker, or an in-progress job hangs, graceful shutdown may not finish within the deadline. `shutdownNow()` is only a best-effort interrupt: it provides **no** transactional rollback and no guarantee that all accepted jobs were processed. Only call it "graceful" when the status of every accepted job is accounted for.

### When to Use `pollFirst` Instead of `takeFirst`?

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Job next = queue.pollFirst(250, TimeUnit.MILLISECONDS);
    if (next == null) {
        // No element before deadline; check shutdown flag and continue.
        continue;
    }
    process(next);
}
~~~

This is an in-method snippet assuming `Job`, `queue`, and `process`, requiring handling of `InterruptedException`. Advantage: periodically checks lifecycle flags. Disadvantage: polling latency and races with producers must be handled. STOP markers or a proper cancellation protocol are usually clearer in finite pipelines.

## 9. Handling InterruptedException and Cancellation Properly

Blocking operations such as `putLast`, `takeFirst`, and timed `offerLast` can throw `InterruptedException`. The rule is to **propagate** if the method signature allows, or **restore the interrupt flag and exit** if the current layer cannot rethrow it:

~~~java
try {
    queue.putLast(job);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return; // Exit method; do not keep looping and ignoring the interrupt.
}
~~~

This is an in-method snippet in a `void` method where `job` and `queue` exist. Never catch `InterruptedException` in a `while(true)` loop and ignore it: the worker may never stop, causing shutdown timeouts.

Interruption while waiting for space and interruption **after a consumer has already taken a job** have different consequences. If a consumer has taken a job and is interrupted mid-transaction, **the deque does not put the job back automatically**. Rollback, idempotency, retry, or dead-lettering must be decided at the business layer. Do not equate a thread-safe deque with exactly-once delivery.

## 10. FIFO, Priority, Retries, and Starvation

For FIFO, producers **insert at the tail** and consumers **take from the head**. When using `offerFirst` for urgent jobs or retries, you jump an element ahead of waiting jobs. That can work for small priority needs, but it carries risks:

- Normal jobs can suffer **starvation** if a stream keeps pushing retries to the head.
- Per-key FIFO can be violated, causing out-of-order business state updates.
- Immediate retries can fail repeatedly while downstream has not yet recovered.
- `offerFirst` can return `false` if the queue is full; code still needs a fallback.
- Requeuing partially processed work can create duplicate side effects.

Instead of infinite retries at the head, use `maxAttempts`, delayed retry scheduling/backoff, idempotency keys, dead-lettering, and load control. `LinkedBlockingDeque` is **not a delayed scheduler** and has no built-in retry semantics.

`LinkedBlockingDeque` also has **no fairness constructor**; never promise that the longest-waiting producer gets the next slot first or that consumers are served strictly in arrival order. FIFO of **accepted elements** differs from fairness among **threads contending for capacity**.

## 11. Happens-Before Relationships and Data Safety

Per the `BlockingDeque` Javadoc, actions in a thread prior to placing an object into a deque **happen-before** actions in a consumer thread subsequent to accessing or removing that element. This is a **safe publication** tool for producer–consumer communication.

~~~java
record Event(int id, String body) {}
Event event = new Event(42, "ready");
queue.putLast(event);
// Another consumer thread: Event received = queue.takeFirst();
~~~

This is an illustrative in-method snippet with a suitably typed `queue`; `record` is available in Java 17. However, the queue only synchronizes the handoff. If a producer continues **mutating a mutable payload after enqueuing**, data races can occur; prefer immutable records/DTOs or explicit ownership transfer.

A thread-safe queue does not automatically make business objects, counters, or DB writes thread-safe. In Example 2, IDs live in a concurrent set, counters are atomic, and `CountDownLatch` manages the completion signal. In Example 3, a single thread writes `ArrayList results`, and `main` reads it after `Future.get()` — a valid synchronization boundary.

## 12. Capacity and Load Measurement

A queue of capacity `C` bounds **queued items**, not total in-flight work:

~~~text
producer/pending HTTP request  [outside deque]
               |
         deque capacity 50     [at most 50 waiting]
               |
           8 consumers         [up to 8 more running]
               |
         DB connection pool    [separate limit]
~~~

You must account for buffers and threads both upstream and downstream. To enforce a total in-flight cap, use a `Semaphore` as an admission permit held until the job completes, or design a bounded pipeline across all stages.

### Sizing Capacity by SLO, Not Guesswork

- `queueCapacity`: memory budget, maximum payload size, burst characteristics.
- `workerCount`: throughput and downstream DB/RPC limits.
- `maxQueueWait`: maximum time a job may wait before becoming stale.
- `offerTimeout`: deadline upstream can wait without triggering cascading timeouts.
- `rejectionPolicy`: fail fast, 429/503, bounded retry, durable handoff, or defined sampling/drop.
- `drainTimeout`: time deploy/shutdown allows the pipeline to finish.

Little's law `L = λ × W` estimates mean in-flight count from arrival/throughput rate and mean total time in a steady-state system. For example, 200 jobs/s × 0.1 s ≈ 20 average jobs in the system **does not mean queue capacity should be set to exactly 20**. Tail latency distributions, capacity, and overload policies must all be measured.

### Metrics to Measure

| Metric | Purpose |
| --- | --- |
| `queue_depth`/`remaining_capacity` | Detect queue saturation |
| `queue_wait_seconds` | Latency from enqueue to dequeue |
| `offer_wait_seconds` | How long producers wait |
| `offer_timeout_total`/`rejected_total` | Intentionally rejected jobs |
| `processing_duration_seconds` | Execution time and downstream latency |
| `worker_active`/`worker_failed` | Consumer health |
| `job_success_total`/`job_failure_total` | Outcome after commit, not after take |
| `retry_total`/`dead_letter_total` | Failure load and retry bounds |
| `shutdown_drain_seconds` | Time from closing admission to completion |

`size()` and `remainingCapacity()` are only snapshots; another thread can change capacity right after reading. Never do:

~~~java
if (queue.remainingCapacity() > 0) {
    queue.addLast(job); // Race: the slot can be taken by another thread.
}
~~~

This is an anti-pattern. Replace it with `offerLast(job)` and check the boolean — the admission decision happens within the same operation.

## 13. Important Limitation: ThreadPoolExecutor Has Its Own Queue

A common trap: developers create `Executors.newFixedThreadPool(4)` and submit **millions** of jobs directly. A default fixed pool uses an **unbounded work queue** in the JDK implementation, so even with only 4 threads, pending `Runnable`s/`Future`s can consume massive RAM.

~~~java
ExecutorService pool = Executors.newFixedThreadPool(4);
for (Job job : tooManyJobs) {
    pool.submit(() -> process(job)); // Can accumulate unbounded pending tasks.
}
~~~

This is an **illustrative anti-pattern** (`Job`, `tooManyJobs`, `process` are application-supplied), not a standalone class. In the runnable examples, the executor only accepts **2–3 fixed worker tasks**, while **business jobs** always flow through the bounded `LinkedBlockingDeque`.

If you need to bound direct task submissions, consider `ThreadPoolExecutor` with `ArrayBlockingQueue` and a policy-driven `RejectedExecutionHandler`, or gate with a `Semaphore`. Do not place a bounded deque at one tier while leaving other tiers with unbounded executors or retry buffers.

Virtual threads in Java 21+ reduce the cost of many blocking operations, yet they **do not** make an unbounded workload bounded; admission control and downstream limits are still necessary.

## 14. No Durability or Exactly-Once Guarantees

An in-memory queue is not a broker. Once a consumer calls `takeFirst`, the element has **left the queue**. If the JVM crashes right after that before committing to the DB, the job can be lost. If a producer retries because it is unsure whether a job was received, it may re-enqueue and cause duplicate processing.

For work that must not be lost:
- Persist the job before returning accepted, or use a durable message broker.
- Acknowledge after committing results; reconcile on crash.
- Add idempotency keys to business operations.
- Use bounded retries, backoff, and dead-lettering.
- Consider transactional outbox when events must be emitted atomically with state updates.

`LinkedBlockingDeque` itself provides **thread-safe queue operations**, **not** delivery guarantees across process failures.

## 15. Monitoring and Batch Operations: Use Correctly to Avoid Job Loss

`size()` is the element count at the moment of the call; `remainingCapacity()` is the ideal remaining slots. Neither **reserves capacity**, and both can become stale immediately after returning.

`drainTo(Collection,maxElements)` removes up to a limit of elements from the deque into a collection. Use it for batch processing, keeping in mind that jobs **have already left the queue**:

~~~java
List<Job> batch = new ArrayList<>();
int moved = queue.drainTo(batch, 100);
if (moved > 0) {
    // Only acknowledge after the batch is processed successfully.
}
~~~

This is an in-method snippet with suitable `queue`/`Job` and imports. If batch processing fails, the queue **does not automatically reclaim the jobs**. `clear()` likewise discards all waiting jobs; it is **not** a graceful shutdown.

The iterator/spliterator of `LinkedBlockingDeque` is **weakly consistent**, not an atomic lock-the-world snapshot. Do not rely on iterating to assert that all jobs have finished while producers/consumers remain active.

## 16. Comparing Modern Alternatives

| Structure | Bound | Best Fit |
| --- | --- | --- |
| `LinkedBlockingDeque(capacity)` | Explicitly bounded | FIFO or two-ended pipeline, blocking/timeout |
| `LinkedBlockingDeque()` | Max int | Avoid when memory backpressure is needed |
| `ArrayBlockingQueue(capacity)` | Bounded array | Single-ended FIFO, predictable footprint |
| `LinkedBlockingQueue(capacity)` | Bounded linked | Single-ended FIFO |
| `SynchronousQueue` | Zero buffer | Direct handoff to consumer |
| `ConcurrentLinkedDeque` | No blocking/capacity | When admission is controlled elsewhere |
| `PriorityBlockingQueue` | Unbounded by default | Priority, but must add separate bound |
| `DelayQueue` | Unbounded by default | Delay scheduling with separate admission |
| `Semaphore` | Bounded permits | Bounding total in-flight resources |
| `Flow.Publisher/Subscriber` | `request(n)` demand | Reactive backpressure when entire stream honors demand |
| `ThreadPoolExecutor` + bounded queue | Configurable | Bounded task submission |
| `Executors.newVirtualThreadPerTaskExecutor()` | Not a bounded queue | Java 21+, needs separate backpressure |

**Choose the simplest structure matching the required semantics.** If only FIFO is needed, `ArrayBlockingQueue` is often easier to reason about. If both ends are needed or to demonstrate `putFirst/putLast`, `LinkedBlockingDeque` fits.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Omitting capacity | Queue can grow near RAM limit | Bounded constructor |
| Capacity 0/negative | `IllegalArgumentException` | Capacity at least 1 |
| Indefinite `putLast` on HTTP thread | Request timeout/hang | Timed `offer` |
| Ignoring `offerLast` returning `false` | Job loss or false acknowledgment | Explicit overload policy |
| Using `null` as stop marker | `NullPointerException` | `STOP` object/record |
| Sending STOP before producers stop | Jobs after STOP go unprocessed | Close admission first |
| One STOP for multiple workers | Other workers wait forever | One marker/worker or another protocol |
| Using `putFirst(STOP)` | STOP overtakes pending jobs | Place at tail after drain |
| Calling `shutdown` while workers are in `takeFirst` | Does not wake consumers | STOP/interrupt |
| Abusing `shutdownNow` | Can drop in-flight work | Graceful drain when needed |
| Swallowing `InterruptedException` | Executor fails to stop | Propagate/restore flag |
| Exiting because `size()==0` | Producer may enqueue right after | Lifecycle barrier |
| Checking `remainingCapacity>0` then `add` | Race | Atomic `offerLast` |
| Assuming FIFO dequeue = FIFO completion | Multiple workers finish out of order | Partitioning/single consumer |
| Using `offerFirst` for all retries | Starvation/reordering | Bounded retry + scheduler |
| Attaching mutable job and editing after enqueue | Data race | Immutable DTO |
| Bounded queue only, unbounded futures | Memory still grows | Limit upstream/executor |
| Assuming queue capacity is total in-flight | Running jobs are outside queue | Semaphore/overall admission |
| Treating take as commit | Crash after take loses job | Durable ack/idempotency |
| Calling `clear()` on shutdown | Drops jobs | Explicit drain/stop policy |
| Calling `drainTo` and failing to process batch | Jobs vanish from queue | Explicit batch ack/retry |
| Producer ignoring `InterruptedException` | Improper cancellation | Cancellation semantics |
| Unmonitored worker exception | Producer blocks forever | Monitor `Future`/health |
| Only raising capacity when queue is full | Hides overload, raises latency | SLO sizing + overload policy |
| Logging raw payloads | Leaks secrets/PII | Minimize/redact telemetry |

## 18. Testing and Self-Assessment Checklist

| Case | Expected |
| --- | --- |
| `new LinkedBlockingDeque<>(1)` | Succeeds |
| Full queue, `offerLast` | `false` immediately |
| Full queue, timed offer | `false` after deadline |
| Full queue, `putLast` | Blocks/interruptible |
| Consumer takes 1 item | Waiting producer can resume |
| FIFO `putLast/takeFirst` | Older job taken first |
| Empty queue, `takeFirst` | Blocks |
| Empty queue, `pollFirst(timeout)` | `null` |
| `null` element | `NullPointerException` |
| Blocked producer interrupted | Thread exits cleanly |
| Two workers started | Does not inflate queued job count |
| Queue full before releasing gate | Timeout/rejection works properly |
| 6 jobs accepted | 6 jobs processed |
| 2 STOP markers | 2 workers stop |
| `Future.get` expires | `TimeoutException`, does not auto-cancel |
| Normal shutdown | Workers and queue clean |
| 2-stage output full | Stage A blocks |
| 2-stage input full | Upstream producer blocks |
| Release downstream gate | Upstream producer resumes |
| Multiple consumers | Completion order can differ from FIFO |
| Failure after dequeue | Not automatically retried |
| Concurrent `size`/`remainingCapacity` | Gauge only, not a reservation |
| Unbounded executor queue | Flagged as a backpressure gap |
| Large job payload | Has memory/bytes budget |
| Telemetry backend failure | Bounded logging/export policy |
| JVM crash | Never assume in-memory queue is durable |

**Quick self-check:**
1. Why is the default constructor unsuitable for backpressure? — Capacity is `Integer.MAX_VALUE`.
2. What does `putLast` do when the queue is full? — Waits until space opens or interrupted.
3. What does `offerLast` do when the queue is full? — Returns `false`; timed version waits up to the deadline.
4. What does `takeFirst` do? — Waits for a job, retrieves and removes from the head of the deque.
5. Why not use `null` as a sentinel? — The queue forbids `null`.
6. When should STOP markers be sent? — After stopping admission and with explicit shutdown ordering.
7. Is one STOP enough for two workers? — No, if both rely on the marker protocol.
8. Why not send STOP using `putFirst`? — It could overtake waiting jobs.
9. When does multi-stage backpressure occur? — A full downstream queue blocks the preceding stage, filling the upstream queue.
10. Does a queue bound limit total memory? — It only limits queued element count; payloads, running jobs, and upstream are outside.
11. Does `takeFirst` mean the business work is committed? — No.
12. Do multiple consumers guarantee FIFO completion? — No.
13. Does `remainingCapacity` reserve a slot? — No.
14. Do virtual threads automatically bound work? — No.
15. What is the choice when critical jobs must not be lost? — Durable broker/outbox, ack, and idempotency.
16. Which metrics are needed before deploying? — Queue depth/age, offer wait, rejections, processing latency/failures, and worker health.

## 19. Current Official Documentation

- [Java SE 25 — LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html): optional bound, constructors, queue/deque operations, `remainingCapacity`, `drainTo`, weakly consistent iterators.
- [Java SE 25 — BlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html): four ways to handle full/empty queues, FIFO equivalents, and memory consistency effects.
- [Java SE 25 — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking, timed operations, visibility/happens-before.
- [Java SE 25 — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle, `shutdown/shutdownNow`, `awaitTermination`, and `Future`.
- [Java SE 25 — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get` timeout and task completion.
- [Java SE 25 — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordination in unit/integration tests.
- [Java SE 25 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queue policy and rejection.
- [Java SE 25 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO alternative.
- [Java SE 25 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): thread-safe sets/counters.
- [Java SE 25 — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): total in-flight permits.
- [Java SE 25 — Flow](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Flow.html): `request(n)` demand-based reactive API.
- [Java SE 25 — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): workers and executor configuration.

**Conclusion:** `LinkedBlockingDeque<>(capacity)` implements in-JVM backpressure when **producers use `putLast` or timed `offerLast`**, and consumers use **`takeFirst`**. Bounded queues across multiple stages propagate pressure upstream. Yet a thread-safe queue alone does not provide exactly-once semantics, durability, FIFO completion across multiple workers, or bounds on all outstanding requests. A production pipeline must combine capacity sizing with an admission/rejection policy, stop/interrupt protocol, worker supervision, idempotency, and metrics.
