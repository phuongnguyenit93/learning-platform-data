# Distinguishing Authentication, Authorization, and Transport Security

> **Chapter:** Authentication  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs by resource, URI, HTTP method/status, and data contract; practicing OpenAPI, pagination, caching, idempotency, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

A client calls `GET /api/orders/42` over HTTPS, attaching `Authorization: Bearer <access-token>`. The system must answer **three independent questions**:

1. **Authentication (AuthN):** Who is sending the request? Is the token or login session trustworthy?
2. **Authorization (AuthZ):** Is that identity allowed to read **order 42**, or only its own orders?
3. **Transport security:** Is the data between connection endpoints protected against eavesdropping, tampering, and endpoint spoofing?

An API with TLS but missing authorization can still let person A read person B's order; an API that fully verifies JWTs but transmits tokens over unencrypted HTTP can leak credentials. This lesson separates the three responsibilities, then combines them in a REST architecture with **OAuth 2.0 Bearer/JWT, TLS, Spring Security 6 / Spring Boot 3, OpenAPI, and testing**.

## Learning Objectives

- Accurately distinguish **identity verification**, **permission decisions on actions/resources**, and **transport channel protection**.
- Understand the access token lifecycle, what to check when an API receives a JWT or opaque token, and the limits of mTLS.
- Distinguish `401 Unauthorized`, `403 Forbidden`, and `404 Not Found` when hiding resources; use `WWW-Authenticate` correctly with HTTP.
- Design end-to-end TLS through a load balancer/API gateway, avoiding spoofed forwarded headers and overlooked internal hops.
- Configure a Spring Security resource server using Bearer tokens, scopes, and ownership/tenant checks in the service layer.
- Evaluate CORS, CSRF, cookies, caching, and logging; write meaningful security tests rather than only mocking a pre-built principal.
- Build an OpenAPI security contract and solve a multi-tenant API design/testing exercise.

## 1. Three Layers of Defense, Three Questions

| Layer | Question | Mechanism | Does Not Guarantee |
| --- | --- | --- | --- |
| **AuthN** | Who is the caller? | Login/session, access token, client certificate | That the caller is allowed to read every order. |
| **AuthZ** | What can the caller do on which resource? | Scope, role, tenant/owner ACL | That the token was not eavesdropped on. |
| **TLS** | Is the connection private/integral, and is the peer genuine? | HTTPS, certificate validation, mTLS | Valid JSON/business logic or correct permissions. |

```mermaid
flowchart LR
    U["Client"] -- "TLS hop 1" --> G["Gateway"]
    G -- "TLS/mTLS hop 2" --> A["Spring API"]
    A --> N{"AuthN token?"}
    N -- "FAIL" --> X["401"]
    N -- "PASS" --> Z{"AuthZ scope + owner?"}
    Z -- "FAIL" --> F["403/404"]
    Z -- "PASS" --> S["Service/DB"]
```

Alice has `orders.read` and calls `GET /api/orders/42`. AuthN verifies Alice; AuthZ checks that **order 42** belongs to the set Alice is permitted to view; TLS protects each hop of the request/response. The three concerns are independent: having HTTPS does not prevent IDOR, having a valid JWT does not prove ownership, and having an ACL does not replace encrypting credentials on the network.

The diagram depicts the logical layers; a gateway/filter may block before MVC, and the TLS handshake happens before HTTP.

## 2. Authentication: Models and Credentials

| Model | Purpose | Key Points to Remember |
| --- | --- | --- |
| **Session cookie** | Browser login, server-managed session | `Secure`/`HttpOnly`/`SameSite`, CSRF, and invalidation. |
| **OAuth2 access token** | Client calling a resource server | Bearer is a secret; requires issuer/audience/scope/time checks. |
| **OIDC ID token** | Client receiving user authentication info | Do not use by default in place of an access token to call APIs. |
| **API key** | Identifying an application/caller under a policy | Does not authenticate end users by itself; rotation/permission/rate limits. |
| **mTLS certificate** | Authenticating a workload at the TLS connection | Does not grant per-order permissions or represent an end user by itself. |

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

The resource server verifies the credential before constructing a principal. **OAuth2 does not mean JWT:** an access token can be a self-contained JWT or an opaque token requiring introspection. **OIDC** adds user authentication, while the API must still verify the access token issued to it.

