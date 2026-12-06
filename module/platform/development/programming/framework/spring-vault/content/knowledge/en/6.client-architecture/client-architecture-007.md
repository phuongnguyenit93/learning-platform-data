# RestClient-Based VaultClient Starting in Spring Vault 4.1

In **Spring Vault 4.1**, `VaultClient` provides a *fluent*, **synchronous** way to access the **HashiCorp Vault HTTP API**, built on Spring Framework's `RestClient`. It sits between a general-purpose HTTP client and `VaultTemplate`: applications can control the HTTP method, path, headers, request body, and Vault-structured response without assembling full URLs and headers manually with plain `RestClient`.

This topic belongs to the **Client Architecture** chapter of **SPRING_VAULT**. When a Java application uses Vault to read KV secrets, encrypt via Transit, issue PKI certificates, or manage tokens and leases, understanding `VaultClient` helps you pick the right abstraction level and establish clear boundaries among **sending HTTP requests**, **workload authentication**, **Vault authorization**, and **each secrets engine's API**.

After this lesson, you can:

- Explain the `RestClient → VaultClient → VaultTemplate` relationship and compare it with reactive APIs.
- Create a `VaultClient` with the appropriate endpoint, HTTP request factory, and namespace.
- Write `GET` and `POST` calls using `path(...)`, `token(...)`, `body(...)`, `retrieve()`, and response-retrieval methods.
- Understand why `retrieve()` does not send the request until a terminal operation is invoked.
- Combine `VaultClient` with `VaultTemplate` and `SessionManager` to manage tokens across the workload lifecycle.
- Distinguish HTTP errors, decoding errors, missing-data cases, policy denials, and connection failures.
- Design integration tests, timeout/TLS settings, logging, and safe retries when accessing Vault.

> **Version scope:** The `VaultClient` API was introduced in **Spring Vault 4.1**. The code samples below target the **4.1.x** line; verify your project's BOM and Javadoc if using the 3.x or 4.0 branch.

## 1. Why did Spring Vault add VaultClient?

Previously, applications wanting HTTP-level Vault access typically had to configure `RestTemplate`/`RestClient` directly along with custom URL, token, namespace, and response conversion logic. `VaultTemplate` already handled much of that, yet targeted **high-level operations**. For specialized endpoints lacking an operation wrapper, a client closer to HTTP was still needed.

`VaultClient` strikes a balance:

1. Familiar *fluent* API from `RestClient`: choose HTTP method, path, headers, body, then retrieve the response.
2. **Vault-aware context**: works directly with `VaultEndpoint`/`VaultEndpointProvider`, `VaultToken`, namespaces, and `VaultResponse`.
3. **Customizable transport** via request factories, default headers, or `RestClient.Builder`.
4. Serves as the foundation `VaultTemplate` can build upon for higher-level operations.

```mermaid
flowchart TB
    APP["Java service / repository"] --> HIGH["VaultOperations / VaultTemplate"]
    APP --> LOW["VaultClient: Fluent HTTP API"]
    HIGH --> LOW
    LOW --> REST["Spring Framework RestClient"]
    REST --> FACTORY["ClientHttpRequestFactory / HTTP transport"]
    FACTORY --> TLS["DNS + TCP + TLS + HTTP"]
    TLS --> VAULT["HashiCorp Vault"]
    VAULT --> ENGINES["KV, Transit, PKI, token, policy"]
    SM["SessionManager / ClientAuthentication"] --> HIGH
    SM -. "token when app coordinates manually" .-> LOW
```

**Not** every application needs to call `VaultClient` directly. If your needs are covered by `opsForKeyValue(...)`, `opsForTransit()`, or `opsForPki(...)`, `VaultTemplate` usually expresses business logic more concisely. `VaultClient` shines when accessing uncommon Vault endpoints, custom operations, or when direct request/response control is needed.

### Comparison across four API levels

