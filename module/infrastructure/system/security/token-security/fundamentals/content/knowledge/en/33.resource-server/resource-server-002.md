# BearerTokenAuthenticationFilter in Spring Security Resource Server

## 1. What Problem Does BearerTokenAuthenticationFilter Solve?

In OAuth 2.0/OIDC, the **authorization server (AS)** issues tokens, the **client** presents an **access token** to an API, and the **resource server (RS)** verifies the token before granting access. For Java applications using **Spring Security Servlet**, **`BearerTokenAuthenticationFilter`** is the bridge between an HTTP request carrying a bearer token and Spring Security's authentication system.

A typical request:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer eyJhbGciOiJSUzI1NiIs...
~~~

A **bearer token** means that any party holding the token value can use it within its validity period and granted permissions. The filter extracts the credential from the request, delegates authentication to **`AuthenticationManager`**, and places the result into **`SecurityContext`**. Downstream authorization components decide whether the authenticated principal may access the specific endpoint or data object.

Key points to keep in mind from the start:

- **The filter does not issue tokens**, handle username/password logins, or execute refresh token grants.
- **The filter does not decode or verify JWT signatures itself**; that belongs to the provider and decoder.
- **The filter does not make business authorization decisions**; authorization rules and services handle those.
- **JWT and opaque tokens** are two different access-token formats/verification mechanisms, yet both can enter the bearer pipeline.
- **Refresh tokens** should only be sent to the AS token endpoint; an **OIDC ID token** is not automatically an API access token.
- **A stolen bearer token can be replayed** if it has not expired and has no additional sender binding.

This lesson belongs to the **Resource server** chapter in the module covering trust models, JWT/opaque/access/refresh tokens, claims, scope, audience, storage, revocation, and preventing token theft/replay. The scope of the classes discussed here is **Spring Security Servlet**, not the reactive WebFlux pipeline.

## 2. Position in the SecurityFilterChain

Spring Security uses **`FilterChainProxy`** to select a **`SecurityFilterChain`** for an incoming HTTP request. When **`oauth2ResourceServer`** is configured, Spring Security inserts bearer-token authentication into the appropriate chain. Other filters still handle `SecurityContext`, CORS, CSRF, exceptions, and authorization as configured.

~~~mermaid
flowchart TD
    A[HTTP request arrives at API] --> B[FilterChainProxy]
    B --> C[Matching SecurityFilterChain]
    C --> D[BearerTokenAuthenticationFilter]
    D --> E{Bearer token present?}
    E -- No --> F[Continue with unauthenticated request]
    E -- Yes --> G[BearerTokenAuthenticationToken]
    G --> H[AuthenticationManager]
    H --> I{Provider authenticates successfully?}
    I -- No --> J[Failure handler / AuthenticationEntryPoint]
    I -- Yes --> K[Store Authentication in SecurityContext]
    F --> L[AuthorizationFilter / Method Security]
    K --> L
    L --> M{Authorized to access?}
    M -- No --> N[401 or 403 depending on case]
    M -- Yes --> O[Controller and business service]
~~~

The diagram illustrates the core logical order rather than an exhaustive list of every filter position across all versions.

| Component | Responsibility |
|---|---|
| **BearerTokenAuthenticationFilter** | Extracts token, requests authentication, publishes Authentication |
| **BearerTokenResolver** | Extracts the bearer token from the HTTP request |
| **BearerTokenAuthenticationToken** | Wraps the raw token into an authentication request |
| **AuthenticationManager** | Coordinates authentication, usually via providers |
| **JwtAuthenticationProvider** | Authenticates JWT access tokens via JwtDecoder |
| **OpaqueTokenAuthenticationProvider** | Authenticates opaque tokens via OpaqueTokenIntrospector |
| **SecurityContextHolder** | Supplies Authentication for the remainder of the request |
| **AuthorizationFilter / @PreAuthorize** | Checks endpoint and method access permissions |
| **AuthenticationEntryPoint / AccessDeniedHandler** | Converts authentication/authorization errors into HTTP responses |

