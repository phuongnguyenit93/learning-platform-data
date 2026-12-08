# Isolating Blocking Calls onto Bounded Execution Resources

In a reactive application, a blocking I/O call can hold the executing thread until a file, database, or network service returns a result. If that call runs on the event loop or a scheduler shared by many non-blocking tasks, a single slow operation can delay many other processing streams. When integrating legacy Java libraries or APIs without a reactive version, blocking calls must be isolated onto a resource-bounded thread pool.

Project Reactor provides `Schedulers.boundedElastic()` for tasks with blocking wait times. This scheduler bounds the number of execution threads and queued tasks, allowing the system to accept a finite amount of waiting work without spawning unbounded threads. To use it properly, you must defer the call until subscription, move source execution to the appropriate scheduler, limit producer concurrency, and understand what happens when the scheduler is overloaded or a subscriber cancels.

## 1. Why do blocking calls need isolation?

A synchronous method like `legacyClient.fetch(id)` does not return control to the caller until it finishes. If invoked directly inside an operator running on the event loop, that thread is held for the entire wait duration:

```java
Flux<User> users = userIds
    .map(id -> legacyClient.fetch(id)); // May block the thread processing the pipeline.
```

In WebFlux, an event loop typically serves many connections. When a blocking callback occupies an event-loop thread, other requests sharing that thread must wait even though they are unrelated to the slow call. If many blocking calls run concurrently on a small thread pool, slow requests can reduce throughput across the entire system.

Shifting blocking calls onto a separate scheduler isolates the impact. Event-loop threads can continue processing other signals and requests while worker threads wait for I/O. However, isolation does not make a blocking call non-blocking: the worker thread is still held until the call returns. Therefore, the number of workers and queued tasks must be bounded.

## 2. Using boundedElastic with fromCallable

`Schedulers.boundedElastic()` is Reactor's shared scheduler for blocking tasks. A common pattern for wrapping a synchronous call is `Mono.fromCallable` combined with `subscribeOn`:

```java
Mono<User> user = Mono.fromCallable(
        () -> legacyUserClient.fetch(userId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers invoking `fetch` until subscription. `subscribeOn` causes source subscription and callable execution to happen on the specified scheduler. When a caller subscribes, Reactor submits the task to bounded elastic; a worker thread performs the blocking call and emits the result or error once the callable completes.

Do not write a blocking call directly inside `Mono.just`:

```java
// Unintended: fetch is called immediately when the expression is evaluated.
Mono<User> wrong = Mono.just(legacyUserClient.fetch(userId))
    .subscribeOn(Schedulers.boundedElastic());
