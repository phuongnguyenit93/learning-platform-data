# Memory Contract, Signal Ordering, and Reentrant Calls

In Reactive Streams, a correct data stream does not only need to emit the right values and respect demand (`request`). It must also guarantee that signals are observed in a deterministic order and that emitted data can be safely seen by the receiving thread. If multiple threads emit signals concurrently, or a `request` call immediately triggers another callback, the Publisher must still uphold the contract.

This lesson belongs to the **Reactive Streams** chapter of the `REACTIVE_PROGRAMMING` module. The module helps learners build reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams; while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Here, the focus is the connection between the Java Memory Model, signal ordering, and nested (reentrant) calls within a subscription.

After this lesson, you will be able to:

- Explain why signal ordering must be accompanied by a *happens-before* relationship.
- Distinguish signal serialization from running every callback on the same thread.
- Identify scenarios where `request` or `cancel` causes synchronous, nested calls.
- Choose appropriate synchronization mechanisms when building a Publisher or Subscriber with shared state.
- Test ordering, backpressure, and safety when multiple sources emit data concurrently.

## 1. The Reactive Contract Also Includes Memory Visibility

Reactive Streams defines the protocol between `Publisher`, `Subscriber`, and `Subscription`. A typical subscription has the following lifecycle:

```text
Publisher.subscribe(subscriber)
          |
          v
Subscriber.onSubscribe(subscription)
          |
          | request(n)
          v
       onNext(item)  ...  onNext(item)
          |
          v
   onComplete() or onError(error)
```

`request(n)` expresses Subscriber demand; it is not a data signal. The Publisher may only emit a number of `onNext` signals within the received demand, and the subscription terminates with at most one terminal signal (`onComplete` or `onError`). After a terminal signal, the Publisher must not emit any further signals for that subscription.

Beyond lifecycle and backpressure, Reactive Streams requires the signal methods `onSubscribe`, `onNext`, `onError`, and `onComplete` to be emitted sequentially. Rule 1.3 of the specification requires establishing a *happens-before* relationship between signals. This carries two closely linked implications:

1. The Subscriber must observe signals in protocol order, without two competing callback threads corrupting state.
2. Memory modifications made before emitting a signal must be safely published so the thread handling the signal can observe them.

Therefore, "having called `onNext` first" is insufficient if passing data between threads lacks proper synchronization. A pipeline might emit the right count of elements yet still suffer a data race if the Publisher shares state via unprotected ordinary variables.

## 2. Understanding the happens-before Relationship in Java

In the Java Memory Model, *happens-before* is a memory ordering relation. If action A happens-before action B, memory writes prior to A are published so B can observe them according to memory model rules. This is the foundation for safely transferring data and state between threads.

For example, one thread creates an event and puts it into a concurrent queue; another thread takes the event out to process it:

```java
record OrderCreated(String orderId, long total) {}

BlockingQueue<OrderCreated> queue = new LinkedBlockingQueue<>();

// Event-emitting thread
void publishOrder() throws InterruptedException {
    OrderCreated event = new OrderCreated("ORD-42", 250_000L);
    queue.put(event);
}

// Event-processing thread
void consumeOrder() throws InterruptedException {
    OrderCreated event = queue.take();
    System.out.println(event.orderId() + ": " + event.total());
}
```

Operations on a concurrent queue provide safe data publication between the enqueuing thread and the dequeuing thread. The receiving thread can read fields initialized before the element was placed into the queue.

Several Java mechanisms commonly used to establish appropriate memory relationships:

| Mechanism | Usage in Pipeline |
|---|---|
| `synchronized` | Protects shared state regions; an unlock action is published to the next lock acquisition on the same monitor. |
| `volatile` | Publishes changes to a variable between volatile writes and reads; suitable for simple flags or state references. |
| `Atomic*` | Performs atomic updates and publishes state via atomic operations such as `get`, `set`, and `compareAndSet`. |
| Concurrent queues | Transfers elements between emitting and receiving threads while providing that structure's memory guarantees. |
| Executor or scheduler | Submits work via synchronized task-handoff mechanisms instead of sharing data via ordinary variables manually. |

Do not use `Thread.sleep`, `yield`, or assumptions about thread speed as a substitute for synchronization. One thread routinely running after another in tests does not establish a happens-before guarantee.

### An Example of a Data Race

The following code uses two ordinary variables to share an event:

```java
final class UnsafeSlot {
    private OrderCreated latest;
    private boolean ready;

    void publish(OrderCreated event) {
        latest = event;
        ready = true;
    }

    OrderCreated read() {
        return ready ? latest : null;
    }
}
```

If `publish` and `read` run on different threads, no synchronization relation guarantees the reading thread sees the latest updates. The reading thread may not yet see `ready = true`, or may not observe the state in the way the author intended. This is a data race.

If you only need a slot holding the latest value, you can use a `volatile` reference:

```java
final class LatestOrderSlot {
    private volatile OrderCreated latest;

    void publish(OrderCreated event) {
        latest = event;
    }

    OrderCreated read() {
        return latest;
    }
}
```

