# Non-Compliant Sources and Consequences for Consumers

In Reactive Streams, a Publisher and Subscriber coordinate through a contract of signals and data demand. This contract allows independently written components to be connected into a pipeline: the Subscriber requests the number of elements it is ready to receive, the Publisher emits data according to that demand, and then terminates with completion or an error. If a source does not comply with the contract, downstream operators may receive data at the wrong pace, signals out of order, or invalid termination states. The consequences can manifest as lost data, duplicate processing, hard-to-trace bugs, hung pipelines, or resource exhaustion.

This topic belongs to the **Signal Contract** chapter of REACTIVE_PROGRAMMING. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; followed by hands-on practice with Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. Understanding how to recognize contract-violating sources helps evaluate the reliability of adapters, integration libraries, and custom Publisher implementations.

## The contract exists to protect the consumer

A Subscriber does not need to know whether a Publisher uses a socket, callback, queue, dedicated thread, or timer to produce data. The Subscriber relies solely on the agreed communication rules:

- The Publisher calls `onSubscribe` before any other signals and provides a `Subscription` so the Subscriber can control demand or cancel.
- The Subscriber calls `request(n)` to request up to `n` additional elements; accumulated demand governs how many `onNext` calls the Publisher is allowed to emit.
- The Publisher emits signals serially for a given subscription. Signals must not be invoked concurrently in a way that breaks ordering.
- The Publisher terminates with at most one terminal signal: `onComplete` or `onError`. After a terminal signal, no more `onNext` or another terminal signal may be emitted.
- An `onNext` element must not be `null`; an error delivered via `onError` must be a valid Throwable object.
- When the Subscriber calls `cancel`, the Publisher must stop emitting data for that subscription after handling in-flight signals in a contract-compliant manner.

These are the core rules for understanding the examples in this lesson. Reactive Streams also specifies details regarding thread safety and the behavior of `request`/`cancel`. When implementing a Publisher, consult the full specification rather than merely imitating the callbacks seen in a simple example.

### Demand is the limit on how much data may be emitted

Suppose the Subscriber requests only one element:

```text
Subscriber                 Publisher
    |                          |
    |------ request(1) ------->|
    |<------- onNext(A) -------|
    |                          |  Must not emit B unrequested
```

The Publisher may emit fewer elements than requested, for instance emitting one element and completing. However, if current demand is only one, the Publisher must not emit two elements. `request(n)` specifies the number of additional elements the Subscriber allows to be emitted, not an optional hint that the Publisher can ignore when the source has plenty of data.

When `request` receives a non-positive value, that is an invalid request under Reactive Streams. A spec-compliant Publisher must signal an error to the subscription rather than treating zero or negative numbers as valid demand. Demand can be requested multiple times; the Publisher must accurately track total remaining demand and never emit beyond that limit.

## Common types of violations

Sources prone to violations often sit at integration boundaries: adapters over callback libraries, wrappers around legacy APIs, hand-written Publishers, or bridges between an event bus and Reactor. Standard Publishers and operators in Reactor are built to comply with the contract; bugs typically appear when integration code manually manages callbacks, threads, and queues.

| Violation | Manifestation | Consequences for the Subscriber |
|---|---|---|
| Emitting beyond demand | Subscriber only requested one, yet receives multiple `onNext` calls | Breaks backpressure assumptions; downstream queues or buffers may grow, data may be dropped, or errors may be raised depending on the adapter |
| Concurrent signal emission | Multiple threads call `onNext` on one subscription without serialization | Callbacks may overlap, shared state suffers data races, and observed ordering becomes unreliable |
| Incorrect `onSubscribe` invocation | Called multiple times or `onNext` emitted before `onSubscribe` | Subscriber may fail to manage the subscription, request, or cancel; the source may create duplicate subscriptions |
| Invalid termination | Calling both `onComplete` and `onError`, calling terminal signals multiple times, or continuing `onNext` after termination | Downstream receives out-of-protocol signals; late errors may be ignored or logged as dropped errors |
| Emitting `null` | Calling `onNext(null)` | Violates the contract; typically results in a `NullPointerException` at the validation boundary or during processing |
| Ignoring cancellation | Continuing to produce and emit data after the Subscriber cancels | Wastes CPU, connections, and memory; unneeded callbacks or side effects keep running |
| Unexpectedly never terminating | A finite source fails to send `onComplete`/`onError` once work is done | Subscriber waits indefinitely; resources tied to the subscription may be held open |

