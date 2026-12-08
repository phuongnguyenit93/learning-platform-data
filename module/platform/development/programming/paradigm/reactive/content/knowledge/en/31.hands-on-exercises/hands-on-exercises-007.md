# Tracking Order State with Events and `scan`

## Objectives

In this exercise, you will build a pipeline that receives order update events and produces a new state after each valid event. You will use `Flux` to represent the event stream, `scan` to accumulate state, filtering and stream-control operators to process data, and `StepVerifier` to test asynchronous behavior.

After completing this exercise, you will be able to:

- Model order events and state immutably.
- Define state transition rules and reject invalid events.
- Use `scan(initialState, accumulator)` to emit the full state history.
- Handle duplicate events, out-of-order events, and events belonging to other orders.
- Control data demand, choose appropriate schedulers, and test with `StepVerifier`.

## Problem Context

An e-commerce system receives events from multiple components: payment, warehouse, and shipping carrier. Each event describes an order state change, such as `PAID`, `PACKING`, or `SHIPPED`. The tracking service must reconstruct the current state from the event sequence and emit updates for use by the UI or notification service.

The input stream may contain events for multiple orders, redelivered events due to retries, or events arriving out of order. Therefore, the reducer must verify the order ID, event ID, timestamp, and transition rules. This exercise uses a finite `Flux` source so results are reproducible; in a real application, this source could come from Kafka, RabbitMQ, or another Reactive Streams adapter.

## 1. Defining the State Contract

An order begins in the `CREATED` state. Valid state transitions are defined as follows:

| Current state | Valid next states |
|---|---|
| `CREATED` | `PAID`, `CANCELLED` |
| `PAID` | `PACKING`, `CANCELLED` |
| `PACKING` | `SHIPPED`, `CANCELLED` |
| `SHIPPED` | `DELIVERED` |
| `DELIVERED` | None; terminal state |
| `CANCELLED` | None; terminal state |

Each `OrderEvent` carries four fields: `orderId`, `eventId`, `nextStatus`, and `occurredAt`. `eventId` uniquely identifies an event within an order. When the same `eventId` is redelivered, the pipeline must ignore that event to avoid updating state twice.

A new event must also have an `occurredAt` no earlier than the most recent update timestamp. This rule detects data arriving out of order with respect to business time. In a real distributed system, you must agree on a time source and a late-event handling policy; this exercise chooses to reject stale events to keep the reducer simple and easy to verify.

```mermaid
flowchart LR
    A[Event source] --> B[Filter by orderId]
    B --> C[scan with initial state]
    C --> D[OrderState after each event]
    D --> E[Save snapshot or emit notification]
```

## 2. Creating the Data Model and Reducer

Use Java 17 or later and Reactor Core. Place the types below in `OrderTracking.java`. Using `record` types makes states easy to compare and limits mutation after emitting downstream.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import reactor.core.publisher.Flux;

public class OrderTracking {
    enum OrderStatus {
        CREATED, PAID, PACKING, SHIPPED, DELIVERED, CANCELLED;

        boolean isTerminal() {
            return this == DELIVERED || this == CANCELLED;
        }
    }

    record OrderEvent(
            String orderId,
            String eventId,
            OrderStatus nextStatus,
            Instant occurredAt) {

        OrderEvent {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(nextStatus, "nextStatus");
            Objects.requireNonNull(occurredAt, "occurredAt");
            if (orderId.isBlank() || eventId.isBlank()) {
                throw new IllegalArgumentException("orderId and eventId must not be blank");
            }
        }
    }

    record OrderState(
            String orderId,
            OrderStatus status,
            Instant updatedAt,
            List<OrderStatus> history,
            Set<String> processedEventIds) {

        OrderState {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(updatedAt, "updatedAt");
            history = List.copyOf(history);
            processedEventIds = Set.copyOf(processedEventIds);
        }

        static OrderState created(String orderId, Instant createdAt) {
            return new OrderState(
                    orderId,
                    OrderStatus.CREATED,
                    createdAt,
                    List.of(OrderStatus.CREATED),
                    Set.of());
        }
    }

