# Returning 403 When the Caller Is Unauthenticated

## 1. Distinguishing 401 Unauthorized and 403 Forbidden

A protected API typically needs to verify two things in order: **is the caller authenticated** and **is the caller authorized to perform this action**. These two questions correspond to two different HTTP status codes.

- **401 Unauthorized:** the request has not provided valid credentials or the credentials could not be authenticated. In HTTP, a 401 response must include at least one `WWW-Authenticate` challenge indicating an accepted authentication scheme.
- **403 Forbidden:** the server understood the request but refuses to authorize it. In authenticated APIs, the typical case is a caller who is authenticated yet lacks the required permissions, scopes, roles, or access conditions.

Therefore, if a client sends no access token to an endpoint requiring Bearer authentication, the standard response is **401 with `WWW-Authenticate: Bearer`**, not 403. If a client sends a valid token that only holds `orders.read` while the endpoint requires `orders.write`, the appropriate response is **403**.

| Caller State | Example | Typical Response |
| --- | --- | --- |
| No credentials sent | Calling `/api/orders` without `Authorization` | `401 Unauthorized` and a Bearer challenge. |
| Malformed/bad-signature or expired Bearer token | Token cannot be verified or has expired | `401 Unauthorized`, often with `error="invalid_token"`. |
| Valid token, missing scope | Holds `orders.read`, calls operation needing `orders.write` | `403 Forbidden`, optionally with `error="insufficient_scope"`. |
| Valid token, wrong audience | Token issued for another API | `401` because the token is invalid for this Resource Server. |
| Valid token, locked account/tenant | Credential verified, yet current policy denies access | Typically `403`, depending on API contract and account state semantics. |
| Authenticated caller who does not own the resource | User has order-reading permission, but order belongs to another tenant | `403`; some APIs choose `404` to avoid disclosing resource existence. |

Specific status codes should remain consistent with the API contract and error class. Avoid returning 403 for every failure just to simplify exception handlers, because clients will struggle to tell when to log in/obtain a new token versus when to request additional permissions.

## 2. Bearer Tokens and Proper Responses Under OAuth 2.0

Under OAuth 2.0 Bearer Token Usage (RFC 6750), a Resource Server receives the access token via a header:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

If the request lacks credentials, the Resource Server can return a challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "title": "Authentication required",
  "status": 401
}
```

If the token is invalid—e.g., bad signature or expired:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json

{
  "title": "Invalid access token",
  "status": 401
}
```

If the token is valid yet lacks the required scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
Content-Type: application/problem+json

{
  "title": "Insufficient permission",
  "status": 403
}
```

These are illustrative responses. Never include tokens, sensitive claims, or internal policy details in error bodies. For requests with no authentication information, the challenge does not need an `error` parameter; for invalid tokens or missing scopes, error codes in `WWW-Authenticate` help clients classify the failure. Never use `error="insufficient_scope"` to describe an expired token.

## 3. Why Do Applications Return 403 When Unauthenticated?

In Spring Security applications or API gateways, multiple components can reject a request before a controller ever runs. A 403 response does not automatically prove authentication succeeded.

Common causes:

1. **Custom `AccessDeniedHandler` catches everything:** the handler returns 403 even when the caller is anonymous or lacks a valid `Authentication`.
2. **Misconfigured custom `AuthenticationEntryPoint`:** the entry point invoked for unauthenticated cases calls `sendError(403)`.
3. **Exception translation bypassed in the filter chain:** the request is blocked by a custom filter, gateway, or middleware ahead of `ExceptionTranslationFilter`.
4. **CSRF filter rejects the request:** session/browser apps can return 403 for missing or invalid CSRF tokens. That is a CSRF rejection, not the result of a missing access token.
5. **CORS preflight blocked:** `OPTIONS` requests may be blocked by security rules before CORS handles them, yielding 403 before the browser even sends the business request.
6. **Wrong matcher or rule ordering:** the endpoint matches an unintended rule—for example, a public route requiring an authority or a protected route using a custom denial response.
7. **Gateway/WAF/reverse proxy returns 403:** the request never reached the app because an infrastructure layer rejected it due to IP, method, route, rate limit, or another policy.
8. **Controller or method security returns 403 directly:** application code throws `AccessDeniedException` or sets the status directly before authentication was established as expected.

Therefore, pinpoint the exact layer producing the response and inspect `SecurityContext` state at rejection time before altering configuration.

## 4. How Spring Security Classifies Errors

In a typical filter chain, `BearerTokenAuthenticationFilter` extracts the Bearer token and delegates authentication to `AuthenticationManager`. If valid, an authenticated `Authentication` is placed into `SecurityContext`. If no Bearer token is present, the filter generally continues down the chain so authorization rules decide whether anonymous access is allowed on that endpoint.

`AuthorizationFilter` enforces authorization rules. When an `AuthenticationException` or `AccessDeniedException` escapes the filter chain, `ExceptionTranslationFilter` translates it into an HTTP response via handlers:

```mermaid
flowchart TD
    A[HTTP request] --> B[BearerTokenAuthenticationFilter]
    B -->|No Bearer token| C[Continue filter chain]
    B -->|Valid token| D[SecurityContext holds Authentication]
    B -->|Invalid / expired token| E[AuthenticationException]
    C --> F[AuthorizationFilter]
    D --> F
    F -->|permitAll| G[Allow request]
    F -->|authenticated / valid authority| G
    F -->|AccessDeniedException| H[ExceptionTranslationFilter]
    E --> H
    E -->|Bearer filter invokes entry point| I[AuthenticationEntryPoint]
    H -->|AuthenticationException from downstream filter| I
    H -->|Anonymous / insufficient trust| I
    H -->|Authenticated, lacking permission| J[AccessDeniedHandler]
    I --> K[401 + authentication challenge]
    J --> L[403 Forbidden]
