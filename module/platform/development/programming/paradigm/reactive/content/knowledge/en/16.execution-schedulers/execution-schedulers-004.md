# `publishOn` or `observeOn`: Shifting Where Downstream Signals Are Processed

In a reactive pipeline, the data source and processing steps do not necessarily run on the same execution thread. Sometimes we want to read data on the current thread, yet move subsequent processing steps to a different scheduler to isolate CPU computations, avoid blocking the event loop, or separate work from the event-emitting thread. Reactor provides `publishOn` for this purpose; RxJava has a semantically corresponding operator named `observeOn`.

The core point of both operators is creating an execution boundary: signals crossing the boundary are scheduled to be processed downstream on the chosen scheduler. Operators preceding the boundary still run on the upstream execution thread. Therefore, the placement of `publishOn` or `observeOn` determines exactly which part of the pipeline has its execution location shifted.

This topic belongs to the **Execution Schedulers** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also covers practicing Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When shifting where signals are processed, it is necessary to understand scheduler boundaries, queues, and demand to avoid introducing unexpected latency or memory pressure.

## Execution boundary sits at the operator's position

In Reactor, `publishOn(scheduler)` requests that downstream signals from the operator's position onward be processed via the chosen scheduler. It does not retroactively move upstream operators onto that scheduler.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 3)
    .map(value -> {
        logThread("before publishOn", value);
        return value * 10;
    })
    .publishOn(Schedulers.parallel())
    .map(value -> {
        logThread("after publishOn", value);
        return value + 1;
    })
    .subscribe(value -> logThread("subscriber", value));
```

In this example:

- `Flux.range` and the first `map` emit signals on the execution thread of the synchronous source, typically the thread calling `subscribe`.
- `publishOn` shifts processing of subsequent signals onto a worker of `Schedulers.parallel()`.
- The second `map` and the final consumer receive signals downstream of that boundary.

The pipeline can be visualized as follows:

```text
Source / upstream thread                   Downstream scheduler
─────────────────────────                  ─────────────────────
Flux.range
    │
    ▼
map before publishOn
    │
    ▼
publishOn(parallel) ─────── queue signals ───────► scheduler worker
                                                   │
                                                   ▼
                                            map after publishOn
                                                   │
                                                   ▼
                                               subscribe
```

This boundary does not mean each element spawns a new thread. The scheduler manages workers and task execution; multiple elements can be processed sequentially through the same worker. Nor does `publishOn` automatically make calculations run in parallel. It shifts where downstream processing runs; to split work into multiple independent concurrent tasks, separate concurrency or parallel rails must be designed.

## How does the position of `publishOn` change behavior?

Compare two pipelines:

```java
Flux.range(1, 5)
    .publishOn(Schedulers.parallel())
    .map(this::transform)
    .filter(this::isAccepted);
```

In this pipeline, both `map` and `filter` come after `publishOn`, so they process signals via the chosen scheduler.

```java
Flux.range(1, 5)
    .map(this::transform)
    .filter(this::isAccepted)
    .publishOn(Schedulers.parallel())
    .map(this::buildResponse);
```

In the second pipeline, `transform` and `isAccepted` run before the boundary; only `buildResponse` and subsequent steps are moved to the new scheduler. If `transform` is a heavy computation, placing `publishOn` after `map` does nothing to isolate that computation.

A useful practical rule is to place `publishOn` right before the group of operations that needs a change of execution venue. This makes the boundary clearly visible to readers and avoids unnecessary repeated scheduler switches.

## Multiple `publishOn` calls create multiple boundaries

A pipeline can have multiple execution boundaries if different groups of work require different schedulers:

```java
Flux<Event> result = eventSource()
    .publishOn(Schedulers.parallel())
    .map(this::calculateDerivedValues)
    .publishOn(Schedulers.boundedElastic())
    .map(this::callLegacyBlockingLibrary)
    .publishOn(Schedulers.parallel())
    .map(this::formatResult);
