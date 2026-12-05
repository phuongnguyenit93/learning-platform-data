# Authorization Header

In OAuth 2.0, clients typically call APIs by placing the **access token** in the HTTP `Authorization` header. With the **Bearer** mechanism per RFC 6750, the common form is `Authorization: Bearer <access_token>`. This is a small yet critical interface: if the token is leaked, sent to the wrong API, or accepted by a Resource Server without checking validity/permissions, an attacker can use the same credential to make unauthorized requests.

In systems using **opaque access tokens**, a token may simply be an unpredictable random string without a JSON or JWT structure for the Resource Server to read directly. The Resource Server (RS) must verify the token via **introspection** from the Authorization Server (AS) or an equivalent trusted state-checking mechanism. The `Authorization` header serves to **present the credential**, rather than proving by itself that the token is active, has the right audience, has sufficient scope, or is valid for specific data.

This lesson belongs to the **Bearer token** chapter and focuses directly on the **Authorization header**: syntax and semantics per RFC 6750, distinguishing credential transmission directions, how the Resource Server receives and verifies opaque tokens, `WWW-Authenticate` responses, security with gateways/proxies/browsers, caching/revocation, DPoP/mTLS, and mistakes to avoid.

## 1. What Does the Authorization Header Do?

HTTP `Authorization` is a **request header** for a client to provide a credential to the target server. In OAuth 2.0 Bearer Token Usage, the credential is usually an access token issued by the AS after a valid authorization grant.

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer tO1eZq7wT4_opaque-example
```

Meaning of each component:

| Component | Role | Security note |
|---|---|---|
| `Authorization` | HTTP request header name carrying authentication information | HTTP header names are case-insensitive |
| `Bearer` | **Authentication scheme** for bearer access tokens per RFC 6750 | Scheme name is case-insensitive per HTTP auth rules |
| Space after `Bearer` | Separates scheme from credential | RFC 6750 defines `1*SP`, i.e., one or more ASCII spaces |
| `tO1eZq7wT4_opaque-example` | Issued access token value | Must be preserved character-for-character; the token is a secret |
| `Host`/API URL | Resource Server the client wants to call | Does not prove the token was issued for that audience |

A client **does not prove** a token is valid simply by sending the right header name. The API must decide whether to accept the token based on **trusted issuer, status, audience, scope, expiration, and business permissions**.

### 1.1. Bearer Is a Usage Mechanism, Not a Token Format

Two different access token values can travel in the same header format:

```http
Authorization: Bearer <opaque-random-access-token>
```

```http
Authorization: Bearer <signed-jwt-access-token>
```

**Bearer** refers to how the holder presents the credential. It is **not synonymous with JWT** and **does not guarantee an opaque token**. If it is a JWT, the RS can verify the signature and claims per profile; if it is opaque, the RS typically uses introspection. In both cases, receiving the header alone is not enough to grant access.

## 2. Why Must a Bearer Token Be Kept Secret?

Pure Bearer tokens operate on the principle: **whoever possesses a valid credential can present it to exercise the token's permissions**, without having to prove an additional private key bound under a proof-of-possession mechanism.

This leads to the risk:

1. A legitimate client sends a bearer token to the API.
2. The token is accidentally written to logs, a browser extension, a crash report, or stolen by malware.
3. An attacker copies the **exact token value**.
4. If the token is still active, has the right audience/scope, and has no other sender binding, the API may accept the copied token.

**High entropy** makes tokens hard to *guess*, but **does not prevent reuse** of a leaked token. Reducing risk requires combining TLS, storage protection, appropriate TTL, narrow scope/audience, revocation/introspection, log restrictions, and sender-constrained tokens when needed.

### 2.1. The Authorization Header Does Not Encrypt or Hide the Token

In HTTP, the token sits in the header **as client-sent data**, not cryptographically protected merely by the name `Authorization`. Protecting the token in transit requires **HTTPS/TLS**, verifying the right server, and preventing intermediaries from logging/exposing the token.

`Authorization: Bearer ...` is **not** Base64 encryption of the whole header. A bearer credential has its own token format, but character encoding is not security encryption. An attacker who reads the full header can use that exact credential.

## 3. RFC 6750 Syntax of the Bearer Authorization Header

RFC 6750 describes the Bearer form in `Authorization` as follows:

```text
Authorization: Bearer <b64token>
```

Grammatically, `b64token` uses the characters:

```text
ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/"
```

and may have `=` characters at the **end** per RFC 6750 token rules. This **does not mean** a bearer token must be standard Base64 or a JWT. The Authorization Server decides the specific token value, provided it adheres to the usage contract and syntax.

### 3.1. Syntactically Valid Examples

```http
Authorization: Bearer A6LqU5r1xJ_ePm7sz9
```

```http
Authorization: Bearer opaque.token_part-1
```

```http
Authorization: Bearer ZHh4cDg9PQ==
```

One can only conclude these strings **conform in shape** to Bearer syntax; one cannot yet conclude the token was issued, is unexpired, has scope, or has the right audience.

### 3.2. Syntax Errors to Distinguish

| Client-sent header | Problem | Resource Server action |
|---|---|---|
| No `Authorization` | Missing credential for protected endpoint | Challenge/reject per policy |
| `Authorization: Bearer` | No token after scheme | Reject |
| `Authorization: Bearer   ` | Only whitespace after scheme | Reject |
| `Authorization: Basic abc` | Not a Bearer credential | Handle per allowed API scheme; do not convert Basic into a token |
| `Authorization: Bearer "AT1"` | Credential enclosed in quotes outside normal Bearer syntax | Reject malformed token |
| `Authorization: Bearer AT1, Bearer AT2` | Multiple credentials / ambiguous values | Reject; do not arbitrarily pick one |
| Two `Authorization` headers | Ambiguous data across proxy/framework | Reject or return request error per safe policy |
| `Authorization: Bearer <3-part-JWT>` | Merely the shape of a dotted token | Do not infer format/verification from structure |
| `Authorization: Bearer AT1` | Normal syntax | Still must verify token and permissions |

HTTP **header names** and **authentication scheme names** are case-insensitive, but **the token value is usually a secret string that must match exactly, case-sensitively**. Do not use `token.toLowerCase()`, arbitrary `trim()`, or decode-and-reencode the token before introspection.

### 3.3. Headers Are Not Where Token Metadata Belongs

Do not invent client-side headers such as:

```http
X-User-Id: admin
X-Token-Scope: orders:write
X-Token-Audience: payments-api
```

and let the Resource Server treat them as trusted metadata. A client can set any values it likes. Scope, audience, and principal must come from a **verified token** or an internal identity propagation mechanism with clear trust boundaries and tamper protection.

## 4. Three Very Easily Confused Directions of Sending the Authorization Header

In an OAuth 2.0 flow there may be **multiple requests carrying an `Authorization` header**, but they **do not use the same credential**.

| HTTP Path | Illustrative Header | Who Does the Credential Represent? |
|---|---|---|
| **Client → Resource Server** | `Authorization: Bearer <access-token>` | Credential of client/subject issued by AS to call API |
| **Resource Server → AS introspection** | `Authorization: Basic <RS-client-credentials>` | **Resource Server's own** credential authenticating with AS |
| **Confidential client → AS token endpoint** | `Authorization: Basic <OAuth-client-credentials>` | Credential of the client requesting a token, not the access token being checked |
| **Resource Server → another API** | May need a new access token for target audience | Do not blindly forward the token received from the client |

### 4.1. Client → Orders API

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-orders
```

