# Thread Limits, Queues, and Behavior When Execution Resources Are Full

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` describe asynchronous data streams following the `Publisher–Subscriber` contract. Reactor uses `Scheduler` to decide where tasks execute. Each scheduler has limits on thread count or how tasks are queued; operators such as `publishOn`, `subscribeOn`, and `flatMap` can also create asynchronous boundaries or hold pending data.

As load increases, threads can stay busy for long periods, queues can fill up, and schedulers can reject new tasks. Without understanding these limits, an application easily accumulates latency, retains too much data in memory, or turns an overload situation into a retry storm that worsens system load. This lesson distinguishes types of queues, how to place limits, and how to design behavior when execution capacity runs out.

## 1. Threads and queues solve two different problems

Threads are the capacity to execute work. Queues are where submitted work waits when its turn to run has not arrived yet.

- **Thread cap** limits how many tasks can run simultaneously on a scheduler.
- **Queue capacity** limits how many tasks can wait to be executed.
- **Operator concurrency** limits how many inner Publishers or logical tasks are active at a pipeline step.
- **Prefetch** adjusts how many elements an operator requests ahead from upstream.
- **Backpressure demand** is the number of elements downstream permits upstream to emit.

These limits do not substitute for one another. For instance, a limit of four threads does not mean the whole pipeline holds only four elements. If each thread has a large queue, vast numbers of tasks can still wait. Similarly, `flatMap(..., 8)` limits active inner Publishers at that operator, but does not automatically cap queues in an HTTP client or another scheduler.

## 2. Three types of queues to distinguish

In a real pipeline, data or work can wait in several places:

| Queue type | What does it store? | Example | Controlled by |
|---|---|---|---|
| Scheduler queue | Runnables or tasks waiting for an execution thread | Tasks submitted via `publishOn` or `subscribeOn` | Scheduler config, thread cap, queue cap |
| Operator queue | Data elements received but not yet emitted onward | Buffer of `publishOn`, inner queues in `flatMap` | `prefetch`, `concurrency`, `limitRate`, backpressure policy |
| Dependency queue | Requests or work waiting for external resources | Connection pool, HTTP client, database driver | Pool size, pending acquire limit, timeout, quota |

For example, `publishOn(scheduler, 64)` can request and hold data ahead in the operator's queue. When the downstream callback runs, it also needs a task executed by the scheduler. If the scheduler is busy, the task may have to wait in the scheduler queue. Afterward, the callback might wait further for a connection in the database pool. These are three distinct waiting places with three distinct limits.

When investigating latency, measure each boundary. Looking solely at thread counts or total heap does not reveal whether data is waiting in the scheduler, an operator, or a dependency.

## 3. Choosing a scheduler by workload type

Reactor provides common schedulers for different purposes:

| Scheduler | Characteristics | Suitable workload |
|---|---|---|
| `Schedulers.parallel()` | Fixed thread pool oriented toward non-blocking work | CPU-bound calculations, short data processing |
| `Schedulers.boundedElastic()` | Pool capable of expanding within limits and bounded queues | Integrating blocking APIs or legacy I/O tasks |
| `Schedulers.single()` | One shared thread | Sequential, short, non-blocking work |
| `Schedulers.immediate()` | Executes immediately on the calling thread | Cases needing direct execution without a thread boundary |

Do not use `parallel` to run long blocking operations. A blocking task can occupy a thread needed by many other pipelines. For blocking APIs, wrap the call in a lazy source and shift it onto bounded elastic:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> legacyCustomerClient.load(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers the call until subscription. `subscribeOn` moves subscribing and source execution onto the chosen scheduler. Merely appending `subscribeOn` after `Mono.just(legacyCall())` cannot move a call that already occurred at assembly time onto another thread.

## 4. Bounded elastic limits threads and waiting tasks

`Schedulers.boundedElastic()` is a shared scheduler designed for blocking work. It has limits on thread count and queued tasks per thread. Default values depend on Reactor version and system configuration; do not assume identical defaults across every application.

When explicit limits are needed for a group of tasks, you can create a dedicated scheduler:

```java
Scheduler legacyIo = Schedulers.newBoundedElastic(
    4,       // maximum four backing threads
    100,     // limit of waiting tasks per backing thread
    "legacy-io"
);

