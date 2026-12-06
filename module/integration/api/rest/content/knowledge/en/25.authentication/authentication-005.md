# JWT and Opaque Tokens: Verification Models, Revocation, and Trade-Offs

> **Scope:** **Authentication** chapter of module **INTEGRATION_API_REST**. This lesson focuses on access-token verification for HTTP-based REST APIs, particularly with Java/Spring Security, while clarifying revocation limits, authorization controls, security, and testing. Domain names, tokens, keys, and resources below are illustrative.

## 1. Objectives and Context

After this lesson, learners can:

1. Distinguish JWT and opaque access tokens, separating **format** from **verification mechanism**.
2. Design HTTP `Authorization: Bearer` flows, verifying JWTs via signatures and opaque tokens via OAuth 2.0 introspection.
3. Analyze revocation latency over time, caching impacts, and authorization-server outage scenarios.
4. Configure Spring Security to validate issuer, audience, lifetime, and scopes; enforce per-object authorization.
5. Test invalid JWT signatures, wrong audiences, expired tokens, revoked opaque tokens, missing permissions, and auth-system failures.

Suppose a client obtains an access token from an **authorization server (AS)** and calls **resource server (RS)** `orders-api`:

```http
GET /v1/orders/ord-482 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

The API must solve **two independent problems**: (1) whether the token is trustworthy, properly targeted, and still valid; (2) whether the token's subject is allowed to read order `ord-482`. A validly signed JWT does not prove the user has permissions on every order.

| Component | Primary Responsibility |
|---|---|
| Client | Obtain tokens and transmit them over TLS, protecting them from leakage. |
| Authorization server | Issue tokens and hold signing keys and/or validity state. |
| Resource server | Verify tokens, scopes, audience, and resource access policies. |
| Resource owner | Owner of data/permissions; may participate in delegation depending on the flow. |

**Access tokens** carry API access rights. **ID tokens** in OpenID Connect allow clients to confirm sign-in identity; never use an ID token in place of an access token simply because both can be JWTs. **Refresh tokens** are used at the AS to obtain new access tokens and are never sent to business APIs.

## 2. JWT: Self-Contained Claims, Cryptographic Verification

JWT (RFC 7519) is a claim container format. A common access-token form is a **JWS-signed JWT** consisting of:

```text
base64url(header).base64url(payload).base64url(signature)
```

Example decoded header and payload:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "key-2026-11"
}
```

```json
{
  "iss": "https://id.example.test/",
  "sub": "user-183",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders.read orders.write",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000300,
  "jti": "c6aa6f90-..."
}
```

These timestamps are examples; real issuances use **Unix timestamps in seconds**. JWS only signs the content—it **does not encrypt the payload**: anyone holding the token can usually base64url-decode and read `sub`, `scope`, etc. Never place passwords, secrets, or unnecessary sensitive data in a JWT. If payload confidentiality is required, minimize claims or use an encryption mechanism such as JWE.

| Claim/Header | Check or Meaning |
|---|---|
| `iss` | Must exactly match the configured trusted issuer. |
| `aud` | Must contain `orders-api`; prevents tokens issued for API A from working on API B. |
| `exp`, `nbf` | Validity window; account for clock and small clock skew. |
| `iat` | Issued-at timestamp; can enforce max-age policies. |
| `sub` | Subject identifier; not per-object ownership. |
| `scope`/`scp` | Granted permission scope; claim naming and mapping must be agreed upon. |
| `client_id` | Application issued the token; does not replace audience checks. |
| `jti` | Optional token ID for auditing/denylists; does not revoke tokens by itself. |
| `kid` | Selects a key from a trusted JWKS set, never an arbitrary URL to fetch keys from. |
| `alg` | Accept only algorithms in the RS allowlist. |
| `typ` | Check token type per contract; `at+jwt` follows the RFC 9068 profile. |