This header is **proof of possession of bearer access token AT1** presented by the client. Orders API must still verify AT1 before granting access.

### 4.2. Orders API → Authorization Server

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-client-id-and-secret-encoded>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-orders&token_type_hint=access_token
```

**Two separate pieces of data:**

- `Authorization: Basic ...` proves **Orders API** is authorized to query introspection. The AS may support mTLS, private_key_jwt, or another mechanism instead of Basic.
- `token=AT1-opaque-orders` is the **token being checked**, passed in the form body per RFC 7662.

**Do not send** `Authorization: Bearer AT1` to the introspection endpoint as a way for the Resource Server to self-authenticate, unless the AS defines a separate authentication mechanism explicitly; the token being checked cannot substitute for the introspection caller's credential.

### 4.3. Client → Token Endpoint

A confidential client using `client_credentials` may call:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

The Authorization header here authenticates the **client to the AS to request a token**. It does not carry a bearer access token to call Inventory API. Systems must separate credentials, rotation policies, and permissions across these three flows.

## 5. Complete Flow: How Is an Opaque Bearer Token Checked?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    participant S as Token Store
    C->>A: Authorization grant được xử lý hợp lệ
    A->>S: Lưu opaque AT1 với scope, aud, exp, trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token=AT1, token_type=Bearer, expires_in
    C->>R: GET /orders/123 + Authorization: Bearer AT1
    R->>R: Kiểm tra header và route policy
    R->>A: POST /introspect, token=AT1 (xác thực RS riêng)
    A->>S: Tra AT1, hạn, revoke và grant
    S-->>A: Trạng thái và metadata
    A-->>R: active=true, aud=orders-api, scope=orders:read, exp
    R->>R: Kiểm tra active, aud, scope, exp và quyền dữ liệu
    R-->>C: 200 khi đủ quyền; ngược lại 401/403
```

**Note:** a newly issued access token **is not** the API's final authorization decision. The AS bounds permissions at issuance, while the Resource Server verifies the token at usage time and applies policy per data object.