Bearer means whoever **possesses** the token can present it to claim the corresponding access. TLS reduces eavesdropping but does not prevent a token from leaking via logs, compromised hosts, or XSS; use short TTLs, narrow scopes/audiences, and protect the token throughout its lifecycle.

## 3. JWT: Checking the Signature Is Only Part of It

A JWT may contain claims such as:

```json
{
  "iss": "https://id.example.test/realms/shop",
  "sub": "user-724",
  "aud": ["orders-api"],
  "exp": 1795107600,
  "nbf": 1795104000,
  "scope": "orders.read orders.create"
}
```

This is an **illustrative payload**; do not treat the values above as proof of a valid token. Anyone can **decode** the claims section of a JWT without verifying the signature. A resource server must check at least:

1. **Signature/algorithm**: valid signature against a trusted key and the algorithm configured for the issuer; never accept `alg=none` or let the token arbitrarily dictate the algorithm.
2. **Issuer (`iss`)**: matches a trusted authorization server; fetch/verify metadata/JWK endpoints over trusted HTTPS.
3. **Audience (`aud`)**: the token was issued for the current API, not an ID token or an access token intended for another resource.
4. **Validity period**: `exp`, `nbf`, and bounded clock skew; reject expired tokens.
5. **Subject and scope/authorities**: a stable identity within the issuer's scope and the permissions needed for the operation; do not treat a `role=ADMIN` claim as automatically trustworthy if the issuer/policy does not allow it.
6. **Revocation/rotation**: key rotation plan, token TTL, and handling revoked tokens when policy requires it. A self-contained JWT is not automatically invalidated just because a user logs out.

**Distinguishing `sub` from a database user ID:** `sub` is the subject defined by the issuer, not necessarily an internal ID; if multiple issuers are accepted, identities should be mapped by the pair (`issuer`, `subject`) or a trusted identity mapping to avoid `sub` collisions across tenants/issuers.

Anti-pattern: the server only calls `Base64.decode(payload)`, reads `scope=orders.read`, and grants access. This is **reading client-supplied data**, not authentication.

### Downsides of Long-Lived Tokens

Tokens lasting many days make a single credential leak far more damaging. Use appropriately scoped access-token lifetimes, keep refresh tokens only on clients allowed to store them securely, apply rotation/revocation based on risk, and restrict audience/scope. For machine-to-machine communication, consider OAuth client credentials and/or mTLS workload authentication; never embed a shared static API key in source code.

## 4. Authorization: Scope Does Not Replace Ownership

Only after a token is valid does the next question arise: **does the caller have permission to execute the operation on this specific resource?**

| Control Level | Example | Must Supplement With |
| --- | --- | --- |
| **Scope** | `orders.read` | Does not specify which orders can be read. |
| **RBAC** | `SUPPORT_AGENT` | Tenant/assignment and task-based permissions. |
| **ABAC/relationship** | `tenantId`, `ownerSubject` | Attributes must come from a trusted source. |
| **Object ACL** | Caller has a relationship to order 42 | Verify against real data in the service/DB. |

**BOLA/IDOR:** a user changes `/orders/42` to `/orders/43` belonging to someone else; the JWT, scope, and HTTPS may all be valid, yet returning order 43 is still a vulnerability.

Implement in layers: filters authenticate the token; method security checks permissions; the service/repository filters by `id + owner/tenant`; transactions/DB protect writes under concurrent state changes. Never accept a self-declared `ownerId` or `tenantId` from the client to grant permissions.

**403 or 404?** When policy permits disclosing existence while forbidding the action, 403 may be appropriate. When the existence of unauthorized orders must be hidden, return 404 as if the resource were not found, without accidentally leaking the owner via differing response bodies or timing.

## 5. HTTP 401, 403, and 404: One Request, Three Meanings

Suppose the endpoint `GET /api/orders/42` requires an access token and the `orders.read` permission.

| Status | Example | What Should the Client Do? |
| --- | --- | --- |
| **401 Unauthorized** | Missing Bearer token, invalid signature/expired/wrong audience. | Re-authenticate or obtain a new token via a valid flow; do not retry indefinitely. |
| **403 Forbidden** | Valid token, caller lacks `orders.read` permission or is denied by policy. | Do not refresh indefinitely; requires different permissions or logging into the right account. |
| **404 Not Found** | Order does not exist, or the API intentionally hides unauthorized orders. | Do not infer from the status code whether the order exists in the database. |
| **200 OK** | Authenticated, has scope and resource permission; order found. | Use the response according to HTTP caching/contract rules. |