**Authentication** answers "is this credential valid and whom does it represent?", while **authorization** answers "what is that user/application permitted to do?".

## 3. Detailed Processing Flow of BearerTokenAuthenticationFilter

### 3.1. Extracting the Bearer Token from the Request

The filter invokes a **`BearerTokenResolver`**. The standard RFC 6750 format is:

~~~http
Authorization: Bearer <ACCESS_TOKEN>
~~~

If **no token is found**, the filter normally passes the request along. That makes sense because a public endpoint may not require login. If the endpoint requires authentication, the downstream authorization layer will reject the request.

If the header contains a **malformed** bearer token, conflicting credential presentations, or violates resolver rules, the system may throw **`OAuth2AuthenticationException`**. This differs from simply having no token present.

### 3.2. Creating and Sending the Authentication Request

After obtaining the raw token, the filter creates:

~~~text
BearerTokenAuthenticationToken(rawAccessToken)
              |
              v
AuthenticationManager.authenticate(authenticationRequest)
~~~

Initially this is an **unauthenticated `Authentication`**. The filter does not inspect claims and set a principal on its own. It lets the configured provider decide whether the bearer credential is valid.

In systems with multiple issuers or tenants, **`AuthenticationManagerResolver<HttpServletRequest>`** can be used to select the manager. Ensure selection is restricted strictly to trusted issuers/providers; never fetch keys for an arbitrary issuer read from an unverified token string.

### 3.3. Provider Validates the Token

For JWTs, processing flows through **`JwtAuthenticationProvider`** and **`JwtDecoder`**; for opaque tokens, through **`OpaqueTokenAuthenticationProvider`** and **`OpaqueTokenIntrospector`**. The provider returns an authenticated `Authentication` with principal and authorities, or throws an exception.

### 3.4. Establishing the SecurityContext

On success, the filter creates a `SecurityContext`, sets the `Authentication`, and updates **`SecurityContextHolderStrategy`** for the request. Downstream layers can then access the identity, claims, and authorities.

For **stateless** APIs, having `Authentication` in `SecurityContext` **does not mean** Spring Security creates a long-lived HTTP session. The next request must still send its own token. Depending on version and configuration, the filter may coordinate with **`SecurityContextRepository`** to retain context within request scope; distinguish this from long-lived session storage.

When authentication fails, the error-handling mechanism clears the context and returns an appropriate response, preventing controllers from consuming an invalid `Authentication`.

### 3.5. Checking Authorization

Suppose an authenticated JWT contains:

~~~json
{
  "iss": "https://identity.example.test/realms/demo",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1795403600
}
~~~

Spring Security typically converts the scope into authority **`SCOPE_orders:read`**. Rules allow `GET` with this authority, while a `POST` requiring **`SCOPE_orders:write`** will receive **403 Forbidden**.

More importantly, **`orders:read`** does not automatically allow reading every order: the service must still verify whether `user-123` is allowed to read order `42`.

## 4. JWT Access Tokens and JwtAuthenticationProvider

A **JWT access token** carries claims inside the token, usually signed with JWS. The filter still only extracts the bearer value; the provider verifies the token.

~~~text
HTTP Authorization: Bearer JWT
           |
           v
BearerTokenAuthenticationFilter
           |
           v
JwtAuthenticationProvider
           |
           v
JwtDecoder (e.g., NimbusJwtDecoder)
  - verify signature using trusted issuer keys
  - allowed signing algorithms
  - exp, nbf, and time checks
  - issuer, audience, token profile per policy
           |
           v
JwtAuthenticationToken
           |
           v
SecurityContext
~~~

### 4.1. Critical Validators

