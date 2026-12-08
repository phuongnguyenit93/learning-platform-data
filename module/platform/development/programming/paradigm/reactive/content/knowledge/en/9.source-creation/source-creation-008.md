# Handling Concurrent Emissions and Failed Emit Results

A reactive source can receive data from multiple callbacks, threads, or independent components. For example, a service aggregating events from multiple network connections, or an adapter receiving concurrent callbacks from a legacy Java library. If multiple producers emit into a shared source simultaneously, signal ordering and validity must be controlled. Emission can also fail because the source has already terminated, was cancelled, has no subscriber, or has no remaining capacity.

In Reactor, `Sinks.Many<T>` provides an active emission API and returns explicit outcomes via `Sinks.EmitResult`. Understanding these results helps you choose how to serialize, retry, or handle rejected events without silently losing data. This is part of source creation in Reactive Programming: a source must uphold the signal contract, coordinate with backpressure, and terminate cleanly.

## 1. Why Must Concurrent Emission Be Managed?

Suppose two threads emit events into the same sink:

```java
Sinks.Many<Event> sink = Sinks.many().multicast().onBackpressureBuffer();
Flux<Event> events = sink.asFlux();

// Two producers may run concurrently.
producerA.execute(() -> sink.tryEmitNext(eventA));
producerB.execute(() -> sink.tryEmitNext(eventB));
```

Both emit calls can hit the same sink at the same time. Because the sink requires signals to be emitted sequentially, one call may succeed while the competing call receives `FAIL_NON_SERIALIZED`. This result indicates that the current emission was rejected because another emission is in progress; it does not mean the sink accepted both events.

Reactor Sinks are designed to detect certain concurrent calls and report an emit failure instead of silently producing an invalid signal sequence. This lets the application decide explicitly how to coordinate producers. Never assume every sink automatically queues all concurrent calls or that ordering across producers is deterministic.

## 2. Creating a Sink and Checking Emit Results

A `Sinks.Many<T>` serves both as the emission point for producers and as a publisher for subscribers to receive data:

```java
Sinks.Many<Event> sink = Sinks.many().multicast().onBackpressureBuffer();
Flux<Event> eventStream = sink.asFlux();

Sinks.EmitResult result = sink.tryEmitNext(new Event("order-created"));

if (result != Sinks.EmitResult.OK) {
    log.warn("Không phát được sự kiện: {}", result);
}
```

`asFlux()` exposes the publisher view for downstream. Producers call `tryEmitNext` to emit an element and receive the result immediately. This style is useful when the application wants to decide the policy for each emission.

Termination methods such as `tryEmitComplete()` and `tryEmitError(error)` also return an `EmitResult`. A sink can terminate only once. After it has completed or errored, subsequent emissions cannot continue that signal sequence.

## 3. Meanings of `EmitResult` Values

Common results should be handled according to their cause:

| Result | Meaning | Common handling approach |
| --- | --- | --- |
| `OK` | Signal was accepted by the sink | No retry needed |
| `FAIL_NON_SERIALIZED` | Another emit call is contending; this operation was not accepted | Serialize producers or perform bounded retries |
| `FAIL_TERMINATED` | Sink already terminated with complete or error | Stop emitting to that sink; transition to a new lifecycle/source if business rules allow |
| `FAIL_CANCELLED` | Sink or stream has been cancelled | Stop producer or release related resources |
| `FAIL_OVERFLOW` | Sink buffer cannot accept more elements | Apply backpressure, slow down, persist durably, or apply an explicit overflow policy |
| `FAIL_ZERO_SUBSCRIBER` | The sink variant has no subscriber to receive and does not buffer in that state | Wait for a subscriber, store events elsewhere, or choose a sink with an appropriate buffering policy |

Results can depend on the sink type and subscription state. For instance, `multicast().onBackpressureBuffer()` has its own buffering policy, whereas direct multicast variants may reject emissions when no subscriber is attached. Therefore, do not treat `FAIL_ZERO_SUBSCRIBER` as something that always happens or never happens across all `Sinks.Many` variants.

Do not lump every non-`OK` result into a single generic retry. `FAIL_NON_SERIALIZED` is typically transient contention between producers. `FAIL_TERMINATED` and `FAIL_CANCELLED` are lifecycle states; retrying on the same sink cannot revive it. `FAIL_OVERFLOW` requires addressing consumption rate or capacity. `FAIL_ZERO_SUBSCRIBER` requires deciding whether to retain data for later delivery.