Local verification flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant RS as orders-api
    C->>AS: Request access token
    AS-->>C: Signed JWT
    C->>RS: Authorization: Bearer JWT
    RS->>RS: Verify signature, iss, aud, exp, nbf
    RS->>RS: Check scope + owner/tenant
    RS-->>C: HTTP result
```

The RS should execute this pipeline:

1. Accept the Bearer token over HTTPS from the contracted location; bound header size and reject malformed tokens.
2. Verify only with configured algorithms (`RS256`/`ES256` by design) using public keys from a trusted issuer.
3. Verify exact `iss`, proper `aud` for the API, `exp` and `nbf`, and access-token type (`typ` or profile constraints); keep clock skew short.
4. Bind subject/client/tenant/scope per contract, then enforce business-layer authorization.

**Parsing/decoding is not signature verification.** An attacker can place `sub=admin` in an unsigned or improperly signed payload. Use claims only after verifying the signature and all token conditions.

### Keys, JWKS, and Key Rotation

With asymmetric signing, the AS holds the private signing key; the RS verifies with public keys fetched from a **pre-configured JWKS endpoint**. During rotation, the AS publishes the new public key, signs new tokens with the new `kid`, keeps the old key until old tokens expire as planned, and then removes the old key.

Never accept `alg=none`, and never fetch keys from `jku`/`x5u` or URLs supplied in a token header, preventing SSRF and key/algorithm confusion. Enforce timeouts and JWKS caching; handle newly appearing `kid` values, AS disconnections, and key compromise. If a private key is compromised, removing it from trusted JWKS or blocking it at the RS can immediately reject **all** unexpired JWTs signed with that key, so an emergency runbook is essential.

## 3. Opaque Tokens: The RS Queries the AS for Status

An opaque token is a string that the resource server **cannot interpret on its own to make permission decisions**. For example:

```text
Tkn_Yo5svZarzuTehJtkmpXXBnbtTBdRFE8F
```

If building an AS, use a CSPRNG to generate high-entropy random tokens and avoid sequential/predictable values. The AS can store references and state in a DB/cache; protect tokens like bearer passwords and consider storing hashes rather than raw values. External format is not absolute: a JWT can also be introspected, while an opaque token can reference rich internal data.

Typically, the RS uses **OAuth 2.0 Token Introspection (RFC 7662)**:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=Tkn_Yo5svZarzuTehJtkmpXXBnbtTBdRFE8F&token_type_hint=access_token
```

Example active response:

```json
{
  "active": true,
  "sub": "user-183",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["orders-api"],
  "iss": "https://id.example.test/",
  "exp": 1795000300,
  "token_type": "Bearer"
}
```

When a token is revoked/expired/cannot have details disclosed, the response may simply be:

```json
{"active": false}
```

**`active=true` is not enough for every resource server.** Under RFC 7662, fields such as `aud`/`iss` may be optional; both sides need a clear contract on whether tokens are already restricted to the right RS or whether the RS checks claims itself. Never infer "allowed to call every API" solely from `active`. The introspection endpoint requires TLS, resource-server authentication, access policies on token attributes, timeouts, and rate limits.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as orders-api
    participant AS as Authorization server
    C->>RS: Authorization: Bearer opaque
    RS->>AS: POST /introspect (RS authenticates)
    AS-->>RS: active, scope, sub, exp
    RS->>RS: Check audience/scope + owner/tenant
    RS-->>C: HTTP result
