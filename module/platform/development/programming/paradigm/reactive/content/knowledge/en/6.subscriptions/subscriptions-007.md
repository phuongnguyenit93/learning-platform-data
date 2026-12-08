# Multiple Subscribers and Repeated Execution of External Operations

## Why Can Multiple Subscriptions Trigger Multiple Operations?

In Reactor, `Mono` and `Flux` describe a data source along with its processing steps. When a party calls `subscribe`, the publisher establishes a subscription and the pipeline begins executing according to the Reactive Streams contract. If the same publisher is subscribed to by multiple subscribers, the source may execute multiple times.

This is especially important when the source represents an external operation: querying a database, making an HTTP call, reading a file, sending a notification, or creating a transaction. A pipeline may look like a shared variable in Java, but sharing a publisher reference does not mean sharing a single execution.

Example:

```java
Mono<Product> product = Mono.defer(() -> productClient.findById(productId));

product.subscribe(this::showProduct);
product.subscribe(this::writeAuditLog);
```

With a cold source like `Mono.defer`, each subscription re-invokes the supplier and creates a new execution. The snippet above can send two requests to the product service: once for the UI and once for auditing. If the external call is costly, has side effects, or returns data that changes over time, repeating it can cause unnecessary load or produce inconsistent results.

To understand this behavior, distinguish **publisher** from **subscription**. A publisher describes how to produce and deliver data; a subscription is a specific participation in the data stream, with its own demand and cancellation state.

## Cold Sources: Each Subscriber Usually Has Its Own Run

A cold source starts producing or emitting data only when there is a subscription. Each subscriber usually receives an independent execution, starting from the beginning of the source. Common sources such as `Mono.fromCallable`, `Mono.defer`, `Flux.defer`, `Flux.fromIterable`, and `Flux.range` exhibit cold behavior.

`fromCallable` defers the function call until subscription, but does not automatically share the result across subscribers:

```java
Mono<Account> account = Mono.fromCallable(
    () -> accountRepository.loadAccount(accountId)
);

account.subscribe(this::updateScreen);
account.subscribe(this::recordUsage);
```

If both subscribers subscribe, `loadAccount` can be called twice. This is a useful property when each subscriber needs an independent read, but must be recognized when the source contains side effects or expensive I/O calls.

`defer` also creates a source per subscription. It is useful when fresh state must be read or a publisher built based on subscription timing:

```java
Mono<Quote> quote = Mono.defer(() -> pricingClient.fetchQuote(symbol));
```

Each subscriber calls `fetchQuote` at its own subscription time. If multiple subscribers should receive one result from a single call, choose an appropriate sharing or caching mechanism.

### `just` and `defer` Have Different Evaluation Times

`Mono.just(value)` retains a value computed when the publisher is created. The expression producing `value` is evaluated by Java right at that moment:

```java
import reactor.core.publisher.Mono;

Mono<Config> captured = Mono.just(configService.load());
```

In this example, `configService.load()` is called once when the statement executes. Subsequent subscribers receive the same value retained in the `Mono`; this is not sharing a lazy I/O operation, but holding a precomputed result.

If you need to defer and create a separate publisher per subscriber, use `defer`:

```java
import reactor.core.publisher.Mono;

Mono<Config> freshPerSubscription = Mono.defer(
    () -> Mono.fromCallable(configService::load)
);
```

Each subscription creates a new publisher and invokes the config-loading function on demand. Thus, choosing `just`, `fromCallable`, or `defer` directly determines when and how many times the operation executes.

## Multiple Branches in One Pipeline vs. Multiple Independent Subscriptions

Having multiple recipients does not automatically mean the source runs multiple times. If branches are combined within the same pipeline, they can share a single subscription. However, how branches are composed and the publisher type determine how many subscriptions travel back to the source.

For instance, calling `subscribe` twice creates two independent subscriptions:

```java
Flux<Event> events = eventClient.fetchRecentEvents();

events.subscribe(this::updateDashboard);
events.subscribe(this::updateSearchIndex);
```

If `fetchRecentEvents()` returns a cold publisher, each subscription may call the service once. Another way to organize this is to compose actions into a single pipeline:

```java
eventClient.fetchRecentEvents()
    .doOnNext(this::updateDashboard)
    .doOnNext(this::updateSearchIndex)
    .subscribe();
```

In this case, both actions observe the same signal within a single subscription. This works when both operations genuinely belong to the same processing stream and can execute sequentially on the same branch. If one branch needs independent asynchronous processing or a separate error policy, consider organizing via publisher-combining operators while clearly specifying order, concurrency, and cancellation.

Do not call `subscribe()` inside each service layer just to trigger secondary work. Doing so detaches the pipeline from the caller, making it hard for the caller to coordinate results, errors, and lifecycles. Return `Mono` or `Flux` so the calling layer decides how to compose and subscribes at the boundary owning the work.

## Sharing a Single Emission with Multiple Subscribers

