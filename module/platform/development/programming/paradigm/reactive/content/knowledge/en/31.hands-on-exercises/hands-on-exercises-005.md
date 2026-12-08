# Building a Shared Event Stream with Bounded Replay

In an order-tracking system, both the dashboard and the auditing team need to receive the same event stream. The dashboard may have been subscribed from the beginning, whereas an auditor might open their screen only after the order has already gone through several changes. In that case, the new subscriber needs to see part of the recent history and then continue receiving new events.

In this exercise, you will create a shared hot stream using Project Reactor's `Sinks.Many`. The `replay().limit(n)` configuration retains at most the latest `n` events to replay to late subscribers. Active subscribers simultaneously receive events emitted into the sink.

## Objectives

After completing this exercise, you will be able to:

- Create a `Sinks.Many` as a shared event emission point.
- Expose the sink as a `Flux` so multiple subscribers register against the same source.
- Explain the difference between live events and replayed history.
- Bound the number of retained events with `replay().limit(n)`.
- Verify late-subscriber behavior using `StepVerifier`.
- Inspect emission results and handle the completion lifecycle of a sink.

## Problem and Completion Criteria

You will build an order-status event stream meeting these requirements:

1. A producer emits status events in order.
2. Active subscribers receive each new event exactly once from the shared stream.
3. A subscriber registering after events have occurred receives at most the three most recent events, in order.
4. After receiving the history, the subscriber continues receiving new events.
5. When the producer completes the stream, subscribers receive the completion signal.

Data flow diagram:

```mermaid
flowchart LR
    P[Producer] --> S[Replay sink: retains latest 3 events]
    S --> A[Active subscriber]
    S --> B[Late subscriber: history then new events]
```

## 1. Choosing the Right Event Source Type

`Flux` describes a sequence of signals, while `Sinks.Many` provides an entry point for application code to explicitly emit signals into that sequence. Calling `asFlux()` creates a `Flux` view for subscribers sharing the sink.

| Configuration | Main behavior | When suitable |
|---|---|---|
| `Sinks.many().multicast().onBackpressureBuffer()` | Delivers only events emitted after subscription; supports multiple subscribers and coordinates demand | Subscribers only need live events |
| `Sinks.many().replay().limit(n)` | Replays at most the latest `n` events to new subscribers, then forwards live events | New subscribers need some recent context |
| `Sinks.many().replay().all()` | Replays the entire emitted history | History is small, finite, and genuinely must be replayed in full |

For this problem, choose `replay().limit(3)`. The configuration bounds history by element count. It is not durable storage: data lives in process memory and is lost when the process stops. If long-term audit history is needed, store events in a database or dedicated event log.

## 2. Preparing Libraries

The example uses Java 17 for `record` declarations, Project Reactor, and JUnit 5. If the project already uses Spring WebFlux, `reactor-core` is typically already in the dependency graph. To write tests with `StepVerifier`, add `reactor-test` with a version compatible with `reactor-core`.

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-core</artifactId>
</dependency>

<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

If the project does not manage versions via Spring Boot or the Reactor BOM, declare compatible versions according to your project's existing dependency management.

## 3. Creating the Sink and Emitting Events

Create the sink once where the stream's lifecycle is managed. Then share the same `Flux` with components that need to subscribe. Do not create a new sink inside each request handler call, as each new sink creates an independent event source.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

public final class BoundedReplayDemo {

    private record OrderEvent(long sequence, String orderId, String status) {}

    public static void main(String[] args) {
        Sinks.Many<OrderEvent> eventSink = Sinks.many().replay().limit(3);
        Flux<OrderEvent> sharedEvents = eventSink.asFlux();

        // First subscriber registers before any events occur.
        sharedEvents
            .doOnNext(event -> System.out.println("[dashboard] " + event))
            .doOnComplete(() -> System.out.println("[dashboard] completed"))
            .subscribe();

        publish(eventSink, new OrderEvent(1, "ORD-42", "CREATED"));
        publish(eventSink, new OrderEvent(2, "ORD-42", "CONFIRMED"));
        publish(eventSink, new OrderEvent(3, "ORD-42", "PACKING"));
        publish(eventSink, new OrderEvent(4, "ORD-42", "SHIPPED"));

        System.out.println("-- audit subscriber joins --");

        // Late subscriber receives events 2, 3, 4.
        sharedEvents
            .doOnNext(event -> System.out.println("[audit] " + event))
            .doOnComplete(() -> System.out.println("[audit] completed"))
            .subscribe();

        // Both subscribers continue receiving new events.
        publish(eventSink, new OrderEvent(5, "ORD-42", "DELIVERED"));
        complete(eventSink);
    }

