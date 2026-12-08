# Slow Consumers in a Shared Stream

A hot stream can emit events at its own pace while multiple subscribers receive the data simultaneously. Subscribers do not necessarily process at the same speed: one updates the UI almost instantaneously, one writes data to a storage repository, and another calls an external service and frequently experiences latency. When the emission rate exceeds a subscriber's processing speed, data can accumulate, get dropped, slow down the entire group, or cause that subscriber to fail with an error.

This is a key concern when using hot publishers and multicasting in Reactive Programming. With Java Reactor, you must understand each subscriber's demand, where backpressure operators are placed, and the policy for data arriving faster than consumption capacity. Each choice has a distinct meaning: buffering retains data, dropping discards new items when there is no demand, latest keeps the newest value, and certain multicast modes allow fast subscribers to continue while slow subscribers miss signals.

## 1. Why Can Subscribers in the Same Stream Process at Different Speeds?

A hot publisher emits data independently of whether individual subscribers are requesting data. When a subscriber joins, it receives events emitted from that moment onward; previously emitted events are generally not resent unless the source has a replay mechanism.

A shared stream may serve multiple roles:

- Subscriber A updates metrics on a dashboard.
- Subscriber B persists every event to a database.
- Subscriber C sends notifications over a network service.

If the source emits 100 events per second, subscriber A may keep up with all 100 events, while subscriber B handles only 40 and subscriber C handles only 10. This mismatch creates latency and backlog. If the system lacks an explicit policy, memory may grow continuously or one slow subscriber may affect the remaining subscribers.

In Reactive Streams, each subscription has its own demand. A subscriber signals demand with `request(n)`; a publisher must not emit more elements than requested on that subscription. However, external hot sources such as callback APIs, timers, or event buses may continue emitting at their own pace. Adapters and pipeline operators must decide how to handle events arriving while downstream has no demand.

## 2. Distinguishing Emission Rate, Demand, and Processing Rate

These three concepts are related but not synonymous:

| Concept | Meaning |
|---|---|
| Emission rate | Number of events produced by the source per unit of time |
| Demand | Number of additional elements a subscriber allows to be emitted via `request(n)` |
| Processing rate | Number of events a subscriber actually finishes processing per unit of time |

If the emission rate exceeds the processing rate over a period, backlog tends to grow. With sources capable of honoring backpressure, low demand can cause the source to slow down or pause. With sources that cannot pause, the system must buffer, drop, keep the latest value, reject, or offload data to another storage layer.

For example, a source emits 100 events per second and a subscriber processes 60 events per second. Backlog grows by roughly 40 events per second during that mismatch. If the condition persists, any bounded buffer will eventually fill up. Increasing buffer size only extends the time before saturation; it does not solve a sustained rate mismatch.

## 3. What Happens in a Multicast Stream?

Multicasting distributes the same event stream to multiple subscribers. Each subscriber has its own subscription, yet subscribers observe a single shared emitter or shared upstream connection.

One way to create a shared stream in Reactor is `share()`:

    Flux<Event> sharedEvents = eventSource.events().share();

    sharedEvents.subscribe(this::updateDashboard);
    sharedEvents.subscribe(this::writeAuditRecord);

`share()` shares one upstream subscription among participating subscribers. It connects when the first subscriber subscribes and disconnects when no subscribers remain. It is a hot stream while shared; late subscribers do not automatically receive elements emitted before they joined.

Notably, the multicast policy and upstream source affect how a slow subscriber impacts the group. Some multicast operators coordinate demand across subscribers and may pause upstream requests when one subscriber lacks demand. If the source cannot pause, this can put pressure on the adapter or source. Placing a backpressure policy separately on each branch helps isolate slow subscribers.

A shared stream does not mean each subscriber gets an infinitely stored copy of the data. If events must be stored for consumers to process later, design a queue or broker with appropriate retention.

## 4. Four Common Policies for Slow Subscribers

When a subscriber has no demand while events keep arriving, several options exist. The right policy depends on whether losing data is acceptable and whether the subscriber needs history or only the current state.

| Policy | Behavior When Subscriber Is Slow | Suitable For |
|---|---|---|
| Buffer | Holds pending elements for later delivery | Events requiring complete processing during a traffic spike |
| Drop | Discards newly arriving items when downstream lacks demand | Sampled metrics or non-critical events |
| Latest | Keeps the newest element, replacing pending values | Current state, position, displayed values |
| Reject or disconnect subscriber | Signals overflow or terminates the slow branch | Subscribers failing SLA or unable to hold backlog |

