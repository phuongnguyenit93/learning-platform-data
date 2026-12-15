# Sequence of onSubscribe, onNext, onError, and onComplete

Java 9 brings Reactive Streams interfaces into the JDK under the `java.util.concurrent.Flow` package. This model describes how a Publisher emits data to a Subscriber through a Subscription. The four callbacks `onSubscribe`, `onNext`, `onError`, and `onComplete` form the signal lifecycle of a subscription.

Understanding the exact callback ordering prevents processing data before registration, emitting beyond demand, sending signals after termination, or treating an error as a normal completion.

## 1. Components of Flow

Flow defines four main interfaces:

| Interface | Role |
|---|---|
| `Flow.Publisher<T>` | Source emitting items of type T to Subscribers |
| `Flow.Subscriber<T>` | Receives subscription, data, and terminal signals |
| `Flow.Subscription` | Control bridge for demand and unsubscribing |
| `Flow.Processor<T,R>` | Both an input Subscriber and an output Publisher |

Publisher registers a Subscriber using:

~~~java
void subscribe(Flow.Subscriber<? super T> subscriber)
~~~

Subscriber receives four callbacks:

~~~java
void onSubscribe(Flow.Subscription subscription);
void onNext(T item);
void onError(Throwable throwable);
void onComplete();
~~~

Subscription provides two control operations:

~~~java
void request(long n);
void cancel();
~~~

Publisher decides when data is available, while Subscriber signals how many items it is ready to receive via `request(n)`. This is Flow's backpressure mechanism.

## 2. Standard Signal Sequence

For each subscription, the general sequence is:

~~~text
onSubscribe(subscription)
        |
        v
   onNext(item) 0..N times
        |
        +--------------------+
        |                    |
        v                    v
   onComplete()           onError(error)
       (or)                 (or)
~~~

Important rules:

1. `onSubscribe` must be called before any other callback of that subscription.
2. After `onSubscribe`, Publisher can send 0 or more `onNext` calls, depending on requested demand.
3. Subscription ends with at most one terminal signal: `onComplete` or `onError`.
4. `onComplete` and `onError` are mutually exclusive; a subscription must not send both as two consecutive terminal signals.
5. After a terminal signal, no more `onNext` or another terminal signal may be sent.
6. Callbacks for the same Subscriber must be serialized: a preceding callback must finish before the next callback is invoked.

Therefore, a subscription can complete normally without emitting any items: `onSubscribe` then `onComplete`. It can also terminate with an error before emitting any `onNext`: `onSubscribe` then `onError`.

## 3. onSubscribe: Starting the Subscription

`onSubscribe` notifies that the Publisher has created a subscription and hands that control object to the Subscriber.

This is where the Subscription is typically saved and data is requested:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(5);
}
~~~

If the Subscriber does not call `request`, the Publisher has no positive demand to emit `onNext`. The Subscriber can also cancel directly inside the callback:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    subscription.cancel();
}
~~~

After cancellation, the Publisher is requested to stop emitting signals for that subscription. Stopping may not occur immediately if a signal has already been sent or is being processed.

Do not assume `onSubscribe` always runs on the thread calling `subscribe`. The Publisher may execute callbacks on its own executor; follow the Publisher's synchronization contract.

## 4. onNext: Receiving an Item

`onNext(T item)` is called when the Publisher emits an item. Each call corresponds to one item delivered to the Subscriber.

~~~java
@Override
public void onNext(Integer item) {
    System.out.println("received: " + item);
}
~~~

Publisher may only emit items consistent with the demand that the Subscriber has requested and not yet consumed. If Subscriber calls `request(3)`, Publisher can emit up to three items under that demand before needing more requests.

Do not assume a single `request(n)` always produces exactly n `onNext` calls: Publisher may complete, encounter an error, or run out of items before emitting the full amount.

`onNext` should process quickly and avoid unnecessary blocking. If processing is time-consuming, work can be offloaded to a separate executor, provided ordering and buffering are controlled so backpressure is not lost.

## 5. onError: Error Terminal Signal

