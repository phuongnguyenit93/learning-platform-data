# ReactiveVaultOperations and Components for the Non-Blocking Model

In Spring Vault, Java applications can access HashiCorp Vault via the synchronous `VaultOperations`/`VaultTemplate` API or the **reactive** `ReactiveVaultOperations`/`ReactiveVaultTemplate` API. The reactive model aims to **avoid blocking a Java thread just to wait for an HTTP response** when reading KV secrets, encrypting via Transit, or calling other Vault endpoints. Results are represented by Project Reactor's `Mono` and `Flux` so asynchronous steps can be composed cleanly.

This lesson belongs to the **Client Architecture** chapter of the **SPRING_VAULT** module. Beyond client architecture, it connects to workload authentication, least-privilege policies, token/lease lifecycles, PKI, error handling, observability, and integration testing. The focus is on **the non-blocking access contract and its building blocks**, rather than merely swapping return types from `VaultResponse` to `Mono<VaultResponse>`.

After this lesson, you can:

- Distinguish synchronous vs. reactive APIs, `Mono` vs. `Flux`, and the meaning of subscribing.
- Identify the roles of `ReactiveVaultOperations`, `ReactiveVaultTemplate`, `ReactiveVaultClient`, `WebClient`, and `ClientHttpConnector`.
- Read/write KV v2 secrets and encrypt via Transit by composing Reactor pipelines without blocking the event loop.
- Configure `VaultTokenSupplier`/`ReactiveSessionManager` to reuse session tokens while protecting workload credentials.
- Handle `Mono.empty()`, timeouts, retries, and backpressure consistently with Vault semantics.
- Write tests with `StepVerifier` and prepare integration scenarios against a test Vault instance.

> **API scope:** examples target **Spring Vault 4.1** and Reactor. Operation groups may vary across Spring Vault versions; in particular, never assume every synchronous API has an identically named reactive counterpart. Always verify the Javadoc matching your project's dependency version.

## 1. How do synchronous and non-blocking differ?

In the synchronous API, the call:

```java
VaultResponse response = vaultOperations.read("secret/data/payments/db");
```

typically blocks until the HTTP request completes before returning. In the reactive API:

```java
Mono<VaultResponse> response =
    reactiveVaultOperations.read("secret/data/payments/db");
```

the `response` variable is a **publisher describing asynchronous work**, not the already-fetched secret. When a subscriber subscribes, the pipeline executes the HTTP request, emits data, completes empty, or emits an error.

```mermaid
sequenceDiagram
    participant Controller as WebFlux controller
    participant Service as Reactive service
    participant Ops as ReactiveVaultOperations
    participant HTTP as Reactive HTTP connector
    participant Vault as Vault server
    Controller->>Service: return Mono<DbConfig>
    Service->>Ops: build read(...) pipeline
    Ops-->>Service: Mono<VaultResponse>
    Service-->>Controller: Mono<DbConfig>
    Note over Controller,Ops: No thread held waiting on HTTP yet
    Controller->>Ops: subscribe (managed by runtime)
    Ops->>HTTP: asynchronous HTTP request
    HTTP->>Vault: GET /v1/secret/data/payments/db
    Vault-->>HTTP: JSON or error
    HTTP-->>Ops: onNext/onComplete/onError signal
    Ops-->>Controller: mapped result
```

| Criterion | Synchronous `VaultOperations` | `ReactiveVaultOperations` |
|---|---|---|
| Read call | `VaultResponse` or `null` per contract | `Mono<VaultResponse>` |
| List | List of keys | `Flux<String>` |
| Delete | `void` | `Mono<Void>` |
| Multi-step flow | Sequential calls on current thread | `map`, `flatMap`, `zip`, `then`, and other operators |
| When Vault is slow | Calling thread may stay blocked while waiting | Async transport frees I/O wait threads |
| On error | Exception thrown at call site | `onError` signal in stream |
| When data is missing | Some APIs return `null` | `Mono.empty()` / `Flux.empty()` |