    private static final Map<OrderStatus, Set<OrderStatus>> ALLOWED_TRANSITIONS = Map.of(
            OrderStatus.CREATED, Set.of(OrderStatus.PAID, OrderStatus.CANCELLED),
            OrderStatus.PAID, Set.of(OrderStatus.PACKING, OrderStatus.CANCELLED),
            OrderStatus.PACKING, Set.of(OrderStatus.SHIPPED, OrderStatus.CANCELLED),
            OrderStatus.SHIPPED, Set.of(OrderStatus.DELIVERED));

    static OrderState apply(OrderState current, OrderEvent event) {
        if (!current.orderId().equals(event.orderId())) {
            throw new IllegalArgumentException("Event does not belong to the order being processed");
        }

        // An already-processed event may be redelivered by the broker after a retry.
        if (current.processedEventIds().contains(event.eventId())) {
            return current;
        }

        if (current.status().isTerminal()) {
            throw new IllegalStateException("Order is already in a terminal state: " + current.status());
        }
        if (event.occurredAt().isBefore(current.updatedAt())) {
            throw new IllegalStateException("Event is older than the current state");
        }

        Set<OrderStatus> allowed = ALLOWED_TRANSITIONS.getOrDefault(current.status(), Set.of());
        if (!allowed.contains(event.nextStatus())) {
            throw new IllegalStateException(
                    "Cannot transition from " + current.status() + " to " + event.nextStatus());
        }

        List<OrderStatus> nextHistory = new ArrayList<>(current.history());
        nextHistory.add(event.nextStatus());

        Set<String> nextProcessedIds = new HashSet<>(current.processedEventIds());
        nextProcessedIds.add(event.eventId());

        return new OrderState(
                current.orderId(),
                event.nextStatus(),
                event.occurredAt(),
                nextHistory,
                nextProcessedIds);
    }

    static Flux<OrderState> track(
            String orderId,
            Instant createdAt,
            Flux<OrderEvent> incomingEvents) {

        OrderState initial = OrderState.created(orderId, createdAt);

        return incomingEvents
                .filter(event -> event.orderId().equals(orderId))
                .scan(initial, OrderTracking::apply)
                .distinctUntilChanged();
    }

