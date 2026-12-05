# Circuit Breaker

In an **OAuth 2.0 Resource Server** architecture using **opaque access tokens**, each API request can cause Spring Security to call the **Authorization Server (AS)** via **token introspection (RFC 7662)**. When the AS is slow, disconnected, encounters TLS errors, or becomes overloaded, those token verification calls can drag out, tying up Resource Server (RS) threads/connections, causing incoming requests to keep piling up against the AS, and triggering a **cascading failure**.

A **circuit breaker** is a mechanism that tracks the outcomes of calls to a dependency, temporarily pauses calling when failure signals exceed a threshold, and lets a small number of probe requests through when the dependency has a chance to recover. Placing a circuit breaker around **`OpaqueTokenIntrospector`** calls can protect both the RS and AS from retry/connection storms. However, **a circuit breaker is not an authenticator**—it does not know whether a token is valid and **has no authority to turn a rejected call into a successful `Authentication`**.

This lesson belongs to the **Remote call resilience** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module aims to explain opaque access tokens vs. JWTs, how the RS verifies via introspection, managing scope, audience, lifetime, revocation, caching, and resilience. This lesson focuses on **Circuit breakers** in introspection calls, using **Spring Security Servlet/MVC**, Resilience4j, and secure OAuth principles. Examples may need adjustment for your project's Spring Boot/Spring Security/Resilience4j versions.

> **Security invariant:** When the circuit breaker is **OPEN**, the AS has not verified the access token for new requests. The right outcome is **denying authorization and reporting dependency unavailable**, unless a **previously verified introspection result still has a valid TTL under an approved policy**. **Never** fabricate a principal, force `active:true`, arbitrarily fall back to a JWT decoder, or extend an expired cache.

## 1. Problem: The RS Depends on Online Introspection

Example Orders API request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Normal flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database
    C->>RS: GET /api/orders/42 Bearer T1
    RS->>AS: POST /introspect T1; auth RS caller
    AS-->>RS: 200 active=true, aud, scope, exp
    RS->>RS: Kiểm audience/scope và tạo Authentication
    RS->>DB: Kiểm owner/tenant của order 42
    DB-->>RS: Order được phép
    RS-->>C: 200 OK
```

If the AS hangs for 5 seconds, the RS receives 500 requests/second, and every request opens its own introspection connection, concurrent calls climb rapidly. When the HTTP client lacks timeouts/pool limits, the RS thread pool is exhausted and **all other requests** degrade too. Unbounded retries hammer the AS right when it is weakest.

**A circuit breaker addresses the risk of continuing to send calls to a failing dependency**; it does not fix the root cause of AS downtime, does not directly bound concurrent threads, and does not replace timeouts. A proper system needs **timeouts + bulkhead/connection limits + circuit breaker + cautious retries + monitoring**, along with a consistent fail-closed policy.

## 2. What Does a Circuit Breaker Actually Monitor?

A circuit breaker does not validate OAuth tokens. It monitors **the outcomes and latencies of calls to a dependency**.

| Signal | Example from introspection | Should it count toward opening the breaker? |
| --- | --- | --- |
| **Infrastructure failures** | AS TCP timeout, TLS handshake fail, HTTP 5xx | **Yes**, per failure predicate |
| **Slow calls** | AS returns result slower than threshold | **Possibly**, per slow-call threshold |
| **AS returns `active:false`** | Wrong, expired, revoked token, or outside caller introspection scope | **Do not treat as an AS fault** |
| **AS returns `active:true`** | Token recognized by AS | Remote call succeeded, though authorization is still required |
| **Valid token missing scope** | Missing `SCOPE_orders.write` | **No**, that is an authorization failure |
| **Active token with wrong audience** | `aud=billing-api` sent to Orders API | **No**, that is an RS token policy rejection |
| **Missing bearer header** | Request carried no credential | No introspection call to measure |
| **Request blocked at gateway** | Duplicate Authorization header | No AS call made; does not alter breaker state |

**Create one breaker per AS endpoint/cluster or dependency group sharing a failure domain**, not a separate breaker per raw token or user. Per-token breakers lack statistical significance, spawn millions of instances, and can leak credentials into metric names.

## 3. Three Core States: CLOSED, OPEN, HALF_OPEN

Resilience4j uses a finite-state machine model:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate >= ngưỡng\nsau minimumNumberOfCalls
    OPEN --> HALF_OPEN: Hết waitDuration;\ncó traffic hoặc automatic transition
    HALF_OPEN --> CLOSED: Probe đủ số;\nbackend phục hồi theo threshold
    HALF_OPEN --> OPEN: Probe lỗi/chậm vượt threshold
    OPEN --> OPEN: Request bị CallNotPermittedException
```

| State | Rule for introspection calls | Authentication result |
| --- | --- | --- |
| **CLOSED** | Lets calls go to AS and records success/failure/slow | Tokens are evaluated **via AS**, not via breaker state |
| **OPEN** | Rejects new calls immediately with `CallNotPermittedException` | **No fresh evidence**, must fail closed or use valid-TTL cache |
| **HALF_OPEN** | Permits a bounded number of probes; excess calls rejected | Only probes successfully verified by AS may proceed to authorization |

### Special states

Resilience4j also has **`METRICS_ONLY`**, **`DISABLED`**, and **`FORCED_OPEN`**:

- **`METRICS_ONLY`** records metrics but **never auto-OPENS** even past thresholds.
- **`DISABLED`** turns off breaker protection; requests still depend on timeouts/bulkheads.
- **`FORCED_OPEN`** blocks all calls passing through the breaker.

These states are **operational mechanisms**, **not access token validity decisions**. In particular, **`DISABLED` does not mean disabling authentication**; it only disables circuit tripping on errors.

## 4. CLOSED ≠ "AS Healthy Forever"; OPEN ≠ "Token Invalid"

Breaker states are **temporary statistical assessments of a dependency**. They do not replace AS token state.

```text
Bearer T1:
  AS state = active=true
  RS audience = orders-api
  breaker = OPEN

=> RS không thể introspect mới khi breaker OPEN.
=> Không thể suy T1 active chỉ vì trước đây T1 từng hợp lệ.
=> Không thể suy T1 revoked chỉ vì breaker OPEN.
=> Nếu không có positive cache còn TTL theo policy: từ chối cấp quyền.
```

Conversely:

```text
Bearer T2:
  AS introspection response = 200 {"active":false}
  breaker = CLOSED

=> Remote dependency đã trả lời đúng.
=> T2 bị từ chối với 401 invalid_token.
=> Không cộng T2 vào số lỗi hạ tầng để mở breaker.
```

The **independence** between circuit state and token activity is the central takeaway of this chapter. "Circuit OPEN → let requests through temporarily" is **fail-open**; "circuit OPEN → return 401 `invalid_token`" is **fail-closed but semantically wrong**, potentially pushing OAuth clients into pointless re-consent/re-login loops.

