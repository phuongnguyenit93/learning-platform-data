# Relationships and Differences Between Classical FRP and Event Stream Libraries

In the **Functional Reactive** chapter of the `REACTIVE_PROGRAMMING` module, we learn how to model asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. Libraries such as Reactor and RxJava help build reactive applications using asynchronous data sequences. However, they are not synonymous with every classical **Functional Reactive Programming (FRP)** model.

Classical FRP focuses on representing time-varying values and events occurring at specific points in time. Modern event stream libraries focus more on transporting, transforming, and consuming asynchronous elements through a pipeline. Both approaches share the idea of declaratively expressing transformations and combining streams, yet differ in their time models, state semantics, synchronization, scheduling, and consumption-rate control.

Understanding this boundary helps choose the right tool: use streams when processing event sequences, use state models when consistent current values are needed, and combine both when an application must both react to events and maintain derived state.

## 1. Classical FRP Models Values Over Time

In classical FRP literature, two central concepts are typically **Behavior** and **Event**:

- **Behavior** represents a value that changes over time. It can be modeled conceptually as a function from time to value: `B(t)`. Examples: current temperature, cursor position, or current volume.
- **Event** represents discrete occurrences at specific points in time. Examples: a button click, receiving a message, or a sensor reporting a change.

Suppose room temperature changes over time. The Behavior `temperature` gives the temperature at any moment. The Event `temperatureAlert` only appears when temperature crosses a threshold. A Behavior exists and can be sampled even when no new event occurs; an Event has a value only at its occurrences.

```text
Time:            t0       t1       t2       t3       t4
Event:                    report 27          report 31
Behavior:        25       27       27       31       31
```

This diagram illustrates a hold-latest Behavior: between two updates, the value remains current. It does not mean every FRP implementation stores data this way. Some systems represent Behaviors as sampling functions; others use dependency graphs and time-driven update mechanisms.

In FRP, combinations can be described directly over time-varying values. If `temperature` and `humidity` are two Behaviors, a derived Behavior `comfort` can be defined from both values at the same point in time:

\[
comfort(t) = f(temperature(t), humidity(t))
\]

The key idea is that the expression describes the relationship between values, while the FRP system is responsible for maintaining that relationship when inputs change.

## 2. Modern Event Stream Libraries Model Signal Sequences

In Reactor and RxJava, data is typically represented by Publishers such as `Flux<T>` or `Mono<T>`. A Publisher emits `onNext` signals and terminates with `onComplete` or `onError`. A `Flux<T>` can emit zero, one, or many elements; `Mono<T>` emits at most one element.

```java
Flux<TemperatureReading> readings = sensor.readings();

Flux<TemperatureReading> alerts = readings
    .filter(reading -> reading.celsius() >= 30);
```

`readings` is a sequence of elements. `filter` creates another Publisher that emits only elements satisfying the predicate. The pipeline describes how emitted events are transformed; it does not implicitly create a Behavior that can be sampled at any point in time.

A stream library can provide operators such as `map`, `filter`, `scan`, `combineLatest`, `sample`, `window`, or `buffer`. These operators support many ways of building state and handling time, yet their exact semantics remain grounded in signals, subscriptions, schedulers, and library policies.

| Aspect | Classical FRP | Modern Event Stream Libraries |
|---|---|---|
| Modeling primitives | Behavior and Event | Publisher/Observable, elements, and signals |
| Time | Values are understood as functions of time; Events occur at points in time | Signal sequences emitted in order and execution schedule |
| Current state | Behavior is a core concept in many models | Typically built from `scan`, replay, cache, or a state holder |
| Data combination | Relationships among values over time | Operators combining signal sequences by emission rules |
| Synchronization | Some systems offer consistent update semantics avoiding intermediate states | Depends on operators, schedulers, queues, and subscriptions |
| Rate control | Depends on model and implementation | Reactive Streams has demand/backpressure; Observable has no demand |
| Termination | Behavior may be viewed as existing over the application's time domain | Subscriptions can complete or error explicitly |

Do not treat this table as an absolute boundary. FRP encompasses diverse lines of research and implementations; stream libraries can also offer state abstractions. The table highlights common differences between the Behavior/Event model and Publisher/Subscriber pipelines.

## 3. Shared Principle: Declare Relationships Instead of Stepping Imperatively

Both FRP and stream libraries encourage describing transformations with functions and operators. Rather than writing loops, temporary variables, and nested callbacks, we describe how input data is transformed.