| Check | Question to answer | Consequence if skipped |
|---|---|---|
| **Signature** | Does the signature match a trusted issuer's key? | Forged JWTs may be accepted |
| **Algorithm/key** | Are the algorithm and key type explicitly allowed? | Algorithm/key confusion or untrusted keys accepted |
| **iss** | Is this the allowed issuer for the API? | Issuer confusion; tokens from unknown IdPs trusted |
| **aud** | Was the token issued for the current resource server? | Tokens meant for other APIs are accepted |
| **exp / nbf** | Is the token currently within its valid time window? | Expired or not-yet-valid tokens accepted |
| **token type** | Is this an appropriate access token? | ID tokens or refresh tokens misused as access tokens |
| **scope/authorities** | Are permissions sufficient for the action? | Overly broad privilege granted |
| **tenant/resource ownership** | Is the principal authorized for that specific data? | Cross-tenant or cross-user data access |
| **revocation/binding if applicable** | Has the token been revoked or sender-constrained? | Leaked tokens can continue to be used |

In particular, **do not assume audience will always be checked correctly just because `issuer-uri` is configured**. The API must define its target audience and ensure an enforcing validator is active.

### 4.2. Selecting the Right Signing Key

The JWT header may contain **`kid`**. That value is only a hint to look up a key within a **JWKS belonging to a trusted issuer**, not a global key identifier.

~~~text
Right:
  trustedIssuer -> trustedJwksUri -> select key by kid -> verify

Wrong:
  read unverified jku/x5u/iss -> fetch arbitrary key -> verify
~~~

Do not let a token choose its own verification endpoint. With multiple issuers, caches should be keyed by issuer and its key set rather than `kid` alone.

### 4.3. JWT Revocation

A resource server can verify JWT signatures independently without calling the AS on every request. That is efficient, but it means **an already-issued token may remain accepted until `exp`** after logout or AS-side revocation unless a denylist, introspection, or additional stateful mechanism is used. Short-lived access tokens and tight audience/scope restrictions help limit the impact.

## 5. Opaque Tokens and OpaqueTokenAuthenticationProvider

An **opaque access token** is a string that does not contain claims an RS can decode in a standard self-contained format. The resource server typically validates it by calling **OAuth 2.0 Token Introspection (RFC 7662)** on a trusted AS endpoint.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic <SERVICE_AUTHENTICATION>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

Illustrative response:

~~~json
{
  "active": true,
  "sub": "user-123",
  "client_id": "web-portal",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1795403600
}
~~~

This is an example only; **not every AS returns all of `aud`, `iss`, `sub`, and `exp`** in an introspection response. The resource server must verify the trusted AS, scopes, and appropriate resource/tenant constraints according to the actual protocol and metadata contract.

~~~text
BearerTokenAuthenticationToken
         |
         v
OpaqueTokenAuthenticationProvider
         |
         v
OpaqueTokenIntrospector
   - call trusted AS endpoint
   - validate response and active flag
   - extract metadata/authorities
         |
         v
BearerTokenAuthentication
         |
         v
SecurityContext
~~~

**`active=false`** means the token is rejected. **`active=true`** is a necessary condition, not a substitute for checking **audience/resource, scope, client/issuer/tenant** per policy. When the introspection endpoint fails, the resource server must not default to letting requests pass.

| Property | JWT access token | Opaque access token |
|---|---|---|
| Typical verification | JwtDecoder and JWKS | OpaqueTokenIntrospector |
| Claims | Embedded in the JWT | Provided by introspection or a trusted source |
| Call AS on every request | Not required if verified locally | Usually yes, unless caching/another strategy is used |
| Near-immediate revocation | Requires extra stateful mechanism | Can reflect via introspection; depends on caching |
| Default Authentication | JwtAuthenticationToken | BearerTokenAuthentication |
| Common pitfalls | Wrong `iss`/`aud`, keys, algorithms, token type | Wrong endpoint, trusting `active=true` while skipping resource/scope checks |

If caching introspection responses, choose a TTL aligned with revocation requirements. Caching **`active=true`** too long allows a token revoked by the AS to remain accepted by the RS until the cache entry expires.

## 6. BearerTokenResolver and Where Credentials Are Extracted

**`DefaultBearerTokenResolver`** prefers the standard **`Authorization` header**. Accepting bearer tokens via **URI query parameters** or **form bodies** is typically disabled by default because it increases credential leakage risks.

