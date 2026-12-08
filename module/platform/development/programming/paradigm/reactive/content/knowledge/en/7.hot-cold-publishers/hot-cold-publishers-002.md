# Hot Publishers: Data Exists Independently of Subscription Time

In reactive programming, a data source can begin emitting events according to its own lifecycle. Events may occur even when no Subscriber is currently subscribed. When a Subscriber joins later, it typically observes only events emitted from the time it joins onward. This is the core characteristic of a **hot publisher**.

This lesson belongs to the **Hot and Cold Publishers** chapter of the **REACTIVE_PROGRAMMING** module. The module helps learners think in terms of asynchronous event streams, understand the Reactive Streams Publisher–Subscriber contract and backpressure, and practice Mono, Flux, operators, and pipeline testing in Java. With hot publishers, it is essential to understand the emission lifecycle, subscription timing, and event retention policy.

## How Does a Hot Publisher Work?

With a hot publisher, data generation does not depend on individual subscriptions. The source may receive data from an external system or a running process, then emit that data to currently attached Subscribers. Subscribing merely connects the Subscriber to the ongoing event stream.

Imagine an order status tracking service. The service receives events from the order processing system and emits state changes sequentially:

1. The order is created.
2. The order is paid.
3. The order is handed over to the carrier.

If a monitoring screen subscribes after the order-created event has already been emitted, the screen may receive only the payment and handover events. Subscribing does not cause the source to replay the order-created event, unless the source has a policy for storing and replaying history.

A hot publisher typically has the following characteristics:

- The data source has its own lifecycle and can emit when no Subscriber is present.
- Multiple Subscribers can observe the same ongoing event stream.
- Late-subscribing Subscribers may miss already emitted elements.
- Each Subscriber does not necessarily receive the same history; the outcome depends on subscription timing and replay policy.
- Subscribing does not automatically create an independent execution of the source.

The last point distinguishes hot publishers from cold publishers. With a cold publisher, each subscription usually starts a new execution and the Subscriber receives the stream from the beginning. With a hot publisher, the source may already be active before the Subscriber subscribes.

## Subscription Timing Determines What a Subscriber Observes

Suppose a hot source emits events A, B, and C in chronological order. The first Subscriber subscribes before A; the second Subscriber subscribes after B but before C.

~~~mermaid
sequenceDiagram
    participant P as Hot Source
    participant S1 as Subscriber 1
    participant S2 as Subscriber 2
    S1->>P: subscribe
    P-->>S1: A
    P-->>S1: B
    S2->>P: subscribe
    P-->>S1: C
    P-->>S2: C
~~~

Subscriber 1 observes A, B, and C. Subscriber 2 observes only C. There is no protocol error when Subscriber 2 does not receive A and B: those elements were emitted before this Subscriber joined.

However, you should not conclude that every hot publisher discards history. "Hot" describes the independence between data emission and subscription timing. Retaining history is a separate policy. A hot source may:

- Emit only to currently connected Subscribers without storing history.
- Keep a number of the most recent elements for new Subscribers to receive.
- Keep full history within configured bounds.
- Persist data in an external system and allow reading again by offset or timestamp.

Therefore, when designing the contract of a hot stream, clearly specify whether new Subscribers receive live data from the present moment or also receive historical data.

## Creating a Hot Publisher with Sinks in Project Reactor

In Project Reactor, **Sinks** provide an API for application code to proactively emit signals. A Sink can expose a Publisher via **asFlux()** or **asMono()**. For multi-element event streams, **Sinks.Many** can be used.

The example below creates a multicast source. Connected Subscribers observe emitted events together; a Subscriber that subscribes later does not automatically receive events emitted prior to subscription time:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

Sinks.Many<String> orderEvents =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<String> liveOrders = orderEvents.asFlux();

Disposable first = liveOrders.subscribe(
    event -> System.out.println("Screen A: " + event)
);

orderEvents.tryEmitNext("ORDER_CREATED").orThrow();

Disposable second = liveOrders.subscribe(
    event -> System.out.println("Screen B: " + event)
);

orderEvents.tryEmitNext("ORDER_PAID").orThrow();

first.dispose();
second.dispose();
~~~

Timeline of the example:

| Time | Event | Screen A | Screen B |
|---|---|---|---|
| A subscribes | None yet | Connected | Not connected |
| Source emits | ORDER_CREATED | Receives event | Not received |
| B subscribes | None yet | Connected | Connected |
| Source emits | ORDER_PAID | Receives event | Receives event |

Calling **asFlux()** creates a Publisher view for other components to subscribe to. Calling **tryEmitNext** is the actual action of emitting an event. These two operations separate the role of the emitter from the consumer: the emitting component holds the Sink, while receiving components only need the Flux.

In real applications, the emitter may sit inside an adapter receiving callbacks from a WebSocket, message broker, sensor, or event API. The adapter turns each received event into an emission through the Sink. Downstream business layers simply subscribe to the exposed Flux.

## Replay Policy: Do Late Subscribers Receive History?

A hot source may need to retain data so new Subscribers do not miss important information. Reactor provides replay sinks for this purpose.

The following example retains at most the two most recent events:

~~~java
Sinks.Many<Integer> replaySink = Sinks.many().replay().limit(2);
Flux<Integer> replayingEvents = replaySink.asFlux();

replaySink.tryEmitNext(10).orThrow();
replaySink.tryEmitNext(20).orThrow();
replaySink.tryEmitNext(30).orThrow();

StepVerifier.create(replayingEvents)
    .expectNext(20, 30)
    .then(() -> replaySink.tryEmitNext(40).orThrow())
    .expectNext(40)
    .thenCancel()
    .verify();
~~~

When the Subscriber begins subscribing, the Sink replays the two most recent elements, 20 and 30, and then continues emitting the new event, 40. The source is still a hot source because emitting 10, 20, and 30 occurred before the Subscriber subscribed. Replay merely adds a policy for storing and replaying a portion of history.

Several common options:

| Source Type | Behavior for Late-Subscribing Subscribers | When Appropriate |
|---|---|---|
| Multicast without replay | Receives only new events during connection | Live status, instant notifications |
| Count-bounded replay | Receives a number of the most recent events | Dashboards needing recent state |
| Time-bounded replay | Receives events within a time window | Update streams with a short history window |
| External storage outside emitter | Can reread by offset or timestamp if supported by the system | Event logs, message brokers, transaction history |

The replay policy must be chosen according to business requirements and memory cost. Keeping full history in memory can cause memory to grow continuously for long-running sources. For large histories or recovery after application restarts, consider dedicated storage or a message broker.

## Combining Hot Behavior with Flux and ConnectableFlux

A cold Publisher can be converted into a shared stream using Reactor operators. For example, **publish()** creates a **ConnectableFlux**: the source does not start emitting merely because Subscribers attach; calling **connect()** initiates data emission to the connected Subscribers.

~~~java
ConnectableFlux<Long> sharedClock =
    Flux.interval(Duration.ofMillis(500)).publish();

sharedClock.subscribe(value ->
    System.out.println("Clock A: " + value)
);

sharedClock.subscribe(value ->
    System.out.println("Clock B: " + value)
);

sharedClock.connect();
~~~

Both Subscribers receive ticks from a single run of the source. If another Subscriber subscribes after the connection is already active, that Subscriber joins the running stream and does not automatically receive earlier ticks.

You can use **autoConnect(n)** to automatically connect once enough Subscribers are present:

~~~java
Flux<Long> sharedAfterFirstSubscriber =
    Flux.interval(Duration.ofMillis(500))
        .publish()
        .autoConnect(1);
~~~

With a threshold of 1, the first subscription triggers the connection. Subsequent Subscribers share the already running source. This is useful when you want to convert an initially cold source into a shared source that exhibits hot behavior once started.

**share()** is a concise option for sharing a source via ref-counting:

~~~java
Flux<Long> shared = Flux.interval(Duration.ofMillis(500)).share();
~~~

Unlike a connection kept open indefinitely by **autoConnect**, ref-count can disconnect when the Subscriber count drops to zero and reconnect when a new Subscriber arrives. Therefore, a late-arriving Subscriber might join a new run if the source was disconnected. Choose the operator based on the desired lifecycle, especially when the source has side effects or high initialization cost.

## Backpressure and Slow Subscribers