Stream example:

```java
Flux<OrderTotal> totals = orders
    .filter(Order::isPaid)
    .map(order -> new OrderTotal(order.id(), order.amount()));
```

Accumulated state example:

```java
record CartState(List<CartItem> items, BigDecimal total) {
    CartState add(CartItem item) {
        List<CartItem> nextItems = new ArrayList<>(items);
        nextItems.add(item);
        return new CartState(
            List.copyOf(nextItems),
            total.add(item.price())
        );
    }
}

Flux<CartState> cartStates = cartEvents
    .scan(initialCartState, (state, event) ->
        event instanceof ItemAdded added
            ? state.add(added.item())
            : state
    );
```

In the second example, `scan` turns an event sequence into a sequence of state snapshots. Each event produces a new state version. This uses a stream to approximate part of the Behavior idea, yet `Flux<CartState>` remains a sequence of snapshots emitted per subscription; it does not automatically become a classical Behavior with independent continuous-time semantics.

State update functions should be pure whenever possible: the same state and the same event produce the same new state. Side effects such as database writes, sending notifications, or API calls should be placed in deliberate steps where retries, errors, and idempotency can be controlled.

## 4. Differences in Time: Continuous, Discrete, and Processing Time

A Behavior in an FRP model is usually understood as a value over time, not just a list of values emitted on update. In a Reactor pipeline, elements have emission times and processing times on schedulers. Those two timestamps can differ from when the event actually occurred at the source.

When processing events from a network or message broker, distinguish:

- **Event time**: when the event occurred at the source and was recorded in the payload.
- **Processing time**: when the application receives or processes the event.
- **Emission time**: when the Publisher emits the signal downstream; this time can be affected by queues and schedulers.

For example, a sensor records a temperature at 10:00:00, but the network delivers the message to the application at 10:00:03. If the pipeline updates state in arrival order, an older message can overwrite a newer state. If business rules require state by event time, check timestamps or sequence numbers, handle late-arriving events, and define an acceptable lateness bound.

Operators such as `window(Duration)` or `buffer(Duration)` group by the processing time of the scheduler used by the operator, unless the library or API is explicitly configured to use event time. Do not assume a time window in Reactor is equivalent to an event-time window in a distributed stream-processing system.

## 5. Glitches and Consistency When Combining Multiple Values

A concern addressed in many FRP models is the **glitch**: an observer of combined state may temporarily see an inconsistent intermediate combination of values while multiple dependent sources are updating.

Suppose `total` is computed from `price` and `quantity`:

\[
total = price \times quantity
\]

When both `price` and `quantity` change in a single business operation, the system may need to ensure observers only see the complete new pair of values. If an observer receives the new `price` update first while `quantity` is still old, it may temporarily compute a `total` that belongs to no valid business state.

Some FRP implementations use dependency graphs and transaction/tick-based update mechanisms to avoid emitting such intermediate states. Not every library labeled FRP offers the same guarantees; always inspect the update semantics of the implementation.

In Reactor, `combineLatest` combines the latest value received from each Publisher:

```java
Flux<Price> prices = priceUpdates;
Flux<Quantity> quantities = quantityUpdates;

Flux<Total> totals = Flux.combineLatest(
    prices,
    quantities,
    (price, quantity) -> new Total(
        price.value().multiply(BigDecimal.valueOf(quantity.value()))
    )
);
```

`combineLatest` emits after each source has emitted at least one value, and then emits a result whenever any source updates. If `price` and `quantity` are emitted separately, downstream can receive an intermediate result between the two emissions. `combineLatest` does not automatically know that two signals belong to the same logical transaction.

If two values must be observed as a single consistent unit, emit them in the same snapshot object or use a composite event:

```java
record PriceQuantity(BigDecimal price, int quantity) {}

Flux<Total> totals = priceQuantityUpdates
    .map(snapshot -> new Total(
        snapshot.price().multiply(BigDecimal.valueOf(snapshot.quantity()))
    ));
```

In this approach, each input element already holds a consistent pair of values. Designing update boundaries is often more important than merely picking a combination operator.

## 6. State Switching and Changing Sources Over Time

FRP often needs to express dynamic relationships: a Behavior can switch to depending on a different source when an event occurs. Stream libraries support part of this behavior through operators such as `switchMap` or `switchOnNext`.

Search UI example: each new query triggers a request; results of the old query are no longer needed once the user types new input.

