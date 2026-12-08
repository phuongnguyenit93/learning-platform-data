# Data streams, events, signals, and foundational terminology

Reactive Programming organizes programs around streams of data and events that may appear over time. Instead of always calling a function, waiting for the result, and then calling the next function, the application describes how data is emitted, transformed, combined, and consumed when ready. In Java, Reactor provides `Mono` and `Flux`; Reactive Streams defines the exchange contract between `Publisher` and `Subscriber`, including the mechanism by which a subscriber regulates the amount of data to receive via backpressure.

To read and design a reactive pipeline, it is necessary to distinguish three closely related but non-synonymous concepts: a **data stream** is a sequence of values flowing through a program; an **event** describes something that has happened or a meaningful change; a **signal** is a protocol message sent by a publisher to a subscriber to deliver data or report stream status. Grasping these concepts helps build an understanding of `Mono`, `Flux`, subscription lifecycle, demand, completion, and errors before using complex operators.

## 1. What is a data stream?

A data stream is a sequence of elements observed in the order they are emitted. Elements may be sensor readings, records read from a database, messages from a message broker, the result of an HTTP call, order status changes, or downloaded chunks of data. A stream may be finite and terminate, or remain continuous over a long period.

For example, a service receiving order status change events might observe the sequence:

```text
OrderCreated -> PaymentReceived -> OrderPacked -> OrderShipped
```

Each element arrives at a point in time. The consumer can process an element as soon as it is received, instead of waiting for the entire sequence to finish. A data stream also does not have to contain business events; it may simply consist of numeric values, lines of text, bytes, or query results.

In Reactive Programming, a stream is typically represented by a `Publisher<T>`. A publisher can emit zero, one, or many values of type `T`, and then terminate normally or terminate with an error. A subscriber subscribes to receive values and lifecycle signals from the publisher. A stream is not merely a collection traversed with a loop: it can be produced over time, be influenced by demand, be canceled, and continue emitting while the program performs other work.

### Finite streams and continuous streams

| Characteristic | Finite stream | Continuous stream |
| --- | --- | --- |
| Number of elements | Has a defined or reachable endpoint | Can continue indefinitely |
| Examples | Search result list, reading a file, querying a page of data | Order events, telemetry, price updates, live notifications |
| Terminal signal | Typically emits `onComplete` after the last element | Only terminates when the source completes, errors, or is canceled |
| Consumption pattern | Can process to completion and aggregate | Typically processes element by element and manages consumption rate |

A `Flux` can represent both kinds. Using `Flux` does not automatically imply continuous data; `Flux.range(1, 5)` is a finite stream, whereas an event source from a broker may operate over a long duration.

## 2. Distinguishing data, events, and signals

These three concepts frequently appear together in a pipeline, yet answer different questions.

- **Data:** the value being transmitted and processed, such as an `Order`, `42`, a log line, or a chunk of bytes.
- **Event:** something that has occurred and is meaningful to the business domain or system, such as `OrderCreated`, `PaymentFailed`, or `TemperatureExceeded`.
- **Signal:** a reactive protocol message indicating that a new value is available, the stream has completed, the stream encountered an error, or a subscriber has been subscribed.

For example, `OrderCreated` is data represented by an event object. When the publisher emits that object, the subscriber receives an `onNext(orderCreated)` signal. When there are no more orders to emit, the publisher may send `onComplete`. `onComplete` is a lifecycle signal, not a business event like `OrderShipped`.

In event-driven architecture, an event typically expresses a change that has occurred and may interest multiple components. Reactive Streams provides a way to transport elements and coordinate their consumption. The two approaches can work together: a `Flux<DomainEvent>` can carry business events, while Reactive Streams governs how those events are delivered to subscribers.

Not every element of a `Flux` should be called an event. A `Flux<Integer>` used for calculation may simply be a stream of values. Conversely, a business event can be stored in a database or transmitted through a message broker without using Reactor.

## 3. Signals in Reactive Streams

