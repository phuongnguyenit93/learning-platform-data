# Late Subscription and the Risk of Missing Elements

In Reactive Programming, the moment a subscriber subscribes can determine which data it observes. With a cold publisher, each subscription usually starts an independent data-generation run, so a later subscriber can still receive the stream from the beginning. With a hot publisher emitting shared data, a late-subscribing subscriber typically receives only elements emitted after the moment it joins. Elements that passed earlier are not automatically replayed.

This is a critical distinction when building event-driven systems. A monitoring screen might need only the latest state, whereas a payment processor or order history service might need to receive every single event. Choosing the wrong semantics can cause a consumer to miss initialization events, lack data to reconstruct state, or process an incomplete event sequence. Reactor offers multicast, replay, and cache options to control late-subscriber behavior, though each comes with limits on memory, retention duration, and data durability.

## 1. What Happens When a Subscriber Subscribes Late?

Suppose a source is emitting events in order: `A`, `B`, `C`, `D`. The first subscriber subscribed before the source started emitting. The second subscriber subscribes only after `C` has already been emitted.

```mermaid
sequenceDiagram
    participant P as Hot Publisher
    participant S1 as Subscriber 1
    participant S2 as Subscriber 2 (late)
    S1->>P: subscribe
    P->>S1: onNext(A)
    P->>S1: onNext(B)
    P->>S1: onNext(C)
    S2->>P: subscribe
    P->>S1: onNext(D)
    P->>S2: onNext(D)
```

In a multicast model without replay, subscriber 1 receives `A`, `B`, `C`, `D`; subscriber 2 receives only `D`. A successful subscription does not mean the publisher will replay history. A late subscriber receives signals from the moment it joins, along with a terminal signal if the source has finished.

If the publisher already emitted `onComplete` before the subscriber subscribed, the new subscriber typically receives only `onSubscribe` followed by `onComplete`, without receiving earlier elements. If the source terminated with an error, a late subscriber may receive the stored error signal or behavior depending on the configured publisher/replay type. Check the specific semantics of the source rather than inferring purely from the label `hot`.

## 2. Cold Publisher: A New Subscription Usually Starts a New Execution

A cold publisher produces data per subscriber. When a new subscriber subscribes, the publisher usually restarts the source from the beginning. This behavior fits a computation or operation that can be performed independently for each consumer.

Example with a collection:

```java
Flux<String> products = Flux.fromIterable(List.of("book", "pen", "lamp"));

products.subscribe(product -> System.out.println("A: " + product));
products.subscribe(product -> System.out.println("B: " + product));
```

Both subscribers receive `book`, `pen`, `lamp`. Subscriber B does not need to subscribe at the same time as A because each subscription re-iterates the collection.

A reactive HTTP call also typically re-executes for each subscription:

```java
Mono<Customer> customer = webClient.get()
    .uri("/customers/{id}", customerId)
    .retrieve()
    .bodyToMono(Customer.class);

customer.subscribe(this::showCustomer);
customer.subscribe(this::writeAuditEntry);
```

In this example, two subscriptions normally trigger two independent requests. They may receive different data if server state changes between calls. Thus, cold is not synonymous with "replaying the exact same historical record"; it usually means the source is re-executed. With a database query, the second subscription may see newer state than the first.

Cold publishers are useful when each consumer needs its own execution, such as reading a file, querying data, or computing values. They can also cause unwanted cost if multiple subscribers accidentally trigger the same expensive request or side effect. Be clear about the number of subscriptions and whether the source is safe to run repeatedly.

## 3. Hot Publisher: A New Subscriber Joins an Ongoing Stream

A hot publisher shares a single common emitter. The source can operate independently of specific subscribers; when a subscriber subscribes after the stream has started, it typically does not receive previously emitted elements.

In Reactor, you can build a shared hot source using `Sinks.Many` or convert a source into a shared stream using `publish`, `share`, or `replay`. These operators have different semantics, so choose the right history policy.

Multicast sink example:

```java
Sinks.Many<String> sink = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<String> events = sink.asFlux();

Disposable first = events.subscribe(value ->
    System.out.println("Subscriber 1: " + value));

sink.tryEmitNext("OrderCreated").orThrow();
sink.tryEmitNext("PaymentReceived").orThrow();

Disposable late = events.subscribe(value ->
    System.out.println("Subscriber 2: " + value));

sink.tryEmitNext("OrderPacked").orThrow();

first.dispose();
late.dispose();
```

