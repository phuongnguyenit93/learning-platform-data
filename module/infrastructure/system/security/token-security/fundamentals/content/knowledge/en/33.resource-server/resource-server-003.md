# Reading Tokens from the Authorization Header

## 1. Where Should a Resource Server Get the Token and Why?

In OAuth 2.0, the **Resource Server (RS)** is the API that serves protected resources. The client obtains an **access token** from the Authorization Server (AS) and then sends the token when calling the API. For the common **bearer access token** mechanism, the preferred standard location is the HTTP **`Authorization`** header field:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

`<ACCESS_TOKEN>` here is a placeholder, not a real token. Per RFC 6750, **`Bearer`** is the *authentication scheme*; following it is the token value. The client sends requests over **HTTPS/TLS** to reduce the risk of credential exposure in transit.

This lesson belongs to the **Resource server** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The goal is to clearly understand the boundary between **reading a token from a header**, **validating the token**, and **authorizing an action**. Extracting a string that looks like a token is only the **first step**; it does not grant access.

After this lesson, you should be able to:

- Correctly parse `Authorization: Bearer …` in an HTTP context, distinguishing the field name, scheme, and credential.
- Recognize missing, wrong-scheme, malformed, or duplicate headers without corrupting tokens through ad-hoc string manipulation.
- Understand the subsequent flow for **JWT** and **opaque access tokens**, including signature/introspection verification, `iss`, `aud`, `exp`, `scope`, and revocation.
- Configure a Resource Server using a standard authentication framework and properly return **400/401/403** and `WWW-Authenticate`.
- Keep tokens out of URLs, logs, and unnecessary storage/transit paths, while understanding the limits of bearer tokens against theft and replay.

## 2. Structure of the Authorization Header

A request may use bearer token syntax like this:

```http
Authorization: Bearer eyJhbGciOiJSUzI1NiJ9.example.signature
```

The example string above is **not a valid JWT**. It only illustrates the shape of a header.

| Component | Example | Meaning |
| --- | --- | --- |
| **HTTP field name** | `Authorization` | Where the client presents credentials to the server; HTTP field names are case-insensitive. |
| **Authentication scheme** | `Bearer` | Indicates that the RS should process the credential as a bearer token; scheme names are case-insensitive. |
| **Separating whitespace** | One or more spaces after `Bearer` | RFC 6750 defines `Bearer 1*SP b64token`; avoid custom parsers that accept only a single space or split strings ambiguously. |
| **Credential** | `<ACCESS_TOKEN>` | The token value that must be preserved verbatim for verification; **tokens are case-sensitive**. |

The name `b64token` in RFC 6750 syntax **does not require the token to be a JWT** or to undergo Base64 decoding. An access token may be an **opaque string** or a JWT; the RS must choose its verification method according to the trust configuration agreed upon with the AS, rather than deciding automatically just because a token has three dot-separated segments.

To remember easily:

```text
Authorization: Bearer <credential>
^^^^^^^^^^^^^  ^^^^^^  ^^^^^^^^^^^^
Header name    Scheme   Access token value (keep verbatim)
```

### 2.1. Why Send the Token in a Header?

OAuth 2.0 Bearer Token Usage (RFC 6750) describes three ways to transmit a bearer token in certain contexts: the **Authorization request header**, a form-encoded body, and a URI query parameter. Using the **header is recommended** for requests to an RS; do not send the same token via multiple methods simultaneously.

Placing a token in a query string (such as `?access_token=…`) is a dangerous choice because URLs can be recorded in access logs, browser history, monitoring systems, caches, or appear in redirect contexts. With a bearer token, anyone who obtains the still-valid string can try to reuse it.

Headers can also be logged if reverse proxies or APM tools are misconfigured. Therefore, **using `Authorization` does not protect the secret by itself**; TLS, redaction policies, storage controls, token lifetimes, and API permissions are still required.

## 3. Processing Flow from Request to Access Decision

A proper Resource Server does not just look for the string after `Bearer`. It must check multiple layers:

```mermaid
flowchart TD
    A[Client sends HTTPS request] --> B[RS reads Authorization header]
    B --> C{Well-formed Bearer credential present?}
    C -->|No| D[Reject with appropriate HTTP status and WWW-Authenticate]
    C -->|Yes| E{Token verified as valid?}
    E -->|No| F[401 invalid_token]
    E -->|Yes| G{audience / scope / permissions allow?}
    G -->|No| H[403 insufficient_scope or access denied]
    G -->|Yes| I[Execute API under verified permissions]
```

The flow typically includes these steps:

1. **Terminate TLS and receive the HTTP request.** API gateways/reverse proxies must forward authentication information according to system policy.
2. **Read `Authorization` in a controlled manner.** Distinguish among an absent header, an unsupported scheme, an invalid value, and duplicate/repeated credentials.
3. **Verify the token against a trusted source.** JWTs require signature, allowed-algorithm, and claims verification; opaque tokens typically require status lookup/introspection or a verification mechanism designed by the system.
4. **Create a verified principal/identity.** Never use unverified JWT contents to assign identity or permissions.
5. **Authorize the specific API and data object.** For example, `GET /api/orders/123` requires `orders:read` *and* a check that the user is allowed to view order `123`.
6. **Return the result or deny** with an appropriate HTTP status code and challenge; never echo or log the raw token value.

In some frameworks, authentication and permission checks run in filters or interceptors before the controller. What matters is that **the controller receives principal information only after the framework has verified the token**.

## 4. Rules for Safely Reading Bearer Tokens

### 4.1. What Should Be Accepted and Rejected?

| Received request | Recommended handling | Reason |
| --- | --- | --- |
| `Authorization: Bearer <valid-token>` | Extract the credential and pass it to the verifier; do not grant access yet | Follows the bearer token model |
| `authorization: bearer <token>` | Recognize the field name and scheme per HTTP rules; **do not alter the token's casing** | Field names and schemes are case-insensitive |
| No `Authorization` header | Reject protected resources with **401** and a Bearer challenge | Client has not provided credentials |
| `Authorization: Basic …` | Do not interpret Basic credentials as a Bearer token; handle per API-supported schemes | Must not misidentify authentication type |
| `Authorization: Bearer` or `Bearer   ` | Reject due to missing credential | Token value is missing |
| Duplicate headers or multiple conflicting Authorization values | Reject ambiguous requests per HTTP/gateway policy instead of arbitrarily picking first/last | Prevents request smuggling and proxy/app discrepancies |
| Token with out-of-syntax characters/whitespace or exceeding size limits | Reject and log a sanitized event | Prevents ambiguous parsing and resource abuse |
| Expired token, wrong `iss`/`aud`, invalid signature, or revoked | **401** after verification fails | Do not create a principal for an invalid token |
| Valid token lacking permission for the operation | **403** (for example `insufficient_scope`) | Authenticated, but insufficient permissions |

A common mistake in manual code is:

```java
// Example NOT RECOMMENDED as a complete authentication parser
String token = request.getHeader("Authorization").replace("Bearer", "");
```

Potential bugs: `getHeader` may return `null`; `replace` also removes occurrences of `Bearer` inside the token; it does not verify that the scheme is at the start; it does not check for multiple headers; and the extracted token has not been verified at all. Similarly, `split(" ")` followed by `[1]` breaks easily when multiple spaces are present.

**Prefer your framework's built-in Bearer resolver** instead of rolling custom string manipulation. If you must build a custom parser, establish a clear specification and tests for RFC 6750 syntax, size limits, header counts, HTTP normalization across proxies, and response behavior. Do not arbitrarily trim, lowercase, URL-decode, or Base64-decode the credential before passing it to the verifier.

### 4.2. Pseudocode to Clarify Layer Responsibilities

The following is **pseudocode**, not a runnable Java library:

```text
function handleProtectedApi(request):
    authorizationValues = request.getAllHeaders("Authorization")
    if authorizationValues.count == 0:
        return unauthorizedWithBearerChallenge()

    if authorizationValues.count != 1:
        return rejectAmbiguousAuthorization()

    credential = parseBearerSchemeAndToken(authorizationValues[0])
    if credential is malformed:
        return rejectMalformedCredential()

    authenticated = verifyAccessTokenWithTrustedIssuer(credential)
    if authenticated is invalid:
        return unauthorizedInvalidToken()

    if not isAllowedForAudienceScopeAndResource(authenticated, request):
        return forbidden()

    return serveResource(authenticated.principal)
```

The two functions `parseBearerSchemeAndToken` and `verifyAccessTokenWithTrustedIssuer` represent components that must be implemented using **tested frameworks/libraries**. Do not assume a token is trustworthy just because the browser sent it via `Authorization`.

## 5. Reading a Token Is Different from Validating a Token

### 5.1. If the Access Token Is a JWT

A JWT typically has the form `header.payload.signature`. A Resource Server can verify it locally using the public key published by the AS via JWKS, depending on the algorithm and issuance model. The RS must:

- Accept only **pre-configured signing algorithms** and verify the signature with a key belonging to a trusted issuer; resolve `kid` via the configured JWKS without following arbitrary key URLs provided by the token.
- Check that `iss` belongs to the expected Authorization Server; do not blindly trust an issuer declared in the token if it is not configured as trusted.
- Check that `aud` contains the identifier of **this API**. A validly signed JWT issued for another API or another client must not be accepted automatically.
- Check `exp` and `nbf` when present; apply a small, intentional *clock skew*. Handle `iat`, `jti`, `sub`, and other optional claims according to system policy.
- Determine `scope`/permissions and enforce authorization at both the endpoint and resource levels; do not authenticate identity alone.
- If revocation before `exp` is required, maintain a short-lifetime policy, session/revocation checks, or an appropriate mechanism. **A signed JWT does not automatically become invalid when the user logs out.**

Example **illustrative access token payload (not a valid JWT)**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "at-1234"
}
```

Do not Base64URL-decode the payload to read `sub` or `scope` and immediately trust those values: **decoding is not verifying**. Also, **an OIDC ID token does not substitute for an access token** when calling a Resource Server.

### 5.2. If the Access Token Is an Opaque Token

An opaque token is typically a string without a claims structure that the RS can interpret directly. The RS must use the mechanism designed by the AS, such as **OAuth 2.0 Token Introspection (RFC 7662)**, to query its status:

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection over protected channel; RS authenticates to AS
    AS-->>RS: active, scope, aud, iss and metadata if provided
    Note over RS: Check active and attributes against API policy
    RS-->>C: Data if authentication and authorization succeed
```

When introspection returns `active: false`, deny access. When `active: true`, the RS **must still** ensure the token is intended for this RS and has sufficient permissions within the information/specification provided by the AS. The introspection endpoint requires TLS, RS authentication, and protection of response data; responses may be cached if consistent with risk tolerance, though prolonged caching delays revocation effectiveness.

| Aspect | JWT access token | Opaque access token |
| --- | --- | --- |
| Common RS verification method | Verify signature and claims locally with trusted keys | Introspection or AS-supported status lookup |
| Theft risk | Can be replayed while still valid as a bearer token | **Same** while still valid as a bearer token |
| Immediate revocation | Requires additional design if the RS verifies offline | Often more convenient when RS queries status, depending on caching and architecture |
| `Authorization` parser | Extracts credential after the `Bearer` scheme | **Identical extraction**; do not guess token type from characters |

## 6. Hands-On with Spring Security Resource Server

A Java/Spring Boot application should use **Spring Security OAuth2 Resource Server** to handle bearer authentication, token verification, and `Authentication` creation. This section uses JWT as an example; opaque tokens are configured via a separate introspection mechanism if the system uses opaque access tokens.

### 6.1. Client Sends a Request

