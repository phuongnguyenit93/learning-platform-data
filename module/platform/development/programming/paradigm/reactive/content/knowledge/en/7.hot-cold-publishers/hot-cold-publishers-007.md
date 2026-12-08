# Reconnecting After All Subscribers Leave

A data source shared across multiple subscribers typically needs only one upstream connection. When the first subscriber appears, the application begins receiving data; later subscribers observe the running stream together. When all subscribers leave, the application can cancel the upstream connection to release resources. If a new subscriber appears afterward, the source is subscribed again and a new connection is created.

In Reactor, `publish().refCount()` and the shorthand operator `share()` are commonly used for this lifecycle. Understanding connection, disconnection, and reconnection timing helps design hot/cold sources, avoid creating unnecessary connections, and accurately predict what data a new subscriber will observe.

## 1. A Shared Connection Has Its Own Lifecycle

A cold publisher usually creates or starts source work for each subscription. If multiple subscribers subscribe independently to a cold source, each subscriber may trigger a separate execution. When you want multiple subscribers to observe a single upstream execution together, you can turn the source into a `ConnectableFlux` with `publish()`:

```java
Flux<Long> source = Flux.interval(Duration.ofSeconds(1));

ConnectableFlux<Long> shared = source.publish();
```

`publish()` does not connect the source on its own. You can call `connect()` manually to start the source, or use `refCount` to automatically manage the connection based on subscriber count:

```java
Flux<Long> shared = Flux.interval(Duration.ofSeconds(1))
    .publish()
    .refCount(1);
```

With `refCount(1)`, the first subscriber brings the subscriber count to the threshold of one and activates the upstream connection. Other subscribers that subscribe while the connection is active receive signals from that same connection. When the last subscriber cancels its subscription, the subscriber count drops below the threshold and the upstream connection is cancelled.

`share()` is shorthand for the `publish().refCount()` pattern with a default threshold of one subscriber:

```java
Flux<Long> sharedTicks = Flux.interval(Duration.ofSeconds(1))
    .doOnSubscribe(ignored -> log.info("Starting tick source subscription"))
    .doOnCancel(() -> log.info("Cancelled tick source subscription"))
    .share();
```

Importantly, `share()` shares an active connection. It does not automatically store all emitted elements for late subscribers. A new subscriber joining while the connection is running observes only signals from the time it joins onward.

## 2. Progression When the Last Subscriber Leaves

With `refCount(1)`, a typical lifecycle unfolds as follows:

```mermaid
sequenceDiagram
    participant A as Subscriber A
    participant B as Subscriber B
    participant R as refCount / shared Flux
    participant U as Upstream
    A->>R: subscribe
    R->>U: subscribe (new connection)
    U-->>A: onNext(1)
    B->>R: subscribe
    U-->>A: onNext(2)
    U-->>B: onNext(2)
    A->>R: cancel
    Note over R,U: B is still subscribed
    U-->>B: onNext(3)
    B->>R: cancel
    R->>U: cancel (no subscribers left)
    Note over R,U: Upstream connection disconnected
```

If C subscribes later, `refCount(1)` establishes a new upstream subscription:

```text
First connection:   --●1--●2--●3--X cancel
Gap with no subscribers:          (no shared connection)
Second connection:                             --●1--●2--...
New subscriber C:                              --●1--●2--...
```

In the diagram, `X cancel` illustrates cancelling the upstream connection, not an `onError` signal. The last subscriber leaving does not cause the publisher to send errors to already cancelled subscribers; the subscription is simply disposed/cancelled. When a new subscriber reaches the threshold, the publisher is subscribed to the source again.

With a cold source such as `Flux.interval`, the new subscription starts a new execution cycle. The counter in the example restarts from the source's initial value. With a cold source performing queries or service calls, reconnecting can re-run the query or repeat side effects. Therefore, treat every reconnection as a new source execution.

## 3. Distinguishing Reconnection from Replay

`publish().refCount(1)` shares signals while the connection is active, but does not replay history to new subscribers. For example:

```text
Running source:       --●a--●b--●c--●d--●e--|
Subscriber A:         --●a--●b--●c--●d--●e--|
Late subscriber B:              --●c--●d--●e--|
```

B receives only elements emitted after B subscribed. If A leaves while B remains, the connection is maintained. When B also leaves, the connection is cancelled; subscriber C arriving afterward creates a new connection and does not automatically receive `a`, `b`, `c`, `d`, or `e` from the old connection.

If business requirements dictate that late subscribers receive a portion of history, consider `replay()` or a bounded cache strategy. For instance, `replay(2)` creates a shared stream that can replay up to two stored elements to subscribers joining after the connection is established:

```java
ConnectableFlux<Event> replaying = eventSource.replay(2);
Flux<Event> sharedWithHistory = replaying.refCount(1);
```