The volatile write publishes the object initialized prior to the write; a subsequent volatile read can observe the published reference. This approach only represents a single latest value, not an event queue, and does not replace backpressure. For multiple events, use an appropriate concurrent data transfer structure and explicitly define storage, drop, or blocking policies.

## 3. Signal Serialization Does Not Mean Pinning a Thread

A Publisher may move signal emission across threads, provided it preserves protocol ordering and the happens-before relationship. A Subscriber should not assume every callback always runs on the thread that called `subscribe` or the thread that called `request`.

For example, in Reactor:

```java
Flux.range(1, 3)
    .publishOn(Schedulers.single())
    .doOnNext(value -> System.out.println(
        Thread.currentThread().getName() + " -> " + value
    ))
    .subscribe();
```

`publishOn` creates a scheduler boundary for downstream signals. Reactor transfers elements through an internal queue mechanism and processes them on the chosen scheduler. Switching threads does not permit downstream callbacks to overlap or lose subscription signal order.

Distinguish three concepts:

- **Signal serialization:** signals of a single subscription are observed in protocol order with a happens-before relationship.
- **Execution thread:** the thread running a specific callback; the thread may change across scheduler boundaries.
- **Business ordering:** the order the application expects among events, such as order creation or account updates. This order also depends on how sources emit and operators combine streams.

When combining multiple sources, such as with `merge`, elements from each source may interleave depending on arrival times. That does not automatically establish a global business order across sources. If business logic requires a specific ordering, encode it via sequence numbers, partition keys, timestamps with explicit handling rules, or a sorting operator appropriate for memory and latency limits.

## 4. Nested Calls When request Emits Signals Synchronously

Reactive Streams does not require a Publisher to be asynchronous. A synchronous Publisher may call `onSubscribe` right inside `subscribe`, and a `request(n)` call may trigger `onNext` before `request` returns.

Example of a Subscriber requesting one element at a time:

```java
final class OneByOneSubscriber<T> implements Subscriber<T> {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        process(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Completed");
    }

    private void process(T item) {
        System.out.println("Received: " + item);
    }
}
```

When the Subscriber calls `request(1)` inside `onSubscribe`, a synchronous Publisher can emit `onNext` right while handling that request. Likewise, `request(1)` inside `onNext` can cause the Publisher to emit another element before the current `request` call returns. This is a nested call (*reentrant call*) situation.

From this, derive practical principles:

- Do not assume `request` always returns before the next callback begins.
- Do not hold an application lock while calling `request` if the triggered callback might require that same lock.
- Do not rely on a fixed stack depth to process long streams.
- Keep operations inside callbacks brief; offload expensive work to an appropriate scheduler.
- A Publisher must limit synchronous recursion depth of `request` per Reactive Streams Rule 3.3.

Reentrant calls and concurrent signal emission are two distinct problems. Reentrant calls can happen on the same call stack due to `request` emitting signals synchronously. Concurrent signal emission happens when multiple threads simultaneously attempt to invoke signal methods. A Publisher must uphold the serialization contract in both scenarios and prevent competing sources from corrupting subscription state.

## 5. How Publishers Serialize Signals

A Publisher with multiple emission sources typically needs a single coordination point before invoking downstream callbacks. A common implementation pattern combines a queue with a `work-in-progress` (WIP) counter:

```java
// Algorithmic sketch, not a complete Publisher.
final Queue<T> queue = new ConcurrentLinkedQueue<>();
final AtomicInteger wip = new AtomicInteger();

void offer(T value) {
    queue.offer(value);
    drain();
}

void request(long n) {
    addDemandSaturating(n);
    drain();
}

void drain() {
    if (wip.getAndIncrement() != 0) {
        return; // Another drain loop currently holds emission ownership.
    }

    int missed = 1;
    do {
        emitQueuedItemsWhileDemandIsPositive();
        missed = wip.addAndGet(-missed);
    } while (missed != 0);
}
```

This is a sketch to explain the mechanism, not sufficient for direct production use. A complete Publisher must also handle saturating demand, `request(n <= 0)`, subscription cancellation, errors, terminal signals, races between `cancel` and `onNext`, and emitting only while demand remains.

The idea of the `drain` loop is:

1. Every source puts events into a thread-safe queue.
2. `wip` uses atomic operations so only one drain loop emits callbacks at a time.
3. If `request` or another source calls `drain` while the current loop is running, the counter records new work instead of starting another nested callback loop.
4. The current loop keeps draining items while demand is positive, then checks whether new work arrived during the drain.

As a result, a `request` call inside a callback can update demand without opening a deeply nested emission loop on the same stack. The WIP mechanism also coalesces multiple concurrent drain requests into one sequential dispatch loop.

When invoking Subscriber code, the Publisher must be careful with internal locks. Holding a monitor while calling `onNext` can allow the callback to call back into `request` or `cancel`, leading to deadlocks or prolonged lock holding. A generally safer design is to update state and fetch items under synchronization, then invoke callbacks outside the lock; the drain loop remains responsible for ensuring only one thread emits signals.

## 6. How Should a Subscriber Manage State?

