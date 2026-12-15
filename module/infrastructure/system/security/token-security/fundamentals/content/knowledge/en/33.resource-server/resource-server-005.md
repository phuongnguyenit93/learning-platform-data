# AuthenticationManagerResolver in Spring Security Resource Server

## 1. The Problem: One API, Multiple Ways to Validate Access Tokens

Suppose a system exposes APIs for customers, partners, and internal services:

- Customer A signs in via Authorization Server A and receives a **JWT access token**.
- Customer B signs in via Authorization Server B and also receives a JWT, but with its own issuer, signing keys, and permissions.
- A legacy partner uses **opaque access tokens**; the API must call an introspection endpoint to verify that the token is still active.

All three groups may call a single **OAuth 2.0 Resource Server**. If you configure only one `JwtDecoder` or one `OpaqueTokenIntrospector` for the entire application, the Resource Server may be unable to process every token according to its respective policy.

**`AuthenticationManagerResolver` solves selecting the right `AuthenticationManager` for each request.** It is a request-time authentication routing mechanism, not a token-issuing component, and it does not automatically grant access.

In the **`SECURITY_TOKEN_SECURITY_FUNDAMENTALS`** module, this mechanism connects directly to the trust model and token lifecycle: the Resource Server must identify the **trusted issuer**, use the **corresponding verification method**, check **claims/active status**, **audience**, and **scope**, and only then allow resource access. Choosing the wrong `AuthenticationManager` can lead to mistakenly accepting a token from an inappropriate system.

> **Lesson goals:** understand the role of `AuthenticationManagerResolver` in Spring Security and distinguish it from `AuthenticationManager` and `AuthenticationProvider`; configure multi-issuer JWTs and mixed JWT/opaque tokens; and learn how to mitigate issuer confusion, token substitution, SSRF, and authorization mistakes.

## 2. Role of AuthenticationManagerResolver

In Spring Security Servlet, the interface means:

```java
@FunctionalInterface
public interface AuthenticationManagerResolver<C> {
    AuthenticationManager resolve(C context);
}
```

For an OAuth 2.0 Resource Server handling HTTP requests, the typical parameterization is:

```java
AuthenticationManagerResolver<HttpServletRequest>
```

An `AuthenticationManager` receives an unauthenticated `Authentication` object—for example, `BearerTokenAuthenticationToken`—then performs authentication and returns the result or throws an authentication exception. `AuthenticationManagerResolver` takes the **request context** and picks **which manager will do that work**. It does not replace the token verification step.

| Component | Question it answers | Example |
| --- | --- | --- |
| `BearerTokenResolver` | Where in the HTTP request is the bearer token string extracted from? | Reads `Authorization: Bearer ...`. |
| `AuthenticationManagerResolver<HttpServletRequest>` | Which authenticator should this request use? | Issuer A → manager A; issuer B → manager B. |
| `AuthenticationManager` | Can this `Authentication` object be authenticated? | `ProviderManager` delegates to an appropriate provider. |
| `AuthenticationProvider` | By which specific mechanism is the token authenticated? | `JwtAuthenticationProvider` or `OpaqueTokenAuthenticationProvider`. |
| `JwtDecoder` | How is a JWT checked? | Verifies signature, algorithm, and claims using configured validators. |
| `OpaqueTokenIntrospector` | Is the opaque token still valid and what attributes does it have? | Calls the introspection endpoint and reads `active`, `scope`, and other attributes. |
| Authorization rules | Does the authenticated user/token have permission to call the endpoint? | `hasAuthority("SCOPE_orders.read")`. |

**Distinction to keep clear:** In Java, `AuthenticationManagerResolver.resolve(request)` decides **who authenticates**; `AuthenticationManager.authenticate(authentication)` performs **authentication**. Afterward, `authorizeHttpRequests` and/or method security decides **authorization**.

### Request Processing Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant R as AuthenticationManagerResolver
    participant M as AuthenticationManager
    participant V as JwtDecoder / Introspector
    participant A as Authorization

    C->>F: GET /api/orders + Authorization: Bearer TOKEN
    F->>F: BearerTokenResolver extracts token
    F->>R: resolve(HttpServletRequest)
    R-->>F: Appropriate manager
    F->>M: authenticate(BearerTokenAuthenticationToken)
    M->>V: Validate token, issuer/claims or introspection
    V-->>M: Verification result
    M-->>F: Authenticated Authentication
    F->>A: SecurityContext + authorities
    A-->>C: Allow access or deny
