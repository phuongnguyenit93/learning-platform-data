# VaultClient and New Customization Points Since Version 4.1

## 1. Upgrade Context: Why Did Spring Vault 4.1 Introduce VaultClient?

In Java applications, **Spring Vault** provides `VaultTemplate`/`VaultOperations` to access HashiCorp Vault, manage workload authentication, and work with KV secrets, tokens/leases, Transit encryption, PKI, and other secrets engines. Those high-level classes shield business code from handling raw HTTP calls. However, libraries, frameworks, or platform teams still sometimes need a flexible HTTP API to call new endpoints, set per-request namespaces, add headers, or swap client TLS/timeout settings.

Prior to 4.1, customization in many applications was tied to `RestTemplate`, `RestTemplateBuilder`, interceptors, or `VaultTemplate` constructors/hooks. Starting in **Spring Vault 4.1**, the library introduces **`VaultClient`** (synchronous) and **`ReactiveVaultClient`** (asynchronous/reactive): a fluent API modeled after Spring's `RestClient`/`WebClient`, enriched with Vault-specific operations. The new customization points let you adjust endpoints, namespaces, request factories, and the HTTP client at the right layer instead of reaching deep into `RestTemplate`.

This lesson belongs to the **Upgrade and Compatibility** chapter of the **SPRING_VAULT** module and focuses directly on **“VaultClient and New Customization Points Since Version 4.1”**. You will learn when to adopt the new client, how to combine it with `VaultTemplate`, and which security or compatibility issues commonly arise during upgrades.

> **Version milestone:** Spring Vault 4.1 reached GA on 2026-06-10. As of 2026-11-25, **4.1.2** is a published stable patch release (2026-11-19) that includes the security fix for **CVE-2026-41698** involving unsanitized secret path handling. The examples follow the 4.1 API contract; when building real systems, pick the latest supported patch release and check security advisories.

### Objectives

After this lesson, you will be able to:

- Distinguish the intended scope of `RestClient`, `VaultClient`, `VaultTemplate`, and `ReactiveVaultClient`.
- Create a `VaultClient` using `create(...)` or `builder()`, configuring `VaultEndpoint`, headers, namespaces, and the HTTP request factory.
- Invoke `get/post`, pass `VaultToken` and request bodies, and use `retrieve().requiredBody()`, `toEntity()`, `onStatus(...)`, and `wrap(Duration)`.
- Use **`VaultClientCustomizer`**, **`RestClientCustomizer`**, and **`ReactiveVaultClientCustomizer`** according to their respective responsibilities.
- Migrate legacy `RestTemplate`-based configuration to the new style without breaking `VaultOperations`, `SessionManager`, or workload authentication.
- Plan compatibility testing, URL/path validation, and protection of tokens, TLS, and secrets during upgrades.

## 2. Where VaultClient Fits in Spring Vault's Architecture

```mermaid
flowchart TB
    App["Java Application / Business Code"] --> Template["VaultOperations / VaultTemplate"]
    App --> Direct["VaultClient (fluent, synchronous)"]
    App --> Reactive["ReactiveVaultClient (fluent, reactive)"]
    Template --> Direct
    Direct --> Rest["Spring RestClient"]
    Reactive --> Web["Spring WebClient"]
    Rest --> Http["HTTP client / TLS / timeouts / connection pool"]
    Web --> Http
    Http --> Server["HashiCorp Vault API"]
    Session["ClientAuthentication / SessionManager"] -.-> Template
    Policy["Workload identity + Vault ACL"] -.-> Server
```

| Choice | Suitable Workloads | What the Application Must Manage |
| --- | --- | --- |
| Spring Framework **`RestClient`** | Highly specialized HTTP integration requiring direct control over URLs, headers, message converters, and transport. | Vault tokens/namespaces, Vault paths, and low-level Vault response interpretation. |
| **`VaultClient`** (new in 4.1) | Fluent Vault HTTP calls, specialized endpoints, per-request token/namespace support, and response wrapping. | When called directly: supplying valid tokens, checking responses, and handling business errors. |
| **`VaultTemplate`** | KV CRUD, Transit, PKI, secret lifecycle, and Vault operations that already have built-in abstractions. | Client/auth/session configuration, input/output validation, and business policies. |
| **`ReactiveVaultClient`** (new in 4.1) | Reactor/WebFlux pipelines needing non-blocking Vault HTTP calls. | Subscriptions, backpressure, error mapping, and reactive authentication context. |

**Design takeaway:** `VaultClient` does not replace `VaultTemplate` altogether. In 4.1, `VaultTemplate` can be built **on top of a `VaultClient`**, while business code continues using the familiar `VaultOperations` interface. Upgrading does not force you to rewrite every `vaultOps.read(...)` or `vaultOps.write(...)`.

### 2.1. API Syntax Comparison

The same idea—reading a Vault endpoint—at different levels of abstraction:

```java
// Plain REST: you must assemble the base URL and Vault headers manually.
RestClient rest = RestClient.create();
VaultResponse raw = rest.get()
    .uri("https://vault.example.internal:8200/v1/secret/data/orders-api")
    .header("X-Vault-Token", tokenString)
    .retrieve()
    .body(VaultResponse.class);

// VaultClient 4.1: Vault endpoint and path are cleanly separated.
VaultClient client = VaultClient.create(
    VaultEndpoint.from("https://vault.example.internal:8200"));
VaultResponse response = client.get()
    .path("secret/data/orders-api")
    .token(vaultToken)
    .retrieve()
    .requiredBody();

// VaultOperations: keeps business APIs at a higher level.
// vaultOperations is preconfigured with session/auth management.
VaultResponse viaTemplate = vaultOperations.read(
    "secret/data/orders-api");
```

This snippet illustrates API differences only; `tokenString`, `vaultToken`, and `vaultOperations` are values/beans **supplied securely from runtime configuration**, not literals committed to the repository. The KV v2 example uses the HTTP path containing the `data/` segment; when using `opsForKeyValue("secret", KV_2)`, Spring Vault handles that KV v2 path mapping for you.

## 3. Preparing Dependencies and Checking Compatibility

### 3.1. Aligning Dependencies with the Release Train

With Gradle, if your project uses a compatible Spring Boot/Spring Cloud BOM to manage versions:

```groovy
dependencies {
    implementation "org.springframework.vault:spring-vault-core"
    // If using Spring Cloud Vault Config Data, manage
    // spring-cloud-starter-vault-config via its own compatible BOM.
}
```

For projects managing the Spring Vault version directly, you can declare it explicitly:

```groovy
dependencies {
    implementation "org.springframework.vault:spring-vault-core:4.1.2"
}
```

These two snippets are **alternatives**, not commands to combine simultaneously to force conflicting version sources. If you use a Spring Boot BOM, check **which Spring Vault version** the BOM manages and override it only after checking the compatibility matrix for Spring Boot, Spring Framework, Spring Cloud Vault, and related libraries.

Spring Vault 4.1 belongs to the **Spring Framework 7** generation. When reviewing dependencies, pay attention to the shift around **Jackson 3** and HTTP message converters. Official docs note that Spring Vault requires a suitable JSON library; having `spring-vault-core` on the classpath alone does not guarantee the project works at runtime.

### 3.2. What to Check Before Modifying Code

| Check Item | Why It Matters |
| --- | --- |
| Java, Spring Framework, Spring Boot, and Spring Cloud BOM versions | Prevents `NoSuchMethodError`, mismatched Spring modules, and incompatible auto-configuration. |
| `spring-vault-core`, `spring-cloud-vault-config` | The 4.1 client APIs may be missing if the build resolves an older version. |
| Jackson 2/3 and message converters | `body(Map)` requests or JSON responses may fail conversion if the classpath is missing or conflicting. |
| Apache HttpClient, Jetty, Reactor Netty, JDK HttpClient | Library presence can affect the selected request factory, TLS, pooling, and timeouts. |
| Active Vault server/secrets engines | Preserves mount paths, KV versions, Transit/PKI APIs, Vault policies, and namespaces. |
| Customized constructors, beans, and hooks | Extension points tied to `RestTemplate` may be deprecated starting in 4.1. |
| CVEs/security advisories and patch level | Release 4.1.2 fixes an issue with secret paths; application code must still validate inputs. |

Do not assume an older Spring Boot stack can run Spring Vault 4.1 simply by bumping a single dependency. **Test your project's actual dependency set** in a dedicated environment before deploying to production. This lesson does not require or perform build changes to the module.

## 4. Initializing VaultClient: `create` and `builder`

### 4.1. Creating a Client with a Fixed Endpoint

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

VaultEndpoint endpoint = VaultEndpoint.from(
    "https://vault.example.internal:8200");

VaultClient client = VaultClient.create(endpoint);
```

`VaultEndpoint` describes Vault's **scheme, host, port, and API prefix** (usually `v1`). `VaultEndpoint.from(...)` expresses an explicit HTTPS URL; another option is `VaultEndpoint.create(host, port)`, which creates an HTTPS endpoint by default.

Once an endpoint is configured, pass **relative Vault paths** such as `secret/data/orders-api`, `transit/encrypt/orders-key`, or `sys/health`. Do not prepend `https://...` or `/v1/` to each `path(...)` call when the client already has an endpoint configured.

### 4.2. Using `VaultClient.Builder` for Customization

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

VaultClient client = VaultClient.builder()
    .endpoint(VaultEndpoint.from(
        "https://vault.example.internal:8200"))
    .defaultHeader("X-Application-Name", "orders-api")
    .configureRestClient(rest -> rest
        .defaultHeader("X-Client-Component", "vault-integration"))
    .build();
