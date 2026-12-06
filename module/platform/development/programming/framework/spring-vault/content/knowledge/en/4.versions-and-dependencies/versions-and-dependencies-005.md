# HTTP Clients, JSON Libraries, and Data Conversion Mechanisms

In **SPRING_VAULT**, Java applications typically call HashiCorp Vault via `VaultOperations`/`VaultTemplate` to read KV secrets, encrypt with Transit, request PKI certificates, authenticate by workload identity, and track tokens/leases. A Java call like `kv.get("orders/config")` looks concise, but under the hood it has to perform several steps: construct the right HTTP path, attach the token and namespace, establish TLS, send the request, parse the JSON response, convert it into Java objects, and classify errors.

**Chapter:** Versions and Dependencies. This lesson explains **HTTP clients, JSON libraries, and data conversion mechanisms** in Spring Vault; it also guides dependency selection, security/connection configuration, KV v1/v2 handling, and integration testing.

**Expected outcomes:** you can trace the data flow, select the right `RestClient`/`VaultClient` or reactive client, configure the HTTP transport and Jackson, read secrets into a `Map` or POJO without confusing response formats, and diagnose errors caused by TLS, Vault permissions, JSON mapping, or API differences.

> **Reference version: 2026-11-25.** Examples focus on **Spring Vault 4.1.2**, **Java 17+**, and **Spring Framework 7.0.11+** per the 4.1.2 dependency documentation. The 3.x line targets Spring Framework 6.x and uses a different HTTP architecture. Artifact names, classes, and initialization calls should be cross-checked against the Javadoc of the exact version being deployed.

## 1. Path of a Secret Read Operation

```text
Business code: VaultOperations / VaultTemplate
              |
              |  kv.get("orders/config", AppSettings.class)
              v
  KV API (knows KV v1 vs. v2, builds endpoint, reads response)
              |
              v
  VaultClient (Spring Vault 4.1+)
      path + token + namespace + error translation
              |
              v
  Spring RestClient + HttpMessageConverter
      object -> JSON bytes / JSON bytes -> VaultResponse
              |
              v
  ClientHttpRequestFactory / HTTP transport
      TLS + CA trust + mTLS + connection/read timeout
              |
              v
  HTTPS /v1/... --> Vault Server
      workload token --> ACL policy --> KV / Transit / PKI
```

The response flows back in reverse:

1. The HTTP transport receives the **status, headers, and body**.
2. Spring Web's HTTP message converter uses **Jackson** to decode JSON; target types can be `VaultResponse`, `VaultResponseSupport<T>`, or another type.
3. `VaultClient`/`VaultTemplate` processes the status and Vault details such as KV version, lease metadata, and `wrap_info`.
4. The domain API returns a `Map`, POJO, or domain type such as a token/certificate depending on the operation.

**Three layers not to conflate:** the transport handles HTTPS connectivity; the converter handles JSON ↔ Java; the Vault domain API determines the meaning of paths and payloads. A broken JSON dependency can let the HTTP request succeed while the app fails to deserialize the response, whereas a misconfigured Vault policy can produce HTTP 403 even when every library and mapper is right.

## 2. Distinguishing HTTP APIs Across Spring Vault Generations

| Line | Underlying HTTP API | Recommended Spring Vault API | Upgrade Notes |
| --- | --- | --- | --- |
| **3.1.x / 3.2.x** | `RestTemplate`, `RestOperations` (imperative); `WebClient` (reactive) | `VaultTemplate`, `ReactiveVaultTemplate` | Stay on the same Spring Framework 6.x generation; inspect active `RestTemplateCustomizer` and request factories |
| **4.0.x** | Adds `RestClient` and `RestClientBuilder` on Spring Framework 7 | `VaultTemplate`; can be initialized from `RestClientBuilder` | Check HTTP transport, Jackson 3/2, and deprecated/removed APIs; OkHttp is no longer a supported client |
| **4.1.x** | Fluent `VaultClient` backed by `RestClient`, `ReactiveVaultClient` backed by `WebClient` | `VaultOperations`/`VaultTemplate` for domain APIs; `VaultClient` for specialized endpoints | `VaultTemplate(VaultClient, SessionManager)`; some older `RestTemplate`/customizer APIs are deprecated starting in 4.1 |

**Choosing by need:**

