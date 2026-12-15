# Validating Protocol Under Error, Cancellation, or Slow Consumer

Flow in Java 9 provides the Reactive Streams interfaces in `java.util.concurrent.Flow`. A Publisher emits data to a Subscriber via a Subscription. For a reliable pipeline, both the happy path and three challenging scenarios must be tested: Publisher encountering an error, Subscriber canceling its subscription, and Subscriber consuming slower than emission speed.

Validating the protocol is not just checking whether data arrives. You must ensure proper signal ordering, no emission beyond demand, no signals sent after termination, respect for unsubscription, and bounded buffering when the consumer is slow.

## 1. Components and Signal Contract

Flow defines four interfaces:

| Interface | Role |
|---|---|
| `Flow.Publisher<T>` | Source emitting items of type T |
| `Flow.Subscriber<T>` | Receives subscription, items, and terminal signals |
| `Flow.Subscription` | Allows requesting more data or canceling subscription |
| `Flow.Processor<T,R>` | Both receives data as a Subscriber and emits data as a Publisher |

Subscriber receives four callbacks:

~~~java
void onSubscribe(Flow.Subscription subscription);
void onNext(T item);
void onError(Throwable error);
void onComplete();
~~~

Subscription has two operations:

~~~java
void request(long n);
void cancel();
~~~

For a subscription, a valid sequence starts with `onSubscribe`, may continue with 0 or more `onNext` calls, and terminates with at most one of `onError` or `onComplete`.

Key rules to verify:

- `onSubscribe` must arrive before any other callback of the subscription.
- Publisher only emits items matching unfulfilled demand.
- Signals of the same subscription must be serialized, with no overlapping callback invocations.
- `onError` and `onComplete` are terminal signals and mutually exclusive.
- After a terminal signal, no further `onNext` or other terminal signals may be emitted.
- `request(n)` requires n to be positive; requesting 0 or a negative number is a protocol violation.
- `cancel()` asks the Publisher to stop emitting data for that subscription.

Flow guarantees signal ordering, but does not require all callbacks to run on the same thread. Publisher can switch threads between calls as long as ordering and serialization are preserved.

## 2. Validating the Error Path via onError

`onError(Throwable)` reports that the Publisher or Subscription encountered an error and cannot continue normal data emission. This is a terminal signal.

For instance, `SubmissionPublisher` can terminate abnormally via:

~~~java
publisher.closeExceptionally(
        new IllegalStateException("source failed")
);
~~~

Subscriber receives `onError` following items previously emitted in order. After receiving `onError`, Subscriber must not receive additional `onNext` or `onComplete` from that subscription.

At minimum, test these cases:

1. Publisher errors before emitting any item.
2. Publisher emits some items and then errors.
3. Publisher errors while Subscriber is processing or has pending data.
4. Error terminates only the affected subscription; other independent subscriptions must follow their own state.

Do not treat `onError` as an ordinary notification callback where data emission can resume afterward. If retry is needed, applications typically create a new subscription or pipeline per retry policy.

### Invalid Requests Are Also Protocol Errors

Flow specifies `request(n)` must take a positive value. With `n <= 0`, Subscriber will receive `onError` with `IllegalArgumentException`.

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    subscription.request(0); // violation: demand must be positive
}
~~~

This is a useful scenario to test whether a Publisher adheres to the Flow contract. In real applications, do not send invalid requests; the example above is solely for testing the error path.

## 3. Validating Cancellation via cancel

Subscriber calls `Subscription.cancel()` when it no longer wants to receive data:

~~~java
@Override
public void onNext(Integer item) {
    process(item);
    subscription.cancel();
}
~~~

Cancellation is a request for the Publisher to stop emitting signals. It is not a terminal signal and does not mean the Publisher must call `onComplete` to confirm cancellation.

Cancellation is asynchronous. Publisher may already be processing or have queued a signal when Subscriber calls `cancel`. Therefore, Subscriber must be designed to safely handle an in-flight signal per the Publisher's contract, while refraining from requesting more data after canceling.

Useful checks:

- Cancel immediately in `onSubscribe`, before requesting data.
- Cancel in `onNext` after receiving one item.
- Cancel while data is pending in buffers.
- After canceling, verify Publisher stops emitting subsequent items under synchronized test conditions.
- Do not require `onComplete` or `onError` as a mandatory confirmation after `cancel`.

If Subscriber no longer needs data, cancel early to avoid continuing to consume resources. If the application needs a separate business completion signal, manage that signal at the application layer; do not confuse it with Flow's terminal callbacks.

## 4. Slow Consumer and Backpressure

Backpressure is the mechanism for Subscriber to control emission speed via demand:

~~~java
subscription.request(5);
~~~

Publisher can emit up to five items under that demand. When Subscriber processes slowly, unreplenished demand prevents Publisher from continuing to send `onNext` beyond the requested amount.

This controls speed at the Publisher/Subscriber boundary, but does not automatically protect every application-created queue. If Subscriber requests unboundedly and pushes all data into an unbounded queue, memory can still grow without bound.

A Subscriber processing incrementally can request more after finishing processing:

~~~java
@Override
public void onNext(Item item) {
    process(item);
    subscription.request(1);
}
~~~

This pattern keeps requested in-flight work small. If processing is offloaded to another executor, request more only when the internal queue still has capacity to accept.

## 5. SubmissionPublisher: Buffering, submit, and offer

Java 9 provides `SubmissionPublisher<T>`, a Publisher implementation with per-Subscriber buffers and asynchronous emission support.

~~~java
SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(executor, 16);
~~~

The second parameter is the maximum buffer capacity per Subscriber. The implementation may round actual capacity according to internal requirements; do not treat it as the exact number of items guaranteed to be allocated.

Two ways of emitting data behave differently:

| API | When Subscriber's Buffer Is Full |
|---|---|
| `submit(item)` | May block the calling thread until space is available |
| `offer(item, onDrop)` | Does not wait indefinitely; invokes drop handler when unable to queue |

`submit` is appropriate when the application accepts backpressure by slowing down the emitting thread. If the calling thread is a UI thread or critical request-serving thread, blocking can cause latency issues.

`offer` returns an estimate of maximum lag across Subscribers. A negative value indicates the item was dropped for at least one Subscriber. The drop handler decides whether to retry or drop the item:

~~~java
int lag = publisher.offer(item, (subscriber, droppedItem) -> {
    recordDrop(droppedItem);
    return false; // drop item for the Subscriber whose buffer is full
});
~~~

If the handler returns `true`, `SubmissionPublisher` retries offering for the full Subscriber; if it returns `false`, the item is dropped for that Subscriber. Choose a clear policy: drop data, bounded retry, or move to another storage mechanism.

Do not use `offer` and ignore the return value. If data must not be lost, detect drop situations and handle them according to business requirements.

## 6. Testing a Slow Subscriber in a Controlled Way

A test scenario can create a Subscriber that requests only one item:

1. Subscriber requests exactly one item in `onSubscribe`.
2. Publisher emits the first item; Subscriber receives it and requests no more.
3. Publisher places the next item into the buffer.
4. Publisher offers another item when the buffer is full; drop handler is invoked.
5. Subscriber requests one more item and receives the waiting item.

This scenario tests backpressure and overflow policies without assuming CPU speeds or using `Thread.sleep`.

With `SubmissionPublisher`, use latches to await real events such as `onNext` or terminal callbacks. Avoid fixed sleeps to guess whether callbacks have run, because timing depends on the scheduler and system load.

## 7. Checking Protocol Invariants

When writing tests for a Publisher or Subscriber, record a trace of signals and verify invariants:

| Invariant | How to Check |
|---|---|
| `onSubscribe` comes first | No `onNext`/`onError`/`onComplete` before `onSubscribe` |
| Do not exceed demand | Count of `onNext` does not exceed total unconsumed requests |
| Signals are serialized | No two callbacks of the same subscription run concurrently |
| Only one terminal signal | Never receive both `onError` and `onComplete` |
| Terminal is final | No `onNext` after terminal |
| Cancellation takes effect | Publisher stops emitting after processing `cancel` request |
| Bounded buffer | Slow Subscriber does not cause queue to grow infinitely |
| Drops are observed | Every dropped `offer` is recorded or handled |