## 5. Sliding Window, Failure Rate, and `minimumNumberOfCalls`

Resilience4j has two ways to collect statistics:

- **`COUNT_BASED`**: window holds outcomes of the **latest N calls**.
- **`TIME_BASED`**: window holds outcomes over the **last N seconds**.

The breaker only evaluates failure/slow-call rates after at least **`minimumNumberOfCalls`** have been recorded. Percentage thresholds `failureRateThreshold` and `slowCallRateThreshold` typically trip when **equal to or exceeding** the threshold.

Hypothetical example:

```text
slidingWindowType              = COUNT_BASED
slidingWindowSize              = 20
minimumNumberOfCalls          = 10
failureRateThreshold          = 50%
slowCallRateThreshold         = 80%
slowCallDurationThreshold     = 300 ms
```

Across 10 counted introspection calls:

| Outcome | Count | Contribution to failure rate |
| --- | ---: | --- |
| AS returned `active=true` quickly | 3 | 0 failures |
| AS returned `active=false` per protocol | 2 | 0 failures |
| AS timed out | 4 | 4 failures |
| AS returned HTTP 503 | 1 | 1 failure |
| **Total** | **10** | **5/10 = 50%** |

With a **50%** failure threshold, the breaker can open once `minimumNumberOfCalls` is reached. If the 2 `active:false` responses were **miscounted as failures**, the failure rate would be **70%**, causing false circuit opens because clients sent bad tokens.

**Caution:** Resilience4j distinguishes **`recordException`** and **`ignoreException`**. An exception not recorded as a failure **may be counted as a success**, whereas an **ignored** exception is excluded from statistical samples. For assessing **AS health**, a cleanly received `active:false` verdict should normally be treated as a **remote-call success**, not an error or an unthinkingly discarded sample. Pick the right predicate and understand its semantics.

## 6. Slow-Call Threshold Is Not a Timeout

**`slowCallDurationThreshold`** only defines how long constitutes a slow call for breaker statistics. It **does not abort the HTTP call**.

```text
AS response mất 5 giây
slowCallDurationThreshold = 300 ms
HTTP read timeout         = 8 giây

=> Thread vẫn có thể bị giữ ~5 giây trước khi breaker ghi nhận slow call.
=> Nếu 1000 request cùng đi vào trong trạng thái CLOSED,
   breaker không tự giới hạn concurrency.
```

Thus, dependency protection should include:

1. **Connect timeout** suited to the latency budget.
2. **Finite response/read timeout**, tested against actual HTTP client behavior.
3. **Connection pool limits** or a **Bulkhead** to cap concurrency.
4. **Circuit breaker** to fail early once error/slow rates cross thresholds.
5. A very bounded **retry budget** if retries exist.

Resilience4j `TimeLimiter` has its own mechanism for asynchronous operations; setting a circuit breaker alone **does not** apply a timeout to synchronous HTTP calls by default. Never confuse `slowCallDurationThreshold` with `TimeLimiter.timeoutDuration`.

## 7. Classifying Exceptions Before Counting Breaker Failures

In a Spring Security opaque Resource Server, **`OpaqueTokenIntrospector.introspect(String)`** returns an `OAuth2AuthenticatedPrincipal` on success. When the token is rejected by the AS, it typically throws **`BadOpaqueTokenException`**; for other introspection issues, it may throw **`OAuth2IntrospectionException`**. Actual exception types depend on the HTTP client/implementation.

| Outcome | Observable exception | Counted in breaker? | Client HTTP status after mapping |
| --- | --- | --- | --- |
| AS `200 active=true` | No exception | **Success** | Continue authorization |
| AS `200 active=false` | `BadOpaqueTokenException` | **Dependency success**, but **authentication failure** | 401 `invalid_token` |
| AS timeout, TLS, 5xx | `OAuth2IntrospectionException` or wrapped transport type | **Failure** | Deny access; possibly 503 |
| AS HTTP 401 (wrong RS client secret) | Verification/client auth exception | **Failure** | Do not return "user token revoked"; 5xx/503 |
| Breaker OPEN rejects call | `CallNotPermittedException` | **No new remote call** | Deny access; dependency unavailable |
| Wrong audience after AS verified | `BadOpaqueTokenException` if RS rejects token | Not an AS error; **place check after breaker** | Typically 401 `invalid_token` |
| Active token missing scope | Authorization denial | **Not an AS error** | 403 `insufficient_scope` |
| Programming bug `NullPointerException` in wrapper | Code bug | Record separate metrics/alerts, fail closed | 5xx; do not pretend token invalid |

**Never use Orders API HTTP 401 counts as the AS failure rate**. An HTTP 401 from an invalid token proves the AS is healthy and responding fast.

## 8. Architecture: Where Should the Breaker Sit?

Place the breaker **around the introspection call to the AS**, not around the entire **bearer credential parse + audience check + scope check + domain authorization** pipeline.

```mermaid
flowchart TD
    REQUEST["Bearer access token từ request"] --> RES["BearerTokenResolver\nkiểm header"]
    RES --> CACHE{"Positive introspection cache\ncòn TTL và hợp lệ?"}
    CACHE -- "Có" --> POLICY["Token-level policy\nissuer, aud, exp, cnf context"]
    CACHE -- "Không" --> CB["Circuit breaker\nquanh AS introspection"]
    CB --> OPEN{"Breaker OPEN?"}
    OPEN -- "Có" --> UNAV["Verification unavailable\nkhông tạo Authentication"]
    OPEN -- "Không" --> AS["SpringOpaqueTokenIntrospector\nPOST /introspect"]
    AS --> VER{"AS xác minh token?"}
    VER -- "active=false" --> BAD["401 invalid_token\nremote call không phải lỗi hạ tầng"]
    VER -- "timeout / 5xx" --> ERR["Dependency error\nbreaker ghi nhận failure"]
    VER -- "active=true" --> STORE["Lưu cache trong TTL theo policy"]
    STORE --> POLICY
    POLICY --> A{"Scope, audience, binding đạt?"}
    A -- "Không" --> DENY["Reject 401/403 theo policy"]
    A -- "Có" --> DATA["Object/tenant authorization"]
    DATA --> OK["Business response"]
```

**Ordering note:** if caching sits **outside** the breaker, valid cache hits skip calling the AS; however, you must verify **TTL, revocation window, and current security policy**. If caching sits **inside** the breaker, the breaker sees calls through the wrapper but might record "success" on cache hits rather than accurately measuring AS availability. No single ordering fits every organization; **choose deliberately and verify what you are measuring**.

**Recommendation for this problem:** wrap only the RS-to-AS call in the breaker; keep positive caching in its own layer, and enforce audience/scope/binding policies on verified data afterward. Never let user/client-induced authorization errors feed AS failure statistics.