Not every non-terminating stream is a violation. A Publisher can validly emit indefinitely or emit no signals at all, provided that behavior matches the source's semantics and the contract. For example, `Flux.never()` intentionally emits no `onNext`, `onComplete`, or `onError`. A violation is determined only when actual behavior contradicts the protocol or the source's guarantees.

## Consequences when a Publisher emits beyond demand

Backpressure enables a Subscriber to throttle the amount of data requested. If a Publisher ignores demand and keeps emitting, downstream components can no longer rely on that limit to control load. An operator may have to queue data while the consumer is not ready; if the emission rate exceeds the processing rate for a prolonged time, queues can grow to consume excessive memory or trigger `OutOfMemoryError`.

Depending on the adapter and operators at the boundary, excess elements may be detected and turned into an error, dropped, buffered, or expose unexpected behavior. Do not rely on an accidental outcome like "the consumer still received all the data" to conclude that a Publisher is compliant. Once a source violates the protocol, the behavior of components relying on that protocol is no longer guaranteed.

Example of how to read the situation:

```text
Initial demand: request(1)

Subscriber  ---------------- request(1) ----------------> Publisher
Subscriber  <---------------- onNext(A) ----------------- Publisher
Subscriber  <---------------- onNext(B) ----------------- Publisher
                                      ^
                                      Violation: B exceeds demand
```

If both `A` and `B` are placed into a queue, processing latency can increase. If the adapter chooses to signal an error, the pipeline terminates outside business expectations. If the adapter drops `B`, the application may lose an important event. Therefore, the proper fix starts by correcting the source or defining an explicit policy at the adapter, rather than assuming downstream will automatically recover from every violation.

## Consequences when signals are not serialized

Reactive Streams requires signals sent to a Subscriber to be serialized. This does not mean every signal must execute on the same thread; signals may be emitted from different threads, but invocation order must maintain proper sequential ordering without overlapping.

Consider an event bus invoking listeners from two threads. If an adapter directly forwards each callback into `sink.next(event)` without ensuring serialization matching the source model, two callbacks can race. A consumer accumulating state or writing to a mutable object may observe race conditions. Logs may display different orderings across runs, making bugs difficult to reproduce.

```text
Thread A:  ---- onNext(A) starts -------- finishes
Thread B:       ---- onNext(B) starts -------- finishes
                         ^
                         Two callbacks overlap
```

The issue is not solved merely by switching downstream to another scheduler. The boundary receiving callbacks must ensure signals are serialized before emitting into the pipeline. If the source can invoke callbacks concurrently, use a sink/adapter designed for multiple producers or a serializing queue; if the source permits only one producer, document and enforce that assumption.

## Consequences of invalid terminal signals

`onComplete` and `onError` are mutually exclusive ways for a subscription to terminate. Once either has been sent, the Publisher must not send further data or another terminal signal. If a Publisher emits `onComplete` and then sends `onError`, the Subscriber may already have released resources after completion; the late error no longer has a valid place in the stream. The framework may record that error as dropped to avoid corrupting an already terminated stream.

Similarly, `onNext` after `onComplete` is an out-of-protocol signal. A consumer might have already committed a transaction, closed a file, or sent a response to a client; late data might go unprocessed or trigger unintended side effects if an adapter lets the callback proceed.

If `onSubscribe` is called twice, the Subscriber may receive two subscriptions for a single logical subscription. If both receive requests, the source risks generating duplicate data or side effects. If a Publisher emits data before `onSubscribe`, the Subscriber has not yet had a chance to establish demand or cancellation. This is a protocol-boundary bug, not something that can be fixed with a downstream `map`.

## Cancellation is part of the resource lifecycle