```

Notice that the example does not add `X-Vault-Token` as a default header because tokens have their own **lifecycle, scope, and rotation requirements**. Headers like `X-Application-Name` or `X-Client-Component` are illustrative metadata only; they grant no Vault privileges, and gateways/proxies may ignore or strip them.

Key builder options:

| `VaultClient.Builder` Option | Purpose |
| --- | --- |
| `endpoint(VaultEndpoint)` | Targets a Vault server/cluster and configures relative path resolution. |
| `endpoint(VaultEndpointProvider)` | Supplies an endpoint via a provider, useful for controlled endpoint selection. |
| `defaultNamespace(String)` | Sets a default `X-Vault-Namespace`; needed only when using Vault namespaces. |
| `defaultHeader(String, String...)` | Sets a default header, overridable per request. |
| `requestFactory(ClientHttpRequestFactory)` | Configures the HTTP client, pooling, TLS, timeouts, and connection setup. |
| `configureRestClient(Consumer<RestClient.Builder>)` | Customizes the underlying Spring `RestClient` for transport details, filters, or message conversion. |
| `uriBuilderFactory(UriBuilderFactory)` | Replaces URI building strategy; a low-level alternative to specifying an endpoint. |
| `apply(Consumer<VaultClient.Builder>)` | Groups a set of customizations into a reusable callback. |
| `build()` | Produces a thread-safe shareable client; do not mutate a `Builder` concurrently across threads. |

Avoid replacing `uriBuilderFactory` unless you have a strict routing or encoding requirement, as an incorrect URI configuration can weaken endpoint boundary enforcement.

### 4.3. Using a Dedicated HTTP Request Factory and TLS Setup for Vault

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;

HttpClient jdkHttpClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

VaultClient client = VaultClient.builder()
    .endpoint(VaultEndpoint.from(
        "https://vault.example.internal:8200"))
    .requestFactory(new JdkClientHttpRequestFactory(jdkHttpClient))
    .build();
```

This example primarily sets a **connect timeout**; **read/request timeouts**, truststores, certificate chains, proxies, and pooling must still be configured according to the chosen client and infrastructure policy. The `HttpClient` here uses the JDK's default TLS/trust configuration and **does not automatically trust an organization's private CA**. If Vault uses an internal CA, configure a truststore/`SSLContext` that trusts that CA while keeping hostname verification enabled. Never disable TLS verification to bypass connection errors.

Spring Vault's transport configuration should stay **separate from other business HTTP clients**: a truststore tailored for Vault is not necessarily appropriate for payment gateways or public APIs, and vice versa.

## 5. Calling Vault with the New Fluent API

### 5.1. Reading KV v2 with GET

```java
import java.util.Map;

import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultResponse;

public final class KvRawReader {
    private final VaultClient client;
    private final SessionManager sessions;

    public KvRawReader(VaultClient client, SessionManager sessions) {
        this.client = client;
        this.sessions = sessions;
    }

    public Map<String, Object> readOrdersProperties() {
        VaultResponse response = client.get()
            .path("secret/data/orders-api")
            .token(sessions.getSessionToken())
            .retrieve()
            .requiredBody();

        if (response.getData() == null) {
            throw new IllegalStateException("Vault returned empty KV data");
        }

        Object nested = response.getData().get("data");
        if (!(nested instanceof Map<?, ?> map)) {
            throw new IllegalStateException(
                "Unexpected KV v2 response structure");
        }

        // Validate key types at the business layer.
        return map.entrySet().stream()
            .filter(e -> e.getKey() instanceof String)
            .collect(java.util.stream.Collectors.toUnmodifiableMap(
                e -> (String) e.getKey(), Map.Entry::getValue));
    }
}
```

**Note:** `VaultClient` speaks **Vault's raw HTTP API**, so KV v2 responses typically contain `data.data` and `data.metadata`. Above, `VaultResponse.getData()` holds the outer object. If you use `vaultOperations.opsForKeyValue("secret", KeyValueBackend.KV_2)`, Spring Vault unwraps that nesting for you. Never use KV v1 fixtures to test a KV v2 adapter.

The example passes `SessionManager` into the adapter to make clear that **`VaultClient` does not own a login session when invoked directly**. Do not call `ClientAuthentication.login()` manually on every request; use a proper `SessionManager` or choose `VaultTemplate` so business code never manages token headers directly.

### 5.2. POST Transit Encrypt and Reading `data.ciphertext`

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultResponse;

public final class TransitEncryptClient {
    private final VaultClient client;
    private final SessionManager sessions;

    public TransitEncryptClient(
            VaultClient client, SessionManager sessions) {
        this.client = client;
        this.sessions = sessions;
    }