## 4. Handling Results with `tryEmitNext`

With `tryEmitNext`, the producer inspects the result and chooses an action. A handler pattern can separate each failure type:

```java
void publish(Event event) {
    Sinks.EmitResult result = sink.tryEmitNext(event);

    switch (result) {
        case OK -> { }
        case FAIL_NON_SERIALIZED -> retryQueue.offer(event);
        case FAIL_OVERFLOW -> durableQueue.store(event);
        case FAIL_ZERO_SUBSCRIBER -> pendingEvents.offer(event);
        case FAIL_TERMINATED, FAIL_CANCELLED -> stopProducer();
    }
}
```

This is an illustrative policy skeleton; `retryQueue`, `durableQueue`, and `pendingEvents` must be implemented according to real requirements. If the system cannot afford to lose events, simply logging and dropping the item is not enough. The producer must retain the payload, report an error to the caller, or move the event to a durable queue.

In production code, centralize `EmitResult` interpretation into a dedicated helper so all producers follow the same policy. When possible, preserve the event ID and ordering metadata when placing a rejected event into a retry queue; that helps avoid duplicates and supports reconciliation.

## 5. Serializing Producers

The easiest approach to control is routing all emissions through a queue or a single-threaded executor. Multiple threads can submit work to the executor, while the sink is invoked only from one emitter thread:

```java
final class EventPublisher {
    private final Sinks.Many<Event> sink =
        Sinks.many().multicast().onBackpressureBuffer();
    private final ExecutorService emitter =
        Executors.newSingleThreadExecutor();

    Flux<Event> stream() {
        return sink.asFlux();
    }

    void publish(Event event) {
        emitter.execute(() -> {
            Sinks.EmitResult result = sink.tryEmitNext(event);
            if (result != Sinks.EmitResult.OK) {
                handleFailure(event, result);
            }
        });
    }

    void close() {
        emitter.execute(() -> sink.tryEmitComplete());
        emitter.shutdown();
    }
}
```

All emit and complete commands are queued onto the same executor, so execution order is serialized in task submission order. In a real application, define how to handle `RejectedExecutionException` if the executor is already shut down, how to await executor termination, and how to report failures when `tryEmitComplete()` does not succeed. If immediate shutdown is needed, coordinate stopping producers before emitting the terminal signal.

A shared lock around emit calls can also serialize access, but do not perform blocking I/O or lengthy work while holding the lock. Emitting can invoke downstream synchronously depending on the source and scheduler; holding a lock for too long can stall other producers or cause unpredictable interactions. A single-threaded executor or dedicated queue usually provides cleaner emission boundaries.

The order guaranteed by a queue is the order in which tasks enter the queue. If business rules require ordering by timestamp, sequence number, or transaction order across multiple sources, attach ordering metadata at the domain layer and sort/reconcile before emitting. Synchronization only serializes calls to the sink; it does not define desired business ordering across producers.

## 6. Retrying on `FAIL_NON_SERIALIZED`

If emit contention is short-lived, you can retry after the competing operation finishes. Reactor provides `Sinks.EmitFailureHandler` for `emitNext` methods:

```java
sink.emitNext(
    event,
    Sinks.EmitFailureHandler.busyLooping(Duration.ofMillis(100))
);
```

`busyLooping` retries on non-serialized failures within a bounded duration. Create a fresh handler for each emission; do not store and reuse a single busy-looping handler across multiple events. This approach can be useful when contention is brief and rare, though it consumes CPU while spinning and can increase latency under sustained contention.

If emission still fails after the timeout, `emitNext` reports failure via an exception. The caller must catch and handle that exception per application policy. Do not use long busy loops under high load or when producers contend continuously; prefer serialization via an executor or queue when multiple producers emit concurrently on a regular basis.

A custom handler can retry strictly on serialization conflicts:

```java
Sinks.EmitFailureHandler retrySerializationConflict =
    (signalType, emitResult) ->
        emitResult == Sinks.EmitResult.FAIL_NON_SERIALIZED;

sink.emitNext(event, retrySerializationConflict);
```

This handler allows unbounded retries if contention persists, so add a retry limit or deadline in production systems. Never return `true` for `FAIL_OVERFLOW`, `FAIL_TERMINATED`, or `FAIL_CANCELLED`; those outcomes are not resolved by repeating the same emit call.

