# Building a Streaming Pipeline with Bounded Buffers and Backpressure

Streaming pipelines often receive data rapidly from files, sockets, message brokers, or APIs and pass it through parse, validate, transform, and write stages. If the producer generates data faster than the consumer processes it, waiting data accumulates in memory. An unbounded queue can grow heap until GC runs continuously or the process runs out of memory. A bounded queue without a full-queue policy can drop data, block the wrong event loop, or prevent shutdown from completing.

In this practical lab, we build a pipeline with a bounded buffer, throttle the producer when the consumer falls behind, monitor queue depth and wait times, and handle errors and controlled pipeline shutdown. The pipeline is designed for runtime resource management: item counts, data sizes, worker counts, wait times, and resource lifecycles are all bounded.

After this lesson, you will be able to:

- Decompose a processing stream into producer, bounded buffer, and consumer.
- Choose bounds by item count and byte size to control the memory budget.
- Apply backpressure when input rates exceed processing capacity.
- Select a full-buffer policy matching data-loss, latency, and reliability requirements.
- Handle cancellation, producer/consumer errors, draining, and graceful shutdown.
- Measure throughput, queue depth, wait time, memory, and latency to verify the pipeline.

## 1. Problem Statement and Lab Requirements

Suppose a service reads records from an input source, decodes and normalizes them, and writes to a sink. The source can emit 20,000 records/second while the sink can write only 8,000 records/second over a given interval. If the pipeline holds all waiting records in an unbounded list or queue, backlog grows by roughly 12,000 records per second. At an average payload of 4 KiB, waiting data can grow by around 48 MiB per second, excluding object headers, data copies, and collection overhead.

Lab objectives:

1. The buffer has a finite capacity and cannot expand automatically.
2. Each chunk size is bounded so item-count capacity translates into an estimable memory bound.
3. When the buffer is full, the producer must slow down or the upstream source must reduce emission.
4. The consumer processes in a streaming fashion without accumulating the entire input in heap.
5. An error on one side must stop the other side while preserving the root cause.
6. Shutdown has a deadline, stops accepting new data, drains already-accepted data per policy, and releases resources.
7. Metrics exist to verify the buffer never exceeds bounds and backpressure actually activates.

The sample pipeline uses one producer and one consumer to clarify the mechanics. When scaling to multiple consumers, add a distribution policy, ordering guarantees, and termination signals for each worker.

## 2. Producer – Bounded Buffer – Consumer Architecture

```mermaid
flowchart LR
    S[Source: file / socket / broker] --> P[Producer: read and chunk]
    P -->|offer / wait when full| Q[(Bounded queue)]
    Q -->|poll| C[Consumer: transform and write]
    C --> D[Destination / sink]
    Q -. queue depth and wait time .-> M[Metrics]
    P -. cancellation and failure .-> X[Lifecycle coordinator]
    C -. cancellation and failure .-> X
    X -. stop / drain .-> P
    X -. stop / drain .-> C
```

The producer reads data into size-bounded chunks and inserts them into the queue. The consumer pulls each chunk, processes it, and writes the output. The queue acts as the memory boundary between the two processing rates. While the queue has space, the producer continues. When the queue is full, the producer waits until the consumer frees space or the operation is cancelled.

Backpressure is a signal propagated backward from an overloaded downstream stage to upstream to reduce emission rate. With a blocking queue, the producer being unable to enqueue is the simplest signal. In a multi-tier system, this signal must propagate further back to the source: pause socket reads, reduce messages requested from a broker, lower demand in a reactive stream, or slow API polling.

If the producer is a dedicated file-reading thread, blocking that thread is usually reasonable. If the producer runs on a shared event loop serving thousands of connections, blocking the event loop can stall the entire system. In that case, pause/resume reads, offload work to bounded workers, or use asynchronous demand.

## 3. Sizing Buffer Limits by Memory Budget

Bounding a queue by item count alone is insufficient if item sizes vary arbitrarily. A 1,000-item queue may take a few MiB with small payloads or many GiB with large payloads. Bound both capacity and chunk size, or use a byte-budget mechanism.

With one producer, one consumer, queue capacity `Q`, and maximum chunk size `C`, payload memory held by the pipeline can be estimated as:

\[
M_{payload} \leq (Q + 2) \times C
\]