    public String encrypt(String plaintext) {
        if (plaintext == null || plaintext.isBlank()) {
            throw new IllegalArgumentException("Plaintext is required");
        }

        String input = Base64.getEncoder().encodeToString(
            plaintext.getBytes(StandardCharsets.UTF_8));

        VaultResponse response = client.post()
            .path("transit/encrypt/orders-key")
            .token(sessions.getSessionToken())
            .body(Map.of("plaintext", input))
            .retrieve()
            .requiredBody();

        Object cipher = response.getData() == null
            ? null : response.getData().get("ciphertext");

        if (!(cipher instanceof String value)
                || !value.startsWith("vault:v")) {
            throw new IllegalStateException(
                "Vault Transit returned no valid ciphertext");
        }

        return value;
    }
}
```

This example uses the low-level HTTP client. In applications that already have `VaultTransitOperations`, calling the specialized API is usually simpler; use `VaultClient` directly only when you need explicit control over the HTTP contract or the endpoint lacks a high-level wrapper.

**Do not confuse Base64 with encryption.** Transit expects its input encoded as Base64 bytes, while actual encryption happens on the Vault server. On errors or timeouts, never store plaintext as a “fallback”.

### 5.3. Response Retrieval Methods and Side Effects

Common terminal methods:

| Terminal Method | Result |
| --- | --- |
| `retrieve().body()` | Returns `VaultResponse`, or `null` if there is no body. |
| `retrieve().requiredBody()` | Requires a `VaultResponse`; throws an exception if missing. |
| `retrieve().body(MyType.class)` | Converts the response into the requested Java type. |
| `retrieve().toEntity()` | Returns `ResponseEntity<VaultResponse>` including HTTP status and headers. |
| `retrieve().toBodilessEntity()` | Used for operations with no response body, such as certain revocation endpoints. |
| `retrieve().wrap(Duration.ofMinutes(2))` | Requests Vault **response wrapping** and returns metadata/token for the wrapped response. |

**Important:** Calling `retrieve()` alone **does not send the HTTP request**. The request executes only when you invoke a terminal method such as `requiredBody()`, `toEntity()`, `toBodilessEntity()`, or `wrap(...)`. This is a common pitfall when migrating from legacy APIs that execute immediately.

Illustrative response-wrapping example:

```java
import java.time.Duration;

import org.springframework.vault.support.WrappedMetadata;

WrappedMetadata wrapped = client.post()
    .path("auth/approle/role/orders-service/secret-id")
    .token(sessions.getSessionToken())
    .retrieve()
    .wrap(Duration.ofMinutes(2));

// Deliver the wrapping token over a trusted channel; never log the token.
```

The endpoint generating an AppRole SecretID requires issuance permissions and has side effects; use it only in authorized provisioning flows. After receiving a wrapping token, the consumer should verify `creation_path` and TTL via wrapping lookup before unwrapping, and never forward tokens through logs, chat, or tickets.

## 6. Namespaces, Tokens, and Headers: Customizing at the Right Level

### 6.1. Default Namespace and Per-Request Namespace

If your organization uses Vault namespaces:

```java
VaultClient teamClient = VaultClient.builder()
    .endpoint(VaultEndpoint.from(
        "https://vault.example.internal:8200"))
    .defaultNamespace("team-a")
    .build();

VaultResponse result = teamClient.get()
    .path("secret/data/orders-api")
    .namespace("team-a/orders")
    .token(sessions.getSessionToken())
    .retrieve()
    .requiredBody();
```

`defaultNamespace(...)` applies when a request does not specify its own namespace; per-request `.namespace(...)` overrides it. Namespaces act as **security/tenant boundaries** in Vault Enterprise/HCP, not arbitrary strings supplied by end users. Multi-tenant applications must bind namespaces to verified workload identities and allowed policies; **never** let callers pick arbitrary namespaces to probe another tenant's secrets.

### 6.2. Direct Tokens vs. Tokens from SessionManager

```java
// Token obtained from a managed session; never hardcode.
VaultResponse response = client.get()
    .path("sys/health")
    .token(sessions.getSessionToken())
    .retrieve()
    .requiredBody();
```

This example shows setting a token per request; while `sys/health` may not require a token in some configurations, do not infer from that that secrets engines are public. A `VaultClient` created with `builder()` **does not perform renewal or re-authentication on its own**; `ClientAuthentication` and `SessionManager` remain separate responsibilities. In most apps, let `VaultTemplate` attach the session to requests rather than doing it manually in business code.

Never call `defaultHeader("X-Vault-Token", "...")` with a long-lived static token. Tokens expire or get revoked, and putting one on a shared builder makes rotation, multi-tenant isolation, and least-privilege workload scoping hard to enforce.

### 6.3. Paths Are Authorization-Sensitive Data

`VaultClient` lets you build paths via strings or templates:

```java
VaultResponse secret = client.get()
    .path("secret/data/{app}", "orders-api")
    .token(sessions.getSessionToken())
    .retrieve()
    .requiredBody();
