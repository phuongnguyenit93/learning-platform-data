# Stateless Resource Server

## 1. What Is a Stateless Resource Server?

In OAuth 2.0, a **Resource Server (RS)** is an application or API that protects data and allows access only when a request satisfies authentication and authorization rules. A **stateless resource server** is an RS design in which **authenticating a request does not depend on a login session stored at the RS from prior requests**. Each request to a protected resource must present appropriate credentials—typically an **access token**—and is evaluated independently by the RS.

Within the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this design connects directly to the trust model and token lifecycle: the Authorization Server (AS) issues tokens; the OAuth client presents tokens; the Resource Server validates token validity, `issuer`, `audience`, timestamps, `scope`, and data-object permissions; and other components handle refresh, expiration, and revocation.

**Stateless does not mean the entire system holds no state anywhere.** Business databases, public-key caches, audit logs, rate limiters, revocation lists, and replay-protection mechanisms can all maintain state. What is *stateless* here is that the RS does not need to hold a **per-user authentication session across requests** to know who is calling the API.

Consider two requests:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
```

```http
GET /api/orders/124 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
```

Each request includes the `Authorization` header, even when the client reuses the same still-valid access token. The RS validates the token and builds a security context **for that request**; the subsequent request can land on a different RS instance without migrating an `HttpSession` from the previous instance. `<ACCESS_TOKEN>` is a placeholder only, not a real token.

> **Key takeaway:** Not creating sessions at the RS is not the same as skipping authentication. In a stateless API, *every request must be properly authenticated and authorized*. Reusing a valid access token across multiple requests is normal; doing so does not prove the token has not been stolen.

## 2. Trust Model: Component Responsibilities

| Component | Primary responsibility | Typical state held |
| --- | --- | --- |
| **Authorization Server (AS)** | Authenticates users/clients; issues access and refresh tokens, manages sessions/grants, and supports revocation where implemented | Login sessions, grants, refresh tokens, signing keys, revocation state |
| **Client** | Holds the authorization grant, obtains access tokens, and sends them to the API; stores tokens appropriately for its environment | Client session cookies, access tokens, potentially refresh tokens |
| **Stateless Resource Server** | Receives requests, verifies access tokens, resolves principal and permissions, and executes business logic | No per-user auth session needed; may hold JWKS cache, introspection cache, audit logs, and business data |
| **API gateway / reverse proxy** | Routes requests, terminates/protects connections, optionally filters traffic or performs part of auth per architecture | Routing config, rate limits, caches; must handle `Authorization` consistently |

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS1 as Resource Server A
    participant RS2 as Resource Server B
    C->>AS: Valid OAuth 2.0/OIDC flow
    AS-->>C: Access token
    C->>RS1: GET /orders/123 + Bearer access token
    Note over RS1: Independently verify token, audience, scope, and data permissions
    RS1-->>C: 200 or appropriate error
    C->>RS2: GET /orders/124 + same access token
    Note over RS2: Verify token and permissions again; no RS1 session needed
    RS2-->>C: 200 or appropriate error
```

Connections between parties must be protected with TLS. The `Authorization: Bearer …` header is the standard way for clients to present an **access token** (RFC 6750). **Refresh tokens** are used at the token endpoint to obtain new tokens; OpenID Connect **ID tokens** convey authentication results to the client and must not be substituted for access tokens when calling a Resource Server.

## 3. Stateless vs. Session-Based Resource Server

| Criterion | Server-side session RS | Request-level stateless RS |
| --- | --- | --- |
| Credential on request | May be a cookie containing a session ID | Usually `Authorization: Bearer <access_token>` |
| Where identity is stored between requests | The RS's session store | No need to store client identity across requests |
| How each request authenticates | Look up session ID to retrieve context | Verify the access token or query token state via the AS |
| Scalability | Needs a shared session store, sticky sessions, or equivalent | Any instance can handle the request independently, given matching trusted config |
| Revocation | Deleting the session usually takes effect immediately with a consistent store | Depends on JWT/opaque, TTL, introspection, denylists, or revocation mechanisms |
| Risk if credential is stolen | Session ID can be abused | Bearer token can be replayed while still valid |
| CSRF | Needs special defense for auto-sent cookies | Header-only bearer APIs face less classic CSRF risk; if auto-sent cookies remain, CSRF still applies |

