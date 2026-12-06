# Testing Reactor with StepVerifier in Spring Vault

## 1. Why StepVerifier Is Needed When Testing Reactive Spring Vault

In the **SPRING_VAULT** module, Java applications can read KV secrets, manage tokens and leases, encrypt with Transit, or request PKI certificates from HashiCorp Vault. With reactive programming, instead of immediately receiving a synchronous object from `VaultTemplate`, applications typically work with `ReactiveVaultTemplate` or the `ReactiveVaultOperations` interface and Reactor publishers such as `Mono<T>` and `Flux<T>`.

A method returning `Mono<VaultResponse>` does not mean the request completed at method invocation time. A publisher describes a processing pipeline; emitting data or errors happens only upon **subscription**. Therefore, a unit test that merely asserts `mono != null` or invokes the method and returns misses the most critical behavior.

**StepVerifier** (from `reactor-test`) creates a subscription and verifies **Reactor signals** in sequence: `onSubscribe`, `onNext`, `onError`, and `onComplete`. It also supports virtual time, cancellation, and request/backpressure verification when applicable.

After this lesson, you will be able to:

1. Test success, empty, and error `Mono` flows in Spring Vault services.
2. Verify KV v2 response structural mapping, including invalid data.
3. Verify retry/backoff and timeout logic using **virtual time** without real sleeping.
4. Test cancellation, laziness, and distinguish `Mono` from `Flux`.
5. Know which parts suit Mockito/unit tests and which require a real Vault or Testcontainers to test auth, ACLs, and leases.

## 2. Reviewing Reactor Signals Before Writing Tests

| Publisher | Valid Signal Sequence | Common StepVerifier Checks |
| --- | --- | --- |
| `Mono<T>` with value | `onNext(value) → onComplete` | `expectNext(value).verifyComplete()` |
| Empty `Mono<T>` | `onComplete`, no `onNext` | `verifyComplete()` |
| Error `Mono<T>` | `onError(exception)`, no subsequent `onComplete` | `expectError(...).verify()` |
| `Flux<T>` | 0..N `onNext` signals, then complete **or** error | `expectNextCount(n)`, `thenRequest(n)` when testing demand |
| Cancelled publisher | Subscription terminated by subscriber | `thenCancel().verify()` |

**A stream cannot terminate with both `onComplete` and `onError`.** Once an error is emitted, downstream operators in the pipeline normally do not run unless an error-handling or fallback operator like `onErrorResume` is present.

```mermaid
flowchart TD
    A[StepVerifier.subscribe] --> B[Reactor Publisher]
    B --> C{Outcome}
    C -->|Has value| D[onNext]
    D --> E[onComplete]
    C -->|Empty| E
    C -->|Error| F[onError]
    C -->|Cancelled| G[cancel]
    E --> H[Verification succeeds]
    F --> H
    G --> H
```

In reactive Spring Vault, distinguish **no data** from **error**. A `Mono.empty()` response may indicate data was not found, whereas HTTP 403 from an invalid token or missing ACL must never be turned into an empty secret causing the application to proceed with an unsafe default.

## 3. Dependencies and Test Layout

With Maven, the project needs Reactor Test plus JUnit/Mockito if using mocks:

```xml
<dependencies>
    <!-- Reactor StepVerifier; version managed by Spring/Reactor BOM -->
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

With Gradle:

```groovy
dependencies {
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

This is an **illustrative dependency snippet**, not a replacement for your existing build file. The project also needs Spring Vault and the matching reactive dependencies in application dependencies. Use the Spring Boot BOM or dependency management to keep Reactor, Spring Vault, and Spring Framework versions compatible rather than picking an arbitrary latest version.

An effective test layering strategy:

| Test Type | Real Components | Mocked/Simulated Components | What Is Verified |
| --- | --- | --- | --- |
| Unit test | Service with Reactor pipeline | `ReactiveVaultOperations` or adapter | Data mapping, empty/error signals, retry logic |
| Contract/component test | HTTP client, serializer, and adapter | Simulated HTTP server per Vault contract | Method/path/JSON/status codes and HTTP errors |
| Integration test | Reactive Spring Vault and test Vault | Test-data secrets/roles | Auth, ACLs, KV v2, Transit/PKI, real tokens/leases and events |

StepVerifier **does not replace** integration tests: mocking `Mono.just(...)` only shows the pipeline handles simulated signals properly. It does not prove the Vault API returns that schema, that the role has the right policy, or that tokens renew successfully.

## 4. Sample Service: Reading a Feature Flag in KV v2

Suppose KV v2 is mounted at `kv/` and the application reads secret `orders/config` with JSON payload:

```json
{
  "enabled": true
}
```

In the low-level KV v2 API, the logical read path is `kv/data/orders/config`. Vault responses wrap actual data at `response.data.data` and version metadata at `response.data.metadata`.

We build a Java 17+ service using `ReactiveVaultOperations`, enforcing strict schema validation and **never defaulting to `false` on error**:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

@Service
public class FeatureFlagReader {

    static final String PATH = "kv/data/orders/config";

    private final ReactiveVaultOperations vault;

    public FeatureFlagReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<Boolean> enabled() {
        return vault.read(PATH)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Required orders configuration is missing")))
                .map(this::extractEnabled);
    }

    private Boolean extractEnabled(VaultResponse response) {
        Map<String, Object> envelope = response.getData();
        if (envelope == null) {
            throw new IllegalStateException("Missing KV response data");
        }

        Object rawSecret = envelope.get("data");
        if (!(rawSecret instanceof Map<?, ?> secret)) {
            throw new IllegalStateException("Unexpected KV v2 schema");
        }

        Object enabled = secret.get("enabled");
        if (!(enabled instanceof Boolean value)) {
            throw new IllegalStateException("Expected boolean enabled");
        }
        return value;
    }
}
```

**Example assumption:** JSON responses have already been mapped to `VaultResponse` by Spring Vault. No real secrets appear in the example. In typical applications, Spring Vault's specialized KV API can handle KV v2 versions/paths; the general API is used here so data types flowing through `Mono` stay visible.

Because `map(this::extractEnabled)` executes when a data signal arrives, an exception thrown inside `extractEnabled` propagates downstream as **`onError`**. That allows verifying invalid-schema handling with StepVerifier as well.

## 5. First Unit Test: Expecting onNext Then onComplete

Test using JUnit Jupiter and Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class FeatureFlagReaderTest {

    private ReactiveVaultOperations vault;
    private FeatureFlagReader reader;

    @BeforeEach
    void setUp() {
        vault = mock(ReactiveVaultOperations.class);
        reader = new FeatureFlagReader(vault);
    }

    private static VaultResponse kvResponse(Object enabled) {
        VaultResponse response = new VaultResponse();
        response.setData(Map.of(
                "data", Map.of("enabled", enabled),
                "metadata", Map.of("version", 1)
        ));
        return response;
    }

    @Test
    void emitsBooleanThenCompletes() {
        when(vault.read(FeatureFlagReader.PATH))
                .thenReturn(Mono.just(kvResponse(true)));

        StepVerifier.create(reader.enabled())
                .expectNext(true)
                .verifyComplete();
    }

    @Test
    void canAssertNextValue() {
        when(vault.read(FeatureFlagReader.PATH))
                .thenReturn(Mono.just(kvResponse(false)));

        StepVerifier.create(reader.enabled())
                .assertNext(value -> assertEquals(false, value))
                .verifyComplete();
    }
}
```

`expectNext(true)` makes two assertions: the stream emits the exact value `true` at that step and then completes successfully. If the service emits `false`, emits nothing, emits extra items, or errors out, StepVerifier fails the test.

`verifyComplete()` **does more than compare a Java value**: it subscribes, executes the pipeline, and awaits the completion signal. That is the core difference compared to a test asserting only that the publisher is non-null.

## 6. Testing Empty, Invalid Schema, and onError

### 6.1. Empty responses must be handled intentionally

The service defined missing required config as an error. Therefore `Mono.empty()` must produce `onError`:

```java
@Test
void emptyVaultResultFailsClosed() {
    when(vault.read(FeatureFlagReader.PATH))
            .thenReturn(Mono.empty());

    StepVerifier.create(reader.enabled())
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("configuration is missing"))
            .verify();
}
```

Do not use `expectNext(null)`: Reactor forbids `onNext(null)` signals. A `Mono` with no value **completes empty** rather than emitting `null`. When an API legitimately permits absent responses, you can verify directly with `StepVerifier.create(Mono.empty()).verifyComplete()`, while the business service decides whether absence is acceptable.

### 6.2. Invalid KV v2 schema

```java
@Test
void unexpectedTypeProducesError() {
    when(vault.read(FeatureFlagReader.PATH))
            .thenReturn(Mono.just(kvResponse("true")));

    StepVerifier.create(reader.enabled())
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("Expected boolean"))
            .verify();
}
```

In the example above, the string `"true"` is not JSON boolean `true`. This test catches mapping bugs when code performs unsafe type coercion or unchecked fallbacks.

### 6.3. Vault errors must flow through the stream

```java
@Test
void propagatesVaultFailure() {
    when(vault.read(FeatureFlagReader.PATH))
            .thenReturn(Mono.error(
                    new IllegalStateException("Simulated Vault failure")));

    StepVerifier.create(reader.enabled())
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("Simulated Vault failure"))
            .verify();
}
```

This is a simulated error to test the pipeline, **not necessarily how Spring Vault represents HTTP 403**. In integration tests, use HTTP errors/exceptions matching the active library version to verify how authn, ACL denials, timeouts, and 5xx errors are classified.

| Scenario | Mocked Publisher | Expectation |
| --- | --- | --- |
| KV returns valid data | `Mono.just(kvResponse(true))` | `expectNext(true).verifyComplete()` |
| Endpoint has no data | `Mono.empty()` | Service converts to missing-config error |
| Schema wrong type | `Mono.just(kvResponse("true"))` | `expectErrorMatches(...)` |
| Vault denies or system error | `Mono.error(cause)` | Error preserved/classified safely |

## 7. Subscription, Laziness, and Invocation Count Testing

A Reactor publisher is normally **cold**: it performs no internal work until subscribed. This matters greatly for Vault, because a request reading dynamic credentials can allocate a new lease, while a Transit/PKI POST can create resources.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void startsWorkOnlyOnSubscription() {
    AtomicInteger subscriptions = new AtomicInteger();

    when(vault.read(FeatureFlagReader.PATH))
            .thenReturn(Mono.defer(() -> {
                subscriptions.incrementAndGet();
                return Mono.just(kvResponse(true));
            }));

    Mono<Boolean> pipeline = reader.enabled();
    assertEquals(0, subscriptions.get());

    StepVerifier.create(pipeline)
            .expectNext(true)
            .verifyComplete();
    assertEquals(1, subscriptions.get());
}
```

The example uses `Mono.defer` to simulate work **triggered when subscription occurs**. Calling `vault.read(PATH)` in Java to **construct the publisher** can still happen during pipeline assembly; the test measures work inside `defer`, rather than claiming the mock's `read` method itself was only invoked at subscription time.

Never call `subscribe()` inside a service and return another `Mono`: it becomes hard to control errors, cancellation, context, and lifecycle. Always **return the publisher** to the caller and let the outer boundary manage subscription.

## 8. Testing Retries with StepVerifier.withVirtualTime

When Vault encounters transient errors (connection loss, 429, or 5xx), a pipeline may use Reactor `retryWhen(Retry.backoff(...))`. Testing with `Thread.sleep` is both slow and flaky.

**Virtual time** replaces the scheduler with a virtual-time scheduler during verification. The example below simulates two transient failures followed by a third attempt succeeding, without calling a real Vault:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void retriesTransientFailureWithVirtualTime() {
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                int attempt = attempts.incrementAndGet();
                if (attempt < 3) {
                    return Mono.<String>error(
                            new TimeoutException("Simulated temporary failure"));
                }
                return Mono.just("ok");
            }).retryWhen(Retry.backoff(2, Duration.ofSeconds(2))
                    .jitter(0.0))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(6))
    .expectNext("ok")
    .verifyComplete();

    assertEquals(3, attempts.get());
}
```

`Retry.backoff(2, 2 seconds)` permits up to two **retries after the initial attempt**. With jitter disabled for testing, the illustrative wait schedule is 2 seconds then 4 seconds, totaling 6 **virtual** seconds. Exact timings depend on retry configuration and schedulers; when changing backoff settings, update test expectations.

Notes:

- Pass a **supplier** into `withVirtualTime(() -> ...)` so the publisher and time-based operators are created **after the virtual scheduler is installed**. Constructing a timed pipeline outside the supplier can cause the test to wait in real time.
- Use `jitter(0.0)` in timing tests for deterministic outcomes. In production, jitter reduces the risk of multiple pods retrying in lockstep.
- If a test hangs or unexpectedly runs in real time, check whether an operator specifies a scheduler outside Reactor virtual time.
- Do not treat the `TimeoutException` retry example as a blanket policy for every Vault endpoint. Retry decisions must consider error codes, idempotency, and business semantics.

### 8.1. Do not retry ACL denials or permanent login errors

HTTP 403 from Vault has two possible causes: an unaccepted token or a missing ACL permission. **Never retry infinitely** and never apply `retryWhen(Retry.backoff(...))` to every `Throwable` in the pipeline:

- Token expired: the session manager can re-authenticate as the workload when validly configured and bounded.
- Valid token lacking `read/update/list`: check policies and logical paths; retrying will not fix ACLs.
- Login with invalid JWT/SecretID: re-sending stale credentials rarely resolves the failure.
- Requests creating credentials/datakeys/certificates: retrying after a timeout can allocate extra resources or leases.

If building a retry predicate, allow only **errors explicitly classified as transient**; always cap attempts, timeouts, and backoff. Tests should prove 403 errors are not retried, without assuming inspecting an exception message alone distinguishes authn from authz.

### 8.2. Timeouts with virtual time

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void timeoutBecomesOnError() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                    .timeout(Duration.ofSeconds(3)))
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(3))
            .expectError(TimeoutException.class)
            .verify();
}
```

This tests the Reactor operator, **not Vault TCP connection or HTTP timeouts**. For real connections, you must still configure HTTP client connect/read timeouts and verify network errors appropriately in integration tests.

## 9. Cancellation, Backpressure, and Resources

### 9.1. Publisher cancellation

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void verifiesCancellationSignal() {
    AtomicBoolean cancelled = new AtomicBoolean();
    Mono<String> pending = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(pending)
            .expectSubscription()
            .thenCancel()
            .verify();

    assertTrue(cancelled.get());
}
```

