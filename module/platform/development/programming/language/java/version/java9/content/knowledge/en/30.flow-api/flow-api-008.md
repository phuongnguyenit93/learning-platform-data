# Per-Subscriber Signal Serialization in Java Flow

## 1. What Is Signal Serialization?

Java Flow is the reactive streams API introduced into the JDK in Java 9. Publisher emits data, Subscriber receives data, and Subscription coordinates reception demand. A Publisher can emit signals from multiple threads or use an executor to invoke Subscriber asynchronously.

Even though callbacks may execute on multiple threads, the Publisher must ensure that signal invocations for the same Subscriber registration are serialized. The methods `onSubscribe`, `onNext`, `onError`, and `onComplete` must not overlap; a preceding signal must have a happens-before relationship with the subsequent signal.

This means:

- `onNext` for the same Subscriber does not run concurrently on two threads.
- `onError` or `onComplete` arrives only after previously emitted `onNext` calls.
- No new `onNext` occurs after a terminal signal `onError` or `onComplete`.
- `onSubscribe` must be called before the remaining signals of that registration.
- Publisher can use different threads for consecutive callbacks, provided they are invoked sequentially.

Serialization is a guarantee about ordering and non-overlapping invocation. It does not require all callbacks to run on the same thread.

## 2. Guarantee Scope: Per Subscriber, Not Whole Publisher

A Publisher can serve multiple Subscribers. Each Subscriber has its own Subscription and reception demand. A Publisher can process two Subscribers concurrently to utilize multiple threads.

For example, at the same point in time:

- Subscriber A is processing `onNext` on the first thread.
- Subscriber B is processing `onNext` on the second thread.
- Subscriber A must not receive another callback before A's current callback finishes.

Therefore, serialization applies separately to the signal stream of each Subscriber registration. It does not create a global callback queue across all Subscribers.

If the same Subscriber object is registered independently with multiple Publishers, each Publisher manages its own registration's signal stream. Do not assume those independent registrations share a global ordering. If they mutate shared state together, the Subscriber must synchronize that state itself.

Also distinguish callback serialization from input data ordering. When multiple producers call `submit` concurrently, ordering among competing submissions may be indeterminate. Publisher must serialize the signals chosen for each Subscriber, but the application needs a dedicated ordering point if business logic requires a deterministic global order.

## 3. Signal Lifecycle of a Registration

A typical Flow registration follows this sequence:

1. Publisher calls `onSubscribe(subscription)`.
2. Subscriber calls `request(n)` to request the number of items it wants to receive.
3. Publisher calls `onNext(item)` per granted demand.
4. Publisher terminates with exactly one terminal signal: `onComplete()` or `onError(error)`.

`onSubscribe` must precede `onNext`, `onError`, or `onComplete`. Subscriber can call `request` directly inside `onSubscribe`; Publisher must handle that request while preserving signal ordering.

`onComplete` and `onError` are terminal signals. Once a terminal signal is sent, Publisher must not continue emitting `onNext` for that registration. A registration must not terminate with both `onComplete` and `onError`.

Callbacks must be serialized even when Publisher receives requests from multiple threads. For instance, one thread calls `request` while another thread emits data; Publisher must coordinate so it does not call `onNext` overlapping with `onSubscribe` or a running `onNext`.

## 4. Serialization and Backpressure

Flow specifies not only callback order, but also the number of items the Subscriber has requested.

`Subscription.request(n)` expresses demand to receive n additional items. Publisher must not send more `onNext` calls than remaining demand. Subscriber can request more inside `onNext` once it finishes processing or is able to accept more data.

Example:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(10);
}

@Override
public void onNext(Item item) {
    process(item);
    subscription.request(1);
}
~~~

This requests 10 items initially and replenishes one unit after each processing step. In real applications, batch requests to reduce the number of `request` calls.

`request(n)` must receive a positive n. If Subscriber calls `request` with an invalid value, Publisher must handle it per the Flow contract, typically terminating the registration with `IllegalArgumentException` via `onError`.

Serialization and backpressure solve two different problems:

- Serialization ensures callbacks do not overlap and preserve ordering.
- Backpressure limits the amount of data Publisher is permitted to emit per Subscriber demand.

A Publisher can serialize perfectly yet still consume too much memory if it queues items unboundedly while a Subscriber processes slowly. Bound queues and define overflow policies.

## 5. Why Must onNext Not Be Called Concurrently?

Suppose a Subscriber updates a counter and a list:

~~~java
@Override
public void onNext(Event event) {
    count++;
    events.add(event);
}
~~~

If two `onNext` calls run concurrently, `count` can lose updates and the list can be accessed unsafely. Publisher callback serialization lets Subscriber process events one by one without separate locking for state accessed only by one registration.

However, Subscriber may still need synchronization if:

- The same Subscriber object is used by multiple independent registrations.
- Callbacks spawn asynchronous work that mutates the same state.
- State is read or written from threads outside the Subscriber.
- Subscriber shares resources with other components.

Do not interpret callback serialization to mean all data inside the application is automatically thread-safe.

## 6. Serialized Callbacks Can Run on Different Threads

Publisher may use an executor to schedule signals. The first `onNext` callback might run on `worker-1`, and the next callback might run on `worker-3`. What must hold is that the previous callback finishes before the next callback for the same registration.

Therefore, do not store thread-dependent state in `ThreadLocal` assuming every callback of a Subscriber always returns to the same thread. If state needs to persist across signals, place it inside the Subscriber object or a dedicated context.

Avoid holding internal Publisher locks while invoking a Subscriber callback. Callbacks are externally supplied code and may call back into `request()`, `cancel()`, or trigger other operations. Invoking callbacks while holding locks can cause deadlocks or stall the whole system.

## 7. Handling Reentrant Requests and Re-entrant Callbacks

Subscriber frequently calls `request()` directly inside `onSubscribe` or `onNext`. This is valid behavior and Publisher must handle requests originating right inside callbacks.

A custom Publisher should not implement `request(n)` by immediately calling `onNext` recursively. If `onNext` calls `request()` again, Publisher can create nested callback chains, growing the stack and breaking the intended serialization.

A safer implementation uses a queue and a drain loop per Subscription:

- Producer adds items to the queue.
- `request(n)` updates the demand counter.
- A work-in-progress flag or equivalent mechanism guarantees only one drain loop is active per Subscription at a time.
- The drain loop pulls items while demand remains, then invokes `onNext` sequentially.
- New requests during callbacks only update state; the active drain loop handles them after the callback returns.
- When the queue is empty and a terminal signal is pending, the drain loop emits `onComplete` or `onError` exactly once.

Do not hold monitors or queue locks while calling `onNext`. Grab needed state under lock, release the lock, and then invoke Subscriber code. After the callback, update state and continue the loop.

## 8. Error Handling and Terminal Signals

If Publisher encounters an error while emitting data, it sends `onError(error)` to the Subscriber. This signal must be serialized after previously emitted `onNext` calls and terminates the registration's signal stream.

`onComplete` signifies that Publisher finished emitting data normally. After `onComplete`, do not send further `onNext` or `onError` for that registration.

Subscriber should handle errors in `onError` and release resources it owns. Do not throw business exceptions out of `onNext` expecting Publisher to automatically convert that exception into `onError` in an arbitrary way. Catch predictable errors and decide explicitly whether to continue, cancel, or report an error.

Example:

~~~java
@Override
public void onError(Throwable error) {
    try {
        logFailure(error);
    } finally {
        releaseResources();
    }
}

@Override
public void onComplete() {
    releaseResources();
}
~~~

In real applications, `releaseResources` should be safe to call once or guarded to prevent closing the same resource multiple times.

## 9. Subscription Cancellation and Race Conditions

Subscriber calls `Subscription.cancel()` to signal it no longer wants to receive more data. Publisher should stop emitting further signals for that registration and release related queues or resources.

Cancellation can occur while Publisher is preparing `onNext`. A callback that has already started may still need to complete. Therefore, do not design logic assuming `cancel()` makes a running callback vanish instantaneously.

