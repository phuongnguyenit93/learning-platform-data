# Reactive Programming and the Reactive Streams Signal Model

In the `INTEGRATION_REALTIME_RSOCKET` module, reactive programming is the foundation for building asynchronous, bidirectional, flow-controlled communication over TCP or WebSocket. When implementing Java clients and servers with Spring Boot, we typically work with `Mono`, `Flux`, and publishers/subscribers to represent single results or continuous streams of data. Understanding the Reactive Streams signal model helps us know when data is emitted, how many elements the receiver requests, how errors terminate a stream, and how unsubscribing affects a realtime session.

This lesson focuses on three ideas: thinking of data as a stream of events, the Reactive Streams signal contract, and the backpressure mechanism. This is the basis for understanding RSocket's request-response, fire-and-forget, request-stream, and request-channel models, as well as how to test them.

## 1. From Sequential Processing to Reactive Data Streams

In familiar sequential programming, a function typically receives input, processes it, and returns a result. If an operation needs to call a remote service, read a file, or query a database, the execution thread may have to wait for that operation to complete. When many event sources arrive continuously, manually organizing read loops, queues, callbacks, and state becomes complex.

Reactive programming models data and events as observable and transformable streams. A stream can emit one value, multiple values, or no value at all; it can also terminate normally or terminate with an error. Instead of requiring the program to pull each value synchronously, the consumer subscribes to receive data and reacts to the emitted signals.

For example, a temperature monitoring system can receive measurement samples over time. The data stream can be filtered to discard invalid samples, converted across units, grouped by time interval, and then sent to a monitoring UI. Each step is a transformation on the data stream:

```text
Sensor source
    -> validate sample
    -> convert unit
    -> filter by threshold
    -> send data to observer
```

The key point is that the data stream can continue to exist after a value has been processed. The consumer does not need to know in advance how many samples will arrive. This fits realtime data such as market prices, device status, notifications, or events in a collaborative session.

### Reactive Does Not Mean Multithreaded

A reactive pipeline can run synchronously on a single thread, asynchronously, or switch across multiple schedulers depending on the library and configuration. Reactive describes how data streams are represented, composed, and consumed; it does not automatically guarantee that every operator runs on its own thread.

Similarly, asynchronous does not automatically mean having backpressure. An asynchronous callback can still push data faster than the receiver can process it. Reactive Streams adds a demand-regulation contract so both sides coordinate emission rate and consumption rate.

Reactive programming should also not be equated with Reactive Systems. Reactive Systems is an architectural approach aimed at responsiveness, resilience, elasticity, and message-driven communication. Reactive Streams is a communication specification between stream-processing components on the JVM. They are related, but they address different layers of problems.

## 2. What Is Reactive Streams?

Reactive Streams is a specification for processing asynchronous data streams with non-blocking backpressure. The specification defines a small contract so different libraries and components can interoperate without depending on each library's internal implementation.

In the Java ecosystem, two commonly encountered sets of types should be distinguished:

- `org.reactivestreams`: the Reactive Streams interfaces widely used by Reactor and many reactive libraries on the JVM.
- `java.util.concurrent.Flow`: the set of interfaces introduced into the JDK in Java 9, with a model corresponding to Reactive Streams.

The core interfaces of Reactive Streams include:

| Component | Role |
| --- | --- |
| `Publisher<T>` | Source that emits elements of type `T`; accepts a `Subscriber` via `subscribe`. |
| `Subscriber<T>` | Consumer; receives the subscription, elements, error signal, or completion signal. |
| `Subscription` | Links a specific subscription; allows the consumer to request a number of elements and cancel the subscription. |
| `Processor<T, R>` | Both a `Subscriber<T>` and a `Publisher<R>`; receives data, transforms it, and emits new data. |

A `Publisher` can serve multiple subscribers. Each subscription has its own `Subscription`, so one subscriber's demand and cancellation state do not automatically change another subscriber's. How a publisher shares a source, replays data, or creates a new source depends on the implementation and library used.

## 3. Signal Lifecycle of a Subscription