```

Template strings handle API-level encoding, yet **encoding does not replace authorization**. Never take a raw path or mount name from an HTTP request and pass it into `.path(userInput)` when a policy covers only a specific role or secret.

- Use an **allowlist** for valid mounts, roles, and paths.
- Keep user-derived path inputs constrained to validated segments; reject invalid separators and traversal sequences.
- Fix the `VaultEndpoint` and avoid switching to untrusted absolute URIs.
- Do not assume Vault ACLs will catch every architectural flaw if the client holds overly broad policies.

Release **4.1.2** fixes **CVE-2026-41698** involving path traversal from unsanitized secret paths—one more reason to track patch levels and test critical path handling. Even after upgrading, still validate inputs before passing them to the library.

## 7. New Customization Point: VaultClientCustomizer

### 7.1. A Builder Customizer Bean

Spring Vault 4.1 adds the **`VaultClientCustomizer`** interface in `org.springframework.vault.client`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration(proxyBeanMethods = false)
public class VaultClientCustomization {

    @Bean
    VaultClientCustomizer teamNamespaceCustomizer() {
        return builder -> builder.defaultNamespace("team-a");
    }

    @Bean
    VaultClientCustomizer clientMetadataCustomizer() {
        return builder -> builder
            .defaultHeader("X-Application-Name", "orders-api")
            .configureRestClient(rest ->
                rest.defaultHeader("X-Client-Component", "spring-vault"));
    }
}
```

This is a **callback accepting `VaultClient.Builder`**, replacing the old `RestTemplateCustomizer`. When using Spring Vault's configuration infrastructure (such as `AbstractVaultConfiguration`), customizer beans are applied to the builder when Spring constructs `VaultClient`. If your app calls `VaultClient.builder().build()` manually outside that infrastructure, do not assume `VaultClientCustomizer` beans will run automatically; **apply the callbacks explicitly** or use the Spring-managed client.

Multiple customizers can interact: two customizers both setting `defaultNamespace` depend on ordering. Keep each customizer's responsibility clear and test the resulting configuration; avoid scattering TLS/path/namespace changes across multiple beans without a clear owner.

### 7.2. How `VaultClientCustomizer` Differs from `RestClientCustomizer`

| Capability | `VaultClientCustomizer` (4.1+) | `RestClientCustomizer` |
| --- | --- | --- |
| Builder type | `VaultClient.Builder` | `RestClient.Builder` |
| Endpoint/namespace | Provides Vault-specific APIs like `endpoint` and `defaultNamespace`. | No Vault-specific APIs; operates at the HTTP layer. |
| HTTP request factory | Exposes `requestFactory`. | Configures HTTP at the `RestClient` level. |
| Global headers | Provides `defaultHeader`. | Sets headers via the `RestClient` API. |
| When to use | **Preferred** when customizing a Spring Vault client. | When you truly need control over Spring `RestClient` or message conversion. |
| Version introduced | Introduced in 4.1. | Available since the 4.0 line. |

The Javadoc recommends **preferring `VaultClientCustomizer`** over `RestClientCustomizer` whenever the direct target is a `VaultClient`. When you do need `RestClient.Builder`, `VaultClient.Builder.configureRestClient(...)` gives a clean extension point without modifying an underlying `RestTemplate`.

### 7.3. `ReactiveVaultClientCustomizer`

For WebFlux systems using `ReactiveVaultClient`, Spring Vault 4.1 provides **`ReactiveVaultClientCustomizer`** with a `customize(ReactiveVaultClient.Builder)` callback. Do not confuse it with `VaultClientCustomizer`; each interface applies strictly to its blocking or reactive builder.

## 8. Combining `VaultClient` with `VaultTemplate` and `SessionManager`

