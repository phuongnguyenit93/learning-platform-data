# Errors and Recovery

## Failing Fast or Delaying Errors When Coordinating Multiple Sources

A reactive pipeline often coordinates data from multiple sources: calling several services, reading multiple partitions, processing a list of events, or executing multiple independent tasks concurrently. When one source emits an error, the application must decide what happens to the remaining sources. Should the pipeline stop immediately to report the failure, or continue collecting whatever results are available before reporting the error?

Project Reactor supports both approaches. Operators such as **merge** and **flatMap** normally fail fast: an error propagates downstream and active branches are cancelled. Variants like **mergeDelayError** and **flatMapDelayError** defer error propagation until related sources or branches finish. For tasks where only completion signals matter, **Mono.when** and **Mono.whenDelayError** provide the corresponding choices.

Delaying errors does not mean recovering successfully. It changes when the error is delivered to the subscriber so other branches have a chance to finish. The final subscriber still receives an error if any source failed and no recovery step follows.

### 1. The Problem When Coordinating Multiple Sources

Suppose a screen aggregates order status from three independent services:

- The payment service returns transaction status.
- The shipping service returns delivery status.
- The inventory service returns stock preparation status.

If the payment service fails immediately, two policies are possible:

1. **Fail-fast:** stop the pipeline, cancel remaining requests, and report the error as soon as the first failure arrives.
2. **Delay error:** keep receiving results from remaining sources; once all sources finish, forward the error downstream.

Fail-fast fits when an aggregated result becomes useless if one source is missing, or when resources must be freed quickly. Delay error fits when partial component results still carry diagnostic value or all responses should be gathered before deciding the next step.

Neither policy replaces business-level design requirements. If the screen can display partial status, turn each source's individual error into a failure-status value instead of failing the entire pipeline. If the result must be complete and consistent, delaying errors can help gather full responses before reporting failure.

### 2. Fail-Fast Error Handling with `merge`

**Flux.merge** combines signals from multiple Publishers and by default propagates errors immediately when any source emits **onError**. Remaining active sources are cancelled when the error propagates downstream.

~~~java
import reactor.core.publisher.Flux;

Flux<DashboardEvent> dashboard =
    Flux.merge(
        paymentClient.events(),
        shippingClient.events(),
        inventoryClient.events()
    );
~~~

If **paymentClient.events()** emits an error, **dashboard** terminates with an error. Reactor cancels subscriptions to the remaining sources under fail-fast semantics. This prevents the pipeline from continuing to consume data downstream can no longer receive.

Cancelling a subscription is not a rollback. If another service already finished writing data or sending a notification before the error propagated, that side effect may still have occurred. Cancellation only asks active sources to stop emitting further; it cannot undo already-completed work in external systems.

### 3. Delaying Errors with `mergeDelayError`

**Flux.mergeDelayError** still merges the sources, but defers emitting the error downstream until related sources have finished. Meanwhile, elements from still-active sources can continue to be emitted:

~~~java
import reactor.core.publisher.Flux;

Flux<DashboardEvent> dashboard =
    Flux.mergeDelayError(
        32,
        paymentClient.events(),
        shippingClient.events(),
        inventoryClient.events()
    );
~~~

The parameter **32** is the prefetch used in the merge mechanism. When a source fails, Reactor records the error and keeps processing remaining sources. After all sources finish, downstream receives the error. If only one source failed, that error is forwarded; if multiple sources failed, Reactor can combine them into a composite error.

This means the subscriber can receive items from other sources after the first upstream failure occurred. Still, the pipeline terminates with an error once all sources finish. If downstream only expects a successful outcome, it will not receive **onComplete** when an unrecovered error occurred.

### 4. When Is Delay Error Useful?

Delay error is useful when independent sources should be given a chance to complete:

- Gathering multiple validation/check results before generating a failure report.
- Sending multiple independent write commands and waiting for all to finish to know which tasks failed.
- Merging event streams where one source failing should not immediately drop final data from another source.
- Running multiple cleanup or finalization tasks where failures from multiple branches should be recorded.

Do not delay errors if remaining branches consume heavy resources, their results become worthless, or the system must halt as early as possible. Also avoid delay error on unbounded sources that may never finish; otherwise recorded errors may never reach downstream.

### 5. `flatMap` and `flatMapDelayError`

When each source item produces an inner Publisher, **flatMap** defaults to fail-fast. If one inner Publisher errors, the pipeline can cancel remaining inner branches and propagate the error:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderDetails> details =
    orderIds.flatMap(id ->
        orderClient.findDetails(id)
    );
~~~

To let active inner Publishers finish before reporting errors, use **flatMapDelayError**:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderDetails> details =
    orderIds.flatMapDelayError(
        id -> orderClient.findDetails(id),
        8,
        16
    );
~~~

In this example:

- **8** is the maximum concurrency of concurrently subscribed inner Publishers.
- **16** is the prefetch used for each inner Publisher.

