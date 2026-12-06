# ReactiveVaultTemplate and ReactiveVaultOperations in Spring Vault

When building asynchronous APIs with **Spring WebFlux** and Reactor, Java applications often want to access **HashiCorp Vault** without blocking I/O threads. **Spring Vault** provides the `ReactiveVaultTemplate` class and the `ReactiveVaultOperations` interface to read/write secrets using `Mono` and `Flux` sequences; using workload-based Vault authentication, least-privilege policies, and a reactive HTTP client.

This lesson belongs to the **Reactive API** chapter and focuses on these two APIs: execution model, configuration, reading KV v1/v2, using Transit, session/token management, error handling, security, performance observability, and integration testing. This is part of the **SPRING_VAULT** module, where `VaultTemplate`, KV secrets, tokens/leases, Transit encryption, and PKI must all operate properly under Vault authorization.

## 1. Why Does Spring Vault Have a Reactive API?

In imperative programming, a `VaultTemplate.read(...)` call typically waits for the HTTP request to complete before returning a `VaultResponse`. Placing this call directly on a WebFlux/Netty event loop thread risks holding the processing thread while waiting on the network.

The reactive API represents the work to be performed as a **Publisher**. `ReactiveVaultOperations.read(...)` returns `Mono<VaultResponse>`, and `list(...)` returns `Flux<String>`. A reactive HTTP client can leverage non-blocking I/O and compose with other sources using Reactor without holding a dedicated thread waiting for each request.

| Aspect | Synchronous API | Reactive API |
| --- | --- | --- |
| Entry point | `VaultTemplate`, `VaultOperations` | `ReactiveVaultTemplate`, `ReactiveVaultOperations` |
| Read secret | `VaultResponse read(path)` | `Mono<VaultResponse> read(path)` |
| List keys | Usually returns key collection synchronously | `Flux<String> list(path)` |
| HTTP client | Spring Vault synchronous mechanism | `ReactiveVaultClient`/`WebClient` and reactive connector |
| Session | `SessionManager` | `VaultTokenSupplier`, `ReactiveSessionManager` |
| Execution thread | Caller may block during I/O | I/O is modeled as an asynchronous publisher |
| Result management | `try/catch`, object/null | `onErrorResume`, `switchIfEmpty`, `map`, `flatMap` |
| Use cases | Synchronous batch, MVC, imperative apps | WebFlux, Reactor pipelines, asynchronous I/O apps |

**Reactive does not mean Vault is faster, does not mean the API has zero latency, and does not mean every stage is automatically non-blocking.** Signing, encryption, payload parsing, and other library calls can still consume CPU or block if you manually invoke a synchronous API inside a reactive chain.

### Mono and Flux in the Vault Context

- `Mono<T>` emits at most one value or completes empty; suitable for reading a secret, writing a secret, or querying Vault status.
- `Flux<T>` emits multiple values as a stream, such as key names in a `list` result.
- They propagate `onNext`, `onComplete`, and `onError` signals, rather than being methods that always return data immediately when called.
- Reactor allows composing multiple requests with `flatMap`, `zip`, `retryWhen`, `timeout`, and other operators; use them only with appropriate concurrency limits, security, and idempotency.

## 2. Architecture: From WebFlux to Vault

~~~mermaid
flowchart TD
    A["HTTP request / WebFlux handler"] --> B["Business service: Mono or Flux"]
    B --> C["ReactiveVaultOperations interface"]
    C --> D["ReactiveVaultTemplate"]
    D --> E["VaultTokenSupplier / ReactiveSessionManager"]
    D --> F["ReactiveVaultClient / WebClient"]
    E --> F
    F --> G["TLS + HTTP to HashiCorp Vault"]
    G --> H["Vault auth / policy"]
    H --> I["KV v1/v2"]
    H --> J["Transit encrypt/decrypt"]
    H --> K["sys API and other engines"]
    K --> L["PKI via corresponding API if supported"]
    I --> M["Reactor Publisher returns result"]
    J --> M
    L --> M
    M --> B
~~~

The connection flow involves two independent concerns:

1. **Authentication and authorization:** `VaultTokenSupplier` provides a Vault token or describes a workload login flow. Vault checks the token/policy for each API call. The reactive interface does not alter the granted permissions.
2. **HTTP execution:** `ReactiveVaultTemplate` uses a reactive client to send requests. Asynchrony is only meaningful when involved components do not switch to blocking calls mid-pipeline.

When using the Spring Container, `ReactiveVaultTemplate` should be registered as a shared singleton because it is designed to be thread-safe across threads once configured. In Java code, **injecting via `ReactiveVaultOperations`** reduces direct coupling to the implementation and simplifies mocking in tests.

