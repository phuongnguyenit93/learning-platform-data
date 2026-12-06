# Checking for Empty Tokens

In a **Resource Server** (RS) protecting an API with OAuth 2.0, a simple but mandatory check is determining whether the request **has an access token to verify**. A client may omit the `Authorization` header, send `Authorization: Bearer` with an empty value, send only spaces, or let a programming bug turn the token into the string `null` or `undefined`. If the RS ignores the missing/empty situation and continues processing, the authorization mechanism may be bypassed or verification may cause unnecessary errors.

This lesson belongs to the **Token validation** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, with the topic **Checking for Empty Tokens**. The goal is to design an input validation layer for access tokens before using **introspection** for opaque tokens; to distinguish between a missing token and an invalid token, return appropriate HTTP errors, protect scope/audience, and handle caching, revocation, and Authorization Server (AS) availability.

**Distinguish right from the start:**

- An **Opaque token** is a token that is *not self-describing to the RS*. A valid opaque access token typically has a **non-empty** value and needs to be verified via the AS or an equivalent trusted mechanism.
- An **Empty token** means **there is no access token value to verify**: missing header, empty credential part, or containing only whitespace. This is an input error, not an access token format.
- A **Token with a value that is invalid** is a different case: for example, `Bearer abc123` contains a non-empty string, but the AS does not recognize it, the token has expired, been revoked, or is not intended for this API.

> **Core principle:** For endpoints requiring authentication, **without a valid access token, no authorization is granted**. Block empty tokens right at the boundary, **before calling introspection, before cache lookup, and before executing business logic**.

## 1. What states does an "Empty token" include?

From an HTTP and application perspective, the following inputs must be distinguished:

| Request input | Classification | Handling approach |
|---|---|---|
| No `Authorization` header | **Missing token** | Cannot authenticate; require the client to provide a bearer credential |
| `Authorization: Bearer` | **Missing credential part** | Do not call the AS; reject at the parser layer |
| `Authorization: Bearer   ` | **Empty/whitespace-only credential** | Do not treat as an opaque token; reject |
| `Authorization: ` | **Empty header** | No valid credential; reject |
| `Authorization: Basic abc` | **Scheme not accepted by the endpoint** | Do not interpret `abc` as a Bearer token |
| `Authorization: Bearer abc123` | **Has token value** | Check syntax, then verify the token |
| `Authorization: Bearer null` | **Literal string `null`** | Not empty syntactically; must be handled per contract, usually invalid upon verification |
| `Authorization: Bearer undefined` | **Literal string `undefined`** | Not empty syntactically; do not infer into access rights |
| Multiple `Authorization` headers or multiple token transport methods | **Ambiguous/invalid per policy** | Reject instead of arbitrarily picking one value |

The two cases `Bearer null` and `Bearer undefined` often appear because the client interpolates an uninitialized value. They **differ from an empty token**: the string already has characters. One should not assert that every string containing the word "null" definitely cannot be an opaque token under the standard; the AS/issuance contract remains the authoritative source determining token status. In an application with a contract that defines explicit placeholder values, client bugs can be proactively detected, but must not be turned into anonymous access on a protected endpoint.

### Why separate classification is needed?

Different handling helps the RS and client detect the exact error:

- **Missing token:** the client has not attached a bearer credential; it may need to obtain an access token or configure middleware.
- **Empty token:** the client intended to send the header but had no value; usually an integration or application state bug.
- **Invalid token:** there is a value to verify, but it fails criteria from the AS or RS.
- **AS unavailable:** the RS has no conclusion about the token yet; it cannot be turned into an "empty token" or a "revoked token".

Separating these cases helps avoid useless introspection calls with empty strings, reduces load on the AS, and does not hide programming bugs.

## 2. Position of the check in the Resource Server pipeline

The Resource Server should check the presence and structure of the bearer credential at the **entry point** of every endpoint requiring an OAuth access token.

```mermaid
flowchart TD
    A["Client gọi endpoint được bảo vệ"] --> B{"Có đúng một nguồn Bearer credential?"}
    B -- "Không có" --> X["401 + WWW-Authenticate: Bearer"]
    B -- "Mơ hồ/sai định dạng" --> Y["Từ chối malformed request"]
    B -- "Có" --> C{"Token rỗng hoặc chỉ whitespace?"}
    C -- "Có" --> Y
    C -- "Không" --> D{"Cú pháp token được chấp nhận?"}
    D -- "Không" --> Y
    D -- "Có" --> E["Kiểm tra cache/AS introspection"]
    E --> F{"Token hoạt động trong ngữ cảnh tin cậy?"}
    F -- "Không" --> Z["Từ chối token"]
    F -- "Có" --> G["Kiểm tra issuer, audience, scope, thời hạn"]
    G --> H["Kiểm tra quyền trên tài nguyên cụ thể"]
    H --> I["Cho phép hoặc từ chối theo chính sách"]
```