Replay changes the data contract and consumes memory to retain elements. Determine the number of elements or retention duration, behavior when the source terminates, and the reset policy of the operator/version in use. `cache()` also has its own retention and replay policy; it should not be treated as an alias for `share()` because their lifecycle goals differ.

## 4. Subscriber Threshold with `refCount(n)`

`refCount(n)` lets you set the minimum number of subscribers required before the upstream connection starts. For example:

```java
Flux<Quote> quotes = quoteSource()
    .publish()
    .refCount(2);
```

In this case, a single subscriber does not start emitting through the shared connection yet. When the second subscriber joins, the threshold of two is reached and the source connects. If the subscriber count drops below two, the upstream connection is cancelled according to `refCount`'s policy.

| Configuration | When It Connects | When It Disconnects |
| --- | --- | --- |
| `refCount(1)` | First subscriber subscribes | Subscriber count drops to 0 |
| `refCount(2)` | At least two subscribers | Subscriber count drops below 2 |
| `refCount(n)` | At least `n` subscribers | Subscriber count drops below `n` |

A threshold greater than one is useful when a source should run only when enough consumers are present. However, if subscribers repeatedly arrive and leave around the threshold, the connection may be created and torn down many times. This incurs connection setup/teardown overhead and can cause cold sources to execute repeatedly.

## 5. Using a Grace Period to Avoid Disconnecting Too Early

Some applications experience brief gaps between two groups of subscribers. If the source disconnects the moment the last subscriber leaves, a new subscriber arriving a few milliseconds later forces the source to restart. `refCount` provides an overload accepting a grace period to delay disconnection:

```java
Flux<Metric> metrics = metricSource()
    .publish()
    .refCount(1, Duration.ofSeconds(5));
```

When the subscriber count drops below the threshold, Reactor waits for five seconds before disconnecting. If a new subscriber arrives within the wait window, the pending disconnection is cancelled and the current connection continues to be used. If the grace period expires without enough subscribers, upstream is cancelled. A subscriber arriving after that point triggers a new connection.

```text
Subscriber A:       subscribe -------- cancel
Subscriber B:                         subscribe
                                    <--- grace --->
Upstream:           connect ====================== continues

Another case:
Subscriber A:       subscribe -------- cancel
                                    <--- grace --->
Upstream:           connect ====================== X cancel
Subscriber B:                                                subscribe
New upstream:                                                connect ===
```

A grace period trades off reconnection latency against resource retention time. Too long a wait window can hold sockets, listeners, or background tasks unnecessarily; too short a window can cause connection flapping when subscribers frequently appear and vanish. Choose the duration based on the source's characteristics and actual subscriber behavior.

## 6. Cold and Hot Sources Behave Differently on Reconnection

The fact that `refCount` resubscribes upstream does not mean every kind of source recreates the exact same data.

A **cold source** generates a data stream per subscription. When the old connection is cancelled and a new subscriber appears, a new subscription typically starts a fresh execution:

```java
Flux<Integer> coldSequence = Flux.defer(() -> {
    log.info("Creating a fresh data read");
    return Flux.range(1, 3);
}).share();
```

If the first group of subscribers receives `1, 2, 3` and leaves, a subsequent group of subscribers can trigger a new read and also receive `1, 2, 3`. For sources reading files, querying databases, or calling APIs, this can cause the work to be performed again.

A **hot source** emits data independently of specific subscribers. If a hot upstream keeps emitting while there is no downstream connection, signals during the gap may be missed. When `refCount` reconnects, new subscribers receive only signals emitted by the hot source from the new subscription point onward:

```text
Hot source:          --●a--●b--●c--●d--●e--●f-->
Shared connection:   --●a--●b--X cancel       --●e--●f-->
Subscriber:          --●a--●b                 --●e--●f-->
                                      c, d missed
```

If losing events while no subscribers are attached is unacceptable, use an appropriate storage or replay mechanism, such as a durable broker, event log, or bounded buffer with an explicit overflow policy. `refCount` manages only subscription lifecycle; it does not automatically store data emitted while no subscribers are present.

## 7. Reconnection Is Not Recovery from Every Terminal Signal

Disconnecting because the subscriber count dropped below the threshold is a subscription-driven lifecycle event. It differs from the source itself terminating with `onComplete` or `onError`:

- `cancel` from departing subscribers asks upstream to stop emitting for that connection.
- `onComplete` indicates the source ended normally.
- `onError` indicates the source terminated due to an error.

Do not treat `refCount` as an automatic retry-after-error policy. If the source errors, determine clearly whether subsequent subscribers will observe the terminal state or whether a new subscription will be created according to the specific publisher/operator semantics. Behavior after a terminal signal can differ from the scenario where all subscribers actively cancel, and operators with replay/cache have their own terminal-signal retention policies.

