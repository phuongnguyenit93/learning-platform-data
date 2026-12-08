# Placing Multiple Scheduler Boundaries and Context-Switching Overhead

In a Reactor pipeline, switching to another scheduler can help separate blocking work from the event loop, move CPU computations to an appropriate thread pool, or funnel state updates onto a dedicated execution lane. However, every scheduling boundary also creates extra coordination work. If `publishOn` is placed repeatedly without a clear reason, the pipeline can spend time pushing signals through queues, scheduling tasks, and switching between threads without increasing processing capacity.

This lesson belongs to the **Execution Schedulers** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is the placement of multiple scheduler boundaries, the difference between `publishOn` and `subscribeOn`, and the practical cost of context switching.

After this lesson, you can:

- Predict which part of a pipeline runs on which scheduler when multiple `publishOn` calls are present.
- Explain why `subscribeOn` does not create thread-switching boundaries for individual downstream operators.
- Identify redundant scheduling boundaries and their impact on latency, throughput, and memory.
- Distinguish Reactor task handoffs between workers from operating-system-level context switches.
- Place scheduler boundaries around blocking work, CPU-bound work, and operations requiring ordering.
- Verify execution threads and pipeline behavior without relying on assumptions about thread names.

## 1. What is a scheduler boundary?

A scheduler determines where a piece of reactive work is executed. In Reactor, the two operators commonly used to control schedulers are:

- `subscribeOn(scheduler)`: schedules the subscription process and upstream requests on the chosen scheduler. It primarily determines where the source is subscribed.
- `publishOn(scheduler)`: creates an execution boundary for signals flowing downstream after the operator. Subsequent downstream operators run on a worker of that scheduler until another boundary changes the execution venue.

Example:

```java
Flux<Integer> values = Flux.range(1, 3)
    .map(value -> decode(value))
    .publishOn(Schedulers.parallel())
    .map(value -> calculate(value))
    .publishOn(Schedulers.single())
    .map(value -> updateViewModel(value));
```

There are two `publishOn` boundaries:

1. Before `calculate`: downstream signals are shifted onto a worker of `Schedulers.parallel()`.
2. Before `updateViewModel`: signals are shifted onto a worker of `Schedulers.single()`.

`decode` sits before the first boundary and thus runs on the thread emitting upstream signals. `calculate` runs after the first boundary. `updateViewModel` runs after the second boundary.

A scheduler boundary does not necessarily mean the thread name always changes. A scheduler may assign a worker backed by the same underlying thread, or a new worker might execute on a previously used thread. What is guaranteed is that downstream execution is scheduled through the selected scheduler, not that every signal inevitably transitions to a different OS thread.

## 2. Multiple `publishOn` calls: each position affects its downstream

Each `publishOn` takes effect from its position onward. Therefore, when there are multiple switching points, read the pipeline from top to bottom and identify the execution region between every two boundaries.

```java
Flux<Result> results = source
    .map(this::parse)                              // Region A
    .publishOn(Schedulers.parallel())              // Boundary 1
    .map(this::calculate)                          // Region B
    .filter(this::isRelevant)
    .publishOn(Schedulers.boundedElastic())         // Boundary 2
    .map(this::callBlockingLegacyService)           // Region C
    .publishOn(Schedulers.single())                 // Boundary 3
    .doOnNext(this::updateLocalProjection);         // Region D
```

| Region | Operators | Execution scheduler |
|---|---|---|
| A | `parse` | Signal-emitting thread from `source` or a scheduler configured upstream. |
| B | `calculate`, `isRelevant` | Worker of `Schedulers.parallel()`. |
| C | `callBlockingLegacyService` | Worker of `Schedulers.boundedElastic()`. |
| D | `updateLocalProjection` | Worker of `Schedulers.single()`. |

Synchronous operators situated between two boundaries typically share the signal-processing worker of that region. There is no need to put a `publishOn` before every `map` or `filter`. Only add a boundary when there is a reason to change the execution context, such as moving from CPU processing to a blocking API or to a region requiring serialization.

### Potentially useful boundaries

