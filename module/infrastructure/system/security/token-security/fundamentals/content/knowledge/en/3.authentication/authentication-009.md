# Authentication Failures and Returned Information

## Lesson Objectives

In systems using **security tokens**, an *authentication failure* is not merely a "wrong password." A request might lack a token, present an expired token, a revoked token, a token intended for a different API, an invalid signature, or mistakenly send an **ID token** instead of an **access token**. An API may also authenticate properly yet still reject the request because the user **lacks permission** to operate on the data. Every failure type must be handled accurately, consistently, and with minimal information disclosure.

After this lesson, you can:

- Distinguish **authentication failure** from **authorization failure**, malformed requests, and server outages.
- Choose the appropriate HTTP status: `400`, `401`, `403`, `404`, `429`, and `5xx`.
- Understand the meaning of the `WWW-Authenticate` header and OAuth 2.0 Bearer errors.
- Design messages aimed at **clients**, **end users**, and **operational logs** while protecting sensitive data.
- Deliberately handle failures in login, JWT/opaque access tokens, refresh tokens, OAuth 2.0, and OIDC.
- Test error scenarios to uncover risks of leaking accounts, tokens, permissions, or internal details.

This lesson belongs to the **Authentication** chapter in module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. Its overarching scope covers token lifecycles, trust models, claims, scopes, audiences, storage, revocation, and theft/replay defenses.

## 1. Where Do Authentication Failures Occur?

Consider a system comprising an order management app, an authorization server, and an Orders API:

1. The user enters login credentials in the application.
2. The authorization server authenticates the user or client, evaluates policy, and issues tokens if valid.
3. The application sends an **access token** to the Orders API.
4. The Orders API validates the token, checking `issuer`, `audience`, expiration, token type, permissions, and permissions on the specific order.
5. The API returns data or error details.

Different failure categories occur along that path:

| Failure location | Examples | Nature | Component typically deciding |
| --- | --- | --- | --- |
| Login | Wrong password, invalid MFA code | Cannot prove identity | Identity provider / login service |
| Client authentication | Wrong client secret, insufficient client proof | Client cannot authenticate | Authorization server |
| Token endpoint | Already-used authorization code, invalid refresh token | Ineligible to exchange/issue tokens | Authorization server |
| API resource server | Missing or invalid access token; expired, wrong audience | No valid API authentication credential | API / authentication middleware |
| API authorization | Token valid yet lacks `orders:write` | Authenticated but not permitted to act | API / authorization policy |
| Data-level checks | Employee cannot view another tenant's order | Lacks permission on specific object | API / business logic |
| Infrastructure | Cannot reach introspection server | Cannot determine token state due to outage | API / dependent service |

**Principle:** an authentication failure does not mean everything should return the exact same HTTP status. Which layer failed, which protocol is in use, and what the client is allowed to learn determine the response.

## 2. Distinguishing Authentication and Authorization Failures

**Authentication** answers: *"Who is making the request, or does this request present valid proof?"* In a Bearer API, an access token must be verified under the trust policy.

**Authorization** answers: *"Is the authenticated subject/client permitted to perform this action on this resource?"*

Example client call:

```http
PATCH /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{"status":"SHIPPED"}
```

Three outcomes:

- Missing token, expired token, or wrong-audience token → **no valid API authentication proof** → typically `401 Unauthorized`.
- Valid token carrying only `orders:read` → **lacks write permission** → typically `403 Forbidden`.
- Token has `orders:write` yet the subject cannot modify order `42` → **denied by data policy** → typically `403`; sometimes `404` is used to avoid disclosing the resource's existence.

Note that the standard name `401 Unauthorized` can be misleading: in HTTP, this status expresses that a request **lacks valid authentication credentials** for the target resource, even though its name contains "Unauthorized." `403 Forbidden` expresses that the server understood the request yet refuses to authorize it. A `403` does not necessarily always prove an identity was authenticated; applications must still assess context, yet separating "invalid token" from "insufficient permissions" is an important design practice.

