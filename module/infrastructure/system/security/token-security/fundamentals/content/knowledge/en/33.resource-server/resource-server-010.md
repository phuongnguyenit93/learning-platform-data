# Blocking Requests Before the Controller

A Java Spring Boot application exposes the API `GET /api/orders/42`. A client sends `Authorization: Bearer ...`. If the access token is expired, issued by an unknown issuer, intended for `payments-api` instead of `orders-api`, or lacks the `orders:read` scope, the system **must reject it before the controller runs**—preventing handlers from querying the database, calling services with side effects, or returning data before discovering the token is invalid.

This is a core responsibility of an **OAuth 2.0 Resource Server (RS)**: authenticate credentials, verify issuer/audience/validity, enforce API access policies, and forward only qualified requests to the business layer. In Spring Security, this normally executes inside the **Servlet filter chain** ahead of `DispatcherServlet` and controllers. However, **blocking in a filter does not mean all authorization can be solved in filters**: permissions on *a specific order, tenant, record owner, or business state* usually must still be checked inside services/databases once a trusted principal is established.

This lesson belongs to the **Resource server** chapter of **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. The module covers trust models, JWT/opaque token lifecycles, access/refresh tokens, OAuth 2.0/OIDC, claim issuance and validation, scopes, audiences, storage, revocation, and preventing token theft or replay. The direct focus here is **"Blocking Requests Before the Controller"**: understanding the Spring Security pipeline, implementing pre-controller authentication and route authorization, testing for bypasses and fail-closed behavior, and separating what belongs in the business layer.

> **Principle:** Without a valid access token satisfying route policy, **never invoke the controller**. Yet a valid access token is only a **necessary condition**—it does not prove the caller may view `orderId=42` or another tenant's data. Token format (JWT, opaque, encrypted) never changes this rule.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace the HTTP request flow from reverse proxy to `FilterChainProxy`, `SecurityFilterChain`, `DispatcherServlet`, controller, and service.
2. Distinguish **authentication** (valid token and trusted principal) from **authorization** (scope, audience, route permissions, object permissions).
3. Explain the roles of `BearerTokenAuthenticationFilter`, `AuthenticationManager`, `JwtDecoder` / opaque introspector, `SecurityContextHolder`, `AuthorizationFilter`, and exception translation in Spring Security.
4. Design **deny-by-default** rules and recognize when `securityMatcher`/`requestMatchers` can leave routes unprotected.
5. Verify access JWTs by signature, issuer, audience, timestamps, token type, and algorithm/key trust; reject ID tokens and refresh tokens presented as access tokens.
6. Use RFC 7662 introspection for opaque tokens and understand `active=false`, caller authentication, caching/revocation, and outages.
7. Return **401** on authentication failure and **403** when an authenticated principal lacks permission, per RFC 6750 and applicable profiles.
8. Choose CORS, CSRF, `SessionCreationPolicy.STATELESS`, cookie, and reverse-proxy policies based on client type.
9. Add method/business authorization checks for tenants and record ownership, and separate service principals from end users.
10. Write negative tests proving requests are stopped **before the controller**, not merely asserting HTTP error codes.
11. Address token replay, DPoP/mTLS sender binding, log redaction, JWKS/introspection outages, and incident telemetry.
12. Apply a security checklist to an API built with Java/Spring Boot.

## 2. Where Exactly Is "Before the Controller"?

### 2.1. HTTP Pipeline for Servlet Spring MVC

~~~mermaid
flowchart LR
    U[Client] --> P[Ingress / Reverse Proxy]
    P --> SF[Servlet Filter Chain]
    SF --> SC[Spring Security FilterChainProxy]
    SC --> AUTHN[Bearer Token Authentication]
    AUTHN --> AUTHZ[Route Authorization]
    AUTHZ --> DS[DispatcherServlet]
    DS --> HM[Handler Mapping]
    HM --> CT[Controller]
    CT --> SV[Service + DB Policy]
    SV --> DB[(Database)]
    AUTHN -->|Invalid token| R401[401 Unauthorized]
    AUTHZ -->|Insufficient permission| R403[403 Forbidden]
~~~

This diagram illustrates the **main path**. In practice, `FilterChainProxy` contains multiple security filters, and `DispatcherServlet` runs after Servlet filters. Spring Security decides whether a request proceeds to the controller. Earlier mechanisms such as ingress, WAF, or custom Servlet filters may block sooner; never assume a reverse proxy verifies access JWTs unless explicitly configured and tested.

### 2.2. Three Layers That Must Not Be Collapsed Into One

| Layer | Question | Example | Common enforcement point |
|---|---|---|---|
| **Authentication** | Is the credential valid, trusted, and of the right purpose? | Bad signature, expired, unknown AS. | Bearer authentication provider / decoder / introspector. |
| **API/route authorization** | Is the principal permitted to call this endpoint class? | `orders:read` for GET; `orders:write` for POST. | `AuthorizationFilter` via `requestMatchers`. |
| **Business/object authorization** | Is the principal allowed to act on **this specific object**? | User Beta reading tenant Alpha's order. | Service, method, and database policies after controller entry. |

Do not try to force all BOLA/IDOR checks into filter `scope` checks: `orders:read` authorizes **the operation type**, not ownership of every order.

### 2.3. Minimum Conditions to Prevent Controller Execution

~~~text
if token is absent on protected route:
    reject before controller
else if token signature/introspection/issuer/audience/time is invalid:
    reject before controller
else if token is valid but route authority is missing:
    reject before controller
else:
    pass authenticated principal to controller/service
    then check tenant/object-level authorization
~~~

"Blocking early" also saves cost: no database transaction opens and no unnecessary business logic executes. Still, **never use performance as an excuse to skip object authorization**.

### 2.4. Controllers Are Not Where All Side Effects Begin

Another Servlet filter, interceptor, or gateway hook might already log data, mutate headers, or trigger side effects **before** the controller. Thus, "the controller did not run" does not guarantee "zero side effects occurred." Design upstream filters to minimize side effects and **never invoke business services on unauthenticated requests**.

## 3. Spring Security Components in the Request Flow

### 3.1. Key Classes

| Component | Role | What must NOT be assumed |
|---|---|---|
| `DelegatingFilterProxy` | Bridges the Servlet container filter to the Spring security chain bean. | Validates JWTs or scopes itself. |
| `FilterChainProxy` | Selects one `SecurityFilterChain` matching the request. | Applies every filter from every chain to every route. |
| `SecurityFilterChain` | Ordered list of security filters for a group of requests. | Every request matches the chain being configured. |
| `BearerTokenAuthenticationFilter` | Extracts Bearer tokens via resolver and initiates authentication. | Knows JWT vs. opaque format, scopes, or tenant business policies. |
| `AuthenticationManager` / provider | Coordinates authentication of the Bearer credential. | Grants object-level permissions across all resources. |
| `JwtAuthenticationProvider` / `JwtDecoder` | Verifies JWT signature and claim validators; builds principal/authorities. | A valid signature automatically guarantees `aud`/scope/tenant. |
| `OpaqueTokenAuthenticationProvider` / `OpaqueTokenIntrospector` | Queries AS introspection and extracts validated metadata per profile. | HTTP 200 from introspection automatically means `active=true`. |
| `SecurityContextHolder` | Holds the authenticated principal/context for current execution. | Principal is always an end user; may be a service principal. |
| `AuthorizationFilter` | Evaluates route access via request rules / `AuthorizationManager`. | Replaces object-level ACLs before object data is even fetched. |
| `ExceptionTranslationFilter` / handlers | Translates authentication/authorization exceptions into HTTP handling. | Every application exception indicates an invalid token. |

Exact filter names and ordering can vary across Spring Security versions and configurations. Avoid hard-coding assumptions about rigid filter positions across projects. What matters is that **authentication executes before protected handlers are allowed**, and authorization decisions run on every request.

### 3.2. Two Common Bearer Authentication Paths

~~~mermaid
flowchart TD
    R[Authorization: Bearer token] --> F[BearerTokenAuthenticationFilter]
    F --> D{Resource Server token profile}
    D -->|JWT access token| J[JwtDecoder]
    J --> V[Verify signature and claims]
    D -->|Opaque access token| I[Authenticated RFC 7662 Introspection]
    I --> A[Require active true, trusted metadata]
    V --> P[Authenticated principal]
    A --> P
    P --> AZ[Route Authorization Manager]
    AZ -->|Permit| C[Controller and service policies]
    AZ -->|Deny| E[403 or appropriate denial]
    F -->|Missing/invalid credential| U[401 or corresponding auth failure]
~~~

The AS issues access tokens and manages grants; the RS **never re-issues access tokens simply upon receiving a Bearer credential**. Nor does the RS need the issuer's private signing key when verifying asymmetric JWT signatures: it uses the issuer's public verification keys / JWKS.

### 3.3. Do Filters Match by Path or Across All Routes?

With multiple `SecurityFilterChain` beans, **the first matching chain handles the request**; filters from one chain are never merged with another. A chain configured solely with `securityMatcher("/api/**")` leaves `/admin/**` unprotected unless another appropriate chain covers it. This is a common mistake that creates the illusion of "security enabled" while routes remain exposed.

### 3.4. Early Rejection and Response Handling

- Missing or invalid credential on a protected route → usually **401** with a Bearer challenge.
- Valid principal lacking scope/route permission → usually **403**.
- Valid token and route, but order belongs to another user → **403 or 404** per API disclosure policy, decided in the service.
- AS introspection or JWKS dependency failure → **never default to allowing**; distinguish availability errors from invalid credentials in responses and logs.

### 3.5. Async and SecurityContext

Spring Security manages `SecurityContext` per request/thread strategy. If controllers or services run async tasks, background executors, or reactive pipelines, **never read context from global static variables** and never manually copy tokens across shared threads. Use proper framework context propagation and still check authorization where business data lives. Context leaks across threads or requests can turn one valid request into the wrong principal on another.

## 4. What Must Be Verified Before a Controller Runs

### 4.1. Access Tokens, Not "Any String That Looks Like a JWT"

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <redacted-access-token>
~~~

Different credentials clients may send:

| What the client sends | Can the RS accept it as an OAuth access token? | Why |
|---|---|---|
| **Signed JWT access token** with right issuer/audience/profile | Yes, after verifying signature and claims. | Access token profile meant for this RS. |
| **Opaque reference access token** | Yes, if introspection/contract confirms active and right RS. | Token state and metadata reside at the AS. |
| **JWE encrypted access token** | Only per an RS-supported and fully validated profile. | Requires decryption keys, issuer trust, and claim/purpose checks. |
| **OIDC ID token** | **Never** use instead of an access token. | `aud` and purpose belong to the client authenticating the user. |
| **Refresh token** | **Never** send to an RS. | Used at the AS token endpoint to request fresh access tokens. |
| **Authorization code** | **Never** use to call APIs. | Exchanged once at the token endpoint with client/PKCE binding. |
| **Client assertion JWT** | **Never** an API access token by itself. | Authenticates the OAuth client per profile. |
| **Access token for another audience** | **No**. | Cross-service token forwarding / token substitution. |

### 4.2. Checking Only the JWT Signature Is Insufficient

For JWT access tokens, the RS must check:

1. **Token purpose/type** matches the access-token profile; reject ID tokens.
2. **Trusted issuer (`iss`)** matches the configured AS.
3. **Trusted signing algorithm/key** per allowlist and trusted JWKS/`kid`; reject `alg=none` and untrusted key URLs.
4. **Audience (`aud`)** includes this resource's identifier.
5. **Timing (`exp`, `nbf`, and `iat` as needed)** within bounded clock skew.
6. **Scopes/authorities** sufficient for the route.
7. **Client/subject/tenant semantics** suitable for the route (service vs. user, token exchange where used).
8. **Sender binding/revocation/state** if required by token profile and risk policy.
9. **Business object ownership** in the service/data layer after route permission passes.

