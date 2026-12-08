# Boundaries Between Reactive Code and Blocking Code in Hybrid Systems

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` represent asynchronous results and data streams under the `Publisher–Subscriber` contract. Real-world Java applications are rarely 100% reactive: they may use `WebClient` and R2DBC in some places, while still needing to call JDBC, synchronous file libraries, legacy SDKs, or blocking APIs elsewhere.

Hybrid systems can operate reliably if boundaries between reactive and blocking code are explicitly established. The goal is to isolate blocking operations on an appropriate scheduler, bound concurrent work, keep transactions and resources in the right scope, and preserve error, timeout, and cancellation semantics. Simply wrapping a blocking call inside a `Mono` does not magically make that call non-blocking.

## 1. Identify blocking code before composing into a pipeline

A blocking call holds the current thread until the operation completes, times out, or is interrupted according to the API's capabilities. Common examples:

- JDBC and synchronous database libraries.
- `RestTemplate`, synchronous HTTP clients, or remote-service SDKs.
- `Files.readAllBytes`, synchronous file reads, or operations on blocking streams.
- `InputStream.read()`, `Socket.read()`, and APIs waiting on data.
- `Thread.sleep`, `Future.get()`, or `CompletableFuture.join()` when results are not yet ready.
- Legacy libraries using locks or waiting for another thread to finish.

A method returning `Mono<T>` is not guaranteed to be non-blocking. The following example still calls JDBC directly on the thread executing the callback:

```java
Mono<Customer> wrong = Mono.just(jdbcRepository.findById(customerId));
```

Java evaluates the `Mono.just(...)` argument before calling `just`, so `findById` runs immediately during pipeline assembly. If called on a WebFlux event loop, the event loop is blocked.

Even with `map`, a blocking call blocks the thread emitting signals:

```java
Mono<Customer> alsoWrong = customerIds
    .map(jdbcRepository::findById);
```

`map` is a synchronous transformation. It does not move work onto another thread by itself.

## 2. Create lazy adapters with fromCallable and subscribeOn

For a blocking call returning a single value, use `Mono.fromCallable` to defer execution until subscription. Then use `subscribeOn` to run the source on a scheduler designed for blocking work:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> jdbcRepository.findById(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` invokes the repository only upon subscription. `subscribeOn` shifts source subscription and the JDBC call onto bounded elastic, keeping the event loop free from waiting on the synchronous database.

This boundary can be encapsulated in a dedicated adapter:

```java
final class BlockingCustomerAdapter {
    private final JdbcCustomerRepository repository;
    private final Scheduler blockingScheduler;

    BlockingCustomerAdapter(
            JdbcCustomerRepository repository,
            Scheduler blockingScheduler) {
        this.repository = repository;
        this.blockingScheduler = blockingScheduler;
    }

    Mono<Customer> findById(String id) {
        return Mono.fromCallable(() -> repository.findById(id))
            .subscribeOn(blockingScheduler);
    }
}
```

Controllers and services above see only `Mono<Customer>`. JDBC and scheduler details stay inside the adapter, preventing the rest of the application from having to decide threading for each call.

If the blocking call can return `null`, `Mono.fromCallable` completes empty. Define the business meaning of an empty result clearly; if a missing record must signal not found, use `switchIfEmpty` to convert it into a domain error.

## 3. Choose the right scheduler for each kind of work

Reactor provides several common schedulers:

| Scheduler | Purpose | Use For |
|---|---|---|
| `Schedulers.boundedElastic()` | Pool with bounded threads and task queue | Integrating blocking APIs or legacy libraries |
| `Schedulers.parallel()` | Fixed thread pool aimed at non-blocking CPU-bound work | Independent computations, short data processing |
| `Schedulers.single()` | A single shared thread | Short, sequential, non-blocking tasks |
| `Schedulers.immediate()` | Executes on the calling thread | Cases requiring direct execution |

Do not run JDBC, `InputStream.read()`, or blocking SDKs on `parallel`. Parallel threads are shared across pipelines; one long blocking call can starve CPU tasks of threads.

Normally, use Reactor's shared bounded elastic scheduler for blocking calls. Create a separate scheduler only when a distinct limit or isolation zone is needed, and the owning component must dispose of it on shutdown. Never create a new scheduler per request or per element.

## 4. Wrap a multi-element blocking stream

If a legacy library returns an already-loaded collection, use `Flux.defer` to postpone fetching:

```java
Flux<Customer> customers = Flux.defer(() ->
        Flux.fromIterable(legacyRepository.loadAll())
    )
    .subscribeOn(Schedulers.boundedElastic());
```

The `loadAll()` call runs at subscription time on bounded elastic. However, this method still loads the whole collection into memory before emitting the first element. For large datasets, this is not efficient streaming.

If the library provides a blocking cursor or iterator, manage its lifecycle and close it on complete, error, or cancel:

```java
Flux<Customer> customers = Flux.using(
        legacyRepository::openCursor,
        cursor -> Flux.fromIterable(cursor),
        CustomerCursor::close
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This example assumes `CustomerCursor` implements `Iterable<Customer>` and synchronous `close()`. `using` creates the cursor on subscription and cleans up when the stream finishes. Because reading the iterator may block, source subscription is placed on bounded elastic.

For real cursors, verify how the library implements `hasNext()`/`next()`, how cancellation is observed, and whether a read can stop mid-call. If the cursor offers an asynchronous read API or native publisher, prefer an official non-blocking adapter.

## 5. Bound concurrency when multiple requests call blocking code

`flatMap` can invoke multiple adapters concurrently. The concurrency parameter limits how many inner `Publisher`s are active within a single subscription:

```java
Flux<Customer> customers = customerIds
    .flatMap(
        id -> blockingCustomerAdapter.findById(id),
        8
    );