| Criterion | `RestClient` | `VaultClient` | `VaultTemplate` | `ReactiveVaultClient` |
|---|---|---|---|---|
| Model | General synchronous HTTP | Vault-aware synchronous HTTP | High-level synchronous Vault API | Asynchronous/reactive Vault HTTP |
| Requests | Manual URI, headers, body | `get/post/delete`, `path`, `token`, `namespace` | `read/write` and `opsFor...` | Fluent API returning publishers |
| Authentication | Manual headers/tokens | Per-request token helper | Integrates `ClientAuthentication`/`SessionManager` | Token supplied via reactive contract |
| KV v2 paths | Manual construction | Manual API path selection | KV group knows mounts/versions | Manual API path selection |
| Error handling | Spring HTTP exceptions | `VaultClientResponseException` and related exceptions | Mapped through Vault operations layer | Errors in reactive pipeline |
| Best for | Deeply customized HTTP clients | Specialized Vault APIs needing HTTP control | Most standard Vault business flows | Reactive workloads |

Regarding concurrency, once created, a `VaultClient` can be reused across multiple threads. Sharing the same client **does not** mean a Vault token automatically renews; token/session management must be configured separately.

## 2. Creating VaultClient with VaultEndpoint

In Spring Vault 4.1, the simple factory accepts a `VaultEndpoint`:

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

VaultEndpoint endpoint =
    VaultEndpoint.create("vault.service.internal", 8200);
endpoint.setScheme("https");

VaultClient client = VaultClient.create(endpoint);
```

`VaultEndpoint` specifies the **scheme/host/port** to reach Vault. `VaultClient` uses this endpoint as the base for relative `path(...)` calls. It performs no login and grants no capabilities to any token.

In production, `vault.service.internal` should be a stable DNS/service name over HTTPS with a truststore validating the server certificate. In HA Vault deployments, DNS/load balancers typically handle node selection; if using custom discovery, the builder can accept a `VaultEndpointProvider`.

`VaultClient` also provides these factories:

- `VaultClient.create()`: creates a client without a preset endpoint; calls must provide absolute URLs if needed.
- `VaultClient.create(String baseUrl)`: creates a client with a base URL.
- `VaultClient.create(VaultEndpointProvider)`: uses the endpoint supplied by the provider.
- `VaultClient.builder()`: assembles detailed configuration.
- `VaultClient.builder(RestClient)` or `builder(RestTemplate)`: initializes a builder from an existing HTTP client configuration.

**Recommendation:** configure an explicit `VaultEndpoint` so relative-path calls stay bound to the intended Vault server. Strictly validate inputs if using absolute URIs, as they can bypass the default endpoint and send tokens to unintended destinations.

## 3. VaultClient.Builder: configuring HTTP transport

The builder supports these methods:

| Method | Purpose |
|---|---|
| `endpoint(VaultEndpoint)` | Default Vault address |
| `endpoint(VaultEndpointProvider)` | Provider-supplied Vault address |
| `requestFactory(ClientHttpRequestFactory)` | Select/configure HTTP transport |
| `defaultHeader(name, values...)` | Default headers unless overridden per request |
| `defaultNamespace(namespace)` | Default namespace for Vault Enterprise |
| `configureRestClient(consumer)` | Customize the underlying `RestClient.Builder` |
| `uriBuilderFactory(factory)` | Provide a custom URI builder; replaces standard endpoint setup |
| `build()` | Build a `VaultClient` instance |

Java example creating a client with bounded connect/read timeouts. This uses `SimpleClientHttpRequestFactory` for a small lab; production should evaluate pooling, TLS, and concurrency limits under realistic load:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

public final class VaultHttpClientFactory {

    public static VaultClient create() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("vault.service.internal", 8200);
        endpoint.setScheme("https");

        SimpleClientHttpRequestFactory httpFactory =
            new SimpleClientHttpRequestFactory();
        httpFactory.setConnectTimeout(3000);
        httpFactory.setReadTimeout(10000);

        return VaultClient.builder()
            .endpoint(endpoint)
            .requestFactory(httpFactory)
            .build();
    }
}
```