The two extra chunks are the chunk being built/awaiting enqueue by the producer and the chunk being processed by the consumer. This formula excludes object headers, queue nodes, decoder copies, source/sink buffers, TLS/native buffers, and data retained by downstream libraries. Reserve headroom for those.

Example with capacity 128 chunks and max 256 KiB per chunk:

\[
M_{payload} \leq 130 \times 256\ KiB = 32.5\ MiB
\]

This is an approximate bound for payloads inside the sample pipeline, not total process memory. If transforms allocate two extra copies of each chunk, actual memory can be substantially higher.

### 3.1. Estimating Initial Capacity

You can start from the burst duration the buffer is allowed to absorb. Let `λ` be target input rate (items/s), `T` be burst absorption window (s), and `Q` be max items:

\[
Q \approx \lambda \times T
\]

To absorb a 200 ms burst at 8,000 items/s, initial capacity is around 1,600 items. Then check the memory budget using max item size and overhead. If the result exceeds budget, shorten the burst window, shrink chunk size, speed up the consumer, or throttle upstream earlier.

When the consumer's average processing rate `μ` stays below input rate `λ` over a long period, no finite capacity can resolve that imbalance. Buffers only absorb short bursts. The system must shed offered load, add bounded processing capacity, reject work, or spill backlog to durable storage.

### 3.2. Factors to Include in the Budget

- Number of producers and consumers; each worker may hold at least one item outside the queue.
- Average, p95, and maximum chunk sizes; use maximum bounds to guarantee worst-case limits.
- Temporary copies during parsing, decompression, serialization, or encryption.
- Internal queues in HTTP libraries, brokers, executors, and database drivers.
- Direct/native, TLS, socket, and memory-mapped buffers.
- Number of concurrent pipelines in one process and replicas across the fleet.
- Headroom for GC, request contexts, logging, and other runtime modules.

If each pipeline receives budget `B` and a process runs `N` concurrent pipelines, check a total budget of at least `N × B` plus shared components. Never size capacity based on a single isolated pipeline.

## 4. Choosing a Full-Buffer Policy

When the queue fills, the system needs deterministic behavior. No single policy fits every kind of data.

| Policy | Behavior | Suitable When | Risks |
|---|---|---|---|
| Block/wait | Producer waits until space opens | Data must be preserved intact and upstream can be throttled | Producer thread occupied; can deadlock if blocking the wrong thread |
| Timed offer + retry | Waits in finite intervals, checking cancellation/deadline | Backpressure needed while still observing timeouts and stop signals | Total timeout and retries must be handled properly |
| Reject/fail fast | Rejects item or fails pipeline | Synchronous requests can return errors and callers can retry | Callers must handle rejections; retry storms can amplify load |
| Drop newest | Drops incoming item when full | Non-critical telemetry or samples | Loses newest data; must count and alert |
| Drop oldest | Drops oldest item to keep fresh data | Dashboards or near-real-time state | Loses history; may break ordering or completeness |
| Spill to disk/durable broker | Moves backlog to durable storage | Data must be kept despite small memory budget | Adds I/O, disk budgets, retries, and data lifecycle |

For transactions, payments, audits, or messages requiring complete delivery, never drop silently. Blocking, rejection, or durable spill is generally more appropriate, depending on upstream throttling capability and latency requirements. For sampled metrics, dropping can be reasonable if drops are counted and alerted when exceeding a budget.

Timed offer does not mean dropping an item on timeout. It lets the producer check cancellation, deadlines, and pipeline state. If data preservation is required, the producer must keep waiting or transition to a durable fallback per defined policy.

## 5. Practice 1: Creating a Bounded-Queue Pipeline

