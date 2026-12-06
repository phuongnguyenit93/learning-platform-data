# No Data Due to Missing Subscription or Unrequested Demand

When an RSocket stream returns no data, the cause may lie at two different steps of Reactive Streams: the publisher has not been subscribed to, or a subscriber has subscribed without issuing demand via `request(n)`. These two situations often share the same symptom of no payloads arriving, yet their fixes differ.

In Reactor, Flux and Mono describe an asynchronous processing pipeline. Creating the pipeline does not start it. A Subscriber must subscribe to begin processing; then the Subscriber signals demand so the publisher knows how many elements it may send. RSocket carries this demand via flow control: REQUEST_STREAM/REQUEST_CHANNEL carry the initial Request N, and REQUEST_N grants additional credits during the stream.

This lesson focuses on distinguishing those two causes, observing subscription and demand on both client and server, fixing common Spring RSocket mistakes, and testing controlled data flows.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish an unsubscribed publisher from a subscriber that has not requested data.
- Explain the role of Subscription and request(n) in Reactive Streams.
- Understand RSocket's initial Request N and REQUEST_N.
- Write Spring RSocket clients that subscribe to and consume Flux streams properly.
- Avoid calling subscribe() detached inside @MessageMapping.
- Issue finite demand and replenish demand after processing elements.
- Distinguish cold publishers from hot publishers when subscribers join late.
- Use log, doOnSubscribe, doOnRequest, doOnNext, doOnCancel, and StepVerifier to isolate errors.
- Separate flow control issues from route, transport, codec, or data-source errors.

## 1. Two Conditions for Data to Reach a Subscriber

A Reactor pipeline only describes the work to be performed. For data to reach the consuming application, two conditions must hold:

1. A subscription exists: a Subscriber registers with the Publisher.
2. Positive demand exists: the Subscriber requests a number of items via request(n), with n greater than 0.

~~~mermaid
flowchart TD
    P[Publisher: Flux / Mono] --> S{Subscribed?}
    S -- No --> N[Pipeline not running]
    S -- Yes --> D{Demand > 0?}
    D -- No --> W[Subscribed but waiting for request]
    D -- Yes --> E{Source has data?}
    E -- No --> I[No elements to emit yet]
    E -- Yes --> V[onNext: Subscriber receives data]
~~~

| State | Subscription | Demand | Symptom |
|---|---|---|---|
| Flux created, not subscribed | None | None | No processing starts |
| Subscribed with custom Subscriber without requesting | Present | 0 | No onNext |
| Requested a number of items | Present | Positive | Publisher may emit up to the requested count |
| Demand exhausted | Present | 0 | Publisher waits for REQUEST_N or next request |
| Has demand, yet source has no data | Present | Positive | No onNext until source emits |
| Cancelled or completed | Terminated | No longer valid | No further data on that subscription |

No onNext is not enough to conclude the server is failing to emit data. Verify subscription and demand first, then inspect the data source.

## 2. Creating a Flux Does Not Mean Subscribing

Example creating a pipeline:

~~~java
Flux<Reading> readings = readingService.stream("sensor-17");
~~~

This line only creates a Publisher object. Without a subscriber, the pipeline does not execute. Operators like map, filter, doOnNext, and doOnError also only define steps to run upon subscription.

The client must subscribe to start receiving data:

~~~java
Flux<Reading> readings = requester
        .route("devices.readings")
        .data(new ReadingQuery("sensor-17"))
        .retrieveFlux(Reading.class);

readings.subscribe(
        reading -> log.info("Received: {}", reading),
        error -> log.error("Stream failed", error),
        () -> log.info("Stream completed"));
~~~

With standard callback-based subscribe overloads, Reactor requests unbounded demand immediately upon subscribing. That is convenient for simple examples, yet real applications must manage subscriptions and cancellation according to screen, session, or service lifecycles.

To retain control over demand, use a custom Subscriber or Reactor BaseSubscriber as shown next.

### Common Mistake: Creating a Publisher Without Subscribing

~~~java
public void startStreaming() {
    requester.route("devices.readings")
            .data(new ReadingQuery("sensor-17"))
            .retrieveFlux(Reading.class)
            .doOnNext(reading -> log.info("{}", reading));

    // No subscribe: the request has not been started.
}
~~~

Fix:

~~~java
public Disposable startStreaming() {
    return requester.route("devices.readings")
            .data(new ReadingQuery("sensor-17"))
            .retrieveFlux(Reading.class)
            .doOnNext(reading -> log.info("{}", reading))
            .subscribe(
                    reading -> updateDashboard(reading),
                    error -> log.error("Cannot receive readings", error));
}
~~~

Keep the Disposable if you need to stop the stream actively. When the user leaves the screen or the component is destroyed, call dispose() to release the subscription.

## 3. Subscribed Yet Still No Data: Check Demand

Reactive Streams requires more than subscribing. The Subscriber must also declare how many items it is ready to receive.

Core API:

~~~java
subscription.request(10);
~~~

This call permits the Publisher to emit up to 10 additional items. Once the Subscriber has received and processed those items, it can call request(n) again.

Rules to remember:

- Demand accumulates across multiple request calls.
- request(1) allows one more item to be emitted.
- request(10) allows ten more items to be emitted.
- request(0) and negative requests are invalid under Reactive Streams.
- Failing to call request again means demand can run out and the stream pauses.
- cancel() ends the subscription; requesting after cancel does not restart the stream.

### Custom Subscriber Not Issuing Demand

This is a common mistake:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

readings.subscribe(new BaseSubscriber<Reading>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        // Did not call request(n).
        // Subscription exists, but there is no demand.
    }

    @Override
    protected void hookOnNext(Reading reading) {
        log.info("Received: {}", reading);
    }
});
~~~

BaseSubscriber lets the application decide demand explicitly. When overriding hookOnSubscribe, call request(n) at least once if you want to receive data.

Example requesting 16 items initially and replenishing one item after each item is processed:

~~~java
readings
        .doOnRequest(n -> log.debug("Downstream requested {}", n))
        .subscribe(new BaseSubscriber<Reading>() {

            @Override
            protected void hookOnSubscribe(Subscription subscription) {
                request(16);
            }

            @Override
            protected void hookOnNext(Reading reading) {
                process(reading);
                request(1);
            }

            @Override
            protected void hookOnError(Throwable error) {
                log.error("Reading stream failed", error);
            }

            @Override
            protected void hookOnComplete() {
                log.info("Reading stream completed");
            }

            @Override
            protected void hookOnCancel() {
                log.info("Reading stream cancelled");
            }
        });
~~~

This example keeps around 16 items of pending demand: it initially requests 16, and each time one item finishes processing, it requests one more. If processing takes significant time, replenishing demand after processing prevents the source from pushing data faster than it can be consumed.

Do not call request(1) before processing finishes if the goal is to cap the number of in-flight items at the application layer.

## 4. How Is Demand Propagated Over RSocket?

RSocket uses Reactive Streams semantics to pace streams and channels. The Requester grants credit to the Responder, and the Responder must not send more PAYLOAD frames than remaining credit.

For request-stream:

1. Requester opens the stream with REQUEST_STREAM.
2. This frame carries initial Request N.
3. Responder may send up to N PAYLOAD frames.
4. When ready for more, Requester sends REQUEST_N.
5. Credit accumulates; Responder waits if credit is exhausted.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM (initial N = 2)
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    Note over S: Credit exhausted, waiting for new demand
    C->>S: REQUEST_N (N = 2)
    S-->>C: PAYLOAD 3
    S-->>C: PAYLOAD 4
    S-->>C: COMPLETE
~~~

Initial Request N in REQUEST_STREAM and REQUEST_CHANNEL must be greater than 0 per the protocol. Subsequent REQUEST_N frames also require positive credit. Therefore, if a Subscriber has no demand yet, the implementation may defer opening the request stream or withhold credit for the Responder to emit PAYLOAD frames. Never send REQUEST_N with 0 to represent waiting.

Demand in RSocket counts messages/payloads, not bytes. One large payload still counts as one demand item; payload size and memory limits must be managed separately.

### Request-Channel Has Bidirectional Demand

Request-channel is a bidirectional interaction. Both requester and responder can emit PAYLOAD frames; each side must respect the demand granted by the other.

- Initial Request N in REQUEST_CHANNEL indicates how many payloads the responder is initially allowed to send to the requester.
- Responder must send REQUEST_N to grant credit for the requester to send subsequent PAYLOAD frames on the channel.
- Afterward, both sides can send REQUEST_N independently to pace their respective data directions.

