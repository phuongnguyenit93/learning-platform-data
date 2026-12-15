# Token Validation at the Resource Server

An API receives a `GET /orders/42` request with the `Authorization: Bearer eyJ...` header. The string looks like a JWT and the payload contains `scope: orders.read`, but that is **not yet proof of authorized access**. The resource server needs to prove that the token comes from a trusted issuer, is intended for this specific API, is still valid, and matches its intended purpose. **Only after validation succeeds** may the verified claims be used to decide permissions on the resource.

This lesson belongs to the **Token validation** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The focus is on the verification flow for **JWT and opaque access tokens** at the resource server in OAuth 2.0/OIDC: trust anchors, signatures/JWKS, introspection, claims, audience, scope, token type, expiration, revocation, protection against stolen/replayed tokens, and implementation with Spring Security.

## 1. Who is the resource server and what is it responsible for?

In OAuth 2.0, the relevant roles are:

- **Authorization Server (AS):** issues access tokens and manages the information required to inspect/verify tokens.
- **Client:** obtains a token under a valid grant and presents the token when accessing resources.
- **Resource Server (RS):** the API hosting protected resources; verifies access tokens and enforces access policies.
- **Resource owner / end user:** the entity with authority over the resource, if the corresponding flow involves a user.

OpenID Connect (OIDC) also defines an **ID token** for the client to verify the login result. An ID token **does not replace an access token** when calling API resources; a refresh token is used to request new access tokens from the AS, not as a credential for the RS.

```mermaid
flowchart LR
    U[User] --> C[OAuth Client]
    C -->|OAuth 2.0 / OIDC Flow| AS[Authorization Server]
    AS -->|Issues access token| C
    C -->|Sends token| RS[Orders Resource Server]
    RS --> V{Verify token}
    V -->|Invalid| E[401 / Reject]
    V -->|Valid| P{Check resource permissions}
    P -->|Insufficient permissions| F[403 or 404]
    P -->|Permitted| R[Return data / Execute operation]
```

An RS performs two distinct groups of tasks:

1. **Token validation:** identify an accepted credential, verify the issuer, integrity/status, expiration, token type, and audience; establish a trusted principal.
2. **Authorization:** based on the verified principal and permission details, check scope, role, tenant, owner, quotas, object state, and business conditions.

For example: a token with `aud=orders-api` and `scope=orders.read` may be valid, yet the subject is not allowed to view orders belonging to another tenant. Validation **PASS** does not automatically make authorization **PERMIT**.

## 2. Trust anchor: determining who is allowed to issue tokens

The RS cannot expand its issuer list based on data supplied by the caller. It must start from a **preconfigured trust contract**:

```yaml
resource_server: "orders-api"
trusted_issuer: "https://id.example.test"
expected_audience: "orders-api"
accepted_token_format: "jwt"
allowed_signing_algorithms: ["RS256"]
required_scope_for_read: "orders.read"
clock_skew_seconds: 30
```

This is an **illustrative** schema, not a Spring Security configuration that can be used verbatim. In a real system, you must explicitly define allowed issuers, JWKS/discovery or introspection endpoints, token profile, audience, algorithms, multi-issuer handling, clock skew, and required permissions.

**Why must the issuer be pinned?** An attacker can craft a JWT with:

```json
{
  "iss": "https://attacker.example.test",
  "aud": "orders-api",
  "sub": "admin",
  "scope": "orders.admin"
}
```

If the RS automatically fetches JWKS for any `iss` in the token and treats that key as trusted, the attacker simply signs the token with their own key. **A valid signature under the key of an unapproved issuer does not make the token trustworthy.**

A proper trust chain starts from **approved issuer → verified metadata discovery/JWKS or introspection endpoint → token validation → RS policy**. TLS protects the connection to a domain name, but it does not automatically turn a new issuer into an issuer that the API is allowed to accept.

## 3. Receiving credentials and identifying token type