A validly signed JWT with `aud=payments-api` must never be accepted by Orders RS.

### 4.3. Opaque Tokens Require Authenticated AS Introspection

For opaque references, the token may simply be a random CSPRNG string. The RS does not decode claims from the token string; it calls **RFC 7662 introspection** over TLS with AS-authorized client/service credentials. The RS must distinguish:

~~~json
{"active": true, "iss": "https://login.example.com", "aud": ["orders-api"], "scope": "orders:read", "exp": 1893456000}
~~~

from:

~~~json
{"active": false}
~~~

**HTTP 200** from introspection can accompany `active=false`. The AS/RS profile must define mandatory metadata; when required `aud` or issuer/trust is missing, **fail closed** rather than defaulting to allowed.

### 4.4. "Authentication Completed" Does Not Guarantee the Right Tenant

Even if `sub=user-742`, `scope=orders:read`, and `aud=orders-api` are all valid, a request could still access `/api/orders/42` belonging to another user if the service fetches by `orderId` alone. That is **Broken Object Level Authorization (BOLA/IDOR)**, not a JWT parser bug. Pre-controller authentication blocking and service-level object ACLs are **two complementary layers**.

## 5. HTTP Bearer Behavior: Do Not Treat Tokens as Harmless Input

### 5.1. Bearer Token Format

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.com
Authorization: Bearer <redacted-token>
Accept: application/json
~~~

The `Authorization` header must be parsed strictly under Bearer policy, enforcing size limits and avoiding credential duplication or ambiguity. Never let a request arbitrarily switch to reading tokens from query strings, cookies, or body parameters to bypass policy when `Authorization` is missing.

### 5.2. Why Not Accept `access_token` in Query Strings?

~~~text
GET /api/orders?access_token=<secret>
~~~

URLs leak readily into browser history, reverse proxy logs, referrers, analytics, and traces. RFC 6750 describes multiple Bearer transports, yet the **`Authorization` header** is far safer to control. Configure resolvers to reject unwanted transports rather than "accepting a token wherever it happens to appear."

### 5.3. Copied Bearer Tokens Can Still Be Replayed

JWT, opaque, and JWE tokens used as **Bearer** credentials can all be replayed by anyone who copies the credential string before it expires. **JWT signatures and JWE encryption do not prove the sender is the original client.** Use TLS, prevent log/storage leaks, enforce short TTLs, narrow scopes/audiences, support revocation, and apply DPoP/mTLS when required by your threat model.

### 5.4. Header Spoofing and Trust Boundaries

Never build `Authentication` from client-supplied `X-User-Id`/`X-Tenant-Id`/`X-Roles` headers unless backed by a strict gateway-authenticated contract. Reverse proxies must strip or overwrite forwarded identity headers. An attacker can send:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
X-User-Id: admin
X-Tenant-Id: other-tenant
Authorization: Bearer <redacted-token>
~~~

Those headers **must never alter the verified `sub` or tenant**; services must rely on the trusted principal/context and re-check object policies.

## 6. Spring Boot 3 / Spring Security 6: Blocking Routes in the Filter Chain

### 6.1. Required Dependencies for Resource Server

A Spring Boot MVC application typically uses:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Versions are omitted here because projects manage them via the appropriate **Spring Boot dependency management / BOM**. Spring Security OAuth2 Resource Server JWT relies on the JOSE/JWT resolvers and decoders provided by the starter. Never write custom Base64 JWT-decoding filters to replace vetted components.

### 6.2. Minimal Configuration for a JWT Resource Server

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

`issuer-uri` must be a trusted issuer configured at deployment—never taken from `iss` or `jku` inside an unverified token. Spring Security can use issuer metadata discovery to locate JWKS; **evaluate startup/availability impacts if the AS metadata endpoint is unreachable**. Configure a trusted `jwk-set-uri` explicitly if startup discovery must be decoupled, ensuring issuer validation stays configured.

Basic issuer configuration **is not enough** to enforce `orders-api`'s specific audience requirement. Add an audience validator and profile validation.

### 6.3. Chain Selection and Deny-by-Default

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

**Example constraints:** `csrf.disable()` in `apiChain` **is appropriate only** when the API is truly stateless, authenticates **exclusively via Bearer headers**, and never accepts cookies or session credentials for state-changing endpoints. If the application also accepts auto-sent browser cookies or runs a BFF session, design **CSRF protection** rather than copying this mechanically. Configure CORS separately for cross-origin browser calls.

### 6.4. Why Use Two Chains?

`apiChain` matches only requests under `/api/**`. `fallbackChain` covers remaining routes—such as `/admin/**` or `/internal/**`—with deny-by-default except `/health`. **Without a fallback chain**, URLs outside `/api/**` may have no security chain applied at all. Selecting a chain via `securityMatcher` and matching rules inside it via `requestMatchers` are **two separate decisions**.

Avoid writing:

~~~java
// RISK: only /api/** is protected by this chain.
// Other routes might have no security chain at all.
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth.anyRequest().authenticated());
~~~

and mistakenly believing every controller is protected. New routes require coverage tests, and management/actuator/Swagger/internal endpoints need explicit policies.

### 6.5. Matcher Order Matters

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .anyRequest().denyAll())
~~~

Request rules are evaluated in order within a chain. Placing a broad `anyRequest().permitAll()` ahead of sensitive rules or omitting a route from `securityMatcher` creates bypasses. For evolving APIs, the safest pattern is **explicitly enumerating permitted routes/methods and denying everything else**, backed by tests covering every new route.

### 6.6. Avoid Manual Parsing Inside Controllers

~~~java
// AVOID:
@GetMapping("/orders/{id}")
public OrderDto get(@PathVariable long id,
                    @RequestHeader("Authorization") String header) {
    String sub = unsafeDecodeJwtPayload(header);
    return ordersService.read(id, sub);
}
~~~

Decoding a Base64URL payload without verifying signature, issuer, and audience is an authentication vulnerability. Spring Security must construct the principal from the Bearer credential **before the controller**; the controller receives only the framework-verified `Authentication`/`Jwt` and delegates object checks to service policies.

## 7. JWT Resource Server: Issuer, Audience, Expiry, and Algorithms

### 7.1. Trusted Public JWKS

Suppose the AS has issuer:

~~~text
https://login.example.com
~~~

and publishes its public JWK Set at a trusted configured URL:

~~~text
https://login.example.com/oauth2/jwks
~~~

The RS uses only that AS's public keys to verify asymmetric JWS signatures. **Never let a token choose the JWKS host** via `jku`, `x5u`, or unverified URL claims. `kid` selects a key **within the trusted key set**, never granting permission to fetch arbitrary URLs or files.

### 7.2. Combining Issuer and Audience Validators

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

@Configuration
public class OrdersJwtValidation {

    private static final String ISSUER = "https://login.example.com";
    private static final String JWKS =
        "https://login.example.com/oauth2/jwks";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token audience is not this resource",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience));

        return decoder;
    }
}
~~~

This example builds explicit **issuer/timing and audience validators** in Spring Security 6. It illustrates `RS256` for an assumed issuer profile, **not** a requirement that every AS use RS256; `PS256` or `ES256` also work when registered and supported. **Never enable arbitrary algorithms from the token's `alg` header.** When issuing JWTs per **RFC 9068**, also validate `typ=at+jwt`/profile and contract-required claims to prevent cross-JWT confusion.

### 7.3. Validators Must Run Before Authority Converters

`SCOPE_orders:read` is trustworthy **only after the JWT is verified**. Never decode `scope` via Base64URL in a custom filter to populate authorities before signature, issuer, and audience validation. Dropping or replacing the `JwtDecoder` bean can inadvertently lose validators; regression tests must catch wrong audience/issuer/time and algorithm confusion.

### 7.4. Mapping Scopes to Spring Authorities

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Configuration
public class JwtAuthorityMapping {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(scopes);
        return converter;
    }
}
~~~

And wire the converter into the resource-server DSL:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .jwt(jwt -> jwt
        .jwtAuthenticationConverter(jwtAuthenticationConverter())))
~~~

This configuration maps the `scope` claim (typically a space-separated string) into `SCOPE_orders:read`. If the AS uses an array `scp` claim or custom scope formatting, configure the converter and validation for the real schema. Never turn arbitrary `roles` claims into `ROLE_ADMIN` without audited mapping and tenant policies.

### 7.5. Accept Only the Appropriate Token Type

An OIDC ID token also carries `iss`, `sub`, `aud`, `exp`, and a valid signature. The RS must verify **purpose**: ID tokens usually carry the client ID as `aud`, while access tokens carry the RS's audience; if client and resource IDs could ever collide or an issuer mints multiple JWT types, add token-type/header/claim checks per profile. **An audience validator is necessary, yet not sufficient by itself against all token substitution.**

### 7.6. JWKS Rotation and Caching

The AS rotates signing keys from K1 to K2. The RS normally caches public JWKS rather than calling the AS on every request. When a new `kid` appears, JWKS may be refreshed per library policy; never fetch arbitrary `jku` URLs, allow unbounded refreshes/DoS from random `kid` values, or accept unknown keys during AS outages. During normal rotation, public K1 remains valid until unexpired tokens expire; when **private key K1 is compromised**, emergency trust cutoff is required.

## 8. Opaque Resource Server: Introspection Instead of Local JWT Verification

### 8.1. Common Configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://login.example.com/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: INJECT_FROM_SECRET_MANAGER
~~~

`client-secret` is a placeholder. Production needs managed secrets, TLS, proper introspection client authentication, and access controls. Never embed introspection credentials in SPA or mobile clients; they belong solely to the RS/backend.

### 8.2. HTTP Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS Filter Chain
    participant AS as Authorization Server
    participant ST as Token Store
    participant CT as Orders Controller
    C->>RS: GET /api/orders/42 + Bearer opaque T
    RS->>AS: POST introspection T with RS auth via TLS
    AS->>ST: Check token/grant/revoked/expiry
    ST-->>AS: Current token metadata
    AS-->>RS: active true/false and authorized metadata
    alt inactive or wrong audience
        RS-->>C: Reject before controller
    else active and right audience and scope
        RS->>CT: Continue with trusted principal
        CT-->>C: Business response after ACL
    end
~~~

### 8.3. Sample Request and Response

~~~http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <redacted-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<redacted-opaque-access-token>&token_type_hint=access_token
~~~

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "client_id": "shop-bff",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

RFC 7662 metadata fields vary by profile and AS. The RS needs a contract defining mandatory fields; when required issuer, audience, expiry, or purpose is absent, **never accept by default**. `token_type_hint` is only a lookup hint, not proof of token type.

### 8.4. Do Not Confuse HTTP Success with `active=true`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Introspection succeeded at the HTTP layer, yet the token is **inactive**. Spring's opaque introspector/provider must reject the token; never write custom code doing `if(status == 200) authenticated = true`.

### 8.5. Caching and Revocation

An opaque token can be revoked by the AS prior to expiry. If the RS caches `active=true` responses, it may keep accepting a revoked token **up to the bounded cache TTL**. Measure the **revoke-to-deny SLA** across caches and replicas. `active=false` should be blocked in the filter, while object/tenant policies remain in the service. Never let positive caches outlive `exp`, and never use raw bearer strings as metric labels.

### 8.6. Introspection Service Outages

If the AS returns 401/403 due to invalid RS credentials or returns 5xx/timeout, the RS **has no fresh proof that the token is active**. Never fail open. Return HTTP 503 when verification cannot be performed per API contract, distinct from clearly inactive tokens (401). If policy permits using cached active metadata within TTL, constrain it by expiry, audience, scope, risk, and consistency rules.

## 9. HTTP 401, 403, and Safe Rejection

