# SSL Bundles, Timeouts, and Transport Configured via Builder

## 1. Lesson objectives and context

This lesson belongs to the **Spring RestClient** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. When a Java service makes an HTTPS call to a partner, success does not depend solely on URIs, methods, headers, and JSON: the application must also **trust the right server certificate**, optionally present a **client certificate (mTLS)**, bound wait times, and control connection reuse.

Spring `RestClient` provides a synchronous HTTP API for the application, while Spring Boot components such as `RestClient.Builder`, **SSL bundles**, and request factories configure the transport. This lesson explains how to combine them verifiably, without disabling TLS verification or creating a new HTTP client per request.

After this lesson, you will be able to:

- Distinguish `RestClient`, `RestClient.Builder`, `ClientHttpRequestFactory`, and the actual HTTP transport.
- Declare SSL bundles for truststores and, when needed, keystores for mTLS.
- Apply bundles using Spring Boot's `RestClientSsl` utility or via `SslBundles` to build an `SSLContext` for JDK/Apache clients.
- Configure connect timeouts, read/response timeouts, connection pool wait timeouts, and overall deadlines.
- Understand builder configuration order, pool lifecycles, HTTP errors vs TLS/I/O errors, and retry boundaries.
- Test untrusted certificates, mTLS, slow connections, mid-body server disconnects, and overloaded pools.

**Version scope:** Examples are based on **Java 17+**, **Spring Framework 6.1+**, **Spring Boot 3.2+**, and Apache HttpClient 5.x for Apache examples. `RestClient` was introduced in Spring Framework 6.1. APIs and package locations of Boot utilities may shift in newer Boot lines; rely on your locked Boot BOM/dependency management and consult Javadoc before copying configurations across versions. Timeout values and pool sizes below are illustrative only, not default optimal settings.

## 2. Builder configures the Spring API; request factory determines the transport

`RestClient` is a **synchronous (blocking)** HTTP API with a fluent interface. A `RestClient.Builder` configures base URLs, default headers, interceptors, status handlers, and **`ClientHttpRequestFactory`**. The factory acts as the bridge to JDK HttpClient, Apache HttpClient 5, or another transport.

```mermaid
flowchart TD
    A[Application: OrderGateway] --> B[Built RestClient]
    B --> C[ClientHttpRequestFactory]
    C --> D{Choose transport}
    D --> E[JDK java.net.http.HttpClient]
    D --> F[Apache HttpClient 5 Classic]
    E --> G[TLS context / timeout / connection reuse]
    F --> H[TLS context / timeout / connection pool]
    G --> I[Partner HTTPS API]
    H --> I
    J[Spring Boot SSL bundle] --> K[KeyManager / TrustManager / SSLContext]
    K --> G
    K --> H
```

| Component | Responsible for | Notes |
|---|---|---|
| `RestClient.Builder` | Configuring `RestClient` before creating an instance | Does not send requests; call `build()` to create the client. |
| `RestClient` | Building URIs, methods, headers, reading bodies, handling HTTP statuses per Spring API | Blocking; no automatic reactive backpressure. |
| `ClientHttpRequestFactory` | Translating Spring operations to the underlying HTTP client | Determines most I/O configuration capabilities. |
| `SslBundles` / `RestClientSsl` | Providing/configuring TLS from Boot bundles | Does not replace hostname verification or trusted host scoping. |
| `SSLContext` | Supplying key/trust material for TLS handshakes | Does not directly govern overall timeouts or retries. |
| Apache connection manager | Global pool, per-route limits, socket reuse | Must be closed on application shutdown. |
| Application layer | Overall deadline, bulkhead, retries, idempotency, telemetry | Does not appear automatically by calling `requestFactory(...)`. |

**Important distinction:** `RestClientSsl` is a utility for **applying SSL configuration onto the builder** in compatible Spring Boot environments; `SslBundles` is the registry holding SSL bundles bound from configuration. Neither is an independent HTTP client.

### 2.1. Inject the Spring Boot-configured builder

In properly auto-configured Spring Boot applications, prefer injecting `RestClient.Builder` from the Spring container. That builder may already have Boot's `RestClientCustomizer`s, observations, and shared settings applied.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfig {

    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://partner.example.com")
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

