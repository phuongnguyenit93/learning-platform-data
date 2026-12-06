# OAuth 2.0, OpenID Connect, and the Role of the Resource Server

## 1. The Problem: Having a Token Does Not Mean Viewing Every Order

The Orders API exposes **GET /api/orders/{id}**. The server verifies the JWT signature successfully, yet allows reading any order ID: this is a **broken object-level authorization** vulnerability because token authentication is different from per-resource permissions.

Another mistake is sending an **ID token** instead of an **access token** to an API; both may be JWTs, yet they have **different intended recipients and purposes**.

This lesson belongs to the **Authentication** chapter of module **INTEGRATION_API_REST**, tied to resources/URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authorization, error handling, and Java/Spring. The focus is on **OAuth 2.0, OIDC, and the responsibilities of a resource server**.

**Objectives:** identify OAuth roles/flows, choose the right token, validate issuer/audience/time/scopes, implement a Spring Security Resource Server, protect tenants/orders, return proper 401/403 responses, and test invalid tokens as well.

## 2. What Problems Do OAuth 2.0 and OIDC Solve?

### 2.1. OAuth 2.0 Is an Access Delegation Framework

OAuth 2.0 enables a **client** to obtain an **access token** to access a **protected resource** under permissions granted by the AS.

| Role | Orders API Example | Responsibility |
| --- | --- | --- |
| **Resource owner** | Party with rights over the resource, typically a user | May consent to granting permissions per flow/policy; not every flow involves a user. |
| **Client** | Web/mobile/backend integration | Requests tokens and sends the access token to the API. |
| **Authorization Server (AS)** | Trusted OAuth/OIDC provider | Authenticates per policy, issues tokens, publishes metadata/JWKS or introspection. |
| **Resource Server (RS)** | Orders REST API | Validates the access token and enforces resource protection policies. |

**OAuth 2.0 is not a login protocol**; the client credentials grant does not even involve a user. Scopes **do not prove order ownership**.

### 2.2. OIDC Adds an Identity Authentication Layer

**OIDC** adds the **ID token**, validation rules for iss/aud/sub/exp/nonce, UserInfo, and discovery. The **Relying Party** verifies the ID token **intended for the client itself** to manage sign-in.

A product may simultaneously:

1. Use OIDC so users log in on web/mobile.
2. Use an **OAuth 2.0 access token** when web/mobile calls the Orders API.
3. Use **domain authorization** in the Orders API to decide whether this user may view the requested order.

**Logging in does not grant access to every API**; a valid signature does not turn an ID token into an access token.

### 2.3. Boundaries Between Client, AS, and RS

~~~mermaid
flowchart LR
    U["User"] --> C["Web/mobile client"]
    C -->|"Authorization Code + PKCE"| AS["OAuth/OIDC Authorization Server"]
    AS -->|"access token; possibly ID/refresh token"| C
    C -->|"Authorization: Bearer access token"| RS["Orders Resource Server"]
    RS -->|"JWT/JWKS or introspection"| AS
    RS --> P["Scope + tenant/object authorization"]
    P --> DB[("Orders DB")]
    DB --> RS
    RS -->|"200/201/401/403/404"| C
~~~

**JWTs** can be verified locally with a JWKS cache; **opaque** tokens usually require introspection against the AS.

## 3. Access Tokens, ID Tokens, and Refresh Tokens Are Not Interchangeable

| Type | Purpose | Intended Consumer | Common Mistake |
| --- | --- | --- | --- |
| **Access token** | Allows a client to call a protected resource. | An RS with the matching audience/policy. | Using it by default to confirm OIDC sign-in. |
| **ID token** | Confirms a user authentication event for an OIDC client. | Client/Relying Party checking aud/nonce/claims. | Using it as the Bearer token for the Orders API. |
| **Refresh token** | Obtains a new access token. | The AS token endpoint. | Sending it to the Orders API or writing it to logs. |
| **Authorization code** | Short-lived, single-use value exchanged for tokens. | Token endpoint with client/PKCE verifier. | Treating it as an access token or reusing it. |

**JWT is a format, not synonymous with access token**: an access token can be JWT or opaque.