    private static void publish(
        Sinks.Many<OrderEvent> sink,
        OrderEvent event
    ) {
        Sinks.EmitResult result = sink.tryEmitNext(event);
        if (result != Sinks.EmitResult.OK) {
            throw new IllegalStateException(
                "Cannot publish order event " + event.sequence() + ": " + result
            );
        }
    }

    private static void complete(Sinks.Many<OrderEvent> sink) {
        Sinks.EmitResult result = sink.tryEmitComplete();
        if (result != Sinks.EmitResult.OK) {
            throw new IllegalStateException("Cannot complete event stream: " + result);
        }
    }
}
```

The observed output looks like:

```text
[dashboard] OrderEvent[sequence=1, orderId=ORD-42, status=CREATED]
[dashboard] OrderEvent[sequence=2, orderId=ORD-42, status=CONFIRMED]
[dashboard] OrderEvent[sequence=3, orderId=ORD-42, status=PACKING]
[dashboard] OrderEvent[sequence=4, orderId=ORD-42, status=SHIPPED]
-- audit subscriber joins --
[audit] OrderEvent[sequence=2, orderId=ORD-42, status=CONFIRMED]
[audit] OrderEvent[sequence=3, orderId=ORD-42, status=PACKING]
[audit] OrderEvent[sequence=4, orderId=ORD-42, status=SHIPPED]
[dashboard] OrderEvent[sequence=5, orderId=ORD-42, status=DELIVERED]
[audit] OrderEvent[sequence=5, orderId=ORD-42, status=DELIVERED]
[dashboard] completed
[audit] completed
```

The `dashboard` subscriber was present from the start, so it received all five events. The `audit` subscriber joined after the fourth event, so it received a replay of the last three events, followed by the fifth event when the producer emitted it. Both subscribers share the same `Flux` created from `eventSink`.

## 4. Testing the Replay Limit with StepVerifier

You do not need to verify by manually reading logs. `StepVerifier` lets you assert the exact signal sequence a subscriber must receive.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class BoundedReplaySinkTest {

    @Test
    void lateSubscriberReceivesOnlyTheLatestThreeEvents() {
        Sinks.Many<Integer> sink = Sinks.many().replay().limit(3);

        for (int value = 1; value <= 5; value++) {
            assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(value));
        }

        StepVerifier.create(sink.asFlux())
            .expectNext(3, 4, 5)
            .thenCancel()
            .verify();
    }

    @Test
    void lateSubscriberReceivesHistoryThenNewEvents() {
        Sinks.Many<Integer> sink = Sinks.many().replay().limit(2);
        Flux<Integer> sharedEvents = sink.asFlux();

        // First subscriber receives live events.
        StepVerifier.create(sharedEvents)
            .then(() -> assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(10)))
            .expectNext(10)
            .then(() -> assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(20)))
            .expectNext(20)
            .thenCancel()
            .verify();

        // Second subscriber receives history 10, 20 and then event 30.
        StepVerifier.create(sharedEvents)
            .expectNext(10, 20)
            .then(() -> assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(30)))
            .expectNext(30)
            .thenCancel()
            .verify();
    }

    @Test
    void lateSubscriberReceivesCompletionAfterRetainedEvents() {
        Sinks.Many<String> sink = Sinks.many().replay().limit(2);
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext("CREATED"));
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext("SHIPPED"));
        assertEquals(Sinks.EmitResult.OK, sink.tryEmitComplete());

        StepVerifier.create(sink.asFlux())
            .expectNext("CREATED", "SHIPPED")
            .verifyComplete();
    }
}
```