```

When no bearer token is present, handling depends on filter configuration and whether the endpoint allows anonymous access. When a token is present but invalid, the Resource Server typically returns **401 Unauthorized** with appropriate `WWW-Authenticate: Bearer` details. When a token is valid but lacks required permissions, the result is typically **403 Forbidden**. Do not log the full token during troubleshooting.

### Mental Model Example

```text
GET /api/orders/7
Authorization: Bearer eyJhbGciOiJSUzI1NiIs...
        │
        ▼
AuthenticationManagerResolver
        ├── issuer = https://idp-a.example.com  → JWT manager A
        ├── issuer = https://idp-b.example.com  → JWT manager B
        └── any other issuer                  → reject
```

This diagram illustrates only **selecting the manager**. Being able to read `iss` to pick a branch does not mean the token is validly signed; the selected manager must still verify the signature, issuer claim, and other trust conditions.

## 3. When Should You Use a Resolver?

| Scenario | Usually appropriate approach |
| --- | --- |
| A Resource Server accepts JWTs from only **one issuer** | Configure `oauth2ResourceServer().jwt()` and a single `JwtDecoder`; a resolver is usually unnecessary. |
| A Resource Server accepts opaque tokens from only **one introspection endpoint** | Configure `opaqueToken()` and a single `OpaqueTokenIntrospector`. |
| An API receives JWTs from **multiple trusted issuers** | `JwtIssuerAuthenticationManagerResolver` selects a manager per issuer. |
| An application accepts both JWTs and opaque tokens depending on API area | Provide a custom `AuthenticationManagerResolver<HttpServletRequest>` based on trusted route rules. |
| Multiple tenants are added/removed at runtime | Maintain a repository of managers per issuer and have the resolver look up from that repository. |
| APIs have separate paths and independent security policies | Consider **multiple `SecurityFilterChain` beans** with `securityMatcher`; not every case needs a shared resolver. |

Multi-tenancy in a Resource Server means having multiple **bearer token verification** strategies corresponding to tenants or issuers. The fact that tenants A and B share one system does not mean a token from A may access B's resources. **Issuer authentication** and **business-level tenant isolation** are two layers that must stay aligned.

## 4. Common Case: JWTs from Multiple Trusted Issuers

### 4.1. Spring Security Servlet Example

With Spring Security **6.2 or later** and a Servlet application (Spring Boot 3 / compatible versions), you can use `JwtIssuerAuthenticationManagerResolver.fromTrustedIssuers(...)`:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtIssuerAuthenticationManagerResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    AuthenticationManagerResolver<HttpServletRequest> jwtManagerResolver() {
        return JwtIssuerAuthenticationManagerResolver.fromTrustedIssuers(
                "https://idp-a.example.com/realms/customers",
                "https://idp-b.example.com/realms/partners"
        );
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            AuthenticationManagerResolver<HttpServletRequest> jwtManagerResolver
    ) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationManagerResolver(jwtManagerResolver)
            );
        return http.build();
    }
}
```

This example assumes the application already includes the necessary Resource Server starter/dependencies and that the demo issuers expose valid metadata/JWK endpoints. The configuration focuses on the resolver; a real project also needs rules for HTTP methods, CSRF if cookies are used, CORS if browser clients exist, logging, and other endpoints.

### 4.2. Why Must You Use a Trusted Issuer Allowlist?

Every JWT can carry claims such as:

```json
{
  "iss": "https://idp-a.example.com/realms/customers",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1900000000
}
```

Upon receiving a token, the resolver may **read** `iss` from the JWT to determine which manager to choose. However, before signature verification, every claim in the token is **untrusted**. The right flow is:

1. Extract the issuer per the resolver mechanism.
2. Match the issuer against a system-managed **allowlist**.
3. Select only the manager/JWK configuration belonging to an allowed issuer.
4. Have the manager verify the JWT signature and corresponding claims, including the expected issuer.
5. Only after authentication use the verified claims to make authorization and business-tenant decisions.