If one lookup fails, the operator records the error and lets other active branches emit results. The error is forwarded after related branches finish. Concurrency and prefetch still need bounds matching external service capacity and memory budgets.

Delay error does not guarantee every source element will be processed in all cases. If the outer source itself fails, it cannot emit further elements to spawn new branches. An operator that delays inner branch errors does not turn an error-terminated outer input source into a continuing stream.

### 6. Handling Errors Per Branch Before Merging

Fail-fast and delay error are coordination-level policies. Another option is handling errors right inside the inner Publisher so one source's failure becomes a business result, letting other branches finish normally.

For example, if an order's details are not found, you can skip that order:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<OrderDetails> details =
    orderIds.flatMap(id ->
        orderClient.findDetails(id)
            .onErrorResume(
                OrderNotFoundException.class,
                error -> {
                    log.info("Skipping missing order: {}", id);
                    return Mono.empty();
                }
            ),
        8
    );
~~~

**OrderNotFoundException** is handled inside that order's branch. That branch completes empty; other branches continue. Errors of other types still escape outward and can cause **flatMap** to terminate under its default fail-fast policy.

If you want to preserve failure details rather than skipping, map each branch into a result type representing both success and failure:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record LookupResult(
    String orderId,
    OrderDetails details,
    Throwable failure
) {}

Flux<LookupResult> results =
    orderIds.flatMap(id ->
        orderClient.findDetails(id)
            .map(details -> new LookupResult(id, details, null))
            .onErrorResume(error ->
                Mono.just(new LookupResult(id, null, error))
            ),
        8
    );
~~~

Here, errors are converted into data. The outer stream can complete normally after all branches finish, while the consumer still knows which orders failed. This differs from delay error: the error is no longer a terminal signal for the entire pipeline, because it has been turned into a result element.

Only convert errors into data when the result type explicitly models failure and the consumer has a policy to handle it. Silently using **onErrorResume** to return an empty list can hide critical failures and make the application report success despite incomplete data.

### 7. Coordinating Completion-Only Tasks with `whenDelayError`

Sometimes Publishers emit no values to merge; the application only needs to know whether all tasks finished or any failed. **Mono.when** combines Publishers this way and fails fast by default. **Mono.whenDelayError** delays errors until all Publishers finish:

~~~java
import reactor.core.publisher.Mono;

Mono<Void> completion =
    Mono.whenDelayError(
        auditService.writeRecord(event),
        notificationService.send(event),
        metricsService.record(event)
    );
~~~

Tasks are subscribed to run together. If audit writing fails, Reactor still waits for notification sending and metrics recording to finish. Afterward, **completion** emits completion or a composite error if failures occurred.

Compare with **Mono.when**:

~~~java
import reactor.core.publisher.Mono;

Mono<Void> failFast =
    Mono.when(
        auditService.writeRecord(event),
        notificationService.send(event)
    );

Mono<Void> waitForAll =
    Mono.whenDelayError(
        auditService.writeRecord(event),
        notificationService.send(event)
    );
~~~

**when** fits when one failure renders remaining tasks unnecessary. **whenDelayError** fits when you want independent tasks to finish so more complete error details can be gathered. Neither creates a distributed transaction or rolls back already-completed side effects.

### 8. How Are Multiple Errors Reported?

When multiple sources fail in a delay-error coordination, Reactor can package them into a composite exception. Therefore, never assume downstream always receives a single original exception or only needs to check one message.

At the application level, log errors inside the branch that holds full context such as order ID, service name, or correlation ID. The composite error downstream shows that coordination failed; per-branch logs identify which source caused which failure.

Example:

~~~java
import reactor.core.publisher.Flux;

Flux<Result> results =
    Flux.mergeDelayError(16, sourceA, sourceB)
        .doOnError(error ->
            log.error("Coordinated sources terminated with error", error)
        );
~~~

If you need to inspect individual constituent failures, use Reactor's exception utilities appropriate for your library version to unwrap aggregated errors. Avoid relying on formatted message strings of composite errors; inspect the exception structure and list of constituent exceptions instead.

### 9. Retry Inside a Branch or After Merging?

Retry placement changes the re-execution scope:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

Flux<OrderDetails> retryEachOrder =
    orderIds.flatMap(id ->
        orderClient.findDetails(id)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))),
        8
    );
~~~

In this example, each inner Publisher retries up to twice under a backoff policy. An error escapes the branch only if all attempts fail. Other branches continue under **flatMap**'s policy.

If retry is placed after the merge:

~~~java
Flux<OrderDetails> retryWholePipeline =
    orderIds.flatMap(id -> orderClient.findDetails(id), 8)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
~~~

When an error escapes **flatMap**, downstream retry can resubscribe to the entire upstream pipeline. Requests that already succeeded earlier may execute again. This can repeat queries, data writes, or side effects from already-completed branches.

