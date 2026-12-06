# API Differences Across 3.x, 4.0, and 4.1+

Spring Vault is the HashiCorp Vault integration library for Java applications. It provides `VaultTemplate`/`VaultOperations` for working with KV secrets, workload authentication, token and lease lifecycles, Transit encryption, PKI, error handling, and testing against a real Vault instance. When upgrading, you cannot simply bump the Maven version number and assume HTTP communication, JSON mapping, and lifecycle management behave identically.

**Chapter:** Versions and Dependencies. This lesson focuses on **API differences and source-code impact** across Spring Vault 3.x, 4.0, and 4.1+, especially for applications using `VaultTemplate`, custom HTTP clients, or dynamic secrets.

> **Reference baseline: 2026-11-25.** The stable lines listed in Spring documentation at this time are 3.1.x, 3.2.x, 4.0.x, and 4.1.x; newly announced patches include **4.0.5 and 4.1.2**. The 4.1 API examples are verified against the 4.1.2 Javadoc/reference. "4.1+" describes the **API evolution direction starting from 4.1**, not a promise that an unreleased 4.2+ version will keep every API unchanged.

## 1. Map of Changes

| Aspect | Spring Vault 3.x | Spring Vault 4.0 | Spring Vault 4.1+ |
| --- | --- | --- | --- |
| Platform baseline | Spring Framework **6.x**, Java **17+** | Spring Framework **7.0**, Java **17+** | Spring Framework **7.0+** per active patch, Java **17+** |
| Primary business API | `VaultOperations`, `VaultTemplate`, `ReactiveVaultTemplate` | Templates remain the primary API | Templates **remain usable**; adds a new fluent client layer |
| Underlying synchronous HTTP | Primarily **`RestTemplate`** | Adds `RestClient` / `RestClientBuilder` | **`VaultClient`** (backed by `RestClient`) as the new foundation for Template |
| Reactive HTTP | `WebClient` backing `ReactiveVaultTemplate` | Continues reactive support | Adds **`ReactiveVaultClient`** with a fluent API over `WebClient` |
| Vault routing & headers | Template APIs and `RestOperations` callbacks | Adds new HTTP options | `VaultClient.path(...)`, `token(...)`, `namespace(...)` separate Vault intent from raw HTTP |
| JSON mapping | Primarily Jackson 2 | Adds Jackson 3, remains compatible with Jackson 2 | Continues Jackson 3/2; verify which mapper is selected on the classpath |
| HTTP transport | JDK `HttpURLConnection`, Apache HttpComponents, OkHttp 3, and reactive clients | Drops OkHttp; expands JDK `HttpClient`, Reactor, and Jetty for imperative mode | New client stack defaults to JDK `HttpClient` if no other suitable client is present |
| HTTP customization | `RestTemplateCustomizer`, `RestTemplateBuilder` | Adds `RestClientCustomizer` and `RestClientBuilder` | Prefer `VaultClientCustomizer`; several `RestTemplate` customizers are **deprecated** |
| KV v1/v2 | Usually `opsForKeyValue(mount, KeyValueBackend)` | Continued | Adds `opsForKeyValue(mount)` **auto-detecting the mount version** |
| Dynamic secret management | `SecretLeaseContainer`, `RequestedSecret`, lease events | Continued | Adds `ManagedSecret`, improves rotation including non-leased secrets |
| PKI/certificates | `opsForPki(...)`, custom certificate renewal logic | Continued | Adds `CertificateContainer` and `ManagedCertificate` for issuance/rotation management |
| Source compatibility | Pre-upgrade baseline | **Breaking changes** from Framework upgrade and removal of old deprecated APIs | Adds new APIs; **many older paths remain but are deprecated starting in 4.1** |

**Two milestones to remember:** **4.0** is the upgrade of the *library foundation and HTTP/JSON ecosystem*; **4.1** is the expansion of the *Vault-specific API model*, allowing gradual migration away from code paths tied to `RestTemplate` toward `VaultClient`.

