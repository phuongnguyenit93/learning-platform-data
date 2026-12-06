# Session-Aware and Session-Less Callbacks

In **SPRING_VAULT**, Java applications can use Spring Vault to access HashiCorp Vault via **`VaultTemplate`** (synchronous) or **`ReactiveVaultTemplate`** (reactive). Both clients must distinguish requests that **require a Vault token**—such as reading KV secrets, encrypting with Transit, or working with PKI—from requests that **do not require an authenticated session**, such as querying Vault health via an unauthenticated endpoint.

For the reactive API, Spring Vault provides two important callbacks on `ReactiveVaultOperations`: **`doWithSession(...)`** and **`doWithVault(...)`**. Both accept a function using `WebClient` to construct an HTTP request and return a `Publisher` such as `Mono` or `Flux` to compose into a reactive pipeline. The difference is not just syntax: it lies in **session context, how Vault tokens are supplied, access permissions, and the risk of leaking authentication headers**.

This lesson belongs to the **Reactive API** chapter. After completing it, you should be able to distinguish session-aware and session-less callbacks, use callbacks for Vault APIs lacking convenience methods, integrate with Reactor and `ReactiveSessionManager`, handle errors at the right layer, and test security and timeout scenarios.

## 1. Why Does ReactiveVaultTemplate Have Two Callback Types?

Spring Vault provides high-level operations such as `read`, `write`, `opsForKeyValue`, and `opsForTransit`, which cover most common tasks. However, Vault exposes many specialized endpoints—some for health checks, some under auth or sys APIs, and some for extended secrets engines lacking helper methods in your library version.

An **execute callback** supplies a `WebClient` configured with the Vault endpoint and client infrastructure, allowing custom requests without rebuilding the entire HTTP stack. Spring Vault distinguishes:

- **`doWithSession`**: uses `WebClient` inside an **authenticated session context**. Operations can acquire a token from the configured session source and send requests with the appropriate auth header.
- **`doWithVault`**: uses `WebClient` **without requiring a session**, meant for endpoints callable without a Vault token. Do not assume any arbitrary endpoint becomes public just because this callback exists.

```mermaid
flowchart TD
    A[ReactiveVaultOperations] --> B{Request type?}
    B -->|Needs Vault token| C[doWithSession]
    B -->|No session needed| D[doWithVault]
    C --> E[WebClient in authenticated context]
    D --> F[WebClient without session requirement]
    E --> G[VaultEndpoint + API path]
    F --> G
    G --> H[Publisher: Mono / Flux]
    H --> I[Subscriber / WebFlux / StepVerifier]
    I --> J[HTTP I/O executes]
    K[ReactiveSessionManager / VaultTokenSupplier] -. provides token when needed .-> E
```

Key distinction: the two callbacks do **not** represent two different Vault clusters, nor necessarily two separate Java threads. They represent two **HTTP contexts** on the reactive client. A session-aware request still requires the corresponding Vault policy; a session-less request can still receive `403` if the endpoint requires authentication.

## 2. Interfaces and Return Types

`ReactiveVaultOperations` is the API to inject into business services. `ReactiveVaultTemplate` is the standard implementation.

The key API signatures can be summarized as:

```java
// Abbreviated from ReactiveVaultOperations, showing only the two callbacks.
<V, T extends org.reactivestreams.Publisher<V>> T doWithSession(
    java.util.function.Function<
        org.springframework.web.reactive.function.client.WebClient,
        ? extends T
    > sessionCallback
);

<V, T extends org.reactivestreams.Publisher<V>> T doWithVault(
    java.util.function.Function<
        org.springframework.web.reactive.function.client.WebClient,
        ? extends T
    > clientCallback
);
```

For example, `WebClient` calls a Vault endpoint and returns `Mono<VaultResponse>` or `Mono<Integer>`; the callback returns that same publisher, allowing `map`, `flatMap`, `timeout`, `retryWhen`, or `onErrorResume` at the application layer.

