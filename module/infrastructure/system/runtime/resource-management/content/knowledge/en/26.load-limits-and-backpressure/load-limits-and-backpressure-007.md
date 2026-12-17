# Demand and cancellation in Flow or Reactive Streams

## 1. Why must demand and cancellation go together?

A streaming pipeline can read data faster than the consumer can process it. If the producer keeps emitting data and the consumer keeps queuing it, waiting items grow, dragging up heap/direct memory, buffers, request contexts, and wait times. Backpressure solves this by letting the consumer declare in advance how much data it is ready to receive.

In Java, `java.util.concurrent.Flow` (since JDK 9) provides the `Publisher`, `Subscriber`, and `Subscription` interfaces. Reactive Streams provides the corresponding interfaces in package `org.reactivestreams`. Both APIs use the same demand model: the subscriber requests a number of items, and the publisher emits only within that requested demand. The interfaces share identical structure and protocol, yet belong to different Java packages, so you cannot pass a `Flow.Publisher` directly to an API expecting `org.reactivestreams.Publisher` without an adapter. When integrating libraries, check which API the library uses and apply a compatible adapter rather than casting directly.

Demand controls emission speed and item count. Cancellation lets the subscriber signal that it no longer needs data. The publisher must respond by halting production, stopping upstream sources, and reclaiming resources it owns. If a caller merely stops waiting without cancelling the subscription, the publisher may keep reading files/sockets, allocating buffers, and holding resources.

For the runtime resource management module, the key relationships to observe are between demand, in-flight items, queued/buffered bytes, and resource lifecycles. Backpressure is effective only when every layer in the pipeline honors demand or enforces explicit buffer bounds.

## 2. Components in Flow and Reactive Streams

A basic stream has three components:

| Component | Responsibility |
|---|---|
| `Publisher<T>` | Emits `T` elements, accepts subscriptions, and manages the data source |
| `Subscriber<T>` | Receives signals, processes elements, and decides subsequent demand |
| `Subscription` | Represents one subscription; exposes `request(n)` and `cancel()` |

Typical signal lifecycle:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(4)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    P->>S: onNext(item 4)
    S->>P: request(2)
    P->>S: onNext(item 5)
    S->>P: cancel()
    Note over P,S: Publisher stops emitting and cleans up per ownership
