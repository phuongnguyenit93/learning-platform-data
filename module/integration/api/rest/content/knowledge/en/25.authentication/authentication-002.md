# API Keys, HTTP Basic, Bearer Tokens, and Applicability

> **Module:** INTEGRATION_API_REST — designing REST APIs by resource, URI, HTTP method/status, and data contract; practicing authentication, authorization, error handling, OpenAPI, and testing with Java/Spring.  
> **Chapter:** Authentication.  
> **Focus:** Understanding and choosing among **API keys**, **HTTP Basic**, and **Bearer tokens**, designing proper HTTP contracts, protecting secrets, distinguishing authentication from authorization, and implementing/testing with Spring Security.

## 1. One Endpoint, Three Ways to Prove Identity

A partner integrates an API to fetch order status:

```http
GET /api/orders/ord-501 HTTP/1.1
Host: api.example.com
Accept: application/json
```

The server needs to know **who is calling** before deciding whether to allow reading order `ord-501`. Three common ways to supply authentication credentials are:

```http
# API key under a custom API contract
X-API-Key: <secret-key>

# HTTP Basic under standard HTTP Authentication
Authorization: Basic <base64(username:password)>

# Bearer token under standard HTTP Authentication
Authorization: Bearer <access-token>
```

All three are only secure when **HTTPS/TLS is properly configured and verified**. Values in headers are secrets that can leak through logs, proxies, or URLs/history if implemented poorly. Never equate "possessing a secret string" with "having permission to every resource."

After this lesson, you can:

1. Choose the right mechanism for machine-to-machine integrations, legacy systems, or OAuth/OIDC applications.
2. Distinguish **authentication (AuthN)**, **authorization (AuthZ)**, client identity, user identity, and scope.
3. Design **401/403** responses, `WWW-Authenticate`, and structured errors.
4. Implement authentication flows in Spring Security without inventing an under-validated custom token scheme.
5. Test invalid/expired keys or tokens, missing permissions, wrong tenants, rate limits, and data leaks.

## 2. First: Authentication Is Not Authorization

**Authentication** answers: which **principal** is associated with the request (user, partner, or service account)?  
**Authorization** answers: is that principal allowed to perform a **specific action on a specific resource**?

```mermaid
flowchart LR
    C["Client + credential"] --> T["TLS + Authentication"]
    T --> P["Principal / client identity"]
    P --> A["Scope/role + tenant/resource authorization"]
    A --> D["Domain service / database"]
    A -->|Denied| E["401/403/404 per policy"]
    D --> R["200/201/204 or domain error"]
```

For example, a token with `orders.read` does not mean the caller can read **every** order:

```text
Principal: partner-12
Allowed tenant: tenant-A
Scopes: orders.read

GET /orders/ord-501 (belongs to tenant-A) → may be allowed
GET /orders/ord-902 (belongs to tenant-B) → must be rejected
```

Scope is a **necessary condition** in many systems, but it does not replace checking tenant, owner, order status, or business policy. The name of an API key, username in Basic auth, or `sub` field in a JWT is not enough to automatically determine permissions.

### 2.1. Application Identity Differs from User Identity

- **API key:** typically identifies an **application/partner/project**; it can carry server-managed permissions and quotas, but does not by default represent an end user.
- **HTTP Basic:** carries an account's username/password; that account may be a person or a service account. Do not share user accounts across multiple applications.
- **Bearer access token:** can represent a delegated user or a **client** (OAuth 2.0 client credentials); check **issuer, audience, grant, scopes/claims**, and policy.


## 3. API Key: Static Secret for Controlled Integrations

```http
GET /api/partner/orders HTTP/1.1
X-API-Key: <partner-secret>
```

`X-API-Key` is an **API convention**, not a standard HTTP authentication scheme. An API key usually identifies an **application/partner**, enabling narrow permissions, quotas, and auditing. It suits machine-to-machine integrations with a small number of partners, and does not natively represent an end user or support OAuth-style delegation.

### 3.1. Issuing, Verifying, and Revoking

1. Generate the secret with a CSPRNG at high entropy (e.g., 256 bits) and issue a separate **key ID** for lookup.
2. Display the secret **once**; the client stores it in a secrets manager, never embedded in frontend code or source control.
3. Store metadata `keyId`, tenant, scopes/policy, expiry/revoked flags, and a digest/HMAC of the secret; never store plaintext.
4. On each request, look up the key ID, compare the digest safely, and check status/tenant/quota/rate limits.
5. Support **short-lived overlapping two-key rotation**, update the client, revoke the old key, and audit.