## 3. Choosing the Right HTTP Status for Each Error Type

| HTTP status | Typical scenario | Information typically returned |
| --- | --- | --- |
| `400 Bad Request` | Invalid request syntax/parameters, Bearer token sent via multiple mechanisms simultaneously, malformed OAuth request | Stable error code and brief description; never echo sensitive data |
| `401 Unauthorized` | Missing access token, expired token, invalid signature, revoked token, or token not meant for the API | Usually includes `WWW-Authenticate` per HTTP authentication scheme |
| `403 Forbidden` | Valid authentication yet lacks scope, role, or resource access permission | Insufficient-permission message; may include `insufficient_scope` |
| `404 Not Found` | Resource does not exist or intentionally hiding existence of forbidden resource | Generic message, avoiding confirmation of existence |
| `429 Too Many Requests` | Exceeded rate limits on login, token refresh, or API calls | Limit/temporary retry info; `Retry-After` when appropriate |
| `500 Internal Server Error` | Internal application or configuration error | Generic message, incident correlation ID |
| `502` / `503` / `504` | Gateway/upstream error or authentication dependency temporarily unavailable | Temporary service error, retry hint when safe |

**Do not equate an invalid token with an unavailable infrastructure dependency.** For example, an unreachable introspection endpoint is insufficient evidence to conclude a token expired or was revoked. The API must deny access when verification is impossible (*fail closed*) while returning a status aligned with dependency outages per policy; avoid falsely returning `401 invalid_token` when the true cause is `503`.

**Do not default to `400` for every error:** a failed refresh token exchange at the OAuth token endpoint may use `400 invalid_grant`, whereas an expired access token when calling an API normally uses `401 invalid_token`. Both are colloquially "expired tokens," yet they occur at **two distinct protocols/receiving layers**.

## 4. Bearer Token Responses per RFC 6750

In HTTP, a protected resource using Bearer access tokens commonly responds with a **challenge** in the `WWW-Authenticate` header. The header describes the authentication scheme accepted by the resource server and can inform the client of protocol errors.

### 4.1. Missing token

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
```

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"error":"authentication_required","message":"Authentication is required to access this resource."}
```

Per RFC 6750 Bearer guidance, when the client **has not sent authentication credentials**, the server should avoid including `error` or detailed error descriptions in the challenge; state only the scheme/realm when needed. The JSON body above is an application error code, distinct from the Bearer error name on the header.

### 4.2. Invalid, expired, or revoked token

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <expired_token>
```

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token","message":"Authentication credentials are invalid or have expired."}
```

In RFC 6750, `invalid_token` covers expired, revoked, malformed, or otherwise invalid tokens. This **does not require** the API to disclose specifics like "bad signature," "user not found," or "audience mismatch" to untrusted clients. Clients can handle the `invalid_token` class as a signal to obtain a new token if their workflow permits.

### 4.3. Valid token, insufficient permissions

```http
PATCH /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <valid_read_only_token>
```

Example response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Type: application/json

{"error":"insufficient_scope","message":"Insufficient permissions to perform this operation."}
```

Including `scope` in the challenge can tell the client which permission scope is required. **Include scope info only when such disclosure aligns with policy**; never use permission responses to leak internal roles, tenant data, or sensitive business rules.

### 4.4. Malformed Bearer token presentation

The client sends a token via multiple disallowed mechanisms simultaneously, duplicates auth parameters, or uses invalid Bearer syntax. RFC 6750 defines the `invalid_request` error, typically using `400 Bad Request` for this error class.

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_request","message":"Invalid authentication request."}
```

This is an example, not a mandate that every application return the exact same JSON body. Proxies, frameworks, and API gateways must adhere to a consistent error contract.

### Quick-reference table of Bearer errors

| Bearer `error` | Meaning | Typical status |
| --- | --- | --- |
| No `error` in challenge | No authentication credentials sent or details should not be disclosed | `401` |
| `invalid_request` | Invalid authentication request structure/presentation | `400` |
| `invalid_token` | Access token invalid, no longer active, or unacceptable | `401` |
| `insufficient_scope` | Access token lacks required permission scope | `403` |

