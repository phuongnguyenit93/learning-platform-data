# Data Elements and Control Signals in a Stream

When observing a reactive stream, we usually focus on the values that the application receives: order numbers, temperatures, messages, or search results. However, a stream in Reactive Streams also has protocol signals so both sides can coordinate subscribing, requesting data, cancelling subscriptions, and terminating the stream.

Distinguishing these two groups helps read the behavior of a Publisher and Subscriber accurately:

- **Data elements** are values of type `T` emitted by the Publisher to the Subscriber via `onNext(value)`.
- **Control signals and operations** manage the subscription lifecycle and data demand, such as `onSubscribe`, `request(n)`, `cancel()`, `onError`, and `onComplete`.

Control operations are not data elements of the stream. They are part of the protocol that enables the stream to function properly, especially when emission rates and consumption rates differ.

## 1. A stream has both data and a protocol

Suppose a service emits new order codes. Codes such as `ORD-101`, `ORD-102`, and `ORD-103` are data. The Subscriber can process each code to update a screen or calculate the total number of orders.

However, before receiving data, the Subscriber needs to subscribe to the Publisher. The Publisher sends a Subscription so the Subscriber can request the number of elements it wants to receive. When it no longer needs more, the Subscriber can cancel the subscription. When the data source ends, the Publisher signals completion or an error.

Therefore, a reactive stream is not just a list of values. It also has a protocol for exchanging signals between the two sides:

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    participant U as Subscription

    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>U: request(2)
    P-->>S: onNext(ORD-101)
    P-->>S: onNext(ORD-102)
    S->>U: request(1)
    P-->>S: onNext(ORD-103)
    P-->>S: onComplete()
~~~

In the diagram, the three order codes are data elements. The subscription calls, data requests, and completion signal control how the Subscriber participates in the stream.

## 2. Components and signal directions

Reactive Streams for Java defines four main interfaces:

| Component | Role |
|---|---|
| `Publisher<T>` | Provides data to subscribed Subscribers. |
| `Subscriber<T>` | Receives data elements and lifecycle signals. |
| `Subscription` | Represents a single subscription; allows requesting data or cancelling the subscription. |
| `Processor<T, R>` | Acts as both a Subscriber receiving `T` and a Publisher emitting `R`. |

Signals and operations flow in two directions:

| Direction | Name | Meaning |
|---|---|---|
| Subscriber calls Publisher | `subscribe(subscriber)` | Initiates a subscription. |
| Publisher calls Subscriber | `onSubscribe(subscription)` | Signals that the subscription is established and hands the Subscription to the Subscriber. |
| Subscriber calls Subscription | `request(n)` | Signals demand to receive up to `n` additional elements. |
| Subscriber calls Subscription | `cancel()` | Requests to cancel the subscription and stop receiving data. |
| Publisher calls Subscriber | `onNext(value)` | Emits a data element of type `T`. |
| Publisher calls Subscriber | `onError(error)` | Terminates the stream with an error. |
| Publisher calls Subscriber | `onComplete()` | Terminates the stream normally. |

`subscribe` is the subscription method on the Publisher. Afterward, the Publisher calls `onSubscribe` to pass the Subscription to the Subscriber. The Subscriber uses this Subscription to call `request` or `cancel`.

Among the Subscriber's callbacks, `onNext` is the signal carrying a data element. `onSubscribe` is the protocol handshake step. `onError` and `onComplete` are the two terminal signals. In the opposite direction, `request` and `cancel` are control operations sent by the Subscriber through the Subscription.

## 3. Data elements are emitted via onNext

`onNext(T value)` carries a value of the Publisher's data type. For example, with `Flux<OrderEvent>`, each call to `onNext` delivers an `OrderEvent` to the Subscriber:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = eventSource.events();

events.subscribe(event -> {
    orderProjection.apply(event);
});
~~~

In this example, each `event` is a data element. The logic inside the lambda processes that value. The `subscribe(Consumer)` call is Reactor's convenient way to subscribe; it does not turn data elements into control signals.

Several important rules for data elements:

- Each `onNext(value)` call carries one element.
- `value` must not be `null` according to the Reactive Streams contract.
- The Publisher may only emit a number of elements consistent with the Subscriber's current demand.
- Signal calls for a single subscription must be emitted sequentially, without overlapping in a way that violates the contract.
- After a terminal signal `onComplete` or `onError`, the Publisher must not emit any further `onNext` for that subscription.

A data element can be a complex object, a string, a number, or a domain event. Reactive Streams does not dictate the content structure of `T`; the application determines the data type and business meaning.

## 4. Lifecycle signals and subscription control

