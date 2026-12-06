# 401, WWW-Authenticate, and Token Errors

> **Chapter:** Authentication  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs by resource, URI, and HTTP methods/status codes; practicing OpenAPI, authentication, authorization, error handling, and testing with Java/Spring.

For `GET /api/orders/42`, distinguish: **no token** → `401` with a Bearer challenge; **invalid token** → typically `401 invalid_token`; **valid token lacking scope** → `403 insufficient_scope`. If every case returns the same status and generic JSON message, clients easily refresh in an endless loop or misdiagnose permissions; if `401` omits `WWW-Authenticate`, the API violates HTTP authentication semantics.

This lesson explains RFC 9110 (HTTP authentication), RFC 6750 (OAuth Bearer), RFC 9457 (Problem Details), plus examples in **Spring Security 6 / Spring Boot 3**, OpenAPI, owner/tenant authorization, and testing. Exact runtime behavior depends on your gateway, filter chain, and framework version.

**Objectives:** distinguish 400/401/403/404; read/emit `WWW-Authenticate` properly without leaking tokens; validate JWT/opaque credentials, configure security entry points, handle retries/refreshes, and write contract/security tests.

## 1. HTTP 401: Requiring Valid Credentials

`401 Unauthorized` means the request to a protected resource **lacks valid authentication credentials**, even though the status name sounds like authorization. Under HTTP authentication rules, a 401 response **must include at least one `WWW-Authenticate` challenge**:

```http
GET /api/orders/42 HTTP/1.1
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

| Case | Common Status | Reason |
| --- | --- | --- |
| No Bearer token on protected route | **401** + challenge | Missing credential. |
| Expired token/invalid signature/wrong issuer/audience | **401** `invalid_token` | Credential rejected. |
| Valid token missing scope | **403** `insufficient_scope` | Authorization failed. |
| Sufficient scope, order belongs to another tenant | **403/404** | Object-level authorization; 404 to hide existence. |
| Resource does not exist | **404** | Not found. |
| Bad JSON, wrong media type, or DB outage | Appropriate **400/415/5xx** | Not every failure is an authentication failure. |

Never return 401 simply because a public endpoint has no token. When intentionally returning 404 to hide another user's order, body, cache headers, and timing must not leak its existence either.

## 2. `WWW-Authenticate`: Anatomy of a Bearer Challenge

`WWW-Authenticate` is an **HTTP response header**, not a JSON error. A Bearer challenge may contain:

| Attribute | Meaning |
| --- | --- |
| `Bearer` | Authentication scheme. |
| `realm` | Protection space name, e.g., `orders-api`. |
| `error` | Standard code such as `invalid_token`, `insufficient_scope`. |
| `error_description` | Short optional description containing no sensitive data. |
| `error_uri` | Error documentation URI; if used, prefer trusted HTTPS. |
| `scope` | Required scope when permissions are missing, disclosed only when safe. |

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

When the client **sent no credential at all**, RFC 6750 recommends omitting `error`: `WWW-Authenticate: Bearer realm="orders-api"` is sufficient. For any dynamic values, properly escape/serialize HTTP auth-params; **never concatenate raw exceptions or request data** into headers. Never leak tokens, other users, keys, or stack traces in challenges.

If an API supports multiple schemes, 401 can return multiple challenges. `407 Proxy Authentication Required` and `Proxy-Authenticate` belong to proxies and do not replace an API's 401/`WWW-Authenticate`.

## 3. RFC 6750: `invalid_request`, `invalid_token`, and `insufficient_scope`

| `error` Code | Typically Recommended HTTP Status | Situation |
| --- | --- | --- |
| `invalid_request` | **400** | Token transmitted improperly/malformed; multiple credential methods or duplicate auth parameters used. |
| `invalid_token` | **401** | Token expired, revoked, malformed, or invalid for the API. |
| `insufficient_scope` | **403** | Token accepted, but lacks the required scope. |

These are **Bearer protocol** error codes, distinct from custom API `code` fields in Problem Details. Exact details depend on the scenario and Spring Security config; test at runtime rather than assuming every malformed `Bearer ...` string throws the exact same exception.

Transmit tokens via `Authorization: Bearer <access-token>`. Avoid `?access_token=...` because URLs enter browser history, logs, caches, and referrers. A modern policy should allow **header-only** unless a special requirement dictates otherwise.

A token holding `orders.read` attempting to read another owner's order is an **object-level authorization failure**: return 403/404 per your disclosure policy, **not `insufficient_scope`** or internal scope names.

## 4. Decision Tree for a Bearer-Authenticated REST API

```mermaid
flowchart TD
    A["Request to /api/orders/{id}"] --> B{"Route requires AuthN?"}
    B -- "No" --> P["Public endpoint policy"]
    B -- "Yes" --> C{"Bearer credential present?"}
    C -- "No" --> D["401 + Bearer challenge<br/>no error needed"]
    C -- "Yes" --> E{"Token transmission valid?"}
    E -- "No" --> F["400 invalid_request<br/>per RFC 6750"]
    E -- "Yes" --> G{"Token valid for Orders API?"}
    G -- "No" --> H["401 invalid_token"]
    G -- "Yes" --> I{"Sufficient scope?"}
    I -- "No" --> J["403 insufficient_scope"]
    I -- "Yes" --> K{"Right tenant/owner?"}
    K -- "No" --> L["403 or 404<br/>per disclosure policy"]
    K -- "Yes" --> M["Controller / service / DB"]
