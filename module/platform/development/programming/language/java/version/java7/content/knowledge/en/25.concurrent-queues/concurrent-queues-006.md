# Rate Control When Concurrent Queues Are Unbounded in Java

## 1. Why Can a Thread-Safe Queue Still Overload a System?

In the producer–consumer model, producers create work and place it into a queue, while consumers pull work for processing. `ConcurrentLinkedQueue`, `LinkedBlockingQueue`, and other `java.util.concurrent` components let multiple threads access a queue safely, yet **concurrency safety does not equal safety for memory, latency, or load capacity**.

Suppose a service receives events, HTTP jobs, or image-processing tasks. It has 4 consumers, each handling a finite number of jobs per second, while producers can enqueue work faster. If the queue has no practical bound, unprocessed events **stay retained on the heap**: payloads, buffers, request contexts, references, callbacks, and object graphs. The GC cannot reclaim them while the queue still holds references.

As a result, the backlog grows, time-in-queue breaches deadlines, clients retry, GC overhead climbs, and eventually an `OutOfMemoryError` can occur. A successful `offer` **does not mean** the job can finish within SLA or that enough memory exists to retain every request.

**Direct topic:** "Rate control when queues are unbounded," under **"Concurrent Queues."**

**Special Note requirement:** this lesson uses only knowledge **still applicable on modern JDKs**, without relying on outdated or legacy tricks. `ConcurrentLinkedQueue`, `LinkedBlockingQueue`, `ArrayBlockingQueue`, `BlockingQueue`, `Semaphore`, and `ThreadPoolExecutor` remain present in Java 17/21. The main program is compiled/run with **Java 21**, using no removed APIs.

### After This Lesson, You Will Know How To

- Distinguish unbounded queues, bounded queues, and "excessively large default capacities."
- Understand why producers faster than consumers cause backlog accumulation.
- Select a bounded queue with `offer`/`offer(timeout)`/`put` aligned with deadlines.
- When forced to use an unbounded queue, place an **admission gate** using `Semaphore`.
- Distinguish bounding **items in the queue** from bounding **queued + in-flight jobs**.
- Ensure acquiring before enqueuing and releasing the permit exactly once.
- Understand why `queue.size()` + `offer()` fails to enforce a hard bound.
- Spot the unbounded-queue trap in `Executors.newFixedThreadPool`.
- Organize load shedding, backpressure, metrics, retries, and shutdown.
- Run a Java 21 program demonstrating these behaviors with deterministic output.

## 2. Unbounded, Bounded, and Queue Types

| API | Capacity | Key notes |
| --- | --- | --- |
| `ConcurrentLinkedQueue<E>` | **Unbounded**, nonblocking FIFO | `offer` does not wait for consumers; `poll` returns null if empty |
| `LinkedBlockingQueue<E>()` | Default **`Integer.MAX_VALUE`** | Operationally near-unbounded; exhausts heap before reaching limit |
| `LinkedBlockingQueue<E>(capacity)` | Bounded by argument | `offer` rejects, `put` blocks when full |
| `ArrayBlockingQueue<E>(capacity)` | Bounded fixed array | FIFO bounded buffer, `offer/put/take`, optional fairness |
| `PriorityBlockingQueue<E>` | Logically unbounded | Priority-ordered, not FIFO; still carries backlog risk |
| `LinkedTransferQueue<E>` | Unbounded | Transfer/handoff, yet `offer` imposes no bound |
| `DelayQueue<E>` | Unbounded | Elements wait until expiration; many delayed items still consume memory |
| `SynchronousQueue<E>` | Holds no internal items | Direct handoff; capacity depends on external consumers/pool |

**Unbounded != infinite RAM.** `LinkedBlockingQueue()` has an arithmetic limit of `Integer.MAX_VALUE`, yet on a real machine memory runs out orders of magnitude earlier. `ConcurrentLinkedQueue` is unbounded by contract and fails when resources run dry.

### 2.1. `ConcurrentLinkedQueue`

~~~java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();
queue.offer("A");
queue.offer("B");
String first = queue.poll(); // "A" if no other thread intervenes.
~~~

This is an illustrative snippet requiring `import java.util.concurrent.ConcurrentLinkedQueue`. The queue disallows null elements. `offer` and `poll` do not block like `BlockingQueue.put/take`; `poll()` returns null when empty and has no built-in mechanism to wake sleeping workers upon enqueue.

**Important:** `ConcurrentLinkedQueue.size()` is **not O(1)**. Per the Java SE 21 Javadoc, it must traverse elements, which can be slow and inaccurate while the queue is concurrently modified. Never call it on the hot-path admission check of every request.

### 2.2. `LinkedBlockingQueue`

~~~java
BlockingQueue<String> withoutBound = new LinkedBlockingQueue<>();
BlockingQueue<String> bounded = new LinkedBlockingQueue<>(256);
~~~

