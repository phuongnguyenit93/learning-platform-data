# Synchronous Cleanup vs. Asynchronous Cleanup

A reactive pipeline often uses resources with finite lifecycles: files, sockets, sessions, connections, cursors, transactions, or handles issued by external libraries. When work completes, fails, or is cancelled, the resource must be properly released. In synchronous Java, we usually use `try-with-resources` or `finally`. In Reactor, the lifecycle of work is tied to the subscription, so cleanup must also be tied to the publisher's termination signals.

There are two main styles of cleanup. **Synchronous cleanup** performs the release immediately via a regular call, such as `close()` or `dispose()`. **Asynchronous cleanup** returns a publisher describing how to close the resource, roll back a transaction, or send a release command over I/O. Reactor provides `using` for synchronous resource cleanup, `usingWhen` for asynchronous cleanup, along with hooks like `doFinally` for observing signal lifecycles.

## 1. Resource Lifecycles Must Be Bound to the Subscription

With a cold source, each subscriber can trigger its own execution. Therefore, if a pipeline needs to open a separate resource for each execution, create the resource inside a resource supplier instead of opening it ahead of time during pipeline assembly:

```java
Mono<Result> result = Mono.defer(() -> {
    Session session = Session.open();
    return Mono.fromCallable(session::query)
        .doFinally(signal -> session.close());
});
```

This snippet illustrates that the resource is opened upon subscription, yet it still has to manage error branches during opening and closing on its own. If `query()` fails, `doFinally` is still invoked; if the subscriber cancels, the hook is also invoked. This only demonstrates that the hook observes cancellation: `doFinally` runs after the terminal signal has already been forwarded downstream and does not compose cleanup errors into the result. When you need to guarantee the resource is closed before the caller receives the terminal outcome, use `using` or `usingWhen`.

An important principle is never to open a resource outside the pipeline and share it across multiple subscriptions if that resource is not designed to be shared. If a `Session` is created as soon as a service method is called, the returned publisher might never be subscribed to, leaving the resource open with nowhere to close it. If multiple subscribers use a non-thread-safe session concurrently, data and lifecycle states can contend.

## 2. Synchronous Cleanup with `using`

`Mono.using` and `Flux.using` manage a synchronous resource alongside the lifecycle of the publisher using that resource. The API accepts three components:

1. A resource supplier that creates the resource.
2. A source supplier that takes the resource and returns the working publisher.
3. A resource cleanup that performs the synchronous release operation.

Example with a session that has a synchronous `close()`:

```java
Mono<Result> result = Mono.using(
    Session::open,
    session -> Mono.fromCallable(session::query)
        .subscribeOn(Schedulers.boundedElastic()),
    Session::close
);
```

When subscribed to, Reactor invokes `Session.open()`, passes the session to the publisher factory, and subscribes to that publisher. When the publisher terminates via complete, error, or cancel, the cleanup function is called to close the session. The resource supplier is invoked only when the subscription begins; if creating the resource fails, there is no valid resource to clean up.

`using` fits resources with fast, synchronous release operations, such as closing a lightweight handle or disposing a local object. Synchronous cleanup runs on the thread handling the termination or cancellation path. If `close()` can block for a long time, it can slow down the signal-emitting thread or the thread performing cancellation. When cleanup involves blocking I/O, isolate it on an appropriate scheduler or use an asynchronous cleanup API if the library provides one.

`using` also has an overload allowing you to select eager cleanup. Eager cleanup runs cleanup before forwarding the source's terminal signal downstream; non-eager cleanup runs after the terminal signal has been forwarded. When the order between observing the terminal signal and releasing the resource matters, choose the mode explicitly and verify it against the Reactor API in use. For most cases, the default overload is sufficient.

## 3. `doFinally` and `doOnCancel` Are for Lifecycle Observation

`doFinally` takes a callback receiving a `SignalType`, invoked when the subscription terminates via complete, error, or cancel:

```java
Flux<Event> events = eventSource()
    .doFinally(signal -> {
        metrics.recordTermination(signal);
        log.debug("Event stream ended: {}", signal);
    });
```

