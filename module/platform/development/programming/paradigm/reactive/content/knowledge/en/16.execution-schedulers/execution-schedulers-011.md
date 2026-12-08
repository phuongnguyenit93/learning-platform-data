# Managing the Lifecycle of Application-Created Schedulers

In the **Execution Schedulers** chapter, this lesson focuses on creating, reusing, and disposing schedulers owned by the application. When blocking tasks must be separated from the event loop or a dedicated group of threads is needed for a component's work, an application can create its own scheduler using Reactor. That scheduler is a resource with a lifecycle: it must be retained while in use and disposed when its owning component terminates.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Managing scheduler lifecycles ensures pipelines execute in the right place, bounds thread resources, and shuts down the application in a controlled manner.

## 1. A Scheduler is an execution resource with a lifecycle

In Reactor, `Scheduler` provides an environment for scheduling tasks. It can manage one or more threads, task queues, and scheduled timed tasks. Operators such as `subscribeOn`, `publishOn`, `delayElements`, or `subscribe` with a scheduler can use a scheduler to coordinate work.

Two groups of schedulers must be distinguished:

- **Shared schedulers managed by Reactor:** obtained from factories such as `Schedulers.parallel()`, `Schedulers.boundedElastic()`, and `Schedulers.single()`. These are application-wide shared resources managed under Reactor's policy; consuming components normally do not dispose them themselves.
- **Application-created schedulers:** obtained from factories such as `Schedulers.newParallel(...)`, `Schedulers.newSingle(...)`, or `Schedulers.newBoundedElastic(...)`. The component creating the scheduler is responsible for managing and disposing it.

```java
Scheduler shared = Schedulers.parallel();

Scheduler dedicated =
    Schedulers.newParallel("report-cpu", 4);
```

`shared` is a shared scheduler managed by Reactor. `dedicated` is a dedicated scheduler created for the application; the application must retain a reference and release it when no longer needed.

Do not create a new scheduler per request. Doing so can spawn excessive threads, queues, and operating system resources. Create schedulers at the component or application level, reuse them across pipelines, and dispose them according to the component's lifecycle.

## 2. Choosing the right factory for the workload type

Reactor provides dedicated scheduler factories for different purposes:

| Factory | Characteristics | Use case |
|---|---|---|
| `Schedulers.newSingle(name)` | A single dedicated thread, sequential processing | Components needing one sequential processing lane |
| `Schedulers.newParallel(name, parallelism)` | Fixed thread pool matching parallelism level | CPU-bound tasks |
| `Schedulers.newBoundedElastic(threadCap, queuedTaskCap, name)` | Elastic threads within bounds and bounded queues | Integrating with blocking APIs |
| `Schedulers.fromExecutorService(executorService)` | Creates a scheduler from an application-supplied ExecutorService | Reusing an existing executor |

Example creating a scheduler for CPU tasks:

```java
Scheduler reportScheduler =
    Schedulers.newParallel("report-cpu", 4);
```

Example creating a scheduler for blocking calls:

```java
Scheduler legacyIoScheduler =
    Schedulers.newBoundedElastic(
        8,
        100,
        "legacy-io"
    );
```

The parameters of `newBoundedElastic` bound the thread count and waiting task count per configuration. Bounding prevents the system from creating unbounded threads when many blocking tasks arrive together. When queue or thread limits are hit, the application must handle rejected tasks according to an appropriate policy.

For `newParallel`, choose parallelism based on CPU capacity and workload characteristics. Do not arbitrarily raise thread counts for CPU-bound tasks, because too many threads can increase context-switching costs without increasing throughput.

## 3. Storing the scheduler at the proper ownership scope

A component using a dedicated scheduler should create it once, hold a reference in a field, and reuse it across pipelines.

```java
public final class ReportService implements AutoCloseable {

    private final Scheduler scheduler =
        Schedulers.newParallel("report-cpu", 4);

    public Mono<Report> generate(String reportId) {
        return Mono.fromCallable(() -> buildReport(reportId))
            .subscribeOn(scheduler);
    }

    private Report buildReport(String reportId) {
        // Compute report
        return new Report(reportId);
    }

    @Override
    public void close() {
        scheduler.dispose();
    }
}
```

