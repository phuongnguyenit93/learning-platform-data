# Granted Lifetime

## 1. What problem does granted lifetime solve?

When the **Authorization Server (AS)** issues an OAuth 2.0 **access token**, the AS must determine the time window during which the token can be accepted. That decision is called the **granted lifetime** (*issued lifetime*, *token lifetime*, often configured as *time to live* — TTL). A token living too long expands the window in which an attacker can use a leaked bearer token; a token living too short can force the Client to request tokens too often, increasing AS load and disrupting the experience.

For example, a task management app receives an **opaque access token** `opq_a7f_example` with `expires_in=300`. The value `300` means **300 seconds** per token response rules, equivalent to about **5 minutes**. The API cannot inspect the string `opq_a7f_example` to know its lifetime. The API normally verifies validity via **token introspection** and serves requests only when the token is active, issued for the right audience, and holds sufficient scope.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, granted lifetime must be understood across the entire system:

- **The AS decides and records** lifetime upon token issuance according to Client, grant, audience, scope, and risk policy.
- **The Client receives expiration info**, scheduling new token requests or appropriate authorization flows; the Client must not self-extend the token by modifying metadata.
- **The Resource Server (RS) checks validity** via introspection for opaque tokens and enforces scope, audience, lifetime, and business permissions.
- **Introspection caching and revocation mechanisms** determine how long the RS may continue trusting an already-checked status, even after the AS has revoked the token.

> **Principle:** granted lifetime is the **upper bound on how long a token may be valid**, not a guarantee the token will always be accepted until expiration. A token can still be revoked, restricted by policy, or rejected for wrong audience, insufficient scope, or missing data access permissions.

## 2. Time-related terminology

| Term/field | Meaning | Notes |
|---|---|---|
| **Issued lifetime / TTL** | Duration the AS intends to grant the token, e.g. 300 seconds. | This is an issuance policy and may vary by Client, audience, scope, and grant. |
| **`expires_in`** | Field in an OAuth 2.0 token response indicating access token validity duration in **seconds**. | RFC 6749 recommends returning this field; if absent, the AS must provide lifetime by other means or a documented default value. |
| **`exp`** | Timestamp when the token expires, usually **Unix timestamp in seconds** when appearing in JWT or introspection. | Do not confuse with milliseconds; check whether the data is trustworthy. |
| **`iat`** | *Issued at*: timestamp when the token was issued, usually in Unix epoch seconds. | Does not replace `exp`; may be omitted in introspection. |
| **`nbf`** | *Not before*: timestamp before which the token must not be accepted if supported by the AS/profile. | Used when intentionally delaying activation; do not assume every token has `nbf`. |
| **Activation time** | Time when the token begins being valid per policy. | May match issuance time or be later if `nbf` exists. |
| **Expiration** | Time after which the token is no longer permitted for use due to expiry. | A token can also lose validity **earlier** due to revocation. |
| **Revocation** | AS proactively makes the token unacceptable before natural expiration. | With opaque tokens, fresh introspection may reflect `active=false`. |
| **Clock skew** | Clock difference between AS, Client, RS, and cache servers. | Synchronize clocks and bound tolerance, avoiding extending lifetime beyond policy. |
| **Refresh token lifetime** | Lifespan policy of a refresh token, if the AS issues refresh tokens. | Differs from access token; may have absolute limit, inactivity limit, or rotation. |
| **Introspection cache TTL** | Duration the RS keeps a verification result received from the AS. | **Not synonymous** with the granted lifetime of the access token. |

### 2.1. Numbers representing distinct concepts

Suppose the AS issues a token at **10:00:00** with a 300-second lifetime and no delayed start:

```text
issued_at      = 10:00:00
issued_lifetime= 300 seconds
expires_at     = 10:05:00
client.expires_in = 300 (được báo tại token response)
rs_cache_ttl   = 10 seconds (theo chính sách RS)
```

- The token can be accepted prior to **10:05:00**, if unrevoked and all permission conditions pass.
- The RS only caches `active=true` for at most 10 seconds in the example, **not** 300 seconds.
- If the AS revokes the token at 10:02:00, token state at the AS is no longer active even though `expires_at` is 10:05:00.
- The Client can renew the token before 10:05:00 to avoid mid-flight expiration; **the Client must not edit `expires_in` from 300 to 3600 and treat the token as living longer**.

## 3. Who decides the granted lifetime?

The **Authorization Server** is where permissions and issued lifetime are decided. **The Client may express needs**, yet a client-sent parameter must not automatically become the granted TTL unless the AS has a permitted contract and policy. The RS must not treat client-sent headers like `X-Token-TTL: 3600` as proof the token remains valid.

The AS typically evaluates concurrently:

| Factor | Question the AS must answer | Possible effect on TTL |
|---|---|---|
| **Client type** | Public Client or confidential Client? How securely can it store tokens? | Clients with weaker storage may need shorter TTLs and secure refresh mechanisms. |
| **Grant type** | Authorization Code + PKCE, Client Credentials, Device Authorization, or another grant? | User/service permissions and how tokens are re-requested shape the decision. |
| **Audience / target resource** | Which API is the token intended for? | Sensitive APIs or high-value data may require tighter TTLs. |
| **Granted scope** | Only `tasks:read`, or also `tasks:delete`, `payments:write`? | Privileged scopes typically need short lifetimes and fast revocation capability. |
| **Session risk** | Trusted device, strong authentication, risk conditions? | Lifetimes and re-authentication requirements may differ. |
| **Tenant/org policy** | Are there compliance rules or revocation SLAs? | Sets maximum lifetimes and refresh/revoke rules. |
| **AS availability** | Can Clients obtain new tokens when old ones expire? | Redundancy and error handling must be designed, rather than issuing overly long TTLs out of outage fear. |
| **Stolen-token mechanism** | Bearer or sender-constrained (mTLS/DPoP)? | Replay protection affects the risk model, yet does not replace proper TTLs. |

**There is no single mandatory default TTL for all access tokens in OAuth 2.0.** Examples like 5, 10, or 15 minutes commonly seen in products are configurations, **not requirements of the standard**. Actual decisions must be based on risk assessment, business requirements, and load testing.

### 3.1. An illustrative issuance policy

```yaml
# Chỉ là chính sách nội bộ minh họa, không phải schema OAuth 2.0
tokenIssuancePolicy:
  defaultAccessTokenTtlSeconds: 600
  audienceRules:
    https://tasks-api.example.com:
      maxAccessTokenTtlSeconds: 600
    https://payments-api.example.com:
      maxAccessTokenTtlSeconds: 120
  scopeRules:
    tasks:read:
      maxAccessTokenTtlSeconds: 600
    tasks:delete:
      maxAccessTokenTtlSeconds: 120
    payments:write:
      maxAccessTokenTtlSeconds: 120
  maxPublicClientTtlSeconds: 300
  refreshPolicy:
    rotationRequiredForEligiblePublicClients: true
```

Suppose a public Client requests `tasks:read` for Tasks API; the policy above may select `min(600, 600, 600, 300) = 300` seconds. If a confidential Client requests `tasks:delete`, this scope has a 120-second ceiling. Taking `min` only illustrates a **TTL ceiling mechanism**: real policies also include conditional rules, such as blocking token issuance when authentication is insufficiently strong.

**Important:** TTL ceiling configuration applies to **actually granted scopes** and actual token audience, not merely client-claimed requested scopes.

## 4. How does the AS issue lifetime?

At token issuance time, the AS should build a consistent issuance outcome:

1. **Verify grant** and Client, e.g., authorization code bound to PKCE or client authentication in Client Credentials.
2. **Decide actual granted permissions:** scope, audience, subject, and policy limits.
3. **Select validity period:** compute `issued_at`, start time if any, and `expires_at` using the AS's trusted clock.
4. **Create token:** generate a high-entropy opaque string and link it to server-side metadata/state per design.
5. **Persist state and publish result:** persist completely before the token can be introspected, avoiding returning a token the RS cannot check.
6. **Respond from token endpoint:** send access token and lifetime info over HTTPS; mark sensitive responses non-cacheable.

### 4.1. Authorization Code + PKCE example

The Client exchanges an authorization code issued by the AS under the Authorization Code flow, alongside `code_verifier`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ac_demo&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=tasks-web&code_verifier=cv_demo
```

The example Client is a public client; a confidential client must authenticate as required by the AS. `ac_demo` and `cv_demo` are only placeholders; real PKCE needs a sufficiently random `code_verifier` bound to the earlier authorization request.

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_73B_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_A2_example"
}
```

In this response:

- `expires_in=300` means **300 seconds**, not a timestamp.
- `scope=tasks:read` is the **actual granted scope**; it may be smaller than initially requested.
- `refresh_token` is optional; not every grant/Client receives one.
- `access_token` is an opaque value: the Client cannot deduce time/scope by decoding the string.

**Actual lifetime is not extended by caching or the Client UI.** The AS's Token Store/verification logic still retains the expiration timestamp and can reject the token early.

### 4.2. Client Credentials example