### 9.1. Two Error Categories to Separate

| Request | Typical outcome | Reason |
|---|---|---|
| No Bearer on a protected route. | **401 Unauthorized** + Bearer challenge. | No authenticated principal. |
| Bearer with invalid signature/issuer/audience/`exp`. | **401** / `invalid_token`. | Credential rejected. |
| Opaque `active=false`. | **401** / invalid token. | Credential inactive. |
| Valid token lacking `orders:read`. | **403 Forbidden** / `insufficient_scope`. | Authenticated, lacks route permission. |
| Valid token, order in another tenant. | **403** or **404** per API disclosure policy. | Object-level authorization denial. |
| AS introspection unreachable. | **503** or fail-closed response per contract. | No verification result; do not declare credential invalid. |
| Malformed/duplicate Authorization headers. | **400/401** per Bearer resolver/profile. | Invalid request / ambiguous credential. |

### 9.2. `WWW-Authenticate` Response Samples

Missing token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Valid token with insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store
~~~

These examples reflect RFC 6750/profile behavior; actual frameworks or gateways may structure response bodies differently. **Never emit raw tokens, private user claims, or stack traces in HTTP errors**; `error_description`, if included, must stay brief, safe, and free of sensitive distinctions.

### 9.3. Using Appropriate Entry Points and Access-Denied Handlers

Spring Security Resource Server provides handlers such as:

~~~java
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;

// Example when explicitly customizing exception behavior:
http.exceptionHandling(ex -> ex
    .authenticationEntryPoint(
        new BearerTokenAuthenticationEntryPoint())
    .accessDeniedHandler(
        new BearerTokenAccessDeniedHandler()));
~~~

**This illustrates snippet code added to HTTP security configuration**, not a complete standalone Java file. In the resource-server DSL, the framework already wires Bearer handlers for common setups; override only when needed and test 401/403 responses. Never write a custom entry point returning 200 on missing auth or redirect JSON APIs to an HTML login page on access denial.

### 9.4. Log Errors Accurately Without Leaking Credentials

~~~text
JWT_INVALID_SIGNATURE
JWT_WRONG_ISSUER
JWT_WRONG_AUDIENCE
JWT_EXPIRED
OPAQUE_TOKEN_INACTIVE
INTROSPECTION_DEPENDENCY_FAILURE
AUTHORITY_INSUFFICIENT_SCOPE
OBJECT_PERMISSION_DENIED
DPoP_PROOF_INVALID
~~~

Event categories can feed RBAC-protected logs and metrics, **never reflecting full reasons or claims in public HTTP responses**. Never log the `Authorization` header, raw JWTs, refresh tokens, client secrets, or introspection form bodies. Invalid tokens may stem from client bugs or attacker probes; classify them safely via counts and context.

## 10. CORS, CSRF, and Sessions: "Blocking Early" in Browser Contexts

### 10.1. CORS Is a Browser Access Policy, Not Authentication

Cross-origin browser calls send a preflight `OPTIONS` request when required. Preflight requests normally **omit Bearer tokens**, so CORS must be evaluated before Security authentication/authorization blocks them incorrectly:

~~~mermaid
flowchart LR
    B[Browser] -->|OPTIONS preflight| C[CORS policy]
    C -->|Allowed origin/method/headers| S[Actual request with Bearer header]
    C -->|Not allowed| X[Browser blocks cross-origin call]
    S --> A[Spring Bearer Authentication]
    A --> Z[Scope and route authorization]
    Z --> CT[Controller]
~~~

CORS does not authenticate users: scripts or API clients outside browsers can invoke endpoints directly. **Never treat `Access-Control-Allow-Origin` as an API authorization policy.** The API must still verify tokens, scopes, audiences, and object ACLs.

### 10.2. CORS Configuration Sample

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.cors.CorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
    config.setAllowedHeaders(
        List.of("Authorization", "Content-Type"));
    config.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

This example uses Bearer headers without browser cookies. Attach it to the security chain via `.cors(Customizer.withDefaults())` when CORS is needed. If a BFF uses cookie credentials, CORS and CSRF policies differ; never set `allowCredentials=true` with wildcard origins or mix session-cookie endpoints and stateless JWT endpoints casually.

### 10.3. When Is Disabling CSRF Wrong?

CSRF occurs when a browser automatically sends credentials (such as session cookies) to a state-changing endpoint. A pure stateless API **accepting only `Authorization: Bearer` headers explicitly attached by JavaScript/clients** may disable the CSRF filter under its threat model; however:

- APIs accepting auto-sent session cookies → CSRF protection may be required.
- BFFs using login session cookies → require appropriate CSRF tokens, `SameSite`, and origin checks.
- Header-based Bearer APIs still require **XSS protection** because scripts on the origin can read or use tokens.
- DPoP, mTLS, and CORS do not automatically eliminate CSRF across every architecture.
- `SessionCreationPolicy.STATELESS` does not guarantee the application **receives zero credential cookies** from other middleware.

### 10.4. Sessions and Principals Differ from Access Tokens

Spring Security may store `SecurityContext` in sessions depending on the chain and framework. Bearer-only RSs typically choose statelessness so every request authenticates from its token without session confusion. Yet a BFF or web login may legitimately use session cookies. Never configure a single global chain with `csrf.disable()` and `STATELESS` for an entire app serving both browser sessions and token APIs without isolating scopes.

### 10.5. Preflight Exemptions Must Not Leak to Protected Requests

Allowing `OPTIONS /api/**` with `permitAll` can make CORS preflight work, yet **never** open all methods or routes to `permitAll` just because `OPTIONS` hit a 401. Use proper CORS handling, test preflight with allowed and disallowed origins, and confirm actual GET/POST calls still require Bearer tokens and scopes.

## 11. Route Matching: Where Unintended Bypasses Happen

### 11.1. `securityMatcher` and `requestMatchers` Are Two Separate Levels

~~~text
securityMatcher("/api/**")
    -> which SecurityFilterChain processes this HTTP request?

authorizeHttpRequests().requestMatchers(...)
    -> which authorization rule runs inside that chain?
~~~

If an app adds `/v2/orders` or `/internal/orders/export` while the security chain matches only `/api/**`, the new route may hit another chain or lack an appropriate policy. **Review route coverage on every deployment**, not just `JwtDecoder`.

### 11.2. A Broad Match-All Chain Placed First Swallows Secure Chains

~~~text
Order 1: securityMatcher("/**") -> permitAll
Order 2: securityMatcher("/api/**") -> require scope

Result: The second chain will never be selected.
~~~

Spring Security picks the first matching chain; filters from later chains are not stacked onto the chosen chain. When multiple chains are truly needed, assign explicit `@Order`, non-overlapping matchers, and a **deny-by-default fallback**.

### 11.3. Test Coverage for Routes and HTTP Methods

~~~text
GET    /health                  -> public only if intended
GET    /api/orders/42           -> SCOPE_orders:read
POST   /api/orders              -> SCOPE_orders:write
DELETE /api/orders/42           -> explicit strong policy or deny
GET    /api/admin/metrics       -> admin policy / deny
GET    /internal/reindex        -> deny unless explicitly authorized
GET    /actuator/health         -> distinct operational policy
GET    /swagger-ui/index.html   -> environment-dependent explicit policy
~~~

`anyRequest().permitAll()` or `requestMatchers("/api/**").permitAll()` is dangerous if placed in the wrong chain or rule. Unmapped new routes should **deny**, never expose themselves automatically. Test `GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE` against the API contract.

### 11.4. Path Normalization and Proxy Rewrites

Security matchers, Servlet containers, and Spring MVC may handle trailing slashes, encoded slashes, double slashes, semicolon path parameters, and forwarded prefixes differently across stacks. Testing `/api/orders/42` alone is insufficient: test path variants in your environment to confirm **the path evaluated by the security filter matches the MVC handler that executes**. Avoid writing untested custom URL regexes.

### 11.5. Error, Forward, and Async Dispatches

Servlet requests carry `DispatcherType` values such as `REQUEST`, `ERROR`, `FORWARD`, and `ASYNC`. Filter registration and Spring Security behave differently across dispatch types. If `ERROR` dispatch must be permitted for error rendering, narrow its scope per framework guidance and ensure internal forwards never expose protected business handlers. Async execution requires proper context propagation so principals never leak across requests.

### 11.6. Health Checks and Monitoring Must Not Become Public Admin APIs

`/health` should expose only minimal liveness status; readiness, deep health, actuators, and admin metrics require network, authentication, and permission policies suited to the deployment. Never "fix a 401 probe by setting `permitAll` on `/actuator/**`," which can expose secrets and configuration.

## 12. Method Security: Combining Route Authorization with Business Policy

### 12.1. Route Scope Does Not Prove Record Ownership

~~~text
GET /api/orders/{orderId}
  -> pre-controller: valid access token for orders-api
  -> pre-controller: has scope orders:read
  -> service: orderId belongs to this user/tenant?
  -> service: current business policy allows reading?
~~~

**Before the controller** is the right place to stop authentication, scope, and route violations. Object-level BOLA/IDOR checks usually require database queries or domain policies and must continue at the service/data boundary. Do not cram business SQL into an HTTP filter merely to claim every check happens "before the controller."

### 12.2. Enabling Method Security

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {}
~~~