An example format like `pk_live_<public-id>.<random-secret>` is only an illustrative convention. For high-entropy random secrets, SHA-256/HMAC is used for verification; a server-side HMAC pepper limits the blast radius if the database leaks. Low-entropy user passwords require slow password KDFs such as Argon2id/bcrypt—never apply the API-key verification design verbatim to passwords.

**Risks:** a copied key can be replayed; a key must never grant access across tenants or beyond its quota. Avoid `?api_key=...` because URLs easily leak into browser history, proxy logs, and referrers. Do not issue long-lived secrets to SPAs/mobile apps where they can be extracted; consider a backend-for-frontend or OAuth user delegation.

## 4. HTTP Basic: Base64 of Username/Password

```http
GET /api/legacy/reports HTTP/1.1
Authorization: Basic YXBpLXVzZXI6c2VjcmV0
```

Under **RFC 7617**, the string above decodes to `api-user:secret`. **Base64 does not encrypt passwords**, so TLS/HTTPS is mandatory. Clients typically resend credentials on every request; Basic syntax **has no** access token expiry, scopes, or refresh tokens.

Standard challenge when credentials are missing/invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy-partner", charset="UTF-8"
Cache-Control: no-store
```

`realm` indicates the protection space; `charset="UTF-8"` is a challenge parameter per RFC 7617. Use Basic when compatibility with **legacy/internal** systems is needed, with dedicated service accounts, TLS, and a migration plan. Do not share user passwords across partners or use Basic as the default for public browser apps.

Use a proper password encoder, rate limiting/lockout, least-privilege accounts, rotation, monitoring, and never log `Authorization` or put `user:pass` in URLs. If a browser automatically attaches credentials (Basic or cookies) on requests, state-changing requests must still be **evaluated for CSRF** under your threat model; never assume "an API using HTTP Basic is immune to CSRF."

## 5. Bearer Access Token: Whoever Holds the Token Can Use Its Permissions

```http
GET /api/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
```

Under **RFC 6750**, a Bearer token is a credential that **anyone holding a valid token can use** within its allowed scope/audience. TLS, keeping tokens out of URLs/logs, short TTLs, and narrow permissions are foundational. Plain Bearer tokens **do not prove possession of a private key**.

### 5.1. Bearer Does Not Mean JWT

| Token | What Does the Resource Server Do? | Trade-offs |
|---|---|---|
| **Self-contained JWT** | Verifies signature, algorithm, `iss`, `aud`, `exp`/`nbf`, and claims | Local validation; immediate revocation requires a separate mechanism |
| **Opaque reference token** | Protected introspection/token store, with appropriate cache TTL | Centralized revocation; depends on auth server availability/latency |

**Decoding a JWT payload is not verifying its signature.** A three-part token can still be forged; you must allowlist algorithms and trusted JWK sources, and reject wrong issuers/audiences. Sharing Bearer syntax does not mean a token was necessarily issued by OAuth 2.0.

### 5.2. Audience, Scope, and Tenant

Example **illustrative claims of an already-verified JWT**:

```json
{"iss":"https://id.example.com","sub":"user-73",
 "aud":["orders-api"],"exp":1795000000,
 "scope":"orders.read orders.write","tenant_id":"tenant-A"}
```

- `iss`: trusted authorization server; `aud`: this specific resource server.
- `exp`/`nbf`: token is within its validity window; key/alg/signature must be valid.
- `scope`/`scp`: operation-level permission condition; **does not replace** per-order/per-tenant authorization.
- `sub` can be a user or a client: OAuth `client_credentials` typically represents a service, not a user.

Keep access token TTLs short; refresh tokens (if any) are **sent only to the authorization server** and protected according to the grant. Never use an **OIDC ID token** as an access token for a REST API just because both use JWT format. JWTs need key rotation/revocation handling; opaque tokens need introspection timeouts and fail-closed behavior. Where replay risk is high, consider sender-constrained tokens such as **mTLS-bound** or **DPoP**, if supported by the ecosystem.

## 6. 401, 403, and `WWW-Authenticate` Are an HTTP Contract

### 6.1. With HTTP Basic

Missing or invalid credentials:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy-partner"
Cache-Control: no-store
```

