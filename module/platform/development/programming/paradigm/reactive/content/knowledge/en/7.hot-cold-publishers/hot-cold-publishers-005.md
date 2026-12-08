# Manual Connection, Auto-Connection, and Subscriber Counting

A cold data source typically starts separate work for each Subscriber. This fits when each recipient needs an independent execution, but can cause duplicated I/O or computation when multiple recipients need the same event stream. With a hot source or a shared stream, multiple Subscribers can observe the same data emission. In Project Reactor, `ConnectableFlux` separates subscription time from source connection time; the `autoConnect` and `refCount` operators help decide when the connection opens and when it closes.

This topic belongs to the **Hot and Cold Publishers** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Reactive Streams Publisher–Subscriber contract, and backpressure, followed by practicing Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When sharing a source, we need to understand clearly who activates the source, what the minimum Subscriber count is, and how connection lifecycle depends on Subscribers subscribing or cancelling.

## Why Control Connection Timing?

Suppose a service reads a market price stream from a network connection. Three components all need the data: a history logger, an indicator calculator, and a monitoring screen. If each Subscriber creates an independent subscription to a cold source representing the network connection, the application might open three connections and perform three identical reads. If the goal is to share the same read, we need a Publisher capable of multicasting.

In Reactor, `publish()` converts a `Flux` into a `ConnectableFlux<T>`. Subscribers can subscribe first; the source begins emitting only when the application invokes `connect()` or uses an auto-connection policy. This introduces two phases:

1. **Subscribe:** Subscribers join the shared stream and prepare to receive signals.
2. **Connect:** the upstream source is activated to start emitting data.

```text
Subscriber A ── subscribe ──┐
                            ├── ConnectableFlux ── connect ── Source
Subscriber B ── subscribe ──┘
```

When the source starts, participating Subscribers observe that emission run together. Because this shares a single upstream subscription, data is not regenerated separately per Subscriber as it would be with an unshared cold source.

## Manual Connection with `publish()` and `connect()`

`publish()` creates a `ConnectableFlux`, but does not activate the source on its own. The application calls `connect()` after subscribing the required recipients:

```java
import reactor.core.publisher.ConnectableFlux;
import reactor.core.publisher.Flux;
import reactor.core.Disposable;

ConnectableFlux<String> sharedEvents = Flux.just(
        "ORDER_CREATED",
        "PAYMENT_CONFIRMED",
        "ORDER_SHIPPED"
    )
    .publish();

sharedEvents.subscribe(event ->
    System.out.println("Audit: " + event)
);

sharedEvents.subscribe(event ->
    System.out.println("Metrics: " + event)
);

Disposable connection = sharedEvents.connect();
```

Both Subscribers are subscribed before `connect()` is called. When the connection opens, the source emits once and both sides receive the corresponding events. `connect()` returns a `Disposable` representing the upstream connection; the application can call `connection.dispose()` to disconnect before the source completes on its own.

Call order matters greatly. If the source is synchronous and the application calls `connect()` before subscribing Subscribers, the source can emit and complete immediately. Subscribers that subscribe afterward will miss the emitted elements:

```java
ConnectableFlux<Integer> numbers = Flux.range(1, 3).publish();

numbers.connect();                 // Synchronous source may emit everything right here
numbers.subscribe(System.out::println); // May receive no elements at all
```

With asynchronous or long-running sources, a Subscriber that subscribes after connection can receive subsequent elements, but does not receive elements emitted before subscription time. `ConnectableFlux` does not retain full history for replay by default. If late Subscribers need earlier values, consider `replay()` with appropriate memory or time bounds.

### When Should You Call `connect()` Manually?

Manual connection is useful when an application has an explicit startup moment, such as connecting only after all monitoring components are ready. It is also useful when the source lifecycle is controlled by a higher-level lifecycle manager.

What must be managed is the lifecycle of the `Disposable` returned from `connect()`. If you do not keep a reference to it, the application may lose the ability to proactively stop an infinite source. Finite sources can complete on their own; for continuous sources, determine which event will close the connection—for instance, when the application shuts down or no component needs the data anymore.

