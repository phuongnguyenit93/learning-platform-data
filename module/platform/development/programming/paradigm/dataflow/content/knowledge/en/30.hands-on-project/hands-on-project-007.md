# Building a Flow Processor and Testing a Slow Receiver

In a reactive pipeline, the source's rate can exceed the sink's processing speed. If a processor ingests data quickly and buffers it unboundedly in the heap, a slow subscriber can make the queue grow indefinitely, leading to high latency, continuous garbage collection, and eventually **OutOfMemoryError**. If the processor emits **onNext** regardless of how many items downstream has requested, it also violates the backpressure contract.

This project builds a **Flow.Processor<Integer, Integer>** in Java 17. The processor transforms each number, holds data in a finite-capacity queue, and emits items only when downstream has demand. It requests a small batch of data from upstream, then requests more as queue slots are freed. A subscriber intentionally processes slowly so we can observe the queue filling up, demand draining, and pressure propagating back to the source.

This lesson belongs to the **Hands-on Projects** chapter of the **DATAFLOW_PROGRAMMING** module. The goal is to implement a processor with real backpressure, test it with **SubmissionPublisher**, measure **submit** duration, track queue depth, and confirm no items are lost or over-emitted. The example uses only the built-in **java.util.concurrent.Flow** API in JDK 17, without external Reactive Streams libraries.

## 1. Objectives and Completion Criteria

After this project, you can:
- Create a class implementing **Flow.Processor<T, R>**.
- Receive a **Flow.Subscription** from upstream and manage demand from downstream.
- Use a bounded queue to limit pending items.
- Avoid emitting **onNext** when downstream has not requested items.
- Avoid requesting unbounded items from upstream.
- Deliver completion/error in the right order after processing received data.
- Test behavior when a subscriber is intentionally slow.
- Measure producer submit duration, received item count, and peak queue depth.

**Acceptance criteria**

- 20 inputs produce 20 outputs in exact order.
- Outputs equal inputs multiplied by 10.
- The processor never holds more than capacity items in the queue.
- When the receiver is slow, the processor stops requesting more after the buffer fills.
- **onComplete** arrives only after all items have been delivered to the receiver.
- Errors and cancellation are never turned into normal completion.

## 2. Project Architecture

The graph in this lesson has four components:

~~~mermaid
flowchart LR
    S["SubmissionPublisher<br/>Source"] --> P["BoundedTransformProcessor<br/>capacity = 4"]
    P --> Q[["Bounded queue<br/>4 items"]]
    Q --> W["Single worker<br/>transform x 10"]
    W --> R["SlowReceiver<br/>request(1), delay"]
~~~

**SubmissionPublisher** is the source implementing **Flow.Publisher**. **BoundedTransformProcessor** is the processing node that both receives data from upstream and emits results downstream. **SlowReceiver** requests one item at a time and intentionally delays processing before requesting the next item.

File layout:

~~~text
flow-slow-receiver/
└── src/
    └── main/
        └── java/
            └── demo/
                ├── BoundedTransformProcessor.java
                └── SlowReceiverDemo.java
~~~

Maven or Gradle is not needed for this example. Flow, SubmissionPublisher, ArrayBlockingQueue, and executors are all part of the JDK.

## 3. Understanding the Flow Contract Before Writing Code

**Flow.Processor<T, R>** is simultaneously:
- **Flow.Subscriber<T>**: receives items, subscription, errors, and completion from upstream.
- **Flow.Publisher<R>**: provides a subscription and emits items, errors, and completion to downstream.

Key signals:

| Signal | Direction | Meaning |
| --- | --- | --- |
| onSubscribe(subscription) | Publisher → Subscriber | Supplies subscription so subscriber can request or cancel |
| request(n) | Subscriber → Publisher | Requests emission of at most n additional items |
| onNext(item) | Publisher → Subscriber | Emits one requested item |
| onError(error) | Publisher → Subscriber | Terminates stream with an error |
| onComplete() | Publisher → Subscriber | Normal stream termination |

### 3.1. Demand Is the Number of Items Downstream Is Allowed to Receive

If a subscriber calls request(3), the publisher is permitted to emit at most three items against that demand. When the subscriber finishes processing and wants more, it requests again.

Demand is not queue capacity. These two concepts play different roles:
- Demand bounds how many items downstream permits to be emitted.
- Queue capacity bounds how many items the processor keeps waiting in memory.

