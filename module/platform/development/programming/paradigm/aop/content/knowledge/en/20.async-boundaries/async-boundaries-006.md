# Interfering with Event Streams and the Risk of Breaking Backpressure in AOP

## 1. Problem and Objectives

Aspect-Oriented Programming (AOP) separates cross-cutting concerns such as timing, logging, tracing, access control, and telemetry from business logic. With synchronous calls, an `around` advice typically runs before/after a method and observes the return point or exception right there. With asynchronous event streams, **a method returning does not mean the work has finished**: results may appear on another thread, multiple times, or never be emitted if cancelled.

The most critical risk arises when an aspect inadvertently turns a demand-controlled channel into one that pushes data too fast, overflowing queues, increasing latency, exhausting memory, or violating the producer–consumer contract. After this lesson, the learner will be able to distinguish call time from event lifecycle, recognize interventions that break backpressure, and design an advice that observes signals while preserving stream behavior.

## 2. Signal Model and Asynchronous Boundaries

A Reactive Streams-style flow, reflected in Java 9+ by interfaces in `java.util.concurrent.Flow`, has the following roles:

- **Publisher:** data emitter; registers a `Subscriber` via `subscribe`.
- **Subscriber:** data receiver; receives `onSubscribe`, `onNext`, and finally `onError` or `onComplete`.
- **Subscription:** control channel between subscriber and publisher; `request(n)` signals demand, `cancel()` stops receiving.
- **Demand:** number of elements the subscriber still permits to be sent. `request(n)` calls accumulate; `n` must be positive.

Data flows forward, while demand flows backward:

~~~mermaid
flowchart LR
    P[Publisher] -->|onNext / onError / onComplete| A[Signal-observing Aspect]
    A -->|forwards signals| S[Subscriber]
    S -->|request n / cancel| A
    A -->|forwards demand / cancel| P
~~~

Contract to preserve: within a `Subscription`, the number of `onNext` signals emitted must not exceed the total valid demand requested, accounting for elements already sent; `cancel` must be forwarded; terminal signals occur at most once and no data may be emitted after termination. `request(n)` is a **permission cap**, not a requirement that the publisher emit all `n` elements.

Some callback-, event-bus-, or listener-based event delivery systems only support `emit` / `onEvent` and **have no demand mechanism**. In that case you cannot claim backpressure is preserved; you must explicitly define a queuing, rejection, source-throttling, coalescing, or dropping strategy according to the business contract.

### When does advice execute?

Suppose a method returns `CompletionStage<T>` or `Flow.Publisher<T>`:

1. `before` or `around` at the **method call** only witnesses creating/returning the asynchronous object; it does not yet know the final outcome.
2. Callbacks on `CompletionStage` may run when the stage completes, sometimes right on the stage-completing thread; heavy callbacks slow down that processing thread itself.
3. With `Publisher`, receiving the publisher object, calling `subscribe`, receiving `onSubscribe`, each `onNext`, and the terminal signal are distinct points. Some publishers only begin work after subscribing; some spawn their own threads or emit continuously.
4. Advice may run on the calling thread, the event-processing thread, or another thread chosen by a scheduler/executor. Do not assume thread-local context travels across this boundary automatically.

Therefore, measuring from call entry to return only measures **task creation cost**. To measure the whole stream, you must specify whether you are measuring from `subscribe` to the terminal signal, from `request` to delivering `onNext`, or from when an event is created until its processing finishes.

## 3. What Is Backpressure and Why Can an Aspect Break It?

For a subscriber, you can visualize:

`remaining_demand = total_valid_requests − delivered_onNext_count`

This is a mental model for a single subscription, not a shared global variable. With buffers, you must distinguish items sitting in a queue from demand already granted for **delivery downstream**; buffered events do not automatically become new demand.

Even without modifying data, an advice can corrupt the stream:

| Intervention | Risk | Appropriate approach |
| --- | --- | --- |
| Advice proactively calls `request(Long.MAX_VALUE)` to "see all" data | Turns bounded demand into effectively unbounded demand; upstream may produce too fast | Forward only `request(n)` issued by downstream |
| Advice calls `subscribe` an extra time to log | May start the source task a second time, cause side effects, waste resources, or receive a different copy | Observe the real subscription via a decorator; do not create a second subscriber |
| `onNext` performs network logging or synchronous DB writes | Blocks the signal-emitting thread, increases latency, creates bottlenecks on the event loop | Record lightweight counters/timestamps; export telemetry to a bounded queue |
| Pushes all events into an unbounded queue inside advice | Memory grows even while downstream is slow; hides true backpressure | Avoid queues when unnecessary; if needed, bound capacity and define overflow policy |
| Calls `request(n + k)` or extra `request` calls for metrics | Upstream receives more demand than the consumer allows | Preserve the exact demand values and call counts from downstream |
| Drops/filters some `onNext` without adjusting demand accounting | Imbalance between upstream and downstream, potentially stalling upstream or starving downstream | If filtering/transforming statefully, use backpressure-aware operators and prove demand replenishment rules |
| `onNext` calls downstream concurrently from multiple threads | Breaks signal serialization; race conditions inside subscriber | Keep callbacks serialized; avoid emitting extra out-of-protocol signals |
| Swallows `onError`, forgets `cancel`, or emits `onComplete` early | Corrupts terminal semantics, leaks subscriptions/resources | Forward exactly one terminal signal and cancel when requested |

Example: a consumer processes 100 events/second while a producer generates 10,000 events/second. If an advice introduces an unbounded queue, backlog can grow by nearly 9,900 events every second. After 60 seconds that is roughly 594,000 unprocessed events (assuming steady rates and no throttling). This illustrates **backlog accumulation**, not a benchmark figure. Bounding demand and buffer size lets the reactive system adapt in a controlled way instead of retaining every event.

## 4. Designing a Safe Aspect at the Event Boundary

### 4.1 Observing without seizing control

When signal-level logging/tracing is needed, wrap `Subscriber` and `Subscription`:

- `onSubscribe(original)`: pass downstream a delegating `Subscription`. `request(n)` must forward **the exact `n`, exactly once**, in valid order to `original.request(n)`. `cancel()` must forward `original.cancel()`.
- `onNext(item)`: record a brief measurement, then pass **that exact item** downstream once; do not secretly buffer, duplicate into multiple sends, create a second subscriber, or request extra data.
- `onError(error)` and `onComplete()`: record status then forward the exact signal downstream; do not alter the error type or emit further signals.
- Telemetry should avoid throwing errors. If metrics/logging tooling fails, observation should not turn itself into a stream error; error-catching boundaries must be explicitly designed.
- Preserve callback serialization per protocol. Do not offload `onNext` to another executor without proper serialization, queue management, and demand management.

This corresponds to a **decorator/interceptor at the subscription boundary**, which can be installed via proxy, bytecode weaving, or explicit object wrapping. A pointcut on the publisher-creating method is usually insufficient to see individual events: to measure the stream, advice must wrap subscription behavior or callbacks, not just measure method execution time.

### 4.2 Standalone Java 17+ Example: Tracing Signals While Respecting request(1)

The code below uses JDK `Flow` and `SubmissionPublisher` with no external libraries. The subscriber requests **only one element at a time**. `TracingSubscriber` acts as the AOP observation component: every `request` and `cancel` is delegated without generating extra demand. The example uses a three-element source to illustrate the signal contract; `SubmissionPublisher` **has its own internal buffer**, so `request(1)` throttles delivery to the subscriber without prohibiting the producer from submitting multiple items into the buffer ahead of time.

