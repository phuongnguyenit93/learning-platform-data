# Representing a Sequence of Values Over Time

In reactive programming, data often arrives gradually over time: a sensor sends measurements, a service receives order notifications, or an application receives partial results from an external source. Instead of waiting to collect all values into a collection before processing, we can represent them as a **stream** and process each value as it is emitted.

This is the foundation of the stream model in REACTIVE_PROGRAMMING. This module covers working with asynchronous event streams, the Publisher–Subscriber contract and backpressure of Reactive Streams, and then practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in Java. To understand those mechanisms, we must first define what a stream represents, in what order values appear, and how time is associated with them.

## A stream is a time-ordered sequence of values

A stream can be visualized as a sequence of value emissions:

```text
Time:        t0       t1       t2       t3       --- continues ---
              |        |        |        |
Value:       v0       v1       v2       v3       ...
```

Each emission is commonly called an element or an event. We can model an observable stream as pairs `(timestamp, value)`: `(t0, v0)`, `(t1, v1)`, `(t2, v2)`. This representation highlights two components:

- **Value** indicates what was emitted, such as a temperature `25.4`, an order status `SHIPPED`, or a message.
- **Timestamp** indicates when the value is associated with. This may be the time the event occurred, the time the system received the event, or the time the pipeline processed it.

A stream usually has an observation order: the Subscriber receives signals in a sequence. However, reception order does not automatically prove business occurrence order. For example, a message may arrive late due to the network, so an event that occurred at 10:02 might be received after an event that occurred at 10:03. We need to preserve the business timestamp if event-time ordering matters.

A stream also does not necessarily hold all data in memory. It can emit each element as data becomes ready, continue over a long period, or have no natural ending point. Therefore, a stream should be viewed as a process of emitting data over time rather than assuming it is a pre-populated `List`.

## Important characteristics of a stream

When describing a data source, identify the following characteristics:

| Characteristic | Question to answer | Example |
|---|---|---|
| Value type | What type and meaning does each element have? | `Reading`, `OrderEvent`, `Long` |
| Order | Which order matters to the consumer? | Emission order, event sequence number, or business timestamp |
| Emission cadence | Do values appear regularly or event-driven? | One measurement per second or when order status changes |
| Cardinality | Is the stream finite or potentially infinite? | Results of a query or continuous sensor data |
| Termination | What causes the source to complete or fail? | End of file reached, device disconnected, access error |
| Consumption demand | How many elements can the receiver handle? | At most 20 elements currently requested or in flight |

These characteristics directly affect how a pipeline is built. A finite stream can complete normally; a continuous stream requires a stop, cancellation, or time-limit policy. A source emitting faster than the Subscriber can process needs appropriate throttling mechanisms. Important business ordering may require storing a sequence number or sorting by event time.

## Finite streams, continuous streams, and empty streams

A **finite** stream emits a certain number of elements and then completes. For example, a list of three order IDs or the results of a bounded query. A **continuous** stream can emit data over a long period without a predetermined completion time, such as sensor measurements or events from a trading system.

Project Reactor provides `Flux<T>` to represent a Publisher that can emit from zero to many elements. `Mono<T>` represents a Publisher that can emit zero or one element. Both can terminate with a completion or error signal; they are not collections holding pre-existing data.

```java
import reactor.core.publisher.Flux;

Flux<String> finite = Flux.just("created", "paid", "shipped");

Flux<String> empty = Flux.empty();

Flux<Long> ongoing = Flux.interval(java.time.Duration.ofSeconds(1));
```

`finite` emits three values and completes. `empty` emits no values and completes normally. `ongoing` emits counts on a timed cadence until cancelled or meeting an application-imposed termination condition. To turn a continuous source into a finite stream, we can limit the number of elements:

```java
Flux<Long> firstThreeTicks = Flux
    .interval(java.time.Duration.ofSeconds(1))
    .take(3);
```

One should not assume every stream completes. For long-lived event sources, a Subscriber may remain subscribed for the lifetime of a component; when the component stops, the subscription needs to be cancelled to stop receiving further data and release associated resources.

## Data values and lifecycle control signals

In Reactive Streams, a Publisher communicates with a Subscriber through signals. The key signals include:

1. `onSubscribe(subscription)`: the Publisher provides a Subscription so the Subscriber can request data or unsubscribe.
2. `onNext(value)`: emits a data element.
3. `onError(error)`: terminates the stream due to an error.
4. `onComplete()`: terminates the stream normally.

`onNext` carries the stream's data. `onError` and `onComplete` describe the terminal state. A stream can emit zero `onNext` signals and complete, or terminate with an error. After a terminal signal, the Publisher does not continue emitting elements for that subscription. The Subscriber can also call `cancel()` through the Subscription to indicate it no longer wants to receive signals.

Reactive Streams also defines a data request mechanism: the Subscriber calls `request(n)` to signal the number of elements it is ready to accept. This is the basis of backpressure. Emission cadence over time and consumption demand are related but not identical: the source can generate events by clock or external activity, while the Subscriber throttles the number of elements it requests. When designing a system, it is necessary to understand how the source and intermediate operators handle situations where emission rate exceeds consumption rate.

## Event time and processing time

In distributed systems, an event often has multiple timestamps. The two most common are:

- **Event time:** when the event actually occurred according to the business source's clock. For example, a device measured temperature at 10:00:05.
- **Processing time:** when the application processes the element. For example, the service received and processed that measurement at 10:00:08.

There may also be **ingestion time**, which is when an intermediate system records the event. The three timestamps can differ due to network latency, queues, skewed device clocks, or processing load. If calculations need to be based on when events occurred, carry the event time in the payload rather than only attaching the current time during processing.

