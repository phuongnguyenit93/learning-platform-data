# Distinguishing Where a Chain Is Assembled from Where an Error Is Emitted

When a Reactor pipeline fails, the stack trace often leads the reader to where the exception was created or thrown. However, that location can differ from where the Publisher was assembled, where subscription started, and where the error signal traveled through operators. Confusing these phases makes it easy to place `try/catch`, `doOnError`, or `onErrorResume` in the wrong place, preventing errors from being observed or recovered as expected.

This lesson belongs to the **Diagnostics** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is on distinguishing assembly time, subscription time, and signal time, identifying which operator produces or observes an error, and using Reactor's diagnostic tools to trace back to the right place in code.

After this lesson, you will be able to:

- Distinguish Publisher assembly time, subscription time, and signal time.
- Differentiate exceptions thrown immediately when building a pipeline from exceptions converted into `onError`.
- Explain why an outer `try/catch` cannot catch errors emitted asynchronously after a method has already returned.
- Place `doOnError`, `onErrorMap`, and `onErrorResume` at the right position in the chain.
- Use `defer`, `fromCallable`, `checkpoint`, and `Hooks.onOperatorDebug()` for diagnostics.
- Understand that runtime stack traces and assembly tracebacks provide two different kinds of information.
- Test error sources, error-producing operators, and recovery paths using `StepVerifier`.

## 1. Three Phases to Separate

A Reactor pipeline has at least three important milestones:

1. **Assembly time:** code calls factories and operators to create a Publisher. For example, `Flux.range(...)`, `.map(...)`, `.filter(...)`, `.timeout(...)`.
2. **Subscription time:** a Subscriber subscribes to the Publisher; the subscription process travels upstream from downstream to the source, establishing the subscription and demand.
3. **Signal time:** the source emits `onNext`, `onComplete`, or `onError`; operators process the signals and pass them downstream.

```text
Assembly time
  Flux.range(...)
      .map(...)
      .filter(...)
      .onErrorResume(...)
          |
          v
  Publisher is created

Subscription time
  subscriber.subscribe()
          |
          v
  subscribe travels back to the source
  and establishes demand

Signal time
  source --onNext/onError/onComplete--> operators --> subscriber
```

These three milestones can occur far apart in time. A service method can assemble a Publisher and return immediately; the database query only begins when WebFlux subscribes to that Publisher. Therefore, seeing a line of code that creates a pipeline does not mean every lambda in that pipeline has already run.

### Assembly Does Not Mean Execution

For example:

```java
Mono<Integer> result = Mono.just(10)
    .map(value -> {
        log.info("map is running");
        return value * 2;
    });

log.info("Publisher has been assembled");
```

When the snippet above runs, the Publisher is created, but the lambda inside `map` has not been invoked yet. The log line inside `map` only appears when there is a subscription and an `onNext` signal passes through the operator.

Conversely, the argument expression to `Mono.just` is evaluated by Java before calling `just`:

```java
Mono<User> user = Mono.just(repository.findNow(userId));
```

`repository.findNow(userId)` runs immediately during assembly. If this method throws an exception, the exception occurs before the `Mono` is created. An `onErrorResume` operator appended afterward cannot catch that exception because there is no Publisher yet to emit `onError`.

## 2. Assembly-Time Exceptions vs. Errors in Reactive Signals

Compare the following two code snippets:

```java
// Synchronous call executed immediately during assembly.
Mono<User> eager = Mono.just(repository.findNow(userId));

// Call deferred until subscription; exception becomes onError.
Mono<User> deferred = Mono.fromCallable(
    () -> repository.findNow(userId)
);
```

With `eager`, if `findNow` throws an exception, the line initializing `eager` throws the exception directly. With `deferred`, the callable runs on subscription; if the callable throws an exception, Reactor converts that exception into an `onError` signal of the `Mono`.

This is an important distinction when you want to apply error handling:

```java
Mono<User> user = Mono.fromCallable(
        () -> repository.findNow(userId)
    )
    .onErrorResume(DatabaseException.class,
        error -> cache.findUser(userId));
```

The error from `findNow` is now inside the reactive flow, so `onErrorResume` can observe it and switch to the fallback branch.

### `defer` Also Defers Creating the Publisher

`fromCallable` is suitable when synchronous work returns a value. `defer` is suitable when you need to create a new Publisher for each subscription:

```java
Mono<User> user = Mono.defer(() -> {
    validateUserId(userId);
    return userRepository.findById(userId);
});
```