### 6.2. With OAuth 2.0 Bearer

Missing token (challenge need not disclose error details):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Token sent but expired/invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.com/problems/invalid-token",
 "title":"Invalid authentication credentials","status":401}
```

Valid token lacking the required OAuth scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/insufficient-scope",
 "title":"Insufficient permissions","status":403}
```

Under RFC 6750, `invalid_request` maps to 400, `invalid_token` to 401, and `insufficient_scope` to 403. Never return sensitive details such as claims, token strings, real usernames, or internal reasons in the body. For missing **tenant/owner** permission, return 403 or 404 to hide existence depending on policy, and do not emit `insufficient_scope` if scopes were sufficient but the object itself is forbidden.

**HTTP 401 requires an appropriate `WWW-Authenticate` challenge** per HTTP semantics. Basic and Bearer have standard challenges. For an API key in a **custom header**, there is no universal standard challenge: pick a clear error policy, or define a custom scheme/challenge if using 401; never arbitrarily fake a Bearer challenge for a key in `X-API-Key`. For a valid key lacking permissions, 403 is usually appropriate.

### 6.3. Error Handling with Problem Details

If publishing `application/problem+json`, every error-emitting layer must conform to the schema:

```json
{
  "type": "https://api.example.com/problems/forbidden",
  "title": "Insufficient permissions",
  "status": 403,
  "detail": "You are not allowed to access this resource."
}
```

`detail` is for humans only; clients should rely on `type`/HTTP status or stable extension codes. **Never return `200 OK` with `{"success":false}`** for auth failures.

## 7. Choosing a Mechanism by Consumer

| Criterion | API Key | Basic | Bearer |
|---|---|---|---|
| Typical identity | App/partner | Account/service account | Client or end user |
| Credential | Custom API header | `Authorization: Basic` | `Authorization: Bearer` |
| Permissions | Key policy/quota | Account roles | Scopes/claims + resource policy |
| Lifecycle | Server-side rotation/revocation | Password rotation | Short TTL, refresh/introspection |
| Best suited for | Simple machine-to-machine | Legacy systems over TLS | Multi-client, OAuth delegation |
| Limitations | Long-lived secret, no user consent | Password repeated on every request | Replay if token is stolen |

A narrow batch job does not necessarily need full OAuth; a system with user consent and many third parties should not use a shared API key. Prefer keeping a well-governed, well-tested mechanism over changing it merely to "modernize" syntax.

## 8. Spring Security: Bearer JWT and Basic Per Route

Examples use **Spring Boot 3 / Spring Security 6** for a REST API. Dependency/bean names may vary across versions; always test against your actual stack version.

### 8.1. Separating Security Chains So Basic Does Not Leak Across Routes