Business code using `VaultOperations` typically needs no changes. The wiring layer can build `VaultTemplate` on top of the client:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultIntegrationConfiguration {

    @Bean
    VaultClient vaultHttpClient() {
        return VaultClient.create(VaultEndpoint.from(
            "https://vault.example.internal:8200"));
    }

    // SessionManager must be configured from proper workload auth.
    // Do not create a duplicate vaultOperations bean if auto-configuration already provides one.
    @Bean
    VaultOperations vaultOperations(
            VaultClient vaultHttpClient,
            SessionManager sessionManager) {
        return new VaultTemplate(vaultHttpClient, sessionManager);
    }
}
```

This example assumes a valid `SessionManager` provided by Spring Vault infrastructure (for example, via `ClientAuthentication` for Kubernetes Auth, AppRole, IAM, etc.). When using `AbstractVaultConfiguration` or Spring Cloud Vault auto-configuration, check whether the framework **already creates** `VaultClient` and `VaultTemplate` to avoid duplicate or conflicting beans. In auto-configured projects, you usually **only need customizers** rather than rebuilding the entire infrastructure.

**Why is this better?**

- Business classes continue injecting `VaultOperations` without coupling every class to `VaultClient`.
- Endpoint, TLS, namespace, and HTTP client settings live in a single consistent place.
- `SessionManager` continues handling tokens and renewal/re-authentication according to the chosen strategy.
- High-level KV, Transit, PKI, and lease lifecycle features of Spring Vault remain intact.

One mistake to avoid is creating two independent `VaultClient` instances—one for `VaultTemplate` and another for custom code—with mismatched CA trust, namespaces, or tokens. The same service could then read KV through one client while getting `403` on the other. Manage shared configuration under least privilege and test both code paths.

## 9. Migration: Replacing Old Extension Points with 4.1 APIs

APIs marked **deprecated** in 4.1 have not vanished immediately. Inventory where your code uses legacy APIs, prioritize places customizing TLS, namespaces, or session authentication, and migrate piece by piece with tests.

| Pre-4.1 / Legacy Extension Point | Status / Target Migration in 4.1 |
| --- | --- |
| `RestTemplateCustomizer` | Deprecated; use **`VaultClientCustomizer`** or `RestClientCustomizer` for low-level HTTP. |
| Spring Vault's `RestTemplateBuilder` | Deprecated; prefer `VaultClient` builders or the new customizers. |
| `RestTemplateFactory` | Deprecated; use `VaultClient` or `RestClientBuilder`. |
| `RestTemplateRequestCustomizer` | Deprecated; use `ClientHttpRequestInitializer` in `RestClient` infrastructure where appropriate. |
| `VaultClients.createNamespaceInterceptor(...)` | Deprecated; use `defaultNamespace(...)` or `.namespace(...)`. |
| `AbstractVaultConfiguration.restOperations()` | Deprecated; prefer configuring `VaultClient` and `VaultTemplate`. |
| Legacy `VaultTemplate` constructors taking endpoint and HTTP request factory | Have deprecated variants; switch to `new VaultTemplate(VaultClient, SessionManager)` when configuring manually. |
| Overriding `doCreateRestTemplate`/`doCreateRestClient` in a `VaultTemplate` subclass | Deprecated; move configuration to the builder/client instead of subclass hooks. |
| Authentication constructors taking `RestOperations` | Certain constructors are deprecated; prefer variants accepting `VaultClient` or updated auth APIs. |

### 9.1. Step-by-Step Migration Path

1. **Inventory dependencies:** Identify exact versions of Spring Vault, Spring Framework, Spring Boot/Cloud, and HTTP libraries currently in use; lock target versions for the upgrade.
2. **Inventory extension points:** Locate every `RestTemplate`, namespace interceptor, customizer, `VaultTemplate` subclass, and session/token helper.
3. **Design the new configuration:** Choose `VaultEndpoint`, request factory, TLS/truststore, `VaultClientCustomizer`, and `SessionManager`; avoid mixing self-built clients with framework-managed ones unnecessarily.
4. **Migrate one adapter layer first:** Replace manual `RestTemplate` calls with `VaultClient` or reuse `VaultOperations` without rewriting all business logic.
5. **Verify paths and headers:** Confirm the actual full URL is `https://<vault>/v1/<mount>/<path>`, the token has the right scope, and the namespace matches the tenant.
6. **Run adapter unit tests:** Verify paths/bodies, response payloads, `403`/`404`/`5xx` handling, and empty-body cases.
7. **Run integration tests against a test Vault:** Use real policies/auth, KV v2, Transit, PKI, or leases as applicable.
8. **Test rolling upgrades:** The same Vault cluster must serve old and new app versions during transition; monitor differences in responses and errors.
9. **Deploy with rollback:** Canary first, monitor error rates/latency, and keep the old configuration ready in a safely restorable rollback branch.

**Do not treat deprecation warnings as a reason to immediately rip out `VaultOperations` from business logic.** The goal of migration is to shrink legacy API surface, make customization safer, and preserve secret-handling behavior.

## 10. Error Handling and Response Wrapping with VaultClient

### 10.1. Classifying Errors at the HTTP Layer

By default, `VaultClient` translates HTTP 4xx/5xx errors into a subclass of **`VaultClientResponseException`**. You can inspect the HTTP status from the exception; business code should distinguish bad input, missing ACLs, rate limits, and Vault outages:

```java
import org.springframework.vault.client.VaultClientResponseException;

try {
    VaultResponse response = client.get()
        .path("secret/data/orders-api")
        .token(sessions.getSessionToken())
        .retrieve()
        .requiredBody();

    // Validate response.getData() before using it.
} catch (VaultClientResponseException ex) {
    int status = ex.getStatusCode().value();
    if (status == 403) {
        // Policy or workload identity lacks permission.
        throw new IllegalStateException("Vault access denied");
    }
    if (status == 404) {
        // Context/secret does not exist; decide per business rules.
        throw new IllegalStateException("Required Vault secret missing");
    }
    // For 429/5xx, consider bounded retries within SLO.
    throw new IllegalStateException("Vault operation failed");
}
```

This illustrative snippet belongs inside a method with `client`, `sessions`, and `VaultResponse` imported. Never put `ex.getResponseBodyAsString()` or tokens into error messages or logs since response bodies can contain sensitive details. `VaultTemplate` may translate errors into other Spring Vault exceptions; when swapping clients, tests must verify **which exception types callers catch**.