A subscription begins when a subscriber calls `publisher.subscribe(subscriber)`. The publisher must provide a `Subscription` via `onSubscribe` before sending data signals or terminal signals. Then the subscriber uses the subscription to request data or cancel receiving data.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
```

In the diagram, the source has only three elements. The subscriber initially requests two elements, processes them, and then requests one more element. Once all elements of the finite source have been emitted, the publisher sends `onComplete`.

### Signals and Operations

| Name | Direction and Meaning |
| --- | --- |
| `onSubscribe(subscription)` | Called by the publisher on the subscriber to notify that the subscription is established and hand over subscription control. |
| `request(n)` | Called by the subscriber on `Subscription` to ask the publisher to emit at most `n` more elements. This is a demand-control operation, not a data element. |
| `onNext(value)` | Sent by the publisher to deliver one data element to the subscriber. Each emission consumes one unit of requested demand. |
| `onError(error)` | Sent by the publisher to notify that the subscription terminated due to an error. This is a terminal signal. |
| `onComplete()` | Sent by the publisher to notify that the source has completed normally. This is also a terminal signal. |
| `cancel()` | Called by the subscriber to request stopping the subscription and receiving no more data. |

`onError` and `onComplete` are mutually exclusive terminal outcomes: a subscription terminates in only one of these two ways. After a terminal signal, the publisher must not continue sending `onNext` for that subscription. For a single subscriber, `onNext` signals must be serialized; the publisher must not invoke multiple `onNext` calls concurrently, which would force the subscriber to handle competing callbacks.

`onComplete` and `onError` do not require consuming element demand. For example, a finite source can signal completion even when the subscriber has no remaining `onNext` demand. Demand only limits the number of data elements sent; it does not prevent the publisher from notifying that the source has terminated.

## 4. Backpressure: The Receiver Regulates the Emission Rate

Backpressure is the mechanism by which the consumer communicates its capacity to receive. Instead of letting the publisher emit unbounded data, the subscriber requests the number of elements it is ready to process using `Subscription.request(n)`.

Suppose a subscriber calls `request(5)`. The publisher can send at most five `onNext` signals based on that demand. If the subscriber has received three elements, it has two units of demand remaining. When it subsequently calls `request(4)`, total unfulfilled demand increases by four. Demand is cumulative; it is not a separate limit per call.

Some important practical rules:

1. `request(n)` must receive `n` greater than 0. Invalid requests, such as `request(0)` or a negative number, lead to an error signal under the Reactive Streams contract.
2. The publisher must not send more `onNext` signals than the total number of elements the subscriber has requested.
3. `request(Long.MAX_VALUE)` represents unbounded demand. This is convenient when you want to consume at the source's maximum rate, but it removes batch-level regulation on the subscriber side.
4. `cancel()` asks the publisher to stop emitting data for the subscription. Stopping may take time to propagate through asynchronous layers; applications should design resources and background tasks to react properly to cancellation.
5. Backpressure does not mean every queue is automatically bounded. An operator or adapter may buffer data; if the buffer is unbounded, the application still risks memory growth when the source rate exceeds the consumption rate.

Backpressure also does not necessarily physically slow down the source. For a source that cannot pause, an intermediate layer must choose an appropriate policy: bounded buffering, dropping elements, keeping the latest element, or signaling an error when a threshold is exceeded. The choice depends on the semantics of the data. For UI metrics, keeping the latest value can sometimes make sense; for financial transactions or control commands, silently dropping events may be unacceptable.

### Example: Requesting Data in Batches with Reactor

Reactor provides `Flux` for streams of 0 to many elements and `Mono` for results of at most one element. Both integrate with Reactive Streams. `BaseSubscriber` allows explicit demand control:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

public class DemandDemo {
    public static void main(String[] args) {
        Flux.range(1, 5)
            .map(number -> number * 10)
            .subscribe(new BaseSubscriber<Integer>() {
                private int receivedInBatch;

                @Override
                protected void hookOnSubscribe(Subscription subscription) {
                    request(2); // Start with at most two elements.
                }

                @Override
                protected void hookOnNext(Integer value) {
                    System.out.println("Received: " + value);
                    receivedInBatch++;

                    if (receivedInBatch == 2) {
                        receivedInBatch = 0;
                        request(2); // Request the next batch after finishing the current batch.
                    }
                }

                @Override
                protected void hookOnComplete() {
                    System.out.println("Source completed");
                }

                @Override
                protected void hookOnError(Throwable error) {
                    error.printStackTrace();
                }
            });
    }
}
```

The `Flux.range(1, 5)` source produces five numbers. The subscriber requests only two elements initially. Only after processing two elements does it request the next two. The last element is processed when the subscriber requests the third batch. This example illustrates demand regulation; in real applications, batch size should be based on processing time, memory capacity, and characteristics of the data source.

## 5. Transforming and Combining Data Streams with Reactor

In Spring Boot and RSocket applications, Reactor is typically the API layer developers interact with directly. Operators allow building a pipeline step by step:

```java
Flux<Reading> readings = sensorRepository.findReadings()
    .filter(Reading::isValid)
    .map(reading -> reading.withCelsius(reading.toCelsius()))
    .filter(reading -> reading.celsius() >= 40);
```

