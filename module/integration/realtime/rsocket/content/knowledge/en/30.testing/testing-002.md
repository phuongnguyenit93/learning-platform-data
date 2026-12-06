# Testing Mono, Flux, and Error Signals with StepVerifier

In RSocket applications built with Spring and Project Reactor, handlers typically return `Mono<T>` or `Flux<T>`. `Mono` represents at most one element; `Flux` represents zero, one, or many elements. Both are asynchronous publishers and can end with `onComplete`, terminate with an error via `onError`, or be cancelled by the consumer via `cancel`. Therefore, reactive testing must verify values, signal ordering, errors, demand, and cancellation.

`StepVerifier` belongs to the `reactor-test` library. It subscribes to a publisher, requests data according to a script, and lets you declare the expected sequence of signals. This approach is well suited for testing services and RSocket handlers without calling `.block()` or manually subscribing in production code.

## 1. Adding reactor-test to the Project

With Gradle, add the test dependency:

```groovy
dependencies {
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.junit.jupiter:junit-jupiter'
}
```

Spring Boot dependency management typically manages compatible Reactor versions. If your project uses Spring Boot, keep version alignment between `reactor-core` and `reactor-test`; do not pick two different versions manually.

Common imports:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

`StepVerifier` is a test tool, not an operator for application runtime. Do not include `reactor-test` as a production dependency just to handle publishers.

## 2. Which Contract Governs Publisher Signals?

Reactive Streams defines three signal types from publisher to subscriber:

- `onNext(value)`: emits one element.
- `onError(error)`: terminates with an error; no further `onNext` or `onComplete` signals follow.
- `onComplete()`: terminates normally; no further elements follow.

The subscriber also sends control signals:

- `onSubscribe(subscription)`: receives the subscription.
- `request(n)`: requests the publisher to emit at most `n` more elements.
- `cancel()`: cancels the subscription and signals that the consumer no longer needs data.

A publisher can terminate with only one of the two terminal signals: `onComplete` or `onError`. Cancellation is an action initiated by the subscriber; it is not a terminal signal emitted by the publisher to the subscriber. `StepVerifier` helps verify these behaviors in exact sequence.

## 3. Testing a Valued Mono

For `Mono`, the common scenario is one element followed by completion:

```java
@Test
void returnsDeviceStatus() {
    Mono<DeviceStatus> result = Mono.just(
        new DeviceStatus("device-42", "ONLINE"));

    StepVerifier.create(result)
        .expectNextMatches(status ->
            status.deviceId().equals("device-42")
                && status.state().equals("ONLINE"))
        .verifyComplete();
}
```

`expectNextMatches` checks a predicate on the element. If you want to compare the entire object, use `expectNext(expected)`; DTOs/records should implement appropriate `equals` methods so assertions stay readable.

`verifyComplete()` confirms the publisher emits the declared sequence of elements and then completes normally. If the publisher emits extra elements, emits an error, or fails to complete, the verifier fails (or waits until the test timeout).

## 4. Testing an Empty Mono

`Mono.empty()` completes normally without emitting any element:

```java
@Test
void returnsEmptyWhenDeviceDoesNotExist() {
    Mono<DeviceStatus> result = Mono.empty();

    StepVerifier.create(result)
        .verifyComplete();
}
```

Do not use `expectNext(null)`: Reactive Streams does not allow `null` as an element. If business logic needs to represent "not found," use `Mono.empty()`, an explicit result type, or a domain error per the contract.

For lookup services, test both cases separately: data present and data absent. A `Mono.empty()` is not the same as `Mono.error(...)`; clients may need to handle the two cases differently.

## 5. Testing a Mono That Emits an Error

You can verify the exception type:

```java
@Test
void rejectsInvalidDeviceId() {
    Mono<DeviceStatus> result = Mono.error(
        new IllegalArgumentException("deviceId is required"));

    StepVerifier.create(result)
        .expectError(IllegalArgumentException.class)
        .verify();
}
```

When you need to check the message or domain properties, use `expectErrorMatches` or `expectErrorSatisfies`:

```java
StepVerifier.create(service.find("unknown"))
    .expectErrorSatisfies(error -> {
        assertThat(error).isInstanceOf(DeviceNotFoundException.class);
        assertThat(error.getMessage()).contains("unknown");
    })
    .verify();
```