```

The example illustrates three groups of work: CPU computation, calling a blocking library, and formatting results. Each `publishOn` creates a boundary shifting execution for the steps after it. In real applications, add boundaries only when there is a concrete reason; each boundary may entail queues, prefetching, and task-handoff overhead.

In particular, `boundedElastic` is more suitable than `parallel` for blocking calls, yet task limits and timeouts are still required. If the blocking library can take a long time or open connections to external services, a scheduler does not replace connection pool limits or concurrency policies for that service.

## Distinguishing `publishOn` from `subscribeOn`

The two operators are often used together but serve different roles:

| Operator | Primary effect | Question it answers |
|---|---|---|
| `subscribeOn(scheduler)` | Controls the scheduler used to start the subscription process and execute the source per source semantics | Where should the source start running? |
| `publishOn(scheduler)` | Shifts processing of downstream signals from the operator's position onward | Where should the subsequent steps run? |

Combined example:

```java
Mono.fromCallable(() -> legacyClient.loadRecord("R-42"))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::normalize)
    .publishOn(Schedulers.parallel())
    .map(this::calculateScore)
    .subscribe(this::storeResult);
```

`subscribeOn` moves the blocking call inside the `fromCallable` source to `boundedElastic`. When the source emits its result, `publishOn` moves `calculateScore` and the consumer onto `parallel`. If `publishOn` is omitted, downstream usually continues on the thread emitting from the source; if `subscribeOn` is omitted, the blocking call may run directly on the thread performing subscription.

Placing multiple `subscribeOn` calls in the same chain generally does not create downstream boundaries the way multiple `publishOn` calls do. When the goal is to switch a group of downstream operators, use `publishOn` where that group begins.

## `observeOn` in RxJava has the corresponding meaning

`observeOn` is the operator name used in RxJava. It likewise shifts observing and processing of downstream signals onto a `Scheduler` from the point where it appears in the chain. Reactor does not name this operator `observeOn`; in Reactor, use `publishOn`.

Example with RxJava 3 `Flowable`:

```java
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.schedulers.Schedulers;

Flowable.range(1, 5)
    .map(value -> transform(value))
    .observeOn(Schedulers.computation(), false, 32)
    .map(value -> calculate(value))
    .subscribe(System.out::println);
```

`map(transform)` runs before `observeOn`; `map(calculate)` and the consumer run on the `computation` scheduler. This overload illustrates two additional parameters: `delayError` controls how errors are handled when elements are still pending in the queue, and `bufferSize` sets the prefetch/buffer size for that boundary.

RxJava has both `Flowable` and `Observable`. `Flowable` supports Reactive Streams backpressure; its `observeOn` coordinates demand and buffering according to backpressure mechanics. `Observable` has no `request(n)` protocol, so `Observable`'s `observeOn` cannot use demand to throttle the source. If upstream emits faster than downstream in an `Observable` pipeline, queues can grow and cause memory pressure. Choose the source type matching your application's data-throttling capability.

## `publishOn` creates a queue boundary and coordinates backpressure

When shifting signals to another scheduler, upstream and downstream no longer execute directly on the same call stack. Reactor must coordinate signals across an asynchronous boundary. With `Flux`, `publishOn` uses an internal queue and prefetching to pull data from upstream and deliver it gradually to downstream.

```text
Upstream              publishOn queue                Downstream
   │                         │                            │
   ├──── onNext(A) ─────────►│                            │
   ├──── onNext(B) ─────────►│                            │
   ├──── onNext(C) ─────────►│──── emit A ───────────────►│ process A
   │                         │──── emit B ───────────────►│ process B
   │                         │──── emit C ───────────────►│ process C
```

`publishOn(scheduler, prefetch)` lets you specify the number of elements prefetched at the boundary. As downstream consumes data, Reactor replenishes upstream demand according to its replenishment mechanism. Thus, `publishOn` still participates in backpressure; it is not simply an unbounded queue accepting every element.

However, a larger prefetch increases the amount of data that may be temporarily held. If each element has a large payload, many subscriptions share `publishOn`, or downstream is blocked for a long time, total memory dedicated to queues can become significant. Choose prefetch based on element size, throughput, and actual latency; do not increase prefetch merely to mask a slow consumer.

Example limiting prefetch:

```java
Flux<Event> processed = eventSource()
    .publishOn(Schedulers.parallel(), 64)
    .map(this::transform);
