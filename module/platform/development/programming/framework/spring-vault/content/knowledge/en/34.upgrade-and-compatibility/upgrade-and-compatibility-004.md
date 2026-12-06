# ReactiveVaultClient and Callback Changes Across Versions

In the **Upgrade and Compatibility** chapter, a key point to watch when upgrading Spring Vault is the introduction of **`ReactiveVaultClient` in Spring Vault 4.1**. Previously, reactive programming typically started from `ReactiveVaultOperations`/`ReactiveVaultTemplate` or used `doWithSession(...)`/`doWithVault(...)` callbacks to drop down directly to `WebClient`. Starting in 4.1, Spring Vault adds a fluent client tailored to Vault alongside the `ReactiveVaultClientCustomizer` configuration callback.

The easiest mistake to make: **adding `ReactiveVaultClient` does not mean the old template callbacks changed their parameter type to `ReactiveVaultClient`**. According to the Spring Vault 4.1 Javadoc, `doWithSession` and `doWithVault` still accept `Function<WebClient, ? extends Publisher>`. A new callback meant for **configuring a client builder** has a completely different job from a callback that **executes an HTTP request**.

This lesson is set in the context of **SPRING_VAULT**: Java applications accessing HashiCorp Vault to read KV secrets, authenticate via workload identities and policies, manage tokens/leases, and call Transit encryption or PKI. The goal is to upgrade the library while keeping Vault endpoints, tokens, callbacks, error handling, and integration tests intact.

> **Version scope:** The `ReactiveVaultClient` examples below are based on the **Spring Vault 4.1.x line**, where this interface was introduced. When a project uses 2.x, 3.x, or 4.0.x, do not copy 4.1 APIs and expect them to compile. Lock the exact version, consult the matching Javadoc, and run a test matrix before changing dependencies.

## 1. Four Concepts That Must Not Be Conflated

| Component | Class / Interface | Role |
| --- | --- | --- |
| **High-level operations API** | `ReactiveVaultOperations`, `ReactiveVaultTemplate` | Read/write KV, manage secrets engines, use Transit, handle sessions per config |
| **Template execution callbacks** | `doWithSession(Function<WebClient,...>)`, `doWithVault(Function<WebClient,...>)` | Drop down to `WebClient` to call Vault endpoints without a high-level API; with/without session |
| **New fluent HTTP client** | `ReactiveVaultClient` (from 4.1) | Send reactive requests with `get/post/put/delete`, `path`, `token`, `namespace`, `retrieve` |
| **Client configuration callback** | `ReactiveVaultClientCustomizer` (from 4.1) | Customize `ReactiveVaultClient.Builder` **when constructing the bean/client**, not when executing a request |

### Contrast with the Synchronous Path

`VaultTemplate` and `VaultOperations` are **imperative** APIs whose callbacks bind to `RestOperations`. `ReactiveVaultTemplate`/`ReactiveVaultOperations` are **reactive** APIs built on Reactor `Mono`/`Flux`, whose historical callbacks bind to `WebClient`.

Spring Vault 4.1 also introduces the **synchronous** `VaultClient` backed by `RestClient`. Despite the similar names, **`VaultClient` does not return a `Mono`**, whereas **`ReactiveVaultClient` returns a publisher/reactive stream**. Mixing them up can break compilation or introduce blocking I/O onto a WebFlux event loop.

### `ReactiveVaultClients` (Plural) Is Not `ReactiveVaultClient`

The utility class `org.springframework.vault.client.ReactiveVaultClients` has existed since **2.0** to create/configure `WebClient` for Vault. It is **not** the fluent interface `org.springframework.vault.client.ReactiveVaultClient` introduced in **4.1**.

| Name | Introduced | Remember |
| --- | --- | --- |
| `ReactiveVaultClients` (plural) | Since 2.0 | Factory/utilities for `WebClient` and endpoints |
| `ReactiveVaultClient` (singular) | Since 4.1 | Fluent client specialized for Vault |
| `ReactiveVaultClientCustomizer` | Since 4.1 | Callback accepting `ReactiveVaultClient.Builder` |

Do not fix an import by adding or removing a trailing `s` and assume it was just a class rename.

## 2. Version Matrix and Usage Strategy