Common values are `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. This hook is useful for recording subscription lifetimes, incrementing metrics, logging status, or updating counters. It does not accept a cleanup publisher and therefore cannot wait for an asynchronous release operation to finish.

`doOnCancel` runs only when the subscription is cancelled:

```java
Mono<Data> data = client.fetch()
    .doOnCancel(() -> log.info("Caller cancelled data read request"));
```

`doOnTerminate` observes complete or error but does not include cancellation. Therefore, if you need to track all three termination paths, `doFinally` is usually more suitable.

Do not use `doFinally` in place of `using` when you need to guarantee a resource is closed. The `doFinally` callback is a place to perform a synchronous action; if asynchronous cleanup is required, use `usingWhen` so the cleanup publisher lives within the same reactive lifecycle.

## 4. Asynchronous Cleanup with `usingWhen`

Some resources must be released over asynchronous I/O. Examples include closing a session through a network client, committing or rolling back a transaction via a reactive database, or sending an unregister command to another service. In these cases, cleanup cannot simply be a synchronous `Consumer<R>`; it needs to return a publisher.

`usingWhen` takes a resource publisher, a function creating the resource-consuming publisher, and separate cleanup functions for three termination paths:

- `asyncComplete`: cleanup when the source completes normally.
- `asyncError`: cleanup when the source terminates with an error; the function receives both the resource and the original error.
- `asyncCancel`: cleanup when the subscriber cancels the subscription.

Example with a session whose cleanup methods return `Mono<Void>`:

```java
Mono<Result> result = Mono.usingWhen(
    Mono.fromCallable(Session::open)
        .subscribeOn(Schedulers.boundedElastic()),
    Session::query,
    Session::closeAsync,
    (session, error) -> session.rollbackAndCloseAsync(error),
    Session::closeAsync
);
```

Here, opening the session is a synchronous call and is therefore isolated on `boundedElastic`. `Session.query()` returns a reactive publisher. When the query succeeds, `closeAsync()` runs. When the query fails, the `rollbackAndCloseAsync(error)` branch receives the error to roll back and then close the session. When the subscriber cancels, `closeAsync()` is used for the cancellation branch. In a real system, the cancel branch may need a distinct operation, such as cancelling an in-flight request before releasing the session.

`usingWhen` composes the cleanup publisher into the source's lifecycle. For completing or failing streams, the downstream terminal signal is deferred until the corresponding cleanup finishes; as a result, the caller does not receive a success outcome before the cleanup operation has been executed. If cleanup also fails, the cleanup error can affect the final outcome and obscure the initial source error depending on the branch. Clearly define how to log, preserve the root cause, or aggregate errors when both the main work and cleanup fail.

## 5. Comparing `using` and `usingWhen`

| Aspect | `using` | `usingWhen` |
| --- | --- | --- |
| Cleanup type | Synchronous function receiving the resource | Function returning a cleanup publisher |
| Complete | Invokes cleanup synchronously | Runs `asyncComplete` |
| Error | Invokes cleanup synchronously | Runs `asyncError` with the original error |
| Cancel | Invokes cleanup synchronously | Runs `asyncCancel` |
| Waiting for cleanup | Cleanup runs directly on the termination path | Cleanup publisher is coordinated within the reactive lifecycle |
| Best suited for | Fast, synchronous `close()`/`dispose()` | Closing sessions, committing/rolling back, or releasing via async I/O |

Do not choose `usingWhen` solely because the rest of the pipeline is reactive. If `close()` is a fast, safe synchronous call, `using` is simpler. Conversely, if cleanup returns `Mono<Void>` or `Publisher<?>`, do not call `subscribe()` separately inside the callback; return that publisher to `usingWhen` so Reactor manages ordering and errors.

## 6. Cleanup Must Handle Complete, Error, and Cancel

The three termination paths carry different business meanings. When a query completes normally, you may commit or close the resource. When a query fails, you may roll back and then close. When a subscriber cancels, you should not assume the work succeeded or failed; cancellation may happen because a client disconnected or because an operator switched to a new publisher.

```mermaid
flowchart TD
    A[Acquire resource] --> B[Run reactive work]
    B --> C{How did it end?}
    C -->|Complete| D[asyncComplete: commit / close]
    C -->|Error| E[asyncError: rollback / close]
    C -->|Cancel| F[asyncCancel: cancel / close]
    D --> G[Complete downstream]
    E --> H[Propagate error downstream]
    F --> I[Do not emit terminal signal after cancel]