- Before a blocking segment so as not to block the event loop.
- Before a group of CPU-bound calculations that need to run on a CPU-oriented scheduler.
- Before a state-updating segment that needs to run sequentially on a single worker.
- After a source with its own callback thread to bring subsequent signals back onto an application-controlled execution context.

### Usually unnecessary boundaries

- Between two lightweight synchronous operators merely to "separate" individual steps.
- Repeating the same `publishOn` between `map` steps with no requirement to change execution context.
- Bouncing back and forth between multiple schedulers for trivial transformations, causing scheduling overhead to exceed actual work.

## 3. `subscribeOn` does not partition individual processing segments

`subscribeOn` schedules source subscription and upstream requests. Its position in the chain does not have downstream partitioning semantics like `publishOn`.

```java
Flux<Integer> values = Flux.range(1, 3)
    .doOnNext(value -> logThread("source", value))
    .subscribeOn(Schedulers.single())
    .map(value -> logAndReturn("map-1", value))
    .subscribeOn(Schedulers.boundedElastic())
    .map(value -> logAndReturn("map-2", value));
```

In this example, multiple `subscribeOn` calls may add extra scheduling steps during subscription/request. The `subscribeOn` closest to the source determines the scheduler on which the source is subscribed. However, they do not create separate `onNext` boundaries so that `map-1` runs on `single` while `map-2` runs on `boundedElastic`. When the source emits synchronously, signals usually proceed on the source's emitting thread up to the first `publishOn`.

If the goal is to move a blocking source onto `boundedElastic`, a single `subscribeOn` near the source is usually sufficient:

```java
Mono<LegacyRecord> record = Mono.fromCallable(
        () -> legacyClient.fetchRecord(recordId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::transform);
```

`fromCallable` defers invoking `fetchRecord` until subscribe. `subscribeOn` shifts that blocking operation onto `boundedElastic`. When the result is emitted, `publishOn` moves `transform` processing onto `parallel`.

Do not add multiple `subscribeOn` calls trying to control individual `map` segments. If you need to change the thread processing signals at a specific point, use `publishOn` at that point.

## 4. The cost of a scheduler boundary

A `publishOn` boundary can introduce several types of overhead:

1. **Enqueuing signals:** upstream signals must be handed off to the downstream worker. Depending on the operator and configuration, Reactor uses queues/prefetching to buffer elements.
2. **Task scheduling:** the worker must be woken up or receive a task to continue processing. Submitting and dispatching tasks has overhead even when the backing thread already exists.
3. **Cross-thread synchronization:** the handoff mechanism must guarantee visibility and coordinate access to queues, state, and demand.
4. **Cache and locality costs:** when processing moves to another thread, hot data in the CPU cache may no longer be favorable.
5. **OS-level context switch:** if the currently running thread is swapped out for another thread, the operating system must save and restore execution state. This cost can occur, though not every scheduler boundary causes an OS context switch.

The final point must be understood accurately: a Reactor scheduling handoff and an OS context switch are not the same concept. `publishOn` creates a work-handoff point in the pipeline. If the worker continues on an idle thread or the same backing thread, there may be no OS thread switch at that boundary. Even so, queueing and scheduling still carry overhead.

For a tiny computation like adding two numbers, scheduling overhead can exceed the computation itself. For a blocking operation lasting tens of milliseconds, small scheduling overhead is usually well worth paying to protect the event loop.

## 5. Multiple boundaries can increase buffering and latency

`publishOn` can prefetch upstream elements into a queue for the downstream worker to process. An overload allows specifying prefetch:

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel(), 32)
    .map(this::firstStage)
    .publishOn(Schedulers.boundedElastic(), 16)
    .map(this::secondStage);
