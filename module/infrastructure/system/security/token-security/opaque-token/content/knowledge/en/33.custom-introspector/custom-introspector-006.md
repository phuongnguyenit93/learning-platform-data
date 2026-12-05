# Mapping Introspection Errors

When an **OAuth 2.0 Resource Server (RS)** receives an **opaque access token**, it typically cannot decode the token itself to derive identity, scope, or expiration as with a self-contained JWT. Instead, the RS sends the token to the **Authorization Server (AS)** or a delegated verification service via **OAuth 2.0 Token Introspection (RFC 7662)**. The AS's response determines whether the RS has sufficient evidence to create an `Authentication`. However, **not all introspection failures carry the same meaning**.

**Mapping introspection errors** is the process of classifying, preserving, and translating the AS result into **true-to-nature** security behavior and HTTP responses: an invalid token normally leads to **401 `invalid_token`**; a valid token with insufficient permissions for the operation normally leads to **403**; AS timeouts, TLS errors, rejected RS introspection credentials, or HTTP 5xx are **verification/dependency errors**, and must **never be equated with the token having been revoked**. When verification cannot be performed, the system must **grant no access**, yet may need to return **503** according to the API contract and tested exception handling mechanism.

This lesson belongs to the **Custom introspector** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is to design an error mechanism for opaque tokens in Spring Security, linking it with scope, audience, expiry, revocation, introspection caching, fault tolerance, and differences from JWTs. The content primarily uses **Spring Security Servlet/MVC**; exception types and Java code are identified according to modern Spring Security, but must be checked against the project version. **SPECIAL_NOTE has no additional constraints.**

> **Invariant rule:** **`active:false` is an authoritative conclusion from the AS in the caller's context**, whereas **an AS timeout is the absence of a conclusion**. Neither case may create an `Authentication`, but they **must not be conflated into a single error type**, must not mark the token `active:true` on their own, must not extend cache past TTL, and must not expose sensitive data in responses/logs.

## 1. Why Is "Mapping Errors" a Security Problem, Not Just Exception Handling?

Suppose the AS experiences a 20-second outage. There are three ways to react:

| Handling approach | Consequence | Assessment |
| --- | --- | --- |
| Catch every exception and create a default principal | Forged tokens, revoked tokens, or wrong-audience tokens can enter the API | **Fail-open, strictly forbidden** |
| Catch every exception and return `401 invalid_token` | Grants no access, but equates downtime with an invalid token; clients may unnecessarily log out/re-authorize | **Secure but semantically wrong, causing operational issues** |
| Distinguish invalid tokens from dependency unavailable, granting no access in both | Clients/monitoring understand accurately; retries, alerts, cache, and SLOs are handled in a controlled manner | **Recommended design** |

Error mapping affects:

1. **Authentication:** is a valid `SecurityContext` created or not?
2. **Access rights:** does the token have the right audience, scope, and subject?
3. **Client experience:** require re-login or retry once infrastructure recovers?
4. **Fault tolerance:** how are timeouts, circuit breakers, retry/backoff, and caching handled?
5. **Revocation:** `active:false` after revocation must be reflected within the SLO, not masked by a fallback.
6. **Information security:** public errors must not disclose token existence, `sub`, `client_id`, or RS credentials.
7. **Investigation:** 401s due to invalid tokens must be measured separately from 5xx/503s due to AS incidents.

**Do not fix a 401/503 error with `permitAll()`**, by attaching a default `ROLE_USER`, or by accepting tokens when the AS is unreachable. Such approaches turn an availability failure into a security vulnerability.

## 2. Four Boundaries and Four Places Where Errors Can Occur

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization: Bearer T1"| RS["Spring Resource Server"]
    RS --> BR["BearerTokenResolver"]
    BR --> AP["OpaqueTokenAuthenticationProvider"]
    AP --> IN["Custom / SpringOpaqueTokenIntrospector"]
    IN -->|"POST /introspect; RS credentials"| AS["Authorization Server"]
    AS --> IN
    IN --> AP
    AP --> AUTH["Authentication + authorities"]
    AUTH --> POL["Audience, scope, object policy"]
    POL --> HANDLER["Business API"]
```

| Boundary | Typical errors | Who should handle it? |
| --- | --- | --- |
| **Client → RS, credential parsing** | Missing Bearer, malformed header, duplicate token headers | `BearerTokenResolver` / authentication filter |
| **RS → AS, network and caller auth** | Timeout, DNS/TLS, expired RS secret, AS 429/5xx | HTTP client + introspector + infrastructure error mapping |
| **AS → RS, token state and schema** | `active:false`, malformed JSON, missing required metadata | `OpaqueTokenIntrospector` + token-level policy |
| **RS → service, authorization** | Valid token but wrong audience, missing scope, non-ownership of object | Authentication policy, `SecurityFilterChain`, method/domain authorization |

Do not wrap all four steps in a single `catch (Exception)` and return the same response. Malformed input does not need to be sent to the AS; a transport error does not mean the token is invalid; lacking business permission does not mean authentication failed.

## 3. RFC 7662: HTTP 200 and `active` Are Two Distinct State Layers

An introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_demo_T1&token_type_hint=access_token
```

When the token is still valid, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

When a token is **not active, does not exist at the AS, or the caller is not authorized to introspect that specific token**, RFC 7662 specifies that an **authenticated and properly formatted introspection query** must receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Two common misconceptions to avoid:**

- **An introspection HTTP 200 means the AS processed the request at the protocol layer**, it does **not** prove the token is active. You must check JSON `active`.
- **`active:false` does not indicate why**: expired, revoked, unknown token, or caller not permitted to view the token. The RS must not infer a username, client, or detailed reason from such a response.

RFC 7662 requires the **`active`** (Boolean) field. Fields such as `scope`, `aud`, `sub`, `client_id`, and `exp` are **optional in the standard**, though they may be **required by the RS's own contract** for authorization checks.

## 4. RFC 7662: HTTP 401 from the AS Does Not Mean the User's Token Is Invalid

RFC 7662 Section 2.3 separates **introspection endpoint errors** from **inactive tokens**:

| AS → RS result | True meaning | Must not infer |
| --- | --- | --- |
| `200 {"active":false}` | AS does not recognize the token for this caller | Do not infer the token was definitely revoked |
| **401** when RS uses wrong client credentials | **RS introspection client authentication was rejected** | Do not infer the end user's access token is invalid |
| **401** when RS uses an invalid/unauthorized bearer credential for introspection | Credential/permission **of the RS caller** is invalid | Do not treat this credential as the user's token |
| **403** if the AS implements this policy | Caller/endpoint not allowed per AS contract; check implementation | Do not interpret on your own as missing scope for the protected API |
| **429** | AS/gateway rate-limit or capacity policy | Do not mark the token inactive |
| **500/502/503/504** | Dependency/AS/network error | Grant no access, but do not declare the token revoked |
| **204, empty 200, malformed JSON** | Protocol/response contract invalid | Do not treat as an active token |