A production client can use Apache Http Components, JDK HttpClient, Reactor Netty, or Jetty depending on classpath dependencies and Spring Vault configuration. Do not assume default `VaultClient` settings provide suitable pool sizes, proxies, and deadlines for every application. When Vault uses an internal CA, configure a truststore on the active transport; per Spring Vault 4.1 documentation, Spring Vault's specialized `SslConfiguration` requires **Apache Http Components** on the classpath.

### Customizing the underlying RestClient

The builder lets you customize `RestClient.Builder` without coupling application code directly to `RestClient` on every Vault call:

```java
VaultClient client = VaultClient.builder()
    .endpoint(endpoint)
    .configureRestClient(rest -> {
        // Apply policy-approved customizers/interceptors.
        // Avoid logging full headers or request bodies.
    })
    .build();
```

In a complete program, declare `endpoint` and `client` in the same scope. In Spring configuration infrastructure, a `VaultClientCustomizer` bean can customize the `VaultClient.Builder` created by Spring Vault:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration
class VaultCustomization {

    @Bean
    VaultClientCustomizer namespaceCustomizer() {
        // Configure namespace only if the system uses Vault Enterprise.
        return builder -> builder.defaultNamespace("team-payments");
    }
}
```

Customizer beans apply only when using **Spring Vault's client creation mechanism** that collects them; they do not automatically affect instances built manually via `VaultClient.builder().build()` outside the container.

## 4. Performing fluent GET requests

Suppose KV v2 is mounted at `secret` and the logical secret is `payments/db`. With the low-level API, you must use the real KV v2 path: `secret/data/payments/db`.

```java
import java.util.Objects;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;

public final class PaymentConfigHttpReader {

    private final VaultClient client;
    private final VaultToken token;

    public PaymentConfigHttpReader(VaultClient client, VaultToken token) {
        this.client = Objects.requireNonNull(client);
        this.token = Objects.requireNonNull(token);
    }

    public VaultResponse fetch() {
        return client.get()
            .path("secret/data/payments/db")
            .token(token)
            .retrieve()
            .requiredBody();
    }
}
```

Here `token(VaultToken)` is a helper that attaches the token to the request without forcing the application to set raw `X-Vault-Token` strings manually. **Token acquisition** must be managed in the authentication layer; this constructor accepts an externally supplied token. When handling multiple requests with TTL-bound tokens, use `SessionManager` or `VaultTemplate` for proper lifecycle management.

Call sequence:

```mermaid
sequenceDiagram
    autonumber
    participant App as Java code
    participant VC as VaultClient
    participant RC as RestClient / HTTP transport
    participant V as HashiCorp Vault
    App->>VC: get().path(...).token(...).retrieve()
    Note over App,VC: Builds request configuration and ResponseSpec only
    App->>VC: requiredBody()
    VC->>RC: GET /v1/secret/data/payments/db
    RC->>V: HTTPS + X-Vault-Token
    V-->>RC: HTTP status + JSON
    RC-->>VC: Response or error
    VC-->>App: VaultResponse or exception
```

**Important:** calling `retrieve()` alone **does not execute the request**. Execution begins only when a terminal method on `ResponseSpec` is invoked, such as `requiredBody()`, `body()`, `toEntity()`, or `toBodilessEntity()`.

### KV v2 responses have nested data layers

A KV v2 HTTP response typically uses this envelope:

```json
{
  "data": {
    "data": {
      "username": "payments_reader",
      "password": "<redacted>"
    },
    "metadata": {
      "version": 4
    }
  }
}
```

`VaultClient` returns the HTTP API's `VaultResponse`; you still must understand `data.data` and `data.metadata` when handling KV v2. By contrast, `VaultKeyValueOperations` inside `VaultTemplate` knows mount and KV v1/v2 rules and maps payloads at a higher level.

Never print the entire `VaultResponse` to logs or traces: responses may contain secrets. Extract only needed fields and validate schema/types.

## 5. POST and request bodies: KV v2 example

`VaultClient` supports `post()`, `put()`, `delete()`, `get()`, and `method(HttpMethod)`. For a KV v2 write, the request body must wrap the payload inside a `data` field per the Vault contract.

Example method accepting a payload from the business layer (with no hardcoded passwords):

```java
import java.util.Map;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultToken;