Reactive Streams defines a small protocol for publishers and subscribers to coordinate. After a subscriber subscribes, the publisher sends `onSubscribe` to provide a `Subscription`. The subscriber uses the subscription to request elements or cancel data reception. The publisher may then emit `onNext` data signals, or a terminal signal `onError` or `onComplete`.

### Key signals and operations

| Name | Direction | Meaning |
| --- | --- | --- |
| `onSubscribe(subscription)` | Publisher -> Subscriber | Notifies successful subscription and provides the subscription to control demand/cancellation |
| `request(n)` | Subscriber -> Subscription | Requests the publisher to emit at most `n` more elements according to demand |
| `onNext(value)` | Publisher -> Subscriber | Emits one data element |
| `onError(error)` | Publisher -> Subscriber | Terminates the stream due to an error and passes the error cause |
| `onComplete()` | Publisher -> Subscriber | Terminates the stream normally |
| `cancel()` | Subscriber -> Subscription | Cancels the subscription, asking the publisher to stop emitting data to that subscriber |

`request` and `cancel` are methods the subscriber calls on `Subscription`, not callbacks the publisher invokes on the subscriber. This distinction is important when reading logs or implementing a custom subscriber.

A simple lifecycle can be visualized as follows:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    participant Sub as Subscription
    P->>S: onSubscribe(subscription)
    S->>Sub: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    P->>S: onComplete()
```

If the publisher encounters an error, `onError(error)` is sent instead of `onComplete()`. If the subscriber calls `cancel()` before the stream finishes, the publisher is asked to stop emitting further elements for that subscription. Stopping an external task may depend on the data source's cancellation capability.

### Lifecycle rules to remember

1. `onSubscribe` is the first signal a subscriber receives for a subscription.
2. The publisher emits `onNext` only within the demand requested by the subscriber.
3. A subscription terminates with either `onComplete` or `onError`; these two terminal signals are mutually exclusive.
4. After a terminal signal, the publisher does not continue sending `onNext` for that subscription.
5. `request(n)` must use a positive `n`. Invalid requests, such as `request(0)` or a negative number, result in an error under the Reactive Streams contract.
6. Signals for a given subscription must be emitted serially, without concurrent overlapping calls to the same subscriber.

`cancel()` is not a terminal signal sent back to the subscriber. It is a cancellation request from the subscriber's side. After canceling, the subscriber no longer wants to receive data; however, depending on the source and timing, an I/O operation already dispatched might not be retractable.

## 4. Publisher, Subscriber, and Subscription

These three components form the foundation of Reactive Streams.

### Publisher

`Publisher<T>` is a source capable of emitting elements of type `T` to subscribers. A publisher can be created from existing values, a computation, callbacks, a message broker, or an I/O source. A publisher does not necessarily produce data immediately upon instantiation; many sources only begin work when a subscriber subscribes.

In Reactor, `Flux<T>` and `Mono<T>` implement the publisher role. A publisher can have multiple subscribers, though whether each subscriber receives the same data or an independent stream depends on the source characteristics and how subscriptions are shared.

### Subscriber

`Subscriber<T>` is the party receiving signals. It decides how much data it wants to receive via demand and can cancel when results are no longer needed. In an application, the subscriber is typically a web framework, a service continuing pipeline processing, or code registering a consumer.

A subscriber needs to handle all three possible outcomes: receiving values, normal completion, and errors. Providing only a callback for values without an appropriate error-handling policy may cause errors to be logged or handled by library defaults rather than according to desired business logic.

### Subscription

`Subscription` is the link granted by the publisher to the subscriber upon subscription. It provides two main operations: `request(n)` to regulate element count and `cancel()` to stop receiving data. Demand is cumulative; a new request adds to the number of elements the subscriber can still receive.

The example below uses Reactor's `BaseSubscriber` to request two initial elements, then request one additional element after each processing step:

```java
Flux.range(1, 5)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(2);
        }

        @Override
        protected void hookOnNext(Integer value) {
            System.out.println("Processed: " + value);
            request(1);
        }
    });
