# Connection Timeout

**Connection timeout** is the time limit that a **Resource Server (RS)** HTTP client allocates for **establishing a connection to the Authorization Server (AS)** or to an intermediate proxy, depending on the HTTP transport. When a connection is not established within the limit, the client must abort or report an error instead of hanging indefinitely. For **opaque access tokens**, this is an especially critical component because the RS typically must call **token introspection per RFC 7662** before trusting that the token is still valid.

This lesson covers **"Connection timeout"** in the **Remote call resilience** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module scope is understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, Resource Server validity verification via introspection, managing scope/audience/lifetime/revocation/caching, and designing safe resilience.

> **Safety invariant:** **A connection timeout does not prove a token is invalid, expired, or revoked; it only means the RS has not yet received a trustworthy verification result.** Without a cached verified result that is still within its validity period and permitted by policy, the RS **must not grant `Authentication` or `SCOPE_...`, must not return a fake `active:true`, and must not enable `permitAll()` to bypass an AS outage.**

Examples focus on Spring Boot, Spring Security Servlet `OpaqueTokenIntrospector`, and HTTP clients; there is a separate section for WebFlux. Snippets with time parameters are **illustrative values**, not SLOs or universal recommendations for every system. HTTP client APIs and timeout configurations vary across Spring Boot, Spring Security, Spring Framework, and transport backends: check your actual version.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately describe **TCP connect timeout** within the Bearer token → introspection → authorization chain.
2. Distinguish **DNS resolution, pool-acquisition, TCP connect, proxy connect, TLS handshake, read/response, and overall deadline**.
3. Understand that `connectTimeout` does not automatically bound an entire HTTP call.
4. Compute timeout budgets from API latency SLOs and downstream dependency chains.
5. Configure the HTTP client used inside `OpaqueTokenIntrospector` instead of assuming Spring Boot properties automatically cover every timeout type.
6. Interpret `connect timed out`, `connection refused`, `unknown host`, and `read timed out` without misattributing the cause to the access token.
7. Design fail-closed policies, bounded retries, concurrency/bulkhead limits, and safe circuit breakers.
8. Understand the trade-off between caching introspection and revocation detection latency.
9. Write tests simulating an unreachable AS, slow server, exhausted pool, and HTTP AS responses returning `active:false`.
10. Build observability without exposing raw Bearer tokens or RS credentials.

## 2. Call Path from Resource Server to Authorization Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Bearer Filter
    participant I as OpaqueTokenIntrospector
    participant N as DNS / Proxy / TCP / TLS
    participant A as Authorization Server
    participant R as HTTP Authorization & Domain ACL
    C->>F: GET /api/orders/42, Bearer T
    F->>I: introspect(T)
    I->>N: Lookup AS, acquire socket, connect, TLS
    alt Connect successful
        N->>A: Authenticated POST /introspect(token=T)
        A-->>I: active:true/false + metadata
        I-->>F: Valid principal or token invalid
        F->>R: Verify scope, audience, tenant, ACL
        R-->>C: Authorized data / deny
    else Connection cannot be established before deadline
        N--xI: Connect timeout / transport exception
        I--xF: Introspection unavailable (no verified token state)
        F-->>C: Deny/fail closed; dependency status by policy
    end
```

This is a **flow model**, not a guarantee of the specific HTTP status or exception class that every Spring version must return. When the RS receives no Bearer token, the Bearer filter typically does not call introspection; that case is a **missing credential**, not a connection timeout.

### Two distinct credentials

- **Client → RS**: the access token (opaque Bearer credential).
- **RS → AS**: the token in the `token` parameter of the introspection POST; the RS must also authenticate to the AS using **client secret, mTLS, or another credential per contract**.

On timeout, **both the queried token and the RS credential must be protected in logs/traces**. Never print the entire request just for debugging.

## 3. Where Does Connection Establishment Occur in an HTTP Call?

An introspection request is not just a single "network call" step:

```text
[Application request arrives]
   |
   +-- Bearer token extraction
   |
   +-- Cache lookup (if configured) ----- cache hit? --> Verify TTL/policy
   |
   +-- Acquire connection from client pool (if pooled transport)
   |
   +-- Resolve AS hostname via DNS (if needed)
   |
   +-- Establish TCP connection to AS or proxy
   |
   +-- Negotiate TLS / validate certificate and hostname
   |
   +-- Write HTTP POST headers + form body
   |
   +-- Wait for AS first response byte / headers / body
   |
   +-- Parse RFC 7662 JSON, active, claims and policy
   |
   +-- Spring Security authentication / scope authorization
   |
   +-- Controller / domain authorization
```

**Connection timeout**, in its common meaning, focuses on **a new TCP connection**. Depending on the HTTP client, **DNS, pool acquisition, and TLS handshake** may or may not fall within the same budget. Never trust a property name without testing the behavior of your actual transport.

### The keep-alive trap

When an HTTP client **reuses an already-open connection**, the step of creating a new TCP connection does not occur. In that case, **connect timeout does not protect against an AS that is slow to read/respond**; read/response timeouts and an overall deadline are still required.

## 4. Table Distinguishing Types of Timeouts

| Limit type | Measured from where to where | Typical error/symptom | May the token be concluded inactive? |
|---|---|---|---|
| **DNS lookup** | Resolving hostname to IP | `UnknownHostException`, DNS delay | **No** |
| **Pool acquisition** | Waiting for an idle connection in the pool | Pending connection acquisition timeout | **No** |
| **TCP connect** | Starting connection to IP:port until TCP is established | `ConnectException: timed out`, `SocketTimeoutException` depending on client | **No** |
| **Proxy CONNECT** | Creating a tunnel through a proxy to the AS | Proxy timeout/407/5xx | **No** |
| **TLS handshake** | Negotiating TLS, verifying cert/hostname | Handshake timeout, `SSLHandshakeException` | **No** |
| **Write timeout** | Sending headers/body to peer | Write stall/timeout on supporting transports | **No** |
| **Read/response timeout** | Waiting for response or data after connecting | `SocketTimeoutException: Read timed out` | **No** |
| **Total deadline** | Bounding every step belonging to the operation per policy | Overall timeout/cancellation | **No** |
| **Idle connection TTL** | How long a pooled connection is kept | Connection close/re-establish | Not directly |
| **Positive introspection cache TTL** | How long `active:true` metadata is used | Stale auth/revocation window if too long | Not a transport timeout |

**Do not conflate** socket timeout, TCP connect timeout, HTTP request deadline, and token `exp`. They belong to **four different dimensions**: network transport, request operation, OAuth credential state, and cache policy.

## 5. Connect Timeout Does Not Cover Every Phase

Suppose the configuration is:

```text
connect_timeout = 400 ms
read_timeout    = 1,200 ms
```

You cannot conclude that HTTP introspection is guaranteed to finish within **1,600 ms**:

- DNS may take separate time.
- Waiting for the connection pool may have a different budget.
- Proxy or TLS handshake may exceed separately.
- Some read timeouts are **timeouts between reads**, not total response body duration.
- Retries can create multiple attempts, each with its own timeout.
- An HTTP stack may have redirects/connection resets/IPv6 fallback mechanisms that change total duration.
- Thread scheduling/GC/backpressure can increase end-to-end elapsed time.
- A server slowly sending chunks of data still keeps the socket "making progress", yet total request time drags on without an overall deadline.

### Simple model

```text
total_introspection_latency ≈
  pool_wait + dns +
  connect + tls_handshake +
  request_write + response_wait + response_read +
  retries/backoff + application_overhead