Consequently, when a channel only receives data in one direction, check demand for the specific direction that stalled. A requester subscribing to a channel does not automatically mean the responder granted credit for the requester to send payloads the other way.

## 5. Spring RSocket: Return Flux from Handlers, Do Not Subscribe Inside

In Spring Messaging, a handler can return a Flux so the framework manages subscription, demand, cancellation, and the RSocket interaction lifecycle.

Server example:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import reactor.core.publisher.Flux;

// Reading, ReadingQuery, ReadingService, and log are application components.
@Controller
public class ReadingController {

    private static final Logger log =
            LoggerFactory.getLogger(ReadingController.class);

    private final ReadingService readingService;

    public ReadingController(ReadingService readingService) {
        this.readingService = readingService;
    }

    @MessageMapping("devices.readings")
    public Flux<Reading> readings(@Payload ReadingQuery query) {
        return readingService.stream(query.deviceId())
                .doOnSubscribe(subscription ->
                        log.info("Reading stream subscribed: {}", query.deviceId()))
                .doOnRequest(n ->
                        log.debug("Reading demand: {}", n))
                .doOnNext(reading ->
                        log.debug("Produced reading: {}", reading.sequence()))
                .doOnCancel(() ->
                        log.info("Reading stream cancelled: {}", query.deviceId()))
                .doOnComplete(() ->
                        log.info("Reading stream completed: {}", query.deviceId()))
                .doOnError(error ->
                        log.warn("Reading stream failed: {}", query.deviceId(), error));
    }
}
~~~

Spring takes the returned Publisher and binds its lifecycle to the RSocket request. When the client sends CANCEL or the connection closes, cancellation propagates back to the publisher.

### Do Not Call subscribe() Inside `@MessageMapping`

Wrong:

~~~java
@MessageMapping("devices.readings")
public void readings(@Payload ReadingQuery query) {
    readingService.stream(query.deviceId())
            .subscribe(reading -> log.info("{}", reading));
}
~~~

The handler returns void, so Spring has no response Flux to bind to the request-stream. A detached subscription is created, may keep running after the client cancels the request, and backpressure from RSocket is no longer wired to this publisher.

Right:

~~~java
@MessageMapping("devices.readings")
public Flux<Reading> readings(@Payload ReadingQuery query) {
    return readingService.stream(query.deviceId());
}
~~~

Only subscribe manually when you genuinely intend to launch an independent task outside the current request lifecycle, such as background auditing. That independent task needs its own error handling, cancellation, concurrency cap, and lifecycle management.

## 6. Instrument Client and Server to Locate Where It Stopped

Place logs at multiple points in the pipeline. Each hook answers a different question:

| Hook | Diagnostic question |
|---|---|
| doOnSubscribe | Does the Publisher have a Subscriber yet? |
| doOnRequest | How many items is the Subscriber requesting? |
| doOnNext | Are items passing through this stage? |
| doOnComplete | Did the Publisher complete normally? |
| doOnError | Did an error terminate the stream? |
| doOnCancel | Was the Subscriber or request cancelled? |
| doFinally | Did the subscription end with complete, error, or cancel? |

The client can place hooks before and after operators:

~~~java
import reactor.core.Disposable;

Flux<Reading> source = requester
        .route("devices.readings")
        .data(new ReadingQuery("sensor-17"))
        .retrieveFlux(Reading.class);

Disposable subscription = source
        .doOnSubscribe(s -> log.info("Client subscribed"))
        .doOnRequest(n -> log.info("Client demand: {}", n))
        .doOnNext(item -> log.info("Client received: {}", item.sequence()))
        .doOnError(error -> log.error("Client stream error", error))
        .doOnComplete(() -> log.info("Client stream complete"))
        .doOnCancel(() -> log.info("Client cancelled"))
        .doFinally(signal -> log.info("Client final signal: {}", signal))
        .subscribe();
~~~

If client logs show subscribe without request, inspect the Subscriber and the terminal operator. If the client shows demand while the server does not see the request handler subscribed, check routing, SETUP, and whether the request was sent over the transport. If the server sees demand without doOnNext, inspect the data source.

Placing doOnRequest at multiple stages can reveal how operators reshape demand. For example, buffer, publishOn, limitRate, and stream-combining operators may request upstream in batches that differ from the counts seen by the final subscriber.

## 7. Check Whether Operators Drop Data

Even when subscription and demand are correct, operators can still produce empty output.

For example, filter removes every item:

~~~java
Flux<Reading> result = readingService.stream(deviceId)
        .filter(reading -> reading.value() > 100);
~~~

If all values are less than or equal to 100, downstream receives nothing even though upstream emits data.

Place doOnNext on both sides of filter:

~~~java
Flux<Reading> result = readingService.stream(deviceId)
        .doOnNext(reading -> log.debug("Before filter: {}", reading.value()))
        .filter(reading -> reading.value() > 100)
        .doOnNext(reading -> log.debug("After filter: {}", reading.value()));
~~~

Other operators to check:

- take(0) terminates the stream without emitting items.
- next() takes only the first item and completes.
- skip(n) drops the first n items.
- distinct() may suppress repeated values.
- onErrorResume(error -> Flux.empty()) can turn errors into empty completion, hiding the root cause.
- switchIfEmpty() only runs the fallback branch when the publisher completes without items; it does not help a stream waiting indefinitely.
- Flux.empty() emits onComplete immediately with no onNext; Flux.never() emits no items, completion, or error. Both require different diagnostics.

While diagnosing, do not use onErrorResume to swallow all errors. Log the original error and switch to empty only when that matches defined business behavior.

## 8. Cold Publishers vs. Hot Publishers

Not every data source holds items for subscribers to receive later.

A **cold publisher** typically starts producing data per subscription. Each subscriber can receive an independent sequence of data. Examples include Flux.defer, Flux.fromIterable, or a reactive database query.

A **hot publisher** can emit data in real time regardless of subscribers. If events are emitted before a client subscribes, late subscribers may miss those events.

| Source type | Late subscriber | What to check |
|---|---|---|
| Cold publisher | Usually starts a fresh stream on subscribe | Was the publisher subscribed to? |
| Hot multicast | May only receive events from subscription onward | Were events emitted before subscription? |
| Replay publisher | Can receive stored recent events | Is replay size/retention sufficient? |
| Unicast publisher | Typically allows only one subscriber | Did another subscriber already claim the source? |

If using Reactor Sinks, pick the sink type based on business requirements. For instance, replay keeps bounded history; multicast suits active subscribers; unicast serves a single subscriber. Buffering, overflow, and subscriber-count policies must be configured explicitly.

A hot publisher with a subscriber but zero demand can also buffer, drop, or fail depending on the sink type and overflow strategy. Therefore check both subscription timing and demand, and monitor buffer/drop metrics if supported by the source.

## 9. Layer-by-Layer Checks When Data Is Still Missing

After confirming subscription and demand, check the remaining layers in order:

1. **Was the handler invoked?** Log route and input on the server.
2. **Did the route match?** Compare the client-sent route with `@MessageMapping`, including prefix and case sensitivity.
3. **Did the server publisher get subscribed to?** Place doOnSubscribe in the handler and service.
4. **Does the server have demand?** Place doOnRequest and inspect initial Request N / REQUEST_N.
5. **Is the source emitting?** Place doOnNext right after the source, before filter/map.
6. **Was there a terminal signal?** Check doOnComplete, doOnError, doOnCancel, and doFinally.
7. **Can the codec decode?** Check data MIME type, serializer, and decode errors.
8. **Is the connection alive?** Check SETUP, keepalive, WebSocket/TCP, reconnect, and connection close.

Do not assume a codec error just because the client sees no items. Codecs usually throw decode errors; a subscriber that has not issued demand may produce no payloads to decode at all.

## 10. Testing Demand with StepVerifier

StepVerifier can subscribe to a Publisher with initial demand of 0, then issue explicit requests to verify flow control.

Example using the reactor-test library in test scope:

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReadingStreamTest {

    @Test
    void emitsOnlyAfterDemandAndCompletes() {
        Flux<String> readings = Flux.just("r1", "r2", "r3");

        StepVerifier.create(readings, 0)
                .thenRequest(2)
                .expectNext("r1", "r2")
                .thenRequest(1)
                .expectNext("r3")
                .expectComplete()
                .verify(Duration.ofSeconds(3));
    }
}
~~~

This test verifies:

- StepVerifier subscribed yet started with 0 demand.
- The first two items were only requested when thenRequest(2) ran.
- The third item was only requested after thenRequest(1).
- The Publisher completed after emitting all three items.

You can also test cancellation:

~~~java
StepVerifier.create(readingService.stream("sensor-17"), 0)
        .thenRequest(1)
        .expectNextCount(1)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
