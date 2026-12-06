# Reference Tokens

> **Chapter:** Opaque Token Overview  
> **Focus:** What a reference token is, how it links to state at the Authorization Server, and how the Resource Server safely checks access permissions.

## 1. What Is a Reference Token?

In OAuth 2.0, an **access token** represents permissions granted by an Authorization Server (AS) to a client to access protected resources. OAuth 2.0 does not mandate that an access token be in JWT format or a specific structure. For the client, the access token value should be treated as an **opaque** string: the client receives the token, keeps it safe, and sends it to the Resource Server (RS), without decoding or inferring permissions from the token's characters.

A **reference token** is one way to implement an access token: the value held by the client acts solely as a **secret reference key (handle)** to authorization state managed by the AS. The token value itself does not need to contain `sub`, `scope`, `aud`, expiration time, or any directly readable claims. When verification is needed, the system looks up the information associated with that handle through the AS, typically using **OAuth 2.0 Token Introspection** (RFC 7662).

Hypothetical example:

```text
Client nhận:     access_token = "rft_Jq7sP9..."       (chuỗi không có ý nghĩa tự thân)
Authorization Server lưu:
  lookup_key     = HMAC-SHA256(access_token, secret_key)
  subject        = user-42
  client_id      = storefront-web
  audience       = https://api.example.com/orders
  scopes         = orders:read
  expires_at     = 2030-01-01T11:00:00Z
  revoked_at     = null
```

`rft_` is only an illustrative prefix for observation convenience; it **does not** create security. Security comes from the token being unpredictable, protected during storage and transit, along with the AS and RS properly validating state and usage permissions.

Several distinctions that are very easy to confuse:

- **Opaque** describes how the recipient must treat the token's content: do not rely on internal structure. **Reference** describes an implementation approach: using the token value to find metadata/state held by the AS. In practice, reference access tokens are usually random opaque strings; calling a string opaque does not necessarily guarantee there is a corresponding database record.
- **JWT** is a structured token format consisting of header, payload, and signature or corresponding protection mechanism. JWT access tokens often allow the RS to verify locally using the issuer's keys. Reference tokens usually require remote lookup. Both can serve as access tokens in OAuth 2.0.
- **Bearer** speaks to usage: whoever holds the token can present it to request access, barring additional bindings. Bearer/DPoP/mTLS and reference/JWT belong to different design dimensions.
- **`jti`** is a token identifier that may appear inside a JWT or metadata; `jti` by itself is not synonymous with the reference token string used by the client.

### When Should You Consider Reference Tokens?

For example, a system consists of one centralized AS and three APIs: `orders`, `payments`, and `inventory`. An account is locked or a login session is revoked mid-token lifetime. If the APIs always ask the AS about current status, the AS can reflect the revocation decision without waiting for a JWT to expire on its own. In return, each API depends on the availability, latency, and caching policy of the remote check step. This is the core trade-off when choosing reference tokens.

## 2. Components and Lifecycle

| Component | Responsibility |
| --- | --- |
| **Client** | Requests an access token via an appropriate OAuth flow, protects the token, and sends it to the API. Does not read or modify the token's content. |
| **Authorization Server (AS)** | Issues tokens, manages authorization state, lifetime, scopes, audience, revocation, and provides an access-controlled introspection endpoint. |
| **Token store** | Stores the mapping from a token's lookup identifier to metadata and state. Can be a database or other storage infrastructure managed by the AS. |
| **Resource Server (RS)** | Receives the token, calls the AS to determine validity when needed, then **itself** checks whether the token suits the API, operation, and business policy. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant TS as Token store
    participant RS as Resource Server (Orders API)

    C->>AS: Yêu cầu access token theo OAuth grant
    AS->>TS: Lưu định danh tra cứu và thông tin cấp quyền
    AS-->>C: access_token = opaque handle, token_type = Bearer
    C->>RS: GET /orders, Authorization: Bearer <token>
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>TS: Tra cứu, kiểm tra hạn và thu hồi
    TS-->>AS: Metadata và trạng thái
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra audience, scope và quyền nghiệp vụ
    RS-->>C: 200 nếu hợp lệ; nếu không trả 401/403