### 4.1. Buffer: Holding Events for Later Processing

Buffering queues arriving events while downstream is unready. When the subscriber requests more data, queued elements are emitted in order.

In Reactor, `onBackpressureBuffer` can be placed after a hot source:

    Flux<Event> bufferedEvents =
        sharedEvents.onBackpressureBuffer(500);

The argument `500` bounds the number of elements held in this branch's buffer. When the buffer fills up, Reactor signals an overflow error for that branch. Choose the capacity based on element size, tolerable delay duration, and expected traffic bursts.

Buffering fits when order must be preserved and data loss cannot be tolerated during brief slowdowns. However, a bounded buffer cannot absorb sustained mismatches where the producer is continuously faster than the consumer. Unbounded buffers risk exhausting application memory; bounded buffers require an overflow strategy such as raising an error, durable persistence, or disconnecting the slow subscriber.

### 4.2. Drop: Discarding Events When Subscriber Is Unready

`onBackpressureDrop` discards arriving elements when downstream lacks demand. The subscriber receives elements when it has demand, but can miss events occurring while it is unready.

    Flux<Event> sampledEvents =
        sharedEvents.onBackpressureDrop(
            dropped -> metrics.incrementDroppedEvents()
        );

The callback allows recording the number of dropped elements. Dropping is useful when losing some samples does not invalidate the result, such as high-frequency telemetry. It is unsuitable for transactions, payment commands, or business events that must be processed completely.

### 4.3. Latest: Retaining Only the Latest State

`onBackpressureLatest` retains the newest element while downstream lacks demand. If another new element arrives before the subscriber consumes the pending one, the pending value is replaced.

    Flux<Position> currentPosition =
        sharedPositions.onBackpressureLatest();

This policy fits data where the newest value matters more than intermediate history, such as device position or display status. When the subscriber becomes ready, it receives the most recent value held by the operator.

Latest does not guarantee receiving every state transition. If an intermediate event is business-critical, overwriting it with a newer value loses necessary information.

### 4.4. Rejecting or Disconnecting Slow Subscribers

A system may decide that a slow subscriber cannot remain attached if it fails to keep up with the stream. For example, a full bounded buffer can terminate that branch with an overflow error; a subscription management layer can log the error and ask the client to reconnect or switch to a recovery stream.

This policy fits when each subscriber has strict latency or resource bounds. Define how clients learn the branch was disconnected, how retries work, and whether missed data can be reread from a durable store.

## 5. Isolating Policies Across Subscribers

A major decision is whether to place backpressure operators before or after the sharing point.

If placed before `share()`, every subscriber receives the same stream already shaped by that policy. If placed after `share()`, each branch can have its own backlog-handling strategy.

For example:

    Flux<Event> shared = eventSource.events().share();

    shared
        .onBackpressureBuffer(500)
        .subscribe(this::writeAuditRecord);

    shared
        .onBackpressureDrop(this::recordDroppedMetric)
        .subscribe(this::updateDashboard);

The audit branch buffers pending events and may signal overflow if the limit is exceeded. The dashboard branch drops events when there is no demand. The two branches reflect two different business requirements.

Comparing operator placement:

| Placement | Scope of Impact | Consequence |
|---|---|---|
| source.onBackpressureDrop().share() | One shared policy before multicasting | Events dropped at the shared source are lost for all subscribers |
| source.share().onBackpressureDrop() | Independent policy after multicasting | Each subscriber can drop data independently |
| source.share().onBackpressureBuffer(n) | Separate buffer after multicasting | A slow subscriber can hold its own backlog up to limit `n` |

Multicast operators still have their own upstream demand-coordination mechanics. Placing operators after `share()` creates per-branch consumption policies, yet does not automatically turn every source into an infinitely emitting source. Inspect the behavior of the source, the sharing operator, and buffer capacities together.

## 6. Choosing a Multicast Mode with Reactor Sinks

When the application emits events itself via Reactor Sinks, you can select the multicast mode according to how subscribers without demand should be handled.

### 6.1. Buffered Multicast