Error names in `WWW-Authenticate` are **standard Bearer errors**. Never invent internal codes like `signature_key_missing` or `database_connection_lost` in the `error` parameter and treat them as standard OAuth error codes.

## 5. Who Receives What Information and at What Level?

A well-designed system separates **three information audiences**:

| Audience | Needs to know | Should not receive |
| --- | --- | --- |
| End user | Next actionable step: log in again, re-enter MFA code, contact support, try again later | Signature, algorithm, key ID, claim details, whether an account exists |
| Client/application | HTTP status; stable error code; protocol-compliant `WWW-Authenticate`/`scope`; `requestId`; valid recovery path | Stack traces, raw tokens, secrets, another party's private lock/revocation status |
| Authorized operator | Internal error category, failing component, timestamp, request correlation, rate-limit/issuer/introspection state | Full tokens, passwords, refresh tokens, OTPs, client secrets, or private data unnecessary for operations |

For example, from the same failed JWT verification:

- **Client receives:** `401`, `error="invalid_token"`, `requestId`.
- **User sees:** "Your access session has expired. Please sign in again." if the application is certain that is the right recovery path.
- **Internal log:** `token_validation_failed` event, `reason=audience_mismatch`, target API, timestamp, access-controlled correlation ID.

There is no need to publish `reason=audience_mismatch` over the network response. Yet observability must retain enough facts to investigate misconfigurations or exploitation attempts.

### 5.1. Why are overly detailed messages dangerous?

Compare two login responses:

```text
Avoid:
  "No account found for email alice@example.com."
  "This account exists, but the password is incorrect."

Prefer:
  "Incorrect email or password."
```

The first two responses enable attackers to perform **user enumeration**. The risk lies not only in message text: HTTP status, response timing, cookies, body length, and redirect paths can also expose differences.

Likewise, an API returning "token revoked at 15:03 because admin locked user-123" can leak operational data or account info; a generic `invalid_token` is normally enough for clients.

### 5.2. Do not mix machine-readable errors with display text

Error codes should be stable and programmatically handleable, such as `authentication_required`, `invalid_token`, and `insufficient_scope`. Human-readable text in Vietnamese/English may change by language, device, and context.

Never write client logic that depends on natural-language strings like `"Token expired at ..."`. Use committed API error codes or statuses.

## 6. Failures in Password and MFA Login

### 6.1. Wrong username or password

For a JSON-based login endpoint (not a standard OAuth token endpoint), a design may define an application error code `invalid_credentials`. The example below uses `400` per that endpoint's custom contract:

```http
POST /login HTTP/1.1
Host: account.example.com
Content-Type: application/json

{"identifier":"user@example.com","password":"<password>"}
```

```http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_credentials","message":"Incorrect login credentials."}
```

This is a **custom login API**, not applicable verbatim to an OAuth 2.0 `/token` endpoint. An API contract might also choose `401`, yet per RFC 9110, when generating a `401` response the server **must include at least one `WWW-Authenticate` challenge** suitable for the resource. Never arbitrarily attach `Bearer` or `Basic` to a JSON login form if the endpoint does not support that auth scheme. In browsers, error rendering may differ from an API JSON body.

Note: "account does not exist" and "wrong password" cases should produce **appropriately consistent** external responses while applying timing controls and brute-force rate limiting. Do not withhold helpful messages in already identity-verified flows out of fear of enumeration.

### 6.2. Incomplete MFA or wrong verification code

The system may need to signal "Additional verification step required" instead of "Wrong password." However, emit MFA step details only based on **validly established login state**, never using that message to reveal that a given email exists.

Example body of a custom app flow after passing the first authentication step:

```json
{
  "status": "additional_verification_required",
  "challenge": "totp",
  "challengeId": "opaque-one-time-reference"
}
```

