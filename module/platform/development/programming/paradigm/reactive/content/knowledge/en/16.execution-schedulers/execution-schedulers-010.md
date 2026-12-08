# Risks of Self-Wait, Deadlock, and Blocking the Event Loop

A reactive pipeline can appear asynchronous at its interface while still getting blocked by how a piece of code waits for a result. Calls such as `block()`, `Future.get()`, `join()`, `CountDownLatch.await()`, or synchronous I/O operations can hold a worker while the work needed to complete is waiting for that very same worker. On an event loop, a single blocking call can also slow down many connections at once.

In the `REACTIVE_PROGRAMMING` module, learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, along with `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on identifying three closely related risks: *self-wait*, *deadlock*, and *event-loop blocking*. The goal is to keep work within the same reactive chain, place blocking operations on the right scheduler, and allow subscription cancellation to propagate to the source.

## 1. Why can a waiting call break a reactive pipeline?

Reactive Streams delivers data signals via `onNext`, terminal signals via `onComplete` or `onError`, and data demand via `request(n)`. Operators coordinate these signals without requiring the application to block threads waiting for results.

When `block()` or `get()` is called inside a pipeline, the executing thread must halt until the result is ready. If the work producing that result needs to run on the same scheduler while no free worker remains, the system can fall into a self-wait condition.

Example of a processing step that already has a publisher:

```java
Mono<Profile> profile = profileClient.findById(id);

Mono<ProfileView> view = profile
    .map(this::toView);
```

The pipeline above describes an asynchronous relationship. A subscriber subscribes to `view`, and Reactor coordinates fetching the profile and passing the result through `map`.

If a publisher is turned into a synchronous call inside a callback:

```java
Mono<ProfileView> unsafe = Mono.just(id)
    .map(profileId -> profileClient.findById(profileId).block())
    .map(this::toView);
```

`block()` creates a separate subscription to the inner publisher and holds the thread running `map` until that subscription yields a result. This breaks the non-blocking nature of the pipeline, detaches inner work from outer demand and lifecycle, and can fail immediately if the current thread is marked as non-blocking.

## 2. Distinguishing self-wait, deadlock, and event-loop blocking

The three phenomena are related but not synonymous.

| Phenomenon | What happens | Common consequence |
|---|---|---|
| Self-wait | A task waits for a result from work it launched or while holding the condition needed for that work to run. | The worker is held while the result cannot be produced. |
| Deadlock | Two or more tasks hold resources or wait on conditions in a closed cycle. | No task in the waiting cycle can proceed. |
| Thread starvation | Available workers are all occupied by waiting or overly long-running tasks. | New tasks sit in queues even without an explicit circular lock. |
| Event-loop blocking | A callback on the event loop performs blocking or overly long work. | Many channels/connections sharing the event loop stall. |

### Self-wait on a single-worker scheduler

Suppose a scheduler has only one worker. A parent task runs on that worker, then subscribes to a child task on the same scheduler and waits for the child result using `block()`:

```text
Scheduler with only one worker

Worker 1: [ running parent task ------------- waiting for child result ]
Queue:                                       [ child task ]

Child task can only run when Worker 1 is free.
Worker 1 is only free when parent task finishes.
Parent task only finishes when child task completes.
```

There is no second worker to execute the child task. This is a self-wait that can lead to deadlock or timeout.

### Deadlock from multiple locks

A classic deadlock occurs when task A holds lock X and waits for lock Y, while task B holds lock Y and waits for lock X. Even when a pipeline uses `Mono` or `Flux`, `synchronized` blocks, `Lock.lock()`, or blocking APIs can still create such wait cycles. Reactive programming does not automatically eliminate deadlocks at the shared-resource layer.

### Blocked event loop

In a server like Reactor Netty, an event loop typically serves many channels. If one handler calls synchronous JDBC or `block()`, the event-loop thread stops processing other events while waiting. One slow request can raise latency for many unrelated requests.

```text
Event loop E1 serving Channel A, B, C

Channel A -> handler -> synchronous JDBC call -> waits 800 ms
                         |
                         +-- E1 is held