```

The `≈` sign is only a directional model. Parts may overlap or not occur (e.g., reused connection); it depends on the HTTP backend.

**If an API has a 400 ms latency SLO, setting `connectTimeout=5s` already contradicts the budget**, even if the read timeout is low.

## 6. Connection Timeout Differs from "Connection Refused"

These two errors are often lumped together:

**Connection refused quickly:**

```text
java.net.ConnectException: Connection refused
```

The application reached the IP:port, but the destination/middlebox returned a reset/refusal or no listener exists; it did not necessarily wait out the connect timeout. Check the AS listener, port, pod readiness, firewall/reset, and route.

**Connection did not complete within the wait limit:**

```text
java.net.SocketTimeoutException: Connect timed out
```

SYN packets may be dropped, or there may be packet loss, firewall drops, a dead endpoint, routing issues, proxy tunnel failures, or a network blackhole. Do not assert the root cause from the exception message alone.

**Host failed to resolve:**

```text
java.net.UnknownHostException: auth.example.com
```

This is a DNS name resolution failure, not the AS returning `active:false`.

### The only certain conclusion for authentication

There is no **verified introspection response**. Do not create an `OAuth2AuthenticatedPrincipal` with `SCOPE_orders:read` from an exception.

## 7. Connection Timeout Is Not OAuth `active:false`

**Standard AS response for an inactive token:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Per **RFC 7662**, the AS received and processed an authenticated introspection query and concluded the token is inactive or chose not to disclose specific status to the RS. In this case the RS **denies authorization**, typically treating the credential as invalid.

**On connection timeout:**

```text
HTTP client -> AS: không thiết lập được kết nối trước deadline
HTTP response: KHÔNG CÓ
OAuth body: KHÔNG CÓ
Token active state: UNKNOWN
```

**Do not do this:**

```java
// SAI: biến lỗi transport thành kết luận OAuth không có bằng chứng.
catch (ResourceAccessException ex) {
    return principalWithReadScope();
}
```

Nor should every timeout mean "user session expired, force re-login"; the client cannot fix the RS→AS connection by refreshing the token.

## 8. Comparing Opaque Tokens and JWTs When the AS Is Unreachable

| Factor | Opaque access token + RFC 7662 | Self-contained JWT with valid trust keys |
|---|---|---|
| Source of status verification | AS remote call or verified cache | JWT signature/claims validated locally |
| Connect timeout to introspection endpoint | Can render the request unauthenticated | Typically does not occur on every request |
| Revocation | AS can know in near real time; cache has lag | Often requires additional mechanisms to detect early revocation |
| When AS is unavailable | Use only unexpired verified cache if policy allows; otherwise fail closed | Can still validate JWT offline per keys/claims/policy |
| Scope/audience | From introspection + RS enforcement | From validated JWT + RS enforcement |
| Token string looks like a JWT | Does not change mechanism if RS chose introspection | Requires `JwtDecoder` and a specific trust profile |

An opaque token **has no structure that the client/RS must decode on its own**. Never "try parsing as JWT" as a fallback on AS timeout unless there is **an explicitly specified token verification method** with issuer/audience/trust keys and an approved architectural decision. An unexpected fallback can become an authentication bypass.

## 9. Why Do Overly Long Timeouts Easily Cause Unavailability?

Suppose Resource Server throughput is `λ=1000 req/s` and 25% of requests require a new introspection. If the AS network is unreachable and each call holds a servlet worker for an average of `W=10s`:

```text
new introspection attempts per second = 1000 × 0.25 = 250 /s
approximate in-flight blocked calls     = 250 × 10 = 2,500
```

Approximate formula per **Little's Law: L ≈ λ × W** under steady-state conditions. In practice, servers have thread/pool limits and queues, so the system can overload even sooner.

Reducing connect timeout is only **one measure**:

- Limit concurrent requests to the AS.
- Enable rate limiting/backpressure against callers sending many distinct tokens.
- Configure pool wait timeout, response timeout, and overall deadline.
- Consider caching verified metadata with a conservative TTL.
- Use a retry budget/circuit breaker to curb retry storms.
- Scale the AS and inspect network topology/availability zones.

**Do not pick an overly low `connectTimeout` just so every request fails as fast as possible.** Setting it too low on a real network with jitter can cause authentication failures to spike.

## 10. Spring Security's Default Timeouts Should Not Be Assumed Immutable

The **Spring Security 6.5** documentation describes defaults of **30 seconds each for connection timeout and socket/read timeout** when interacting with the AS, and allows replacing them with a custom `RestOperations`. However:

- Defaults can differ when you provide your own HTTP client.
- Spring Security 7.x provides `RestClientOpaqueTokenIntrospector` with a different client mechanism.
- Spring Boot/Spring Framework request factories may select a backend based on the classpath.
- Pool/proxy/DNS/TLS have independent timeouts.
- Application config can override defaults via beans or DSL.

**Therefore, measure actual timeouts through tests and observe network latency**, rather than assuming "Spring always times out in 30 seconds" across every version.

### Configuration with only endpoint/credentials

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${RS_INTROSPECTION_SECRET}
```

The properties above **do not independently specify a connect timeout**. If you need timeout control, configure the HTTP client actually used by `OpaqueTokenIntrospector`. Do not instantiate a `RestTemplate` with timeouts and leave it unused outside the bean graph.

## 11. `OpaqueTokenIntrospector` Is the Boundary to Configure

Spring Security interface:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

A simplified interface for illustration, not a class to re-declare yourself. The introspection step must:

1. Call the trusted HTTPS AS endpoint, authenticating the RS caller.
2. Send the token per RFC 7662; the endpoint accepts `application/x-www-form-urlencoded` `token`.
3. Receive the HTTP response and validate the `active` schema.
4. If `active:false`, do not create an authenticated principal.
5. If `active:true`, extract verified metadata and apply issuer/audience/expiry/tenant policies.
6. On connection error or untrustworthy response, **throw an error and deny access**.

### Custom bean configuration

```java
@Bean
OpaqueTokenIntrospector introspector(
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
    String uri,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
    String clientId,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
    String clientSecret
) {
    return SpringOpaqueTokenIntrospector
        .withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();
}
```

The builder above is the **standard introspector** pattern, **not yet demonstrating custom timeout settings**. To enforce deterministic timeouts, you must supply a custom HTTP transport or the configuration API of the corresponding version.

## 12. Spring Security 6.5/7.0: `RestOperations` + Controlled Timeouts

One approach following Spring Security **6.5/7.0** APIs is creating a `RestTemplate` with a request factory configured with connect/read timeouts and Basic authentication for the RS, then passing it to the **`SpringOpaqueTokenIntrospector(String, RestOperations)`** constructor.

Example for **Spring Framework 6.1+ and Spring Security versions supporting this constructor**:

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class IntrospectionTransportConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${security.introspection.uri}") String uri,
        @Value("${security.introspection.client-id}") String clientId,
        @Value("${security.introspection.client-secret}") String clientSecret
    ) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofMillis(500));
        factory.setReadTimeout(Duration.ofSeconds(2));

        var rest = new RestTemplate(factory);
        rest.getInterceptors().add((request, body, execution) -> {
            request.getHeaders().setBasicAuth(
                clientId, clientSecret, StandardCharsets.UTF_8
            );
            return execution.execute(request, body);
        });

        return new SpringOpaqueTokenIntrospector(uri, rest);
    }
}
```

Application configuration:

```yaml
security:
  introspection:
    uri: https://auth.example.com/oauth2/introspect
    client-id: orders-rs
    client-secret: ${RS_INTROSPECTION_SECRET}
