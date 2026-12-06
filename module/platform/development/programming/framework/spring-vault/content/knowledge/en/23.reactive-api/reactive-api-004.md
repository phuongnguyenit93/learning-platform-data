# ReactiveVaultClient in Supported Spring Vault Versions

## 1. Purpose and Scope

In the **Reactive API** chapter of the **SPRING_VAULT** module, Java applications can access HashiCorp Vault to read KV secrets, encrypt data via Transit, use PKI, or perform administrative operations under authorization policies. For a WebFlux application, every request to Vault is network I/O: calling a synchronous API on the event-loop can stall other requests while waiting on the network.

Spring Vault provides reactive infrastructure built on Spring WebFlux and Reactor. Specifically, starting from **Spring Vault 4.1**, the library adds the `org.springframework.vault.client.ReactiveVaultClient` interface: a **fluent, non-blocking HTTP client** dedicated to Vault, built on `WebClient` and aware of endpoints, Vault tokens, namespaces, and requests/responses. Prior to that version, applications still had reactive APIs via `ReactiveVaultTemplate`/`ReactiveVaultOperations`.

This lesson focuses on **version requirements** and how to use the new client safely. After this lesson, you will be able to:

- Verify your exact Spring Vault version before importing `ReactiveVaultClient`.
- Choose between `ReactiveVaultClient`, `ReactiveVaultTemplate`, `WebClient`, and `VaultTemplate` based on requirements.
- Configure `VaultEndpoint`, HTTP connector, TLS, tokens, namespaces, and Vault policies.
- Call endpoints such as KV v2 or Transit using `Mono`, distinguishing success, `404`, `403`, and network errors.
- Integrate `ReactiveSessionManager` so tokens are issued and renewed by workload identity instead of attaching a static token.
- Test the client with a mock `WebClient ExchangeFunction` and `StepVerifier`, then verify against a real Vault in an isolated environment.

> Paths and names such as `kv-app`, `payments/config`, `transit/encrypt/payments-key`, and `vault.example.internal` are illustrative only. Never put real Vault tokens, JWTs, AppRole SecretIDs, private keys, or secret values in source code or logs.

## 2. Version Matrix: Distinguishing ReactiveVaultClient and ReactiveVaultTemplate

**Key takeaway:** "Spring Vault supports reactive" and "Spring Vault includes the `ReactiveVaultClient` class" are two different statements.

| Spring Vault release line | Available reactive APIs | What to know |
|---|---|---|
| **2.x** (since reactive support appeared) | `ReactiveVaultTemplate`, `ReactiveVaultOperations`, `ReactiveSessionManager` | Has reactive template; **does not have** the 4.1 fluent `ReactiveVaultClient` interface. |
| **3.x** | `ReactiveVaultTemplate`, reactive KV/Transit operations, WebClient callbacks | Use the template API; **do not import** `org.springframework.vault.client.ReactiveVaultClient` from 4.1. |
| **4.0.x** | Reactive template/operations and WebClient | Still **does not have** the new `ReactiveVaultClient`. |
| **4.1.x and above** | Previous reactive APIs **and** `ReactiveVaultClient` | New fluent client introduced in **4.1**, adding constructors/integrations using this client. |

Spring Vault **4.1 GA was released on 2026-06-10**. Therefore, when a project uses Spring Boot/Spring Cloud Vault, verify the **actual resolved dependency** rather than assuming code compiles just because you read the latest Javadoc.

To check in Gradle:

~~~powershell
# Run only in a Gradle project; command inspects resolved dependencies.
./gradlew dependencyInsight --dependency spring-vault-core --configuration runtimeClasspath
~~~

Or in Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.vault:spring-vault-core
~~~

Do not upgrade `spring-vault-core` alone to 4.1 just to use the new interface when the system's Spring Boot/Spring Cloud Vault is incompatible. Check the BOM, Spring Framework/WebFlux, Reactor, Jackson, starters, and the release's compatibility matrix. If the application must stay on Spring Vault 3.x/4.0, use `ReactiveVaultTemplate` and the existing `WebClient` callbacks.

### 2.1. Comparing Four Options

| Component | Nature | Best suited when |
|---|---|---|
| `VaultTemplate` | **Synchronous** template | Servlet/batch apps or regular blocking code. |
| `ReactiveVaultTemplate` | High-level reactive operations with session/token support | Standard KV read/write, Transit, or common domain APIs in WebFlux; minimal HTTP boilerplate. |
| `WebClient` | General-purpose reactive HTTP client | Low-level HTTP control needed; you manage Vault URIs, tokens, headers, and errors yourself. |
| `ReactiveVaultClient` (**4.1+**) | Fluent reactive HTTP client for Vault, built on WebClient | Calling specialized Vault endpoints with request/response control while keeping Vault endpoint, token, and namespace handling. |

Layered diagram:

~~~mermaid
flowchart TD
    A[Java Application] --> B{Need?}
    B -- Standard CRUD/Transit --> C[ReactiveVaultTemplate]
    B -- Custom Vault API --> D[ReactiveVaultClient 4.1+]
    B -- Spring Vault 3.x/4.0 --> E[ReactiveVaultTemplate / WebClient callback]
    C --> F[ReactiveSessionManager / VaultTokenSupplier]
    D --> G[Token per request or SessionManager]
    E --> F
    F --> H[WebClient / HTTP connector]
    G --> H
    H --> I[Vault HTTPS API]
~~~

## 3. Core APIs of ReactiveVaultClient 4.1+

Standard package:

~~~java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;
~~~

The interface provides fluent HTTP methods `get()`, `post()`, `put()`, `delete()`, `method(HttpMethod)`; request-building methods such as `path(...)`, `token(VaultToken)`, `namespace(String)`, `header(...)`, and `bodyValue(...)`; and response-retrieval methods such as `retrieve().body()`, `bodyToMono(Type.class)`, `bodyToFlux(Type.class)`, `toEntity(...)`, `exchangeToMono(...)`, or `exchangeToFlux(...)`.

| Group | Representative APIs | Behavior |
|---|---|---|
| Creation | `create()`, `create(String)`, `create(VaultEndpoint)`, `builder()`, `builder(WebClient)` | Creates a client or wraps a pre-configured WebClient. |
| Endpoint | `builder().endpoint(VaultEndpoint)` | Scopes relative paths to the configured Vault server. |
| HTTP verbs | `get()`, `post()`, `put()`, `delete()` | Starts building a request; does not perform network I/O immediately. |
| Path | `path("kv-app/data/payments/config")` | Relative **Vault API** path; do not prepend scheme/host. |
| Authentication | `token(VaultToken)` | Attaches a Vault client token to a specific request. |
| Namespace | `namespace("team/payments")` | Attaches a Vault namespace when using Vault Enterprise namespaces. |
| Body | `bodyValue(Map.of(...))`, `body(publisher, Type.class)` | Writes JSON or payload from a reactive publisher. |
| Response | `retrieve().body()` | Returns `Mono<VaultResponse>`. |
| Custom response | `retrieve().bodyToMono(...)`, `exchangeToMono(...)` | Controls return type, HTTP status handling, and mapping. |
| Errors | `retrieve().onStatus(...)` | Customizes handling for specific HTTP codes; by default 4xx/5xx errors become error signals. |

Unlike `WebClient.get().uri(...)`, the new client uses `path(...)` to locate Vault resources. When building the client with a `VaultEndpoint`, **the path does not need the `/v1` prefix**; the client layer constructs the API path accordingly. Examples:

| Purpose | Actual Vault HTTP API | Path passed to ReactiveVaultClient |
|---|---|---|
| Read KV v2 | `GET /v1/kv-app/data/payments/config` | `kv-app/data/payments/config` |
| Read KV v2 metadata | `GET /v1/kv-app/metadata/payments/config` | `kv-app/metadata/payments/config` |
| Transit encrypt | `POST /v1/transit/encrypt/payments-key` | `transit/encrypt/payments-key` |
| AppRole login | `POST /v1/auth/approle/login` | `auth/approle/login` |

**Difference from Template KV v2:** when calling `ReactiveVaultTemplate.opsForVersionedKeyValue("kv-app").get("payments/config")`, the library inserts `data/` automatically. With HTTP-level `ReactiveVaultClient`, **you must explicitly include `data/` or `metadata/`**.

## 4. Creating a Client with Endpoint, TLS, and WebClient

Concise client creation assuming the Vault server presents a TLS certificate trusted by the JVM:

~~~java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;

ReactiveVaultClient client = ReactiveVaultClient.create(
        VaultEndpoint.create("vault.example.internal", 8200));
~~~

`VaultEndpoint.create(host, port)` creates an **HTTPS** endpoint. For other URLs such as a reverse proxy with a base path or custom scheme, use `VaultEndpoint.from(...)` and verify the resolved path. Never disable TLS server verification or hostname verification.

In Spring Boot, you can configure a bean when **managing the client yourself**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;

@Configuration(proxyBeanMethods = false)
class VaultReactiveHttpConfiguration {

    @Bean
    ReactiveVaultClient reactiveVaultClient() {
        return ReactiveVaultClient.builder()
                .endpoint(VaultEndpoint.create("vault.example.internal", 8200))
                .build();
    }
}
~~~

**Auto-configuration note:** `AbstractReactiveVaultConfiguration` in Spring Vault 4.1 may create `ReactiveVaultClient` alongside `ReactiveVaultTemplate`. Do not define a duplicate bean when the framework configuration or Spring Cloud Vault already provides one. The client above is purely the HTTP transport; it does not log in to Vault on its own and does not hold a token to read protected secrets.

To customize connection pools, timeouts, or SSL, configure WebFlux's `ClientHttpConnector` or use:

~~~java
ReactiveVaultClient client = ReactiveVaultClient.builder()
        .endpoint(VaultEndpoint.create("vault.example.internal", 8200))
        .configureWebClient(webClientBuilder -> {
            // Add approved filters/codecs/timeouts.
            // Never log Authorization or X-Vault-Token.
        })
        .build();