```bash
# Placeholder only in this example, not a real token.
curl -i 'https://api.example.test/api/orders/123' \
  -H 'Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER' \
  -H 'Accept: application/json'
```

In real usage, the calling tool must obtain an access token from a trusted source via an OAuth flow. Never hard-code access tokens into repositories, shared scripts, shell history, or internal documentation.

### 6.2. Configuring the RS and Trusted Issuer

In Spring Boot with a compatible Spring Security version, the application needs the **OAuth2 Resource Server** dependency and issuer configuration:

```yaml
# application.yml — example, applicable only when the AS issues JWT access tokens.
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
```

Spring Security can use the issuer/JWKS metadata to verify signatures and check standard properties as configured. **Additional `aud` validation must be configured if the default setup does not guarantee the token is intended solely for `orders-api`.** Having `issuer-uri` does not automatically satisfy every authorization requirement.

Endpoint configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

In this configuration:

1. The Resource Server processes the bearer token from the request, validates the JWT, and creates the principal if valid.
2. `GET /api/orders/**` requires the `SCOPE_orders:read` authority; Spring Security typically maps the `scope` or `scp` claim to authorities prefixed with `SCOPE_`, depending on the converter and token structure.
3. Endpoints need separate policies for `POST`/`PUT`/`DELETE` and **object-level** permissions: a user with `orders:read` must not automatically be able to view another user's order.
4. CSRF configuration depends on how the application receives credentials: an API that only accepts bearer tokens in headers has a different CSRF surface than an application using automatically attached session cookies. **Do not disable CSRF mechanically** if the system also uses cookies or other browser-managed authentication mechanisms.

The sample intentionally **does not read `Authorization` directly inside the controller**. Framework filters handle authentication before the controller runs, reducing parser bugs and avoiding accidental propagation of raw tokens through the business layer.

### 6.3. Accessing Verified Information in the Controller

After the framework verifies the JWT, handlers can use the **verified** principal and claims:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {
    @GetMapping("/api/me")
    String currentUser(@AuthenticationPrincipal Jwt jwt) {
        return jwt.getSubject(); // Use verified subject; do not log the raw token.
    }
}
```

This is a conceptual example for a **JWT Resource Server** principal; with opaque tokens, a different principal and converter may be used. In a real application, return a safe DTO and enforce data authorization instead of returning only `sub`.

### 6.4. If the System Uses Opaque Tokens

Replace the JWT verifier with Spring Security's opaque token mechanism and configure `introspection-uri`, the introspection client credentials, and TLS policy:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
)
```

The snippet above is **a configuration fragment**, not a standalone Java method. Never store the introspection client secret hard-coded in source code. For both JWT and opaque tokens, the rules for extracting bearer credentials from the header remain consistent; only the downstream verification step differs.

## 7. HTTP Responses: 400, 401, 403, and WWW-Authenticate

The server should return error codes clear enough for clients to handle without leaking secrets. RFC 6750 defines Bearer challenges via **`WWW-Authenticate`**:

| Situation | Appropriate HTTP status | Response example |
| --- | --- | --- |
| Missing access token for a resource requiring authentication | **401 Unauthorized** | `WWW-Authenticate: Bearer realm="orders-api"` |
| Invalid signature, expired, wrong issuer/audience, or no longer active | **401 Unauthorized** | `WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"` |
| Malformed bearer request syntax or credentials sent via multiple disallowed methods | Usually **400 Bad Request** with `invalid_request` | `WWW-Authenticate: Bearer error="invalid_request"` |
| Validly authenticated token lacking sufficient scope | **403 Forbidden** | `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"` |
| User does not own the record despite having a valid scope | **403** or a resource-hiding response per API policy | Do not expose sensitive data or identifiers in error messages |
| Introspection endpoint temporarily unavailable | Appropriate infrastructure error, typically **5xx**; do not blindly classify timeouts as invalid tokens | Never accept unverified tokens just to keep the service running |

