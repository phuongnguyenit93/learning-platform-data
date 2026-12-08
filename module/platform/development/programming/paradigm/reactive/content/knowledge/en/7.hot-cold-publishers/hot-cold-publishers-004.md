# Multicasting and Sharing a Single Source Across Multiple Consumers

In the **Hot and Cold Publishers** chapter, this lesson addresses a common scenario: multiple components need to observe the same data stream, yet the system should perform the data-producing work at the source only once. For example, an order event stream might simultaneously serve a monitoring screen, an audit logger, a metrics calculator, and a notification service.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides learners: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Therefore, when sharing a source, we must understand both subscription lifecycles and how demand from multiple subscribers affects the upstream source.

## 1. Why Share a Source?

A cold publisher typically starts its work when a subscriber subscribes. Each subscription can create a new subscription and re-execute the source. This works well when each consumer needs an independent read, but can waste resources when all consumers need the exact same event sequence.

For example, a source fetching order statuses is subscribed separately for auditing and statistics:

```java
Flux<OrderEvent> source = orderService.streamEvents();

source.subscribe(auditService::record);
source.subscribe(metricsService::update);
```

If `source` is a cold publisher, two subscribe calls usually create two upstream subscriptions. For a source reading a database or calling a remote service, work may be duplicated. The two subscribers might also observe two separate queries with different data or timestamps.

When the goal is for multiple parties to observe the same data emission, we need a **multicast** publisher. This publisher maintains a single subscription to upstream and distributes each signal to participating subscribers.

```mermaid
flowchart LR
    S["One upstream source"] --> M["Multicast publisher"]
    M --> A["Subscriber A<br/>Audit"]
    M --> B["Subscriber B<br/>Metrics"]
    M --> C["Subscriber C<br/>Notifications"]
```

Each subscriber still has its own downstream subscription and demand. What is shared is the upstream subscription and emission process.

## 2. Multicasting Is Not History Replay

Distinguish three behaviors:

- **Cold publisher:** each subscriber typically triggers a separate source execution. A new subscriber can receive the data sequence from the beginning.
- **Hot publisher:** the source can emit data independently of subscription timing. A subscriber observes only signals emitted while it participates, unless the publisher has a storage and replay mechanism.
- **Shared publisher:** multiple subscribers share a single upstream subscription. This turns a cold source into a shared stream for a period of time; late-subscriber behavior depends on the chosen sharing operator.

Therefore, "multiple subscribers receiving data together" is not enough to conclude that every subscriber receives the full history. A later subscriber may receive only subsequent events. To replay old data, choose an appropriately bounded replay or cache mechanism.

## 3. Using `publish()` and `connect()` to Control Start Time

In Reactor, `publish()` converts a `Flux` into a `ConnectableFlux`. Subscribers can subscribe beforehand; the upstream source starts emitting only when the application calls `connect()`.

```java
ConnectableFlux<Integer> shared = Flux.range(1, 5)
    .doOnSubscribe(s -> System.out.println("Upstream subscribed"))
    .publish();

shared.subscribe(value -> System.out.println("A: " + value));
shared.subscribe(value -> System.out.println("B: " + value));

// Start a single upstream subscription after both A and B have subscribed.
Disposable connection = shared.connect();
```

Both A and B receive values from 1 to 5 via the same upstream subscription. The line `Upstream subscribed` appears only once. Log ordering across subscribers may depend on schedulers and downstream processing; the key point is that both observe a single sequence of values emitted from the shared source.

`connect()` returns a `Disposable` representing the connection. For a long-running source such as a continuous event stream, the application can keep this handle to proactively disconnect when the business lifecycle ends:

```java
connection.dispose();
```

Without calling `connect()`, `ConnectableFlux` never starts the source. This is a common mistake when creating a publisher with `publish()` and waiting for data while forgetting to trigger the connection.

## 4. Choosing Automatic Connection Modes: `autoConnect`, `refCount`, and `share`

In real applications, we often want the source to start automatically once enough subscribers are attached. Reactor provides operators to manage connection timing and upstream subscription lifecycles.

### `autoConnect(n)`: Start After Enough Subscribers

`autoConnect(n)` automatically connects once at least `n` subscribers have subscribed:

```java
Flux<Integer> shared = Flux.range(1, 5)
    .doOnSubscribe(s -> System.out.println("Upstream subscribed"))
    .publish()
    .autoConnect(2);

shared.subscribe(value -> System.out.println("A: " + value));
shared.subscribe(value -> System.out.println("B: " + value));
```