```

The subscriber will receive values `1` through `5` sequentially. The example illustrates demand control; in production code you must determine what happens if the operation in `hookOnNext` fails and when the subscriber should cancel. Reactor's simpler `subscribe` overloads typically request unbounded demand, so while convenient, they do not clearly illustrate per-element throttling.

## 5. Demand and backpressure

Demand is the number of elements a subscriber indicates it is ready to receive. Backpressure is the mechanism of propagating that demand backward from the consumer toward the publisher so the data emission rate does not exceed the consumption capacity declared by the subscriber.

Suppose a source generates 10,000 events per second while the consumer can only process 2,000 events per second. If data keeps getting pushed into an unbounded queue, memory can grow until the application crashes. With a backpressure-aware source, the subscriber can request data in batches or element by element, helping regulate the volume of in-flight data.

Backpressure does not mean the publisher can always slow down the underlying origin. A sensor device, library callback, or external event source may not support demand. When adapting such a source into a `Flux`, the adapter must choose a policy for slow consumers, such as bounded buffering, dropping elements, keeping only the latest value, or slowing the source if the protocol permits. Each choice has different consequences for data and business logic.

For instance, with temperature readings, keeping the latest value may suffice for a monitoring dashboard. With payment events, dropping an element could corrupt transaction state. Thus, backpressure must be paired with overflow policies, memory limits, and queue observability.

## 6. Mono and Flux in Reactor

Reactor provides two common publisher types to express expected element cardinality:

| Type | Number of elements | Use cases |
| --- | --- | --- |
| `Mono<T>` | Zero or one element | Finding a user, fetching configuration, saving an order and returning the result |
| `Flux<T>` | Zero, one, or many elements | List of records, event sequence, chunked data reads, or notification stream |

An important point is that both `Mono` and `Flux` can either complete or error. Having no value is not synonymous with an error:

```java
Mono<String> found = Mono.just("reactive");
Mono<String> missing = Mono.empty();
Mono<String> failed = Mono.error(new IllegalStateException("Data source error"));

Flux<Integer> values = Flux.range(1, 3);
Flux<Integer> noValues = Flux.empty();
```

`found` emits one `onNext` followed by `onComplete`. `missing` emits no `onNext` yet still emits `onComplete`. `failed` emits `onError` and does not complete normally. `values` emits three elements and completes; `noValues` completes without emitting any elements.

Therefore, `null` should not be used to represent absence in Reactive Streams. The contract forbids publishers from emitting `null` via `onNext`; use `Mono.empty()`, an appropriate wrapper type, or a domain event representing a not-found state.

## 7. Cold and hot streams

Cold and hot describe how a source shares data across multiple subscribers. These are concepts commonly used in reactive libraries, not two distinct signal types in the Reactive Streams protocol.

### Cold publisher

A cold publisher typically starts producing data independently for each subscriber. Each subscription can re-trigger the source and receive the sequence of values from the beginning. Example:

```java
Flux<Integer> numbers = Flux.range(1, 3);

numbers.subscribe(value -> System.out.println("A: " + value));
numbers.subscribe(value -> System.out.println("B: " + value));
```

Both subscribers A and B receive `1`, `2`, `3`. This suits sources that can regenerate results, such as a transformation over existing data or a call performed per subscriber. With I/O sources, re-subscribing may mean repeating the external call.

### Hot publisher

A hot publisher can emit data independently of when subscribers subscribe. Active subscribers observe the ongoing event stream together; late subscribers may miss already-emitted elements unless the source has a replay or retention mechanism.

Example using `Sinks.Many` to broadcast events to current subscribers:

```java
Sinks.Many<String> sink = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<String> events = sink.asFlux();
Disposable subscription = events.subscribe(System.out::println);

sink.tryEmitNext("OrderCreated");
sink.tryEmitNext("PaymentReceived");