**Order matters greatly.** Do not compute a cache key, send the token to the AS, or query order data when the credential has not been validly parsed. In particular, empty token cases must be terminated **before introspection** to avoid sending unnecessary requests and avoid errors when AS-side code receives an empty token.

### Two boundaries to remember

1. **Input validation** checks whether the request contains a credential with sufficient structure to begin verification. It cannot prove that the string is a token issued by the AS.
2. **Token validation and authorization** verify the token from a trusted source and then check audience, scope, tenant, principal, and business permissions.

A random string with valid syntax is only **allowed to proceed to step 2**; it must not yet be used to access resources.

## 3. Bearer syntax and common empty forms

According to **RFC 6750**, the most common way to transmit a bearer access token is:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Q7rN4aWz1...
Accept: application/json
```

The `Bearer` part is the **authentication scheme**. Schemes in HTTP are matched case-insensitively. Therefore, both `Bearer` and `bearer` should be recognized by the HTTP auth parser according to the standard; do not use case-sensitive matching that causes valid tokens to be rejected unnecessarily.

The value behind it is the bearer credential. RFC 6750 describes the `b64token` syntax, allowing alphanumeric characters, `-`, `.`, `_`, `~`, `+`, `/`, and trailing `=` signs according to the rules. The name `b64token` **does not require the RS to base64-decode the token**, and an opaque token does not necessarily have three segments like a JWT.

### A set of requests to analyze

**A. Missing header:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
```

No credential. For endpoints requiring OAuth, the RS must not set an anonymous principal on its own and return protected data.

**B. Scheme present but credential omitted:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer
```

The header carries no token to verify; handle locally as a malformed credential. Do not send an empty string to introspection.

**C. Only whitespace after scheme:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer   
```

Some proxies/frameworks may **normalize trailing whitespace**, leaving the application seeing only `Bearer`. Both situations must be rejected because there is no credential.

**D. Wrong scheme:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Basic dGVzdA==
```

If the endpoint requires Bearer, the RS must not interpret the Basic value as an opaque access token.

**E. Credential present:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: bearer opq_Q7rN4aWz1...
```

Has a token value; the parser needs to check syntax and pass it to the verification step. **Do not conclude it is valid just because it is non-empty.**

### Do not use "header present means logged in" logic

This condition is **wrong**:

```text
if request.headers["Authorization"] exists:
    allow_access()
```

Even `Authorization: Bearer` satisfies the "header exists" condition, yet **has no token**.

The following is still **insufficient**:

```text
token = extract_after_bearer(request)
if token is not empty:
    allow_access()
```

It only checks non-emptiness, without verifying validity, issuer, audience, scope, and business permissions. More accurately, a non-empty result only means **allowed to continue the verification process**.

## 4. How to design a parser for missing or empty tokens

The parser step should produce clear outcomes, for example:

- `MISSING_CREDENTIAL`: the request did not send a credential.
- `EMPTY_CREDENTIAL`: the header has the Bearer scheme, but the token part is empty.
- `MALFORMED_CREDENTIAL`: invalid header or token syntax, or multiple ambiguous sources.
- `PRESENT_CREDENTIAL(token)`: a token is present and has passed the initial syntax check.

The pseudocode below illustrates a parser at the HTTP layer, **independent of any specific framework**:

```text
parse_bearer_credential(request):
    values = get_all_authorization_header_values(request)

    if values.count == 0:
        return MISSING_CREDENTIAL

    if values.count != 1:
        return MALFORMED_CREDENTIAL

    value = values[0]

    if value is null or value is empty after HTTP-header normalization:
        return EMPTY_CREDENTIAL

    if not has_http_auth_scheme(value, "Bearer"):
        return MALFORMED_CREDENTIAL

    token = read_bearer_credentials_according_to_http_grammar(value)

    if token is absent or token contains only whitespace:
        return EMPTY_CREDENTIAL

    if token contains internal whitespace, control chars,
       illegal token characters or exceeds the configured header limit:
        return MALFORMED_CREDENTIAL

    if request also uses another bearer-token transport mechanism:
        return MALFORMED_CREDENTIAL

    return PRESENT_CREDENTIAL(token)
```