Scenarios to handle:

- `cancel()` called inside `onNext`.
- `cancel()` occurring concurrently with a producer adding items.
- `onError` racing with normal Publisher closing.
- Subscriber requesting more data while a terminal signal is being prepared.
- Slow Subscriber causing queues to grow.
- Executor rejecting tasks while Publisher is closing.

Each Subscription needs a clear terminal/cancelled state and must allow only one path for emitting a terminal signal. State transitions must be atomic or protected by an appropriate synchronization mechanism.

## 10. Using SubmissionPublisher for the JDK Standard Implementation

`SubmissionPublisher` is a `Flow.Publisher` implementation available since Java 9. It manages separate buffers for each Subscriber and schedules asynchronous signals via an Executor.

Initialization example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>(executor, 64);
~~~

Then register Subscribers and submit data:

~~~java
publisher.subscribe(subscriber);
publisher.submit("first");
publisher.submit("second");
publisher.close();
~~~

`SubmissionPublisher` manages signal delivery per the Flow contract. Each Subscriber receives callbacks in order without overlapping within the same registration, even when the executor has multiple workers.

Key operations:

| API | Meaning |
|---|---|
| `subscribe(subscriber)` | Register a Subscriber |
| `submit(item)` | Send an item; may block when buffer is full |
| `offer(item, handler)` | Send an item with a handling policy when unable to enqueue immediately |
| `close()` | Close Publisher normally after submitted items |
| `closeExceptionally(error)` | Close Publisher with an error |
| `estimateMaximumLag()` | Estimate maximum Subscriber lag |
| `estimateMinimumDemand()` | Estimate minimum demand across Subscribers |

`submit` can block the producer when a slow Subscriber's buffer is full. `offer` lets you define how to handle items that cannot be queued immediately, such as dropping or retrying per application policy. Consider carefully because dropping items can lose business data.

`SubmissionPublisher` is suitable when an asynchronous buffered Publisher with JDK-provided delivery mechanics is needed. If specialized emission rules are required, verify the Flow contract thoroughly before writing a custom Publisher.

## 11. Complete Example: Multiple Producers, Each Subscriber Remains Sequential

The example below sends 100 items from two concurrent producers to two Subscribers. Each Subscriber measures how many `onNext` callbacks run simultaneously. The expected result is that each Subscriber receives all 100 items and the maximum concurrent callbacks is always 1.

**File FlowSignalSerializationDemo.java:**

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.Flow;

