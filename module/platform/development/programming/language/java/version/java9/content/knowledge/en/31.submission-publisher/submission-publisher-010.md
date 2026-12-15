# Closing Publishers and Executors by Ownership in Flow

## Objectives

Java 9's Flow API allows a `Publisher` to emit data asynchronously to `Subscriber` instances. When using `SubmissionPublisher`, an application often supplies an `Executor` to execute callbacks such as `onNext`, `onError`, and `onComplete`.

These two objects have distinct lifecycles:

- **Publisher** manages the data stream and active Subscriptions.
- **Executor** manages threads and tasks submitted to deliver data.

Closing a publisher does not mean shutting down the executor. Conversely, shutting down an executor too early can prevent subscriber callbacks from running. Each resource must be closed according to ownership and in the proper order.

## 1. Distinguishing Publisher, Subscription, and Executor

| Component | Responsibility | How to Terminate |
|---|---|---|
| `SubmissionPublisher<T>` | Emits data, buffers items, and sends signals to subscribers | `close()` or `closeExceptionally(error)` |
| `Flow.Subscription` | Manages demand and data delivery for a single subscriber | `cancel()` |
| `ExecutorService` | Runs delivery tasks and asynchronous callbacks | `shutdown()`, await `awaitTermination()`, and `shutdownNow()` if needed |

`Flow.Publisher` only defines the subscription and emission protocol; the interface has no `close()` method. `SubmissionPublisher` is a concrete implementation that supports closing the publisher and implements `AutoCloseable`.

A Subscription belongs to a specific subscriber. Calling `cancel()` stops data delivery for that subscription; it neither closes the entire publisher nor shuts down the executor.

## 2. Ownership Determines Who May Shut Down the Executor

A key principle is that the component that creates and owns a resource is responsible for terminating that resource.

| Case | Component Authorized to Close | Action |
|---|---|---|
| Application creates an ExecutorService and passes it to SubmissionPublisher | Application that created the executor | Close the publisher, then shut down the executor |
| SubmissionPublisher uses an executor injected from a shared service | Service owning the executor | Publisher only closes itself; the service manages the executor |
| Multiple publishers share one executor | Shared executor manager | Each publisher closes its own publisher instance; no publisher shuts down the shared executor |
| Using a runtime-shared executor such as the common pool | Runtime | Do not call `shutdown` or `shutdownNow` on the shared executor |

Example of a publisher receiving an application-managed executor:

~~~java
ExecutorService sharedExecutor =
        Executors.newFixedThreadPool(4);

SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(sharedExecutor, 64);
~~~

When the publisher no longer emits data, you can call `publisher.close()`. Do not call `sharedExecutor.shutdown()` if other components still need that executor.

`SubmissionPublisher` uses the passed-in executor to deliver data, but does not take ownership of the executor's lifecycle. Therefore, closing the publisher does not automatically shut down an application-supplied executor.

## 3. Closing the Publisher Normally with close()

When the producer has finished submitting items and has no more items to submit, call:

~~~java
publisher.close();
~~~

`close()` marks the publisher as normally closed. Current subscribers receive any already submitted items according to demand, followed by the `onComplete()` signal.

Key points to remember:

- Call close once the producer has finished submitting items.
- After the publisher is closed, do not submit new items; subsequent submit attempts will fail.
- close does not mean all callbacks have finished running as soon as the method returns.
- If a subscriber has not yet requested enough buffered items, delivering the terminal signal may still wait for the subscriber to consume the data.
- `isClosed()` checks the publisher's closed state, not proof that every callback has completed.

If the application needs to know when subscribers have finished processing the terminal signal, coordinate via a latch, future, or dedicated acknowledgment inside `onComplete()`.

## 4. Terminating Abnormally with closeExceptionally()

If the producer cannot continue due to an error, you can close the publisher exceptionally:

~~~java
try {
    publishData();
} catch (RuntimeException error) {
    publisher.closeExceptionally(error);
}
~~~

The publisher terminates exceptionally and notifies subscribers via `onError(error)` per the implementation's protocol.

Distinction:

| Method | Meaning | Terminal Signal |
|---|---|---|
| `close()` | Normal stream termination | `onComplete()` |
| `closeExceptionally(error)` | Error stream termination | `onError(error)` |
| `Subscription.cancel()` | A single subscriber wants no more data | Does not require the publisher to emit `onComplete()` to that subscriber |

Do not use `cancel()` to signal that the producer has finished emitting data to all subscribers. Nor should you use `closeExceptionally()` for a normal termination.

## 5. Shutting Down ExecutorService in Safe Order

For an executor owned by the application, the typical sequence is:

1. Stop producers so no new work is submitted to the publisher.
2. Call `publisher.close()` or `closeExceptionally(error)`.
3. If confirmation that subscribers received the terminal signal is needed, wait for `onComplete()` or `onError()`.
4. Call `executor.shutdown()` to reject new tasks while letting already accepted tasks continue running.
5. Call `awaitTermination(timeout, unit)` to wait for the executor to finish.
6. If the timeout expires, call `shutdownNow()` to request urgent termination and interrupt running tasks as supported by the executor.

Helper example:

~~~java
static void shutdownAndAwait(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException error) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

These methods have distinct meanings:

- `shutdown()` initiates an orderly shutdown; already submitted tasks are allowed to complete.
- `awaitTermination()` waits for the executor to finish after shutdown.
- `shutdownNow()` attempts to stop actively executing tasks via interruption and returns queued tasks that had not started.

`shutdownNow()` is only a best-effort stop request. Tasks that do not respond to interruption can keep running. Therefore, code doing I/O or long loops should support cooperative cancellation and check interrupt status.

If the thread is interrupted while waiting, clean up the executor and restore the interrupt flag with `Thread.currentThread().interrupt()`; never silently swallow InterruptedException.

## 6. Why Close the Publisher Before Shutting Down the Executor?

SubmissionPublisher uses the executor to deliver callbacks to subscribers. If the executor is shut down before the publisher finishes delivery, callback tasks may be rejected or fail to execute as intended.

Safe sequence when the application owns both resources:

~~~text
Producer finishes submitting
        |
        v
publisher.close()
        |
        v
Subscribers process remaining items
        |
        v
Subscribers receive onComplete / onError
        |
        v
executor.shutdown()
        |
        v
executor.awaitTermination(timeout)
        |
        +----> Completed: resources stopped
        |
        +----> Timed out: executor.shutdownNow()
~~~

Waiting for terminal callbacks is not required in every architecture, but if the application must ensure subscribers have finished processing before stopping a service, wait on an explicit completion signal.

An already shut-down executor can still finish tasks accepted prior to shutdown. However, awaiting terminal callbacks before shutting down makes lifecycle ordering easier to control and test.

## 7. Tracking a Subscriber's Terminal Signal

A Subscriber can use a `CountDownLatch` to signal that its terminal callback has run:

~~~java
CountDownLatch terminal = new CountDownLatch(1);

Flow.Subscriber<Integer> subscriber = new Flow.Subscriber<>() {
    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        subscription.request(Long.MAX_VALUE);
    }

    @Override
    public void onNext(Integer item) {
        process(item);
    }

    @Override
    public void onError(Throwable error) {
        try {
            logFailure(error);
        } finally {
            terminal.countDown();
        }
    }

    @Override
    public void onComplete() {
        try {
            logCompletion();
        } finally {
            terminal.countDown();
        }
    }
};
~~~

After calling `publisher.close()`, the managing thread can wait:

~~~java
if (!terminal.await(5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Subscriber did not terminate");
}
~~~

In this example the Subscriber requests `Long.MAX_VALUE`, so it has demand to receive buffered items. If the Subscriber requested only one item and stopped, the publisher might be unable to send `onComplete()` until remaining items are consumed or the subscription is cancelled.

Do not await a terminal callback if the Subscriber was cancelled and the stream protocol will no longer deliver that callback. With multiple subscribers, track each subscriber's terminal signal if the application requires all of them to finish.

## 8. Complete Example: Closing the Publisher Then an Application-Owned Executor

File `FlowResourceLifecycleDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class FlowResourceLifecycleDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(executor, 8);
        CountDownLatch terminal = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try {
            publisher.subscribe(new Flow.Subscriber<Integer>() {
                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    subscription.request(Long.MAX_VALUE);
                }

                @Override
                public void onNext(Integer item) {
                    System.out.println("item: " + item);
                }

                @Override
                public void onError(Throwable error) {
                    failure.set(error);
                    terminal.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("publisher complete");
                    terminal.countDown();
                }
            });

            publisher.submit(10);
            publisher.submit(20);

            // Producer has finished submitting items.
            publisher.close();

            if (!terminal.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Subscriber did not finish");
            }

            if (failure.get() != null) {
                throw new IllegalStateException(
                        "Subscriber failed", failure.get());
            }

            System.out.println("publisher closed: " + publisher.isClosed());
            System.out.println(
                    "executor shut down by publisher: " + executor.isShutdown());
        } catch (RuntimeException | Error error) {
            if (!publisher.isClosed()) {
                publisher.closeExceptionally(error);
            }
            throw error;
        } finally {
            if (!publisher.isClosed()) {
                publisher.close();
            }

            // Executor was created by main, so main is responsible for shutting it down.
            shutdownAndAwait(executor);
        }

        System.out.println("executor terminated: " + executor.isTerminated());
    }

    private static void shutdownAndAwait(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 -Xlint:all FlowResourceLifecycleDemo.java
java FlowResourceLifecycleDemo
~~~

Standard output:

~~~text
item: 10
item: 20
publisher complete
publisher closed: true
executor shut down by publisher: false
executor terminated: true
~~~

The output shows that the publisher closed and the subscriber received `onComplete()`, yet the executor had not been shut down immediately after the publisher closed. Afterward, `main` calls the helper to shut down the executor it owns and waits for the executor to terminate.

## 9. Common Pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| Thinking `publisher.close()` automatically shuts down the executor | Publisher and executor have independent lifecycles | The executor's owner shuts it down |
| Shutting down the executor before closing the publisher | Delivery callbacks may not have been submitted or finished executing | Close the publisher first, then terminate the executor |
| Calling `shutdown()` and assuming threads have stopped | `shutdown` only initiates termination | Wait using `awaitTermination` |
| Calling `awaitTermination` without calling `shutdown` | The executor keeps accepting new work | Call `shutdown` before waiting |
| Calling `shutdownNow` on the normal path | Can interrupt callbacks or in-flight tasks | Prefer orderly shutdown and force only upon timeout |
| Closing a shared executor from one publisher | Other publishers or services lose their executor | Only the owner of the shared executor may shut it down |
| Calling only `Subscription.cancel()` and thinking the publisher closed | Cancel applies to a single subscription | The publisher's owner calls `close` or `closeExceptionally` |
| Waiting for `onComplete` after a subscription was cancelled | Cancel does not require sending terminal callbacks like normal close | Manage cancellation state separately |
| Thinking `isClosed()` means callbacks have finished | `isClosed` only reflects publisher state | Wait on a latch/future from the terminal callback |
| Ignoring `InterruptedException` while awaiting the executor | Loses the thread stop request signal | Perform urgent shutdown and restore the interrupt flag |
| Letting producers continue submitting after `close` | The publisher stopped accepting new items | Stop producers and coordinate before calling `close` |

## 10. Lifecycle Management Checklist

- Identify who creates and owns the publisher.
- Identify whether the executor is dedicated or shared/injected from a service.
- Only the owner shuts down the executor.
- Stop producers before closing the publisher.
- Use `close()` for normal completion and `closeExceptionally()` on errors.
- Track `onComplete()` or `onError()` if confirmation that subscribers finished is required.
- Close the publisher before shutting down a dedicated executor.
- Call `shutdown` followed by `awaitTermination`; use `shutdownNow` only on timeout or urgent stop.
- Restore the interrupt flag when handling `InterruptedException`.
- Never shut down the common pool or an executor managed by another component.
- Use `cancel` for a single Subscription; use `close` for the publisher lifecycle.
- Never treat `isClosed()` as proof that all callbacks have completed.

Flow requires managing the lifecycles of publishers, subscriptions, and executors separately. By closing the publisher first, awaiting subscribers when needed, and shutting down executors according to ownership, an application can terminate data streams cleanly without dropping callbacks or prematurely stopping shared resources.