**Some technical notes:**

1. **Read the exact HTTP data provided by the framework.** Frameworks/proxies may merge multiple headers, strip leading/trailing whitespace, or drop invalid headers before application code runs. Define the policy right at the ingress/gateway and test end-to-end across the entire request path.
2. **Do not accept empty credentials** produced by `split(" ")`. For example, `"Bearer "` can yield an empty second element.
3. **Do not simplify with `startsWith("Bearer")`**: the string `BearerXYZ` does not have a valid Bearer scheme with a separator.
4. **Do not allow tokens with internal whitespace** or control characters to pass through as a single token.
5. **Do not add prefixes, decode the token, or modify characters** in the token. The credential is a value that must be preserved intact for AS verification; improper normalization can alter the token.
6. **Limit header size per system.** The threshold must allow valid tokens, including systems supporting relatively long JWTs, while blocking oversized requests that waste resources. OAuth does not mandate a fixed byte limit applicable to all implementations.
7. **Reject multiple conflicting credential sources.** Under RFC 6750, clients should not use more than one bearer-token transport method in the same request; do not fall back to query/body if the header is wrong.

### Pure TypeScript example for the parser layer

This is a minimal example taking `Authorization` values already read by the HTTP server/gateway, excluding introspection or authorization steps. It is useful for illustrating how not to confuse an empty token with a token that has a value.

```typescript
type ParseResult =
  | { kind: "missing" }
  | { kind: "empty" }
  | { kind: "malformed" }
  | { kind: "present"; token: string };

function parseBearerHeaders(values: string[]): ParseResult {
  if (values.length === 0) return { kind: "missing" };
  if (values.length !== 1) return { kind: "malformed" };

  const value = values[0];
  if (value.length === 0) return { kind: "empty" };

  // HTTP authentication scheme is case-insensitive.
  // This regex expects one or more SP after "Bearer" when a token exists.
  const match = /^Bearer(?: +(.+))?$/i.exec(value);
  if (!match) return { kind: "malformed" };

  const token = match[1] ?? "";
  if (token.length === 0 || token.trim().length === 0) {
    return { kind: "empty" };
  }

  // RFC 6750 b64token syntax. No embedded whitespace.
  const bearerSyntax = /^[A-Za-z0-9\-._~+/]+={0,}$/;
  if (!bearerSyntax.test(token)) return { kind: "malformed" };

  return { kind: "present", token };
}
```

**Limitations of the example:** The function above assumes the HTTP layer has already split headers properly, which might have been rejected or normalized by the HTTP parser beforehand; it does not yet detect all multi-source token cases or enforce product-defined length limits. When integrating with Express, Spring Security, ASP.NET, or a gateway, use a **standard, battle-tested authentication parser** instead of replacing all HTTP auth handling with this snippet.

Quick verification examples:

| Input passed to `parseBearerHeaders` | Expected result |
|---|---|
| `[]` | `missing` |
| `[""]` | `empty` |
| `["Bearer"]` | `empty` |
| `["Bearer   "]` | `empty` |
| `["Bearer abc123"]` | `present` |
| `["bearer abc123"]` | `present` |
| `["Basic abc123"]` | `malformed` |
| `["Bearer one two"]` | `malformed` |
| `["Bearer abc123", "Bearer xyz"]` | `malformed` |

A `present` result **is not `active: true`**; the token must still be verified.

## 5. How to return HTTP status and Bearer challenge?

According to RFC 6750, a Resource Server uses **`WWW-Authenticate: Bearer`** to indicate the authentication mechanism when denying access. Distinguish between **no token** and a **request carrying a malformed credential**.

### No authentication credentials

For example, the client sends no header:

```http
GET /orders HTTP/1.1
Host: api.example.com
```

Usually an appropriate response is:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store

{"error":"authentication_required"}
```

When a request **contains no authentication information at all**, RFC 6750 recommends not attaching detailed `error` information to the Bearer challenge. The JSON content in the example is an API convention, not a mandatory OAuth body.

### Empty credential or malformed request

For example, `Authorization: Bearer` without a token. This is a **malformed request** rather than an active token lacking permissions. An API may apply:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Cache-Control: no-store

{"error":"invalid_request"}
```

RFC 6750 describes `invalid_request` for requests missing required parameters, invalid syntax, multiple methods of carrying the access token, and equivalent situations; **HTTP 400** is the commonly used code. In practice, frameworks may also normalize an empty Bearer case to **missing credential** and return **401** with a challenge. What matters is **consistent rejection, no introspection call, and no business logic execution**; the API design must publish clear error code choices.

