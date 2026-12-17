# 401, 403, and WWW-Authenticate

When a client calls an API protected by OAuth 2.0, the **Resource Server (RS)** must determine whether the access token is valid and whether the token has sufficient permissions for the requested resource/action. These two questions correspond to two distinct verification layers: credential authentication and access authorization. HTTP defines status codes **401 Unauthorized** and **403 Forbidden** to express these different situations; OAuth Bearer Token Usage specifies how the Resource Server sends challenges via the **`WWW-Authenticate`** header along with error codes such as `invalid_token`, `invalid_request`, and `insufficient_scope`.

An important practical rule is: missing credentials or an invalid access token typically results in `401`; a valid token with insufficient permissions typically results in `403`. With Bearer tokens, `WWW-Authenticate` tells the client which authentication scheme is required and, when appropriate, the OAuth error type. The client should inspect the status code and challenge to decide whether to sign in/refresh, request additional permissions, or stop retrying. Refresh tokens should not be used to resolve missing-scope errors, nor should requests be retried indefinitely when a token is rejected.

This topic falls under general OAuth 2.0/OIDC for web servers, SPAs, native apps, API gateways, and services, independent of Java, Spring, or any specific framework.

## 1. Two Verification Layers at the Resource Server

An API request typically passes through two conceptual steps:

1. **Access token validation:** the RS checks whether the token was issued by a trusted issuer, is intended for this API, is still valid, and conforms to an accepted token profile.
2. **Authorization:** if the token is valid, the RS checks whether scopes, permissions, roles, resource ownership, and business policies allow the action.

```mermaid
flowchart TD
    A[Client calls API] --> B{Has credentials?}
    B -- No --> C[401 + WWW-Authenticate challenge]
    B -- Yes --> D[Validate access token]
    D --> E{Token valid?}
    E -- No --> F[401 + Bearer error invalid_token]
    E -- Yes --> G[Check scope and resource policy]
    G --> H{Permitted?}
    H -- No --> I[403 Forbidden]
    H -- Yes --> J[Execute request]
```

This is the standard model for APIs protected by Bearer access tokens. Some systems add network, tenant, risk, account-status, or business-layer checks. Those checks do not replace token verification.

### 1.1. Token Validation Does Not Mean Access Permission

An access token with a valid signature might still not be allowed to call a specific endpoint. For example, a token intended for the orders API when the client calls the payments API, or a token with scope `orders.read` when the request attempts to cancel an order. The RS must verify both audience/resource and action permissions.

Conversely, if a token is expired or has an invalid signature, the RS has no trustworthy basis regarding the subject and permissions inside the token. That case should not be handled as a `403` business error merely because the endpoint requires a particular role.

### 1.2. `401 Unauthorized` and `403 Forbidden`

| Status Code | HTTP Meaning | Common Interpretation in OAuth APIs |
| --- | --- | --- |
| `401 Unauthorized` | The request lacks valid authentication credentials for the resource; the server sends an authentication challenge. | Missing access token, malformed token, expired, revoked, invalid signature, wrong issuer/audience, or otherwise unaccepted. |
| `403 Forbidden` | The server understands the request but refuses to authorize it. | Token was accepted, but scope/permissions/policy do not permit the action. |

The name `Unauthorized` for 401 can be misleading: in this context, it typically indicates that the client has not supplied an accepted credential. `403` is normally used after the token is valid yet permissions are insufficient. However, under general HTTP semantics, `403` does not strictly prove that a user was authenticated; the server may deny for other policy reasons. Rely on the API contract and challenge for accurate interpretation.

## 2. When to Return 401?

The RS normally returns `401 Unauthorized` when a request arrives at a protected resource without valid credentials.

Common scenarios:

- No `Authorization` header was sent even though the endpoint requires an access token.
- The header uses an unsupported scheme or invalid syntax.
- The access token has expired (`exp` has passed).
- The token was revoked or is no longer active per introspection/status checks.
- The JWT has an invalid signature, disallowed algorithm, or a key not belonging to a trusted issuer.
- `iss` does not match the configured issuer.
- `aud` does not contain this API/resource server identifier.
- The token is not yet valid (`nbf` in the future beyond allowed clock skew) or time claims are invalid.
- The token is not of an access token type accepted by the API.
- A Bearer token was sent to the wrong environment or wrong resource server.

If no credentials are present, the RS sends a challenge telling the client which scheme is required. If the client sent a Bearer token that is invalid, the RS can include `error="invalid_token"` in the challenge per RFC 6750.

### 2.1. Example Request Without a Token

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Authentication required",
  "status": 401
}
```

The `Bearer` challenge indicates that the endpoint accepts Bearer token authentication. When the request sends no credentials, omit `error="invalid_token"` because the client did not submit a token to evaluate. The body is only an example; APIs may use a different error format.

### 2.2. Example Invalid Access Token

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...invalid-or-expired...
Accept: application/json
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Invalid access token",
  "status": 401
}
```

Do not reveal that a token had a bad signature, which key mismatched, why a token was revoked, or whether an account exists. Detailed diagnostics should be written to protected internal logs with error codes and correlation IDs, never returned to untrusted callers.

## 3. When to Return 403?

The RS normally returns `403 Forbidden` when the access token has been accepted, yet the request fails authorization requirements.

Examples:

- The token only has `orders.read`, while the endpoint requires `orders.write`.
- The user can view orders but is not allowed to cancel an order.
- A workload is permitted to read data in tenant A, while the request targets tenant B.
- The user is not the resource owner and lacks administrative privileges.
- Policy denies the action due to business state, time window, risk, or separation-of-duties rules.

For scope errors, RFC 6750 specifies that the Bearer challenge may include `error="insufficient_scope"` and the `scope` parameter indicating the required scopes. This helps the client understand that its current token lacks adequate permissions. The RS must still verify business permissions beyond scope if required by the API.

### 3.1. Example Token Missing Scope

Client sends a valid access token that only has `orders.read`:

```http
POST /v1/orders/123/cancel HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_WITH_ORDERS_READ
Content-Type: application/json
```

