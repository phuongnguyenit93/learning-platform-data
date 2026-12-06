# Testing Pipelines and Cancellation in the Spring Vault Reactive API

## 1. Lesson Objectives

In the **SPRING_VAULT** module, Java applications can use `VaultTemplate` to read KV secrets, call Transit encryption, use PKI, or manage other Vault operations. For WebFlux applications or asynchronous I/O flows, Spring Vault also provides **`ReactiveVaultTemplate`**, implementing **`ReactiveVaultOperations`**, allowing Vault operations to be composed into Reactor `Mono` and `Flux` pipelines.

A reactive pipeline should be tested on at least two dimensions: **the signals the subscriber receives** (`onNext`, `onComplete`, `onError`) and **what happens when the subscriber cancels** (`cancel`). The latter is critical when a WebFlux request is aborted by the user, an operation hits `timeout`, or a `Flux` stream stops via `take`.

This lesson in the **Reactive API** chapter focuses on:

- Building and testing Vault read pipelines with `ReactiveVaultOperations` and `ReactiveVaultKeyValueOperations`.
- Using `StepVerifier` to assert values, normal completion, errors, subscriptions, and cancellation.
- Using `PublisherProbe`, `doOnCancel`, and `doFinally` to observe cancellation at the **right layer**.
- Using `StepVerifier.withVirtualTime` for time-based operators, with clear limits when real operations involve HTTP I/O.
- Distinguishing **subscription cancellation** from **rolling back a Vault-processed operation**, revoking a Vault token, or revoking a secret lease.
- Testing timeouts, retries, backpressure, resource cleanup, and integration scenarios against an isolated Vault.
- Keeping Vault tokens, lease IDs, passwords, KV contents, and related keys secret across both pipelines and test reports.

> **Principle:** `cancel()` is a control signal at the Reactive Streams layer. It is not a `vault token revoke` or `sys/leases/revoke` command, nor does it guarantee an HTTP request that reached Vault was rolled back.

## 2. Reactive Streams Signals

A `Publisher` does not necessarily send an HTTP request when **declared**. When a `Subscriber` subscribes, the sequence starts with `onSubscribe(Subscription)`. The subscriber requests data via `request(n)`; the publisher then emits up to that demand and terminates with either `onComplete` or `onError`.

```mermaid
sequenceDiagram
    participant C as Caller / Subscriber
    participant P as Mono or Flux
    participant V as Vault HTTP client

    C->>P: subscribe()
    P-->>C: onSubscribe(subscription)
    C->>P: request(n)
    P->>V: Send Vault request
    alt Read succeeds
        V-->>P: Result
        P-->>C: onNext(value)
        P-->>C: onComplete()
    else Read or permission error
        V-->>P: Error
        P-->>C: onError(error)
    else Caller no longer needs result
        C->>P: subscription.cancel()
        P->>V: Signal upstream stop when supported
        Note over P,V: Request or side effect on Vault may have already occurred
    end
```

### Distinguishing `Mono` and `Flux`

| Characteristic | `Mono<T>` | `Flux<T>` |
| --- | --- | --- |
| Element count | At most one `onNext` | 0 to N `onNext` |
| Successful completion | `onComplete`, with or without a value | `onComplete` after stream of values |
| Error completion | `onError` | `onError` |
| Cancellation | `Subscription.cancel()` | `Subscription.cancel()` |
| Spring Vault example | `kv.get("apps/demo")` | `vault.list("path")` |
| Behavior on cancel | Stops delivery of unemitted values as upstream supports | Stops requesting items and signals upstream to stop |

At **cancellation**, the subscriber does not receive a terminal `onCancel` signal. `cancel` is an invocation on `Subscription`, **distinct** from `onComplete` or `onError`. Hooks such as `doOnCancel` and `doFinally(SignalType.CANCEL)` observe cancellation requests at the Reactor layer.

### Three Outcomes to Test Separately

| Outcome | What the test should prove |
| --- | --- |
| Success | Exact expected values and `onComplete` |
| Error | Exact error class/condition and `onError` |
| Cancellation | Cancellation reaches the intended layer; do not expect `onComplete` or `onError` afterward |

A test that only checks `Mono` emits the expected value does not prove cancellation works when a client disconnects or aborts a request.

## 3. Reactive Vault API: Building Pipelines Properly

