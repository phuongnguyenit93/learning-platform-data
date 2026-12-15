# Unsubscribing and Scheduled Events in Flow

Java 9 adds the Flow API in the **java.util.concurrent** package to build asynchronous data streams with demand control (backpressure). A Subscriber can stop receiving data by calling **Flow.Subscription.cancel()**. However, canceling a subscription and stopping an already-scheduled task are two operations with separate lifecycles.

The key thing to remember is that `cancel()` asks the Publisher to eventually stop sending signals to that Subscriber. It does not guarantee that every pending signal disappears immediately. If a Publisher uses a `ScheduledExecutorService` to emit periodic events, a Subscriber canceling its subscription does not automatically stop the Publisher's periodic task.

## 1. Components in the Flow API

The Flow API models a data stream via four components:

| Component | Role |
|---|---|
| Flow.Publisher<T> | Source emitting items of type T to Subscribers |
| Flow.Subscriber<T> | Component receiving and processing items |
| Flow.Subscription | Link between one Publisher and one Subscriber, managing demand and cancellation |
| Flow.Processor<T,R> | Both receives data as a Subscriber and emits data as a Publisher |

Typical lifecycle:

1. Subscriber calls `publisher.subscribe(subscriber)`.
2. Publisher calls `subscriber.onSubscribe(subscription)`.
3. Subscriber calls `subscription.request(n)` to indicate how many items it wants to receive.
4. Publisher emits items via `onNext(item)` per demand.
5. The stream may end with `onComplete()` or fail with `onError(error)`.
6. Subscriber may call `subscription.cancel()` when it no longer wants to receive data.

Flow interfaces correspond to the Reactive Streams model and have been available since Java 9. `request(n)` is the backpressure mechanism: Subscriber controls the amount of requested data, helping Publisher avoid pushing unbounded data into a slow Subscriber.

## 2. What Does Subscription.cancel() Do?

`Flow.Subscription.cancel()` requests the Publisher to stop sending messages to the corresponding Subscriber:

~~~java
subscription.cancel();
~~~

The method returns void. It does not create a new subscription and does not close the entire Publisher.

A subscription represents the relationship between a specific Subscriber and Publisher. Therefore:

- Canceling one subscription only stops delivery to that Subscriber.
- Other Subscribers on the same Publisher can continue receiving data.
- Subscriber should call `cancel()` on the subscription passed by Publisher into `onSubscribe()`.
- `cancel()` can be called when data is no longer needed, such as after receiving enough items or when a user requests to stop.

Do not use `request(0)` to cancel. Under the Flow API, requesting a count less than or equal to 0 causes the Subscriber to receive `onError()` with `IllegalArgumentException`. To stop receiving data, call `cancel()`.

## 3. Canceling a Subscription Does Not Immediately Stop All Signals

This is the most important detail of this topic.

According to the Java 9 Javadoc, `cancel()` takes effect in an eventual and best-effort manner. **Publisher may still send additional messages after Subscriber calls cancel().** A canceled subscription is also not guaranteed to receive `onComplete()` or `onError()`.

This happens because when `cancel()` is called:

- An `onNext()` call may already be running.
- A signal may already be queued in a buffer or executor.
- Publisher may not have finished processing the cancellation request yet.
- A data-emission task may have started before the cancellation point.

Therefore, do not assume that after the line `subscription.cancel()`, the `onNext()` callback cannot execute again. Subscribers must safely handle in-flight or already-scheduled callbacks, especially when they access resources about to be released.

For example, if a Subscriber cancels after the third item:

~~~java
public void onNext(Integer item) {
    if (++received == 3) {
        subscription.cancel();
    }
}
~~~

The code asks the Publisher to stop sending thereafter. However, an already-emitted or queued signal can still arrive. If processing logic is stateful, protect resource closing and cleanup operations so they are not executed repeatedly or access already-closed resources.