```

The argument to `Mono.just(...)` is evaluated before `Mono` is created. Thus, `subscribeOn` attached afterward cannot move a call that already occurred onto another scheduler. Use `fromCallable` or `defer` to defer the call:

```java
Mono<User> alsoDeferred = Mono.defer(() ->
    Mono.just(legacyUserClient.fetch(userId))
).subscribeOn(Schedulers.boundedElastic());
```

In case the blocking method may return `null`, `fromCallable` turns a null result into an empty publisher rather than emitting `onNext(null)`. If null carries a specific business meaning, convert it into an explicit result type inside the callable or a subsequent operator.

For blocking operations that return no value, use `Mono.fromRunnable`:

```java
Mono<Void> writeAudit = Mono.fromRunnable(
        () -> legacyAuditClient.write(event)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This Publisher completes when the runnable finishes or emits an error if the call throws an exception. Callers can still compose it using `then`, `thenReturn`, and error-handling operators.

## 3. subscribeOn and publishOn serve different roles

`subscribeOn` controls the scheduler used to subscribe to and execute the source. With a blocking callable, placing `subscribeOn` on the publisher creating the callable clearly expresses isolating the call:

```java
Mono<Record> record = Mono.fromCallable(() -> dao.load(recordId))
    .subscribeOn(Schedulers.boundedElastic());
```

`publishOn` shifts processing of downstream signals from that operator's position onward onto the specified scheduler:

```java
Mono<View> view = recordPublisher
    .publishOn(Schedulers.boundedElastic())
    .map(record -> legacyFormatter.format(record));
```

In this example, `legacyFormatter.format` runs on bounded elastic because it appears after `publishOn`. Operators before that point continue processing on the current scheduler. You can use `publishOn` when shifting a downstream processing segment onto another scheduler; for a blocking call right at the source, `fromCallable(...).subscribeOn(...)` usually expresses the intent more directly.

| Operator | Scope of effect | Common use case |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Subscription process and source execution | Moving a callable or blocking source onto bounded elastic |
| `publishOn(scheduler)` | Downstream operators after its placement | Shifting a processing segment after data has been received |

Do not think `publishOn` and `subscribeOn` are interchangeable in every position. Place the scheduler close to the blocking boundary so readers can easily tell which thread will be held while waiting.

## 4. Thread and queue limits of boundedElastic

Unlike an executor that spawns unbounded threads, bounded elastic limits how many worker threads can be used and how many tasks can queue waiting for execution. When workers are busy, new tasks can wait in the queue up to the configured limit. When the queue limit is exceeded, task submission can be rejected and the pipeline receives an error rather than accumulating unbounded work.

Default limits of the shared scheduler can be adjusted via Reactor configuration and may vary by version or runtime environment. Therefore, check the application's actual configuration instead of treating a default number as a fixed guarantee. Two quantities to observe are:

- **Thread cap:** maximum number of worker threads that can execute blocking tasks concurrently.
- **Queue cap:** number of tasks that can wait across workers before being rejected.

Bounded queues help protect memory, yet do not automatically slow down the producer. This is not Reactive Streams backpressure. If the producer keeps submitting tasks faster than workers finish them, the queue will fill and the system needs an overload-handling policy.

When a scheduler rejects a task due to overload or disposal, an error from scheduling can be propagated down the publisher. Handle that error as an overload or infrastructure failure; do not retry infinitely, as doing so adds further pressure onto the scheduler.

## 5. Limiting concurrency when calling multiple blocking APIs

A pipeline may invoke a blocking API for each element. If `flatMap` is used without an appropriate concurrency limit, it can spawn many inner publishers and submit many tasks to the scheduler. Set a concurrency limit based on the actual capacity of the service and resource pools:

```java
Flux<User> users = userIds.flatMap(
    id -> Mono.fromCallable(() -> legacyUserClient.fetch(id))
        .subscribeOn(Schedulers.boundedElastic()),
    12
);
```

The parameter `12` limits the number of concurrently active inner publishers. When one call completes, `flatMap` can process the next element. This limit avoids flooding the scheduler with thousands of blocking tasks at once.

Choose concurrency according to backend resources. If an HTTP client only has 20 connections, setting concurrency to thousands makes worker threads wait on connections rather than performing I/O. If a database pool has 10 connections, concurrency far higher than 10 only creates extra queueing at the database pool. Consider thread limits, connection pools, service quotas, and downstream latency together.

If output order must be preserved, use `concatMap` to process only one inner publisher at a time, or `flatMapSequential` to run several inner publishers concurrently while emitting results in source order. Preserving order can increase latency when an earlier call is slow; balance ordering requirements against throughput.

## 6. Creating a dedicated scheduler for a resource group

`Schedulers.boundedElastic()` is a shared scheduler. If multiple kinds of blocking systems share it, one slow group of tasks can occupy workers and queues, affecting other groups. When isolation by dependency or dedicated resource limits are needed, you can create a dedicated bounded elastic scheduler:

```java
final class LegacyDatabaseAdapter {
    private final Scheduler legacyDatabaseScheduler =
        Schedulers.newBoundedElastic(
            8,       // Maximum worker threads
            200,     // Max waiting tasks per backing thread
            "legacy-db"
        );

    Mono<Customer> loadCustomer(String customerId) {
        return Mono.fromCallable(
                () -> legacyDatabase.loadCustomer(customerId)
            )
            .subscribeOn(legacyDatabaseScheduler);
    }

    @PreDestroy
    void shutdown() {
        legacyDatabaseScheduler.dispose();
    }
}
```

A dedicated scheduler allows independent limits and thread naming for visibility in logs or thread dumps. It also introduces another resource to manage. The example stores the scheduler as an adapter field, reuses it for calls in the same group, and disposes it when the component stops.

Do not create `newBoundedElastic` per request or per element. That spawns many small schedulers and thread pools, increasing management overhead and making overall limits hard to control. For Reactor's shared scheduler, the application does not dispose it itself.

## 7. Choosing a scheduler by workload characteristics

`boundedElastic` fits blocking calls with wait times, but is not the optimal scheduler for every type of work:

| Scheduler | Characteristics | Suitable workload |
| --- | --- | --- |
| `Schedulers.boundedElastic()` | Bounded workers and queues | Blocking I/O, legacy synchronous libraries |
| `Schedulers.parallel()` | Fixed pool tied to CPU capacity | Short, non-blocking CPU-bound computations |
| `Schedulers.single()` | One sequential worker thread | Work needing serialization on a single worker |
| `Schedulers.immediate()` | Immediate execution on the current thread | No thread switching; do not use to isolate blocking |

Do not move a heavy CPU-bound task onto bounded elastic merely because it can run asynchronously. Computational work should use a scheduler matched to the CPU, while blocking I/O should be isolated so it does not occupy workers meant for CPU processing or the event loop.

## 8. Timeouts and cancellation do not guarantee stopping a blocking API

You can attach a timeout to a publisher wrapping a blocking call:

```java
Mono<Response> response = Mono.fromCallable(
        () -> legacyClient.call(request)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2));
```

If two seconds elapse without a result, downstream receives a timeout error and the subscription is cancelled along the pipeline. However, a reactive timeout does not guarantee the underlying blocking library stops immediately. If the API does not support interruption or its own timeout, the worker thread may remain held until the call returns on its own.

Therefore, configure timeouts directly in the HTTP client, JDBC driver, or corresponding library. If the API supports interruption/cancellation, verify that mechanism works properly with the scheduler and library in use. Do not rely on `.timeout(...)` as the sole safeguard limiting thread occupancy duration.

Cancellation still matters because it prevents the pipeline from forwarding results to a subscriber that has gone away and lets cancellation-aware sources release resources. Yet for a synchronous Java function without cancellation support, cancellation can only stop observing the result at the reactive layer; background work may keep running.

## 9. Handling errors and overload

A blocking call can throw business exceptions, connection errors, client timeouts, or scheduling errors due to scheduler overload. `fromCallable` turns exceptions thrown inside the callable into `onError`, allowing handling via Reactor operators:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> legacyDatabase.loadCustomer(customerId)
    )
    .subscribeOn(legacyDatabaseScheduler)
    .onErrorMap(SQLException.class,
        error -> new CustomerStoreException(customerId, error))
    .onErrorResume(TransientClientException.class, error ->
        fallbackCustomerService.find(customerId)
    );