```

At most eight inner calls are subscribed concurrently by this operator. That prevents launching thousands of simultaneous JDBC calls within one pipeline.

However, this limit applies per subscription. If 100 requests execute the pipeline simultaneously with concurrency 8 each, total concurrent calls can still reach around 800. Therefore, coordinate:

- `flatMap` concurrency within each pipeline.
- Thread and queue limits on the scheduler.
- JDBC connection pool size.
- Pending acquire limits and timeouts on the pool.
- Application-level bulkheads or admission control when global load limits are needed.

If processing order must be preserved, consider `concatMap` instead of `flatMap`; in return, only one inner `Publisher` runs at a time within that operator.

## 6. Do not add queues to hide overload

Bounded elastic has caps on threads and queued tasks. Once all threads are busy and the queue is full, the scheduler may reject tasks. That is an overload signal to handle, not a reason to create more schedulers or unbounded queues.

Warning signs to monitor:

- Rising task wait times on bounded elastic.
- Many pending acquisitions in the JDBC connection pool.
- Rising request timeouts even while the database remains healthy.
- Continuously growing heap or queued task counts.
- `RejectedExecutionException` appearing when the scheduler saturates.

If queues grow continuously, shed incoming requests, reduce concurrency, optimize processing time, or scale dependencies within allowable limits. Enlarging queues only prolongs backlogs and worsens latency.

## 7. Keep blocking transactions within one execution boundary

A JDBC transaction is typically bound to the thread or connection assigned by the transaction manager. Do not start a transaction on one thread and hop individual database steps across other schedulers if the transaction manager is imperative and depends on `ThreadLocal`.

Run all synchronous work belonging to the transaction inside a single callable:

```java
Mono<Order> createOrder(CreateOrder command) {
    return Mono.fromCallable(() -> transactionTemplate.execute(status -> {
            Order order = jdbcOrderRepository.insert(command);
            jdbcInventoryRepository.reserve(order.items());
            jdbcAuditRepository.recordCreated(order.id());
            return order;
        }))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`TransactionTemplate` opens, commits, or rolls back the transaction around the synchronous callback. JDBC calls inside that callback execute within the same transaction and thread boundary.

Avoid doing this:

```java
// Unsafe with thread-bound imperative transaction managers.
Mono<Order> order = Mono.fromCallable(() -> jdbcOrderRepository.insert(command))
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .flatMap(saved -> Mono.fromCallable(() ->
        jdbcAuditRepository.recordCreated(saved.id())
    ));
```

The two operations may run on different threads and no longer participate in the intended imperative transaction. If you need reactive transactions spanning a pipeline, use a reactive driver and reactive transaction manager such as R2DBC. Never mix blocking JDBC with a reactive transaction manager expecting `ThreadLocal` to stay intact.

## 8. ThreadLocal, MDC, and Reactor Context

Many legacy libraries store transactions, security principals, or MDC in `ThreadLocal`. In reactive pipelines, execution can switch threads; `ThreadLocal` values do not automatically follow the subscription.

Reactor Context provides metadata bound to the subscription:

```java
Mono<String> userName = Mono.deferContextual(context ->
    Mono.just(context.get("userName"))
);

Mono<String> request = userName
    .contextWrite(context -> context.put("userName", "minh"));
```

`deferContextual` reads data from the subscription's Context. Context is not `ThreadLocal`; Reactor propagates it across compatible operators.

When calling a blocking library that requires `ThreadLocal`, use an explicitly configured context propagation mechanism or set/restore the context inside the adapter. Do not read `ThreadLocal` on one thread and assume the value persists after `publishOn` or `subscribeOn`.

For imperative transactions, the safe approach is normally executing the entire transaction inside a single blocking callback as in the `TransactionTemplate` example. For logging, use MDC/context propagation integrations matching your framework version; always restore values after the callback finishes to avoid leaking context across tasks sharing threads.

## 9. Reactive timeouts do not necessarily stop blocking calls

You can wrap an adapter with a reactive timeout:

```java
Mono<Customer> customer = blockingCustomerAdapter.findById(customerId)
    .timeout(Duration.ofSeconds(2));
```

After two seconds, `timeout` emits an error and cancels the upstream subscription. However, cancellation cannot guarantee that an active JDBC or blocking SDK call stops immediately. If the library does not support interruption/cancellation, the task may keep holding a bounded elastic thread and connection until the operation itself finishes.

Therefore, configure timeouts at the real blocking layer:

- JDBC query timeouts or driver socket/network timeouts.
- Pool connection acquisition timeouts.
- Synchronous HTTP client read/connect timeouts.
- SDK or file/network API timeouts where supported.
- Overall deadlines in the reactive pipeline so callers do not wait too long.

Reactive timeouts protect the caller's wait time; dependency timeouts protect the resources executing the work. Both are needed when blocking operations can stall.

## 10. Retries are safe only when side effects are repeatable

If a callable performs writes, retries can re-invoke the operation after a timeout or error. A timeout does not prove the database did not commit. A write might succeed while the response gets lost, causing a retry to create duplicate records.

```java
Mono<Receipt> receipt = Mono.fromCallable(() ->
        transactionTemplate.execute(status ->
            jdbcRepository.createReceipt(command, command.idempotencyKey())
        )
    )
    .subscribeOn(Schedulers.boundedElastic())
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(this::isTransientDatabaseFailure)
    );
```

This example is safe only if the repository guarantees idempotency via a stable key or unique constraint and `isTransientDatabaseFailure` excludes unrecoverable business errors. Never retry every `RuntimeException` or validation error.

Retries also require total time bounds and coordination with pool/driver timeouts. If a database is already saturated, aggressive retries make things worse; backoff and jitter help spread load but do not replace admission control.

## 11. Place architectural boundaries at adapters

In hybrid systems, let domain/application services depend on ports with clear contracts. Adapters decide whether the underlying technology is blocking or reactive:

```text
WebFlux Controller
       |
       v
Application Service (Mono/Flux)
       |
       v
Port / Adapter interface
       |
       +---- Reactive adapter: WebClient / R2DBC
       |
       +---- Blocking adapter: JDBC / legacy SDK
                         |
                         v
                fromCallable + boundedElastic
```

Example application-layer interface:

```java
interface CustomerGateway {
    Mono<Customer> findById(String id);
}
```

A reactive adapter can use `WebClient` or R2DBC. A blocking adapter can use JDBC and wrap the call in `Mono.fromCallable(...).subscribeOn(boundedElastic)`. The application service uses only `Mono<Customer>` and stays unaware of scheduler details.

If a project wants the domain layer completely free of Reactor dependencies, keep ports as synchronous domain interfaces or neutral types and place reactive adapters at the application boundary. This choice depends on architecture and how widely Reactor is accepted in the application layer; what matters is keeping schedulers and thread details out of domain logic.

## 12. Integrating blocking callers at the edge of the application

Sometimes an imperative component must call a reactive API. You can block at a controlled synchronous edge, such as a command-line runner or an imperative batch job:

```java
Report report = reportService.generate()
    .block(Duration.ofSeconds(10));
```

Use this only at imperative edges where a thread is allowed to wait and a deadline is set. Never call `block()` inside a WebFlux controller, event loop, `map`/`flatMap` callback, or scheduler thread reserved for non-blocking work.

If the calling component can evolve its API, returning `Mono<Report>` is better so the caller can continue composition. A single deliberate `block()` at an edge may be acceptable; scattered `block()` calls inside a pipeline destroy reactive benefits and make timeouts/cancellation hard to coordinate.

## 13. Testing the blocking/reactive boundary

Tests should verify values, execution threads, concurrency bounds, and error or cancellation behavior.

### Testing lazy adapters

```java
AtomicInteger calls = new AtomicInteger();

Mono<String> result = Mono.fromCallable(() -> {
    calls.incrementAndGet();
    return "ok";
}).subscribeOn(Schedulers.boundedElastic());

assertEquals(0, calls.get());

StepVerifier.create(result)
    .expectNext("ok")
    .verifyComplete();

assertEquals(1, calls.get());
```

The assertion before subscription verifies the call was deferred. `StepVerifier` subscribes and checks the result; afterward the counter confirms the callable ran exactly once.

### Testing concurrency limits

You can track active task counts and the maximum observed concurrency to verify `flatMap` does not exceed the operator's limit. Tests should use latches or controllable sources to avoid flaky timing dependencies.

### Testing that blocking calls never run on event loops

BlockHound can detect many blocking operations running on threads marked non-blocking. Install it in suitable integration tests to verify blocking adapters offload to bounded elastic. BlockHound does not replace testing driver timeouts or real cancellation behavior of underlying libraries.

### Testing cancellation and cleanup

For blocking cursors, streams, or resources, tests should cancel subscriptions and verify resources are closed. Use `using` for synchronous cleanup or `usingWhen` for asynchronous cleanup. If a blocking operation cannot stop immediately, tests must verify it has its own timeout and does not hold resources indefinitely.

## 14. Common mistakes in hybrid systems

| Mistake | Consequence | Fix |
|---|---|---|
| `Mono.just(blockingCall())` | Call executes at assembly and may block the event loop | Use `fromCallable` and `subscribeOn(boundedElastic)` |
| Putting blocking calls in `map` | Blocks the thread emitting signals | Wrap in a blocking inner `Publisher` with an appropriate scheduler |
| Running JDBC on `parallel` | Occupies shared CPU/non-blocking threads | Use bounded elastic or a dedicated blocking executor |
| Unbounded `flatMap` | Launches too many concurrent blocking calls | Bound concurrency and coordinate global pool/bulkhead limits |
| Creating a scheduler per request | Increases threads, queues, and lifecycle leaks | Reuse schedulers with explicit owners |
| Switching threads mid-JDBC transaction | Loses imperative transaction context | Keep the entire transaction inside one blocking callback |
| Relying on `ThreadLocal` across scheduler hops | Lost or mixed context across requests | Use Reactor Context or explicit context propagation |
| Using only reactive timeouts | Blocking callables may keep running | Configure driver/SDK timeouts alongside pipeline deadlines |
| Retrying non-idempotent writes | Can cause duplicate side effects | Use idempotency keys and filtered/bounded retries |
| Calling `block()` in reactive controllers | Blocks the event loop and lowers throughput | Return a `Publisher` for the framework to subscribe |

## 15. Checklist for designing reactive/blocking boundaries

Before integrating a synchronous library, verify:

1. Which calls genuinely block and how long can they run?
2. Is there an official reactive or non-blocking API alternative?
3. If blocking is unavoidable, is the call deferred with `fromCallable`/`defer`?
4. Does it run on bounded elastic or a managed blocking executor?
5. Do per-request concurrency and global limits align with the connection pool?
6. Is the imperative transaction contained inside a single callback/thread scope?
7. How are `ThreadLocal`/MDC/security contexts propagated across the boundary?
8. Does the pipeline timeout pair with real driver/SDK timeouts?
9. Does cancellation stop the task itself or only stop the caller from waiting?
10. Are retries safe with respect to side effects and guarded by idempotency keys?
11. Do resources like cursors, streams, and connections clean up on complete/error/cancel?
12. Do tests verify lazy execution, concurrency, proper threads, timeouts, and cleanup?

Hybrid systems do not need to convert every library to reactive overnight. Isolate blocking code inside adapters, defer calls with `fromCallable` or `defer`, execute on bounded elastic, bound concurrency, and keep imperative transactions inside a single synchronous scope. Combining pipeline and dependency timeouts, idempotent retries, and lifecycle-bound cleanup allows reactive and blocking parts to cooperate safely without blocking the event loop.