### 12.3. Service Enforcing Both Scope and Record Filtering

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOwnedOrder(
            long id, VerifiedSubject subject) {
        return orders.findByIdAndTenantAndOwner(
                id, subject.tenantId(), subject.userId())
            .map(OrderDto::fromEntity)
            .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

`VerifiedSubject`, `OrderRepository`, `OrderDto`, and `OrderNotFoundException` are illustrative domain types that must be defined by the application. `VerifiedSubject` must originate from the trusted principal/introspection and current tenant permissions, **never supplied by the client**.

### 12.4. Database Authorization Predicate

~~~sql
SELECT id, tenant_id, owner_user_id, total_amount
FROM orders
WHERE id = :orderId
  AND tenant_id = :trustedTenantId
  AND owner_user_id = :trustedUserId;
~~~

A query embedding principal and object predicates is usually safer than "loading every order and hoping nobody forgets an owner check." For group sharing, admin delegation, or transaction state rules, extend the policy cleanly. Never let every user with `orders:read` read every order.

### 12.5. Check Before Side Effects

`@PostAuthorize` inspects results after the method has executed—too late if the method already transferred funds, sent notifications, committed data, or published events. For sensitive writes, check permissions **before acting** and handle transactions and races safely. `@PreAuthorize` checking scope alone also does not replace query/tenant predicates.

### 12.6. Technical Limits of Method Security

In many configurations, method security relies on Spring AOP interceptors; self-invocation (`this.method()`), non-proxied objects, background jobs, and message consumers may **bypass the interceptor**. Place business authorization at clean use-case/service boundaries, test every entry point, and never depend solely on HTTP `AuthorizationFilter`.

## 13. Multi-Tenant and Principal Type: Protecting Semantics

### 13.1. BOLA Example Despite a Valid JWT

~~~text
Verified token:
  iss=https://login.example.com
  sub=user-742
  aud=orders-api
  scope=orders:read
  tenant=tenant-beta

Request:
  GET /api/orders/9001

Actual record:
  orderId=9001
  tenant=tenant-anpha
  owner=user-999
~~~

The filter validates the token and lets the `GET` route pass, yet the service must **deny** access to another tenant's order. Never take the tenant from a public `X-Tenant-Id` header; check current membership per business security policy.

### 13.2. `sub` Is Not Always an End User

A `client_credentials` token represents a service/client principal, not a logged-in consenting user. Token exchange/delegation carries `act`/`sub` semantics per profile. Never treat `Authentication.getName()` or `client_id` as an end-user ID across all requests. User-only endpoints should enforce **principal type**, while machine APIs should require dedicated service roles/scopes.

### 13.3. Tokens from Different Issuers Do Not Share Permissions Automatically

Two ASs might both use scope `admin` while governing completely different clients, grants, and tenants. Bind scope-to-authority mapping to issuer/resource policy; never accept `role=admin` from another issuer to escalate rights in Orders. Check `iss`, `aud`, token purpose, scopes, and tenant mapping.

### 13.4. Forwarding Tokens to the Wrong Audience

Orders receives an access token with `aud=orders-api` and needs to call Payments. If it forwards that exact token to Payments, Payments must reject the wrong `aud`. For proper delegation, have the AS issue a token with audience `payments-api` or use **OAuth Token Exchange (RFC 8693)** per registration/policy; never alter JWT payloads or bypass validation.

### 13.5. Scope Is Not the Final Business Decision

`orders:refund` permits the delegated operation category, **not** refunding arbitrary amounts or orders. The service still verifies order state, payment ownership, approval thresholds, segregation of duties, and fraud policies. The route gate is only the outer layer of authorization.

## 14. Sender-Constrained Access Tokens: DPoP and mTLS

### 14.1. Bearer Replay Remains a Risk

Signed JWTs, `active=true` opaque tokens, and encrypted JWEs can all be **replayed verbatim** if presented as Bearer tokens after being copied. A Bearer filter validating token origin does not prove the current caller is the original sender.

### 14.2. DPoP per RFC 9449

Under a DPoP token profile, clients typically send:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: DPoP <redacted-access-token>
DPoP: <redacted-proof-jwt>
~~~

The RS must validate per profile:

1. Access token matches trusted AS/issuer, audience, scope, timing, and token type.
2. Token confirmation binding, e.g., `cnf.jkt`, comes from the trusted access token or introspection metadata.
3. DPoP proof JWT signature validates with the holder's public key.
4. `htm` and `htu` match the request HTTP method and target URI.
5. `iat`/`jti`/nonce and replay window/cache meet requirements.
6. `ath` binds the proof to the presented access token value.
7. Holder public key thumbprint matches the token's confirmation binding.
8. Route and business authorization still execute after sender proof succeeds.

**Default Bearer `oauth2ResourceServer().jwt()` in Spring Security does not mean full DPoP proof validation is active.** When DPoP is needed, integrate an RFC 9449–compliant library/filter/gateway and test missing proofs, wrong `ath`, replay, key mismatch, and method/URI mismatches. Never inspect `cnf` and still accept plain Bearer.

### 14.3. mTLS Certificate-Bound Access Tokens

Per RFC 8705, an AS can bind an access token to a client certificate thumbprint such as `cnf.x5t#S256`. The RS/gateway must require an **authenticated TLS client certificate** and compare thumbprints; never trust raw `X-Client-Cert` from public clients. When TLS terminates at ingress, use trusted authenticated propagation with strict boundary enforcement.

### 14.4. Sender Binding Does Not Replace Business Permissions

DPoP/mTLS proves the caller possesses the bound key material, not that the user may view `orderId=42`. If an attacker compromises both the token and holder private key, or triggers signing from a compromised client origin, sender binding alone cannot stop misuse. Continue protecting token storage, TLS, TTLs, scopes/audiences, grants, and object ACLs.

### 14.5. Proxies and URI Normalization

When verifying DPoP `htu` at a backend behind a reverse proxy, derive the external URI from **trusted proxy configuration**, never untrusted `X-Forwarded-Host`. Test TLS termination, path rewriting, canonicalization, and method/URI binding end-to-end.

## 15. Multiple Authorization Servers and Token Substitution

### 15.1. Issuer Allowlists Instead of Token-Directed Discovery

An RS may trust multiple issuers:

~~~text
https://employee-login.example.com
https://customers.example.com
https://service-login.example.com
~~~

Each issuer has its own JWKS, algorithms, audiences, roles, scope semantics, and client types. Never fetch arbitrary `jku`/`x5u`/`iss` URLs from unverified JWTs. When multiple issuers are required, use a trusted issuer allowlist and per-issuer validation managers; Spring Security's `JwtIssuerAuthenticationManagerResolver` supports this pattern when configured strictly to select only **trusted issuers**.

### 15.2. Cross-JWT Confusion

Different JWT types can all carry `iss`, `sub`, `aud`, and `exp`:

~~~text
OAuth JWT access token
OIDC ID token
private_key_jwt client assertion
DPoP proof JWT
JWT-Secured Authorization Request
Internal service assertion
~~~

The RS accepts **only access tokens** matching the right purpose/`typ`/profile, trusted issuer/audience/signature, and required claims. Never accept OIDC ID tokens (`aud` usually equals OAuth client ID) as API access tokens, and never treat DPoP proofs (signed by holder keys) as AS-signed access tokens.

### 15.3. Per-Issuer Authority Mapping

One issuer emitting `roles=["admin"]` and another emitting `scope="admin"` do not imply identical `ROLE_ADMIN` privileges in Orders RS. Converters must follow issuer/resource/tenant contracts; never map arbitrary signed claims directly into system-wide roles without policy.

### 15.4. Service Principals and Delegated Actors

`client_credentials` tokens represent service principals, not logged-in end users. Token Exchange (RFC 8693) introduces subject/actor semantics per profile; verify delegated audiences, scopes, and current authority. User-only endpoints should reject service-only tokens right at the route/policy boundary.

### 15.5. BFF Session Cookies Differ from Bearer RS

A web client may use an OAuth login cookie session while the API RS uses Bearer access tokens. When both live in one Spring Boot app, separate `SecurityFilterChain` beans, CSRF, sessions, and permissions cleanly. Never let web login sessions silently bypass Bearer-only API rules.

## 16. Custom Filters and Why Built-In Resource Server Support Is Preferred

### 16.1. Manual Base64URL Decoding Is Not Authentication

~~~java
// WRONG: extracting JWT payload without verifying signature.
String token = request.getHeader("Authorization").substring(7);
String payload = token.split("\\.")[1];
String json = new String(
    java.util.Base64.getUrlDecoder().decode(payload));
// Do not build Authentication authorities from this unverified data.
~~~

This snippet skips JWS signatures, `iss`, `aud`, `exp`, token purpose, and sender binding, and breaks on malformed headers. Use `BearerTokenAuthenticationFilter` with trusted `JwtDecoder`/`OpaqueTokenIntrospector` rather than rolling custom token parsers.

### 16.2. `OncePerRequestFilter` Only for Narrow Auxiliary Tasks

~~~java
// Sketch: add sanitized correlation, NOT a JWT validator.
public final class SafeCorrelationFilter
        extends org.springframework.web.filter.OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            jakarta.servlet.http.HttpServletRequest request,
            jakarta.servlet.http.HttpServletResponse response,
            jakarta.servlet.FilterChain chain)
            throws jakarta.servlet.ServletException, java.io.IOException {

        // Never log raw Authorization, Bearer, JWT or private claims.
        chain.doFilter(request, response);
    }
}
~~~

Custom filters for DPoP or proxy proofs must be reviewed for **filter ordering, dispatch types, error translation, fail-closed behavior, URI parsing, token resolvers, and negative tests**. Never swallow auth filter errors and let requests continue, and never dump request bodies or headers into exception logs.

### 16.3. Side Effects and Non-HTTP Entry Points

Rate limits and request-size bounds can live at gateways or Servlet filters ahead of expensive JWT cryptography. Yet business operations may also be invoked by scheduled jobs, message consumers, gRPC, or internal Java calls **bypassing HTTP filters**. Service/domain policies must guard those entry points using caller context rather than relying on a single MVC filter.

### 16.4. Method Proxies and Self-Invocation

A service method annotated with `@PreAuthorize` called via `this.method()` inside the same class can bypass Spring AOP proxies depending on configuration. Test method security directly and place checks at true architectural boundaries; never treat a controller 401 test as proof that every service invocation is authorized.

## 17. JWKS/Introspection Outages: Fail Closed Properly

### 17.1. Local JWT Verification Still Depends on Key Trust

JWT Resource Servers normally cache trusted public JWKS. If the Authorization Server goes offline briefly, the RS can keep verifying JWTs using cached keys **if trust policy allows**. However, when a new `kid` arrives, the RS needs a JWKS refresh, which fails if the provider is unreachable.

**Never:**

- Accept JWTs with an unknown `kid` just because JWKS is down.
- Enable `alg=none` or disable signature/audience/issuer validation to silence 401 errors.
- Fetch arbitrary `jku`/`x5u` URLs supplied by tokens.
- Allow unbounded JWKS refresh retries on random `kid` values (DoS risk).
- Log raw JWTs or secret material when decoders throw exceptions.
- Treat network decoder failures as "valid tokens."

### 17.2. Normal Key Rotation vs. Compromised Keys

~~~text
Normal:
  AS generates K2
  AS publishes public K2 in JWKS
  RS validates K2 in canary
  AS starts signing new JWT with K2
  AS stops signing with K1
  Keep public K1 as needed until existing authorized tokens expire
  Retire K1 safely

Compromise:
  Private K1 is leaked or signer misuse confirmed
  Emergency trust cutoff/reissue/revoke decisions
  RS must stop accepting attacker-forged K1 tokens per incident plan
~~~

Old tokens signed with K1 and still within `exp` remain valid during normal rotation. When private K1 is compromised, never keep trusting K1 just for availability. Log key lifecycle events and verify RS/JWKS cache propagation.

### 17.3. Introspection Outages for Opaque Access Tokens

The RS queries the AS/token store. If the AS returns timeouts/5xx or RS introspection credentials are rejected, the RS **has no fresh trusted active metadata**. Return 503 per API contract to signal a dependency outage; never turn timeouts into `401 invalid_token` causing endless client refresh/login loops.

Positive introspection caches may be used **within bounded TTLs** per risk policy, respecting `exp`, audience, scope, sender binding, and revocation-visibility SLAs. Never flip `active=false` into `active=true` for availability.

### 17.4. Revocation Before Expiry

- **Opaque access tokens:** AS revokes tokens/grants in its store; RS observes updates upon introspection or cache expiry.
- **Signed JWTs:** with local verification only, unexpired tokens remain accepted after revocation unless backed by denylists/`jti` state, revocation events, or online checks.
- **Refresh tokens:** used by the AS at the token endpoint with family/rotation/reuse detection; RS does not introspect them as access tokens.
- **JWE access tokens:** encryption does not provide automatic revocation; early revocation still requires state and policy.

Choose the **availability vs. revocation-latency** trade-off per SLA and measure end-to-end across regions, caches, and failovers. Never claim "instant opaque revocation" when RS caches exist.

### 17.5. Token Store Failovers Must Preserve Revoked State

Stale replicas or database snapshot restores can "resurrect" revoked tokens without consistency and DR controls. Security-sensitive APIs need sufficiently strong reads, invalidations, monotonic revocation state, or tightly bounded caches. This is an operational requirement of **blocking requests before the controller**, not purely a database concern.

### 17.6. Rate Limiting and Backpressure

~~~text
JWKS:
  trusted key cache
  bounded refresh when unknown kid appears
  fixed AS/JWKS origin
  alarm on signature/unknown kid spikes

Introspection:
  authenticated RS caller, TLS
  bounded timeout/retry/jitter
  circuit breaker and bulkheads
  cache bounded by token expiration/risk
  alarm on AS failures and revocation lag
~~~

Never fail open. Track p95/p99 token validation latency, JWKS refresh errors, introspection timeouts, cache hit/miss ratios, and 401/403/503 rates.

## 18. Telemetry: Proving Requests Were Blocked Without Leaking Credentials

### 18.1. Event Categories