The supplier in `defer` is invoked upon subscription. If `validateUserId` throws an exception inside the supplier, Reactor converts that error into `onError`. The Publisher returned by `findById` is also subscribed to within the same chain.

Quick comparison:

| Creation method | When logic is invoked | When logic throws an exception |
|---|---|---|
| `Mono.just(method())` | Immediately when Java evaluates the argument at assembly | Thrown synchronously; there is no Mono yet to emit the error. |
| `Mono.fromCallable(method)` | On subscribe | Converts the exception into `onError`. |
| `Mono.defer(() -> publisher)` | On subscribe, when the supplier creates the Publisher | Converts an exception from the supplier into `onError`. |
| `Mono.error(error)` | The Publisher emits the error when subscribed to | Emits `onError` according to the reactive protocol. |

`Mono.just` does not accept `null`. If a synchronous method can return `null`, `Mono.fromCallable` turns a `null` result into an empty completion; verify whether empty matches your business semantics. Do not use `null` as an `onNext` value.

## 3. Where and When Do Operator Lambdas Run?

Operators such as `map`, `filter`, and `flatMap` are assembled ahead of time, but the functions passed to them are only called when signals reach the corresponding operator.

```java
Mono<Invoice> invoice = orderRepository.findById(orderId)
    .map(this::toInvoice)
    .filter(Invoice::isValid)
    .flatMap(invoiceService::enrich);
```

- `toInvoice` runs when the source emits an order.
- `isValid` runs after `map` emits an invoice.
- `enrich` runs when the invoice passes `filter`.
- If the source is empty, these element-processing lambdas do not run.
- If the source errors before emitting an element, downstream `onNext`-processing lambdas do not run; the error follows the terminal signal path.

If a lambda in `map` or `filter` throws an exception, Reactor converts that exception into `onError`. The error is produced while processing the signal, not when assembling the lambda.

```java
Mono<Integer> result = Mono.just("not-a-number")
    .map(Integer::parseInt);
```

`Integer.parseInt` runs when `onNext("not-a-number")` passes through `map`. The `NumberFormatException` becomes `onError` and travels downstream.

### Errors in an Inner Publisher of `flatMap`

`flatMap` can create an inner Publisher. Errors from the inner Publisher are also merged into the resulting stream:

```java
Mono<Profile> profile = userRepository.findById(userId)
    .flatMap(user -> profileClient.fetch(user.id()));
```

If `profileClient.fetch` returns a Publisher that emits an error, that error flows into `profile`. If the mapper function itself throws an exception before returning a Publisher, Reactor also converts that exception into `onError` of the `flatMap` chain.

When diagnosing, check both possibilities: an error emitted by the inner Publisher and a synchronous exception from the function creating the inner Publisher.

## 4. `try/catch` Only Catches Errors Within a Synchronous Call Scope

A common mistake is wrapping Publisher creation in `try/catch` and expecting it to catch errors emitted later:

```java
Mono<User> loadUser(String id) {
    try {
        return remoteClient.findUser(id)
            .map(this::enrich);
    } catch (Exception error) {
        return Mono.just(User.guest());
    }
}
```

The `catch` block only catches exceptions thrown synchronously while calling `findUser` or assembling the chain. If `findUser` returns a `Mono` and that Publisher emits `onError` after subscription, the `catch` block has already exited and cannot catch the error.

Express recovery using operators instead:

```java
Mono<User> loadUser(String id) {
    return remoteClient.findUser(id)
        .map(this::enrich)
        .onErrorResume(RemoteUnavailableException.class,
            error -> cache.findUser(id));
}
```

`onErrorResume` sits inside the chain, so it receives errors emitted from the source or produced by `map` before it.

`try/catch` is still useful when dealing with an imperative API that must be called synchronously, but place it inside a deferred factory if you want to turn exceptions into reactive errors:

```java
Mono<User> loadUser(String id) {
    return Mono.fromCallable(() -> legacyClient.loadUser(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Here, exceptions from `legacyClient` are converted into `onError` by `fromCallable`; `subscribeOn` moves the blocking work onto an appropriate scheduler. There is no need to wrap an extra `try/catch` just to convert the exception into `Mono.error`.

## 5. Identifying Which Operators See an Error

Errors travel downstream from the point where they are emitted. An operator only observes an error if the error signal passes through its position.

```java
Mono<Result> result = source
    .doOnError(error -> log.warn("Upstream source failed", error))
    .map(this::transform)
    .doOnError(error -> log.error("Pipeline after transform failed", error));