`onError(Throwable throwable)` notifies that the Publisher cannot continue emitting data normally. This is a terminal signal.

~~~java
@Override
public void onError(Throwable throwable) {
    System.err.println("stream failed: " + throwable.getMessage());
}
~~~

After `onError`, Publisher must not continue calling `onNext` or `onComplete` for that subscription.

Subscriber should handle the error here: log it, finalize resources, report failure status, or forward the error to an orchestration layer. Do not treat `onError` as an ordinary callback that can be followed by new data on the same subscription.

If retrying is needed, applications typically create a new subscription or pipeline per retry policy. Do not ask the Publisher to resume emitting on a subscription that has terminated with an error.

## 6. onComplete: Normal Completion

`onComplete()` notifies that the Publisher has finished emitting data and there are no more items for that subscription.

~~~java
@Override
public void onComplete() {
    System.out.println("stream completed");
}
~~~

This is also a terminal signal. After `onComplete`, Subscriber must not expect any further `onNext` on the same subscription.

A Publisher can call `onComplete` right after `onSubscribe` if the source is empty. If the source has data, it typically emits the requested `onNext` items before emitting `onComplete`.

Distinguish the two cases:

- `onComplete`: source terminated normally.
- `onError`: source terminated due to error.

Do not infer success merely from no longer seeing `onNext`; wait for the terminal signal or manage timeouts at the application layer.

## 7. Backpressure: request and cancel

Flow uses `Subscription.request(long n)` for the Subscriber to control how many items it wants to receive.

~~~java
subscription.request(1);
subscription.request(4);
~~~

Two calls accumulate onto unfulfilled demand. Subscriber can request more inside `onNext` after processing an item:

~~~java
@Override
public void onNext(Item item) {
    process(item);
    subscription.request(1);
}
~~~

Some rules:

- `n` must be greater than 0.
- Requesting with a non-positive number violates the contract; Subscriber will receive an `onError` signal with `IllegalArgumentException` per the Flow specification.
- Demand can accumulate; implementations must handle overflow when adding demand and typically saturate at `Long.MAX_VALUE`.
- `request(Long.MAX_VALUE)` represents effectively unbounded demand; use only when Subscriber can absorb and handle the publishing rate.

`cancel()` requests the Publisher to stop emitting data for the subscription:

~~~java
subscription.cancel();
~~~

Cancel is not a terminal signal sent to the Subscriber. After canceling, Subscriber must not expect `onComplete` or `onError` as a cancellation confirmation. Publisher may already have a signal in flight at cancellation time, so do not treat cancel as an instantaneous synchronization barrier.

## 8. Callback Ordering and Concurrency

Flow requires signals sent to the same Subscriber to be serialized. A preceding callback must finish before the next callback starts; signal order is preserved even if the Publisher uses multiple internal threads.

That does not mean every callback always runs on the same thread. Publisher may switch threads between calls while still maintaining ordering and necessary happens-before relationships.

Subscriber should avoid:

- Holding locks for a long time in `onNext` causing the Publisher to block.
- Performing heavy synchronous processing inside callbacks.
- Assuming callbacks always run on the UI thread or the thread calling `subscribe`.
- Spawning multiple threads to process items and finishing out of order when business logic requires source order.

If offloading processing to a separate executor, bound the queue or adjust requests to consumption capacity. If requesting everything while putting every item into an unbounded queue, backpressure at the Flow boundary will no longer protect application memory.

## 9. SubmissionPublisher: Built-in Publisher in the JDK

Java 9 provides `SubmissionPublisher<T>`, a Publisher implementation that can emit data asynchronously to Subscribers.

Example:

~~~java
try (SubmissionPublisher<Integer> publisher =
         new SubmissionPublisher<>()) {
    publisher.subscribe(subscriber);
    publisher.submit(10);
    publisher.submit(20);
    publisher.close();
}
~~~

- `subscribe` registers a Subscriber.
- `submit` sends an item to registered Subscribers; the call may wait when the buffer is full.
- `close()` closes the Publisher normally; Subscriber receives `onComplete` after data has been processed per contract.
- `closeExceptionally(error)` terminates the Publisher with an error and leads to `onError`.