### Token present but verified as invalid

When the client sends a non-empty token, but the AS/RS determines the token has expired, been revoked, or cannot be accepted:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store

{"error":"invalid_token"}
```

This case must be **distinguished** from network errors or credential errors between the RS and AS; an AS timeout does not prove the client's access token is invalid.

### Valid token but insufficient permissions

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store

{"error":"insufficient_scope"}
```

**401** means there is no valid credential for the resource; **403** can be used when a valid token is present but permissions are insufficient. Per-record permissions may use 403 or 404 depending on policies to avoid leaking resource existence.

| Situation | Typical suitable HTTP code | `WWW-Authenticate` |
|---|---|---|
| No bearer credential | `401` | Bearer challenge; usually without `error` |
| Bearer scheme present but empty/malformed token | `400 invalid_request` or 401 if treated as missing credential by parser/framework | Challenge per API policy |
| Token has value but is invalid | `401 invalid_token` | Bearer challenge with appropriate error |
| Valid token but missing scope | `403 insufficient_scope` | Bearer challenge indicating required scope |
| AS/introspection failure, cache expired | `503` or appropriate service error | Do not mistakenly report `invalid_token` to the user |

Do not let error descriptions leak raw tokens, unnecessary internal IDs, account info, or introspection credentials.

## 6. For opaque tokens: call introspection only after non-empty check

When the parser returns `PRESENT_CREDENTIAL(token)`, the RS can proceed to the opaque token verification step. Illustrative introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_Q7rN4aWz1...&token_type_hint=access_token
```

The AS authenticates and authorizes the querying RS. An example response:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**RFC 7662** requires the `active` field; other metadata such as `aud`, `scope`, `exp`, `sub` are optional depending on AS policy and the contract with the RS. Therefore, `active: true` **is not sufficient** to allow access to all resources.

### Do not call introspection with an empty `token=`

A request such as:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=
```

cannot prove there is a valid access token to evaluate. The AS may treat this as a request failing required/valid parameters and return an error per contract. **The RS should block at the boundary** instead of relying on specific AS behavior with empty strings. Nor should `token_type_hint=access_token` be interpreted as proof that the token exists.

A similar issue is an **empty cache key**. If an implementation constructs a cache key from the token string while forgetting input validation, multiple requests missing a token could share the same `""` key; this bug could cause miswrites or reading back wrong state. A safe verification flow **does not perform cache lookups for empty credentials**.

### After introspection, what does the Resource Server check?

1. `active` must be **boolean true**. Values like `"true"` or `1` are not sufficient.
2. The result source must be the trusted AS configured over TLS; the RS has appropriate introspection credentials/authorization.
3. Issuer/tenant if applicable must belong to a trusted domain; do not use results from another AS.
4. Audience `aud` must allow the **current API**; a token for the Billing API must not be used for the Orders API.
5. Scope `scope` must satisfy the exact endpoint requirement, e.g., `orders:read` for `GET /orders/{id}`.
6. The token must meet expiration and time constraints per contract.
7. The principal or client must have permission on the **specific business object**, e.g., the order owner or someone it is shared with.

If a required field for the authorization decision is missing, the RS must not supply a permissive default on its own. There must be equivalent evidence from a trusted source or else reject.

## 7. Distinguish empty tokens from Authorization Server verification errors

An empty token is an **input** issue; an introspection error is a **verification dependency** issue. Mixing the two layers corrupts business logic and makes the system hard to diagnose.

| Case | Does RS have a non-empty token? | Is there a trusted AS result? | Decision |
|---|---:|---:|---|
| No Bearer header | No | No need to call AS | 401, require authentication |
| `Bearer` without credential | No | No need to call AS | Reject malformed/empty |
| `Bearer abc123`, AS returns `active: false` | Yes | Yes: token inactive | 401 invalid_token |
| `Bearer abc123`, AS returns `active: true` | Yes | Yes: active status | Continue checking audience/scope/ACL |
| `Bearer abc123`, AS timeout | Yes | No fresh status | Fail closed if no valid unexpired cache |
| `Bearer abc123`, AS returns HTTP 401 to RS | Yes | No: wrong RS–AS credentials | Do not authorize, report configuration/dependency error |
| `Bearer abc123`, cache TTL expired, AS returns 5xx | Yes | No longer valid verification evidence | Do not authorize, return appropriate service error |

