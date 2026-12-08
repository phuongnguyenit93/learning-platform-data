# Project Reactor

## `publishOn`, `subscribeOn`, and Reactor Schedulers

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Project Reactor provides Schedulers and two key operators—`publishOn` and `subscribeOn`—to control where a part of a pipeline executes.

A Publisher describes how data is emitted, whereas a Scheduler determines which thread executes work related to subscription or signal processing. `subscribeOn` controls where subscription enters the source; `publishOn` creates a boundary that switches downstream signal processing to a Scheduler. The two operators serve distinct roles. Understanding their placement lets us isolate blocking calls, move CPU computations to suitable workers, and avoid blocking the event loop of reactive clients.

A Scheduler does not turn a blocking API into a non-blocking one, nor does it automatically split a processing chain into parallel computations. It only schedules execution. To increase concurrency, combine with appropriate operators such as `flatMap` or `ParallelFlux`, while bounding active tasks according to resource capacity.

### Learning Objectives

After this lesson, you can:

- Explain the role of a Scheduler during subscription and signal processing.
- Distinguish accurately between the behavior of `subscribeOn` and `publishOn`.
- Choose `parallel`, `boundedElastic`, `single`, or a custom Scheduler according to workload type.
- Wrap blocking APIs in a deferred source and offload them to an appropriate Scheduler.
- Place multiple `publishOn` boundaries in a pipeline while keeping execution flow under control.
- Understand prefetch, queues, demand, and the impact of scheduler boundaries on backpressure.
- Manage Scheduler lifecycles and avoid creating excessive threads.
- Test thread switching using Reactor Test.

## 1. Schedulers Coordinate Execution

In Reactor, a Scheduler is an abstraction for scheduling tasks onto one or more workers. A worker is typically backed by a thread or execution mechanism managed by the Scheduler. Operators can use a Scheduler to determine where to subscribe to the source, emit timed signals, or process downstream signals.

A pipeline can be visualized as follows:

~~~mermaid
flowchart LR
    A[Source Publisher] --> B[subscribeOn]
    B --> C[Read or produce data]
    C --> D[publishOn]
    D --> E[Downstream processing]
    E --> F[Subscriber]
~~~

The diagram only shows the main scheduling boundaries. An asynchronous source such as WebClient may emit signals on a client-managed event loop; a time-based operator may use its own Scheduler; downstream steps can be switched across one or more Schedulers using `publishOn`.

There is no requirement that every Publisher must have its own dedicated thread. A Scheduler can share its workers across many subscriptions. What matters is choosing the right execution model and bounding the amount of work submitted to each worker group.

### Threads Are Not Data State

Do not design business logic assuming an element is always processed on the same thread. Once a pipeline crosses an asynchronous boundary, signals can be processed on a different worker. Pass data through Publisher values or Reactor Context; do not rely on a custom `ThreadLocal` variable to hold request state.

Reactor Context attaches data to the subscription and can be read inside the pipeline even as signals cross multiple Schedulers. If an application uses `ThreadLocal`-based libraries such as MDC, a compatible integration or context propagation mechanism is required instead of assuming `ThreadLocal` automatically follows signals.

## 2. Commonly Used Schedulers

Reactor provides several shared Schedulers via the `Schedulers` class:

| Scheduler | Characteristics | Suitable Work |
|---|---|---|
| `Schedulers.immediate()` | Executes tasks immediately on the current thread | Special cases requiring synchronous execution |
| `Schedulers.single()` | Uses one shared worker for tasks | Lightweight work needing sequential execution on a shared thread |
| `Schedulers.parallel()` | Shared worker pool, parallelism usually based on available CPUs | Non-blocking CPU-bound computations |
| `Schedulers.boundedElastic()` | Pool for blocking tasks, with bounded threads and queues | Synchronous JDBC, legacy blocking APIs, blocking I/O waits |
| `Schedulers.fromExecutorService(...)` | Adapter from an existing `ExecutorService` | Integration with an application-managed executor |

### parallel for CPU-Bound Work

