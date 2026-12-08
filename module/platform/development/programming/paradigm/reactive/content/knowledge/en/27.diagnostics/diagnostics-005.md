# Diagnostics

## Observing Discarded Elements and Undeliverable Errors

A reactive pipeline does not always deliver every value emitted by a source down to the subscriber. An operator may actively drop elements based on a condition, discard elements sitting in a queue when downstream no longer needs them, or drop data when applying a backpressure policy. Furthermore, a source may emit a signal too late after the subscription has already been cancelled or the chain has already terminated. When that happens, the signal no longer has a valid path to reach the subscriber.

In Project Reactor, three situations should be distinguished:

- **Discard:** an operator drops an element according to its operational semantics, such as an element failing a filter predicate or elements remaining in a queue when a branch is cancelled.
- **Drop:** a signal arrives that cannot be accepted or forwarded, usually because the subscription was already cancelled/terminated or because an explicit data-dropping policy was chosen.
- **Undeliverable error:** an error arrives after downstream has already received a terminal signal or cancelled, so a valid `onError` signal can no longer be delivered.

The corresponding observation mechanisms are **doOnDiscard** for operators with discard support, dedicated callbacks on intentional drop operators, and the global hooks **Hooks.onNextDropped** and **Hooks.onErrorDropped** for signals dropped at the Reactor level. Choosing the right mechanism helps detect data loss, release resources, and record errors without disrupting the main error flow.

### 1. Distinguishing Discard, Drop, and Normal Errors

Reactive Streams allows a Publisher to emit `onNext`, `onError`, or `onComplete` signals under contract. After `onError` or `onComplete`, no further valid signals may be emitted to that subscriber. The subscriber can also send cancellation to request stopping consumption.

Common cases:

| Situation | What happens | Suitable observation mechanism |
| --- | --- | --- |
| Filter excludes an element failing the condition | The operator actively discards the element | `doOnDiscard` if the operator supports it |
| An operator cancels a branch and clears queued elements | Those elements are no longer forwarded | `doOnDiscard` if the operator supports it |
| Source emits `onNext` after cancellation or chain termination | The signal arrives too late and cannot be forwarded downstream | `Hooks.onNextDropped` |
| Source emits `onError` after a terminal signal or cancellation | The error cannot be delivered to the subscriber | `Hooks.onErrorDropped` |
| Publisher emits an error while the chain is still active | The error follows the normal `onError` channel | `onErrorResume`, `doOnError`, `retryWhen` |
| Application actively drops elements when downstream lacks demand | The backpressure policy drops elements | `onBackpressureDrop` callback or appropriate hook |

The key point is that discard is usually part of an operator's internal semantics. Drop is a signal that cannot be accepted or a policy-based decision to shed data. A normal error can still be recovered or observed with error-handling operators; a dropped error can no longer travel along the main error channel.

### 2. Observing Discarded Elements with doOnDiscard

**doOnDiscard(Class, Consumer)** registers a callback in the Reactor Context so operators with discard support invoke it when they discard elements. For example, `filter` drops values failing its predicate:

~~~java
import java.util.ArrayList;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

List<Integer> discarded = new ArrayList<>();

Flux<Integer> accepted =
    Flux.range(1, 5)
        .filter(value -> value % 2 == 0)
        .doOnDiscard(Integer.class, discarded::add);

StepVerifier.create(accepted)
    .expectNext(2, 4)
    .verifyComplete();

assertEquals(List.of(1, 3, 5), discarded);
~~~

The subscriber only receives 2 and 4. Values 1, 3, and 5 are discarded by `filter`; the `doOnDiscard` callback records them. In a pipeline, place `doOnDiscard` downstream of the operators you want to observe so the subscriber's Context propagates back to the upstream operators.

**doOnDiscard** only works with operators that implement discard support. It is not a universal listener catching every lost value anywhere. When using custom operators or third-party libraries, check that operator's discard contract before relying on the callback.

### 3. Why the Position of doOnDiscard Matters

Reactor propagates Context from the subscriber upstream when the subscription is established. **doOnDiscard** adds a callback to the Context; upstream operators that support discard read this callback when they need to drop an element.

~~~text
Assembly:
source -> filter -> doOnDiscard -> subscriber

Context on subscribe:
subscriber -> doOnDiscard -> filter -> source

Elements:
source -> filter -> subscriber
             |
             +-- fails condition
                    |
                    v
              doOnDiscard callback
~~~

Thus, the following places the callback in the right position:

~~~java
Flux<DataRecord> records =
    source
        .filter(this::isUseful)
        .doOnDiscard(DataRecord.class, this::releaseRecord);
~~~

If `doOnDiscard` is placed before `filter`, the callback is not present in the Context that `filter` receives along the subscribe path and may fail to observe elements discarded by `filter`. When a pipeline has multiple discarding operators, place the callback downstream of the operators to monitor, or near the final consumption point to cover supporting upstream operators.

### 4. Releasing Resources of Discarded Elements

Some elements are not plain Java objects. They may hold off-heap resources, reference-counted buffers, handles, or resources requiring explicit release. If an operator discards them without application cleanup, resources can leak.

Example when working with Netty `ByteBuf`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.util.ReferenceCountUtil;
import reactor.core.publisher.Flux;

Flux<ByteBuf> usefulBuffers =
    inboundBuffers
        .filter(this::isValid)
        .doOnDiscard(
            ByteBuf.class,
            buffer -> ReferenceCountUtil.release(buffer)
        );
~~~

If `filter` rejects a buffer, the callback decrements the reference count so the resource can be reclaimed when no owner remains. Specific release mechanics depend on the resource type; for Spring `DataBuffer`, you can use Spring's corresponding release utility.

Only release resources when the pipeline actually owns that responsibility. If another component still holds a valid reference, releasing early can cause use-after-release errors. Cleanup callbacks should be short, safe to run on the signal-emitting thread, and never throw exceptions.

### 5. Discard on Branch Cancellation or Clearing Queued Elements

Discard does not occur only in `filter`. Some operators buffer elements in queues to coordinate concurrency or prefetching. When downstream cancels or a branch no longer needs data, queued elements can be discarded.

Example of a pipeline that only needs the first result:

~~~java
Flux<Result> firstResult =
    source
        .take(1)
        .doOnDiscard(
            Result.class,
            result -> metrics.incrementDiscardedResults()
        );
~~~

With prefetching sources and operators, additional elements may have been requested before `take` cancels upstream. Operators with discard support may invoke the callback for elements cleared from their queues. The actual number of elements depends on the source, scheduling, and prefetch configuration; do not assume every element after the first was created or passed through the callback.

This is why you should test cleanup using the actual source and operator types used by the application, rather than relying only on the final number of elements received by the subscriber.

### 6. Drop Policies Under Backpressure

When a source emits faster than downstream can consume, the application must choose an appropriate throttling policy. Some options:

- **onBackpressureDrop:** drops elements when downstream has no demand; accepts a callback to record dropped elements.
- **onBackpressureLatest:** retains the latest value, replacing older waiting values.
- **onBackpressureBuffer:** stores elements in a queue; requires bounding capacity and defining overflow behavior.
- **onBackpressureError:** emits an error when an element cannot be delivered due to lack of demand.

Example choosing to drop elements and count drops:

~~~java
import reactor.core.publisher.Flux;

Flux<MetricSample> samples =
    metricSource.samples()
        .onBackpressureDrop(sample ->
            metrics.incrementDroppedSamples()
        );
~~~

This policy works well when stale data loses value, such as a dashboard needing only the most recent status update. It is unsuitable for business events requiring complete processing, such as payment commands or inventory changes.

The `onBackpressureDrop` callback is the direct place to observe elements dropped by this operator. Do not assume `doOnDiscard` replaces the drop policy's callback. Use the hook specified by the operator's documentation for the specific behavior.

### 7. Distinguishing onBackpressureDrop from doOnDiscard

These mechanisms serve different purposes:

| Mechanism | What is observed | Scope |
| --- | --- | --- |
| `doOnDiscard` | Elements dropped during execution by operators with discard support | Local per subscription via Context |
| `onBackpressureDrop(callback)` | Elements dropped by the backpressure drop policy due to lack of demand | At the specific drop operator |
| `Hooks.onNextDropped` | `onNext` signals that cannot be forwarded in dropped-signal situations | Global in the Reactor runtime |

Do not lump every case into a single "dropped" counter if you need accurate diagnostics. A filter rejecting invalid elements is business behavior; a backpressure drop is a load-shedding policy; a late `onNext` after cancellation can be a source lifecycle bug. The three causes should be recorded separately.

### 8. Observing Dropped onNext with Hooks.onNextDropped

When a source emits `onNext` after the subscriber has cancelled or the chain has terminated, Reactor cannot forward that element downstream. The global hook **Hooks.onNextDropped** lets you record dropped signals:

~~~java
import reactor.core.publisher.Hooks;