HTTP authentication RFCs require **401 to include an appropriate `WWW-Authenticate` challenge**. For Bearer, a typical response is:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

For an invalid token, the challenge can include the standard error code:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

When a token is valid but **lacks scope**, an API following Bearer token error semantics can return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Do not leak tokens, other users' information, or signature-verification details** in `WWW-Authenticate`, Problem Details, or logs. A 403 does not always require a Bearer header when the denial is due to ownership/policy rather than a missing OAuth scope. Security error handlers depend on the runtime; do not arbitrarily catch every `AccessDeniedException` and turn it into `401`.

**Distinguishing input errors:** `400` may result from invalid JSON or parameters, `415` from the request media type, `409` from business state conflicts, and `412` from a stale `If-Match`. They do not replace 401/403 and must not be used to mask 5xx programming errors.

## 6. TLS/HTTPS: Protecting the Connection, Not Granting Business Permissions

TLS primarily provides **content confidentiality, data integrity, and certificate-based peer authentication** for a connection. In standard HTTPS setups, the client verifies the **server certificate** and hostname; mTLS adds client-side certificate verification. TLS has no understanding of `scope` claims, order owners, or JSON schemas.

A deployment should include:

- **TLS 1.2/1.3** with strong cipher suites, preferring TLS 1.3 where compatible; disable legacy SSL/TLS and weak configurations.
- **Full certificate validation**: certificate chain, SAN/hostname, validity period, and trust anchor; never use `trustAll` or skip hostname verification in production.
- **HTTPS on every path carrying credentials/PII**, including browser→gateway and gateway→service across networks; design trust boundaries across hops.
- **HTTP → HTTPS redirect** where appropriate and HSTS at the edge for browsers, after checking subdomain/rollout impact.
- **Secure cookies** for sessions, along with appropriate `HttpOnly` and `SameSite`; TLS does not prevent XSS or CSRF by itself.
- **Certificate rotation, expiry alerts**, and verification after every ingress/cert/proxy change.

**A valid TLS certificate does not prove the API is trustworthy in business terms.** It proves the connection reaches a peer matching the trust/certificate policy, not that the response has the right monetary amount or that the principal is authorized to act.

### 6.1 TLS Termination Introduces Another Trust Boundary

```mermaid
flowchart LR
    C["Browser / Mobile"] -- "HTTPS TLS 1" --> E["Ingress / LB"]
    E -- "HTTPS TLS 2 or mTLS" --> A["Orders API"]
    A -- "Internal TLS" --> D["Payment / DB if applicable"]
    E -. "Do not trust X-Forwarded-* from public clients" .- X["Trusted proxy config"]
```

If a load balancer terminates TLS and forwards plaintext HTTP over another network, **TLS from the client only protects the hop to the load balancer**. Whether to use TLS/mTLS on downstream hops depends on the trust boundary/threat model, but never assume that "because the client uses HTTPS, all internal traffic is encrypted."

`Forwarded` / `X-Forwarded-Proto` / `X-Forwarded-Host` can help a backend determine the public URI behind a proxy, but **only trust headers set or normalized by a trusted proxy**. Accepting these headers directly from clients risks wrong scheme/host redirects, incorrect `Location` headers, host-header injection, or bypassing HTTPS enforcement in the application.

### 6.2 Does mTLS Replace Bearer Tokens?

mTLS **authenticates identity at the TLS connection level**, which is often effective for service-to-service calls: the client certificate maps to a workload identity. It **does not by default** authenticate an end user interacting through a browser, nor does it enforce per-order permissions. A system can combine mTLS (workload) + access token (delegated end user) + resource-level authorization.

If an mTLS gateway forwards certificate identity to the backend via a header, the backend must only accept requests from the trusted proxy/mTLS link and ensure the gateway **strips/overwrites** the header rather than trusting caller-supplied headers.

## 7. Spring Security: Enforcing Authentication Before Authorization

In Spring Boot 3 / Spring Security 6, an OAuth2 Resource Server application can validate Bearer JWTs and then check scopes and ownership. The snippets below are **learning skeletons** and require actual dependencies, issuer/key configuration, storage, and error handling.

### 7.1 Dependencies and Trusted Issuer