Channel B -> data is ready but not yet processed
Channel C -> data is ready but not yet processed
```

The issue is not just that request A is slow. B and C must also wait because they share the event loop.

## 3. Reactor protects certain non-blocking threads

Reactor marks certain scheduler threads as non-blocking. Blocking methods such as `block()`, `blockFirst()`, and `blockLast()` are checked when invoked on these threads; if an invalid call is detected, Reactor throws `IllegalStateException` with a message stating that blocking operations are not supported on the current thread.

Common schedulers serve different roles:

| Scheduler | Primary purpose | Note |
|---|---|---|
| `Schedulers.parallel()` | Short, non-blocking CPU-bound computations. | Workers are marked non-blocking; do not call `block()` or synchronous I/O. |
| `Schedulers.single()` | Sequential work on one worker. | One slow task can delay every other task on that scheduler. |
| `Schedulers.boundedElastic()` | Integrating blocking APIs like JDBC, file I/O, or synchronous libraries. | Has thread and queue limits; not meant for spawning unbounded blocking tasks. |
| `Schedulers.immediate()` | Immediate execution on the current thread. | Does not switch threads and does not make blocking operations safe. |

The Reactor Netty event loop is also a non-blocking environment. It should not be used to run blocking calls like synchronous JDBC queries, `Thread.sleep()`, or waiting on `Future.get()`.

Just because Reactor did not detect a call does not mean it is safe. For example, `Future.get()` or `CountDownLatch.await()` can block a thread without passing through the `block()` guard. Evaluate the nature of the operation rather than relying only on whether an exception is thrown.

## 4. Self-wait example on a bounded scheduler

A single-worker scheduler clearly illustrates a parent task waiting on a child task in the same queue:

```java
Scheduler oneWorker = Schedulers.newBoundedElastic(
    1,      // only one worker
    100,    // pending task limit
    "one-worker"
);

Mono<String> child = Mono.fromCallable(() -> "child result")
    .subscribeOn(oneWorker);

Mono<String> parent = Mono.fromCallable(() -> child.block())
    .subscribeOn(oneWorker);

// Do not run this combination in application code:
// parent.block(Duration.ofSeconds(1));
```

The `parent` task occupies the sole worker and calls `child.block()`. The `child` publisher is subscribed on the same scheduler, yet the sole worker is busy waiting. With no other worker to run `child`, the parent task can never receive the result. Placing a timeout on the outer call in the example only prevents waiting forever during experimentation; timeouts do not fix a self-wait design.

The right approach is composing the inner publisher with an operator:

```java
Mono<String> safe = Mono.fromCallable(this::createParentInput)
    .subscribeOn(oneWorker)
    .flatMap(input -> childFor(input));
```

In real code, `childFor(input)` returns a publisher and does not call `block()`. Reactor can coordinate subscriptions and signals across steps without holding a parent worker while waiting on a child worker.

When using an application-created scheduler, dispose it during the corresponding shutdown lifecycle:

```java
oneWorker.dispose();
```

Do not dispose global Reactor-managed schedulers like `Schedulers.parallel()` or `Schedulers.boundedElastic()` merely because one pipeline finishes.

## 5. Keeping work in the same chain with `flatMap`

If a step returns a `Mono` or `Flux`, use composition operators instead of nested `block()` or `subscribe()` calls.

Avoid:

```java
Mono<OrderView> unsafe = orderService.findById(orderId)
    .map(order -> {
        Customer customer = customerService
            .findById(order.customerId())
            .block();

        return new OrderView(order, customer);
    });
```

Prefer:

```java
Mono<OrderView> safe = orderService.findById(orderId)
    .flatMap(order -> customerService
        .findById(order.customerId())
        .map(customer -> new OrderView(order, customer))
    );
