# Migrating Legacy RestTemplate APIs to the Right Target Option in Spring Vault

## 1. The Upgrade Problem: More Than Renaming the HTTP Client Class

In the **SPRING_VAULT** module, Java applications use `VaultTemplate`/`VaultOperations` to interact with HashiCorp Vault: KV secrets, workload authentication, tokens/leases, Transit encryption, PKI, error handling, and integration tests. Legacy code may customize `RestTemplate` underneath Spring Vault or call `RestOperations` directly inside `doWithSession()` callbacks. When upgrading the library, you should not mechanically find-and-replace every `RestTemplate` occurrence with `RestClient`.

The real challenge is **selecting the abstraction appropriate for the target version line**, while preserving safety properties: a fixed endpoint, HTTPS/TLS, namespace, workload identity, `X-Vault-Token` header, JSON mapping, HTTP error semantics, and token/lease lifecycle.

Example service code in use:

```java
VaultResponse response =
        vaultOperations.read("secret/data/orders/config");
```

When upgrading Spring Vault from 3.x to 4.1, the business logic above **does not necessarily require API changes**. `VaultOperations` remains the primary interface and `VaultTemplate` still provides domain operations. What requires closer inspection and modification is **client initialization, the HTTP layer, customizations, low-level callbacks, error handling, and compatible dependencies**.

Conversely, legacy code that accesses `RestTemplate` directly may set token headers manually, use absolute URIs, or attach interceptors, a `ResponseErrorHandler`, or retry logic. Switching to a new client without testing can cause an authentication header to vanish—or worse, be sent to an unauthorized endpoint.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish supported options across Spring Vault **3.x**, **4.0**, and **4.1**.
- Decide when to **keep `VaultOperations`** and when to use **`VaultClient`**, **`RestClient`**, or the reactive stack.
- Migrate configuration from `RestTemplateBuilder`/`RestTemplateCustomizer` to the target-line API.
- Preserve authentication, namespaces, TLS, timeouts, serialization, and error semantics.
- Plan the upgrade, run regression tests, spot deprecated APIs, and verify security patches.

## 2. Version Map: Pick the Right Target Line Before Editing Code

**Documentation reference date: 2026-11-25.** Per Spring's **2026-11-19** announcement, two maintenance releases are **Spring Vault 4.0.5** and **4.1.2**. They include the fix for **CVE-2026-41698 — Path Traversal via unsanitized secret path parameter**. This is point-in-time information, not a guarantee that these versions will remain the latest in the future.

| Spring Vault Line | HTTP Layer / Primary Choice | Migration Decision from Legacy Code |
| --- | --- | --- |
| **3.x** (e.g., 3.2.x) | `VaultTemplate` backed by `RestTemplate`; supports `RestTemplateBuilder` and `RestOperations` callbacks | Keep compatible APIs if not yet upgrading dependencies; isolate manual HTTP code for easier migration later |
| **4.0.x** | Adds `RestClientBuilder` and `VaultTemplate(RestClientBuilder, ...)` constructor; domain APIs continue working | If targeting 4.0, consider `RestClientBuilder`; do not use `VaultClient` as it **only exists from 4.1** |
| **4.1.x** | Adds **`VaultClient`** (sync) and **`ReactiveVaultClient`** (reactive); `VaultTemplate` builds on `VaultClient` | Prefer `VaultOperations` for domain calls or `VaultClient` for low-level Vault HTTP; many `RestTemplate` APIs are **deprecated** |
| **Same-line patches** | Major APIs generally remain stable while security/bug fixes land | Apply organization-approved patches and re-run regression/security tests |

**Deprecated is not removed:** for example, `RestTemplateBuilder`, `RestTemplateCustomizer`, `RestTemplateFactory`, certain `VaultTemplate` constructors, and `VaultClients.createNamespaceInterceptor` are marked **deprecated as of 4.1**, which **does not mean all of them are immediately removed in 4.1**. Deprecation signals that you should plan migration before a future major/minor release removes them.

### 2.1. Ecosystem Compatibility Matters as Much as the API

Do not choose a Spring Vault version in isolation from the rest of the stack:

| Component | What to Check |
| --- | --- |
| **Java runtime** | Spring Vault 4.1 requires Java **17+**; verify the baseline for your target line |
| **Spring Framework** | The 4.1 line uses the Spring Framework **7.x** generation; choose patch versions matching the dependencies documentation |
| **Spring Boot / Spring Cloud Vault** | Use a **compatible** BOM/release train rather than forcing a version override on `spring-vault-core` alone |
| **Jackson** | Verify `jackson-databind` and JSON converters; Spring Vault 4.x supports Jackson 2/3 depending on classpath, **preferring Jackson 3 when both are present** |
| **HTTP stack** | Apache HttpClient, JDK HttpClient, Jetty, Reactor Netty, etc., along with timeouts, pools, and TLS |
| **Vault server/engine API** | Mounts, KV v1/v2, Transit, PKI, tokens/leases, namespaces, and ACL permissions |

In particular, **Spring Vault 4.x does not always pull in Jackson automatically as a mandatory dependency**. For clients sending/receiving JSON, ensure a compatible converter is present. A successful build alone does not prove JSON payloads from KV/Transit/PKI will serialize and deserialize properly at runtime.

## 3. Rules for Choosing an Abstraction by Actual Need

| Need | Preferred Choice | Rationale |
| --- | --- | --- |
| Read/write KV, Transit, PKI, tokens, leases, or system APIs already covered | **`VaultOperations`/`VaultTemplate`** | Reduces HTTP boilerplate, reuses `SessionManager` and domain semantics |
| Call a Vault endpoint lacking a domain API in **Spring Vault 4.1+** | **`VaultClient`** | Fluent, Vault-aware for endpoints/namespaces/tokens, supports response wrappers |
| Call a low-level Vault endpoint in **4.0.x** | `RestClientBuilder` + `VaultTemplate` or properly configured `RestClient` | `VaultClient` does not exist yet |
| Legacy custom `RestTemplate` on **3.x** | Keep and isolate behind an adapter | Premature to adopt APIs introduced only in 4.0/4.1 |
| Framework-level code needing full HTTP control | `RestClient` + self-managed endpoint/TLS/auth | Flexible, but caller owns paths/headers/JSON/errors |
| Reactive WebFlux applications | **`ReactiveVaultOperations`** for domain; **`ReactiveVaultClient`** from 4.1 for low-level Vault HTTP | Avoids calling blocking clients on the event loop |
| Apps using **Spring Cloud Vault auto-configuration** | Keep framework beans/configs and version-appropriate customizers | Avoids building a second redundant client/session manager |

**There is no reason to blindly replace `VaultTemplate` with raw `RestClient`.** `RestClient` is Spring Framework's general-purpose HTTP API; it is unaware of Vault policies, token refresh, Vault-specific errors, versioned KV, or engine response formats. `VaultClient` is Vault-specific, yet **when used directly you must still supply identity or integrate authentication properly**.

## 4. Before Upgrading: Find Where Code Actually Depends on RestTemplate

Inspect the following patterns within the module being upgraded:

1. `VaultTemplate(RestTemplateBuilder, ...)` or `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, ...)` constructors.
2. `RestTemplateCustomizer`, `RestTemplateFactory`, and `RestTemplateRequestCustomizer`.
3. Direct calls to `VaultClients.createRestTemplate()` or `createNamespaceInterceptor()`.
4. `VaultTemplate` subclasses overriding `doCreateRestTemplate()`, `doCreateSessionTemplate()`, or `doCreateRestClient()`.
5. `vaultOperations.doWithVault(...)`/`doWithSession(...)` callbacks using `RestOperations`.
6. Manual injection of `X-Vault-Token`, `X-Vault-Namespace`, response wrapping, and HTTP error handlers.
7. Manual configuration of TLS truststores, hostname verification, proxies, connection pools, retries, and connect/read timeouts.
8. Multiple `RestTemplate` instances serving two distinct endpoints: **Vault** and **cloud metadata services** (AWS/Azure/GCP). These are two separate trust domains that must stay isolated.

Do not stop at searching imports. Build a table mapping “**component → purpose → auth/session owner → target API → regression test**”. Some systems use `RestTemplate` to call Vault via `doWithSession`, while also using `RestTemplate` to authenticate against Azure instance metadata. Moving both onto a single shared `VaultClient` would be wrong: `VaultClient` must stay scoped to the Vault server, whereas cloud metadata belongs on a separate HTTP client/connector.

