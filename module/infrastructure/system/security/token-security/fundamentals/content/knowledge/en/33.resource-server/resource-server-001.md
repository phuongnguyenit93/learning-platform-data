# Resource Server Receiving Access Tokens

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the path of an **access token** from a client to a **resource server** in OAuth 2.0 and identify the trust boundaries among the client, the authorization server, and the API.
- Explain how a resource server must validate a token when the token is a **JWT** or an **opaque token**.
- Distinguish between validating a token and making an authorization decision based on `scope`, `audience`, and resource-specific access permissions.
- Design `401`/`403` responses, configure token validation for a Java API, and recognize risks such as token theft, misuse across APIs, or replay.

## 2. Where Does the Resource Server Sit in the System?

In OAuth 2.0, a **resource server** is the service that holds protected resources (for example: an orders API, user profiles, or payment data). The resource server **receives the access token** sent by a client along with a resource access request. It decides whether to accept the request based on the token and the resource's policy.

Three roles must be clearly separated:

| Component | Primary responsibility | Should not be confused with |
| --- | --- | --- |
| **Authorization server (AS)** | Authenticates and grants authorization according to an OAuth 2.0 flow, issues tokens, publishes keys, or provides introspection. | A resource server serving business data. |
| **Client** | Obtains and uses access tokens according to an allowed flow, and sends tokens to the intended API. | A principal that self-asserts its permissions merely by declaring information. |
| **Resource server (RS)** | Validates tokens, maps security information, and enforces resource access permissions. | A component that issues access tokens itself or handles refresh tokens for clients. |

For example: a sales application wants to retrieve order `123` from `orders-api`. After the client has been issued an access token, the usage flow is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Execute appropriate OAuth 2.0 grant
    AS-->>C: Access token for orders-api
    C->>RS: GET /api/orders/123 + Bearer access token
    alt JWT token
        RS->>RS: Verify signature and claims using trusted issuer configuration
    else Opaque token
        RS->>AS: Introspect token over an authenticated TLS channel
        AS-->>RS: active status and token metadata
    end
    RS->>RS: Check scope, audience, and permissions on order 123
    alt Token is valid and authorized
        RS-->>C: 200 OK + order data
    else Token is missing/invalid/expired
        RS-->>C: 401 Unauthorized
    else Token is valid but lacks permissions
        RS-->>C: 403 Forbidden
    end
```

A typical HTTP request:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

`Authorization: Bearer ...` means: **whoever holds the token can attempt to use it**, unless an additional sender-constraining mechanism is in place. The resource server cannot assume by default that the party presenting the token is the original subject to whom the token was issued. Therefore, all transport legs must use HTTPS, and tokens must have an expiration time and be protected against leakage.

> **Trust boundary:** The client is an untrusted input source. The resource server only trusts the result of validating the token against information configured from a trusted authorization server; it does not trust self-asserted content from the client, a token that has merely been decoded, or an arbitrary key-location URL supplied by the token.

## 3. What Does the Resource Server Check When Receiving a Token?

An API needs an ordered validation pipeline. The presence of an `Authorization` header must never be treated as proof of authentication.

1. **Extract the token properly:** accept the authentication scheme supported by the API (typically `Bearer` in the `Authorization` header); reject missing, empty, malformed, or multiple ambiguous token values. Avoid passing tokens in the query string.
2. **Verify authenticity and state:** for JWTs, verify the signature using an allowed key and algorithm; for opaque tokens, query the authorization server via introspection and accept only an `active: true` result. For an already-issued JWT, having a valid signature does not by itself prove the token has not been revoked.
3. **Validate token constraints:** issuer (`iss`), intended recipient (`aud`), expiration time (`exp`), not-before time (`nbf`, if present), appropriate token type/profile, and system-specific constraints.
4. **Interpret subject and permissions:** determine whom `sub` represents, which client was issued the token, and whether the token carries scopes/authorities understood by the API.
5. **Enforce business authorization:** evaluate the HTTP method, endpoint, specific resource, owner, tenant, order status, and policy rules. This is a separate step after the token has been authenticated.
6. **Respond safely:** if authentication fails, deny access; if authenticated but lacking permissions, deny according to policy. Do not include the token or sensitive contents in error responses or logs.

You can think of this as two independent questions:

- **Authentication:** "Is this access token genuinely valid for this API, and whom does it represent?"
- **Authorization:** "Is the authenticated principal allowed to perform this action on this resource?"

A valid token that only has `orders:read` does not allow creating an order. A token with `orders:read` also does not automatically allow viewing someone else's order.

## 4. JWT and Opaque Tokens: Two Ways of Verification

**JWT** and **opaque** describe the **format and interpretability of a token**, whereas **access token** and **refresh token** describe its **intended purpose**. An access token can be either a JWT or opaque. A resource server primarily handles **access tokens**.

| Criterion | JWT access token | Opaque access token |
| --- | --- | --- |
| Shape | Structured claims; when using JWS, a JWT is typically a three-part `header.payload.signature` string. | A reference string carrying no meaning that the resource server can read on its own. |
| Typical verification | Verify signature and claims locally at the API using trusted issuer keys. | Send the token to the AS introspection endpoint to obtain its status and metadata. |
| Network dependency during processing | Can verify locally once keys and metadata have been fetched and cached. | Usually requires connecting to the AS or using a controlled introspection cache. |
| Immediate revocation | Hard to guarantee with local verification alone; typically combined with short TTLs and additional revocation mechanisms. | The AS can return `active: false`; caching may introduce a delay before revocation is observed. |
| Characteristic risks | Skipping signature/claims checks, wrong `aud`, weak algorithms, trusting decoded-only data. | Misinterpreting introspection status, caching too long, leaking RS authentication credentials. |

### 4.1. If the Access Token Is a JWT

An **illustrative payload** (not a complete token and carrying no authentication value) might look like this:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893456000
}
```

