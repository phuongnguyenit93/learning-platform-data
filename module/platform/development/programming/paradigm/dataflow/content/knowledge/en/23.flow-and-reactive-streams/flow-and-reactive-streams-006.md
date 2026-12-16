# Managing Signal Serialization Across Multiple Execution Threads

In a concurrent dataflow, multiple producers can generate data simultaneously, multiple operators can process portions of data on different workers, and a subscriber can request more data while receiving a callback. If signals arriving at the same subscriber overlap or arrive out of order, the subscriber can update state inconsistently, process a terminal signal prematurely, or encounter race conditions.

Reactive Streams establish a critical contract: **signals sent to the same subscriber must be serialized**. This does not mean the entire system can only run on one thread. Multiple producers and multiple subscribers can still operate in parallel; the publisher must coordinate delivery so a single subscriber never receives overlapping signal callbacks. When multiple producers emit data concurrently, the publisher must also establish an acceptance order and preserve the committed emission order.

Java Flow provides the Publisher, Subscriber, Subscription, and Processor interfaces to model this contract. This lesson belongs to the **Flow and Reactive Streams** chapter of the DATAFLOW_PROGRAMMING module, focusing on signal serialization, concurrent producers, demand, cancellation, ordering, SubmissionPublisher, MPSC queues, and testing non-overlapping callbacks in Java 17.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why signals to a single Subscriber must be serialized.
2. Distinguish callback serialization from running the entire pipeline on one thread.
3. Describe the lifecycle of onSubscribe, onNext, onError, and onComplete.
4. Distinguish signal order from business order across concurrent producers.
5. Understand the happens-before relationship between callbacks of the same subscriber.
6. Explain the roles of request, demand, and cancel.
7. Use SubmissionPublisher to receive data safely from multiple producers.
8. Design a serial drain loop for a custom publisher or processor.
9. Avoid calling callbacks while holding locks and handle reentrant requests.
10. Control buffers, backpressure, overflow, and cancellation.
11. Test that no two onNext invocations run concurrently.
12. Observe queue lag, demand, callback duration, and dropped signals in production.

## 2. Why Is Signal Serialization Necessary?

Suppose two threads call onNext on the same subscriber at the same time. The subscriber is updating a counter, writing data into state, or emitting a terminal event. If two callbacks overlap, their operations can interleave and corrupt state.

For example, a subscriber holds a currentBalance variable. Two concurrent callbacks both read 100; one adds 10 and the other subtracts 20. Without proper synchronization, the result can lose an update or reflect an indeterminate order.

Reactive Streams require signals sent to a single subscriber to be serialized: a prior callback must complete with a happens-before relationship before the next signal callback is observed. Signals may be invoked on different threads over time; the contract requires non-overlapping execution and memory ordering, not forcing all callbacks onto the same thread.

~~~mermaid
flowchart TD
    P1["Producer A"] --> Q["Publisher signal queue"]
    P2["Producer B"] --> Q
    P3["Producer C"] --> Q
    Q --> D["Serialized delivery"]
    D --> S["One Subscriber"]
    S --> N1["onNext event 1"]
    N1 --> N2["onNext event 2"]
    N2 --> N3["onNext event 3"]
    N3 --> T["onComplete / onError"]
~~~

Multiple producers can generate data concurrently. The publisher accepts the data and orders signal emission. At each subscriber, callbacks are invoked sequentially in the order established by the publisher.

### 2.1. Serialization Does Not Mean the Whole System Is Sequential

A system can concurrently:
- Receive data from multiple sockets.
- Compute across multiple workers.
- Emit data to multiple subscribers.
- Write outputs of independent branches.

The publisher only needs to enforce the signal contract per subscriber. Subscriber A and subscriber B can be processed concurrently. For the same subscriber A, onNext/onError/onComplete callbacks must not overlap.

### 2.2. Serializing Callbacks Does Not Automatically Serialize Work Launched Inside Callbacks

An onNext callback may receive an event, launch an asynchronous task, and return immediately. The next callback may be invoked before the prior callback's asynchronous task completes.