### onSubscribe: the handshake step

The Publisher calls `onSubscribe(subscription)` to inform the Subscriber that a subscription has been created. This is the first callback the Publisher must invoke on the Subscriber for that subscription. The Subscriber can retain the Subscription to request data or unsubscribe later.

~~~java
import org.reactivestreams.Subscription;

@Override
public void onSubscribe(Subscription subscription) {
    this.subscription = subscription;
    subscription.request(5);
}
~~~

In the example, the Subscriber keeps a reference to the Subscription and requests five elements. Calling `request(5)` does not immediately emit five values inside the Subscriber; it notifies the amount of demand that the Publisher must respect when emitting data.

### request(n): signaling data demand

`request(n)` is the backpressure control operation. The parameter `n` indicates the number of additional elements the Subscriber can receive. If the Subscriber calls `request(5)`, the Publisher can emit up to five elements against that demand; the Publisher may emit fewer if the source ends early or data is not yet available.

Multiple request calls accumulate into the unsatisfied demand. For example, if the Subscriber requests two elements and then requests three more before receiving data, the total demand is five elements. `request(Long.MAX_VALUE)` is used to signal effectively unbounded demand.

Demand counts `onNext` emissions, not `onSubscribe`, `onError`, or `onComplete` signals. Terminal signals may be emitted when there are no more data elements to send, even if the Subscriber has not exhausted all requested demand.

`request(0)` or requesting a negative number violates the contract. The Publisher must signal an `IllegalArgumentException` via `onError`. Therefore, the Subscriber must request a positive number when it wants to receive elements.

### cancel(): requesting to stop receiving data

`cancel()` tells the Publisher that the Subscriber is no longer interested in the subscription. The Publisher must stop emitting signals for the cancelled subscription and release any releasable resources.

~~~java
subscription.cancel();
~~~

Cancelling a subscription is a one-way operation, with no dedicated confirmation callback like `onCancelled` in the Reactive Streams interfaces. The Subscriber should not wait for `onComplete` as confirmation of cancellation. Cancellation can also race with a signal currently being emitted; therefore, the application needs to be designed to handle subscription termination properly and not rely on instantaneous synchronous ordering across all underlying layers.

## 5. onError and onComplete: two ways a stream terminates

A subscription terminates with one of two signals:

- `onComplete()` signals that the Publisher has finished emitting data normally.
- `onError(Throwable error)` signals that the Publisher terminated due to an error.

These two signals are lifecycle signals, not data elements of type `T`. Once either signal is emitted, the subscription is in a terminal state and must not emit further `onNext` signals or a second terminal signal.

This means a stream does not need to emit data elements in order to terminate. For example:

~~~java
Flux<String> noValues = Flux.empty();
Mono<String> failed = Mono.error(new IllegalStateException("catalog unavailable"));
Mono<Void> completed = Mono.empty();
~~~

`Flux.empty()` completes without emitting `onNext`. `Mono.error(...)` terminates with `onError` without emitting a value. `Mono.empty()` also completes normally with no data elements. These are useful cases when an operation only indicates completion or failure.

In an application, both terminal signals can be observed to log or update state:

~~~java
events
    .doOnComplete(() -> log.info("Stream completed"))
    .doOnError(error -> log.warn("Stream terminated with error", error))
    .subscribe(this::handleEvent, this::handleError);
~~~

`doOnComplete` and `doOnError` are observation operators in Reactor. They do not replace the terminal signal and do not turn an error into data. If an error needs to be converted into a domain value, intentionally use error-handling operators such as `onErrorResume`.

## 6. Backpressure: relationship between data and demand

Backpressure is the mechanism that allows the Subscriber to control how many data elements the Publisher is permitted to emit. It separates two concerns:

- Whether the Publisher has data available to emit.
- Whether the Subscriber is requesting to receive more data.

Suppose a Subscriber only processes one element at a time. It can request one element upon subscribing, process that element, and only then request the next element. Thus, demand reflects the Subscriber's consumption capacity.

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

Flux<Integer> numbers = Flux.range(1, 3);

numbers.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        request(1);
    }
});
~~~

In the example, the Subscriber initially requests one element. Only after processing each value does the Subscriber call `request(1)` to signal it can accept one more element. With a synchronous source like `Flux.range`, emission can continue immediately upon the new request; the example does not imply each element is processed on a separate thread.

Backpressure is not a special data element inside `Flux<Integer>`. It is the protocol controlling how many `onNext` elements are allowed to be emitted. The Subscriber receives elements according to demand, while the Publisher is responsible for honoring that demand.

Backpressure should be distinguished from several other mechanisms:

| Mechanism | What does it control? | Example |
|---|---|---|
| Backpressure | Number of elements the Subscriber requests from the Publisher. | `request(10)` allows emitting up to 10 more elements. |
| Rate limiting | Rate of requests or emissions within a time interval. | Limiting an API to 100 requests per second. |
| Buffering | Temporarily holding elements when arrival rate and processing rate differ. | Buffering several events before processing. |
| Sampling / dropping | Selecting or discarding elements according to a policy. | Keeping only the latest temperature sample per second. |

A pipeline with backpressure may still use buffers or element-dropping policies in certain operators. Therefore, it is necessary to read the specific policy of the source and each operator when evaluating memory, latency, and potential data loss.

## 7. Observing data and signals in Project Reactor

Project Reactor provides operators to observe various points in a stream's lifecycle. They are useful for debugging, logging, or measuring pipeline behavior.

| Operator | What does it observe? |
|---|---|
| `doOnSubscribe` | A Subscriber subscribes and receives a Subscription. |
| `doOnRequest` | How many more elements the Subscriber requests. |
| `doOnNext` | A data element is emitted. |
| `doOnError` | The stream terminates due to an error. |
| `doOnComplete` | The stream completes normally. |
| `doOnCancel` | The subscription is cancelled. |
| `doFinally` | The terminal signal of the subscription, including completion, error, or cancellation. |

Example combining data observation with demand control:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

Flux<Integer> observed = Flux.range(1, 3)
    .doOnSubscribe(subscription -> log.info("Subscribed"))
    .doOnRequest(n -> log.info("Demand: {}", n))
    .doOnNext(value -> log.info("Data: {}", value))
    .doOnComplete(() -> log.info("Completed"))
    .doOnCancel(() -> log.info("Cancelled"));

observed.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        request(1);
    }
});
~~~

The hooks reveal two distinct groups of events: `doOnNext` observes data elements; `doOnRequest` and `doOnCancel` observe control operations. `doOnComplete` observes normal completion. If the Subscriber requests one element at a time as in the example, the demand log will show the requests occurring during consumption.

Observation operators should not be used to alter business logic or create hard-to-control side effects. They are suitable for logs, metrics, and diagnostics. Data processing should still reside in transformation operators such as `map`, `filter`, `flatMap`, or in the element-handling Subscriber.

## 8. Protocol rules to remember

Reactive Streams establishes rules so Publishers and Subscribers can coordinate safely:

1. Each subscription creates a Subscription. The Publisher calls `onSubscribe` before any other Subscriber callbacks for that subscription.
2. The Subscriber must receive the Subscription before it can request data through the Subscription.
3. The Publisher must not emit more elements than the demand received.
4. Signals for a single subscription must be emitted sequentially.
5. `onNext` must not carry `null`.
6. A subscription terminates with at most one of the two signals `onError` or `onComplete`.
7. After termination, the Publisher must not emit further elements or terminal signals for that subscription.
8. `cancel` asks the Publisher to stop emitting and release resources; the Subscriber does not need to wait for a separate cancellation confirmation signal.

These rules allow different libraries to exchange data streams under the same contract. When a library like Project Reactor implements Reactive Streams, the `Mono` and `Flux` types provide convenient APIs while the Publisher–Subscriber protocol continues to coordinate demand and the subscription lifecycle.

## 9. How to read a stream when debugging

When inspecting logs or a Java pipeline, identify the following in order:

- **What data is being emitted?** Look for type `T` and the `onNext` or `doOnNext` points.
- **When was the Subscription created?** Observe `subscribe` and `onSubscribe`.
- **How much data is the Subscriber requesting?** Look for `request(n)` calls or `doOnRequest`.
- **Who cancelled the subscription?** Look for `cancel` or `doOnCancel`; check the condition causing the stream to no longer be needed.
- **How did the stream terminate?** Distinguish `onComplete` from `onError` and inspect how the application handles errors.
- **Are any elements exceeding demand or appearing after termination?** This is a sign of a protocol violation that needs investigation in the Publisher or involved operator.

For example, if `doOnRequest` records increasing demand without any `doOnNext`, the source might not have data yet or might be waiting on I/O. If `doOnCancel` occurs when the user navigates to another screen, that may be a normal subscription lifecycle. If `onError` appears, determine whether the error is propagated, converted into data, or terminates the pipeline.

Distinguishing data elements from control signals helps accurately understand how a stream operates: data carries business content, while the control protocol determines when data is sent, how much the Subscriber can receive, and how the subscription ends. This is the foundation for reading `Mono` and `Flux` pipelines and understanding backpressure in Java applications.