`Sinks.many().multicast().onBackpressureBuffer()` provides a multicast sink with buffering that honors subscriber demand. This is useful when elements must be retained while subscribers have not requested yet, though the buffer is bounded and emissions can fail once capacity is exceeded.

    Sinks.Many<Event> eventSink =
        Sinks.many().multicast().onBackpressureBuffer();

    Sinks.EmitResult result = eventSink.tryEmitNext(event);
    if (result.isFailure()) {
        handleEmissionFailure(result);
    }

`tryEmitNext` returns a result so the application can handle cases where emission fails. Do not ignore `EmitResult` or retry endlessly; distinguish cases such as no subscribers, cancelled sink, full buffer, or invalid concurrent emission.

### 6.2. `directBestEffort`: Fast Subscribers Keep Receiving

`Sinks.many().multicast().directBestEffort()` delivers elements only to subscribers that currently have demand. Subscribers without demand miss that element, while other subscribers with demand continue receiving.

    Sinks.Many<Event> eventSink =
        Sinks.many().multicast().directBestEffort();

    eventSink.tryEmitNext(event);

This sink type is useful when fast subscribers must continue receiving data even if another subscriber is slow, and dropping some events on slow branches is acceptable. If every subscriber must receive every event, `directBestEffort` is unsuitable.

### 6.3. `directAllOrNothing`: Preserving Synchronization Across Subscribers

`Sinks.many().multicast().directAllOrNothing()` applies an all-or-nothing policy: if any subscriber lacks demand, the element is delivered to none of the subscribers. This fits when subscribers must observe the exact same set of signals and partial delivery to only some parties would break stream consistency.

This policy does not make slow subscribers faster. It can cause fast subscribers to also miss elements while another subscriber is unready. If events must be retained so all recipients process them later, choose a buffered mechanism or a broker with retention.

Summary of options:

| Multicast Sink | Slow Subscriber | Subscriber with Demand |
|---|---|---|
| onBackpressureBuffer() | Can receive buffered elements once it has demand; may overflow | Receives according to demand |
| directBestEffort() | Misses elements when lacking demand | Still receives elements |
| directAllOrNothing() | Does not receive the element | Also misses that element if any other subscriber lacks demand |

## 7. Example: One Fast Subscriber and One Slow Subscriber

The following example shares a timer source. The fast branch processes every tick immediately upon receipt. The slow branch uses a bounded buffer and requests the next element only after a delay. Work inside hooks must stay brief; the example merely delays replenishing demand to simulate a slow consumer without blocking the timer thread.

    import java.time.Duration;
    import java.util.concurrent.TimeUnit;
    import org.reactivestreams.Subscription;
    import reactor.core.publisher.BaseSubscriber;
    import reactor.core.publisher.Flux;
    import reactor.core.scheduler.Schedulers;

    Flux<Long> sharedTicks =
        Flux.interval(Duration.ofMillis(100)).share();

    sharedTicks.subscribe(
        tick -> log.info("fast subscriber: {}", tick)
    );

    sharedTicks
        .onBackpressureBuffer(32)
        .subscribe(new BaseSubscriber<Long>() {
            @Override
            protected void hookOnSubscribe(Subscription subscription) {
                request(1);
            }

            @Override
            protected void hookOnNext(Long tick) {
                log.info("slow subscriber: {}", tick);
                Schedulers.parallel().schedule(
                    () -> request(1),
                    500,
                    TimeUnit.MILLISECONDS
                );
            }

            @Override
            protected void hookOnError(Throwable error) {
                log.error("slow subscriber stopped", error);
            }
        });

The source emits one tick every 100 ms. The slow branch replenishes only one unit of demand after 500 ms, so the buffer holds arriving ticks while the branch is unready. Once the 32-element buffer fills, the slow branch terminates with an overflow error per `onBackpressureBuffer(32)` policy. The fast branch can continue receiving data because the buffer policy is placed on the slow branch after `share()`.

The snippet demonstrates demand throttling mechanics rather than complete production configuration. In real applications, keep and dispose scheduled tasks or subscriptions with separate lifecycles, log overflows, choose recovery policies, and ensure processing work never blocks the source thread.

## 8. Estimating Buffers and Limiting Backlogs

Buffer size should be chosen according to the rate mismatch and tolerable slowdown duration. A simple estimate for how many elements must be held during a burst:

    estimated_backlog =
        max(0, emission_rate - processing_rate) * slowdown_duration

For instance, a source emits 100 elements per second, a subscriber processes 60 elements per second, and the system needs to absorb a 5-second slowdown:

    backlog = (100 - 60) * 5 = 200 elements