## 3. Classes and Interfaces to Know

| Component | Package | Role |
| --- | --- | --- |
| `ReactiveVaultOperations` | `org.springframework.vault.core` | Interface for read/write/delete/list, KV, Transit, sys, and callback operations. |
| `ReactiveVaultTemplate` | `org.springframework.vault.core` | Primary implementation of `ReactiveVaultOperations`. |
| `ReactiveVaultClient` | `org.springframework.vault.client` | Low-level reactive HTTP client for Vault. |
| `VaultEndpoint` | `org.springframework.vault.client` | Host, port, scheme, and API base path of Vault. |
| `VaultTokenSupplier` | `org.springframework.vault.authentication` | Method `getVaultToken()` returning `Mono<VaultToken>`. |
| `ReactiveSessionManager` | `org.springframework.vault.authentication` | Reactive session/token management strategy. |
| `ReactiveLifecycleAwareSessionManager` | `org.springframework.vault.authentication` | Manages login, token retention, and renewal across the session lifecycle. |
| `ReactiveVaultKeyValueOperations` | `org.springframework.vault.core` | KV v1 or KV v2 operations based on the selected API. |
| `ReactiveVaultVersionedKeyValueOperations` | `org.springframework.vault.core` | KV v2 with versions/metadata and CAS update support. |
| `ReactiveVaultTransitOperations` | `org.springframework.vault.core` | Encrypt/decrypt/sign/verify/rewrap using the Transit engine. |
| `AbstractReactiveVaultConfiguration` | `org.springframework.vault.config` | Java configuration for template, client, and reactive session beans. |

Key methods of `ReactiveVaultOperations`:

~~~java
Mono<VaultResponse> read(String path);
<T> Mono<VaultResponseSupport<T>> read(String path, Class<T> responseType);
Mono<VaultResponse> write(String path, Object body);
Mono<Void> delete(String path);
Flux<String> list(String path);

ReactiveVaultKeyValueOperations opsForKeyValue(
        String mount, KeyValueBackend version);
ReactiveVaultVersionedKeyValueOperations opsForVersionedKeyValue(String mount);
ReactiveVaultTransitOperations opsForTransit();
ReactiveVaultTransitOperations opsForTransit(String mount);
ReactiveVaultSysOperations opsForSys();
~~~

The block above is only an **abbreviated illustrative signature**, not a complete interface to copy into a project. The `doWithSession(...)` and `doWithVault(...)` methods allow calling other APIs directly with `WebClient` when the template does not yet have a convenience operation.

## 4. Dependencies, Versions, and Reactive Configuration

To use the reactive API, the application needs Spring Vault with reactive API support, Reactor, and an appropriate reactive HTTP client, typically via Spring WebFlux. Do not assume `spring-boot-starter-web` alone is sufficient for reactive beans, or that having WebFlux guarantees `ReactiveVaultTemplate` is always auto-configured.

A Maven configuration following **compatible Spring Boot/Spring Cloud dependency management** might include:

~~~xml
<dependencies>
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
</dependencies>
~~~

The example omits pinned versions because you must select **a compatible version set via a BOM**. If the project does not use Spring Boot dependency management, you must declare and verify compatible versions of Spring Vault, Spring Framework, Reactor, and the HTTP client. You can use Spring Cloud Vault to auto-configure Vault, but verify that it actually provides the `ReactiveVaultOperations`/`ReactiveVaultTemplate` bean in the version and auto-configuration model you are using.

### 4.1. Production Configuration: Using Workload Identity

In production, choose an auth method suited to the runtime (Kubernetes service account, GCP workload/GCE, protected AppRole, cloud IAM, etc.), and allow the authentication component to reissue/renew tokens when valid. `AbstractReactiveVaultConfiguration` provides `reactiveVaultTemplate()`, `reactiveSessionManager()`, and HTTP connector/TLS configuration beans.

A notable detail of `AbstractReactiveVaultConfiguration` is that building the reactive authentication flow relies on `AuthenticationStepsFactory`/`AuthenticationSteps`: a custom `ClientAuthentication` that only implements a synchronous `login()` method does not automatically become a non-blocking flow. Check the authentication method and library version for reactive support before using it.

When Vault uses an internal CA, configure the **Java HTTP connector's truststore** properly; do not use flags that disable certificate/hostname verification. Set timeouts and connection limits on the HTTP client using mechanisms supported by the actual connector.

### 4.2. Minimal Example for Local Testing Only