## 9. Choosing Resilience4j: Dependency and Scope

A popular option is **Resilience4j CircuitBreaker**. When wrapping `OpaqueTokenIntrospector` manually in Java, you can use **`resilience4j-circuitbreaker`** (AOP or `@CircuitBreaker` is not required).

```xml
<!-- Fragment Maven: version cần do BOM/dependencyManagement quản lý. -->
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-circuitbreaker</artifactId>
</dependency>
```

With Spring Cloud CircuitBreaker/Resilience4j or the dedicated Spring Boot starter, you also get auto-configuration, metrics, annotations, and `resilience4j.circuitbreaker.instances...` properties. However, **never mix assumptions from two different configuration approaches**:

- **Programmatic core API:** construct `CircuitBreakerConfig`, `CircuitBreaker`, and inject beans directly.
- **Spring starter/AOP:** starter and annotation/property configs create breakers by instance name; verify aspects and fallbacks actually run.
- **Spring Cloud CircuitBreaker:** uses a factory abstraction and can pair with TimeLimiter/Reactive; check your matching BOM.

**Examples in this lesson use the programmatic core API** so excluding non-AS OAuth errors from the failure rate is crystal clear. If your project uses the starter, translate parameters to its configuration and **verify with integration tests**.

## 10. Java: Configuring a Dedicated Breaker for AS Introspection

An illustrative configuration for the Orders API service:

```java
package example.security;

import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

@Configuration
class IntrospectionCircuitBreakerConfiguration {

    @Bean
    CircuitBreaker asIntrospectionCircuitBreaker() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
            .slidingWindowType(CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
            .slidingWindowSize(20)
            .minimumNumberOfCalls(10)
            .failureRateThreshold(50.0f)
            .slowCallRateThreshold(80.0f)
            .slowCallDurationThreshold(Duration.ofMillis(300))
            .waitDurationInOpenState(Duration.ofSeconds(5))
            .permittedNumberOfCallsInHalfOpenState(3)
            .automaticTransitionFromOpenToHalfOpenEnabled(false)
            // Đếm exception hạ tầng/không phân loại là failure.
            // BadOpaqueTokenException là một kết luận token không hợp lệ,
            // không phải AS mất khả dụng: recordException trả false
            // để lời gọi này được tính như success của dependency.
            .recordException(ex -> !(ex instanceof BadOpaqueTokenException))
            .build();

        return CircuitBreaker.of("auth-as-introspection", config);
    }
}
```

**Parameters are illustrative only**, not optimal security defaults. Select windows/thresholds from AS latency, per-region volume, false-open/false-closed trade-offs, and SLOs. A low-traffic AS might need `TIME_BASED` or a different `minimumNumberOfCalls`, though setting it too low lets a stray error trip OPEN constantly.

**Why not call `ignoreException(ex -> ex instanceof BadOpaqueTokenException)` here?** Both avoid counting invalid tokens as failures, yet **ignore** removes the outcome from the denominator altogether. For **remote-call health**, an AS returning `active:false` per protocol is a **successful interaction**, so the example **does not ignore** it and instead has `recordException` return false. Resilience4j counts that exception as a success per its classification model.

**Trade-off:** the predicate above also counts **non-`BadOpaqueTokenException` programming bugs** toward the failure rate. That is a safe choice to avoid continuing to flood calls when the system is abnormal, yet you must **classify root causes separately** rather than blaming every OPEN breaker on the AS. Complex systems can use typed wrappers for normalized AS errors and a stricter predicate, backed by unit tests ensuring unexpected exceptions are never accidentally counted as successes.

## 11. Java: `CircuitBreakingOpaqueTokenIntrospector`

The decorator performs two jobs:

1. Delegates token verification to `delegate.introspect(token)` through the CircuitBreaker.
2. When the breaker denies calls (`CallNotPermittedException`), throws **`OAuth2IntrospectionException`** so the authentication layer knows **verification is unavailable**, not that the token is invalid.

```java
package example.security;

import java.util.Objects;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CircuitBreakingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final CircuitBreaker breaker;

    public CircuitBreakingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, CircuitBreaker breaker) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.breaker = Objects.requireNonNull(breaker, "breaker");
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            // Supplier trả về principal chỉ khi delegate đã kiểm token.
            return CircuitBreaker.decorateSupplier(
                breaker, () -> delegate.introspect(token)).get();
        } catch (CallNotPermittedException denied) {
            // Breaker OPEN: chưa có kết luận về hiệu lực token.
            // Không dùng BadOpaqueTokenException và không tạo principal.
            throw new OAuth2IntrospectionException(
                "Token verification temporarily unavailable", denied);
        }
    }
}
```

**What this code deliberately avoids:**

- Never creates a fallback `OAuth2AuthenticatedPrincipal` from an old `sub` or `X-User-ID` header.
- Never infers `active:false` when the breaker rejects.
- Never logs the raw `token` in exception messages.
- Never decodes opaque access tokens as JWTs.
- Never mixes Orders authorization policies into AS dependency statistics.
- Never treats `CallNotPermittedException` as a reason to immediately retry against another AS.

**This is a synchronous decorator**, matching `OpaqueTokenIntrospector.introspect(String)` on the Servlet stack. For WebFlux/Reactor, use reactive-compatible operators/circuit breakers and Reactor security context; never copy synchronous code onto an event loop.

## 12. Spring Boot Wiring: Using the Right AS and Right Breaker

Example configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**`client-id`/`client-secret` are the RS's credentials for calling introspection**, distinct from any `client_id` appearing in an OAuth client's token metadata. The secret must come from an appropriate secret manager/environment injection and never appear in repositories/logs/metrics.

Creating the `OpaqueTokenIntrospector` bean used by Spring Security:

```java
package example.security;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueTokenResilienceConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret,
        CircuitBreaker asIntrospectionCircuitBreaker
    ) {
        // Spring Security 6.5+ hỗ trợ builder này;
        // kiểm phiên bản Spring Security thực của dự án.
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new CircuitBreakingOpaqueTokenIntrospector(
            delegate, asIntrospectionCircuitBreaker);
    }
}
```

**Bean wiring notes:**

