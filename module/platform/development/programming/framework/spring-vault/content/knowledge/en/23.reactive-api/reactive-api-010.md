# Handling Empty Results, Errors, and Timeouts in Reactor

## 1. Why Distinguish Empty, Errors, and Timeouts?

In **Spring Vault**, Java applications can call HashiCorp Vault reactively using `ReactiveVaultOperations` or `ReactiveVaultTemplate`. KV secret reads, Transit encryption calls, or PKI operations typically return a **Reactor `Mono<T>`**; listing operations can use `Flux<T>`. This model differs from synchronous calls in how outcomes are represented:

- **With value:** Publisher emits `onNext(value)` followed by `onComplete`.
- **Without value:** Publisher terminates with `onComplete` **without emitting** `onNext`.
- **With error:** Publisher emits `onError(error)` instead of completing successfully.
- **Client-enforced timeout:** the `timeout` operator emits an **error signal** if required signals do not arrive within the deadline.
- **Cancelled:** downstream may `cancel` the subscription; cancellation is not a data result and does not guarantee Vault rolled back the server-side operation.

The same block of code might handle all three initial signals with `switchIfEmpty`, `onErrorResume`, and `timeout`, yet **each operator carries a distinct meaning**. Mixing them up can cause an application to silently treat an unreadable secret as an "empty secret" or mask authorization failures with unsafe defaults.

This lesson belongs to the **Reactive API** chapter. The goal is to design clear result handling for Vault, protect tokens/secrets, control retries, and test adverse scenarios in Reactor.

### Signal Flow Diagram

```mermaid
flowchart TD
    A["ReactiveVaultOperations reads KV"] --> B{"Which signal does Publisher emit?"}
    B -->|onNext + onComplete| C["VaultResponse received"]
    B -->|onComplete without onNext| D["Mono.empty"]
    B -->|onError| E["Vault / network / TLS / permission error"]
    A -. "timeout if deadline exceeded" .-> F["TimeoutException"]
    D --> G["switchIfEmpty: mandatory missing error or safe default"]
    E --> H["onErrorMap / onErrorResume by error type"]
    F --> H
    C --> I["Validate data, types, and fields"]
    I -->|Invalid / missing field| G
    I -->|Valid| J["Pass data to business logic"]
```

This diagram does not claim every HTTP `404` becomes `Mono.empty()`. How an HTTP response maps to a Publisher depends on the method, backend, and Spring Vault version. **Verify the contract of the API you are using** rather than guessing from a raw status code alone.

## 2. Comparison of Key Operators

| Operator | Trigger condition | Effect | Common misuse |
| --- | --- | --- | --- |
| `switchIfEmpty(fallbackMono)` | Upstream completes without `onNext` | Switches to another Publisher | Assuming it handles `onError` |
| `defaultIfEmpty(value)` | Upstream is empty | Emits a default value | Supplying a default for a mandatory security secret |
| `onErrorResume(...)` | Upstream emits a matching `onError` | Switches to another Publisher | Swallowing all errors, including `403` and misconfiguration |
| `onErrorMap(...)` | Upstream emits `onError` | Transforms exception to preserve domain semantics | Dropping root cause or leaking secrets in messages |
| `doOnError(...)` | An error signal passes through | Side-effect observation, **no recovery** | Treating logging as error handling |
| `timeout(duration)` | No signal arrives in time | Emits `TimeoutException` and cancels upstream subscription | Assuming the server rolls back the request |
| `retryWhen(Retry...)` | Upstream fails with retryable error | Re-subscribes to source per policy | Infinite retries or repeating non-idempotent secret issuance |
| `onErrorComplete(...)` | Matching error occurs | Converts error into empty completion | Hiding sensitive data access failures |
| `Mono.defer(...)` | Every subscription | Builds a fresh Publisher at subscribe time | Unintentionally re-running login/token issuance per request |