Common Bearer request:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
Accept: application/json
```

In the example, the token string is a **placeholder**, not a real token. The resource server must limit header size, validate syntax, reject requests with conflicting credential transmission methods, and handle duplicate headers according to server/framework rules.

| Token type | Purpose | Should RS accept it as an access token? |
|---|---|---|
| **JWT access token** | Grants access to a resource server within the authorized scope. | Yes, if the RS supports the JWT profile and the token passes full validation. |
| **Opaque access token** | Credential referencing state/token metadata managed by the AS. | Yes, if the RS uses a trusted status-verification mechanism. |
| **OIDC ID token** | Reports identity authentication outcome to the client. | **No.** This token is intended for the client and usually has the client ID as its audience. |
| **Refresh token** | Used at the AS token endpoint to obtain a new access token. | **No.** Must not be used in place of an access token. |

A string with three dot-separated segments is not automatically a valid access token. JWS, JWE, JWTs for other purposes, and opaque tokens must be processed according to the **profile agreed upon by the AS and RS**. If the RS supports multiple formats, each validation branch must satisfy the same policy; do not "treat a JWT that fails verification as opaque and let it pass" without another verification mechanism.

Bearer tokens should be transmitted via the `Authorization` header over TLS, avoiding placing tokens in URL queries or logs. Do not allow a client claiming "I am already logged in" to substitute for presenting an access token.

## 4. The JWT branch: validation is not decoding

With JWS Compact Serialization, a JWT typically has the form:

```text
base64url(protected_header).base64url(payload).base64url(signature)
```

The payload can be read without a signing key, because **Base64URL is not confidential encryption**. A JWT may also be encrypted as a JWE; decryption and verification must follow the token profile, without writing simplistic custom parsers and cryptography.

Illustrative header and payload:

```json
{
  "alg": "RS256",
  "kid": "signing-2026-11",
  "typ": "at+jwt"
}
```

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410900
}
```

For JWT access tokens under **RFC 9068**, the `typ` header helps distinguish JWT access tokens from JWTs intended for other purposes. Validators need to check `typ` and the profile accurately according to the standard and AS contract; do not assume every JWT from an issuer is usable at the API.

### Conditions that must be verified

| Category | Required checks | Errors that must be handled by rejection |
|---|---|---|
| Structure/format | JWS/JWE syntax, size, JSON, and claim types. | Malformed token, invalid data types. |
| Algorithm | `alg` is in the allowlist and matches key type and profile. | `none`, unknown algorithm, algorithm confusion. |
| Key source | Key is in the JWKS/source bound to an approved issuer. | Key from arbitrary `jku`/`x5u` or unknown issuer. |
| Integrity | JOSE signature is successfully verified by the library. | Invalid signature, tampered payload/header. |
| Issuer | `iss` matches the trusted issuer exactly. | Token from another issuer. |
| Token type | Token matches the access-token profile; not an ID token or JWT for another purpose. | Token substitution/confusion. |
| Validity window | `exp`, `nbf` when present, `iat` and age limit if required by profile/policy. | Expired token, not yet valid, or older than allowed. |
| Audience | `aud` contains the exact permitted RS identifier. | Token for another API. |
| Token-granted permissions | Scope/roles per trusted profile, properly mapped. | Valid token but insufficient permissions for the operation. |

The table describes logical conditions; libraries are not required to check them in the exact row order. Under general JWT rules, some claims may be optional; **the RS must enforce the mandatory requirements of the supported access-token profile** and never assume that missing an important claim is safe.

### Controlling algorithms, `kid`, and JWKS

- `alg` is information in the JWT header **supplied by the sender**, not a command for the RS to pick any arbitrary algorithm. The RS needs a configured allowlist.
- `kid` is a **key-selection identifier** within an already trusted key set; it does not prove which issuer a key belongs to.
- Do not automatically fetch URLs from `jku` or `x5u` in a JWT without a strict allowlist policy; this carries SSRF/key-substitution risks.
- Do not improperly mix symmetric HMAC keys and asymmetric RSA/EC keys; let the JOSE library validate matching key types/algorithms.
- A JWKS may contain multiple public keys during rotation. Upon encountering an unknown `kid`, the RS may perform a rate-limited JWKS refresh from the **verified source**, but must never skip signature verification.

A valid signature only has meaning when **the verification key comes from the right trust anchor** and the token passes all remaining conditions.