```

If `source` errors, both `doOnError` hooks can observe the error as the signal passes through. If `transform` throws an exception, the first `doOnError` sits before `map` so it does not see the error produced by `map`; the second `doOnError` sees that error.

The same applies to recovery:

```java
// Cannot catch errors produced by transform afterward.
Mono<Result> first = source
    .onErrorResume(this::fallback)
    .map(this::transform);

// Catches errors from source as well as errors produced by transform.
Mono<Result> second = source
    .map(this::transform)
    .onErrorResume(this::fallback);
```

In `first`, `onErrorResume` only handles errors upstream of itself. If `transform` errors, the recovery operator is already upstream of it and does not receive that signal. In `second`, `onErrorResume` is after `map`, so it receives both kinds of errors.

### `doOnError` Observes, It Does Not Recover

`doOnError` is suitable for logging or incrementing a metric. It does not alter the error signal:

```java
Mono<Order> order = orderClient.fetch(orderId)
    .doOnError(error -> metrics.increment("order.fetch.failed"));
```

Downstream still receives `onError`. If you want to change the error type, use `onErrorMap`; if you want to switch to another source, use `onErrorResume`; if you want to replace it with a value, use `onErrorReturn`.

Avoid logging the same error across too many layers if doing so creates duplicate logs. Choose a boundary responsible for recording the error, and distinguish source errors from errors produced by downstream transformation steps.

## 6. Assembly Traceback vs. Runtime Stack Trace

When an operator detects an exception while processing a signal, the runtime stack trace usually shows where the exception was thrown and the active calls at that moment. However, because a pipeline can be assembled in one method and subscribed to in another, the runtime stack trace does not always clearly show the line of code that built the operator chain.

Reactor can attach an assembly traceback to indicate which operator was assembled at which location. An error message may include a `Suppressed: The stacktrace has been enhanced by Reactor` section, along with checkpoints or assembly sites.

The two pieces of information have different meanings:

| Information | Question answered |
|---|---|
| Runtime stack trace | Where was the exception actually thrown when the pipeline ran? |
| Assembly traceback | Where in the code was the related Publisher/operator created? |
| Checkpoint description | Which business boundary or stage was marked? |

An assembly traceback does not replace reading the root exception. It helps connect the assembly site with an error that occurred later. If a Publisher is created in a shared helper, the assembly site may point to that helper; combine it with business-descriptive checkpoints to know which request or stage is failing.

## 7. Using `checkpoint` to Mark Assembly Locations

`checkpoint` adds diagnostic information to the pipeline. You can place checkpoints at important boundaries:

```java
Mono<Order> order = orderRepository.findById(orderId)
    .checkpoint("order-repository")
    .flatMap(paymentService::loadPayment)
    .checkpoint("payment-enrichment")
    .map(this::toOrderView)
    .checkpoint("order-response-mapping");
```

When an error passes through the pipeline, the checkpoint description helps identify the relevant stage. The `checkpoint(String)` overload adds a lightweight description without capturing a full stack trace at assembly. If you need an assembly stack trace for a specific checkpoint, use the overload with `forceStackTrace=true`:

```java
Mono<Order> order = orderRepository.findById(orderId)
    .checkpoint("order-repository", true);
```

Argumentless `checkpoint()` captures an assembly traceback for that location. Capturing stack traces has a cost, so place checkpoints selectively at key boundaries or enable full debug mode only in appropriate environments.

### A Checkpoint Is Not an Error Handler

A checkpoint only adds diagnostic information. It does not change the exception, recover the source, or turn an error into a completion. You still need `onErrorMap`, `onErrorResume`, or an error handler at the right position if you want to alter pipeline behavior.

## 8. Enabling `Hooks.onOperatorDebug()` When Broad Assembly Tracing Is Needed

To collect assembly information across Reactor operators, you can enable the global hook:

```java
Hooks.onOperatorDebug();
```

The hook should be enabled early during application startup, before creating the pipelines that need diagnostics. When enabled, Reactor captures assembly information to enrich tracebacks when errors pass through supported operators.

In return, capturing stack traces at assembly time can increase CPU and memory overhead. You should not enable this mode by default for all latency-sensitive production workloads without measuring its impact. Prefer selective checkpoints to reduce overhead.

If you enable the hook in tests or shared environments, manage the global hook state carefully. Do not toggle it arbitrarily across parallel tests because the hook affects all pipelines assembled within the same JVM.

### Diagnosing with `log()`

`log()` records signals passing through a position in the pipeline:

```java
Flux<Integer> values = Flux.range(1, 3)
    .log("source")
    .map(value -> value * 2)
    .log("after-map");