Therefore, distinguish:
- **Signal order:** the order in which the subscriber receives callbacks.
- **Processing completion order:** the order in which asynchronous tasks launched from callbacks finish.
- **Business order:** the domain order that data must follow.

If downstream must finish processing the prior event before processing the next, serializing callbacks alone is insufficient. The subscriber must chain CompletionStages, use a sequential processing queue, or assign sequence numbers and reorder results.

## 3. The Flow Signal Contract

Java Flow was introduced in the JDK in Java 9 and is compatible with the Reactive Streams model. Main components:

| Interface | Role |
| --- | --- |
| Flow.Publisher<T> | Emits items to subscribers |
| Flow.Subscriber<T> | Receives signals and decides demand |
| Flow.Subscription | Connects publisher/subscriber, supports request and cancel |
| Flow.Processor<T,R> | Both Subscriber<T> and Publisher<R> |

Typical lifecycle:

1. Subscriber receives onSubscribe(subscription).
2. Subscriber calls request(n) to request data.
3. Publisher emits zero or more onNext(item), within demand limits.
4. Terminates with at most one onError(error) or onComplete() signal.
5. After a terminal signal, no subsequent signals follow.

~~~mermaid
stateDiagram-v2
    [*] --> Subscribed: onSubscribe
    Subscribed --> Active: request(n)
    Active --> Active: onNext(item)
    Active --> Completed: onComplete
    Active --> Failed: onError
    Subscribed --> Completed: onComplete
    Subscribed --> Failed: onError
    Completed --> [*]
    Failed --> [*]
~~~

### 3.1. onSubscribe Must Come First

The publisher calls onSubscribe before any other signal on that subscription. The subscriber receives the Subscription and usually calls request to grant demand.

Do not call onNext before onSubscribe. The subscriber also needs to handle cases where a subscription is rejected or the subscriber already has another subscription according to application contract.

### 3.2. onNext and Terminal Signals

onNext carries a data item. onError and onComplete are terminal signals:
- onError ends the stream with an error.
- onComplete ends the stream normally.
- Only one terminal signal is emitted for a subscription.
- No onNext is emitted after a terminal signal.

Terminal signals do not consume demand like onNext. The publisher must still serialize terminal signals with other callbacks and preserve the order of already-accepted data.

### 3.3. Do Not Emit null

Flow does not allow null as an item or signal argument. Use Optional, a status-bearing result type, or an explicit absence event instead of emitting null.

## 4. Serial Signals and happens-before

Reactive Streams require signals to a subscriber to be emitted sequentially. If the first onNext finishes before the second onNext begins, prior actions in the first callback have a happens-before relationship with the subsequent callback per the contract.

This allows the subscriber to observe state updated in the previous callback without locking every field just for callback ordering.

However, do not interpret this to mean every object sent through the stream is automatically immutable or safe if the producer continues mutating it.

Unsafe example:

~~~java
MutableOrder order = new MutableOrder("O-1");
publisher.submit(order);
order.setAmount(5000);
~~~

The producer sends a reference to the object and then modifies it afterward. The subscriber might read the mutated value depending on timing. Signal serialization does not protect an object from mutation by the producer.

Best practices:
- Emit immutable records.
- Create a snapshot/defensive copy before publishing.
- Do not modify payloads after sending.
- If a payload contains a buffer or resource with ownership, explicitly define ownership transfer and release timing.

### 4.1. Callbacks May Switch Threads

A publisher using a multi-threaded executor can run consecutive callbacks on different workers, provided they do not overlap and the ordering relationship holds.

Do not assume a subscriber always runs on a specific thread unless the publisher's executor or API guarantees it. If thread affinity is needed for a subscriber, use a single-threaded executor or a dedicated scheduler.

## 5. Multiple Producers Emitting Concurrently

When multiple producers simultaneously call submit or send items into a fan-in stage, there are two separate questions:

1. Is the publisher thread-safe when receiving concurrent calls?
2. By what rule is item ordering determined?