**Rule:** `switchIfEmpty` handles **missing data**, `onErrorResume` handles **errors**, and `timeout` is a **client-side deadline decision**. Do not use one operator to perform another's responsibility.

## 3. What Does Spring Vault Return When Reading KV v2?

Suppose Vault has KV v2 enabled at mount `kv` and the app needs to read a secret at logical path `apps/order-service`. First, select the backend explicitly:

```java
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

ReactiveVaultKeyValueOperations kv =
        vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
```

`vault` in this example is a `ReactiveVaultOperations` bean. `kv.get("apps/order-service")` returns `Mono<VaultResponse>`. `KV_2` makes Spring Vault use the API path `kv/data/apps/order-service`; the caller does **not** prepend `data/` to the logical path.

With this API, a non-existent path may be represented by a Publisher that emits no value. However, do not silently assume every `404` maps that way across all integrations and versions. Also handle these cases explicitly:

| State | Observed signal/value | How to handle |
| --- | --- | --- |
| Secret exists with required fields | `onNext(VaultResponse)` with `getData()` containing keys | Validate types and use |
| Logical path does not exist | May be `Mono.empty()` per reactive read contract | `switchIfEmpty` if secret is mandatory |
| `VaultResponse` has `data == null` | Response arrived but lacks application data | Validate and treat as missing/malformed structure |
| Data map lacks key | Response present but mandatory field absent | Never pass `null` into `Mono.just` |
| Field has wrong type | Response present but breaks data contract | Emit a clear validation error |
| Token lacks policy | Typically an error signal from Vault (`403`) | Do not treat as `Mono.empty` |
| Network/TLS/Vault unavailable | Error signal | Observe, bound timeout, and retry selectively |

For the **raw API** `ReactiveVaultOperations.read("kv/data/apps/order-service")`, KV v2 data in the HTTP response may sit under `data.data`. By contrast, `ReactiveVaultKeyValueOperations` handles routing and KV version abstraction so callers use `VaultResponse.getData()` per the specialized operations contract.

Do not write code that turns every `404` into `Mono.empty()` without knowing why. A wrong path, unmounted engine, mismatched KV version, or genuinely absent secret are distinct causes even when they produce the same status code.

## 4. `switchIfEmpty`: Mandatory Secrets Must Fail Clearly

For example, `order-service` needs `webhookSigningKey` to verify webhooks. If Vault lacks that key, the application **must not** silently switch to a default key, skip signature checks, or use an empty string.

### 4.1. A Complete Service