**Distinguish the two Authorization headers**:

- **Client → RS**: `Authorization: Bearer T1`, the credential to verify.
- **RS → AS**: `Authorization: Basic ...` or an AS-allowed mechanism, the credential authenticating the **Resource Server caller**.

If the AS returns 401 for the introspection request, there is no basis to conclude T1 was revoked. Operations needs to check **RS client registration, secret/certificate, tenant, and introspection permissions**.

## 5. Comprehensive Error Matrix: Source, Decision, and HTTP Response

| What happens | Internal error group | Token accepted? | Commonly applied RS → Client HTTP |
| --- | --- | --- | --- |
| No token on protected route | `missing_credential` | No | **401** Bearer challenge |
| Malformed Bearer or duplicate Authorization | `invalid_request` | No | **400** per resolver/policy |
| AS returns `active:false` | `invalid_token` | No | **401 `invalid_token`** |
| AS confirms token, but metadata has wrong audience | `invalid_token_for_resource` | No | Usually **401 `invalid_token`** |
| AS active, aud valid, scope missing | `insufficient_scope` | Authenticated, but denied | **403** |
| AS active, scope valid, user does not own object | `object_access_denied` | Authenticated, but denied | **403/404** per policy |
| AS timeout, TLS/DNS error | `dependency_unavailable` | No | Can be **503** once mapping is configured |
| AS returns 401 for RS caller | `introspection_client_auth_failure` | No | **5xx/503** at RS, alert security/operations |
| AS returns 429 | `introspection_rate_limited` | No | **503** or normalized dependency error; rate limit at RS itself is 429 |
| AS returns 5xx | `introspection_upstream_error` | No | **502/503** per service contract |
| Invalid JSON response | `introspection_protocol_error` | No | Dependency/protocol error; grant no access |
| `active:true` cache still within TTL during temporary AS error | `cached_validation` | Possible per **pre-approved policy** | Continue authorization if cache is still valid; no fail-open |
| Cache TTL expired and AS errors | `verification_unavailable` | No | **503** or configured dependency error |

**These HTTP statuses are design targets**, not a guarantee that default Spring Security distinguishes every error category as shown in the table. Turning `AuthenticationServiceException` into **503** requires configuration and integration tests; by default some configurations may return **401/challenge or another server error**.

## 6. Spring Security Classes to Know When Mapping Errors

On **Spring Security Servlet** with opaque tokens, the key components are:

| Type | Role |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Extracts credentials from the request and performs authentication |
| `OpaqueTokenAuthenticationProvider` | Calls the introspector and converts a verified principal into an Authentication |
| `OpaqueTokenIntrospector` | Interface `introspect(String token)` |
| `SpringOpaqueTokenIntrospector` | Implementation calling the AS per RFC 7662 |
| `OAuth2AuthenticatedPrincipal` | Metadata/authorities from successful introspection |
| `BearerTokenAuthentication` | Successful Authentication for an opaque bearer |
| `BadOpaqueTokenException` | Signals an invalid opaque token |
| `OAuth2IntrospectionException` | General introspection exception; includes `BadOpaqueTokenException` as a subclass |
| `InvalidBearerTokenException` | Authentication failure representing an invalid Bearer token |
| `AuthenticationServiceException` | Authentication failed because the verification system/service encountered an error |
| `AuthenticationEntryPoint` | Handles the response when authentication fails at the HTTP layer |
| `BearerTokenAuthenticationEntryPoint` | Generates a Bearer challenge per RFC 6750 |
| `AccessDeniedHandler` | Handles an authenticated caller with insufficient permissions |

**Exact point about the exception hierarchy:** `BadOpaqueTokenException extends OAuth2IntrospectionException`; both are **runtime exceptions**, not `AuthenticationException`. The **`OpaqueTokenAuthenticationProvider`** class translates them into exceptions belonging to the Spring Authentication pipeline.

Do not write:

```java
// SAI: thứ tự catch này khiến nhánh BadOpaqueTokenException không thể đạt.
try {
    return delegate.introspect(token);
} catch (OAuth2IntrospectionException failure) {
    // Bao trùm cả BadOpaqueTokenException.
    handleDependencyError(failure);
} catch (BadOpaqueTokenException invalid) {
    handleInvalidToken(invalid);
}
```

You must **catch the subclass first**, then the parent exception.

## 7. How OpaqueTokenAuthenticationProvider Translates Exceptions

According to current Spring Security source code, `OpaqueTokenAuthenticationProvider` has logic equivalent to:

```java
// Pseudocode rút gọn diễn đạt ý nghĩa, KHÔNG copy nguyên source thư viện.
try {
    principal = introspector.introspect(bearerToken);
} catch (BadOpaqueTokenException invalid) {
    throw new InvalidBearerTokenException("Invalid token", invalid);
} catch (OAuth2IntrospectionException dependency) {
    throw new AuthenticationServiceException(
        "Unable to verify access token", dependency);
}
```

Key outcome:

```mermaid
flowchart TD
    T["OpaqueTokenIntrospector.introspect(T1)"] --> R{"Kết quả?"}
    R -- "Principal hợp lệ" --> A["BearerTokenAuthentication"]
    R -- "BadOpaqueTokenException" --> B["InvalidBearerTokenException"]
    R -- "OAuth2IntrospectionException khác" --> D["AuthenticationServiceException"]
    B --> EP["AuthenticationEntryPoint\nBearer invalid_token / 401"]
    D --> CP["Custom dependency error mapping\n503 nếu đã cấu hình"]
    A --> AUTH["Scope, audience, object authorization"]
```

**Not every `RuntimeException` is automatically normalized by the provider**. A programming bug in a custom converter or a parse error outside handled branches may surface as a different server error. You must **test malformed responses/schemas** and avoid trying to turn every `NullPointerException` into an invalid token.

**Important:** exception messages from the HTTP client/AS may contain URLs, error bodies, or sensitive metadata; when creating a new exception, use a **fixed public message** and keep the cause only in authorized observability pipelines—never echo `getMessage()` directly to the client.

## 8. Proposed Stable Error Taxonomy for Applications

Instead of scattering strings like "timeout" and "invalid" across logs, define **low-cardinality internal error codes**:

| Internal event code | Detection layer | Auto retry? | Operational action |
| --- | --- | --- | --- |
| `token_inactive` | AS introspection | **No**, unless a new request brings a new token | Monitor invalid tokens/replay |
| `wrong_audience` | Token-level RS policy | No | Check resource indicator/AS config |
| `scope_missing` | API authorization | No | Client requests appropriate permissions per consent policy |
| `object_denied` | Domain policy | No | Check owner/tenant/business rule |
| `as_connect_timeout` | HTTP client | Possible **bounded** retry | Alert on latency/reachability |
| `as_read_timeout` | HTTP client | Possible **bounded** retry | Tune timeout/backpressure |
| `as_tls_error` | TLS | Do not blindly retry | Check certificate/hostname/truststore |
| `as_client_auth_error` | AS 401 | Do not retry indefinitely | Check secret/cert/RS registration |
| `as_rate_limited` | AS/gateway 429 | Only per backoff/trusted `Retry-After` and budget | Check quota/capacity |
| `as_5xx` | AS/gateway 5xx | Bounded only | Circuit breaker, on-call |
| `as_protocol_error` | Malformed/empty response | Do not retry indefinitely | Check schema/compatible rollout |
| `as_unavailable_cache_expired` | Cache/circuit breaker | No fail-open | Dependency unavailable |

**These codes are an application taxonomy**, not standard `error` values in RFC 7662 or RFC 6750. They serve **metrics, audits, alerts, and runbooks**; public responses only expose what the contract permits.

Never store raw access tokens, refresh tokens, or `client_secret` alongside error codes.

## 9. Decorating the Introspector to Preserve Error Types

In many systems, the lowest-risk approach is **not rewriting HTTP introspection from scratch**, but wrapping the standard `OpaqueTokenIntrospector` in a decorator. The wrapper can record **non-sensitive** metrics and sanitize exception messages.

```java
package example.security;

import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SafeErrorMappingIntrospector implements OpaqueTokenIntrospector {

    public interface ValidationMetrics {
        void record(String outcome);
    }

    private final OpaqueTokenIntrospector delegate;
    private final ValidationMetrics metrics;

    public SafeErrorMappingIntrospector(
            OpaqueTokenIntrospector delegate, ValidationMetrics metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
            if (verified == null) {
                metrics.record("protocol_error");
                // Delegate trả null không phải bằng chứng token inactive.
                throw new OAuth2IntrospectionException(
                    "Introspection contract violation");
            }
            metrics.record("verified");
            return verified;
        } catch (BadOpaqueTokenException invalid) {
            metrics.record("token_inactive");
            // Giữ đúng subclass để provider chuyển thành InvalidBearerTokenException.
            throw new BadOpaqueTokenException("Invalid access token", invalid);
        } catch (OAuth2IntrospectionException unavailable) {
            metrics.record("verification_unavailable");
            // Giữ class cha để provider chuyển thành AuthenticationServiceException.
            throw new OAuth2IntrospectionException(
                "Access token verification unavailable", unavailable);
        }
    }
}
```

### Invariants of the Decorator

1. **Always call `delegate.introspect(token)` first** before accepting a principal.
2. **`BadOpaqueTokenException` is preserved as a token error**, never converted into a positive result.
3. **Other `OAuth2IntrospectionException` instances are verification errors**, never converted into `BadOpaqueTokenException`.
4. If the delegate **returns null**, treat it as a **contract violation** and fail closed as a verification error rather than creating an empty principal.
5. **Never log `token`**, the introspection body, or `principal.getAttributes()`.
6. Metrics record **static outcome groups**, without adding token, user, or client ID as labels.
7. **Do not catch every `RuntimeException`** to automatically assign an error group; programming bugs must be detected and investigated separately, while still granting no access.

This is an **exception-level classification layer**, and does not by itself distinguish timeouts from TLS/429/AS 401: the standard delegate may wrap HTTP errors inside `OAuth2IntrospectionException`. If root-cause detail is needed, add **telemetry at the HTTP client boundary** or perform controlled **cause-type inspection**, rather than parsing exception strings.

## 10. Mapping Transport Errors: Don't Parse Strings Like "401" or "timeout"

Example of unreliable code:

```java
// SAI: phụ thuộc message của RestClient/JDK/localization/phiên bản.
if (exception.getMessage().contains("401")) {
    throw new BadOpaqueTokenException("Invalid token");
}
```

An AS HTTP 401 at the **introspection endpoint** usually refers to the **RS's credentials**, not the client's Bearer token. The snippet above turns a client secret incident into `invalid_token`.

If you need to classify causes, prefer **typed HTTP statuses** from the transport:

```java
import java.net.SocketTimeoutException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

static String dependencyCategory(Throwable error) {
    Throwable current = error;
    boolean resourceAccessSeen = false;
    for (int depth = 0; depth < 8 && current != null; depth++) {
        if (current instanceof RestClientResponseException http) {
            int code = http.getStatusCode().value();
            if (code == 401 || code == 403) return "as_client_auth_error";
            if (code == 429) return "as_rate_limited";
            if (code >= 500 && code < 600) return "as_5xx";
            return "as_protocol_error";
        }
        if (current instanceof SocketTimeoutException) {
            return "as_timeout";
        }
        if (current instanceof ResourceAccessException) {
            // ResourceAccessException có thể bọc SocketTimeoutException.
            // Tiếp tục duyệt cause để phân loại nguyên nhân cụ thể hơn.
            resourceAccessSeen = true;
        }
        current = current.getCause();
    }
    return resourceAccessSeen ? "as_transport_error" : "verification_unavailable";
}
```

**This is illustrative code for an HTTP stack using Spring `RestClient`/`RestOperations`**; other clients (`WebClient`, Apache HC, JDK HttpClient, Reactor) have different exception types. It assumes the introspector preserves the cause when wrapping. If the transport no longer preserves the status, you must instrument **where the HTTP request is made**, not guess from text.

**Do not use this classifier to fabricate a principal.** It only serves metrics, SLOs, and retry/alert guidance. For AS responses without a typed status or unfamiliar exceptions, the safe category is `verification_unavailable`; never adopt "if the error is unrecognized, let it through."

## 11. Spring Boot Wiring: Custom Introspector Bean and SecurityFilterChain

Sample configuration:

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

**`client-id`/`client-secret` are the RS's credentials used to query the AS**, distinct from the `client_id` of the OAuth client issued the token. Secrets must be injected via an appropriate secret manager/environment, never hardcoded in source/repositories/logs.

