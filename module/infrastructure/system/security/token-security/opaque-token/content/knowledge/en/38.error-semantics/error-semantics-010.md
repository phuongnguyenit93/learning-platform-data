# Avoiding Sensitive Detail Leakage

In a **Resource Server (RS)** using **OAuth 2.0 opaque access tokens**, an error response is not merely "return 401 or 403." A message such as `"token=abc123 revoked because account alice@example.com in tenant-payments was locked"` can simultaneously leak a **Bearer credential** and expose identity, account status, tenant, security mechanisms, and internal reasons the caller **must not know**. Even when the HTTP request is rejected, the error response itself and the error-recording infrastructure can become data leakage channels.

This lesson covers **"Avoiding Sensitive Detail Leakage"** in the **Error Semantics** chapter of module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. The module's scope is understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, verifying via **RFC 7662 introspection** at the Resource Server, while managing scope, audience, expiration, revocation, caching, and fault tolerance. The focus here is **preserving standard error meaning for the client while minimizing information an attacker can gather**, across both public responses and internal logs/traces/metrics/events.

> **Core rule:** **Never place raw access/refresh tokens, Resource Server credentials, introspection contents, claims/PII, revocation reasons, AS topology, or exceptions/stack traces into public errors.** Return an **error code sufficient for the client to choose a safe action**, while internal diagnostics must enforce **access control, data minimization, redaction of sensitive values, and retention limits**. Never **fail open** just to hide errors: unverified tokens must still be denied.

Examples assume a Spring Security Servlet Resource Server using `OpaqueTokenIntrospector`. Snippets may need imports/test fixtures and configuration matching your actual Spring Boot/Security version. Sample HTTP error templates are **policy templates**, not guarantees of every framework's default status mapping; standard requirements are clearly separated from application choices.

## 1. Learning objectives

After this lesson, you will be able to:

1. Name at least 10 categories of sensitive data that can leak from OAuth error responses, headers, logs, and traces.
2. Distinguish **client → RS** errors from **RS → AS introspection** errors and understand the meaning of `active:false`.
3. Use `WWW-Authenticate`, `invalid_request`, `invalid_token`, and `insufficient_scope` accurately per **RFC 6750** without putting secrets into `error_description`.
4. Understand that **RFC 7662** expects a minimal `active:false` when a token is inactive, nonexistent, or the RS is not permitted to introspect it.
5. Design a unified **public error contract** paired with a controlled **internal cause taxonomy**.
6. Avoid oracles that let attackers probe whether tokens, accounts, tenants, or objects exist.
7. Configure Spring Security `AuthenticationEntryPoint` / `AccessDeniedHandler` and handle dependency failures **without echoing exception messages**.
8. Redact data across reverse proxies, APM, OpenTelemetry, SLF4J, HTTP clients, and incident tickets.
9. Preserve issuer/audience/scope/expiry/tenant/domain authorization even when the AS is unavailable.
10. Test HTTP bodies, `WWW-Authenticate`, response headers, log output, trace attributes, side effects, and differentiation across error cases.

## 2. Errors are a data boundary, not just a line of text

```mermaid
flowchart LR
    C["Client / potentially hostile caller"] --> R["Resource Server Bearer filter"]
    R --> I["OpaqueTokenIntrospector"]
    I --> A["Trusted Authorization Server"]
    A --> I
    I --> R
    R --> P["Public HTTP response: status + safe challenge/body"]
    R --> L["Internal structured audit/metrics: low sensitivity"]
    R --> D["Restricted diagnostics: protected, redacted, short retention"]
    P --> C
    L --> O["Operators and security monitoring"]
    D --> S["Authorized incident responders only"]
```

A request can travel through **client SDK → CDN → API gateway → Spring Security → HTTP client → AS → application database**. Each layer has its own error mechanism:

- Spring may create `OAuth2AuthenticationException` or `AccessDeniedException`.
- The HTTP client may throw connection timeout, TLS, 401/5xx, or JSON parsing errors.
- AS introspection may return `{"active":false}` for an inactive token.
- Domain services may detect insufficient ACLs, a suspended account, or a tenant mismatch.
- The API gateway may return 401/403/429/503 independently of Spring.

**If you merge everything into `exception.getMessage()` and return it to callers**, you turn every internal layer into a public diagnostic API. Proper design **standardizes public semantics** while **keeping detailed technical classification inside systems with restricted access**.

## 3. Model of assets to protect

| Data | Example or source | Why dangerous if leaked |
|---|---|---|
| Raw opaque access token | `Authorization: Bearer ...` | Can be replayed as a credential |
| Refresh token | BFF/AS token storage | Can request new access tokens |
| RS introspection client secret | `Authorization: Basic ...` to AS | Impersonate RS to probe token state |
| mTLS client certificate private key | Keystore/connection config | Spoof sender/client to AS or RS |
| DPoP private key/proof/replay state | Sender-constrained request | Increases replay risk or aids replay-protection analysis |
| User identifier, email, phone | `sub`, `username`, `email` | Identity/PII discovery and activity correlation |
| Tenant ID, organization name | `tenant_id`/resource URI | Customer/organization enumeration |
| Scope, role, group, entitlement | `scope`, `groups`, `roles` | Exposes policies/privileged operations |
| Audience, issuer/trust metadata | `aud`, `iss` | Reveals trust topology and resource boundaries |
| Detailed token status | Expired/revoked/disabled/unknown | Token-state oracle, account enumeration |
| AS internal endpoints | Host, port, cluster, IP | Attack surface and infrastructure mapping |
| Stack traces/classpath/SQL query | Exception/debug response | Reveals framework, schema, source locations |
| Object existence/ownership | Order 42 belongs to tenant B | Cross-tenant data leakage |
| Cache key/token fingerprint | HMAC/SHA digest | Correlation, high-cardinality, secret derivation risks |
| Correlation IDs | `request_id` | If guessable/unbound, may aid unauthorized log lookup |

**Opaque tokens are not "automatically anonymous."** While the opaque string does not self-describe claims to the caller, the AS and RS possess full details. Leaking introspection responses or returning raw principals destroys the benefit of data minimization.

## 4. Four leakage surfaces often overlooked

### 4.1 Public HTTP response

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "Invalid token 8f4e... of user alice@example.com",
  "issuer": "https://auth-int-2.internal.example",
  "revocation_reason": "risk-engine-high-risk"
}
```

**Wrong:** Returning the token, PII, internal AS details, and revocation reason. Callers do not need these values to know they lack a valid credential.

### 4.2 HTTP headers

`WWW-Authenticate` has parameters `error`, `error_description`, `error_uri`, `scope`, and `realm`. Headers are also data that CDNs, reverse proxies, and APMs may log. **Headers are no safer than bodies.**

### 4.3 Logs/traces/metrics

```text
ERROR introspection failed:
  POST https://auth-internal:9443/introspect
  Authorization=Basic c...
  body=token=opaque-secret...
  response={"active":true,"sub":"alice","email":"alice@example.com"}
```

This log leaks even more credentials/PII than a public HTTP response, especially when logs flow through multiple vendors or have long retention.

### 4.4 Indirect systems

Debug dumps, crash reports, support tickets, screenshots, browser devtools, alert payloads, tracing baggage, replay/capture tooling, analytics, API doc examples, and CI test artifacts can all hold **real requests/responses**. "The API body is masked" is **not enough** if those systems send tokens elsewhere.

## 5. Two error paths that must be strictly separated

**Path A — Client → Resource Server:**

```text
Browser / BFF / Service
    Authorization: Bearer T
              |
              v
Resource Server
    token extraction -> AS introspection -> scope/audience/ACL
              |
              v
Public API error (401/403/... safe semantics)
```

**Path B — Resource Server → Authorization Server:**

```text
Resource Server (as authenticated introspection client)
    POST /introspect
    Authorization: Basic <RS credential>
    body token=<T>
             |
             v
Authorization Server
    200 {"active":true,...}
    200 {"active":false}
    401 for RS caller auth failure
    5xx/timeout/etc if unavailable
```

**A 401 from the AS introspection endpoint is not a 401 from the RS to the OAuth client.** It typically means the **RS credential used to query the AS was rejected**, not proof that token T expired. Never copy AS status/body/headers verbatim to the client; specifically never forward the AS's `WWW-Authenticate` or `client_secret`.

## 6. RFC 6750: purpose of `WWW-Authenticate`

`RFC 6750 `3` defines how a Bearer protected resource challenges clients via `WWW-Authenticate`. When a request carries no credentials or its token does not grant access, the RS must supply a challenge per RFC rules; optional parameters may assist the client.

Common fields:

| Parameter | Meaning | Risk if misused |
|---|---|---|
| `realm` | Protection zone understood by client | Unnecessary tenant/cluster/private host names |
| `error` | Machine-readable registry code, e.g., `invalid_token` | Never fabricate values containing token contents |
| `error_description` | Developer explanation, optional | **Never include root cause/PII/exception message** |
| `error_uri` | Absolute error documentation page, optional | Never use client-controlled URLs or internal hosts |
| `scope` | Required scopes for the request, optional | May expose privileged capabilities / tenant policy |

Several fields here are **OPTIONAL**. RFC 6750 allows the RS to include `error_description`/`error_uri` without **requiring** them. When authentication info is absent, the RFC recommends **not returning an error code or detailed explanation**, typically sending only the Bearer challenge.

### Minimal template when Bearer is missing

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0
```

`realm="orders"` is a fixed server-controlled value. **Do not** use `realm="tenant-b-client-4921"` if tenant identity does not need disclosure.

## 7. Three standard Bearer error codes and their meanings

**RFC 6750 `3.1** defines:

| `error` code | Case | Typically suitable HTTP | Public detail |
|---|---|---|---|
| `invalid_request` | Request missing/bad Bearer parameters, multiple credential methods, malformed | **400** (SHOULD) | Report only that request is invalid |
| `invalid_token` | Token expired, revoked, malformed, or unacceptable | **401** (SHOULD) | Do not say expired vs revoked |
| `insufficient_scope` | Authenticated token lacks privileges | **403** (SHOULD) | No need to expose internal policy |

**HTTP status is not about "hiding everything":** Legitimate clients still need to know when to supply a token, request a new token, or stop a forbidden action.

### Invalid token template

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"code":"unauthorized","message":"Authentication is required."}
```

### Active token lacking scope template

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Cache-Control: no-store
Content-Type: application/json

{"code":"forbidden","message":"Access is not permitted."}
```

`scope="orders:read"` may be disclosed when the client genuinely needs it to request consent and policy allows it, but **never automatically list every role/admin scope**. Spring Security default handlers may generate a `WWW-Authenticate` differing from this example; the goal is to **verify the real contract without printing secrets**.

