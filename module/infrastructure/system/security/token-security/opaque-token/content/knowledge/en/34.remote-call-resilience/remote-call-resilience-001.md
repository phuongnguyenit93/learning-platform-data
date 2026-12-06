# Introspection Timeouts

**Chapter:** Remote call resilience  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

An **introspection timeout** is the time limit a Resource Server (RS) allocates for calling the Authorization Server's (AS) **OAuth 2.0 Token Introspection Endpoint** to verify an **opaque access token**. In OAuth 2.0, a bearer token may be a non-self-describing string: the RS cannot simply inspect the string and infer whether the token has been revoked, is still valid, belongs to which audience, or carries which scopes. The RS must have **trustworthy authentication evidence**, typically an introspection result per **RFC 7662**.

Calling introspection is a **remote call on the critical path** of a protected request. If the network is slow, DNS does not respond, the connection pool is exhausted, the TLS handshake hangs, the AS returns the response in chunks, or the AS is genuinely overloaded, token checking can drag on and hold many threads/connections on the RS. **Setting a single timeout does not automatically protect the entire call chain**: you must distinguish per-stage timeouts from the **end-to-end deadline**.

The goal of this lesson is to explain how to choose a **time budget**, configure **Spring Security `OpaqueTokenIntrospector`**, classify timeouts versus `active:false`, apply **fail closed**, bound retries, circuit breakers, bulkheads, and caching, measure latency/load, and test controlled failure scenarios. The lesson ties timeouts to **scope, audience, expiration, revocation, privacy, and availability**, because a resilience failure must never become an authorization failure.

> **Version:** The Java examples target **Spring Security Servlet Resource Server, Spring Security 6.5+** and compatible Spring Framework versions, using `SpringOpaqueTokenIntrospector`. HTTP client APIs, timeout parameter types, and builders may differ between Spring Framework/Spring Security 6.x and 7.x; check your application's Javadoc/BOM before implementing. `RestClientOpaqueTokenIntrospector` is an option in **Spring Security 7.1+**, not available by default in 6.x/7.0. For WebFlux, use `ReactiveOpaqueTokenIntrospector` and **non-blocking** timeouts; do not use Servlet `RestTemplate` to block the event loop.

## 1. Where Does the Introspection Timeout Sit in the Authentication Flow?

The client calls the Resource Server:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_ACCESS_TOKEN
Accept: application/json
```

In Spring Security Servlet, the typical processing chain is:

```text
OAuth Client
  -> HTTPS API Gateway
  -> Resource Server
       -> BearerTokenAuthenticationFilter
       -> OpaqueTokenAuthenticationProvider
       -> OpaqueTokenIntrospector
            -> HTTP POST /introspect -> Authorization Server
                 -> Token Store / grant state
            <- JSON {active: true/false, scope, aud, exp...}
       -> Authentication (chỉ khi có bằng chứng hợp lệ)
       -> authorization theo audience/scope/tenant/object
  <- API response
```

The key point is that **the RS is authenticating the caller**, while the AS is **the dependency providing the token-state decision**. AS slowness slows down the API request, but **does not give the RS the right to assume the token is active**.

### Sequence diagram with timeout branch

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant RS as Resource Server
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    C->>G: GET /orders, Bearer A
    G->>RS: Forward authenticated transport
    RS->>I: introspect(A), within time budget
    I->>AS: POST /introspect, token=A + RS credential
    alt AS trả kết quả đúng hạn
        AS-->>I: 200, active=true/false, metadata
        I-->>RS: Principal hợp lệ hoặc lỗi token invalid
        RS-->>G: API result hoặc 401/403
    else AS quá hạn / không có kết quả tin cậy
        I--xRS: Timeout/dependency error
        RS->>RS: Fail closed, không tạo principal mới
        RS-->>G: Failure response theo API contract
    end
    G-->>C: Response cuối
```

In the timeout branch, the RS may use a **still-valid introspection cache permitted by the AS/policy** if the architecture includes a cache. Do not use a principal cache whose TTL has expired, do not extend `exp` on your own, and do not turn a timeout into `active:true`.

## 2. RFC 7662: `active:false` Is Different from a Timeout

An introspection request per **RFC 7662** is an HTTP POST with `application/x-www-form-urlencoded`, containing `token` in the body:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

**The Basic credential belongs to the RS**, which is authenticated/authorized by the AS to introspect—not the access token the Client is asking to check. The request must travel over secure TLS, with the endpoint URL taken from trusted configuration; never put the raw token into a query string or HTTP logs.

When the AS finds the token active:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-demo-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

When the AS returns an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**`active` is a required Boolean in a valid introspection response**. `active:false` is **a conclusion where the AS has processed the request**, whereas **a timeout means the RS has not received a valid conclusion**. An HTTP 200 from the introspection endpoint also **does not automatically mean the token is active**.

| Event | What does the RS know? | May a valid `Authentication` be created? |
|---|---|---|
| HTTP 200, `active:true`, metadata satisfies policy | The AS accepts the token at check time. | Possibly, after checking audience/issuer/required conditions. |
| HTTP 200, `active:false` | The AS does not recognize the token or the RS is not permitted to know its status. | **No**. |
| TCP connect timeout | No connection to the AS yet. | **No**, unless a permitted non-expired cache entry exists. |
| Read/response timeout | No complete introspection response received in time. | **No**, unless a permitted non-expired cache entry exists. |
| AS HTTP 401/403 | RS→AS credentials/permissions are wrong or AS policy rejects. | **No**; this is not a conclusion that the Client token is expired. |
| AS HTTP 429 | Rate limit from the AS. | **No**, if no valid cached data exists. |
| AS HTTP 500/502/503 | AS/dependency failure. | **No**, if no valid cached data exists. |
| HTTP 200, malformed JSON or `"active":"true"` | No schema-valid response. | **No**. |
| `active:true` cache still valid per `exp`/TTL/`no-store`/revocation policy | Verified evidence exists within the approved window. | Possibly, but still check audience, scope, and permissions on every request. |

**Central principle: fail closed ≠ equating every error to "token invalid"**. When the AS is overloaded, the RS cannot prove the token is active; the RS must deny authorization, but observability/HTTP error mapping should distinguish a dependency incident from a rejected token.

## 3. Types of Timeouts: One Number Is Not Enough

An HTTPS call to the AS can go through multiple phases. Each phase has its own limit or shares a deadline:

```text
T0 ── DNS ── acquire pool ── TCP connect ── TLS ── write POST
                                             │
                                             └── wait first byte
                                                     │
                                                     └── read entire JSON
                                                             └── parse
                                                                 Tfinish
```

| Timeout type | Which phase does it measure? | What does it **not** guarantee? |
|---|---|---|
| **DNS resolution timeout** | Resolving the AS hostname. | Every client's `connectTimeout` **does not necessarily** cover all DNS/OS resolver issues. |
| **Connection-pool acquire timeout** | Waiting to borrow a connection from the pool. | TCP/connect/read timeouts do not replace a wait limit in the pool queue. |
| **TCP connect timeout** | Opening a TCP connection to the AS address. | Does not bound total TLS/read/body or retries. |
| **TLS handshake timeout** | Authenticating the TLS channel, exchanging handshake messages. | Not every HTTP client has an independent option; may depend on connect/response/global deadline. |
| **Request-write timeout** | Sending POST headers/body. | Read timeout does not necessarily bound upload if the network stalls. |
| **Time to first byte / response timeout** | Waiting for the server to send a response. | May not cover reading the entire body when the server sends slowly in chunks. |
| **Socket/read timeout** | Waiting for data when reading from the socket. | In some clients, this is an **inactivity timeout**: spaced-out chunks can stretch total duration. |
| **Total call deadline** | From when the RS starts the operation until a complete result is obtained. | Must be configured per client/library with proper propagation; does not exist automatically just because read timeout is set. |
| **Request/API deadline** | Maximum time for the entire RS request, including authentication and business logic. | Cannot force the AS to stop processing just because the Client/Gateway timed out. |

