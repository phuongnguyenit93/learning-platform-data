# Errors Terminate a Chain and Inner Stream Error Scope

In Reactive Streams, an error is a terminal signal for a subscription. When a publisher emits `onError`, it does not continue emitting `onNext` or `onComplete` on that subscription. This rule still holds when a pipeline has multiple operators or multiple inner streams merged with `flatMap`.

A common point of confusion is that a pipeline may contain multiple inner publishers. An inner publisher failing can terminate the entire outer chain, or the error can be handled within the inner stream scope so other elements continue. The outcome depends on where recovery operators are placed and how streams are combined.

This lesson focuses on error semantics in Reactor: terminal errors, inner publisher error scope, how `onErrorResume` and `onErrorMap` affect a pipeline, and choosing between failing fast and delaying error propagation.

## 1. An Error Is a Terminal Signal of a Subscription

A publisher can emit zero or more `onNext` signals, then terminate with exactly one of two signals:

- `onComplete()` when the stream finishes normally.
- `onError(Throwable)` when the stream terminates due to an error.

After `onError`, the publisher must not emit further data on that subscription. The subscriber also cannot ask the publisher to resume from the point of failure by requesting more items.

Example:

    Flux<Integer> source = Flux.just(1, 2)
        .concatWith(Flux.error(
            new IllegalStateException("source failed")
        ))
        .concatWith(Flux.just(3, 4));

    source.subscribe(
        value -> System.out.println("next: " + value),
        error -> System.out.println("error: " + error.getMessage()),
        () -> System.out.println("complete")
    );

The subscriber receives `1`, `2`, and then `onError`. The values `3` and `4` are not emitted because the error terminated the chain before the concatenated trailing publisher was subscribed to and consumed.

This does not mean every publisher in the application is permanently broken. A terminal signal belongs to the observed subscription. Another subscription can operate independently, and a recovery operator can replace the failed publisher with another publisher.

## 2. Recovery Creates a New Path After an Error

When an operator such as `onErrorResume` handles an error, it does not rewind the source publisher to the state before the error occurred. Instead, the operator switches to an alternative publisher and forwards the alternative publisher's signals downstream.

Example:

    Flux<Integer> recovered =
        Flux.just(1, 2)
            .concatWith(Flux.error(
                new IllegalStateException("source failed")
            ))
            .onErrorResume(error -> Flux.just(10, 20));

    // Result: 1, 2, 10, 20 then onComplete.

Downstream already received `1` and `2` before the error appeared. Then it receives `10` and `20` from the replacement publisher. These values are not a continuation of the original source; they are the output of the recovery branch.

If the replacement publisher also fails, the new error is propagated downstream. Thus, recovery does not guarantee the pipeline will succeed; it only defines how a specific error is handled.

## 3. Error Scope When Using `flatMap`

`flatMap` turns each element from the outer source into an inner publisher, then merges those inner publishers to emit results downstream. Inner publishers can execute concurrently.

Example:

    Flux<Order> orders = orderSource();

    Flux<Receipt> receipts =
        orders.flatMap(order -> paymentService.charge(order));

If one `paymentService.charge(order)` emits `onError`, by default that error propagates out of the `flatMap` chain. The resulting chain terminates with an error; other active inner publishers and the outer source will be requested to cancel as the error propagates.

This is fail-fast behavior: an error in one inner branch can terminate the entire merged pipeline. It is suitable when every result is required to complete a unit of work, or when continuing safely after an error is impossible.

One thing to keep in mind: an error occurring inside an inner publisher and an exception thrown directly inside the mapper function do not share the exact same scope. An `onErrorResume` attached to the publisher returned by the mapper handles error signals from that publisher. If the mapper function itself throws an exception before returning a publisher, `flatMap` treats it as an error in the outer transformation; recovery operators inside the uncreated inner publisher cannot catch it.

## 4. Recovering Per Inner Stream Individually

If each element can be processed independently, you can place `onErrorResume` inside the `flatMap` mapper. When an inner publisher encounters a recoverable error, only that branch is replaced with a fallback result. Other inner publishers continue.