After canceling, Subscriber should not expect `onComplete()` as a cancellation confirmation. If the application needs internal confirmation that a stop request was issued, manage state itself or use a separate synchronization mechanism.

## 4. Canceling from onSubscribe() or onNext()

Subscriber receives `Flow.Subscription` in `onSubscribe()`. It can store the subscription for use in subsequent callbacks:

~~~java
class LimitedSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(Long.MAX_VALUE);
    }

    @Override
    public void onNext(Integer item) {
        System.out.println("Received: " + item);

        if (++received == 3) {
            subscription.cancel();
        }
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Completed");
    }
}
~~~

In the example, Subscriber requests effectively unbounded data via `Long.MAX_VALUE`, then actively cancels upon receiving three items.

Another option is requesting in small increments. For instance, Subscriber calls `request(1)` in `onSubscribe()` and requests one more item after finishing each `onNext()`. This controls pending data volume and fits when processing each item is time-consuming.

Do not invoke Subscriber methods directly from a Publisher to bypass the Flow protocol. Publisher must emit signals through the subscription and preserve per-Subscriber callback ordering.

## 5. Scheduled Events Are a Separate Task

A Publisher can generate periodic events using `ScheduledExecutorService`, such as emitting system status every second:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> periodicTask =
        scheduler.scheduleAtFixedRate(
                () -> publisher.submit(nextEvent()),
                0,
                1,
                TimeUnit.SECONDS
        );
~~~

`ScheduledExecutorService` returns a `ScheduledFuture<?>` when scheduling a task. This object manages the lifecycle of the scheduled task itself.

To stop the periodic task, you must cancel the `ScheduledFuture`:

~~~java
periodicTask.cancel(false);
scheduler.shutdown();
~~~

Meaning:

- `periodicTask.cancel(false)` prevents future runs; if a run has already started, it is allowed to finish.
- `periodicTask.cancel(true)` attempts to interrupt the running thread if possible. This is only an interruption attempt, not a guarantee of immediate termination if the code does not respond to interruption.
- `scheduler.shutdown()` stops accepting new tasks and allows currently running tasks to finish.
- `awaitTermination()` can be used if waiting for the scheduler to finish before releasing related resources is required.

**Canceling a Flow.Subscription does not cancel a ScheduledFuture.** If the Subscriber stops receiving data while the Publisher still has a periodic task, that task can keep running and calling `submit()` even though the Subscriber has left the stream.

Conversely, canceling `ScheduledFuture` only stops the scheduled event-emission task. It does not automatically cancel other subscriptions or send a terminal signal to all Subscribers.

## 6. Stopping a Periodic Publisher in the Right Order

`SubmissionPublisher<T>` is a built-in Publisher in Java 9, supporting asynchronous emission via an Executor and per-Subscriber buffering.

If a Publisher class owns a periodic task, it should manage all three resources:

1. `ScheduledFuture` representing the event-emission task.
2. `ScheduledExecutorService` executing the periodic task.
3. `SubmissionPublisher` delivering events to Subscribers.

When stopping the entire periodic Publisher, the order should be:

1. Cancel `ScheduledFuture` to prevent new emissions.
2. Shut down the scheduler and wait for any active execution to finish if needed.
3. Call `SubmissionPublisher.close()` to stop accepting further submissions and send `onComplete()` to active Subscribers.

Example of a Publisher class managing a periodic task:

~~~java
class PeriodicPublisher<T> extends SubmissionPublisher<T> {
    private final ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final ScheduledFuture<?> periodicTask;

    PeriodicPublisher(
            Executor executor,
            int maxBufferCapacity,
            Supplier<? extends T> supplier,
            long period,
            TimeUnit unit) {
        super(executor, maxBufferCapacity);

        periodicTask = scheduler.scheduleAtFixedRate(
                () -> submit(supplier.get()),
                0,
                period,
                unit
        );
    }

    @Override
    public void close() {
        periodicTask.cancel(false);
        scheduler.shutdown();

        try {
            scheduler.awaitTermination(5, TimeUnit.SECONDS);
        } catch (InterruptedException exception) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }

        super.close();
    }
}
~~~

This example illustrates two levels of stopping: canceling `ScheduledFuture` to halt the periodic source and closing the Publisher to end the delivery stream. In real applications, pick an appropriate timeout and handle cases where the scheduler has not terminated within the wait period.

If only one Subscriber leaves the stream, do not close a Publisher shared across all Subscribers. Cancel only that Subscriber's subscription; keep the periodic task if other Subscribers still need data.

## 7. Differences Between close(), closeExceptionally(), and cancel()

The three operations have different scopes:

| Operation | Scope | Result |
|---|---|---|
| `subscription.cancel()` | One Subscriber–Publisher relationship | Publisher eventually stops sending data to that Subscriber; pending signals may still arrive |
| `publisher.close()` | Entire `SubmissionPublisher` | Stops accepting new submissions and sends `onComplete()` to active Subscribers |
| `publisher.closeExceptionally(error)` | Entire `SubmissionPublisher` | Stops accepting new submissions and sends `onError(error)` to active Subscribers |

`close()` does not replace canceling a periodic task. If a `ScheduledFuture` keeps running and calls `submit()` after the Publisher is closed, the next `submit` may throw `IllegalStateException`.

Therefore, a Publisher that owns an emission schedule needs to cancel its periodic task before calling `close()`. If a Subscriber has already canceled, do not expect that Subscriber to receive `onComplete()` from a later `close()` call.

## 8. Complete Example: Subscriber Cancels While Publisher Continues Scheduled Emission

The program below shows two independent lifecycles:

- Subscriber cancels its subscription after receiving three items.
- Publisher's periodic task continues emitting further events.
- Only when `close()` is called does the Publisher class cancel the periodic task, shut down the scheduler, and close `SubmissionPublisher`.

Save the program as **FlowCancellationDemo.java**.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class FlowCancellationDemo {

    private static final class PeriodicPublisher
            extends SubmissionPublisher<Integer> {
        private final ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        private final AtomicInteger sequence = new AtomicInteger();
        private final AtomicBoolean subscriptionCancelled =
                new AtomicBoolean();
        private final CountDownLatch postCancelPublications =
                new CountDownLatch(2);
        private final ScheduledFuture<?> periodicTask;

        PeriodicPublisher() {
            periodicTask = scheduler.scheduleAtFixedRate(() -> {
                submit(sequence.incrementAndGet());
                if (subscriptionCancelled.get()) {
                    postCancelPublications.countDown();
                }
            }, 0, 20, TimeUnit.MILLISECONDS);
        }

        void markSubscriptionCancelled() {
            subscriptionCancelled.set(true);
        }

        boolean awaitPostCancelPublications() throws InterruptedException {
            return postCancelPublications.await(5, TimeUnit.SECONDS);
        }

        boolean isScheduledTaskCancelled() {
            return periodicTask.isCancelled();
        }

        @Override
        public void close() {
            periodicTask.cancel(false);
            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException exception) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
            super.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        PeriodicPublisher publisher = new PeriodicPublisher();
        CountDownLatch cancellationRequested = new CountDownLatch(1);
        AtomicBoolean receivedError = new AtomicBoolean();

        publisher.subscribe(new Flow.Subscriber<Integer>() {
            private Flow.Subscription subscription;
            private int received;

            @Override
            public void onSubscribe(Flow.Subscription subscription) {
                this.subscription = subscription;
                subscription.request(Long.MAX_VALUE);
            }

            @Override
            public void onNext(Integer item) {
                if (++received == 3) {
                    subscription.cancel();
                    publisher.markSubscriptionCancelled();
                    cancellationRequested.countDown();
                }
            }

            @Override
            public void onError(Throwable throwable) {
                receivedError.set(true);
                cancellationRequested.countDown();
            }

            @Override
            public void onComplete() {
            }
        });

        boolean cancelled =
                cancellationRequested.await(5, TimeUnit.SECONDS);
        boolean producerContinued = cancelled
                && publisher.awaitPostCancelPublications();

        publisher.close();

        if (!cancelled || !producerContinued || receivedError.get()) {
            throw new IllegalStateException(
                    "Flow cancellation demo did not complete as expected");
        }

        System.out.println(
                "subscription cancellation requested: " + cancelled);
        System.out.println(
                "scheduled publisher continued after cancellation: "
                        + producerContinued);
        System.out.println(
                "scheduled task cancelled: "
                        + publisher.isScheduledTaskCancelled());
        System.out.println(
                "publisher closed: " + publisher.isClosed());
    }
}
~~~