Response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.cancel"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Insufficient permission",
  "status": 403
}
```

The client should not automatically repeat the request with the same token. If the application supports requesting incremental permissions, the client can initiate a new authorization request with appropriate scopes and let the user/AS decide whether to grant them. If access was denied by ownership or tenant policy, requesting new scopes will not necessarily resolve it.

### 3.2. Scope Is Not the Entire Authorization Policy

Scopes usually reflect permissions granted to the client in the API context, such as `orders.read` or `orders.write`. However, scopes do not necessarily capture all business conditions:

- A user may read orders only within their own tenant.
- A user may update an order only while its status permits updates.
- An employee may view data yet not approve their own transaction.
- A workload with scope `reports.read` may access only reports in its assigned resource group.

Therefore, the RS must check subject, client, tenant, resource owner, and supplementary policies. Never grant access solely because a token contains a claim named `role` unless issuer, audience, and claim provenance are trusted.

## 4. What Is `WWW-Authenticate`?

`WWW-Authenticate` is an HTTP response header used to convey one or more **authentication challenges**. This header tells the client which authentication scheme the server requires or accepts and may include challenge parameters describing the condition.

For OAuth Bearer tokens, the scheme is typically `Bearer`. RFC 6750 defines challenge parameters such as:

| Parameter | Meaning |
| --- | --- |
| `realm` | Protection scope or authentication realm name set by the server. |
| `error` | Bearer token error code, e.g., `invalid_token` or `insufficient_scope`. |
| `error_description` | Brief error description; should not contain sensitive details. |
| `error_uri` | Reference URI to documentation explaining the error if provided by the server. |
| `scope` | Required scope or relevant scope for `insufficient_scope`. |

Example challenge with no token:

```http
WWW-Authenticate: Bearer realm="payments-api"
```

Example invalid token:

```http
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
```

Example insufficient scope:

```http
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments.read payments.approve"
```

Values for `realm`, `scope`, and descriptions must be serialized properly per HTTP authentication challenge syntax. Values containing spaces or special characters must be quoted and properly escaped. Clients should not parse the header via naive comma splitting, because a single header can carry multiple challenges and quoted parameters.

### 4.1. A Challenge Is Not a Token Response

`WWW-Authenticate` does not issue access tokens, contain refresh tokens, or serve as a place for clients to send credentials. Clients send credentials in the `Authorization` request header; the RS returns challenges in `WWW-Authenticate` when needed.

| Header | Direction | Role |
| --- | --- | --- |
| `Authorization: Bearer ...` | Client → RS | Sends access token to access the API. |
| `WWW-Authenticate: Bearer ...` | RS → Client | Announces authentication scheme/challenge and related Bearer error. |
| `Authorization: Basic ...` | Client → server | Example of a different HTTP auth scheme, not equivalent to OAuth Bearer. |
| Token endpoint response | AS → Client | Returns access token, refresh token, ID token, or OAuth errors in token flows. |

## 5. Bearer Token Errors and Status Codes

RFC 6750 describes Bearer token error codes. The Resource Server should pick the corresponding status code rather than collapsing every error into `401` or `403`.

| OAuth Bearer Error | Situation | Common Status | Client Action |
| --- | --- | --- | --- |
| No `error` | Request sent no authentication credentials. | `401` | Start the appropriate authentication/token-acquisition flow. |
| `invalid_request` | Request uses multiple token transmission methods, invalid parameters, or malformed auth structure. | `400` | Fix the request; do not retry verbatim. |
| `invalid_token` | Token is expired, revoked, malformed, or otherwise invalid. | `401` | May refresh or re-authenticate per policy. |
| `insufficient_scope` | Token is valid but lacks the scope for the resource/action. | `403` | Request appropriate permissions via authorization/consent if business flow allows. |

### 5.1. `invalid_request` Is Typically 400

A request can fail because it sends an access token in multiple ways simultaneously, repeats parameters, or uses a malformed Authorization header. For request-level errors, the RS may return `400 Bad Request` with a challenge describing `invalid_request` per RFC 6750.

Do not return `invalid_token` merely for a request syntax error when the actual problem is request structure. Accurate classification helps clients fix the bug instead of uselessly refreshing tokens.

### 5.2. `invalid_token` Is Typically 401

Causes can include an expired token, invalid signature, wrong issuer/audience, revoked token, or a token not accepted by the API. The RS should not disclose internal details such as key names, account status, or anti-fraud policies in public challenges.

### 5.3. `insufficient_scope` Is Typically 403

The token was accepted but lacks the required scope. The RS may specify the required scope in the challenge. Do not use `401` simply because the client lacks action permission; doing so misleads the client into thinking its credential is broken and may trigger unnecessary re-login loops.

## 6. Validate the Access Token Before Selecting a Status Code

The RS must confirm that the token is permitted for its API. If the access token is a JWT, validation typically includes:

- Signature using an allowed algorithm and a key belonging to a trusted issuer.
- `iss` matching the configured issuer.
- `aud` containing this resource/API.
- Valid `exp`, `nbf`, and `iat` per time/clock-skew policy.
- Appropriate token type/profile; never accepting an ID token as an access token.
- Properly formatted authorization scopes and claims from a trusted source.
- Sender-constrained bindings such as DPoP or mTLS if required by the token.
- Token/grant status if the architecture uses introspection or status checks.

If any mandatory token validation check fails, the request lacks an accepted credential and generally returns `401`. Only after the token is valid does the RS evaluate action permissions and return `403` if denied.

### 6.1. Do Not Use ID Tokens to Call APIs

An ID token is issued to an OIDC client to convey user authentication information. An access token is issued for a Resource Server to evaluate API access permissions. The two token types have distinct purposes and audiences. If a client sends an ID token to an API, the RS should reject it because the token is not intended for that resource; never try to interpret an ID token's `sub` or `aud` claims as API permissions.

### 6.2. JWT vs. Opaque Access Tokens

If the access token is a JWT, the RS can verify it locally using trusted metadata/JWKS. If the token is opaque, the RS typically needs introspection or a status verification mechanism provided by the AS. Despite different verification mechanics, the logical outcome is the same: invalid tokens lead to `401`; valid tokens with insufficient permissions lead to `403`.

Do not guess that a token is a JWT just because it contains dots. Do not decode a payload and trust claims while skipping signature, issuer, audience, and expiration checks.

## 7. How Should a Client Handle 401?

A client must distinguish requests sent without a token from requests whose token was rejected.

A common procedure:

1. Inspect the status code and `WWW-Authenticate`.
2. If no credentials were sent, route the user through login or acquire an appropriate token.
3. If the Bearer challenge indicates `invalid_token`, recognize that the access token may be expired/revoked.
4. If a valid refresh token is available, execute at most one synchronized refresh flow for the corresponding session.
5. If refresh succeeds, update the token and retry the original request only if retrying is safe.
6. If refresh fails or no refresh token exists, clear the invalid credential state and require re-authentication.
7. Log using a request ID and error category; never log tokens.

### 7.1. Avoiding Retry Loops

Do not automatically refresh on every `401` regardless of cause. For example, a malformed Authorization header or sending an ID token to an API will not be fixed by refreshing. If an API returns `401` immediately after a fresh token was issued, inspect issuer, audience, clock skew, token profile, and RS configuration.

Retry the original request after refresh only when guaranteed not to cause duplicate side effects. For non-idempotent `POST` requests creating transactions or transferring funds, use idempotency keys or status verification before re-sending. Never retry requests infinitely on repeated `401` responses.

### 7.2. Refresh Does Not Fix 403

If the RS returns `403 insufficient_scope`, refreshing the same grant typically produces a token with the exact same permission boundaries. The client needs a new authorization request with additional scopes if user and policy permit. If policy denied access due to tenant, owner, or business state, requesting new scopes will not resolve it.

## 8. How Should a Client Handle 403?

`403` is typically the terminal outcome for the current request. The client should:

- Display an insufficient-permission or unauthorized-action message.
- Stop repeating the request with the same access token.
- Not refresh the token just to try again.
- If the challenge contains `insufficient_scope`, check whether the application has a valid flow to request additional scopes.
- If denied by business policy, guide the user to contact the resource owner/administrator per workflow.
- Avoid displaying resource details the user is not permitted to see.

For example, a user may read orders but not cancel them. The UI can hide the cancel button to improve UX, yet the RS must still enforce authorization server-side. Never rely on the client hiding a button to protect an API.

## 9. `WWW-Authenticate` with Multiple Schemes

HTTP allows a server to send multiple challenges if an endpoint supports multiple schemes. For example, an API might support Bearer and another scheme:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
WWW-Authenticate: Basic realm="legacy-integration"
```