Do not merely assert that "an error occurred." For public contracts, verify the error has the right type and does not leak internal details such as SQL, tokens, or stack traces to the caller.

## 6. Testing Flux and Element Ordering

With `Flux`, use `expectNext` to verify order:

```java
@Test
void emitsTelemetryInSequence() {
    Flux<Integer> result = Flux.just(10, 20, 30);

    StepVerifier.create(result)
        .expectNext(10)
        .expectNext(20, 30)
        .verifyComplete();
}
```

Useful assertions:

| Assertion | Purpose |
|---|---|
| `expectNext(value...)` | Verify exact values and order |
| `assertNext(consumer)` | Run complex assertions on the next element |
| `expectNextMatches(predicate)` | Verify an element against a predicate |
| `expectNextCount(n)` | Skip and confirm exactly `n` elements |
| `expectNextSequence(iterable)` | Verify a sequence of elements |
| `expectComplete()` | Verify a complete signal at the current position |
| `verifyComplete()` | Verify completion after declared assertions |

Example using `assertNext`:

```java
StepVerifier.create(telemetryService.watch("device-42").take(2))
    .assertNext(point -> {
        assertThat(point.deviceId()).isEqualTo("device-42");
        assertThat(point.value()).isPositive();
    })
    .assertNext(point ->
        assertThat(point.sequence()).isGreaterThan(0))
    .verifyComplete();
```

`take(2)` causes the publisher to complete after two received elements. If you need to test a real-time stream that does not complete on its own, test cancellation and lifecycle explicitly instead of expecting `verifyComplete()` to finish on its own.

## 7. Testing Signal Order and Count

A publisher can emit the right values but the wrong count or extra items. `StepVerifier` helps catch this:

```java
StepVerifier.create(Flux.range(1, 3))
    .expectNext(1, 2, 3)
    .expectComplete()
    .verify();
```

If the source emits a fourth element, the verifier fails because after `expectComplete()` it expects a terminal signal. If the source emits fewer elements, the corresponding `expectNext` step cannot complete and the test will time out.

When only the count matters:

```java
StepVerifier.create(Flux.range(1, 100))
    .expectNextCount(100)
    .verifyComplete();
```

Do not use `expectNextCount` if the order or contents of each element are part of the contract; in that case, check concrete values or use `assertNext`.

## 8. Testing Demand and Backpressure

By default, `StepVerifier.create(publisher)` requests unbounded initial data. To check whether a publisher respects demand, create the verifier with an initial request of `0`, then request elements step by step:

```java
@Test
void emitsOnlyWhenDemandArrives() {
    StepVerifier.create(Flux.range(1, 3), 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .verifyComplete();
}
```

`thenRequest(n)` sends additional demand. This test verifies the subscriber receives data only after requesting it. It is useful for `Flux` instances backed by queues, event sources, or adapters that must conform to Reactive Streams.

If you need to verify no elements are emitted while demand is 0, you can use `expectNoEvent(Duration)` after `expectSubscription()`:

```java
StepVerifier.create(Flux.range(1, 3), 0)
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(10))
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify();
```

The example uses the synchronous `range` source, so it emits no elements while demand remains 0. Do not use `Flux.interval` to illustrate this scenario: `interval` may emit ticks without demand and terminate with an overflow error rather than buffering ticks in a queue.

Note: `expectNoEvent` treats subscription itself as an event. Therefore, when using it to verify a signal-free window, call `expectSubscription()` first. `thenAwait` only waits/advances time; it does not assert that no signals arrived during that interval.

## 9. Testing Cancellation

Real-time streams typically end only when the client cancels, the connection closes, or the server emits an error. When the client is no longer interested in the data, cancellation must propagate to the source to release resources.

```java
@Test
void cancelsUpstreamWhenClientLeavesStream() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofMillis(100))
            .doOnCancel(() -> cancelled.set(true)))
        .thenAwait(Duration.ofMillis(250))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
```

The timed publisher is created inside the supplier so the virtual scheduler replaces the time scheduler before subscription begins. `thenCancel()` sends cancel instead of waiting for completion. `doOnCancel` is useful to check that cleanup was triggered, though if the source holds external resources, also verify that the resource is actually closed or the downstream subscription is disposed.