**Reactive does not mean Vault itself processes requests faster.** It uses thread resources more efficiently in high-concurrency I/O applications, yet network latency, connection limits, and Vault processing time remain. Nor does a reactive stream turn a chain of multiple requests into a transaction.

### Mono and Flux

- `Mono<T>`: emits **0 or 1** element, or an error; suits a single secret read, a Transit ciphertext, or completion of a write operation.
- `Flux<T>`: emits **0 to many** elements, or an error; suits listing keys or batch operations.
- Publishers are usually **lazy/cold**; creating multiple subscriptions to a Vault pipeline can trigger **multiple HTTP requests**. Do not manually call `subscribe()` and discard the result inside a WebFlux controller or service.
- `Mono.empty()` means **completion with no value**, distinct from `Mono.just(null)` (illegal in Reactor) and distinct from `onError`.

## 2. Architecture of reactive components

`ReactiveVaultOperations` belongs to package `org.springframework.vault.core`. `ReactiveVaultTemplate` implements this interface and maps Vault operations into publishers. Underneath sits `WebClient`; starting in Spring Vault 4.1, `ReactiveVaultClient` adds a Vault-specific fluent API built on `WebClient`.

```mermaid
flowchart TB
    APP["WebFlux handler / Reactive service"] --> OPS["ReactiveVaultOperations"]
    OPS -. "implements" .-> T["ReactiveVaultTemplate"]
    T --> KV["ReactiveVaultKeyValueOperations"]
    T --> TR["ReactiveVaultTransitOperations"]
    T --> SYS["ReactiveVaultSysOperations"]
    T --> CLIENT["ReactiveVaultClient / WebClient"]
    CLIENT --> CONN["ClientHttpConnector (e.g., Reactor Netty)"]
    CONN --> VAULT["Vault HTTPS API"]
    TOKEN["VaultTokenSupplier / ReactiveSessionManager"] --> T
    VAULT --> POL["Vault auth + policy + secrets engines"]
```

| Component | Contract and role |
|---|---|
| `ReactiveVaultOperations` | Primary entry-point interface for reactive Vault operations |
| `ReactiveVaultTemplate` | Implements operations, converts responses/errors to Reactor publishers, coordinates client and token source |
| `ReactiveVaultClient` | Vault-specific fluent HTTP client introduced in Spring Vault 4.1; useful for specialized endpoints |
| `WebClient` | Spring WebFlux asynchronous HTTP client along with JSON codecs |
| `ClientHttpConnector` | Underlying HTTP transport, defaulting to Reactor Netty depending on client setup |
| `VaultTokenSupplier` | Supplies tokens via `Mono<VaultToken>`; may perform login or return a pre-issued token |
| `ReactiveSessionManager` | Supplies session tokens in the reactive model; reuse/lifecycle depends on implementation |
| `ReactiveVaultEndpointProvider` | Supplies `Mono<VaultEndpoint>` when Vault's address is resolved asynchronously |

The Vault server still checks token capabilities on the real API path. A reactive client still receives `403` when lacking permissions; running non-blocking does not bypass policies, TTLs, or TLS requirements.

## 3. Main methods of ReactiveVaultOperations

In the 4.1 line, common entry points include:

| Group | Representative API | Return type |
|---|---|---|
| Low-level path read | `read(path)` | `Mono<VaultResponse>` |
| Read into DTO | `read(path, Dto.class)` | `Mono<VaultResponseSupport<Dto>>` |
| Low-level path write | `write(path, body)` | `Mono<VaultResponse>` |
| Delete path | `delete(path)` | `Mono<Void>` |
| List path | `list(path)` | `Flux<String>` |
| KV v1/v2 | `opsForKeyValue(mount, KV_1/KV_2)` | `ReactiveVaultKeyValueOperations` |
| Versioned KV v2/CAS | `opsForVersionedKeyValue(mount)` | `ReactiveVaultVersionedKeyValueOperations` |
| Transit | `opsForTransit()` or `opsForTransit(mount)` | `ReactiveVaultTransitOperations` |
| System | `opsForSys()` | `ReactiveVaultSysOperations` |
| Authenticated custom API | `doWithSession(callback)` | Publisher produced by callback |
| Unauthenticated custom API | `doWithVault(callback)` | Publisher produced by callback |