Alternatively, multiple challenges can appear in a single header line per HTTP syntax. Clients must use an HTTP authentication grammar-compliant parser rather than assuming only one scheme or one challenge exists.

A modern OAuth API should advertise its supported schemes clearly and avoid enabling unnecessary weak methods. Never send a Basic challenge if the endpoint does not genuinely support Basic authentication.

### 9.1. Headers Can Be Modified by Proxies/Gateways

An API gateway, reverse proxy, or WAF may generate `401`/`403` directly before a request reaches the application. When troubleshooting, identify which layer produced the response and which headers were preserved, overwritten, or stripped. If a gateway returns `401` without an appropriate challenge, clients may not know how to recover.

Standardize the error contract across the gateway and services, including status codes, `WWW-Authenticate`, error bodies, correlation IDs, and information-hiding policies. Do not let a backend return `403` while the gateway converts it to `401` just for UI consistency if doing so breaks semantics.

## 10. Securing Error Information

Challenges help clients recover, but they must not become a channel for leaking security details.

Never put in `error_description` or public error bodies:

- Full tokens or partial tokens sufficient to identify/reconstruct credentials.
- Signature failure specifics, private key names, internal JWKS structures, or misconfigured algorithms.
- Account existence, lock status, or sensitive anti-fraud reasons.
- Information about resources belonging to other tenants/users.
- Stack traces, SQL queries, file paths, or internal infrastructure details.

