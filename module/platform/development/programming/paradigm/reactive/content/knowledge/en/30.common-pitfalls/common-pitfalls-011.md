# Confusing Empty Completion, Mono<Void>, and a Value Needed for Coordination

In Reactor, a Publisher can complete successfully without emitting any element. This is normal behavior, not an error. However, confusing an empty completion signal with a value-bearing result can cause pipelines to skip callbacks inside `flatMap`, prevent `zip` combinator functions from running, or trigger `switchIfEmpty` branches unexpectedly.

`Mono<Void>` is common for operations that only indicate completion, such as deleting records, dispatching commands, or writing audit logs. It can signal whether the operation succeeded or failed, but it does not emit a `Void` value for downstream use. When coordinating multiple operations or returning data after a `Mono<Void>` operation, choose operators according to their exact meaning: `then` for sequential chaining, `thenReturn` to emit a value after completion, `when` to await multiple operations finishing, and `zip` to combine values that are actually emitted.

This lesson belongs to the **Common Pitfalls** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on the differences between empty completion, `Mono<Void>`, and a value-bearing element when coordinating Publishers.

## Three Distinct Outcomes: Value, Empty, and Error

A `Mono<T>` can terminate in three ways:

| Outcome | Signals | Meaning |
|---|---|---|
| Value | `onNext(value)` then `onComplete()` | A result was emitted successfully |
| Empty completion | `onComplete()` without `onNext` | No element to emit, yet the stream completed normally |
| Failure | `onError(error)` | The stream terminated with an error |

Example:

~~~java
Mono<String> found = Mono.just("customer-42");
Mono<String> missing = Mono.empty();
Mono<String> failed = Mono.error(
    new IllegalStateException("database unavailable")
);
~~~

`missing` does not mean the database encountered an error. It can represent a record not found or a valid operation that produces no output. `failed` is the error branch. Do not turn every empty case into an error if business rules treat "no data" as a normal outcome.

In Reactive Streams, `onComplete` is a successful termination signal carrying no payload. `onError` is a failure termination signal carrying an exception. Only `onNext` carries a data element. Therefore, "the Publisher completed" and "the Publisher emitted a value" are two separate conditions.

## Mono<Void> Represents an Operation That Emits No Data

In Java, `Void` is a reference type with no ordinary instance to emit as a result. A `Mono<Void>` normally emits only a completion or error signal:

~~~java
Mono<Void> deleteCustomer(String customerId) {
    return customerRepository.deleteById(customerId);
}
~~~

The method's contract states that the caller can wait for the delete operation to finish and handle any error. The caller receives neither a `Customer` nor a `Void` value via `onNext`.

This is an appropriate declaration for operations such as:

- Deleting a record.
- Sending a notification where the caller only needs to know the operation completed.
- Writing an audit entry or updating state that needs no return payload.
- Executing a command whose business outcome has no output element.

Do not return `Mono<Void>` merely to discard a useful result. If the caller needs to know which record was deleted, how many rows were updated, or a transaction ID, keep that result type in the contract:

~~~java
Mono<Long> deleteCustomer(String customerId) {
    return database.sql("delete from customer where id = :id")
        .bind("id", customerId)
        .fetch()
        .rowsUpdated();
}
~~~

In this example, `Mono<Long>` emits the affected row count. Switching it to `Mono<Void>` would throw away that information.

## Why Does flatMap Not Run on Mono<Void>?

`flatMap` requires an `onNext` element to invoke its mapping function. When the source completes empty, there is no value to pass into the lambda:

~~~java
Mono<Void> deleted = deleteCustomer(customerId);

Mono<String> result = deleted.flatMap(ignored ->
    Mono.just("deleted")
);
~~~

The lambda inside `flatMap` is never invoked because `deleted` emits only `onComplete`. `result` also completes empty. This is the correct behavior under `flatMap`'s contract, not a scheduler or subscription bug.

If you only need to run the next step after the operation completes, use `then`:

~~~java
Mono<String> result = deleted.then(
    Mono.just("delete-request-finished")
);
~~~

If you need to emit a fixed value after the operation completes, use `thenReturn`:

~~~java
Mono<String> result = deleted.thenReturn("deleted");
~~~

`then` and `thenReturn` ignore elements of the preceding Publisher, wait for it to complete normally, and then proceed. If the preceding Publisher emits an error, the error propagates downstream and the next Publisher never runs. If the subscription is cancelled before completion, the next step is not started either.

