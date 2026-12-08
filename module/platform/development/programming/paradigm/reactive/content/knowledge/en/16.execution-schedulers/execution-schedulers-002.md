# Schedulers and Execution Boundaries of Each Pipeline Segment

In the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When assembling a Reactor pipeline, operators are chained into a processing sequence. However, appearing next to each other in source code does not mean all operators run on the same thread, nor does it mean Reactor automatically creates one thread per operator.

A **Scheduler** determines where a piece of reactive work is executed. The two most important operators for establishing execution boundaries are `subscribeOn` and `publishOn`. `subscribeOn` controls where upstream subscription begins; `publishOn` switches signal emission to downstream operators onto the chosen scheduler. Understanding the placement of these two operators helps separate blocking I/O from CPU processing, avoid blocking the event loop, and predict the execution thread of each pipeline segment.

## 1. Assembly and execution are two different moments

When calling methods such as `map`, `filter`, `flatMap`, `publishOn`, or `subscribeOn`, we are assembling a pipeline description. Most callbacks inside operators only execute when there is a subscription and signals flow through them.

```java
Mono<String> name = Mono.fromSupplier(() -> {
    System.out.println("Producing value: " + Thread.currentThread().getName());
    return "An";
}).map(value -> value.toUpperCase());

System.out.println("Pipeline assembled");
name.subscribe(value -> System.out.println("Received: " + value));
```

Calling `fromSupplier` and `map` creates a Publisher without invoking the supplier or the transformation function. Only when `subscribe` begins is the supplier called, and then the result flows through `map` to the subscriber.

However, not every Java expression appearing during assembly is deferred. Java evaluates arguments before calling a method:

```java
Mono<String> eager = Mono.just(loadFromDatabase());
Mono<String> lazy = Mono.fromCallable(this::loadFromDatabase);
```

`loadFromDatabase()` inside `Mono.just(...)` runs immediately at the time the Publisher is created. `fromCallable` defers the call until subscription consumes the source. If you want to defer creating another Publisher as well, use `defer`:

```java
Mono<String> lazyPublisher = Mono.defer(this::loadReactiveValue);
```

A scheduler controls the execution thread when the pipeline runs; it does not change the fact that a Java expression was already evaluated during assembly.

## 2. What is a Scheduler?

In Reactor, `Scheduler` is an abstraction that manages task scheduling and execution. It provides workers so sources and operators can shift work to a different execution context. A scheduler may use a single thread, a thread pool, or another execution mechanism depending on its type.

Commonly used schedulers:

| Scheduler | Characteristics | Suitable workload |
|---|---|---|
| `Schedulers.immediate()` | Executes tasks immediately on the calling thread | Cases where no thread switch is needed |
| `Schedulers.single()` | Uses a single shared thread for sequential tasks | Lightweight tasks requiring a single sequential execution lane |
| `Schedulers.parallel()` | Worker pool optimized for non-blocking CPU-bound work | CPU-intensive calculations and data transformations |
| `Schedulers.boundedElastic()` | Bounded pool suited for blocking tasks | JDBC, synchronous libraries, blocking file or API calls |
| `Schedulers.fromExecutor(...)` | Wraps an application-managed Executor | Integrating with existing execution infrastructure |

You should not choose a scheduler based on its name alone. Consider the type of work, blocking potential, ordering requirements, concurrency level, and resource lifecycle. Putting blocking work on `parallel()` can occupy workers meant for CPU work and affect other pipelines. Using `boundedElastic()` allows isolating blocking waits, though you still need load limits and timeouts.

Shared schedulers provided by `Schedulers` are managed by Reactor. If you create your own scheduler via `Schedulers.newSingle(...)` or `Schedulers.newParallel(...)`, the component that creates it is responsible for calling `dispose()` when it is no longer needed.

## 3. `subscribeOn`: shifting where upstream subscription occurs

`subscribeOn(scheduler)` schedules the subscription process to the upstream segment on the chosen scheduler. With a synchronous source like `fromCallable`, this also determines the thread invoking the source task. Upstream operators emit signals on that thread until another thread-switching boundary is encountered.