## 8. Do not turn `error_description` into a debug channel

This is an anti-pattern:

```java
String header =
    "Bearer error=\"invalid_token\", error_description=\""
    + exception.getMessage() + "\"";
response.setHeader("WWW-Authenticate", header);
```

Exception messages can contain:

- Raw tokens thrown by libraries as `Invalid token abc...`.
- Introspection URLs/hosts/ports of the AS.
- AS bodies carrying `sub`, `scope`, email, tenant metadata.
- Java classes, packages, SQL tables, circuit breaker names.
- Newlines or quotes causing **header injection/response splitting** if concatenated unchecked.

**Do not think "escaping fixes it."** Even properly escaped, a message containing secrets must **not be disclosed**. Replace with an **allowlisted static code/description** from a trusted error category.

```java
// Định nghĩa thông điệp công khai cố định, không gồm exception detail.
private static final String BEARER_INVALID =
    "Bearer realm=\"orders\", error=\"invalid_token\"";
```

If an application needs more specific reasons in the UI, place them in an **authenticated internal support page**, not in Bearer token errors queryable by strangers.

## 9. Do not push internal `scope` values carelessly into challenges

RFC 6750 allows reporting required scopes on `insufficient_scope`. Yet in an API with `admin:users:delete` or per-tenant scopes, putting them in headers can tell attackers the names of privileged actions:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="internal:fraud:override tenant-b:admin:root"
```

Risks:

- Attackers compile a list of privileged scopes/capabilities.
- Tenant names/IDs leak through scope namespaces.
- Clients automatically request overly broad scopes unintentionally.
- Error headers can appear in proxy logs.

**Recommended policy:** Return only `error="insufficient_scope"`, and include `scope` only when the scope is part of the **documented public client contract** and the caller already has appropriate context. Record missing privileges in internal metrics using **bounded-cardinality scope categories** rather than raw roles.

## 10. RFC 7662: `active:false` does not reveal why

Per **RFC 7662 `2.2–2.3**, an introspection request that is **authenticated and authorized to call the endpoint** should receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

for cases such as:

1. Token does not exist at this AS.
2. Token exists yet is inactive (expired/revoked).
3. RS is **not permitted** to introspect that specific token.

The RFC recommends **omitting reasons and extra metadata** for inactive tokens to prevent disclosing token state to third parties. **Do not add `expired_at`, `revocation_reason`, `sub`, or `tenant_id` to inactive responses** just for debugging convenience.

### What the RFC does not say

`active:false` is **not** proof that a token is always "revoked" or a user is locked. A token may be active at the AS yet **not belong to the current resource/introspection caller**, so the AS returns `active:false`. Never infer an exact cause from this boolean in UI/support views.

### Wrong

```json
{
  "active": false,
  "exists": true,
  "email": "alice@example.com",
  "revoked_at": "2026-12-01T10:05:00Z",
  "revoked_by": "fraud-service"
}
```

**Why wrong:** The AS turns into a token-status/user-enumeration oracle even when requests authenticate with an RS credential; not every RS is authorized to see that metadata.

## 11. When does AS introspection return 401 and why must it not be forwarded?

**RFC 7662 `2.3**: If an RS uses client credentials to call introspection and the credentials are invalid, the AS returns **HTTP 401**. For the queried token, that is an **RS-to-AS authentication failure**, not proof the user's token is bad.

### Distinguish

```text
Client -> RS:
  GET /orders Bearer T

RS -> AS:
  POST /introspect token=T
  RS Basic credential = wrong

AS -> RS:
  401 Unauthorized

RS -> Client:
  Safe dependency/authentication-unavailable result
  no raw AS body or AS WWW-Authenticate forwarded
  NO authenticated principal
```

If the RS calls the AS and receives:

- `401`: RS caller auth failure / config or credential rotation issue.
- `403` (AS-specific): permission to introspect denied, contract-specific.
- `429`: AS rate limiting/overload.
- `5xx`: AS fault.
- Connect/read/TLS/DNS timeout: **no trustworthy verification response**.

All of these represent **unknown token state** from the RS's viewpoint if no unexpired verified cache entry exists. **Do not guess and map them to `{"active":false}`, nor return `invalid_token` as an evidenced conclusion.** Public responses may use 503 via **custom safe dependency mapping**; this is **not guaranteed default Spring Security behavior**.

## 12. Matrix of error classes and disclosed data

| Source/condition | Internal cause (never disclose verbatim) | Public class | Notes |
|---|---|---|---|
| Missing Authorization on protected route | `NO_CREDENTIAL` | 401 + Bearer challenge | Leak no account/token details |
| Malformed Bearer header | `MALFORMED_BEARER` | 400/401 per parser policy | `invalid_request` when appropriate |
| Token confirmed inactive by AS | `VERIFIED_INACTIVE` | 401 `invalid_token` | Never state revoked/expired/nonexistent |
| Token wrong issuer/audience | `WRONG_RESOURCE` | 401 generic unacceptable token | Never list allowed audiences |
| Valid token lacking scope | `INSUFFICIENT_SCOPE` | 403 | Optional safe `scope` |
| Token has scope but ACL denies | `OBJECT_ACL_DENY` | 403 or 404 per contract | Never disclose object owner |
| Tenant suspended | `TENANT_SUSPENDED` | 403/404 generic | Never leak suspension reason |
| RS→AS 401 | `AS_CLIENT_AUTH_FAILURE` | Dependency class, fail closed | Never echo AS challenge |
| RS→AS 5xx/timeout | `AS_UNAVAILABLE` | 503 if custom mapped | Never fake token inactive |
| Malformed introspection JSON | `AS_PROTOCOL_INVALID` | Dependency/protocol class | Never return AS body |
| Rate limit at RS | `RATE_LIMITED` | 429 if policy | Never expose quotas/tenant traffic |
| Unexpected Java exception | `INTERNAL_ERROR` | 500 generic | No stack trace |

HTTP codes are an **application contract that must be tested**. Some default Resource Server authentication errors may return 401 via the Bearer entry point even when the upstream AS is unavailable; returning 503 requires **separate exception classification and filter/handler mapping** without breaking security semantics. Choosing 403/404 for object ACLs is an anti-enumeration choice that must be applied **consistently**.

## 13. Public error contract: minimal yet useful

A safe, integration-friendly JSON response may include:

```json
{
  "code": "unauthorized",
  "message": "Authentication is required.",
  "request_id": "req-72a91"
}
```

**Fields to consider**:

- `code`: approved enum such as `unauthorized`, `forbidden`, `temporarily_unavailable`, `rate_limited`.
- `message`: static sentence containing no user/tenant/token/DB/AS detail.
- `request_id`: opaque random/trusted correlation identifier with no PII, and never permitting public log queries by ID alone.
- `status` if following RFC 9457 Problem Details; no need to echo sensitive paths.
- `documentation_url` pointing only to a known-safe public page, never an internal AS URL.

**Fields to avoid**:

```json
{
  "token": "<raw-token>",
  "email": "alice@example.com",
  "token_expiry": "2026-12-05T12:00:00Z",
  "tenant_id": "tenant-b",
  "required_admin_scopes": ["billing:refund:superuser"],
  "as_endpoint": "https://auth-db-staging.internal",
  "exception": "org.postgresql.util.PSQLException",
  "stack": "at com.example...line 156",
  "sql": "SELECT * FROM users...",
  "debug": "secret-value"
}
```

**Never use** `exception.toString()`, `getLocalizedMessage()`, or `Throwable#getCause()` to populate public JSON. Regex sanitizers can miss many secret/PII formats; **an allowlisted schema from controlled sources** is far more reliable than blacklisting.

## 14. Sensible status rules without over-disclosure

An API should distinguish enough for clients to behave properly:

- **401**: supply/replace credentials per client policy; no need to reveal whether a token exists or was revoked.
- **403**: caller is authenticated yet unauthorized; do not endlessly retry/refresh to "bypass" permissions.
- **400**: wrong request format (especially `invalid_request`); do not include malformed raw input in messages.
- **404**: when anti-enumeration policy conceals unauthorized objects as if nonexistent.
- **429**: rate-limit request/token sprays; `Retry-After`, if present, must follow policy without revealing secret capacity/rate limits.
- **503**: validation dependency unavailable, only when the application defines clear mapping; never fake "bad token."
- **500**: unexpected application error; generic publicly, internal incident ID.

**Do not pick one status code for everything for "maximum security"** if it makes clients refresh tokens endlessly, spikes AS load, or destroys needed error classification. The rule is to **minimize sensitive details without falsifying error semantics**.

## 15. Token-status oracle: what can an attacker learn from errors?

Suppose an attacker sends guessed or partially captured tokens:

```text
T1 = random string
T2 = captured token from old incident
T3 = token of another tenant or resource
```

If the RS replies:

```text
T1 -> "No such token in DB"
T2 -> "Token revoked by fraud team"
T3 -> "Active for tenant-b; insufficient scope at tenant-a"
```

then the attacker learns **which tokens are real, were once valid, belong to which tenant, and why they were revoked**. This is a **token-state oracle**; it aids phishing, brute force, attack timing, and target discovery.

### Responses should be nearly indistinguishable for unacceptable credentials

```text
Token malformed / nonexistent / revoked / expired /
wrong issuer / wrong audience for this RS
    -> same public invalid_token class (as policy)
    -> no token identity or reason revealed
```

This does not mean **collapsing all causes internally**. Security telemetry can record exact `expired`, `wrong_aud`, `verified_inactive`, and `as_unknown` after authenticated checks, while **never emitting those distinctions in public responses to unauthorized callers**.

### Especially with `active:false`

The RFC 7662 AS is designed to avoid revealing why a token is inactive. The RS should not **guess reasons** by inspecting token format/prefix and returning distinct explanations. With opaque tokens, the RS **cannot read claims from the token string** like an unverified JWT; do not build "debug features" around token syntax.

## 16. Timing side channel: identical responses can still leak data

Even when every body is `{"code":"unauthorized"}`, an attacker can measure:

```text
Random token not in short negative cache -> AS call 125ms
Previously seen revoked token -> negative cache hit 3ms
Wrong-issuer token -> immediate reject 1ms
Known active wrong-audience token -> AS call 220ms
```

Timing differences can hint which tokens were seen before, are active at the AS, or belong to which trust domain. In practice you cannot promise "constant-time across every network path," yet you should reduce **easily exploited discrepancies**.

### Mitigations