    public static void main(String[] args) {
        Instant createdAt = Instant.parse("2026-11-22T09:00:00Z");

        Flux<OrderEvent> incomingEvents = Flux.just(
                new OrderEvent("ORD-2048", "evt-001", OrderStatus.PAID,
                        createdAt.plusSeconds(30)),
                new OrderEvent("ORD-2048", "evt-002", OrderStatus.PACKING,
                        createdAt.plusSeconds(90)),
                new OrderEvent("ORD-9999", "evt-003", OrderStatus.PAID,
                        createdAt.plusSeconds(100)),
                new OrderEvent("ORD-2048", "evt-004", OrderStatus.SHIPPED,
                        createdAt.plusSeconds(180)),
                new OrderEvent("ORD-2048", "evt-005", OrderStatus.DELIVERED,
                        createdAt.plusSeconds(600)));

        track("ORD-2048", createdAt, incomingEvents)
                .subscribe(
                        state -> System.out.printf(
                                "%s | %s | %s%n",
                                state.orderId(), state.status(), state.history()),
                        error -> System.err.println(
                                "Cannot update order: " + error.getMessage()));
    }
}
```

The `apply` reducer is a synchronous function depending solely on the current state and the incoming event. It constructs a new `OrderState` instead of mutating lists or sets inside the previous state. This is crucial for `scan`: the same emitted state may be observed by multiple subscribers, so mutating it later would lead to unpredictable results.

## 3. Reading the Pipeline and Output

The pipeline in `track` has three steps:

1. `filter` keeps only events matching the tracked `orderId`. Filtering must happen before `scan`; otherwise events from other orders would enter the reducer.
2. `scan(initial, OrderTracking::apply)` emits the initial state first, then emits a new state after each processed event. Unlike `reduce`, `scan` does not wait for the source to complete before emitting accumulated results.
3. `distinctUntilChanged` drops consecutive emissions equal to the immediately preceding state. Because the reducer returns the same state when given a duplicate `eventId`, redelivered events do not produce spurious updates.

With the sample data, the output looks like:

```text
ORD-2048 | CREATED | [CREATED]
ORD-2048 | PAID | [CREATED, PAID]
ORD-2048 | PACKING | [CREATED, PAID, PACKING]
ORD-2048 | SHIPPED | [CREATED, PAID, PACKING, SHIPPED]
ORD-2048 | DELIVERED | [CREATED, PAID, PACKING, SHIPPED, DELIVERED]
```

The event for `ORD-9999` is dropped at the `filter` step. The `CREATED` state appears because the `scan(initial, accumulator)` overload emits the seed value as well. If a screen only wants to show changes after events arrive, you can add `.skip(1)` after `scan`; keep the initial state if downstream needs to know the order exists before updates arrive.

`Flux` is lazy: the pipeline starts only when subscribed to. In the standalone example, `main` calls `subscribe` to observe output. In a WebFlux service or another reactive service, return `Flux<OrderState>` so the framework or caller manages the subscription; avoid calling `subscribe` inside business methods because doing so decouples the processing lifecycle from the caller.

## 4. Extension Exercises: Backpressure, Schedulers, and State Persistence

Make the following changes to the pipeline:

**A. Controlling data demand.** Add `.limitRate(32)` before `scan` to regulate how the pipeline requests data from upstream in batches. Observe that backpressure is a demand signal propagated upstream from subscriber to publisher; it does not automatically make a non-backpressured source safe. Avoid adding an unbounded `onBackpressureBuffer()` because the queue can grow indefinitely when input rate exceeds processing speed.

**B. Offloading downstream work to a scheduler.** Add `.publishOn(Schedulers.parallel())` after `scan` when subsequent processing is CPU-bound. `publishOn` switches downstream operators onto the selected scheduler while preserving signal ordering within a subscription. It does not split a single event sequence into parallel tasks by itself. For blocking I/O from legacy libraries, wrap the call with `Mono.fromRunnable(...)` or `Mono.fromCallable(...)` and use `subscribeOn(Schedulers.boundedElastic())`; do not run blocking operations on `parallel`.

**C. Persisting each snapshot.** Suppose a reactive repository provides `Mono<Void> save(OrderState state)`. Chain the states with `concatMap`:

```java
Flux<Void> saves = track(orderId, createdAt, incomingEvents)
        .skip(1)
        .concatMap(repository::save);
