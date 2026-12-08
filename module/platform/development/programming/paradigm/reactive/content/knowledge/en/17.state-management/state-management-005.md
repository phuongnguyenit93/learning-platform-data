# State

## Modeling state with events and accumulation

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A natural way to represent state in this model is to view the current state as the result of sequentially applying events onto an initial state.

Instead of storing only the final value, a system can store events describing what happened: an order was created, an item was added, payment was confirmed, or the order was cancelled. A reducer function takes the current state and an event, and produces the next state. Feeding the event sequence through the reducer yields the intermediate state versions and the final state.

In Reactor, `scan` is the primary operator for emitting each accumulated state as events arrive; `reduce` emits only the final accumulated result after the source completes. Combining these two operators with immutable data, explicit event ordering, and duplicate-event handling policies lets us build state pipelines that are easy to test and observe.

### Learning objectives

After this lesson, you will be able to:

- Describe current state as the accumulated result from an initial state and a sequence of events.
- Design pure, immutable, and independently testable reducers.
- Use `scan` to emit state after each event and `reduce` to compute the final state.
- Choose `scanWith` or `reduceWith` when per-subscription seed initialization is required.
- Ensure events are applied in the right order and detect duplicate or late events.
- Separate event data errors from infrastructure errors when building state.
- Combine snapshots with event logs to recover state without replaying the entire history.
- Test state sequences using `StepVerifier`.

## 1. State is the result of an accumulation

Suppose an account starts with a balance of 100. The system then receives three events:

1. Deposit 50.
2. Pay 30.
3. Refund 10.

State changes with each event:

~~~text
Initial state: 100
AccountCredited(50)  -> 150
PaymentDebited(30)   -> 120
PaymentRefunded(10)  -> 130
~~~

State transitions can be modeled as a function:

\[
S_{n+1} = f(S_n, E_{n+1})
\]

Where:

- \(S_n\) is the state after applying n events.
- \(E_{n+1}\) is the next event.
- \(f\) is the reducer, taking the current state and an event to produce a new state.
- \(S_0\) is the initial state or snapshot used as the starting point.

Given the initial state and an ordered list of events, replaying the same reducer reproduces the same state, provided the reducer is deterministic and does not depend on external data that varies over time.

This is a useful mindset for reactive systems: state does not have to be a mutable variable directly updated by multiple threads. It can be a new value produced whenever an event occurs.

## 2. Designing immutable events and reducers

First, identify the events that can change state. For an account example:

~~~java
sealed interface AccountEvent {
    long amount();

    record Credited(long amount) implements AccountEvent {}
    record Debited(long amount) implements AccountEvent {}
    record RefundIssued(long amount) implements AccountEvent {}
}

record VersionedEvent(
    String aggregateId,
    long version,
    AccountEvent event
) {}

record IdentifiedEvent(
    String id,
    long version,
    AccountEvent event
) {}
~~~

Events describe what happened. Event names should reflect events in the business domain rather than generic technical commands.

Account state can be an immutable record:

~~~java
record AccountState(long balance, long appliedEvents) {
    static AccountState empty() {
        return new AccountState(0, 0);
    }

    AccountState apply(AccountEvent event) {
        return switch (event) {
            case AccountEvent.Credited e ->
                new AccountState(balance + e.amount(), appliedEvents + 1);
            case AccountEvent.Debited e ->
                new AccountState(balance - e.amount(), appliedEvents + 1);
            case AccountEvent.RefundIssued e ->
                new AccountState(balance + e.amount(), appliedEvents + 1);
        };
    }
}
~~~

This example uses switch pattern matching with sealed types, suited for Java versions supporting pattern matching for switch. If a project uses an older Java version, it can be replaced with `instanceof` chains or the visitor pattern.

The reducer can be extracted into a standalone function:

~~~java
AccountState reduce(AccountState current, AccountEvent event) {
    return current.apply(event);
}
~~~

