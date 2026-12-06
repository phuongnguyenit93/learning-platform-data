# Reading, Writing, Deleting, and Mapping Data in a Reactive Chain

## 1. Problem Statement and Objectives

A payment service built with **Spring WebFlux** needs to read partner endpoints and credentials from **HashiCorp Vault**, update secrets when permitted, delete old versions when no longer needed, and return asynchronous processing results without blocking the event-loop. In **Spring Vault**, the API for this is `ReactiveVaultOperations`, typically implemented by `ReactiveVaultTemplate`.

Unlike synchronous `VaultTemplate`, reactive methods return `Mono<T>` or `Flux<T>`. Developers do not receive data immediately on the line calling `read()`; they construct **a chain of work** that can be composed, error-handled, time-bounded, and executed when subscribed to.

This lesson **"Reading, Writing, Deleting, and Mapping Data in a Reactive Chain"** belongs to the **Reactive API** chapter of the **SPRING_VAULT** module. It builds on Java applications accessing Vault using workload identities and Vault ACL policies, working with KV secrets, and helps you construct pipelines suitable for Transit/PKI operations when expanding later.

After this lesson, you will be able to:

- Distinguish `ReactiveVaultOperations`, `ReactiveVaultKeyValueOperations`, and `ReactiveVaultVersionedKeyValueOperations`.
- Read, write, and delete KV v1/KV v2 using the appropriate paths and methods.
- Map `VaultResponseSupport<T>` or `Versioned<T>` to Java DTOs/records while preserving metadata semantics.
- Write `map`, `flatMap`, `then`, `zip`, `switchIfEmpty`, and `onErrorResume` chains correctly in Reactor.
- Distinguish `Mono.empty()` (no result), `Mono<Void>` (completion), and `Mono.error(...)` (failure).
- Avoid `block()`, arbitrary `subscribe()`, overwriting retries, and leaking tokens/secrets into logs.
- Write unit tests with Reactor `StepVerifier` and integration tests against a real Vault/KV v2.

## 2. Overview of Reactive Interfaces and Types

| API | Purpose | Typical return type |
| --- | --- | --- |
| `ReactiveVaultOperations.read(path)` | Read an HTTP Vault API by path | `Mono<VaultResponse>` |
| `ReactiveVaultOperations.read(path, DTO.class)` | Read and map the response's `data` field | `Mono<VaultResponseSupport<DTO>>` |
| `ReactiveVaultOperations.write(path, body)` | Write a Vault API request | `Mono<VaultResponse>` |
| `ReactiveVaultOperations.delete(path)` | Delete by API path | `Mono<Void>` |
| `ReactiveVaultOperations.list(path)` | List keys at a path supporting LIST | `Flux<String>` |
| `opsForKeyValue("secret", KV_2).get(path, DTO.class)` | Read KV v2 data by **logical path** | `Mono<VaultResponseSupport<DTO>>` |
| `opsForKeyValue("secret", KV_2).put(path, data)` | Write full KV data | `Mono<Void>` |
| `opsForKeyValue("secret", KV_2).delete(path)` | Delete logical key per backend semantics | `Mono<Void>` |
| `opsForVersionedKeyValue("secret").get(path, DTO.class)` | Read KV v2 data and version | `Mono<Versioned<DTO>>` |
| `opsForVersionedKeyValue("secret").put(path, data)` | Write KV v2 and receive version metadata | `Mono<Versioned.Metadata>` |

`ReactiveVaultTemplate` is **thread-safe once configured**, so register it as a shared Spring bean and inject via the **`ReactiveVaultOperations` interface** rather than creating a new template per request.

### Data Flow from a Reactor Perspective

```mermaid
flowchart LR
    A["HTTP/WebFlux subscriber"] --> B["Mono.defer or Mono from Vault API"]
    B --> C["ReactiveSessionManager supplies Vault token"]
    C --> D["ReactiveVaultClient / WebClient"]
    D --> E["HashiCorp Vault"]
    E --> F["VaultResponseSupport / Versioned"]
    F --> G["map / flatMap into DTO"]
    G --> H["Business result / HTTP response"]
```

**Note:** backpressure in Reactive Streams lets the receiver regulate a `Flux` stream; it **does not turn a Vault write into a transaction**, nor does it make Vault automatically roll back work already executed on the server after client cancellation. For `Mono`, each subscription emits at most one `onNext` before completing or erroring.

## 3. Configuring Reactive Vault Infrastructure

Spring Vault uses `ReactiveVaultClient`, `VaultTokenSupplier`, and `ReactiveSessionManager` to send authenticated requests via a non-blocking HTTP client. **`AbstractReactiveVaultConfiguration`** supplies this infrastructure from `VaultEndpoint` and `ClientAuthentication`.

Minimal example (Spring Vault 4.1.x, Java 17+, Spring WebFlux on classpath):

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractReactiveVaultConfiguration;

@Configuration
public class ReactiveVaultConfiguration
        extends AbstractReactiveVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // Illustrates a token injected from a protected environment.
        // In production, prefer Kubernetes/IAM/JWT workload auth.
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing Vault credential");
        }
        return new TokenAuthentication(token);
    }
}
```

Once configured, the `ReactiveVaultTemplate` bean can be injected as `ReactiveVaultOperations`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;

@Service
public final class VaultHealthReader {

    private final ReactiveVaultOperations vault;

    public VaultHealthReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }
}
```

This is a *configuration skeleton*; the code is illustrative and not compiled/tested as standalone. When using **Spring Cloud Vault auto-configuration**, avoid defining competing `ReactiveVaultTemplate`/token supplier beans; choose the configuration approach matching your Spring Boot/Spring Cloud version. SSL configuration must trust a valid CA and verify hostnames; **never disable TLS verification**.

**Session distinction:** `ReactiveSessionManager` manages tokens used in reactive requests; it differs from the blocking template's `SessionManager`. A request needing a token may trigger reactive login/renewal depending on the auth method. Never manually `block()` to fetch a token beforehand and pass it into every request.

### Required Dependencies

In a Spring Boot/WebFlux project, you typically include:

```xml
<!-- Spring Boot/Spring Cloud/Spring Vault BOMs must be compatible. -->
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

This dependency snippet is **illustrative**, not a complete `pom.xml`. With Spring Cloud Vault starters, Spring Vault/Reactive dependencies may already be managed transitively; avoid adding mismatched versions.

## 4. Understanding Paths Before Writing CRUD Chains

One of the most common mistakes is mixing up paths between KV v1 and KV v2.

| Secrets engine | Logical key | HTTP read | HTTP write | HTTP list |
| --- | --- | --- | --- | --- |
| KV v1 at `secret/` | `apps/payment/config` | `secret/apps/payment/config` | Same path | `secret/apps/payment/` |
| KV v2 at `secret/` | `apps/payment/config` | `secret/data/apps/payment/config` | `secret/data/apps/payment/config` | `secret/metadata/apps/payment/` |

When using **`opsForKeyValue("secret", KV_2)`**, pass only **`apps/payment/config`**—do not include `secret/data/` or `data/` in the logical path. Spring Vault inserts `data/` and `metadata/` where needed.

If you call `ReactiveVaultOperations.read("secret/data/apps/payment/config")` directly, you are calling the **HTTP API path** and must handle KV v2's exact JSON shape: the outer `data` field wraps both the inner `data` and `metadata`, unlike KV v1 JSON. For KV CRUD, prefer **`opsForKeyValue`** or **`opsForVersionedKeyValue`**.

### Raw Vault KV v2 Response

Abbreviated example (purely dummy data):

```json
{
  "data": {
    "data": {
      "endpoint": "https://sandbox.payments.example",
      "apiKey": "<REDACTED>"
    },
    "metadata": {
      "version": 3,
      "destroyed": false
    }
  }
}
```

`opsForKeyValue("secret", KV_2).get(..., PaymentSecret.class)` unwraps the KV v2 envelope and maps the **`data.data`** payload into the requested DTO. If you read the raw path `secret/data/...`, do not assume `VaultResponse.getData().get("endpoint")` sits at the outer level.

## 5. Reactive KV v2 Reading and Mapping to a Java Record

Suppose KV v2 mount `secret/` at logical path `apps/payment/config` contains two fields:

```json
{
  "endpoint": "https://sandbox.payments.example",
  "apiKey": "<REDACTED>"
}
```

Java record representing the payload:

```java
public record PaymentSecret(
        String endpoint,
        String apiKey) {
}
```

Spring Vault uses `WebClient`'s codecs to map JSON into objects. For records/POJOs, field names must match; if the Vault key is `api_key`, adjust the DTO, Jackson config, or add `@JsonProperty("api_key")`. Use standard codecs rather than unchecked casts from `Map<String, Object>`.

### Complete Reactive Service for Read/Put/Delete

```java
import java.time.Duration;
import java.util.Map;
import java.util.NoSuchElementException;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

import reactor.core.publisher.Mono;

@Service
public final class PaymentSecretRepository {

    private static final String PATH = "apps/payment/config";
    private static final Duration TIMEOUT = Duration.ofSeconds(5);

    private final ReactiveVaultKeyValueOperations kv;