`challengeId` must be unpredictable, time-limited, bound to the exact flow, and carry no login privilege of its own. OTP/MFA code failures need attempt limits, replay prevention, controlled timing/skew tolerance, and must never log codes.

### 6.3. Password recovery and account checks

For "forgot password" requests, returning the **same** response regardless of whether the email exists is usually appropriate:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"message":"If a matching account exists, we will send recovery instructions."}
```

This response does not guarantee an email was actually sent or that an account definitely exists. Internally, continue enforcing send-rate limits, form abuse controls, recovery token lifecycles, and security event logging.

### 6.4. Account lockout and rate limiting

After multiple failures, you may need `429 Too Many Requests`, limits by IP/device/account, additional verification, or other defenses. Choose brute-force mitigations that do not create an easy way to trigger **mass account lockouts** for legitimate users. External messages should avoid revealing exact anti-fraud thresholds if that gives attackers an advantage.

## 7. Access Token Verification Failures: JWT and Opaque Tokens

### 7.1. Checklist of conditions to verify

When an API receives an access token, the final outcome depends on **all** checks required by the committed profile:

1. Does the request carry the token in a supported location and scheme?
2. Is the token the right **type** for the API (access token, not ID/refresh token)?
3. If JWT: are structure, signature, allowlisted algorithm, and trusted key valid?
4. If opaque: does introspection/lookup report the token as active with trustworthy metadata?
5. Does `iss` belong to an allowed issuer?
6. Does `aud` contain the API's exact audience?
7. Are `exp`, `nbf`, and time constraints valid?
8. Is the token unrevoked and unrestricted by policy?
9. Do `scope`, roles/permissions, and object-level permissions satisfy requirements?

Required claims depend on token type and profile. For JWT access tokens per RFC 9068, the resource server must validate the corresponding profile, especially issuer and audience. Never write ad-hoc validators that merely check whether the payload happens to have a few familiar JSON keys.

### 7.2. Mapping internal causes to public responses

| Internal cause | Typically appropriate API response | What to avoid disclosing |
| --- | --- | --- |
| Missing Bearer token | `401`, Bearer challenge without `error` | Do not reveal server configuration |
| Invalid JWT signature / disallowed algorithm | `401 invalid_token` | Do not mention `kid`, attempted algorithms, or keys |
| Untrusted `iss` | `401 invalid_token` | Do not publish internal issuer lists |
| `aud` differs from current API | `401 invalid_token` | Never let clients override audience via request |
| `exp` passed or `nbf` not yet reached | `401 invalid_token` | No need to return full claims and detailed timestamps |
| Revoked token | `401 invalid_token` | Do not leak revocation reason or user info |
| ID token / refresh token sent to API | `401 invalid_token` or generic token-type error per profile | Never accept a token merely because it is a signed JWT |
| Valid token, missing `orders:write` | `403 insufficient_scope` if right type lacking scope | Do not return sensitive permission lists |
| Valid token, wrong tenant / no permission on order | `403` or `404` per policy | Do not confirm existence of another tenant's data |
| Introspection service unreachable | Deny access; appropriate `503`/service error | Never treat network failure as proof that the token itself was invalid |

In particular, **a JWT with a valid signature does not by itself prove the API must accept it**. Signature is only one piece of the trust model. Checking `aud`, `iss`, right token type, expiration, and authorization policy are independent checks.

### 7.3. Handling time skew

Servers may apply a **small, bounded clock skew/leeway** when validating `exp` or `nbf` to tolerate normal clock drift. Never use a large leeway to arbitrarily extend token lifetimes, and never tell clients the "secret" tolerance accepted by the validator as a way to bypass checks.

## 8. Failures During Token Issuance and Refresh in OAuth 2.0

Errors at the **authorization server** follow different semantics than Bearer errors returned by a resource server.

### 8.1. Token endpoint

In OAuth 2.0, common token endpoint error codes include:

| Token endpoint `error` | Example scenario | Meaning |
| --- | --- | --- |
| `invalid_request` | Missing required parameter, bad syntax, or multiple client auth methods in one request | Invalid request |
| `invalid_client` | Client failed authentication | Invalid client credentials |
| `invalid_grant` | Wrong/used/expired authorization code; wrong, revoked, or invalid refresh token | Grant is no longer valid to use |
| `unauthorized_client` | Client is not permitted to use this grant type | Client lacks permission for the flow |
| `unsupported_grant_type` | Server does not support the requested grant type | Unsupported flow |
| `invalid_scope` | Requested scope is invalid, unknown, or exceeds allowed bounds | Requested scope rejected |

Example unusable refresh token:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh_token>
```

