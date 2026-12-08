# Subscriber: Receiving Subscription, Data, and Terminal Signals

In Reactive Streams, the Subscriber is the component that consumes data from a Publisher. A Subscriber receives a Subscription, proactively requests the number of elements it wants to process, accepts each element via a callback, and ends with one of two signals: completion or error. Understanding this lifecycle properly is the foundation for using backpressure, stream cancellation, and error handling in Project Reactor.

This lesson belongs to the **Reactive Streams** chapter of the **REACTIVE_PROGRAMMING** module. The module focuses on asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism; learners will apply these concepts when working with Mono, Flux, operators, schedulers, error handling, and testing Java pipelines.

## Learning Objectives

After this lesson, you will be able to:

- Describe the order of callbacks that a Publisher sends to a Subscriber.
- Explain the role of a Subscription and how a Subscriber controls demand using request.
- Distinguish data signals from the two terminal signals onComplete and onError.
- Write a Subscriber compliant with the Reactive Streams contract that handles empty streams, streams with data, and error streams.
- Use Reactor's BaseSubscriber to control demand and cancel subscriptions.
- Identify common mistakes such as failing to request data, invalid requests, blocking inside callbacks, or continuing to process after a terminal signal.

## 1. Where Does Subscriber Fit in the Reactive Streams Contract?

Reactive Streams defines how components exchange asynchronous data with demand-throttling capability. The contract has four roles:

- **Publisher** is the data-emitting source. The Publisher provides the subscribe method for a Subscriber to register to receive data.
- **Subscriber** is the consuming side. It receives a Subscription, requests data, and implements how each signal is handled.
- **Subscription** is the control link between Publisher and Subscriber. It provides two primary operations: request(n) to request data and cancel() to cancel.
- **Processor** is both a Subscriber and a Publisher, capable of receiving data, transforming it, and emitting it onward.

A Publisher does not arbitrarily send unbounded data as soon as a Subscriber subscribes. After receiving the Subscription, the Subscriber decides how much data it is ready to receive by calling request(n). This mechanism allows both sides to coordinate according to consumption speed, rather than assuming the emitter is always faster than the receiver.

In Java, Reactive Streams defines its interfaces in the org.reactivestreams package. Java also includes the Flow interfaces in java.util.concurrent since Java 9 with the same communication model. The two interface sets have corresponding designs but are distinct Java types; when integrating libraries, you must use the exact types supported by that library's Publisher and Subscriber.

## 2. Lifecycle of Signals Received by a Subscriber

A typical subscription has the following signal sequence:

~~~text
Subscriber                 Publisher
    |                          |
    |-------- subscribe() ---->|
    |<------- onSubscribe -----|
    |                          |
    |-------- request(n) ----->|
    |<--------- onNext --------|  (0..n times, depending on data and demand)
    |<--------- onNext --------|
    |                          |
    |<------ onComplete -------|  or onError(error)
~~~

Important ordering:

1. The Subscriber calls subscribe on the Publisher.
2. The Publisher calls onSubscribe and passes a Subscription.
3. The Subscriber stores the Subscription and calls request(n) when ready to receive data.
4. The Publisher emits no more than the requested amount of data through onNext calls.
5. When no data remains, the Publisher calls onComplete; if a stream-terminating error occurs, the Publisher calls onError.

A stream may emit zero elements. For example, a Publisher representing an empty search result may call onSubscribe and then onComplete without calling onNext. If a stream fails right at the start, the Subscriber may receive onSubscribe and then onError without having received any elements.

The two terminal signals are mutually exclusive. A subscription terminates with either onComplete or onError, not both. After a terminal signal, the Publisher must not send any further onNext for that subscription. The Subscriber must treat this as the final boundary of the stream lifecycle.

## 3. onSubscribe: Receiving Control of the Subscription

onSubscribe is the first callback a Subscriber receives from a Publisher. The Subscription parameter allows the Subscriber to control data reception:

~~~java
@Override
public void onSubscribe(Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}
~~~

In this example, the Subscriber requests one element immediately upon subscription. Once that element is processed, the Subscriber can request the next one. If request is never called, the Subscriber generates no demand, so a protocol-compliant Publisher will not send onNext for that subscription.

