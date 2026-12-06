# Distributing Real-Time Data to Multiple Consumers at Different Speeds

In a real-time system, the same data stream may be sent to multiple recipients: an operations dashboard, a customer screen, an alerting engine, and an analytics service. These recipients do not process data at the same speed. The dashboard may update immediately, the analytics service may process in batches, while a browser running on a low-end device may consume data much more slowly.

If all recipients share a single unbounded queue, a slow consumer can cause memory to grow continuously. If a multicast mechanism is used where the slowest consumer dictates the shared pace, fast consumers are degraded as well. This project builds an event distributor using Spring Boot and RSocket where each subscription has its own bounded queue.

Project policy:

- Each recipient has an RSocket request-stream and an independent queue.
- Fast consumers continue receiving events without waiting for slow consumers.
- When a consumer's private queue fills up, the system terminates that stream with a `SlowConsumerException` and releases the subscription.
- Events carry sequence numbers so clients can detect missed data ranges.
- If business requirements forbid losing events, clients must read again from an event store or durable broker using a cursor; RAM queues do not replace durable storage.

## 1. Objectives and Target Outcomes

After this lab, you will have a service distributing telemetry events to multiple RSocket clients operating at different processing speeds. You will:

1. Create events with sequence numbers and timestamps.
2. Register multiple independent subscribers over an RSocket route.
3. Create a dedicated bounded queue for each subscriber.
4. Detect queue overflow and disconnect only the slow consumer.
5. Verify fast consumers continue receiving events normally.
6. Test cancellation and subscription cleanup.
7. Monitor queue overflows, subscriber count, and distribution rate.
8. Determine how to replay events for consumers requiring data completeness.

Completion criterion: when a slow subscriber exceeds its private queue capacity, that subscriber receives an error and is removed from the hub; fast subscribers still receive all events emitted during the test.

## 2. Overall Architecture

The application has a producer emitting telemetry events and a `FanoutHub` managing subscribers. Each time a client calls the `telemetry.subscribe` route, the hub creates a new unicast channel. When the producer emits an event, the hub forwards that event to every channel.

~~~mermaid
flowchart TD
    P[Telemetry producer]
    H[FanoutHub]
    Q1[Fast client queue]
    Q2[Slow client queue]
    Q3[Analytics client queue]
    C1[Fast dashboard]
    C2[Slow browser]
    C3[Analytics consumer]
    P --> H
    H --> Q1 --> C1
    H --> Q2 --> C2
    H --> Q3 --> C3
    Q2 -. Queue full .-> X[Disconnect slow subscriber only]
    H -. Metrics .-> M[Micrometer]
~~~

Do not use a single multicast `Flux` with semantics that let a slow subscriber dictate the pace of the entire group. `FanoutHub` creates an independent queue per subscription. This is the core mechanism that isolates consumers.

Each queue has a capacity measured by event count. If event sizes vary widely, add byte limits or payload size limits to control overall memory usage.

## 3. Distribution Policies and Trade-offs

No single policy fits every event type. This project chooses to disconnect slow consumers upon queue overflow, but you should understand the alternatives:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Dedicated bounded queue, disconnect on overflow | Slow consumer is disconnected; others continue | Clients can reconnect and fetch a snapshot or replay |
| Drop new events | Drops events that cannot be received in time | Non-critical telemetry or aggregatable data |
| Latest/coalesce | Keeps only the newest state | Dashboards needing only the current snapshot |
| Pause producer | Pauses upstream when a consumer is slow | Producer supports pause/resume and can be throttled |
| Durable log + cursor | Consumer reads events after its last sequence | Audits, payments, or data requiring completeness |

Do not use drop or latest policies for payment commands, audit logs, or inventory updates if business rules require zero event loss. For those streams, write events to a durable broker/log and let each consumer read via its own cursor.

## 4. Project Structure

A suggested package layout:

~~~text
src/main/java/com/example/realtime/
  event/
    TelemetryEvent.java
    SlowConsumerException.java
    SubscriberLimitException.java
  fanout/
    SubscriberChannel.java
    FanoutHub.java
  rsocket/
    TelemetryRSocketController.java
  producer/
    TelemetryProducer.java
  client/
    FastTelemetryClient.java
    SlowTelemetryClient.java
src/test/java/com/example/realtime/
  fanout/
    FanoutHubTest.java
    FanoutIsolationTest.java
~~~

Package and class names can be adapted to your application. The following sections cover the core code and integration order.

## 5. Initializing the Spring Boot Application

Create a Spring Boot application with RSocket server and Actuator/Micrometer for observability. Example Gradle dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rsocket")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
~~~

To run RSocket over TCP in a server-to-server environment, configure:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

If clients are browsers, you can expose a WebSocket transport on a dedicated endpoint and protect it with TLS and appropriate authentication. This lab focuses on distribution and subscriber isolation; transport choice does not alter `FanoutHub` queue policies.

## 6. Defining Events and Slow Consumer Errors

Each event carries a monotonically increasing sequence. Clients use the sequence to detect gaps after reconnecting:

~~~java
package com.example.realtime.event;

import java.time.Instant;

public record TelemetryEvent(
    long sequence,
    Instant occurredAt,
    String source,
    String metric,
    double value
) {
}
~~~

When a subscriber's queue fills up, the server terminates only that stream with an error:

~~~java
package com.example.realtime.event;

public class SlowConsumerException extends RuntimeException {

    public static final String CODE = "SLOW_CONSUMER";

    public SlowConsumerException(
        String subscriptionId,
        int capacity,
        int discardedEvents
    ) {
        super(CODE + ": subscriber " + subscriptionId
            + " exceeded queue capacity " + capacity
            + "; discarded pending events=" + discardedEvents);
    }
}
~~~

In production systems, do not include sensitive information in error messages. Use a stable error code like `SLOW_CONSUMER` so the client can decide to reconnect or switch to fetching a snapshot.

The hub must also cap the total number of subscriptions so the combined queue budget cannot grow unboundedly with client count:

~~~java
package com.example.realtime.event;

public class SubscriberLimitException extends RuntimeException {

    public static final String CODE = "SUBSCRIBER_LIMIT";

    public SubscriberLimitException(int maximum) {
        super(CODE + ": maximum active subscriptions is " + maximum);
    }
}
~~~

## 7. Creating a Dedicated Channel per Subscriber

`SubscriberChannel` wraps a unicast sink. Unicast ensures one channel serves only one subscriber. The queue is backed by `ArrayBlockingQueue` to bound the number of pending events.

~~~java
package com.example.realtime.fanout;

import java.util.concurrent.ArrayBlockingQueue;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

import com.example.realtime.event.SlowConsumerException;
import com.example.realtime.event.TelemetryEvent;

final class SubscriberChannel {

    private final String id;
    private final int capacity;
    private final Object emissionLock = new Object();
    private final ArrayBlockingQueue<TelemetryEvent> queue;
    private final Sinks.Many<TelemetryEvent> sink;
    private boolean closed;

    SubscriberChannel(String id, int capacity) {
        this.id = id;
        this.capacity = capacity;
        this.queue = new ArrayBlockingQueue<>(capacity);
        this.sink = Sinks.many()
            .unicast()
            .onBackpressureBuffer(queue);
    }

    String id() {
        return id;
    }

    Flux<TelemetryEvent> flux() {
        return sink.asFlux();
    }

    Sinks.EmitResult emit(TelemetryEvent event) {
        synchronized (emissionLock) {
            if (closed) {
                return Sinks.EmitResult.FAIL_TERMINATED;
            }

            Sinks.EmitResult result = sink.tryEmitNext(event);
            if (result == Sinks.EmitResult.OK) {
                return result;
            }

            closed = true;
            if (result == Sinks.EmitResult.FAIL_OVERFLOW) {
                int discardedEvents = queue.size();
                queue.clear();
                Sinks.EmitResult terminal = sink.tryEmitError(
                    new SlowConsumerException(
                        id,
                        capacity,
                        discardedEvents
                    )
                );
                if (terminal.isFailure()) {
                    // Record metric/log: terminal signal was not accepted.
                }
            } else {
                // FAIL_CANCELLED/FAIL_TERMINATED: channel is no longer active.
                // FAIL_NON_SERIALIZED is unexpected because all emissions are locked.
            }
            return result;
        }
    }