```

`flatMap` subscribes to the inner publisher and merges results into the pipeline. Errors from the inner publisher follow the `onError` branch, cancellation propagates down to the inner subscription, and no thread needs to be held just waiting for the result.

If many source elements invoke an inner publisher, limit concurrency when the target service has finite capacity:

```java
Flux<CustomerView> views = customerIds.flatMap(
    customerService::findById,
    12, // maximum active inner publishers
    4   // prefetch from each inner publisher
);
```

Concurrency limits active calls. It does not turn a blocking API into a non-blocking API; if `customerService.findById` executes synchronous JDBC, that call still belongs on a scheduler meant for blocking work.

## 6. Moving blocking APIs onto `boundedElastic`

An application may need to integrate legacy libraries that only provide synchronous APIs. Defer that call until subscribe and execute it on `boundedElastic`.

```java
Mono<LegacyProfile> findProfile(String id) {
    return Mono.fromCallable(() -> legacyProfileDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` defers calling `legacyProfileDao.findById` until subscription. `subscribeOn(boundedElastic())` moves subscription and callable execution onto a scheduler suited for blocking tasks.

Afterward, the result can continue through reactive operators:

```java
Mono<ProfileView> view = findProfile(id)
    .flatMap(profile -> permissionService.load(profile.userId())
        .map(permission -> new ProfileView(profile, permission))
    );
```

If `permissionService` also uses a blocking API, its adapter must move its blocking call onto an appropriate scheduler itself. Do not assume one `subscribeOn` on one source automatically makes every blocking operation in any branch safe.

### Why doesn't `Mono.just` solve blocking?

```java
// The DAO call runs immediately when this expression is constructed.
Mono<LegacyProfile> unsafe = Mono.just(
    legacyProfileDao.findById(id)
);
```

`legacyProfileDao.findById(id)` executes before `Mono.just` receives a value. Adding `publishOn` afterward cannot retroactively move an already-executed call onto another scheduler.

```java
// The DAO call is deferred until subscription.
Mono<LegacyProfile> safe = Mono.fromCallable(
    () -> legacyProfileDao.findById(id)
).subscribeOn(Schedulers.boundedElastic());
```

If a blocking method returns a collection, you can use `fromCallable` to fetch the collection on `boundedElastic`, then convert it to a `Flux`:

```java
Flux<LegacyRecord> records = Mono.fromCallable(
        () -> legacyDao.loadAllRecords()
    )
    .subscribeOn(Schedulers.boundedElastic())
    .flatMapMany(Flux::fromIterable);
```

Note that this example still loads the entire collection into memory. For large datasets, use a paginated API or lifecycle-managed cursor instead of reading everything at once.

## 7. `subscribeOn` and `publishOn` are not interchangeable

These two operators control execution venue at different boundaries.

- `subscribeOn` affects subscribing to the upstream source and is commonly used to shift blocking source calls onto another scheduler.
- `publishOn` shifts processing of downstream signals after the operator's placement onto the chosen scheduler.

Example:

```java
Mono<Result> pipeline = Mono.fromCallable(this::blockingLookup)
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::cpuIntensiveTransform);
```

`blockingLookup` runs on `boundedElastic`. After the `publishOn` boundary, the CPU-bound transformation runs on `parallel`.

Placing `publishOn` after a blocking call does not protect that call:

```java
Mono<Result> unsafe = Mono.fromCallable(this::blockingLookup)
    .publishOn(Schedulers.boundedElastic());
```

The callable source can execute during subscription on the current thread; `publishOn` shifts signals after itself, rather than moving source execution backward onto the scheduler. For blocking sources, use `subscribeOn` right on the source adapter.

A pipeline can have multiple `publishOn` calls to place execution boundaries for different stages. Avoid adding schedulers just to "make it more reactive"; each boundary can add queues, prefetch, and thread-handoff overhead.

## 8. Blocking the event loop with synchronous APIs

In a WebFlux application, controllers or handlers typically return `Mono`/`Flux` so the server sends data when ready. If a handler invokes a synchronous API directly, the event loop can be held for the entire wait.

Avoid:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> getProfile(@PathVariable String id) {
    Profile profile = jdbcProfileDao.findById(id); // blocks on event loop
    return Mono.just(profile);
}
```

Move the blocking operation into an adapter:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> getProfile(@PathVariable String id) {
    return Mono.fromCallable(() -> jdbcProfileDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Better yet, if suitable reactive drivers such as R2DBC or reactive HTTP clients exist, use the non-blocking API directly and keep the pipeline non-blocking:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> getProfile(@PathVariable String id) {
    return reactiveProfileRepository.findById(id);
}
```

Do not move the entire handler onto `boundedElastic` just to hide one blocking call. Isolate legacy boundaries and use non-blocking drivers where appropriate. When most processing is reactive, keeping the event loop free lets the server handle more connections with fewer threads.

## 9. Operations that easily block without calling `block()`

Risk does not come only from Reactor APIs. Any synchronous operation waiting on I/O, locks, or another task can occupy a worker.

| Operation | Why it is dangerous | How to handle |
|---|---|---|
| `Future.get()` / `CompletableFuture.join()` | Waits for completion on the current thread. | Use `Mono.fromFuture` or convert the future to a publisher and compose with operators. |
| `CountDownLatch.await()` | Waits for another thread to count the latch down to 0. | Compose asynchronous signals; avoid waiting inside callbacks. |
| `Thread.sleep()` | Holds the worker while sleeping. | Use `Mono.delay` or an appropriate timer. |
| Synchronous JDBC/JPA | Waits on I/O and connections. | Use reactive drivers or `fromCallable` adapters on `boundedElastic`. |
| Synchronous HTTP clients | Waits on network responses. | Use WebClient or blocking adapters on `boundedElastic`. |
| `InputStream.read()` / `Files.readAllBytes()` | Can wait on I/O and load large data. | Use async/reactive APIs or isolate on `boundedElastic`, reading in chunks. |
| Contended `Lock.lock()` / `synchronized` blocks | Can wait for another thread to release the lock. | Reduce shared mutable sections, use thread-safe structures, or serialize with operators. |
| Long CPU calculations | Does not wait on I/O but monopolizes the worker too long. | Split work into chunks or use a CPU-bound scheduler with bounded concurrency. |

`Mono.fromFuture(future)` allows composing an existing `CompletableFuture` into a pipeline without calling `join()`. If a separate future must be created per subscription, use the corresponding supplier overload to avoid unintentionally sharing an already-completed or cancelled future.

Example using `Mono.delay` instead of `Thread.sleep`:

```java
Mono<String> delayed = Mono.delay(Duration.ofSeconds(1))
    .thenReturn("ready");
```

`Mono.delay` schedules signal emission after the specified duration; it does not hold a thread asleep during the wait.

## 10. Why can't backpressure rescue a blocked thread?

Backpressure limits how many elements a publisher may emit based on demand. It cannot free a worker stuck inside `block()`, `get()`, or synchronous I/O.

For instance, a subscriber requests one element at a time. If the callback handling the first element executes synchronous JDBC for 2 seconds on the event loop, demand is still respected yet the event loop remains held for 2 seconds. Other channels sharing that event loop are affected as well.

Similarly, `limitRate`, `onBackpressureBuffer`, or bounding `flatMap` concurrency does not turn a blocking operation into a non-blocking one. Those operators regulate data volume or active work; the scheduler and source API determine whether a thread is held while waiting.

When using a blocking adapter, combine:

- Moving the call onto `boundedElastic`.
- Limiting concurrency so too many simultaneous calls are not created.
- Setting appropriate I/O timeouts.
- Ensuring cancellation reaches the source API if the API supports cancellation.
- Monitoring wait times, active workers, and queues.

## 11. Timeouts and cancellation do not automatically fix a blocking design

`timeout(Duration)` can emit an error when a source fails to emit within a deadline. It is useful for bounding how long a publisher waits, yet does not guarantee an underlying blocking call has stopped immediately.

Example:

```java
Mono<LegacyResult> result = Mono.fromCallable(
        () -> legacyClient.call()
    )
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2));
```

When timeout triggers, Reactor cancels the upstream subscription. However, a blocking library might not support interruption or cancellation, so the thread may keep running until the call returns or the library's internal timeout fires. Configure timeouts on the HTTP client, JDBC driver, or blocking API itself whenever possible.

Cancellation is a cooperative signal. Sources need mechanisms to stop work and release resources when a subscription is cancelled. Do not treat `timeout` as a replacement for socket, query, or connection-pool timeouts.

## 12. Safe design pattern for a pipeline with both blocking and reactive steps

A system may use reactive drivers for most operations yet still need to call a legacy library to look up data. Isolate the synchronous call into a small adapter, then compose that adapter with the reactive part.

```java
Mono<LegacyCustomer> findLegacyCustomer(String customerId) {
    return Mono.fromCallable(() -> legacyCustomerDao.find(customerId))
        .subscribeOn(Schedulers.boundedElastic());
}

Mono<OrderView> loadOrderView(String orderId) {
    return reactiveOrderRepository.findById(orderId)
        .flatMap(order -> findLegacyCustomer(order.customerId())
            .map(customer -> new OrderView(order, customer))
        )
        .timeout(Duration.ofSeconds(3));
}
```

In this design:

1. Adapter `findLegacyCustomer` owns the blocking boundary and moves the call onto `boundedElastic`.
2. The reactive repository keeps using its non-blocking API.
3. `flatMap` chains the two steps without blocking a thread waiting for the result.
4. `timeout` bounds waiting at the pipeline level; the adapter and legacy library still need their own timeouts if supported.

If the endpoint is cancelled, cancellation can travel through the composed publisher to the source. Whether the legacy call actually stops depends on the DAO API and driver used.

## 13. Testing to detect blocking and self-wait

Do not write tests that can deadlock indefinitely. Design tests with finite timeouts and check schedulers or thread names at necessary boundaries.

### Verifying a blocking adapter runs on the right scheduler

```java
Mono<String> adapter = Mono.fromCallable(() ->
        Thread.currentThread().getName()
    )
    .subscribeOn(Schedulers.boundedElastic());

StepVerifier.create(adapter)
    .assertNext(threadName ->
        assertTrue(threadName.startsWith("boundedElastic-"))
    )
    .verifyComplete();
```

Thread names can differ across Reactor versions or scheduler configurations; in real projects, prefer checking behavior and injecting the scheduler into the adapter when deterministic testing is needed.

### Verifying a pipeline composes publishers without blocking

```java
Mono<String> child = Mono.just("child");

Mono<String> composed = Mono.just("parent")
    .flatMap(ignored -> child.map(value -> "result: " + value));

StepVerifier.create(composed)
    .expectNext("result: child")
    .verifyComplete();
```

This test verifies that the inner publisher is composed into the pipeline and results are propagated via reactive signals.

### Setting finite timeouts on tests with waiting risks

```java
StepVerifier.create(pipeline)
    .expectNextCount(1)
    .verifyComplete(Duration.ofSeconds(2));
```

Timeouts ensure a test fails instead of hanging forever. However, a test timeout only shows that the pipeline did not finish on time; it does not by itself diagnose whether the cause is a deadlock, a source not emitting, or an overloaded scheduler. Supplement with thread, log, and source-state inspection for diagnosis.

### Verifying no blocking API is used on a non-blocking scheduler

You can write tests confirming code does not call `block()` by keeping APIs reactive and verifying results with `StepVerifier`. For integrated code, Reactor may throw `IllegalStateException` if `block()` is invoked on a non-blocking thread. Do not rely solely on this guard because many other blocking APIs are not caught by it.

## 14. Diagnosing when an application shows signs of stalling

When throughput drops, latency rises, or requests hang, inspect both threads and pipelines:

1. **Take a thread dump:** look for event loops or workers in `WAITING`, `TIMED_WAITING`, or held inside JDBC calls, sockets, `Future.get`, `LockSupport.park`, or `CountDownLatch.await`.
2. **Identify the scheduler:** check whether threads belong to `reactor-http-nio`, `parallel`, `single`, `boundedElastic`, or a custom executor.
3. **Locate blocking calls:** check for `block`, `get`, `join`, `await`, `sleep`, synchronous JDBC/JPA, and synchronous HTTP clients.
4. **Check for wait cycles:** does a waiting task need to run on the same scheduler or acquire the same lock currently held by the thread?
5. **Measure queues and concurrency:** are busy worker counts, waiting tasks, queue lengths, and execution times increasing?
6. **Verify cancellation:** when clients disconnect or time out, do sources and background tasks stop?

A blocked event loop typically manifests as many unrelated requests experiencing rising latency simultaneously. Thread dumps may reveal the same event-loop thread sitting inside a synchronous call. Thread starvation on `boundedElastic` typically shows all workers busy, growing queues, and long wait times for new tasks. Lock-based deadlocks show chains of threads waiting on each other in monitors or locks.

Do not conclude deadlock merely from one hanging request. A source might simply not have emitted data yet or might be waiting on slow I/O. Cross-reference thread dumps, logs, metrics, and subscription states.

## 15. Checklist to avoid self-wait and event-loop blocking

- Never call `block()`, `blockFirst()`, or `blockLast()` inside a pipeline or on an event loop.
- Never call `Future.get()`, `join()`, `CountDownLatch.await()`, or `Thread.sleep()` inside reactive callbacks.
- Use `flatMap`, `concatMap`, or appropriate operators to compose inner publishers.
- Use `Mono.fromCallable`/`Flux.defer` to defer blocking calls until subscription.
- Place blocking adapters on `Schedulers.boundedElastic()`; do not place `publishOn` after a call as a late fix.
- Use `Schedulers.parallel()` for short, non-blocking CPU-bound work.
- Do not assume `boundedElastic` has unlimited resources; bound concurrency and configure timeouts.
- Prefer reactive drivers and clients over synchronous APIs on the event loop.
- Avoid nested `subscribe()` calls that spawn work detached from the pipeline's lifecycle.
- Verify whether cancellation stops the source and releases resources.
- Use finite timeouts in tests and inspect thread dumps when diagnosing stalls.

A reactive pipeline retains its benefits when asynchronous steps stay represented as publishers and composed via operators. When a blocking library must be used, isolate the call inside an adapter with a clear scheduler boundary. This organization prevents workers from waiting on work they themselves are holding back, keeps the event loop free to serve other connections, and lets cancellation, errors, and backpressure keep functioning within the same processing chain.
