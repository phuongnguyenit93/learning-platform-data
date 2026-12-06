# Read Timeout

## 1. Problem: An API Waiting on an Unresponsive Authorization Server

Suppose an application `orders-api` built with **Spring Boot / Spring Security** receives an OAuth 2.0 **opaque access token**:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

With an opaque token, the Resource Server (RS) typically cannot read and verify every piece of metadata from the token string itself. The RS calls **token introspection per RFC 7662** at the Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "exp": 1893456000
}
```

But what happens if the AS **received the request, the TCP/TLS connection remains open, yet no response data arrives for many seconds**? If the RS has no read time limit, many user requests can simultaneously **stall at the authentication step**, tying up worker threads/connections, increasing API latency, and triggering cascading failures.

That is why we must understand **read timeout**. The lesson **"Read timeout"** belongs to the **Remote call resilience** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is placing reasonable time limits on **remote introspection calls**, distinguishing timeouts from **inactive tokens**, and coordinating **scope, audience, expiry, revocation, caching, and resilience** to preserve security when a distributed system fails.

> **Security invariant:** **A read timeout proves neither that a token is invalid nor valid; it only proves reading data did not complete within the HTTP client's limit.** When unable to verify the token, the RS **must not create a privileged Authentication or assume `active:true`**.

## 2. What Is a Read Timeout?

A **read timeout** is the time limit for waiting to **read data from a connection/network I/O** according to the HTTP client's mechanism. In many blocking HTTP clients, this value corresponds closely to a **socket read inactivity timeout**: a read operation must receive data within the allowed window, or else throw a timeout error.

Example:

```text
RS mở kết nối tới AS:                 OK
RS gửi POST /introspect:             OK
AS nhận request:                     OK
AS chưa gửi byte response nào:       800 ms
HTTP client read timeout:            800 ms
Kết quả:                              đọc timeout, chưa xác minh token
```

**Note:** Depending on the library and version, `readTimeout` may apply to **a single read, the gap between bytes/chunks, or a response phase**. **Do not assume read timeout is the deadline for the entire HTTP request**. Check the semantics of the HTTP client in use and configure a separate **end-to-end deadline** when needed.

A read timeout may cause the HTTP client to throw an exception such as **`SocketTimeoutException`**, or be wrapped in higher-level Spring/HTTP client exceptions. Exception classes and handling points **depend on version, request factory, and reactive/blocking stack**; do not rely on a single exception name when designing HTTP responses.

## 3. Timing Diagram: At Which Leg Does the Timeout Occur?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Resource Server
    participant H as HTTP client của RS
    participant A as Authorization Server
    C->>R: GET /api/orders/42 + Bearer T1
    R->>H: POST /introspect T1
    H->>A: Kết nối TLS + gửi request
    A-->>H: Chưa có response body / chậm xử lý
    Note over H,A: Read timeout hết hạn theo client semantics
    H--xR: Read timeout exception
    R-->>C: Từ chối truy cập; lỗi xác minh/availability theo policy
    Note over R,C: Không tạo principal giả; không gọi Controller có quyền
```

At the point of a read timeout:

- It is **uncertain** whether token `T1` is active or inactive.
- The AS may still be processing the request after the RS stopped waiting.
- The AS may return a **late** result, after the RS already canceled/failed that request.
- Another client or a subsequent call may receive a different result because **AS state/revocation changed**.
- The RS must not conclude "timeout = token revoked" or "timeout = token still active".

A timeout only protects the **processing time budget**; it does not create a new source of truth about token state.

## 4. Distinguishing Connect Timeout, Read Timeout, and Deadline

| Limit | Where does it start/apply? | What it does NOT guarantee |
| --- | --- | --- |
| **DNS resolution timeout** | Looking up the AS hostname via resolver/OS | Not every HTTP library exposes independent configuration |
| **Connect timeout** | Waiting to establish a TCP connection to AS/proxy | Does not stop the AS from holding the connection open and responding slowly |
| **TLS handshake timeout** | Waiting for TLS handshake/certificates, sometimes tied to connect/response settings | Not always covered by connect timeout depending on client |
| **Connection pool acquire timeout** | Waiting to obtain a connection from the pool | Not the same as TCP connect timeout |
| **Write timeout** | Sending request headers/body | Not the same as waiting for the AS response |
| **Read/socket timeout** | Waiting to read data/response per transport semantics | Not necessarily the maximum duration of the entire request |
| **Response timeout** | Some clients define this as waiting for a response or inactivity | Check docs/version to know its exact scope |
| **Total request deadline** | From when the operation starts until it must finish | Must be managed explicitly if the client only has connect/read |
| **Caller/API deadline** | Time limit for RS to return a response to the Client | Does not force upstream I/O to stop unless cancellation propagates |

**Example:** `connectTimeout=250 ms` and `readTimeout=800 ms` do not mean a remote call is guaranteed to finish within **1,050 ms**. DNS, pool wait, TLS, uploads, multiple reads, retries, and scheduler delays can make total duration higher.

To engineer **p99 API latency**, define an **overall budget** and allocate slices to each leg. When using a blocking client that only has socket timeouts, verify how **I/O is canceled** and threads reclaimed when the total deadline expires.

## 5. Read Timeout Is Not an Absolute Maximum Response Time

Suppose the AS sends the response piece by piece:

```text
Read timeout = 800 ms
AS gửi 1 mẩu byte mỗi 700 ms
Tổng response hoàn tất sau 12 giây
```

If the HTTP client applies read timeout as an **inactivity gap per read**, it might **not time out**, even though the user waited very long. Likewise, an HTTP `200` response trickling a large volume of data slowly can consume memory and time if the client does not bound it.

Therefore, for introspection:

1. Set **connect timeout** and **read/response timeout** matching the client's exact semantics.
2. Add a **total deadline** at the request/operation layer when SLOs require it.
3. Bound **response size**, redirect counts if any, HTTP connection pools, and concurrent requests.
4. Never automatically follow redirects to an **introspection URL outside the trusted AS allowlist**.
5. Verify proxy/gateway timeouts do not **nullify** application policy.
6. Test **slow first byte, slow trickle, and partial responses**, not just a server that "sleeps 2 seconds then returns 200".

**Never try to fix issues by setting read timeout to 0 without understanding the framework.** In many Java HTTP APIs, `0` means **wait indefinitely**; use a finite value per the implementation docs.

## 6. How Does Read Timeout Differ from Token Expiration?

Two quantities have similar "timeout/expiration" names yet mean completely different things:

| Term | What does it measure? | Example |
| --- | --- | --- |
| **Read timeout** | Maximum time RS waits for AS data per the HTTP client | 800 ms |
| **Token `exp`** | Unix timestamp when the token expires | `1893456000` |
| **`expires_in`** | Access token lifetime in the token issuance response | 600 seconds |
| **Introspection cache TTL** | How long the RS keeps a snapshot of the verification result | 2 seconds |
| **Revocation propagation SLO** | Maximum designed delay to stop accepting a revoked token | 5 seconds |
| **Session idle timeout** | Idle time of a separate session, if any | 30 minutes |
| **Circuit-breaker open duration** | Duration to pause calling AS after errors exceed threshold | 10 seconds |

**Read timeout expiration does not cause the access token itself to expire**. Conversely, **a passed token `exp` does not mean the HTTP client must wait until read timeout** if the AS can immediately return `active:false`.

In particular, **`active:false` from the AS is a state verdict**, whereas **a read timeout is a situation where the RS lacks a trustworthy result**. Error classifications differ, even though both **prevent the request from being authorized**.

## 7. Spring Security Flow: Where Does Read Timeout Arise?

In a **Spring Security Servlet Resource Server** using opaque tokens, the typical flow is:

```text
Client request
  -> DelegatingFilterProxy / FilterChainProxy
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> BearerTokenResolver
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> HTTP client POST /introspect  [CONNECT/READ TIMEOUT]
  -> AS trả RFC 7662 response
  -> Principal + GrantedAuthorities
  -> SecurityContext
  -> Request/method/business authorization
```

If a timeout occurs in the HTTP client, it happens **before the RS has fresh trustworthy metadata** to build a principal, unless there is a **still-valid cache entry** or an approved independent check mechanism. **`BearerTokenResolver`** only extracts the token string from the request; it cannot resolve read timeouts itself.

```mermaid
flowchart TD
    F[Bearer authentication filter] --> I[OpaqueTokenIntrospector]
    I --> C{Cache dương còn hiệu lực?}
    C -- Có --> V[Trusted metadata snapshot]
    C -- Không --> H[HTTP call tới AS]
    H --> Q{Có response hợp lệ trước deadline?}
    Q -- Có --> A[Validate active/issuer/aud/exp/scope]
    Q -- Không --> D[Verification unavailable: fail closed]
    A -->|Valid| V
    A -->|Inactive hoặc sai policy| X[Reject token]
    V --> Z[Authorization theo scope/object]
```