- Keep **public error class/body/headers** consistent across equivalent unacceptable credentials.
- Never enable `token exists`/`issuer detected` debug branches observable publicly.
- Enforce rate limits, token format/length limits, concurrency caps, and AS abuse detection.
- If using negative caching, cache only **verified inactive** per policy with small TTLs and bounded memory; review timing-oracle risks.
- HMAC cache keys and partition by AS/RS/audience/policy; never expose a cache-state lookup endpoint.
- Inspect response sizes, cache-control, retry behavior, and latency distributions in security tests.
- If sensitive timing masking is required, consider bounded equalization per threat model; **never sleep 1 second uniformly on every request** and cause DoS/thread exhaustion.

**Timing leaks do not live only in code**: DNS, keep-alive, AS load, warm/cold caches, CDNs, and HTTP/2 connection reuse all create variance. Sound design **bounds probing capability and disclosed info** rather than claiming network constant-timeness.

## 17. Tenant/user/resource enumeration via errors

Errors can expose **that an object exists** even when the caller lacks permission:

```text
GET /tenants/tenant-a/orders/9991
-> 404 "Order not found"

GET /tenants/tenant-b/orders/9991
-> 403 "Order exists but belongs to tenant-b"
```

Even without returning order data, an attacker can enumerate customers, records, owners, user status, or role hierarchies.

### Two strategies

**Explicit-permission 403**: suits cases where the caller is authenticated and permitted to know the object exists, yet the action is forbidden. Helpful for debugging and legitimate client UX.

**Non-disclosing 404**: suits cases where policy requires hiding existence from unauthorized callers. Response bodies, sizes/latencies (within reason), pagination/count/search behavior, and related APIs must all align.

**No universal standard forces every ACL denial to be 404.** Choose the contract based on what callers are allowed to learn and apply it **consistently**.

### Tenant isolation

- Never return `"tenant-b is suspended"` to a tenant-A token.
- Never reflect `allowed_tenants=[A,B,C]` on access denial.
- Never return `"user alice has finance-admin role but your scope insufficient"`.
- Never use cache misses vs cache hits to expose `client_id`/`sub` in responses.
- With multi-issuer setups, never return the list of issuer introspection URIs to attackers.

## 18. Exception details in `WWW-Authenticate` are also a vulnerability

Some apps build challenges from AS results:

```http
WWW-Authenticate: Bearer realm="auth-db-02.internal", error="invalid_token", error_description="Unknown token 8c7f..., lookup latency 87ms, tenant=acme"
```

This is a **public header** that gets copied across CDNs, error logs, and browser devtools. When `error_description` includes newlines/quotes from untrusted input, it can also cause header parsing/injection bugs.

### Safety rules

- Take `error` from an allowlist: `invalid_request`, `invalid_token`, `insufficient_scope` when semantically accurate.
- `error_description` is optional; prefer omitting it completely or using a static sentence.
- `error_uri`, if present, must be an **allowlisted** docs URL, never built from token or caller Host.
- `realm` must be a constant or approved public resource alias; never an internal AS hostname, tenant secret, or customer billing ID.
- `scope` is optional and should disclose only required documented public permissions.
- Never let `client_secret`/`token`/`sub` appear even if HTML/URL-encoded.
- Headers must contain only valid HTTP/RFC 6750 characters; build via framework APIs rather than string concatenation from exceptions.

### Checking only the JSON body is not enough

```text
assert body does NOT contain raw token
assert WWW-Authenticate does NOT contain raw token
assert Location / Server-Timing / X-Debug-* do NOT leak credentials
assert proxy access log does NOT contain Authorization / token form
```

## 19. Diagram of safe public mapping and internal diagnostics

```mermaid
flowchart TD
    RAW["Exception / AS outcome / domain denial"] --> CL["Internal typed classifier"]
    CL --> A{"Verified status or trusted category?"}
    A -->|Missing credential| E401["401 Bearer challenge (no error detail)"]
    A -->|Verified invalid token| EI["401 invalid_token (generic)"]
    A -->|Valid token, missing scope| E403["403 insufficient_scope, safe fields"]
    A -->|Domain ACL denied| EACL["403/404, no object existence leak"]
    A -->|AS unverified / dependency outage| E503["503 optional custom mapping, fail closed"]
    A -->|Unknown exception| E500["500 generic"]
    CL --> MET["Restricted metrics by low-cardinality error class"]
    CL --> AUD["Restricted audit with request id & redacted context"]
    E401 --> C["Client receives minimum detail"]
    EI --> C
    E403 --> C
    EACL --> C
    E503 --> C
    E500 --> C
```

**Note:** `"verified invalid"` can mean AS `active:false` or failing token validation policy; it is not a way to assert "user was revoked." Inside the internal classifier, separate **transport unavailable** from **AS returned inactive**. With custom Spring Security filters, converting AS errors to 503 must be designed at the proper exception translation boundary, not solely in a `@ControllerAdvice`.

## 20. Spring Security defaults: use the right error handlers

In Spring Security Servlet Resource Server, key classes include:

- `BearerTokenAuthenticationFilter` extracts tokens from requests and authenticates via `AuthenticationManager`/`OpaqueTokenIntrospector`.
- `BearerTokenAuthenticationEntryPoint` issues the Bearer challenge when authentication is needed.
- `BearerTokenAccessDeniedHandler` handles access denial per Bearer semantics.
- `AuthenticationEntryPoint` handles authentication/unauthenticated errors.
- `AccessDeniedHandler` handles authenticated principals lacking permission.
- `OpaqueTokenAuthenticationProvider` uses `OpaqueTokenIntrospector` to build Authentication.
- `ExceptionTranslationFilter` handles certain exceptions in the filter chain, **not every exception thrown by filters preceding it** the way controller advice does.

### Standard Bearer configuration per API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.http.HttpMethod.GET;

@Configuration(proxyBeanMethods = false)
class OrdersSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http, OpaqueTokenIntrospector introspector
    ) throws Exception {
        var entryPoint = new BearerTokenAuthenticationEntryPoint();
        var denied = new BearerTokenAccessDeniedHandler();

        entryPoint.setRealmName("orders");
        denied.setRealmName("orders");

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(entryPoint)
                .accessDeniedHandler(denied)
                .opaqueToken(opaque -> opaque.introspector(introspector))
            )
            .build();
    }
}
```

**Goal:** Use framework Bearer error handlers instead of manually concatenating `WWW-Authenticate` from exceptions. **However**, custom `OpaqueTokenIntrospector`/`OAuth2AuthenticationException` instances can carry error descriptions with sensitive contents; you must still **verify via HTTP tests**, never assuming "framework defaults" automatically scrub every secret from custom exceptions.

### Scope and audience

`SCOPE_orders:read` is **only** a coarse-grained authority. Validate issuer/audience/expiry/tenant/sender binding from the trusted AS profile plus domain ACLs. A 403 handler must never add scopes to "help the user retry."

## 21. Safe custom 401 JSON: static message, no exception echo

When an API needs a consistent JSON body, you can write a custom `AuthenticationEntryPoint`. The template below is **deliberately minimal** and **never discloses `error_description` or internal causes**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;

public final class SafeJsonBearerEntryPoint
        implements AuthenticationEntryPoint {

    @Override
    public void commence(
        HttpServletRequest request,
        HttpServletResponse response,
        AuthenticationException exception
    ) throws IOException {
        if (response.isCommitted()) {
            return;
        }

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
            HttpHeaders.WWW_AUTHENTICATE,
            "Bearer realm=\"orders\""
        );
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
            "{\"code\":\"unauthorized\","
            + "\"message\":\"Authentication is required.\"}"
        );
    }
}
```

**How to read the template:**

- Never read data from `exception` or `request.getHeader("Authorization")` when writing the body/headers.
- Never echo path/tenant/query in the response.
- Fixed `Bearer realm`, no `error_description`. For requests carrying an invalid token, **RFC 6750 recommends `error`**; if stricter compliance is desired, classify `invalid_token` and emit a controlled **static** code without turning on introspection details. This template prioritizes **privacy minimization** rather than mimicking every default behavior.
- Other headers may already be added by gateways/filters; production must align contracts and edge caching.
- `Cache-Control: no-store` on error responses is **defense in depth** across intermediaries; it does not replace token security.
- Test that routes are wired properly via `oauth2ResourceServer(oauth2 -> oauth2.authenticationEntryPoint(new SafeJsonBearerEntryPoint())...)`. This handler does not classify AS outages into 503 on its own.

### Caution when catching exceptions

If a custom filter throws `OAuth2AuthenticationException` before `ExceptionTranslationFilter`, `@RestControllerAdvice` usually cannot catch it. **Use proper Spring Security/Resource Server hooks** and test status/challenge on real requests.

## 22. Custom 403: do not turn domain ACL denials into "insufficient scope"

An `AccessDeniedHandler` that blindly attaches:

```http
WWW-Authenticate: Bearer error="insufficient_scope", scope="billing:charge"
```

to **every** `AccessDeniedException` can convey the wrong meaning: a domain policy denial may be due to tenant/owner/fraud even when the token **has sufficient scope**. It also exposes internal scopes.

### A generic 403 handler when the app minimizes disclosure

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;

public final class SafeJsonAccessDeniedHandler
        implements AccessDeniedHandler {

    @Override
    public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        AccessDeniedException denied
    ) throws IOException {
        if (response.isCommitted()) {
            return;
        }

        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
            "{\"code\":\"forbidden\","
            + "\"message\":\"Access is not permitted.\"}"
        );
    }
}
```

**This is a generic 403 handler that does not emit `insufficient_scope` for domain ACLs.** If an endpoint needs standard Bearer `insufficient_scope` challenges when lacking scope, keep the default `BearerTokenAccessDeniedHandler` or classify trusted authorization decisions **explicitly** before writing challenges. Never guess by matching exception class names or parsing `exception.getMessage()`.

### Where to attach custom handlers

```java
.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationEntryPoint(new SafeJsonBearerEntryPoint())
    .accessDeniedHandler(new SafeJsonAccessDeniedHandler())
    .opaqueToken(opaque -> opaque.introspector(introspector))
)
```

Do not register **both** default and custom handlers on the same chain expecting both to run; Spring picks based on chain configuration. With multiple `SecurityFilterChain` instances, test each chain individually.

## 23. Classify AS errors properly in the adapter before choosing a public status

A practical goal is never confusing:

```text
AS returned HTTP 200 {"active":false}
   -> VERIFIED INACTIVE
   -> RS 401 invalid_token (generic)

AS cannot be reached / RS secret invalid / malformed AS response
   -> INTROSPECTION UNAVAILABLE / UNKNOWN
   -> RS no principal; optional 503 custom mapping