**Not every library necessarily has every option in the table**. What matters is knowing the actual HTTP transport in use (`RestTemplate`, `RestClient`, Apache HttpClient, JDK HttpClient, Netty...), checking the meaning of each setting, and measuring **end-to-end elapsed time**.

### Example: read timeout is not a total deadline

```text
readTimeout = 500ms
AS sends one JSON chunk every 400ms, repeatedly.
Socket stays "active" between chunks.

Potential total elapsed: many seconds, despite readTimeout=500ms.
```

The application needs a **total deadline** or total response limit according to the HTTP client's capabilities, along with a reasonable **maximum response size** and bounded JSON parsing. Do not wrap a call in `Future.get(timeout)` and assume the socket is definitely canceled if the underlying HTTP operation keeps running.

## 4. Which Clock Should Measure Timeouts?

**Wall clock** (calendar time like `Instant.now()`) is used for `exp`, `nbf`, and introspection timestamps. However, to measure **elapsed latency** and internal timeouts, use a **monotonic clock** or the HTTP client/framework's deadline mechanism:

```text
elapsed = monotonic_now - monotonic_start
remaining = overall_budget - elapsed
```

Wall clock can jump due to NTP sync or manual clock changes, skewing duration measurements if used directly. In Java, `System.nanoTime()` is suitable for measuring durations within the same process, not for stored timestamps or sharing across multiple machines.

### Deadline pseudocode

```text
deadline = monotonic_now + total_introspection_budget

for each stage:
    remaining = deadline - monotonic_now
    if remaining <= 0:
        raise IntrospectionDeadlineExceeded
    perform_stage_with_timeout_at_most(remaining)

if no_valid_complete_introspection_result:
    deny_protected_request
```

This is a **conceptual model**, not a built-in function in `OpaqueTokenIntrospector`. Using an HTTP client with cancellation, deadline propagation, and connection release is what determines whether a timeout actually stops consuming resources or merely stops waiting at the caller.

## 5. Allocating Deadlines from Client to AS

A request has multiple layers of time budget:

```text
Client timeout:       2,500 ms
API Gateway timeout:  2,000 ms
Resource Server budget: 1,600 ms
  - request filtering:    100 ms
  - introspection budget: 600 ms
  - business + database:  600 ms
  - response/margin:      300 ms
```

The numbers above are **design examples**, not "standard values" of OAuth or Spring Security. The real budget must be based on p95/p99 network latency, AS capacity, traffic, cache misses, and the API's SLO.

### Rules for choosing timeouts

1. **Inner deadlines must be smaller than outer ones**: so the RS has a chance to return a controlled error before the Gateway closes the connection.
2. **Introspection must not consume the entire API budget**: after authentication, authorization and business logic still must run.
3. **Cross-network/cross-region AS connections** must account for RTT/TLS and tail latency; never copy a value from a local environment.
4. **Any retry must fit within the total deadline** and must not double API wait time.
5. **Bound queue/pool acquire wait**: do not set a 500ms read timeout and then wait 8 seconds to borrow a connection.
6. **Plan for high percentiles and overload**, not just average response time.
7. Ensure **cancellation and cleanup** after a timeout: sockets, pool leases, CPU parsing, and logging must not keep consuming resources indefinitely.

### Budget calculation example

Suppose the API allows 1,200ms, the business budget is 400ms, and HTTP response/serialization plus margin is 200ms:

```text
Available for authentication and authorization:
    1,200 - 400 - 200 = 600ms

Choose introspection total deadline:
    <= 500ms, leaving ~100ms for other security work

Potential stage limits:
    pool acquire: <= 50ms
    TCP connect:  <= 150ms
    TLS + response/body: bounded by remaining overall deadline
```

**Do not sum all per-stage timeouts to predict exact total latency**: some clients overlap connect and TLS measurements at certain checkpoints; connection reuse skips connect/TLS; retries and queues add other costs. **The total deadline** is the outer bound.

## 6. Which Component Does Spring Security Use to Call Introspection?

For a Servlet Resource Server:

```mermaid
flowchart TD
    A["Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken(A)"]
    C --> D["OpaqueTokenAuthenticationProvider"]
    D --> E["OpaqueTokenIntrospector.introspect(A)"]
    E --> F["HTTP client to AS introspection"]
    F --> G{"Có response hợp lệ trong deadline?"}
    G -->|"active=true"| H["OAuth2AuthenticatedPrincipal"]
    G -->|"active=false"| I["Invalid token / no authentication"]
    G -->|"timeout / malformed / AS error"| J["No trusted result -> fail closed"]
    H --> K["BearerTokenAuthentication"]
    K --> L["Route, audience, scope, tenant, object authorization"]
```

Interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// Chữ ký minh họa:
OAuth2AuthenticatedPrincipal introspect(String token);
```

**`OpaqueTokenIntrospector` does not return a Boolean or a "timed out, let it through" type**. It returns the principal for a valid token, while an unverifiable token must throw an exception per the adapter/framework. Do not write a custom introspector to return a `"guest"` `DefaultOAuth2AuthenticatedPrincipal` on a socket timeout.

### Two main extension points

- **HTTP transport of the introspector**: configure connect/read/request timeouts, TLS, pooling, and error handling.
- **Decorators around `OpaqueTokenIntrospector`**: rate limiting, metrics, circuit breaker, cache policy, and audience/issuer constraints, with an intentional wrapping order.

**Do not customize `OpaqueTokenAuthenticationProvider` to hack the HTTP client** when you can configure the introspector/transport at the proper layer. The provider is a Spring Security authentication component, not the default HTTP client.

## 7. Basic Spring Boot Opaque Resource Server Configuration

Dependency:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Example environment variables:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-managed-outside-source>
```

**These three properties configure the introspection URI and credentials, which does not mean system-appropriate connect/read/total timeouts are set**. Spring Boot may create a default introspector if the application has not declared a custom bean. To enforce timeouts per SLO, you must know which bean and HTTP client are actually used.

### HTTP filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Do not treat `http.sessionManagement(...STATELESS)` as a reason to automatically disable all CSRF protection**: an application that also uses browser cookies/sessions must have its own threat model. `SCOPE_orders:read` does not replace ownership, tenant, and audience checks.

## 8. Configuring Connect/Read Timeouts for `SpringOpaqueTokenIntrospector`

With Spring Security **6.5+**, `SpringOpaqueTokenIntrospector` has the `withIntrospectionUri(...)` builder. One approach on **Spring Framework 6.x** is to create a `RestTemplate` using a `ClientHttpRequestFactory` with finite timeouts and supply it as `RestOperations`.