~~~text
RESOURCE_AUTHN_MISSING_TOKEN
RESOURCE_AUTHN_INVALID_SIGNATURE
RESOURCE_AUTHN_WRONG_ISSUER
RESOURCE_AUTHN_WRONG_AUDIENCE
RESOURCE_AUTHN_EXPIRED
RESOURCE_AUTHN_WRONG_TOKEN_PURPOSE
RESOURCE_AUTHN_OPAQUE_INACTIVE
RESOURCE_AUTHN_INTROSPECTION_FAILURE
RESOURCE_AUTHZ_INSUFFICIENT_SCOPE
RESOURCE_AUTHZ_TENANT_DENIED
RESOURCE_AUTHZ_OBJECT_DENIED
RESOURCE_AUTHN_SENDER_BINDING_FAILED
RESOURCE_SECURITY_CHAIN_NOT_MATCHED
RESOURCE_JWKS_UNKNOWN_TRUSTED_KEY
~~~

Event names form an illustrative taxonomy; Spring does not necessarily emit all these names out of the box. Log events after trusted checks without serializing raw tokens, HTTP request bodies, or introspection client secrets.

### 18.2. Structured Security Event

~~~json
{
  "event_type": "resource.request.denied",
  "resource": "orders-api",
  "route_template": "/api/orders/{id}",
  "http_method": "GET",
  "trusted_issuer_ref": "company-login",
  "reason": "WRONG_AUDIENCE",
  "result": "DENIED_BEFORE_CONTROLLER",
  "correlation_ref": "req-internal-72",
  "timestamp": "2026-11-23T05:30:00Z"
}
~~~

`correlation_ref` is generated/checked by trusted infrastructure, never a raw bearer token. Never log full `/api/orders/42?token=...`, user/tenant PII, `Authorization`, cookies, `code_verifier`, refresh tokens, decrypted JWT/JWE plaintext, or raw token hashes as metric labels.

### 18.3. Low-Cardinality Metrics Examples

~~~text
resource_authn_total{resource,reason,result}
resource_authz_total{resource,route_group,decision}
resource_bearer_verification_seconds{resource,token_profile}
resource_jwks_refresh_total{issuer_group,result}
resource_introspection_total{resource,result}
resource_introspection_latency_seconds{resource}
resource_introspection_cache_total{resource,result}
resource_sender_binding_failure_total{resource,proof_type}
resource_security_chain_mismatch_total{application}
resource_revocation_visibility_lag_seconds{resource}
~~~

Avoid putting `sub`, email, attacker-supplied raw `kid`, `jti`, token fingerprints, order IDs, or high-cardinality tenant IDs in metric labels. For deep forensic correlation, use restricted logs with refs, retention policies, and approval—never turn Prometheus into a credential store.

### 18.4. What Do Sudden Spikes in 401 and 403 Mean?

| Symptom | Hypotheses to distinguish | Evidence |
|---|---|---|
| `JWT_EXPIRED` spike | Client refresh bug, clock drift, expired sessions. | AS issuance, clocks, token TTLs. |
| `WRONG_AUDIENCE` spike | Misrouted token forwarding, gateway routing, attack. | API client, audiences/grants, recent deploys. |
| `INVALID_SIGNATURE` spike | Attacker probes, issuer key-rotation bug. | Trusted JWKS, token `alg`, key lifecycle. |
| `OPAQUE_INACTIVE` spike | User logouts/revocations, random token probes. | AS active state, access patterns. |
| `INSUFFICIENT_SCOPE` spike | Client scope mismatch, privilege probing. | Client grants and API route policy. |
| `OBJECT_DENIED` spike | BOLA attempts, role changes, service bug. | Trusted subject/tenant/record refs. |
| `INTROSPECTION_TIMEOUT` spike | AS outage, network issue, token-store saturation. | AS P99, pool saturation, circuit breaker. |
| `CHAIN_NOT_MATCHED` spike | New route outside `/api/**`, proxy rewrite. | Route inventory and `SecurityFilterChain` mapping. |
| `DPoP_PROOF_INVALID` spike | Replay attack or client clock/nonce bug. | Token binding and proof validation logs. |

Do not label every 401 an attack, and do not assume every post-deploy spike is benign. Check origins and deployment versions before loosening security policies.

### 18.5. Security Testing Telemetry

In integration tests, attach a `controllerEntryCounter` or spy to prove **zero business entries** on invalid tokens. Emit `DENIED_BEFORE_CONTROLLER` only when tests/handlers truly verify that boundary—never infer it from HTTP 401 if a controller returned 401 after invoking services.

## 19. Threat Model: Bugs That Break the Pre-Controller Gate

| Bug / attack | Why it is dangerous | Mitigation |
|---|---|---|
| **Filter chain matches only `/api/**`** | `/internal/**` or `/v2/**` may skip protection. | Fallback deny chain, route inventory, matcher tests. |
| **`permitAll` chain placed before API chain** | Scope rules never execute. | Proper `@Order` and integration requests. |
| **Overly broad `anyRequest().permitAll()`** | Every new route opens publicly by default. | Deny-by-default. |
| **Manual Base64 JWT decoding** | Unverified claims create an authenticated principal. | Spring `JwtDecoder` / signature + claims validators. |
| **Missing issuer validation** | Tokens from rogue ASs accepted. | Trusted issuer/JWKS configuration. |
| **Missing audience validation** | Payments token accepted at Orders. | Per-resource `aud` validator. |
| **Accepting ID tokens as access tokens** | OIDC client identity misused for API access. | Token type/profile/issuer/audience checks. |
| **Accepting refresh tokens as access tokens** | Refresh credentials sent to RS risk token abuse. | Token purpose enforcement; AS-only refresh. |
| **Trusting unverified `scope`** | Attacker edits payload to gain admin. | Verify first, map authorities second. |
| **Authority mapping ignoring issuer** | Another AS's roles become local admin. | Per-issuer/profile mapping. |
| **Expired access token accepted** | Broken expiry validation or clock handling. | Validate `exp`/`nbf` and bounded skew. |
| **Token `kid`/`jku` driving JWKS fetch** | SSRF / key confusion, arbitrary issuer trust. | Trusted JWKS, bounded key lookups. |
| **Opaque HTTP 200 treated as active** | `{"active":false}` accepted. | Check `active=true` and metadata. |
| **Leaked introspection client credentials** | Unauthorized token metadata queries. | Secret Manager, RS auth / AS authorization. |
| **Fail-open on AS timeout** | Any token passes during AS outages. | Fail closed, bounded previously verified cache only. |
| **Positive cache living past `exp`** | Expired/revoked tokens stay accepted. | TTL cap and revocation-lag tests. |
| **Self-asserted `X-User-Id` header** | Principal/tenant spoofing. | Authenticated token principal only. |
| **Skipping object ownership checks** | BOLA/IDOR despite valid token. | Tenant/object ACL in service/DB. |
| **Turning `client_credentials` into user identity** | Machine identity hits user-only routes. | Principal type/actor policy. |
| **Disabling CSRF on cookie-using APIs** | Browsers auto-send session credentials. | CSRF/`SameSite`/origin checks on cookie endpoints. |
| **Treating CORS wildcard as API auth** | Misunderstood browser policy leaves API exposed. | Independent token/route authentication. |
| **Untrusted proxy forwarded headers** | Host/URI/tenant spoofing. | Trusted proxy config and stripping external inputs. |
| **DPoP-bound token missing proof verification** | Attacker replays token string. | Validate `cnf`, `ath`, `htu`, `htm`, `jti`. |
| **mTLS-bound token missing cert verification** | Sender constraint bypassed. | Authenticated TLS peer certificate binding. |
| **Custom filter swallowing `AuthenticationException`** | Fail-open or HTTP 200. | Framework exception handling and tests. |
| **Method-security self-invocation** | AOP checks skipped. | Architectural boundaries and tests. |
| **Controller returning 401 after side effects** | Looks denied, yet data changed. | Pre-controller gate; service auth before writes. |
| **Wrong JWT `alg` accepted** | Algorithm confusion / downgrade. | Fixed algorithm allowlist and key usage. |
| **Shared symmetric HS256 secret across RSs** | Every verifier holds key capable of minting MACs. | Prefer asymmetric verification where appropriate; isolate keys. |
| **Tokens in logs/traces** | Bearer replay / refresh-family theft. | Structured allowlists and redaction. |
| **No fallback for management routes** | Actuator/admin exposed. | Separate management security/network and deny defaults. |

### 19.1. No Single Control Is Enough

Enabling `oauth2ResourceServer().jwt()` is a good start, yet **wrong audience, scope mapping, BOLA, sender binding, and route coverage** still need explicit verification. Pre-controller filters shrink attack surface early; service/domain authorization protects what filters cannot see.

### 19.2. Do Not Mistake "403" for Proof That Data Stayed Safe

An API might call a service that updates a record and then throws `AccessDeniedException`, ending in 403. The HTTP status looks right while a side effect already occurred—**still a severe bug**. Use counters/spies, DB snapshots, and audit/outbox assertions to prove zero unauthorized side effects.

## 20. Case Study: Orders Resource Server Protecting Multiple Endpoints

### 20.1. Problem Setup

System architecture:

~~~text
Authorization Server: https://login.example.com

Shop BFF:
  confidential OAuth client "shop-bff"
  Authorization Code + PKCE
  access token audience "orders-api"

Orders Resource Server:
  GET  /api/orders/{id}       -> orders:read + record ACL
  POST /api/orders            -> orders:write + tenant policy
  POST /api/orders/{id}/refund-> orders:refund + payment policy

Payments Resource Server:
  audience "payments-api"
  separate scopes and object policy
~~~

Requirement: **never let the controller run when Bearer is invalid or lacks route scope**; inside controller/service, still verify owner/tenant before mutating data. The BFF never sends ID tokens or refresh tokens to Orders RS.

### 20.2. Request 1 — Missing Access Token

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Accept: application/json
~~~

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as Spring Security Filter Chain
    participant CT as OrdersController
    C->>F: GET /api/orders/42 without token
    F->>F: Protected route; no authenticated Bearer
    F-->>C: 401 Bearer challenge
    Note over CT: Not invoked
~~~

Expected: HTTP 401, zero calls to controller/service. If the controller runs and returns 401 itself, the filter/route coverage **fails the pre-controller gate requirement**.

### 20.3. Request 2 — Validly Signed Token with Wrong Audience

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["payments-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Illustrative payload for a signed test JWT from the AS. Orders RS must **reject inside `JwtDecoder`'s audience validator** even though signature, issuer, and scope match. Never forward to the controller. **Identical scope names cannot cross audience boundaries.**

### 20.4. Request 3 — Right Audience, Missing Scope

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "scope": "profile:read",
  "exp": 1893456000
}
~~~

The JWT authenticates cleanly, yet `GET /api/orders/42` requires `SCOPE_orders:read`. `AuthorizationFilter`/AuthorizationManager rejects with **403**. The controller does not run. Never "pass it through so the controller can check profile roles."

### 20.5. Request 4 — Valid Token and Scope, Order Outside Tenant

~~~text
Token:
  sub=user-742
  aud=orders-api
  scope=orders:read
  tenant=tenant-beta

Order 42:
  tenant=tenant-anpha
  owner=user-998
~~~

The filter lets the request through because the token and route are valid. The controller invokes the service; the service query/ACL sees the tenant mismatch and denies (403/404 per policy). **This is not a failure of the pre-controller gate.** System correctness depends on both layers. Returning the order would be BOLA/IDOR even though the security chain worked as configured.

### 20.6. Request 5 — Stolen Token Still `active=true`

A Bearer access token lands in application logs, and an attacker copies it to call Orders. Under pure Bearer semantics, the filter validates it **as a live credential**. Mitigating impact requires log redaction, revocation/short TTLs, tight audience/scope, sender-bound proofs, and anomaly detection. Never claim "`JwtDecoder` stops replay."

### 20.7. Request 6 — Introspection Timeout