## Distinguishing then, thenReturn, and flatMap

These three operators are frequently misused when chaining operations:

| Operator | Condition to Run Next Step | Result |
|---|---|---|
| `flatMap(value -> next(value))` | Source emits a value | Emits result of the Publisher created from that value |
| `then(nextPublisher)` | Source completes normally, with or without a value | Emits result of the next Publisher |
| `thenReturn(value)` | Source completes normally | Emits the fixed value and completes |

Example with an order:

~~~java
Mono<Order> order = orderRepository.findById(orderId);

// Needs the Order value to determine the next step.
Mono<Invoice> invoice = order.flatMap(
    foundOrder -> invoiceService.create(foundOrder)
);

// Only needs to wait for the delete operation to finish, then emit a fixed message.
Mono<String> deleteMessage = orderRepository.deleteById(orderId)
    .thenReturn("delete completed");
~~~

`flatMap` fits when the next step depends on the emitted data. `then` fits when the relationship is purely completion order. Use `thenReturn` when the operation produces no payload, yet the calling layer still needs an application-defined confirmation value.

If you need to preserve an earlier value across a `Mono<Void>` operation, keep it in scope inside the lambda and re-emit it after the operation completes:

~~~java
Mono<Order> reserveAndKeepOrder(Order order) {
    return inventoryService.reserve(order)
        .thenReturn(order);
}
~~~

Here `reserve` only signals completion. `thenReturn(order)` re-emits the `order` object after reservation succeeds. If reservation fails, `order` is not emitted downstream as if the operation had succeeded.

## then Does Not Run in Parallel

`then` enforces sequence: the first Publisher must complete before the next Publisher is subscribed. For example:

~~~java
Mono<Void> sequential = writeOrder(order)
    .then(writeAudit(order));
~~~

`writeAudit` starts only after `writeOrder` completes normally. This is the right choice if the audit must be written after the order write completes or if the second step depends on side effects of the first.

If two operations are independent and can run concurrently, use `Mono.when`:

~~~java
Mono<Void> bothCompleted = Mono.when(
    refreshSearchIndex(order),
    publishMetrics(order),
    writeAudit(order)
);
~~~

`Mono.when` subscribes to the sources and completes when all complete normally. It returns `Mono<Void>` because the goal is coordinating completion signals rather than combining payloads. If one source emits an error, `when` can terminate with an error and cancel remaining sources; use `whenDelayError` if you need to wait for all sources to finish before aggregating errors per the operator's contract.

To emit a result after all independent operations complete:

~~~java
Mono<Receipt> result = Mono.when(
        writeAudit(order),
        refreshSearchIndex(order)
    )
    .thenReturn(receipt);
~~~

`receipt` is emitted only after all Publishers in `when` complete normally. Do not use `when` if the operations must run sequentially or depend on each other's output data.

## Why Cannot zip Combine Mono<Void>?

`zip` requires each source to emit an element to construct a tuple or invoke the combinator function. `Mono<Void>` completes without emitting an element, so it supplies no value to `zip`:

~~~java
Mono<Tuple2<Customer, Void>> combined = Mono.zip(
    customerRepository.findById(customerId),
    writeAudit(customerId)
);
~~~

The audit Publisher does not emit `onNext`. Consequently, `zip` cannot build a `Tuple2` and the combined result completes empty (or terminates with an error if a source fails). The combinator lambda never runs.

Do not use `zip` to express "wait for both operations to finish." Use `Mono.when` for that requirement:

~~~java
Mono<Void> completed = Mono.when(
    customerRepository.updateStatus(customerId, "ACTIVE"),
    writeAudit(customerId)
);
~~~

`zip` is for combining values; `when` is for coordinating completion signals. This is the key distinction whenever one of the sources has type `Mono<Void>`.

One detail to watch for: when a source inside `zip` completes empty, the operator can short-circuit and cancel the other sources. With nested `zip` structures, short-circuiting can even prevent some Publishers from being subscribed at all. Do not put mandatory side effects inside a `zip` source on the assumption that `zip` is guaranteed to subscribe and run every source. If every operation must execute, coordinate with `when` or build an explicit sequential pipeline.

## When You Need Both a Value and a Value-Less Operation

A common case is loading a customer, writing an audit entry, and returning the customer:

~~~java
Mono<Customer> customerWithAudit(String customerId) {
    return customerRepository.findById(customerId)
        .flatMap(customer ->
            writeAudit(customer.id())
                .thenReturn(customer)
        );
}
~~~