A thread-safe publisher can accept calls from multiple threads without corrupting internal state. However, the order between two concurrent calls is not automatically the business order desired by the application.

For example:
- Producer A creates event sequence 10.
- Producer B creates event sequence 11.
- B may submit before A due to CPU scheduling or network timing.
- The subscriber receives the publisher's acceptance order, not necessarily increasing sequence numbers.

### 5.1. Acceptance Order and Business Order

If order does not matter, the publisher can pick a consistent acceptance order and the subscriber processes in that order.

If order by key or sequence is required:
- Attach sequence numbers to events.
- Partition by key so one key has an ordered stream.
- Use a sequencer or reorder buffer.
- Emit the next event only when the required sequence arrives.
- Set a timeout/gap policy if events go missing.

Global order cannot be inferred from producer timestamps if clocks are unsynchronized or events can arrive late.

### 5.2. Fan-In Must Have an Ordering Owner

If multiple sources must combine into one stream, use a merge operator or a publisher responsible for fan-in. That component must specify:
- Acceptance order.
- Buffer policy.
- Backpressure to each upstream.
- Handling errors from one upstream.
- Behavior when all upstreams complete.
- Cancellation propagation to sources.

Do not arbitrarily wire multiple producers into one Subscriber hoping callbacks will serialize themselves. The Publisher/Processor or merge stage itself must uphold that contract.

## 6. Flow.Subscription and Demand

Backpressure in Flow is expressed through request(n). The subscriber tells the publisher how many additional items it is ready to receive.

- request(1): requests one additional item.
- request(64): requests up to 64 undelivered items.
- request(Long.MAX_VALUE): commonly interpreted as effectively unbounded demand.
- request(0) or negative: violates contract; publisher must terminate the subscription with onError using IllegalArgumentException.

The publisher must not emit onNext beyond granted demand.

### 6.1. Cumulative Demand

Multiple requests accumulate. The demand counter must avoid overflow; when the sum exceeds Long.MAX_VALUE, the standard representation saturates at Long.MAX_VALUE to express unbounded demand.

A custom publisher must handle concurrent requests from multiple threads using atomic counters or equivalent synchronization.

### 6.2. request Can Be Called Inside onNext

Subscribers often request more items after finishing the current item:

~~~java
@Override
public void onNext(Event event) {
    process(event);
    subscription.request(1);
}
~~~

The publisher must tolerate request being invoked from inside a callback. If an implementation recursively emits the next onNext directly inside request, the stack can grow unboundedly or callbacks can nest. A serialized drain loop avoids that kind of reentrancy.

### 6.3. Demand Is Not the Only Memory Bound

A publisher may receive items from producers before a subscriber requests them. If it holds them in a buffer, the buffer must be bounded. Demand controls emitting data to subscribers; queue/buffer policies control data waiting inside the publisher.

Combine demand, bounded buffers, admission control, and overflow policies.

## 7. Cancellation and Terminal Signals

A subscriber calls Subscription.cancel() when it no longer wants to receive data.

Cancellation:
- Is a request to stop the subscription.
- Should be idempotent; calling multiple times produces no extra side effects.
- Does not consume demand.
- Must cause the publisher to stop emitting signals within reasonable time.
- Does not necessarily immediately stop a currently executing callback or external I/O.

If the publisher is emitting onNext when cancel is called from another thread, there can be a race with in-flight signals. Subscribers should not rely on cancel as a synchronization barrier to conclude all callbacks and cleanup are done. If stop confirmation is needed, use a separate lifecycle completion signal.

### 7.1. Cancel Differs from onComplete

- onComplete: publisher reports the source finished normally.
- cancel: subscriber requests stopping data receipt.
- onError: publisher reports the stream terminated due to error.

After cancel, do not wait for onComplete to consider the subscription ended. When confirmation of resource release is needed, the API needs a separate cleanup signal.

### 7.2. Item Errors Differ from Stream Errors

If a single record is invalid yet the stream continues, that error can be represented as data:

~~~java
record ProcessingResult<T>(T value, String error) {}
~~~

Call onError only when the subscription cannot continue per contract. Turning every record error into a terminal signal means a single bad event stops the entire pipeline.

## 8. SubmissionPublisher: A Multi-Producer Publisher

SubmissionPublisher is a built-in JDK implementation implementing Flow.Publisher and AutoCloseable. It supports:
- Multiple threads submitting items.
- Per-subscriber buffers.
- Asynchronous callback delivery via an Executor.
- Backpressure when a subscriber processes slowly.
- Closing the publisher normally or exceptionally.

It is not a Flow.Processor; if you need to transform data and both receive and emit, place an operator/processor behind SubmissionPublisher.

### 8.1. submit and offer

| Method | Behavior |
| --- | --- |
| submit(item) | Sends item; may block producer when a subscriber buffer is full |
| offer(item, handler) | Attempts to send without waiting indefinitely; handler decides how to handle dropped items |

submit is useful when producers can wait and you want the publisher to apply backpressure by slowing producers down. Do not call submit on an event loop or a thread with strict latency SLAs if subscribers can be slow.

offer fits when producers need bounded wait time, provided the drop policy is defined. Do not silently discard critical business items.

### 8.2. Executor Controls Where Subscriber Callbacks Execute

SubmissionPublisher accepts an Executor in its constructor. A single-threaded executor keeps subscriber callbacks on a dedicated worker. A multi-threaded executor can still be used; SubmissionPublisher must ensure signal callbacks for each subscriber do not overlap.

Different subscribers can be processed concurrently. If callback ordering and thread affinity per subscriber are required, configure the executor and subscription architecture accordingly.

### 8.3. close and closeExceptionally

- close() signals normal publisher termination; subscribers receive onComplete after accepted items are processed per contract.
- closeExceptionally(error) terminates the publisher with an error; subscribers receive onError.
- After closing, do not submit new items.
- Wait for producers to finish before closing if you want to ensure all producer items have been submitted.

## 9. Java 17: Multiple Producers, One Subscriber Receiving Serialized Signals

Example using four producers sending items concurrently into a SubmissionPublisher. The subscriber requests one item at a time. The delivery executor has multiple workers to demonstrate that callbacks still do not overlap even when the publisher can use multiple execution threads.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class SerializedFlowSignals {
    static final class StepSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch terminal = new CountDownLatch(1);
        private final AtomicInteger activeCallbacks = new AtomicInteger();
        private final AtomicInteger maxConcurrentCallbacks =
            new AtomicInteger();
        private final AtomicInteger received = new AtomicInteger();

        private volatile Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription incoming) {
            if (subscription != null) {
                incoming.cancel();
                return;
            }

            subscription = incoming;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            int active = activeCallbacks.incrementAndGet();
            maxConcurrentCallbacks.accumulateAndGet(active, Math::max);

            try {
                received.incrementAndGet();
                System.out.printf(
                    "%s received %d%n",
                    Thread.currentThread().getName(),
                    item
                );
            } finally {
                activeCallbacks.decrementAndGet();

                Flow.Subscription current = subscription;
                if (current != null) {
                    current.request(1);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            error.printStackTrace();
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        void awaitTerminal() throws InterruptedException {
            if (!terminal.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not receive a terminal signal"
                );
            }
        }

        int receivedCount() {
            return received.get();
        }

        int maxConcurrentCallbacks() {
            return maxConcurrentCallbacks.get();
        }
    }

    static void shutdown(ExecutorService executor)
            throws InterruptedException {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService deliveryExecutor =
            Executors.newFixedThreadPool(4);
        ExecutorService producerExecutor =
            Executors.newFixedThreadPool(4);

        StepSubscriber subscriber = new StepSubscriber();

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(deliveryExecutor, 32)) {

            publisher.subscribe(subscriber);

            List<CompletableFuture<Void>> producers =
                IntStream.range(0, 4)
                    .mapToObj(producerId ->
                        CompletableFuture.runAsync(() -> {
                            for (int i = 0; i < 25; i++) {
                                int eventId = producerId * 1000 + i;
                                publisher.submit(eventId);
                            }
                        }, producerExecutor)
                    )
                    .toList();

            CompletableFuture.allOf(
                producers.toArray(CompletableFuture[]::new)
            ).join();

            publisher.close();
            subscriber.awaitTerminal();

            if (subscriber.receivedCount() != 100) {
                throw new AssertionError("Unexpected item count");
            }

            if (subscriber.maxConcurrentCallbacks() != 1) {
                throw new AssertionError(
                    "Subscriber callbacks overlapped"
                );
            }

            System.out.println(
                "received=" + subscriber.receivedCount()
                    + ", maxConcurrentOnNext="
                    + subscriber.maxConcurrentCallbacks()
            );
        } finally {
            try {
                shutdown(producerExecutor);
            } finally {
                shutdown(deliveryExecutor);
            }
        }
    }
}
~~~

