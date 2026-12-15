# Backpressure and Choosing a Finite Capacity

## 1. Problem: submission rate exceeds processing rate

A double-ended queue helps decouple work creation from work processing. Decoupling, however, does not mean the processor becomes faster. If 200 jobs arrive per second while only 100 finish per second, the backlog grows by roughly 100 jobs per second over that interval.

Buffering more jobs in memory only delays the moment the system must decide: keep waiting, reject, slow down input, or offload work elsewhere. Ignoring this decision can drive latency very high long before memory runs out.

**Backpressure** is how pressure from a slow processor propagates back to the submitter, forcing the input side to slow down or handle non-admission. In a pipeline using `BlockingDeque`, finite capacity defines the boundary; how the application reacts upon hitting that boundary determines the throttling policy.

```text
producer -> [bounded deque] -> processor
   ^              |
   |          when full
   +--- wait / unaccepted / slow down
```

Bounding the queue is a resource-management tool. It does not magically create extra processing capacity, guarantee every job is accepted, or turn the entire system into a demand-driven protocol like Reactive Streams.

## 2. What does LinkedBlockingDeque capacity bound?

`LinkedBlockingDeque` lets you specify a fixed positive capacity. If no capacity is passed, the default limit is `Integer.MAX_VALUE`; that is not a practical memory budget dedicated to your application. Nodes are allocated as elements are added. [LinkedBlockingDeque documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html)

```java
// Illustrative declaration; import types from java.util.concurrent.
BlockingDeque<Job> queue = new LinkedBlockingDeque<>(128);
```

`Job` is an application-defined work type. The number 128 means at most 128 elements inside the deque, counted across both ends combined. There are not 128 separate slots for the head and 128 for the tail.

Three scopes must be distinguished:

| Scope | Example | Directly bounded by deque capacity? |
| --- | --- | --- |
| Work sitting in the deque | 128 elements waiting to be taken | Yes, by element count |
| Work already taken and being processed | 8 threads calling another service | No |
| Work held outside | Many blocked producer threads, network buffers, another executor's queue | No |

As soon as the processor takes an element, the deque can accept another element, even though the job just taken is still running. If you want to limit the total number of accepted-but-unfinished jobs, you need a separate tracking/limiting mechanism, such as permits held from admission through completion. Do not use `queue.size()` as a proxy for all existing work.

Capacity is also an **element count**, not bytes. A job holding a 10 MiB array and a job holding only an identifier each take one slot, yet their memory impact differs dramatically.

## 3. Choose how to react when full before picking a number

Insertion methods have different contracts:

| Tail insertion method | If full | When appropriate? |
| --- | --- | --- |
| `putLast(job)` | Waits for free space; interruptible | Producer is allowed to wait and has a stop/cancel mechanism |
| `offerLast(job)` | Returns `false` | Need an immediate decision on whether work is admitted |
| `offerLast(job, timeout, unit)` | Bounded wait; returns `false` if not added | Only a slice of time may be spent on the admission step |
| `addLast(job)` | Throws `IllegalStateException` | Fullness is treated as a contract violation the caller must handle |

Head methods have corresponding names `putFirst`, `offerFirst`, `addFirst` and share the same capacity. The `put` and timed `offer` variants declare `InterruptedException`. [BlockingDeque operation forms](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html)

A bounded deque paired with `putLast` directly slows down the producer. With `offerLast`, the caller must react to `false`; ignoring the return value silently drops work. If the caller dumps every rejected job into an unbounded list, the pressure is merely moved somewhere else.

Illustrative snippet at a job-admission boundary:

```java
// queue, job, and reject are application-provided components.
boolean accepted = queue.offerLast(job, 50, TimeUnit.MILLISECONDS);
if (!accepted) {
    reject(job); // Explicitly report non-admission; do not report success.
}
```

The 50 ms timeout here covers the step of inserting into the deque. It is not a completion deadline for the job. If the request also involves reading data, calling services, and awaiting results, all those steps must fit inside the overall time budget managed by the application.

## 4. Runnable demonstration: producer waits until space opens

The program below uses a capacity-2 deque. The main thread fills both slots and starts a producer trying to add a third job. Before the main thread takes an element, the producer cannot confirm completion of the add.