- Declaring a custom `OpaqueTokenIntrospector` bean usually causes Spring Boot auto-configuration to **back off**, yet `SecurityFilterChain` must actually use that bean.
- If the chain explicitly configures a different introspector, the breaker **will not run** even though the bean exists.
- Never inject `OpaqueTokenIntrospector` into the constructor of the bean defining that same interface (causes circular/self-reference).
- With multiple AS/tenants/regions, consider a breaker per trusted AS dependency; never create a breaker per request.
- The `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder belongs to modern releases; check your active version instead of blindly swapping dependencies.

**Wiring alone does not provide timeouts.** Configure the delegate's HTTP transport via the version-appropriate API and verify it against a test AS stub.

## 13. `SecurityFilterChain` Must Still Enforce Authorization

A breaker does not replace OAuth security setup. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ phù hợp API không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Scopes from the AS are mapped by Spring Security opaque Resource Server by default into `SCOPE_...` authorities. However, **scope is not audience** and **scope does not replace object ownership**. User A's `orders.read` token must not read User B's order if domain policy forbids it.

**The configuration above does not automatically check audience**. When `aud` is required, add a policy validation decorator **outside the breaker** so wrong-audience tokens do not make the breaker think the AS failed. If the AS requires sender-constrained tokens, check DPoP/mTLS on the current request, not just introspection.

## 14. HTTP Mapping: 401, 403, and 503 Must Remain Distinct

| Condition | Meaning | Client response direction |
| --- | --- | --- |
| No Bearer token on protected route | Unauthenticated | **401** |
| AS returns `active:false` | Token not recognized by AS | **401 `invalid_token`** |
| AS verifies token, but `aud` is wrong | Token not meant for this RS | Typically **401 `invalid_token`** |
| AS verifies token, scope missing | Authenticated, lacks permission | **403 `insufficient_scope`** or 403 per policy |
| Valid token, wrong object/tenant | Missing business permission | **403/404** per policy |
| Breaker OPEN and no valid cache | **Unable to verify token** | **503** via custom dependency error mapping |
| AS timeout/5xx and no valid cache | **Unable to verify token** | Possibly **503** via custom handler |
| Breaker HALF_OPEN probe cap reached | Request lacks permit | **503**, not invalid token |

Spring Security has related exceptions/handlers:

- `BadOpaqueTokenException`: opaque token not accepted.
- `OAuth2IntrospectionException`: general introspection error.
- `OpaqueTokenAuthenticationProvider` in current releases translates `BadOpaqueTokenException` into `InvalidBearerTokenException`.
- Other `OAuth2IntrospectionException`s may become `AuthenticationServiceException`.
- `BearerTokenAuthenticationEntryPoint` is the HTTP authentication failure path; to return **503 for dependency unavailable**, you need a **tested custom mapping**.

**Do not promise Spring Security returns 503 by default for every AS error.** Test with an AS stub and your exact version; exceptions inside authentication filters might bypass Spring MVC's `@ControllerAdvice`.

## 15. Java: Keeping Dependency Errors at the HTTP Layer Without Leaking Tokens

An illustrative `AuthenticationEntryPoint`:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

@Configuration
class AuthenticationFailureConfiguration {
    @Bean
    AuthenticationEntryPoint safeBearerEntryPoint() {
        AuthenticationEntryPoint normal =
            new BearerTokenAuthenticationEntryPoint();

        return (request, response, failure) -> {
            if (failure instanceof AuthenticationServiceException) {
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setHeader("Cache-Control", "no-store");
                response.setCharacterEncoding("UTF-8");
                response.setContentType("application/json");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            normal.commence(request, response, failure);
        };
    }
}
```

Wiring the handler into `oauth2ResourceServer`:

```java
// Fragment nằm trong bean SecurityFilterChain ở mục 13:
http.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationEntryPoint(safeBearerEntryPoint)
    .opaqueToken(Customizer.withDefaults()));
```

This fragment assumes the `safeBearerEntryPoint` bean/variable is injected; do not copy two separate `oauth2ResourceServer` blocks side by side without verifying chain structure. With multiple filter chains, apply the handler to the **right chain**. Cases with exceptions other than `AuthenticationServiceException` or thrown directly by a custom transport also require matching error-path tests.

**Never echo `failure.getMessage()` or causes from the AS** in public response bodies, as they may reveal internal endpoints, client secrets, or token metadata. `verification_unavailable` is a fixed application error code, **not Bearer `invalid_token`**.

## 16. Retries and Circuit Breakers: Ordering Changes Statistical Samples

Retries can overcome **transient network glitches**, yet easily trigger a **retry storm** when the AS is overloaded:

```text
Incoming API rate = 500 request/giây
Retry policy      = 2 retries sau lần đầu (tối đa 3 attempts)
Nếu toàn bộ request đều timeout:
Outbound AS rate có thể tiến tới 1500 attempts/giây
chưa kể các region/RS khác.
```

Two common orderings:

| Ordering | How the breaker measures | Risk |
| --- | --- | --- |
| **Breaker outside Retry** | One business introspection operation is recorded after multiple attempts | Slower to detect per-attempt faults; requests hold threads longer |
| **Retry outside Breaker** | Each attempt goes through the breaker; breaker sees multiple failures | OPENS faster, yet retries within the same request can add load |

**There is no universally safe default ordering for every system**. For online authentication, it is usually best to have **very few or zero retries on the request path**, especially when deadlines are tight and the AS runs behind a load balancer with multiple replicas.

If using retries:

- Only retry **transport/5xx/429 errors per policy**, never `BadOpaqueTokenException`/`active:false`.
- Never retry wrong audience/scope or RS 401 credential errors.
- Cap attempts, total deadline, and jittered backoff.
- Prevent retries across multiple RS instances from creating synchronized traffic spikes.
- Half-open probes must cap attempts so a single probe does not fire multiple unintended requests.
- When the breaker is OPEN, **never** loop retries on `CallNotPermittedException`; circuit state is not an error fixed by an immediate retry.

## 17. Bulkhead: Breakers Do Not Cap Concurrency

Resilience4j **CircuitBreaker records outcomes**, yet while CLOSED it does not limit how many threads/requests enter concurrently. For example, `slidingWindowSize = 20` **does not** mean only 20 concurrent requests are allowed.

A **Bulkhead** caps concurrent calls/queues; HTTP client connection pools also enforce their own resource limits.

```mermaid
flowchart LR
    C["API requests"] --> B["Bulkhead/connection limit"]
    B --> CB["Circuit breaker"]
    CB --> HTTP["HTTP client\nconnect + read timeout"]
    HTTP --> AS["AS introspection"]
    B -- "No permit" --> RESP["Resource exhausted\nfail closed / dependency error"]
    CB -- "OPEN" --> RESP
```

| Layer | Role | Does not replace |
| --- | --- | --- |
| **Circuit breaker** | Stops calling dependency when failure/slow rates rise | Timeouts, concurrency caps |
| **Semaphore bulkhead** | Limits concurrent AS calls | Token validation |
| **Connection pool** | Bounds sockets/reuses TCP/TLS | Business authorization |
| **Timeout** | Prevents infinite network waits | Circuit-breaker statistical state |
| **Retry** | Retries short-lived errors within budget | AS granting permissions |
| **Introspection cache** | Reduces AS queries within TTL | Revocation consistency |

