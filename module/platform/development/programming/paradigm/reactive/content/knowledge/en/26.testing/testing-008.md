# `PublisherProbe`: Verifying That a Fallback Branch Was Subscribed

In the `REACTIVE_PROGRAMMING` module, we build and test asynchronous pipelines according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, and error handling in the Java ecosystem. When a pipeline has a fallback branch, checking only the final value is sometimes insufficient to prove which branch executed. We need to know whether the alternative Publisher was actually subscribed to, received demand, or was cancelled partway through.

Reactor Test provides `PublisherProbe` to observe these events while preserving the signals of the wrapped Publisher. This tool is especially useful for operators such as `switchIfEmpty`, `onErrorResume`, or flows with secondary branches triggered only under specific conditions. This lesson focuses on verifying that a fallback branch was subscribed to and consumed according to the intended scenario.

## 1. Why Check Subscription to a Fallback Branch?

Suppose a service looks up data in a cache. If the cache is empty, the pipeline falls back to the database:

```java
Mono<Product> product = cache.find(productId)
    .switchIfEmpty(database.find(productId));
```

The final result can be a `Product` in both cases: either the cache returns data or the database returns fallback data. If a test only checks `expectNext(product)`, it may not confirm whether the database was actually called when the cache was empty. The pipeline might be emitting a value from another source or the fallback branch might not have been triggered as expected.

We need to verify two independent things:

- **Observed outcome:** which value, error, or completion signal does the subscriber receive?
- **Execution path:** was the fallback Publisher subscribed to, did it receive requests, and was it cancelled?

`StepVerifier` verifies the signals received by the subscriber. `PublisherProbe` adds evidence about subscription and demand at a specific Publisher. Combining the two tools lets tests verify both the outcome and the branch chosen.

## 2. What Does `PublisherProbe` Record?

`PublisherProbe<T>` wraps a Publisher and provides methods to retrieve the Publisher as a `Mono<T>` or `Flux<T>`. The probe tracks subscription events without altering elements emitted by the original Publisher.

Commonly used methods:

| Method | Meaning |
|---|---|
| `PublisherProbe.of(publisher)` | Creates a probe wrapping an existing Publisher |
| `PublisherProbe.empty()` | Creates a probe for an empty Publisher |
| `probe.mono()` | Gets the Publisher as a `Mono` to insert into the pipeline |
| `probe.flux()` | Gets the Publisher as a `Flux` to insert into the pipeline |
| `assertWasSubscribed()` | Asserts the Publisher received a subscription |
| `assertWasNotSubscribed()` | Asserts the Publisher was never subscribed to |
| `assertWasRequested()` | Asserts the subscription received demand |
| `assertWasNotRequested()` | Asserts no demand was sent to the subscription |
| `assertWasCancelled()` | Asserts the subscription was cancelled |
| `assertWasNotCancelled()` | Asserts the subscription was not cancelled |
| `subscribeCount()` | Returns how many times the Publisher was subscribed to |

A probe does not replace `StepVerifier`. It is not the primary tool for verifying payload values, element order, or error content. Use `StepVerifier` for signals and use the probe for subscription behavior of the branch under observation.

## 3. Preparing the Reactor Test Dependency

In a Maven project, add `reactor-test` in test scope using the same Reactor version as the application. If the project uses Spring Boot dependency management, let the BOM manage the version rather than picking an incompatible version manually.

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

Common imports:

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;
```

## 4. Verifying `switchIfEmpty` Subscribed to the Fallback Branch

`switchIfEmpty` subscribes to an alternative Publisher when the primary source completes without emitting any elements. Create a probe around the fallback Publisher and assert after `StepVerifier` finishes:

```java
@Test
void subscribesToFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("from-fallback"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("from-fallback")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
    assertEquals(1, fallback.subscribeCount());
}
```

The test confirms:

1. The primary source completed empty.
2. `switchIfEmpty` switched to the fallback Publisher.
3. The subscriber received the value from the fallback branch.
4. The probe recorded one subscription and demand.
5. The fallback branch completed normally without cancellation.

Checking `assertWasSubscribed()` is direct proof that the fallback branch was subscribed to. `expectNext` adds proof that the value from that branch reached downstream.

## 5. Verifying the Fallback Is Not Subscribed When Primary Has Data

When the primary source emits a value, `switchIfEmpty` does not need to subscribe to the alternative Publisher:

```java
@Test
void doesNotSubscribeToFallbackWhenPrimaryEmits() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("fallback"));

    Mono<String> result = Mono.just("from-primary")
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("from-primary")
        .verifyComplete();

    fallback.assertWasNotSubscribed();
    assertEquals(0, fallback.subscribeCount());
}
```

This is an important check to catch unintended invocations of the fallback branch. If the fallback Publisher represents an expensive database query or HTTP request, avoiding subscribing to it on cache hits prevents wasted I/O.

## 6. Distinguishing Empty Completion from Errors

`switchIfEmpty` switches branches only when the primary source completes without emitting elements. It does not handle `onError`. When the primary source emits an error, the error propagates downstream and `switchIfEmpty`'s fallback Publisher is not subscribed to.

```java
@Test
void doesNotUseSwitchIfEmptyFallbackForError() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("fallback"));

    Mono<String> result = Mono.<String>error(
            new IllegalStateException("primary failed")
        )
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectErrorMessage("primary failed")
        .verify();

    fallback.assertWasNotSubscribed();
}
```

If business logic needs a fallback when an error occurs, use `onErrorResume` instead of `switchIfEmpty`:

```java
@Test
void subscribesToFallbackWhenPrimaryErrors() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("recovered"));

    Mono<String> result = Mono.<String>error(
            new IOException("temporary failure")
        )
        .onErrorResume(IOException.class, error -> fallback.mono());

    StepVerifier.create(result)
        .expectNext("recovered")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
}
```

This test proves that the fallback branch provided to `onErrorResume` is subscribed to when the error matches `IOException`. Errors that do not match the type continue propagating downstream and do not trigger that branch.

## 7. A Probe Verifies Subscription, Not Just Publisher Creation

In Java, method arguments are evaluated before the method is called. Therefore, an expression creating the alternative Publisher can execute during pipeline assembly even though that Publisher is never subscribed to.

```java
Mono<Product> result = cache.find(productId)
    .switchIfEmpty(database.find(productId));