Payment processing example:

    Flux<PaymentResult> results =
        orders.flatMap(order ->
            paymentService.charge(order)
                .map(receipt ->
                    PaymentResult.paid(order.id(), receipt)
                )
                .onErrorResume(
                    PaymentDeclinedException.class,
                    error -> Mono.just(
                        PaymentResult.declined(
                            order.id(),
                            error.getMessage()
                        )
                    )
                ),
            8
        );

In this example:

- Each order creates an independent inner `Mono`.
- If payment is declined, that inner publisher emits a `PaymentResult.declined` and completes normally.
- Other orders continue along their own streams.
- Errors outside `PaymentDeclinedException` still escape the inner publisher and can terminate the entire `flatMap`.
- The parameter `8` limits the number of inner publishers processed concurrently.

This approach fits when errors have local meaning per element and business rules allow producing a dedicated outcome for the failed item.

### 4.1. Scope of the Recovery Operator

The position of `onErrorResume` determines which errors it observes:

    orders.flatMap(order ->
        paymentService.charge(order)
            .onErrorResume(
                PaymentDeclinedException.class,
                error -> Mono.just(fallbackReceipt(order))
            )
    );

An operator inside the mapper only observes errors emitted by that order's payment publisher. It does not catch errors from the `orders` source, exceptions thrown by the mapper before returning a publisher, or errors from steps placed after `flatMap`.

Conversely:

    orders
        .flatMap(paymentService::charge)
        .onErrorResume(
            PaymentGatewayUnavailableException.class,
            error -> loadAlternativeResults()
        );

An operator outside observes errors of the entire merged chain. It can catch errors from the outer source or any inner publisher whose error escaped `flatMap`. When this branch recovers, the replacement publisher represents the remainder of the resulting stream.

| Recovery Placement | Scope of Errors Handled | Effect |
|---|---|---|
| Inside mapper, after inner publisher | Errors of that inner publisher | Only that inner branch is replaced |
| After `flatMap` | Errors escaping the entire `flatMap` | Replaces the remainder of the merged chain |
| Before `flatMap` | Errors from outer source before creating inner publishers | Does not catch errors raised inside inner publishers |

## 5. Outer Source Errors vs. Inner Stream Errors

Distinguish two error paths:

1. **Outer publisher error:** the source supplying elements to `flatMap` emits `onError`. The outer chain terminates and running inner publishers are requested to cancel.
2. **Inner publisher error:** a publisher created by the mapper emits `onError`. By default, `flatMap` propagates the error downstream and cancels remaining branches.

Visualize it as:

    Outer:  order-A ---- order-B ---- order-C ---- onComplete
               |            |            |
               v            v            v
    Inner:   charge-A     charge-B     charge-C
                 |            |
              onNext       onError
                              |
                              v
    flatMap:              onError

If `charge-B`'s error is not recovered inside branch B, the error exits `flatMap`. `charge-A` or `charge-C` may be executing concurrently; Reactor sends cancel requests to remaining branches during fail-fast error handling. Never assume completed side effects in another branch are automatically rolled back.

If each order needs an independent result, recover locally or model the error as part of the result type. If the entire batch must succeed together, letting the error propagate outward may be the right behavior.

## 6. Distinguishing `onErrorResume`, `onErrorMap`, and `doOnError`

These three operators often appear near each other but serve different purposes:

| Operator | Effect | Replaces Error with Another Result? |
|---|---|---|
| `onErrorResume` | Switches to a fallback publisher | Yes |
| `onErrorMap` | Transforms the current `Throwable` into another `Throwable` | No |
| `doOnError` | Performs a side effect when observing an error | No |

### 6.1. `onErrorResume`: Switch to an Alternative Publisher

    Mono<Profile> profile =
        profileService.load(userId)
            .onErrorResume(
                ProfileServiceUnavailable.class,
                error -> profileCache.find(userId)
            );

If the profile service is temporarily unavailable, the pipeline falls back to cache. If the cache also errors, that error propagates downstream.

### 6.2. `onErrorMap`: Change the Error Type

    Mono<Profile> profile =
        profileService.load(userId)
            .onErrorMap(
                RemoteCallException.class,
                error -> new ProfileLookupException(
                    "Unable to load profile",
                    error
                )
            );

`onErrorMap` keeps the error in terminal state but changes its type or adds context. Keep the original exception as the cause for investigation.

