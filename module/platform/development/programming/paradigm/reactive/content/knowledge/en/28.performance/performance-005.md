# Scheduler Switching Costs and Intermediate Queues

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` represent asynchronous data streams under the `Publisher–Subscriber` contract. Reactor allows switching execution contexts via `subscribeOn` and `publishOn`, while several operators such as `flatMap`, `buffer`, or `onBackpressureBuffer` may hold data in queues. These mechanisms help isolate work, utilize resources, and throttle load, yet every asynchronous boundary carries a cost.

Switching schedulers can require scheduling tasks, switching threads, synchronization, and passing signals through queues. Intermediate queues can increase throughput by absorbing bursts or decoupling producers from consumers, but they also consume memory and add waiting time. Performance tuning must balance the number of boundaries, queue sizes, concurrency, and the actual cost of each processing step.

## 1. What costs does a scheduler switch incur?

When a pipeline transitions from the current thread to another scheduler, the framework must enqueue work onto the scheduler's queue or dispatch mechanism, after which a worker picks up and runs the task. Depending on the operator, there may also be queues holding data elements waiting to be processed.

Common costs include:

- **Task scheduling:** creating or submitting a task to a scheduler worker.
- **Context switching:** the CPU switches to executing another thread; if no core is immediately available, the task must wait.
- **Synchronization:** queues, workers, and demand state must be coordinated between producer and consumer.
- **Queueing delay:** elements or tasks wait their turn to be processed.
- **Allocation and memory management:** queue nodes, task wrappers, buffers, and auxiliary objects can introduce allocations.
- **Lost continuous optimization opportunities:** an asynchronous boundary can prevent some operators from running inline or fusing processing loops.

The cost is not merely thread switching time. A pipeline with multiple queues can retain many elements concurrently, increasing heap/direct memory usage and adding work for the garbage collector.

## 2. Distinguishing subscribeOn and publishOn

These two operators control different positions in a pipeline:

| Operator | Primary effect | Scope |
|---|---|---|
| `subscribeOn(scheduler)` | Schedules the subscription process and source initialization | Affects upstream from where the operator is placed |
| `publishOn(scheduler)` | Shifts downstream signal emission onto a worker of the scheduler | Operators after that boundary run on the chosen scheduler until another switch |

Example using `subscribeOn` to isolate a blocking source call:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> legacyClient.loadCustomer(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers the call until subscription time. `subscribeOn` moves source subscription and the blocking call onto bounded elastic. If `legacyClient.loadCustomer(customerId)` were called eagerly and its result passed into `Mono.just`, the call would have executed during assembly; `subscribeOn` cannot retroactively move a completed call.

Example using `publishOn` to shift a downstream processing segment:

```java
Flux<Score> scores = inputEvents
    .map(this::normalize)
    .publishOn(Schedulers.parallel())
    .map(this::calculateScore)
    .map(this::toScore);
```

`normalize` runs on the upstream thread. Operators after `publishOn` run on a worker from the parallel scheduler. This boundary is useful if scoring needs to move onto CPU threads, though it introduces an asynchronous handoff and data queue.

## 3. Every publishOn is an asynchronous boundary

A `publishOn` typically uses a worker to execute downstream stages and a queue to transfer elements from upstream to that worker. The `prefetch` parameter controls how many elements are requested upfront from upstream:

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel(), 128)
    .map(this::transform)
    .filter(this::isUseful);
```

`128` is the prefetch of the `publishOn` operator—not the thread count, not the scheduler's overall queue capacity, and not a per-second element limit. The operator can prefetch elements so the worker stays supplied with data; as the consumer consumes items, demand is replenished per the operator's mechanics.

Adding multiple boundaries:

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel(), 128)
    .map(this::normalize)
    .publishOn(Schedulers.boundedElastic(), 64)
    .map(this::callBlockingAdapter)
    .publishOn(Schedulers.parallel(), 128)
    .map(this::buildResult);