| Criterion | `doWithSession(...)` | `doWithVault(...)` |
| --- | --- | --- |
| Context | Authenticated session | Does not require a session |
| Token | Can be attached via configured session/token supplier | Should not send Vault token; uses session-less client |
| Target endpoints | APIs requiring Vault identity and policy | Public endpoints or endpoints designed to work unauthenticated |
| Examples | KV v2 GET, Transit operations, token self-lookup if permitted | `sys/health` or system endpoints allowing tokenless calls |
| Callback return | Publisher such as `Mono<T>`/`Flux<T>` | Publisher such as `Mono<T>`/`Flux<T>` |
| What NOT to infer | Having a token ≠ having all KV/Transit/PKI permissions | No session ≠ Vault ACLs disabled |
| Primary risk | Token leaked via absolute URI, headers, or logs | Calling a private API by mistake and misreading `403` as a Vault outage |

**Note:** the callback is where you define the request, HTTP method, payload, and response mapping yourself. It does not guarantee your chosen path, method, and Vault ACL are right. For standard operations already supported by Spring Vault, prefer dedicated APIs to reduce path and response-shape mistakes.

## 3. How Is the Reactive Session Managed?

To call protected endpoints, the application needs a `VaultToken` from a suitable auth mechanism. In reactive infrastructure, Spring Vault defines the asynchronous token source via `VaultTokenSupplier` and session management via `ReactiveSessionManager`, with lifecycle-aware implementations like `ReactiveLifecycleAwareSessionManager`.

```mermaid
sequenceDiagram
    participant R as WebFlux request
    participant Ops as ReactiveVaultOperations
    participant Session as ReactiveSessionManager
    participant Vault as Vault server
    R->>Ops: doWithSession(callback)
    Note over Ops: Builds publisher for request
    R->>Ops: Subscribes via WebFlux
    Ops->>Session: Request session token when needed
    alt Login or re-login required
        Session->>Vault: Authenticate by workload
        Vault-->>Session: Vault token, TTL, policies
    end
    Session-->>Ops: Token for request
    Ops->>Vault: Session-authenticated HTTP request
    Vault-->>Ops: Data or error
    Ops-->>R: Mono/Flux signal
```

With Kubernetes, AppRole, or AWS/Azure/GCP workloads, the initial credential source may come from a JWT file, identity metadata, or securely distributed secrets. The session manager manages the **post-login Vault token**, while the source workload credential follows its own rotation rules. When tokens near expiration, login/renewal/re-login must align with token type, TTL, and implementation; **never mint a new token for every business HTTP request**.

A `doWithSession(...)` call does not guarantee login succeeds: if a token is expired, Vault is unavailable, or the auth role no longer permits workload login, the publisher may emit `onError`. Even when login succeeds, `secret/data/...` can still fail with `403 permission denied` if the policy lacks capabilities.

### Reactive Does Not Automatically Renew Every Lease

A Vault token has its own TTL, dynamic database credentials have their own lease/TTL, and PKI certificates have their own validity periods. `ReactiveLifecycleAwareSessionManager` manages the **session token** lifecycle; it does not automatically rotate JDBC credentials or re-inject secrets used to construct beans. When using `SecretLeaseContainer`/listeners or another rotation mechanism, manage consumers separately and handle shutdown under the right owner.

## 4. Session-Less Callback: Checking Vault Status

A safe, clear example for `doWithVault` is calling **`GET /v1/sys/health`**. This endpoint is designed to let systems query Vault status without a token (though environment proxy/network rules may still restrict access).

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import reactor.core.publisher.Mono;

@Service
public class VaultHealthQuery {

    private final ReactiveVaultOperations vault;