A bulkhead rejection must map to **verification/resource unavailable**, never turning into fake `active:true` or `active:false`. Measure metrics carefully to tell whether an OPEN breaker stems from AS faults or an under-provisioned bulkhead on the RS itself.

## 18. Positive Introspection Cache: Using It When the Breaker Is OPEN

A **positive cache** can store `active:true` results from the AS for a bounded window. This is a **policy accepting revocation lag**, not an exemption from authentication.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant Cache as Verified introspection cache
    participant CB as Circuit Breaker
    participant AS as Authorization Server
    C->>RS: Bearer T1 request #1
    RS->>Cache: lookup T1
    Cache-->>RS: miss
    RS->>CB: call AS
    CB->>AS: POST /introspect T1
    AS-->>CB: active=true (T1)
    CB-->>RS: Verified principal
    RS->>Cache: store TTL + issuer/caller
    RS-->>C: Authenticated response sau authorization
    Note over AS: AS bị lỗi, breaker OPEN
    C->>RS: Bearer T1 request #2
    RS->>Cache: lookup T1
    alt Positive cache còn TTL
        Cache-->>RS: verified metadata trong giới hạn policy
        RS-->>C: Chỉ sau aud/scope/ownership checks
    else Cache hết TTL hoặc miss
        RS->>CB: call
        CB-->>RS: rejected (OPEN)
        RS-->>C: 503 verification_unavailable
    end
```

**Mandatory rules when caching `active:true`:**

- Key by **issuer/AS + protected token fingerprint + RS introspection caller + policy projection**. Never cache by `sub` alone.
- TTL **must not exceed `exp`** if provided by the AS, and must not exceed the security boundary of the **revocation SLO**.
- Never extend TTL during AS timeouts, even when the breaker is OPEN.
- Never share AS metadata across different RS instances when caller/audience disclosures differ.
- When returning a positive cache entry, enforce current **audience, scope, policy version, and object-level authorization**.
- Sender-constrained tokens still require **per-request proof checks**.

**Important:** if "immediate revocation" is a strict invariant, a positive cache lacking strong invalidation will not satisfy it. You must engineer consistency, event invalidation, or require online verification for high-risk operations.

## 19. Negative Caching and `active:false` While the Breaker Is Open

**`active:false`** has several possible causes per RFC 7662: the token never existed, expired, was revoked, or falls outside the introspection caller's scope. The AS intentionally avoids disclosing the exact reason in standard responses.

| Stored state | Usable when breaker is OPEN? | Notes |
| --- | --- | --- |
| **Positive cache within TTL** | Possibly, per approved policy | Accepts finite revocation lag |
| **Expired positive cache** | **No** | Never "stale-forever" |
| **Negative cache `active:false` within TTL** | May continue rejecting token | Does not leak revoked vs. unknown |
| **AS timeout cached as negative** | **Should not** | Network error does not prove token inactive |
| **Unknown token never checked by AS** | No evidence | Deny authentication when breaker is OPEN |

Negative caches should have a **short TTL, entry cap, and eviction policy** so attackers sending endless random tokens cannot exhaust memory. They **do not solve fail-open risks**; they only reduce AS load for credentials already confirmed invalid.

**Never return 401 "revoked" for every request when the breaker is OPEN**. An unchecked token during an AS outage is in a **verification unavailable** state, not a confirmed inactive token.

## 20. Revocation: Token SLOs Differ from Breaker Open Duration

A token may be revoked before expiration; the AS updates token state/refresh family/grant and introspection returns `active:false`. Yet the RS may still hold:

- A positive introspection cache from before revocation.
- An un-synchronized AS replica/cache.
- An in-flight request already authenticated prior to revocation.
- A gateway cache or deployment region that has not yet received invalidation.

**`waitDurationInOpenState` is not a revocation TTL.** It only bounds how long the breaker waits before probing the AS again. **`slidingWindowSize` is also not a token cache size**.

Example timeline:

```text
Tại t0: AS commit revoke token T1.
Tại t0+2s: RS có cache active=true của T1 còn TTL.
Tại t0+5s: Breaker OPEN vì AS timeout.
Tại t0+10s: Cache T1 hết TTL.

=> Sau t0+10s, không dùng lại cache T1 nếu AS vẫn unavailable.
=> Không được gia hạn TTL cache đến khi breaker CLOSE.
=> Revocation SLO phải tính cả cache/replica/region, không
   thể suy từ waitDurationInOpenState.
