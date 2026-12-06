# Closing Data Sources When No Receivers Remain and Avoiding Forgotten Subscriptions

An RSocket stream can emit data continuously over long periods: telemetry, device state, notifications, or business events. When a client cancels its subscription or disconnects, the server must propagate the cancellation signal back to the data source and release open listeners, cursors, sockets, or resources. If the source keeps running after zero subscribers remain, the application wastes CPU, memory, and connections, and may keep generating data nobody receives.

In Project Reactor, this lifecycle is managed through subscriptions and cancellation. Operators such as **share() / refCount()** control shared sources by subscriber count; **using** and **usingWhen** bind resources to a subscription's lifecycle; **doFinally** observes termination caused by complete, error, or cancel. At the Spring RSocket layer, handlers should return a Flux so the framework manages subscription and cancellation rather than calling subscribe() manually and discarding the Disposable.

This lesson focuses on closing sources when no receivers remain, sharing sources across multiple RSocket clients, and managing intentional background subscriptions to prevent resource leaks.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish cold publishers, hot publishers, and subscriptions.
- Explain how cancellation from an RSocket request-stream propagates to a publisher.
- Use share() and refCount() to disconnect upstream when the last subscriber leaves.
- Distinguish refCount() from autoConnect() and manual connection.
- Bind resource lifecycles to subscriptions with using or usingWhen.
- Use doFinally to observe complete, error, and cancel.
- Write adapters for listener APIs to close registrations when subscriptions end.
- Avoid calling subscribe() inside services or RSocket handlers without managing the Disposable.
- Test resource release when one or all subscribers cancel.

## 1. Subscriptions Drive Stream Lifecycles

A Flux describes a source capable of emitting 0 to many elements. Creating a Flux usually only describes the pipeline; the source starts working only when a subscriber subscribes.

A subscription lifecycle consists of:

1. A subscriber subscribes to the publisher.
2. The publisher emits data according to demand.
3. The subscriber can keep receiving data or cancel the subscription.
4. The publisher completes, emits an error, or receives cancellation.
5. Resources bound to the subscription are released.

~~~mermaid
flowchart TD
    A["Create Flux pipeline"] --> B["Subscriber subscribes"]
    B --> C["Source starts emitting data"]
    C --> D{"Subscription still active?"}
    D -- Yes --> E["Emit data per demand"]
    E --> D
    D -- Cancel --> F["Cancellation propagates upstream"]
    D -- Complete / Error --> G["Terminal signal"]
    F --> H["Close listener / cursor / socket"]
    G --> H
~~~

A properly designed data source must react to cancellation. If the source creates an external listener, the publisher needs logic to unregister it. If the source opens a cursor or connection, the publisher must close it when the subscription ends.

### 1.1. Cold Publishers

A cold publisher creates dedicated work or resources per subscriber. Example:

~~~java
Flux<DeviceEvent> events(String deviceId) {
    return Flux.defer(() ->
            repository.watchEvents(deviceId));
}
~~~

Every time events(deviceId) is subscribed to, the lambda inside defer runs to create a publisher for that subscriber. If repository.watchEvents opens a cursor or registers a listener, it must close that resource when the subscriber cancels or the stream finishes.

Common cold source examples:

- Mono.fromCallable(...) performs work upon subscription.
- Flux.defer(...) creates a fresh publisher for each subscriber.
- Flux.interval(...) creates a separate schedule per subscription.
- Reactive queries or cursors whose lifecycles are tied to a subscription.

### 1.2. Hot Publishers

A hot publisher can emit data independently of individual subscribers. Examples include an adapter listening to a device or a Sinks.Many receiving events from external callbacks.

With zero subscribers, the producer may still run. That is not automatically wrong: some producers are intentional background services. However, if a source exists solely to serve active stream viewers, you need a policy to stop the producer when the last subscriber leaves.

### 1.3. Multiple Subscribers and One Upstream Source

When multiple clients watch the same device, you may want to share a single device listener instead of opening one listener per client:

~~~text
RSocket client A ----\
RSocket client B -----+--> shared Flux --> one device listener
RSocket client C ----/
~~~