```

The numbers `32` and `16` are prefetch limits for each boundary in the example, not elements per second and not a global pipeline element limit. With multiple boundaries, each boundary can hold its own pending elements. That affects:

- The number of elements sitting in buffers across different regions.
- Memory consumption when payloads are large.
- The time an element waits before reaching the next step.
- How demand propagates backward across boundaries.

A pipeline with multiple queues can absorb short bursts, yet can also mask a slow downstream by accumulating latency and memory. Choose prefetch based on payload size, processing speed, burst capacity, and memory limits; do not increase prefetch merely to make short-term throughput numbers look better.

### Example of queue accumulation

Suppose a source emits 10,000 events/second, region A processes 9,000/second, and region B processes only 2,000/second. If there is a queue between A and B, elements accumulate there because the arrival rate exceeds the consumption rate. Adding another `publishOn` after B does not make B process faster; it may simply shift the accumulation point to the next queue.

When latency rises, locate the segment whose consumption rate is lower than the input rate, measure queues/prefetch, and inspect processing time per step. Do not assume that adding schedulers will resolve a bottleneck.

## 6. Choosing a scheduler by workload type

Choose a scheduler according to the nature of the work and its lifetime:

| Scheduler | Use for | What to avoid |
|---|---|---|
| `Schedulers.parallel()` | Short, non-blocking CPU-bound work. | Synchronous I/O waits, sleeping, or long locks on workers. |
| `Schedulers.boundedElastic()` | Blocking APIs or tasks that may wait for I/O, with bounded threads. | Treating as an unbounded pool or moving every lightweight operator here. |
| `Schedulers.single()` | A single shared sequential processing lane. | Long blocking work stalling all tasks using that scheduler. |
| `Schedulers.immediate()` | Immediate execution on the current calling thread. | Expecting thread switching or asynchronous execution. |

For example, a pipeline may read from a blocking library, perform a calculation, and update a projection sequentially:

```java
Mono<EnrichedOrder> enrichedOrder = Mono.fromCallable(
        () -> legacyOrderClient.load(orderId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::calculateRisk)
    .publishOn(Schedulers.single())
    .map(this::updateProjection);
```

These are three deliberate execution contexts:

- Blocking data read on `boundedElastic`.
- CPU calculation on `parallel`.
- Sequential projection update on `single`.

If `updateProjection` is also a blocking operation, `single` can become a bottleneck. If the projection can be safely updated concurrently, switching to a `single` scheduler is not strictly necessary. Every boundary must stem from an actual requirement regarding blocking, CPU, or ordering.

## 7. Do not bounce mechanically between schedulers

A common anti-pattern is placing `publishOn` before and after almost every operator:

```java
Flux<Result> inefficient = source
    .publishOn(Schedulers.parallel())
    .map(this::parse)
    .publishOn(Schedulers.boundedElastic())
    .map(this::normalize)
    .publishOn(Schedulers.parallel())
    .filter(this::isValid)
    .publishOn(Schedulers.single())
    .map(this::format);
```

If `normalize` is non-blocking and `parse`, `filter`, and `format` are all lightweight operations, these scheduler switches may yield no benefit. They add handoffs, queues, and latency.

Group synchronous operators with the same execution requirements into one region:

```java
Flux<Result> grouped = source
    .publishOn(Schedulers.parallel())
    .map(this::parse)
    .map(this::normalize)
    .filter(this::isValid)
    .publishOn(Schedulers.single())
    .map(this::format);
```

The example reduces the number of boundaries and groups CPU-bound steps into one region. In practice, if `format` does not need to run sequentially, the `single` boundary can even be removed. Keep the number of scheduler switches to the minimum needed to satisfy the pipeline's requirements.

### A shared scheduler does not mean a single worker

`Schedulers.parallel()` is a scheduler pool for CPU-bound work; multiple subscriptions can execute on different workers. `Schedulers.single()` is a shared single-threaded scheduler. Distinguish a scheduler from a worker: the scheduler manages scheduling and provides workers, while a worker is a specific execution context receiving tasks. You should not create a new scheduler per element or per request, as thread management and lifecycle costs will rise sharply.

## 8. Backpressure across scheduler boundaries

A `publishOn` does not eliminate backpressure. It creates a buffer and coordinates demand between upstream and downstream. When downstream consumes slowly, the bounded queue gradually fills; Reactor reduces upstream requests via prefetch/replenishment mechanics. If the source does not honor demand or is a hot push source, an appropriate overflow policy is needed.

Example:

```java
Flux<Event> processed = hotEventSource
    .onBackpressureBuffer(256)
    .publishOn(Schedulers.parallel(), 64)
    .map(this::process);
```

`onBackpressureBuffer(256)` is the buffer policy for the hot source in this example. It does not guarantee the pipeline handles unlimited load: if the source remains faster than the consumer, the buffer can fill up and overflow according to the operator's semantics. `publishOn(..., 64)` has its own prefetch. When designing, calculate the total data that may be queued across multiple layers, and determine what happens when buffers are full: erroring, dropping elements, keeping the latest value, or persisting durably in another layer.

You should not increase the number of boundaries to "create more backpressure". Backpressure comes from the demand contract and buffer/overflow policies, whereas scheduler boundaries primarily change execution contexts and signal handoffs.

## 9. Verifying execution location with thread logs

During analysis, you can log thread names at key points:

```java
private <T> T trace(String stage, T value) {
    log.info("stage={} thread={} value={}",
        stage,
        Thread.currentThread().getName(),
        value
    );
    return value;
}

Flux<Integer> pipeline = Flux.range(1, 3)
    .map(value -> trace("before", value))
    .publishOn(Schedulers.parallel())
    .map(value -> trace("parallel", value))
    .publishOn(Schedulers.single())
    .map(value -> trace("single", value));
```

Logs help observe execution regions, but you should not write tests depending on exact thread names such as `parallel-1`. Thread names can change by environment, worker count, and execution schedule. In tests, verify data, ordering, completion, and cancellation; use logging or instrumentation for thread diagnostics when needed.

### Testing pipeline behavior

```java
StepVerifier.create(
        Flux.range(1, 3)
            .publishOn(Schedulers.parallel())
            .map(value -> value * 2)
            .publishOn(Schedulers.single())
            .map(value -> value + 1)
    )
    .expectNext(3, 5, 7)
    .verifyComplete();
```

The test verifies that boundaries do not alter the pipeline's results or signal order. If you need to measure overhead, benchmark separately with representative data and load; a functional test cannot prove whether a scheduler boundary is faster or slower in production.

## 10. Reactor Context and ThreadLocal across scheduler switches

When signals traverse multiple threads, `ThreadLocal` does not automatically become per-subscription data. For instance, MDC logging or a security context stored in `ThreadLocal` may not appear as expected after `publishOn`.

Reactor provides `Context` attached to a subscription to propagate metadata along the pipeline:

```java
Mono<String> greeting = Mono.deferContextual(context ->
        Mono.just("requestId=" + context.get("requestId"))
    )
    .publishOn(Schedulers.parallel())
    .contextWrite(context -> context.put("requestId", "req-42"));
```

`Context` is not tied to a specific thread and is suitable for propagating metadata such as request IDs or tracing information. If legacy libraries only read `ThreadLocal`, configure a context-propagation mechanism compatible with your Reactor version or bridge explicitly. Do not assume switching schedulers automatically copies every ThreadLocal.

## 11. Scheduler boundary optimization checklist

Before adding or keeping a switching point, ask:

- Do the work before and after the boundary require different execution contexts?
- Which segment is truly blocking, which is CPU-bound, and which requires serialization?
- Can synchronous operators be grouped into the same region?
- Are any boundaries merely bouncing back and forth between schedulers with no benefit?
- Are prefetch and queues at each boundary appropriate for payload size and burst load?
- Do multiple queues increase latency or queued memory?
- Is any scheduler misused, such as blocking on `parallel` or `single`?
- Does ThreadLocal/MDC require context propagation across boundaries?
- Have latency, throughput, and thread utilization been measured under representative load?

A good pipeline typically has few scheduler boundaries, each with a clear justification. `subscribeOn` helps place the source in an appropriate execution context; `publishOn` shifts downstream signals at the chosen point. By grouping steps of the same workload type, controlling prefetch, and measuring actual costs, you can avoid unnecessary handoffs while preserving Reactive Streams backpressure and signal ordering.