The **fail closed** principle here means **do not perform the protected action if valid evidence is lacking**. It does not mean every AS failure must return `invalid_token`. Using appropriate error codes prevents users from being asked to log in again simply because the AS is temporarily overloaded.

### Do not fix AS errors by creating a "guest" principal

A faulty handling pattern:

```text
try:
    auth = introspect(token)
except NetworkError:
    auth = {"active": true, "sub": "guest"}
```

This snippet turns an infrastructure failure into access rights, which is especially dangerous if business code does not properly distinguish guest permissions. For public endpoints supporting anonymous access, a **dedicated public branch** is needed, not a silent fallback after verification failure of a bearer credential on a protected endpoint.

## 8. Caching, TTL, and revocation: what non-empty checks do not solve

Empty token checks **block bad input**, yet a non-empty token can still expire or be revoked. When an RS caches an `active: true` introspection result, a revocation that just happened at the AS may not be seen immediately by the RS.

Example:

```text
10:00:00  RS introspect token T -> active: true, cache 30 giây
10:00:08  AS thu hồi token T
10:00:20  RS có thể tiếp tục dùng kết quả cache còn hạn
10:00:30  Cache hết TTL
10:00:31  RS introspect lại -> active: false
```

Here the revocation detection delay can be around **23 seconds**, not counting multi-region AS replication. Non-empty token checks **have no effect** on this delay; that is the responsibility of cache design and status verification mechanisms.

### Safe caching principles

- **Do not cache or look up cache for empty tokens.** The parser must reject before any lookup operation.
- **Context-correct cache keys:** distinguish AS/issuer, tenant, RS/caller, and parameters affecting the introspection decision. A fingerprint/HMAC of the token can be used to avoid storing the raw value in logs/metrics.
- **Bound positive TTL:** when `exp` is available, do not use cached metadata past token expiration. For example, `TTL = max(0, min(TTL_policy, exp - now))` after applying an appropriate time margin.
- **Intentional negative caching:** `active: false` results can be cached very briefly; **do not cache timeouts, 5xx errors, or wrong RS–AS credentials as negative status**.
- **Consider revocation:** long TTLs create an acceptance window for revoked tokens; use low TTLs or reliable invalidation if fast revocation is required.
- **Do not serve stale by default on AS failure:** when cache TTL expires, the RS has no fresh evidence; only serve stale if there is an explicit risk-accepted policy.
- **Do not cache per-record permissions with the token:** ownership and ACLs require data policies independent of token state.

If the system has multiple Resource Servers, the introspection result of a token meant for the Orders API does not grant access to the Billing API. Shared caches must bind the appropriate audience and caller context.

## 9. How browsers, frontends, and proxies commonly produce empty tokens?

Many bugs originate **before the request reaches the RS**:

### 9.1. Client fetches token asynchronously

The app loads the token from cache/session while the request has already been sent:

```javascript
// Ví dụ sai: accessToken có thể chưa được khởi tạo.
fetch("/api/orders", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
```

If `accessToken` is an empty string, the header becomes `Bearer `; if it is `undefined` or `null` in JavaScript, interpolation can produce the literal `Bearer undefined`/`Bearer null`. Those literal strings **are not evidence of a valid token**.

A more suitable client-side flow:

```javascript
async function loadOrders(getValidAccessToken) {
  const token = await getValidAccessToken();

  if (typeof token !== "string" || token.trim().length === 0) {
    throw new Error("No access token available");
  }

  return fetch("/api/orders", {
    headers: { Authorization: "Bearer " + token }
  });
}
```

This is an illustrative example. The `getValidAccessToken` function must be designed to genuinely return a token issued from an appropriate source; client-side string checks only avoid sending bad requests and **do not replace verification at the RS**.

### 9.2. API gateway strips the Authorization header

A reverse proxy may not forward the header or may have a misconfigured route. From the RS perspective, the request is **missing a token** even though the browser sent it. Test the path:

```text
Browser/Client
    -> CDN/WAF
    -> API Gateway/Reverse Proxy
    -> Authentication middleware
    -> Resource Server business handler
```

At each layer, verify that the header is forwarded per policy **without logging the raw token**. If the gateway has already verified the token and forwards identity instead of the token, the backend may only trust this context over an authenticated channel protected against header spoofing; there must be a clear trust model.

### 9.3. Sending tokens on requests that do not need authentication

CORS preflight `OPTIONS` requests can be sent by browsers **without Authorization**. If the gateway enforces an access token for every request including preflight, the browser can block the request before sending the actual API call. Clearly define which endpoints/methods require auth, and how to handle OPTIONS and CORS per policy.