### Illustrative configuration code for Spring Framework 6.x

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration
public class IntrospectionHttpClientConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        SimpleClientHttpRequestFactory http =
                new SimpleClientHttpRequestFactory();
        http.setConnectTimeout(300); // milliseconds
        http.setReadTimeout(700);    // milliseconds

        RestTemplate restTemplate = new RestTemplate(http);

        return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .restOperations(restTemplate)
                .build();
    }
}
```

**Example scope:** the setters take `int` milliseconds in many **Spring Framework 6.x** versions; on Spring Framework 7.x or when using an Apache/JDK connector, a `Duration`/different HTTP client API may be used. Check available methods and deprecated/removed properties in your **specific BOM**. The `SpringOpaqueTokenIntrospector` builder's `restOperations(...)` configures the HTTP transport; the code must still be **integration tested** to prove it actually uses the expected timeouts, sends the right auth header, and parses `active` validly.

### Do not treat these two timeouts as an end-to-end deadline

`http.setConnectTimeout(300)` and `http.setReadTimeout(700)` **do not prove total introspection will always be ≤1,000ms**. DNS, pool acquire, TLS, redirects, uploads, partial reads, or retries can make real elapsed time differ significantly from that sum.

**Production also needs:** a total deadline appropriate to the HTTP stack, pool/queue timeouts when using a pooling client, response size limits, TLS policies, cancellation, monitoring, and tests under fault injection.

### Limitations of `SimpleClientHttpRequestFactory`

The example above is suitable for **demonstrating the timeout mechanism**, not as a connector recommendation for high load. For high throughput, consider an HTTP client with **connection pooling, pool acquire timeout, resource limits, and telemetry** (for example, Apache HttpClient appropriate for the application's Spring Framework version). A pooling client must be properly lifecycle-configured/closed, and must not use an unbounded pool.

## 9. Spring Security 7.1+: `RestClientOpaqueTokenIntrospector`

Newer versions provide `RestClientOpaqueTokenIntrospector`, based on Spring `RestClient`. This class exists starting from **Spring Security 7.1**; do not assume it exists in **7.0 or 6.x**.

**Configuration principle:** provide a `RestClient` configured with a `ClientHttpRequestFactory` having connect/response/pool/total timeouts per the API version, then use the builder/constructor method supported by **that version's Javadoc**.

```text
Trusted introspection URI / RS credential
      |
      v
RestClient with timeouts, pooling and TLS verification
      |
      v
RestClientOpaqueTokenIntrospector (Spring Security 7.1+)
      |
      v
OAuth2AuthenticatedPrincipal or verified exception
```

**Do not guess builder methods to match `SpringOpaqueTokenIntrospector`** without checking the Javadoc; HTTP extension points may differ. Only switch to RestClient once you have selected the appropriate Spring Security + Spring Framework versions and have tests proving actual deadlines.

### WebFlux differs from Servlet

In WebFlux, use `ReactiveOpaqueTokenIntrospector`, `WebClient`, or a reactive HTTP connector per the corresponding version's guide. Apply **Reactor timeouts/operator cancellation/backpressure** carefully; never call blocking `RestTemplate` on a Netty event loop, because an AS outage can block the event loop and impact many other requests.

## 10. Distinguishing Transport Timeouts from Caller-Layer Timeouts

Example:

```text
Transport connect timeout:  300 ms
Transport read timeout:     700 ms
Introspection total budget: 900 ms
API Gateway timeout:     1,500 ms
Client timeout:          2,000 ms
```

**Transport timeouts** bound specific network steps. **Total introspection budget** is the time the RS is allowed to wait for an authentication decision; once exhausted, no successful authentication occurs. **Gateway/client deadlines** bound the wait for an API response, but **do not automatically abort all internal requests**.

### Pitfall when setting timeouts only at the Gateway

```text
Client -> Gateway (timeout 1s) -> RS (introspection read timeout 30s)

After 1s:
  Gateway returns 504 to Client.
  RS threads may still wait on AS for up to 30s.
  New requests keep arriving -> thread/pool exhaustion.
```

The Gateway closing the connection does not guarantee the Servlet thread or HTTP introspection call stops immediately. The RS needs **its own deadline**, cancellation where feasible, and concurrency limits.

### Pitfall when using only `Future.get(timeout)`

```java
// KHÔNG phải cách bảo đảm transport đã dừng:
Future<Principal> pending = executor.submit(() -> introspect(rawToken));
Principal principal = pending.get(900, TimeUnit.MILLISECONDS);
```

`get` expiring may cause the caller to stop waiting, yet **the task/HTTP call keeps running** if not canceled or if the library does not support interruption. Spawning a new thread per request can also **create a thread storm** during an AS outage. Prefer total deadlines/cancellation in the HTTP stack, bounded pools/bulkheads, and tests measuring actual resources.

## 11. Error Mapping: 401, 403, 503, and 504

| Error | What happened | Usually reasonable HTTP response at RS/gateway |
|---|---|---|
| No bearer token on a protected route. | Missing credential. | **401** Bearer challenge as configured. |
| AS returns `active:false`. | Token invalid/expired/revoked/unknown. | **401** `invalid_token` commonly used. |
| AS returns `active:true`, missing scope. | Valid credential, but insufficient authorization. | **403** `insufficient_scope` if appropriate. |
| AS returns active, but wrong audience. | Token not intended for this RS. | Reject per policy; typically a credential error at the RS. |
| RS's AS credential is wrong (AS HTTP 401). | RS→AS authentication/configuration failure. | **Deny authorization**; do not claim the user token expired. |
| AS timeout/HTTP 5xx. | No trustworthy active conclusion. | Fail closed; **503 may be used** if appropriate custom exception handling exists. |
| Gateway exceeds deadline while RS has not responded. | Upstream timeout at Gateway. | Gateway typically returns **504**, depending on infrastructure. |
| Introspection JSON violates schema. | Protocol contract failure. | Deny authorization; classify as integration error. |

**Spring Security does not automatically guarantee an AS timeout always becomes HTTP 503.** Exceptions from `OpaqueTokenIntrospector` may be translated across different authentication/entry-point layers depending on version. To report 503 clearly, design a dedicated **safe exception taxonomy + handler**, and verify it neither turns an invalid token into 503 nor an AS outage into principal success.

### Two easily confused definitions

- **Fail closed**: a protected resource **denies access** when sufficiently trustworthy authentication evidence is unavailable.
- **Fail fast**: terminate early when a dependency cannot respond in time, reducing load and failure latency.

A system can **fail closed while still waiting 30 seconds**, meaning it is not yet failing fast. Both are needed, combined with **accurate operational error signaling**.

### Illustrative Bearer challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Only use `invalid_token` when the contract confirms the credential is invalid; **do not send a "token expired" challenge on an inconclusive AS timeout**. Avoid response bodies containing the introspection URL, raw token, RS client secret, or internal TLS details.

## 12. Retrying Introspection: Less Is Usually Safer

Introspection is an HTTP **POST**, though logically used to **query state**. Retrying on a transport timeout can help during brief glitches, but must obey the **AS contract** and **overall deadline**.

### Distinctions to make

| Failure | Should it be auto-retried? | Reason |
|---|---|---|
| Valid `active:false` | **No**. | The AS has rendered a decision; retrying wastes resources and will not make the token active. |
| Token has wrong audience/scope | **No**. | Authorization policy failure, not a transient dependency error. |
| AS 401 due to wrong RS credential | **Do not loop retries**. | Config/permission error; credential must be rotated/fixed. |
| AS 429 `Retry-After` | May **defer/backoff**, though on the auth critical path it often must fail closed. | Immediate retry adds load; requires global budget and rate limits. |
| AS 500/502/503 | May retry very few times per policy. | Only if budget remains and AS/retry load is permitted. |
| Connect reset before response | May retry very conservatively. | Must know transport is safe to retry and avoid load amplification. |
| Read timeout or partial response | If budget is exhausted, **do not retry**. | Retrying past the deadline only holds more resources. |
| Malformed JSON schema | **Do not retry indiscriminately**. | Usually a contract/integration bug; fix AS/adapter. |

### Example budget with one retry

```text
Total introspection budget = 900ms

Attempt 1:
    deadline <= 350ms
    fails transiently at 350ms
Backoff:
    jittered 50ms
Attempt 2:
    <= min(400ms, remaining deadline)
Cleanup/metrics:
    <= remaining 100ms