```

Primary `Subscriber` callbacks:

- `onSubscribe(subscription)`: receives the handle controlling demand and cancellation.
- `onNext(item)`: receives one item within requested demand.
- `onError(error)`: receives a stream-terminating error.
- `onComplete()`: receives normal stream completion.

`onError()` and `onComplete()` are terminal signals: no valid `onNext()` may follow. A subscriber should hold only one subscription per subscribe; if an implementation invokes `onSubscribe()` repeatedly out of contract, the subscriber should cancel extra subscriptions. The publisher must invoke `onSubscribe()` before any other signal. For a single subscription, signals delivered to the subscriber must be serialized per protocol; never invoke `onNext()` concurrently from multiple threads on the same subscriber. `request()` and `cancel()` may be called from other threads, so implementations must synchronize demand and terminal/cancel state safely.

## 3. Demand is item count, not byte count

Calling `subscription.request(n)` declares the subscriber is ready to receive up to `n` more items. Demand accumulates onto prior remaining demand. Example:

- `request(5)` sets demand to 5.
- Publisher emits 2 items; remaining demand is 3.
- Subscriber calls `request(4)`; new demand is 7.
- Publisher may emit up to 7 more items before needing fresh demand.

Demand does not represent byte volume. `request(10)` might deliver 10 tiny objects or 10 huge payloads. If one item can hold 50 MiB, a demand of 10 permits retaining up to 500 MiB of payloads, excluding overhead.

Therefore, for variable-sized data, pair demand with:

- Maximum byte limit per item.
- Maximum total bytes currently processed or waiting.
- Fixed chunk sizes when streaming large payloads.
- Caps on in-flight tasks and queue capacity.
- Admission control / weighted byte budgets before allocating large buffers.

Never treat demand count as a sufficient memory budget when item sizes are uneven.

## 4. Rules for request(n)

`request(n)` asks for `n` additional items. `n` must be greater than 0. Under the Reactive Streams protocol, requesting `n <= 0` violates the spec, and the publisher must terminate the subscription with `onError(IllegalArgumentException)` per protocol rules, unless terminal/cancel conditions already apply.

Key points:

- Demand is cumulative; new requests do not overwrite unused demand.
- Publishers must never emit more `onNext` signals than requested demand.
- `request(Long.MAX_VALUE)` represents virtually infinite demand, typically treated as unbounded demand.
- Never call `request(0)` to pause; simply stop requesting more items.
- To resume, call `request(n)` with `n > 0` once the consumer has capacity.

Unbounded demand disables throttling from the subscriber. Use it only when the source and all downstream layers have strict independent bounds, or when data is small and pre-bounded.

## 5. Publishers must track outstanding demand

A publisher tracks how many items the subscriber is still entitled to receive. A simple model:

\[
outstandingDemand = requestedTotal - emittedTotal
\]

Neither counter may overflow in a way that turns demand negative. Implementations usually use atomic counters and saturating addition: if adding `n` overflows, demand clamps to `Long.MAX_VALUE`.

Demand update pseudocode:

```java
void addDemand(long n) {
    if (n <= 0) {
        signalError(new IllegalArgumentException("request must be positive"));
        return;
    }

    for (;;) {
        long current = requested.get();
        long next = current + n;
        if (next < 0L) {
            next = Long.MAX_VALUE; // Saturate instead of overflowing.
        }
        if (requested.compareAndSet(current, next)) {
            break;
        }
    }
    drain();
}
```

This is pseudocode for demand accounting, not a complete `Publisher`. `drain()` must coordinate concurrent callers invoking `request()`, guarantee never emitting past demand, never emitting concurrently out of protocol, and never dropping signals if a producer adds an item right as draining finishes.

## 6. Subscribers requesting one item at a time

For fast, sequential consumers, the simplest pattern requests one item in `onSubscribe()`, processes it, and then requests the next item:

```java
final class OneAtATimeSubscriber implements Flow.Subscriber<Event> {
    private volatile Flow.Subscription subscription;
    private volatile boolean stopped;

    @Override
    public void onSubscribe(Flow.Subscription incoming) {
        if (subscription != null) {
            incoming.cancel();
            return;
        }
        subscription = incoming;
        incoming.request(1);
    }

    @Override
    public void onNext(Event event) {
        if (stopped) {
            return;
        }
        try {
            process(event);
        } catch (Exception failure) {
            stop();
            reportFailure(failure);
            return;
        }

        Flow.Subscription current = subscription;
        if (!stopped && current != null) {
            current.request(1);
        }
    }

    @Override
    public void onError(Throwable failure) {
        stopped = true;
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        stopped = true;
        finish();
    }

    void cancel() {
        stop();
    }

    private void stop() {
        stopped = true;
        Flow.Subscription current = subscription;
        if (current != null) {
            current.cancel();
        }
    }
}
```

This example illustrates sequential demand and subscriber error handling. `process`, `reportFailure`, and `finish` are application methods. Because `process()` runs directly inside `onNext()`, it must not block long or run lengthy I/O on the signal thread. For slow work, offload to a bounded worker and replenish demand only when the worker completes.

`stopped` is `volatile` so cancellation from another thread is visible. A race still exists between checking `stopped` and calling `request(1)`; the subscription must handle concurrent request/cancel calls per contract. Cancellation cannot recall an item already delivered to `onNext()`.

## 7. Asynchronous processing with a finite in-flight window

When parallel processing is needed, request a finite window, e.g., 8 items. Each time a task finishes, the subscriber requests one more item to maintain the window.

```text
Initial demand = 8
  -> at most 8 items emitted and handed to workers
  -> one worker finishes, releases resource
  -> request(1)
  -> publisher may emit 1 more item
```

Illustrative code pattern:

```java
final class BoundedAsyncSubscriber implements Flow.Subscriber<Payload> {
    private final Executor worker;
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final int window;
    private volatile Flow.Subscription subscription;

    BoundedAsyncSubscriber(Executor worker, int window) {
        if (window <= 0) throw new IllegalArgumentException("window must be positive");
        this.worker = worker;
        this.window = window;
    }