Example creating a decorator bean using `SpringOpaqueTokenIntrospector`. The code uses the **`withIntrospectionUri(...)` builder in Spring Security versions that support this API (6.5+)**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueErrorConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        SafeErrorMappingIntrospector.ValidationMetrics safeMetrics =
            outcome -> {
                // Metric với outcome được allowlist, tuyệt đối không log token.
                // TODO: nối vào MeterRegistry / security audit có phân quyền.
            };

        return new SafeErrorMappingIntrospector(delegate, safeMetrics);
    }
}
```

**Do not create two beans of the same type**, causing Spring Boot/Resource Server to accidentally use the raw delegate. If chain configuration explicitly specifies `introspector(...)`, it may take precedence over a registered bean. You need an **integration test proving real requests go through the custom mapping**.

**HTTP client parameters** (connect/read timeout, TLS trust, connection pool, Basic/mTLS auth) must be customized using APIs/mechanisms supported by the specific version; simply declaring the three properties above **does not mean** you have a circuit breaker, retries, or 503 error mapping.

## 12. AuthenticationEntryPoint: Converting Dependency Errors into Controlled 503s

After `OpaqueTokenAuthenticationProvider` converts an introspection failure into `AuthenticationServiceException`, you need an **HTTP authentication failure handler** that knows how to distinguish it from an invalid token. Example:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

@Configuration
class ApiAuthenticationFailureConfiguration {

    @Bean
    AuthenticationEntryPoint safeBearerEntryPoint() {
        AuthenticationEntryPoint bearer = new BearerTokenAuthenticationEntryPoint();

        return (request, response, authException) -> {
            if (authException instanceof AuthenticationServiceException) {
                // Dependency failure: không phát Bearer invalid_token challenge.
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setHeader("Cache-Control", "no-store");
                response.setContentType("application/json");
                response.setCharacterEncoding("UTF-8");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            // InvalidBearerTokenException và các lỗi bearer auth khác:
            bearer.commence(request, response, authException);
        };
    }
}
```

Attach the handler to the chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, AuthenticationEntryPoint safeBearerEntryPoint)
            throws Exception {
        http
            // Chỉ áp dụng nếu API không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(safeBearerEntryPoint)
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**This is an illustrative HTTP policy**, not the Spring Security default. Depending on the version/filter chain, `AuthenticationServiceException` may be handled by another wrapper and exceptions outside `AuthenticationException` may take a different path. An **integration test** must verify that an AS timeout actually returns 503 rather than 401, 500, or another response. For applications with multiple chains, place the handler on the **correct Resource Server chain**.

**Do not return the cause/message from the AS** in public JSON. `verification_unavailable` is a fixed application error code, not `invalid_token` per RFC 6750. If you want to use `Retry-After`, only send it when there is an actual retry policy and a reliable value; do not promise the AS will recover within an unknown timeframe.

## 13. Distinguishing AuthenticationEntryPoint and AccessDeniedHandler

A common mistake: seeing 401/403 and immediately changing `OpaqueTokenIntrospector`. In reality:

```mermaid
flowchart TD
    REQ["Request protected API"] --> CREDS{"Bearer token hợp lệ?"}
    CREDS -- "Không" --> EP["AuthenticationEntryPoint\n401 invalid_token/missing"]
    CREDS -- "AS unavailable" --> DEP["Custom entry point\n503 verification_unavailable"]
    CREDS -- "Có" --> AUTH["Authentication đã xác minh"]
    AUTH --> RIGHTS{"Có scope/authority cần?"}
    RIGHTS -- "Không" --> AD["AccessDeniedHandler\n403"]
    RIGHTS -- "Có" --> OBJECT{"Có quyền trên object?"}
    OBJECT -- "Không" --> O["403/404 theo domain policy"]
    OBJECT -- "Có" --> OK["Controller xử lý"]
```

- **`AuthenticationEntryPoint`** handles unsuccessful authentication: missing credentials, invalid token, or verification service errors routed into the authentication pipeline.
- **`AccessDeniedHandler`** handles denied authorization when the caller already has a suitable authentication.
- **Domain policy** may choose `403` or `404` to limit resource enumeration.
- **MVC global exception handlers** do not necessarily catch errors originating in security filters **before the controller**; do not rely solely on `@ControllerAdvice` to map introspection exceptions.

A missing scope after the token is active is normally **403**, not `active:false` and not an AS error. A wrong audience may be handled during token validation via `BadOpaqueTokenException` (typically 401) or via another policy by design; align with the API contract.

## 14. Checking Audience and Metadata Errors: Never Grant Access When Fields Are Missing

A token with:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "billing-api"
}
```

The token may be active at the AS yet **not intended for the Orders API**. If the RS does not check `aud`, a Billing token could be used against the wrong target. A simple decorator:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class OrdersAudienceIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    OrdersAudienceIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object aud = p.getAttribute("aud");
        boolean allowed = "orders-api".equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains("orders-api")
                && values.stream().allMatch(String.class::isInstance));

        if (!allowed) {
            throw new BadOpaqueTokenException("Token not valid for this resource");
        }
        return p;
    }
}
```

This is a **token-blocking policy at the RS**, so `BadOpaqueTokenException` is chosen as the error for **not accepting the token at the current resource**. However, an **AS timeout must keep `OAuth2IntrospectionException`** and must never use the same exception as wrong audience.

**Example limitation:** the expected audience is hardcoded from **trusted configuration**, not from client-supplied `Host` or `X-Audience`. Multiple audiences/issuers require a strict contract and dedicated routing policy. If `aud` is missing from the response, the AS may intentionally omit metadata; if the RS requires it, **fail closed**, do not assume the audience matches.

## 15. Expiration, Token State, and Schema Errors

The AS may return `active:true` along with `exp`, `nbf`, `iat`, and other fields. In RFC 7662, `active` is an aggregate conclusion issued by the AS according to its policies and known state.

**Setting boundaries of responsibility:**

- **AS** checks token existence, grant status, expiry, revocation, and token binding per its contract.
- **RS** may re-check `exp`/`nbf`, issuer, audience, and schema if policy requires; when caching is used, `exp` helps bound TTL.
- **RS authorization** checks scope, client/subject/tenant, and object permissions.

| Erroneous data | Expected conclusion |
| --- | --- |
| `active:false` | `invalid_token`, do not guess revoked vs expired |
| `active:true` but missing `exp` under a required contract | **Insufficient metadata**; fail closed |
| `exp` has wrong type, e.g., object/array | **Malformed introspection metadata**; do not parse arbitrarily |
| `exp` already passed even though AS says active | Token rejected per RS policy; investigate AS consistency |
| `nbf` in the future | Token not yet valid per RS policy |
| `aud` missing/wrong type | Insufficient evidence for the right RS |
| `scope` missing when route requires `orders.read` | Do not grant scope authority; protected operation is denied |