### 5.1. Bearer Request from Client

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-orders
```

Orders API must know that endpoint `GET /orders/123` requires at least `orders:read` and a token intended for audience `orders-api`.

### 5.2. Introspection Response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "token_type": "Bearer",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Per RFC 7662, `active` is the **required field** of an introspection response; `token_type`, `sub`, `aud`, `scope`, and `exp` are metadata that may be disclosed per token/contract. For an API requiring scope/audience, if metadata is missing and there is no trusted alternative binding source, **do not guess permissions**.

### 5.3. Verification Order

A Resource Server pipeline can:

1. Accept only **one** Bearer credential in the `Authorization` header per contract.
2. Determine the trusted issuer/AS **from configuration**, not from a client-specified URL.
3. Obtain a verified introspection result or valid unexpired cache entry.
4. Check that `active` is strictly boolean `true`.
5. Verify the token has the right **usage type** and does not bypass required sender constraints.
6. Check that `aud` contains `orders-api`.
7. Check that `scope` satisfies `orders:read` with exact permission name matching.
8. Check `exp` and time conditions per contract.
9. Check that the subject and tenant are allowed to read **order 123**.
10. Execute the query/action only if all conditions pass.

Although the order of some steps may differ by implementation, **every necessary security condition must be enforced**.

## 6. `Authorization` Header and `WWW-Authenticate` Response

`Authorization` is the **request header sent by the client to the API**. When the API does not accept the credential or requires different permissions, HTTP allows the API to respond with the **`WWW-Authenticate`** header to describe the authentication method and error code. For Bearer tokens, RFC 6750 defines `invalid_request`, `invalid_token`, and `insufficient_scope`.

### 6.1. Missing Token: Usually HTTP 401

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

When a request lacks authentication information, a `Bearer` challenge can be returned **without an error code**, to avoid generating unnecessary error information.

### 6.2. Invalid/Expired/Revoked Token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Situations commonly treated as an unacceptable token: introspection returns `active:false`, token expired, or wrong audience. Specific error codes may depend on API policy, but **a wrong-target token must never become valid access**.

### 6.3. Valid Token but Insufficient Scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Here the token may still be `active:true` and have the right audience, but the endpoint requires `orders:write` while the token only has `orders:read`. The API returns **403** to express insufficient permissions rather than treating the user as having no credential at all.

`scope` in the challenge may indicate the required permission when appropriate, but should not disclose excessive internal details about tenants, roles, or resources.

### 6.4. Ambiguous Bearer Request

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

This is an **example** of handling a request containing a malformed credential or multiple simultaneous token transmission methods. Not every syntax error must return the same HTTP code; the API should have a consistent mapping per RFC 6750 and endpoint policy.

### 6.5. AS Connection Error Is a Service Error

If Orders API cannot introspect the token due to an AS timeout/`5xx`, **there is no new evidence that the token was revoked**, nor **any new evidence that the token is active**. Without a valid unexpired verification cache per policy, the API should **fail closed** and return an appropriate service error, for example:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

Do not return a fake `invalid_token` for a timeout just to make the system look like a user error, as that can cause the client to clear a valid session or refresh/login unnecessarily.

## 7. Distinguishing Two Types of HTTP 401

A particularly dangerous mistake is confusing an **HTTP 401 from the introspection endpoint** with an **HTTP 401 returned by the Resource Server to the client**.

| Where 401 is received | Authenticating entity | Typical meaning | Correct action |
|---|---|---|---|
| **Client receives from Orders API** | Client's Bearer access token | Token missing/invalid per API | Client may request a new token or re-authorize per contract |
| **Orders API receives from AS introspection** | **Orders API's own** credential | AS failed to authenticate permission to call introspection | Report internal error/investigate secret or config; do not conclude user AT is revoked |
| **Confidential client receives from token endpoint** | Client's credential requesting a token | Client authentication failure at AS | Handle client credential; do not treat as a Bearer API request error |

In RFC 7662, an **inactive token** is normally returned as **HTTP 200 with JSON `{"active":false}`** to an authorized introspection caller. Therefore:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

is completely different from the AS failing to authenticate the **Resource Server** and returning `401`. On the API side, both cases must deny access, but **error classification and operational handling are not the same**.

## 8. Should Access Tokens Be Sent via URL, Cookie, or Request Body?

RFC 6750 describes several ways to transmit bearer tokens, but **the `Authorization` header is the recommended and standard method** for HTTP APIs.

### 8.1. Header: Preferred Choice

```http
Authorization: Bearer <opaque-access-token>
```

Advantages: clear HTTP auth protocol, direct support from API libraries, token is not in the URL, easy to separate from business data. **However, headers can still be logged**, so redaction and TLS are required.

### 8.2. Form-Encoded Body: Conditional per RFC 6750

RFC 6750 describes sending `access_token` in an `application/x-www-form-urlencoded` form body under several restrictive conditions. This is **not the default choice** for new APIs, and **multiple token transmission methods must not be used in the same request**.

```http
POST /legacy-endpoint HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&operation=read
```

Do not choose this just to avoid configuring headers. It can cause gateways, middleware, and APIs to process authentication inconsistently; the body risks entering application logs.

### 8.3. Query Parameter: Should Be Avoided

```text
GET /orders?access_token=<opaque-access-token>
```

Putting tokens in URLs risks leaks via access logs, browser history, proxies, monitoring, referrers, or analytics. RFC 6750 describes this method for limited scenarios, but **does not recommend using it unless no better method can carry the token**. For new designs, using the `Authorization` header is the clearer choice.

### 8.4. Cookies Are Not Synonymous with Bearer Authorization Headers

A BFF (*Backend for Frontend*) system may use a **session cookie** between browser and BFF, while the BFF keeps access tokens on the server and sets `Authorization: Bearer ...` when calling APIs. This is a valid architecture, but:

- Browser cookies and Bearer headers are **two different credentials or two different protection layers**.
- Cookies may require `HttpOnly`, `Secure`, `SameSite`, and appropriate **CSRF** defenses.
- The BFF must protect access tokens server-side and restrict API calls by session/user.
- Do not place raw access tokens in a cookie readable by JavaScript and assume it is a completely safe solution.

Do not merge "CSRF protection for cookies" and "protecting bearer tokens from XSS/credential theft" into the same issue: the two attack models and defenses differ.

## 9. Writing HTTP Clients Properly

### 9.1. cURL Example

```bash
curl --request GET \
  'https://orders.example.test/orders/123' \
  --header 'Authorization: Bearer <opaque-access-token>' \
  --header 'Accept: application/json'