File: `BackpressureAspectDemo.java`

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class BackpressureAspectDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher = new SubmissionPublisher<>()) {
            publisher.subscribe(
                new TracingSubscriber<>(new OneByOneSubscriber(done))
            );

            for (int value = 1; value <= 3; value++) {
                publisher.submit(value);
            }
        }

        if (!done.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Subscriber did not finish");
        }
    }

    static final class TracingSubscriber<T> implements Flow.Subscriber<T> {
        private final Flow.Subscriber<? super T> downstream;

        TracingSubscriber(Flow.Subscriber<? super T> downstream) {
            this.downstream = downstream;
        }

        @Override
        public void onSubscribe(Flow.Subscription upstream) {
            downstream.onSubscribe(new Flow.Subscription() {
                @Override
                public void request(long n) {
                    System.out.println("trace request(" + n + ")");
                    upstream.request(n);
                }

                @Override
                public void cancel() {
                    System.out.println("trace cancel");
                    upstream.cancel();
                }
            });
        }

        @Override
        public void onNext(T item) {
            System.out.println("trace onNext(" + item + ")");
            downstream.onNext(item);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("trace error: " + error);
            downstream.onError(error);
        }

        @Override
        public void onComplete() {
            System.out.println("trace complete");
            downstream.onComplete();
        }
    }

    static final class OneByOneSubscriber implements Flow.Subscriber<Integer> {
        private final CountDownLatch done;
        private Flow.Subscription subscription;

        OneByOneSubscriber(CountDownLatch done) {
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer value) {
            System.out.println("consume " + value);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("failed: " + error);
            done.countDown();
        }

        @Override
        public void onComplete() {
            done.countDown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac BackpressureAspectDemo.java
java BackpressureAspectDemo
~~~

With normal stream completion, stdout is:

~~~text
trace request(1)
trace onNext(1)
consume 1
trace request(1)
trace onNext(2)
consume 2
trace request(1)
trace onNext(3)
consume 3
trace request(1)
trace complete
~~~

Here the consumer calls `request(1)` after each item is processed, including after the final element because it does not yet know the publisher will complete. The trace observes those exact calls; there is no `request(Long.MAX_VALUE)` injected by the aspect. Signals on the same subscription are processed sequentially, though you must not assume every publisher shares the same thread or buffers like `SubmissionPublisher`.

**Pattern limits:** This is a decorator illustrating where to place advice; it is not a complete runtime weaving setup. In a production system, instrumentation also needs telemetry error-handling policies, resource budgeting, and load measurement. If your goal is to measure event production rate or queue depth accurately, you must also measure at the source/buffer side; tracing downstream `onNext` alone does not supply those two numbers.

### 4.3 Advice on CompletionStage Differs from Advice on Publisher

`CompletionStage<T>` has a single completion outcome (success or failure), not a sequence of `request(n)`/`onNext`. Advice recording stage return will not see when the stage completes. You can attach a `whenComplete` callback to measure terminal outcome, noting:

- The callback may run on the stage-completing thread, or immediately on registration if the stage is already done; avoid blocking I/O or heavy work.
- Telemetry must catch its own errors and not replace the business result/exception. If returning a stage to the caller, explicitly decide whether to return the original stage or the new dependent stage.
- Cancelling a `CompletableFuture` does not guarantee cancelling all underlying tasks or I/O; do not assume backpressure like `Flow.Subscription`.

When bridging a stage with a stream, you need an operator or bridge with an explicit contract for cancellation, demand, and errors. You cannot apply the rules of the two mechanisms as if they were identical.

## 5. Advanced Interventions and Invariants to Preserve

### Offloading telemetry to another worker

If an aspect sends measurement records into its own queue, that queue is also a finite resource. Set a `capacity`, wait limit, and overflow policy: drop **telemetry records** while counting dropped records, sample, or fall back to aggregated counters. Never silently drop **business events** just because the metrics channel is overloaded. If every log must be durably stored, log-storage cost must be factored explicitly into throughput and backpressure design.

### Changing order, scheduling, and rate

An advice that switches threads or queues events onto an executor can alter ordering, create overlapping callbacks, delay cancellation, and increase `in-flight` events. If inserting an asynchronous boundary is unavoidable, you must design a bounded coordinator, propagate demand backward, stop receiving on cancellation, handle executor errors, and preserve ordering per the API's guarantees. This is a **protocol transformation** and must be tested like a real stream-processing component.

### Filter, retry, fan-out, batching

- **Filter:** dropping an element may still have consumed an upstream demand slot. To properly fulfill downstream demand, the operator may need to request replenishment safely; logging advice should not implement this logic ad hoc.
- **Retry:** resubscribing or re-running the source can cause side effects a second time. Do not retry inside advice without verifying idempotency, retry limits, cancellation handling, and demand accounting.
- **Fan-out:** multiple consumers at different speeds require policies for sharing, queuing, and handling slow consumers; you cannot copy a single `Subscription` to every consumer and sum demand arbitrarily.
- **Batching:** grouping `k` items into one batch changes the unit of demand; you must publish the new contract and recalculate demand conversion between both sides.

### Context, security, and lifecycle

Trace IDs or authorization info often reside in the initial call's context. Across async boundaries, `ThreadLocal` can be lost or mixed between tasks sharing threads. Use explicit context propagation or properly managed scopes; always close/restore scopes inside the right callbacks to avoid leaks. Do not assume advice placed on one method will automatically re-run on internal callbacks.

For errors and cancellation, separately record at least: `completed`, `failed`, `cancelled`. A source may terminate early when data runs out, a callback may arrive right around cancellation due to an already-in-flight race, and not every post-cancel callback can be recalled instantaneously. Measurements should respect actual state and not fabricate a second terminal signal.

## 6. Practical Workflow: Designing an Event-Stream Aspect

1. **Identify the attachment point:** does the advice attach to publisher creation, `subscribe`, `Subscription`, individual callbacks, or a processing operator? Diagram the producer, consumer, and any queues clearly.
2. **Document the signal contract:** is there `request(n)`, who owns `cancel`, are there buffers, what are ordering and terminal rules, single vs. multiple subscribers, `hot` vs. `cold` emission on subscription?
3. **Define what is observed:** subscription count, demand, delivered items, callback processing time, errors, cancellations, or queue depth. Do not infer produced item count solely from observed callbacks.
4. **Keep a single control path:** forward `request(n)`/`cancel` intact; do not call `subscribe` to probe or inflate demand just to log.
5. **Keep advice lightweight and bounded:** collect short measurements, handle telemetry exceptions, and define overflow policies for any auxiliary buffers.
6. **Test both protocol and load:** fast source, slow consumer, mid-stream cancellation, invalid requests, errors on both sides, immediate completion, thread races, and resubscription.

### Practical Testing Checklist

| Scenario | Expected observation |
| --- | --- |
| `request` not yet called | No `onNext` delivered for a demand-compliant publisher |
| `request(1)`, source has data | At most one `onNext` before new demand arrives |
| `request(2)` then `request(3)` | Total permission is five elements, not doubled by advice |
| `cancel` invoked | Cancellation reaches upstream properly; no unintended extra requests |
| Source emits `onError` | Downstream receives the terminal error signal exactly once |
| Source emits `onComplete` | Downstream receives completion exactly once, no further `onNext` |
| Slow or failing logging/metrics | Bounded policy holds, business path preserves chosen contract |
| Subscriber slower than source for minutes | Buffers and memory do not grow unboundedly due to instrumentation |
| Multiple subscriptions | Number of source executions matches source semantics; aspect does not self-subscribe |
| Races / scheduler switches detected | No concurrent callbacks violating protocol or unexpected reordering |

In automated tests, subscribers manually controlling demand are more useful than measuring wall-clock runtime alone. For high-load systems, monitor producer/consumer rates, buffer depth and utilization, time from `request` to `onNext`, processing latency, `cancel` count, and dropped telemetry count; combining these metrics separates bottlenecks at the source, consumer, or the advice itself.

## 7. Common Misconceptions to Avoid

**"Using async means you automatically have backpressure."** False: many asynchronous APIs only return a result later; they provide no demand mechanism. Even when downstream requests one item at a time, a buffered publisher can still accept multiple items upfront from the producer.

**"Advice that only logs has no business impact."** False: synchronous logging can block threads, unbounded records can consume memory, and an exception raised in instrumentation can alter the error path. Advice transparency depends on both resources and semantics.

**"Measuring method return time measures stream processing time."** False: the call can return a publisher object very quickly before any subscriber exists. Measurement start and end points must be explicitly specified.

**"Just call `request(Long.MAX_VALUE)` so you don't miss events."** False: that action removes the consumer's demand cap and can let the producer overwhelm downstream processing capacity.

**"Wrapping a subscriber is always safe."** Only safe when the wrapper faithfully forwards signals, demand, cancellation, errors, ordering, and resource boundaries. Once a wrapper filters, caches, retries, fans out, or switches threads, it has become a stream-processing component requiring its own contract and tests.

## 8. Conclusion

In AOP, asynchronous boundaries separate **method call time** from **signal emission lifecycle**. For streams with backpressure, an observing aspect must stand alongside the protocol: track `subscribe`/`onNext`/terminal events, delegate `request(n)` and `cancel()` intact, and avoid generating unbounded demand or queues. Any event transformation, scheduling, buffering, or retry must be designed as a demand-controlled operator. That way, cross-cutting concerns observe the system without breaking the stream's self-regulation.