~~~

`builder(WebClient)` also lets you reuse a `WebClient` configured elsewhere. When doing so, verify the `WebClient` has codecs for `String`, `byte[]`, and JSON, and that request URIs actually point to Vault. A client without an endpoint requires absolute URIs; configure an explicit endpoint to avoid targeting the wrong server.

## 5. Reading KV v2 with ReactiveVaultClient

Suppose the Vault KV v2 mount is `kv-app` and the key path is `payments/config`, with a Vault response like:

~~~json
{
  "data": {
    "data": {
      "mode": "demo",
      "region": "test"
    },
    "metadata": {
      "version": 3
    }
  }
}
~~~

Here the outer `data` object is the KV v2 wrapper, while `data.data` contains the secret key/value pairs. With `ReactiveVaultClient`, write a non-blocking method returning a publisher:

~~~java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

class Kv2RawReader {

    private final ReactiveVaultClient client;

    Kv2RawReader(ReactiveVaultClient client) {
        this.client = client;
    }

    // vaultToken here is only the credential for the current request.
    // In production obtain it from ReactiveSessionManager, see section 7.
    Mono<VaultResponse> readConfig(VaultToken vaultToken) {
        return client.get()
                .path("kv-app/data/payments/config")
                .token(vaultToken)
                .retrieve()
                .body()
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Vault returned no body")));
    }
}
~~~

**Never call `block()` inside a WebFlux controller or event-loop scheduler.** Return `Mono` to the caller and compose with `map`, `flatMap`, and `switchIfEmpty`. A `Mono.empty()` can represent an empty body or missing data depending on client/endpoint status handling; do not conflate it with "authorized but empty secret". `403` should propagate as an error signal and be handled separately.

Example processing the received payload:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;

Mono<String> loadRegion(VaultToken token) {
    return readConfig(token).flatMap(response -> {
        Map<String, Object> root = response.getData();
        if (root == null || !(root.get("data") instanceof Map<?, ?> secret)) {
            return Mono.error(new IllegalStateException(
                    "Invalid KV v2 response shape"));
        }
        Object region = secret.get("region");
        if (!(region instanceof String value) || value.isBlank()) {
            return Mono.error(new IllegalStateException(
                    "Required region is absent"));
        }
        return Mono.just(value);
    });
}
~~~

This snippet demonstrates reading only; do not expose sensitive secret values in HTTP responses or logs. For applications primarily working with KV v2, `ReactiveVaultTemplate` in section 8 handles the wrapper and versioned APIs more cleanly.

## 6. Sending HTTP Bodies: Transit Encryption

When using the Vault Transit secrets engine, a client can ask Vault to encrypt data using a Vault-managed key. Illustrative endpoint:

~~~http
POST /v1/transit/encrypt/payments-key
Content-Type: application/json
X-Vault-Token: <authorized-token>

{"plaintext":"ZGVtby1wYXlsb2Fk"}
~~~

Per the Transit API, the `plaintext` field must be **Base64-encoded** before sending; this is a payload encoding rule, **not a security layer replacing Transit/TLS**. The resulting ciphertext typically appears under `data.ciphertext`, such as a string prefixed with `vault:v1:...`.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

public final class TransitRawClient {

    private final ReactiveVaultClient client;

    public TransitRawClient(ReactiveVaultClient client) {
        this.client = client;
    }

    public Mono<String> encryptDemo(VaultToken token) {
        String plaintext = Base64.getEncoder().encodeToString(
                "demo-payload".getBytes(StandardCharsets.UTF_8));

        return client.post()
                .path("transit/encrypt/payments-key")
                .token(token)
                .bodyValue(Map.of("plaintext", plaintext))
                .retrieve()
                .body()
                .flatMap(response -> {
                    Map<String, Object> data = response.getData();
                    if (data == null ||
                            !(data.get("ciphertext") instanceof String ciphertext)) {
                        return Mono.error(new IllegalStateException(
                                "Transit response does not contain ciphertext"));
                    }
                    return Mono.just(ciphertext);
                });
    }
}
~~~

The Vault policy must grant the `update` capability on `transit/encrypt/payments-key`. The code above uses a demo string; in production, define retention rules for plaintext/ciphertext, payload size limits, context/associated data if needed, and never log sensitive inputs/outputs. For standard Transit needs, `ReactiveVaultTemplate.opsForTransit()` reduces HTTP and type-mapping boilerplate.

### 6.1. Publisher-Returning Methods

| API | Return value | When to use |
|---|---|---|
| `retrieve().body()` | `Mono<VaultResponse>` | Standard Vault JSON responses |
| `retrieve().bodyToMono(MyDto.class)` | `Mono<MyDto>` | Dedicated DTO for the endpoint's response |
| `retrieve().bodyToFlux(MyDto.class)` | `Flux<MyDto>` | Endpoint returns a list/stream; do not assume every Vault endpoint streams |
| `retrieve().toEntity(MyDto.class)` | `Mono<ResponseEntity<MyDto>>` | Need status/headers alongside the body |
| `retrieve().toBodilessEntity()` | `Mono<ResponseEntity<Void>>` | Request only cares about success, e.g., DELETE |
| `exchangeToMono(response -> ...)` | `Mono<T>` | Custom handling per HTTP status or content type |
| `exchangeToFlux(response -> ...)` | `Flux<T>` | Direct access to `ClientResponse` and contract-based stream decoding |