Spring Security may **normalize `exp` into an `Instant`** after reading a JSON number; converters should not assume they always receive a `Long`. Do not read claims by decoding the opaque string like a JWT. When the response schema is invalid and the parser throws an exception, you must **grant no access** and record an AS–RS contract error (you may need to distinguish operational errors from invalid tokens).

## 16. Designing Introspection Caching: Do Not Turn an Outage into a Revoked Token

**RFC 7662 caching** is a design choice with a trade-off between latency and state freshness. A verified `active:true` result may be used within an **approved short TTL window**, but cannot be refreshed indefinitely when the AS fails.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Bearer T1, request #1
    RS->>Cache: Lookup
    Cache-->>RS: Miss
    RS->>AS: POST introspect T1
    AS-->>RS: active=true, exp, scope, aud
    RS->>Cache: Store positive result theo TTL
    RS-->>C: Response theo authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Bearer T1, request #2
    RS->>Cache: Lookup
    alt Positive cache còn TTL
        Cache-->>RS: Có thể là active=true cũ
        Note over RS: Chỉ dùng trong revocation SLO đã chấp nhận
    else Cache hết TTL
        RS->>AS: Introspect lại
        AS--xRS: Timeout
        RS-->>C: Verification unavailable; không cho phép
    end
```

**Do not mix four states:**

1. **Cache miss**: no result yet, must ask the AS.
2. **Negative cache `active:false`**: the AS previously confirmed the token was inactive at time t.
3. **Dependency error**: the AS did not respond; **not a negative result**.
4. **Expired positive cache TTL**: stale evidence is no longer permitted for use.

### Mandatory Cache Rules

- Cache keys need to account for **issuer/AS, protected token fingerprint, RS introspection caller, policy projection/version**.
- **Do not cache by `sub` or `client_id`**: multiple tokens for the same user/client have different scopes/audiences/bindings/expirations.
- TTL must not exceed `exp` if present and must not exceed the designed **revocation SLO**.
- Do not use unbounded stale-while-revalidate for `active:true` during an AS outage.
- Do not return a cached principal of RS A to RS B if metadata disclosure differs.
- Do not put raw bearer tokens or stable fingerprints into logs or metric labels.
- If a token is sender-constrained, introspection caching **does not replace** DPoP/mTLS proof on the current request.

## 17. Negative Caching, Retries, and Avoiding Token State Probing

`active:false` can occur when a token is expired, revoked, non-existent, or the caller is not permitted to see the token. Negative caching sometimes reduces AS load when attackers send many invalid tokens, but **must not let an attacker easily create unlimited cache entries** causing unbounded memory growth.

**Negative cache design:**

- Short TTL, bounded entry count, and an eviction policy.
- Cache key is a token fingerprint with HMAC/secret key; **never store raw tokens in metrics**.
- Do not store `active:false` to conclude specifically "revoked" or "unknown" when the AS does not provide that.
- Do not cache timeouts/TLS/401 caller auth failures as inactive token results.
- When policy/AS configuration changes, evaluate invalidation/versioning.

**Controlled retries:**

| Error | Retry immediately? | Reason |
| --- | --- | --- |
| `active:false` | **No** | AS already reached a conclusion on the token for the caller |
| AS 401 for RS credentials | **Do not loop indefinitely** | Must fix/rotate credentials |
| Wrong audience/scope | **No** | Change token/permissions or client configuration |
| Timeout or AS 502/503 | Can be **bounded** with jitter | Error may be transient, but must stay within request budget |
| AS 429 | Only per quota/backoff and limit | Retry storms make the AS worse |
| Malformed response | Do not retry indefinitely | May be an incompatibility after a release |
| Circuit breaker open | Do not retry from every request | Reduce pressure on the AS, fail closed |

If `Retry-After` is present, only expose/honor it when it is a trusted header consistent with policy. Do not send raw bearer tokens to another AS just to "retry elsewhere."

## 18. Timeouts, TLS, Credential Rotation, and Circuit Breakers

When the RS depends on online introspection, **verification errors** can become an availability issue for the entire API. The goal is to minimize impact while staying secure.

| Mechanism | What to verify | How is the error mapped? |
| --- | --- | --- |
| Connect timeout | AS unreachable | `verification_unavailable` |
| Read timeout | AS did not reply in time | `verification_unavailable` |
| TLS certificate/hostname | Do not skip CA or hostname verification | Internal `as_tls_error`, API grants no access |
| Introspection client secret | Secret matches AS/tenant/environment, rotation planned | AS 401 → config/caller auth failure, not invalid user token |
| Client certificate mTLS | RS genuinely has the right private key/cert | TLS/RS identity error, do not downgrade to Basic |
| Connection pooling | Do not let a slow AS exhaust all threads | Dependency failure/circuit breaker |
| Retry budget | Do not inflate latency or request rate | Bounded retries and backoff |
| Circuit breaker | When open, do not let tokens through a "shortcut" | Fail closed; can return 503 |
| Regional fallback | Token's AS must match issuer/trust mapping | Do not send tokens to an AS that does not own them |

**There is no single standard timeout for every API**. Values depend on latency budgets and SLOs. Using a valid, non-expired cache per policy is not fail-open; **using an expired stale cache or self-marking active** is what constitutes fail-open.

## 19. Logs, Metrics, and Privacy: Mapping Errors Without Leaking Credentials

Because `OpaqueTokenIntrospector.introspect(String token)` receives the raw bearer token, unsafe logging easily turns error investigation into a secret leak source:

```java
// SAI: có thể ghi bearer token, AS response, client secret và PII.
log.error("Introspection failed token=" + token, exception);

// NÊN: ghi mã lỗi và correlation ID do server tạo.
log.warn("Token verification failed category={} dependency={}",
         "as_timeout", "authorization-server");