**Note on class/API names:** the main part of this lesson uses **Spring Boot 3.x / Spring Security 6.x Servlet MVC** following common configurations. When changing versions, check the constructor APIs and HTTP client configuration of your corresponding `OpaqueTokenIntrospector`; **never assume default timeouts are identical across all versions**.

## 8. RFC 7662: A Read Timeout Must Not Become a Fake `active:false`

When replying normally to introspection, an AS may send:

```json
{
  "active": false
}
```

Per **RFC 7662**, `active` is a **required** field in a successful introspection response; `scope`, `iss`, `aud`, `exp`, `sub`, and other fields are **optional per the RFC** but may be **mandatory per the AS–RS contract**.

Classify based on observed facts:

| Signal | Is there evidence of token state? | Decision |
| --- | --- | --- |
| HTTP 200 + `active:true`, metadata passes policy | Yes, at the AS response time/source | Continue to scope/audience/authorization |
| HTTP 200 + `active:false` | Yes, AS considers the token inactive in caller context | Do not authenticate |
| HTTP 200 + missing `active` / invalid JSON schema | No valid contract response | Reject and report contract failure |
| Read timeout | No fresh verification result | Do not authenticate; classify as availability |
| DNS/TLS error | Cannot trust AS result | Do not authenticate |
| HTTP 5xx | AS encountered an error | Do not authenticate from that response |
| HTTP 401/403 from introspection endpoint | RS caller credential/authorization rejected | Do not attribute to user token being inactive |

**Never do this**:

```text
onReadTimeout:
    active = true    # nguy hiểm, fail open
    principal = previousUser
    allow = true
```

An `active:false` cache can have separate semantics and a very short TTL; **never use negative caching** to turn every AS error into "the user was revoked".

## 9. Which Fields Must the RS Still Check Even When the AS Replies on Time?

Even when **there is no timeout** and the AS returns `active:true`:

| Field/policy | What the RS must verify |
| --- | --- |
| `iss` | Issuer is in the trusted configuration/allowlist |
| `aud` | Access token was issued for this Resource Server |
| `scope` | `orders.read` was actually granted by the AS |
| `exp` | Not yet expired per contract; cache does not exceed expiry |
| `nbf` if applicable | Not used before valid-from time |
| `sub` or `client_id` | Subject/Client identity matches user/service type |
| `token_type`/grant policy if applicable | RS does not accept refresh tokens as access tokens |
| `cnf` if sender-constrained | DPoP/mTLS proof/certificate verified at request layer |
| Ownership/tenant | Principal is authorized for **order 42**, not just holding the scope |

Adding a read timeout **does not permit skipping any verification step** to shave off latency. Nor should **`getName()` of an old principal** be used as evidence of fresh token state when the AS has not returned metadata.

**Avoid "timeout then decode token"**: opaque tokens need not be JWTs; attempting Base64 decoding or skipping signature verification is **the wrong trust model**.

## 10. Basic Spring Boot Configuration Before Customizing Timeouts

With **Spring Boot 3.x, Spring Security 6.x, Servlet application**:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

These properties describe **the AS endpoint and the RS's credentials for introspecting tokens**, not **a mobile Client's client secret** or a user access token.

**Do not assume that placing an arbitrary `read-timeout` property under `spring.security.oauth2.resourceserver.opaquetoken` will be understood automatically by Spring Boot.** Custom properties must be **defined, bound, and wired into the HTTP client actually used by the introspector**.

An `application.yml` configuration that only swaps env vars does not alter **socket read timeout** unless the HTTP client bean reads that property.

## 11. Which HTTP Client Uses the Timeout: Do Not Configure the Wrong RestTemplate

In some Spring Security Servlet versions, `NimbusOpaqueTokenIntrospector` supports passing **`RestOperations`** to customize HTTP calls. An example using **`RestTemplate` + `SimpleClientHttpRequestFactory`**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.http.client.support.BasicAuthenticationInterceptor;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration
class IntrospectionHttpTimeoutConfiguration {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String introspectionUri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
    requestFactory.setConnectTimeout(250); // ms - ví dụ, không phải chuẩn chung.
    requestFactory.setReadTimeout(800);    // ms - ví dụ.

    RestTemplate introspectionRestTemplate =
        new RestTemplate(requestFactory);
    introspectionRestTemplate.getInterceptors().add(
        new BasicAuthenticationInterceptor(clientId, clientSecret));

    // Dùng constructor nhận RestOperations nếu version Spring hỗ trợ.
    return new NimbusOpaqueTokenIntrospector(
        introspectionUri, introspectionRestTemplate);
  }
}
```

**Values 250 ms and 800 ms are illustrative only**; they must be based on real network/AS/SLO measurements. `SimpleClientHttpRequestFactory` is suited to demonstrating connect/read timeouts, **not the optimal connection pooling/bulkhead choice for every production workload**.

**Notes when copying code:**

1. Check the **actual constructor/API of the Spring Security version** in use; some versions provide a **builder/`SpringOpaqueTokenIntrospector`** instead.
2. Send HTTP Basic credentials to a **trusted introspection URI over TLS**. With special characters in Client ID/secret, **check the AS `client_secret_basic` profile and RFC 6749 form-encoding**.
3. A **general `RestTemplate` bean** is not enough: it must be the **exact instance passed into the introspector** called by the filter chain.
4. Measure and verify **socket read semantics, DNS, TLS, connection pooling, response size, and total deadline** separately.
5. Never write Basic credentials or form parameter `token=...` into HTTP client debug logs.
6. When a custom bean replaces Spring Boot auto-configuration, **actively configure any properties that get bypassed**.

**How to verify:** Send a test request with a real Bearer token to the Spring filter chain and stub a slow AS. If the timeout only occurs on a different `RestTemplate` unused by the introspector, that configuration **has no effect**.

## 12. Registering the Introspector in the Right SecurityFilterChain

If an application uses multiple chains, the explicit way is to **inject the same bean** into the chain needing protection:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApiSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector opaqueTokenIntrospector) throws Exception {

  return http
      .securityMatcher("/api/**")
      .csrf(AbstractHttpConfigurer::disable)
      .sessionManagement(session ->
          session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
      .authorizeHttpRequests(auth -> auth
          .requestMatchers(HttpMethod.GET, "/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(opaqueTokenIntrospector)))
      .build();
}
```

This example is only for a **stateless Bearer-header API**. If the app uses browser cookies/sessions, do not automatically disable CSRF. `securityMatcher("/api/**")` only matches that path group; other routes need a protected fallback.

**Do not confuse things**: configuring `RestTemplate` timeouts only governs the AS network call; it **does not change the `SCOPE_orders.read` condition** and does not automatically enforce audience/issuer/object rights. When mandatory metadata checks are needed, add a **policy decorator** around the introspector or an equivalent validator.

In environments with two `OpaqueTokenIntrospector` beans, use explicit names/`@Qualifier` to prevent chain A from accidentally using AS B's introspector with different timeouts/credentials.

## 13. Configuring Timeouts via Explicitly Versioned Application Properties

It is usually best to separate **application-owned timeouts** from built-in Spring Security properties:

```yaml
app:
  security:
    introspection:
      connect-timeout-ms: 250
      read-timeout-ms: 800
      total-budget-ms: 1100
      max-in-flight: 80

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

The `app.security.introspection.*` group consists of **application-defined custom properties**, **not knobs Spring Boot automatically applies to the introspector**. You must bind and apply them when building the HTTP client/bulkhead/deadline.

Example record with validation:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.security.introspection")
public record IntrospectionTimeoutSettings(
    @Min(1) @Max(30_000) int connectTimeoutMs,
    @Min(1) @Max(30_000) int readTimeoutMs,
    @Min(1) @Max(60_000) int totalBudgetMs,
    @Min(1) int maxInFlight) {
}
```

For Spring to create this properties bean, enable **`@ConfigurationPropertiesScan`** or **`@EnableConfigurationProperties`**, include the appropriate Bean Validation dependency, and match the Boot version's bootstrap configuration.

Once bound, the code constructing the introspector **must read `settings.readTimeoutMs()` and call the real setter on the real request factory/HTTP client**. Do not create an `IntrospectionTimeoutSettings` record and assume runtime timeouts changed on their own.

### Guardrails during review

- Reject `0` or negative values if the implementation treats them as "infinite/disabled".
- Check `totalBudgetMs` is large enough for normal networks yet **no larger than the caller/API deadline**.
- Distinguish milliseconds from seconds; never type 5,000 into a seconds field thinking it is 5 seconds.
- Verify each environment/region has tailored settings; **never copy local dev thresholds into prod**.
- Write integration tests that measure **real timeouts**, not merely property binding.

## 14. Reactive WebFlux: Response Timeout and Total Timeout Differ

In **Spring WebFlux**, the corresponding introspection component is **`ReactiveOpaqueTokenIntrospector`**. When using Reactor Netty as the HTTP client, network timeouts can be defined via Netty's own API:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 250)
    .responseTimeout(Duration.ofMillis(800));

WebClient introspectionWebClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(nettyClient))
    .build();