For a backend running periodic jobs with no direct user:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-id-va-secret-demo>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=system-jobs%3Aread
```

The response may be:

```json
{
  "access_token": "opq_svc_7T_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "system-jobs:read"
}
```

In Client Credentials, the AS evaluates the **service/Client's** permissions; `sub` does not implicitly have to be a user. RFC 6749 recommends **not issuing a refresh token** for this grant: the Client can authenticate at the token endpoint to request a new access token when needed. Client Credentials TTL is not automatically longer or shorter than Authorization Code: it must be based on AS policy and service risk.

## 5. Distinguishing `expires_in`, `exp`, `iat`, and `nbf`

This is a very easy mistake when integrating across multiple languages, frameworks, or verification mechanisms.

### 5.1. `expires_in` is a duration

In an OAuth token response, `expires_in` carries the **number of seconds of access token lifetime** as communicated by the AS:

```json
{
  "access_token": "opq_demo",
  "token_type": "Bearer",
  "expires_in": 900
}
```

`900` seconds equals **15 minutes**. The Client must not treat `900` as a Unix timestamp or 900 milliseconds. When scheduling refresh, the Client should use a monotonic clock or response receipt time plus a safety margin; if possible, measure from request send time to avoid **overestimating remaining lifetime** due to network latency.

If the AS does not return `expires_in`, the Client must use the lifetime mechanism documented by the AS, never assuming the token lives forever.

### 5.2. `exp` is an absolute timestamp

In JWTs and introspection metadata per RFC 7662, `exp` is normally **NumericDate/Unix epoch seconds**. With metadata reliably provided by the AS:

```json
{
  "active": true,
  "iat": 1893455700,
  "exp": 1893456000,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com"
}
```

The difference between the two values in the example is:

```text
1893456000 - 1893455700 = 300 giây
```

This is illustrative data; **do not compute TTL as `exp - iat` in every system**. The AS may set `nbf` later, shorten validity, apply flexible policies, or omit `iat` in introspection.

The key rule at the RS is **never accept after the expiration timestamp** per the verification contract. For opaque tokens, `active` from the AS is a necessary condition; if the RS also receives `exp`, it must respect that deadline.

### 5.3. `nbf` and start time

If a token has `nbf`, the RS must not accept the token **before** that timestamp, aside from a small configured clock-skew leeway per profile. For opaque tokens, the AS normally includes the `nbf` check when computing `active`; the RS can check additionally if receiving that field per contract.

There is no need to put `nbf` in every token. If the AS issues a token for immediate use, the start time can be issuance time.

### 5.4. Table of units and data sources

| Field | Common location | Value type | Trusted source |
|---|---|---|---|
| `expires_in` | Token response | Seconds (duration) | Returned directly by AS to Client over trusted token endpoint. |
| `exp` | Introspection/JWT | Unix timestamp in seconds | Metadata from AS or signature- and profile-verified JWT. |
| `iat` | Introspection/JWT | Unix timestamp in seconds | AS/verified claims. |
| `nbf` | Introspection/JWT | Unix timestamp in seconds | AS/verified claims. |
| HTTP `Date` | HTTP response when provided | HTTP-date time | May aid estimating latency/clock skew but does not replace token expiry. |

**Do not** compare `exp` directly against JavaScript `Date.now()` (milliseconds) without unit alignment. Example:

```javascript
// Ví dụ kiểm tra đơn vị, không thay cho validator của Resource Server.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);
const remainingSeconds = Math.max(0, expSeconds - nowSeconds);
```

Real RSs should use vetted OAuth/JWT libraries; never trust a JWT payload merely because JavaScript code can extract `exp`.

## 6. Token Store and the lifetime of opaque reference tokens

A common implementation is a **reference opaque token**: the AS creates a random secret string and links it to a server-side state record. Example logical schema:

| Internal field | Illustrative value | Role |
|---|---|---|
| `token_digest` | HMAC/digest of token | Enables lookup without storing raw tokens in easily readable storage when architecture supports it. |
| `client_id` | `tasks-web` | Client that received the token. |
| `subject_id` | `user-42` | Subject of the token in user-involved grants. |
| `scope` | `tasks:read` | Actual granted permission set. |
| `audience` | `https://tasks-api.example.com` | Resource where the token is permitted for use. |
| `issued_at` | UTC timestamp | Issuance time. |
| `not_before` | UTC timestamp or `null` | Condition to begin validity. |
| `expires_at` | UTC timestamp | Expiration deadline. |
| `revoked_at` | `null` or timestamp | Early invalidation when needed. |
| `grant_id` | `grant-42` | Links authorization/refresh grant per design. |

This is **not** an RFC-mandated schema. Opaque tokens do not necessarily have to be database-backed reference tokens; the AS may implement them using other storage/formats. The security requirement is that the AS can evaluate whether a token remains active and provide consistent metadata to RSs authorized to introspect.

### 6.1. Evaluating status at the AS

Illustrative pseudocode:

```text
function isActiveToken(record, now, currentPolicy):
    if record does not exist:
        return false
    if record.revokedAt is not null:
        return false
    if now >= record.expiresAt:
        return false
    if record.notBefore is not null and now < record.notBefore:
        return false
    if record.grantOrClientIsDisabledUnderPolicy(currentPolicy):
        return false
    return true
```

Pseudocode only illustrates the idea. The AS may apply additional tenant policies, subject status checks, or authorization grant limits. The AS returning `active=true` does not automatically grant access to **every RS**; the RS still checks audience, scope, and business permissions.

### 6.2. Persisting the token before returning to the Client

Distributed systems must prevent a situation where the AS returns a token and the RS immediately introspects it before replicas/the token store see the record. Durable writes before responding, consistency design, or proper routing can be used. If a token is issued with an HTTP 200 response while the AS has not yet persisted state internally, that is a token issuance bug, never something to “temporarily allow” at the RS.

### 6.3. Cleaning up records after expiration

A token can be rejected **before** cleanup jobs physically delete expired records. Do not delete immediately if audits, revocation tombstones, or grant links are still needed. Likewise, never treat the mere existence of a record as an active token: **`expires_at` remains a validity condition**.

## 7. Resource Server verifies lifetime via introspection

The RS receives an opaque token via the Bearer header:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_73B_example
```

The RS sends an introspection request to the trusted AS using the RS's own credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_73B_example&token_type_hint=access_token
```

When the token is active, the AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

When the token is expired, revoked, or unacceptable, typical response:

```json
{
  "active": false
}
```

Per **RFC 7662**, `active` is required; `exp`, `iat`, `scope`, `aud`, and other metadata may be absent or restricted by the AS due to information policy. Therefore:

- The RS **must not assume `exp` is always present** in every introspection response.
- If the integration contract requires `exp` yet the AS omits it, the RS must **reject per policy/flag an integration error**, never inventing an arbitrary expiry.
- If the AS does not provide `exp` yet RS policy still permits relying on `active`, the introspection cache must have a short, explicitly bounded TTL matching risk; never cache `active=true` indefinitely.
- The RS must match **exact trusted issuer, audience, scope, and business permissions**. `active=true` alone is insufficient to call the API.

Never let the Client pass `X-Expires-At` or `X-Token-TTL` to have the RS extend expiry. Metadata is trustworthy only when received from an authenticated/authorized AS or approved verification source.

### 7.1. Lifetime at the AS versus lifetime observed by the RS

With opaque tokens, the AS can change state immediately upon revocation, yet an RS using an **introspection cache** may keep trusting `active=true` until cache expiry or invalidation. Consequently:

- **Token lifetime** determines the final deadline.
- **Revocation** can terminate permissions early.
- **Cache TTL** bounds the freshness of verification results at the RS.
- **Propagation delay** (when using invalidation/replication events) can affect when all RSs consistently see the token is no longer active.

Latency from when the AS confirms revocation until RSs stop accepting the token must be tested against the product SLA.

## 8. Introspection cache TTL: never extend token lifetime

An RS calling introspection for every request can increase latency and AS dependency. Controlled caching reduces load yet must stay bounded within the actual validity period.

If the AS provides a trusted `exp`:

```text
now                    = current_time_at_RS
remaining_lifetime     = exp - now
positive_cache_ttl     = max(0, min(policy_cache_ttl, remaining_lifetime - safety_margin))
```

Where `safety_margin` is a short guard margin for clock/latency requirements, not a license to extend the token. If negative results `active=false` are cached, there must be a **separate negative cache policy**, potentially shorter depending on risk and how the AS handles inactive tokens.

**Example:**

| Context | Token remaining time | RS policy TTL | Appropriate positive cache TTL |
|---|---:|---:|---:|
| Token has 5 minutes left | 300 seconds | 20 seconds | Up to 20 seconds, minus safety margin if any. |
| Token nearing expiry | 8 seconds | 20 seconds | Up to 8 seconds, usually shorter due to safety margin. |
| Token expired | 0 seconds | 20 seconds | 0 seconds; do not cache positive status. |
| Missing `exp` | Undetermined from response | 20 seconds | Per appropriately conservative separate policy and AS contract. |

**Do not use client-sent `expires_in` to decide RS caching.** The RS relies on trusted AS metadata or its own verification contract.

### 8.1. Cache keys, context, and consistency

Cache keys should not be just `token → allowed=true` shared across all APIs. Distinguish AS/tenant source and introspection client privilege, while re-checking audience/scope **on every request**:

```text
cache key (khái niệm):
  secure_token_digest + trusted_AS_partition + introspection_visibility_context

cache value:
  active, aud, scope, iss, exp, verified_at, cache_deadline

on API request:
  get verified metadata
  require cache not expired
  require current API audience
  require required scope and resource permission
```

If an RS caches an `allowed=true` conclusion for Tasks API and reuses it for Billing API, a token could be accepted with the wrong audience. If scope/permissions change, the cache must have an appropriate TTL or invalidation.

### 8.2. Race between expiration/revocation and cache

Suppose the RS sends introspection at 10:01:59, and the AS returns `active=true` right before the token is revoked at 10:02:00; the response arrives at the RS after the invalidation event. If the RS writes the stale cache unchecked, the token could continue being accepted. Designs can use versions/epochs, cache generations, durable invalidation, or short TTLs to bound this case.

Lost invalidation events must also be accounted for: **cache TTL** is the last line of defense if proactive update mechanisms fail, unless online status queries are mandatory.

## 9. Refresh tokens and login session lifetime

An **access token** is proof for calling the RS over a short duration. A **refresh token**, if issued by the AS, helps the Client request new access tokens without always forcing the user through the full authorization flow again. Both tokens have **different lifetimes and risks**.

### 9.1. Refresh tokens have no universal standard TTL

OAuth 2.0 does not mandate how long every refresh token must live. The AS may apply:

- **Absolute lifetime:** unusable after a fixed timestamp, even if the Client remains active.
- **Idle timeout / inactivity lifetime:** expires if unused within the permitted period.
- **Refresh token rotation:** on every refresh, the AS issues a new token and invalidates the previous token per policy.
- **Sender constraint:** binds the token to a Client key/certificate to reduce reuse risk by thieves.
- **Grant/session validity:** stops accepting when the authorization grant, user session, or Client is disabled per policy.

These mechanisms can be combined but must be clearly defined. Per **RFC 9700**, refresh tokens for public clients must be protected against replay via sender-constrained or rotation mechanisms per applicable requirements; exact implementation depends on architecture and security profile.

### 9.2. Refresh requests and scope

