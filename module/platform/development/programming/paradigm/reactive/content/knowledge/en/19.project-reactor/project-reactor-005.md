# Sinks.One, Sinks.Many, and Choosing an Emission Mechanism

In Project Reactor, many data sources are created from an existing Publisher, such as `Flux.range`, `Mono.fromCallable`, or a reactive client. Sometimes, however, data arrives from an external callback, another processing thread, or an action proactively triggered by the application. In those cases, the application needs a signal emission point to push data into a reactive pipeline.

Reactor provides the `Sinks` API family for this purpose. `Sinks.One` represents a single result, while `Sinks.Many` represents multiple elements. With `Sinks.Many`, you must also decide how to distribute to a single subscriber, multiple active subscribers, or late subscribers as well; and determine how to handle situations where downstream cannot keep up with the emitter.

This lesson belongs to the **Project Reactor** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the sinks in this lesson connect directly with Mono, Flux, operators, schedulers, error handling, and Java pipeline testing.

The code snippets use Project Reactor. Names like `orderService`, `eventBus`, or `Event` represent application components; add the corresponding imports and domain types when applying them to your project.

## Learning Objectives

After this lesson, you can:

- Explain the role of Sinks in bridging events from imperative code or callbacks into a reactive pipeline.
- Choose `Sinks.One` for a single result and `Sinks.Many` for a multi-element stream.
- Distinguish unicast, multicast, and replay.
- Choose buffered, direct, or history-retaining emission policies based on subscriber needs.
- Handle failed emissions, backpressure, and concurrent emissions.
- Test values, terminal signals, late subscribers, and emission failures with `StepVerifier`.

## 1. Sinks as a Bridge Between Application Code and Publisher

A Publisher usually describes how to produce data. For example, `Mono.fromCallable` calls a function when subscribed to, while `Flux.interval` emits data on a timed schedule. However, in some integrations, data is pushed into the application from outside:

- An SDK invokes a callback when a notification arrives.
- An imperative operation finishes and needs to pass its result into a reactive pipeline.
- Another component emits status events.
- A coordinator receives commands from multiple execution threads.

`Sinks` allows the application to proactively emit elements or terminal signals, and then exposes a Publisher view for reactive components to subscribe to:

~~~text
Callback / imperative code
          |
          | tryEmitNext / tryEmitValue
          v
       Sinks
          |
          | asFlux() / asMono()
          v
   Reactive pipeline
          |
          v
     Subscribers
~~~

The sink is where data is emitted, while `asFlux()` or `asMono()` provides the Publisher view for downstream. Creating a sink does not perform business processing on its own; subscribers only begin receiving signals when they subscribe.

Sinks are hot sources: elements are emitted at the moment the emit method is called. Subscribers that do not subscribe at the right time will not necessarily receive elements emitted earlier. Exceptions are sink types with a policy to store and replay history, such as replay.

## 2. Sinks.One: Emitting a Single Result

`Sinks.One<T>` fits when a task will produce at most one value. You can think of it as a bridge to complete a `Mono<T>` from a callback or another component:

~~~java
Sinks.One<Order> orderSink = Sinks.one();

Mono<Order> orderResult = orderSink.asMono();

// When the external task has a result:
Sinks.EmitResult result =
    orderSink.tryEmitValue(order);

if (result != Sinks.EmitResult.OK) {
    log.warn("Could not emit result: {}", result);
}
~~~

`asMono()` returns a Publisher representing the single result. When `tryEmitValue(order)` succeeds, the subscriber receives one element and then `onComplete`. Once a value is emitted, it cannot be replaced by a second value.

`Sinks.One` can also terminate without emitting a value:

~~~java
orderSink.tryEmitEmpty();
~~~

In that case, the Mono completes empty: the subscriber receives `onComplete` without receiving `onNext`. If the task fails, an error can be emitted:

~~~java
orderSink.tryEmitError(
    new IllegalStateException("Order not found")
);
~~~

The three outcomes have distinct meanings:

| Emission Method | Signals Received by Subscriber |
|---|---|
| `tryEmitValue(value)` | One `onNext(value)`, then `onComplete` |
| `tryEmitEmpty()` | `onComplete` without `onNext` |
| `tryEmitError(error)` | `onError(error)` |

A One sink accepts only one terminal outcome. After emitting a value, empty completion, or error, subsequent emissions cannot alter that outcome and typically return `FAIL_TERMINATED`.

