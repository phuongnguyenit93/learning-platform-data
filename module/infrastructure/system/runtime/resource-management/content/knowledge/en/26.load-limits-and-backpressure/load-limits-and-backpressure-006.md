# Backpressure from consumer to producer in pipelines

In a multi-stage pipeline, the throughput of the entire system is bounded by the stage with the lowest processing capacity. If the downstream consumer is slow while the upstream producer keeps emitting data, intermediate queues accumulate tasks, payloads, and buffers. Backpressure solves this by letting the consuming side report capacity or demand backward to the producing side, then propagating that signal stage by stage until it reaches a source capable of slowing down.

A bounded queue only limits the amount of work held at one point. To protect the whole pipeline, each stage must know when to accept more, when to pause, and who is responsible for resuming. Signals must cross synchronous, asynchronous, network, and broker boundaries; if one layer still reads all data and pushes it into an unbounded queue, pressure has not reached the real producer.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, cap load, monitor JVM/container metrics, and troubleshoot bottlenecks or leaks. The focus here is coordinating demand/capacity from consumer back to producer to bound resources held across the entire pipeline.

## 1. Backpressure is a signal flowing opposite to data

A typical pipeline:

~~~text
Source -> Parse -> Enrich -> Persist -> Consumer
   ^        ^        ^         ^          |
   |        |        |         |          |
   +--------+--------+---------+----------+
              demand / capacity
~~~

Data flows forward from source to consumer. Backpressure signals flow backward: the consumer reports how much additional work it can accept; the preceding stage emits only a corresponding amount. Each stage must forward that limit upstream and avoid accumulating an unbounded backlog itself.

For example, a consumer writing to a database processes only 400 records/second, while a parser produces 1,000 records/second. Without backpressure, the queue between parser and database grows by 600 records/second. Once the backlog reaches its limit, pressure must make the parser reduce demand; the parser slows reading from the source; and the source pauses or throttles.

Backpressure does not make the consumer faster. It keeps waiting work bounded and matches producer velocity to actual downstream capacity.

## 2. Distinguishing backpressure, rate limit, and concurrency limit

These mechanisms are related but answer different questions:

| Mechanism | Question | Example |
|---|---|---|
| Backpressure | How much more can downstream currently accept? | Consumer requests 20 more items |
| Rate limit | How much may be emitted over a time interval? | Max 500 requests/second |
| Concurrency limit | How many operations can run simultaneously? | Max 40 running queries |
| Queue bound | How much waiting work may be retained at most? | Max 200 tasks or 64 MiB |
| Load shedding | When capacity is exhausted, what work is dropped/rejected? | Return 503 or drop telemetry |

A rate limit protects a service from excessive request velocity, but it does not automatically know whether the consumer is currently congested or idle. A concurrency limit caps running operations, yet if producers keep submitting to an unbounded queue, memory still grows. Backpressure links consumer capacity to data emission rate; it usually requires queue bounds, rate/concurrency limits, and an exhaustion policy.

## 3. Capacity must propagate through every stage

Suppose a pipeline has three stages:

~~~text
Source -> Decode -> Transform -> Store
           800/s      600/s     300/s
~~~

`Store` processes only 300 items/second. If `Decode` keeps emitting 800 items/second, the queue before `Store` grows by 500 items/second. `Transform` may also keep reading from `Decode` and pushing backlog into the next queue.

A pipeline with backpressure should operate as follows:

1. `Store` signals low capacity or stops granting demand.
2. `Transform` stops requesting new input when its output buffer approaches full.
3. `Decode` stops requesting new chunks when `Transform` has no slots left.
4. `Source` pauses reading or slows data emission.
5. As `Store` drains its queue, demand is replenished stage by stage.

Effective pipeline capacity cannot exceed the bottleneck. Backpressure keeps earlier stages from generating data beyond the slowest stage's intake capacity.

## 4. Pull model: the consumer actively fetches work

The pull model has the consumer request the next item when ready. Because the consumer calls for the next item only after finishing the current one, producer speed is naturally constrained by consumption speed.

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Item item = source.next();
    if (item == null) {
        break;
    }

    process(item);
}
~~~