A simple valid trace might be:

~~~text
onSubscribe
onNext(10)
onNext(20)
onError(source failed)
~~~

This trace is valid because `onSubscribe` appears first, items are within demand, and `onError` is the sole terminal signal.

The following trace is invalid:

~~~text
onSubscribe
onComplete
onNext(30)
~~~

Data must not be emitted after the subscription has completed.

## 8. Handling Exceptions Inside Subscriber

`onError` is an error signal sent by the Publisher. It is not a mechanism that automatically catches every exception thrown inside Subscriber code.

If `onNext` throws an exception, do not expect the Publisher to always convert that exception into `onError` for the same Subscriber. Behavior when a Subscriber throws an exception from a callback is not guaranteed as a standard error-handling path.

Subscriber should handle business errors itself inside callbacks:

~~~java
@Override
public void onNext(Item item) {
    try {
        process(item);
    } catch (RuntimeException error) {
        subscription.cancel();
        reportProcessingFailure(error);
    }
}
~~~

If a processing error must be propagated to another layer, deliver it through the application's error mechanism. Cancel the subscription when unable to continue consuming data.

## 9. Runnable Example with Java 17+

Create file **FlowProtocolValidationDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class FlowProtocolValidationDemo {
    static class RecordingSubscriber implements Flow.Subscriber<Integer> {
        final List<String> signals = new ArrayList<>();
        final boolean cancelOnFirst;
        Flow.Subscription subscription;

        RecordingSubscriber(boolean cancelOnFirst) {
            this.cancelOnFirst = cancelOnFirst;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            signals.add("onSubscribe");
            subscription.request(cancelOnFirst ? 1 : Long.MAX_VALUE);
        }

        @Override
        public void onNext(Integer item) {
            signals.add("onNext: " + item);
            if (cancelOnFirst) {
                subscription.cancel();
            }
        }

        @Override
        public void onError(Throwable error) {
            signals.add("onError: " + error.getMessage());
        }

        @Override
        public void onComplete() {
            signals.add("onComplete");
        }
    }

    static class SlowSubscriber implements Flow.Subscriber<Integer> {
        volatile Flow.Subscription subscription;
        final CountDownLatch firstItem = new CountDownLatch(1);
        final CountDownLatch secondItem = new CountDownLatch(1);
        final CountDownLatch terminal = new CountDownLatch(1);

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            if (item == 10) {
                firstItem.countDown();
            } else if (item == 20) {
                secondItem.countDown();
            }
        }

        @Override
        public void onError(Throwable error) {
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }
    }

    static void exceptionalTermination() {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(Runnable::run, 8)) {
            RecordingSubscriber subscriber = new RecordingSubscriber(false);
            publisher.subscribe(subscriber);
            publisher.submit(7);
            publisher.closeExceptionally(
                    new IllegalStateException("source failed")
            );

            System.out.println("error signals: " + subscriber.signals);
        }
    }

    static void invalidDemand() {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(Runnable::run, 8)) {
            publisher.subscribe(new Flow.Subscriber<Integer>() {
                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    subscription.request(0);
                }

                @Override
                public void onNext(Integer item) {
                    throw new AssertionError("No item expected");
                }

                @Override
                public void onError(Throwable error) {
                    System.out.println("invalid demand: "
                            + error.getClass().getSimpleName());
                }

                @Override
                public void onComplete() {
                    throw new AssertionError("No completion expected");
                }
            });
        }
    }

    static void cancellation() {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(Runnable::run, 8)) {
            RecordingSubscriber subscriber = new RecordingSubscriber(true);
            publisher.subscribe(subscriber);
            publisher.submit(1);
            publisher.submit(2);
            publisher.close();

            System.out.println("cancel signals: " + subscriber.signals);
        }
    }

    static void slowSubscriber() throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 1)) {
            SlowSubscriber subscriber = new SlowSubscriber();
            publisher.subscribe(subscriber);

            publisher.submit(10);
            if (!subscriber.firstItem.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("first item timed out");
            }

            int acceptedLag = publisher.offer(20, (target, item) -> false);
            AtomicBoolean dropped = new AtomicBoolean();
            int droppedLag = publisher.offer(30, (target, item) -> {
                dropped.set(true);
                return false;
            });

            if (acceptedLag < 0 || droppedLag >= 0 || !dropped.get()) {
                throw new AssertionError("Unexpected offer/drop result: "
                        + acceptedLag + ", " + droppedLag);
            }

            System.out.println("slow first: 10");
            System.out.println("offer dropped: 30");

            subscriber.subscription.request(1);
            if (!subscriber.secondItem.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("second item timed out");
            }

            publisher.close();
            if (!subscriber.terminal.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("terminal signal timed out");
            }
            System.out.println("slow second: 20");
            System.out.println("slow terminal: complete");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        exceptionalTermination();
        invalidDemand();
        cancellation();
        slowSubscriber();
    }
}
~~~

