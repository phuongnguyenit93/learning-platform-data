# State Snapshots, Event Replay, and Result Reconstruction

In a reactive system, current state is often formed by many events arriving over time. For example, order state may transition through events for order creation, payment capture, packing, shipment, and cancellation. When a service restarts or needs to rebuild a data projection, the application must re-read the event history and apply events in the exact right order.

If history is very long, replaying from the very first event on every startup can take too long. A **state snapshot** (*snapshot*) persists the computed state up to a defined position in history. On recovery, the application loads the latest snapshot and replays only events occurring after that position. Snapshots speed up recovery; the event log remains the source of truth for auditing and reconstructing state.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, focusing on asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while using `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. It explains how to build deterministic reducers, create and save snapshots, replay events with Reactor, handle duplicate or out-of-order events, and verify consistency during recovery.

## 1. State is reconstructed from event history

An event-driven system records what happened rather than storing only the final state. Once recorded, an event is typically immutable and carries an identifier, an aggregate key, a sequence number or version, and the data needed to interpret the change.

Example history of an order:

```text
OrderCreated       sequence 1
PaymentCaptured    sequence 2
ItemsPacked        sequence 3
OrderShipped       sequence 4
```

The reducer takes the previous state and an event, then produces the next state:

```text
Initial state
    |
    | apply(OrderCreated)
    v
State version 1
    |
    | apply(PaymentCaptured)
    v
State version 2
    |
    | apply(ItemsPacked)
    v
State version 3
    |
    | apply(OrderShipped)
    v
State version 4
```

Conceptually:

\[
S_n = reduce(S_0, E_1, E_2, \ldots, E_n)
\]

Where `S0` is the initial state, `E1...En` are the ordered events, and `Sn` is the state after applying the entire history. If the reducer is deterministic and events remain unchanged, the same initial state and event sequence always yield the same result.

### Reducers should be deterministic

A reducer should be a pure transformation: its output depends solely on the input state and the current event. Do not call network services, read the system clock, generate random numbers, or write to a database directly inside the reducer. Those factors can cause the same history to produce different results upon replay.

Avoid:

```java
OrderState apply(OrderState state, OrderEvent event) {
    if (event.type() == PAYMENT_CAPTURED) {
        // Value changes depending on when replay runs.
        return state.withPaidAt(Instant.now());
    }
    return state;
}
```

Instead, the required timestamp must be recorded inside the event itself:

```java
OrderState apply(OrderState state, OrderEvent event) {
    if (event.type() == PAYMENT_CAPTURED) {
        return state.withPaidAt(event.occurredAt());
    }
    return state;
}
```

If state requires an externally generated value, generate it before recording the event or include it in the event payload. During replay, the reducer relies strictly on already stored data.

## 2. Snapshots save state at a specific position

A snapshot is not merely a copy of state. It must record precisely which portion of history that state corresponds to. A snapshot typically contains:

- `aggregateId`: the entity or business stream the snapshot represents.
- `version` or `sequence`: the sequence number of the last applied event.
- `state`: the state data at that version.
- `createdAt`: when the snapshot was created, for observability and operations.
- `schemaVersion`: the snapshot structure version if format upgrades must be supported.

Example:

```java
record OrderSnapshot(
    String orderId,
    long version,
    OrderState state,
    Instant createdAt,
    int schemaVersion
) {}
```

If a snapshot has `version = 500`, the state inside the snapshot must accurately reflect all events from the start through event 500. On recovery, only replay events with sequences greater than 500.

```text
Event log:
  1  2  3  ...  498  499  500 | 501  502  503 ...
                            |
                         Snapshot
                         version 500

Recovery:
  load snapshot at 500
          |
          +---- replay 501, 502, 503, ...
                         |
                         v
                 Current state
```

If a snapshot holds state up to version 500 while metadata records 499, event 500 will be applied a second time. If metadata records 501, event 501 may be skipped. Therefore, state and checkpoint must be persisted as a consistent unit.

### A snapshot is a recovery shortcut, not a replacement for history

In event sourcing, the event log remains the authoritative data source. A snapshot is derived data that can be rebuilt from the log. If a snapshot is corrupted or has an incompatible version, the system can discard it and replay from an older snapshot or from the initial state.

Do not delete event history just because a snapshot was created, unless the system has a dedicated retention and recovery policy designed for it. Snapshots do not replace the retention, auditing, and reconciliation requirements of the event log.

## 3. Replaying events with `Flux.reduce`

When the event store provides a `Flux<OrderEvent>` ordered by sequence, `reduce` is the direct way to reconstruct the final state. It maintains an accumulator and emits the result only when the source completes.

```java
Mono<OrderState> rebuildFromBeginning(String orderId) {
    return eventStore.readAll(orderId)
        .reduce(OrderState.initial(orderId), orderReducer::apply);
}
```

`readAll` returns events in order. `reduce` applies each event to the current state and emits a `Mono<OrderState>` once the history is exhausted. If there are no events, the seeded overload emits the initial state.

If you need to observe state after every event, use `scan`:

```java
Flux<OrderState> stateHistory = eventStore.readAll(orderId)
    .scan(OrderState.initial(orderId), orderReducer::apply);