```

This is a **transport configuration snippet**, **not yet** a complete `ReactiveOpaqueTokenIntrospector`. To apply it to a Resource Server, pass that `WebClient`/reactive HTTP client into the **introspector implementation/builder supported by your Spring Security version**, or an adapter with a tested contract. Creating a `WebClient` bean does not mean the default introspector automatically uses it.

**Reactor Netty's `responseTimeout` should not be unconditionally equated with the total deadline of a `Mono`**. To enforce a budget over the full reactive operation, apply a **`timeout(Duration)` operator** at the appropriate operation boundary:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

// Minh họa cho một publisher đại diện TOÀN BỘ remote call.
Mono<String> responseBody = introspectionWebClient.post()
    .uri("https://auth.example.test/oauth2/introspect")
    // Trong ứng dụng thật: gửi form token, xác thực RS caller
    // và parse/validate RFC 7662 bằng introspector đáng tin.
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofMillis(1100));
```

**Never copy the POST snippet above as a production token introspector**: it intentionally **omits sending the token form/credentials, omits validating `active`, and omits status handling**; it only illustrates attaching a deadline to a `Mono`. In implementation, use a **trusted reactive introspector + HTTP client and operation-wide timeouts**; verify whether cancellation actually releases connections.

Reactive is not immune to queue exhaustion. If HTTP calls are slow, thousands of pending subscribers still consume memory, connection pools, and AS resources. **Bulkheads/backpressure/concurrency limits** are still necessary.

## 15. Allocating Time Budgets from the API SLO

Read timeout should never be picked by gut feel. Start from the **end-to-end API SLO** and measured dependency latencies.

Hypothetical design target example (for practice):

| Stage | Example budget | Notes |
| --- | ---: | --- |
| Gateway/network before RS | 100 ms | Latency varies by region |
| Introspection & authentication | 1,100 ms | Includes pool wait, connect, TLS, read/response, and policy |
| Business authorization + database | 500 ms | Does not consume the AS's budget |
| Serialization/response | 100 ms | Varies by payload |
| Buffer for scheduler/jitter | 200 ms | Not "free" time |
| **Total** | **2,000 ms** | Example budget, not an RFC-mandated SLO |

Within a 1,100 ms introspection budget, a design might set **connect timeout 250 ms**, **read timeout 700–800 ms**, and **total remote call deadline below 1,100 ms**. However, thresholds **do not sum into a strict upper bound** when a client can wait on pool/DNS/TLS/multiple reads.

### Conceptual formula

```text
API_deadline
  >= gateway_budget
   + authentication_budget
   + authorization_and_business_budget
   + response_budget
   + safety_margin

authentication_budget
  >= pool_acquire
   + DNS/connect/TLS
   + request_write
   + AS_processing_and_response
   + bounded_retry_overhead_if_any
```

If an upstream gateway times out after 1 second while the RS gives introspection a 30-second read timeout, the Client has already given up while the RS keeps holding threads/networks, causing **wasted resources** and higher cascade risk.

**Never pick timeouts using p50 latency alone**: measure p95/p99, per-region failures, TLS handshakes, token-cache misses, and AS behavior under load. The goal is balancing **latency, false timeouts, throughput, and security**, not forcing the shortest possible timeout.

## 16. Reading Metrics Before Setting Read Timeout

A baseline should measure:

- **Introspection latency** p50, p95, p99, and histogram; separate **cache misses** from cache hits.
- **TCP connect/TLS handshake duration** across regions.
- **Time to first byte (TTFB)** and **response body duration**.
- **HTTP status distribution** 200/401/403/429/5xx, separate from timeouts.
- **AS queue/CPU/database delay** and token state lookup latency.
- **RS thread pool and connection pool occupancy**, plus pending queue length.
- **Token issuance vs. introspection timing**, especially immediately after issuance.
- **Replica consistency/revocation visibility** when the AS is partitioned.
- **Peak-hour load** and abnormal traffic from token guessing.

If normal introspection p99 is 700 ms, setting read timeout to 200 ms may cause the system to **reject many valid requests**. Conversely, setting 60 seconds to "never time out" makes the system **fail to isolate faults**.

### There is no single "right value" for every system

Timeouts depend on **network distance, deployment region, AS SLA, HTTP client, thread model, and API sensitivity**. Never turn the `800 ms` example into a universal OAuth/Spring rule. **Benchmark your real environment** and apply change management.

## 17. DNS, TLS, Proxies, and Pool Wait: Delays Outside Read Timeout

Common situations:

| Stage | Symptom | Control |
| --- | --- | --- |
| **DNS** | Slow or failing AS hostname lookup | Resolver/caching policy, metrics, total deadline |
| **TCP connect** | SYN retries, unable to open socket | Connect timeout and network diagnostics |
| **TLS handshake** | Slow certificate chain, OCSP/network, or mutual TLS | TLS timeout/trust config, never disable verification |
| **Proxy connect/tunnel** | Gateway waiting on upstream or CONNECT | Proxy-specific timeout, trusted proxy policy |
| **Connection acquire** | Pool out of connections, requests queued | Pool acquire timeout, max connections, bulkhead |
| **Request write** | Socket backpressure, proxy slow accepting body | Write/operation deadline |
| **Response first byte** | AS queuing, slow DB token lookup | Read/response timeout |
| **Slow body/trickle** | AS/proxy sending small chunks | Total deadline + max response size |
| **Cancellation** | Client gave up yet I/O keeps running | Propagated cancellation/test driver behavior |

Therefore, **setting only read timeout without bounding pool acquire** can still make requests wait a very long time before even starting to read a response.

**TLS is a security requirement** for RS→AS. If a certificate is invalid, never fix it using `trustAll`, disabling the hostname verifier, or falling back to HTTP. Introspection requests carry **raw access tokens and RS credentials**; sending them to a spoofed endpoint is worse than a timeout.

## 18. Connection Pooling and Keep-Alive in the Introspection Flow

If HTTP requests to the RS require introspection, the pool must handle **cache miss** traffic without pushing excessive requests into the AS during an attack:

```text
1000 request/s tới orders-api
cache miss ratio = 0.30
=> khoảng 300 introspection requests/s

Nếu thời gian chờ trung bình tăng từ 50 ms lên 800 ms:
  số call đồng thời tăng đáng kể theo Little's Law
  (L = arrival_rate * average_service_time).
```

At 300 calls/s, a 50 ms mean latency corresponds to nearly **15 in-flight calls**; an 800 ms mean latency corresponds to nearly **240 in-flight calls**, assuming steady load and no extra queuing. This is only an **illustrative calculation**, not a benchmark or p99 forecast.

Controls to consider:

1. **Per-AS/issuer connection pool**, never unbounded.
2. **Max idle/lifetime/keep-alive** aligned with the AS and load balancers.
3. **Pool acquisition timeout** shorter than the overall caller deadline.
4. **Max in-flight introspections** and bounded queue length.
5. **Metrics** for acquired/idle/pending/connection timeouts.
6. **Rate limits** against token guessing and cache-miss floods.
7. **Separate pools** for critical AS calls instead of sharing with business HTTP calls prone to contention.

A common misconfiguration: creating a new `RestTemplate` on **every incoming HTTP request**, causing constant TLS handshakes, preventing connection reuse, and bypassing shared limits. Configure a **long-lived client/introspector** tied to application lifecycle, while secret rotation needs a policy-driven rebuild/reload mechanism.

## 19. Retrying After a Read Timeout: Should You?

Retries can help with **brief packet loss** or a temporarily slow AS replica, yet a read timeout does not guarantee retrying is safe or useful:

- The AS may have **already received and processed** the first introspection request.
- Repeated introspection POSTs can generate **audit/rate-counter load**, even though it is typically a lookup/read operation.
- Two introspection calls can observe **different token states** if revocation happens in between.
- Retries increase **latency** and consume additional threads/connections.
- If many RS instances retry together when the AS is slow, they easily cause a **retry storm** worsening the outage.

Recommended rules:

| Situation | Typical retry policy |
| --- | --- |
| `active:false` | **Never retry** hoping the token "comes back to life" |
| Token has wrong issuer/audience/exp | **Never retry**; that is a policy rejection |
| Missing/invalid Bearer header | **Never retry** AS |
| HTTP 400 due to malformed introspection request | Fix request/contract, do not retry |
| HTTP 401/403 due to RS caller credentials | Fix secret/IAM, do not auto-retry |
| Brief AS timeout/connection reset | May retry **very few times** if deadline remains and AS policy permits |
| HTTP 429 `Retry-After` | Respect rate limits and budget, never flood |
| Transient AS 5xx | Bounded retry/backoff/jitter if helpful and deadline remains |
| TLS trust error | **Never retry over HTTP or to an untrusted endpoint** |

**There is no RFC requirement that a Resource Server retry introspection after a timeout.** For latency-sensitive APIs, **zero retries** is often a better choice than a retry that blows the deadline.

## 20. Calculating Total Budget When Retrying

Suppose a request has an 1,100 ms authentication budget and an 800 ms read timeout:

