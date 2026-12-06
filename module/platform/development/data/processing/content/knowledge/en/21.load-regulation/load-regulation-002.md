# Bounded Queues and Full-Queue Policies

In a **DATA_PROCESSING** pipeline, data sources can produce records faster than downstream stages can normalize, filter, transform, join, group, aggregate, or write results. If every record is accepted into memory unconditionally, queues grow, latency climbs, the JVM spends excessive time in GC, and `OutOfMemoryError` can occur. An initial speed mismatch can then escalate into **data loss, duplicate processing, or corrupted checkpoints** after a restart.

A **bounded queue** sets a maximum capacity for pending work items. However, capacity alone does not decide what happens once the queue is **full**. A system may block the producer, wait with a timeout, reject intake, slow down upstream, spill to durable storage, coalesce older updates, or shed non-essential data — each choice carries **different business consequences**.

This lesson in the **Load Regulation** chapter explains how to design queues, choose full-queue policies, control ingress flow, and preserve processing correctness using **Java Collections, Java 17, and the Stream API** across **batch, micro-batch, streaming, and distributed environments**. The focus is upholding contracts for records, ordering, state, time windows, failures, replay, backpressure, and checkpoints — not merely preventing the application from running out of RAM.

## 1. A Queue Is the Boundary Between Two Speeds

A pipeline can be viewed as follows:

~~~mermaid
flowchart LR
    A[Source / producer] --> B[Validate and admission]
    B --> C[Bounded queue]
    C --> D[Workers: transform / join / aggregate]
    D --> E[Sink / database]
    C -- full --> F{Policy}
    F --> G[Wait / slow down source]
    F --> H[Reject with signal]
    F --> I[Spill / durable backlog]
    F --> J[Coalesce / drop per contract]
~~~

A queue acts as a buffer between **arrival rate** and **service rate**. Suppose:

- The producer feeds an average of `1,200 records/second`.
- Workers and the sink together sustainably complete at most `1,000 records/second`.
- The queue holds at most `5,000 records`.

If rates remain steady and the queue starts empty, growth is approximately:

~~~text
backlogGrowth = arrivalRate - sustainableServiceRate
              = 1,200 - 1,000
              = 200 records/second

timeUntilFull ≈ queueCapacity / backlogGrowth
              = 5,000 / 200
              = 25 seconds
~~~

This is a **constant-rate estimate**, not an SLA. In practice, record sizes vary, processing latency fluctuates, sinks may stall intermittently, and multiple workers contend for resources. If the source continuously outpaces end-to-end capacity over long periods, **no finite queue size can fix the imbalance on its own**.

**Right goal:** let the pipeline absorb **short load spikes** within a resource budget while providing a transparent response during sustained overload.

## 2. Distinguishing Bounded Queue, Backpressure, and Load Shedding

These three concepts are related but not identical.

| Concept | Question Answered | Example |
|---|---|---|
| **Bounded queue** | How many pending work items may be held? | Hold at most 2,000 events |
| **Backpressure** | How do we tell the data producer to slow down or stop? | Grant no extra demand; pause polling; blocking offer |
| **Load shedding** | Which data may be **skipped** when capacity is insufficient? | Drop non-mandatory telemetry samples per policy |
| **Admission control** | Should a work item be accepted in the first place? | Reject new requests with a retry signal |
| **Rate limiting** | How is the input rate capped? | Token bucket at 800 requests/second |
| **Bulkhead / concurrency limit** | How many tasks run simultaneously? | At most 16 concurrent lookups |
| **Durable buffering** | Do accepted items survive a crash? | Durable log/queue with retention |

A queue with capacity = 2,000 prevents holding 10 million elements **inside that queue**, yet does not create backpressure if the producer keeps spawning thousands of `CompletableFuture`s elsewhere. Likewise, a bounded queue on the consumer **does not bound** HTTP client buffers, broker fetch caches, retry queues, staging results, or output buffers.

### Bounded Where?

A pipeline can accumulate backlog at multiple points:

~~~text
Broker/log
  -> network fetch buffer
  -> decode/parse queue
  -> transform executor queue
  -> async lookup in-flight
  -> join/window state
  -> sink write queue
  -> retry/DLQ backlog
~~~

Bounding one queue while leaving other layers unbounded merely **relocates the memory problem** elsewhere. You must account for all records/bytes that are **waiting**, **in-flight**, **retrying**, and **committed**.

## 3. A Full Queue Is an Expected Condition, Not a Rare Exception

Even when average consumer capacity exceeds producer speed, a brief spike can still fill a queue.

For instance, workers normally process 1,000 events/s, but the sink pauses for 10 seconds during failover while the producer continues sending 800 events/s. With no outputs completing, the backlog grows by roughly 8,000 events. A 5,000-slot queue cannot hold the entire spike.

Define the **full-queue policy** before implementation:

1. How long can the producer **wait**?
2. Must a response be returned immediately to upstream?
3. Can the source **replay** unadmitted data?
4. Can records be **dropped or coalesced** without violating the contract?
5. Upon rejection, does upstream receive a signal that is **clear and informative enough to retry**?
6. When handling errors, does it block other records or keys?
7. When queue space frees up again, is the consumer safe to resume from a checkpoint?

A policy is **part of data correctness**, not merely JVM tuning.

## 4. Queue Size by Element Count Is Not a Memory Limit in Bytes

Java's `ArrayBlockingQueue<>(1000)` specifies the maximum number of **element references** in the queue. It does **not** guarantee every element uses the same amount of RAM.

For example:

- 1,000 small messages, ~200 bytes payload each: ~200 KB raw data.
- 1,000 large messages, ~1 MiB payload each: ~1 GiB raw data.
- DTOs holding Strings, Lists, JSON trees, references to original objects, and metadata can make actual heap usage exceed raw payload size.
- A single element could hold a Map with millions of entries; `size()==1` does not mean low memory usage.

Estimation model:

~~~text
queueMemory ≈ sum(retainedBytes(element_i))
              + queueStructureOverhead

processMemory ≈ queueMemory
                + inFlightWorkingSet
                + keyedState
                + readWriteBuffers
                + runtimeAndGCMargin
~~~

If payload sizes vary widely, enforce **both record count and byte limits**. For instance, use a byte budget with semaphores/weighted permits or a coordinator tracking memory footprint; define rules for when a single record **exceeds the entire budget**.

### Do Not Retain Raw Payloads Unnecessarily

After validation/normalization, store a compact DTO in the queue instead of keeping the whole JSON tree, file attachment, or network buffer reference. However, do not discard original fields needed for audit or correction before safely persisting them elsewhere.