```

`scan` emits both the initial state and the state after each event. This is useful for displaying replay progress, updating projections, or inspecting intermediate results. `reduce` fits when only the final state is needed; `scan` fits when a stream of states is needed.

### `reduce` and `scan` differ in emission timing

| Operator | Output | Emission timing | Memory accumulation |
|---|---|---|---|
| `reduce(seed, reducer)` | One final state. | When the source completes. | Holds current accumulator. |
| `scan(seed, reducer)` | Initial state and every subsequent state. | After each event. | Holds current accumulator; downstream also receives emitted states. |
| `collectList()` | List of all events. | When the source completes. | Holds all elements; unsuitable for large histories unless bounded. |

To reconstruct state, you usually do not need `collectList()` followed by iterating over the list. `reduce` applies each event as it arrives and retains only the current state, so memory does not grow with total event count unless the reducer itself stores history.

## 4. Recovering from the latest snapshot

A common recovery flow consists of three steps:

1. Load the latest valid snapshot for the aggregate.
2. Read events with sequence greater than the snapshot's version.
3. Apply those events onto the snapshot state using the reducer.

Example:

```java
Mono<OrderState> rebuild(String orderId) {
    return snapshotStore.loadLatest(orderId)
        .defaultIfEmpty(OrderSnapshot.initial(orderId))
        .flatMap(snapshot -> {
            if (snapshot.version() != snapshot.state().version()) {
                return Mono.error(new IllegalStateException(
                    "Snapshot version does not match state version"
                ));
            }

            return eventStore.readAfter(orderId, snapshot.version())
                .reduce(snapshot.state(), orderReducer::apply);
        });
}
```

Assumptions in this snippet:

- `loadLatest` returns an empty `Mono<OrderSnapshot>` if no snapshot exists yet.
- `OrderSnapshot.initial` holds the initial state with version 0.
- `readAfter(orderId, version)` emits only events with sequence greater than `version`, in ascending order.
- `OrderState.version()` is the last applied sequence.

The critical detail is the condition `sequence > snapshot.version`. Do not re-read events already reflected in the snapshot. At the same time, do not skip the next event merely because it is absent from the current data page; pagination must continue until the checkpoint or defined endpoint.

## 5. Checking sequences and handling duplicate events

An event store may deliver data with at-least-once semantics, or a replay stream may re-encounter events due to retries. The reducer needs explicit sequence rules.

```java
OrderState apply(OrderState current, OrderEvent event) {
    if (event.sequence() <= current.version()) {
        // Event is already reflected in current state.
        return current;
    }

    if (event.sequence() != current.version() + 1) {
        throw new IllegalStateException(
            "Missing event: expected " + (current.version() + 1)
                + " but received " + event.sequence()
        );
    }

    return switch (event.type()) {
        case PAYMENT_CAPTURED -> current.withPayment(
            event.sequence(), event.amount()
        );
        case SHIPPED -> current.withStatus(
            event.sequence(), OrderStatus.SHIPPED
        );
        case CANCELLED -> current.withStatus(
            event.sequence(), OrderStatus.CANCELLED
        );
    };
}
```

This rule skips events whose sequence has already been applied and rejects sequence gaps. Specific handling depends on the data source: a system might need to replay from an earlier checkpoint, re-query the event store, or mark the aggregate for reconciliation.

Never silently ignore arbitrary out-of-order events. If state is at version 10 and event 12 arrives before event 11, applying event 12 can produce invalid state. For a single aggregate, the simplest approach is reading by sequence and applying sequentially. If a source distributes work in parallel, sort or partition by aggregate before the reducer receives data.

Sequences help detect repeated or missing events, though they do not solve every duplication case alone. The event store should enforce a unique constraint on `(aggregateId, sequence)` and an `eventId` identifier. If the same sequence appears with a different payload, that is a data corruption error that must be surfaced, not treated as a valid duplicate.

## 6. Creating periodic snapshots with `scan`

During state reconstruction or processing, a service can save snapshots periodically, such as every 500 events. `scan` computes state after each event; `filter` picks versions hitting the threshold; `concatMap` saves sequentially so snapshots are never written out of order.

```java
Mono<Void> createSnapshots(String orderId) {
    return snapshotStore.loadLatest(orderId)
        .defaultIfEmpty(OrderSnapshot.initial(orderId))
        .flatMapMany(snapshot -> eventStore.readAfter(
                orderId, snapshot.version()
            )
            .scan(snapshot.state(), orderReducer::apply)
            .skip(1)
            .filter(state -> state.version() % 500 == 0)
            .concatMap(state -> snapshotStore.save(
                new OrderSnapshot(
                    orderId,
                    state.version(),
                    state,
                    Instant.now(),
                    1
                )
            ))
        )
        .then();
}
```

`scan` emits the initial seed first, so `skip(1)` skips the starting snapshot state and considers only states after new events. `concatMap` waits for each snapshot save to complete before saving the next. This preserves write order and prevents concurrent save operations for the same aggregate.

Using `Instant.now()` at the snapshot creation step is appropriate for the `createdAt` metadata, because it records when the snapshot record was written rather than reducer logic used to rebuild business state. Business state itself must still be computed strictly from the prior snapshot and event sequence.

### Conditional snapshot writes

In systems where multiple consumers or processes can write snapshots, snapshot writes must guard against version regression. One approach is optimistic concurrency:

```text
Save snapshot only if storedVersion < candidateVersion
```

Alternatively, use per-aggregate locking or transactions. A snapshot at version 600 must never be overwritten by a slower replaying process at version 550. If the same version is written again, its content must be equivalent under the corresponding schema and reducer.

## 7. Consistency between snapshots and the event log

A snapshot is only helpful if state and checkpoint are saved consistently. Consider this scenario:

1. The consumer has applied through event 500.
2. It writes the snapshot state at version 500.
3. The application crashes before persisting checkpoint metadata 500.
4. On restart, the consumer reads snapshot version 500, while the external checkpoint is still 480.

If the two values are managed independently, the system may replay events 481–500 again. If the reducer deduplicates by version, double state mutation can be avoided, yet the system still wastes work re-reading and risks bugs if side effects sit inside the reducer.

Save the snapshot and version in the same record or transaction when using a single database. If the snapshot and offset reside in separate systems, use a crash-recoverable checkpoint protocol, such as writing the snapshot first and conditionally updating the offset by version, or storing a snapshot record that embeds the source offset.

**Never advance a checkpoint past durably persisted state.** If an offset advances to 700 while the snapshot only saved state up to 650 and changes 651–700 are not stored elsewhere, a restart can lose data.

### Replaying to a high-water mark

When the source continues receiving events during recovery, establish the historical boundary that the replay will cover. Capture a high-water mark `H` and replay from `snapshot.version + 1` up to `H`. Once finished, transition to consuming events newer than H.

To avoid missing events emitted during replay, the source must support a durable cursor or an atomic mechanism bridging history to the live stream. For instance, a broker can allow subscribing from offset H and continuing into new events; an event store can provide a stable cursor up to H and tail from the next position. Simply subscribing to a hot publisher after replay finishes can drop events emitted during the replay window.

## 8. Distinguishing durable replay from Reactor's in-memory replay

Reactor provides sinks and operators that let multiple subscribers receive previously emitted data, yet their scope is process memory.

```java
Sinks.Many<OrderEvent> recentEvents = Sinks.many()
    .replay()
    .limit(500);

