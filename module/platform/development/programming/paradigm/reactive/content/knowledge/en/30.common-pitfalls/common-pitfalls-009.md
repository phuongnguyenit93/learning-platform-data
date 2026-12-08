# Placing Error Recovery in the Wrong Scope Terminates the Entire Source

In Reactor, an error is a terminal signal of a publisher. When a `Flux` emits `onError`, that publisher does not continue emitting remaining elements. An error occurring while processing one element inside `flatMap` can propagate across the entire `Flux` if the recovery operator is placed at the wrong layer. When that happens, a single bad record can halt the entire batch, cancel running inner publishers, and leave unprocessed elements skipped.

A common mistake is placing `onErrorResume` at the end of the pipeline when the goal is only to replace the result of a single element. An `onErrorResume` outside `flatMap` sees the error of the entire merged sequence; by the time it switches to a fallback publisher, the original source has already terminated. To isolate errors per element, place the recovery policy inside the inner publisher created for that element.

This lesson belongs to the **Common Pitfalls** chapter of the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while working with `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem.

## 1. Error Is a Terminal Signal of the Publisher

Reactive Streams defines three main signal types from publisher to subscriber:

- `onNext(value)`: emits a data element.
- `onComplete()`: normal completion.
- `onError(error)`: termination due to error.

`onComplete` and `onError` are terminal signals. Once either signal is emitted, the publisher cannot emit any more `onNext` signals or a second terminal signal for that subscription.

This means `onErrorResume` cannot tell the old publisher to resume from the very next element after an error occurred. The operator switches to a replacement publisher to finish the remaining downstream work. The original publisher has still terminated.

With `Mono`, the error scope is usually a single result. With `Flux`, the scope may be the entire multi-element sequence or just one inner publisher created per element. Where you place the operator determines which scope recovers.

## 2. Common Mistake: Recovering Outside `flatMap`

Suppose an application processes a list of order IDs. Each ID is sent to a service to load details. An order that does not exist or has invalid data can be replaced with a `Rejected` result, while the remaining orders still need to be processed.

The following snippet places recovery at the end of the pipeline:

```java
Flux<OrderResult> results = orderIds
    .flatMap(orderService::process)
    .onErrorResume(error ->
        Flux.just(OrderResult.batchFailed(error))
    );
```

`onErrorResume` is attached to the `Flux<OrderResult>` after `flatMap`. If any inner publisher emits an error, that error exits `flatMap` and terminates the resulting publisher. The recovery operator then receives an error for the whole stream and switches to `Flux.just(...)`.

This behavior can cause several consequences:

- Unprocessed source elements may never be passed into the mapper.
- Still-active inner publishers may be cancelled according to `flatMap`'s default error policy.
- Results emitted before the error may already have reached downstream, yet the fallback publisher does not restore the missing elements.
- The fallback result carries the meaning "the batch switched to a fallback branch," not "only the failing order was replaced."

If the business goal is per-order error isolation, this is the wrong placement for recovery.

## 3. Recovering Inside the Inner Publisher

Place `onErrorResume` inside the `flatMap` mapper so each element has its own error policy:

```java
Flux<OrderResult> results = orderIds
    .flatMap(orderId ->
        orderService.process(orderId)
            .map(OrderResult::success)
            .onErrorResume(OrderNotFoundException.class, error ->
                Mono.just(OrderResult.rejected(orderId, "NOT_FOUND"))
            )
            .onErrorResume(InvalidOrderException.class, error ->
                Mono.just(OrderResult.rejected(orderId, "INVALID"))
            ),
        8
    );
```

Each time the mapper runs, it creates an inner publisher tied to one `orderId`. If that inner publisher emits an error matching one of the selected types, `onErrorResume` replaces just that inner publisher with a `Mono` containing the rejection result. The inner publisher completes normally after the fallback, so `flatMap` can continue consuming other elements.

The isolated scope looks like this:

```text
Flux<OrderId>
     |
     v
  flatMap(orderId ->
     process(orderId)
       .onErrorResume(error -> fallback(orderId, error))
  )
     |
     +-- order 101: success ------------> Success(101)
     +-- order 102: error -> fallback --> Rejected(102)
     +-- order 103: success ------------> Success(103)
     +-- order 104: success ------------> Success(104)