Example of an expired-token error:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"unauthorized"}
```

**Distinguishing 401 and 403:** 401 typically asks the client to present valid credentials; 403 means the credentials were authenticated, but permissions are insufficient for the resource. Do not use 403 to mask completely unauthenticated requests, and do not arbitrarily return 401 to indicate a missing scope.

When no token is present, RFC 6750 recommends a challenge **without detailed error codes** if the client has not sent authentication information. Never include the token value, full claims, stack traces, or signing-key details in error messages. `error_description`, if present, should be minimal and avoid leaking internal details.

## 8. Subtle Issues with Gateways, Browsers, and Token Types

### 8.1. Proxies and Duplicate Headers

Many systems sit behind CDNs, load balancers, API gateways, and reverse proxies before traffic reaches the Java application. Each layer may normalize header names, enforce size limits, or handle duplicate headers differently. Ensure that:

- The gateway does not accidentally **strip, overwrite, or log `Authorization` values**.
- The gateway and the application **agree on how duplicate/invalid values are handled**; never let one layer validate token A while a downstream layer processes token B.
- Do not accept client-supplied headers such as `X-User-Id`, `X-Role`, or `X-Forwarded-Authorization` as proof of identity unless a dedicated delegation and trusted-network model is designed.
- If the gateway authenticates and forwards identity downstream to a backend, the gateway-to-backend boundary must be protected; the backend must never trust identity headers that external clients could spoof.

### 8.2. Browser CORS Preflight

When JavaScript on origin A calls an API on origin B with an `Authorization` header, the browser may send a **CORS preflight `OPTIONS`** request first. Preflight asks for method/header policies and typically **does not send an access token**; the gateway or security filter must handle this flow appropriately.

This does not mean the API can skip authentication on the actual request. CORS configuration must allow only the required origins, methods, and headers, and must never grant API permissions based on origin. **CORS is a browser cross-origin access policy; token authentication and authorization remain the RS's responsibility.**

### 8.3. How Do DPoP and mTLS Differ from Bearer?

This lesson's examples use `Authorization: Bearer …`, but not every access token uses this scheme. **DPoP** (RFC 9449) uses a request of the form:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
```

With DPoP, the RS must verify the signed proof, key binding, and `htu`, `htm`, `ath`, `iat`/nonce, and `jti` attributes; it must not extract the token and ignore the proof. A resolver that **only** supports Bearer will not automatically handle DPoP correctly if the system is not configured for it.

With **mTLS-bound access tokens** (RFC 8705), the client may still send `Authorization: Bearer …`, but the RS **must also** match the client certificate on the TLS connection against the binding in the token. Accepting the word `Bearer` alone is not sufficient.

Refresh tokens and ID tokens **are not appropriate credentials for calling a resource API** simply because a client placed them in `Authorization`. The RS must enforce appropriate **type/usage restrictions** and accept only access tokens issued by the AS for the API.

## 9. Protecting Tokens and Reducing Replay Risk

Safely reading a token must go hand in hand with protecting its entire lifecycle:

1. **Transmission and storage:** Enforce TLS and avoid passing tokens in URLs; restrict third-party scripts/XSS in the browser, and avoid keeping long-lived refresh tokens where JavaScript can read them when a better architecture is available.
2. **Scope minimization:** Tokens should have short TTLs, `aud` scoped to the exact API, and minimal `scope`. The RS enforces permissions at both the endpoint and individual data-object levels.
3. **Do not log secrets:** Mask/redact the `Authorization` field in reverse proxies, access logs, telemetry/APM, exception tracing, and request dumps. If correlation is needed, use a request ID or a safely derived token identifier rather than storing the raw bearer string.
4. **Revocation:** The AS and RS coordinate policies for logout, session invalidation, token revocation, refresh token rotation, and reuse detection. JWTs verified offline have a different revocation window than opaque token introspection.
5. **Limit replay:** A copied bearer token can be reused until it expires. When risk is high, consider DPoP/mTLS sender constraints; monitor for anomalies, but do not treat multiple legitimate requests using the same access token as unauthorized replay.
6. **Limit abuse impact:** Rate limiting, auditing, re-authentication for sensitive actions, and object-level authorization help reduce the damage of stolen credentials.