```

If `database.find(productId)` has side effects when the method is called, those side effects can occur right at assembly time. A well-designed reactive API typically describes work lazily and defers I/O until subscription. If you need to defer the factory call itself, use `Mono.defer`:

```java
Mono<Product> result = cache.find(productId)
    .switchIfEmpty(Mono.defer(() -> database.find(productId)));
```

You can verify both how many times the factory was called and whether the Publisher was subscribed to:

```java
AtomicInteger factoryCalls = new AtomicInteger();

Mono<String> fallbackSource = Mono.defer(() -> {
    factoryCalls.incrementAndGet();
    return Mono.just("fallback");
});

PublisherProbe<String> fallback = PublisherProbe.of(fallbackSource);

Mono<String> result = Mono.<String>empty()
    .switchIfEmpty(fallback.mono());

assertEquals(0, factoryCalls.get());

StepVerifier.create(result)
    .expectNext("fallback")
    .verifyComplete();

assertEquals(1, factoryCalls.get());
fallback.assertWasSubscribed();
```

The probe verifies subscription; `AtomicInteger` in the example verifies that the factory inside `defer` runs only when the branch is subscribed to. These two checks answer two different questions.

## 8. Verifying a Fallback Branch Was Cancelled

A branch may be subscribed to and later cancelled because downstream no longer needs data. For example, `take(1)` cancels the source after receiving the first element:

```java
@Test
void fallbackSubscriptionIsCancelledWhenDownstreamStopsEarly() {
    PublisherProbe<Integer> fallback = PublisherProbe.of(
        Flux.just(10, 20, 30)
    );

    Flux<Integer> result = Flux.<Integer>empty()
        .switchIfEmpty(fallback.flux())
        .take(1);

    StepVerifier.create(result)
        .expectNext(10)
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasCancelled();
}
```

The test confirms the fallback branch was subscribed to, emitted the first element, and received cancellation when `take(1)` completed downstream. This is helpful when the fallback branch holds resources or performs long-lived streaming.

Cancellation propagates to the Publisher according to the reactive contract, though it does not guarantee every underlying operation stops immediately. If the fallback branch calls a blocking API or side effects have already occurred, stopping capability depends on that API's implementation.

## 9. Checking Subscription Count and Multiple Subscribers

`subscribeCount()` helps verify how many times a fallback Publisher was subscribed to. This matters when the primary source can be empty across multiple independent subscriptions:

```java
PublisherProbe<String> fallback =
    PublisherProbe.of(Mono.just("cached-default"));

Mono<String> result = Mono.<String>empty()
    .switchIfEmpty(fallback.mono());

StepVerifier.create(result)
    .expectNext("cached-default")
    .verifyComplete();

StepVerifier.create(result)
    .expectNext("cached-default")
    .verifyComplete();