    void complete() {
        synchronized (emissionLock) {
            if (!closed) {
                closed = true;
                sink.tryEmitComplete();
            }
        }
    }
}
~~~

The `emissionLock` serializes `emit` and `complete` operations on the same channel. If multiple producer threads exist, never emit concurrently into a single sink while ignoring `FAIL_NON_SERIALIZED`.

When `tryEmitNext` returns `FAIL_OVERFLOW`, the current event is not enqueued. The channel clears pending events and emits `SlowConsumerException` so the terminal signal does not wait behind a consumer that stopped requesting. This is an immediate-disconnect policy: queued events are discarded too and counted approximately in the error message. Clients must use sequence/cursor tracking to detect and recover missing data ranges. `FanoutHub` removes this channel from receiving further events.

## 8. Building FanoutHub

The hub manages active subscribers. Each subscription creates a new channel; on each publish, the hub emits the event to every channel and removes only channels that fail:

~~~java
package com.example.realtime.fanout;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import java.time.Instant;
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

import com.example.realtime.event.TelemetryEvent;
import com.example.realtime.event.SubscriberLimitException;

public class FanoutHub {

    private final int queueCapacity;
    private final int maxSubscribers;
    private final Semaphore subscriberSlots;
    private final ConcurrentMap<String, SubscriberChannel> subscribers =
        new ConcurrentHashMap<>();
    private final AtomicLong sequence = new AtomicLong();
    private final Consumer<String> overflowReporter;

    public FanoutHub(
        int queueCapacity,
        int maxSubscribers,
        Consumer<String> overflowReporter
    ) {
        if (queueCapacity < 1) {
            throw new IllegalArgumentException("queueCapacity must be positive");
        }
        if (maxSubscribers < 1) {
            throw new IllegalArgumentException("maxSubscribers must be positive");
        }
        this.queueCapacity = queueCapacity;
        this.maxSubscribers = maxSubscribers;
        this.subscriberSlots = new Semaphore(maxSubscribers);
        this.overflowReporter = overflowReporter;
    }

    public Flux<TelemetryEvent> subscribe() {
        return Flux.defer(() -> {
            if (!subscriberSlots.tryAcquire()) {
                return Flux.error(
                    new SubscriberLimitException(maxSubscribers)
                );
            }

            String id = UUID.randomUUID().toString();
            SubscriberChannel channel =
                new SubscriberChannel(id, queueCapacity);
            subscribers.put(id, channel);

            return channel.flux()
                .doFinally(signal -> {
                    subscribers.remove(id, channel);
                    channel.complete();
                    subscriberSlots.release();
                });
        });
    }

    public TelemetryEvent publish(
        String source,
        String metric,
        double value
    ) {
        TelemetryEvent event = new TelemetryEvent(
            sequence.incrementAndGet(),
            Instant.now(),
            source,
            metric,
            value
        );

        subscribers.forEach((id, channel) -> {
            Sinks.EmitResult result = channel.emit(event);
            if (result != Sinks.EmitResult.OK) {
                subscribers.remove(id, channel);
                if (result == Sinks.EmitResult.FAIL_OVERFLOW) {
                    overflowReporter.accept(id);
                }
            }
        });

        return event;
    }

    public int subscriberCount() {
        return subscribers.size();
    }
}
~~~

`Flux.defer` creates a channel when an actual subscription occurs. Each subscription to the route receives its own ID and queue. `doFinally` executes on complete, error, or cancel, ensuring the channel is removed from the map when the client disconnects.

Removal uses `remove(id, channel)` to avoid accidentally removing a newer channel if cleanup runs late. IDs are randomly generated in this example, so collisions do not occur in practice.