This is an illustrative snippet requiring imports. The no-argument constructor uses capacity `Integer.MAX_VALUE`; the parameterized constructor sets a practical bound, e.g., 256. The number 256 is merely an example, **not an optimal default capacity for every application**.

A "BlockingQueue" does not automatically provide timely backpressure if its capacity is practically infinite. If the queue is too large, `put` may fail to block before the JVM faces severe heap pressure.

### 2.3. `ArrayBlockingQueue`

~~~java
BlockingQueue<String> q = new ArrayBlockingQueue<>(2);
boolean first = q.offer("A"); // true
boolean second = q.offer("B"); // true
boolean third = q.offer("C"); // false when queue is full.
~~~

This is an illustrative snippet assuming no concurrent consumer. `ArrayBlockingQueue` has a fixed capacity from construction, and `offer` rejects when full. Its fairness constructor option can serve waiting threads more fairly, at a throughput tradeoff; fairness alone does not solve deadlines.

## 3. Arrival/Service Rates and Backlog Growth

Let:

- `λ` = rate of jobs **accepted** (accepted/s).
- `μ` = rate of jobs **completed** by consumers (completed/s).
- `Q` = queued jobs.

When rates are roughly steady without rejections or drops, over an interval:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t.
\]

For example, if producers submit 150 jobs/s and consumers finish 100 jobs/s continuously for 60 seconds, the backlog grows by roughly **3,000 jobs**. This is an **illustrative estimate**, not an exact formula for every instant due to concurrency, bursts, retries, and varying task durations.

If `λ > μ` long enough, a finite queue **eventually fills**, whereas an unbounded queue only postpones failure by consuming more RAM.

### 3.1. Backlog Turns Into Wait Time

If the backlog holds roughly 1,000 jobs, consumers process steadily at 100 jobs/s, and no new jobs arrive, it takes about **10 seconds** to drain. If a new request has a 2-second deadline, admitting it at the tail causes timeouts and retries before it even runs.

**Little's Law** `L = λW` under steady-state conditions relates average work in the system, arrival rate, and average residence time. Do not treat it as an absolute guarantee while queues are growing unstably.

### 3.2. Consumer Capacity Can Drop Unexpectedly

A slow downstream database, narrowed external API quota, GC pauses, CPU contention, or lock bottlenecks all reduce `μ`. Setting a rate limiter solely from best-case benchmarks can still admit work faster than real capacity when the service is degraded.

### 3.3. Why Doesn't GC Save a Growing Queue?

The queue still holds references to items, and items can retain large request bodies, byte arrays, maps, tracing metadata, callbacks, mutable state, or entire object graphs. While elements remain reachable, **GC cannot reclaim them**. Bounding item count may not even suffice if one item holds a 200 MB payload; add a **byte budget** and max payload size per request.

## 4. Backpressure, Admission, and Load Shedding

**Backpressure:** slow downstream makes upstream slow down or wait in a controlled way. **Admission control:** deciding whether to accept new work. **Load shedding:** rejecting or dropping non-critical work per policy to prevent total system collapse.

| Policy | When full | When suitable |
| --- | --- | --- |
| `offer` fail fast | Returns `false` immediately | HTTP requests with deadlines or needing early rejection |
| `offer(timeout)` | Waits up to deadline | Short bursts, bounded number of waiting producers |
| `put` | Waits for space or interrupt | Internal batches with external lifecycle and timeouts |
| `CallerRunsPolicy` | Caller executes job instead of pool | Some CPU workloads where slowing caller is acceptable |
| Drop/coalesce/sampling | Skips processing every item | Telemetry, state refreshes; must be business-approved |
| Durable broker/queue | Persists backlog durably | Jobs that cannot be lost and need recovery |
| Throttle/rate limit | Reduces admissions per interval | Smoothing bursts, protecting downstream quotas |
| Scale consumers | Increases processing capacity | When downstream can actually scale |

**A rate limiter alone is not a queue bound.** If consumer rate drops from 100/s to 10/s while the rate limit allows 80/s, backlog still grows. Combine rate limiting with bounded admission/queues and real load feedback.

### 4.1. Avoid Busy Retries

~~~java
while (!queue.offer(job)) {
    // Immediate retry with no deadline/backoff.
}
~~~

This is a **counterexample to avoid**. When the queue is full, the loop burns CPU, increases contention, ignores interruption/shutdown, and creates a retry storm. Use bounded waits, clear rejection reasons, exponential backoff+jitter, or upstream signaling.

### 4.2. Blocking Producers May Simply Shift the Backlog

If thousands of request threads block inside `put`, those threads still retain stacks, payloads, and connection contexts. The queue is bounded, yet waiting producers become unbounded. Also cap **concurrent producers**, wait times, and request/body sizes.

### 4.3. Never Silently Drop Guaranteed Jobs

For non-critical metrics, sampling/dropping can be a valid policy. For mandatory payments/orders/emails, silent drops are unacceptable; require explicit rejection, durable handoff, job IDs, error states, idempotency, and retry capability.