**Do not equate "JWT" with "stateless."** Signed JWTs let an RS verify locally without querying the AS on each request, yet an RS could still create a server session and become stateful. Conversely, an RS can **keep no authentication session** even while using **opaque tokens** and calling introspection on every request. In that case, the RS is stateless with respect to user sessions, even though token-validity state lives at the AS.

A common pattern is **hybrid**: offline JWT verification combined with RS checks against a database for data permissions, session versions, or a revocation list. That extra state layer adds cost, yet does not turn the design into an application using server-side `HttpSession` for every user.

## 4. Independent Request Processing Cycle

For protected resources, the RS should process every request through the same pipeline:

```mermaid
flowchart TD
    A[Client sends HTTPS request] --> B[Read Authorization header]
    B --> C{Access token present and valid scheme?}
    C -->|No| D[401 + WWW-Authenticate or appropriate syntax error]
    C -->|Yes| E{JWT verification or opaque introspection valid?}
    E -->|No| F[401 invalid_token]
    E -->|Yes| G{Issuer, audience, timestamps, and token type valid?}
    G -->|No| F
    G -->|Yes| H{Scope and object permissions allow?}
    H -->|No| I[403 insufficient_scope / forbidden]
    H -->|Yes| J[Create request-scoped SecurityContext only]
    J --> K[Execute business logic and return response]
```

Specific conditions:

1. **Read the token safely:** Validate the `Authorization` field, scheme, and syntax. Never blindly call `replace("Bearer", "")`, alter token casing, or accept duplicate/ambiguous headers.
2. **Verify the token:** For JWTs, check the signature with trusted keys and allowed algorithms; for opaque tokens, check via an AS-supported mechanism such as RFC 7662. Never treat Base64URL-decoding a JWT as verification.
3. **Validate claims/constraints:** `iss`, `aud`, `exp`, `nbf`, API-appropriate token format, bounded clock skew, and contract-specific rules with the AS.
4. **Evaluate scopes/permissions:** For instance, `scope=orders:read` permits reading orders, yet the RS must still verify whether the specific order belongs to an allowed user or organization.
5. **Create request context:** The verified principal and authorities are used during controller/service execution and are not persisted as an RS login session.
6. **Return the response:** Never echo raw tokens or place tokens in logs or URLs. Sensitive responses should carry appropriate HTTP caching headers, such as `Cache-Control: no-store` where needed.

Incoming request state must be **untrusted by default**. Reading `sub`, `role`, or `tenant_id` from an unverified JWT payload lets attackers forge values to impersonate others. Likewise, trusting an internet-supplied `X-User-Id` header breaks stateless security.

## 5. Stateless JWTs: Strengths and Constraints