Each client holds its own subscription. Cancelling client A's subscription only removes A from the receiving group. The upstream source should close only when neither client B nor C remains subscribed.

## 2. Cancellation from RSocket to Reactor

For request-stream and request-channel, RSocket applies Reactive Streams semantics across the network boundary. The requester sends demand so the responder knows how many items it may emit; when the requester cancels the interaction, RSocket sends a CANCEL signal for that interaction. The responder must propagate cancellation into the publisher handling the request.

In Spring Messaging, a handler can return a Flux:

~~~java
@Controller
public class TelemetryController {

    private final TelemetryService telemetryService;

    public TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.stream")
    public Flux<TelemetryEvent> stream(DeviceQuery query) {
        return telemetryService.watch(query.deviceId());
    }
}
~~~

Spring/RSocket subscribes to the publisher to handle the interaction. When the client cancels the stream or the interaction terminates, cancellation can travel back up into telemetryService.watch's pipeline.

A client can cancel a subscription in application code:

~~~java
Disposable subscription = requester
        .route("telemetry.stream")
        .data(new DeviceQuery("sensor-17"))
        .retrieveFlux(TelemetryEvent.class)
        .subscribe(this::render, this::showError);

// When the user leaves the screen or no longer needs data:
subscription.dispose();
~~~

In regular reactive code, compose the Flux into the component's pipeline instead of subscribing manually. The snippet above is only appropriate when a component truly owns the subscription and stores the Disposable to cancel within its lifecycle.

**Cancelling one stream does not mean closing the entire RSocket connection.** One connection can multiplex many interactions. Cancelling telemetry.stream usually cancels only that interaction; other requests on the same connection can continue.

### 2.1. Cancellation Must Be Supported by the Source

Cancellation is only effective if upstream operators and adapters propagate that signal to the actual work. A publisher might receive cancel while an external callback API keeps running if the adapter fails to remove the listener.

Incorrect example:

~~~java
Flux<DeviceEvent> watch(String deviceId) {
    Sinks.Many<DeviceEvent> sink =
            Sinks.many().multicast().onBackpressureBuffer();

    eventBus.events(deviceId).subscribe(sink::tryEmitNext);
    return sink.asFlux();
}
~~~

Calling subscribe produces a Disposable, yet the code discards that handle and does not link it to the sink's subscription. The client cancels the stream, but the subscription to eventBus keeps running. The adapter must retain the Disposable and dispose of it when the last subscriber leaves, or use using/refCount to manage the lifecycle.

Bind listener registration to the subscription using using, usingWhen, or an appropriate cleanup callback.

## 3. Sharing Sources with share() and refCount()

When multiple subscribers need the same source, Reactor provides ConnectableFlux, share(), and refCount().

### 3.1. share()

share() is shorthand for reference-counted sharing. The upstream source is subscribed to when the first subscriber joins and cancelled when the last subscriber cancels:

~~~java
Flux<DeviceEvent> sharedEvents(String deviceId) {
    return Flux.defer(() -> deviceApi.watch(deviceId))
            .share();
}
~~~

share() is appropriate when:

- Multiple subscribers need the same event stream.
- Old elements do not need to be replayed to late subscribers.
- You want upstream to stop when zero subscribers remain.
- The last subscriber leaves before the source terminates, after which a new group of subscribers can create a fresh upstream subscription.

If the source already completed or errored, the shared publisher is terminal; share() does not turn a finite source into an auto-restarting source. If restarting after termination is needed, define retry/repeat or create a new publisher per application lifecycle.

For external resources, still ensure the publisher returned by deviceApi.watch closes its listener upon cancellation. share() manages subscriptions; it does not automatically know how to close a callback API that ignores cancellation.

### 3.2. publish().refCount()

You can specify the subscriber threshold explicitly:

~~~java
Flux<DeviceEvent> sharedEvents(String deviceId) {
    return Flux.defer(() -> deviceApi.watch(deviceId))
            .publish()
            .refCount(1);
}
~~~

refCount(1) connects upstream when at least one subscriber is present and disconnects when remaining subscribers drop to 0. Use refCount(n) if the source should only start once at least n subscribers are present.

