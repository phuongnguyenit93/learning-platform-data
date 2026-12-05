# Resource Server

In OAuth 2.0, the **Resource Server** (abbreviated **RS**) is the component that **serves protected resources** and **enforces the decision to allow or deny access** when a client sends an access token. A Resource Server is typically a business API: orders service, user profiles, payments, files, or reports. If the token is an **opaque access token**, the RS usually verifies token status via **introspection** with the Authorization Server (AS), and then enforces the access policy for the requested resource itself.

This lesson belongs to the **OAuth 2.0 Model** chapter in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on clearly defining **what the RS is responsible for**, where the RS trusts information from, how to check `scope`, `audience`, expiration, revocation, caching, and how to handle errors to build secure APIs using opaque tokens. These RS authorization principles also apply when the token is a JWT, though the token validity verification mechanism differs.

## 1. Where does the Resource Server sit in OAuth 2.0?

The four fundamental roles of OAuth 2.0 include:

| Role | Function | Example |
|---|---|---|
| **Resource Owner** | Entity with authority to grant access to protected resources; usually a user | Owner of an order |
| **Client** | Application requesting and using resource access permissions | Sales web application |
| **Authorization Server (AS)** | Authenticates/authorizes per appropriate flow and issues access tokens; manages token state | `auth.example.com` |
| **Resource Server (RS)** | Receives requests to protected resources, verifies access tokens, and enforces access policies | `api.example.com/orders` |

**The AS issues access permissions, the RS enforces those permissions at the API.** A deployment might place the AS and RS on the same physical system, yet architecturally the two responsibilities remain distinct. The RS cannot merely rely on the client saying "logged in" or "authorized."

Example of a user-involved OAuth flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng (Resource Owner)
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    U->>C: Muốn xem đơn hàng
    C->>AS: Bắt đầu luồng OAuth phù hợp
    AS->>U: Yêu cầu đăng nhập/chấp thuận khi cần
    U-->>AS: Hoàn tất bước theo luồng
    AS-->>C: Access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: Introspection nếu là opaque token và cache miss
    AS-->>RS: Trạng thái token + metadata được phép công bố
    RS->>RS: Kiểm tra token và quyền trên ord-42
    RS-->>C: Tài nguyên hoặc lỗi truy cập
```

The diagram illustrates a case with a user and an opaque token. With the **client credentials grant**, the client may be a service calling the API itself without an interactive user. In that case, the RS may authorize based on the client's identity and permissions; it must not assume every access token must have a `sub` representing a user.

### What is a Resource Server NOT?

- **Not an Authorization Server:** the RS does not issue access tokens on its own just because it received an API request; issuance belongs to the AS mechanism.
- **Not an OAuth Client:** the client calls the API and carries the access token; the RS verifies the presented token.
- **Not where refresh tokens are used:** refresh tokens are typically used by the client at the AS's token endpoint to request a new access token. The RS normally receives only an **access token** intended for its own resources.
- **Not a token decoder to trust immediately:** if the RS receives an opaque token, the token looking like structured data does not make it self-verifiable.

> OAuth 2.0 describes an access delegation mechanism. A successfully issued access token **does not automatically prove** the caller is allowed to read all data belonging to the API, nor does it replace business-layer authorization checks.

## 2. What does a request to a Resource Server contain?

Suppose the Client calls the Orders API:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_7TvUqR6mN4K...
Accept: application/json
```

There are three distinct facts to separate:

1. **Token:** the string `opq_7TvUqR6mN4K...` passed by the client. With a bearer token, holding the token is usually enough to attempt using it; it must be protected like a secret.
2. **Action:** `GET` requests reading data; for example, the endpoint requires `orders:read`, not just any scope will suffice.
3. **Specific resource:** `ord-42` may belong to a specific user or organization; even someone with `orders:read` may still not be allowed to view this order.

Processing on the RS side does not end after reading the `Authorization` header. The RS must determine whether the token can be trusted, whether the token is intended for this exact API, whether the granted scope covers the action, and whether the principal has permission on the accessed record.