```text
Attempt 1:
  pool + connect/TLS + read wait
  kết thúc timeout gần 900 ms

Retry delay:
  jitter 100 ms

Attempt 2:
  còn 100 ms trước khi hết authentication budget
  => không đủ thời gian cho một attempt có ích.
```

**Starting a retry unconditionally** can push the endpoint past the API deadline and return an error late. Retry decisions should check **remaining deadline**:

```text
remaining = authentication_deadline - now_monotonic

if remaining <= minimum_budget_for_useful_attempt:
    fail_closed_without_retry
else:
    retry_once_if_transient_and_authorized_by_policy
```

Using a **monotonic clock** for durations prevents NTP wall-clock adjustments from causing remaining deadline calculations to jump erratically. Conversely, comparing token `exp` must use a **synchronized wall clock**.

A policy might allow **at most 1 retry** with specific jitter and remaining threshold; values must come from measurements. **Retries are not an authorization fallback** and **must not return stale cached responses when the AS timed out if the cache has expired**.

## 21. Circuit Breaker: Cutting Call Floods Without Cutting Security Checks

A circuit breaker marks the AS dependency unhealthy after a series of errors/slow calls and **temporarily stops sending further introspection requests**. Goals:

- Reduce in-flight load and retry storms.
- Allow RS threads/connections to recover.
- Fail fast while keeping the API available for **requests not needing the AS** or **unexpired cached validations**.
- When half-open, allow a **bounded number of probes** to verify AS recovery.

```mermaid
flowchart TD
    A[Incoming protected request] --> C{Cache validation còn tin cậy?}
    C -- Có --> Z[Authorization per request]
    C -- Không --> B{Circuit breaker state?}
    B -- Closed --> I[Call AS introspection with timeouts]
    B -- Open --> F[Verification unavailable - deny]
    B -- Half-open --> P[Controlled probe / limited calls]
    I --> V{Response hợp đồng?}
    V -- Có --> Z
    V -- Không --> F
    P --> V
```

**Distinguish circuit breaker metrics carefully:** an `active:false` token is a **valid business/protocol result** from the AS and **should not count as an AS outage**. Wrong issuer/audience is an RS policy rejection, not a TCP/network failure. Circuit breaker thresholds should reflect **transport/AS availability** and slow-call rates, not just `401`s caused by user tokens.

**The Open state must fail closed**, never meaning "skip token verification". For still-valid caches, the application may choose to use them per defined TTL/revocation policies; **never extend TTL while the breaker is open**.

## 22. Bulkhead: Protecting Worker Threads and Connection Pools

In Spring MVC Servlet, a request waiting on remote introspection via a blocking HTTP client can tie up a **request worker thread**. If the AS stalls, hundreds/thousands of requests can hang together:

```mermaid
flowchart TD
    U[Incoming requests] --> Q[Admission/Rate limits]
    Q --> S{Introspection bulkhead còn capacity?}
    S -- Có --> C[Bounded HTTP call to AS]
    C --> R[Principal hoặc fail-closed]
    S -- Không --> D[Reject quickly: dependency unavailable]
    D --> M[Retry-After/error contract nếu phù hợp]
```

Techniques:

- **Concurrency semaphore** capping concurrent executions of introspection.
- **Bounded queue** instead of an unbounded queue.
- **Separate pool** for the AS from other HTTP clients.
- **Timeout waiting for a slot** must fit within the total deadline.
- **Early rate limiting** against token guessing and abusive Clients.
- **Backpressure** in Reactive pipelines; never spawn unbounded `flatMap` calls.
- **Note on cache hits:** requests satisfied by an unexpired validation cache need not consume a remote-call bulkhead slot, yet still must check business authorization.

When the bulkhead is full, the outcome **is not an inactive token**: the RS **has no fresh verification evidence**. The response may be `503` (upstream verification unavailable) or an error code matching the contract/rate limit; **never fabricate a principal just to avoid an error**.

## 23. Caching Introspection: Read Timeouts and Cache Hits

Caching is one way to reduce how often the RS has to wait on the AS:

```text
Request A + token T1:
    cache miss -> introspect -> active:true
    RS lưu snapshot hợp lệ TTL 2s

Request B + cùng T1 trong TTL:
    cache hit -> dùng snapshot đã xác minh
    vẫn kiểm request-specific scope/object/binding

Request C sau TTL:
    cache expired -> gọi AS mới
    AS timeout -> FAIL CLOSED, không tái dùng snapshot cũ
```

Cache design:

| Requirement | Reason |
| --- | --- |
| Key by **token + trust context** | One `sub` can have multiple tokens with different scopes/issuers/audiences |
| Internal HMAC fingerprint/key | Avoid exposing raw tokens in cache keys/logs |
| Finite positive TTL | Bound staleness when a token is revoked |
| Cap TTL by `exp` | Prevent tokens from outliving their contractual lifetime |
| Cap TTL by revocation budget | Avoid accepting revoked tokens past the approved window |
| Isolate RS/issuer/tenant/caller policy | Prevent reusing metadata disclosed under a different trust context |
| Cache minimal metadata | Minimize privacy/PII exposure |
| Never cache timeouts as active/inactive | Timeouts reveal nothing about token state |
| Per-request sender binding | A request-specific proof/cert cannot be cached under a generic token entry |

**An unexpired positive cache** may let the RS keep serving under an approved policy during an AS outage. However, **you must explicitly define stale-state tolerance upfront**: if an endpoint requires **near-instant revocation**, even a 2-second cache may be disallowed.

**Never use "stale-if-error" to extend permissions** past TTL. HTTP caching semantics for public content do not automatically apply to **security decisions**.

## 24. How Does Read Timeout Affect Revocation Freshness?

The AS may have already revoked token `T1`, while the RS has not yet received fresh metadata:

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Client
    participant A as AS token state
    participant R as Spring RS
    participant K as Positive cache
    O->>A: Revoke T1
    A->>A: Commit revoked state
    R->>K: Lookup T1
    alt Cache hit còn hạn
        K-->>R: active:true snapshot cũ
        Note over R: Có thể stale trong TTL đã chấp thuận
    else Cache miss
        R->>A: Introspect T1
        alt AS kịp phản hồi
            A-->>R: active:false
            R-->>O: Từ chối
        else Read timeout
            A--xR: No timely response
            R-->>O: Không xác minh được, từ chối
        end
    end
```

**Read timeouts do not by themselves slow revocation if the RS fails closed without a response.** However, **positive cache TTLs**, replication lag, or uncontrolled retries/fallbacks can cause the RS to keep accepting a revoked token.

To evaluate properly:

1. Measure **AS commits revoked state → AS replica returns inactive**.
2. Measure **AS commit → all RS instances stop accepting**.
3. Analyze TTL/cache invalidation/event delivery.
4. Measure requests rejected due to timeouts vs. served from positive cache.
5. Never "improve availability" by **extending TTL** when the AS is slow without assessing the security SLO.
6. Check clock skew when using `exp`/`nbf`; read timeout is not clock skew.

**An access token string remains unchanged after revocation**; `BearerTokenResolver` still extracts T1 as before. Deciding whether the token is permitted is the responsibility of AS/introspection and RS policy.

## 25. Negative Caching and Read Timeout: Do Not Mix the Two Concepts

**Positive caching:** The AS returned a valid response confirming the token is active and metadata meets policy. The RS may hold a snapshot within TTL.

**Negative caching:** The RS temporarily caches a verification result that a **token is inactive** or **fails policy** to avoid repeated queries; design carefully because it can cause **false rejections** when a token was just issued, data replication has not converged, or AS context changes.

**Read timeout:** Not a negative token result. It only indicates **no sufficient response was received for verification**.

```text
HTTP 200 {"active": false}
  -> Có thông tin "token inactive" từ AS.
  -> Có thể cân nhắc negative caching TTL rất ngắn.

HTTP timeout / DNS failure / AS 503
  -> Không có kết quả "active" hay "inactive".
  -> Không tạo negative token state trong cache.
  -> Theo dõi dependency failure/circuit breaker riêng.
```

A common mistake: caching `active:false` on **every timeout** with a 5-minute TTL. Once the AS recovers, users with valid tokens stay locked out because the RS trusts a **state never confirmed by the AS**. Conversely, caching `active:true` on timeout is even worse because it creates an **authorization bypass**.

To mitigate introspection storms from randomly guessed token strings, use **rate limiting, HMAC fingerprints, token format/length limits at the edge, and very short negative caching** per your threat model. Never allow unverified tokens just to save a remote call.

## 26. Client-Facing HTTP Response: 401, 403, or 503?

A read timeout when AS introspection fails to respond is a **verification availability error**, distinct from an **invalid user credential** and **missing permissions**.

| Situation | Evidence available | RS action | Usually appropriate HTTP |
| --- | --- | --- | --- |
| Missing Bearer token on protected route | No credential | Authentication not satisfied | **401** Bearer challenge |
| AS returns `active:false` | Token inactive in caller context | Do not authenticate | **401 `invalid_token`** when appropriate |
| Token active, missing `orders.read` | Authentication valid, authorization failed | Deny permission | **403 `insufficient_scope`** when appropriate |
| Token has right scope, wrong order owner | Object authorization denies | Return no data | **403** or **404** per contract |
| Introspection read timeout | Unable to verify | **Fail closed** | **503** when error classification/handler configured |
| Introspection AS HTTP 5xx | Dependency failure | **Fail closed** | **503/502** depending on gateway/contract |
| AS rejects **RS caller credential** | RS not permitted to introspect | Do not treat user token as invalid | **5xx or service failure** by design |
| RS bulkhead/circuit breaker open | Verification infra temporarily unavailable | Do not issue principal | **503** or defined operational code |

Example availability error response per a **self-defined contract**, not a Spring default requirement:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://docs.example.test/problems/token-verification-unavailable",
  "title": "Authentication service temporarily unavailable",
  "status": 503,
  "requestId": "req-77a2"
}
```

