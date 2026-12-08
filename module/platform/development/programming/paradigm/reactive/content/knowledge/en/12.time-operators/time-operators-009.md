# Choosing a Scheduler for Time-Dependent Operators

Time-based operators in Project Reactor require a mechanism to schedule signal emissions or check deadlines. If none is specified explicitly, many operators use Reactor's default scheduler. This is convenient for simple pipelines, but it can make it hard for an application to control where timers run, isolate blocking work, and test timing deterministically.

When choosing a scheduler, distinguish between **the scheduler driving the clock and scheduled tasks** and **the scheduler executing downstream processing**. An `interval` source can emit ticks on a timer scheduler, after which `publishOn` moves heavy computation onto a CPU scheduler. Choosing the right boundary keeps timers from being blocked by long-running tasks and makes resource limits explicit.

This topic belongs to the **Time** chapter of `REACTIVE_PROGRAMMING`. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. For time-dependent pipelines, the goal is choosing schedulers by workload type, managing scheduler lifecycles, and testing without waiting on a real clock.

## What Does a Scheduler Do in a Time-Based Pipeline?

In Reactor, `Scheduler` is an abstraction coordinating where and when a task executes. Operators such as `interval`, `delayElements`, `delaySubscription`, `timeout`, and `bufferTimeout` need to schedule an action in the future or periodically. These operators typically provide overloads accepting a `Scheduler`, enabling applications to specify where timers are managed.

For example, `Flux.interval(Duration.ofSeconds(1))` generates periodic ticks. The scheduler is responsible for scheduling those ticks; when a tick is emitted, subsequent operators process the signal along the pipeline's execution thread. If slow downstream processing runs directly on the tick-emitting thread, that work can affect the next emission cadence or delay other tasks sharing the same scheduler.

```text
Timer scheduler                 Downstream scheduler
      |                                  |
  schedule tick                          |
      |                                  |
      +---- onNext(0) ---> publishOn ----+---- process 0
      +---- onNext(1) ---> publishOn ----+---- process 1
      +---- onNext(2) ---> publishOn ----+---- process 2
```

The diagram shows two distinct responsibilities: the timer scheduler decides when time signals are emitted; `publishOn` creates a boundary so downstream steps continue on another scheduler. This is not a strict real-time guarantee. CPU load, OS scheduling latency, and scheduler queues can still delay signals.

## Commonly Used Schedulers in Reactor

| Scheduler | Characteristics | Suitable Work |
|---|---|---|
| `Schedulers.parallel()` | Thread pool sized to processor cores; for short, non-blocking CPU-bound tasks | Computations, independent data transformations |
| `Schedulers.single()` | Single shared thread for tasks submitted to that scheduler | Work needing sequential execution or a simple dedicated timer |
| `Schedulers.boundedElastic()` | Bounded pool suited for potentially blocking tasks; thread count and queues are capped | Calling blocking libraries, legacy I/O |
| `Schedulers.newSingle(...)` | Creates a dedicated single-thread scheduler whose lifecycle is managed by the application | Isolating a timer or sequential work for a component |
| `Schedulers.newParallel(...)` | Creates a dedicated parallel pool with a specified worker count | Isolating a group of CPU-bound tasks |
| `Schedulers.fromExecutorService(...)` | Wraps an application-supplied `ExecutorService` | Integrating with existing thread-pool management |

Global schedulers such as `Schedulers.parallel()` and `Schedulers.boundedElastic()` are managed by Reactor and shared across the process. Schedulers created via `newSingle`, `newParallel`, or `newBoundedElastic` are private resources that the application should dispose when the owning component shuts down.

No single scheduler is best for every timer. If a timer only emits ticks and downstream runs CPU calculations, you can emit on the timer scheduler and process on `parallel()`. If a timer triggers a blocking call, isolate that call on `boundedElastic()` or design a dedicated bounded executor. Avoid running blocking code on `parallel()` or shared timer threads.

## Specifying a Scheduler Directly on Time Operators

Many time operators provide overloads accepting a scheduler. This clarifies where scheduled tasks run and helps control resource lifecycles.

### `interval`: Emitting Ticks on a Chosen Scheduler