The Java example below uses `ArrayBlockingQueue` with fixed capacity, one producer, and one consumer. The source supplies chunks lazily; the sink processes one chunk at a time. The pipeline rejects chunks exceeding the size limit, uses timed `offer` so the producer waits when full, and uses an end signal so the consumer exits cleanly.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class BoundedStreamingPipeline implements AutoCloseable {
    public interface Source {
        Iterable<byte[]> chunks() throws Exception;
    }

    public interface Sink {
        void write(byte[] chunk) throws Exception;
    }

    private static final class Envelope {
        final byte[] bytes;
        final boolean end;

        private Envelope(byte[] bytes, boolean end) {
            this.bytes = bytes;
            this.end = end;
        }

        static Envelope data(byte[] bytes) {
            return new Envelope(bytes, false);
        }

        static Envelope end() {
            return new Envelope(null, true);
        }
    }

    private static final long OFFER_WAIT_MS = 100;
    private final BlockingQueue<Envelope> queue;
    private final int maxChunkBytes;
    private final Source source;
    private final Sink sink;
    private final ExecutorService executor = Executors.newFixedThreadPool(2);
    private final AtomicBoolean stopped = new AtomicBoolean();
    private final AtomicBoolean started = new AtomicBoolean();
    private final AtomicReference<Throwable> failure = new AtomicReference<>();
    private final FutureTask<Void> consumerTask;
    private final FutureTask<Void> producerTask;

    public BoundedStreamingPipeline(
            Source source, Sink sink, int capacity, int maxChunkBytes) {
        if (capacity <= 0 || maxChunkBytes <= 0) {
            throw new IllegalArgumentException("capacity and maxChunkBytes must be positive");
        }
        this.source = source;
        this.sink = sink;
        this.maxChunkBytes = maxChunkBytes;
        this.queue = new ArrayBlockingQueue<>(capacity);
        this.consumerTask = new FutureTask<>(() -> {
            runConsumer();
            return null;
        });
        this.producerTask = new FutureTask<>(() -> {
            runProducer();
            return null;
        });
    }

    public void start() {
        if (!started.compareAndSet(false, true)) {
            throw new IllegalStateException("Pipeline can only be started once");
        }
        executor.execute(consumerTask);
        executor.execute(producerTask);
    }

    private void runProducer() {
        try {
            for (byte[] chunk : source.chunks()) {
                if (chunk == null) {
                    throw new IllegalArgumentException("Source returned a null chunk");
                }
                if (chunk.length > maxChunkBytes) {
                    throw new IllegalArgumentException(
                            "Chunk exceeds maxChunkBytes: " + chunk.length);
                }
                if (!offerUntilAccepted(Envelope.data(chunk))) {
                    return;
                }
            }
            offerUntilAccepted(Envelope.end());
        } catch (InterruptedException interrupted) {
            if (!stopped.get()) {
                fail(interrupted, consumerTask);
            }
            Thread.currentThread().interrupt();
        } catch (Throwable error) {
            fail(error, consumerTask);
            if (error instanceof Error) {
                throw (Error) error;
            }
        }
    }

    private boolean offerUntilAccepted(Envelope item) throws InterruptedException {
        while (!stopped.get()) {
            if (queue.offer(item, OFFER_WAIT_MS, TimeUnit.MILLISECONDS)) {
                return true;
            }
        }
        return false;
    }

    private void runConsumer() {
        try {
            while (!stopped.get()) {
                Envelope item = queue.poll(OFFER_WAIT_MS, TimeUnit.MILLISECONDS);
                if (item == null) {
                    continue;
                }
                if (item.end) {
                    return;
                }
                sink.write(item.bytes);
            }
        } catch (InterruptedException interrupted) {
            if (!stopped.get()) {
                fail(interrupted, producerTask);
            }
            Thread.currentThread().interrupt();
        } catch (Throwable error) {
            fail(error, producerTask);
            if (error instanceof Error) {
                throw (Error) error;
            }
        }
    }

    private void fail(Throwable error, FutureTask<Void> otherTask) {
        failure.compareAndSet(null, error);
        stopped.set(true);
        otherTask.cancel(true);
    }

    public void await() throws InterruptedException {
        if (!started.get()) {
            throw new IllegalStateException("Pipeline has not been started");
        }
        try {
            join(producerTask);
            join(consumerTask);
        } catch (InterruptedException interrupted) {
            cancelTasks();
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        Throwable error = failure.get();
        if (error != null) {
            throw new IllegalStateException("Streaming pipeline failed", error);
        }
        if (stopped.get()) {
            throw new CancellationException("Streaming pipeline stopped before completion");
        }
    }

    private static void join(FutureTask<Void> task) throws InterruptedException {
        try {
            task.get();
        } catch (ExecutionException | CancellationException ignored) {
            // The original cause is retained in failure and reported by await().
        }
    }

    private void cancelTasks() {
        stopped.set(true);
        producerTask.cancel(true);
        consumerTask.cancel(true);
    }

    @Override
    public void close() throws InterruptedException {
        cancelTasks();
        queue.clear();
        executor.shutdownNow();
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Pipeline workers did not terminate in time");
        }
    }
}
```

`Source` and `Sink` are application adapters. They must not read the entire input into a list before returning `Iterable`; the source must produce chunks on demand. Real I/O resources such as `InputStream`, channels, or clients must be closed by an external owner in the proper order. If the source or sink does not respond to interrupts, they require their own timeouts or close mechanisms to unblock; the pipeline cannot force-terminate an uncancellable I/O call.

Usage example:

```java
BoundedStreamingPipeline.Source source = () -> lazyChunkIterator(inputStream, 256 * 1024);
BoundedStreamingPipeline.Sink sink = chunk -> outputStream.write(chunk);