## 10. Testing Mapped Errors and Recovery

Services may translate technical errors into domain errors using `onErrorMap`:

```java
Mono<DeviceStatus> result = repository.findById("device-42")
    .onErrorMap(DataAccessException.class,
        error -> new DeviceStoreException("Cannot load device", error));

StepVerifier.create(result)
    .expectError(DeviceStoreException.class)
    .verify();
```

With `onErrorResume`, a service can fall back when an error belongs to an allowed category:

```java
Mono<DeviceStatus> result = remoteClient.status("device-42")
    .onErrorResume(TimeoutException.class,
        error -> cache.findStatus("device-42"));

StepVerifier.create(result)
    .expectNextMatches(status -> status.source().equals("cache"))
    .verifyComplete();
```

Tests must verify the fallback runs only for the defined error types. Avoid falling back on every `Throwable`, as that can mask programming bugs, authentication failures, or data corruption errors.

## 11. Testing Controlled Retries

Retry creates a new subscription to the source. Check both the attempt count and the types of errors eligible for retry:

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> source = Mono.defer(() -> {
    int attempt = attempts.incrementAndGet();
    if (attempt < 3) {
        return Mono.error(new TransientServiceException());
    }
    return Mono.just("ok");
}).retryWhen(Retry.max(2)
    .filter(TransientServiceException.class::isInstance));

StepVerifier.create(source)
    .expectNext("ok")
    .verifyComplete();

assertThat(attempts).hasValue(3);
```

`Mono.defer` ensures the counter increments on each subscription. `Retry.max(2)` allows up to two retries after the initial attempt, so the maximum total attempts is three. `filter` restricts retries to the selected transient errors.

Do not retry all RSocket errors by default. Authorization failures, invalid routes, invalid payloads, or business rejections rarely resolve themselves on retry. For commands with side effects, retries are only safe with an idempotency key or a separate operation-status lookup mechanism.

## 12. Testing Timeouts with Virtual Time

You do not need to wait real seconds to test timeouts. `withVirtualTime` replaces Reactor's time scheduler with a virtual scheduler:

```java
@Test
void timesOutWhenSourceDoesNotRespond() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(5)))
        .thenAwait(Duration.ofSeconds(5))
        .expectError(TimeoutException.class)
        .verify();
}
```

The publisher must be created inside the `withVirtualTime` supplier. If you create `Flux.interval` or `Mono.delay` before calling the verifier, it may already hold a real scheduler and ignore virtual time.

Virtual time only controls schedulers that Reactor Test can replace. It does not make JDBC, sockets, `Thread.sleep`, or blocking libraries run faster. For blocking operations, mock dependencies or use bounded real-time timeouts in integration tests.

## 13. Testing Retry Backoff with Virtual Time

Retries with delays should be tested without waiting in real time:

```java
@Test
void retriesWithBackoffAndThenFails() {
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                attempts.incrementAndGet();
                return Mono.<String>error(new TransientServiceException());
            }).retryWhen(Retry.backoff(2, Duration.ofSeconds(1))
                .jitter(0)
                .filter(TransientServiceException.class::isInstance)))
        .thenAwait(Duration.ofSeconds(3))
        .expectError(TransientServiceException.class)
        .verify();

    assertThat(attempts).hasValue(3);
}
```

The example disables jitter so retry timings are predictable in the test. `Retry.backoff(2, 1s)` performs one initial attempt and up to two retries with increasing delays. Create the entire pipeline inside the supplier so the retry scheduler is virtualized.

If your retry configuration uses `onRetryExhaustedThrow`, check the final exception type according to the actual contract. Reactor may wrap the original failure in a retry-exhausted exception unless final error emission is configured otherwise.

## 14. Using StepVerifierOptions for Scenario Names and Demand

For complex tests, `StepVerifierOptions` lets you name the scenario and configure the initial request:

```java
StepVerifier.create(
        telemetryService.watch("device-42"),
        StepVerifierOptions.create()
            .scenarioName("telemetry stream emits ordered events")
            .initialRequest(0))
    .expectSubscription()
    .thenRequest(2)
    .expectNextCount(2)
    .thenCancel()
    .verify();