```java
import java.time.Duration;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

Scheduler timerScheduler = Schedulers.newSingle("metrics-timer");

Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1), timerScheduler)
    .take(5);

Disposable subscription = ticks.subscribe(
    tick -> System.out.println("tick=" + tick),
    error -> System.err.println("timer failed: " + error.getMessage()),
    () -> System.out.println("timer completed")
);

// When the owning component stops:
subscription.dispose();
timerScheduler.dispose();
```

`interval(period, scheduler)` uses the passed scheduler to schedule ticks. The example creates a dedicated single-thread scheduler so the timer does not share a worker with other timers in the application. Because `take(5)` completes the source after five ticks, the subscription ends; the application must still dispose the dedicated scheduler when no longer needed.

In long-lived applications, do not create a new scheduler per request or per subscription. Create schedulers at the component level, reuse them within a sensible scope, and dispose them when the component closes. Creating too many private pools increases thread count, scheduling overhead, and management complexity.

### `delayElements`: Delaying Emissions on a Chosen Scheduler

```java
Flux<String> delayed = Flux.just("A", "B", "C")
    .delayElements(Duration.ofMillis(250), timerScheduler);
```

`delayElements` schedules emitting each element after the configured delay. The passed scheduler controls the operator's delay and signal-emission tasks. If subsequent steps need to run on another scheduler, add `publishOn` after the operator.

### `timeout`: Checking Deadlines Using a Chosen Scheduler

```java
import reactor.core.publisher.Mono;

Mono<String> response = callRemoteService()
    .timeout(Duration.ofSeconds(2), timerScheduler);
```

`timeout` uses the specified scheduler to manage the deadline. If the source fails to emit the next signal within the configured time, the pipeline terminates with `TimeoutException` (or switches to a fallback Publisher if using a fallback overload). The timer scheduler does not turn a network call into non-blocking on its own; the source API must still execute appropriately.

### `bufferTimeout`: Combining Element Count and Time Limits

```java
import java.util.List;

Flux<List<Event>> batches = eventSource()
    .bufferTimeout(100, Duration.ofSeconds(1), timerScheduler);
```

`bufferTimeout` emits a batch when either the maximum element count is reached or the maximum duration elapses, whichever comes first. The passed scheduler manages the time limit. This is useful when batching to avoid both overly small batches and waiting indefinitely during low traffic.

## Separating Timers from Downstream Work with `publishOn`

A timer should emit signals at the relative cadence the application expects; heavy processing should be shifted onto an appropriate scheduler. Example:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

Scheduler timerScheduler = Schedulers.newSingle("poll-timer");

Flux<Result> results = Flux.interval(Duration.ofMillis(500), timerScheduler)
    .publishOn(Schedulers.parallel())
    .map(tick -> calculateMetrics(tick));
