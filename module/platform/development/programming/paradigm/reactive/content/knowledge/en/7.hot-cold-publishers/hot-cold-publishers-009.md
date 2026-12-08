# Hot and Cold Publishers

## Choosing Hot or Cold Sources for Events, I/O, and State

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. With Reactor, `Mono` and `Flux` help describe data sources, compose operators, control schedulers, handle errors, and test pipelines. When designing a data source, a decision with major impact on overall system behavior is choosing a **cold Publisher** or a **hot Publisher**.

A cold source typically creates an independent execution for each Subscriber. A hot source typically shares a single signal-emission process across multiple Subscribers; late subscribers may receive only events emitted from the time they join, unless the source has a storage or replay mechanism. Neither option is always right. We must consider the meaning of the data, when Subscribers appear, I/O cost, requirements against losing events, retry behavior, and how shared state is managed.

### Learning Objectives

After this lesson, you can:

- Distinguish cold and hot Publishers based on data emission lifecycle and multi-Subscriber behavior.
- Choose the appropriate source for I/O operations, live event streams, and latest state.
- Predict the impact of multiple subscriptions on queries, side effects, and resource costs.
- Use `share`, `replay`, `cache`, and `Sinks.Many` for their intended purposes.
- Choose policies for late-arriving Subscribers, slow Subscribers, and events that must not be lost.
- Test cold/hot behavior, sharing, replay, and cancellation using Reactor Test.

## 1. Cold and Hot Describe Source Lifecycles

The most important difference is the relationship between subscriptions and the data emission process.

A **Cold Publisher** usually starts a new execution when each Subscriber subscribes. Each Subscriber receives its own stream, typically starting from the beginning of the source. Familiar examples are `Flux.fromIterable(list)`, `Mono.fromCallable(...)`, or a data-querying Publisher created per subscription.

A **Hot Publisher** shares an ongoing emitter or a common emission process across Subscribers. The source may already have emitted before a Subscriber subscribes. New Subscribers typically observe only signals from the time they join, unless the source has a replay or history retention policy.

| Characteristic | Cold Publisher | Hot Publisher |
|---|---|---|
| Relationship with subscription | Each subscription typically starts its own execution | Subscribers can observe a single emission process together |
| Late-arriving Subscriber | Typically receives the stream from the beginning | May miss items emitted before subscribing |
| Side effects at source | May repeat according to subscription count | Typically belong to one shared emission process |
| Demand and cancellation | Each subscription has its own demand and lifecycle | Source needs a policy coordinating multiple Subscribers |
| Common use cases | Queries, computations, request/response | Live events, shared state updates, shared sources |
| Decision required | Is re-running the work per Subscriber acceptable? | Is replay, buffering, dropping, or durable storage needed? |

Cold/hot is a behavioral property of a Publisher, not merely a class name. A source may start cold and then be shared via operators so multiple Subscribers share one upstream subscription. A hot source may also provide replay so late Subscribers receive a portion of history.

## 2. Choosing Sources for I/O Operations

For a request/response operation, a cold Publisher is usually the natural choice. Each subscription represents one execution of the request. This fits when each call needs an independent result or needs to read the latest state from an external system.

For example, a WebClient request described as a Publisher:

~~~java
Mono<Customer> customer =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);
~~~

With standard usage, the HTTP request executes when the Publisher is subscribed. If the same `customer` variable is subscribed twice, the application may send two HTTP requests. Therefore, never assume a `Mono` variable executes only once.

A reactive repository source is also typically consumed per subscription:

~~~java
Flux<Order> pendingOrders =
    orderRepository.findByStatus(OrderStatus.PENDING);
~~~

Each subscription may open a new query or read depending on the adapter and repository implementation. This is useful if two tasks need to read data independently, but can cause duplicate load if subscribed multiple times inadvertently.

### When You Need to Share One I/O Call

Suppose two components need the same configuration result and calling the configuration service is expensive. You can share the result using `cache()`:

~~~java
Mono<Configuration> configuration =
    Mono.defer(configClient::load)
        .cache();
~~~

In this example, the source is created when the first subscription arrives; `cache()` stores the emitted signal so subsequent Subscribers reuse the cached result. This changes semantics from each Subscriber executing the source independently to sharing a single result.

Before using cache, determine:

- Does the data change frequently, and how long is it valid?
- Are empty results or errors cached?
- Is the cache refreshed upon change, or does it exist only for the object's lifetime?
- Is using the same result across multiple requests acceptable?

Do not cache an operation with side effects such as payment or transaction recording merely to avoid multiple subscriptions. Design idempotency and dedicated business policies. Sharing a result does not replace duplicate-execution protection at the service layer.

### When You Need to Share an In-Flight Request

Sometimes multiple Subscribers arrive nearly simultaneously and need to observe a single ongoing call together. Sharing operators can help avoid creating multiple upstream subscriptions. However, distinguish sharing an active execution from caching results over a long period. Choose the policy based on Subscriber count, arrival timing, behavior when all Subscribers leave, and whether results must be replayed to latecomers.

## 3. Choosing Sources for Live Events

Events from UIs, sensors, WebSockets, system callbacks, or a running notification stream usually have hot characteristics. The source emits events over time, while Subscribers can join or leave at different moments.

For example, an in-application event emitter can use `Sinks.Many`:

~~~java
Sinks.Many<OrderEvent> sink =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<OrderEvent> liveEvents = sink.asFlux();

liveEvents.subscribe(event ->
    auditService.record(event)
);

liveEvents.subscribe(event ->
    dashboard.update(event)
);

Sinks.EmitResult result = sink.tryEmitNext(
    new OrderEvent(orderId, "PAID")
);

if (result.isFailure()) {
    log.warn("Event was not accepted: {}", result);
}
~~~

With a multicast sink, participating Subscribers observe emitted events together. `tryEmitNext` returns a result so the application can detect cases where emission fails—for example, due to sink state or concurrent emission rules. In real applications, handle emission results instead of ignoring them.

A Subscriber subscribing after an event was emitted generally does not receive older events from this multicast sink. If a dashboard needs current state as soon as the screen opens, using only a live event stream may not suffice. You need to supply a state snapshot as well or choose a source that replays the latest value.

### Not All Hot Events Are Unreplayable

Hot does not mean data is inevitably lost when a Subscriber arrives late. A message broker can store events long-term and let consumers read again from an offset or saved position. A source can replay a number of recent elements. An adapter can create a cold Publisher for each consumer even though underlying data comes from a broker.

Therefore, when integrating Kafka, message brokers, WebSockets, or event buses, read the adapter's contract carefully: where does a new subscription start, how are offsets managed, do events have retention, when do acknowledgements occur, and how does a slow Subscriber affect the source? The hot/cold label alone does not answer durability and delivery questions.

## 4. Choosing Sources for Shared State

State and events serve different purposes:

- **Events** indicate that something happened: an order was paid, a sensor detected a change, a user clicked a button.
- **State** describes the current situation: what status an order is currently in, what the current temperature is, what configuration currently applies.

If new Subscribers need to know the current value, we typically need a state source capable of replaying the latest value. In Reactor, this can be illustrated with a replay sink holding only the most recent value:

~~~java
Sinks.Many<DeviceState> stateSink =
    Sinks.many().replay().latest();

Flux<DeviceState> stateUpdates = stateSink.asFlux();

stateSink.tryEmitNext(initialState);

// Late-arriving Subscribers also receive the most recent state.
stateUpdates.subscribe(state ->
    dashboard.showState(state)
);

// When state changes:
stateSink.tryEmitNext(updatedState);
~~~

`replay().latest()` retains the newest signal so late-arriving Subscribers receive the most recent snapshot and then continue observing new updates. This fits state where a newer value supersedes older values.