```

Scenario names make error messages easier to locate in large suites. `initialRequest(0)` lets the test control demand explicitly. When a test does not concern backpressure, use the default initial request to keep the script concise.

## 15. Testing Reactor Context

Reactive applications often store tenant, security context, or correlation data in the Reactor Context. Switching threads via `publishOn`/`subscribeOn` does not lose the context when the pipeline is built properly with Reactor Context.

```java
@Test
void readsTenantFromReactorContext() {
    Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get("tenantId")))
        .contextWrite(Context.of("tenantId", "tenant-a"));

    StepVerifier.create(result)
        .expectAccessibleContext()
        .contains("tenantId", "tenant-a")
        .then()
        .expectNext("tenant-a")
        .verifyComplete();
}
```

`expectAccessibleContext()` verifies the context is accessible upon subscription. You can use `expectNoAccessibleContext()` when the contract requires that a publisher receive no context. With Spring Security, test principals via `ReactiveSecurityContextHolder` or Spring Security's test support rather than assuming `ThreadLocal` is present across all schedulers.

## 16. Using TestPublisher to Control Source Signals

`TestPublisher` lets tests manually emit elements, complete, or error. It is useful when you need to control exactly when the source produces data:

```java
@Test
void mapsValuesFromAnExternalPublisher() {
    TestPublisher<Integer> source = TestPublisher.create();

    Flux<String> result = source.flux()
        .map(value -> "value-" + value);

    StepVerifier.create(result)
        .then(() -> source.emit(1, 2))
        .expectNext("value-1", "value-2")
        .verifyComplete();
}
```

`emit(...)` emits elements and then completes. If you want to emit items individually and control the terminal signal separately, use `next(...)`, `complete()`, or `error(...)`. `TestPublisher` also has compliant and non-compliant Reactive Streams modes; use non-compliant mode only when intentionally testing how code handles a contract-violating publisher.

## 17. Using PublisherProbe to Check Fallback Branches

Checking the final value is sometimes not enough to know whether a publisher branch was subscribed to. `PublisherProbe` lets you verify whether a branch was subscribed, requested, or cancelled:

```java
@Test
void subscribesToFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("cached"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("cached")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
}
```

Probes are especially useful when testing `switchIfEmpty`, `onErrorResume`, caches, or lazy branches. They distinguish "returned the expected value" from "executed through the expected branch."

## 18. Testing Errors in RSocket Handlers

Spring RSocket handlers typically return `Mono` or `Flux`. You can invoke the handler directly to test its reactive contract without opening a socket:

```java
@Test
void mapsDeviceNotFoundToDomainError() {
    when(deviceService.getStatus("missing"))
        .thenReturn(Mono.error(new DeviceNotFoundException("missing")));

    Mono<DeviceStatus> result = handler.status(
        new DeviceQuery("missing"));

    StepVerifier.create(result)
        .expectError(DeviceNotFoundException.class)
        .verify();
}
```

This example assumes the handler calls a reactive service and the test uses a mock framework like Mockito. It tests the handler's mapping logic; it does not test routing metadata, serialization, transport, authentication interceptors, or TCP/WebSocket connections.

With request-stream:

```java
@Test
void streamsTelemetryUntilCancelled() {
    Flux<TelemetryPoint> result = handler.watch(
        new TelemetryQuery("device-42"));

    StepVerifier.create(result)
        .expectNextCount(2)
        .thenCancel()
        .verify();
}
```

If a stream is infinite, the test must have a clear stopping point: bound it with `take`, cancel with `thenCancel`, or drive the source with `TestPublisher`. Never call `verifyComplete()` on a stream designed to live indefinitely.

## 19. Testing Transport Errors and Business Errors at Different Layers

`StepVerifier` can verify that a publisher emits an error, but it does not automatically distinguish whether that error came from RSocket transport or from a service. Separate tests into groups:

| Layer | Examples | Appropriate Tools |
|---|---|---|
| Publisher/service | Validation error, empty result, fallback, retry | StepVerifier, Mockito/TestPublisher |
| Handler | Mapping DTOs and domain errors to publishers | StepVerifier with mock services |
| Messaging/security | Route, metadata, authorization, codec | Spring integration tests and RSocket client/server |
| Transport | TCP/WebSocket connect, close, timeout, disconnect | Integration tests with real server or test transport |
| Resilience | Reconnect, resume, cancellation, retry after network failure | Integration/fault-injection tests |

When integration tests verify errors through `RSocketRequester`, check the exception/error code the client actually receives; domain errors may be encoded into application errors according to server configuration. Do not assume server-side exception classes are always transmitted intact over the wire.

## 20. Setting Verifier Timeouts to Prevent Hanging Tests

`verify()` waits for the publisher to finish according to the script. For publishers that do not terminate or failing tests, the default wait can make the suite hang for a long time. You can specify an explicit timeout:

```java
StepVerifier.create(Mono.delay(Duration.ofMillis(10)))
    .expectNext(0L)
    .verifyComplete();
