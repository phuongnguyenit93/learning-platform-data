# Access Token Past Expiration

**Chapter:** Error semantics  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

An **OAuth 2.0 access token past expiration** is no longer valid proof for a Client to access a Resource Server (RS). With **opaque access tokens**, the RS usually cannot read the token string to deduce the expiration time itself; the RS queries the Authorization Server (AS) via **token introspection** per **RFC 7662**, or uses an allowed, still-valid cached verification result. When the credential is rejected, **HTTP/OAuth response semantics** must be clear enough for the Client to act properly, without exposing sensitive information or mistaking an AS outage for an expired token.

Core takeaway of the lesson:

> **Token truly expired → protected API grants no access; in a Bearer token HTTP API, the credential error is typically returned as `401 Unauthorized` with `WWW-Authenticate: Bearer ... error="invalid_token"` per RFC 6750. However, `active:false` only indicates the token is not active per the AS; it does not necessarily reveal whether it expired, was revoked, or never existed.**

This lesson analyzes the boundaries of **401/403/503/504**, distinguishes `invalid_token` from `insufficient_scope` and `invalid_grant`, shows how a Spring Security Servlet Resource Server handles it via `OpaqueTokenIntrospector` and Bearer entry points, and covers client refresh token policies, expiration/caching/clock skew, API Gateways, privacy/telemetry, and testing. Java examples target **Spring Boot 3.x / Spring Security 6.x** (or other compatible versions after checking the BOM); HTTP examples use the dummy domain `example.test` and synthetic tokens with no real value.

## 1. Placing the expired-token error in the right OAuth 2.0 flow

Three actors have distinct roles:

| Role | Example | Responsibility when access token is past expiration |
|---|---|---|
| **OAuth Client** | SPA, mobile app, backend client | Sends access token; when told the credential is invalid, runs a token-acquisition flow if permitted. |
| **Resource Server (RS)** | `orders-api` | Denies access to protected resources if the token is inactive; sends challenge/error matching the HTTP contract. |
| **Authorization Server (AS)** | `auth.example.test` | Issues tokens, determines expiration/revocation, returns introspection results; handles refresh grants if the Client holds a valid refresh token. |

Flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/42, Bearer A
    RS->>AS: POST /introspect, token=A
    AS-->>RS: HTTP 200, {"active":false}
    Note over RS: Không kết luận được riêng nguyên nhân "expired"
    RS-->>C: 401, WWW-Authenticate: Bearer error="invalid_token"
    opt Client được phép refresh và refresh token còn hợp lệ
        C->>AS: POST /token, grant_type=refresh_token
        AS-->>C: New access token B
        C->>RS: Retry request phù hợp bằng Bearer B
    end
```

**The Resource Server does not use a refresh token itself to "fix" the Client's credential.** The RS does not turn an expired token into `active:true` and does not mint new tokens itself. Refresh grants belong to Client↔AS and require corresponding permissions/credentials.

### Distinguishing "expired token" from "expired user session"

- **Access token expired**: the credential for the RS has expired; do not conclude the user must log in again.
- **Refresh token still valid**: the OAuth Client can request a new access token if the grant and policy permit.
- **Refresh token expired/revoked/invalid**: the Client may need to re-initiate an authorization flow, yet do not assume every expired token requires login.
- **User session expired**: login session state at the AS or application; related, yet does not necessarily align with the access token's `exp`.
- **Access token revoked early**: the RS may also see `active:false`, yet the cause is not "past expiration."

## 2. Standard semantics of `401` and `invalid_token`

**RFC 6750, Section 3.1** defines Bearer authentication errors. `invalid_token` covers an access token that is expired, revoked, malformed, or invalid for other reasons.

### Response when access token expired

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="The access token is invalid"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Access token không hợp lệ",
  "status": 401
}
```

This is an **illustrative API contract**, meaning Spring Security does not return Problem Details JSON like this out of the box. `WWW-Authenticate` is the standard authentication challenge mechanism; the body is application-specific and may be empty. `Cache-Control: no-store` is a **precaution against caching errors with sensitive context**, not a mandatory field in every RFC 6750 response.

### Why use `401`, not `403`?

When a token is expired, the RS **does not accept the credential** to establish valid authentication. Therefore `401 Unauthorized` with a Bearer challenge fits.

When a token **is active with valid audience**, yet lacks `orders:write` to perform a write action, **`403 Forbidden`** is usually appropriate, optionally with Bearer error `insufficient_scope`.

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

**Do not automatically add `scope` to every 403:** disclose the required scope only when aligned with contract/security; avoid accidentally revealing internal capabilities.

### HTTP status is insufficient without a challenge

Clients may need to determine whether an error is an **invalid Bearer credential** or another type of 401. In a protected Bearer API, sending semantically correct `WWW-Authenticate: Bearer` helps interoperable clients process challenges and distinguish states.

## 3. RFC 7662 `active:false` does not definitely mean "expired"

The RS may send:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_TOKEN_A&token_type_hint=access_token
```

AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Per **RFC 7662**, `active` is a mandatory Boolean in a valid introspection response. With `active:false`, the AS is not required to disclose a reason; the token may:

- Have expired per `exp`/lifetime.
- Have been revoked.
- Not exist or have been sent to the wrong AS.
- Not yet be valid per `nbf` or grant state.
- Not be a token the RS is allowed to introspect.
- Have its details withheld by the AS from the introspection caller by policy.

**The RS knows it must not authenticate the request with that token**, yet **cannot be certain the cause is "expired"** from the `{"active":false}` body alone.

### Do not misuse introspection HTTP 200

```text
HTTP response from AS: 200 OK
Body: {"active":false}

Wrong interpretation:
    HTTP 200 -> token valid -> allow API

Correct:
    HTTP 200 -> introspection request processed
    active:false -> no valid token authentication
    -> reject protected API credential
```

### The standard Client-side error remains `invalid_token`

The RS may return Bearer `invalid_token` to the Client even without knowing the exact cause of inactivity, because `invalid_token` **covers many invalid-credential cases**, not solely expired tokens.

**Do not invent a custom API error code `access_token_expired` and promise that is the exact cause** when you only have `active:false`. If an organization requires distinguishing expired/revoked, an **authoritative AS extension contract** is needed, along with a privacy side-channel review and caller-authorized metadata handling — never infer from the opaque token string.

## 4. Expiration is a lifecycle attribute, not a description of the token string

The AS may return upon issuing a token:

```json
{
  "access_token": "opa_DEMO_TOKEN_A",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rf_DEMO_REFRESH_TOKEN"
}
```

**`expires_in`** in the token endpoint response is a duration in **seconds** per OAuth token response convention, not an absolute timestamp. The AS may also store `expires_at`/`exp` internally and return it as metadata in introspection:

```json
{
  "active": true,
  "sub": "usr_demo_42",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600,
  "iat": 2000000000,
  "nbf": 2000000000
}
```

**`exp`, `iat`, and `nbf` in an RFC 7662 response are Unix epoch second timestamps when returned**, though these fields are optional unlike `active`. When an access token is valid is a **decision based on AS policy**, not digits readable from the opaque token.

### Why must token strings not embed "look-and-know-expired" logic?

If a token is opaque, the RS must never infer expiration from an `opa_` prefix, date-like suffix, length, or predictable format. Even if the AS uses an opaque structure encoding internal information, the RS should rely solely on the **approved verification contract**, typically introspection.

### Same `exp`, different states possible

| State | `now` vs. `exp` | What might the AS return? |
|---|---|---|
| Normal active token. | `now < exp` | `active:true` if policy still permits. |
| Expired token. | `now >= exp` | `active:false`. |
| Token revoked early. | `now < exp` | `active:false`. |
| Token outside introspection caller's rights. | `exp` may not be known. | `active:false` without leaking metadata. |
| AS timeout. | RS does not know latest state. | **No reliable response**; must not fabricate `active:false`. |

**Do not assume `now < exp` means active**; revocation or grant/client policy can render a token inactive before `exp`.

## 5. Comparison table: `401`, `403`, `400`, `503`, and `504`

| Scenario | Decision source | Typically appropriate API semantics |
|---|---|---|
| Missing Bearer credential on protected route. | Authentication filter received no credential. | **401** + `WWW-Authenticate: Bearer ...`; do not say expired. |
| Token expired, AS returns inactive. | AS verified token is not active. | **401** + `error="invalid_token"`. |
| Token revoked/unknown, AS returns inactive. | AS does not recognize credential. | **401** + `invalid_token`; do not claim expired. |
| Malformed Bearer header/token syntax. | Header parsing/RS policy. | **400 `invalid_request` or appropriate client error** per RFC 6750 and parser; do not treat as expired. |
| Active token yet lacking scope. | Authorization logic. | **403** + `insufficient_scope` when appropriate. |
| Active token yet wrong audience or issuer. | Token not intended for this RS. | Do not accept authentication; usually treated as invalid credential per policy, **not missing scope**. |
| Active token yet wrong object owner/tenant. | Object-level authorization. | **403** or **404** if API hides resource existence; do not turn into expired. |
| AS introspection returns HTTP 401 for RS client credentials. | AS rejected RS caller, not user token. | **Fail closed**; classify as dependency/config error, do not label expired. |
| AS times out or returns 5xx. | No reliable active verdict. | **Fail closed**, possibly **503** via custom handler; do not assume framework returns 503 automatically. |
| Gateway timed out waiting for upstream. | Gateway/network deadline. | Gateway may return **504**; does not prove access token is invalid. |
| Refresh grant rejected by AS. | Token endpoint handles refresh token/grant. | **OAuth error `invalid_grant`** on Client↔AS, not API `invalid_token`. |

**HTTP codes must be decided by the right layer.** Never mechanically turn an AS introspection HTTP 401 into the Client's HTTP 401 `invalid_token`: the AS may be rejecting **the Resource Server's own credentials**.

## 6. RFC 6750 Bearer challenges to distinguish

### A. Request sent no token

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
```