```http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json

{"error":"invalid_grant"}
```

Never return "stolen refresh token, token ID 123 was reused at 14:35" to the client. Reuse signals may trigger revoking the refresh token family or session per policy, with controlled internal logging.

The `invalid_client` error **has special status/challenge rules**: if the client attempted authentication using an `Authorization` header, OAuth 2.0 requires a `401` response with a `WWW-Authenticate` matching that auth scheme. Other token endpoint errors in RFC 6749 typically return `400`. Do not apply the same "expired token = 401" rule to the refresh-token grant at this endpoint.

### 8.2. Authorization endpoint and OIDC

The authorization endpoint has errors such as `invalid_request`, `unauthorized_client`, `access_denied`, `unsupported_response_type`, `invalid_scope`, `server_error`, and `temporarily_unavailable`. In OIDC, contexts such as `prompt=none` can also produce `login_required` or `interaction_required`.

**Redirect errors back to `redirect_uri` only after verifying client and redirect URI against policy.** If `client_id` or `redirect_uri` is invalid, never auto-redirect to a URL supplied by the request: doing so can create open redirects or leak information.

With a valid redirect, the client must verify `state` tied to the flow before consuming the result to prevent session-mixing or CSRF attacks. Never embed access tokens, authorization codes, or secrets inside error messages, logs, or unprotected paths.

### 8.3. ID token verification errors at the OIDC client

An ID token serves the **OIDC client** verifying the login event; it is **not an API access token**. If a client encounters an ID token with the wrong audience (lacking the right client ID), wrong issuer, invalid signature, expiration, or nonce/profile violations, the client must reject the login result per protocol. Never "fix" a bad ID token by ignoring `aud`, `nonce`, or accepting a token meant for another client.

A user interface can display a general message like "Could not complete sign-in, please try again." The exact technical reason belongs in access-controlled security logs; there is no need to expose claims/tokens in error-page URLs.

## 9. Session Cookies, Browsers, and Pure JSON APIs

Not every application sends Bearer tokens from the browser. With a **backend-for-frontend (BFF)** architecture, OAuth tokens can stay hidden on the backend; the browser carries only a session cookie.

- **HTML pages requiring login:** when a session expires, the system can redirect users to the login page per the defined workflow.
- **AJAX/REST APIs:** when a session is invalid, return `401` or a consistent JSON error so the app knows how to respond; avoid silently returning `302` causing JavaScript to receive login HTML and try parsing it as JSON.
- **CSRF:** a request carrying a session cookie without a valid CSRF token may receive `403` per policy. This is not synonymous with an expired access token.
- **Invalidated cookies:** you can clear the browser cookie via `Set-Cookie`, yet deleting a client cookie does not revoke other tokens if copied or if other backend sessions remain.
- **APIs supporting both cookies and Bearer:** define explicit scheme-selection rules; never accept both mechanisms unintentionally creating permission ambiguity, and never fall back to a weaker scheme when Bearer fails.

Session cookies should carry appropriate attributes such as `Secure`, `HttpOnly`, `SameSite`, and CSRF defenses where needed. When returning auth errors, avoid unintended caching of private info; use cache headers appropriate to endpoint content and policy.

## 10. Designing a Consistent Error Response Contract

An API may pick a simple JSON schema:

```json
{
  "error": "invalid_token",
  "message": "Authentication credentials are invalid or have expired.",
  "requestId": "req_8b17f3a2"
}
```