```

Order 102's error is converted into a normal result inside its own inner publisher. It does not emit `onError` out of `flatMap`, so it does not terminate the entire result stream.

### Choosing `flatMap` or `concatMap`

The example uses `flatMap` to process up to eight orders concurrently. Output order is not guaranteed to match input order because inner publishers finish independently. If business rules require preserving order, use `concatMap` for sequential processing or `flatMapSequential` to run concurrently while emitting results in source order.

```java
Flux<OrderResult> orderedResults = orderIds
    .concatMap(orderId -> orderService.process(orderId)
        .map(OrderResult::success)
        .onErrorResume(error ->
            Mono.just(OrderResult.rejected(orderId, classify(error)))
        )
    );
```

The decision of where to place recovery does not depend on which flattening operator is chosen: errors must be handled inside the inner publisher before escaping the composition boundary.

## 4. Comparing the Two Recovery Positions

| Structure | `onErrorResume` Scope | Behavior When One Element Errors |
|---|---|---|
| `source.flatMap(this::process).onErrorResume(...)` | Entire stream after `flatMap`. | Resulting publisher terminates with error; fallback replaces the rest of the stream. |
| `source.flatMap(item -> process(item).onErrorResume(...))` | Inner publisher of each element. | Only the failing inner publisher is replaced; outer stream can continue. |
| `source.concatMap(item -> process(item).onErrorResume(...))` | Inner publisher of each element, processed sequentially. | Recovers current element and proceeds to the next element. |
| `source.onErrorResume(...)` | Upstream `source` before subsequent steps. | Error of the source itself is replaced by another publisher; does not revive the old source subscription. |

Read the pipeline from the inside out and determine which publisher owns the error. Ask explicitly: does this error mean the entire use case failed, or only that one element could not be processed? The policy must be placed at the corresponding boundary.

## 5. Source Errors and Per-Element Errors Are Two Distinct Scopes

Placing recovery inside the inner publisher only catches errors emitted by the inner publisher. It does not automatically catch errors from the outer source before the mapper is called.

For example, a source reading from a broker may suffer a connection failure before emitting the next element. That error belongs to `source`, not to a specific `orderId`:

```java
Flux<OrderResult> results = orderIds
    .flatMap(orderId -> processOne(orderId)
        .onErrorResume(error -> recoverOne(orderId, error))
    )
    .onErrorResume(BrokerUnavailableException.class, error ->
        fallbackSourceUnavailable(error)
    );
```

Here there are two separate policies:

- The `onErrorResume` inside `flatMap` handles failures of a single `processOne`.
- The outer `onErrorResume` handles errors from the source or unrecovered errors escaping inner branches.

Having both layers is not wrong if they carry clear business meaning. The mistake is expecting the outer operator to recover an individual element when it only sees an error for the entire publisher.

A source can emit several elements before failing. An outer fallback replaces the remainder after the failure point; it does not recreate the original source or resume from the offset where it stopped. If resuming from a checkpoint is required, persist the checkpoint and create a new publisher starting from that position.

## 6. Synchronous Errors When Constructing the Inner Publisher

A `flatMap` mapper can throw an exception right while constructing the publisher, before returning the inner publisher. Reactor catches exceptions thrown by the mapper and turns them into an error of the `flatMap` operator itself. An `onErrorResume` attached to the inner publisher only exists if the mapper actually returned that publisher.

An easily missed example:

```java
Flux<Result> results = inputs.flatMap(input -> {
    validateShape(input); // May throw an exception right here.
    return remoteService.process(input)
        .onErrorResume(this::recoverRemoteFailure);
});
```

If `validateShape` throws an exception, the expression returning the inner publisher has not even been evaluated; the inner `onErrorResume` cannot catch that error.

If you need both publisher construction and the processing call inside the same recovery scope, use `Mono.defer` or `Flux.defer`:

```java
Flux<Result> results = inputs.flatMap(input ->
    Mono.defer(() -> {
        validateShape(input);
        return remoteService.process(input);
    })
    .onErrorResume(error -> recoverFor(input, error))
);
```

The `defer` supplier runs when the inner publisher is subscribed. A synchronous exception from `validateShape` is converted into an `onError` on the inner publisher and can be handled by `onErrorResume` at the same level.

Do not wrap every mapper mechanically in `defer`. Use it when logic can throw during publisher creation and you want that error scoped to the individual element.

## 7. `onErrorResume`, `onErrorReturn`, `onErrorComplete`, and `onErrorMap`

Error-handling operators have different semantics. Choose according to what downstream needs to receive.

| Operator | Effect | Does the Error Still Travel Downstream? |
|---|---|---|
| `onErrorResume` | Switches to a replacement publisher. | No if the replacement publisher completes normally; new errors from the fallback can still travel downstream. |
| `onErrorReturn` | Emits a fallback value and completes. | No if the fallback value is emitted successfully. |
| `onErrorComplete` | Converts the error into an empty completion. | No; downstream only sees complete. |
| `onErrorMap` | Transforms the exception type. | Yes; remains a terminal error. |
| `doOnError` | Observes the error for logging/metrics. | Yes; the error continues downstream. |

Simple value fallback example:

```java
Mono<Profile> profile = profileClient.findById(id)
    .onErrorReturn(Profile.anonymous());
