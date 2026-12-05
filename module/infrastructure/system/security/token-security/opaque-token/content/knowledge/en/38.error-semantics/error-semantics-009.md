# Consistent Error Responses

> **Chapter:** Error Semantics  
> **Lesson:** Consistent Error Responses  
> **Context:** OAuth 2.0 opaque access tokens, RFC 7662 Token Introspection, Spring Security Resource Server, Authorization Server, API Gateway, and HTTP clients.  
> **Objective:** Design a consistent error contract across **HTTP status, `WWW-Authenticate`, Bearer error code, JSON body, retry, and telemetry**; distinguish invalid tokens from upstream introspection failures; prevent information leakage; and ensure fail-closed behavior.

## 1. What is a consistent error response?

**Consistency** does not mean returning the same status for every failure. It is a commitment: **the same kind of error carries the same meaning and handling guidance** across every endpoint, API version, gateway, and Resource Server.

For example:

```text
Client sends Bearer T
Resource Server introspects T against Authorization Server (AS)
AS returns active=true, active=false, or an upstream failure
RS applies audience, scope, tenant and owner/ACL
RS returns protected data or a meaningful error
```

If a revoked token makes Orders return `401`, Billing return `403`, Profile return `500`, and the gateway return `200 {"success":false}`, clients cannot decide whether to refresh, log in, request a new scope, or retry.

An error contract must be consistent across:

- HTTP status.
- `WWW-Authenticate` and Bearer `error` per RFC 6750.
- A machine-readable, minimal, versioned response body.
- Client recovery actions.
- Internal error categories and trace IDs.
- Information-hiding policies for tokens, users, tenants, and resources.
- Security invariant: **never grant a privileged principal without valid verification**.

## 2. Distinguish three HTTP and authorization layers

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant P as Domain policy

    C->>RS: GET /orders with Bearer T
    RS->>AS: POST /introspect (RS caller credential, T)
    AS-->>RS: HTTP 200 active true/false, or HTTP error
    alt Token authenticated and active
        RS->>P: Scope, audience, tenant, owner check
        P-->>RS: ALLOW or DENY
        RS-->>C: Business data or 403/404
    else Token unusable
        RS-->>C: 401 Bearer invalid_token
    else AS unavailable
        RS-->>C: Fail closed; service error contract
    end
```

Three different things:

1. **AS → RS introspection response**: HTTP 200 `active:false`, 401 caller credential, timeout, 429, 5xx.
2. **RS → OAuth client resource response**: 400, 401, 403, 404, 429, 5xx.
3. **Domain authorization**: token is active, yet lacks scope or permission to read an order/tenant.

**Do not forward an upstream status to a public client by blindly copying it.** HTTP 401 from the AS may be due to a wrong RS secret, not an invalid user token.

## 3. RFC 6750 is the standard for HTTP Bearer errors

[RFC 6750 `3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3) defines `WWW-Authenticate` for protected resources. [`3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1) defines three error codes:

| Bearer error | Meaning | RFC-recommended HTTP status |
| --- | --- | --- |
| `invalid_request` | Malformed Bearer request, multiple token methods used, or wrong parameters | `400 Bad Request` |
| `invalid_token` | Access token expired, revoked, malformed, or invalid | `401 Unauthorized` |
| `insufficient_scope` | Valid token, yet lacks privilege for the resource/action | `403 Forbidden` |

The status mappings in this table are **SHOULD**, not MUST for every deployment. The RFC also allows other statuses depending on the situation.

When a protected request **carries no credentials**, RFC 6750 requires a `WWW-Authenticate` challenge and recommends **not** including an error code/error details:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

This header is a protocol element, not an optional decoration merely for the frontend to read.

## 4. Meaning of `WWW-Authenticate`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

Parameters:

- `realm`: protection space; optional, do not duplicate.
- `error`: Bearer error code.
- `error_description`: additional description; optional, must be redacted.
- `error_uri`: reference to error documentation; optional, valid URI.
- `scope`: space-delimited list of required scopes when appropriate; optional and risks exposing the permission model if used without control.

Do not put `raw token`, email, AS credentials, issuer secrets, stack traces, or full introspection responses in headers.

**OAuth clients may read the Bearer challenge without reading the JSON body.** Therefore, a Problem Details body must not be used to replace `WWW-Authenticate` completely.

## 5. Missing Bearer token differs from a revoked token

**Missing token:**

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

**Revoked token:**

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer <revoked-T>
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

A client without a token can initiate authorization. A client with an invalid token can request a new token per its flow, and must not retry endlessly.

Do not return an overly detailed public `error_description` distinguishing "this token exists," "revoked at 10:02," or "subject=alice," as that can create a token-existence oracle.

## 6. Expired tokens, wrong-audience tokens, and unknown tokens

```text
expired
revoked
unknown
malformed
issued by untrusted AS
wrong resource audience
not visible to this RS introspection caller
```

all can be classified as **token unusable for this API** in the public response, if that is the validation policy. For Bearer resource access, `401 invalid_token` is a reasonable mapping when no valid principal exists.

Care must be taken:

- An `aud` not meant for Orders is not merely "missing a scope."
- `active:false` per RFC 7662 may have a reason intentionally hidden by the AS.
- An OAuth client's `client_id` does not substitute for user `sub`.
- Do not include raw `aud`, `sub`, or token IDs in public error messages.
- Do not accept a Billing token at Orders just because they share an AS.

**Internal reasons can be more detailed than public reasons**, yet must still not leak token metadata.

## 7. RFC 7662: HTTP 200 can mean the token is inactive

The AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Per [RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2), this is a **valid introspection result** when a token is inactive, unknown, or the caller is not permitted to see that token.

Consequences for the RS:

- Do not create an authenticated principal.
- Do not retry solely because `active:false`.
- Do not count it as an AS dependency outage.
- Do not conclude specifically that the token was globally revoked.
- May return `401 invalid_token` to the client per the Bearer contract.
- Do not log token details if the AS did not provide them.
- `active` must be a Boolean; `"true"` as a String must not be accepted as true.

**A successful introspection request (HTTP 200) does not mean the access token is valid.**

## 8. HTTP 401 from the AS differs from HTTP 401 from the Resource Server

The RS calls:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <resource-server-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

The AS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

This may happen because the RS used wrong Basic credentials or credentials were rotated. It does **not** prove the user's Bearer token expired.

Consistent response:

1. **Fail closed**: grant no Authentication for the token.
2. Record internal category `as_caller_auth_failure`/`integration_credential_failure`.
3. Trigger an alert/runbook for the operations team.
4. Public HTTP may be a generic `5xx`/`503` per the API contract, **if that mapping is implemented**.
5. Do not tell the client "please refresh your access token" as the default handling.
6. Do not forward the upstream `WWW-Authenticate: Basic` verbatim to the OAuth client.

An AS HTTP 403 is also not the same as a domain HTTP 403 when a user lacks permission to read an order.

## 9. AS 429/503/timeout is not a conclusion that the token is invalid

Some upstream errors:

```text
AS HTTP 429
AS HTTP 500/502/503/504
DNS/connect/read timeout
TLS trust/hostname error
Malformed response
Bulkhead rejected
Circuit breaker OPEN
```

leave the RS **without proof that the token is usable**.

Must not do:

```java
catch (Exception asFailure) {
    return fallbackPrincipalWithReadAuthority();
}
```

That is **fail open**, even if it only grants read scope.

An API may define:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 3
```

This is a **policy example**, not what Spring Security emits out of the box. Only send `Retry-After` if there is a solid basis to estimate it; `502`/`504` may fit at a gateway depending on failure taxonomy. If a verified introspection cache exists and is still valid within risk/revocation budgets, reuse only when approved; an expired cache must never bypass verification.

## 10. Do not blindly label an AS outage as `invalid_token`

If the RS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

when the AS merely timed out, clients may:

- Refresh tokens en masse.
- Log users out.
- Trigger a refresh storm against the already-failing AS.
- Lose session state.
- Mask caller credential failures.
- Create misleading "rising invalid tokens" dashboards.

Actual Spring Security mapping depends on version, exceptions, and filter configuration; **do not assume by default that every AS outage becomes `503`**.

If you want external `503`, you need error classification and response handling at the **right authentication/filter boundary**, verified with a real HTTP stub. A `@ControllerAdvice` alone may fail to catch errors occurring inside `BearerTokenAuthenticationFilter`.

## 11. Token active yet missing scope: `403 insufficient_scope`

AS verifies:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Client calls:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer <valid-read-token>
```

The endpoint requires `orders:cancel`. Response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Cache-Control: no-store
```

`scope="orders:cancel"` may be added if the required scope name is safe to disclose. Avoid exposing the entire role/permission map.

`403` means the token was accepted but lacks sufficient privileges for the operation; refreshing **under the same grant** normally will not help.

## 12. Not every `403` is OAuth `insufficient_scope`

Spring Security's `BearerTokenAccessDeniedHandler` only uses `insufficient_scope` semantics when it has grounds to believe the request holds valid OAuth2 Authentication; otherwise it may emit only the scheme/realm.

A `403` can come from:

- CSRF.
- Domain tenant/owner ACL.
- Business policy.
- An endpoint requiring a specific role.
- API Gateway WAF.
- Missing scope/authority.

**Do not force `error="insufficient_scope"` onto every 403.** Tests must confirm the denial came from the right layer with the right header policy; a 403 from CSRF does not prove OAuth scopes are checked properly.

## 13. `invalid_request` is for malformed Bearer transport

For instance, a client sends multiple token transport methods:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer T1
Content-Type: application/x-www-form-urlencoded

access_token=T2
```

If a request uses multiple Bearer transport methods simultaneously, RFC 6750 describes it as a malformed request. Typical response:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
```

**Different from body validation**:

```json
{"quantity":-1}
```

is a business data error, possibly `400`/`422` per the API contract, not an OAuth Bearer `invalid_request`.

Do not merge `invalid_request` with JSON parser errors simply because both use `400`.

## 14. HTTP status and client action matrix

| Cause | Common public HTTP | Bearer semantics | What the client should do |
| --- | --- | --- | --- |
| Missing token | 401 | `Bearer` challenge without requiring error | Log in / obtain token |
| Expired/revoked token | 401 | `invalid_token` | May request a new token |
| Malformed Bearer transport | 400 | `invalid_request` | Fix request |
| Token active, missing scope | 403 | `insufficient_scope` when appropriate | Request appropriate grant, no refresh loop |
| Token active, wrong tenant/owner | 403 or 404 | Domain policy | Stop / switch resource |
| Invalid JSON/body | 400/422 | Not a Bearer error | Fix payload |
| Resource does not exist | 404 | No auth error needed | Fix target |
| Client exceeded RS quota | 429 | Does not prove token invalid | Back off |
| AS introspection unavailable | 5xx per policy | Do not fake `invalid_token` | Bounded retry |
| Wrong AS caller credentials | generic 5xx per policy | Do not forward AS Basic | Alert operations |
| RS code bug | 500 | Internal error | Alert |
| Gateway cannot reach downstream | 502/503/504 per gateway policy | Do not infer token invalid | Back off according to idempotency |

These statuses are **design recommendations**, not a guaranteed default mapping across every Spring Security version.

## 15. What should an error contract answer?

A useful error response should make it possible to determine:

1. Did the client omit the token, or is the token unusable?
2. Is the token valid yet missing scope or business entitlement?
3. Was access denied due to audience/tenant/owner?
4. Is AS/RS infrastructure currently unable to decide?
5. Can the client fix the request itself?
6. Should the client retry or request a new token?
7. Is there an identifier for operations to locate the event?
8. Does it avoid leaking identity, token, or resource details?

Returning just `{"error":"ERROR"}` is insufficient. Nor should you return stack traces and full introspection responses.

**A consistent response helps the client take the right action without giving an attacker sensitive knowledge.**

## 16. RFC 9457 Problem Details

[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) defines the `application/problem+json` body:

| Field | Semantics |
| --- | --- |
| `type` | URI of the problem type; primary identifier, defaults to `about:blank` |
| `title` | Short, stable error name except for localization |
| `status` | HTTP status; if present, must match the status line generated by the origin |
| `detail` | Explanation for this occurrence; **do not parse business logic from text** |
| `instance` | URI reference identifying the occurrence |
| `Extensions` | `code`/`trace_id` per application schema |

Example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/auth/insufficient-scope",
  "title": "Forbidden",
  "status": 403,
  "detail": "This operation is not permitted.",
  "instance": "urn:request:8e9b14",
  "code": "AUTH_INSUFFICIENT_SCOPE",
  "trace_id": "8e9b14"
}
```

`errors.example.com` is an illustrative hostname only. Extensions are not mandatory standard fields.

## 17. Problem Details does not replace `WWW-Authenticate`

Wrong:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"status":401,"code":"AUTH_INVALID_TOKEN"}
```