    public VaultHealthQuery(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<Integer> httpStatus() {
        return vault.doWithVault(client ->
            client.get()
                .uri("sys/health")
                .exchangeToMono(response ->
                    Mono.just(response.statusCode().value())
                )
        );
    }
}
```

Here:

1. `doWithVault` supplies a `WebClient` that requires no session.
2. `client.get().uri("sys/health")` specifies a path **relative** to the client-managed Vault endpoint.
3. `exchangeToMono` lets you inspect **HTTP status codes including non-2xx**, rather than turning every non-200 status into an exception.
4. The resulting `Mono<Integer>` emits the status when subscribed; controllers/services can classify health according to policy.

Vault's health endpoint uses status codes with specific meanings. Under default configuration, `200` typically means an active, healthy node; `429` can mean standby; `501` uninitialized; and `503` sealed. There are also standby, performance standby, and DR standby scenarios, and Vault supports query parameters to customize status codes. **Never interpret "non-200 = missing Vault token"** or "standby = JVM must restart".

### Why Use exchangeToMono Instead of retrieve?

`WebClient.retrieve()` turns HTTP error statuses into error publishers. For `sys/health`, codes like `429` or `503` carry **Vault health information**, so the program wants to inspect the status code to decide readiness. `exchangeToMono` fits when you intentionally classify status codes. For KV reads, by contrast, keep `403` as an authorization error rather than treating it as normal data.

**Never use a session-less callback to invoke sensitive administrative actions** (like initialize or unseal) inside a health probe or business app. Those endpoints have separate workflows and security controls. `doWithVault` only means "no client session required", not "permitted to call every endpoint".

## 5. Session-Aware Callback: Reading KV v2 Data

Suppose Vault mounts **KV v2** at `secret/` and the app has `read` permission on `secret/data/apps/orders`. A callback reading the Vault API endpoint directly can be written as:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

@Service
public class OrdersSecretApi {

    private final ReactiveVaultOperations vault;

    public OrdersSecretApi(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<VaultResponse> rawKvV2Response() {
        return vault.doWithSession(client ->
            client.get()
                .uri("secret/data/apps/orders")
                .retrieve()
                .bodyToMono(VaultResponse.class)
        );
    }
}
```

Because `doWithSession` uses the configured session, the request can obtain a Vault token via `ReactiveSessionManager`. Vault checks capabilities at the **exact API path**. Without `read`, Vault typically rejects with `403`; if the secret does not exist or the path is wrong, you may receive `404`.

**Do not confuse response shapes:** the example callback sends a direct GET to the KV v2 API. In raw Vault JSON, application data sits inside `data.data`, while `data.metadata` holds versions and metadata. `VaultResponse.getData()` from a raw response therefore still wraps an inner `data` layer; do not assume `getData().get("username")` reads the value directly. Using Spring Vault's dedicated KV v2 API handles this unwrapping automatically.

### Use High-Level Operations When Only KV Is Needed

For standard operations, code can be shorter with clearer semantics:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

@Service
public class OrdersConfigService {

    private final ReactiveVaultOperations vault;

    public OrdersConfigService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> loadServiceEndpoint() {
        return vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("apps/orders")
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Required Vault config missing")
            ))
            .map(response -> {
                Object value = response.getData()
                    .get("serviceEndpoint");
                if (!(value instanceof String text)
                        || text.isBlank()) {
                    throw new IllegalStateException(
                        "Missing field serviceEndpoint");
                }
                return text;
            });
    }
}
```

This assumes the secret exists and contains a string `serviceEndpoint` field; the application uses Java 17+. With Spring Vault's KV v2 API, the dedicated abstraction handles logical path `apps/orders`, while the Vault ACL still targets API path `secret/data/apps/orders`. Never log the full `VaultResponse`, as it may contain usernames/passwords.

`doWithSession` is useful when a custom endpoint is needed; **do not replace all standard operations with raw HTTP** when Spring Vault already provides typed operations.

## 6. Session-Aware Callback for an Endpoint Without a Dedicated API

Suppose an application needs to call an endpoint on a custom secrets engine enabled at `custom/`. Assume this internal API supports `POST /v1/custom/signed-operation` with a JSON body containing `input`, returning a result with a `signature` field. **This is a hypothetical illustrative endpoint, not a standard HashiCorp Vault API.**

```java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import reactor.core.publisher.Mono;