```

Example mapping a technical error to an application error:

```java
Mono<Profile> profile = profileClient.findById(id)
    .onErrorMap(TimeoutException.class,
        error -> new ProfileServiceUnavailableException(id, error));
```

`onErrorMap` does not recover the publisher. It swaps the exception and still emits `onError`. If you put `onErrorMap` inside an inner publisher without a subsequent recovery operator, the error still escapes `flatMap` and can terminate the outer stream.

### Inner vs. Outer `onErrorComplete` Also Differ

If placed inside the inner publisher, the element's error is turned into completion for that inner publisher. `flatMap` can continue with other elements, though downstream receives no output for the failing element.

If placed after `flatMap`, the entire stream's error is turned into completion; remaining source elements are not automatically processed.

Only ignore errors when business rules permit it. For batches requiring per-element reporting, a `Rejected` result is usually better than silently dropping the element.

## 8. `doOnError` Only Observes; It Does Not Recover

`doOnError` is suitable for logging, incrementing metrics, or recording diagnostics. It does not replace the error with another result:

```java
Flux<Result> results = source
    .flatMap(this::process)
    .doOnError(error -> log.error("Batch failed", error));
```

If `process` emits an error, `doOnError` runs the callback and then the error continues to the subscriber. The stream still terminates with an error.

To log per-element errors while continuing, put the callback inside the inner publisher:

```java
Flux<Result> results = source.flatMap(item ->
    process(item)
        .doOnError(error -> log.warn(
            "Item {} failed: {}", item.id(), error.toString()
        ))
        .onErrorResume(error ->
            Mono.just(Result.failed(item.id(), classify(error)))
        )
);
```

Do not log sensitive payloads or personal data. Use controlled correlation IDs and metrics with bounded cardinality.

## 9. `onErrorContinue` Is Not a Safe Default Solution

`onErrorContinue` looks tempting because its name suggests skipping failing elements and continuing. However, this operator has semantics that depend on upstream operators supporting continue mode, and errors can be handled at a different point than where the operator is placed. It is not a general mechanism for turning any pipeline failure into a per-element failure.

Risks of using `onErrorContinue` as a default policy:

- Not all publishers or operators support continue behavior identically.
- Side effects may already have occurred partially before the error was emitted.
- Dropping an element can lose business auditability if not recorded explicitly.
- Readers struggle to determine precisely which element was dropped and in which operator.
- Source errors or certain terminal errors cannot simply be treated as a single-element mapping error.

For business batches, a clearer approach is placing `onErrorResume` inside the inner publisher and returning a result type representing success/failure:

```java
Flux<ItemOutcome> outcomes = items.flatMap(item ->
    process(item)
        .map(value -> ItemOutcome.success(item.id(), value))
        .onErrorResume(error ->
            Mono.just(ItemOutcome.failure(item.id(), classify(error)))
        ),
    10
);
```

Failure outcomes become structured data. The caller can count them, store reports, resubmit retryable items, or send permanent failures to a DLQ.

## 10. When to Use `flatMapDelayError`

Reactor provides error-delaying operators such as `flatMapDelayError`. They allow remaining inner publishers to continue some of their work before the error is propagated downstream.

```java
Flux<Result> results = source.flatMapDelayError(
    this::process,
    8,
    16
);
```

This is a different policy from per-element recovery:

- `flatMapDelayError` delays emitting the terminal error while letting remaining inner publishers complete according to the operator's semantics.
- Eventually downstream still receives an error if any errors were retained.
- It does not automatically turn each error into `Result.failure`.
- It does not guarantee an infinite source will end so the delayed error can be emitted.

Use delay-error when a batch should give in-flight tasks a chance to finish before reporting a composite error. Use `onErrorResume` inside the inner publisher when business logic requires an individual outcome per element and expects the outer stream to complete normally.

## 11. Scoping Retries Properly

Retry is also affected by operator placement. If retry is placed after `flatMap`, one inner publisher failing can cause the entire source to be re-subscribed. With cold sources, previously processed elements may be re-emitted and duplicate side effects.

Avoid:

```java
Flux<Receipt> receipts = orderIds
    .flatMap(orderService::createReceipt)
    .retryWhen(Retry.max(2));