`retrieve()` only transitions to the response-reading phase; **you must invoke a terminal method** such as `body()` or `toBodilessEntity()` and subscribe to the publisher for an actual request to fire. Never call `subscribe()` manually inside a service returning `Mono`, as that breaks caller control over the request lifecycle.

## 7. Workload Authentication with ReactiveSessionManager

`ReactiveVaultClient` is an HTTP client providing per-request `token(VaultToken)`; **it does not issue, renew, or re-login Vault tokens on its own** just because it was created with `ReactiveVaultClient.create(...)`.

In applications using Kubernetes auth, AppRole, AWS, or other auth methods, let `VaultTokenSupplier`/`ReactiveSessionManager` handle token acquisition. `ReactiveLifecycleAwareSessionManager` is an implementation that manages tokens, including renewal, re-login, and revocation as supported by the token type. For Kubernetes, the JWT credential must be re-read from the projected ServiceAccount token file when a fresh login is needed.

A service can inject the `ReactiveSessionManager` bean created by Spring Vault configuration and combine it with the fluent client:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

@Service
public final class PaymentsVaultGateway {

    private final ReactiveVaultClient client;
    private final ReactiveSessionManager sessions;

    public PaymentsVaultGateway(
            ReactiveVaultClient client,
            ReactiveSessionManager sessions) {
        this.client = client;
        this.sessions = sessions;
    }

    public Mono<VaultResponse> readPaymentsConfig() {
        return Mono.defer(() -> sessions.getSessionToken()
                .flatMap(token -> client.get()
                        .path("kv-app/data/payments/config")
                        .token(token)
                        .retrieve()
                        .body()))
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Secret or token unavailable")));
    }
}
~~~

**Key points in this example:**

1. `sessions.getSessionToken()` returns `Mono<VaultToken>`; the service does not hold a long-lived token string or perform logins per request.
2. `Mono.defer(...)` defers token retrieval until a subscriber triggers execution. SessionManager decides whether to reuse a valid token or obtain a new one.
3. `.token(token)` attaches the retrieved token **for that specific request**. Never set a fixed `defaultHeader("X-Vault-Token", "...")` when the workload needs renewal/re-login.
4. `switchIfEmpty` reflects application policy: here a missing token or empty body is treated as an error. If the product permits an optional secret, handle absence intentionally rather than masking ACL errors.

**Assumption boundary:** Spring configuration must already provide `ReactiveSessionManager` and `ReactiveVaultClient` for the proper instance/endpoint; this service snippet does not configure Kubernetes or AppRole credentials itself. With Spring Cloud Vault or `AbstractReactiveVaultConfiguration`, check your version's configuration before adding manual beans.

### 7.1. Namespaces and Vault Policies

If Vault Enterprise uses namespaces, specify the namespace per request:

~~~java
return client.get()
        .path("kv-app/data/payments/config")
        .namespace("team/payments")
        .token(token)
        .retrieve()
        .body();
~~~

This illustrative snippet sits **inside a method returning `Mono<VaultResponse>`** where `client` and `token` are already available. The namespace must match the Vault organization, role, and issued token. Never assume adding a namespace header expands a token's permissions.

Example least-privilege policy for reading KV v2 and Transit encryption:

~~~hcl
path "kv-app/data/payments/config" {
  capabilities = ["read"]
}

path "transit/encrypt/payments-key" {
  capabilities = ["update"]
}
~~~

In KV v2, `read` applies to the `data/` endpoint; in Transit encryption, `update` grants permission to invoke the encrypt endpoint. Permissions must bind to the Vault token obtained via workload authentication. Never grant broad wildcards or admin permissions just to run an example.

### 7.2. Difference Between Tokens, Leases, and Secret Values

A Vault client token has its own TTL/renewability; database credentials or PKI certificates have their own **lease/certificate lifecycles**; KV v2 has **version history**. `ReactiveSessionManager` renewing or re-logging in a Vault token **does not automatically refresh** API keys or database connection pools already held by the application. If a secret requires rotation, the application layer must re-fetch and push the new secret to consumers.

## 8. When to Prefer ReactiveVaultTemplate

`ReactiveVaultTemplate` existed **before 4.1** and remains a strong choice when an application uses standard domain operations. Starting in Spring Vault 4.1, you can construct the template from `ReactiveVaultClient` and `VaultTokenSupplier`. The relevant two-argument constructor is:

~~~java
// Spring Vault 4.1+, fragment illustrating wiring when client
// and sessionManager are fully configured.
ReactiveVaultTemplate template =
        new ReactiveVaultTemplate(client, sessionManager);
~~~

