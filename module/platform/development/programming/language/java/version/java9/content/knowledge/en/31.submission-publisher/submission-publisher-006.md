# Closing SubmissionPublisher Normally or with an Error

## Objectives

After this lesson, you can:

- Distinguish between `SubmissionPublisher.close()` and `closeExceptionally(Throwable)`.
- Choose the terminal signal matching the outcome of the data stream.
- Understand how closing the publisher affects current subscribers and subscribers that register afterward.
- Know why returning from `close()` does not mean every subscriber has finished processing the terminal signal.
- Inspect closed state using `isClosed()` and `getClosedException()`.
- Safely manage the executor and errors when closing a publisher.

## 1. Two Ways to Terminate a SubmissionPublisher

`SubmissionPublisher<T>` is a built-in asynchronous publisher in the JDK that implements `Flow.Publisher<T>`. The publisher accepts items via `submit` or `offer` and delivers them to current subscribers in order, depending on demand and the publishing policy.

When the data source is finished, the application needs to terminate the publisher. Java provides two ways:

~~~java
publisher.close();
publisher.closeExceptionally(error);
~~~

| Method | Terminal Signal | Meaning |
|---|---|---|
| `close()` | `onComplete()` | Source completed normally, without error |
| `closeExceptionally(error)` | `onError(error)` | Source terminated due to an error |

Both methods mark the publisher as closed and reject further submissions. They do not discard or alter already submitted items into a different outcome. Subscribers receive the terminal signal according to the Flow protocol.

Choose the method based on the actual outcome:

- Reading a file, query, or stream processing completed successfully: call `close()`.
- The data source failed and cannot continue: call `closeExceptionally(cause)`.
- Do not use `close()` to hide an error that occurred; if subscribers need to know the stream failed, emit `onError` via `closeExceptionally`.

## 2. close(): Normal Completion

When calling:

~~~java
publisher.close();
~~~

`SubmissionPublisher` emits `onComplete()` to current subscribers and rejects subsequent publish calls.

A subscriber handles the normal signal in its callback:

~~~java
@Override
public void onComplete() {
    System.out.println("source completed");
}
~~~

The completion signal indicates the publisher will emit no further items for that subscription. This is a one-way terminal signal; a subscriber cannot ask the publisher to reopen.

A closed publisher cannot be reused to emit a new batch of data. If the application needs a new stream, create another `SubmissionPublisher`.

### 2.1. Already Submitted Items and Completion Signals

`SubmissionPublisher` delivers items asynchronously. Items already accepted for a subscriber are processed in order prior to the corresponding terminal signal, provided they are not dropped and the subscriber has demand to receive them.

Subscribers must continue requesting data per the Flow contract. Closing the publisher does not increase demand on a subscriber's behalf and does not turn a dropped item into a delivered item.

If a subscriber has no remaining demand or has cancelled its subscription, do not assume every item was processed. Design subscribers and publishing policies to match data requirements.

## 3. closeExceptionally(): Error Termination

When the source cannot continue due to an error, call:

~~~java
publisher.closeExceptionally(cause);
~~~

The publisher emits `onError(cause)` to current subscribers. Subscribers can log, release resources, or complete a future exceptionally:

~~~java
@Override
public void onError(Throwable error) {
    System.err.println("stream failed: " + error.getMessage());
}
~~~

`closeExceptionally` does not throw `cause` itself synchronously in place of the callback. It turns the error into the publisher's terminal signal. The caller may still receive a different exception if the executor cannot schedule callbacks; passing `null` as `error` throws `NullPointerException`.

Do not keep calling `submit` to emit data after closing exceptionally. If you want to retry a source, create a new publisher for the new run and define clearly which subscribers should resubscribe.

## 4. Subscribers Registering After the Publisher Is Closed

An important property of `SubmissionPublisher` is that subscribers registering after the publisher closes still receive the terminal signal:

- If the publisher closed normally, the new subscriber receives `onSubscribe` followed by `onComplete`.
- If the publisher closed exceptionally, the new subscriber receives `onSubscribe` followed by `onError` with the corresponding closing error.

Late subscribers do not receive items submitted prior to registration. `SubmissionPublisher` is not a replay publisher or history store.

This is useful when a component subscribes late and only needs to know how the source terminated. If replaying past data is needed, the application must store and replay it using a separate mechanism.