Normally, the Subscriber needs to retain the Subscription so it can request more or cancel at the appropriate time. It should not hold multiple Subscriptions for the same Subscriber unless there is an explicit design for merging sources. A contract-compliant Publisher will send one Subscription for that subscription; if an unexpected Subscription is received in a defensive implementation, the Subscriber can cancel the extra Subscription.

You can call request right inside onSubscribe or after an element has been processed. The decision depends on processing capacity and how the application wants to throttle data.

## 4. request(n): Subscriber Proactively Throttles Data

request(n) indicates the number of additional elements the Subscriber is ready to receive. Demand accumulates on the Subscription:

- request(1) requests one additional element.
- request(10) requests ten additional elements.
- Multiple request calls add up to the total remaining demand.
- request(Long.MAX_VALUE) is commonly used to represent unbounded demand.

Suppose a Subscriber called request(5) and the Publisher emitted two elements. Remaining demand is three. If the Subscriber calls request(4), the new demand is seven. The Publisher may only send onNext within the limit of remaining demand.

request(0) or requesting a negative number is an invalid request. Under the Reactive Streams contract, the Publisher must signal an IllegalArgumentException via onError, unless the subscription has already been canceled or terminated according to the corresponding rules. Therefore, a Subscriber must always pass a positive number when it wants to receive data.

Demand does not mean the requested number of elements is guaranteed to arrive. A Publisher may have fewer elements than requested, may complete early, or may emit an error. The onComplete and onError signals do not wait for remaining demand; they announce the terminal state of the stream.

### Example: Processing Element by Element Then Requesting the Next

The following code illustrates a minimal Subscriber using the Reactive Streams API:

~~~java
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;