| Spring Vault | Primary Reactive HTTP Layer | Has `ReactiveVaultClient`? | `doWithSession` / `doWithVault` Callback | Recommended Approach |
| --- | --- | --- | --- | --- |
| **2.x / 3.x** | `ReactiveVaultTemplate` with `WebClient` | **No** | `Function<WebClient,...>` | Use `ReactiveVaultOperations` and `WebClient` callbacks where needed |
| **4.0.x** | Reactive template on `WebClient`; Spring Framework 7 baseline | **No** | Still `Function<WebClient,...>` | Verify Spring 7, Jackson, HTTP client, and Template APIs |
| **4.1.x** | `ReactiveVaultClient` + Template can build on the new client | **Yes** | Per 4.1 Javadoc, still `Function<WebClient,...>` | Prefer high-level engine APIs; use fluent client for low-level requests; port customizations properly |
| **Future versions** | Not assumed from these examples | Check Javadoc/release notes | Do not assume callbacks automatically change types | Verify APIs in the exact target version |

**Do not put `ReactiveVaultClient` into a module still on `spring-vault-core:4.0.x`**: the class does not exist in that line. Conversely, when moving to 4.1, do not delete every `doWithSession` assuming it was removed: the API remains documented in 4.1.

### Dependency Compatibility Is More Than One Number

Spring Vault 4.0 raises its baseline to **Spring Framework 7.0**, supporting Jackson 3 alongside Jackson 2 compatibility. The 4.1 line continues on that ecosystem. Therefore, a project on an older Boot/Framework generation cannot simply bump `spring-vault-core` to 4.1 while ignoring:

- **Spring Framework / Spring Boot / Spring Cloud Vault** versions managed by the BOM; avoid mixing incompatible release trains.
- Java runtime and bytecode targets required by each Spring Boot/Framework line.
- Whether Jackson 2 or Jackson 3 is on the classpath; `WebClient` JSON codecs must handle `VaultResponse` and POJOs.
- Reactor, Reactor Netty, HTTP connectors, TLS trust, timeouts, and security patches.
- Legacy deprecated constructors and customizers, especially around `RestTemplate`/`RestOperations` in 4.1.

When using Spring Boot dependency management, verify final resolved versions with `dependency:tree` (Maven) or `dependencyInsight` (Gradle) **during project testing**, rather than pinning versions manually from examples. This lesson is a reference guide; it does not require upgrading every component simultaneously in production.

## 3. Historical Callbacks: `doWithVault` vs. `doWithSession`

`ReactiveVaultOperations` lets you call high-level `read`/`write` APIs, or use callbacks for endpoints not yet abstracted. With callbacks:

- **`doWithVault`**: provides a `WebClient` for operations **without a Vault login session**, such as health/init endpoints allowed by policy or endpoint semantics. Not every endpoint called here is publicly accessible.
- **`doWithSession`**: provides a `WebClient` **within an authenticated session context**; tokens/headers are managed according to Template configuration.

Example compatible with 3.x, 4.0, and the 4.1 Javadoc:

~~~java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class LegacyVaultCallbackReader {

    private final ReactiveVaultOperations vault;

    public LegacyVaultCallbackReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<VaultResponse> readKv2() {
        return vault.doWithSession(webClient ->
                webClient.get()
                        // KV v2 HTTP path:
                        .uri("secret/data/orders/config")
                        .retrieve()
                        .bodyToMono(VaultResponse.class));
    }
}
~~~

The `webClient` argument in the lambda above is **`org.springframework.web.reactive.function.client.WebClient`**, not `ReactiveVaultClient`. Writing `webClient.path(...)` will not compile because traditional `WebClient` uses `uri(...)`.

The `WebClient` callback accepts a URI string; if an application takes a raw absolute URL from untrusted input, a `doWithSession` call could be routed to an unintended server **carrying session credentials**. Use **fixed relative paths or an allowlist**, and never pass user-supplied URLs into an authenticated callback.

### WebClient Changes Can Be Mistaken for Spring Vault Changes

In older codebases, you may encounter:

~~~java
// LEGACY CODE example using WebClient APIs that changed/were deprecated:
// webClient.put()
//     .uri("some/path")
//     .syncBody(request)
//     .retrieve()
//     .bodyToMono(Response.class);
~~~