### Example: Completing a Mono from a Callback

Suppose a payment library provides callbacks when a result is ready:

~~~java
Mono<PaymentResult> pay(PaymentRequest request) {
    Sinks.One<PaymentResult> sink = Sinks.one();

    paymentSdk.submit(
        request,
        result -> sink.tryEmitValue(result),
        error -> sink.tryEmitError(error)
    );

    return sink.asMono();
}
~~~

This example illustrates bridging a callback into a Mono. In a real application, you must consider cases where the SDK invokes the callback before a subscriber subscribes, timeout policies, request cancellation, and callbacks being invoked multiple times. `Sinks.One` can retain an emitted result so a subscriber arriving later still receives the terminal outcome, but canceling the downstream Mono does not automatically cancel the request in the SDK. To cancel the external task, connect cancellation to the SDK's cancel/dispose API.

If a callback might emit both success and error due to a design flaw or race condition, only the first valid emission is accepted. Check the `EmitResult` of emissions to detect late or duplicate callbacks.

## 3. Sinks.Many: Emitting Multiple Elements

`Sinks.Many<T>` fits when an application needs to emit multiple values over time. It exposes a Flux-shaped Publisher via `asFlux()`:

~~~java
Sinks.Many<Event> eventSink =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<Event> events = eventSink.asFlux();

Sinks.EmitResult result =
    eventSink.tryEmitNext(new Event("ORDER_CREATED"));

if (result != Sinks.EmitResult.OK) {
    log.warn("Failed to emit event: {}", result);
}
~~~

After emitting multiple elements, the application should send a terminal signal when the source is no longer active:

~~~java
eventSink.tryEmitComplete();
~~~

Or terminate with an error:

~~~java
eventSink.tryEmitError(
    new IllegalStateException("Event source stopped")
);
~~~

After `tryEmitComplete()` or `tryEmitError(...)`, the sink has terminated. New elements cannot continue to be emitted into the same sink. If a new emission session is needed, create a new sink and manage its lifecycle in the owning component.

### Distinguishing Sinks.One and Sinks.Many

| Characteristic | Sinks.One | Sinks.Many |
|---|---|---|
| Data element count | At most one | Unbounded by API model; practically needs resource bounds |
| Publisher view | `Mono<T>` via `asMono()` | `Flux<T>` via `asFlux()` |
| Termination | Value, empty, or error | Complete or error after zero or more elements |
| Use cases | One-time result, callback response | Events, notifications, status streams |
| History for late subscribers | Single terminated outcome can be observed | Depends on Many kind: unicast, multicast, or replay |

Do not choose a sink solely based on the number of values. Consider how many subscribers exist, when subscribers arrive, and what happens when a subscriber has no demand.

## 4. Choosing Sinks.Many Kind: unicast, multicast, and replay

Reactor divides `Sinks.Many` into three main groups based on how data is distributed.

### unicast: Single Subscriber Only

`unicast()` is for cases where only one subscriber consumes the stream. A queue can hold elements emitted before the subscriber subscribes or while the subscriber has no demand, depending on queue configuration:

~~~java
Sinks.Many<String> commands =
    Sinks.many().unicast().onBackpressureBuffer();

Flux<String> commandStream = commands.asFlux();
~~~

This kind fits a single worker or a consumer exclusively owning a command stream. If a second subscriber arrives, the sink rejects that subscription; do not use unicast when multiple components need to receive the same event.

The default queue can grow with pending data. If the source can emit faster than the consumer for an extended period, choose a bounded queue or another admission mechanism. Having a backpressure buffer on a sink does not mean unbounded memory is safe.

### multicast: Multiple Active Subscribers

`multicast()` distributes signals to multiple subscribers. A new subscriber usually only receives elements emitted after it subscribes; earlier elements are not replayed as history:

~~~java
Sinks.Many<Notification> notifications =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<Notification> stream = notifications.asFlux();
~~~

This kind suits live notifications for active components, such as multiple screens tracking order status. If a screen subscribes late, it does not automatically receive all previous notifications.

Multicast has multiple emission strategies to handle slow subscribers. Explicitly choose whether the sink will buffer data, require all subscribers to be ready, or drop data for subscribers without demand.

### replay: Replaying History to Late Subscribers