### Warning About Secret Paths

Every path assembled from external input must be **validated and constrained via an allowlist**. Never let callers pass arbitrary absolute URIs, `../`, `..` path segments, or dangerous percent-encoding into a Vault endpoint. `VaultClient` 4.1 enforces a stricter relative-path model, yet **paths passed through `VaultOperations` and legacy configurations still need validation against the API contract**. Run a patched version and write explicit tests for traversal cases.

## 5. Example: Upgrading Client Configuration from 3.x to 4.1

In these examples, `endpoint`, `requestFactory`, and `sessionManager` come from trusted application configuration. `requestFactory` already configures appropriate **HTTPS/TLS, trust material, timeouts, and connection management**. Do not downgrade these to plain HTTP without TLS just to shorten sample code.

### 5.1. 3.x Style Code: RestTemplateBuilder

```java
// Spring Vault 3.x — legacy pattern to identify during upgrades.
import org.springframework.vault.client.RestTemplateBuilder;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.http.client.ClientHttpRequestFactory;

RestTemplateBuilder oldBuilder = RestTemplateBuilder.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory);

VaultOperations operations =
        new VaultTemplate(oldBuilder, sessionManager);

VaultResponse response =
        operations.read("secret/data/orders/config");
```

In this setup, authentication normally flows through `SessionManager` and the interceptor attached by `VaultTemplate` to the underlying HTTP client. If the application also injects `X-Vault-Token` in its own interceptor, understand why before removing it; double injection can cause conflicts or send stale tokens.

### 5.2. Target 4.0.x: RestClientBuilder Is the Right Step

```java
// Spring Vault 4.0.x — RestClientBuilder is available starting in 4.0.
import org.springframework.vault.client.RestClientBuilder;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

RestClientBuilder builder = RestClientBuilder.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory);

VaultOperations operations =
        new VaultTemplate(builder, sessionManager);

VaultResponse response =
        operations.read("secret/data/orders/config");
```

If your target is **4.0.5**, this is a viable option. Do not import `VaultClient` in a 4.0 project since that class was introduced in 4.1. Having `RestClientBuilder` does not mean every custom `RestTemplate` interceptor or error handler will work unchanged; port them to the new builder API and test on the wire.

### 5.3. Target 4.1.x: VaultClient + VaultTemplate

```java
// Spring Vault 4.1.x — recommended client construction.
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory)
        .defaultNamespace("team-a/") // Only when using this Vault namespace
        .build();

VaultOperations operations =
        new VaultTemplate(client, sessionManager);

// Business domain calls do not need rewriting:
VaultResponse response =
        operations.read("secret/data/orders/config");
```

The `VaultTemplate(VaultClient, SessionManager)` constructor is available from **4.1**. If you do not use Vault namespaces, **omit** `.defaultNamespace("team-a/")`. `SessionManager` should be managed consistently by the framework: if the app uses Spring Cloud Vault, let auto-configuration create and own the session manager instead of declaring a duplicate manager.

**Do not confuse** `new VaultTemplate(client, sessionManager)` with `new VaultTemplate(client)`: the single-argument constructor is meant for scenarios where Vault authentication is not managed inside the template (for example, a Vault Agent proxy already handles authentication). Do not use it when the application still needs to attach tokens from `SessionManager`.

### 5.4. 4.1 Variant Built Directly from ClientAuthentication

If you are building a plain Java lab without a `SessionManager` bean, `VaultTemplate` also provides a constructor accepting `ClientAuthentication`:

```java
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

// "test-token-only" is a test-environment fixture; never use in production.
VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory)
        .build();

VaultOperations operations = new VaultTemplate(
        client, new TokenAuthentication("test-token-only"));
```

`TokenAuthentication` with a static token is convenient for tests, but it cannot obtain a new token once the token expires. Long-lived workloads should use **Kubernetes auth, AppRole, JWT**, or another suitable mechanism with session lifecycle managed by Spring Vault.

## 6. When to Use VaultClient Directly Instead of RestOperations Callbacks?

### 6.1. Prefer Domain Operations First