`syncBody(...)` belonged to earlier `WebClient` versions; when moving to newer Spring Framework versions, use `bodyValue(request)` per the corresponding `WebClient` API:

~~~java
return vault.doWithSession(webClient ->
        webClient.post()
                .uri("transit/encrypt/orders-key")
                .bodyValue(request)
                .retrieve()
                .bodyToMono(VaultResponse.class));
~~~

The snippet assumes `request` already conforms to the Transit contract (for example, `plaintext` must be Base64-encoded) and fits a `Mono<VaultResponse>` return type. **Switching `syncBody` to `bodyValue` is a `WebClient` API change**, not evidence that `doWithSession` changed its callback signature.

## 4. When an Endpoint Has a High-Level API, Do Not Drop to HTTP

Since Spring Vault 3.1, `ReactiveVaultOperations` provides `opsForKeyValue` along with `opsForTransit`/`opsForSys`. For reading KV v2, using the engine-specific API is easier to upgrade and less error-prone with paths:

~~~java
import java.util.Map;

import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class OrdersSecretReader {

    private final ReactiveVaultOperations vault;

    public OrdersSecretReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> currentApiKey() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config") // Logical path; DO NOT prepend data/.
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Required KV secret does not exist")))
                .map(VaultResponse::getRequiredData)
                .flatMap(data -> {
                    Object value = data.get("apiKey");
                    if (value instanceof String key && !key.isBlank()) {
                        return Mono.just(key);
                    }
                    return Mono.error(new IllegalStateException(
                            "KV secret is missing required configuration field"));
                });
    }
}
~~~

This code **does not care whether `ReactiveVaultClient` exists yet** as long as the active version supports `opsForKeyValue`. The KV helper knows the mount is `secret` and the backend is `KV_2`; the `data/` segment is managed by the framework.

### Different Code Layers Carry Different Upgrade Risk

| Code Layer | Depends On | Upgrade Risk |
| --- | --- | --- |
| `opsForKeyValue(...).get(...)` | Spring Vault contract + KV version | Lower, since it has less coupling to HTTP/client details |
| `ReactiveVaultOperations.read("...")` | Vault API path and response shape | Must manage `data/`, JSON shape, and mount paths |
| `doWithSession(webClient -> ...)` | Spring Vault callback contract **and** `WebClient` | Exposed to URI, body, status handling, and codec changes |
| `ReactiveVaultClient.get().path(...)` | New fluent API starting in 4.1 | Does not compile on 4.0; must handle tokens/namespaces and responses |
| Custom raw `WebClient` | Spring Framework, URLs, tokens, codecs, TLS | Easy to miss Vault-specific safety, retries, and session management |

Prefer high-level APIs for KV/Transit/PKI whenever they cover your needs. The fluent client is the right tool for low-level Vault HTTP requests, **not a reason to rewrite all business logic into manual JSON/HTTP**.

## 5. `ReactiveVaultClient` in 4.1: A Dedicated Fluent Client for Vault

The new client lives in `org.springframework.vault.client` and supports `get`, `post`, `put`, `delete`, `method(HttpMethod)`, and a request spec with `path`, `token`, `namespace`, `retrieve`, and `exchangeToMono`/`exchangeToFlux`.

With a configured `VaultEndpoint`, use **`path(...)` for relative paths**: the API blocks passing an absolute URI to `path(...)` so requests cannot escape to servers outside the configured Vault endpoint.

~~~java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;

ReactiveVaultClient client = ReactiveVaultClient.builder()
        .endpoint(VaultEndpoint.create("vault.example.internal", 8200))
        .build();
~~~

This is **example code** and does not open a connection immediately. Production applications must configure appropriate TLS trust and HTTP connectors. **Never assume `ReactiveVaultClient.create()` supplies tokens automatically**: for authenticated APIs, supply tokens via `token(...)` or use `ReactiveVaultTemplate` configured with a `VaultTokenSupplier`.

### Calling KV v2 via the Low-Level Fluent API and Token Supplier