## 5. Approach 1: Use a Bounded `BlockingQueue`

This is typically the **simplest choice** when you control the queue:

~~~java
BlockingQueue<Job> queue = new ArrayBlockingQueue<>(256);
~~~

Illustrative snippet; `Job` and processing logic are application-defined. `LinkedBlockingQueue<>(256)` can also be used with its own memory/throughput tradeoffs.

### 5.1. Three Enqueue Styles With Distinct Semantics

**Do not wait when full:**

~~~java
boolean accepted = queue.offer(job);
if (!accepted) {
    // Report rejection/overload per API contract.
}
~~~

**Bounded wait:**

~~~java
boolean accepted = queue.offer(job, 100, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Admission timeout.
}
~~~

**Wait indefinitely until space is free or interrupted:**

~~~java
queue.put(job);
~~~

These snippets require imports, `job`/`queue` declarations, and `InterruptedException` handling for waiting calls. On request threads with deadlines, `put` can cause unbounded latency if consumers stall. On a logically unbounded queue, timed `offer` still will not enforce a useful low capacity.

### 5.2. Consuming With `take` or `poll(timeout)`

~~~java
Job job = queue.take();
try {
    process(job);
} finally {
    // Clean up job-specific resources per ownership.
}
~~~

Illustrative snippet needing `process` and shutdown. `take()` blocks when empty; `poll(timeout)` helps when periodically checking a stop flag. Once an item is removed from a bounded queue, its queue slot frees **immediately**, without waiting for job processing to finish.

### 5.3. Queued Limit Differs From Outstanding Limit

If a queue has 100 slots and the worker pool has 8 consumers, **100 queued + 8 in-flight** jobs can exist simultaneously (not counting the producer side). A bounded queue caps queued backlog; if you need to bound **all accepted-but-unfinished work**, add an outstanding quota like a `Semaphore` held until terminal completion.

## 6. Why `size()` Before `offer` Does Not Enforce a Bound

~~~java
if (queue.size() < maxItems) {
    queue.offer(job);
}
~~~

This is a **counterexample**. Two producers both see `size=9` when `limit=10` and both enqueue, reaching 11. Check and action are not atomic. On `ConcurrentLinkedQueue`, `size()` is also O(n) and can be inaccurate under concurrent mutations.

~~~java
if (semaphore.availablePermits() > 0) {
    queue.offer(job);
}
~~~

Also a **counterexample**. `availablePermits()` is purely observational with no reservation; another producer can grab the permit right afterward. To claim work capacity, call **`tryAcquire()`**.

## 7. Approach 2: Keep an Unbounded Queue but Gate Admission With `Semaphore`

When `ConcurrentLinkedQueue` must be kept for API/architectural reasons, place an admission gate in front:

~~~text
PRODUCER
   |
   v
Semaphore.tryAcquire()
   | no permit -> reject/timed wait/backoff
   v
ConcurrentLinkedQueue.offer(job)
   |
   v
Consumer.poll()
   |
   v
Process job / terminal failure policy
   |
   v
release permit EXACTLY ONCE
~~~

The queue itself remains **inherently unbounded**; the bound here is a **wrapper-enforced logic bound**. It holds only if **every producer enqueue** goes through the wrapper and **every dequeue/cancel/clear/settlement path** restores permits accurately.

### 7.1. Acquire Must Happen Before Enqueue

Correct order:

1. Verify the service is accepting and perform lightweight input validation.
2. Call `tryAcquire` or `tryAcquire(timeout, unit)`.
3. No permit: **do not enqueue**; return an overload response per policy.
4. Permit acquired: enqueue. If `offer` fails/throws, **release in `finally`**.
5. After terminal processing/ACK or terminal failure handoff, **release exactly once**.

Enqueuing first and acquiring afterward breaks the quota during the wait. Constructing huge payloads **before** `acquire` still consumes RAM even when the gate rejects; when architecture allows, check admission before materializing heavy data.

### 7.2. When to Release the Permit?

- **Queue-only bound:** after a successful `poll` (the job is no longer waiting in the queue).
- **Outstanding bound:** after processing/terminal handling, covering both queued + in-flight.

The demo uses an **outstanding bound** to prove it: the consumer polls `A` and while processing `A`, `A`'s permit remains held; `C` is not admitted even though only `B` remains inside the queue. Only after the consumer finishes `A` is `C` admitted.

### 7.3. Double Release and Permit Leaks

`Semaphore.release()` does not bind a permit to a logical job. If completion, timeout, and cancellation callbacks all release for one job, the quota can **exceed the initial permit count**. If enqueue fails without releasing, permits **leak**. Use a state machine/`AtomicBoolean` so only one terminal settlement performs the release.

A job may fail during processing. Returning the permit only frees the **resource budget**; it does not retry, create durability, guarantee exactly-once, or roll back side effects. Define separate business policies.

### 7.4. Consumer Wakeup Is Additional Work