```

Here, `64` is the prefetch configured for the `publishOn` boundary. This is neither a limit on total elements across the whole application nor a per-second rate limit. Other operators like `flatMap`, `buffer`, or source adapters may have their own queues.

For push-only sources that cannot stop upon demand, an adapter at the source boundary still needs its own buffer/overflow policy. `publishOn` cannot force an external callback library to stop emitting if the underlying API lacks flow control.

## Signal ordering is preserved within a stream

`publishOn` shifts signal processing while preserving the emission order of a subscription. If upstream emits `A`, `B`, `C`, downstream past a `publishOn` boundary observes them in that order. This does not mean computations run in parallel or finish out of order; one worker processes the stream's signals sequentially.

If multiple elements need concurrent processing, you can use `flatMap` with a concurrency limit or `parallel()`/`runOn()` for independent work. Those mechanisms have different semantics from simply switching the downstream scheduler. Under parallel processing, results may complete or be emitted in a different order than inputs depending on the operator.

## Error, completion, and cancellation signals also cross the boundary

The scheduler boundary applies not only to `onNext`. Terminal signals such as `onError` and `onComplete` are also delivered downstream on the execution thread of `publishOn` or `observeOn`. This means error-handling callbacks and completion callbacks can run on the downstream scheduler.

In Reactor, the `publishOn(scheduler, delayError, prefetch)` overload allows choosing whether to delay error emission until queued elements have been processed. With the default behavior, an error may be fast-tracked downstream rather than waiting to drain the queue. If business logic requires processing elements already queued before an error, check and select the appropriate `delayError` policy; do not assume all pending elements are always emitted before a terminal error.

When a Subscriber cancels the subscription, Reactor propagates cancellation upstream and cleans up associated queues per the operator's lifecycle. However, a task already started or a side effect already executed is not automatically rolled back. If downstream work has side effects, idempotency or separate compensation mechanisms must be designed.

## Choosing a scheduler for the downstream segment

`publishOn` and `observeOn` only shift where work runs; the chosen scheduler still needs to fit the workload type:

| Downstream workload type | Usually suitable scheduler | Reason |
|---|---|---|
| Short, non-blocking CPU-bound computation | `Schedulers.parallel()` in Reactor; `Schedulers.computation()` in RxJava | Uses a pool matched to CPU capacity |
| Calling blocking libraries or legacy I/O | `Schedulers.boundedElastic()` in Reactor; appropriate I/O scheduler in RxJava | Isolates blocked threads from CPU/event-loop pools |
| Sequential processing needing single-lane isolation | `Schedulers.single()` or a dedicated single-thread scheduler | Provides a sequential worker for the group of operations |
| Work with an application-managed executor | Scheduler wrapping the executor or custom-created scheduler | Integrates with existing resource limits and lifecycle |

Do not use `Schedulers.parallel()` for long-running blocking calls because CPU workers can be occupied. Nor should you habitually move every operator onto `boundedElastic()`; a bounded pool still has queues and resource limits. Shift only the group of operations that needs it and set timeouts/concurrency limits on external calls.

## Avoiding common mistakes

**Placing `publishOn` after work that needs isolation.** Operators before the boundary still run upstream. Place it before the group of steps whose execution venue needs changing.

**Confusing `publishOn` with `subscribeOn`.** `publishOn` shifts downstream processing; `subscribeOn` controls where subscription starts and source execution per source semantics.

**Assuming every `publishOn` creates a new thread.** Schedulers manage workers and resources; multiple subscriptions or tasks may share a scheduler. Do not manually spawn threads per element.

**Assuming switching schedulers makes work run in parallel.** A `publishOn` boundary still processes signals sequentially for a subscription. Concurrency requires appropriate operators and work-splitting models.

**Adding many boundaries without measuring.** Each boundary can create queues, prefetching, and scheduling overhead. Use the minimum number of boundaries that satisfy execution requirements.

**Using large prefetch to hide a slow consumer.** Large buffers can increase latency and memory usage. Measure throughput, queues, and processing times before tuning.

**Blocking downstream workers.** `publishOn` does not turn blocking calls into non-blocking ones. Use an appropriate scheduler and limit active tasks.

**Using `observeOn` as if it were a Reactor API.** `observeOn` is the common name in RxJava; Reactor uses `publishOn`. Choose the right API for your project's library.

## Testing boundaries with `StepVerifier`

`StepVerifier` helps verify data and terminal signals after switching schedulers. You can use a dedicated scheduler to observe the downstream processing thread:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PublishOnTest {
    @Test
    void downstreamSignalsUseSelectedScheduler() {
        Scheduler downstream = Schedulers.newSingle("downstream-test");
        List<String> threadNames = new CopyOnWriteArrayList<>();

        try {
            Flux<Integer> result = Flux.range(1, 3)
                .publishOn(downstream)
                .doOnNext(value ->
                    threadNames.add(Thread.currentThread().getName())
                );

            StepVerifier.create(result)
                .expectNext(1, 2, 3)
                .verifyComplete();

            assertTrue(threadNames.stream()
                .allMatch(name -> name.startsWith("downstream-test")));
        } finally {
            downstream.dispose();
        }
    }
}
```