    public PaymentSecretRepository(ReactiveVaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Mono<PaymentSecret> read() {
        return kv.get(PATH, PaymentSecret.class)
            .flatMap(response -> Mono.justOrEmpty(response.getData()))
            .switchIfEmpty(Mono.error(
                new NoSuchElementException("Payment secret is absent")))
            .map(secret -> {
                validate(secret);
                return secret;
            })
            .timeout(TIMEOUT);
    }

    public Mono<Void> put(PaymentSecret secret) {
        return Mono.defer(() -> {
            validate(secret);
            return kv.put(PATH, Map.of(
                "endpoint", secret.endpoint(),
                "apiKey", secret.apiKey()
            ));
        }).timeout(TIMEOUT);
    }

    public Mono<Void> delete() {
        return kv.delete(PATH).timeout(TIMEOUT);
    }

    private static void validate(PaymentSecret secret) {
        if (secret == null
                || secret.endpoint() == null || secret.endpoint().isBlank()
                || secret.apiKey() == null || secret.apiKey().isBlank()) {
            throw new IllegalArgumentException(
                "Payment secret is incomplete");
        }
    }
}
```

**Technical notes:**

1. `kv.get(PATH, PaymentSecret.class)` returns `Mono<VaultResponseSupport<PaymentSecret>>`. Using `flatMap(response -> Mono.justOrEmpty(response.getData()))` safely drops `null`: Reactor **forbids emitting `null`**.
2. `switchIfEmpty` turns a missing secret or empty data payload into a **domain error**, keeping it distinct from a `403` due to missing Vault ACLs.
3. `validate` runs inside the pipeline: Reactor propagates validation errors to `onError` instead of silently ignoring fields.
4. `put` returns `Mono<Void>`: an `onComplete` signal confirms completion; **there is no `onNext` value for `map`**.
5. In KV v2, `delete` is normally a **soft-delete of the latest version** (via `DELETE /data/<path>`). It **does not destroy** the entire version history.
6. `timeout` bounds total chain wait time, including token acquisition and I/O; timing out does not prove the server **did not** execute the write/delete. Read back state before retrying mutations.

**Never return `PaymentSecret` directly from a public HTTP endpoint**. DTOs containing secrets should be used only internally where authorized.

## 6. `map`, `flatMap`, `then`: Composing Chains by Data Type

Reactor provides many operators; choose based on whether the next step is synchronous or returns another Publisher.

| Operator | Example | When to use |
| --- | --- | --- |
| `map` | `Mono<Response> → Mono<DTO>` | **Synchronous** 1:1 transformation, e.g., extracting data or normalizing a URL. |
| `flatMap` | `Mono<DTO> → Mono<Result>` | Next step is **asynchronous**, such as another Vault call, HTTP call, or database query. |
| `flatMapMany` | `Mono<T> → Flux<U>` | Next step produces multiple elements, e.g., a list to stream. |
| `then` | `Mono<Void>.then(other)` | Wait for an operation to finish, **discarding any prior `onNext` value**, then run the next one. |
| `thenReturn` | `Mono<Void>.thenReturn(value)` | Wait for completion then emit a safe confirmation value. |
| `Mono.when` | `Mono.when(a, b)` | Wait for multiple tasks to complete, returning `Mono<Void>`, without collecting values. |
| `zip` | `Mono.zip(a, b)` | Combine **two results that emit `onNext` values**; requires both to emit data. |
| `switchIfEmpty` | `...switchIfEmpty(Mono.error(...))` | Handle **empty completion**, not `onError`. |
| `onErrorResume` | `onErrorResume(ex -> fallback)` | Choose fallback based on **error type** and business policy. |

### 6.1. Write → Read Back to Verify

```java
public Mono<PaymentSecret> writeThenRead(
        PaymentSecretRepository repo, PaymentSecret input) {

    return repo.put(input)     // Mono<Void> when write finishes
               .then(repo.read()); // Mono<PaymentSecret>
}
```

This guarantees **subscription ordering**: the read begins **after** the write completes. It **does not create a two-step transaction** or prevent another writer from modifying the key between write and read.

Do not write:

```java
// SEMANTICALLY WRONG: Mono<Void> has no onNext -> map never runs.
repo.put(input).map(ignored -> "updated");
```

Use `repo.put(input).thenReturn("updated")` instead when you only need a completion confirmation.

### 6.2. Combining Two Independent Secrets

Suppose you want to read payment service credentials and webhook configuration from two paths, each returning a `Mono`:

```java
Mono<PaymentSecret> payment = paymentRepo.read();
Mono<WebhookSettings> webhook = webhookRepo.read();

Mono<CombinedSettings> combined = Mono.zip(payment, webhook)
    .map(tuple -> new CombinedSettings(
        tuple.getT1(), tuple.getT2()));
```

`WebhookSettings` and `CombinedSettings` are application DTOs (not Spring Vault classes). `Mono.zip` is **not atomic**: the two requests may read versions from slightly different points in time. When cross-secret consistency is required, design explicit versioning/generations and update workflows.

**Do not use `zip` with `Mono<Void>`**:

```java
// Incorrect usage: write completion emits no value.
Mono.zip(repo.put(input), repo.read());
```

Because `put` emits no `onNext`, `zip` can complete empty and cancel the other branch. Use `then` when ordering is required, or `Mono.when` to simply await multiple completions.

### 6.3. Reading a Map and Mapping with Validation

When data lacks a dedicated DTO:

```java
import java.util.Map;
import java.util.NoSuchElementException;

import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

public Mono<String> readEndpointViaMap(
        ReactiveVaultOperations vault) {

    return vault.read("secret/data/apps/payment/config")
        .flatMap((VaultResponse response) -> {
            Map<String, Object> outer = response.getData();
            if (outer == null) {
                return Mono.empty();
            }
            Object raw = outer.get("data"); // KV v2 nested data
            if (!(raw instanceof Map<?, ?> inner)) {
                return Mono.empty();
            }
            Object endpoint = inner.get("endpoint");
            return endpoint instanceof String value && !value.isBlank()
                    ? Mono.just(value)
                    : Mono.empty();
        })
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Endpoint unavailable")));
}
```

This example targets a **raw KV v2 path**; prefer `opsForKeyValue` with typed mapping whenever possible. Only cast maps after checking types. Never log the full `response`/`data` because it may contain secrets.

## 7. Deleting and Managing KV v2 Versions: Delete vs. Destroy

In KV v2, "deletion" has multiple levels:

| Operation | Effect | Recoverability |
| --- | --- | --- |
| `ReactiveVaultKeyValueOperations.delete(path)` on KV v1 | Deletes the KV v1 key | No version history to undelete. |
| `ReactiveVaultKeyValueOperations.delete(path)` on KV v2 | Soft-deletes the **latest** version | Version can still be undeleted per Vault policy. |
| `ReactiveVaultVersionedKeyValueOperations.delete(path, versions...)` | Soft-deletes specified versions | Can `undelete` if not yet destroyed. |
| `ReactiveVaultVersionedKeyValueOperations.destroy(path, versions...)` | **Permanently** erases data of specified versions | Content cannot be recovered. |
| `opsForKeyValueMetadata().delete(path)` | Deletes **metadata and all version history** of the key | Wipes entire history; requires special permissions and caution. |

### 7.1. Reactive Versioned API with Metadata

```java
import java.util.Map;
import java.util.NoSuchElementException;

import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

import reactor.core.publisher.Mono;

public final class VersionedVaultRepository {