**Never turn an arbitrary `iss` from a token into an endpoint for fetching JWKs or discovery metadata.** An attacker can stand up their own issuer, issue tokens signed by themselves, or make the server fetch disallowed URLs (SSRF). A JWT with a valid signature from an arbitrary issuer is **not** a JWT trusted by your system.

`JwtIssuerAuthenticationManagerResolver.fromTrustedIssuers(...)` helps express that trust boundary. Issuers must be compared by **exact value**, paying attention to scheme, host, path, and trailing `/`.

### 4.3. Lazy Initialization

With trusted-issuer configuration, authentication components for an issuer may be instantiated only when the first request from that issuer arrives. This allows the application to start without immediately depending on the reachability of every issuer.

In exchange, the **first request** for an issuer may have to wait for discovery/JWK retrieval; account for timeouts, connection monitoring, and handling temporarily unavailable issuers. Never use dynamic network calls to establish trust in an issuer self-asserted by a client.

## 5. Placing Issuers into a Custom AuthenticationManager

In systems requiring per-issuer configuration (different `aud`, scope/role converters, decoders, or tenant policies), you can register preconfigured managers in a registry.

### 5.1. Static Registry with Separate Managers

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.authentication.JwtIssuerAuthenticationManagerResolver;

import java.util.Map;

@Bean
AuthenticationManagerResolver<HttpServletRequest> tenantManagers(
        JwtDecoder issuerADecoder,
        JwtDecoder issuerBDecoder
) {
    String issuerA = "https://idp-a.example.com/realms/customers";
    String issuerB = "https://idp-b.example.com/realms/partners";

    AuthenticationManager managerA =
        new ProviderManager(new JwtAuthenticationProvider(issuerADecoder));
    AuthenticationManager managerB =
        new ProviderManager(new JwtAuthenticationProvider(issuerBDecoder));

    Map<String, AuthenticationManager> allowed = Map.of(
        issuerA, managerA,
        issuerB, managerB
    );

    return new JwtIssuerAuthenticationManagerResolver(allowed::get);
}
```

In this example:

- `allowed` acts as an **allowlist**: only the two issuers map to managers.
- Each `JwtDecoder` must be configured **independently with the exact issuer**, algorithms, keys, and audience trusted for that tenant.
- `allowed::get` returns a manager for the issuer read from the token; issuers absent from the map never have new managers created automatically.
- The snippet illustrates a bean placed in a Spring configuration class and assumes the two `JwtDecoder` beans are properly disambiguated and injected (for example via `@Qualifier`). If an application defines multiple beans of type `JwtDecoder`, distinguish them explicitly.

This pattern supports finer-grained customization than `fromTrustedIssuers`. Without special requirements, the direct allowlist approach in Section 4 is usually more concise and easier to maintain.

### 5.2. Dynamic Tenants

When tenants are added or revoked after deployment, a mutable registry can be used:

```java
// Illustrative code inside a registry management service.
private final Map<String, AuthenticationManager> managers =
        new ConcurrentHashMap<>();

public void registerTrustedIssuer(String issuer, JwtDecoder validatedDecoder) {
    // Must only be called after the backend verifies the issuer via a trusted config source.
    managers.put(
        issuer,
        new ProviderManager(new JwtAuthenticationProvider(validatedDecoder))
    );
}

public void revokeTrustedIssuer(String issuer) {
    managers.remove(issuer);
}