    @Override
    public void onSubscribe(Flow.Subscription incoming) {
        if (subscription != null) {
            incoming.cancel();
            return;
        }
        subscription = incoming;
        incoming.request(window);
    }

    @Override
    public void onNext(Payload payload) {
        if (cancelled.get()) {
            releaseIfOwned(payload);
            return;
        }

        try {
            worker.execute(() -> {
                try {
                    if (!cancelled.get()) {
                        process(payload, cancelled);
                    }
                } catch (Exception failure) {
                    cancelUpstream();
                    reportFailure(failure);
                } finally {
                    releaseIfOwned(payload);
                    Flow.Subscription current = subscription;
                    if (!cancelled.get() && current != null) {
                        current.request(1);
                    }
                }
            });
        } catch (RejectedExecutionException rejected) {
            releaseIfOwned(payload);
            cancelUpstream();
            reportFailure(rejected);
        }
    }

    @Override
    public void onError(Throwable failure) {
        cancelled.set(true);
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        finishAfterWorkers();
    }

    void cancelUpstream() {
        if (cancelled.compareAndSet(false, true)) {
            Flow.Subscription current = subscription;
            if (current != null) current.cancel();
        }
    }
}
```

This is an illustrative skeleton to complete according to your application's resource contract: `releaseIfOwned` releases only if the subscriber took ownership; `process` checks the cancellation token; `finishAfterWorkers` waits for admitted tasks to finish before closing shared resources. The executor must have worker count and queue capacity compatible with `window`; if the executor can reject under normal operation, clean up the current item and all reservations exactly once.

In this example, `onError()` marks cancellation so running workers observe the token, yet real implementations must also cancel cancellable child operations and await or bound their cleanup before ending the workflow. `onComplete()` also only marks upstream exhausted; `finishAfterWorkers()` must wait for the in-flight count to hit 0. These helpers belong to subscriber lifecycle management, not built-in `Flow` methods.

The publisher emits at most `window` items before the subscriber replenishes demand, yet cancellation does not automatically cancel tasks already submitted to the executor. The subscriber must track them separately, cancel or request cooperative stop, and await cleanup before releasing buffers/leases.

## 8. Demand is not concurrent worker count

Demand and concurrency are related but distinct:

- Demand is how many additional items the publisher may emit.
- In-flight is how many items have been delivered but not yet finished by the consumer.
- Worker count is how many tasks can execute simultaneously.
- Queue capacity is how many tasks can wait for a worker.

For example, `request(100)` with only 4 workers can put 96 items in queues or buffers. If each item holds 1 MiB, the queue retains roughly 96 MiB of payloads. Conversely, `request(4)` does not guarantee only 4 workers if each item spawns multiple child tasks.

Size them together:

\[
maxInFlight \le workerCapacity + queueCapacity
\]

This is a simple bound when each item creates one task and no other intermediate queues exist. If each item spawns multiple tasks or buffers, calculate using actual fan-out and memory budgets.

## 9. Demand must traverse the entire pipeline

A pipeline may include source, decode, transform, async boundary, batch, and sink. If each operator prefetches or keeps its own queue, total buffered items can far exceed the final subscriber's demand.

```mermaid
flowchart LR
    A[Source] --> B[Decode / buffer]
    B --> C[Transform]
    C --> D[Async worker queue]
    D --> E[Batch / aggregate]
    E --> F[Subscriber]
    F -. request(n) .-> E
    E -. propagate demand .-> D
    D -. bounded demand .-> C
    C -. bounded demand .-> B
    B -. bounded demand .-> A