```

When one inner publisher errors, an outer retry can re-subscribe to the whole source chain. If `createReceipt` already wrote data for earlier orders, those orders may be processed again.

If you only want to retry a single element's operation, place retry inside the inner publisher:

```java
Flux<Receipt> receipts = orderIds.flatMap(orderId ->
    Mono.defer(() -> orderService.createReceipt(orderId))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(1))
            .filter(this::isTransient))
        .onErrorResume(PermanentOrderException.class, error ->
            auditService.recordRejected(orderId, error)
                .then(Mono.empty())
        ),
    8
);
```

Retry inside the inner publisher re-subscribes only the operation for that `orderId`. Still, if the write already succeeded on the server while the response was lost, retry can repeat the side effect. Use idempotency keys or naturally idempotent operations.

## 12. Do Not Let a Fallback Hide Errors of the Fallback Itself

`onErrorResume` replaces the failing publisher with a new one. If the fallback publisher also errors, the new error travels downstream:

```java
Mono<Report> report = reportService.load(id)
    .onErrorResume(ReportUnavailableException.class, error ->
        cache.load(id)
    );
```

If `cache.load` emits an error, the entire `report` publisher still terminates with an error. Never assume having a fallback means every error is recovered.

If you need to distinguish primary errors from fallback errors, you can map the fallback error into an exception carrying both causes or record the original error before switching branches. Avoid chaining multiple untyped `onErrorResume` operators, as that obscures where errors originated.

For inner publishers, if a fallback for a failing item fails, you must still decide whether an audit or DLQ write failure should stop the batch—because the failure could not be durably recorded—or go to a separate operational channel. That decision must reflect data guarantees rather than merely keeping the pipeline green.

## 13. Result Types for Partial-Failure Batches

A batch typically has three outcome categories:

1. Success: the element was processed and has an output value.
2. Business failure: the element is invalid or disallowed; it must be recorded without necessarily stopping the batch.
3. Infrastructure failure: database/broker/service unavailable; may require halting the batch, retrying, or letting the system resume from a checkpoint.

Do not collapse all of them into an empty fallback. Use an explicit result type:

```java
sealed interface ItemOutcome {
    record Success(String itemId, ProcessedValue value)
        implements ItemOutcome {}

    record Rejected(String itemId, String reason)
        implements ItemOutcome {}