Or use the **Problem Details for HTTP APIs (RFC 9457)** standard:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Invalid authentication credentials",
  "status": 401,
  "detail": "Please re-authenticate using the application's workflow.",
  "instance": "/problems/req_8b17f3a2"
}
```

These are two **representation examples**. Applications should choose one concrete contract and keep it consistent across endpoints; there is no requirement to send both OAuth-style `error` and Problem Details in the body. The `WWW-Authenticate` header must still be handled properly at the HTTP layer when using the corresponding auth scheme.

Fields to consider:

| Field | Usage | Security recommendation |
| --- | --- | --- |
| HTTP status | Distinguishes error category at protocol layer | Never return `200 OK` for token errors at protected APIs just to suppress alerts |
| `error` or `type` | Stable, machine-readable error code | Use minimal public names; never interpolate secret data |
| `message` / `detail` | Guidance for user or client | Express clearly; avoid confirming accounts or sensitive resources |
| `requestId` / `instance` | Lookup events in protected logs | Unpredictable ID; never embed tokens, emails, or personal identifiers |
| `WWW-Authenticate` | Challenge and authentication scheme errors | Follow RFC syntax/semantics; never fabricate error parameters |
| `Retry-After` | Suggests retry timing for rate limits/outages | Include only when justified; clients must cap retries |

**Never place tokens in query strings** as authentication proof and then copy full failing URLs into logs. URLs can enter browser history, proxies, analytics, and `Referer` headers. Avoid displaying raw JWT payloads, refresh tokens, `Authorization` headers, or cookies in responses.

## 11. On Failure: What Should the Client Do?

Clients must act on **status + error code + protocol context**, rather than treating every error as an order to log in again.

| Response | Typically appropriate handling | What to avoid |
| --- | --- | --- |
| `401` missing token | Initiate valid authentication workflow if resource requires login | Automatically sending passwords to every API |
| `401 invalid_token` | If a valid refresh mechanism exists, try obtaining a new token **with bounds**; otherwise require re-authentication | Infinite refresh → retry loops |
| `403 insufficient_scope` | Request appropriate permissions via supported flow or report missing permission | Retrying the same operation with the same access token |
| `403` from data policy | Report unauthorized, update UI per policy | Trying to modify role, tenant, `sub`, or scope inside the token |
| `400 invalid_grant` at token endpoint | Stop using that refresh token/grant; return to proper auth flow | Repeatedly trying a revoked refresh token |
| `429` | Slow down, honor `Retry-After` if present | Firing concurrent bursts or rotating accounts/IPs to bypass limits |
| `503` auth dependency | Controlled retry on recovery; maintain deny-by-default when unverifiable | Temporarily opening access or accepting unverified tokens |

### A pragmatic retry rule

If an API returns `401 invalid_token` and the app supports refresh:

1. Refresh tokens only via the authorization server when the client is eligible.
2. When a burst of requests fails together, **coordinate a single refresh operation** instead of letting every request refresh concurrently.
3. If refresh succeeds, retry eligible requests **once** with the new access token; for state-changing writes, consider idempotency and whether the earlier request might have executed.
4. If refresh fails with `invalid_grant`, stop using that credential and start re-authentication per policy.
5. Never retry infinitely or leak old tokens into logs, telemetry, or URLs.

Clients cannot "extend" a JWT by editing `exp` or changing `aud`. Any edit invalidates the signature; issuing new tokens must be done by the authoritative server.

## 12. Sample Processing Flow at the Resource Server

The following diagram puts **authentication validation** before **authorization**; exact middleware layout may vary, yet protective checks must pass before the API returns data.

```mermaid
flowchart TD
    A["Request arrives at Orders API"] --> B{"Valid request/Bearer syntax?"}
    B -- "No" --> R400["400 invalid_request"]
    B -- "Yes" --> C{"Access token present?"}
    C -- "No" --> R401["401 WWW-Authenticate: Bearer"]
    C -- "Yes" --> D{"Token and claims verification succeeded?"}
    D -- "Invalid token" --> R401T["401 invalid_token"]
    D -- "Token verification service unavailable" --> R503["Deny access; report service error"]
    D -- "Yes" --> E{"Right audience, issuer, token type, and expiration?"}
    E -- "No" --> R401T
    E -- "Yes" --> F{"Sufficient scope/operation permissions?"}
    F -- "No" --> R403S["403 insufficient_scope or forbidden"]
    F -- "Yes" --> G{"Permitted to access specific order?"}
    G -- "No" --> R403["403 or 404 per policy"]
    G -- "Yes" --> OK["Execute request"]