```

If cleanup is declared only for complete without a policy for error/cancel, the application may leave transactions or connections unreleased. With `usingWhen`, supply all branches when using the five-argument overload. If all three branches share the same action, they can point to the same function, though you should still think separately about what each state means.

Cancellation is not a terminal signal emitted by the publisher to the subscriber; it is a request from the subscriber to stop receiving data. Nevertheless, cancellation must still trigger resource release. Cleanup on the cancel branch must be reliable enough to close the resource even when downstream is no longer waiting for a result.

## 7. Errors During Cleanup

Cleanup is itself work that can fail. Closing a socket can error, rollback can fail to reach the database, or a session-release command can time out. You must decide whether cleanup errors are propagated to the caller, logged and ignored, or routed to a separate monitoring mechanism.

With synchronous cleanup in `using`, exceptions from the cleanup function can affect the terminal result. Avoid swallowing all exceptions in an empty `catch`. If the `close()` API throws a checked exception, convert it into a contextual runtime error or use an adapter with a clear cleanup contract.

With `usingWhen`, the cleanup publisher can emit `onError`. If the primary work succeeded but cleanup failed, downstream needs to know the overall termination did not fully succeed. If the primary work failed and cleanup also failed, preserve both causes in logs or a composite exception. On the cancel branch, downstream has already cancelled and cannot receive errors through normal terminal delivery; configure logging/metrics or handle cleanup errors within the cleanup publisher itself.

An illustrative pattern to record a cleanup error while still allowing subsequent resource closing is:

```java
Mono<Void> rollbackAndClose(Session session, Throwable cause) {
    return session.rollbackAsync()
        .onErrorResume(rollbackError -> {
            log.error("Rollback failed", rollbackError);
            return Mono.empty();
        })
        .then(session.closeAsync());
}
```

This snippet prioritizes attempting to close the session even when rollback fails. It logs and turns the rollback failure into completion so `closeAsync()` executes. If business requirements dictate that a rollback failure must fail the final outcome, save that error and re-emit it after attempting to close the resource. The policy must match the application's data-safety requirements.

## 8. Do Not Block to Wait for Asynchronous Cleanup

A common design mistake is calling `.block()` inside a cleanup callback:

```java
// Avoid: blocks a reactive thread waiting for cleanup I/O.
resource -> resource.closeAsync().block();
```

This breaks the asynchronous chain, can block the event loop, and risks deadlock if cleanup requires the very scheduler being blocked. Return the cleanup publisher directly:

```java
resource -> resource.closeAsync()
```

Similarly, avoid calling `subscribe()` inside a cleanup callback and returning immediately. When subscribing manually, `usingWhen` no longer knows whether cleanup completed or failed; the source's terminal signal may be emitted before the resource is actually closed. Compose cleanup using `then`, `onErrorResume`, `doOnError`, or other appropriate operators and return the resulting publisher.

If a library only provides a blocking close API, you can wrap it with `Mono.fromRunnable(resource::close).subscribeOn(Schedulers.boundedElastic())` so cleanup runs on a scheduler suited for blocking work. However, if the library offers a genuinely reactive `closeAsync()`, prefer that API.

## 9. Cancellation and Cleanup Duration

When downstream cancels, Reactor propagates the cancellation request upstream. `using` invokes synchronous cleanup on the cancellation path; `usingWhen` launches the cancel-specific cleanup publisher. Because the subscriber has already cancelled, the application should not rely on sending a resource-closed confirmation value to the subscriber. Track cleanup using logs, metrics, or callbacks in the resource-management component.

Asynchronous cleanup also needs a time bound. If `closeAsync()` never completes, the resource can stay held indefinitely and the pipeline lifecycle will not terminate as expected. You can apply a timeout to the cleanup publisher, but remember that timing out cleanup may mean the resource has not actually been released. A timeout does not replace forced closing or client-level recovery policies.

Not every running operation can stop immediately upon cancellation. If the source is calling a blocking library that does not support interruption, cancellation only stops the subscriber from receiving further data; background work may still continue. Cleanup must coordinate with that library's actual cancellation capabilities.

## 10. Use a Transaction Manager When Resources Belong to a Framework

In applications using R2DBC or Spring reactive transactions, it is usually better to let the transaction manager manage connections and transactions rather than manually opening connections and committing/rolling back in every service. Example:

```java
Mono<Order> createOrder(CreateOrder command) {
    Mono<Order> work = orderRepository.save(Order.from(command))
        .flatMap(order -> auditRepository.save(AuditEntry.created(order))
            .thenReturn(order));

    return transactionalOperator.transactional(work);
}
```

`TransactionalOperator` binds the transaction to the pipeline's subscription. The framework manages starting, committing, rolling back, and releasing resources according to the transaction context. This allows repositories to participate in the same transaction when they use the proper reactive transaction manager and share the same context. Do not create a new subscription inside the service, because a detached subscription may sit outside the caller's transaction context.

`usingWhen` remains useful when integrating a reactive resource not managed by a transaction manager or when building a custom adapter. Avoid manually managing resources that already have a dedicated framework lifecycle unless there is a clear reason.

## 11. Testing Cleanup Across All Three Termination Paths

A resource test should verify both the pipeline's output and that cleanup is called the exact expected number of times. You can use counters in tests:

```java
AtomicInteger closed = new AtomicInteger();