If you want to retry a source after an error, use `retry` or `retryWhen` with appropriate conditions and bounds. If you want to restart when all subscribers leave and a new subscriber later joins, use `refCount`/`share` with a re-subscribable source. These two policies address two different causes and should be tested independently.

## 8. Comparing `refCount`, `autoConnect`, and Manual `connect`

Three ways of controlling connection have distinct lifecycles:

| Usage | Starts Source | When Subscribers Leave |
| --- | --- | --- |
| `publish().refCount(n)` | When subscriber count reaches `n` | Auto-disconnects when subscriber count drops below `n` |
| `publish().autoConnect(n)` | When subscriber count reaches `n` | Does not auto-disconnect solely because subscribers leave |
| `publish()` + `connect()` | When the managing component calls `connect()` | Managing component must keep and dispose the connection `Disposable` |

`autoConnect` fits when the source should run once started and keep running even if subscribers temporarily disappear. `refCount` fits when the connection should exist only while enough subscribers are present. Manual `connect()` fits when the source's lifecycle is tied to another orchestrating component, such as the application lifecycle:

```java
ConnectableFlux<Event> connectable = eventSource().publish();
Disposable connection = connectable.connect();

// When the component owning the source stops:
connection.dispose();
```

With manual `connect()`, do not forget to store the `Disposable`. Failing to dispose it when the component shuts down can leave the source running and holding resources even with no subscribers left.

## 9. Testing Disconnect and Reconnect Behavior

Lifecycle behavior should be tested by counting how many times upstream is subscribed and cancelled. For example, use `AtomicInteger` to observe:

```java
AtomicInteger subscriptions = new AtomicInteger();
AtomicInteger cancellations = new AtomicInteger();

Flux<Long> shared = Flux.interval(Duration.ofMillis(100))
    .doOnSubscribe(ignored -> subscriptions.incrementAndGet())
    .doOnCancel(cancellations::incrementAndGet)
    .share();
```

A test suite should cover these steps:

1. Subscriber A subscribes; verify upstream is subscribed once.
2. Subscriber B subscribes while A is active; verify no additional upstream subscription is created.
3. A cancels; verify upstream is not cancelled yet because B remains.
4. B cancels; verify upstream receives one cancellation.
5. Subscriber C subscribes after the connection disconnected; verify upstream receives a new subscription.

For grace periods, use `StepVerifier.withVirtualTime` or an appropriate time-control mechanism to verify that a new subscriber arriving before the deadline preserves the connection, whereas one arriving after the deadline triggers a new connection. Do not rely on long `Thread.sleep` calls in unit tests because outcomes easily depend on machine speed and thread scheduling.

Example testing that two subscribers share one connection and a new subscriber creates a fresh connection after all previous subscribers cancel:

```java
AtomicInteger runs = new AtomicInteger();
AtomicInteger cancellations = new AtomicInteger();

Flux<Long> shared = Flux.defer(() -> {
    runs.incrementAndGet();
    return Flux.interval(Duration.ofSeconds(1))
        .doOnCancel(cancellations::incrementAndGet);
}).share();

Disposable a = shared.subscribe();
Disposable b = shared.subscribe();
assertEquals(1, runs.get());

a.dispose();
assertEquals(0, cancellations.get()); // B still holds the connection.

b.dispose();
assertEquals(1, cancellations.get()); // Last subscriber has left.

Disposable c = shared.subscribe();
assertEquals(2, runs.get());
c.dispose();
```

`Flux.defer` increments the counter each time `share()` creates an upstream subscription. `Flux.interval` keeps the source alive until cancelled, allowing the example to verify sharing and reconnection without waiting for source completion. In production tests, add an assertion for `cancellations` after C disposes and use `StepVerifier` or virtual time when verifying emitted elements or grace periods.

## 10. Choosing a Lifecycle Policy Based on Data Requirements

Before using `share()` or `refCount`, determine whether the source is cold or hot, whether it can be resubscribed, and what should happen when no subscribers remain. If each group of subscribers needs a fresh cold execution, `refCount(1)` may fit. If subscribers frequently leave briefly, a grace period avoids repeated connection setup. If late subscribers need older data, replay or dedicated storage is required. If the source must run for the entire application lifecycle, `autoConnect` or lifecycle-managed `connect()` may be more appropriate.

Distinguish reconnecting after all subscribers cancel from retrying after `onError`, and from replaying for late subscribers. Each behavior has its own contract. Once a policy is chosen, test subscribe/cancel counts, missed data, whether cold sources re-run, and behavior when the source completes or errors. That way, the hot/cold source lifecycle stays clear for both upstream and all downstream subscribers.