If multiple recent values must be kept, consider size-bounded replay. If complete history is needed, an in-memory replay sink does not replace durable storage or an event log. Consider capacity, retention duration, and behavior upon application restarts.

Do not use a latest policy for events where every element carries business meaning. For instance, skipping an intermediate temperature update may be acceptable if a screen needs only the newest value; skipping a refund command or an audit event may be unacceptable.

## 5. Converting a Cold Source into a Shared Source

A cold source can be shared to avoid re-executing upstream for each Subscriber. Reactor provides operators such as `share()`, `publish()`, and `replay()`.

### `share()`: Sharing Signals Among Participating Subscribers

~~~java
Flux<Price> sharedPrices =
    priceClient.streamPrices()
        .share();
~~~

`share()` shares one upstream subscription among concurrently participating Subscribers. The source usually connects when the first Subscriber subscribes; late Subscribers receive signals from the time they join without replaying past history. Connection lifecycle depends on Subscriber count and the operator's ref-count policy.

Use `share()` when multiple components need to observe the same live stream and do not need history replay. For example, two components tracking market prices together while active.

### `replay()`: Sharing and Replaying Partial History

~~~java
Flux<Price> latestPrices =
    priceClient.streamPrices()
        .replay(1)
        .autoConnect(1);
~~~

This example creates a shared source that replays the single most recent element. New Subscribers can receive the most recently emitted value and then continue receiving new data. `autoConnect(1)` starts connecting when at least one Subscriber is present and keeps the connection alive once established. Consequently, if all Subscribers leave, the upstream source may continue running. Explicit lifecycle ownership and a shutdown policy are needed for this connection style.

Policies to distinguish:

| Usage | What New Subscribers Receive | Source Lifecycle |
|---|---|---|
| Original Cold Publisher | Typically receives a fresh stream from the start | Each subscription has its own execution |
| `share()` | Signals from the time of joining | Shares connection via ref-count |
| `replay(1).autoConnect(1)` | Most recent value and new signals | Connects after first Subscriber, keeps running |
| `cache()` on Mono | Cached signal | Retains result according to cache policy |

These operators alter upstream subscription count, replay behavior, and connection lifecycle. They do not automatically create durable storage guarantees or exactly-once processing.

## 6. Backpressure and Slow Subscribers

With a cold Publisher, each Subscriber typically has its own demand and the source can produce data according to that Subscriber's demand. With a hot source, emission rate may be determined externally. A sensor or UI callback can emit events without waiting for Subscribers to request more.

When a hot source outpaces consumption capacity, choose an explicit policy:

- **Buffer:** hold events for Subscribers to process later. Requires capacity bounds and rules when full.
- **Drop:** discard some elements when Subscribers cannot keep up. Use only when business rules permit losing elements.
- **Latest:** keep only the newest value. Fits continuous state or updates where older values are no longer needed.
- **Error:** signal an error when unable to accept more data, so the caller handles overload.
- **Durable queue/log:** store events durably so consumers can resume or reread after failures, suitable for critical delivery requirements.

Do not choose an unbounded buffer just to avoid emission errors. If input rate persistently exceeds processing rate, the queue grows until memory is exhausted or latency exceeds limits. With hot multicast sources, consider both the slowest Subscriber and how the sink distributes demand/buffers across Subscribers.

For example, if a dashboard needs only the latest state, latest can be used. If audit must record every event, do not use drop/latest on the audit branch. You can separate the two needs: persist events into a durable mechanism for audit while emitting snapshots/latest for the dashboard.

## 7. Decision Table by Data Type