assertEquals(2, fallback.subscribeCount());
fallback.assertWasSubscribed();
fallback.assertWasRequested();
```

Cold Publishers typically re-run their work for each subscription. Therefore, two independent subscriptions can trigger the fallback branch twice. If business logic requires sharing a single data load, use an intentional sharing/caching mechanism and test its lifecycle. Do not assume `PublisherProbe` automatically shares or caches the wrapped Publisher.

## 10. Using Probes with `Mono<Void>` and Side-Effect Branches

A fallback branch may emit no value and instead perform an action such as logging, emitting an audit event, or updating a metric. `PublisherProbe.empty()` fits an empty Publisher such as `Mono<Void>`:

```java
@Test
void subscribesToAuditFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<Void> auditProbe = PublisherProbe.empty();

    Mono<Void> result = findPrimaryRecord()
        .switchIfEmpty(auditProbe.mono());

    StepVerifier.create(result)
        .verifyComplete();

    auditProbe.assertWasSubscribed();
    auditProbe.assertWasRequested();
}
```

In the example, the probe proves the audit branch was subscribed to and received demand. If you need to verify the audit event content or arguments passed to a service, combine with mocks/argument captors or an appropriate `TestPublisher`/fake. `PublisherProbe.empty()` does not inspect side effects inside a real service on its own.

## 11. Combining Probes with `StepVerifier` and Mock Services

A test commonly has three verification layers:

1. `StepVerifier` checks the final signals observed by the client.
2. `PublisherProbe` checks whether the fallback branch was subscribed/requested/cancelled.
3. Mocks or fakes verify service calls, arguments, and side effects at external boundaries.

Example of a service looking in cache and falling back to a database:

```java
class ProductService {
    private final ProductCache cache;
    private final ProductRepository repository;

    ProductService(ProductCache cache, ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    Mono<Product> find(String id) {
        return cache.find(id)
            .switchIfEmpty(Mono.defer(() -> repository.findById(id)));
    }
}
```

In a unit test, you can replace the Publisher from the repository with a probe:

```java
PublisherProbe<Product> databaseProbe =
    PublisherProbe.of(Mono.just(product));

when(cache.find("p-10")).thenReturn(Mono.empty());
when(repository.findById("p-10")).thenReturn(databaseProbe.mono());

StepVerifier.create(service.find("p-10"))
    .expectNext(product)
    .verifyComplete();

databaseProbe.assertWasSubscribed();
verify(repository).findById("p-10");
```

The mock verifies that the repository method was called to produce the Publisher. The probe verifies that the Publisher was actually subscribed to. `StepVerifier` verifies that the product reached downstream. When a service creates Publishers using `defer`, the distinction between calling the factory and subscribing becomes even more important.

## 12. What `PublisherProbe` Does Not Prove

A probe is useful, but it has a specific scope. It does not prove:

- That the fallback Publisher successfully connected to a real database or HTTP server.
- That a transaction committed or rolled back properly.
- That the outgoing request payload was accurate unless verified via mocks/fakes or a server.
- That all elements of a Flux were processed if the test requested only a subset.
- That an external side effect completed solely because the Publisher was subscribed to.
- That a Publisher actually emitted a specific value; that should be verified with `StepVerifier`.

A probe also does not create a backpressure policy on its own. It records demand sent to the subscription, while behavior when a producer outpaces a consumer still depends on the Publisher and operators in the pipeline.

## 13. Common Mistakes When Using PublisherProbe

| Mistake | Consequence | How to Fix |
|---|---|---|
| Checking only output and concluding the fallback ran | May miss that the fallback branch was never subscribed to | Use `assertWasSubscribed()` |
| Confusing factory invocation with Publisher subscription | Misses assembly-time side effects or unconsumed branches | Use `Mono.defer` and a probe to check both moments separately |
| Using `switchIfEmpty` to handle errors | Fallback branch does not run when the source emits `onError` | Use `onErrorResume` for error recovery |
| Checking only `assertWasSubscribed` | Does not show whether the branch received demand or was cancelled | Add assertions matching the scenario |
| Expecting a probe to verify payloads | Test does not check actual content | Use `StepVerifier.expectNext...` |
| Expecting a probe to verify internal service side effects | Knows only that the Publisher was subscribed to | Use mocks, fakes, or integration tests |
| Wrapping a shared Publisher while assuming per-subscriber isolation | Can misinterpret subscription counts and lifecycles | Check `subscribeCount()` and the share/cache policy |

## 14. Workflow for Testing Fallback Branches

When testing a fallback branch, follow these steps:

1. **Identify the trigger condition:** primary source is empty, emits an error, or another business condition.
2. **Create a probe around the fallback Publisher:** use `PublisherProbe.of(...)` or `PublisherProbe.empty()`.
3. **Place `probe.mono()` or `probe.flux()` in the exact branch:** preserve the pipeline structure under test.
4. **Use `StepVerifier` to verify signals:** values, errors, completion, or cancellation received downstream.
5. **Assert subscription:** `assertWasSubscribed()` if the branch should run; `assertWasNotSubscribed()` if the branch should not be selected.
6. **Assert demand/cancellation when needed:** check `assertWasRequested()` or `assertWasCancelled()` per the test contract.
7. **Check subscription count:** use `subscribeCount()` when the pipeline involves retries, multiple subscribers, or repeated branch calls.
8. **Verify side effects separately:** use mocks/fakes or integration tests for databases, HTTP, and transactions.

`PublisherProbe` turns the question "was the fallback branch actually triggered?" into a concrete assertion. Combining it with `StepVerifier` lets us verify both output signals and subscription paths, making pipelines using `switchIfEmpty`, `onErrorResume`, and conditional reactive branches easier to test and less reliant on guesswork.