### 3.3. Grace Period When Subscribers Leave

Realtime clients may reconnect quickly during network switches or UI screen transitions. If a source is expensive to reopen, you can wait briefly before closing:

~~~java
Flux<DeviceEvent> sharedEvents(String deviceId) {
    return Flux.defer(() -> deviceApi.watch(deviceId))
            .publish()
            .refCount(1, Duration.ofSeconds(3));
}
~~~

When the last subscriber cancels, Reactor waits up to three seconds before disconnecting upstream. If a new subscriber arrives within that time, disconnection is cancelled. A grace period intentionally retains resources briefly; keep it short and monitor how many sources stay open during the wait window.

### 3.4. Multiple Clients: Only the Last Subscriber Closes the Source

~~~mermaid
flowchart TD
    S["Single device source"] --> F["Flux.share()"]
    F --> A["RSocket client A"]
    F --> B["RSocket client B"]
    F --> C["RSocket client C"]
    A --> X["A cancels subscription"]
    B --> Y["B keeps receiving data"]
    C --> Y
    Y --> Z["Source remains active"]
    B --> Q["Both B and C cancel"]
    C --> Q
    Q --> R["RefCount = 0: cancel upstream"]
    R --> T["Close device source"]
~~~

Do not call close() on the source immediately when just any client leaves. If a source is shared, closing must follow the upstream lifecycle after the last subscriber has departed.

## 4. Distinguishing refCount, autoConnect, and connect()

Multicast operators have different lifecycle behaviors:

| Connection Method | When Does Upstream Open? | When Subscribers Drop to 0 |
|---|---|---|
| share() | First subscriber | Cancels upstream |
| publish().refCount(1) | Reaches at least 1 subscriber | Cancels upstream |
| publish().refCount(n) | Reaches n-subscriber threshold | Cancels when subscribers drop below threshold |
| publish().autoConnect(n) | Reaches n-subscriber threshold | Does not auto-disconnect just because zero subscribers remain |
| publish().connect() | When code calls connect | Application must dispose the connection |

Example autoConnect:

~~~java
Flux<DeviceEvent> feed = deviceApi.watch("sensor-17")
        .publish()
        .autoConnect(1);
~~~

After the first subscriber arrives, the source connects. When all subscribers cancel, autoConnect does not disconnect the source. It suits intentional background producers that live until completion or are managed elsewhere, but not when sources must close once no receivers remain.

With manual connection:

~~~java
ConnectableFlux<DeviceEvent> connectable =
        deviceApi.watch("sensor-17").publish();

Disposable connection = connectable.connect();

// When the component owning the source stops:
connection.dispose();
~~~

connect() returns a Disposable representing the upstream connection. The component calling connect() must retain that handle and dispose of it on shutdown. Never leave the handle in a local variable and lose the ability to close the source.

## 5. Binding Resources to Subscriptions with using()

If each subscription needs to open a synchronous resource such as a listener registration, cursor, or handle, Flux.using guarantees cleanup on complete, error, or subscriber cancellation.

~~~java
Flux<DeviceEvent> watch(String deviceId) {
    return Flux.using(
            () -> deviceApi.openListener(deviceId),
            ListenerHandle::events,
            ListenerHandle::close);
}
~~~

In this example:

- The supplier opens the listener when the subscription starts.
- The function creates a Flux from that listener.
- The cleanup consumer closes the listener when the stream ends or is cancelled.

using creates a resource per subscription. To share one listener across multiple subscribers, place using upstream and share the publisher outside it:

~~~java
Flux<DeviceEvent> sharedWatch(String deviceId) {
    return Flux.defer(() ->
            Flux.using(
                    () -> deviceApi.openListener(deviceId),
                    ListenerHandle::events,
                    ListenerHandle::close))
            .share();
}
~~~

share() creates one shared upstream subscription. Therefore only one ListenerHandle exists for the current group of subscribers; when that group has no subscribers left, cancellation enters using and the listener is closed.

## 6. Asynchronous Cleanup with usingWhen()

Some resources require asynchronous closing: message broker consumers, reactive cursors, sessions to external services, or stream handles whose close method returns Mono<Void>.