Subscriber 1 receives all three events. Subscriber 2 joins after `PaymentReceived`, so it receives only `OrderPacked`. `multicast()` distributes signals to active subscribers; it does not keep history to replay for late subscribers. `onBackpressureBuffer()` handles demand differences among participating subscribers according to the sink's buffering policy; it does not turn multicast into replay history.

`tryEmitNext` returns an emission result. The example uses `orThrow()` to make clear that emission failures throw an exception in the demonstration. In production applications, handle `EmitResult` according to causes such as a terminated sink, no remaining eligible subscribers, or concurrent emission contention; do not ignore emission results if losing an event has business impact.

## 4. Turning a Source into a Shared Stream with `publish` and `share`

A cold source can be shared so multiple subscribers observe the same execution. `publish()` creates a `ConnectableFlux`, allowing control over when connection to the source begins. Subscribers can subscribe beforehand, and then the caller invokes `connect()` to start upstream.

```java
ConnectableFlux<Long> sharedTicks = Flux.interval(Duration.ofMillis(500))
    .publish();

Disposable first = sharedTicks.subscribe(value ->
    System.out.println("A: " + value));

Disposable connection = sharedTicks.connect();

// Subscribe after the stream has started.
Disposable late = sharedTicks.subscribe(value ->
    System.out.println("B: " + value));

// When the shared source is no longer needed:
late.dispose();
first.dispose();
connection.dispose();
```

The interval source is connected once and emits ticks to current subscribers. Subscriber B arrives late and therefore does not receive ticks emitted before it subscribed. Subscribing initial subscribers before `connect()` ensures the first subscriber is ready when the source starts. Calling `connect()` first on a source that emits immediately can cause initial data to go unobserved by any consumer.

`autoConnect(n)` automatically connects once enough subscribers subscribe; `refCount(n)` manages the connection based on the number of active subscribers and can disconnect upstream when the count drops below the threshold. `share()` is commonly used to share a source with ref-count semantics. Subscribers arriving while the source is running receive only elements from the moment they join; when the connection drops and is recreated, the source may begin a new cycle. Understand the connect/disconnect policy thoroughly before relying on it for business data.

Sharing a single execution avoids calling the source again for each subscriber, but it also ties subscribers to the same timeline. If a late consumer needs history, plain `publish` or `share` does not meet that requirement.

## 5. Replay: Keeping Partial History for Late Subscribers

A replay publisher stores a portion of emitted data so new subscribers can receive it again. Reactor provides replay sinks with different retention policies. The example below retains the two most recent elements:

```java
Sinks.Many<String> replaySink = Sinks.many()
    .replay()
    .limit(2);

Flux<String> replayedEvents = replaySink.asFlux();

replaySink.tryEmitNext("OrderCreated").orThrow();
replaySink.tryEmitNext("PaymentReceived").orThrow();
replaySink.tryEmitNext("OrderPacked").orThrow();

replayedEvents.subscribe(value ->
    System.out.println("Late subscriber: " + value));
```

A subscriber subscribing after three emissions receives the two most recent elements: `PaymentReceived` and `OrderPacked`. The older element was evicted from the replay buffer due to the limit of two elements.

Commonly used replay strategies:

| Strategy | What Late Subscribers Receive | When Appropriate |
| --- | --- | --- |
| `replay().all()` | All stored elements | Small, finite history with a clear lifecycle boundary |
| `replay().limit(n)` | Up to the `n` most recent elements | Need a count-based history window |
| `replay().limit(Duration)` | Elements within the time window | Recent data with a limited useful lifetime |
| `replay().latest()` | The latest value | Consumers need current state rather than the full change sequence |

Replay solves the need for late subscribers to receive partial history, but you should not default to retaining everything. A continuously emitting source can produce unbounded data; full replay causes memory to grow over time. Choose a count limit, retention duration, or keep only the latest state according to business requirements.

Replay also does not automatically create data durability. Data kept in process memory is lost when the application restarts or crashes. If replay across restarts is needed, use a storage system or message broker with appropriate retention and offsets.

## 6. Distinguishing Replay from Backpressure Buffers

Two concepts often confused are buffers for handling slow consumers and replay for serving late subscribers. They solve different problems.

A **backpressure buffer** holds elements for an already-subscribed subscriber that does not yet have enough demand to receive them immediately. Its purpose is to absorb rate differences between the producer and current consumers. A **replay buffer** holds already emitted history so a subscriber subscribing later can still receive past elements.