```

`interval` emits ticks from `timerScheduler`. `publishOn` moves downstream signals to `Schedulers.parallel()`, so `calculateMetrics` runs on the CPU scheduler. This prevents the calculation from holding the timer thread while running. However, if the calculation takes longer than the tick period, ticks can wait at the asynchronous boundary; queues and latency can grow. Measure backlog and pick an appropriate policy if processing cannot keep up.

`subscribeOn` has a different role. It controls where subscription to the source starts, but it does not override a timer scheduler passed directly to an operator such as `interval(period, timerScheduler)`. When the goal is choosing the clock for a timer, use the operator's scheduler overload. When the goal is shifting downstream processing, use `publishOn` at the needed boundary.

| Mechanism | Primary Control | Example Use |
|---|---|---|
| Scheduler passed to a time operator | Where the timer or scheduled task is managed | `interval(period, timer)`, `delayElements(delay, timer)` |
| `publishOn(scheduler)` | Scheduler processing downstream signals from the operator onward | Moving computation after ticks to `parallel()` |
| `subscribeOn(scheduler)` | Scheduler starting the subscription and executing the source per source semantics | Isolating synchronous or blocking sources |

## Choosing a Scheduler by Workload Type

Start by classifying the work triggered by the timer:

**Timer emits only lightweight signals.** Use an appropriate scheduler for the timer, which may be the default scheduler or a shared scheduler. Keep direct callbacks short and non-blocking.

**Timer triggers CPU-bound computation.** Emit ticks on the timer scheduler and shift the computation step to `Schedulers.parallel()`. Limit pending work if computations can run slower than the emission cadence.

**Timer triggers blocking I/O.** Shift the blocking call to `Schedulers.boundedElastic()` or a privately managed bounded executor. Set timeouts and concurrency limits to avoid piling up too many waiting tasks.

**Timer belongs to a component with its own lifecycle.** Consider `Schedulers.newSingle(...)` or a corresponding dedicated scheduler so it can be observed and disposed independently. Create it once per component, not on every tick.

**Timing needs to be tested.** Use virtual time or a test scheduler rather than waiting on a real clock. When passing a scheduler directly to an operator, ensure tests control that exact scheduler.

## Default Schedulers and When to Specify Explicitly

Many Reactor time operators use `Schedulers.parallel()` as their default scheduler. Default behavior keeps code concise, though it can create an implicit dependency on a global scheduler. When an application needs to isolate timers, control thread names, test with virtual time, or tie a timer to a component lifecycle, use the overload accepting a scheduler.

Do not assume every time operator uses the same scheduler or has identical overload signatures. APIs vary by operator type and Reactor version. Check the overloads of the specific operator in use; if a scheduler can be passed, prefer passing it explicitly when that choice is part of the system design.

Passing a custom scheduler also does not guarantee absolute timer precision. Schedulers still depend on thread scheduling, machine load, and task queues. For strict deadline requirements, design timing tolerances, measure actual latency, and avoid treating reactive schedulers as a hard real-time system.

## Managing Scheduler Lifecycles

A privately created scheduler is a resource. If not disposed, threads and queues may outlive the components using them. Create schedulers where there is a clear lifecycle and close them alongside that component.

```java
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

final class MetricsService implements AutoCloseable {
    private final Scheduler timer = Schedulers.newSingle("metrics-timer");

    Scheduler timerScheduler() {
        return timer;
    }

    @Override
    public void close() {
        timer.dispose();
    }
}
```

At the framework layer, `close()` can be tied to a bean or service lifecycle hook. Subscriptions and schedulers are two different resources: disposing a subscription stops consumption of one pipeline; disposing a scheduler shuts down the private scheduler and affects every task using it. Dispose a scheduler only when the owning component is certain no other consumers still need it.

Do not dispose global schedulers like `Schedulers.parallel()` merely because one pipeline ended. Global schedulers are shared across multiple pipelines; accidentally disposing them can break other components' work. If resetting global factories is needed in tests or special environments, use the lifecycle API provided by Reactor and do so only at an appropriate management boundary.

## Backpressure and Latency When Timers Emit Fast

A timer generates signals at the configured cadence, but downstream may not keep up. For example, `interval` emits every 100 ms while processing an element takes 500 ms. If a downstream boundary queues ticks, element latency grows continuously. Switching to a different scheduler only changes where execution happens; it does not resolve a speed mismatch.

Decide what each tick means:

- If every tick represents an independent check and all of them matter, limit concurrency, measure backlog, and define overload behavior.
- If a tick only signals "time to refresh state", older ticks can be dropped to keep only the latest one.
- If the source can be regulated, reduce the emission cadence or request more only when the consumer is ready.
- If work can run longer than the period, consider a non-overlapping mechanism like `concatMap` or a loop that schedules the next run after the previous task finishes.

Example avoiding overlapping polling tasks:

```java
Flux.interval(Duration.ZERO, Duration.ofSeconds(5), timerScheduler)
    .concatMap(tick -> fetchSnapshot())
    .subscribe(this::updateSnapshot, this::reportFailure);