`replay()` stores part or all of the history as configured so that subscribers registering late can still receive it:

~~~java
Sinks.Many<StatusEvent> statusHistory =
    Sinks.many().replay().limit(20);

Flux<StatusEvent> statuses = statusHistory.asFlux();
~~~

With a limit of 20, the sink keeps at most the 20 most recent elements to replay to new subscribers. Older elements are evicted from history when the limit is exceeded.

Reactor can also configure replaying full history or time-bounded history depending on the overload. Full replay suits small, finite history; for long-lived sources, storing every element causes memory to grow over time. Choose a count or time limit suited to actual needs.

### Selection Table

| Kind | Subscriber Count | Late Subscribers | Typical Use Case |
|---|---|---|---|
| unicast | One | Receive data held in queue as configured | One worker consuming commands |
| multicast | Multiple active subscribers | Do not receive history before subscribing | Live notifications |
| replay | Multiple | Receive bounded history | Latest status or short history |

## 5. Choosing Emission and Backpressure Policy for Multicast

With multicast, subscribers can have different consumption speeds. One subscriber may process fast while another temporarily does not request more. The sink needs a policy for that situation.

### onBackpressureBuffer: Holding Elements for Subscribers

~~~java
Sinks.Many<Event> sink =
    Sinks.many().multicast().onBackpressureBuffer();
~~~

This policy buffers elements when subscribers lack demand. It suits cases where data must be retained for subscribers while still managing capacity. When the buffer can no longer accept data, emissions can fail with `FAIL_OVERFLOW`.

A buffer does not make a consumer faster. If a subscriber remains slow for a long time, queued data can grow and cause memory pressure. For important data, choose explicit bounds, an overflow policy, and clear error reporting instead of letting queues grow unchecked.

### directAllOrNothing: All or No Subscriber Receives

~~~java
Sinks.Many<Event> sink =
    Sinks.many().multicast().directAllOrNothing();
~~~

This direct strategy only emits an element when all current subscribers have demand. If even one subscriber is not ready, the emission is not delivered to any subscriber. This policy preserves per-emission consistency across subscribers, though one slow consumer can prevent the entire group from receiving new elements.

Use when all subscribers must observe the exact same set of events and the application can handle failed emissions, such as bounded retries or signaling congestion to the producer.

### directBestEffort: Emit to Ready Subscribers

~~~java
Sinks.Many<Event> sink =
    Sinks.many().multicast().directBestEffort();
~~~

This strategy emits the element to subscribers that currently have demand. Subscribers without demand may miss that element, while other subscribers still receive it. This is useful for telemetry or UI updates where some intermediate samples can be dropped.

Do not use `directBestEffort` for streams where every subscriber must receive every event, such as auditing or transaction processing.

### Comparing Multicast Strategies

| Strategy | Slow Subscriber | Impact on Other Subscribers | When Suitable |
|---|---|---|---|
| onBackpressureBuffer | Elements are buffered within limits | Can receive once demand returns | Need to retain data, with capacity and overflow policy |
| directAllOrNothing | Causes emission to fail if one subscriber lacks demand | No subscriber receives that element | All subscribers must stay synchronized on the same event set |
| directBestEffort | Drops element for subscriber lacking demand | Subscribers with demand still receive | Losing intermediate updates is acceptable |

Backpressure here is a contract between the sink and its subscribers. A sink does not automatically slow down an external callback if that callback does not know or follow demand. The producer must check the emission result and decide to buffer, retry, drop, or reject according to business policy.

## 6. Checking EmitResult Instead of Ignoring Emission Outcomes

The `tryEmit...` methods return `Sinks.EmitResult`. The result indicates whether the element or signal was accepted or why emission failed.

Common results:

| EmitResult | Meaning |
|---|---|
| `OK` | Signal was accepted |
| `FAIL_TERMINATED` | Sink previously received a terminal signal |
| `FAIL_OVERFLOW` | Cannot accept more elements under the buffer/backpressure policy |
| `FAIL_NON_SERIALIZED` | Concurrent emissions were not serialized |
| `FAIL_ZERO_SUBSCRIBER` | No eligible subscriber to receive the signal under the active strategy |
| `FAIL_CANCELLED` | Sink or consumption path was canceled |
| `FAIL_SUBSCRIBER_NOT_ALLOWED` | Sink type disallows additional subscribers, e.g. unicast already has a subscriber |

