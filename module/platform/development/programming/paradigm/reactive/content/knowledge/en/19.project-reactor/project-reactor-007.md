# then, thenReturn, and Handling Mono<Void>

In a reactive pipeline, many operations only need to signal that the work is done: saving an audit log, sending a notification, recording history, or acknowledging a command. These operations do not need to return a payload to the next step, yet the caller still needs to know whether they completed successfully or raised an error. In Project Reactor, the type `Mono<Void>` represents a task whose outcome is a completion signal without emitting any data element.

The operators `then`, `thenReturn`, and `thenMany` help chain such work in order. They ignore the payload of the preceding publisher, wait for it to complete successfully, and only then transition to the next publisher or emit a fixed value. Understanding these semantics helps you write sequential pipelines, avoid calling `flatMap` on a source that emits no elements, and avoid mistaking empty completion for an error.

## 1. Mono<Void> Represents Completion Without Payload

`Mono<T>` can emit at most one element and complete, complete empty, or terminate with an error. With `Mono<Void>`, the publisher does not emit a `Void` value; it represents an operation that has only a terminal status:

```java
Mono<Void> saveAudit = auditRepository.save(entry).then();
Mono<Void> sendNotice = notificationClient.send(message);
```

`saveAudit` ignores the object returned by the repository and retains only the completion or error signal. `sendNotice` also typically has the type `Mono<Void>` because sending a notification only needs to report success or failure.

The signals of a successfully completed operation can be pictured as:

```text
Publisher<Void>:  onSubscribe ---------------- onComplete
                  (no onNext)
```

If the operation fails, the publisher emits `onError` instead of `onComplete`:

```text
Publisher<Void>:  onSubscribe ---------------- onError(error)
                  (no onNext)
```

`Mono<Void>` therefore still carries important information. It indicates when the work finishes, whether an error occurred, and whether the subscription can be canceled, even without a payload.

## 2. then() Discards Payload and Keeps Only Completion

`then()` takes the current publisher, ignores all elements it emits, and returns a `Mono<Void>` that completes when the source completes successfully:

```java
Mono<Void> auditSaved = auditRepository.save(entry)
    .then();
```

If `auditRepository.save(entry)` emits an `AuditEntry`, that value is discarded. If the source completes empty, `then()` also completes normally. If the source emits an error, the error is preserved and the result does not complete successfully.

`then()` is useful when an operation returns a payload, yet the next layer only cares whether it finished. For instance, a service saves a record and returns only completion status:

```java
public Mono<Void> recordAccess(AccessEvent event) {
    return accessRepository.save(event).then();
}
```

The caller can chain this operation with other work without carrying the saved object along:

```java
Mono<Void> workflow = accessService.recordAccess(event)
    .then(notificationClient.notifyAccess(event));
```

The notification publisher is subscribed to only after the access-recording operation completes successfully.

## 3. then(Mono<V>) Chains the Next Task

The `then(other)` overload discards the payload of the current source, waits for it to complete successfully, and then subscribes to the `other` publisher. The result type is the type of the next publisher:

```java
Mono<Receipt> receipt = orderRepository.save(order)
    .then(receiptService.createFor(order));
```

Here, the result of `save` is not emitted downstream. Once `save` completes, Reactor subscribes to `receiptService.createFor(order)` and forwards that publisher's `Receipt` result to the subscriber.

With two completion-only operations, they can be chained directly:

```java
Mono<Void> workflow = inventoryService.reserve(command)
    .then(paymentService.authorize(command))
    .then(notificationService.sendConfirmation(command));
```

The order is expressed in the pipeline: `reserve` completes first, then `authorize`; `authorize` completes first, then `sendConfirmation`. If any step emits an error, subsequent steps are not subscribed to along the success path and the error flows to the subscriber.

```mermaid
flowchart LR
    A[reserve] -->|complete| B[authorize]
    B -->|complete| C[send confirmation]
    A -. error .-> E[onError]
    B -. error .-> E
    C -. error .-> E
```

To guarantee this ordering, each method must return a reactive publisher representing its entire unit of work. If a method performs side effects immediately upon being called and then returns a publisher, evaluating the `other` argument may start the work prematurely. When you need to defer creating the next publisher as well, use `Mono.defer`:

```java
Mono<Void> workflow = inventoryService.reserve(command)
    .then(Mono.defer(() -> paymentService.authorize(command)))
    .then(Mono.defer(() -> notificationService.sendConfirmation(command)));
```

With well-designed reactive APIs, calling a method usually only assembles a publisher, and work starts when the publisher is subscribed to. `defer` is helpful when ensuring the supplier runs only after the prior step completes, or when each subscription must build a fresh publisher.

