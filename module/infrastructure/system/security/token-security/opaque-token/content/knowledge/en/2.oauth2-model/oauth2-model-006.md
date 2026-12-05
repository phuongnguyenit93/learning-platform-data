# Access Token

An **access token** is an authorization credential issued by an **Authorization Server** to a **client** so the client can access protected resources at a **Resource Server** within permitted boundaries. When calling an API, the client presents the token; the Resource Server must verify whether the token is valid and allowed to be used for the **specific API, action, and resource**.

In systems using **opaque access tokens**, the token is usually a random string that is not self-interpretable. The client does not need to know the internal contents; the Resource Server can verify it via **OAuth 2.0 Token Introspection**. This lesson places the access token in the OAuth 2.0 model, distinguishes it from other token types, and clarifies how to manage **scope, audience, expiration, revocation, verification result caching, and fault tolerance** to build secure systems.

## 1. Where does the access token sit in the OAuth 2.0 model?

OAuth 2.0 separates **granting access** from **serving resources**:

| Role | Responsibility regarding access tokens |
| --- | --- |
| **Resource Owner** (usually a user) | Owns or has rights over the resource; may consent to grant permissions to the client via an authorization flow. |
| **Client** | Requests an access token using an appropriate grant, protects the token, presents it when calling APIs, and handles expiration. |
| **Authorization Server (AS)** | Evaluates authorization requests, issues tokens, attaches scope/audience/expiration, and manages token state. |
| **Resource Server (RS)** | Receives tokens, verifies validity, checks permissions, and returns resources only when all conditions are met. |

Example: a sales management application wants to read a user's orders. The Authorization Server may issue an access token with permission `orders.read`, specifically intended for `orders-api`. The client uses this token when calling `GET /orders/42`. The Resource Server still needs to check whether the user has permission to view **order number 42**; having the order-reading scope does not mean permission to read all orders.

### Typical usage flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: OAuth 2.0 grant (ví dụ Authorization Code + PKCE)
    AS-->>C: access_token + token_type + expires_in
    C->>RS: GET /orders/42 + Authorization: Bearer token
    opt Token opaque cần introspection và chưa có cache hợp lệ
        RS->>AS: Introspection + xác thực Resource Server
        AS-->>RS: active + metadata được phép công bố
    end
    RS->>RS: Kiểm tra hiệu lực, audience, scope, quyền tài nguyên
    alt Được phép
        RS-->>C: 200 OK + dữ liệu đơn hàng
    else Không hợp lệ hoặc không đủ quyền
        RS-->>C: 401 / 403 theo loại lỗi
    end