subscription.dispose();
```

In the example, the sink is the shared source and `events` is the publisher that subscribers subscribe to. Multicast, replay, and buffer configurations determine which subscribers receive which elements and how slow consumers behave. Production code should check the return result of `tryEmitNext`, handle emission failures, and manage the subscription lifecycle.

Cold generally fits computations or sources that can be re-created for each subscriber. Hot generally fits live events shared among multiple components. Choose based on replay requirements, subscriber count, and the impact of missing events.

## 8. Synchronous, asynchronous, and signal emission timing

Reactive is frequently used for asynchronous processing, yet the two concepts are not synonymous. **Asynchronous** describes that the caller does not have to wait for an operation to finish in a blocking function-call style. **Reactive** additionally describes signal streams, publisher composition, subscription lifecycle, and demand/backpressure mechanisms.

A publisher can emit signals synchronously right on the thread calling `subscribe`, or emit signals asynchronously when network or timer data becomes ready. Simply seeing `Mono` or `Flux` in a method signature is not enough to conclude that code will execute on a different thread. In Reactor, many operators continue running on the thread emitting the signal until the pipeline encounters an appropriate scheduler boundary.

For example, `publishOn` and `subscribeOn` control where parts of a pipeline execute:

```java
Flux.range(1, 3)
    .map(this::cpuTransform)
    .publishOn(Schedulers.parallel())
    .map(this::formatResult)
    .subscribe(this::sendResult);
```

The example illustrates a scheduler boundary switching execution for steps following `publishOn`. `subscribeOn` is typically used to control where subscription starts and upstream initialization runs. A scheduler determines where work runs; it does not change the semantics of `onNext`, `onError`, or `onComplete`.

When combining multiple asynchronous sources, emission order can depend on when each source finishes. For instance, `flatMap` may process multiple inner publishers concurrently, so elements from child streams can interleave according to emission timing. If business logic requires preserving source order, choose an operator like `concatMap` or an appropriate coordination strategy. Do not infer business ordering solely from task subscription order.

## 9. Upstream, downstream, and operators

When reading a pipeline, **upstream** refers to the data-producing side, while **downstream** refers to the receiving and further-processing side. Operators are chained together; each operator takes an upstream publisher and returns a new publisher to downstream.

```java
Flux<Integer> result = Flux.range(1, 5)   // source: upstream
    .filter(number -> number % 2 == 1)   // keep odd numbers
    .map(number -> number * 10)          // transform elements
    .take(2);                            // limit number of elements
```

The result emits `10` and `30`, then completes. The subscriber at the end of the chain is downstream of the operators; `Flux.range` is the upstream source. When investigating errors or demand, referring to upstream/downstream clearly describes the direction signals are flowing.

Some basic operators:

| Operator | Effect |
| --- | --- |
| `map` | Synchronously transforms each value into another value |
| `filter` | Passes through only values satisfying a predicate |
| `flatMap` | Transforms each value into an inner publisher and merges results, potentially concurrently |
| `concatMap` | Processes inner publishers sequentially and preserves source order |
| `zip` | Combines values from multiple publishers when corresponding data is available |
| `take(n)` | Takes at most `n` elements and terminates consumption |
| `doOnNext` | Observes value signals for logging or metrics; not for replacing data transformations |

An operator constructs a new pipeline; it does not necessarily execute work immediately when called. In Reactor's common lazy model, subscription triggers data emission. Therefore, creating a `Flux` or `Mono` variable does not mean the source has been read or a request has been sent.

## 10. Errors and completion are part of the stream

A reactive pipeline has three basic outcomes: emit zero or more values and complete, emit an error, or remain ongoing without a terminal signal yet. An error is a terminal signal; after `onError`, that subscription stops emitting further values. To turn an error into another result or a fallback publisher, that policy must be expressed using operators.

```java
Flux<Integer> values = Flux.just(10, 5, 0)
    .map(number -> 100 / number)
    .onErrorResume(ArithmeticException.class, error -> Flux.just(-1));