The test verifies that `doOnNext` callbacks after `publishOn` run on the dedicated scheduler. `CopyOnWriteArrayList` safely collects thread names if the test is expanded. The dedicated scheduler is disposed in `finally` so no threads linger after the test ends.

Beyond threads, verify other critical aspects:

- Are downstream data and ordering preserved?
- Are errors propagated downstream according to the chosen `delayError` policy?
- Does cancelling the subscription stop further data reception?
- Is prefetch appropriate for element rate and size?
- Is blocking work actually moved off the source/event-loop thread?

You should not use `Thread.sleep` to prove a scheduler switched threads. Use `StepVerifier`, latches, or deterministic test tools to synchronize results; thread names can be recorded at boundaries for diagnostics.

## Observing in a running application

When you need to confirm where processing occurs, place logs or metrics on both sides of the boundary:

```java
Flux<Event> result = eventSource()
    .doOnNext(event -> logThread("source", event.id()))
    .publishOn(Schedulers.parallel(), 128)
    .doOnNext(event -> logThread("downstream", event.id()))
    .map(this::transform);
```

Recording thread name, event ID, receipt time, and completion time helps distinguish latency caused by the source, scheduler queue, or downstream computation. In high-load environments, use metrics for throughput, latency, queues, and pending tasks rather than logging every element.

If downstream consistently processes slower than upstream, switching schedulers may only relocate where the backlog forms. Review prefetch, concurrency, buffer limits, and drop/retention policies according to business needs. Where all data must be retained, durable storage or source throttling may be needed instead of growing heap queues.

## Self-check

1. In Reactor, which operators does `publishOn` affect when placed between two `map` calls?
2. Why does `publishOn` not move operators placed before it onto the new scheduler?
3. Which library commonly uses `observeOn` and what is the corresponding API in Reactor?
4. How does `publishOn` differ from `subscribeOn`?
5. Why does `publishOn` create an asynchronous boundary and potentially introduce queues/prefetching?
6. If downstream processes slower than upstream, what can happen to queues and latency?
7. Why does switching schedulers not automatically make elements run in parallel?
8. When should you use `parallel`, `boundedElastic`, or a single-thread scheduler for the downstream segment?

When you place `publishOn` or `observeOn` at the right position, you can shift subsequent processing to an appropriate scheduler, keep clear boundaries between source and consumer, and control queues, demand, and resource lifecycles in a reactive pipeline.