record SignedResult(String signature) {}

@Service
public class CustomVaultOperation {

    private final ReactiveVaultOperations vault;

    public CustomVaultOperation(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<SignedResult> sign(String input) {
        if (input == null || input.isBlank()) {
            return Mono.error(new IllegalArgumentException(
                "Input must not be blank"));
        }

        return vault.doWithSession(client ->
            client.post()
                .uri("custom/signed-operation")
                .bodyValue(Map.of("input", input))
                .retrieve()
                .bodyToMono(SignedResult.class)
        );
    }
}
```

Real business APIs must clearly define contracts, policy paths/capabilities, timeouts, response schemas, and idempotency. For Vault Transit encryption/signing or PKI where operations are supported, prefer `opsForTransit()` or appropriate dedicated APIs rather than hand-crafting raw endpoints. A side-effecting POST cannot be blindly retried simply because the HTTP client timed out: the server may have completed the operation before the response was lost.

### Checking Permissions Independently of Callbacks

| Vault operation | Applicable callback | Sample Vault policy |
| --- | --- | --- |
| `GET secret/data/apps/orders` (KV v2) | `doWithSession` | `read` on `secret/data/apps/orders` |
| `POST transit/encrypt/orders` | `doWithSession` | `update` on `transit/encrypt/orders` |
| `POST transit/decrypt/orders` | `doWithSession` | `update` on `transit/decrypt/orders` |
| `POST pki/issue/orders` | `doWithSession` | `update` on `pki/issue/orders` |
| `GET sys/health` | `doWithVault` | No Vault token required on default endpoint |

The Transit/PKI example paths assume the engine/key/role already exist and the token actually carries the matching policy. **Successful login does not grant extra capabilities**, and `doWithSession` does not make an invalid URL valid.

## 7. Reactor: When Does the HTTP Request Actually Happen?

A callback returns a `Mono` or `Flux` for pipeline composition. With `WebClient`, network I/O usually starts when the publisher receives a **subscription**, such as when a WebFlux controller returns the publisher to the runtime or a test calls `StepVerifier.create(publisher).verify()`.

```java
Mono<VaultResponse> secretMono = vault.doWithSession(client ->
    client.get()
        .uri("secret/data/apps/orders")
        .retrieve()
        .bodyToMono(VaultResponse.class)
);

// Do not interpret the lines above as "the secret has already been read".
Mono<String> responseState = secretMono
    .map(response -> response.getData() != null
        ? "DATA_PRESENT" : "EMPTY_DATA")
    .switchIfEmpty(Mono.just("NO_RESPONSE"));
```

**Cold publishers:** each subscription to a typical `WebClient` chain can fire a new HTTP request. Never write a service method that both calls `subscribe()` itself and returns the publisher for a controller to subscribe again: that can trigger duplicate Vault calls.

**Never call `block()` on the WebFlux event-loop.** Blocking can stall request-handling threads, degrade throughput, and trigger cascading timeouts. If a legacy blocking library must be integrated, offload the blocking work onto a suitable scheduler and account for resource costs rather than turning reactive callbacks into synchronous methods carelessly.

### flatMap, concatMap, and Limiting Request Counts

If you need to read many secrets, `Flux.fromIterable(paths).flatMap(path -> vault.read(path))` can spawn many concurrent requests. Bound concurrency when input lists are large:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.util.List;

Flux<String> discoveredPaths = Flux.fromIterable(
    List.of("secret/data/apps/a", "secret/data/apps/b")
);

Flux<String> status = discoveredPaths.flatMap(
    path -> vault.read(path)
        .map(response -> "PRESENT")
        .switchIfEmpty(Mono.just("MISSING")),
    4 // maximum concurrency per application design
);
```

The snippet above **only illustrates bounding request counts**. In production, never construct secret paths from uncontrolled user strings; paths must be allowlisted by application, role, and domain. When multiple requests require strict ordering, consider `concatMap`, and if side effects exist, enforce idempotency and retry controls.

## 8. HTTP Errors, Reactor, and Handling Policies

Vault errors enter reactive pipelines as `onError`. Never collapse every error into "no data" or return an empty success response.

| Error | Location | Appropriate handling |
| --- | --- | --- |
| `401`/`403` during login or session acquisition | Authentication and token lifecycle | Check JWT/AppRole/cloud identity source, auth role, renew/re-login; never try root token |
| `403` when calling KV/Transit/PKI | Vault ACL on secrets engine | Check Vault token policy, path, and capabilities; retries cannot fix missing static permissions |
| `404` when reading a secret | Non-existent path/mount/secret | Convert to missing only if the resource **is allowed to be absent** |
| `429` or Vault `5xx` | Vault HA/overload/infrastructure | Bounded retry with backoff and jitter if idempotent |
| Timeout/DNS/connection reset | Network | Classify as transient; bound latency and total retry budget |
| TLS hostname/CA error | Transport/trust | Fix certificates; never disable TLS verification |
| Decode/serialization error | Wrong payload/schema | Inspect response contract and version; never log raw secret responses |

Example converting only `404` of an **optional** secret into a **non-sensitive** fallback value:

```java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

Mono<String> optionalFlag = vault.doWithSession(client ->
        client.get()
            .uri("secret/data/apps/optional-flags")
            .retrieve()
            .bodyToMono(String.class)
    )
    .map(rawBody -> "PRESENT") // Never return raw secrets from APIs.
    .onErrorResume(
        WebClientResponseException.NotFound.class,
        error -> Mono.just("ABSENT")
    );
```

**Do not do this for mandatory secrets**, such as database passwords or Transit key material. For mandatory data, `404`/`403` should fail the operation, update feature status, and emit alerts. A blanket `onErrorResume(error -> Mono.empty())` across all errors can hide broken policies, Vault outages, and security incidents.

### Bounded Timeouts and Retries

A pipeline can use `timeout(Duration)` and `retryWhen(Retry.backoff(...))`, depending on request type:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Integer> healthCheck = vault.doWithVault(client ->
        client.get()
            .uri("sys/health")
            .exchangeToMono(response ->
                Mono.just(response.statusCode().value()))
    )
    .timeout(Duration.ofSeconds(2))
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(1))
            .filter(error ->
                !(error instanceof IllegalArgumentException))
    );