~~~http
# Recommended
Authorization: Bearer <ACCESS_TOKEN>

# Discouraged for passing access tokens in normal APIs
GET /api/orders?access_token=<ACCESS_TOKEN>
~~~

Tokens in URLs can leak through browser history, reverse proxies, CDNs, web server logs, analytics, or copied links. Never write a custom resolver that accepts tokens from anywhere the client suggests.

You can express this policy explicitly in configuration:

~~~java
@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);
    return resolver;
}
~~~

To use a custom resolver, attach it to the configuration:

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .bearerTokenResolver(bearerTokenResolver())
    .jwt(Customizer.withDefaults())
)
~~~

The `false` settings are typically the defaults; the example makes the intent explicit. A custom resolver must avoid requests with **conflicting multiple tokens**, spoofed headers, or accidentally reading tokens from cookies.

### 6.1. Why Do Cookies Change the Security Model?

`BearerTokenAuthenticationFilter` by default **does not treat cookies as `Authorization: Bearer`**. If an application configures itself to read tokens from cookies, the browser can send cookies automatically according to cookie rules. Then **CSRF** becomes a concern to evaluate, alongside XSS, `SameSite`, origin checks, and session fixation.

Never conclude "the token is bearer, so CSRF can always be turned off." An API accepting an explicit `Authorization` header sent deliberately by a client differs from an application receiving credentials automatically attached by a browser.

### 6.2. Gateways and Reverse Proxies

Verify that the gateway actually forwards the `Authorization` header to the right service. Never log the header in WAFs, APMs, CDNs, proxies, or the application. If a gateway validates the token and forwards the principal via internal headers, the backend may trust that information only over a **trusted channel with service-to-service authentication**. External clients on the internet must never be able to set `X-User-Id` and be treated as authenticated.

## 7. Configuring a Spring Security JWT Resource Server

The following example uses **Spring Boot 3 / Spring Security 6 style** for **Servlet**. A real application needs compatible dependencies, such as the OAuth2 Resource Server starter and JWT processing module.

~~~java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .securityMatcher("/api/**")
            // Appropriate ONLY for pure Bearer-header APIs that do NOT use
            // auto-sent cookies/sessions for authentication.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

**Notes on protection scope:**

1. **`securityMatcher("/api/**")`** applies this chain only to `/api/**`. Ensure other endpoints have their own chain or policy so sensitive resources are never left unprotected.
2. **`csrf.disable()`** is illustrative only for stateless pure-bearer APIs using the `Authorization` header. If the application uses session cookies or browser-managed auto-sent credentials, design appropriate CSRF protection.
3. **`SessionCreationPolicy.STATELESS`** prevents Spring Security from using HTTP sessions to store `Authentication` across requests. It does **not** make bearer tokens unreplayable.
4. The filter handles token processing, while **`authorizeHttpRequests`** enforces permissions. Configuring JWT without authorization rules may leave the API without the intended access policy.

### 7.1. Specifying a Trusted Issuer

A common configuration approach:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
~~~

The framework can use this issuer's metadata/JWKS to construct an appropriate decoder and verify the issuer. This is an illustrative URL, not a live endpoint. Define the list of trusted issuers per deployment environment; never infer the issuer from caller-supplied query parameters or headers.

### 7.2. Explicit Audience Validation

If explicit control over issuer, audience, and key source is required, declare a **`JwtDecoder`** bean directly. The snippet below uses a preconfigured trusted JWKS URI:

~~~java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtDecoderConfig {

    private static final String ISSUER =
        "https://identity.example.test/realms/demo";
    private static final String JWKS_URI =
        "https://identity.example.test/realms/demo/certs";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS_URI).build();

        OAuth2TokenValidator<Jwt> issuerAndTimes =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Unexpected audience", null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTimes, audienceValidator
            )
        );

        return decoder;
    }
}
~~~

This example illustrates a **standalone audience validator**; add token type, client binding, tenant, or other claim checks per policy. Verify algorithm policies, key rotation, and real environment configurations. Never copy example URLs into production.

### 7.3. Mapping Scopes to Authorities