- **`VaultTemplate`:** primary choice for KV, Transit, PKI, tokens, and leases. It hides Vault HTTP API details and provides data-conversion conveniences.
- **`VaultClient`:** use when calling a Vault endpoint without a domain abstraction, or when working with HTTP methods/paths/headers/responses while keeping Vault-specific syntax.
- **`RestClient`:** for infrastructure code requiring direct HTTP control. `RestClient` itself **does not log in to Vault automatically**; you must manage tokens/namespaces and paths.
- **`ReactiveVaultTemplate` / `ReactiveVaultClient`:** for non-blocking chains built on `WebClient` and Reactor; session/token management must follow the reactive contract.

Do not rewrite all business code from `VaultOperations` to the fluent HTTP client just because 4.1 APIs exist. Conversely, if code deeply customizes `RestTemplate` to inject Vault tokens and namespaces, consider moving to `VaultClient` and `VaultClientCustomizer` once the baseline is compatible.

Sources: [VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html), [Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html), [VaultTemplate Javadoc 4.1](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).

## 3. Choosing an HTTP Transport: JDK or External Library?

Spring Vault 4.1.2 supports the following transports; **JDK `HttpClient` is the default choice when no suitable external client is present**:

| HTTP Transport | Typical Dependency | When It Fits | What to Check |
| --- | --- | --- | --- |
| **JDK `HttpClient`** | No external HTTP library beyond the JDK | Simple apps using the JVM truststore for TLS | Truststore, connect/read timeouts, proxies; do not assume custom mTLS is configured by default |
| **Apache HttpComponents 5** | `org.apache.httpcomponents.client5:httpclient5` | Need Vault-specific `SslConfiguration`, custom keystore/truststore, fine-grained connection pooling | Verify active request factory, mTLS, pooling, shutdown; avoid wire logging |
| **Reactor Netty** | `io.projectreactor.netty:reactor-netty` | Apps needing Netty transport, especially with reactive integration | Aligned Reactor/WebFlux versions, resource lifecycle, timeouts, and TLS |
| **Jetty** | Matching Jetty client module for the stack | Systems already using Jetty or requiring its connector | Do not confuse reactive Jetty artifacts with other Jetty artifacts |
| **Apache HTTP Core reactive** | `org.apache.httpcomponents.core5:httpcore5-reactive` | Reactive client using HttpComponents | Matching versions and reactive integration |

Adding a JAR **does not guarantee** the desired client is selected if multiple transports sit on the classpath. When you must pin a specific transport, construct the `ClientHttpRequestFactory` or reactive connector explicitly and verify it at runtime.

Maven example only when **you want Apache HttpComponents 5**:

```xml
<dependency>
    <groupId>org.apache.httpcomponents.client5</groupId>
    <artifactId>httpclient5</artifactId>
    <!-- Version managed by a compatible BOM -->
</dependency>
```

Gradle example if choosing **Reactor Netty** with the matching BOM imported:

```kotlin
dependencies {
    implementation("io.projectreactor.netty:reactor-netty")
}
```

These snippets illustrate dependencies only. Keep Spring Framework/WebFlux, HTTP client, and Reactor aligned via the BOM; do not add multiple transports just to "have everything." **Never enable HTTP wire logging in production**: `X-Vault-Token` headers and secret bodies can appear in logs.