A **JWT access token** typically consists of three Base64URL segments separated by dots. The RS uses verification keys, usually published by the AS via **JWKS**. **Illustrative** payload only (not a complete JWT):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400300,
  "jti": "at-42"
}
```

The RS does not query a session table to authenticate this JWT, but must guarantee:

- **Trust anchor:** Preconfigure the issuer and JWKS endpoint. Never fetch keys dynamically from a URL/`jku` provided by an untrusted token.
- **Signature/algorithm:** Allow only policy-approved algorithms; never accept `alg=none` or confuse asymmetric public keys with HMAC secrets.
- **`iss` and `aud`:** The token must be issued by the right AS for this exact Resource Server. Access tokens intended for another API must be rejected even with a valid signature.
- **Timing:** Check `exp`, `nbf` (if present), instance clock synchronization, and `iat` per policy. Allow only small, intentional clock skew; never ignore expiration.
- **Token type:** Never accept ID tokens or refresh tokens as access tokens. Check `typ` or other claims per the AS's access token profile.
- **Scopes and business permissions:** Consume only verified claims, enforcing both endpoint permissions and per-object data permissions (object-level authorization).
- **Key freshness:** Cache JWKS with an appropriate TTL and refresh on AS key rotation. Outages when the cache expires must *fail closed* per policy rather than accepting unverified tokens.

Offline JWT verification reduces AS round trips, lowers latency, and eases horizontal scaling across RS instances. In return, **revoking a JWT before `exp` requires an extra mechanism** if the RS checks only signatures and timestamps.

### 5.1. Why Doesn't JWT Automatically Handle Logout/Revocation?

For example, a user logs out at 10:00, yet an already-issued access token has `exp` at 10:05. If the RS checks only signatures and claims, that token continues to be accepted until it expires. Deleting a client-side session cookie does not revoke a copy of the token held by an attacker.

Options depending on requirements:

| Measure | Benefit | Trade-off |
| --- | --- | --- |
| **Short-lived access tokens** | Shrinks the reuse window and limits exposure | Client must refresh frequently; not instantaneous revocation |
| **`jti` or token-hash denylist** | Blocks tokens explicitly marked as revoked | Requires shared state, TTLs, and per-request lookups; works only if every RS checks it |
| **Session/user version** | Revokes a whole set of tokens if requests compare versions against fresh data | Requires state/cache access; must manage load and consistency |
| **Introspection / gateway status check** | Can detect inactive tokens per AS state | Adds network hops, latency, and AS availability dependency |
| **Sender-constrained access tokens** | Mitigates stolen-token reuse when attackers lack the key/certificate | Requires DPoP/mTLS and proof-of-possession management |

Never arbitrarily use `jti` to **block the second use of the same access token**: a valid access token is normally used across many requests. Denylists check whether a token has been **revoked**, which is different from detecting per-request proof **replay**.

## 6. Opaque Tokens: The RS Can Still Be Stateless

An opaque access token is a string from which the RS cannot directly read claims as it would from a JWT. A sessionless RS can verify opaque tokens using **Token Introspection** (RFC 7662):

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Stateless Resource Server
    participant AS as Authorization Server
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection (TLS + RS authentication)
    AS-->>RS: active, scope, aud, iss and returned metadata
    Note over RS: Validate active, audience, and scope
    RS-->>C: 200 if valid or 401/403
```

Here, the RS **stores no login session for the client**, while the AS tracks token state; the RS authenticates to the introspection endpoint and validates the response. If `active: false`, deny access. If `active: true`, the RS must still verify audience, scopes, and required constraints per its contract with the AS.

**Caching introspection** reduces latency but delays detection of revoked tokens. Set TTLs according to risk and remaining token lifetime; never cache `active: true` indefinitely. If the AS is temporarily unreachable and no policy-permitted verified state is available, the RS should fail closed with an appropriate infrastructure error rather than assuming the token is valid.

| Characteristic | Local-verified JWT RS | Introspecting opaque RS |
| --- | --- | --- |
| Avoids `HttpSession` at RS? | Yes | Yes |
| RS usually calls AS per request? | No, when valid keys are cached | Yes, unless caching is configured by policy |
| Fast revocation before expiry | Needs extra state/checks | Easier when AS tracks state and cache is short |
| Risk if bearer token is copied | Yes | Yes |
| `aud`/`scope` and object-level authorization | Always required | Always required |

## 7. Configuring a Stateless Spring Security Resource Server

In Java/Spring Boot, use **Spring Security OAuth2 Resource Server** so the framework handles `Authorization`, the JWT decoder or opaque introspector, and principal mapping. The example below illustrates an API using **JWT access tokens in the Bearer header**, without login cookies or sessions.

### 7.1. Configuring the Trusted Issuer

```yaml
# application.yml — example for JWT access tokens
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
```