```

Pseudocode illustrating how to split **internal results** from **external responses**:

```text
function handleReadOrder(request, orderId):
    parsed = parseSupportedBearerRequest(request)

    if parsed.malformed:
        return http400(publicError("invalid_request"))

    if parsed.missing:
        return http401(
            challenge = 'Bearer realm="orders-api"',
            body = publicError("authentication_required")
        )

    validation = validateAccessToken(
        parsed.token,
        trustedIssuer,
        expectedAudience = ORDERS_API_AUDIENCE,
        expectedTokenType = "access_token"
    )

    if validation.dependencyUnavailable:
        audit("token_validation_unavailable", request.id)
        return http503(publicError("service_unavailable"))

    if not validation.valid:
        auditSanitized(validation.internalReason, request.id)
        return http401(
            challenge = 'Bearer realm="orders-api", error="invalid_token"',
            body = publicError("invalid_token")
        )

    identity = validation.identity
    if not hasScope(validation.scopes, "orders:read"):
        return http403(publicError("insufficient_scope"))

    if not mayReadOrder(identity, orderId):
        return http403(publicError("forbidden"))  # Or 404 per policy

    return http200(loadOrder(orderId))
```

Functions like `validateAccessToken` must be implemented using vetted libraries or trusted introspection mechanisms, enforcing algorithm limits, trusted keys, claim validation, and token profiles. Pseudocode is **not** production-ready code.

## 13. Secure Logging, Observability, and Troubleshooting

A secure token system must both reject invalid access and help operators understand what is happening.

**Log under controlled access:**

- Timestamp, `requestId`/trace ID, service name, and endpoint (without secret data).
- Outcomes `authentication_failed`, `authorization_denied`, `rate_limited`, or `auth_dependency_unavailable`.
- Internal reason codes like `expired_token`, `invalid_signature`, `audience_mismatch`, and `insufficient_scope` when useful for investigation and protected by proper read controls.
- Aggregate metrics, e.g., `401` spikes after key rotation, abnormal `invalid_grant` surges, or refresh token reuse rates.
- Suspicious behavioral signals per security and privacy requirements, with appropriate retention periods.

**Never log:**

- Full `Authorization` headers, raw access tokens, refresh tokens, ID tokens, or session cookies.
- Passwords, OTPs, client secrets, or private keys.
- All claims containing personal data merely to "make debugging easier."
- Tokens in error reports sent to third-party analytics or monitoring tools.

If tokens must be correlated across records, use an **identifier specifically designed for logging** or a protected reference after assessing collision/linkability risks; do not blindly log raw `jti`, `sub`, or token hashes in all cases.

In multi-service incidents, clearly track **which API rejected the token**, **which issuer/audience it is configured for**, and **whether the error was a genuinely invalid token or a verification service outage**. This separation prevents misconfigurations like "temporarily disabling authentication" when the root cause was just networking or key sync.

## 14. Scenario Exercise: One API, Multiple Rejection Causes

Orders API accepts access tokens issued by `https://auth.example.com`, audience `https://orders-api.example.com`, and requires `orders:read` for `GET /orders/42`. Assume default policy returns `403` when authenticated yet lacking object permission.