Sources: [Spring Vault 4.0 GA](https://spring.io/blog/2025/11/18/spring-vault-4-0-goes-ga/), [Spring Vault 4.1 GA](https://spring.io/blog/2026/06/10/spring-vault-4-1-available/), [4.0 release notes](https://github.com/spring-projects/spring-vault/releases/tag/4.0.0), [4.1 release notes](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0).

## 2. Spring Vault 3.x: `VaultTemplate` and `RestTemplate`

In the 3.x line, `VaultTemplate` implements `VaultOperations` and typically relies on **`RestTemplate`** to send HTTP requests. Business code should depend on `VaultOperations`, while Vault endpoint, TLS, authentication, and session manager details are configured at the infrastructure layer.

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

class OrdersSecrets {
    private final VaultOperations vault;

    OrdersSecrets(VaultOperations vault) {
        this.vault = vault;
    }

    VaultResponse readConfig() {
        VaultKeyValueOperations kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
        return kv.get("orders/api"); // path relative to the KV mount
    }
}
```

**This is a secret-reading snippet**, assuming the `VaultOperations` bean has already been constructed with appropriate workload authentication. For KV v2, `opsForKeyValue("secret", KV_2)` handles assembling the KV v2-specific API path. You do not pass `secret/data/orders/api` to `kv.get()`; `data/` is a Vault HTTP API detail.

Existing APIs that remain important after upgrading:

- `vault.read(path)`, `vault.write(path, data)`, `vault.delete(path)`: path-level operations, suitable when you already know the mount type and server API.
- `vault.opsForKeyValue(mount, KeyValueBackend.KV_1/KV_2)`: selects KV by mount type, helping avoid KV v1 vs. v2 mistakes.
- `vault.opsForVersionedKeyValue(mount)`: reads/writes specific versions, metadata, soft-delete, or destroy when using KV v2.
- `vault.opsForTransit(mount)`, `vault.opsForPki(mount)`, `vault.opsForToken()`: domain-level Transit, PKI, and token operations.
- `LifecycleAwareSessionManager` and `SecretLeaseContainer`: token/lease management that already existed **before** 4.1; do not mistake them for brand-new 4.1 APIs.
- `doWithVault(...)` and `doWithSession(...)`: escape hatches to `RestOperations` for calling endpoints not yet covered by the Template API. These are key areas to inspect carefully when changing the HTTP layer.

In 3.x, developers often built `RestTemplate` manually or attached interceptors to inject Vault namespace, token, timeouts, and TLS. That works, but it mixes Vault logic with HTTP logic—especially risky if paths come from untrusted sources. Restrict paths to trusted configuration, validate segments, and never allow user input to become an absolute URL.

Reference: [Spring Vault 3.2 – VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html) and [3.2 – Client Support](https://docs.spring.io/spring-vault/reference/3.2/vault/client-support.html).

## 3. From 3.x to 4.0: Platform, HTTP Client, and JSON Changes

### 3.1. Spring Framework 7 and Removed Deprecated APIs

Spring Vault **4.0 requires Spring Framework 7** and will not run on Framework 6.x in a Spring Boot 3.x app by mixing dependencies. Release 4.0.0 also removes previously **deprecated** APIs, adopts **JSpecify** nullability annotations, and upgrades aligned dependencies (such as Spring Data, Spring Security, and Kotlin). For Java, the minimum runtime remains **17**; do not assume Framework 7 mandates Java 21.

Typical impact:

1. Compilation errors from methods/classes removed in 4.0: replace them with the APIs documented in the 4.0 Javadoc before proceeding.
2. Binary errors like `NoSuchMethodError` / `NoClassDefFoundError` when `spring-core`, `spring-web`, or Spring Data modules from **two generations** appear on the classpath.
3. With Kotlin or strict nullability tooling, JSpecify annotations may expose places where code assumed non-null values.

Do not blindly rewrite every `VaultTemplate` call: domain methods such as `read`, `write`, `opsForTransit`, and `opsForPki` are preserved. Let compiler errors, official APIs, and tests guide your changes.

### 3.2. `RestClient` in 4.0 Is Not `VaultClient` from 4.1

Spring Vault 4.0 adds support for **Spring Framework `RestClient`** and **`RestClientBuilder`** to create/wire `VaultTemplate`; the primary model remains `VaultTemplate`. Only starting in **4.1** does **`org.springframework.vault.client.VaultClient`** appear with its own builder, `path()`, `token()`, and `namespace()`.

```java
// Spring Vault 4.0: RestClientBuilder API (infrastructure setup illustration)
import org.springframework.vault.client.RestClientBuilder;
import org.springframework.vault.core.VaultTemplate;

RestClientBuilder restClientBuilder = RestClientBuilder.builder()
        .endpointProvider(endpointProvider);

VaultTemplate vault = new VaultTemplate(restClientBuilder, sessionManager);
```

Here `endpointProvider` and `sessionManager` are infrastructure beans configured for the environment; the snippet illustrates the **4.0 constructor**, not a complete application. In projects using the Spring Cloud Vault starter, you normally let auto-configuration create these beans rather than rewriting manual initialization.

### 3.3. Jackson 3 and HTTP Transport

Spring Vault 4.0 moves to support **Jackson 3** (Maven group `tools.jackson.*`) while maintaining compatibility with **Jackson 2** (`com.fasterxml.jackson.*`). **Spring Vault does not pull in a Jackson library transitively just to pick one for the application**: you must have the right mapper on the classpath, preferably managed by the Spring Boot BOM.

```xml
<!-- On a Spring Framework 7 / Boot 4 stack, use Jackson 3 -->
<dependency>
    <groupId>tools.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <!-- version managed by the Spring Boot 4 BOM -->
</dependency>
```

If **both Jackson 2 and Jackson 3** are present, Spring Vault prefers Jackson 3. Therefore, applications with custom `ObjectMapper` setups, Kotlin modules, serializers/deserializers, or custom JSON converters must re-test Vault response ↔ POJO mapping. A Jackson Kotlin issue occurred in 4.0.0 and was fixed in subsequent patches; do not equate "supports both versions" with "every legacy JSON configuration works unchanged."

On the HTTP side, **OkHttp support was removed in 4.0**. Supported client options now include JDK `HttpClient`, Apache HttpComponents, Reactor Netty, and Jetty depending on mode; JDK `HttpClient` is the default when no other suitable client is available. If you previously configured `OkHttp3ClientHttpRequestFactory` or set timeouts/TLS through OkHttp, migrate that configuration to a supported client and run TLS connectivity tests.

References: [Spring Vault 4.0 release notes](https://github.com/spring-projects/spring-vault/releases/tag/4.0.0), [4.1 – HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html), and [Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html).

## 4. Spring Vault 4.1+: `VaultClient` and `ReactiveVaultClient`

`VaultClient` is a **synchronous fluent API** sitting between `VaultTemplate` and `RestClient`. It understands Vault concepts instead of forcing users to build `X-Vault-Token` or `X-Vault-Namespace` headers or assemble URIs manually. `ReactiveVaultClient` provides the equivalent for `WebClient` flows and is a **new type**, even though `ReactiveVaultTemplate` already existed.

### 4.1. Reading with `VaultClient`

```java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.support.VaultResponse;

// Example usage inside a service with an injected SessionManager
VaultClient client = VaultClient.create(
        VaultEndpoint.create("vault.internal.example", 8200));

VaultResponse response = client.get()
        .path("secret/data/orders/api")       // KV v2 API path
        .token(sessionManager.getSessionToken())
        .retrieve()
        .requiredBody();
```

**Preconditions:** `sessionManager` is already configured for workload login and token renewal (Kubernetes/JWT/AppRole or another appropriate method), and the host is illustrative. `VaultClient` provides token header syntax, but calling raw `VaultClient` **does not automatically invoke all `SessionManager` mechanics** unless you pass the token or configure authentication. Never hard-code Vault tokens into source code or print `response` to logs.

At the HTTP level, `VaultClient` requires the **real Vault endpoint path**: KV v2 includes `data/` in the path. If you want to write `kv.get("orders/api")` without dealing with `data/`, use `VaultTemplate.opsForKeyValue(...)` as shown below.

### 4.2. Pairing `VaultClient` with `VaultTemplate`

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.support.VaultResponse;

VaultOperations vault = new VaultTemplate(client, sessionManager);
VaultKeyValueOperations kv = vault.opsForKeyValue("secret");
VaultResponse result = kv.get("orders/api");
```

The `VaultTemplate(VaultClient, SessionManager)` constructor was added in **4.1**. Calling `opsForKeyValue("secret")` **without passing `KeyValueBackend`** is also new in 4.1: it queries Vault to detect whether the mount is KV v1 or KV v2. This method requires network connectivity and can fail if mount metadata cannot be read. Make sure your Vault policy permits the mount-detection request; if you already know the mount type, `opsForKeyValue("secret", KeyValueBackend.KV_2)` remains explicit and avoids a version-discovery call.

Key differences to keep in mind:

| Scenario | Recommended API |
| --- | --- |
| 3.x/4.0, mount is known to be KV v2 | `opsForKeyValue("secret", KeyValueBackend.KV_2).get("orders/api")` |
| 4.1+, need automatic KV version detection | `opsForKeyValue("secret").get("orders/api")` |
| 4.1+, need to read version 3 or metadata | `opsForVersionedKeyValue("secret")` |
| 4.1+, Vault endpoint not covered by Template | `VaultClient.get()/post()/delete().path(...)` |

**No new API grants Vault permissions automatically.** Reading KV, detecting mounts, and performing PKI/Transit operations still depend on the token's policy, namespace, and actually mounted secrets engines.

### 4.3. Scoping Paths to the Endpoint and Absolute URL Risks

When `VaultClient` is created with a `VaultEndpoint`, using `.path(...)` controls how paths are resolved relative to the configured Vault instance, preventing an unexpected absolute URL string from pointing to another server. However, the API still offers ways to supply full `URI` values, and `VaultTemplate` still has string-based path methods. Therefore:

- Prefer `.path("transit/encrypt/orders-key")` and constant or validated values from code or trusted configuration.
- Avoid concatenating user input directly into paths, especially segments containing `../`, URL-encoded traversal, leading `/` characters, or absolute URL strings.
- Clearly separate **mount path** and **secret path**, and never use untrusted data to choose namespace, token, or Vault endpoint.
- Enforce TLS and sensible timeouts; log only sanitized error details with tokens and secrets masked.

This has concrete security relevance: **Spring Vault 4.0.5 and 4.1.2**, released on **2026-11-19**, fix **CVE-2026-41698** involving path traversal via unsanitized secret path parameters. When using 4.0/4.1, select a patched release and continue validating inputs.

### 4.4. Distinguishing Exceptions Across Layers

`VaultClient`/`ReactiveVaultClient` standardize transport/response failures through **`VaultClientResponseException`** (in the `VaultException` hierarchy), exposing the HTTP status, headers, and response body at the client layer. `VaultTemplate`/domain APIs may translate errors into an appropriate `VaultException`; do not assume the exact same exception class surfaces identically across both layers.

Operationally: **401/403** typically means checking token, namespace, and policy; **404** can mean a missing secret, wrong KV version/path, or wrong mount; connection/timeout errors call for bounded retries and monitoring. A `404` is not a reason to automatically write a new secret. With `vault.read(...)`, handle the `null` return case; with `readRequired(...)` or `requiredBody()`, expect missing-data handling to differ from nullable methods.

Sources: [Spring Vault – Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html), [VaultClient Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html), [Evolving Spring Vault blog post](https://spring.io/blog/2025/12/26/evolving-spring-vault/), and [4.0.5/4.1.2 patch advisory](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/).

## 5. Migrating HTTP Customization When Upgrading to 4.1

A common reason projects get stuck on older APIs is **custom code creating HTTP client beans**, namespace interceptors, request factories, or TLS/timeout settings. Starting in 4.1, `VaultTemplate` constructors accepting `RestTemplateBuilder` or `ClientHttpRequestFactory` in certain signatures, along with `RestTemplateCustomizer`/`RestTemplateBuilder`, are marked **deprecated** to encourage `VaultClient` and the new client customizers. **Deprecated does not mean immediately removed in 4.1.**

| Previously | Direction in 4.1+ | Why |
| --- | --- | --- |
| `RestTemplateCustomizer` to add a Vault namespace | `VaultClientCustomizer`; use `builder.defaultNamespace(...)` | Expresses clearly that this is a Vault request property |
| Interceptor manually setting `X-Vault-Token` | `VaultClient.token(VaultToken)` or `VaultTemplate` with session manager | Reduces manual token handling; simplifies token lifecycle control |
| Manually creating `RestTemplate` to call Vault endpoints | `VaultClient` or `VaultTemplate` backed by `VaultClient` | Keeps paths/namespaces and error handling inside the Vault-specific layer |
| General `RestClient` tuning (timeouts, HTTP factory, converters) | `RestClientCustomizer`, `VaultClient.Builder.configureRestClient(...)`, or appropriate factory | Low-level transport settings still belong to the HTTP client |
| Overriding `VaultTemplate.doCreateRestTemplate(...)` | Constructor accepting `VaultClient` and matching customizers | Avoids relying on deprecated hooks |
| Reactive custom `WebClient` | `ReactiveVaultClientCustomizer` or matching reactive client | Prevents turning reactive calls into blocking operations |

Example bean using Spring Vault **4.1+** configuration infrastructure:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration
class VaultCustomization {

    @Bean
    VaultClientCustomizer namespaceCustomizer() {
        return builder -> builder.defaultNamespace("team-orders");
    }
}
```

`VaultClientCustomizer` beans are picked up by supported Spring Vault configuration infrastructure and applied to `VaultClient.Builder`. If a project constructs `new VaultClient` manually, **customizer beans do not automatically affect** that instance: you must apply the configuration explicitly. With Spring Cloud Vault, check the Cloud Vault version paired with 4.1 and its auto-configuration behavior; do not mix starters and Core from different generations.

Pay special attention to request factories: in 3.x the default client could be `HttpURLConnection`, whereas 4.x defaults to JDK `HttpClient`. Do not test only "reading one secret": test proxies, mTLS, CA truststores, timeouts, connection pooling, request body streaming, and safe retry behavior.

Reference: [VaultClientCustomizer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientCustomizer.html), [HTTP API migration post](https://spring.io/blog/2025/12/26/evolving-spring-vault/).

## 6. Secret Lifecycle API in 4.1: `ManagedSecret`

`SecretLeaseContainer` has existed in earlier versions to manage `RequestedSecret`, renew leases, and publish `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseExpiredEvent`, and `SecretLeaseErrorEvent`. In 4.1, **`ManagedSecret`** lets you attach application update actions directly to a managed secret instead of writing custom event listeners and filters in every consumer.

Model:

```text
Vault dynamic credentials (database/creds/orders)
             │
             ▼
      SecretLeaseContainer
       renew / request again
             │
             ▼
         ManagedSecret
       mapping + callback
             │
             ▼
    Update user/password
    for the active pool / client
```

In an application with a `HikariDataSource` bean, Spring documentation shows an example using `ManagedSecret.rotating("mysql/creds/my-role", secrets -> secrets.as(UsernamePassword::from).applyTo(...))` to feed new username/password credentials into the datasource. **The goal is updating the application when secrets rotate**; whether credential updates apply only to new connections or also affect open connections depends on pool configuration and how connections are closed/opened. Do not treat the callback as a guarantee that all existing JDBC sessions are replaced immediately.

`ManagedSecret` supports rotation models for **leased secrets** as well as non-leased secrets that still require rotation, subject to Vault capabilities and policies. Choose appropriate TTLs, token lifetimes, retry limits, and expired-secret handling. Even though the new abstraction reduces boilerplate, still keep secret values out of logs, metric tags, and exception messages.

**A key test case:** the token used to obtain credentials expires; `LifecycleAwareSessionManager` or equivalent session logic logs in again, yet old leases are revoked. Verify that `SecretLeaseContainer` requests fresh credentials and the application actually adopts the new values.

## 7. Certificate Management API in 4.1: `CertificateContainer`, `ManagedCertificate`

In 3.x/4.0, the PKI API `opsForPki()` provided issue/revoke operations, while scheduling rotation and updating TLS/SSL inside the application usually fell on the integrator. Starting in 4.1:

- **`CertificateContainer`**: manages requesting and re-issuing certificates based on expiration, along with lifecycle and events.
- **`ManagedCertificate`**: registers a certificate to manage plus a callback when the certificate bundle changes; can be wired into certificate consumers such as SSL bundles.
- **`RequestedCertificate`** and related events: describe certificate requests and re-issuance cycles.

Condensed example using the 4.1 API:

```java
@Bean
ManagedCertificate tlsCertificate(SslBundles sslBundles) {
    VaultCertificateRequest request = VaultCertificateRequest.builder()
            .commonName("orders.internal.example")
            .ttl(Duration.ofHours(12))
            .build();

    return ManagedCertificate.issue(
            "orders-tls", "orders-pki-role", request,
            bundle -> sslBundles.register("orders-tls",
                    bundle.createKeyStore("orders-key")));
}
```

This example illustrates wiring a PKI role and callback into an SSL bundle; import the exact types in your project and verify that `SslBundles` or your registry supports registration/updating as expected. **PKI certificates may not carry a Vault lease**; rotation timing is driven by certificate validity and container policy rather than token renewal. Verify that the certificate consumer actually reloads key/trust material on rotation.

`CertificateContainer` is a lifecycle component: the bean must be registered and started at the right time. The documentation warns that callbacks may arrive after initialization hooks such as `@PostConstruct`, so verify initialization ordering and certificate readiness before starting HTTP servers or database clients that require mTLS.

Source: [Credential Rotation – SecretLeaseContainer, ManagedSecret, CertificateContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).

## 8. Existing APIs Worth Keeping When They Already Fit

Not all code needs to be rewritten to `VaultClient` after upgrading. Guidelines:

| Need | Preferred API | Why |
| --- | --- | --- |
| KV v1/v2 CRUD by mount | `VaultOperations.opsForKeyValue(...)` | Domain API hides HTTP path details and simplifies response handling |
| KV v2 version/metadata/soft-delete/destroy | `opsForVersionedKeyValue(...)` | Clear API for versions and metadata |
| Transit encrypt/decrypt | `opsForTransit(...)` | Expresses cryptographic intent clearly; plaintext need not be stored in KV |
| On-demand PKI issue/revoke | `opsForPki(...)` | Domain API remains well suited |
| PKI certificates needing automatic rotation | `ManagedCertificate` + `CertificateContainer` (4.1+) | Manages lifecycle instead of one-off issuance |
| Leased database credentials needing runtime updates | `ManagedSecret` (4.1+) or `SecretLeaseContainer` | Integrates with renewal/rotation events |
| Specialized Vault endpoint without a Template API | `VaultClient` (4.1+) | Fluent Vault-specific HTTP; avoids `RestOperations` callbacks in new code |
| Fully reactive architecture | `ReactiveVaultTemplate` and `ReactiveVaultClient` (4.1+) when needed | Avoids blocking the event loop with synchronous calls |

**On security:** upgrading Spring Vault does not automatically change a token's permissions. Use workload-bound authentication, least-privilege Vault policies, proper namespaces, TLS, and renewal/rotation aligned with the application.

## 9. Practical Migration Workflow from 3.x via 4.0 to 4.1

### Step 1 — Inventory Existing APIs and Dependencies

Locate the following usages in your application code:

```text
VaultTemplate / VaultOperations / ReactiveVaultTemplate
RestTemplateBuilder / RestTemplateCustomizer
RestOperationsCallback / doWithVault / doWithSession
ClientHttpRequestFactory / OkHttp3ClientHttpRequestFactory
MappingJackson2HttpMessageConverter / ObjectMapper
SessionManager / LifecycleAwareSessionManager
SecretLeaseContainer / LeaseListener
opsForKeyValue / opsForVersionedKeyValue
opsForTransit / opsForPki
```

Along with the actual resolved versions from the classpath, rather than just looking at declared dependencies:

```bash
# Maven
mvn dependency:tree
mvn help:effective-pom

# Gradle
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-core
```

### Step 2 — Upgrade to a Compatible Baseline

- **3.1.x** generally pairs with Spring Framework **6.1.x**, and **3.2.x** with **6.2.x**. Do not jump from Boot 3 / Framework 6 to Spring Vault 4.x in isolation.
- Select Spring Boot 4 / Framework 7 along with the matching BOM and Spring Cloud release train if using `spring-cloud-starter-vault-config`.
- Upgrade to a **patched release** of Spring Vault in the matching branch; as of 2026-11-25, the published 4.x patches are **4.0.5 / 4.1.2**.
- Check Jackson, HTTP transport, previously deprecated APIs, nullability, and any internal classes the application extends.

### Step 3 — Stabilize Behavior on 4.0 Before Refactoring Architecture for 4.1

First keep business code on `VaultOperations` and verify KV, Transit, PKI, and tokens/leases work properly on Framework 7. Then replace incompatible OkHttp/Jackson/HTTP client configurations. Splitting into two steps helps distinguish whether an error comes from the **4.0 platform upgrade** or the **4.1 client model transition**.

### Step 4 — Gradually Adopt `VaultClient` Where Needed

Replace raw HTTP callbacks and custom interceptors where appropriate. Migrate `RestTemplateCustomizer` to `VaultClientCustomizer`; use `RestClientCustomizer` for timeouts, connectors, and converters. Do not replace domain APIs that already work well just to adopt newer syntax.

### Step 5 — Security and Operational Testing

| Scenario | Expected Outcome |
| --- | --- |
| Workload login via Kubernetes/JWT/AppRole | No hard-coded root token; token carries the right policy; re-login after expiration works as designed |
| KV v1 and KV v2 on separate mounts | Returns expected values; `data/` is not prepended twice; missing secrets are handled cleanly |
| 4.1 KV version detection | Has permission to inspect mount info and detects the right version; missing permissions fail clearly |
| Transit encrypt/decrypt | Payloads round-trip properly; sensitive plaintext/ciphertext is never logged |
| PKI issue/rotation | Certificate has expected role/CN/TTL, and clients adopt the new certificate after rotation |
| Expired token/lease, Vault returns 401/403 | Proper session/lease recovery; no infinite retries or policy bypass |
| Vault 404/429/5xx or timeout | Errors classified accurately with bounded timeout/backoff and metrics; tokens/secrets never logged |
| Paths from external sources | Rejects malformed paths, traversal, and absolute URIs; never redirects to another host |
| JSON mapper upgrade | Jackson 3/2 causes no conversion errors; POJO/Kotlin custom serializers work |

Write integration tests against a test Vault instance (Testcontainers is an option if Docker infrastructure is available) with policies and secrets engines close to production. Mocking `VaultOperations` only verifies business logic; it cannot replace testing authentication, leases, mounts/paths, TLS, or Vault API error responses.

## 10. Technical Decision Summary

**3.x:** `VaultTemplate` + `RestTemplate` form the core architecture; KV/Transit/PKI APIs and lease containers are already present. **4.0:** upgrades to Framework 7, adds `RestClient`/Jackson 3, changes HTTP transports, and removes old deprecated APIs. **4.1+:** adds `VaultClient`/`ReactiveVaultClient`, KV version detection, `ManagedSecret`, and `ManagedCertificate`/`CertificateContainer`; several `RestTemplate` configuration APIs become deprecated for gradual migration.

For business code already using `VaultOperations`, usually **keep the domain APIs and upgrade the platform first**. For code manually building HTTP clients, namespaces, tokens, or rotation loops, **read the 4.1 Javadoc to pick the replacement path**. Finish with a dependency tree check, tests against real workload identity/policies, and verification against published security patches.

### Official References

1. [Spring Vault 3.2 – VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html)
2. [Spring Vault 3.2 – HTTP Client Support](https://docs.spring.io/spring-vault/reference/3.2/vault/client-support.html)
3. [Spring Vault 4.0 GA (2025-11-18)](https://spring.io/blog/2025/11/18/spring-vault-4-0-goes-ga/)
4. [Spring Vault 4.0 – Release Notes](https://github.com/spring-projects/spring-vault/releases/tag/4.0.0)
5. [Spring Vault 4.1 GA (2026-06-10)](https://spring.io/blog/2026/06/10/spring-vault-4-1-available/)
6. [Spring Vault 4.1 – Release Notes](https://github.com/spring-projects/spring-vault/releases/tag/4.1.0)
7. [Spring Vault 4.1 – VaultClient Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html)
8. [Spring Vault 4.1 – VaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
9. [Spring Vault 4.1 – Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
10. [Spring Vault 4.1 – Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
11. [Evolving Spring Vault: Introducing VaultClient](https://spring.io/blog/2025/12/26/evolving-spring-vault/)
12. [Spring Vault 4.0.5 and 4.1.2 – CVE-2026-41698 Patch (2026-11-19)](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