Example of a validly issued refresh token:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_A2_example&client_id=tasks-web&scope=tasks%3Aread
```

The example assumes a public client; a confidential client must authenticate itself per the AS-required method. The AS checks refresh token/grant, Client state, current permissions, and scope limits; **refreshing does not permit expanding scope beyond the original authorization grant**. If the AS permits, the new token gets a new `expires_in` and may come with a new refresh token under rotation.

### 9.3. Session lifetime differs from token lifetime

A user may still be logged in at the AS while the current access token expires; the Client can request a new token if a valid grant/refresh remains. Conversely, client-side logout does not automatically revoke all access/refresh tokens in other copies. The system must define separate lifetimes:

| Managed item | Primary controller | Effect |
|---|---|---|
| Access token | AS; RS enforces verification | API calling permission for a limited duration. |
| Refresh token | AS; Client must store safely | Ability to request new access tokens per grant. |
| User session | Authentication system/application | User's logged-in state. |
| Consent/grant | AS and authorization policy | Scope of authorization that may continue to be used. |
| Introspection cache | RS/Gateway | Temporary copy of token evaluation. |

Do not use a single `sessionTimeout` parameter to infer that all token types and caches share the same lifetime.

## 10. When should the Client renew the access token?

The Client should not wait until the exact instant the token expires to request a new one: requests might already be in flight on the network or multiple concurrent requests might exist. Yet it also should not refresh **before every API call**, putting unnecessary load on the AS.

One scheduling approach:

```text
remaining = expires_in_at_response - elapsed_time_since_request_start
refresh_ahead = min(configured_refresh_margin, fraction_of_original_ttl)
refresh_when_remaining <= refresh_ahead
```

This is only an illustrative principle; in practice use **monotonic elapsed time** for durations, clamp negative values, and avoid too many concurrent calls. Ensure the Client does not exceed the AS's lifetime when estimating expiration time. If the token response omits `expires_in`, use the official mechanism provided by the AS.

### 10.1. Avoiding a “refresh storm”

If a hundred workers share credentials and the access token expires simultaneously, the AS may receive hundreds of concurrent token requests. You can:

1. Use **single-flight** per cache key/Client: one process refreshes, others consume the result.
2. Add **bounded jitter** to the pre-expiry refresh point, especially across many independent Client Credentials workers.
3. Limit retries and use backoff on transient errors.
4. Set timeouts and circuit breakers so AS outages are not amplified.
5. When refresh fails, **never mutate TTL yourself**; if the old token has expired, stop sending that token.

An `invalid_grant` error may mean the refresh token/grant is no longer valid; the Client needs to handle it per protocol and login policy, without infinitely retrying the same credentials.

### 10.2. When the API returns `401 invalid_token`

A token may be revoked before `expires_in`, so the Client must handle 401 properly. If allowed to refresh, the Client can try fetching a new token within clear limits and then **safely retry the request**, avoiding infinite loops and avoiding automatically resending non-idempotent operations causing duplicate effects.

**403 insufficient_scope** differs from 401: if the current token lacks permissions, refreshing with the same grant usually does not add scopes; a new authorization flow may be required per policy.

## 11. Lifetime, revocation, and token acceptance boundaries

Short lifetimes reduce the damage window of a leaked bearer token, yet **do not replace revocation** when the product needs to block faster than `exp`.

Example:

```text
10:00:00  AS phát opaque access token; exp = 10:05:00
10:00:01  RS introspect -> active=true; cache kết quả 30 giây
10:01:59  Sau khi cache cũ hết hạn, RS introspect lại -> active=true; cache 30 giây
10:02:00  Người dùng logout; AS thu hồi token
10:02:02  Request mới tới RS
10:02:02  Nếu RS còn cache active=true hợp lệ, có thể vẫn cho qua
10:02:29  Cache mới hết hạn / bị invalidated; RS introspect -> active=false
10:05:00  Dù không revoke, token cũng đã hết hạn tự nhiên
```

Timestamps are purely to illustrate a cache scenario: the first cache expires at 10:00:31, while the new cache created at 10:01:59 lives until roughly 10:02:29 unless invalidated early. In a real system, a cache entry's deadline depends on the latest check time, TTL, and invalidation policy.

To avoid confusion, consider two cases:

- **Expired token:** the RS must not accept after `exp`, even if an `active=true` cache has not been proactively invalidated.
- **Revoked token:** the AS may know immediately, yet the RS only learns upon fresh introspection or sufficiently reliable cache updates. If the SLA demands blocking within at most 10 seconds, a 60-second positive cache without reliable invalidation will fail the requirement.

For **offline-verified JWT access tokens**, the RS avoids introspection on every request yet remains unaware of AS revocation without a denylist/other status query. A 15-minute JWT may continue being accepted until `exp` when only signature and expiration are checked. With opaque tokens, the benefit of introspection depends on **verification frequency** and cache correctness.

## 12. Balancing TTL and fault tolerance

Lifetime is both a security and operational parameter. If the AS temporarily stops issuing tokens, Clients may still hold unexpired access tokens and RSs can serve requests per policy; once tokens expire, requesting new ones will fail without a recovery plan.

| Strategy | Benefit | Trade-off to manage |
|---|---|---|
| Short TTL | Limits the window a leaked token can stay active. | Increases token/refresh request frequency, higher AS dependency. |
| Long TTL | Reduces token endpoint traffic, fewer refreshes. | Expands window stolen tokens/stale permissions remain valid without strong revocation. |
| Introspection every request | Gets latest AS state on every successful check. | Increases latency and AS dependency during request handling. |
| Short introspection cache | Reduces AS load while still re-checking frequently. | Creates max revocation lag equal to TTL and cache issues. |
| Long cache + invalidation | Can perform well if events are delivered completely. | Lost/raced events can widen windows; needs fallback TTL and testing. |
| Offline JWT + short TTL | RS has low AS dependency during request handling. | Fast revocation needs extra state mechanism; RS must manage keys/claims. |

**Fail closed:** if the RS lacks a valid introspection result and the AS does not respond, the RS must deny the protected request and return an appropriate service error, e.g. `503`. Never treat a timeout as `active=true`; never report `active=false` when the AS actually errored and the token could not be verified.

**Never extend tokens to “cure” an outage** by assigning a new expiration at the RS. If policy needs longer lifetimes in the future, the AS must issue new tokens per an approved decision and the system must test security consequences.

### 12.1. Clocks and time skew

- Synchronize AS/RS server clocks using reliable operational mechanisms; monitor drift and correct persistent skew.
- Use consistent units when comparing `exp` (seconds) with system timestamps; if the system uses milliseconds, convert **once intentionally**.
- With JWT, a small leeway can be configured for `nbf`/`exp` to handle drift, yet **never create a long extra survival window** that defeats TTL requirements.
- With opaque tokens, the AS is the source evaluating `active`; the RS should not use clock skew as an excuse to ignore `active=false`.
- Do not infer expiration from log event ordering across machines with skewed clocks without normalizing to a single time standard.

## 13. TTL decision flow at the Authorization Server

In practical designs, TTL policy can be separated from the token endpoint flow so all grants obey consistent bounds.

### 13.1. Inputs and desired output

```text
IssuanceContext {
    authenticated_client
    grant_type
    subject_or_service
    granted_scope_set
    approved_audience_set
    assurance_or_risk_context
    tenant_policy
}