Spring Vault provides `ReactiveVaultTemplate` and `ReactiveVaultOperations`. From there you can select specialized APIs for KV v2, Transit, or other endpoints. These APIs use compatible reactive authentication/token suppliers and dispatch HTTP via a reactive client.

Example with KV v2:

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import reactor.core.publisher.Mono;
import org.springframework.vault.support.VaultResponse;

ReactiveVaultKeyValueOperations kv =
        reactiveVaultOperations.opsForKeyValue("kv", KeyValueBackend.KV_2);

Mono<VaultResponse> result = kv.get("apps/demo");
```

Here:

- `kv` is the KV v2 **mount**; `apps/demo` is the relative secret path inside the mount.
- `get` returns `Mono<VaultResponse>`; validate data before converting to a business DTO.
- When a secret does not exist, the reactive API may emit `Mono.empty()`. Service design must define whether that is optional or a domain error.
- Live requests require a Vault token with `read` permission on `kv/data/apps/demo`.

### Do Not Mix Blocking `VaultTemplate` Into a Reactive Pipeline

Example to avoid on the event-loop:

```java
// Avoid placing blocking I/O inside map() of a WebFlux pipeline.
return Mono.just("apps/demo")
        .map(path -> vaultTemplate.read(path));
```

`VaultTemplate` is synchronous; calling it directly in `map` can block a reactive thread. When building a reactive service, prefer `ReactiveVaultOperations`. If integrating a blocking library is unavoidable, offload to a separate scheduler (`Schedulers.boundedElastic()`) and note its bounds; that does not turn blocking I/O into non-blocking I/O.

## 4. A Testable Sample Service

Suppose a service returns only a public **feature flag**, while the Vault entry may hold extra secret fields. Inject `ReactiveVaultKeyValueOperations` via the constructor so unit tests can mock the source while avoiding exposing raw `VaultResponse` across the API.

```java
package example.vault;

import java.util.Map;

import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class FlagService {

    public record PublicFlag(boolean enabled) {}

    private final ReactiveVaultKeyValueOperations kv;

    public FlagService(ReactiveVaultKeyValueOperations kv) {
        this.kv = kv;
    }

    public Mono<PublicFlag> readFlag() {
        return Mono.defer(() -> kv.get("apps/feature"))
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Feature settings unavailable")))
                .map(this::toPublicFlag);
    }

    private PublicFlag toPublicFlag(VaultResponse response) {
        Map<String, Object> data = response.getData();
        Object raw = data == null ? null : data.get("enabled");

        if (!(raw instanceof Boolean)) {
            throw new IllegalStateException("Invalid feature settings");
        }

        return new PublicFlag((Boolean) raw);
    }
}
```

`Mono.defer(...)` serves a concrete purpose: `kv.get(...)` runs **when the subscriber subscribes**, not when the service builds the publisher. It also helps test how many times requests are initiated per subscription. Even without `defer`, most Spring Vault reactive I/O publishers execute requests only upon subscription; `defer` here makes the initiation boundary explicit and easy to observe.

A configuration class exposing `ReactiveVaultKeyValueOperations` from `ReactiveVaultOperations`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

@Configuration(proxyBeanMethods = false)
class ReactiveVaultKvConfiguration {

    @Bean
    ReactiveVaultKeyValueOperations reactiveKv(
            ReactiveVaultOperations vault) {
        return vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    @Bean
    FlagService flagService(ReactiveVaultKeyValueOperations reactiveKv) {
        return new FlagService(reactiveKv);
    }
}
```

This example shows only the adapter bean, **assuming the app already configures `ReactiveVaultOperations`, Vault endpoint, TLS, and authentication**. A complete setup may use Spring Cloud Vault or Spring Vault's reactive client configuration. Never embed static Vault tokens into source code just to run tests.

## 5. Setting Up Reactor Test

In a Maven project already managing Spring Vault and Reactor versions, add `reactor-test` for testing:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

Tests can use JUnit Jupiter, AssertJ, and Mockito as configured by the project. Key APIs:

| API | What is it for? |
| --- | --- |
| `StepVerifier.create(publisher)` | Subscribes and verifies signal sequences |
| `expectSubscription()` | Asserts a subscription occurred |
| `expectNext(...)` / `assertNext(...)` | Checks `onNext` values |
| `verifyComplete()` | Asserts the pipeline completes normally |
| `expectError(...)` / `verifyError(...)` | Asserts `onError` |
| `thenCancel()` | Sends `Subscription.cancel()` and ends the test scenario |
| `verify(Duration)` | Runs verification with a real-time timeout to avoid hanging tests |
| `PublisherProbe.of(...)` | Observes whether upstream was subscribed/requested/cancelled |
| `TestPublisher` | Emits controlled signals in tests |
| `withVirtualTime(...)` | Tests scheduler/timer-dependent operators without waiting on wall time |

Easy-to-miss detail: **`StepVerifier` does not actually run just because you chained expectations**; you must call `verify()`, `verify(Duration)`, or one of the `verify*` shortcuts.

## 6. Testing Success, Empty, and Errors

### 6.1. Success: Returning the Exact DTO and Completing

```java
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class FlagServiceTest {

    private final ReactiveVaultKeyValueOperations kv =
            org.mockito.Mockito.mock(ReactiveVaultKeyValueOperations.class);

    @Test
    void readsApprovedFieldOnly() {
        VaultResponse response = new VaultResponse();
        response.setData(Map.of(
                "enabled", true,
                "internalApiKey", "FAKE_VALUE_DO_NOT_RETURN"));

        when(kv.get("apps/feature")).thenReturn(Mono.just(response));

        FlagService service = new FlagService(kv);

        StepVerifier.create(service.readFlag())
                .expectNext(new FlagService.PublicFlag(true))
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }
}
```

`record PublicFlag` provides value-based `equals`, so `expectNext(...)` checks the exact boolean. `internalApiKey` is intentionally omitted. With real sensitive data, never log `VaultResponse` or serialize it raw to frontends.

### 6.2. When the KV Secret Does Not Exist

```java
@Test
void missingSecretIsDomainError() {
    when(kv.get("apps/feature")).thenReturn(Mono.empty());

    StepVerifier.create(new FlagService(kv).readFlag())
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("unavailable"))
            .verify(Duration.ofSeconds(2));
}
```

`Mono.empty()` from the source API can mean "no secret found"; in this service we **intentionally** convert it into an error. If business logic permits an absent secret, return `Mono.empty()` or a safe fallback DTO, and test that exact behavior.

### 6.3. Vault or Network Errors

```java
@Test
void upstreamFailurePropagates() {
    RuntimeException simulated =
            new RuntimeException("simulated upstream failure");

    when(kv.get("apps/feature")).thenReturn(Mono.error(simulated));

    StepVerifier.create(new FlagService(kv).readFlag())
            .expectErrorSatisfies(error ->
                    org.assertj.core.api.Assertions.assertThat(error)
                            .isSameAs(simulated))
            .verify(Duration.ofSeconds(2));
}
```

This test verifies only **the error signal**. In real applications, HTTP 403, timeouts, expired tokens, and network errors must be classified to return appropriate application error codes; never leak raw exceptions, Vault tokens, internal paths, or auth responses to HTTP clients.

## 7. What Is Cancellation in Practice?

When a subscriber has `subscribe`d to a pipeline and then calls `cancel()`, the cancellation request propagates upstream through operators per the Reactive Streams contract. Reactor can stop timers, drop demand, or release compatible resources. In practice, however, outcomes depend on **where you observe**, race conditions, and upstream behavior.

### Distinguishing Four Situations

| Situation | Meaning |
| --- | --- |
| No one has subscribed yet | No subscription to cancel; network requests normally have not started |
| Waiting on an unemitted `Mono` | Cancel propagates upstream and asks work to stop |
| `onComplete`/`onError` already emitted | Pipeline already terminated; cancelling afterward does not mean an operation was aborted |
| Vault processed a write before cancel arrived | Server-side effects **may already exist** even if the client never receives the reply |

**Do not infer from receiving `SignalType.CANCEL` that Vault did not read, write, encrypt, issue a certificate, or issue dynamic credentials.** Cancellation is a client-side signal; rollback requires a separate mechanism if business logic genuinely needs it.

## 8. Testing `thenCancel()` and Observing Upstream

`StepVerifier.thenCancel()` simulates stopping an incomplete pipeline. Never call `verifyComplete()` on a pipeline cancelled by the test; completion and cancellation are different outcomes.

### 8.1. Checking with `PublisherProbe`

`PublisherProbe` verifies **upstream actually received cancellation** from the pipeline:

```java
import static org.mockito.Mockito.when;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

@Test
void cancellingPipelineCancelsVaultSourcePublisher() {
    PublisherProbe<VaultResponse> probe =
            PublisherProbe.of(Mono.<VaultResponse>never());

    when(kv.get("apps/feature")).thenReturn(probe.mono());

    FlagService service = new FlagService(kv);

    StepVerifier.create(service.readFlag())
            .expectSubscription()
            .thenCancel()
            .verify(Duration.ofSeconds(2));

    probe.assertWasSubscribed();
    probe.assertWasRequested();
    probe.assertWasCancelled();
}
```

Explanation:

- `Mono.never()` does not emit values, completion, or errors on its own, giving the test time to cancel before termination.
- `probe.mono()` is an instrumented upstream observing subscription, demand, and cancellation.
- `thenCancel()` is the subscriber's cancel action in the test.
- `probe.assertWasCancelled()` proves the adapter/upstream layer **received cancellation**.
- Because this is a **stub**, the test **does not prove a real HTTP socket closed**, Vault aborted processing, or any lease was revoked.

When a `Mono` completes too quickly, you cannot guarantee cancel wins the race. Use an incomplete source or latches/fixtures to control sequencing rather than hoping a real Vault request happens to be slow.

### 8.2. Testing the `doOnCancel` Hook

`doOnCancel` fits observation logic when cancellation flows downstream-to-upstream:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void doOnCancelIsInvoked() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Mono<String> pipeline = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(pipeline)
            .expectSubscription()
            .thenCancel()
            .verify(Duration.ofSeconds(2));

    assertThat(cancelled).isTrue();
}
```

Hooks should only run lightweight work such as incrementing metrics or flipping status flags; never log Vault tokens, lease IDs, or secret data. Do not launch an asynchronous revoke request inside `doOnCancel` without managing its errors, ordering, and lifetime; doing so creates hard-to-test "fire and forget" work.

### 8.3. `doFinally` Tracks Every Termination Mode

`doFinally(signal -> ...)` receives `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. It suits measuring duration and incrementing counters by termination reason:

```java
import reactor.core.publisher.SignalType;

Mono<FlagService.PublicFlag> instrumented =
        service.readFlag()
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        cancellationCounter.increment();
                    } else if (signal == SignalType.ON_ERROR) {
                        errorCounter.increment();
                    } else if (signal == SignalType.ON_COMPLETE) {
                        successCounter.increment();
                    }
                });
```

In this example, the counters are injected metrics objects; the snippet is not a standalone class. Reactor runs `doFinally` **after delivering the terminal/cancel signal downstream**, so in tests watch assertion timing right after completion. Use `PublisherProbe` when you need concrete proof that **upstream received cancel**.

## 9. Cancellation at One Layer Differs from Downstream Cancellation

A pipeline can appear to complete normally downstream while **cancelling upstream**. For instance, `take(1)` completes the stream after the first element and cancels its upstream subscription to stop receiving more.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void takeOneCompletesDownstreamAndCancelsUpstream() {
    AtomicBoolean upstreamCancelled = new AtomicBoolean();

    Flux<Integer> upstream = Flux.range(1, 100)
            .doOnCancel(() -> upstreamCancelled.set(true));

    StepVerifier.create(upstream.take(1))
            .expectNext(1)
            .verifyComplete();

    assertThat(upstreamCancelled).isTrue();
}
```

`StepVerifier` at the end of `take(1)` sees `onComplete`, whereas upstream sees `cancel`. When debugging incidents, **know where hooks are placed** and which layer you are observing.

Operators like `next()`, `take(n)`, `timeout`, `switchMap`, and `flatMap` when superseded or completing early can cancel related upstream publishers. Tests must specify **which subscription** is cancelled rather than assuming no background work remains anywhere in the pipeline.

## 10. `Disposable.dispose()` in Application Code

When calling `subscribe()` manually, Reactor returns a `Disposable` to stop the subscription:

```java
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

Mono<String> source = Mono.never();

Disposable disposable = source
        .doOnCancel(() -> System.out.println("subscription cancelled"))
        .subscribe();