Legacy code might use a callback:

```java
// Legacy example: using a REST callback for a custom endpoint.
VaultResponse response = vaultOperations.doWithSession(rest ->
        rest.getForObject("auth/token/lookup-self", VaultResponse.class));
```

For endpoints already covered by `VaultOperations`, a callback is often **unnecessary**. For instance, reading token metadata can simply use:

```java
VaultResponse response =
        vaultOperations.read("auth/token/lookup-self");
```

This still uses the template's `SessionManager` to supply the Vault token and send the path to the Vault server. Where a more specialized API exists—such as `opsForKeyValue`, `opsForTransit`, `opsForPki`, or `opsForToken`—prefer it to cut down manual JSON/URL handling.

### 6.2. Using VaultClient for Low-Level Vault HTTP in 4.1+

When calling a newer endpoint or one without a domain wrapper, `VaultClient` supports fluent requests:

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import java.util.Map;

// Example uses a test token fixture only.
// Real apps should obtain valid tokens via an auth/session manager.
VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory)
        .build();

VaultResponse result = client.post()
        .path("transit/encrypt/orders")
        .token(VaultToken.of("test-token-only"))
        .body(Map.of("plaintext", "c2FtcGxl"))
        .retrieve()
        .requiredBody();
```

`plaintext` in a Transit request must be **Base64-encoded plaintext bytes**; `c2FtcGxl` is Base64 for `sample`. Never pass raw plaintext or log real plaintext.

`VaultClient` sits below `VaultTemplate`: when called directly as shown above, **the caller must supply the token** via `.token(...)` if the endpoint requires authentication. Do not assume that having a `VaultTemplate` elsewhere in the app will cause an independent `VaultClient` to attach or renew tokens automatically. Integrate `SessionManager` appropriately for business logic instead of holding raw tokens inside business methods.

### 6.3. Why Not Switch Directly to Plain RestClient?

`RestClient` can make HTTP calls to Vault, but it lacks Vault-specific helpers for tokens/namespaces and leaves URI/serialization to the caller:

```java
// Spring Framework RestClient — plain HTTP, illustrative test snippet only.
import org.springframework.web.client.RestClient;

RestClient rest = RestClient.builder()
        .baseUrl("https://vault.example.test:8200")
        .build();

VaultResponse result = rest.get()
        .uri("/v1/secret/data/orders/config")
        .header("X-Vault-Token", "test-token-only")
        .retrieve()
        .body(VaultResponse.class);
```

This is **not a complete production configuration**: it lacks token/renewal management, namespaces, environment-specific TLS trust, timeouts, error mapping, and retry policy. `RestClient` makes sense when writing framework/HTTP integration code where you intentionally own the entire contract; for business apps already using Spring Vault, `VaultClient` or `VaultOperations` is usually a better fit.

## 7. Migrating RestTemplateCustomizer and Namespace Configuration

When upgrading from 3.x/4.0 to 4.1, watch for these **deprecated** pieces:

| Legacy API / Configuration Style | Target Equivalent in 4.1 | What to Preserve |
| --- | --- | --- |
| `RestTemplateBuilder` | `VaultClient.Builder` or `RestClientBuilder` as an interim step | Endpoint, request factory, timeouts, converters |
| `RestTemplateCustomizer` | **`VaultClientCustomizer`** (preferred for Vault) or `RestClientCustomizer` for the HTTP layer | Interceptors and specialized behaviors |
| `RestTemplateFactory` | `VaultClient`/`RestClientBuilder` configuration mechanism | Lifecycle and configuration ownership |
| `RestTemplateRequestCustomizer` | `ClientHttpRequestInitializer` via `RestClient` configuration | Appropriate headers/metadata and scoping |
| `VaultClients.createNamespaceInterceptor(...)` | `VaultClient.Builder.defaultNamespace(...)` or `RequestHeadersSpec.namespace(...)` | Correct namespace per workload |
| Overriding `doCreateRestTemplate()` | Use `VaultClient.Builder` and proper HTTP configuration | Any customization still required |
| Custom `ResponseErrorHandler` | `VaultClient` error handling / `onStatus` using the new API | `403`/`404`/`5xx` classification without data leaks |

### 7.1. VaultClientCustomizer Example (4.1)

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration
class VaultClientCustomization {

    @Bean
    VaultClientCustomizer teamNamespaceCustomizer() {
        return builder -> builder.defaultNamespace("team-a/");
    }
}
```