A good reducer typically has these characteristics:

- **Deterministic:** the same state and event always yield the same next state.
- **Side-effect free:** does not write to a database, send HTTP requests, or mutate external variables.
- **Immutable:** creates a new state instead of mutating a shared state object.
- **Well-defined rules:** specifies valid events and how invalid data is handled.
- **Easy to test:** can be invoked directly with a specific state and event.

A pure reducer separates state calculation from event ingestion, storage, and emission. Side effects can live in dedicated workflow steps while accumulation remains predictable.

## 3. Using scan to emit state after each event

`Flux.scan(initial, accumulator)` applies the accumulation function sequentially over elements and emits intermediate values. It is the right operator when downstream needs to observe state after every event.

~~~java
Flux<AccountEvent> events = Flux.just(
    new AccountEvent.Credited(50),
    new AccountEvent.Debited(30),
    new AccountEvent.RefundIssued(10)
);

Flux<AccountState> states =
    events.scan(AccountState.empty(), AccountState::apply);
~~~

Starting from an initial seed balance of 0, the accumulated state sequence consists of the seed and the states after each event:

| Step | Event | Accumulated balance |
|---:|---|---:|
| 0 | Initial seed | 0 |
| 1 | Credited(50) | 50 |
| 2 | Debited(30) | 20 |
| 3 | RefundIssued(10) | 30 |

`scan` is useful for:

- Updating UI views as state changes.
- Producing running metrics from an event stream.
- Tracking the count of open tasks.
- Building an aggregate's state from an event log.
- Testing step-by-step state transitions instead of checking only the final result.

### scan does not replace state persistence

`scan` computes accumulated values within the current subscription. It does not automatically persist state to a database and does not guarantee state survives restarts. If a new Subscriber subscribes to a cold Publisher reading the full event log, it can rebuild state from scratch. If the source is hot and emits only new events, a new Subscriber needs a snapshot or an appropriate replay mechanism for baseline state.

### scanWith when a per-subscription seed is needed

`scan(initial, accumulator)` takes a seed created at assembly time. If the seed is a mutable object or needs separate initialization per subscription, use `scanWith`:

~~~java
Flux<AccountState> states =
    events.scanWith(
        AccountState::empty,
        AccountState::apply
    );
~~~

The supplier creates the seed on subscription. Even so, prefer immutable state so multiple subscriptions never accidentally share and mutate the same seed object.

## 4. Using reduce when only the final state is needed

If downstream needs only the result after the entire source completes, `reduce` is the right choice. This operator accumulates elements and emits a single final result upon source completion.

~~~java
Mono<AccountState> finalState =
    events.reduce(AccountState.empty(), AccountState::apply);
~~~

Key differences:

| Operator | Emitted values | When emitted |
|---|---|---|
| `scan(seed, reducer)` | Seed and intermediate states | Whenever a new state is accumulated |
| `reduce(seed, reducer)` | Final state | When the source completes |
| `scanWith(seedSupplier, reducer)` | Seed and intermediate states | Creates a separate seed per subscription |
| `reduceWith(seedSupplier, reducer)` | Final state | Creates a separate seed per subscription, emits on completion |

For example, if a job reads an event log to build initial state for an aggregate, usually only the final state is needed:

~~~java
Mono<AccountState> rebuild =
    eventStore.readForAccount(accountId)
        .reduce(AccountState.empty(), AccountState::apply);
~~~

If the event log is empty, the seeded overload still emits the initial seed and completes. This differs from `reduce(BiFunction)` without a seed, which requires the first element to initialize accumulation and completes empty when the source has no elements.

When per-subscription state initialization is needed:

~~~java
Mono<AccountState> rebuild =
    eventStore.readForAccount(accountId)
        .reduceWith(AccountState::empty, AccountState::apply);
~~~

Use `reduce` for the final state and `scan` for intermediate states. Do not call `collectList()` and recompute everything if the reducer can process each event directly, because retaining the whole list can consume excessive memory.