A Subscriber should clearly decide which state is only accessed inside serialized callbacks and which state may be accessed from multiple threads. If state is only read and written inside serialized callbacks, it can be managed along the callback flow. If an external thread also reads or mutates that state, additional synchronization is needed.

Some helpful principles:

- **Safe publication:** finish object initialization before emitting it via `onNext`; use thread handoff mechanisms with memory guarantees.
- **Data ownership:** after emitting a mutable object, avoid continuing to mutate it while the Subscriber might be reading it. Prefer immutable objects or explicit ownership transfer.
- **Subscription state:** only set the subscription in `onSubscribe`; do not assume callbacks will run asynchronously afterward.
- **Demand:** only request positive amounts. Per Rule 3.9, `request` with a non-positive value must lead to `onError` with `IllegalArgumentException` per contract, unless the subscription has already terminated or been canceled under the relevant rules.
- **Cancellation:** `cancel` may race with a signal currently being processed. Per Rule 1.8, the Publisher must stop emitting signals once cancellation takes effect; the Subscriber should not rely on an assumption that all running work disappears instantaneously at the exact moment `cancel` is called.
- **Termination:** after `onError` or `onComplete`, do not process further signals for that subscription.

If the application needs to update a shared structure from multiple callbacks or threads, choose `ConcurrentHashMap`, atomics, locks, or an actor/event loop depending on the access pattern. Do not blindly slap `volatile` on fields: `volatile` publishes a variable's value, yet does not make a read-modify-write sequence atomic.

## 7. Testing Ordering, Backpressure, and Scheduler Boundaries

Reactive tests should verify protocol behavior rather than relying on wall-clock execution time. With Reactor Test, `StepVerifier` can verify element ordering and demand:

```java
StepVerifier.create(
        Flux.range(1, 3).publishOn(Schedulers.single()),
        0
    )
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
```

The example starts with downstream demand of `0`, then requests one element and then two elements. The test confirms downstream does not receive elements before demand exists and receives values in the exact order. `publishOn` may still prefetch from upstream into a queue according to operator configuration, so demand in this example controls downstream signals rather than meaning upstream has done no work at all. `StepVerifier` results alone also do not prove all shared-memory accesses are thread-safe.

When building a custom Publisher, add the following test groups:

| Scenario | What to Verify |
|---|---|
| Multiple threads offering items concurrently | No downstream callbacks are invoked concurrently; elements are not lost outside defined policy. |
| `request` called inside `onSubscribe` | Publisher handles synchronous requests properly right when subscription is established. |
| `request` called inside `onNext` | No unbounded synchronous recursion is created; demand is updated accurately. |
| `cancel` racing with emission source | Publisher stops emitting per contract and does not keep processing canceled work indefinitely. |
| `onError` or `onComplete` | Only one terminal signal occurs and no subsequent signals follow. |
| Thread handoff via scheduler | Published data is fully visible and signal order is preserved. |

For custom Publishers, use the Reactive Streams TCK to check protocol rules. For application code, use `StepVerifier`, latches, or barriers to synchronize concurrency tests deterministically. Avoid using `sleep` hoping a race condition shows up; that approach is both flaky and proves nothing about memory visibility.

## 8. Common Mistakes

| Wrong Practice | Consequence | Fix |
|---|---|---|
| Letting multiple threads call `onNext` directly | Callbacks may run concurrently, causing races in Subscriber. | Funnel elements through a queue and a sequential drain loop. |
| Sharing ordinary variables between emitter and receiver threads | Receiver thread may fail to see the latest updates. | Use concurrent queues, atomics, volatile, or properly scoped locks. |
| Assuming `request` is always asynchronous | Callbacks may run right inside `request`, causing reentrancy. | Design callbacks to be safe under synchronous emission; bound recursion in Publisher. |
| Holding locks when calling `onNext` | Callback calling back into Publisher can cause deadlocks or lock contention. | Avoid calling external code while holding internal locks. |
| Assuming changing scheduler fixes every data race | Mutable state outside the pipeline can still be accessed unsafely by multiple threads. | Explicitly synchronize any shared state outside signal delivery. |
| Using `volatile` instead of atomic updates | Read-modify-write sequences can still lose updates. | Use atomic operations or locks when atomicity is required. |

## 9. Checklist When Designing a Pipeline

Before finalizing a custom Publisher, Subscriber, or operator, verify:

- `onSubscribe` is emitted exactly once and before all remaining signals.
- `onNext` honors demand; terminal signals are emitted at most once.
- Signals are serialized and have a happens-before relationship.
- All data crossing thread boundaries is published using safe mechanisms.
- `request` can trigger synchronous callbacks without corrupting state or causing unbounded recursion.
- `cancel` and terminal signals are safely coordinated with running emission sources.
- Callbacks do not hold internal locks while invoking Subscriber code.
- Tests cover demand, ordering, termination, cancellation, and multithreaded scenarios.

Once you grasp these principles, you can read and build `Mono`/`Flux` pipelines with a clearer understanding of what is guaranteed at thread boundaries, how backpressure interacts with synchronous calls, and why a correct signal stream must preserve both protocol ordering and memory safety.