Final check output:

~~~text
received=100, maxConcurrentOnNext=1
~~~

Received lines can appear in different orders across runs because the four producers submit concurrently. What is verified is that the subscriber had no two overlapping onNext invocations. If sequence-based event order is required, add a sequencer/reorder policy before business processing.

### 9.1. Why Did the Example Not Need synchronized in onNext?

SubmissionPublisher is responsible for serializing callbacks of the same subscriber. AtomicInteger only measures active callbacks to verify the contract in the example. It is not a replacement for the publisher's signal serialization.

The subscriber still uses volatile for subscription to clearly publish the handle to callbacks. In another implementation, rely on the publisher's happens-before contract and manage subscription state properly.

## 10. Design Pattern for Custom Publishers or Processors

When writing a publisher yourself, do not call subscriber.onNext directly from every producer thread. The common approach is a multiple-producer queue and a sequential drain loop per subscriber.

### 10.1. MPSC Queue and Work-In-Progress Counter

MPSC stands for Multiple Producer, Single Consumer:
- Multiple producers can enqueue signals.
- A single drain worker dequeues signals and invokes callbacks.
- An atomic work-in-progress counter ensures only one drain loop is active at a time.
- If a producer enqueues while drain is running, the counter signals drain to loop again rather than starting a parallel callback.

~~~mermaid
flowchart TD
    A["Producer A"] --> Q["Concurrent signal queue"]
    B["Producer B"] --> Q
    C["Producer C"] --> Q
    Q --> W["WIP / drain scheduler"]
    W --> D["Single drain loop"]
    D --> N["Check demand and lifecycle"]
    N --> S["Subscriber callback"]
    S --> D
~~~

A generalized drain loop:

~~~text
enqueue(signal):
    queue.offer(signal)
    if workInProgress.getAndIncrement() == 0:
        executor.execute(drain)

drain():
    missed = 1
    repeat:
        if cancelled:
            clear queued data
            release owned resources
        else:
            emit queued onNext only while demand is positive
            serialize terminal delivery with prior signals

        missed = workInProgress.addAndGet(-missed)
    until missed == 0
~~~

This is pseudocode describing the algorithm, not a complete implementation. Production code must also handle overflow, executor rejection, callback errors, concurrent requests, terminal races, cleanup, and memory visibility.

### 10.2. Demand Counter

A publisher must update demand safely when multiple threads call request. For finite demand:
- Add demand with atomic updates.
- Saturate at Long.MAX_VALUE on addition overflow.
- Emit onNext only when demand is greater than zero.
- Decrement demand before or at emission under a rule that prevents emitting beyond requested counts.

Terminal signals do not consume demand, yet must be serialized and must not overtake already-accepted data callbacks.

### 10.3. Invoke Callbacks Outside Locks

Do not hold a synchronized lock while calling subscriber.onNext:
- The subscriber may call request or cancel right inside the callback.
- The callback may invoke external code and re-enter the publisher.
- A slow callback holds the lock and blocks other producers/requests.
- Nested locks between subscriber and publisher can cause deadlocks.