```java
Mono<Account> account = Mono.fromCallable(
        () -> repository.loadAccount(accountId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

If `repository.loadAccount` uses synchronous JDBC and blocks the thread while waiting for the database, `boundedElastic()` moves that operation off the subscriber's calling thread. Once the callable returns, signals continue downstream through the pipeline.

The placement of `subscribeOn` is generally less position-sensitive than `publishOn`: it affects the subscription to its own upstream. For example:

```java
Flux<Integer> values = Flux.range(1, 3)
    .map(this::transform)
    .subscribeOn(Schedulers.single());
```

The `range` source and the synchronous upstream `transform` execute on the worker chosen by `subscribeOn`. Placing `subscribeOn` after `map` still shifts the subscription process to upstream, so the `map` above the source also receives signals on that execution context.

Typically, one `subscribeOn` near the source is enough to control where the source is subscribed. Adding multiple `subscribeOn` calls does not mean creating a new thread for each `map` segment; each operator simply adds scheduling behavior for subscription at its boundary. When a pipeline has multiple steps that need to switch threads segment by segment, use `publishOn` at the transition points.

## 4. `publishOn`: shifting signals from the operator's position downward

`publishOn(scheduler)` establishes an asynchronous boundary for signals traveling to downstream operators. Operators before `publishOn` continue running on the upstream thread; operators after it process signals on a worker provided by the chosen scheduler, until another boundary is reached.

```java
Flux<Integer> values = Flux.range(1, 3)
    .map(value -> trace("map-A", value))
    .publishOn(Schedulers.parallel())
    .map(value -> trace("map-B", value));
```

In this example, `map-A` runs on the same execution context where `range` emits data. `map-B` runs on the worker chosen by `publishOn`. `publishOn` does not move `map-A` onto the scheduler placed after it, because signals have already passed through `map-A` before reaching the boundary.

A pipeline with two execution segments can be visualized as follows:

```mermaid
flowchart LR
    A[Source] --> B[map A]
    B --> C[publishOn parallel]
    C --> D[map B]
    D --> E[Subscriber]
    subgraph T1[Upstream execution context]
      A
      B
    end
    subgraph T2[Parallel worker]
      D
      E
    end
```

`publishOn` typically requires a queue to hand off signals from the upstream thread to the downstream worker. Therefore, it adds coordination overhead and affects demand/backpressure through the operator's prefetch mechanism. You should not add `publishOn` after every operator; place it only at meaningful execution boundaries.

## 5. Combining `subscribeOn` and `publishOn`

In an application, a pipeline often needs to run a blocking source on `boundedElastic`, then shift data to `parallel` for computation. Both boundaries can be expressed clearly as follows:

```java
Mono<Report> report = Mono.fromCallable(
        () -> blockingRepository.loadReport(reportId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::calculateStatistics)
    .map(this::buildReport);
```

Progression:

1. The subscriber subscribes to the pipeline.
2. `subscribeOn(boundedElastic)` schedules the subscription to the callable source on a worker designated for blocking work.
3. `blockingRepository.loadReport` runs on that worker.
4. When the source emits the result, `publishOn(parallel)` shifts signals to a worker of the `parallel` scheduler.
5. `calculateStatistics` and `buildReport` run on the chosen downstream worker.

Placing `publishOn` before the CPU-bound step is critical. If placed after `calculateStatistics`, the computation still runs on the upstream thread and only subsequent steps are switched to the new scheduler.

If the pipeline involves multiple types of work, multiple boundaries can be introduced:

```java
Mono<Result> result = Mono.fromCallable(this::readBlockingInput)
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::performCpuCalculation)
    .publishOn(Schedulers.boundedElastic())
    .flatMap(this::writeBlockingOutput);
```

This example moves blocking reads and writes onto `boundedElastic`, while keeping CPU calculations on `parallel`. Switching back and forth has a cost and introduces queues. Use multiple boundaries only when they solve a real requirement regarding workload type or resources.

## 6. Multiple `publishOn` calls create multiple execution segments

Each `publishOn` affects the downstream segment after its placement. Therefore, a pipeline can have multiple execution contexts:

```java
Flux<Result> pipeline = source
    .map(this::decode)                         // source context
    .publishOn(Schedulers.parallel())
    .map(this::calculate)                      // parallel worker
    .publishOn(Schedulers.single())
    .map(this::formatForOutput);               // single worker