An access token can be an opaque token or a JWT access token. Whichever form is used, the RS must **verify before using metadata**. Do not trust `sub`, `scope`, or `role` values added by the client itself via request headers or body to make access decisions.

## 3. Core responsibilities of a Resource Server

A secure Resource Server typically holds six groups of responsibilities:

| Group | What does the RS need to do? | Typical mistakes |
|---|---|---|
| **Receive and protect tokens** | Extract bearer token from agreed location, use TLS, avoid logging tokens | Putting tokens in query strings, logging full `Authorization` headers |
| **Verify validity** | Check introspection results or verify JWT per contract with AS | Accepting a string that looks valid without verifying |
| **Verify intended recipient** | Ensure token is intended for this exact RS, matching issuer/tenant/context | Using a Billing API token to call Orders API |
| **Check scope** | Match granted scopes with the action required by the endpoint | `orders:read` used to delete orders |
| **Object-level authorization** | Check relationship between principal/client and specific data | Reading someone else's order simply by changing the ID |
| **Verification operations** | Manage timeouts, caching, revocation, monitoring, load limits | Letting requests through automatically when AS loses connection |

In multi-tier systems, an API gateway may verify tokens at the edge layer. However, **the responsibility for checking authorization on business data must still be enforced where sufficient context exists**, usually the RS application or an authoritative authorization policy. Simply trusting an `X-User-Id` header from the Internet because the gateway "usually checks it" is risky; if the gateway forwards identity down to backends, the internal channel and header anti-spoofing mechanisms must be explicitly designed.

## 4. How does a Resource Server verify an opaque access token?

An opaque token **is not self-describing to the RS**: the API cannot reliably deduce whom the token was issued to, which scopes it has, whether it is unexpired or revoked solely from the token string. A common verification method is **OAuth 2.0 Token Introspection**, described in **RFC 7662**.

The RS sends the token to a **configured and trusted introspection endpoint** of the AS over TLS. That endpoint authenticates and authorizes the RS before disclosing metadata. Illustrative example:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_7TvUqR6mN4K...&token_type_hint=access_token
```

In practice, the RS needs to use an authentication method supported by the AS, such as HTTP Basic with properly protected credentials, mTLS, or an equivalent mechanism. The `token_type_hint` value is only a hint about the token type so the AS can process efficiently, **not** proof that the token is a valid access token.

An illustrative response for an active token:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000
}
```

**Contract note:** In RFC 7662, the `active` field is foundational; fields like `scope`, `aud`, `sub`, `exp`, `iss`, `client_id` are metadata that may be returned when appropriate. The RS should not assume every AS returns all of these fields. The AS–RS contract must clearly specify which fields are mandatory for access control in the system. For instance, `exp` here is a Unix timestamp in seconds, used for illustration only.

When a token is no longer active, does not exist, or the AS does not disclose token status to the caller, the response may be:

```json
{
  "active": false
}
```

**Do not equate HTTP status with token status:**

- HTTP `200 OK` with `"active": true` indicates the token is considered active by the AS in the verification context; the RS still needs to check permissions.
- HTTP `200 OK` with `"active": false` means the RS must reject the token; do not speculate or disclose detailed reasons why the token is invalid to the client.
- HTTP `401` from the **introspection endpoint** may indicate that RS authentication to the AS failed. HTTP `5xx`, timeouts, and network errors are **verification service errors**, not an `active: false` result.
- If the contract requires a field to grant access, such as `aud` or `scope`, and the response lacks that field, the RS **must not allow access by default**.

### Must an RS call the AS on every request?

No. The RS can use a **cache of valid introspection results** to reduce latency and load on the AS. However, while the cache still holds `active: true`, the RS does not yet see recent changes occurring at the AS, such as the token just being revoked. Therefore, cache TTL is part of the security decision. Section 7 clarifies this boundary.

## 5. Verification layers before returning data

**`active: true` is a necessary condition, not final access permission.** A useful mental model is evaluating three layers:

```mermaid
flowchart TD
    A["Client gọi API bằng access token"] --> B{"Token có hợp lệ trong ngữ cảnh tin cậy?"}
    B -- Không --> X["401 hoặc lỗi xác minh phù hợp"]
    B -- Có --> C{"Đúng audience và đủ scope?"}
    C -- Không --> Y["401/403 theo nguyên nhân"]
    C -- Có --> D{"Chủ thể/client được phép thao tác trên tài nguyên?"}
    D -- Không --> Z["403 hoặc 404 theo chính sách API"]
    D -- Có --> E["Thực hiện thao tác và trả kết quả"]
```

### Layer 1: Token validity and trusted source

The RS needs to verify the result came from the configured AS over a protected connection, and `active` is strictly boolean `true`. If the contract includes `iss`, the RS matches the expected issuer; in multi-tenant systems, ensure a token from one tenant is not mistakenly accepted in another tenant. The RS also needs to respect `exp`, `nbf`, and time constraints if present in the verification contract, accounting for clock skew per defined policy.

### Layer 2: Audience and scope

**Audience** specifies which resource or API is allowed to use the token. For example, `aud = https://api.example.com/orders` is only for the Orders API; the Billing API must not accept that token just because they share the same issuing organization.

**Scope** describes authorized permission ranges, such as:

- `orders:read`: view orders within permitted boundaries;
- `orders:write`: create or edit orders per policy;
- `orders:delete`: delete orders if business rules allow.

The RS must **split scopes into tokens and match exactly**. Do not use substring matching: `orders:read` is not automatically equivalent to `orders:read-all`. The scope names above are system-defined examples, not a mandatory standard set of OAuth 2.0 names.

### Layer 3: Authorization on business resources

A user with `orders:read` may be allowed to view **their own orders**, but not all orders. The RS checks ownership, organizational relationships, roles, order state, sharing policies, or corresponding ACLs.

For **machine-to-machine**, the token is issued to an application client; the RS evaluates the permissions of `client_id`/principal per machine-to-machine policy. A missing `sub` value should not be used to infer an anonymous user was granted permission.

| Case | Token still active? | Additional conditions | Decision |
|---|---|---|---|
| A | Yes | Right audience, `orders:read`, user owns `ord-42` | Allow reading `ord-42` |
| B | Yes | Only has `orders:read` but calls API requiring `orders:delete` | Reject due to missing scope |
| C | Yes | Token intended for Billing API | Reject due to wrong audience |
| D | Yes | Right audience/scope but user lacks permission to view `ord-42` | Reject at data layer |
| E | No | Scope and audience no longer confer authorization | Reject token |
| F | Unverified | AS timeout, cache expired | Do not allow automatically |

## 6. Sample processing flow at Orders API

Assume endpoint `GET /orders/{id}` requires `orders:read`. The following pseudocode clearly separates the steps; this is **not complete production code**:

```text
handle_get_order(request, order_id):
    token = parse_bearer_authorization_header(request)

    if token is missing or malformed:
        return HTTP_401_WITH_BEARER_CHALLENGE

    try:
        metadata = lookup_valid_introspection_cache(token, trusted_as, api_context)
        if metadata is absent:
            metadata = introspect_with_authenticated_as(token)
            cache_if_policy_allows(metadata)
    except IntrospectionUnavailable:
        return HTTP_503_TEMPORARILY_UNAVAILABLE

    if metadata.active is not exactly true:
        return HTTP_401_INVALID_TOKEN

    if not matches_expected_issuer_and_tenant(metadata):
        return HTTP_401_INVALID_TOKEN

    if not token_is_for_this_api(metadata.aud):
        return HTTP_401_INVALID_TOKEN

    if not meets_required_time_constraints(metadata):
        return HTTP_401_INVALID_TOKEN

    scopes = parse_scope_as_set(metadata.scope)
    if "orders:read" not in scopes:
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = resolve_trusted_principal(metadata.sub, metadata.client_id)
    order = load_order(order_id)

    if not business_policy_allows_read(principal, order):
        return HTTP_403_OR_404_ACCORDING_TO_API_POLICY

    return HTTP_200_WITH_AUTHORIZED_ORDER
```