```

This is an illustrative example. In production, avoid putting real tokens directly into command history, process arguments, or debug output that can be collected. Use secret injection and credential management appropriate for the runtime environment.

### 9.2. JavaScript `fetch` Example

```javascript
async function loadOrder(accessToken, orderId) {
  const response = await fetch(
    "https://orders.example.test/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      }
    }
  );

  if (response.status === 401) {
    throw new Error("Token missing, invalid or no longer accepted");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permission for this order");
  }
  if (response.status === 503) {
    throw new Error("Authentication service temporarily unavailable");
  }
  if (!response.ok) {
    throw new Error("API request failed");
  }
  return response.json();
}
```

This example **does not show how to obtain and store access tokens**. Choose an appropriate client architecture: backends have secret managers, mobile has secure storage, browsers face XSS risks and may consider a BFF. Never pass access tokens into `console.log` or create an `Error` containing raw tokens.

### 9.3. Authorization Header in Cross-Origin Browser Requests

When JavaScript at origin A sends a request to an API at origin B with `Authorization`, browsers typically perform a **CORS preflight**. The API/gateway needs appropriate CORS configuration, such as allowing the `Authorization` header for approved origins.

**A preflight `OPTIONS` request does not carry the application's bearer credential.** Middleware should handle CORS preflight per configuration without demanding an access token like a normal business request.

**CORS is not an authentication or authorization mechanism.** An API allowing an origin does not mean any access token is accepted; AS introspection, audience, scope, and business permissions must still be checked. Conversely, overly broad CORS configuration can increase risk in browser/credential contexts and must be evaluated per architecture.

## 10. Parsing the Authorization Header at the Resource Server

An API should **extract exactly one credential** deterministically, then pass the token value intact to verification. Do not split tokens on dots, hyphens, or assume every token is 43 characters long.

### 10.1. Pseudocode

```text
extract_bearer(request):
    headers = get_all_authorization_header_instances(request)
    if count(headers) != 1:
        return REJECT_MISSING_OR_AMBIGUOUS

    value = headers[0]
    if value contains forbidden HTTP control characters:
        return REJECT_MALFORMED

    scheme, separator, token = parse_http_auth_scheme_and_credential(value)
    if !equals_ignore_case(scheme, "Bearer"):
        return REJECT_UNSUPPORTED_SCHEME
    if separator != one_or_more_ascii_spaces:
        return REJECT_MALFORMED
    if token empty or contains characters outside supported RFC6750 grammar:
        return REJECT_MALFORMED

    return token  # Giữ nguyên từng byte/ký tự credential.
```

A framework/gateway may already parse headers and normalize transmission. Check actual stack behavior, especially for **duplicate headers**, headers containing commas, and forwarded header sources.

### 10.2. TypeScript Example: Single Parse Function

```typescript
function parseBearerAuthorization(
  authorization: unknown
): string | null {
  if (typeof authorization !== "string") return null;

  // RFC 6750: 1*SP sau Bearer; token gồm các ký tự b64token.
  // Đây là ví dụ parse chuỗi; kiểm tra duplicate header ở HTTP adapter.
  const match = /^Bearer +([A-Za-z0-9._~+\/-]+={0,})$/i.exec(authorization);
  if (!match) return null;
  return match[1]; // Không lowercase/biến đổi token.
}

parseBearerAuthorization("Bearer A1b_7");      // "A1b_7"
parseBearerAuthorization("bearer A1b_7");      // "A1b_7"
parseBearerAuthorization("Bearer ");           // null
parseBearerAuthorization('Bearer "A1b_7"');    // null
parseBearerAuthorization("Basic Zm9vOmJhcg=="); // null
```

**Limitations of the example:**

- The function receives **a single header string already provided by the HTTP adapter**, so **it does not detect duplicate `Authorization` headers**. Real systems must handle duplicate/merged headers beforehand.
- The regex checks Bearer syntax; it **does not verify** whether the token is `active`, has the right audience/scope, or was issued by the AS.
- If the product supports additional token types or uses a custom grammar, a corresponding parser is needed; do not downgrade DPoP to Bearer.
- Header and token size limits should be set at the web server/gateway; oversized request headers can be rejected per HTTP policy (e.g., `431 Request Header Fields Too Large`).

### 10.3. HTTP/2 and Header Names

In HTTP/2, **field names are transmitted in lowercase** per protocol, such as `authorization`; HTTP/1.1 may use `Authorization`. Handlers should not depend on the casing of **header names**.

However, **the credential value after `Bearer` is a character-sensitive secret**. Gateway normalization of header names does not allow the gateway to arbitrarily alter the token string.

## 11. API Gateways, Reverse Proxies, and Trust Boundaries

In microservices, requests may pass through:

```text
Browser / Client
    |
    v
