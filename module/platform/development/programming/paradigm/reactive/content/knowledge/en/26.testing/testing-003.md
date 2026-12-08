# Testing Empty, Errored, and Non-Terminating Sources

A reactive publisher does not only emit data. It can also complete normally without emitting elements, terminate with an error, or remain alive without emitting any terminal signal. These three behaviors directly affect how services, controllers, and pipelines handle requests. If you test only the happy path with data, important bugs go unnoticed: an empty `Mono` gets mistaken for a 404, errors get swallowed as completions, or a non-terminating source holds requests and resources indefinitely.

In Project Reactor, `StepVerifier` lets you verify the exact signal sequence observed by a subscriber. `TestPublisher` creates controllable sources in tests; `PublisherProbe` verifies whether an alternative publisher branch was subscribed to, requested, or cancelled. Combining these tools helps test both normal behavior and critical edge cases of a reactive application.

## 1. Distinguishing Three Publisher States

Reactive Streams defines the primary signals a subscriber receives: `onSubscribe`, zero or more `onNext` signals, followed by exactly one terminal signal, either `onComplete` or `onError`. A publisher may also emit no terminal signal within the observation window.

| State | Reactor Example | Observed Signals | Meaning |
| --- | --- | --- | --- |
| Empty | `Mono.empty()`, `Flux.empty()` | `onSubscribe`, `onComplete` | Normal completion, no elements |
| Errored | `Mono.error(e)`, `Flux.error(e)` | `onSubscribe`, `onError(e)` | Abnormal termination with an error cause |
| Non-terminating | `Mono.never()`, `Flux.never()` | `onSubscribe`, no `onNext`/terminal signal | Subscription stays open until cancelled or the source changes |

An empty source is not an errored source. A non-terminating source is also not an errored source; it simply has not emitted any signal to end yet. If a wait limit is needed, the application must apply an appropriate timeout or cancellation mechanism.

```text
Empty:            onSubscribe ---------------- onComplete
Errored:          onSubscribe ---------------- onError(error)
Non-terminating:  onSubscribe ---------------- (no further signals)
```

With `Mono<T>`, the publisher can emit at most one element. With `Flux<T>`, the publisher can emit multiple elements before completion or error. A `Flux` can also complete empty or never terminate.

## 2. Testing Empty Sources with StepVerifier

`StepVerifier` describes the signals a test expects in exact order. For an empty source, use `verifyComplete()`:

```java
@Test
void monoEmptyCompletesWithoutValue() {
    StepVerifier.create(Mono.<String>empty())
        .verifyComplete();
}

@Test
void fluxEmptyCompletesWithoutValue() {
    StepVerifier.create(Flux.<String>empty())
        .verifyComplete();
}
```

Both tests confirm that the publisher completes without emitting `onNext`. Do not use `expectNext` in this case. If the pipeline has type `Mono<Void>`, `verifyComplete()` is also the way to check success because `Mono<Void>` emits no payload.

A source can become empty after filtering:

```java
Flux<Integer> positiveValues = Flux.just(-3, -1, 0)
    .filter(value -> value > 0);

StepVerifier.create(positiveValues)
    .verifyComplete();
```

This test matters because the initial publisher has data, yet the pipeline result has no elements. Verify the state after all operators that the application actually returns to callers, rather than checking only the initial source.

## 3. Testing defaultIfEmpty and switchIfEmpty

When empty is a valid business state, the pipeline can replace it with a default value or a fallback publisher:

```java
Mono<String> displayName = userRepository.findName(userId)
    .defaultIfEmpty("Guest");

StepVerifier.create(displayName)
    .expectNext("Guest")
    .verifyComplete();
```

`defaultIfEmpty` emits a default value if the source completes without emitting an element. `switchIfEmpty` subscribes to an alternative publisher in that case:

```java
Mono<User> user = userRepository.findById(userId)
    .switchIfEmpty(Mono.defer(() -> userRepository.createGuest(userId)));
```

Use `Mono.defer` when you want to create the fallback publisher only after knowing the primary source is empty. This also avoids eager execution of a call with side effects during pipeline assembly.

`PublisherProbe` helps verify that the fallback branch was actually subscribed to:

```java
@Test
void subscribesToFallbackWhenSourceIsEmpty() {
    PublisherProbe<String> fallback = PublisherProbe.of(Mono.just("fallback"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("fallback")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
}
```

You should add a control test when the primary source has data to verify that the fallback is not subscribed to:

```java
@Test
void doesNotSubscribeToFallbackWhenSourceHasValue() {
    PublisherProbe<String> fallback = PublisherProbe.of(Mono.just("fallback"));

    StepVerifier.create(Mono.just("primary").switchIfEmpty(fallback.mono()))
        .expectNext("primary")
        .verifyComplete();

    fallback.assertWasNotSubscribed();
}
```

If `Mono<Void>` completes successfully, it also emits no `onNext`. Therefore, `switchIfEmpty` placed after a `Mono<Void>` treats that successful completion as empty and triggers the fallback. Do not use `switchIfEmpty` to check the success of a completion-only operation.

## 4. Empty in Multi-Publisher Combinations

`Mono.zip` requires each source to emit an element to produce a tuple. If one source completes empty before enough elements arrive, the zipped result can complete empty without emitting a tuple:

```java
Mono<Tuple2<String, Integer>> combined = Mono.zip(
    Mono.just("order-42"),
    Mono.<Integer>empty()
);

StepVerifier.create(combined)
    .verifyComplete();
```

If each data field is mandatory, convert empty into an error or an explicit domain value before zipping:

```java
Mono<Customer> customer = customerRepository.findById(customerId)
    .switchIfEmpty(Mono.error(new CustomerNotFoundException(customerId)));

Mono<PaymentStatus> payment = paymentClient.status(orderId)
    .defaultIfEmpty(PaymentStatus.unavailable());

Mono<OrderDetails> details = Mono.zip(customer, payment)
    .map(tuple -> new OrderDetails(tuple.getT1(), tuple.getT2()));
```

Tests must verify the policy for each dependency: mandatory data turns empty into an error; optional data can use a default value. Do not let an accidental `Mono.empty()` cause an entire endpoint to complete empty if callers need to distinguish a missing resource from a valid result.

## 5. Testing Errored Sources

For errored sources, `StepVerifier` can verify the error type, message, or predicate on the exception:

```java
@Test
void monoErrorPropagatesExpectedException() {
    RuntimeException failure = new IllegalStateException("database unavailable");

    StepVerifier.create(Mono.<String>error(failure))
        .expectError(IllegalStateException.class)
        .verify();
}

@Test
void checksErrorMessage() {
    StepVerifier.create(Mono.<String>error(
            new IllegalArgumentException("invalid customer id")))
        .expectErrorMessage("invalid customer id")
        .verify();
}
```

If you need to check multiple properties of the error, use `expectErrorSatisfies` or `expectErrorMatches`:

```java
StepVerifier.create(service.load("missing"))
    .expectErrorSatisfies(error -> {
        assertInstanceOf(CustomerNotFoundException.class, error);
        assertEquals("missing", ((CustomerNotFoundException) error).customerId());
    })
    .verify();
```

With `Flux`, the publisher may emit several elements before an error occurs. Tests must verify both the emitted elements and the terminal error:

```java
Flux<String> source = Flux.just("first", "second")
    .concatWith(Mono.error(new IllegalStateException("stream failed")));

StepVerifier.create(source)
    .expectNext("first", "second")
    .expectErrorMessage("stream failed")
    .verify();
```

An error is a terminal signal. After `onError`, the source cannot continue emitting further elements. If the pipeline recovers from the error with `onErrorResume`, the test must verify the new behavior observed by the subscriber, not just the exception of the original source.

## 6. Testing Error Recovery Policies

`onErrorReturn` replaces an error with a fixed value; `onErrorResume` switches to a fallback publisher; `onErrorMap` transforms the error type while still terminating with an error:

```java
Mono<String> fallbackValue = Mono.<String>error(
        new TimeoutException("upstream timeout"))
    .onErrorReturn("cached");

StepVerifier.create(fallbackValue)
    .expectNext("cached")
    .verifyComplete();
```

Testing an asynchronous fallback:

```java
Mono<Customer> customer = primaryClient.find(customerId)
    .onErrorResume(TransientClientException.class,
        error -> cache.find(customerId));

StepVerifier.create(customer)
    .expectNextMatches(value -> value.id().equals(customerId))
    .verifyComplete();
```

You should test both branches: errors belonging to the recoverable group subscribe to the fallback; errors outside that group continue downstream. `PublisherProbe` is suitable for verifying whether the fallback was used or not. Avoid recovering every `Throwable` into empty because that can hide programming errors, data errors, or infrastructure failures that should be observed.

Example testing an unrecoverable error type:

```java
PublisherProbe<Customer> fallback = PublisherProbe.of(Mono.just(cachedCustomer));

Mono<Customer> result = Mono.<Customer>error(new SecurityException("forbidden"))
    .onErrorResume(TransientClientException.class, error -> fallback.mono());

StepVerifier.create(result)
    .expectError(SecurityException.class)
    .verify();

fallback.assertWasNotSubscribed();
```