The application needs Spring Web, Spring Security, and OAuth2 Resource Server with JWT decoding support. A reference configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test/realms/shop
```

The issuer is the token-issuing authority trusted by the organization. At runtime, it must fetch/verify valid metadata/JWKs and validate signature/issuer/time. **You must also check the audience** `orders-api`: configure an audience validator or the corresponding Spring Boot property for your version, then test a token with a valid signature but wrong `aud`. Do not treat `issuer-uri` as sufficient to guarantee an allowed audience.

### 7.2 Configuring SecurityFilterChain

```java
import org.springframework.context.annotation.*;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // ONLY suitable when the API is purely stateless with a Bearer header,
            // and does not use cookies/sessions to authenticate requests automatically.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

`authenticated()` only enforces **AuthN** for the route. It is not enough to authorize orders. `@EnableMethodSecurity` activates method security, and `@PreAuthorize` relies on authorities mapped from the token (e.g., `scope: "orders.read"` mapped to `SCOPE_orders.read` by the configured converter).

**Important note on CSRF:** disabling CSRF is only justified when the API truly does not rely on credentials automatically sent by the browser (sessions/cookies/applicable basic auth) to authenticate state changes. If the application uses **session cookies or refresh cookies for write actions**, proper CSRF defenses and SameSite/CORS policies are required; do not blindly copy `csrf.disable()` into every Spring application.

## 8. Checking Resource Permissions in the Service

The controller must not treat the `orders.read` claim as "can read every order":

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record OrderView(long id, String status, long totalMinor) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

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

In the service:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

interface OrderRepository {
    java.util.Optional<OrderRecord> findByIdAndOwnerSubject(
        long orderId, String ownerSubject);
}

record OrderRecord(long id, String status, long totalMinor) {}

class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderView getVisible(String callerSubject, long orderId) {
        OrderRecord order = repository
            .findByIdAndOwnerSubject(orderId, callerSubject)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new OrderView(
            order.id(), order.status(), order.totalMinor());
    }
}
```

This is a **simple ownership pattern**: the caller owns the order if `ownerSubject` matches. In real products, identity mapping may need `(issuer, sub)`, a trusted tenant ID, support-agent roles, scopes, and account status. The service/repository should enforce those conditions **within the query or transaction itself**; never accept a self-declared `ownerId` from query/header/body as authority.

For POST/PUT/DELETE, check the **action**, **resource state**, and **permissions**; use conditional updates/CAS or locking when needed. Checking once before writing does not guarantee the data has not been modified by a concurrent request.

### Why Return 404 for Unauthorized Orders?

`findByIdAndOwnerSubject` returning empty can mean either the ID does not exist or it belongs to another user. Returning the same `404` can reduce ID enumeration. Do not let differences in timing/message/cache leak information the status code is meant to hide. If policy requires explicitly returning `403`, design what information may be disclosed.

## 9. Browsers: CORS, CSRF, and Token Storage

- **CORS** restricts JavaScript from another origin from reading responses in the browser; **it is not authentication/authorization**. curl, mobile apps, and backends do not follow the browser CORS mechanism. `OPTIONS` preflight does not replace permission checks on the actual request.
- **CSRF** involves the browser automatically sending credentials such as session cookies to state-changing endpoints. Use CSRF tokens/Origin checks and `SameSite` per your threat model; if a Bearer token is explicitly attached by the client in a header, the CSRF risk differs, though XSS/token theft remains.
- **XSS/token storage:** `localStorage` can be read by compromised scripts; `HttpOnly` cookies reduce JS access but still require CSRF defenses. A BFF pattern can keep access tokens server-side and use a protected session cookie.

CORS requires an allowlist of origins/methods/headers and proper credentials configuration; never use a wildcard origin with credentialed browser requests. No client-side token storage is completely immune if the client is compromised: narrow scopes, short TTLs, CSP, and XSS mitigation remain essential.

## 10. Logs, Caching, and Communication Hops

| Risk Even with HTTPS/JWT | Mitigation |
| --- | --- |
| Logging `Authorization`, cookies, JWTs | Redact; log only route templates, error codes, and trusted trace IDs. |
| CDN serving Alice's order to Bob | `Cache-Control: private/no-store` where appropriate; caches must partition by auth. |
| Token appearing in query/referrer | Put credentials in Authorization/protected cookies, not URLs. |
| Backend plaintext HTTP across another network | TLS/mTLS per hop according to the trust boundary. |
| Unexpected JWT metadata/key changes | Trust issuer/JWKS over HTTPS, timeouts, rotation, and tests. |
| Bearer token copied from logs/XSS | Short TTL, narrow scope/audience; consider proof-of-possession if needed. |

Public data can still be cached when policy allows; `no-store` is especially suited for sensitive content/tokens. Never capture full JWTs for debugging; log only approved metadata under a retention policy.

## 11. OpenAPI: Describing Security Without Confusing It with Runtime

OpenAPI 3.1 describes Bearer auth and response behavior, but **does not automatically enable Spring Security or TLS**.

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
      summary: Get an order visible to caller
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
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Access token missing, invalid or expired
          headers:
            WWW-Authenticate:
              description: Bearer challenge
              schema: { type: string }
        '403':
          description: Permission missing when existence may be disclosed
        '404':
          description: Order absent or hidden by resource authorization

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status, totalMinor]
      properties:
        id: { type: integer, format: int64 }
        status: { type: string }
        totalMinor: { type: integer, format: int64 }
```