## 7. Handling Overflow and Backpressure

`FAIL_OVERFLOW` indicates the sink cannot accept more elements under its current buffering policy. The usual cause is producers emitting faster than consumption or the buffer reaching capacity. Immediate retries do not solve the root cause while downstream has not requested or processed more data.

Common strategies include:

- **Slowing producers:** emit only when downstream has demand or when signaled to continue.
- **Bounded buffering:** set a maximum capacity and explicitly decide whether full means reject, drop oldest, or drop newest.
- **Durable storage:** route events to a broker or persistent queue when zero data loss is required.
- **Load limiting:** throttle producer count, batching, or concurrency so emission rate matches downstream capacity.

Do not replace a bounded buffer with an unbounded buffer merely to avoid `FAIL_OVERFLOW`. If producers remain faster than consumers, memory will grow until the system becomes unstable. Backpressure, memory bounds, and overload policies must be designed together.

## 8. Terminal Signals and Sink Lifecycle

When a source has no more data to emit, the producer can finish with `tryEmitComplete()` or report an error with `tryEmitError(error)`:

```java
Sinks.EmitResult completion = sink.tryEmitComplete();
if (completion != Sinks.EmitResult.OK) {
    log.warn("Không thể hoàn tất sink: {}", completion);
}
```

Once a sink has completed or errored, it cannot accept additional `onNext` signals. `FAIL_TERMINATED` indicates a producer is sending data into an already-terminated source. Do not build an infinite retry loop for this outcome. If the application needs a new emission session, create a new sink with a new lifecycle and publisher, and transition subscribers to the new source according to your design.

When a sink is cancelled, `FAIL_CANCELLED` likewise signals that the current emission lifecycle is no longer active. Producers should stop, release callbacks/listeners, or hand data over to the component owning the next session. Do not confuse `cancel` with `complete`: cancel typically comes from a subscriber or operator cancelling the subscription; complete is a terminal signal emitted by the source.

Data emissions and termination calls must also be coordinated. If one thread calls complete while another thread is emitting, one of the operations may fail due to contention or because the sink already terminated. Route `tryEmitNext`, `tryEmitError`, and `tryEmitComplete` through the same serialization mechanism to establish a clear termination order and prevent producers from emitting after shutdown.

## 9. Testing Emit Results and Terminal States

You can directly test `EmitResult` and downstream signals using `StepVerifier`. The example below uses a unicast sink to verify successful emission, completion, and rejection after a terminal signal:

```java
Sinks.Many<Integer> sink = Sinks.many().unicast().onBackpressureBuffer();

StepVerifier.create(sink.asFlux())
    .then(() -> assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(1)))
    .then(() -> assertEquals(Sinks.EmitResult.OK, sink.tryEmitComplete()))
    .expectNext(1)
    .verifyComplete();

assertEquals(
    Sinks.EmitResult.FAIL_TERMINATED,
    sink.tryEmitNext(2)
);
```

The subscriber subscribes when `StepVerifier` begins verification; emissions inside `then` happen after the subscription is established. After `tryEmitComplete`, element `1` is delivered downstream and the stream completes. Emitting `2` afterward therefore receives `FAIL_TERMINATED`.

To test concurrent producers, verify accepted event counts, rejected event counts, and retry/queue behavior. Do not merely check that no exception was thrown: a producer might have ignored failed results without causing the test to throw. For grace periods, timeouts, or schedulers, use virtual time and proper synchronization primitives so tests do not depend on arbitrary `Thread.sleep` calls.

## 10. Choosing an Emit Policy for Source Requirements

When a source has multiple producers, decide upfront how to serialize and how to handle each `EmitResult`. If producers can coordinate through a single-threaded executor, that is often the simplest way to maintain emission order. If contention is only transient, a bounded `EmitFailureHandler` may be appropriate. If buffers fill up, address rate and capacity. If the sink has terminated or been cancelled, producers must stop or switch to a new lifecycle. If there are no subscribers, choose explicitly between retaining data, waiting for subscribers, or rejecting events.

Never ignore results from `tryEmitNext`, `tryEmitComplete`, or `tryEmitError`. Each result tells you whether the sink accepted the signal and why an operation was rejected. Combining `EmitResult` checks, producer serialization, backpressure policies, and terminal signal management enables concurrent reactive sources to emit data safely under control in the Java ecosystem.