This snippet assumes the app uses **Spring Vault configuration infrastructure that consumes `VaultClientCustomizer` beans**. If the app invokes `VaultClient.builder()...build()` completely manually, customizer beans will **not apply automatically**: call `customizer.customize(builder)` or configure the builder directly before calling `build()`.

Also avoid deriving namespaces from unvalidated user-supplied headers. Namespaces must be bound to an authenticated workload/tenant identity.

### 7.2. Common Bug: Legacy HTTP Interceptors Silently Skipped

In 3.x code, a `ClientHttpRequestInterceptor` on `RestTemplate` might inject custom headers, trace IDs, client certificate handling, or URL rewrites. When moving to `VaultClient`, do not assume that interceptor automatically runs on every client. Verify whether the legacy behavior is still needed, and move what is required into `VaultClient.Builder.configureRestClient(...)` or `requestFactory(...)`.

**Example:** legacy code accidentally injects a static `X-Vault-Token` from config inside an interceptor. The goal of upgrading is to **eliminate that bug** and let the session manager and `VaultTemplate` manage tokens. Do not port a static-token interceptor blindly to the new builder, as it introduces security risks and token-refresh failures.

## 8. Reactive: Do Not Fix Sync Code by Wrapping in Mono

For Spring WebFlux systems or reactive applications, base your choice on the actual call model:

- `ReactiveVaultOperations`/`ReactiveVaultTemplate` is the reactive domain API present prior to 4.1.
- `ReactiveVaultClient` (from **4.1**) builds on `WebClient` and provides a Vault-specific fluent request API.
- `RestClient`/`VaultClient` are **blocking/synchronous**. Never use `Mono.just(vaultOperations.read(...))` on an event loop: the HTTP call has already blocked before the `Mono` is even constructed.

Illustrative reactive example in 4.1:

```java
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.support.VaultToken;

// Isolated API example, not a full reactive session manager.
ReactiveVaultClient client = ReactiveVaultClient.builder()
        .endpoint(VaultEndpoint.create("vault.example.test", 8200))
        .build();

var mono = client.get()
        .path("secret/data/orders/config")
        .token(VaultToken.of("test-token-only"))
        .retrieve()
        .body();
```

In real environments, authentication/rotation must still be managed via reactive authentication/session handling or `ReactiveVaultTemplate`; the snippet above only illustrates a request to a configured endpoint. With `ReactiveVaultClient`, ensure TLS, the `WebClient` connector, and converters are properly configured.

If you are on an older version that lacks `ReactiveVaultClient`, do not import that class just because a 4.1 guide mentions it.

## 9. Preserving Error and Response Semantics

Switching HTTP adapters can alter how exceptions are thrown, especially if legacy code used a custom `ResponseErrorHandler`.

| Client Layer | Errors / Statuses to Watch |
| --- | --- |
| Direct `RestTemplate` | Commonly throws `HttpStatusCodeException` or resource access errors; depends on error handler |
| Direct `RestClient` | Commonly throws `RestClientResponseException`/`HttpClientErrorException`/`HttpServerErrorException` |
| **`VaultClient` 4.1+** | May throw **`VaultClientResponseException`** carrying status, headers, and response body if present |
| **`VaultTemplate`** | Continues translating errors into `VaultException` or specialized subclasses |
| **Missing read** | `VaultOperations.read(path)` can return `null`; `readRequired(path)` (from 4.0) throws `SecretNotFoundException` |

Diagnostic example in a low-level 4.1 adapter:

```java
import org.springframework.vault.VaultException;
import org.springframework.vault.client.VaultClientResponseException;

try {
    VaultResponse result = vaultClient.get()
            .path("secret/data/orders/config")
            .token(workloadToken)
            .retrieve()
            .requiredBody();
    // Process data according to the KV v2 schema.
} catch (VaultClientResponseException ex) {
    int status = ex.getStatusCode().value();
    // Log only the status code + sanitized operation/path template;
    // DO NOT log ex.getResponseBodyAsString() verbatim.
    throw new IllegalStateException(
            "Vault request failed with HTTP status " + status);
} catch (VaultException ex) {
    throw new IllegalStateException(
            "Vault client failed without a confirmed HTTP status");
}
```