Use Flux.usingWhen to declare separate cleanup handlers for complete, error, and cancel:

~~~java
Flux<TelemetryEvent> watch(String deviceId) {
    return Flux.usingWhen(
            telemetryClient.openStream(deviceId),
            StreamHandle::receive,
            StreamHandle::closeAsync,
            (handle, error) -> handle.abortAsync(error),
            StreamHandle::cancelAsync);
}
~~~

Meaning of each parameter:

| Callback | When Does It Run? | Example |
|---|---|---|
| Resource supplier | On subscribe when opening the resource | openStream(deviceId) |
| Resource closure | Creates the publisher reading from the resource | StreamHandle::receive |
| Async complete | Source completes normally | closeAsync() |
| Async error | Source emits an error | abortAsync(error) |
| Async cancel | Subscriber cancels | cancelAsync() |

usingWhen waits for the cleanup publisher to complete before terminating the corresponding downstream signal. This is useful when closing a resource requires async I/O. Design cleanup callbacks to be idempotent and handle resource-closing errors per application policy.

## 7. doFinally and doOnCancel

doFinally runs when a sequence completes, errors, or is cancelled. It receives SignalType to distinguish the cause:

~~~java
Flux<TelemetryEvent> watch(String deviceId) {
    return telemetryService.watch(deviceId)
            .doFinally(signal -> {
                metrics.recordTermination(deviceId, signal);
            });
}
~~~

Common signals:

- SignalType.ON_COMPLETE: source completed normally.
- SignalType.ON_ERROR: source terminated with an error.
- SignalType.CANCEL: subscriber cancelled.

doOnCancel runs only on cancellation:

~~~java
return source
        .doOnCancel(() -> log.info("Subscriber cancelled"))
        .doFinally(signal -> metrics.record(signal));
~~~

Use doFinally for metrics, logging, or simple side effects. If you need resource ownership and guaranteed single-time closing, prefer using or usingWhen. Never use doOnComplete as the sole cleanup because it does not run when subscribers cancel or the source errors.

### 7.1. Placing doFinally Before or After share?

Operator placement determines which signals are observed:

~~~java
Flux<Event> shared = source
        .doFinally(signal -> log.info("Upstream ended: {}", signal))
        .share();
~~~

doFinally placed before share() observes the lifecycle of the shared upstream. It typically runs when upstream completes, errors, or is cancelled by refCount.

~~~java
Flux<Event> shared = source.share()
        .doFinally(signal -> log.info("One subscriber ended: {}", signal));
~~~

doFinally placed after share() runs per downstream subscriber. When one client cancels, that subscriber's callback runs even though upstream still has other subscribers.

If using a callback to remove an entry from a shared-source registry, place the callback at the upstream boundary so it removes only when upstream truly stops, not when an individual client leaves.

## 8. Adapting External Listener APIs

Many libraries provide callback-registration APIs returning a handle to unregister. Convert such APIs into a publisher with cleanup:

~~~java
Flux<DeviceEvent> watch(String deviceId) {
    return Flux.using(
            () -> eventApi.register(deviceId),
            ListenerRegistration::events,
            ListenerRegistration::close);
}
~~~

ListenerRegistration represents a specific registration and exposes a close() method to unregister the listener. Each subscriber opens a registration; complete, error, or cancel all close that registration.

If multiple clients should share the same registration:

~~~java
Flux<DeviceEvent> sharedWatch(String deviceId) {
    return Flux.defer(() ->
            Flux.using(
                    () -> eventApi.register(deviceId),
                    ListenerRegistration::events,
                    ListenerRegistration::close))
            .share();
}
~~~

Do not simply call eventApi.register(...) when constructing a service bean. If a registration is opened at application startup without being tied to subscribers, it can live for the entire process lifetime even when no clients want the data.

## 9. Avoiding Forgotten Subscriptions

A common bug is calling subscribe() inside a service or handler and discarding the Disposable:

~~~java
// Do not do this: subscription is detached from the request lifecycle
public Flux<DeviceEvent> watch(String deviceId) {
    eventApi.events(deviceId)
            .subscribe(this::storeEvent);

    return Flux.never();
}
~~~