```

This is a **technical template**; the sample filter does **not yet fully classify** retryable errors. In production, retry only confirmed transient errors (such as timeouts or eligible network failures); if an HTTP `503` was returned as an **`Integer` value**, `retryWhen` will **not** retry because the pipeline did not emit `onError`. To retry specific health statuses, convert them to a typed error or handle retry logic based on the value.

Never infinitely retry PKI issuance POSTs, KV writes, or side-effecting operations after timeouts without an idempotency contract. A subscriber-side `timeout` is not proof that the server cancelled the operation.

## 9. URL Safety and Authentication Headers

This is the most critical security boundary when using raw `WebClient` callbacks.

Spring Vault normally treats API paths as **relative to `VaultEndpoint`**. The API can also handle absolute URIs. In a **session-aware** context, authentication tokens/headers may be attached even when targeting an absolute URI. Therefore, **never** accept arbitrary URLs/hostnames from user requests and pass them directly into `doWithSession`.

### Dangerous Example — Do Not Use

```java
// DO NOT DO THIS: users can control the request destination.
// vault.doWithSession(client ->
//     client.get()
//         .uri(userSuppliedAbsoluteUrl)
//         .retrieve()
//         .bodyToMono(String.class)
// );
```

An attacker could pick another hostname to try exfiltrating requests carrying `X-Vault-Token` away from Vault. SSRF, redirects, and proxy routing variants must all be treated as security risks. Having a Vault policy does not stop a client from sending its token to an untrusted host if the application builds URIs unsafely.

**Safe approach:**

1. Use fixed paths like `secret/data/apps/orders`, or select from a finite server-controlled **allowlist**.
2. When tenant IDs or dynamic keys exist, validate against domain rules and encode **path segments** properly; never concatenate raw URLs from input.
3. Do not manually add `X-Vault-Token` headers to requests managed by `doWithSession` unless for a verified special requirement. Avoid accidentally retaining tokens in logs/traces.
4. Do not use `doWithSession` to call AWS metadata, Google identity endpoints, or arbitrary HTTP services; workload identity retrieval has dedicated auth clients/flows.
5. Restrict egress via network policies/proxies, TLS truststores/hostname verification, and disable/limit redirects where appropriate.
6. Never log KV responses, JWTs, `client_token`, `secret_id`, private keys, or sensitive Transit payloads inside `doOnNext`/`doOnError`.

`doWithVault` requires no session and thus lowers token-exposure risk, but it is **not** a general-purpose client for external HTTP calls. Use a dedicated `WebClient` with explicit TLS, headers, and allowlists for external services.

## 10. Session Callbacks vs. Session-Less Requests from a Permissions Standpoint

Suppose an application has a Kubernetes ServiceAccount, Vault auth role `orders-app`, and token policy:

```hcl
# Sample minimal policy for KV v2 and Transit encrypt.
path "secret/data/apps/orders" {
  capabilities = ["read"]
}