## 7. Non-Terminating Sources with Mono.never and Flux.never

`Mono.never()` emits no `onNext`, `onComplete`, or `onError`. `Flux.never()` behaves similarly but has the multi-element publisher type. They are useful for simulating a hung source or a subscription that ends only when downstream actively cancels.

```java
StepVerifier.create(Mono.<String>never())
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .thenCancel()
    .verify(Duration.ofSeconds(1));
```

`expectSubscription()` consumes the subscription event before calling `expectNoEvent`. Otherwise, `expectNoEvent` can fail immediately because subscription itself is an event. After an observation window with no signals, `thenCancel()` actively cancels the source so the test does not keep the subscription open.

Do not call `verifyComplete()` on `never()` because the publisher has no completion condition; the test will wait forever without an external timeout. For any test that might not receive a terminal signal, use `thenCancel()` or bound verification time with `verify(Duration)`.

## 8. Distinguishing Non-Terminating Sources from Timeouts

A `never()` source does not error on its own. The `timeout` operator turns the absence of signals within the allowed duration into a timeout error:

```java
Mono<String> guarded = Mono.<String>never()
    .timeout(Duration.ofSeconds(5));
```

You can test this without waiting five real seconds using virtual time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify(Duration.ofSeconds(1));
```

`withVirtualTime` provides a virtual-time scheduler for operators that use supported default schedulers. Create the publisher inside the supplier passed to `withVirtualTime`; if you create `Mono.delay`, `Flux.interval`, or timeout beforehand, the publisher may capture the real scheduler and ignore the virtual clock.

Virtual time works well for timeouts, retry backoff, delays, and intervals. If the pipeline uses an explicitly passed custom scheduler, the test must control that scheduler separately or design the time dependency to be replaceable.

## 9. Using TestPublisher to Control Sources in Tests

`TestPublisher` lets a test actively emit elements, complete, or error after the subscriber has registered. This is useful for simulating asynchronous sources without real threads or real time:

```java
@Test
void handlesEmptyCompletionFromControlledSource() {
    TestPublisher<String> source = TestPublisher.create();

    StepVerifier.create(source.flux())
        .then(source::complete)
        .verifyComplete();
}
```

You can control errors:

```java
@Test
void propagatesErrorFromControlledSource() {
    TestPublisher<String> source = TestPublisher.create();
    RuntimeException failure = new IllegalStateException("source failed");

    StepVerifier.create(source.flux())
        .then(() -> source.error(failure))
        .expectErrorMatches(error -> error == failure)
        .verify();
}
```

For a non-terminating source, simply subscribe, verify no signals occur during an observation window, and then cancel. `TestPublisher` also provides assertions for subscribers and cancellation to verify that the pipeline stopped consuming the source when downstream no longer needed data.

Do not use `TestPublisher.createNoncompliant(...)` for ordinary tests. Non-compliant modes intentionally violate Reactive Streams rules and are only appropriate when testing how operators guard against non-compliant publishers.

## 10. Testing Cancellation and Cleanup

Cancellation is an action from the subscriber, not `onComplete` or `onError`. When testing a pipeline that can be cancelled, verify that the source receives cancellation and resources are released:

```java
@Test
void takeCancelsSourceAfterEnoughValues() {
    TestPublisher<Integer> source = TestPublisher.create();

    StepVerifier.create(source.flux().take(2))
        .then(() -> source.next(10, 20))
        .expectNext(10, 20)
        .verifyComplete();

    source.assertCancelled();
}
```

`take(2)` completes downstream after two elements and cancels the upstream subscription. `TestPublisher.assertCancelled()` verifies that cancellation reached the source.

For synchronous cleanup, you can use a flag or counter inside `doFinally`/`using` callbacks. For asynchronous cleanup using `usingWhen`, create an observable cleanup publisher and verify that the cancel branch is subscribed to. Do not verify only that downstream cancelled; verify that listeners, cursors, connections, or broker subscriptions are released according to the source's contract.

Note that cancellation does not guarantee an underlying blocking API stops immediately. Tests for blocking adapters must verify client timeouts/cancellation and should not assume `thenCancel()` can interrupt a synchronous Java call that does not support interruption.

## 11. Testing Non-Terminating Sources in Service Components

A service may combine multiple sources where one source never terminates. For example, a service waiting on configuration data and profile data:

```java
Mono<ProfileView> profile = Mono.zip(
        profileRepository.findById(profileId),
        configurationService.current()
    )
    .map(tuple -> ProfileView.from(tuple.getT1(), tuple.getT2()));