The snippet below illustrates constructors and APIs, **not a production pattern**. It requires a dev/test Vault running on loopback and a test token passed to the process via `DEV_VAULT_TOKEN`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTemplate;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
class LocalReactiveVaultConfiguration {

    @Bean
    ReactiveVaultOperations reactiveVaultOperations() {
        String rawToken = System.getenv("DEV_VAULT_TOKEN");
        if (rawToken == null || rawToken.isBlank()) {
            throw new IllegalStateException("Missing dev-only Vault token");
        }

        VaultTokenSupplier supplier =
                () -> Mono.just(VaultToken.of(rawToken));

        return new ReactiveVaultTemplate(
                VaultEndpoint.from("http://127.0.0.1:8200"),
                new ReactorClientHttpConnector(),
                supplier
        );
    }
}
~~~

**Limitations of this example:** the supplier returns a **static token** and does not automatically renew or re-login when the token expires; HTTP is only suitable when connecting to a Vault dev server on loopback. Do not put a root token in repositories/CI logs, do not use this example as a production configuration, and avoid creating this bean alongside an existing bean from auto-configuration.

## 5. Practical KV v2 Reading: Use the Right Logical Path

Suppose Vault has KV v2 enabled at mount `secret/` and already holds the logical secret `orders/config`:

~~~bash
# Use a dedicated test Vault and a token authorized for the exact path.
vault kv put -mount=secret orders/config \
  app.mode=staging \
  feature.checkout=true

# This command prints data; only run it with dummy secrets in a test environment.
vault kv get -mount=secret orders/config
~~~

A **read-only** policy for the application on KV v2 data:

~~~hcl
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

When calling `opsForKeyValue("secret", KeyValueBackend.KV_2)`, Spring Vault automatically uses the corresponding KV v2 API. **Do not add `data/` to the logical path** passed to `get("orders/config")`; however, when writing the policy, you must use the API path `secret/data/orders/config`.

### 5.1. Reactive Service: Retrieving Only a Non-Sensitive Value

The Java example below returns `app.mode` without returning raw secrets to external clients. `VaultResponse` may contain many sensitive keys; the service extracts only the key allowed to be exposed.

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public class OrdersRuntimeMode {

    private final ReactiveVaultOperations vault;

    public OrdersRuntimeMode(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> currentMode() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config")
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing orders/config")))
                .flatMap(response -> {
                    Map<String, Object> data = response.getData();

                    if (data == null || !(data.get("app.mode") instanceof String)) {
                        return Mono.error(new IllegalStateException(
                                "orders/config is missing app.mode"));
                    }

                    return Mono.just((String) data.get("app.mode"));
                });
    }
}
~~~

Key points:

1. `currentMode()` **returns `Mono<String>`**, does not call `.block()`, and does not manually `subscribe()`.
2. `Mono.empty()` from a non-existent secret is converted into a clear domain error via `switchIfEmpty`.
3. If the response has data but is missing the key, an error is emitted in the pipeline.
4. Do not log `response.getData()`, and do not pass the entire response out to the controller because it may contain passwords/other secrets.
5. Do not automatically retry all errors: a missing policy or missing secret cannot be fixed by aggressive retries.

### 5.2. A WebFlux Endpoint Consuming the Returned Mono

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/internal/runtime")
class RuntimeController {

    private final OrdersRuntimeMode modes;

    RuntimeController(OrdersRuntimeMode modes) {
        this.modes = modes;
    }

    @GetMapping("/mode")
    Mono<String> mode() {
        return modes.currentMode();
    }
}
~~~

The `/internal/runtime/mode` endpoint is only for demonstration when `app.mode` is considered **non-sensitive** and access protection is in place. Do not create a similar controller to return passwords, Vault tokens, Transit plaintext, or private keys. The WebFlux runtime subscribes to the publisher according to the request lifecycle; the service **does not need to and should not** call `subscribe()` manually.

## 6. Versioned KV v2 API and CAS

If the application needs version control, metadata reading, or compare-and-set, use:

~~~java
ReactiveVaultVersionedKeyValueOperations kv2 =
        vault.opsForVersionedKeyValue("secret");
~~~

Read the current version:

~~~java
Mono<Versioned<Map<String, Object>>> latest =
        kv2.get("orders/config");
~~~

Write a new version:

~~~java
Mono<Versioned.Metadata> writeResult =
        kv2.put("orders/config", Map.of("app.mode", "staging"));
~~~

For complete code, import:

~~~java
import java.util.Map;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import reactor.core.publisher.Mono;
~~~