Flux<OrderEvent> liveAndRecent = recentEvents.asFlux();
```

A replay sink keeps at most the latest 500 events in memory and replays them to new subscribers per its replay policy. It is useful when a newly joining component needs a short history alongside the live stream.

However, this sink is not a durable event store:

- Data is lost when the process stops or restarts.
- History exists only within the configured bound and sink lifetime.
- It provides no transactions, long-term persistence, or cross-process checkpoints.
- Late subscribers receive only the history still retained by the sink.

Distinguish the available mechanisms:

| Mechanism | History scope | Durable across restarts? | Purpose |
|---|---|---|---|
| `Sinks.many().replay().limit(n)` | Last n elements in memory. | No. | Short-term replay for new subscribers. |
| `Flux.cache(n)` | Cached signals within publisher lifetime. | No. | Reusing emitted results in the same process. |
| Event store/database/log | History stored per retention policy. | Yes, depending on storage durability. | State reconstruction and restart recovery. |
| Snapshot store | State at a version/checkpoint. | Yes, if durably persisted. | Shortening replay time. |

In systems requiring recovery, snapshots and event logs belong in durable infrastructure. Replay sinks can enhance the live experience for in-process subscribers, but they do not replace event store persistence and replay.

## 9. Do not use `flatMap` to apply order-dependent events in parallel

An aggregate normally requires events to be applied in sequence order. If each event's state change depends on the prior event's outcome, they cannot be applied concurrently at random.

Avoid:

```java
Flux<OrderState> unsafe = events
    .flatMap(event -> Mono.fromCallable(() -> reducer.apply(sharedState, event)));