`ConcurrentLinkedQueue.poll()` never waits. When the queue transitions from empty to non-empty while consumers sleep, the wrapper needs a reliable wakeup/notification mechanism without CPU-burning busy polling or lost wakeups. Whenever there is no mandatory reason to keep CLQ, a **bounded `BlockingQueue`** is simpler and less error-prone thanks to `put/take`.

## 8. Executor Trap: Fixed Workers Do Not Mean a Bounded Waiting Queue

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

This snippet has **4 workers**, yet its default task-waiting queue is unbounded per contract. If tasks are submitted faster than workers complete them, the `Runnable/Callable` queue can accumulate huge numbers. Setting worker count alone does not prevent OOM.

A clearer alternative:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 4,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(64),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This is an illustrative snippet; applications need imports, shutdown, and `RejectedExecutionException` handling. It caps execution at 4 running workers and 64 waiting tasks in the executor queue during normal operation; it **does not bound** producer threads, RAM allocated before submission, or tasks running on other executors.

### 8.1. Why Doesn't `maximumPoolSize` Rescue an Unbounded Queue?

`ThreadPoolExecutor` enqueues tasks once `corePoolSize` is reached before spawning extra workers up to `maximumPoolSize` in standard configurations. With an unbounded work queue, the pool **never grows beyond core size** while accepting work. Raising `maximumPoolSize` does not turn the queue bounded.

### 8.2. `RejectedExecutionHandler`

| Policy | Behavior when saturated | Risk |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller must return overload explicitly |
| `CallerRunsPolicy` | Runs task on caller if executor is not shut down | Request thread blocked long; thread context may differ |
| `DiscardPolicy` | Silently drops task | Easy job loss without ACK policy |
| `DiscardOldestPolicy` | Drops oldest task and retries submit | Breaks ordering; drops pending old work |

`CallerRunsPolicy` can throttle a producer by forcing it to run the work, yet it is **not** a global hard rate limit across independent producers. Ensure tasks can safely run on caller threads.

## 9. Complete Java 21 Example: Bounded Queue and Semaphore Gate

The following program has two parts:

**Part A:** an empty `LinkedBlockingQueue()` reports `remainingCapacity() = 2147483647`; `ArrayBlockingQueue<>(2)` accepts A and B but rejects C. After polling A, it accepts C and drains B, C in FIFO order.

**Part B:** `ConcurrentLinkedQueue<String>` wrapped by `AdmittedQueue` using `Semaphore(2)`. Producer submits A and B; C is rejected immediately. Consumer polls A while holding the permit until completion; another producer waits via timed `tryAcquire`. After main lets the consumer finish A, C is admitted. B and C continue holding permits until finished. Both threads and main coordinate via `CountDownLatch`/`Future.get(timeout)`, **with no `Thread.sleep`** guessing execution schedules.

The program handles only `String`, uses no networking, and creates no external data. `AdmittedQueue` is an **accounting illustration**, not a full production dispatcher since it omits wakeup/close/retry protocols.

Create `src/main/java/demo/QueueRateControlExample.java`:

~~~java
package demo;