### 3.1. Audience Prevents Token Substitution

An ID token with **aud=shopping-web** cannot be used at an API requiring **aud=orders-api**. Checking only signature/issuer creates a **token substitution** risk.

### 3.2. Claims Have Context, Not Absolute Authority

The following illustrative JWT payload is **already decoded**; it is not a validly signed token:

~~~json
{
  "iss": "https://id.example.com/realms/shop",
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1810000000,
  "iat": 1809996400,
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a",
  "client_id": "shopping-web"
}
~~~

Scope/scp/roles/tenant depend on the claim contract with the issuer; never trust claims from an untrusted source. Under **client credentials**, the subject may be a service.

## 4. Authorization Code + PKCE for User Sign-In

~~~mermaid
sequenceDiagram
    participant U as Browser/User
    participant C as Client
    participant AS as OAuth/OIDC AS
    participant API as Orders RS
    U->>C: Sign in
    C->>C: Generate state and PKCE verifier/challenge
    C->>AS: Redirect /authorize with state + challenge
    AS->>U: Authenticate and consent/policy
    AS-->>C: Redirect with code + state
    C->>C: Verify state
    C->>AS: POST /token: code + code_verifier
    AS-->>C: Access token, possibly ID/refresh token
    C->>API: GET /orders with Bearer access token
    API-->>C: Response per token, scope, order permissions
~~~

### 4.1. Securing Defensive Parameters

- **redirect_uri** is pre-registered and strictly matched by the AS, avoiding open redirects or arbitrary wildcards.
- **state** is unpredictable, bound to the sign-in transaction, and verified on callback.
- **PKCE code_verifier/code_challenge (S256)** binds the authorization code to the initiating client; essential for public clients and broadly recommended for authorization code flows.
- **nonce** in OIDC, when applicable, binds the ID token to the authentication event; **nonce does not replace state**.
- **Confidential clients** must authenticate at the token endpoint using an approved method; mobile/public clients cannot securely keep embedded secrets.

### 4.2. Example Authorization Code Request

~~~http
GET /authorize?response_type=code&client_id=shopping-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20profile%20orders.read&state=random-state&code_challenge=DERIVED_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: id.example.com
~~~

**state** must be unpredictable, **code_challenge** is derived from the verifier, and the AS must issue the proper scope/audience.

### 4.3. Exchanging the Code at the Token Endpoint

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=one-time-code&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=shopping-web&code_verifier=SECRET_VERIFIER
~~~

This illustrates a public client; a confidential client must authenticate per AS requirements. **Never log code/verifier/secret/token**. Consider XSS, CSRF, BFF, and token storage; avoid storing refresh tokens in localStorage by default.

## 5. Client Credentials, Refresh, and Flows to Avoid

### 5.1. Backend-to-Backend Without an End User

A scheduled reporting service can call the token endpoint with **client credentials**:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
~~~

**Basic here is used only to authenticate the OAuth client to the AS**, not as a token sent to the Orders API. Base64 is not encryption—use HTTPS, a secret vault, and credential rotation policies; the AS may support private_key_jwt, mTLS, or another method. Only after obtaining the access token does the client call the API with **Bearer access token**.

This grant **has no end-user login**. The API must map the service principal to a trusted tenant rather than trusting `X-Tenant-ID` from the caller.

### 5.2. Refresh Tokens Belong at the Token Endpoint

Refresh tokens are sent only to the **AS**, never to the API. The AS can rotate, revoke, and detect reuse; clients handle **invalid_grant** with bounds rather than refreshing indefinitely.

### 5.3. Avoid Legacy Grants for New Applications

Avoid the **implicit grant** (tokens via front channel) and **password grant** (client handles passwords) for new integrations. Prefer **Authorization Code + PKCE** or an appropriate grant.

## 6. JWT and Opaque Access Tokens: Two Validation Strategies