**`Retry-After: 2` is illustrative only**, appropriate when the server has grounds to suggest a wait window. Omit it when unable to estimate or when it would cause Clients to retry simultaneously. The response **must never expose raw tokens, Client secrets, unnecessary internal hostnames, or full AS error bodies**.

### Spring defaults do not guarantee status 503

Exceptions thrown by `OpaqueTokenIntrospector`, the HTTP client, or `AuthenticationManager` may be wrapped/translated differently across Spring Security versions. A **single `AuthenticationEntryPoint`** may not recognize the cause after the exception has been converted.

To distinguish read timeouts from invalid tokens, design **typed failures at the proper layer**, error mapping/filter handling, and **real HTTP integration tests**. Do not assume `catch(SocketTimeoutException)` in a Controller solves it, because the controller may **never be invoked**.

## 27. Client-Side Handling: No Infinite Refreshing When RS Times Out

Clients often follow the rule "HTTP 401 → try refreshing the access token". But if AS introspection fails and the RS **mistakenly maps timeout to 401 `invalid_token`**, the Client may:

- Use the refresh token to request a new access token even though the old token is still active.
- Refresh from multiple tabs/devices at once, causing a **refresh token rotation race**.
- Increase load on an already slow AS, prolonging the outage.
- Wrongly log the user out or wipe sessions unnecessarily.
- Expose refresh tokens through improper retry/debug flows.

Upon a defined **503 verification unavailable**, the Client can **retry with backoff/jitter within a total deadline, cap retry count, and display a temporary error**, without assuming the token was revoked.

**Never let the Client retry forever**, whether on 503 or 401. Enforce a retry budget, single-flight refresh where appropriate, and resource limits.

Refresh tokens belong to the **Client↔AS token endpoint**; **never send a refresh token to the RS** to "swap access tokens on introspection timeout". The RS has no business executing a refresh grant on the Client's behalf.

## 28. Wrong AS Caller Secret and Read Timeout Can Share Error Symptoms

Read timeouts usually stem from **network/AS latency**, yet in an incident chain:

1. RS deploys a new secret to call `/introspect`.
2. AS has not activated secret v2 or rejects the RS caller.
3. Client/HTTP library retries without limits because it treats AS 401/403 as transient.
4. RS pools and threads saturate; from the API perspective, the final symptom is a **timeout**.

Simply raising `readTimeout` from 800 ms to 30 seconds **does not fix** the incident; it can turn into thread exhaustion.

Classify clearly:

| Error on AS call | Investigation source |
| --- | --- |
| HTTP 401/403 from `/introspect` | Introspection credential/version, AS caller IAM, Client registration |
| HTTP 429 | AS rate limit, request burst, retry storm |
| HTTP 5xx | AS service/backend, deploy, database |
| TLS handshake/certificate | Trust store, hostname, mTLS certificate rotation |
| Connection refused/connect timeout | AS listener, LB, routing, network policy |
| Read timeout | AS queue/processing, response path, proxy, TCP |
| Malformed response | AS deployment/schema/serialization, intermediary |
| `active:false` | Token/grant state and caller disclosure policy |

**Never log secrets to "compare character by character".** Use secret version references, deployment audits, AS caller authentication outcomes, and config checks without printing secret values.

Rotating the **RS introspection client secret** **does not by default revoke already-issued access/refresh tokens**; those are separate lifecycles. If AS token state is compromised, handle it as a broader-scope incident.

## 29. Comparing Opaque Tokens with JWTs When the AS Is Slow

An architectural choice is **opaque introspection** vs. **locally self-verified JWT**:

| Criterion | Opaque access token | JWT access token |
| --- | --- | --- |
| Primary verification step | RS queries AS/introspection (on cache miss) | RS checks signature and claims via trusted keys |
| Read timeout at `/introspect` | Directly impacts verification availability on cache miss | No introspection needed if unused |
| AS offline | RS may be unable to verify fresh tokens | Can verify locally if trust/keys are available |
| Revocation before `exp` | AS returns inactive within cache/replication lag | Requires separate state/denylist/introspection for early revocation |
| Scope/audience | Based on AS-disclosed metadata + RS policy | Based on verified claims + RS validators |
| PII in raw token | Opaque reference does not expose directly | JWS payload is usually readable even when signed |
| Key refresh | Usually no JWT verification key needed for opaque | JWK/JWKS retrieval/caching has its own availability |
| DPoP/mTLS | Binding metadata + proof verifier | Verified `cnf` claims + proof verifier |

**Never switch opaque to "guess JWT" as a fallback on introspection timeout**. Which token type is used must follow the **issuer/resource trust contract**, not transient network conditions.

If choosing an architectural shift to JWT to reduce remote dependencies, you must re-evaluate **revocation guarantees, key rotation, audience validation, token privacy, and sender constraints**; that is a **security product decision**, not a timeout tweak.

## 30. DPoP and mTLS: Timeouts Do Not Allow Dropping Sender Proofs

An opaque access token may be **sender-constrained**:

- **DPoP (RFC 9449):** access token is bound to a public key, request carries a DPoP proof JWT, RS checks `ath`, `htm`, `htu`, `iat`, `jti`, signature, nonce, and replay detection per profile.
- **mTLS certificate-bound token (RFC 8705):** token is bound to certificate thumbprint `cnf["x5t#S256"]`, RS matches against the authenticated TLS client certificate.

If AS introspection hits a **read timeout**, the RS has no fresh trustworthy binding metadata and **must not fall back to "any Bearer token is allowed in"**.

Even when the positive introspection cache is still valid, **sender-proof verification is usually request-specific**. Do not use "the previous request had a valid DPoP proof" as an excuse to accept the current request without a proof.

```text
Cached token state:
  active=true, aud=orders-api, cnf.jkt=key-thumbprint-K

Incoming request:
  DPoP proof signature invalid

Decision:
  DENY  # Cache token state không thay request-specific proof.
```

An `OpaqueTokenIntrospector` receiving only the raw token string typically lacks the **HTTP method, URL, proof, or peer cert** needed for complete DPoP/mTLS verification. Place the sender-verifier at the **request/TLS authentication layer**, not as a timeout fallback inside the introspector.

## 31. Multi-Region AS: Can You Switch Endpoints on Timeout?

Suppose an RS in region A calls:

```text
https://auth-a.example.test/oauth2/introspect
```

and wants to fall back to region B on read timeout. This is **only safe** when:

1. B is an **endpoint in the same trust domain or an explicitly authorized domain**, with verified TLS/certificates.
2. RS credentials are authorized to introspect at B per the AS contract.
3. Token/grant state at B **synchronizes fast enough**, especially **revocation visibility**.
4. `iss`, audience, and caller disclosure policies are consistent; B must not disclose broader metadata due to misconfiguration.
5. Request routing never derives URLs from **raw tokens/Client headers**.
6. Bounded retries/failover fit within the **total deadline**.
7. Failover is tested at times when **tokens were just issued/revoked**, not only with old tokens.

**Never send Bearer tokens and RS Basic secrets to an unapproved URL** just because region A timed out. That can cause **credential exfiltration and SSRF**. An endpoint B that replies quickly yet returns **stale `active:true` after revocation** can also be more dangerous than failing closed at A.

Load balancing/failover may be the responsibility of the **AS/platform**, not necessarily custom Spring code. Wherever placed, the RS must **uphold trust policy and revocation SLOs**.

## 32. Observability: Measuring Read Timeouts Without Leaking Credentials

Suggested internal metrics:

| Metric (illustrative name) | Purpose |
| --- | --- |
| `introspection_requests_total` | AS load by region/result class |
| `introspection_read_timeout_total` | Slow response read failures |
| `introspection_connect_timeout_total` | TCP connection failures |
| `introspection_pool_acquire_timeout_total` | Pool capacity exhaustion |
| `introspection_total_deadline_exceeded_total` | Total deadline exceeded |
| `introspection_latency_ms` p50/p95/p99 | AS call latency and distribution |
| `introspection_time_to_first_byte_ms` | Separate processing from response-body delay |
| `introspection_http_5xx_total` | AS operational failures |
| `introspection_inactive_total` | Actual inactive tokens, unmixed with outages |
| `introspection_policy_rejected_total` | Wrong issuer/audience/exp/scope per policy |
| `introspection_circuit_breaker_open_total` | Protection against cascades |
| `introspection_bulkhead_rejected_total` | Admission/concurrency limits |
| `introspection_cache_hit_ratio` | Cache effectiveness and freshness trade-off |
| `revocation_commit_to_enforced_ms` | Actual enforcement delay after revocation |