### 10.2. Customizing `onStatus` Per Request

```java
import org.springframework.http.HttpStatusCode;

VaultResponse result = client.get()
    .path("secret/data/orders-api")
    .token(sessions.getSessionToken())
    .retrieve()
    .onStatus(
        HttpStatusCode::is5xxServerError,
        (request, response) -> {
            throw new IllegalStateException(
                "Vault temporarily unavailable");
        })
    .requiredBody();
```

`onStatus` applies only to the request being built, whereas `configureRestClient(...)` or a customizer changes the client-level configuration. Prefer centralizing error handling in reviewed adapters or policies so individual services do not invent divergent 403/404 fallbacks.

### 10.3. Response Wrapping API

`VaultClient.ResponseSpec.wrap(Duration)` is a 4.1 convenience method to ask Vault to wrap the response and return `WrappedMetadata`. Use it when passing bootstrap secrets such as AppRole SecretIDs between trusted components. **A wrapping token is still a secret** that is single-use and short-lived; `wrap` does not make transmitting tokens over untrusted channels safe.

Before unwrapping an externally received token, inspect `creation_path`, TTL, and origin expectations. Avoid blindly retrying token/secret-ID issuance endpoints after a timeout without checking whether Vault already processed the first request.

## 11. `ReactiveVaultClient`: Similar API, Must Not Block

`ReactiveVaultClient` (4.1) offers a fluent API backed by `WebClient`. If your app uses Reactor:

```java
import reactor.core.publisher.Mono;

import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;

ReactiveVaultClient client = ReactiveVaultClient.create(
    VaultEndpoint.from("https://vault.example.internal:8200"));

Mono<VaultResponse> result = client.get()
    .path("secret/data/orders-api")
    .token(vaultToken)
    .retrieve()
    .body();
```

In this snippet, `vaultToken` must come from an appropriate reactive auth/session mechanism; this is an API illustration, not a recipe for hardcoding tokens. The HTTP request fires only when the `Mono` is subscribed to, unlike synchronous `VaultClient.requiredBody()` which executes during the terminal call.

You can register `ReactiveVaultClientCustomizer` beans to customize the reactive builder via Spring Vault infrastructure. Inside reactive pipelines, never call `.block()` on an event loop just to read Vault conveniently; doing so defeats non-blocking execution and can stall threads.

## 12. Post-Upgrade Testing: Which Contracts Must You Protect?

Compiling cleanly is not enough. Migrating `RestTemplate` → `VaultClient` can change URL encoding, header precedence, empty-body handling, and exception types. Split tests across three levels:

### 12.1. Adapter Unit Tests

- Use fake/mock `VaultClient` or `VaultOperations` depending on abstraction level; verify exact paths and methods (GET/POST/LIST).
- Verify `token()` reads from the active session rather than a stale token cached forever in a field.
- Verify `defaultNamespace` and `.namespace(...)` cannot be misused to cross tenant boundaries.
- Verify `retrieve().requiredBody()` fails on missing bodies and `toBodilessEntity()` fits revocation endpoints returning no payload.
- For Transit, verify Base64 UTF-8 payload fields and ensure plaintext is never persisted when Vault fails.
- Ensure no secrets, tokens, TLS keys, or response bodies appear in logs or exceptions.
- For side-effecting APIs (PKI issue, AppRole secret ID, dynamic credentials), evaluate idempotency before retrying.

### 12.2. Integration Tests Against Real Vault

| Test | Setup | Pass Criteria |
| --- | --- | --- |
| **Endpoint/path** | Test Vault with KV v2 at `secret/`. | `client.get().path("secret/data/...")` reads KV accurately without URL concatenation bugs. |
| **Namespace** | Environment with Vault namespaces. | Default and per-request overrides apply properly; cross-namespace access is denied. |
| **Token/ACL** | Workload token with `read` only on KV. | Allowed paths succeed; forbidden paths return 403. |
| **Session lifecycle** | Short-TTL tokens and real auth method. | `VaultTemplate` coordinates with `SessionManager` per configured strategy. |
| **TLS** | Vault with internal CA. | Connections succeed with valid CA; mismatched hostnames or untrusted CAs fail. |
| **Transit** | Test key and appropriate `update` policy. | Encode/encrypt/decrypt round-trips succeed with the authorized client/role. |
| **Response wrapping** | Authorized test endpoint with short TTL. | Receives metadata/token, verifies source via lookup, unwraps once. |
| **HTTP errors** | Missing paths, missing ACLs, simulated Vault failures. | Exceptions/statuses classify accurately with no unsafe fallbacks. |
| **Input paths** | Strings with `..`, slashes, encoded segments, and special characters. | Inputs rejected by validation or confined to allowed scope. |
| **Old–new parity** | Run legacy and migrated adapters against the same test Vault. | Equivalent business behavior and unchanged effective permissions. |