CDN / Load Balancer
    |
    v
API Gateway / Auth Middleware
    |
    v
Orders API
    |
    v
Authorization Server (introspection)
```

**The issue is not just whether the header is forwarded**, but **which component actually verifies the token and which components are allowed to trust the result**.

### 11.1. Common Risks

| Situation | Risk | Mitigation |
|---|---|---|
| Proxy does not forward `Authorization` | API sees request as unauthenticated | Configure controlled forwarding; end-to-end testing |
| Proxy/gateway logs all headers | Bearer token leaked in logs and tracing | Redact `Authorization`/credentials at all layers |
| Gateway allows client to inject `X-User-Id` | Client spoofs principal | Strip internal headers from ingress; only trusted gateway generates them |
| Backend accessible directly bypassing gateway | Bypasses token verification | Network/service authentication controls or backend self-verification |
| Gateway introspects token but downstream trusts unsigned/unprotected headers | Identity/permission spoofing | mTLS, signed internal tokens, or clear trust channel; do not accept from public ingress |
| Gateway shares introspection cache across APIs | Cross-context reuse of permissions/audience | Bind cache to AS/issuer and Resource Server/policy |
| Duplicate headers merged by proxy | Request ambiguity/auth bypass | Reject or normalize with consistent rules |
| Mesh/gateway forwards token to wrong destination | Token leaked or used at wrong API | Audience enforcement and destination allowlist |

### 11.2. Can a Gateway Verify on Behalf of the Backend?

Yes, **if the architecture designs strict trust boundaries**:

1. The gateway verifies the token and audience/scope per approved policy.
2. Clients cannot access the backend directly outside the gateway.
3. The identity context passed from gateway to backend is protected and cannot be spoofed by clients.
4. The backend still performs **object-level authorization** appropriate to the data.
5. When adding new endpoints, scopes, or audiences, gateway/backend policies are updated together.

If these conditions are not met, downstream services must verify tokens themselves or verify results with trusted-source proof, rather than trusting arbitrary `X-Auth-User`/`X-Scope` headers.

## 12. Bearer Header and Audience/Scope: Two Different Questions

Suppose the AS issues an opaque token:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "operations-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

A client can send the exact same Bearer header string to multiple APIs, yet:

| Target API | Header | Required check | Result |
|---|---|---|---|
| Orders API | `Bearer AT1` | `aud=orders-api` and `orders:read` | Allowed if data permissions suffice |
| Payments API | `Bearer AT1` | `aud=payments-api` | Rejected for wrong audience |
| Orders API write endpoint | `Bearer AT1` | `orders:write` | Rejected for missing scope |
| Orders API, another tenant's order | `Bearer AT1` | Object/tenant permission | Rejected despite matching scope |
| Orders API after revocation | `Bearer AT1` | Current `active` | Rejected after cache expiry/invalidation |

**An identical header does not give requests the same permissions.** Authorization is tied to **the verified token + target resource + endpoint + accessed object**.

### 12.1. Do Not Blindly Forward Bearer Tokens Between Microservices

A backend receives a Bearer token intended for `frontend-api`, and then needs to call `payments-api`. It should not blindly forward the same token when the audience does not include `payments-api`. If the AS and architecture support it, **token exchange** per RFC 8693 or a delegation/on-behalf-of model can be used to obtain a new token for the right audience and allowed scope.

**Token exchange does not automatically grant extra privileges**: the AS must still verify subject/actor, client, resource, and scope.

## 13. Introspection Caching and Its Impact on the Authorization Header

Each client request may carry the same bearer token until the token expires. With opaque tokens, the RS can cache `active:true` results with metadata to reduce introspection latency.

For example, the AS returns:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

A positive cache TTL can be bounded:

```text
cache_ttl = min(policy_cache_ttl, max(0, token_exp - now))
```

Suppose the cache policy is 15 seconds while the token only has 4 seconds left: do not continue using positive cache past the token's expiration mark.

### 13.1. Revocation Does Not Automatically Remove Headers Sent by Clients

When the AS revokes a token, a client or attacker **can still send**:

```http
Authorization: Bearer AT1
```

but the AS may return `active:false` for new introspection calls. If the RS has cached `active:true` within TTL, the token **may still be accepted during the delay window**. Therefore, reasonable TTLs, invalidation when needed, or fresh checks on sensitive operations are required.

### 13.2. Cache Keys and Token Leakage

Do not put the raw bearer token into cache keys that easily appear in dashboards, tracing, or logs. An **HMAC/fingerprint** can be used as the cache key, bound to the **issuer/AS and Resource Server/policy** to prevent cross-context reuse.

Cache entries must not outlive token expiration, must not auto-extend during AS outages, and must not use stale scope/audience data after a new trusted `active:false` result.

### 13.3. When Introspection Is Unavailable

- If there is an **unexpired positive cache entry** allowed by policy, the RS may use the previously verified result within TTL.
- If there is no valid cache, **fail closed** and return a service error per contract.
- **Do not** accept a token just because the Bearer header is syntactically valid.
- **Do not** treat a timeout as proof that the token was revoked.
- Timeouts, retry/backoff, and circuit breakers are needed so an AS outage does not cause gateways to trigger a retry storm.

## 14. Sender-Constrained Tokens: Not Every Access Token Uses Bearer

Pure Bearer tokens carry replay risk if the string is copied. OAuth 2.0 supports **sender-constrained access token** mechanisms in certain profiles.

### 14.1. DPoP

With DPoP (RFC 9449), a client can be issued an access token bound to a public key. The API receives:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
```