```

Introspection's strength is that the RS queries **centralized state** and can detect revoked tokens on the next check. In return, the RS depends on network connectivity, latency, and AS availability; caching responses delays revocation visibility. If the endpoint does not respond, the RS must never assume the token is still valid.

Distinguish three frequently confused operations:

- **Introspection (RFC 7662):** RS asks whether a token is active and what attributes it carries.
- **Revocation (RFC 7009):** an authorized party asks the AS to invalidate a token; this does not mean every RS immediately knows.
- **Logout/refresh token rotation:** terminates a session or the ability to request **new** access tokens; **existing** JWT access tokens can remain usable until `exp` without additional state checks.

## 4. Trade-Offs Between Models

| Criterion | Local JWT Verification at RS | Opaque + Introspection |
|---|---|---|
| Information | Claims live inside the signed token, decodable. | RS receives an uninterpretable string; AS returns permitted metadata. |
| Primary check | Signature, issuer/audience/time at RS. | Calling AS to check `active` and metadata. |
| Latency | Usually low; few AS calls once JWKS is cached. | Network round trip per check unless cached. |
| Access token revocation | Not immediate if checking signature alone; needs state or waiting for `exp`. | Can be fast after AS updates, though caching introduces delay. |
| AS outage | Can verify tokens with cached keys under policy. | Cannot verify tokens lacking a trusted cached result. |
| Operations | Key rotation, validators, denylist if needed. | AS SLA, RS authentication, timeouts, pools, cache, latency monitoring. |
| Scalability | Good for many APIs and high traffic. | AS must handle load or use controlled caching. |

Three common deployment patterns:

1. **Short-lived JWT, local verification:** chosen for high traffic and strong AS fault tolerance, accepting that a stolen token works until expiration.
2. **Opaque + introspection:** chosen when centralized validity control is required, with high AS SLA and acceptable network latency.
3. **JWT + denylist/session check:** RS verifies signature then checks `jti` or `session_version` in a state store; lowers auth latency at the cost of state storage, synchronization, and failure handling.

There is no universal TTL for all systems. A 5–15 minute TTL is only a reference example and must be sized to leak impact, revocation budgets, refresh capability, and user experience.

## 5. Revocation Is a Time Contract

Suppose at 10:00:00 an administrator locks an account, and the access token expires at 10:05:00. Once the AS records revocation, different RS architectures behave differently:

| Mechanism | Behavior After AS Revocation | Delay / Remaining Validity Window |
|---|---|---|
| JWT verifying signature and expiry only | Signature remains valid, `exp` not yet reached. | Can still be accepted until 10:05:00. |
| JWT + `jti` denylist | RS checks token ID against revocation store. | Depends on cache and event propagation. |
| JWT + `tokens_valid_after` or session version | RS checks user/session state. | Depends on when updated state reaches RS. |
| Opaque, introspecting every request | AS returns `active=false` after update. | Near AS processing time + round trip, if uncached. |
| Opaque caching `active=true` for 30s | RS may keep using stale cached result. | Up to ~30 seconds in worst case without invalidation. |
| Revoking refresh token | Blocks minting new access tokens via refresh. | Does not automatically invalidate existing access tokens. |

Define a **revocation budget** quantitatively, e.g., "99.9% of requests are rejected within 20 seconds of account lock while state checks are operational." Then choose TTLs, event invalidation, metrics, and tests accordingly. Saying "immediate revocation" is inaccurate whenever a positive cache still holds `active=true`.

If using a JWT denylist:

- Tokens must carry a trusted `jti` or session ID; the RS **verifies the JWT first**, then checks the denylist.
- Retain denylist entries at least until `exp` plus required leeway, avoiding unbounded storage.
- The state store must replicate/sync across instances; require fail-closed behavior on sensitive endpoints if state cannot be checked.
- Revoking all tokens of a user can use `session_version` or `tokens_valid_after`, accounting for races, caching, and in-flight sessions.

When caching introspection results, positive-cache TTLs must be capped by **token expiration** and the **revocation budget**. Cache keys must not leak bearer tokens; use a keyed HMAC fingerprint partitioned by client/RS and policy. Negative-cache TTLs should be short, and **never mistake timeouts/`5xx` for `active=false`**. During AS outages, fail closed rather than assuming access remains valid.

**"Log out all devices" example:** invalidating refresh tokens stops new token issuance, yet three already-issued JWT access tokens can still work. Stopping them early requires session-state checks/denylists or switching to introspection. The actual revocation window across instances must be published and measured.

## 6. HTTP: When to Return 401, 403, and 404

RFC 6750 specifies bearer tokens and challenges. When credentials are missing or a token is invalid/expired/revoked, return **401 Unauthorized**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401
}
```