| Aspect | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Representation | Token with header, payload, and signature in JWT format. | Reference string with no payload that the RS interprets directly. |
| Validation | **Signature + algorithm + issuer/audience/expiry/claims**. | **Introspection** with the AS or a verification mechanism defined by the AS. |
| Performance | Can be verified locally with JWKS/cache. | Typically depends on network/AS or cached results. |
| Revocation | Self-validated JWTs may remain valid until exp without extra checks. | Introspection can return active=false, though caching delays revocation. |
| Risks | Accepting wrong aud/iss/alg; leaking claims; broken key rotation. | Leaking introspection secret; AS downtime; stale cache. |

**JWT payloads are typically only Base64URL-encoded, not encrypted**: avoid PII/secrets, and never trust a token just because it has three segments.

### 6.1. Validating a JWT at the Resource Server

1. **Signature/algorithm:** verify the signature with a key from the configured issuer, accepting only allowed algorithms; never accept alg=none, algorithm confusion, or an arbitrary jku URL from the token.
2. **Issuer (iss):** matches the pre-configured AS; never trust an arbitrary issuer self-declared by the token.
3. **Audience (aud):** contains the **orders-api** audience per contract; tokens issued for shopping-web or another service must be rejected.
4. **Lifetime:** validate exp, nbf, and a small clock skew policy; never extend lifetimes indefinitely.
5. **Token type/profile:** if the issuer uses a profile/claim distinguishing access tokens from ID tokens, enforce those semantics—not just the signature.
6. **Scopes:** recognize authorities only from claims agreed upon with the AS, such as orders.read/orders.write.
7. **Domain authorization:** verify actor, tenant, ownership relationship, and real resource state **after** the token is valid.

**The orders.read scope does not grant permission to read every order ID**.

### 6.2. JWKS, Key Rotation, and Fail Closed