If this is a Bearer-protected resource lacking valid credentials, RFC 6750 requires `WWW-Authenticate`.

Proper form:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "req-72ae"
}
```

**Headers carry OAuth/Bearer protocol semantics; the body carries application error semantics.** The body is optional if only a challenge is needed.

## 18. `type`, `code`, and versioning

Do not couple client logic to Java exception classes:

```json
{
  "code": "OAuth2IntrospectionException",
  "message": "org.springframework.web.client..."
}
```

Define semantic codes:

```text
AUTH_REQUIRED
AUTH_INVALID_TOKEN
AUTH_INVALID_BEARER_REQUEST
AUTH_INSUFFICIENT_SCOPE
AUTH_RESOURCE_FORBIDDEN
AUTH_RESOURCE_HIDDEN
AUTH_INTROSPECTION_UNAVAILABLE
AUTH_INTROSPECTION_PROTOCOL_FAILURE
AUTH_RATE_LIMITED
AUTH_INTERNAL_ERROR
```

Codes should stay stable across Spring Security upgrades, localization, or HTTP client swaps. Multiple exception classes may map to one public code.

Document stable `type` URIs, required/optional fields, and compatibility rules. Do not use public `type` values to embed internal hostnames, token IDs, or exception metadata.

## 19. HTTP status line must match `status` in body

Wrong:

```http
HTTP/1.1 200 OK
Content-Type: application/problem+json

{"status":401,"code":"AUTH_INVALID_TOKEN"}
```

Wrong:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"status":503,"code":"AUTH_INTROSPECTION_UNAVAILABLE"}
```

RFC 9457 requires `status` in the body, if present, to match the response status generated by the origin. HTTP clients and proxies still rely on the status line and headers.

Mismatched semantics cause:

- Broken frontend login/refresh loops.
- Wrong proxy/CDN caching.
- Wrong SLIs/alerts.
- SDKs treating errors as successes.
- Retry storms or failure to retry when needed.
- Harder incident investigation.

**Do not return HTTP 200 with an authentication-error body** just because "the frontend only reads JSON."

## 20. Minimal public body template

```json
{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "instance": "urn:request:8e9b14",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "8e9b14"
}
```

Keep fields minimal:

- `code`: application key, independent of exception names.
- `trace_id`: identifier to look up internal logs.
- `type`: problem type URI per RFC 9457.
- `detail`: safe content, localizable.
- `retryable` if used: must align with the retry policy; never promise retries for invalid tokens.

Never include `sub`, `client_secret`, `aud`, raw tokens, internal AS URLs, or stacktraces in public bodies.

## 21. `instance` and query-string leakage

Do not use the full raw request URL as `instance` if the URL has a query containing:

```text
/callback?code=<authorization-code>&state=<secret>
/api/orders?access_token=<bearer>
```

Instead use:

```text
instance = urn:request:8e9b14
trace_id = 8e9b14
```

Trace IDs must be validated for length, characters, and trust provenance if a client/gateway can send `X-Request-ID`. Do not let clients use a trace ID as an authorization key to read private logs.

A sanitized URI path may be used if policy permits, but never reflect raw query strings, credentials, or unnecessary tenant IDs.

## 22. Do not return error details that expose tokens/subjects

**Unsafe** example:

```json
{
  "error": "invalid_token",
  "error_description": "Token T-782 was revoked for alice@example.com at 12:02 by auth-prod, tenant-7"
}
```

Return only:

```json
{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "code": "AUTH_INVALID_TOKEN"
}
```

Internal telemetry may retain `failure_reason=revoked` or `wrong_audience` if the system enforces access control, retention, privacy classification, and redaction. Public responses do not need to reveal AS token existence or subject.

**Error-message consistency does not mean public details should be as detailed as internal audit logs.**

## 23. Domain `403` vs `404` and concealing resource existence

A token is active for Orders, and Alice queries Bob's order.

You can use:

- `403`: the resource exists, yet the caller is not permitted.
- `404`: deliberately avoids confirming whether the resource exists (anti-enumeration).

Choose according to endpoint policy and document consistently:

1. Do not leak owner/tenant in the error body.
2. Do not reveal resource existence via distinguishable response shapes or timing.
3. Internal audits still distinguish `forbidden_masked` vs `actually_not_found`.
4. Do not confuse security-policy 404 with missing-route 404.
5. Do not return cached private bodies after a denial.
6. Check ACLs at the domain layer before any side effect.

`404` masking is a domain security policy, **not a substitute for issuer/audience/AS token validation**.

## 24. Wrong audience is not missing scope

AS returns:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Billing must not allow the request merely because the token has a similar-looking "read" scope. With a "wrong-audience token is unusable for this RS" policy, Billing may return `401 invalid_token`. Only for a token with the **right Billing audience** that lacks `billing:invoice:read` is `403 insufficient_scope` the normal semantics.

The client must act differently:

- Wrong audience: request an access token for the right `resource`/API.
- Insufficient scope: request the appropriate grant/permission.

Do not return the full list of token audiences to callers outside the trust boundary.

## 25. Tenant, owner, and principal kind are authorization

```text
User token tenant-A -> request tenant-B.
Machine client_credentials token -> user-only endpoint.
Alice -> Bob's order.
Expired support role -> admin endpoint.
```

If the token is active with the right issuer/audience yet blocked by business policy, this is normally an **authorization failure**, not the AS returning `active:false`.

Use `403`/`404` per domain policy and privacy threat model. If a tenant-bound token for A is presented to a tenant-B API and fails at the authentication contract, test the corresponding status.

**Do not automatically use `401 invalid_token` for every missing membership**, nor use `403` when you still lack proof of a valid token.

## 26. CSRF, CORS, body validation, and gateway WAF differ from Bearer failures

The same HTTP `403` can come from:

- CSRF checks.
- Browser CORS handling.
- OAuth scope/authority.
- Domain ACL.
- WAF/security gateway.
- API route policy.

A CORS preflight `OPTIONS` may be blocked by the browser before a real request reaches a controller. A JSON validation `400` differs from a Bearer token `invalid_request`.

A test asserting only `403` or `400` is insufficient to prove OAuth error semantics. Verify **the security chain ran, the AS stub was/was not called, the headers/body match, and no private data leaked**.

## 27. Public taxonomy must be independent of Java exception classes

Spring Security may use `BearerTokenAuthenticationException`, `BadOpaqueTokenException`, or `OAuth2IntrospectionException` depending on version/layer.

Do not return raw:

```json
{
  "code": "OAuth2IntrospectionException",
  "detail": "org.springframework.web.client.ResourceAccessException..."
}
```

Replace with stable categories:

```text
INVALID_BEARER_REQUEST
INVALID_TOKEN
INSUFFICIENT_SCOPE
RESOURCE_ACCESS_DENIED
UPSTREAM_INTROSPECTION_UNAVAILABLE
UPSTREAM_CLIENT_AUTH_FAILURE
UPSTREAM_PROTOCOL_FAILURE
RATE_LIMITED_BY_RESOURCE_SERVER
INTERNAL_FAILURE
```

One category may map from multiple exception classes. Conversely, **never** catch every exception broadly and treat all as `INVALID_TOKEN`, because timeout and active:false have different meanings.

## 28. Where does Spring Security place Bearer errors?

Servlet Resource Server flow:

```mermaid
flowchart TD
    REQ[Inbound HTTP request] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> RESOLVER[BearerTokenResolver]
    RESOLVER --> AM[AuthenticationManager]
    AM --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[OpaqueTokenIntrospector]
    INTRO --> AS[AS RFC 7662]
    AM -->|Authentication failure| EP[AuthenticationEntryPoint]
    PROVIDER -->|Success| SEC[SecurityContext]
    SEC --> AUTHZ[AuthorizationFilter or Method Security]
    AUTHZ -->|Access denied| AD[AccessDeniedHandler]
    AUTHZ -->|Granted| CTRL[Controller and domain service]
    EP --> OUT[HTTP error response]
    AD --> OUT
```

Extension points:

- `BearerTokenAuthenticationEntryPoint`: standard Bearer challenge when authentication fails.
- `BearerTokenAccessDeniedHandler`: handles `AccessDeniedException` per RFC 6750 when OAuth2 Authentication is present.
- `OpaqueTokenIntrospector`: returns `OAuth2AuthenticatedPrincipal` **only** when the AS confirms the token is active; not the place to write HTTP error bodies directly.
- `AuthorizationFilter`/method security: checks authorities/scopes and domain permissions.
- `@ControllerAdvice`: handles errors in MVC controllers/domain services, **not a default replacement for handlers in the security filter chain**.

Therefore, response standardization placed solely in `@RestControllerAdvice` can miss all Bearer token error paths before the controller.

## 29. `BearerTokenAuthenticationEntryPoint` preserves protocol semantics

Per Spring Security Javadoc, `BearerTokenAuthenticationEntryPoint` uses information from `BearerTokenError` to set the HTTP status and `WWW-Authenticate`.

It fits when:

- The request is unauthenticated.
- The Bearer token was rejected by the provider/filter.
- The resolver determines the Bearer request is malformed and supplies suitable error metadata.

Do not write a custom entry point that returns:

```java
response.sendError(401, "Unauthorized");
```

and forgets `WWW-Authenticate`.

If an RFC 9457 custom body is required, **delegate the Bearer challenge to the standard entry point** or build the header with a tested RFC 6750-compliant formatter. Never copy unredacted error strings from an upstream AS response.

## 30. `BearerTokenAccessDeniedHandler` and its relationship to scopes

`BearerTokenAccessDeniedHandler` is the standard Servlet Resource Server handler for access denial. It attempts to use Bearer `insufficient_scope` when the request holds valid OAuth2 Authentication.

Example:

```text
Authentication = BearerTokenAuthentication, token active
Granted = SCOPE_orders:read
Endpoint requires SCOPE_orders:write
-> AccessDeniedException
-> BearerTokenAccessDeniedHandler
-> 403, potentially insufficient_scope Bearer challenge
```

However, a domain service may also throw `AccessDeniedException` for owner/tenant reasons. If the handler displays `insufficient_scope`, that may be **an approximation** rather than an exact description of the ACL. To maintain a contract separating scopes from ownership, use custom authorization error categories at the domain layer or an appropriate error policy.

Do not blindly expose `required_scope` on all owner denials; that can help attackers enumerate business policies.

## 31. Basic Spring Security Resource Server configuration

A Servlet-style configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

For this example to compile, add imports from `org.springframework.security.*` and the matching Spring Security BOM. `securityMatcher("/api/**")` applies this chain only to matching routes; routes outside require a separate fallback chain.

This configuration **does not automatically produce an RFC 9457 JSON body**, though it preserves the Bearer authentication pipeline. If you want a custom entry point/denied handler, declare it on the **right Resource Server/security chain** and verify no broader chain matches first.

## 32. Customizing the Bearer entry point without losing headers

One design pattern is to **wrap the standard handler, then append a safe body**, instead of replacing all protocol semantics:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

final class ProblemBearerEntryPoint implements AuthenticationEntryPoint {
    private final BearerTokenAuthenticationEntryPoint bearer =
        new BearerTokenAuthenticationEntryPoint();
    private final ObjectMapper mapper;

