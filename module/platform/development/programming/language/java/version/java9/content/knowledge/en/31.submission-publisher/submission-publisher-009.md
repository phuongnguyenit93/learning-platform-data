# Avoiding Holding Locks While Publishing Potentially Blocking Data

When using `SubmissionPublisher` to emit events from state protected by a lock, complete the update and create a data snapshot inside the locked region, then release the lock before calling `submit` or `offer`. Publishing can wait for a subscriber to drain its buffer; the subscriber's callback might also need the very lock the producer is holding. If both sides wait on each other, the system can deadlock.

This is a critical rule when combining `SubmissionPublisher`, `synchronized` or `ReentrantLock`, and Flow callbacks. The Flow API does not require every publisher to be asynchronous or non-blocking. Specifically, `SubmissionPublisher.submit(item)` delivers asynchronously yet can block uninterruptibly when any subscriber's buffer lacks space.

## 1. Why Can Publishing Block?

`SubmissionPublisher` maintains a separate buffer for each subscriber. Buffers let producers and consumers operate at different speeds for a while. When a subscriber processes slowly or has not requested enough items, that subscriber's buffer can fill up.

Publishing methods enforce different policies:

| Method | Behavior When Buffer Space Is Lacking |
|---|---|
| `submit(item)` | Waits uninterruptibly until resources are available to deliver to current subscribers |
| `offer(item, onDrop)` | Attempts delivery; subscribers that cannot receive the item may be dropped; handler can be invoked and request a single retry |
| `offer(item, timeout, unit, onDrop)` | Waits up to timeout or until the calling thread is interrupted; then calls handler if configured, which can request a single retry |

`submit` is simple because the publisher waits for buffer space automatically, but the producer can be held for a long time. `offer` lets the application pick an overload policy, at the cost of potentially losing events without a retry or durable storage mechanism.

The return values of `submit` and `offer` are not counts of subscribers that finished processing. They provide an estimated maximum subscriber lag; for `offer` overloads, negative results indicate failed deliveries due to drops. These estimates are for monitoring, not synchronization mechanisms or sole bases for business correctness.

## 2. Deadlock When Holding a Lock During submit

Suppose a producer updates account state under `stateLock` and then emits an event. The subscriber receives the event and needs the same lock to read state or update a related structure.

A scenario can unfold as follows:

1. Producer acquires `stateLock`.
2. Producer calls `publisher.submit(event)` when the subscriber's buffer is already full.
3. `submit` waits for the subscriber to consume an item to free buffer space.
4. The subscriber's `onNext` callback needs to acquire `stateLock` before processing and returning.
5. The subscriber cannot acquire the lock because the producer still holds it; the producer cannot complete `submit` because the subscriber has not consumed an item.

`SubmissionPublisher` dispatches callbacks asynchronously, yet that does not eliminate deadlock. Callbacks can run on another thread and still need the lock the producer is holding.

Wait diagram:

```text
Producer thread                         Subscriber thread
---------------                         -----------------
acquire stateLock
submit(event)
wait for buffer space  <--------------  onNext(event)
                                        wait for stateLock
                                        cannot finish callback
                                        cannot free buffer
```

This is a circular wait between locking and backpressure. Increasing buffer size may make the bug harder to trigger, but it does not eliminate the root cause. When load increases or subscribers slow down, buffers can still fill up.

Even with other publishers, holding a lock while calling an external API is risky: the implementation might invoke callbacks synchronously, execute custom code, wait on I/O, or acquire another lock. Never invoke publishers, subscribers, listeners, or callbacks outside your control inside a critical section.

## 3. Safe Pattern: Update and Snapshot, Then Publish After Releasing the Lock

Hold the lock only long enough to protect internal state:

1. Acquire the lock.
2. Update state.
3. Create an independent, immutable event snapshot—or one no longer mutated after leaving the locked region.
4. Release the lock.
5. Call `publisher.submit(event)` or the appropriate publishing policy outside the lock.

Example:

```java
private final Object stateLock = new Object();

private int balance;
private long version;

public void deposit(int amount) {
    AccountEvent event;

    synchronized (stateLock) {
        balance += amount;
        version++;

        // Snapshot is created while state is protected.
        event = new AccountEvent(version, balance);
    }

    // Do not hold stateLock while publishing data.
    publisher.submit(event);
}

record AccountEvent(long version, int balance) {}
```

`AccountEvent` contains the values needed at the time of the change. Subscribers do not need to acquire the producer's lock to read a mutable object that could keep changing. For complex payloads, copy collections or convert them into immutable structures; copying only references to mutable objects is insufficient.

This keeps the critical section short and prevents the producer from holding a lock while waiting on buffers. Subscribers can still acquire the lock if they need access to other state, without being blocked by a producer holding the lock inside `submit`.

## 4. Complete Runnable Example