```

Minimal security event example:

```json
{
  "event": "oauth.introspection.verification_failure",
  "timestamp": "2026-12-05T10:00:00Z",
  "rs": "orders-api",
  "error_category": "as_timeout",
  "as_cluster": "auth-prod",
  "outcome": "fail_closed",
  "correlation_id": "req-demo-092"
}
```

**Recommended metrics** include counts of `token_inactive`, `wrong_audience`, `scope_denied`, `as_timeout`, `as_client_auth_error`, `as_rate_limited`, `as_5xx`, `as_protocol_error`; introspection latency per region/AS; cache hit/TTL; circuit-breaker state and revocation delay.

**Do not log:**

- Raw `Authorization: Bearer`, access/refresh tokens, client secrets, RS HTTP Basic headers.
- Intact introspection request/response bodies containing `token`, `sub`, `client_id`, or extension claims.
- Private keys/DPoP JWTs, certificate contents, sensitive session IDs.
- Full URLs/queries containing `access_token`.
- Any user ID/token fingerprint as high-cardinality metric labels.

If deep investigation is needed, use **authorized security audits with retention, encryption, and redaction**, and never enable raw HTTP DEBUG logging in production.

## 20. Distinguishing Introspection Errors from RFC 7009 Revocation Endpoint Errors

**RFC 7662** and **RFC 7009** serve two different actions:

| Action | Endpoint | Meaning of HTTP 200 |
| --- | --- | --- |
| **Introspection** | `POST /introspect` | Query processed; must read JSON `active` |
| **Revocation** | `POST /revoke` | Revocation request succeeded at the protocol level **even if the token is invalid/non-existent**, given a valid caller/request |

Do not:

- See revocation HTTP 200 and infer the token **is currently active**.
- See introspection HTTP 200 and ignore `active:false`.
- See AS 401 at introspection and guess the user token **was revoked**.
- Catch every revocation/introspection error and return a generic "invalid_token" JSON, misleading clients.

If a user withdraws consent or an admin revokes a grant, the AS must update the token state; RS introspection receives `active:false` once the state takes effect. Caching/replication can delay revocation reflection and must be measured against the **revocation SLO**, not blamed on HTTP mapping.

## 21. Sender-Constrained Tokens: DPoP/mTLS Errors Are Not an AS Outage

An opaque token can be Bearer or bound to a key/certificate:

- **DPoP (RFC 9449)**: the AS may return `cnf.jkt`; the RS must verify the DPoP proof JWT **on the current request** (signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce per profile) and compare the key thumbprint.
- **mTLS certificate-bound (RFC 8705)**: the RS must verify the real client certificate and thumbprint `cnf["x5t#S256"]`.

| Error | Classification | Must not do |
| --- | --- | --- |
| AS introspection timeout on a DPoP token | `verification_unavailable` | Do not bypass the AS and accept just the proof JWT |
| Token active but missing DPoP proof | Proof/authentication failure | Do not fall back to Bearer |
| DPoP `ath` does not match access token | Invalid proof | Do not treat as missing scope |
| DPoP `jti` replay | Invalid/replayed proof | Do not try another proof to find an acceptable one |
| mTLS client cert not verified | Binding failure | Do not trust an `X-Client-Cert` header from the Internet |
| `cnf` missing when RS requires sender constraint | Token/profile non-compliant | Do not grant access |

**`OpaqueTokenIntrospector` only receives the raw token**; it does not have the full HTTP method, URI, proof JWT, and verified TLS certificate. Therefore, **map DPoP/mTLS errors in a request-aware security component**, and do not try to cram everything into `introspect(String token)`.

## 22. Multi-Issuer and Failover: Do Not Probe Tokens by Sending Them to Every AS

Opaque tokens **do not contain a self-readable and verifiable issuer claim** under a universal JWT standard. With multiple Authorization Servers, error mapping goes wrong if:

```text
Client -> RS: opaque token T1
RS thử AS-A: network error
RS thử AS-B: active=false
RS kết luận "token invalid" và không biết AS-A bị lỗi
```

**What not to do:**

- Read the issuer from a client-supplied `X-Issuer` or URL and send the raw token there.
- Scan every AS in a list until one returns `active:true`.
- Let `active:false` from an AS that does not own the token override the result of the authoritative AS.
- Cache token state by raw value without separating issuer/caller.
- Fall back from opaque introspection to an arbitrary `JwtDecoder` when the AS fails.

**The right approach:** issuer selection must rely on **configuration, a token namespace/registry, or a designed trust mapping flow**, with authentication and auditing; an error at the rightful issuer's AS remains `verification_unavailable` if there is no valid non-expired cache. A token must only be sent to the **issuer authorized to process it**.

## 23. Unit Tests: Token Errors Preserved, Dependency Errors Undistorted

The following unit tests use JUnit 5 and a **fake delegate** to test `SafeErrorMappingIntrospector` without needing an AS connection.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SafeErrorMappingIntrospectorTest {

    @Test
    void inactiveTokenStaysBadOpaqueTokenException() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("AS says inactive");
        };
        List<String> metrics = new ArrayList<>();
        var wrapper = new SafeErrorMappingIntrospector(delegate, metrics::add);

        BadOpaqueTokenException error = assertThrows(
            BadOpaqueTokenException.class,
            () -> wrapper.introspect("synthetic-token"));

        assertEquals("Invalid access token", error.getMessage());
        assertEquals(List.of("token_inactive"), metrics);
    }

    @Test
    void dependencyFailureStaysIntrospectionException() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        List<String> metrics = new ArrayList<>();
        var wrapper = new SafeErrorMappingIntrospector(delegate, metrics::add);

        OAuth2IntrospectionException error = assertThrows(
            OAuth2IntrospectionException.class,
            () -> wrapper.introspect("synthetic-token"));

        assertFalse(error instanceof BadOpaqueTokenException);
        assertEquals("Access token verification unavailable", error.getMessage());
        assertEquals(List.of("verification_unavailable"), metrics);
    }

    @Test
    void verifiedPrincipalIsPassedThrough() {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("sub", "user-123", "aud", "orders-api"),
            List.of());
        OpaqueTokenIntrospector delegate = token -> principal;
        var wrapper = new SafeErrorMappingIntrospector(delegate, outcome -> {});

        assertSame(principal, wrapper.introspect("synthetic-token"));
    }

    @Test
    void nullPrincipalNeverBecomesValidAuthentication() {
        OpaqueTokenIntrospector delegate = token -> null;
        var wrapper = new SafeErrorMappingIntrospector(delegate, outcome -> {});

        assertThrows(OAuth2IntrospectionException.class,
            () -> wrapper.introspect("synthetic-token"));
    }
}
```

**Limitation:** the tests above prove **the decorator's mapping**, not that HTTP transport, AS response schema, Spring provider, or HTTP error handlers are wired. Each layer requires a different type of test.

## 24. Provider Unit Tests: BadOpaqueTokenException Differs from Verification Errors