```

### What is demonstrated

- `SimpleClientHttpRequestFactory` bounds **TCP connect** and **socket read** to the extent the transport supports.
- `RestTemplate` serves as the `RestOperations` used by `SpringOpaqueTokenIntrospector`.
- The interceptor sets **HTTP Basic** for the **RS client credentials**, not using the incoming Bearer token as the Basic secret.
- `SpringOpaqueTokenIntrospector` builds the introspection request and parses `active`.
- The bean plugs into the Resource Server pipeline if Spring Security config uses it.

### Things to review before production

- `setConnectTimeout(Duration)` and `setReadTimeout(Duration)` depend on Spring Framework version; older versions take integer milliseconds.
- `SimpleClientHttpRequestFactory` uses JDK `HttpURLConnection`, not equivalent to a client with full pooling/per-stage timeouts. It does not provide all pooling/TLS/total-deadline features needed for high-load applications.
- **This connect timeout setting does not reliably cover DNS or SSL handshake.** Verify behavior via network tests.
- `RestOperations` must handle AS authentication itself. If using mTLS/`private_key_jwt`, **do not default to Basic**: choose the authentication method matching the contract.
- Validate a fixed/HTTPS `uri`, TLS trust/hostname; never disable certificate verification.
- Do not allow `RestTemplate` to automatically redirect Basic headers/tokens to untrusted hosts. Check the transport redirect policy.
- `SecurityFilterChain` config must enable `opaqueToken` and actually use this bean; multiple beans require explicit qualifiers/DSL.
- Never log `clientSecret`, tokens, or request/response bodies.

**The numbers 500 ms/2s are illustrative only**. Real values must come from network baselines and deadline SLOs.

## 13. HTTP Connection with `RestTemplateBuilder` in Boot

Spring Security 6.5 docs also show creating `RestOperations` from `RestTemplateBuilder` with Basic authentication and connect/read timeouts, then passing it to the introspector. Brief configuration example:

```java
// Minh họa cho Boot API có setConnectTimeout/setReadTimeout.
// Kiểm tra exact RestTemplateBuilder methods của Boot đang dùng.
@Bean
OpaqueTokenIntrospector introspector(
    RestTemplateBuilder builder,
    OAuth2ResourceServerProperties props
) {
    var opaque = props.getOpaquetoken();

    var rest = builder
        .basicAuthentication(opaque.getClientId(), opaque.getClientSecret())
        .setConnectTimeout(Duration.ofMillis(500))
        .setReadTimeout(Duration.ofSeconds(2))
        .build();

    return new SpringOpaqueTokenIntrospector(
        opaque.getIntrospectionUri(), rest
    );
}
```

Imports for `RestTemplateBuilder` and `OAuth2ResourceServerProperties` must be chosen according to your actual Spring Boot version; some builder APIs may be renamed across major version upgrades. This snippet is **an alternative variant** to Section 12—do not register both `OpaqueTokenIntrospector` beans simultaneously and expect the framework to guess right.

### Important precedence

| Approach | Result |
|---|---|
| Only `spring.security.oauth2.resourceserver.opaquetoken` | Boot creates a default introspector when conditions match |
| Defining `@Bean OpaqueTokenIntrospector` | Can replace Boot's default introspector |
| Chain specifies `.opaqueToken(opaque -> opaque.introspector(X))` | Chain uses **X directly** |
| Multiple introspector beans exist | Use `@Qualifier`/explicit DSL to avoid ambiguous selection |
| Creating a `RestTemplate` not passed into the introspector | **No guarantee** those timeouts are used |

**Integration tests must confirm that real introspection requests use the configured transport**. Do not just assert the bean exists.

## 14. Spring Security 7.1+: `RestClientOpaqueTokenIntrospector`

Spring Security 7.1 introduces **`RestClientOpaqueTokenIntrospector`**. Javadoc confirms the constructor:

```java
RestClientOpaqueTokenIntrospector(
    String introspectionUri,
    RestClient restClient
)
```

and explicitly states **the passed `RestClient` must handle client authentication itself** when calling introspection.

Configuration pattern:

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Bean
OpaqueTokenIntrospector introspectorWithRestClient(
    IntrospectionSettings cfg
) {
    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(cfg.connectTimeout());
    factory.setReadTimeout(cfg.readTimeout());

    RestClient http = RestClient.builder()
        .requestFactory(factory)
        .defaultHeaders(headers -> headers.setBasicAuth(
            cfg.clientId(), cfg.clientSecret(), StandardCharsets.UTF_8
        ))
        .build();

    return new RestClientOpaqueTokenIntrospector(
        cfg.introspectionUri().toString(), http
    );
}
```

`IntrospectionSettings` is a **hypothetical typed configuration class**, which must be defined and bound (URI, client ID, secret, timeouts) via `@ConfigurationProperties`. This snippet is an **alternative** to Sections 12–13. Use it only with Spring Security **7.1+**; do not copy into versions lacking the class.

### Why must you still verify the request factory?

`RestClient` can pick a backend based on the classpath (Apache HttpClient, JDK HttpClient, Jetty...), so **timeout behavior cannot be inferred from the name `RestClient`**. The pattern above **explicitly sets a request factory** to illustrate connect/read limits, though production may need a pooled client with separate pool-acquisition, connection TTL, and overall deadline settings.

## 15. `SecurityFilterChain` Must Use the Right Introspector

An explicit filter chain configuration:

```java
import static org.springframework.http.HttpMethod.GET;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

**Meaning:**

- Requests missing a Bearer token typically do not need an introspection connection.
- When a Bearer token is present, the RS uses the `introspector` bean with configured timeouts.
- Only when the AS confirms `active:true` are principal/authorities established.
- HTTP `hasAuthority("SCOPE_orders:read")` is only coarse-grained authorization: issuer/audience/tenant/object ACLs must still be checked.
- If introspection connection fails, the business handler **must not run**.
- Never configure a fallback `permitAll()` route just because the AS failed.

**Do not assume `@Bean` automatically guarantees every route uses the right HTTP client.** Test multiple `SecurityFilterChain`s, `@Order`, `securityMatcher`, multiple introspectors, and custom DSL overrides.

## 16. Deriving Deadlines from API Latency SLOs Instead of Arbitrary Numbers

An API with a 600 ms p99 end-to-end SLO **should not** spend 500 ms on connect and then 2 seconds on read without a global cap; authentication alone would violate the SLO.

### Illustrative budget breakdown

```text
API request target:                  600 ms
HTTP edge + filters + dispatch:       30 ms
Introspection allowed total budget:  160 ms
  - DNS/pool/connect/TLS budget:       80 ms
  - HTTP response and parse budget:    60 ms
  - scheduling/variance margin:        20 ms
Domain service + DB:                 300 ms
Response serialization/network:       60 ms
Safety margin:                        50 ms
TOTAL:                               600 ms
```

**These are illustrative numbers, not production config**. For cross-region setups or high-latency AS instances, a 160 ms budget may be too tight. Base choices on:

1. RS→AS latency distribution by region/AZ, network path, and peak load.
2. Ratio of keep-alive reuse vs. cold connections.
3. DNS/proxy/TLS handshake p95/p99.
4. API SLO and other service dependencies.
5. Rate of false authentication unavailability from overly tight timeouts.
6. Security requirements on revocation/caching.

### Rule

**The total introspection deadline must be a finite budget**, and all sub-timeouts + retries must not bypass that budget.

If you pick a 250 ms connect timeout while remaining end-to-end budget is only 90 ms, **a new request should stop after ≤90 ms per the policy deadline**, rather than waiting the full 250 ms just because of a static property.

## 17. Relationship Between Per-Attempt Timeouts and Overall Deadlines

Suppose there are at most 2 attempts:

```text
connect timeout per attempt = 300 ms
read timeout per attempt    = 700 ms
retry backoff               = 100 ms
maximum retry attempts      = 2
```

A simple upper bound **ignoring DNS/TLS/queuing** is:

```text
worst_case ≈ 2 × (300 + 700) + 100 = 2,100 ms
```

This **does not** guarantee ≤2.1 s in reality, because there are phases outside those timeouts and some timeouts only bound waiting between reads.

### Using an overall deadline

```text
deadline_at = monotonic_now() + request_budget

attempt 1:
  remaining = deadline_at - now()
  use min(configured per-stage timeouts, remaining)
  if verified active/inactive -> finish
  if transient connection error -> maybe retry only if budget remains

attempt 2:
  check remaining BEFORE connect
  if no remaining -> fail closed (unknown)
```

Illustrative pseudocode; requires an HTTP client with proper **call timeout/cancellation**. A `Future.get(timeout)` on another thread **does not guarantee canceling the socket/network operation** unless the transport supports cancellation. Do not use an unbounded thread pool to wrap blocking HTTP calls in a superficial timeout.

## 18. Pool Connection Timeout Is Not TCP Connect Timeout

When using Apache HttpClient/Netty/connection pools:

```text
request -> wait for idle connection slot
            ├── pool exhausted: acquisition timeout
            └── slot available
                    ├── connection reused: skip TCP handshake
                    └── new connection: connect timeout applies