## 5. Keeping reducers pure and avoiding side effects in accumulators

Do not mutate a shared state object directly inside `scan` or `reduce`:

~~~java
// Avoid: mutating a shared mutable object.
Flux<List<String>> history =
    events.scan(new ArrayList<>(), (list, event) -> {
        list.add(event.toString());
        return list;
    });
~~~

Every emitted value references the same list, which is mutated further in later steps. A Subscriber holding an older state may see its contents change, destroying state history stability. Multiple subscriptions also risk sharing the mutable seed.

Use immutable state:

~~~java
Flux<List<String>> history =
    events.scan(
        List.<String>of(),
        (current, event) -> {
            List<String> next = new ArrayList<>(current);
            next.add(event.toString());
            return List.copyOf(next);
        }
    );
~~~

Each step creates a new list and emits an unmodifiable value. For large datasets, copying the entire list on every event can be expensive; in those cases, use persistent data structures, appropriately structured state, or emit only the necessary delta/data.

Reducers should also avoid I/O:

~~~java
// Avoid placing database writes inside a reducer.
Flux<AccountState> states =
    events.scan(initialState, (state, event) -> {
        repository.save(event).subscribe();
        return state.apply(event);
    });
~~~

This snippet creates a nested subscription and detaches the side effect from the pipeline lifecycle. If events or state must be persisted, compose the save operation using `concatMap`, `flatMap`, or a workflow with explicit ordering:

~~~java
Flux<AccountState> persistedStates =
    events.concatMap(event ->
        stateRepository.load(accountId)
            .map(state -> state.apply(event))
            .flatMap(next ->
                stateRepository.save(accountId, next)
                    .thenReturn(next)
            )
    );
~~~

This example illustrates serializing load, computation, and save of state. In multi-writer systems, synchronization or optimistic concurrency at the storage layer is still required; `concatMap` only serializes within the current subscription.

## 6. Event ordering determines state

Accumulation often depends on order. Swapping two events can produce different results, especially when an event checks conditions against the current state.

For example:

~~~text
Initial balance: 100
Debited(80), Credited(50) -> 70
Credited(50), Debited(80) -> 70
~~~

In simple addition/subtraction, the final balance matches. However, if the reducer rejects negative balances, ordering changes the outcome:

~~~text
Initial balance: 100
Debited(120), Credited(50) -> debit rejected
Credited(50), Debited(120) -> final balance 30
~~~

Therefore, the system must establish business-meaningful ordering. For aggregate event logs, an increasing sequence number or version is usually needed. Do not rely on incidental query order or inner Publisher completion order.

### Version checks and late events

Version can be stored in state:

~~~java
record VersionedAccountState(long balance, long version) {
    VersionedAccountState apply(VersionedEvent envelope) {
        if (envelope.version() != version + 1) {
            throw new EventSequenceException(
                "Expected version " + (version + 1)
                    + " but received " + envelope.version()
            );
        }

        long nextBalance = switch (envelope.event()) {
            case AccountEvent.Credited e -> balance + e.amount();
            case AccountEvent.Debited e -> balance - e.amount();
            case AccountEvent.RefundIssued e -> balance + e.amount();
        };

        return new VersionedAccountState(nextBalance, envelope.version());
    }
}
~~~

If a version is missing or repeated, the reducer can signal an error so the processing layer can decide to re-read the event log, skip confirmed duplicates, or quarantine the event. Do not reorder events solely by timestamp if clocks across sources are unsynchronized or timestamps do not reflect commit order.

### Duplicate events and idempotency

Message brokers can redeliver an event after a timeout or consumer restart. If the reducer applies the same `Credited(50)` twice, the balance doubles. You can guard against this using processed event IDs or sequence numbers:

~~~java
record DeduplicatingAccountState(
    long balance,
    long version,
    Set<String> appliedEventIds
) {
    DeduplicatingAccountState apply(IdentifiedEvent envelope) {
        if (appliedEventIds.contains(envelope.id())) {
            return this;
        }

        if (envelope.version() != version + 1) {
            throw new EventSequenceException(
                "Expected version " + (version + 1)
                    + " but received " + envelope.version()
            );
        }

        AccountEvent event = envelope.event();
        long nextBalance = switch (event) {
            case AccountEvent.Credited e -> balance + e.amount();
            case AccountEvent.Debited e -> balance - e.amount();
            case AccountEvent.RefundIssued e -> balance + e.amount();
        };

        Set<String> nextIds = new HashSet<>(appliedEventIds);
        nextIds.add(envelope.id());

        return new DeduplicatingAccountState(
            nextBalance,
            envelope.version(),
            Set.copyOf(nextIds)
        );
    }
}
~~~

This illustrates in-state deduplication. Retaining all processed IDs in state can cause unbounded state growth. In large systems, contiguous versions, an inbox/dedup table with retention, or storage-level idempotency are typically used instead. The policy must match replay capabilities and business deduplication requirements.

## 7. Accumulating state per key

A stream may contain events for many aggregates, such as multiple accounts or orders. Never apply all events onto one shared state if each account has independent state.

For a small set of known keys, you can filter by key and accumulate separately:

~~~java
Flux<AccountState> accountAStates =
    allEvents
        .filter(event -> event.aggregateId().equals("A"))
        .map(VersionedEvent::event)
        .scan(AccountState.empty(), AccountState::apply);
~~~

If the number of keys is large or dynamic, `groupBy` can split events by key:

~~~java
Flux<AccountState> states =
    allEvents
        .groupBy(VersionedEvent::aggregateId)
        .flatMap(group ->
            group.scan(
                AccountState.empty(),
                AccountState::apply
            )
        );
~~~

Each group has its own accumulation. However, `groupBy` can retain many open groups and has strict consumption requirements; do not use it unboundedly with uncontrolled key cardinality. Limit active keys, manage group lifecycles, and ensure events for the same aggregate arrive in order.

If order across aggregates does not matter while order within an aggregate must remain sequential, process each group sequentially and different groups concurrently. Concurrency design must account for partition counts, queue sizes, and storage capacity.

## 8. Event log replay and snapshots

When state is computed from event history, recovering after an application restart may require replaying many events. With a long event log, replaying everything from the start is slow. A snapshot stores state at a known version, so recovery only needs to apply events after that snapshot.

~~~mermaid
flowchart LR
    A[Event log from start] --> B[Replay many events]
    B --> C[State at version N]
    D[Snapshot version N] --> E[Restore state]
    E --> F[Replay events N+1 to latest]
    C --> G[Current state]
    F --> G
~~~

Example:

~~~java
Mono<AccountState> rebuildAccount(String accountId) {
    return snapshotStore.load(accountId)
        .defaultIfEmpty(AccountSnapshot.empty(accountId))
        .flatMap(snapshot ->
            eventStore.readAfter(accountId, snapshot.version())
                .reduce(
                    snapshot.state(),
                    AccountState::apply
                )
        );
}
~~~

This example assumes the snapshot holds state and version, and the event store returns only ordered events after that version. When no snapshot exists, the initial state is used. In real code, the reducer should receive versioned envelopes to check sequence; this simplified example uses `AccountState::apply` to focus on the recovery flow.

A snapshot is a recovery speedup, not a replacement for the event log. Ensure the snapshot is saved consistently with its corresponding version. If a snapshot stores state whose version mismatches the event log, the system can miss or double-apply events.

A snapshot creation workflow can:

1. Read the current snapshot and version.
2. Replay subsequent events to compute the new state.
3. Save the state together with the last applied version.
4. Publish the snapshot only after the write succeeds.
5. On recovery, read the snapshot and continue from the next version.