```

This diagram shows **decision logic**, not the rigid physical ordering of all middleware. A gateway may reject TLS or return 413 before the resource server; a Spring Security filter may return 401 before Spring MVC parses JSON. If Bearer tokens are validated at the gateway and identity is forwarded to the backend, verify the trust boundary and prevent clients from spoofing forwarded identity.

**Subject and permissions must align:** checking OAuth scopes in filters/methods is coarse-grained; the service/repository still must check owner/tenant for each `orderId` (BOLA/IDOR).

## 5. JWTs, Opaque Tokens, and Credential Errors

Illustrative JWT payload:

```json
{"iss":"https://id.example.test/realms/shop",
 "sub":"alice-subject","aud":["orders-api"],
 "exp":1795107600,"nbf":1795104000,
 "scope":"orders.read orders.create"}
```

Decoding claims **is not verification**. The resource server verifies: **signature + trusted algorithm**, `iss`, `aud=orders-api`, `exp`/`nbf` (with bounded clock skew), valid access-token type, and scope/subject. A validly signed token with `aud=billing-api` is still **401 invalid_token**, not 403. Never let a JWT header force `alg=none` or untrusted key sources.

Plan for **JWK/key rotation**, access-token TTLs, and protecting bearer tokens from logs/XSS. Self-contained JWTs are not automatically revoked on user logout; if instant revocation is required, add a complementary mechanism.

**Opaque tokens:** the API typically calls a trusted introspection endpoint to check `active`, audience/scope, and published attributes. Inactive → 401 when appropriate. Network/JWK/introspection failures are operational outages: **fail closed**, track them separately, and never classify every outage as "client sent a bad token."

**OIDC ID tokens do not replace access tokens:** ID tokens are meant for the client/RP and carry the client's `aud`; presenting one to a resource server expecting another audience must be rejected. Across multiple issuers, do not use `sub` alone as a global ID if collisions are possible; use `(issuer, subject)` or a trusted mapping.

## 6. Spring Security: 401 Originates in the Filter Chain

In Spring Security 6, Bearer requests pass through a security filter (typically `BearerTokenAuthenticationFilter`) and an authentication provider/decoder. When unauthenticated, `AuthenticationEntryPoint` commences authentication; when authenticated yet unauthorized, `AccessDeniedHandler` handles access denial.

```mermaid
flowchart LR
    A["HTTP request"] --> B["SecurityFilterChain"]
    B --> C["BearerTokenAuthenticationFilter"]
    C --> D{"AuthN?"}
    D -- "FAIL" --> E["BearerTokenAuthenticationEntryPoint<br/>401/challenge or appropriate error"]
    D -- "PASS" --> F["AuthorizationFilter / method security"]
    F --> G{"AuthZ?"}
    G -- "FAIL" --> H["BearerTokenAccessDeniedHandler<br/>403 when lacking permission"]
    G -- "PASS" --> I["Spring MVC controller / service"]