| Criterion | Backpressure Buffer | Replay Buffer |
| --- | --- | --- |
| Target served | Current subscribers lacking demand | Later-arriving subscribers |
| Purpose | Hold undelivered items due to a slow consumer | Replay elements already emitted in the past |
| When used | While a subscription is active | When a new subscriber subscribes |
| Risk | Buffer grows if producer outpaces consumer | History grows if retention is unbounded |
| Settings to inspect | Capacity, overflow policy, demand | Element count, retention duration, replay policy |

For example, `Sinks.many().multicast().onBackpressureBuffer()` buffers for current subscribers according to demand. It does not mean every new subscriber receives elements emitted previously. If you need both multicast and history for new subscribers, choose a replay sink or an appropriate storage mechanism, and set explicit limits.

## 7. Caching a `Mono` Result for Multiple Subscribers

For a single result, `Mono.cache()` can share and store the signal so subsequent subscribers receive the cached result instead of triggering the source each time. A TTL can be set to limit retention duration:

```java
Mono<Product> cachedProduct = productClient.findById(productId)
    .cache(Duration.ofSeconds(30));

cachedProduct.subscribe(this::showProduct);
cachedProduct.subscribe(this::recordView);
```

Within the TTL window, subsequent subscribers can receive the cached signal. Keep in mind that cache can store empty signals or errors depending on the operator's semantics; TTL and caching policies must be chosen according to the data. If data changes rapidly, caching too long can return stale results. If the result depends on user or access permissions, never share a cached publisher across contexts that could leak data or use the wrong identity.

With `Flux`, caching the entire stream retains all elements and the terminal signal for later subscribers. If the source is large or continuous, this easily consumes unbounded memory. Usually, bounded replay or storing history in a dedicated system is preferable to caching an infinite stream in full.

## 8. Late Subscription in Real-World Applications

### Dashboard Screens

A dashboard may need to show the current state of a device. If the subscriber receives only new updates from the moment the screen opens, it may not know the initial state. This can be solved by fetching the current snapshot first and then subscribing to the update stream, or by using a source that replays the latest value. If fetching a snapshot and subscribing to the stream separately, handle the gap between the two operations so changes are not missed; a common approach uses a version/sequence number or a snapshot-plus-offset protocol.

### Business Events and Notifications

A consumer processing `OrderCreated`, `PaymentReceived`, and `OrderShipped` needs complete visibility into related events. If it subscribes late to a multicast-only hot stream, it could miss `OrderCreated` and then receive `PaymentReceived` without context. That can prevent the consumer from building valid state.

If events must be processed completely, use a durable source such as a message broker with retention/consumer offsets or an event store. The consumer can resume from its committed offset, replay unprocessed events, and handle duplicates using idempotency. In-memory replay is useful for short history within a single process, but it does not replace durable storage.

### Monitoring Tasks

A monitoring screen often needs only the latest value, such as current CPU usage or latest temperature. Replaying full history can waste memory. A replay sink retaining the latest value or an updated snapshot may be more suitable. Conversely, an alerting system that must detect every threshold breach should not keep only the latest value if intermediate state transitions matter.

## 9. Risks When Handling Late Subscribers

### Missing Initialization Events

A consumer may receive an update event without having received the object-creation event. Before processing, determine whether the consumer can reconstruct state from the current event or must fetch a snapshot/historical events first.

### Receiving Insufficient Data to Reconstruct State

Bounded replay provides only a window of history. If a consumer needs the full sequence to compute state, `replay().limit(10)` does not guarantee enough data. Define checkpoints or snapshots so the consumer starts from a consistent state.

### Duplicates When Combining Snapshot and Stream

If the application fetches a snapshot and then subscribes to the stream, events may occur between the two steps. If it subscribes to the stream first and then fetches a snapshot, an event may appear in both the snapshot and the stream. Using a sequence number, event version, or offset helps establish the starting point and deduplicate in a controlled manner.

### Caching Stale Data or Wrong Context

Cache/replay can replay stale results. For data sensitive to tenant, user, or access permissions, do not share a cached publisher across contexts if the cache key does not fully capture the scope. Configure TTL, invalidation, and retention bounds according to data requirements.

### Data Loss When the Process Stops

In-memory Sinks and replay caches do not survive restarts. If reliable event processing is required, use a broker or event store with durable storage, acknowledgements, and offsets. Do not mistake in-memory replay for crash recovery.

## 10. Testing Late-Subscriber Behavior

Tests should prove that a second subscriber does not receive history with multicast, yet receives stored elements with replay. `Sinks.Many` and `StepVerifier` can be used to control emission timing.