The source starts only after the second subscriber subscribes. This is useful when a group of consumers must begin observing a stream together. However, `autoConnect` does not automatically disconnect simply because subscribers leave. Once the threshold is reached, the source continues running until it completes or the connection is explicitly managed and disposed.

If the second subscriber never arrives, the source never starts either. Thus, the connection threshold must accurately reflect the number of consumers the application can guarantee.

### `refCount(n)`: Tie the Connection to Active Subscriber Count

`refCount(n)` also waits for `n` subscribers before connecting. The difference is that the upstream connection is cancelled when the number of active subscribers drops below the threshold.

```java
Flux<PriceUpdate> sharedPrices = priceFeed
    .publish()
    .refCount(2);
```

In this example, the price source starts once two subscribers are attached. If participating subscribers drop below two, Reactor cancels the upstream subscription. When a new group of subscribers reaches the threshold, a connection can be re-established according to the publisher's lifecycle.

You can use `refCount` with a grace period before disconnecting to avoid rapidly closing and reopening the source when subscribers leave briefly. Add a waiting window only when the delay and resource retention align with business requirements.

### `share()`: Share Immediately When the First Subscriber Joins

`share()` is shorthand for `publish().refCount(1)`. The source connects when the first subscriber subscribes and is shared with subscribers joining while the connection remains active.

```java
Flux<OrderEvent> sharedEvents = orderService.streamEvents()
    .doOnSubscribe(s -> log.info("Subscribing to order event source"))
    .share();

sharedEvents.subscribe(auditService::record);
sharedEvents.subscribe(metricsService::update);
sharedEvents.subscribe(notificationService::handle);
```

When subscribers join around the same time and the source is still emitting, they share a single upstream subscription. A late-joining subscriber receives only events emitted after it joins; `share()` does not retain history to replay from the beginning.

Create a single `sharedEvents` variable and pass that same variable to consumers. If each consumer calls `orderService.streamEvents().share()` on its own, each call creates a separate shared group and fails to share a single subscription.

## 5. Replaying Partial History with `replay`

If late subscribers need a portion of the most recent data, you can use `replay(history)`. This operator stores the specified number of recent signals, sends them to new subscribers, and then continues delivering ongoing data.

```java
Flux<Integer> recentValues = Flux.range(1, 5)
    .replay(2)
    .autoConnect(1);

recentValues.subscribe(value -> System.out.println("First: " + value));
recentValues.subscribe(value -> System.out.println("Late: " + value));
```

In this example using a synchronous source that completes immediately, the first subscriber triggers the source and receives 1 through 5. The second subscriber arrives afterward, receives the last two values 4 and 5, and then receives the completion signal. With a still-active source, a new subscriber receives the retained history and then continues observing new signals.

Choose the replay limit according to actual needs. Unbounded `replay()` can retain vast amounts of data over time and increase memory usage. If consumers need only the latest state or a few recent events, set an explicit limit.

## 6. Creating a Multicast Event Source with `Sinks.Many`

`publish`, `share`, and `replay` typically share an existing publisher. When an application needs to push events proactively from an imperative component into a reactive stream, Reactor provides `Sinks`.

A multicast sink can emit the same event to multiple subscribers:

```java
Sinks.Many<String> eventBus =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<String> events = eventBus.asFlux();

events.subscribe(event -> System.out.println("Audit: " + event));

events.map(String::toUpperCase)
    .subscribe(event -> System.out.println("Metrics: " + event));

eventBus.tryEmitNext("order-created").orThrow();
eventBus.tryEmitNext("payment-confirmed").orThrow();
eventBus.tryEmitComplete().orThrow();
```

Both subscribers receive `order-created` and `payment-confirmed`. The second subscriber can transform data to uppercase in its own pipeline without altering the data received by the audit subscriber.

With `multicast().onBackpressureBuffer()`, the sink can buffer signals during the warm-up phase before the first subscriber attaches. Once multicasting begins, late-joining subscribers receive only subsequent signals; this sink is not a history store that replays for every new subscriber.

The result of `tryEmitNext` indicates whether emission succeeded. `orThrow()` turns a failure result into an exception so errors are not silently ignored. When multiple threads emit to the same sink, serialize emissions or handle results such as `FAIL_NON_SERIALIZED`; never assume all concurrent calls succeed.