## Auto-Connecting After a Number of Subscribers with `autoConnect`

If you do not want to call `connect()` manually, you can turn a `ConnectableFlux` into an auto-connecting `Flux` with `autoConnect(n)`. The source connects once at least `n` Subscribers have subscribed:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<Long> sharedTicks = Flux.interval(Duration.ofMillis(500))
    .take(6)
    .publish()
    .autoConnect(2);

sharedTicks.subscribe(tick ->
    System.out.println("Dashboard: " + tick)
);

sharedTicks.subscribe(tick ->
    System.out.println("Recorder: " + tick)
);
```

The first Subscriber subscribes, but the threshold of two parties is not met yet, so the source does not start. When the second Subscriber subscribes, Reactor automatically connects upstream. Both receive the ticks emitted after connection time.

`autoConnect(1)` works well when you want to start immediately as soon as the first Subscriber appears. Thresholds greater than one are useful when waiting for a group of components to attach before activating the source. However, `autoConnect` is not an auto-disconnect policy when Subscribers leave. Once the threshold is reached and the source has connected, all Subscribers unsubscribing does not automatically dispose the upstream connection. The source continues until completion or until the connection is explicitly managed and cancelled.

You can pass a callback to `autoConnect` to receive the connection's `Disposable`:

```java
ConnectableFlux<Long> connectable = Flux.interval(Duration.ofSeconds(1))
    .publish();

Flux<Long> automatic = connectable.autoConnect(2, connection ->
    System.out.println("Connected; handle=" + connection)
);
```

This callback is useful for observing or storing the connection handle inside a lifecycle manager. Do not neglect managing infinite sources merely because the connection was created automatically.

## Connecting Based on Active Subscriber Group with `refCount`

`refCount(n)` also waits for at least `n` Subscribers before connecting. The key difference is that it tracks Subscriber lifecycles: once all current Subscribers have cancelled or terminated, the upstream connection is cancelled. A new group of Subscribers can trigger a fresh connection to the source:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<Long> sharedTicks = Flux.interval(Duration.ofMillis(500))
    .publish()
    .refCount(2);
```

With `refCount(2)`, the first Subscriber does not activate the source yet. When the second Subscriber joins, the source connects. If one cancels while the other remains active, the connection stays open. Once no Subscribers remain in the group (or below threshold), Reactor cancels the upstream connection. This differs from `autoConnect(2)`, which keeps the connection alive after the threshold was once reached.

`refCount` suits sources that can be reopened, such as a cold Publisher that creates a fresh connection upon resubscription. For external sources that cannot restart or have non-idempotent side effects, carefully analyze what happens when a group of Subscribers leaves and later resubscribes.

### Waiting a Grace Period Before Disconnecting

Some applications have Subscribers coming and going over brief intervals. Disconnecting the source the instant the last Subscriber leaves and immediately reconnecting when a new Subscriber appears can cause unnecessary network churn. You can use `refCount(n, gracePeriod)` to wait a duration before disconnecting:

```java
Flux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .publish()
    .refCount(1, Duration.ofSeconds(5));
```

With this policy, when the last Subscriber leaves, Reactor starts a five-second wait timer. If a new Subscriber arrives during that window, the existing connection can be maintained; otherwise, upstream is cancelled. A grace period can reduce connection churn, though it also means the source continues consuming resources while temporarily having no consumers.

## Comparing `connect`, `autoConnect`, `refCount`, and `share`

| Connection Mode | When Source Opens | When Subscribers Leave | Common Use Case |
|---|---|---|---|
| `publish()` + `connect()` | When the application calls `connect()` | Application manages `Disposable`; connection does not auto-close just because Subscribers leave | Explicit control over timing and lifecycle |
| `autoConnect(n)` | When Subscriber count reaches `n` | Does not auto-disconnect when all Subscribers cancel; connection continues until source ends or is managed separately | Wait for a group of components, then run once |
| `refCount(n)` | When Subscriber count reaches `n` | Disconnects upstream when all Subscribers in current group leave (count drops below threshold) | Share while consumers are present |
| `refCount(n, gracePeriod)` | When Subscriber count reaches `n` | Waits grace period before disconnecting if no Subscriber returns | Avoid rapid open/close cycling when Subscribers fluctuate |
| `share()` | When the first Subscriber subscribes | Shares while Subscribers exist; disconnects when none remain | Concise form for sharing with threshold 1 |