```

**`@RestControllerAdvice` is not the sole handler for 401/403.** Security exceptions are usually handled inside the servlet filter chain **before reaching the controller**; an MVC `@ExceptionHandler(AuthenticationException.class)` is not guaranteed to intercept them. Configure your error contract in the **security entry point/denied handler** or gateway, not solely in `@ControllerAdvice`.

### Reference Resource Server Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test/realms/shop
```

```java
import org.springframework.context.annotation.*;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            // Only for stateless Bearer-header APIs; do not use
            // auto-sent cookies/sessions to authenticate write operations.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

Requires Web, Security, and OAuth2 Resource Server/JWT dependencies. `issuer-uri` typically enables default checks like signature/issuer/timestamps, **but does not automatically enforce Orders API's audience policy across all versions/configs**. Add an audience validator and run tests with wrong `aud`. Never copy `csrf.disable()` into session-cookie apps; when browsers auto-send credentials, CSRF defenses are required.

### Explicitly Adding Audience Validation

An illustrative way in Spring Security 6:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;
import java.util.List;

@Bean
JwtDecoder ordersJwtDecoder() {
    String issuer = "https://id.example.test/realms/shop";
    String audience = "orders-api";

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> defaultChecks =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(defaultChecks, audienceCheck));
    return decoder;
}
```

This is a bean skeleton; place it in a `@Configuration` class, externalize `issuer/audience`, govern algorithms/JWK trust, and test the real decoder. Once you declare a `JwtDecoder` bean, verify the filter chain **actually uses it**. Never accidentally replace default validators with an audience-only validator that skips issuer/expiry.

## 7. Scope Denial and Per-Resource Permissions

For a verified JWT, Spring maps the `scope` claim to authorities like `SCOPE_orders.read` when configured accordingly.

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrderService service;

    OrdersController(OrderService service) { this.service = service; }

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<OrderView> get(
            @PathVariable long orderId,
            @AuthenticationPrincipal Jwt jwt) {

        return ResponseEntity.ok(
            service.getVisible(jwt.getSubject(), orderId));
    }
}
```

If a valid token lacks `SCOPE_orders.read`, method-security authorization emits **403**; under Bearer semantics, the framework can attach an `insufficient_scope` challenge. Once scope passes, the service must still query by **verified owner/tenant**:

```java
record OrderView(long id, String status) {}
record OrderRecord(long id, String ownerSubject, String status) {}

interface OrderRepository {
    java.util.Optional<OrderRecord> findByIdAndOwnerSubject(
        long id, String ownerSubject);
}

class OrderService {
    private final OrderRepository repository;
    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderView getVisible(String callerSubject, long orderId) {
        return repository.findByIdAndOwnerSubject(orderId, callerSubject)
            .map(o -> new OrderView(o.id(), o.status()))
            .orElseThrow(() ->
                new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.NOT_FOUND));
    }
}
```

Simple ownership example; with multiple issuers or tenants, identity mapping must consider **(issuer, subject)** and trusted tenant/assignment data. Never use `X-User-Id`, `ownerId` from body/query, or self-declared headers to grant permissions. Keep missing-scope errors distinct from unauthorized-order errors.

## 8. Spring Entry Point, Denied Handler, and Problem Details

Spring Security provides dedicated components: `BearerTokenAuthenticationEntryPoint` for authentication failures, `BearerTokenAccessDeniedHandler` for authorization denials, `BearerTokenResolver` to extract tokens, and `JwtDecoder` or `OpaqueTokenIntrospector` to verify credentials. **Prefer the default handlers**, which already produce compliant statuses and challenges.

```java
import org.springframework.security.oauth2.server.resource.web.*;
import org.springframework.security.config.Customizer;