disposable.dispose();
```

This example illustrates `dispose()`, not a default pattern for WebFlux controllers. Calling `subscribe()` yourself makes your code responsible for lifecycle, cancellation, and error handling; `subscribe()` should normally not be invoked inside a reactive service just to "trigger" Vault.

**In WebFlux**, return `Mono`/`Flux` from services and controllers so the framework subscribes per request. Calling `subscribe()` and detaching work from the request makes HTTP client cancellation hard to propagate to the detached work.

### Testing `dispose()` with a Controllable Source

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

@Test
void disposingSubscriptionInvokesCancellation() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Disposable d = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true))
            .subscribe();

    d.dispose();

    assertThat(d.isDisposed()).isTrue();
    assertThat(cancelled).isTrue();
}
```

Do not treat `dispose()` as deleting data in Vault. It only terminates the subscription managed by that `Disposable`.

## 11. Testing Time with `withVirtualTime`

Pipelines containing `delay`, `interval`, `timeout`, or backoff `retryWhen` can make tests slow if run on wall-clock time. `StepVerifier.withVirtualTime` replaces Reactor's default schedulers within the test scope to advance time fast.

Example testing cancellation before a delayed emission:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void cancelsBeforeDelayedEmission() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(10))
                    .doOnCancel(() -> cancelled.set(true)))
            .expectSubscription()
            .expectNoEvent(Duration.ofMinutes(2))
            .thenCancel()
            .verify(Duration.ofSeconds(2));

    assertThat(cancelled).isTrue();
}
```

Notes:

- **Create the publisher inside the supplier** passed to `withVirtualTime`, like `() -> Mono.delay(...)`. Building the publisher beforehand and returning an existing variable may prevent scheduler replacement.
- `expectNoEvent` counts the **subscription** signal too, so call `expectSubscription()` before asserting no events occur.
- `thenAwait(duration)` simply advances time; `expectNoEvent(duration)` also asserts zero signals arrived during that span.
- `verify(Duration.ofSeconds(2))` caps the **real wall-clock runtime of the test** to prevent hanging tests.
- Virtual time **does not speed up Vault HTTP servers, TCP networks, Kubernetes TokenReview, or lease TTLs inside Vault**. Use it for Reactor logic on controlled schedulers; test real Vault behavior with dedicated fixtures/integration environments.

A common pitfall is using a custom scheduler outside virtual time's scope or blocking a thread waiting on data that needs virtual time to advance. When a test hangs, check when operators are instantiated and which scheduler they actually use.

## 12. Cancelling Subscriptions on `timeout`

`timeout` converts waiting too long into `onError(TimeoutException)` downstream while **cancelling upstream** to stop unneeded work:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void timeoutProducesError() {
    Mono<String> pipeline =
            Mono.<String>never()
                    .timeout(Duration.ofMillis(50));

    StepVerifier.create(pipeline)
            .expectError(TimeoutException.class)
            .verify(Duration.ofSeconds(2));
}
```

To verify upstream cancellation:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

@Test
void timeoutCancelsUpstream() {
    PublisherProbe<String> probe =
            PublisherProbe.of(Mono.<String>never());

    StepVerifier.create(probe.mono().timeout(Duration.ofMillis(50)))
            .expectError(java.util.concurrent.TimeoutException.class)
            .verify(Duration.ofSeconds(2));

    probe.assertWasCancelled();
}
```

Differences:

- For the **caller**, the outcome is `TimeoutException`.
- For **upstream**, the subscription is requested to cancel.
- For the **Vault server**, the request may not have arrived, may be running, or may have completed. A client-side timeout **does not confirm server-side operation status**.

For plain KV reads, the client may retry per policy. For KV writes, credential issuance, side-effecting Transit calls, PKI certificate creation, or lease revocation, evaluate idempotency and retry consequences before automatically resending.

## 13. Backpressure and Early Cancellation in `Flux`

Backpressure lets downstream express demand via `request(n)`. It is especially helpful with multi-element `Flux` streams such as `list(...)` results or processing pipelines over Vault responses.

Example requesting only the first element:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void requestsOneThenCancels() {
    Flux<String> source = Flux.just("first", "second", "third");

    StepVerifier.create(source, 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext("first")
            .thenCancel()
            .verify(Duration.ofSeconds(2));
}
```

Here `StepVerifier.create(source, 0)` starts with zero initial demand and explicitly calls `thenRequest(1)`. The test confirms only the first element is received within demand before cancelling.

However, **backpressure does not guarantee the Vault HTTP server streams responses item by item**. A Vault endpoint may return the entire JSON payload in one HTTP response, which Spring Vault then emits as a `Flux`. Consequently, limiting Reactor demand **does not necessarily reduce resources consumed by the initial Vault request**.