The resource server must:

- Verify the JWS signature using a key belonging to a **configured trusted issuer**; select algorithms from an allowlist and do not blindly accept the algorithm proposed in the token header (for example, `alg: none`).
- Verify that `iss` matches the configured issuer exactly and that `aud` contains the identifier of the API being served, such as `orders-api`. A token with a valid signature that is intended for another API must still be rejected.
- Verify that `exp` has not expired and `nbf` is not in the future beyond an allowed threshold; apply only a small, controlled clock skew. Policy checks on `iat` and maximum lifetime may also be enforced.
- If the system uses a specific **access-token JWT profile**, verify the profile's additional requirements (such as the `at+jwt` token type when specified by the profile). Do not assume that any three-part token is a valid access token.
- Map `scope` to API authorities and **continue** checking permissions on the resource.

**Decoding is not verifying.** Anyone can decode the payload of a JWS-formatted JWT and alter it without a valid signature. A signature verifies integrity and a trusted issuer; a standard signed JWT **does not encrypt its contents**, so do not place secrets, passwords, or unnecessary personal data in claims.

The `kid` in the header can help select the matching key from a known JWKS. The resource server must only fetch keys from configured trusted sources; it must not follow arbitrary `jku`, `x5u`, or key URLs specified by an unverified token. Key rotation, reasonable JWKS caching, and safe handling when keys become invalid must be supported.

### 4.2. If the Access Token Is Opaque

The resource server does not "decode" an opaque token itself. It calls the **introspection endpoint** (RFC 7662), typically over HTTPS using its own identity authorized by the authorization server.

An **illustrative** response when the token is still active:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

The resource server must treat `active: false`, invalid responses, or an inability to verify status as **insufficient basis to grant access**. When `active: true`, the RS must still check the audience, scope, and business permissions using trusted metadata. Which metadata fields are required depends on the contract between the AS and RS; do not assume introspection always returns every claim.

The advantage is that the authorization server directly decides which tokens remain active. In return, the API needs policies for **timeouts, caching, and behavior when introspection is disrupted**. If `active: true` results are cached, the cache duration must be short, must not exceed the token's lifetime, and must align with revocation requirements. Access must never be granted simply because the AS is temporarily unresponsive.

**Note:** "JWT = always verify locally" and "opaque = always make a network call on every request" are simplifications. A system can introspect JWTs as well or cache opaque status; what matters is that the verification strategy meets revocation requirements and risk tolerance.

## 5. Understanding Claims Properly Before Authorization

| Claim/metadata | Question to answer | Safe usage |
| --- | --- | --- |
| `iss` (issuer) | Who issued the token? | Only accept issuers present in trusted configuration; different environments/tenants may have different issuers. |
| `aud` (audience) | Which service is the token intended for? | Strictly bind the token to this API; prevent a token from being misused against another API. |
| `sub` (subject) | Which principal does the token represent? | Can be a user or an application depending on the grant; do not assume it is always a user account. |
| `scope` / `scp` | Which access scopes were granted to the client? | Map explicitly to API operations; having a scope does not replace resource ownership checks. |
| `exp`, `nbf`, `iat` | Is the token within its valid time window? | Check time against a trusted clock with bounded skew handling. |
| `client_id` / appropriate client claim | Which client received the token? | Use when policy requires distinguishing the calling application; does not replace `aud` or scope. |
| `jti` | Does the token have a unique identifier? | Can support tracing, denylisting, or replay protection when additional state is designed; `jti` alone does not prevent replay. |
| `cnf` | Is the token bound to a sender's key or certificate? | With DPoP or mTLS, the RS must verify proof of possession of the corresponding key according to the applicable profile. |

