# Handling Exceptions Thrown by Subscribers

In Flow, Subscribers receive data through callbacks such as onSubscribe, onNext, onError, and onComplete. These callbacks are the boundary between the Publisher and application processing code. If a callback throws an exception, the Publisher cannot treat it as a normal error signal and continue the stream.

The Reactive Streams contract requires Subscriber callbacks to return normally. When a Subscriber cannot process an item, the valid way to signal this is to cancel the Subscription with cancel and route the error to the application's error-handling mechanism. With Java 9's SubmissionPublisher, an exception escaping any Subscriber callback cancels the corresponding subscription. SubmissionPublisher's constructor also lets you register a dedicated handler for exceptions thrown in onNext.

## 1. Distinguishing Publisher Errors from Subscriber Errors

The two situations have different meanings:

| Situation | Meaning | How to Handle |
|---|---|---|
| Publisher cannot continue emitting data | Error belongs to the emission source or Publisher-side pipeline | Publisher sends onError |
| Subscriber throws an exception in a callback | Consumer violated the callback contract | Subscriber's subscription is cancelled; runtime or Publisher implementation records the error |
| Subscriber proactively wants no more items | Not an error | Subscriber calls Subscription.cancel() |

Example of a Publisher terminating abnormally:

~~~java
publisher.closeExceptionally(
        new IllegalStateException("source failed")
);
~~~

Subscribers receive onError because the Publisher signals that the emission source failed.

Conversely, if a Subscriber's onNext throws IllegalStateException, that is an error in the data-consumption code. Do not view throwing an exception as a way to ask the Publisher to emit onError back to that same Subscriber. The Subscriber must handle errors itself and cancel the subscription when it cannot continue.

## 2. The Rule That Callbacks Must Return Normally

The Reactive Streams Specification, Subscriber rule 2.13, requires onSubscribe, onNext, onError, and onComplete to return normally. The sole exception is that a null argument may result in a NullPointerException per the contract. The valid way for a Subscriber to signal that it cannot continue is to cancel the Subscription.

If a callback throws an exception:

- The associated Subscription must be considered cancelled.
- The caller invoking the callback must report the failure in a manner appropriate to the runtime.
- The Subscriber must not assume the Publisher will continue sending items.
- The Subscriber must not use exceptions escaping a callback as a retry or recovery mechanism.

This rule keeps the Publisher from having to guess how to handle a Subscriber that bailed out mid-callback. The Subscriber should keep errors contained within the callback, decide whether recovery is possible, and then terminate or proceed according to the contract.

## 3. How Does SubmissionPublisher Handle Exceptions?

SubmissionPublisher is the Flow.Publisher implementation available since Java 9. According to the API documentation:

- If any Subscriber method throws an exception, that Subscriber's subscription is cancelled.
- If the constructor received a handler, the handler is invoked before cancellation when an exception arises in onNext.
- This handler is not used to handle exceptions in onSubscribe, onError, or onComplete. Exceptions in those callbacks are not recorded or handled by this handler prior to cancellation.
- The handler does not cause the Subscriber to automatically resubscribe or continue receiving items.

Constructor with handler:

~~~java
SubmissionPublisher(
        Executor executor,
        int maxBufferCapacity,
        BiConsumer<? super Flow.Subscriber<? super T>,
                   ? super Throwable> handler
)
~~~

The handler receives two arguments: the Subscriber that caused the exception and the Throwable that was thrown. This is the right place to log, increment metrics, tag subscriber IDs, or send alerts. Keep the handler short, avoid long blocking work, and avoid letting the handler throw exceptions itself.

If no dedicated handler is needed, you can use the constructor without a handler. In that case SubmissionPublisher still cancels the failing subscription, but the application has no separate callback to record exceptions in onNext.

## 4. The Handler Applies Only to onNext

Example registering a handler:

~~~java
SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(
                executor,
                32,
                (subscriber, error) -> {
                    logger.error(
                            "Subscriber {} failed",
                            subscriber,
                            error
                    );
                }
        );
~~~

When onNext throws an exception, the handler is invoked before the subscription is cancelled. The handler can record:

- Exception type and stack trace.
- The Subscriber that failed.
- Correlation IDs or related business context.
- Callback failure counts to track consumer health.

The handler is not a place to repair data and re-emit it to the Subscriber. After the failure, that subscription is already entering cancellation. If you want to retry data, design retries at the business layer or create a new subscription/pipeline with an explicit policy.

The handler does not apply to exceptions in onSubscribe, onError, or onComplete. Do not rely on the constructor handler as a catch-all error handler for every callback.