    private final ReactiveVaultVersionedKeyValueOperations versioned;

    public VersionedVaultRepository(ReactiveVaultOperations vault) {
        versioned = vault.opsForVersionedKeyValue("secret");
    }

    public Mono<Integer> write(Map<String, Object> data) {
        return versioned.put("apps/payment/config", data)
            .map(meta -> meta.getVersion().getVersion());
    }

    public Mono<PaymentSecret> readLatest() {
        return versioned.get("apps/payment/config", PaymentSecret.class)
            .flatMap(v -> Mono.justOrEmpty(v.getData()))
            .switchIfEmpty(Mono.error(new NoSuchElementException(
                "No readable current version")));
    }

    public Mono<Void> softDeleteVersion(int version) {
        return versioned.delete(
            "apps/payment/config", Versioned.Version.from(version));
    }

    public Mono<Void> restoreVersion(int version) {
        return versioned.undelete(
            "apps/payment/config", Versioned.Version.from(version));
    }

    public Mono<Void> destroyVersion(int version) {
        return versioned.destroy(
            "apps/payment/config", Versioned.Version.from(version));
    }
}
```

`write` extracts the new version from the `Versioned.Metadata` returned by `put`; `readLatest` unwraps `Versioned<T>` via `getData()`. A deleted or destroyed version may have no data; **never assume `Versioned<T>` always contains a secret**.

Reading the new version via `meta.getVersion().getVersion()` follows `Versioned.Metadata` and `Versioned.Version` Javadoc. If you only need to confirm the write succeeded, append `.then()` to return `Mono<Void>` without exposing metadata to callers.

### 7.2. CAS When Multiple Processes Write Concurrently

A KV v2 key may be updated concurrently by multiple workers. With the versioned API, you can pass `Versioned.create(data, expectedVersion)` to enable **Compare-and-Set (CAS)**:

```java
import java.util.Map;
import org.springframework.vault.support.Versioned;
import reactor.core.publisher.Mono;

public Mono<Void> writeIfVersionMatches(
        ReactiveVaultVersionedKeyValueOperations kv,
        int expectedVersion,
        Map<String, Object> candidate) {

    Versioned<Map<String, Object>> value =
        Versioned.create(
            candidate, Versioned.Version.from(expectedVersion));

    return kv.put("apps/payment/config", value).then();
}
```

Vault CAS writes only if the current version matches; on mismatch, the request fails and the caller must **re-read/merge/decide**. **Never retry the exact same CAS request infinitely** without changing conditions. For initial creation, use CAS=0 per KV v2 semantics; verify the mount/key's `cas_required` policy.

**Warning:** `opsForKeyValue("secret", KV_2).put` is convenient for plain writes but does not let you pass an expected version through that interface. Use `opsForVersionedKeyValue` when optimistic concurrency is required.

## 8. Listing Multiple Keys with `Flux` and Controlling Concurrency

`ReactiveVaultOperations.list(path)` and `ReactiveVaultKeyValueOperations.list(path)` return `Flux<String>`. For KV v2, `list` requires `list` permission on the corresponding metadata path; **`read` on the data path does not automatically grant metadata listing permission**.

Suppose you need to read up to 50 logical keys under `apps/payment/` and extract only a safe DTO. Pattern:

```java
import java.util.NoSuchElementException;
import java.util.regex.Pattern;

import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<PaymentSecret> readMany(
        ReactiveVaultKeyValueOperations kv) {

    Pattern safeName = Pattern.compile("[a-z0-9-]{1,48}");

    return kv.list("apps/payment")
        .filter(key -> safeName.matcher(key).matches())
        .take(50)
        .flatMap(key ->
            kv.get("apps/payment/" + key, PaymentSecret.class)
              .flatMap(response -> Mono.justOrEmpty(response.getData())),
            4 // Cap at four concurrent read requests.
        );
}
```

`flatMap(..., 4)` bounds the number of in-flight requests, reducing spikes on Vault. Results may **not preserve list order**; use `flatMapSequential(..., concurrency)` if emission order matters. `take(50)` only limits **client-side processing**; it does not turn Vault LIST into server-side pagination and does not guarantee network cost stays limited to 50 items.

**Important:** `list` can return folder-like entries ending with `/`; the example intentionally filters for single-level key names. For multi-level trees, write a dedicated traversal algorithm with depth and total-request limits.

### Backpressure and Subscription

`Flux` propagates downstream demand; however, **a Vault LIST command** is still a single HTTP request that can return a large list. `flatMap` uses its own concurrency prefetch, and network calls already sent to Vault may continue executing after cancellation. Always bound concurrency, timeouts, total keys, and permissions.

Do not build a `Flux.interval` polling secrets continuously to "watch" for changes unless truly necessary; for KV v2, use a polling/refresh mechanism with a deliberate cadence, while dynamic secrets require separate lease/token management.

## 9. Handling Missing Secrets, Permission Errors, and Transient Failures

### 9.1. `Mono.empty()` Is Not `Mono.error()`

- `Mono.just(value)` emits one value then completes.
- `Mono.empty()` completes **without emitting a value**. In some Vault APIs, a missing path is represented this way.
- `Mono.error(exception)` emits an error, such as `403 permission denied`, network timeout, decoding failure, or `VaultException`.
- `Mono<Void>` only represents completion or failure; it never emits a `Void` value.

Signal table:

```text
GET  key exists        : onNext(VaultResponse), onComplete
GET  key missing       : onComplete            (when the API chooses Mono.empty)
GET  permission denied : onError(...)          (403, not "empty")
PUT  succeeded         : onComplete            (KV put's Mono<Void>)
PUT  failed            : onError(...)
DELETE succeeded       : onComplete            (Mono<Void>)
```

**Do not assume every `404` on every endpoint becomes `Mono.empty()`:** behavior depends on the method, Vault response, and implementation version. Test each real API. For example, a KV2 deleted version may return distinct metadata or an error; use `Versioned<T>` when version state matters.

### 9.2. Conditional Fallbacks

A fallback can fit a **genuinely optional secret**, never to mask authentication errors:

```java
public Mono<String> optionalPublicEndpoint(
        ReactiveVaultKeyValueOperations kv) {

    return kv.get("apps/demo/public-settings")
        .flatMap(response ->
            Mono.justOrEmpty(response.getData()))
        .map(data -> (String) data.get("endpoint"))
        .switchIfEmpty(Mono.just("https://public-fallback.example"));
}
```

This example applies only to a **non-sensitive public endpoint** and assumes `endpoint` is already type-valid; in production, check `instanceof String` rather than casting directly. `switchIfEmpty` does not turn `403` into a fallback, which is the desired behavior. **Never fall back API keys, database passwords, or PKI private keys** to dev credentials.

If you need to catch a specific error type, use `onErrorResume(SomeException.class, ex -> ...)`. Never use a blanket `onErrorResume(ex -> Mono.empty())` for all errors, as that turns a Vault outage or `403` into "secret does not exist".

### 9.3. Timeouts, Retries, and Idempotence

```java
import java.time.Duration;
import reactor.util.retry.Retry;

// Retry READS only, and only when the classifier confirms a transient failure.
public Mono<PaymentSecret> readWithBoundedRetry(
        PaymentSecretRepository repo) {

    return repo.read()
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(250))
                .filter(this::isRetryableVaultFailure)
        );
}