In this example, `ReportService` owns the scheduler. Every call to `generate` uses the same scheduler. When the application closes the component, `close()` disposes the scheduler.

This structure offers several benefits:

- The number of schedulers and threads is controlled by the number of owning components.
- Pipelines do not create and discard a scheduler on every run.
- Scheduler lifecycle is tied to the lifecycle of the component that created it.
- There is a clear place to release resources when the application stops.

If using dependency injection, let the container manage the bean lifecycle and invoke the corresponding close method. For example, in Spring, you can use `@PreDestroy` on the scheduler-disposing method:

```java
@Component
public final class LegacyGateway {

    private final Scheduler ioScheduler =
        Schedulers.newBoundedElastic(
            8, 100, "legacy-gateway"
        );

    public Mono<Result> fetch(String key) {
        return Mono.fromCallable(() -> blockingClient.fetch(key))
            .subscribeOn(ioScheduler);
    }

    @PreDestroy
    void shutdown() {
        ioScheduler.dispose();
    }
}
```

Ensure the lifecycle method is invoked by the container when the bean is closed. Do not create a scheduler inside the `fetch` method, because each request would create another scheduler with no clear ownership or cleanup mechanism.

## 4. Using a dedicated scheduler in a pipeline

A scheduler can be used via `subscribeOn` or `publishOn`, depending on where execution should be scheduled.

`subscribeOn(scheduler)` affects the subscription process and how the source begins executing. It is commonly used to move a blocking source like `fromCallable` onto an appropriate scheduler.

```java
Mono<Customer> customer =
    Mono.fromCallable(() -> blockingRepository.findById(id))
        .subscribeOn(legacyIoScheduler);
```

`publishOn(scheduler)` establishes a boundary so downstream signals continue processing on the specified scheduler:

```java
Mono<ReportView> view =
    reportRepository.findById(id)
        .publishOn(reportScheduler)
        .map(ReportView::from)
        .map(this::enrichView);
```

Both operators can use the same dedicated scheduler owned by the component. There is no need to create a new scheduler per pipeline.

Pay attention to boundary placement. Placing `publishOn` after a source does not move a source operation that already occurred onto the new scheduler. If a blocking source operation must be moved, place `subscribeOn` appropriately with the source, usually right after a publisher created via `fromCallable`.

## 5. Disposing the scheduler when the component terminates

`Scheduler` implements the `Disposable` contract. For an application-created scheduler, call `dispose()` when the owning component stops accepting new work and pipelines no longer need the scheduler.

```java
Scheduler scheduler =
    Schedulers.newSingle("notification-worker");

try {
    Mono<Void> task =
        notificationService.sendPending()
            .subscribeOn(scheduler);

    task.block();
} finally {
    scheduler.dispose();
}
```

The example illustrates releasing a scheduler after work completes. In a server application, you usually should not use `block()` to coordinate requests; let the application lifecycle or container manage when components stop. A `try/finally` block fits an independent task with a clear start and end.

When `dispose()` is called, the scheduler stops accepting or executing tasks per the implementation's disposal policy. Pending tasks may be cancelled or rejected; do not assume every queued task will complete. Therefore, stop accepting new work and wait for necessary pipelines to finish before disposing if business rules require controlled completion.

If your Reactor version provides `disposeGracefully()`, you can use the publisher returned by this method to await graceful shutdown of the scheduler:

```java
scheduler.disposeGracefully()
    .block();
```

This snippet is only suitable at a synchronous shutdown boundary of the application or owning component, where waiting for termination is intentional. Do not call `block()` on an event loop or inside a reactive pipeline handling requests.

## 6. Managing dedicated Scheduler.Workers

In addition to schedulers, Reactor has the `Scheduler.Worker` concept. A worker is an execution unit created from a scheduler, typically used to schedule a sequence of tasks sequentially on the same worker.