```

**Pool acquisition timeouts** occur when there are too many concurrent requests, connection leaks, or too small a pool size. A low TCP connect timeout does not solve queuing inside the pool.

### Limits to consider

| Limit | Purpose |
|---|---|
| `max_connections_total` | Prevent the HTTP client from opening unbounded sockets |
| `max_connections_per_route` | Limit connections to the AS endpoint/host |
| `pending_acquire_timeout` | Avoid hanging long waiting for an idle connection |
| `connect_timeout` | Limit establishing a new TCP connection |
| `response_timeout` | Limit waiting for server/data |
| `connection_idle_ttl` | Reduce reuse of stale connections |
| `request_total_deadline` | Force the entire call to finish within budget |

**Do not copy an arbitrary Apache HttpClient builder snippet**: timeout/connect/lease API names change across HttpClient 4.x/5.x minor versions. Pick one client backend, check the Javadoc for your project's version, and test the exact timeouts configured.

### Security implication

Pool exhaustion caused by a token flood can impact **every legitimate request**. Rate limits and concurrency caps placed in front of the dependency prevent resource exhaustion; however, "no connections left" must never be treated as the token being active.

## 19. DNS Lookup: A Blind Spot When Setting Only Connect Timeout

An FQDN like `auth.example.com` requires DNS resolution. Across different HTTP clients:

- A new connection may need a DNS lookup before connecting.
- DNS may cache results at the JVM/OS/resolver level.
- Results may include multiple IPv4/IPv6 addresses.
- The DNS server may time out or return NXDOMAIN.
- The HTTP client may try multiple IPs/routes.
- A proxy may perform DNS resolution instead of the RS.

**Some JVM/network APIs do not bound the entire DNS lookup with the TCP connect timeout.**

### Diagnostic observations

```text
AS hostname: auth.example.com
DNS success rate: ?
DNS lookup p99: ?
Resolved IP family/address: ?
Connection attempt target: ?
TCP connect p99: ?
```

Do not include detailed IP lists in public error bodies; internal telemetry must obey policies on infrastructure details.

### Actions

- Use a stable DNS resolver with an SLO.
- Control cache TTL and IP-change rules; do not hardcode static AS IP addresses and forget certificates/SNI.
- Prefer a region-local AS endpoint when the contract permits.
- On DNS failure: **unknown validation**, fail closed; do not retry lookups indefinitely.
- Test stale DNS/wrong resolution/IPv6 blackholes separately from TCP connect timeouts.

## 20. TLS Handshake and Hostname Verification

After the TCP connection is established, AS introspection over HTTPS must still complete the TLS handshake.

Common errors:

| Error | Likely cause | Action |
|---|---|---|
| TLS handshake timed out | AS/proxy not responding to TLS or packet loss | Check network, TLS latency budget |
| `SSLHandshakeException` | Certificate/trust, protocol, or client cert | Fix trust store/cert/AS config |
| Hostname mismatch | Cert does not match FQDN | Fix certificate/URI/SNI |
| mTLS client cert expired | RS no longer holds valid credentials | Rotate credential per AS contract |
| HTTP 401 from introspection endpoint | AS rejects RS caller credentials | Do not infer user token expired |

**Never use insecure `trustAllCertificates` or disable hostname verification** to "fix" connection timeouts/SSL errors. That is a path to leaking **incoming Bearer tokens and RS introspection credentials**.

### Boundary controls

- The HTTPS client must verify both **certificate chain and hostname**.
- Fix the endpoint via trusted configuration; never take the introspection URI from a token/header.
- Configure a TLS handshake timeout if supported by the backend, along with an overall deadline.
- Restrict redirects/credential forwarding to unfamiliar hosts.
- If the AS uses mTLS, manage the RS's own keys/certs separately.
- Any TLS error must **never create an `OAuth2AuthenticatedPrincipal`**.

## 21. HTTP Read Timeout Differs from Slow AS Token Processing

If TCP/TLS succeeds, the AS may take time reading the token store, checking revocation, or emitting a response. When the response/read timeout is exceeded:

```text
TCP connected:       yes
TLS established:     yes
HTTP POST sent:      yes
AS response received: no, or incomplete
Result:              unknown
```

**Do not call this a connect timeout** in monitoring. The bottleneck may be the AS database/query, overloaded worker threads, response network, or HTTP proxy.

### Classification

- `connect_timeout`: failure to establish a connection.
- `read_timeout`: waiting for data on an already-open connection.
- `total_deadline_exceeded`: total authentication time exceeded budget.
- `as_http_5xx`: AS returned a server error response; not synonymous with timeout.
- `as_http_401`: introspection caller authentication failure, not an invalid user token.
- `token_inactive`: AS returned `200 {"active":false}` per RFC 7662.

All of these may result in the request **not being authorized**, but they require **different metrics and runbooks**.

## 22. HTTP Response Errors and OAuth Token State

Per RFC 7662, a permitted introspection call may succeed with:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": true, "scope": "orders:read", "aud": "orders-api"}
```

or:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Whereas:

```http
HTTP/1.1 401 Unauthorized
```

**at the AS introspection endpoint** may be an error with the **RS credentials for calling the AS**; you must not conclude the client's access token is inactive.

| RS → AS outcome | Token state known by RS? | RS action |
|---|---|---|
| AS 200, `active:true`, metadata meets contract | Verified active | Proceed to scope/domain authorization |
| AS 200, `active:false` | Verified inactive | Deny authorization |
| TCP connect timeout | **Unknown** | Fail closed, dependency classification |
| DNS error | Unknown | Fail closed |
| TLS error | Unknown | Fail closed |
| HTTP read timeout | Unknown | Fail closed |
| HTTP 401 wrong RS credential | Unknown regarding caller token | Fix RS/AS client authentication |
| HTTP 429/5xx | Unknown | Throttle/retry budget, deny authorization |
| Malformed `active`/JSON | No trustworthy conclusion | Reject, protocol error |

**`active:false` is OAuth data provided by the AS; a connection timeout is a transport error carrying no OAuth data.** This is the most important semantic boundary of the lesson.

## 23. Connection Timeout and Client-Facing HTTP Response: 401 or 503?

A client request to the RS may receive:

- **401 Unauthorized** for missing Bearer credentials.
- **401 `invalid_token`** when the AS confirms the token is inactive.
- **403 Forbidden** when the token is active but lacks scope/ACL.
- **503 Service Unavailable** (if custom error mapping is designed) when the RS cannot verify the token due to an AS network outage.

**There is no guarantee that Spring Security maps every `ResourceAccessException` to HTTP 503 by default.** In many pipelines, introspection errors may be wrapped as authentication failures and return a status determined by the entry point. To return 503 instead of 401 during a dependency outage, you must:

1. Classify **transport** exceptions at the introspector/adapter.
2. Keep invalid token and AS unknown as two distinct error classes.
3. Wire up the appropriate error handler/`AuthenticationEntryPoint`/filter.
4. Never expose internal URLs, secrets, or raw tokens.
5. Integration test the status and `WWW-Authenticate`.
6. Never grant an authenticated principal as a "fallback".

### Why is distinguishing them useful?

If the client receives 401 during a temporary AS outage, it may wipe its session or loop refreshes endlessly. A 503 enables budgeted retries, though **it must not expose more availability details than security policy allows**. Status policy is a design decision and **does not replace authorization correctness**.

## 24. Fail Closed Without Lumping "Unknown" into "Invalid"

Consider three types of conclusions:

```mermaid
flowchart TD
    T["Bearer T arrives"] --> I["Introspect via trusted AS or valid verified cache"]
    I --> Q{"Có kết quả đã xác minh?"}
    Q -- "Không: connect/read/DNS/TLS/error" --> U["UNKNOWN"]
    Q -- "Có" --> V{"active=true và resource policy đúng?"}
    V -- "Không" --> N["VERIFIED INVALID / POLICY DENIED"]
    V -- "Có" --> A["VERIFIED ACTIVE"]
    U --> D["FAIL CLOSED: no principal, dependency error"]
    N --> E["DENY: token invalid or insufficient policy"]
    A --> Z["Check scope, audience, tenant & ACL"]
```

**Do not do this:**

```java
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "temporary-user",
        Map.of("sub", "anonymous"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
```

This is an **authentication bypass**; any attacker can send an arbitrary token during an AS incident to gain access.

### Also do not label a token inactive on AS timeout

```text
timeout != AS returned {"active":false}
timeout != expired
timeout != revoked
timeout != no token
```

In telemetry, separate `dependency_unknown` from `invalid_token`. **Neither may access the resource** when authentication conditions are not met.

## 25. Retry: When Is It Helpful and When Is It Disastrous?

A brief retry can help if the error is a transient connection issue and multiple HA AS endpoints exist. However, retries must obey the **authentication deadline** and avoid overloading the AS.

### Load formula

Suppose:

```text
API requests = 8,000 / giây
Introspection miss rate = 25%
Initial AS calls = 2,000 / giây
Max attempts = 3 (1 initial + 2 retries)
Potential AS calls = 6,000 / giây
```

This figure excludes client retries, middleware retries, mesh retries, DNS fallback, circuit breaker half-open probes, and callers sending many unique tokens.

### When to consider retrying

- Connection timeout/reset is transient **after confirming a dependency error**.
- **Remaining budget** exists for the request.
- A valid HA AS endpoint/route exists and retries help.
- Small jitter/backoff, capped attempts, and a **global retry budget** are in place.
- The AS is not signaling clear overload while you keep adding load.
- Monitor retries per request / amplification ratio.

### When NOT to retry

- The AS already returned `active:false`.
- The token fails issuer/audience/scope policy.
- RS credentials were rejected (HTTP 401) until fixed.
- The AS returns persistent schema/protocol errors.
- No overall request budget remains.
- The circuit breaker is already open due to a dependency outage.
- The token request was blocked by a local rate limit.

**RFC 7662 uses POST introspection**. Evaluate transport retries and endpoint idempotency against the AS contract; introspection is typically a **read-like operation**, yet one must not assume every intermediary can safely replay it (mTLS, nonces, monitoring, side effects, quotas).

## 26. Circuit Breakers and Bulkheads Do Not Decide Token Validity