When a request lacks credentials altogether, the challenge may contain only `Bearer realm="orders"` without `error`. When a token is valid but lacks scope, return **403 Forbidden**, for example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.read"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Insufficient permissions",
  "status": 403
}
```

To avoid disclosing whether an order exists to callers outside the tenant, an API may consistently return **404 Not Found** for object-level authorization failures. An unresponsive AS is a **system outage**, not a revoked token; however, never return protected data when token verification cannot be completed. Never return `200` with JSON `{"authenticated":false}` for a failure on an authenticated endpoint.

## 7. Java/Spring: Configuring JWT or Opaque Verification

Examples assume Spring Boot 3.x / Spring Security 6.x with `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`. The configurations below are **two mutually exclusive deployment options** for the same API; pick the one matching your AS.

### 7.1. JWT: Restricting Algorithm, Issuer, and Audience

```yaml
# application.yml
security:
  jwt:
    issuer: https://id.example.test/
    jwk-set-uri: https://id.example.test/.well-known/jwks.json
    audience: orders-api
```

```java
package example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurity {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        return http
            // Applies only to stateless APIs using Bearer in headers,
            // without browser-attached authentication cookies.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/v1/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.jwk-set-uri}") String jwkSetUri,
            @Value("${security.jwt.audience}") String audience) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwkSetUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error(
                    "invalid_token", "Invalid audience", null));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(issuer),
            audienceValidator));
        return decoder;
    }
}
```

This fetches public keys from the configured JWKS URL, restricts to `RS256`, and validates issuer and timestamps using the default issuer validator; the `aud` validator prevents cross-API token misuse. Spring Security normally maps `scope` or `scp` into authorities prefixed with `SCOPE_`. If the AS uses a different claim, configure `JwtAuthenticationConverter` explicitly. Under RFC 9068, additionally validate `typ` and required profile claims (such as `client_id`); this sample does not enforce every RFC 9068 constraint.

**Distinguishing token profiles:** the configuration above validates generic JWT access tokens with header `typ=JWT`. If the AS follows the OAuth 2.0 JWT Access Token Profile RFC 9068 (`typ=at+jwt`), configure token-type validation and required profile claims. Example with Spring Security **6.5+** and one allowed client `shop-web`:

```java
NimbusJwtDecoder atDecoder = NimbusJwtDecoder.withJwkSetUri(jwkSetUri)
    .jwsAlgorithm(SignatureAlgorithm.RS256)
    .validateTypes(false)
    .build();
atDecoder.setJwtValidator(JwtValidators.createAtJwtValidator()
    .issuer(issuer)
    .audience(audience)
    .clientId("shop-web")
    .build());