Under typical JWT configurations, Spring Security can read **`scope`** (a space-separated string of scopes) or **`scp`** and generate authorities prefixed with **`SCOPE_`**:

~~~text
scope = "orders:read orders:write"
        |
        v
SCOPE_orders:read
SCOPE_orders:write
~~~

The route example uses **`hasAuthority("SCOPE_orders:read")`**. **`hasRole("orders:read")`** is not equivalent because `ROLE_` prefix rules differ. If the AS stores permissions in custom claims, use **`JwtAuthenticationConverter`/`JwtGrantedAuthoritiesConverter`** or a dedicated custom converter that tightly controls the claim source and authority format.

**Business authorization** must still check specific resources: a scope allowing listing orders does not prove the user owns every order.

## 8. Configuring Opaque Tokens via Introspection

If the AS issues opaque tokens, the resource server uses:

~~~java
@Bean
SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Illustrative introspection configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://identity.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: <SECRET_FROM_SECURE_CONFIGURATION>
~~~

**Never commit real client secrets to source code.** Load them from a secret manager or secure deployment configuration, and protect TLS and introspection client permissions. If the AS is unavailable, never treat a token as active merely to keep the API running.

If the introspection response lacks `aud`/`issuer`, establish a reliable resource-binding mechanism from the AS and endpoint context. Never accept a token marked `active=true` by the wrong AS.

## 9. Reading Authentication in Controllers and Method Security

In a JWT resource server, `Authentication` is typically a **`JwtAuthenticationToken`**. You can inject it as a controller parameter:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/api/me")
    String whoAmI(Authentication authentication) {
        JwtAuthenticationToken jwt =
            (JwtAuthenticationToken) authentication;

        return jwt.getToken().getIssuer() + " / "
            + jwt.getToken().getSubject();
    }
}
~~~

**This example is specific to JWT configuration.** With opaque tokens, `Authentication` is typically **`BearerTokenAuthentication`** with an **`OAuth2AuthenticatedPrincipal`**; do not cast it to `JwtAuthenticationToken`. In real applications, convert verified claims into an explicit domain principal.

You can also use method authorization:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto findOrder(String orderId, Authentication principal) {
    // Also verify actual permission on orderId inside the service.
    return orderService.findOrderAllowedFor(orderId, principal);
}
~~~

Using **`@PreAuthorize`** requires enabling method security, such as **`@EnableMethodSecurity`** in modern Spring Security configuration. Scope alone is not enough to replace business authorization for `orderId`.

In multi-issuer systems, **`sub`** must be interpreted within the scope of its issuer: **`(iss, sub)`** is a safer identifier when mapping external identities than relying on `sub` or email alone.

## 10. HTTP 401, 403, and WWW-Authenticate

Per RFC 6750, Bearer Authentication defines error codes matched to the failure context.

| Situation | Typical outcome | Reason |
|---|---|---|
| Protected endpoint, no token | **401 Unauthorized** | Not authenticated |
| Expired/bad-signature JWT or inactive opaque token | **401**, typically **`invalid_token`** | Invalid credential |
| Malformed/conflicting Bearer request | May be **400 `invalid_request`** | Malformed authentication request |
| Authenticated, insufficient scope | **403**, optionally **`insufficient_scope`** | Insufficient permission |
| Resource belongs to another user/tenant | **403** or resource-hiding response per policy | Business authorization denial |
| Public endpoint, no token | May be **200** | Authentication not required |

Examples:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store
~~~

Spring Security provides **`BearerTokenAuthenticationEntryPoint`** and **`BearerTokenAccessDeniedHandler`** to handle the corresponding failure paths. Exact headers depend on error code, realm, configuration, and version; avoid brittle tests asserting exact message strings. Never return raw access tokens, keys, sensitive JWT contents, or infrastructure details to callers.

**Distinction:** an authenticated token that lacks a scope is not a forged token. Conversely, an invalid token must never be assigned a principal just to return 403.

## 11. Replay, Refresh Tokens, and Sender-Constrained Tokens