The snippet above creates an independent subscription. When the RSocket client cancels Flux.never(), the inner subscription continues receiving events. The framework cannot cancel a subscription that the service created manually and did not return.

Return the publisher to the caller:

~~~java
public Flux<DeviceEvent> watch(String deviceId) {
    return eventApi.events(deviceId)
            .doOnNext(this::storeEvent);
}
~~~

Then the subscription is managed by Spring/RSocket and cancellation can propagate back to the source.

### 9.1. When Is subscribe() Valid?

Some subscriptions do not belong to a specific request, such as a background consumer reading events to update projections. In that case, a component must own the subscription lifecycle:

~~~java
@Component
public class ProjectionWorker {

    private final Disposable.Composite subscriptions =
            Disposables.composite();

    private final EventSource eventSource;
    private final ProjectionService projectionService;

    public ProjectionWorker(
            EventSource eventSource,
            ProjectionService projectionService) {
        this.eventSource = eventSource;
        this.projectionService = projectionService;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void start() {
        Disposable subscription = eventSource.events()
                .concatMap(projectionService::apply)
                .subscribe(
                        ignored -> { },
                        error -> log.error("Projection worker stopped", error));

        subscriptions.add(subscription);
    }

    @PreDestroy
    public void stop() {
        subscriptions.dispose();
    }
}
~~~

Here the subscription is an intentional background worker living for the application's lifecycle. Disposable.Composite holds the handles and disposes all of them when the Spring context stops. In production, add retry strategies, error monitoring, and handling for unexpected worker termination.

### 9.2. Never Lose a Disposable

When calling subscribe(...), retain the Disposable if the component needs cancellation capability. For request-scoped reactive pipelines, do not subscribe manually. If multiple background subscriptions are needed, manage them with Disposable.Composite or an equivalent lifecycle component.

Do not store Disposables in static fields or maps without cleanup. A subscription registry itself can become a leak source if entries are not removed when components stop.

## 10. Sharing Sources by Key and Cleaning Up Registries

A service might share telemetry by deviceId. If storing shared publishers in a map, clean up the map entry when upstream completes or disconnects. Never delete the entry in a downstream subscriber's doFinally, because one client leaving does not mean the shared source stopped.

Simple example:

~~~java
@Component
public class SharedDeviceFeeds {

    private final ConcurrentMap<String, Flux<DeviceEvent>> feeds =
            new ConcurrentHashMap<>();

    private final EventApi eventApi;

    public SharedDeviceFeeds(EventApi eventApi) {
        this.eventApi = eventApi;
    }

    public Flux<DeviceEvent> watch(String deviceId) {
        return Flux.defer(() ->
                feeds.computeIfAbsent(deviceId, this::createSharedFeed));
    }

