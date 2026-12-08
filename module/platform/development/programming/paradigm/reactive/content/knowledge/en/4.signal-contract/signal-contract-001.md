# Meaning and Ordering of onSubscribe, onNext, onError, and onComplete

In reactive programming with Java, data is transmitted through an asynchronous sequence of signals. A component that emits data does not merely send values; it also notifies when a subscription begins, when a new value arrives, when the stream completes normally, or when an error occurs. Reactive Streams standardizes these signals so that libraries and components can interoperate.

The signal contract is the foundation of `Publisher` and `Subscriber` in Reactive Streams, and it is also the basis Reactor uses for `Mono` and `Flux`. When you understand the meaning and ordering of `onSubscribe`, `onNext`, `onError`, and `onComplete`, you can accurately trace the lifecycle of a pipeline, control data demand with backpressure, and handle errors without violating the contract.

## 1. The four signals in a subscription

A Publisher<T> provides data of type T. When a Subscriber<T> subscribes via publisher.subscribe(subscriber), the publisher establishes a subscription and sends signals to the subscriber.

| Signal | Meaning | Role in lifecycle |
|---|---|---|
| onSubscribe(Subscription) | Notifies that the subscription has been established and hands over control of data demand | Always appears first, at most once |
| onNext(T) | Sends a data element | May appear zero or more times |
| onError(Throwable) | Notifies that the stream terminated due to an error | Terminal signal, at most once |
| onComplete() | Notifies that the stream terminated normally | Terminal signal, at most once |

A typical signal flow looks like this:

    Publisher.subscribe(Subscriber)
        |
        v
    onSubscribe(Subscription)
        |
        v
    +-----------------------------+
    | Subscriber request(n)       |
    +-----------------------------+
        |
        +---- Data available -> onNext(item) ----+
        |                                        |
        +---- Completed ------> onComplete()     |
        |                                        |
        +---- Error ----------> onError(error)   |
                                                 |
                                            Terminated

The stream may emit multiple `onNext` signals before terminating. A subscription has only one terminal signal: `onComplete` or `onError`. No valid sequence continues emitting data after either of these two signals.

## 2. onSubscribe: handshake and receiving control

onSubscribe(Subscription subscription) is the first signal the publisher sends to the subscriber. The Subscription object is the control channel for a specific subscription. It provides two operations:

- request(long n): requests the publisher to emit at most n additional elements.
- cancel(): requests the publisher to stop emitting data for this subscription.

A subscriber typically stores the subscription and requests data right inside onSubscribe. This is the appropriate time to initialize state, prepare resources, or decide how much data it can accept.

Example of the handshake sequence:

1. The subscriber calls publisher.subscribe(subscriber).
2. The publisher creates or identifies the corresponding subscription.
3. The publisher calls subscriber.onSubscribe(subscription).
4. The subscriber calls subscription.request(n) to signal demand, or cancel() if it does not want to receive data.
5. The publisher emits subsequent signals according to the contract.

The publisher must call onSubscribe before any other signal and must not call it multiple times for the same subscriber in a single subscription. The subscriber also needs to handle the case where the publisher completes or reports an error right after the handshake step, before any onNext occurs.

request(n) does not mean the publisher must necessarily emit all n elements. The source may have fewer elements remaining, or may terminate before fulfilling all of the demand. request(Long.MAX_VALUE) is commonly used to represent unbounded demand.

If the subscriber calls request with a non-positive value, that is an invalid request under Reactive Streams; the publisher must report an error via onError with IllegalArgumentException per the contract. In application code, only request positive element counts and avoid calculations that cause the requested amount to overflow or become negative.

## 3. onNext: receiving each data element

onNext(T item) delivers a single element from the publisher to the subscriber. A subscription may emit onNext zero times, once, or multiple times. Each invocation corresponds to one element emitted in the stream.

There are two important conditions:

- The publisher must not emit more elements than the demand the subscriber has requested for that subscription.
- Calls to onNext must be serialized; the publisher must not invoke multiple signal callbacks concurrently on the same subscriber.

Serialization does not mean the entire system uses only one thread. The publisher may execute across multiple internal threads, but it must ensure that callbacks on the same subscriber do not overlap and maintain the required ordering relationship. The subscriber should not assume callbacks always run on the thread that called subscribe; the execution thread depends on the publisher, scheduler, and pipeline configuration.

A value passed through onNext must not be null. If a Java source can return null, you must convert or represent the absent-value case appropriately before passing it into Reactive Streams. With Reactor, Mono.just(null) is invalid; you can use Mono.empty() for the case with no element or a data type that explicitly represents absence.

The subscriber should process each element quickly and avoid performing blocking operations inside the callback. If you need to switch to another scheduler, you can organize thread switching in a Reactor pipeline using publishOn or an appropriate framework mechanism. Which thread a callback runs on does not change the signal order that the subscriber must observe.

## 4. onError: termination due to an error