These **are not mandatory Spring/Micrometer metric names**. Use only cardinality-controlled dimensions: **AS reference, RS, region, status/error class, trusted token type, config version**.

**Never use raw tokens, `sub`, email, RS secrets, or token fingerprints as metric labels**. Fingerprints used for audit correlation must also have strict access controls/retention; do not treat them as completely anonymous data.

### Separate timing and errors by leg

If you only have a single `authentication_failed_total` metric, it is hard to tell whether failures come from:

- Clients sending revoked tokens.
- Active tokens lacking audience/scope.
- Slow AS processing/read timeouts.
- Exhausted pool acquisition capacity.
- Rejected RS Basic credentials.

During incidents, **accurate cause classification** prevents forcing users to log out/refresh repeatedly or blindly raising timeouts to infinity.

## 33. Logging and Privacy When Introspection Calls Are Slow

When read timeouts occur, developers often turn on **HTTP wire logging** to inspect requests. This can become a **severe token exposure surface**:

```text
RS -> AS request có:
  Authorization: Basic <RS-client-credential>
  body: token=<raw-bearer-access-token>

AS -> RS response nếu thành công có thể có:
  sub, client_id, scope, aud, iss, exp, cnf
  và metadata nhạy cảm khác.
```

An unsafe log:

```java
// KHÔNG DÙNG: raw bearer token và secret có thể bị công bố.
// log.error("AS timeout. token={}, introspectionConfig={}",
//     token, introspectionClientSecret);
```

A better event:

```json
{
  "event_id": "evt-7b19",
  "request_id": "req-1ac3",
  "resource_server": "orders-api",
  "authorization_server_ref": "auth-primary",
  "region": "r1",
  "stage": "introspection_read",
  "reason_code": "READ_TIMEOUT",
  "configured_read_timeout_ms": 800,
  "decision": "VERIFICATION_UNAVAILABLE"
}
```

**Values are illustrative only**. This event records no **tokens, Client secrets, raw `sub`/email, URL queries, or full introspection bodies**.

Check logs at every hop:

- Reverse proxy / API gateway on Client→RS.
- `BearerTokenAuthenticationFilter` and custom resolvers.
- RS→AS HTTP client, including Basic headers and form bodies.
- Tracing/APM auto-capturing headers/request parameters.
- Error handlers/stacktraces/heap dumps, support diagnostics.
- AS audit logs and load balancers.

If correlation by token is required, use only an **HMAC fingerprint with a dedicated telemetry key**, restricted by retention/ACLs; it remains **pseudonymous tracking data**, not fully anonymous data.

**Never turn on full HTTP traffic logging to "measure time to first response byte"**. Use **client-instrumentation timers/metrics** or trace spans stripped of sensitive data.

## 34. Anti-Patterns in Read Timeout and Remote Resilience

1. **"Read timeout is the maximum total duration of an HTTP request."** Not guaranteed; it may be per-read inactivity.
2. **"Connect timeout alone prevents introspection hangs."** No: the socket connects fine, yet the AS reads/responds slowly.
3. **"Setting read timeout to 0 is safe because there are no surprise timeouts."** Many HTTP APIs interpret 0 as wait forever.
4. **"Calling `setReadTimeout` on any `RestTemplate` changes the default introspector."** False unless the introspector uses that instance.
5. **"800 ms read timeout and 250 ms connect guarantee ≤1,050 ms total."** False due to DNS, TLS, pooling, retries, multiple reads.
6. **"Making timeouts ultra-short always makes things faster."** Causes false timeouts and errors for valid tokens if AS p99 is high.
7. **"Raising timeout to 60 seconds eliminates 503s."** Hides AS faults and exhausts servlet threads.
8. **"Every timeout means the token is revoked."** False: there is no verification result.
9. **"On timeout, let requests through since AS is probably under maintenance."** False: fail-open.
10. **"On timeout, cache `active:true` forever."** False: breaks revocation/expiry guarantees.
11. **"On timeout, cache `active:false` for 10 minutes."** False: turns infrastructure errors into unsubstantiated token state.
12. **"Retrying 5 times does not hurt the API SLO."** False: retries add wait time and amplify AS load.
13. **"Retry every HTTP 401/403 from AS introspection."** False: wrong caller credentials usually require config fixes.
14. **"Retry `active:false` until it becomes active."** False: breaks token-state semantics.
15. **"Circuit breaker open means skip authentication."** False: it cuts calls, yet protected requests must fail closed without trusted validation.
16. **"Bulkhead full means the Client is not logged in."** False: that is dependency saturation.
17. **"Read timeout stops slow-trickle responses."** Not certain; total deadline/response size limits are needed.
18. **"Gateway timeout automatically cancels waiting I/O inside RS."** Not by default across all HTTP clients/cancellation paths.
19. **"AS region B responds, so it is automatically safe as a fallback."** Not unless trust/token state are consistent.
20. **"Token `active:true` suffices to call any API."** False: issuer, audience, scope, expiry, and object rights still apply.
21. **"For DPoP/mTLS, cached token state removes the need for a fresh proof."** False: sender proof is per request.
22. **"Different read timeouts across app instances are harmless."** Can cause error inconsistency and overload.
23. **"JWT fallback by decoding raw opaque tokens will save an AS outage."** False: wrong trust model.
24. **"HTTP 503 from RS is always handled automatically by Spring on introspector timeout."** Not by default; exception mapping must be tested.
25. **"Read timeout metrics should include raw tokens as labels for debugging."** False: exposes credentials/high cardinality.
26. **"Testing an AS that sleeps 2 seconds is enough."** Misses DNS/connect/pool acquire/partial body/slow drip.
27. **"On TLS errors, disable hostname verification and increase timeout."** False: can send bearer tokens/secrets to a spoofed peer.
28. **"Every error type should return 401 to hide details."** Can trigger Client refresh storms and obscure incidents, depending on error policy.
29. **"Rotating the RS secret revokes all old access tokens."** Not by default: separate credential lifecycles.
30. **"Cache hits need no further authorization."** False: user/tenant/object rights and sender proofs are still required.
31. **"Reactive WebFlux automatically avoids queue exhaustion."** False: backpressure and limits are still needed.
32. **"Good introspection p50 is enough to pick a timeout."** False: p95/p99 and region-dependent long tails matter.

## 35. Testing Read Timeout Against a Slow Test AS

Never test by hitting a production AS or intentionally congesting a real environment. Use a **stub/test AS** on loopback or a controlled network.

One approach with **WireMock 3.x** (project-managed test dependency) to simulate a slow **first byte** from the AS:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Mẫu fixture, giả định WireMockServer đã khởi động trên port test.
stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withFixedDelay(1800) // ms: chậm hơn read timeout 800 ms.
        .withBody("""
            {
              "active": true,
              "iss": "https://auth.example.test",
              "aud": ["https://orders-api.example.test"],
              "scope": "orders.read",
              "sub": "orders-user-7c2"
            }
            """)));
```

**The snippet above is a fixture, not a standalone test**: you must start `WireMockServer`, configure `stubFor` on the right instance/server, point the introspector at the test AS URI, and include the app's controller/security chain. The JSON fixture intentionally omits `exp`; if the RS contract requires it, add a valid `exp` at test time rather than **hardcoding an already-expired timestamp**.

### Why is real HTTP testing necessary?

`@WithMockUser` or Spring Security Test's `opaqueToken()` **fabricate a mock Authentication**, bypassing **HTTP introspection**; neither **proves read timeout is enforced**.

An integration test includes:

1. MockMvc sending a real request with `Authorization: Bearer test-token`.
2. Spring Security filter chain reading the Bearer credential.
3. The real `OpaqueTokenIntrospector` making an HTTP request to the test AS.
4. WireMock/test AS responding slowly.
5. HTTP client timing out, RS **not entering the protected controller**.
6. Error response verified against the **implemented handler/contract**.
7. Test instrumentation confirming logs do not contain raw tokens/caller secrets.

**If you only call `restTemplate.getForObject(...)` directly in a unit test**, you only prove that RestTemplate's timeout works, not that Spring Resource Server actually uses it.

### A time-bounded test case

```text
Given:
  connect timeout = 250 ms
  read timeout = 800 ms
  stub AS waits 1.800 ms before first response
  no positive cache for test-token

When:
  GET /api/orders/42 with Authorization: Bearer test-token

Then:
  AS introspection call times out
  protected orderService is NOT invoked
  no Authentication with orders.read is established
  response follows operational error contract (e.g. 503 if configured)
  metric introspection_read_timeout_total increments
  logs do not contain test-token or client secret