The snippet above assumes the `vault` variable is an injected `ReactiveVaultOperations`; operations return a Publisher for composition and do not execute immediately upon variable assignment. KV v2 `put` can write a new version affecting all keys at the path; **do not turn a partial configuration without all keys into an unsafe update**. For concurrent updates, use the `Versioned` type with CAS and verify conflict error handling; for patching, use capabilities supported by KV v2 and an appropriate Vault policy.

**Common point of confusion:** `opsForVersionedKeyValue` targets the KV version 2 API; whereas `opsForKeyValue("secret", KeyValueBackend.KV_2)` provides a simpler API shared across version 1 and version 2. The name `get("orders/config")` is the logical path relative to the mount; the policy still uses `secret/data/orders/config`.

## 7. Listing Keys with Flux and Backpressure Limits

The `list(String path)` method of `ReactiveVaultOperations` returns `Flux<String>`. When needed, you can also use `list` from `ReactiveVaultKeyValueOperations` for KV mount semantics.

~~~java
Flux<String> names = vault.opsForKeyValue(
        "secret", KeyValueBackend.KV_2)
        .list("orders");
~~~

The list command may require the `list` capability on the KV v2 metadata path:

~~~hcl
path "secret/metadata/orders/*" {
  capabilities = ["list"]
}
~~~

This is only an **illustrative** policy; the exact path needed depends on the listed prefix and how Vault evaluates ACLs. If listing is not required, **do not grant `list`**. Check the exact `metadata` endpoint that the HTTP client calls in filtered Vault audit logs, rather than adding system-wide wildcards.

### Backpressure Does Not Turn Vault into an Infinite Stream

Vault LIST typically returns a **set of key names** in a single HTTP request; `Flux<String>` helps consume that set with Reactor. It does not make the Vault server stream keys one-by-one as the reader requests chunks, nor does it turn LIST into a change-data stream. If the list is very large, the initial HTTP payload can still consume significant memory/time, and the application must bound the scale and number of requests sent to Vault.

Do not use:

~~~java
vault.list("secret/metadata/orders")
     .flatMap(name -> vault.read("secret/data/orders/" + name))
     .subscribe(response -> System.out.println(response.getData()));
~~~

The snippet above illustrates an **incorrect approach**: self-subscribing, risking many concurrent requests, and printing all secrets to logs. If you need to process a set of secrets, design concurrency limits, authorization, sanitization of user-supplied keys, deadlines, and non-disclosure of data. For reading sensitive data, prefer **reading the exact path** rather than enumerating everything.

## 8. Composing Mono/Flux: flatMap, timeout, and retry

In a reactive pipeline, a Vault call is part of a work graph. The `map` operator is appropriate for non-blocking synchronous transformations; `flatMap` is appropriate when the next step returns a `Mono` or `Flux`.

Example combining two configuration parameters (both non-sensitive):

~~~java
Mono<String> combined =
    Mono.zip(
        vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
             .get("orders/config"),
        vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
             .get("orders/flags")
    ).map(tuple -> {
        Object mode = tuple.getT1().getData().get("app.mode");
        Object flag = tuple.getT2().getData().get("feature.checkout");
        return String.valueOf(mode) + ":" + String.valueOf(flag);
    });
~~~

This example requires both secrets to exist and `getData()` to be non-null; in production, validate the schema and fail when keys are missing. `Mono.zip` may start independent requests concurrently upon subscription, but it **does not create a transaction across two paths in Vault**. If one publisher completes empty, `zip` may complete empty; add explicit checks for missing secrets before combining when both pieces of data are mandatory.

### Intentional Timeout and Retry

~~~java
Mono<String> mode =
    ordersRuntimeMode.currentMode()
        .timeout(Duration.ofSeconds(3))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
            .filter(this::isTransientVaultFailure));
~~~

This example sits inside a service that already has `ordersRuntimeMode`, an application-defined `isTransientVaultFailure(Throwable)` method, and imports `java.time.Duration` and `reactor.util.retry.Retry`. Classify errors realistically:

- **Potentially transient:** timeouts, connection errors, certain `5xx`/standby/failover states. Retry finitely with backoff and jitter, within an allowed **request budget**.
- **Should not retry:** Vault `403` missing policy, invalid auth role, non-existent KV path, data schema errors, or untrusted TLS certificates.
- **Do not blindly retry write requests:** PUT/POST calls creating credentials, issuing PKI, or updating KV may have already succeeded on the Vault side before the client timed out. Retrying can cause duplicate side effects. Use idempotency/CAS or separate reconciliation.

Reactor's `timeout(Duration)` bounds the observed publisher duration; you must also configure **connect timeout and response timeout** on the HTTP connector, rather than expecting a single timeout operator to govern every network phase.