Here `sessionManager` implements `VaultTokenSupplier` (for example, `ReactiveSessionManager`), allowing the template to acquire Vault tokens for authenticated requests. The `new ReactiveVaultTemplate(client)` constructor **does not use a `VaultTokenSupplier`**, fitting architectures where a Vault Agent authenticates on the application's behalf; do not use that constructor when the app must authenticate to Vault itself without an auth proxy.

Reading KV v2 via the high-level API:

~~~java
import org.springframework.vault.core.ReactiveVaultOperations;
import reactor.core.publisher.Mono;

class ReactiveKvService {

    private final ReactiveVaultOperations vault;

    ReactiveKvService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<?> readConfig() {
        return vault.opsForVersionedKeyValue("kv-app")
                .get("payments/config")
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("KV secret not found")));
    }
}
~~~

Do not add `data/` to the key path when calling `opsForVersionedKeyValue`: the template understands the mount and API version. Returned data may be a versioned/domain wrapper object, so the example uses `Mono<?>` to highlight the difference from HTTP-level `VaultResponse`. In production code, use the exact API/version type and check metadata/version when CAS is required.

Operations such as `opsForTransit()`, `opsForSys()`, `read()`, `write()`, and `list()` also have reactive variants. Choose the template to benefit from built-in data types and validation; choose `ReactiveVaultClient` when targeting specialized endpoints or needing exact HTTP request control.

### 8.1. If You Are Using Spring Vault 3.x or 4.0

Do not write:

~~~java
// DOES NOT compile on Spring Vault before 4.1
ReactiveVaultClient client = ReactiveVaultClient.create();
~~~

Instead, use `ReactiveVaultTemplate` with a version-appropriate session and client connector, or the `doWithSession(webClient -> ...)` callback for authenticated requests:

~~~java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

Mono<VaultResponse> readRaw(ReactiveVaultOperations vault) {
    return vault.doWithSession(webClient -> webClient.get()
            .uri("kv-app/data/payments/config")
            .retrieve()
            .bodyToMono(VaultResponse.class));
}
~~~

This callback example is **for architectures using `WebClient` from the template**; exact syntax and URI resolution depend on your `ReactiveVaultTemplate` setup. The `doWithSession` callback provides the session context; do not manually add token headers or pass external non-Vault URLs. If even lower-level control is needed, use a configured `WebClient` directly, while ensuring you handle tokens, TLS, namespaces, URIs, and errors properly.

## 9. HTTP and Reactor Errors: Distinguishing 404, 403, and Network Failures

`ReactiveVaultClient.retrieve()` handles HTTP status codes according to the client's contract:

| Scenario | Typical behavior | Handling approach |
|---|---|---|
| HTTP 2xx with valid JSON | `Mono<VaultResponse>` with payload | Validate schema/required fields; never print secrets |
| HTTP 204 or empty body | Publisher may complete with no body | For DELETE use `toBodilessEntity()`; do not force JSON body |
| HTTP 404 | Emits an error signal by default from HTTP status | Convert to `Mono.empty()` only when **business rules** deem absence valid |
| HTTP 401 / 403 | Invalid/expired token or insufficient policy depending on request | Verify Vault auth method, session token, policy, and endpoint; do not request broader permissions |
| HTTP 429 or 5xx | Vault rate-limited or transient outage | Bounded retry when idempotent, using backoff/jitter/deadline |
| TLS/DNS/connection timeout | HTTP exchange does not complete | Inspect CA, TLS, address, network policy, timeouts; do not treat as missing secret |
| Malformed JSON or missing field | Deserialization/validation failure | Reject data usage; distinguish KV v1 from KV v2 response shapes |

Per Spring Vault 4.1 Javadoc, status errors from requests are represented by exceptions extending `VaultClientResponseException`. When handling errors, keep a clear distinction between a KV read returning `403` due to policy and `auth/kubernetes/login` returning `403` due to authentication: same HTTP status, different root cause.

### 9.1. Converting 404 to Empty Only When Permitted

~~~java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultClientResponseException;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

Mono<VaultResponse> findOptionalSecret(
        ReactiveVaultClient client, VaultToken token) {

    return client.get()
            .path("kv-app/data/payments/optional")
            .token(token)
            .retrieve()
            .body()
            .onErrorResume(VaultClientResponseException.class, ex ->
                    ex.getStatusCode().value() == 404
                            ? Mono.empty()
                            : Mono.error(ex));
}
~~~

This snippet establishes a policy **only for optional secrets**. For mandatory passwords or credentials, `404` must produce a clear error rather than an empty value. Never catch `VaultClientResponseException` and always return `Mono.empty()`: that hides `403`, `500`, and TLS failures.

### 9.2. When Deeper Response Inspection Is Needed

`exchangeToMono(...)` receives `ClientResponse` and lets you decide how to decode it. Example:

~~~java
Mono<VaultResponse> response = client.get()
        .path("kv-app/data/payments/config")
        .token(token)
        .exchangeToMono(http -> {
            if (http.statusCode().is2xxSuccessful()) {
                return http.bodyToMono(VaultResponse.class);
            }
            return http.createError();
        });