~~~

When running integration tests against real RSocket, also observe server logs to confirm demand propagates over the protocol. StepVerifier unit tests only exercise the publisher within the JVM; they do not prove transport or both RSocket endpoints are configured properly.

## 11. Symptom and Resolution Matrix

| Symptom | Possible cause | How to verify | Fix |
|---|---|---|---|
| No logs from pipeline | Not subscribed | Check doOnSubscribe | Call subscribe or return Publisher to framework |
| Subscribed, yet no doOnRequest | Custom Subscriber has not requested | Log hookOnSubscribe and doOnRequest | Call request(n) with positive n |
| A few items arrive then stop | Demand exhausted | Compare total requests with onNext count | Request more after finishing processing |
| Server never runs handler | Request not sent or wrong route | Log client route and server handler | Fix route/connection, verify subscription |
| Server sees doOnNext, client does not | Demand, transport, or decode error | Check REQUEST_N, ERROR, and codecs | Restore demand or fix MIME/serializer |
| Upstream has items, downstream empty | Filter/skip/distinct removes data | Log before and after operators | Fix predicate or operator order |
| Late subscriber misses events | Hot source without replay | Check emit vs. subscribe timestamps | Use replay or cursor-based event storage |
| Stream stops right after opening | Cancelled/disposed or take(0) | Log doOnCancel/doFinally | Fix lifecycle and terminating operators |
| Server handler runs, client receives nothing | Handler subscribed manually and returned void | Check handler return type | Return Flux/Mono directly |
| Channel works in one direction only | Demand for reverse direction not granted | Inspect REQUEST_N in each direction | Grant demand for the sending direction |

## 12. Production Troubleshooting Procedure

When receiving a "stream has no data" report, collect evidence in this order:

1. Record route, interaction model, and connection ID.
2. Verify the client subscribed via doOnSubscribe logs.
3. Verify the Subscriber issued demand via doOnRequest logs.
4. If demand is finite, compare total granted credits against received item count.
5. Check whether the server handler was invoked and its publisher subscribed to.
6. Place doOnNext logs before/after operators to locate where items disappear.
7. Check terminal signals: complete, error, or cancel.
8. If client/server logs disagree, inspect RSocket frames and transport.
9. Once the cause is identified, add a demand-controlled regression test.

Avoid setting demand to unbounded as a default fix. Doing so can hide Subscriber bugs and increase memory usage or processing load. Only use unbounded demand when the consumer can truly sustain the source's emission rate.

## 13. Pre-Conclusion Checklist Before Blaming the Server

- [ ] Client constructs the right route and interaction model.
- [ ] Publisher has been subscribed to.
- [ ] Subscriber is not cancelled or disposed immediately after subscribing.
- [ ] Subscriber called request(n) with n greater than 0.
- [ ] Demand is not exhausted or has been replenished.
- [ ] Server handler returns Flux/Mono rather than subscribing manually and returning void.
- [ ] Server publisher is subscribed to and has demand.
- [ ] Data source actually produces items during the test window.
- [ ] Filter, skip, take, next, and error fallbacks do not discard all data.
- [ ] Hot publisher did not emit events before subscribing or has appropriate replay.
- [ ] For request-channel, demand in both directions has been checked.
- [ ] No ERROR, CANCEL, COMPLETE, or connection close went unnoticed.
- [ ] Integration tests verify initial demand and REQUEST_N.

## Conclusion

Missing data from an RSocket stream can result from an unsubscribed publisher or a Subscriber that has not issued demand. Subscribing establishes the link between Publisher and Subscriber; request(n) permits the Publisher to emit a specific number of items. RSocket conveys demand via initial Request N and REQUEST_N, so when credits run out, the Responder must wait for the requester to grant more. In Spring RSocket, return Flux directly from `@MessageMapping` so the framework manages subscription and cancellation. When diagnosing, observe subscribe, request, next, and terminal signals before moving on to route, codec, or transport checks.

## References

- [RSocket Protocol – REQUEST_STREAM, REQUEST_CHANNEL and REQUEST_N](https://rsocket.io/about/protocol/)
- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference – Subscribe and Demand](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html)
- [Project Reactor Reference – Backpressure and Ways to Reshape Requests](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html)
- [Reactive Streams JVM Specification](https://github.com/reactive-streams/reactive-streams-jvm)