The three tests verify three parts of the contract: limiting the number of replayed elements, continuing to receive live events after history, and replaying the termination signal after retained elements. `StepVerifier` also subscribes in a way that controls demand, verifying the signal sequence rather than relying on log timing.

## 5. Understanding Limits and Lifecycle of a Replay Sink

The parameter in `limit(3)` is the number of events retained for late subscribers. Once the sink has emitted more than three events, older history is evicted from the replay window. A previously registered subscriber still receives live events along its stream.

An element-count limit is not synonymous with an exact byte limit. Three events may contain three tiny objects or three very large payloads. If payload sizes vary widely, bound event data size, emit only needed fields, or consider a time-based retention policy using `replay().limit(Duration)` or both count and time via `replay().limit(n, duration)`.

Replay also does not replace system-wide backpressure design. It determines which history is replayed; the producer still must handle emission rate, emission failures, and coordination with slow consumers. When you need a multicast sink that forwards only new events and coordinates subscriber demand, evaluate `multicast().onBackpressureBuffer()` with an appropriate buffer limit policy. When replay is needed, also test scenarios where subscribers request data slowly and define clear application memory limits.

`tryEmitNext`, `tryEmitComplete`, and `tryEmitError` return `Sinks.EmitResult`. Always check the result instead of ignoring it. For example, `FAIL_TERMINATED` indicates the sink has already terminated; `FAIL_NON_SERIALIZED` can appear when multiple producers emit concurrently. If there are multiple producers, serialize the emission point or design a bounded, observable retry mechanism. Do not spin in an infinite loop when emission fails.

A sink also has a clear lifecycle. Call `tryEmitComplete()` when the source finishes normally; use `tryEmitError(error)` when the stream terminates due to an error. A subscriber joining after termination still receives retained replay items followed by the corresponding terminal signal. Do not continue emitting events after the sink has terminated.

## 6. Common Pitfalls

- **Using `replay().all()` for long-running streams:** the entire history stays in memory and can grow indefinitely. Choose limits matching actual needs.
- **Creating one sink per subscriber:** subscribers no longer share an event source. Create the sink in the lifecycle-owning component and share `asFlux()`.
- **Treating replay as durable storage:** an in-memory sink does not replace a database, message broker, or event log.
- **Confusing replay limits with backpressure:** `limit(n)` bounds history for late subscribers; it does not automatically define producer throttling for all scenarios.
- **Ignoring `EmitResult`:** the application may silently drop emissions or attempt to emit after sink termination without handling it.
- **Failing to terminate the sink:** subscribers never receive a completion signal when the source lifecycle ends. Explicitly manage when to complete or error.

## 7. Extension Exercises

1. Change `limit(3)` to `limit(1)`, emit five events, and verify a new subscriber receives only the last event.
2. Try `limit(3, Duration.ofMinutes(2))`. Create events spaced over time and observe which elements remain inside the replay window.
3. Add a `filter` operator so the audit subscriber receives only events with status `SHIPPED` or `DELIVERED`. Verify that filtering on one subscriber branch does not alter data for another branch.
4. Simulate producers emitting concurrently from two threads. Observe `EmitResult`, then serialize emissions and write a test verifying event ordering.
5. Compare `replay().limit(3)` with `multicast().onBackpressureBuffer()`: test a late subscriber and explain why the two configurations satisfy different contracts.

## Self-Check

Before finishing, verify:

- [ ] Only one sink is created for the shared event stream.
- [ ] Multiple subscribers receive events from the same `Flux`.
- [ ] Late subscribers receive the exact configured `limit` number of most recent elements.
- [ ] Late subscribers continue receiving events emitted after they subscribe.
- [ ] Tests verify event ordering and the completion signal.
- [ ] Code inspects `EmitResult` and defines a policy for concurrent producers.
- [ ] The replay limit is chosen based on event size and business requirements.

Reference: [Project Reactor Reference Guide — Sinks](https://projectreactor.io/docs/core/release/reference/coreFeatures/sinks.html).