Mono<Response> response = Mono.fromCallable(
        () -> legacyClient.fetch(requestId)
    )
    .subscribeOn(legacyIo);
```

In this example, the scheduler has at most four backing threads and a task queue limit per thread. When all threads are busy and queues reach their limit, the scheduler cannot accept more tasks. The queue cap configuration limits pending tasks, not total data elements across the entire pipeline.

A custom scheduler created with `newBoundedElastic` belongs to the application. When the owning component stops and no valid work remains to run, call `dispose()` to release threads and related resources. For instance, a component can attach this to an application-stop lifecycle hook:

```java
void onApplicationShutdown() {
    legacyIo.dispose();
}
```

Do not create a new scheduler per element or per request. Doing so proliferates pools, threads, and queues, making limits hard to control. Typically, create a scheduler per workload group at the application component level, reuse it, and dispose it when the component stops.

## 5. What happens when a scheduler saturates?

A scheduler can reject a task when:

- The thread limit is reached and the queue has no remaining space for new tasks.
- The scheduler has already been disposed.
- The underlying executor rejects the task due to its policy or resources.

With bounded elastic, when the queue hits its limit, new tasks can be rejected; Reactor typically represents this condition with `RejectedExecutionException` or an error signal at the scheduling boundary. Exact details depend on scheduler type, API usage, and implementation version.

Diagram illustrating a scheduler with one thread and a queue accepting only two waiting tasks:

```text
                    Scheduler
              +-------------------+
Task A -----> | Thread: running   |
              +-------------------+
Task B -----> | Queue slot 1      |
Task C -----> | Queue slot 2      |
Task D -----> | REJECTED          |
              +-------------------+
```

Task rejection is a resource-protection signal. It keeps the system from accumulating work past configured limits. However, if the application does not handle this error, requests can fail abruptly. If it automatically retries immediately, load can increase further and keep the scheduler saturated.

## 6. Handling rejections according to business policy

When a scheduler stops accepting tasks, the application must decide whether to report busy, fall back, persist work into a durable queue, or retry later. No single handling strategy fits every kind of work.

### Returning an overload error to the caller

For business-synchronous requests, you can map rejection errors into a clear domain error:

```java
Mono<Response> response = Mono.fromCallable(
        () -> legacyClient.fetch(requestId)
    )
    .subscribeOn(legacyIo)
    .onErrorMap(
        RejectedExecutionException.class,
        error -> new ServiceBusyException("Legacy service is busy", error)
    );
```

Callers can recognize overload conditions and apply policies such as returning HTTP 503, showing a retry-later status, or routing the request to a durable queue.

### Falling back when a valid alternative exists

If business rules allow cached data or a fallback result, `onErrorResume` can be used:

```java
Mono<Config> config = loadRemoteConfig()
    .onErrorResume(
        RejectedExecutionException.class,
        error -> loadCachedConfig()
    );
```

Fallback is appropriate only when the alternative result meets business requirements. Do not return stale data as if it were fresh when consistency requires up-to-date results.

### Retrying with backoff when the error is truly recoverable

If rejection occurs only transiently and the work can be safely retried, limit attempts and add backoff/jitter. Avoid immediate or infinite retries:

```java
Mono<Response> response = callLegacyService()
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientCapacityFailure)
    );
```

Backoff does not create extra processing capacity; it only spaces out retry attempts. Set an overall timeout so requests do not wait forever. If the scheduler stays saturated for a prolonged period, reject early or shed incoming work instead of continuing retries.

## 7. Backpressure is not synonymous with scheduler queues

Reactive Streams backpressure controls how many elements a Subscriber requests via `request(n)`. A scheduler queue stores tasks waiting to be executed. The two mechanisms can interact, but they are not the same.

Example:

```java
Flux<Result> results = requests
    .flatMap(
        request -> Mono.fromCallable(() -> blockingCall(request))
            .subscribeOn(legacyIo),
        4,  // at most four concurrently active inner Publishers
        1   // prefetch per inner Publisher
    );