`issuer-uri` enables the framework to locate trusted metadata/JWKS via supported discovery and validate the issuer. **This setting alone does not guarantee every Spring Security version checks that `aud` equals `orders-api`**; verify your runtime configuration and add an `audience` validator or matching framework property.

### 7.2. SecurityFilterChain Accepting Bearer Tokens Only

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable) // Only for Bearer-only APIs without cookie auth
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

What this means:

1. `SessionCreationPolicy.STATELESS` instructs Spring Security **not to create or use an `HttpSession` to obtain `SecurityContext`**. The framework still creates an `Authentication` for the current request.
2. `oauth2ResourceServer().jwt()` enables JWT bearer token authentication. Controllers can inject the verified principal with `@AuthenticationPrincipal Jwt jwt`.
3. `hasAuthority("SCOPE_orders:read")` requires read permission; review default authority mapping from `scope`/`scp` against the AS token format.
4. `anyRequest().denyAll()` denies undeclared routes. Production apps must declare their real APIs and permissions.
5. **Disabling CSRF here is valid ONLY for pure Bearer-header APIs that do not rely on browser auto-attached credentials.** If the same app uses cookie auth, form login, or sessions, evaluate CSRF and isolate filter chains rather than copying `csrf().disable()` across websites.

If other application code manually creates an `HttpSession`, this setting does not eliminate all sessions globally. Moreover, **stateless authentication does not replace authorization**: a caller with `orders:read` must still be blocked from accessing someone else's order.

### 7.3. Adding an Explicit Audience Validator