In typical usage, `share()` corresponds to the `publish().refCount(1)` model. Reactor versions may refine race handling at subscribe/cancel boundaries; when relying on edge behavior, check the documentation of the version in use. Regardless of choice, remember that sharing a stream is not equivalent to replaying history for late Subscribers.

## Counting Active Subscribers

To observe how many recipients are currently participating, you can use `doOnSubscribe` to increment a counter and `doFinally` to decrement it when a subscription completes, errors, or is cancelled. Use `AtomicInteger` because callbacks may run across multiple threads:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

AtomicInteger activeSubscribers = new AtomicInteger();

Flux<Integer> shared = Flux.range(1, 5)
    .publish()
    .refCount(2);

Flux<Integer> observed = shared
    .doOnSubscribe(subscription -> {
        int count = activeSubscribers.incrementAndGet();
        System.out.println("Active subscribers: " + count);
    })
    .doFinally(signal -> {
        int count = activeSubscribers.decrementAndGet();
        System.out.println("Active subscribers: " + count + ", signal=" + signal);
    });

observed.subscribe(value -> System.out.println("A: " + value));
observed.subscribe(value -> System.out.println("B: " + value));
```

Both hooks are placed **after** `publish().refCount(2)`, on the downstream path through which each Subscriber passes. Thus, each subscription by A or B increments the counter; when that subscription completes, errors, or is cancelled, `doFinally` decrements it. With a finite `Flux.range` source, the two subscriptions can complete quickly and the counter returns to zero.

Hook placement determines what the count means. Placing `doOnSubscribe` before `publish()` puts the hook upstream and usually observes only the source connection subscription, rather than counting individual downstream Subscribers. To measure active recipients, place hooks after the sharing boundary.

### Counting Total Subscriptions vs. Active Count

These two metrics answer different questions:

- **Total subscriptions:** how many subscribe events occurred over time. Simply increment a counter in `doOnSubscribe` without decrementing.
- **Active Subscribers:** how many subscriptions have not yet terminated. Increment in `doOnSubscribe`, decrement in `doFinally`.

Example using two counters:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import reactor.core.publisher.Flux;

AtomicLong totalSubscriptions = new AtomicLong();
AtomicInteger activeSubscriptions = new AtomicInteger();

Flux<Integer> shared = Flux.range(1, 5)
    .publish()
    .refCount(2);

Flux<Integer> monitored = shared
    .doOnSubscribe(s -> {
        totalSubscriptions.incrementAndGet();
        activeSubscriptions.incrementAndGet();
    })
    .doFinally(signal -> activeSubscriptions.decrementAndGet());
```

`totalSubscriptions` is the total number of subscribe events observed at the hook location; `activeSubscriptions` is the number of currently open subscriptions. If retries, resubscribes, or re-subscriptions after cancel occur, each new subscription is counted as a new entry. Name metrics to reflect the exact measurement scope—such as `downstream_active_subscriptions` instead of calling it generically "connection count."

### Do Not Confuse Subscriber Count with Connection Threshold

The parameter `n` in `autoConnect(n)` or `refCount(n)` is the minimum threshold to trigger connection. It is not an API to query the current Subscriber count and does not replace observability metrics. To display the number of current listeners, measure at the downstream boundary as shown above or use the application's instrumentation/metrics mechanism.

Subscription count also does not necessarily equal user count, HTTP request count, or network connection count. One component may create multiple subscriptions; one subscription may serve a business session; and one upstream connection may be shared across many Subscribers. Define clearly what unit is being counted before naming metrics.