This is a simple model for synchronous pipelines. If `process` takes 20 ms, the loop does not request a new item until processing finishes. No intermediate queue is needed if sequential processing meets throughput targets.

Pull alone does not solve everything. If `source.next()` materializes a huge payload before returning, memory can still spike. If `process` launches an async task and returns immediately, the loop can pull data faster than the real consumer. When transitioning to async, retain demand until the work is actually finished.

## 5. Demand-based flow control with Reactive Streams

Reactive Streams expresses demand as the number of items a subscriber is ready to receive. The subscriber calls `Subscription.request(n)` to ask the publisher to emit at most `n` additional items. The subscriber calls `cancel()` when it no longer wants data.

In Java, `java.util.concurrent.Flow` provides `Publisher`, `Subscriber`, and `Subscription` interfaces. Key rules:

- The subscriber receives the `Subscription` in `onSubscribe`.
- The subscriber requests only as many items as downstream has capacity to process.
- The publisher must not emit more items than remaining demand.
- The subscriber requests more after finishing processing and releasing the prior item's resources.
- On error or when no longer needed, the subscriber cancels and cleans up items it owns.

Demand limits how many items the publisher delivers to the subscriber, but it does not prove that internal adapters/sources inside the publisher do not prefetch or buffer. When chaining multiple publishers/processors, check each stage's prefetch and internal queues; demand must propagate upstream and all internal buffers must remain bounded.

### 5.1. Consumer processing one item sequentially

~~~java
final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
            // Request the next item only after processing finishes.
            subscription.request(1);
        } catch (Exception failure) {
            subscription.cancel();
            reportFailure(failure);
        }
    }

    @Override
    public void onError(Throwable failure) {
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        finishPipeline();
    }
}
~~~

This is an illustrative inline-processing subscriber. In production, ensure callbacks follow publisher contracts and do not let exceptions escape `onNext`. If `process` blocks for long, it can stall the signaling thread; use a dedicated bounded worker and call `request(1)` only after the worker completes.

A publisher may invoke `onNext` synchronously inside `request`. Thus, calling `request(1)` directly at the end of `onNext` can cause nested callbacks with synchronous publishers. If a publisher behaves this way, use a serial/trampoline scheduler or reentrancy-safe operator to avoid deep recursion; never assume every publisher dispatches asynchronously.

### 5.2. Offloading to a bounded worker pool

For async processing, grant a demand window equal to total running slots and queue slots dedicated to the stage:

~~~java
interface OwnedItem extends AutoCloseable {
    @Override
    void close(); // Does not throw checked exceptions.
}

final class BoundedSubscriber implements Flow.Subscriber<OwnedItem> {
    private final Executor workers;
    private final int window;
    private final AtomicInteger inFlight = new AtomicInteger();
    private final AtomicBoolean upstreamDone = new AtomicBoolean();
    private final AtomicBoolean finished = new AtomicBoolean();
    private volatile Flow.Subscription subscription;

    BoundedSubscriber(Executor workers, int window) {
        if (window <= 0) {
            throw new IllegalArgumentException("window must be positive");
        }
        this.workers = workers;
        this.window = window;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(window);
    }

    @Override
    public void onNext(OwnedItem item) {
        Flow.Subscription current = subscription;
        inFlight.incrementAndGet();
        try {
            workers.execute(() -> {
                boolean succeeded = false;
                try (item) {
                    process(item);
                    succeeded = true;
                } catch (Exception failure) {
                    upstreamDone.set(true);
                    current.cancel();
                    reportFailure(failure);
                } finally {
                    inFlight.decrementAndGet();
                    if (succeeded && !upstreamDone.get()) {
                        // Replenish one demand after item is processed and closed.
                        current.request(1);
                    }
                    finishIfDrained();
                }
            });
        } catch (RejectedExecutionException rejected) {
            try {
                item.close();
            } finally {
                upstreamDone.set(true);
                current.cancel();
                reportFailure(rejected);
                inFlight.decrementAndGet();
                finishIfDrained();
            }
        }
    }