## 7. Backpressure and Lifecycle When Multiple Consumers Share a Source

Sharing a source avoids repeating upstream work, but it also couples consumers through demand mechanics.

With `publish()`, Reactor coordinates subscriber demand. If one subscriber has not requested more data, the publisher may pause requesting signals from upstream so it does not push data beyond that subscriber's capacity. Consequently, one slow consumer can affect the pace of the remaining consumers.

Clearly decide how the system handles speed mismatches:

- If every consumer must process every event completely, design buffer capacities, queue bounds, and overload policies.
- If a consumer needs only the latest data, consider strategies that drop older items or sample, provided business rules permit.
- If each consumer needs independent progress and error isolation, consider dedicated queues or separate distribution mechanisms. This requires explicit resource management and data durability planning.

Buffering policies do not eliminate resource limits. A persistently slow consumer can cause queues to grow and consume memory. Long-lived streams need limits and defined behavior when limits are reached.

Connection lifecycles must also be specified:

| Operator | When Source Connects | When Subscribers Leave |
|---|---|---|
| `publish()` | When `connect()` is called | Connection is managed via `Disposable` |
| `publish().autoConnect(n)` | When `n` subscribers attach | Does not auto-disconnect solely because subscribers leave |
| `publish().refCount(n)` | When `n` subscribers attach | Disconnects when subscriber count drops below threshold |
| `share()` | When the first subscriber joins | Uses `refCount(1)` lifecycle |
| `replay(n)` | When `connect()` is called or via auto-connect | Retains up to the `n` most recent signals to replay for new subscribers |

When upstream emits `onComplete` or `onError`, participating subscribers receive the same terminal signal. Clarify whether the application expects the source to terminate, be recreated, or retain history for later subscribers; that behavior depends on the sharing operator and source publisher.

## 8. Choosing the Right Mechanism for Requirements

| Requirement | Suitable Choice |
|---|---|
| Register multiple consumers first, then manually decide when the source starts | `publish()` and `connect()` |
| Start only after a group of subscribers attaches, then keep connected until source ends | `publish().autoConnect(n)` |
| Keep source running only while active subscribers meet a threshold | `publish().refCount(n)` |
| Share a source with a threshold of one subscriber | `share()` |
| Late subscribers need a number of recent signals | `replay(n)` |
| Application component needs to proactively emit events to multiple consumers | `Sinks.many().multicast()` |

Before choosing an operator, answer four questions: can the source be re-executed per subscriber; from what point in time do late subscribers need data; should upstream stop when subscribers leave; and how will slow consumers be handled—via backpressure, buffering, or dropping data?

## 9. Common Design Mistakes

**Forgetting to call `connect()`.** `publish()` produces a `ConnectableFlux`; without calling `connect()` or using an auto-connecting operator, the source will never start.

**Expecting `share()` to replay old data.** `share()` distributes data to currently attached subscribers. If history is needed, use replay or a dedicated state store.

**Creating multiple shared groups.** Calling `share()` multiple times on separate source expressions does not create a single shared source. Create one shared publisher and pass it to the consumers.

**Setting the subscriber threshold too high.** With `autoConnect(n)` or `refCount(n)`, the source does not start unless the required number of subscribers is reached. Watch for subscription branches that may be skipped or initialized lazily.

**Ignoring slow consumers.** Sharing does not make backpressure disappear. Monitor consumption rates, buffer capacities, and overload behavior.

**Failing to check sink emission results.** Emissions can fail because a sink has terminated, been cancelled, or encountered concurrent emission. Handle `EmitResult` instead of ignoring it.

## 10. Practice Exercise

An order service continuously emits `OrderEvent` items. Three components need to consume the data:

1. Audit must record every event in exact order.
2. A dashboard only needs updates from events emitted while the dashboard is active.
3. A newly opened dashboard needs to receive up to the five most recent events before continuing with new events.

Propose a publisher setup for each requirement and explain how subscribers share the source. Then answer:

- If `share()` is used for all three consumers, will the newly opened dashboard receive the five previously emitted events?
- If `replay(5)` is used, what considerations apply to memory and source lifecycle?
- If audit processes slower than the dashboard, how can backpressure affect the upstream source?
- If the source should run only while both audit and dashboard are subscribed, should you use `autoConnect(2)` or `refCount(2)`? What happens when one consumer cancels its subscription?

A good design must specify the data each consumer receives, when the source starts and terminates, and how the stream behaves when consumption speeds differ across subscribers.