## 9. Reactive Sessions: VaultTokenSupplier and ReactiveSessionManager

~~~mermaid
sequenceDiagram
    autonumber
    participant S as WebFlux service
    participant O as ReactiveVaultOperations
    participant M as ReactiveSessionManager
    participant V as Vault auth
    participant E as KV/Transit
    S->>O: read() / encrypt()
    O->>M: getVaultToken()
    M->>V: Login via workload identity when needed
    V-->>M: Vault token + TTL/renewability
    M-->>O: Mono<VaultToken>
    O->>E: HTTP request with Vault token
    E-->>O: Response per policy
    O-->>S: Mono/Flux data or error
    Note over M,V: Renew / re-login per session mechanism, not login on every request
~~~

`VaultTokenSupplier` is a functional interface with `Mono<VaultToken> getVaultToken()`. In production environments, you should not trigger a new login per request; tokens are retained and renewed or re-logged in by an appropriate `ReactiveSessionManager`. `ReactiveLifecycleAwareSessionManager` supports lifecycle management, token renewal, and authentication events according to the capabilities of the token/auth method.

Things **not to confuse**:

| Lifecycle | Managed by | Common mistake |
| --- | --- | --- |
| Vault client token | `ReactiveSessionManager` / auth method | Seeing `Mono` and assuming the token auto-renews when using a static supplier. |
| Initial login credential | Workload identity/Kubernetes/AppRole/GCP... | Copying a root token into the image to "ensure the reactive client works". |
| Dynamic secret lease | Vault engine and dedicated secret lease mechanism | Renewing the token and concluding the database password has not expired. |
| KV v2 static secret version | KV versioning, refresh policy | Thinking every `getProperty`/`get` call triggers a real-time event. |
| PKI certificate | PKI engine and TLS consumer | Thinking that renewing the login token also changes the cert `notAfter`. |

When the Spring `ApplicationContext` closes, session managers, HTTP clients, and secret lease containers must have their lifecycles properly managed. Context shutdown does not guarantee HTTP cleanup succeeds if the network drops or the process receives `SIGKILL`; therefore, production must enforce finite TTLs and independent revocation mechanisms when needed.

## 10. Using Transit Encryption via the Reactive API

`ReactiveVaultOperations` provides `opsForTransit()` and `opsForTransit(mount)`. A simple operation:

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultTransitContext;

import reactor.core.publisher.Mono;

@Service
class CustomerDataEncryption {

    private final ReactiveVaultOperations vault;