    @Override
    public void onError(Throwable failure) {
        upstreamDone.set(true);
        reportFailure(failure);
        finishIfDrained();
    }

    @Override
    public void onComplete() {
        upstreamDone.set(true);
        finishIfDrained();
    }

    private void finishIfDrained() {
        if (upstreamDone.get() && inFlight.get() == 0
                && finished.compareAndSet(false, true)) {
            finishPipeline();
        }
    }
}
~~~

This example requires `AtomicInteger` and `AtomicBoolean` imports; `process`, `reportFailure`, and `finishPipeline` are application logic. `OwnedItem` implements `AutoCloseable` with `close` throwing no checked exceptions. `workers` must be an executor with finite worker count and queue capacity. Choose `window` no larger than total slots strictly dedicated to this stage; if the executor is shared with other workloads, use separate admission/permits to guarantee capacity.

`inFlight` counts both running items and items admitted to the executor queue. The publisher may call `onComplete` right after emitting all demand, before workers finish; `finishIfDrained` completes the stage only once upstream is terminal and all items are processed/cleaned up. If the executor rejects, the subscriber closes the received item, cancels the subscription, and decrements `inFlight`. When accepted, the worker owns the item and closes it in `try-with-resources`. Demand is replenished only after processing and cleanup succeed; on failure, the stage stops issuing new demand.

`Flow` serializes signals into the same `Subscriber`, yet parallel workers may complete items out of order. If ordering is a business requirement, use a sequential executor, key-ordered lanes, or a reorder buffer bounded by items, bytes, and deadlines. An unbounded reorder buffer reintroduces backlog even when upstream demand is controlled.

`window` caps in-flight item count, not total bytes. If item sizes vary, reserve a byte budget before materializing or accepting payloads, and release the budget when the item is closed.

## 6. Demand does not equal byte capacity

`request(100)` only states that the subscriber can receive 100 items. If each item can be 1 KiB or 50 MiB, the same demand corresponds to vastly different memory footprints.

For large payloads, combine:

- Item demand: maximum items currently sent to the stage.
- Byte credit: retained bytes the stage can still hold.
- Concurrency credit: running operations.
- Queue capacity: items waiting for workers.

For instance, a stage has 10 item slots left but only 8 MiB of byte budget. If the next item is 16 MiB, it must not be admitted just because item slots remain. Reject it, stream in chunks, spill to temp disk, or request a smaller representation from the producer.

With streaming, reserve byte credit chunk by chunk before reading chunks into memory. Consumers release credit once chunks are no longer retained by workers, callbacks, or downstream stages.

## 7. Backpressure across multiple asynchronous queues

In async pipelines, each queue is a buffering boundary. Define:

1. Who owns an item after successful enqueue?
2. Is the queue bounded by both items and bytes?
3. When the queue nears full, how does the previous stage stop requesting input?
4. When the consumer finishes, how is the capacity signal sent backward?
5. When a task is rejected/cancelled, who cleans up the payload and returns credit?

A design can use high/low watermarks:

- When queued items or queued bytes reach the high watermark, the stage stops accepting demand from upstream.
- When the queue drops to the low watermark, the stage requests more items.
- Hysteresis between the two thresholds avoids rapid pause/resume oscillation around one point.

Do not wait until the queue is completely full to pause. Signals must fire early enough that items already in transit do not overflow remaining capacity. When network or async callback delays exist, reserve headroom for in-flight items currently on the wire.

## 8. Pausing and resuming at the data source

Backpressure is most effective when it can stop or slow down at the source before large payloads are materialized.

### 8.1. Message brokers

Broker consumers typically offer prefetch, poll batches, pause/resume, or per-partition demand. Bound:

- Messages fetched but not yet processed.
- Total bytes of in-flight messages.
- Messages processed concurrently.
- Messages processed but not yet acked/committed.
- Retry and dead-letter backlogs.

With Kafka, pause partitions when downstream nears capacity and resume when backlogs drop. The consumer must still keep polling as required by the client to maintain group membership and process rebalances; pausing does not mean skipping the poll loop altogether. Offsets commit only per semantics ensuring messages were processed to the required level.