Response may be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

When **no authentication information is present**, RFC 6750 recommends omitting detailed token error info. In particular, **never say expired** when no token was ever received.

### B. Request has credential yet token is invalid/expired

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXPIRED_DEMO
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

### C. Client uses two token transmission methods simultaneously

```http
GET /orders/42?access_token=OPA_QUERY_DEMO HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_HEADER_DEMO
```

RFC 6750 **forbids using multiple methods to send Bearer credentials in the same request**. Depending on parser/policy, this can be `invalid_request`/400. **Never permit query-parameter tokens** in modern APIs due to risks in logs, browser history, referrers, and analytics; accept only `Authorization: Bearer` over TLS.

### D. Active token yet insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

This error is an **authorization failure** and should not cause the Client to blindly refresh tokens. Depending on policy, the Client may need a different consent/scope flow; permissions cannot be elevated using the old refresh token alone.

## 7. Do not put internal causes or tokens into error responses

Responses should give **enough information for the Client to act**, while never disclosing:

- Raw access/refresh tokens, `Authorization` headers, or linkable token hashes.
- Introspection client ID/secret, internal AS URIs, stack traces/SQL/KeyStore details.
- `sub`, email, tenant, or client metadata of a rejected token unnecessarily.
- Token usage counts, exact revocation timestamps, or special grant state if creating a token oracle.
- Reasons for `active:false` that the AS did not share with the RS.

### `error_description` is optional

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

A short, non-sensitive description may be added:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="Token is invalid"
```

**Never use `error_description="User usr_17 token revoked at ... by admin ..."`**. Headers must follow proper escaping/quoting; concatenating Client input carelessly risks HTTP header injection. Leverage framework entry points/encoders instead of uncontrolled string concatenation.

## 8. OAuth error codes must not swap meaning across HTTP layers

A system typically has multiple endpoints returning JSON errors:

| Endpoint | Actor | Error type |
|---|---|---|
| **Protected API `/orders`** | OAuth Client → RS | Bearer `invalid_token`, `insufficient_scope`, `invalid_request`; corresponding HTTP statuses. |
| **Introspection `/introspect`** | RS → AS | HTTP 200 + `active:false` for inactive tokens, or HTTP errors for introspection caller/protocol. |
| **Token `/token` refresh grant** | OAuth Client → AS | `invalid_grant` when refresh token/grant invalid; `invalid_client` on wrong Client auth. |
| **Token revocation `/revoke`** | OAuth Client/authorized caller → AS | RFC 7009 may return success even for invalid tokens to reduce disclosure. |

### Example invalid refresh token

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

This is a response **from the token endpoint** when the Client performs a refresh grant, not an Orders API message about an access token. **Never return `invalid_grant` directly from a Resource Server** merely because an access token is inactive.

### Revoked tokens are also not 403

If the AS returns `active:false` because a token was revoked, the credential is no longer accepted: **401 invalid_token** normally applies. `403 insufficient_scope` applies only after a token is authenticated yet lacks specific permissions.

## 9. Where does Spring Security Servlet process Bearer tokens?

Typical flow with an opaque Resource Server:

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken"]
    C --> D["OpaqueTokenAuthenticationProvider"]
    D --> E["OpaqueTokenIntrospector.introspect(A)"]
    E --> F{"AS result"}
    F -->|"active=true"| G["OAuth2AuthenticatedPrincipal"]
    G --> H{"audience/scope/tenant/domain policy"}
    H -->|"allowed"| I["Controller/service"]
    H -->|"denied"| J["403 / policy response"]
    F -->|"active=false"| K["Invalid credential -> 401 Bearer challenge"]
    F -->|"AS error/timeout"| L["Fail closed; dependency error handling"]
```

**`BearerTokenAuthenticationFilter`** looks up the Bearer credential via `BearerTokenResolver`. **`OpaqueTokenAuthenticationProvider`** uses `OpaqueTokenIntrospector` to build a principal when the AS recognizes the token; filter chains/method security then evaluate permissions.

### Trio of responsibilities

1. **Introspector**: states whether the token is authenticated by the AS (and provides attributes).
2. **Authentication entry point**: sends the HTTP challenge when authentication fails.
3. **Access denied handler**: handles requests that authenticated yet were denied permission.

When customizing one layer, preserve the information required by the other two layers.

## 10. Configuring Spring Boot Resource Server with opaque tokens

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

**These are the RS's credentials for calling AS introspection**, not a user's refresh token or `client_id`. Secrets must come from a Secret Manager/protected environment variables, never committed to Git.

### Filter protecting the API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));
        return http.build();
    }
}
```

**`opaqueToken(opaque -> {})`** tells Spring Security to use opaque token configuration with defaults from beans/properties. In compatible versions `Customizer.withDefaults()` may be used. HTTP GET checks `SCOPE_orders:read`; other methods are denied. For APIs with browser cookies/sessions, CSRF requires its own threat model; do not blindly disable CSRF.

### Does Spring automatically return 503 on introspection timeout?

**It cannot be assumed every version/configuration returns 503.** Exceptions from HTTP introspection may be mapped by the framework through the authentication failure pipeline; if you want **503 Service Unavailable** separating dependency failures from `invalid_token`, an **exception taxonomy + handler** tested on the exact stack is required. Never alter mappings by catching every exception and returning a successful principal.

## 11. Entry point and AccessDeniedHandler in Spring Security

Spring Security includes Bearer-specific components:

- `BearerTokenAuthenticationEntryPoint`: emits authentication challenges when tokens are rejected, including Bearer `invalid_token` for matching exceptions.
- `BearerTokenAccessDeniedHandler`: handles post-authentication access denied, potentially emitting `insufficient_scope` per authentication state and framework policy.

### Explicit component configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiWithBearerHandlers(HttpSecurity http)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> {})
            .authenticationEntryPoint(
                new BearerTokenAuthenticationEntryPoint())
            .accessDeniedHandler(
                new BearerTokenAccessDeniedHandler()));
    return http.build();
}
```

**This example is a standalone configuration replacing the filter chain in Section 10** — do not add two overlapping `SecurityFilterChain`s into one sample application. By default Resource Server usually already configures Bearer handlers; explicit wiring highlights the extension points rather than requiring both to be declared every time.

### Preserve accurate exception semantics

When the AS returns `active:false`, the introspector must signal an invalid token via the appropriate Spring Security API. **Do not throw an arbitrary `AuthenticationException` expecting the Bearer entry point to emit `invalid_token`**; verify exception classes/causes and your version's contract.

### A common mistake about `@ControllerAdvice`

Many authentication errors occur **before the Controller**, inside the Servlet Filter chain. Pure MVC `@ControllerAdvice` **is not guaranteed to catch them**. To customize Bearer authentication bodies/statuses, use **`AuthenticationEntryPoint`** or failure handling at the Spring Security filter layer while keeping standard `WWW-Authenticate`.

## 12. Fail-closed policy when unsure whether the token expired

A Resource Server may encounter:

```text
Client request with Bearer A
    |
    +-- AS returned active:true + trusted metadata
    |     -> check exp (when available), audience, scopes, tenant, owner
    |
    +-- AS returned active:false
    |     -> reject A; Bearer invalid_token
    |     -> do NOT claim certainly expired
    |
    +-- AS credentials invalid / HTTP 401
    |     -> AS dependency/RS configuration failure
    |     -> reject request; do NOT tell client "your token expired"
    |
    +-- AS timed out / 503 / TLS error
          -> no new trusted result
          -> reject unless permitted verified cache entry is still fresh
          -> dependency error, not proof of expired token
```

**Fail closed** means granting no access without valid active evidence. **Accurate operational error classification** is a separate responsibility: an AS outage should not be misleadingly reported as token expired, as that causes futile Client refreshes or re-logins.

### Distinguishing two statements

- **"The Resource Server could not verify the token yet"** — introspection/network incident, not an invalid-token verdict.
- **"The Authorization Server confirmed the token is inactive"** — a valid auth decision; the RS rejects the credential.

When customizing error mapping, ensure exceptions never cause Spring Security to **skip authorization**. Test that protected Controllers/services **never execute** when the AS fails.

### AS HTTP 401 and Client HTTP 401 do not share meaning

If introspection caller `orders-rs` uses a wrong secret, the AS may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

That is an error of the **Resource Server authenticating to the Authorization Server**, not an expired Client access token. The RS must never pass the AS's raw `WWW-Authenticate: Basic` to the Client or leak the RS client ID/secret.

## 13. Expiration boundary: `now >= exp` and clock skew

Suppose AS introspection returns:

```json
{
  "active": true,
  "exp": 2000000600,
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

`exp` is Unix epoch seconds. A common policy: a token is **not accepted at `now >= exp`**. Yet to interoperate reliably, consider how the AS defines validity, timezone irrelevance of epoch seconds, clock skew between AS–RS, caching, and request latency.

### Measuring time with the right clock

| Measurement needed | Appropriate time tool |
|---|---|
| Compare `exp`/`nbf` against current time | **Trusted wall clock**, UTC/`Instant` (epoch). |
| Measure elapsed HTTP introspection timeout | **Monotonic clock**/HTTP client deadline, e.g. `System.nanoTime()` for duration. |
| Check local cache TTL | Monotonic ticker/elapsed time + bounds from `exp`. |
| Audit rejection timestamp | Host synchronized clock, never used for elapsed timeout math. |

**Do not treat the user's timezone as part of `exp`**: epoch seconds represent an absolute instant. DST/timezone bugs often arise when parsing timestamps into local datetimes before converting back.

### Boundary example

```text
exp = 2000000600

now = 2000000599 -> token may be within exp window
now = 2000000600 -> token at expiration boundary
now = 2000000601 -> token past expiration