`VaultClientResponseException` can also represent response conversion or I/O errors in specific cases; if there was no real HTTP response, avoid fabricating a status like `500` in metrics. The example above illustrates status handling and does not replace your service's failure taxonomy or retry budget.

**Important:** A `404` from a KV read can mean something different from a `404` from PKI, token, or issuer endpoints. A `403` may reflect missing permissions or an invalid session. A `503` may allow bounded retries for KV reads, whereas `GET database/creds/role` can **create a new lease**, so blind retries can mint duplicate credentials. Keep functional tests aligned by endpoint type, not HTTP method alone.

### 9.1. Raw Responses and JSON Converters

Maintain a test suite with realistic JSON responses for KV v1/v2, Transit, PKI, and auth login. In KV v2, actual values usually reside under `response.data.data`, not a single-level `response.data`. In Spring Vault 4.x, Jackson 2/3 configuration can affect how `Map`s, integers, and POJOs are mapped; compare actual runtime data types, not merely whether the response body is non-empty.

For responses without a body (`204`), `VaultClient.ResponseSpec.body()` can return `null`, whereas `requiredBody()` requires a body and fails if missing. Choose the method matching the endpoint contract; do not turn every `204` into an unnecessary error.

## 10. Security During API Migration

### 10.1. Preventing Token/Namespace Leakage to the Wrong Host

`VaultClient` provides a **relative-path model bound to a single `VaultEndpoint`**. This is a security improvement over low-level callbacks accepting arbitrary URIs. Even so, you must still validate inputs passed to `VaultOperations` and manual HTTP code.

Checklist:

- Obtain the Vault **hostname and scheme** from trusted configuration—typically HTTPS with server certificate verification enabled.
- Never accept full Vault URLs/paths supplied by external requests.
- Reject `../`, unusual encoding sequences, or absolute URLs in secret path segments.
- Never attach a static `X-Vault-Token` to a `RestClient` shared across multiple hosts.
- Never route requests carrying Vault tokens to cloud metadata endpoints (AWS/Azure/GCP) or vice versa.
- Never log raw tokens, KV secrets, Transit plaintext, private keys, auth headers, or unsanitized error bodies.
- Verify token/lease renewal after upgrading; do not rely solely on a single successful HTTP request.

### 10.2. Security Patches Are Part of the Definition of Done

Spring announced on **2026-11-19** that **4.0.5** and **4.1.2** fix **CVE-2026-41698**, involving path traversal when secret paths are unsanitized. Upgrading code from `RestTemplate` to `VaultClient` **does not substitute for upgrading dependencies to patched versions**; inspect your dependency tree/lockfile and run path-injection tests in CI.

To prevent traversal by design, keep path templates fixed in code:

```java
// Allow reading config keys only for approved services.
Set<String> allowedServices = Set.of("orders", "billing");

if (!allowedServices.contains(serviceName)) {
    throw new IllegalArgumentException("Unsupported service");
}

String path = "secret/data/" + serviceName + "/config";
VaultResponse result = vaultOperations.read(path);
```

This example uses a **closed allowlist** rather than attempting to sanitize arbitrary input paths. For dynamic keys containing delimiters or international characters, design mapping and path normalization carefully with dedicated tests; never simply replace `../` and assume safety.

## 11. Regression Testing After Changing the Client

Combine **HTTP contract tests** using WireMock/MockWebServer with **integration tests** against a real Vault instance in a sandbox. Both test layers catch different classes of bugs.

### 11.1. Wire Contract Test Matrix