Hooks.onNextDropped(value ->
    logger.warn("Reactive onNext signal was dropped: {}", value)
);
~~~

This hook has global scope across the Reactor runtime. Register it once during application startup, use an appropriate logger or metric, and avoid logging entire payloads if data may contain sensitive information.

A global hook is a diagnostic tool. It does not resend the element, restore the subscription, or revive downstream. If you must guarantee no lost events, fix it at the source: honor cancellation, control callback lifecycles, or use a broker/storage capable of replay.

### 9. Observing Undeliverable Errors with Hooks.onErrorDropped

A Publisher may send only one terminal signal per subscription. If the source sends `onError` after already sending `onComplete`, after already sending another `onError`, or after cancellation, the late error cannot be delivered to the subscriber as a second primary error.

The global hook **Hooks.onErrorDropped** lets you record those errors:

~~~java
import reactor.core.publisher.Hooks;

Hooks.onErrorDropped(error ->
    logger.error("Reactive error signal could not be propagated", error)
);
~~~

Dropped errors differ from normal errors:

~~~text
Normal error:
source -> onError -> error-handling operator -> subscriber

Undeliverable error:
source -> onError
          |
          +-- subscription already terminated or cancelled
                    |
                    v
             Hooks.onErrorDropped
~~~

**doOnError** only observes errors currently traveling along the pipeline's `onError` channel. **onErrorResume** can recover an error only while it still reaches the operator. If an error was dropped because the subscription no longer accepts signals, you cannot expect a downstream `onErrorResume` to handle it.

### 10. Finding the Root Cause of Dropped Errors

A dropped error is often a secondary symptom showing that a source or callback emitted an error outside the lifecycle accepted by downstream. Possible causes include:

- An asynchronous callback from an external library fires after the request timed out or was cancelled.
- A source manages its own thread and keeps reporting errors after the subscriber has finished.
- An adapter emits multiple terminal signals due to improper state management.
- Cleanup or a secondary callback throws an error after the primary error already terminated the pipeline.
- A race condition causes cancellation and an error callback to happen almost simultaneously.

Do not simply disable the hook to make logs disappear. Trace back to the emitter, check registration/cancellation lifecycles, ensure callbacks emit at most one terminal signal, and decide whether secondary errors should be handled inside the adapter.

### 11. Combining Local Observation and Global Hooks

An observability strategy can use all three layers:

1. **doOnDiscard** to clean up and count elements discarded by supporting operators within a pipeline.
2. **onBackpressureDrop** callbacks to measure elements dropped due to a chosen load policy.
3. **Hooks.onNextDropped** and **Hooks.onErrorDropped** to detect late or undeliverable signals at runtime scope.

Example combining local discard observation with normal error handling:

~~~java
Flux<DecodedEvent> events =
    decoder.decode(rawEvents)
        .filter(this::isSupported)
        .doOnDiscard(
            DecodedEvent.class,
            event -> metrics.incrementDiscardedEvents()
        )
        .doOnError(error ->
            logger.error("Event pipeline failed", error)
        )
        .onErrorResume(
            RecoverableDecodeException.class,
            error -> Flux.empty()
        );
~~~

Here, unsupported elements are discarded and counted separately; errors flowing along the `onError` channel are logged and recovered only if they belong to a type that business rules allow skipping. Errors dropped after cancellation remain the responsibility of the global hook.

Do not use `onErrorResume` to silently swallow every error. If an error indicates corrupted data, a contract violation, or a system failure, preserve the information and let the error be observed at the appropriate layer.

### 12. Testing doOnDiscard

You can test discard callbacks with a deterministic source and `filter` operator:

~~~java
import java.util.ArrayList;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

List<Integer> discarded = new ArrayList<>();

StepVerifier.create(
        Flux.range(1, 6)
            .filter(value -> value % 2 == 0)
            .doOnDiscard(Integer.class, discarded::add)
    )
    .expectNext(2, 4, 6)
    .verifyComplete();

assertEquals(List.of(1, 3, 5), discarded);
~~~

This test verifies both the data received downstream and the elements excluded by `filter`. When using asynchronous sources or prefetching operators, design dedicated tests for cancellation and queue cleanup; do not infer discard counts solely from how many elements did not appear downstream.

### 13. Testing Backpressure Drop Policies

With a push source capable of emitting independently of demand, test the drop policy and the operator's own callback. The following example shows the assembly; real tests should control emission timing with a suitable test source to avoid thread-race flakiness:

~~~java
import reactor.core.publisher.Flux;