If still no valid result -> fail closed.
```

**This is an allocation example, not a default recommendation to retry.** Many systems choose **0 retries** on the introspection path to avoid amplification when the AS is overloaded; measure in practice before deciding.

### Why are retry storms dangerous?

If 200 Resource Servers simultaneously see a slow AS and each introspection request retries twice, the AS can suffer **triple the HTTP calls** right when it is degraded. Combine **retry budget, exponential backoff + jitter, circuit breaker, and rate limiting**, or omit retries on the hot path.

## 13. Circuit Breaker: Protecting the Dependency, Not Granting Access

A circuit breaker blocks calls to the AS when error rate/latency exceeds a threshold, preventing the RS from continuing to congest the AS and its own threads.

```mermaid
flowchart LR
    A["CLOSED: AS calls được phép"] -->|"Timeout / failure threshold"| B["OPEN: chặn calls mới"]
    B -->|"Sau cool-down"| C["HALF_OPEN: số probe giới hạn"]
    C -->|"Probe thành công"| A
    C -->|"Probe tiếp tục lỗi"| B
```

**The OPEN branch does not return `active:true`.** It only says **we should not keep calling the dependency right now**:

```text
if valid_permitted_positive_cache(token, context, now):
    use_verified_metadata_then_run_authorization()
else:
    deny_protected_request_with_dependency_error()
```

### Configuration criteria

- An error budget and **sliding window** with enough samples so the breaker does not trip on a single timeout.
- Separate **dependency failure** rate from valid inactive tokens (`active:false` is not an AS outage).
- `HALF_OPEN` has **bounded probe concurrency** to avoid spikes.
- Separate breakers per **AS/issuer/region** if failure domains differ; do not lump every AS into one "global breaker" causing cascading failures.
- Observability needs state changes, open duration, and fail-fast counts, but **never put raw tokens into metric labels**.
- Clear readiness/liveness health checks so a temporary AS outage does not trigger mass RS restarts.

**Never design "circuit open → default allow"**, even under uptime pressure. For bearer access tokens, that is an authentication vulnerability.

## 14. Bulkheads, Pools, and Queues: Protecting RS Threads

A long timeout combined with a high request rate creates many concurrent calls. Load can be estimated using Little's Law:

\[
\text{concurrent introspection calls}\ \approx\
\text{introspection calls/sec} \times \text{avg latency in sec}
\]

Example:

```text
API traffic:           500 requests/second
Introspection cache miss rate: 60%
Calls to AS:           300 calls/second
Normal average latency: 0.10s
Expected in flight:    ~30 calls

During outage:
Average latency until timeout: 0.90s
Expected in flight:    ~270 calls
```

With an RS thread pool of 200, **270 concurrent blocking introspections** can exceed capacity and drag down health/other traffic as well. This is an **illustrative estimate** using average latency; p99, burst traffic, and retries can be worse.

### Safety valves

1. **Bulkhead/concurrency cap** for introspection, isolated from DB and other downstream requests.
2. **Short enough pool acquire timeout**; do not let callers queue indefinitely when connections are occupied.
3. **Bounded queues** and early rejection on overload; rejected auth requests must not be allowed through.
4. **Per-client/IP/API rate limiting** against token guessing, avoiding turning the RS into an AS DDoS proxy.
5. **Controlled connection reuse/pooling** to avoid TCP/TLS handshake overhead on every call.
6. **Metrics** for in-flight, queued, rejected, pool leased/available, and timeout counts.
7. **Cancellation and cleanup** after caller deadlines to release resources.

**A bulkhead is a capacity control**, not a form of authentication. If the bulkhead rejects an introspection request due to overload, the system **has no conclusion that the token is active** and must fail closed unless a policy-valid cache entry exists.

## 15. Caching and Timeouts: Two Different Problems

Caching introspection can reduce latency and improve availability within limits, but at the same time can allow a **revoked token to remain accepted until the entry's TTL expires or it is invalidated**.

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A -> active=true; cache cho 20 giây
T2: AS revoke A sau T1+5
T3: AS timeout, RS nhận request dùng A
T4: RS có thể còn positive cache A theo TTL/policy
T5: Cache expires/invalidation -> AS thấy active=false
T6: RS từ chối A
```

The trade-off: **you cannot cache active for 20 seconds and guarantee every revocation takes effect in 2 seconds**, unless you have strong enough invalidation/consistency to meet that guarantee.

### Positive TTL bounded by `exp` and policy

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_cache_ttl = min(
    locally_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_http_response_has_no_store:
    do_not_cache()
```

`AS_permitted_ttl` and `revocation_freshness_budget` are **policies or contracts**, not mandatory RFC 7662 response fields. `safety_margin` is subtracted when you want **the cache to expire before token expiration** to reduce clock skew issues; never add leeway to allow expired tokens access.

### Is "stale-if-error" safe?

Metadata may only be used within the **approved freshness window**. An entry whose TTL expires at `T1+20` **must not be extended by another 10 minutes because the AS timed out**, unless the token verification contract explicitly defines a special policy and accepts the risk. In security-sensitive systems, default to **no stale-while-error past TTL**.

### Cache keys and privacy

- Bind the key to **issuer/AS, tenant, Resource Server/audience, token type, and introspection caller permissions** when these affect metadata.
- Use a protected lookup tag (e.g., HMAC with an internal key) to avoid raw tokens appearing in logs/metrics; opaque tokens are still secrets.
- Never use an `orders-api` audience response to create a privileged principal on `payments-api`.
- Never cache `active:false` for **timeout/5xx/429 errors**; those are not invalid-token decisions.
- If the AS returns `Cache-Control: no-store`, **do not store the response or derived metadata against policy**.

### Cache hits still require authorization checks

Even when the cache permits metadata:

```text
cache hit -> verified active metadata within TTL
         -> audience / issuer policy
         -> scope authorities
         -> tenant and object ownership
         -> DPoP/mTLS sender binding per request (if required)
```

Caching an active token **does not replace** checking whether the user still owns the object or holds a fresh DPoP proof, and does not prove the token was not revoked since the last introspection.

## 16. Revocation, Expiration, and Multi-Node Consistency

**Timeouts do not erase an access token's time constraints.** A token may be:

- **Expired** when `now >= exp` (unless a defined leeway applies).
- **Revoked** before `exp` due to logout, incident response, or a locked Client.
- **Not yet valid** when `now < nbf`.
- **Active on AS A while the new state is not yet visible on AS replica B** due to replication lag.
- **Already revoked at the AS**, while another RS still holds `active:true` metadata in cache within its TTL.

### Three timestamps that must be kept separate

```text
exp:
    Thời điểm cuối cùng token được phép sử dụng theo hợp đồng.

lastVerifiedAt:
    Thời điểm RS nhận được bằng chứng active từ introspection.

cacheValidUntil:
    Mốc cuối cùng metadata đã xác minh được phép tái sử dụng.
```

Never allow `cacheValidUntil` to exceed `exp` after subtracting policy margin, and **never update `lastVerifiedAt` on a mere cache hit**. A cache hit is not a fresh verification at the AS.

### Timeline of a revoked token during an AS timeout

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant R1 as RS node 1
    participant R2 as RS node 2
    participant AS as Authorization Server
    C->>R1: Bearer A
    R1->>AS: introspect(A)
    AS-->>R1: active=true, exp=Texp
    Note over R1: Cache valid until Tcache
    AS->>AS: Revoke A
    C->>R2: Bearer A
    R2->>AS: introspect(A)
    AS--xR2: Timeout
    Note over R2: No valid cache -> deny
    C->>R1: Bearer A before Tcache
    Note over R1: May use cache only if policy allows
    C->>R1: Bearer A after Tcache
    R1->>AS: introspect(A) again
    AS-->>R1: active=false
    Note over R1: Deny
```

**The cache window is a deliberate security decision**, not an "unmeasured technical side effect". If near-instant revocation is required, you need **invalidation/push state/short TTL** or online introspection with sufficiently consistent AS state.

### Clock skew

`exp`/`nbf` in RFC 7662 are Unix epoch seconds; clock drift between RS and AS affects time checks and TTL. A leeway policy must:

1. Be explicitly defined in the AS–RS contract, not guessed individually by each RS.
2. Not allow a cache to keep granting access when the token has definitely expired.
3. Not "add a few extra minutes" because the AS timed out just to maintain uptime.
4. Use a **monotonic clock** to measure timeouts, but a **synchronized wall clock** to compare `exp`.

## 17. Resilience Does Not Replace Authorization Policy

Even when the AS returns introspection on time:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "sub": "ord_sub_alice",
  "exp": 2000000600
}
```

The Resource Server must still verify:

| Condition | Why is it needed? | Appropriate enforcement point |
|---|---|---|
| **Trusted Issuer/AS** | Do not accept metadata from a fake AS or wrong trust domain. | Introspector configuration, trusted issuer routing. |
| **`active:true` Boolean** | The AS is the source of verification; HTTP 200 is not enough. | Introspection adapter. |
| **Audience exact match** | A `payments-api` token must not work on `orders-api`. | Decorator/validator before authorization. |
| **Scope authorities** | `orders:read` is not equivalent to `orders:write`. | HTTP route and method security. |
| **Subject/tenant** | Same scope in a different tenant must not cross-access. | Principal policy / domain authorization. |
| **Object ownership** | A user with read scope cannot read every order. | Repository/policy bean/row-level predicate. |
| **Sender binding** | A stolen opaque bearer token can be replayed. | DPoP/mTLS validation where applicable. |
| **Expiration/revocation freshness** | Active metadata can become stale. | AS introspection + cache policy. |

**Never use a timeout fallback to lower authorization checks.** For example, "the AS is too slow, so just accept any token with prefix `opa_` and scope from a header" is **fail open**.

### Checking audience after introspection

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object aud = p.getAttribute("aud");

        boolean accepted = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                    "Token is not intended for this Resource Server");
        }
        return p;
    }
}
```