```java
Flux<SearchResult> results = searchTerms
    .debounce(Duration.ofMillis(250))
    .distinctUntilChanged()
    .switchMap(term -> searchClient.search(term));
```

`switchMap` switches to a new inner Publisher when a new query arrives and cancels the subscription of the previous inner Publisher. This is one way to express changing the active source in response to events. It is not synonymous with every Behavior-switching construct in classical FRP; cancellation of old requests is also only effective to the extent the underlying API supports cancellation.

If every old request must still finish and have its result processed, `switchMap` is unsuitable. In that case, consider `flatMap` or `concatMap` depending on concurrency and ordering requirements.

## 7. Backpressure as a Distinct Strength of Reactive Streams

A major distinction of Reactive Streams is that demand is explicitly expressed via `Subscription.request(n)`. A Subscriber can request how many elements it wants to receive, and a Publisher honors the contract by not emitting `onNext` beyond the granted demand.

Reactor `Flux` and RxJava `Flowable` implement this model. When downstream processes slowly, demand propagates back upstream; operators can use prefetching, buffering, or overflow policies to coordinate rates.

```java
Flux<Integer> values = Flux.range(1, 5)
    .limitRate(2);
```

`limitRate` throttles requests sent upstream into smaller batches. It is helpful when the source honors backpressure. A hot source that does not honor demand requires a buffer/drop policy or a dedicated adapter.

One should not conclude that classical FRP lacks rate control. FRP implementations may use pull, sampling, transactions, or custom mechanisms to control computation. The difference is that Reactive Streams backpressure has a standardized demand protocol between Publisher and Subscriber, which is not a mandatory property of every FRP model.

## 8. Schedulers and Evaluation Timing

In stream libraries, schedulers are an explicit part of the execution model. Reactor uses `subscribeOn` to control where upstream subscription begins and `publishOn` to switch downstream signals onto another scheduler.

```java
Mono<Report> report = Mono.fromCallable(
        () -> blockingRepository.loadReport(reportId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::calculateSummary);
```

The blocking repository task runs on `boundedElastic`; computations after `publishOn` run on a `parallel` worker. These boundaries affect when callbacks execute and the observed ordering of signals. They do not turn data into a Behavior or guarantee synchronized updates across multiple sources.

Some classical FRP systems provide update semantics tied to logical time or transactions. Therefore, when translating an FRP model into Reactor, proactively decide where scheduler boundaries belong, how snapshots are assembled, and how concurrent updates are handled.

## 9. Using Reactor to Build a State Projection

A practical way to combine both ideas is to store events as a `Flux<DomainEvent>` and create a state projection using `scan`. Order status example:

```java
sealed interface OrderEvent permits OrderCreated, OrderPaid, OrderCancelled {}

record OrderCreated(String orderId) implements OrderEvent {}
record OrderPaid(String orderId) implements OrderEvent {}
record OrderCancelled(String orderId) implements OrderEvent {}

enum OrderStatus { NEW, PAID, CANCELLED }

record OrderState(String orderId, OrderStatus status) {
    OrderState apply(OrderEvent event) {
        if (event instanceof OrderCreated created) {
            return new OrderState(created.orderId(), OrderStatus.NEW);
        }
        if (event instanceof OrderPaid paid) {
            return new OrderState(paid.orderId(), OrderStatus.PAID);
        }
        if (event instanceof OrderCancelled cancelled) {
            return new OrderState(cancelled.orderId(), OrderStatus.CANCELLED);
        }
        throw new IllegalArgumentException("Unsupported event type: " + event);
    }
}
```

The state sequence can be created as:

```java
Flux<OrderState> states = orderEvents
    .scan(initialState, OrderState::apply);
```

`scan` emits the initial state and each subsequent state after applying an event. If multiple subscribers need the same latest state, the projection can be shared and the latest element replayed:

```java
Flux<OrderState> sharedCurrentState = states
    .replay(1)
    .refCount(1);
```

`replay(1)` retains the single most recent state; `refCount(1)` connects automatically when a subscriber arrives and disconnects when the last subscriber leaves. With a cold source, a new subscription after disconnection may re-run the source and reducer. If state must persist long-term, choose an explicit lifecycle or state store rather than relying on `refCount` by default.

This is a state projection built from an event stream. It resembles a Behavior in that it provides a current value and updates, yet it retains Reactor's Publisher/Subscriber semantics: each subscriber has its own subscription, demand, and cancellation.

## 10. When to Use FRP vs. When to Use a Stream Library?