The outer `flatMap` needs a `Customer` to start the audit. `writeAudit` returns `Mono<Void>`, so `thenReturn(customer)` retains the already-loaded data once the audit completes.

If two sources emit values and both values are needed for the next step, use `zip`:

~~~java
Mono<CustomerView> view = Mono.zip(
        customerRepository.findById(customerId),
        preferenceRepository.findByCustomerId(customerId)
    )
    .map(tuple -> CustomerView.from(
        tuple.getT1(),
        tuple.getT2()
    ));
~~~

If one source may have no data, standard `zip` completes empty when it cannot gather all values. Decide explicitly whether business logic wants to drop the result, use a default value, or preserve the "absent" state.

## Combining Optional Values Without Losing Empty State

Suppose a customer may not have optional preferences. Replacing an empty result with a default object could mislead downstream into confusing "no preferences" with "default preferences." You can use `singleOptional()` to turn both present and absent cases into an `Optional` element:

~~~java
Mono<CustomerView> view = Mono.zip(
        customerRepository.findById(customerId).singleOptional(),
        preferenceRepository.findByCustomerId(customerId).singleOptional()
    )
    .map(tuple -> CustomerView.from(
        tuple.getT1(),
        tuple.getT2()
    ));
~~~

When the repository finds no record, `singleOptional()` emits `Optional.empty()` instead of completing empty. Since each source now emits an `Optional`, `zip` can build the tuple. `CustomerView.from` can cleanly distinguish present data from absent data.

Another option is `defaultIfEmpty` or `switchIfEmpty`, but use a default value only when business rules explicitly define its meaning. Do not use a sentinel value that could collide with valid data.

`singleOptional()` is meant for a potentially empty `Mono<T>`. It does not produce a `Void` value for `Mono<Void>`; for operations that only signal completion, use `when`, `then`, or `thenReturn` as appropriate.

## switchIfEmpty Does Not Check Success of Mono<Void>

This is a subtle mistake that causes unintended side effects:

~~~java
Mono<Void> saved = repository.saveAudit(event);

Mono<Void> pipeline = saved.switchIfEmpty(
    writeFallbackAudit(event)
);
~~~

When `saved` completes successfully, it still emits no elements. Therefore, `switchIfEmpty` treats it as an empty completion and subscribes to `writeFallbackAudit`. The fallback can execute right after a succeeded operation.

`switchIfEmpty` makes sense for `Mono<T>` where the presence or absence of a value carries business meaning, such as looking up a record:

~~~java
Mono<Customer> customer = customerRepository.findById(customerId)
    .switchIfEmpty(Mono.error(
        new CustomerNotFoundException(customerId)
    ));
~~~

For `Mono<Void>`, if you need an action after success, use `then`. If you need a confirmation value, use `thenReturn`. If you need error handling, use `onErrorResume` or `onErrorMap`; never use `switchIfEmpty` to detect completion of a payload-less operation.

## doOnSuccess Can Receive null When a Mono Is Empty

`Mono.doOnSuccess` is invoked when a `Mono` completes successfully. If the `Mono` emitted a value, the callback receives that value; if the `Mono` completed empty, the callback receives `null`. Meanwhile, `doOnNext` runs only when an element is emitted:

~~~java
Mono<Void> delete = repository.deleteById(customerId)
    .doOnSuccess(ignored ->
        log.info("delete completed"));
~~~

With `Mono<Void>`, the `ignored` parameter will be `null` upon successful completion. Never call methods on that parameter:

~~~java
// Wrong: ignored is null for Mono<Void>.
delete.doOnSuccess(value -> log.info("result={}", value.toString()));
~~~

If you only want to log that the operation completed, use `doOnSuccess(ignored -> ...)` without dereferencing the value. `doOnTerminate` observes complete or error, while `doFinally` observes complete, error, and cancel. Remember that `doOnSuccess` does not run when the Publisher emits an error.

## Choosing the Service Return Contract

The return type should describe exactly what the caller needs:

| Need | Suitable Return Type | Reason |
|---|---|---|
| Only need to know operation completed or failed | `Mono<Void>` | No business payload |
| Need to return the saved record | `Mono<Entity>` | Caller needs the data after the operation |
| Need affected row count | `Mono<Long>` or suitable numeric type | Result carries business meaning |
| Need to represent presence/absence of a result | Empty `Mono<T>` or `Mono<Optional<T>>` | Distinguishes no data from a value |
| Need to await multiple independent operations completing | `Mono.when(...)` | Coordinates completion/error only |
| Need to combine multiple results | `Mono.zip(...)` | Each source must emit a value |
| Need to run next step after completion | `then(...)` | Sequential relationship, no prior payload needed |

Do not change `Mono<Entity>` to `Mono<Void>` just to avoid mapping data if the caller needs the entity. Conversely, do not emit a dummy object just to make `zip` work if the business logic only needs to wait for completion.

## Testing the Differences with StepVerifier

Tests should explicitly verify whether a `Mono` emits a value or completes empty:

~~~java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();

StepVerifier.create(Mono.just("saved"))
    .expectNext("saved")
    .verifyComplete();

StepVerifier.create(Mono.<String>error(
        new IllegalStateException("failed")))
    .expectErrorMessage("failed")
    .verify();
~~~

Verify that `flatMap` does not execute on `Mono<Void>`:

~~~java
AtomicBoolean called = new AtomicBoolean();

Mono<String> result = Mono.<Void>empty()
    .flatMap(ignored -> {
        called.set(true);
        return Mono.just("next");
    });

StepVerifier.create(result)
    .verifyComplete();

assertFalse(called.get());
~~~

Verify that `thenReturn` emits a value after completion:

~~~java
Mono<String> result = Mono.<Void>empty()
    .thenReturn("completed");

StepVerifier.create(result)
    .expectNext("completed")
    .verifyComplete();
~~~

Verify that `when` waits for operations to complete:

~~~java
Mono<Void> both = Mono.when(
    Mono.delay(Duration.ofMillis(10)).then(),
    Mono.delay(Duration.ofMillis(20)).then()
);

StepVerifier.create(both)
    .verifyComplete();
~~~

Verify that `zip` with an empty source does not invoke the combinator function:

~~~java
AtomicBoolean combinatorCalled = new AtomicBoolean();

Mono<String> zipped = Mono.zip(
    Mono.<String>empty(),
    Mono.just("value"),
    (left, right) -> {
        combinatorCalled.set(true);
        return left + right;
    }
);

StepVerifier.create(zipped)
    .verifyComplete();

assertFalse(combinatorCalled.get());
~~~

These tests do not need `block()` or `Thread.sleep`. When testing timing, use `StepVerifier.withVirtualTime` and compatible time sources to drive the virtual clock.

## Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Using `flatMap` after `Mono<Void>` | Lambda never runs because there is no `onNext` | Use `then` or `thenReturn` |
| Using `zip` to wait on `Mono<Void>` | Cannot construct tuple due to missing value | Use `Mono.when` |
| Using `switchIfEmpty` to check a void operation succeeded | Fallback runs even after normal empty completion | Use `then` or `thenReturn` |
| Calling `toString()` inside `doOnSuccess` of `Mono<Void>` | Callback receives `null` and can throw NPE | Do not read payload; use an appropriate hook |
| Using `then` when upstream data is needed | Upstream value is discarded | Use `flatMap`, `map`, or retain value with `thenReturn` |
| Using `when` for dependent steps | Operations subscribe independently and may run concurrently | Chain sequentially with `then` or `flatMap` |
| Emitting a sentinel value to force `zip` | Downstream can confuse sentinel with real data | Use `Optional` or design an explicit result type |
| Calling `subscribe()` inside a service "to make it run" | Detaches side effect and loses error/cancel coordination | Return the Publisher so the subscription-owning layer controls it |

## Principles for Coordinating Publishers

Before chaining `Mono` operations, ask:

1. Does each source emit a value or only complete?
2. Does the next step need data from `onNext` or only wait for completion?
3. Must the operations run sequentially or can they run concurrently?
4. When a source is empty, should business logic drop the result, use `Optional`, or emit a default value?
5. If one operation errors or is cancelled, how should the remaining operations be handled?
6. Does the service return type express the exact data the caller needs?
7. Do tests distinguish empty completion, value completion, error, and cancellation?

Empty completion is a valid outcome of a reactive stream. `Mono<Void>` represents an operation that emits no payload; `then` and `when` coordinate completion signals, while `thenReturn` produces a value after successful completion. `flatMap` and `zip` require an actually emitted value. Choosing operators according to this contract avoids skipped steps, wrongly triggered fallbacks, and lost business data.