| Request | Expected outcome | Public info |
| --- | --- | --- |
| No `Authorization` sent | `401` | `WWW-Authenticate: Bearer realm="orders-api"` |
| `Authorization: Bearer` without a valid token | `400` or `401` depending on syntax error and handler; must stay consistent with RFC | `invalid_request` if malformed request, `invalid_token` if invalid credential |
| Access token past `exp` | `401` | `invalid_token` |
| Invalid JWT signature | `401` | `invalid_token`, without revealing key/algorithm |
| Token signed by another issuer | `401` | `invalid_token` |
| Token with `aud` for Payments API | `401` | `invalid_token` |
| OIDC ID token instead of access token | `401` | `invalid_token`/generic token error |
| Revoked opaque token; introspection returns inactive | `401` | `invalid_token` |
| Introspection unavailable | Deny access; appropriate `5xx` error | Temporary service disruption notice |
| Valid access token lacking `orders:read` | `403` | `insufficient_scope` if using standard Bearer errors |
| Token has scope yet user cannot view order 42 | `403` or `404` per policy | Do not disclose resource data |
| Client sends too many requests | `429` if rate limiter triggers | Controlled retry message |
| Expired refresh token at `/token` | `400` | `invalid_grant` per OAuth |
| Client authentication failed at `/token` | `401` with challenge when RFC 6749 requires | `invalid_client`, without leaking client secret |

When building automated tests, verify **status, headers, body structure, and zero data leakage**. Test malicious inputs too: malformed JWTs, disallowed `alg`, wrong-audience tokens, multiple `Authorization` headers, tokens in query strings, oversized headers, and spoofed ID/refresh tokens. For login endpoints, verify that existing vs. non-existing accounts produce no exploitable signal in response content or behavior.

## 15. Design Checklist Before Releasing an API

1. **Boundaries:** Clearly separate login/authorization server/token endpoint from resource servers; apply the right error rules at each boundary.
2. **Authentication:** Tokens must be thoroughly verified for type, issuer, audience, signature or introspection, expiration, and required state.
3. **HTTP codes:** Use `401` for invalid API auth credentials; `403` for insufficient permissions; `400` for bad requests; `429` for rate limits; `5xx` for dependency/infrastructure errors per policy.
4. **Challenge:** Protected Bearer APIs return protocol-compliant `WWW-Authenticate`; avoid unnecessary error details when no token was sent.
5. **Messaging:** Separate machine-readable codes from user messages; never disclose account existence, secrets, algorithms, keys, or full claims.
6. **Refresh:** Clients perform bounded refresh, stop on `invalid_grant`, and avoid infinite retry loops.
7. **Abuse prevention:** Apply rate limiting, monitoring, MFA protection, anti-enumeration, and context-appropriate token replay defenses.
8. **Operations:** Log minimally, redact tokens and personal data, and use correlation IDs for troubleshooting.
9. **Testing:** Verify status, headers, JSON errors, boundary cases, and no data leakage at both gateway and backend.
10. **Fail-safe availability:** When tokens cannot be verified due to auth service outages, continue denying access; never turn off security checks.

**Remember:** Authentication failure is the starting point of **safe decision-making and secure error communication**. The critical question is not only *"Is the token bad?"* but also *"At which layer did it fail, what is the client allowed to know, what is the valid recovery action, and how much trace must the system retain?"*. Answering those questions accurately enables operating OAuth 2.0/OIDC and multi-service APIs without accidentally broadening permissions or leaking information when errors occur.

### Standards for Reference

- **RFC 9110 — HTTP Semantics:** meanings of `400`, `401`, `403`, `404`, and HTTP statuses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `WWW-Authenticate`, `invalid_request`, `invalid_token`, and `insufficient_scope`.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization/token endpoint errors such as `invalid_grant` and `invalid_client`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking active tokens and authoritative metadata.
- **RFC 7519 — JSON Web Token:** claims such as `iss`, `aud`, `exp`, and `nbf`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** characteristics and validation for JWT access tokens.
- **RFC 9457 — Problem Details for HTTP APIs:** HTTP error representation format.
- **OpenID Connect Core:** ID token handling and authentication errors at OIDC clients.