To stop the RS from accepting JWTs from the right issuer intended for another API, configure `JwtDecoder` with an `aud` validator. This snippet assumes the **exact JWKS URI from the Authorization Server** has been configured:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.test";
    // Example endpoint only; use the actual JWKS URI published by your AS.
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/oauth2/jwks")
        .build();

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(issuer), audience));
    return decoder;
}
```

`JwtValidators.createDefaultWithIssuer` adds standard checks (including issuer and timing according to the Spring Security version); the additional validator requires `aud` to contain `orders-api`. Real deployments must also restrict algorithms, enforce the right access token type, and validate AS-profile metadata. **Never** drop default validators just to add an audience check.

### 7.4. Opaque Tokens and Configuration Differences

If the AS issues opaque tokens, the RS can use `oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(Customizer.withDefaults()))` along with `introspection-uri` and AS authentication credentials over TLS. `SessionCreationPolicy.STATELESS` still applies: **no user session is stored at the RS**. Store AS introspection credentials in a secret manager or secure configuration—never hard-coded in repositories.

## 8. Common Mistakes When Building a Stateless Resource Server

| Mistake | Impact | Fix |
| --- | --- | --- |
| Decoding a JWT without verifying it and reading `sub` | Attackers impersonate anyone via forged payloads | Verify signature, issuer, audience, timestamps, and token type before trusting claims |
| Assuming any signed JWT works for any API | Tokens meant for other APIs are accepted unlawfully | Always validate `aud` for the specific RS |
| Using `.authenticated()` alone without checking scopes or data permissions | Authenticated users view/modify unauthorized resources | Check `scope`, roles, and object-level authorization |
| Enabling `STATELESS` and assuming logout immediately invalidates JWTs | Leaked tokens remain usable until `exp` | Short access-token TTLs, revocation/denylists, or introspection where needed |
| Storing `SecurityContext` or identity in static/shared thread variables | Principals leak across requests/tenants | Rely on framework-managed request-scoped `SecurityContext` |
| Disabling CSRF on apps that use session cookies | Browsers auto-attach cookies in forged cross-site requests | Inspect credential transport and enforce CSRF per filter chain |
| Accepting client-supplied `X-User-Id` or `X-Role` headers as valid auth | Identity spoofing via forged headers | Trust identity headers only from a trusted proxy over a protected channel that strips external headers |
| Reading tokens from query strings | Credentials leak into logs, history, and proxies | Use `Authorization` over HTTPS per RFC 6750 |
| Caching introspection `active: true` indefinitely | Revoked tokens keep granting access | Use short TTLs aligned with risk and token expiration |
| Treating multiple requests with the same JWT as illegal replay | Breaks normal legitimate traffic | Distinguish legitimate reuse of bearer access tokens from illicit reuse of DPoP proofs or refresh tokens |

## 9. Does Stateless Prevent Token Theft and Replay?

**No.** Statelessness only describes how the RS manages identity across requests. A **Bearer access token** can still be copied from Web Storage, logs, request traces, malware-infected devices, or poorly protected channels and replayed from elsewhere until it expires.

Defense across the token lifecycle:

- **Issuance:** AS issues access tokens with exact `aud`, minimal `scope`, and short lifetimes; refresh tokens use rotation/reuse detection or sender constraints.
- **Storage/transport:** Enforce HTTPS/TLS; keep access and refresh tokens out of URLs, logs, errors, and analytics. For web apps, consider a BFF holding tokens server-side with `HttpOnly; Secure; SameSite` session cookies alongside CSRF and XSS protections.
- **Verification:** RS validates signatures or introspection, issuer, audience, timestamps, token type, scopes, and object-level permissions independently on every request.
- **Replay prevention where needed:** DPoP (RFC 9449) or mTLS-bound access tokens (RFC 8705) bind tokens to keys or certificates. The RS must verify the proof or certificate; **DPoP proof `jti` values require replay checks** within an appropriate window, which may need distributed shared state.
- **Revocation/response:** Monitor incidents, invalidate sessions and refresh tokens, and revoke access tokens where supported. Ensure RS instances enforce consistent revocation policies and bounded cache TTLs.

DPoP or mTLS does not render malware running inside a legitimate client harmless: if an attacker can invoke signing or hijack the live session, the API still needs authorization and monitoring. Likewise, `jti` on a plain JWT **does not provide replay protection by itself**.

## 10. Scaling Across Instances Safely

A stateless RS lets load balancers distribute requests across instances without pinning clients to one node. To avoid turning that scalability into a security gap, all instances must stay consistent on:

1. **Issuer/JWKS/algorithms:** Shared trust configuration, timely key updates during AS rotation, and synchronized clocks.
2. **Audience and permissions:** Identical `aud`, `scope`, tenant, and object-level authorization rules.
3. **Shared revocation/DPoP replay caches (if used):** Use shared state or equivalent so a token revoked on node A is not still accepted on node B.
4. **Gateways and proxies:** Never let one tier read token A while another reads token B when `Authorization` is duplicated or normalized differently; never trust internet-supplied identity headers.
5. **Observability and data handling:** Log controlled request/trace IDs without raw bearer tokens; restrict HTTP caching on responses containing private data.
6. **External dependency outages:** When JWKS or introspection is temporarily unreachable, policy must define when valid cached data may be used, when to reject, and how to separate infra errors from bad tokens. Never fall back to `allow` when verification fails.

Stateful controls like rate limits, audit logs, and business databases maintain their own state; they **do not invalidate statelessness at the request-authentication layer**.

## 11. HTTP Status Codes and Client Behavior

| Outcome | Appropriate HTTP status | Meaning |
| --- | --- | --- |
| Missing access token on an authenticated endpoint | `401 Unauthorized` + `WWW-Authenticate: Bearer` | Client did not present credentials |
| Expired, bad signature, invalid issuer/audience, or inactive access token | `401 Unauthorized` with Bearer `invalid_token` when appropriate | Credentials rejected |
| Malformed Bearer request or ambiguous duplicate credentials | Possibly `400 Bad Request`, Bearer `invalid_request` per RFC 6750 | Malformed request to be fixed |
| Valid access token lacking required scope | `403 Forbidden`, optionally `insufficient_scope` | Authenticated, insufficient permissions |
| Valid token, but caller lacks permission on target object | `403 Forbidden` or hiding object existence per design | Data-layer authorization still applies |
| Introspection timeout or AS service failure | Appropriate infra error, typically `5xx` | Do not equate all timeouts with `invalid_token` |

Example response for an expired token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"unauthorized"}
```

