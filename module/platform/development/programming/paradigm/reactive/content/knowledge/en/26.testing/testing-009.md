# Testing Hot Sources, Late Subscriptions, and Data Replay

## Why Subscription Timing Is Part of the Result

With a cold publisher, each subscription typically starts a fresh source execution. Whether a subscriber arrives earlier or later does not alter the data received by its own execution. In contrast, a hot publisher emits signals along an ongoing stream of events; a subscriber receives only signals emitted while it is participating, unless the source stores and replays history.

This distinction matters greatly when testing event buses, WebSockets, SSE, sensors, message streams, or a pipeline shared across multiple subscribers. A test that checks only the sequence of values can still be wrong if it fails to control when subscription happens, when the source begins emitting, and when subscribers cancel.

In `REACTIVE_PROGRAMMING`, `Mono` and `Flux` represent asynchronous data, while Reactive Streams defines subscription lifecycle, demand, and cancellation. When testing hot sources, confirm all three factors: which subscribers are active when events fire, whether late subscribers receive history, and how the source terminates or is cancelled.

## Distinguishing Cold, Hot, and Replay Sources

| Source Type | Behavior on New Subscriber | Common Examples |
|---|---|---|
| Cold | Each subscriber starts a separate execution and receives that run's data sequence | `Flux.range`, `Mono.fromCallable`, re-subscribed reactive queries |
| Hot | Source emits independently of subscribers; new subscribers receive only events from the moment they join | Event listeners, sensors, market price feeds, live multicast sources |
| Replay | Source emits events and retains partial or full history for late subscribers to receive | `Sinks.many().replay()`, `ConnectableFlux.replay()`, cache |

Cold/hot describes the relationship between subscription and emission. Replay describes the source's history policy. A hot source may replay nothing, replay a number of recent elements, or cache all signals. Do not judge source type by the `Flux<T>` return type alone; inspect how the publisher is created and which sharing operators are applied.

Simple cold example:

```java
import reactor.core.publisher.Flux;

Flux<Integer> cold = Flux.range(1, 3);

cold.subscribe(value -> System.out.println("A: " + value));
cold.subscribe(value -> System.out.println("B: " + value));
```

Each subscription runs its own `range` and receives `1, 2, 3`. If the source is `Mono.fromCallable`, the callable is also re-invoked per subscription. Note that `Mono.just(value)` evaluates `value` eagerly when constructing the publisher; it replays the same already-created value rather than re-evaluating the expression.

A hot source can emit events even with no subscribers. If the source stores no history, a subscriber registering later misses earlier events. This behavior must be tested explicitly, especially when subscribers initialize after the application has already connected to the source.

## Controlling Timing with TestPublisher

Reactor Test provides `TestPublisher` to actively emit `onNext`, `onComplete`, and `onError` in tests. `TestPublisher.create()` creates a hot publisher: it sends signals to currently subscribed subscribers and does not replay old elements to later subscribers. `TestPublisher.createCold()` is appropriate when you need a test source that replays the signal sequence for each subscriber.

The following example shows the first subscriber receiving the first event, while a later subscriber receives only new events:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

TestPublisher<String> source = TestPublisher.create();
Flux<String> hotEvents = source.flux();

StepVerifier.create(hotEvents)
    .then(() -> source.next("event-1"))
    .expectNext("event-1")
    .thenCancel()
    .verify();

StepVerifier.create(hotEvents)
    .then(() -> source.next("event-2"))
    .expectNext("event-2")
    .thenCancel()
    .verify();
```

The second test does not receive `event-1`, because that element was emitted before the second subscription was created. `then(...)` runs the emission after StepVerifier has subscribed, letting the test control event and subscription ordering. Each verifier cancels its subscription after verifying its event; `TestPublisher` can still be used to drive subsequent subscriptions.

Do not use `TestPublisher.createCold()` to test history-loss behavior of a hot source. A cold source replays data to new subscribers and can mask real timing bugs. Choose the test publisher type matching the production source's contract.

### Testing Late Subscribers While the First Subscriber Remains Active

In some scenarios, you need to confirm that two subscribers listen to the same live source simultaneously, yet the second subscriber does not receive events emitted before it joined. You can keep the first subscriber active via a manually controlled test subscriber, or use `Sinks.Many` to emit events after each subscription is established.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.Many<Integer> live = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<Integer> hot = live.asFlux();

StepVerifier.create(hot)
    .then(() -> live.emitNext(1, Sinks.EmitFailureHandler.FAIL_FAST))
    .expectNext(1)
    .thenCancel()
    .verify();

StepVerifier.create(hot)
    .then(() -> live.emitNext(2, Sinks.EmitFailureHandler.FAIL_FAST))
    .expectNext(2)
    .thenCancel()
    .verify();
```