Orders uses opaque tokens and AS introspection times out, with no valid cached result. The filter **must not** assume `active=true` and invoke the controller. Return the dependency error per API contract (typically 503 for outages) and alert telemetry. If a valid policy-permitted cache exists, respect expiry and revocation-window limits without turning caches into indefinite sessions.

### 20.8. Request 7 — URL Outside Chain Matcher

Another team adds `GET /v2/orders/42`, while the security chain matches only `/api/**`. Without a fallback deny chain, the endpoint escapes the OAuth RS authentication filter. Therefore, enforce **route inventory/coverage tests** and deployment gates confirming every protected handler sits under the right chain.

### 20.9. Layered Decision Matrix

| Request condition | Token verification | Route scope | Business ACL | Expected controller |
|---|---|---|---|---|
| No Bearer | Fail | Not reached | Not reached | **Not invoked** |
| Invalid signature | Fail | Not reached | Not reached | **Not invoked** |
| Wrong `iss` | Fail | Not reached | Not reached | **Not invoked** |
| Wrong `aud` | Fail | Not reached | Not reached | **Not invoked** |
| Expired token | Fail | Not reached | Not reached | **Not invoked** |
| Valid token, missing scope | Pass | Fail | Not reached | **Not invoked** |
| Valid token, right scope, cross-tenant order | Pass | Pass | Fail | **Invoked; service denies** |
| Valid token, right scope, owns order | Pass | Pass | Pass | **Invoked; allowed** |
| Opaque introspection outage | Unknown | Not reached | Not reached | **Not invoked** |
| DPoP-bound token, missing proof | Fail policy | Not reached | Not reached | **Not invoked** |

## 21. Negative Test Matrix: Proving Blocking Before the Controller

### 21.1. Test Fixtures

~~~text
Trusted issuer: https://login.test.example
JWKS: test RSA key K1 for RS256 only
Resource: orders-api
Other resource: payments-api
Client: shop-bff
User: user-test-742
Tenant: tenant-beta

Protected routes:
  GET  /api/orders/42
  POST /api/orders
  POST /api/orders/42/refund

Test JWT access tokens:
  T_good: iss trusted, aud orders-api, exp future,
          scope orders:read, subject user-test-742
  T_wrong_aud: valid signature, aud payments-api
  T_wrong_iss: valid test signature, iss another issuer
  T_expired: exp past
  T_bad_sig: payload changed after signature
  T_wrong_purpose: valid ID token for shop-bff
  T_no_scope: valid token, scope profile:read

Test opaque:
  O_active: AS returns active=true and authorized claims
  O_inactive: AS returns active=false
  O_timeout: AS unavailable
~~~

Use **test-only signing keys and dummy tokens**. Never put production private signing keys, refresh tokens, client secrets, or live JWTs into test fixtures or CI logs.

### 21.2. Authentication Tests

| Test | Input | Expected HTTP / decision | Controller entry |
|---|---|---|---|
| Missing Authorization | Protected GET without header. | 401 Bearer challenge. | 0 |
| Wrong scheme | `Authorization: Basic ...` on Bearer-only API. | 401 / invalid credential. | 0 |
| Empty Bearer | Empty/malformed header. | 400/401 per resolver/profile. | 0 |
| Duplicate credentials | Multiple ambiguous Authorization headers. | Reject; never pick arbitrarily. | 0 |
| JWT bad signature | Altered signed payload. | 401 invalid token. | 0 |
| JWT wrong issuer | Untrusted `iss`. | 401. | 0 |
| JWT wrong audience | `aud=payments-api`. | 401. | 0 |
| JWT expired | Past `exp`. | 401. | 0 |
| JWT not yet valid | Future `nbf`. | 401. | 0 |
| JWT unknown key | Unknown `kid` under trusted issuer. | 401 / controlled JWKS refresh. | 0 |
| JWT unsupported alg | `none`/HS256 when only RS256 is allowed. | Reject. | 0 |
| JWT wrong type | OIDC ID token / client assertion. | Reject token purpose. | 0 |
| Opaque inactive | HTTP 200 `{"active":false}`. | 401. | 0 |
| Opaque wrong audience | Active true, yet Payments `aud`. | 401. | 0 |
| Opaque RS auth failure | AS introspection returns 401/403 to RS. | Fail closed; infra auth error. | 0 |
| Opaque AS timeout | 5xx/timeout, no valid cache. | Fail closed; service error policy. | 0 |
| Refresh token as Bearer | AS-only refresh credential. | Reject. | 0 |

### 21.3. Route Authorization Tests

| Test | Input | Expected | Controller entry |
|---|---|---|---|
| Right JWT/GET scope | `orders:read` for GET. | Route allowed; business ACL next. | 1 |
| Missing read scope | `profile:read` for GET Orders. | 403. | 0 |
| Read-only for POST | `orders:read` for create. | 403. | 0 |
| Read-only for DELETE | No DELETE rule/permission. | Default deny. | 0 |
| Unknown API path | `/api/admin/metrics`. | Default deny. | 0 |
| Route outside API matcher | `/internal/reindex`. | Fallback deny. | 0 |
| New v2 route without policy | `/v2/orders`. | Fallback deny until configured. | 0 |
| Public health | `GET /health`. | Allowed only if explicitly configured. | Health handler only |
| Actuator deep endpoint | `/actuator/env`. | Explicit management policy/deny. | 0 if denied |
| Foreign issuer admin scope | `roles=admin` from another issuer. | Reject or unmapped authority. | 0 |
| Client credentials on user endpoint | Service principal calls `/me`. | Reject principal type/route. | 0 |

### 21.4. Tenant/Object Authorization Tests

| Test | Token/route | Expected |
|---|---|---|
| Own order | User Beta with `orders:read` → Beta-owned order. | Allowed. |
| Same tenant, another user's private order | Valid scope, wrong owner. | Deny per object policy. |
| Cross-tenant order | User Beta → Alpha order. | Deny; zero record leakage. |
| Tenant spoof header | `X-Tenant-Id: anpha` with Beta principal. | Header ignored/rejected as untrusted. |
| Wrong subject type | `client_credentials` token on user-only route. | Deny per domain principal policy. |
| Refund above approval threshold | Valid `orders:refund` lacking required approval. | Deny before side effects. |
| Refund after order cancelled | Valid scope, invalid business state. | Deny. |
| Method security self-invocation | Internal call bypassing proxy path. | Architectural check/test catches missing authorization. |
| Direct message consumer call | Same service without HTTP filter. | Domain authorization still enforced. |

### 21.5. Sender Constraints and Proxy Tests

| Test | Input | Expected |
|---|---|---|
| DPoP-bound token without proof | Token has `cnf.jkt`, no proof. | Reject. |
| DPoP wrong `ath` | Proof for a different token. | Reject. |
| DPoP wrong method/URI | `htm`/`htu` mismatch. | Reject. |
| DPoP reused `jti` | Proof replayed within window. | Reject. |
| DPoP proof key mismatch | Different holder key. | Reject. |
| mTLS bound cert mismatch | Different certificate thumbprint. | Reject. |
| Proxy-supplied fake subject | Public `X-User-Id=admin`. | Ignore/reject; zero elevation. |
| Forged `X-Forwarded-Host` | Claims attacker external host. | Cannot alter trusted URI/policy. |
| Mixed Authorization sources | Header token plus query token. | Reject ambiguity or strictly disallow query. |
| CORS preflight | Allowed/disallowed origin OPTIONS. | Proper browser CORS semantics; no API data. |
| Cookie CSRF | Browser session POST without CSRF. | Reject on cookie-auth endpoints. |

### 21.6. Failure and Resilience Tests

| Test | Setup | Expected |
|---|---|---|
| JWKS endpoint down | Cached key K1 valid. | Existing JWTs may verify under trusted cache policy. |
| JWKS endpoint down + unknown `kid` | No matching cached key. | Reject; never accept unsigned. |
| JWT alg downgrade | `alg=none` attempt. | Reject. |
| AS introspection down | Opaque token, no verified cache. | Fail closed; zero controller entry. |
| Positive cache expired | AS still down. | Do not extend active state indefinitely. |
| Token revoked mid-cache | Policy TTL / event invalidation. | Meets measured revoke-to-deny SLA. |
| Stale token-store replica | One region active after revoke. | Alert/consistency policy bounds stale acceptance. |
| Flood of unknown JWT `kid` | Many random headers. | Bounded JWKS refresh / rate limiting. |
| Flood of random opaque tokens | High introspection QPS. | Rate limits / circuit breakers protect AS. |
| Route rewrite behind proxy | `/api/orders` rewritten internally. | Security matcher and handler resolve same semantic route. |
| Wrong fallback chain order | `permitAll` chain ahead of API. | Test catches unintended controller entry. |

### 21.7. Do Not Test HTTP Status Codes Alone

A controller could return `401` after already executing `ordersService.delete()`. A status test `isUnauthorized()` would still PASS while security failed. Tests should assert:

~~~text
For invalid authentication / missing scope:
  HTTP response is denial
  controller entry counter is unchanged
  service/repository write methods were not called
  no domain event was published
  no DB mutation occurred
  no protected data leaked in response/logs

For valid auth + wrong object:
  controller may run
  service authorization denies
  no protected data or write side effects
~~~

That gives strong proof of **"blocking requests before the controller."**

## 22. Spring Security Tests: MockMvc and Real JWT Integration

### 22.1. Adding `spring-security-test`

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Spring Security provides `SecurityMockMvcRequestPostProcessors.jwt()` to create **test JWT authentication** without calling an AS. This is helpful for testing **route authorization**, provided you understand its limits.

### 22.2. MockMvc Test for Route-Level Authorization

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersRouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void protectedRouteWithoutTokenIs401() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedButWrongScopeIs403() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_profile:read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

This sample assumes the app defines `GET /api/orders/{id}`, the `/api/**` security chain is configured, and mock data/services introduce no side errors. If routes differ or custom error handlers apply, adapt to your deployment. For positive scope cases, mock services to return an authorized order; never mistake a mocked HTTP 200 for proof of production object ACLs.

### 22.3. Critical Warning About `jwt()`

The `jwt()` test postprocessor places a synthetic `JwtAuthenticationToken`/principal into the test security context. It **does not verify signatures using the production `JwtDecoder`**. Therefore:

~~~text
MockMvc + jwt() is useful for:
  403 vs scope/authority routing
  method authorization rules
  principal propagation

MockMvc + jwt() is NOT proof that:
  invalid signature is rejected by NimbusJwtDecoder
  issuer/audience/time validators actually run
  unknown kid/alg confusion is blocked
  JWKS rotation works
~~~

Write **separate integration tests** sending raw `Authorization: Bearer <signed-test-jwt>` through the real filter and `JwtDecoder` with a test-only issuer/JWKS/key set. Verify missing/invalid signatures, wrong issuer/audience, expired/`nbf`, `alg` allowlists, and token purpose.

### 22.4. Proving the Controller Was Never Invoked

Use a test fixture `ControllerEntryProbe` or a spy/counter in the test environment:

~~~text
before = controllerEntryProbe.count()

response = mockMvc.get(
    "/api/orders/42",
    Authorization="Bearer <expired-test-token>"
)

assert response.status == 401
assert controllerEntryProbe.count() == before
assert orderService.writeCalls == 0
assert databaseMutations == 0
assert noProtectedDataInResponse()
~~~

Pseudocode to illustrate the contract, not verbatim JUnit. For 403 missing scope, equivalent assertions must prove the controller never ran. For object ACL denials, the controller **may** run while the service must neither return nor modify unauthorized records.

### 22.5. Testing Multiple `SecurityFilterChain`s

~~~text
test "unknown protected route does not escape all chains":
    assert GET /v2/orders/42 without token -> DENY
    assert GET /internal/reindex without token -> DENY
    assert GET /api/orders/42 without token -> 401
    assert GET /health without token -> only permitted health info