public final class LoggingSubscriber implements Subscriber<Integer> {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(Integer value) {
        System.out.println("Received: " + value);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
~~~

You can subscribe this Subscriber to a compatible Publisher, such as a Reactor Flux:

~~~java
import reactor.core.publisher.Flux;

Flux.range(1, 5)
    .subscribe(new LoggingSubscriber());
~~~

The Subscriber starts with request(1). After each onNext received, it processes the value and requests one more element. The Publisher emits at most one element per unit of new demand, until it finishes emitting the sequence and calls onComplete.

Because the example focuses on the protocol, it omits some defensive checks. In application code, ensure the Subscription is stored before use, handle concurrency safely if concurrent paths exist, and prevent callbacks from throwing unexpected exceptions. Also remember that calling request inside onNext can cause the Publisher to keep emitting synchronously depending on the implementation; overly heavy callback processing or deep nested call chains can impact performance.

## 5. onNext: Receiving and Processing an Element

Each time a Publisher emits an element, the Subscriber receives that element via onNext(T item). This callback is only invoked when corresponding demand exists and the stream has not terminated.

Work inside onNext typically includes:

- Validating or transforming input data.
- Updating consumption state.
- Forwarding data to the next processing step.
- Requesting more data if the Subscriber wants to continue.

A Subscriber should keep callbacks short and avoid performing long blocking I/O in onNext. In a reactive application, callbacks may run on an event loop or a scheduler chosen by the pipeline. A long blocking operation can occupy the processing thread and delay other events. If you need to perform heavy work or call a blocking API, design an appropriate scheduler boundary instead of arbitrarily blocking callbacks.

A Subscriber should also not directly mutate a shared data object without synchronization rules. Data may be shared with other components, and unsafe state updates can introduce race conditions.

Under the Reactive Streams contract, signals a Subscriber receives from a single subscription must be serialized: the Publisher must not invoke onNext, onError, or onComplete callbacks concurrently in an overlapping manner on that Subscriber. This helps the Subscriber process state sequentially. However, if the application itself shares Subscriber state with other threads, the application must still protect that shared state.

## 6. onComplete and onError: Two Ways a Stream Ends

### onComplete

onComplete notifies that the Publisher has finished emitting data normally. This callback takes no parameters:

~~~java
@Override
public void onComplete() {
    System.out.println("All data received");
    releaseResources();
}
~~~

onComplete can arrive after multiple onNext calls or immediately after onSubscribe if the Publisher is empty. The Subscriber should use this callback to finalize work, record a success state, and release resources it owns.

### onError

onError(Throwable error) notifies that the stream terminated due to an error:

~~~java
@Override
public void onError(Throwable error) {
    logger.error("Failed to process data stream", error);
    releaseResources();
}
~~~

onError is a terminal signal, not a temporary notice for the Subscriber to keep waiting for new data from the same subscription. After onError, the Publisher must not continue emitting onNext or onComplete for that subscription.

If business logic needs retries, switching to a fallback source, or replacing errors with default data, decide how to handle it in the pipeline before the final Subscriber receives the signal. In Reactor, operators such as retry, onErrorResume, and onErrorReturn can change how errors propagate downstream to the subscriber.

For example, a pipeline can turn an error into a fallback value:

~~~java
Flux<String> names =
    Flux.just("An", "Bình")
        .concatWith(Flux.error(
            new IllegalStateException("Data source failed")
        ))
        .onErrorResume(error -> Flux.just("Fallback data"));
~~~

With the pipeline above, the error is handled by onErrorResume. The Subscriber at the end of the pipeline will receive values from the replacement stream and its completion signal if it succeeds. The final Subscriber does not necessarily see the original onError because the operator converted the error into another stream.

### Do Not Confuse Business Errors with Terminal Signals

A value representing an unsuccessful business outcome is not necessarily an onError signal. For example, an element of type Result might contain a payment-declined status while the Publisher continues emitting other results. Only errors that terminate the stream should be represented by onError. Choose an appropriate data model so every business case is not turned into an infrastructure error.

## 7. cancel(): Stopping Reception of Further Data

A Subscriber calls cancel() on the Subscription when it no longer wants to receive data. Common scenarios include:

- The user leaves the screen monitoring the data.
- Current results are sufficient to complete the business task.
- An upstream request has timed out or been canceled.
- The Subscriber detects a state where continuing consumption is no longer meaningful.

Example:

~~~java
@Override
public void onNext(Integer value) {
    if (value >= 3) {
        subscription.cancel();
        return;
    }

    process(value);
    subscription.request(1);
}
~~~

Upon receiving a value reaching the threshold, the Subscriber cancels the Subscription and stops requesting further elements. cancel() is a control signal, not a successful completion signal. A Subscriber should not assume it will definitely receive onComplete after cancel; nor is the Publisher obligated to send a terminal callback to confirm cancellation.

Cancellation may not prevent a signal already in flight or an operation that has already begun. Therefore, processing code must be safe when work completes concurrently with cancellation. If work has side effects such as writing data or debiting money, separate business control mechanisms are required; cancel cannot automatically reverse side effects that have already occurred.

## 8. Controlling Demand with Reactor's BaseSubscriber

When using Project Reactor, you can extend BaseSubscriber to customize when request and cancel are called without implementing the entire Subscriber interface yourself:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

public class ControlledSubscriber extends BaseSubscriber<Integer> {

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        System.out.println("Subscribed");
        request(2);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Processing: " + value);

        if (value == 5) {
            cancel();
            return;
        }

        request(1);
    }

    @Override
    protected void hookOnComplete() {
        System.out.println("Source completed");
    }