```

Logs help observe `onSubscribe`, requests, `onNext`, `onComplete`, and `onError` at an operator boundary. Placing logs on both sides of a suspected step can show where signals stop. However, do not log sensitive payloads or leave detailed per-signal logging enabled unboundedly in production without controlling level and volume.

## 9. Retry Changes the Number of Subscriptions

Assembly and subscription must also be distinguished when using `retry` or `retryWhen`. Retry generally resubscribes to the upstream Publisher according to a policy. It does not mean the entire Java expression that created the pipeline is re-executed.

```java
AtomicInteger calls = new AtomicInteger();

Mono<String> source = Mono.fromCallable(() -> {
        int attempt = calls.incrementAndGet();
        if (attempt < 3) {
            throw new IOException("temporary failure");
        }
        return "ok";
    })
    .retry(2);
```

Each time the `fromCallable` source is subscribed to, the callable runs again. With `retry(2)`, Reactor allows up to two retries after the initial subscription. If the third attempt succeeds, downstream receives `ok`.

Conversely:

```java
String value = loadValueSynchronously();
Mono<String> source = Mono.just(value).retry(2);
```

`loadValueSynchronously()` already ran during assembly. If it threw an exception, `source` was never created and `retry` cannot run. If it returned a value, retry resubscribes to the same `just(value)` Publisher; the original synchronous expression is not called again.

If you need to create a new Publisher or resource on each retry, place the operation inside `defer` or `fromCallable` at the boundary that retry resubscribes to. Also, only retry operations that are safe to repeat; retrying a non-idempotent write can cause duplicate side effects.

## 10. Errors Emitted After Cancellation and Dropped Errors

Once downstream has cancelled, it no longer receives new signals. If an asynchronous source still emits a late error after cancellation has occurred, Reactor cannot forward that error to the cancelled subscriber; the error may be routed to a dropped-error handler such as `Hooks.onErrorDropped`.

This usually indicates one of the following issues:

- The source did not stop its work after receiving cancellation.
- An asynchronous callback can still complete with an error after the request has already been cancelled.
- A Publisher or adapter is not managing callback lifecycle properly.

Do not use `onErrorResume` as a way to handle post-cancellation errors; once the subscriber has cancelled, the recovery branch has no recipient. Fix the source lifecycle, ensure cancellation is propagated properly, and install a dropped-error hook only for intentional observability. Do not swallow all dropped errors, as doing so can hide programming bugs or resource errors.

## 11. Workflow for Tracing an Error in a Pipeline

When a request reports an error with a hard-to-read stack trace, you can follow these steps in order:

1. Identify which method only assembles the Publisher and which method actually subscribes.
2. Look for eagerly evaluated expressions such as `Mono.just(method())`, constructors, or synchronous calls outside a supplier.
3. Locate operators that produce errors on the signal path: `map`, `filter`, `flatMap`, timeouts, remote sources, or inner Publishers.
4. Place `doOnError` at boundaries to see how far the error traveled; remember that the hook only sees errors upstream of itself.
5. Add `checkpoint("stage-name")` at important business boundaries.
6. In debug environments, consider `Hooks.onOperatorDebug()` to obtain a broader assembly traceback.
7. Verify the ordering of `onErrorMap`, `onErrorResume`, and `retryWhen`; recovery operators only handle errors passing through their position.
8. Check cancellation and dropped errors if errors appear after the request has already ended.
9. Write a small test reproducing the exact source, operator, and terminal signal type.

Example of a pipeline with clear boundaries:

```java
Mono<OrderView> loadOrder(String orderId) {
    return Mono.defer(() -> orderRepository.findById(orderId))
        .checkpoint("load-order")
        .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
        .flatMap(order -> paymentClient.findByOrder(order.id())
            .checkpoint("load-payment")
            .map(payment -> new OrderView(order, payment)))
        .checkpoint("build-order-view")
        .doOnError(error -> log.error(
            "Unable to build order view for orderId={}", orderId, error
        ));
}
```

`defer` delays the repository's Publisher-creation call until subscription. Checkpoints help identify stages. The `doOnError` at the end observes errors from earlier steps in the pipeline. The `OrderNotFoundException` created by `switchIfEmpty` also passes through subsequent operators and is observed by the final hook.

## 12. Testing Assembly and Signals with StepVerifier

`StepVerifier` verifies reactive signals. To verify execution timing, you can combine it with counters or state flags.

### Verifying That `map` Only Runs on Subscribe

```java
AtomicInteger mapped = new AtomicInteger();