**Important limitation:** in Spring Vault 4.1, `ReactiveVaultOperations` does not include an `opsForPki()` matching the synchronous API. When a reactive flow needs PKI endpoints, use `doWithSession(...)`/`WebClient` or `ReactiveVaultClient` with an appropriate token source rather than assuming a nonexistent method.

For KV v2 paths, distinguish clearly:

| API level | Call to read logical secret `payments/db` at mount `secret` |
|---|---|
| Low-level | `read("secret/data/payments/db")` |
| KV v2 group | `opsForKeyValue("secret", KV_2).get("payments/db")` |
| Versioned KV group | `opsForVersionedKeyValue("secret").get("payments/db")` |

The KV group automatically prepends API segments like `data/` and `metadata/`. Passing `secret/data/payments/db` into a KV group already configured for mount `secret` constructs the wrong path. KV v2 also supports CAS; a plain `get → put` sequence does not automatically prevent lost updates.

## 4. Creating ReactiveVaultTemplate and HTTP connectivity

In a Spring application, register the client in the infrastructure layer, reuse the configured bean, and inject via `ReactiveVaultOperations`. A convenient way is using `AbstractReactiveVaultConfiguration` or your project's auto-configuration. Lab configuration example using a pre-issued Vault token:

```java
import java.util.Objects;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractReactiveVaultConfiguration;

@Configuration
public class ReactiveVaultLabConfiguration
        extends AbstractReactiveVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("127.0.0.1", 8200);
        endpoint.setScheme("http"); // Dev Vault on loopback only
        return endpoint;
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "Token required for lab");
        return new TokenAuthentication(token);
    }
}
```

Spring Vault initializes the `ReactiveVaultTemplate`, `ReactiveVaultClient`, and reactive token session beans from this configuration class. This example uses `TokenAuthentication` to start simply; deployed environments must choose Kubernetes/AppRole/IAM auth or a workload-appropriate identity method, enforce TLS, and keep tokens out of code and logs.

### Direct wiring in Spring Vault 4.1

Without container auto-configuration, you can wire a reactive client and token supplier directly. The following illustrates **constructor wiring only**, using a static test token:

```java
import java.util.Objects;

import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTemplate;
import org.springframework.vault.support.VaultToken;

import reactor.core.publisher.Mono;

public final class ReactiveVaultClientFactory {

    public static ReactiveVaultOperations create() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("vault.service.internal", 8200);
        endpoint.setScheme("https");

        ReactiveVaultClient client =
            ReactiveVaultClient.builder().endpoint(endpoint).build();

        String rawToken = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "Missing lab token");
        VaultTokenSupplier tokenSupplier =
            () -> Mono.just(VaultToken.of(rawToken));

        return new ReactiveVaultTemplate(client, tokenSupplier);
    }
}
```

**Scope of example:** a static token here has no auto-renewal or re-login logic; default `ReactiveVaultClient` relies on a transport trusting the server CA. If Vault uses an internal CA, configure an appropriate `ClientHttpConnector`/SSL context. Creating the client does not prove the token has valid policies or Vault is healthy; those surface when the pipeline executes.

In Spring Vault 4.1, the builder supports:

```java
ReactiveVaultClient client = ReactiveVaultClient.builder()
    .endpoint(endpoint)
    .clientConnector(connector)
    .build();
```

`connector` above is a `ClientHttpConnector` configured with timeouts, TLS trust, connection pooling, and proxy settings. `ReactiveVaultClient.Builder` also supports `configureWebClient(...)`, `defaultNamespace(...)`, and `endpoint(ReactiveVaultEndpointProvider)`. Source endpoints from a trusted list; never pass arbitrary user-controlled URLs into requests carrying tokens.

## 5. Reading KV v2 without blocking threads

Suppose KV v2 is mounted at `secret` and holds database configuration at logical path `payments/db`. The adapter below uses `ReactiveVaultKeyValueOperations` and returns `Mono<DbConfig>` so a WebFlux service can compose subsequent steps:

```java
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;
import reactor.core.publisher.Mono;

public final class PaymentsConfigRepository {

    private final ReactiveVaultKeyValueOperations kv;

    public PaymentsConfigRepository(ReactiveVaultOperations vault) {
        this.kv = vault.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public Mono<DbConfig> find() {
        return kv.get("payments/db", DbConfig.class)
            .flatMap(response -> Mono.justOrEmpty(response.getData()));
    }

    public Mono<DbConfig> requireConfig() {
        return find().switchIfEmpty(Mono.error(
            new IllegalStateException("Missing payments/db configuration")));
    }

    public static class DbConfig {
        private String jdbcUrl;

        public DbConfig() { }
        public String getJdbcUrl() { return jdbcUrl; }
        public void setJdbcUrl(String jdbcUrl) {
            this.jdbcUrl = jdbcUrl;
        }
    }
}
```

In this example:

1. `kv.get(..., DbConfig.class)` returns a publisher of `VaultResponseSupport<DbConfig>`; if the secret does not exist, the publisher can **complete empty**.
2. `flatMap(response -> Mono.justOrEmpty(response.getData()))` handles both present and absent response data without emitting `null`.
3. `find()` uses `Mono.empty()` to represent missing data per contract; `requireConfig()` converts that case into a missing-required-configuration error.
4. `403`, timeout, and TLS errors are not turned into “not found”; they propagate via `onError` to the handling layer.
5. `DbConfig` must match the JSON stored in KV; production code should validate required fields and never log passwords.

### Writing KV v2

The reactive KV group exposes `put(path, body)` returning `Mono<Void>`. Example:

```java
import java.util.Map;
import reactor.core.publisher.Mono;

Mono<Void> saving = vault.opsForKeyValue(
        "secret", KeyValueBackend.KV_2)
    .put("payments/db", Map.of("jdbcUrl",
        "jdbc:postgresql://db.internal/payments"));

// In a WebFlux service, return or chain the publisher for the runtime to subscribe.
// Never call saving.block() on the event loop.
```

If you need version checks or protection against concurrent overwrites, use `ReactiveVaultVersionedKeyValueOperations` and KV v2 CAS. `Mono<Void>` emits completion when finished; lacking an `onNext` value **does not** mean the request was not sent.

## 6. Calling Transit encryption inside a pipeline

`ReactiveVaultTransitOperations` exposes the reactive API for the Transit engine. Example assuming key `payments-fields` exists at mount `transit`:

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTransitOperations;
import reactor.core.publisher.Mono;

public final class PaymentsFieldCipher {

    private final ReactiveVaultTransitOperations transit;

    public PaymentsFieldCipher(ReactiveVaultOperations operations) {
        this.transit = operations.opsForTransit();
    }

    public Mono<String> encrypt(String plaintext) {
        return transit.encrypt("payments-fields", plaintext);
    }

    public Mono<String> decrypt(String ciphertext) {
        return transit.decrypt("payments-fields", ciphertext);
    }
}
```

Both methods return `Mono<String>` and execute only when subscribed. Transit ciphertext usually follows the `vault:vN:...` format and must be stored intact. **Transit does not remove plaintext from application memory**: it still passes through the client during encryption/decryption and must be protected with TLS, log redaction, and strict authorization.

A service can compose multiple steps:

```java
public Mono<String> encryptCustomerId(
        PaymentsConfigRepository configRepo,
        PaymentsFieldCipher cipher,
        String customerId) {

    return configRepo.requireConfig()
        .flatMap(config -> cipher.encrypt(customerId));
}
```

Here `flatMap` ensures the Transit step runs after configuration is retrieved. If two calls are independent, `Mono.zip(...)` can combine them rather than serializing them; do not overuse parallelism when ordering matters or Vault enforces concurrency limits.

**Minimal policy for encrypt-only workloads:**

```hcl
path "transit/encrypt/payments-fields" {
  capabilities = ["update"]
}
```

Encrypt permission does not implicitly grant decrypt permission. If the application needs decryption, grant the exact capability on `transit/decrypt/payments-fields` and control who can invoke it.

## 7. Specialized endpoints and PKI with doWithSession

`ReactiveVaultOperations` 4.1 provides reactive groups for KV, Transit, and Sys, but **has no `opsForPki()`** on that interface. When you need PKI issuance or specialized Vault endpoints without a wrapper, use `doWithSession(...)` to access a session-token-aware `WebClient`.

Conceptual example issuing a certificate via PKI role `payments-service` on mount `pki-internal`:

```java
import java.util.Map;