Compile and run:

~~~bash
javac FlowProtocolValidationDemo.java
java FlowProtocolValidationDemo
~~~

Stdout result:

~~~text
error signals: [onSubscribe, onNext: 7, onError: source failed]
invalid demand: IllegalArgumentException
cancel signals: [onSubscribe, onNext: 1]
slow first: 10
offer dropped: 30
slow second: 20
slow terminal: complete
~~~

Explanation:

- The error path emits one item and then terminates with `onError`; there is no `onComplete`.
- Requesting 0 produces `onError(IllegalArgumentException)`.
- Subscriber cancels right after the first item so it does not receive the second item or terminal callback.
- The slow Subscriber requests only one item. Item 20 stays in the buffer, and item 30 is dropped when the buffer is full. After requesting more, item 20 is delivered and Publisher completes.

The example uses a direct executor for the error and cancellation cases so callback traces are easy to observe. The slow Subscriber scenario uses a separate executor and latches to synchronize on real callbacks rather than relying on fixed sleep durations.

## 10. Common Pitfalls When Validating

**Checking only data without checking order:** verify `onSubscribe` is first and the terminal signal is last.

**Assuming onError can be followed by onComplete:** the two terminal signals are mutually exclusive on the same subscription.

**Treating cancel as onComplete:** `cancel` is a stop request, not a normal completion signal.

**Requesting unboundedly for a slow Subscriber:** this can cause data to pile up in the application's internal queues. Adjust demand to consumption capacity.

**Using submit on a thread not allowed to block:** `submit` can wait when the buffer is full. Choose `offer` or a suitable emission architecture if the calling thread must stay responsive to other work.

**Using offer while ignoring negative return values:** a negative value reports an item was dropped for at least one Subscriber. Record and apply an explicit data-loss policy.

**Assuming cancel stops all callbacks instantaneously:** cancellation can race with signals already being dispatched. Design callbacks to be safe with cancellation state.

**Using Thread.sleep to wait for callbacks in tests:** use `CountDownLatch`, `CompletableFuture`, or deterministic synchronization mechanisms for stable tests.

**Letting exceptions escape from onNext:** Subscriber must handle errors inside the callback and cancel or report the error at the application layer if unable to continue.

## 11. Validation Checklist

- Record traces of all callbacks per subscription.
- Verify `onSubscribe` precedes `onNext` and terminal signals.
- Check that `onNext` count does not exceed demand.
- Check that requesting 0 or a negative number leads to `onError`.
- Check that `onError` and `onComplete` are mutually exclusive.
- Check that there are no signals after a terminal signal.
- Test canceling before receiving any data and canceling inside `onNext`.
- Verify Publisher stops emitting after processing `cancel`.
- Test slow Subscribers with bounded buffers.
- Verify `submit` can block and `offer` can drop.
- Check drop handlers and negative return values from `offer`.
- Use latches or futures for test synchronization instead of sleep.
- Handle exceptions thrown inside Subscriber callbacks.

Flow requires a clear protocol: Subscriber registers, requests data, receives items within demand limits, and ends with a single terminal signal. Testing errors, cancellation, and slow consumers helps verify that the Publisher obeys the protocol, bounds buffering, and handles abnormal situations properly.