```

In this pipeline:

- `decode` runs on the signal-emitting thread of `source`.
- `calculate` runs on a worker provided by `parallel`.
- `formatForOutput` runs on the worker provided by `single`.

`Schedulers.single()` shares one worker across subscriptions using that scheduler, so it can create a serialization point across work streams. That does not automatically guarantee the entire application has only one thread; only tasks submitted through that shared scheduler pass through its execution lane.

If you need to keep a processing segment on the same thread throughout its lifecycle, use the appropriate scheduler and operator composition, keeping in mind that a worker does not mean the thread is a dedicated resource for a single subscription alone.

## 7. `publishOn` does not create parallel processing by itself

A common misconception is thinking `publishOn(Schedulers.parallel())` causes each element to be processed concurrently across multiple cores. In reality, an ordinary `publishOn` shifts downstream signals to a single worker; signals in that segment are processed sequentially in subscription order.

```java
Flux<Integer> sequentialOnWorker = Flux.range(1, 100)
    .publishOn(Schedulers.parallel())
    .map(this::cpuHeavyCalculation);
```

The code above moves the calculation onto a `parallel` worker, but does not split the 100 elements into parallel branches. If parallel element processing is needed, Reactor provides the `ParallelFlux` model:

```java
Flux<Result> results = Flux.range(1, 100)
    .parallel(4)
    .runOn(Schedulers.parallel())
    .map(this::cpuHeavyCalculation)
    .sequential();
```

`parallel(4)` splits the stream into four rails; `runOn` chooses the scheduler for the rails to execute on; `sequential()` merges the results back into a `Flux`. Parallel processing can change emission order and incurs distribution/merging overhead. Use it only when computations are sufficiently independent and the parallelism benefit outweighs coordination costs.

## 8. Observing execution threads

When you need to verify execution boundaries, you can log the thread name inside callbacks. Example:

```java
static <T> T trace(String stage, T value) {
    System.out.printf(
        "%-18s thread=%s value=%s%n",
        stage,
        Thread.currentThread().getName(),
        value
    );
    return value;
}

Flux.range(1, 3)
    .map(value -> trace("before-publishOn", value))
    .publishOn(Schedulers.parallel())
    .map(value -> trace("after-publishOn", value))
    .subscribe();
```

Actual thread names depend on the scheduler, Reactor configuration, and runtime environment. You should not write business logic based on thread name strings or assume a specific name. Use logs and tracing to observe boundaries, while choosing schedulers based on the type of work.

## 9. Backpressure at the `publishOn` boundary

`publishOn` creates a queue between upstream and downstream. It does not bypass the backpressure contract; instead, it manages demand and prefetch to pull a batch of data ahead of time and deliver it gradually to the downstream worker.

This decouples the execution rates of the two pipeline segments, but has several consequences:

- Elements may be waiting in the `publishOn` queue when downstream processes slowly.
- Prefetch means upstream may be requested to emit before downstream finishes consuming current elements.
- Adding many `publishOn` boundaries can increase the number of queues and amount of buffered data.
- Subscription cancellation propagates upstream, but work already started inside a blocking callback does not necessarily stop immediately.

For high-rate sources, consider prefetch, the number of scheduler-switching boundaries, concurrency limits, and memory capacity. Switching threads does not automatically make the system faster; if downstream is the bottleneck, a queue only delays when overload becomes visible.

## 10. Errors and terminal signals across execution boundaries

`onError` and `onComplete` also travel across the `publishOn` boundary. If an error occurs upstream, downstream operators after `publishOn` observe the error signal on the execution context established by that boundary. Similarly, `doOnError` placed on both sides may run on different threads:

```java
Mono<Data> data = source
    .doOnError(error -> log.error("Upstream error", error))
    .publishOn(Schedulers.parallel())
    .doOnError(error -> log.error("Downstream error", error))
    .onErrorResume(this::fallback);