~~~

Here `client` and `token` are variables already present in the enclosing method. If the callback inspects an error response directly, it must consume or release the body per WebClient contract. Once the publisher completes, WebClient releases unused body buffers; do not retain references to `ClientResponse` or buffers beyond the publisher lifecycle.

### 9.3. Safe Retries in Reactive Systems

Example bounding time and retries **only for idempotent reads**, after verifying the failure is transient:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<VaultResponse> guardedRead = findOptionalSecret(client, token)
        .timeout(Duration.ofSeconds(3))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error -> isTransientNetworkOrServerError(error)));
~~~

`isTransientNetworkOrServerError` is an **application-defined error classifier**; this example cannot be copied and run without defining it. It should match only transient network errors or appropriate HTTP 429/5xx codes; never retry `403`, bad credentials, or format errors. Enforce an overall deadline, not only a per-attempt timeout, when strict SLAs apply. Never automatically retry KV writes, PKI certificate issuance, or other side-effecting calls without verified idempotency and server-state checks.

## 10. True Reactivity: Subscription, Concurrency, and Backpressure

Merely using `Mono` does not guarantee non-blocking execution if code calls `block()` or runs synchronous JDBC/file I/O on the event-loop.

**Core rules:**

1. **Cold publishers:** an HTTP request typically runs only upon subscription; each re-subscription can trigger a new request. Do not call `subscribe()` inside a service while also returning the publisher to a controller, or you risk duplicate requests.
2. **Do not block the event-loop:** avoid `block()`, `Thread.sleep()`, slow file/keystore reads, or synchronous JDBC libraries inside `map`/`flatMap`.
3. **Tokens are not a secret cache:** `ReactiveSessionManager` manages session tokens, whereas application KV caches have their own lifetimes and refresh strategies.
4. **Limit concurrent requests:** when reading multiple KV keys, use `flatMap` concurrency limits, timeouts, and rate limiting. Do not launch thousands of concurrent requests while Vault is overloaded.
5. **Classify retries:** never retry "all exceptions", especially authorization failures or side-effecting requests.
6. **Watch tracing/logging:** WebClient filters, HTTP wire logs, and Reactor hooks can accidentally capture tokens, KV/Transit payloads, and certificate material. Always redact `X-Vault-Token`, `Authorization`, and sensitive request bodies.

Example reading an **application-approved** list of paths:

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

List<String> allowedPaths = List.of(
        "kv-app/data/payments/config",
        "kv-app/data/payments/features",
        "kv-app/data/payments/limits");

Flux<VaultResponse> stream = Flux.fromIterable(allowedPaths)
        .flatMap(path -> sessions.getSessionToken().flatMap(token ->
                client.get()
                        .path(path)
                        .token(token)
                        .retrieve()
                        .body()), 3);
~~~

This example is a **fragment inside a service with `sessions` and `client` already configured**, bounded to concurrency `3`. The path list must be an **application-managed allowlist**, never arbitrary paths taken directly from untrusted requests. When passing dynamic values into URI templates, check `WebClient` URL-encoding rules (especially for `/`) and verify the actual URI in HTTP mock tests.

## 11. Security When Using the Fluent HTTP API

The fluent client grants greater HTTP control than the template, so the application also assumes more responsibility:

| Risk | Preventive measure |
|---|---|
| Hardcoded/frozen token | Fetch token at request time via `ReactiveSessionManager`; never store tokens in source code |
| Escaping endpoint scope | Initialize with `VaultEndpoint`; prefer relative `path(...)` over allowed paths |
| Sending tokens to unintended hosts | **Never** construct an absolute `URI` from untrusted input; `uri(URI)` can target an absolute URL outside the endpoint |
| Wrong KV v2 API path | Use `data/` for reading/writing data, `metadata/` for metadata; prefer the versioned KV v2 template when possible |
| Wrong namespace | Attach namespaces only from verified config aligned with workload policies |
| Disabling TLS | Use HTTPS, proper CA truststore, hostname verification, and client certs if using mTLS |
| Log leakage | Redact tokens, Authorization headers, Vault response data, and sensitive credentials/ciphertexts |
| Over-privileged policies | Grant Vault capabilities only on exact mounts/keys or Transit keys |
| Dangerous retries | Retry only transient errors when requests are idempotent or deduplicated |

**Warning on absolute URIs:** `ReactiveVaultClient.PathSpec.uri(URI)` Javadoc allows passing a prebuilt `URI`; an absolute URI may be used as-is. If Vault tokens are attached to a user-supplied URL, tokens could be sent to an external host. Never expose an endpoint like `/vault/proxy?url=...` and pass that URL into an authenticated client. Define fixed Vault API paths and strictly validate any variable inputs.

## 12. Testing ReactiveVaultClient Without a Vault Server

You can use `WebClient` with a mock `ExchangeFunction`. The test runs the **real client** while intercepting HTTP at the network boundary, asserting paths/headers and decoding responses with `StepVerifier`.