The processor must coordinate both to avoid emitting beyond demand and avoid unbounded buffering.

### 3.2. Project Rules

We adopt these implementation decisions:
1. A processor accepts only one downstream subscriber.
2. The queue is an ArrayBlockingQueue with fixed capacity.
3. The processor prefetches at most capacity items from upstream initially.
4. When the worker takes an item from the queue, the processor requests one more item from upstream to refill the freed slot.
5. The worker dequeues an item only when downstream demand is greater than 0.
6. A single worker runs transforms and invokes downstream callbacks, preserving output order.
7. Upstream onComplete is forwarded after the queue has drained.
8. Upstream onError is forwarded after items already in the queue; transform errors fail fast and cancel upstream.

With this prefetch strategy, the queue holds at most capacity items and the worker may hold one additional item being processed/emitted. Every queue or buffer at the source, processor, and sink requires its own capacity.

## 4. Implementing BoundedTransformProcessor

Create BoundedTransformProcessor.java:

~~~java
package demo;

import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public final class BoundedTransformProcessor<T, R>
        implements Flow.Processor<T, R>, AutoCloseable {

    private final ArrayBlockingQueue<T> buffer;
    private final int capacity;
    private final Function<? super T, ? extends R> transform;
    private final ExecutorService worker;
    private final Object lock = new Object();
    private final AtomicInteger maxObservedDepth = new AtomicInteger();

    private Flow.Subscription upstream;
    private Flow.Subscriber<? super R> downstream;

    private long downstreamDemand;
    private boolean downstreamReady;
    private boolean started;
    private boolean upstreamCompleted;
    private boolean cancelled;
    private boolean terminalSent;

    private Throwable upstreamFailure;
    private Throwable processingFailure;

    public BoundedTransformProcessor(
            int capacity,
            Function<? super T, ? extends R> transform) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.capacity = capacity;
        this.buffer = new ArrayBlockingQueue<>(capacity);
        this.transform = Objects.requireNonNull(transform);

        this.worker = Executors.newSingleThreadExecutor(task -> {
            Thread thread = new Thread(task, "flow-processor-worker");
            thread.setDaemon(true);
            return thread;
        });
    }

    @Override
    public void subscribe(Flow.Subscriber<? super R> subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");

        boolean reject;
        synchronized (lock) {
            reject = downstream != null || cancelled || terminalSent;
            if (!reject) {
                downstream = subscriber;
            }
        }

        if (reject) {
            subscriber.onSubscribe(new Flow.Subscription() {
                @Override
                public void request(long n) {
                    // This rejected subscription cannot emit items.
                }

                @Override
                public void cancel() {
                    // Nothing to cancel.
                }
            });
            subscriber.onError(
                new IllegalStateException(
                    "processor accepts only one downstream subscriber"
                )
            );
            return;
        }

        try {
            subscriber.onSubscribe(new DownstreamSubscription());
        } catch (RuntimeException callbackFailure) {
            cancelDownstream();
            return;
        }

        synchronized (lock) {
            downstreamReady = true;
            lock.notifyAll();
        }

        startIfReady();
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        Objects.requireNonNull(subscription, "subscription");

        boolean reject;
        synchronized (lock) {
            reject = upstream != null || cancelled || terminalSent;
            if (!reject) {
                upstream = subscription;
            }
        }

        if (reject) {
            subscription.cancel();
            return;
        }

        startIfReady();
    }

    @Override
    public void onNext(T item) {
        if (item == null) {
            failProcessing(
                new NullPointerException("Flow does not permit null items")
            );
            return;
        }

        boolean protocolViolation;
        boolean overflow = false;

        synchronized (lock) {
            protocolViolation = cancelled
                || terminalSent
                || upstreamCompleted
                || upstreamFailure != null
                || !started;

            if (!protocolViolation && processingFailure == null) {
                overflow = !buffer.offer(item);

                if (!overflow) {
                    maxObservedDepth.accumulateAndGet(
                        buffer.size(),
                        Math::max
                    );
                    lock.notifyAll();
                }
            }
        }

        if (protocolViolation) {
            failProcessing(
                new IllegalStateException(
                    "upstream emitted outside the active subscription"
                )
            );
        } else if (overflow) {
            failProcessing(
                new IllegalStateException(
                    "upstream exceeded the processor prefetch capacity"
                )
            );
        }
    }

    @Override
    public void onError(Throwable error) {
        Throwable actual = error != null
            ? error
            : new NullPointerException("upstream error must not be null");

        synchronized (lock) {
            if (cancelled || terminalSent
                    || upstreamCompleted || upstreamFailure != null) {
                return;
            }

            upstreamFailure = actual;
            lock.notifyAll();
        }
    }

    @Override
    public void onComplete() {
        synchronized (lock) {
            if (cancelled || terminalSent
                    || upstreamCompleted || upstreamFailure != null) {
                return;
            }

            upstreamCompleted = true;
            lock.notifyAll();
        }
    }

    public int bufferedItems() {
        return buffer.size();
    }

    public int maxBufferedItems() {
        return maxObservedDepth.get();
    }

    private void startIfReady() {
        Flow.Subscription source;
        boolean requestInitial;

        synchronized (lock) {
            if (started || !downstreamReady || upstream == null
                    || cancelled || terminalSent) {
                return;
            }

            started = true;
            source = upstream;
            requestInitial = processingFailure == null
                && !upstreamCompleted
                && upstreamFailure == null;
        }

        try {
            worker.execute(this::drain);
        } catch (RejectedExecutionException error) {
            failProcessing(error);
            signalError(error);
            return;
        }

        if (requestInitial) {
            try {
                source.request(capacity);
            } catch (RuntimeException error) {
                failProcessing(error);
            }
        }
    }

    private void requestDownstream(long n) {
        if (n <= 0) {
            failProcessing(
                new IllegalArgumentException("request amount must be positive")
            );
            return;
        }

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            downstreamDemand = addCap(downstreamDemand, n);
            lock.notifyAll();
        }
    }

    private static long addCap(long current, long increment) {
        long sum = current + increment;
        return sum < 0L ? Long.MAX_VALUE : sum;
    }

    private void requestUpstreamOne() {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent || upstreamCompleted
                    || upstreamFailure != null || processingFailure != null) {
                return;
            }
            source = upstream;
        }

        if (source != null) {
            try {
                source.request(1);
            } catch (RuntimeException error) {
                failProcessing(error);
            }
        }
    }

    private void drain() {
        try {
            while (true) {
                T item = null;
                boolean complete = false;
                boolean replenish = false;
                Throwable terminalError = null;

                synchronized (lock) {
                    while (!cancelled
                            && processingFailure == null
                            && (buffer.isEmpty() || downstreamDemand == 0)
                            && !(buffer.isEmpty()
                                && (upstreamCompleted || upstreamFailure != null))) {
                        lock.wait();
                    }

                    if (cancelled) {
                        return;
                    }

                    if (processingFailure != null) {
                        terminalError = processingFailure;
                    } else if (buffer.isEmpty() && upstreamFailure != null) {
                        terminalError = upstreamFailure;
                    } else if (buffer.isEmpty() && upstreamCompleted) {
                        complete = true;
                    } else {
                        item = buffer.poll();

                        if (downstreamDemand != Long.MAX_VALUE) {
                            downstreamDemand--;
                        }

                        replenish = !upstreamCompleted && upstreamFailure == null;
                    }
                }

                if (terminalError != null) {
                    signalError(terminalError);
                    return;
                }

                if (complete) {
                    signalComplete();
                    return;
                }

                if (replenish) {
                    requestUpstreamOne();
                }

                R output;
                try {
                    output = transform.apply(item);
                    if (output == null) {
                        throw new NullPointerException(
                            "processor transform must not return null"
                        );
                    }
                } catch (RuntimeException error) {
                    failProcessing(error);
                    continue;
                }

                synchronized (lock) {
                    if (cancelled || processingFailure != null) {
                        continue;
                    }
                }

                try {
                    downstream.onNext(output);
                } catch (RuntimeException callbackFailure) {
                    failProcessing(callbackFailure);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            cancelDownstream();
        } finally {
            worker.shutdown();
        }
    }

    private void failProcessing(Throwable error) {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent || processingFailure != null) {
                return;
            }

            processingFailure = error;
            buffer.clear();
            source = upstream;
            lock.notifyAll();
        }

        if (source != null) {
            source.cancel();
        }
    }

    private void signalError(Throwable error) {
        Flow.Subscriber<? super R> target;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            terminalSent = true;
            target = downstream;
        }

        try {
            target.onError(error);
        } catch (RuntimeException ignored) {
            // A subscriber callback must not restart processor signaling.
        }
    }

    private void signalComplete() {
        Flow.Subscriber<? super R> target;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            terminalSent = true;
            target = downstream;
        }

        try {
            target.onComplete();
        } catch (RuntimeException ignored) {
            // The terminal signal has already been delivered.
        }
    }

    private void cancelDownstream() {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            cancelled = true;
            buffer.clear();
            source = upstream;
            lock.notifyAll();
        }

        if (source != null) {
            source.cancel();
        }
    }

    @Override
    public void close() {
        cancelDownstream();
        worker.shutdownNow();
    }

    private final class DownstreamSubscription implements Flow.Subscription {
        @Override
        public void request(long n) {
            requestDownstream(n);
        }

        @Override
        public void cancel() {
            cancelDownstream();
        }
    }
}
~~~