A bounded queue reduces memory pressure only when the data kept in the queue and **all related references** have clear lifecycles.

## 5. Sizing Queue Capacity: Spikes, Latency, and Durability

Let:

- `λ`: arrival rate **admitted** into the system (records/s).
- `μ`: rate of processing **successfully to contractual completion** (records/s).
- `B`: queue length, excluding in-flight items if reported separately.
- `C`: maximum capacity.
- `T`: duration of a load spike or sink outage.

With nearly constant rates and `λ > μ`, the backlog grows by roughly `(λ-μ)T` until reaching capacity. To absorb a spike of duration `T`, consider:

~~~text
requiredFreeSlots ≳ max(0, λ - μ) × T + safetyMargin
~~~

This is a **rough estimate**. Account for peaks/bursts, size distribution, retries, latency, and actual throughput. If the queue already holds records initially, use **remaining free capacity**, not total `C`.

### Little's Law

In a **steady-state system**, given clearly defined boundaries and matching assumptions:

~~~text
L = λ × W
~~~

where `L` is the average number of work items **within the measured boundary**, `λ` is steady completion throughput, and `W` is the average time a work item stays within that boundary.

For example, steady throughput of 800 records/s with an average **queue wait time** of 0.2 seconds yields an average queue length of roughly 160 records. If `W` includes in-flight processing, `L` must also include in-flight items, not just the queue.

**Do not mechanically apply Little's Law to a queue growing endlessly from overload.** When input exceeds capacity over long periods, the system is not in a steady state suitable for inferring queue size from average wait times.

### Capacity Does Not Guarantee Latency

A huge queue may prevent requests from **being rejected immediately**, yet force them to wait minutes or hours. If the business requires a 2-second response, letting messages wait 10 minutes before processing still violates the SLA. Bound **queue wait time / deadline** alongside capacity.

## 6. Policies When the Queue Is Full

| Policy | How It Works | Best Suited When | Risks / Caveats |
|---|---|---|---|
| **Unbounded block** | Producer waits until space frees up | Source can be paused safely | Deadlock, holding connections/threads indefinitely |
| **Timed block** | Wait up to a configured duration | Short bursts are acceptable to absorb | Must still decide reject/retry upon timeout |
| **Reject / fail fast** | Reject immediately and return signal | Upstream retry/durable log, tight deadlines | Data loss if upstream treats rejection as ACK |
| **Retry later / pause** | Stop fetching or do not ACK source | Broker/stream supports replay | External backlog grows; retention must suffice |
| **Caller-runs** | Submitting thread executes the task itself | Slowing down upstream is viable | Unsafe for some threads; executor shutdown may drop tasks |
| **Drop newest** | Discard incoming item | Best-effort telemetry under agreement | Event loss, skewed counts/windows if completeness required |
| **Drop oldest** | Evict oldest queued item for new one | Display state needing latest only | Breaks order, loses deltas or unACKed tasks |
| **Coalesce by key** | Merge/replace queued items with same key | Latest-value full-state snapshots | Invalid for deltas/events needing full retention |
| **Sampling** | Keep a subset per policy | Observability/analytics tolerating margin of error | Results are no longer exact; requires sampling metadata |
| **Spill / durable queue** | Write pending work to disk/log | Zero loss desired with sufficient storage | I/O, retention, commit, and replay complexity |
| **Priority shedding** | Protect critical traffic, shed lower priority | Multiple clear SLA tiers | Starvation, fairness, and auditing dropped items |

**There is no universal “best” policy.** For accounting, payments, or state-mutating DELETEs, **silent message drops are generally unacceptable**. For sampled telemetry powering approximate charts, sampling or dropping may be valid if rates and interpretation rules are documented.

### Decision Matrix by Data Contract

| Data Type | Typically Preferred Policy | Conditions |
|---|---|---|
| Append-only payments / audit | Never ACK before commit; pause/retry/durable backlog | Stable event IDs, retention, and idempotent sink |
| Device state UPSERT | Coalesce latest by key **only if** intermediate transitions aren't needed | Reliable version/sequence, no hidden deltas |
| Critical alerting systems | Reject upstream with retry or durable handoff | Clear deadlines, priority ordering, and ownership |
| Non-critical debug logs | Drop/sample with metrics | Not used for completeness auditing |
| Synchronous API with SLA | Admission timeout / fail fast | Client has retry/circuit breaker, no fake ACKs |
| Re-runnable batch jobs | Pause scheduler, bound chunks/in-flight | Immutable input snapshot, idempotent retries |

## 7. Unbounded Blocking, Timed Waiting, and Immediate Rejection in Java

Java's `BlockingQueue` provides APIs with distinct semantics:

| Method | When Queue Is Full | When Space Available | Notes |
|---|---|---|---|
| `add(e)` | Throws `IllegalStateException` | Inserts element | Do not use as backpressure mechanism |
| `offer(e)` | Returns `false` immediately | Inserts, returns `true` | Suitable for fail-fast |
| `put(e)` | Blocks until space available or interrupted | Inserts element | Can block indefinitely |
| `offer(e, timeout, unit)` | Waits up to deadline, then returns `false` | Inserts, returns `true` | Can throw `InterruptedException` |
| `take()` | Waits if empty | Removes element | Needs shutdown/cancellation policy |
| `poll()` | Returns `null` when empty | Removes element | Does not distinguish temporarily empty from EOF |
| `poll(timeout, unit)` | Waits up to deadline, returns `null` on expiry | Removes element | Useful for consumer loops checking termination signals |

On `ArrayBlockingQueue`, size is fixed at construction and never grows automatically. A blocked `put` can stall a producer thread, HTTP request, or transaction for too long. `offer(timeout)` lets you cap the wait, but **you must handle `false`** instead of acting as if the event was accepted.

### Brief Semantics Example

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);

System.out.println(queue.offer("E1"));                  // true
System.out.println(queue.offer("E2"));                  // false
System.out.println(queue.offer("E2", 10, TimeUnit.MILLISECONDS));
                                                       // false if E1 was not taken
System.out.println(queue.take());                       // E1
System.out.println(queue.offer("E2"));                  // true
~~~

This snippet **belongs inside a method declaring `throws InterruptedException` or catching exceptions**; the 10 ms duration is illustrative, not a recommended production configuration. In real runs, another consumer thread could take an element between two `offer` calls, so outcomes depend on concurrent state.

## 8. Blocking Does Not Always Create Useful Backpressure