Mono<Integer> source = Mono.just(10)
    .map(value -> {
        mapped.incrementAndGet();
        return value * 2;
    });

assertThat(mapped.get()).isZero();

StepVerifier.create(source)
    .expectNext(20)
    .verifyComplete();

assertThat(mapped.get()).isEqualTo(1);
```

Before subscribing, the `map` lambda has not run. After the verifier subscribes and receives the element, the counter increments to one.

### Verifying That an Exception from `fromCallable` Becomes `onError`

```java
Mono<String> source = Mono.fromCallable(() -> {
    throw new IOException("read failed");
});

StepVerifier.create(source)
    .expectError(IOException.class)
    .verify();
```

The exception is produced when the callable runs during subscription and is converted into an error signal.

### Verifying That an Error from `map` Is Recovered Downstream

```java
StepVerifier.create(
        Mono.just("invalid")
            .map(Integer::parseInt)
            .onErrorResume(NumberFormatException.class,
                error -> Mono.just(-1))
    )
    .expectNext(-1)
    .verifyComplete();
```

`map` produces the error while processing `onNext`; `onErrorResume` placed after it receives the error and emits the fallback value.

### Verifying That a Recovery Operator Placed Too Early Does Not Catch Downstream Errors

```java
StepVerifier.create(
        Mono.just("invalid")
            .onErrorResume(error -> Mono.just("fallback"))
            .map(Integer::parseInt)
    )
    .expectError(NumberFormatException.class)
    .verify();
```

`onErrorResume` does not see the error produced by the downstream `map`. This test helps protect operator ordering when refactoring pipelines.

### Testing Retry and Subscription Count

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> source = Mono.fromCallable(() -> {
        if (attempts.incrementAndGet() < 3) {
            throw new IOException("temporary");
        }
        return "ready";
    })
    .retry(2);

StepVerifier.create(source)
    .expectNext("ready")
    .verifyComplete();

assertThat(attempts.get()).isEqualTo(3);
```

The test verifies that retry creates new subscriptions to the callable and that the callable is executed again. For pipelines with side effects, also verify idempotency and external call counts.

## 13. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Calling `Mono.just(service.call())` with a method that can throw | Exception happens at assembly, outside the reactive flow. | Use `fromCallable` or `defer`. |
| Wrapping Publisher return in `try/catch` expecting to catch async errors | `onError` arrives after the `try` block has already exited. | Use error-handling operators inside the pipeline. |
| Thinking the `map` lambda runs when `.map(...)` is called | Misdiagnoses timing and side effects. | The lambda runs when an element passes through the operator. |
| Placing `onErrorResume` before an operator that can produce errors | Downstream errors do not travel backward to the recovery operator. | Place recovery after the region you want to protect. |
| Thinking `doOnError` has handled the error | Downstream still receives `onError`. | Use `onErrorMap` or `onErrorResume` when behavior must change. |
| Confusing runtime stack trace with assembly traceback | Cannot find where the operator chain was created. | Use checkpoints or assembly debug to add assembly locations. |
| Enabling `Hooks.onOperatorDebug()` without considering cost | Increases overhead when assembling Publishers. | Use selective checkpoints or enable debug in appropriate environments. |
| Thinking retry re-runs the Java expression that created the Publisher | Eager values are not recomputed upon resubscription. | Place repeatable work inside `defer` or `fromCallable`. |
| Trying to recover an error after cancellation | No subscriber remains to receive the fallback result. | Fix the source and manage cancellation/dropped errors. |

## 14. Diagnostic Checklist

When a pipeline emits an error, check:

- Did the exception occur immediately when creating the Publisher or after subscribing?
- Is there an eager call inside an argument to `Mono.just` or outside a deferred factory?
- Which lambdas are actually invoked when `onNext` passes through?
- Is the error emitted from the source, a synchronous operator, an inner Publisher, or a timeout?
- Are `doOnError` and `onErrorResume` placed after the location where the error is produced?
- Does the runtime stack trace already identify the throwing line, or is an assembly traceback needed?
- Do checkpoints mark the important business boundaries?
- Does retry actually create a new subscription to the work that needs to be re-run?
- Did cancellation occur before the error was emitted, causing the error to be dropped?
- Do tests verify execution timing, terminal signals, and operator ordering?

By separating assembly time, subscription time, and signal time, you know whether an exception appeared before the Publisher was created or became `onError` inside the pipeline. Placing observation and recovery operators after the exact point where errors are emitted, combined with `checkpoint` or assembly debugging when needed, helps trace errors back to both the execution site and the chain assembly site in Reactor applications.