### 4.1. How the Processor Starts

The processor starts its worker only after both sides are ready:
- Downstream has called subscribe and received onSubscribe.
- Upstream has provided a subscription.

The downstreamReady flag prevents the worker from emitting onNext before downstream receives its subscription. The processor initially requests exactly capacity items, never Long.MAX_VALUE.

### 4.2. How the Queue Is Kept Bounded

When the worker takes an item from the queue, a slot is freed. The processor calls upstream.request(1) to allow the source to emit at most one more item.

The worker dequeues only when downstreamDemand is greater than 0. If the receiver is slow inside onNext, the worker pauses; the queue may fill up to capacity. At that point the processor stops taking more items and stops issuing upstream requests.

This is where backpressure is created. A bounded buffer forces pressure backward to the source instead of allowing unbounded heap growth.

### 4.3. Handling Terminal Signals

- onComplete marks upstream as completed. The worker finishes emitting buffered items before calling downstream onComplete.
- onError is recorded. The worker drains already-received items according to demand before forwarding downstream onError.
- Transform errors fail fast: the processor cancels upstream, clears pending items, and emits onError.
- Downstream cancel() cancels upstream, clears the buffer, and stops the worker.
- close() is an application cleanup operation; it does not pretend to be natural completion.

This example supports a single subscriber to keep demand and terminal signal logic observable. If multicast is needed, each subscriber requires its own demand/buffer policy.