When multiple subscribers need to observe an emitting source together, Reactor provides multicast mechanisms. Instead of letting each subscriber create an independent subscription to a cold source, one publisher can share upstream signals across multiple downstream subscribers.

### `publish()` and `connect()`

`publish()` turns a `Flux` into a `ConnectableFlux`. This publisher does not begin emitting until connected via `connect()`. As a result, the application can register subscribers first and only then start the source:

```java
import java.time.Duration;
import reactor.core.Disposable;
import reactor.core.publisher.ConnectableFlux;
import reactor.core.publisher.Flux;

ConnectableFlux<Long> sharedTicks = Flux.interval(Duration.ofMillis(300))
    .take(5)
    .publish();

sharedTicks.subscribe(value -> System.out.println("Screen: " + value));
sharedTicks.subscribe(value -> System.out.println("Monitor: " + value));

Disposable connection = sharedTicks.connect();
```

Both subscribers are registered before `connect()` is called, so both receive signals from a single run of the source. `connect()` returns a `Disposable` representing the upstream connection; this handle can be used to disconnect when the owning component no longer needs the stream. With the finite source in the example, the source completes on its own after five elements.

`ConnectableFlux` allows controlling when emission starts. It fits cases where recipients must be guaranteed ready before the source emits data, such as starting a shared event stream.

### `autoConnect(n)`

`autoConnect(n)` connects automatically once a minimum number of subscribers are present. Example:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<Long> sharedAfterTwo = Flux.interval(Duration.ofMillis(300))
    .take(5)
    .publish()
    .autoConnect(2);

sharedAfterTwo.subscribe(value -> System.out.println("Consumer A: " + value));
sharedAfterTwo.subscribe(value -> System.out.println("Consumer B: " + value));
```

The source starts when the second subscriber subscribes. Subscribers joining after the connection point do not get past elements replayed; they only receive signals from the moment they join onward. `autoConnect` is suitable when a connection is started once and the source lifecycle is managed elsewhere. For unbounded sources, explicitly design how to stop the connection; do not let a stream outlive its owning component.

### `refCount(n)` and `share()`

`refCount(n)` also auto-connects when the subscriber count reaches the threshold, but tracks active subscribers and disconnects upstream when the count drops below the threshold according to the operator's policy. This is a useful choice when the source lifecycle should be tied to the current group of subscribers.

```java
Flux<Notification> notifications = notificationSource.events()
    .publish()
    .refCount(1);
```

With a threshold of `1`, the source connects when the first subscriber joins and disconnects when the last subscriber cancels. Once no subscribers remain, a new subscriber can cause the source to be re-subscribed; hence, an external call can still repeat across different connection cycles.

`share()` is shorthand for the sharing model based on `publish().refCount(1)` in Reactor. It allows multiple active subscribers to observe a single emission together. However, `share()` does not retain history to replay for late subscribers. If the first subscriber has already received several elements before the second subscriber joins, the second subscriber does not automatically receive those earlier elements.

| Mechanism | When the source starts | When subscribers leave | Late subscriber |
|---|---|---|---|
| `publish().connect()` | When `connect()` is called | Connection is managed via the `Disposable` returned by `connect()` | Receives subsequent signals, no automatic history replay |
| `publish().autoConnect(n)` | When `n` subscribers are present | Does not automatically disconnect just because subscriber count drops; connection lifecycle must be managed | Receives signals from join time |
| `publish().refCount(n)` | When threshold `n` is reached | Disconnects when subscriber count drops below threshold per ref-count policy | Receives signals from join time |
| `share()` | When the first subscriber joins | Disconnects upstream when no active subscribers remain | Does not receive signals emitted before joining |

## Sharing Existing Results with `cache()`

Directly sharing a live emitting stream differs from storing results so later subscribers can receive them again. `cache()` stores emitted signals and replays them to new subscribers. With `Mono`, this mechanism is often suitable for sharing the result of a computation or external call:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ExchangeRate> rate = Mono.defer(
        () -> exchangeClient.fetchRate("USD", "VND"))
    .cache(Duration.ofSeconds(20));

rate.subscribe(this::updateHeader);
rate.subscribe(this::calculateTotal);
```

Both subscribers share the result produced by a single source subscription while the cache remains valid. Later subscribers within that window receive the cached signal without triggering a new request. Once the TTL expires, a subsequent subscription can initiate a fresh load.

Cache can hold terminal signals, including a value, empty completion, or error. Therefore, if a call fails, that error may also be replayed to subsequent subscribers during the cache duration. Decide clearly whether to cache errors or retry by placing retry and cache operators in the right order.

Example of ordering:

```java
Mono<Data> retryThenCache = source
    .retry(2)
    .cache(Duration.ofSeconds(10));

Mono<Data> cacheThenRetry = source
    .cache(Duration.ofSeconds(10))
    .retry(2);
```