The example below illustrates the `ReactiveVaultClient` (4.1+) and `VaultTokenSupplier` contract; the supplier is backed by a workload identity/session manager rather than a hardcoded string:

~~~java
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class OrdersRawVaultReader {

    private final ReactiveVaultClient client;
    private final VaultTokenSupplier tokens;

    public OrdersRawVaultReader(
            ReactiveVaultClient client, VaultTokenSupplier tokens) {
        this.client = client;
        this.tokens = tokens;
    }

    public Mono<VaultResponse> readKv2Response() {
        return tokens.getVaultToken()
                .flatMap(token -> client.get()
                        .path("secret/data/orders/config")
                        .token(token)
                        .retrieve()
                        .body())
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Vault KV response was empty")));
    }
}
~~~

Because this is a **low-level call**, the KV v2 response still carries Vault's raw JSON wrapper (typically `data.data` holds the secret values). **Do not call `getRequiredData().get("apiKey")` on a raw KV v2 response expecting that field at the top level**; `ReactiveVaultKeyValueOperations` handles that unwrapping for you.

`VaultTokenSupplier.getVaultToken()` returns `Mono<VaultToken>`; a session-managing implementation can cache and renew tokens. Do not perform a fresh login on every request. Unless you truly need low-level HTTP access, injecting `ReactiveVaultOperations` and using high-level engine APIs remains simpler.

### Sending a Request Body with the Fluent Client

Example Transit encryption POST (illustrates request structure only; input data is synthetic):

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

public final class RawTransitEncryptor {

    private final ReactiveVaultClient client;
    private final VaultTokenSupplier tokens;

    public RawTransitEncryptor(
            ReactiveVaultClient client, VaultTokenSupplier tokens) {
        this.client = client;
        this.tokens = tokens;
    }

    public Mono<VaultResponse> encryptExample() {
        String b64 = Base64.getEncoder().encodeToString(
                "demo-only".getBytes(StandardCharsets.UTF_8));

        return tokens.getVaultToken().flatMap(token ->
                client.post()
                        .path("transit/encrypt/orders-key")
                        .token(token)
                        .bodyValue(Map.of("plaintext", b64))
                        .retrieve()
                        .body());
    }
}
~~~

Before using in a real app, ensure the Transit key `orders-key` exists, the workload holds `update` policy on `transit/encrypt/orders-key`, the payload matches the API, and unencrypted data is never logged. For standard Transit operations, consider `ReactiveVaultOperations.opsForTransit()` before hand-crafting HTTP calls.

## 6. Three Callback Types and Signature Differences

This distinction is decisive when updating code across versions:

| Callback | When Invoked | Lambda Parameter | Result |
| --- | --- | --- | --- |
| `ReactiveVaultOperations.doWithSession` | When executing an operation via Template | `WebClient` | A `Publisher` (`Mono`/`Flux`), with session auth |
| `ReactiveVaultOperations.doWithVault` | When executing an operation via Template | `WebClient` | A `Publisher`, without session auth |
| `ReactiveVaultClientCustomizer.customize` (4.1+) | **When building the client bean/builder** | `ReactiveVaultClient.Builder` | `void`; modifies HTTP/Vault configuration |
| `ReactiveVaultClient.exchangeToMono` (4.1+) | When handling an HTTP response | `ClientResponse` | `Mono<V>` after custom response handling |
| `ReactiveVaultClient.ResponseSpec.onStatus` (4.1+) | When status matches a predicate | `ClientResponse` | `Mono<? extends Throwable>` to emit an error |

**There is no mechanical rewrite** from:

~~~java
// Legacy callback: receives WebClient, used to invoke a Vault API.
vault.doWithSession(webClient -> webClient.get()
        .uri("secret/data/orders/config")
        .retrieve()
        .bodyToMono(VaultResponse.class));
~~~

to:

~~~java
// INCORRECT: doWithSession did not suddenly switch its callback to
// ReactiveVaultClient; WebClient does not have a path(...) method.
// vault.doWithSession(client -> client.get()
//         .path("secret/data/orders/config")
//         .retrieve().body());
~~~

When upgrading to 4.1, you can **keep the legacy callback if it still fits**, or deliberately **migrate to the new fluent client** with properly managed token suppliers/sessions. Switching is **moving to a different API**, not an automatic signature change on the old method.