path "transit/encrypt/orders" {
  capabilities = ["update"]
}
```

In this scenario:

- `doWithSession` reading `secret/data/apps/orders` can succeed because the token has `read`.
- `doWithSession` calling `transit/encrypt/orders` via POST can succeed if the Transit key/engine is valid, because the token has `update`.
- `doWithSession` calling `transit/decrypt/orders` will fail if the token lacks that capability—even though login succeeded.
- `doWithVault` calling a protected KV v2 path **carries no token by itself**, so Vault denies it.
- `doWithVault` calling `sys/health` can receive the expected HTTP status even without logging in.

When encountering `403`, first identify the **phase and URL**: cloud/Kubernetes credentials, Vault auth endpoint, token renewal, or secrets engine. Only after confirming login and session validity should you conclude the cause lies in the KV/Transit/PKI ACL. Never grant `root` or `sudo` permissions as a quick fix for picking the wrong callback context.

## 11. WebFlux Controllers and Request Scope

A WebFlux controller typically returns the `Mono` created by a service:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class VaultHealthController {

    private final VaultHealthQuery vaultHealth;

    VaultHealthController(VaultHealthQuery vaultHealth) {
        this.vaultHealth = vaultHealth;
    }

    @GetMapping("/internal/vault-health")
    Mono<ResponseEntity<String>> health() {
        return vaultHealth.httpStatus()
            .map(status -> status == 200
                ? ResponseEntity.ok("VAULT_ACTIVE")
                : ResponseEntity.status(503)
                    .body("VAULT_NOT_ACTIVE"));
    }
}
```

This is an **illustrative application-specific status mapping**, not a complete health indicator for an HA Vault cluster. A `standby` node may serve or forward requests depending on topology; mapping Vault status to readiness requires considering `standbyok`, `perfstandbyok`, HA routing, and deployment policies.

Never put secret data directly into controller responses or expose `VaultToken` via APIs. Apply access controls and monitoring limits to custom health endpoints. Avoid wiring a live network call to Vault into **liveness** probes every few seconds, as a temporary Vault outage could trigger Pod restart loops; readiness checks or cached health state are usually safer.

## 12. Testing Session-Aware and Session-Less Callbacks

A unit test on a pure `Mono` does not prove whether the client attached or omitted a Vault token. Test both the **HTTP path** and **policy outcomes** in a controlled environment.