## Data and Lifecycle Considerations

**Late Subscribers may miss already emitted data.** `publish()` shares signals from connection time onward. If some older elements must be replayed, consider `replay()` with size or time bounds to avoid retaining unbounded history.

**One slow Subscriber can affect the shared stream.** `publish()` coordinates Subscriber demand and may pause emitting when group demand prevents advancing. This differs from each Subscriber having an independent copy. Design buffers, prefetch, and slow-consumer handling according to data characteristics.

**`autoConnect` does not auto-release infinite sources.** If a source does not terminate, store and manage the connection handle or choose `refCount` if the source lifecycle should follow the Subscriber group.

**`refCount` can restart the source.** When the old group leaves and a new group subscribes, a cold source may be resubscribed and re-execute side effects. Do not use this pattern for non-repeatable operations without idempotency or appropriate management.

**Cancelling one Subscriber does not cancel the whole shared stream.** With `refCount`, upstream disconnects only when no Subscribers remain (or count drops below threshold). With `autoConnect`, the connection continues after the threshold is met. Understanding this prevents inadvertently stopping data for components that still need the source.

## Testing Connection Policies

You can use `StepVerifier` to verify that data is shared and the source starts only after enough Subscribers attach. The following example tests `publish().autoConnect(2)`:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SharedPublisherTest {
    @Test
    void autoConnectStartsAfterSecondSubscriber() {
        Flux<Integer> shared = Flux.range(1, 3)
            .publish()
            .autoConnect(2);

        List<Integer> secondSubscriberValues = new CopyOnWriteArrayList<>();

        StepVerifier.create(shared)
            .then(() -> shared.subscribe(secondSubscriberValues::add))
            .expectNext(1, 2, 3)
            .verifyComplete();

        assertEquals(List.of(1, 2, 3), secondSubscriberValues);
    }
}
```

With thresholds greater than one, tests must create and subscribe enough Subscribers before awaiting terminal signals on each side. You can coordinate two `StepVerifier` instances using `then(...)`, `TestPublisher`, or a test Subscriber with a latch. Never write a test that subscribes only one verifier and waits for completion, because an `autoConnect(2)` source will not connect yet and the verifier may hang indefinitely.

Behaviors that should be tested explicitly:

- `connect()`: source does not emit before connecting; already subscribed Subscribers receive the emission together after connection.
- `autoConnect(n)`: source does not run when Subscribers are fewer than `n`; connection starts when the threshold is reached and does not auto-disconnect merely because Subscribers cancel.
- `refCount(n)`: source connects at threshold; when all Subscribers cancel, upstream is disposed; a new group can establish a fresh connection.
- Grace period: a Subscriber returning within the wait window preserves the connection per policy; once the timeout elapses with no one returning, upstream disconnects.
- Subscriber counting: every subscribe increments exactly once and every terminal/cancel decrements exactly once; counter is non-negative after all subscriptions end.

For time-dependent tests, prefer virtual time or test schedulers for deterministic results. To verify the source is genuinely resubscribed, attach a subscription counter to the cold source using `Flux.defer` and assert initialization count rather than inferring from log lines.

## Self-Check

1. Why does `publish()` not start emitting yet? What is the role of `connect()`?
2. With `autoConnect(2)`, what happens after the first Subscriber subscribes? What happens when the second Subscriber joins?
3. When does `refCount(2)` disconnect upstream? What happens if only one of the two Subscribers cancels?
4. What is the most important difference between `autoConnect` and `refCount` when all Subscribers leave?
5. Why should Subscriber-counting hooks be placed after `publish()` or `refCount()`?
6. Distinguish total subscriptions from active Subscribers. Which hooks are suitable for updating each metric?
7. A Subscriber subscribes after a hot source has already emitted three elements. Why does that Subscriber not automatically receive the three older elements?

By controlling connection timing, Subscriber thresholds, and disconnection lifecycles, you can share a single data emission across multiple components, avoid duplicate work, and accurately measure active subscriptions in a Reactor pipeline.