public class FlowSignalSerializationDemo {
    private static final class TrackingSubscriber
            implements Flow.Subscriber<Integer> {
        private final String name;
        private final CountDownLatch terminal;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger maximumActive = new AtomicInteger();
        private final AtomicInteger received = new AtomicInteger();
        private volatile Throwable failure;

        TrackingSubscriber(String name, CountDownLatch terminal) {
            this.name = name;
            this.terminal = terminal;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(Integer item) {
            int current = active.incrementAndGet();
            maximumActive.accumulateAndGet(current, Math::max);
            try {
                received.incrementAndGet();
                try {
                    Thread.sleep(1);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    failure = e;
                }
            } finally {
                active.decrementAndGet();
            }
        }

        @Override
        public void onError(Throwable error) {
            failure = error;
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        void verify() {
            if (failure != null) {
                throw new IllegalStateException(name + " failed", failure);
            }
        }

        int received() {
            return received.get();
        }

        int maximumActive() {
            return maximumActive.get();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService signalExecutor = Executors.newFixedThreadPool(4);
        ExecutorService producers = Executors.newFixedThreadPool(2);
        CountDownLatch terminal = new CountDownLatch(2);
        TrackingSubscriber first = new TrackingSubscriber("A", terminal);
        TrackingSubscriber second = new TrackingSubscriber("B", terminal);
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(signalExecutor, 32);

        try {
            publisher.subscribe(first);
            publisher.subscribe(second);

            Future<?> producerA = producers.submit(() -> {
                for (int i = 0; i < 50; i++) {
                    publisher.submit(i);
                }
            });
            Future<?> producerB = producers.submit(() -> {
                for (int i = 50; i < 100; i++) {
                    publisher.submit(i);
                }
            });

            producerA.get();
            producerB.get();
            publisher.close();

            if (!terminal.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscribers did not terminate");
            }

            first.verify();
            second.verify();
            System.out.println("subscriber A received: " + first.received());
            System.out.println("subscriber A max concurrent callbacks: "
                    + first.maximumActive());
            System.out.println("subscriber B received: " + second.received());
            System.out.println("subscriber B max concurrent callbacks: "
                    + second.maximumActive());
        } finally {
            if (!publisher.isClosed()) {
                publisher.close();
            }
            producers.shutdownNow();
            signalExecutor.shutdown();
            if (!signalExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                signalExecutor.shutdownNow();
            }
        }
    }
}
~~~

Compile with Java 9 API and run on JDK 17 or higher:

~~~bash
javac --release 9 -Xlint:all FlowSignalSerializationDemo.java
java FlowSignalSerializationDemo
~~~

Output:

~~~text
subscriber A received: 100
subscriber A max concurrent callbacks: 1
subscriber B received: 100
subscriber B max concurrent callbacks: 1
~~~

Two producers send data concurrently so you should not rely on interleaving order between their values. What the example verifies is that each Subscriber receives all items and no two `onNext` callbacks overlap within the same Subscriber.

The executor has four workers so the Publisher can handle independent Subscribers on different threads. The `active` and `maximumActive` counters are placed separately in each Subscriber, so a result of 1 proves there are no concurrent callbacks within each registration.

## 12. Common Pitfalls

- **Assuming serialization requires the same thread:** the contract requires non-overlapping and ordered signals; execution thread may vary.
- **Using one global lock for all Subscribers:** eliminates parallelism across independent registrations and can cause contention.
- **Calling onNext directly from multiple producers:** can create concurrent callbacks. Use a queue and a drain loop per Subscription.
- **Calling callbacks while holding internal locks:** callbacks can call back into `request` or `cancel`, causing deadlock.
- **Calling onNext recursively from request:** easily creates nested callbacks and complicates signal ordering. Feed requests into a drain loop.
- **Ignoring demand:** Publisher must not emit beyond the number of items Subscriber requested.
- **Unbounded queues:** a slow Subscriber can cause memory to grow unboundedly. Use bounded buffers and backpressure policies.
- **Assuming concurrent producers have fixed order:** order among competing submissions is not guaranteed unless the application orders beforehand.
- **Emitting onNext after onComplete or onError:** terminal signals end the registration; do not emit further data signals.
- **Assuming cancel stops a running callback immediately:** an already-started callback may still finish; design state and cleanup to be race-safe.
- **Sharing one Subscriber across multiple registrations without synchronization:** per-registration serialization does not establish a shared order across independent Publishers.

## 13. Choosing an Implementation Approach

| Need | Approach |
|---|---|
| Emit data asynchronously to multiple Subscribers | `SubmissionPublisher` |
| Serialize callbacks in a custom Publisher | Separate queue and drain loop per Subscription |
| Emit according to Subscriber demand | Track demand from `request(n)` |
| Prevent queues from growing unboundedly | Bounded buffers and backpressure |
| Process multiple Subscribers in parallel | Multi-worker executor, independent per-Subscriber state |
| Preserve order when multiple producers compete | Order at a single emission point or attach sequence numbers |
| Complete stream normally | `onComplete` |
| Terminate stream due to error | `onError` |
| Stop receiving data | `Subscription.cancel` |

## 14. Key Takeaways

Flow requires Publishers to serialize `onSubscribe`, `onNext`, `onError`, and `onComplete` for each Subscriber registration. Callbacks of the same registration must not overlap and must preserve ordering, though they may execute on different threads. Independent Subscribers can still be processed in parallel. When writing a custom Publisher, use a separate queue and drain loop per Subscription, respect demand, do not invoke callbacks while holding locks, and handle terminal/cancel states safely. `SubmissionPublisher` is the built-in JDK choice when Flow-compliant asynchronous delivery is needed.