`Schedulers.parallel()` suits non-blocking computations such as encryption, data transformation, scoring, or image processing. This pool has a finite number of workers to utilize CPUs without spawning unbounded threads.

~~~java
Mono<Score> score =
    Mono.fromSupplier(() -> calculateScore(input))
        .subscribeOn(Schedulers.parallel());
~~~

The source is created upon subscribe and the computation executes on the `parallel` Scheduler. If a computation runs for a long time, it still occupies a CPU worker during that interval; optimize algorithms and limit concurrent tasks.

### boundedElastic for Blocking APIs

`Schedulers.boundedElastic()` is designed for work that can hold a thread while waiting, such as synchronous JDBC calls or a blocking HTTP library:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

`fromCallable` defers the call until the source executes. `subscribeOn` moves subscribing to the source and executing the callable onto bounded elastic. If you used `Mono.just(legacyDao.loadCustomer(customerId))`, the DAO call would already have run before the Mono was created, so the Scheduler could not offload it.

Bounded elastic has resource bounds. When many blocking tasks wait simultaneously, workers and queues can fill up. Limit concurrency upstream, size the pool alongside the connection pool, and set timeouts. Do not treat bounded elastic as an infinite dumping ground for all work.

### single for Work Needing One Worker

`Schedulers.single()` provides a shared Scheduler with one worker. It can be useful for lightweight work requiring sequential execution on a single thread. A slow or blocking task delays other tasks sharing the same Scheduler, so never use it for blocking I/O.

If you need a dedicated worker with a component-owned lifecycle, create one via `Schedulers.newSingle("name")` and dispose it when the component shuts down.

### immediate for Immediate Execution

`Schedulers.immediate()` runs tasks immediately on the calling thread. It creates no new thread and is not an option for isolating blocking calls. Use it only when intentionally keeping execution on the current thread or when an API requires a Scheduler without needing a thread switch.

## 3. subscribeOn Controls Subscription to the Source

`subscribeOn(scheduler)` controls where subscribing to the upstream source takes place. For synchronous or deferred sources, this also determines the thread executing the source's data production.

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

When a Subscriber subscribes:

1. Reactor schedules subscribing to the source on bounded elastic.
2. The Callable executes on the corresponding worker.
3. The result or error is emitted into the pipeline.
4. Downstream operators continue receiving signals on the thread determined by the source or subsequent Scheduler boundaries.

`subscribeOn` is useful for isolating synchronous sources or blocking calls. It does not mean every piece of code inside the Java method building the pipeline runs on that Scheduler. Expressions evaluated by Java before the Publisher is created still run immediately during assembly.

### Distinguishing Assembly Time and Subscription Time

The following code does not offload the blocking call to bounded elastic:

~~~java
Mono<Customer> wrong =
    Mono.just(legacyDao.loadCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Java evaluates the argument to `Mono.just` before calling `just`. If `loadCustomer` blocks, the thread assembling the pipeline blocks right there.

Use a deferred source:

~~~java
Mono<Customer> correct =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Or use `defer` when a new Publisher must be created per subscription:

~~~java
Mono<Customer> customer =
    Mono.defer(() -> customerRepository.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The `defer` example illustrates when the supplier runs; only use bounded elastic if creating/subscribing the source actually performs blocking work. If the repository is reactive and non-blocking, moving it to bounded elastic is usually unnecessary.

### Where Should subscribeOn Be Placed?

Typically, placing `subscribeOn` near the source helps readers clearly see which Scheduler is intended for the source:

~~~java
Mono<Data> data =
    Mono.fromCallable(() -> legacyClient.fetch(key))
        .subscribeOn(Schedulers.boundedElastic())
        .map(this::transform);
~~~

`subscribeOn` affects the subscription path traveling backward toward the source, so placing it after several operators in the chain can still affect the source subscription. However, multiple stacked `subscribeOn` operators often make pipelines hard to read; in most cases, one `subscribeOn` at the source boundary is enough.

If the source manages its own Scheduler—for example, a time-emitting operator with an overload taking a Scheduler—check that source's contract. `subscribeOn` does not necessarily override every internal scheduling decision of an asynchronous Publisher.

## 4. publishOn Switches Downstream Processing

`publishOn(scheduler)` creates an execution boundary in the signal chain. Downstream operators after it run on the chosen worker until the next `publishOn` boundary.

~~~java
Flux<Integer> values =
    Flux.range(1, 5)
        .map(this::lightTransform)
        .publishOn(Schedulers.parallel())
        .map(this::cpuHeavyTransform)
        .filter(this::isAccepted);
~~~

In this example:

- The source and `lightTransform` run on the upstream execution thread.
- `publishOn` switches downstream signal delivery to the `parallel` Scheduler.
- `cpuHeavyTransform` and `isAccepted` are called on that downstream worker.

A single `publishOn` does not split elements into parallel computations. A subscription crossing a `publishOn` boundary typically processes signals sequentially on the chosen worker. If multiple elements need concurrent processing, use a concurrency operator or an appropriate parallel model.

### Multiple publishOn Create Multiple Boundaries

You can switch threads multiple times when the workload type changes:

~~~java
Mono<Report> report =
    Mono.fromCallable(() -> legacyDao.loadRows(reportId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::calculateReport)
        .publishOn(Schedulers.boundedElastic())
        .map(this::writeLegacySummary);
~~~

The blocking data read runs on bounded elastic; the report calculation runs on parallel; the blocking write step switches back to bounded elastic. Each boundary incurs scheduling and queuing overhead, so add them only when there is a clear reason.

If the write step returns a non-blocking reactive Publisher, compose that Publisher directly instead of switching to bounded elastic merely because it is a write operation.

## 5. Comparing subscribeOn and publishOn

| Criterion | `subscribeOn` | `publishOn` |
|---|---|---|
| Primary control | Where subscription enters the upstream source | Where downstream signals are processed from the boundary onward |
| Direction of effect | Subscription traveling backward toward the source | Signals traveling forward toward the Subscriber |
| Typical placement | Near the source | Before a group of operators needing a different Scheduler |
| Typical count | Usually one at the source boundary | Can be multiple when the pipeline changes workload type |
| Creates parallelism automatically? | No | No |
| Typical use case | Running a blocking source on `boundedElastic` | Moving downstream computation to `parallel` |

Combined example:

~~~java
Mono<InvoiceView> invoice =
    Mono.fromCallable(() -> legacyDao.loadInvoice(invoiceId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::calculateTax)
        .map(this::toView);
~~~

The JDBC source runs on bounded elastic. Once data is emitted, `publishOn` moves tax calculation and view creation to parallel. If `toView` is only a lightweight transformation, grouping both after one boundary is sensible; there is no need to add a Scheduler for every single `map`.

A helpful rule of thumb:

- Use `subscribeOn` to choose where the source starts working.
- Use `publishOn` to choose where subsequent steps receive and process signals.

## 6. Non-Blocking I/O and the Event Loop

A reactive client such as WebClient typically performs non-blocking I/O. While waiting for the server, the event loop can serve other connections; there is no need to move every request onto bounded elastic.

~~~java
Mono<Customer> customer =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);
~~~

Adding a blocking call inside `map` can block the event loop:

~~~java
Mono<CustomerView> wrong =
    customer
        .map(value -> legacyDao.loadExtra(value.id()))
        .map(this::toView);
~~~

Wrap just the blocking part:

~~~java
Mono<CustomerView> view =
    customer.flatMap(value ->
        Mono.fromCallable(() -> legacyDao.loadExtra(value.id()))
            .subscribeOn(Schedulers.boundedElastic())
            .map(extra -> toView(value, extra))
    );
~~~

The WebClient source continues using the client's non-blocking mechanism. Only the DAO call is isolated on bounded elastic. Whenever a blocking API can be replaced by a reactive driver, that is usually the better option; bounded elastic is a practical compatibility boundary for legacy libraries.

Never call `block()`, `Thread.sleep()`, or `Future.get()` on an event loop or a CPU Scheduler. Some Reactor threads are marked non-blocking, and blocking operations like `block()` can be detected and throw an error to prevent stalling critical workers.

## 7. A Scheduler Does Not Imply Parallelism

A Scheduler provides where execution happens, while operators decide how elements are processed. `publishOn(Schedulers.parallel())` moves a downstream chain onto a CPU worker; it does not automatically split the stream into multiple branches.

If computations are independent and need to run concurrently, you can use `flatMap` with bounded concurrency:

~~~java
Flux<Score> scores =
    records.flatMap(
        record -> Mono.fromCallable(() -> calculateScore(record))
            .subscribeOn(Schedulers.parallel()),
        4
    );
~~~

At most four inner Publishers are active concurrently. Results can be emitted in completion order, not guaranteed to follow source order. If input order must be preserved, consider `flatMapSequential`; if work must run sequentially, use `concatMap`.

For pure CPU computations, Reactor also provides `ParallelFlux`:

~~~java
Flux<Score> scores =
    records
        .parallel()
        .runOn(Schedulers.parallel())
        .map(this::calculateScore)
        .sequential();
~~~

`parallel()` divides data into rails; `runOn` specifies the Scheduler to process the rails; `sequential()` merges results back into a Flux. Merging should not be assumed to preserve original order. Use this model only when computations are independent and can be processed in parallel.

High concurrency does not equal high throughput. Bound the number of inner Publishers according to CPUs, connection pools, service quotas, and queue capacity.

## 8. Backpressure at a publishOn Boundary

`publishOn` must transfer signals from upstream to the downstream worker. To do so, it uses an internal queue and prefetch to request a batch of elements from upstream in advance. Thus, a `publishOn` boundary affects demand and memory.

For example, prefetch can be tuned:

~~~java
Flux<Result> results =
    source.publishOn(Schedulers.parallel(), 32)
        .map(this::transform);
~~~

The parameter `32` is the number of elements prefetched at this boundary, not the thread count and not the number of elements processed in parallel. As downstream consumes, demand is coordinated to continue requesting data from upstream.

Considerations:

- Large prefetch can retain more elements in the queue and increase memory usage.
- Small prefetch reduces buffered items, yet can increase request frequency and reduce efficiency for certain sources.
- A pipeline with multiple `publishOn` boundaries can have multiple queues.
- If upstream is a callback source that does not support backpressure, the source adapter still needs an appropriate buffer/drop/latest/error policy.
- If downstream is slow, switching Schedulers does not automatically slow down the source beyond the demand mechanism the source supports.

Do not raise prefetch merely to hide processing latency. Measure throughput, latency, queue depth, and heap under representative load.

## 9. Shared Schedulers vs. Dedicated Schedulers

Schedulers obtained from `Schedulers.parallel()`, `Schedulers.boundedElastic()`, and `Schedulers.single()` are shared Schedulers managed by Reactor. Normally, applications do not dispose them after each request or subscription.

If a component needs its own resource bounds, you can create a custom Scheduler:

~~~java
Scheduler legacyScheduler =
    Schedulers.newBoundedElastic(
        12,
        300,
        "legacy-database"
    );
~~~

This example creates a Scheduler with up to 12 threads and a queued-task limit per the API contract. These values are illustrative; size them according to the connection pool, wait times, and real load.

Use this Scheduler for blocking calls belonging to the component:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId))
        .subscribeOn(legacyScheduler);
~~~

A custom Scheduler needs a lifecycle owner. If created at the service or application level, dispose it when that component shuts down:

~~~java
@PreDestroy
void shutdown() {
    legacyScheduler.dispose();
}
~~~

Do not create a new Scheduler on every service call. Doing so can cause thread counts and queues to grow continuously and make resources hard to release.

### Choosing Limits for a Blocking Scheduler

When setting thread caps, align them with database connection limits and service capacity. If there are 12 workers while the connection pool has only 4 connections, many workers will sit idle waiting to acquire connections. If workers are increased too high, the database can be overwhelmed. Concurrency in `flatMap`, thread caps, connection pools, and timeouts must be designed together.

## 10. Schedulers for Time Operators

Operators like `delayElements`, `interval`, and `timeout` require a timer. Some overloads use a default Scheduler; some accept an explicit Scheduler.

~~~java
Flux<Long> ticks =
    Flux.interval(
        Duration.ofSeconds(1),
        Schedulers.parallel()
    );
~~~

This example produces ticks every second on the specified Scheduler. For pipelines with explicit timing requirements, using the overload accepting a Scheduler makes clear where the timer emits signals.

`publishOn` does not replace a time source's Scheduler. If `Flux.interval` is created with its own Scheduler, it continues using that Scheduler to schedule ticks; `publishOn` can move downstream steps after each tick to another worker.

In tests, use `StepVerifier.withVirtualTime` to test time operators without waiting in real time. Create the Publisher inside the `withVirtualTime` supplier so the virtual Scheduler can be installed before the pipeline is assembled.

## 11. Schedulers and Reactor Context

Schedulers change the execution thread without losing the subscription's Reactor Context. If you need to carry a correlation ID or request details across asynchronous steps, use Context:

~~~java
Mono<String> response =
    remoteClient.fetch()
        .publishOn(Schedulers.parallel())
        .flatMap(value ->
            Mono.deferContextual(context -> {
                String requestId = context.get("requestId");
                return Mono.just(requestId + ":" + value);
            })
        )
        .contextWrite(context -> context.put("requestId", requestId));
~~~

Context belongs to the subscription, not to the thread. Therefore, it is far more suitable than self-managed `ThreadLocal` when a pipeline switches Schedulers. For MDC or libraries requiring `ThreadLocal`, configure context propagation compatible with your Reactor and framework version.

Do not place sensitive data into Context or logs simply because it is available. Only carry necessary metadata such as correlation ID, trace ID, or tenant key according to the application's security policy.

## 12. Error Handling and Cancellation Across Scheduler Boundaries

`publishOn` and `subscribeOn` do not alter the semantics of error signals. If upstream emits `onError`, the error continues down the pipeline and can be handled with `onErrorResume`, `onErrorMap`, or `doOnError`.

~~~java
Mono<Result> result =
    Mono.fromCallable(() -> legacyClient.call())
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::transform)
        .onErrorResume(DependencyUnavailableException.class,
            error -> cache.findResult());