You can directly verify that Spring's `OpaqueTokenAuthenticationProvider` turns the two introspection exception types into two distinct `AuthenticationException` types:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SpringProviderMappingTest {

    @Test
    void badOpaqueTokenBecomesInvalidBearerToken() {
        OpaqueTokenIntrospector introspector = token -> {
            throw new BadOpaqueTokenException("inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(introspector);

        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("bad")));
    }

    @Test
    void dependencyErrorBecomesAuthenticationServiceError() {
        OpaqueTokenIntrospector introspector = token -> {
            throw new OAuth2IntrospectionException("AS unreachable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(introspector);

        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(new BearerTokenAuthenticationToken("t1")));
    }
}
```

**Why write this test?** There is no need to guess from exception names which error automatically becomes 401/503. This is the **concrete exception transition point** that the HTTP handler can rely on. The code uses current Spring Security types and should be run against the project's dependency version during future testing/QA.

## 25. Integration Tests: AS Stub, Filter Chain, and Real HTTP Mapping

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant RS as Spring Boot RS + SecurityFilterChain
    participant AS as Introspection Stub
    T->>RS: GET /api/orders/42, Bearer T_ACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu ownership hợp lệ
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=false
    RS-->>T: 401 invalid_token
    T->>RS: Bearer T_UNKNOWN khi AS timeout
    RS->>AS: POST /introspect
    AS--xRS: Timeout
    RS-->>T: 503 verification_unavailable (nếu handler cấu hình)
    T->>RS: Bearer T_ACTIVE khi AS trả 401
    RS->>AS: POST /introspect, RS credential sai
    AS-->>RS: 401 Unauthorized
    RS-->>T: Dependency failure; không trả token invalid giả
```

**A proper integration test must prove:**

1. Requests entering the app pass through the **real `BearerTokenAuthenticationFilter` and `SecurityFilterChain`**, without fake principals.
2. The app sends a **POST form** `token=...` to the **AS stub** at the right URI using **RS test credentials**.
3. **AS HTTP 200 + `active:false`** leads to an invalid token without invoking the controller.
4. **AS timeout/TLS failure/5xx** creates no `Authentication`, and returns the exact status configured in the handler.
5. **AS 401 for the RS client secret** is not interpreted as an expired user token.
6. **Wrong audience** is rejected even when `active:true`.
7. **Missing scope** on an authenticated principal results in 403, not `invalid_token`.
8. **Expired cache TTL** does not mask a timeout error by serving stale data.
9. **AS malformed responses** do not create a valid principal, and emit metrics/alerts.
10. No raw bearer tokens or introspection credentials appear in application logs, traces, or error responses.

**`with(opaqueToken())` in Spring Security Test does not execute real HTTP introspection**. It is suitable for testing controller authorization with an existing authentication, and **insufficient** to prove that a custom introspector, error mapping, or AS credentials are working.

## 26. Negative Test Matrix: Which Cases Must Be Rejected?

| Input / condition | Expected outcome |
| --- | --- |
| No token on protected route | 401, no principal created |
| Malformed Bearer token | Authentication failure, do not introspect malformed token |
| Two Authorization headers containing two tokens | Reject per strict resolver, do not pick one |
| AS `200 {"active":true}` with valid aud/scope | Allow **only after object policy** |
| AS `200 {"active":false}` | 401 `invalid_token` |
| AS `active:false` for unknown token | Do not publicly distinguish from revoked |
| AS `active:false` for caller not permitted to know token | Do not disclose token existence |
| AS HTTP 401 for RS caller | Do not convert into invalid user token |
| AS HTTP 403 due to caller policy | Dependency/caller authorization error |
| AS HTTP 429 | No retry storm, fail closed |
| AS HTTP 500 | Dependency failure, grant no access |
| AS HTTP 502/503/504 | Dependency failure, check timeout/budget |
| AS TLS certificate mismatch | Do not disable TLS validation |
| DNS/connect timeout | Do not create `Authentication` |
| Read timeout after request sent to AS | Do not treat token as inactive, do not log raw body |
| HTTP 200 + empty body | Protocol error; grant no access |
| HTTP 200 + invalid JSON | Protocol error; grant no access |
| HTTP 200 + missing `active` | Grant no access, detect contract violation |
| HTTP 200 + wrong type for `active` | Do not default to active |
| HTTP 200 + `active:true` but missing required `aud` | Token fails RS policy |
| HTTP 200 + `active:true`, aud is another RS | Reject before authorization |
| HTTP 200 + `active:true`, missing scope | 403 for operations requiring the scope |
| HTTP 200 + insufficient scope | 403; do not turn into AS error |
| HTTP 200 + valid subject but object belongs to another tenant | 403/404 per domain policy |
| AS returns past `exp` while saying active | Reject per RS policy and alert consistency |
| Mapping wrapper catches exceptions in wrong order | Test catches invalid being recorded as unavailable |
| Wrapper catches `Exception` and returns default principal | Test must fail: no access may be granted |
| Provider receives `BadOpaqueTokenException` | Spring maps to `InvalidBearerTokenException` |
| Provider receives other `OAuth2IntrospectionException` | Spring maps to `AuthenticationServiceException` |
| HTTP entry point receives AuthenticationServiceException | 503 per custom policy, not `invalid_token` |
| HTTP entry point receives InvalidBearerTokenException | Bearer 401 challenge |
| AS credential rotation causes 401 error | Alert config/credential, do not force user re-login |
| Cache `active:true` within TTL | Use per SLO and continue scope/aud checks |
| Cache `active:true` TTL expired, AS timeout | Do not extend TTL; verification unavailable |
| AS timeout stored in negative cache | Test detects and rejects |
| Cache keyed only by `sub`, two tokens with different aud/scope | Test fails; must partition by token/issuer/caller |
| DPoP token missing proof | Request-level validation rejects |
| mTLS token with forged cert header | Reject, do not trust Internet header |
| Multi-issuer sends raw token to non-owning AS | Test detects exfiltration/trust error |
| Debug logs contain `Authorization`/`token` | Redaction test fails |
| Prometheus labels use raw token/user ID | Not allowed |

**Test with synthetic tokens, AS stubs, and authorized environments.** Do not test production credentials against systems outside the authorized scope, and do not put secrets into snapshots.

## 27. End-to-End Scenario: AS Fails Without Forcing Clients to Re-Login

Suppose `sales-portal` uses opaque token T1 for `orders-api`, scope `orders.read`:

| Time | Event | True meaning | Response/policy |
| --- | --- | --- | --- |
| **10:00** | AS returns `active:true`, valid audience/scope | T1 is recognized | RS can allow after ownership check |
| **10:01** | Client uses non-existent token T2, AS returns `active:false` | T2 is invalid | **401 invalid_token** |
| **10:02** | AS times out when introspecting T1 again | RS **does not know** if T1 is still active | **503** per handler; do not force client re-login for "invalid token" |
| **10:03** | AS returns 401 to RS due to expired secret | **RS authentication** to AS failed | Credential rotation incident; do not claim T1 was revoked |
| **10:04** | Client has token with right scope but `aud=billing-api` | Wrong RS for token | RS rejects as invalid for resource |
| **10:05** | T1 active/aud valid, client reads someone else's order | Domain policy denies | **403/404**, do not blame AS |
| **10:06** | AS recovers, user has revoked T1 | AS returns `active:false` | **401 invalid_token** |
| **10:07** | One RS replica still has cached active from before revoke | May be stale until TTL expires | Revoked within approved SLO, do not extend cache |