**Note:** Skipping auth for preflight does not mean skipping auth for `GET`, `POST`, or protected business requests.

### 9.4. Session termination and logout

After logout or when the access token has been cleared from the client, in-flight requests may send an empty token. The client should cancel or block new requests to protected endpoints; the RS must still reject any request without credentials. Deleting a token on the client **does not guarantee that the issued access token is revoked by the AS**; a separate revocation policy is needed if early termination of validity is required.

## 10. Security: empty tokens must not become a bypass vulnerability

Faulty designs often take the form "if token is missing, skip middleware". In an API with both public and protected routes, **skipping middleware** must be part of the route policy, independent of whether an attacker sends a token or not.

### Common anti-patterns

**Anti-pattern A — Fallback to anonymous on a protected endpoint:**

```text
if token == "":
    principal = anonymous
    next()
```

If the downstream handler happens not to distinguish permissions, the caller can access protected data. Instead, a protected endpoint must return 401/challenge.

**Anti-pattern B — Checking only whether `Authorization` exists:**

```text
if authorization_header != null:
    allow()
```

An empty `Authorization: Bearer` still passes. Merged headers or other schemes are also easily mishandled.

**Anti-pattern C — Empty token hitting a default cache key:**

```text
cache.get(token || "default")
```

The `"default"` value can be shared across unrelated requests, leading to unexpected behavior or authorization bugs if the cache is not robustly designed. **Do not put empty tokens into the authentication cache**.

**Anti-pattern D — Treating a token as valid when introspection fails:**

```text
if introspection_failed:
    return authenticated_user
```

No evidence means no new authorization may be granted; dependency errors must be separated from token status.

### Defense layers that must work together

| Layer | Right thing to do |
|---|---|
| HTTP ingress | Block malformed, oversized, or multiple ambiguous headers |
| Authentication middleware | Identify missing/empty/malformed before introspection |
| Introspection client | Send only syntactically sufficient tokens, use TLS and secure RS credentials |
| Authorization policy | Check audience, scope, principal, tenant, data permissions |
| Cache | No empty keys, proper TTL/context, do not mis-cache errors |
| Monitoring | Track error statistics, do not log raw bearer tokens |
| Client | Do not send requests before receiving a token; refresh/reauth per proper flow |

**Hard-to-read opaque tokens do not mean safe when exposed.** With bearer tokens, anyone obtaining a valid token string can attempt to replay it. TLS, storage protection, expiration, and sender-constrained tokens (if implemented) address other risks, independent of empty checks.

## 11. Testing empty and malformed token cases

Tests should cover both **parser unit tests** and **integration tests through the gateway/RS**. Calling the handler directly while bypassing the proxy may miss merged headers, whitespace changes, or CORS preflight behavior.

| # | Input request | Expected result |
|---:|---|---|
| 1 | No `Authorization`, auth-required route | 401/challenge, no introspection call |
| 2 | `Authorization: ` | Reject due to missing credential |
| 3 | `Authorization: Bearer` | Reject empty credential |
| 4 | `Authorization: Bearer   ` | Reject, even if proxy trims |
| 5 | `Authorization: bearer` | Reject empty credential, case-insensitive scheme |
| 6 | `Authorization: Basic abc` | Do not accept as Bearer |
| 7 | `Authorization: Bearerabc` | Do not treat as a valid Bearer scheme |
| 8 | `Authorization: Bearer abc def` | Reject due to internal whitespace |
| 9 | `Authorization: Bearer abc123` | Parser passes; proceed to actual verification |
| 10 | `Authorization: bearer abc123` | Same as case 9 |
| 11 | `Authorization: Bearer null` | Has string `null`; do not authorize if verification fails |
| 12 | `Authorization: Bearer undefined` | Has string `undefined`; do not accept merely because non-empty |
| 13 | Two `Authorization` headers | Reject ambiguity per policy |
| 14 | Bearer token in both header and query simultaneously | Reject use of multiple methods |
| 15 | Token longer than configured ingress limit | Block request before verification |
| 16 | Token containing control characters or newlines | Blocked by HTTP parser/gateway; does not reach business logic |
| 17 | Token has value, AS returns `active: false` | 401 `invalid_token`, do not return data |
| 18 | Token has value, AS returns `active: true` but wrong audience | Reject |
| 19 | Token has value, AS returns `active: true` but missing scope | 403 or reject per policy |
| 20 | Token has value, right scope but different tenant/ACL | Reject at data layer |
| 21 | Token has value, AS timeout and cache miss | Fail closed, appropriate service error |
| 22 | Token has value, valid cache, temporary AS failure | Follow cache policy, verify all permissions |
| 23 | Token has value, revoked at AS | RS stops accepting after seeing new state |
| 24 | Preflight OPTIONS without Bearer | Handle CORS per policy, do not open access for business requests |
| 25 | Requests without token, multiple times consecutively | Generate zero introspection RPS, generate no empty cache keys |