For brokers with prefetch, size prefetch to worker counts and byte budgets. Overly high prefetch buffers too many messages in client memory and prevents fair distribution across consumers.

### 8.2. Network sources

Servers can slow socket reads, pause channel reads, or limit concurrent request bodies being consumed. If the application reads the entire body into the heap before enqueuing, pausing the socket at that point is too late to protect memory.

For HTTP, use request concurrency limits, body size limits, streaming body consumers, and 429/503 responses when out of capacity. TCP receive windows provide transport-level flow control, but they do not know whether the application has finished processing business messages.

### 8.3. File and stream sources

File readers can pause reading the next chunk until downstream releases a buffer. With stream APIs, request the next chunk only after the current chunk is processed or byte credit is available.

Do not read an entire file into a list of objects before pushing into a bounded queue; memory has already spiked before the queue controls the producer.

## 9. Backpressure when a stage produces more outputs than inputs

A stage can amplify data:

- One record splits into hundreds of events.
- One compressed chunk decompresses into many MiB.
- One request fans out into many service calls.
- One batch transforms into many small tasks.

If a stage requests 1 input but produces 100 outputs, input-based demand does not reflect output capacity. The stage must reserve output slots/bytes before expanding or emit outputs in bounded chunks.

~~~text
1 compressed input
       |
       v
Decompress
       |
       +----> chunk 1
       +----> chunk 2
       +----> ...
       +----> chunk N
                    |
                    v
             bounded output queue
~~~

Cap decompressed size, expansion ratio, and waiting chunk count. If the output queue is full, the decompressor must pause if the API allows, or decompress one chunk only after byte credit is available. Never allocate the entire output before checking budgets.

## 10. Fan-out: multiple consumers at different speeds

When one producer emits data to multiple branches, one slow branch can stall the whole pipeline. Three main strategies exist:

| Strategy | How it works | When suitable |
|---|---|---|
| Min-demand | Emit only when all branches have capacity | Every branch must receive every item |
| Independent bounded branch | Each branch has its own queue/credit | Different latencies tolerated, memory must be bounded |
| Lossy/coalescing branch | Slow branch drops, samples, or merges items | Telemetry, snapshots, or state updates where old versions are expendable |

Min-demand preserves lossless semantics, though throughput is bounded by the slowest branch. Independent queues isolate speeds while still requiring per-branch bounds and total byte caps. Lossy branches prevent stale telemetry or state updates from consuming memory once newer data supersedes them.

If a branch is required to receive all data, never silently drop items just to keep other branches moving. Establish semantics and durability before picking a policy.

### 10.1. Per-branch credits

In fan-out, each branch has its own credit. The producer emits items only when capacity exists under the chosen policy. When waiting on all branches, track which branch holds backpressure longest. When using separate queues, enforce a global cap so total memory across all branches stays within the process budget.

With reference-counted buffers, each branch needs its own ownership reference. One branch releasing does not free backing storage if another branch still uses it. Credit/byte accounting should count the physical backing allocation once, while lifetime waits until all owners release.

## 11. Backpressure and fairness across multiple producers

A hot producer can consume all capacity and starve other producers. Backpressure based solely on global queue depth does not ensure fairness.

You can use:

- Per-producer or per-tenant concurrency quotas.
- Dedicated byte budgets per workload class.
- Weighted fair queuing.
- Round-robin across sources.
- Capping consecutive items from a single producer.
- Global hard caps to protect total memory.

Do not create an unbounded queue per tenant. The total capacity of separate queues must be summed into the process memory budget. For bursty tenants, quotas should bound both in-flight load and resident/pending bytes.

## 12. Lossless, lossy, and spill-to-disk

When downstream runs out of capacity, decide what happens to data:

| Policy | Impact | Constraints |
|---|---|---|
| Pause source | Holds data at source | Source must support pausing and retention |
| Block producer | Producer waits for consumer | Never block event loops or threads needed to drain |
| Reject | Refuses new items | Callers/sources must retry or handle errors |
| Drop newest | Discards incoming items | Use only when semantics allow |
| Drop oldest | Discards oldest items | Better for latest-state than event history |
| Coalesce | Merges items into newest state | Requires correct merge rules |
| Spill-to-disk | Moves backlog to disk/broker | Requires disk, retention, and drain-rate limits |