Mono<String> source = Mono.using(
    () -> new TestSession(),
    session -> Mono.just("ok"),
    session -> closed.incrementAndGet()
);

StepVerifier.create(source)
    .expectNext("ok")
    .verifyComplete();

assertEquals(1, closed.get());
```

Then write separate tests for a failing publisher and subscriber cancellation. For cancellation, use `StepVerifier` to cancel after subscription starts and verify cleanup ran. With `usingWhen`, use stubbed cleanup publishers to verify the right complete/error/cancel branch and verify that downstream receives the terminal result only after the corresponding cleanup finishes.

Example testing successful asynchronous cleanup:

```java
AtomicBoolean cleanupFinished = new AtomicBoolean();

Mono<String> source = Mono.usingWhen(
    Mono.just(new TestSession()),
    session -> Mono.just("done"),
    session -> Mono.fromRunnable(() -> cleanupFinished.set(true)),
    (session, error) -> Mono.fromRunnable(() -> cleanupFinished.set(true)),
    session -> Mono.fromRunnable(() -> cleanupFinished.set(true))
);

StepVerifier.create(source)
    .expectNext("done")
    .verifyComplete();

assertTrue(cleanupFinished.get());
```

Add tests for when the cleanup publisher emits an error, when the source errors before cleanup, when cancel occurs while the source is running, and when cleanup does not finish within a time limit. These tests help uncover connection/session leaks and masked errors.

## 12. Choosing a Cleanup Mechanism by Resource Type

Choose the mechanism based on the release operation's contract:

| Resource type | Typically suitable mechanism | Notes |
| --- | --- | --- |
| Handle with fast, synchronous `close()` | `using` | Cleanup runs on the termination/cancellation path |
| Resource with synchronous `dispose()` | `using` or lifecycle management hook | Do not call dispose before the pipeline finishes using it |
| Session/socket requiring async I/O to close | `usingWhen` | Return cleanup publisher and handle cleanup errors |
| Reactive transaction | `TransactionalOperator` or corresponding transaction manager | Keep steps within the same subscription/context |
| Metrics/logging on subscription termination | `doFinally` | Observes complete/error/cancel; does not replace async cleanup |

Do not test only the success branch. A resource must be closed both when the source fails and when the subscriber cancels. For asynchronous cleanup, never `block()` or call `subscribe()` manually to wait; return the publisher to `usingWhen`. Once you clearly define who creates the resource, who owns the subscription, and which cleanup action corresponds to complete/error/cancel, reactive pipelines will release resources predictably and avoid leaks in Java applications.