## 5. Creating the Slow Receiver

Create SlowReceiverDemo.java. The subscriber below requests only one item. After each onNext, it waits 120 ms before requesting the next item.

~~~java
package demo;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class SlowReceiverDemo {
    static final class SlowReceiver implements Flow.Subscriber<Integer> {
        private final CountDownLatch completed;
        private final AtomicInteger received = new AtomicInteger();

        private Flow.Subscription subscription;

        SlowReceiver(CountDownLatch completed) {
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            try {
                // Deliberately slow: this is a test fixture.
                TimeUnit.MILLISECONDS.sleep(120);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                subscription.cancel();
                return;
            }

            int expected = (received.get() + 1) * 10;
            if (item != expected) {
                throw new IllegalStateException(
                    "expected output " + expected + " but received " + item
                );
            }

            int count = received.incrementAndGet();
            System.out.printf(
                "receiver item=%d received=%d%n",
                item,
                count
            );

            // Request the next item only after this one is handled.
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("receiver failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("receiver completed");
            completed.countDown();
        }

        int receivedCount() {
            return received.get();
        }
    }

    public static void main(String[] args) throws Exception {
        var publisherExecutor = java.util.concurrent.Executors
            .newFixedThreadPool(2);

        var source = new java.util.concurrent.SubmissionPublisher<Integer>(
            publisherExecutor,
            4
        );

        var processor = new BoundedTransformProcessor<Integer, Integer>(
            4,
            value -> value * 10
        );

        var completed = new CountDownLatch(1);
        var receiver = new SlowReceiver(completed);

        try {
            source.subscribe(processor);
            processor.subscribe(receiver);

            for (int value = 1; value <= 20; value++) {
                long started = System.nanoTime();
                int estimatedLag = source.submit(value);
                long elapsed = System.nanoTime() - started;

                System.out.printf(
                    "submit=%d elapsedMs=%.3f estimatedLag=%d%n",
                    value,
                    elapsed / 1_000_000.0,
                    estimatedLag
                );
            }

            source.close();

            if (!completed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "receiver did not terminate before the deadline"
                );
            }

            if (receiver.receivedCount() != 20) {
                throw new AssertionError(
                    "expected 20 outputs but received "
                        + receiver.receivedCount()
                );
            }

            if (processor.maxBufferedItems() > 4) {
                throw new AssertionError(
                    "processor queue exceeded its capacity"
                );
            }

            System.out.println(
                "max processor queue depth="
                    + processor.maxBufferedItems()
            );
            System.out.println("all 20 outputs received");
        } finally {
            source.close();
            processor.close();

            publisherExecutor.shutdown();
            if (!publisherExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                publisherExecutor.shutdownNow();
            }
        }
    }
}
~~~