The API must verify the proof (signature/key, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if present), the token's key binding, and audience/scope/expiry. **Do not downgrade a DPoP token to `Authorization: Bearer ...`** just because token introspection reports `active:true`.

### 14.2. mTLS-Bound Access Tokens

With mTLS certificate-bound access tokens (RFC 8705), the access token may still be presented via:

```http
Authorization: Bearer <certificate-bound-access-token>
```

but the Resource Server must verify that the **client's certificate** matches the binding confirmed by the AS. Thus, **`token_type=Bearer` does not always mean "no sender constraint."** Consider `cnf`/profile metadata and evidence from the current connection.

### 14.3. Do Not Infer Mechanism from Opaque/JWT Format

Both opaque tokens and JWTs can be bearer; both can also participate in a sender-constrained model. The **AS–RS contract and verified token metadata** determine allowed mechanisms, not dot counts or token length.

## 15. Storing and Logging the Authorization Header Safely

### 15.1. Stopping Leaks at Every Layer

Common places that expose bearer tokens:

- HTTP access logs of reverse proxies, gateways, or sidecars.
- Application logs recording full request headers.
- Distributed tracing and APM automatically capturing headers.
- Debug dumps, exceptions, and crash reports.
- Customer support tools collecting HAR/network traces.
- Browser extensions, XSS, or malware stealing tokens on the frontend.
- Process arguments, shell history, or notebooks using real tokens.

Policy should require: **strip or mask `Authorization` and form field `token` before logging**, restrict telemetry viewing permissions, set audit data TTLs, and have incident revocation procedures. Masking at one layer is not enough if other layers still keep the raw header.

### 15.2. Do Not Log Raw Tokens for "Easy Debugging"

Wrong:

```text
INFO request Authorization: Bearer AT1-opaque-secret
```

Better:

```text
INFO request_id=abc123 auth_scheme=Bearer
     token_fingerprint=<non-reversible-server-side-HMAC>
     introspection_active=true audience_match=true scope_match=true
```

**Fingerprint/HMAC** is not a reason to publish all user metadata; read permissions and retention still need limits. Never log `client_secret` or raw refresh tokens at any layer.

### 15.3. Preventing Request/Header Injection

Modern HTTP servers, gateways, and frameworks validate header structure, yet applications must also avoid:

- Interpolating header values directly into unsanitized logs/templates/HTTP responses.
- Accepting CR/LF control characters in client-supplied header strings.
- Merging multiple credentials into one without defined rules.
- Hand-rolling parsers based on commas, dots, or unchecked `split(" ")`.

The safe way is to use a tested HTTP parser, **bound sizes**, detect duplicate credentials, and pass the raw token only to the protected verification function.

## 16. Resource Server Pseudocode: From Header to Decision

The pseudocode below shows how an API uses the Bearer header alongside introspection. This is **not production code**; real implementations must handle TLS, AS authentication, token grammar, retry/cache, sender constraints, and business authorization checks.

```text
authorize_orders_get(request, order_id):
    header_values = get_all_authorization_headers(request)
    if count(header_values) != 1:
        return HTTP_401_OR_INVALID_REQUEST

    token = parse_single_bearer_credential(header_values[0])
    if token invalid:
        return HTTP_401_OR_INVALID_REQUEST

    verified = introspect_or_use_valid_cache(
        token,
        configured_trusted_authorization_server,
        orders_api_introspection_credentials,
        context="orders-api"
    )

    if verified.service_failure:
        return HTTP_503
    if verified.introspection_caller_auth_failed:
        audit_internal_credentials_error()
        return HTTP_503
    if verified.http_status != 200 or invalid_json(verified.body):
        return HTTP_503

    metadata = verified.body
    if type(metadata.active) != BOOLEAN:
        return HTTP_503
    if metadata.active == false:
        return HTTP_401_INVALID_TOKEN

    if not audience_matches(metadata.aud, "orders-api"):
        return HTTP_401_INVALID_TOKEN
    if not allowed_token_type_and_sender_binding(metadata, request):
        return HTTP_401_INVALID_TOKEN
    if not token_within_time_policy(metadata):
        return HTTP_401_INVALID_TOKEN
    if not scope_set(metadata.scope).contains_exact("orders:read"):
        return HTTP_403_INSUFFICIENT_SCOPE
    if not principal_can_read_order(metadata.sub, order_id):
        return HTTP_403_OR_404_AS_POLICY

    return ALLOW
```