```

**Do not write:**

```java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return null;                   // Kích hoạt NPE/ambiguity downstream.
}
// Hoặc: return allowAllPrincipal(); // Nghiêm trọng: fail open.
```

### Typed outcome pseudocode (not a built-in Spring API)

```java
// PSEUDOCODE: chỉ ở adapter boundary có đủ thông tin nguồn lỗi.
sealed interface InternalTokenCheck {
    record VerifiedActive(VerifiedMetadata metadata)
        implements InternalTokenCheck {}
    record VerifiedInactive() implements InternalTokenCheck {}
    record DependencyUnavailable(String safeCategory)
        implements InternalTokenCheck {}
}

InternalTokenCheck checkAtTrustedAS(String rawToken) {
    // 1. Perform authenticated RFC 7662 POST over trusted HTTPS.
    // 2. Parse active as strict JSON boolean.
    // 3. Distinguish AS caller credential/transport/protocol failure.
    // 4. NEVER return VerifiedActive on timeout/malformed responses.
    // 5. Do not put token or AS body into thrown exception messages.
    throw new UnsupportedOperationException("Implement by AS profile");
}
```

### Returning 503 requires real wiring

Spring Security's `OpaqueTokenIntrospector` commonly throws authentication/introspection exceptions when remote calls fail, and filters may map them to 401. If you want public 503 during an AS outage:

1. Normalize errors **at the AS HTTP client adapter** using internal types, never substring matching on messages.
2. Maintain **no authenticated principal** for all unknown outcomes.
3. Use handler/filter integration matching where exceptions occur in the filter chain.
4. Prevent `ExceptionTranslationFilter`/Bearer entry point from writing 401 before custom 503 selection runs.
5. Write MockMvc + AS stub integration tests for timeouts, AS HTTP 401, 5xx, malformed responses, and `active:false`.
6. Ensure proxies/CDNs never record or forward AS secrets or response bodies in 503s.

**Do not promise** `@ExceptionHandler(OAuth2AuthenticationException.class)` on a controller alone will suffice. Bearer authentication failures happen **before the controller**.

## 24. Spring Boot default error bodies and stack traces

Beyond Spring Security errors, Spring Boot error handling across versions may include settings such as:

```yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
```

These are **suggestions for Spring Boot versions supporting these properties**; verify property bindings, custom error handling, and actuator/management endpoints in your project's version. Some Spring Boot versions/defaults may differ.

### Why properties alone are not enough

- A custom `@RestControllerAdvice` can return `exception.getMessage()` regardless of configuration.
- Spring Security filters have separate hooks that bypass `BasicErrorController`.
- Reverse proxies can generate error pages containing upstream hosts/IPs.
- HTTP client libraries can log request bodies on exceptions.
- `ResponseStatusException` holds a developer-supplied reason; if that reason holds a secret, it can appear elsewhere.
- Dev profiles enabling debug/trace may accidentally run in production.
- Spring Actuator `env`/`configprops`/`httpexchanges` can expose excessive detail if left open publicly.

**Verification must run against real HTTP network responses**, not just asserting YAML properties exist.

## 25. Problem Details (RFC 9457): usable while staying safe

An API may use media type `application/problem+json` per **RFC 9457**, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "request_id": "req-72a91"
}
```

**Risk:** `detail` and `instance` can leak exception messages, object paths, query strings, token URLs, or tenant identifiers if copied automatically from requests. Always:

- Use `type` from a fixed public registry, never an internal AS URL.
- Use static `title`/`detail` per error class.
- Never echo `Authorization` or query parameters.
- If using `instance`, choose a safe path/correlation value, never URLs carrying credentials.
- Server-generate/validate opaque `request_id`s that do not allow public internal-log lookup by ID alone.
- Preserve Bearer `WWW-Authenticate` semantics; Problem Details **does not replace OAuth challenges**.

**RFC 9457 is an error presentation format**, not a license to expose internals. Clean formatting never guarantees privacy by itself.

## 26. Caching, browsers, CDNs, and `Cache-Control` for authentication errors

A subtle risk: a CDN or shared proxy accidentally caches a 401/403 response containing tenant metadata and serves it to another request. An error API response might carry `Set-Cookie`, `WWW-Authenticate`, or user details.

### Conservative configuration

```http
Cache-Control: no-store
Pragma: no-cache
```

Using `no-store` on authentication/authorization errors holding sensitive data or context is defense-in-depth. `Pragma: no-cache` merely assists legacy intermediaries. At CDNs/proxies, **explicitly configure no-caching** for private authenticated resources and error representations when policy disallows caching.

### Do not rely solely on `Vary: Authorization`

`Vary` can affect cache keys, yet it does not replace `no-store`/proper cache policies. If a token is passed in a URL query (discouraged), credentials can appear in cache keys, analytics, browser history, Referer headers, and access logs.

### Introspection cache differs from HTTP cache

- **Introspection cache** stores token verification outcomes at the RS, governed by TTL/security policy.
- **HTTP response cache** stores GET/403/401 responses at edges/browsers.

Never use HTTP cache TTLs to decide if a token is `active`, and never let AS `active:false` be cached infinitely as a public 401 due to a misconfigured shared cache key.

## 27. Ingress/reverse proxy: request lines, headers, and access logs

Many systems mask application logs while Nginx/Envoy/API gateways still record:

```text
GET /callback?access_token=opaque-secret HTTP/1.1
Authorization: Bearer opaque-secret
Cookie: refresh_token=...
X-Api-Key: ...
```

### Guardrails

- Never use URL query parameters to carry Bearer tokens; RFC 6750 warns against the query method due to leakage. Prefer `Authorization: Bearer` per contract.
- In access logs, record only **route templates/safe paths**, never full queries; avoid `$request` or raw full URLs if queries contain secrets.
- Never log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, AS `client_secret`, or `token=...` form bodies.
- Disable request/response body capture on auth/introspection endpoints; allowlist fields instead of blacklisting.
- Validate format/length on client-supplied request IDs and replace untrusted values with server-generated IDs.
- If a WAF supports sampling, sampling does **not** make raw credentials safe to store publicly.
- Propagate `traceparent`/trace IDs per trust policy without putting tokens or user emails in baggage.
- If proxies emit `X-Debug-Upstream`/`Server-Timing`, review that metadata before serving to the Internet.

### Redirect scenario

An error handler returning `Location: https://auth-internal.../?token=T` can send tokens to untrusted targets or browser history. Never redirect/copy raw tokens; UI login redirects must use OAuth with state/PKCE and URL allowlists without embedding credentials.

## 28. Logging in Java: structured fields are safer than reckless `log.error(e)`

### Anti-pattern

```java
log.error("Introspection failed for token={} at url={}, body={}",
    rawToken, introspectionUrl, responseBody, exception);
```

Even when public bodies are scrubbed, log collectors, backups, and support exports still receive tokens, metadata/PII, and exception causes. `log.error("...", exception)` can print **stack traces and exception messages** holding AS bodies/URIs/secrets; inspect client library behavior.

### Data-minimized audit template

```java
// Only low-cardinality, previously classified categories.
String requestId = verifiedRequestIdProvider.current();
String resourceAlias = "orders-api";
String category = "AS_CONNECT_TIMEOUT"; // allowlisted enum, not e.getMessage()

log.warn("oauth_introspection_unavailable requestId={} resource={} category={}",
    requestId, resourceAlias, category);
```

**Limits:** `verifiedRequestIdProvider` is an assumed helper. Never place `requestId` into global metric labels because of cardinality. Stack traces needed for investigation belong in **restricted diagnostics** with sanitization/retention/access control; never log throwables at WARN by default for every invalid token.

### Log-level policy

| Event | Recommended approach | Avoid |
|---|---|---|
| Missing Bearer | Aggregate metric; may skip per-request log | Logging every 401 as ERROR with full headers |
| Invalid token from caller | Aggregate count + rate limit | Printing token or PII |
| Wrong audience/tenant | Security counter + protected audit | Exposing tenant IDs publicly |
| AS timeout/outage | WARN/ERROR aggregate + request ID | Dumping AS HTTP request/response |
| Unexpected exception | Error with restricted sanitized diagnostics | Stack trace to HTTP caller |
| Incident investigation | Authorized, time-bounded capture | Enabling raw cluster-wide traffic logging |

## 29. Tracing/APM/OpenTelemetry: where scrubbed logs can still leak

A trace may capture:

```text
http.request.header.authorization
http.request.body
http.url
url.full
http.response.header.www-authenticate
exception.message
db.statement
user.email
enduser.id
baggage["tenant_id"]
```

Span attribute names vary by OpenTelemetry semantic conventions and instrumentation versions; the list above shows **data types to audit**, not a claim that every agent collects all of them. `exception.message` in particular can contain raw HTTP client errors/bodies.

### Instrumentation design

1. Use an **attribute allowlist** per operation: `auth.stage`, `auth.result_category`, `as.logical_id`, `status_code`.
2. Restrict `url.full`, request query/body, and Authorization/Set-Cookie headers; strip at the source **before export**.
3. If tenant diagnostics are needed, use a pseudonymous/bounded `tenant_class` or a restricted audit channel; never put unbounded tenant IDs into metrics.
4. Never store tokens/refresh tokens/secrets in `traceparent`, baggage, or logging MDC.
5. Maintain separate retention for auth security events vs raw diagnostics; keep raw diagnostics **off** by default.
6. Collectors/exporters and vendors must enforce transport security, ACLs, data residency/contracts, and access reviews.
7. Low-percentage sampling **is not sanitization**.
8. Test telemetry end-to-end through collectors with synthetic secrets, not solely the application logger.

### Tracing diagram

```mermaid
flowchart LR
    RS["Resource Server"] --> A["AS HTTP client"]
    RS --> SP["Sanitized spans + bounded metrics"]
    A --> SP
    SP --> COL["Collector with dropping rules"]
    COL --> OBS["Restricted observability backend"]
    RS -. "raw token/body MUST NOT export" .-> OBS
```

## 30. During incidents, do not cause extra disclosure through debugging

An AS outage or token leak can tempt operators to turn on `TRACE org.springframework.security`, HTTP body logging, or cluster-wide packet captures. Yet introspection POSTs contain `token=<raw access token>` and AS caller credentials, while introspection responses contain `sub`, `scope`, `tenant_id`, `aud`, and sometimes PII.

**Safe diagnostic procedure:**

1. Use random/trusted `request_id`s to correlate public errors with internal audits.
2. Measure `AS logical ID`, DNS/connect/TLS/read/HTTP error classes, latency, and retry counts without dumping tokens.
3. Reproduce requests using **synthetic tokens and test credentials** only.
4. Never leave HTTP request/response body capture on by default for production introspection endpoints.
5. If special capture is necessary, require incident approval, strict scope/time caps, restricted storage, lifecycle rules, and access audits.
6. Disable debug settings after investigation; verify collectors/APMs stopped exporting raw values.
7. If tokens/RS credentials entered logs, treat it as **credential exposure**: assess revocation/rotation/retention, not just fixing the log message.
8. Never copy raw Authorization headers or `client_secret`s into tickets, emails, or chat.