**Two different types of investigation:** an invalid-token spike may come from clients using old/replayed tokens; a verification-unavailable spike may come from outages, secret rotation, TLS/certificates, or AS capacity. Mixing them into a single `401_total` dashboard will cause operations to react incorrectly.

## 28. Runbook: Investigating Introspection Errors Without Disabling Security

### Step 1 — Check Where the Error Originated

Using the **correlation ID**, determine whether the request reached `BearerTokenResolver`, whether the token was sent to the AS, what JSON the AS returned at the **redacted outcome** level, and what exception the provider/entry point converted it into.

### Step 2 — Distinguish AS Response from RS Response

AS `HTTP 200 {"active":false}` → RS `401 invalid_token`. AS `HTTP 401` due to wrong RS secret → RS dependency failure, not `401 invalid_token` from a user token. RS `403` may be due to scope/tenant, not introspection.

### Step 3 — Verify the AS Dependency

Check TLS trust, DNS, latency, connection pool, `client-id`/secret/cert, introspection permissions, quota/rate-limit, and whether there was a recent rotation/deploy. Never paste raw headers/form bodies into tickets.

### Step 4 — Check Cache and Revocation

Verify whether the token lookup cache is still within TTL, whether data matches the right issuer/RS caller, replication lag, and revocation reflection time. **Do not enable unbounded stale caching** to work around an AS outage.

### Step 5 — Controlled Recovery

Fix credentials/AS/network/capacity and roll back misconfigurations if needed; **never switch `denyAll` to `permitAll`**, never drop audience checks, and never accept out-of-policy JWT fallbacks.

### Step 6 — Add Regression Tests

For any incident that occurred, add an AS-stub test for the exact root cause (401 credential, TLS, timeout, 429, malformed JSON, active false), testing HTTP status and log redaction. Measure AS recovery time separately from the revocation SLO.

## 29. Final Checklist and Self-Check Questions

### Implementation Checklist

- Understand the difference between **token invalid**, **AS unavailable**, **RS caller auth failure**, **insufficient scope**, and **object denied**.
- RFC 7662: HTTP 200 does not replace `active`; inactive/unknown/out-of-scope caller → `active:false` on a valid query.
- AS 401 on introspection usually pertains to **RS credentials**, not the client's access token.
- Spring provider distinguishes `BadOpaqueTokenException` from other `OAuth2IntrospectionException`; test against the exact version.
- Converters/decorators catch subclasses **before superclasses**, never catching all exceptions to create a principal.
- Public responses do not echo HTTP client `getMessage()` or raw tokens.
- Configured an appropriate **AuthenticationEntryPoint** if dependency errors should return 503; do not rely on defaults.
- Separate **AccessDeniedHandler**/domain policy for 403 missing scope and object permissions.
- Check audience from **trusted RS configuration**; missing contract metadata → fail closed.
- Introspection HTTP client uses HTTPS, TLS verification, timeouts, retry budget, circuit breaker, and secret manager.
- Cache keys partitioned by issuer/token fingerprint/caller, with TTL/revocation SLO; no stale-extension during AS outages.
- Do not cache network failures as inactive tokens; negative cache has bounded size/TTL.
- For sender-constrained tokens, check DPoP/mTLS proof on **every request**, not just `cnf` during introspection.
- Do not scan tokens across multiple AS instances, and do not use self-declared `X-Issuer` for trusted routing.
- Log low-cardinality outcomes; never log Bearer/refresh tokens, client secrets, or introspection bodies.
- Unit tests for wrapper/provider; AS-stub integration tests; HTTP filter-chain/entry-point tests; fault injection/proxy tests.
- Monitor 401 invalid token, 403 policy, 503 verification unavailable, and AS 401 client auth separately.

### Self-Check Questions

1. When the AS returns `HTTP 200 {"active":false}`, is the token valid?
2. When the AS returns **HTTP 401** for introspection due to an incorrect RS client secret, should `invalid_token` be reported to the OAuth client?
3. What exception class does `BadOpaqueTokenException` inherit from?
4. Into which authentication exception types does `OpaqueTokenAuthenticationProvider` convert `BadOpaqueTokenException` and other `OAuth2IntrospectionException` instances?
5. Why can `401 invalid_token` and `503 verification_unavailable` not be used interchangeably?
6. Is a **custom AuthenticationEntryPoint** required to ensure an AS outage returns 503?
7. What is the difference between `AuthenticationEntryPoint` and `AccessDeniedHandler`?
8. Why must a token with `active:true` and the right scope still be rejected by `orders-api` if `aud=billing-api`?
9. Why is HTTP 200 from the AS not enough to create an `Authentication`?
10. When the AS times out, is it permissible to create a principal with `SCOPE_orders.read` to avoid an outage?
11. If the positive cache TTL has expired and the AS is failing, may the TTL be extended?
12. If the HTTP client only preserves an exception message containing "401", is it safe to treat the token as invalid?
13. Can `with(opaqueToken())` in MockMvc test HTTP introspection and AS exception mapping?
14. Does DPoP `cnf.jkt` replace the current request's proof JWT?
15. To tell whether TLS/RS secret rotation is causing AS 401s, what information should be logged without leaking credentials?

**Remember:** **Mapping introspection errors means preserving the truth about both the token and the verification system**. In a Spring Security opaque Resource Server, **`BadOpaqueTokenException`** represents an unrecognized token and normally translates to **`InvalidBearerTokenException`**; **other `OAuth2IntrospectionException`** instances represent verification failures and normally translate to **`AuthenticationServiceException`**. **HTTP 200 + `active:false`** is not an active token; **AS 401 to the RS** is not proof of an invalid user token; **missing scope** is a distinct authorization failure. The system must **fail closed without conflating errors**, map 503 intentionally with tests, protect tokens/credentials in logs, and maintain TTL/revocation SLOs.

**Standards and Source References:**

- **RFC 7662** — *OAuth 2.0 Token Introspection*, especially Sections 2.2–2.3: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- **Spring Security** — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- **Spring Security API** — *OAuth2IntrospectionException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html
- **Spring Security API** — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- **Spring Security source** — *OpaqueTokenAuthenticationProvider.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.java
- **Spring Security source** — *SpringOpaqueTokenIntrospector.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.java
- **Spring Security** — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- **Spring Security** — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