## 5. Handling Errors Directly Inside the Subscriber

If an error can be handled locally, catch it inside the callback. When processing cannot continue, cancel the subscription and hand the error off to the application's mechanism:

~~~java
final class ProcessingSubscriber implements Flow.Subscriber<Event> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(Event event) {
        try {
            process(event);
            subscription.request(1);
        } catch (RuntimeException error) {
            subscription.cancel();
            reportProcessingFailure(event, error);
        }
    }

    @Override
    public void onError(Throwable error) {
        reportPublisherFailure(error);
    }

    @Override
    public void onComplete() {
        finishProcessing();
    }
}
~~~

In this example, the Subscriber requests one more item only after successfully processing the current item. If processing fails, it cancels and reports the error outward. This keeps the error within application scope and prevents exceptions from escaping the callback.

If the error is recoverable, define an explicit policy: skip the item, send the item to a dead-letter queue, perform bounded retries, or stop the subscription. Do not automatically request more items while the previous item's processing state is unclear.

## 6. Handling Each Callback Properly

**onSubscribe**

Store the Subscription and establish demand. If resource initialization or consumer setup can fail, catch the exception, cancel the subscription, and report the error to the application layer. Do not let initialization exceptions escape onSubscribe.

**onNext**

This callback processes each item and is where SubmissionPublisher can invoke the registered handler. Catch expected exceptions around business processing. If unable to continue, cancel the subscription; do not keep requesting as though the item succeeded.

**onError**

This is a terminal signal sent by the Publisher. Record the error, finish cleanup, and notify the calling layer. Exceptions thrown from onError are not handled by SubmissionPublisher's onNext handler. Do not use onError to request more data or continue an already terminated subscription.

**onComplete**

This is the normal completion signal. Finalize resources and business state. Exceptions thrown from onComplete are also not handled by the onNext handler. Because this is a terminal callback, catch cleanup errors inside the callback if reporting is needed without letting exceptions escape.

## 7. One Failing Subscriber Does Not Necessarily Break Other Subscribers

SubmissionPublisher manages a separate subscription for each Subscriber. If one Subscriber throws an exception in a callback, that Subscriber's subscription is cancelled. Other Subscribers can continue receiving items if the Publisher and executor remain healthy.

This is useful when one Publisher serves multiple independent consumers. One failing consumer should not bring down the entire system by default. However, failures in the executor, drop handler, or the Publisher itself can affect emission; distinguish those from a single Subscriber's callback failure.

Do not reuse the same Subscriber instance to subscribe multiple times to replace a cancelled subscription. Create a new instance and clearly define the resumption point if business logic requires recovery.

## 8. Testing Subscriber Exceptions

A good test should verify these conditions:

- The handler is invoked when onNext throws an exception.
- The failing Subscriber's subscription is cancelled.
- The handler is not invoked for exceptions in onComplete, onError, or onSubscribe.
- Another healthy Subscriber still receives subsequent items.
- The exception and Subscriber are accurately identified by the handler.
- The test awaits callbacks using CountDownLatch or Future rather than Thread.sleep to guess timing.

In asynchronous tests, use a dedicated executor and latches for synchronization. Avoid relying on callbacks running synchronously on the thread calling submit; SubmissionPublisher is designed for asynchronous delivery.

## 9. Runnable Example with Java 17+