Spill-to-disk relocates where backlog is stored; it does not eliminate limits. Full disks or slow brokers still require backpressure. Durable queues need retention, consumer lag, retry, and dead-letter storage bounds.

## 13. Retries can break backpressure

If a consumer hits errors and retries continuously, an item can hold slots longer than expected or spawn extra tasks. Retry queues are a separate stage and must be bounded:

- Cap attempt counts and retry duration.
- Use exponential backoff with jitter.
- Never retry unrecoverable errors.
- Retain byte credits while payloads are held for retry.
- Use idempotency for side effects.
- Do not launch new attempts while old attempts still run without an explicit overlap policy.
- Use circuit breakers/load shedding when downstreams overload.

If retries share the same priority queue as new tasks, retry storms can consume all capacity and starve new tasks. Isolate a retry lane or allocate a retry quota.

## 14. Cancellation and ownership when backpressure triggers

When sources pause or subscriptions cancel, items may still be in-flight in callbacks, queues, or workers. Define the owner for each item:

- Not yet emitted by source: source still owns it.
- Emitted but not yet enqueued: current callback/stage owns it.
- Enqueued successfully: queue/worker receives ownership per contract.
- Worker processing: worker holds ownership until completion.
- Task rejected: submitter cleans up item because queue did not accept it.
- Subscription cancelled: clean up pending items per publisher contract; running workers must finish themselves.

Never release buffers or semaphore permits solely because `cancel` was called. Track how far the item traveled and whether an operation still uses it. Cleanup must be idempotent when cancellation, error, and completion callbacks arrive nearly simultaneously.

## 15. Sizing demand windows and queues

Too small a demand window starves throughput even when consumers have capacity; too large a window retains many items and drives up latency/memory. Size windows based on:

1. Workers actually processing in parallel.
2. Queue slots dedicated to the stage.
3. Average and p95/p99 retained payload size.
4. Service time and callback/ack duration.
5. Maximum item deadline.
6. Headroom for items in transit from upstream.

For a stage with N workers and Q queue slots, an initial item window should not exceed N+Q if all slots are dedicated to that stage. With a byte budget B, shrink the window further as total retained bytes approach B.

Never use worker count as demand if the executor still has an unbounded queue. Demand windows are meaningful only when all buffers past the subscriber are bounded.

## 16. Observability: measuring backpressure end-to-end

Monitor each stage:

| Category | Metrics |
|---|---|
| Demand | Requested, delivered, outstanding demand |
| Queue | Depth, queued bytes, oldest item age |
| Capacity | Free item slots, free byte credits |
| Throughput | Input/output items and bytes per second |
| Latency | Queue wait, processing time, end-to-end latency |
| Pressure | Pause/resume count, paused duration, high-watermark duration |
| Overload | Rejection, drop, coalesce, spill counts |
| Resource | Heap/direct memory, buffers in use, active workers |
| Broker/network | Consumer lag, prefetch/in-flight messages, socket read pauses |
| Failure | Retry count, cancellation, timeout, and dead-letter counts |

Measure how long each stage stays paused and which stage caused the pause. Looking only at total queue depth hides whether the bottleneck is the parser, database, or network. Traces should carry stage names and item correlation IDs; avoid high-cardinality raw payloads/keys as metric labels.

### 16.1. Interpreting signals

- Queue before `Store` grows, `Store` active workers all busy: `Store` is the bottleneck or its downstream is slow.
- Queue is low yet source stays paused long: demand window may be too small or a stage is holding onto credits.
- High outstanding demand with no items arriving: source is slow or blocked.
- Steady queue depth with rising queued bytes: payload sizes are growing.
- One fan-out branch paused long: that branch may be throttling the entire publisher.
- Rapid pause/resume oscillation: high/low watermarks are too close or capacity is unstable.

## 17. Backpressure design process for new pipelines