Source: [HTTP Client Support – Spring Vault 4.1.2](https://docs.spring.io/spring-vault/reference/vault/client-support.html).

## 4. JSON Dependencies: Jackson 3, Jackson 2, and HTTP Message Converters

### 4.1. Why `spring-vault-core` Alone Is Not Enough for JSON

Spring Vault 4.x **does not pull Jackson in transitively** by default so the application can pick its JSON generation. On Spring Framework 7, **Jackson 3** (group `tools.jackson.*`) is the preferred path. Spring Vault 4.x maintains compatibility with Jackson 2 (group `com.fasterxml.jackson.*`), but if **both Jackson 2 and 3** are present, Spring Vault **prefers Jackson 3**; the docs also note the HTTP client targets Jackson 3.

Example `pom.xml` in an application **that already has a Spring Boot 4.x parent/BOM**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
    </dependency>
    <dependency>
        <groupId>tools.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <!-- Version managed by the Boot 4.x BOM -->
    </dependency>
</dependencies>
```

Corresponding Gradle example when **the Spring Boot BOM is already imported**:

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("tools.jackson.core:jackson-databind")
}
```

If using plain Spring Framework, actively manage Jackson 3 and Spring Framework 7 versions via a BOM or explicit versions. **Never copy a dependency without `<version>` into Maven/Gradle without dependency management.**

For Spring Vault 3.x + Spring Framework 6.x projects, keep **Jackson 2** from the 3.x stack's BOM and follow that version's documentation. When upgrading to Framework 7, check all mappers and modules (including Java Time, Kotlin, and custom serializers) rather than merely changing the `groupId`.

### 4.2. Mapper vs. Converter

The **Jackson mapper** converts JSON ↔ Java objects; for example, Jackson 3 uses types under `tools.jackson.databind` and Spring Boot 4 typically manages `JsonMapper`. **Spring HTTP message converters/codecs** select the appropriate mapper for `Content-Type: application/json` and the target request/response type.

```text
Java request object
      ↓  (Jackson + HttpMessageConverter)
JSON body  --HTTPS-->  Vault
      ↑
Vault JSON response
      ↓  (HttpMessageConverter + Jackson)
VaultResponse / VaultResponseSupport<T> / domain object
```

If an application configures a custom `RestClient` and passes it to `VaultClient.builder(restClient)`, that client **must include message converters** supporting `String`, `byte[]`, and JSON. A client configured with only a custom converter that drops the JSON converter can connect successfully yet fail at `retrieve().body(...)`.

In a Boot app containing both Jackson 2 and 3, do not assume a legacy custom `com.fasterxml.jackson.databind.ObjectMapper` automatically governs every Spring Vault 4.x request. Check which converter is actually wired into the client and test against structured Vault responses.

Sources: [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html), [VaultClient API – Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html), [Spring Boot – JSON](https://docs.spring.io/spring-boot/reference/features/json.html).

## 5. Configuring Endpoint, Timeout, and TLS for `VaultClient`

### 5.1. Initializing with `VaultEndpoint` and `SessionManager`

With Spring Vault 4.1, the code below shows how to wire a **low-level HTTP client** into `VaultTemplate`, assuming the app already configured a `SessionManager` capable of workload login (Kubernetes/JWT/AppRole or another fitting method):

```java
import java.net.URI;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

class VaultClientSetup {
    static VaultOperations create(SessionManager sessionManager) {
        VaultEndpoint endpoint = VaultEndpoint.from(
                URI.create("https://vault.internal.example:8200"));
        VaultClient client = VaultClient.builder()
                .endpoint(endpoint)
                .build();

        return new VaultTemplate(client, sessionManager);
    }
}
```

`https://vault.internal.example:8200` is an illustrative endpoint only. `VaultClient` handles Vault requests; **`SessionManager` is responsible for obtaining and reusing tokens** when paired with `VaultTemplate`. If calling `VaultClient` directly for an authenticated operation, attach the session token or use an appropriate client mechanism; calling `VaultClient.create(...)` alone does not log in automatically.

### 5.2. Timeouts and SSL Certificates

Spring Vault's `ClientOptions` provides connect/read timeouts (defaults documented in Javadoc are 5 seconds connect and 15 seconds read). You can build a request factory with appropriate settings. The example below deliberately avoids hard-coding the truststore password in source:

```java
import java.time.Duration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.client.ClientHttpRequestFactoryFactory;
import org.springframework.vault.support.ClientOptions;
import org.springframework.vault.support.SslConfiguration;

// trustStorePassword is supplied from runtime secret/config,
// never hard-coded as a literal in a Java file.
ClientOptions options = new ClientOptions(
        Duration.ofSeconds(3), Duration.ofSeconds(12));

SslConfiguration ssl = SslConfiguration.forTrustStore(
        new FileSystemResource("/etc/vault/tls/truststore.p12"),
        trustStorePassword);

ClientHttpRequestFactory factory =
        ClientHttpRequestFactoryFactory.create(options, ssl);
```

This assumes **`trustStorePassword` is a `char[]` supplied by the environment** and the truststore file exists; wiring the factory into the client:

```java
VaultClient client = VaultClient.builder()
        .endpoint(VaultEndpoint.from(
                URI.create("https://vault.internal.example:8200")))
        .requestFactory(factory)
        .build();

VaultOperations operations = new VaultTemplate(client, sessionManager);
```

These two blocks are **configuration illustrations** and should live in the same method with in-scope imports and variables. When manually creating/running a request factory, manage its initialization and resource shutdown lifecycle appropriately. Inside a Spring context, let managed beans handle lifecycle cleanly.

**Important constraint:** Spring Vault documentation notes that `SslConfiguration` **is applied via this mechanism only when Apache HttpComponents is on the classpath**. If using the default JDK `HttpClient`, configure the JVM truststore (such as `javax.net.ssl.trustStore`) or provide an appropriate SSL context/request factory; do not assume passing `SslConfiguration` to any transport yields the same result. For mTLS, besides the truststore you must configure a **keystore holding the client certificate/private key**, and the Vault server must enable corresponding TLS authentication.

Check individually:

- **Connect timeout:** time to establish the connection, including DNS/proxy behavior per transport.
- **Read/response timeout:** waiting for Vault's reply; do not set it so low that PKI requests or short retries frequently abort.
- **TLS:** hostname verification, CA chain, certificate expiration, SNI, mTLS client cert, and exact truststore path.
- **Connection pooling/keep-alive:** sized for pod count, request volume, and Vault limits; never instantiate a fresh HTTP client on every `kv.get()` call.
- **HA/load balancer:** proper endpoint or failover strategy; timeouts alone do not create a retry policy or guarantee idempotency.

Never fix TLS errors by disabling certificate or hostname verification in production. Doing so destroys Vault server identity guarantees and can allow tokens/secrets to be sent to a spoofed endpoint.

Sources: [ClientOptions API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/ClientOptions.html), [ClientHttpRequestFactoryFactory API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ClientHttpRequestFactoryFactory.html), [HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html).

## 6. Vault JSON Data: Envelope vs. Secret Payload

### 6.1. Vault Responses Are Not Always "Flat" POJOs

The Vault HTTP API usually returns an **envelope** containing metadata such as `request_id`, `lease_id`, `lease_duration`, `renewable`, `data`, `auth`, or `wrap_info` depending on the endpoint. `VaultResponse` maps the `data` field as `Map<String, Object>`; `VaultResponseSupport<T>` is the generic variant for `data` of type `T`.

Example logical payload of KV v1:

```json
{
  "request_id": "example-request-id",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "url": "https://api.internal.example",
    "maxRetries": 3
  }
}
```

With KV v2, the **raw HTTP JSON** normally has a nested `data` object inside `data` alongside version metadata:

```json
{
  "data": {
    "data": {
      "url": "https://api.internal.example",
      "maxRetries": 3
    },
    "metadata": {
      "version": 7
    }
  }
}
```

Both examples are **trimmed** to highlight the structural difference, not the full response returned by Vault Server. If you call `VaultClient.get().path("secret/data/orders/config")` directly, you must understand the v2 endpoint's JSON structure. If you call the domain API `vault.opsForKeyValue("secret", KV_2).get("orders/config")`, Spring Vault handles the KV v1/v2 difference and exposes the **secret data** through `VaultResponse.getData()`.

**Common mistake:** passing `"secret/data/orders/config"` to `opsForKeyValue("secret", KV_2).get(...)`, which prepends the KV prefix twice. Keep **mount** (`secret`) and **path within mount** (`orders/config`) separate.

### 6.2. Reading KV as `Map<String, Object>`

The example below assumes a `VaultOperations` bean is injected and the Vault mount `secret` is **KV v2**:

```java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

class SecretSettingsReader {
    private final VaultOperations vault;

    SecretSettingsReader(VaultOperations vault) {
        this.vault = vault;
    }

    Map<String, Object> load() {
        VaultKeyValueOperations kv =
                vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
        VaultResponse response = kv.get("orders/config");

        if (response == null || !response.hasData()) {
            throw new IllegalStateException("Required Vault config is missing");
        }
        return response.getRequiredData();
    }
}
```

`Map` is useful for secrets with dynamic structures; however, check actual runtime types before casting. For example, JSON numbers can become `Integer`, `Long`, or another numeric type depending on the mapper and magnitude; avoid writing `(Integer) map.get("maxRetries")` without type checks. For fixed-schema configs, POJOs are usually safer.

### 6.3. Converting Typed Responses into POJOs

`VaultKeyValueOperations` provides `get(String path, Class<T> responseType)`, returning `VaultResponseSupport<T>`. You can define a DTO:

```java
public record OrderConfig(String url, int maxRetries) { }
```

And read into the concrete type:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

class TypedSecretReader {
    private final VaultOperations vault;

    TypedSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    OrderConfig load() {
        VaultResponseSupport<OrderConfig> result = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config", OrderConfig.class);
        if (result == null || !result.hasData()) {
            throw new IllegalStateException("Required Vault config is missing");
        }
        return result.getRequiredData();
    }
}
```

`OrderConfig` is a **Java record** (Java 17+), so JSON field names and types must align. This code does not validate business values: beyond successful parsing, validate `url`, bounds on `maxRetries`, and required properties. For nested objects, datetimes, enums, or custom value types, you may need matching Jackson modules/converters.

**When should you avoid mapping straight to a POJO?** When the secret's schema changes frequently, when the response holds special lease/token metadata, or when Transit/PKI endpoints return distinct domain responses. In those cases, start from the domain API or `VaultResponse`, then extract and convert the exact `data` section needed.

Sources: [VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html), [VaultResponse API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html), [Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html).

## 7. Calling Endpoints with `VaultClient` and Understanding HTTP Message Conversion

Example when you need an endpoint without a domain API, using the fluent client (Spring Vault 4.1+). The code receives `VaultClient` and `SessionManager` from infrastructure configuration:

```java
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.VaultResponse;

class RawVaultReader {
    static VaultResponse readKvV2(
            VaultClient client, SessionManager sessionManager) {

        return client.get()
                .path("secret/data/orders/config")
                .token(sessionManager.getSessionToken())
                .retrieve()
                .requiredBody();
    }
}
```

Here:

- `path(...)` is the **Vault HTTP API path**, not a relative path inside a KV mount like `kv.get(...)`.
- `token(...)` takes a `VaultToken` from the session manager. Never hard-code tokens, and never log tokens or full `VaultResponse` payloads.
- `retrieve()` only builds a `ResponseSpec`; the **terminal call** such as `body(...)`, `requiredBody()`, or `toBodilessEntity()` is what sends the HTTP request.
- `requiredBody()` deserializes the response using Vault's default type; `body(SomeType.class)` uses HTTP message converters to convert the **entire JSON response** to the target type. If you only want the KV v2 payload inside `data.data`, handle the envelope properly or prefer `VaultKeyValueOperations`.

When converting generic types, Spring's `ParameterizedTypeReference<T>` preserves type information (e.g., `List<SomeDto>`) for the message converter. Still, never assume a Vault response is a bare list: most endpoints wrap data under `data` alongside metadata. Verify the exact API schema before choosing the target type.

### Distinguishing `VaultClient` Conversion from Spring Data Vault Repositories

If using **Spring Data Vault repositories**, there is another mapping layer:

```text
Vault JSON
   ↓ Jackson (HTTP → VaultResponse.data)
Map<String, Object>
   ↓ SecretDocument / VaultConverter / VaultCustomConversions
Spring Data entity (with @Secret, @Id...)
```

`VaultConverter` maps documents to entities and may write `_class` metadata for polymorphic types; `VaultCustomConversions` customizes mapping for types like `LocalDate` or value objects. This layer is only needed for **repositories**; an application calling `VaultTemplate.opsForKeyValue(...)` directly **does not** need to configure full Spring Data mapping.

Caution when writing via repositories: re-mapping a document can **overwrite fields not modeled** on the entity. If multiple apps edit the same KV secret, agree on schema, concurrency/CAS (when using KV v2), and avoid saving objects with unintended sensitive fields.

Sources: [VaultClient – Request/Response Conversion](https://docs.spring.io/spring-vault/reference/vault/vault-client.html), [Vault Repositories – Object to Vault JSON Mapping](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html).

## 8. JSON Beyond KV: Transit, PKI, Tokens, and Leases

All responses are HTTP/JSON, yet **you cannot treat `data` from every endpoint as a flat KV secret structure**:

| Vault Endpoint | Example JSON Response Contents | How to Use in Spring Vault |
| --- | --- | --- |
| KV v1/v2 | Secret key–value pairs; KV v2 includes version metadata | `opsForKeyValue` / `opsForVersionedKeyValue` |
| Transit encrypt/decrypt | Ciphertext, key version, Base64 plaintext per API | `opsForTransit`; use domain result objects rather than casting raw JSON |
| PKI issue | Certificate, private key, issuing CA, serial, lease/duration per role | `opsForPki`; protect keys/certs and manage rotation lifecycle |
| Token/auth | `auth.client_token`, policies, TTL, renewable | `ClientAuthentication` + `SessionManager`; do not just read `data` |
| Dynamic credentials | `data.username`/`data.password` with `lease_id`, `lease_duration` | `SecretLeaseContainer` and lifecycle APIs; metadata drives renewal/rotation |

**Example logic bug:** mapping every response into `Map<String, String>` and ignoring `lease_duration` leaves the app holding expired credentials. Or mapping Transit JSON directly as a KV secret can lead to mistaking a Base64 string for plaintext. Prefer domain APIs that understand engine semantics, and test schemas against a real server.

## 9. Reactive `WebClient` and Non-Blocking Conversion

Reactive Spring Vault uses **`ReactiveVaultTemplate`/`ReactiveVaultClient`** built on `WebClient`. To use them, the classpath needs Spring WebFlux and Reactor (normally brought in by `spring-webflux`/starter), plus appropriate JSON codecs.

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("org.springframework:spring-webflux")
    implementation("tools.jackson.core:jackson-databind")
}
```

This Gradle snippet assumes a BOM manages Spring/Jackson versions. **You do not need to run a WebFlux HTTP server** just to call Vault via reactive APIs; you still need a configured reactive session manager and HTTP connector.

Points to check:

- **Reactive chains** return `Mono`/`Flux`; JSON mapping happens on subscription, not when assembling the pipeline.
- Use `ReactiveSessionManager` to supply tokens under the reactive contract; avoid obtaining tokens via blocking calls on the event loop.
- Manage timeouts, retries, cancellation, and backpressure carefully; infinite retries on 403/404 or uncontrolled retries of secret-write/PKI calls can cause side effects.
- WebFlux codecs enforce specific buffer limits and decoding rules. If responses contain large certificate chains or payloads, inspect codec limits carefully rather than raising them unconditionally.

**Do not mix up `RestTemplate` and `WebClient` just because both use Jackson.** Their HTTP layers, decoding mechanisms, and client initialization differ; verify the active converters (imperative) or codecs (reactive) on the actual execution path.

Sources: [Reactive Infrastructure – Spring Vault](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html), [Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html).

## 10. HTTP/JSON Diagnostic Table and Resolution Guide

| Symptom | Suspected Layer | How to Verify |
| --- | --- | --- |
| `SSLHandshakeException` or `PKIX path building failed` | TLS/truststore/CA | Check certificate chain, hostname, truststore of the **active transport**, and mTLS role |
| `ConnectException`, timeout | DNS/network/proxy/request factory | Check endpoint, routing, connect/read timeouts, and connectivity from the same container/pod |
| JSON `HttpMessageNotReadableException`, converter or deserialization error | Jackson/HTTP message conversion | Check Jackson 2/3, `Content-Type`, DTO schema, custom modules, and configured converters |
| `NoClassDefFoundError`/`NoSuchMethodError` | Classpath/BOM | Inspect `spring-vault-core`, Spring Framework, Jackson/WebFlux/transport at runtime |
| KV v2 data looks like `{data:{...},metadata:{...}}` | Wrong API layer selected | Distinguish raw `VaultClient` from `opsForKeyValue(..., KV_2)`; avoid nesting `data` twice |
| Secret not found, returns `null` or `404` | Wrong mount/version/path, or deleted secret | Check KV v1/v2 and relative path; `readRequired` vs. optional read have different semantics |
| HTTP 401/403 | Auth, namespace, Vault policy | Check workload token, TTL, ACL path/capability, auth mount; do not assume a JSON error |
| HTTP 429/5xx | Vault load or server error | Apply bounded retries with backoff/jitter per operation type; monitor saturation |
| JSON parsed, yet POJO has unexpected `null` fields | Schema/mapping | Check key names, camelCase/snake_case, missing fields, numeric types, nulls, nested objects |
| Failures occur only after token/lease expires | Session/rotation | Inspect `SessionManager`, lease renewal/rotation, and clients holding stale credentials |

### Error-Handling Principles

`VaultClient` translates HTTP **4xx/5xx** responses into `VaultClientResponseException` or subclasses by default; `VaultTemplate` can translate errors into `VaultException` or domain-specific exceptions. Override `onStatus(...)` only when you fully understand its semantics. Specifically:

- **Never retry 403** infinitely; inspect ACLs and authentication setup.
- **Do not treat every 404 as "path does not exist"**: it can indicate wrong KV version, mount/path, or endpoint.
- **Do not retry PKI POST or KV writes** without evaluating idempotency, CAS, and side effects.
- **Never log full responses** to debug JSON if secrets or tokens may be present; log error codes, timestamps, masked endpoint names, and safe correlation/request IDs.

**Version security note:** Spring announced **4.0.5 and 4.1.2** on **2026-11-19** to fix **CVE-2026-41698** involving path traversal of secret paths. When accepting paths from external inputs, validate segments, reject `../` or unintended absolute URLs, prefer `VaultClient.path(...)` with a fixed endpoint, and keep dependencies patched. Swapping converters or transports alone does not fix path validation.

## 11. Integration Exercise: From HTTPS to a Typed DTO

A team needs the `orders-api` service to read configuration from `secret/orders/config` (KV v2) using Kubernetes workload authentication, with a Vault policy allowing only that secret. Goal: deserialize into `OrderConfig`, reject missing fields, and prevent data leaks.

**Suggested steps:**

1. Pick a consistent version set `JDK 17+ / Spring Framework 7 / Spring Vault 4.1.2`; declare Jackson 3. Add Apache HttpComponents only if specialized `SslConfiguration` is needed.
2. Specify the HTTPS endpoint, CA truststore, and connect/read timeouts; configure `VaultClient` and `SessionManager` using the ServiceAccount JWT/workload role instead of a root token.
3. Mount KV v2 at `secret`; create the `orders/config` secret with `url` and `maxRetries` keys; grant ACL `read` on API path `secret/data/orders/config`.
4. Read via `opsForKeyValue("secret", KV_2).get("orders/config", OrderConfig.class)`; check for `null`, validate `url` and `maxRetries`, and avoid printing values.
5. Test the happy path, mismatched JSON field types, missing secret, policy lacking `read`, bad CA, and Vault timeout.
6. If using Transit/PKI or dynamic credentials, add tests via the matching domain APIs, including token/lease expiration and consuming credentials after rotation.

Permission check example (illustrative Vault policy):

```hcl
path "secret/data/orders/config" {
  capabilities = ["read"]
}
```

This policy **grants read access only to the KV v2 secret** at the specified path. It does not grant mount discovery, metadata listing, secret writes, Transit, or PKI. If you use `opsForKeyValue("secret")` with automatic KV version detection, verify the mount-discovery permissions/responses required by Spring Vault; when you already know it is KV v2, specifying `KeyValueBackend.KV_2` explicitly is more predictable.

## 12. Production Readiness Checklist

- [ ] Spring Vault line matches Spring Framework and JDK; `spring-vault-core` resolves to a single expected version.
- [ ] Jackson 3/2 is chosen intentionally, and real converters and POJO responses are tested.
- [ ] HTTP client is verified (JDK, Apache, Reactor/Jetty); timeouts, TLS, mTLS, proxies, and connection resources are managed.
- [ ] `VaultClient`/`VaultTemplate` instances are reused, and the session manager is wired to workload auth with least-privilege Vault policies.
- [ ] KV v1/v2 paths, `data` envelope layers, and metadata are handled properly via domain APIs.
- [ ] Transit/PKI and dynamic secrets are not mis-mapped as plain KV; token/lease renewal and rotation are tested.
- [ ] No hard-coded root tokens, disabled certificate validation, or wire logging exposing secrets.
- [ ] Integration tests exist against a real or containerized Vault, with safe metrics/traces for HTTP/JSON errors.
- [ ] Spring Vault and HTTP/JSON dependency security patches are verified before deployment.

**Rule of thumb:** **`VaultTemplate` understands Vault operations**, **`VaultClient` understands Vault requests/responses**, **the HTTP client handles HTTPS/TLS/timeouts**, and **Jackson with message converters/codecs translates JSON to Java**. When errors occur, isolate the failing layer before tweaking dependencies or access policies.

### Official References

1. [Spring Vault 4.1.2 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
2. [Spring Vault – HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
3. [Spring Vault – Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
4. [Spring Vault – Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
5. [Spring Vault – Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
6. [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
7. [Spring Vault – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
8. [Spring Vault 4.1 – VaultClient.Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html)
9. [Spring Vault 4.1 – VaultKeyValueOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
10. [Spring Vault 4.1 – ClientHttpRequestFactoryFactory Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ClientHttpRequestFactoryFactory.html)
11. [Spring Boot 4 – JSON](https://docs.spring.io/spring-boot/reference/features/json.html)
12. [Spring Vault 4.0.5/4.1.2 – Security Fixes, 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