This is a **decorator for an RS with a single fixed audience**. `expectedAudience` is **trusted configuration**, not taken from a header sent by the Client. The example supports `aud` as String or Collection; for other contracts, validate the schema explicitly. The decorator **is not a timeout implementation**: it ensures an active token also targets the right resource, whether retrieved from a remote call or a valid cache.

## 18. Token Binding, DPoP, and mTLS in Timeout Scenarios

An opaque access token may be **pure Bearer** or **sender-constrained**. The AS may return:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "DEMO_BASE64URL_JWK_THUMBPRINT"
  }
}
```

With **DPoP (RFC 9449)**, the RS must verify the Client-signed **JWT proof**, key thumbprint, `htm`, `htu`, `ath`, `iat`, and `jti`/nonce replay protection per profile. With **mTLS-bound access tokens (RFC 8705)**, the RS must verify the authenticated Client TLS certificate and match the binding thumbprint `cnf["x5t#S256"]`.

**Introspection `active:true` does not prove sender possession.** Conversely, having a valid DPoP proof while **unable to verify the token is active due to an AS timeout** also must not allow the request based on the proof alone.

### Timeouts and sender-constrained fallback

```text
DPoP-bound token A
    |
    +-- DPoP proof verified
    |
    +-- Introspection timeout
           |
           +-- Valid permitted cache? yes -> verify all binding rules
           |
           +-- no -> deny / dependency error
```

**Do not downgrade to bearer-only authentication** when the proof is missing, do not disable DPoP to "save time", and do not cache the result of a **`jti`-bearing proof** to skip anti-replay checks on the next request.

## 19. API Gateway, Proxies, and Multi-Hop Timeouts

In a multi-tier system:

```text
Client -> Edge Gateway -> API Gateway -> Resource Server
                                      -> Auth Service / Introspection AS
                                      -> Token Store
```

A timeout error can be detected at any hop.

| Hop | What to bound | Common failure |
|---|---|---|
| Client → Edge | Client request deadline. | Client closes connection while RS continues running. |
| Edge → Gateway | Proxy connect/response timeout, retries. | Proxy auto-retries non-idempotent API calls; side effects may repeat. |
| Gateway → RS | Upstream timeout, queue, max concurrent requests. | Gateway returns 504 while RS still waits on AS. |
| RS → AS | DNS, pool acquire, connect, TLS, read, total call deadline. | Blocking thread exhaustion, retry storm. |
| AS → Token Store | Query deadline, DB pool, replicas. | AS hangs even though its HTTP listener stays alive. |

### Do not multiply retries across layers

```text
Gateway retry: 2 attempts
RS introspection retry: 3 attempts
AS internal DB retry: 2 attempts

Potential work amplification:
    2 x 3 x 2 = 12 downstream operations