```java
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.TimeoutException;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public final class WebhookSigningKeyReader {

    private static final String SECRET_PATH = "apps/order-service";
    private final ReactiveVaultKeyValueOperations kv;

    public WebhookSigningKeyReader(ReactiveVaultOperations vault) {
        this.kv = vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public Mono<String> requireSigningKey() {
        return kv.get(SECRET_PATH)
                .flatMap(this::extractValidKey)
                .switchIfEmpty(Mono.error(
                        () -> new MissingSecretException(
                                "Required webhook configuration is missing")))
                .timeout(Duration.ofSeconds(3))
                .onErrorMap(TimeoutException.class,
                        cause -> new VaultReadTimeoutException(
                                "Vault read exceeded its deadline", cause));
    }

    private Mono<String> extractValidKey(VaultResponse response) {
        Map<String, Object> values = response.getData();
        if (values == null) {
            return Mono.empty();
        }

        Object value = values.get("webhookSigningKey");
        if (!(value instanceof String key) || key.isBlank()) {
            return Mono.empty();
        }

        return Mono.just(key);
    }

    public static final class MissingSecretException
            extends IllegalStateException {
        public MissingSecretException(String message) {
            super(message);
        }
    }

    public static final class VaultReadTimeoutException
            extends RuntimeException {
        public VaultReadTimeoutException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

This is a Java 17+ example using `instanceof` pattern matching. The `opsForKeyValue(..., KV_2)` and `ReactiveVaultKeyValueOperations` contracts must match the Spring Vault version in your project.

**Why does this operator order make sense?**

1. `kv.get(...)` prepares the KV read from Vault.
2. `flatMap(...)` returns `Mono.empty()` if the response lacks a valid map/key; Reactor forbids emitting `null`.
3. `switchIfEmpty(Mono.error(...))` unifies both **missing path** and **missing field** into a mandatory security config failure without exposing secret values.
4. `timeout(3 seconds)` bounds the upstream chain's duration starting at subscription.
5. `onErrorMap(TimeoutException.class, ...)` preserves the cause in the exception for observability and error handling without turning a timeout into "missing secret".

The exceptions in this example contain no secret values, Vault tokens, SecretIDs, or full response bodies. Avoid exposing secret names/paths in public responses as well if they reveal infrastructure layout.

### 4.2. Do Not Collapse Invalid Data Into "Missing Secret" When Detailed Diagnostics Are Needed

The example above combines **missing key** and **invalid key type** into `MissingSecretException` for brevity. In production you may want to distinguish:

- `MissingSecretException`: path or key has not been configured.
- `InvalidSecretFormatException`: key exists, but its data type or format is invalid.
- `VaultUnavailableException`: request timed out, or network/server is unavailable.
- `VaultPermissionException`: identity logged in successfully, yet policy denies access.

Separating error types aids operations without exposing secret data. If a policy blocks reading, Vault normally emits `onError`; `switchIfEmpty` should never mask it.

## 5. `defaultIfEmpty`: Use Only When a Safe Default Exists

Not every value is mandatory. For instance, a feature flag `experimentalCheckout` might be defined as **disabled if undeclared**. That is a valid fallback when approved by product/security.

```java
public Mono<Boolean> experimentalCheckoutEnabled() {
    return kv.get("apps/order-service")
            .flatMap(response -> {
                Map<String, Object> data = response.getData();
                if (data == null) {
                    return Mono.empty();
                }

                Object value = data.get("experimentalCheckout");
                return value instanceof Boolean flag
                        ? Mono.just(flag)
                        : Mono.empty();
            })
            .defaultIfEmpty(false);
}
```

This method uses the same `kv` field as the service above, presented as an illustrative method. If the path/key is absent, it emits `false`. **However, if Vault returns `403`, `5xx`, or times out, `defaultIfEmpty(false)` does not recover from the error signal**; the caller receives the error. That distinction is critical and usually the safest behavior.

In an application requiring fail-open behavior for a non-sensitive feature, fallback when Vault is unavailable may be considered **separately**, accompanied by business sign-off, cache TTL, and telemetry. Never apply a blanket `onErrorReturn(false)` that swallows permission or configuration errors.

### Choosing Defaults by Security Impact

| Value | When missing | When Vault errors |
| --- | --- | --- |
| Webhook signing key | **Fail**; never skip signature verification | Fail safely |
| Payment system API token | **Fail** | Never use a dummy token or hardcoded fallback |
| Experimental feature flag | May default to `false` if contracted | Typically fail or use controlled last-known-good |
| Non-sensitive internal HTTP timeout | May use an approved default | May use default if architecture permits |
| Dynamic database credentials | Missing credentials is a dependency failure | Never fabricate temp user/password; re-acquire credentials |

## 6. `onErrorMap` and `onErrorResume`: Translating Errors or Recovering?

Use `onErrorMap` when you want to **keep the stream failing while changing the exception representation**. Use `onErrorResume` when you want to **replace an error with another Publisher**. With Spring Vault, these two behaviors are not interchangeable.

### 6.1. Translating Errors for the REST/API Layer

A WebFlux controller should never leak full Vault stack traces or messages containing auth paths to callers. An adapter layer can convert infrastructure failures into meaningful application errors:

```java
public Mono<String> fetchSigningKey() {
    return reader.requireSigningKey()
            .onErrorMap(
                    WebhookSigningKeyReader.MissingSecretException.class,
                    ex -> new ServiceConfigurationException(
                            "Signing service is not configured", ex));
}