// Inside SecurityFilterChain:
http.oauth2ResourceServer(oauth -> oauth
    .authenticationEntryPoint(new BearerTokenAuthenticationEntryPoint())
    .accessDeniedHandler(new BearerTokenAccessDeniedHandler())
    .jwt(Customizer.withDefaults()));
```

If the API wants JSON errors, `ProblemDetail` can be an **addition**, not a replacement for `WWW-Authenticate`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/authentication-required",
 "title":"Authentication required","status":401,
 "code":"INVALID_ACCESS_TOKEN"}
```

`invalid_token` is the standard Bearer error in the header; `INVALID_ACCESS_TOKEN` is the API's extension code. Never return signature failure details, tokens, JWKs, subjects, or raw exception strings to callers.

Example custom entry point **delegating to the standard handler first** and appending a body only when appropriate:

```java
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

final class SafeBearerEntryPoint implements AuthenticationEntryPoint {
    private final BearerTokenAuthenticationEntryPoint delegate =
        new BearerTokenAuthenticationEntryPoint();

    @Override
    public void commence(HttpServletRequest req, HttpServletResponse res,
            AuthenticationException ex) throws IOException, ServletException {
        delegate.commence(req, res, ex); // preserves status and WWW-Authenticate
        res.setHeader("Cache-Control", "no-store");
        if (res.isCommitted() || res.getStatus() != 401) return;

        // Illustrative heuristic only: production needs full HTTP Accept
        // negotiation and a trusted JSON serializer.
        String accept = req.getHeader("Accept");
        if (accept != null && !accept.contains("*/*")
                && !accept.contains("application/problem+json")) return;

        res.setContentType("application/problem+json;charset=UTF-8");
        res.getWriter().write(
            "{\"type\":\"https://api.example.test/problems/authentication-required\","
            + "\"title\":\"Authentication required\",\"status\":401,"
            + "\"code\":\"AUTHENTICATION_REQUIRED\"}");
    }
}
```

The wrapper uses a generic `AUTHENTICATION_REQUIRED` for both missing and invalid credentials; to classify them separately, inspect verified standard errors rather than parsing exception text. It **does not fully handle** media ranges/`q=0`; production requires proper content negotiation. When the client excludes JSON, a 401 **with only the challenge and no body** remains valid. You can register a custom entry point in `oauth2ResourceServer(...)`; for 403, wrap `BearerTokenAccessDeniedHandler` similarly while preserving `insufficient_scope` and non-disclosure policies. Never turn `invalid_request` status 400 into 401 when adding JSON.

## 9. Security Filter Errors vs. Controller Errors

Spring MVC `@RestControllerAdvice` fits `HttpMessageNotReadableException`, `MethodArgumentNotValidException`, and domain errors **after the request enters MVC**. In contrast, 401/403 are typically handled in security filters/`ExceptionTranslationFilter` and entry points/denied handlers.

| Issue | Primary Handling Layer | Typical Status |
| --- | --- | --- |
| Missing access token | Security entry point | 401 + `WWW-Authenticate` |
| Invalid/expired/wrong-audience token | Bearer authentication/decoder | 401 + `invalid_token` |
| Malformed Bearer transmission | Token resolver/entry point | 400 `invalid_request` when applicable |
| Valid token lacking authority | Access denied handler | 403; optionally `insufficient_scope` |
| Authenticated user reading unauthorized order | Method/service/resource authorization | 403 or 404 per policy |
| Malformed JSON after authentication | MVC message converter | 400 |
| Unsupported Content-Type | MVC mapping/converter | 415 |
| Service/DB unavailable | Infrastructure/domain handler | Appropriate 5xx |

A request having both an invalid token and malformed JSON will normally be rejected by the security filter before Jackson reads the body. **Never write a contract promising JSON 400 ahead of Bearer 401** for all requests. Conversely, avoid exposing body/resource details to unauthenticated callers.

**Never replace missing-token errors with an HTML login redirect** on a Bearer-only REST API expecting 401/challenge; separate filter chains or configure entry points explicitly when one app serves both APIs and browser login forms.