Do not assume manually calling `RestClient.builder()` or `new RestClient.Builder()` (not a public API) automatically applies all Spring Boot customizers. Also **do not assume Spring Boot pre-creates `RestClient` beans per upstream**: the application must define dedicated beans matching each partner's URL, certificates, tokens, and SLOs.

Values like base URLs and tokens must have clear scopes. Do not store a global mutable Bearer token in a client shared across multiple tenants; attach tokens **per request**.

## 3. What problem do SSL bundles solve?

In HTTPS, clients verify the server certificate and host identity to avoid connecting to spoofed servers. When a partner requires **mutual TLS (mTLS)**, the client also presents its own certificate and private key when requested by the server during the TLS handshake.

A Spring Boot **SSL bundle** packages TLS-related components: key material, trust material, and protocol options/settings. It enables **configuring TLS by name** rather than scattering truststore paths, passwords, and `SSLContext` setup code across classes.

| Component | Function | Needed on every HTTPS connection? |
|---|---|---|
| Truststore (or trust certificates) | CAs/certificates the client uses to verify servers | Proper trust material is required; may use JVM's default truststore. |
| Keystore + private key | Client identity certificate and private key for mTLS | Only when the server requires certificate-based client authentication or equivalent. |
| `SSLContext` | Combines trust managers, key managers, and TLS settings | Used by transport to execute the handshake. |
| Hostname verification | Verifies certificate is valid for the URI's hostname | **Must remain enabled**, even when the server uses a private CA. |
| TLS handshake | Negotiates protocol version, ciphers, verification, and session setup | Can fail due to trust, cert expiration, client cert, hostname, or protocol. |

**An SSL bundle does not automatically make every RestClient use that TLS config.** You must apply the bundle to the **right** builder/request factory. With three partners, ensure you never accidentally use partner A's truststore or client certificate when calling partner B.

### 3.1. Declaring a PKCS12 truststore in `application.yml`

Suppose a partner server uses an internal CA missing from the JVM's default truststore. Provision a truststore securely and declare:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner:
          truststore:
            location: file:/etc/integration/tls/partner-truststore.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

This registers a bundle named **`partner`**. Boot's `jks` config key applies to Java keystores/truststores, including PKCS12 when declaring the corresponding type. The path is a deployment environment path, not a requirement to commit secrets or truststores into source control.

- `location`: truststore path on the runtime host. `classpath:...` can also be used for non-sensitive packaged resources; factor in certificate rotation policies.
- `password`: loaded from secret store/environment; **never write real passwords into Git, logs, or exception messages**.
- `type`: keystore format, `PKCS12` in this example.
- Configuring a custom truststore **is not a mechanism to bypass hostname verification**. Server certificates must still match the hostname and be valid under TLS policy.

**Critical mistake:** Using a trust-all `TrustManager`, `NoopHostnameVerifier`, or disabling TLS validation to "fix" test environment errors. The proper fix is installing trusted CAs/certificates and matching server hostnames or fixing partner certificates.

### 3.2. Adding a keystore when mTLS is required