Fetch needed signals/state inside a brief synchronized section, then invoke callbacks outside the lock. The drain loop ensures only one thread executes callbacks at a time.

### 10.4. Reentrant Requests

A subscriber can call request(1) directly inside onNext. If the publisher emits the next item directly inside request, the new callback can nest inside the current callback.

A drain loop avoids this: request only updates demand and wakes up drain. Drain continues emitting the next item after the current callback returns.

## 11. Processor and Multiple Upstreams

Flow.Processor both receives signals from upstream and emits signals downstream. It must uphold the contract on both sides.

When there are multiple input sources, a fan-in stage is needed:
- Manage each upstream's subscription.
- Grant demand to each upstream.
- Place items into a shared queue or partition queues.
- Define merge ordering.
- Serialize signals emitted to each downstream subscriber.
- Handle errors and cancellation of individual sources per policy.

Do not allow multiple producers to call processor.onNext concurrently if the processor lacks serialization. A custom processor can receive from one upstream per the Flow contract, use internal workers to process in parallel, and emit outputs sequentially.

### 11.1. One Downstream Can Receive Outputs from Multiple Workers

An operator can distribute items across multiple workers for parallel computation. When results return:
- If order does not matter, emit in completion order while still serializing callbacks.
- If input order must be preserved, attach sequence numbers and reorder results.
- If per-key order is needed, partition by key and serialize within each partition.
- If one worker fails, define whether that failure fails the whole processor or only that branch.

Signal serialization only protects how callbacks are invoked; it does not determine the application's reordering semantics.

## 12. Backpressure When a Subscriber Is Slow

A slow subscriber can cause buffers to grow. If a publisher does not bound buffers, the system can exhaust the heap.

Common policies:

| Policy | How It Works | Suitable When |
| --- | --- | --- |
| Bounded buffer + block | Producer waits when buffer is full | Producers can be slowed down |
| Bounded buffer + reject | Rejects new items | Callers can retry or handle overload |
| Drop newest | Discards new items when full | Newer data is less important |
| Drop oldest | Discards old items to keep new data | Dashboards/telemetry only need latest state |
| Latest-value | Keeps latest value per key | State snapshots or UI |
| Spill to disk | Moves queued data to durable storage | Must absorb large loads with replay |

No single policy is right for every stream. For financial transactions, dropping may be unacceptable. For telemetry, dropping some samples may be reasonable if a metric counts dropped samples.

### 12.1. submit Can Block Producers

SubmissionPublisher.submit can wait when a subscriber buffer is full. Therefore, calling submit from an event loop can block the event loop. Consider which thread calls submit and maximum wait times.

### 12.2. offer Needs an Explicit Drop Policy

SubmissionPublisher.offer allows attempting delivery and receiving a callback when an item is dropped. Record metrics for drops and define whether callers retry. Do not use a drop handler just to hide overload.

### 12.3. Buffer Capacity Does Not Replace Demand

A larger buffer only delays when it fills up. If the producer rate sustainably exceeds the consumer rate, the queue still grows until hitting its limit. Resolve throughput mismatches with backpressure, scaling, batching, drop policies, or durable storage.

## 13. Ordering and Sequence Numbers

When multiple producers emit events concurrently, the publisher may serialize them in acceptance order. This does not automatically create business order.

If events are required in sequence:
- Each partition or producer has its own sequence.
- Subscriber tracks expectedSequence.
- Events arriving ahead of expectedSequence are buffered.
- When the expected sequence arrives, emit it and any subsequent buffered events.
- If a sequence is missing for too long, apply a timeout, retry, or dead-letter policy.

Do not create a single global sequence using AtomicLong if that sequence becomes an unnecessary bottleneck. Use per-partition/per-key sequences if business rules only require ordering within that scope.

### 13.1. Timestamps Are Not Always Ordering

Two producers can have clock skew; events can arrive late; timestamps may be generated before events are published. If ordering must rely on event time, use watermarks and an appropriate late-event policy. If ordering must rely on ingestion order, a sequencer must be the source of authority.