import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QueueRateControlExample {
    private QueueRateControlExample() {}

    private static final class AdmittedQueue {
        private final ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();
        private final Semaphore slots;
        private final int limit;

        AdmittedQueue(int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException("limit must be positive");
            }
            this.limit = limit;
            this.slots = new Semaphore(limit);
        }

        boolean trySubmit(String item) {
            Objects.requireNonNull(item);
            if (!slots.tryAcquire()) {
                return false;
            }
            boolean accepted = false;
            try {
                accepted = queue.offer(item);
                return accepted;
            } finally {
                if (!accepted) {
                    slots.release();
                }
            }
        }

        boolean submitWithin(String item, long timeout, TimeUnit unit)
                throws InterruptedException {
            Objects.requireNonNull(item);
            if (!slots.tryAcquire(timeout, unit)) {
                return false;
            }
            boolean accepted = false;
            try {
                accepted = queue.offer(item);
                return accepted;
            } finally {
                if (!accepted) {
                    slots.release();
                }
            }
        }

        Delivery poll() {
            String item = queue.poll();
            return item == null ? null : new Delivery(item, slots);
        }

        int reserved() {
            return limit - slots.availablePermits();
        }
    }

    private static final class Delivery {
        private final String item;
        private final Semaphore slots;
        private final AtomicBoolean settled = new AtomicBoolean();

        Delivery(String item, Semaphore slots) {
            this.item = item;
            this.slots = slots;
        }

        String item() {
            return item;
        }

        void finish() {
            if (!settled.compareAndSet(false, true)) {
                throw new IllegalStateException("Delivery finished twice");
            }
            slots.release();
        }
    }

    private static void awaitReady(CountDownLatch latch) throws InterruptedException {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Latch timed out");
        }
    }

    public static void main(String[] args) throws Exception {
        LinkedBlockingQueue<String> defaultLinked = new LinkedBlockingQueue<>();
        System.out.println("default-linked-max=" + defaultLinked.remainingCapacity());

        ArrayBlockingQueue<String> bounded = new ArrayBlockingQueue<>(2);
        System.out.println("bounded-first=" + bounded.offer("A"));
        System.out.println("bounded-second=" + bounded.offer("B"));
        System.out.println("bounded-third=" + bounded.offer("C"));
        System.out.println("bounded-poll=" + bounded.poll());
        System.out.println("bounded-retry=" + bounded.offer("C"));
        System.out.println("bounded-drain=" + bounded.poll() + "," + bounded.poll());

        AdmittedQueue gate = new AdmittedQueue(2);
        System.out.println("gate-first=" + gate.trySubmit("A"));
        System.out.println("gate-second=" + gate.trySubmit("B"));
        System.out.println("gate-third-immediate=" + gate.trySubmit("C"));

        CountDownLatch workerReady = new CountDownLatch(1);
        CountDownLatch producerReady = new CountDownLatch(1);
        CountDownLatch allowFinish = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<String> consumer = executor.submit(() -> {
                Delivery delivery = gate.poll();
                if (delivery == null) {
                    throw new IllegalStateException("Missing first delivery");
                }
                workerReady.countDown();
                try {
                    allowFinish.await();
                    return delivery.item();
                } finally {
                    delivery.finish();
                }
            });
            awaitReady(workerReady);
            System.out.println("reserved-while-processing=" + gate.reserved());

            Future<Boolean> producer = executor.submit(() -> {
                producerReady.countDown();
                return gate.submitWithin("C", 5, TimeUnit.SECONDS);
            });
            awaitReady(producerReady);
            System.out.println("reserved-before-finish=" + gate.reserved());
            allowFinish.countDown();
            System.out.println("worker-finished=" + consumer.get(5, TimeUnit.SECONDS));
            System.out.println("timed-producer-admitted="
                    + producer.get(5, TimeUnit.SECONDS));
            System.out.println("reserved-after-handoff=" + gate.reserved());

            Delivery second = gate.poll();
            Delivery third = gate.poll();
            if (second == null || third == null) {
                if (second != null) {
                    second.finish();
                }
                if (third != null) {
                    third.finish();
                }
                throw new IllegalStateException("Missing remaining deliveries");
            }
            try {
                System.out.println("gate-drain=" + second.item() + "," + third.item());
            } finally {
                second.finish();
                third.finish();
            }
            System.out.println("reserved-after-finish=" + gate.reserved());
            System.out.println("empty-poll=" + gate.poll());
        } finally {
            allowFinish.countDown();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                throw new IllegalStateException("Executor did not terminate");
            }
        }
        System.out.println("executor-terminated=" + executor.isTerminated());
    }
}
~~~

**Compile and run with Java 21** from the directory containing `src`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/QueueRateControlExample.java
java -cp out demo.QueueRateControlExample
~~~

**Exact verified stdout:**

~~~text
default-linked-max=2147483647
bounded-first=true
bounded-second=true
bounded-third=false
bounded-poll=A
bounded-retry=true
bounded-drain=B,C
gate-first=true
gate-second=true
gate-third-immediate=false
reserved-while-processing=2
reserved-before-finish=2
worker-finished=A
timed-producer-admitted=true
reserved-after-handoff=2
gate-drain=B,C
reserved-after-finish=0
empty-poll=null
executor-terminated=true
~~~

### 9.1. Meaning of Output

- `default-linked-max=2147483647`: nominal default capacity of an empty `LinkedBlockingQueue()`, not a heap quota.
- `bounded-first/second=true`, `bounded-third=false`: queue capacity 2 blocks the third element.
- `bounded-poll=A`, `bounded-retry=true`, `bounded-drain=B,C`: after taking A, space opens for C and FIFO is preserved.
- `gate-first/second=true`, `gate-third-immediate=false`: two permits hold A/B; C is not admitted.
- `reserved-while-processing=2`, `reserved-before-finish=2`: consumer polled A but has not finished; quota stays full even though only B remains in queue.
- `worker-finished=A` and `timed-producer-admitted=true`: waiting producer admits C once A releases its permit.
- `reserved-after-handoff=2` and `gate-drain=B,C`: B and C remain outstanding until finished.
- `reserved-after-finish=0`: zero permit leaks.
- `empty-poll=null`: queue is empty.
- `executor-terminated=true`: test-owned pool shut down cleanly.

### 9.2. Why Is It Schedule-Independent?

Main inserts A and B before submitting the consumer. The consumer polls A, signals `workerReady`, and pauses on `allowFinish.await()`. Main reads `reserved` only after the latch and **before** opening the completion gate; reserved permits are guaranteed to be 2. The producer signals `producerReady` and waits for a permit, while main still holds `allowFinish` so C cannot be admitted prematurely. Finally, main awaits both Futures before inspecting B, C, and draining.