Invariants to maintain:

1. `Authorization` **has exactly one allowed credential**, not ambiguous with tokens from query/body.
2. Valid header syntax **does not** skip introspection.
3. `active:true` **does not** skip scope/audience/expiry/data permissions.
4. Sender-constrained tokens must have **proof on the current request**.
5. AS failures do not cause the API to **automatically allow** requests.

## 17. Real-World Scenario: Orders API Behind a Gateway

A platform has `Orders Portal`, `Orders API`, and `Payments API`. The AS issues an opaque access token for Orders Portal:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Portal sends:

```http
GET /orders/123 HTTP/1.1
Host: gateway.example.test
Authorization: Bearer AT-opaque-orders
```

The gateway receives the header and forwards it to Orders API per configured route. Depending on the architecture, the gateway may introspect and pass a protected identity context, or the backend may introspect itself. Both models must ensure **the verification step cannot be bypassed**.

| Situation | Header from client | Actual condition | Correct result |
|---|---|---|---|
| Read order in allowed tenant | Bearer AT-Orders | `active:true`, right aud/scope, right tenant | Allow |
| Write order | Same Bearer AT-Orders | Missing `orders:write` | 403 / `insufficient_scope` |
| Call Payments API | Same Bearer AT-Orders | Wrong `aud=payments-api` | Reject token |
| Read another tenant's order | Same Bearer AT-Orders | Missing object-level permission | Reject |
| Token was revoked | Same Bearer AT-Orders | Fresh introspection `active:false` | 401 / `invalid_token` |
| Gateway logs raw `Authorization` | Header has raw token | Bearer credential leak | Plug log leak and handle token incident |
| Proxy strips header | No Authorization at backend | Missing credential after forward | Reject or fix config; do not silently pass |
| AS timeout, cache expired | Syntactically valid Bearer | Cannot verify | Fail closed, service error |
| Client sends two `Authorization` headers | Ambiguous credential | May cause HTTP parser disagreement | Reject per policy |

**Lesson from the scenario:** `Authorization: Bearer ...` is how the token is **carried over HTTP**, not proof that the token was **granted the right permissions**. Security depends on the entire chain: gateway → RS → AS → policy.

## 18. Testing the Authorization Header and Error Handling

A test suite should cover **syntax**, **token logic**, **intermediary layers**, and **fault tolerance**.

| Test case | Request or state | Expectation |
|---|---|---|
| Valid Bearer header | `Authorization: Bearer AT1` | Passes parsing, proceeds to introspection |
| Lowercase scheme | `authorization: bearer AT1` | Parser supports HTTP rules |
| Case-different token | `ATx` and `atx` | Do not convert to the same token |
| Missing header | API requires access token | Appropriate 401/Bearer challenge |
| Header with scheme only | `Authorization: Bearer` | Reject |
| Token in quotes | `Authorization: Bearer "AT1"` | Reject invalid syntax |
| Two Authorization headers | Request with two credentials | Reject/invalid request safely |
| Header with comma/merged tokens | `Bearer A, Bearer B` | Do not pick arbitrarily |
| API receives Basic | `Authorization: Basic ...` | Do not treat Basic credential as Bearer |
| Query/body token alongside Bearer header | One token sent multiple ways | Reject/invalid request per policy |
| Opaque token without dots | Token can still be valid | Do not force token into JWT format |
| Token modified by one character | No longer right secret | Introspection inactive/invalid |
| Expired token | `exp <= now` | 401 / invalid_token when appropriate |
| Revoked token | AS returns `active:false` | 401 / invalid_token |
| HTTP 200 introspection, `active:false` | Valid response but inactive token | Do not allow |
| Missing scope | Active, right audience, missing `orders:write` | 403 / insufficient_scope |
| Wrong audience | Active, right scope, `aud=payments-api` | Reject |
| Wrong tenant/object | Active and right scope | Reject per business data |
| Wrong RS introspection credential | AS returns HTTP 401 at introspection | Internal error; do not conclude user token revoked |
| AS timeout/5xx | No unexpired positive cache | Fail closed, service error |
| Stale cache after revocation | Old positive entry within TTL | Measure lag; do not exceed TTL/invalidation policy |
| Gateway strips Authorization | Backend sees no token | Do not allow |
| Bypass gateway | Direct request to backend | Blocked or backend self-verifies |
| CORS preflight | Browser sends OPTIONS before GET | Handle preflight per policy, do not require business bearer |
| Log redaction | Request with real token | Raw token does not appear in logs/tracing |
| DPoP token used as Bearer | Token needs proof but request lacks it | Reject, do not downgrade |
| mTLS-bound token wrong cert | Bearer header has active token | Reject due to sender binding |