```

When multiple clients are valid, design the `client_id` validator per real policy rather than hardcoding a single ID; verify API compatibility with your Spring version. Using `validateTypes(false)` without adding an appropriate token-type validator widens the set of accepted JWTs unintentionally.

Disabling CSRF applies only to stateless APIs that do not rely on auto-sent cookies; if an application authenticates via browser sessions/cookies, analyze and enforce appropriate CSRF protection.

### 7.2. Object-Level Authorization: Preventing IDOR/BOLA

`orders.read` only grants permission to **attempt** reading orders. The service layer must verify against actual data:

```java
@GetMapping("/v1/orders/{id}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable String id,
        @AuthenticationPrincipal Jwt jwt) {

    Order order = orderService.getById(id);
    String subject = jwt.getSubject();
    String tenant = jwt.getClaimAsString("tenant_id");

    if (!order.getTenantId().equals(tenant)
            || !order.getOwnerSubject().equals(subject)) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return ResponseEntity.ok(orderMapper.toDto(order));
}
```

This snippet illustrates policy only and needs Spring MVC imports plus real entities/services. In production, prefer scoping queries by `orderId`, `tenantId`, and `subject` in the service/repository to ensure object-level authorization across all endpoints. Never use an untrusted `tenant` from query/path in place of verified claims, and never trust a client-supplied `ownerSubject`.

### 7.3. Opaque: Introspection with Spring Security

For opaque-token deployments, replace the JWT configuration with:

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: orders-api-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

```java
@Bean
SecurityFilterChain opaqueApiFilterChain(HttpSecurity http) throws Exception {
    return http
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/health").permitAll()
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth ->
            oauth.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

This **replaces** the JWT `apiFilterChain`; do not register two beans with overlapping matchers. Spring uses the configured introspection URI and credentials to build an `OpaqueTokenIntrospector`. Secrets must come from a secret manager/environment variable. Add audience/issuer/token-type validation if the AS does not bind tokens to the right RS; wrap a custom `OpaqueTokenIntrospector` or update the AS contract. Configure connect/read timeouts, connection pools, bounded retries, and fail-closed behavior when introspection errors; do not treat an AS outage as a revoked token.

## 8. Common Security Mistakes

| Risk | Cause | Defense |
|---|---|---|
| Token substitution | Valid token issued for a different API. | Validate issuer, audience, and access-token type. |
| Algorithm/key confusion | Blindly trusting `alg`, `jku`, `kid` headers. | Algorithm allowlist, pre-configured JWKS, never fetch URLs from tokens. |
| Token replay | Stolen bearer token reused. | HTTPS, appropriate TTL, protected client storage; consider DPoP/mTLS if needed. |
| JWT claim exposure | Mistaking base64url for encryption. | Limit sensitive data; consider JWE when required. |
| Token leakage in logs | Logging `Authorization` or URLs containing `access_token`. | Redact headers, keep tokens out of queries, never put tokens in metrics. |
| Introspection abuse | AS exposes token status to unknown clients. | RS authentication, endpoint authorization, attribute limits, rate limiting. |
| Excessive cache lifetime | `active=true` persists after revocation. | Cap TTL by revocation budget, use invalidation, test multi-instance. |
| Fail-open | AS or denylist fails and RS allows access by default. | Deny access when unverified, alert, and follow incident runbooks. |
| IDOR/BOLA | Checking only scope before returning object by ID. | Check owner/tenant/role in service or repository. |
| Browser threats | XSS stealing tokens, CSRF with auth cookies. | XSS mitigation, CSP, CSRF for cookies; choose storage per threat model. |

Never log raw access tokens, refresh tokens, client secrets, private keys, or full sensitive introspection responses. Log request IDs, error categories, redacted/shortened issuer, and latency; if token correlation is needed for debugging, use a controlled HMAC fingerprint without exposing the key. DPoP or mTLS-bound access tokens reduce replay risk but require the RS to verify the proof/`cnf` binding; merely accepting a DPoP header without verification adds no security.

## 9. Testing Across the Right Security Boundaries

Separate **policy/controller tests** from **decoder/introspection verification tests**. With `spring-security-test`, MockMvc can mock `Authentication`:

```java
// In a MockMvc test with an order fixture owned by the test subject.
mockMvc.perform(get("/v1/orders/ord-482")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

`with(jwt())` supplies a mock authentication and **does not verify a real signature**; it does not prove keys/JWKS/issuer/audience are configured properly. For JWT integration tests, sign tokens with a test private key, serve public keys via a test JWKS endpoint, and send real tokens over HTTP. For opaque tokens, mock the HTTP introspection endpoint and verify responses are actually processed.

| Test | Expected |
|---|---|
| No Bearer token sent | `401` + `WWW-Authenticate: Bearer`. |
| One-byte modified JWT or wrong signature | `401`, business service never invoked. |
| Valid JWT signature but wrong `iss` or `aud` | `401`. |
| `exp` in the past, `nbf` in the future | `401` respecting configured clock skew. |
| Disallowed `alg`, `kid` missing from JWKS | `401`, no requests to unknown URLs. |
| ID token mistakenly sent as access token | Rejected via audience/type/profile checks. |
| Valid token missing `orders.read` | `403` + `insufficient_scope` when appropriate. |
| Valid scope, wrong owner/tenant | `403` or `404` per policy; no data leaked. |
| Opaque `active=false` | `401`. |
| Opaque `active=true` with mismatching scope/audience | Rejected. |
| AS introspection timeout/`5xx` | Fail closed, separate AS error metric. |
| Token revocation with cache/multi-instance | Rejected within committed window. |
| JWKS rotation/key compromise | Accepts valid keys per plan; rejects untrusted keys. |

Manual HTTP testing with a **test** token:

```bash
curl -i 'https://api.example.test/v1/orders/ord-482' \
  -H 'Authorization: Bearer <test-access-token>' \
  -H 'Accept: application/json'
```

In operations, monitor `p95/p99` introspection latency, timeout rate, `401` invalid-token rate, `403` policy-deny rate, revocation lag, and cache hit ratio. Never use raw tokens as metric labels (secret leakage and high cardinality).

**Chaos/failure tests:** break introspection; rotate client secrets; force timeouts; have AS return `5xx`; expire cached old JWKS; issue tokens with a new `kid`; delay a revocation event to one instance. Results must prove the system never permits requests without valid verification, while distinguishing security denials from availability errors.

## 10. Practice Exercises

**Exercise 1 — Architecture Selection.** A commerce system has a high-read `catalog-api` and an `orders-api` holding personal data. Design issuers, audiences, scopes, TTLs, owner/tenant checks, and account-lock revocation policies. Choose local JWT, opaque introspection, or stateful JWT for each API, explaining performance/availability/revocation trade-offs.

**Exercise 2 — Spot the Logic Flaws.** A developer base64-decodes a JWT to extract `sub`, checks `scope=orders.read`, and queries `Order` by ID. List at least five flaws; write pseudocode covering signature verification, algorithm allowlist, issuer, audience, timestamps, type, and object authorization.

**Exercise 3 — Calculating Revocation Time.** An opaque token lives 10 minutes with a 45-second `active=true` cache. The token is revoked 20 seconds after issuance; the RS had just cached a positive result moments earlier. Roughly how much longer might the token still be accepted without invalidation? Adjust the TTL to meet a 10-second revocation target and state assumptions about AS/clocks/events. For a stateless JWT, explain why the access token can still remain usable until `exp`.

**Exercise 4 — Writing Spring Integration Tests.** Test JWTs with wrong `aud`, bad signature, expired timestamp, missing scope, cross-tenant access, opaque `active=false`, AS timeout, and JWKS rotation. Specify which tests can use `jwt()` mock Authentication and which must go through a real JWT decoder or HTTP introspection.

**Self-check questions:** Why can a validly signed JWT still be rejected? Why is revoking a refresh token insufficient to stop an existing JWT access token? Does `active=true` allow reading every order? How does caching affect a "revoked within 5 seconds" promise? Why does `with(jwt())` fail to verify signatures?

A complete design must explain **trust paths**, **audience/scope**, **per-resource permissions**, **quantitative revocation budgets**, and **behavior when the AS/state store fails**.

## 11. Conclusion and References

Local JWT verification reduces AS dependency, but requires careful key/signature/claim management and lacks immediate revocation when used alone. Opaque tokens + introspection enable centralized state checks, at the cost of AS dependency and caching trade-offs. Regardless of choice, always separate **token authentication** from **per-resource authorization**, and test auth-infrastructure failure modes.

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