```

The diagram omits redirect round trips and the authorization code exchange step. With the **Client Credentials** flow, a backend service can also request an access token on its own behalf without user interaction. Regardless of the grant used to issue it, an access token is only valid under conditions recognized by the Authorization Server and Resource Server.

## 2. What does an access token contain, and what cannot be inferred from the token string?

The client typically receives a response from the **token endpoint** in the form:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_x6Pz2Qd8",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The example uses dummy values, not real tokens. `expires_in: 900` means the lifetime communicated at token issuance is **900 seconds (15 minutes)**; that **does not guarantee** the token will not be revoked before that mark. `scope` in the response may be omitted when identical to the requested scope, depending on OAuth rules and implementation. The `aud` field is also not required to appear in the token response; the Resource Server must obtain audience from verification data it trusts.

Attributes commonly associated with an access token:

| Attribute | Meaning | Key point to remember |
| --- | --- | --- |
| **Token value** | Value the client must present when calling an API. | A secret if used as a bearer token; do not log or share. |
| **Token type** | How the token is presented, e.g., `Bearer`. | Token type does not indicate whether the token is opaque or JWT. |
| **Scope** | Granted permissions, such as `orders.read`. | RS must still check permissions on the specific object. |
| **Audience / resource** | API or service permitted to receive the token. | Do not use a token for API A at API B. |
| **Subject (`sub`)** | Principal the token relates to, when provided by the AS. | May be a user or a service principal; do not assume a user is always present. |
| **Client ID** | Application that was issued the token. | Does not replace checking user/resource permissions. |
| **Expiration (`exp`)** | Expiration timestamp, if represented in metadata. | Expiration is a rejection condition; tokens can also be revoked early. |
| **Issuer (`iss`)** | Token issuing party, if represented. | Used to avoid mistakenly accepting tokens from an untrusted Authorization Server. |

**There is no single mandatory format for access tokens.** A string like `opq_example_x6Pz2Qd8` is just an example of an opaque token; real tokens may be completely different random strings. Clients must not infer permissions, users, or expiration by splitting the token string on dots or arbitrarily decoding it themselves.

## 3. Distinguishing access token, refresh token, and ID token

Three token types serve different purposes and may appear in the same system:

| Type | Purpose | Consumer | Sent to business APIs? |
| --- | --- | --- | --- |
| **Access token** | Authorizes requests to access protected resources. | Client presents to Resource Server; RS verifies. | **Yes**, if intended for that API. |
| **Refresh token** | Request a new access token at the token endpoint per AS policy. | Client and Authorization Server. | **No**. |
| **ID token** (OpenID Connect) | Carries information about the authentication event/user for the client per OIDC. | OIDC client verifies per OIDC rules. | **Do not use in place of an access token**. |

In particular, **OAuth 2.0 is an authorization protocol**. An access token can be issued via Client Credentials without a user logging in. Therefore, an API receiving a valid token does not automatically prove a user logged into an interactive session; the API must properly understand the grant context and verified attributes.

## 4. Opaque access token and JWT access token

*Opaque* and *JWT* are token representations; *Bearer* is a token usage method. An opaque token can be a bearer token, just as a JWT can be presented using the bearer scheme.

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Form | String not self-describing in a public format. | Token structured with header/payload/signature per JWT; claims are readable if unencrypted. |
| How RS knows token is valid | Usually uses introspection to the AS or another trusted verification mechanism. | Usually verifies signature and claims such as issuer, audience, and expiration at the RS. |
| Early revocation | AS can report `active: false` via introspection; caching can cause detection delay. | Signature verification alone does not tell whether the token was revoked; requires extra design if early revocation is needed. |
| Latency / dependency | May incur a network call to the AS, unless cached. | Can verify locally once trusted verification keys are available. |
| Metadata confidentiality | Client cannot decode content from the token string via public conventions. | Standard signed JWT payloads are **base64url encoded, not encrypted**. |
| Risk when stolen | Bearer tokens can be replayed while still valid. | Bearer JWTs carry the same replay risk. |

JWTs are **not inherently more secure** than opaque tokens. The RS must restrict accepted algorithms, verify the signature with trusted keys, and check `iss`, `aud`, `exp`, `nbf` when applicable, as well as authorization conditions. With opaque tokens, the RS must not treat a token string having a "plausible" format as proof of validity.

Choosing between the two representations depends on revocation control needs, verification cost, AS dependency level, and system architecture. Regardless of which is chosen, **permission checks at the Resource Server** remain mandatory.

## 5. How does the Client present an access token?

With `token_type: Bearer`, RFC 6750 specifies the common and recommended method is using the HTTP `Authorization` header:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_x6Pz2Qd8
Accept: application/json
```

The Client must use **HTTPS**, attach the right token to **the right API**, and transmit the token intact. Do not place tokens in query strings (e.g., `?access_token=...`) because URLs can leak into logs, browser history, analytics, and intermediary systems. Do not put access tokens in logs, exceptions, traces, or incident reports.

A bearer token proves **the caller possesses the token**, rather than proving the caller is the original party issued the token. Anyone who steals a valid bearer token can attempt to reuse it. When stronger replay protection is required, systems can use sender-constrained access tokens such as **mTLS** or **DPoP**, but both client and RS must implement the corresponding mechanism properly; simply renaming a header does not achieve this binding.

## 6. Scope, audience, and resource-level authorization

Three distinct verification questions must typically all be answered:

1. **Is the token currently valid?** The token is recognized by the AS, unexpired, unrevoked, and meets verification policy.
2. **May the token be used for this API and operation?** Audience matches the RS, scope suffices for the action.
3. **Does the principal have permission on this specific data?** For example, is `sub=user-123` allowed to view order `42` belonging to the current tenant?

Example:

| Request | Expected Audience | Required Scope | Additional Check |
| --- | --- | --- | --- |
| `GET /orders/42` | `orders-api` | `orders.read` | Principal has permission to view order `42`. |
| `POST /orders` | `orders-api` | `orders.write` | Principal is allowed to create orders in the corresponding organization. |
| `GET /invoices/77` | `billing-api` | `invoices.read` | Principal has permission to view invoice `77`. |

If a token is only intended for `orders-api`, `billing-api` must reject it even if the token is still `active` and has a similarly named scope. Clients can use **resource indicators** per RFC 8707 if supported by the AS to request tokens intended for a specific resource. The RS should not infer audience merely from where the client sent the HTTP request; it must match audience from trusted token data.

Scope is typically a space-delimited list of values per OAuth 2.0, such as `orders.read orders.write`. Scope verification must be based on **the set of intact scopes**, not substring checks (e.g., `orders.read_all` must not be treated as containing scope `orders.read`). Scope is one authorization layer and does not replace record ownership, tenant, or internal role checks.

## 7. Resource Server introspects an opaque access token

RFC 7662 defines **token introspection**: an authorized party (usually an RS) asks the AS about a token's status. The AS decides which information can be disclosed and requires endpoint protection per its policy. The RS must authenticate to the introspection endpoint using the mechanism prescribed by the AS (e.g., appropriate client authentication, mTLS, or another supported mechanism).

Example request from **RS to AS**, separate from the client's request to the API:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_x6Pz2Qd8&token_type_hint=access_token
```

In the example, `token_type_hint` is an optional hint; `Basic` only illustrates one form of RS authentication, not a mandatory requirement for all implementations. Introspection communication must also run over TLS and avoid exposing tokens in logs.

The response may contain:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-sales",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1924992000
}
```

Per RFC 7662, `active` is the core field; other fields **are not guaranteed to always be present** and depend on the AS/configuration. The RS must have a clear verification contract: which fields are mandatory for the API, which data types are valid, and reject if there is insufficient trusted basis to grant access.

If a token does not exist, is expired/revoked, or is not permitted to be introspected, the AS may commonly return:

```json
{
  "active": false
}
```

The RS must reject this token. **Losing connectivity to the AS** is a different situation from **the AS returning `active: false`**; a timeout error must not be interpreted as proof the token was revoked, nor may access be allowed by default when unverified.

### A verification flow at the RS

```text
Nhận request tới orders-api
    |
    v
Đọc Authorization: Bearer <token>
    |
    +-- Thiếu/sai định dạng --> 401
    |
    v
Tra kết quả xác minh còn hiệu lực trong cache phù hợp
    |
    +-- Không có --> Introspection qua kênh được bảo vệ
    |                 +-- Timeout/lỗi AS --> xử lý unavailable (ví dụ 503)
    |                 +-- active=false --> 401
    |
    v
Kiểm tra active, exp, audience, scope, issuer/chính sách nếu áp dụng
    |
    +-- Token không hợp lệ --> 401
    +-- Thiếu quyền --> 403
    |
    v
Kiểm tra quyền trên đối tượng / tổ chức / tenant
    |
    +-- Không được phép --> 403 (hoặc 404 theo chính sách)
    |
    v
Trả dữ liệu
```

Note: mapping errors to `401`, `403`, `404`, or `503` depends on the cause and API design; avoid returning sensitive details that disclose the existence of resources to unauthorized callers.

## 8. Expiration, refresh, and revocation

**Expiration time** limits the period during which a token can be accepted. **Revocation** allows the AS to stop recognizing a token before it expires, such as when a user logs out of a session, token exposure is detected, or permissions are withdrawn.