Public messages should be brief and consistent. Internal logs may contain finer-grained categories, provided read access is restricted, retention is bounded, and raw access/refresh tokens are excluded.

### 10.1. When Hiding Resource Existence Is Needed

Some APIs return `404 Not Found` instead of `403` to avoid disclosing whether a resource exists, such as another user's order or another tenant's record. This is a privacy and threat-model design choice, not a default substitute for all authorization errors.

If using 404 for concealment, apply it consistently and avoid side channels via response latency, bodies, or public logs. When a token is invalid, authentication must still respond with an appropriate challenge; hiding resources does not turn a bad token into a valid one.

## 11. CORS and `WWW-Authenticate` in Browsers

When an SPA makes cross-origin API calls, the browser may prevent JavaScript from reading all response headers by default. If the client needs to read `WWW-Authenticate`, the API can configure `Access-Control-Expose-Headers: WWW-Authenticate` alongside a proper CORS policy.

Example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

Allow only necessary origins; never reflect arbitrary origins. If using cookies/session credentials, configure `Access-Control-Allow-Credentials` and `SameSite` appropriately, and never combine wildcard origins with credentialed requests.

Preflight `OPTIONS` is a browser CORS check, not a business request requiring an access token in all architectures. The gateway must handle preflight properly so it does not return `401` before the browser can send the actual request. Still, skipping authentication for preflight never means skipping authentication for the actual API call.

## 12. End-to-End Example: Reading and Canceling Orders

An application has two endpoints:

- `GET /v1/orders/123` requires `orders.read` and permission to view orders in the user's tenant.
- `POST /v1/orders/123/cancel` requires `orders.cancel`, and the order must be in a cancelable state.

| Scenario | Result | Reason |
| --- | --- | --- |
| Calling read endpoint without an access token | `401` + Bearer challenge | No accepted credential supplied. |
| Sending an expired token | `401` + `invalid_token` | Access token is no longer valid. |
| Sending an ID token instead of an access token | `401` or corresponding token error | Wrong token type/audience for the API. |
| Sending a valid access token with `orders.read` to read an order in own tenant | `200` | Both token and policy permit it. |
| Sending a valid access token with only `orders.read` to cancel an order | `403` + `insufficient_scope` | Missing scope for cancellation. |
| Token has `orders.cancel` but order belongs to another tenant | `403` or `404` per policy | Scope does not bypass tenant/ownership checks. |
| Token has scope but order is already delivered and policy forbids cancellation | `403` or specified business error code | Action is invalid under current resource state. |

This example shows that scope is only part of authorization. The RS must still enforce policies on the resource and business state.

## 13. Testing Status Codes and Challenges

Tests should assert status codes, headers, and client behavior—not just JSON bodies.