```

In suites requiring bounded runtimes, use `verify(Duration)`:

```java
StepVerifier.create(service.find("device-42"))
    .expectNextCount(1)
    .expectComplete()
    .verify(Duration.ofSeconds(2));
```

Or configure a default timeout once in test setup via `StepVerifier.setDefaultTimeout(...)`. Do not set the timeout so short that tests become flaky on CI. A verifier timeout bounds how long the test waits; it does not replace a service's business timeout or an RSocket request timeout.

## 21. Common Mistakes When Using StepVerifier

- Calling `.block()` before passing the publisher to the verifier, so the test no longer tests the reactive pipeline.
- Calling `subscribe()` manually in the test before using `StepVerifier`, creating two separate subscriptions.
- Expecting `Mono.empty()` to emit `null`.
- Using `verifyComplete()` on a real-time `Flux` that never completes.
- Forgetting `thenCancel()` after inspecting part of an infinite stream.
- Creating a timed publisher before `withVirtualTime`, causing a real scheduler to be used.
- Using `thenAwait` and assuming it asserted no signals arrived; use `expectNoEvent` when you want that assertion.
- Calling `expectNoEvent` before consuming `onSubscribe`.
- Omitting timeouts, causing tests to hang indefinitely when a publisher stalls.
- Checking only that an error exists without verifying the type and required domain details.
- Retrying every exception, including unrecoverable errors or non-idempotent commands.
- Using handler unit tests to conclude that transport, codecs, and security work.

## 22. Workflow for Writing a StepVerifier Test

1. Identify the publisher contract: values, count, ordering, and terminal signal.
2. Construct the lazy publisher; mock dependencies if you need to control outcomes.
3. Choose `StepVerifier.create` or `withVirtualTime` depending on timing characteristics.
4. Set an initial request if testing backpressure.
5. Write assertions for elements, errors, completion, or cancellation in order.
6. Use `verifyComplete`, `verify`, or `verify(Duration)` to execute the script.
7. Assert side effects, invocation counts, fallback branches, and cleanup outside the verifier.
8. Keep separate integration tests for routing, metadata, security, and transport.

## 23. Design Rules

1. Use `StepVerifier` to verify reactive signals instead of calling `block()`.
2. Distinguish `onNext`, `onComplete`, `onError`, and cancellation.
3. Test `Mono` with a value, empty, and error outcomes.
4. Test ordering, count, and contents of `Flux` elements.
5. Use initial request and `thenRequest` to test demand/backpressure.
6. Use `thenCancel` to verify streams can stop and cleanup triggers.
7. Use `withVirtualTime` for delays, intervals, timeouts, and retry backoff; construct publishers inside the supplier.
8. Use `expectErrorMatches`/`expectErrorSatisfies` to verify domain errors.
9. Use `TestPublisher` and `PublisherProbe` when you need to drive sources or verify lazy branches.
10. Test Reactor Context if handlers depend on tenant, principal, or trace context.
11. Set verifier timeouts so tests do not hang indefinitely.
12. Pair publisher unit tests with RSocket integration tests for routing, codecs, security, and transport.

`StepVerifier` turns the contract of `Mono` and `Flux` into a readable, verifiable signal script. When tests accurately verify values, order, demand, errors, completion, and cancellation, RSocket services and handlers maintain far more reliable reactive behavior. Protocol-dependent pieces such as routing, metadata, authentication, and TCP/WebSocket still require dedicated integration tests to confirm the full wire path.