```

`concatMap` waits for the current save operation to finish before moving to the next state. This preserves write ordering for an order and keeps only one save operation active on that subscription. If replaced with `flatMap` with concurrency greater than one, saves could finish out of emission order. For a blocking repository, offload the blocking call specifically to `boundedElastic`.

**D. Handling errors at the right boundary.** The reducer throws an error when an event violates the contract; that error terminates the current subscription. Use `doOnError` for logging and `onErrorMap` to translate into a domain exception if callers expect a stable error type. Retry only transient I/O errors around reading or saving data; retrying an invalid state transition simply repeats the same error. Do not use `onErrorContinue` as a default way to skip bad data, as it can hide lost updates.

## 5. Testing with `StepVerifier`

Add `reactor-test` and JUnit 5 to the project's test scope. If the project uses Spring Boot dependency management, rely on the versions managed by the project's BOM.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class OrderTrackingTest {
    @Test
    void emitsInitialAndEveryValidOrderState() {
        Instant createdAt = Instant.parse("2026-11-22T09:00:00Z");
        Flux<OrderTracking.OrderEvent> events = Flux.just(
                new OrderTracking.OrderEvent(
                        "ORD-2048", "evt-001", OrderTracking.OrderStatus.PAID,
                        createdAt.plusSeconds(30)),
                new OrderTracking.OrderEvent(
                        "ORD-2048", "evt-002", OrderTracking.OrderStatus.PACKING,
                        createdAt.plusSeconds(90)));

        StepVerifier.create(OrderTracking.track("ORD-2048", createdAt, events))
                .assertNext(state -> assertEquals(
                        OrderTracking.OrderStatus.CREATED, state.status()))
                .assertNext(state -> assertEquals(
                        OrderTracking.OrderStatus.PAID, state.status()))
                .assertNext(state -> {
                    assertEquals(OrderTracking.OrderStatus.PACKING, state.status());
                    assertEquals(3, state.history().size());
                })
                .verifyComplete();
    }

    @Test
    void rejectsAnIllegalTransition() {
        Instant createdAt = Instant.parse("2026-11-22T09:00:00Z");
        Flux<OrderTracking.OrderEvent> events = Flux.just(
                new OrderTracking.OrderEvent(
                        "ORD-2048", "evt-001", OrderTracking.OrderStatus.SHIPPED,
                        createdAt.plusSeconds(30)));

        StepVerifier.create(OrderTracking.track("ORD-2048", createdAt, events))
                .expectNextMatches(state ->
                        state.status() == OrderTracking.OrderStatus.CREATED)
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

These two tests verify that the initial state is emitted, each valid event produces a new snapshot, and an illegal state transition causes the stream to emit an error. Add tests for the following cases:

- An `eventId` delivered twice: only one state update is emitted.
- An event with a different `orderId`: does not alter the history of the tracked order.
- `occurredAt` earlier than `updatedAt`: stream emits `IllegalStateException`.
- An order already in `DELIVERED` or `CANCELLED`: any subsequent transition is rejected.
- A subscriber requesting one element at a time using `StepVerifier.create(publisher, 0)` and `thenRequest(1)`: verify the publisher emits only according to requested demand.

## 6. Challenge: Tracking Multiple Orders

Extend the event source to contain multiple `orderId` values concurrently. Use `groupBy(OrderEvent::orderId)` to create a group per order, then apply `scan` independently inside each group with its corresponding initial state. Each group must have its own reducer and history; never share one `OrderState` across multiple orders.

When flattening groups with `flatMap`, states of different orders may interleave in the output stream. That works well if downstream handles each `orderId` independently. If global ordering across orders is required by a business rule, explicitly define the ordering key and sorting mechanism before choosing a combining operator. For sources with high key cardinality, also bound and monitor the number of active groups, since `groupBy` retains groups until they are consumed or terminated.

## Completion Criteria

- [ ] Reducer creates immutable `OrderState` instances and accepts only transitions in the rule table.
- [ ] Pipeline filters by `orderId` before calling `scan`.
- [ ] Subscriber receives the initial state and each subsequent valid state.
- [ ] Duplicate `eventId` events do not produce repeated updates; out-of-order or invalid transitions emit testable errors.
- [ ] `StepVerifier` tests run deterministically without `Thread.sleep`.
- [ ] Snapshot persistence preserves order via `concatMap`, and schedulers are chosen based on workload type.
- [ ] You can explain why `scan` suits continuous state emission, whereas `reduce` emits the accumulated result only when the source completes.

## Common Pitfalls to Avoid

- Using `map` instead of `scan`: each event is processed independently with no accumulated state.
- Placing `filter` after `scan`: events from other orders can enter the reducer.
- Mutating `history` or `processedEventIds` of an old state in place: subscribers may observe unexpected mutations.
- Forgetting that `scan(initial, accumulator)` emits the initial state as well.
- Using `last()` or `collectList()` on an unbounded event stream: results arrive only on completion, and `collectList()` retains every element in memory.
- Calling `subscribe()` inside a business service: callers lose control over subscription, errors, and lifecycle.
- Moving all operations onto `Schedulers.parallel()` or wrapping all errors with `onErrorResume`: both can obscure actual workload characteristics and domain errors.

When complete, you have a pipeline capable of reconstructing order state from events, validating transition contracts, and emitting snapshots according to subscriber demand. This forms the foundation for connecting real event sources, persisting state, and publishing notifications in a reactive system.