Compile and run on Java 9 or higher:

~~~bash
javac --release 9 FlowCancellationDemo.java
java FlowCancellationDemo
~~~

Stdout result:

~~~text
subscription cancellation requested: true
scheduled publisher continued after cancellation: true
scheduled task cancelled: true
publisher closed: true
~~~

The first two lines confirm that canceling a subscription does not automatically stop the Publisher's scheduler. The last two lines confirm that `close()` canceled the periodic task and closed `SubmissionPublisher`.

The program does not print individual items because callbacks can run asynchronously and Flow permits some in-flight signals to arrive after `cancel()` is called. The example checks lifecycle states only so execution results remain deterministic.

## 9. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Solution |
|---|---|---|
| Thinking `cancel()` stops all callbacks immediately | Overlooks in-flight or already-queued signals | Prepare callbacks to handle post-cancel requests safely |
| Waiting for `onComplete()` after `cancel()` | May wait forever since a canceled subscription is not required to receive terminal signals | Track cancellation state yourself or use a separate latch/confirmation mechanism |
| Canceling subscription but forgetting `ScheduledFuture` | Periodic task keeps running and generating events | Keep `ScheduledFuture` and call `cancel()` when stopping the emission source |
| Closing `SubmissionPublisher` before stopping periodic task | Task may call `submit()` after `close()` and hit `IllegalStateException` | Cancel task, await current run completion, then close Publisher |
| Calling `publisher.close()` when only one Subscriber wants to leave | Other Subscribers are also terminated | Cancel only the subscription of the leaving Subscriber |
| Using `request(0)` to stop receiving data | Subscriber receives `onError` with `IllegalArgumentException` | Use `subscription.cancel()` |
| Assuming `cancel(false)` interrupts a running task | Current execution may still continue | Wait for task completion or use `cancel(true)` when task supports interruption |
| Releasing resources immediately after `cancel()` | In-flight callback may access closed resources | Synchronize shutdown and make cleanup idempotent under repeated calls |

## 10. Key Takeaways

- The Flow API was added in Java 9 and uses Publisher, Subscriber, Subscription, and Processor to exchange data with backpressure.
- Subscriber calls `request(n)` to demand data and `cancel()` to request stopping reception.
- `cancel()` has eventual, best-effort effect; pending signals may still arrive after calling it.
- A canceled Subscription is not guaranteed to receive `onComplete()` or `onError()`.
- Canceling a subscription affects only one Subscriber; it does not automatically stop the Publisher or `ScheduledFuture`.
- To stop a periodic emission task, cancel `ScheduledFuture` and shut down `ScheduledExecutorService`.
- With `SubmissionPublisher`, stop the data-generation task first, then call `close()` to finish the Publisher.
- Close a shared Publisher only when ending the stream for all active Subscribers.
- Design callbacks and cleanup to tolerate races between `cancel()`, in-flight signals, and scheduled tasks.

## References

- [Flow.Subscription — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/concurrent/Flow.Subscription.html)
- [Flow — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/concurrent/Flow.html)
- [SubmissionPublisher — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/concurrent/SubmissionPublisher.html)
- [ScheduledExecutorService — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/concurrent/ScheduledExecutorService.html)