```

**Do not assert exact timings with rigid absolute numbers on overloaded CI**. Instead, verify the timeout occurs within **a reasonable range** and measure distributions across multiple runs when evaluating performance.

## 36. Test Matrix: Timeouts, Token Results, and Security Boundaries

| ID | Test condition | Outcome to prove |
| --- | --- | --- |
| T01 | Active token, AS replies fast | Authentication built; scope/object still checked |
| T02 | Inactive token, AS replies fast | No principal created; usually 401 |
| T03 | AS sends no first byte until read timeout expires | Fail closed, availability error |
| T04 | AS sends a few bytes then stalls past inactivity timeout | Never accept incomplete response |
| T05 | AS trickles bytes for many seconds | **Total deadline** stops it if socket timeout does not |
| T06 | Delayed DNS lookup | Total deadline/OS semantics understood |
| T07 | TCP connect timeout | Not misclassified as read timeout |
| T08 | TLS handshake/certificate failure | Never disable verify to recover |
| T09 | Pool acquisition times out | No unbounded queuing |
| T10 | AS returns HTTP 429 | Rate-limit/backoff, not treated as inactive token |
| T11 | AS returns HTTP 5xx | Fail closed, breaker may record failure |
| T12 | Wrong RS introspection Basic credential | Not mapped to revoked user token |
| T13 | HTTP 200 missing `active`/malformed body | Reject as contract violation |
| T14 | Active token but wrong issuer | Rejected by RS trust validator |
| T15 | Active token but wrong audience | Reject token meant for another API |
| T16 | Active token but missing scope | Usually 403 after authentication |
| T17 | Right scope but wrong order owner | Business policy denies |
| T18 | Token just passed `exp` | Deny access; cache never exceeds expiry |
| T19 | AS revokes token, positive cache has 2 s left | Measure stale window within budget |
| T20 | Cache expired and AS read timeout | Never use unapproved stale-if-error |
| T21 | Negative cache `active:false` with short TTL | No false active, clear lifecycle |
| T22 | AS timeout, no retry budget left | Never retry past caller deadline |
| T23 | Many AS errors, breaker open | No call storm; protected requests fail closed |
| T24 | Bulkhead reaches capacity | No unbounded request queue |
| T25 | AS region failover with replica lag | Never accept token revoked in another region past SLO |
| T26 | DPoP-bound token missing proof | Reject even if introspection cache is valid |
| T27 | mTLS-bound token with wrong peer cert | Reject, never fall back to bearer-only |
| T28 | Same `sub` for User/Client across two issuers | Never mix identities/cache keys |
| T29 | Read timeout config bound but unused | Integration test catches ineffective timeout |
| T30 | Client receives 503 verification unavailable | Bounded retry, no infinite refresh |
| T31 | Read timeout config changed across rollout | All pods use consistent version/value |
| T32 | Proxy/APM debugging during incident | Never emit raw tokens/RS secrets |

**At a minimum, include negative tests T03, T05, T12, T14, T15, T20, T23, T26/T27 where applicable, and T29**; they test failure modes prone to fail-open bugs or unapplied timeout configs.

## 37. Chaos Testing: Simulating a Slow AS Across Layers

A test server with `Thread.sleep(2000)` before returning HTTP 200 only covers **pre-response delay**, insufficient to claim strong resilience. Chaos scenarios should include:

- **Delay first byte**: slow AS queue/DB; read timeout.
- **Slow-drip body**: send chunks before each read timeout; verify total deadline/response size.
- **Partial response then close**: never parse JSON missing `active` as valid.
- **Connection reset**: classify transport failure.
- **Connect blackhole**: connect timeout, not just read timeout.
- **DNS resolution failure**: verify real OS/HTTP client behavior.
- **TLS certificate mismatch**: stay fail-closed, never trust-all.
- **Connection pool saturation**: many cache misses hitting the AS.
- **AS HTTP 429**: verify retry budget, `Retry-After`, and rate limits.
- **Replica inconsistency**: freshly issued/revoked token, one region returns stale state.
- **Circuit breaker half-open**: bounded probes, no stampede.
- **Client cancellation**: Client drops request, verify whether upstream I/O cancels/releases.
- **Rolling secret rotation**: some pods still send old RS credentials and get rejected by the AS.

### Pass/fail indicators in chaos tests

```text
Security invariants:
  - Không chấp nhận token chưa xác minh.
  - Không tạo principal có quyền khi AS call fail.
  - Không chấp nhận wrong audience/expired/insufficient scope.
  - Không dùng stale cache ngoài TTL/revocation budget.
  - Không bypass DPoP/mTLS proof.

Resilience invariants:
  - In-flight calls/pool queues vẫn hữu hạn.
  - Deadline/response policy được tuân thủ.
  - Breaker giảm call storm mà không fail open.
  - Metrics phân biệt timeout với inactive.
  - Service phục hồi khi AS trở lại bình thường.
```

**Test in staging/test** with an AS holding no production tokens. Never run "load tests" targeting a real AS without controlled authorization and operational coordination.

## 38. Case Study: `orders-api` and Slow AS Due to Token State Database

Hypothetical system:

- **Spring Boot 3.x / Spring Security 6.x Servlet MVC** running 6 RS pods.
- AS has 3 replicas, token/grant state stored in a database.
- Clients call `GET /api/orders/{id}` with opaque access tokens.
- RS uses introspection over HTTPS with dedicated credentials.
- Route requires `SCOPE_orders.read`; service checks ownership/tenant.
- Max positive introspection cache TTL **2 seconds**, assumed security-reviewed.
- Target API response SLO **2 seconds**, authentication budget 1,100 ms.
- **Connect timeout 250 ms, read timeout 800 ms** configured in the real HTTP client.

### Phase 1 — Normal

```text
Introspection p50: 40 ms
Introspection p99: 180 ms
Cache hit ratio: 65%
AS errors: rất thấp
RS request concurrency: trong ngưỡng cho phép
```

These numbers are **hypothetical case study assumptions**, not a Spring benchmark.

### Phase 2 — AS database slows down

One AS replica takes 1,500 ms to query token state. Introspection cache misses hitting this replica **hit the read timeout**. Without RS deadlines/pools, request threads pile up.

Wrong fixes:

```text
Increase readTimeout to 60s
Disable circuit breaker
Accept any token when timeout
Keep last active:true forever
```

Right direction:

1. **Classify** read timeout errors separately from `active:false`.
2. **Fail closed** for requests without unexpired trusted cache entries.
3. **Shed/isolate load** via bounded pools/bulkheads; no infinite retries.
4. **Circuit breaker** limits calls as AS errors rise.
5. **AS team** investigates database queries/indexes/pools/replica routing rather than only patching the RS.
6. **Monitor** API availability, AS p99, cache freshness, and revocation SLO.
7. Only tune timeouts via **canary** if latency/SLO evidence permits, never dropping validators.

### Phase 3 — AS recovers

The breaker shifts to half-open with bounded probes, and RS instances refresh introspection on cache misses; tokens previously marked `active:false` by the AS are not "revived". Tokens with wrong issuer/audience metadata continue to be rejected even once the AS is fast again.

### Phase 4 — User token revoked during outage

Suppose the AS revokes T1 while one RS holds a positive cache entry. The RS may accept T1 **at most within the approved freshness window** if invalidation has not arrived; once TTL expires and re-introspection hits an AS timeout, it **must reject**. Never promise "read timeout = instant revocation"; read timeout is a **fail-closed mechanism when fresh verification fails**, while the stale cache window is governed by TTL.

### What did we learn?

**Read timeout is an operational bound, not a token validator.** Achieving both security and adequate availability requires co-designing **AS performance, budgets, cache TTLs, revocation propagation, error classification, client retries, and business permissions**.

## 39. Incident Runbook and Production Checklist

### 39.1. When `introspection_read_timeout_total` spikes

**Step 1 — Confirm symptoms.**

1. Identify affected **RS/regions/AS endpoints**, start time, and cache miss rate.
2. Compare **p95/p99 introspection, TTFB, pool wait, and connect/TLS times** against baseline.
3. Measure **in-flight HTTP calls, held servlet threads, pending connection pool slots, and breaker state**.
4. Distinguish **read timeout** from `active:false`, AS 401 from RS credentials, 429, 5xx, and TLS failures.

**Step 2 — Isolate the source.**

5. Check whether **network/proxy/LB** added latency, DNS issues, or rerouted traffic.
6. Correlate with **AS deployments, database token lookups, replication lag, and rate limits**.
7. Verify **RS HTTP client config changes**: is the bean actually using the request factory with timeouts?
8. Check **secret rotation** timing and introspection caller authentication.
9. Distinguish system-wide AS slowdown from a single degraded replica/region.

**Step 3 — Protect security and resources.**

10. Confirm **protected APIs fail closed** when cache entries are no longer valid.
11. Keep bounded **retries, pools, bulkheads, and circuit breakers**; never enable allow-all.
12. Never raise positive cache TTLs or accept stale tokens past the **revocation SLO**.
13. If failing over AS endpoints, use only **trusted endpoints** with approved token/grant state and revocation consistency.
14. Watch for **Client retry/refresh storms**; return availability errors per the tested HTTP contract.

**Step 4 — Recover and postmortem.**

15. AS team resolves root cause; RS canary checks latency/responses/timeouts as AS recovers.
16. If adjusting read timeouts, run safe-level load/chaos tests and observe **p99, connection concurrency, and false timeouts**.
17. Ensure all RS instances run the **same policy version** and valid secrets.
18. Verify revocations are enforced within SLO post-outage.
19. Audit logs/APM used during debugging to verify **no Bearer tokens or introspection credentials leaked**.
20. Update runbooks, alerts, and tests for the observed failure mode.

### 39.2. Pre-release technical checklist

| Check | PASS criterion |
| --- | --- |
| Does the HTTP client actually have a read timeout? | Delayed AS response test proves timeout triggers |
| Is connect timeout separated? | Connect failure test distinguished from read failure |
| Is pool acquire timeout bounded? | Pool saturation test |
| Are TLS handshake/transport deadlines understood? | TLS/DNS/proxy failure tests |
| Is there a total request/authentication deadline? | Slow-drip/cancellation tests |
| Are timeouts derived from measured SLOs? | p95/p99 latencies and budgets reviewed |
| Does HTTP client avoid infinite `0` timeouts? | Config validation and runtime check |
| Correct Spring introspector/`SecurityFilterChain`? | Real filter integration test, not just bean unit test |
| Is AS URL a trusted HTTPS config? | No Client-controlled URL/SSRF |
| Is RS caller secret protected? | Secret manager, audited, not logged |
| Is `active:false` separated from outage? | Contract tests and metrics |
| Are wrong issuer/audience/exp/scope blocked? | Negative token validation tests |
| Is object/tenant authorization enforced? | Cross-user/cross-tenant tests |
| Does read timeout fail closed? | Never invokes protected Controller/service |
| Are 401/403/503 classified accurately? | Error mapping/Client behavior tests |
| Are retry count/budget finite? | Load and fault injection |
| Does circuit breaker stay closed on permissions? | Test breaker open creates no principal |
| Are bulkhead/pool bounded? | Concurrency saturation test |
| Does cache TTL stay within expiry/revoke budget? | Token revoke/expire tests |
| Are expired cache entries not revived in outage? | Stale-if-error negative test |
| Are DPoP/mTLS proofs still verified? | Binding/replay tests |
| Does AS failover avoid unknown endpoints? | Trusted routing + consistency tests |
| Are logs/traces safe? | No raw tokens/Client secrets/unnecessary PII |
| Does reactive stack handle timeouts/cancellation properly? | WebTestClient + client instrumentation |
| Do rollout and rollback preserve security? | Canary, alerts, security invariants |

### 39.3. Absolute don'ts during an incident

```text
Không:
  - disable token introspection cho protected API rồi allow all;
  - biến timeout thành active:true hoặc refresh token;
  - lấy raw opaque token parse như JWT để tự cấp quyền;
  - dùng cached active:true sau TTL trừ khi có cơ chế tin cậy
    đã được thiết kế riêng và được phê duyệt phù hợp threat model;
  - tắt TLS certificate verification;
  - gửi token/RS secret sang AS URL do Client chọn;
  - tăng retry hoặc read timeout vô giới hạn;
  - log raw Authorization/Basic credential để debug.