~~~

Errors from the blocking call or downstream transformations both pass through the error-handling chain. Place recovery where there is enough context to decide the fallback; do not use global hooks as a substitute for business error handling.

Cancellation also propagates through the pipeline when a Subscriber cancels. A Scheduler boundary may have pending work in its queue; upon cancellation, Reactor attempts to stop or discard unneeded work according to the source and Scheduler contracts.

However, cancellation does not guarantee stopping an actively running blocking API. The library must support interruption or a corresponding cancellation mechanism. If a remote call has already produced side effects, cancellation does not automatically roll them back. For write commands, ensure idempotency and state reconciliation.

## 13. Testing Execution Location

You can use a dedicated named Scheduler to verify that a downstream step is switched to the expected worker. Tests should verify required properties rather than relying on Reactor's default thread names.

~~~java
@Test
void publishOnMovesDownstreamWorkToScheduler() {
    Scheduler scheduler = Schedulers.newSingle("test-worker");
    AtomicReference<String> threadName = new AtomicReference<>();

    try {
        Mono<String> result =
            Mono.just("reactor")
                .publishOn(scheduler)
                .doOnNext(value ->
                    threadName.set(Thread.currentThread().getName())
                );

        StepVerifier.create(result)
            .expectNext("reactor")
            .verifyComplete();

        assertThat(threadName.get()).startsWith("test-worker");
    } finally {
        scheduler.dispose();
    }
}
~~~