    private Flux<DeviceEvent> createSharedFeed(String deviceId) {
        AtomicReference<Flux<DeviceEvent>> entryRef =
                new AtomicReference<>();

        Flux<DeviceEvent> shared = Flux.defer(() ->
                Flux.using(
                        () -> eventApi.register(deviceId),
                        ListenerRegistration::events,
                        ListenerRegistration::close))
                .doFinally(signal -> {
                    Flux<DeviceEvent> entry = entryRef.get();
                    if (entry != null) {
                        feeds.remove(deviceId, entry);
                    }
                })
                .share();

        entryRef.set(shared);
        return shared;
    }
}
~~~

Here:

- computeIfAbsent returns the same shared publisher for clients sharing the same device ID.
- Flux.defer creates or retrieves the entry only when a subscriber actually subscribes; if a caller obtains the Flux without subscribing, the registry does not hold an unused entry.
- Flux.defer defers opening the registration until the first subscriber arrives.
- using binds the registration to the upstream subscription.
- share retains one registration for the current group of subscribers.
- doFinally sits before share, so it runs only when upstream completes, errors, or is cancelled because refCount dropped to 0.
- The registry removes the exact publisher instance when upstream stops so future requests can create a new source without accidentally deleting a concurrently created entry.

This example assumes ListenerRegistration.close() is synchronous and safe to call once; import AtomicReference and the relevant collection types. When upstream completes, errors, or cancels after the subscriber group leaves, the entry is removed; a new subscription creates a fresh publisher and registration. If cleanup is asynchronous, use usingWhen. For complex registries with frequent concurrent creations/cancellations, wrap entries in a lifecycle-managed holder with identity and conditional removal.

## 11. Operators That Do Not Close Sources as Expected

Some operators can keep sources or data alive longer than subscriber lifecycles:

| Operator / Usage | Behavior to Note |
|---|---|
| autoConnect() | Once threshold is reached, does not auto-disconnect when subscribers drop to 0 |
| cache() | Retains and replays cached items; not a policy to stop producers when no receivers remain |
| replay() | Can retain a buffer to replay to late subscribers; needs explicit bounds and lifecycle |
| subscribe() without keeping Disposable | Creates a subscription detached from the caller that is hard to cancel |
| Unbounded onBackpressureBuffer() | Can accumulate data when downstream is slow |
| Sinks.Many used as an event bus | External producers can still keep emitting with zero subscribers |

cache() is suitable when memoizing finite results or replaying data under an explicit policy. It is not the default choice for unbounded telemetry that must stop when the last subscriber leaves. If replay is required, set item count or TTL limits and manage the upstream source separately.

Sinks.Many is only an emission point. It does not open or close external producers itself. If a sink is wired to a message broker subscription, the component owning the sink must also hold and dispose of that subscription.

## 12. Backpressure and Cleanup Solve Different Problems

Backpressure limits how much data a producer emits based on subscriber demand. Cancellation ends a subscription and asks upstream to stop work. Cleanup releases opened resources.

| Mechanism | Question Answered |
|---|---|
| Backpressure | How many elements can the subscriber currently receive? |
| Cancellation | Does the subscriber still want to continue receiving data? |
| Resource cleanup | Which listener, cursor, or socket must close when the subscription ends? |
| refCount/share | Are there any subscribers still needing the shared upstream source? |

A stream can apply backpressure properly yet still leak listeners if the adapter fails to unregister callbacks on cancel. Conversely, a source can close properly yet still build oversized buffers when downstream is slow. Both flow control and lifecycle must be designed.

## 13. Testing Cleanup When Subscribers Leave

Tests should verify that resources close in all three cases: complete, error, and cancel.

### 13.1. Testing using on Cancel

~~~java
class TestHandle {
    private final AtomicBoolean closed;

    TestHandle(AtomicBoolean closed) {
        this.closed = closed;
    }

    Flux<Long> events() {
        return Flux.interval(Duration.ofMillis(50));
    }