The pipeline above filters valid samples, converts temperature, and keeps only samples meeting the threshold. Each operator forms part of the processing chain. Chaining operators clearly describes how data is transformed before reaching the subscriber.

Some commonly used operators:

| Category | Example Operators | Purpose |
| --- | --- | --- |
| Transformation | `map`, `flatMap` | Transform an element or map it to another publisher. |
| Filtering | `filter`, `take`, `distinct` | Select matching elements, limit element count, or remove duplicates. |
| Combination | `zip`, `merge`, `concat` | Combine multiple sources according to timing and ordering rules. |
| Error handling | `onErrorResume`, `onErrorReturn`, `retry` | Switch to an alternate source, fallback value, or retry on error. |
| Flow control | `limitRate`, `onBackpressureBuffer`, `onBackpressureDrop`, `onBackpressureLatest` | Adjust how demand is requested or how data is handled when the source emits faster than the receiver. |

Backpressure-handling operators must be chosen according to business semantics. `onBackpressureBuffer` can hold pending elements, but requires setting a capacity limit and an overflow policy. `onBackpressureDrop` discards excess elements; `onBackpressureLatest` keeps the newest value. They are no substitute for defining which data is allowed to be lost.

### Cold and Hot Sources

A cold source generally starts generating or emitting data for each subscriber when the subscriber subscribes. For example, a data-reading pipeline may re-execute the source operation for each subscription. A hot source emits events over time independently of when individual subscribers join; a new subscriber may only see events emitted after it subscribes.

Sharing operators such as `share` or `replay` can change how multiple subscribers observe the same source. Therefore, when designing a realtime stream, you must clearly decide whether a new subscriber receives historical data or only new data, and whether one subscriber canceling affects the shared source.

### Errors and Cancellation Are Part of the Lifecycle

Errors in a pipeline are normally propagated as `onError`. `onErrorResume` can switch to an alternate source, while `retry` can resubscribe to the source after an error. Retrying is safe only when the operation can be executed repeatedly or already has deduplication in place. For example, automatically resending a non-idempotent write command can create duplicate records.

Cancellation also needs to be handled end-to-end. When a UI closes or a user leaves a monitoring session, the subscription should be canceled to stop unnecessary work. For sources backed by sockets, timers, or external resources, ensure cancellation releases the corresponding resources.

## 6. Reactive Streams in RSocket Interaction Models

RSocket provides different interaction models to represent data exchange between requester and responder. In Java, the RSocket API typically uses Reactor types to express result cardinality and the lifecycle of each interaction.

| RSocket Model | Common Java Result Type | Meaning |
| --- | --- | --- |
| Request-response | `Mono<Payload>` | Send one request and receive at most one response. |
| Fire-and-forget | `Mono<Void>` | Send a request without the requester waiting for a business response. The publisher completes according to the API send lifecycle; that alone does not prove business processing on the receiver has completed. |
| Request-stream | `Flux<Payload>` | Send one request and receive a response stream of multiple elements. |
| Request-channel | Input `Flux<Payload>` and output `Flux<Payload>` | Both sides can simultaneously send and receive data streams within the same interaction. |

`Mono` and `Flux` express data shape at the API level. Reactive Streams governs how a subscriber requests elements from a publisher. At the RSocket protocol layer, stream flow control is expressed using frames such as `REQUEST_N`, through which the requester advertises how many response elements it is ready to receive. When canceling a subscription, a `CANCEL` frame can be used to tell the peer to stop the corresponding stream.

With request-stream, the response receiver can request data in batches. With request-channel, each direction has its own data stream and demand; the sender must also respect the other side's capacity to receive. This is why backpressure is especially important for long-lived streams or high-rate data.

Do not confuse `Subscription.request(n)` with the RSocket request-response model. The word `request` in `request(n)` refers solely to the subscription operation of asking for `n` more elements. `request-response` is the name of an interaction model consisting of one request and at most one response.

### Example Request-Stream Endpoint in Spring Boot

A Spring controller can return a `Flux` to represent a sensor data stream:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class SensorRSocketController {
    private final SensorService sensorService;

    public SensorRSocketController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensor.readings")
    public Flux<Reading> readings(SensorQuery query) {
        return sensorService.readings(query)
            .filter(Reading::isValid);
    }
}
```

The requester can invoke the corresponding route and receive a `Flux`:

```java
Flux<Reading> stream = requester
    .route("sensor.readings")
    .data(query)
    .retrieveFlux(Reading.class);