### 6.3. `doOnError`: Observe Without Recovering

    Mono<Profile> profile =
        profileService.load(userId)
            .doOnError(error ->
                metrics.incrementProfileFailures()
            );

`doOnError` is suitable for logging, metrics, or tracing. After the callback, the error continues propagating downstream. Do not treat it as having handled the error.

## 7. Outer Fallbacks Do Not Reprocess Previous Elements

When placing `onErrorResume` after a `flatMap` pipeline, elements already emitted successfully before the error remain emitted. The replacement publisher only supplies signals after the point of error.

Example:

    Flux<String> values =
        Flux.just("A", "B", "C")
            .flatMap(value -> {
                if (value.equals("B")) {
                    return Mono.error(
                        new IllegalStateException("failed at B")
                    );
                }
                return Mono.just(value);
            })
            .onErrorResume(error -> Flux.just("FALLBACK"));

With `flatMap`, branches may run concurrently, so do not rely on a strict emission order of prior values. When an error occurs, the fallback branch emits `FALLBACK`; the pipeline does not re-run `A`, `B`, or `C`.

If the goal is to retry a specific element, place retry or fallback inside the inner publisher. If the whole operation needs to be rerun, place the retry policy at the publisher scope representing the full operation and account for any side effects that already occurred.

## 8. When to Fail Fast vs. Delay Errors?

Default stream-combining operators usually propagate errors as soon as received. With `flatMap`, an inner error can end the chain even while other inners have not finished.

In some batch-processing workflows, we want to collect results from branches that still succeed before reporting an error. Reactor provides delay-error variants, such as `flatMapDelayError`, to defer error propagation until related publishers have had a chance to finish according to the operator's policy.

Example:

    Flux<Result> results =
        requests.flatMapDelayError(
            request -> remoteService.execute(request),
            8,
            32
        );

`8` is max concurrency and `32` is prefetch in this example. With delay-error variants, errors are retained to be emitted downstream after related branches are processed per the operator's semantics. Read the exact overload being used and consider that an unbounded or never-completing outer source can delay error emission indefinitely.

Choose a policy based on your goal:

- Use fail-fast when a failure invalidates the overall result or you need to stop early to save resources.
- Use local recovery when elements are independent and have valid replacement results.
- Use delay-error when you want to collect more successful results before reporting failure.
- Use a broker or durable storage if failed items must be reprocessed later.

Delay-error does not fix errors, turn failures into successes, or guarantee every element produces a result. It only changes when the error is propagated downstream.

## 9. `onErrorContinue` Is Not the Default Choice for Every Inner Stream

Reactor provides `onErrorContinue` for certain upstream operators that support continuing after an element-processing error. However, this is a strategy with specific scope and semantics; it is not a general mechanism for catching every error in `flatMap`.

Points requiring caution:

- Only operators that support this strategy can continue after an error.
- The strategy generally applies to errors raised while processing an upstream element, not automatically to every error from an asynchronous inner publisher.
- Its backward influence on upstream operators can be hard to read if placed poorly.
- Skipping errored items can silently lose business data without an explicit fallback.

For errors inside inner publishers, prefer placing `onErrorResume` directly on the inner publisher so readers clearly see which item is recovered and what the replacement result is. Use `onErrorContinue` only when you understand which operators support it, its scope, and accept skipping elements.

## 10. Retry and Recovery Within Inner Stream Scope

Retry is also an error-handling policy. Placing retry inside the mapper means retrying only that element's operation:

    Flux<Receipt> receipts =
        orders.flatMap(order ->
            paymentService.charge(order)
                .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(100))
                        .filter(TemporaryGatewayException.class::isInstance)
                ),
            8
        );

In this example, a transient error can retry a single order's payment operation up to two times with backoff. Other errors not matching the filter propagate outward. Retries can repeat side effects, so payment operations need an idempotency key or duplicate-prevention mechanism.

If retry is placed after `flatMap`, the entire merged chain may be resubscribed when an error happens. With a cold source, this can re-trigger many previously succeeded operations. With a hot source, a new subscription may miss already-emitted events. Place retry at the smallest scope where it can execute safely and understand the source's behavior.

## 11. Testing Error Scope with `StepVerifier`

`StepVerifier` lets you verify whether an error is recovered inside an inner publisher or escapes to the entire chain.