```

The `doOnError` before `publishOn` observes the error on the upstream side. The `doOnError` after the boundary observes the error signal as it is delivered to downstream. `onErrorResume` also runs on the downstream side and can produce an alternative Publisher.

Do not use a scheduler as an error-handling mechanism. Switching threads does not recover from errors, turn `onError` into data, or keep a subscription alive after a terminal signal. Use operators like `onErrorResume`, `onErrorMap`, or `retryWhen` according to business requirements.

## 11. Testing and verifying boundaries

You should not test by asserting a fixed thread name, because a scheduler may assign different workers across runs. Instead, you can capture thread names to confirm that two pipeline segments do not run on the same execution context:

```java
AtomicReference<String> upstreamThread = new AtomicReference<>();
AtomicReference<String> downstreamThread = new AtomicReference<>();
Scheduler downstreamScheduler = Schedulers.newSingle("test-downstream");

try {
    StepVerifier.create(
            Flux.range(1, 3)
                .doOnNext(value -> upstreamThread.set(
                    Thread.currentThread().getName()
                ))
                .publishOn(downstreamScheduler)
                .doOnNext(value -> downstreamThread.set(
                    Thread.currentThread().getName()
                ))
        )
        .expectNext(1, 2, 3)
        .verifyComplete();

    assertNotEquals(upstreamThread.get(), downstreamThread.get());
} finally {
    downstreamScheduler.dispose();
}
```

In a complete test, a dedicated scheduler must be disposed after verification. You can create the scheduler before the test, use `try/finally` to release it, or manage it via the test fixture lifecycle. Avoid leaving dedicated schedulers alive after tests finish.

For time-dependent logic, use virtual time; for thread-dependent logic, verify boundaries and necessary synchronization behavior rather than relying on accidental timing. A well-designed pipeline should not require callbacks to run on one exact thread name if the contract does not specify it.

## 12. Common mistakes when choosing execution boundaries

| Mistake | Consequence | Fix |
|---|---|---|
| Using `publishOn` after a blocking computation | Computation still runs on the upstream thread | Place `publishOn` before the step needing a context switch or use `subscribeOn` for a blocking source |
| Thinking `subscribeOn` only affects the operator immediately after it | Misunderstanding the thread of the source and upstream operators | Remember that it shifts upstream subscription |
| Using `parallel()` for blocking I/O | CPU workers are occupied while waiting | Use `boundedElastic()` or non-blocking APIs |
| Thinking one `publishOn(parallel())` automatically splits elements in parallel | One worker processes downstream signals sequentially | Use `parallel().runOn(...).sequential()` when rail splitting is truly needed |
| Adding `publishOn` after every operator | Increases queues, context switches, and scheduling overhead | Create boundaries only where needed |
| Not disposing custom schedulers | Retains threads and resources after the component finishes | Manage scheduler lifecycle |
| Using thread names to drive business logic | Logic depends on scheduler implementation details | Choose schedulers by workload type, not thread name |

## 13. Process for designing a pipeline by execution segments

When building a pipeline with multiple workload types, follow this sequence:

1. **Determine where the source executes.** If the source is a synchronous blocking task, wrap it in `fromCallable` or `defer` and use `subscribeOn(boundedElastic)`.
2. **Classify each processing segment.** Separate blocking I/O, CPU-bound computations, and sequential operations that need the same execution lane.
3. **Place `publishOn` before segments needing a context switch.** Operators before it continue running on upstream; operators after it use the new scheduler.
4. **Use parallel only when work can be processed independently.** A `publishOn(parallel())` does not replace the `ParallelFlux` model.
5. **Evaluate queues and backpressure.** Every asynchronous boundary incurs buffering and demand-coordination costs.
6. **Define scheduler lifecycle.** Shared schedulers are managed by Reactor; custom schedulers must be disposed.
7. **Observe and test.** Use logs/tracing to verify boundaries, test behavior, and avoid depending on fixed thread names.

`subscribeOn` and `publishOn` solve two different parts of execution control: one shifts the subscription process upstream, and the other shifts signals from its placement downstream. Placing them along workload boundaries allows isolating blocking I/O, allocating CPU computations, and keeping `Mono`/`Flux` pipelines predictable, testable, and maintainable in production.