// Application-defined helper, not part of Spring Vault.
// Must distinguish HTTP 429/5xx, timeouts, and network errors from 403/404.
private boolean isRetryableVaultFailure(Throwable error) {
    return false; // Safe default; replace with a tested classifier.
}
```

This code shows **where** to place retries and requires a classifier; `return false` is an intentional placeholder so **nothing retries** until a safe error classifier is implemented. In production, build the classifier around the actual exception chain, HTTP status codes, and an overall deadline.

**Never blindly retry write/delete operations:**

- KV v2 `put` **creates a new version**, so each retried subscription can increment the version.
- If the HTTP response is lost after Vault commits the write, retrying may **write again**, even though the caller thinks no result arrived.
- `delete`/`destroy` can have irreversible impact; enforce policies, version checks, and target validation.
- Reactor's `retryWhen` / `repeat` **re-subscribes** to the entire pipeline, multiplying Vault calls.
- CAS prevents blind overwrites, but does not absolve you from checking state when a request committed right before timing out.

When retrying reads, bound attempts, delay/backoff, total timeout, and **never retry policy `403`**, missing-key `404`, or invalid DTO errors.

## 10. Subscription, `block()`, and Side Effects

A Reactor chain is a declaration of work. Example:

```java
Mono<Void> pendingWrite = repository.put(
    new PaymentSecret("https://sandbox.example", "test-only-secret"));