SubmissionPublisher has its own buffer with capacity 4. The processor also has queue capacity 4. Slow receiver requests one item at a time and delays 120 ms in the callback, so the processor cannot continuously dequeue. When the processor buffer fills, it stops requesting upstream; SubmissionPublisher's buffer can accumulate and submit calls may have to wait.

Note: submit duration measured here is the API submit time across SubmissionPublisher's full scheduling/buffering path. It is not a pure measurement of processor queue residence. estimatedLag is an estimate reported by the publisher, not a measurement of the processor's queue depth.

## 6. Compiling and Running

From the flow-slow-receiver directory, using JDK 17:

~~~powershell
javac --release 17 -d out src/main/java/demo/BoundedTransformProcessor.java src/main/java/demo/SlowReceiverDemo.java
java -cp out demo.SlowReceiverDemo
~~~

No dependencies outside the JDK are needed.

Illustrative partial output:

~~~text
submit=1 elapsedMs=0.4 estimatedLag=1
submit=2 elapsedMs=0.1 estimatedLag=2
submit=3 elapsedMs=0.1 estimatedLag=3
submit=4 elapsedMs=0.1 estimatedLag=4
receiver item=10 received=1
receiver item=20 received=2
...
receiver item=200 received=20
receiver completed
max processor queue depth=4
all 20 outputs received
~~~

Timings and estimatedLag vary by machine, scheduler, and when the source is subscribed. What must be verified:
- Receiver receives all 20 items.
- Outputs are in order 10, 20, ..., 200.
- Peak queue depth never exceeds 4.
- receiver completed appears after the last item.
- When the receiver is slow, some submit calls can take longer due to backpressure in the publisher chain.

Do not use a fixed millisecond threshold to assert test pass/fail. This is a demo for observing flow control; performance requires dedicated benchmarks in a stable environment.

## 7. Reading the Backpressure Flow Step by Step

~~~mermaid
sequenceDiagram
    participant S as Source
    participant P as Processor
    participant Q as Bounded queue
    participant R as Slow receiver

    P->>S: request(4)
    S->>P: onNext(1..4)
    P->>Q: enqueue 4 items
    R->>P: request(1)
    P->>Q: dequeue item 1
    P->>S: request(1)
    S->>P: onNext(5)
    P->>Q: enqueue item 5
    P->>R: onNext(transformed 1)
    Note over P,R: Receiver processes slowly
    Note over Q: Queue is full, worker waits for next demand
    Note over P,S: Processor stops requesting more
    R->>P: request(1)
    P->>Q: dequeue next item
    P->>S: request(1)
~~~

Sequence of events:
1. Processor prefetches at most four items.
2. Downstream initially has demand for only one item.
3. Worker dequeues an item and frees one slot.
4. Processor requests one more item from upstream.
5. Worker transforms and calls downstream onNext.
6. Receiver takes 120 ms before requesting the next item.
7. While the receiver processes, the worker does not dequeue the next item. The queue can fill up again.
8. Once the queue is full, the processor issues no new upstream requests.
9. When the receiver requests more, the worker resumes dequeuing and reopens capacity.

The key point is that the processor does not need to know why the receiver is slow. It simply honors demand and capacity. Backpressure propagates through the subscription contract.

## 8. Testing Key Scenarios

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Fast receiver | Remove delay in onNext | Queue stays low, source runs faster |
| Slow receiver | Increase delay to 300 ms | Queue hits capacity, submit may block |
| Zero demand | Do not request next item | Processor stops dequeuing and stops prefetching once queue fills |
| Capacity 1 | Create processor with capacity 1 | At most one item in queue |
| Transform error | Transform throws exception on one input | Upstream cancelled, downstream gets onError |
| Source error | Source calls closeExceptionally | Buffered items drain per demand, then onError is sent |
| Source completes | Source calls close | Buffer drains, then downstream gets onComplete |
| Receiver cancels | Call subscription.cancel() after several items | Processor cancels upstream and stops emitting |
| Invalid request | Call request(0) | Downstream receives onError |
| Upstream over-emits | Use a non-compliant Flow publisher | Processor errors on buffer overflow or protocol violation |