## 10. Client: Refresh, Retries, and Response Handling

| HTTP/Challenge | Client Action |
| --- | --- |
| 401 without error | Run credential-acquisition flow if authorized. |
| 401 `invalid_token` | May refresh **once** via proper flow; if that fails, require re-login. |
| 400 `invalid_request` | Fix token formatting/transmission; refreshing will not fix a malformed request. |
| 403 `insufficient_scope` | Do not refresh indefinitely; requires proper permissions/consent. |
| 403/404 by owner/tenant | Do not enumerate IDs; surface per policy. |
| 429/503, timeout | Retry with backoff and idempotency controls; never duplicate POSTs. |

When 20 concurrent requests get 401, use **single-flight refresh**: one refresh runs while the others wait on its outcome, with bounded retries. Refresh tokens belong to the authorization server/token endpoint and are **never sent to the resource server**. For POST/PUT/PATCH, retry only if the operation is safe/idempotent or guarded by `Idempotency-Key`/state reconciliation.

Some 401s cannot be resolved by refreshing (misconfigured issuer/audience, locked account, wrong token type received by client). Categorize these in telemetry instead of looping forever.

## 11. Securing Challenges, Error Bodies, and Observability

| Surface | Control |
| --- | --- |
| `WWW-Authenticate` / `error_description` | Generic standard codes; never echo tokens, detailed signature errors, or signing keys. |
| Problem Details | Stable `type`/`code`, no raw claims, user PII, SQL, or stack traces. |
| Logs, tracing | Redact `Authorization`, cookies, token queries; retain safe route templates and trace IDs. |
| CDN/shared cache | `Cache-Control: no-store/private` per policy; never cache order data across users. |
| Network | HTTPS with certificate validation, TLS/mTLS across hops requiring protection. |
| Browser | CORS is not authentication; CSRF policy matches cookies/sessions; prevent XSS/token theft. |

Monitor `auth_failures_total{route,code,status}`, invalid-token rates, and scope-error spikes after deploys. **Never** place `sub`, tokens, or emails in metric labels (PII and high cardinality). You may classify signature/issuer/audience/expiry **in redacted internal telemetry**, while returning only generic errors to callers.

TLS protects one connection, not per-order permissions. With ingress termination, enforce trusted proxies and normalized forwarded identity/headers—never trust user-supplied headers.

## 12. OpenAPI 3.1: Bearer Challenge and Error Contract

OpenAPI must define auth schemes in `components.securitySchemes`, not declare `Authorization` as a business header parameter.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []
paths:
  /api/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read a visible order
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: integer, format: int64, minimum: 1 }
      responses:
        '200':
          description: Visible order
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '400':
          description: Malformed request or invalid Bearer request
        '401':
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              description: Bearer authentication challenge
              schema: { type: string }
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '403':
          description: Insufficient scope or forbidden operation
          headers:
            WWW-Authenticate:
              description: May contain Bearer insufficient_scope challenge
              schema: { type: string }
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '404':
          description: Order absent or hidden by access policy
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: { type: integer, format: int64 }
        status: { type: string }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