A **Circuit breaker** reduces traffic to the AS when network failure rates are too high; it is not a token verification mechanism.

```text
CLOSED:
  AS calls allowed, collect outcomes

OPEN:
  reject new introspection attempts quickly
  do NOT grant authority
  verified cache allowed only by explicit TTL policy

HALF_OPEN:
  limited probe attempts
  allow real tokens only after valid verified result
```

A **Bulkhead** caps concurrent calls:

```text
max_concurrent_introspections = K
additional_queue_limit       = Q
pool_wait_deadline            = bounded
over_limit                    = reject/fail closed
```

The values `K`/`Q` depend on throughput, AS capacity, and p95/p99 latency; there is no universal number.

### Do not let inactive tokens trip the circuit

An AS quickly responding `{"active":false}` to junk tokens **is working properly**, not an AS outage. The circuit breaker must measure **transport errors/5xx/timeouts**, avoiding counting invalid-token 401s as degraded dependency health and causing a DoS via token flooding.

### Enforcing with a resilience framework

`Resilience4j` or equivalent can wrap `OpaqueTokenIntrospector`, but you must:

- Wrap only the exact bean used by the Resource Server.
- Classify exceptions/outcomes.
- Define timeout/cancellation semantics of the blocking client.
- Size concurrency according to the thread pool.
- Ensure errors still propagate, **with no principal fallback**.
- Test state transitions when the AS recovers.

Never add `@CircuitBreaker(fallbackMethod="allowUser")`.

## 27. Caching Introspection: Optimizing Latency at the Cost of Revocation Lag

Per RFC 7662, the RS **may cache introspection responses** to reduce load; in return, token state information may no longer be fresh.

### Example

```text
10:00:00  T introspect -> active:true, exp=10:10, cache positive 30s
10:00:05  AS revoke T
10:00:20  RS cache hit -> vẫn có thể xem active:true
10:00:30  Cache TTL hết
10:00:31  RS gọi AS -> active:false
```

**A connection timeout is no reason to extend cache TTL on your own.** If the AS is unreachable at 10:00:31, the status cannot be verified; the RS cannot conclude the token is still valid based on a response whose policy lifetime has expired.

### Conditions for positive caching

- Metadata was previously verified by a **trusted AS**.
- Finite positive TTL per threat model, not exceeding trusted `exp`.
- Scope, audience, issuer, and tenant/resource context still match.
- Cache key partitioned by AS/RS policy when responses can depend on RS caller context.
- Never use raw access tokens as shared cache keys or metric labels; consider an HMAC fingerprint with a protected key.
- Cache must not turn `active:false` or timeouts into `active:true`.
- Sender-constrained tokens (mTLS/DPoP) still require verifying sender proof **on the current request**.
- Object ACLs and tenant membership may require independent freshness/invalidation.

### Reference TTL formula

```text
remaining_token_lifetime = trusted_exp - trusted_now
positive_cache_ttl = max(0, min(
    max_policy_ttl,
    remaining_token_lifetime - clock_skew_safety
))
```

If the AS does not provide `exp`, a contract for lifetime/TTL is required; never set infinite caching. **Cache duration affects the revocation SLO**, which is an approved security trade-off rather than mere performance tuning.

## 28. Connection Timeout in a Multi-Region Environment

An RS in region A with an AS in region B may experience cross-region RTT, peering outages, or firewall/network policies.

### A thoughtful design

```mermaid
flowchart LR
    R["Resource Server region A"] --> E["Trusted AS endpoint / service discovery"]
    E --> A["AS replica in region A"]
    E --> B["AS replica in region B"]
    A --> S["Shared, consistent token status"]
    B --> S
```

Only use AS replicas/endpoints **when they are contractually authorized to introspect the same tokens** and maintain consistent semantics for revocation, audience, and caller permissions.

### Do not arbitrarily switch AS endpoints to "dodge timeouts"

- Opaque tokens do not declare a self-verifiable issuer.
- Another AS may not know the token or may enforce different policies.
- Token state replication may lag.
- Failover may cause introspection to return `active:false` not because the token expired, but because the replica lacks state.
- Probing every AS sequentially with a token can leak the token and violate trust boundaries.
- DNS failover does not automatically fix AS credentials/TLS trust/hostnames.
- When caches/AS replicas are inconsistent, an SLO on revocation propagation is required.

**HA must stay within the same trust domain**, without downgrading authentication.

## 29. Observability: Measuring the Exact Layer That Timed Out

Useful metrics include:

| Metric | Meaning |
|---|---|
| `introspection_connect_timeout_total` | Count of failed timely connections |
| `introspection_dns_error_total` | AS resolution failures |
| `introspection_tls_failure_total` | TLS/hostname/trust errors |
| `introspection_pool_acquire_timeout_total` | Failure to obtain a connection from the pool |
| `introspection_read_timeout_total` | Connected, but waited too long for response |
| `introspection_total_deadline_total` | Exceeded end-to-end introspection budget |
| `introspection_http_5xx_total` | AS returned HTTP server errors |
| `introspection_verified_inactive_total` | AS returned a valid `active:false` response |
| `introspection_latency_seconds` | p50/p95/p99 latency histogram |
| `introspection_inflight` | Concurrent calls |
| `introspection_retry_total` | Retry amplification |
| `introspection_cache_hit_ratio` | Cache effectiveness |
| `token_revocation_enforcement_delay` | Actual revocation propagation to the RS |

**Metric names are illustrative**, not necessarily built into Spring/AS. What matters is **low-cardinality labels**, categorized by AS logical ID/region/operation, not tokens/`sub`/full URLs.

### Structured audit event

```json
{
  "event": "oauth.introspection.failure",
  "resource_server": "orders-api",
  "as_id": "auth-main",
  "failure_type": "connect_timeout",
  "attempt": 1,
  "duration_ms": 503,
  "result": "unknown",
  "request_id": "req-d13f"
}
```

**Never include** raw `Authorization: Bearer`, HTTP Basic RS credentials, `token=...` form bodies, cookies, signed JWT/client assertions, or the principal map in logs. If correlation is needed, use a random request ID and policy-compliant sampling/pseudonymization.

### Careful with sampling

A brief outage can be missed by sampling. Count errors/latency via aggregate metrics, use redacted traces, and only sample payloads **free of credentials**.

## 30. Runbook for Diagnosing Connection Timeouts

### Step A — Confirm the error actually occurred during connection establishment

```text
Is bearer present at RS?
  no -> missing credential; not AS connect timeout
  yes -> check introspector invocation and outcomes

Did AS return an authenticated RFC 7662 response?
  yes -> active true/false, resource policy
  no -> transport / AS HTTP / parsing failure classification
```

### Step B — Identify which layer failed

1. Does the DNS hostname resolve properly in the runtime/pod/network namespace?
2. Do errors happen on cold connections or reused keep-alive connections?
3. Are the AS address/port from trusted config accurate?
4. Have network routes/security groups/firewalls/egress policies changed?
5. Are the AS listener/pod/service proxy/load balancer healthy?
6. Has the TCP connect time histogram or SYN retransmissions risen?
7. Is the connection pool exhausted or leaking connections?
8. Are the TLS handshake and CA/cert/hostname valid?
9. Is the AS application/database slow to respond?
10. Is the HTTP client backend/version actually applying the configured timeout properties?

### Step C — Safe actions

- Fix AS/network topology/credentials/trust; never disable TLS verification.
- Curb retry storms; increase bounded concurrency capacity based on evidence.
- Tune connect timeout per latency data and deadline budgets.
- If caching is needed, approve TTL/revocation SLOs; no infinite stale-while-error.
- Ensure unknown requests fail closed; never broaden `permitAll()`.
- Monitor AS recovery, cache expiry, and auth outcomes.
- Roll back a faulty transport config to a **verified safe policy**, not to a fake introspector.
- Never debug by logging raw tokens or pasting production secrets into tickets.

## 31. Testing Strategy: Divide into Four Layers

A test that **only mocks `OpaqueTokenIntrospector`** does not prove connect timeout is configured properly. Distinguish:

| Test layer | Example tools | Evidence |
|---|---|---|
| **Pure policy unit test** | JUnit/Mockito | Timeout exceptions do not yield principals/authorities |
| **Spring filter integration** | MockMvc + raw Bearer + test introspector | Bean wiring, authorization, handler does not run on auth failure |
| **HTTP transport integration** | Local AS stub + client factory / network fault injector | Connect/read/pool timeouts enforced on the network |
| **System/chaos test** | Staging AS, proxy/network policies, test traffic | Deadlines, HA, bulkheads, retries, caching, revocation, telemetry |

### Three independent measurement goals