try (BoundedStreamingPipeline pipeline =
        new BoundedStreamingPipeline(source, sink, 128, 256 * 1024)) {
    pipeline.start();
    pipeline.await();
}
```

`lazyChunkIterator` is an adapter reading input in chunks of at most 256 KiB; it must be implemented without preloading the whole file. `inputStream` and `outputStream` in the example belong to the outer scope and must be closed via `try-with-resources` in the scope wrapping the pipeline. In production applications, a lifecycle coordinator should close the listener/source first, wait for the producer to finish, drain the consumer, and only then close the sink and dependencies used by the sink.

### 5.1. What Guarantees Memory Is Bounded?

- `ArrayBlockingQueue` has fixed capacity; it cannot expand automatically when the producer outpaces the consumer.
- `maxChunkBytes` rejects oversized payloads before enqueuing.
- The producer retains only the current chunk while waiting; the consumer processes only one chunk at a time.
- No new executor task is created per chunk; a fixed count of two long-lived workers is used.
- `offer` uses a timeout to check stop state, preventing the producer from blocking indefinitely without noticing cancellation.

With the sample configuration, the queue holds at most 128 chunks, each at most 256 KiB. Estimated queued payload is at most 32 MiB; adding the chunks held by producer and consumer gives roughly 32.5 MiB, excluding overhead and external buffers. Measure in a profiler and set capacity below the theoretical limit to preserve headroom.

This code sample is a synchronous skeleton illustrating lifecycle. For production, add metrics, overall deadlines, cancellable I/O adapters, error handling if `executor.execute` fails, and explicit source/sink close policies. If multiple consumers are needed, each consumer needs its own termination mechanism; a single sentinel terminates only one worker.

## 6. Practice 2: Observing Backpressure When the Consumer Is Slow

Create an intentionally slow sink, e.g., taking 5 ms to write each chunk. Speed up the source and lower queue capacity so the queue fills quickly. Observe the producer waiting in `offerUntilAccepted` while the consumer keeps draining items.

Metrics to record periodically:

| Metric | Meaning | Signal to Watch |
|---|---|---|
| `queue_depth` | Number of waiting chunks | Rises near capacity when sink is slow; never exceeds capacity |
| `queue_capacity` | Queue limit | Constant per configuration |
| `producer_wait_ms` | Total time producer waits to enqueue | Climbs when downstream cannot keep up |
| `producer_blocked_count` | Count of `offer` timeouts before enqueue succeeds | Climbs when backpressure engages |
| `produced_chunks_total` | Chunks created by source | Used to compare against accepted/completed |
| `accepted_chunks_total` | Chunks entering queue | Never exceeds created chunks |
| `completed_chunks_total` | Chunks written successfully by sink | Increments only after sink completes |
| `rejected_or_dropped_total` | Chunks rejected/dropped | Must be 0 if policy requires data preservation |
| `consumer_processing_ms` | Time to process each chunk | Distinguishes slow sink from slow producer |
| `pipeline_in_flight` | Accepted chunks not yet completed | Never exceeds queue capacity plus active workers |

Once the queue reaches capacity, the producer must slow down. If the queue stays at max while `producer_wait_ms` rises, backpressure is working. If the queue grows past configuration, the implementation or metric is wrong. If the producer keeps running at full speed and dropped items climb, the system is using an overflow policy inconsistent with data preservation.

### 6.1. Checking Throughput and Little's Law

In steady state, if the pipeline is stable and drops no data, output throughput approximates accepted input throughput. With average items in the system `L`, throughput `λ`, and average residence time `W`:

\[
L = \lambda \times W
\]

If the consumer processes 8,000 chunks/s and each chunk spends an average of 20 ms in the pipeline, average in-flight chunks are around 160. This is an average; capacity must also account for bursts and service-time variance. If wait time climbs at constant throughput, the queue fills up to capacity and the producer gets throttled.

Do not treat filling queue capacity as a normal operating target. A persistently full queue means the system is running at its limit and the producer is frequently blocked. That may be acceptable during bursty workloads, but if steady state is always saturated, increase bounded consumer capacity, reduce offered load, or accept higher latency/backlog within budget.

## 7. Practice 3: Testing Overflow Policies

Test the same workload with three configurations:

1. **Blocking:** producer waits for queue space. Verify total accepted and completed chunks equal source-produced chunks after draining.
2. **Reject:** if the queue is full, producer receives rejection and surfaces an error upstream. Verify callers receive a clear signal without infinite retries.
3. **Controlled drop:** use only for droppable data such as telemetry samples. Count dropped items, record drop rates, and verify alerts fire above budget.

For data requiring preservation, blocking or explicit rejection is usually preferable to dropping. If the source cannot block, use a durable buffer such as a broker or append-only log. Durable buffers also have disk, retention, replication, and drain-rate budgets; shifting backlog from heap to disk does not eliminate resource management needs.

Do not turn a rejection into immediate retries across multiple layers. If producer, API gateway, and broker client all retry, load can multiply. Use retry budgets, exponential backoff, jitter, and overall deadlines, while maintaining idempotency so retries do not create duplicate records.

## 8. Propagating Backpressure Upstream

A blocking queue only applies backpressure directly between producer thread and consumer. To control the entire pipeline, know whether the source supports throttling.

| Source | How Backpressure Propagates |
|---|---|
| File stream | Stop reading further; read next chunk only when space opens |
| TCP socket | Pause application reads or stop issuing demand; TCP receive window can slow the peer when kernel buffers fill |
| HTTP request/response streaming | Use HTTP/2 flow control or framework streaming hooks; limit in-flight responses |
| Message broker | Limit prefetch, pause partitions/consumers, or request more messages only when capacity exists |
| Reactive Streams | Call `request(n)` matching items downstream is ready to accept |
| API pull/pagination | Shrink page size, reduce concurrent requests, or wait before fetching next page |

Do not block an event loop or broker callback thread while waiting on a queue. If a library requires callbacks to return promptly, use pause/resume or demand APIs. Inspect the semantics of each connector: some brokers buffer messages on the client before callbacks fire, so bounding an application queue may not bound all consumer memory.

### 8.1. Backpressure with Reactive Streams

Reactive Streams use demand: the subscriber requests the number of items it can process via `request(n)`. The publisher may emit at most the remaining demand. This propagates downstream capacity upstream without blocking an event loop.

Conceptual example:

```java
subscription.request(32); // downstream can currently accept 32 more items