public static final class ServiceConfigurationException
        extends RuntimeException {
    public ServiceConfigurationException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

This illustrative snippet sits inside a class holding a `reader` field of type `WebhookSigningKeyReader`. When mapping errors, retain `cause` for internal investigation, but never serialize the cause chain or sensitive Vault details into HTTP responses.

**Never map all errors to "404 secret missing"**: network timeouts, missing policies, sealed Vaults, and wrong key paths each require different remediation.

### 6.2. Fall Back Only in Genuinely Permitted Scenarios

For example, a non-sensitive UI setting could come from a cache when Vault times out:

```java
Mono<String> currentTheme =
        vaultThemeSource()
                .timeout(Duration.ofSeconds(2))
                .onErrorResume(
                        TimeoutException.class,
                        timeout -> lastKnownThemeFromCache());
```

`vaultThemeSource()` and `lastKnownThemeFromCache()` here are application-supplied Publishers, not Spring Vault methods. Cached fallbacks must have clear TTLs and refresh sources, especially if values affect security.

**Anti-patterns to avoid:**

```java
// WRONG: swallows every error, including permission denied and bad login proof.
return vault.read("kv/data/apps/order-service")
        .onErrorResume(ex -> Mono.empty());

// WRONG: turns every error into fake "success", hiding Vault status.
return vault.read("kv/data/apps/order-service")
        .onErrorComplete();
```

If `onErrorResume` returns `Mono.empty()`, downstream `switchIfEmpty` cannot tell "secret absent" from "Vault errored". Errors must be classified before deciding whether recovery is allowed.

## 7. Timeouts in Reactor: Client Bound, Not Vault TTL

`Mono.timeout(Duration)` sets a deadline for Publisher signals. If no expected signal arrives within that window, Reactor emits `TimeoutException` and cancels the upstream subscription. This timeout **does not mean** the server definitely did not process the request.

### 7.1. Different Timeout Layers

| Layer | Example | Scope |
| --- | --- | --- |
| TCP/TLS connection | Connect/handshake timeout | Establishing connection to Vault |
| HTTP response | Response/read timeout | Waiting for HTTP client reply |
| Reactor `Mono.timeout` | Application deadline | Bounds the pipeline upstream of the operator |
| Token TTL | Vault client token lifetime | Vault decides when the token expires |
| Secret lease TTL | Dynamic credential lifetime | Secrets engine / lease manager decides |
| End-user HTTP request deadline | API Gateway / controller deadline | Application's service-level response window |

Do not reuse the word "timeout" to set the same number at every layer. If the API Gateway allows 4 seconds, the Reactor pipeline may need a tighter deadline to leave time for error mapping. If the HTTP client timeout is 30 seconds while Reactor times out at 2 seconds, the subscription cancels at 2 seconds; how quickly the underlying HTTP exchange stops depends on the transport.

### 7.2. Timeouts Do Not Roll Back Vault Operations

For **KV reads**, retrying after a timeout may be reasonable because the request is read-only. However, for **secret writes, dynamic credential issuance, PKI requests, or resource-creating commands**, the server may have finished before the client timed out. Retrying risks creating duplicate records, credentials, or certificates.

With Transit encryption, a retried call may produce a different ciphertext even for identical plaintext (depending on algorithm/nonce). Applications must decide how to correlate attempts rather than assuming every Vault operation is idempotent.

### 7.3. Per-Attempt Timeouts and Overall Deadlines

```java
Mono<VaultResponse> read =
        kv.get("apps/order-service")
                .timeout(Duration.ofSeconds(2))
                .retryWhen(
                        Retry.backoff(2, Duration.ofMillis(200))
                                .filter(this::isRetryableReadError))
                .timeout(Duration.ofSeconds(5));
```

This illustrates a method in a class with field `kv` and helper `isRetryableReadError`. `Retry.backoff(2, ...)` allows **at most 2 retries after the initial attempt**; the inner `timeout(2s)` applies to each source subscription, while the trailing `timeout(5s)` caps the entire retry sequence.

**Do not blindly copy this snippet into every Vault operation.** Classify retryable errors, verify API state, and control subscriber counts. For pure KV reads, limited retries can help; for dynamic secret or PKI issuance, design a dedicated strategy.

## 8. Selective Retries and Backoff

### 8.1. Why Not Retry Everything?

A `403 permission denied` error usually means the Vault policy disallows the path. Re-logging in or repeating GET dozens of times will not grant extra permissions. A `404` may mean a mistyped logical path; retrying will not materialize a secret. `429`, connection errors, and certain `5xx` statuses may be transient, though you must avoid auth storms when many Pods fail simultaneously.

| Error category | Retry by default? | Reason |
| --- | --- | --- |
| Transient timeout/network error during **KV read** | Possibly, small bounded count | Reads are generally safe to retry |
| Recoverable HTTP `429`/`503` | Possibly, with backoff and rate limit | Wait for Vault or infrastructure recovery |
| Policy denial `403` | **No** | Fix the role/policy; waiting won't help |
| Invalid auth request / expired SecretID | **No** with the same proof | Needs re-bootstrap or identity fix |
| Non-existent KV logical path | **No** by default | Data won't appear from retrying |
| Invalid secret field type | **No** | Data/configuration error |
| PKI issuance / dynamic credential issuance | Never retry blindly | Can mint duplicate resources/leases |
| Transit encrypt | Consider contract and idempotency | Can generate different ciphertext |

### 8.2. Example Explicit Retry Predicate

If your WebClient layer **emits** Spring WebFlux exceptions, you can classify them as follows:

```java
import java.util.concurrent.TimeoutException;

import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

private static boolean isRetryableReadError(Throwable error) {
    if (error instanceof TimeoutException) {
        return true;
    }
    if (error instanceof WebClientRequestException) {
        return true;
    }
    if (error instanceof WebClientResponseException response) {
        int status = response.getStatusCode().value();
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }
    return false;
}
```

**Important note:** Spring Vault may translate HTTP errors into Vault-specific exceptions or wrap exceptions across layers; there is no guarantee every exception reaching your service is a `WebClientResponseException`. The predicate above is a **narrow illustrative example** and must be tuned via integration tests against real runtime exceptions; when an error is unrecognized, **not retrying** is a safer default than retrying everything.

For a network I/O `WebClientRequestException`, retrying will still fail if DNS/TLS/trust is misconfigured. Bound retries and investigate root causes if errors persist.

### 8.3. Proper Retry Configuration

```java
import java.time.Duration;

import reactor.util.retry.Retry;

Retry readRetry = Retry
        .backoff(2, Duration.ofMillis(250))
        .maxBackoff(Duration.ofSeconds(1))
        .jitter(0.5)
        .filter(MyVaultReadPolicy::isRetryableReadError)
        .onRetryExhaustedThrow((spec, signal) -> signal.failure());
```

`MyVaultReadPolicy::isRetryableReadError` is an application helper predicate. `maxBackoff`/`jitter` prevent multiple instances from retrying in lockstep, but do not replace rate limits or overall request deadlines.

If a request needs a Vault token and the token has expired, **`ReactiveSessionManager`** handles renewal/re-auth according to the configured auth method. Retrying `kv.get` endlessly does not mint new identity proof and can worsen Vault overload.

## 9. Operator Ordering Changes Outcomes

A Reactor pipeline reads left-to-right for data flow, while **operator ordering** dictates what gets timed out or retried.

| Composition | Consequence |
| --- | --- |
| `read().switchIfEmpty(error)` | Turns empty into a defined error |
| `read().onErrorResume(error -> empty()).switchIfEmpty(default)` | Masks errors as "missing data", often wrong |
| `read().timeout(2s).retryWhen(policy)` | Retries even when an attempt hits `TimeoutException`, if policy allows |
| `read().retryWhen(policy).timeout(5s)` | Overall deadline covers all retry attempts |
| `read().timeout(2s).retryWhen(policy).timeout(5s)` | Enforces both per-attempt deadline and total deadline |
| `read().map(transform).switchIfEmpty(error)` | Only handles empty Publisher; an exception thrown in `map` emits an error |
| `read().flatMap(validateOrEmpty).switchIfEmpty(error)` | Can fold missing fields into empty for unified handling |
| `read().cache()` | Reuses value/error/completion across subscribers; needs an explicit expiration policy |

### 9.1. Fallbacks Must Be Created at the Right Time

An expensive fallback (reading cache, files, or alternate config) should usually be constructed **lazily** when upstream is genuinely empty:

```java
return primarySource()
        .switchIfEmpty(Mono.defer(() -> backupSource()));
```

`primarySource()` and `backupSource()` are illustrative application methods. `Mono.defer` constructs the backup Publisher only upon subscription to that branch, which does not mean fallbacks are permitted in every situation. For mandatory secrets, any backup branch must be equally protected and trusted; avoid reading stale unrotated secret files.

### 9.2. Combining Multiple Monos

`Mono.zip(a, b)` requires each source to emit a value to form a tuple. If one source is `Mono.empty()`, the combined result can complete without emitting anything; subscription/short-circuiting of other sources may also be affected.

For two mandatory secrets, convert **each source** to a valued-or-errored Mono using `switchIfEmpty(Mono.error(...))` **before** `zip`. That keeps missing-configuration root causes visible:

```java
Mono<String> signingKey = requiredSigningKey();
Mono<String> region = requiredRegion();

return Mono.zip(signingKey, region)
        .map(tuple -> buildRuntimeSettings(
                tuple.getT1(), tuple.getT2()));
```

`requiredSigningKey`, `requiredRegion`, and `buildRuntimeSettings` are application-defined methods. If one source is optional, apply its contracted default **before zipping**, rather than observing an empty result and guessing which source was missing.

## 10. Do Not Block the Event-Loop During Error Recovery

`ReactiveVaultOperations` returns Publishers to compose with Reactor. Avoid calling:

```java
// Never do this in a WebFlux handler or on the Netty event-loop:
String value = reader.requireSigningKey().block();
```

`block()` waits synchronously, stalling the event-loop and raising latency. Likewise, an `onErrorResume` calling a blocking-only SDK will block the processing thread if invoked directly.

When a blocking adapter is unavoidable, isolate that work on a bounded scheduler:

```java
Mono<String> fromLegacyStore =
        Mono.fromCallable(() -> legacyStore.readNonSensitiveSetting())
                .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
```

This is a transitional workaround, **not turning the SDK non-blocking**. Bound concurrency, timeouts, thread pools, and shutdown times; prefer async/reactive SDKs where supported. In particular, never perform blocking Vault logins on every secret read; use lifecycle-managed session/token management.

Attaching `timeout` to a Publisher also cannot fix a blocking call that already ran **before the Publisher was created**. Put potentially blocking logic inside lazy/bounded wrappers rather than running it in constructors or controllers before returning `Mono`.

## 11. Observing Errors Without Leaking Secrets

### 11.1. Observing by Error Category

Recommended metrics to observe:

- Latency and timeout rate for KV/Transit/PKI operations.
- Counts of empty upstream completions and missing required keys.
- Vault auth errors, permission denials, HTTP `429`, `5xx`, and transport failures.
- Actual retry counts, retry success/failure rates, and total request duration.
- Session token renew/re-auth counts and post-TTL-expiration failures.
- Event-loop lag, scheduler queues, or adapter blocking thread usage if applicable.

Use only low-cardinality, safe labels such as `operation=kv-read`, `result=empty`, `result=timeout`, `result=denied`, and approved service names. Never use Vault tokens, SecretIDs, JWTs, secret keys, ciphertexts, PII-bearing paths, or KV values as metric labels.

### 11.2. doOnError vs. onErrorResume

```java
return reader.requireSigningKey()
        .doOnError(error -> {
            // Log only error categories via safe logger; NEVER log tokens
            // or raw HTTP/Vault response payloads.
            safeMetricRecorder.recordReadFailure(
                    classifyError(error));
        });
```

`safeMetricRecorder`/`classifyError` are application helpers. `doOnError` only triggers a side effect; **the Publisher still errors**, which is normally desired for mandatory secrets. To translate errors into HTTP responses, let the WebFlux controller/exception handler map them after classification, returning a neutral message while keeping diagnostic details in protected internal channels.

**Warning:** `Throwable` instances from HTTP/Vault layers may embed request URIs, headers, or sensitive details depending on implementation. Never log raw `error.toString()`, stack traces, or response bodies publicly. Stack traces should go only to access-restricted internal logs with redaction enabled.

## 12. Testing with StepVerifier

`reactor-test` provides `StepVerifier` to assert Publisher signals without calling `block()` just to inspect results. Business tests should use dummy secrets, never production credentials.

### 12.1. Testing Values, Empty, and Errors

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorVaultSignalTest {

    static final class SecretMissingException
            extends IllegalStateException {
        SecretMissingException() {
            super("Required Vault data is missing");
        }
    }

    static Mono<String> requireNonEmpty(Mono<String> input) {
        return input.switchIfEmpty(
                Mono.error(SecretMissingException::new));
    }

    @Test
    void emitsConfiguredValue() {
        StepVerifier.create(requireNonEmpty(Mono.just("demo-value")))
                .expectNext("demo-value")
                .verifyComplete();
    }

    @Test
    void missingSecretBecomesSpecificError() {
        StepVerifier.create(requireNonEmpty(Mono.empty()))
                .expectError(SecretMissingException.class)
                .verify();
    }

    @Test
    void upstreamErrorIsNotHiddenAsEmpty() {
        RuntimeException denied =
                new RuntimeException("permission denied");

        StepVerifier.create(
                        requireNonEmpty(Mono.error(denied)))
                .expectErrorMatches(error -> error == denied)
                .verify();
    }
}
```

The third test proves `switchIfEmpty` does not mask error signals. In integration tests, add a real Vault `403` case to distinguish policy denial from a non-existent logical path.

### 12.2. Testing Timeouts with Virtual Time

For a `Mono.never()` that never emits, use virtual time rather than waiting on a wall clock:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VaultTimeoutTest {

    @Test
    void timeoutIsAnErrorSignal() {
        StepVerifier.withVirtualTime(
                        () -> Mono.<String>never()
                                .timeout(Duration.ofSeconds(5)))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(5))
                .expectError(TimeoutException.class)
                .verify();
    }
}
```

`withVirtualTime` requires constructing the Publisher/timer **inside the lambda supplier** so the virtual scheduler applies. Do not pre-build a Publisher with a timer and pass that variable in; its timer would bind to a real scheduler.

### 12.3. Testing Bounded Retries

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class VaultRetryPolicyTest {

    @Test
    void retriesTransientFailureTwiceThenSucceeds() {
        AtomicInteger attempts = new AtomicInteger();

        Mono<String> source = Mono.defer(() -> {
            int call = attempts.incrementAndGet();
            if (call < 3) {
                return Mono.error(
                        new IllegalStateException("temporary failure"));
            }
            return Mono.just("demo-value");
        });

        Mono<String> result = source.retryWhen(
                Retry.fixedDelay(2, Duration.ofMillis(10))
                        .filter(error ->
                                error.getMessage().equals(
                                        "temporary failure")));

        StepVerifier.create(result)
                .expectNext("demo-value")
                .verifyComplete();
        org.junit.jupiter.api.Assertions.assertEquals(
                3, attempts.get());
    }
}
```

This test only exercises **Reactor's retry mechanism**, not suggesting you retry every `IllegalStateException` in production. A message-based predicate keeps the test easy to follow; production must classify based on reliable exception types and HTTP statuses as discussed earlier.

### 12.4. Integration Tests with a Real Vault

A strong integration suite requires a test Vault with KV v2, a workload auth role, and explicit policies:

1. Write a dummy secret at `kv/data/apps/order-service` and read it via `opsForKeyValue("kv", KV_2).get("apps/order-service")`. Confirm the Publisher emits one response with accurate fields.
2. Read a non-existent logical path; verify the empty/error contract of your **exact Spring Vault version**.
3. Remove a mandatory field while keeping the path; verify the service emits a validation error rather than returning `null`.
4. Change the policy so the token lacks read access; verify the error is not swallowed into `Mono.empty()` or a fallback.
5. Inject controlled slowness (proxy or fault injection); verify deadlines and cancellation, without assuming server operations rolled back.
6. Test `429`/`5xx`/network failures; compare actual runtime exceptions against your retry predicate.
7. Revoke the client token or let its TTL expire; distinguish session/auth errors from missing KV secrets.
8. Run concurrent subscribers; check for timeout/retry storms and confirm the session manager does not mint a new token per request.

Tests built on mock `ReactiveVaultOperations` are great for verifying pipelines, yet **do not prove** Vault auth/policies, KV v2 routes, or server-side behavior. For apps using PKI or dynamic database credentials, add tests for idempotency, lease TTLs, and handling requests that time out after Vault already issued resources.

## 13. Production Readiness Checklist

- Classify each Vault operation as **required**, **optional**, **read-only**, or **side-effecting**; never apply one fallback/retry policy to everything.
- Handle `Mono.empty()` via `switchIfEmpty`/`defaultIfEmpty` per contract; **mandatory secrets must fail closed**.
- Validate `VaultResponse.getData()`, field names, types, and formats; never pass `null` into `Mono.just`.
- Distinguish `onErrorMap`, `onErrorResume`, and `doOnError`; never use `onErrorComplete` to hide security failures.
- Place `timeout` appropriately for per-attempt and overall deadlines, coordinated with HTTP client/network timeouts.
- Retry only recoverable transient errors; cap attempts, add backoff/jitter, observe metrics, and avoid blindly retrying credential/PKI issuance.
- Verify your Spring Vault version's actual runtime exceptions before writing predicates matching `WebClientResponseException`.
- Keep login/renew/re-auth inside `ReactiveSessionManager` and infrastructure layers; never re-login per KV read.
- Never call `block()` on the event-loop and never run blocking SDKs inside `onErrorResume` or data-mapping callbacks.
- Enforce least-privilege Vault policies for KV, Transit, and PKI; never convert a permission `403` into an empty secret.
- Keep Vault tokens, SecretIDs, JWTs, ciphertexts, and KV values out of logs, metrics, and traces.
- Use `StepVerifier` and integration tests covering non-empty, empty, errors, timeouts, retries, token expiration, concurrent subscribers, and Vault outages.

**Takeaway:** In Reactor, **`Mono.empty()` is completion without a value**, whereas **`Mono.error()` is failure**. `switchIfEmpty` does not catch errors; `onErrorResume` is not a default for mandatory secrets; `timeout` enforces a client deadline rather than guaranteeing Vault cancelled server-side work. Classifying each signal cleanly and applying retries/fallbacks only by business contract keeps reactive Spring Vault applications secure, diagnosable, and resilient.

## References

- Spring Vault — ReactiveVaultOperations API: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html
- Spring Vault — ReactiveVaultKeyValueOperations API: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html
- Project Reactor — Error handling: https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html
- Project Reactor — Testing, StepVerifier, and virtual time: https://projectreactor.io/docs/core/release/reference/testing.html