1. **Correctness:** Never admit an unverified or policy-violating token.
2. **Timing:** Actual timeouts fall within budget under test conditions.
3. **Availability:** Fault load does not exhaust worker threads/connection pools and the system recovers once the AS stabilizes.

**Do not collapse all three goals into a single `status().isUnauthorized()` assertion**: an API can fail safely yet still hang 30 seconds, or return 503 quickly while still triggering side effects.

## 32. Testing Connection Timeout Properly

### Common flawed test

Pointing a test at a localhost port with no listener:

```text
http://127.0.0.1:59999/introspect
```

Many operating systems report **`Connection refused` almost immediately**, **without waiting** for `connectTimeout`. If a test only asserts an exception and duration `<1s`, it **does not prove connect timeout works**.

A TCP server that **accepts** the connection and deliberately sends no HTTP response primarily tests **read/response timeout**, not TCP connect timeout.

### How to test properly in a controlled environment

- Use a network fault injector in a test namespace/container capable of simulating incomplete SYNs or controlled outbound **DROP**s.
- Ensure a fresh connection, not an old pooled/keep-alive socket.
- Confirm DNS resolved reliably and TLS has not reached the handshake stage.
- Start measuring with a monotonic timer around the HTTP operation.
- Verify the transport exception category/stage and duration within defined tolerances.
- Set an **outer test deadline** so the test runner does not hang if the timeout property fails to take effect.
- Clean up network rules/fault injectors in `finally`/test teardown.
- Use only **synthetic tokens/credentials** and a test AS endpoint.

### Test case pseudocode

```text
Given:
  test hostname/IP resolved to a controlled route
  TCP SYN packets to AS test IP:port are silently dropped
  HTTP client connectTimeout = 300ms
  no reused pooled connection
  outer test deadline = 3s

When:
  OpaqueTokenIntrospector.introspect("synthetic-token")

Then:
  invocation fails with a transport/connect-timeout category
  elapsed time approximates configured connect budget
    (within OS/JVM/network tolerance, not an exact millisecond)
  no OAuth2AuthenticatedPrincipal is returned
  no SCOPE_orders:read is granted
  no business handler side effect
  structured metric records connect_timeout, not token_inactive
```

**Note:** Never pick a random public IP that "might blackhole" as a test fixture, and never arbitrarily modify production firewalls. An HTTP backend may incorporate DNS, proxy, or OS TCP timeouts differently from configuration, so tests must record **client version, JVM, OS, and request factory**.

## 33. Testing Read Timeout: AS Accepts TCP but Does Not Reply

Unlike connect timeout, this test can be simulated with a **local TCP server** (or AS stub) that accepts the connection and deliberately sends no response.

```text
Client connects -> success
Server accepts TCP connection -> success
Client sends HTTP POST /introspect
Server reads/request held open; sends no response
After configured response/read timeout:
    HTTP client throws read timeout
```

**What this proves:**

- `connectTimeout` is not the governing mechanism once TCP is established.
- `readTimeout`/`responseTimeout` is a required budget.
- Spring Resource Server must not construct a principal from a request with no result.
- Traces classify `read_timeout`, not mislabeling it `connect_timeout`.

### Two variants to test

**Zero bytes sent:** The AS receives the request but stalls generating a response; easily caught by response timeout.

**Drip response:** The AS sends small chunks before each read timeout expires, taking a very long time to finish. This exposes the difference between **read-idle timeout** and **total deadline**.

```text
server sends 1 byte every 400 ms
read-idle timeout = 500 ms
total request budget = 1500 ms

Without overall deadline:
    response might continue much longer than 1500 ms.
```

You must test the actual backend, because `responseTimeout` in one library has different semantics from `Socket#setSoTimeout`. Do not assume every read timeout is an idle timeout or a hard cap without measuring.

## 34. Testing the Spring Security Pipeline: No Principal When AS Cannot Connect

A `MockMvc` test can replace the introspector with a throwing mock to verify **the filter prevents the controller from running**. This tests **wiring/security behavior**, **not real TCP timeouts**.

```java
// PSEUDOCODE: cần Spring Test context, Mockito, controller fixture,
// @MockitoBean hoặc TestConfiguration tương thích với Boot version.

@Test
void authDependencyFailureNeverRunsOrdersHandler() throws Exception {
    when(introspector.introspect("opaque-test-token"))
        .thenThrow(new OAuth2AuthenticationException(
            new OAuth2Error(
                "temporarily_unavailable",
                "Introspection dependency unavailable",
                null
            )
        ));

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer opaque-test-token"))
        .andExpect(result -> {
            int status = result.getResponse().getStatus();
            assertThat(status).isBetween(400, 599);
        });

    verify(introspector).introspect("opaque-test-token");
    verify(orderService, never()).readOrder(anyString());
}
```

**Do not hardcode an exact status in a generic example** because entry points and AS-outage error mappings depend on the application. Real application tests must assert **the actual contract code** (e.g., 503 if custom-mapped, or the approved security entry-point status) and `WWW-Authenticate` contents if applicable.

**`@MockitoBean` and helpers `orderService`, `assertThat`** are merely placeholders in the test skeleton, not a standalone runnable snippet. Some Spring Boot versions use different mocking annotations.

### No-token test vs. timeout test

```text
Request: no Authorization header
Expected:
  protected Bearer route -> usually 401
  introspector calls = 0
  AS connection attempts = 0
```

Without a Bearer token, an introspection call must not be initiated just to return 401. **A missing token is not a connect timeout**.

## 35. Mock AS Responses: Testing Error Classification

You need **a test AS stub** serving introspection requests after TCP/TLS connection establishment. Test these outcomes:

| AS mock outcome | Expected verification |
|---|---|
| `200 {"active":true,"scope":"orders:read"}` | Valid principal when metadata/policy suffice |
| `200 {"active":false}` | Token inactive; **not** a dependency error |
| `200 {"active":"true"}` | Wrong type; **must not** coerce to valid |
| HTTP 401 due to wrong RS Basic client secret | Caller credential failure; do not assume user token expired |
| HTTP 429 | Rate limit; bounded backoff or deny |
| HTTP 500/503 | Dependency unknown, fail closed |
| Malformed JSON/truncated body | Protocol/decode unknown |
| AS accepts TCP but sends no reply | Read timeout |
| Proxy returns error | Proxy/dependency failure, not token state |
| TLS handshake fails | Trust/transport error |

### With `active:true`

Add tests for `aud`, `iss`, `exp`, `scope`, and `tenant_id` per the AS–RS contract. Simply receiving `active:true` does not prove the token is meant for Orders API or authorized on a specific Order.

### Cases where AS returns 200 but the body is slow

- Valid JSON arriving after `total_deadline`: must not "resurrect" the response to allow an already-canceled request.
- Domain handler must never execute twice due to timeout retries.
- Stale response arriving after the user/token was revoked: policy freshness must still be checked.
- Never cache a partial/malformed response.

## 36. Controlled Fault-Injection Experiments

In staging, a small but high-value test matrix:

| Fault injection | Layer impacted | Required outcome |
|---|---|---|
| DNS NXDOMAIN/timeout | Resolver | Fail closed, DNS classification |
| TCP SYN drop | Connection establishment | Connect timeout, finite duration |
| Immediate RST/refused | TCP listener | Fast connection refused, not mislabeled as connect timeout |
| AS accepts then stalls | HTTP response | Read timeout |
| Slow TLS handshake | TLS | Handshake/deadline, never drop TLS verification |
| Certificate hostname mismatch | TLS trust | SSL failure, never use trust-all |
| Connection pool exhausted | HTTP client pool | Bounded acquisition/queue |
| AS HTTP 429 | AS throttling | No retry storm |
| AS HTTP 500 | AS failure | Unknown, fail closed |
| AS `active:false` | OAuth state | Deny invalid, do not open circuit as AS down |
| AS revokes T within positive cache TTL | Cache freshness | Measure revocation lag against SLO |
| AS recovers | Dependency recovery | Circuit breaker half-open safely recovers |

### Three experiment preconditions

1. **Synthetic test credentials**: never send production access tokens or Basic secrets into a network fault lab.
2. **Bounded experiment time**: enforce an outer test timeout and rollback network controls.
3. **Conclusive assertions**: verify auth state, side effects, call counts, timeout category, and duration—not just an HTTP 5xx.

When testing a circuit breaker, **never use the AS returning `active:false` to simulate an outage**. That is valid AS operation for an inactive token.

## 37. Case Study: Firewall Switched to DROP Causes RS Hang

**Context:** Orders Resource Server runs in region A. After deploying a new network policy, traffic to AS port 443 from several pods is silently dropped. Valid tokens exist in the AS, yet new introspections fail to connect.