The second subscriber receives only `2`. `multicast().onBackpressureBuffer()` shares new events among participating subscribers; it does not keep emitted history for replay. The buffer in the sink regulates active subscribers, not as a history store for late subscribers.

If you want to test two active subscribers at once, you can use two verifiers driven by the same test source in a test fixture, or use `StepVerifier` together with `PublisherProbe`/`TestPublisher` assertions. What matters is emitting an event after both subscriptions are registered, or emitting one before and another after the second subscriber joins to compare what each side receives.

The example below keeps the first subscriber active with `BaseSubscriber`, then subscribes a second subscriber with `StepVerifier`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

TestPublisher<String> source = TestPublisher.create();
Flux<String> hot = source.flux();
List<String> firstReceived = new ArrayList<>();

BaseSubscriber<String> first = new BaseSubscriber<String>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        requestUnbounded();
    }

    @Override
    protected void hookOnNext(String value) {
        firstReceived.add(value);
    }
};

hot.subscribe(first);
source.next("before-second-subscriber");

StepVerifier.create(hot)
    .then(() -> source.next("after-second-subscriber"))
    .expectNext("after-second-subscriber")
    .thenCancel()
    .verify();

assertEquals(Arrays.asList(
    "before-second-subscriber",
    "after-second-subscriber"), firstReceived);
first.dispose();
```

The first subscriber receives both events. The second subscriber receives only the event emitted after it subscribed. The `firstReceived` list is written only by the first subscriber in this sequential test; if callbacks can execute concurrently, use a thread-safe structure or proper synchronization.

## Testing Bounded Replay with Sinks

When a source must replay data for late subscribers, `Sinks.many().replay()` provides variants that store history. `limit(n)` retains at most the `n` most recent elements; a new subscriber receives the retained history and then continues receiving new signals if the source is still active.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.Many<Integer> replaySink = Sinks.many().replay().limit(2);
Flux<Integer> replayed = replaySink.asFlux();

StepVerifier.create(replayed)
    .then(() -> {
        replaySink.emitNext(10, Sinks.EmitFailureHandler.FAIL_FAST);
        replaySink.emitNext(20, Sinks.EmitFailureHandler.FAIL_FAST);
        replaySink.emitNext(30, Sinks.EmitFailureHandler.FAIL_FAST);
        replaySink.emitComplete(Sinks.EmitFailureHandler.FAIL_FAST);
    })
    .expectNext(10, 20, 30)
    .verifyComplete();

StepVerifier.create(replayed)
    .expectNext(20, 30)
    .verifyComplete();
```

The first subscriber is active throughout and receives all three elements. The sink keeps only the two most recent elements in history; the second subscriber, subscribing after the source completed, receives `20`, `30`, and then `onComplete`. This tests a bounded replay policy as well as replayed terminal signals.

Replay does not mean durable storage. Sink data lives in process memory and is lost when the application stops. If you need message replay after restarts, offset confirmation, or delivery guarantees, use an appropriate broker or persistent store.

## Distinguishing Multicast, Replay, and Cache

Sharing mechanisms in Reactor have different behaviors:

| Mechanism | Shares Upstream Subscription | Late Subscriber | What to Test |
|---|---|---|---|
| `publish().refCount(1)` / `share()` | Yes, while connection is shared | Receives signals only from join time, no past history | Connection threshold, subscriber departure, and reconnection |
| `publish().autoConnect(n)` | Connects once `n` subscribers arrive | Does not replay pre-join signals | When source starts and subscriber trigger count |
| `publish()` + `connect()` | Connection controlled by application | Later subscribers receive only remaining signals | Which subscribers registered before `connect()` and who disposes connection |
| `replay().limit(n)` | Shares one source and stores latest `n` elements | Receives history within the limit | History bound, replay order, and terminal signals |
| `cache()` | Shares and stores emitted signals | Can receive cached values, empty, or error | TTL, error/empty caching, and shared data scope |
| `Sinks.many().multicast()` | Multiple subscribers receive new events from same sink | Does not replay history | Zero-subscriber behavior, demand, and overflow |