| Scenario | What Must Remain True |
| --- | --- |
| KV v2 read | `GET /v1/secret/data/orders/config`, valid token header, `data.data` response schema |
| KV v2 CAS write | `POST /v1/secret/data/orders/config`, JSON `data` + integer `options.cas` |
| Transit call | `POST /v1/transit/encrypt/orders`, Base64 plaintext, `data.ciphertext` handling |
| AppRole/Kubernetes login | Auth request goes to the right mount, **does not require a token prior to login** |
| Authenticated API call | `X-Vault-Token` injected once, no stale static token |
| Enterprise namespace | Correct `X-Vault-Namespace`, no cross-workload namespace leakage |
| TLS request | Valid truststore/certificates, hostname verification enabled, bounded timeouts |
| `403` | Not misclassified as missing secret or silently escalated |
| `404` from KV read | Matches `read`/`readRequired` contract without masking mount misconfiguration |
| `204` | Empty-body endpoints still handled properly |
| 5xx/timeout errors | Retry policy respects idempotency, no duplicate credential issuance |
| Path traversal | Absolute URIs or `../` segments rejected/never send tokens to other hosts |
| Cloud metadata login | HTTP client hits the metadata endpoint cleanly, does not misuse `VaultClient` |
| Jackson conversion | KV/Transit/PKI schemas and numeric types do not shift unexpectedly |
| Background renewal | Login tokens/secret leases renew or rotate per configured lifecycle |

When WireMock expects a request **exactly once**, assert `GET`/`POST` counts; this is especially critical for endpoints creating tokens, PKI certificates, AWS dynamic credentials, or database credentials. An extra retry can mint duplicate secrets/leases and affect security or quotas.

### 11.2. Post-Build Smoke Test Flow

Example test flow in a Vault sandbox:

1. Configure a dev/test Vault with KV v2 mount `secret`, Transit key `orders`, and the workload's auth method.
2. Build the application with the target line's dependencies/BOM; resolve all relevant deprecation warnings.
3. Log in using a real test-environment workload identity and read KV via `VaultOperations`.
4. Call Transit encrypt/decrypt and verify round-trip data matches.
5. Issue a short-TTL token/lease and observe renewal/re-login or rotation near expiration.
6. Verify `403` on insufficient policy, `404` on missing path, and controlled `5xx`/timeout behavior.
7. Verify TLS, namespaces, and error telemetry; scan logs for any accidentally leaked secrets/tokens.
8. Shut down the workload and confirm proper cleanup and revocation policies.

Testing against real Vault verifies ACL and backend semantics that HTTP mocks cannot cover. Mock HTTP tests verify exact URLs/headers/bodies and catch regressions before spinning up a full environment.

## 12. Phased Upgrade and Rollback Plan

A low-risk migration can proceed in phases:

| Phase | Actions | Exit Criteria |
| --- | --- | --- |
| **A. Inventory** | Record Spring Vault, Boot/Cloud, Java, Jackson versions, legacy constructors/callbacks/customizers | Clear ownership of auth/session, request factories, and path construction |
| **B. Lock target** | Choose 4.0.x or 4.1.x, approved security patches, and compatible BOM | Dependency tree contains no mixed incompatible Spring Framework/Jackson generations |
| **C. Small adapter** | Keep business code on `VaultOperations`, swap client initialization | No duplicated `SessionManager` or token/lease state |
| **D. Port customizations** | TLS, timeouts, namespaces, HTTP converters, tracing, and error handlers | Headers and endpoints do not change unexpectedly |
| **E. Test** | Unit, WireMock contract, Vault integration, and security path tests | All critical requirements and error cases PASS |
| **F. Canary** | Deploy to a small slice; monitor auth failures, latency, lease renewals, 403/5xx | No error spikes or duplicate credential issuance |
| **G. Rollout** | Ramp traffic gradually and inspect audit logs | No token/secret leaks or namespace mismatches |
| **H. Rollback plan** | Retain previous artifact/config and session/lease recovery procedure | Code version can revert without breaking data, ACLs, or active credentials |

**Rollback must never mean reverting to a version with a critical CVE.** When a patch fixes a security vulnerability, pick the patched release on the prior line or keep the safe migration code while fixing the regression. Rolling back dependencies can alter auth/lease behavior: assess whether existing tokens/leases remain valid and avoid minting extra dynamic credentials on restart.