**Never choose "blocking every reuse of an access token's `jti`" as a general anti-replay measure.** A bearer access token is normally used legitimately across multiple requests. Single-use enforcement fits other types of artifacts, such as a DPoP proof `jti`, an authorization code, or refresh token rotation.

## 10. Practice Scenarios and Checklist

### 10.1. Self-Assessment Scenarios

**Scenario A — Valid `Bearer` header, but the JWT is for another service:** The RS verifies the signature successfully, yet `aud` is `payments-api` instead of `orders-api`. **Conclusion:** Must be rejected; a valid signature alone does not prove the token was issued for this API.

**Scenario B — Duplicate headers across a proxy:** A request contains two `Authorization` values; the gateway picks the first value while the application picks the last. **Conclusion:** The system risks misinterpreting credentials; enforce consistent handling and reject ambiguous requests.

**Scenario C — A 40-character opaque token:** A developer writes logic saying "if the token has three dot-separated segments, accept it; otherwise return 401." **Conclusion:** Wrong. String shape does not determine verification method; choose the verifier according to the AS token contract.

**Scenario D — A user with `orders:read` calls `GET /api/orders/123`:** The token is valid, but order 123 belongs to another account. **Conclusion:** **Object-level authorization** is required; scope is only one permission layer.

**Scenario E — The client sends a refresh token in `Authorization`:** The RS must not accept this token type as an access token, even if the refresh token is still active at the AS.

**Scenario F — The API returns 401 on introspection timeout:** The system fails to distinguish an invalid token from a network error to the AS. **Conclusion:** Fail closed and classify infrastructure errors properly to avoid misattributing blame to the user or triggering unnecessary refresh loops.

### 10.2. Pre-Deployment Checklist

- [ ] Clients send access tokens via `Authorization` over **HTTPS**; tokens are never placed in query strings or logs.
- [ ] The RS accepts only supported schemes and preserves credentials verbatim; missing, malformed, duplicate, and oversized headers are handled consistently.
- [ ] A standard framework Bearer resolver and token verifier are used instead of a custom string parser.
- [ ] JWTs have signature/algorithm, issuer, audience, timestamps, and claims verified per contract; opaque tokens have status verified via a trusted mechanism.
- [ ] ID tokens and refresh tokens are not accepted as access tokens.
- [ ] The API enforces `scope`/authority checks as well as **per-object data** permissions.
- [ ] 400/401/403 responses and `WWW-Authenticate` match the context without leaking tokens or stack traces.
- [ ] Gateways, proxies, applications, and APM handle `Authorization` consistently and do not trust spoofed identity headers.
- [ ] CORS preflight is handled without bypassing authentication on the actual request.
- [ ] If using DPoP/mTLS, the RS verifies sender-constraining proof in addition to reading the access token.
- [ ] Policies exist for TTLs, revocation, log redaction, anomaly detection, and compromised-token response.

## 11. Takeaways

**`Authorization: Bearer <access_token>` is the standard and preferred way to present a bearer access token to a Resource Server.** However, extracting the token string from the header is only credential intake. Trust begins only after the token has been **verified by a trusted component** and checked for `issuer`, `audience`, lifetime, permissions, and any additional constraints.

When implementing with Java/Spring Security, prefer the **OAuth2 Resource Server filter** to handle reading and validating the header, keeping controllers focused on business logic. Combine TLS, consistent gateway configuration, tight token scoping, revocation, and token theft/replay mitigations to protect the entire authentication lifecycle.

### References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — Authorization Bearer syntax, token transmission methods, and Bearer challenges.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP field rules and authentication framework.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — checking the status of opaque/access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — OAuth 2.0 security and mitigating token theft/replay risks.
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html) — configuring Bearer authentication, JWTs, and opaque tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