Other rules (revocation, nbf, audience) may still reject earlier.
```

**`now < exp` does not prove active by itself.** If the AS returns inactive due to revocation, no local `exp` math may override the AS. When introspection metadata includes `exp`, the RS/cache must still ensure **clearly expired tokens are not used**.

### Is clock-skew leeway permitted?

Some systems allow **bounded leeway** to absorb clock drift, yet that must be an **explicit AS–RS policy**, never adding arbitrary minutes whenever 401s appear. If strict revocation/expiry is required, adding leeway can violate SLAs. Check clock drift/NTP and boundaries instead of extending permissions.

## 14. Introspection response `exp` may be absent

RFC 7662 does not require the `exp` field. An AS may return:

```json
{
  "active": true,
  "sub": "usr_demo_42",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

**This does not necessarily violate RFC 7662**, yet the RS cannot learn an expiration timestamp from that response to bound caches by `exp`. You must:

1. Trust AS `active:true` **for the current request** over the authenticated channel.
2. If storing a positive cache, establish an **explicit cache-freshness contract** between AS and local security policy; otherwise, **do not cache** or cache only as permitted by contract.
3. Never assume `exp = now + 1h` simply because the Client saw `expires_in` elsewhere without RS verification.
4. Never equate refresh token lifetime with access token lifetime.
5. If the API requires `exp` per an internal profile, fail closed when missing/wrong-type and fix the AS contract.

### Spring attributes may already be type-normalized

Spring Security adapters may convert `exp` from epoch seconds to `Instant` or another metadata representation depending on version/implementation. Never hardcode:

```java
// ANTI-PATTERN: Giả định mọi introspector luôn trả Long.
Long exp = principal.getAttribute("exp");
```

Define an **adapter/validator with a clear type contract** and test against the real AS. If adding a custom AS introspector, enforce `active` Boolean strictly, check `exp`/`aud`/`scope` types, and never silently discard schema-invalid fields.

## 15. Positive cache: expired tokens must not be "resurrected" by cache

An RS can cache introspection responses to cut network latency, yet a cached `active:true` is merely a **past verified decision**.

```text
T0: AS introspect(A) -> active=true, exp=T0+60s
T0+5: RS caches principal for at most 10s.
T0+10: Cache entry expires; next request re-introspects A.
T0+60: Token reaches expiration.
T0+61: RS must not accept A using any old active cache.
```

### Bounding TTL

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_cache_ttl = min(
    locally_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if AS_response_has_Cache_Control_no_store:
    do_not_cache()
```

`AS_permitted_ttl`/`revocation_freshness_budget` are **deployment policies**, not mandatory JSON fields in RFC 7662. If using a positive cache while the AS response carries `Cache-Control: no-store`, do not cache derived principals against policy.

### Mistake: resetting TTL on every hit

```text
expireAfterAccess(30 minutes) on active token metadata

Request every minute -> cache never expires
Even after token exp -> stale principal may be accepted
```

For authentication caches, **never use sliding expiration to extend trust beyond the absolute validity deadline**. Caches vary in lifecycle by implementation, yet must calculate `min(cache TTL, exp, revoke SLA)` per entry.

### Cache hits still require authorization checks

```text
valid positive cache hit
  -> check freshness and exp
  -> validate trusted issuer/AS and audience
  -> enforce scopes
  -> verify tenant and object ownership
  -> validate DPoP/mTLS proof if token sender-constrained
  -> perform protected operation
```

A cache entry verifying the token is active does not mean **every object permission still holds**. Object ownership and roles can change before the entry expires.

## 16. Negative cache `active:false` must not cause false "expired" errors

An AS may return inactive due to expiration, revocation, not-yet-valid, insufficient RS permissions, or issuance replication lag. If the RS retains negative markers too long:

```text
T0: AS primary issues token A.
T0+10ms: Client uses A.
T0+20ms: AS replica has not seen issuance -> active=false.
T0+25ms: RS negatively caches A for 5 minutes.
T0+100ms: AS replica catches up -> active=true.
T0+1min: Client is still denied because stale negative cache.
```

**A brief replication lag can turn into minutes of false 401s** if a negative cache has an unjustified TTL.

### Cache only genuinely inactive responses when AS permits

- Treat only **HTTP 200 + strict Boolean `active:false`** as a candidate.
- Never cache **AS timeouts, HTTP 401 due to RS credentials, 429, 5xx, or malformed JSON** as inactive.
- Respect `Cache-Control: no-store` and AS policies.
- Negative TTL is usually very short/zero; cache only with a clear AS–RS freshness contract.
- Cache keys include **issuer/AS, RS caller, audience, tenant/policy namespace** when those affect the verdict.
- Never use raw tokens as readable cache keys/logs; consider **keyed HMAC lookups** and quota/`maximumSize`.

**`active:false` does not grant permission to send a confident "expired" message to the Client.** The Client can receive standard `invalid_token` without the RS needing to know the exact cause.

## 17. Early token revocation vs. expiration: same API error, different operations

The AS may revoke token A at `T0+10`, even though `exp=T0+600`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer A at T0+5
    RS->>AS: introspect(A)
    AS-->>RS: active=true
    AS->>AS: Revoke A at T0+10
    C->>RS: Bearer A at T0+12
    RS->>AS: introspect(A), if no permitted fresh cache
    AS-->>RS: active=false
    RS-->>C: 401 Bearer invalid_token
```

**From an API standpoint**, both revoked and expired can be reported via `invalid_token`. **From an operational standpoint**:

- Expiration is expected per token lifetime.
- Revocation may respond to logout, credential leakage, disabled users, or tenant suspension.
- A sudden burst of revoked tokens can indicate a security incident rather than normal Client refreshes.
- Positive caching can extend how long a revoked token remains accepted by an RS up to the TTL; that is the **revocation consistency/freshness window**.

### Do not use the token revocation endpoint as an expiry probe

**RFC 7009** handles revoking tokens, not checking expiration for RSs. The revocation endpoint may return **success even when a token is already invalid/unknown** to avoid state disclosure; never use it to distinguish expired from revoked in API runtime.

### When should the refresh token be revoked?

If a token was stolen, rotate/revoke the grant or refresh token per AS policy to prevent minting more access tokens. Yet an RS seeing an expired access token **has no authority to revoke the entire session** or force logout without an explicit policy.

## 18. How should an OAuth Client handle `401 invalid_token`?

A well-designed Client does not infinitely retry the same expired access token:

```text
GET protected API with access token A
    |
    +-- 200 success -> use response
    |
    +-- 401 with Bearer invalid_token
    |      |
    |      +-- Has refresh capability?
    |      |      +-- YES -> one controlled refresh attempt
    |      |      |         -> if successful, retry safe request once using B
    |      |      |         -> if invalid_grant, re-authorize as appropriate
    |      |      +-- NO  -> start proper OAuth authorization flow
    |      |
    |      +-- After retry still invalid -> stop, surface session state
    |
    +-- 403 insufficient_scope -> do not blindly refresh
    |
    +-- 503/504 AS dependency outage -> do not blindly refresh tokens
```

**Not every HTTP 401 from every website is Bearer `invalid_token`.** Clients must inspect the API contract and `WWW-Authenticate` challenge for the right origin/resource. Never build a state machine by parsing `error_description` prose since wording and languages can vary.

### Retry requests only when safe

After refreshing token B:

- **GET/idempotent operations** can be retried in a controlled way if request semantics permit.
- **Payment, order, or transfer POSTs** must never be blindly replayed merely on 401; the request may have traversed layers or timed out with unknown side effects.
- For APIs supporting **`Idempotency-Key`**, retry per contract with the same key, verifying duplicate handling and authorization.
- If a response is ambiguous (timeout/network reset), never assume the request definitely did not run.

**Token refresh never resolves missing scope/owner/tenant.** Do not elevate privileges simply because a new access token was issued.

## 19. Client pseudocode: refresh once and bound retries

TypeScript example of **trusted Client application pseudocode**, where `tokenStore` and `refreshAccessTokenSafely()` are implemented by the system per authorization grant/secret management:

```typescript
type ApiResult = {
  status: number;
  body: unknown;
  bearerInvalidToken: boolean; // Derived from a trusted challenge parser.
};

interface TokenStore {
  accessToken(): string;
  updateAccessToken(token: string): void;
}

declare const tokenStore: TokenStore;
declare function refreshAccessTokenSafely(): Promise<string>;
declare function callOrdersApi(accessToken: string): Promise<ApiResult>;

async function getOrdersWithOneRefresh(): Promise<ApiResult> {
  const first = await callOrdersApi(tokenStore.accessToken());
  if (first.status !== 401 || !first.bearerInvalidToken) {
    return first;
  }

  // A production client should share this promise across concurrent calls.
  const freshAccessToken = await refreshAccessTokenSafely();
  tokenStore.updateAccessToken(freshAccessToken);

  // GET is idempotent in the intended API contract; one retry only.
  return callOrdersApi(freshAccessToken);
}
```

**Do not cite this snippet as proof refresh tokens can be safely stored in `localStorage`.** For browser apps, token storage must follow the OAuth Browser-Based Apps BCP and threat model; **Backend-for-Frontend (BFF)** keeping tokens server-side is a strong option to reduce exposure.

### Do not inspect opaque tokens by decoding

Clients may read `expires_in` upon AS token issuance to predict when to refresh proactively, yet must never base64-decode opaque tokens to read `exp`. Prediction **never replaces** handling `401 invalid_token` because tokens can be revoked early.

### Parse Bearer challenges accurately

`WWW-Authenticate` can contain **multiple authentication schemes/challenges**, commas inside quoted strings, and escaped characters. Never rely on a naive `includes("invalid_token")` check across arbitrary responses as a security guarantee; use a parser following HTTP authentication grammar or a trusted API client library while verifying origin/status.

## 20. Refresh token endpoint: `invalid_grant` does not equal access token `invalid_token`

A Client may call:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rf_DEMO_REFRESH_TOKEN
```

When the refresh grant is valid:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "opa_NEW_DEMO_TOKEN_B",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "rf_NEW_ROTATED_DEMO_TOKEN"
}
```

When the refresh grant is invalid:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

**`invalid_grant`** is an **OAuth token endpoint** error: the refresh token may be expired, revoked, already used (rotation/replay), bound to another Client, or the grant invalid. It is **not** an Orders API Bearer challenge.

### Refresh token rotation

If the AS enables **rotation**, one refresh returns a new refresh token and invalidates the old one. Clients must **persist rotation atomically**, preventing two tabs/threads from using the old refresh token simultaneously and triggering reuse/replay detection.

**Never send a refresh token as an access token** in `Authorization: Bearer` to the Resource Server. Access tokens and refresh tokens have **different audiences/roles/retention**.

### When the refresh token also expires

The Client must initiate an appropriate OAuth authorization flow (e.g., Authorization Code + PKCE), never auto-logging in with stored username/password or re-sending the refresh token infinitely. UI/session behavior depends on the application, yet the RS **never dictates** that a 401 access token always requires user login.

## 21. Multiple concurrent 401s: refresh thundering herd

An SPA may fire 20 HTTP calls right when token A expires. If every request gets 401 and calls the refresh grant:

```text
20 API requests
  -> 20 x 401 invalid_token
  -> 20 refresh requests using the same refresh token R
  -> First rotation succeeds, 19 reuse attempts fail
  -> Client clears session or re-auth loops
```

### Per-session single-flight refresh

```typescript
let pendingRefresh: Promise<string> | null = null;

async function refreshOnce(): Promise<string> {
  if (pendingRefresh !== null) {
    return pendingRefresh;
  }

  pendingRefresh = refreshAccessTokenSafely();
  try {
    return await pendingRefresh;
  } finally {
    pendingRefresh = null;
  }
}
```

**The snippet above coalesces only within a single JavaScript runtime.** Multiple browser tabs/processes or multiple BFF nodes need synchronization over session/rotation state; never use one global promise across different users. Also, each API call must check **access token version** before refreshing: if another request already obtained token B, use B rather than refreshing again.

### Retry bounds

- **At most one refresh attempt per invalid-token episode** per client policy and token/session state.
- **Never retry infinitely** when the AS returns `invalid_grant`, HTTP 429, 503, or network timeouts.
- **Never self-escalate permissions** on 403 insufficient_scope.
- For non-idempotent writes, enforce strict idempotency/cancellation contracts.
- Never log or display refresh tokens in consoles/error telemetry.

## 22. Browsers, BFFs, and protecting refresh tokens

If browser JavaScript directly holds access/refresh tokens, XSS or malicious extensions can read credentials depending on storage. A **Backend-for-Frontend (BFF)** can keep tokens and refresh secrets server-side, giving the browser a session cookie with:

- `HttpOnly` so ordinary JS cannot read the cookie.
- `Secure` for HTTPS transport.
- `SameSite` aligned with designed browser/navigation flows.
- CSRF protection on state-changing requests when cookies are sent automatically.
- Session rotation/fixation protection, TTL, and logout/revocation policies.

### BFF flow when the backend access token expires

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as Backend For Frontend
    participant AS as Authorization Server
    participant RS as Resource Server
    B->>F: GET /orders with secure session cookie
    F->>RS: Bearer access token A
    RS-->>F: 401 Bearer invalid_token
    F->>AS: Refresh grant with server-held credential
    AS-->>F: Access token B (+ rotated refresh token)
    F->>RS: Retry permitted GET with token B
    RS-->>F: 200 orders
    F-->>B: 200 orders
```

**Not every 401 has to trigger a refresh**: if the error came from a token revoked in a security incident or an invalid refresh grant, the BFF must stop per policy, handle the session, and avoid looping.

### Query/path/fragment are unsafe places to store tokens

Never return tokens in redirect URLs, queries, fragments, or error reporting to "work around" expired errors. Browser history, Referer headers, analytics, logs, and session recordings can leak Bearer credentials; use Authorization headers over TLS for API calls and standard OAuth flows for token issuance.

## 23. Gateways and proxies: preserving authentication semantics

A request may cross multiple layers:

```text
Client -> Edge Gateway -> API Gateway -> Resource Server
                                             |
                                             v
                                        Introspection AS
```

Gateways must distinguish:

- **RS returns 401 Bearer invalid_token** because the token is inactive;
- **RS returns 403** because authentication succeeded yet authorization is insufficient;
- **RS returns dependency error** when the AS is unavailable;
- **Gateway itself returns 504** because upstream exceeded its deadline;
- **Gateway verified the token at the edge** and passed a trusted identity assertion to the backend.

### Transformations a Gateway should NOT make

| Misconfiguration | Consequence |
|---|---|
| Map every upstream 401 to 403. | Client does not know credential is invalid and cannot handle refresh properly. |
| Map every upstream 403 to 401. | Client refreshes futilely, potentially triggering a request storm. |
| Map AS timeout to 401 `invalid_token`. | Conflates outage with invalid credentials, causing refresh/login loops. |
| Strip RS `WWW-Authenticate` without a replacement contract. | Loses Bearer challenge info needed by Clients to classify errors. |
| Forward AS introspection's `WWW-Authenticate: Basic` to Client. | Leaks internal auth layer and misleads on required credentials. |
| Auto-retry state-changing APIs after 401/504. | Risks duplicate side effects without an idempotency contract. |
| Cache user A's 401 and return it to user B. | Breaks cache isolation, leaks error data. |

### Gateway validating tokens instead of the RS?

If the Gateway performs introspection and forwards identity:

```text
Gateway:
    verify active, audience, scope according to gateway policy
    -> signed/internal authenticated context
Backend:
    verify trusted gateway identity and assertions
    -> own tenant/object-level authorization
```

The backend **must not trust `X-Verified-User`/`X-Tenant` self-asserted from the Internet**. The Gateway must strip/overwrite incoming assertion headers, protect the Gateway→backend channel with mTLS/service identity or signed assertions, and leave no public bypass path to the backend.

**Audience `api://gateway` does not automatically grant permission at every backend.** In systems needing separate audiences, consider token exchange or verified delegation profiles rather than dropping audience checks.

## 24. HTTP caches and browser CORS for `401` errors

A 401 response may pass through CDNs, proxies, browsers, and Client libraries. Prevent:

1. **Shared caches returning one user/token's 401 to another user/token**.
2. Error bodies containing sensitive data getting cached or captured by analytics.
3. Cross-origin browser Clients failing to read `WWW-Authenticate` due to missing CORS exposed headers.
4. Access tokens appearing in URL queries to work around browser headers/CORS.

### Cache-Control for error responses

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Vary: Authorization
```

**`no-store`** is the safe direction for credential-related API responses, especially when bodies hold context. `Vary: Authorization` does not replace `no-store` if policy forbids caching. Never rely on "browsers probably won't cache 401" as a guarantee.

### CORS when JavaScript Clients need to read challenges

For **approved allowed origins** and matching CORS policies, the server may expose:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

**This is not a header to add unconditionally to every API.** CORS is not authentication: token and scope verification remain mandatory. For credentialed requests, `Access-Control-Allow-Credentials`/origin config must obey browser rules; never use wildcard origins arbitrarily. If the frontend runs same-origin/via BFF, cross-origin header exposure may be unnecessary.

### Do not put error codes in token-bearing redirect queries

Wrong:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login?access_token=opa_SECRET&reason=expired
```

Bearer tokens in URLs risk leakage via logs/history/referrers. OAuth Clients should handle HTTP 401 within the application protocol, never building redirects containing raw tokens.

## 25. Multi-tenant, issuer, and audience: wrong context is not expiration

Suppose AS introspects:

```json
{
  "active": true,
  "iss": "https://auth.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "exp": 2000000600
}
```

If the Client sends Acme's token to Payments API or Globex routes:

```text
Token is active != token is intended for every Resource Server.
Wrong issuer/audience/tenant -> reject according to resource policy.
Do not report "expired" merely because local validation rejected it.
```

### Distinct errors to separate

| Condition | Semantics |
|---|---|
| Token expired/revoked/unknown at AS. | Token inactive, `invalid_token`. |
| Active token yet wrong audience. | Credential not intended for this RS; do not label missing scope or expired. |
| Active token, right audience, missing scope. | Authorization failed; `insufficient_scope`/403 appropriate. |
| Active token, right scope yet wrong tenant/owner. | Domain/object authorization failed; 403 or 404 per privacy policy. |
| Opaque token from issuer A sent to AS B. | Wrong AS routing; do not probe multiple ASs to "find where it's active." |

**Do not decode opaque tokens to find `iss` like JWTs.** With multi-AS setups, introspection endpoint selection must come from a **trusted resource/tenant registry** before sending the raw token; then check issuer/tenant/audience metadata per AS–RS contract.

### Caching wrong-context errors

A token `active:true` at AS A yet wrong audience at RS B **should not be cached as globally `active:false`**. If RSs share a negative cache keyed by raw token, it could wrongly reject a valid token at RS A.

## 26. DPoP and mTLS: invalid proof is not expired token

An opaque access token may be **Bearer** or **sender-constrained**. With DPoP per RFC 9449, the Client presents the access token and a proof JWT:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_DEMO_TOKEN
DPoP: <SIGNED_PROOF_JWT>
```

An expired token must never be accepted even with a valid proof. Conversely, **missing/wrong proof signature, `htm`/`htu`/`ath`, `jti`/nonce, or key binding** is a sender-proof error, not proof that `exp` elapsed.

### Matrix

| Token state | Sender proof | RS behavior |
|---|---|---|
| Active token, valid proof, right audience/scope. | Valid. | May allow after authorization. |
| Expired token, valid proof. | Valid. | **Deny** because token is inactive. |
| Active token, invalid proof. | Invalid. | **Deny**, do not report as expired. |
| AS timeout, valid proof. | Valid. | **Fail closed** if lacking permitted fresh cache; proof does not replace introspection. |

RFC 9449 also defines DPoP-specific error codes/protocol handling such as `invalid_dpop_proof` or nonce challenge `use_dpop_nonce` by endpoint/context. **Do not force every DPoP failure into an "expired" message**; evaluate the profile and specific Spring integration.

### mTLS certificate-bound access tokens

With RFC 8705, the RS verifies the caller certificate and checks the `cnf["x5t#S256"]` thumbprint binding when required. A certificate mismatch does not mean the token expired. **Never use RS→AS introspection mTLS as proof that Client→RS possesses the private key**; they are two distinct authentication channels.

## 27. Telemetry: measuring expired tokens without fabricating causes

A monitoring dashboard often asks for "expired token rate." With opaque tokens, **if the RS sees only `active:false`, it cannot know what percentage truly expired**. Use the `expired` label only when **reliable evidence exists from AS/contract or verified timestamps**.

### Suggested metrics

| Metric | Suggested bounded labels | Meaning |
|---|---|---|
| `resource_authentication_outcome_total` | `accepted, invalid_token, missing_token, dependency_error` | Authentication outcome at RS. |
| `resource_authorization_outcome_total` | `allowed, insufficient_scope, tenant_denied, owner_denied` | Post-authentication authorization. |
| `introspection_outcome_total` | `active, inactive, timeout, as_http_error, protocol_error` | AS call outcome. |
| `introspection_duration_seconds` | `as_cluster, result` | Remote call latency percentiles. |
| `introspection_cache_hit_total` | `positive, negative` | Cache utilization. |
| `client_refresh_outcome_total` | `success, invalid_grant, throttled, dependency_error` | Refresh outcome at Client/BFF. |
| `auth_invalid_token_evidence_total` | `verified_expired, revoked_if_proven, unspecified_inactive` | Granular breakdown only when AS genuinely supplies data. |

**Metric names are illustrative designs**, not default Spring Security metrics. Never attach raw tokens, `sub`, emails, full IPs, unbounded tenant IDs, or request IDs as metric labels.

### A redacted audit event example

```json
{
  "event": "resource_authentication_failed",
  "service": "orders-api",
  "reason": "as_inactive_unspecified",
  "http_status": 401,
  "bearer_error": "invalid_token",
  "as_cluster": "auth-primary",
  "request_id": "req-demo-4a7"
}
```

**`reason="as_inactive_unspecified"`** is more truthful than `reason="expired"` when the AS only returns `active:false`. A user seeing 401 need not know how the RS classifies reasons internally; never leak detailed audit reasons in Client responses.

### Incident signals to watch

- 401 `invalid_token` rises while AS issuance/refresh stays healthy: check clocks/caches/token routing.
- AS 5xx/timeouts rise alongside users "constantly re-logging in": outages may be mis-mapped to 401 expired.
- Refresh `invalid_grant` spikes abnormally: possible refresh token rotation race or grant revocation.
- RS `exp` disagrees with AS: check type mapping, NTP, and cache policy.
- 403 mapped to 401 after Gateway deploy: Clients may enter a refresh storm.

### Do not log full `WWW-Authenticate` if arbitrary input was embedded

Logging error type/route/trace ID is enough; if logging challenge headers, sanitize them and ensure no tokens/user data appear. Also never log `token=...` POST form bodies sent to AS introspection.

## 28. Layer-by-layer error semantics testing strategy

To prove the application handles expired tokens properly, a single unit test checking `now >= exp` is not enough. Test:

| Layer | What is tested | What remains unproven |
|---|---|---|
| **Unit time policy** | `exp` boundary, clock skew/leeway, TTL. | What the real AS returns for expired tokens. |
| **Unit Bearer error classification** | Correct mapping for inactive/insufficient scope/dependency. | Whether the HTTP filter actually sends `WWW-Authenticate`. |
| **HTTP AS adapter test** | `active:true/false`, malformed JSON, AS 401/503/timeout. | Whether the protected Controller stayed unexecuted. |
| **Spring Security integration** | Bearer filter/provider/entry point, 401/403, and headers. | Whether Gateway/CDN preserves responses. |
| **Client/BFF integration** | Single refresh, rotation, invalid_grant, safe-op retry. | Cross-region AS revocation propagation. |
| **Gateway/E2E/chaos** | CORS, forwarded headers, 504 timeout, cache leakage. | All type mappings/expiry policies without a fake clock. |

### Key assertion suite

1. **`active:false` → no successful `Authentication`**, protected methods do not execute.
2. **401 `invalid_token`** with right challenge for AS-rejected tokens, never confused with 403.
3. **Missing scope → 403**, no automatic refresh.
4. **AS HTTP 401/timeout/503 → no principal created** and never cached as expired.
5. **Positive cache never exceeds `exp`**, never extends on hits.
6. **Client refresh token rotation never runs in parallel** using old refresh tokens.
7. **Zero business side effects** on authentication failures, including payment/refund POSTs.
8. **Zero raw access/refresh token or RS secret leaks** in headers, bodies, logs, and traces.

## 29. Spring Security integration test: AS `active:false` yields RS `401`

To verify real semantics, use **WireMock** as a fake introspection AS. Setup includes:

- Spring Boot Resource Server starter and Spring Security Test.
- WireMock in test dependencies.
- `SecurityFilterChain` protecting `GET /orders/**` as in Section 10, or an equivalent chain in the test app.
- AS URI/credentials overridden via Spring `@DynamicPropertySource`.

### JUnit + MockMvc + WireMock

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ExpiredOpaqueTokenHttpTest {

    private static final WireMockServer AS =
            new WireMockServer(options().dynamicPort());

    static {
        AS.start();
    }

    @DynamicPropertySource
    static void introspectionConfiguration(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-secret-not-production");
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Autowired
    MockMvc mvc;

    @Test
    void inactiveTokenProducesBearerInvalidTokenChallenge() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .header("Authorization", "Bearer opa_FAKE_EXPIRED"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string("WWW-Authenticate",
                    containsString("error=\"invalid_token\"")));

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect")));
    }
}
```

**Meaning and limits:** the test proves **AS saying token inactive** leads to a Bearer invalid-token challenge. It **does not prove the token truly expired**, since the stub simply returns `active:false`; the test name illustrates API handling when an access token is rejected. Use localhost HTTP endpoints for tests only; production uses HTTPS/TLS. When an app defines a custom `OpaqueTokenIntrospector` bean, override **the app's bean** rather than properties alone if auto-config is unused. If the project has a custom `AuthenticationEntryPoint`, assert body/challenge against that exact contract.

### Extending the test to distinguish 403 insufficient scope

Swap the stub:

```java
AS.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "scope": "profile:read",
          "sub": "usr_demo_42",
          "aud": ["api://orders"],
          "exp": 2000000600
        }
        """)));

mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
        .header("Authorization", "Bearer opa_FAKE_ACTIVE_NO_SCOPE"))
   .andExpect(status().isForbidden());
```

Here the AS confirms the token active, yet the route requires `SCOPE_orders:read`. The test expects **403**, not 401 expired. **Also** assert `WWW-Authenticate` per the exact Spring Security version and access denied handler; never check HTTP status alone.

**Note:** the example `exp` is a synthetic timestamp that may be past or future depending on when the test runs; generate a dynamic future `exp` or omit the field in scope-focused tests to avoid time-dependent failures. **Do not tie the test's 403 result to expiration mechanics.**

## 30. Unit testing the `exp` boundary with a fixed Clock

An expiration boundary test should verify only the **time-policy function**, without pretending to be the AS source of active tokens.

### Expiration check function

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class AccessTokenExpiry {
    private AccessTokenExpiry() {}

    public static boolean isAtOrAfterExpiration(
            Instant expiresAt, Clock clock) {
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(clock);
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

### Testing before, at, and after the expiration boundary

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class AccessTokenExpiryTest {

    private static final Instant EXP =
            Instant.parse("2030-01-01T00:10:00Z");

    @Test
    void tokenStillBeforeExpirationBoundary() {
        Clock clock = Clock.fixed(EXP.minusSeconds(1), ZoneOffset.UTC);
        assertFalse(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }

    @Test
    void tokenExpiresAtExactBoundary() {
        Clock clock = Clock.fixed(EXP, ZoneOffset.UTC);
        assertTrue(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }

    @Test
    void tokenIsExpiredAfterBoundary() {
        Clock clock = Clock.fixed(EXP.plusSeconds(1), ZoneOffset.UTC);
        assertTrue(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }
}
```

**This function expresses a zero-leeway policy.** It **does not replace AS introspection**: tokens can be revoked before `EXP`, and each AS may define custom clock-skew/validity policies. With positive caches, enforce an absolute deadline before reusing a principal; never read `exp` as a hardcoded `Long` if the adapter supplies `Instant`.

### Related time/cache tests

- AS `active:false` even when `now < exp` → **deny**, never override with local clock checks.
- Positive cache still within TTL yet `now >= exp` → **grant no access**.
- Future `nbf` token → grant no access before `nbf` per AS/profile.
- Large clock skew between RS/AS → alert/reduce drift, never extend tokens arbitrarily.
- Wrong-type or missing `exp` field → handle per AS–RS profile, never invent expiration.
- `Cache-Control: no-store` → never cache metadata against policy.
- Newly issued token temporarily getting `active:false` from an AS replica → never negative-cache too long and cause false denials.

## 31. Client-side tests: one refresh, never loop forever

Important additional Client/BFF tests:

| Scenario | Expected Client behavior |
|---|---|
| GET receives 200. | Do not refresh. |
| GET receives 401 Bearer `invalid_token`, refresh succeeds. | Retry **once** with the new access token. |
| Retry with new token still receives 401. | Stop retrying, report auth state to application. |
| GET receives 403 `insufficient_scope`. | Do not auto-refresh to "re-request the same permission." |
| GET receives 503/504 due to dependency. | Do not treat as expired; back off within retry budget. |
| 20 GETs simultaneously get 401 in one session. | One in-flight refresh per session, not 20 refresh grant calls. |
| Refresh grant returns `invalid_grant`. | Stop refresh loop, transition to appropriate authorization flow. |
| AS enables refresh token rotation. | Persist new refresh token atomically; never reuse old token in parallel. |
| POST with side effects hits auth failure/timeout. | Never replay unconditionally; require idempotency contract. |
| Response lacks or has wrong Bearer challenge. | Never infer expired from a 401 status of another resource. |

### Pseudocode state-transition test

```text
Initial:
    accessToken = A
    refreshToken = R1
    state = AUTHORIZED

Event:
    API returns 401 Bearer invalid_token
    refresh(R1) -> returns accessToken B, refreshToken R2

Assertions:
    refresh called exactly once
    tokenStore.accessToken == B
    tokenStore.refreshToken == R2
    API GET retry uses B, not A
    retry count <= 1
    no raw R1/R2 appears in logs
```

**Never run tests with production refresh tokens.** These values are mock credentials; real end-to-end tests must use a test AS tenant and dedicated authorization policies.

## 32. Test matrix for access-token-past-expiration error semantics

| ID | Condition | Expectation |
|---|---|---|
| **E01** | Missing Bearer token on protected route. | 401 Bearer challenge; do not report expired. |
| **E02** | Bearer token past `exp` and AS returns inactive. | 401 `invalid_token`. |
| **E03** | AS returns `active:false` due to revocation. | 401 `invalid_token`, do not claim definitely expired. |
| **E04** | AS returns `active:false` for unknown token. | 401 `invalid_token`, do not leak whether token exists. |
| **E05** | AS returns `active:false` because RS is unauthorized to view token. | Deny, do not conclude revoked/expired. |
| **E06** | AS HTTP 200, `active:true`, right aud/scope/owner. | Request may succeed. |
| **E07** | AS HTTP 200, `active:true`, missing scope. | 403 `insufficient_scope` when appropriate. |
| **E08** | Active token yet wrong audience. | Deny; do not falsely report "missing scope" or "expired." |
| **E09** | Active token yet wrong tenant/owner. | 403/404 per policy, return no data. |
| **E10** | Malformed Bearer header. | `invalid_request` or matching parser failure; do not pretend expired. |
| **E11** | Multiple token transmission methods in same request. | Reject usage violating RFC 6750. |
| **E12** | `WWW-Authenticate` missing on Bearer 401. | Test detects contract violation. |
| **E13** | `error_description` contains raw token. | Privacy test fails. |
| **E14** | AS `active:false` yet RS treats HTTP 200 as active token. | Test catches fail-open. |
| **E15** | AS returns `"active":"false"` as a string. | Protocol error, no authentication. |
| **E16** | AS response lacks `active`. | Protocol error, no authentication. |
| **E17** | AS HTTP 401 due to wrong RS client secret. | Fail closed, dependency/config error, do not call user token expired. |
| **E18** | AS HTTP 429. | Fail closed per policy; do not negative-cache inactive. |
| **E19** | AS HTTP 503. | Fail closed; do not emit `invalid_token` due to outage. |
| **E20** | AS DNS/TLS/connect/read timeout. | Do not create principal; map dependency error properly. |
| **E21** | Gateway 504 before RS completes. | Do not infer expired token from 504. |
| **E22** | HTTP GET token expires 1s after issuance. | Boundary test with controlled clock. |
| **E23** | `now = exp - 1s`; still active. | No false-expiry from flipped comparison operator. |
| **E24** | `now = exp`. | Under zero-leeway policy, token is at expiration boundary. |
| **E25** | `now = exp + 1s`. | Deny per known expiration. |
| **E26** | `exp` missing in introspection response. | Do not invent TTL/expiry; follow AS contract. |
| **E27** | Spring returns `exp` as `Instant`, code casts to `Long`. | Test catches wrong type mapping. |
| **E28** | Positive cache entry remains yet `now >= exp`. | Deny; cache must not resurrect expired token. |
| **E29** | Positive cache `expireAfterAccess` extends indefinitely. | Test catches cache freshness violation. |
| **E30** | AS response `Cache-Control: no-store`. | Do not cache response/derived principal against policy. |
| **E31** | AS inactive negative-cached 10 minutes, then AS active. | Detects false denial and wrong TTL. |
| **E32** | AS timeout cached as `active:false`. | Test fails; do not cache dependency errors. |
| **E33** | Revoked token with non-invalidated positive cache. | Measure revoke→deny against SLA. |
| **E34** | Client gets 401 and refreshes successfully. | Retry safe operation once with new token. |
| **E35** | Client retry still gets 401. | Stop, no infinite refresh loop. |
| **E36** | Client gets 403 insufficient_scope. | Do not auto-refresh for same scope. |
| **E37** | Client gets 503 AS outage. | Do not auto-refresh and trigger thundering herd. |
| **E38** | Refresh grant returns `invalid_grant`. | Stop refresh, re-authorize per policy. |
| **E39** | 20 concurrent 401s in same session. | Single-flight refresh, avoiding rotation races. |
| **E40** | Refresh token rotation loses atomic update. | Test catches reuse/race error. |
| **E41** | Payment POST retried after timeout without idempotency. | Test detects duplicate side effects. |
| **E42** | CORS fails to expose `WWW-Authenticate` when needed. | Client cannot parse challenge; configure origin properly. |
| **E43** | Gateway turns upstream 403 into 401. | Test detects wrong error semantics. |
| **E44** | Gateway strips Bearer challenge. | Test detects loss of protocol info. |
| **E45** | Expired access token yet valid DPoP proof. | Deny because token is inactive. |
| **E46** | Active token yet wrong/missing DPoP proof. | Deny per sender proof; do not label expired. |
| **E47** | mTLS-bound token with wrong cert thumbprint. | Deny; do not turn into expired reason. |
| **E48** | Metrics label every `active:false` as expired. | Test/observability review detects wrong stats. |
| **E49** | AS client secret appears in exception response. | Security test detects leak. |
| **E50** | Token appears in redirect URL/query/log on 401. | Privacy/log test detects leak. |
| **E51** | Tenant A token mistakenly sent to tenant B's AS. | Test detects wrong egress; no token fishing. |
| **E52** | 403 object-denial occurs after DB update. | Test detects side effect prior to authorization. |

### Tests required before every release

Prioritize **E02–E05, E07, E14–E21, E24–E25, E28, E30, E32–E40, E43–E47, and E49–E52**. They catch four dangerous failure classes: **fail-open**, **wrong HTTP/OAuth semantics**, **refresh/retry storms**, and **credential leaks or unauthorized business mutations**.

**The test matrix defines requirements; tests were not executed during the documentation-writing STEP.** During implementation, adapt assertions/handlers to your actual Spring Security version, AS contract, and Gateway.

## 33. Runbook: abnormal spike in `401 invalid_token`

A sharp 401 spike can stem from genuinely short token lifetimes, or from mis-mapped AS outages, stale caches, clock skew, secret rotations, or a new deployment.

### Step 1: Pinpoint the exact failure layer

```text
API response = 401 Bearer invalid_token?
    |
    +-- No header / malformed Bearer?
    +-- AS returned active:false?
    +-- AS introspection unavailable and incorrectly mapped?
    +-- Positive cache expired while AS policy changed?
    +-- Wrong audience/issuer/tenant?
    +-- Client refresh rotation race?
    +-- Gateway rewritten status/challenge?
```

**Do not assert "all users got logged out"** from `invalid_token` counts alone. Check audits/AS outcomes to verify.

### Step 2: Cross-check timing and AS state

- Did token lifetime/`expires_in` recently change?
- Is AS introspection returning `active:false` or HTTP 401/5xx/timeouts?
- NTP and clock skew across AS, RS, gateway, and cache nodes?
- Is `exp` parsed into `Instant`/seconds correctly by the adapter?
- Did positive cache TTL exceed `exp`, or did negative cache stay stale too long?
- Are there abnormal token revocations or grant/client suspensions?
- Is there issuance replication lag between AS primary and replicas?

### Step 3: Check Client/BFF behavior

- Are Clients refreshing multiple times in parallel?
- Is refresh token rotation hitting reuse across multi-tabs/multi-BFF nodes?
- Did the gateway turn 403 into 401, triggering futile Client refreshes?
- Did frontend analytics record 503/504 as `invalid_token`?
- Were business POSTs retried without idempotency?
- Do tokens/secrets appear in consoles, URLs, APM, or debug logs?

### Step 4: Mitigate without lowering security standards

1. If **tokens truly expired**, let Clients obtain new tokens via permitted flows; never extend `exp` locally.
2. On **AS outage**, fix dependency/timeout/circuit/resilience; **never drop introspection** or return dummy principals.
3. On **stale negative cache**, reduce/disable cache per policy and re-introspect; never accept unverified tokens.
4. On **clock skew**, synchronize clocks and test boundaries instead of adding arbitrary leeway.
5. On **refresh storm**, use per-session single-flight, rate limits, and proper refresh rotation state.
6. If the **Gateway drops challenges**, fix mapping/forwarding rather than replacing `invalid_token` with an arbitrary non-protocol message.
7. If **tokens were revoked due to a security incident**, execute incident response and revoke/rotate needed credentials rather than "saving" tokens via stale positive caches.

### Step 5: Verify recovery

- Genuinely expired tokens → 401 Bearer `invalid_token`.
- Active tokens with valid audience/scope/owner → requests succeed.
- Active tokens missing scope → 403, no refresh storm.
- AS timeouts → fail closed with matching dependency signals.
- Invalid refresh grants → Clients stop retrying and re-authorize per policy.
- Zero raw bearer/refresh tokens in logs, unnecessary headers, or redirects.
- Revocation SLA and cache freshness return to committed thresholds.

## 34. Anti-patterns when handling expired access tokens

| Mistake | Consequence | Replacement |
|---|---|---|
| AS returns `active:false` → assert cause is definitely expired. | Wrong conclusion on revocation/unknown/permission. | Use Bearer `invalid_token`, keep internal reason `inactive_unspecified`. |
| AS HTTP 200 → pass token without checking `active`. | **Fail open**. | Strictly check `active` Boolean. |
| AS HTTP 401 from wrong RS secret → tell user token expired. | Masks ops error, triggers refresh loop. | Separate AS caller auth from Client tokens. |
| Use 403 for expired tokens. | Client fails to handle challenge properly. | 401 Bearer `invalid_token` when credential invalid. |
| Use 401 for missing scope/object permissions. | Causes futile Client refreshes, hides authz policy. | Appropriate 403/404; `insufficient_scope` when applicable. |
| AS outage → let protected requests pass. | Authentication bypass. | Fail closed; verified fresh cache only if policy allows. |
| AS outage → negative-cache token for 10 minutes. | Valid users get 401 long after AS recovers. | Never negative-cache network errors. |
| Read `exp` by decoding opaque string. | Untrusted data, format errors. | Introspection/AS provenance contract. |
| `now < exp` → assume token is active. | Revoked/disabled tokens get accepted. | Introspection active + local policy. |
| Positive cache unbounded by `exp`/revoke SLA. | Stale auth continues past expiry/revocation. | Absolute TTL, invalidation, no-store. |
| Unbounded `expireAfterAccess` on auth cache. | Token lives forever if called regularly. | Never reset absolute validity deadline. |
| Add minutes of leeway for drifting clocks. | Extends rights beyond token lifetime. | Check NTP/explicit AS–RS policy. |
| Client refreshes on every 401/403/5xx. | Retry/refresh storm, violates OAuth behavior. | Parse Bearer challenges and classify errors. |
| Refresh token stored in browser URL/local debug. | Credential leak via history/XSS/logs. | Storage threat model, BFF when appropriate. |
| Multiple tabs refresh using same rotating token. | False `invalid_grant`/replay detection. | Single-flight/atomic refresh state. |
| Payment POST auto-replayed after 401 or 504. | Double charge/duplicate order. | Idempotency keys and business retry contract. |
| Gateway strips `WWW-Authenticate`. | Loses Bearer semantics, Clients struggle to classify. | Preserve proper challenge/contract. |
| Forward AS `WWW-Authenticate: Basic` to Client. | Leaks internal auth layer; prompts wrong credentials. | Layered error handler. |
| Error body contains raw token or invalid token's `sub`. | Credential/PII leak, token oracle. | Sanitized errors, no-store, separate audits. |
| DPoP/mTLS proof errors labeled expired. | Wrong diagnosis, futile Client refreshes. | Check proof/binding separately. |
| Wrong audience/tenant tokens labeled expired. | Misses cross-resource attack signals. | Exact issuer/audience/tenant validation, audits. |
| `@WithMockUser` unit tests used as proof of introspection. | Leaves AS HTTP and Bearer challenges untested. | WireMock/real filter integration tests. |
| Customize errors only via `@ControllerAdvice`. | Authentication runs before MVC; body/headers misbehave. | Spring Security entry point/failure handler. |

## 35. Implementation checklist and self-check questions

### Pre-production checklist

1. **Invalid/expired tokens** at protected Bearer resources are rejected, usually **401 + `WWW-Authenticate: Bearer error="invalid_token"`**.
2. **Active tokens lacking scope** are handled as authorization errors, usually **403 `insufficient_scope`**, without forcing refreshes.
3. **Introspection `active:false`** is treated as token inactive, **without guessing expired as the certain cause**.
4. **AS HTTP errors/timeouts** are classified as dependency issues, **never** converted into invalid user tokens or successful principals.
5. **HTTP `WWW-Authenticate` challenges** are built/escaped via framework, with suitable realm/error and no PII leaks.
6. **`error_description` is optional and sanitized**, free of tokens, AS secrets, subjects, internal issuers, or stack traces.
7. **Expiration boundaries** accurately compute epoch seconds/Instant per clock contract, verifying `now = exp` and clock drift.
8. **Positive caches** never exceed `exp`/revocation freshness/`no-store`; no sliding TTLs extending credential validity.
9. **Negative caches** never store timeouts/HTTP errors or scope/tenant mismatches as inactive, avoiding long false denials from issuance lag.
10. **Clients/BFFs** classify Bearer 401s, refresh proper grants, stop on `invalid_grant`, and avoid infinite retries.
11. **Refresh rotation** updates atomically, single-flight per session to prevent refresh storms.
12. **POST/retries** enforce idempotency/cancellation contracts, never multiplying side effects to "fix" auth errors.
13. **Gateways/CDNs** preserve statuses/challenges and never cache credential-specific 401s across users.
14. **CORS** exposes `WWW-Authenticate` only when cross-origin browser Clients genuinely need it, with proper origin/credentials policies.
15. **Issuer/audience/tenant** are checked independently; wrong context is never labeled expired.
16. **DPoP/mTLS-bound tokens** still verify sender possession on every request; proof failures are not expiry.
17. **Metrics** classify `inactive_unspecified` unless verified-expired evidence exists, never recording secrets/PII.
18. **Integration tests** prove AS `active:false` → 401, insufficient scope → 403, and AS outage → fail closed.
19. **MockMvc opaque token fixtures** are recognized as authorization tests, not HTTP introspection tests.
20. **Runbooks** cover checking AS, clocks/caches, Gateways, Client refreshes, and revocations without weakening security.

### Review questions

**1. Should an expired access token return 401 or 403?**  
On a Bearer protected API, invalid/expired credentials are usually rejected with **401 `invalid_token`**. 403 applies when **authenticated** yet lacking scope/permissions.

**2. Does AS returning HTTP 200 with `{"active":false}` mean the token is valid?**  
No. HTTP 200 only shows the introspection request was processed; `active:false` means the AS does not recognize the token as active for the caller.

**3. Does `active:false` prove the token expired?**  
No. It may be due to revocation, unknown token, not-yet-valid, or an unauthorized introspection caller; use `invalid_token` without fabricating a cause.

**4. Is AS HTTP 401 proof that the user's access token expired?**  
No. The AS may be rejecting **the RS's credentials** at the introspection endpoint; classify as a dependency/configuration failure.

**5. Should an AS outage return Bearer `invalid_token` so Clients refresh?**  
Never convert a timeout into an invalid credential. The RS must fail closed while keeping infrastructure error semantics per API contract.

**6. Why should 403 insufficient_scope not trigger automatic refresh?**  
Normal refreshes do not grant permissions beyond the grant/policy; the Client may need a different authorization flow or the user lacks permission.

**7. How does `expires_in` differ from `exp`?**  
`expires_in` is a lifetime in seconds in a token issuance response; `exp` is a Unix epoch second timestamp when AS introspection returns that metadata. Opaque RSs read neither from the token string itself.

**8. Why is keeping `active:true` in cache past `exp` dangerous?**  
The RS could accept an expired credential; cache TTL must be bounded by absolute expiration and revocation freshness policies.

**9. Why should 20 concurrent API requests getting 401 not trigger 20 refresh requests?**  
Refresh-token rotation/replay policies can cause parallel refreshes to fail or lock the grant; use per-session single-flight.

**10. Does MockMvc's `opaqueToken()` test prove `WWW-Authenticate` for expired tokens?**  
No; that helper injects a dummy principal and usually bypasses AS introspection. Fake-AS HTTP + Spring Security filter integration tests are needed to prove real behavior.

**11. Is an active token with the wrong audience an "expired token"?**  
No. It is a token not intended for that RS; reject per resource policy and investigate token routing rather than mislabeling expiry.

**12. Can a Client getting 401 on a payment POST immediately replay it after refreshing?**  
Never replay unconditionally; idempotency and the possibility the request partially ran upstream must be considered. Use a safe business contract.

**Core takeaway:** **An access token past expiration is a credential no longer accepted by the Resource Server.** In OAuth Bearer APIs, this is normally signaled via **`401 Unauthorized` and `WWW-Authenticate: Bearer error="invalid_token"`**; **403 `insufficient_scope`** is for authorization lacking permissions. For **opaque tokens**, `active:false` is an inactive verdict, **not an assertion of "definitely expired."** The RS must **fail closed** when valid evidence is lacking; Clients handle refreshes safely within bounds; AS outages, caching, clock skew, revocation, Gateways, and sender binding must all be classified properly to avoid **fail-open, refresh storms, stale authentication, and credential leaks**.

### Official references

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html)
- [Spring Security API — BearerTokenAccessDeniedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