```java
Scheduler scheduler =
    Schedulers.newParallel("batch-worker", 2);

Scheduler.Worker worker = scheduler.createWorker();

worker.schedule(() -> process("batch-1"));
worker.schedule(() -> process("batch-2"));

// When the worker is no longer needed:
worker.dispose();

// When the scheduler-owning component terminates:
scheduler.dispose();
```

Workers and schedulers have separate lifecycles. If an application calls `createWorker()` directly, it must dispose the worker when no longer needed, as well as dispose the scheduler when the owning component terminates. Disposing only the worker does not release the entire scheduler; disposing only the scheduler does not substitute for explicit management of workers created by the application.

Do not create a new worker for every element in a stream without a specific reason. Consider reusing workers or using built-in Reactor operators to manage scheduling.

## 7. Schedulers wrapping an ExecutorService

If an application already has an `ExecutorService`, you can create a scheduler from that executor:

```java
ExecutorService executor =
    Executors.newFixedThreadPool(4);

Scheduler scheduler =
    Schedulers.fromExecutorService(executor);
```

This is useful when the system has an existing executor configuration and wants to use it inside Reactor pipelines. Clearly define who owns the executor and who is responsible for shutting it down. When a scheduler is created from an application-managed `ExecutorService`, disposing the scheduler can affect the wrapped executor. Follow the contract of your Reactor version and avoid shutting down the same executor from multiple places in an uncoordinated manner.

If you want to manage the executor directly, retain both references and close them in the designed order:

```java
ExecutorService executor =
    Executors.newFixedThreadPool(4);

Scheduler scheduler =
    Schedulers.fromExecutorService(executor);

// Stop accepting work, complete tasks that must finish,
// then release the scheduler/executor per chosen ownership.
scheduler.dispose();
```

Do not wrap an executor shared with another component and arbitrarily dispose the scheduler, as that can disrupt work belonging to components that do not own the scheduler wrapper.

## 8. Do not dispose Reactor's shared schedulers

Factories like `Schedulers.parallel()`, `Schedulers.boundedElastic()`, and `Schedulers.single()` return shared schedulers managed by Reactor. Multiple pipelines in the application may share these resources.

```java
Mono<Result> result =
    Mono.fromCallable(this::blockingOperation)
        .subscribeOn(Schedulers.boundedElastic());
```

Do not call `Schedulers.boundedElastic().dispose()` after every request. Disposing a shared scheduler can break other pipelines in the same application. Let Reactor manage shared schedulers and dispose only dedicated schedulers created by owning components.

Similarly, do not use `Schedulers.shutdownNow()` as a way to stop an individual scheduler. This is an operation targeting global Reactor-managed scheduler resources, suited for centrally coordinated full-application shutdown rather than cleanup of a single service.

| Resource | Who manages the lifecycle? | Action of consuming component |
|---|---|---|
| `Schedulers.parallel()` | Reactor | Use and do not dispose yourself |
| `Schedulers.boundedElastic()` | Reactor | Use and do not dispose yourself |
| `Schedulers.single()` | Reactor | Use and do not dispose yourself |
| `Schedulers.newParallel(...)` | Creating component | Hold reference and dispose |
| `Schedulers.newSingle(...)` | Creating component | Hold reference and dispose |
| `Schedulers.newBoundedElastic(...)` | Creating component | Hold reference and dispose |
| `Schedulers.fromExecutorService(...)` | Per ownership of executor and scheduler wrapper | Coordinate shutdown per chosen contract |

## 9. Cancellation, shutdown, and in-flight tasks

Disposing a scheduler is part of application shutdown, yet does not replace per-subscription cancellation. If a pipeline is running and downstream cancels, the cancellation signal propagates back through the pipeline so cancellation-aware sources and tasks can stop work.

When preparing for shutdown:

1. Stop accepting new work at the owning component.
2. Cancel or await active subscriptions according to application policy.
3. Wait for tasks that must finish if business rules require it.
4. Dispose workers and schedulers created by the component.
5. Complete closing related executors or resources per established ownership.