`BearerTokenAuthenticationFilter` handles **bearer** tokens. If an attacker obtains a copy of a valid access token, they can replay **`Authorization: Bearer`**. The filter sees the exact same credential and cannot infer on its own whether the sender is the legitimate owner.

Mitigations:

1. Enforce **HTTPS** everywhere tokens are used; never put them in URLs or logs.
2. Restrict **scope, audience, and lifetime**.
3. Use **denylists/introspection/revocation** when rapid invalidation is needed.
4. Protect token storage in browsers, mobile apps, and backends; mitigate XSS and analytics leakage.
5. For public client refresh tokens, apply **rotation or sender-constraining** per the OAuth 2.0 Security BCP (RFC 9700).
6. Monitor contextual anomalies; IP/user-agent alone are signals, not proof of theft.
7. When required, adopt **sender-constrained access tokens** via DPoP or mTLS.

### 11.1. Is DPoP a Bearer Token?

**No.** DPoP-bound tokens require proof of key possession, typically using:

~~~http
Authorization: DPoP <ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF>
~~~

The resource server must validate the proof (signature, `htm`/`htu`, `iat`, `ath`, and `nonce`/`jti` where applicable), match **`cnf.jkt`** in the token against the proof signing key, and prevent proof replay. **The default `BearerTokenAuthenticationFilter` handling bearer headers does not perform these steps automatically.** Never downgrade a DPoP-bound access token to a plain bearer token just because its JWT signature is valid.

With **mTLS certificate-bound tokens**, the RS must verify that the client certificate on the TLS connection matches the **`cnf.x5t#S256`** binding in the token/metadata. If a gateway terminates TLS, certificate evidence must be passed over a protected internal channel; never trust headers set by external callers.

### 11.2. Why Are Refresh Tokens Not Sent to Resource Servers?

**Refresh tokens** are meant for the AS token endpoint to obtain new access tokens, with dedicated policies for client binding, rotation, expiration, and revocation. If an API accepts refresh tokens as access tokens, privilege boundaries break down and long-lived credentials get exposed in unnecessary places. The RS must validate token type and audience properly to prevent **token substitution**.

### 11.3. Logout and Self-Contained JWTs

Logging out or clearing `SecurityContext` does not automatically revoke a JWT access token held by a client. If the RS checks only signature and `exp`, the JWT can continue to be accepted until expiration. Design short TTLs, revoke tokens where supported, or query state when business requirements demand immediate invalidation.

## 12. Multiple Issuers/Tenants with AuthenticationManagerResolver

A resource server may serve multiple organizations or multiple AS instances:

~~~text
Trusted issuers:
  https://login.corp.example.test    -> JWKS_CORP
  https://partner-id.example.test    -> JWKS_PARTNER

Token iss=CORP    -> verify with CORP keys/validators
Token iss=PARTNER -> verify with PARTNER keys/validators
Other issuers     -> reject
~~~

Principles:

- **The trusted issuer set must be preconfigured/approved**; never add issuers based on an unverified token.
- If reading an unverified `iss` to select a manager/decoder, select strictly from a **closed allowlist**, then verify the signature and match the verified `iss`.
- Cache JWKS/keys per issuer; **`kid` is not globally unique**.
- Each API/tenant needs its own issuer/audience allowlist per policy.
- For opaque tokens, select the trusted introspection endpoint from configuration rather than an arbitrary URL from the token.
- Subjects must be scoped to their issuer and tenant. Valid authentication does not automatically grant access to another tenant's data.

Spring Security provides **`AuthenticationManagerResolver<HttpServletRequest>`** to route authentication managers; newer Spring Security versions include utilities supporting multiple JWT issuers. Always consult the documentation for your exact version and avoid routing all tokens to an overly permissive manager.

## 13. Operational Troubleshooting Table