```

This snippet also suffers from shared mutable state and non-deterministic completion order. Events can race to update state.

For one aggregate, use sequential accumulation:

```java
Mono<OrderState> rebuilt = events
    .reduce(snapshot.state(), orderReducer::apply);
```

`reduce` applies each element in the order emitted by the publisher. If many aggregates must be processed in parallel, partition by `aggregateId`, process sequentially within each partition, and bound concurrency across aggregates.

```java
Flux<OrderState> rebuiltAggregates = events
    .groupBy(OrderEvent::aggregateId)
    .flatMap(group -> group
        .concatMap(event -> stateService.apply(group.key(), event))
        .last()
    , 16);
```

This example illustrates sequential processing per aggregate with at most 16 concurrent groups. `groupBy` must only be used with bounded cardinality, and every group must be consumed. If aggregate counts are unbounded or long-lived streams have many keys, use fixed partitioning or a durable partitioning mechanism rather than spawning unbounded inner publishers.

## 10. Schema evolution of snapshots and events

Over time, state or event schemas can change. A snapshot written by an older application version may not deserialize directly under a newer version. Persist `schemaVersion` and maintain an upgrade strategy.

Common approaches:

- **Snapshot migration:** transform old snapshots to the new structure before use.
- **Snapshot invalidation:** discard old snapshots and replay from a newer snapshot or the event log if volume permits.
- **Event upcasting:** convert old-version events into current domain forms when reading.
- **Backward-compatible fields:** add fields with default values and avoid changing the meaning of existing fields.

Do not alter the interpretation of an old event without explicit versioning or migration. If a new reducer evaluates historical events under new rules, replayed state may diverge from state computed in the past. For major business rule changes, define explicitly whether to recompute under current rules or preserve historical outcomes.

## 11. Backpressure when replaying large histories

An event log can contain millions of events. Replay must stream events and respect demand rather than loading the entire history into a `List`.

```java
Mono<OrderState> rebuildFromSnapshot(String orderId) {
    return snapshotStore.loadLatest(orderId)
        .defaultIfEmpty(OrderSnapshot.initial(orderId))
        .flatMap(snapshot -> eventStore.readAfter(
                orderId, snapshot.version()
            )
            .limitRate(256)
            .reduce(snapshot.state(), orderReducer::apply)
        );
}
```

`limitRate(256)` splits upstream requests into smaller batches at that boundary. It does not limit how much data the event store preloads internally; the repository must also read via cursors or bounded pages to avoid holding the entire log in memory.

If replay involves blocking I/O, offload that blocking work to `boundedElastic` at the source adapter. If the event store returns a non-blocking publisher, do not add extra schedulers just to switch threads. Reducer state should update sequentially per aggregate, while independent aggregates can be processed concurrently with bounded concurrency.

Snapshots can be triggered by event count or elapsed time. Too short an interval increases snapshot write overhead; too long an interval lengthens restart replay time. Choose the interval based on event rate, snapshot storage cost, target recovery time, and event store capacity.

## 12. Error handling during reconstruction

Replay can fail because the event store is unreachable, a snapshot is invalid, sequences are missing, payloads are incompatible, or the reducer detects a business invariant violation.

Do not save a new snapshot if replay has not completed successfully up to the chosen checkpoint. If an event mid-stream fails, the new accumulator holds only a partial result. Keep the previous snapshot and old checkpoint so recovery can retry.

```java
Mono<OrderState> rebuildSafely(String orderId) {
    return rebuild(orderId)
        .doOnError(error -> log.error(
            "Cannot rebuild order {}", orderId, error
        ));
}
```

`doOnError` only observes errors; it does not turn a failed replay into valid state. If the current snapshot cannot be read, try an older snapshot or replay from the beginning under a clear policy. Never return a default state and continue processing orders as though data had been fully restored.

If an event has an incompatible payload, log the event ID, aggregate ID, and sequence for investigation. Ignoring an event can corrupt state; quarantine or skip only when the business domain defines an explicit compensating rule.

## 13. Testing reducers, snapshots, and replay

Pure reducers can be tested independently with unit tests: the same state and event must produce the same result; duplicate sequences must follow policy; missing sequences must raise an error.

Example testing replay with `StepVerifier`:

```java
OrderState snapshotState = new OrderState(
    "order-42",
    10,
    OrderStatus.PAID,
    new BigDecimal("125.00")
);