## 9. State streams and latest state for multiple Subscribers

After computing state, multiple components may need to observe updates. An accumulated state stream can be shared:

~~~java
Flux<AccountState> sharedStates =
    eventSource.eventsFor(accountId)
        .scan(AccountState.empty(), AccountState::apply)
        .share();
~~~

`share()` lets active Subscribers observe a single upstream subscription. Late Subscribers do not automatically receive the full emitted state history. If they need the current state immediately upon joining, provide a snapshot or an appropriate replay policy.

When a current state needs its latest value replayed, a `replay().latest()` sink can be used at the state-owning layer:

~~~java
Sinks.Many<AccountState> stateSink =
    Sinks.many().replay().latest();

Flux<AccountState> stateUpdates = stateSink.asFlux();
~~~

When the reducer produces a new state, the owning component emits it through the sink. New Subscribers receive the most recent value and continue receiving subsequent updates. Check `tryEmitNext` results, manage the sink lifecycle, and ensure either a single owner updates state or proper synchronization is in place.

Do not confuse a state stream with an event log. State is a snapshot of accumulated results; an event log is the history of events that occurred. A Subscriber displaying current balance can use a state stream. An auditing system recording transactions needs a durable event log.

## 10. Errors during accumulation

A reducer can detect invalid events, such as negative amounts or bad versions. If the reducer throws an exception inside `scan` or `reduce`, Reactor turns it into `onError` and terminates the stream.

~~~java
Flux<AccountState> states =
    events.scan(AccountState.empty(), (state, event) -> {
        if (event.amount() <= 0) {
            throw new InvalidEventException("amount must be positive");
        }

        return state.apply(event);
    });
~~~

Do not silently drop an invalid event if doing so corrupts state. Choose one of these policies:

- Halt state construction and report an error for investigation.
- Quarantine the bad event to a dead-letter queue and continue if business rules permit.
- Return an `Applied` or `Rejected` result to represent each event's outcome explicitly.
- Re-read from the authoritative source or another snapshot if the error stems from missing data.

If per-event error isolation is desired, design the reducer to return a result type instead of throwing and terminating the entire chain:

~~~java
sealed interface ApplyResult {
    record Applied(AccountState state) implements ApplyResult {}
    record Rejected(String eventId, String reason) implements ApplyResult {}
}
~~~

Then a separate step can classify results, emit the new state on success, and record rejected events. Do not continue accumulating from the old state without recording skipped events, because the final state may no longer represent the complete history.

Infrastructure errors when reading the event log must be handled differently from reducer errors. Retrying data reads may make sense if the source supports it; retrying a business-invalid event will not make it valid.

## 11. Testing reducers and scan/reduce pipelines

Pure reducers should be unit-tested independently first:

~~~java
@Test
void appliesAccountEventsInOrder() {
    AccountState initial = AccountState.empty();

    AccountState afterCredit =
        initial.apply(new AccountEvent.Credited(50));

    AccountState afterDebit =
        afterCredit.apply(new AccountEvent.Debited(20));

    assertThat(afterDebit.balance()).isEqualTo(30);
    assertThat(afterDebit.appliedEvents()).isEqualTo(2);
}
~~~

Then test the sequence with `StepVerifier`:

~~~java
Flux<AccountState> states =
    Flux.just(
        new AccountEvent.Credited(50),
        new AccountEvent.Debited(20),
        new AccountEvent.RefundIssued(5)
    )
    .scan(AccountState.empty(), AccountState::apply);

StepVerifier.create(states)
    .expectNext(new AccountState(0, 0))
    .expectNext(new AccountState(50, 1))
    .expectNext(new AccountState(30, 2))
    .expectNext(new AccountState(35, 3))
    .verifyComplete();
~~~

The test verifies the initial seed and every intermediate state. If the output contract should not emit the seed, drop the seed explicitly downstream or design the API to emit only post-event states; test strictly against the chosen contract.