```

Retry only recoverable errors and operations that are safe to re-execute. Do not automatically retry every scheduler overload error; if many requests retry immediately at once, the system can pile more load onto the already saturated resource. Use bounded retries with backoff and jitter when business rules allow, while limiting incoming concurrency.

When a dedicated scheduler is disposed while new tasks are still being submitted, scheduling can fail. This usually indicates the component lifecycle has ended or late requests arrived. Stop accepting work before disposing the scheduler, and monitor scheduling errors to detect improper shutdown ordering.

## 10. Testing isolation of blocking calls

A test can verify that the callable runs only upon subscribe and executes on a scheduler-managed thread:

```java
AtomicReference<String> threadName = new AtomicReference<>();

Mono<String> work = Mono.fromCallable(() -> {
    threadName.set(Thread.currentThread().getName());
    return "done";
}).subscribeOn(Schedulers.boundedElastic());

assertNull(threadName.get()); // Callable has not run before subscribing.

StepVerifier.create(work)
    .expectNext("done")
    .verifyComplete();

assertNotNull(threadName.get());
assertTrue(threadName.get().contains("boundedElastic"));
```

Thread-name assertions work well for illustrative tests but can depend on thread naming conventions of the Reactor version. In application tests, it is usually better to verify observable behavior, such as confirming the callable has not run before subscription, results/errors propagate properly, concurrency limits are not exceeded, and the scheduler is disposed when the component stops.

Do not use arbitrary `Thread.sleep` calls to wait for workers in tests. Use `StepVerifier`, latches, or proper synchronization primitives. For concurrency-limit tests, create callables with start/finish signals to measure simultaneously active tasks and verify the peak does not exceed the configuration.

## 11. Common implementation mistakes

- Making a blocking call before creating the publisher, e.g. `Mono.just(client.fetch())`; the call already happened before `subscribeOn`.
- Putting a blocking call inside `map` on the event loop or `Schedulers.parallel()`.
- Calling `block()` inside a controller or inside a callback running on the event loop to wait on another publisher.
- Treating `boundedElastic` as an infinite queue and ignoring producer concurrency limits.
- Creating a new scheduler per request instead of reusing a scheduler per lifecycle.
- Setting only a reactive timeout without configuring timeouts on the underlying blocking library.
- Retrying infinitely when the scheduler or downstream service is overloaded.

When reviewing a pipeline integrating synchronous APIs, find the exact line performing blocking work, verify it is deferred until subscription, identify the executing scheduler, and check whether concurrency and queues are bounded. Then verify errors, timeouts, and shutdown to ensure worker threads are not held unexpectedly.

## 12. Process for selecting and configuring execution resources

Start by identifying which APIs are genuinely blocking and what limits the backend resources have. Wrap the call with `Mono.fromCallable` or `Mono.fromRunnable`, then use `subscribeOn(Schedulers.boundedElastic())` to shift the source onto the appropriate worker pool. If a dependency needs separate isolation, create a dedicated bounded elastic scheduler with suitable thread cap and queue cap, reuse it, and dispose it per lifecycle.

Next, bound the number of inner publishers via `flatMap` concurrency or choose `concatMap` when sequentiality is needed. Align this limit with connection pools, quotas, and downstream capacity. Configure timeouts on the blocking client itself, handle overload errors with bounds, and measure queue/thread usage in operations. `boundedElastic` is a bounded isolation zone for synchronous APIs; it protects non-blocking threads when paired with proper load control and lifecycle management.