    void close() {
        closed.set(true);
    }
}

@Test
void closesResourceWhenSubscriberCancels() {
    AtomicBoolean closed = new AtomicBoolean();

    Flux<Long> stream = Flux.using(
            () -> new TestHandle(closed),
            TestHandle::events,
            TestHandle::close);

    StepVerifier.create(stream)
            .expectNextCount(1)
            .thenCancel()
            .verify();

    assertThat(closed).isTrue();
}
~~~

thenCancel() cancels the subscription after receiving one element. The cleanup consumer must be invoked even though the source has not completed.

### 13.2. Testing a Shared Source with Multiple Subscribers

~~~java
@Test
void closesSharedSourceOnlyAfterLastSubscriberCancels() {
    AtomicInteger closed = new AtomicInteger();

    Flux<Long> shared = Flux.<Long>never()
            .doFinally(signal -> closed.incrementAndGet())
            .share();

    Disposable first = shared.subscribe();
    Disposable second = shared.subscribe();

    first.dispose();
    assertThat(closed).hasValue(0);

    second.dispose();
    assertThat(closed).hasValue(1);
}
~~~

When the first subscriber cancels, the second subscriber still needs the source, so upstream does not close yet. When the last subscriber cancels, upstream receives cancel and doFinally runs once.

### 13.3. Required Test Matrix

| Scenario | Outcome to Verify |
|---|---|
| Subscriber receives all data and source completes | Resource is closed |
| Source emits error | Resource is closed and error propagates properly |
| Client cancels request-stream | Cancellation reaches upstream and resource is closed |
| Two clients subscribe concurrently | Only one source opens if using share/refCount |
| One of two clients cancels | Source stays active for the remaining client |
| Last client cancels | Upstream is cancelled and source is closed |
| Subscriber returns within grace period | Source is not closed yet while refCount grace period is active |
| Spring context stops | Background subscriptions and component-owned resources are disposed |
| Listener adapter receives cancel | Callback is unregistered, no further events pushed to sink |
| Source recreated after cleanup | Closed handle is never reused |

## 14. Common Mistakes

### Calling subscribe() Inside @MessageMapping

The handler returns one publisher while manually subscribing to another. Client cancellation only affects the framework-managed publisher; the manually created subscription can keep running. Return the Flux directly.

### Closing the Source When One Client Leaves

If the source is shared, one subscriber leaving does not mean other subscribers left. Use refCount or share to close upstream when the subscriber count reaches 0.

### Using autoConnect for Sources That Should Auto-Stop

autoConnect does not watch for subscriber count dropping to 0 to disconnect. Choose refCount or manage the Disposable from connect().

### Cleaning Up Only on Complete

Clients frequently cancel streams before the source completes. Cleanup must run on cancel and error as well. Use using/usingWhen or doFinally appropriately.

### Registering Listeners When Creating Service Beans

Listeners open before any subscriber exists and can live for the entire application lifecycle. Use defer and resource operators to open per subscription.

### Caching an Unbounded Flux

Cache/replay can retain data and subscriptions longer than intended. Bound buffers/TTL or choose share/refCount for realtime streams that do not need replay.

### Forgetting Background Subscription Cleanup

Background subscriptions are valid when intentional, but you must retain the Disposable and dispose of it when the component or application stops.

### Assuming Stream Cancellation Closes the Whole RSocket Connection

Cancellation usually applies to a single interaction. The connection can continue serving other requests.

## 15. Implementation Checklist

Before releasing a realtime data stream, confirm:

1. Sources open on subscription, not prematurely outside the lifecycle.
2. Each subscription owns its own resource or joins a reference-counted shared source.
3. Cancellation from RSocket propagates to the upstream publisher.
4. Callback/listener adapters unregister on cancel, error, or complete.
5. share()/refCount() is used when the source should only exist while subscribers are present.
6. autoConnect() is not used if the requirement is to stop automatically when subscribers drop to 0.
7. Synchronous resources use using; async cleanup uses usingWhen.
8. doFinally is used to observe lifecycle and does not replace resource ownership.
9. subscribe() is never called in handlers/services without owning and managing the Disposable.
10. Background subscriptions are held in Disposable.Composite or a lifecycle manager.
11. Keyed registries remove entries when upstream stops, not when an individual subscriber leaves.
12. Buffers/backpressure are bounded and matched to downstream speed.
13. Complete, error, cancel, and multi-subscriber scenarios are tested.
14. Cancelling one request-stream does not accidentally close other interactions on the same RSocket connection.

## 16. Summary

A realtime data stream should only keep an upstream source open while subscribers still need data, unless the producer is explicitly designed to run in the background. RSocket propagates request-stream cancellation to the responder; Spring handlers should return a Flux so the framework manages subscriptions. For shared sources, share() or refCount() closes upstream when the last subscriber leaves. For per-subscription resources, using and usingWhen guarantee cleanup on complete, error, or cancel.

Avoid calling subscribe() and discarding the Disposable. If a background subscription is genuinely needed, have a component own the handle and dispose of it on shutdown. Distinguish upstream cleanup from individual subscriber termination, especially when sharing sources per device or tenant. Testing cancellation alongside multiple subscribers catches forgotten listeners, cursors, and producers before they become resource leaks in production.

## References

- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference — Using Resources and Finally](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Project Reactor Reference — Broadcasting with ConnectableFlux](https://projectreactor.io/docs/core/release/reference/advancedFeatures/advanced-broadcast-multiple-subscribers-connectableflux.html)
- [Reactor Flux API — share, refCount, doFinally and usingWhen](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