```

**Contract note:** the `401` example includes `application/problem+json`, yet if a client sends an `Accept` header excluding JSON, the runtime may return 401/challenge with no body. Document conditional bodies or the API's negotiation policy. `bearerFormat: JWT` is only a hint, not validation. To document OAuth 2.0 **scopes** in OpenAPI, use `type: oauth2` with flows/scopes matching the client type; `type: http, scheme: bearer` does not take a scope list in the `security` array.

## 13. Testing 401 and Bearer Challenges

Security tests must verify **status, challenge, and zero side effects**, not only JSON bodies.

| Case | Expected |
| --- | --- |
| No `Authorization` | 401 + `WWW-Authenticate: Bearer`; no token value echoed. |
| Malformed Bearer | 400 `invalid_request` for the matching error type per runtime/RFC; test exact case. |
| Expired/invalid-signature/wrong-issuer/audience JWT | 401 `invalid_token`, controller/service not invoked. |
| Inactive opaque token | 401 after introspection. |
| Valid token missing `orders.read` | 403, optionally `insufficient_scope` challenge. |
| Sufficient scope, order belongs to another tenant | 403/404 per policy, no owner disclosure. |
| Sufficient scope and matching owner | 200, body matches contract. |
| Spoofed `X-User-Id` header, tokens in errors/logs | Principal unchanged, secrets never echoed. |
| `Accept: text/plain` | Challenge still accurate; do not force JSON against negotiation. |
| JWK/introspection outage | Fail closed, telemetry distinguishes outage, never 200. |

MockMvc test skeleton (Spring Security Test, mocked service, method security enabled):

```java
@Test
void noBearerTokenReturnsChallenge() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string("WWW-Authenticate",
            org.hamcrest.Matchers.startsWith("Bearer")));
    verifyNoInteractions(orderService);
}

@Test
void authenticatedWithoutScopeIs403() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(jwt().jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
    verifyNoInteractions(orderService);
}

@Test
void anotherUsersOrderIsHidden() throws Exception {
    when(orderService.getVisible("alice", 42L))
        .thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND));
    mvc.perform(get("/api/orders/42")
            .with(jwt().jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
```

**`with(jwt())` does not verify signature, issuer, audience, or expiry**: this helper constructs an authentication to test method security/ACLs. Decoder tests must pass real Bearer tokens against test JWKS/keys or mock `JwtDecoder` rejecting bad tokens, verifying 401/challenge and that the service is not invoked. Integration tests with a DB verify owner/tenant; check gateway TLS/logs/caching in the target environment.

## 14. Lab Exercise: Multi-Tenant Orders API

A SaaS offers `GET /api/orders/{id}` requiring `orders.read` and `POST /api/orders` requiring `orders.create`. Tokens are issued by a trusted issuer with `aud=orders-api`; orders are partitioned by tenant and owner.

**Tasks:** (1) build a matrix for missing token, expired, bad signature/issuer/audience, malformed Bearer, missing scope, cross-tenant order, and valid caller, including `status`/`WWW-Authenticate`; (2) configure a Spring Security JWT resource server with an audience validator, `@PreAuthorize`, and owner/tenant query; (3) design Problem Details without overwriting challenges or leaking tokens; (4) write OpenAPI 3.1 with 401/403/404; (5) write at least eight tests covering missing token, invalid JWT, wrong audience, scope, cross-tenant, valid owner, raw-token leakage, and Accept negotiation; (6) propose **single** client refresh and refresh-storm prevention.

**Criteria:** 401 carries the right challenge; `invalid_token` is never confused with `insufficient_scope`; valid signature with wrong `aud` is still rejected; valid scope still enforces per-order permissions. Mock `jwt()` does not replace decoder, DB ACL, and TLS integration tests.

## 15. Release Checklist

- [ ] 401 includes a Bearer challenge, omitting `error` when credentials are completely absent.
- [ ] Distinguish `invalid_request` (400), `invalid_token` (401), and `insufficient_scope` (403).
- [ ] JWT verifies signature/issuer/audience/time; opaque tokens use policy-compliant introspection.
- [ ] Valid tokens still pass scope and owner/tenant checks.
- [ ] Entry point and denied handler preserve `WWW-Authenticate` and status codes.
- [ ] Problem Details/logs contain no raw tokens, PII, or exception internals.
- [ ] Client refreshes are bounded; never refresh infinitely on 403/400.
- [ ] HTTPS/proxy trust, CORS/CSRF, and cache/`no-store` are properly configured.
- [ ] OpenAPI and security/decoder/DB/TLS tests match runtime behavior.

**Conclusion:** `401` requests **valid credentials** via `WWW-Authenticate`; `invalid_token` reflects credential rejection, whereas `insufficient_scope` and owner checks belong to authorization. Real security requires HTTP semantics, decoders, filter chains, ACLs, and real tests—not merely a tidy JSON error.