## 9. Exposing the Stream Over RSocket

The controller returns the `Flux` from the hub. RSocket forwards request-stream demand and cancellation to the corresponding subscription:

~~~java
package com.example.realtime.rsocket;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

import com.example.realtime.event.TelemetryEvent;
import com.example.realtime.fanout.FanoutHub;

@Controller
public class TelemetryRSocketController {

    private final FanoutHub hub;

    public TelemetryRSocketController(FanoutHub hub) {
        this.hub = hub;
    }

    @MessageMapping("telemetry.subscribe")
    public Flux<TelemetryEvent> subscribe() {
        return hub.subscribe();
    }
}
~~~

Each request-stream creates an independent subscription. Do not call `subscribe()` inside the handler; return the `Publisher` so the framework manages demand, cancellation, and interaction errors.

## 10. Creating a Telemetry Producer

For the demo, create a periodic producer. This subscription belongs to the bean lifecycle, so keep the `Disposable` and dispose it on shutdown:

~~~java
package com.example.realtime.producer;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

import org.springframework.stereotype.Component;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

import com.example.realtime.fanout.FanoutHub;

@Component
public class TelemetryProducer {

    private final FanoutHub hub;
    private Disposable generator;

    public TelemetryProducer(FanoutHub hub) {
        this.hub = hub;
    }

    @PostConstruct
    void start() {
        generator = Flux.interval(Duration.ofMillis(20))
            .subscribe(tick -> hub.publish(
                "sensor-01",
                "temperature",
                20 + ThreadLocalRandom.current().nextDouble(10)
            ));
    }

    @PreDestroy
    void stop() {
        if (generator != null) {
            generator.dispose();
        }
    }
}
~~~

The demo producer emits around 50 events/second. In a real system, replace the interval source with a broker, device adapter, or domain event publisher. If the real source does not support backpressure, throttle the rate or use an adapter with a bounded queue before calling the hub.

## 11. Subscribing a Fast Consumer

The fast client receives the stream and performs short processing. Example using `RSocketRequester`:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.Disposable;

import com.example.realtime.event.TelemetryEvent;

public class FastTelemetryClient {

    private final RSocketRequester requester;
    private Disposable subscription;

    public FastTelemetryClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public void start() {
        subscription = requester.route("telemetry.subscribe")
            .retrieveFlux(TelemetryEvent.class)
            .doOnNext(event ->
                System.out.println("FAST " + event.sequence())
            )
            .subscribe(
                event -> updateDashboard(event),
                error -> handleStreamError(error)
            );
    }

    public void stop() {
        if (subscription != null) {
            subscription.dispose();
        }
    }
}
~~~

`updateDashboard` and `handleStreamError` represent application-specific logic. Calling `stop` disposes the subscription; the RSocket connection can remain open for other interactions.

## 12. Subscribing a Slow Consumer

The slow consumer spends time processing each event. Use `concatMap` with a small prefetch to process sequentially without requesting a large batch upfront:

~~~java
import java.time.Duration;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

import com.example.realtime.event.TelemetryEvent;

public class SlowTelemetryClient {

    private final RSocketRequester requester;
    private Disposable subscription;

    public SlowTelemetryClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public void start() {
        subscription = requester.route("telemetry.subscribe")
            .retrieveFlux(TelemetryEvent.class)
            .concatMap(event ->
                Mono.delay(Duration.ofMillis(250))
                    .doOnNext(tick -> processSlowly(event))
                    .then()
            , 1)
            .subscribe(
                ignored -> { },
                error -> handleStreamError(error)
            );
    }

    public void stop() {
        if (subscription != null) {
            subscription.dispose();
        }
    }
}
~~~

The producer emits around 50 events/second, while the consumer processes roughly 4 events/second. The slow consumer's queue quickly fills up and its stream is terminated. The fast consumer has a different subscription and queue, so it is unaffected by the slow consumer.

## 13. Registering the Bean and Configuring Capacity