In the first approach, the source gets a chance to be re-subscribed up to the retry policy before the final signal is cached. In the second approach, `retry` re-subscribes to the cached publisher; if the cache has stored an error, it may replay that same error without re-running the source. Operator ordering therefore determines whether the external operation is re-executed.

With `Flux`, `cache()` can retain many emitted elements to replay to new subscribers. If the source is long-lived or unbounded, storing the full history can cause unbounded memory growth. Consider bounding the number of stored elements, setting a TTL, or using a non-caching sharing strategy like `share()`. Caches must also be scoped to the right data boundary: results dependent on user, tenant, permissions, or request parameters must not be shared through a global cache lacking proper partition keys.

## Choosing Between Sharing and Re-Running

Not every source should be shared. If each subscriber needs the latest data at subscription time, a cold source with independent subscriptions is the right choice. If multiple parties need to observe the same ongoing event stream, `share` or `publish` may fit. If multiple parties need the same computed result and late subscribers must receive that result again, `cache` may fit.

| Requirement | Common approach | Considerations |
|---|---|---|
| Each subscriber needs an independent read | Keep source cold (`defer`, `fromCallable`) | Number of service calls grows with subscription count |
| Multiple subscribers listen to one live event stream | `share()` or `publish().refCount(...)` | Late subscribers miss already-emitted signals |
| Need to wait for enough subscribers before starting | `publish().autoConnect(n)` or `refCount(n)` | Choose disconnection policy and manage long-lived sources |
| Multiple subscribers need the same completed result | `Mono.cache(...)` | Define TTL, error caching, and data scope |
| Need to replay part of history | `replay(...)` or appropriately bounded cache | Bound memory and history retention duration |
| Operation with side effects must not run twice | Design idempotency and coordination at the business layer | Publisher sharing does not guarantee system-wide exactly-once execution |

## Publisher Sharing Does Not Guarantee External Operations Happen Exactly Once

`share`, `refCount`, and `cache` control subscriptions within the scope of one publisher and one running process. They are not distributed transaction mechanisms and do not guarantee that a side effect occurs only once across the entire system.

For example, a payment request may be sent, but the connection drops before the client receives a response. If the pipeline retries, the source may send the request again. Similarly, the application may restart, run across multiple instances, or instantiate a new publisher; an in-memory cache on one instance does not prevent other instances from performing the same operation.

For critical side effects, use business-layer mechanisms:

- **Idempotency key:** send a stable business key so the target system recognizes duplicate submissions and returns the recorded outcome.
- **Unique constraints or processing records:** persist event/task identifiers with appropriate constraints to prevent duplicate processing when multiple workers receive the same item.
- **Transactional outbox or inbox:** record business state and outbound messages in an appropriate transaction, then handle delivery and deduplication in a controlled way.
- **Bounded retry policy:** retry only recoverable errors, configure timeouts and backoff, and ensure operations can be safely repeated.

Publisher sharing can reduce subscription counts and avoid repeating a read within a specific lifecycle. Correctness of side effects must still be protected by idempotency, durable state, and business rules.

## How to Inspect Subscription Counts and Source Operations

When suspecting an external call is duplicated, observe subscription and source locations. `doOnSubscribe` can record how many subscriptions pass through a publisher; `defer` helps place logs right when the source is created:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger sourceCalls = new AtomicInteger();

Mono<String> source = Mono.defer(() -> {
    int call = sourceCalls.incrementAndGet();
    System.out.println("Starting source call " + call);
    return remoteClient.fetchValue();
});

Mono<String> shared = source.cache();

shared.subscribe(this::consumeA);
shared.subscribe(this::consumeB);
```

With a cached `Mono` publisher like this, both subscribers use the same cached signal within the publisher's cache lifecycle. The counter verifies how many times the source supplier is invoked; in a real application, combine metrics, trace IDs, and logs in HTTP adapters or repositories to cross-check actual request counts.

When investigating, distinguish between the number of publisher creations, subscription counts, supplier invocations, and actual requests to external systems. These four numbers are not necessarily equal. For instance, `Mono.just(remoteClient.fetch())` invokes the method when building the publisher; `Mono.defer` invokes it per subscription; `cache` can coalesce multiple subscribers into one execution during the cache window; `retry` can create additional upstream subscriptions.

## Design Principles

When building pipelines with multiple recipients, determine whether each recipient needs a separate execution or needs to observe a single emission together. Place subscriptions at the layer owning the work lifecycle, choose `share`, `publish`, `refCount`, or `cache` based on connection timing and replay needs, and verify behavior when subscribers arrive late or cancel.

For external calls with side effects, evaluate retries, timeouts, cancellation, and multi-instance execution as well. Publisher sharing helps control execution within a single process; idempotency and durable state persistence protect business correctness. When these two layers of responsibility are clearly designed, reactive applications can serve multiple subscribers while keeping I/O costs, replayed data, and repeated execution impacts under control.