```

The diagram illustrates the standard flow; exact ordering and behavior can differ when an application adds custom filters, multiple `SecurityFilterChain`s, custom authentication mechanisms, or a gateway. Specifically, `BearerTokenAuthenticationFilter` typically handles Bearer authentication failures directly in the filter via `AuthenticationEntryPoint`, whereas authorization exceptions from downstream filters are forwarded by `ExceptionTranslationFilter`. One critical detail is that Spring Security can populate an anonymous `Authentication` in `SecurityContext`. Consequently, checking `SecurityContextHolder.getContext().getAuthentication() != null` is insufficient to conclude the caller is logged in. Check `Authentication.isAuthenticated()` alongside `AuthenticationTrustResolver`/principal type, because `AnonymousAuthenticationToken` can also report authenticated at the API level.

### `AuthenticationEntryPoint` and `AccessDeniedHandler`

| Component | Used When | Typical Expected Outcome for Bearer APIs |
| --- | --- | --- |
| `AuthenticationEntryPoint` | No valid authentication exists or authentication failed | `401` and `WWW-Authenticate: Bearer`. |
| `AccessDeniedHandler` | Authenticated, yet denied permission to perform the action | `403`; may include Bearer challenge `insufficient_scope`. |

Never configure a single shared handler returning 403 for both cases. With Spring Resource Server, default configuration already integrates Bearer token handling. Customize only when you need to change response formatting, while preserving semantics and challenge headers.

## 5. Spring Security Configuration Example for a Resource Server

A simple configuration can use `oauth2ResourceServer().jwt()` with explicit authorization rules:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health", "/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

With this configuration:

- Requests to `/health` and `/public/**` are permitted without a token.
- GET requests to orders require the `orders.read` scope.
- POST requests to orders require the `orders.write` scope.
- Protected requests lacking valid authentication are handled via the authentication entry point and return 401.
- Requests with a valid token lacking the required authority are access-denied and return 403.

Spring Resource Server typically maps `scope` or `scp` claims into authorities prefixed with `SCOPE_`. Thus, `orders.read` becomes `SCOPE_orders.read`. `hasRole("ADMIN")` usually checks authority `ROLE_ADMIN`, which differs from `hasAuthority("SCOPE_orders.read")`. Do not confuse roles, scopes, and claim names; verify the actual converter if the application customizes JWT authorities.

The example above assumes a stateless API using Bearer tokens in the Authorization header. CSRF policy must be decided based on how browser credentials are transmitted and session/cookie architecture; never disable CSRF mechanically simply because an app uses OAuth. If an API accepts cookies automatically sent by browsers, CSRF protection may still be necessary.

## 6. When Is 403 Correct?

Not every 403 is a bug. Several authorization cases properly return 403:

- The caller authenticated with a valid token yet has insufficient scopes.
- A user has role `VIEWER` while invoking an `ADMIN`-only operation.
- A service client is allowed to read but not write.
- The user does not belong to the tenant owning the resource.
- The account or membership is suspended under policy.
- Method security denies the action after authentication succeeds.

Example of a read-only token:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders.api.example.test",
  "scope": "orders.read",
  "exp": 1900000300
}
```

`GET /api/orders/123` can succeed, whereas `POST /api/orders/123/cancel` is denied if it requires `orders.write` or a dedicated permission. The Resource Server should not automatically elevate privileges or request a new token when the user has not been granted that permission.

If an API must conceal resource existence, it may return 404 both when the resource does not exist and when the caller is not allowed to know about it. That is a design choice to prevent resource enumeration, which must be applied consistently without changing authentication rules: callers lacking valid credentials must still be handled under authentication policy.

## 7. Distinguishing 401/403 From CSRF and CORS

A frequent source of confusion is attributing every 403 response to authentication errors. Inspect the actual request and the filter generating the response:

| Situation | Symptoms | Resolution |
| --- | --- | --- |
| Missing Bearer token | No Authorization header; endpoint requires authentication | Check entry point and Bearer challenge; normally should be 401. |
| Invalid/expired token | Bearer header present, yet decoder/introspection rejects | Return 401 `invalid_token`; check issuer, audience, expiry, signature, and clock. |
| Missing scope/role | `SecurityContext` holds an authenticated principal, yet authorization rule rejects | Return 403; check scope/authority mapping and policy. |
| Missing/invalid CSRF token | State-changing request with cookie/session lacks a valid CSRF token | Check CSRF config and client token submission; do not fix by turning all 403s into 401s. |
| CORS preflight | Browser sends `OPTIONS` with `Origin` and `Access-Control-Request-Method` | Configure CORS ahead of authorization for valid preflights; do not require Bearer tokens on preflight if policy permits. |
| Gateway/WAF denial | Response lacks app format/logs; request may never reach the app | Check proxy, WAF, IP allowlist, rate limits, and route policies. |

To debug, compare response headers, body, correlation IDs, and gateway/application logs. Never log the Authorization header to diagnose causes; safely log authentication outcomes, error classes, and handling filters/routes instead.

## 8. 401 and 403 Test Matrix

Integration tests should verify status codes, challenge headers, and API behavior. A test asserting only `status().isForbidden()` can hide a misconfigured authentication entry point.

| Test Case | Request | Expected Result |
| --- | --- | --- |
| Protected endpoint without token | `GET /api/orders` | 401 and `WWW-Authenticate: Bearer`. |
| Bad signature token | Forged Bearer token or signed by untrusted key | 401 `invalid_token`. |
| Expired token | JWT with `exp` in the past | 401 `invalid_token`. |
| Wrong issuer/audience | Token not belonging to expected issuer or target API | 401; business controller does not execute. |
| Valid token, missing scope | Has `SCOPE_profile.read`, calls endpoint needing `SCOPE_orders.read` | 403. |
| Valid token, right scope | Has `SCOPE_orders.read`, calls GET orders | 2xx per business logic. |
| Right scope, wrong tenant/resource ownership | Calls resource outside permitted boundary | 403 or 404 per security contract. |
| Public endpoint without token | `GET /public/status` | 2xx; not blocked by authentication entry point. |
| Missing CSRF token in session app | POST with cookie without CSRF token | CSRF denial per policy, typically 403; distinct from Bearer auth. |
| Valid CORS preflight | `OPTIONS` with `Origin` and `Access-Control-Request-*` | Proper CORS response; not wrongly blocked by authorization rules. |

### Spring MockMvc Examples

```java
@Test
void missingBearerTokenReturns401WithChallenge() throws Exception {
    mockMvc.perform(get("/api/orders"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")));
}

@Test
void authenticatedCallerWithoutRequiredScopeGets403() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}
```

These are Spring Security Test examples. The second test creates a mocked pre-authenticated JWT authentication to isolate authorization rules; it does not test real JWT signatures. Write separate integration tests sending Bearer tokens through a real decoder to verify signature, issuer, audience, and expiry.

### Testing Invalid Tokens

```java
@Test
void invalidBearerTokenReturns401() throws Exception {
    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer not-a-valid-token"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")));
}
```

Exact output depends on Resource Server config and decoder. Do not mock the entry point in this test if the goal is verifying default Bearer authentication behavior.

## 9. Checklist for Investigating 403 When Unauthenticated

1. Confirm whether the request sent an Authorization header; never log the header value.
2. Determine whether the response originated from a gateway, WAF, reverse proxy, or the Spring application.
3. Check whether the endpoint actually requires authentication and whether the request matches the intended `SecurityFilterChain`.
4. Check whether `AuthenticationEntryPoint` returns 401 with a Bearer challenge or was replaced by a custom handler.
5. Verify `AccessDeniedHandler` handles only authorization denials for authenticated principals under the right trust policy.
6. Inspect `SecurityContext` by `Authentication` type; distinguish `AnonymousAuthenticationToken` from authenticated users/clients.
7. If a Bearer token was sent, check token decoder/introspection, issuer, audience, expiry, signature, and authority converter.
8. Check CSRF, CORS preflight, method security, and custom filters if 403 appears before reaching the controller.
9. Write separate tests for missing tokens, invalid tokens, valid tokens lacking scope, and valid tokens with sufficient scope.
10. After fixing, verify responses include the proper `WWW-Authenticate` header and expose no sensitive tokens/claims.

## 10. Wrong Fixes to Avoid

- **Turning all 403s into 401s:** erases the distinction between authentication and authorization, causing clients to refresh tokens unnecessarily.
- **Turning all 401s into 403s:** hides invalid credentials and prevents clients from knowing they must re-authenticate.
- **Opening anonymous access to every endpoint to eliminate 403s:** unintentionally exposes APIs; use `permitAll()` only for explicitly defined public routes.
- **Disabling authorization rules:** fails to fix the status code root cause and introduces access control vulnerabilities.
- **Globally disabling CSRF:** introduces CSRF risk in cookie/session-based applications.
- **Synthesizing a fake principal to pass filters:** corrupts authentication state and can turn anonymous requests into trusted ones.
- **Omitting `WWW-Authenticate`:** 401 responses without a challenge violate HTTP semantics and confuse clients.
- **Testing only status codes:** fails to confirm the right filter, right challenge, absence of issued tokens, or that the controller never ran.

## 11. Implementation Checklist

- [ ] Protected endpoints without credentials return 401 with an appropriate challenge.
- [ ] Invalid/expired/wrong-issuer/wrong-audience Bearer tokens are rejected as authentication failures.
- [ ] Valid tokens lacking scope/role are rejected as authorization failures (403).
- [ ] `AuthenticationEntryPoint` and `AccessDeniedHandler` have distinct responsibilities rather than both returning 403.
- [ ] Anonymous authentication is detected properly; do not check only `Authentication != null`.
- [ ] Scope-to-authority mapping is consistent with `hasAuthority`/`hasRole` rules.
- [ ] CSRF and CORS are checked as separate mechanisms rather than confused with authentication.
- [ ] Gateways/WAFs and applications share correlation to pinpoint which layer generated responses.
- [ ] Tests cover missing tokens, invalid tokens, insufficient scope, sufficient permissions, CSRF, and CORS.
- [ ] Logs contain no Authorization headers, access tokens, refresh tokens, or credentials.

**Key takeaway:** 401 signals that a request lacks valid authentication and needs an appropriate challenge; 403 signals that the server refuses the action under authorization policy. For Bearer Resource Servers, missing or invalid tokens typically yield 401, while valid tokens lacking scopes yield 403. Fix the misconfigured entry point, access-denied handler, or filter instead of changing status codes wholesale.

## References

- IETF, **RFC 9110 — HTTP Semantics**, Sections 15.5.2 (401 Unauthorized) and 15.5.4 (403 Forbidden). <https://www.rfc-editor.org/rfc/rfc9110>
- IETF, **RFC 6750 — OAuth 2.0 Bearer Token Usage**, Section 3 (`WWW-Authenticate` challenges and error codes). <https://www.rfc-editor.org/rfc/rfc6750>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access tokens, scopes, and authorization framework. <https://www.rfc-editor.org/rfc/rfc6749>
- Spring Security Reference, **OAuth 2.0 Resource Server JWT**: configuring JWT Resource Servers and handling Bearer tokens. <https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html>
- Spring Security Reference, **Exception Translation**: `ExceptionTranslationFilter`, `AuthenticationEntryPoint`, and `AccessDeniedHandler`. <https://docs.spring.io/spring-security/reference/servlet/architecture.html>