Specific cases depend on the sink kind and subscription state. Handle the outcomes that your chosen strategy can return, rather than assuming every `tryEmitNext` succeeds.

Example:

~~~java
Sinks.EmitResult result = eventSink.tryEmitNext(event);

switch (result) {
    case OK -> metrics.incrementEmitted();
    case FAIL_OVERFLOW -> metrics.incrementDroppedOrRejected();
    case FAIL_TERMINATED -> log.debug("Sink has terminated");
    case FAIL_NON_SERIALIZED -> log.warn("Concurrent emission not serialized");
    default -> log.warn("Emission failed: {}", result);
}
~~~

This switch demonstrates classifying results; verify the enum constants against your Reactor version and specific sink policy. If data is critical, do not merely log and ignore failures. You may need bounded retries, persistence to a durable queue, or returning an error to the emitter.

### tryEmit and emit

- `tryEmitNext`, `tryEmitValue`, `tryEmitComplete`, and `tryEmitError` return a result so the application decides the next step.
- The `emit...` methods additionally take an `EmitFailureHandler`, allowing you to define how certain emission failures are handled, such as retrying on concurrent emission contention.

For systems requiring tight control, `tryEmit...` is often easier to observe because the caller receives the result immediately. Whichever approach you choose, define clearly when the producer may retry and when it must reject data.

## 7. Concurrent Emissions from Multiple Threads

Sinks are designed to detect non-serialized emissions. If two threads call emit nearly simultaneously, one emission may fail with `FAIL_NON_SERIALIZED`. Detection prevents corrupting internal state, but does not automatically define business ordering for the application.

Three common approaches:

1. **Serialize the producer:** dispatch all emit calls through a single executor or event loop.
2. **Use a lock at the emission boundary:** ensure only one thread calls the sink at a time.
3. **Use an EmitFailureHandler with retry:** only when application policy allows retrying contention and within a time bound.

Example using a lock:

~~~java
private final Object emitLock = new Object();

void publish(Event event) {
    synchronized (emitLock) {
        Sinks.EmitResult result = eventSink.tryEmitNext(event);

        if (result != Sinks.EmitResult.OK) {
            handleEmitFailure(result, event);
        }
    }
}
~~~

The lock only serializes producers sharing `emitLock`. It must not be held while performing I/O or long-running work. If event ordering is a business requirement, establish ordering at the producer layer before calling the sink.

Do not use a sink without contention detection as a substitute for synchronization design. If using an unsafe variant, serialization responsibility rests entirely on the application.

## 8. Terminating a Sink and Lifecycle Management

A Many sink can emit many elements but has only one terminal termination. When the source no longer produces data, send complete or error:

~~~java
eventSink.tryEmitComplete();
~~~

Afterward, subsequent `tryEmitNext` calls cannot continue the stream and will fail. The terminal signal is also forwarded to subscribers according to the sink's rules.

Lifecycle principles:

- The component creating the sink must define who is responsible for terminating it.
- When a session or connection closes, emit complete or error at the right time.
- If a source is shared, do not let a single individual subscriber arbitrarily terminate a sink that other subscribers still depend on.
- To start a new session, create a new sink instead of trying to reuse a terminated sink.
- When a subscriber cancels, determine whether the external producer should stop or continue serving other subscribers.

Cancellation of one subscriber does not mean the sink has completed. For sources backed by an SDK or callback, tie the subscription lifecycle to unregistering or stopping the producer if the application owns that source.

## 9. Testing Sinks with StepVerifier

A sink can be tested like a regular Publisher. The key is controlling emission timing to verify that subscribers receive the right values and terminal signals.

### Testing Sinks.One

~~~java
Sinks.One<String> sink = Sinks.one();

StepVerifier.create(sink.asMono())
    .then(() -> assertEquals(
        Sinks.EmitResult.OK,
        sink.tryEmitValue("done")
    ))
    .expectNext("done")
    .verifyComplete();
~~~

The test subscribes first, then emits a value. The subscriber receives the value and completes.

You can test empty completion:

~~~java
Sinks.One<String> emptySink = Sinks.one();

StepVerifier.create(emptySink.asMono())
    .then(() -> assertEquals(
        Sinks.EmitResult.OK,
        emptySink.tryEmitEmpty()
    ))
    .verifyComplete();