    record Deferred(String itemId, String cause)
        implements ItemOutcome {}
}
```

The pipeline can turn business errors into `Rejected`, exhausted transient errors into `Deferred`, and let severe failures such as a disconnected source propagate outward so the batch coordinator can decide to stop:

```java
Flux<ItemOutcome> outcomes = items.flatMap(item ->
    Mono.defer(() -> processor.process(item))
        .map(value -> (ItemOutcome) new ItemOutcome.Success(item.id(), value))
        .onErrorResume(ValidationException.class, error ->
            Mono.just(new ItemOutcome.Rejected(item.id(), error.getMessage()))
        )
        .onErrorResume(TemporaryDependencyException.class, error ->
            Mono.just(new ItemOutcome.Deferred(item.id(), "DEPENDENCY_UNAVAILABLE"))
        ),
    12
);
```

This example converts only two explicitly identified error types into data. Other errors remain terminal errors and can end the batch. Avoid catching `Throwable` or generic `Exception` and turning it into `Rejected`, because programming bugs and severe system failures can be masked.

## 14. Testing the Difference with `StepVerifier`

Testing is a reliable way to prove recovery scope matches intent. Use `concatMap` in deterministic examples so emission order does not depend on inner publisher completion speed.

### Test Incorrect Recovery Outside `flatMap`

```java
Flux<Integer> process(int value) {
    if (value == 2) {
        return Flux.error(new IllegalStateException("bad item"));
    }
    return Flux.just(value);
}

Flux<Integer> batch = Flux.just(1, 2, 3)
    .concatMap(this::process)
    .onErrorResume(error -> Flux.just(-1));

StepVerifier.create(batch)
    .expectNext(1, -1)
    .verifyComplete();
```

The source publisher emitted element 1. When element 2 failed, `concatMap` emitted an error outward and did not process element 3. The outer `onErrorResume` replaced the remainder with `-1`. The test clearly demonstrates that element 3 does not automatically continue.

### Test Correct Recovery Inside the Inner Publisher

```java
Flux<Integer> batch = Flux.just(1, 2, 3)
    .concatMap(value -> process(value)
        .onErrorResume(error -> Flux.just(-value))
    );

StepVerifier.create(batch)
    .expectNext(1, -2, 3)
    .verifyComplete();
```

Element 2's inner publisher converts its error into `-2` and completes. `concatMap` proceeds to subscribe to element 3's inner publisher. The test proves recovery is applied per item.

### Test That Source Errors Still Terminate the Outer Stream

```java
Flux<Integer> source = Flux.concat(
    Flux.just(1, 2),
    Flux.error(new SourceUnavailableException())
);

Flux<Integer> batch = source.concatMap(value -> process(value)
    .onErrorResume(error -> Flux.just(-value))
);

StepVerifier.create(batch)
    .expectNext(1, 2)
    .expectError(SourceUnavailableException.class)
    .verify();
```

Recovery inside the mapper does not catch a source error occurring after emitted elements. If you want to handle source errors, you need a separate policy at the source or coordinator layer.

## 15. Testing Concurrent Inner Publishers

With `flatMap`, result order is non-deterministic. Do not write tests assuming which element finishes first when inner publisher durations differ. Check the result set or use `collectList()` and sort in the test when order is not part of the contract.

```java
Flux<ItemOutcome> outcomes = items.flatMap(item ->
    processor.process(item)
        .map(value -> ItemOutcome.success(item.id(), value))
        .onErrorResume(ValidationException.class, error ->
            Mono.just(ItemOutcome.rejected(item.id(), "INVALID"))
        ),
    8
);

StepVerifier.create(outcomes.collectList())
    .assertNext(values -> {
        assertEquals(3, values.size());
        assertTrue(values.stream().anyMatch(
            value -> value.itemId().equals("item-2")
                && value.isRejected()
        ));
    })
    .verifyComplete();