| # | Request/Scenario | Expected Result |
| --- | --- | --- |
| 1 | Protected endpoint called without Authorization header. | `401`; includes `WWW-Authenticate: Bearer` challenge; omits `invalid_token` since no token was sent. |
| 2 | Expired access token. | `401`; Bearer challenge includes `error="invalid_token"`. |
| 3 | Bad token signature or untrusted issuer. | `401`; no key/signature details leaked in response. |
| 4 | Audience not intended for this API. | `401`; token not accepted merely because signature is valid. |
| 5 | Valid token missing scope. | `403`; challenge may state `insufficient_scope` and required scope. |
| 6 | Valid token with sufficient scope but mismatched tenant. | Denied per policy (`403`, or `404` if concealment required). |
| 7 | Malformed Authorization header or multiple token mechanisms used. | `400`/`invalid_request` per RFC 6750 where applicable. |
| 8 | Client receives `401 invalid_token` and refreshes successfully. | Updates token; retries original request only when safe/idempotent. |
| 9 | Client receives `403 insufficient_scope`. | Does not refresh infinitely; requests new scope via authorization only if allowed. |
| 10 | API returns multiple challenges. | Client parser properly handles multiple schemes/parameters. |
| 11 | SPA calls cross-origin API and needs to read challenge. | CORS exposes header for the right origin; preflight not blocked incorrectly. |
| 12 | Gateway returns `401` or `403` directly. | Header/body/status match shared contract and include correlation ID. |

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using 401 for all rejections | Clients may refresh or re-login even when the token is valid and simply lacks permissions. | Separate invalid tokens from authorization denials. |
| Using 403 for expired tokens | Clients do not know the credential needs refreshing. | Return `401` and Bearer challenge `invalid_token` where appropriate. |
| Omitting `WWW-Authenticate` on 401 | Clients receive no authentication challenge per HTTP semantics. | Send challenges for supported schemes. |
| Sending `invalid_token` when no token was provided | Misrepresents the situation and misleads client handling. | For requests missing credentials, send only the appropriate scheme challenge. |
| Returning `403 insufficient_scope` for signature errors | Conflates token verification with access permissions. | Invalid tokens must fail at authentication, typically 401. |
| Refreshing token on 403 | Adds load without adding missing permissions. | Request new scopes via authorization or inform user of missing permissions. |
| Retrying infinitely after 401 | Creates token-request and API-request storms. | Bound refreshes/retries; fall back to re-authentication when needed. |
| Putting token details into `error_description` | Leaks internal state and useful clues to attackers. | Use generic descriptions; log details safely server-side. |
| Client parsing `WWW-Authenticate` by splitting on commas | Mis-parses multiple challenges or quoted parameters. | Use a grammar-compliant HTTP authentication parser. |
| Gateway and services returning inconsistent statuses | Clients struggle to classify errors and retry improperly. | Standardize status/header/body contracts across layers. |
| Trusting scope while skipping tenant/ownership | Users can access resources outside their bounds. | Check policies at the resource/action level. |
| Using an ID token to call APIs | Wrong token type and wrong audience. | Use access tokens issued for the Resource Server. |

## 15. Checklist for Resource Server and Client

**Resource Server**

- [ ] Separate access token validation from authorization.
- [ ] Verify issuer, audience, signature, expiration, and token profile.
- [ ] Never accept ID tokens in place of access tokens.
- [ ] Return `401` when no accepted credential is supplied and send a `WWW-Authenticate` challenge.
- [ ] Return `401`/`invalid_token` when a Bearer access token is invalid per RFC 6750.
- [ ] Return `403` for valid tokens lacking scope/permissions/policy compliance.
- [ ] Include `insufficient_scope` and `scope` in challenges where appropriate.
- [ ] Return `400`/`invalid_request` for structurally invalid Bearer auth requests where applicable.
- [ ] Never disclose tokens, account status, or internal verification details in responses.
- [ ] Check tenant, ownership, and business state beyond scope.
- [ ] Standardize status/headers/bodies between gateway and backend.

**Client**

- [ ] Parse status codes and `WWW-Authenticate` per HTTP grammar.
- [ ] Refresh only when indicated that the access token is invalid/expired and a valid refresh token exists.
- [ ] Never refresh infinitely or retry infinitely after `401`.
- [ ] Never refresh solely in response to `403 insufficient_scope`.
- [ ] Request additional scopes through a new authorization/consent flow if permitted.
- [ ] Retry the original request only when safe or protected by idempotency.
- [ ] Never log access tokens, refresh tokens, or Authorization headers.
- [ ] For SPAs, expose `WWW-Authenticate` via CORS only when reading the header is genuinely required.

`401`, `403`, and `WWW-Authenticate` form an explicit contract between the Resource Server and the client. Use `401` when the client has not presented an accepted access token, use `403` when the token is valid yet policy denies the action, and send appropriate Bearer challenges so clients know how to respond. Accurate distinction prevents wasteful refreshes, avoids information leaks, and maintains the proper boundary between token authentication and resource authorization.