```

This illustrates work amplification. Each layer needs clear **retry ownership**; in particular, **never retry API calls with side effects** without a proper idempotency key/contract. Introspection can do bounded retries, yet still increases load on the AS/Token Store.

### Context propagation

If using a trace ID, pass only a non-sensitive **opaque request ID** across hops. Never put raw tokens in trace baggage or log headers. If the Gateway performs introspection on behalf of the RS, the backend may only trust identity assertions over **authenticated internal transport** and must enforce explicit audience/tenant policy—never trust an `X-Verified-User` header supplied by the Internet.

## 20. Measuring SLOs and Classifying Operational Errors

Timeouts are only well-configured when backed by **real data**. Separate **remote introspection** latency from overall API latency.

### Recommended metrics

| Metric | Unit | Meaning |
|---|---|---|
| `introspection_http_duration_seconds` | Seconds, histogram | Duration of a single HTTP call to the AS. |
| `introspection_total_duration_seconds` | Seconds, histogram | Full operation including pool/queue/retries inside the RS. |
| `introspection_timeout_total` | Count | Expirations by type: connect, read, total, pool, if distinguishable. |
| `introspection_outcome_total` | Count | `active`, `inactive`, `as_error`, `timeout`, `protocol_error`. |
| `introspection_inflight` | Gauge | Number of calls currently in flight. |
| `introspection_pool_wait_seconds` | Seconds | Time waiting to borrow an HTTP connection. |
| `introspection_bulkhead_rejected_total` | Count | Calls rejected due to overload. |
| `introspection_cache_hits_total` / `misses_total` | Count | Cache effectiveness. |
| `introspection_cache_entry_age_seconds` | Seconds | Metadata age, related to revocation freshness. |
| `introspection_circuit_state` | Enum/Gauge | CLOSED/OPEN/HALF_OPEN per AS. |
| `token_revocation_effective_delay_seconds` | Seconds | From AS revocation commit until RS rejects the token. |

**These metric names are suggestions**, not metrics automatically emitted by every Spring Security setup. Use Micrometer/OpenTelemetry or your stack's equivalent to implement them.

### Do not create unbounded-cardinality metrics

**Never attach** raw access tokens, `sub`, username, email, `jti`, request ID, or full URLs to **metric labels**. Use only low-cardinality labels, for example:

```text
outcome = {active, inactive, timeout, as_error, protocol_error}
service = {orders-api, payments-api}
as_cluster = {auth-primary, auth-secondary}
stage = {pool, connect, read, overall}
```

Issuer/tenant IDs can be numerous and sensitive; consider **allowlists/buckets** instead of direct labels.

### Percentiles and cache hits

Track p50/p95/p99 of:

- **Cache-hit requests** versus **requests requiring network introspection**.
- AS HTTP latency relative to total authentication latency.
- Failures by stage, not just a single `introspection_failed` counter.
- HTTP client connection pool utilization and queued calls.
- Business latency after authentication; sometimes introspection is fast while DB authorization is slow.

**You need a dashboard capable of answering "Is the API slow because of the AS, the pool, or the DB?"** without turning on logs containing raw tokens.

### Revocation SLA and latency can conflict

To reduce AS calls, a long cache TTL improves latency but slows down revocation detection. For fast revocation, a short TTL increases AS traffic and risks timeouts during spikes. Therefore, the design must **balance latency, availability, and revocation freshness** via an explicit risk-acceptance budget rather than guessing a TTL.

## 21. Test Design: Layer Tests Instead of One "Everything" Test

Introspection timeout tests must prove **no access is granted** and **no resources leak**, not just that a socket throws an exception.

| Test layer | Responsibility | Does not prove on its own |
|---|---|---|
| **Timeout/TTL policy unit test** | Computing remaining deadline and TTL bounded by `exp`/policy. | That the HTTP client actually cancels sockets. |
| **HTTP client test** | Connect/read/response timeouts work against a fake AS. | Spring Security filter HTTP status mapping and object permissions. |
| **Introspector integration test** | `active:true/false`, AS errors, malformed JSON, exception propagation. | Every protected API route. |
| **Resource Server / MockMvc test** | Filter chain, provider, and protected endpoints do not fail open. | Reverse proxy timeouts and real networks. |
| **Gateway/E2E test** | Multi-hop deadlines, TLS, retries, AS deployment. | Cache/replica clocks across all regions unless actively simulated. |
| **Chaos/fault injection** | AS unavailable, packet loss, partial body, pool saturation. | Fast revocation unless commit→deny is measured. |

### Minimum assertions

1. **No successful `Authentication` from a timeout** when no valid cache entry exists.
2. **No business side effects**: rejected POST/UPDATE requests must not create orders, events, money transfers, or unauthorized records.
3. **No raw tokens/RS credentials in logs, traces, or exception responses**.
4. **HTTP status classified per policy** and does not push Clients into an infinite refresh loop during an AS outage.
5. **Actual latency stays within the desired budget** under fake AS latency/fault conditions.
6. **In-flight calls and pool leases drop after timeouts**, without accumulating zombie operations.
7. **Caches do not extend past expiry or violate `no-store`**, and never share metadata across wrong AS/audiences.

## 22. Example Timeout Test with a Fake HTTP Introspection Server

Example using **WireMock** as a fake introspection endpoint configured to respond slowly. In the test project, you need WireMock, JUnit 5, Spring Web, and Spring Security Resource Server dependencies compatible with your BOM.

### Testing the introspector's HTTP timeout

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;
import com.github.tomakehurst.wiremock.WireMockServer;

class IntrospectionTimeoutHttpTest {

    @Test
    void slowAsDoesNotProduceVerifiedPrincipal() {
        WireMockServer as = new WireMockServer(options().dynamicPort());
        as.start();
        try {
            as.stubFor(post(urlEqualTo("/introspect"))
                .willReturn(aResponse()
                    .withHeader("Content-Type", "application/json")
                    .withFixedDelay(1_500)
                    .withBody("{\"active\":true}")));

            SimpleClientHttpRequestFactory http =
                    new SimpleClientHttpRequestFactory();
            http.setConnectTimeout(200);
            http.setReadTimeout(300);

            RestTemplate transport = new RestTemplate(http);
            OpaqueTokenIntrospector introspector =
                    SpringOpaqueTokenIntrospector
                        .withIntrospectionUri(as.baseUrl() + "/introspect")
                        .clientId("test-rs")
                        .clientSecret("test-only-secret")
                        .restOperations(transport)
                        .build();

            RuntimeException failure = assertThrows(
                    RuntimeException.class,
                    () -> introspector.introspect("opa_FAKE_TEST_TOKEN"));

            assertNotNull(failure);
            // Không có đường trả OAuth2AuthenticatedPrincipal thành công.
        }
        finally {
            as.stop();
        }
    }
}
```

**Scope and caveats:** This is an **HTTP client/introspector** integration test, using unencrypted HTTP to localhost for fault injection. Production must use properly configured HTTPS/TLS. `assertThrows(RuntimeException.class)` intentionally avoids hardcoding a concrete wrapper exception that may vary by version; **add assertions on error type/causal chain for your specific adapter** once dependency versions are pinned. The sample only tests **read timeout when the AS is slow**, and does not prove total deadline/connection-pool timeout or HTTP 503 responses at the Resource Server. Verify `restOperations(...)` behavior and builder APIs in the Spring Security version you use.

### Measuring elapsed time in tests

Measure `System.nanoTime()` before/after to verify **it did not take 1.5 seconds waiting for the AS** in the example, but avoid asserting razor-thin bounds like `elapsed < 301ms` that become flaky due to scheduling/GC/CI. You should:

- Use a **realistic upper bound** with enough slack, e.g., well below the AS delay.
- Have separate test pairs for **connect failures** and **response stalls**.
- Test **cleanup** as well, ensuring in-flight operations do not keep climbing across repeated requests.
- Do not rely solely on `Thread.sleep` to verify exact expiry/cache boundaries; use a fake clock for policy.

## 23. Unit Testing TTL/Deadlines with a Fake Clock

To test cache freshness, inject a clock rather than reading wall clock in multiple places and guessing the outcome.

### Bounded TTL calculation function

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public final class SafeIntrospectionCacheTtl {

    public static Duration positiveTtl(
            Instant now,
            Instant expiresAt,
            Duration localMax,
            Duration asMax,
            Duration revokeBudget,
            Duration safetyMargin) {

        Duration remaining =
                Duration.between(now, expiresAt.minus(safetyMargin));

        if (remaining.isNegative() || remaining.isZero()) {
            return Duration.ZERO;
        }

        return List.of(
                remaining, localMax, asMax, revokeBudget).stream()
                .min(Duration::compareTo)
                .orElse(Duration.ZERO);
    }
}
```

This is a **TTL calculation model for verified metadata**, assuming the input `Duration` values are configured **non-negative**, `expiresAt` comes from an authoritative source, and the response **does not include `no-store`**. Production needs to validate all durations/configurations and decide **not to cache** if expiration fields or contracts are missing.

### Boundary JUnit test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class SafeIntrospectionCacheTtlTest {

    @Test
    void ttlIsCappedByRevocationBudget() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = now.plusSeconds(60);

        Duration ttl = SafeIntrospectionCacheTtl.positiveTtl(
                now, exp,
                Duration.ofSeconds(30),
                Duration.ofSeconds(15),
                Duration.ofSeconds(10),
                Duration.ofSeconds(2));

        assertEquals(Duration.ofSeconds(10), ttl);
    }

    @Test
    void ttlBecomesZeroBeforeTokenExpiration() {
        Instant start = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = start.plusSeconds(60);

        Duration ttl = SafeIntrospectionCacheTtl.positiveTtl(
                start.plusSeconds(58),
                exp,
                Duration.ofSeconds(30),
                Duration.ofSeconds(15),
                Duration.ofSeconds(10),
                Duration.ofSeconds(2));

        assertEquals(Duration.ZERO, ttl);
    }
}
```

**Note:** `exp` in RFC 7662 is epoch seconds over HTTP; when Spring converts it into Java attributes, it may use `Instant` or another type. Policy code accepts normalized `Instant` values rather than blindly casting every `getAttribute("exp")` to `Long`.

### Fake monotonic clock for deadlines

For elapsed timeouts, a better test uses a **monotonic time source** or controllable scheduler to verify:

```text
start elapsed:         0ms
overall deadline:    900ms
connect phase ends:  150ms
remaining:           750ms
first attempt ends:  500ms
remaining:           400ms
retry backoff:        75ms
remaining:           325ms
second attempt must stop at or before 900ms
```

Do not call `Instant.now()` and `Thread.sleep(...)` across hundreds of unit tests; that is slow, flaky, and does not prove exact deadline invariants.

## 24. Testing Fail-Closed Behavior in Spring Resource Server