Some points in the pattern are API design choices:

- **`401 Unauthorized`** is typically for missing/invalid access tokens and may include `WWW-Authenticate: Bearer` with error parameters per RFC 6750.
- **`403 Forbidden`** is typically used when the token is valid but lacks scope (`insufficient_scope`), or when the principal lacks business permissions.
- **`404 Not Found`** can be used per policy to avoid disclosing the existence of resources the caller is not allowed to view.
- **`503 Service Unavailable`** is one way to reflect a temporary verification failure when the AS is unavailable. Internal errors during verification must not turn into default access permission.

HTTP example for a token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Error details exposed externally must be weighed carefully so they do not leak information about users, resources, or tokens.

## 7. Caching, revocation, and Resource Server availability

When an RS must call introspection for every request, each time the API receives a token it may incur an extra round trip to the AS. That simplifies seeing fresh token status, but increases latency and creates a dependency on the AS. **Caching** reduces calls yet raises the question: "How long does the RS accept stale information?"

Example:

- At **10:00:00**, the RS introspects the token; the AS returns `active: true`, token valid until 10:30.
- The RS caches the result for **60 seconds**.
- At **10:00:10**, an administrator revokes the token on the AS.
- Until the cache expires or is actively invalidated, the RS may continue using the previously verified `active: true` result, provided other checks pass.
- After the cache expires, the next introspection will return `active: false` once the AS has applied revocation.

Thus, **revocation at the AS does not necessarily take immediate effect at the RS**. Revocation detection capability depends on cache TTL, proactive invalidation mechanisms, and AS state propagation latency.

| Strategy | Benefit | Cost/risk |
|---|---|---|
| Introspection per request | Fresh status checked frequently | Latency, AS load, connectivity dependency |
| Cache `active: true` with short TTL | Reduces load and maintains relatively high freshness | Accepts stale status within cache duration |
| Long cache TTL | Increases cache hit ratio | Longer revocation delay window |
| Cache + revocation notification/cache purge | Can shorten revocation detection delay | Requires reliable event channel and sync-failure handling |

### Minimum rules for caching

1. **Limit TTL:** do not keep active results past known `exp`. You can use `min(TTL_policy, exp - now)` with rules for clock skew. When `exp` is missing, apply a short TTL per contract or do not cache.
2. **Scope cache keys to context:** separate AS/issuer, tenant, RS, and parameters affecting introspected permissions. A secure fingerprint of the token can be used as the key, avoiding putting raw tokens in logs or metrics.
3. **Do not cache errors as revoked tokens:** timeouts, HTTP `5xx`, or failed RS authentication with the AS are technical errors. Do not record them as `active: false`.
4. **Cache negative results cautiously:** `active: false` may be cached very briefly to reduce load, but impact and context must be evaluated.
5. **Check business permissions on every request:** caching introspection results does not replace ownership/ACL checks that can change independently.

### When the Authorization Server fails

If a cache entry is still valid per policy, the RS may use the previously verified result. If the cache is empty or expired and the AS times out, the RS **no longer has sufficient proof to grant new access**. The safe default behavior is **fail closed**: refuse to perform the protected operation and return an appropriate service error.

For stable operation, apply reasonable short timeouts, bounded retries (avoiding load amplification), circuit breakers, connection pooling, concurrency limits on introspection requests, rate limiting against requests using random tokens, and error monitoring. Deciding to serve **stale results after TTL** should only be done under an explicit, strictly bounded risk policy; never apply it implicitly to sensitive operations.

## 8. Distinguishing when the RS receives an opaque token vs. a JWT access token

The Resource Server carries **the same authorization responsibilities**, even though how verification data is obtained differs:

| Criterion | Opaque access token | JWT access token |
|---|---|---|
| Can RS trust content self-read from the token? | No; token is not reliably self-describing to the RS | Only after verifying signature, issuer, audience, expiration, and required conditions |
| How RS typically checks status | Call introspection to AS or trusted verification service; cacheable | Verify locally using configured keys/policies; may combine with introspection or another state mechanism |
| Early revocation | AS can return `active: false` on next check | A valid signature **does not itself** indicate it wasn't revoked; requires extra mechanism if early revocation is needed |
| Operational dependency | AS/introspection latency and availability; cache TTL | Key management and rotation, algorithms, issuer/audience, expiration, and key status |
| Scope/audience/data permission checks | RS must perform them | RS must still perform them |