    @Override
    protected void hookOnError(Throwable error) {
        System.err.println("Source emitted error: " + error.getMessage());
    }
}
~~~

Subscribing:

~~~java
Flux.range(1, 10)
    .subscribe(new ControlledSubscriber());
~~~

The Subscriber starts with a demand of two elements. Each time it processes an element other than five, it requests one additional element. When it receives five, it cancels the subscription. Thus, subsequent values are no longer requested. Because cancellation is an asynchronous control operation, do not rely on the Publisher always stopping instantaneously at the exact boundary of the running callback.

BaseSubscriber helps write demand-driven consumption logic, but does not replace understanding the protocol. If you simply need to process all elements with unbounded demand, Reactor's simple subscribe overloads are usually more suitable. Only use a custom subscriber when there are genuine requirements on consumption rate, batch limits, or cancellation conditions.

## 9. Demand in a Pipeline with Multiple Operators

In Reactor, the final Subscriber does not necessarily request each element directly from the original source. Between the Subscriber and Publisher there may be multiple operators such as map, filter, buffer, flatMap, or publishOn. These operators can transform how demand propagates upstream, buffer some elements, or prefetch data for efficient processing.

Example:

~~~java
Flux.range(1, 100)
    .filter(number -> number % 2 == 0)
    .map(number -> number * 10)
    .buffer(5)
    .subscribe(
        batch -> System.out.println("Batch: " + batch),
        error -> System.err.println("Error: " + error),
        () -> System.out.println("Completed")
    );
~~~

The final Subscriber receives batches of up to five values that passed filter and map. The subscriber's demand is coordinated across operators; it does not mean the initial source only emits exactly five integers per request(1) at the end of the pipeline. Filter may need to read multiple source elements to produce one output element, while buffer collects multiple elements into one output element.

Therefore, when analyzing backpressure, you need to examine the whole pipeline and the prefetch/buffering policies of the operators, rather than looking only at the request count on the final Subscriber. An operator may have an internal queue; if data is pushed faster than processing speed and the queue is uncontrolled, memory usage can still grow high.

## 10. Rules and Common Mistakes

| Situation | Contract-Compliant Behavior | How the Subscriber Should Handle It |
|---|---|---|
| Not calling request | No demand means no onNext | Request a positive amount of data when ready |
| request(0) or negative number | Invalid request; Publisher must signal IllegalArgumentException via onError per protocol | Always validate the requested amount |
| Source has no elements | May receive onComplete immediately after onSubscribe | Complete normally, do not wait for onNext |
| Source emits error | Receives onError instead of onComplete | Log/record the error, release resources, and finish processing |
| Terminal signal already received | No more onNext or second terminal signal | Do not continue requesting or processing data on a terminated subscription |
| Calling cancel | Stop requesting more; no guarantee of receiving onComplete | Handle ongoing work safely |
| Callback runs too long | Can slow down the signal emission thread or scheduler | Keep callbacks short, offload blocking work to an appropriate scheduler |
| Throwing exception from callback | Subscriber callbacks must return normally per contract | Catch and handle errors inside callback logic; do not use throw to report errors back to the Publisher |

A protocol-compliant Subscriber should also keep in mind:

- Do not pass null as a data element or error parameter. Reactive Streams does not allow null data signals.
- Do not assume every request will be fully satisfied; the source may complete or error beforehand.
- Do not call request after terminating or canceling the subscription.
- Do not treat cancel as a guarantee that all side tasks have been stopped or rolled back.
- Do not use onError as a logging callback and keep waiting for data. It is a terminal signal.
- Do not perform long-running blocking work on a reactive application's event loop.

## 11. Practice Exercise

A service receives a stream of transactions from a Publisher. Each transaction needs to be validated and written to a data store. The data store can only stably handle at most 20 concurrent transactions. On a connection error, the stream needs to stop and report an error to the calling layer.

Design a Subscriber or Reactor pipeline meeting these requirements:

1. Receive the Subscription and start with an appropriate batch size, e.g., 10 elements.
2. Only request more data after finishing processing the batch.
3. If a transaction is invalid according to business rules, record the rejection result without necessarily terminating the entire stream.
4. If the data store connection fails unrecoverably, cancel or terminate the pipeline according to the error policy.
5. When the calling layer cancels the request, the Subscriber must stop consuming and release resources it owns.

When evaluating the solution, clearly identify which part is Reactive Streams demand, which part is the data store's concurrency limit, and which part is business rules. request(10) limits the demand the Subscriber requests at that moment; it does not by itself guarantee that at most 10 transactions are being written concurrently if the internal pipeline has other parallel processing or buffering mechanisms. Concurrency limits must be enforced properly at the data write step.

## Conclusion

The Subscriber is the side that controls consumption demand in the Reactive Streams contract. It receives a Subscription via onSubscribe, requests data with request(n), processes elements via onNext, and receives exactly one terminal signal: onComplete or onError. When demand no longer exists, the Subscriber can call cancel to stop receiving more. Mastering signal ordering and how demand propagates through a pipeline helps you build Mono and Flux streams with proper backpressure, error handling, and task cancellation in Java applications.