If the partner requires client certificate authentication, add the following keys **within the same bundle**:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner:
          keystore:
            location: file:/etc/integration/tls/client-identity.p12
            password: ${PARTNER_CLIENT_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/integration/tls/partner-truststore.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

`keystore` holds the client identity and private key; `truststore` holds trust material used to verify the server. If the private key has its own password, configure the bundle's key settings according to the file format and Boot version.

**mTLS involves two distinct verifications:** the server verifies the client certificate; the client must still verify the server certificate. Adding a client keystore does not replace the truststore or hostname verification.

### 3.3. PEM bundles and certificate rotation

Spring Boot also supports PEM-based SSL bundles, useful when platforms provision certificate chains and private keys as PEM files. Choosing PEM vs JKS/PKCS12 depends on your organization's secret provisioning; the key is separating client identity from trust material and restricting file permissions.

**Do not assume hot reload by default.** Replacing certificate/truststore files on disk does not guarantee an already-created `RestClient`/connection pool immediately adopts the new keys; that depends on the Boot version's reload features and actual HTTP transport. Establish a rotation plan: update trust/keys, re-initialize context/clients if needed, drain old connections, and test post-rotation.

## 4. Approach 1: Applying bundles via Spring Boot's `RestClientSsl`

On Spring Boot versions providing `RestClientSsl`, bundles can be applied directly to the builder. This reduces boilerplate for building `SSLContext`/factories when TLS needs are standard.

```java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerSslConfiguration {

    @Bean
    RestClient partnerSslRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner"))
                .build();
    }
}
```

Here:

1. Spring Boot binds `spring.ssl.bundle.jks.partner.*` into an SSL bundle.
2. `ssl.fromBundle("partner")` creates a customizer for `RestClient.Builder`.
3. `builder.apply(...)` applies the SSL settings to HTTP transports supported by the utility.
4. `build()` constructs a `RestClient` using HTTPS with the configured trust/key material.

**Prerequisites:** requires a valid SSL bundle configuration and Spring Boot support for `RestClientSsl`. If the bean is absent or APIs differ in your version, use `SslBundles` + an explicit factory from section 5 or adapt to version documentation.

**Configuration order is especially critical:** if after `apply(ssl.fromBundle("partner"))` you call `requestFactory(...)` with another custom factory, the new factory can **replace the transport configured by the SSL utility**. As a result, the bundle no longer protects your connections as expected. When custom timeouts, proxies, pooling, or SSL are needed, configure **one final factory** carrying both TLS and transport settings, and verify with tests.

### 4.1. Setting headers and calling the API

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public record OrderDto(String id, String state) {}

public OrderDto getOrder(
        RestClient partnerSslRestClient,
        String id,
        String accessToken) {

    return partnerSslRestClient.get()
            .uri("/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers -> headers.setBearerAuth(accessToken))
            .retrieve()
            .body(OrderDto.class);
}
```

`RestClient` only handles fluent requests and HTTP responses; TLS occurs in the underlying transport. With `retrieve()`, 4xx/5xx statuses are normally handled by Spring as HTTP errors. If the handshake fails before a response arrives, there is **no 401/500 status** to read; it is a transport/TLS error.

## 5. Approach 2: Using `SslBundles` + JDK HttpClient for explicit factory control

When you need certainty that the client uses JDK transport and specific timeouts, obtain `SSLContext` from the bundle and construct `JdkClientHttpRequestFactory`.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;

import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerJdkTransportConfiguration {

    @Bean
    RestClient partnerJdkRestClient(
            RestClient.Builder builder, SslBundles sslBundles) {

        SslBundle bundle = sslBundles.getBundle("partner");
        SSLContext sslContext = bundle.createSslContext();

        HttpClient jdkClient = HttpClient.newBuilder()
                .sslContext(sslContext)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(jdkClient);

        factory.setReadTimeout(Duration.ofSeconds(5));

        return builder
                .baseUrl("https://partner.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

This is an **alternative strategy to Approach 1**; do not mix both approaches on one bean without understanding override rules.

**Role of each layer:**

- `SslBundles` looks up TLS configuration by name; `createSslContext()` builds the context from the respective key/trust material.
- `HttpClient.newBuilder().sslContext(...)` configures JDK transport to use that context for TLS. JDK `HttpClient` supports connection reuse, HTTP/2 if negotiated, and `connectTimeout` for new connections.
- `JdkClientHttpRequestFactory` provides the blocking bridge from `RestClient` to the JDK HTTP client, while accepting `setReadTimeout` in compatible Spring APIs.
- `RestClient.Builder.requestFactory(...)` installs that factory as the bean's final transport.

**Timeout warning:** `setReadTimeout(Duration)` on the factory does not guarantee an **end-to-end deadline** across an entire business flow with retries or streaming. Exact behavior depends on how the factory maps the timeout to the JDK request; test against servers delaying headers and bodies to know your version's real bounds.

### 5.1. Never disable hostname verification

`SSLContext` specifies trust/key material, yet does not mean the application should turn off host checks. JDK `HttpClient` performs HTTPS verification using JDK defaults. Never supply custom `SSLParameters` disabling endpoint identification or use internal JDK flags to bypass hostname verification.

When calling `https://partner.example.com`, the certificate must contain a valid SAN for that hostname. If a test server runs at `https://localhost`, issue a test certificate with SAN `localhost` rather than disabling host verification.

### 5.2. View the timeout path as a whole

```mermaid
sequenceDiagram
    participant A as RestClient / Gateway
    participant P as Transport / Pool
    participant S as HTTPS Server
    A->>P: Request connection or open new
    Note over A,P: Pool wait / connect timeout
    P->>S: TCP connect + TLS handshake
    Note over P,S: TLS wait conditions vary by transport
    P->>S: HTTP request
    S-->>P: Status + headers
    S-->>P: Body chunks
    P-->>A: Spring response / DTO
    Note over A,S: Overall operation deadline covers body and retries
```

For very large or streaming response bodies, callers must bound completion **through finishing reading the body**, not just receiving headers.

## 6. Approach 3: Apache HttpClient 5 when extensive pool and transport tuning is needed

For gateways calling multiple partners, an HTTP connection pool provides global and per-route limits, connection-lease wait timeouts, proxies, and detailed network options. `HttpComponentsClientHttpRequestFactory` connects Apache **Classic** to blocking Spring `RestClient`.

The snippet below illustrates wiring `SSLContext` from a bundle into **Apache HttpClient 5 Classic**'s TLS socket factory. Apache 5 TLS/connection-manager APIs have evolved or deprecated items across 5.x releases: this example uses the common socket factory pattern; newer releases may move toward corresponding TLS socket strategies. Verify against your application's dependencies/BOM.

```java
import java.time.Duration;
import javax.net.ssl.SSLContext;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.DefaultHostnameVerifier;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactoryBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerApacheTransportConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient(SslBundles sslBundles) {
        SSLContext context =
                sslBundles.getBundle("partner").createSslContext();

        var tlsSockets = SSLConnectionSocketFactoryBuilder.create()
                .setSslContext(context)
                .setHostnameVerifier(new DefaultHostnameVerifier())
                .build();

        var pool = PoolingHttpClientConnectionManagerBuilder.create()
                .setSSLSocketFactory(tlsSockets)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(6))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestClient partnerApacheRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        return builder
                .baseUrl("https://partner.example.com")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        partnerApacheClient))
                .build();
    }
}
```

Key points:

1. **Same SSL bundle:** the Apache transport receives `SSLContext` from bundle `partner` and uses `DefaultHostnameVerifier`. Never use trust-all or no-op verifiers.
2. **Shared pool:** the `CloseableHttpClient` bean is closed on Spring context shutdown; the factory reuses this client across many requests.
3. **`setMaxConnTotal(80)`** and **`setMaxConnPerRoute(16)`** are Apache Classic pool socket limits, not fixed optimal request counts. Benchmark and monitor leased/pending counts under load.
4. **`setConnectionRequestTimeout(2s)`** bounds lease wait when the pool is saturated; **`setConnectTimeout(3s)`** covers new connections; **`setResponseTimeout(6s)`** covers the response phase per Apache semantics. Do not sum them into an "11-second deadline".
5. **Disable automatic retries and redirects** here so business boundaries control them explicitly. If re-enabled, guard against double retries and redirects carrying Authorization headers.

**Proper lifecycle:** on app shutdown, Spring closes the managed Apache client/pool. Never close `CloseableHttpClient` right after each `RestClient.get()` and never create a pool per HTTP call. If sharing a manager across multiple clients, clearly establish **who owns closing the manager**.

**Important note:** `PartnerApacheTransportConfiguration` and `PartnerJdkTransportConfiguration` are **two independent options**. When adopting into the same project, enable only the bean/`@Qualifier` needed for that upstream; registering both without distinction can make type-based `RestClient` injection ambiguous.

## 7. Three timeout types and overall deadlines differ

| Bound | JDK/Spring factory | Apache 5 Classic | What it does NOT guarantee |
|---|---|---|---|
| Connect timeout | `HttpClient.Builder.connectTimeout` | `ConnectionConfig.connectTimeout` | Does not cover all steps: DNS, TLS, waits, body, and retries. |
| Waiting for connection | JDK does not expose an Apache-style lease timeout | `RequestConfig.connectionRequestTimeout` | Does not ensure fast server responses. |
| Waiting/reading response | `JdkClientHttpRequestFactory.setReadTimeout` per Spring version | `RequestConfig.responseTimeout` | Not an overall deadline across all reads/bodies/retries. |
| Entire operation | Must be managed by application/orchestration layer | Must be managed by application/orchestration layer | Effective only when cancellation and cleanup wire down to calls/streams. |

If a task has a **4-second deadline**, and the first attempt already waited 1 second on the pool, 1 second on connect/TLS, and received HTTP 503 after 1.5 seconds, only 0.5 seconds remain for a retry. Retrying `Retry-After: 5` here is pointless because the time budget is exhausted.

Time segments to account for:

- Application queue/bulkhead wait time (if used).
- Pool connection acquisition wait time.
- DNS, TCP connect, TLS handshake, and proxy negotiation if used.
- Sending request body, waiting for headers, receiving/deserializing response body.
- Backoff and retry attempts.
- File writing or result processing if counted toward the SLA.

With streaming responses, a per-I/O-operation read timeout may not stop a server trickling **small chunks steadily**, dragging total duration past limits. A deadline tracking to the **last byte**, with cancellation and resource cleanup, is needed.

### 7.1. Never layer timeouts without understanding order

Spring `RestClient.Builder` sets the request factory; the factory/transport enforces I/O timeouts. Setting timeouts in Apache `RequestConfig` while also calling timeout setters on the factory in another version or letting a later customizer overwrite the factory can yield unexpected effective behavior.

Implementation rules:

1. Pick **one clear source of truth** for each timeout type.
2. Specify all three marks: pool wait, connect, response/read, plus overall deadline.
3. Inspect the actual factory `RestClient` uses after all customizers have run.
4. Verify with network fault tests: slow connect, slow headers, trickled bodies, saturated pools.
5. Enforce an **application concurrency limit/bulkhead** independent of the pool so excessive callers do not block threads indefinitely.

### 7.2. TLS timeouts have subtleties

`connectTimeout` typically governs TCP connection establishment, not necessarily the full TLS handshake across all clients/versions. Test slow handshakes, servers closing sockets before/after `ClientHello`, slow proxy CONNECTs, and verify timeouts hold under mTLS.

Do not apply one "5-second readTimeout" to all APIs: a 2 KiB JSON endpoint and a 3 GiB download endpoint have very different profiles. Separate clients and deadlines when SLOs differ substantially.

## 8. Configuring with `@ConfigurationProperties` and splitting clients per partner

In real applications, avoid hardcoding base URLs/pools/timeouts across multiple classes. HTTP endpoint configs and SSL bundle names can be combined via `@ConfigurationProperties`. The SSL bundle name stays decoupled from passwords in business config; actual secrets live under `spring.ssl.bundle.*`.

```yaml
integration:
  clients:
    partner:
      base-url: https://partner.example.com
      ssl-bundle: partner
      connect-timeout: 3s
      read-timeout: 6s
      max-concurrent-calls: 20
```

Configuration record:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.clients.partner")
public record PartnerClientProperties(
        URI baseUrl,
        String sslBundle,
        Duration connectTimeout,
        Duration readTimeout,
        int maxConcurrentCalls) {}
```

Beans using `PartnerClientProperties` must be registered via `@EnableConfigurationProperties(PartnerClientProperties.class)` or `@ConfigurationPropertiesScan`. When building the client, verify `baseUrl` uses HTTPS, the host is on an allowlist, the bundle is registered, durations are positive, and concurrency is within valid bounds. Then retrieve `sslBundles.getBundle(properties.sslBundle())` to wire into the transport as in sections 5/6; replace fixed timeouts with values from properties.

**Successful binding does not mean requests are right.** Custom YAML keys under `integration.clients.partner.*` do not affect `RestClient` automatically unless the application binds and applies them.

### 8.1. Multiple upstreams with distinct TLS needs

Example:

| Upstream | Configuration | Why separate |
|---|---|---|
| Orders API | SSL bundle `orders`, tight deadline, moderate pool | Transactional API requiring low p95 and dedicated auth. |
| Document API | SSL bundle `documents`, long transfers, small pool | Prevent downloads from starving order resources. |
| Legacy API | Custom truststore or proxy/mTLS | Different security and network constraints. |

Separate `RestClient` beans—or at least factories/clients/pools—where isolation is required. Having one client with a mutable token/truststore swapped between requests risks credential leaks or race conditions.

## 9. HTTP outcomes, TLS errors, and I/O errors must be classified separately

When calling `RestClient.retrieve()`, 4xx/5xx responses are usually handled by Spring via `RestClientResponseException` subclasses. I/O/TLS failures before receiving an HTTP response are wrapped in transport errors such as `ResourceAccessException`, typically carrying the underlying cause.

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public class PartnerOrderGateway {

    private final RestClient client;

    public PartnerOrderGateway(RestClient client) {
        this.client = client;
    }

    public record OrderDto(String id, String state) {}

    public OrderDto load(String id, String token) {
        try {
            return client.get()
                    .uri("/orders/{id}", id)
                    .headers(headers -> headers.setBearerAuth(token))
                    .retrieve()
                    .body(OrderDto.class);
        } catch (RestClientResponseException e) {
            throw new PartnerHttpFailure(e.getStatusCode().value(), e);
        } catch (ResourceAccessException e) {
            throw new PartnerTransportFailure(e);
        }
    }

    public static final class PartnerHttpFailure
            extends RuntimeException {
        private final int status;

        PartnerHttpFailure(int status, Throwable cause) {
            super("Partner responded with HTTP " + status, cause);
            this.status = status;
        }

        public int status() { return status; }
    }

    public static final class PartnerTransportFailure
            extends RuntimeException {
        PartnerTransportFailure(Throwable cause) {
            super("Partner transport failed", cause);
        }
    }
}
```

| Situation | Symptom | Resolution |
|---|---|---|
| HTTPS returns HTTP 200 and JSON | `body(OrderDto.class)` returns DTO | Check for null body / data contract. |
| HTTP 401/403 | HTTP status present | Check Bearer token/scope; do not confuse with TLS client cert. |
| HTTP 429/503 | Status present and possibly `Retry-After` | Bounded retry if idempotent and deadline remains. |
| Untrusted server certificate | Handshake/PKIX error in cause | Install proper CA/chain; never disable verification. |
| Hostname mismatches SAN | TLS verification failure | Fix hostname/certificate; never use no-op verifier. |
| Server rejects mTLS | Handshake fails or server returns HTTP error depending on stack | Check keystore, alias/key, chain, and server expectations. |
| TCP refused, DNS failure, connection reset | Transport error | Preserve cause, classify network; retry only if safe. |
| Pool wait exceeded | Apache connection lease timeout | Monitor leased/pending/concurrency; do not blame TLS by default. |
| Body truncated after 200 | Error reading body | Do not treat response as complete success; clean up streams/temp files. |

Never log verbatim error bodies or full URLs containing secrets. SSL exceptions can expose keystore paths or hostnames that require control in multi-tenant environments. Always retain causes for diagnostics while applying proper log redaction.

### 9.1. Does retrying after a TLS failure make sense?

**Untrusted certificate, hostname mismatch, or invalid client cert errors** usually reflect invalid configuration or trust relationships. Retrying continuously rarely helps and can cause retry storms. Consider retries only for transient network errors, per endpoint policy and deadline.

If a POST reached the server and the response was lost, whether the server processed the action is unknown. Use a **server-supported idempotency key** or reconciliation mechanism; using SSL bundles does not alter this property.

## 10. Connection management, certificates, and shutdown

A shared client enables connection reuse, lowers TCP/TLS handshake overhead, and stabilizes resource consumption. However, certificates, pools, and sockets have lifecycles:

- **Initialize once:** create `RestClient` and transport/pool beans per upstream or configuration policy.
- **Bounded pools:** Apache `maxConnTotal` and `maxConnPerRoute` bound sockets; add application-level concurrency limits as well.
- **Idle time and stale connections:** transports need stale-connection validation/eviction policies as supported by the version; test after upstream drops keep-alive.
- **Shutdown:** close application-owned Apache `CloseableHttpClient`/connection managers and executors. Never close them per request.
- **Certificate rotation:** when CAs or client certs change, follow a procedure to update context/clients and ensure new connections pick up new key/trust material; **do not assume modifying certificate files on disk suffices**.
- **Runtime security:** private key/truststore files must have minimal read permissions. Secrets from environment/Kubernetes secret managers must never be printed in startup logs or metrics.

If operating `WebClient` instead of `RestClient`, use a reactive connector (`ClientHttpConnector`) and matching transport. `HttpComponentsClientHttpRequestFactory` in the Apache example is for **blocking `RestClient`**; do not pass it directly to `WebClient`.

## 11. Observability must measure both HTTPS and HTTP

```mermaid
flowchart LR
    A[Caller] --> B[RestClient / Spring Observation]
    B --> C[Transport / connection pool]
    C --> D[DNS / TCP / TLS]
    D --> E[HTTP upstream]
    B -.-> F[HTTP status / error mapping]
    C -.-> G[Pool leased / pending]
    D -.-> H[TLS / connect / timeout]
    E -.-> I[Latency / retries / bytes]
```

Track the following signals:

| Metric | Role |
|---|---|
| Upstream, HTTP method, route template | Classify errors by service; avoid real IDs in metric labels. |
| p50/p95/p99 completion latency | Expose latency tails from proxies, TLS, or slow bodies. |
| HTTP status 2xx/4xx/429/5xx | Distinguish upstream responses from connection establishment failures. |
| Connect, handshake, timeout, I/O errors | Pinpoint which phase failed. |
| Apache pool leased/available/pending | Detect connection exhaustion, queuing, and per-route contention. |
| Retry count/reason, remaining deadline | Spot retry storms and budget overruns. |
| Trace/span and correlation ID | Link inbound requests, outbound HTTP calls, and logs. |

A Boot-provided `RestClient.Builder` is usually where observation/customizers enter the client, depending on Micrometer/tracing dependencies and configuration. However, **do not assume metrics/tracing are enabled** simply by having `RestClient`. Verify actual spans and metrics. Never log authorization headers, cookies, sensitive bodies, private keys, certificate passwords, or full truststore paths if prohibited by security policy.

## 12. Testing TLS bundles and timeouts over a real network

`MockRestServiceServer` is useful for checking URIs, headers, converters, and Spring HTTP status mapping, yet when mocks replace the request factory, tests **do not prove TLS, mTLS, socket timeouts, or connection pooling work**. Integration tests against a controlled real HTTPS endpoint are required (e.g., WireMock or MockWebServer with TLS, local HTTPS server with test certificates).

Recommended test matrix:

| Scenario | What to verify |
|---|---|
| Server uses certificate signed by CA in bundle `partner` | Handshake succeeds; proper HTTP response received. |
| Server uses untrusted CA | Handshake fails; not surfaced to service as HTTP 500. |
| Certificate valid for `api.example.com` while URL is `localhost` | Hostname validation fails; never disabled to pass tests. |
| Server requires mTLS, client holds valid cert | Handshake succeeds; server authenticates client identity. |
| Missing client cert, wrong key, or expired cert | Handshake fails clearly; no infinite retries. |
| Slow TCP connect or slow proxy CONNECT | Real transport timeout triggers; test timeouts per phase. |
| Server sends slow headers or slow chunked body | Distinguish response/read timeout from overall deadline. |
| 100 concurrent requests against a 16-connection route pool | Observe pending count, pool wait timeout, and latency; no unbounded sockets. |
| Server returns HTTP 429/503 with `Retry-After` | Status captured; retries respect policy and deadline. |
| Server closes socket mid-response | Partial body not returned as success; streams/files cleaned up. |
| Rotating truststore/client cert while client runs | Verify reload/rebuild behavior and draining of old connections. |
| Shutdown with active requests | Controlled client/pool close; no indefinitely hanging sockets/threads. |

### 12.1. Valuable integration test sequence

1. Stand up a local HTTPS server with a certificate and valid SAN for the test hostname; create a dedicated test CA.
2. Load the test CA into bundle `partner`'s truststore. Call the endpoint via **a real `RestClient` attached to a real request factory**.
3. Call the same endpoint using a bundle lacking the CA and verify a TLS error occurs; **never modify code to disable verification**.
4. Enable client authentication on the server and supply a test keystore; verify both with and without client certificates.
5. Simulate slow headers/bodies and load-test the pool; compare observed outcomes against configured timeouts.
6. Verify no secrets appear in logs/traces; rotate the bundle and verify post-rotation clients adopt new trust/keys per design.

If tests only mock responses at the `RestClient` layer, the TLS failures in steps 2–4 will never trigger. That is why real socket testing is essential when selecting a transport.

## 13. Practical exercise: two partners with different TLS and SLOs

**Context:** A Spring Boot service needs to call:

- **Orders API:** `https://orders.example.com`, uses mTLS with a client certificate, target p95 under 800 ms, max 20 concurrent calls; GET and order-creating POST with idempotency key.
- **Reports API:** `https://reports.example.com`, uses a custom CA truststore, large downloads, max 4 concurrent downloads; completion times may be long.
- Each partner has different certificate rotation procedures and timeout configurations.

**Tasks:**

1. Declare two SSL bundles `orders` and `reports` using JKS/PKCS12 or PEM, ensuring secrets come from secure configuration sources.
2. Create two `RestClient` beans via Boot's builder; pick either `RestClientSsl` to apply bundles or `SslBundles` + explicit factories when deep pool/timeout control is required.
3. Demonstrate that the Orders bean uses the proper client certificate and verifies server hostname; Reports trusts only its designated CA.
4. Set dedicated timeouts, deadlines, and concurrency caps. For Apache, verify pool wait times using concurrent requests exceeding the per-route limit.
5. Separate HTTP 429/503 statuses, PKIX/TLS errors, and connect timeouts in error mapping and telemetry.
6. Write integration tests covering valid CA, wrong CA, SAN mismatch, server requiring mTLS, slow body responses, saturated pool, and socket closes.
7. Practice truststore/keystore rotation in a test environment; observe which components must be rebuilt/reloaded.
8. Ensure POSTs are never retried without an idempotency contract, even though TLS is configured properly.

**Success criteria:** each `RestClient` uses the right SSL bundle and transport; invalid certificates are rejected; timeouts are measured at socket/pool layers; no tokens or private keys leak into logs; retries are bounded; resources close cleanly per lifecycle; and the two partners are properly isolated.

## 14. Common mistakes and key takeaways

- **Configuring `spring.ssl.bundle.*` but forgetting to apply it to the builder/factory:** the HTTP client may keep using the default truststore instead of the intended bundle.
- **Using `RestClientSsl` and then replacing the request factory in a later step:** SSL may no longer apply to the final transport.
- **Confusing truststore and keystore:** truststore verifies the server; keystore holds client identity for mTLS.
- **Disabling hostname verification:** removes a core TLS protection layer, even if the connection "works".
- **Believing connect timeout covers the entire HTTPS call:** misses DNS, TLS, pooling, body, and retries.
- **Treating `responseTimeout` as total SLA:** chunked responses or multiple attempts can still exceed the deadline.
- **Creating a new pool/client per request:** wastes handshakes and risks socket leaks.
- **Grouping HTTP 503 and `SSLHandshakeException` as the same error type:** triggers wrong retries and masks trust/certificate bugs.
- **Assuming certificate rotation automatically takes effect on all live clients:** updating `SSLContext` and rebuilding transports may be needed.
- **Using HTTP mocks to claim mTLS works:** Spring-layer mocks do not verify real network TLS paths.
- **Using Classic factory for WebClient:** blocking `RestClient` and reactive `WebClient` require different connector types.

**Key takeaway:** `RestClient.Builder` defines the Spring API and selects `ClientHttpRequestFactory`; the HTTP transport executes TLS, sockets, and pooling. Spring Boot **SSL bundles** provide named shared key/trust material; `RestClientSsl` is a convenient application path when compatible, while `SslBundles` allows explicit factory configuration. Timeouts, TLS verification, retries, connection lifecycles, and real-network testing must be designed together.

**Self-check questions:** If the truststore is valid yet the certificate's SAN does not match the URL, what happens? Why can calling `requestFactory(...)` after `apply(ssl.fromBundle(...))` misconfigure TLS? Where does HTTP 503 differ from a certificate error? When 50 calls simultaneously wait on a 16-connection pool, which timeouts and metrics must you measure? When replacing a client certificate on disk, how will you verify a running client picks up the new key?