Subscribers commonly cancel when a user leaves a screen, an HTTP request closes, a timeout expires, or enough results have been obtained. A Publisher must respect cancellation and stop work as soon as feasible. For callback-based sources, the adapter must remove the listener; for polling sources, it must stop periodic tasks; for file or socket readers, it must close the corresponding resources.

Cancellation is not necessarily an instantaneous synchronous boundary. A callback that has already started or a signal currently being emitted may race with the cancel operation. Consumer design should tolerate in-flight signals arriving at the time of cancellation, while the Publisher must stop producing and emitting new data after processing the cancel. Do not treat cancel as an `onComplete` signal; a Subscriber does not need to wait for a terminal signal to confirm it has cancelled.

A well-behaved adapter binds listener lifecycle to subscription lifecycle. Conceptual example:

```java
Flux<Event> events = Flux.create(sink -> {
    EventListener listener = sink::next;
    eventSource.addListener(listener);

    sink.onDispose(() -> eventSource.removeListener(listener));
});
```

When the subscription is disposed/cancelled, the `onDispose` callback removes the listener so the source stops holding a reference to the consumer. This example assumes `eventSource` exposes corresponding listener registration and removal APIs; real systems must also pick an appropriate overflow strategy if callback rates exceed consumption capacity. If the source invokes listeners from multiple threads, the adapter must also ensure signal emission matches producer characteristics.

## Distinguishing a non-compliant source from a slow consumer

A slow Subscriber is not automatically a contract violation. That is the exact scenario backpressure is designed to handle: the Subscriber requests data at its own capacity. A compliant Publisher can slow down, wait for demand, or emit only when data is ready.

Likewise, a source emitting quickly at an external pace can still be valid if the adapter applies an ingestion policy aligned with the protocol. Problems arise when the adapter emits beyond demand, buffers data without bound, or silently drops data that business logic requires keeping. Keep these distinct:

| Situation | Is it inherently a violation? | How to handle |
|---|---|---|
| Subscriber requests small amounts due to slow processing | No | Let the Publisher honor demand; measure latency and throughput |
| Compliant source emits fewer elements than demand and completes | No | Handle the terminal signal normally |
| Continuous source sends no terminal signal | No, if that is its documented semantics | Manage timeouts, cancel, and subscription lifecycle |
| Adapter emits more `onNext` calls than demand | Yes | Fix the adapter or Publisher; test protocol compliance |
| Concurrent callbacks turned into overlapping signals | Yes, if serialization is broken | Serialize at the producer boundary |
| Buffer grows continuously because consumer is slow | Not enough by itself to conclude source violation | Set bounds, an overflow policy, and monitor load |

## How to build a safe adapter

When converting a callback or event listener API into a `Flux`, make clear decisions on the following points:

1. **Producer count:** does the source invoke callbacks from one thread or multiple threads? If multiple threads, the adapter must handle concurrent emission.
2. **Slow-consumer policy:** bounded buffer, drop oldest, drop newest, or signal error? The policy must fit business semantics.
3. **Lifecycle:** when the subscription is cancelled, which listeners, timers, sockets, or background tasks need to be torn down?
4. **Source errors:** how are callback exceptions or connection failures converted into `sink.error`? Is single-termination guaranteed?
5. **Emitted values:** can payloads be null? If a legacy API uses null to represent "no data," the adapter must convert it to an explicit representation such as `Optional`, a dedicated status event, or skip it according to business rules.
6. **Demand:** does the source truly support pull/demand? If the source is push-only, the adapter needs a bounded buffer/overflow policy rather than pretending `request(n)` throttles an external device.

In Reactor, `Flux.create` is generally suited when callbacks can arrive from multiple threads; `Flux.push` is intended for single-producer signal emission. Choosing the right sink reflects source characteristics. Overflow strategies such as `BUFFER`, `DROP`, `LATEST`, or `ERROR` are adapter ingestion policies; they do not turn an already protocol-violating Publisher into a compliant one. Unbounded `BUFFER` can exhaust memory, while `DROP`/`LATEST` are suitable only if business logic tolerates losing or superseding events.

## Testing to uncover false assumptions