## 14. Error Handling and Terminal Races

A custom publisher may concurrently receive:
- A normal close request.
- An upstream error.
- A cancellation.
- A new item from a producer.

A lifecycle state machine and clear winning rules are needed. For example:
- Only one terminal signal is accepted.
- Once terminal state is latched, accept no new items.
- Whether items accepted before terminal are drained or discarded follows policy.
- onError or onComplete must be emitted exactly once.
- Subscriber callbacks throwing exceptions must cause the subscription to be cancelled per contract; do not keep invoking callbacks as if no error occurred.

### 14.1. Item Errors and Stream Errors

If one item cannot be processed yet the stream continues, emit an error result as data. If the publisher cannot continue providing the stream, emit onError.

Do not send onError from an arbitrary producer thread while another thread is still emitting onNext. Terminal signals must pass through the same serialization path.

### 14.2. close Must Synchronize with Producers

If close runs concurrently with submit, some items may be rejected because the publisher has closed. If full draining is desired:
1. Stop accepting new work.
2. Wait for producers to finish or cancel producers per policy.
3. Seal publisher state.
4. Drain already-accepted items.
5. Send the terminal signal.
6. Release executors and resources.

## 15. Testing Signal Serialization

A good test verifies the contract rather than merely checking total item counts.

| Test | What to Verify |
| --- | --- |
| Multiple producers submitting concurrently | No overlapping subscriber callbacks |
| Request one item at a time | Publisher does not emit beyond demand |
| request(0) or negative number | Subscription terminates with IllegalArgumentException |
| request from inside onNext | Does not create nested callbacks |
| close after producers finish | onComplete arrives after accepted items |
| closeExceptionally | onError emitted exactly once |
| cancel while receiving | Publisher stops emitting and releases resources |
| Slow subscriber | Buffer stays within bounds |
| Full buffer | Block/reject/drop follows policy |
| Sequences from multiple producers | Business order is restored if required |
| Callback throws exception | Subscription receives no further contract-violating signals |
| Mutable payload mutated after submit | Test catches ownership violation |

### 15.1. Measuring Callback Overlap

An AtomicInteger can be used in tests:
- Increment counter upon entering onNext.
- Record maximum observed value.
- Decrement counter when callback finishes.
- After terminal signal, assert maxConcurrentCallbacks equals 1.

This directly checks that no two onNext invocations run concurrently. Do not use sleep to induce races; use CountDownLatch or barriers to synchronize producers starting together.

### 15.2. Testing Demand

Have the subscriber request small batches, such as request(1), and verify the publisher does not send a second item before the next request. Then request more and verify the stream resumes.

Terminal signals do not require demand, yet the publisher must not emit more onNext calls beyond the requested count.

## 16. Observability and Metrics

In production, monitor:
- Submitted item count and delivered item count.
- Buffer lag per subscriber.
- Submit block count and block duration.
- Dropped/rejected item count.
- Current demand or batch demand.
- onNext processing duration.
- Active callback count per subscriber.
- Cancellations and terminal signals.
- Active upstream count.
- Enqueue-to-delivery latency.

Logs should include streamId, subscriberId, producerId, sequence, event type, and terminal reason. Do not log full sensitive payloads.

If queue lag grows continuously while callback overlap remains 1, signal serialization may be working properly, yet the subscriber lacks throughput. Scale consumers, reduce processing cost, batch, or tune backpressure.