Spring Security Test's **MockMvc `opaqueToken()`** **fabricates a mock authentication** and usually **does not invoke HTTP introspection**. It is useful for testing scopes/Controllers, but **unsuitable for proving AS timeouts** on its own.

To test the real timeout path:

1. Enable `oauth2ResourceServer(...opaqueToken(...))` in the Spring test context.
2. Provide an `OpaqueTokenIntrospector` with HTTP client timeouts and a delayed fake AS.
3. Send `Authorization: Bearer opa_FAKE_TEST_TOKEN` via `MockMvc` or an HTTP test client.
4. Verify the fake AS receives a **form-urlencoded POST** with the test RS credentials, and its response is delayed.
5. Assert the **protected controller/service never executes**, writing no database records or events.
6. Assert **no successful `Authentication` is created** from the timeout error; the HTTP response conforms to the configured exception handling policy.
7. Also test an `active:false` (invalid token) response to prove this error **differs** from a timeout.

### HTTP statuses to verify in practice

```text
Case A:
  AS response HTTP 200 {"active":false}
  -> RS refuses token
  -> typically HTTP 401 with invalid_token challenge

Case B:
  AS stalls then transport timeout
  -> RS has no trusted active result
  -> RS refuses protected access
  -> HTTP status depends on actual framework/error handler

Case C:
  AS response HTTP 200 {"active":true}, correct aud/scope
  -> RS may authenticate
  -> object authorization still required
```

Do not write a test asserting `AS timeout -> always 503` without a custom handler. **The framework may map exceptions differently across versions.** The desired policy is: return no data, trigger no side effects, and return an error properly classified per the API contract.

## 25. Fault-Injection Matrix for Introspection

| ID | Simulated scenario | Security and resilience expectation |
|---|---|---|
| **T01** | AS responds `active:true` immediately. | Authentication succeeds if audience/scope/policy pass. |
| **T02** | AS returns `active:false` on time. | Token is rejected; no pointless retries. |
| **T03** | AS returns HTTP 200 `{"active":"true"}`. | Schema-invalid response, no authorization granted. |
| **T04** | AS DNS hostname fails to resolve. | Fail closed; never hang indefinitely. |
| **T05** | TCP connect is dropped/blackholed. | Connect/global deadline takes effect. |
| **T06** | TCP connection refused. | No authorization granted; classify as network error. |
| **T07** | TLS handshake hangs. | Deadline covers TLS, releases resources. |
| **T08** | Untrusted TLS certificate. | Never disable certificate validation to "fix" it. |
| **T09** | AS receives request but sends no first byte. | Response/read timeout, fail closed. |
| **T10** | AS sends one byte periodically, body never completes. | Total deadline/response size prevents indefinite hang. |
| **T11** | AS sends JSON missing `active`. | No valid principal created. |
| **T12** | AS returns HTTP 401/403 due to wrong RS credential. | Do not equate to Client token expired; alert configuration error. |
| **T13** | AS returns HTTP 429 + `Retry-After`. | Backoff/rate limit within budget, fail closed if out of time. |
| **T14** | AS returns HTTP 503, one retry configured. | Must not exceed deadline or trigger retry storm. |
| **T15** | Pool acquire queue is full. | Bounded wait, reject early, release threads. |
| **T16** | Circuit breaker OPEN. | Fail fast or valid cache, **never default allow**. |
| **T17** | HALF_OPEN with multiple competing probes. | Probe concurrency is bounded. |
| **T18** | Cache miss, AS outage. | Do not create fake cached principal. |
| **T19** | Cache hit within TTL, AS outage. | Only usable if policy/`no-store`/`exp` permit. |
| **T20** | Cache entry TTL expired, AS outage. | No unbounded stale-if-error; fail closed. |
| **T21** | Cache active, but token `exp` has passed. | No authorization granted. |
| **T22** | AS revokes token, RS node A/B caches differ. | Measure revoke→deny, meet SLA. |
| **T23** | AS replica slow to converge on revocation. | Protect per consistency/replication policy. |
| **T24** | Token active and unexpired, but wrong audience. | Reject; never skip audience check. |
| **T25** | Active token missing scope. | 403 authorization, no side effects. |
| **T26** | Token has right scope, but wrong owner/tenant. | BOLA/IDOR blocked. |
| **T27** | Multiple issuers, AS A token mistakenly sent to AS B. | Do not leak token/credentials, enforce proper routing. |
| **T28** | Gateway deadline shorter than RS and returns 504. | RS has its own deadline/cancellation, avoids zombie calls. |
| **T29** | Retries enabled simultaneously at Gateway, RS, AS. | Retry budget enforced, avoid multiplication. |
| **T30** | DPoP-bound token missing proof; AS timeout. | Never authorize using missing proof or stale principal. |
| **T31** | mTLS-bound token has wrong cert thumbprint. | Reject even if active metadata is cached. |
| **T32** | Request/trace logger records `Authorization` or introspection body. | Redaction; do not store credentials/PII. |
| **T33** | Token guessing at 1,000 requests/s hits RS. | Rate limit/bulkhead protects AS. |
| **T34** | RS restarts during AS outage. | Health/restart policy avoids restart storms. |
| **T35** | AS times out in only one region. | Circuit/cache/metrics isolated by failure domain. |
| **T36** | AS request completes after Client/Gateway timed out. | Do not write response to closed caller, release worker/socket. |

### Prioritizing high-consequence tests

If testing time is limited, you must test **T02, T05, T09, T10, T12, T16, T18, T20, T21, T22, T24, T26, and T28**. They catch **fail-open bugs, stale authentication, ineffective timeouts, credential confusion, and cascading resource exhaustion**.

## 26. Runbook When Introspection Timeouts Spike

When dashboards show p99 introspection climbing and timeout rates crossing thresholds, follow a security-preserving sequence:

### Step 1: Identify the failure domain

- Which AS/region is affected? Is it all services or just one RS?
- Is the failure at DNS, pool acquire, connect, TLS, read, or overall deadline?
- Is the AS normally returning `active:false` while the RS misinterprets it, or is it genuinely a `timeout`?
- Has the **cache miss** rate or token guessing spiked abnormally?
- Was there a recent deployment/secret rotation/TLS certificate/config change around the time of the incident?

### Step 2: Measure the dependency outage

- Are AS CPU/thread pools/DB connection pools overloaded?
- Token Store query latency, hot partitions, replica lag, and throttling?
- Network packet loss, connection resets, DNS failures, and routing?
- Have Gateway retries or circuit breakers tripped simultaneously?
- Is the RS experiencing long queue/pool acquire waits even before connecting to the AS?

### Step 3: Limit blast radius without loosening authentication

1. **Never disable token validation** or return a default authenticated principal.
2. Enable/keep **rate limits, bounded queues, and circuit breakers** per tested policy.
3. Only use **still-valid and permitted** cached metadata; never extend TTL past `exp` or the revocation SLA.
4. Consider **routing to a trusted, pre-configured AS replica/region**; never forward raw tokens to dynamic Client-supplied URLs.
5. Reduce retry amplification if signs show the AS is overloaded.
6. When needed, safely **throttle a portion of traffic** instead of letting requests through protected APIs.

### Step 4: Investigate and recover

- Inspect **token-free** trace/request IDs to analyze timing.
- Once the AS recovers, measure half-open/circuit close behavior and backlog drain.
- Re-test 401 invalid token, 403 insufficient scope, no-cache outage, and stale cache behavior.
- Verify tokens revoked during the outage are rejected after the freshness limit.
- Conduct a postmortem covering latency histograms, failed auth rates, TTLs, timeout budgets, and improvements.

**Never "temporarily fix" an incident by setting read timeouts to infinite** or replacing `active:false` with a principal marked successful. Those are security-semantic changes, not mere operational parameter tweaks.