Register `FanoutHub` as a singleton shared by the controller and producer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import com.example.realtime.fanout.FanoutHub;

@Configuration
public class FanoutConfiguration {

    private static final Logger log =
        LoggerFactory.getLogger(FanoutConfiguration.class);

    @Bean
    FanoutHub fanoutHub() {
        int perSubscriberCapacity = 128;
        int maximumSubscribers = 500;
        return new FanoutHub(
            perSubscriberCapacity,
            maximumSubscribers,
            subscriberId -> log.warn(
                "Disconnected slow subscriber: {}", subscriberId
            )
        );
    }
}
~~~

A capacity of 128 is only a starting point for the demo. Choose it based on expected bursts, event size, consumption rate, and memory budget. With `N` subscribers and capacity `C`, the maximum slot count is roughly `N × C`, not counting object overhead and payload bytes. Total subscriber count must also be capped to avoid uncontrolled memory growth from incoming clients.

### Connecting Two Test Clients

Start the server with Gradle:

~~~bash
./gradlew bootRun
~~~

Create two separate `RSocketRequester` instances to simulate two independent clients:

~~~java
import java.time.Duration;
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester fastRequester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block(Duration.ofSeconds(5));

RSocketRequester slowRequester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block(Duration.ofSeconds(5));

FastTelemetryClient fastClient =
    new FastTelemetryClient(fastRequester);
SlowTelemetryClient slowClient =
    new SlowTelemetryClient(slowRequester);

fastClient.start();
slowClient.start();
~~~

The `connectTcp` API may vary slightly across Spring Framework versions; use the TCP connection method matching your project's dependencies. The two clients open two separate request-streams, so the hub allocates two independent queues. Stop each client with `stop()` when finished; the application's connection manager handles closing sockets once no interactions remain.

## 14. Testing Per-Subscriber Queues and Overflow

First, test a subscription with capacity two. When downstream has not requested any items, the first two events are buffered in the queue; the third event terminates the stream with a slow consumer error.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.test.StepVerifier;
import com.example.realtime.fanout.FanoutHub;
import com.example.realtime.event.SlowConsumerException;
import com.example.realtime.event.SubscriberLimitException;

class FanoutHubTest {

    @Test
    void shouldFailWhenQueueCapacityIsExceeded() {
        FanoutHub hub = new FanoutHub(2, 10, ignored -> { });

        StepVerifier.create(hub.subscribe(), 0)
            .then(() -> {
                hub.publish("sensor-01", "temperature", 21);
                hub.publish("sensor-01", "temperature", 22);
                hub.publish("sensor-01", "temperature", 23);
            })
            .expectError(SlowConsumerException.class)
            .verify();

        StepVerifier.create(hub.subscribe())
            .then(() -> hub.publish("sensor-01", "temperature", 24))
            .expectNextMatches(event -> event.value() == 24)
            .thenCancel()
            .verify();
    }

    @Test
    void shouldRejectSubscriptionWhenHubIsFull() {
        FanoutHub hub = new FanoutHub(2, 1, ignored -> { });
        Disposable first = hub.subscribe().subscribe();

        StepVerifier.create(hub.subscribe())
            .expectError(SubscriberLimitException.class)
            .verify();

        first.dispose();
        assertEquals(0, hub.subscriberCount());
    }
}
~~~

The test verifies that the queue is bounded and the channel emits the right error upon exceeding capacity. Isolation between two subscribers is tested separately in the next section.

Do not rely on sleep timers to simulate slow consumers. Controlling initial demand via `StepVerifier` or a custom `Subscriber` makes tests deterministic.

## 15. Testing Two Concurrent Subscribers

Use `BaseSubscriber` to keep one subscriber requesting zero items and another requesting unbounded items. Both subscribe to separate channels before the producer emits events:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import java.util.ArrayList;
import java.util.List;
import org.reactivestreams.Subscription;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.BaseSubscriber;
import com.example.realtime.event.SlowConsumerException;
import com.example.realtime.event.TelemetryEvent;
import com.example.realtime.fanout.FanoutHub;