**Opaque does not mean absolute security**: a stolen bearer token can still be replayed until invalidated or expired. Conversely, a signed JWT only protects integrity and issuer authenticity when verified properly; JWT payloads are usually readable and should not contain unnecessary secrets.

A system may use **sender-constrained access tokens** such as mTLS-bound tokens or DPoP when supported to reduce the risk of stolen tokens being used. This is sender binding, independent of how the token represents metadata.

## 9. Practical design scenario: multiple Resource Servers

Suppose a system has two APIs:

| API | Accepted Audience | Scope to read |
|---|---|---|
| **Orders API** | `https://api.example.com/orders` | `orders:read` |
| **Billing API** | `https://api.example.com/billing` | `invoices:read` |

The Client is issued an **opaque access token by the AS intended for the Orders API**, scope `orders:read`. The Client can call:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_orders_8Nc...
```

If introspection returns `active: true`, audience and scope match, and the user is allowed to view `ord-42`, the Orders API can return data. However, if the Client uses **that same token** for:

```http
GET /billing/invoices HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_orders_8Nc...
```

then the Billing API **must reject it** because the token is not intended for the Billing API and lacks `invoices:read`, even when the AS returns `active: true`. Permissions must not be shared across RSs just because the same AS issued the token.

Similarly, if the Orders API calls a downstream API, the RS should not simply forward the client's bearer token to every other service. The system needs an appropriate authorization mechanism for downstream calls, such as a token intended for the target audience or OAuth 2.0 Token Exchange when supported and properly designed.

## 10. Resource Server implementation checklist

When designing or reviewing an RS using opaque access tokens, cross-check:

- [ ] Resource-protecting endpoints only accept access tokens via the specified mechanism; do not accept ID tokens or refresh tokens as access tokens.
- [ ] Transmit tokens and introspection over TLS; protect RS credentials with the AS.
- [ ] RS only trusts configured ASs; verify issuer/tenant and audience in the right context.
- [ ] Handle `active: false`, results with missing fields, introspection auth errors, timeouts, and HTTP `5xx` as distinct cases.
- [ ] Split scopes strictly per rules; do not use substring matching or trust client-supplied scopes.
- [ ] Check policies on each business object, even when `active: true` and scope is valid.
- [ ] Cache introspection with bounded TTL, not exceeding token expiration; clearly document revocation latency.
- [ ] Do not log bearer tokens in logs, URLs, metric labels, or error messages.
- [ ] Have timeouts, load limits, monitoring for introspection failure rates, and a plan for AS unavailability.

### Self-check questions

**1. Why can a Resource Server not grant access based solely on `active: true`?**

Because `active` only confirms active status within the verification context; the RS must still check the right audience, scope, principal/client, and permissions on the specific resource.

**2. Can a token with `scope=orders:read` and `aud=Orders API` be used for the Billing API?**

No. The audience is wrong, and the scope also does not grant permission for the Billing API. The AS and RS belonging to the same system does not change this rule.

**3. The AS times out, and the token cache has expired. Can the RS assume the token is valid because the previous request succeeded?**

No. That is a verification error; default to fail closed and return an appropriate error, avoiding granting access based on data whose policy validity has expired.

**4. If a JWT has a valid signature, can the RS skip checking permissions on the order?**

No. Even a cryptographically valid JWT does not prove the caller is allowed to view or edit a specific order.

## Remember

**The Resource Server is the resource-protection enforcement point in OAuth 2.0.** With opaque access tokens, the RS uses trusted information from the AS via introspection (or an equivalent verification mechanism), then verifies audience, scope, and business authorization. Caching, revocation, expiration control, and handling AS failures are decisions that directly affect API security and availability.

**References:** [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