```

Sensitive APIs (money transfers, data deletion, admin actions) may require **fresh introspection** or additional reauthorization rather than stale caches. This design is an operation-specific **risk-based policy**, not a single breaker setting.

## 21. Multi-Region, Multiple ASes, and Choosing Failure Domains

A system with multiple AS clusters:

```text
Region HCM    -> AS cluster A (issuer-A)
Region SG     -> AS cluster B (issuer-B)
Region EU     -> AS replica A2 (cùng issuer-A, hợp đồng rõ)
```

**Consider separate breakers per failure domain**:

- Per AS cluster or upstream group sharing an SLO, never per token/user.
- Same issuer with multiple AS-published replicas: the load balancer may pick a healthy replica **within the same trust boundary**.
- Different issuers: **never probe tokens across another AS** because doing so leaks credentials and causes token confusion.
- RS instances in each region have their own breaker state; global metrics must surface per-region divergence.
- When using distributed caches, partition properly by issuer/caller/audience and design consistency.

**Opaque tokens generally contain no self-verifiable issuer on decode.** Never take `X-Issuer` from the client to pick an AS introspection endpoint, never probe every AS until one returns `active:true`, and never fall back to JWT acceptance during an AS glitch.

**An RS-side breaker does not directly measure whole-AS cluster health** if an RS sees low traffic or one pod hits a network partition. Observe AS-side metrics, client-auth failures, and replica health to avoid misdiagnosis.

## 22. Sender-Constrained Tokens: DPoP and mTLS Still Must Be Checked

An opaque token may be **Bearer** or bound to a key/certificate:

- **DPoP (RFC 9449):** the AS may return `cnf.jkt`; the RS must verify the current request's proof JWT including signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce where needed, then compare thumbprints.
- **mTLS certificate-bound (RFC 8705):** the RS must verify the client certificate authenticated by the TLS stack/trusted gateway and compare `cnf["x5t#S256"]`.

**A circuit breaker only around `introspect(String token)`** lacks the HTTP method, URI, and proof/cert context to substitute for sender validation.

| Situation | Handling |
| --- | --- |
| AS returns `active=true`, DPoP proof missing | **Reject**, even if breaker is CLOSED |
| AS unavailable, valid DPoP proof present | **Do not** treat proof as evidence the token is active |
| Breaker OPEN, positive cache within TTL, invalid DPoP proof | **Reject** |
| mTLS-bound token without a trusted certificate | **Reject** |
| `cnf` metadata missing under sender-bound policy | **Reject** |

Never downgrade `Authorization: DPoP` to Bearer when the proof is missing. During an AS outage, holding a PoP key does not by itself prove the grant still exists; proof validation and token state are **two independent conditions**.

## 23. Monitoring: What Does an OPEN Breaker Mean to On-Call?

A monitoring dashboard should provide **two views**: AS availability and RS security decisions.

| Metric / event | Helps answer | Alerting |
| --- | --- | --- |
| `circuitbreaker_state` | How long was the breaker CLOSED/OPEN/HALF_OPEN? | Prolonged OPEN, flapping |
| Failure rate and slow-call rate | Is the AS down or slow? | Compare against `minimumNumberOfCalls` |
| `not_permitted_calls` | How many introspections were short-circuited? | Surge causing 503s |
| AS latency p50/p95/p99 | Remote call duration | Never put tokens in labels |
| AS 401 for RS caller | Wrong client secret/cert/permission? | Security/config incident |
| `token_inactive_total` | How many credentials did the AS reject? | Does not mean AS fault |
| `verification_unavailable_total` | How many requests could not check tokens? | Availability incident |
| Positive cache hit/TTL/invalidation | Is cache masking errors/revocation lag? | Protect SLO |
| Half-open probe outcomes | Has the AS genuinely recovered? | Prevent thundering herd |
| Connection pool/bulkhead saturation | Is the RS itself bottlenecked? | Breaker alone will not solve it |

**Never put raw tokens, `sub`, `client_id`, user IDs, URL queries, or secrets in metric labels/logs**. Logs should record correlation ID, server-configured short AS cluster name, route template, outcome category, and latency.

Resilience4j provides an event publisher and metrics integration (often via Micrometer/starter). A `CLOSED → OPEN` transition event should record statistical and dependency causes, **without attaching exception messages that could contain tokens/introspection URLs/response bodies**.

### Health/readiness

An OPEN breaker does not necessarily mean application **liveness** should fail; mass RS restarts can make matters worse. **Readiness** may factor in AS dependency per architecture, yet avoid pulling all RS instances out of the load balancer during a **region-wide AS outage**, causing a cascading outage. Define policy jointly with SRE.

## 24. Unit Test: Breaker Opens Without Fabricating Principals

JUnit 5 example using Resilience4j core, assuming the `CircuitBreakingOpaqueTokenIntrospector` class from Section 11 and corresponding Spring Security types:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class CircuitBreakingIntrospectorTest {

    private CircuitBreaker breaker() {
        var config = CircuitBreakerConfig.custom()
            .slidingWindowSize(2)
            .minimumNumberOfCalls(2)
            .failureRateThreshold(50.0f)
            .waitDurationInOpenState(Duration.ofSeconds(30))
            .recordException(ex -> !(ex instanceof BadOpaqueTokenException))
            .build();
        return CircuitBreaker.of("test-AS", config);
    }

    @Test
    void opensOnDependencyFailuresAndNeverFailsOpen() {
        AtomicInteger outboundCalls = new AtomicInteger();
        OpaqueTokenIntrospector delegate = token -> {
            outboundCalls.incrementAndGet();
            throw new OAuth2IntrospectionException("AS unavailable");
        };

        CircuitBreaker cb = breaker();
        var introspector = new CircuitBreakingOpaqueTokenIntrospector(delegate, cb);

        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T1"));
        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T2"));

        assertEquals(CircuitBreaker.State.OPEN, cb.getState());

        // Không được gọi AS thêm và không trả principal để xác thực.
        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T3"));
        assertEquals(2, outboundCalls.get());
    }

    @Test
    void invalidTokensDoNotTripDependencyBreaker() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Token inactive");
        };
        CircuitBreaker cb = breaker();
        var introspector = new CircuitBreakingOpaqueTokenIntrospector(delegate, cb);

        for (int i = 0; i < 4; i++) {
            assertThrows(BadOpaqueTokenException.class,
                () -> introspector.introspect("unknown-token"));
        }
        assertEquals(CircuitBreaker.State.CLOSED, cb.getState());
    }
}
```

**Key takeaway:** `BadOpaqueTokenException` is still thrown, ensuring invalid tokens are rejected, yet it **does not trip the breaker OPEN** because the AS worked correctly when reporting inactive. Two consecutive `OAuth2IntrospectionException` errors trip the breaker OPEN (under test thresholds). The third call skips the delegate yet also **never becomes a successful Authentication**.

**This is a unit test**; it does not yet prove Spring Boot actually uses the decorator bean, the right AS client secret, or maps HTTP errors to 503.

## 25. Unit Testing HALF_OPEN and Concurrency: Avoiding Flaky Tests

The `HALF_OPEN` state permits only a set number of calls. Tests relying on `Thread.sleep` and real timeouts flake easily on slow CI.

**Test scenarios should include:**

1. Create a fresh breaker per test; avoid shared singletons causing order-dependent tests.
2. Use controlled error conditions to drive the breaker from CLOSED to OPEN.
3. Transition to HALF_OPEN via **test-only state transitions** or a controllable clock provided by your library version's API.
4. Hold one probe at a barrier; send requests exceeding `permittedNumberOfCallsInHalfOpenState`, expecting `CallNotPermittedException` inside the decorator to convert to verification unavailable.
5. Sufficient successful probes → CLOSED; failing/slow probes exceeding threshold → OPEN.
6. Simultaneously assert no principal is created for unpermitted requests.

Example desired conditions:

```text
permittedNumberOfCallsInHalfOpenState = 2

Probe #1: đã được permit, đang chờ AS
Probe #2: đã được permit, đang chờ AS
Probe #3: không có permit -> reject, không gọi AS

Khi #1 và #2 hoàn tất:
  nếu kết quả đạt threshold -> CLOSED
  nếu lỗi/chậm vượt threshold -> OPEN
```

**Never use `HALF_OPEN` as a way to allow "more lenient" authentication**. Every probe still must go through the real AS or a trusted verification source and continue audience/scope/object authorization.

## 26. Integration Testing with an AS Stub: Proving Wiring and HTTP Mapping

A test with an **AS introspection stub** can simulate `active:true`, `active:false`, timeouts, AS 401, and HTTP 503.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot RS + Circuit breaker
    participant AS as AS Introspection Stub
    T->>RS: Bearer T_ACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu object policy đạt
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=false
    RS-->>T: 401 invalid_token; breaker vẫn khỏe
    T->>RS: Bearer T_UNKNOWN khi AS lỗi
    RS->>AS: POST /introspect
    AS--xRS: Timeout / 503
    RS-->>T: 503 sau custom mapping
    Note over RS: Sau đủ failures breaker OPEN
    T->>RS: Bearer T_NEW
    Note over RS: Không gọi AS vì OPEN
    RS-->>T: 503 verification_unavailable