Tests should run over both **HTTP/1.1 and HTTP/2**, through actual gateways, load balancers, API middleware, and multi-instance ASs. Isolated parser unit tests cannot catch all forwarding/redaction/header-merging bugs in a distributed system.

## 19. Misconceptions to Avoid

**"The Authorization header automatically encrypts the token."** False. The header only carries the credential; TLS and protections at each component keep it secret.

**"Bearer means JWT."** False. Opaque tokens and JWT access tokens can both be used under the Bearer scheme.

**"Only three-part dot-separated tokens are valid."** False. Opaque access tokens do not need JWT structure; follow the AS's issuance/verification mechanism.

**"Sending the right header means the API must allow it."** False. The API still needs to check `active`, audience, scope, lifetime, sender constraints, and object permissions.

**"`Authorization` and `WWW-Authenticate` are the same header."** False. `Authorization` is sent by the client; `WWW-Authenticate` is the challenge returned by the server.

**"The Resource Server uses the user's Bearer token to authenticate itself to introspection."** False in the standard model: the RS has its own credentials, and the token to check goes in the `token` form body.

**"Sending tokens in URLs is also secure because HTTPS is used."** Insufficient. URLs can appear in logs, history, monitoring, and referers; prefer headers.

**"If CORS is right, the request is authorized."** False. CORS controls browser-side response reading, not OAuth authentication/authorization.

**"If the gateway received the header, the backend can trust any `X-User-Id`."** False. Internal headers must be protected and cannot be spoofable by clients.

**"Once a token is revoked, the header disappears."** False. Clients may keep sending the token, but the AS/RS must reject it when the state is no longer valid.

**"On AS timeout, accepting a well-formed Bearer token is enough."** False. Without trusted verification or valid unexpired cache, fail closed.

**"`token_type=Bearer` means no mTLS check is needed."** Not always true. Tokens can be certificate-bound per profile; the RS must apply the proper sender binding.

**"We can switch DPoP to Bearer for easier debugging."** False. Dropping the proof weakens anti-replay/token-theft protections.

## 20. Authorization Header Implementation Checklist

1. **Client sends token in the right place:** `Authorization: Bearer <access-token>` over HTTPS to the authorized Resource Server.
2. **Do not use ID tokens or refresh tokens to call APIs** instead of access tokens.
3. **Keep the credential intact:** do not lowercase, truncate, re-encode, or parse opaque tokens as JWTs.
4. **Strict header parser:** accept exactly one credential, verify scheme and syntax, handle duplicate/merged headers safely.
5. **Bound request/header sizes** and reject control characters/invalid formats.
6. **Trusted issuer/introspection endpoint:** do not take token-checking endpoints from arbitrary client data.
7. **Separate Resource Server credentials:** introspection is authenticated separately by the AS, with the looked-up token sent in the form body per RFC 7662.
8. **Check `active` strictly as boolean** and handle `active:false` before granting access.
9. **Check audience, scope, expiry, and sender constraints** per API policy.
10. **Check specific data/tenant permissions** after the token passes security checks.
11. **Distinguish 401/403/503** and return `WWW-Authenticate`/`invalid_token`/`insufficient_scope` in the right context.
12. **Keep raw bearer tokens out of URLs, logs, traces, exceptions, or telemetry**; have redaction at every layer.
13. **Clear trust boundaries between gateway and backend**, preventing bypass and spoofed internal headers.
14. **Proper CORS for browser requests**, without using CORS in place of authentication/authorization.
15. **Introspection cache with bounded TTL** per `exp`/policy; handle revocation and invalidation.
16. **Fail closed on AS errors** without unexpired positive cache; set timeouts, retry/backoff.
17. **Support sender-constrained tokens per profile**, avoiding downgrading DPoP or skipping mTLS checks.
18. **End-to-end testing** across HTTP/1.1, HTTP/2, gateway, proxy, auth middleware, and invalid token cases.

## 21. Conclusion

The **Authorization header** is the standard way for a client to present a **Bearer access token** to a Resource Server per RFC 6750. With an **opaque access token**, the header carries an unpredictable credential string that **does not directly carry proof of scope, audience, or validity state**. The Resource Server must verify the token via AS introspection or an equivalent trusted mechanism, then enforce permissions by endpoint, object, and tenant.

Security depends on **correct header syntax, TLS, keeping the token secret, distinguishing credential usage directions, checking `active`/audience/scope/expiration, handling `WWW-Authenticate`/401/403 accurately, securing gateways/proxies, managing caching/revocation, and failing closed**. When the system uses DPoP or mTLS-bound tokens, it must also verify the corresponding proof of possession rather than treating every credential as a pure Bearer token.

**Standard reference documents:** RFC 6749 (OAuth 2.0 Authorization Framework), **RFC 6750 (OAuth 2.0 Bearer Token Usage)**, RFC 7009 (Token Revocation), **RFC 7662 (Token Introspection)**, RFC 8414 (Authorization Server Metadata), RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens), RFC 8693 (OAuth 2.0 Token Exchange), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), and RFC 9110 (HTTP Semantics).