### Client Builder Customization Callback (4.1+)

`ReactiveVaultClientCustomizer` is a functional interface:

~~~java
void customize(ReactiveVaultClient.Builder builder);
~~~

Example configuring the HTTP response decoding memory limit by customizing the underlying `WebClient.Builder`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.ReactiveVaultClientCustomizer;

@Configuration
public class VaultClientTuning {

    @Bean
    ReactiveVaultClientCustomizer vaultResponseSizePolicy() {
        return builder -> builder.configureWebClient(web ->
                web.codecs(codecs -> codecs.defaultCodecs()
                        .maxInMemorySize(512 * 1024)));
    }
}
~~~

This callback runs when the framework **constructs `ReactiveVaultClient` through infrastructure supporting customizer beans** (such as `AbstractReactiveVaultConfiguration`). If you call `ReactiveVaultClient.builder().build()` on your own, **do not assume** customizer beans apply automatically: pass/apply them explicitly or use the Spring-configured client bean.

This example only changes codec buffer size; raising it too high can let an unexpected response consume excessive RAM. Never enable filters that log request bodies or `X-Vault-Token` headers just to debug an upgrade.

### Do Not Confuse Customizers Across HTTP Client Generations

`RestTemplateCustomizer` is the **imperative/RestTemplate** customizer, marked deprecated in Spring Vault 4.1 in favor of `VaultClientCustomizer`/`RestClientCustomizer`. In the **reactive** stack, look at `ReactiveVaultClientCustomizer` or `WebClient` customization depending on scope. These are **configuration** callbacks, completely distinct from `doWithSession`.

Code under audit might use:

~~~text
RestTemplateCustomizer        -> imperative RestTemplate (legacy)
VaultClientCustomizer         -> VaultClient.Builder (4.1+)
RestClientCustomizer          -> RestClient.Builder
ReactiveVaultClientCustomizer -> ReactiveVaultClient.Builder (4.1+)
WebClient customization       -> WebClient.Builder (reactive HTTP)
~~~

Do not blindly change an import in a reactive project to `VaultClientCustomizer` just because `ReactiveVaultClient` sounds similar. Always verify bean types, callback types, and where Spring Vault actually invokes them.

## 7. How `retrieve`, `exchangeToMono`, and `onStatus` Differ

### `retrieve()` for Common Cases

~~~java
Mono<VaultResponse> result = client.get()
        .path("secret/data/orders/config")
        .token(token)
        .retrieve()
        .body();
~~~

`ReactiveVaultClient.ResponseSpec.body()` returns `Mono<VaultResponse>`. You can also use `bodyToMono(SomeType.class)` when the response matches that type. By default, HTTP 4xx/5xx error responses are translated into exceptions in the **`VaultClientResponseException`** family rather than returned as success bodies.

### `exchangeToMono` for Low-Level Status Handling

~~~java
Mono<VaultResponse> response = client.get()
        .path("secret/data/orders/config")
        .token(token)
        .exchangeToMono(raw -> {
            if (raw.statusCode().is2xxSuccessful()) {
                return raw.bodyToMono(VaultResponse.class);
            }
            return raw.createError();
        });
~~~

Inside this callback, `raw` is a **Spring WebClient `ClientResponse`**; you must explicitly decide whether to decode the body or create an error. The Javadoc notes that unconsumed response bodies are released once the callback's publisher completes. Never store `ClientResponse` in a field to read later.

### `onStatus` Expects a Callback Returning `Mono<Throwable>`, Not a Message

~~~java
Mono<VaultResponse> response = client.get()
        .path("secret/data/orders/config")
        .token(token)
        .retrieve()
        .onStatus(status -> status.value() == 429,
                ignored -> Mono.just(
                        new IllegalStateException("VAULT_RATE_LIMITED")))
        .body();
~~~

This snippet illustrates the callback signature: `onStatus(Predicate<HttpStatusCode>, Function<ClientResponse, Mono<? extends Throwable>>)`. The callback can map specific statuses to distinct errors; do not collapse every 4xx into a single error type just to make a test pass. For diagnostics, keep the original exception/cause on protected internal channels, but **never log raw response bodies, tokens, or secrets to logs or HTTP outputs**.