```

`stream` is not yet a list loaded completely into memory; it represents a publisher that can be consumed on demand. When the subscriber processes slowly, RSocket and Reactive Streams backpressure mechanisms help regulate how many elements are sent. When the subscriber cancels—for instance, because the monitoring screen closed—cancellation can propagate upstream to stop related work.

In practice, the application also has to configure serialization, routing, TCP or WebSocket transport, security, and connection error handling. Reactive Streams solves the signal and element-demand contract; it does not automatically configure the rest of an RSocket system.

## 7. Testing Signals and Backpressure

You should not test only the final values of a pipeline. For reactive streams, you need to test element ordering, terminal signals, errors, demand, and cancellation. Reactor provides `StepVerifier` in the `reactor-test` library to simulate subscriber behavior.

Example verifying that the subscriber must request data before receiving `onNext`:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import org.junit.jupiter.api.Test;

class ReadingStreamTest {
    @Test
    void emitsValuesOnlyAfterDemand() {
        StepVerifier.create(Flux.range(1, 5), 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenRequest(3)
            .expectNext(3, 4, 5)
            .verifyComplete();
    }
}
```

The `0` argument instructs `StepVerifier` to start with zero demand. The first two elements are expected only after `thenRequest(2)`. Then the verifier requests the remaining three elements and confirms the source completes normally. This test approach catches pipelines that accidentally emit beyond demand or fail to terminate properly.

Other cases worth testing:

- The source emits an error and the subscriber receives `onError` properly.
- The subscriber cancels after a number of elements and the source stops corresponding work.
- The source emits faster than the receiver and the buffer, drop, or latest policy behaves as designed.
- Multiple subscribers subscribe to the same source and data sharing behaves as expected.
- Request-stream or request-channel handles cases cleanly when the requester cancels, the connection fails, or the other side ends the stream.

## 8. Common Design Mistakes

**Assuming asynchronous automatically means backpressure.** Asynchronous callbacks or queues can still accumulate data. You must check whether the publisher supports Reactive Streams and how intermediate adapters handle demand.

**Requesting unbounded demand everywhere.** Convenience `subscribe` overloads typically request unbounded data. This works for small or already controlled sources, but can overload the receiver when streams are large. Choose subscription styles and demand strategies based on actual processing capacity.

**Using unbounded buffers.** A buffer only shifts pressure from processing speed to memory. If the source stays consistently faster than the receiver, memory can grow until the application fails. Set limits, monitor queued item counts, and define behavior when full.

**Blocking the processing thread with `block()` or synchronous I/O.** Blocking an event-loop thread can degrade capacity for serving other requests. Keep pipelines asynchronous end-to-end or offload blocking work to an appropriate scheduler.

**Ignoring cancellation and error signals.** A stream with no remaining consumers can still hold resources if the source does not handle cancellation. An ignored error or unconditional retry can mask failures and cause repeated side effects.

**Equating `Mono` with a background thread.** `Mono` represents at most one element and a completion lifecycle; the type itself does not guarantee execution on another thread. Choosing a scheduler is a separate pipeline decision.

## 9. Thinking Process When Designing a Reactive Stream

When starting a realtime data stream, answer the following questions in order:

1. What data does the source emit, how many elements can it emit, and under what conditions does it terminate?
2. Does the receiver need a single result (`Mono`) or a stream of data (`Flux`)?
3. What is the receiver's maximum processing rate, and will it request data in batches or unbounded?
4. If the source is faster than the receiver, should data be buffered, dropped, replaced with the latest value, or fail the stream?
5. On error or cancellation, which resources must be released and which operations can be safely retried?
6. With RSocket, is the appropriate interaction request-response, fire-and-forget, request-stream, or request-channel? In which directions do both sides need flow control?

These answers determine the pipeline structure and the contract with the caller. They also help avoid only making a stream work in the normal case while lacking clear behavior when load increases, connections drop, or users stop receiving data.

## 10. Takeaways

- Reactive programming models data and events as streams that can be transformed and consumed via signals.
- Reactive Streams defines the `Publisher`, `Subscriber`, `Subscription`, and `Processor` contract for asynchronous streams with backpressure.
- `onSubscribe` establishes the subscription; `request(n)` expresses demand; `onNext` carries data; `onError` and `onComplete` terminate the stream; `cancel` requests stopping data delivery.
- Backpressure helps coordinate emission and consumption rates, but the application still must choose appropriate buffering or dropping policies.
- Reactor provides `Mono` and `Flux` to build pipelines; Spring Boot and RSocket use these types to represent single results or streams.
- In RSocket, request-stream and request-channel explicitly expose flow control needs; request-response is a single-result interaction model, whereas `request(n)` is the subscription operation to request more elements.
- Testing must cover data, errors, completion, demand, and cancellation to ensure the stream behaves properly under both high load and changing connections.
