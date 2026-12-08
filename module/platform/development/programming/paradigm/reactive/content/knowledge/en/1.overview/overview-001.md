# Overview

## What is reactive programming and the problem of change over time

In the **REACTIVE_PROGRAMMING** module, we learn how to model asynchronous data and events into streams that can be composed, transformed, and controlled. Reactive programming is a way of organizing programs around values or events that appear over time: when new data arrives, the declared processing steps continue executing and forward the results to consumers.

This idea is useful when an application does not merely read a single value at one point in time. Stock prices change continuously, order statuses are updated across multiple steps, sensors send data periodically, or multiple services return results at different times. Instead of repeatedly asking "is there new data yet?" and manually managing multiple callbacks, we can describe a pipeline that reacts to each incoming signal.

### 1. The problem of data changing over time

Imagine an order-tracking application. The initial status might be **CREATED**, then transition sequentially to **PAID**, **PACKING**, **SHIPPED**, and **DELIVERED**. If the program only fetches an order record at the moment the user opens the page, it only sees a snapshot of the status. When the status changes, the UI or related services need to receive the updated information.

There are several familiar approaches:

| Approach | Difficulty when data changes continuously |
| --- | --- |
| Polling: querying the data source periodically | May poll too frequently, creating unnecessary load; or poll too infrequently, causing delayed updates |
| Nested callbacks | Control flow becomes hard to read when multiple asynchronous tasks depend on one another; error handling and cancellation easily become scattered |
| Creating one thread per task | Can consume significant resources as the number of concurrent connections or tasks increases |
| Self-managed queues | Must manually decide memory limits, processing order, how to react when the receiver is slow, and how to propagate errors |

Reactive programming provides a unified model for representing sequences of data, describing processing steps, and defining how consumers receive signals. This model does not automatically solve every load or concurrency problem; it provides contracts and tools so that we can handle those problems explicitly.

### 2. Thinking in data streams

A stream is a sequence of elements that may appear over time. A stream can be finite, such as the result list of a query, or long-lived and continuous, such as sensor events. Each element can be transformed, filtered, combined with other streams, or forwarded to a consuming component.

A pipeline typically has three parts:

1. **Data source** produces elements or events.
2. **Operators** transform, filter, combine, or coordinate the stream.
3. **Subscriber** receives results and performs actions at the endpoint.

For example, a price-monitoring pipeline can read updates, ignore prices that do not exceed a threshold, convert elements into an appropriate format, and then send notifications. The steps describe what needs to be done; the reactive library coordinates signal delivery when data arrives.

In Reactor, many pipelines are only described when we call operators. Subscribing activates consumption for cold publishers such as **Flux.fromIterable** or **Mono.fromCallable**. A hot publisher can emit events independently of individual subscribers; a late subscriber might miss previously emitted events. Therefore, it is necessary to understand the lifecycle of a data source before choosing how to share or subscribe to it.

### 3. Example: reacting to price updates

The Project Reactor library provides **Flux** to represent a stream of zero to many elements. The example below simulates five price updates, one per second, and then keeps only the updates exceeding a threshold:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

import reactor.core.publisher.Flux;

record PriceUpdate(String symbol, BigDecimal price, Instant observedAt) {}

Flux<PriceUpdate> priceChanges =
    Flux.interval(Duration.ofSeconds(1))
        .map(index -> new PriceUpdate(
            "ACME",
            new BigDecimal("100.00").add(
                new BigDecimal("0.25").multiply(BigDecimal.valueOf(index))
            ),
            Instant.now()
        ))
        .take(5)
        .filter(update ->
            update.price().compareTo(new BigDecimal("100.50")) > 0
        );

priceChanges.subscribe(
    update -> System.out.println(
        update.symbol() + ": " + update.price() + " at " + update.observedAt()
    ),
    error -> System.err.println("Data source error: " + error.getMessage()),
    () -> System.out.println("Received all simulated data")
);
~~~

In this example, **Flux.interval** emits a sequence index periodically. **map** converts each number into a price update object, **take(5)** limits the source to five elements, and **filter** keeps only prices greater than **100.50**. Finally, **subscribe** provides handlers for elements, errors, and the completion signal.

The example uses a Java **record** (Java 16 and above) to keep the data declaration concise. In real applications, the price source typically comes from a message broker, WebSocket, or an external service rather than **Flux.interval**. We also usually return **Flux<PriceUpdate>** from the service layer so the caller decides when to subscribe and how to handle results, instead of calling **subscribe** arbitrarily inside every method.

### 4. Publisher, Subscriber, and the Reactive Streams contract

Reactive Streams is a specification for asynchronous stream processing with demand control. This specification defines roles and signals so that publishers and subscribers coordinate with one another:

| Component | Responsibility |
| --- | --- |
| **Publisher<T>** | Provides a sequence of signals containing elements of type **T** |
| **Subscriber<T>** | Subscribes to receive signals and handles elements, errors, or completion |
| **Subscription** | Represents the subscription relationship; allows requesting a number of elements and canceling the subscription |

The basic sequence unfolds as follows:

1. The Subscriber calls **subscribe** on the publisher.
2. The Publisher calls **onSubscribe(subscription)** to provide the subscription object.
3. The Subscriber calls **subscription.request(n)** to request at most **n** elements.
4. The Publisher sends elements via **onNext(value)** according to the requested demand.
5. When finished, the publisher sends one terminal signal: **onComplete()** or **onError(error)**.

The Subscriber can call **cancel()** to cancel the subscription. After a terminal signal, the publisher does not send any further data signals for that subscription. A valid subscription must receive a positive request count; requesting **Long.MAX_VALUE** expresses unbounded demand.