## 5. Closing the Publisher Does Not Mean Callbacks Have Finished Running

Neither `close()` nor `closeExceptionally()` guarantees that every subscriber has finished its callback when the method returns. Signal delivery is asynchronous and depends on the executor.

For example:

~~~java
publisher.close();
// Do not infer that every onComplete() has finished running here.
~~~

If the application needs to wait for subscribers to finish processing the final signal, build an acknowledgment mechanism in the subscriber, such as a `CompletableFuture`, `CountDownLatch`, or the future returned by `consume(consumer)`.

Do not shut down the executor immediately after calling close if that executor still needs to run pending callbacks. Wait for subscribers to finish necessary work, and only then shut down the application-owned executor.

`SubmissionPublisher` does not own the lifecycle of the executor passed to its constructor. Closing the publisher does not automatically shut down a shared executor.

## 6. Checking Closed State

Two useful methods:

~~~java
boolean closed = publisher.isClosed();
Throwable failure = publisher.getClosedException();
~~~

- `isClosed()` returns `true` when the publisher no longer accepts submissions.
- `getClosedException()` returns the error passed to `closeExceptionally`, or `null` if the publisher is not yet closed or closed normally.

Because `getClosedException()` returns `null` both when open and when closed normally, combine it with `isClosed()`:

| isClosed | getClosedException | Interpretation |
|---|---|---|
| `false` | `null` | Publisher is still open |
| `true` | `null` | Publisher closed normally |
| `true` | Non-null error | Publisher closed exceptionally |

This is state information for observation and diagnostics. Do not use status reads to replace synchronization between threads or to predict that a subsequent publish operation will definitely succeed.

## 7. Closing Is a One-Way Operation

Both methods take effect only if the publisher is not yet closed. Once closed:

- Calling `close()` again does not reopen the publisher.
- Calling `closeExceptionally()` after normal closure does not change the terminal signal to an error.
- Calling `close()` after exceptional closure does not clear the recorded error.
- `submit` or `offer` after closing is rejected, typically with `IllegalStateException`.

Therefore, if multiple threads can decide to terminate the same publisher, the application must agree on which component is responsible for closing and handle races among success, error, and cancellation. Do not assume a later close call can override an earlier decision.

## 8. Complete Example: Closing Normally and Closing with an Error

Create file **SubmissionPublisherCloseDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class SubmissionPublisherCloseDemo {

    private static final class LoggingSubscriber
            implements Flow.Subscriber<Integer> {

        private final String name;
        private final CompletableFuture<Void> terminal =
                new CompletableFuture<>();

        private Flow.Subscription subscription;

        LoggingSubscriber(String name) {
            this.name = name;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println(name + " subscribed");
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println(name + " item: " + item);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println(name + " failed: "
                    + error.getClass().getSimpleName());
            terminal.complete(null);
        }

        @Override
        public void onComplete() {
            System.out.println(name + " completed");
            terminal.complete(null);
        }

        void awaitTerminal() throws Exception {
            terminal.get(5, TimeUnit.SECONDS);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "publisher-demo"));

        SubmissionPublisher<Integer> normalPublisher =
                new SubmissionPublisher<>(executor, 8);
        SubmissionPublisher<Integer> failedPublisher =
                new SubmissionPublisher<>(executor, 8);

        try {
            LoggingSubscriber normal =
                    new LoggingSubscriber("normal");

            normalPublisher.subscribe(normal);
            normalPublisher.submit(10);
            normalPublisher.submit(20);
            normalPublisher.close();

            // close() only emits the signal; await callback completion separately.
            normal.awaitTerminal();

            System.out.println("normal closed = "
                    + normalPublisher.isClosed());
            System.out.println("normal close exception = "
                    + (normalPublisher.getClosedException() == null));

            // Late subscriber receives only the terminal signal.
            LoggingSubscriber lateNormal =
                    new LoggingSubscriber("late normal");
            normalPublisher.subscribe(lateNormal);
            lateNormal.awaitTerminal();

            LoggingSubscriber failed =
                    new LoggingSubscriber("error");

            failedPublisher.subscribe(failed);
            failedPublisher.submit(30);

            IllegalStateException cause =
                    new IllegalStateException("source failed");
            failedPublisher.closeExceptionally(cause);

            failed.awaitTerminal();

            System.out.println("error closed = "
                    + failedPublisher.isClosed());
            System.out.println("error close exception = "
                    + failedPublisher.getClosedException()
                            .getClass().getSimpleName());

            LoggingSubscriber lateError =
                    new LoggingSubscriber("late error");
            failedPublisher.subscribe(lateError);
            lateError.awaitTerminal();

            try {
                normalPublisher.submit(99);
                System.out.println("submit after close = accepted");
            } catch (IllegalStateException expected) {
                System.out.println("submit after close = rejected");
            }
        } finally {
            // Both publishers are already closed; repeated calls do not change the outcome.
            normalPublisher.close();
            failedPublisher.close();

            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out SubmissionPublisherCloseDemo.java
java -cp out SubmissionPublisherCloseDemo
~~~

Exact output:

~~~text
normal subscribed
normal item: 10
normal item: 20
normal completed
normal closed = true
normal close exception = true
late normal subscribed
late normal completed
error subscribed
error item: 30
error failed: IllegalStateException
error closed = true
error close exception = IllegalStateException
late error subscribed
late error failed: IllegalStateException
submit after close = rejected
~~~

The example uses a single-thread executor so callbacks execute in an easy-to-observe order. Subscribers request one item at a time and signal completion upon receiving the terminal signal. The late-subscriber check illustrates that the publisher retains its closed state, without replaying old items.

## 9. Handling Errors in the Publisher Lifecycle

A publisher can encounter errors at multiple stages:

- The data source fails before emitting items.
- The executor rejects a delivery task.
- A drop handler throws an exception.
- A subscriber throws an exception inside a callback.

When the source cannot continue, close exceptionally with an appropriate cause. If an error occurs in the executor or during delivery, do not assume every subscriber received the same set of items; delivery may not complete uniformly.

Subscribers should guard their own callbacks. An exception thrown by a subscriber can cause that subscriber's subscription to be cancelled. The handler passed to `SubmissionPublisher`'s constructor only plays the role described in the API documentation for exceptions in `onNext`; do not treat it as a general handler for all errors in `onSubscribe`, `onError`, and `onComplete`.

If high reliability is required, record source state, terminal errors, and delivery metrics at the application layer. Do not rely solely on `closeExceptionally` returning to conclude that every subscriber has finished handling the error.

## 10. Common Pitfalls

### Calling close() When the Source Actually Failed

Subscribers will receive `onComplete` and may mistakenly assume data is complete. Use `closeExceptionally(cause)` if the stream ended due to an error.

### Thinking close() Waits for All Subscribers

Closing emits the signal asynchronously. Use a future or latch at the subscriber to wait for callbacks if needed.

### Shutting Down the Executor Immediately After Closing

Callbacks may still be sitting in the queue. Wait for subscribers to complete before shutting down an application-owned executor.

### Continuing to Submit After Closing

The publisher does not accept new items after entering a terminal state. Create a new publisher for a new data emission run.

### Treating getClosedException() == null as Proof the Publisher Is Open

A null value can mean the publisher is not yet closed or closed normally. Check `isClosed()` as well.

### Using closeExceptionally to Throw an Error Back to the Caller

The method emits `onError` to subscribers. It does not replace throw/catch in the calling thread; the caller must handle the error where it arises.

### Thinking Late Subscribers Will Receive Old Data

Late subscribers receive only the subscription and the corresponding terminal signal. To replay data, store and emit it using a different mechanism.

### Calling Both close and closeExceptionally to Change State

Closing a publisher is one-way. Subsequent calls do not replace an already established terminal state.

## 11. Checklist

- [ ] Chose `close()` for normal completion.
- [ ] Chose `closeExceptionally(cause)` when the source terminates due to an error.
- [ ] Understood the publisher does not accept submissions after closing.
- [ ] Accounted for current subscribers and subscribers registering after close.
- [ ] Understood calling close does not guarantee callbacks have finished.
- [ ] Awaited subscribers if confirmation of terminal signal processing is needed.
- [ ] Managed the executor independently from the publisher lifecycle.
- [ ] Used `isClosed()` together with `getClosedException()` to read state.
- [ ] Handled races among threads trying to close the same publisher.
- [ ] Tested both normal and exceptional termination paths.

## 12. References

- [Java SE 17 API: SubmissionPublisher](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html)
- [Java SE 11 API: SubmissionPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html)