onError(Throwable error) notifies that the publisher cannot continue the stream normally. This is a terminal signal, corresponding to the error termination branch of a subscription.

Key characteristics to remember:

- onError only appears after onSubscribe.
- Zero or more onNext signals may precede onError.
- After onError, the publisher must not send additional onNext, onComplete, or a second onError on the same subscription.
- The error is passed as a Throwable, so the subscriber should record the cause and decide on an appropriate handling strategy.

A publisher can fail before emitting any elements. In that case, the signal sequence is onSubscribe followed by onError. If an error occurs after a few elements, the elements already emitted remain in the signal history; onError terminates the remainder of the stream.

In Reactor, an operator such as doOnError lets you observe the error to log or update metrics, but by itself it does not turn the error into a successful result. If you need to replace the error with another stream, you can use onErrorResume. Downstream then observes the elements of the fallback publisher and the terminal signal of that fallback publisher. The pipeline has been transformed before the error reaches the final subscriber.

You should not catch an error and silently ignore it if doing so leaves business state ambiguous. Distinguish recoverable errors, input errors, and system errors; choose retry, fallback, or propagate the error to the layer responsible for handling it.

## 5. onComplete: normal termination

onComplete() notifies that the publisher has finished emitting data and terminated normally. This is also a terminal signal of the subscription.

A valid sequence may have multiple onNext calls followed by onComplete, or no onNext calls at all and invoke onComplete immediately after onSubscribe. The second case is common with empty sources such as Mono.empty() or Flux.empty().

After onComplete, no further elements are emitted on that subscription. onComplete carries no result value; the data has already been delivered through preceding onNext calls. If you need to return an aggregated value, use operators such as collectList, reduce, or count to produce the result before the subscription completes.

Not every case of stopping data reception produces onComplete. When a subscriber calls cancel(), it requests to stop the subscription; the publisher is not required to send onComplete to confirm cancellation. Therefore, do not rely on onComplete as the sole signal to release resources when a subscription might be cancelled. Tie cleanup to the appropriate lifecycle or cancellation mechanism.

## 6. Valid and invalid signal orderings

The following table describes common sequences. The ellipsis indicates that additional onNext calls may occur before the terminal signal.

| Scenario | Signal sequence | Valid? |
|---|---|---|
| Stream with data and completion | onSubscribe → onNext → ... → onComplete | Yes |
| Empty stream | onSubscribe → onComplete | Yes |
| Error before first element | onSubscribe → onError | Yes |
| Error after some elements | onSubscribe → onNext → ... → onError | Yes |
| Emitting data before handshake | onNext → onSubscribe | No |
| Concurrent emission of two onNext calls to the same subscriber | Two overlapping onNext callbacks | No |
| Sending both onComplete and onError | ... → onComplete → onError | No |
| Emitting data after a terminal signal | ... → onError → onNext | No |
| Calling onSubscribe multiple times for one subscription | onSubscribe → onSubscribe | No |

The core rule is: one handshake, zero or more elements, then at most one terminal signal. A terminal signal cannot be reversed or followed by new data on the same subscription.

### 6.1. Examples with Reactor sources

Simple Reactor sources clearly illustrate the difference between a stream with data, an empty stream, and an error stream:

    Mono<String> oneValue = Mono.just("reactive");
    Mono<String> noValue = Mono.empty();
    Mono<String> failed = Mono.error(
        new IllegalStateException("Failed to load data")
    );

    Flux<Integer> severalValues = Flux.just(10, 20, 30);

The lifecycle observed by the subscriber has the form:

| Source | Signal sequence |
|---|---|
| Mono.just("reactive") | onSubscribe → onNext("reactive") → onComplete |
| Mono.empty() | onSubscribe → onComplete |
| Mono.error(exception) | onSubscribe → onError(exception) |
| Flux.just(10, 20, 30) | onSubscribe → onNext(10) → onNext(20) → onNext(30) → onComplete |

Intermediate operators may transform values or turn an error into an alternate stream, but the final subscriber still receives signals according to the same contract.

## 7. Relationship between signals and backpressure

onNext is not an arbitrary call from the publisher. The number of elements allowed to be emitted depends on the demand the subscriber expresses via Subscription.request(n).

Unfulfilled demand accumulates in the subscription. For example, if the subscriber requests request(3), the publisher may emit up to three elements under the current demand. If the subscriber requests two more elements before the source terminates, total unfulfilled demand increases accordingly. The publisher may emit fewer elements than requested if the source terminates early.

A subscriber that processes one element at a time can request the next element after finishing the current one. This establishes a clear consumption pace:

    onSubscribe(subscription)
        └── request(1)
              └── onNext(item-1)
                    └── process item-1
                          └── request(1)
                                └── onNext(item-2)
                                      └── ...

If the subscriber requests Long.MAX_VALUE, the publisher may treat that as unbounded demand and emit data as fast as the source can produce it. This is convenient, but it does not automatically protect the application from a very large source or a slow consumer. For high-load pipelines, consider prefetch, concurrency limits, and an appropriate buffer/drop strategy.