```

Each stage must know:

- How many items it currently holds.
- How many items it requested upstream.
- Queue capacity and prefetch size.
- Total bytes currently retained.
- Conditions for requesting more from upstream.
- How cancel/error propagates upstream and downstream.

An operator can request a batch ahead to improve throughput. This is prefetch. Prefetch helps, but it must be bounded and counted in the memory budget. Never assume downstream subscriber demand automatically keeps all internal queues at zero.

## 10. Backpressure does not automatically bound bytes

For a stream of `ByteBuffer`s, demand counts `ByteBuffer` instances, not capacity. A publisher can emit eight 64 MiB buffers if the subscriber requests 8.

To protect memory:

1. Cap maximum size per chunk.
2. Use fixed chunk sizes or a few size classes.
3. Cap in-flight buffers.
4. Reserve a byte budget before allocating or accepting large payloads.
5. Release the byte budget after the last consumer finishes.
6. Track retained bytes, not just `remaining()`.

If an item is a large object, pass a payload reference to file/object storage instead of embedding the entire byte array in the stream. The consumer fetches chunks by demand and closes the stream on cancel.

## 11. Cancellation in Subscription

`Subscription.cancel()` signals that the subscriber no longer wants signals. The publisher must treat cancellation as terminal for the subscription and stop emitting data per contract. Cancellation must be idempotent: calling it repeatedly must not release resources multiple times or corrupt state. Under the protocol, `cancel()` must return normally and may be called multiple times; the publisher must stop sending signals in a timely manner upon receiving cancel. Do not interpret this as a guarantee that running callbacks, executor-submitted tasks, or blocking I/O stop the instant `cancel()` returns.

Indeed, cancel does not stop everything the moment the method returns:

- An `onNext()` may still be executing.
- An item may already be dequeued and crossing a callback.
- An async worker that received an item may still be running.
- Blocking I/O may require timeouts, interrupts, or resource closing.
- Native/client cleanup may take time.

The publisher must stop reading from the source, stop enqueuing new items, drain undelivered queues, close publisher-owned files/sockets/cursors, and release buffers whose ownership has not transferred. If an item was already delivered to the subscriber, the publisher must not prematurely release resources the subscriber still uses.

## 12. Who owns resources after onNext?

The protocol defines signals and demand; payload/resource ownership still needs to be defined by the application or library.

Examples:

| Emitted item | Ownership to define |
|---|---|
| Immutable DTO | Subscriber may keep references; no close needed |
| `byte[]` | Subscriber keeps reference; publisher must not reuse/mutate array post-emit |
| Heap/direct `ByteBuffer` | Specify immutable view, copy, or pool lease; never overwrite while consumer reads |
| Netty `ByteBuf` | Obey reference counting; retain across ownership boundaries, release once |
| `InputStream`/`FileChannel` | Specify whether publisher or subscriber closes; avoid double close or missed close |
| Native handle | Needs clear lease/close API and final owner |

A simple rule of thumb: the publisher owns source resources and un-emitted resources; upon emitting an item carrying resources, ownership transfers per defined contract. The subscriber must release/close delivered items if the contract assigns ownership to the subscriber. Never rely on GC as a substitute for returning leases or reference counts.

## 13. Publishers reading files/sockets must stop the source on cancel

A chunked file-reading publisher can operate as follows:

1. Open `FileChannel` upon subscription or first demand.
2. Read a chunk only when outstanding demand and buffer capacity exist.
3. Emit chunk via `onNext()`.
4. Stop reading when demand reaches zero.
5. On cancel, stop reading, close the channel, and release un-transferred buffers.
6. On EOF, close the channel then emit `onComplete()` once.
7. On I/O error, clean up then emit `onError()` once.

For sockets, if the source is push-based, the publisher may need to suspend read interest (e.g., NIO `OP_READ`) when demand runs out or queues fill. When the subscriber requests more and buffers have capacity, reading resumes.

Never read the entire file/socket stream into a `List` and emit items afterward. That lets demand throttle only output while memory has already grown for the whole payload.

## 14. When the source is push-based and cannot pause

Some event sources push data via callbacks and lack pause support, such as native libraries, event listeners, or continuously streaming devices. Flow demand cannot slow such sources unless the adapter has a control mechanism.

The adapter needs a finite queue and an overflow policy:

| Policy | Behavior when queue is full | Suitable when |
|---|---|---|
| Pause source | Temporarily stop reading/receiving events if API allows | Socket/NIO source supports read-interest control |
| Reject upstream | Tell producer no more is accepted | Producer can retry or handle overload |
| Drop newest | Discard newly arriving event | Telemetry/loss-tolerant signals, with drop metrics |
| Drop oldest | Discard oldest event to keep latest data | Latest-state streams if business rules allow |
| Coalesce | Merge events into latest state | Mergeable metrics/state updates |
| Persist overflow | Write to durable queue/storage | Events cannot be lost and source can wait/ack |

Do not use an unbounded queue to fake backpressure. If a source cannot pause and events cannot be lost, you need a durable buffer or protocol/producer-level flow control.

## 15. Do not call request(0) to pause

A common mistake is calling `request(0)` when a queue is full to ask the publisher to pause. This is invalid demand. The right approach is simply not issuing more `request()` calls until the consumer has capacity.

Example subscriber processing in batches of 16:

```java
subscription.request(16);
// Process the full batch and free buffers.
subscription.request(16);
```

If the batch is unfinished, do not request the next batch. With async processing, replenish demand only in proportion to tasks genuinely completed and resources returned.

## 16. Cancellation and errors inside onNext

If processing an item inside `onNext()` throws an exception, the subscriber should:

1. Stop accepting further demand.
2. Cancel the upstream subscription.
3. Clean up the current item if the subscriber received ownership.
4. Request cancellation of submitted child tasks.
5. Record the error and terminate the application workflow.

A subscriber must never call `onError()` on itself; `onError()` is a callback invoked by the publisher. Do not let exceptions escape `onNext()` and rely on the publisher guessing how to handle them. Catch application errors, cancel, and route errors to your error handler.

If one item fails and business rules permit skipping it, log the item failure and request the next item. This is an application policy; never turn permanent errors into infinite retry loops.

## 17. onComplete/onError does not mean async workers are done

A publisher may invoke `onComplete()` right after emitting all demanded items. If the subscriber offloaded items to an executor, workers may still be processing when `onComplete()` arrives.

Subscribers must distinguish:

- **Upstream terminal:** publisher will emit no more items.
- **Downstream in-flight:** items received but not yet finished.
- **Resource cleanup complete:** buffers, leases, and related resources returned.

Report workflow completion only when upstream is terminal, in-flight tasks hit 0, and cleanup finishes. When `onError()` arrives, the subscriber can cancel remaining tasks per policy; if draining already-received items is allowed, enforce a deadline/grace period and accept no new items.

Never close shared executors or shared resources directly inside `onComplete()` while workers still use them.

## 18. Races between cancellation, onNext, and request

Cancellation can occur concurrently with:

- Publisher preparing to emit an item.
- Subscriber executing `onNext()`.
- Worker finishing and calling `request(1)`.
- Parent workflow cancelling a child subscription.
- Queue adapter transferring an item from source to subscriber.

Implementations require:

- Thread-safe updates to cancelled/terminal state.
- Idempotent `cancel()`.
- No further items emitted once cancellation is observed per protocol.
- Never releasing the same lease twice.
- Never letting an item be dequeued and lose ownership between cancel and dispatch.
- Cleaning up callbacks/registrations when the subscription ends.

An item delivered before cancellation completes may still be processing. Subscribers need their own cancellation token to ask workers to stop; `Subscription.cancel()` controls only the upstream flow.

## 19. Fan-out and merging multiple Publishers

When a subscriber consumes from multiple publishers via merge/flatMap, downstream demand must be distributed back across upstreams. If every upstream prefetches heavily, total buffers scale with source count.

For example, 8 upstreams each prefetching 32 items:

\[
8 \times 32 = 256\ items
\]

That covers prefetch alone, excluding in-flight workers and downstream queues. At 256 KiB average per item, 256 items represent roughly 64 MiB of payload.

When designing fan-out:

- Cap simultaneous upstream subscriptions.
- Cap prefetch per upstream.
- Split downstream demand by fairness or priority.
- Cap concurrency of inner publishers.
- Cancel remaining upstreams when the parent cancels or results are no longer needed.
- Close resources of each inner subscription upon terminal/cancel.

Never assume a downstream `request(10)` means only 10 items exist in the entire graph if operators prefetch or buffer across multiple layers.

## 20. Separating demand from business acknowledgment

In message brokers, `request(n)` usually controls only how many items the publisher delivers to the subscriber. It is not necessarily a durable acknowledgment that the message succeeded.

If an adapter bridges a broker to `Flow`:

- Demand caps messages delivered into the process.
- Broker ack/commit happens only after processing succeeds per delivery semantics.
- On cancel, unacked messages can be redelivered by the broker after a visibility timeout/lease.
- Consumers still need idempotency because duplicate deliveries can occur.

Do not ack messages immediately when `onNext()` fires if processing runs asynchronously and is incomplete. Ack must bind to processing completion and required resource cleanup per contract.

## 21. Example: converting a push source into a bounded Publisher

An adapter for a callback source needs a bounded queue, demand counter, and drain loop. Pseudocode:

```java
onSourceEvent(Item item) {
    if (cancelled) {
        releaseIfOwned(item);
        return;
    }

    if (!queue.offer(item)) {
        handleOverflow(item); // pause, reject, drop, or persist per policy
        return;
    }
    drain();
}