public final class PaymentConfigHttpWriter {

    private final VaultClient client;
    private final VaultToken token;

    public PaymentConfigHttpWriter(VaultClient client, VaultToken token) {
        this.client = client;
        this.token = token;
    }

    public void save(Map<String, Object> values) {
        client.post()
            .path("secret/data/payments/db")
            .token(token)
            .body(Map.of("data", values))
            .retrieve()
            .toBodilessEntity();
    }
}
```

This targets a **KV v2** endpoint. If the engine is mounted elsewhere or uses KV v1, the path and body differ. A KV v2 write can return new version metadata; `toBodilessEntity()` works if callers only care about status, though **it discards the body metadata**. If you need the new version, use `body(...)` or `toEntity(...)` with an appropriate type.

When two clients may write concurrently, use KV v2 **CAS (check-and-set)** per the Vault contract to prevent lost updates; a plain `GET → POST` sequence is not a transaction. For read-only applications, omit write APIs from business services and do not grant write capabilities to tokens.

## 6. ResponseSpec: reading data, status, and errors

After `retrieve()`, `VaultClient.ResponseSpec` offers several ways to consume results:

| Method | Result | When to use |
|---|---|---|
| `body()` | `VaultResponse` or `null` when empty | Standard Vault responses |
| `requiredBody()` | Non-null `VaultResponse` | Caller requires a response body and rejects empty responses |
| `body(MyType.class)` | Converted object or `null` | Endpoints with custom DTOs |
| `requiredBody(MyType.class)` | Non-null DTO | Typed response where a body is mandatory |
| `toEntity()` | `ResponseEntity<VaultResponse>` | Need HTTP status and headers as well |
| `toEntity(MyType.class)` | `ResponseEntity<MyType>` | Need typed DTO body and HTTP metadata |
| `toBodilessEntity()` | `ResponseEntity<Void>` | Request succeeds without needing a response body |
| `onStatus(predicate, handler)` | Custom status handling | Map HTTP errors according to application rules |

Example reading HTTP metadata:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.vault.support.VaultResponse;

ResponseEntity<VaultResponse> result = client.get()
    .path("secret/data/payments/db")
    .token(token)
    .retrieve()
    .toEntity();

int httpStatus = result.getStatusCode().value();
// Log only HTTP status and latency; never log raw headers/bodies containing secrets.
```

`client` and `token` above represent dependencies supplied by the configuration/authentication layer. Some Vault write/delete responses return no body: calling `requiredBody()` in those cases can throw an error for missing body **even when the request succeeded**.

### VaultClient and HTTP errors

Under the 4.1 contract, terminal calls encountering **HTTP 4xx/5xx** typically throw a subclass of `VaultClientResponseException`. This exception belongs to `org.springframework.vault.client`, distinct from raw `RestClient` HTTP exceptions. You can branch on status code:

```java
import org.springframework.vault.client.VaultClientResponseException;
import org.springframework.vault.support.VaultResponse;

try {
    VaultResponse response = client.get()
        .path("secret/data/payments/db")
        .token(token)
        .retrieve()
        .requiredBody();
    // Map response here; do not log secrets.
} catch (VaultClientResponseException exception) {
    int status = exception.getStatusCode().value();

    if (status == 403) {
        // Check capability, identity, token TTL, mount, and namespace.
        throw new IllegalStateException("Vault denied access", exception);
    }

    throw exception;
}
```

A missing resource normally surfaces as HTTP `404` on low-level `VaultClient`; that **does not** mean high-level `VaultKeyValueOperations.get(...)` always throws an exception. A KV wrapper may interpret a missing secret as `null` per its contract. Avoid `catch (Exception) { return null; }` across all errors: that turns `403`, TLS errors, and timeouts into “secret missing”.

You can use `onStatus(...)` to customize status handling, while preserving diagnosability and keeping request/response bodies containing tokens or secrets out of logs. Exceptions can also arise from network errors, JSON decoding failures, or I/O; preserve the cause and classify by layer.