```

`concatMap` subscribes to the next Publisher only after the current Publisher completes, preventing overlapping `fetchSnapshot()` calls. If one call lasts longer than five seconds, the next tick may wait to be processed; this can still build a backlog depending on how the source and operators coordinate. If business logic only needs the newest snapshot, consider a tick-dropping policy instead of queueing every poll.

## Testing Time Operators with Virtual Time

Tests relying on real time are typically slow and flaky under machine load. Reactor Test provides `StepVerifier.withVirtualTime` to advance a virtual clock without waiting for real durations.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

The Publisher is constructed inside the supplier passed to `withVirtualTime`. This allows the verifier to install the virtual scheduler before operators create timers. `thenAwait` advances virtual time by three seconds; ticks are emitted without the test waiting three real seconds.

If the Publisher is created before calling `withVirtualTime`, the timer may have already captured a real scheduler and remain unaffected by virtual time. This is a common reason tests still wait or time out even when using the virtual-time API.

### Testing with an Explicitly Passed Scheduler

If the application injects a dedicated scheduler into an operator, the test must inject a matching virtual scheduler. You can create a `VirtualTimeScheduler` and drive it:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.scheduler.VirtualTimeScheduler;

VirtualTimeScheduler virtualTimer = VirtualTimeScheduler.create();

Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1), virtualTimer)
    .take(2);

StepVerifier.create(ticks)
    .then(() -> virtualTimer.advanceTimeBy(Duration.ofSeconds(2)))
    .expectNext(0L, 1L)
    .verifyComplete();

virtualTimer.dispose();
```

Here, the test controls the exact scheduler passed into `interval`. Injecting schedulers decouples production code from global schedulers and lets tests control time explicitly. For complex pipelines with multiple schedulers, identify which scheduler drives timers and which handles downstream processing; virtualize the exact scheduler being tested.

## Observing Schedulers at Runtime

When investigating off-cadence timers or execution on unexpected threads, log thread names at key boundaries:

```java
Flux.interval(Duration.ofSeconds(1), timerScheduler)
    .doOnNext(tick -> logThread("timer", tick))
    .publishOn(Schedulers.parallel())
    .map(this::calculate)
    .doOnNext(result -> logThread("calculation", result))
    .subscribe(this::writeResult);
```

`logThread` can record `Thread.currentThread().getName()` alongside the tick identifier. Logging before and after `publishOn` confirms that signals switched schedulers. In production, prefer sampled metrics and tracing rather than logging every tick at high frequency.

Metrics worth tracking include delay from expected timer emission to processing completion, pending task counts, callback execution duration, timeout counts, and queue status of relevant executors. If timer threads are frequently busy due to long callbacks, shorten callbacks or move work onto another scheduler.

## Common Mistakes When Choosing Schedulers

**Using `parallel()` for blocking tasks.** Blocking can occupy CPU workers and slow down other tasks on the pool. Move blocking work to `boundedElastic()` or a bounded executor.

**Assuming `subscribeOn` replaces a timer's scheduler.** Time operators can use their own schedulers. Pass the scheduler directly to the operator overload when timer control is needed.

**Using `publishOn` and assuming backlog disappears.** `publishOn` shifts execution and uses a queue; if downstream remains slower than upstream, elements can still accumulate.

**Creating a new scheduler on every subscribe.** This can spawn many threads and make lifecycle management difficult. Reuse schedulers per component and dispose when the component closes.

**Disposing shared schedulers too early.** A global scheduler may be serving multiple pipelines. Dispose only private schedulers owned by the component.

**Testing with `Thread.sleep`.** This makes tests slow and flaky. Use virtual time or a test scheduler to control time points.

**Assuming timers are strictly exact.** Schedulers provide scheduling, not hard real-time guarantees. Measure latency and design appropriate tolerances.

## Self-Check

1. Which part of a pipeline does the scheduler passed to `Flux.interval(period, scheduler)` control?
2. Why can `publishOn(Schedulers.parallel())` keep a timer from being held up by long CPU calculations?
3. How does `subscribeOn` differ from passing a scheduler directly to a time operator?
4. When should `boundedElastic()` be used instead of `parallel()`?
5. Why should you avoid creating `Schedulers.newSingle(...)` per request or disposing `Schedulers.parallel()` when one pipeline ends?
6. If a source emits ticks every 100 ms while downstream takes 500 ms to process, what can happen to queues and latency?
7. Why must the Publisher be created inside the supplier of `StepVerifier.withVirtualTime`?

By distinguishing timer schedulers from downstream-processing schedulers, you can pick `parallel`, `boundedElastic`, or dedicated schedulers by workload type, manage resources according to their lifecycles, and test time operators with virtual time in Reactor pipelines.