```

This pipeline has three `publishOn` boundaries. Each boundary can add task scheduling, queueing, synchronization, and wait latency. Switching to bounded elastic and back to parallel can be justified if a genuinely blocking step sits in the middle, but if `callBlockingAdapter` is non-blocking, two scheduler switches may only add overhead.

Avoid adding `publishOn` after every operator. Group steps needing the same execution context into a contiguous segment and switch schedulers only at boundaries with a clear purpose.

## 4. Scheduler queues differ from operator queues

A pipeline can contain multiple kinds of queues. Identify which queues hold tasks and which hold data elements:

| Queue | Contents | Control example |
|---|---|---|
| Scheduler queue | Runnables/tasks waiting for a worker to execute | Scheduler thread cap and queue cap |
| `publishOn` queue | Emitted upstream elements waiting for downstream processing | `prefetch` on `publishOn` |
| `flatMap` queue | Results from inner Publishers waiting to be merged/emitted | `maxConcurrency` and `prefetch` |
| Backpressure queue | Elements held under buffer/drop/latest policy | `onBackpressureBuffer`, `onBackpressureDrop`, `onBackpressureLatest` |
| Dependency queue | Requests waiting for connections or external resources | Connection pool and pending acquire limit |

Shrinking a scheduler queue does not automatically shrink operator queues. Lowering `publishOn` prefetch does not automatically limit pending requests in an HTTP client. When investigating memory and latency, measure each layer rather than collapsing everything into a single "queue" concept.

## 5. Large queues can hide slow consumers

Queues absorb short bursts when a producer temporarily emits faster than a consumer. However, if the average arrival rate exceeds processing speed over an extended period, backlog grows until the queue fills or memory runs out.

For a stable system, Little's Law describes the average relationship:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items in the system or waiting queue, depending on the measurement boundary.
- \(\lambda\) is the average throughput (work items/second).
- \(W\) is the average time a work item spends in the system.

For example, if a pipeline processes 2,000 elements per second and the average time an element spends inside the measured boundary is 50 ms, the average element count in the system is roughly 100. When queues grow without throughput rising, wait time rises too.

This law describes a steady-state system over an appropriate measurement window. If arrival rate persistently exceeds service capacity, queues have no steady state; reduce load, add processing capacity, or reject work before exhausting resources.

## 6. Prefetch is a throttling knob, not a maximization target

Large prefetch can keep workers busy and reduce gaps when downstream consumes quickly. Yet it can also hold more elements in memory, especially when payloads are large or carry pooled resources.

Example:

```java
Flux<DecodedFrame> frames = networkFrames
    .publishOn(Schedulers.parallel(), 16)
    .map(this::decode);
```

Prefetch 16 may suit large frames with a relatively fast consumer. For small frames needing high throughput, a larger value may help; for large frames or slow downstreams, lower prefetch can limit retained data.

There is no single optimal value for all pipelines. Measure throughput, p95/p99 latency, queue depth, allocations, and heap/direct memory when tuning prefetch.

## 7. flatMap also creates its own queues and concurrency

`flatMap` merges multiple asynchronous inner Publishers. Two key parameters are concurrency and prefetch:

```java
Flux<Profile> profiles = userIds
    .flatMap(
        id -> profileClient.fetch(id),
        8,  // at most eight concurrent active inner Publishers
        4   // prefetch per inner Publisher
    );
```

`maxConcurrency` limits concurrently subscribed inner Publishers. `prefetch` adjusts how many elements are requested ahead from each inner Publisher. When inner streams emit multiple elements, internal queues can hold results waiting to be merged or emitted downstream.

If each inner is a `Mono` emitting at most one element, prefetch greater than one typically does not increase results for that inner. If inner streams are multi-element `Flux` instances, prefetch noticeably affects data requested and held in advance.

`flatMap` concurrency is not thread count. Eight inner Publishers can run non-blocking I/O over a small set of event loops; conversely, if each inner uses its own `subscribeOn`, they can submit many tasks onto shared schedulers. Evaluate operator, scheduler, and dependency limits together.

## 8. Operator fusion can reduce overhead

Reactor can combine certain compatible operators through operator fusion. Instead of each operator adding a callback layer and passing every signal across multiple tiers, fuseable operators can cooperate to cut intermediate calls and allocations.

Example of a synchronous processing chain:

```java
Flux<Integer> values = Flux.range(1, 1_000_000)
    .map(value -> value + 1)
    .filter(value -> value % 2 == 0)
    .map(value -> value * 3);
```

Compatible synchronous operators can be optimized via fusion. Introducing an asynchronous boundary like `publishOn` requires passing data through a queue and splitting execution, which can alter how fusion applies. Reactor also has queue fusion modes to coordinate producers and consumers, so you should not claim every boundary disables all fusion.

The practical takeaway is that a short, purely synchronous pipeline often runs inline with lower overhead. Adding scheduler boundaries just to "make it more reactive" can slow the pipeline down. Measure on your exact Reactor version and source types.

## 9. Avoid creating a new scheduler per request or element

Schedulers are execution resources with a lifecycle. Creating a new scheduler per request multiplies pools, threads, queues, and initialization cost, while making total processing capacity hard to control.

Avoid:

```java
Flux<Result> process(Flux<Input> input) {
    return input.flatMap(value -> {
        Scheduler scheduler = Schedulers.newParallel("per-item", 2);
        return Mono.fromCallable(() -> calculate(value))
            .subscribeOn(scheduler);
    });
}
```

This pattern repeatedly allocates schedulers per element without a clear disposal lifecycle.

Reuse schedulers by workload group or let Reactor manage shared schedulers:

```java
final class ScoringService {
    private final Scheduler cpuScheduler = Schedulers.parallel();