| Symptom | Possible cause | What to check |
|---|---|---|
| Every request returns 401 | Proxy stripped header, wrong chain, wrong issuer/JWKS | Filter chain, `Authorization` forwarding, decoder config |
| Correctly signed JWT returns 401 | Wrong `iss`/`aud`, expired, `nbf`, or wrong token type | Validators and claims from verified token |
| Only some instances return 401 | Differing issuer/JWKS cache or clock skew | Sync configs, clocks, and caches |
| Authenticated, yet returns 403 | Missing authority, `hasRole`/`hasAuthority` mismatch | Scope mapping and authorization policy |
| Web POST to API returns 403 | CSRF filter or method authorization | Credential in cookie vs. header, CSRF rules |
| Opaque token randomly becomes invalid | Introspection failure, inactive token, timeout, or cache | AS logs (without tokens), network, TTL |
| Browser reports CORS error | Preflight `OPTIONS` or missing `Access-Control` headers | CORS filter and gateway; do not relax business permissions |
| Staging token works in production | Overly broad issuer/audience allowlist | Environment isolation |
| API accepts ID token as access token | Missing audience or token-type validation | Token profile and issuer policy |
| User can view another user's order | Missing business authorization | Resource owner, tenant, and permission constraints |

### 13.1. Never Log Raw Bearer Tokens

Log events such as **`bearer_token_missing`**, **`token_invalid`**, **`issuer_mismatch`**, **`audience_mismatch`**, **`scope_denied`**, and **`introspection_unavailable`**. Useful fields include request ID, verified issuer, API, failure category, and a safe token fingerprint if needed for investigation. Avoid logging the **`Authorization` header**, raw tokens, client secrets, private keys, or full sensitive JWT claims.

### 13.2. Stateless Does Not Replace Session Security Elsewhere in the App

A system can have both stateless bearer APIs and cookie-authenticated web pages. Separate their `SecurityFilterChain` beans and policies. Enabling **`STATELESS`** for the API does not protect web session cookies from CSRF or session fixation. Protect each endpoint according to the actual credentials it accepts.

## 14. Testing BearerTokenAuthenticationFilter

### 14.1. Test Matrix

| Case | Expected |
|---|---|
| `GET /api/orders/42`, valid JWT, `orders:read`, right owner | Request allowed |
| No token, protected endpoint | 401 via entry point |
| No token, public endpoint | May be allowed |
| JWT with invalid signature | 401 |
| JWT with wrong issuer | 401 |
| JWT missing `orders-api` audience | 401 when validator is configured |
| Expired JWT or future `nbf` | 401 |
| OIDC ID token sent mistakenly as access token | Rejected by token profile/audience |
| Valid JWT with only `orders:read`, `POST` requiring `orders:write` | 403 |
| Valid scope, but resource not owned by principal | Business authorization denies |
| Opaque token with `active=false` | 401 |
| Opaque `active=true` but insufficient scope | 403 |
| Introspection timeout or untrusted AS | Access not granted |
| Token passed in query string when resolver disallows it | Not accepted as credential |
| Malformed token header | Error handled per RFC 6750 |
| Revoked token | Rejected per denylist/introspection/TTL policy |
| Two issuers sharing the same `kid` with different keys | Key selected per issuer |
| Next request omits token | Does not inherit previous request's `Authentication` |
| Preflight `OPTIONS` | Appropriate CORS; no unintended business access |
| DPoP-bound JWT sent as Bearer without proof | Not treated as valid sender-constrained authentication |

### 14.2. MockMvc for Testing Authorization

With **`spring-security-test`**, you can simulate a JWT principal to test scopes:

~~~java
mockMvc.perform(get("/api/orders/42")
        .with(jwt().jwt(token -> token.claim("scope", "orders:read"))))
    .andExpect(status().isOk());
~~~

This snippet requires the appropriate static imports, controller, and test data. **Critical point:** Spring Security Test's **`jwt()`** injects a synthetic `Authentication` into the test context and **does not run real `JwtDecoder` signature/issuer/audience verification**. Therefore, this test proves only the expected authorization and mapping behavior.

Add integration tests that send **`Authorization: Bearer <SIGNED_JWT>`** through the real filter chain using a test JWKS server and tokens with bad signatures, wrong `iss`/`aud`, expiration, `nbf`, and wrong token types. For opaque tokens, use a test introspection server to verify `active`, scope, audience, and network error handling.