## 7. Integrating VaultClient into VaultTemplate

Applications should centralize HTTP transport configuration inside `VaultClient`, then let `VaultTemplate` expose high-level Vault APIs to repositories and services. Spring Vault 4.1 provides this constructor:

```java
VaultTemplate(VaultClient client, SessionManager sessionManager)
```

Complete lab example reading a test token from an environment variable:

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

public final class VaultClientComposition {

    public static VaultOperations connect() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("vault.service.internal", 8200);
        endpoint.setScheme("https");

        VaultClient client = VaultClient.builder()
            .endpoint(endpoint)
            .build();

        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"),
            "VAULT_TOKEN must be provided for the lab"
        );
        ClientAuthentication auth = new TokenAuthentication(token);
        SessionManager sessions = new SimpleSessionManager(auth);

        return new VaultTemplate(client, sessions);
    }
}
```

When a service uses the `VaultOperations` interface:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class PaymentsSecretRepository {
    private final VaultKeyValueOperations kv;

    public PaymentsSecretRepository(VaultOperations operations) {
        kv = operations.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public VaultResponse fetchConfig() {
        // Pass only the logical path; KV v2 group handles the data/ prefix.
        return kv.get("payments/db");
    }
}
```

`VaultTemplate` uses `SessionManager` to obtain session tokens, then invokes Vault APIs through the configured client. This reduces the risk of repositories calling `login()` individually or holding long-lived raw token strings. For long-running workloads, choose a `SessionManager` and `ClientAuthentication` that support proper token lifecycles; `SimpleSessionManager` performs simple token reuse without automatic renewal or revocation.

In production, prefer workload identities (Kubernetes, AppRole, IAM, etc.) and least-privilege policies. If Spring Cloud Vault or `AbstractVaultConfiguration` already provides a `VaultOperations` bean, use that bean and customize only through supported extension points rather than instantiating another client with a separate token.

### Why were legacy constructors deprecated?

Starting in 4.1, several `VaultTemplate` constructors accepting `VaultEndpoint + ClientHttpRequestFactory` or `RestTemplateBuilder` directly were marked **deprecated** to encourage building via `VaultClient`/`RestClientBuilder`. The goal is separating **HTTP client configuration** from **Vault operations logic**, reducing coupling to a specific HTTP implementation, and letting customizers apply consistently.

This does **not** mean `RestTemplate`/`RestClient` becomes unusable overnight or that every project must switch to reactive. When upgrading, review APIs, dependencies, and tests for your target version, and do not swap constructors without verifying SSL and session configuration on the new client.

## 8. Authentication, namespace, and paths must stay separate

`VaultClient` offers `token(VaultToken)` and `namespace(String)` helpers per request. The builder can also set a default namespace for the client. These values are distinct from the endpoint and secrets engine mount:

| Concept | Example | Meaning |
|---|---|---|
| Endpoint | `https://vault.service.internal:8200` | HTTPS connection target |
| Namespace | `team-payments` | Vault Enterprise scope, sent via namespace header |
| Token | Workload `VaultToken` | Identity/capabilities evaluated by Vault |
| KV mount | `secret` | Mount location of the KV v2 engine |
| API path | `secret/data/payments/db` | Actual KV v2 HTTP endpoint |
| Logical path | `payments/db` | Secret path within the KV operation group |

When using Vault Enterprise namespaces:

```java
VaultResponse response = client.get()
    .path("secret/data/payments/db")
    .namespace("team-payments")
    .token(token)
    .retrieve()
    .requiredBody();
```

In applications operating within a single namespace, configuring `defaultNamespace(...)` on the builder is cleaner. Avoid sharing a default namespace across workloads belonging to different trust boundaries when identities must remain isolated.

### Policies are not decided by VaultClient

A token reading KV v2 at the path above may carry this Vault policy:

```hcl
path "secret/data/payments/db" {
  capabilities = ["read"]
}
```

`VaultClient.get()` can be invoked in Java, yet Vault still evaluates **capabilities on the actual path**. If the token lacks `read`, the request is denied. Separate `list` permission on the metadata path is required to list KV v2 keys; succeeding on `get()` does not grant access to Transit decrypt or PKI issue.