test "broad permitAll chain cannot shadow API chain":
    introspect configured security chains and order
    request GET /api/orders/42 without token
    assert no controller entry
~~~

Do not rely only on reading `@Order` in source code; fire HTTP requests through the **full Spring Security chain** and maintain coverage across all paths in the API route inventory.

### 22.6. Checking 401/403 `WWW-Authenticate` and Zero Secret Leaks

~~~text
missing token:
    status 401
    WWW-Authenticate contains Bearer realm/challenge

invalid token:
    status 401
    no raw token/stacktrace in response/logs

valid JWT but scope missing:
    status 403
    optional insufficient_scope challenge per contract
    no controller invocation

opaque introspection timeout:
    fail closed according API service-error policy
    no raw introspection request body in logs
~~~

Inspect response headers/bodies, backend logs, and metrics. A custom error handler could leak `AuthenticationException.getMessage()` containing tokens or claims into JSON; security regression tests should catch that.

### 22.7. Testing Browser CORS and Cookie CSRF

- `OPTIONS` preflight from an allowed origin → proper CORS headers; **no protected resources returned**.
- Preflight from an untrusted origin → no `Access-Control-Allow-Origin` for that origin per policy.
- Actual protected GET/POST requests still require tokens/scopes even after preflight succeeds.
- If the same application has BFF/session-cookie endpoints, cross-site POSTs missing CSRF tokens must be rejected per browser/session contract.
- If the API is Bearer-only, document the CSRF analysis and verify cookies are never accepted as API authentication.

### 22.8. End-to-End Testing as a Security Acceptance Criterion

A strong test does not merely invoke the decoder and check `true`. It sends external requests to the app/gateway through the **trusted proxy, Servlet security chain, authentication, route authorization**, and (for positive paths) service/domain ACLs. DPoP/mTLS, audience, and JWKS/outage requirements are met only once verified against the **actual deployment topology**.

## 23. Incident Response: Detecting Requests Bypassing the Security Gate

### 23.1. Scenario

Following a release, a new `GET /v2/orders/{id}` endpoint is added. `apiChain` matches only `/api/**`, and the fallback chain was removed during a refactor. Monitoring shows requests without `Authorization` returning 200 with order data. This is a **security bypass**, not merely a missing controller annotation.

### 23.2. Response Steps

1. **Preserve evidence:** route, HTTP method, deployment version, timestamps, affected resources, and trusted logs; **never copy raw bearer tokens**.
2. **Triage severity:** is the endpoint meant to be public, did it expose PII/tenant data, and were unauthorized writes performed?
3. **Contain rapidly:** block the route at ingress/gateway or roll back safely; ensure the fix does not open another endpoint.
4. **Root-cause analysis:** `SecurityFilterChain` matchers/order, missing fallback chain, proxy rewrites, custom filters, method-security bypasses.
5. **Review logs and data access:** do not count HTTP 200s alone; audit business record reads/writes and object ACLs.
6. **Restore the proper gate:** protect paths/methods, `JwtDecoder` issuer/audience/timing, scopes/roles, and session/cookie profiles.
7. **Regression tests:** missing/bad tokens, wrong audience, unknown paths, methods, tenants, admin/management routes, and controller entry counters.
8. **Token/grant containment if needed:** if real access tokens leaked or attackers obtained grants, revoke tokens/refresh families per policy; a route bypass does not automatically require rotating AS signing keys.
9. **Deploy/canary:** verify the full proxy→RS chain, 401/403 and allowed metrics, and zero fail-open on AS outages.
10. **Post-incident:** require route-inventory/security-coverage checks in CI/CD, update code-owner reviews, refresh playbooks, and track time-to-detect metrics.

### 23.3. Signals to Distinguish

| Signal | Possible cause | Dedicated investigation |
|---|---|---|
| Protected route returns 200 with no token. | Chain matcher / fallback / `permitAll` bypass. | Test coverage and route inventory. |
| JWT with another `aud` accepted. | Missing or overridden audience validator. | Decoder bean, validators, test with real signed JWT. |
| Opaque `active=false` still accepted. | Buggy introspector code or stale cache. | AS response body, cache TTL, app fallback. |
| Expired access token still works. | Time-validation or caching bug. | Decoder, clock skew, timing policy. |
| Valid token returns cross-tenant order data. | BOLA/IDOR. | Service queries and object ACLs, not filter chain alone. |
| Spike of 401s after key rotation. | JWKS propagation or issuer mismatch. | K1/K2 timeline, caches, trust policy. |
| Spike of 503s on opaque APIs. | AS introspection or token-store outage. | Availability/HA and fail-closed policy. |
| Scope 403s after new deploy. | New API requires a scope clients were not granted. | Client grants, consent, route rules. |
| DPoP token accepted without proof. | Missing sender-bound enforcement. | Token `cnf` and proof verification path. |

### 23.4. Never Expose Sensitive Causes to Public Callers

Internal security logs may distinguish `WRONG_ISSUER` from `INVALID_SIGNATURE`, yet public responses should return only appropriate Bearer errors. Never return stack traces, raw JWTs, introspection response metadata, or private policy details. Use RBAC-protected internal correlation references for customer support.

### 23.5. Dropping Authentication for Availability Is the Wrong Fix

An operations team might suggest `anyRequest().permitAll()` or catching `JwtException` and setting `authenticated=true` to ride out an outage. That converts an infrastructure outage into a security vulnerability. The right path is **safe rollback, HA/cache policies, bounded retries, dependency isolation**, and fail-closed error responses.

### 23.6. Incident Metrics to Track

~~~text
time_to_detect_route_bypass
time_to_contain_unauthorized_route
affected_endpoints_and_methods
unauthorized_reads_and_writes_estimate
token_validation_coverage_percent
controller_entry_after_rejected_auth_attempts
revocation_propagation_latency
post_fix_negative_test_pass_rate
~~~

Metrics are **directional** and require verified evidence sources; never put user PII or token IDs into metric labels. If logs lack sufficient fidelity to bound impacted requests, report **uncertainty** rather than claiming zero unauthorized reads occurred.

## 24. Scenario Exercises with Answers

### 24.1. Exercise 1 — Controller Returns 401 After Running

A controller inspects `Authorization` manually, logs an audit/business event, and then returns `401 Unauthorized` for an invalid token.

**Answer:** Does not satisfy **blocking before the controller**. Authentication belongs in the Servlet/Spring Security filter chain; invalid requests must never reach protected controllers. Security-layer auditing can log safe events without running business logic first. Test with spies/counters and DB snapshots, not `status=401` alone.

### 24.2. Exercise 2 — Validly Signed JWT with Wrong Audience

An access token issued by the real AS with a valid RS256 signature and `scope=orders:read` has `aud=payments-api`. Orders RS verifies only the signature.

**Answer:** **Reject 401 before the controller.** Add trusted issuer and per-resource audience validation (`orders-api`), token type, and expiry checks. Signature proves only who signed it, not permission to call every RS.

### 24.3. Exercise 3 — Right Audience, Missing Scope

A valid token has `aud=orders-api` and `scope=profile:read`. `GET /api/orders/42` requires `orders:read`.

**Answer:** Authentication succeeds, and route authorization must return **403 Forbidden** without running the controller. The scope converter maps authorities from verified claims; the GET rule requires `SCOPE_orders:read`. Never use `anyRequest().authenticated()` in place of scope controls.

### 24.4. Exercise 4 — Request Missing `Authorization` Continues

`GET /api/orders/42` has no Bearer header, yet a custom filter checks the token **only if the header is present** and otherwise calls `chain.doFilter()`.

**Answer:** Fail-open on a protected route. Use Spring Resource Server + `authorizeHttpRequests`; missing credentials must yield a **401 Bearer challenge** without invoking the controller. Genuinely public routes must be explicitly declared.

### 24.5. Exercise 5 — HTTP 200 from Introspection

The AS returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Answer:** Token is **invalid**. An HTTP 200 from introspection does not mean active credentials. The RS must require `active===true` alongside issuer/audience/expiry/scope metadata per contract and reject before the controller.

### 24.6. Exercise 6 — AS Introspection Timeout

An opaque RS has no unexpired cached metadata and the AS token store is unreachable. Developers propose `catch(Exception) { return authenticated; }`.

**Answer:** **Never fail open.** Without proof the token is active, the protected controller must not run. Return 503 per contract to signal a dependency outage, or use a bounded prior-verified cache if permitted by policy. Add HA/circuit breakers and measure revocation SLAs.

### 24.7. Exercise 7 — Launching API v2 While Protecting Only v1

The app uses `securityMatcher("/api/**")`; another team adds `GET /v2/orders/42` with no fallback chain.

**Answer:** The route can escape the resource-server filter. Add a fallback deny chain and route-inventory/security-coverage tests; inspect ingress/proxy rewrites too. Never rely solely on `@PreAuthorize` on controllers assuming OAuth route policies apply everywhere.

### 24.8. Exercise 8 — `permitAll` Ordered Wrong

`@Order(1)` chain matches `/**` with `permitAll`; `@Order(2)` chain matches `/api/**` requiring JWT.

**Answer:** The first chain matches every request and the second is never selected. Fix chain order and matchers, explicitly allowlist public health routes, and add fallback deny. Write integration tests sending unauthenticated requests to `/api/orders`.

### 24.9. Exercise 9 — GET Allowed, DELETE Left Unconstrained

A client has `orders:read`; Spring rules check only `requestMatchers("/api/orders/**").authenticated()` for all methods.

**Answer:** Violates least privilege. GET requires read scope; DELETE/refund/write require dedicated scope rules and pre-side-effect business authorization. Unimplemented methods should `denyAll` rather than letting any authenticated client delete orders.

### 24.10. Exercise 10 — Can an Allowed CORS Origin Skip Tokens?

A browser at `https://app.example.com` passes CORS preflight, then sends an actual GET without a Bearer token.

**Answer:** The actual protected GET must return **401**. CORS is a browser cross-origin policy—it proves neither identity nor scope and does not replace JWT/introspection. `OPTIONS` preflight may lack credentials, yet actual methods must never become `permitAll`.

### 24.11. Exercise 11 — Disabling CSRF When Session Cookies Exist

A Spring Boot app has both BFF session-cookie `POST /app/payments` and stateless Bearer `/api/**`. A developer disables CSRF globally because "the API uses JWTs."

**Answer:** Insecure for stateful cookie endpoints. Separate filter chains and CSRF policies: Bearer-only APIs may disable CSRF per threat model, while cookie-authenticated flows require CSRF/`SameSite`/origin defenses. `SessionCreationPolicy.STATELESS` on one chain does not guarantee other routes ignore cookies.

### 24.12. Exercise 12 — Valid Scope, Wrong Tenant

A `tenant-beta` user holds `orders:read` and requests an order belonging to `tenant-anpha`.

**Answer:** Filters may let the token/route pass, yet service/DB must **deny at the object level**. Enforce verified tenant+subject/current roles in queries/ACLs without trusting `X-Tenant-Id`. This is BOLA/IDOR, not a JWT signature issue.

### 24.13. Exercise 13 — DPoP-Bound Token Without Proof

An access token carries `cnf.jkt`, yet the RS uses the default Bearer JWT decoder and ignores the `DPoP` header.

**Answer:** Fails sender constraints. The RS must verify proof signature, `ath`, `htm`/`htu`, freshness/replay, and holder thumbprint match. Validating only the token or `cnf` metadata does not prevent token-string replay.

### 24.14. Exercise 14 — mTLS-Bound Token and Spoofed Headers

A gateway terminates TLS, and the backend accepts `X-Client-Cert` straight from public callers without authenticating the gateway/source.