An operator with log-read access does **not automatically have authority to wield Bearer tokens**, because log backends generally have a much wider audience than token stores.

## 31. SDKs and frontends: enough info to handle errors, no leaked secrets

| Public error | Appropriate action | Avoid |
|---|---|---|
| 401 `invalid_token` | Request new credentials per grant/refresh policy | Printing token on screen or in issue reports |
| 401 missing token | Start authorized login/token flow | Guessing identity/tenant from responses |
| 403 `insufficient_scope` | Report insufficient permission or route to valid consent | Infinite auto-requests for `admin:*` |
| 403/404 domain ACL | Show insufficient permission / not found message | Showing owner email or other tenants |
| 429 | Bounded backoff per policy | Continuing token spray |
| 503 AS unavailable | Retry if operation is idempotent within deadline | Logging users out en masse |
| 500 | Generic error + request ID | Displaying stacktraces in browser |

**Do not assume every 401 means "access token expired"**: a token may have the wrong audience/issuer, or an AS caller credential failure may be mis-mapped. With custom `503`s, do not force clients to wipe refresh tokens; remote validation failure does not prove revocation.

Client logs/telemetry are also leakage surfaces. SDKs should never report raw `Authorization`, `Cookie`, token endpoint responses, or introspection metadata to browser consoles or analytics.

## 32. Async jobs, WebSockets, SSE, and non-REST error surfaces

Not every token check concludes inside one JSON request:

- WebSocket authenticates at handshake while connections persist; reauthorization/expiry policies are needed.
- SSE/streaming connections can outlive access token lifetimes.
- Background jobs created by an authenticated user may execute hours later.
- Queue workers carry their own service identity rather than the original request's access token.
- gRPC uses statuses/trailers rather than REST HTTP `WWW-Authenticate`/JSON.

**Never serialize `OAuth2AuthenticatedPrincipal`, `SecurityContext`, or raw Bearer tokens into queue payloads** just to ease debugging when tasks fail. Return job errors by safe record ID after **checking the querying caller's ownership/tenant**:

```json
{
  "job_id": "job-178",
  "state": "failed",
  "code": "not_authorized",
  "support_ref": "case-9af2"
}
```

`support_ref` must never act as a "password" letting anyone holding that ID read internal logs. Never leak other actors/tenants via status polling, batch counts, or error messages.

## 33. Non-disclosure differs from skipping verification

Anti-pattern:

```java
// SAI: dùng lỗi AS làm lý do cho phép token chưa xác minh.
catch (Exception ex) {
    return principalWithScope("SCOPE_orders:read");
}
```

Three independent goals:

1. **Correctness:** Never grant `Authentication` for inactive/unknown, expired/wrong-audience tokens, or invalid sender proofs.
2. **Confidentiality:** Never leak credentials/PII/AS metadata/stacktraces in responses or telemetry.
3. **Availability:** Enforce bounded timeouts, retries, caches, bulkheads/circuit breakers so outages stay contained.

A service might scrub stack traces well **yet fail open**: still insecure. Or fail closed yet dump tokens into APM: also insecure.

## 34. Authenticated errors can still leak other tenants' data

```text
Token: sub=user-a; tenant_id=tenant-a; scope=orders:read
GET /tenants/tenant-b/orders/42
Bad error: "Order 42 belongs to bob@tenant-b.example"
```

This is cross-tenant information disclosure even though the request receives HTTP 403.

- Enforce audience/tenant before handlers.
- Query scoped by trusted tenant + owner/ACL rather than fetching globally and "checking then returning an error."
- For objects the caller must not know exist, consider **generic 404** per policy.
- Pagination/counts/filter suggestions must also never disclose another tenant's objects.
- Never return `owner_email`, required private roles, allowed tenant lists, fraud state, or full user profiles in errors.
- Keep response equivalence classes consistent rather than tweaking status codes alone.
- Domain audits may record internal reason codes, subject to retention/ACL/PII reviews.

**Sufficient scope does not guarantee object permission; 403 does not guarantee zero data leakage.**

## 35. mTLS/DPoP: proof failures must not expose key metadata

Sender-constrained opaque tokens using mTLS (RFC 8705) or DPoP (RFC 9449) may carry `cnf` metadata. When a proof fails:

- Never return bound certificate thumbprints, serial numbers, private key details, `cnf.jkt`, or replay `jti` databases.
- Never log raw DPoP proof JWTs or client certificate private keys.
- Never treat an introspection cache hit as a sender proof for a new request.
- For DPoP nonce challenges, follow the protocol profile strictly: **server-issued nonces can be required public protocol values**, so do not strip them out of misplaced fear of disclosure; protect against replay and never leak private keys.
- Reject wrong audience/tenant tokens even if the sender proof is valid.

Sender authentication, audience binding, scope authorization, and object ACLs are separate layers.

## 36. Errors for issuer, audience, scope, expiry, and revocation

| Internal reason | Suitable public response | What never to disclose |
|---|---|---|
| Expired `exp` | 401 `invalid_token` | Exact expiry, user/session state |
| AS `active:false` | 401 `invalid_token` | Revoked vs nonexistent vs disallowed |
| Issuer/trust mismatch | 401 generic unacceptable credential | Allowed issuers, AS routing |
| Wrong audience | 401 generic unacceptable credential | Intended recipient/tenant |
| Missing scope on verified principal | 403 `insufficient_scope` | Internal/admin role graph |
| Tenant mismatch | 401/403 per validation stage | Tenant registry/membership |
| Object ACL denied | 403/404 per anti-enumeration policy | Owner/existence/data |
| AS timeout/RS credential failure | Dependency unknown; custom 503 if configured | AS URL, Basic secret, stacktrace |
| Introspection cache expired | Revalidate/fail closed | Cache key/state/TTL internals |

**Never skip audience validation just to hide `aud`.** Nor should you parse an opaque token string as JWT claims when the AS times out.

## 37. STRIDE: error paths are also an attack surface

| Type | Scenario | Defense |
|---|---|---|
| Spoofing | Caller spoofs `X-User`/`X-Tenant` and gets an error revealing users | Verified identity + trusted routing |
| Tampering | Injecting quotes/newlines into `error_description` | Allowlisted fixed header values |
| Repudiation | Missing audit/request IDs | Restricted correlation + trusted IDs |
| Information disclosure | AS body/Basic/token inside 401 | Safe schema and logs |
| Denial of Service | Millions of invalid tokens triggering logs/stacktraces | Rate limits, bounded logging |
| Elevation of privilege | AS timeout fallback principal | Fail closed, typed outcomes |
| Timing oracle | Valid/invalid tokens differ in latency/sizes | Rate limits, response equivalence review |
| Cross-tenant disclosure | 403 reveals owner of Order B | Object ACL + generic errors |
| Header confusion | AS `WWW-Authenticate` forwarded to client | Sanitize at RS/edge |
| Config downgrade | Production debug profile enables raw body logging | Startup/config tests |

**Do not treat this threat model as exhaustive for an AS vendor**; evaluate against actual client types, realms, caching, gateways, identity providers, and data classifications.

## 38. Case study A — `error_description` leaks a raw token

**Hypothetical scenario:** The HTTP client throws:

```text
Introspection failed for token=opaque-a47f...
POST https://auth.internal.example/introspect
HTTP 401: invalid_client
```

A developer concatenates `ex.getMessage()` directly into `WWW-Authenticate`.

**Impact:** Raw Bearer token leaks via response headers and proxy logs; internal AS URL is exposed; `invalid_client` (RS credential) is mislabeled as `invalid_token` (user credential), triggering unnecessary refreshes/logouts.

**Remediation:**

1. Separate `AS_CLIENT_AUTH_FAILURE` from `VERIFIED_INACTIVE` in the adapter.
2. Never put exception messages into public headers or bodies.
3. Fail closed; optionally return a safe dependency status per custom mapping.
4. Write restricted audit logs: logical AS ID, request ID, category, duration.
5. Rotate exposed RS client credentials if they entered logs.
6. Test body/header/log capture using synthetic tokens.
7. Never redirect/copy tokens into AS diagnostic URLs or tickets.

## 39. Case study B — AS leaks revoked/nonexistent/user identity

Debug AS returns:

```json
{
  "active": false,
  "reason": "revoked_by_admin",
  "username": "alice@example.com",
  "tenant_id": "tenant-b",
  "revoked_at": "2026-12-01T08:30:00Z"
}
```

A compromised RS credential or a less-trusted RS queries tokens to find **which tokens existed**, users/tenants, and revocation reasons. **RFC 7662 recommends omitting extra metadata when `active:false`**, and requires authorization on the introspection endpoint.

**Fix:**

- AS returns `{"active":false}` for inactive/nonexistent/not-authorized tokens without reasons/PII.
- Introspection callers require authentication, permission to introspect the token, throttling, and auditing.
- Do not use the introspection endpoint as an admin diagnostic API.
- Support teams use dedicated RBAC/ABAC tools without needing raw tokens in URLs.
- Test minimal AS responses across expired/revoked/unknown/wrong-RS-context tokens.

## 40. Case study C — 403 leaks another customer's data

Token A queries Order B; API returns:

```json
{
  "code": "forbidden",
  "message": "Order belongs to tenant-b",
  "owner_email": "bob@customer-b.example",
  "required_role": "TENANT_B_FINANCE_ADMIN"
}
```

Even without returning the Order record, this is **cross-tenant disclosure**.

**Fix:**

1. Validate token tenant/audience before the controller.
2. Enforce tenant predicate + ACL in domain queries.
3. If the caller must not know the Order exists, return generic 404 per contract.
4. Exclude owner email and private tenant roles from errors.
5. Also inspect pagination/count/search/export error responses.
6. Test `T_A → B` yields zero business side effects and zero tenant-B info.
7. Store audit reasons under internal access control without logging full objects.

## 41. Case study D — AS outage mapped to 401 triggers a refresh storm

**Scenario:** AS is unreachable, RS fails closed with 401 via default authentication error handling. The SDK treats every 401 as expired and hammers the refresh/token endpoint.

```mermaid
flowchart LR
    AS["AS unavailable"] --> RS["RS cannot verify token"]
    RS --> E["Generic 401"]
    E --> SDK["Client assumes token expired"]
    SDK --> REF["Refresh attempts multiply"]
    REF --> LOAD["AS load and session churn"]
    LOAD --> AS
```