## 5. Time claims: `exp`, `nbf`, `iat`, and clock skew

JWT uses **NumericDate**: the number of seconds since the Unix epoch, not milliseconds. For example, `iat=1795410000` and `exp=1795410900` represent a 900-second (15-minute) span, not proof that the token is still valid at all times.

| Claim | Meaning | Rule |
|---|---|---|
| `exp` | Expiration time. | Must not be accepted at or after expiration, accounting for small tolerance if specified. |
| `nbf` | Not valid before this time. | Reject before the effective time, minus any small allowed skew. |
| `iat` | Issued-at time. | Can check time consistency and token age limits per policy. |

A general JWT might not carry all of the claims above, but access-token profiles and RSs usually **require a finite lifetime**. For RFC 9068 JWT access tokens, follow the mandatory claims of the profile.

*Clock skew* is a small tolerance to accommodate clock drift between AS and RS, **not a way to arbitrarily extend token lifetime**. Setting skew to many minutes or hours allows tokens to keep being used long after they should have expired. The RS must synchronize its clocks and log related errors.

Test cases should include: `exp` equal to now, `nbf` in the future, NumericDate with wrong type (string instead of number), unreasonable `iat`, excessively long-lived tokens, and cached stale results past `exp`. Do not use a client-supplied timestamp as a trusted time source for validation.

## 6. Audience and scope: two independent checks

Suppose the orders API has `expected_audience=orders-api` and `GET /orders/{id}` requires `orders.read`.

| Audience | Scope | Result |
|---|---|---|
| `orders-api` | `orders.read` | Passes audience/scope; still must check record-level permissions. |
| `payments-api` | `orders.read` | Rejected for wrong audience, even with identical scope. |
| `orders-api` | `orders.write` | Token may be valid, but lacks read scope. |
| `["orders-api", "reports-api"]` | `orders.read` | Depends on multi-audience contract; acceptable when RS audience is present. |
| `orders-api-v2` | `orders.read` | Does not match `orders-api` exactly. |

**Audience** identifies the intended recipient of the token, while **scope** identifies the granted permissions. `aud` in a JWT can be a string or an array of strings; the RS performs exact value matching and may enforce a "must contain target audience" or "single audience only" policy if agreed upon by AS and RS.

Scope is typically a set of atomic values. Under the RFC 9068 profile, `scope` is represented as a space-delimited string. Some issuers use `scp` under their own schema. The RS must understand the profile properly; do not use `String.contains("orders.read")` because `orders.read-all` could be mistaken for `orders.read`.

**Scope does not replace object-level permissions:** a token with `orders.read` where the user does not own the order or is not authorized in that tenant must still be rejected. Nor can `azp` or `client_id` substitute for the resource server's `aud` if policy requires a dedicated audience.

## 7. The opaque branch: verification via trusted introspection

An **opaque access token** is typically a random identifier pointing to server-side management data at the authorization server, containing no payload that the RS can decode on its own. The RS can call **OAuth 2.0 Token Introspection** (RFC 7662) to check the token.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Token Store
    C->>RS: GET /orders/42 + opaque access token
    RS->>AS: Introspection over TLS, RS authenticates to AS
    AS->>DB: Look up token, expiry, revocation, grant
    DB-->>AS: Status and metadata
    AS-->>RS: active + permitted metadata
    RS->>RS: Verify active, aud, scope, and principal
    RS->>RS: Verify tenant/owner
    RS-->>C: Permit or deny
```

Example introspection request with **placeholder** information:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RS_CREDENTIAL_EXAMPLE>

token=OPAQUE_TOKEN_EXAMPLE&token_type_hint=access_token
```

The AS may use Basic, mTLS, or another RS authentication method per the contract; there is no requirement that every AS uses Basic. `token_type_hint` is only a hint, not a substitute for token type verification.

Protected response over a trusted connection:

```json
{
  "active": true,
  "client_id": "orders-web",
  "token_type": "Bearer",
  "sub": "user-123",
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

Or:

```json
{
  "active": false
}
```

**An HTTP 200 from the introspection endpoint does not mean the token is valid**; the RS must check `active`. At the same time, `active=true` **does not automatically grant permission**. The RS must check the mandatory attributes in the contract: audience, scope, token type, expiration, and data needed for access control. Many fields are optional in RFC 7662; **if mandatory evidence is missing, reject**, rather than inferring audience from client ID or scope.

The introspection endpoint must be obtained from the trusted AS configuration/metadata and protected with TLS, RS authentication, and lookup authorization. Do not call an endpoint supplied by the client or trust an introspection response from an unapproved source.

## 8. Comparing the JWT and opaque branches in practice

| Factor | JWT access token | Opaque access token |
|---|---|---|
| Validation basis | Issuer signature/key + claims. | Status/metadata from trusted AS. |
| Per-request AS dependency | May not be needed after valid JWKS caching. | Usually requires introspection or trusted cache/lookup. |
| Audience and scope | Obtained from verified payload. | Obtained from trusted introspection/metadata. |
| Early revocation capability | Requires denylist, introspection, or additional mechanism. | Status can be updated at AS; caching delays detection. |
| Operations | JWKS rotation, algorithms, time, profile. | Introspection availability, caller auth, load, caching. |
| Replay when token leaks | Bearer JWT can still be reused. | Bearer opaque token can still be reused. |

Neither format can be claimed "absolutely secure." Both require **a trusted source, recipient restrictions, permission boundaries, token lifecycle management, revocation strategy, and theft/replay defenses**.

## 9. Validation differs from authorization: both are required

Take an access token with `sub=user-an`, `aud=orders-api`, and `scope=orders.read`. At `GET /orders/42`, the questions are:

1. Is the token valid for this API? **Validation** checks issuer, signature/introspection, expiration, audience, and token type.
2. Does the token have the scope required by the endpoint? **Operation-level authorization** checks `orders.read`.
3. Is user An allowed to view **order 42**? **Data-level authorization** checks tenant, owner, delegation relationships, and state.
4. Does the operation actually succeed once permitted? This is the **business outcome**, distinct from validation/authorization decisions.

```mermaid
flowchart TD
    A[Request arrives at resource server] --> B{Correct credential type and valid format?}
    B -- No --> E[401 Unauthorized]
    B -- Yes --> C{issuer / signature or active / time / aud valid?}
    C -- No --> E
    C -- Yes --> P[Verified principal]
    P --> D{Required scope / role present?}
    D -- No --> F[403 Forbidden]
    D -- Yes --> G{Authorized for resource / tenant?}
    G -- No --> F
    G -- Yes --> H[Execute request]