```

Typical lifecycle:

1. **Issuance:** The AS processes the OAuth grant and verifies granted permissions; generates a sufficiently unpredictable secret token value, associating it with metadata and expiration.
2. **Usage:** The client sends the access token in `Authorization: Bearer ...` over HTTPS to the intended RS.
3. **Verification:** An RS authorized by the AS introspects, or uses validly cached introspection info per system policy.
4. **Authorization:** The RS confirms the token is intended for this exact resource and has permission to perform the specific operation; only then does it apply business rules such as order ownership.
5. **Expiration or revocation:** The AS marks the token inactive; subsequent introspections reflect the new status. If the RS uses caching, revocation effect may be delayed until the cache expires or is actively invalidated.

### Metadata to Keep at the AS

A token store design might have the following fields (this is an **illustrative model**, not a mandatory OAuth schema):

| Field | Role |
| --- | --- |
| `token_lookup_hash` | Lookup fingerprint computed from the handle; avoids storing raw access tokens unnecessarily. |
| `subject_id` | Identity of the user or represented subject if the grant has a corresponding subject. With client credentials, there may be no end user. |
| `client_id` | The client that was issued the token. |
| `audiences` | Resource Servers/APIs permitted to accept the token. |
| `scopes` | Set of granted permissions, e.g., `orders:read`, `orders:write`. |
| `issued_at`, `not_before`, `expires_at` | Issuance, validity start (if any), and expiration timestamps. |
| `revoked_at`, `grant_id` | Revocation status and link to the session/grant to support policy-based revocation. |
| `binding` (if any) | Data binding the token to a key/certificate for mTLS or DPoP, which must be checked accordingly on use. |

Because a reference token can be used like a temporary password, the AS should generate the handle using a **cryptographically secure random number generator (CSPRNG)**. For instance, 32 random bytes (256 bits) `base64url`-encoded is an implementation choice with a large safety margin; this number is a design recommendation, not a mandatory size for all OAuth tokens. Do not generate tokens from database auto-increment numbers, timestamps, usernames, or predictable strings.

To mitigate the impact of storage leaks, the AS can store only `HMAC-SHA-256(token, lookupKey)` as the lookup key, then recompute this value during introspection. The HMAC key must be protected and have a rotation strategy; do not log raw tokens or embed tokens in URLs. The AS must still protect metadata and backups because they represent user access permissions.

## 3. Resource Server Verification via Introspection

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) defines an endpoint for the RS to query the AS about token status and metadata. The RS sends an **HTTP POST**, puts the token in an `application/x-www-form-urlencoded` body, and authenticates to the AS using a system-permitted mechanism (e.g., client authentication, mTLS, or an AS-supported mechanism).

The illustrative request below uses a service account dedicated to introspection. Environment variables are system-configured secrets, **not** the user's access token:

```bash
curl --request POST 'https://auth.example.com/introspect' \
  --user "${INTROSPECTION_CLIENT_ID}:${INTROSPECTION_CLIENT_SECRET}" \
  --header 'Accept: application/json' \
  --data-urlencode 'token=<OPAQUE_ACCESS_TOKEN>' \
  --data-urlencode 'token_type_hint=access_token'
```

`token` is a required parameter; `token_type_hint` is an optional hint for the AS to optimize lookup, **not** proof that the token belongs to that type. Specify the introspection address from trusted configuration: never take the endpoint from the token or a client-sent URL. This channel needs HTTPS, server certificate verification, and per-RS access control.

**Example active token response:**

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "user-42",
  "scope": "orders:read orders:list",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

In RFC 7662, the **`active` field is required**; metadata fields such as `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and `iat` are optional depending on implementation. `scope`, if present, is a space-separated string of scopes; `exp` and `iat` are Unix time in seconds. Therefore, the RS needs to clearly agree with the AS on the required fields for its policy. If the API requires an audience but introspection does not provide a trusted audience, the API must not assume the token belongs to it.

**Example expired, revoked, non-existent token, or RS not permitted to know token status:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` in the example **only means the introspection request was validly processed**, not that the access token is valid. Per RFC 7662, the AS should not disclose why the token is inactive or its metadata in an `active: false` response. If the RS uses wrong credentials to call the endpoint, the AS may return `401` for the **introspection call**; this is a service-to-service authentication error, distinct from the user's token being invalid.

### Three Verification Layers Before Allowing Access

Introspection answers whether the token is active and provides permission context; **`active: true` is not enough to execute any API**.

| Layer | Question to answer | Example |
| --- | --- | --- |
| **Validity** | Is the token managed by a trusted AS, within its valid start time, not expired/revoked, and meeting token bindings? | `active === true`; `exp` is still in the future; check binding if using bound tokens. |
| **Right target** | Was the token issued for this exact RS? | `aud` contains `https://api.example.com/orders`; `iss` matches the configured AS when this claim is provided. |
| **Right permissions** | Do the scope and business conditions allow the requested operation? | `orders:read` allows reading per policy, does not grant `orders:write`; users only view their own orders. |