| Problem | Suitable Approach | Reason |
|---|---|---|
| Computing UI values from multiple current values | Behavior model or reactive state holder | Focuses on current state and relationships among values |
| Processing broker messages element by element | `Flux`/`Flowable` | Needs pipelines, error handling, concurrency, and backpressure |
| Building state from an event log | Stream + reducer (`scan`) + state store | Needs event history and current projection |
| Updating UI with the latest value | State holder/replay latest combined with streams | New subscribers need the current snapshot |
| Audio signal processing or continuous time-series math | FRP or specialized signal library | May need a more exact time and sampling model |
| Calling async services and combining results | `Mono`/`Flux` | Needs composition, cancellation, timeouts, and error handling |

There is no need to force an entire application into a single model. A system can use Reactor to receive and process events, durably persist events, and update a state holder for the UI or components needing the current snapshot.

## 11. Testing the Difference Between Event Sequences and State

`StepVerifier` can verify how `scan` turns events into state snapshots:

```java
OrderState initial = new OrderState("order-1", OrderStatus.NEW);

Flux<OrderEvent> events = Flux.just(
    new OrderPaid("order-1"),
    new OrderCancelled("order-1")
);

Flux<OrderState> states = events
    .scan(initial, OrderState::apply);

StepVerifier.create(states)
    .expectNext(initial)
    .expectNext(new OrderState("order-1", OrderStatus.PAID))
    .expectNext(new OrderState("order-1", OrderStatus.CANCELLED))
    .verifyComplete();
```

The test verifies that each event produces the next state snapshot. Additional tests should cover out-of-order events, duplicate events, source errors, and subscriber cancellation. If derived state depends on multiple sources, test cases where sources update separately to verify whether intermediate snapshots are emitted.

For shared Behaviors or state holders, test late subscribers to verify they receive the most recent snapshot before subsequent updates. For event streams requiring history preservation, verify that no events are lost due to buffering, dropping, or unexpected cancellation.

## 12. Common Misconceptions

| Misconception | Why It Is Incorrect | Correct Understanding |
|---|---|---|
| Every `Flux` is a Behavior | `Flux` is a Publisher emitting signal sequences and does not necessarily retain current state | Use a reducer/state holder when state is needed |
| `combineLatest` always avoids glitches | It combines the latest values on each emission | Emit a composite snapshot when multiple values must update atomically |
| `scan` creates a classical Behavior | `scan` emits a state sequence per subscription | It is a way to build a state projection from an event stream |
| Classical FRP and Reactive Streams are the same standard | The two concepts have different goals and contracts | FRP is a family of time-based reactive models; Reactive Streams is a Publisher–Subscriber protocol with demand |
| Schedulers define business time semantics | Schedulers determine where callbacks run | Use event time/sequence numbers for business ordering |
| Backpressure exists in every Observable | Observable has no request protocol | Use `Flux`/`Flowable` when backpressure is needed |
| Replay latest retains full history | Bounded replay retains only the configured number of elements | Use a separate event store if full history is required |

## 13. Design Workflow for Hybrid Systems

When an application both processes events and maintains state, determine:

1. **What is an event?** Define domain signals with clear IDs, timestamps, and payloads.
2. **What is the current state?** Identify the snapshot or Behavior that consumers need.
3. **Is the reducer pure?** Same state and event should produce the same next state; place side effects in a separate step.
4. **What clock defines event order?** Distinguish event time from processing time and handle late events.
5. **Do multiple sources need atomic updates?** If yes, emit a composite snapshot or use a transaction mechanism rather than assuming `combineLatest` groups emissions into one transaction.
6. **Does downstream need backpressure?** Use Reactive Streams-compliant Publishers and configure appropriate buffer/overflow policies.
7. **How long is state shared?** Choose replay, cache, or a state store based on lifecycle and subscriber count.
8. **What needs testing?** Verify event sequences, snapshots, late subscribers, duplicate events, errors, cancellation, and concurrent updates.

Classical FRP offers a way to think about Behaviors and Events as values and occurrences tied to time. Reactor and RxJava provide tools for executing asynchronous event pipelines with clear contracts for subscriptions, signals, demand, cancellation, and schedulers. The two approaches complement each other: use streams to ingest and transform events, reducers to build state, and publish current snapshots to components that observe Behavior. The key is not to equate a signal sequence with a current value, nor assume a stream operator automatically provides all the time and consistency semantics of classical FRP.