1. Map every stage and async/buffering boundary.
2. Measure arrival rate, service rate, payload size, and service time per stage.
3. Identify bottlenecks and item SLAs/deadlines.
4. Set item, byte, concurrency, and queue budgets for each stage.
5. Choose pull, demand-based requests, or pause/resume matching the source.
6. Propagate capacity from consumer backward through all stages.
7. Set high/low watermarks and headroom for in-flight items.
8. Pick lossless, reject, drop, coalesce, or durable spill per semantics.
9. Define ownership and cleanup on rejection, cancellation, error, or shutdown.
10. Add fairness/quotas if multiple producers or tenants share the pipeline.
11. Instrument demand, queue bytes, pause duration, and stage latency.
12. Load test sustained overload, bursts, slow consumers, and recovery.

## 18. Load tests and fault tests

Minimum test scenarios:

1. Consumer slower than producer for a sustained period.
2. Short burst followed by consumer draining backlog.
3. One stage pauses temporarily while other stages keep running.
4. Widely varying payload sizes.
5. Transform producing more outputs than inputs.
6. Fan-out with one very slow branch.
7. Executor queue full or workers rejecting tasks.
8. Broker pause/resume and rebalance.
9. Source cancels while items remain in-flight.
10. Retry storms and downstream recovery.
11. Shutdown with items in queue and buffers used by workers.
12. Multiple tenants competing for capacity.

Measure peak heap/direct memory, queued bytes, in-flight item count, throughput, end-to-end latency, pause duration, rejections, and recovery time. Post-test, confirm queues drain, demand replenishes, all items are processed or handled per drop policy, and zero resource leases remain held.

## 19. Common mistakes

1. **Bounded queue only at the end:** intermediate queues between stages can still grow unbounded.
2. **Pausing too late:** source already materialized huge payloads before receiving the signal.
3. **Sizing demand by worker count with unbounded executor queues:** tasks still accumulate.
4. **Counting items without counting bytes:** a few huge payloads breach memory budgets.
5. **Requesting more items before finishing prior ones:** demand outpaces consumer capacity.
6. **Releasing all buffers immediately on subscription cancel:** running callbacks/workers may still read items.
7. **Failing to resume the source:** pipeline stays stalled even after downstream recovers.
8. **Fan-out without policy:** one slow branch stalls or exhausts memory across the system.
9. **Dropping business data:** violates semantics merely to keep throughput up.
10. **Retries without quotas:** retry storms consume all demand and queues.
11. **Unbounded spill-to-disk:** converts memory exhaustion into disk exhaustion.
12. **No headroom for items in transit:** queues overflow when pause signals arrive late.
13. **Not measuring pause duration:** blind to which stage creates backpressure.
14. **Not cleaning up rejected items:** payloads and resource leases leak.
15. **Sharing one executor across stages without quotas:** one stage starves another of workers.

## 20. Checklist for backpressure from consumer to producer

- All stages and buffering boundaries are mapped.
- Consumers issue demand matching actual capacity.
- Demand is replenished only after items complete and resources are released.
- Async executors and queues have explicit bounds.
- Item budgets, byte budgets, and concurrency budgets are all enforced.
- Backpressure reaches sources before excessive payload materialization.
- High/low watermarks and headroom exist for in-flight items.
- Broker/network/file sources have proper pause/resume or admission controls.
- Fan-out defines explicit min-demand, branch isolation, or lossy/coalescing policies.
- Retries, dead-letters, and spills have quotas/retention limits.
- Cancellation/rejection/shutdown cleanup obeys ownership contracts.
- Fairness protects distinct producers/tenants.
- Metrics track demand, queue bytes, pause duration, and stage latency.
- Load tests cover sustained overload, bursts, slow branches, and recovery.
- Once downstream recovers, pipelines resume and drain backlogs to baseline.

Backpressure works when the consumer governs how much data is emitted next and every stage propagates that limit upstream. Combining demand windows with bounded queues, byte credits, pause/resume, clear ownership, and exhaustion policies keeps pipeline backlogs within budget, protects heap/off-heap memory, and prevents one slow consumer from exhausting resources across the system.