```

## 40. Self-Check Questions and Summary

### 40.1. Theoretical questions

1. What is a **read timeout** in a blocking HTTP client, and how does it differ from a **connect timeout**?
2. Why is read timeout **not synonymous** with total request deadline?
3. How can a response sending **one chunk every 700 ms** evade an 800 ms read timeout?
4. Why should **response size** also be bounded when calling token introspection?
5. How can **DNS, TLS handshake, and pool acquisition** fall outside read timeout?
6. In Spring Security Servlet, which component initiates remote introspection?
7. Why can't `BearerTokenResolver` classify revoked tokens when the AS times out?
8. Is creating a `RestTemplate` bean with a read timeout enough to guarantee `OpaqueTokenIntrospector` uses the new timeout?
9. When defining custom `app.security.introspection.read-timeout-ms`, what binding/wiring steps must the application perform?
10. In WebFlux, why shouldn't Netty's `responseTimeout` automatically be treated as the entire `Mono`'s deadline?
11. If AS read timeout is 800 ms and the API deadline is 2,000 ms, how do you allocate budget for DB/business work?
12. When the AS returns `{"active":false}`, is that a timeout error?
13. When the AS times out, can the RS default to treating the token as inactive or active? Why?
14. In RFC 7662, which response field is mandatory? How can issuer/audience/scope/exp metadata also be required by contract?
15. Why is `active:true` on a token issued for `billing-api` insufficient for use at `orders-api`?
16. Does read timeout directly affect a token's `exp`?
17. Which quantities must bound a positive introspection cache's TTL?
18. When cache TTL has expired and the AS times out, how must the RS handle the request?
19. Why is caching by `sub` instead of token + trust context wrong?
20. How does negative caching `active:false` differ from caching read timeout errors?
21. AS revokes a token while RS holds a 2-second positive cache: what is the stale-state risk?
22. When the AS times out, should you automatically retry 5 times? Which deadlines must be checked?
23. When should a circuit breaker count a failure toward failure rate, and why is `active:false` not an AS failure?
24. How do bulkheads mitigate **Servlet thread starvation**?
25. Why must a fallback AS endpoint be in a trust allowlist and provide revocation consistency?
26. When introspection returns HTTP 401/403 due to a wrong RS caller secret, why must it not be blamed on the user token being revoked?
27. Why might returning 503 for unavailable verification make more sense than 401 `invalid_token` under some contracts?
28. Should an HTTP 503 cause the Client to repeatedly invoke the refresh token?
29. If a DPoP/mTLS-bound token is still in the positive cache, which request-specific checks must still run?
30. In Spring Security Test, why does the `opaqueToken()` post-processor not prove HTTP read timeouts?
31. How does a **slow first byte** test differ from a **slow body trickle** test?
32. Why verify upstream I/O cancellation when the Client has already disconnected?
33. Which metrics distinguish AS read timeouts from pool acquire timeouts and TCP connect timeouts?
34. Which fields must never be logged when an AS times out?
35. In the `orders-api` case study, why can raising read timeout from 800 ms to 60 seconds cause an outage to spread?

### 40.2. Design exercise

Given a **Spring Boot `orders-api`** with:

```text
Peak rate: 1.000 requests/second
Introspection cache miss ratio: 30%
AS p50 latency: 40 ms
AS p99 latency: 700 ms
API target p99: 2.000 ms
Revocation staleness budget: tối đa 5 giây
Deployment: 2 regions; AS có token state replication
```

Design:

1. A **latency budget allocation table** for edge, authentication, business logic, serialization, and margin.
2. **Read/connect/pool/deadline configuration** for the actual HTTP client used by the introspector, not an unbound property.
3. **In-flight introspection count** via Little's Law using an assumed average latency, noting the formula's limitations.
4. **Retry/circuit breaker/bulkhead policy** that does not exceed the API deadline and never fails open.
5. **Positive cache key + TTL + invalidation** matching `exp` and the revocation budget.
6. **401/403/503 error contract** separating inactive tokens, missing scopes, and AS read timeouts.
7. **Test matrix** for slow first byte, slow drip, pool saturation, AS 5xx, revoked tokens, and wrong audience.
8. **Runbook** monitoring AS p99/read timeouts, diagnosing regional faults, and ensuring TLS/secrets do not leak.
9. **DPoP/mTLS extension** enforcing sender proof per request rather than relying solely on cached token state.
10. **Canary rollout plan** for the timeout policy with validation/rollback metrics that never loosen access.

**Passing criteria:** Demonstrate that **read timeout bounds I/O waiting rather than verifying tokens**, enforce a **total deadline and concurrency limits** protecting the RS, block unverified tokens from reaching protected services, separate AS faults from token state, and never weaken **issuer/audience/scope/expiry/revocation/sender-binding/object authorization**.

**Key takeaway:** **Read timeout** is the limit on reading from a connection when a **Spring Resource Server** calls **AS introspection for an opaque OAuth 2.0 access token**; it is **not token expiration, not an `active:false` verdict, and not always the total request deadline**. Combine it with **connect/TLS/pool-wait timeouts, a total deadline, bounded retries/jitter, circuit breakers, bulkheads, and metrics**. Ensure the HTTP client is **actually used by `OpaqueTokenIntrospector`**; an unbound property or an unused `RestTemplate` has no effect. When the AS is slow or unresponsive, **fail closed** unless a policy-valid cached validation exists; **never fabricate principals, extend stale `active:true`, or skip issuer/audience/scope/expiry and object permissions**. Caching improves performance at the cost of **revocation freshness**; sender-constrained tokens still need **per-request DPoP/mTLS proofs**. **Safe resilience protects both availability and authentication boundaries, never trading one off by abandoning the other.**