- **Short-lived access tokens:** reduce the window during which an attacker can use a leaked token. Specific values (e.g., 5–15 minutes) are policy choices, not mandatory lifetimes in OAuth.
- **Refresh tokens:** if issued by the AS to the client, the client sends it to the token endpoint to request a new access token. Refresh tokens have their own storage, rotation, binding, and revocation mechanisms; never send refresh tokens to business APIs.
- **Revocation endpoint:** RFC 7009 describes how a client asks the AS to revoke a token. How quickly an API sees a token become invalid depends on how the RS verifies and caches.
- **Permission changes:** when scopes, user groups, or organizational access rights change, the AS/RS need consistent policies to prevent old tokens from continuing to grant inappropriate permissions. Resource-level permission checks may need direct evaluation even while a token remains valid.

Example: a token is scheduled to expire after 15 minutes, but is revoked at minute 3. If the RS introspects every time, the revocation status can be detected on the very next check; if the RS caches `active: true` results for 30 seconds, the token may continue to be accepted within **the active cache window**. Thus, "having revocation" does not automatically mean every API knows about revocation immediately.

The Client should only attempt refresh when permitted by the token issuance mechanism. Upon `401 invalid_token`, it may refresh and retry once; upon `403 insufficient_scope`, refreshing with the same old permissions usually will not solve the problem and may require a flow to request additional permissions.

## 9. Introspection caching: reducing load while controlling revocation latency

Introspecting every request keeps status fresher but increases **latency, traffic, and availability dependency on the AS**. Caching introspection results reduces cost yet extends the usable window of a recently revoked token if stale results remain accepted.

A design strategy for the RS:

1. Only cache verification responses from a **trusted AS** over an authenticated channel. Cache keys must bind to the exact token and verification context such as issuer/AS, resource, or required audience; avoid mixing across security boundaries.
2. Define a **short maximum TTL** aligned with API sensitivity. Never retain `active: true` results past the token's expiration time. If `exp` is present, cap TTL by the remaining time after accounting for appropriate clock skew.
3. For sensitive endpoints or near-instant revocation requirements, consider **no caching**, very short caching, or proactive invalidation mechanisms; acceptable latency limits must be clearly defined.
4. Do not put raw tokens into cache keys easily logged/observed; consider protected hashed keys and do not retain sensitive metadata in caches outside the trust boundary.
5. Limit concurrent introspection requests, use retries with backoff, and enforce explicit timeouts. Negative result caching (`active: false`), if needed, must also have its own TTL and policy.

Illustrating the TTL calculation concept for an `active: true` result with `exp`:

```text
remaining = exp - current_time - allowed_clock_skew
cache_ttl = max(0, min(max_introspection_cache_ttl, remaining))
```

`allowed_clock_skew` and `max_introspection_cache_ttl` are system-defined. The formula is a TTL-bounding principle, not complete code: the RS must still verify data types, current timestamp, `active` status, and audience/scope policies before using a cache entry.

## 10. When the Authorization Server or network fails

An opaque token system depends on verification capability from the AS whenever caches are unusable. Error paths must be designed explicitly:

| Scenario | Interpretation | Appropriate RS behavior |
| --- | --- | --- |
| AS returns `active: false` | Reliable verification result exists that the token is inactive. | Reject token; typically return `401`. |
| AS returns `active: true` but lacks required audience/scope | Conditions for granting access are not met. | Reject per corresponding token/permission error; do not guess default permissions. |
| Introspection times out / AS returns `5xx` | Token status has not been verified. | **Do not allow by default**; timeout, bounded retry, and report unavailable status (e.g., `503`). |
| Cache holds result within approved TTL | Previously verified data may be used within chosen limits. | Apply caching policy strictly and check object permissions; do not extend TTL indefinitely during AS errors. |
| Access rights change while cache is still valid | Token may be valid yet no longer permitted for the resource. | Apply current permission checks or risk-appropriate invalidation mechanisms. |

Helpful operational measures include **bounded short timeouts**, retries with backoff and jitter where appropriate, circuit breakers, rate limiting to avoid overloading the AS, monitoring introspection latency/error rates, and alerting when cached results are overly stale. Never log raw access tokens in metrics or logs.