import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class ReactiveCertificateIssuer {
    private final ReactiveVaultOperations vault;

    public ReactiveCertificateIssuer(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<VaultResponse> issue() {
        return vault.doWithSession(webClient ->
            webClient.post()
                .uri("pki-internal/issue/payments-service")
                .bodyValue(Map.of(
                    "common_name", "payments.internal"))
                .retrieve()
                .bodyToMono(VaultResponse.class)
        );
    }
}
```

This is a **side-effecting command**—do not retry blindly after a timeout: Vault may already have issued the certificate while the response was lost. A PKI response may contain the certificate, chain, and **private key**; never write the full response to logs, test output, or traces. Certificate validity must also be managed separately from the TTL of the token used to request it.

`doWithVault(callback)` invokes Vault without attaching a session token, suitable only for endpoints designed for unauthenticated access (or alternative bootstrap protocols). Normal secret reads, encryption, and PKI issuance require an authenticated session; never use `doWithVault` to work around policy errors.

Starting in Spring Vault 4.1, `ReactiveVaultClient` offers a fluent HTTP API on top of `WebClient`. When calling that client directly, you are responsible for attaching tokens from `VaultTokenSupplier`/`ReactiveSessionManager` and understanding engine payloads/responses; `ReactiveVaultTemplate` automatically coordinates session context for operation groups and authenticated callbacks.

## 8. Reactive authentication sessions and token lifecycles

A reactive client requires a **non-blocking token source**. The `VaultTokenSupplier` interface has the contract:

```java
Mono<VaultToken> getVaultToken();
```

`ReactiveSessionManager` extends this contract to supply session tokens, while `ReactiveLifecycleAwareSessionManager` manages token retention and parts of the lifecycle when configured appropriately. Two essential goals apply:

- **No per-request logins:** reuse still-valid tokens to avoid overloading the auth backend and minting unnecessary tokens.
- **Handle TTLs and renewal:** tokens may expire, be revoked, be non-renewable, or require re-login with fresh/valid workload credentials.

```mermaid
sequenceDiagram
    autonumber
    participant App as Reactive pipeline
    participant Ops as ReactiveVaultTemplate
    participant Session as ReactiveSessionManager
    participant Auth as VaultTokenSupplier
    participant Vault as Vault auth + engine
    App->>Ops: subscribe read(...)
    Ops->>Session: getVaultToken()
    alt No usable token yet
        Session->>Auth: reactive login chain
        Auth->>Vault: Auth request (Kubernetes/AppRole...)
        Vault-->>Auth: LoginToken
        Auth-->>Session: token + TTL
    end
    Session-->>Ops: VaultToken
    Ops->>Vault: KV/Transit request + X-Vault-Token
    Vault-->>Ops: data or error
    Ops-->>App: Mono result
```

**Kubernetes auth:** the service account JWT is login proof, **not** the Vault token attached to KV requests. The JWT has its own lifecycle and must be re-read/refreshed properly when re-logging in.

**AppRole:** role ID and secret ID are used during login; secret IDs may have TTL or use-count limits. A manager can renew Vault tokens, yet cannot mint a new secret ID once bootstrap credentials are exhausted.

**Static token:** a `VaultTokenSupplier` returning the same static `VaultToken` provides no automatic renewal or re-login. Once expired or revoked, pipelines fail with access errors unless a valid replacement mechanism exists.

### Token leases differ from secret leases

| Resource | Example TTL | Who must track it? |
|---|---|---|
| Vault token | 30 minutes | `ReactiveSessionManager` and auth strategy |
| Database credentials from `database/creds/reporting` | 15 minutes | Credential consumer + lease/rotation mechanism |
| PKI certificate | 1 hour | TLS/certificate lifecycle component |
| KV v2 secret | Secret versions; no token-style default TTL | Update/versioning logic and read policy |

Renewing a Vault token **does not automatically renew** dynamic credential leases, and PKI certificates do not automatically re-issue when a token renews. If a lease-management utility only exposes an imperative API, never invoke its blocking logic on the event loop; build an appropriate adapter and test credential rotation where consumed.

## 9. Backpressure, concurrency, and the risks of block()

**Backpressure** lets downstream regulate element demand from upstream in a reactive stream, yet it does not automatically cap **HTTP requests** according to Vault policy or backend database latency. When processing thousands of IDs requiring Vault reads, the application must explicitly bound concurrency.

Example limiting concurrent subscribed Vault reads to at most 8:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

public Flux<VaultResponse> loadConfigs(
        ReactiveVaultOperations vault,
        Flux<String> paths) {

    return paths.flatMap(
        vault::read,
        8 // Limit concurrently executing read publishers
    );
}
```

`flatMap(..., 8)` may emit results out of input order. When ordering or stricter throttling is required, consider `concatMap`, `flatMapSequential`, and HTTP pool/rate policies. A Reactor concurrency cap **does not replace** HTTP client pooling, rate limiting, retry budgets, or Vault capacity planning.

### Patterns that break non-blocking execution

| Anti-pattern | Consequence | Fix |
|---|---|---|
| `vault.read(path).block()` inside a WebFlux handler | Blocks the calling thread; risks starving the event loop | Return the `Mono` and let the runtime subscribe |
| `Thread.sleep(...)` inside `map`/`flatMap` | Ties up processing threads unnecessarily | Use async/timer operators or remove blocking wait |
| Direct JDBC or blocking SDK calls inside pipeline | Turns pipeline into mixed blocking execution | Use reactive clients or isolate blocking calls |
| Manual `subscribe()` inside services | Loses error propagation, lifecycle, and cancellation control | Return the publisher to the caller |
| `collectList()` on unbounded streams | Unbounded memory growth | Bound streams or process incrementally/streaming |
| Indiscriminate `cache()` on secret publishers | Retains secrets in memory longer than intended | Enforce explicit TTL and eviction/rotation |

If you must invoke a blocking-only library, isolate it at the boundary:

```java
Mono<VaultResponse> bridged = Mono.fromCallable(
        () -> imperativeVaultOperations.read("secret/data/payments/db"))
    .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
```

This is strictly a **bridge** to avoid stalling the event loop—it does not make a blocking API truly non-blocking: each request still occupies a thread while waiting on I/O. Whenever an application has a reactive end-to-end path, prefer `ReactiveVaultOperations` with an asynchronous HTTP connector.

## 10. Timeouts, retries, and signal-based error handling

Reactor operators express how pipelines respond when Vault is unavailable. Example bounded read:

```java
import java.time.Duration;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

Mono<VaultResponse> result = reactiveVaultOperations
    .read("secret/data/payments/db")
    .timeout(Duration.ofSeconds(2));
```

`timeout` caps the subscribed publisher duration. It **does not** replace connect/read timeouts on `ClientHttpConnector`; configure both when controlling connection pools, DNS/TLS handshakes, and overall request deadlines.

### Classifying three critical outcomes

| Situation | Reactor signal | Decision |
|---|---|---|
| Secret absent per KV contract | `Mono.empty()` | `switchIfEmpty(...)` if mandatory; or return empty intentionally |
| Vault returns `403` / invalid token | `onError` | Check role, token lifecycle, policy/mount/path; never treat as missing |
| Network/TLS/`5xx`/timeout | `onError` | Classify transient vs. config; apply bounded timeouts and retries |

Avoid:

```java
return repository.find()
    .onErrorResume(error -> Mono.empty()); // Wrong for 403/TLS/timeout
```

That converts access or infrastructure failures into “secret missing”. Instead, handle only classified errors and record safe root-cause signals. `doOnError(...)` works well for metrics and metadata logging, provided payloads and tokens are excluded.

### Retries are not one-size-fits-all

| Operation | Retry decision |
|---|---|
| KV/metadata read | Brief retry on transient errors with backoff/jitter and deadline |
| KV v2 write | Evaluate CAS/idempotency because the request may have written before timeout |
| Transit encrypt/decrypt | Weigh operation semantics, Vault load, and plaintext protection |
| PKI issue | Certificate may already be issued while response was lost; retry can mint duplicates |
| Token/dynamic credential creation | May mint extra tokens/leases; requires clear resource tracking |

A retry pipeline must **filter specific exceptions**—never retry `403`, invalid bootstrap credentials, or broken TLS truststores. Client-side cancellation or timeout also does not guarantee the Vault server aborts an already-received operation. Never include passwords, JWTs, sensitive ciphertexts, PKI private keys, or `X-Vault-Token` in exception messages.

## 11. Observing and operating a reactive client

Production needs visibility into both **Vault outcomes** and **reactive runtime health**:

- **Vault operations:** p50/p95/p99 latency, HTTP 4xx/5xx rates, timeouts, requests/sec, and operation type (KV/Transit/PKI).
- **Authentication sessions:** login/re-login counts, token renewal successes/failures, and issued token counts; never use tokens as labels.
- **Reactor/HTTP:** open connections, pool saturation, pending acquisitions, pending subscriptions, concurrency, and cancelled requests.
- **Application:** user requests slowed by Vault, thread pools/event loops, backpressure, retry counts, and total retry budget.

Always scrub sensitive payloads and headers in tracing/logging. Correlate with safe request/correlation IDs; avoid placing secret paths containing sensitive identifiers or token values in high-cardinality tags. Verify TLS certificates, hostnames, and truststores on the connector used by `WebClient`.

With HA Vault behind a load balancer, the reactive model still requires controlled timeouts and node failover handling. Never assume `ReactiveVaultEndpointProvider` performs health checks or retries; it is an **endpoint-supplying contract**, not a complete resiliency framework.

## 12. Testing with StepVerifier and test Vault

### 12.1. Unit testing publishers

`StepVerifier` from `reactor-test` verifies `onNext`, `onComplete`, and `onError` signal sequences without calling `block()` in production code. Example with arbitrary publishers:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveResultTest {

    @Test
    void distinguishesMissingSecretFromError() {
        Mono<String> missing = Mono.empty();

        StepVerifier.create(missing)
            .verifyComplete();

        Mono<String> denied = Mono.error(
            new IllegalStateException("Vault denied access"));

        StepVerifier.create(denied)
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

This test checks the **Reactor signal contract**, not a live Vault endpoint. When unit testing a repository, stub `ReactiveVaultKeyValueOperations.get(...)` to emit valid responses, `Mono.empty()`, or `Mono.error(...)`, confirming the adapter preserves states and never swallows errors.

### 12.2. Integration testing with dev/test Vault

Set up an isolated Vault instance with least-privilege policies. Scenarios to cover:

1. **Existing KV v2:** `opsForKeyValue("secret", KV_2).get("payments/db")` emits schema-valid data and completes.
2. **Missing KV v2:** pipeline completes empty; test `switchIfEmpty` in the repository.
3. **Insufficient permissions:** token logs in, yet lacks `read` on `secret/data/payments/db`, emitting an error rather than empty.
4. **Transit:** encrypt/decrypt with a test key; test an encrypt-only token to confirm decryption is denied.
5. **Token TTL:** short-lived token renews or re-logs in via the configured session manager, independent of dynamic credential TTLs.
6. **PKI:** invoke a test role through an authenticated callback, inspect the certificate and validity, and never save real private keys into test reports.
7. **Network failures:** simulate timeouts, untrusted TLS CA, and temporary Vault unavailability; measure timing and confirm the event loop is never blocked.
8. **Concurrency:** dispatch multiple requests via bounded `flatMap`, observe connection pooling, and confirm no login/retry storms occur.
9. **Cancellation:** cancel a subscription mid-flight; verify client resources release without assuming Vault aborted the server-side call.
10. **Information protection:** verify logs, traces, and test output never contain `X-Vault-Token`, KV credentials, Transit plaintext, or PKI keys.

Avoid defaulting to a root token when testing authorization, as `403` scenarios will fail to reflect real workload constraints. Use scenario-specific roles/policies, dummy data, and explicit cleanup.

## 13. Practice exercise: migrating payments-api to WebFlux

**Scenario:** `payments-api` runs Spring WebFlux on Kubernetes. HA Vault at `https://vault.service.internal:8200` has KV v2 mounted at `secret`, a Transit key `payments-fields`, and a PKI role `payments-service`. The workload uses Kubernetes authentication with TTL-bound tokens.

### Tasks

1. Configure `ReactiveVaultTemplate` via `AbstractReactiveVaultConfiguration` or equivalent beans, using proper HTTPS/TLS trust and an appropriate `ReactiveSessionManager`.
2. Create `PaymentsConfigRepository` returning `Mono<DbConfig>` from `opsForKeyValue("secret", KV_2)`. Decide explicitly between `Mono.empty()` and a required-config error when absent.
3. Create `PaymentsFieldCipher` using `opsForTransit()`. Grant only `update` on `transit/encrypt/payments-fields` if the service only encrypts.
4. Inside WebFlux handlers, **return publishers** to the runtime; never call `block()` or manual `subscribe()`.
5. When processing large lists, bound concurrency via `flatMap(..., concurrency)` and measure concurrent connections.
6. Configure timeouts and bounded retries for KV reads; never retry PKI issuance or dynamic credentials blindly.
7. Test `403` from Vault, missing paths, expired tokens, and TLS/timeout failures.

Example WebFlux controller returning a publisher:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class PaymentsConfigController {
    private final PaymentsConfigRepository repository;

    public PaymentsConfigController(PaymentsConfigRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/internal/payments/config-health")
    public Mono<Boolean> configAvailable() {
        return repository.find()
            .map(config -> true)
            .defaultIfEmpty(false);
    }
}
```

This illustrative endpoint returns only a **boolean**, exposing no secret in the HTTP response. Production deployments must protect this endpoint with proper authorization, and if `payments/db` is mandatory configuration, return operational health/unavailable status rather than collapsing every error into `false`.

### Self-check questions

1. Why does creating a `Mono<VaultResponse>` not mean an HTTP request has completed?
2. What distinguishes `Mono.empty()` from `Mono.error(...)` when Vault lacks a secret vs. rejects a token?
3. Why does calling `block()` inside a WebFlux handler defeat non-blocking benefits?
4. Does `ReactiveVaultOperations` 4.1 provide `opsForPki()`? If not, how do you call PKI endpoints?
5. Why does `ReactiveLifecycleAwareSessionManager` not automatically renew dynamic database credential leases?
6. Does `flatMap(..., 8)` guarantee results are emitted in input order?
7. Does a timeout or cancellation after sending a certificate issuance request prove Vault did not issue the certificate?

**Key takeaway:** `ReactiveVaultOperations` is the **non-blocking** Vault operations contract, implemented by `ReactiveVaultTemplate` using `Mono`/`Flux` and reactive HTTP components. `VaultTokenSupplier` and `ReactiveSessionManager` manage token supply for requests, while the Vault server continues enforcing policies and TTLs. A sound design keeps pipelines non-blocking end-to-end, bounds concurrency, separates missing data from access errors, and manages token, dynamic lease, and certificate lifecycles independently.

## References

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).
- [Spring Vault API — ReactiveVaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html).
- [Spring Vault API — ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html).
- [Spring Vault API — ReactiveVaultKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html).
- [Spring Vault API — ReactiveVaultTransitOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTransitOperations.html).
- [Spring Vault API — ReactiveVaultClient](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html).
- [Spring Vault API — VaultTokenSupplier](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/VaultTokenSupplier.html).
- [Spring Vault API — ReactiveLifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html).