If a producer runs on a dedicated thread whose sole job is reading data and can safely pause, `put` can be simple. However, blocking can be dangerous when the producer holds a resource the consumer needs:

~~~text
Thread A holds lock L
  -> calls queue.put(...) on a full queue
  -> waits for consumer to free a slot

Thread B (consumer)
  -> needs lock L to process record
  -> waits for A to release L

Result: deadlock
~~~

Similarly, if the producer is a callback on a single-threaded event loop, `put` can block the very event loop needed to complete downstream I/O and progress. If the producer is a worker in an already saturated thread pool, tasks needed to drain the queue might have no available threads.

**Rule:** do not call `put` on a thread or while holding a lock upon which consumers, broker heartbeats, checkpoints, or completion callbacks depend to make progress.

### Deadlines and Interruption

When using `offer(timeout)`:

- Choose a timeout matching the **remaining deadline** of the request, not just a fixed per-attempt timeout;
- Distinguish `false` from a full timeout versus `InterruptedException` from cancellation/shutdown;
- When catching an interrupt, generally **restore the interrupt flag** via `Thread.currentThread().interrupt()` before exiting or propagating, if not rethrowing;
- On timeout, do not retry enqueueing infinitely without backoff/budget;
- Return a clear signal upstream: `RETRY_LATER`, `THROTTLED`, or the appropriate response status.

Never turn a `false` return into “processed successfully” just to hide error rates.

## 9. Reject: Refusal Must Leave a Trail and Respect the ACK Contract

A **fail-fast** policy fits well when there is an upstream **durable source**:

~~~text
Broker record E100
     |
     v
Consumer tries enqueue -> FULL
     |
     +--> DO NOT ACK / DO NOT commit position past E100
                |
                v
          Pause / retry later
~~~

If the queue rejects E100 yet the consumer **already committed the next offset** past E100, the record may be **lost from the stream** after a restart.

### Distinct Rejection Scenarios

- **Before accepting responsibility:** API returns an overload signal; client retries or handles per contract.
- **Written to broker, not yet enqueued to worker:** broker retains data until consumer reads again; position uncommitted.
- **Source ACKed, placed in RAM queue:** if a crash wipes RAM, data can be lost unless another durable ownership mechanism exists.
- **Written to durable staging:** ACK may be contractually safe if staging committed and a recovery continuation flow exists.
- **Processed/written to sink, checkpoint not yet advanced:** replay may duplicate; sink must be idempotent.

Thus **admitted-to-memory does not equal durable-accepted**. Define the exact point where the system assumes responsibility for not losing records.

### Retry Storms

When a queue is full, all clients retrying immediately can surge the request rate further and keep the queue congested. You need:

- Retries with backoff and jitter;
- Attempt caps and deadlines;
- `Retry-After` signals where supported by the protocol;
- Circuit breakers or upstream rate limits;
- Bounded and monitored retry queues;
- Idempotency keys so retries do not create duplicate business work.

**Never create an unbounded retry queue just to “solve” a bounded primary queue.**

## 10. When Is Dropping or Coalescing Allowed?

### Drop Newest

A new event is discarded if the queue is full. This policy fits data that **does not require completeness**, such as debug samples following a sampling rule. For event-based revenue, drop-newest lowers sums/counts, and you may not even know which records were lost without an audit trail.

### Drop Oldest

When the queue is full, remove/discard the oldest queued item to make room for the newest. This can make sense when the queue holds **latest display state snapshots** and earlier snapshots are obsolete. However, if items are deltas `+10`, `-3`, `+7` or lifecycle events `CREATED→PAID→REFUNDED`, deleting older items corrupts state validity.

### Coalesce by Entity Key

Example messages:

~~~text
key=D-7, version=10, temperature=20
key=D-7, version=11, temperature=21
key=D-7, version=12, temperature=22
~~~

If downstream **needs only the latest measurement state** and version=12 carries a **full snapshot**, pending v10/v11 items can be replaced by v12, provided policy permits losing intermediate history. If downstream counts threshold breaches or total fluctuation, **do not** coalesce like this.

Ensure that:

1. Newer updates carry **reliable ordering/versions**.
2. Coalescing stays **scoped to the exact key** of the tenant/entity.
3. In-flight and queued items coordinate so versions never regress.
4. Superseded records are counted in metrics/lineage.
5. Coalescing does not drop DELETEs, tombstones, or required control events.
6. For deltas, merge only if the merge operation is proven associative and commutative.

### Sampling Differs From “Counting Everything Faster”

If sampling 10% of telemetry data, reports must state the sampling rate/weight and statistical bounds; a sample count **does not automatically equal** the total count. For windows requiring exact counts or full auditing, never treat sampling/dropping as a correctness-preserving optimization.

## 11. Spill to Disk and Durable Buffering

When upstream cannot pause and events must not be lost, use a **durable buffer** or disk/log-backed queue:

~~~text
Ingress
   |
   v
Durable log / staging  -- ack after durable commit
   |
   v
Bounded in-memory read buffer
   |
   v
Workers -> transactional/idempotent sink
   |
   v
Commit consumer position
~~~

Bounding memory by moving backlog to durable storage **does not eliminate overload risk**:

- Disk has quotas and can fill up.
- Append/flush/fsync have throughput limits.
- Log retention can expire before consumers catch up.
- Replay can re-emit records already written to the sink.
- One oversized record or bad schema can block a partition for a long time.
- ACK semantics must be decided both when staging commits and when the sink commits.

If the system already uses a durable broker, it is usually better to **leave backlog in the broker and bound consumer polling/in-flight** rather than reading everything out only to build a redundant disk spool.

### Separating Priority Tiers

You can separate `critical` and `best-effort` queues with distinct quotas, preventing debug logs from exhausting slots needed for payment commands. However, strict priority for critical flows can **starve** best-effort traffic; apply fairness, deadlines, and per-class alerts.

Another approach is per-tenant admission tokens so one overloaded tenant cannot take down capacity for all others. When enforcing multi-tenant policies, ensure one tenant can never accidentally access another tenant's data or processing keys.

## 12. Choosing the Right Java Data Structure