`share()` is a convenience shorthand for a publisher shared across active subscribers; it is not a cache. When all subscribers leave, the upstream connection may be cancelled; a new group of subscribers may trigger a new execution. For already-completed sources, re-subscription behavior depends on state and how the publisher was constructed; write tests for the exact semantics needed rather than assuming `share()` caches results.

`autoConnect(n)` starts connecting once enough subscribers join, yet does not automatically disconnect when subscriber count drops below the threshold. `refCount(n)` tracks subscriber count and can cancel the connection when count drops below the threshold. If managing connections manually via `connect()`, retain the returned `Disposable` so the source can be stopped when the application no longer needs it.

## Testing ConnectableFlux and Connection Timing

`publish()` produces a `ConnectableFlux`, letting subscribers register first before starting upstream with `connect()`. This is useful when multiple consumers must be ready before the source emits:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.Disposable;
import reactor.core.publisher.ConnectableFlux;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicReference<ConnectableFlux<Long>> sourceRef = new AtomicReference<>();
AtomicReference<Disposable> connectionRef = new AtomicReference<>();

StepVerifier.withVirtualTime(() -> {
        ConnectableFlux<Long> source = Flux.interval(Duration.ofSeconds(1))
            .take(3)
            .publish();
        sourceRef.set(source);
        return source;
    })
    .then(() -> connectionRef.set(sourceRef.get().connect()))
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();

connectionRef.get().dispose();
```

The example constructs `ConnectableFlux` inside the supplier so the virtual scheduler is installed before `interval` is built. StepVerifier subscribes first, calls `connect()` inside `then`, and then advances the virtual clock by three seconds. `connectionRef` holds the handle so the test can dispose it afterward; in long-lived applications, this handle must belong to a component managing the source lifecycle. Avoid `Thread.sleep`, which makes tests slow and flaky under machine load.

## Testing Late Subscriptions With and Without Replay

A useful test should clearly express expectations for both the first subscriber and late subscribers. For non-replaying sources, the second subscriber must not receive old events. For bounded-replay sources, the second subscriber must receive the exact retained history.

```java
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.Many<String> live = Sinks.many().multicast().onBackpressureBuffer();
StepVerifier.create(live.asFlux())
    .then(() -> live.emitNext("A", Sinks.EmitFailureHandler.FAIL_FAST))
    .expectNext("A")
    .thenCancel()
    .verify();

Sinks.Many<String> history = Sinks.many().replay().limit(1);
StepVerifier.create(history.asFlux())
    .then(() -> {
        history.emitNext("A", Sinks.EmitFailureHandler.FAIL_FAST);
        history.emitNext("B", Sinks.EmitFailureHandler.FAIL_FAST);
    })
    .expectNext("A", "B")
    .thenCancel()
    .verify();

StepVerifier.create(history.asFlux())
    .expectNext("B")
    .thenCancel()
    .verify();
```

The two cases have different contracts: `live` emits only new signals, whereas `history` retains one recent element. When testing long-lived sources that have not completed, use `thenCancel()` to finish the verifier and confirm the subscriber can leave the stream. If the test needs to check source completion, emit `emitComplete` or `emitError` and use `verifyComplete`/`expectError`.

## Testing Terminal Signals and Cancellation

A hot source may keep running after one subscriber cancels if other subscribers remain or if the source has an independent lifecycle. Therefore, tests must distinguish cancelling one subscription from stopping the entire source.

With multicast `Sinks.Many`, you can verify one subscriber cancels while another keeps receiving new events by driving two independent subscriptions. With `ConnectableFlux`, verify whether the upstream connection stays active when subscriber count drops below `refCount`, or keeps running when using `autoConnect`.

Cases worth testing:

- A subscriber registering before emission receives the corresponding events.
- A subscriber registering after a non-replaying event does not receive old events.
- A late subscriber on a replay source receives the configured count of historical elements.
- A new subscriber after `onComplete` or `onError` receives the terminal signal and history matching the sink/cache type.
- One subscriber cancelling does not accidentally stop a source still used by other subscribers.
- When no subscribers remain, the source stops or continues according to `refCount`, `autoConnect`, or manual connection semantics.
- A source emitting faster than demand obeys the chosen buffer, drop, latest, or overflow policy.
- Late subscribers do not receive data from another tenant/request if a shared source partitions by context.

`TestPublisher` can assert subscriber count, cancellation, and requests; `StepVerifier` verifies the observed signal sequence. Combining both tools lets tests verify not only values but also subscription and demand state.

## Testing Demand and Overflow of Hot Sources

A hot source can emit independently of downstream speed. When testing, check what happens if a subscriber initially requests little or no data yet. With `TestPublisher`, you can verify requests sent to the source; with `Sinks.Many`, pick the corresponding sink type and overflow policy.

```java
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