```

`flatMap` limits active inner Publishers at that step. Each inner invokes a blocking task on `legacyIo`. The scheduler, in turn, has its own thread and queue limits. If multiple pipelines share the scheduler, combined tasks from all pipelines can still saturate the scheduler even when each `flatMap` uses a small concurrency value.

Do not treat `onBackpressureDrop` as an automatic handler for `RejectedExecutionException`. Drop operators handle elements by demand/backpressure at Publisher boundaries; they do not automatically catch every error from a scheduler or executor. If elements must be dropped when downstream is slow, place the backpressure policy at the proper source boundary. If the scheduler rejects tasks, handle scheduling errors with a dedicated policy.

## 8. Queues of publishOn and subscribeOn

`publishOn` creates an execution boundary for downstream operators and maintains its own element queue. The `prefetch` parameter adjusts how many elements are requested ahead from upstream:

```java
Flux<Report> reports = events
    .publishOn(Schedulers.parallel(), 32)
    .map(this::buildReport);
```

`32` is the prefetch of `publishOn`, meaning the number of elements the operator requests ahead for downstream processing. It is neither the queue capacity of `Schedulers.parallel()` nor a global limit on total application tasks.

`subscribeOn` controls where subscription and source execution start:

```java
Mono<Data> data = Mono.fromCallable(this::readBlockingFile)
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn` does not impose a shared queue limit across the whole pipeline. With many concurrent subscriptions, each source can submit work onto the same shared scheduler. The scheduler's thread cap and queue cap still govern task acceptance.

When `publishOn` receives data faster than downstream processes it, the operator can hold elements in its internal queue and throttle upstream demand. If the source does not honor backpressure or has another buffer upstream, data can still accumulate elsewhere. Inspect each boundary rather than inferring from a single prefetch parameter.

## 9. Do not use the parallel scheduler for blocking tasks

`Schedulers.parallel()` has a fixed thread count, typically matching CPU capacity. It suits short, non-blocking computational steps:

```java
Flux<Score> scores = inputs
    .publishOn(Schedulers.parallel())
    .map(this::calculateScore);
```

If `calculateScore` performs CPU-bound work, using parallel can leverage multiple cores. Yet if this step makes blocking JDBC calls, waits on files, or calls `Thread.sleep`, parallel threads are held while waiting and other tasks must stall. For blocking APIs, move calls onto bounded elastic; for non-blocking APIs, prefer keeping the asynchronous Publisher without wrapping it in a blocking call.

Reactor marks scheduler threads meant for non-blocking work. Certain blocking Reactor APIs called on those threads may throw `IllegalStateException`. This signals an execution misconfiguration; rather than disabling the check, move blocking work onto the appropriate scheduler.

## 10. Placing limits across multiple layers

A stable design usually requires limits simultaneously on both the pipeline and dependencies:

```text
Request source
     |
     v
Backpressure / demand limit
     |
     v
flatMap(concurrency = 8)
     |
     v
boundedElastic(threadCap = 4, queueCap = 100)
     |
     v
HTTP/DB client (connection pool + pending limit + timeout)
     |
     v
External dependency
```

This example illustrates control layers rather than claiming these numbers are an optimal configuration. If `flatMap` permits eight inner Publishers while the scheduler only has four threads, some tasks wait on the scheduler. If the connection pool only has two connections, some tasks wait further at the pool. Each queue needs appropriate limits and timeouts.

When choosing values, consider:

- Actual dependency capacity and connection/quota limits.
- Average and high-percentile processing duration of each task.
- Size of data retained in queues.
- Number of concurrent pipelines or requests sharing the scheduler.
- Maximum latency acceptable to the business.
- Behavior when queues are full: reject, fall back, drop, persist, or bounded retry.

## 11. Testing a scheduler when queues are full

You can verify bounded elastic's rejection behavior using a small scheduler with low limits. Use a `CountDownLatch` to keep the first thread busy, place a second task into the queue, and then try submitting a third task:

```java
Scheduler scheduler = Schedulers.newBoundedElastic(1, 1, "capacity-test");
Scheduler.Worker worker = scheduler.createWorker();
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