```

**Tests must verify:**

- The real `Spring Security SecurityFilterChain` uses the `CircuitBreakingOpaqueTokenIntrospector` bean, not the default delegate.
- The RS sends **proper POST introspection** to the AS stub with **test RS credentials**, never a production AS.
- `active:false` yields **401** and **is not counted as a dependency failure**.
- An AS 401 for the introspection client is not turned into `invalid_token` for the user.
- AS 5xx/timeouts crossing threshold cause the breaker to OPEN; subsequent requests **do not touch the AS**.
- An OPEN breaker creates no `Authentication`; protected routes never enter controllers.
- `BadOpaqueTokenException` does not open the breaker under the chosen failure predicate.
- The custom `AuthenticationEntryPoint` returns **503** per API contract when verification is unavailable.
- When the AS recovers, HALF_OPEN lets only the configured number of probes through; successful outcomes return the breaker to CLOSED.
- Positive caching, if present, still obeys TTL and revocation SLOs without extending due to an OPEN breaker.

**Spring Security Test `with(opaqueToken())` builds a mock Authentication**, typically bypassing HTTP AS and CircuitBreaker introspection. Use it for controller authorization tests, **not** as proof the breaker/wiring works.

## 27. Fault-Injection and Security Negative Test Matrix

| Test scenario | Expected outcome |
| --- | --- |
| Active token, valid audience/scope | AS verifies; endpoint permits only per object policy |
| Unknown token, AS returns `200 {"active":false}` | 401; breaker adds no dependency failure |
| 100 consecutive invalid tokens | Does not open breaker solely due to invalid tokens |
| AS HTTP 200 missing `active` | Malformed protocol; no access granted |
| AS HTTP 200 wrong-type `active` | Never coerced to true |
| AS HTTP 200 `active:true` but wrong audience | Rejected at RS, not counted as AS fault |
| Active token missing scope | 403, not counted as AS fault |
| Token right scope but different tenant | 403/404, not counted as AS fault |
| AS HTTP 401 due to wrong RS secret | Dependency/caller auth failure, not 401 invalid user token |
| AS HTTP 429 | Proper rate limit/backoff, no retry storm |
| AS HTTP 500 | Circuit breaker records failure |
| AS HTTP 502/503/504 | Circuit breaker records failure |
| TLS certificate hostname mismatch | Fail-closed, never disable TLS validation |
| DNS/connect/read timeout | Fail-closed; record error/latency metrics |
| Breaker OPEN with never-checked token | No AS call; 503, never self-grant permission |
| Breaker OPEN with cached active within TTL | Use only if policy permits; re-check aud/scope/object |
| Breaker OPEN with expired cached active | Do not use, 503 |
| Breaker OPEN with unexpired negative cache `active=false` | Keep rejecting token; do not leak cause |
| Positive cache keyed only by user ID | Test catches mixed token scopes/audiences |
| Per-token breaker | Test/config review catches instance/cardinality explosion |
| HALF_OPEN allows at most N probes | Requests past permit rejected without calling AS |
| All HALF_OPEN probes succeed | CLOSED per threshold |
| HALF_OPEN probes fail/slow | Re-OPENS |
| Slow-call threshold set below actual latency | False opens caught via telemetry |
| Breaker enabled while HTTP client lacks timeouts | Test reveals requests still hang |
| 1,000 concurrent requests while CLOSED | Bulkhead/pool caps protect resources |
| Retry on `active:false` | Test fails: do not retry |
| Immediate retry on `CallNotPermittedException` | Test fails: no busy-loop |
| AS down, custom fallback creates principal | Test fails: never fail-open |
| AS down, fallback to arbitrary JWT decoder | Test fails: token profile/issuer must not widen |
| AS down, entry point returns `invalid_token` | Test catches wrong HTTP mapping |
| AS down, entry point returns 503 | Tested contract outcome |
| AS revokes token while breaker is OPEN | Never extend positive cache past TTL/SLO |
| DPoP-bound token active but missing proof | Reject request |
| mTLS-bound token without verified client cert | Reject request |
| Multi-issuer sends token T1 to non-owning AS | Test catches token leakage/trust failure |
| Actuator exposes raw token/client secret | Security test fails, log redaction catches error |
| Metric labels by user/token value | Cardinality/privacy check fails |
| Liveness fails just because regional breaker is OPEN | Revisit health design to prevent restart storm |

**Use test tokens and an AS stub in authorized environments**; never put raw production credentials into test logs, screenshots, APM, or public bug reports.

## 28. Real-World Scenario: Breaker OPEN During Token Revocation

Suppose Orders API uses opaque T1, and AS grants `orders.read` and `aud=orders-api`. **Specifically for this scenario**, the positive cache has a **20-second TTL** from the last successful verification; the breaker is set to **`waitDurationInOpenState=30s`**, differing from the 5-second illustrative parameter in Section 10 so both independent mechanisms are easy to observe.

| Timestamp | Event | Breaker/cache | Security decision |
| --- | --- | --- | --- |
| **10:00:00** | AS introspects T1 → `active=true` | CLOSED; positive cache T1 expires at 10:00:20 | Permitted after owner check |
| **10:00:03** | AS hits consecutive TCP errors on other tokens | Failure rate rises | Deny access to unverified tokens |
| **10:00:05** | Breaker OPENS after sufficient error samples | New calls blocked; cannot HALF_OPEN until 10:00:35 | 503 if no valid cached active exists |
| **10:00:10** | Client presents T1 before cache expiry | Cache hit within TTL | May allow per policy and revocation SLO |
| **10:00:12** | User revokes T1 at AS | AS updates token state | RS may not see revocation until cache TTL expires |
| **10:00:21** | Cache T1 TTL expired, breaker still OPEN | No valid evidence | **Deny access**, 503 rather than fake 401 revoked |
| **10:00:36** | New request triggers HALF_OPEN, probes T1 at AS | AS returns `active=false` | Probe counts as remote-call success; T1 gets 401 `invalid_token` |
| **10:00:40** | Remaining AS probes succeed | Breaker may CLOSE per threshold | Subsequent requests introspected per policy |

**Timestamps are a hypothetical model**, not recommended config values. If some HALF_OPEN probes remain pending, the breaker may stay HALF_OPEN; if probes fail, it re-OPENS. The key point is that **breaker state must never be used to infer whether a token is valid or revoked**, and **cache TTL never auto-extends** because the breaker is OPEN.

## 29. Runbook: Investigating an OPEN Breaker Without Disabling Authentication

### Step 1 — Determine incident scope

Check breaker state by AS cluster/region, AS request latency, 401s from AS aimed at the introspection caller, timeouts/5xx, bulkhead saturation, and `verification_unavailable` request counts. Identify whether one pod, a whole region, or the entire AS is impacted.

### Step 2 — Separate invalid tokens from dependency errors

`active:false` from the AS is an authoritative verdict on the token; it does not trip the breaker OPEN. HTTP 401 **from the AS** due to a wrong RS client secret is **the RS's** credential fault, distinct from HTTP 401 **from the RS** returned to an OAuth client for an invalid token. Inspect dependency categories and safe correlation IDs without logging raw tokens.

### Step 3 — Inspect AS infrastructure and HTTP client

Check DNS, TLS chain/hostname, secret rotation, quotas/rate limits, connection pool, timeouts, AS dependency databases, and regional routing. Never drop TLS validation, never raise retries indefinitely, and never send raw tokens to a different AS.

### Step 4 — Verify breaker configuration

Check `minimumNumberOfCalls`, sliding window, failure/slow thresholds, `waitDurationInOpenState`, half-open permits, and exception predicates. A predicate counting invalid tokens as failures opens the breaker falsely; a predicate treating network exceptions as successes masks an AS outage.

### Step 5 — Check caches and revocations

Measure remaining positive cache TTLs and invalidation speed, AS replica lag, and revocation SLOs. **Never extend old TTLs** just to maintain availability. Especially for high-risk operations, consider enforcing fresh verification.

### Step 6 — Recovery and regression

Fix AS/TLS/secrets/config and observe HALF_OPEN probes returning to CLOSED. Write integration tests reproducing the root cause, 503/401 mappings, and negative tests; **never enable `permitAll()` or create default principals**. Manually resetting a breaker risks sending a burst of traffic to the AS and must follow a bounded runbook.

## 30. Pre-Production Deployment Checklist

- Resource Server actually uses **`oauth2ResourceServer().opaqueToken()`** and calls the AS over HTTPS with client auth.
- **Circuit breaker wraps only the AS introspection dependency**, not scope/audience/object authorization in a way that skews failure metrics.
- Breaker scoped per **AS failure domain/cluster**, never created per token/user.
- `active:false` and `BadOpaqueTokenException` treated as **successful AS replies**, while the token is still rejected.
- RS caller timeout/TLS/AS 5xx/AS 401 errors classified as **verification failures**, not user token revoked.
- When breaker is OPEN, **`CallNotPermittedException` creates no Authentication**; maps to dependency unavailable.
- Clients receive 401 invalid token distinct from 403 insufficient scope and 503 verification unavailable, with tested custom handlers.
- `CircuitBreakerConfig` sets window, `minimumNumberOfCalls`, failure/slow thresholds, OPEN wait, and HALF_OPEN permits aligned with SLOs.
- HTTP client enforces **finite connect/read timeouts**; the breaker does not replace timeouts.
- **Bulkhead/connection pool** caps concurrency; the breaker does not limit concurrent threads itself.
- Retries are minimal and bounded; never retry inactive/wrong audience/missing scope.
- Introspection caching (if used) uses **issuer + token fingerprint + RS caller/policy**, TTL, and revoke SLO; never stale-extends on AS faults.
- AS outages never cause the RS to probe JWTs or other ASes outside the trust contract.
- Sender-constrained tokens still verify **DPoP/mTLS proofs on every request**, including cache hits.
- Never log bearer tokens, `client_secret`, introspection bodies, full principals, or PoP keys.
- Unit tests cover CLOSED/OPEN/HALF_OPEN and exception classification; integration/chaos tests cover AS stubs.
- Metrics/health distinguish circuit OPEN, AS outage, invalid tokens, stale caches, and regional errors.
- Readiness/liveness checks do not trigger restart/drain storms during regional AS faults.
- Runbooks for secret rotation, TLS failures, rate limiting, and safe breaker recovery have been rehearsed.

## 31. Self-Check Questions

1. What does a circuit breaker help with when AS introspection is slow or unavailable?
2. Why does **an OPEN breaker not prove a token is invalid**?
3. How do the three states **CLOSED, OPEN, and HALF_OPEN** differ?
4. When the AS returns HTTP 200 with `{"active":false}`, should Resilience4j count that as an infrastructure error or a remote-call success?
5. What is the difference between `recordException(...)` returning false and `ignoreException(...)`?
6. How do `minimumNumberOfCalls` and `slidingWindowSize` affect when a breaker opens?
7. Why doesn't `slowCallDurationThreshold` automatically abort slow HTTP requests?
8. Does a breaker limit concurrent AS calls while CLOSED? What else is needed?
9. When `CallNotPermittedException` occurs, why should the wrapper throw a verification unavailable error rather than `BadOpaqueTokenException`?
10. When can an unexpired positive introspection cache be used while the breaker is OPEN? What is the revocation risk?
11. Why shouldn't you cache tokens by `sub`?
12. Why shouldn't you retry `active:false` or AS 401 errors for RS credentials?
13. Is `@ControllerAdvice` guaranteed to catch authentication errors inside security filters?
14. How do you write an integration test proving the third request **does not call the AS** once the breaker is OPEN?
15. HALF_OPEN allows only a set number of permits; how must excess requests be handled?
16. If self-contained JWTs do not need online introspection, what role does the circuit breaker here play? Can you arbitrarily fall back from opaque to JWT when the AS fails?
17. Why is a valid DPoP proof still **insufficient** when the AS is unavailable and no valid cached token exists?
18. What problems do per-user or per-token breakers cause for memory, metrics, and privacy?
19. What is the difference between **revocation TTL/SLO** and **breaker open-wait**?
20. How should a prolonged OPEN circuit breaker affect RS readiness and liveness?

**Key takeaway:** **A circuit breaker protects the call from Resource Server to Authorization Server; it does not replace the Authorization Server in deciding token validity.** For opaque access tokens, **`active:false` is an unaccepted-token verdict that is still a valid reply from the AS**, whereas **timeouts/5xx/`CallNotPermittedException`** represent **verification unavailable**. When the breaker is OPEN, **fail closed**: deny access unless a **verified introspection result still within its policy TTL** exists; never extend caches to dodge an AS outage. Combine the breaker with **timeouts, bulkheads, bounded retries, cache/revocation SLOs, audience/scope/object authorization, sender proofs where applicable, HTTP 401/403/503 mapping, testing, and observability**.

**Official references and RFCs:**

- Resilience4j — *CircuitBreaker*: https://resilience4j.readme.io/docs/circuitbreaker
- Resilience4j — *CircuitBreakerConfig source*: https://github.com/resilience4j/resilience4j/blob/master/resilience4j-circuitbreaker/src/main/java/io/github/resilience4j/circuitbreaker/CircuitBreakerConfig.java
- Resilience4j — *Bulkhead*: https://resilience4j.readme.io/docs/bulkhead
- Resilience4j — *Retry*: https://resilience4j.readme.io/docs/retry
- Spring Cloud CircuitBreaker — *Resilience4j integration*: https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenIntrospector API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