## 17. Common Design Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Two onNext calls update state simultaneously | Calling subscriber from multiple producer threads | Use a serialized drain loop or contract-compliant publisher |
| Callbacks are sequential yet business results arrive out of order | Async work inside onNext finishes out of order | Sequence numbers and reorder buffers |
| Subscriber receives no data | Never called request or demand is 0 | Grant demand per lifecycle |
| Producers block for a long time | submit waits on full subscriber buffer | Tune capacity, demand, or use offer with policy |
| Heap grows continuously | Unbounded buffer or slow consumer | Bounded buffers, backpressure, spill |
| Items lost without clear reason | Drop policy lacks metrics | Count drops and document policy |
| onComplete arrives too early | Closed before producers finished | Stop intake, join producers, then close |
| onError and onNext run concurrently | Terminal signal bypassed serialization queue | Route all signals through the same drain loop |
| Stack grows from nested callbacks | request recursively emits onNext | Use drain loop and WIP counter |
| Deadlock on request/cancel | Calling callbacks inside a synchronized lock | Invoke callbacks outside locks |
| Event order changes across runs | Multiple producers without a sequencer | Define ordering by key/sequence |
| Payload changed after sending | Producer continues mutating object | Immutable events or defensive copies |
| Cancelled yet resources still running | Treating cancel as completed cleanup | Cancellation scopes and lifecycle completion |

## 18. Practice Exercise

A telemetry system has three producers:
- Producer A reads CPU metrics.
- Producer B reads memory metrics.
- Producer C reads request latency.

All three producers send events into a shared stream. A subscriber aggregates metrics per minute and emits snapshots to a dashboard. The dashboard may be slow or temporarily stop receiving data.

Requirements:

1. Draw the fan-in graph from the three producers to the publisher and subscriber.
2. Explain why onNext callbacks for the same subscriber must be serialized.
3. Distinguish submit order from timestamp order across the three producers.
4. Design an immutable event carrying sequence or eventTime.
5. Use SubmissionPublisher with an appropriate executor to emit data.
6. Choose submit or offer when the dashboard is slow; define the drop policy.
7. Design the Subscriber to request in batches instead of unbounded demand.
8. If the subscriber processes each event via an async task, how do you preserve per-minute snapshot ordering?
9. If one producer fails, decide whether to continue the stream or emit onError.
10. When the dashboard cancels the subscription, what resources need to be released?
11. Write a test verifying maxConcurrentOnNext equals 1 when three producers submit concurrently.
12. Propose metrics to distinguish slow producers, slow subscribers, and overloaded buffers.

### Reference Hints

- Fan-in needs a publisher or merge stage owning ordering and backpressure.
- Serial signals only guarantee non-overlapping callbacks; they do not guarantee global timestamps.
- Events should be immutable and carry producerId, sequence, or eventTime.
- Dashboards can use latest-value/drop-oldest if only the newest snapshot is needed; audit data needs a lossless policy.
- Batch requests bound the number of permitted deliveries.
- If processing asynchronously, attach sequence/window keys and emit snapshots only once required results are ready.
- A failing producer can be isolated if metrics are independent; if the stream contract cannot continue, emit onError.
- Cancel must stop the subscription, cancel related timers/tasks, and release buffers.
- Use AtomicInteger to measure callback overlap, CountDownLatch to synchronize producers, and check after terminal.
- Monitor submit latency, lag, demand, drop counts, callback duration, and producer errors.

## 19. Key Takeaways

- Flow requires signals to the same subscriber to be serialized with a happens-before relationship.
- Callback serialization does not mean the whole graph runs on one thread.
- onSubscribe must come first; onNext may repeat; onError or onComplete are terminal signals.
- Publishers must not emit onNext beyond demand; non-positive requests are errors.
- Concurrent producers do not automatically establish business order; use sequences/sequencers when order matters.
- SubmissionPublisher supports multiple producers and serializes callbacks per subscriber.
- submit can block when buffers are full; offer needs an explicit drop policy.
- Custom publishers should use an MPSC queue and drain loop/WIP counter to serialize signals.
- Invoke subscriber callbacks outside locks; handle reentrant requests via the drain loop.
- Cancellation is a request to stop the subscription, not confirmation that cleanup is done.
- Signal serialization does not guarantee async work launched inside onNext completes in the same order.
- Immutable payloads, bounded buffers, demand, metrics, and callback overlap tests are essential parts of the design.

When multiple threads emit data concurrently, determine **who owns acceptance order, which component serializes callbacks per subscriber, how demand bounds emission, and whether business order must be restored after parallel processing**. Those rules allow systems to leverage concurrency while keeping a consistent signal contract.