The AS publishes a **JWKS** with public keys/**kid**; the RS caches/rotates keys via a trusted library. Never follow a JWKS URL supplied inside the token (SSRF); enforce TLS/timeouts and **fail closed** when verification cannot succeed.

### 6.3. Opaque Tokens Use Introspection

~~~http
POST /introspect HTTP/1.1
Host: id.example.com
Authorization: Basic <rs-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-access-token
~~~

Illustrative response:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["orders-api"],
  "iss": "https://id.example.com/realms/shop",
  "exp": 1810000000
}
~~~

This information is trustworthy only when received from the **configured introspection endpoint** over a protected channel after authenticating the resource server. **active=true** alone does not grant access to every resource; the RS still validates aud/scope/tenant per policy. An AS need not return all claims shown in the example. Introspection secrets must stay out of source code; caching must account for revocation delay, **timeouts**, and **fail closed** when verification fails.

## 7. Access Tokens in HTTP: Bearer, 401, and 403

When calling the resource server, the client sends the token in the **Authorization header**:

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json, application/problem+json
~~~

**Bearer** means whoever holds the token can use it within the token's scope and policy; therefore transmit it only over **HTTPS**, and never place it in query strings, URLs, logs, tracing attributes, or error responses. Access tokens and refresh tokens have different sensitivity levels, yet both require protection.

| Case | Typical Response | Interpretation |
| --- | --- | --- |
| Missing token on a protected route | **401 Unauthorized**, with Bearer challenge | No valid credential provided. |
| Expired token/invalid signature/wrong iss or aud | **401**, possibly error=invalid_token | Access token cannot be accepted. |
| Valid access token missing required scope | **403 Forbidden**, possibly error=insufficient_scope | Authenticated, but lacks permission for the operation. |
| Sufficient scope, order belongs to another tenant | **403 or 404** per existence-hiding policy | Domain authorization denied. |
| Valid order and sufficient permission | **200 OK** with authorized data | Requires both token validation and object authorization. |

Example Bearer challenge per RFC 6750:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/unauthorized",
  "title":"Unauthorized",
  "status":401
}
~~~

Missing credentials may only require **WWW-Authenticate: Bearer realm="orders"**, without necessarily including error=invalid_token. For insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

**Do not turn every error into 401** causing the client to refresh tokens in a loop. 403 typically requires changing permissions/consent/policy; if the organization chooses 404 to avoid disclosing order existence, apply it consistently in the domain service and test that metadata does not leak.

### 7.1. OAuth Does Not Replace HTTPS, CORS, or CSRF

OAuth access tokens do not encrypt transport: use TLS and verify hostname/certificates. **CORS** is a browser cross-origin access policy, not an authentication mechanism. **CSRF** depends on how credentials are stored/sent: a REST API accepting only Bearer tokens in the Authorization header has a different CSRF surface than an app using auto-sent cookies/sessions. Never disable CSRF across all apps just because OAuth is used.

### 7.2. Limiting Permissions and Token Lifecycle

Prefer **least privilege**, narrow audiences, short operationally viable TTLs, refresh-token protection, revocation/rotation plans, and anomaly monitoring. **A valid JWT is not guaranteed to be unrevoked**; if near-immediate revocation is required, design token lifetimes, introspection/denylists, or other mechanisms based on actual risk. Consider **sender-constrained tokens** (mTLS/DPoP) to reduce stolen-token impact, though this requires coordinated support across AS, client, and RS.

## 8. Spring Boot: Resource Server Verifying JWTs

Examples use **Spring Boot 3 / Spring Security 6 on Servlet/Spring MVC**. Dependencies require **spring-boot-starter-security**, **spring-boot-starter-oauth2-resource-server** (with JWT/JOSE support), and the web starter. Use **OAuth2 Resource Server**; never write a custom filter that Base64-decodes and trusts claims.

### 8.1. Configuring Trusted Issuer/JWKS

Example application configuration (illustrative only—**do not create a new config file**):

~~~yaml
app:
  security:
    issuer: https://id.example.com/realms/shop
    jwk-set-uri: https://id.example.com/realms/shop/protocol/openid-connect/certs
~~~

Both URLs must come from **trusted AS metadata** per environment; the JWKS path is illustrative. Never read issuer/JWKS URLs from the token and connect to them. If no custom audience validator is needed, Spring Boot supports **spring.security.oauth2.resourceserver.jwt.issuer-uri** to auto-configure the decoder. In this example we define a custom decoder to explicitly illustrate the **audience check**.

### 8.2. SecurityFilterChain Checking Scopes at the HTTP Layer

~~~java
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
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .csrf(csrf -> csrf.disable())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/orders/**")
                            .hasAuthority("SCOPE_orders.read")
                        .requestMatchers(HttpMethod.POST, "/api/orders")
                            .hasAuthority("SCOPE_orders.write")
                        .anyRequest().denyAll())
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
~~~

**Assumption:** the API accepts only Bearer headers and uses no cookies/sessions, so CSRF is disabled for this API. **Do not apply csrf.disable() to apps using cookies**. Spring Security blocks unauthorized requests before the controller.

By default, Spring Security maps valid **scope/scp** claims into authorities prefixed with **SCOPE_**, so **orders.read → SCOPE_orders.read**. Issuers using custom roles/permissions claims need an explicit **JwtAuthenticationConverter** per contract; never trust roles from caller-supplied headers/queries.

### 8.3. Decoder Validating Signature, Issuer, Expiry, and Audience

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class OrdersJwtDecoderConfig {
    @Bean
    JwtDecoder jwtDecoder(Environment env) {
        String issuer = env.getRequiredProperty("app.security.issuer");
        String jwksUri =
                env.getRequiredProperty("app.security.jwk-set-uri");

        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(jwksUri).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);
        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("orders-api")
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error(
                                    "invalid_token",
                                    "Audience must include orders-api",
                                    null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        standard, audience));
        return decoder;
    }
}
~~~

**NimbusJwtDecoder** verifies the signature; **JwtValidators.createDefaultWithIssuer** validates issuer/timestamps; the custom validator enforces **aud=orders-api**. If the AS uses a specific token type/profile, validate that as well; operations must monitor algorithms, clock skew, and JWKS rotation.

**Never "fix" an audience mismatch by removing the audience check**. The AS must issue access tokens with the right audience for the API. Multi-issuer setups require separate trust/audience/mapping configs rather than trusting all issuers by default.

### 8.4. Object Permissions Still Belong in the Domain Service

~~~java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderView(UUID id, String status, long totalMinorUnit) {}

interface OrderQueryService {
    OrderView findAuthorized(String subject, UUID orderId);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrderQueryService service;

    OrdersController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID id, Authentication authentication) {
        return ResponseEntity.ok(
                service.findAuthorized(authentication.getName(), id));
    }
}
~~~

**findAuthorized** checks the actual **order and tenant**; map trusted identity to internal actor/tenant rather than trusting caller-chosen tenants. User and service principals have distinct semantics. **@RestControllerAdvice** can map domain exceptions into 403/404 Problem Details.

## 9. Alternative: Resource Server for Opaque Tokens

If the AS issues **opaque tokens**, configure introspection **instead of** a JWT decoder:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.com/realms/shop/introspect
          client-id: <client-id-from-secret-store>
          client-secret: <secret-from-vault>
~~~

In `SecurityFilterChain`, configure **opaqueToken** instead of **jwt**:

~~~java
.oauth2ResourceServer(oauth -> oauth.opaqueToken(
        Customizer.withDefaults()))
~~~

This **replaces** `jwt(...)` in section 8; do not paste both and expect the server to distinguish tokens by shape. Spring introspects the token and builds the authenticated principal/authorities. **active=true** is only the first condition; audience/scope/actor/tenant still must follow policy, using a custom **OpaqueTokenIntrospector** if needed to validate claims. Secrets must come from environment variables/vaults in real deployments—never leave placeholder literals in production, and never log tokens or sensitive introspection responses.

JWTs and opaque tokens differ in revocation, latency, networking, privacy, and operations. JWTs are not completely independent of the AS because of JWKS rotation; opaque tokens are not instantaneously revoked if introspection responses are cached.

## 10. OpenAPI: Publishing OAuth Scopes Without Mixing Up OIDC Roles

OpenAPI 3.1 can describe an **OAuth authorizationCode flow** and the scopes required for an endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      security:
        - OrdersOAuth: [orders.read]
      responses:
        '200': {description: Authorized order}
        '401': {description: Access token invalid or missing}
        '403': {description: Insufficient permissions}
        '404': {description: Not found or existence hidden}
components:
  securitySchemes:
    OrdersOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://id.example.com/authorize
          tokenUrl: https://id.example.com/token
          scopes:
            orders.read: Read authorized orders
            orders.write: Create authorized orders
~~~

If **client credentials** or other flows apply, describe them in the contract. **type: http, scheme: bearer** can be used when documenting only token transport without OAuth token acquisition/scopes. **OpenAPI does not configure backend security**; contract tests must verify 401/403/tenant behavior. The AS/OIDC client handles login, codes, refresh, and ID tokens; the RS only verifies the **access token** alongside resource policies.

## 11. Testing: Syntactically Valid Tokens Can Still Be Rejected

| ID | Scenario | Expected |
| --- | --- | --- |
| A01 | No `Authorization` sent | **401** and Bearer challenge; service not called. |
| A02 | JWT with wrong signature, wrong alg, expired/not yet valid | **401**, claims rejected. |
| A03 | JWT with valid signature but **wrong iss/aud** or a client ID token | **401**; prevents token substitution. |
| A04 | Valid token missing **orders.read** | **403** per policy. |
| A05 | Valid scope, order belongs to another tenant | **403/404**, no content leaked. |
| A06 | Valid permissions, valid order | **200** and matching tenant data. |
| A07 | Client credentials accessing a user-only endpoint | Rejected per policy; never impersonate a user as a client. |
| A08 | JWKS rotation or introspection active=false | New keys work per policy; invalid tokens rejected. |
| A09 | AS/JWKS/introspection timeout | **Fail closed**, error observed, token never accepted. |
| A10 | POST retry, refresh/revoke, redirected bearer | No duplicate side effects, token never forwarded cross-origin. |

### 11.1. MockMvc Testing HTTP Scopes with spring-security-test

Example for a Spring MVC app with the filter chain from section 8:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersSecurityIT {
    @Autowired MockMvc mvc;
    static final String ORDER_ID =
            "11111111-1111-4111-8111-111111111111";

    @Test
    void noTokenIs401() throws Exception {
        mvc.perform(get("/api/orders/{id}", ORDER_ID))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists("WWW-Authenticate"));
    }

    @Test
    void wrongScopeIs403() throws Exception {
        mvc.perform(get("/api/orders/{id}", ORDER_ID)
                .with(jwt().authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }
}
~~~

This test needs **spring-security-test**, Spring Security filters enabled, and an **OrderQueryService bean** (fixture/mock) for the context to start. Both rejected branches short-circuit before the controller and do not depend on order data. Some projects also need a test JWT decoder/mock issuer configuration to avoid contacting an AS at startup.

**Important:** the **jwt()** request post-processor **creates a pre-authenticated mock Authentication** and does not check signature, exp, iss, or aud of a real token. Therefore A02/A03/A08 must have **integration tests through a real decoder** using a trusted test AS/JWKS or introspection stub. Add tests for **valid scope + cross-tenant order** against a real DB/service rather than only mocking a 200. To assert RFC 9457 401/403 bodies, configure security exception handlers and test Content-Type and schema.

## 12. Operational Controls Often Overlooked

- **JWKS/introspection:** allowlist issuers, TLS, timeouts, rotation, validation failure metrics, never fail open; avoid logging raw tokens or introspection credentials.
- **Token lifetime:** allow small clock skew per policy; protect refresh tokens, consider revocation/caching; never inflate exp via overly wide clock skew.
- **Least privilege:** separate read/write/admin scopes and per-API audiences, enforce resource authorization in the service; never substitute client roles for user permissions.
- **Browser/mobile:** Authorization Code + PKCE, exact redirect URIs, appropriate state/nonce; keep tokens out of URLs, consoles, and crash reports.
- **Data protection:** HTTPS, rate limits, auditing of sensitive access, proper Cache-Control for private responses; CORS does not replace authentication.
- **Multi-tenant:** derive tenant from verified claims/registry and check against real data; a query parameter tenant is not proof of ownership.

## 13. Exercise and Checklist

**Scenario:** a web client logs in via OIDC and receives an **ID token with aud=shopping-web**, plus an access token with **aud=orders-api** and **scope=orders.read**. The API also allows a batch service using client credentials with scope orders.read. A developer plans to accept both the ID token and access token if they share the same issuer, and allow GET on all orders when the read scope is present.

**Tasks:** (1) Which token should be sent in the Orders API `Authorization` header, and why? (2) Why must the ID token be rejected even with a valid signature? (3) List at least five checks the resource server must perform. (4) Design responses for missing token, missing scope, and cross-tenant order. (5) Write three tests exposing the flaws in the proposal. (6) With client credentials, how do you bind the service to a tenant without impersonating a user?

**Solution outline:** send the **access token issued for orders-api**; the ID token is for the web client and has the wrong purpose/audience. The RS checks signature/introspection, issuer, aud, expiry, token type if applicable, scope, and **tenant/object authorization**. Missing/invalid token → 401 with Bearer challenge; missing scope → 403; unauthorized order → 403/404 per policy. Test wrong aud, valid scope + wrong tenant, and a service principal attempting user-scoped operations. The batch service maps client identity through a trusted registry/contract rather than relying on a caller-supplied tenant header.

**Release checklist:**

- [ ] Distinguish OAuth access tokens, OIDC ID tokens, and refresh tokens; never interchange them.
- [ ] Choose the right grant: Authorization Code + PKCE for users, Client Credentials for services.
- [ ] Resource server verifies **signature/active, iss, aud, exp/nbf, scope, and token type** per policy.
- [ ] Spring SecurityFilterChain guards routes appropriately; domain service checks tenant/order.
- [ ] 401/403/404 and WWW-Authenticate match the contract; never turn DB errors into token errors.
- [ ] Secrets/refresh/access tokens never enter URLs, logs, wrong-audience clients, or unexpected redirects.
- [ ] Test real decoder/introspection alongside MockMvc jwt(), plus key rotation/revocation/timeouts.

**Conclusion:** **OAuth 2.0** grants access via access tokens, **OIDC** adds login authentication via ID tokens, and the **resource server** verifies access tokens and enforces permissions on actual APIs. A validly signed token is not enough: **issuer, audience, lifetime, scope, subject, and per-resource permissions** must all align, backed by tests and operational monitoring.