### 12.1. Testing a Successful KV v2 Read

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveVaultClientTest {

    @Test
    void readsKvV2WithExpectedEndpointAndFakeToken() {
        AtomicReference<ClientRequest> observed = new AtomicReference<>();

        ExchangeFunction fakeHttp = request -> {
            observed.set(request);
            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .header(HttpHeaders.CONTENT_TYPE,
                            MediaType.APPLICATION_JSON_VALUE)
                    .body("""
                        {
                          "data": {
                            "data": {"region": "test"},
                            "metadata": {"version": 3}
                          }
                        }
                        """)
                    .build());
        };

        WebClient webClient = WebClient.builder()
                .exchangeFunction(fakeHttp)
                .build();

        ReactiveVaultClient client = ReactiveVaultClient
                .builder(webClient)
                .endpoint(VaultEndpoint.create("vault.test.invalid", 8200))
                .build();

        Mono<VaultResponse> result = client.get()
                .path("kv-app/data/payments/config")
                .token(VaultToken.of("fake-test-token"))
                .retrieve()
                .body();

        // Not yet subscribed: no HTTP exchange has occurred.
        assertNull(observed.get());

        StepVerifier.create(result)
                .assertNext(response -> {
                    assertNotNull(response.getData());
                    Object secret = response.getData().get("data");
                    assertTrue(secret instanceof Map<?, ?>);
                    assertEquals("test", ((Map<?, ?>) secret).get("region"));
                })
                .verifyComplete();

        assertNotNull(observed.get());
        assertEquals(HttpMethod.GET, observed.get().method());
        assertEquals("/v1/kv-app/data/payments/config",
                observed.get().url().getPath());
        assertEquals("fake-test-token",
                observed.get().headers().getFirst("X-Vault-Token"));
    }
}
~~~

`fake-test-token` is a **dummy token** for testing only. Never assert or log real tokens as static strings in real environments. This test also proves that requests only fire upon subscription; without a terminal publisher operation and subscription, Vault receives no request.

### 12.2. Testing 403 Errors

Use the same `ExchangeFunction` pattern to return error status codes. Short example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultClientResponseException;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveVaultClientForbiddenTest {

    @Test
    void returnsErrorWhenVaultDeniesRequest() {
        WebClient webClient = WebClient.builder()
                .exchangeFunction(request -> Mono.just(
                        ClientResponse.create(HttpStatus.FORBIDDEN)
                                .body("{\"errors\":[\"permission denied\"]}")
                                .build()))
                .build();

        ReactiveVaultClient client = ReactiveVaultClient
                .builder(webClient)
                .endpoint(VaultEndpoint.create("vault.test.invalid", 8200))
                .build();

        StepVerifier.create(client.get()
                        .path("kv-app/data/payments/config")
                        .token(VaultToken.of("fake-denied-token"))
                        .retrieve()
                        .body())
                .expectError(VaultClientResponseException.class)
                .verify();
    }
}
~~~

This test only verifies **client behavior when Vault returns 403**; it does not prove that a real-world Vault policy blocks the workload properly. Run integration tests with dedicated roles/policies against a test Vault server to verify actual authorization.

### 12.3. Integration Test Suite Coverage

| Case | How to test | Expected outcome |
|---|---|---|
| KV v2 readable | Vault dev/Testcontainers, role with `read` on one key | `Mono` returns expected wrapper/metadata |
| KV v2 404 | Read non-existent test key | App policy distinguishes missing from unauthorized |
| KV v2 403 | Token lacks `read` on another key | Error signal; never masked as empty data |
| Token expiration | Short-TTL role, active session manager | Re-login/renewal per lifecycle; no static token retained |
| Transit encryption | Role with `update` on exact Transit key | Valid ciphertext; encrypt/decrypt matches contract |
| Timeout/5xx | Simulate Vault outage in lab | Deadline, backoff, and alerts trigger; no infinite retry |
| Endpoint scope | Mock an absolute URI pointing to another host | Test rejects disallowed paths, preventing token leakage |
| Multi-subscription | Subscribe to publisher twice | Request count reflects two executions unless explicitly cached |
| Shutdown/Pod restart | Establish a new session | Workload re-authenticates safely using current credentials |

An HTTP mock or unit test **cannot substitute** for verifying TLS configuration, roles, namespaces, policies, and Vault server compatibility. Conversely, integration tests should never use production credentials; create isolated test secrets and policies and clean them up afterward.