```

If `configurationService.current()` returns `Mono.never()`, the zip result also emits no value even if the repository already has the profile. Component tests should verify that the service has a timeout or fallback if the contract requires a finite response:

```java
Mono<ProfileView> guarded = profile
    .timeout(Duration.ofSeconds(2));
```

Do not write tests that wait several seconds on a real scheduler. Use virtual time for timeouts and mock the dependency with `Mono.never()` to test timing policies deterministically. If the service is designed for long-lived streams, test cancellation and cleanup instead of applying arbitrary timeouts.

## 12. Layering Tests by Scope

You do not need one test type for every behavior. Choose the test layer according to the question you need to answer:

| Test Layer | Target | Suitable Tools | What to Verify |
| --- | --- | --- | --- |
| Operator/small pipeline | A chain of `map`, `filter`, `switchIfEmpty`, `timeout` | `StepVerifier`, virtual time | Signals, order, empty/error/never, and fallbacks |
| Component/service | Repository/client coordination and recovery policies | `StepVerifier`, Mockito, `PublisherProbe`, `TestPublisher` | Which branch is called, which errors recover, whether cancellation propagates |
| Adapter/integration | Database, HTTP client, broker, or framework | Testcontainers, WebTestClient, real test server | Codecs, timeouts, resource cleanup, transactions, and transport behavior |

Operator tests should be small and fast, focusing on pipeline semantics. Component tests replace dependencies with controllable publishers to verify how the service coordinates them. Integration tests use real adapters or infrastructure to verify what mocks cannot prove, such as whether a driver actually cancels a query, a transaction rolls back, or a server closes a response stream when a client disconnects.

## 13. Rules for Writing Tests That Do Not Hang

A reactive test can hang if the publisher emits no terminal signal or if the test waits on an untriggered branch. Follow these rules:

- Use `verifyComplete()` when expecting completion and `verify()` after `expectError...` when expecting an error.
- For non-terminating sources, use `thenCancel()` after verifying subscription and an event-free window.
- Set a limit with `verify(Duration)` for tests at risk of waiting forever.
- Use virtual time for timeout/delay/retry instead of `Thread.sleep`.
- Do not call `.block()` or manually `subscribe()` in the test to observe the same publisher; let `StepVerifier` own the subscription.
- When needing to inspect a publisher branch, use `PublisherProbe` rather than inferring from the final value alone.
- When needing to control emission timing, use `TestPublisher` instead of spawning threads manually.

`StepVerifier.verify()` can wait forever if the scenario produces no terminal signal and has no cancel step. For tests of `Mono.never()` or `Flux.never()`, always end the scenario with cancellation or a finite verification timeout.

## 14. Checklist for Choosing Assertions by Source State

| State to Test | StepVerifier Scenario | Additional Assertions |
| --- | --- | --- |
| Empty completion | `verifyComplete()` without `expectNext` | Check `defaultIfEmpty`/`switchIfEmpty` if present |
| Immediate error | `expectError...` | Check type, message, and cause |
| Error after some elements | `expectNext...` then `expectError...` | Verify no elements after terminal error |
| Never | `expectSubscription`, `expectNoEvent`, `thenCancel` | Verify source received cancellation |
| Never with timeout | Virtual time then `expectError(TimeoutException.class)` | Check deadline and fallback |
| Fallback chosen | Expect value from alternative publisher | `PublisherProbe.assertWasSubscribed()` |
| Fallback not chosen | Expect primary source data | `PublisherProbe.assertWasNotSubscribed()` |
| Cleanup on cancel | `thenCancel()` | Probe/test resource verifies cleanup |

## 15. Applying This to Reactive Applications

Treat empty, error, and never as three distinct contracts that must be explicitly modeled and tested. Empty is often a valid business result such as record not found or no events; error represents failure; never can suit long-lived streams but requires timeout, cancellation, and resource management. Use `StepVerifier` to verify terminal signals, `PublisherProbe` to verify the chosen branch, and `TestPublisher` to control sources in tests.

Test layering helps catch issues in the right place: operator tests verify semantics, component tests verify coordination policies, and integration tests verify real database, HTTP client, and transport behavior. For non-terminating sources, always identify who owns the subscription and the stopping condition. When empty, errored, and non-terminating states are tested deliberately, Project Reactor pipelines become more predictable and far less likely to hold requests or resources indefinitely.