The client may refresh its access token via the Authorization Server if its flow permits, then send a **new request with the new token**. Resource Servers must never accept a refresh token in `Authorization` and silently perform a refresh on the client's behalf, as that violates role boundaries.

For browser clients making cross-origin API calls, requests carrying `Authorization` trigger **CORS preflight**; handle preflight per CORS configuration while **still enforcing access-token verification on the main request**. CORS and CSP operate in the browser and do not replace token security at the RS.

## 12. Self-Check Scenarios

**Scenario A — Two requests hit two different instances:** A client sends the same JWT to RS-A and then RS-B. Both share the same issuer, audience, public keys, and policy. **Conclusion:** Valid behavior for a stateless RS; no sticky sessions needed, though each request is still verified independently.

**Scenario B — Signed JWT with `aud` set to `payments-api`:** `orders-api` verifies the signature successfully. **Conclusion:** Must reject because the token is not intended for this API.

**Scenario C — User logs out while JWT is still unexpired:** No revocation check or short TTL is in place. **Conclusion:** An offline RS may still accept the JWT until `exp`; statelessness does not guarantee immediate revocation.

**Scenario D — RS uses opaque tokens and introspection:** The RS uses no `HttpSession` and queries the AS for `active` on each request. **Conclusion:** The RS remains stateless with respect to authentication sessions; token state lives at the AS.

**Scenario E — Two instances track DPoP `jti` independently in local RAM:** The same proof is sent to both instances and each thinks it is new. **Conclusion:** Shared anti-replay state is missing; atomic shared storage within the acceptance window or an equivalent mechanism is needed.

**Scenario F — JWT has `scope=orders:read`, but the order belongs to another tenant:** **Conclusion:** Signature and scope are insufficient; object/tenant authorization must be enforced.

### Implementation Checklist

- [ ] API receives access tokens in `Authorization` over HTTPS and does not rely on RS-stored login sessions.
- [ ] Framework authenticates the token and builds a per-request `SecurityContext`; unverified claims are never trusted.
- [ ] JWT/opaque tokens follow the trust model; `iss`, `aud`, timestamps, token type, and algorithms are validated.
- [ ] Scopes and object/tenant permissions are enforced in the API/service.
- [ ] ID tokens and refresh tokens are never accepted in place of access tokens.
- [ ] JWTs are not treated as providing instant revocation; TTLs and revocation strategies match requirements.
- [ ] If any auto-sent cookies exist, CSRF is evaluated even when `STATELESS` is configured.
- [ ] If using DPoP/mTLS, key-possession proof and proof replay protection are verified.
- [ ] All instances share consistent issuer, JWKS, scope, clock, and revocation configurations.
- [ ] Logs, caches, proxies, and APM never leak credentials; 401/403 codes and `WWW-Authenticate` match context.

## 13. Conclusion

A **stateless resource server** does not rely on an authentication session persisted across requests. It accepts an access token and evaluates trust and access rights **every time** a client calls the API. JWTs enable local verification to reduce AS dependency; opaque tokens can be introspected while the RS still keeps no user sessions. Both require rigorous validation and authorization at both endpoint and data levels.

In token security, statelessness is an architectural choice that aids scalability, not a defense against token theft or replay. Full protection requires combining **TLS, issuer/audience/scope/expiration checks, least-privilege permissions, access/refresh token lifecycle management, revocation, and sender-constrained tokens** where appropriate.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, client, and Resource Server roles, and access/refresh token lifecycles.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer access tokens and challenge responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status at the AS from an RS.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and RS verification.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating token theft, replay, and securing refresh tokens.
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): JWT, opaque tokens, filters, and Java integration.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — mTLS-bound access tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to senders.