Vault dev/Testcontainers works well for standard KV/Transit testing; Vault Enterprise or an appropriately licensed environment is needed to test namespaces and certain enterprise secrets engines.

### 12.3. Observing Canary and Rollback

Monitor 401/403/404/429/5xx counts, Vault request latency, token renewals, TLS errors, retry counts, failed lease renewals, and connection pool behavior. Never put token names or secret values into metric labels. When rolling back, restore a **verified application build and client configuration**; rolling back does not reactivate credentials or leases that were already revoked.

## 13. Common Real-World Pitfalls

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `NoClassDefFoundError` or `NoSuchMethodError` on `VaultClient` | Build/runtime pulls an older Spring Vault or mismatched release-train Spring modules. | Inspect dependency tree/BOM; align Spring Vault/Framework/Boot/Cloud before rollout. |
| JSON body fails to convert | Missing or conflicting Jackson 3 or message converters. | Check classpath, codec versions, and JSON test fixtures. |
| Vault GET returns 404 after migration | Wrong `/v1/` prefix, missing KV v2 `data/` segment, or mismatched endpoint. | Use `VaultEndpoint` and proper relative paths; distinguish KV v1/v2. |
| 403 appears only on the new client | Wrong namespace, different session token, or insufficient ACL. | Check `.namespace(...)`, `.token(...)`, workload role, and effective policies. |
| `retrieve()` called but no HTTP request sent | Missing terminal method to trigger execution. | Call `requiredBody()`, `body()`, `toEntity()`, or `toBodilessEntity()`. |
| Customizer bean has no effect | Client created manually outside config infrastructure or overridden by another bean. | Check client wiring, where customizers are applied, and resulting beans. |
| TLS fails after changing request factory | New client uses different truststore/proxy/default SSL than legacy client. | Restore Vault-specific TLS config without disabling hostname verification. |
| Token expires between calls | Direct `VaultClient` calls hold a static token instead of using session lifecycle. | Wire `SessionManager` or use `VaultTemplate`. |
| Unexpected server/URL called | Unvalidated absolute URI or user-provided path accepted. | Fix endpoint, enforce path allowlists, and apply security patches. |
| Dynamic credentials/PKI break after client upgrade | Changed retry/exception mapping or mishandled session/response body. | Run integration tests for real operations and enforce non-duplication rules. |

## 14. Upgrade Checklist

- [ ] Confirm the environment runs **compatible** versions of Java, Spring Framework/Boot/Cloud, and Spring Vault.
- [ ] Apply the latest supported Spring Vault patch for the chosen line; check **CVE-2026-41698**.
- [ ] Locate all legacy `RestTemplateCustomizer`, `RestTemplateFactory`, `RestTemplateBuilder`, and namespace interceptors.
- [ ] Decide what stays on `VaultOperations` and what needs `VaultClient` for custom endpoints or HTTP behavior.
- [ ] Use `VaultClient.Builder`/`VaultClientCustomizer` for endpoints, namespaces, headers, and request factories.
- [ ] Keep `ClientAuthentication`/`SessionManager` managing workload tokens; never hardcode tokens into builders.
- [ ] Configure Vault-specific TLS/truststores and timeouts with hostname verification enabled.
- [ ] Use relative paths against a configured endpoint; validate any user-derived segments.
- [ ] Verify terminal operations trigger requests, KV v2 body/schema handling, and new exception types.
- [ ] Test auth/ACL, KV, Transit, PKI/leases, namespaces, and response wrapping in an appropriate environment.
- [ ] Canary deploy, monitor 401/403/5xx and latency, and prepare client-config rollback.

**Remember:** Spring Vault **4.1 does not remove `VaultTemplate`**; it adds a **fluent, customizable `VaultClient` HTTP layer**. `VaultClientCustomizer` is the new primary extension point, while `RestClientCustomizer` and `configureRestClient` cover lower-level HTTP needs. A successful upgrade preserves workload policies, tokens/sessions, paths, and secret confidentiality **while reducing reliance on legacy `RestTemplate` hooks**.

### Official References

- Spring Vault — Vault Client Access: https://docs.spring.io/spring-vault/reference/vault/vault-client.html
- Spring Vault — HTTP Client Support: https://docs.spring.io/spring-vault/reference/vault/client-support.html
- Spring Vault — `VaultClient` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html
- Spring Vault — `VaultClient.Builder` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html
- Spring Vault — `VaultClientCustomizer` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientCustomizer.html
- Spring Vault — Deprecated API List: https://docs.spring.io/spring-vault/reference/api/java/deprecated-list.html
- Spring Vault — Dependencies: https://docs.spring.io/spring-vault/reference/introduction/dependencies.html
- Spring Vault 4.1 GA (2026-06-10): https://spring.io/blog/2026/06/10/spring-vault-4-1-available/
- Spring Vault 4.1.2 (2026-11-19): https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/