### Symptoms

```text
Before:
  AS TCP connect p99: 25 ms
  Introspection p99:   90 ms

After:
  Connect timeout configured: 5,000 ms
  API latency spikes near/above 5,000 ms
  No AS HTTP 200 active:false response for affected requests
  Worker threads accumulating; queue growing
```

Numbers are a **hypothetical case study**, not a framework benchmark.

### Two wrong responses

- Adding `catch (Exception) return principalWithReadScope()` to keep the API available.
- Removing `oauth2ResourceServer` or changing protected routes to `permitAll()`.

Both create an **authentication bypass** right during an AS incident.

### Right response

1. Verify network policy/SYN drops and trusted routes.
2. Roll back/fix security groups, service mesh egress, and network policies for the **approved AS endpoint**.
3. Set connect timeout based on the SLO, rather than waiting 5s when the budget is lower.
4. Enable bounded concurrency, pool wait limits, and a retry budget; circuit breakers curb overload.
5. Only use verified `active:true` caches **within TTL** if the threat model permits.
6. Classify errors as `dependency/connect_timeout` instead of token expired/revoked.
7. Never log tokens/RS secrets; log only request ID, AS logical ID, and outcome.
8. Run integration tests with synthetic tokens over the same network path.
9. Monitor AS recovery and revocation enforcement delay.

**Conclusion:** A connectivity failure is an infrastructure fault to handle at the network/client/resilience layer, **never a reason to alter OAuth authorization semantics**.

## 38. Case Study: Raising Timeouts Exhausts the Connection Pool

**Context:** When AS latency rose, operators changed connect timeout from 300 ms to 15s without changing concurrency limits or AS capacity. Simultaneously, 2,000 requests/second with many unique tokens increased cache misses.

### What happened

- Connection attempts held workers much longer during network blackholes.
- The pool ran short, and the pending acquisition queue grew.
- Retries at the gateway and app multiplied request volume.
- Requests not needing introspection also slowed down due to thread starvation.
- As the AS barely recovered, it was hit with a massive retry backlog.

**Increasing connect timeout does not always improve availability.**

### Resolution

- Measure **connect latency**, **pool wait**, **read latency**, and **total deadline** separately.
- Size concurrency using the latency distribution, not just average RPS.
- Keep bounded queues and an explicit shedding/fail-closed path.
- Rate-limit token spray traffic before introspection.
- Consider keep-alive/reuse and AS replicas within the **same trust domain**.
- Use **budgeted exponential backoff + jitter** for valid retries.
- Stop retries when no deadline remains or the circuit breaker opens.
- Never use stale cache indefinitely.
- Monitor auth error breakdowns instead of lumping everything into `invalid_token`.

**Lesson:** Connection timeout is one part of a **resource budget**; without queue/pool/concurrency controls, "fixing" one stage can collapse another.

## 39. 72-Test-Case Matrix for Connection Timeout

Each case is a test target, **not a guarantee of a specific HTTP status across all versions**. Transport-level cases require real fault injection; mocking the introspector **does not replace connect timeout tests**.

| # | Scenario | Required outcome |
|---:|---|---|
| 1 | TCP connection established immediately | No connect timeout |
| 2 | TCP SYN drop in network test | Bounded connect timeout |
| 3 | Closed localhost port returns RST | Classified as connection refused, not called timeout |
| 4 | AS hostname fails to resolve | DNS error, not token inactive |
| 5 | DNS lookup stretches beyond TCP timeout | Caught by overall deadline |
| 6 | IPv6 blackhole, IPv4 healthy | Fallback/duration matches tested backend |
| 7 | Wrong AS port | Fail closed, network/config category |
| 8 | Wrong AS URI from env profile | Caught by property/wiring test |
| 9 | TLS handshake stall | Bounded by TLS/call budget |
| 10 | TLS hostname mismatch | Reject, do not disable verification |
| 11 | mTLS client cert missing/expired | Reject, no principal created |
| 12 | Proxy CONNECT 407 | Proxy credential failure |
| 13 | Proxy tunnel timeout | Do not infer access token expired |
| 14 | Connection pool exhausted | Bounded acquisition/queue |
| 15 | Pool reuse creates no new TCP connection | Read/deadline still protects |
| 16 | Reused socket stale/reset | Bounded retry or fail closed |
| 17 | AS accepts but does not respond | Read timeout |
| 18 | AS sends drip bytes | Overall deadline caps prolonged request |
| 19 | HTTP response body too large | Bounded parser/size, fail closed |
| 20 | Connect 300 ms, read 700 ms, retry x2 | Finite cap on total budget |
| 21 | Per-attempt timeout exceeds remaining budget | Global deadline wins |
| 22 | Future timeout without canceling underlying socket | Test detects background resource leak |
| 23 | Circuit breaker OPEN when AS is down | Deny, no principal created |
| 24 | Circuit breaker HALF_OPEN | Bounded probes, no bypass |
| 25 | AS returns `active:false` | Not treated as AS outage |
| 26 | AS returns schema-valid `active:true` | Authorize only after policy checks |
| 27 | AS returns wrong-type `active:"true"` | Never coerce to verified active |
| 28 | AS returns HTTP 401 due to wrong RS secret | Dependency auth error, do not tell caller token expired |
| 29 | AS returns HTTP 429 | Bounded backoff/rate limit |
| 30 | AS returns HTTP 500 | Unknown, fail closed |
| 31 | AS returns HTTP 503 | Unknown, fail closed |
| 32 | AS malformed JSON | Protocol error, no principal |
| 33 | Bearer header missing | No AS call, no connect |
| 34 | Bearer malformed | Parser rejects/no fake principal |
| 35 | Bearer invalid, AS returns inactive | 401 invalid token per policy |
| 36 | Bearer active but missing scope | Deny 403 per policy |
| 37 | Bearer active but wrong audience | Does not reach domain handler |
| 38 | Bearer active but wrong issuer | Deny |
| 39 | Bearer active but `exp` expired | Deny |
| 40 | Bearer active but different tenant | Domain ACL denies |
| 41 | Token revoked while cache still within TTL | Measure revocation lag |
| 42 | Positive cache TTL exceeds `exp` | Security test fails |
| 43 | AS outage after cache TTL expires | Do not use stale verified metadata |
| 44 | Cache lookup uses raw token in metric label | Privacy test fails |
| 45 | Cache mixes issuer/resource contexts | Must not reuse across contexts |
| 46 | Sender-constrained token on cache hit with bad proof | Deny |
| 47 | Retry when AS returns `active:false` | Test fails on pointless retry |
| 48 | Retry when RS credentials are wrong | No storm |
| 49 | Retry when no deadline remains | Do not retry |
| 50 | AS down triggers 3 attempts/req plus gateway retries | Amplification bounded |
| 51 | Token spray causes many cache misses | Rate/bulkhead protects AS |
| 52 | Switching HTTP client backend | Timeout semantics regression test |
| 53 | Custom `RestTemplate` unused by introspector | Wiring integration test catches bug |
| 54 | DSL explicit introspector differs from bean | Test detects precedence |
| 55 | Overlapping multiple `SecurityFilterChain`s | Correct chain/matcher selected |
| 56 | HTTP URI instead of HTTPS | Trust policy rejects |
| 57 | SSL trust-all enabled to fix outage | Security test fails |
| 58 | Redirect to untrusted host | Do not forward RS credentials/token |
| 59 | Logs record `Authorization: Bearer` | Redaction test fails |
| 60 | Logs record `Authorization: Basic` | Redaction test fails |
| 61 | Logs record `token=...` introspection form | Redaction test fails |
| 62 | Traces classify `connect_timeout` | Not labeled `token_inactive` |
| 63 | Metric labels use token/PII | Privacy/cardinality test fails |
| 64 | High RS server thread count during AS outage | Bulkhead/queue bounds keep it stable |
| 65 | AS recovers while circuit breaker is OPEN | Half-open probes, recovery |
| 66 | AS replica B lacks consistent token state | No failover without trust contract |
| 67 | AS token store replica has not received revocation | Test revocation propagation |
| 68 | M2M token has `client_id` without `sub` | Do not fabricate user |
| 69 | Client receives dependency 503 via custom mapping | No infinite refresh/login loop |
| 70 | Client receives true 401 `invalid_token` | Client executes appropriate policy |
| 71 | Production profile enables fake introspector during outage | Startup/security test blocks it |
| 72 | TCP blackhole integration test lacks teardown | Mandatory test isolation cleanup |