**Answer:** Untrustworthy header. Authenticate TLS client certificates at a controlled boundary, propagate proof/identity metadata across a trusted secure channel, and match the certificate thumbprint to the token binding. Otherwise reject.

### 24.15. Exercise 15 — MockMvc `jwt()` Passes While RS Accepts Fake JWTs

A test using `.with(jwt())` returns 200, yet production accepts tokens with an unknown `iss`.

**Answer:** The `jwt()` test postprocessor skips production `JwtDecoder` cryptographic validation. Write integration tests with **real signed test JWTs** and genuine Bearer headers exercising signature, issuer, audience, timing, `typ`, algorithm, and JWKS rotation. Mock `jwt()` scope tests remain useful for `AuthorizationFilter`.

### 24.16. Exercise 16 — Private Signing Key Compromised

The AS private JWT signing key is compromised; RSs still cache its public key and keep verifying JWTs until expiration.

**Answer:** Normal rotation overlap is **unsafe** when an attacker can mint forged tokens. Execute emergency trust cutoff, reissuance, and revocation policies, purge/update all RS/JWKS caches, and assess blast radius. Never enable `permitAll` to silence resulting 401s.

### 24.17. Exercise 17 — Valid Token with Side Effects Before Permission Check

A controller calls `refundPayment()` and then checks ownership via `@PostAuthorize`.

**Answer:** Too late: side effects may already be committed before denial. Check permissions and approvals before writes, enforce DB predicates/transactions and pre-authorization, rather than looking solely at the final 403.

### 24.18. Exercise 18 — Service Invoked by a Message Consumer

The REST route is guarded by Spring filters, yet a Kafka consumer invokes the same service method using an unverified actor field from the message, bypassing the HTTP chain.

**Answer:** HTTP filters do not run for message consumers. Domain/use-case security must authenticate message/actor context and enforce permissions, tenant, and object checks before side effects. Never assume `@PreAuthorize` proxies or HTTP routes cover all entry points without testing each path.

## 25. Checklist for "Blocking Requests Before the Controller"

### 25.1. Token Trust and Authentication

- [ ] Distinct resource identifier/audience defined per API (e.g., `orders-api` vs. `payments-api`).
- [ ] Trusted issuer/JWKS or RFC 7662 introspection endpoint comes from server config, never raw token URLs/headers.
- [ ] Signed access JWTs verify signatures with approved algorithms/keys; `alg=none` rejected.
- [ ] `iss`, `aud`, `exp`, `nbf`, and timing policies enforced; clock skew tightly bounded.
- [ ] Token type/profile (`at+jwt` per RFC 9068 where applicable) checked to prevent ID token/client assertion/DPoP proof substitution.
- [ ] Refresh tokens and authorization codes rejected as Bearer access tokens at the RS.
- [ ] Opaque token introspection runs over TLS with authenticated/authorized RS callers and minimum metadata contract.
- [ ] HTTP 200 introspection `active=false` rejected.
- [ ] Opaque metadata missing mandatory issuer/audience/expiry/purpose fails closed per contract.
- [ ] Token purpose and client principal type (service vs. user) distinguished in route authorization.
- [ ] Bearer extraction refuses arbitrary query/body/cookie tokens when disallowed by policy; ambiguous credentials rejected.
- [ ] `Authentication` never constructed from untrusted `X-User-Id`/`X-Tenant-Id` or unverified Base64URL payloads.
- [ ] AS signing/verification key management, JWKS rotation, and emergency compromise policies designed.

### 25.2. SecurityFilterChain and Route Permissions

- [ ] Spring Security `oauth2ResourceServer().jwt()` or `opaqueToken()` enabled for protected API chains.
- [ ] `securityMatcher` covers intended paths; `requestMatchers` covers intended methods/routes.
- [ ] Multiple chains ordered cleanly with no broad `permitAll` shadowing API chains.
- [ ] Deny-by-default fallback chain covers uncategorized URLs.
- [ ] Public routes explicitly allowlisted; actuator/admin/Swagger have separate environment/network/security policies.
- [ ] Authenticated routes require specific scopes/roles rather than `authenticated()` alone when operations demand privileges.
- [ ] Scope/authority mapping operates on **verified token metadata** per issuer/profile and tenant policy.
- [ ] `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` tested per API semantics.
- [ ] Route normalization, encoded paths, and proxy rewrites verified against security–handler alignment.
- [ ] Error/forward/async dispatches and `SecurityContext` propagation verified per framework config.
- [ ] Missing/invalid tokens or missing required route scopes never reach protected controllers.
- [ ] 401 Bearer challenges, 403 insufficient scope, and dependency errors follow proper semantics without leaking credentials.

### 25.3. Object Authorization and Side Effects

- [ ] Token scope/audience never replaces object-level ACLs or tenant membership checks.
- [ ] Principal user/service/actor type normalized from verified data, never inferred from raw headers.
- [ ] Tenant ID and subject/owner constraints enforced at business service/DB before touching sensitive data.
- [ ] Writes/refunds/transfers check ownership, state, approvals, and policies **before side effects**.
- [ ] Method security enabled if used, tested for proxy/self-invocation gaps and non-HTTP entry points.
- [ ] `@PostAuthorize` never used as the sole guard on side-effecting operations.
- [ ] Delegated access / token exchange checks distinct audience/actor/grant boundaries.
- [ ] Valid tokens from another tenant denied without returning protected data.
- [ ] Database/RLS/transactions and caches enforce consistency for permission changes when required.

### 25.4. Browser, Proxy, and Replay Defenses

- [ ] For Bearer-header-only RSs, stateless/CSRF policy evaluated explicitly without disabling CSRF on cookie endpoints.
- [ ] CORS preflight handled properly without treating allowed origins as authentication.
- [ ] Cookie/BFF session routes enforce CSRF, `SameSite`/`HttpOnly`/`Secure`, and session-fixation defenses.
- [ ] Reverse proxies strip/overwrite untrusted forwarded headers; identity/tenant/cert propagation authenticated.
- [ ] Token storage, network TLS, and access-log redaction verified; raw Authorization/refresh tokens never logged.
- [ ] DPoP proofs/cert bindings verified per profile for sender-constrained access tokens.
- [ ] Negative tests cover DPoP `ath`/`htu`/`htm`/`jti`/nonce/freshness and mTLS certificate checks.
- [ ] Rate limiting, input size bounds, and DoS controls protect against random Bearer / unknown `kid` floods.
- [ ] CORS/CSRF/DPoP/mTLS never treated as substitutes for issuer/audience/scope/object policies.

### 25.5. Reliability, Telemetry, and Testing

- [ ] JWKS/public-key caches use trusted sources, bounded refresh, and key-rotation rollout tests.
- [ ] AS introspection timeouts/5xx fail closed; bounded prior-verified cache policy defined explicitly.
- [ ] Positive introspection cache never exceeds `exp`; revocation-to-deny SLA measured end-to-end.
- [ ] Token-store failovers/replicas/DR never resurrect revoked tokens outside policy.
- [ ] Logs/metrics contain reason codes and correlation refs, never raw tokens, user PII, or high-cardinality token IDs.
- [ ] Metrics track JWT invalid signatures, wrong issuer/audience, opaque inactive, scope 403s, object denials, sender proofs, and dependency errors.
- [ ] Integration tests validate real JWTs through `JwtDecoder`, not MockMvc `jwt()` synthetic principals alone.
- [ ] Negative tests cover wrong signature/alg/issuer/audience/expiry/purpose and opaque `active=false`.
- [ ] Chain coverage tests verify `/api/**`, `/v2/**`, `/internal/**`, actuator/admin, and fallback deny.
- [ ] Tests cover scopes/HTTP methods, tenant/object BOLA, CSRF/CORS, proxy forwarded headers, and DPoP/mTLS.
- [ ] Pre-controller 401/403 tests assert **controller entry counter=0**, service write calls=0, and DB mutations=0.
- [ ] Valid-token wrong-object tests prove service policy denies with zero data or side-effect leaks.
- [ ] Incident runbooks distinguish filter-chain bypasses, AS/JWKS outages, token theft, grant revocations, and signing-key compromises.
- [ ] `permitAll`/fail-open workarounds strictly disallowed during temporary issuer/introspection outages.

**Key takeaway:** **A Resource Server must authenticate access tokens and enforce route permissions before the controller runs** via a verifiable pipeline, typically a Spring Security `SecurityFilterChain`. **JWTs require issuer, audience, signature, expiry, token purpose, and scope validation**; **opaque tokens require authenticated introspection returning `active=true` with trusted metadata**. **401** generally means missing/invalid credentials, while **403** means an authenticated principal lacks permission. Never confuse "the controller did not run" with "all data is safe": **tenant/object ownership, business policies, and pre-side-effect authorization** still live in services and databases. Design deny-by-default, test all paths/methods/chains, mitigate replay per threat model, protect logs, and **fail closed whenever verification fails**.

## 26. Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS, RS, client roles, access/refresh tokens, grants, and scope semantics.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `Authorization` header, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** audience, token handling, code/refresh hardening, and replay prevention.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state, authorized RS callers, minimum response metadata, and opaque token support.
- **RFC 7009 — OAuth 2.0 Token Revocation:** access/refresh token revocation and state propagation.
- **RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens:** access JWT `typ`/claims and resource-server validation.
- **RFC 7519 — JSON Web Token (JWT):** issuer, audience, expiration, not-before, and token claims.
- **RFC 7515 — JSON Web Signature (JWS):** signature structure/protected headers and verification.
- **RFC 7517 — JSON Web Key (JWK):** trusted JWKS, key parameters, and `kid`.
- **RFC 7518 — JSON Web Algorithms (JWA):** JWS `RS256`/`PS256`/`ES256` algorithms and key usage.
- **RFC 7516 — JSON Web Encryption (JWE):** encrypted tokens; decryption does not replace issuer/authorization checks.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm confusion, key/issuer trust, cross-JWT substitution, and validation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience requests and token issuance constraints.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated identities and audience-specific downstream tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS sender binding and certificate confirmation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proofs, `ath`, `htu`/`htm`, holder keys, and replay.
- **OpenID Connect Core 1.0:** ID token purpose/validation vs. OAuth access-token purpose.
- **OWASP API Security Top 10 — Broken Object Level Authorization (BOLA):** object/tenant checks after authentication.
- **OWASP REST Security Cheat Sheet:** API authentication, authorization, secure errors, and input handling.
- **OWASP JSON Web Token Cheat Sheet:** JWT verification, claims, storage, and revocation.
- **OWASP OAuth 2.0 Cheat Sheet:** token protection and Resource Server validation.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** cookie/session CSRF defenses and anti-forgery patterns.
- **OWASP Logging Cheat Sheet:** credential redaction and security-event handling.
- **Spring Security Reference — Architecture:** `FilterChainProxy`, `SecurityFilterChain`, filter ordering, and authorization.
- **Spring Security Reference — OAuth2 Resource Server JWT:** `BearerTokenAuthenticationFilter`, `JwtDecoder`, and issuer/JWKS/claim validators.
- **Spring Security Reference — OAuth2 Resource Server Opaque Tokens:** `OpaqueTokenIntrospector` and RFC 7662 introspection.
- **Spring Security Reference — Authorize HTTP Requests:** `authorizeHttpRequests`, `securityMatcher`, `requestMatchers`, and `AuthorizationFilter`.
- **Spring Security Reference — Method Security:** `@EnableMethodSecurity`, `@PreAuthorize`/`@PostAuthorize`, and proxy limitations.
- **Spring Security Reference — CORS and CSRF:** browser preflight, cookies, and security filters.
- **Spring Security Reference — Testing:** `spring-security-test`, MockMvc, and `SecurityMockMvcRequestPostProcessors.jwt()`.
- **Spring Boot Reference — Security and OAuth2 Resource Server:** auto-configuration and managed security properties.