    CustomerDataEncryption(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<String> encryptForStorage(String plaintext) {
        byte[] bytes = plaintext.getBytes(StandardCharsets.UTF_8);

        return vault.opsForTransit()
                .encrypt("customer-data", bytes, VaultTransitContext.empty());
    }
}
~~~

`ReactiveVaultTransitOperations.encrypt(String, byte[], VaultTransitContext)` returns `Mono<String>` containing the ciphertext. In the example, `VaultTransitContext.empty()` explicitly specifies no additional context options (this parameter must not be null); for derived keys or specialized encryption requirements, use an appropriate `VaultTransitContext` and verify the key contract. Do not print `plaintext` or ciphertext containing sensitive business information to logs.

Minimum policy if only encryption is needed:

~~~hcl
path "transit/encrypt/customer-data" {
  capabilities = ["update"]
}
~~~

Do not grant `decrypt` permission if the application does not need to decrypt. Transit performs cryptographic operations on the Vault side so the application does not have to load key material into the JVM. For batch requests, `ReactiveVaultTransitOperations` has methods returning `Flux`; when using them, limit the number of elements and handle per-item errors according to the actual API semantics.

**PKI is not like Transit:** do not assume `opsForPki()` exists on every version of `ReactiveVaultOperations` simply because the imperative API has PKI convenience methods. If you need to issue certificates from a reactive flow and no corresponding operation exists, check the Javadoc for your version; you can use `doWithSession` or an authenticated reactive HTTP client to call the exact PKI endpoint, protect the private key and response, and reload the TLS consumer through a dedicated workflow.

## 11. doWithSession and doWithVault: Security Differences

`ReactiveVaultOperations` provides two callback styles:

- `doWithSession(Function<WebClient, Publisher>)`: uses `WebClient` in an **authenticated** context, suitable when calling a Vault API that lacks a convenience method.
- `doWithVault(Function<WebClient, Publisher>)`: uses a client **without an authenticated session context** per contract, for public Vault APIs or controlled bootstrap operations.

Illustrative example querying an API within an authenticated session using `WebClient`:

~~~java
Mono<String> identityInfo =
    vault.doWithSession(client ->
        client.get()
            .uri("auth/token/lookup-self")
            .retrieve()
            .bodyToMono(String.class));
~~~

This is a technical example; `lookup-self` can return token metadata that an organization considers sensitive, so **do not return the raw JSON to a web client or write it to logs**. In a real application, parse only observable allowed fields or use dedicated APIs when available.

### Risks of User-Supplied Paths and URIs

Spring Vault allows template or callback APIs to accept paths relative to the endpoint and supports absolute URIs in some cases. **Do not take untrusted paths/URLs from an HTTP request and pass them directly into `read()` or `doWithSession()`.** An absolute URI could cause auth headers/tokens to be sent to an unintended host if code skips validation. You must:

1. Allow only a predefined list of paths/mounts.
2. Never concatenate URLs from user-submitted data; prevent SSRF and path traversal logic flaws.
3. When dynamic parameters are needed, map them to valid business IDs rather than arbitrary Vault paths.
4. Control hostnames, schemes, TLS, and redirects on the authenticated client.
5. Keep `X-Vault-Token`, JWTs, and HTTP bodies containing secrets out of all logging/tracing systems.

**Principle:** reactive does not relax HTTP security and policy requirements. An improper path or leaked token is just as dangerous as in a synchronous client.

## 12. Handling Mono.empty, Errors, and Behavior When Vault Is Unavailable

A reactive API has three distinct completion signals worth distinguishing:

| Signal | Example | Correct reaction |
| --- | --- | --- |
| `onNext(data)` then `onComplete` | KV get returns valid secret | Validate schema, pass secret only to authorized consumers. |
| `onComplete` with no data | Secret/key does not exist per API | `switchIfEmpty` to a domain error or handle optional path. |
| `onError(Throwable)` | Token expired, 403, network/TLS/5xx | Classify error; do not treat `403` as a missing secret. |

### Common Mistake

~~~java
// WRONG: a Vault error is turned into a fake value that looks like real configuration.
Mono<String> password = getPasswordFromVault()
    .onErrorReturn("default-password");
~~~

This is only an illustrative **anti-pattern**; `getPasswordFromVault()` is a hypothetical method. With database credentials, falling back to a hardcoded static password after a `403` creates a security vulnerability that is hard to detect.

Replace with error classification:

~~~java
Mono<String> password = getPasswordFromVault()
    .doOnError(ex -> metrics.incrementVaultReadFailure(
            ex.getClass().getSimpleName()))
    .onErrorMap(ex -> new SecretUnavailableException(
            "Required Vault credential unavailable", ex));
~~~

`metrics`, `SecretUnavailableException`, and `getPasswordFromVault()` are illustrative application-defined abstractions. In production, **inspect the cause/HTTP status before mapping** and avoid printing messages containing bearer tokens to logs. Avoid logging raw `Throwable` objects if the transport layer might embed sensitive paths, headers, or payloads in the exception.

### Observing Readiness

If an essential secret cannot be retrieved, service readiness should reflect the inability to serve requests that depend on that secret. A business request failing before Vault recovers may need to return a controlled error, without allowing unauthenticated access or granting broader Vault permissions to "fix" the error.

In an HA Vault cluster, the `/v1/sys/health` endpoint can return special HTTP status codes when standby, sealed, or uninitialized. `vault.opsForSys().health()` is a reactive option; interpret the server state properly rather than assuming every non-200 status code is a network failure.

## 13. Unit Testing with Reactor StepVerifier

`reactor-test` lets you test Publishers without calling `.block()` in business code. A unit test verifying the service from section 5 using Mockito:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrdersRuntimeModeTest {

    @Test
    void readsModeFromKvV2() {
        ReactiveVaultOperations operations = mock(ReactiveVaultOperations.class);
        ReactiveVaultKeyValueOperations kv =
                mock(ReactiveVaultKeyValueOperations.class);

        VaultResponse response = new VaultResponse();
        response.setData(Map.of("app.mode", "staging"));

        when(operations.opsForKeyValue("secret", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("orders/config"))
                .thenReturn(Mono.just(response));

        OrdersRuntimeMode service = new OrdersRuntimeMode(operations);

        StepVerifier.create(service.currentMode())
                .expectNext("staging")
                .verifyComplete();
    }

    @Test
    void missingSecretFailsClearly() {
        ReactiveVaultOperations operations = mock(ReactiveVaultOperations.class);
        ReactiveVaultKeyValueOperations kv =
                mock(ReactiveVaultKeyValueOperations.class);

        when(operations.opsForKeyValue("secret", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("orders/config"))
                .thenReturn(Mono.empty());

        StepVerifier.create(new OrdersRuntimeMode(operations).currentMode())
                .expectErrorMatches(ex -> ex instanceof IllegalStateException
                        && ex.getMessage().contains("Missing orders/config"))
                .verify();
    }
}
~~~

Compatible JUnit 5, Mockito, `reactor-test`, Spring Vault, and Spring Framework versions are required in test dependencies. The test proves map/empty logic and that the interface can be mocked, **not that the HTTP client, auth, Vault policy, or KV v2 mount actually works**.

### StepVerifier and Time

When testing pure Reactor `timeout` or `retryWhen` delay operators, you can use virtual time. However, **virtual time does not make the Vault server speed up real TTLs**; to test actual token renewal, dynamic leases, or expiry, you must connect to a Vault test server and observe server-issued TTLs.

Additionally, `StepVerifier` subscribes to the Publisher so the test can verify terminal signals. Do not call `block()` before creating a StepVerifier, as doing so prevents the test from verifying full reactive behavior.

## 14. Integration Testing: Real Vault and Negative Cases

An end-to-end practice setup should create a **test-only** Vault instance, KV v2 at `secret/`, and a dedicated token/policy for the test workload. Do not run tests with root or shared production tokens.

| Test | Setup | Expected outcome to verify |
| --- | --- | --- |
| KV v2 valid read | Token has `read secret/data/orders/config`, path exists. | `Mono` emits exact data; secret keys are not leaked in HTTP responses. |
| KV missing secret | Logical path does not exist. | `Mono.empty()` or corresponding library error is mapped to the right domain result. |
| KV 403 | Token lacks permission. | `onError` classifies 403, does not return a fallback password. |
| Wrong KV version | Use `KV_1` with a KV v2 mount or vice versa. | Exposes path/API mismatch; test catches config drift. |
| Untrusted CA TLS | Use test endpoint with untrusted CA. | Handshake failure; TLS verification is not bypassed. |
| Login token expired | Short-TTL test token or proactive revocation. | Session handles reauth if supported, or returns a clear error. |
| Vault timeout/503 | Fault proxy or unavailable test Vault. | Timeout, bounded retry, and appropriate readiness behavior. |
| Transit encrypt | Token only has `update transit/encrypt/customer-data`. | Encrypt succeeds, decrypt is denied when policy disallows it. |
| Concurrent requests | Multiple bounded concurrent subscriptions. | No unbounded re-logins, no request storm, and no token leak. |
| ApplicationContext.close() | Close context with running session manager. | Scheduler and client resources are released per lifecycle. |

### Test Execution Sequence

1. Create a test Vault instance, mount KV v2, and write dummy data such as `app.mode=staging`.
2. Configure the auth method/role for the test workload and grant a read policy for a single path; use a test-appropriate Vault URI/TLS setup, without hardcoding a root token into the app.
3. Instantiate `ReactiveVaultTemplate` via Spring configuration or manually with the proper `VaultTokenSupplier`.
4. Run `StepVerifier` for `get`, `list`, `write` (if authorized), and `opsForTransit` in a suite with cleanup.
5. Run negative tests: missing path, policy denial, wrong endpoint, timeout, and untrusted certificate.
6. Use instrumentation to verify login/renew counts, latency, and concurrency; filter tokens/secrets from logs.
7. Close `ApplicationContext` and remove test resources according to ownership.
8. Record Spring Vault/Spring Framework/Reactor versions, auth method, mount path, and actual policies for test reproducibility.

**Do not confuse unit tests with E2E:** mocking `ReactiveVaultOperations` does not verify workload identity signing or TLS connectivity to Vault. Conversely, an integration test showing only HTTP 200 does not prove proper handling of `Mono.empty`, cancellation, retry, or unintended data disclosure.

## 15. Performance, Security, and Operational Anti-Patterns

| Anti-pattern | Why it causes issues | Solution |
| --- | --- | --- |
| `.block()` in the WebFlux event loop | Can block the event loop or throw an error in non-blocking environments. | Return/compose `Mono` or `Flux` up to the controller. |
| `subscribe()` in a service "to trigger the request" | Detaches the pipeline from the HTTP lifecycle; errors/cancellation/timeouts become hard to manage. | Return the Publisher to the caller; subscribe at the appropriate boundary. |
| Creating template/client per request | Repeatedly creates connections/sessions, making resource management difficult. | Use a singleton `ReactiveVaultOperations`. |
| Unbounded `flatMap` over a list of secrets | Request bursts can overload Vault. | Bound concurrency, use bulkheads, and enforce a request budget. |
| Retrying `403` or certificate errors | Does not resolve permission or trust issues; causes request storms. | Diagnose auth/CA/path and fix configuration. |
| Caching secrets indefinitely | Revoked tokens/secrets remain inside the app. | Enforce clear TTL/rotation mechanisms and limit copies. |
| Returning `VaultResponse` directly from public APIs | Leaks passwords, tokens, or metadata. | Map to a minimal DTO and protect the endpoint. |
| Passing user-supplied URI/path into template | Risk of SSRF or sending tokens to external hosts. | Whitelist paths and disallow arbitrary URIs. |
| Mixing sync `VaultTemplate` and `ReactiveVaultTemplate` in the event loop | Blocking calls defeat non-blocking benefits. | Keep the pipeline reactive or isolate sync parts by design. |

### Metrics Worth Monitoring

- `vault_http_requests_total` by operation/result and auth method (without attaching tokens).
- `vault_request_latency_seconds` and connect/response timeouts.
- `vault_login_failure_total`, renewal failures, reauthentication.
- `vault_active_requests`/in-flight, retry rate, connection pool saturation.
- `vault_forbidden_total` distinguishing login denial from policy denial.
- `vault_secret_refresh_failure_total` when consumers use dynamic credentials or certificates.

These are **suggested** metric names, not default Spring Vault metrics. Do not include raw `X-Vault-Token`, JWTs, passwords, Transit plaintext, or `lease_id` in metric labels or HTTP traces. Restrict logging of request/response bodies for Vault operations containing secrets.

## 16. Checklist and Self-Assessment Questions

Before putting the reactive API into production, verify:

1. **Architecture:** The service genuinely uses non-blocking WebFlux/Reactor; no `block()` calls on the event loop.
2. **Beans:** `ReactiveVaultOperations` is injected via the interface, the template is shared, and the HTTP connector has appropriate TLS/timeout/pool settings.
3. **Auth:** `VaultTokenSupplier`/`ReactiveSessionManager` has clear login, renewal, reauth, and shutdown strategies.
4. **ACL:** The Vault token only has permissions for the specific mounts/paths and capabilities required.
5. **KV:** Clearly distinguish logical path `orders/config`, mount `secret`, and policy API path `secret/data/orders/config`.
6. **Results:** Handle `Mono.empty`, missing keys in data, and `onError` separately; do not leak responses.
7. **Transit/PKI:** Cryptographic operations, TLS keys, and certificates are not conflated with token/secret leases.
8. **Resilience:** Timeouts, bounded retries, write idempotency, overload thresholds, and cancellation.
9. **Safety:** Do not pass untrusted URIs/paths into an authenticated client; protect CA, tokens, and metadata.
10. **Testing:** Have StepVerifier tests for publishers, integration tests against a real Vault, negative tests, and context shutdown checks.

Practice questions:

- Why does a `Mono<VaultResponse>` returned by `ReactiveVaultOperations.read` not mean the HTTP request has executed before subscription?
- When KV v2 is mounted at `secret/`, what path does the application pass to `opsForKeyValue(...).get(...)` and what path does the policy require?
- Why does `doWithSession` require stricter path/URI validation than a method accepting only a business ID?
- What is the difference between a `Mono.empty` outcome and Vault returning `403`?
- Can `retryWhen` be applied unconditionally to Database credentials or PKI issue endpoints? Why or why not?
- Do `ReactiveLifecycleAwareSessionManager` and a dynamic secret lease serve the same purpose?
- Why does StepVerifier with mocks only verify service logic and not prove end-to-end Vault authentication?
- When PKI is needed, why should you check the library version's reactive API instead of assuming every synchronous `VaultOperations` method has a counterpart?

**Takeaway:** `ReactiveVaultTemplate` is the implementation and `ReactiveVaultOperations` is the abstraction for Java code to interact with Vault using Reactor. The main benefit is **composing asynchronous flows without blocking at the HTTP layer**, while safety still depends on Vault auth, policies, TLS, timeouts, token/lease lifecycles, KV paths, and ensuring consumers do not expose sensitive data.

## Official Reference Documentation

- [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).
- [ReactiveVaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html).
- [ReactiveVaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html).
- [ReactiveVaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html).
- [ReactiveVaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultVersionedKeyValueOperations.html).
- [ReactiveVaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTransitOperations.html).
- [AbstractReactiveVaultConfiguration API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html).
- [ReactiveLifecycleAwareSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html).