Save as `BoundedDequeDemo.java`, using Java 17+ with no external libraries:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BoundedDequeDemo {
    public static void main(String[] args) throws Exception {
        BlockingDeque<String> queue = new LinkedBlockingDeque<>(2);
        queue.putLast("job-1");
        queue.putLast("job-2");
        System.out.println("slots=" + queue.remainingCapacity());
        System.out.println("offer=" + queue.offerLast("rejected"));

        CountDownLatch entering = new CountDownLatch(1);
        CompletableFuture<Void> added = new CompletableFuture<>();
        Thread producer = new Thread(() -> {
            entering.countDown();
            try {
                queue.putLast("job-3");
                added.complete(null);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                added.completeExceptionally(e);
            }
        }, "producer");

        producer.start();
        try {
            entering.await();
            try {
                added.get(100, TimeUnit.MILLISECONDS);
                throw new AssertionError("The queue has no free slot");
            } catch (TimeoutException expected) {
                System.out.println("producer-not-finished");
            }

            System.out.println("taken=" + queue.takeFirst());
            added.get(5, TimeUnit.SECONDS);
            System.out.println("producer-finished");
            System.out.println("queue=" + queue);
            System.out.println("size=" + queue.size());
        } finally {
            producer.interrupt();
            producer.join();
        }
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 BoundedDequeDemo.java
java BoundedDequeDemo
```

Output:

```text
slots=0
offer=false
producer-not-finished
taken=job-1
producer-finished
queue=[job-2, job-3]
size=2
```

`offer=false` proves the non-waiting insertion attempt did not admit `rejected`; that element never appears in the deque. The producer next uses `putLast`, retaining its intent to insert `job-3` and waiting.

`entering` only signals that the producer thread has started moving toward the add operation, not that it is in a specific thread state at a sampled instant. What the program checks is that no completion confirmation occurred while both slots remained occupied. `CompletableFuture.get` timing out does not cancel `putLast`; after `job-1` is taken, that same operation completes.

Every output line is printed by the main thread. The successful `added.get` happens before inspecting the deque contents, and no thread mutates the deque afterward, so the final list order is deterministic. The 100 ms interval is solely an observation window, not an accurate measure of wait duration or performance.

## 5. Estimating capacity from memory, latency, and load bursts

No single number like 128, 1,000, or 10,000 fits every system. Start from measurable constraints and state your assumptions clearly. The calculations below are simple planning models, not latency guarantees in production.

### 5.1. Memory constraint

Let `M` be the memory budget allocated for queued work, and `S` be the estimated retained cost per element:

```text
C_memory <= floor(M / S)
```

`S` must include the data kept alive by references inside the deque, not merely the size of a single reference. Beyond job data, there is also the linked node and object overhead. When job sizes vary widely, bound individual job sizes or track total bytes; a raw element count limit alone is insufficient.

For instance, if you allocate 4 MiB and estimate each job retains 16 KiB of data, division yields 256 jobs **before** accounting for structural overhead and headroom. Do not treat 256 as a guaranteed-safe configuration without measuring; worker thread memory, in-flight data, and the rest of the JVM need their own budgets too.

### 5.2. Wait-time constraint

Suppose the overall processor sustains 100 jobs/second, jobs have relatively uniform processing times, and they are taken FIFO. If roughly 0.2 seconds spent waiting in the queue is acceptable, a rough estimate is:

```text
waiting items ≈ total processing rate × allowed wait time
              ≈ 100 × 0.2
              ≈ 20 jobs
```

This is only a steady-state estimate. It does not guarantee p95/p99, excludes the job's own processing time, and does not fully capture the impact of very slow jobs, stalled downstream services, or uneven service-time distributions. If a downstream service stops responding, even a very short queue can wait a long time.

Excessive capacity can retain many jobs that no longer have any chance of finishing before the caller's deadline. Increasing capacity does not necessarily improve user experience; sometimes it merely turns early rejections into late timeouts.

### 5.3. Burst constraint

For a relatively steady burst interval, added backlog is estimated as:

```text
added backlog ≈ max(0, arrival rate - processing rate) × burst duration
```

If 200 jobs/second arrive for 5 seconds while processing reaches only 100 jobs/second, added backlog is about 500 jobs. This assumes no pre-existing backlog and sustained processing throughput throughout.

In this example, absorbing the entire burst requires a buffer of about 500 elements, whereas the latency model gave around 20, and the memory model allowed at most 256 before headroom. All three requirements cannot be satisfied simultaneously. You cannot resolve the conflict with a single capacity value alone.

You must make a business-meaningful change: shed/limit admitted load, scale processing capacity if the bottleneck permits, accept longer wait times, coalesce equivalent updates, or move to durable storage if jobs truly must be retained. Durable storage still has its own limits and overload policies.

### 5.4. Check sustained load as well

A finite buffer absorbs short-term mismatches. If average accepted arrival rate stays above completion capacity over the long run, any finite capacity eventually fills up. Even when the two averages are close, variance can still produce large wait times; you need capacity headroom rather than comparing only two averages.

A sensible starting estimate picks a capacity within both the memory budget and wait budget, then load-tests to verify the assumptions. Any need to absorb bursts larger than that limit should be handled via admission policy, not hidden by growing the queue.

## 6. What should the system do when unable to admit?

Policy depends on the value of the work and the contract with the caller:

- **Bounded wait:** the producer is allowed to slow down, but after a budget must report non-admission. Suitable when time budget remains.
- **Explicit rejection:** return a status the caller understands as "job was not accepted." Never acknowledge success first and drop silently later.
- **Coalesce or replace:** use only when multiple jobs represent the same state and business logic allows skipping intermediate states. Never apply indiscriminately to transactions or events that must each be processed once.
- **Durable persistence:** decouple job retention from process memory, accompanied by acknowledgment, retry, and storage capacity rules.

Retries must bound attempts, total duration, and rate. If every caller retries immediately when the deque is full, retry traffic compounds new incoming load. A `while (!queue.offerLast(job)) {}` loop is not load shedding: it keeps consuming resources while no space exists.

Distinguish "inserted into the deque" from "processed successfully." A `true` return from `offerLast` only confirms the first step. If the process stops after admitting an item to memory, `BlockingDeque` by itself does not guarantee job recovery.

## 7. Pitfalls specific to double-ended queues

### Free space is not reserved by a prior check

Do not write an admission rule like the following and treat it as atomic:

```java
// Illustrative incorrect check when multiple producers exist.
if (queue.remainingCapacity() > 0) {
    queue.addLast(job);
}
```

Another producer can consume the free slot after the check. The direct way to decide is to call `offerLast` and act on the result of the insertion itself. `size()` and `remainingCapacity()` are useful for observation, not reservations for the next call.

### Re-inserting at the front can starve other work

`putFirst` does not have a separate capacity pool for priority or retry jobs. When the deque is full, front insertion faces the same bound. Continuously pushing retried items to the front can also make older items at the back wait indefinitely.

In particular, if every worker thread tries to `putFirst` failed jobs back into a full deque, no thread may remain to take items and free space. Retry policies must avoid turning all consumers into blocked producers.

### Do not assume deque capacity is the executor bound

If you pass a `LinkedBlockingDeque` to a `ThreadPoolExecutor`, having a structure that supports `put` does not make `execute` wait via `put`. The executor has its own thread-creation, queueing, and rejection rules; once thread count and queue limits are reached, tasks can be rejected. Read both executor configuration and rejection policy. [ThreadPoolExecutor queueing rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)

### Do not block the only path that can make progress

Never let a producer hold a lock needed by the processor and then wait in `putLast`. Similarly, if producer and processor share a single execution thread, a blocked producer can prevent the processor from ever running to free space.

For event loops or fast-response ingress threads, waiting indefinitely can also stall many unrelated requests. Choose `offer`/timeouts or a different ingestion boundary suited to the application's execution model.

### Bounded queue does not mean bounded blocked threads

Each blocked producer thread can still retain jobs and associated payloads outside the deque. Allowing an unbounded number of producers to wait concurrently can grow memory usage even when `size()` stays within capacity. You must also bound input concurrency and upstream buffers before the deque.

## 8. What to measure to tune configuration?

Do not increase capacity just because you saw the deque full once. Observe over time:

| Metric to measure | Question it helps answer |
| --- | --- |
| Occupancy and continuous time near full | Is this a short burst or sustained overload? |
| Arrival, admission, completion, and retry rates | Where is work piling up, and are retries amplifying load? |
| Count of `offer` returning `false`, count of timeouts | How much work is the rejection policy affecting? |
| Producer wait time and time spent in deque | Where is pressure propagating, and is latency exceeding budget? |
| In-flight work and downstream resources | Is the bottleneck actually the worker thread count? |
| Retained memory, job size, GC time | Is the element limit actually keeping memory within budget? |

Measure time spent in the deque using admission timestamp and processing-start timestamp. Choose the start point carefully: if you record the timestamp before a potentially blocking `put`, the measurement will include insertion wait time rather than only residence time inside the deque.

Load tests should cover at least three scenarios: normal load, short burst, and slow/stalled processor. Also test system shutdown: can waiting producers exit, how is admitted work managed, and are statuses reported accurately to callers?

## 9. Decision exercise

A system steadily processes 50 jobs/second. Each job retains roughly 8 KiB of data. The queued-data memory budget is 1 MiB, and the estimated wait budget is 0.1 seconds. An input burst of 100 jobs/second lasts 2 seconds.

1. What is the data-based limit before structural overhead? `1,024 KiB / 8 KiB = 128` elements.
2. What is the wait-budget estimate? `50 × 0.1 = 5` elements, under the stated steady-state assumptions.
3. How much backlog accumulates during the burst? `(100 - 50) × 2 = 100` elements.
4. Does choosing a capacity of 100 satisfy all three constraints by itself? No: it violates the rough 5-element wait budget, even though it stays below the data limit before headroom.
5. If keeping the short wait target, what must the application do? Make bounded admission decisions and report non-admission, or change capacity/business policy; do not merely enlarge the deque.

The key design takeaway is pairing **a justified capacity** with **an explicit overload policy**, then verifying both with real measurements.