```

In the example, dividing by `0` triggers an error. `onErrorResume` replaces the rest of the pipeline with a fallback publisher emitting `-1`, so the subscriber receives `10`, `20`, `-1`, and then completes. Normal completion should be distinguished from a recovered error: the downstream subscriber sees the replacement result and `onComplete`, while the original error was handled in the operator.

Observation operators such as `doOnError`, `doOnComplete`, and `doFinally` help record lifecycle events. `doFinally` can observe termination due to completion, error, or cancellation. Logging these signals helps determine why a pipeline ended, especially when a user request is canceled before the source finishes.

## 11. Foundational terminology table

| Term | Meaning in Reactive Programming |
| --- | --- |
| Data stream | Sequence of elements emitted over time |
| Event | Occurrence or change meaningful to a business domain or system |
| Signal | Protocol message carrying data or lifecycle state |
| Publisher | Source emitting elements to a subscriber |
| Subscriber | Party subscribing and receiving signals from a publisher |
| Subscription | Link enabling demand requests and subscription cancellation |
| Demand | Number of elements a subscriber is ready to receive |
| Backpressure | Mechanism regulating data emission according to consumption demand |
| Terminal signal | `onComplete` or `onError`, terminating the stream |
| Cancellation | Request to stop receiving data via `cancel()` |
| Cold publisher | Source that typically creates an independent stream per subscriber |
| Hot publisher | Source sharing an ongoing stream among subscribers |
| Operator | Operation that transforms, filters, or combines publishers |
| Upstream | The source side relative to a position in a pipeline |
| Downstream | The subsequent consumption side relative to a position in a pipeline |
| Scheduler | Mechanism determining where part of a pipeline executes |
| Context | Contextual data attached to reactive execution, such as tracing info |

## 12. Common misconceptions

- **Assuming `Flux` is always an infinite stream:** `Flux.range(1, 10)` is a finite stream. Element count and lifetime depend on the source.
- **Treating `onNext` as a business event:** `onNext` is a protocol signal carrying a value; that value may be a business event, a record, or ordinary data.
- **Treating `onComplete` as the last element:** this is a distinct terminal signal, not a value emitted via `onNext`.
- **Assuming `Mono.empty()` is an error:** this publisher completes normally without emitting a value.
- **Assuming `Mono`/`Flux` always run asynchronously on another thread:** a source may emit synchronously; schedulers and thread-switching boundaries must be configured or provided by a framework.
- **Assuming backpressure automatically solves all overload:** sources that do not support demand still require buffering, dropping, sampling, or other bounding policies.
- **Assuming every subscriber receives all events of a hot publisher:** late subscribers can miss previously emitted data if the source does not replay.
- **Assuming calling an operator means the pipeline has already executed:** in Reactor, pipelines are typically activated upon subscription.
- **Assuming canceling a subscription guarantees retracting every operation:** cancellation can only stop work that the source or adapter supports canceling.

## 13. Self-check understanding

Consider a `Flux<OrderEvent>` pipeline receiving order status changes. One subscriber displays the latest status on screen, while another subscriber writes history to a repository. When analyzing this design, you should be able to answer:

1. Is `OrderEvent` a data value or a Reactive Streams signal? It can be a data value carried inside an `onNext` signal.
2. What happens when the publisher finishes emitting all events? It sends `onComplete`; this is not an `OrderEvent`.
3. If a subscriber wants to process slower than the source, how does it throttle? It signals demand via `request(n)`; if the source does not support backpressure, the adapter needs a buffer or overflow policy.
4. When the UI subscriber closes its connection, what should happen? The framework can cancel the corresponding subscription; the publisher and source should release unnecessary work whenever possible.
5. If the history-saving subscriber errors, must the UI subscriber also error? That depends on whether the two subscribers share one pipeline or are separated and coordinated independently; errors and sharing policies need to be explicitly designed.

Once you can distinguish data streams, events, and signals; understand the `Publisher`–`Subscriber`–`Subscription` lifecycle; and grasp demand and backpressure, you have the foundation to read `Mono`/`Flux` pipelines. Operators, schedulers, error handling, and testing in subsequent sections all build upon these concepts.