These security tests should include **negative assertions**: do not call the business database, do not perform write operations, and do not return protected resources for missing/empty tokens. Do not check only the status code while ignoring possible side effects that occurred before auth failed.

### Sample decision-table-oriented test case

```text
Given: GET /orders/ord-42 requires orders:read
When:  Authorization header is "Bearer   "
Then:  request is rejected before introspection
And:   business handler is not invoked
And:   no order data is returned
And:   no raw Authorization header is written to logs
```

For a token that has a value but `active: false`, the assertion differs: introspection **is allowed to run** and the verification result must cause the RS to reject.

## 12. Metrics, logging, and troubleshooting

Operations teams need to know whether empty-token errors spike due to a frontend release or gateway misconfiguration. Useful signals:

| Metric / event | Meaning |
|---|---|
| `auth_missing_credential_total` | Client sent protected request without a token |
| `auth_empty_credential_total` | Bearer scheme present but empty token |
| `auth_malformed_credential_total` | Invalid header structure or multiple token sources |
| `auth_invalid_token_total` | Token had a value but failed verification |
| `introspection_requests_total` | Number of requests actually sent to the AS |
| `introspection_failures_total` | AS timeouts/5xx/schema/auth failures |
| `introspection_cache_hit_ratio` | Valid cache hit ratio |
| `auth_insufficient_scope_total` | Valid token but missing scope |
| `auth_wrong_audience_total` | Token not intended for the RS |
| `revocation_detection_delay` | Time from revocation at AS to rejection at RS |

Do not place raw tokens, full `Authorization` headers, or AS secrets into logs, traces, or metric labels. For empty errors, only error category, route, client version (if safely known), request ID, and timestamp are needed. Use correlation IDs to trace requests across gateway/RS.

### Troubleshooting guide when `auth_empty_credential_total` increases

1. Check recent client releases: were there changes to how access tokens are fetched or login state is handled?
2. Check interceptors: is `"Bearer " + token` being sent before the token is ready?
3. Check proxies/gateways: are headers being stripped or normalized differently than expected?
4. Check whether CORS/OPTIONS requests are being miscounted as protected requests.
5. Check middleware: were there changes to the `Authorization` parser, string splitting, or handling of multiple headers?
6. Check AS/introspection separately if the parser already produced a **token with a value**; do not diagnose AS issues from requests blocked due to empty tokens.

**Separate empty token metrics from the `active: false` rate**: the two indicators reflect completely different error classes.

## 13. Connection between opaque and JWT: similarities and differences

The **missing/empty bearer credential check** does not depend on the token format. Both opaque and JWT access tokens must be sent properly and **must not bypass the parser**.

| Check | Opaque access token | JWT access token |
|---|---|---|
| Missing header or empty `Bearer` | Reject before verification | Reject before verification |
| Non-empty token string | Call AS/introspection or valid cache | Verify signature, issuer, audience, expiration per profile; optionally combine with state |
| Can metadata be trusted merely because string is non-empty? | **No** | **No** |
| Risk of stolen token | Yes if bearer token remains active | Yes if bearer token remains active |
| Access scope | RS checks audience, scope, ACL | RS still checks audience, scope, ACL |
| Early revocation | AS can return `active: false` when RS re-checks | Valid JWT signature does not automatically know about revocation |
| Verification source failure | RS needs policy when AS unavailable | RS needs policy when keys/config/status checks unavailable |

JWTs may contain `header.payload.signature` segments, whereas opaque tokens are usually strings that are not self-describing to the RS. **Do not use dot-separated structure or token length to infer validity**. The verification process must match the exact token type issued by the AS and accepted by the RS.

## 14. End-to-end scenario: Orders API and empty tokens

Suppose the API requires scope `orders:read` and audience `https://api.example.com/orders`.

**Scenario A — Frontend does not have a token yet.** It sends `Authorization: Bearer `. The RS identifies an empty credential, returns an error per policy, does not call the AS, and does not read the order. The frontend shows a login/token-recovery state per product logic, without infinitely retrying the same faulty request.