A hot source can emit events at its own pace while a Subscriber processes slower than the emission rate. This is a situation that requires designing backpressure and an overload policy. The Reactive Streams contract allows a Subscriber to request elements via **Subscription.request(n)**; sources and operators must coordinate so Subscribers are not forced to receive more elements than requested.

With a buffered multicast Sink, elements can be held waiting for Subscriber demand. However, buffers have practical limits. If the emission rate remains higher than the consumption rate, the queue can fill up and subsequent emissions will fail. The application must inspect emission results, choose an appropriate capacity, and decide how to handle overload.

Different multicast policies in Reactor have distinct meanings:

| Policy | Behavior When a Subscriber Lacks Immediate Demand | Considerations |
|---|---|---|
| **onBackpressureBuffer()** | Buffers elements for Subscribers to consume as demanded | Must bound capacity and monitor buffer exhaustion risk |
| **directAllOrNothing()** | Delivers the event to none if any Subscriber is not ready to receive | Preserves synchronization across Subscribers, but one slow Subscriber affects the entire group |
| **directBestEffort()** | Delivers to Subscribers that have demand, dropping for unready Subscribers | Suitable when dropping events per slow Subscriber is acceptable |

For business events such as payments or order state transitions, dropping events may be unacceptable. In such cases, use bounded buffers, retry mechanisms, or durable upstream storage. For telemetry data or high-frequency UI updates, dropping older events or keeping only the latest value may be acceptable if business rules allow.

When emitting with a Sink, check the result of **tryEmitNext**:

~~~java
Sinks.EmitResult result = orderEvents.tryEmitNext("ORDER_SHIPPED");

if (result.isFailure()) {
    // Log the emission failure and apply an appropriate policy.
    System.err.println("Unable to emit event: " + result);
}
~~~

The result can indicate that the Sink has terminated, been cancelled, has a full buffer, has no Subscribers under the active policy, or encountered concurrent non-serialized emissions. This result should not be ignored in high-reliability systems. If multiple threads emit to the same Sink, serialize emissions or handle concurrent emission scenarios according to Reactor's API.

## Testing Subscription Timing and Replay

Testing hot sources should explicitly control the order of subscribe and emit actions. **StepVerifier** can trigger emission actions after the Subscriber has subscribed:

~~~java
Sinks.Many<Integer> liveSink =
    Sinks.many().multicast().onBackpressureBuffer();

StepVerifier.create(liveSink.asFlux())
    .then(() -> liveSink.tryEmitNext(1).orThrow())
    .expectNext(1)
    .then(() -> liveSink.tryEmitNext(2).orThrow())
    .expectNext(2)
    .thenCancel()
    .verify();
~~~

This test verifies that the Subscriber receives elements emitted during its subscription. To test replay policy, you can emit data before creating StepVerifier:

~~~java
Sinks.Many<Integer> history =
    Sinks.many().replay().limit(2);

history.tryEmitNext(1).orThrow();
history.tryEmitNext(2).orThrow();
history.tryEmitNext(3).orThrow();

StepVerifier.create(history.asFlux())
    .expectNext(2, 3)
    .thenCancel()
    .verify();
~~~

The expected result proves that a late Subscriber receives the two most recent elements according to the replay policy. The two tests describe two different contracts: live multicast observes ongoing events, whereas a replay sink additionally supplies a slice of history.

## Questions to Answer When Designing a Hot Publisher

Before introducing a hot publisher into an application, determine:

1. Who owns the source's lifecycle, and what causes the source to start or terminate?
2. Can events be emitted when there are no Subscribers?
3. Should late-subscribing Subscribers receive data from the present moment or also history?
4. If history is needed, how many elements or for how long should it be retained? Does history need to survive application restarts?
5. When a Subscriber is slow, does the system buffer, reject, drop events, or persist them for later processing?
6. When an emission error occurs or the source terminates, how do Subscribers and the emitting component handle that state?

Hot publishers are useful when multiple components need to observe the same ongoing stream of events, such as order statuses, real-time notifications, sensor data, or UI updates. Clearly understanding subscription timing and replay policies helps avoid assuming that every Subscriber receives the entire history. Combining those choices with backpressure, buffer limits, and emission-order testing helps reactive pipelines operate reliably.