Do not dispose a scheduler the instant the application begins shutting down if valid requests still need to finish on that scheduler. Conversely, keeping a scheduler alive indefinitely after a component stops can leave unnecessary threads and tasks behind.

Blocking tasks may not respond to cancellation immediately. If a scheduler or executor is disposed while a blocking task is still running, stopping behavior depends on the implementation and the task's responsiveness to interrupts. Task designs should include timeouts, duration bounds, and appropriate stopping mechanisms.

## 10. Testing scheduler lifecycle

Tests that create dedicated schedulers must release them upon completion. Use `try/finally` to guarantee cleanup even when assertions or pipelines emit errors:

```java
Scheduler scheduler =
    Schedulers.newSingle("test-worker");

try {
    StepVerifier.create(
            Mono.fromCallable(() -> "done")
                .subscribeOn(scheduler)
        )
        .expectNext("done")
        .verifyComplete();
} finally {
    scheduler.dispose();
}
```

The test above verifies that the pipeline emits a value and completes, while the scheduler is disposed whether the test passes or fails.

You can check the disposed state:

```java
Scheduler scheduler =
    Schedulers.newSingle("lifecycle-test");

assertFalse(scheduler.isDisposed());

scheduler.dispose();

assertTrue(scheduler.isDisposed());
```

With custom schedulers, `StepVerifier.withVirtualTime` does not automatically replace that scheduler with a virtual clock. The virtual clock primarily controls operators using the virtual scheduler Reactor installs during the test. If a pipeline passes a dedicated scheduler to operators or uses a dedicated scheduler to run tasks, test that resource appropriately and still dispose it after the test.

Do not rely on `Thread.sleep` to wait for a scheduler to execute work in unit tests. Use `StepVerifier`, latches, or appropriate test synchronization mechanisms; ensure every scheduler and executor created in tests is released.

## 11. Common lifecycle management mistakes

- **Creating schedulers per request.** This increases thread and resource counts. Create at the service or application scope and reuse.
- **Forgetting to dispose application-created schedulers.** Threads and tasks may persist after the component stops.
- **Disposing shared schedulers.** Can break pipelines in other components using the same Reactor resources.
- **Disposing too early while pipelines are active.** Pending tasks can be cancelled or rejected; coordinate shutdown around work lifecycle.
- **Forgetting to dispose Workers.** Manually created workers also have their own lifecycle.
- **Failing to define ExecutorService ownership.** Both the scheduler wrapper and executor may be involved in shutdown; establish a clear owner.
- **Using an inappropriate scheduler.** CPU-bound and blocking I/O have different characteristics; pick scheduler types and resource limits accordingly.
- **Using virtual time on a dedicated scheduler without controlling it.** Custom schedulers are not automatically governed by the virtual clock.

## 12. Practice exercise

An application has two components: a report-generation service needing four threads for CPU-bound tasks, and a legacy-integration gateway needing at most eight threads for blocking calls. Both components handle many concurrent requests and may be stopped independently during shutdown.

Design the scheduler management for both components:

1. Choose the appropriate factory for each workload type and explain the thread limits.
2. Create the scheduler once at the component level, store it in a field, and reuse it across multiple pipelines.
3. Move report calculation onto the CPU scheduler using `subscribeOn` or `publishOn` in the right place.
4. Move the gateway's blocking calls onto a bounded elastic scheduler.
5. Design component shutdown methods to stop accepting new work, handle active subscriptions, and dispose schedulers.
6. Explain why `Schedulers.parallel()` or `Schedulers.boundedElastic()` must not be disposed after every request.
7. Write a test using a dedicated scheduler, verify the result, and guarantee cleanup even if the test fails.

Once complete, identify who owns each scheduler, when it is created, where it is reused, and when it is disposed. A solid design keeps thread counts bounded, avoids disrupting other components' pipelines, and releases resources when the application lifecycle ends.