```

This snippet uses illustrative factories/accessors on `ItemOutcome`; adjust to match your actual result type. Tests should verify every item has a corresponding outcome and no item is silently lost.

Cases to include in the suite:

- An inner publisher hits a business failure and is replaced with a failure outcome.
- An inner publisher hits an unrecovered infrastructure failure and ends the batch per policy.
- The fallback publisher also fails; the fallback error must be observable.
- A synchronous error in the mapper is wrapped with `defer` and recovered at the right scope.
- An outer source error is not mistaken for an item error.
- Retry repeats only the corresponding inner publisher without replaying side effects of earlier items.
- Downstream cancellation propagates to active inner publishers.
- Concurrent inner publishers do not exceed the configured bound.

## 16. Common Design Pitfalls

### Using One Shared Fallback for the Whole Batch

An `onErrorResume` at the end of the pipeline turns a single item's failure into a batch-level fallback. The caller loses visibility into which item failed, and remaining items may go unprocessed. Use per-item outcomes when the batch must continue.

### Catching Every Exception and Returning `Mono.empty()`

This turns programming bugs, infrastructure outages, and business errors into missing data. Catch specific meaningful exception types and record failures completely.

### Assuming `doOnError` Keeps the Stream Going

`doOnError` only observes. If recovery is needed, use `onErrorResume`, `onErrorReturn`, or an operator with matching semantics.

### Using `onErrorContinue` to Skip All Errors

Behavior depends on upstream operators and can mask bugs. For per-item processing, modeling errors as explicit outcomes inside the inner publisher is clearer.

### Placing Retry Outside the Whole Batch

The source can be re-subscribed and already-processed items can be re-emitted. Place retry inside the inner publisher when only that item's operation should be retried, and protect side effects with idempotency.

### Forgetting Errors from Fallbacks or Audits

A recovery branch can also fail. Explicitly decide whether audit/DLQ errors may halt the batch or require a separate recording channel.

### Failing to Distinguish Source Errors from Item Errors

Broker failures, file read errors, or source query errors can occur outside the mapper. A separate policy is needed for source lifecycle and checkpointing.

## 17. Workflow for Locating the Right Recovery Scope

When a stream stops prematurely, trace which publisher owns the error:

1. Identify the first operator that emits `onError`.
2. Determine whether the error comes from the outer source, the mapper, an inner publisher, or a downstream operator.
3. Determine the business recovery scope: one value, one item, one partition, or the whole batch.
4. Place the recovery operator inside the publisher corresponding to that scope.
5. Convert only classified errors into fallbacks; let unrecoverable errors reach the coordinator layer.
6. If retrying, place retry around the retryable operation and guard against duplicate side effects.
7. Test item failures, source failures, and fallback failures with `StepVerifier`.
8. Check cancellation, concurrency, and failure recording.

A helpful question when reading a pipeline is: "If this publisher emits `onError`, which part of the stream has already terminated?" Answering that question guides placing `onErrorResume` and `retryWhen` in the right scope, avoiding turning a local failure into a failure of the entire batch.

## 18. Checklist for Properly Scoped Error Recovery

- Understand that `onError` is a terminal signal of the current publisher.
- Do not expect `onErrorResume` outside `flatMap` to resume an already-terminated source.
- Place `onErrorResume` inside the inner publisher when isolating per-element errors.
- Use `Mono.defer`/`Flux.defer` if publisher-creation logic can throw synchronously and needs per-item recovery.
- Handle outer source errors at a separate layer.
- Choose `concatMap`, `flatMap`, or `flatMapSequential` based on ordering and concurrency requirements.
- Distinguish fallback recovery from exception translation via `onErrorMap`.
- Use `doOnError` for observation, not as a recovery mechanism.
- Avoid using `onErrorContinue` as a general batch policy.
- Use `flatMapDelayError` when delaying aggregate errors, without confusing it with per-item fallbacks.
- Place retry inside the inner publisher when only that item's operation needs retrying.
- Use idempotency for operations with side effects that may execute repeatedly.
- Keep failure outcomes structured so they can be audited, retried, or sent to a DLQ.
- Test item failures, source failures, fallback failures, retries, and cancellation with `StepVerifier`.

Properly scoped error recovery prevents one invalid element from halting remaining independent elements. Identify which publisher owns each error and place fallbacks or retries inside that exact scope. Source errors and batch-wide failures still belong at the coordination layer; keeping these scopes distinct makes reactive pipelines predictable, testable, and free from hiding system-level failures.