## 13. Common Errors and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot resolve symbol ReactiveVaultClient` | Using `spring-vault-core` earlier than 4.1 or wrong package | Run dependencyInsight; use `ReactiveVaultTemplate` in older versions |
| `NoClassDefFoundError` at startup | Mixing newer Spring Vault with incompatible Spring Framework/WebFlux | Align BOM/starters and inspect dependency tree |
| HTTP 404 for KV v2 | Using `kv-app/payments/config` instead of `kv-app/data/payments/config` or wrong mount | Fix KV v2 path; use versioned template to avoid mistakes |
| HTTP 403 with token attached | Expired token or Vault policy lacks endpoint permission | Inspect auth/TTL/ACL; distinguish login failure from resource authorization |
| Request hits wrong host or `/v1/v1/...` | Bad URL/prefix concatenation or absolute URI | Use `VaultEndpoint` and relative `path(...)`; verify URI in mocks |
| No request executes | Forgot to subscribe to publisher or only called `retrieve()` | Return `Mono` to caller and call terminal `body()`/`toBodilessEntity()` |
| Event-loop blocked | Calling `block()` or blocking file/JDBC calls in the pipeline | Keep operations non-blocking; offload mandatory blocking I/O to dedicated scheduler |
| Stale token still sent | Hardcoded `defaultHeader("X-Vault-Token", ... )` | Fetch token via `ReactiveSessionManager` per request |
| TLS handshake error | Wrong truststore/CA, hostname, client certificate, or TLS proxy | Fix trust and connector; never disable TLS verification |
| JSON parse error | Mock schema mismatch, missing codec, or unexpected Vault response shape | Configure Jackson codec and verify response contract |
| Retries amplify Vault load | Retrying every error or unbounded concurrency | Bound requests and retry only transient, idempotent operations |

## 14. Practice Exercises and Checklist

**Exercise A — Version-based selection:** Check your project's `spring-vault-core` version. If lower than 4.1, implement KV v2 reading with `ReactiveVaultTemplate`; if 4.1+, also implement `ReactiveVaultClient.get().path(...).retrieve().body()`.

**Exercise B — KV v2:** Mock GET `/v1/kv-app/data/payments/config` with a 200 response containing `data.data`; use `StepVerifier` to verify a non-sensitive value and completion. Repeat with 404 and 403, distinguishing the outcomes.

**Exercise C — Transit:** Mock POST `/v1/transit/encrypt/payments-key`; verify the JSON body contains a Base64 `plaintext` field and the reply has `data.ciphertext`. Never use real plaintext in fixtures.

**Exercise D — Token lifecycle:** Run a Vault lab with workload auth, wire `ReactiveSessionManager` and the client via `flatMap`. Use a short-TTL role in tests to observe renewal or re-login, confirming no token is hardcoded in beans.

**Exercise E — Network failures:** Mock HTTP 503/timeout and apply bounded `retryWhen`. Ensure `403` is not continuously retried and secrets are never logged on errors.

Acceptance criteria:

- [ ] Checked version/BOM; not calling `ReactiveVaultClient` on Spring Vault prior to 4.1.
- [ ] HTTP client configured with HTTPS `VaultEndpoint` and policy-compliant connector/TLS.
- [ ] Requests use exact relative Vault API paths; KV v2 includes `data/` when using the low-level client.
- [ ] Tokens come from workload/session manager with managed TTL and re-login.
- [ ] No `block()` on the event-loop; publishers use terminal operations and proper subscribers.
- [ ] `404`, `403`, timeouts, `5xx`, and malformed responses are classified distinctly.
- [ ] Retries are bounded and used only when safe; concurrency is controlled.
- [ ] Tokens, JWTs, SecretIDs, Transit payloads, and PKI private keys never appear in source/logs/traces.
- [ ] Covered by HTTP mock + `StepVerifier` unit tests and isolated Vault integration tests.

## 15. Summary

**`ReactiveVaultClient` is the new fluent reactive HTTP API introduced in Spring Vault 4.1**, built on `WebClient`, providing HTTP operations, Vault endpoints, tokens, namespaces, and `Mono`/`Flux` responses. In Spring Vault releases prior to 4.1, applications can still work non-blockingly with Vault through `ReactiveVaultTemplate` or appropriate `WebClient` callbacks.

To use it correctly in Java production systems: verify your actual version, configure Vault endpoints and TLS securely, supply tokens through `ReactiveSessionManager`, use accurate KV v2/Transit paths, keep pipelines non-blocking, and test both success and error paths. When logic only needs standard KV/Transit operations, `ReactiveVaultTemplate` is usually more concise; when precise control over custom HTTP endpoints is required, `ReactiveVaultClient` in 4.1+ offers clear configurability.

## References

- Spring Vault 4.1 API — [`ReactiveVaultClient`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html), introduced in 4.1.
- Spring Vault 4.1 API — [`ReactiveVaultClient.Builder`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.Builder.html).
- Spring Vault 4.1 API — [`ReactiveVaultClient.ResponseSpec`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.ResponseSpec.html).
- Spring Vault Reference — [Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html).
- Spring Vault Reference — [Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).
- Spring Vault 4.1 API — [`ReactiveVaultTemplate`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html) and [`ReactiveVaultOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html).
- Spring Vault 4.1 API — [`ReactiveSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveSessionManager.html) and [`ReactiveLifecycleAwareSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html).
- Spring Blog — [Spring Vault 4.1 Generally Available (2026-06-10)](https://spring.io/blog/2026/06/10/spring-vault-4-1-available/).
- Project Reactor — [Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html).
- HashiCorp Vault — [KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2) and [Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit).