Flux<OrderEvent> tail = Flux.just(
    new OrderEvent("order-42", 11, EventType.SHIPPED, null),
    new OrderEvent("order-42", 12, EventType.DELIVERED, null)
);

Mono<OrderState> rebuilt = tail
    .reduce(snapshotState, orderReducer::apply);

StepVerifier.create(rebuilt)
    .assertNext(state -> {
        assertEquals(12, state.version());
        assertEquals(OrderStatus.DELIVERED, state.status());
        assertEquals(new BigDecimal("125.00"), state.paidAmount());
    })
    .verifyComplete();
```

Types `OrderState`, `OrderEvent`, `EventType`, and `orderReducer` in the example represent domain models defined in the application. The test verifies that snapshot version 10 serves as the starting point and only events 11 and 12 are applied.

For thorough coverage, include:

- No snapshot: replay from initial state.
- Snapshot version N: read only events with sequence greater than N.
- Duplicate events: do not mutate state a second time.
- Missing sequence or out-of-order event: replay fails or triggers reconciliation.
- Mismatched snapshot state and version: reject that snapshot.
- Mid-replay failure: do not write a new snapshot/checkpoint.
- Snapshot save failure: event log remains intact and later recovery can replay.
- New events arriving during replay: not missed when transitioning from history to the live stream.
- Legacy schema: migration or upcasting produces the defined result.

When testing timed streams or asynchronous sources, use virtual schedulers and synchronization signals instead of `Thread.sleep`. When testing repositories, verify sequence ordering and cursor boundaries with multi-page datasets.

## 14. Practical scenario: recovering order state after service restart

An order management service persists every change to an event store. Every 500 events per order, the service creates a snapshot. When the service restarts, it must reconstruct state to resume processing updates.

The recovery flow can work as follows:

1. Load the highest-version completely persisted snapshot.
2. Validate schema version, aggregate ID, and consistency between metadata and state.
3. Obtain the event store's cursor or high-water mark.
4. Read events from `snapshot.version + 1` to the high-water mark in sequence order.
5. Use `reduce` to rebuild state; verify duplicates, sequence gaps, and business invariants.
6. If replay succeeds, bring the aggregate into active service and continue consuming new events from the next cursor.
7. Periodically create new snapshots, saving state and version conditionally to prevent version regression.

If a snapshot is corrupted, the service can fall back to an older snapshot or replay from the start. If the event log has a missing sequence, the service must halt recovery for that aggregate and trigger reconciliation; continuing with incomplete data can corrupt downstream business decisions.

For systems with many aggregates, multiple independent aggregates can recover concurrently, while each aggregate still applies its events in order. Concurrency must be bounded according to event store capacity, CPU, memory, and downstream services.

## 15. Snapshot and replay design checklist

- Deterministic reducer, performing no I/O or random generation during replay.
- Events have explicit IDs, aggregate IDs, and sequences/versions.
- Snapshots store state alongside the corresponding version/checkpoint.
- Event store reads post-snapshot events in order with a defined cursor/high-water mark.
- Replay uses `reduce` when only final state is needed; uses `scan` when intermediate states are needed.
- Never load entire histories into collections when streaming is possible.
- Detect duplicates, sequence gaps, and out-of-order events.
- Persist snapshots only after replay to the selected checkpoint succeeds completely.
- Write snapshots conditionally to avoid version regression under multiple consumers.
- Define a handoff protocol from replay to the live stream so new events are not missed.
- Distinguish durable replay from the event store from short-term replay in `Sinks.replay` or `cache`.
- Provide a schema migration or event upcasting strategy.
- Test complete, error, duplicate, gap, crash boundary, and cancel scenarios.
- Bound page size, prefetch, concurrency, and snapshot storage to real resource limits.

Snapshots shorten recovery time by persisting state at a known version; replay applies the remaining history to reconstruct current state. When reducers are deterministic, checkpoints are consistent, and event streams are read in order, systems can restart or rebuild projections while preserving data correctness. Reactor provides `Flux`, `reduce`, `scan`, `concatMap`, and backpressure to organize this process into a controllable and testable pipeline.