### Multicast Without History Replay

```java
Sinks.Many<Integer> multicast = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<Integer> live = multicast.asFlux();
List<Integer> firstValues = new CopyOnWriteArrayList<>();
Disposable first = live.subscribe(firstValues::add);

multicast.tryEmitNext(1).orThrow();

StepVerifier.create(live)
    .then(() -> multicast.tryEmitNext(2).orThrow())
    .expectNext(2)
    .thenCancel()
    .verify();

assertEquals(List.of(1, 2), firstValues);
first.dispose();
```

The first subscriber already received `1` before the subscriber created by `StepVerifier` subscribed. The second subscriber receives only `2`, the element emitted after it joined. The example assumes the test runs sequentially and emissions succeed; in integration tests with thread contention, synchronize subscribe/emit timing explicitly.

### Count-Bounded Replay

```java
Sinks.Many<Integer> replay = Sinks.many()
    .replay()
    .limit(2);

Flux<Integer> history = replay.asFlux();
replay.tryEmitNext(1).orThrow();
replay.tryEmitNext(2).orThrow();
replay.tryEmitNext(3).orThrow();

StepVerifier.create(history)
    .expectNext(2, 3)
    .thenCancel()
    .verify();
```

The new subscriber receives the two most recent elements because replay is limited to two. This test verifies the count-based retention policy. You can add tests for `latest`, TTL, terminal signals, and the case where the source terminates before the subscriber subscribes.

Additionally, you should test:

- Subscribers arriving before the source starts, right as the source starts, and after the source has emitted multiple elements.
- Subscribers arriving after `onComplete` or `onError`.
- Multiple subscribers arriving at different times.
- A slow subscriber with low demand while another subscriber consumes quickly.
- Full buffers or replay reaching its retention limit.
- Hot sources disconnecting/reconnecting when using `refCount` or `share`.
- Cache TTL expiration or data invalidation.
- Process restarts if the application claims historical recovery capabilities.

Do not use `Thread.sleep` to guess when a subscriber has subscribed. Use `StepVerifier`, manually triggered sinks, virtual time, or test-harness-only latches to control event ordering.

## 11. Choosing the Right Strategy

Before choosing hot, cold, replay, or cache, answer these questions:

| Question | Direction to Choose |
| --- | --- |
| Does each subscriber need its own source execution? | Cold publisher |
| Do multiple subscribers need the same live emission? | Hot multicast, `publish`, or `share` |
| Do late subscribers need a number of recent elements? | Count-bounded or time-bounded replay |
| Do consumers need only the current state? | Replay latest or state snapshot |
| Need to reuse a single result for a short period? | `Mono.cache` with an appropriate TTL |
| Need replay after restarts or processing every event? | Durable broker/event store with offsets or checkpoints |
| Consumer is slow but already subscribed? | Backpressure and buffer/overflow policy; replay does not solve this |

Do not choose full replay just to "be sure no data is lost." Determine how far retention can grow, where consumers start from, and what data can be rebuilt from snapshots. Likewise, do not use multicast without replay for a consumer that needs complete history. Late-subscriber behavior must be an explicit decision in the data source's contract.

## 12. Common Mistakes

- **Assuming every hot publisher replays history:** hot multicast usually emits only to current subscribers; configure replay if new subscribers must receive older elements.
- **Assuming cold always replays identical data:** a cold source may re-execute and return fresh data on each subscription.
- **Confusing backpressure buffers with replay:** buffers hold elements for current subscribers lacking demand; replay retains history for late-arriving subscribers.
- **Using `share()` when history is needed:** share enables sharing an active source but does not retain history for new subscribers.
- **Replaying an entire infinite stream:** unbounded retention can cause heap usage to grow continuously.
- **Using in-memory replay for durability requirements:** in-process caches do not guarantee data survives restarts.
- **Combining snapshot and stream without version/offset:** can drop or duplicate events across the subscription boundary.
- **Ignoring `tryEmitNext` results:** emissions may fail silently when a sink has terminated or experiences contention.
- **Sharing caches across user contexts:** can return stale data or data outside the intended security scope.

Late subscription is a normal occurrence in event-driven systems. Cold publishers usually recreate the stream per subscription; hot multicast usually delivers only new elements from subscription time; replay and cache allow sharing partial history according to a retention policy. Distinguish replayed history from buffers serving backpressure, identify state and durability requirements, and choose the matching mechanism. When late-subscription behavior is explicitly designed and tested, Reactor applications avoid missing critical events while keeping memory and publisher lifecycles under control.