Suppose a client holds a token with `scope = "orders:read"` and `aud = "https://api.example.com/orders"`:

- `GET /orders/123` on Orders API: may be allowed if the token is active, has the right audience, **and** the user has permission to view order `123`.
- `POST /orders`: rejected for lacking `orders:write`, even though the token is active and has the right audience.
- `GET /payments/123` on Payments API: rejected because the token is not intended for Payments API's audience, even if a scope shares the same name.

In the OAuth bearer token context, the convention per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) is to return `401` with error `invalid_token` when the token is invalid, and `403` with error `insufficient_scope` when the token is valid but lacks scope. Business rules may need specific handling so as not to leak the existence of other users' resources.

### Example Authorization Filter at the Resource Server

The following JavaScript pseudocode focuses on the **authorization decision**, assuming `introspectWithTimeout` is already implemented with HTTPS, RS authentication, and a bounded timeout:

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

async function checkReadOrders(authorizationHeader) {
  const match = /^Bearer ([A-Za-z0-9._~+\/-]+=*)$/.exec(
    authorizationHeader ?? ""
  );
  if (!match) return { status: 401, error: "invalid_token" };

  let tokenInfo;
  try {
    tokenInfo = await introspectWithTimeout(match[1]);
  } catch {
    // Mạng lỗi, timeout, HTTP lỗi hoặc dữ liệu introspection không tin cậy.
    return { status: 503, error: "authorization_service_unavailable" };
  }

  if (tokenInfo.active !== true) {
    return { status: 401, error: "invalid_token" };
  }

  const audiences = Array.isArray(tokenInfo.aud)
    ? tokenInfo.aud : [tokenInfo.aud];
  const now = Math.floor(Date.now() / 1000);

  if (
    tokenInfo.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isFinite(tokenInfo.exp) || tokenInfo.exp <= now
  ) {
    return { status: 401, error: "invalid_token" };
  }

  const scopes = new Set((tokenInfo.scope ?? "").split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { status: 403, error: "insufficient_scope" };
  }

  // Sau bước này vẫn phải kiểm tra quyền sở hữu đơn hàng.
  return { status: 200, principal: tokenInfo.sub ?? tokenInfo.client_id };
}
```

This snippet illustrates a **strict introspection contract**: Orders API requires receiving all of `iss`, `aud`, and `exp`. In real implementations, the RS needs to confirm these fields are always issued by the AS, use appropriate authentication libraries/middleware, verify DPoP/mTLS bindings if any, and only return `200` after business processing succeeds. Do not take `sub` as proof of resource ownership without looking up the corresponding permissions.

## 4. Scope, Audience, and Authorization Context

**Scope** describes the permissions granted by the AS; **audience** identifies the token recipient. The two factors answer different questions: "what can be done?" and "where can it be done?". A token with `orders:read` intended for Orders API is not automatically valid at Payments API.

In multi-API systems, audience should be specified when requesting a token, for example using the [Resource Indicators for OAuth 2.0 (RFC 8707)](https://www.rfc-editor.org/rfc/rfc8707.html) mechanism when supported by the AS. Then the AS issues the token with the exact recipient, and the RS matches audience upon verification and only interprets scopes belonging to its own policy. Do not reuse the same broad-permission token across all services when narrower tokens can be issued.

**Some easily overlooked cases:**

1. `scope` is returned as a **string**, not a JSON array per the RFC 7662 standard definition; split on whitespace and match each scope intact. `orders:read-all` is not equivalent to `orders:read` unless explicitly specified by policy.
2. `active: true` does not prove the user still has permission to view a specific object in the application; the RS must check ACL, tenant, owner, or current business policy.
3. With the `client_credentials` flow, the token may represent an application/service without an end-user `sub`; do not design logic requiring a user to always exist.
4. The AS may limit which metadata each RS can view; the same token can yield different introspection responses depending on the caller and privacy policies.
5. If using **sender-constrained tokens** (mTLS or DPoP), the RS must check proof of key/certificate possession per the corresponding mechanism; `active: true` alone does not replace this verification step.

## 5. Revocation and Caching: State Freshness

Reference tokens are convenient when the AS needs centralized state management. For example, an administrator revokes an access token suspected of exposure:

```text
10:00:00  AS cấp token, hết hạn lúc 10:30
10:01:00  RS introspect: active=true; cache kết quả 30 giây
10:01:05  AS thu hồi token
10:01:06  RS sử dụng cache cũ -> vẫn có thể chấp nhận token
10:01:30  Cache hết hạn, RS introspect lại -> active=false
```

This is why **centralized revocation capability does not mean instant revocation across all RSs**. In the example, the delay can be almost 25 seconds; actual delay depends on TTL, cache timing, distributed infrastructure, and invalidation mechanisms. Mitigation approaches include short TTLs, reliable push invalidation, or per-request introspection for sensitive operations.

### Safe Caching Principles

- Cache **valid introspection responses**, using a protected key derived from the token (such as HMAC), factoring in issuer/RS context when the system has multiple ASs or varying introspection permissions. Do not write raw tokens to logs, metrics, or exposable cache keys.
- TTL of `active: true` results must be **no longer than the token's remaining lifetime**. When `exp` is present, one can choose `TTL = max(0, min(configured_TTL, exp - now - safety_margin))`; if `exp` is missing, there must be a clear policy, usually a very short TTL or rejection for APIs mandating expiry.
- Even when using a cache, the RS must still check `exp`, audience, and scope on every request. Caching metadata does not mean caching authorization results for all resources.
- Do not cache network errors or HTTP `5xx` as an `active: true` result. If caching `active: false`, set a very short TTL and evaluate impact on system load/anti-abuse capability.
- Protect cached data because introspection can carry `sub`, `client_id`, scopes, or other sensitive info. Cache deletion mechanisms can be used when revoking tokens, changing account states, or changing permissions.
- Measure cache hit rates, introspection response times, `active: false`, upstream errors, and revocation delay; do not export raw tokens to monitoring systems.

**The TTL selection trade-off:** An API needs to reflect account lock commands almost instantaneously. A 5-minute cache is inappropriate without a reliable invalidation channel; a 5–15 second cache reduces revocation lag but increases AS call volume. There is no universal optimal TTL: acceptable product limits must be defined and real load measured before choosing.

## 6. Error Handling and Availability

With reference tokens, the AS/introspection and token state store sit on the authentication path. If both depend on an unredundant database, a database outage can prevent APIs from verifying uncached tokens.

| Situation | Safe RS behavior | Notes |
| --- | --- | --- |
| Missing token or malformed token | `401 Unauthorized` | May return `WWW-Authenticate: Bearer`. |
| Introspection succeeds, `active: false` | `401 Unauthorized` | Do not disclose whether the token expired, was revoked, or does not exist. |
| Token active but wrong audience/issuer or expired per policy | Reject, usually `401` with `invalid_token` | Do not trust `active` in place of RS policy. |
| Token active, right audience, but missing scope | `403 Forbidden` with `insufficient_scope` | Do not infer permissions from a similar-looking scope. |
| Introspection timeout, network error, `5xx` response, configuration or RS auth error | **Do not allow access based on unverifiable results**; usually return `503` | Distinguish infrastructure outages from invalid user tokens. |
| Cache still valid per TTL and incident policy | May use cached data for permitted operations | Only within defined risk limits; never use expired data. |

To reduce outage impact, systems can configure short timeouts, connection pooling, few retries with a bounded time budget, circuit breakers, load shedding, valid caching, and redundant AS/token store deployments. Avoid "retry storms" that make an overloaded AS harder to recover. Most importantly, **do not switch to allowing all access** when introspection fails; for sensitive operations, the default policy must be to deny when verification fails.

Some systems place introspection at the API Gateway to reduce integration points. If doing so, backend APIs must only trust authentication results forwarded by the gateway over a protected internal channel, and not trust `X-User-*` or `X-Scope-*` headers sent directly by external clients.

## 7. Security in Reference Token Design

| Risk | Measure |
| --- | --- |
| **Token guessing or scanning** | Random handles via CSPRNG, sufficiently high entropy; rate-limit and monitor introspection abuse. |
| **Bearer token theft and replay** | HTTPS between all parties; do not put tokens in query strings, URLs, logs, analytics, or error messages; consider mTLS/DPoP if replay protection is required. |
| **Token store leakage** | Avoid storing raw tokens when unnecessary; store lookup identifiers via hash/HMAC and protect keys, metadata, and backups. |
| **Introspection endpoint abuse** | RS must authenticate and be authorized; apply least privilege, rate limits, monitoring, and return no extra metadata when `active: false`. |
| **Token used on wrong API** | Enforce audience and minimum scope; RS verifies its own audience and per-endpoint permissions. |
| **Stale revocation state** | Short TTL, invalidation, absolute expiry; choose dedicated policies for high-risk operations. |
| **AS or network failure** | Timeouts, redundancy, bounded retries, and fail closed; do not turn introspection errors into access rights. |
| **Wrong business authorization** | After token verification, still check owner, tenant, role/ACL, and resource state. |

`refresh_token` and `access_token` must be clearly distinguished: refresh tokens are used in the workflow for obtaining new tokens at the AS, and must not be accepted as access tokens to call APIs. When revoking a grant or refresh token, the effect on related access tokens depends on AS policy and how it implements [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html); do not assume all issued access tokens are automatically invalidated instantaneously at every RS.

## 8. Comparing Reference Tokens with JWT Access Tokens

| Criterion | Reference access token | Self-verifying JWT access token at RS |
| --- | --- | --- |
| Value held by client | Usually a random opaque string, used only as a handle. | Structured string, may contain claims and signature. Client must still treat token as opaque per OAuth convention. |
| How RS verifies | Usually introspects or calls a trusted lookup mechanism; requires AS/token state. | RS usually checks signature, issuer, audience, expiry, and claims locally using trusted keys. |
| Revocation before expiration | AS can update state centrally; lag depends on caching and distributed info. | If only checking signature locally, token usually stays valid until expiration; requires denylist, introspection, or other mechanisms for early revocation. |
| Latency and load | Adds network queries and AS load, mitigated by caching/proper infrastructure. | Local checks usually have less per-request network dependency, but require key distribution and rotation. |
| Metadata exposure via token value | Handle does not necessarily reveal identity or permissions when inspecting the string. | Standard JWT payloads are readable even when signed; signing does not mean encryption. |
| Suitable when | Centralized state management, flexible revocation, and avoiding embedding metadata in tokens are needed. | Distributed verification, high traffic, or reducing AS call dependency on the processing path is needed. |

These are two architectural choices, not one choice always safer than the other. Security quality depends on the entire token lifecycle, how permissions are scoped, keeping secrets, validating issuer/audience, lifetimes, and incident handling policies. Introspection per RFC 7662 can also apply to structured tokens, not exclusively reference tokens.

## 9. Design Decision Example: Orders API

Suppose a sales system has `Auth Service`, `Orders API`, and `Payments API`.

**Requirements:** When an employee leaves, order access must be revoked quickly; order creation/refund endpoints are high-risk; the API has high traffic and cannot depend on a single AS without redundancy.

A reasonable design could be:

1. The AS issues random, short-lived reference access tokens, solely with the Orders API audience and scopes granted as needed.
2. The AS stores state supporting token/grant-based revocation; deploys token store and introspection with redundancy, authenticating each RS with least privilege.
3. Orders API checks `active`, issuer/audience, expiry, scope, and data ownership; Payments API rejects tokens intended for Orders API.
4. For less sensitive read APIs, use short-TTL introspection caching bounded by `exp`. For high-risk actions, lower TTL or require fresh state checks and apply additional business policies.
5. When revoking employee permissions, the AS updates state; the system actively clears caches or accepts a defined and measured maximum latency.
6. If introspection is down and no valid cached data exists per policy, the API returns a temporary error instead of allowing unverified requests.

The main benefit of this design is **centralized authorization state control** and avoiding claim exposure in the token string. The main cost is the **runtime dependency path** to the AS and cache consistency challenges. Those exact two points must be factored into the architecture's latency, availability, and revocation time targets.

## 10. Key Takeaways and Common Misconceptions

> **A reference token is a secret used to look up permissions, not the authorization decision itself.** The AS confirms status and provides context; the RS is responsible for deciding whether a specific request is permitted.

- **“The token string looks random so it must be valid.”** False. Format does not prove validity; verification from a trusted source is required.
- **“Introspection returned HTTP 200 so let it pass.”** False. You must inspect `active`, audience, scope, expiry, and other constraints.
- **“`active: true` means the user can do anything.”** False. The token might lack scope, have the wrong audience, or fail object-level permissions.
- **“Reference tokens revoke immediately regardless of cache duration.”** False. The RS can continue using stale metadata until the cache is invalidated or expires.
- **“Since the token can't be decoded, it doesn't need to be kept secret.”** False. A stolen bearer token can still be used as access credentials until expired/revoked.
- **“If the AS doesn't respond, temporarily accept the request.”** False. Without sufficient proof to verify, follow the designed security policy, denying by default.

### Standard Reference Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access token concepts and lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): requests, responses, `active`, metadata, security requirements, and caching.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): passing bearer tokens over HTTP, `invalid_token` and `insufficient_scope` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint and semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying target resources for tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): options for binding tokens to the presenter.