### When to Use `TestPublisher`

`TestPublisher` in `reactor-test` lets tests emit `next`, `complete`, `error`, or simulate races explicitly. It is great for testing operators/services independently of HTTP. However, it does not accurately model Vault auth, TLS, JSON decoding, or server-side execution timing.

Example:

```java
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

@Test
void cancellationStopsTestPublisherSubscriber() {
    TestPublisher<Integer> source = TestPublisher.create();

    StepVerifier.create(source.flux())
            .expectSubscription()
            .thenCancel()
            .verify(Duration.ofSeconds(2));

    source.assertCancelled();
}
```

To test non-compliant publishers violating Reactive Streams rules, `TestPublisher.createNoncompliant(...)` creates non-compliant sources for targeted tests. Never treat intentionally non-compliant publisher behavior as standard Spring Vault API behavior.

## 14. Does Cancel Roll Back a Vault Request?

The answer is **you cannot assume that**.

```mermaid
flowchart TD
    A["HTTP client/WebFlux cancels subscription"] --> B["Cancel propagates up Reactor pipeline"]
    B --> C{"What state is the Vault request in?"}
    C -->|Not yet sent| D["I/O may never start"]
    C -->|Sending / in progress| E["Client tries to stop waiting or close I/O"]
    C -->|Vault already processed| F["Side effect may already exist"]
    E --> G["Server-side outcome is uncertain"]
    F --> H["Requires deliberate lookup/reconcile or revoke"]
    G --> H
```

| Operation | What cancellation can achieve | What you **cannot** assume |
| --- | --- | --- |
| KV v2 read | Stop waiting for unneeded results | Request definitely never reached Vault |
| Secret listing | Reduce downstream consumption demand | Vault server trimmed output to match backpressure |
| KV v2 write/patch | Client stops waiting | Record was not created or was rolled back |
| Transit encrypt/decrypt | Client stops processing results | Vault did not execute the operation or emit audit events |
| PKI certificate / dynamic credential issue | Client stops awaiting response | Certificate/credential and lease were not issued |
| Lease or token renew/revoke | Client stops waiting on reply | Vault did not execute or succeeded |

**Reactor cancellation is not a transaction rollback.** For operations with external side effects, design stateful business operations with request IDs or correlation IDs, post-timeout status lookups, safe retries, and cleanup plans.

For example, if a dynamic database credential request times out after Vault issued the credential, the client response may lack the `lease_id` needed for immediate revocation. Relying on TTLs and Vault's orphan cleanup is part of proper design, not just calling `dispose()`.

## 15. Retry, `repeat`, and Idempotency

`retry`/`retryWhen` operators create a **new subscription** upstream upon error. When upstream makes a Vault call, retrying can execute a **new request**. This differs from "resuming a cancelled request".

### Be Careful When Retrying

```java
// Illustrative example for an idempotent read after classifying errors.
Mono<FlagService.PublicFlag> pipeline =
        service.readFlag()
                .retryWhen(
                        reactor.util.retry.Retry.backoff(
                                2, Duration.ofMillis(100))
                        .filter(TransientVaultFailure::isRetryable));
```

`TransientVaultFailure` here is an **application-defined error classifier**, not a built-in Spring Vault class; to use this snippet in a project, implement rules matching network/5xx/rate-limit errors as required.

Never unconditionally retry `403` (policy/auth), `404` missing secrets, or validation failures. For **writes or credential issuance**, check whether the request has idempotency or result lookup. Retrying after a timeout never proves the server failed to create a result the first time.

`repeat` and multiple subscribers subscribing to one cold publisher can also multiply Vault calls. When sharing results, `cache` or `share` alters subscription and cancellation lifecycles; test call counts, cache TTLs, security boundaries, and invalidation carefully. Never cache raw Vault tokens, private keys, or credentials beyond allowed lifetimes.

## 16. Connecting with Spring WebFlux

A WebFlux controller normally **returns the publisher** so the framework manages subscription:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/features")
class FeatureController {

    private final FlagService service;

    FeatureController(FlagService service) {
        this.service = service;
    }