Test `reduce` emitting only the final state:

~~~java
Mono<AccountState> finalState =
    Flux.just(
        new AccountEvent.Credited(50),
        new AccountEvent.Debited(20),
        new AccountEvent.RefundIssued(5)
    )
    .reduce(AccountState.empty(), AccountState::apply);

StepVerifier.create(finalState)
    .expectNext(new AccountState(35, 3))
    .verifyComplete();
~~~

Additional cases worth testing:

- Empty event log: is the final state the seed?
- Out-of-version event: the pipeline must error or quarantine per policy.
- Duplicate event: does the reducer properly ignore matching event IDs?
- Two swapped events: does state change as expected?
- Multiple aggregates: does each group maintain independent state?
- Mid-stream source failure: does downstream receive the error or partial state according to contract?
- Subscriber cancellation: does the event source stop or release resources?
- Do snapshot and event log restore the exact same state?

## 12. Common misconceptions

- **`scan` and `reduce` are the same:** `scan` emits intermediate states; `reduce` emits only the final accumulated result when the source completes.
- **`scan` automatically persists state:** `scan` only computes and emits values within a subscription; durable persistence requires a separate store.
- **A mutable seed can be shared safely:** multiple subscriptions may accidentally share and mutate the same object; use immutable state or per-subscription seeds via `scanWith`.
- **A reducer can call a database or HTTP:** reducers should be pure and deterministic; compose I/O using operators outside the reducer.
- **Event order does not matter:** many business rules depend on order; explicit versions or sequences are needed.
- **Timestamps are enough to sort every event:** clocks can drift, and timestamps do not necessarily represent commit order.
- **Retrying events is always safe:** replaying events can duplicate side effects; event IDs, versions, and idempotency are needed.
- **Snapshots replace event logs:** snapshots speed up recovery but do not retain the full history needed for auditing.
- **`share()` gives late Subscribers the current state:** `share` only shares live ongoing signals; late joiners need a snapshot or `replay().latest()`.
- **A single event error can be arbitrarily ignored:** dropping events unrecorded can corrupt state and break reconciliation.

## 13. Practice exercise

An order management system stores events:

- `OrderCreated(orderId, total)`
- `ItemAdded(orderId, itemId, price)`
- `PaymentConfirmed(orderId, paymentId)`
- `OrderCancelled(orderId, reason)`

Design the state accumulation model:

1. Identify the fields needed in `OrderState`.
2. Write an immutable reducer for each event type.
3. Use `scan` to emit state after each event and `reduce` to obtain the final state.
4. If `PaymentConfirmed` arrives before `OrderCreated`, how should the system handle it?
5. How can a redelivered duplicate `ItemAdded` be detected?
6. With millions of events, which state and version should a snapshot store?
7. An admin dashboard needs the latest state when opened late; should it use a direct event stream, a snapshot, or `replay().latest()`?
8. Write tests confirming that out-of-order and duplicate events do not corrupt the order total.

**Hint:** keep aggregate ID and version on every event envelope. The reducer should validate the next version and applied event IDs. Use immutable state, separating event reads/writes from reducer computation. Snapshots should store state alongside the last applied version; on recovery, replay from the next version. The dashboard can read a snapshot and then subscribe to the update stream, while the event log remains the canonical history.

## Conclusion

Modeling state with events and accumulation views current state as the result of sequentially applying events onto a seed. Pure, immutable reducers make state transitions deterministic, easy to test, and replayable. In Reactor, `scan` emits intermediate states per event while `reduce` produces the final state upon source completion; `scanWith` and `reduceWith` are useful when seeds must be created per subscription. To keep state reliable, preserve per-aggregate ordering, detect duplicate or out-of-version events, keep I/O out of reducers, and combine snapshots with event logs for fast recovery. When these rules are verified with `StepVerifier`, state pipelines become far more predictable and maintainable in the reactive ecosystem.