Place retry at the smallest scope capable of recovering independently. For writes or side-effecting calls, guarantee idempotency or use stable idempotency keys. Retry is neither a rollback mechanism nor a substitute for final error handling.

### 10. Delay Error and Never-Ending Sources

A risk of delaying errors is that errors are only emitted downstream once related sources finish. If one source is **Flux.never()**, or an event connection that stays open indefinitely, errors from other sources may be held back forever.

Example:

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> combined =
    Flux.mergeDelayError(
        8,
        Flux.error(new IllegalStateException("source failed")),
        Flux.never()
    );
~~~

The first source fails immediately, yet the second never emits a terminal signal. Consequently, downstream never receives the aggregated error within finite time. In real applications, place timeouts or shutdown policies on branches with unbounded lifetimes.

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;

Flux<Event> boundedSource =
    eventClient.events()
        .timeout(Duration.ofSeconds(30));
~~~

Timeout turns prolonged silence into an error. Used alongside delay error, timeout ensures the source eventually terminates so recorded errors propagate downstream. Pick timeouts suited to source characteristics; a normal event stream may legitimately stay silent for long intervals without failing.

### 11. Backpressure and Cancellation Remain Active

Delay error does not disable backpressure. Downstream still controls demand; coordinating operators still manage configured prefetch and queues. If downstream is slow, data from active branches may wait in internal buffers. Thus, bounding concurrency and prefetch remains important.

Downstream cancellation also still applies. If the subscriber no longer needs results and cancels the subscription, active sources receive cancel requests per pipeline structure. Delay error does not force Reactor to keep consuming all data after the subscriber cancelled.

For external sources lacking proper cancellation support, adapters must enforce policies to stop work, close listeners, or release connections. Tie cleanup to subscription lifecycle so resources are not held after pipeline completion or cancellation.

### 12. Testing Fail-Fast and Delay Error with `StepVerifier`

Tests should verify both emitted elements and when the error reaches downstream. Fail-fast example:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

IllegalStateException failure =
    new IllegalStateException("source A failed");

Flux<Integer> failFast =
    Flux.merge(
        Flux.<Integer>error(failure),
        Flux.<Integer>never()
    );

StepVerifier.create(failFast)
    .expectErrorMessage("source A failed")
    .verify();
~~~

With **merge**, the error propagates immediately; the remaining never-ending Publisher does not keep the pipeline waiting forever.

Testing delay error:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> delayedError =
    Flux.mergeDelayError(
        8,
        Flux.<Integer>error(
            new IllegalStateException("source A failed")
        ),
        Flux.just(10, 20)
    );

StepVerifier.create(delayedError)
    .expectNext(10, 20)
    .expectErrorMessage("source A failed")
    .verify();
~~~

The first source fails, yet the second still emits `10` and `20`. Once both sources terminate, `StepVerifier` receives the delayed error. This test clarifies that delay error still terminates with an error even though elements from other branches were delivered.

You can test **flatMapDelayError** similarly:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Flux<Integer> delayedInnerError =
    Flux.just(1, 2, 3)
        .flatMapDelayError(
            value -> value == 2
                ? Mono.error(new IllegalArgumentException("bad item"))
                : Mono.just(value * 10),
            3,
            1
        );

StepVerifier.create(delayedInnerError)
    .expectNextCount(2)
    .expectErrorMessage("bad item")
    .verify();
~~~

Two successful branches emit results, the second branch fails, and the error propagates only after related branches finish. Do not assert strict ordering between two elements if the pipeline runs concurrently and order is not part of the contract.

### 13. Choosing an Error Policy by Business Requirement

| Requirement | Suitable Approach |
| --- | --- |
| Stop immediately when any source fails | **merge**, **flatMap**, **Mono.when** |
| Wait for sources to finish before reporting error | **mergeDelayError**, **flatMapDelayError**, **Mono.whenDelayError** |
| One branch fails while others complete normally | Recover inside inner Publisher with **onErrorResume** or map error to result type |
| Retry only recoverable sources | Place **retryWhen** inside the branch |
| Wait on a source that may stay silent indefinitely | Apply **timeout** or source-closing policy before delaying errors |
| Collect multiple constituent errors | Use delay error and log context inside each branch |

Before picking an operator, determine:

- Does one source failing invalidate the whole combined result?
- Do remaining sources still produce useful data after one source fails?
- Do you need to capture all constituent errors or only the first error?
- Do sources have time limits and cancellation support?
- Could retries repeat side effects or the whole pipeline?
- Can an individual failure be converted into a business outcome instead of failing the entire stream?

In the `REACTIVE_PROGRAMMING` module, coordinating multiple Publishers is more than choosing how to combine data. Error policy decides which sources keep running, which elements the subscriber receives before the terminal signal, and when resources are released. Use fail-fast when quick termination is needed; use delay error when independent sources must finish; and recover per branch when business rules can represent failure as an individual result. These explicit choices keep asynchronous **Mono**/**Flux** pipelines predictable when coordinating multiple sources.