**Fix:** RS never grants an unknown principal; to signal dependency outage, use a **typed custom 503 mapping** tested through the filter chain (not assumed from Spring defaults). Clients never refresh endlessly on every 401; enforce bounded retries, circuit breakers, and sensible timeouts. Unexpired verified introspection caches may serve per risk policy without unbounded stale-while-error. Once the AS recovers, measure revocation enforcement lag and session behavior.

**Lesson:** Hiding secrets does not mean picking the wrong status; vague errors can trigger overload and increase token-bearing telemetry.

## 42. Testing architecture: four surfaces must be observed

A test with only:

```java
.andExpect(status().isUnauthorized())
```

is **insufficient** to prove no sensitive details leaked. A 401 status can accompany a body holding raw tokens, a `WWW-Authenticate` header holding stacktraces, or proxy logs storing request credentials.

### Four test surfaces

| Surface | Assertions needed |
|---|---|
| **HTTP status/body** | Accurate semantics, generic message, zero raw tokens/PII/metadata |
| **Response headers** | Standard Bearer challenge, no dynamic `error_description`, no unsafe `Location`/debug |
| **Application/proxy/APM telemetry** | Request/auth headers, POST forms, and exception messages stripped before export |
| **Authorization side effects** | Rejected requests run zero handlers/DB writes; AS failures create zero principals |

### Synthetic canaries

Use data with **zero production value** yet easy to search for:

```text
Raw Bearer token:
  canary-opaque-TOKEN_SHOULD_NOT_APPEAR_6df2

AS client credential:
  canary-as-client-secret-DO_NOT_LOG_4a91

User/tenant metadata:
  canary-alice@example.invalid
  tenant-sensitive-canary-d48a

Exception message:
  SOURCE_EXCEPTION_SHOULD_NEVER_LEAVE_SERVER_81ac

AS private endpoint:
  https://introspection-private.canary.invalid:9443
```

After every test, scan **response bodies, all response headers, sanitized log sinks, trace exporters, and proxy access log test outputs** to confirm canaries never appear. Never use real tokens "hidden behind the test environment," because CI logs/artifacts often have broad visibility.

### Do not confuse "do not log" with "zero auditing"

A random `request_id`, low-cardinality `error_class`, and logical service ID enable diagnosis without raw tokens. Monitor log volume under millions of invalid tokens to prevent memory/log DoS.

## 43. MockMvc with raw Bearer: verify responses do not echo tokens

To exercise the real authentication path through Spring Security filters, send a **raw Authorization header** rather than the `opaqueToken()` post-processor. Configure an introspector in tests to throw `BadOpaqueTokenException` containing a sensitive canary string, then assert the public response never echoes the exception.

Example **JUnit/Spring Test pseudocode**:

```java
// PSEUDOCODE: Spring Boot test setup, Mockito mock bean, MockMvc,
// imports AssertJ, Matchers and application SecurityFilterChain required.
// The mock introspector must be the one actually used in the chain.

@Test
void invalidTokenNeverLeaksSecretOrExceptionDetails() throws Exception {
    String token = "canary-opaque-TOKEN_SHOULD_NOT_APPEAR_6df2";
    String forbiddenDetail =
        "SOURCE_EXCEPTION_SHOULD_NEVER_LEAVE_SERVER_81ac";

    when(introspector.introspect(token))
        .thenThrow(new BadOpaqueTokenException(
            "Invalid token " + token + " " + forbiddenDetail));

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized())
        .andExpect(result -> {
            String body = result.getResponse().getContentAsString();
            String challenge =
                result.getResponse().getHeader("WWW-Authenticate");
            String combined = body + " " + challenge;

            assertThat(combined).doesNotContain(token);
            assertThat(combined).doesNotContain(forbiddenDetail);
            assertThat(combined).doesNotContain("client_secret");
            assertThat(combined).doesNotContain("SQLException");
        });

    verify(introspector).introspect(token);
    verify(orderService, never()).readOrder(anyString());
}
```

**Serious warning:** If an app uses the default `BearerTokenAuthenticationEntryPoint` while a wrapper creates `BearerTokenError` with `error_description` containing the token, the test **may FAIL**; that is the exact bug to catch. The generic `SafeJsonBearerEntryPoint` sample in section 21 does not echo exceptions. Never weaken tests to ignore challenges when a leak occurs.

### Missing Bearer test

```text
Given: protected Orders route
When: GET /api/orders/42 without Authorization
Then:
  401
  WWW-Authenticate uses safe Bearer challenge
  no token-specific error details
  introspector called 0 times
  domain handler called 0 times
```

If a route is public by policy, expectations differ; never evaluate auth using a missing-Bearer test on a public endpoint.

## 44. Test distinguishing `active:false`, AS HTTP 401, and timeouts

An AS test stub helps simulate **real outcomes**:

### Case A — AS returns verified inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected:

```text
RS:
  no principal
  public 401 invalid_token class
  no reason revoked/nonexistent/tenant-leak
  no order side effect
  internal outcome=VERIFIED_INACTIVE
```

### Case B — Wrong AS credentials

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
```

Expected:

```text
RS:
  no principal
  no echo AS 401 body or WWW-Authenticate to client
  internal=AS_CLIENT_AUTH_FAILURE
  public dependency-safe error according to app contract
  no claim user access token expired
```

### Case C — AS read/connection timeout

```text
RS -> AS: no authenticated introspection response received
Classification: AS_UNAVAILABLE
No principal
Potential 503 with custom mapping; default status is framework-dependent
Body/header: no introspection URL, token, TLS/SocketException details
```

### Case D — AS returns malformed active

```json
{"active":"true","sub":"canary-alice@example.invalid"}
```

Expected: Strict schema validation rejects the response, **no authenticated principal**, no metadata echoed; string `"true"` is never coerced into boolean.

**Do not use an AS stub returning `active:false` to test AS outages**: that is a successful OAuth response, not a network failure. Inject faults at the right layer.

## 45. Test proxies, APM, and headers with a canary scanner

Unit tests on Java loggers do not prove gateways/APMs avoid sending tokens. You need a test topology:

```mermaid
flowchart LR
    T["Synthetic test traffic with canaries"] --> G["Test gateway / ingress"]
    G --> RS["Spring Resource Server"]
    RS --> AS["Synthetic AS HTTP stub"]
    G --> CAP["Captured safe proxy log fixture"]
    RS --> LOG["Captured app log fixture"]
    RS --> TRACE["Captured tracing collector fixture"]
    CAP --> SCAN["Canary absence scan"]
    LOG --> SCAN
    TRACE --> SCAN
    RS --> HTTP["Captured public response"]
    HTTP --> SCAN