```java
import static org.springframework.security.config.http.SessionCreationPolicy.STATELESS;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain legacyBasic(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/legacy/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(STATELESS))
            .authorizeHttpRequests(a -> a.anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

**Basic applies only to `/api/legacy/**`**, while Bearer JWT applies to the remaining `/api/**` routes. Spring evaluates chains by `@Order` and uses the first matching chain.

Basic requires an `AuthenticationProvider`/`UserDetailsService` and a password encoder; Bearer requires a JWT decoder verifying signature, issuer, and **audience**. Never hardcode passwords or rely solely on `hasAuthority`.

Baseline properties example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com
```

The issuer URI provides metadata/JWKs and validation; **the `orders-api` audience requires an additional validator**. Mapping `scope`/`scp` to `SCOPE_*` is a Spring Security convention, not a property of JWT itself.

**About CSRF:** `csrf.disable` in the example is only appropriate if these endpoints are truly **stateless and do not rely on auto-sent cookies/sessions** to authenticate write requests. When a browser sends cookies/sessions, perform CSRF analysis and keep appropriate protection; never copy this configuration mechanically into a web app.

### 8.2. Checking Permissions in the Resource Service

Even when `/api/orders/**` requires `SCOPE_orders.read`, the controller/service must still verify the tenant:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) { this.orders = orders; }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> find(
            @PathVariable String id, Authentication principal) {

        OrderView view = orders.findVisible(
                principal, id); // Check tenant/owner in the service.
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
```

Never return JPA entities containing sensitive fields. `OrderService` is a project-implemented interface; `findVisible` must perform a scoped query (or safe permission check) to prevent IDOR and existence side-channels for unauthorized resources.

### 8.3. Opaque Tokens: Same Header Mechanism

With opaque tokens, HTTP still uses:

```http
Authorization: Bearer <opaque-access-token>
```

Spring can use Resource Server opaque-token introspection instead of JWT validation:

```java
.oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()))
```

Choose **only one** configuration matching the issuer/token contract. The introspection endpoint must have TLS, authentication, timeouts, and a fail-closed policy; never log tokens. If supporting multiple issuers/token formats, design a trusted resolver and test for token confusion.

## 9. Spring Security: API Keys Need a Custom Mechanism

Spring Security supports Basic and OAuth2 Resource Server out of the box; **custom `X-API-Key` headers** typically require a dedicated filter/provider. The filter's job is to verify the key and populate a trusted **`Authentication`** in the security chain.

Skeleton example (excluding DB/secrets management):

```java
final class PartnerApiKeyFilter extends OncePerRequestFilter {
    private final ApiKeyVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    PartnerApiKeyFilter(ApiKeyVerifier verifier,
                        AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String raw = request.getHeader("X-API-Key");
        if (raw == null || raw.isBlank()) {
            chain.doFilter(request, response);
            return; // Authorization later rejects anonymous requests.
        }

        var verified = verifier.verify(raw); // Optional<PartnerIdentity>
        if (verified.isEmpty()) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response,
                    new BadCredentialsException("Invalid API key"));
            return;
        }

        PartnerIdentity partner = verified.get();
        var authentication = new UsernamePasswordAuthenticationToken(
                partner, null, partner.authorities());

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
        chain.doFilter(request, response);
    }
}
```

`ApiKeyVerifier` and `PartnerIdentity` must be implemented; assume the verifier looks up the key ID, validates the hash/HMAC, checks revoked/expiry/tenant/permissions/rate-limit, and never returns the raw key or detailed failure reasons. With custom authentication, ensure the context lifecycle is properly managed/cleared by Spring Security so principals never leak across requests.

Register the filter only for `/api/partner/**` using a **dedicated `SecurityFilterChain`**, for example:

```java
@Bean
@Order(0)
SecurityFilterChain partnerApi(
        HttpSecurity http, PartnerApiKeyFilter filter,
        AuthenticationEntryPoint keyEntryPoint) throws Exception {
    return http
        .securityMatcher("/api/partner/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(s -> s.sessionCreationPolicy(STATELESS))
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .exceptionHandling(e -> e.authenticationEntryPoint(keyEntryPoint))
        .addFilterBefore(filter, UsernamePasswordAuthenticationFilter.class)
        .build();
}
```

This is an **additional chain** alongside section 8: `@Order(0)` ensures `/api/partner/**` is evaluated before the legacy (1) and Bearer (2) chains. Do not auto-register the filter **twice** across both Servlet and Spring Security; verify invocation counts.

If returning `401` for a custom API-key header, `keyEntryPoint` should publish a challenge matching the API's defined scheme; `WWW-Authenticate: ApiKey realm="partners"` is a **custom scheme** without universal support and must be documented. Never emit a Bearer challenge for an API key sent only via `X-API-Key`. If simply reporting insufficient permissions for an authenticated key, use 403 and Problem Details per the contract.

### 9.1. Do Not Build API Keys by Comparing Static Strings

Unsafe pattern:

```java
if ("super-secret-123".equals(request.getHeader("X-API-Key"))) {
    // allow everything
}
```

This creates a shared key that is hard to rotate, has no tenant scoping, and lacks auditing/expiry/quotas. Use key identifiers, registry/hash verification, mapped authorities, and rate limiting per key/principal/tenant. Secrets must come from a secure secret management system.

## 10. OpenAPI 3.1: Describing Each Mechanism with the Right Schema

### 10.1. Declaring `securitySchemes`

```yaml
openapi: 3.1.2
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /api/partner/orders:
    get:
      security:
        - partnerKey: []
      responses:
        "200": {description: List of orders belonging to the partner}
        "401": {description: API key invalid per contract}
        "403": {description: Insufficient permissions}
  /api/legacy/reports:
    get:
      security:
        - legacyBasic: []
      responses:
        "200": {description: Report data}
        "401": {description: Basic challenge}
  /api/orders/{id}:
    get:
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        "200": {description: Order within allowed scope}
        "401": {description: Bearer token missing or invalid}
        "403": {description: Insufficient permissions}
components:
  securitySchemes:
    partnerKey:
      type: apiKey
      in: header
      name: X-API-Key
    legacyBasic:
      type: http
      scheme: basic
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

`bearerFormat: JWT` is a **documentation hint**; it does not force tokens to be JWTs or verify signatures automatically. Never put real secrets in `example` fields or public curl samples.

### 10.2. OAuth Scopes Must Be Declared on an OAuth Scheme

For a plain HTTP Bearer scheme, `bearerAuth: []` is correct; **do not populate `[orders.read]` on an HTTP security scheme** to imply OAuth scopes. If an endpoint requires OAuth scopes and documents the OAuth flow, define it separately:

```yaml
components:
  securitySchemes:
    oauth2Client:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://id.example.com/oauth2/token
          scopes:
            orders.read: Read authorized orders
            orders.write: Create/update authorized orders
```

Operation:

```yaml
security:
  - oauth2Client: [orders.read]
```

This **describes** OAuth Client Credentials; it does not mean the backend issues tokens itself or accepts `orders.read` without checking the tenant. When an endpoint allows multiple authentication options, distinguish:

- `security: [{partnerKey: []}, {oauth2Client: [orders.read]}]` = **OR**.
- `security: [{partnerKey: [], oauth2Client: [orders.read]}]` = **AND**.

Never enable OR merely for testing convenience if one of the options is weaker and creates a policy bypass. Keep security requirements aligned with the actual Spring `SecurityFilterChain`.

## 11. Threat Model: Having a Credential Is Not Enough to Be Safe

| Threat | Mitigation |
|---|---|
| Key/token/password in URLs, logs, or analytics | HTTPS, headers, redact logs/proxies/APM, secrets manager |
| Compromised long-lived key/password | Narrow permissions, expiry, rotation/revocation, auditing/rate limits |
| Forged JWT or token from another API | Validate alg/signature/issuer/audience/time and JWKS |
| Copied/replayed token | Short TTL, revocation; sender-constrained tokens if needed |
| Valid scope but wrong tenant | Object-level authorization, tenant-scoped queries |
| Client credentials redirected to another host | Never forward `Authorization` cross-origin |
| Basic/key brute force | Rate limiting, detection, lockout policies |
| Browser using cookies | Appropriate CSRF, SameSite, CORS, and XSS defenses |
| Shared CDN serving someone else's data | `private/no-store`, cache integration tests |

**CORS is not authentication**; curl with a leaked key still works. TLS does not fix tokens leaked in `localStorage` via XSS or in application logs. Authenticator and authorization must be verified independently.

## 12. Testing HTTP and Spring Security

### 12.1. Minimum Test Matrix

| Test | Request | Expected |
|---|---|---|
| AUTH-01 | No `Authorization` header sent to Bearer route | 401 + `WWW-Authenticate: Bearer` |
| AUTH-02 | Bearer with invalid signature, expired, or wrong audience | 401, never reaches service |
| AUTH-03 | Token missing `orders.read` or reading wrong tenant | 403/404, no data leak |
| AUTH-04 | Token with sufficient permissions and matching tenant | 200 + JSON, proper cache policy |
| AUTH-05 | Basic missing/wrong password or sent to Bearer route by mistake | 401 + proper challenge, never accepted |
| AUTH-06 | API key missing/invalid/revoked or lacking permission | Error per contract; insufficient permission → 403 |
| AUTH-07 | Rotating two keys for the same partner | Short overlap works; old key blocked after revocation |
| AUTH-08 | Key/password brute force | Rate limited, audited, no leak of credential validity details |
| AUTH-09 | CDN and browser | No cross-tenant caching; CORS/CSRF match policy |

### 12.2. MockMvc for Bearer JWT

Example using `spring-security-test` to verify **authorization rules** in the application:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    void missingCredentialIs401() throws Exception {
        mvc.perform(get("/api/orders/ord-501"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("Bearer")));
    }

    @Test
    void tokenWithoutReadScopeIs403() throws Exception {
        mvc.perform(get("/api/orders/ord-501")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void permittedScopeCanReadVisibleOrder() throws Exception {
        mvc.perform(get("/api/orders/ord-501")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("ord-501"));
    }
}
```

This is an **illustrative test**, not yet wired into a project. You must import MockMvc/JUnit/spring-security-test static `SecurityMockMvcRequestPostProcessors.jwt`, and configure principal/tenant fixtures, database, and `OrderService`.

**Crucial boundary:** `jwt()` in MockMvc **simulates a valid `Authentication`**, and does not verify JWT signature, issuer, audience, or JWKs. You must add HTTP integration tests using **real tokens signed by a test key**, ensuring forged/bad-signature/wrong-aud/expired tokens are rejected by the resource server.

### 12.3. Real Tests for API Keys and Basic

For API keys, test the filter/provider against its registered route scope:

```java
mvc.perform(get("/api/partner/orders")
        .header("X-API-Key", testKeyValid))
    .andExpect(status().isOk());

mvc.perform(get("/api/partner/orders")
        .header("X-API-Key", testKeyRevoked))
    .andExpect(status().isUnauthorized()); // If the contract chooses 401.
```

For Basic, use a dedicated encoder/fixture and check `WWW-Authenticate: Basic`:

```java
mvc.perform(get("/api/legacy/reports")
        .with(httpBasic("legacy-service", "wrong-password")))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(HttpHeaders.WWW_AUTHENTICATE,
            containsString("Basic")));
```

Tests must traverse the real `SecurityFilterChain`, verifying the API-key filter is not auto-registered twice, routes do not overlap, and Basic is not confused with Bearer. For mTLS/proxies, add HTTP integration tests over a production-like path.

## 13. Practice Exercises

### A — Choose a Scheme with Justification

Select mechanisms for a **low-operation internal batch job**, a **legacy service** currently using Basic with a migration plan, and a **third-party SaaS** requiring user consent + scopes. For each case, state TTL, revocation/rotation, tenant authorization, and browser security conditions.

### B — Return Correct HTTP Responses

Write status/header/body for: missing Bearer, expired Bearer, Bearer lacking `orders.read`, valid scope but wrong tenant, Basic wrong password, and revoked API key. Explain when `WWW-Authenticate` is required and why `200 {"success":false}` must not be used.

### C — Spring and Tests

Design `/api/partner/**` with API keys, `/api/legacy/**` with Basic, and `/api/orders/**` with JWT Bearer; write at least eight tests covering precedence, wrong scheme, key rotation, scope, audience, and tenant isolation. Include **real signed JWT tests**; `jwt()` in MockMvc does not test cryptographic validation.

### D — Investigating a Credential Leak

A key appears in proxy logs and an SPA token is stolen via XSS. Create a plan covering revocation/rotation, quotas/rate limits, log redaction, BFF where appropriate, and client notification. Distinguish **transport protection** from **post-compromise secret protection**.

## 14. Pre-Release Checklist

- [ ] Identify whether the principal is an app/client or user; AuthN is separate from resource/tenant AuthZ.
- [ ] TLS is mandatory; never put secrets in URLs, code, logs, or public examples.
- [ ] API keys have sufficient entropy, key ID, digest/HMAC, permissions/quotas, expiry/revocation, and rotation.
- [ ] Basic is limited to restricted zones, uses proper password encoder/challenge, and avoids shared accounts.
- [ ] Bearer validates signature, alg, iss, aud, exp/nbf, and scopes; opaque introspection is secure.
- [ ] Never confuse ID tokens with access tokens; never send refresh tokens to the resource server.
- [ ] 401 includes appropriate `WWW-Authenticate`; 403 for insufficient permissions; Problem Details leaks no secrets.
- [ ] Spring chains have clear matchers/order; API key filters are not auto-registered twice.
- [ ] CSRF/CORS, browser storage, and private data caching follow the threat model.
- [ ] MockMvc verifies statuses/headers/permissions; integration tests cover JWT validation/tenant/key revocation.

## 15. Key Takeaways

**API keys** suit simple integration identification when paired with quotas, rotation, and narrow permissions. **HTTP Basic** is a standard HTTP mechanism that resends Base64-encoded passwords, making it suitable primarily for legacy systems over TLS. **Bearer access tokens** offer flexibility with OAuth 2.0/OIDC, scopes, and TTLs, though stolen tokens can still be replayed; JWTs require proper signature/claims verification, while opaque tokens require introspection.

All three answer part of **"who is calling the API?"**, without fully answering **"are they allowed to operate on this order?"**. Strong REST API authentication rests on trust boundaries, secret/token lifecycle practices, accurate HTTP challenges, tenant/resource-level authorization, and evidence from integration tests—not just header names.