A Scheduler created in a test must be disposed even if assertions fail. This avoids leaving workers alive to interfere with other tests.

You can test `subscribeOn` with a deferred source:

~~~java
@Test
void subscribeOnRunsCallableOnChosenScheduler() {
    Scheduler scheduler = Schedulers.newSingle("source-worker");
    AtomicReference<String> threadName = new AtomicReference<>();

    try {
        Mono<String> result =
            Mono.fromCallable(() -> {
                threadName.set(Thread.currentThread().getName());
                return "loaded";
            })
            .subscribeOn(scheduler);

        StepVerifier.create(result)
            .expectNext("loaded")
            .verifyComplete();

        assertThat(threadName.get()).startsWith("source-worker");
    } finally {
        scheduler.dispose();
    }
}
~~~

Other useful tests:

- Verify a blocking call runs only upon subscription.
- Verify `Mono.just(methodCall())` runs the call during assembly, while `fromCallable` defers it.
- Verify steps before and after `publishOn` run on the expected thread boundaries.
- Verify cancellation propagates to the source.
- Test backpressure and prefetch with a source that can observe demand.
- Use virtual time to test `delayElements`, `interval`, or `timeout`.
- Verify custom Schedulers are disposed when the component shuts down.

## 14. Common Misconceptions

- **`subscribeOn` and `publishOn` are the same:** `subscribeOn` controls subscription to the source; `publishOn` switches downstream signal processing from its position onward.
- **Placing `publishOn` at the end makes the source run on that Scheduler:** `publishOn` affects downstream steps; use `subscribeOn` to control source subscription.
- **`Mono.just(methodCall())` gets thread-switched:** the Java call already executed before the Mono was created; use `fromCallable` or `defer`.
- **One `publishOn` runs all elements in parallel:** a single `publishOn` boundary does not automatically split a chain into concurrent computations.
- **`boundedElastic` fits all I/O:** non-blocking I/O like WebClient should stay on the client's event loop mechanism; `boundedElastic` is for blocking calls.
- **`parallel` fits JDBC:** blocking JDBC holds CPU workers while waiting; use `boundedElastic` or a reactive driver.
- **Having a Scheduler with threads is enough to control load:** you still need limits on concurrency, pools, prefetch, and queues.
- **Every request should create its own Scheduler:** Schedulers should be reused and managed per component lifecycle.
- **Cancellation always stops blocking tasks:** external libraries must support cancellation; committed side effects do not roll back automatically.
- **`ThreadLocal` automatically follows the pipeline:** threads can change; use Reactor Context or an appropriate context propagation mechanism.