IssuanceDecision {
    allow_or_deny
    access_token_lifetime_seconds
    refresh_token_policy_if_eligible
    reason_code_for_audit
}
```

### 13.2. Pseudocode for choosing lifetime

```text
function decideAccessTokenLifetime(context, policy):
    assert context.grantIsValid
    assert context.clientIsAllowed
    assert context.audienceIsApproved
    assert context.grantedScopesAreApproved

    lifetime = policy.baseLifetimeForGrant(context.grantType)

    lifetime = min(lifetime, policy.maxForClient(context.client))
    lifetime = min(lifetime, policy.maxForAudience(context.audience))
    lifetime = min(lifetime, policy.maxForScopes(context.scopes))
    lifetime = min(lifetime, policy.maxForTenant(context.tenant))
    lifetime = min(lifetime, policy.maxForRisk(context.risk))

    if lifetime <= 0 or context.riskRequiresReauthorization:
        return DENY_OR_REQUIRE_ADDITIONAL_AUTHORIZATION

    issuedAt = trustedNow()
    expiresAt = addSecondsSafely(issuedAt, lifetime)

    return {
        allowed: true,
        issuedAt: issuedAt,
        expiresAt: expiresAt,
        accessTokenLifetimeSeconds: lifetime
    }
```

Taking `min` illustrates independent TTL caps. In reality, some policies do not combine via simple `min`, such as a specific grant disallowing a sensitive scope or requiring strong authentication; in those cases, **reject** rather than merely reducing TTL.

**Issuance condition:** once token state is committed, the AS returns `expires_in` consistent with the real deadline. A bug where Token Store holds 5 minutes while the response reports 60 minutes will cause the Client to keep using an expired token, triggering many 401s. Conversely, reporting shorter than the deadline grants no extra permissions yet causes unnecessary refreshes.

### 13.3. Specific decision for multiple audiences

If a token is issued for multiple APIs, the AS must consider the risk of **all** audiences/scopes. For instance, a token might call both Tasks API and Payments API: if one API requires a short TTL, the combined policy should respect the strictest limit or issue separate tokens per audience.

Never accept a `resource` from the Client simply because the URL looks valid. The AS must verify the Client may request that audience, while the RS must accurately match the received audience.

## 14. Error codes and each party's reaction

| Situation | Signal | Appropriate behavior |
|---|---|---|
| Access token unexpired, right audience/scope, sufficient permissions | `active=true` and valid metadata | RS may serve the request. |
| Access token expired | `active=false` on fresh introspection, or `exp` past | RS rejects, typically `401 invalid_token`. |
| Token revoked early | `active=false` once recorded by AS | RS rejects on fresh check; account for cache. |
| Token before `nbf` | AS evaluates as inactive or JWT validator rejects | Do not accept before start time. |
| Token unexpired yet wrong audience | `aud` does not match RS | Reject as token unusable at this API, typically `401`. |
| Token unexpired yet missing scope | `scope` lacks operation permission | Typically `403 insufficient_scope`. |
| Token valid yet user lacks permission on record | Business policy rejects | Typically `403` or `404` per resource disclosure policy. |
| AS introspection timeout/5xx, cache miss | No verification result | Fail closed; appropriate temporary service error. |
| Client refresh token expired/invalid | Token endpoint returns `invalid_grant` per protocol | Stop infinite retries, handle re-login/re-authorization when appropriate. |

Example Bearer challenge for an invalid access token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Insufficient scope error differs from expiration:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Do not disclose sensitive metadata such as token contents, internal subjects, account lock reasons, or detailed AS policies in responses to unauthorized Clients.

## 15. Granted lifetime test matrix

Testing must measure at **AS, Client, and RS**, not just compare the `expires_in` string in the response.

| Group | Test case | Expected outcome |
|---|---|---|
| Default policy | Eligible Client/grant, no special restrictions. | AS grants TTL per default policy, not exceeding ceiling. |
| Sensitive scope | Token has `tasks:delete`, TTL ceiling lower than read. | AS chooses tighter lifetime or rejects if conditions unmet. |
| Sensitive audience | Token intended for payments API has 120-second max lifetime. | Never issue token exceeding that audience limit. |
| Public/Confidential | Two Clients with different protection capabilities. | TTL and refresh policy match config, not guessed solely from Client type. |
| `expires_in` | Token endpoint returns seconds, not a timestamp. | Client calculates refresh point in the right units. |
| `exp` and `iat` | Metadata has a 300-second difference per example. | RS understands epoch seconds and rejects after deadline. |
| `nbf` | Token has a future start time. | RS/AS rejects before permitted mark. |
| Expiry boundary | Requests right before, exactly at, and after `exp`. | Do not accept expired tokens per time policy. |
| Clock skew | AS/RS drift by a small amount. | Bounded leeway per config; never arbitrarily extend token. |
| Introspection `active=false` | AS already expired/revoked token. | RS rejects token, does not check further to allow. |
| Metadata missing `exp` | AS omits `exp`, RS contract requires it. | RS fails closed and reports integration error. |
| Caching near expiry | RS caches positive result when token has 5 seconds left. | Cache never outlives token expiry. |
| Early revocation | AS revokes token mid-lifetime. | RS blocks after fresh check or invalidation, within committed SLA. |
| Cache invalidation failure | Event lost or delayed. | TTL and fallback mechanisms bound stale state. |
| Refresh ahead of expiry | Valid Client refresh as access token nears expiry. | AS issues new token with policy-compliant scope/lifetime. |
| Refresh scope escalation | Grant only has read yet Client requests write on refresh. | Scope must not be escalated beyond grant. |
| Refresh token expired | Client uses an invalid refresh token. | AS rejects, Client handles `invalid_grant` sensibly. |
| Client Credentials load | Many services fetch tokens simultaneously at expiry. | No refresh storm crippling AS. |
| AS outage | RS cache miss during introspection failure. | Fail closed, never treat token as active. |
| JWT comparison | JWT past `exp` even though signature remains valid. | JWT verifier rejects; never check signature alone. |
| Multi-tenant | Token has valid TTL yet wrong tenant/audience. | RS rejects per issuer/audience/permission. |

**What to measure:** discrepancy between AS-configured TTL and `expires_in` returned to Client; 401 rate due to expiration; refresh requests/second; token endpoint p95/p99; introspection cache hit rate; actual AS revoke → RS block duration; errors due to clock skew and policy mismatch.

In load testing, use dummy/test tokens issued by the AS in a controlled environment. Never place real bearer tokens, refresh tokens, or client secrets in public logs/fixtures.

## 16. Case study: setting lifetimes for a task application

**Product assumptions:**

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Payments RS: `https://payments-api.example.com`.
- Web client `tasks-web` uses Authorization Code + PKCE.
- Backend `batch-jobs` uses Client Credentials.
- Opaque access tokens are checked via introspection; RS has a positive cache with a policy-bounded max TTL.