| Structure | Bounded Out of the Box? | Characteristics |
|---|---|---|
| `ArrayBlockingQueue<>(capacity)` | **Yes**, fixed element count | Array-backed, FIFO, blocking/timeout API, optional fairness |
| `LinkedBlockingQueue<>(capacity)` | **Yes** when capacity passed | Node-linked; without capacity argument, default is huge |
| `LinkedBlockingDeque<>(capacity)` | **Yes** when capacity passed | Double-ended, mind ordering policy |
| `SynchronousQueue<>` | Stores zero waiting elements | Direct producer↔consumer handoff, not an N>0 buffer |
| `PriorityBlockingQueue<>` | **No** typical bounded capacity | Can grow memory; priorities can cause starvation |
| `DelayQueue<>` | **No** typical bounds | Fits delayed scheduling, does not replace backlog bounds |
| `ConcurrentLinkedQueue<>` | **No** | Non-blocking, can grow unboundedly |
| `ArrayDeque<>` | Neither bounded nor thread-safe | Local sequential use only, not a default concurrent queue |
| `Executors.newFixedThreadPool(n)` | Fixed worker count, queue **effectively unboundedly large** | Default `LinkedBlockingQueue` has huge capacity |
| `ThreadPoolExecutor` with bounded queue | **Yes** by configuration | Controls pool size, queue, and rejection policy |

`ArrayBlockingQueue` supports a fairness mode via its constructor. Fairness can improve thread waiting equity at the cost of throughput; it **does not** automatically enforce fairness by tenant, entity key, or event time.

**Avoid confusing “fixed worker count” with “bounded pending work”.** A fixed thread pool with 8 threads can still queue millions of `Runnable`s if the executor's queue is not configured as bounded.

## 13. Java 17: Single-Producer, Single-Consumer Pipeline With a Bounded Queue

The standalone **Java 17** example below demonstrates **`offer(timeout)`**, bounding queue memory, reacting when admission fails, a slow consumer, and an end-of-input signal.

Save in `BoundedQueueDemo.java`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedQueueDemo {

    record Event(String eventId, long amountCents) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final int capacity = 3;
        BlockingQueue<Event> queue =
                new ArrayBlockingQueue<>(capacity);

        AtomicBoolean producerFinished = new AtomicBoolean(false);
        AtomicInteger processed = new AtomicInteger();
        ExecutorService consumerPool =
                Executors.newSingleThreadExecutor();

        Future<?> consumer = consumerPool.submit(() -> {
            try {
                while (!producerFinished.get() || !queue.isEmpty()) {
                    Event event = queue.poll(
                            100, TimeUnit.MILLISECONDS);
                    if (event == null) {
                        continue; // Queue temporarily empty.
                    }

                    // Simulate slow sink; no durable commit yet.
                    Thread.sleep(60);
                    System.out.println("PROCESSED " + event.eventId());
                    processed.incrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Consumer interrupted", interrupted);
            }
        });

        int admitted = 0;
        int rejected = 0;

        try {
            try {
                for (int i = 0; i < 12; i++) {
                    Event event = new Event("E-" + i, 100L + i);

                    // Do not wait forever when consumer is slow.
                    boolean accepted = queue.offer(
                            event, 25, TimeUnit.MILLISECONDS);

                    if (accepted) {
                        admitted++;
                    } else {
                        rejected++;
                        // Example only logs REJECTED. Real systems must
                        // keep records in a durable source for retry,
                        // or NACK before ACKing the source.
                        System.out.println(
                                "REJECTED " + event.eventId());
                    }
                }
            } finally {
                producerFinished.set(true);
            }

            // Wait for consumer only after signaling producer completion.
            consumer.get();

            System.out.printf(
                    "ADMITTED=%d PROCESSED=%d REJECTED=%d%n",
                    admitted, processed.get(), rejected);
            if (admitted != processed.get()) {
                throw new IllegalStateException(
                        "Not all admitted events processed");
            }
        } finally {
            producerFinished.set(true);
            consumerPool.shutdownNow();
        }
    }
}
~~~

This illustration does **not** have one fixed output because the scheduler can advance the consumer faster or slower. However, in any run that finishes successfully, these invariants must hold:

~~~text
ADMITTED + REJECTED = 12
PROCESSED = ADMITTED
queue.size() <= 3
~~~

**Note:** the invariant `PROCESSED=ADMITTED` describes only in-RAM processing in this example upon successful completion; **it is not proof that events durably committed**. If the process crashes, admitted events still in the queue can be lost. If the source ACKed when `offer` returned true, a real system still risks data loss.

### Key Takeaways From the Example

1. `offer` explicitly returns `false` when full beyond the timeout; the producer must not treat it as success.
2. The consumer uses `poll(timeout)` to check the completion flag; **`poll` returning null does not mean EOF**.
3. `AtomicBoolean` provides a cross-thread signal; `BlockingQueue` synchronizes the handed-off elements.
4. Simulating a slow consumer with `Thread.sleep` is **for test examples only**, not a production load-regulation mechanism.
5. A queue capacity of three **does not bound total memory**: other events could sit in the producer, network buffers, or source.
6. The example uses a single consumer, avoiding commit-ordering contention across multiple workers.
7. `shutdownNow()` is called only after `consumer.get()` succeeds; on error/cancellation, design drain/requeue and ownership for remaining events rather than merely killing threads.
8. Counters `admitted` and `rejected` belong to **one sample run**; production requires metrics and durable source/ACK state.
9. If event `E-5` is rejected, the final result of **admitted** events may be right, but you cannot claim “all 12 events processed” until the source retries it.

### The ACK Boundary Matters Most

With broker data, if a consumer reads an event but fails to enqueue it, it must **not commit** the position past it when the queue is full. If the queue accepts the record into RAM without writing to the sink yet, crash replay or durable staging must still be guaranteed. The demo does not implement this protocol, so it cannot be used as-is for financial data ingestion.

## 14. ThreadPoolExecutor: Full Queues and Task Rejection Policies

Besides self-managed `BlockingQueue`s, many applications use executors to parallelize parsing, transforms, HTTP lookups, or sink writes. Example setup:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                      // corePoolSize
        4,                      // maximumPoolSize
        30, TimeUnit.SECONDS,   // keepAliveTime
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

When a new task arrives, `ThreadPoolExecutor` generally:

1. Creates a worker if current threads are below `corePoolSize`.
2. Once core workers are full, tries to **place the task into the queue**.
3. If the queue is full, creates extra workers up to `maximumPoolSize`.
4. If still unable to accept, invokes `RejectedExecutionHandler`.

**Do not assume the executor spins up all max workers before using the queue.** In this example, once 2 core workers exist, the 100-item queue is used before the pool grows to 4 workers.

### Built-In Rejection Policies