Flux<Reading> readings =
    externalPushSource.readings()
        .onBackpressureDrop(
            reading -> testMetrics.recordDrop(reading)
        );
~~~

For deterministic testing, use `TestPublisher` or a fake source capable of step-by-step emission. Verify which elements are emitted when demand exists, which elements are recorded by the callback when demand is zero, and which terminal signal the subscriber receives when the source completes.

Do not use a compliant source that only emits on demand to conclude that the drop policy was triggered. If the source pauses whenever demand is zero, there will be no excess elements for the operator to drop.

### 14. Testing Global Dropped Hooks

Global hooks affect the entire Reactor runtime within the process. Therefore, tests must isolate hook registration and always restore the hook state they own:

~~~java
import java.util.ArrayList;
import java.util.List;

import reactor.core.publisher.Hooks;

List<Object> droppedValues = new ArrayList<>();
List<Throwable> droppedErrors = new ArrayList<>();

try {
    Hooks.onNextDropped(droppedValues::add);
    Hooks.onErrorDropped(droppedErrors::add);

    // Run a test adapter/source designed to emit late signals.
    // Verify the hooks receive the exact undeliverable signals.
} finally {
    Hooks.resetOnNextDropped();
    Hooks.resetOnErrorDropped();
}
~~~

This snippet is a hook-testing skeleton; to deterministically generate dropped signals, you need a test source that simulates emitting signals after cancellation or a terminal signal. Do not manufacture random races with `sleep` and expect hooks to always fire.

Because hooks are global, avoid running tests that mutate the same hook in parallel. In applications where multiple libraries register hooks, resetting globally can affect another component's configuration; only reset in isolated test environments or restore the exact configuration the test replaced.

### 15. Observation Callbacks Must Be Safe

Discard callbacks and dropped hooks typically run on the thread processing signals. If a callback performs blocking I/O, slow synchronous logging, or calls another service, it can slow down the pipeline and add pressure to the event loop.

Keep callbacks short:

- Increment a counter or record a lightweight observation event.
- Do not block to send logs or make network API calls.
- Do not throw exceptions from cleanup callbacks.
- Avoid logging full payloads if they contain personal data or secrets.
- Do not release the same resource across multiple different callbacks.

If heavy observability processing is required, push a small record to an appropriate telemetry system through a bounded mechanism. Do not spawn an unmanaged secondary reactive pipeline for every dropped element; that can turn an overload incident into a new source of overload.

### 16. Choosing a Mechanism by Purpose

| Purpose | Mechanism |
| --- | --- |
| Record elements excluded by `filter` or discard-supporting operators | **doOnDiscard** placed downstream of the operator |
| Release discarded `ByteBuf`/`DataBuffer` instances | **doOnDiscard** with the corresponding cleanup |
| Measure elements dropped because downstream lacked demand | **onBackpressureDrop** callback |
| Keep the latest value and discard older ones | **onBackpressureLatest** |
| Detect `onNext` arriving after cancellation/terminal signals | **Hooks.onNextDropped** |
| Detect undeliverable `onError` signals | **Hooks.onErrorDropped** |
| Handle errors still traveling through the pipeline | **onErrorResume**, **retryWhen**, **doOnError** |

Before adding a hook, clarify the question to answer: was the element excluded by business logic, lost due to overload, or late after the subscription lifecycle ended? A single "dropped" number can hide very different root causes.

### 17. Diagnostic Workflow

When elements or errors do not reach the subscriber as expected, check in order:

1. Does the source emit proper signals and adhere to the Reactive Streams contract?
2. Which operators might discard elements by condition, prefetch, or cancellation?
3. Is any backpressure drop/latest/buffer policy actively shedding data?
4. Was the subscription cancelled or had it already received a terminal signal before the signal arrived?
5. Can **doOnDiscard** be placed downstream of discard-supporting operators to verify?
6. Are dedicated drop-operator callbacks or global dropped hooks needed?
7. Are resources of discarded elements released exactly once?
8. Do observation callbacks block, throw errors, or generate extra load?
9. Can the behavior be reproduced with `StepVerifier`/`TestPublisher` without relying on random timing?

In the `REACTIVE_PROGRAMMING` module, observing discard and dropped signals illuminates what happens outside the normal data flow. **doOnDiscard** handles elements excluded by supporting operators; backpressure callbacks record intentional shedding policies; **Hooks.onNextDropped** and **Hooks.onErrorDropped** detect signals that cannot be forwarded. Properly distinguishing these cases helps protect resources, uncover source lifecycle bugs, and measure data loss by its actual cause.