### 16.1. Choosing TTL for each case

| Hypothetical scenario | Audience | Scope | Sample TTL |
|---|---|---|---:|
| User views tasks | Tasks API | `tasks:read` | 300 seconds |
| User deletes task | Tasks API | `tasks:delete` | 120 seconds |
| Batch job reads tasks | Tasks API | `tasks:read` | 600 seconds |
| Create payment order | Payments API | `payments:write` | 120 seconds |

**These numbers illustrate risk tiering**, not default settings or recommended SLAs for every system. For payment operations, session controls, step-up authentication, transaction proof, and business authorization beyond scope may be required, rather than merely shortening TTL.

### 16.2. Token issuance and usage flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu đọc công việc
    C->>AS: Grant hợp lệ, xin tasks:read
    AS->>AS: Xét Client, audience, scope, TTL=300s
    AS-->>C: Opaque access token + expires_in=300
    C->>RS: GET /tasks + Bearer token
    RS->>AS: Introspection qua kết nối bảo vệ
    AS-->>RS: active=true, aud, scope, exp
    RS->>RS: Kiểm tra audience/scope/thời hạn/quyền
    RS-->>C: 200 OK nếu mọi điều kiện đạt
    Note over C,AS: Gần hết hạn, Client có thể xin token mới theo grant
    C->>AS: Refresh token nếu được cấp và còn hiệu lực
    AS-->>C: Access token mới với TTL theo policy hiện hành