## 27. Anti-Patterns and Security Consequences

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| No HTTP client timeouts configured. | Threads block indefinitely when AS hangs. | Finite connect/read/pool timeouts + total deadline. |
| Treating read timeout as total call timeout. | Slow streaming/queuing stretches past SLO. | Track total elapsed time and client cancellation. |
| Short Gateway timeout paired with very long RS timeout. | 504 spikes, RS zombie work/connection exhaustion. | Hierarchical deadlines and cleanup. |
| Spawning a new thread per timeout to call AS. | Thread storm, memory exhaustion. | HTTP transport timeouts, bounded pool/bulkhead. |
| Retrying all exceptions three times. | Amplifies AS outage, slows down Client. | Small selective retries within deadline, or zero retries. |
| Retrying `active:false`. | Unnecessary load, masks invalid-token errors. | Reject credential upon valid AS result. |
| Catching all exceptions and returning a fake principal. | **Fail open**, unknown/revoked tokens gain access. | Deny authorization when valid evidence is missing. |
| AS outage → always returning "token expired". | Client refresh storm, masks infrastructure fault. | Separate dependency errors from invalid tokens. |
| Assuming Spring always maps AS timeout to 503. | Broken HTTP contract/tests. | Custom handler and HTTP integration tests. |
| Circuit OPEN → allowing any token. | Mass authentication bypass. | Fail fast closed or valid permitted cache. |
| Caching active without TTL/`exp`. | Expired/revoked tokens stay active at RS. | Bounded TTL, invalidation, and `no-store` compliance. |
| Infinite stale-while-error. | Invalidates revoke/expiry SLAs. | Never use past validity window. |
| Sharing cached metadata across all audiences/tenants. | Cross-service/cross-tenant privilege escalation. | Namespaced cache keys and per-route validation. |
| Checking `active:true` without checking audience. | Tokens from another API accepted in the wrong place. | Exact audience/issuer policy. |
| Using `sub`/scope from Client-supplied HTTP headers. | Identity/permission spoofing. | Metadata from trusted introspection. |
| AS timeout → disabling DPoP/mTLS checks. | Sender-bound tokens get downgraded. | Independent proof/cert validation. |
| Letting Client choose the introspection URI. | SSRF, raw token sent to attacker. | Static allowlisted trusted AS routing. |
| Logging raw tokens to debug timeouts. | Credential leakage in telemetry. | Request IDs, outcome codes, and redacted logs. |
| Metric labels containing user/token/request ID. | Cardinality explosion + privacy leak. | Low-cardinality labels. |
| Only unit testing fake principals, skipping HTTP AS. | Blind to DNS/TLS/read/pool errors. | HTTP mock server + fault injection. |
| Treating a cache hit as a fresh introspection. | Wrong age/revocation metrics. | Keep `lastVerifiedAt` and `cacheValidUntil` separate. |
| Skipping object-level authorization when AS is slow. | BOLA/IDOR even when token is valid. | Scope + tenant + owner checks always run. |

## 28. Production Checklist for Introspection Timeouts

1. **Define semantics**: a timeout means **no valid active decision**, distinct from `active:false` and missing scope.
2. **Select trusted AS/introspection endpoints** via configuration, HTTPS, and dedicated Resource Server credentials.
3. **Enforce a total introspection deadline**, not just connect/read timeouts.
4. **Bound per-stage timeouts**: DNS/pool/connect/TLS/write/first-byte/read as supported by the HTTP client.
5. **Set RS deadlines smaller than Gateway/Client** and reserve budget for business/authorization logic.
6. **Ensure cancellation/cleanup**, verifying threads/connection pools do not accumulate after timeouts.
7. **Bound retries**, use backoff/jitter within budget, and never retry inactive or policy-rejected tokens.
8. **Use bounded bulkheads, pools, and queues** to defend against token guessing and AS overload.
9. **Never fail open on circuit breakers**; only fail fast or use policy-valid non-expired cache.
10. **Caching must obey `no-store`, `exp`, and revocation freshness SLAs**, without infinite stale-while-error.
11. **Distinguish HTTP 401/403/503/504** by error class and actual framework/config behavior; do not falsely assume default mappings.
12. **Audience/issuer/scope/tenant/object authorization** must be enforced even when introspection/cache succeeds.
13. **Sender-bound tokens require DPoP/mTLS proof checks**, not just reading `cnf` from metadata.
14. **p50/p95/p99 metrics**, stage-level timeouts, in-flight counts, pool wait, cache age, and circuit state sufficient for debugging.
15. **Never log raw tokens, RS secrets, or PII**, and never put them in metric labels or tracing baggage.
16. **Run HTTP integration and chaos tests**: DNS/connect/read/TLS, partial responses, AS 429/5xx, invalid `active`, gateway timeout, and stale cache.
17. **Verify no side effects when auth fails**, rather than only checking response status.
18. **Maintain runbooks, alerts, and postmortems** for AS outages, revocation SLAs, and credential/TLS rollovers.

### Self-check questions

**1. Does an AS timeout mean the token is expired or revoked?**  
No. A timeout means the RS did not receive a trustworthy decision within the time limit. Access must be denied without valid evidence, yet you cannot conclude why the token would be inactive.

**2. Do `connectTimeout=200ms` and `readTimeout=500ms` guarantee every introspection finishes within 700ms?**  
No. Pool queues, DNS, TLS, chunked responses, retries, and library semantics can lengthen total duration. An enforced and tested **total deadline** is required.

**3. If the AS has an outage and the circuit breaker opens, can a default authenticated principal be returned?**  
No. Only use verified metadata from a policy-valid non-expired cache if available; otherwise fail closed.

**4. Why can a cached `active:true` token still be insufficient to access an order?**  
Because the token may have the wrong audience/scope, belong to another tenant, lack object ownership, or lack DPoP/mTLS proof—plus the risk of revocation within the cache window.

**5. Does retrying twice after a timeout always improve the system?**  
No. It can multiply AS load right when the AS is overloaded and exceed the request deadline. Use selective retries within budget or choose zero retries.

**6. Is an AS returning HTTP 200 with `{"active":false}` an AS outage?**  
No. That is a valid introspection response indicating the token is inactive. The token is rejected and normally should not be retried.

**7. Why distinguish a Gateway 504 from a Resource Server 503?**  
504 can occur when the Gateway waits too long on upstream; 503 can be an intentional RS response when a dependency is unavailable under a custom contract. They originate at different layers and do not directly mean the token is invalid.

**8. Does a test using Spring Security's `opaqueToken()` in MockMvc prove HTTP introspection timeouts?**  
No. It constructs an authentication fixture and typically bypasses the HTTP AS; a fake introspection server and real filter/transport tests are needed.

**9. Does a timeout cause `@PreAuthorize` to skip scope checks?**  
It should not. If authentication fails, the protected method never runs; if a permitted valid cache entry is used, method authorization still checks scope, tenant, and object as usual.

**10. What is the "right" timeout value?**  
There is no universal number for all AS/regions/traffic. Choose from the **API SLO**, high-percentile latency, network/pool/AS capacity, retry policy, and revocation budget; then verify via fault injection.

**Key takeaway:** **An introspection timeout is a waiting boundary for credential verification, not a substitute for the Authorization Server's `active` decision**. A secure Resource Server requires **both a total deadline and per-stage timeouts, fail-closed handling, budgeted retries, bounded concurrency/circuit breakers, controlled cache freshness, metrics, and chaos tests**. When the AS is slow or unavailable, the system may **degrade its ability to serve protected requests**, but **must never lower authentication standards**. Permitted operations must still satisfy **audience, scope, expiration, revocation, and object authorization**, along with sender binding where applicable.

### Official references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — OpaqueTokenAuthenticationProvider](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html)
- [Spring Framework — SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html)
- [Spring Framework — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html)
- [Spring Security — Opaque Token Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