### 11.1. Local Recovery: Other Elements Continue

    Flux<String> result =
        Flux.just("A", "B", "C")
            .flatMap(value -> {
                if (value.equals("B")) {
                    return Mono.<String>error(
                        new IllegalStateException("B failed")
                    ).onErrorResume(error ->
                        Mono.just("B-FALLBACK")
                    );
                }
                return Mono.just(value);
            });

    StepVerifier.create(result)
        .expectNext("A", "B-FALLBACK", "C")
        .verifyComplete();

Because `B`'s error is recovered inside its inner publisher, branch `B` emits the fallback value and completes. Branches `A` and `C` still produce normal results. This example uses synchronous `Mono`s so output order is deterministic; with asynchronous inner publishers, `flatMap` does not guarantee source element order.

### 11.2. Unrecovered: Inner Error Terminates `flatMap`

    Flux<String> result =
        Flux.just("A", "B", "C")
            .flatMap(value -> {
                if (value.equals("B")) {
                    return Mono.error(
                        new IllegalStateException("B failed")
                    );
                }
                return Mono.just(value);
            });

    StepVerifier.create(result)
        .expectErrorMessage("B failed")
        .verify();

The inner publisher's error propagates out of `flatMap`; the subscriber receives `onError`. There is no guarantee that branch `C` will always complete or emit a value, as remaining branches may be cancelled.

### 11.3. Outer Fallback: Replaces the Remainder of the Pipeline

    Flux<String> result =
        Flux.just("A", "B", "C")
            .flatMap(value -> {
                if (value.equals("B")) {
                    return Mono.error(
                        new IllegalStateException("B failed")
                    );
                }
                return Mono.just(value);
            })
            .onErrorResume(error -> Flux.just("RECOVERED"));

    StepVerifier.create(result)
        .expectNext("A", "RECOVERED")
        .verifyComplete();

With synchronous emitting `Mono`s as in the example, `A` is emitted before `B` causes an error. The fallback branch after `flatMap` emits `RECOVERED`. `C` is not processed after the error. With concurrent publishers, the set of items emitted before error propagation may differ; avoid relying on unguaranteed ordering.

## 12. Common Design Mistakes

**Placing `onErrorResume` too far from the error source.** A fallback outside `flatMap` can replace the entire merged chain. If you only want to recover a single order, place it on the corresponding inner publisher.

**Assuming an inner error only affects that inner.** By default, `flatMap` propagates inner errors outward and cancels remaining branches. Use local recovery or choose delay-error if business requirements call for it.

**Assuming `onErrorResume` resumes the original publisher.** It switches to a replacement publisher. Already-emitted elements remain, but the rest of the failed source does not automatically run again.

**Swallowing all errors with default data.** Only fall back for handleable error types and when replacement data is meaningful to the business. Programming errors or bad data may need to propagate.

**Retrying a side effect without deduplication.** A request may have been processed remotely while the response was lost. Retrying requires idempotency or a suitable guarantee protocol.

**Using `onErrorContinue` as a generic try/catch.** This operator has a specific supported scope and can cause failed items to be skipped. Prefer explicit recovery at the inner publisher.

**Using delay-error on a never-ending source.** Errors can be held back while the pipeline continues waiting on the source. Define deadlines and completion conditions.

## 13. Error Scope Identification Checklist

When a pipeline contains inner publishers, trace these questions:

1. Does the error originate from the outer source, the mapper function, or the inner publisher?
2. Is the recovery operator placed inside the mapper or after the stream-combining operator?
3. Can the error be recovered locally for one element, or does it invalidate the entire result?
4. Which inner publishers might be running concurrently when the error occurs?
5. Does the default behavior cancel the outer source and remaining branches?
6. Is fail-fast, local fallback, or delay-error needed?
7. Could retry repeat side effects, and where does idempotency live?
8. Has `StepVerifier` tested both the recovery branch and the terminal error branch?

Understanding that an error is a terminal signal and placing recovery policies at the right scope lets you decide whether a failure should stop the entire pipeline or only replace one inner stream. This is the foundation for building `Mono` and `Flux` pipelines with clear error behavior that preserves business consistency and stays easy to test in the reactive Java ecosystem.