    ProblemBearerEntryPoint(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void commence(
        HttpServletRequest request,
        HttpServletResponse response,
        AuthenticationException exception
    ) throws IOException, ServletException {

        bearer.commence(request, response, exception);
        if (response.isCommitted()) {
            return;
        }

        int status = response.getStatus();
        String code = status == 400
            ? "AUTH_INVALID_BEARER_REQUEST"
            : "AUTH_REQUIRED_OR_INVALID_TOKEN";

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/problem+json");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "https://errors.example.com/auth/bearer");
        body.put("title", status == 400 ? "Bad Request" : "Unauthorized");
        body.put("status", status);
        body.put("detail", "Authentication could not be completed.");
        body.put("code", code);
        mapper.writeValue(response.getOutputStream(), body);
    }
}
```

The code above illustrates the Servlet mechanism; add matching imports and tests ensuring the error code in the body **accurately reflects `BearerTokenError`** (missing credentials vs `invalid_token` vs `invalid_request`). Using generic `AUTH_REQUIRED_OR_INVALID_TOKEN` will fail a strict contract if the API must distinguish those two cases; the next section shows better classification.

Most importantly: let the standard delegate generate the Bearer challenge, append the body afterward, and never write if the response is already committed.

## 33. Classifying entry-point error codes from `BearerTokenError`

Spring Security provides `BearerTokenAuthenticationException` carrying `BearerTokenError`. You can determine the code:

```java
static String classifyBearerAuthentication(
        AuthenticationException error) {

    if (error instanceof BearerTokenAuthenticationException bearer) {
        String oauthCode = bearer.getError().getErrorCode();
        return switch (oauthCode) {
            case "invalid_request" -> "AUTH_INVALID_BEARER_REQUEST";
            case "invalid_token" -> "AUTH_INVALID_TOKEN";
            default -> "AUTH_REQUIRED";
        };
    }

    return "AUTH_REQUIRED";
}
```

Corresponding imports:

```java
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.BearerTokenAuthenticationException;
```

`InvalidBearerTokenException` is normally a subtype related to `invalid_token` and can be handled by the filter/entry point via Bearer error. **Verify exact packages/APIs against your Spring Security BOM.**

Never use `exception.getMessage()` as a public code or reflect raw messages into the response. `BearerTokenError` descriptions may contain data unsuitable for disclosure under your privacy policy.

Replace the `status == 400 ? ...` logic from section 32 with this classification if you need to distinguish token errors. **Test both headers and body on the same request**, not merely unit-testing the switch function.

## 34. Changing the JSON body alone is not enough for an AS outage

A `ProblemBearerEntryPoint` class only sees the `AuthenticationException` it receives. If an `OAuth2IntrospectionException` from a timeout is not translated/carried with the proper reason, the handler may still return generic `401`.

Enforcing a `503 AUTH_INTROSPECTION_UNAVAILABLE` policy requires:

1. A classifier at the HTTP client or an `OpaqueTokenIntrospector` wrapper distinguishing `active:false` from timeout/503/AS 401.
2. Keeping **invalid vs unavailable** outcomes distinct in the internal error model.
3. Translating at the security/filter boundary or in an error handler able to catch those errors.
4. Never turning a network failure into a principal.
5. Emitting status/body/challenge per the public contract.
6. Verifying with an HTTP AS stub and a real Bearer filter.

**Do not assume throwing `ResponseStatusException(503)` inside the introspector will route through `@ControllerAdvice`**, because introspection executes before the MVC controller.

Every custom filter/error adapter must avoid duplicate response writes after commit and avoid using a catch-all filter exception handler that erases Spring Security semantics.

## 35. Internal error classification pattern before mapping to HTTP

An internal taxonomy:

```text
TokenRejected(reason = inactive | malformed | wrong_audience)
BearerRequestMalformed
VerifiedButInsufficientScope
VerifiedButDomainDenied
ASCallerAuthenticationFailure
ASTemporaryRateLimit
ASTransientHttpFailure
ASNetworkTimeout
ASTlsTrustFailure
ASProtocolMalformed
LocalCapacityRejected
UnhandledApplicationFailure
```

This keeps the response mapper independent of concrete Java classes. Example policies:

| Internal category | Public semantic | Telemetry |
| --- | --- | --- |
| TokenRejected | `401 invalid_token` | `token_rejected`, do not report AS down |
| BearerRequestMalformed | `400 invalid_request` | `bearer_request_invalid` |
| VerifiedButInsufficientScope | `403 insufficient_scope` | `authz_scope_denied` |
| VerifiedButDomainDenied | `403`/`404` | `authz_domain_denied` |
| ASCallerAuthenticationFailure | generic `5xx` | `as_caller_auth_failed` + alert |
| ASTransientHttpFailure | generic `503` policy | `as_http_5xx` |
| ASNetworkTimeout | generic `503`/`504` policy | `as_timeout` |
| ASProtocolMalformed | generic `502`/`5xx` policy | `as_protocol_invalid` |
| LocalCapacityRejected | `503` or local rate-limit policy | `bulkhead_rejected` |
| UnhandledApplicationFailure | `500` | `internal_failure` |

These category names are an **application schema**, not standard Java exceptions. Public mappings are chosen per API contract, with no guarantee Spring uses them automatically.

## 36. HTTP client classifier example: protocol vs dependency

```text
Upstream HTTP 200, body {"active":true}
  -> continue claim/audience validation.

Upstream HTTP 200, body {"active":false}
  -> TokenRejected, not dependency outage.

Upstream HTTP 200, body {"active":"true"}
  -> ASProtocolMalformed, fail closed.

Upstream HTTP 401 (RS client secret invalid)
  -> ASCallerAuthenticationFailure, fail closed.

Upstream HTTP 429 / 503
  -> ASTemporaryRateLimit / ASTransientHttpFailure.

Connect/read timeout
  -> ASNetworkTimeout.

TLS hostname mismatch
  -> ASTlsTrustFailure; never disable certificate verification.
```

If using `SpringOpaqueTokenIntrospector`/`RestClientOpaqueTokenIntrospector` as a delegate, inspect precisely how the library wraps exceptions in **your project version**. Never mark every `OAuth2IntrospectionException` as retryable, and never lump every exception into `BadOpaqueTokenException`.

Tests must prove accurate classification from **wire responses**, not solely from fake exceptions thrown by unit tests.

## 37. AS `429` is not client `429`

The AS returns `429` because the **RS called introspection too often**, not necessarily because the user exceeded an Orders API quota.

If the RS forwards the AS's `429` and `Retry-After` verbatim, the client may assume it was rate-limited itself, when the real issue is architectural capacity or a retry storm.

Distinguish:

| Rate limit | Who exceeded quota? | Public response |
| --- | --- | --- |
| RS/API per-client quota | Client request rate | Suitable `429`, `Retry-After` if defined |
| AS introspection caller quota | RS/cluster calls to AS | Typically dependency `503` or specific policy |
| WAF/gateway rate limit | Edge IP/tenant/client | Edge `429` with verified source/quota |
| OAuth token endpoint rate limit | OAuth client requesting token | Separate AS/token endpoint contract |

An API may choose `429` when a dependency is rate-limited if the contract is explicit, but **should not do so blindly**. Client actions must be designed and tested to avoid triggering retry storms.

## 38. `Retry-After` must be meaningful and consistent

Example:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Cache-Control: no-store
Content-Type: application/problem+json
```

`Retry-After` can be delay seconds or an HTTP-date per HTTP semantics. Never emit negative values, random numbers influenced by user input, or baseless deadlines.

Clients must also consider:

- Is the request idempotent?
- Does POST have an idempotency key and server-side dedup?
- Is the token still valid and in need of re-verification?
- Is there enough retry budget?
- Will retrying amplify AS load?
- Are backoff and jitter bounded?
- How much total caller deadline remains?

**`Retry-After` does not make a non-idempotent payment POST safe to repeat endlessly.** It only advises waiting before retrying when retrying is genuinely appropriate.

## 39. Contract for clients receiving 401, 403, and 503

A client SDK may apply this decision flow:

```text
HTTP 401 + Bearer invalid_token:
  -> reacquire token once if configured
  -> retry operation at most once under safety budget
  -> if still 401, stop and ask user to authenticate

HTTP 401 + Bearer challenge only:
  -> start authentication if unauthenticated

HTTP 403 + insufficient_scope:
  -> do not refresh same grant repeatedly
  -> show authorization/permission workflow

HTTP 403/404 domain denial:
  -> stop; do not retry with same identity expecting success

HTTP 503 dependency:
  -> bounded retry/backoff if safe/idempotent
  -> do not erase user session or leak token

HTTP 429:
  -> respect Retry-After/rate budget according to API contract
```

**Never let the SDK automatically retry every 4xx or 5xx.** A mobile client coming back online/foreground may accumulate many failed requests; retry policies must reduce load rather than multiply it.

## 40. Caching error responses can introduce risks

A `401 invalid_token` should not be cached by a shared proxy and served to a request carrying a different token. A `403` domain denial can leak tenant/owner information if keyed improperly.

For sensitive error responses:

```http
Cache-Control: no-store
```

is usually a safe choice.

Test to ensure:

- CDNs do not cache `401` by URL while ignoring Authorization context.
- Reverse proxies do not serve bodies/`WWW-Authenticate` from another issuer/RS.
- Negative introspection caches (`active:false`) partition by AS caller/issuer/resource.
- Positive introspection caches do not make revoked tokens usable beyond TTL/`exp`.
- AS outage + expired cache does not become `200`.
- Gateways do not replace `503` with a fallback `200 {"error":...}`.
- Clients do not remember a `401` for an old token and apply it to a new token.

**Token-state caching and HTTP error body caching do not share the same trust/key contract.**

## 41. Multiple APIs must share taxonomy while enforcing their own audience

Orders, Billing, and Profile may standardize on:

```text
AUTH_REQUIRED
AUTH_INVALID_TOKEN
AUTH_INSUFFICIENT_SCOPE
AUTH_RESOURCE_FORBIDDEN
AUTH_INTROSPECTION_UNAVAILABLE
```

Yet each API must still verify:

- The right issuer, audience, and introspection caller credentials.
- Its own API scopes.
- Its own domain tenant/owner/ACL.
- Bearer challenge with appropriate realm/resource policy.
- Consistent body codes/correlation IDs.
- Gateway routing to the right chain.

An Orders token sent to Billing may yield `401 invalid_token` for wrong audience; it should not be turned into `403 insufficient_scope` just to mimic Orders when lacking `orders:write`.

**Consistency of meaning—not forcing two distinct security events into the same error.**

## 42. API Gateways can distort statuses, challenges, and bodies

A gateway may:

- Replace every upstream 401 with a `302` login redirect.
- Strip `WWW-Authenticate`.
- Replace `403` with `200 {"ok":false}`.
- Automatically retry `POST` after `503`.
- Generate `401` itself for WAF/quota/invalid route errors.
- Inject error bodies containing service IDs, AS hostnames, or raw queries.
- Merge multiple `WWW-Authenticate` headers incorrectly.

You need an end-to-end contract:

```text
Client -> Gateway -> Orders RS -> AS
                -> Billing RS -> AS
```

Test at the **final public edge**, not just `MockMvc` calling controllers directly. If the gateway serves as a resource server/PDP, it must define explicit policies for AS outages, Bearer challenges, scopes, tenants, and downstream errors.

Do not let edge proxies strip HTTP auth protocol artifacts just to "uniformize JSON."

## 43. Multi-tenant: error responses can also be a data-leakage channel

For example, Alice in tenant A tries to guess order `B-201` in tenant B.

Two dangerous responses:

```json
{"status":403,"detail":"Order B-201 exists in tenant B but Alice has no access"}
```

```json
{"status":404,"detail":"Order B-201 has been deleted by Bob"}
```

Use minimal error details:

```json
{
  "type": "https://errors.example.com/resources/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "The requested resource is unavailable.",
  "code": "RESOURCE_NOT_FOUND"
}
```

When an organization adopts a conceal-existence policy, **404 must be consistent** between nonexistent and forbidden-masked on public surfaces, while distinguished in authorized internal audits.

Do not infer a token is inactive merely because the caller is no longer a member of a tenant if the AS still says active; that is a domain authorization policy unless a tenant-bound token contract states otherwise.

## 44. Error logs and metrics must be sufficient without exposing credentials

Example internal event:

```json
{
  "event": "resource_access_denied",
  "api": "orders",
  "result": "authz_domain_denied",
  "http_status": 403,
  "correlation_id": "req-4a2e",
  "security_policy": "orders-owner-v3"
}
```

Do not log:

```text
Authorization: Bearer <raw token>
Authorization: Basic <RS client secret>
token=<form-urlencoded raw token>
full introspection response with sub, username, email
stacktrace and internal connection string in public body
```

Illustrative metrics:

```text
http_auth_rejections_total{reason="invalid_token"}
http_auth_rejections_total{reason="missing_token"}
http_authz_denials_total{reason="insufficient_scope"}
http_authz_denials_total{reason="domain_acl"}
introspection_failures_total{reason="as_caller_401"}
introspection_failures_total{reason="as_timeout"}
introspection_failures_total{reason="as_http_503"}
api_errors_total{code="AUTH_INTROSPECTION_UNAVAILABLE"}
```

These metrics are **application-designed names**, not built into Spring. Never attach `token`, `sub`, email, or raw tenant IDs as unbounded high-cardinality labels without policy.

## 45. Which errors does `@ControllerAdvice` fit?

Spring Framework supports `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler` for MVC exception handling.

Example of a **business error inside a controller/service**:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrdersDomainProblemHandler {

    @ExceptionHandler(OrderPermissionDenied.class)
    ResponseEntity<ProblemDetail> deny(OrderPermissionDenied exception) {
        ProblemDetail body = ProblemDetail.forStatus(HttpStatus.FORBIDDEN);
        body.setType(URI.create(
            "https://errors.example.com/resources/forbidden"));
        body.setTitle("Forbidden");
        body.setDetail("This operation is not permitted.");
        body.setProperty("code", "AUTH_RESOURCE_FORBIDDEN");
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(body);
    }
}

// Application exception defined elsewhere:
final class OrderPermissionDenied extends RuntimeException { }
```

This is an example API shape requiring a compatible Spring Framework version/BOM. For domain 403s, the service must still enforce owner/tenant/ACLs before any write side effect.

**`@RestControllerAdvice` is not the sole place for OAuth Resource Server errors**: token errors can occur inside `BearerTokenAuthenticationFilter` before any controller executes. Pair it with Spring Security entry point and access denied handlers.

## 46. Customizing the access-denied body without breaking `WWW-Authenticate`

An `AccessDeniedHandler` wrapper can invoke the standard handler to set Bearer status/challenge, then write a safe body:

```java
final class ProblemBearerDeniedHandler implements AccessDeniedHandler {
    private final BearerTokenAccessDeniedHandler bearer =
        new BearerTokenAccessDeniedHandler();