For example, a sensor record can be modeled as follows:

```java
import java.time.Instant;

record SensorReading(
    long sequence,
    Instant occurredAt,
    double temperature
) {}
```

`sequence` helps identify the order assigned by the source; `occurredAt` records when the measurement occurred; `temperature` is the measured value. If the application wants to observe the ingestion time, a `receivedAt` field can be added when the message is received. Storing both helps distinguish late-arriving data from data that was actually generated late.

Do not use a wall clock such as `Instant.now()` to accurately measure execution durations. The system clock can be adjusted. For measuring durations within a process, use a monotonic clock such as `System.nanoTime()` or an appropriate elapsed-time operator. Business timestamps still require an interpretable time type such as `Instant`.

## Representing a time-based source with Flux

The following example generates three measurements spaced at a one-second cadence:

```java
import java.time.Duration;
import java.time.Instant;
import reactor.core.publisher.Flux;

record Reading(long sequence, Instant receivedAt, double temperature) {}

class SensorStream {
    Flux<Reading> readings() {
        return Flux.interval(Duration.ofSeconds(1))
            .take(3)
            .map(tick -> new Reading(
                tick,
                Instant.now(),
                24.0 + tick * 0.1
            ));
    }

    void start() {
        readings().subscribe(System.out::println);
    }
}
```

`Flux.interval` generates ticks over time; `take(3)` limits the source to three elements; `map` transforms each tick into a reading object. `receivedAt` in the example is created when the pipeline processes the tick, so it is the recording time in the application. In a real system, `occurredAt` should come from the device payload if the device provides the time the measurement occurred.

This example also illustrates an important characteristic: `Flux` describes how data is emitted when subscribed. Merely declaring the `readings` variable or calling a method that returns a `Flux` does not mean values have already been collected. Only when `subscribe` is called does consumption begin. With a time-based source, each subscription may initialize a separate emission schedule depending on the type of Publisher.

## Observing intervals between values

To understand the actual emission cadence, we can observe the elapsed time between elements. Reactor has the `elapsed()` operator to emit the time interval in milliseconds since the previous emission; for the first element, the interval is measured from when the subscription started.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux.just("A", "B", "C")
    .delayElements(Duration.ofMillis(200))
    .elapsed()
    .subscribe(tuple -> System.out.printf(
        "elapsed=%d ms, value=%s%n",
        tuple.getT1(),
        tuple.getT2()
    ));
```

`delayElements` slows down the emission of each element in the example; `elapsed` helps observe the intervals between emissions. Actual numbers may be larger than the configured value due to the scheduler, CPU load, and environment latency. Therefore, this is a way to observe emission cadence rather than a mechanism guaranteeing exact real-time timing.

## Emission order and business-time order

For a single subscription, Reactive Streams signals must be emitted sequentially, without overlapping in a way that violates the contract. However, when combining multiple independent Publishers, elements may interleave depending on when each source emits data. That order reflects when signals arrive at the pipeline, not necessarily the business order across sources.

For example, a system receives payment events and inventory events from two services. The inventory event might arrive before the payment event even though business rules require payment confirmation before shipping inventory. If business rules must be enforced, the application must rely on correlation IDs, sequence numbers, timestamps, or validated state; causality should not be inferred solely from callback order.

When source order must be preserved, choose an appropriate combination and processing approach. In Reactor, `concat` subscribes to and consumes sources sequentially; `merge` allows sources to interleave based on signal arrival time. Whichever operator is used, business order across multiple sources still needs to be explicitly represented in the data or processing rules.

## Common misconceptions

**Treating a stream like a list.** A list usually already holds its elements; a stream may not have emitted any elements yet, may emit infinitely, and can change over time. Do not collect an infinite source into memory.

**Assuming every stream is asynchronous.** A `Flux.just(1, 2, 3)` can emit synchronously directly on the thread calling `subscribe`. Using a Publisher type does not automatically create background threads or run in parallel. The scheduler and source characteristics determine where execution happens.

**Equating reception order with occurrence order.** Late-arriving events may carry an older event time than previously received events. Preserve timestamps and sequence numbers if logic depends on business order.

**Using processing time instead of event time.** Attaching `Instant.now()` during processing only tells when the application touched the data. If analysis by event occurrence time is needed, take the timestamp from the source and store the ingestion time separately.

**Forgetting the subscription lifecycle.** A continuous source can keep emitting until cancelled or an error occurs. The application must manage the Subscription and cancel when the component no longer needs data.

**Ignoring consumption rate.** A fast-emitting stream can put pressure on downstream steps. It is necessary to understand `request(n)`, backpressure, buffering, and concurrency limits at relevant boundaries; do not assume every source automatically throttles to match the Subscriber's demand.

## Self-check

1. What characteristics of a finite stream does a `Flux` that emits three order statuses and then completes exhibit?
2. A sensor generates an event at 10:00:05, but the service only processes it at 10:00:08. What do these two timestamps represent?
3. Why does `Flux.just("A", "B", "C")` not prove that the pipeline is running asynchronously?
4. A continuous event source needs to be stopped when the application shuts down. Which part of the Reactive Streams contract allows the Subscriber to stop receiving data?
5. When combining two independent Publishers with `merge`, why can signal order not replace business ordering rules?

Once you can describe the value type, ordering, emission cadence, event time, and lifecycle of a source, you have a sufficiently clear model to choose `Flux` or `Mono`, build pipelines, and process data arriving gradually over time in Java's reactive ecosystem.