For Transit, sending raw HTTP API calls requires conforming to endpoint encoding/payload formats yourself; for PKI, you must handle roles, TTLs, and certificate material in responses. For standard use cases, using `opsForTransit()`/`opsForPki()` on `VaultTemplate` reduces request-formatting errors.

## 9. TLS, request factory, HA, and observability

Because `VaultClient` runs on `RestClient`, the underlying transport governs pooling, proxies, timeouts, and SSL contexts. `VaultClient.Builder.requestFactory(...)` is where you attach a configured `ClientHttpRequestFactory`.

### TLS and destination addresses

- Use **HTTPS** with certificates valid for the `VaultEndpoint` hostname; never disable hostname verification.
- When Vault uses an internal CA, configure a matching truststore on the transport. Spring Vault 4.1's specialized `SslConfiguration` requires Apache Http Components on the classpath.
- When enabling mTLS, the keystore holds the client certificate/private key; this remains distinct from tokens issued by Vault auth methods.
- Avoid passing absolute URLs, unvalidated URIs, or user-controlled path segments targeting external servers. An absolute URI can escape the default endpoint; never send tokens to untrusted destinations.

### Pooling and failover

An endpoint may point to DNS or a load balancer fronting HA Vault. The HTTP client may reuse TCP/TLS connections, so inspect connection pools, idle timeouts, DNS caching, redirects, and actual failover behavior. `VaultClient` does not automatically detect leaders, retry every request, or make side effects safe.

### Observability

Monitor p50/p95/p99 latency, 4xx/5xx rates, connect/read timeouts, retry counts, and pool saturation. Separate Vault login metrics from KV/Transit/PKI metrics where possible. Never log `X-Vault-Token`, Kubernetes JWTs, AppRole secret IDs, KV values, Transit plaintext, or PKI private keys in logs or traces. HTTP-layer wire logging can expose sensitive payloads.

```mermaid
flowchart LR
    REQUEST["VaultClient request"] --> HTTP["HTTP client"]
    HTTP --> OUTCOME{"Outcome?"}
    OUTCOME -->|"2xx"| OK["Read response / metadata"]
    OUTCOME -->|"401/403"| AUTH["Check token, namespace, policy"]
    OUTCOME -->|"404"| PATH["Check mount/path/API version"]
    OUTCOME -->|"429/5xx"| RETRY["Bounded retry if appropriate"]
    OUTCOME -->|"TLS/timeout"| NET["Check trust, DNS, pool, deadline"]
```

### Retries vary by operation

| Operation | On transient failure | What to avoid |
|---|---|---|
| KV read | Brief retry with clear total deadline | Infinite loops on `403` or wrong path |
| KV write | Check version/CAS and idempotency | Overwriting data via uncontrolled retries |
| Transit encrypt/decrypt | Bound retries and protect plaintext | Logging payloads or secrets |
| PKI issue | Verify whether Vault already processed the request | Issuing duplicate certificates after timeouts |
| Token create/dynamic credentials | Track issued resources/leases | Minting extra tokens/leases on blind retries |

**A timeout does not prove an already-sent request was not processed by Vault.** For operations with side effects, the application must check state or enforce idempotency before replaying.

## 10. Testing the Spring Vault 4.1 VaultClient contract

Unit tests should focus on response-handling adapters: distinguishing valid DTOs, missing data, `403`, and transport-layer errors. Use mock request factories or mock HTTP servers to verify paths, HTTP verbs, token/namespace headers, and bodies. A live Vault instance is unnecessary to test JSON conversion, provided dummy test data is used.

Integration tests against an isolated dev/test Vault verify real HTTP and policy behavior:

1. **GET KV v2:** mount KV v2 at `secret`, create `payments/db`, call `VaultClient.get().path("secret/data/payments/db")`, and inspect the response envelope.
2. **Compare with `VaultTemplate`:** call `opsForKeyValue("secret", KV_2).get("payments/db")` and compare logical path and payload handling.
3. **Missing secret:** query a nonexistent path; observe HTTP `404` on the low-level client vs. how the KV wrapper interprets it.
4. **Policy denial:** attempt a `POST` KV write using a `read`-only token; ensure `403` never turns into “secret missing”.
5. **Namespace:** in Vault Enterprise, test valid/invalid namespaces and verify headers sent.
6. **TLS:** test an untrusted CA and hostname mismatch; confirm failure at the TLS layer before any Vault API processing.
7. **Timeout:** accept connections at a test endpoint and delay the response; measure wait duration and error classification.
8. **HA/proxy:** route requests through an LB and switch nodes; avoid blind retries on writes or PKI issuance when outcomes are indeterminate.
9. **Concurrency:** reuse a single `VaultClient` across multiple threads and observe pooling and independent responses; never create a new client per request.
10. **Log protection:** verify tokens, secrets, and plaintext never appear when debug logging is enabled.

If no Maven/Gradle project or test Vault exists while authoring documentation, these scenarios serve as **integration test guidelines to execute**, not already-executed test results.

## 11. Practice exercise: from VaultClient to VaultTemplate

**Scenario:** `payments-api` runs on Kubernetes. Vault is at `https://vault.service.internal:8200` with KV v2 mounted at `secret`, a Transit key `payments`, and a PKI role issuing internal certificates. The service uses Kubernetes authentication with least-privilege permissions.

### Part A — Calling the HTTP API via VaultClient

1. Build a `VaultClient` using `VaultClient.builder().endpoint(...).requestFactory(...).build()`; configure HTTPS, timeouts, and truststore properly.
2. Authenticate the workload via an appropriate `ClientAuthentication`/`SessionManager` to obtain a token; for a lab, use a test token from the environment.
3. Call `get().path("secret/data/payments/db").token(token).retrieve().requiredBody()`, and explain why KV v2 has two `data` layers.
4. Call a nonexistent path and an unauthorized path to observe the difference between `404` and `403`. Never catch both into `Optional.empty()`.

### Part B — Using VaultTemplate for business logic

1. Construct `VaultTemplate(client, sessionManager)`; inject it as `VaultOperations` into the repository.
2. Replace the raw HTTP call with `opsForKeyValue("secret", KV_2).get("payments/db")`.
3. When Transit or PKI is needed, prefer specialized operation groups over hand-built JSON bodies; ensure workload policies open only required endpoints.
4. Simulate an expired token, TLS failure, and timeout to verify proper error classification and confirm secrets never appear in logs.

### Self-check questions

1. What distinguishes plain `RestClient`, `VaultClient`, and `VaultTemplate`?
2. Why does calling `client.get().path(...).retrieve()` alone not immediately send an HTTP request?
3. When should you use `requiredBody()` vs. `toBodilessEntity()`?
4. Why must `secret/data/payments/db` be written explicitly with `VaultClient`, whereas `VaultKeyValueOperations` accepts the logical path `payments/db`?
5. Does `VaultClient` automatically renew a token after calling `token(VaultToken)`? If not, which component is responsible?
6. Why is passing an absolute URI outside the `VaultEndpoint` dangerous for requests carrying a Vault token?
7. Why should you avoid blindly retrying a `POST` that issues a certificate or dynamic credentials after a read timeout?

**Key takeaway:** `VaultClient` in Spring Vault 4.1 is a **fluent synchronous HTTP client built on `RestClient`**, providing Vault-specific helpers while still requiring you to know each engine's paths and payloads. For typical KV/Transit/PKI workloads, pairing `VaultClient` with `VaultTemplate` and `SessionManager` keeps responsibilities clear, improves testability, and manages tokens safely.

## References

- [Spring Vault 4.1 — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html).
- [Spring Vault 4.1 — HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html).
- [Javadoc — VaultClient](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html).
- [Javadoc — VaultClient.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html).
- [Javadoc — VaultClient.ResponseSpec](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.ResponseSpec.html).
- [Javadoc — VaultClientResponseException](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientResponseException.html).
- [Javadoc — VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).