## 15. Practice Exercise

A report-generation pipeline consists of three steps:

1. Read data using synchronous JDBC.
2. Compute aggregations and classifications over a large record set.
3. Call WebClient to send the result to a reporting service.

Design the pipeline and explain:

1. Why must the JDBC step be wrapped with `Mono.fromCallable` and `subscribeOn(Schedulers.boundedElastic())`?
2. Where should `publishOn(Schedulers.parallel())` be placed so the aggregation computation does not run on a blocking worker?
3. Does the WebClient step need to switch to bounded elastic? Why or why not?
4. If multiple reports must be processed concurrently, which resources should bound concurrency?
5. If the JDBC step times out, does cancellation guarantee the driver stops the query immediately?
6. If a custom Scheduler is created for JDBC, which component owns and disposes that Scheduler?
7. Write a test verifying the computation runs on a CPU Scheduler and a test verifying the JDBC source runs only upon subscription.

**Hint:** wrap JDBC in `fromCallable` and apply `subscribeOn(boundedElastic)`; switch the aggregation step with `publishOn(parallel)`; keep WebClient on the client's non-blocking mechanism. Bound concurrent reports by connection pool, CPU, and target service capacity. Measure queues, threads, connections, and latency under load before tuning.

## Conclusion

`subscribeOn` controls where subscription enters the source, while `publishOn` switches downstream signal processing to a chosen Scheduler. Use `parallel` for non-blocking CPU computations, `boundedElastic` to isolate blocking APIs, and keep non-blocking I/O on the reactive client's event loop mechanism. A Scheduler does not create parallelism or enforce load limits on its own; coordinate concurrency, prefetch, connection pools, and timeouts. Create blocking sources lazily, place Scheduler boundaries where workload types change, manage custom Schedulers according to application lifecycle, and test with `StepVerifier`. That way, Reactor pipelines can combine multiple workload types while retaining control over threads, demand, and cancellation.