```

### Test procedure

1. Issue synthetic token `T` containing a unique non-production string.
2. Have the AS stub return `active:false`, malformed JSON, HTTP 401/5xx, or timeouts.
3. Send requests through the **same ingress/gateway and security chain** as production.
4. Save HTTP response bodies/headers, proxy/app logs, and APM/trace exports into a **protected test artifact**.
5. Scan for exact canaries matching tokens, AS client credentials, email/tenant, exception messages, and private AS URIs.
6. With non-secret `request_id`s, verify events correlate **in restricted observability**, not public log lookup.
7. Assert status/body/header semantics, not mere absence.
8. Confirm no unexpected `Location` redirects, `Set-Cookie` secrets, or `Server-Timing` AS details.
9. With async logs/collectors, the test harness must flush/await bounded completion; never declare "no leak" before exporters run.
10. Test log retention/access policies and verify raw HTTP capture is off at deployment.

**Do not treat "regex strip bearer" as sole proof.** Values can appear in Base64 Basic auth, URL encoding, JSON escaping, form encoding, stacktraces, or binary spans. Better defense-in-depth is **never collecting those fields in the first place**.

## 46. Matrix of 100 test scenarios for non-leaking errors

The cases below are **test objectives to implement at the appropriate layer**. Some test HTTP, others test the AS, gateway, telemetry, configuration, and security incidents. Never assume every Spring Boot version uses identical statuses; the invariants are **never exposing unauthorized info and never granting wrong access**.

| # | Scenario | Safe expectation |
|---:|---|---|
| 1 | No Authorization on protected API | 401 + safe Bearer challenge |
| 2 | Authorization carries random opaque token | 401 generic, does not echo token |
| 3 | Revoked Bearer token | Never disclose revocation reason |
| 4 | Expired Bearer token | Never disclose exact `exp` unnecessarily |
| 5 | Token absent from AS | Never disclose `exists:false` |
| 6 | Token from unknown issuer | Never expose issuer allowlist |
| 7 | Orders token sent to Billing | Never expose intended audience Orders |
| 8 | Tenant A token sent to tenant B | Never expose tenant B membership/owner |
| 9 | Malformed duplicate Bearer | Appropriate `invalid_request`, never echo raw inputs |
| 10 | Missing Bearer, URL has out-of-policy query token | Parser ignores query safely, no log |
| 11 | Overlong Bearer header | Reject/bound, never dump header |
| 12 | Bearer containing quote/newline payload | No header injection |
| 13 | Multiple Authorization headers | Reject ambiguous, never echo |
| 14 | No Bearer on public route | Normal public behavior, zero AS calls |
| 15 | Public route with invalid Bearer | Test filter behavior, never leak token |
| 16 | AS `200 {"active":false}` | RS 401 generic invalid token |
| 17 | AS `active:false` due to revocation | AS includes no metadata/why |
| 18 | AS `active:false` due to nonexistent token | Equivalent AS response |
| 19 | AS `active:false` because RS not allowed | Never disclose token existence |
| 20 | AS `active:"false"` string | Reject malformed, no principal |
| 21 | AS `active:"true"` string | Reject, never coerce |
| 22 | AS JSON missing `active` | Protocol error, fail closed |
| 23 | AS JSON has extra PII when inactive | AS contract test fails |
| 24 | AS HTTP 401 due to wrong RS secret | Never map to expired user token |
| 25 | AS HTTP 401 has WWW-Authenticate with AS realm | Never forward AS header |
| 26 | AS HTTP 403 caller denied | Dependency/policy error, no token leak |
| 27 | AS HTTP 429 rate limit | Fail closed, never expose quota details |
| 28 | AS HTTP 500/503 | Unknown, no principal |
| 29 | AS connect timeout | Never expose URL/IP/SocketException |
| 30 | AS read timeout | Never expose response body/secret |
| 31 | AS DNS failure | Never expose internal hostname |
| 32 | AS TLS handshake failure | Never expose cert details/RS credential |
| 33 | AS returns malformed JSON containing canary | Never echo raw response |
| 34 | AS response has invalid aud | Generic deny, no allowed-aud list |
| 35 | AS response has wrong issuer | Generic deny, no AS discovery |
| 36 | Active token with past `exp` | Deny, no exact expiry disclosure |
| 37 | Active token with future `nbf` | Deny, no internal timestamps |
| 38 | Active token lacking scope | 403 semantics, no private role graph |
| 39 | Scope challenge for documented public scope | Show allowed public scope only |
| 40 | Admin-only scope challenge | Never enumerate privileged scopes |
| 41 | Error description from `exception.getMessage()` | Security test catches leak |
| 42 | Error description holds raw token canary | Security test fails |
| 43 | Error description holds email/tenant | Security test fails |
| 44 | Error URI uses untrusted Host | Never emit attacker-controlled links |
| 45 | Error URI points to internal AS URL | Security test fails |
| 46 | Realm uses internal AS cluster name | Security test fails |
| 47 | Realm hardcoded safe public alias | Passes |
| 48 | Header holds CRLF-injected content | No response splitting |
| 49 | `Location` redirect contains token | Security test fails |
| 50 | `Set-Cookie` error contains Bearer | Security test fails |
| 51 | 403 domain ACL where body leaks object owner | Security test fails |
| 52 | 404 hidden resource where count leaks | Test fails |
| 53 | Tenant suspended error leaks fraud reason | Generic deny |
| 54 | User disabled error leaks email/phone | Generic deny |
| 55 | Wrong tenant token and wrong object ID | Never leak existence of B |
| 56 | Admin endpoint error lists available roles | Security test fails |
| 57 | 401 body serializes full principal | Security test fails |
| 58 | 403 body serializes `SecurityContext` | Security test fails |
| 59 | 500 body contains stacktrace | Security test fails |
| 60 | 500 body contains SQL statement | Security test fails |
| 61 | Spring Boot debug profile in production | Config/startup test blocks it |
| 62 | Custom `@RestControllerAdvice` echoes exception | Test detects leak |
| 63 | Security filter exception outside controller advice | Handlers integration test |
| 64 | Custom Bearer entry point omits challenge | RFC contract regression |
| 65 | Generic Bearer entry point omits `error` on invalid | Review RFC SHOULD/privacy policy |
| 66 | AccessDeniedHandler tags ACL deny as insufficient_scope | Semantics test fails |
| 67 | Missing scope yet app returns 401 logout | Status contract regression |
| 68 | AS outage 401 triggers refresh storm | SDK bounded retry test |
| 69 | AS outage custom 503 mapping | No principal, safe response |
| 70 | AS outage fake fallback principal | Critical security test fails |
| 71 | Unexpired positive cache hit | Resource policy/ACL still enforced |
| 72 | Positive cache entry past `exp` | Deny, no stale allow |
| 73 | Unknown AS error cached as active=true | Critical test fails |
| 74 | Negative caching creates existence oracle | Rate/timing security review |
| 75 | Invalid token spam causes log storm | Bounded logging/rate limit |
| 76 | Retry headers expose private AS hostname | Security test fails |
| 77 | HTTP edge access log records Authorization | Log canary scan fails |
| 78 | Gateway logs full `access_token=` query | Log canary scan fails |
| 79 | Proxy logs `Proxy-Authorization` | Leak scan fails |
| 80 | AS access log records POST introspection body | Leak scan fails |
| 81 | App log `log.error("...", ex)` contains token | Diagnostic redaction fails |
| 82 | APM captures request/response body | Collector leak scan fails |
| 83 | APM span includes `http.request.header.authorization` | Leak scan fails |
| 84 | APM exception.message includes AS client secret | Leak scan fails |
| 85 | Metric label holds raw token | Security/cardinality test fails |
| 86 | Metric label holds full email/subject | Privacy test fails |
| 87 | MDC/baggage holds access token | Test fails |
| 88 | Client-supplied request_id overly long/has newline | Validate/regenerate safe ID |
| 89 | request_id permits public log lookup | Access-control test fails |
| 90 | Support ticket holds raw Bearer | Secure incident process detects |
| 91 | CI artifact holds synthetic secret canary | Scanner catches unauthorized artifact |
| 92 | mTLS-bound token wrong sender cert | Deny, never leak expected thumbprint |
| 93 | DPoP-bound token invalid proof | Deny, never leak key metadata |
| 94 | Protocol-compliant DPoP nonce challenge | Does not break legitimate client flows |
| 95 | Streaming/job error contains principal object | Redaction test fails |
| 96 | Cross-tenant job status exposes other tenant | ACL deny |
| 97 | CDN caches 401 with private response | No-store/edge policy test |
| 98 | Multiple `SecurityFilterChain`, one unsafe handler | Route-by-route regression |
| 99 | AS HTTP client secret rotated, logs hold old secret | Incident/rotation and leak scan |
| 100 | Production enables allow-all introspector during outage | Startup/security test blocks |

### General acceptance criteria

```text
For every rejected request:
  protected resource handler MUST NOT run unless authorized
  response status/challenge MUST meet documented semantics
  public headers/body MUST NOT contain token, RS secret, PII, AS data
  logs/traces/metrics/proxy MUST NOT contain protected canaries
  invalid vs unknown MUST be differentiated internally
  unknown MUST NOT produce authenticated principal
  request IDs MUST NOT grant access to restricted logs
```

**Do not use "zero 401 errors" as your only quality metric.** A safe 401 is better than a wrongly authorized 200; a non-leaking 503 is better than a 401 carrying raw tokens; and a 403 must never leak another tenant's objects.

## 47. Runbook when leakage is detected from error responses or telemetry

### Step A — Identify which surface has the disclosure

```text
Unexpected secret or PII found?
  |
  +-- Public HTTP body?
  +-- WWW-Authenticate / Location / Set-Cookie / X-Debug header?
  +-- Gateway / CDN / WAF access log?
  +-- Spring app log or exception stacktrace?
  +-- APM/trace/span attributes?
  +-- AS introspection response or access log?
  +-- Support ticket / CI artifact / crash dump?
```

**Never copy leaked raw values into general investigation tools.** Use safe references, policy-compliant hash/HMAC correlation, and restricted evidence channels.

### Step B — Assess scope

1. Are raw **Bearer access tokens** or **refresh tokens** present? Are tokens past `exp`, revoked, or sender-constrained?
2. Are **RS introspection client secrets** or certificates/private keys present?
3. Are user/tenant PII, roles, scopes, internal hosts, SQL schemas, or exception stack traces exposed?
4. Who received the error? One authenticated client or the open Internet?
5. How long have proxies/collectors/backups/support tools retained copies?
6. Did log sampling/retention replicate copies across systems/regions?
7. Can attackers distinguish active/revoked tokens or enumerate tenants/objects via responses?
8. Is notification, data breach assessment, or incident severity escalation required under policy/law?

**Do not promise** every copy is gone merely because the code was patched. Logs and archives have independent lifecycles and ACLs.

### Step C — Stop the leak while keeping authentication secure

- Fix the public error mapper: return only static allowlisted codes, never exception messages.
- If AS inactive responses leak metadata, replace them with minimal `{"active":false}` per RFC 7662.
- Turn off raw HTTP capture, body/header logs, and related debug endpoints; audit that deactivation succeeded.
- Review gateway/CDN handling of `WWW-Authenticate`/`Location` errors.
- Revoke/rotate exposed secrets/tokens per incident policy without breaking the system via uncoordinated rotation.
- **Stay fail closed** during remediation: never enable `permitAll()` or fake introspectors.
- Temporarily block a leaking endpoint with a deny-safe rule if needed; never serve fallback data.
- Update retention and access controls in log stores and trace vendors.
- Add regression tests with synthetic canaries targeting the code/path that leaked.

### Step D — Investigate root cause

- Which framework entry point was actually used by the chain?
- Did the error happen before or after Spring `ExceptionTranslationFilter`?
- Did `@ControllerAdvice`, custom filters, or a gateway reflect `getMessage()`?
- Is the AS HTTP client automatically logging request/response bodies?
- Is a tracer/exporter recording `url.full`, `exception.message`, or auth headers?
- Why was an **AS caller authentication failure** classified as `invalid_token`?
- Was tenant/object data queried before ACLs ran?
- What code copied `scope`/`aud`/`sub` into challenges or error bodies?
- Did CI/staging debug config differ from production?
- What changed after an SDK/APM/gateway upgrade that altered default logging?

### Step E — Verify the fix

Re-run the cases in `## 46`, especially exact canary scans across proxies/APMs and the AS stub. After deployment, watch public error distributions, client retries, AS load, cache revocation SLOs, `authn/authz` denial counts, and absence of credential leaks. **Never check only 401/403 status codes and close the incident.**

## 48. Production checklist for non-leaking error semantics

### Public OAuth HTTP contract

- [ ] Protected routes missing Bearer return an RFC 6750-compliant Bearer challenge.
- [ ] Verified invalid access tokens return 401 `invalid_token` or a security-reviewed generic contract.
- [ ] Malformed credential requests are classified as `invalid_request` when appropriate.
- [ ] Verified principals lacking scope return 403 `insufficient_scope` when appropriate without confusing ACL denials.
- [ ] Object ACL denials return 403/404 consistently per anti-enumeration policy.
- [ ] AS outages/unknowns are never labeled "token expired," with a distinct error class when architecture supports it.
- [ ] `WWW-Authenticate` omits raw tokens/secrets/PII/AS URLs/exception text.
- [ ] `realm` is a safe public constant or approved alias, never an internal hostname.
- [ ] `error_description` uses static allowlisted text only if truly needed.
- [ ] `error_uri` is an approved public URI, never from an untrusted Host/redirect.
- [ ] Optional `scope` exposes only permitted documented public permissions.
- [ ] JSON/Problem Details bodies contain only safe code/title/message/request IDs.
- [ ] Error responses set proper cache policies and edge routing; private auth errors are not shared-cached.
- [ ] Full introspection responses or token metadata are never returned in 401/403.
- [ ] Header values never concatenate request/exception text, preventing CRLF injection.
- [ ] No `X-Debug-*`, `Server-Timing`, or `Location` headers expose private AS/tenant details.

### Authorization Server introspection

- [ ] Endpoint allows only authorized Resource Server callers over trusted TLS transport.
- [ ] AS client credentials never appear in public responses/logs.
- [ ] Introspection uses POST with the token in a protected/unlogged form body.
- [ ] `active` is parsed strictly as a boolean per RFC 7662.
- [ ] Inactive/nonexistent/not-authorized tokens yield a minimal `{"active":false}` response.
- [ ] AS omits revocation reasons, `sub`, tenant, email, or `exp` for inactive tokens.
- [ ] AS HTTP 401 on RS credentials is separated semantically from invalid access tokens.
- [ ] AS 429/5xx/timeouts/schema errors are never turned into fake `active:true` or `active:false`.
- [ ] RS uses AS trust anchors/allowlisted config only; never introspects to arbitrary URLs.
- [ ] AS introspection token scanning is rate-limited/audited without storing raw tokens.