A 200-element buffer suffices only for that assumed scenario. If the subscriber remains slower than the source beyond five seconds, backlog continues growing. Element size also matters: 200 large objects consume significantly more memory than 200 small objects.

When choosing limits, consider:

- Average and peak emission rates.
- Actual processing rate of each subscriber.
- Maximum slowdown duration to absorb.
- Average and worst-case size of each element.
- Number of concurrent subscribers and separate buffers.
- Behavior when a buffer fills: error, drop, durable persistence, or disconnecting the subscriber.

Do not use unbounded buffers just to avoid overflow errors. If the producer consistently outpaces the consumer, an unbounded buffer only postpones failure and increases out-of-memory risk.

## 9. When Is a Broker Needed Instead of Only a Hot Flux?

Hot Flux and Sinks are suited for in-process event distribution or when long-term retention is unnecessary. They do not automatically provide durable history, processing acknowledgements, replay from offsets, or crash recovery after process restarts.

If every consumer must process every event completely—even when temporarily offline or lagging for minutes—consider a message broker or event log with durable storage. For example, Kafka lets consumers track their own offsets and reread data according to retention policies; other brokers provide their own queue, acknowledgement, and retry models.

A common architecture is:

1. The business source writes events to an outbox or broker.
2. Each consumer reads at its own pace.
3. Consumers acknowledge or commit offsets after processing.
4. When a consumer slows down, backlog lives in the broker within retention bounds.
5. Consumers can recover by resuming from their last recorded position.

A broker does not eliminate load-control needs. It relocates backlog storage and adds recovery capabilities; you still need to monitor consumer lag, rate limits, retries, ordering, and storage capacity.

## 10. Observing Slow Subscribers in Operations

To detect a lagging subscriber, measuring overall source throughput alone is insufficient. Monitor each branch or consumer group:

- Pending elements in buffers and capacity utilization percentage.
- Elements dropped or replaced by latest policies.
- Overflow occurrences and subscriptions terminated due to overload.
- Latency from event creation time to subscriber processing completion.
- Emission rate compared against each subscriber's processing rate.
- Reconnect counts, retries, and duration a subscriber spends in a lagging state.

Attaching an event ID or timestamp to data helps measure latency and detect skipped event ranges. Correlation IDs are helpful when an event traverses multiple components. Avoid logging full sensitive payloads just to measure lag; small metadata is usually enough for observability.

When a branch overflows frequently, inspect processing capacity, concurrency limits, and blocking calls before simply increasing buffer size. If a subscriber structurally cannot keep up, change the data policy or move that branch to durable storage.

## 11. Choosing Policies by Data Semantics

Start from business requirements:

| Subscriber Requirement | Typically Suitable Policy | Reason |
|---|---|---|
| Must process every transaction | Durable broker or bounded buffer with explicit overflow handling | Business events must not be lost |
| Needs only the latest state | Latest | Older states can be overwritten |
| Can tolerate losing some samples | Drop or `directBestEffort` | Keeps latency low without accumulating backlog |
| All subscribers must see the exact same signal set | `directAllOrNothing` or a synchronized stored stream | Prevents fast subscribers from receiving data that slow subscribers miss |
| Slow subscriber must not affect the group | Per-branch policy after `share`, or isolate consumers via broker | Isolates each branch's processing pace |

No single policy is optimal for every stream. One system might use buffering for audit, latest for dashboards, and a durable broker for business processing. What matters is that every choice explicitly reflects which data is kept, which data may be lost, and what happens when a subscriber falls behind.

## 12. Shared Stream Design Checklist

When designing a hot publisher with multiple subscribers, answer:

1. Does the emitter support backpressure or emit at an independent pace?
2. Does each subscriber need full history or only the newest value?
3. Is a slow subscriber allowed to slow down other subscribers?
4. Are buffer, drop, latest, or overflow policies placed before or after the multicast boundary?
5. How many elements and how many bytes can a buffer hold at most?
6. When a buffer fills, does the system error, discard data, persist durably, or disconnect the subscriber?
7. Can a subscriber reconnect and reread missed data?
8. Which metrics indicate that a subscriber is lagging or frequently overflowing?

Once these answers are clear, you can pick the appropriate policy for each subscriber and predict the impact of a slow consumer on the whole stream. This is a prerequisite for safely using hot publishers to share events across multiple components in a reactive Java application.