The program below updates balance inside a synchronized block, creates a record snapshot, and publishes the snapshot after exiting the block. The subscriber uses the same lock when processing the event. A single-thread executor makes asynchronous callback delivery easy to observe.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class Main {
    record AccountEvent(long version, int balance) {}

    public static void main(String[] args) throws Exception {
        Object stateLock = new Object();

        ExecutorService deliveryExecutor =
                Executors.newSingleThreadExecutor(task ->
                        new Thread(task, "flow-delivery"));

        CountDownLatch subscribed = new CountDownLatch(1);
        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try {
            try (SubmissionPublisher<AccountEvent> publisher =
                         new SubmissionPublisher<>(deliveryExecutor, 8)) {

                publisher.subscribe(new Flow.Subscriber<>() {
                    @Override
                    public void onSubscribe(Flow.Subscription subscription) {
                        subscription.request(Long.MAX_VALUE);
                        subscribed.countDown();
                    }

                    @Override
                    public void onNext(AccountEvent event) {
                        synchronized (stateLock) {
                            System.out.println(
                                    "Subscriber read version=" + event.version()
                                            + ", balance=" + event.balance());
                        }
                        received.countDown();
                    }

                    @Override
                    public void onError(Throwable error) {
                        failure.set(error);
                        received.countDown();
                    }

                    @Override
                    public void onComplete() {
                        // No extra handling needed in this example.
                    }
                });

                if (!subscribed.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Subscriber did not subscribe");
                }

                int balance = 100;
                long version = 0;
                AccountEvent event;

                synchronized (stateLock) {
                    balance += 25;
                    version++;
                    event = new AccountEvent(version, balance);
                }

                System.out.println(
                        "Producer holds lock before submit: "
                                + Thread.holdsLock(stateLock));

                publisher.submit(event);

                if (!received.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Event was not received");
                }
                if (failure.get() != null) {
                    throw new IllegalStateException("Subscriber failed", failure.get());
                }
            }
        } finally {
            deliveryExecutor.shutdown();
            if (!deliveryExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                deliveryExecutor.shutdownNow();
            }
        }
    }
}
```

Save as `Main.java`, compile and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
Producer holds lock before submit: false
Subscriber read version=1, balance=125
```

The first line confirms the producer released `stateLock` before calling `submit`. The `onNext` callback acquires the same lock to process the snapshot without having to wait for the producer to release the lock after a potentially blocking publish operation.

The example uses a `record` so the snapshot holds only primitive values. In real applications, payloads should be immutable or deep-copied sufficiently so subscribers never see data mutated after emission.

## 5. Do Not Trade Deadlock for an Event-Ordering Race

Moving `submit` outside the lock eliminates one class of deadlock, yet with multiple concurrent producers, the order of `submit` calls can differ from the order of state updates.

For example:

- Thread A updates version 1, creates event 1, and releases the lock.
- Thread B updates version 2, creates event 2, and releases the lock.
- Thread B may call `submit(event2)` before thread A.
- Subscribers may receive events in publish order, while snapshot versions reflect a different update order.

If business logic requires event order to match state-change order, design a serialized emission path:

- Assign a sequence/version while holding the lock.
- Pass immutable events to a single dispatcher in the determined order.
- The dispatcher calls `submit` after the state lock has been released.
- Explicitly define how to handle a full dispatcher queue or rejected executor tasks; do not silently drop events.
- Do not use `CallerRunsPolicy` for the dispatcher if tasks might run inline on a thread holding a lock.

For systems that must guarantee no events are lost when a process stops, consider a transactional outbox or durable log. `SubmissionPublisher` is an in-memory delivery mechanism; it does not replace transactions, durable queues, or exactly-once guarantees.

## 6. Choosing submit or offer Under Backpressure

Releasing locks before publishing is a principle independent of the overload policy. After releasing the lock, you still must decide whether the producer should wait, allow drops, or record events into another queue.

### Use submit When Waiting Is Acceptable

`submit(item)` fits when:

- The producer can wait if subscribers process slowly.
- The producer runs on a dedicated thread, not a thread holding locks, a UI thread, or a request-handling thread with a tight deadline.
- The system accepts a slow subscriber slowing down the producer.
- There are no other wait cycles across producer, subscriber, and executor.

Remember that `submit` waits uninterruptibly when any subscriber's buffer has no space. Do not call it inside a critical section or on latency-sensitive threads.

### Use offer When Bounded Time or a Drop Policy Is Needed

`offer(item, timeout, unit, onDrop)` allows waiting up to a duration or until the thread is interrupted, then invokes the handler if present. The handler can return `true` to request a single retry. If delivery still cannot proceed, the return value is a negative number indicating the count of dropped deliveries.

`offer(item, onDrop)` attempts delivery without waiting on a timeout; items may be dropped if resources are insufficient. The handler runs on the calling thread, and other publisher method calls from other threads may be blocked while the handler executes. Therefore, keep the handler brief, avoid acquiring locks that could form wait cycles, and avoid slow I/O.