Pipeline tests should verify both data and lifecycle: element counts received, order, terminal signals, cancellation behavior, and behavior when the source emits rapidly. `StepVerifier` helps express clear expectations about demand and terminal signals. `TestPublisher` from Reactor Test can create test sources—including non-compliant modes for specific violation types—to check whether adapters and consumers depend on incorrect behavior.

Example of testing normal demand:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandContractTest {
    @Test
    void emitsOnlyAsRequestedAndThenCompletes() {
        Flux<Integer> source = Flux.range(1, 3);

        StepVerifier.create(source, 0)
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(2)
            .expectNext(2, 3)
            .verifyComplete();
    }
}
```

The verifier starts with zero demand, requests one element, and then requests two more. The test confirms that a finite source emits strictly according to demand and sends `onComplete` after the final element. This tests a compliant source's behavior; when testing an adapter against misbehaving sources, write dedicated test cases with a non-compliant `TestPublisher` and assert the guarantees the application must uphold—such as no duplicate side effects or no retained listeners after cancellation.

Do not write tests assuming Reactor will automatically fix every violation or always convert them into the exact same exception. Outcomes depend on the violation point, adapter, operators, and consumer implementation. The goal of testing is to detect non-compliant sources/adapters and validate the chosen defensive policy.

## Investigation workflow when suspecting a Publisher violation

When you observe duplicated elements, signals arriving after pipeline termination, or abnormal memory growth, narrow down the issue in order:

1. Identify the root Publisher and any adapters sitting between the source and the pipeline.
2. Record `onSubscribe`, `request(n)` calls, `onNext`, terminal signals, and `cancel` at the source boundary.
3. Compare the number of emitted elements against total demand received.
4. Check whether callbacks can execute concurrently or invoke terminal signals multiple times.
5. Check whether listeners/background tasks are torn down upon cancel or dispose.
6. Create a minimal test reproducing the violation using a test Publisher or `TestPublisher`, then verify the fix at the source.

Logs should include subscription/request ID, thread name, element sequence number, and termination status. Avoid logging sensitive payloads or full high-throughput data; counters and timestamps are usually enough to identify whether a source emits beyond demand or emits concurrently.

## Common misconceptions

**Assuming `Flux.from(publisher)` fixes every protocol-violating Publisher.** `Flux.from` adapts a Publisher to a Reactor type so operators can be used; it cannot infer business semantics to repair every source protocol violation.

**Using a buffer to hide a source emitting beyond demand.** A buffer can absorb rate differences up to a limit, but an unbounded buffer risks exhausting memory. If the source violates the protocol, fix the source or adapter and select an intentional overflow policy.

**Assuming cancel is synonymous with complete.** Cancel is a request from the Subscriber; complete is a terminal signal from the Publisher. Cancellation does not require emitting `onComplete` as confirmation.

**Treating every late callback as a violation.** A callback that started before cancellation may be finishing up. Distinguish in-flight signals from a source continuing to produce new data after processing cancellation.

**Blaming a slow consumer as a Publisher bug.** A slow consumer is a normal situation. Only when the source emits beyond demand or breaks signal rules is it a contract violation.

## Self-check

1. A Subscriber calls only `request(1)`, yet the Publisher emits two `onNext` signals. Which rule is violated and what consequences can downstream face?
2. Why can two threads calling `onNext` on the same Subscriber corrupt shared state even if each individual element is valid?
3. A Publisher calls `onComplete` and then continues calling `onNext`. Why can the Subscriber not treat the late element as normal data?
4. A Subscriber cancels, yet a callback source keeps its listener registered and continues producing events. What lifecycle mechanism does the adapter need to add?
5. When is `BUFFER`, `DROP`, or `LATEST` a reasonable policy for a push-only source? Why do they not replace Reactive Streams compliance?
6. Does a Publisher that never terminates necessarily violate the contract? Give one valid case and one case the application needs to investigate.

When you inspect demand, signal ordering, terminal signals, and the cancellation lifecycle at the source boundary, you can identify which Publisher is violating the contract, accurately assess the impact on consumers, and build adapters with clear load, error, and resource-cleanup policies.