try {
    worker.schedule(() -> {
        started.countDown();
        try {
            release.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
        }
    });

    assertTrue(started.await(1, TimeUnit.SECONDS));
    worker.schedule(() -> {}); // occupies the single queue slot

    assertThrows(
        RejectedExecutionException.class,
        () -> worker.schedule(() -> {})
    );
} finally {
    release.countDown();
    worker.dispose();
    scheduler.dispose();
}
```

This test illustrates the scenario where one thread is busy, the queue already holds one task, and the next task is rejected. Run it against your project's actual Reactor version because queueing and exception details belong to the scheduler implementation. Latches ensure the first task has started before filling the queue, avoiding accidental timing dependencies.

Beyond task-rejection tests, test the pipeline under different states:

- Low load: all tasks execute without significant queueing.
- Short bursts: queues rise temporarily and drain as the consumer catches up.
- Sustained load exceeding capacity: queues hit limits and reject/fallback policies trigger.
- Slow dependency: threads or connections are held longer while active work remains bounded.
- Cancellation: unneeded waiting tasks are cancelled or dropped per scheduler and operator capabilities.
- Disposal: the scheduler stops accepting new work and resources are released.

For time-based operators like `delay` or `timeout`, `StepVerifier.withVirtualTime` can test timing. Virtual time does not replace real capacity tests because it does not simulate thread speeds, queues, or scheduler CPU pressure.

## 12. Observing saturation

Monitor both execution capacity and pending data:

1. Active thread count, created thread count, and task execution time.
2. Waiting tasks, queue wait time, and scheduler task rejection count.
3. Completion, error, timeout, and cancellation rates.
4. Operator queues/prefetch and `flatMap` concurrency.
5. Active connection pool usage, pending acquires, and client timeouts.
6. Heap, garbage collection, and size of retained elements.
7. End-to-end latency and gap between arrival rate and completion rate.

If queues grow continuously while throughput stays flat, adding threads or expanding queues may merely push the bottleneck to a downstream dependency. If the scheduler keeps rejecting tasks, revisit concurrency, blocking duration, queue cap, and dependency scalability.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running blocking work on `parallel` | Occupies threads meant for CPU/non-blocking work | Wrap the call with `fromCallable` and use bounded elastic |
| Increasing queues without bounds | Latency and heap grow until resources exhaust | Set queue caps, timeouts, and overflow/reject policies |
| Creating a scheduler per request | Increases threads/pools and complicates lifecycle | Reuse schedulers by workload group |
| Mistaking prefetch for scheduler queue cap | Misjudging total pending work | Measure operator queues and scheduler queues separately |
| Immediate retries on scheduler rejection | Adds load while the scheduler is saturated | Return overload errors or retry with bounded backoff/jitter |
| Using drop to handle all scheduling errors | Elements may not drop by demand while tasks still reject | Handle `RejectedExecutionException` at the scheduling boundary |
| Limiting only threads, ignoring connection pools | Tasks run only to stall waiting on dependencies | Align limits across schedulers, concurrency, and client pools |
| Not disposing custom schedulers | Threads and resources persist after component shutdown | Manage lifecycle and call `dispose()` |

## 14. Pre-production scheduler checklist

1. Is the work CPU-bound, non-blocking I/O, or blocking I/O?
2. Which scheduler fits and what is the maximum thread count?
3. Where is queue capacity configured—on the scheduler or an operator?
4. How many pipelines share that scheduler?
5. Do `flatMap` concurrency and prefetch align with the thread cap and dependencies?
6. When queues are full, does the application return errors, fall back, persist, or use bounded retries?
7. Do retries include backoff, jitter, and an overall timeout?
8. Are there metrics for running tasks, queued tasks, rejections, and latency?
9. Are custom schedulers disposed on application shutdown?
10. Do tests cover bursts, saturation, cancellation, and disposal?

Thread limits determine concurrent execution capacity; queue capacity determines how much work can wait; demand and prefetch regulate element flow across Publishers; and concurrency bounds active logical tasks. Separating these limits, picking schedulers by workload type, and explicitly defining behavior when queues fill up enable Reactor pipelines to respond predictably under overload instead of accumulating unbounded work.
