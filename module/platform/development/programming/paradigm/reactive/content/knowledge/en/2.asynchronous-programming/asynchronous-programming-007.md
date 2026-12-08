# Asynchronous Programming

## Push, Pull, and Push–Pull Coordination in Data Exchange

When two components exchange data, a key question arises: which side decides when the next element moves? With pull, the receiver actively requests data when ready. With push, the producer notifies the receiver as soon as new data arrives. Each approach has distinct trade-offs in control, latency, and resource utilization.

In Java applications, reading via an **Iterator** loop or consuming a **Stream** typically reflects pull. Callbacks and listeners typically reflect push. Reactive Streams combines both ideas: the Subscriber sends demand via **request(n)**, while the Publisher delivers elements via **onNext** signals when it can satisfy that demand. This forms the foundation of backpressure in Project Reactor and compatible libraries.

### 1. Pull: The Receiver Actively Fetches Data

With pull, the consumer controls the reading pace. It requests or fetches the next element once it finishes handling the previous one. The data source does not need to stream continuously into an unready consumer.

Simple example using **Iterator**:

~~~java
import java.util.Iterator;

Iterator<OrderEvent> iterator = eventRepository.findEvents().iterator();

while (iterator.hasNext()) {
    OrderEvent event = iterator.next();
    process(event);
}
~~~

The loop calls **hasNext()** and **next()** to fetch data on demand. If **process** runs sequentially, the next item is fetched only after the current item finishes processing. The consumer controls the read rate and can exit the loop when no more data is needed.

Java Stream is also typically consumed in a pull fashion:

~~~java
import java.util.stream.Stream;

try (Stream<OrderEvent> events = eventRepository.streamEvents()) {
    events
        .filter(OrderEvent::isRelevant)
        .map(this::toNotification)
        .forEach(this::sendNotification);
}
~~~

Intermediate Stream operations are normally evaluated lazily; a terminal operation such as **forEach** initiates traversal of the source. As the consumer demands the next item, the pipeline pulls data from the source and applies transformations. **Stream** is a synchronous pull-based data-processing API; it does not natively provide an asynchronous signaling protocol or backpressure between independent components.

Pull works well when the consumer needs to control read rate, process in batches, or query a source page by page. It is also convenient when the source exposes a cursor, iterator, or polling API. However, if data arrives sporadically over time, the consumer may have to wait or poll repeatedly. When multiple independent sources update concurrently, managing poll loops and merging data manually can become complex.

### 2. Push: The Producer Notifies When Data Arrives

With push, the producer decides when to emit signals. The consumer registers a callback or listener; when an event occurs, the producer invokes the corresponding callback. The consumer does not need to keep asking the source whether new data is available.

Example of an order event source:

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

interface OrderEventListener {
    void onEvent(OrderEvent event);
}

final class OrderEventBus {
    private final List<OrderEventListener> listeners =
        new CopyOnWriteArrayList<>();

    AutoCloseable register(OrderEventListener listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }

    void publish(OrderEvent event) {
        for (OrderEventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
~~~

When an order state changes, the producer calls **publish**; every registered listener receives the event via **onEvent**. This pattern fits UIs requiring immediate updates, callbacks from I/O libraries, or event notification systems.

Push avoids continuous polling and can reduce latency between event occurrence and consumer awareness. However, if the producer emits faster than the consumer processes, callbacks can slow down the publishing thread itself or data can pile up in intermediate queues. The example above calls listeners synchronously, so one slow listener delays the **publish** call. If callbacks are offloaded to an executor or queue, the system must define queue bounds, full-queue policies, and error handling.

A plain listener normally has no standard way to say it only wants 10 more events. The producer can keep emitting even while the consumer is overloaded. Therefore, pure push requires an explicit throttling or overflow policy whenever emission and processing rates diverge significantly.

### 3. Comparing Pull and Push

| Aspect | Pull | Push |
| --- | --- | --- |
| Who sets the exchange pace? | Consumer requests items when ready | Producer emits when data is available |
| Common consumption styles | Iterator, cursor, paginated queries | Callback, listener, notification |
| When source has no data | Consumer may wait or poll again | Consumer normally waits for signals |
| When consumer is slow | Can reduce or stop further requests | Needs queues, buffers, or throttling |
| Concerns to manage | Read loop, timeouts, pagination | Registration, unregistration, emission rate, queues |

Neither mechanism is universally superior. Pull gives explicit control to the consumer; push fits events occurring unpredictably. Real systems often combine both depending on data-source capabilities and business requirements.

### 4. Reactive Streams: Pull-Style Demand, Push-Style Delivery

Reactive Streams defines an asynchronous protocol consisting of **Publisher**, **Subscriber**, and **Subscription**. The Subscriber registers with the Publisher. The Publisher calls **onSubscribe(subscription)** to supply a Subscription; the Subscriber then calls **request(n)** to declare how many items it wants to receive. When data is available and demand remains, the Publisher delivers items via **onNext(value)**.

Abbreviated sequence:

~~~text
Subscriber                    Publisher
    |                             |
    |--------- subscribe() ------>|
    |<----- onSubscribe(sub) -----|
    |                             |
    |--------- request(2) ------->|
    |<--------- onNext(A) --------|
    |<--------- onNext(B) --------|
    |                             |
    |--------- request(1) ------->|
    |<--------- onNext(C) --------|
    |                             |
    |<------- onComplete() -------|
~~~

In the diagram, the Subscriber requests two initial items and then requests one more. The Publisher delivers data via push signals, strictly within the demand declared by the Subscriber. Upon normal completion, the Publisher sends **onComplete**; on failure, it sends **onError**. The Subscriber can call **cancel()** to unsubscribe and stop requesting further items.

**request(n)** is a demand notification, not a synchronous call like **next()** to fetch one item immediately at the call site. The Publisher may emit items asynchronously afterward, provided it respects cumulative demand. Positive requests accumulate; **Long.MAX_VALUE** indicates unbounded demand. Invalid requests, such as negative or zero counts, trigger an error signal per the contract.

Hence, Reactive Streams is neither pure pull nor pure push. The Subscriber uses pull semantics to advertise capacity; the Publisher uses push semantics to deliver data when ready. This coordination is often called a push–pull model or demand-controlled push.

### 5. Backpressure Harmonizes Speed Between Both Sides

Suppose a source emits 15,000 events per second while a consumer processes only 3,000 events per second. If the producer pushes continuously into an unbounded queue, the queue grows steadily, consumes memory, and can crash the application.

Backpressure lets the consumer cap how much data it is willing to accept. In Reactive Streams, the foundational mechanism is **Subscription.request(n)**. The Publisher honors the requested demand rather than pushing unbounded items to the subscriber. Once the consumer finishes work and has room for more, it requests additional data.

Backpressure can only regulate sources and components that participate in or can be adapted to the demand protocol. A hardware device, library callback, or external system may keep emitting even after a consumer asks it to stop. In such cases, the adapter must choose a concrete policy:

- **Buffer:** temporarily store a bounded number of items to absorb short-term rate mismatches.
- **Drop:** discard incoming or selected items under overload if business rules tolerate data loss.
- **Latest:** retain only the most recent value when intermediate values are no longer important.
- **Error:** signal an error when limits are exceeded so the system handles overload explicitly.

The policy must match data semantics. For payment events or order state transitions, dropping events can corrupt business logic. For continuously updated temperature readings, keeping the latest value can be more useful than processing stale samples. Buffers also need bounds and overflow rules; an unbounded queue only postpones running out of memory.

### 6. Combining Pull and Push in Project Reactor

Project Reactor models multi-item streams with **Flux<T>** and zero-or-one results with **Mono<T>**. Both implement **Publisher**, enabling them to participate in the Reactive Streams protocol.

A synchronous source can be turned into a **Flux**:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events =
    Flux.fromIterable(eventRepository.findEvents());

events
    .filter(OrderEvent::isRelevant)
    .map(this::toNotification)
    .subscribe(this::sendNotification);
~~~

**Flux.fromIterable** adapts an Iterable into a Publisher. When subscribed to with demand, the publisher iterates the source to emit elements. The initial source is read via pull, while downstream data flows via reactive signals. This brings familiar data sources into pipelines composable with other publishers.

For consumers needing fine-grained request control, Reactor offers **BaseSubscriber**:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = orderEventSource.events();

events.subscribe(new BaseSubscriber<OrderEvent>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(OrderEvent event) {
        process(event);
        request(1);
    }
});
~~~

The Subscriber in this example requests one element initially. After **process** finishes handling the current item, it requests one more. This demonstrates one-at-a-time demand. In production code, **process** must finish synchronous work before requesting the next item; if processing involves asynchronous I/O, express that operation as a Mono or Flux and use concurrency-bounded composition operators rather than blocking inside callbacks.

To request in batches, use **limitRate** to tune how Reactor forwards demand from downstream to upstream:

~~~java
import reactor.core.scheduler.Schedulers;

events
    .limitRate(64)
    .publishOn(Schedulers.parallel())
    .map(this::toNotification)
    .subscribe(this::sendNotification);
~~~

**limitRate(64)** splits upstream demand into bounded batches, controlling how many elements are requested ahead. **publishOn** shifts downstream steps onto the selected scheduler. Switching schedulers does not replace backpressure: if downstream lags, demand must still be managed and any buffers must stay bounded.

### 7. Bridging External Push Sources into a Publisher

Callback sources typically emit data via push. To bring one into Reactor, build an adapter that registers a listener, turns each callback into an item, and removes the listener when the subscription ends. **Flux.create** can connect callbacks to a **FluxSink**:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.FluxSink;

Flux<OrderEvent> eventFlux =
    Flux.create(sink -> {
        AutoCloseable registration =
            externalOrderBus.register(sink::next);

        sink.onDispose(() -> {
            try {
                registration.close();
            } catch (Exception error) {
                // Log or handle registration close failure per application policy.
            }
        });
    }, FluxSink.OverflowStrategy.LATEST);
~~~

This is a skeleton example: **externalOrderBus.register** represents the external system's callback registration API. When the callback emits an event, **sink.next** emits it into the Flux. When the subscription is cancelled or terminates, **onDispose** closes the registration to release resources.

Callback sources do not inherently obey demand. Therefore, the adapter must decide how to handle events arriving faster than downstream consumption. **OverflowStrategy.LATEST** fits when only the newest value matters; if every event is critical, use a bounded buffer strategy or an acknowledgment/replay mechanism from the source. With multiple concurrent producer threads, choose the appropriate Flux factory and ensure callback thread safety.

### 8. Combining Pull Snapshots with Push Updates

A common application pattern fetches current state from an API and then listens for change events. For instance, an order screen calls REST for a current snapshot, then opens a WebSocket for updates. The snapshot is a pull operation; live events are push.

This pattern presents an ordering issue. If state changes after the snapshot is produced but before WebSocket subscription succeeds, the application can miss that update. If an event arrives before the snapshot yet is applied afterward, stale snapshot data can overwrite newer state.

To coordinate safely, the data source should supply sequence numbers, versions, or offsets. A common procedure is:

1. Read the snapshot along with its version at capture time.
2. Subscribe to or replay the event stream starting from that version/offset.
3. Ignore events whose version is already applied and process newer events in order.
4. If a version gap is detected, request a catch-up read or fetch a fresh snapshot.

If the system supports subscribing first and then fetching the snapshot, define how events arriving while the snapshot loads are buffered and merged so they are not applied out of order. Merely combining a **Mono<Snapshot>** with a **Flux<Event>** does not automatically guarantee consistency; the protocol between the two sources must define the synchronization point.

### 9. Choosing an Exchange Model Based on Requirements

When designing a data flow, determine who can control speed, whether the source supports demand, and whether data loss is acceptable. Pull usually fits paginated queries, cursors, and batch processing. Push usually fits instant notifications and irregularly occurring events. Reactive Streams is useful when asynchronous delivery is needed while letting consumers declare demand to bound in-flight data.

In the Java ecosystem, models can be combined: read data via a pull API, turn it into a **Flux**, receive push callbacks through an adapter, and use Reactor operators to merge and transform streams. Explicitly manage buffers, demand, ordering, errors, and subscription lifecycles. Those decisions allow pipelines to react promptly to new data while respecting resource limits when producer and consumer speeds are unbalanced.