### 8.1. Testing Capacity 1

Replace:

~~~java
new BoundedTransformProcessor<Integer, Integer>(4, value -> value * 10)
~~~

with:

~~~java
new BoundedTransformProcessor<Integer, Integer>(1, value -> value * 10)
~~~

With capacity 1, the processor prefetches only one item. When the worker takes that item, it requests one new item. A slow receiver stops the worker from dequeuing, so the queue holds at most one waiting item.

Small capacity reduces memory and limits work-ahead, though it can reduce throughput if stages have jittery latency. Large capacity absorbs bursts better, but increases memory and queueing latency. Choose based on payload size, arrival rate, service rate, and latency objectives.

### 8.2. Testing Transform Failure

Replace the transform with:

~~~java
value -> {
    if (value == 7) {
        throw new IllegalArgumentException("invalid value");
    }
    return value * 10;
}
~~~

The processor turns the transform failure into onError and cancels upstream. The example uses fail-fast, so remaining buffered items are cleared. If an application needs retries or a dead-letter queue, put that policy in a dedicated stage with its own contract instead of silently ignoring exceptions.

### 8.3. Testing Source Failure

You can replace source.close() with:

~~~java
source.closeExceptionally(
    new IllegalStateException("simulated source failure")
);
~~~

SubmissionPublisher signals the error to the processor after processing already-submitted signals per its contract. The processor keeps already-received items in the queue and emits them per downstream demand before forwarding the upstream error. This is the choice made in this lesson's implementation; another processor could choose a fail-fast policy, but must clearly document which items may be dropped.

## 9. Observability and Measurement

To understand why a processor is slow, do not look only at total duration.

| Metric | Where measured | Question |
| --- | --- | --- |
| Source submit duration | Around source.submit | How long does producer take to submit? |
| Processor queue depth | bufferedItems() | How many items are waiting? |
| Maximum queue depth | maxBufferedItems() | Has the buffer hit capacity? |
| Downstream demand | Internal demand field or metric | How many more items does subscriber allow? |
| Transform duration | Around transform.apply | Is processor logic CPU-intensive? |
| Receiver processing duration | Inside receiver's onNext | How long does sink take per item? |
| Output count | Receiver counter | Are any items missing or duplicated? |
| Terminal outcome | onComplete/onError | Did stream end normally or with error? |

In production:
- Use histograms for latency, not just averages.
- Use counters for items accepted, emitted, dropped, failed, and retried.
- Use gauges for queue depth and in-flight work.
- Do not use event IDs or packet IDs as metric labels.
- Use traces to connect source, processor, and sink.
- Record buffer capacity at every stage.

### 9.1. Separating Queue Wait from Processing Time

To measure queue residence, attach a timestamp to an envelope upon enqueue and subtract upon dequeue. Do not treat submit time as queue residence: submit can wait on the upstream publisher buffer, scheduling, or subscriber lag.

Similarly, transform duration measures only transform.apply. If the receiver's onNext blocks for 120 ms, that is downstream callback time, not transform compute time.

### 9.2. Identifying Bottlenecks

- Queue always empty, high CPU: transform may be the bottleneck.
- Queue frequently full, slow receiver: downstream demand/service rate is the bottleneck.
- Queue full yet receiver is fast: inspect worker scheduling, upstream bursts, or contention.
- Submit duration increasing: pressure has propagated back to the source publisher; inspect buffers and source API.
- High P99 with low P50: inspect bursts, GC, locks, payload sizes, and receiver tail latency.

Do not immediately increase queue capacity when seeing a full queue. If the sink is slower than the source over long periods, a larger queue only buffers more data and increases latency.

## 10. Limitations and Design Choices