```

This is a conceptual flow, not a mandatory internal validation order for libraries. For APIs that intentionally hide unauthorized resources, `404` is sometimes appropriate instead of `403`. Whichever code is chosen, data **must not be returned or modified** when policy denies access.

## 10. Spring Security: JWT verification and audience checking

With Spring Security OAuth2 Resource Server, `JwtDecoder` verifies the JWT and `SecurityFilterChain` enforces route policy. Java example for Spring Security 6.x:

```java
@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String expectedAudience = "orders-api";

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            boolean accepted = jwt.getAudience() != null
                    && jwt.getAudience().contains(expectedAudience);
            return accepted
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error("invalid_token",
                            "Invalid audience", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

This is an **illustrative sample**, omitting `import` statements and supporting dependencies. Issuer/audience should come from protected configuration for real environments. Beyond issuer, expiration, and audience, **token type, algorithm, key, and access-token profile checks** appropriate to the system must be enforced. Do not assume that configuring `issuer-uri` or this decoder example covers all of RFC 9068 across every library version.

Spring Security typically maps `scope`/`scp` to `GrantedAuthority` with the `SCOPE_` prefix; `hasAuthority("SCOPE_orders.read")` is a Spring convention, not a mandatory scope name in OAuth 2.0.

### Data permission check in the service

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getOrder(UUID id, JwtAuthenticationToken auth) {
        String subject = auth.getToken().getSubject();
        return repository.findVisibleByIdAndSubject(id, subject)
            .map(OrderView::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

This snippet is illustrative based on a hypothetical `OrderRepository`/`OrderView` and is **not a sufficient implementation for multi-issuer/multi-tenant systems**. In real systems, you must bind the principal together with its issuer or internal identity, tenant, groups, and corresponding business conditions within the query itself or policy engine.

## 11. Spring Security: opaque token verification

For opaque tokens, the resource server can be configured to call a trusted introspection endpoint:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: "https://id.example.test/oauth2/introspect"
          client-id: "INTROSPECTION_CLIENT_ID_FROM_SECRET_MANAGER"
          client-secret: "INTROSPECTION_CLIENT_SECRET_FROM_SECRET_MANAGER"
```

The two `FROM_SECRET_MANAGER` strings are **placeholders**, not real credentials, and client secrets must never be hardcoded in production config files. Use a secret management system and restrict the RS's permissions for introspection.

SecurityFilterChain for the **opaque alternative to JWT**:

```java
@Bean
SecurityFilterChain opaqueSecurity(HttpSecurity http)
        throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().denyAll()
    );
    http.oauth2ResourceServer(oauth2 ->
        oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

This is an **alternative** to the JWT configuration in section 10, not a requirement to register two overlapping filter chains simultaneously. If an RS accepts both JWT and opaque tokens, it must clearly specify the validator selection path and filter chain ordering.

**Default introspection configuration does not guarantee all audience/type/business claims are verified.** If the API requires `aud=orders-api` and token type verification, you must add metadata verification logic from the AS—for example by wrapping `OpaqueTokenIntrospector`—or use an informed authorization policy/manager. Do not assume `active=true` is enough.

## 12. 401, 403, and validation errors

| Situation | Typical response | Meaning |
|---|---|---|
| No token on an authenticated route | `401 Unauthorized` | Missing credential. |
| JWT with invalid signature/issuer/audience/token type/expired | `401 Unauthorized` | Credential not accepted. |
| Opaque introspection returns `active=false` | `401 Unauthorized` | Token is considered invalid. |
| Valid token but missing scope | `403 Forbidden` | Authenticated principal lacks operation scope. |
| Valid token, sufficient scope, wrong tenant/owner | `403` or `404` | Not authorized for the object. |
| Malformed Bearer request | May be `400 Bad Request` | `invalid_request` per RFC 6750 when appropriate. |

Example of a rejected bearer token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example of a valid token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
```

If no token was provided, the challenge should normally omit `invalid_token` because there was no token to inspect. Avoid exposing raw tokens, secrets, policy structure, or detailed causes that could aid attackers in HTTP responses.

## 13. Revocation, caching, and key rotation

### Self-contained JWT

- The RS can verify locally using trusted JWKS. When the AS **revokes permissions** or a token, the RS does not automatically know if it only checks signature and `exp`.
- Short-lived access tokens, denylists, introspection, or additional session state can be used if rapid revocation is required.
- JWKS requires a cache/refresh mechanism during **key rotation**; an unknown `kid` can trigger a rate-limited refresh from a trusted endpoint, but signature verification must never be skipped.
- When an issuing private key is compromised, the affected key must be removed from the trust set and old tokens handled, even at the cost of rejecting valid unexpired tokens.

### Opaque and introspection

- The AS can mark a token as inactive. The RS detects this on the **next status check**, though caching `active=true` delays revocation detection.
- Cache TTL must not exceed the token's remaining lifetime and must match the acceptable revocation latency.
- When introspection times out or the AS is unavailable, **do not assume `active=true`**. Use an unexpired verified cache entry if allowed or reject according to defined policy.
- Timeouts, bounded rate limits/retries, AS error metrics, auditing, and cache monitoring are needed to avoid overload or single points of failure.

Refresh token rotation and refresh token revocation help control issuance of new access tokens, but **do not automatically invalidate all previously issued JWT access tokens immediately**. Resource permissions may have changed while the JWT has not yet expired; sensitive operations should check current policy.

## 14. A stolen Bearer token can still pass validation

A Bearer token is a credential that any holder can present to gain access. If an attacker steals an unexpired token and sends it to the right audience, signature/issuer/time checks can all **PASS**. Validation does not prove the caller using the token is the legitimate account owner.

Combined countermeasures:

1. HTTPS/TLS; never pass tokens in URLs or record tokens in logs/traces/crash reports.
2. Protect token storage: BFF or `HttpOnly`, `Secure`, `SameSite` session cookies with CSRF defense in suitable web architectures; native apps should use OS secure storage.
3. Short-lived access tokens with minimal scope and audience; verify owner/tenant at the API.
4. Sender-constrained tokens where appropriate: **DPoP** (RFC 9449) or **mTLS-bound access tokens** (RFC 8705).
5. Anomaly monitoring, revocation mechanisms, and session/grant locking policies.

With DPoP, the RS must verify the proof for the request method/URL, proof signature, timestamp, `jti` replay protection, `ath` binding to the access token, and `cnf.jkt` key binding; plus `nonce` if policy requires. With mTLS, the RS verifies the sender's certificate matches the thumbprint bound in the token/metadata. **Do not treat a bound token like an ordinary bearer token and ignore the proof/certificate.** If TLS termination occurs at a gateway, only trust certificate info forwarded over a protected internal channel, not self-asserted headers from the public Internet.

## 15. Dangerous design flaws

| Flaw | Consequence | Prevention |
|---|---|---|
| Decoding JWT and trusting `sub`/`scope` before signature check. | Attacker crafts arbitrary claims. | Only use principal after token validation. |
| Accepting any `iss` that serves JWKS over HTTPS. | Trusts attacker-created issuer. | Issuer allowlist and keys bound to issuer. |
| Using `kid`/`jku` to fetch keys arbitrarily. | Key substitution, SSRF. | Only use JWKS from approved sources. |
| Allowing `alg=none` or improper algorithm switching. | Algorithm confusion and forgery. | Algorithm/key type allowlist and trusted JOSE library. |
| Skipping `aud` check. | Token meant for payments API used at orders API. | Mandatory audience per RS contract. |
| Accepting ID token/refresh token as access token. | Token substitution, misuse. | Token type/profile validation. |
| Checking `scope` via substring match. | Confuses `orders.read` and `orders.read-all`. | Parse and match scopes exactly. |
| Treating opaque `active=true` as sufficient. | Accepts tokens with wrong audience or missing permissions. | Verify metadata and business permissions. |
| Allowing access when introspection fails. | Fail-open during security outage. | Fail closed or unexpired verified cache. |
| Token leaked via logging. | Credential replay from log store. | Redact headers/tokens; audit with reason codes. |
| Trusting any `X-User` header because gateway authenticates. | Principal spoofing if bypassing gateway. | Protect internal network/channel and restrict trusted header sources. |

## 16. Resource server test matrix

A good test suite needs unit tests for authorization **and** integration tests for the real validator. Assume `orders-api` trusts `https://id.example.test`, audience `orders-api`, and GET scope `orders.read`.

| ID | Scenario | Expected |
|---|---|---|
| V01 | Properly signed JWT, valid issuer/aud/time, sufficient scope, matching owner. | Permit. |
| V02 | JWT payload has right scope but invalid signature. | `401`, do not trust claims. |
| V03 | Token signed by unknown issuer, same audience. | Reject. |
| V04 | `alg=none` or algorithm outside allowlist. | Reject. |
| V05 | Header `jku` points to out-of-policy server. | Do not fetch arbitrary key; reject if unverifiable. |
| V06 | `exp` in the past or `nbf` too far in the future. | Reject. |
| V07 | `aud=payments-api`. | Reject at `orders-api`. |
| V08 | `aud=["orders-api","reports-api"]`. | Per agreed multi-audience policy. |
| V09 | ID token or JWT with wrong token profile sent to API. | Reject. |
| V10 | Token has right audience but lacks `orders.read`. | `403` if token is valid. |
| V11 | Has `orders.read-all`, endpoint requires `orders.read`. | No automatic substring match. |
| V12 | Sufficient scope but order belongs to different tenant. | `403`/`404` per policy. |
| V13 | Opaque introspection `active=false`. | Reject. |
| V14 | Opaque `active=true` but wrong audience. | Reject. |
| V15 | Introspection omits mandatory metadata. | Reject if no other trusted basis exists. |
| V16 | AS unreachable or JWKS timeout. | Do not fail-open. |
| V17 | JWKS rotation introduces new `kid`. | Update keys only from trusted issuer with rate limits. |
| V18 | Client credentials calling a user-only endpoint. | Reject if policy requires a user principal. |
| V19 | DPoP-bound token missing proof or proof with wrong key. | Reject. |
| V20 | Valid Bearer token replayed from another machine. | Demonstrates bearer validation limits; test additional detection/protection layers. |
| V21 | Malformed or duplicate `Authorization` header. | Do not accept ambiguous credential. |
| V22 | Route missing authorization policy. | Default deny. |

**Note on Spring Security Test:** the `jwt()` helper can create mock authentication to test route/method security, **but does not prove real JWT signature verification works**. Integration tests through a real decoder with test-environment issuer/JWKS and private keys, alongside trusted mock introspection for the opaque branch, are required. Never use production signing keys to generate test fixtures.

In audit logs, record only trace/request ID, endpoint, error codes such as `INVALID_SIGNATURE`/`EXPIRED_TOKEN`/`AUDIENCE_MISMATCH`/`INSUFFICIENT_SCOPE`, the **verified** issuer/principal, and the final outcome. **Do not log raw access tokens, refresh tokens, ID tokens, or unverified claims as confirmed identities.**

## 17. Combined scenario

Suppose An is issued an unexpired JWT access token with `iss=https://id.example.test`, `aud=orders-api`, and `scope=orders.read`. The signature is verified using the trusted issuer's key.

1. **An reads An's order:** validation PASS, scope PASS, owner PASS → permit.
2. **An reads Bình's order:** validation PASS, scope PASS, owner FAIL → deny.
3. **An approves an order:** validation PASS, missing `orders.approve` → deny (typically `403`).
4. **Client sends this token to the payments API:** wrong audience → reject despite valid signature.
5. **Client sends an OIDC ID token to the orders API:** wrong token type/recipient → reject.
6. **An's read permission is revoked before the JWT expires:** local validation may still PASS until `exp`; outcome depends on active revocation/permission-check mechanisms.
7. **Bearer token is stolen:** an attacker can send the token to the right API; validation can PASS while the token remains valid. Additional defenses, monitoring, and access controls are required.

### Self-check

1. Why does succeeding at decoding a JWT not mean validation succeeded?
2. Why must you not pick JWKS from an external token's `iss` or `jku` without an allowlist?
3. Can a token with a valid signature whose `aud` targets a different API be accepted?
4. Why cannot an ID token substitute for an access token?
5. For an opaque token, is `active=true` enough to permit order access?
6. When the AS/JWKS is unreachable, why must you not skip verification?
7. When do caching and key rotation affect the freshness of verification results?
8. Why can a user's stolen bearer token still pass validation?

## 18. Conclusion

- **The resource server must verify access tokens before trusting claims**, based on approved issuers, keys or introspection, and the API's own audience/token type policy.
- **JWTs** require verifying signature, algorithm, key source, issuer, token profile, timestamps, and audience. **Opaque tokens** require checking status/metadata via a trusted AS and a clear validation contract.
- **ID tokens and refresh tokens are not used as access tokens** at resource APIs.
- **Validation and authorization are two layers:** a valid token does not guarantee sufficient scope, role, tenant, owner, or business permissions.
- **401** typically applies to missing/invalid tokens; **403** typically applies to valid tokens with insufficient permissions.
- **Revocation, caching, and key rotation** affect how the RS updates state; never skip validation when security infrastructure fails.
- **A stolen bearer token can still pass validation.** Protect storage/transport, minimize scope/audience, bound lifetime, and consider sender-constrained tokens.

### Standard references

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client/AS/RS roles and access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and error codes.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), [RFC 7519 — JWT](https://www.rfc-editor.org/rfc/rfc7519): JOSE, keys, and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing algorithm confusion and token substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation and claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque/access token metadata and `active`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token security and abuse prevention.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and validation at the OIDC client.
- [Spring Security — Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): resource server integration in Java.