// After finishing a batch, request only the capacity just freed.
subscription.request(processedBatchSize);
```

Do not call `request(Long.MAX_VALUE)` if bounded demand is the goal. If an operator maintains prefetch or internal buffers, configure per-operator bounds and include them in the memory budget. A reactive pipeline with input backpressure can still run out of memory if it contains an unbounded `onBackpressureBuffer()` operator.

## 9. Error Handling, Cancellation, and Graceful Shutdown

A pipeline with a bounded queue can still leak threads or retain payloads if stopped improperly. The lifecycle must define shutdown order and handling of pending data.

### 9.1. When the Producer Fails

- Stop reading new input from the source.
- Preserve the original error and instruct the consumer to stop or drain per policy.
- If already-enqueued data must be kept, allow the consumer to finish within a deadline; if unable to finish, move data to durable retry/dead-letter or fail explicitly.
- Stop emitting sentinels or data once the pipeline transitions to `FAILED`.

### 9.2. When the Consumer Fails

- Stop the producer so the queue does not keep filling.
- Cancel or unblock source reads.
- Decide whether the in-progress item can be retried safely or sent to dead-letter.
- Never mark an item complete before sink commit succeeds.
- Keep the consumer error as the primary cause; record additional cleanup errors separately.

### 9.3. During Normal Shutdown

1. Transition the pipeline to `STOPPING` and reject new input sources.
2. Pause upstream or stop reading more data.
3. Wait for the producer to finish and emit end-of-stream.
4. Let the consumer drain the queue within the drain deadline.
5. Close the sink and dependencies in reverse startup order.
6. Close queues/workers/executors, wait for threads to terminate, and verify no pipeline resources remain.

If the drain deadline expires, follow an explicit policy: cancel remaining items, write checkpoints, spill to durable storage, or fail shutdown. Never clear the queue silently if data must be preserved. In the code example, `close()` is an emergency abort path that clears pending items; production applications need a dedicated `drainAndStop(deadline)` method for normal shutdown.

### 9.4. Lifecycle States

States can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNING: start
    RUNNING --> DRAINING: stop accepting input
    DRAINING --> STOPPED: queue empty and workers done
    RUNNING --> FAILED: producer or consumer error
    DRAINING --> FAILED: drain deadline exceeded
    FAILED --> STOPPED: cleanup completed
    STOPPED --> [*]
```