**Scenario B — Frontend has a token, but it has been revoked.** It sends `Authorization: Bearer opq_XY7...`. The parser passes it through; the RS introspects and receives `active: false`. The RS returns 401 `invalid_token` and executes no business logic.

**Scenario C — Valid token, but intended for the Billing API.** The RS receives `active: true` but the audience does not match. It rejects; `active` is not enough for access.

**Scenario D — Valid token, right scope, but user does not own the order.** The RS checks ACL/tenant and rejects despite having verified the token.

**Scenario E — AS timeout.** The token is non-empty, and the RS has no unexpired cache. The RS does not guess the token is valid, returns an appropriate dependency error, and records `introspection_failures_total` instead of incrementing `auth_empty_credential_total`.

Each scenario corresponds to **a different validation layer**. Layer separation makes the system more secure and easier to debug.

## 15. Implementation checklist

- [ ] Distinguish `missing`, `empty`, `malformed`, and `present` in the Bearer parser.
- [ ] For protected routes, reject missing/empty requests **before introspection and before business handlers**.
- [ ] Parser uses proper HTTP authentication scheme semantics, case-insensitive for `Bearer`.
- [ ] Do not use `startsWith("Bearer")` or merely check header existence to decide authentication.
- [ ] Check empty/whitespace credentials, separators, illegal characters, multiple headers, and multiple token transport methods.
- [ ] Have a reasonable header length limit, tested through the actual gateway/proxy.
- [ ] Do not store raw access tokens, Authorization headers, or introspection credentials in logs.
- [ ] Do not create cache keys or call the AS with empty tokens; distinguish AS failures from inactive tokens.
- [ ] For non-empty tokens, verify `active`, issuer/tenant, audience, scope, expiration, and per-resource permissions.
- [ ] Have a cache TTL policy and revocation detection; do not use `active: true` after expiration.
- [ ] On AS failure and cache miss, do not fall back to anonymous or allow protected requests.
- [ ] Do not require bearer tokens on public/CORS preflight requests if route policy does not require them.
- [ ] Test all missing/empty/malformed cases, along with side effects and corresponding HTTP responses.
- [ ] Track distinct error categories separately to distinguish client, gateway, AS, and business authorization errors.

## 16. Self-check questions

**1. Why cannot `Authorization: Bearer` and `Authorization: Bearer abc123` be handled identically?**

Because the first case has no credential value; it must be rejected at the parser. The second case has a token string that can be passed to verification, even though it is not yet known whether it is valid.

**2. Is code that checks `if (authorizationHeader)` and then allows the request safe?**

No. It only knows the header exists, not whether the token is empty, uses the right scheme, has been verified by the AS, and has sufficient permissions.

**3. Should introspection be called when the token is empty so the AS returns `active: false`?**

No. The RS already knows there is no token to verify; blocking at the boundary reduces load, avoids protocol errors, and avoids creating empty cache keys.

**4. Why is `Bearer null` not entirely the same as an empty `Bearer`?**

`null` is a non-empty string sent over HTTP. It may be due to a client bug, but the RS does not turn it into permissions; it must handle it per syntax/contract and verify if appropriate.

**5. When the AS times out for a token that has a value, why should `invalid_token` not be returned by default?**

Because an AS timeout is a verification dependency failure, not proof that the token has lost validity. The RS must fail closed when no unexpired cache exists and use an appropriate service error code.

**6. Non-empty token, introspection returns `active: true`; user has `orders:read` but tries to read someone else's order. Can the RS allow it?**

No. Scope and token status do not replace permission checks on objects, tenants, and ownership.

**7. Client sends a valid Bearer token on business requests, but preflight OPTIONS has no Authorization. Should preflight be treated as an empty token and block all CORS?**

Not mechanically. CORS preflight must be handled per route/gateway policy; actual business requests must still enforce access token verification.

## Key Takeaways

**Checking for empty tokens is the first gate of token validation**, not the entire token verification process. For endpoints requiring an OAuth 2.0 Bearer access token, it is necessary to detect early **missing headers, missing credentials, whitespace, and invalid syntax**, reject without granting access, and **never send empty tokens to introspection**. Only when there is a suitable value to verify does the Resource Server check status via the AS, then enforce audience, scope, expiration, and business permissions on the specific resource.

A secure system must **distinguish empty tokens, invalid tokens, and Authorization Server errors**; caches must not hold invalid state; when valid evidence is lacking, **fail closed**. Whether the access token is opaque or JWT, **a non-empty string is never sufficient on its own to grant access**.

**References:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