| Scenario | Test setup | Expectation |
| --- | --- | --- |
| `doWithVault` with `sys/health` | Vault dev/Testcontainers or mock HTTP response | Receives status including non-2xx without logging in |
| `doWithSession` reading KV v2 | Least-privilege Vault auth role/token + KV v2 fixture | With valid session, reads the allowed path |
| `doWithVault` reading protected KV | Same fixture called without session | Request rejected due to missing authentication |
| Session login failure | Invalid test JWT/AppRole or wrong auth mount | Publisher emits error; no secret returned or admin token used |
| Valid session, missing policy | Token lacks `read` on `secret/data/...` | Vault rejects with `403`; classified cleanly as ACL error |
| Standby/sealed health codes | Simulate `429`/`503` via test server | `exchangeToMono` preserves status code for classification |
| External non-Vault URL | Separate test HTTP server inspecting headers | API rejects non-allowlisted URLs; zero `X-Vault-Token` leakage |
| Two subscriptions | Subscribe to the same HTTP publisher twice | Verify actual request count and avoid duplicate side effects |
| Timeout/retry | Inject network delay or controlled status/errors | Timeouts and retries honor budget; `403` is never retried |
| Logout/expiry/re-login | Short-TTL token or revoked test token | Session lifecycle handles refresh; callback never holds stale tokens |
| Shutdown | Close Spring context with pending requests | Owned resources stop cleanly without sending post-shutdown requests |

### Verifying Results with StepVerifier