Cancelling a subscription with cancel() asks the publisher to eventually stop emitting signals to the subscriber. Cancellation can race with a signal currently being processed, so do not assume all activity stops instantaneously at the exact moment cancel is called. The publisher must honor cancellation requests, and the subscriber should design cleanup to be safe when work is in flight.

## 8. Observing signals in practice with Reactor

The following example uses BaseSubscriber to request one element at a time. The subscriber receives onSubscribe and requests one element; after each onNext, it requests the next element. When the source finishes emitting data, the subscriber receives onComplete.

    import org.reactivestreams.Subscription;
    import reactor.core.publisher.BaseSubscriber;
    import reactor.core.publisher.Flux;

    public class SignalOrderExample {
        public static void main(String[] args) {
            Flux.range(1, 3).subscribe(new BaseSubscriber<Integer>() {
                @Override
                protected void hookOnSubscribe(Subscription subscription) {
                    System.out.println("onSubscribe");
                    request(1);
                }

                @Override
                protected void hookOnNext(Integer value) {
                    System.out.println("onNext: " + value);
                    request(1);
                }

                @Override
                protected void hookOnError(Throwable error) {
                    System.err.println("onError: " + error.getMessage());
                }

                @Override
                protected void hookOnComplete() {
                    System.out.println("onComplete");
                }
            });
        }
    }

With the source Flux.range(1, 3), the observed order is:

    onSubscribe
    onNext: 1
    onNext: 2
    onNext: 3
    onComplete

Each call to request(1) allows the source to emit at most one more element. When the third element is emitted, the source has no more data, so the subscriber receives onComplete. The example illustrates requesting element by element; in real applications, choose a request strategy suited to your throughput and processing capacity.

You can observe the error branch with another source:

    Flux<String> source = Flux.just("A", "B")
        .concatWith(Flux.error(
            new IllegalStateException("Data source encountered an error")
        ));

    source.subscribe(
        value -> System.out.println("onNext: " + value),
        error -> System.err.println("onError: " + error.getMessage()),
        () -> System.out.println("onComplete")
    );

The simple subscriber here requests data using the default behavior of the subscribe overload. The signal sequence observed downstream is two onNext calls, followed by onError. There is no onComplete, because the error has terminated the subscription.

## 9. Common mistakes when reading or implementing the contract

**Assuming every source must emit onNext.** An empty source is valid. Mono.empty() emits onSubscribe then onComplete, with no value.

**Assuming onError is just a notification callback and the stream continues.** onError is a terminal signal. To recover, replace the error with another stream using an operator like onErrorResume before the signal reaches the final subscriber.

**Calling request without understanding demand limits.** Requesting Long.MAX_VALUE can cause the source to emit as fast as it can. Choose request sizes and concurrency levels based on downstream processing capacity.

**Assuming callbacks always run on a specific thread.** The contract specifies ordering and serialization of signals, not a fixed thread for every publisher. Use a scheduler to control where execution happens when needed.

**Using onComplete as the sole indicator for every kind of termination.** A stream can end with an error or be cancelled. Distinguish normal completion, failure, and cancellation when managing resources.

**Emitting signals after termination.** A contract-compliant publisher must stop emitting signals after onComplete or onError. If you implement a custom publisher, manage terminal state and synchronize signal emission to avoid overlapping callbacks or extra emissions.

## 10. How to verify a pipeline against the signal contract

When reading or designing a pipeline, trace the lifecycle in order:

1. Identify who calls subscribe and which subscription the subscriber receives.
2. Check whether onSubscribe is called before all other signals.
3. Identify where request(n) is called, how much demand may exist, and where cancel() is called.
4. Trace transformations that produce, filter, or delay onNext.
5. Locate operators that may raise errors and determine whether errors propagate or are replaced by a fallback stream.
6. Confirm that every path ends with exactly one terminal signal: onComplete or onError, unless the subscription is cancelled.

In Reactor, StepVerifier is a useful tool for verifying the expected signal sequence without relying on manual logging. For example, you can assert that a source emits three elements and then completes:

    import reactor.core.publisher.Flux;
    import reactor.test.StepVerifier;

    StepVerifier.create(Flux.range(1, 3))
        .expectNext(1, 2, 3)
        .verifyComplete();

For the error branch, you can verify the error type and message:

    StepVerifier.create(
            Flux.error(new IllegalArgumentException("invalid input"))
        )
        .expectErrorMessage("invalid input")
        .verify();

These tests ensure that the subscriber observes the expected data and terminal signal. When testing backpressure, you can create a verifier with an initial request of 0, request elements incrementally via thenRequest(n), and verify that the publisher only emits according to demand.

The signal contract aligns all components in a pipeline on when to start, how to deliver data, and how to terminate. By combining signal ordering with request(n) demand, cancellation, and error policies, you can build reactive pipelines with predictable behavior even when data sources and processing execute asynchronously.