| Scenario | Starting Choice | Rationale and Checks Needed |
|---|---|---|
| Reading customer profile per request | Cold `Mono` | Each request needs an independent result; consider cache if sharing is required |
| Querying list of pending orders | Cold `Flux` | Each job run may need a fresh read; control subscription count |
| Calling payment service | Cold Publisher per command | Each command is a distinct task; protect with idempotency, timeouts, and bounded retries |
| Live market prices for multiple screens | Hot shared `Flux` | Avoid opening multiple upstream connections; decide whether late Subscribers need replay |
| Latest device state | Hot replay latest | New Subscribers need current snapshot and subsequent changes |
| Audit events that must not be lost | Durable event log/queue | Needs retention, offset/ack, and reread capability; in-memory hot alone is insufficient |
| Pure computation per request | Cold `Mono`/`Flux` | Each Subscriber gets an independent result, easy to test |
| Single configuration load shared across callers | Cold upstream combined with TTL cache | Avoids repeated calls, though expiration and refresh behavior must be defined |

This table is a starting point. A system can combine multiple patterns: a cold source executes a query and then shares the result stream; a durable event log feeds separate cold workers; a hot replay state emits the latest snapshot.

## 8. Risks of Choosing Wrong

### Repeated Side Effects from Multiple Subscriptions

~~~java
Mono<Receipt> receipt =
    paymentClient.charge(command);

receipt.subscribe(this::recordReceipt);
receipt.subscribe(this::sendConfirmation);
~~~

If `charge` is a cold Publisher, two subscriptions can send two payment commands. Just because two Subscribers need the same result does not mean they should execute two transactions. You can compose the steps into a single pipeline:

~~~java
Mono<Void> workflow =
    paymentClient.charge(command)
        .flatMap(result ->
            Mono.when(
                receiptRepository.save(result),
                notificationService.sendConfirmation(result)
            )
        );
~~~

If two components genuinely need to observe the same result independently, you can share or cache the result with an appropriate policy. For payment operations, an idempotency key on the service side is still necessary to guard against retries, timeouts, and duplicate requests.

### Late Subscribers Missing Data

If `share()` is used for an event stream and a dashboard subscribes only after the source has emitted some elements, the dashboard does not automatically receive history. Determine whether it needs a snapshot, replay of several events, or rereading from an event log.

### Hot Source Outliving Consuming Components

A source connected via `autoConnect` can keep running after the last Subscriber leaves. Without lifecycle management, the application may keep network connections or background resources alive longer than intended. Use ref-count mechanisms or hold the connection handle in a component responsible for shutdown.

### Using Latest for Events Requiring Complete Processing

A latest policy can drop intermediate elements. This fits when only the newest state matters, but is unsuitable for transactions, auditing, commands, or messages where every element must be processed.

## 9. Testing to Verify Cold and Hot Behavior

Do not check only final values. Verify how many times the source executes and what new Subscribers receive.

### Cold Publisher Running Separately per Subscription

~~~java
AtomicInteger executions = new AtomicInteger();

Flux<Integer> cold =
    Flux.defer(() -> {
        executions.incrementAndGet();
        return Flux.just(1, 2, 3);
    });

StepVerifier.create(cold)
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(cold)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertThat(executions.get()).isEqualTo(2);
~~~

Two subscriptions produce two source executions. This is the expected behavior of the cold Publisher example.

### Hot Multicast Not Replaying Past Events

~~~java
Sinks.Many<Integer> sink =
    Sinks.many().multicast().onBackpressureBuffer(16, false);

Flux<Integer> hot = sink.asFlux();

StepVerifier.create(hot)
    .then(() -> sink.tryEmitNext(1))
    .expectNext(1)
    .thenCancel()
    .verify();

StepVerifier.create(hot)
    .then(() -> sink.tryEmitNext(2))
    .expectNext(2)
    .thenCancel()
    .verify();
~~~

This example demonstrates two subscriptions joining a multicast source sequentially. The second Subscriber does not receive element 1 emitted earlier. In real tests, inspect the sink's `EmitResult` and design completion/cancellation signals according to the source's lifecycle.

### Replaying the Latest Value to a New Subscriber

~~~java
Sinks.Many<String> state =
    Sinks.many().replay().latest();

Flux<String> states = state.asFlux();

state.tryEmitNext("READY");

StepVerifier.create(states)
    .expectNext("READY")
    .thenCancel()
    .verify();
~~~