Example checking the result:

```java
int lagOrDrops = publisher.offer(
        event,
        100,
        TimeUnit.MILLISECONDS,
        (subscriber, droppedItem) -> {
            logDroppedEvent(droppedItem);
            return false;
        }
);

if (lagOrDrops < 0) {
    // At least one subscriber did not receive the event.
    // Apply retry or durable persistence policy if business rules require it.
}
```

This snippet illustrates the timed overload. Do not treat a non-negative value as confirmation that subscribers finished processing; it is only a lag estimate. If an event is critical, the handler should not merely log and discard it. Route it to a durable queue, bounded retry, or appropriate business failure handling.

Nor is `offer` a substitute for releasing locks. The timed overload can still wait; handlers can run directly on the calling thread. Always publish outside critical sections.

## 7. Common Ways to Introduce Circular Waits

**Holding synchronized while calling submit**

```java
synchronized (stateLock) {
    updateState();
    publisher.submit(createEvent());
}
```

If the subscriber needs `stateLock` and the buffer is full, the producer can wait on the buffer while the subscriber waits on the lock. Construct the event inside the block and submit after the block.

**Holding ReentrantLock while waiting for subscriber completion**

```java
lock.lock();
try {
    updateState();
    publisher.submit(event);
    subscriberProcessed.await();
} finally {
    lock.unlock();
}
```

This pattern has two wait points inside the critical section: `submit` and `await`. Any subscriber needing the lock to process or acknowledge the event will be unable to make progress. Do not wait on callbacks, Futures, latches, or I/O inside a lock if the awaited task might need the same lock.

**Calling custom callbacks under a lock**

```java
synchronized (stateLock) {
    updateState();
    listener.onChanged(snapshot);
}
```

The listener may call back into the component, acquire another lock, or perform slow work. The same rule applies to event buses, hooks, observers, custom logging appenders, and APIs invoking external code.

## 8. Designing Locks and Event Payloads

Several principles help reduce risk:

- Locks should protect only internal state invariants; do not wrap the entire event delivery process inside a lock.
- Create consistent snapshots while holding the lock. If multiple fields must reflect the same version, read/copy them within the same critical section.
- Use records or immutable classes for events. Avoid publishing mutable objects that the producer continues modifying.
- Do not include locks or references to mutable internal structures in events.
- If subscribers need to read the latest state instead of the state at event creation time, define those semantics explicitly and provide a separate safe read API.
- If event ordering matters, use sequence numbers and a serialized dispatch mechanism.
- Measure lock hold duration, publish duration, lag, and drop counts with metrics; do not use lag estimates as synchronization primitives.

`SubmissionPublisher` has monitoring methods such as `estimateMaximumLag()`, `estimateMinimumDemand()`, and `getMaxBufferCapacity()`. They are useful for observing load, but estimates can be stale or imprecise at read time. Never write logic like "if lag is small then hold the lock and submit," because state can change right after the check.

## 9. Inspecting and Diagnosing Deadlocks

When the system appears hung:

1. Capture a thread dump using an appropriate runtime tool, such as `jcmd <pid> Thread.print`.
2. Locate producer threads inside `SubmissionPublisher.submit` or `offer`.
3. Locate subscriber threads inside `onNext` waiting on a monitor or lock.
4. Cross-reference the locks held by producers against the locks subscribers need to acquire.
5. Check whether the executor has enough workers to run callbacks and whether any workers are blocked for long periods.
6. Check whether subscribers call `request(n)` and process/return from `onNext`.
7. After fixing, load-test with small buffers, slow subscribers, and multiple concurrent producers.

A thread dump can identify monitor owners and waiting threads. If the wait cycle passes through an executor queue, Future, latch, or semaphore, trace the entire dependency chain rather than looking solely for the `synchronized` keyword.

## 10. Pre-Publish Checklist

- Was the event constructed as a consistent snapshot inside the locked region?
- Was the lock completely released before `submit` or `offer`?
- Can subscribers acquire the same lock without waiting on the producer?
- Do callbacks avoid calling back into the producer or holding locks while doing I/O?
- Does the producer accept that `submit` waits uninterruptibly when a subscriber is slow?
- If using `offer`, are negative return values and drop/retry policies handled?
- Does the handler avoid locks, slow I/O, and calling back into the publisher?
- Do multiple producers need to preserve update order and emission order?
- Are events immutable or deep-copied sufficiently?
- Are lag, publish duration, queues, and timeouts monitored?
- Has the code been tested with slow subscribers, zero demand, busy executors, and multiple producers?

The core principle is to reserve locks for protecting state and creating snapshots; publishing is a separate operation that can wait on subscribers or invoke external code. With `SubmissionPublisher`, `submit` can block uninterruptibly when buffers are full, so always release locks before publishing. If ordering, retries, or durability are needed, add a serialized dispatcher or suitable outbox rather than expanding critical sections.