State transitions must be thread-safe. `start()` must not run again after `STOPPED` unless the contract permits creating a new lifecycle. `stop()` must be idempotent. When errors occur, record the original error before beginning cleanup so socket or executor close failures do not mask the root cause.

## 10. Practice 4: Measuring Memory and Verifying Limits

Run the same workload across different queue capacities, e.g., 16, 64, and 128 chunks, keeping `maxChunkBytes` constant. Measure heap used, allocation rate, RSS, queue depth, producer wait, and throughput.

Expected outcomes:

- Increasing capacity raises the maximum memory the queue can hold.
- When the sink is slow, queue depth approaches capacity without exceeding it.
- Producer wait rises when the queue is full.
- Throughput stabilizes near consumer capacity when offered load exceeds consumer capacity.
- Thread counts do not grow with chunk counts because the pipeline does not spawn tasks per item.
- Once drain finishes, queue drops to 0, active work drops to 0, and pipeline threads terminate.

Measure the chunk size distribution as well. If max chunk is 256 KiB yet the source occasionally produces a 10 MiB chunk, the pipeline must reject or split the chunk before enqueuing. Do not inflate capacity to accommodate an abnormal chunk.

### 10.1. Comparing Capacity and Memory

| Capacity | Max Chunk | Max Queued Payload | Estimated Queue + Producer + Consumer |
|---:|---:|---:|---:|
| 16 | 256 KiB | 4 MiB | 4.5 MiB |
| 64 | 256 KiB | 16 MiB | 16.5 MiB |
| 128 | 256 KiB | 32 MiB | 32.5 MiB |
| 256 | 256 KiB | 64 MiB | 64.5 MiB |

Figures cover only payload bytes for a single-producer/single-consumer pipeline. Add object overhead, transform copies, source/sink buffers, pools, and concurrent pipelines. Choose capacity based on burst and latency budgets, not the largest capacity you can allocate.

### 10.2. Distinguishing Queue-Bounded from Memory-Bounded

A bounded queue limits only item count. To achieve a real memory bound, require one or more of:

- Every item has a maximum size checked prior to enqueuing.
- Use fixed-size chunks so payload sizes are predictable.
- Use a weighted semaphore or byte budget to grant permits by in-flight bytes.
- Bound copies and internal buffers in transforms/sinks.
- Control prefetch in sources, broker clients, and reactive operators.

If item sizes vary widely and a small max chunk cannot be enforced, a byte budget is usually more accurate than item-count capacity. When using a weighted semaphore, release the exact permit count after item completion or cancellation; every exception, rejection, and shutdown branch must release permits to avoid deadlocks.

## 11. Practice 5: Testing Backpressure and Failures

Design tests to prove limits and semantics, not merely that the pipeline returns correct output on the happy path.