```

### 16.3. Three emerging scenarios

**Scenario A — token expires mid-sequence.** AS issues a 300-second token; Client sends a request with only 1 second remaining. RS receives the token past `exp` and rejects. **Handling:** Client renews early with a reasonable margin; if a request gets 401, Client performs refresh/re-authentication per policy and controlled retry.

**Scenario B — token revoked early.** AS issues a 300-second token at 10:00 and revokes it at 10:02. RS has a 15-second introspection cache. **Handling:** measure how long until RS stops accepting the token; if the SLA requires blocking under 5 seconds, a 15-second cache without guaranteed invalidation is insufficient.

**Scenario C — token unexpired yet intended for another API.** Client holds a 300-second access token intended for Tasks API and sends it to Payments API. **Handling:** Payments RS checks audience and rejects, even though the token is unexpired and issued by the same AS. **Lifetime does not replace audience or scope.**

### 16.4. Design evaluation criteria

An appropriate TTL policy must answer: who approves ceiling lifetimes; which scopes/audiences have separate ceilings; are Token Store and token response consistent; how does the Client refresh; does the RS block at `exp`; does caching slow revocation beyond SLA; what is the impact of an AS outage; and are tokens/credentials protected from leakage?

## 17. Common misunderstandings and implementation bugs

| Misconception | Accurate understanding |
|---|---|
| “`expires_in=300` is timestamp 300.” | It is a **300-second duration**; `exp` is the epoch-seconds timestamp when present. |
| “`exp` is always inside an opaque token.” | Opaque tokens are not locally read by the RS; `exp` may appear in introspection depending on AS and contract. |
| “A token with remaining `exp` is definitely usable.” | It may be revoked, wrong audience, missing scope, or violate resource policy. |
| “If RS caches `active=true` for 1 hour, the token lives 1 hour.” | Cache must not extend token lifetime; it must be bounded by expiration and TTL policy. |
| “Client-side logout deletes the token from all RSs.” | It only deletes a local copy; AS-side revocation and RS cache handling are needed for rejection. |
| “Picking a long TTL completely solves AS outages.” | It may reduce token requests yet increases risk; the RS must still fail closed without valid verification. |
| “A public Client can embed a client secret to get longer tokens.” | Public Clients cannot keep secrets long-term like confidential clients; the AS decides TTL from true policy. |
| “Requested scope determines TTL.” | It must depend on **actually granted** scope alongside audience/grant/risk. |
| “A JWT with a valid signature needs no `exp` check.” | JWT verifiers must check `exp`, issuer, audience, token profile, and other constraints. |
| “Refresh tokens have the same TTL as access tokens.” | The two types have different policies, bounds, and roles. |
| “The Client increasing `expires_in` extends the token.” | The AS is where validity is decided; the Client cannot alter AS state on its own. |
| “AS disconnection means tokens can be accepted to avoid errors.” | When unable to verify and lacking an unexpired cache, the RS must fail closed. |

## 18. Self-check questions

**1.** The AS returns `expires_in=600`. How should the Client interpret it?  
**Answer:** The access token is reported as having a **600-second** (10-minute) lifetime, not a timestamp. The Client needs to estimate the deadline with a suitable margin and never self-extend the token.

**2.** Introspection returns `active=true` and `exp` has 2 seconds left. The RS wants to cache for 30 seconds. Is that allowed?  
**Answer:** A positive result must not be kept past the token's lifetime. Cache TTL must be capped by `exp - now`, usually minus a safety margin.

**3.** The token has not expired yet, but the AS revoked it after detecting a leaked Bearer token. What should the RS do?  
**Answer:** Once fresh introspection returns `active=false` or a trusted invalidation event arrives, the RS rejects the token. Cache policy must meet the committed revocation threshold.

**4.** A Client Credentials token expires; must the service have a refresh token?  
**Answer:** No. RFC 6749 recommends not issuing refresh tokens for Client Credentials; a confidential client can authenticate at the token endpoint to request a new token.

**5.** A token with `scope=tasks:read` and `aud=tasks-api` is unexpired, yet the user requests to read a task not belonging to their project. Should it be allowed?  
**Answer:** No. The RS must check permissions on the task/project; lifetime, scope, and audience do not automatically grant permissions over every object.

**6.** AS introspection does not respond and the RS has not cached the token. Can it assume the token is active because the Client's `expires_in` says 5 minutes remain?  
**Answer:** No. Client-sent values are not a verification source; the RS must fail closed and handle the service error.

**7.** When the AS changes its TTL policy from 15 minutes down to 5 minutes, do previously issued tokens automatically expire early?  
**Answer:** Not necessarily. It depends on whether the AS revokes/shortens old token state or applies the new setting only to subsequent issuances. A rollout plan and verification testing per policy are needed.

## 19. Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, `expires_in`, access tokens, refresh tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protecting Bearer tokens, `invalid_token` and `insufficient_scope` error codes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, `iat`, `nbf`, and opaque token verification metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before natural expiration.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): comparing lifetime verification of JWT access tokens with opaque tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines time claims `exp`, `iat`, `nbf` in NumericDate.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting tokens by resource/audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, limiting replay, and safe grant management.

**Key takeaway:** “Granted lifetime” is a decision of the **Authorization Server at token issuance time** based on Client, grant, scope, audience, and risk policy. `expires_in` reports duration in seconds to the Client; `exp` is an absolute timestamp when supported by metadata/profile. With opaque access tokens, the Resource Server must rely on **trusted introspection**, check scope/audience/business permissions, and never use caching to extend lifetime or bypass revocation. A secure design must balance **short TTLs, token renewal capability, revocation lag, clocks, and fault tolerance**.