    private final ObjectMapper mapper;

    ProblemBearerDeniedHandler(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        AccessDeniedException exception
    ) throws IOException, ServletException {

        bearer.handle(request, response, exception);
        if (response.isCommitted()) {
            return;
        }

        int status = response.getStatus();
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/problem+json");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "https://errors.example.com/auth/forbidden");
        body.put("title", "Forbidden");
        body.put("status", status);
        body.put("detail", "The operation is not permitted.");
        body.put("code", "AUTH_RESOURCE_FORBIDDEN");

        mapper.writeValue(response.getOutputStream(), body);
    }
}
```

Needs imports for `AccessDeniedHandler`, `BearerTokenAccessDeniedHandler`, `AccessDeniedException`, servlet types, Jackson, and `java.util`. This is a **sample structure** and does not yet distinguish `insufficient_scope` from domain ACLs in the body; production contracts need reliable category signals if distinguishing both is required.

Do not attach `AUTH_INSUFFICIENT_SCOPE` merely because the standard handler returned `403`; the authorization source could be owner/tenant, CSRF, or another method policy. Verify body/headers when exceptions arise from the **intended source**.

## 47. Attaching handlers to the right `SecurityFilterChain`

With the `entryPoint` and `deniedHandler` beans from earlier sections:

```java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        AuthenticationEntryPoint entryPoint,
        AccessDeniedHandler deniedHandler) throws Exception {

    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationEntryPoint(entryPoint)
            .accessDeniedHandler(deniedHandler)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
```

Add the proper Spring Security imports and injection setup during implementation. `oauth2ResourceServer` lets you customize both entry point and access denied handler; share the same real `AuthenticationManager`/`OpaqueTokenIntrospector` so code paths do not diverge.

If multiple `SecurityFilterChain` beans exist, **the first matching chain wins**. A broad `/api/**` chain placed before `/api/billing/**` can cause Billing to use Orders' handlers and token validation. Add a fallback deny-all for routes outside controlled chains.

**Do not enable both a custom Bearer-parsing filter and the Resource Server filter simultaneously** unless designed to prevent duplicate authentication and double response writes.

## 48. Servlet and WebFlux have different error hooks

| Servlet MVC | WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `BearerTokenAuthenticationEntryPoint` | Reactive `ServerAuthenticationEntryPoint` |
| `BearerTokenAccessDeniedHandler` | Reactive `ServerAccessDeniedHandler` |
| `HttpServletResponse` | `ServerWebExchange` |
| `MockMvc` | `WebTestClient` |

In a reactive pipeline:

- Avoid `onErrorResume` creating a default `OAuth2AuthenticatedPrincipal` when the AS is down.
- Use `Mono.error` or a verified unexpired cache per contract.
- Distinguish `onErrorMap` for timeout/protocol failures from rejected tokens.
- Never block the event loop to serialize JSON/bodies.
- Handle cancellation properly and never write a response twice after commit.
- Reactor SecurityContext must stay isolated per subscriber/request.

**Never copy a Servlet handler using `HttpServletResponse` directly into WebFlux.** However, the response contract for HTTP status, Bearer challenges, and Problem Details should stay consistent.

## 49. Error contract in OpenAPI

An OpenAPI excerpt describing reusable errors:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        trace_id:
          type: string
  responses:
    Unauthorized:
      description: Missing or unusable OAuth2 Bearer access token
      headers:
        WWW-Authenticate:
          description: Bearer challenge per RFC 6750
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
    Forbidden:
      description: Authenticated principal lacks permission
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
    IntrospectionUnavailable:
      description: Token cannot currently be verified
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
```

This is an OpenAPI **excerpt**, not a complete specification. Every `$ref` points only to local schemas. For `Forbidden`, document when `WWW-Authenticate` carries `insufficient_scope`. For `IntrospectionUnavailable`, document the actual status such as `503` per policy.

An OpenAPI description **does not enforce security filtering automatically**. Consumer contract tests must compare real responses against the spec, covering status, headers, and schema.

## 50. Test pyramid for error semantics

```mermaid
flowchart BT
    U[Unit: classification and safe error model]
    U --> P[Provider/integration: introspector exception mapping]
    P --> W[HTTP AS stub: RFC 7662 status and body]
    W --> M[MockMvc/WebTestClient: actual bearer filter chain]
    M --> G[Gateway E2E: public status header JSON]
    G --> C[Client contract tests: refresh retry and logout]
```

A solid test suite covers:

1. **Unit taxonomy:** reason → status/code/challenge profile; independent of message text.
2. **AS HTTP contract:** `active:true/false`, 401 caller credential, 429/5xx, malformed body.
3. **Resource Server integration:** raw `Authorization: Bearer T` passing through the filter.
4. **Authorization integration:** valid scope, missing scope, tenant/owner deny, CSRF distinction.
5. **Gateway E2E:** status/headers/body preserved without distortion.
6. **Client SDK tests:** 401 refreshes once, 403 does not retry, 503 uses backoff.
7. **Security/privacy tests:** no raw tokens, AS secrets, or PII in error surfaces.
8. **Load/chaos:** AS outages do not trigger mass logout/refresh storms.

Spring Security Test's `opaqueToken()` pre-builds Authentication and **does not call AS introspection**, so it only suffices for post-authentication authorization checks.

## 51. Unit test classification table

A pure logic table:

```text
AS active=false
  -> TOKEN_REJECTED
  -> public 401 / invalid_token

AS caller 401
  -> AS_CALLER_AUTH_FAILURE
  -> public 5xx per documented policy, no Basic challenge forwarded

AS timeout
  -> AS_UNAVAILABLE
  -> public 503 policy

Valid token + missing SCOPE_orders:write
  -> INSUFFICIENT_SCOPE
  -> public 403, Bearer challenge when appropriate

Valid token + order owned by another user
  -> DOMAIN_DENIED
  -> public 403/404
```

Test assertions:

- No case converts `AS_UNAVAILABLE` into `TokenRejected` without explicit policy proof.
- No case creates a principal when unverified.
- Public error code is never a Java exception class.
- `status` in Problem Details matches the HTTP status.
- Tokens/PII never appear in public `detail`.
- `retryable` (if present) matches the recovery contract.
- No null/blank type/code and no duplicate headers.

This is a unit mapping test; it does **not** prove the HTTP filter actually uses the right mapper. Integration tests are also required.

## 52. MockMvc: missing token must include a Bearer challenge

A test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersErrorContractIT {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturnsBearerChallenge() throws Exception {
        mvc.perform(get("/api/orders/A-101"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")
            ));
    }
}
```

Needs JUnit, Spring MVC test, Hamcrest matcher, `HttpHeaders` imports, and test fixtures. `GET /api/orders/A-101` must genuinely be configured as a protected route rather than turned into a `404` by a controller/static handler/gateway.

If using a custom Problem Details body, also assert:

```java
.andExpect(content().contentTypeCompatibleWith(
    "application/problem+json"))
.andExpect(jsonPath("$.status").value(401))
```

Do not require a body to exist if you adopt an RFC 6750 challenge-only policy. Do not mistake a valid challenge-only response for a missing-JSON bug.

## 53. MockMvc: invalid token must go through the introspector

Example:

```java
@Test
void revokedTokenReturnsInvalidTokenWithoutProtectedData()
        throws Exception {

    mvc.perform(get("/api/orders/A-101")
            .header("Authorization", "Bearer revoked-test-T"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")
        ));

    // Verify AS stub returned {"active":false}.
    // Verify service/repository did not expose protected order data.
}
```

**Do not use `.with(opaqueToken())`**: that helper injects Authentication directly and never introspects `revoked-test-T`.

For a real test, the HTTP AS stub must receive POST introspection and return `active:false`. If the `OpaqueTokenIntrospector` bean is mocked, the test only checks exception integration, not RFC 7662 wire semantics.

If a public body is enabled, assert `code=AUTH_INVALID_TOKEN` and zero occurrence of raw T.

## 54. MockMvc: missing scope is `403`, not `401`

AS stub returns:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Request:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer valid-read-only-T
```

Expected:

- Right security filter and principal created.
- `POST` requires `SCOPE_orders:cancel`, yet only `SCOPE_orders:read` is present.
- HTTP `403`.
- Bearer challenge `insufficient_scope` if the handler/policy applies.
- Zero order-cancellation side effects.
- Body `AUTH_INSUFFICIENT_SCOPE` if the contract configures a distinguishing mapper.
- Request never enters the domain handler if HTTP authorization blocks beforehand.

**CSRF note:** Servlet apps using sessions/cookies may require a CSRF token on POST. Tests must isolate CSRF denials from missing OAuth scopes, or configure CSRF policy appropriately for stateless Bearer-only APIs. A test getting 403 from CSRF does **not** prove scope enforcement works.

## 55. WireMock: `active:false` vs AS 401 credential vs AS timeout

An AS stub test suite:

| Stub response | Expected internal category | Expected external behavior |
| --- | --- | --- |
| `HTTP 200 {"active":true,...}` | Token validated | Continue authorization |
| `HTTP 200 {"active":false}` | TokenRejected | `401 invalid_token` |
| `HTTP 200 {"active":"true"}` | ASProtocolMalformed | Fail closed, not authenticated |
| `HTTP 401 Basic challenge` | ASCallerAuthFailure | Fail closed, no Basic challenge to user |
| `HTTP 403` | ASCallerPolicyFailure | Fail closed and alert |
| `HTTP 429 Retry-After` | ASRateLimited | Retry within budget or fail closed |
| `HTTP 503` | ASTransientFailure | No protected data; service response contract |
| Read/connect timeout | ASNetworkFailure | Deadline bounded; no authenticated principal |
| Malformed JSON/truncated body | ASProtocolMalformed | No principal; internal protocol alert |
| Wrong `aud` with active true | TokenWrongAudience | Deny under audience policy |
| Wrong `scope` with valid audience | Authorization deny | `403` when required scope missing |

Assert the **actual AS call count** and HTTP form/credentials, not only the client status. `200 active:false` is not an infrastructure failure and must not trigger retries. AS 401 wrong caller secret also cannot be solved by user token refresh.

## 56. Never send raw AS errors out over public HTTP

An anti-pattern:

```text
RS receives from AS:
  HTTP/1.1 401 Unauthorized
  WWW-Authenticate: Basic realm="internal-auth-service"
  Body: invalid_client: billing-secret-rotation-key-2026

RS forwards same headers/body to external OAuth client.
```

Risks:

- The client gets prompted wrongly for Basic authentication.
- AS names and registrations leak.
- Secret identifiers, stack traces, and internal URLs are exposed.
- SDKs misclassify the user token as invalid.
- Clients might even try sending fresh credentials to the wrong endpoint.

Right approach: **translate internal error categories into generic public service errors**, keeping internal correlation IDs and alerts. Upstream response bodies and headers must be sanitized and never trusted as public messages.

For RS `401` Bearer challenges, that is the **RS's own challenge**, never a copy of the `WWW-Authenticate` header from the AS.

## 57. DPoP and mTLS-bound tokens have extended semantics

A Resource Server may support sender-constrained tokens:

- DPoP (RFC 9449): requires checking the DPoP proof/JWT, key binding, `htm`, `htu`, `ath`, `jti`, freshness, and nonce when applicable.
- mTLS (RFC 8705): verifies the authenticated client certificate and thumbprint binding against the token.
- A cached `active:true` introspection does **not** bypass proof/certificate checks for the current request.

When designing errors:

- An active token with missing/wrong sender proof must be rejected.
- DPoP has its own error/challenge semantics, including `invalid_dpop_proof` or `use_dpop_nonce` in appropriate flows; never use `insufficient_scope` for proof-of-possession errors.
- Do not echo raw proof JWTs, thumbprints, certificates, or unnecessary nonces in Problem Details.
- Client nonce retries must follow RFC 9449 and budgets to prevent unlimited replay.
- A Bearer-only API must never assume seeing `cnf` in introspection means sender binding was enforced.

**The concrete protocol profile dictates `WWW-Authenticate`/DPoP headers**; test against the deployed profile rather than applying a Bearer-only template to all sender-bound flows.

## 58. GraphQL, batch endpoints, and per-item errors

Not every failure sits at the top-level HTTP layer:

```text
POST /graphql
  Query references Orders and Billing data.

POST /bulk/orders
  50 requested modifications, some denied by ACL.
```

GraphQL and batch APIs may define **field/item-level** errors. Even so:

- **Authentication failures** on requests with invalid Bearer tokens must still follow the top-level HTTP/Bearer contract when the gateway/RS rejects the request.
- Never return `200` containing private data from a denied field.
- Per-item errors must not expose tenant/owner metadata for items the caller cannot view.
- Partial success/atomicity must be clearly defined before writes.
- Retrying an entire batch can repeat side effects; idempotency is required.
- Error codes can share the taxonomy while adding path/item index **without revealing resource existence**.
- Audit trails and transaction outcomes must remain verifiable.

**Flattening every error into HTTP 200 just because GraphQL supports an errors array** must not be used to bypass Resource Server authentication semantics.

## 59. Matrix of 64 error response test scenarios

| # | Scenario | Mandatory expectation |
| --- | --- | --- |
| 1 | Missing Authorization header | 401 + Bearer challenge |
| 2 | No Bearer token, only Basic header | Not auto-authenticated as Bearer |
| 3 | Malformed Bearer token | 400/401 per RFC/policy, no data |
| 4 | Two Bearer token transport methods | `invalid_request` per resolver |
| 5 | Expired token | 401 `invalid_token` |
| 6 | Revoked token | 401 `invalid_token` |
| 7 | Unknown token | 401 `invalid_token` |
| 8 | Wrong-issuer token | Deny, do not leak internal issuer |
| 9 | Wrong-audience token | Deny per API contract |
| 10 | AS HTTP 200 `active:false` | No principal; no AS outage metric |
| 11 | AS HTTP 200 `active:true` valid metadata | Continue scope/domain authorization |
| 12 | AS HTTP 200 missing `active` | Fail closed, protocol category |
| 13 | AS HTTP 200 `active:"true"` | Reject malformed |
| 14 | AS HTTP 200 malformed JSON | No principal, internal alert |
| 15 | AS HTTP 401 wrong caller secret | Never blindly mark `invalid_token` for user |
| 16 | AS HTTP 403 caller policy | Fail closed, do not forward AS body |
| 17 | AS HTTP 429 | Bounded retry/fail closed |
| 18 | AS HTTP 500 | Fail closed, no data |
| 19 | AS HTTP 503 | Fail closed, public dependency response policy |
| 20 | AS connect timeout | No principal, bounded latency |
| 21 | AS read timeout | No principal, no indefinite wait |
| 22 | AS TLS hostname mismatch | Reject trust, never disable TLS |
| 23 | Circuit breaker OPEN | No unverified principal |
| 24 | Bulkhead full | No unverified principal |
| 25 | Valid positive cache hit | Reuse only per freshness/revocation contract |
| 26 | Expired positive cache | AS down => fail closed |
| 27 | Cached `active:true` past `exp` | Do not reuse |
| 28 | Negative cache `active:false` from caller A | Do not apply to caller B outside policy |
| 29 | Valid read token calling POST write | 403 `insufficient_scope` when appropriate |
| 30 | Valid token, valid scope, wrong tenant | 403/404 per policy |
| 31 | Valid token, wrong owner | 403/404 and no data |
| 32 | Valid machine token hitting user-only endpoint | Deny per principal-kind policy |
| 33 | Missing CSRF token | Do not mislabel as OAuth scope failure |
| 34 | CORS OPTIONS failure | Do not mislabel as `invalid_token` |
| 35 | Invalid JSON payload | 400/422 domain validation, not Bearer `invalid_request` |
| 36 | User exceeded RS quota | 429 per quota, do not treat AS token as invalid |
| 37 | AS quota `429` | Do not blindly forward client quota label |
| 38 | Gateway AS timeout mapping | Do not convert 503 into 401 invalid token |
| 39 | Gateway strips `WWW-Authenticate` on 401 | Test must catch it |
| 40 | Gateway turns 401 into 302 login HTML | Disallowed on machine APIs unless explicitly contracted |
| 41 | Gateway turns 403 into 200 error JSON | Test must catch it |
| 42 | RFC 9457 body `status=401` with HTTP 200 | Test fails |
| 43 | RFC 9457 body `status=503` with HTTP 401 | Test fails |
| 44 | Problem type URI changes with message text | Test semantic stability |
| 45 | Body leaks raw bearer token | Test fails/redacts |
| 46 | Body leaks AS Basic credential | Test fails |
| 47 | Body leaks username/email/sub | Test privacy policy |
| 48 | Header `error_description` contains CRLF | Sanitize, prevent response splitting |
| 49 | Header missing realm vs required contract | Test header policy |
| 50 | Header duplicate Bearer challenge fields | Test syntax compatibility |
| 51 | Missing token challenge carries internal error code | Test minimal-information policy |
| 52 | Insufficient scope challenge lists private scopes | Enforce disclosure policy |
| 53 | 403 domain owner labeled `insufficient_scope` | Test source-aware classification |
| 54 | 404 masked owner vs nonexistent | Same public disclosure policy |
| 55 | Orders/Billing wrong-audience consistency | Both deny, proper resource policy |
| 56 | New API version uses different error schema | Consumer contract catches it |
| 57 | Multiple SecurityFilterChain ordering bug | Detect wrong handler/realm |
| 58 | Error response cache shared across Bearer tokens | Prevent cross-user leak |
| 59 | Client auto-refresh loop on AS 503 | Prevent |
| 60 | Client repeats payment POST on Retry-After | Idempotency required |
| 61 | WebFlux `onErrorResume` returns principal | Security test fails |
| 62 | DPoP missing proof with cached token | Reject with correct profile errors |
| 63 | Multi-tenant denial exposes hidden order existence | Privacy test fails |
| 64 | Valid token + authorized resource | 2xx, no accidental error mapping |

A test suite checking **only HTTP status** is not enough. Critical cases must assert Bearer challenges, Problem Details bodies, absence of protected data, zero side effects, AS calls, and internal error classification.

## 60. SLOs and alerting for error semantics

A category-based dashboard can track:

```text
http_errors_total{api="orders", status="401", code="AUTH_INVALID_TOKEN"}
http_errors_total{api="orders", status="403", code="AUTH_INSUFFICIENT_SCOPE"}
http_errors_total{api="orders", status="503", code="AUTH_INTROSPECTION_UNAVAILABLE"}

oauth_introspection_results_total{result="active"}
oauth_introspection_results_total{result="inactive"}
oauth_introspection_failures_total{reason="caller_auth_401"}
oauth_introspection_failures_total{reason="timeout"}
oauth_introspection_failures_total{reason="http_503"}

oauth_introspection_latency_seconds_bucket{api="orders"}
oauth_introspection_retry_attempts_total{api="orders"}
```

These are **illustrative metric names**. Key points:

- A spike in `invalid_token` does not necessarily mean the AS is down.
- A spike in `as_caller_auth_401` suggests a secret rotation/config issue.
- A spike in `timeout`/`503` suggests a dependency outage.
- A spike in `insufficient_scope` may come from an endpoint scope policy rollout.
- A spike in domain `403/404` may indicate an enumeration attempt or policy change.
- 0 protected data responses when a token is unverified is an invariant, not merely an SLI.
- Never use raw tokens/sub/email as labels.

During an incident, correlation IDs and internal categories identify the root cause without exposing credentials to clients.

## 61. Migrating from legacy error bodies to Problem Details

A legacy API:

```http
HTTP/1.1 200 OK

{"success":false,"message":"invalid token"}
```

To standardize:

1. **Lock the taxonomy**: `invalid_token` vs `insufficient_scope` vs `as_unavailable`.
2. Inventory all consumers currently parsing `success`/`message`/status.
3. Define OpenAPI and the Bearer challenge contract.
4. Choose a migration path: a new API version or an announced compatibility window.
5. Update SDKs/clients to handle HTTP statuses accurately with idempotent retries.
6. Wire Spring Security entry point and access denied handlers properly.
7. Migrate `@ControllerAdvice` separately for domain errors.
8. Test gateway/proxies to ensure headers and statuses remain intact.
9. Canary rollout and compare error-classification metrics before and after.
10. Never allow fail-open auth fallbacks just to keep an old frontend working.

**Changing HTTP 200 to 401/403 can be a breaking change for clients**, yet leaving wrong semantics in place long-term poses high risk. Plan the migration rather than keeping both statuses inconsistently.

## 62. Pre-production checklist

### OAuth/Bearer protocol

- [ ] Missing token → 401 with `WWW-Authenticate: Bearer`.
- [ ] Unusable/expired/revoked token → deny; `invalid_token` per contract.
- [ ] Malformed Bearer request → distinguished as `invalid_request`.
- [ ] Valid token lacking scope → `403 insufficient_scope` when appropriate.
- [ ] Domain tenant/owner deny not treated as AS invalid token.
- [ ] `active:false` from AS HTTP 200 treated as token rejection, not AS outage.
- [ ] AS 401 caller credential classified separately.
- [ ] AS 429/5xx/timeout/TLS failures never produce a successful principal.
- [ ] Bearer challenge headers never stripped by gateway/controller body writers.
- [ ] Basic challenges from introspection AS never forwarded to OAuth clients.

### HTTP body and privacy

- [ ] If using RFC 9457, `Content-Type: application/problem+json` is accurate.
- [ ] Body `status` matches HTTP status.
- [ ] `type`/`code` are stable; clients do not parse `detail`.
- [ ] `detail` never exposes raw tokens, secrets, issuer endpoints, or user/tenant/owner metadata.
- [ ] `instance` does not reflect query secrets.
- [ ] Sensitive error responses use appropriate cache controls.
- [ ] Trace IDs are safe for internal log lookup and cannot act as credentials.
- [ ] `404` conceal-existence policy has dedicated tests and separate audits.
- [ ] `200 {"success":false}` is not used for Bearer auth failures.

### Spring and integration

- [ ] `BearerTokenAuthenticationEntryPoint` semantics preserved when customized.
- [ ] `BearerTokenAccessDeniedHandler` reflects the true permission source.
- [ ] `@ControllerAdvice` is not assumed to replace filter-level OAuth error handling.
- [ ] Classifier distinguishes upstream invalid-token from AS unavailable.
- [ ] If AS outages map to 503, verified at the real filter boundary.
- [ ] `SecurityFilterChain`/`@Order`/`securityMatcher` match API routes cleanly.
- [ ] Servlet/WebFlux handlers match the actual runtime stack.
- [ ] CSRF/CORS/domain validation errors are never mixed into OAuth codes.
- [ ] Gateways/proxies do not alter statuses/headers improperly.
- [ ] Client SDK enforces bounded refresh/retry and safe POST handling.

### Tests and SRE

- [ ] Unit tests for error taxonomy/HTTP mapping.
- [ ] WireMock AS tests for `active:true/false`, caller 401, 429, 503, timeout, malformed.
- [ ] MockMvc tests with raw Bearer covering the full pipeline.
- [ ] Never rely on `opaqueToken()` to conclude introspection actually ran.
- [ ] Tests verify 401/403 headers alongside JSON body, not status alone.
- [ ] Tests verify tenant/owner/ACL and zero side effects on denial.
- [ ] Privacy/redaction tests across logs, headers, bodies, and metrics.
- [ ] Contract tests against OpenAPI and SDKs.
- [ ] Staging fault injection for AS outages, rate limiting, and gateway rewriting.
- [ ] Dashboards/alerts separate invalid tokens, insufficient scope, AS caller credentials, and AS availability.

## 63. Self-check questions

**1. Does consistent error handling mean returning the same status for every error?**  
No. Use statuses matching the **root cause** while keeping meanings stable.

**2. Which RFC defines `invalid_token`, `invalid_request`, and `insufficient_scope`?**  
RFC 6750, Bearer Token Usage.

**3. How should missing Bearer tokens be challenged?**  
Typically `401` + `WWW-Authenticate: Bearer`, without necessarily including an error code.

**4. Does a revoked token returned by the AS with HTTP 200 mean it is valid?**  
No. `{"active":false}` is a successful introspection result indicating an unusable token.

**5. Does an AS HTTP 401 for a wrong RS client secret mean the user token expired?**  
No. That is a caller authentication error between the RS and the AS.

**6. Why shouldn't an AS timeout always map to `invalid_token`?**  
Clients might erroneously refresh/log out and trigger a refresh storm, and there is no evidence the token is invalid.

**7. When should `403 insufficient_scope` be returned?**  
When there is a valid authenticated OAuth Bearer principal that lacks required privileges.

**8. Is wrong audience the same as missing scope?**  
No. A token meant for the wrong recipient must be rejected under the audience validation contract.

**9. Why does `WWW-Authenticate` matter even when a JSON body is already present?**  
It is the HTTP Bearer protocol challenge mandated by RFC 6750 on protected authentication failures.

**10. What does RFC 9457 add?**  
A JSON error format with `type`, `title`, `status`, `detail`, `instance`, and extensions.

**11. Can `status` inside Problem Details differ from the HTTP status line?**  
The origin must emit them consistently whenever `status` appears in the body.

**12. Should `error_description` include user emails, token IDs, or secrets?**  
No, to avoid token-existence oracles and credential/PII disclosure.

**13. Does `@ControllerAdvice` automatically handle every Bearer filter error?**  
No. Errors can arise before the controller; an authentication entry point and access-denied handler are needed.

**14. If scope is missing yet the request was blocked earlier by CSRF, is a `403` test sufficient?**  
Not yet. You must prove the denial genuinely came from the scope check.

**15. When should `404` be used instead of domain `403`?**  
Under an explicit conceal-existence/anti-enumeration policy, applied consistently and audited separately.

**16. Should an AS `429` be forwarded directly as a client `429`?**  
Not by default; AS caller quotas differ from API client quotas and require explicit mapping policy.

**17. Why not auto-retry every `503` POST?**  
It can duplicate side effects; idempotency, deadlines, and retry budgets are required.

**18. Does an `opaqueToken()` MockMvc test prove RFC 7662 HTTP semantics?**  
No, it injects Authentication directly and skips AS introspection.

**19. What is the strongest test for an error contract?**  
Stub AS HTTP responses and send raw Bearer tokens through the filter/gateway, asserting status, Bearer header, body, absence of data, and telemetry reason.

**20. What is the core rule of consistent error responses?**  
**Separate invalid tokens, insufficient permissions, and unverifiable infrastructure; keep RFC Bearer headers, HTTP statuses, and JSON bodies aligned; never fail open or expose tokens/PII.**

## 64. References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`, and HTTP status recommendations.
- [RFC 6750 `3 — WWW-Authenticate](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): Bearer challenge syntax and parameters.
- [RFC 6750 `3.1 — Bearer Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1): request/token/scope errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, AS caller authorization, token state, and errors.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): HTTP 200 with `active:false`.
- [RFC 7662 `2.3 — Introspection Error Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3): AS returning HTTP 401 when RS caller credentials are wrong.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): JSON schema `type/title/status/detail/instance` and security considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP statuses, `WWW-Authenticate`, `Retry-After`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, token confidentiality, replay.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and DPoP challenge/nonce errors.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/): Bearer authentication entry point/filter flow.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenAuthenticationProvider` and introspection.
- [Spring Security — BearerTokenAuthenticationEntryPoint Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): Bearer challenge behavior.
- [Spring Security — BearerTokenAccessDeniedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): insufficient scope semantics.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, `ErrorResponse`, `ResponseEntityExceptionHandler`.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test support and limitations.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): input/authentication/error hardening.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, domain/tenant owner authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): PII/credential redaction in logs.

> **Takeaway:** **Consistent error responses for opaque tokens must clearly separate three facts:** (1) **token is unusable**: per RFC 7662, the AS can return HTTP 200 `active:false` and the RS typically returns `401 invalid_token`; (2) **token is authenticated yet lacks permission**: typically `403 insufficient_scope` or `403/404` per domain ACL; (3) **RS cannot verify because of AS failure/timeout/wrong credentials**: fail closed and do not lie to the client that the token was revoked. Preserve `WWW-Authenticate: Bearer` per RFC 6750, use `application/problem+json` per RFC 9457 when a body is needed, and always keep the HTTP status and body `status` aligned. Spring Security requires entry point/access denied handlers **at the security filter boundary**, not just `@ControllerAdvice`; API Gateways and SDKs must not strip challenges, trigger refresh loops, or recklessly retry non-idempotent requests. **No error response may ever create a privileged principal when token evidence is insufficient, and no error message may ever expose a bearer token or sensitive data.**