| Test | How to Execute | Pass Condition |
|---|---|---|
| Queue never exceeds capacity | Slow down sink, speed up producer, record max queue depth | `max(queue_depth) <= capacity` |
| Chunks never exceed byte limit | Send chunk larger than `maxChunkBytes` | Pipeline fails cleanly before enqueuing that chunk |
| Backpressure activates | Use offered rate higher than sink service rate | Producer wait rises, queue stays bounded, no drops if policy is block |
| Stable throughput | Run steady state long enough | Completed throughput near service capacity; backlog does not grow unboundedly |
| Consumer failure | Sink throws exception on a specific chunk | Producer stops; original error returned; no hung workers |
| Producer failure | Source throws exception after several chunks | Consumer stops or drains per policy; no live threads left |
| Cancellation when queue full | Call stop while producer waits on `offer` | Producer exits within deadline; does not block forever |
| Shutdown while sink busy | Hold sink with latch then call drain/stop | Drain/cancel matches policy and dependencies do not close early |
| No thread leaks | Repeatedly create pipelines in the same JVM | Worker count returns to defined baseline after each round |
| No data accumulation | Repeat pipeline with same workload | Queue, in-flight, and resource registries return to 0 after stop |

Queue tests should capture the high-water mark throughout the run rather than taking a single final snapshot after the queue is empty. Backpressure tests must measure both producer block time and items emitted by the source; looking only at queue depth can miss the producer throttling before the queue grows.

## 12. Diagnosing a Bottlenecked Pipeline

When a pipeline slows down, pinpoint which stage limits throughput:

- Queue always full and high producer wait: consumer or sink is slower than source.
- Queue mostly empty and consumer idle: source, network, or producer is slow.
- Queue fluctuates while latency rises: variable service times, lock contention, or high downstream tail latency.
- Queue not full yet memory grows: source/sink internal buffers, transforms retaining copies, or a second unbounded queue.
- Producer blocked yet upstream memory still grows: backpressure has not reached the source; data is accumulating before the queue.
- Throughput drops with high CPU: CPU-heavy transforms, contention, GC, or throttling.
- Throughput drops with low CPU: I/O wait, pool wait, network, or downstream timeouts.

Track `sink.write` duration histograms, enqueue wait times, queue depth, active workers, pool waits, GC pauses, and network I/O on the same timeline. Use trace or correlation IDs to follow a chunk from source to sink. Avoid logging full payloads; log only size, sequence, owner, and processing outcome.

## 13. Scaling to Multiple Consumers

Adding consumers can increase throughput if work is independent and the sink supports parallel processing. However, adding workers increases in-flight chunks, memory, and downstream pressure. With `W` consumers, maximum payload estimates must add `W × C` for in-progress chunks alongside the queue and producer.

Before adding workers, verify:

- Must data order be preserved? If so, partition by key or use one consumer per partition.
- Is the sink thread-safe and capable of handling that concurrency?
- Does the downstream connection pool have sufficient capacity?
- Are workers and task queues bounded at each stage?
- When one consumer fails, does the whole pipeline stop or only that partition retry?
- On completion, are enough termination signals emitted for every consumer?

Do not create an executor with an unbounded task queue and submit one `Runnable` per chunk. Use fixed workers and bounded queues, or framework demand mechanisms. If the downstream is already saturated, adding consumers only increases contention and pending work faster.

## 14. Lab Completion Checklist

- [ ] Source generates data in lazy chunks with a maximum size.
- [ ] Queue has finite capacity configured from the memory budget.
- [ ] Chunks held by producer/consumer and internal source/sink buffers are accounted for.
- [ ] Full-queue policy is explicitly defined: block, timed wait, reject, drop, or durable spill.
- [ ] Backpressure propagates upstream using a mechanism suited to the source type.
- [ ] Shared event loops or callback threads are never blocked.
- [ ] Workers and executors are finite; no unbounded per-item task creation.
- [ ] Producer/consumer failures and cancellations leave no threads or items retained outside policy.
- [ ] Shutdown enforces a drain deadline, handles remaining data, and closes resources in order.
- [ ] Metrics cover queue depth/high-water mark, producer wait, throughput, processing time, drops/rejects, and in-flight.
- [ ] Tests prove the queue never exceeds capacity, memory is bounded, and backpressure actually activates.
- [ ] Repeating the pipeline in the same JVM verifies threads, buffers, and resource registries return to baseline.

A safe streaming pipeline must bound waiting data and push downstream pressure back to upstream. Bounded buffers protect memory; backpressure protects the whole system from continuing to accept work faster than it can process. Both mechanisms only work effectively alongside byte budgets, overflow policies, cancellation, timeouts, observability, and explicit lifecycle cleanup.