An important nuance when reading older blog posts: `WebClient.retrieve().onStatus(...)` and `ReactiveVaultClient.ResponseSpec.onStatus(...)` look similar in shape, yet belong to **two different receiver types**. Seeing `ClientResponse` in the callback does not turn `ReactiveVaultClient` into `WebClient`.

## 8. Paths, Endpoints, and Tokens: Upgrading Without Shifting Trust Boundaries

### Why Use `path(...)` with a Fixed Endpoint?

The new client is built around relative Vault paths and rejects absolute URLs in `path(...)` when a `VaultEndpoint` is configured. This mitigates SSRF and token-leakage bugs common when raw `WebClient` callbacks accept arbitrary URLs.

~~~java
// CORRECT: path is a Vault relative path, fixed in code or allowlisted.
client.get()
        .path("secret/data/orders/config")
        .token(token)
        .retrieve()
        .body();
~~~

However, `ReactiveVaultClient` also exposes `uri(URI)` and can accept absolute URIs in intentional use cases. **Do not assume every request is unconditionally protected simply because you adopted the new client**. If user-controlled parameters can reach `uri(...)`, you must still block non-Vault hosts, path traversal, path escapes, and unauthorized namespaces.

### Tokens and Sessions Must Be Tracked After Migration

`ReactiveVaultTemplate` adds new constructors in the 4.1 line, for example:

~~~java
// Spring Vault 4.1+; beans must be properly configured beforehand.
ReactiveVaultTemplate template =
        new ReactiveVaultTemplate(client, vaultTokenSupplier);
~~~

Accepting `ReactiveVaultClient` alongside `VaultTokenSupplier` lets the template attach tokens per the configured flow. Conversely, when using `ReactiveVaultClient` **directly**, your code must pass `token(token)` for authenticated endpoints. Never skip this step and then misdiagnose every HTTP 403 as a role policy error.

Ensure workload authentication keeps working with the exact **auth mount path**, policies, and Vault namespace. For Kubernetes/AppRole, test actual login/renew/re-login behavior after upgrading rather than testing only that `ReactiveVaultClient` instantiates.

### Connection Security Compatibility

When building `ReactiveVaultClient` with a custom builder:

- Configure `VaultEndpoint` with the exact host, port, and scheme.
- Use an HTTP connector with proper TLS trust and hostname verification; never use trust-all certificates.
- Preserve the right namespace when using Vault Enterprise/HCP Vault.
- Retain timeouts, connection pool limits, required request headers, and HTTP codecs from the previous setup.
- Never call `.block()` on a Reactor event loop in WebFlux, as it breaks non-blocking execution and can stall threads.

## 9. Error and Retry Differences Across Versions

In the 4.1 fluent client, response errors are represented by the `org.springframework.vault.client.VaultClientResponseException` hierarchy (a subclass of `VaultException`), exposing `getStatusCode()` and related metadata. From earlier `WebClient` callbacks, thrown exceptions could be `WebClientResponseException`, `VaultException`, or other wrappers depending on API and version.

| Scenario | Upgrade Risk | How to Verify |
| --- | --- | --- |
| `404` reading missing KV path | `Mono.empty()` vs. error signal may differ between engine APIs and raw HTTP | Test the endpoint via both high- and low-level APIs and lock in the desired contract |
| `403` insufficient policy | Exception class/metadata changes | Assert status via typed APIs instead of parsing message strings |
| `429` rate limit | Retries can amplify request storms when many pods start at once | Use backoff/jitter/deadlines and verify max retry attempts |
| `500/503` from Vault | `onStatus` and `exchangeToMono` must emit proper error signals | Verify response-to-error-signal mapping |
| Timeouts or TLS errors | May originate in the HTTP connector without an HTTP status | Preserve causes and distinguish I/O errors from permission denials |
| Vault returns 204 / no body | `Mono.empty()` may be a valid result for write operations | Do not treat every empty response as an error |
| Invalid absolute URI in `path` | The new client rejects it early | Fix callers to use relative paths; do not remove the guard |