public AuthenticationManagerResolver<HttpServletRequest> resolver() {
    return new JwtIssuerAuthenticationManagerResolver(managers::get);
}
```

This snippet is a **conceptual implementation pattern**, not a complete service with administrative controls. In a real system, you must authenticate the authority of anyone registering an issuer, vet discovery/JWKS configurations, block SSRF, coordinate centralized changes across multiple nodes, and evaluate in-flight requests when a tenant is removed.

Operational requirements include:

- **Never add an issuer based on the `iss` of an arbitrary request.** Issuer registration must originate from controlled configuration data or a tenant repository.
- Explicitly validate signing algorithms, metadata endpoints, and `jwks_uri`; restrict outbound URLs, timeouts, and response sizes.
- Ensure an issuer's decoder/validator is updated when signing keys, audiences, or policies change; re-registering managers must follow a defined process.
- Provide tenant eviction, cache monitoring, and authentication failure monitoring. Distributed registries require consistent synchronization.
- Avoid creating new managers/decoders **per request**; doing so wastes resources and introduces unintended network dependencies.

## 6. Combining JWT and Opaque Tokens in the Same Resource Server

### 6.1. Verification Differences

| Criterion | JWT access token | Opaque access token |
| --- | --- | --- |
| Format | Typically a JWS token with `header.payload.signature`. | A string that does not expose claims in a way the Resource Server can read directly. |
| Verification | `JwtDecoder` checks signature, algorithm, and claims using trusted keys. | `OpaqueTokenIntrospector` calls an endpoint to determine whether the token is `active` and retrieve permission info. |
| Per-request network dependency | Usually not needed when JWKs are cached; still needs periodic key loading/refresh. | Usually needs to call the introspection endpoint, unless a dedicated cache is designed with revocation-lag trade-offs. |
| Revocation | Valid signatures may still be accepted until `exp` without additional revocation/replay checks. | Introspection can reflect `active=false` sooner, depending on the server and caching. |
| Authorization | Map scopes/claims to `GrantedAuthority` after verification. | Map scopes/attributes from the introspection result to authorities. |

**JWT vs. opaque refers only to how a token is represented and verified.** An access token is the credential a Resource Server uses for API access. A **refresh token** is used to request new access tokens at the Authorization Server, and an OIDC **ID token** is for the client to verify a sign-in session; neither may be treated automatically as a valid access token for an API.

### 6.2. Selecting a Manager by API Path

Suppose the API contract specifies:

- `/api/**`: accepts JWT access tokens from the primary system.
- `/legacy/**`: accepts opaque access tokens from a legacy partner.

You can express this selection using the request path:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Bean
AuthenticationManagerResolver<HttpServletRequest> mixedTokenResolver(
        JwtDecoder jwtDecoder,
        OpaqueTokenIntrospector introspector
) {
    AuthenticationManager jwtManager =
        new ProviderManager(new JwtAuthenticationProvider(jwtDecoder));
    AuthenticationManager opaqueManager =
        new ProviderManager(new OpaqueTokenAuthenticationProvider(introspector));

    // /legacy/** uses the opaque policy; remaining paths choose JWT.
    return request -> request.getServletPath().startsWith("/legacy/")
        ? opaqueManager
        : jwtManager;
}
```

Register this resolver bean via the DSL:

```java
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> mixedTokenResolver
) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/legacy/**")
                .hasAuthority("SCOPE_legacy.read")
            .requestMatchers("/api/**")
                .hasAuthority("SCOPE_api.read")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationManagerResolver(mixedTokenResolver)
        );
    return http.build();
}
```

Each `@Bean` snippet resides in a `@Configuration` class with the appropriate Spring imports; the two snippets illustrate one connected configuration. In a real application, you may choose separate `SecurityFilterChain` beans for `/legacy/**` and `/api/**` if their rules are completely independent.

**Why not choose by inspecting whether the token has three dot-separated parts?** A string that looks like a JWT is unverified, and an opaque token is not forbidden from containing `.` characters. Routing by token appearance can send a request down the wrong trust policy. If an endpoint must handle multiple formats, design a **verifiable token-source rule**, a trusted issuer/client allowlist, and strict checks inside each manager; avoid "try JWT validation, and if it fails fall back to opaque" unless ambiguity is strictly controlled.

## 7. A Resolver Does Not Replace Claims Validation and Authorization

A common mistake is selecting a manager for issuer A and assuming the token is allowed to call every API. In reality:

1. The token must be issued by an **allowed** issuer.
2. JWTs must pass signature, algorithm, `exp`, `nbf`, and `iss` checks; opaque tokens must be introspected and have a valid status.
3. `aud` must bind the token to **this Resource Server**. Access tokens issued for another API must not be accepted here.
4. `scope`, roles/authorities, and endpoint policies must permit the invoked operation.
5. Multi-tenant applications must check the **relationship between the authenticated principal/tenant and the resource**. An arbitrary `tenant_id`/`X-Tenant-Id` sent by the client must never grant access.
6. When the system requires immediate revocation, replay protection, blocking stolen tokens, or anomaly detection, corresponding mechanisms must be added. Manager selection does not perform those tasks.

### Example: Adding an Audience Validator for JWTs

The `JwtDecoder` inside each manager can have its own validators. The example below requires both issuer `idp-a` and audience `orders-api`:

```java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

public JwtDecoder ordersDecoder() {
    String issuer = "https://idp-a.example.com/realms/customers";
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        boolean accepted = jwt.getAudience().contains("orders-api");
        if (accepted) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Audience is not orders-api", null)
        );
    };

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(issuer),
        audienceValidator
    ));
    return decoder;
}
```

This is an illustrative decoder factory helper for per-issuer configuration; it does not replace the `@Bean` resolver above. For a Resource Server handling multiple issuers, **each issuer/manager** needs appropriate validators. Check your exact Spring Security version and token type to properly configure `typ`, algorithm, and Authorization Server–specific claim validations.

### Authentication vs. Authorization

Suppose a verified JWT contains:

```json
{
  "iss": "https://idp-a.example.com/realms/customers",
  "aud": ["orders-api"],
  "sub": "customer-42",
  "scope": "orders.read"
}
```

By default, the Resource Server can map the `orders.read` scope to authority `SCOPE_orders.read`. This matches the rule:

```java
.requestMatchers("/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

However, if a user carrying `SCOPE_orders.read` accesses `/api/orders/999` belonging to another customer, the application must still check **permissions on order 999**. Scope usually describes the type of operation allowed, not automatic ownership of every object.

## 8. Trust Design and Attack Scenarios

### 8.1. Unknown Issuer / Issuer Spoofing

An attacker issues a JWT with:

```json
{
  "iss": "https://evil-idp.example",
  "aud": ["orders-api"],
  "scope": "orders.read"
}
```

If the Resource Server fetches JWKs from `iss` without checking an allowlist, the attacker can produce a token with a "valid signature" under their own keys. The resolver must **fail closed** when the issuer is untrusted, even if the token decodes cleanly.

### 8.2. Audience Mismatch / Token Substitution

A legitimate user holds a JWT signed by issuer A, but `aud` is `profile-api`. If manager A checks only the signature and issuer while ignoring audience, the token can be sent accidentally or intentionally to `orders-api`. That is why `aud` must be checked per Resource Server, independently of resolving the manager.

### 8.3. Selecting a Tenant from a Self-Asserted Request Header

```http
GET /api/orders/777 HTTP/1.1
Host: api.example.com
X-Tenant-Id: tenant-b
Authorization: Bearer <TENANT_A_ACCESS_TOKEN>
```

An unauthenticated `X-Tenant-Id` header can be altered by the client. Even if used as a routing hint for selecting a manager, the tenant must still be verified to **match the authenticated claims/subject/issuer** and resource access policy. Access to tenant B's data must never be granted merely because the client supplied header B.

### 8.4. JWKS Key Rotation and Outages

When an Authorization Server rotates keys, the decoder may need to refresh its JWK cache. When an introspection endpoint loses connectivity, opaque token authentication may fail. Considerations include:

- Reasonable timeouts, TLS, and retry/backoff policies; avoid hanging requests indefinitely.
- Never "temporarily allow" tokens through when the issuer, JWKs, or introspection cannot be verified.
- Monitor errors per issuer/tenant without logging raw tokens.
- Align caching policies with revocation/freshness requirements.
- Limit the number of registered issuers/decoders and restrict who can modify the registry.

### 8.5. Pre-Authentication JWT Parsing

`JwtIssuerAuthenticationManagerResolver` needs to read the `iss` claim to select a manager, so the JWT may be **structurally parsed prior to signature verification**. This is strictly for routing; unverified claims must never be used to grant permissions, fetch keys from arbitrary URLs, or determine resource ownership. After selecting the manager, `JwtDecoder` must fully validate the token.

Per Spring Security documentation, resolving by claim and then decoding typically parses the JWT twice. Advanced techniques integrate with Nimbus `JWTClaimsSetAwareJWSKeySelector` to avoid double parsing, at the cost of higher complexity and the need for separate issuer/tenant validators. Optimize only after measuring, and preserve the allowlist, signature check, and issuer check.

## 9. 401, 403, and Error Analysis

| Scenario | Typical result | What to check |
| --- | --- | --- |
| Missing token on a route requiring authentication | 401 | Did the client send `Authorization: Bearer ...`? |
| Malformed token or invalid signature | 401 | Token format, JWK, algorithm, decoder configuration. |
| `iss` not in the allowed list | 401 | Exact issuer value, allowlist, issuer configuration on the token. |
| Expired JWT or invalid `aud` | 401 | `exp`, server clock, audience validator. |
| Revoked opaque token, introspection `active=false` | 401 | Introspection endpoint and token state; avoid printing tokens to logs. |
| Valid token lacking scope | 403 | `SCOPE_*` mapping, authorization rules, and client permissions. |
| Valid scope, but user does not own the resource | 403 or 404 per API design | Object-level authorization checks and resource-existence concealment rules. |
| Temporary issuer/JWKS/introspection failure | Depends on error type and handling | Safe logs, timeouts, connectivity, metrics, and fallback configuration. |

These statuses describe typical behavior; exact responses depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, and application error handling. Never convert network failures into "valid token," and never disclose sensitive information in client-facing error messages.

### Manual Testing with Placeholder Tokens

```bash
# Missing token: authenticated endpoints typically return 401
curl -i https://api.example.com/api/orders

# Valid token from an allowed issuer with the required scope
curl -i https://api.example.com/api/orders \
  -H "Authorization: Bearer ACCESS_TOKEN_VALID"

# Token from an unconfigured issuer: expected to be rejected
curl -i https://api.example.com/api/orders \
  -H "Authorization: Bearer ACCESS_TOKEN_UNKNOWN_ISSUER"

# Opaque-token endpoint using the /legacy/** policy
curl -i https://api.example.com/legacy/reports \
  -H "Authorization: Bearer OPAQUE_ACCESS_TOKEN_VALID"
```

The token strings above are placeholders, **not runnable tokens**. In integration tests, use test tokens issued by a test issuer or properly mock the verifier; never commit real access tokens, put them in CI/CD logs, or capture them in screenshots.

### Recommended Test Matrix

| Test case | Path | Token characteristics | Expected result |
| --- | --- | --- | --- |
| Valid JWT A | `/api/orders` | `iss=A`, `aud=orders-api`, has `orders.read` | Authenticated and authorized if owner matches. |
| Valid JWT B | `/api/orders` | `iss=B`, audience/scope match policy B | Processed by manager B. |
| Issuer outside allowlist | `/api/orders` | `iss=attacker`, self-signed | Authentication rejected. |
| Wrong audience | `/api/orders` | Signed by A, but `aud=other-api` | Authentication rejected. |
| Missing scope | `/api/orders` | Valid signature/claims, only `orders.write` | Read authorization rejected. |
| Expired JWT | `/api/orders` | `exp` in the past | Authentication rejected. |
| Valid opaque token | `/legacy/reports` | `active=true`, right scope | Authenticated via introspection. |
| Revoked opaque token | `/legacy/reports` | `active=false` | Authentication rejected. |
| Valid token, wrong tenant | `/api/orders/777` | Tenant A principal reading tenant B order | Object authorization rejected. |
| Issuer or introspection endpoint failure | Relevant route | Unable to verify token | Verification not bypassed; error properly detected/recorded. |

## 10. Common Design Mistakes

**Mistake 1 — Assuming the resolver verifies signatures.** The resolver selects a manager; the decoder/provider verifies the token. If a manager has a weak decoder, a correct resolver is still insecure.

**Mistake 2 — Feeding any URL from `iss` into discovery/JWKS.** This breaks the trust boundary and opens the door to forged tokens or SSRF. Accept only issuers registered from trusted sources.

**Mistake 3 — Treating `aud` as optional.** Tokens issued for another API must never be accepted implicitly. Configure per-Resource-Server/tenant audience validators as appropriate.

**Mistake 4 — Trusting `X-Tenant-Id` or unverified JWT claims.** Client-controlled data may be used at most as a tightly constrained routing hint; actual tenant authorization must rely on verified information and business checks.

**Mistake 5 — Guessing token format and falling back between JWT and opaque.** A token "looking like a JWT" is not reliable evidence. Manager selection rules must align with the API contract and trust policy.

**Mistake 6 — Treating `SCOPE_orders.read` as permission to read all orders.** Scope is one part of authorization; object-level permissions by tenant and principal must still be checked.

**Mistake 7 — Using refresh tokens or OIDC ID tokens to call APIs.** Resource Servers must generally accept **access tokens** whose audience/scope target them; other token types have different purposes and lifecycles.

**Mistake 8 — Creating decoders, fetching metadata, or registering new issuers on every request.** This adds latency, SSRF risk, and overload. Build a trusted registry with controlled caching and clear refresh strategies.

**Mistake 9 — Failing open on errors.** When a token cannot be verified due to network or configuration issues, never default to granting access. Return controlled errors and monitor the root cause.

**Mistake 10 — Failing to test all real paths.** Some requests may traverse a different filter chain, proxy, or route bypass. Verify actual behavior with integration tests and inspect every endpoint's responses.

## 11. Practice Scenarios

### Scenario A: Two Issuers, One Shared Endpoint

The `/api/orders` API serves customers A and B. Both Authorization Servers issue JWTs with `scope=orders.read`. How should you design this?

**Approach:** Use an allowlist for the two issuers with `JwtIssuerAuthenticationManagerResolver`; each issuer must verify signatures, `iss`, `aud`, and expiration. After authentication, scope rules permit the read operation, while the service ensures user A cannot read B's data.

### Scenario B: Validly Signed JWT That Must Still Be Rejected

A JWT from issuer A is signed with A's real key, `exp` is valid, and it has scope `orders.read`. However, `aud=["billing-api"]`. Why must the orders Resource Server reject it?

**Approach:** The token was issued for `billing-api`, not `orders-api`. Verifying only the signature and issuer is insufficient; `aud` prevents token substitution across Resource Servers.

### Scenario C: Dynamic Tenant Onboarding

An administrator wants to add tenant C at runtime. Client C sends an initial request containing `iss=https://new-idp.example`. Should a decoder be created automatically from `iss`?

**Approach:** No. An authorized administrator must vet the issuer, metadata, and JWKs first; add C to the trusted registry, and only then let the resolver select its manager. An unverified token must never trigger outbound connections to a new issuer.

### Scenario D: Partner Migrating from Opaque to JWT

`/legacy/**` currently uses introspection. A partner announces a gradual migration to JWTs. Can you write `tryJwtOrOpaque` that tries JWT first and falls back to introspection on failure?

**Approach:** Define a clear migration path and **controllable classification rules**, such as separating paths or using a registered issuer/client identifier; configure the corresponding managers, check audience and scope, and phase out the old path. Unbounded fallbacks blur trust boundaries and complicate error handling.

## 12. Summary and Application Checklist

1. **Separate responsibilities:** `BearerTokenResolver` reads the token; `AuthenticationManagerResolver` picks the authenticator; providers/decoders/introspectors verify; authorization decides access.
2. **Establish trust boundaries:** allowlist issuers, configure keys/algorithms and endpoints; never trust unverified issuers or claims.
3. **Validate full semantics:** signature or `active`, `iss`, `exp`, `nbf`, `aud`, scope, and appropriate token type.
4. **Isolate tenants:** tenant routing and object-level permission checks are two distinct steps.
5. **Protect the token lifecycle:** never treat ID/refresh tokens as access tokens; design TTLs, rotation/revocation, and theft/replay detection based on risk.
6. **Operate and test:** keep tokens out of logs, test spoofed issuers/wrong audiences/missing scopes, and verify external-endpoint failures and dynamic tenant registries.

`AuthenticationManagerResolver` is highly useful when **a Resource Server supports multiple access-token verification strategies**. Its value lies in selecting the right trust policy before each authentication attempt, while deciding whether the token is truly valid and what it may do remains the job of the authentication and authorization layers.

### References

- [Spring Security — OAuth 2.0 Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): examples of `AuthenticationManagerResolver`, JWT/opaque, multi-issuer, and tenant management.
- [Spring Security API — JwtIssuerAuthenticationManagerResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/JwtIssuerAuthenticationManagerResolver.html): constructors, `fromTrustedIssuers`, and `resolve`.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoders, claims, validators, and authority mapping.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, token status verification, and scopes.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): structure and verification of OAuth 2.0 JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): access token introspection protocol.