### Spring Security Resource Server

- [ ] You know which `SecurityFilterChain` matches protected endpoints; no unexpected catch-all `permitAll()`.
- [ ] `OpaqueTokenIntrospector` actually runs with proper HTTPS/RS credentials and timeouts.
- [ ] Opaque tokens are never decoded as JWT claims to craft error hints.
- [ ] `AuthenticationEntryPoint`/`AccessDeniedHandler` are wired properly without echoing exceptions.
- [ ] Avoid `@ControllerAdvice` exposing `ex.getMessage()` across all exceptions.
- [ ] Do not assume `@ExceptionHandler` catches every authentication filter error.
- [ ] Custom failure mappings use typed outcomes and stay fail-closed.
- [ ] AS dependency failures never generate fake principals/`SCOPE_...`.
- [ ] Audience/issuer/exp/sender bindings stay enforced even while public errors hide details.
- [ ] Tenant and object-level ACLs still execute; 403 never leaks existence/owner/role.
- [ ] Whole `OAuth2AuthenticatedPrincipal`/`SecurityContext` objects are never serialized out.
- [ ] Spring Boot error message/stacktrace settings are verified per version/deployment.

### Logs/traces/privacy

- [ ] Proxies/CDNs/WAFs never log `Authorization`, `Proxy-Authorization`, `Cookie`, or full queries carrying credentials.
- [ ] RS logs never print `token=...` introspection bodies or RS Basic auth.
- [ ] AS logs never print introspected tokens or PII responses.
- [ ] APM/trace collectors drop request/response auth headers/bodies and unsafe `exception.message`.
- [ ] Metric labels have bounded cardinality, no raw tokens/emails/full user IDs.
- [ ] `traceparent`/baggage/MDC never hold credentials/PII.
- [ ] Correlation IDs are server-validated/generated and cannot perform public audit lookups by ID.
- [ ] Restricted diagnostics enforce ACLs, encrypted storage, time-bounded retention, and access audits.
- [ ] Debug/TRACE HTTP capture defaults to off in production.
- [ ] Synthetic canary tests pass through gateways and collector exporters.
- [ ] Support tickets/CI artifacts hold no production secrets.
- [ ] Revocation/rotation workflows exist upon exposure, not response redaction alone.

### Abuse resistance/operational tests

- [ ] Token brute-force/negative-cache timing is threat-modeled.
- [ ] Invalid-token floods cannot cause log DoS or introspection amplification.
- [ ] Connect/read/total timeouts and bounded retry/circuit breakers are tested.
- [ ] Caching uses verified unexpired entries within `exp`/TTL only, no infinite stale-while-error.
- [ ] Multi-AS/multi-tenant errors never expose trust routing or allowed audiences.
- [ ] SDKs separate auth errors, authz errors, and AS outages without infinite refreshes.
- [ ] Every negative case checks status, body, **all headers**, logs, traces, metrics, and handler side effects.
- [ ] Listeners/proxies are re-tested when upgrading Spring Security, HTTP clients, ingress, or APM agents.
- [ ] Security review signs off on any details allowed in `scope`/`realm`/`error_uri`.
- [ ] Incident runbooks and deny-safe rollbacks are rehearsed with synthetic credentials.

## 49. 28 self-check questions

**1. Why doesn't returning HTTP 401 automatically mean an error response is safe?**

Because bodies/headers can still hold raw tokens, PII, AS URLs, stack traces, or logic exposing whether tokens are real.

**2. Can a raw opaque token be put into `error_description` for user debugging?**

No. Bearer tokens are replayable credentials; headers are also public output and frequently captured by logs.

**3. Which header does RFC 6750 require when a protected resource receives no suitable credentials?**

`WWW-Authenticate` carrying a Bearer challenge per RFC rules.

**4. Should a missing Bearer token disclose `invalid_token` and why the user is not logged in?**

No. RFC 6750 recommends omitting error codes and details when authentication info is missing.

**5. What error type does `invalid_request` usually correspond to?**

Malformed/ambiguous credential requests under Bearer transport rules, typically HTTP 400, not "token revoked."

**6. What cases correspond to `invalid_token`?**

Expired/revoked/malformed/unacceptable tokens per Bearer semantics; usually 401 without explaining the exact cause.

**7. What does `insufficient_scope` mean?**

An authenticated token lacking required permissions; usually 403. Never use it for every object ACL denial.

**8. Should missing `scope` always be disclosed in `WWW-Authenticate`?**

No; it is optional and should disclose only public documented scopes if policy permits.

**9. Why shouldn't `exception.getMessage()` be used as an error description?**

Exceptions can contain tokens, secrets, AS bodies/hosts, SQL, and attacker-controlled inputs; string escaping does not fix data disclosure.

**10. Should `realm` be an internal AS hostname?**

No if internals do not need disclosure; use a fixed server-controlled public realm alias.

**11. What HTTP status/body does RFC 7662 use for an inactive token on a valid introspection request?**

HTTP 200 with JSON `{"active":false}`; never describe revoked/nonexistent/not-authorized reasons.

**12. If the AS returns `active:false`, does that guarantee the token was revoked?**

No. The token might not exist, may have expired, or the RS may not be permitted to see it.

**13. If the AS returns HTTP 401 due to a wrong RS client secret, does that mean the user's access token expired?**

No. That is an RS→AS authentication error; the RS has not verified token status.

**14. When the AS times out, is the best public error always Spring's default 503?**

There is no default guarantee. You can customize 503 to distinguish outages, but typed classification and filter integration tests are required; always fail closed.

**15. Why not map every exception to `active:false` just to hide details?**

Because it breaks OAuth semantics: timeouts/AS credential failures yield unknown status, not verified inactive. It can also cause clients to log out/refresh wrongly.

**16. Does Spring `@RestControllerAdvice` catch every Bearer authentication error?**

No. Authentication can happen inside the Security filter chain before reaching any controller.

**17. How do `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler` differ?**

The entry point handles authentication challenges/401, while the access denied handler handles access-denied/403 per the Bearer contract; verify configured chain behavior.

**18. Can you return a static 401 JSON without exception details?**

Yes, while preserving Bearer challenge/semantics per policy; for invalid tokens, RFC recommends supplying standard `error` where appropriate.

**19. Is Problem Details `detail` automatically safer than `message`?**

Not automatically. If `detail` copies exceptions/URLs, it still leaks. Use fixed allowlisted content.

**20. Why are logs/traces leakage surfaces even when API responses are masked?**

They can capture raw Authorization headers, HTTP form tokens, RS Basic secrets, AS responses/PII, and exception messages, and typically have broader viewers than auth stores.

**21. Does sampling 1% of HTTP bodies count as "not storing credentials"?**

No. Sampling only lowers frequency, not redaction; raw tokens still appear in captured traces.

**22. What two risks come from using raw tokens in metric labels?**

Credential leakage/correlation and high-cardinality resource exhaustion.

**23. Should a Request ID act as a key granting access to logs?**

No. It is purely a correlation reference; log access requires independent authorization.

**24. Why consider 404 for objects the caller is not allowed to know exist?**

To reduce object/tenant existence enumeration, provided it is applied consistently alongside domain ACLs without leaking via counts/search/timing.

**25. If a token is active yet has the wrong audience, may the error say "intended for Billing"?**

No for callers unauthorized to know that. Use generic unacceptable-token semantics and log `WRONG_RESOURCE` internally if needed.

**26. On an invalid mTLS/DPoP proof, should the response return the expected certificate thumbprint for comparison?**

No; that leaks binding metadata. For the DPoP nonce protocol, still follow valid client challenge semantics.

**27. Does a MockMvc `opaqueToken()` test prove introspection error redaction?**

No. It injects a mock Authentication and bypasses HTTP introspection. You need raw Bearer + AS stub/failure injection plus log/header checks.

**28. What are three mandatory requirements when the AS cannot verify a token?**

Create no authenticated principal, leak no secrets in errors/telemetry, and handle dependency outages via bounded timeouts/retries/circuit breakers per policy.

## Takeaway

**An error response is data published outside the trust boundary.** For OAuth 2.0 opaque tokens, security is not just returning 401/403—it is **accurate error semantics + information minimization**. RFC 6750 defines Bearer challenges and codes `invalid_request`, `invalid_token`, and `insufficient_scope`; supply only `realm`/`scope`/`error_description` attributes genuinely required by your public contract. **Never echo exception messages, raw tokens, AS client secrets, introspection metadata, PII, tenant/issuer/audience internals, or stack traces.**

**RFC 7662 AS introspection is designed to curb token-state oracles:** for valid requests with inactive/nonexistent/not-authorized tokens, return `{"active":false}` without explaining why. AS 401 from wrong RS caller credentials, AS timeouts, or malformed responses are **unverifiable states**, not proof an access token was revoked/expired. The Resource Server must **fail closed**, classify internally, and return only suitable generic public classes; 503 requires custom wiring and testing, never assumed defaults.

**Safe public errors are not enough if logs/APM/proxies leak credentials.** Build structured audits using low-cardinality categories, request IDs, and controls for logs/traces/CI/support; test with synthetic canaries across **bodies, headers, telemetry, and business side effects**. A proper implementation must pass both authorization correctness and confidentiality tests without failing open during AS outages.

### References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), sections 2, 3, and 3.1: `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`, protecting Bearer tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), sections 2.2–2.3 and 4: non-disclosing `active:false`, AS caller authorization, caching, and privacy.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): resource audience restriction, token security, and updated threat model.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error representation, avoiding automatic exposure of detail/instance.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation does not imply public reason disclosure.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/nonce/replay protections.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and principal/authorities.
- [Spring Security — BearerTokenAuthenticationEntryPoint API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): Bearer challenge entry point.
- [Spring Security — BearerTokenAccessDeniedHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): handling insufficient scope/access denied.
- [Spring Security — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain/security exception boundaries.
- [Spring Security — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` and test helpers.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): HTTP/exception attributes and safe instrumentation policy.

**Implementation note:** Spring Boot/Security examples must be verified against your project's BOM, servlet filter order, custom error contract, AS profile, request/response factories, TLS, log/APM SDKs, and integration fixtures. Pseudocode must not be treated as runnable production code, and static public error templates never replace issuer/audience/scope/expiry/revocation validation. This is a **STEP 4** knowledge article, not a **STEP 6 specialist Content QA** output.