If the business requires continuing to serve when the AS is disconnected, using stale verification results past TTL must be treated as an **explicitly approved risk decision**, scoped by endpoint type, duration, and revocation policy; it must never silently switch to "let every token pass."

## 11. HTTP status codes on verification failure

RFC 6750 describes common bearer token error responses:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

| Response | Common meaning | Client action |
| --- | --- | --- |
| `401`, missing token or `invalid_token` | Missing or unacceptable authentication credential. | Obtain or refresh access token if allowed, limiting retry attempts. |
| `403`, `insufficient_scope` | Token lacks sufficient scope for the operation. | Do not repeat the old token; consider requesting additional permissions if policy permits. |
| `403` due to resource permissions | Token may be valid, yet principal lacks permissions on the specific data. | Report insufficient permissions; do not treat refresh as a default fix. |
| `503` when verification system unavailable | RS cannot safely verify yet. | Handle service error; bounded retry, do not force re-login by default. |

Not every API exposes all error codes in `WWW-Authenticate`, and responses also depend on service design. What matters is distinguishing **invalid token**, **valid token with insufficient permissions**, and **unable to verify due to infrastructure failure**.

## 12. Common security risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Attacker obtains bearer access token | TLS on all hops, secure storage, no token logging, minimal lifetime and scope; consider DPoP/mTLS when needed. |
| Token for one API is used at another API | Specific audience/resource and audience verification at each RS. |
| API only checks `active` and grants all permissions | Check scope, audience, subject, and permissions on object, organization, tenant. |
| Confusing ID token or refresh token with access token | Separate token purposes and verify the exact token type accepted by the API. |
| Token revoked while introspection result remains cached | Bounded TTL, cache invalidation strategy, dedicated policy for sensitive operations. |
| AS failure causes API to skip authentication | Default to deny when verification basis is insufficient; return service error and use bounded fault tolerance. |
| Token leaked in browser | Defend against XSS, restrict third-party scripts, consider BFF keeping OAuth tokens on backend; do not treat `localStorage` as an XSS-proof secret store. |
| JWT payload mistaken for encrypted content | Understand signed JWTs usually only protect integrity; do not put secrets in readable claims. |

## 13. Practical scenario: token revoked mid-session

Suppose `sales-portal` receives an opaque bearer access token with scope `orders.read`, audience `orders-api`, and a 15-minute lifetime. The Resource Server caches introspection for at most 20 seconds.

1. **09:00:** Client calls `GET /orders/42`; RS introspects, AS returns `active: true`. RS verifies audience/scope, checks permissions on the order, and returns data.
2. **09:03:** Security team revokes the token after detecting suspected token exposure; AS changes token status to inactive.
3. **09:03:10:** If the RS still uses a valid cache entry created before revocation, it **may not immediately know** the token is invalidated. The window during which a revoked token may still be accepted must be determined by TTL policy and API sensitivity.
4. **When cache expires:** RS introspects again; AS returns `active: false`; RS rejects with `401`. Client needs a mechanism to obtain a valid new token or request re-authentication, without retrying the old token infinitely.
5. **If AS is disconnected** when the cache expires: RS must not treat timeout as `active: true`; return a service error per policy and continue protecting resources.

This scenario shows three factors that are always interconnected: **authorization decisions**, **freshness of token state**, and **verification resilience during infrastructure incidents**.

## 14. Self-check questions

1. Why does `token_type: Bearer` not indicate whether a token is a JWT or opaque?
2. Why is a token with `active: true` and `orders.read` still insufficient to read another user's order?
3. When the introspection endpoint times out, can the RS conclude the token has been revoked or is still valid?
4. Why can introspection caching delay the detection of revoked tokens?
5. How do refresh tokens and ID tokens differ from access tokens in intended use?
6. What data must an API verify before allowing an access token to access a resource?

**Key takeaway:** an access token is an authorization credential with a specific scope and lifecycle. With **opaque access tokens**, the Resource Server typically relies on **introspection** to learn token status, and must still check **audience, scope, and business permissions**. Overall security also depends on expiration, revocation, caching strategy, and behavior when the AS is unavailable.

**Reference standards:** RFC 6749 (The OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