SubmissionPublisher uses an executor to dispatch signals. Subscriber must request to receive data; without demand, data may sit in the buffer until requested or buffer policies apply.

## 10. Runnable Example with Java 17+

Create file **FlowSignalOrderDemo.java**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowSignalOrderDemo {
    static class LoggingSubscriber implements Flow.Subscriber<Integer> {
        private final CountDownLatch completed = new CountDownLatch(1);

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            System.out.println("onSubscribe");
            subscription.request(3);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("onNext: " + item);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("onError: "
                    + error.getClass().getSimpleName());
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("onComplete");
            completed.countDown();
        }

        void awaitCompletion() throws InterruptedException {
            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timed out waiting for terminal signal"
                );
            }
        }
    }

    public static void main(String[] args) throws Exception {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(Runnable::run, 8)) {
            LoggingSubscriber subscriber = new LoggingSubscriber();
            publisher.subscribe(subscriber);

            publisher.submit(10);
            publisher.submit(20);
            publisher.submit(30);
            publisher.close();

            subscriber.awaitCompletion();
        }
    }
}
~~~

Compile and run:

~~~bash
javac FlowSignalOrderDemo.java
java FlowSignalOrderDemo
~~~

Stdout result:

~~~text
onSubscribe
onNext: 10
onNext: 20
onNext: 30
onComplete
~~~

Subscriber requests three items in `onSubscribe`, so Publisher can emit three `onNext` calls. After Publisher closes normally, Subscriber receives `onComplete`. CountDownLatch keeps the main thread waiting for the terminal signal instead of terminating the program prematurely.

The example uses the direct executor `Runnable::run` to make callback ordering easy to observe. In real applications, SubmissionPublisher typically runs asynchronously on an appropriate executor.

## 11. Example Terminating with onError

SubmissionPublisher can terminate abnormally:

~~~java
publisher.closeExceptionally(
        new IllegalStateException("source failed")
);
~~~

Subscriber receives `onError` instead of `onComplete`. For that subscription, once `onError` is sent, there are no further `onNext` or other terminal signals.

Do not call `close()` after `closeExceptionally()` expecting an additional `onComplete`; the subscription has entered the error terminal state.

## 12. Common Pitfalls

**Not requesting in onSubscribe:** Subscriber creates no demand and receives no items. Store the Subscription and request an appropriate count.

**Confusing onError with onComplete:** these are two mutually exclusive terminal signals. An error is not a normal completion.

**Sending or processing data after a terminal signal:** after `onError` or `onComplete`, the subscription has ended; no more `onNext` may be emitted.

**Requesting zero or a negative number:** request must be positive; invalid values lead to `onError` per the Flow contract.

**Assuming cancel will invoke onComplete:** cancel requests stopping the subscription, not asking the Publisher to emit a normal completion signal.

**Assuming callbacks always run on the same thread:** Flow guarantees ordering and serialization of signals, not a fixed thread.

**Unbounded requests with slow processing:** large demand does not automatically make the consumer faster. Control request counts and buffer sizes according to processing capacity.

**Forwarding items to an unbounded queue:** the queue can grow infinitely even if the Publisher respects backpressure. Bound the queue and coordinate requests with pending work.

## 13. Subscriber Lifecycle Reading Checklist

- Verify `onSubscribe` appears first.
- In `onSubscribe`, store the Subscription and request appropriate demand or cancel.
- Handle each `onNext` as a data item; do not assume you will always receive the full requested count.
- Handle `onError` as an error termination.
- Handle `onComplete` as a normal termination.
- Do not expect further signals after a terminal callback.
- Keep callbacks short and preserve backpressure when offloading work to another executor.
- Do not assume callbacks run on the same thread.
- Use `SubmissionPublisher` or a Flow-compliant Publisher to emit signals according to the contract.

Flow defines a clear lifecycle: `onSubscribe` opens, `onNext` delivers data according to demand, and exactly one of `onError` or `onComplete` terminates the subscription. Mastering this sequence is the foundation for building safe Publishers, Subscribers, and asynchronous pipelines.