A Subscriber subscribing after the state was emitted still receives the newest value. This is a key distinction to verify when designing state sources.

When testing time-based sources, use `StepVerifier.withVirtualTime` to advance virtual time without waiting in real time. For long-lived hot sources, clearly control connection, subscription, cancellation, and completion timing so tests do not depend on random execution order.

## 10. Source Selection Process

When starting to design a Publisher, answer the following questions in order:

1. **What is the data?** A request/response result, an event sequence, or the latest state?
2. **When do Subscribers arrive?** Do they need data from the beginning, from subscription time, or a current snapshot?
3. **How many Subscribers are there?** Does each need an independent execution, or do all need the same source?
4. **Are side effects safe to repeat?** If not, control subscription counts and use idempotency where needed.
5. **What about slow Subscribers?** Can the source slow down, buffer, drop, keep latest, signal an error, or must it persist durably?
6. **What does cancellation mean?** Should one Subscriber leaving stop the shared source, or do other Subscribers still need it?
7. **Where are errors and recovery managed?** Retry the source, reread from offset, reconnect, or emit a new snapshot?
8. **What needs to be tested?** Execution count, replayed data, late-Subscriber behavior, overflow, and connection lifecycle.

Only after answering these questions should you select `defer`, `share`, `replay`, `cache`, `Sinks.Many`, or an external source adapter. The syntax creating a Publisher should reflect the data policy required by business logic.

## 11. Common Misconceptions

- **Cold is always better than hot:** cold suits independent execution; hot suits shared events or state. Choose according to data semantics.
- **Hot means replay is impossible:** a hot source can still retain and replay partial history or the latest value.
- **A `Mono` variable executes only once:** a cold Mono can re-execute per subscription.
- **`share()` equals cache:** share distributes ongoing signals; cache retains signals according to a caching policy.
- **`replay(1)` is durable history storage:** replay retains signals in memory for the Publisher's lifetime and does not replace an event log or database.
- **Hot multicast handles all slow Subscribers automatically:** you must choose buffer, drop, latest, error, or durable persistence and monitor overflow.
- **Every message broker source is hot in the same way:** behavior depends on the adapter, offsets, retention, and consumer creation.
- **Using cache prevents all duplicate side effects:** cache alters behavior only within the Publisher instance and cache policy; it does not replace idempotency at business boundaries.

## 12. Practice Exercise

A device monitoring system has two requirements:

- An admin screen must display the current temperature state and subsequent changes. When an operator opens the screen late, they still need to see the latest value.
- An audit service must store every threshold-exceeding temperature alert. Alerts must not be dropped when the audit service is temporarily slow.

Propose how to organize the sources:

1. Which part should be modeled as an event stream, and which part as state?
2. Should the admin screen use live multicast, replay latest, or read a snapshot from a state store?
3. Why might a latest policy suit the screen but not audit?
4. If audit is slow, is a bounded buffer or a durable queue needed? What happens when capacity fills?
5. How do you prevent two Subscribers from accidentally creating two sensor connections or two reads from the same upstream source?
6. Propose tests verifying that a late Subscriber receives the latest state and every alert is stored exactly once by event key.

**Hint:** you can use a centrally managed event source for live updates, a replay-latest Publisher or snapshot for screen state, and a durable event log/queue for audit alerts. Use `share()` or an appropriate connection mechanism if an upstream subscription must be shared; verify lifecycle, demand, overflow, and idempotency on each branch.

## Conclusion

Cold Publishers fit when each subscription needs an independent execution, common in queries and request/response operations. Hot Publishers fit when multiple Subscribers observe an ongoing event emission or changing state together. When choosing a source, define what late Subscribers receive, how slow Subscribers are handled, whether side effects can repeat, and who owns the connection lifecycle. `share`, `replay`, `cache`, and `Sinks.Many` offer different policies; select them according to data requirements, combined with backpressure, durable storage, and multi-subscription behavior tests so Reactor pipelines operate correctly.