Create file **SubscriberExceptionDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SubscriberExceptionDemo {
    static class BrokenSubscriber implements Flow.Subscriber<Integer> {
        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(Integer item) {
            throw new IllegalStateException("consumer failed");
        }

        @Override
        public void onError(Throwable error) {
        }

        @Override
        public void onComplete() {
        }
    }

    static class HealthySubscriber implements Flow.Subscriber<Integer> {
        final List<Integer> items = new ArrayList<>();
        final CountDownLatch completed = new CountDownLatch(1);

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(Integer item) {
            items.add(item);
        }

        @Override
        public void onError(Throwable error) {
            throw new AssertionError("Unexpected publisher failure", error);
        }

        @Override
        public void onComplete() {
            completed.countDown();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            AtomicInteger handlerCalls = new AtomicInteger();
            CountDownLatch handlerCalled = new CountDownLatch(1);
            BrokenSubscriber broken = new BrokenSubscriber();
            HealthySubscriber healthy = new HealthySubscriber();

            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(
                                 executor,
                                 8,
                                 (subscriber, error) -> {
                                     handlerCalls.incrementAndGet();
                                     System.out.println("onNext handler: "
                                             + error.getClass().getSimpleName());
                                     handlerCalled.countDown();
                                 })) {
                publisher.subscribe(broken);
                publisher.subscribe(healthy);
                publisher.submit(1);
                publisher.submit(2);
                publisher.close();

                if (!handlerCalled.await(5, TimeUnit.SECONDS)
                        || !healthy.completed.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "subscriber callback timed out"
                    );
                }

                System.out.println("broken subscribed: "
                        + publisher.isSubscribed(broken));
                System.out.println("healthy items: " + healthy.items);
                System.out.println("onNext handler calls: "
                        + handlerCalls.get());
            }

            AtomicInteger terminalHandlerCalls = new AtomicInteger();
            CountDownLatch terminalCallback = new CountDownLatch(1);
            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(
                                 executor,
                                 8,
                                 (subscriber, error) ->
                                         terminalHandlerCalls.incrementAndGet())) {
                publisher.subscribe(new Flow.Subscriber<Integer>() {
                    @Override
                    public void onSubscribe(Flow.Subscription subscription) {
                        subscription.request(Long.MAX_VALUE);
                    }

                    @Override
                    public void onNext(Integer item) {
                    }

                    @Override
                    public void onError(Throwable error) {
                    }

                    @Override
                    public void onComplete() {
                        try {
                            throw new IllegalStateException(
                                    "completion callback failed"
                            );
                        } finally {
                            terminalCallback.countDown();
                        }
                    }
                });
                publisher.close();

                if (!terminalCallback.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("onComplete timed out");
                }
                System.out.println("onComplete handler calls: "
                        + terminalHandlerCalls.get());
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac SubscriberExceptionDemo.java
java SubscriberExceptionDemo
~~~

Stdout output:

~~~text
onNext handler: IllegalStateException
broken subscribed: false
healthy items: [1, 2]
onNext handler calls: 1
onComplete handler calls: 0
~~~

Explanation:

- BrokenSubscriber throws IllegalStateException in onNext.
- SubmissionPublisher's handler receives the exception before the subscription is cancelled.
- isSubscribed returns false for the failing Subscriber.
- HealthySubscriber still receives both items and completes normally.
- The Subscriber throws an exception in onComplete, but the handler intended for onNext is not invoked.

The example uses CountDownLatch to wait for asynchronous callbacks and a dedicated executor in line with SubmissionPublisher's model. It does not rely on Thread.sleep or accidental execution order.

## 10. Common Pitfalls

**Throwing exceptions out of onNext to request onError:** this violates the callback contract. Catch the error, cancel, and report via an application mechanism.

**Assuming the handler covers all callbacks:** SubmissionPublisher's constructor handler applies only to exceptions in onNext.

**Assuming the handler can revive the subscription:** the handler is invoked prior to cancellation; it does not make the subscription active again.

**Failing to cancel when the Subscriber cannot continue:** if it can no longer process data, it must cancel the subscription rather than ignoring items or continuing to request.

**Letting cleanup exceptions escape onComplete/onError:** terminal callbacks must also return normally; catch and report cleanup failures internally.

**Confusing Publisher errors with Subscriber errors:** closeExceptionally reports an emission-source error; callback exceptions are consumer errors.

**Resubscribing with a failed Subscriber instance:** create a new Subscriber and clearly define the data-resumption policy.

**Omitting logs/metrics for callback exceptions:** without recording them, consumer errors can silently drop a subscription.

## 11. Checklist

- Keep onSubscribe, onNext, onError, and onComplete from throwing exceptions outward.
- Catch expected processing errors directly inside callbacks.
- When unable to continue, call Subscription.cancel().
- Use SubmissionPublisher's constructor handler to observe exceptions in onNext.
- Do not expect the handler to handle onSubscribe, onError, or onComplete.
- Do not treat the handler as a retry or subscription-recovery mechanism.
- Distinguish Publisher errors from Subscriber errors.
- Verify that a failing subscription is cancelled and other Subscribers remain active.
- Use latches or futures to synchronize asynchronous tests.
- Log and record sufficient metrics to trace failing Subscribers.

The Flow contract requires Subscriber callbacks to return normally. With SubmissionPublisher, an exception in a callback cancels the corresponding subscription; the optional handler only provides an observation point for exceptions in onNext. Designing Subscribers to catch errors themselves, cancel when necessary, and report through the application layer keeps pipelines protocol-compliant and isolates failing consumers.

## References

- Java SE API: SubmissionPublisher — https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html
- Reactive Streams Specification — https://github.com/reactive-streams/reactive-streams-jvm