This contract decouples data production from the rate at which the receiver is ready to process it. This is the foundation for building backpressure.

### 5. Backpressure: when the receiver is slower than the emitter

Suppose a service emits 20,000 events per second, while the subscriber can only process 2,000 events per second. If every event is placed into an unbounded queue, memory can grow continuously and eventually make the application unstable.

Backpressure is the mechanism by which the subscriber informs the publisher how many elements it wants to receive through **request(n)**. The publisher respects that demand instead of sending arbitrarily. Once the subscriber finishes processing a portion, it can request more.

Backpressure does not mean every data source can be slowed down. A device or external system may not support reducing its emission rate. In that case, the pipeline needs an appropriate policy, such as:

- **Buffer** a bounded number of elements to absorb short-term mismatches.
- **Drop** elements when no more can be accepted and dropping data is permitted by business rules.
- **Latest** keeps only the most recent value when intermediate values are no longer important.
- **Error** terminates the pipeline when limits are exceeded instead of silently consuming more resources.

Which policy to choose depends on the meaning of the data. Dropping an old sensor sample may be acceptable; dropping a payment event or an order state transition is usually unacceptable. Therefore, completeness, ordering, and latency requirements must be clearly identified before configuring backpressure.

### 6. Mono and Flux in Project Reactor

Project Reactor is a popular reactive library in the Java ecosystem. The library's two primary data types are:

| Type | Number of elements | Usage examples |
| --- | --- | --- |
| **Mono<T>** | Zero or one element | Finding an order, saving a record, receiving a single result |
| **Flux<T>** | Zero, one, or many elements | Tracking order events, reading multiple records, receiving an update stream |

Both **Mono<T>** and **Flux<T>** implement the **Publisher** contract, so they can use the concepts of subscriber, subscription, and backpressure. Examples of method signatures:

~~~java
Mono<Order> findOrder(OrderId id);

Flux<OrderEvent> watchOrder(OrderId id);
~~~

**Mono.empty()** represents completing without emitting a value; **Mono<Void>** is commonly used when we only care whether an operation completes or fails. **Flux.empty()** is a stream that completes immediately with no elements. Choosing **Mono** or **Flux** allows method signatures to clearly express the cardinality of results a caller can receive.

**Flux** should not be confused with **java.util.stream.Stream**. Java Stream primarily describes processing over a pull-based data source, usually finite and running on the calling thread. **Flux** and **Mono** follow Reactive Streams, supporting asynchronous signals and demand control. Both models may share operators like **map** or **filter**, but their execution contracts and lifecycles differ.

### 7. Asynchrony, schedulers, and error handling

Reactive and asynchronous are related, but not synonymous. A reactive pipeline can execute synchronously if the source and operators run on the current thread. A scheduler determines where a portion of work executes; switching schedulers does not automatically turn a blocking operation into a non-blocking one.

In Reactor, several commonly used schedulers are:

- **Schedulers.parallel()** is suitable for short, CPU-intensive computational tasks.
- **Schedulers.boundedElastic()** is suitable when isolating blocking calls or legacy APIs that lack an asynchronous version.
- **Schedulers.single()** runs work on a shared sequential thread.

**subscribeOn** affects where the subscription and upstream source begin executing. **publishOn** switches execution for downstream operators from the point where it is placed. Schedulers should only be switched for a clear reason; excessive thread switching makes pipelines harder to trace and can add scheduling overhead.

In a reactive pipeline, errors propagate as **onError** signals and typically terminate the current sequence. We can use **onErrorReturn** to substitute a fallback value, **onErrorResume** to switch to another publisher, or **retry**/**retryWhen** for retryable operations. Retries need bounds and consideration of operation idempotency; infinitely retrying a write request can cause repeated side effects.

Tests should also verify signals, ordering, and completion timing rather than checking only a returned value. Reactor provides **StepVerifier** in the **reactor-test** module:

~~~java
StepVerifier.create(
        Flux.just(10, 20, 30)
            .map(value -> value / 10)
            .filter(value -> value > 1)
    )
    .expectNext(2, 3)
    .verifyComplete();
~~~

The test verifies that the pipeline emits **2** and **3** in order, and then completes. For sources depending on time or schedulers, Reactor's virtual time testing tools can be used to avoid waiting in real time in every test.

### 8. When should reactive programming be used?

Reactive programming is generally a good fit when an application handles high concurrent I/O, consumes event streams, combines multiple asynchronous sources, or needs rate regulation between producers and consumers. Pipelines also help express sequential data transformation steps in a uniform structure.

This model comes with learning and operational costs: you must understand subscription lifecycles, how errors propagate, schedulers, context, and backpressure. A simple synchronous task with little I/O may be more readable when written in an imperative style. Therefore, choose reactive when the characteristics of the data stream and concurrency level create clear benefits, not merely to use a new API.

When reading or designing a pipeline, ask yourself:

- Does the source emit one result, many results, or a continuous stream?
- Is the source cold or hot, and at what point do subscribers subscribe?
- How does the receiver request data according to demand?
- What happens if the receiver is slow, the source errors, or the subscriber cancels the subscription?
- Which parts need to run on a different scheduler, and which parts might be blocking?
- Can signal ordering, errors, and completion be tested deterministically?

This forms the foundation for subsequent sections of the module: deeply understanding the Reactive Streams Publisher–Subscriber contract and backpressure; practicing with **Mono**, **Flux**, and combining operators; controlling schedulers; handling errors; and testing pipelines in the Java ecosystem.