    @GetMapping("/enabled")
    Mono<FlagService.PublicFlag> enabled() {
        return service.readFlag();
    }
}
```

If the caller closes the connection or a gateway cancels the request, WebFlux **can propagate cancellation** to the corresponding publisher depending on request timing and HTTP adapter behavior. Do not treat that as a guarantee that every in-flight Vault request is aborted on the server.

A controller with a broken lifecycle:

```java
@GetMapping("/bad")
Mono<String> badExample() {
    service.readFlag().subscribe(flag -> {
        // Work detached from request lifecycle; lacks error/cancel management.
        System.out.println(flag.enabled());
    });
    return Mono.just("started");
}
```

In the code above, the service calls `subscribe()` inside the request and returns a separate publisher. Cancelling the HTTP response subscription will not cancel the detached background work. Keep pipelines **composed** via `map`, `flatMap`, `zip`, etc., and return `Mono`/`Flux` directly.

## 17. Testing Across Multiple Layers

No single test proves the entire path from Reactor cancellation to the Vault server. Separate three layers with concrete evidence.

| Layer | Tools | What it proves |
| --- | --- | --- |
| Service/operator unit tests | `StepVerifier`, mocks, `PublisherProbe`, `TestPublisher` | Exact signals and cancellation reach mocks/upstream |
| HTTP client adapter | Mock HTTP server / controlled test client | Request is dispatched and response/connection aborts at expected times |
| Real Vault integration | Dev/Testcontainers Vault, dedicated policies, audits, lookups | **Actual** impact of a request and secret/lease state after timeout or cancel |

### 17.1. Isolated Vault Integration Scenario

Prepare an isolated dev Vault, enable KV v2 at mount `kv`, create secret `apps/feature` with dummy data only, and grant the test identity `read` on `kv/data/apps/feature`.

Test step-by-step:

1. Read the secret via `ReactiveVaultOperations`; verify data and completion with `StepVerifier`.
2. Read a non-existent path; verify `Mono.empty()`/domain mapping behavior for your exact library version.
3. Use an under-privileged token; verify HTTP 403 maps to an error without logging credentials.
4. Slow down the HTTP response **in a test proxy/mocked server** and cancel upstream before replying; observe cancellation in the client adapter.
5. Against a real Vault, simulate disconnect after sending a request and **inspect Vault state afterward**. Never assume the server skipped processing.
6. Record login/renew/retry counts when a publisher is subscribed multiple times. Avoid creating unnecessary tokens or leases in tests.
7. Use sentinel data to confirm DTOs, headers, logs, and test reports never emit raw Vault tokens or secrets.

In integration tests, bound real execution times and clean up mounts/test data per permissions in test environments only. Never use production Vaults to induce timeouts or cancellations.

### 17.2. WebFlux Testing with `WebTestClient`

`WebTestClient` is well suited for verifying normal and error HTTP status/JSON responses after services map `VaultResponse` to DTOs. For request cancellation, use a **purpose-built transport test**, such as a mock HTTP server holding the connection open until client disconnect; Reactor unit tests prove cancellation reaches the service.

Seeing `WebTestClient` report a timeout does not prove Vault halted an operation. In cancellation integration tests, measure **when the request was sent**, **when cancel fired**, **whether the request reached the mock server**, and **request state after cancel**. Avoid flaky tests built purely on `Thread.sleep`.

## 18. Recommended Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| Successful pipeline | `kv.get` returns valid data | `expectNext` matches DTO and `onComplete` |
| Missing secret | `Mono.empty()` | Domain error or contract-compliant fallback |
| Vault read error | `Mono.error` | `onError` with safe type and message |
| Cancel before reply | `PublisherProbe.of(Mono.never())` | Upstream receives cancellation |
| Cancel while waiting | Incomplete source, `thenCancel` | `doOnCancel` hook executes |
| Cancel after completion | `Mono.just(...)` | Completion already happened; do not treat as request abort |
| Early downstream end | `Flux.take(1)` | Downstream completes; upstream receives cancel |
| Timeout | `Mono.never().timeout(...)` | Downstream `TimeoutException`; upstream cancelled |
| Virtual time | `Mono.delay` created inside supplier | Tests cancel without waiting on wall-clock time |
| Backpressure | `StepVerifier.create(flux, 0)` | Receives only requested item count |
| Read retry | Classified transient failure | Subscription/request count matches policy |
| Side-effecting write retry | Timeout after request sent | Lookup/reconcile exists; no unconditional double-write |
| HTTP connection abort | Test server holds response | Demonstrates adapter behavior at instrumented level |
| Token/lease | Dev Vault issues test token/lease | Revoked/expired separately; cancellation is no substitute |
| Security | Dummy sentinels in secret/token fixtures | Zero token/data leakage in responses, logs, or reports |

## 19. Common Mistakes

1. **Calling `StepVerifier.create(...)` and forgetting `verify(...)`**: the test only describes expectations without subscribing.
2. **Treating `thenCancel()` like `verifyComplete()`**: cancellation is not a completion signal.
3. **Asserting `doFinally(CANCEL)` without knowing which layer the hook sits on**: downstream may complete while upstream cancels.
4. **Using `Mono.just(vaultTemplate.read(...))` in WebFlux**: the blocking Vault call runs eagerly at publisher creation; it never becomes non-blocking.
5. **Using virtual time to claim an HTTP server waited or stopped**: virtual time controls only replaced Reactor schedulers.
6. **Calling `subscribe()` inside services/controllers**: detaches work from request lifetimes and makes timely cancellation difficult.
7. **Auto-retrying side-effecting calls after cancel/timeout**: can mint duplicate secrets, certificates, or writes.
8. **Treating `dispose()` as token revoke or lease revoke**: they are independent scopes.
9. **Omitting test deadlines**: `verify()` can hang forever if a publisher emits no terminal signal.
10. **Logging `VaultResponse`/Vault tokens to inspect cancellation**: needlessly exposes sensitive security data.

## 20. Self-Assessment Questions and Exercises

**Questions:**

1. Which terminal signals do `Mono` and `Flux` have? Is `cancel` an `onError`?
2. Why must `StepVerifier.thenCancel()` be used for incomplete pipelines?
3. How do you prove upstream received cancellation using `PublisherProbe`?
4. When `Flux.take(1)` completes, why can upstream still observe `SignalType.CANCEL`?
5. Does `withVirtualTime` make Vault expire lease TTLs faster?
6. Does a client-side `TimeoutException` prove Vault has not processed a PKI certificate issuance request?
7. Why should you avoid manual `subscribe()` in WebFlux controllers?
8. If a dynamic database credential request reached Vault before cancellation, how must the lease be handled?
9. Why is retrying a KV read easier to control safely than retrying a KV write or credential issuance?
10. What evidence is required to confirm a real Vault request was terminated on the server side?

**Practice exercise:** Build `FlagService` as shown in this lesson, mock `ReactiveVaultKeyValueOperations`, and write `StepVerifier` tests for success/empty/error; write a cancellation test using `PublisherProbe.of(Mono.never())`; write a `withVirtualTime` test with a 10-minute delay cancelled at minute 2. Finally, spin up a dev Vault and a separate mock HTTP server to contrast what `StepVerifier` proves against real HTTP/Vault request state.

## 21. Key Takeaways

- Reactive Spring Vault provides `ReactiveVaultOperations`/`ReactiveVaultTemplate` and reactive KV/Transit interfaces. Pipelines execute only upon subscription.
- `StepVerifier` should assert values, completion, errors, **and** cancellation where applicable.
- `thenCancel()` sends cancellation; `PublisherProbe.assertWasCancelled()` proves the instrumented upstream received the signal.
- `doOnCancel` and `doFinally(SignalType.CANCEL)` support lightweight cleanup/metrics; hook placement dictates what is observed.
- `withVirtualTime` drives Reactor timers/schedulers, not Vault HTTP server time.
- Timeouts typically emit `onError` downstream and cancel upstream, yet **never guarantee rolling back Vault work**.
- Vault token TTLs, dynamic secret leases, PKI certificates, and data writes each have separate lifecycles; revoking or rolling back requires dedicated APIs or workflows.
- Always enforce test deadlines, verify retry/idempotency behavior, and keep tokens/secrets out of logs and responses.

## References

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault — ReactiveVaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [Spring Vault — ReactiveVaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Spring Vault — ReactiveVaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html)
- [Project Reactor — Testing with StepVerifier, TestPublisher and PublisherProbe](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — StepVerifier API](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
- [Project Reactor — PublisherProbe API](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html)
- [Project Reactor — Mono lifecycle hooks](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
- [HashiCorp Vault — Lease lifecycle](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Token lifecycle](https://developer.hashicorp.com/vault/docs/concepts/tokens)