The following example separates **scope** from **data-level permissions**:

- A token has `scope = orders:read`, `aud = orders-api`, `sub = user-42`.
- The client calls `GET /api/orders/123`. The API verifies the token first.
- The API loads order `123` and checks `ownerId == user-42` or an appropriate authorization policy.
- If the order belongs to `user-99` and there is no valid administrative permission, the API does not return the data even though the token has the right scope.

In a multi-tenant system, also verify that the token/subject's tenant matches the tenant that owns the resource; do not trust a `tenantId` supplied by the client in the path or body without a verification policy.

## 6. HTTP Responses When an Access Token Fails Requirements

A resource server typically follows Bearer Token Usage (RFC 6750):

| Situation | Typical response | Explanation |
| --- | --- | --- |
| No token on a protected endpoint | `401 Unauthorized` with `WWW-Authenticate: Bearer` | The client needs to provide authentication credentials. |
| Malformed/expired token/invalid signature/wrong issuer or audience | `401 Unauthorized`; may include `error="invalid_token"` | No valid authentication basis exists for the request. |
| Valid token without `orders:write` for creating an order | `403 Forbidden`; may include `error="insufficient_scope"` | Authenticated, but lacks sufficient permissions. |
| Valid scope, but not permitted to read another principal's order | Usually `403`; `404` may be used under an anti-enumeration policy | Denied based on permissions for the specific object. |

Example response when the token is missing:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Example when the token has read permission but lacks write permission:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Do not return the full token, sensitive claims, stack traces, or internal details of keys and the introspection system in the response. For infrastructure errors such as an unavailable AS, returning a service error (for example `503`) may be appropriate, but **never** let the request pass through when the token has not been verified.

## 7. Illustrative Spring Security Configuration for a Java API

The following example describes `orders-api` with two scopes, `orders:read` and `orders:write`. The URLs, identifiers, and secrets are illustrative only; production implementations must replace them with your organization's configuration.

### 7.1. JWT Mode

With Spring Boot 3 / Spring Security 6, add the `spring-boot-starter-oauth2-resource-server` dependency. Configure the issuer and audience for the API:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
          audiences: orders-api
```

Depending on the Spring Boot version, the `audiences` property may be used automatically for audience validation. If the version does not support it or has specific requirements, register a `JwtDecoder`/`OAuth2TokenValidator` explicitly to **enforce** `aud` validation; do not rely on issuer validation as a substitute.

Endpoint configuration:

```java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

The Java snippet omits `import` statements to focus on the policy. With the default configuration, Spring Security maps matching scopes to authorities prefixed with `SCOPE_`. The rule `hasAuthority("SCOPE_orders:read")` only checks the permission granted for the operation; the controller/service must still check `ownerId` or detailed order policies.

If an explicit audience validator is needed, you can configure a decoder similar to the following (with the corresponding Spring Security imports):

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.test";
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/oauth2/jwks")
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Sai audience", null)
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
    );
    return decoder;
}
```

The JWKS URI above is a placeholder for illustration; it must point to the actual **trusted key source** of the authorization server. In this example, the default validator checks the issuer and time constraints, while the additional validator requires `aud` to contain `orders-api`.

### 7.2. Opaque Token Mode

When the AS issues opaque access tokens, the API can switch to introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${RS_INTROSPECTION_SECRET}
```