~~~

No element is emitted, yet the Mono completes normally.

### Testing Sinks.Many unicast

~~~java
Sinks.Many<Integer> sink =
    Sinks.many().unicast().onBackpressureBuffer();

StepVerifier.create(sink.asFlux())
    .then(() -> {
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(1));
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(2));
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitComplete());
    })
    .expectNext(1, 2)
    .verifyComplete();
~~~

A single subscriber receives two elements and the completion signal. This test verifies the basic emission path of a unicast sink.

### Testing replay for Late Subscribers

~~~java
Sinks.Many<Integer> history =
    Sinks.many().replay().limit(2);

history.tryEmitNext(10);
history.tryEmitNext(20);
history.tryEmitNext(30);

StepVerifier.create(history.asFlux())
    .expectNext(20, 30)
    .thenCancel()
    .verify();
~~~

The sink retains the two most recent elements. A subscriber subscribing afterward receives only 20 and 30, and then the test cancels because the sink is still open.

### Testing Emission After Terminal

~~~java
Sinks.One<String> sink = Sinks.one();

assertEquals(
    Sinks.EmitResult.OK,
    sink.tryEmitValue("first")
);

assertEquals(
    Sinks.EmitResult.FAIL_TERMINATED,
    sink.tryEmitValue("second")
);
~~~

The test confirms the first outcome cannot be overwritten. In the application, log or handle duplicate callbacks to avoid silently ignoring logic bugs.

## 10. Choosing Sinks by Scenario

| Need | Suggested Choice | Reason |
|---|---|---|
| A callback returning a single result | `Sinks.One` | Converts the result into a Mono |
| A worker receiving dedicated commands | `Sinks.many().unicast()` | Single subscriber, can buffer |
| Broadcasting notifications to active components | `multicast().onBackpressureBuffer()` | Multiple subscribers and retains data according to demand/capacity |
| Slow subscriber may fail emission for all | `directAllOrNothing()` | Synchronizes the set of received elements |
| Slow subscriber may miss elements | `directBestEffort()` | Subscribers with demand still receive |
| Late subscribers need recent state | `replay().limit(n)` | Replays bounded history |
| Full finite history is needed | `replay().all()` | Retains all elements for later subscribers |

Before choosing a sink, answer:

1. Does the source emit one result or multiple elements?
2. Is there one subscriber or multiple subscribers?
3. Do late-subscribing subscribers need to receive history?
4. Is a slow subscriber allowed to drop data?
5. How many elements or bytes is the maximum buffer?
6. Can the producer retry, pause, or reject data when emission fails?
7. Who is responsible for sending complete/error and releasing external resources?

## 11. Practice Exercise

An order tracking service receives events from an external SDK. Open screens need to receive new notifications as soon as events arrive. When a user opens a screen late, they need to review up to ten most recent statuses. Another order confirmation operation produces only a single result.

Design three sinks:

- Use a multicast sink for live notifications to active screens.
- Use a replay sink bounded to ten elements for status history.
- Use `Sinks.One` to convert the confirmation operation's result into a Mono.

Then answer:

1. Why does a multicast sink not automatically replay notifications emitted before the screen subscribed?
2. If a screen does not request data, would you choose buffer, `directAllOrNothing`, or `directBestEffort`? Explain based on business requirements.
3. What happens when the replay sink receives the eleventh element with a limit of ten?
4. If the SDK invokes the success callback twice, what can the `EmitResult` of the second emission be?
5. If two callbacks emit concurrently into the same Many sink, how can `FAIL_NON_SERIALIZED` be avoided?
6. Who is responsible for completing or erroring the sink when the SDK closes the connection?

Write `StepVerifier` tests verifying a `Sinks.One` outcome, a multi-element Many stream, and a late subscriber receiving bounded history. Add a test for emitting after terminal and document how the application handles emission failures.

## Conclusion

Sinks are active emission points for bridging imperative code or callbacks into the Publisher–Subscriber ecosystem. `Sinks.One` represents a single result; `Sinks.Many` emits multiple elements and requires choosing unicast, multicast, or replay according to subscriber count and history needs. Policies such as buffer, `directAllOrNothing`, and `directBestEffort` govern how slow subscribers are handled. Checking `EmitResult`, serializing producers, and managing complete/error signals keep sinks operating under control in a Reactor pipeline.