`bearerFormat: JWT` is merely a formatting hint. `security: [{bearerAuth: []}]` does not express scope semantics the way an OAuth2 security scheme does; if you need to document OAuth scopes in the spec, use a **`type: oauth2` scheme** with the flows/scopes matching the client type, while keeping actual endpoint authentication/authorization consistent.

`servers.url` using HTTPS is a contract commitment, **not automatic certificate configuration**. Documentation should explain the token issuer/audience, the `orders.read` permission, how 401/403/404 behave, and the policy of never returning raw tokens. `Authorization` fields must not be declared as `in: header` parameters; use security schemes.

## 12. Testing All Three Layers of Defense

A meaningful security test suite must verify **real JWT validation**, **resource-level authorization**, and **TLS edge configuration**. Testing only that a controller returns 200 when passed a pre-built principal proves none of the layers are secure.

| ID | Condition | Expected |
| --- | --- | --- |
| T01 | No Bearer token sent | **401** and `WWW-Authenticate: Bearer...`. |
| T02 | JWT with invalid signature, expired, or `nbf` not yet reached | **401**; service does not execute. |
| T03 | JWT with valid signature but wrong `iss`/`aud` | **401**; reject tokens meant for other APIs. |
| T04 | Valid token, missing `orders.read` | **403**; do not query orders. |
| T05 | Valid token + right scope, order belongs to caller | **200**, correct schema. |
| T06 | Valid token + right scope, order belongs to another tenant/user | **403/404** per policy, no data leak. |
| T07 | Tampered token or missing admin permission | Cannot perform unauthorized POST/DELETE. |
| T08 | Forged `X-User-Id: admin` sent | Does not alter the authenticated principal. |
| T09 | HTTP to the edge | Redirect to HTTPS or reject per policy; never issue tokens over plaintext. |
| T10 | HTTPS with mismatched hostname or expired CA | Standard clients **do not trust** the connection. |
| T11 | Gateway→API lacks TLS against policy | Configuration/transport check fails before production. |
| T12 | Unapproved CORS origin / CSRF with cookie session | Handled per policy without bypassing authentication. |
| T13 | Cache/proxy and two principals | Never leaks user A's private response to B. |
| T14 | New role/scope after token changes | Consumer + permission tests catch contract drift. |

### 12.1 MockMvc Testing for Authorization

Spring Security Test lets you create a mock JWT principal to **test filter/method authorization**, for example:

```java
// Skeleton: @WebMvcTest / MockMvc + Spring Security Test,
// with controller and mocked service properly configured.
@Test
void missingTokenReturns401() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "WWW-Authenticate",
            org.hamcrest.Matchers.startsWith("Bearer")));
}

@Test
void validPrincipalWithoutReadScopeReturns403() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(jwt().jwt(jwt -> jwt.subject("alice"))
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
    verifyNoInteractions(orderService);
}

@Test
void correctScopeCannotReadAnotherOwnersOrder() throws Exception {
    when(orderService.getVisible("alice", 42L))
        .thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND));

    mvc.perform(get("/api/orders/42")
            .with(jwt().jwt(jwt -> jwt.subject("alice"))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
```

**Limitation:** `with(jwt())` creates an authentication object for tests and **does not verify signature/issuer/audience/expiry of a real token**. You must add integration tests for `JwtDecoder` with test keys/a controlled JWK endpoint (or opaque-token introspection if using opaque tokens), along with tests for the auth entry point, error mapper, and owner/tenant database queries. Never claim "JWT verified" just because `with(jwt())` tests pass.