**Core acceptance criteria:** Connection timeouts must occur within a **verified budget**; the RS must not create unverified principals/authorities, must not trigger unauthorized business side effects, must not log raw tokens/credentials, and error telemetry must classify the exact layer.

## 40. Production Checklist for Connection Timeout

### Token source and AS trust

- [ ] Determine whether the service uses **opaque token introspection** or offline JWT validation.
- [ ] Introspection endpoint/issuer/trust anchor belong to **trusted configuration**, never taken from the caller.
- [ ] AS URI uses HTTPS, verifying the server certificate chain and hostname.
- [ ] RS caller credentials are protected via secret manager/certificate lifecycle, never logged.
- [ ] RFC 7662 `active:false` is distinguished from connection errors.
- [ ] Scope/audience/expiry/tenant/domain ACLs are verified after obtaining trusted metadata.

### Transport and timeout budgets

- [ ] Know the actual HTTP client used by `OpaqueTokenIntrospector`.
- [ ] Configure finite connect timeout based on p95/p99 network baselines.
- [ ] Configure read/response timeout separately.
- [ ] Set pool acquisition timeout when using a connection pool.
- [ ] Enforce and test a **total operation deadline**/cancellation.
- [ ] Verify DNS/TLS/proxy fit within the real budget.
- [ ] Test keep-alive/stale connections and retries separately.
- [ ] Timeouts and capacity must not exceed the API SLO.
- [ ] AS timeouts must not exhaust servlet threads, event loops, or pools.

### Resilience / authentication correctness

- [ ] Connection errors → **unknown**, never `active:false` or fake `active:true`.
- [ ] On AS unavailability/cache miss, fail closed.
- [ ] Circuit breaker/bulkhead/retries are bounded and instrumented.
- [ ] Never retry `active:false` or policy-denied tokens.
- [ ] Short positive cache TTL, never exceeding token `exp`.
- [ ] Define an SLO for **revocation enforcement lag** if caching.
- [ ] Never use stale cache indefinitely just because of an outage.
- [ ] mTLS/DPoP tokens still verify the current sender proof.
- [ ] AS caller credential errors are handled separately from invalid end-user tokens.
- [ ] Never add `permitAll()`/fake introspectors as an outage workaround.

### Observability / tests

- [ ] Logs/metrics distinguish DNS, connect, TLS, pool-acquire, read, HTTP AS errors, and inactive tokens.
- [ ] Use AS logical IDs and route templates, never raw tokens/full queries in labels.
- [ ] Never emit `Authorization` headers, `client_secret`, or `token=...` form bodies into traces.
- [ ] Test immediate refused vs. true connect timeout.
- [ ] Test AS accepts then stalls (read timeout).
- [ ] Test overall deadline when AS drips data slowly.
- [ ] Test client factory/bean wiring on the raw Bearer HTTP path.
- [ ] Test HTTP 401/403/503 mapping matching the app contract.
- [ ] Test AS recovery, cache expiry, token revocation, and concurrent load.
- [ ] Run fault injection in isolated staging with rollback/teardown.
- [ ] Assert no principal/no business side effects on all failure paths.
- [ ] Re-test on every Spring Boot/Security/HTTP backend upgrade.

## 41. 20 Self-Check Questions

**1. What is connection timeout in an introspection call?**

A limit on establishing an HTTP transport connection to the AS/proxy; commonly TCP connect timeout. By default it does not cover every phase of DNS, pooling, TLS, response, and total deadline.

**2. Does connection timeout mean the token is `active:false`?**

No. There is no verified response from the AS; the token state is **unknown**.

**3. Does `Connection refused` have to wait out the full connect timeout?**

Not necessarily. A closed port typically returns an RST/refusal very quickly, unlike a TCP SYN blackhole.

**4. If the AS accepts TCP then sends no HTTP data, which timeout usually triggers?**

**Read/response timeout**, not TCP connect timeout.

**5. Why don't `connectTimeout=500ms` and `readTimeout=2s` guarantee the request finishes after 2.5s?**

Because DNS, pool wait, TLS, retries, redirects, and timeouts that only bound idle gaps between reads also exist; a total deadline is needed.

**6. With an HTTP keep-alive reused connection, is connect timeout used on every request?**

No. An existing connection usually does not open a new TCP socket; read/response and total deadlines matter more.

**7. Do Spring Boot's `opaquetoken.introspection-uri` properties automatically ensure SLO-appropriate timeouts?**

No. You must know the actual introspector bean, HTTP client/request factory, and version.

**8. In Spring Security 6.5/7.0, how can you customize introspection HTTP transport?**

`SpringOpaqueTokenIntrospector(String, RestOperations)` using a `RestTemplate` with connect/read timeouts and AS caller authentication per contract.

**9. In Spring Security 7.1+, what is the RestClient-based implementation called?**

`RestClientOpaqueTokenIntrospector`. The passed HTTP `RestClient` must handle RS caller authentication itself.

**10. Can you disable TLS verification to fix a connect timeout?**

No. Doing so risks leaking Bearer tokens and RS credentials; fix the network/cert/trust properly.

**11. Does the AS returning HTTP 401 at the introspection endpoint always mean the user token expired?**

No. Per RFC 7662 it can mean wrong/expired RS caller credentials.

**12. During an AS outage, can you temporarily return a principal with `SCOPE_orders:read` to boost availability?**

No. That is fail-open and an authentication bypass.

**13. Should an OPEN circuit breaker grant requests access?**

No. It only avoids calling a failing AS; it does not verify tokens.

**14. Why shouldn't you retry `active:false`?**

That is a valid AS conclusion that the token is inactive in the caller/resource context, not a transient transport error.

**15. What is the downside of caching `active:true` results?**

Revoked tokens can remain usable within the TTL; a cache policy and revocation SLO are required.

**16. When cache TTL expires while the AS is still unavailable, can stale metadata continue to be used?**

Not by default. Without policy-approved unexpired verified data, fail closed.

**17. Why doesn't testing a closed localhost port prove connect timeout?**

It usually returns `Connection refused` immediately. Fault injection simulating an incomplete connect is needed.

**18. Why shouldn't you use `MockMvc opaqueToken()` to prove connect timeout?**

It mocks `Authentication` and skips network introspection; a transport integration test with a real HTTP client is needed.

**19. If a token has the right scope but wrong `aud`, does a fast connection allow authorization?**

No. Even if the AS returns active, the RS must enforce resource audience, issuer, expiration, tenant, and ACLs per contract.

**20. What should be measured after tuning connection timeout?**

Connect/read/pool/DNS/TLS latency, total introspection duration, retry amplification, API p95/p99, AS errors, resource saturation, invalid vs. unknown tokens, cache TTL, and revocation enforcement delay.

## Key Takeaways

**Connection timeout is a mechanism bounding connection establishment time to the Authorization Server, not a verdict on OAuth access token state.** In an opaque-token Resource Server, RFC 7662 introspection only confirms a token when a trustworthy response arrives and AS/resource policies are satisfied. **Connect timeouts, read timeouts, DNS errors, TLS errors, AS HTTP 5xx, and `active:false` are distinct events** — they must be measured, classified, and handled separately.

For a resilient system, design **finite connect/read/pool limits, an overall deadline, bounded retries, bulkheads, circuit breakers, and conservatively TTL-bounded caches** aligned with your SLOs. **Never fabricate authenticated principals or attach `SCOPE_...` when the AS is unavailable**, and never disable TLS verification or loosen routes to `permitAll()` to ride out an incident. Positive caching can aid availability but must preserve expiry, issuer/audience, sender proof, and revocation enforcement SLOs. Test using **real network fault injection** to distinguish TCP connect timeouts from connection refused/read timeouts; simultaneously verify **no business side effects and no credential leakage**.

### References

- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): *Configuring Timeouts*, `RestOperations`, and `RestTemplateBuilder`.
- [Spring Security 7.x — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, bean overrides, `RestClientOpaqueTokenIntrospector`.
- [Spring Security API — `SpringOpaqueTokenIntrospector`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): `RestOperations` constructor, builder, and token validation.
- [Spring Security API — `RestClientOpaqueTokenIntrospector`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): Spring Security 7.1+ `RestClient` constructor.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestTemplate`, `RestClient`, request factories, and backend selection.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain` and `SCOPE_` policies.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` response, AS caller authentication, caching/security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport/challenge.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection and OAuth security.
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Implementation note:** Spring Boot/Security/Framework/HTTP backend APIs must be verified against your application's BOM and version. Hypothetical config classes, test fixtures, and snippets marked pseudocode must have dependencies/imports/test setup added before running. This is a **STEP 4** knowledge article, prior to the in-depth academic review in **STEP 6**.