The processor in this lesson is an educational implementation with intentionally explicit limitations:
- Supports only a single downstream subscriber.
- A single sequential worker preserves output order.
- Transform and downstream onNext run on the same worker; a slow receiver holds the worker.
- Upstream prefetch is at most capacity items, plus at most one item being processed/emitted by the worker.
- Transform errors fail fast and discard remaining buffered items.
- No retry, persistence, checkpointing, or durable queue.
- close() cancels the subscription and stops the worker; this is cancellation/cleanup, not graceful completion.
- Does not create its own scheduler for retries or reconnects.

In production systems, you may need:
- Multiple workers while preserving ordering by key/partition.
- Separate bounded executors for transform and sink.
- Per-subscriber demand/buffers if multicasting.
- Retry budgets, dead-lettering, and idempotency.
- Durable checkpoints and offset commits.
- Metrics/tracing with sampling.
- Graceful shutdown with deadlines and draining.
- Per-tenant resource quotas.

### 10.1. Why Not Use an Unbounded Queue?

An unbounded queue only delays overload. If the source emits 10,000 items/second while the receiver processes only 2,000 items/second, the backlog grows by roughly 8,000 items/second. Over time, heap is exhausted and latency grows without bound.

A bounded queue turns overload into a manageable signal: upstream slows down, producers block, or a reject/spill policy triggers.

### 10.2. Why Not Request Long.MAX_VALUE?

If a processor requests unbounded items from upstream and relies solely on a bounded queue, the queue can overflow immediately when the source emits fast. Requests must be tied to buffer capacity and downstream consumption ability. In this lesson, each dequeue frees one slot and issues exactly one new request.

## 11. Extension Exercises

1. **Vary receiver delay:** Test 0 ms, 50 ms, 120 ms, and 300 ms. Record total time, max queue depth, and submit durations. Explain the trend.
2. **Compare capacities:** Run with capacities 1, 4, and 32. Compare throughput, queue depth, and producer wait time.
3. **Batch demand:** Modify receiver to request 5 items at a time after each batch. Verify order and demand limits.
4. **CPU-heavy transform:** Add CPU work to transform. Separate transform duration from receiver delay.
5. **Transform failure:** Make the 7th input fail. Verify upstream is cancelled and downstream receives exactly one terminal error.
6. **Source failure:** Use closeExceptionally. Verify buffered items and error are delivered per policy.
7. **Cancellation:** Receiver cancels after 5 items. Verify the source does not continue emitting indefinitely.
8. **Multiple subscribers:** Try registering a second subscriber. Explain why the current implementation rejects it and what changes are needed for multicast.
9. **Byte-based capacity:** Replace item count limit with total payload bytes limit. Test large/small packets.
10. **Per-key ordering:** Design multiple workers while preserving order for the same key. Define partitioning and queue strategy.

## 12. Acceptance Checklist

**Flow contract**
- [ ] Downstream receives onSubscribe before onNext.
- [ ] request(n) with n <= 0 triggers onError.
- [ ] Processor never emits beyond demand.
- [ ] Processor requests upstream only per prefetch/capacity.
- [ ] Cancel propagates backward to upstream.
- [ ] Terminal signal is emitted only once.

**Buffer and ordering**
- [ ] Queue has finite capacity.
- [ ] Queue depth never exceeds capacity.
- [ ] Sequential worker preserves output order.
- [ ] Source completion is emitted only after buffer drains.
- [ ] Error policy for buffered items is clearly documented.

**Slow receiver**
- [ ] Receiver requests one item at a time.
- [ ] Receiver is intentionally slow in the test fixture.
- [ ] Producer submit durations are recorded.
- [ ] Receiver receives the expected number of items.
- [ ] Transformed outputs are correct.
- [ ] No fixed submit duration is used as a performance assertion.

**Lifecycle**
- [ ] Executor is shut down.
- [ ] Source is closed.
- [ ] Cancellation is not recorded as natural completion.
- [ ] Demo timeout causes test to fail clearly.
- [ ] No worker threads remain running after the demo ends.

## Conclusion

You built a Flow.Processor with a bounded queue, managed downstream demand, and throttled upstream via finite prefetching. A slow receiver pauses the worker inside the callback; the queue fills to capacity; the processor stops requesting upstream; pressure continues propagating back to the source. When the receiver requests more, the processor frees slots and resumes processing.

The project proves three points: a finite queue bounds memory, demand governs when a processor may emit items, and terminal signals should only be sent after received items are handled according to contract. When applying this to real graphs, add metrics, retry/durability policies, resource quotas, and graceful shutdown suited to your pipeline's requirements.