Sinks.Many<Integer> replay = Sinks.many().replay().limit(2);

StepVerifier.create(replay.asFlux(), 0)
    .then(() -> {
        replay.emitNext(1, Sinks.EmitFailureHandler.FAIL_FAST);
        replay.emitNext(2, Sinks.EmitFailureHandler.FAIL_FAST);
    })
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(1)
    .expectNext(2)
    .thenCancel()
    .verify();
```

The verifier starts with zero demand. The sink retains history per its configured limit, while the subscriber observes elements only when requesting demand. This tests the interaction between replay and backpressure; it does not mean every external hot source can be paused by requests. If the root source is push-only, test buffering and overflow separately.

For overflow strategies, create a scenario where the source emits faster than the subscriber and verify the policy. For example, for snapshots where the latest value is acceptable, test `onBackpressureLatest()` by requesting only one element, emitting multiple values, requesting again, and confirming the retained element matches expected semantics. For audit events, a bounded-buffer test must confirm overflow emits an error or triggers a handler, rather than testing normal load only.

## Common Mistakes When Testing Hot Sources

- **Emitting data before the subscriber is established:** the test misses events because hot sources do not replay. Place emissions inside `then(...)` after StepVerifier subscribes.
- **Using a cold source to simulate an event bus:** late subscribers receive the entire sequence again and hide timing bugs. Use `TestPublisher.create()` or a multicast sink.
- **Assuming `share()` stores history:** new subscribers receive signals only from the moment they join; use replay/cache if history is needed.
- **Confusing buffer with replay:** a buffer holds elements awaiting the current subscriber's demand; replay stores history for later subscribers.
- **Not checking terminal signals:** subscribers might receive the right data while the source fails to complete or error per contract.
- **Not checking cancellation:** upstream listeners or connections might keep running after no subscribers remain.
- **Using `Thread.sleep` for timing:** tests depend on machine speed and become flaky; use `StepVerifier.then`, `thenAwait`, and virtual time.
- **Constructing time publishers before `withVirtualTime`:** the virtual scheduler cannot control operators created earlier; construct publishers inside the supplier.
- **Unbounded replay:** small tests still pass while production can retain huge history in heap; set a limit or TTL.
- **Ignoring Sink emission failures:** `tryEmitNext`/`emitNext` can fail when a sink is terminated, has no subscribers, or emissions are not serialized; check the result per policy.

## Workflow for Testing Hot Sources and Late Subscriptions

First, describe the source contract: cold or hot, replay or no replay, when new subscribers start receiving, how the source terminates, and whether one subscriber's cancellation affects the source or other subscribers. Choose `TestPublisher` to drive signals, `Sinks.Many` to test sink behavior, and `ConnectableFlux` to test connect/refCount timing.

Next, write tests with explicit subscribe and emit milestones. Verify the first subscriber, late subscribers, replay history, terminal signals, demand, and cancellation. Use virtual time for sources with timers or intervals; never use sleep to synchronize tests. With replay, bound the history and also test subscribers arriving after the source has completed.

Finally, test overload behavior and source lifecycle: whether buffers fill up, whether data is dropped/replaced with latest per business rules, whether cancelling a subscriber releases resources, and whether remaining subscribers continue receiving events. Testing timing and replay policies accurately uncovers bugs that surface only when multiple components listen to a shared event stream in production.