This example proves the **cancel** signal propagates through the simulated publisher. With a real Vault, client cancellation does not automatically mean the request was aborted on the server or that leases/resources were revoked. If a dynamic credential issuance call was processed by Vault before cancellation, the credential may already exist; an independent lease/cleanup strategy is needed.

### 9.2. Backpressure on Flux

Single ReactiveVault operations normally use `Mono` and emit at most one value. For application pipelines using `Flux`, StepVerifier can verify demand:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void respectsRequestedDemand() {
    StepVerifier.create(Flux.just("kv", "transit"), 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext("kv")
            .thenRequest(1)
            .expectNext("transit")
            .verifyComplete();
}
```

This test verifies Reactor's request mechanism on `Flux.just`; **it does not prove Vault natively supports streaming or server-side backpressure**. If using `Flux.flatMap` to call multiple Vault paths concurrently, bound concurrency, manage leases/side effects, and avoid overloading Vault.

## 10. Decoupling Retry Logic from APIs for Safe Testing

In production, a service calling Vault typically classifies HTTP errors before retrying. A testable design is:

1. Let the Spring Vault adapter return `Mono<T>` without masking original exceptions prior to classification.
2. Map exceptions into meaningful internal failure kinds (e.g., `TEMPORARY_UNAVAILABLE`, `ACL_DENIED`, or `TOKEN_EXPIRED`) using reliable endpoint/status information.
3. Apply retries **only** to `TEMPORARY_UNAVAILABLE`, with a retry budget and concurrency cap.
4. Use StepVerifier to assert subscription counts and final behavior.
5. Use integration tests against a real Vault to verify HTTP-response-to-failure-kind mapping.

Illustrative predicate using **application** exceptions rather than parsing raw Vault message strings:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

enum VaultFailureKind {
    TEMPORARY_UNAVAILABLE,
    ACL_DENIED,
    AUTHENTICATION_REJECTED
}

final class VaultCallFailure extends RuntimeException {
    private final VaultFailureKind kind;

    VaultCallFailure(VaultFailureKind kind, String message) {
        super(message);
        this.kind = kind;
    }

    VaultFailureKind kind() {
        return kind;
    }
}

class VaultRetryPolicy {
    static <T> Mono<T> retryTemporary(Mono<T> source) {
        return source.retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .filter(error ->
                                error instanceof VaultCallFailure failure
                                && failure.kind()
                                        == VaultFailureKind.TEMPORARY_UNAVAILABLE));
    }
}
```

In practice, classify based on the exceptions/statuses emitted by your Spring Vault/Spring WebClient version. Never match on raw `exception.getMessage()` or log raw requests/responses as they may contain sensitive paths and data.

### 10.1. Test proving ACL denial is never retried

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void doesNotRetryAclDenial() {
    AtomicInteger attempts = new AtomicInteger();
    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(new VaultCallFailure(
                VaultFailureKind.ACL_DENIED, "Access denied"));
    });

    StepVerifier.create(VaultRetryPolicy.retryTemporary(source))
            .expectErrorMatches(error ->
                    error instanceof VaultCallFailure failure
                    && failure.kind() == VaultFailureKind.ACL_DENIED)
            .verify();

    assertEquals(1, attempts.get());
}
```

The test passes when only one subscription occurred and the stream preserves the ACL error. This is a key security property: **missing policies cannot be solved by retrying or self-escalating permissions**.

## 11. Security in StepVerifier and Test Fixtures

Even in tests, Vault responses and assertion messages can appear in CI/CD reports. With real secrets, StepVerifier failures can print actual `onNext` values when expectations mismatch.

Safe practices:

- Unit tests use **harmless fake secrets**, never production tokens or passwords.
- Never write `assertNext(value -> System.out.println(value))` on a `VaultResponse` carrying real data.
- Never include Vault tokens, Kubernetes JWTs, AppRole SecretIDs, PKI private keys, or Transit data key plaintexts in test reports.
- When verifying 403 errors, assert only normalized error types/categories/statuses; do not snapshot full HTTP responses containing sensitive metadata.
- For dynamic secrets, track the **lease lifecycle** in integration tests and revoke/clean up test-created resources.
- CI runs Vault tests with dedicated, short-TTL tokens on isolated networks; never commit tokens to Git or print them to build logs.

### 11.1. Never confuse ACL errors with token errors

Integration tests should create **two distinct scenarios**:

| Scenario | Reactor Expectation | What Is Being Tested |
| --- | --- | --- |
| Valid token lacking KV v2 `read` | `Mono` terminates with `onError` | Vault ACL rejects the exact path |
| Kubernetes/AppRole login with bad credentials | `Mono` errors during token acquisition | Authentication fails |
| Token expired/revoked | `Mono` errors or session refreshes per config | Token lifecycle/re-authentication |
| Vault temporarily returns 5xx or times out | Pipeline may perform bounded retries | Resilience and backoff |

StepVerifier only observes signals; accurate classification requires knowing the **endpoint/phase** and adapter logic. Never assume `ACL_DENIED` solely from seeing a generic `403`.

## 12. Integration Testing with a Test Vault/Testcontainers

To verify real behavior, run HashiCorp Vault in an **isolated** dev environment via Testcontainers or a test Vault server. Keep tests independent of production and clean up configuration afterward.

A practical workflow:

1. Start test Vault with a **pinned image version** and a dedicated test token (container-only).
2. Enable KV v2 at `kv/` and create secret `orders/config` with boolean field `enabled`. Grant a read-only policy on `kv/data/orders/*` to the client token.
3. Build `ReactiveVaultTemplate` or `ReactiveVaultOperations` pointing to the container's published endpoint/port with appropriate auth and HTTP client; configure SSL/namespace if the environment uses them.
4. Use StepVerifier to invoke `FeatureFlagReader.enabled()` with a valid token, expecting `true` and completion.
5. Use a token lacking `read` on that path, asserting an error signal without falling into `Mono.empty()` or default values.
6. Test deleted secrets, malformed bodies/schemas, expired or revoked tokens; verify signals and error classification.
7. For other engines, create test roles for Transit/PKI/Database and verify both signals and real side effects; revoke leases/clean up resources during teardown.
8. Stop the Vault container / drop connections in dedicated resilience tests to verify timeouts and retry caps.

No `Thread.sleep` is needed for operator tests thanks to `withVirtualTime`, whereas **integration tests for networking, TTLs, and real leases** may have to wait on real system events or use proper synchronization mechanisms. StepVerifier's virtual time **does not make the clock inside the Vault server run faster**.

### 12.1. Testing matrix by Spring Vault feature

| Feature | Unit Test with StepVerifier | Additional Integration Test Needed |
| --- | --- | --- |
| KV v2 | Values, empty, bad mapping, `onError` | Mount path, version, ACLs, real responses |
| Workload auth/tokens | Session errors propagated, bounded fallback/retry | Kubernetes/AppRole login, token TTLs, renew/revoke |
| Dynamic database credentials | Returned data parsed, error handling | Lease issued, TTL/renew, credential cleanup |
| Transit | Ciphertext/response mapping and errors | Key/role existence, encrypt/decrypt permissions, rotation |
| PKI | Parse certificates/serial/expiry and errors | CSR, chain/role policy, X.509 dates, revocation |
| System API | Generic responses, missing data, 403 | `sudo` permission when required, ACL paths, real mounts/auth |
| Resilience | Retries, virtual time, timeout/cancel | Rate limits, network failures, and server side effects |

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Test only asserts `assertNotNull(mono)` | Never subscribes; checks zero signals | Use StepVerifier to verify the stream |
| Expecting `Mono.empty()` to emit `null` | Test violates Reactor contract | Use `verifyComplete()` on empty publishers |
| Missing terminal assertion | Test may skip verifying completion/error | End with `verifyComplete()` or `expectError(...).verify()` |
| Using `Thread.sleep` for retries | Slow and flaky tests | `StepVerifier.withVirtualTime(...)`, build publisher inside supplier |
| Retrying every exception | 403 gets retried; allocates extra leases/keys | Classify errors and bound retries |
| Calling `block()` inside reactive pipelines | Blocks threads, loses non-blocking benefits | Subscribe only at boundaries; keep Reactor operators |
| Using mocks alone to "test ACLs" | Does not test real Vault | Add integration tests with test policies/tokens |
| Using real secrets in `expectNext(...)` | Leaks data in CI when tests fail | Use synthetic data; assert safe properties |
| Assuming cancel revokes leases | Resources on Vault may still exist | Manage lease/revocation via backend procedures |
| Forgetting to cap `Flux.flatMap` | Fires too many concurrent requests | Bound concurrency and monitor latency/429s |

## 14. Self-Check Exercises

**Exercise 1 — Empty publisher:** A repository returns `Mono.empty()` when a KV secret does not exist. Requirement: the application must not continue with default configuration. Which operator and StepVerifier assertion should you use?

**Hint:** `switchIfEmpty(Mono.error(...))` in the service, then `expectErrorMatches(...).verify()`.

**Exercise 2 — Retries:** Vault returns transient errors twice and succeeds on the third attempt. You want to test a 2-second then 4-second backoff without real sleeping.

**Hint:** Create the publisher inside `withVirtualTime`'s supplier, use `Mono.defer` to count subscriptions with `Retry.backoff(2, Duration.ofSeconds(2)).jitter(0.0)`, then `thenAwait(Duration.ofSeconds(6))` and `expectNext(...).verifyComplete()`.

**Exercise 3 — ACL denial:** A valid token lacks `read` permission at `kv/data/orders/config`. Can StepVerifier prove the real Vault ACL rejects it using only a mocked `Mono.error(...)`?

**Answer:** No. Mocks only prove how the pipeline reacts to a simulated error. To verify Vault ACL enforcement, you need integration tests with a real Vault token, policy, and endpoint.

**Exercise 4 — Cancellation:** A GET issuing dynamic database credentials reached Vault, and then the subscriber cancels. Can you be sure the newly created account was revoked?

**Answer:** No. Cancel is a Reactor client signal, not a lease revocation command. You must inspect and clean up leases/credentials via Vault APIs and backend mechanisms.

## 15. Conclusion

**StepVerifier tests what a publisher emits, not just the return value from assembling the publisher.** In reactive Spring Vault, thoroughly verify `onNext`, `onComplete`, `onError`, empty, retries, timeouts, and cancellation. Use virtual time for time-based operators and mock adapters in unit tests, while real auth/ACLs/tokens/leases/Transit/PKI must be tested against an isolated test Vault.

Good test design not only keeps applications stable; it enforces **fail-closed** behavior, avoids pointless retries on permission errors, prevents secret leaks in CI, and prevents tests from leaving unmanaged Vault resources behind.

### References

- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Reactor Test — StepVerifier API](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
- [Spring Vault — Reactive VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [HashiCorp Vault — HTTP API](https://developer.hashicorp.com/vault/api-docs)