### 12.2 TLS Cannot Be Proven with MockMvc Alone

MockMvc does not perform a TLS handshake and does not prove the certificate chain, hostname validation, or proxy TLS termination. You need **end-to-end/network configuration tests** at the ingress/gateway (including internal hops), checking redirects/HSTS, certificate rotation, and any unauthorized entry paths. Test clients must keep **proper certificate verification enabled**, never using `-k`/`trustAll` and treating a 200 result as security success.

### 12.3 Testing Authorization at the Database

Integration tests should create two users Alice/Bob and two orders with different owners; call the API with Alice's token targeting Bob's ID and verify **no data or side effects occur**, even when varying the path/query/body. If policy returns 404 for unauthorized resources, test that the response and payload do not leak tenant/owner info; do not only assert an exception inside the service.

## 13. Three Diagnostic Scenarios

**A. Alice changes the URI to Bob's order.** Both HTTPS and the `orders.read` token are valid (**TLS/AuthN PASS**), but the service must block **resource-level AuthZ** with 403/404.

**B. A JWT has a valid signature but `aud=billing-api`.** The TLS channel and signature may be valid, yet **Orders API must reject the token** because the audience is wrong: 401 before checking ownership.

**C. Browser→gateway uses HTTPS, gateway→backend uses HTTP outside the trust boundary.** The browser sees a secure connection, but there is still a plaintext hop: transport security is **insufficient**. Backend TLS/mTLS and normalized forwarded headers are required.

## 14. Lab Exercise: Multi-Tenant Orders API

Design `GET /api/orders/{id}`, `POST /api/orders`, and `PATCH /api/orders/{id}` for a SaaS with users and support agents, running behind a TLS ingress. Tokens contain `iss`, `sub`, `aud=orders-api`, `scope`; orders have `tenantId`, `ownerSubject`, `status`, and `version`.

**Tasks:**

1. Draw trust boundaries client → gateway → API → DB, identifying hops using TLS/mTLS and where certificate validation occurs.
2. Design AuthN checking signature, issuer, audience, expiry, and key rotation; missing/invalid tokens return 401 with a Bearer challenge.
3. Design AuthZ for `orders.read/create/write`, owner/tenant, and support role; explain why scopes alone are insufficient.
4. Write the Spring `SecurityFilterChain`, `@PreAuthorize`, and repository queries scoped to trusted identity.
5. Write the OpenAPI 3.1 security scheme, 401/403/404 responses, and 412 for a stale `If-Match`.
6. Write at least eight tests: missing token, invalid signature/issuer/audience, expired token, missing scope, different tenant, valid owner, and spoofed user header. Include TLS ingress/JWT decoder/DB integration tests.
7. Choose a CSRF/CORS policy if the frontend uses cookies/BFF; design caching/logging so tokens/PII/other tenants' orders cannot leak.

**Passing Criteria:** 401 is used for AuthN failures; 403 or 404 for AuthZ per policy. JWTs are fully validated; TLS does not replace object ACLs. Order owner/tenant are not taken from the body, and PATCH updates use CAS/version. MockMvc `jwt()` tests scope/ACL, **not** decoder or TLS tests.

## 15. Pre-Release Checklist

- [ ] Separately define AuthN, operation permissions, and resource ownership/tenant.
- [ ] Verify token signature/issuer/audience/time; opaque tokens have policy-compliant introspection.
- [ ] Return 401 + proper `WWW-Authenticate`; 403/404 per policy without leaking information.
- [ ] Enforce BOLA/IDOR at the service/DB; guard writes with appropriate transactions/conditions.
- [ ] HTTPS/certificate validation at the edge and across hops; trust proxy headers only from controlled sources.
- [ ] Cookie/CSRF/CORS/XSS aligned with actual credentials; never use CORS as AuthZ.
- [ ] Never log/cross-cache tokens, PII, or unauthorized orders; have a rotation/revocation plan.
- [ ] OpenAPI matches Spring; test the JWT decoder, DB ACLs, and TLS end-to-end.

**Conclusion:** AuthN answers *who sent the request*, AuthZ answers *what they can do on which resource*, and TLS protects *bytes on each connection*. A trustworthy REST API must verify each layer and the entire client → gateway → service → database path.