Never apply `onErrorResume(e -> Mono.empty())` across **all errors**: a 403 policy error or Vault outage can get swallowed as “secret does not exist”, causing the app to boot with missing configuration. Convert to empty only when the business contract explicitly allows an absent secret and the error class/status has been verified.

For endpoints that **issue PKI certificates, rotate Transit keys, or create dynamic credentials**, retrying after a timeout can cause side effects if Vault processed the first request and only the response was lost. Never copy a `GET KV` retry policy blindly onto every `POST`.

## 10. Step-by-Step Migration Checklist

To upgrade from 3.x/4.0.x to 4.1.x, follow this sequence:

1. **Inventory dependencies:** Lock versions of `spring-vault-core`, Spring Framework/Boot/Cloud, Jackson, Reactor, and HTTP connectors. Record a working baseline before making changes.
2. **Find all callbacks:** Locate `doWithSession`, `doWithVault`, `WebClientCustomizer`, `WebClientBuilder`, `RestTemplateCustomizer`, manual `WebClient` creation, and custom clients.
3. **Classify callbacks:** Request-execution callback (`WebClient`) vs. builder-configuration callback? Never swap imports by name similarity alone.
4. **Prefer engine APIs:** For routine KV/Transit/PKI reads, consider migrating to `ReactiveVaultOperations` to reduce coupling to HTTP.
5. **Evaluate whether the 4.1 client is truly needed:** When custom HTTP APIs are required, adopt `ReactiveVaultClient` with explicit `path`, `token`/`VaultTokenSupplier`, and exception handling.
6. **Migrate customizations to the right layer:** Check `ReactiveVaultClientCustomizer`, `WebClient.Builder`, TLS connectors, and namespaces; confirm customizer beans actually run.
7. **Update legacy `WebClient` calls:** Migrate `syncBody` to `bodyValue`, and verify status handlers, Reactor operators, and JSON decoding.
8. **Test auth/URI boundaries:** Verify fixed endpoints, relative paths, and proper policies on KV v2/Transit/PKI; test malicious URLs to confirm rejection.
9. **Test failure modes:** 403, 404, 429, 5xx, timeouts, empty bodies, TLS errors, expired tokens, cancellations, and retries.
10. **Roll out via canary:** Measure latency, error rates, token/lease counts, and session logins/re-logins; roll back to the previous artifact/dependencies if gates fail.

Avoid bundling unrelated changes (switching HTTP clients, bumping Jackson, altering Vault auth roles, changing KV paths) in a single commit/release whenever they can be separated. Isolating changes makes root-cause analysis straightforward when something breaks.

### Testing with `StepVerifier`

`StepVerifier` asserts that a `Mono` emits the expected value or error. The example below assumes a `ReactiveVaultOperations` bean pointing to a test Vault instance holding KV v2 `secret/orders/config` with a synthetic `apiKey`; **never use real secrets in tests**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultOperations;
import reactor.test.StepVerifier;

final class VaultReactiveCompatibilityTest {

    private final ReactiveVaultOperations vault;