final class ControlledSubscriber<T> extends BaseSubscriber<T> {

    private final List<T> received = new ArrayList<>();
    private final long initialRequest;
    private Throwable failure;

    ControlledSubscriber(long initialRequest) {
        this.initialRequest = initialRequest;
    }

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        if (initialRequest > 0) {
            request(initialRequest);
        }
    }

    @Override
    protected void hookOnNext(T value) {
        received.add(value);
    }

    @Override
    protected void hookOnError(Throwable error) {
        failure = error;
    }

    List<T> received() {
        return received;
    }

    Throwable failure() {
        return failure;
    }

    void cancelSubscription() {
        cancel();
    }
}

class FanoutIsolationTest {

    @Test
    void slowSubscriberDoesNotBlockFastSubscriber() {
        FanoutHub hub = new FanoutHub(2, 10, ignored -> { });
        ControlledSubscriber<TelemetryEvent> fast =
            new ControlledSubscriber<>(Long.MAX_VALUE);
        ControlledSubscriber<TelemetryEvent> slow =
            new ControlledSubscriber<>(0);

        hub.subscribe().subscribe(fast);
        hub.subscribe().subscribe(slow);

        TelemetryEvent first =
            hub.publish("sensor-01", "temperature", 21);
        TelemetryEvent second =
            hub.publish("sensor-01", "temperature", 22);
        TelemetryEvent third =
            hub.publish("sensor-01", "temperature", 23);

        assertEquals(List.of(first, second, third), fast.received());
        assertEquals(List.of(), slow.received());
        assertInstanceOf(SlowConsumerException.class, slow.failure());
        assertEquals(1, hub.subscriberCount());

        fast.cancelSubscription();
        assertEquals(0, hub.subscriberCount());
    }
}
~~~

The test emits three events while the slow subscriber has capacity two, then verifies:

- The fast subscriber received events according to its demand.
- The slow subscriber was terminated immediately on queue overflow; queued events were discarded per policy.
- The hub retained the fast subscriber and removed the slow subscriber.
- When the fast subscriber canceled, the hub decremented the subscriber count.

Publishing and requesting in the test execute sequentially on the same thread so outcomes are deterministic, without relying on sleeps or scheduler timing.

## 16. Handling Reconnects and Detecting Missed Events

When a queue overflows, the overflowing event is not delivered to the slow subscriber. The client must recognize this as a slow consumer error and avoid retrying endlessly at the same processing rate.

Events carry sequence numbers so clients can detect gaps. After reconnecting, there are two recovery strategies:

1. **Snapshot:** the client fetches the latest state from another API and then resumes a new stream.
2. **Replay:** the client sends `lastSeenSequence` and the server replays events from a durable store before switching to the live stream.

Replay cannot be guaranteed solely with RAM queues in `FanoutHub`. Safe replay requires durable event storage and careful handling of the handoff between history and live streams so no events are missed during the transition.

When errors traverse RSocket, clients usually receive an application error mapped by the transport/framework rather than deserializing the server's Java `SlowConsumerException` class directly. Use a stable error code such as `SLOW_CONSUMER` in the error message or application error mapping so clients can identify it; do not depend on server-side exception class names.

Example request with a cursor:

~~~java
public record SubscribeRequest(long afterSequence) {
}
~~~

The route can accept a request payload instead of taking no parameters:

~~~java
@MessageMapping("telemetry.subscribe")
public Flux<TelemetryEvent> subscribe(SubscribeRequest request) {
    return replayService.replayThenLive(request.afterSequence());
}
~~~

`replayThenLive` must be backed by an ordered event store and a gap-free handoff between history and live feeds. This is an extension for high-reliability requirements; do not assume `Flux.concat(replay, live)` is automatically safe if new events arrive between the two queries.

## 17. Observability and Alerting

In production, monitor per subscription or per subscriber group:

| Metric | Purpose |
|---|---|
| `active_subscribers` | Number of currently subscribed streams |
| `subscriber_overflow_total` | Number of streams terminated due to full queues |
| `subscriber_queue_capacity` | Configured queue capacity |
| `subscriber_queue_depth` | Number of pending events, if measurable by the adapter |
| `events_published_total` | Total events emitted by the producer |
| `events_delivered_total` | Total events successfully enqueued |
| `events_dropped_total` | Total events discarded |
| `subscriber_lifetime_seconds` | Duration a stream stays open |

Do not use subscriber ID or user ID as high-cardinality metric labels. Place specific IDs in controlled logs; metrics should be grouped by route, consumer type, or overflow reason.

Set alerts on sudden overflow spikes, abnormal subscriber count growth, or sustained event processing lag. Occasional overflows may represent expected protective behavior; a persistently high overflow rate usually indicates that clients, network paths, or capacities need tuning.

## 18. Load Testing and Real-World Scenarios

After unit testing, test multiple clients running at different speeds:

| Client | Simulated Processing Rate | Expectation |
|---|---|---|
| Fast dashboard | 100 events/s | Receives continuously |
| Average browser | 20 events/s | Receives as long as producer stays within long-term capacity |
| Slow consumer | 4 events/s | Stream is disconnected independently when queue fills |
| Disconnected consumer | 0 events/s after cancel | Subscription is removed from hub |

Also test:

- Multiple slow clients simultaneously.
- A client reconnecting repeatedly.
- Large event payloads.
- A producer emitting a burst and then returning to normal rate.
- A producer sustaining a high rate longer than queues can absorb.
- Server shutdown while streams are active.
- A client canceling a stream while the producer is actively publishing.

Measure heap, direct memory, queue depth, CPU, event rate, and overflows. Verify that the hub's subscriber count returns to expected levels after cancellations, errors, or disconnects.

## 19. Limitations to Address Before Production

The `FanoutHub` in this article is a single-instance in-memory implementation. Before deploying to production, add:

- A total subscriber cap and tenant/user subscription authorization.
- Payload size limits and per-subscriber byte budgets.
- Actual queue depth metrics and overflow alerts.
- Shutdown policy to complete or cancel active streams gracefully.
- A durable event store/broker if replay or zero data loss is required.
- Protection against a single client opening many subscriptions to exhaust resources.
- Per-user rate limits and quotas.
- Multi-instance testing; each instance in the example only knows about subscribers connected directly to itself.

When running multiple server instances, decide whether producers emit to every instance or use a broker for fan-out. A local `FanoutHub` does not automatically synchronize subscribers across instances.

Sequences generated via `AtomicLong` in this example are unique only within a single `FanoutHub` lifetime. Across process restarts or multiple instances, this sequence is no longer a global cursor. For production replay, use partition offsets in a durable log or a persistently allocated, well-scoped sequence.

## 20. Acceptance Checklist

- [ ] Each request-stream has its own unicast channel and dedicated queue.
- [ ] Queues have a finite capacity.
- [ ] Slow consumers are disconnected independently upon overflow.
- [ ] Fast consumers continue receiving events.
- [ ] Client cancellation triggers channel removal from the hub.
- [ ] No subscriptions are created detached from the RSocket lifecycle.
- [ ] Events include sequence numbers to detect missed data ranges.
- [ ] Metrics record overflows and subscriber counts.
- [ ] Replay/snapshot policies are defined for data requiring completeness.
- [ ] Total subscriber count and memory are bounded.

## 21. Conclusion

Distributing real-time data to recipients operating at different speeds requires isolating each subscriber's consumption state. A dedicated, bounded queue per request-stream allows fast consumers to proceed unaffected when other consumers slow down. When a queue fills up, the system can disconnect only the slow stream and record the overflow.

This policy protects memory and latency for remaining consumers, though overflowing events are not automatically recovered. For data requiring completeness, combine sequence numbers with a durable event store or broker and replay by cursor. When deploying RSocket, always manage subscriptions, demand, cancellation, and total queue budgets as integrated parts of the real-time design.