    Flux<Score> process(Flux<Input> input) {
        return input
            .publishOn(cpuScheduler)
            .map(this::calculate);
    }
}
```

`Schedulers.parallel()` returns Reactor's shared scheduler. If you create custom schedulers with `newParallel` or `newBoundedElastic`, the owning component must dispose of them on shutdown. Never dispose Reactor's shared schedulers from a component that does not own their lifecycle.

## 10. Choosing scheduler switches by workload type

A pipeline generally needs fewer boundaries when tasks are grouped by execution type:

```java
Mono<Report> report = Mono.fromCallable(this::readLegacySource)
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::normalize)
    .publishOn(Schedulers.parallel())
    .map(this::calculateReport)
    .map(this::toReport);
```

In this example, the blocking source runs on bounded elastic; subsequent transformation and calculation steps move to parallel. There is only one clear transition between the two work types. If `normalize` is also CPU-bound and need not run on the blocking source thread, it can be placed after `publishOn`; if it is lightweight and fine right after reading, measure before adding another boundary.

Selection guidelines:

- **CPU-bound:** use `parallel` for independent compute tasks long enough to offset scheduling overhead.
- **Blocking I/O:** isolate via `boundedElastic` or a separately managed executor.
- **Non-blocking I/O:** prefer keeping asynchronous Publishers on appropriate event loops; do not switch threads without a specific need.
- **State serialization:** use sequential operators/workers scoped to the state, never create a new scheduler per event.
- **Very short tasks:** consider keeping them in the same execution segment if there is no reason to switch schedulers.

## 11. Batching can reduce handoffs

If each element requires only tiny processing, per-element scheduling or dependency call overhead can dominate. Grouping elements into batches can cut handoffs:

```java
Flux<BatchResult> results = events
    .buffer(100)
    .filter(batch -> !batch.isEmpty())
    .flatMap(batch -> batchClient.process(batch), 4);
```

Instead of calling `process` per event, the pipeline sends a batch of up to 100 elements. This can reduce request counts, scheduling operations, and protocol overhead.

Batching carries trade-offs:

- The first element waits until the batch fills or a time-based buffer expires.
- Large batches retain more data in memory.
- A batch failure can affect multiple elements at once.
- Retrying a batch can repeat side effects for already-processed items if the API is not idempotent.
- Oversized batches can exceed database or remote service payload limits.

Choose batch size according to target latency, payload size, and dependency capacity. For continuous streams, buffer by both count and time to prevent small batches from waiting too long.

## 12. Backpressure does not eliminate queue costs

Reactive Streams demand limits how many elements upstream is allowed to emit. However, operators can prefetch elements to work efficiently; queues can still exist at asynchronous boundaries.

Example:

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel(), 64)
    .map(this::transform);
```

Downstream consumes according to demand, yet `publishOn` can prefetch data as configured. Backpressure stops the source from exceeding requested demand; it does not mean the pipeline holds no waiting data.

If a finite queue fills, an operator can pause requesting more data, apply an overflow policy, or emit an error depending on the operator type. If a source cannot throttle, choose buffer/drop/latest/error appropriately and cap memory. Never use large queues to hide a slow consumer.

## 13. Measure cost instead of counting operators

Operator count does not directly indicate whether a pipeline is slow. A pipeline with multiple synchronous, fuseable `map` calls can be cheaper than a short pipeline that switches schedulers multiple times. Measure:

1. Throughput (elements/second).
2. p50, p95, and p99 latency.
3. Queue wait time and queue depth.
4. Scheduled task counts and worker wait times.
5. CPU utilization and context switches.
6. Allocation rate, heap, direct memory, and garbage collection.
7. Active threads, rejected tasks, and queue limit hits.
8. Waiting downstream requests and connection hold times.

Micrometer/Reactor metrics can expose part of scheduler and pipeline behavior when configured. JFR and profilers help identify CPU, allocations, lock contention, and context switching. Never rely on a single aggregate metric such as CPU or heap to conclude which queue is the culprit.

## 14. Benchmarking scheduler switching options