    VaultReactiveCompatibilityTest(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    @Test
    void readsExpectedKv2Structure() {
        OrdersSecretReader reader = new OrdersSecretReader(vault);

        StepVerifier.create(reader.currentApiKey())
                .expectNext("DEMO_ONLY_NOT_A_REAL_SECRET")
                .verifyComplete();
    }
}
~~~

This `@Test` snippet illustrates only the Reactor assertion; running it requires proper JUnit/Spring test injection (such as a Spring test context or fixture-invoked constructor) and a provisioned test Vault. Do not treat it as a standalone zero-fixture test class.

### Callback/Client Regression Matrix

| Test | Legacy `WebClient` Callback | `ReactiveVaultClient` 4.1 | Expectation |
| --- | --- | --- | --- |
| Successful KV v2 GET | `doWithSession(...uri...)` | `get().path(...).token(...).retrieve().body()` | Reads `data.data` without logging secrets |
| KV v2 via engine API | `opsForKeyValue(...).get(...)` | Continues using engine API | Consistent business outcome |
| Missing Vault token | Session manager fails | Raw client omits `token` | Auth/authorization error returned; no fallback dummy token |
| Token renew or re-login | Reactive session manager | Token supplier for low-level client | Does not re-login per request |
| 404 / 403 / 429 | WebClient/template response | `VaultClientResponseException`/handler | Classified by status/type, not message parsing |
| Untrusted absolute URL | Raw callback risk | Fixed `path` rejects absolute URLs | No request ever leaves to non-Vault hosts |
| HTTP 204 no body | May emit `Mono.empty()` | May emit `Mono.empty()` | Write-operation contract clearly defined |
| Headers/namespaces | WebClient/Template config | Builder `defaultNamespace`/request `namespace` | Scoped to right namespace without token leaks |
| Network drop/TLS failure | `WebClient` I/O error | New connector/client | Cause preserved and bounded by deadline |
| Pre/post canary | Track p95, errors, and sessions | Same telemetry suite | No spike in 403 rate or abnormal token churn |

In security tests, capture outgoing requests via a fake Vault server or HTTP test transport and verify exact **host, path, token header, and namespace header**. Avoid dumping full requests into test logs when requests contain secrets, JWTs, or Vault tokens. When correlation is needed, log only fixed operation names and synthetic request IDs.

## 11. Review Questions

1. How do `ReactiveVaultClients` and `ReactiveVaultClient` differ in signature, release introduced, and responsibility?
2. Why does the arrival of `ReactiveVaultClient` in Spring Vault 4.1 **not** mean `doWithSession` changed its `WebClient` callback to `ReactiveVaultClient`?
3. Distinguish `ReactiveVaultClientCustomizer` from `doWithSession` and `exchangeToMono`; when is each invoked?
4. When upgrading from 4.0 to 4.1, why will `ReactiveVaultClient.get().path(...)` fail to compile on the older release?
5. When calling `ReactiveVaultClient` directly, where does the token come from, and how does `VaultTokenSupplier` differ from hardcoding a token?
6. When reading KV v2, why is `ReactiveVaultOperations.opsForKeyValue(...).get("orders/config")` easier to maintain than raw `GET secret/data/orders/config`?
7. When replacing `WebClient.syncBody(...)` with `bodyValue(...)`, which library's API change are you addressing?
8. Why should you prefer `path(...)` with a configured `VaultEndpoint` and still exercise caution with `uri(URI)`?
9. Is a `Mono.empty()` after HTTP 204 always an error? How do you verify the contract?
10. What tests would you run to ensure a migration causes no login storms, policy failures, token leaks to wrong hosts, or secret exposure?

## 12. Key Takeaways

**Spring Vault 4.1 adds `ReactiveVaultClient`; it does not immediately replace `ReactiveVaultOperations`.** High-level APIs remain the best fit for KV, Transit, and standard secrets engine tasks. The `doWithSession`/`doWithVault` callbacks continue using `WebClient` in the 4.1 Javadoc; the new `ReactiveVaultClientCustomizer` receives `ReactiveVaultClient.Builder` for configuration, while `exchangeToMono`/`onStatus` handle individual responses.

During upgrades, check **exact dependency versions, exact callback signatures, tokens/sessions, relative paths, namespaces, TLS, and error mapping**. Adopt the new fluent client intentionally rather than blindly swapping imports. Require compilation, integration, failure/security, and canary checks before production so an API upgrade never turns into a Vault auth outage or token leak.

### References

- [Spring Vault — Reactive Infrastructure and Execution Callbacks](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault — `ReactiveVaultClient` API (4.1.x)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html)
- [Spring Vault — `ReactiveVaultClient.ResponseSpec` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.ResponseSpec.html)
- [Spring Vault — `ReactiveVaultClientCustomizer` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClientCustomizer.html)
- [Spring Vault — `ReactiveVaultOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [Spring Vault — `ReactiveVaultTemplate` Constructors](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Spring Vault — Dependencies and Spring Framework Baseline](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
- [Spring Vault — Deprecated APIs](https://docs.spring.io/spring-vault/reference/api/java/deprecated-list.html)
- [Spring Blog — Evolving Spring Vault: Introducing VaultClient (2025-12-26)](https://spring.io/blog/2025/12/26/evolving-spring-vault/)
- [Spring Blog — Spring Vault 4.1 Generally Available (2026-06-10)](https://spring.io/blog/2026/06/10/spring-vault-4-1-available/)