The 5s timeout only keeps the test from hanging forever on bugs; it is not a production server deadline.

### 9.3. What Do `AtomicBoolean` and `finally` Solve?

`Delivery.finish()` uses `AtomicBoolean.compareAndSet(false, true)` to prevent double releases. Consumer A releases in `finally` when the processing scope ends, even on interrupt. **This manages only the permit**; it does not retry a failed job. At-least-once/exactly-once business behavior requires durable handoff and proper idempotency/ACKs.

## 10. Sizing Capacity Using Memory and Latency Budgets

Do not pick 100,000 or a million items just because a machine has plenty of RAM. A practical process:

1. Measure `μ` under normal load and degraded downstream scenarios.
2. Determine how long a job is allowed to wait before expiring.
3. Measure retained bytes per job, including payload, object graph, and related futures.
4. Subtract memory reserved for caches, active requests, buffers, thread stacks, and GC headroom.
5. Estimate capacity from latency and memory budgets, leaving headroom.
6. Bound concurrent workers and waiting producers.
7. Add a byte quota if job sizes vary widely.
8. Test bursts, slow consumers, retry storms, and shutdown.
9. Track tail latency rather than queue depth alone.

For instance, 5,000 jobs each retaining ~100 KiB payload already consume roughly **488 MiB** for payloads alone, before overhead. That is an illustrative estimate; use profilers/metrics in practice. Bounding **item count** does not prevent a single job from retaining hundreds of MB.

### 10.1. Producer Rate and Memory Must Also Be Bounded

Even when queue admission uses a semaphore, if producers read/parse huge request bodies **before** calling `tryAcquire`, they can still cause RAM spikes prior to rejection. Where architecture allows, check admission early and enforce max request body/byte limits to avoid materializing rejected payloads.

## 11. Metrics and Overload Alerts

| Metric | Meaning |
| --- | --- |
| `jobs.accepted` | Number of accepted jobs |
| `jobs.rejected` | Number of jobs rejected by quota |
| `admission.timeout` | Bounded admission waits that expired |
| `queue.depth` | Waiting queue items, measured appropriately for the queue type |
| `queue.oldest_age` | Age of the oldest waiting job |
| `queue.wait_duration` | p50/p95/p99 time-in-queue |
| `jobs.in_flight` | Items polled but not yet at terminal outcome |
| `jobs.completed` / `jobs.failed` | Final outcomes |
| `jobs.retries` | Load caused by retries |
| `permit.reserved` | Outstanding quota currently in use |
| `producers.waiting` | Threads/tasks waiting for admission |
| `consumer.throughput` | Actual jobs/s consumed |
| `heap.used` / `gc.pause` | Memory and GC pressure |
| `downstream.latency` | Bottleneck behind consumers |

Never place `ConcurrentLinkedQueue.size()` on a hot path. Maintain separate counters/metrics at admission and terminal settlement, noting these are still snapshots when read concurrently. `Semaphore.availablePermits()` is observational; acceptance decisions must go through `tryAcquire`.

A logical accounting model:

~~~text
accepted = completed + failed_terminal + outstanding
outstanding = queued + in_flight + reserved_but_not_enqueued
~~~

Extend this relationship when retries, duplicate messages, DLQs, or multiple queue stages exist. Never treat metrics read at different instants as an atomic transaction.

### 11.1. Depth Alone Is Not Enough

Depth = 1,000 may be harmless at 100,000/s throughput, yet catastrophic if consumers handle only 10/s. **Oldest age, backlog growth, rejection rate, tail latency, heap/GC, and downstream health** usually give much better signals.

## 12. Failures, Cancellation, Retries, and Permit Ownership

### 12.1. Enqueue Fails After Acquire

If `queue.offer(item)` throws after `acquire`, `finally` must release. Otherwise a few failure paths can exhaust permits even when the queue is empty, causing a **permit leak**.

### 12.2. Double Release When Callbacks Race

Success, timeout, and cancellation callbacks may execute concurrently. If two callbacks both call `release`, the semaphore cannot detect that a logical reservation was returned twice and the bound breaks. Use an atomic state transition or idempotent terminal settlement.

### 12.3. Consumer Exception

If a worker polls a job and fails before committing, releasing the permit frees only quota—it **does not prove the business task succeeded**. Define a policy: bounded retries, durable handoff, dead letter, failure logs, and client ACK. Never drop jobs silently when zero-loss is required.

### 12.4. `clear`/`remove` Outside the Wrapper

Calling `queue.clear()` or `remove` directly on the raw queue discards jobs without releasing permits or recording terminal outcomes, corrupting accounting. Encapsulate the queue and designate a single owner for mutations.

### 12.5. Retry Storms and Idempotency

If a client times out while its job is still waiting and retries, two identical jobs may run or commit twice without idempotency. Use job IDs, idempotency keys, exponential backoff + jitter, max attempts, and durable state for critical work.

### 12.6. Do Not Rely on `OutOfMemoryError` as a Rejection Signal