| Policy | When Executor Is Saturated | Risks and Notes |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Clear signal to NACK/retry; caller must handle it |
| `CallerRunsPolicy` | Submitting thread runs task itself if not shut down | Slows upstream but can block critical threads; shutdown can drop tasks |
| `DiscardPolicy` | Silently drops task | Very risky for business events |
| `DiscardOldestPolicy` | Drops head of queue and retries enqueue | Can break ordering and lose tasks |

Never pick `DiscardPolicy` or `DiscardOldestPolicy` just to “make errors disappear” when the pipeline must process every record. Any data-dropping policy requires a business contract and dedicated metrics/audits.

### Java 17: Creating Controlled Saturation

Save in `BoundedExecutorDemo.java`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedExecutorDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());

        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);

        try {
            // Task 1 holds the single worker.
            Future<?> first = executor.submit(() -> {
                firstStarted.countDown();
                try {
                    releaseFirst.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                System.out.println("FIRST_DONE");
            });

            firstStarted.await();

            // Task 2 occupies the single queue slot.
            Future<?> second = executor.submit(
                    () -> System.out.println("SECOND_DONE"));

            // Task 3 is rejected because both worker and queue are full.
            try {
                executor.execute(
                        () -> System.out.println("THIRD_DONE"));
                throw new AssertionError("Unexpected acceptance");
            } catch (RejectedExecutionException full) {
                System.out.println("THIRD_REJECTED");
            }

            releaseFirst.countDown();
            first.get();
            second.get();
        } finally {
            releaseFirst.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Expected output:

~~~text
THIRD_REJECTED
FIRST_DONE
SECOND_DONE
~~~

Using `CountDownLatch`, the example guarantees task 1 holds the worker before tasks 2 and 3 are submitted. This creates a reproducible saturation test instead of hoping random scheduling triggers overload via `Thread.sleep`.

The code only demonstrates rejection. In production, the caller must **NACK, retain at a durable source, or schedule a retry** for task 3 if the system already accepted responsibility for it.

## 15. CallerRunsPolicy: Useful Feedback but Must Consider the Calling Thread

When the pool is full and not shut down, `CallerRunsPolicy` forces the thread calling `execute` to run the task itself. Since it must execute before submitting more work, the producer temporarily slows down — a direct form of backpressure.

However, the caller might be:

- **An ingest worker** permitted to run business work: caller-runs can make sense.
- **An HTTP event loop:** must not block for long because many other connections depend on that thread.
- **A broker heartbeat/coordinator:** blocking can cause timeouts, lost partition ownership, or rebalances.
- **A thread holding locks/transactions:** running tasks inline can hold locks too long or cause deadlocks.
- **Another saturated thread pool:** caller-runs can propagate starvation.

Once an executor is **shut down**, `CallerRunsPolicy` does not throw by default and can drop tasks. Never treat it as proof that “every task is guaranteed to run on rejection”.

When clear admission feedback is needed, `AbortPolicy` paired with a retry/backpressure contract is usually easier to control.

## 16. Processing Order and Checkpoints With Multiple Consumers

A FIFO queue guarantees only **dequeue order**, not **completion order** across multiple workers:

~~~text
Queue: offset 10 -> 11 -> 12

Worker A takes 10: sink write completes.
Worker B takes 11: still waiting on reference lookup.
Worker C takes 12: sink write completes before 11.
~~~

If `nextOffset=13` is committed while 11 is still unfinished, a restart may skip offset 11.

### Contiguous Committed Frontier

Suppose positions prior to 10 in a partition are already safe:

~~~text
offset 10: SAFE
offset 11: PENDING
offset 12: SAFE

Safe nextOffset checkpoint: 11
Not 13.
~~~

Only once 11 becomes safe can the checkpoint advance past 12 if no other gaps exist. You need a **gap-free frontier tracker** or a checkpointing framework providing that guarantee.

| Progress Milestone | Meaning |
|---|---|
| Fetched | Broker delivered record to client |
| Admitted | Accepted into queue/worker |
| Processed | Logic ran inside JVM |
| Sink committed | Required results safely persisted |
| Source checkpointed | Read position committed for recovery |

**Admitted-to-RAM is not durable-accepted.** If you ACK the broker after enqueueing and then crash before sink commit, items can still be lost.

For same-entity events with delta state, multiple workers could also apply version 3 before version 2. A per-key sequencer/state owner or version check is required rather than relying on FIFO queues alone.

## 17. Shutdown, Cancellation, and Unfinished Items

Never call `shutdownNow()` and assume every record was processed. Items may sit in source fetch buffers, queues, in-flight workers, write buffers, retry queues, or mid-checkpoint commits.

A graceful shutdown can:

1. **Stop new admissions**, pause the source.
2. Wait for producers to stop enqueueing within a shutdown deadline.
3. Let consumers drain queues and in-flight work within a timeout.
4. Flush/commit the sink and required quarantine/side outputs.
5. Commit source positions **only up to the safe frontier**.
6. For unfinished work, verify the source can replay or durable staging holds it.
7. Close resources and clearly report if the deadline expired before draining finished.

### Poison Pills Require Careful Design

A `STOP` marker might fail to enqueue when the queue is full. With 4 consumers and only 1 marker sent, 3 consumers could block forever. Using drop-oldest to force the marker in could discard real records.

Define markers that never collide with business events, match the number of consumers needing the signal, handle full queues, and check producer termination conditions. For a single consumer, a producer-finished flag combined with `poll(timeout)` (as in the earlier example) is an option; it does not replace durable checkpoints/rebalancing in streaming systems.

## 18. Batch: Bounding In-Flight and Queued Chunks

A 1-million-record batch splits into 100 chunks of 10,000 records. If the scheduler submits all of them and preloads data into every task, hundreds of chunks can occupy the heap simultaneously.

~~~text
Manifest: 100 chunks from source snapshot
                 |
                 v
Admission: max 8 chunks (4 running + 4 waiting)
                 |
                 v
Worker -> commit partial result
                 |
                 v
Release slot -> accept next chunk
~~~

Contract:

- **Manifest:** reproducible list of chunks/snapshots.
- **In-flight limit:** bounds chunks read from source and held as DTOs.
- **Output commit:** stable chunk key, attempt ID, and idempotency.
- **Retry:** failed chunks do not spawn unbounded waiting tasks.
- **Global merge:** only after all required chunks commit.
- **Per-stage limits:** parsing, joining, aggregation, and sink may have distinct capacities.

If the scheduler queue is full, **no need to drop chunks**: keep them `PENDING` in a durable manifest and dispatch when slots open. If the source is non-replayable, stage a snapshot before releasing source ownership.

One record might `flatMap` into 10,000 child rows; a bounded queue counting **pre-flatMap** records does not keep output bounded. Bound output/in-flight by post-fanout row counts or bytes.

## 19. Streaming and Micro-Batch: Keep Backlog at Replayable Sources

With a durable broker/log, usually bound consumer fetch/admission and let backlog remain at the source:

~~~text
Durable broker log
   |
   | bounded poll/request
   v
Bounded queue -> stateful processing / window / join
   |
   v
Idempotent/transactional sink
   |
   v
Checkpoint per partition
~~~

A continuous stream **has no global EOF**. A temporarily empty queue does not mean the source has finished.

### Flow / Reactive Demand

Java 17 includes `java.util.concurrent.Flow`; `Subscription.request(n)` lets subscribers signal demand. True backpressure issues demand matching processing capacity and slot releases, rather than calling `request(Long.MAX_VALUE)` and holding all events in an unbounded buffer.

Demand only works if the publisher obeys the protocol. It also does not provide transactions or source offset recovery on JVM crashes.

### Micro-Batches Are Not Event-Time Windows

A micro-batch of offsets `[1000,1500)` can contain facts from many event-time windows; one window can also receive data from multiple micro-batches. When consumers pause due to full queues, **event time does not change**. Watermarks/allowed lateness must still follow the source and policy, never shifting events into a new window just because they were received late.

**Watermarks are not a queue-cleaning tool**: if a watermark advances past unread events and drops them, window results will be wrong. Monitor source lag, event-time progress, and log/state retention.

## 20. Distributed: Hot Partitions, Fairness, and Rebalancing

Illustrative example:

~~~text
P0 -> worker A -> 600 events/s
P1 -> worker B -> 500 events/s
P2 -> worker C -> 50,000 events/s  (hot key)
P3 -> worker D -> 400 events/s
~~~

Adding workers cluster-wide does not necessarily fix P2 if a hot key requires sequential per-version processing.

Approaches:

1. Monitor queue depth / oldest age **by partition and worker**.
2. Bound in-flight work and checkpoints per partition.
3. Use semantically valid keyed state / repartitioning; never hash-shard ordered deltas randomly.
4. Use local pre-aggregation for associative operations.
5. Enforce quotas/fairness across tenants, priority classes, and partitions.
6. Monitor retention so backlog never exceeds replay limits.
7. Guard against reference-change correction fanouts on hot keys.

### Total Capacity Is the Sum of All Queues

With 500 partitions and a 10,000-element queue per partition, there are theoretically **5 million slots**. Bound global budgets alongside per-partition limits rather than setting each queue “small” and assuming the cluster has enough RAM.

### Rebalancing and Zombie Workers

Worker A may still hold fetched items when a partition moves to B. B resumes from a valid checkpoint; the sink must guard against duplicate replays. If A still writes after losing ownership, use **fencing/epochs/leases or conditional commits** so two owners cannot mutate state concurrently. JVM-local bounded queues do not manage ownership across machines.

## 21. Business Scenarios: Payments and Telemetry Need Opposite Policies

Two streams facing the same full queue may require opposite choices.

### A. Payments — Zero Event Loss Allowed

~~~text
payment-events log -> bounded consumer queue
                   -> validate / dedup
                   -> ledger and aggregate sink
                   -> safe partition checkpoint
~~~

Contract:

- Each unique `eventId` must produce **exactly one business effect** at the ledger sink within defined guarantees.
- When queues fill, **do not ACK/commit** unfinished events. Pause admission or return a retry signal.
- Durable source retains events until processed; monitor retention and lag.
- Sink must guard against post-crash replay via event IDs, transactions, or conditional upserts.
- Never drop, sample, or coalesce **financial deltas** just to shrink queue length.
- If retries/poison messages cause congestion, apply controlled fail/quarantine rather than silently dropping records.
- All revenue reports must reconcile against the source and committed state, not just task execution counts.

Dumping the entire broker backlog into a default `LinkedBlockingQueue` without a small capacity undermines the broker's value: the risk shifts from durable log lag to consumer heap overflow.

### B. Telemetry Needing Only Current Snapshots

~~~text
device-state events -> bounded latest-by-device state
                    -> dashboard snapshot
~~~

If the contract only wants the **latest temperature** per device:

~~~text
D7 v10 temp=20
D7 v11 temp=21
D7 v12 temp=22

Current result for D7: v12 temp=22
~~~

Pending updates can be **coalesced** if they are **full-state snapshots** with reliable versions/sequences and intermediate states are unneeded.

However, if downstream counts **threshold breaches** or total overheating duration, coalescing v10/v11/v12 loses critical events. In that case, preserve history or use an aggregation **proven to retain the required statistics**.

In both scenarios, track metrics for dropped/coalesced records, latest state age, and lag. The difference is that stream A must preserve every event, whereas stream B's contract can discard stale snapshots.

### Why Can One Shared Policy Not Fit Everything?

Suppose traffic is 100,000 events/second:

- 99,000 events are latest-only telemetry.
- 1,000 events are payments where every event is mandatory.

If both share a queue with `DiscardOldestPolicy`, a telemetry flood can evict pending payment tasks. **Separate workload classes**, assign dedicated quotas/queues, and define priorities or admission rules so low-criticality traffic never crowds out critical capacity.

## 22. Errors, Retries, and Poison Messages Can Also Fill Queues

Not every full queue comes from a fast source. A repeatedly failing item can block a partition or swell the retry backlog.

~~~text
Offset 100: valid
Offset 101: malformed JSON -> infinite retry
Offset 102: valid
Offset 103: valid
...
~~~

If partition ordering must be preserved, 101 can block 102/103. Skipping 101 without recording a reason/audit loses mandatory data.

| Failure | Contract-Aligned Policy |
|---|---|
| Transient DB/network failure | Retry with backoff, jitter, deadline, attempt cap |
| Consistently invalid schema/parse | Quarantine/DLQ with reason or fail partition/run |
| Reference not ready yet | Bounded PENDING/buffer or retry, never default to 0 |
| Sink timeout, uncertain commit | Idempotency key and write-status check |
| Memory pressure | Reduce admission/source rate, don't just keep growing heap |
| Repeated poison message | Fail-stop/quarantine policy and alerting |
| Source checkpoint expired retention | Report error / resnapshot / backfill; never silently reset to latest |

### The DLQ Can Fill Up Too

A dead-letter queue or quarantine sink is **not infinite storage**. If writing error branches is contractually mandatory, do not ACK records when the DLQ is failing or full without durable persistence.

You can set dedicated bounds and retries for the DLQ, but watch for **secondary retry storms**: primary sink failures push surges into the DLQ, the DLQ congests, and tasks awaiting quarantine pile up further.

### Retries Must Preserve Order When Stateful

If an event updating entity version 11 fails temporarily while version 12 processes and commits first, retrying 11 afterward can regress state or lose deltas. Enforce version gaps, per-key ordering, and checkpoint frontiers; bounded retry queues do not enforce state semantics by themselves.

## 23. Data Invariants and Resource Limits

A sound design must assert invariants rather than merely observing “the app is still running”.

### Admission Invariant

For a finite set of queue admission attempts (`offer` attempts), classified exclusively once:

~~~text
offeredAttempts
    = admittedAttempts
    + rejectedBeforeAdmission
~~~

If policy allows post-admission drops:

~~~text
admittedLogicalItems
    = committedLogicalItems
    + explicitlyDroppedAfterAdmission
    + stillPendingOrInFlight
    + failedAwaitingRecovery
~~~

Status buckets must be **mutually exclusive at the same observation point**. With retries, one logical event can have multiple attempts; track both **event keys** and **attempt counts** instead of naively summing submission counts as business events.

### Capacity Invariants

~~~text
0 <= queueSize <= configuredQueueSlots
0 <= inFlightTasks <= configuredInFlightLimit
retainedBytes <= configuredByteBudget
~~~

The third invariant holds only with actual **byte-aware admission/accounting**. An `ArrayBlockingQueue` counting element slots cannot prove byte-level memory bounds on its own.

### Checkpoint Invariant

~~~text
checkpoint(nextOffset)
    <= highestContiguousSafelyCommittedPosition
~~~

Applied **per partition** and according to the connector's `nextOffset` semantics. Never take the max offset across distinct partitions and commit it globally.

### Result Invariant

~~~text
finalAggregate
    = aggregate(uniqueEventsAppliedAccordingToBusinessPolicy)
~~~

With replayable sources, prove **each unique event contributes logically once**. For latest-state UPSERTs, retract or update prior contributions. Under deliberate sampling or shedding, results represent only **retained data under the declared policy**, not an exact total over the whole source.

## 24. Full-Queue Policy Test Matrix

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Invalid capacity | `new ArrayBlockingQueue<>(0)` | Throws configuration error |
| Temporarily empty queue | `poll(timeout)` before records arrive | Returns null, not treated as EOF |
| Queue exact fit | Capacity=2, offer 2 items | Both admitted |
| Full queue fail-fast | Capacity=1, 1 item present | `offer` returns false |
| Full queue with timeout | Consumer hasn't taken item | `offer(timeout)` waits up to deadline then returns false |
| Consumer frees slot before timeout | Waiting then `take` occurs | `offer(timeout)` can succeed |
| Producer interrupted | Blocked in `put` or timed offer | Exits cleanly, no fake ACK, preserves interrupt |
| Executor saturation | 1 worker, queue 1, task 3 | `AbortPolicy` deterministically rejects |
| Caller-runs | Worker+queue full | Submitter runs task, measure latency impact |
| Caller-runs after shutdown | Pool already shut down | Do not assume task executed |
| Discard policy | Critical events when queue full | Configuration rejected or alerted per policy |
| Drop newest | Best-effort telemetry | Drops counted, completeness not claimed |
| Drop oldest | Versioned state snapshots | Does not regress latest state or drop control events |
| Coalesce full-state | D7 v10, v11, v12 | Final state v12, matches contract |
| Coalesce delta | Operations +10, -3, +7 | Required deltas are not discarded |
| Oversized payload | Multi-MB single event | Byte budget / oversize policy triggers |
| Fanout | One record creates 10,000 children | Downstream queue / in-flight stays bounded |
| Short burst | 5× spike for a few seconds | Bounded, latency/rejection matches policy |
| Sustained overload | `λ>μ` for minutes | No OOM, upstream slowed/rejected |
| Sink down 10 seconds | No committed output | Checkpoint does not advance past data |
| Retry storm | Many clients retry immediately | Backoff/jitter/rate limits take effect |
| Hot partition | P2 load 100× P1 | Monitored separately, doesn't stall all partitions |
| Out-of-order commits | Offsets 10/12 done, 11 pending | Next offset does not exceed 11 |
| Crash after sink before checkpoint | Event replayed | No double counting |
| Crash after ACK before sink | Deliberate flawed-design simulation | Test catches output loss |
| Full DLQ | Bad records need quarantine | No false ACK, fail/pause reported |
| Full queue on shutdown | Stop marker cannot enqueue | No hang or silent record loss |
| Restart | RAM queue lost | Replay/staging covers exact scope |
| Expired retention | Source no longer holds read offset | Alert, resnapshot/backfill |
| Late event time | Old event arrives after window | Watermark/lateness/retraction per policy |
| Slow reference | Facts arrive fast, lookup stalls | Bounded pending/backpressure |
| Rebalance | Partition changes owner while in-flight | Correct fencing / checkpoint restore |
| Multi-tenant fairness | Tenant A takes 99% traffic | Tenant B still served per quota/SLA |
| Empty input before EOF | Source temporarily idle | Do not declare source complete |

### Reproducible Tests Without Random Races

Use `CountDownLatch` to hold a worker busy, fill the queue, submit the next task, and assert rejection. Use fake brokers/sinks/checkpoints to inject failures on both sides of a commit. For backpressure, measure queue size, in-flight counts, rejected counts, and wait times under sustained load rather than eyeballing console logs.

Compare outputs against a **sequential reference implementation with deduplication over the same input snapshot**, instead of merely asserting no exceptions were thrown.

## 25. Metrics, Alerts, and SLOs

Metrics must separate records **admitted to RAM** from records **safely committed**.

| Metric | Purpose |
|---|---|
| `queue_capacity` | Configured queue capacity |
| `queue_depth` | Current waiting items |
| `queue_utilization_ratio` | Capacity utilization ratio |
| `queue_oldest_item_age_seconds` | Longest-waiting record |
| `queue_wait_duration_seconds` | p50/p95/p99 wait time |
| `queue_offer_attempts_total` | Total admission attempts |
| `queue_offer_timeouts_total` | Timed-out admissions |
| `queue_rejected_total{reason}` | Rejections by reason |
| `queue_dropped_total{policy}` | Drops by policy |
| `queue_coalesced_total` | Coalesced updates |
| `processing_in_flight` | Tasks running outside queue |
| `processing_committed_total` | Logical results committed |
| `processing_failure_total{reason}` | Processing failures |
| `source_input_rate` | Source arrival rate |
| `sink_committed_rate` | Safe write throughput |
| `source_consumer_lag_records` | Backlog at source |
| `checkpoint_age_seconds` | Time since last successful checkpoint |
| `checkpoint_frontier_gap_records` | Out-of-order completions awaiting gap fill |
| `retry_backlog_records` | Whether retry queue is growing |
| `durable_spool_bytes` | Data waiting on disk/log |
| `worker_heap_used_bytes` | JVM memory usage |
| `gc_pause_seconds` | GC impact on throughput |
| `backpressure_seconds_total` | Duration upstream was throttled |

**Do not monitor queue depth alone.** Low depth can occur because the system is dropping records or the producer stopped on errors. High depth can be acceptable during a brief spike if oldest age and latency remain within SLA. Watch **age, offered, rejected, dropped, committed, lag, and heap/GC** together.

### High-Priority Alerts

- Queue sustained above 80% capacity **alongside** processing rate below arrival rate.
- Oldest queued age exceeds wait budget.
- Rising rejections/timeouts on critical traffic.
- Sink committed rate near 0 while input rate stays high.
- Growing retry/DLQ backlog or poison event stalling a partition.
- Stalled checkpoints, or source lag approaching log retention.
- One tenant or hot key consuming most cluster capacity.
- Increasing GC pauses alongside heap pressure.
- Batch run reporting `COMPLETED` while chunks remain `PENDING`/`FAILED`.

Avoid putting `eventId`, `orderId`, or specific customer IDs into metric labels due to high cardinality. Use access-controlled logs/traces to inspect individual records, offsets, attempts, and reasons.

## 26. Common Pitfalls

1. **Using unbounded queues** to avoid rejections: only delays failure until RAM runs out.
2. **Assuming a fixed thread pool has a small bounded backlog:** `newFixedThreadPool` does not have a small default wait bound.
3. **Bounding one queue while leaving in-flight/futures/retries unbounded:** congestion moves elsewhere.
4. **Measuring capacity only by record count:** a single huge payload can still cause OOM.
5. **Increasing queue size to cure sustained overload:** under long-term `λ>μ`, any queue will fill up.
6. **Checking queue depth while ignoring oldest age and deadlines:** processing too late still violates SLAs.
7. **Calling `put` on an event loop or under a consumer-needed lock:** causes deadlock / thread starvation.
8. **Ignoring `false` from `offer`:** records are lost while code reports success.
9. **Swallowing `InterruptedException` and continuing:** breaks shutdown/rebalance.
10. **Using `DiscardPolicy` for payment events:** silent record loss.
11. **Using drop-oldest with deltas/event history:** corrupts state correctness.
12. **Using `CallerRunsPolicy` without checking caller thread and shutdown:** blocks vital threads or drops tasks.
13. **ACKing the source after RAM enqueue:** crashing before sink commit loses data.
14. **Checkpointing fetched position instead of committed frontier:** skips slow-processing records.
15. **Retrying immediately without backoff:** causes retry storms.
16. **Creating unbounded retry queues:** breaks end-to-end boundedness.
17. **Treating an empty queue as source end:** wrong for streams without EOF.
18. **Using watermarks to drop backlog:** discards valid event times needing processing.
19. **Coalescing all events with the same key:** wrong for deltas or when full history is required.
20. **Dropping/sampling without declaring the policy:** renders discrepancies unexplainable.
21. **Adding workers when the sink is the bottleneck:** only increases contention and backlog.
22. **Forgetting hot partitions and tenant fairness:** one heavy stream stalls the cluster.
23. **Shutting down executors while queues hold non-replayable records:** accepted data can be lost.
24. **Assuming the DLQ is always writable:** side outputs can also fill up or fail.
25. **Claiming exactly-once merely by using a `BlockingQueue`:** lacks transactions across source/state/sink.
26. **Forgetting broker retention during long consumer pauses:** replay data may expire.
27. **Never testing deterministic saturation:** light tests fail to expose overload bugs.

## 27. Checklist for Designing Bounded Queues and Full-Queue Policies

- [ ] Identified source, arrival rate, sustainable processing capacity, SLA, and bursts.
- [ ] Defined the **unit of work**, queues, and in-flight work at every stage.
- [ ] Enforced slot limits and evaluated payload size / byte budgets.
- [ ] Selected full-queue policies: timed block, reject/pause, caller-runs, spill, coalesce, or contracted drop.
- [ ] Mandatory events are never **silently dropped**; rejections carry signals and retry paths.
- [ ] `offer` false returns and exceptions are handled; no false source ACKs.
- [ ] No blocking calls on event loops, heartbeats, or inside deadlock-prone locks.
- [ ] Configured timeouts, deadlines, retry backoff/jitter, and retry limits.
- [ ] Aligned source ACK/commit protocols with the durability boundary assumed.
- [ ] Under async processing, checkpoints never pass each partition's **contiguous committed frontier**.
- [ ] If coalescing, inputs are full-state or merge operations are proven business-correct.
- [ ] If dropping/sampling, impacts on counts/sums/windows/audits and metrics are documented.
- [ ] If using durable buffering, accounted for quotas, retention, I/O, restore, and backfill.
- [ ] Controlled join/window state, output fanout, and all downstream queues.
- [ ] Batch pipelines have durable manifests, bounded pending/running chunks, and idempotent retries.
- [ ] Streaming pipelines propagate backpressure to publishers/brokers; pauses are not treated as EOF.
- [ ] Distributed setups handle hot keys, fairness, rebalance/fencing, and state restore.
- [ ] Graceful shutdown drains, checkpoints, or safely replays pending/in-flight records.
- [ ] Tested full queues, timeouts, interrupts, retries, crashes, full DLQs, oversized payloads, and source lag.
- [ ] Tracked queue depth, oldest age, wait latency, rejections/drops/coalesces, in-flight, and source/sink throughput.
- [ ] Never mark `COMPLETED` or “fully processed” while critical events remain uncommitted.

**Takeaway:** A **bounded queue** answers *“how much pending work may we hold?”*, while a **full-queue policy** answers *“what happens to the next piece of work?”*. A reliable pipeline combines both with upstream throttling, safe ACKs/checkpoints, idempotency, resource limits, and completeness observability. In **DATA_PROCESSING**, from Java Collections and Stream API to batch, streaming, and distributed pipelines, the objective is to **turn overload into a bounded, observable, recoverable, and contract-compliant state**.