### 12.1. Common Upgrade Issues

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `ClassNotFoundException: VaultClient` | Running Spring Vault 4.0/3.x while using 4.1 APIs | Pin versions and use the line-appropriate API |
| Compile error importing new `RestTemplateCustomizer` | Target API is `VaultClientCustomizer`/`RestClientCustomizer` | Check Javadoc and bean wiring |
| JSON response fails to parse | Missing compatible Jackson or changed converters | Check dependencies and converter tests |
| `403` after upgrade | `SessionManager` not passed to new client, wrong token/namespace | Check `VaultTemplate(client, sessionManager)` and HTTP wire logs |
| TLS handshake failure | New request factory does not use old truststore/hostname verifier | Move TLS config into the proper `requestFactory` |
| Token accidentally sent to another URL | Caller allows absolute URI or shares an HTTP interceptor across hosts | Enforce endpoint scoping, path allowlists, and security patches |
| `404` on KV v2 | Wrong mount or missing `data` segment | Use `opsForKeyValue` appropriately or fix raw path |
| Duplicate requests on retry | New adapter retries at both HTTP client and business layers | Keep a single retry budget; test dynamic credential creation |
| Session renewal stops working | Created a new client/session manager separate from the login-managing bean | Let the framework manage a single unified lifecycle |
| Increased deprecation warnings | Still using legacy constructors/callbacks | Plan incremental migration; do not confuse deprecated with removed |

## 13. Pre-Merge Checklist for an Upgrade Pull Request

1. Specify **source Spring Vault version and target patch version**, Java, Spring Framework, Spring Boot/Cloud, and Jackson.
2. API choices match the **target line**: 3.x legacy, 4.0 `RestClientBuilder`, 4.1+ `VaultClient`.
3. Business code prefers `VaultOperations` where sufficient rather than hand-writing HTTP for every secrets engine.
4. Exactly one component owns **authentication/session/token renewal**; no hardcoded tokens.
5. HTTPS/TLS, truststores, request factories, timeouts, proxies, and namespaces are preserved across the adapter change.
6. No tokens sent to foreign hosts, no absolute URIs from input, no path traversal.
7. JSON converters work and KV v2/Transit/PKI payloads are tested.
8. `403/404/204/5xx` statuses, transport timeouts, and missing responses are classified accurately.
9. Retries do not duplicate tokens/leases/PKI/cloud credentials.
10. WireMock contract tests and Vault integration tests both PASS.
11. Auth/lease metrics dashboard, canary rollout, and security-safe rollback plan are ready.
12. Dependency tree confirms use of the CVE-patched release for the target line.

## References

- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): comparison of `RestClient`, `VaultClient`, `VaultTemplate`, and builder usage.
- [Spring Vault — VaultClient Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html): fluent API from 4.1, `builder(RestTemplate)` and `builder(RestClient)` for configuration migration.
- [Spring Vault — VaultClient.Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html): endpoints, namespaces, request factories, and `RestClient` customization.
- [Spring Vault — VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html): constructors per release line and deprecation status.
- [Spring Vault — VaultOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read`, `write`, `readRequired`, and engine operations.
- [Spring Vault — Deprecated APIs in 4.1](https://docs.spring.io/spring-vault/reference/api/java/deprecated-list.html): replacing `RestTemplateCustomizer`, `RestTemplateBuilder`, namespace interceptors, and legacy constructors.
- [Spring Vault — Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html): Java, Spring Framework, Jackson, and version management.
- [Spring Blog — Evolving Spring Vault: Introducing VaultClient](https://spring.io/blog/2025/12/26/evolving-spring-vault/): new architecture, rationale, and migration notes.
- [Spring Blog — Spring Vault 4.0.5 and 4.1.2 available](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/): **CVE-2026-41698** patch announcement on 2026-11-19.
- [Spring Vault 3.2 — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html): `RestTemplate` and `RestOperations` callback context in the legacy line.
- [Spring Vault 4.0 — RestClientBuilder Javadoc](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/client/RestClientBuilder.html): API option for the 4.0 line.
- [Spring Vault — ReactiveVaultClient Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html): reactive option starting in 4.1.

**Conclusion:** Upgrading Spring Vault does not mean rewriting every `VaultTemplate` call. **Keep domain operations where appropriate**, choose `RestClientBuilder` for 4.0 or `VaultClient` for 4.1+, port only the HTTP customizations actually needed, and verify auth, TLS, namespaces, response/error handling, token/lease lifecycle, and path traversal defenses before deploying.