// No subscriber -> no guarantee the write executes.
// pendingWrite is only a publisher.
```

In `WebFlux`, **return the publisher** to the controller/framework:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/internal/payment-settings")
public final class PaymentSettingsController {

    private final PaymentSecretRepository repository;

    public PaymentSettingsController(PaymentSecretRepository repository) {
        this.repository = repository;
    }

    // Returns only a non-sensitive field; internal endpoint with authorization.
    @GetMapping
    public Mono<ResponseEntity<String>> publicEndpoint() {
        return repository.read()
            .map(value -> ResponseEntity.ok(value.endpoint()));
    }

    @DeleteMapping
    public Mono<ResponseEntity<Void>> deleteSecret() {
        // Dangerous route: technical illustration only, not public.
        return repository.delete()
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

**Warning:** the DELETE controller is a technical illustration—**never expose it as-is on the internet**. Require authentication, authorization, auditing, CSRF/endpoint policies, and ideally approval/governance workflows for deletions. Never include `apiKey` in responses.

Anti-patterns:

```java
// DO NOT use inside reactive request/event loops:
PaymentSecret secret = repository.read().block();

// DO NOT trigger fire-and-forget side effects manually:
repository.delete().subscribe();

// RIGHT: compose so the controller or owning subscriber handles execution:
Mono<Void> result = repository.delete();
```

- `block()` can stall the Reactor Netty event-loop and break non-blocking guarantees; on some threads Reactor throws an exception if you block. If blocking APIs must be integrated, isolate them at an appropriate asynchronous boundary rather than mixing them into `flatMap`.
- Manual `subscribe()` detaches the lifecycle, loses trace/cancellation context, complicates testing, and risks dropping errors. Use it only at **boundaries with clear ownership** such as scheduled jobs/services managing subscriptions explicitly.
- Use `doOnNext`/`doOnError` for lightweight telemetry, **never log secrets**, and do not turn observation hooks into mandatory I/O steps.

## 11. Security, Policy, and Path Validation

Vault still enforces permissions on every HTTP API, even when Java code is written reactively.

Minimum policy for reading/writing/deleting a logical KV v2 path:

```hcl
path "secret/data/apps/payment/config" {
  capabilities = ["create", "update", "read", "delete"]
}
```

This policy supports a **CRUD exercise** in a test environment, not permissions to grant every workload. Production usually separates **read** roles from **write/delete** roles, and restricts metadata/list/version operations under dedicated policies.

| API | Typically involved Vault permission path | Notes |
| --- | --- | --- |
| `kv.get` KV v2 | `secret/data/apps/payment/config`, `read` | Read secret. |
| `kv.put` KV v2 | `secret/data/apps/payment/config`, `create`/`update` | Writes full payload, new version. |
| `kv.delete` KV v2 | `secret/data/apps/payment/config`, `delete` | Soft-deletes current version. |
| `kv.list` KV v2 | `secret/metadata/apps/payment/*`, `list` | Metadata listing is a separate permission. |
| `versioned.destroy` | `secret/destroy/apps/payment/config`, `update` | Destroyed versions cannot be recovered. |
| `versioned.undelete` | `secret/undelete/apps/payment/config`, `update` | Restores soft-deleted versions. |
| `versioned metadata delete` | `secret/metadata/apps/payment/config`, `delete` | Can erase entire version history. |

**Never build Vault paths from unvalidated user input.** `ReactiveVaultOperations` can even handle paths structured as absolute URIs. If a client constructs URIs from untrusted input, it could accidentally send auth tokens/headers to an unintended endpoint. Use fixed paths or allowlisted segments, and **never accept full URIs from users**.

```java
import java.util.regex.Pattern;

public final class VaultPathRules {

    private static final Pattern SAFE_SEGMENT =
        Pattern.compile("[a-z0-9-]{1,48}");

    public static String logicalPath(String tenant) {
        if (tenant == null
                || !SAFE_SEGMENT.matcher(tenant).matches()) {
            throw new IllegalArgumentException("Invalid tenant segment");
        }
        return "apps/" + tenant + "/config";
    }
}
```

Also avoid placing secrets into `Reactor Context`, MDC, metric labels, tracing spans, or exception messages. Vault responses may hold tokens, API keys, PKI private keys, or database passwords. In controllers, map only **the public fields meant to be returned**, never serialize the entire `VaultResponse`.

## 12. Managing Token and Lease Lifecycles in Pipelines

**Reactive Vault access** involves two independent lifecycles:

- **Vault client token:** requires workload authentication (Kubernetes/IAM/JWT/AppRole...) and has its own TTL/renewal, managed by `ReactiveSessionManager` or a suitable token supplier.
- **Dynamic secret lease:** Database credentials, PKI, and lease-issuing engines require separate renewal/rotation/revocation per engine and policy. A `Mono` completing a read **does not automatically renew** the received secret lease.

With **KV v2**, versioned data does not carry a dynamic renewable lease like Database credentials. Writing a new version also does not push notifications to all services using `ReactiveVaultTemplate`.

Before using a secret in a WebFlux pipeline:

1. Authenticate the workload with an appropriate policy.
2. Ensure tokens/leases stay valid under the chosen management mechanism.
3. Read keys, map into DTOs, and validate mandatory fields.
4. Never cache expiring credentials unconditionally with `Mono.cache()`.
5. When secrets rotate, rebuild affected resources/clients; re-reading a secret alone does not update a live JDBC pool or SSL context.

A `Mono.cache()` can retain **stale secret values** past their TTL if left unbounded without invalidation. When caching is needed, enforce policy-based TTLs, explicit invalidation, and proper error/cancellation handling. Never share a secret-holding publisher with under-privileged subscribers.

## 13. Unit and Integration Testing

### 13.1. Unit Testing Reactor Signals with `StepVerifier`

Example testing a transformation over a dummy result, **without needing a real Vault**:

```java
import java.util.NoSuchElementException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

public final class PaymentSecretReactorTest {

    static Mono<String> endpoint(Mono<PaymentSecret> source) {
        return source
            .map(PaymentSecret::endpoint)
            .filter(value -> !value.isBlank())
            .switchIfEmpty(Mono.error(
                new NoSuchElementException("No valid endpoint")));
    }

    public static void main(String[] args) {
        StepVerifier.create(endpoint(
                Mono.just(new PaymentSecret(
                    "https://sandbox.example", "dummy-token"))))
            .expectNext("https://sandbox.example")
            .verifyComplete();

        StepVerifier.create(endpoint(Mono.empty()))
            .expectError(NoSuchElementException.class)
            .verify();
    }
}
```

The `main` example illustrates assertions rather than replacing a JUnit test runner. When testing repository code, mock `ReactiveVaultKeyValueOperations` or fake `ReactiveVaultOperations` and verify the **exact path**, **exact payload**, and **exact signals**; never put real credentials in test fixtures.

### 13.2. Integration Testing Against a Real Vault

Set up a Vault dev/Testcontainers instance, KV v2 mount `secret/`, and a dedicated policy for the test app. On a test Vault with KV v2 enabled:

```bash
# Dummy data only. Command contains no production secrets.
vault kv put -mount=secret apps/payment/config \
  endpoint="https://sandbox.example" \
  apiKey="dummy-token"

vault kv get -mount=secret apps/payment/config
vault kv metadata get -mount=secret apps/payment/config
```

Do not rely on root tokens in test code: create least-privilege tokens/roles, isolate the Vault instance, delete test data, and revoke credentials when done. Dummy data may be logged safely per policy, whereas production code must never log real API keys.

### 13.3. Test Matrix

| Case | Action | Expected outcome |
| --- | --- | --- |
| A — Read KV v2 | `kv.get(path, DTO.class)` on existing key | `Mono<VaultResponseSupport<DTO>>`, DTO mapped accurately. |
| B — Read missing | Path never written | `Mono.empty()` or API-specific error; repository turns it into a clear domain error. |
| C — Write | `kv.put(path, data)` | `Mono<Void>` completes; re-reading returns payload. |
| D — Delete | `kv.delete(path)` | Latest version soft-deleted; metadata/history remain. |
| E — Destroy | `versioned.destroy(path, version)` | Specified version permanently erased; run only on dedicated test Vault. |
| F — Typed mapping | DTO has mismatched field name/type | Decoding or validation error emitted, never silent bad casts. |
| G — Mono<Void> | `put(...).map(...)` and `put(...).thenReturn(...)` | Confirms only `thenReturn` emits a value after completion. |
| H — Zip | Combine two reads with `Mono.zip` | Both present produces combined DTO; one empty yields no pair. |
| I — HTTP 403 | Token lacks `read` on data path | `onError`, never turned into missing/default secret. |
| J — LIST permission | Has `read` but lacks `list` on metadata path | LIST fails; intentionally grant permission or remove LIST. |
| K — Timeout write | Response lost after server wrote | No blind retry; check version/state before another write. |
| L — CAS conflict | Two clients share expected version | Only one write succeeds; the other handles conflict cleanly. |
| M — Retry policy | Vault returns transient `429`/`5xx` on read | Bounded retries only for eligible errors; never retry 403/404. |
| N — Concurrency | `Flux` with many keys | Concurrent requests stay within `flatMap(..., 4)` cap. |
| O — Cancellation | Subscriber cancels during slow request | Do not treat cancel as rolling back server writes/deletes. |
| P — Secret leakage | Enable logs/traces/test HTTP responses | No apiKey/token/lease ID in logs, metrics, or responses. |
| Q — KV v1/v2 mismatch | Pick `KV_1` for KV v2 mount or vice versa | Request fails/mismatched structure; fix backend enum and path. |
| R — Versioned history | Conditional delete/undelete/destroy | Clearly distinguish KV v2 deletion levels. |

**Load testing:** measure in-flight request counts, p95/p99 latency, heap allocation, HTTP pool usage, and Vault response codes as `flatMap` concurrency increases. Backpressure regulates stream demand; it is not a substitute for rate limiting or Vault capacity planning.

## 14. Diagnosing Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Mono<Void>.map` never runs | Publisher only emits completion | Use `then` or `thenReturn`. |
| Called `repository.put(...)` yet Vault did not change | Nobody subscribed | Return publisher to WebFlux/runner or subscribe at a managed boundary. |
| Called `block()` on WebFlux event-loop and app hangs | Blocking a non-blocking thread | Keep the pipeline reactive end-to-end. |
| `getData()` returns `null` causing NPE | `map` producing `null` | Use `Mono.justOrEmpty`, validation, `switchIfEmpty`. |
| DTO fields null | JSON field names mismatch DTO/Jackson codecs | Align DTO and key names; use `@JsonProperty` when needed. |
| KV v2 read contains nested `data` | Used raw `read("secret/data/...")` | Use `opsForKeyValue(..., KV_2)` or unwrap properly. |
| Metadata remains after delete | KV v2 soft-delete | Use versioned/metadata APIs only when destructive action is truly needed. |
| Read works, LIST returns `403` | Missing `list` on KV v2 metadata path | Add dedicated LIST policy; never grant `root`. |
| `Mono.zip` completes empty | One branch empty or `Mono<Void>` | Use `then` or require non-empty results; handle missing explicitly. |
| Retrying write creates many versions | `retryWhen` re-subscribes | Use CAS and reconciliation; never retry mutations by default. |
| Timeouts yet server has new secret | Write succeeded before response timed out | Check Vault state/idempotency; never assume timeout means rollback. |
| Auth `403`/expired token | ReactiveSessionManager, workload identity, or Vault policy | Inspect credential source, token lifecycle, and scrubbed audit logs. |
| Token leaked via arbitrary path | Input caused absolute URI / path injection | Sanitize, allowlist path segments, use only trusted Vault endpoints. |
| Data does not auto-update after KV put | No push mechanism / cached Mono | Design explicit reload/invalidation or intentional re-reads. |

## 15. Self-Check Questions

1. What is the core difference between `ReactiveVaultOperations` and `VaultOperations`? Does receiving a `Mono` mean the operation has executed?
2. When reading KV v2, why should you use `opsForKeyValue("secret", KV_2)` with path `apps/payment/config` rather than manually adding `data/`?
3. How does `Mono<VaultResponseSupport<T>>` differ from `Mono<Versioned<T>>` regarding metadata?
4. Why doesn't `Mono<Void>.map(...)` emit a write-confirmation string? Which operator should replace it?
5. How do `map` and `flatMap` differ when the next step needs to make another Vault call?
6. Can you use `Mono.zip` to combine `kv.put` (`Mono<Void>`) with `kv.get`? Why or why not?
7. How does KV v2 soft-delete differ from `destroy` and metadata deletion?
8. When two workers write concurrently, why is CAS needed? What risk arises if a write times out?
9. What does `Flux.flatMap(..., 4)` guarantee, and what does it **not** guarantee?
10. When is `switchIfEmpty` appropriate, and when can `onErrorResume` cause an application to hide permission errors?
11. Why should you avoid calling `block()` and `subscribe()` arbitrarily inside a WebFlux controller?
12. Why can `Mono.cache()` be dangerous when caching Vault credentials that carry TTLs/leases?
13. When a Vault login token is renewed while a dynamic secret's lease has expired, what else must the pipeline handle?
14. Design a test proving that a `403` error is never turned into `Mono.empty()` or a default secret.

**Key takeaway:** `ReactiveVaultTemplate` lets Java perform **reads, writes, deletes, and mapping** via Reactor `Mono`/`Flux`. Choose **typed KV operations** to avoid KV v1/v2 confusion, handle `Mono.empty` and `Mono.error` separately, use `then` for `Mono<Void>`, bound concurrency, and be cautious when retrying mutations. Reactive does not replace Vault policies, token/lease lifecycles, secret protection rules, or integration testing.

## 16. References

- Spring Vault, [Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html): `ReactiveVaultTemplate`, reactive authentication, WebClient, and callbacks.
- Spring Vault Javadoc, [ReactiveVaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html): `read`, `write`, `delete`, `list`, and typed backends.
- Spring Vault Javadoc, [ReactiveVaultKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html): `get`, `put`, `patch`, and returned Mono types.
- Spring Vault Javadoc, [ReactiveVaultKeyValueOperationsSupport](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperationsSupport.html): `delete`, `getApiVersion`, and `list`.
- Spring Vault Javadoc, [ReactiveVaultVersionedKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultVersionedKeyValueOperations.html): versioned read/write, CAS, delete/undelete/destroy.
- Spring Vault Javadoc, [ReactiveVaultKeyValueMetadataOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueMetadataOperations.html): managing KV v2 metadata and deleting entire history.
- Spring Vault Javadoc, [AbstractReactiveVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html): configuring reactive session/template.
- Spring Vault Javadoc, [Versioned](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html) and [VaultResponseSupport](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html): typed data and metadata.
- Reactor, [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/): Mono/Flux, composition, error handling, retry, and backpressure.
- HashiCorp Vault, [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): KV v2 data/metadata, CAS, and version deletion.
- HashiCorp Vault, [Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): ACL capabilities on API paths.