drain() {
    while (!cancelled && outstandingDemand > 0) {
        Item item = queue.poll();
        if (item == null) return;
        decrementDemand();
        downstream.onNext(item);
    }
}

cancel() {
    if (markCancelledOnce()) {
        sourceRegistration.close();
        releaseAll(queue);
        closeSourceIfOwned();
    }
}
```

This is pseudocode, not a complete implementation. `drain()` must be serialized so concurrent callbacks never call `onNext()` simultaneously; demand counters need saturating arithmetic; the queue must bound both item count and bytes; source errors must emit `onError()` once; completion must wait for the queue to drain or follow policy. If `downstream.onNext()` can block, account for executors and signal serialization.

When the overflow policy is drop, record metrics and make clear that data may be lost. For durable sources, prefer controlled pause/ack or persisting overflow rather than silently dropping.

## 22. Limiting resources per subscription

A publisher can serve multiple subscribers. Each subscriber has its own demand and queue, while source resources may be shared or dedicated depending on implementation.

Decide:

- Can one slow subscriber slow down all subscribers?
- Does each subscriber get its own queue, and how tightly is each bounded?
- Does cancelling one subscriber close the shared source or only unregister that subscriber?
- Should the source close only when the last subscriber cancels/completes or on publisher shutdown?
- Does total memory across all subscribers stay within budget?

With multicast, one slow subscriber can cause retention if the publisher keeps items until every subscriber receives them. Use per-subscriber bounded buffers, drop policies, or split streams by workload class. Never close shared source resources when one subscriber cancels if other subscribers still need them.

## 23. Testing demand and cancellation

A test suite should verify both protocol compliance and resource lifecycles:

1. A subscriber requesting 1 receives at most one item before further demand.
2. Multiple `request` calls accumulate accurately.
3. `request(0)` and `request(-1)` produce protocol errors.
4. Publisher emits no `onNext()` when demand is 0.
5. Publisher never emits more items than outstanding demand.
6. `request(Long.MAX_VALUE)` does not overflow counters into negative values.
7. Multiple `cancel()` calls run cleanup only once.
8. Cancelling while reading files/sockets stops the source and closes resources.
9. Cancelling while `onNext()` runs does not release items before the final consumer finishes.
10. Cancelling tasks still in executor queues cleans up reservations by the right owner.
11. Executor rejection never drops buffers or permits.
12. `onComplete()` while workers remain active does not report workflow completion prematurely.
13. `onError()` cancels upstream/child tasks per policy.
14. Full push-source queues execute the configured overflow policy.
15. Byte budgets stay within limits despite varying item sizes.
16. Fan-out prefetch and total in-flight counts stay within budget.
17. Broker adapters ack only after processing succeeds.
18. Soak tests do not steadily grow queues, threads, buffers, or resources across repeated cancellations.

Use fake publishers/subscribers controlling demand and emission timing with latches. When implementing custom Reactive Streams `Publisher`s or `Subscription`s, consider running the Reactive Streams TCK to verify protocol compliance. Integration tests must still use real sources to confirm cancellation closes sockets, files, and client resources as expected.

## 24. Metrics and observing backpressure

Track demand and resources at each stage:

| Metric | Meaning |
|---|---|
| `stream_requested_total` | Total items requested |
| `stream_emitted_total` | Total items emitted |
| `stream_outstanding_demand` | Remaining demand if exposed by implementation |
| `stream_in_flight_items` | Items received but not yet finished |
| `stream_queue_items` | Waiting items in queue |
| `stream_queue_bytes` | Total waiting payload bytes |
| `stream_prefetch_items` | Items prefetched by operators |
| `stream_cancel_requested_total` | Subscriber cancellation requests |
| `stream_cancel_cleanup_duration` | Time from cancel until cleanup completes |
| `stream_cancel_cleanup_failure_total` | Cleanup failures after cancel |
| `stream_overflow_total` | Queue full/drop/reject counts |
| `stream_on_error_total` | Terminal error counts |
| `stream_processing_duration` | Processing time per item |
| `stream_resource_hold_duration` | Time buffers/channels/leases are held |

Cross-reference with heap/direct memory, buffer pools, worker thread counts, executor queues, sockets/FDs, connection pools, and source latency. Low demand may mean the consumer is slow; rising queue bytes while demand stays flat indicates producers/adapters are not honoring backpressure or prefetch is too large.

Never use unbounded-cardinality stream IDs, message IDs, or user IDs as metric labels. Use bounded-cardinality publisher names, stage names, outcomes, and resource types.

## 25. Common pitfalls

- **Requesting `Long.MAX_VALUE` by default:** bypasses backpressure and can grow buffers. Use finite demand windows.
- **Treating `request(n)` as a byte budget:** item sizes can vary. Bound chunks, counts, and bytes.
- **Requesting more directly in `onNext` before async work finishes:** builds backlogs. Replenish demand when workers finish.
- **Using `request(0)` to pause:** invalid demand. Stop requesting more.
- **Assuming `cancel` stops everything instantly:** workers/I/O may keep running. Cancel sources, child tasks, and clean up by owner.
- **Cancelling only the subscription without cancelling child futures:** submitted tasks keep running. Manage child operations separately.
- **Releasing buffers right on cancel:** running consumers may still be reading. Wait for ownership to end.
- **Letting publishers read the entire source before emitting:** demand fails to bound already-allocated memory. Read by demand in bounded chunks.
- **Connecting push sources with unbounded queues:** adapters accumulate data when subscribers are slow. Bound queues with overflow policies.
- **Ignoring operator prefetch:** total buffers exceed downstream demand. Measure every stage.
- **Treating `onComplete` as async workers finished:** workers may remain in-flight. Wait for upstream terminal and zero in-flight workers.
- **Closing shared sources when one subscriber cancels:** breaks other subscribers. Track references/registrations for shared sources.
- **Treating demand as broker ack:** emitted items are not necessarily durably processed. Ack post-processing per contract.
- **Letting exceptions escape `onNext`:** publishers lack clear application error policies. Catch, cancel, and handle errors.

## 26. Design checklist

- Does the subscriber request finite amounts instead of unbounded demand?
- Is demand tracked by items, with separate byte/chunk limits enforced?
- Does the publisher guarantee never emitting beyond outstanding demand?
- Does `request(n)` use saturating arithmetic and handle `n <= 0` properly?
- Does every async stage have worker count, queue, and prefetch bounds?
- Is demand replenished only after consumers finish and release resources?
- Does cancellation propagate to sources, child futures, and task queues?
- Do resource owners clean up files/sockets/cursors/buffers exactly once?
- Do delivered items have clear ownership contracts?
- Are cancel/`onNext`/request races handled thread-safely?
- Do push sources support pause/resume or bounded overflow policies?
- Do `onComplete`/`onError` await or cancel in-flight workers per policy?
- Does multicast bound per-subscriber queues and shared source lifecycles?
- Are broker acks separated from demand and tied to processing completion?
- Do metrics cover queue items/bytes, in-flight, prefetch, cancel cleanup, and overflow?
- Have protocol compliance, cancellation races, source cleanup, and soak tests been verified?

## 27. Conclusion

In Flow and Reactive Streams, demand is the number of items a subscriber permits a publisher to emit next; `request(n)` accumulates demand and `cancel()` signals the subscriber wants no more items. Finite demand throttles producers, but it does not automatically cap bytes, workers, prefetch, or internal queues. Therefore, pair demand windows with bounded executors, queue capacities, chunk sizes, and byte budgets.

Cancellation likewise does not halt all work instantly. Publishers must stop sources and clean up resources they own; subscribers must manage child tasks and received items; each side releases buffers/leases only after the last consumer stops using them. For unpausable push sources, adapters need bounded queues and clear overflow policies. During testing and operations, measure outstanding demand, in-flight items, queue bytes, prefetch, and post-cancel cleanup times to confirm backpressure genuinely protects runtime resources.