OOM is a dangerous state in which responses, logging, and cleanup become unreliable. Admission must reject **before** memory is exhausted.

## 13. Pipeline Shutdown With Bounded Queues

A typical shutdown flow:

~~~text
RUNNING
  |
  | set stopping, stop accepting new work
  v
QUIESCING
  |
  | finish/drain accepted jobs up to deadline
  v
DRAINING
  |
  | terminal failure/durable handoff/cancel if needed
  v
CLEANUP
  |
  | release reservations, shut down executor, awaitTermination
  v
TERMINATED
~~~

**Tricky race:** a producer reads `accepting == true` and gets preempted; the shutdown manager stops admission and snapshots the queue; then the producer finishes enqueuing. That job can be missed. A standalone boolean does not create an atomic handoff; use a lock/state machine/serialized coordinator protecting admission and stop together.

Never use `queue.clear()` to shut down if jobs need terminal outcomes and permits are held. When dropping items intentionally, settle each job per policy and release its quota exactly once. When crash survival is needed, an in-RAM queue is not enough—use durable storage/a broker.

### 13.1. `ExecutorService` Must Be Shut Down by Ownership

`shutdown()` stops accepting new tasks and lets accepted tasks complete; `awaitTermination(timeout)` reports whether shutdown finished in time. `shutdownNow()` attempts to stop tasks and may interrupt workers, without guaranteeing I/O or transactions rolled back. Never shut down a thread pool owned by another service. If a canceled job caused partial side effects, retries must be idempotent.

## 14. Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing a thread-safe queue and assuming memory is safe | Backlog, OOM | Bounded admission |
| Omitting capacity on `LinkedBlockingQueue` | Default `Integer.MAX_VALUE` | Pick realistic capacity |
| Assuming `newFixedThreadPool` bounds task queue | Huge `Runnable` backlog | Bounded queue or external admission |
| Checking `size` before `offer` | TOCTOU race, O(n) on CLQ | Bounded queue `offer` or `tryAcquire` |
| Checking `availablePermits` before `offer` | No reservation | Atomic `acquire` |
| Acquiring after enqueuing | Quota exceeded | Acquire before |
| Releasing at `poll` when bounding outstanding work | Outstanding exceeds quota | Release after terminal outcome |
| Double release from callbacks | Quota inflates artificially | Atomic terminal state |
| Forgetting release when `offer` fails | Permit leak | `finally` |
| Consumer exception silently drops job | Business job loss | Retry/durable/error policy |
| `queue.clear` bypassing wrapper | Permit leak and lost jobs | Single-owner API |
| Busy retry on rejection | CPU spin/retry storm | Bounded wait/backoff |
| Infinite `put` in HTTP handler | Thousands of blocked threads | Admission deadline and producer limit |
| Capping item count while ignoring payload size | Memory spike | Byte budget and max body |
| Measuring depth without measuring age | High tail latency unnoticed | Oldest age and wait percentiles |
| Fixed rate limiter when downstream slows | Queue still swells | Bound and feedback |
| Shutting down before handling accepted jobs | Lost work/permit leak | Deadline-bounded drain/terminal handling |
| Silently dropping critical jobs | Missing ACK, data loss | Explicit reject or durable handoff |

## 15. Self-Check Questions

**1.** `ConcurrentLinkedQueue` is thread-safe; why can it still OOM?  
**Answer:** The queue is unbounded and retains references to items; if arrival rate exceeds departure rate long enough, memory grows.

**2.** What is the default capacity of `new LinkedBlockingQueue<>()`?  
**Answer:** `Integer.MAX_VALUE`, not a sensible heap quota.

**3.** `ArrayBlockingQueue<>(2)` holds A and B; what does `offer(C)` do?  
**Answer:** Returns `false` immediately if no concurrent consumer removes an item.

**4.** What does `put(C)` do when a bounded queue is full?  
**Answer:** Blocks waiting for space or interruption; does not time out automatically.

**5.** What does `offer(C, 100, TimeUnit.MILLISECONDS)` do when full?  
**Answer:** Waits up to the deadline, returning `false` on timeout; can be interrupted.

**6.** Does checking `queue.size() < limit` then calling `offer` enforce a hard bound?  
**Answer:** No. Two producers can race; CLQ `size` is also O(n) and may be inaccurate.

**7.** If producers submit 150/s and consumers finish 100/s for 60s, what happens to the backlog?  
**Answer:** Grows by roughly 3,000 jobs ignoring variance, rejections, and other factors.

**8.** How does a `Semaphore` help?  
**Answer:** `tryAcquire` makes an atomic reservation before enqueuing; once quota is exhausted, new jobs are rejected.

**9.** A consumer polls a job but has not finished processing; when should the permit be released?  
**Answer:** For an outstanding bound, only after terminal handling; a queue-only bound may release after `poll`.

**10.** What if `offer` throws after `acquire`?  
**Answer:** Release the permit in `finally`.