When comparing pipelines, keep data and work equivalent, run warmup, take repeated measurements, and avoid drawing conclusions from a single `System.nanoTime()` timing over a tiny stream.

A JMH benchmark can compare a purely synchronous pipeline with one containing a scheduler boundary:

```java
@State(Scope.Benchmark)
public class SchedulerBoundaryBenchmark {

    private Flux<Integer> source;

    @Setup
    public void setup() {
        source = Flux.range(1, 10_000)
            .map(value -> value + 1)
            .filter(value -> (value & 1) == 0);
    }

    @Benchmark
    public List<Integer> withoutBoundary() {
        return source
            .map(value -> value * 3)
            .collectList()
            .block();
    }

    @Benchmark
    public List<Integer> withBoundary() {
        return source
            .publishOn(Schedulers.parallel(), 256)
            .map(value -> value * 3)
            .collectList()
            .block();
    }
}
```

This is a benchmark sketch: the project must add JMH dependencies, configure warmup/measurement/forks, and ensure schedulers are initialized outside the measured region to isolate pipeline cost. `block()` here only collects results in the benchmark; do not copy this pattern into production reactive request handlers.

When benchmarking schedulers, measure separately:

- Pipeline cost without boundaries.
- One boundary across different prefetch values.
- Multiple consecutive boundaries.
- Concurrent load across multiple subscriptions.
- Small elements vs. large payloads.
- CPU-bound vs. blocking or simulated I/O.

Results depend on CPU, core count, JVM and Reactor versions, scheduler, and concurrent load. No single benchmark number applies universally across environments.

## 15. Testing correctness when changing schedulers

Optimizing by removing or merging scheduler boundaries can alter execution threads, contention order, and observation timing. Before benchmarking, ensure semantics stay intact:

- Verify values and order with `StepVerifier`.
- Verify cancellation propagates to the source.
- Verify errors from callbacks and schedulers propagate correctly.
- Verify mutable state is not accidentally shared.
- Verify resource cleanup when tasks are cancelled.
- Verify concurrency and prefetch do not exceed dependency limits.

`StepVerifier.withVirtualTime` is useful for testing time-based operators like `delay` or `timeout`, but it does not measure real thread performance. Measuring scheduling overhead requires benchmarks/load tests on real schedulers and environments.

## 16. Common optimization mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding `publishOn` after every operator | Increases handoffs, queues, and queueing delay | Group steps sharing execution type and switch only at needed boundaries |
| Using `subscribeOn` expecting thread switches at every step | Misunderstands execution scope and adds redundant operators | Use `subscribeOn` for sources; `publishOn` for downstream segments needing switches |
| Raising prefetch to hide a slow consumer | Increases memory and wait time | Measure queue depth, throughput, and latency; pick finite prefetch |
| Creating schedulers per request/element | Increases threads, queues, and lifecycle cost | Reuse schedulers by work group |
| Running blocking work on `parallel` | Ties up CPU threads and slows other pipelines | Move blocking I/O to bounded elastic or a dedicated executor |
| Assuming backpressure means no queues | Underestimates retained memory | Monitor operator, scheduler, and dependency queues separately |
| Benchmarking without warmup or single-run | Results skewed by JIT, GC, and background noise | Use JMH, warmup, multiple forks, and a steady environment |
| Using virtual time to judge scheduling speed | Virtual time does not simulate real thread costs | Use benchmarks/load tests on real schedulers |

## 17. Checklist for reducing scheduler switching and queue costs

Before modifying a pipeline, determine:

1. Which work genuinely needs to run on a different scheduler?
2. Is `subscribeOn` placed properly on lazy sources that need isolation?
3. Are there consecutive `publishOn` calls or boundaries that add no value?
4. Does each `publishOn` have prefetch suited to element size and downstream speed?
5. Do `flatMap` concurrency and prefetch fit the scheduler and dependencies?
6. Which queues hold tasks, which hold data, and which belong to dependencies?
7. Can work be grouped/batched to cut handoffs?
8. Can operator fusion reduce overhead in synchronous segments?
9. Are custom schedulers reused and disposed properly over their lifecycle?
10. Do benchmarks measure throughput, p95/p99 latency, allocations, and queueing delay?
11. Do tests verify semantics, cancellation, and cleanup after optimization?

A scheduler switch is an execution boundary with overhead; an intermediate queue is where data or tasks wait for processing. `subscribeOn` controls source subscription, `publishOn` shifts downstream segments, and concurrency and prefetch govern active or prefetched work. Keeping similar steps contiguous, bounding queues, reusing schedulers, and measuring on realistic load cuts overhead while preserving a reactive pipeline's flow control.