In `SecurityFilterChain`, replace the JWT verification configuration with:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
)
```

The introspection secret stays strictly on the backend, provisioned via a secret manager or secure environment variables, never exposed to the browser or committed to a repository. Ensure the introspection response contains the data needed by the policy (`aud`, `scope`, `sub`, etc.) and enforce any checks that the provider or framework does not automatically perform. The JWT and opaque examples are **two alternative configuration options** for the same API; select and design the verifier consistently with the format issued by the AS.

> **Implementation note:** Pure Bearer-header APIs and cookie-based APIs have different CSRF threat models. Do not mechanically copy configurations that disable CSRF, CORS, or sessions; these decisions must be based on how clients send credentials.

## 8. What If a Token Is Stolen or Replayed?

A resource server must assume that a Bearer access token can be leaked. Checking only the signature and `exp` is not enough when an attacker holds an unexpired token.

| Risk | Example | Appropriate mitigation |
| --- | --- | --- |
| **Bearer token exposure** | Token recorded in URLs, logs, analytics, or read by JavaScript via XSS. | HTTPS on every hop; use the `Authorization` header; never log tokens; shorten lifetimes; protect storage and browsers; choose an appropriate cookie/BFF architecture. |
| **Replay** | An attacker replays the same token repeatedly before it expires. | Short TTLs, anomaly detection, sender-constrained tokens (mTLS/DPoP when supported), anti-replay policies for high-risk requests. |
| **Wrong audience usage** | A token issued for `profile-api` is sent to `orders-api`. | Strictly validate `aud` at the resource server; do not forward tokens to downstream APIs with a different audience. |
| **Token substitution/forgery** | Using an ID token instead of an access token, or a JWT with a modified payload. | Accept only the proper access token type/profile, issuer, and audience; verify signatures; reject disallowed algorithms. |
| **Unenforced revocation** | A user logs out, but an unexpired JWT can still be used. | Short-lived access tokens; introspection, denylists, or suitable revocation/binding mechanisms; understand cache lag. |
| **Overly broad permissions** | A token with an overly broad scope is used to view all orders. | Least privilege, operation-level scopes, object and tenant checks, separation of service and user permissions. |
| **Introspection secret leakage** | The RS secret is embedded in source code or frontend code. | Keep secrets server-side, provision via a secret manager, rotate regularly, and restrict access to the introspection endpoint. |

**DPoP** (RFC 9449) and **mTLS certificate-bound tokens** (RFC 8705) can bind an access token to a key or certificate whose possession the sender must prove. This is stronger than plain Bearer tokens, but requires joint support across the AS, client, and RS. Do not merely read the `cnf` claim and assume the token is already replay-protected; the RS must actually verify the proof or certificate and the corresponding anti-replay conditions.

A **refresh token** is used by the client to request new tokens from the AS; it is not a credential for calling `/api/orders`. An **ID token** (OIDC) provides authentication information to the client/relying party; it does not replace an access token for an API either. When a resource server calls a downstream API, the forwarded token must actually be issued for that downstream audience and appropriate permissions, or the service must obtain a new token / perform token exchange by design rather than forwarding an arbitrary token.

## 9. Testing the Access Token Reception Flow

A minimal integration test suite for `orders-api` should cover the following scenarios:

| Test case | Expected result |
| --- | --- |
| Missing `Authorization` header | Reject with `401`. |
| Empty Bearer header, malformed token | Reject with `401`. |
| Expired JWT or `nbf` not yet reached | Reject with `401`. |
| JWT with altered payload/signature or disallowed `alg` | Reject with `401`. |
| Validly signed token with untrusted `iss` | Reject with `401`. |
| Validly signed token with `aud = profile-api` | Reject with `401`. |
| Valid token, correct `aud`, missing `orders:write` on write operation | Reject with `403`. |
| Valid `orders:read` token, but `sub` is not allowed to view target order | Reject according to object policy (`403` or `404`). |
| Valid token, correct scope, matching owner | Return valid business result. |
| Opaque token with `active: false` | Reject, do not grant access. |
| Introspection timeout or AS unavailable | Do not grant access while status cannot be verified. |
| DPoP/mTLS-bound token missing or having invalid sender proof | Reject according to the binding profile. |

Run both **negative tests** (invalid tokens, missing permissions) and **positive tests** (valid tokens). Use test tokens from an isolated environment; never put real access tokens into source code, test snapshots, or bug reports.

## 10. Summary and Scenario Exercise

When a resource server receives `Authorization: Bearer <ACCESS_TOKEN>`, it must sequentially **verify the token**, **verify that the token is intended for this API**, and then **authorize the operation and resource**. JWTs are typically verified via signatures and claims; opaque tokens are typically verified via introspection. Both can still be misused if a token leaks, audience validation is skipped, or business permissions are checked too broadly.

**Self-check:** Suppose there are three unexpired access tokens, all signed by a trusted authorization server:

1. Token A has `aud = profile-api` and `scope = orders:read`.
2. Token B has `aud = orders-api` and `scope = orders:read`, but `sub = user-99` does not have access to `user-42`'s order.
3. Token C has `aud = orders-api`, `scope = orders:read`, and `sub = user-42`, who is the order owner.

For the request `GET /api/orders/123` (where the order belongs to `user-42`), the resource server must reject **A** due to the wrong audience, reject **B** due to lacking object-level permission, and allow only **C** if all other checks pass. Thus, a "valid token" is only a necessary condition; **the right audience and the right resource-level permissions** complete the access decision.