**11.** What if both success and timeout callbacks release?  
**Answer:** Double release corrupts the quota; use `AtomicBoolean`/CAS or a state machine.

**12.** Does `newFixedThreadPool(4)` have a bounded waiting queue?  
**Answer:** No. Worker count is fixed, but the default queue is unbounded.

**13.** Does a large `maximumPoolSize` always save an unbounded work queue?  
**Answer:** No; the pool may queue tasks after core size without spawning extra workers.

**14.** Is `CallerRunsPolicy` always a good solution?  
**Answer:** No; it blocks the caller thread and can violate deadlines or thread-context assumptions.

**15.** Does `ConcurrentLinkedQueue.poll()` wait when empty?  
**Answer:** No, it returns `null`; a separate wakeup mechanism or `BlockingQueue` is needed.

**16.** Does a bounded queue by itself guarantee zero OOM?  
**Answer:** No. Individual jobs may be huge, plus threads, in-flight jobs, caches, and buffers use memory.

**17.** Is a 100/s rate limit enough if the DB degrades to 10/s?  
**Answer:** No, backlog still builds whenever admission exceeds service rate.

**18.** When a producer is rejected, is busy-spin retrying helpful?  
**Answer:** No. It causes CPU load and retry storms; use backoff/deadlines.

**19.** Why must you never clear a raw queue when using semaphore reservations?  
**Answer:** Jobs are lost and permit accounting drifts; settle each job explicitly.

**20.** Does releasing a permit prove the job committed successfully?  
**Answer:** No, it is only accounting; ACKs, retries/durability, and idempotency are business responsibilities.

**21.** Does an in-RAM queue recover accepted jobs after a crash?  
**Answer:** No. Use a durable broker/DB when recovery is required.

**22.** Which metrics should be tracked besides depth?  
**Answer:** Oldest age, p95/p99 wait, throughput, rejections, in-flight, heap/GC, and downstream latency.

## 16. Implementation Checklist

- [ ] Verify whether the queue is bounded or unbounded from its actual constructor.
- [ ] Never equate thread-safe with bounded resource usage.
- [ ] Measure arrival rate, service rate, backlog growth, and time-in-queue.
- [ ] Choose capacity based on memory/latency budgets and degraded throughput.
- [ ] Prefer `ArrayBlockingQueue`/`LinkedBlockingQueue(capacity)` when appropriate.
- [ ] If CLQ is required, route every producer through `Semaphore.tryAcquire`.
- [ ] Acquire before enqueuing; release on enqueue failure.
- [ ] Distinguish queued-only bounds from queued+in-flight bounds.
- [ ] Ensure every accepted job reaches a terminal outcome releasing its permit exactly once.
- [ ] Never bypass the queue wrapper with `clear`/`remove`/raw enqueue.
- [ ] Never use `size()+offer` or `availablePermits()+offer` as a gate.
- [ ] Use timed admission/reject/backoff instead of infinite busy retries.
- [ ] Never park unbounded request threads inside `put`.
- [ ] Cap payload bytes and active producers/workers.
- [ ] For executors, use a bounded work queue or external admission control.
- [ ] Define clear rejection policies; never silently drop critical jobs.
- [ ] Implement idempotency and bounded retries when clients time out.
- [ ] Add durability and quotas if jobs must survive crashes.
- [ ] Track metrics including oldest age, rejections, throughput, tail latency, and RAM/GC.
- [ ] Shutdown stops admitting first, then drains/handles terminal states up to a deadline.
- [ ] Test full/empty/racing producers, timeouts, double finish, consumer failure, stop races, and crashes.
- [ ] Use only current Java concurrency APIs, avoiding legacy guidance.

## 17. Official Java SE 21 Documentation

- [ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): unbounded FIFO, nonblocking, O(n) `size` not guaranteed accurate under concurrent mutation.
- [LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): default capacity `Integer.MAX_VALUE`, bounded constructor, `offer`/`put`.
- [ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): fixed-capacity FIFO buffer, fairness, `offer`/`put`/`take`.
- [BlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html): operations and timeout/interruption contracts.
- [Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permits, `tryAcquire`, and `release`.
- [ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queueing, worker limits, rejection policies.
- [Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): fixed thread pools.
- [ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown` and `awaitTermination`.
- [LinkedTransferQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): unbounded transfer queue.
- [PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): logically unbounded priority queue.
- [AtomicBoolean](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): atomic terminal settlement.
- [CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html): testing state transitions without sleep.

**Conclusion:** an unbounded queue can be very fast and thread-safe under light load, yet **does not automatically prevent backlog growth, memory growth, or tail latency**. Use a bounded queue with an admission policy or gate an obligatorily unbounded queue with a `Semaphore`. Bounds must be paired with handling for failures, timeouts, retries, and shutdown, exact permit accounting, and measurements of queue age and throughput. The goal is not accepting every job, but keeping the system **stable, resource-bounded, and reporting meaningful overload** on modern JDKs.