Concurrency or multi-request tests should also verify that a request without a token never "inherits" the `Authentication` of an earlier request.

## 15. Common Misconceptions

**"BearerTokenAuthenticationFilter checks the JWT signature."** False. The filter passes the bearer token to `AuthenticationManager`; `JwtAuthenticationProvider`/`JwtDecoder` handles JWT verification.

**"If a token has a valid signature, the API must accept it."** False. You must also check issuer, audience, token type, timestamps, scopes, and resource-level permissions.

**"Sending no token always causes the filter to return 401."** No. The filter may let the request continue; public endpoints remain accessible, while protected endpoints are rejected by the authorization layer / entry point.

**"A JWT with scope `orders:read` can read every order."** False. Services must verify ownership or object-level policies.

**"Opaque token `active=true` is enough."** Not by default. You still need the right AS, resource, scope, tenant, and lifetime per metadata and policy.

**"With bearer headers, CSRF never matters."** False. If credentials are sent automatically by browsers via cookies, CSRF still applies.

**"STATELESS means access tokens cannot be replayed."** False. Stateless describes how the server stores `Authentication`; a leaked bearer token can still be reused.

**"The filter automatically supports all DPoP/mTLS token types."** False. Sender-constrained tokens require dedicated key/proof/certificate validation.

**"Passing a MockMvc `jwt()` test proves the production decoder is secure."** False. You need real integration tests checking signatures, issuers, audiences, and error cases.

## 16. Self-Check Questions

1. What is `BearerTokenAuthenticationFilter` responsible for, and which parts does `JwtAuthenticationProvider` handle?
2. Why is a missing `Authorization` header not necessarily an error inside the filter itself?
3. How do JWT and opaque tokens differ in their providers and how claims are obtained?
4. How is `SecurityContextHolder` used by components downstream of the filter?
5. Why must audience be checked even when a JWT has a valid signature?
6. When `scope = orders:read`, which authority does Spring Security typically create?
7. Distinguish between **401 `invalid_token`** and **403 `insufficient_scope`**.
8. Why can't an OIDC ID token automatically be used as an API access token?
9. How can caching introspection affect opaque token revocation?
10. Why must JWKS never be loaded from an unverified `iss` claim or `jku` header?
11. In a multi-tenant system, why must `sub` be qualified by its issuer?
12. When storing tokens in cookies, which CSRF defenses must be considered?
13. When are sender-constrained tokens needed, and why is Bearer-only insufficient?
14. Why does mocking a JWT principal in MockMvc not prove `JwtDecoder` works properly?
15. If an API still accepts a token after logout, which mechanisms should you inspect?

**Key takeaway:** **`BearerTokenAuthenticationFilter`** is the entry point for bearer credential authentication in **Spring Security Servlet Resource Server**. It extracts the token, delegates to an authentication provider, places `Authentication` into `SecurityContext`, and hands control to the authorization layer. A system is secure only when it simultaneously protects **key/AS sources, issuer, audience, token type, expiration, scopes, business permissions, revocation mechanisms, and token theft/replay defenses**.

## References

- **Spring Security Reference — OAuth 2.0 Resource Server / Bearer Tokens:** bearer authentication flow, JWTs, and opaque tokens.
- **Spring Security API — BearerTokenAuthenticationFilter, DefaultBearerTokenResolver, JwtAuthenticationProvider, OpaqueTokenAuthenticationProvider:** component APIs and responsibilities.
- **Spring Security Reference — Authorize HTTP Requests, Session Management, Method Security:** authorization, `SecurityFilterChain`, and `SecurityContext` management.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `Authorization` header, `WWW-Authenticate`, and token error responses.
- **RFC 7519 — JSON Web Token (JWT):** JWT claims and JWT verification model.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata, and opaque token verification.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** JWT access tokens, issuer, audience, and token profile.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and replay mitigations.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** key binding and DPoP proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS-bound tokens.