## 4. thenReturn(value) Emits a Fixed Value After Completion

`thenReturn(value)` ignores all elements from the current source, waits for the source to complete successfully, and then emits the exact value provided:

```java
Mono<String> result = auditRepository.save(entry)
    .thenReturn("AUDIT_RECORDED");
```

If saving the audit succeeds, the subscriber receives `"AUDIT_RECORDED"` and then `onComplete`. If saving the audit errors, the subscriber receives `onError` and does not receive the fallback value. Thus, `thenReturn` is not an error-fallback operator; it only produces a payload after normal completion.

A common pattern is preserving the original object after a secondary operation finishes:

```java
Mono<Order> savedOrder = orderRepository.save(order)
    .flatMap(saved -> auditRepository.save(AuditEntry.created(saved))
        .thenReturn(saved));
```

`flatMap` receives `saved` from saving the order. The audit publisher may emit an audit object, but `thenReturn(saved)` ignores that payload and re-emits the order once the audit completes. If the audit fails, the order is not emitted to the caller on the success path.

When the value to emit must be computed after the previous work completes, use `then(Mono.fromSupplier(...))` or `then(Mono.defer(...))` rather than computing the value too early:

```java
Mono<Receipt> receipt = orderRepository.save(order)
    .then(Mono.fromSupplier(() -> receiptFactory.create(order)));
```

`thenReturn` takes a value already present at pipeline assembly time. That fits fixed values or already-ready objects; a supplier fits better when creating the value has a cost or depends on execution timing.

## 5. thenMany Chains a Multi-Element Publisher

If the first task must complete before starting a `Flux`, use `thenMany(other)`:

```java
Flux<LineItem> items = orderRepository.save(order)
    .thenMany(lineItemRepository.findByOrderId(order.getId()));
```

The order-saving publisher might emit an object, but that payload is ignored. Once saving completes successfully, Reactor subscribes to `findByOrderId` and forwards the `LineItem` elements downstream. The result type is `Flux<LineItem>`.

Another example is recording session start before streaming events for that session:

```java
Flux<Event> events = sessionRepository.open(sessionId)
    .thenMany(eventRepository.streamForSession(sessionId));
```

If opening the session errors, the event stream is not subscribed to. If opening succeeds and the event source is empty, the result still completes empty normally. If the event source emits an error, the error propagates to the subscriber.

## 6. Distinguishing then from map and flatMap

`map` and `flatMap` require an `onNext` element to invoke the mapper. `Mono<Void>` emits no elements, so the mapper is never called. This is why `map` cannot be used to chain a step after a `Mono<Void>` task:

```java
Mono<Void> save = repository.save(entity).then();

// Does not run mapper because save emits no onNext.
Mono<String> wrong = save.map(ignored -> "saved");
```

Use `thenReturn` if you only need to emit a value after completion, or `then` if you need to subscribe to the next publisher:

```java
Mono<String> status = save.thenReturn("saved");
Mono<Void> nextStep = save.then(nextService.execute());
```

| Operator | Needs `onNext` from Source? | Purpose |
| --- | --- | --- |
| `map` | Yes | Transform the current payload |
| `flatMap` | Yes | Use the current payload to create the next publisher |
| `then()` | No | Discard payload, keep only completion |
| `then(other)` | No | Wait for source completion, then run another publisher |
| `thenReturn(value)` | No | Wait for source completion, then emit a fixed value |
| `thenMany(other)` | No | Wait for source completion, then run a multi-element publisher |

If the next step needs the previous step's data, use `flatMap` or `map` depending on the returned publisher. If the next step simply needs to run after the previous step completes, `then` expresses the intent more clearly.

## 7. An Empty-Completing Mono<Void> Does Not Mean Failure

A successfully completed `Mono<Void>` emits no `onNext`. Therefore, you cannot distinguish "operation succeeded with no payload" from "publisher empty because no data was found" simply by checking emptiness downstream. For `Void`, empty completion is the normal success contract.

This matters when using `switchIfEmpty`:

```java
Mono<Void> save = repository.save(entity).then();

Mono<Void> result = save.switchIfEmpty(
    Mono.error(new IllegalStateException("No save result"))
);
```

The fallback branch will trigger when `save` completes normally because `Mono<Void>` emits no elements. The code above thus turns a successful operation into an error. Do not use `switchIfEmpty` to check success/failure of `Mono<Void>`; let failures propagate via `onError`, or change the contract so the operation emits an explicit result type like `Mono<SaveResult>`.

Similarly, `zip` requires each source to emit an element to build a tuple. A `Mono<Void>` source emits no payload and is therefore unsuitable for pairing values with `zip`:

```java
Mono<Tuple2<Void, User>> wrong = saveAudit.zipWith(userRepository.findById(userId));
```

If you need to wait for multiple completion-only tasks to finish, use `Mono.when(...)`. If they need to run sequentially, use `then`:

```java
Mono<Void> parallelTasks = Mono.when(
    auditRepository.save(entry).then(),
    metricsClient.record(event)
);

Mono<Void> sequentialTasks = auditRepository.save(entry)
    .then(metricsClient.record(event));
```

`Mono.when` subscribes to the sources so they progress concurrently and completes when all sources complete; `then` subscribes to the next publisher only after the prior publisher completes. Choose based on whether the tasks are independent or dependent.

## 8. Errors and Cancellation in a then Chain

`then` transitions to the next publisher only after the preceding source completes normally. If the source emits `onError`, the next publisher is not subscribed to and the error passes straight downstream:

```java
Mono<Void> workflow = firstStep()
    .then(secondStep())
    .then(thirdStep());
```

If `secondStep()` errors, `thirdStep()` does not run. To recover from an error before continuing, place the error-handling operator in the right position:

```java
Mono<Void> workflow = firstStep()
    .onErrorResume(RecoverableException.class, error -> recoveryStep())
    .then(secondStep());
```

Here, `secondStep` runs only if `firstStep` completes successfully or its error is successfully recovered. If recovery also errors, the error continues downstream.

When downstream cancels while a step is running, the active subscription is canceled according to the publisher's capabilities. Subsequent steps that have not yet been subscribed to will not run. If the active publisher wraps a blocking API that does not support cancellation, the underlying work may still continue even though the pipeline was canceled.

## 9. Do Not Call subscribe Inside a then Chain

The `then` operators are designed to connect publishers within a single subscription. Do not call `subscribe()` inside a callback just to trigger the next task:

```java
// Avoid: creates a detached subscription and returns before the next step finishes.
Mono<Void> wrong = firstStep()
    .doOnSuccess(ignored -> secondStep().subscribe());
```

The caller cannot wait for `secondStep`, receive its errors through the `wrong` publisher, or cancel it under the same lifecycle. Return the publisher from `then`:

```java
Mono<Void> correct = firstStep()
    .then(Mono.defer(() -> secondStep()));
```

That way, errors and cancellation of the second step belong to the same chain as the first step. The layer owning the subscription can manage the entire workflow through a single publisher.

## 10. Testing then and Mono<Void> with StepVerifier

`StepVerifier` verifies that a `Mono<Void>` completes without emitting any elements:

```java
Mono<Void> completion = Mono.fromRunnable(() -> auditLog.write("created"));

StepVerifier.create(completion)
    .verifyComplete();
```

Testing `thenReturn` confirms the value only appears after the preceding publisher completes:

```java
StepVerifier.create(Mono.just("ignored").thenReturn("done"))
    .expectNext("done")
    .verifyComplete();
```

Error tests verify that the subsequent publisher does not replace the source error:

```java
StepVerifier.create(
        Mono.error(new IllegalStateException("save failed"))
            .thenReturn("saved")
    )
    .expectErrorMessage("save failed")
    .verify();
```

You can verify step ordering using a recording list:

```java
List<String> steps = new ArrayList<>();

Mono<Void> workflow = Mono.fromRunnable(() -> steps.add("first"))
    .then(Mono.fromRunnable(() -> steps.add("second")))
    .then(Mono.fromRunnable(() -> steps.add("third")));

StepVerifier.create(workflow)
    .verifyComplete();

assertEquals(List.of("first", "second", "third"), steps);
```

Add tests for when each step errors, when the first step completes empty, and when the subscriber cancels. With `Mono<Void>`, do not use `expectNext` to wait for a success value; use `verifyComplete()` to verify the completion-only contract.

## 11. Choosing the Operator by the Next Step's Semantics

Determine whether the next step needs data or only needs to wait for the prior work to finish. If it needs to transform the current payload, use `map`. If it needs that data to invoke another publisher, use `flatMap`. If you only need to chain completion-only operations, use `then`. If you want to emit a fixed value after an operation completes, use `thenReturn`. If you want to start a `Flux` after a single operation, use `thenMany`.

`Mono<Void>` clearly represents an operation without payload that still carries complete/error/cancel status. Do not treat empty completion as an error, do not use `switchIfEmpty` to check success of a `Mono<Void>`, and do not use `zip` to combine a source that emits no elements. When chaining work with `then`, steps in the same subscription can propagate errors, cancellation, and lifecycle policies seamlessly across the Project Reactor pipeline.