Example testing a service with controlled test doubles to verify successful HTTP status handling. `VaultHealthQuery` is tested where `ReactiveVaultOperations` returns results from a test HTTP client.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class HealthStatusMappingTest {

    @Test
    void mapsHealthCodeCorrectly() {
        Mono<String> result = Mono.just(429)
            .map(status -> status == 200
                ? "ACTIVE"
                : "NOT_ACTIVE");

        StepVerifier.create(result)
            .assertNext(value -> assertEquals("NOT_ACTIVE", value))
            .verifyComplete();
    }
}
```

This is only a **unit test of status mapping**, not testing `doWithVault` or headers. For integration tests, use a dedicated test Vault and a test HTTP server inspecting outbound requests. To prove **`doWithVault` does not send `X-Vault-Token`**, assert on the actual request received at the mock server rather than inferring from the method name. Custom client HTTP interceptors can inadvertently inject headers.

### Testing Real Interactions Without Leaking Secrets

- Use Vault dev/root tokens only to **provision fixtures** (enabling KV, auth backends, policies), never as the business client's token.
- Create auth roles with only required capabilities, e.g., `read` on `secret/data/apps/orders`.
- Verify KV requests fire **once** per expected subscriber; if retries exist, check for duplicate calls.
- For absolute URL tests, use isolated localhost/test server hostnames; ensure zero internet egress and never send real tokens.
- Never write full HTTP exchanges containing tokens/secrets into test reports, snapshot files, or CI logs.
- Use `StepVerifier` to verify `onNext`, `onError`, and `onComplete`; use a real test HTTP server to verify headers, paths, and status codes.

## 13. When Are Callbacks Unnecessary?

The two callbacks are flexible, yet they place URI, body, and error-mapping responsibility on the caller. Prefer built-in abstractions whenever they fit:

| Need | Preferred option |
| --- | --- |
| Standard KV v2 read | `reactiveVaultOperations.opsForKeyValue(..., KV_2).get(...)` |
| Simple path KV read | `reactiveVaultOperations.read(path)` when path matches API |
| Transit encrypt/decrypt | `reactiveVaultOperations.opsForTransit()` or related Transit APIs |
| Built-in `sys` operations | `reactiveVaultOperations.opsForSys()` |
| Unwrapped Vault APIs | `doWithSession` when token needed, or `doWithVault` when endpoint truly requires no session |
| Non-Vault external services | A dedicated `WebClient` with explicit TLS, headers, and allowlists |

The benefit of callbacks is **extending Vault API reach while reusing HTTP infrastructure**. Never use them to bypass authentication policies, circumvent the session manager, or build free-form API paths from user input.

## 14. Common Design Mistakes

1. **Using `doWithVault` to read protected KV/Transit/PKI.** Without a session, requests fail with `403`.
2. **Using `doWithSession` with user-supplied URLs.** Risks sending the Vault token to endpoints outside Vault.
3. **Manually attaching hardcoded token headers.** Leaks secrets and breaks session manager renewal/re-login.
4. **Assuming `Mono` has executed HTTP just because the object was created.** HTTP clients typically execute upon subscription.
5. **Calling `subscribe()` inside a service and also returning the publisher.** Causes duplicate requests, races, and unhandled errors.
6. **Calling `block()` inside the WebFlux event-loop.** Risks stalling processing threads.
7. **Collapsing `403`, `404`, and timeouts into `Mono.empty()`.** Hides misconfiguration, permission denials, and real outages.
8. **Retrying every POST without checking idempotency.** Can mint duplicate certificates/credentials if responses are lost.
9. **Using `doOnNext(System.out::println)` on Vault responses.** Easily leaks KV contents, certificates, or tokens.
10. **Confusing KV v1/v2 API paths.** KV v2's `secret/data/...` differs from the logical path used with typed operations APIs.
11. **Assuming the reactive session manager rotates every secret.** Tokens, dynamic leases, PKI certificates, and KV data have separate lifecycles.
12. **Treating Vault health as strict liveness.** Transient Vault blips can trigger unnecessary restart loops.

## 15. Knowledge Self-Check

**Question 1.** How do `doWithSession` and `doWithVault` differ?  
**Answer:** In the token/session context of `WebClient`; session-aware targets APIs requiring authentication, while session-less targets endpoints that do not require a Vault session.

**Question 2.** Why can `doWithVault` read `sys/health` but not `secret/data/apps/orders`?  
**Answer:** The default health endpoint allows tokenless calls; KV v2 is protected by Vault ACLs and normally requires a session with a token and `read` policy.

**Question 3.** Is the `Mono<VaultResponse>` returned by a callback already complete data?  
**Answer:** No. It is a publisher; HTTP I/O typically executes when a subscription occurs.

**Question 4.** If a valid session exists yet KV returns `403`, should you immediately renew the token?  
**Answer:** Not necessarily. If the token logged in fine but lacks capabilities/paths, inspect the Vault ACL; renewal does not grant new policies.

**Question 5.** Should `doWithSession` accept an absolute URL from a user's HTTP request body?  
**Answer:** No. Session headers could be sent to an untrusted host; use fixed/allowlisted paths and validate input.

**Question 6.** When `sys/health` returns `429` and a pipeline using `exchangeToMono` emits Integer 429, will `retryWhen` automatically retry?  
**Answer:** No. Because the signal is `onNext`, not `onError`; `retryWhen` reacts to errors, not normal emitted values.

**Question 7.** Why should you avoid `block()` in a WebFlux controller?  
**Answer:** It blocks the event-loop, cuts throughput, and increases timeout risk; controllers should return publishers so the runtime manages subscriptions.

**Question 8.** Why prefer `opsForKeyValue` over raw callbacks when reading KV v2?  
**Answer:** The abstraction handles logical paths, backend versioning, and response mapping; raw callbacks force callers to manage URIs and nested JSON structures themselves.

**Question 9.** Does renewing a Vault token automatically renew database credential leases?  
**Answer:** No. Tokens and leases are separate lifecycles; dynamic secrets require dedicated lease/rotation handling.

**Conclusion:** In reactive Spring Vault, **`doWithSession`** executes HTTP operations in an authenticated session context, while **`doWithVault`** sends requests without requiring a session. Both build `Mono`/`Flux` pipelines for Reactor composition, yet safety and correctness still depend on **paths, Vault policies, endpoint types, session management, HTTP error handling, and URI validation**. Prefer dedicated abstractions when available, and reach for callbacks when you genuinely need unwrapped Vault endpoints.

### References

- [Spring Vault Reference — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault API — ReactiveVaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [Spring Vault API — ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [HashiCorp Vault API — Health](https://developer.hashicorp.com/vault/api-docs/system/health)
