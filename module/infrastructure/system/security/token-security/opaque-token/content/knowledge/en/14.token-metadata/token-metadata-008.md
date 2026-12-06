# Expiration Time

> **Chapter:** Token metadata  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Understand how the **Authorization Server (AS)** computes, stores, and discloses the **expiration time** of an **opaque access token**, how the **Resource Server (RS)** uses that metadata to limit access, and how expiration coordinates with **scope, audience, introspection, caching, revocation, token renewal, and incident handling**.

## 1. What is expiration time?

**Expiration time** is the point in time at which a credential is no longer accepted under lifetime policy. For an opaque access token in OAuth 2.0, this is an attribute managed by the **Authorization Server** in token state, not information readable from the token string.

Suppose the AS issues a token at **09:00 UTC** with a **15-minute** lifetime:

~~~text
issued_at   = 2030-01-01T09:00:00Z
expires_at  = 2030-01-01T09:15:00Z
lifetime    = 900 seconds

09:00:00       09:07:00       09:14:59       09:15:00
   |---------------|--------------|---------------|
   Được cấp        Có thể dùng     Còn trước hạn    Đã hết hạn
                   nếu đủ quyền                     tại exp
~~~

Absent an early invalidation event, the token **may** be accepted before the expiration mark. Yet **unexpired does not mean permitted to access**: the RS must still verify **active**, matching **audience**, sufficient **scope**, right **credential class**, resource permissions, and sender constraints if any.

At **now >= expiration time**, the token has expired under strict time policy. The AS should not report it as active; the RS should not grant access from stale caches.

### 1.1. Why does expiration belong in Token metadata?

An **opaque reference token** is usually an unpredictable string:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer K5m8X2vB7qP1sT6nR4cY9dL3hF0aW8zQ
~~~

The RS **cannot infer expiration from character count or string contents**. The AS must manage expiration in a trusted state store and provide results via **token introspection** under [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) or an equivalent authorized state source.

Expiration design has three stages:

1. **Issuance:** AS chooses TTL and records the token's expiration mark.
2. **Usage:** RS checks the token is unexpired using trusted metadata.
3. **Operations:** caches, AS/RS nodes, revocation, and intermediaries all respect the lifetime limit.

**Expiration time is part of the security contract**, not merely a number of seconds used for a UI countdown.

## 2. Distinguishing absolute timestamps and relative durations

| Term | Nature | Typical unit | Component using it |
|---|---|---|---|
| **issued_at** | Absolute issuance timestamp | UTC or epoch seconds | AS, audit |
| **expires_at / expiration_time** | Absolute token expiration timestamp | UTC or epoch seconds | AS, state store |
| **expires_in** | Relative lifetime duration | Seconds | OAuth Client |
| **exp** | Expiration mark in introspection/JWT | Unix epoch seconds | RS |
| **iat** | Issuance mark in metadata | Epoch seconds | AS/RS if needed |
| **nbf** | Mark before which token may not be used | Epoch seconds | AS/RS if provided |
| **active** | Token status verdict in context | Boolean | RS |
| **positive cache TTL** | Lifetime of `active=true` metadata cache | Seconds | RS/cache |
| **refresh threshold** | Mark when Client proactively requests a new token | Duration | OAuth Client |
| **session timeout** | Login session lifetime | Product-defined | AS/Client |

**Expiration is an absolute mark; TTL/lifetime is a duration.** Never mix the two.

Example:

~~~text
AS issued_at  = 1893488400  (2030-01-01 09:00:00 UTC)
AS expires_at = 1893489300  (2030-01-01 09:15:00 UTC)
Client thấy: expires_in = 900
RS thấy:     exp = 1893489300 (nếu AS công bố qua introspection)
~~~

### 2.1. expires_in at the token endpoint

Under [RFC 6749, Section 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), a token issuance response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "H6k9L2pR4xD8wZ3sV1nQ",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** communicates an approximate 900-second lifetime at issuance. The Client uses this to proactively request a new token before expiration; it **does not guarantee** the token remains active for the full 900 seconds if revoked early.

### 2.2. exp in introspection

Under [RFC 7662, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), **exp is an optional attribute**, represented as an integer number of seconds since 00:00:00 UTC on January 1, 1970:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

In an introspection response, **active is the required field**; **exp, scope, aud, iat** may be absent depending on the AS and RS–AS contract. The RS can use exp to prevent caches from extending tokens past expiry, yet **must not treat exp as standalone proof that the token is valid**.

### 2.3. Expiration differs from revocation

- **Expiration:** credential becomes invalid because it reached a timestamp.
- **Revocation:** credential is invalidated early due to security, withdrawal of consent, Client lock, or another policy event.
- **Grant/session termination:** may make tokens inactive if the AS is designed that way; do not assume UI logout revokes every access token by default.

A token with 10 minutes left until exp can still be inactive due to revocation. Conversely, an expired token **does not wait for a revoke event** to be rejected.

## 3. Who decides expiration time?

The **Authorization Server** chooses TTL per issuance policy and grant status. The Client cannot submit a desired duration and force the AS to grant that value.

| Factor | Design question | Impact |
|---|---|---|
| **Sensitivity** | What consequences could token exposure cause? | Sensitive resources typically need shorter lifetimes |
| **Scope** | Does the token grant read or write/payment? | Broad privileges raise risk level |
| **Audience** | Is the token used at one RS or many RSs? | Broad audience widens abuse surface |
| **Client type** | Public Client or confidential Client? | Ability to protect credentials differs |
| **Grant** | Authorization code, client_credentials, refresh? | Issuance and re-issuance conditions differ |
| **Sender constraint** | Bearer, mTLS, DPoP? | Key binding can reduce replay |
| **Revocation target** | How fast must access stop after revoke? | Relates to RS caching and invalidation |
| **SLO/AS capacity** | How often can Clients request new tokens? | Too-short TTL increases token endpoint load |
| **Grant lifetime** | How long is the grant/delegation valid? | May cap TTL per policy |
| **Risk context** | Device, login state, risky behavior? | May shorten TTL or require extra steps |

There is no mandatory universal TTL for every opaque token. For instance, **5 minutes for payment operations** and **15 minutes for reading orders** can make sense in one system, yet those are **internal policies needing testing and measurement**, not numbers prescribed by OAuth.

### 3.1. Policy-based expiration formula

~~~text
issued_at = trusted_current_time

ttl = min(
    client_max_ttl,
    resource_max_ttl,
    grant_remaining_lifetime_if_applicable,
    risk_policy_max_ttl
)

expires_at = issued_at + ttl
~~~

This is a **conceptual model**. Not every grant ties to a user session: for example, **client_credentials** uses the Client/service identity. All applicable constraints must be explicitly defined rather than inferred from the grant name.

### 3.2. Are shorter-lived tokens always better?

A short TTL limits how long a holder of a leaked bearer token can use it, yet can increase:

- Requests for new access tokens or refresh tokens.
- Frequency of AS calls and errors when the AS loses connectivity.
- Refresh token rotation race conditions.
- Failures of long-running requests, queues, or persistent connections.
- Thundering herds of Clients refreshing simultaneously after deploys/outages.

A long TTL reduces re-issuance frequency yet widens the abuse window if credentials are stolen. Thus **balance TTL with scope, audience, token protection, revocation, and introspection caching** instead of optimizing a single variable in isolation.

### 3.3. Should expiration extend whenever a token is used?

With an opaque access token having a fixed expiration:

~~~text
09:00  Token cấp, exp=09:15
09:10  Client gọi API thành công
09:14  Client gọi API thành công
09:15  Token vẫn hết hạn
~~~

**A successful access does not automatically extend expiration.** If a product has sliding expiration, it needs a dedicated AS/RS contract for state updates, cache checks, and overall lifetime caps. Do not silently implement sliding TTL for a token that advertised a fixed expires_in.

## 4. Where is expiration stored?

An AS using opaque reference tokens may manage a record:

~~~yaml
token_record:
  lookup_key: "<protected-token-lookup-value>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  revoked_at: null
  grant_reference: "<grant-id>"
  policy_version: "orders-v3"
~~~

This is an **illustrative schema**, not an OAuth storage standard. Storage may be a database, key-value store, or dedicated state mechanism. Key requirements:

1. **AS decides expiration**, data cannot be modified arbitrarily by the Client.
2. **Timestamps bind to the right token**, Client, issuer, audience, scope, and grant.
3. **Query state is consistent** between token-issuing nodes and introspection-serving nodes.
4. **Units and timezones are consistent**, avoiding local times without explicit offset.
5. **Protect raw bearer tokens** in storage and logs; consider appropriate HMAC/hash lookup keys.
6. **Data cleanup** does not replace expiration checks during verification.

### 4.1. Lookup digest may differ in length from the token

~~~text
32 byte CSPRNG
     │
     ▼
Opaque access token (Base64url)
     │
     └─ HMAC(server_secret, raw_token)
                    │
                    ▼
                 lookup_key ──> token metadata
                                  ├─ scope
                                  ├─ audience
                                  ├─ expires_at
                                  └─ status
~~~

The AS does not necessarily need to store the raw token in the database. If using HMAC, protect and manage the key lifecycle; the lookup key needs a unique index/collision protection. **Expiration remains token metadata**, not something read from the opaque string itself.

### 4.2. Database TTL differs from token lifetime

Some databases support TTL indexes or automated deletion jobs. A lagging deletion job **does not extend token privileges**:

~~~text
09:15:00  Token hết hạn theo expires_at.
09:15:10  Database vẫn còn bản ghi do job chưa chạy.
09:15:10  Introspection vẫn phải coi token inactive.
09:16:00  Job xóa bản ghi để dọn dẹp dữ liệu.
~~~

Conversely, deleting a record **prematurely** due to misconfiguration can cause valid tokens to be treated as nonexistent. Retention/audit duration and **validity lifetime** should be designed separately.

## 5. Expiration flow from issuance to Resource API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token State Store
    participant R as Resource Server
    participant K as Introspection Cache

    C->>A: Token request + grant
    A->>A: Xác thực Client/grant, kiểm tra scope/audience
    A->>A: Chọn issued_at, TTL, expires_at
    A->>S: Lưu reference + expiration + trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token + token_type + expires_in
    C->>R: API request + Bearer opaque token
    R->>K: Tra metadata theo token và ngữ cảnh
    alt Cache hit còn hiệu lực
        K-->>R: active, exp, scope, audience
    else Cache miss
        R->>A: POST /introspect, RS được xác thực
        A->>S: Tra token; so expires_at với now
        S-->>A: Trạng thái và metadata token
        A-->>R: active và metadata được phép (exp nếu có)
        R->>K: Cache giới hạn TTL an toàn
    end
    R->>R: active, exp, audience, scope, quyền đối tượng
    R-->>C: Cho phép hoặc từ chối
~~~

**AS decides lifetime and status; RS decides whether to accept the token for a specific request.** Even when introspection returns HTTP 200, the RS must check that **active** is true, and verify time and policy.

### 5.1. Authorization conditions go beyond expiration

~~~text
permit_request =
    trusted_introspection_result
    AND active == true
    AND token_is_access_token_for_this_resource_server
    AND (exp absent only when explicitly allowed OR now < exp)
    AND audience_matches
    AND required_scope_present
    AND sender_constraint_verified_if_required
    AND resource_level_authorization_passes
~~~

A token before exp yet having audience **payments-api** must not be used at **orders-api**. A token with scope **orders:read** also does not prove the user has permission to view every order.

## 6. Expiration boundary: how must now = exp be handled?

A strict time condition:

~~~text
token_unexpired = now_epoch_seconds < exp_epoch_seconds
token_expired   = now_epoch_seconds >= exp_epoch_seconds
~~~

This matches the semantics of the **exp** claim used by [RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): the current time must be **strictly before** exp.

| RS check time | exp mark = 09:15:00 | Time-only conclusion |
|---|---|---|
| 09:14:58 | 2 seconds left | Unexpired |
| 09:14:59 | 1 second left | Unexpired |
| **09:15:00** | **Exact boundary** | **Expired** |
| 09:15:01 | 1 second past | Expired |
| 09:16:00 | 60 seconds past | Expired |

Do not use **now <= exp** to accept right at the exact exp mark.

### 6.1. Handling long-running requests

A request can start before exp yet still be processing past that time. For streams, WebSockets, long jobs, or queues, the application must explicitly decide:

- Must the token be valid **when the request begins**?
- Before a sensitive operation or **commit**, are permissions re-checked?
- Is an already-accepted request allowed to finish?
- At what cadence must long-lived connections **reauthenticate**?
- Do background tasks use **dedicated service credentials** or extend user tokens?

OAuth does not supply a single answer for every connection type. Yet **checking a token once cannot automatically turn into perpetual access for later actions**.

## 7. What if introspection does not return exp?

**exp is an optional field** in RFC 7662. Example:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

The AS can still manage expires_at in its state store and use it when returning **active**. Missing exp **does not mean the token lives forever**.

| RS design approach | Handling missing exp | Trade-off |
|---|---|---|
| **Require exp** | Reject per internal contract | Clear security, requires AS to always return exp |
| **Introspect every request** | Rely on freshly verified active | Network cost, AS dependency |
| **Very short cache** | Only when AS contract permits and risk is accepted | Introduces expiry/revocation detection lag |
| **Other trusted source** | Use agreed AS/RS guarantees | Needs careful configuration and testing |

If a payment API requires knowing the exact expiration mark, **require exp** can be a reasonable policy. If the AS does not support disclosing exp, change the contract or pick an appropriate verification model; never fabricate **exp = now + 24 hours**.

### 7.1. Do not decode opaque tokens to find exp yourself

An opaque access token has no standard claims structure the RS is entitled to trust. Counting dots, attempting Base64url-decoding, or parsing like a JWT merely because the string resembles a JWT **cannot produce trustworthy evidence of expiration**.

With a real JWT access token, the RS must verify signature, issuer, audience, and profile before trusting exp. That is a **different verification flow**, not automatically applicable to opaque reference tokens.

## 8. Units, data types, and timezones

### 8.1. Epoch seconds differ from milliseconds

In introspection, exp uses **seconds since Unix epoch**:

~~~json
{"active": true, "exp": 1893489300}
~~~

Many SDKs instead return **millisecond** timestamps:

~~~text
epoch_seconds      = 1893489300
epoch_milliseconds = 1893489300000
~~~

If an RS reads **1893489300000** as seconds, the token can be treated as valid for an absurdly long time. If an RS compares **now_milliseconds** with **exp_seconds**, the token can be treated as immediately expired.

**Do not guess units by digit count.** Normalize at the data-ingestion boundary, use variable names clearly indicating units, and validate schemas.

### 8.2. Checking that exp is an integer

| Value in JSON | Risk | Handling |
|---|---|---|
| **1893489300** | Valid integer seconds type | Continue checking expiry and policy |
| **"1893489300"** | String instead of integer | Reject wrong type if contract requires integer |
| **1893489300000** | Milliseconds sent as seconds | Detect anomaly, never auto-allow |
| **null** | No valid mark | Handle missing/invalid field per policy |
| **1893489300.25** | Not an integer | Do not silently cast |
| **0 / -1** | Timestamp far in the past | Expired |
| **999999999999999999** | Potential overflow/precision loss | Bound values, reject anomalous metadata |
| **active=true, exp already past** | Contradictory metadata | Reject and alert |
| **active=false, exp in future** | Possibly revoked | Reject because active=false |

Note the **year 2038** issue: epoch seconds will exceed signed 32-bit integer limits; do not use 32-bit bitwise operators or overly narrow database columns to store exp.

### 8.3. Timezone

~~~text
2030-01-01T09:15:00Z
2030-01-01T16:15:00+07:00
~~~

These two strings represent the **same absolute instant**. However, a timezone-less value like **2030-01-01 09:15:00** is easily misinterpreted.

The AS should store/normalize UTC, the RS uses epoch seconds to verify, and logs store only safe timestamps **without attaching raw tokens**.

## 9. Clock skew and choosing safety margins

If AS/RS clocks drift:

- An RS **10 seconds fast** may reject tokens prematurely.
- An RS **10 seconds slow** may inadvertently accept tokens past expiration.
- Abrupt wall-clock adjustments can affect cache TTL logic.

Measures:

1. Synchronize time via a trusted mechanism and monitor drift.
2. Compare **epoch seconds with exp**, never mixing monotonic clocks with epoch.
3. Use a **monotonic clock** for cache TTL durations when supported by the runtime.
4. Subtract a **safety margin** when caching `active=true` metadata.
5. Configure explicit leeway if the system genuinely allows it; never blindly add minutes to the expiration mark.
6. Never use leeway to turn an AS-confirmed **active=false** into true.

**Safety margin differs from leeway:** a safety margin typically expires caches **earlier**, whereas leeway can widen the window accepting tokens **after exp**. Leeway must undergo risk evaluation and testing, especially for sensitive APIs.

## 10. Expiration bounds the TTL of introspection caches

The RS can cache introspection metadata to reduce latency and AS load. Yet **cache TTL must not extend the access token's lifetime**.

~~~mermaid
flowchart LR
    C["OAuth Client"] --> R["Resource API"]
    R --> K{"Cache hợp lệ?"}
    K -->|"Không"| A["AS introspection"]
    A -->|"active, exp, scope, aud"| R
    K -->|"Có"| R
    R --> P["Kiểm tra active, exp, aud, scope"]
    P --> Q{"Quyền trên tài nguyên?"}
    Q -->|"Có"| OK["Cho phép"]
    Q -->|"Không"| NO["Từ chối"]
~~~

### 10.1. Positive cache TTL formula

~~~text
remaining_lifetime = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(max_cache_ttl_by_policy,
        remaining_lifetime - safety_margin)
)
~~~

Example:

~~~text
now                  = 09:14:40
token expiration     = 09:15:00
remaining            = 20 seconds
max_cache_ttl        = 60 seconds
safety_margin        = 3 seconds
effective_cache_ttl  = 17 seconds
~~~

**TTL = 0** can simply mean **do not cache**; a request just verified `active=true` by the AS can still be accepted before exp if all other conditions pass.

### 10.2. Always check exp on cache hits

A bug:

~~~text
09:14:40  AS trả active=true, exp=09:15:00
09:14:40  RS cache mặc định 60 giây
09:15:05  RS tin cache active=true và cho phép
~~~

Fix with both mechanisms:

- **Never store an `active=true` cache entry beyond remaining lifetime.**
- **Re-check exp at decision time**, even on a cache hit.

### 10.3. Cache keys must distinguish context

A conceptual key:

~~~text
cache_key = HMAC(secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

The actual field-joining method must be unambiguous. Never use raw bearer tokens in cache keys likely to be logged or just the first few token characters, due to collision and data-leak risks.

### 10.4. Cache expiration does not replace revocation

A token still has 10 minutes before exp yet the AS revoked it at minute 2. An RS caching active=true may not learn of this until TTL expires or invalidation arrives.

**Expiration serves as an upper bound**, while **cache TTL/invalidation** controls latency for noticing tokens invalidated **before expiration**. Design both.

## 11. Client refresh and token lifecycle

Suppose:

~~~text
09:00  AS cấp access_token A, expires_in = 900
09:13  Client bắt đầu xin token mới
09:14  AS cấp access_token B, expiration riêng
09:15  A hết hạn, B có thể còn active
~~~

Token B **does not automatically extend A's expiration**. If AS policy requires revoking A when issuing B, that is a separate rule that must be explicitly implemented.

| Credential | Purpose | What to remember about lifetime |
|---|---|---|
| **Access token** | Call Resource API with right audience/scope | Usually short, checked at RS |
| **Refresh token** | Request new access token at token endpoint | Can live longer, has separate rotation/revocation |
| **Authorization code** | Exchange for token once | Short and single-use |
| **ID token** | Serves OIDC Client | Do not use in place of OAuth access token at Resource API |

An unexpired refresh token **must not be sent as an access token**. Check credential class independently of expiration time.

### 11.1. Concurrent refresh and rotation

If multiple Client requests detect an expiring access token simultaneously, 20 concurrent refreshes may fire. With refresh token rotation, reusing the old token can trigger replay detection.

The Client should use **single-flight/locking**, wait for one valid refresh result, and safely update the new token. The AS needs to process rotation atomically and enforce reuse-detection policies.

### 11.2. Does an API returning 401 always mean expired?

No. A **401 invalid_token** error can be due to an expired token, revoked token, wrong audience, wrong type, or invalid value.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

The Client can request a new access token under a valid grant, yet **must not refresh endlessly** if the cause is misconfiguration or lack of permissions. **401 from AS introspection due to wrong RS credentials** is a separate incident, not proof that the Client's access token expired.

## 12. Expiration and early revocation

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Có thể sử dụng
    Active --> Expired: now >= expires_at
    Active --> Revoked: Revoke trước expiration
    Active --> Invalidated: Grant/client/policy mất hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Invalidated --> [*]
~~~

The AS can determine active with equivalent logic:

~~~text
active =
    token_exists
    AND token.status == "active"
    AND now < token.expires_at
    AND grant_and_client_policy_allows_use
    AND token_allowed_for_introspection_context
~~~

This is a **conceptual model**, not a mandatory formula for every AS. The core point is that **both expiration and revoked status can cause the token to be rejected**.

Under [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009), a token revocation endpoint can allow invalidating credentials before expiration under corresponding conditions. A fresh introspection after AS state updates must reflect validity per policy, though an RS caching active=true may still have delay.

**Logging out of the UI does not revoke every access token by default**: policy must define which tokens/grants/sessions are affected.

## 13. When the AS is unavailable: expiration must still be respected

With opaque tokens, the RS may depend on AS introspection.

Three cases:

1. **Verified cache still valid**, matching token/issuer/audience/policy, and now < exp: may be used per policy.
2. **No valid cache**, AS timeout or error: **fail closed**, do not grant access.
3. **Cache expired or exp has passed:** never use stale data to sustain access when the AS loses connectivity.

Illustrative infrastructure error response:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Do not treat an introspection timeout as proof of token expiration, because returning 401 repeatedly can trigger a Client refresh storm adding more load.

Necessary measures: **budgeted timeouts, bounded retries/backoff, circuit breakers, connection pooling, AS high availability, single-flight introspection**, monitoring cache hit/miss, and alerting on expiring introspection credentials. Never "fail open" because the token string looks valid or the Client claims expires_in remains.

## 14. AS pseudocode for issuing expiration metadata

This snippet only illustrates decision order, **not production code**. OAuth grant checks, Client authentication, refresh rotation, and token binding mechanisms require trusted libraries.

~~~python
def issue_opaque_access_token(token_request, now_epoch_seconds):
    client, grant = validate_client_and_grant(token_request)
    scopes, audience = determine_authorized_scope_and_audience(
        client, grant, token_request
    )

    ttl_seconds = choose_access_token_ttl(
        client=client, grant=grant,
        scopes=scopes, audience=audience
    )
    if ttl_seconds <= 0:
        raise TokenIssuanceDenied("invalid_lifetime")

    issued_at = now_epoch_seconds
    expires_at = issued_at + ttl_seconds

    # Opaque reference token phải khó đoán, dùng CSPRNG.
    token = secure_random_reference(entropy_bits=256)
    lookup_key = protected_lookup_digest(token)

    record = {
        "lookup_key": lookup_key,
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "scope": scopes,
        "audience": audience,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "status": "active",
    }

    # Token phải có trạng thái được lưu nhất quán khi trả cho Client.
    persist_token_atomically(record)

    return oauth_token_success(
        access_token=token,
        token_type="Bearer",
        expires_in=ttl_seconds,
        scope=scopes,
        cache_control="no-store",
    )
~~~

The token_type Bearer value illustrates only one profile. Sender-constrained access tokens using mTLS/DPoP require appropriate additional controls upon issuance and use.

### 14.1. AS pseudocode for checking during introspection

~~~python
def introspection_endpoint(raw_token, caller, now_epoch_seconds):
    require_authenticated_and_authorized_caller(caller)

    record = find_token_using_secure_lookup(raw_token)
    if record is None:
        return {"active": False}

    if not caller_may_introspect_token(caller, record):
        return {"active": False}

    active = (
        record["status"] == "active"
        and now_epoch_seconds < record["expires_at"]
        and grant_and_client_still_allow_use(record)
    )
    if not active:
        return {"active": False}

    return {
        "active": True,
        "scope": serialize_scopes(record["scope"]),
        "aud": record["audience"],
        "client_id": record["client_id"],
        "exp": record["expires_at"],
    }
~~~

The pseudocode intentionally returns exp only when the token is active; an AS may apply a different metadata disclosure policy. Under RFC 7662, exp is not required in every response.

## 15. Resource Server pseudocode checking expiration

~~~python
def validate_orders_request(raw_token, now_epoch_seconds):
    if not valid_bearer_input(raw_token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3",
    }
    key = protected_cache_key(raw_token, context)
    info = verified_cache.get_valid(key, now_epoch_seconds)
    cache_miss = info is None

    if cache_miss:
        try:
            info = trusted_as.introspect(
                token=raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, NetworkError, CallerCredentialError):
            return reject(503, "token_validation_unavailable")
        if not trusted_introspection_schema(info):
            return reject(503, "invalid_introspection_response")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    # Ví dụ này áp policy của orders-api: exp bắt buộc.
    exp = info.get("exp")
    if type(exp) is not int:
        return reject(401, "invalid_token")
    if now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Cache tích cực sau khi metadata đạt các điều kiện bắt buộc.
    if cache_miss:
        remaining = exp - now_epoch_seconds
        cache_ttl = max(0, min(20, remaining - 2))
        if cache_ttl > 0:
            verified_cache.put(key, info, ttl_seconds=cache_ttl)

    return authorize_order_resource(
        principal=verified_principal(info),
        order_id=requested_order_id(),
    )
~~~

Notes:

- **300 ms, 20 seconds, 2-second margin** are illustrative numbers only.
- **trusted_introspection_schema** must verify data types and source, payload limits, and context. Verify exp is an integer before any TTL arithmetic.
- **exp is optional per standard**, yet the example chooses a require-exp policy to simplify caching.
- Cache hits still check **active, exp, audience, scope**.
- Per-order access permissions must be evaluated separately, never inferred from an active token.
- If the AS fails and cache is ineligible, never grant access or invent a new expiration.

## 16. Typical incidents involving expiration time

### 16.1. Newly issued token treated as expired

Possible causes: RS clock running fast, AS writing local time as UTC, mixing seconds/milliseconds, token-issuing node not yet synced state to introspection node, or inconsistent policy version.

**Handling:** inspect issued_at, expires_at, expires_in, UTC, clock drift, and persisted state. Never add extra minutes to exp to hide bugs.

### 16.2. Expired token still getting HTTP 200 from API

Cause: `active=true` cache kept past exp or RS failing to re-check exp on cache hits.

**Handling:** TTL <= remaining lifetime, compare `now >= exp` on every request, add boundary tests, monitor multi-region caches.

### 16.3. Revoked token still accepted by RS

Cause: RS is using `active=true` from cache populated before the AS revoked it.

**Handling:** define revocation-delay SLO, size cache TTL to risk level, add invalidation when needed. Future exp does not permit ignoring revoked state.

### 16.4. Client refreshes too frequently

Cause: misunderstanding expires_in, calculating time across two different clocks, multiple threads refreshing concurrently, or overly large safety threshold.

**Handling:** bound concurrent refreshes, compute relative duration properly, apply reasonable jitter, and monitor the token endpoint.

### 16.5. Expiration thousands of years in the future

Cause: AS sends milliseconds in the standard seconds exp field, or RS reads milliseconds as seconds.

**Handling:** validate schemas, normalize epoch seconds, bound anomalous values; never guess units and grant access.

### 16.6. AS outage triggers a refresh storm

Cause: RS mistakes introspection 401/timeout errors for expired user access tokens, causing Clients to request new tokens en masse.

**Handling:** distinguish **inactive token** from **unable to verify due to infrastructure**; fail closed with temporary error, add retry/backoff and monitoring.

## 17. Expiration metadata test matrix

| Scenario | Expected result |
|---|---|
| Newly issued token, valid issued_at/expires_at | expires_in consistent with TTL |
| active=true, future exp | Passes time check; proceeds to audience/scope/permissions |
| **now = exp** | **Reject as expired** |
| now > exp | Reject |
| active=false despite future exp | Reject |
| exp missing when RS requires exp | Reject per policy |
| exp missing while policy allows | Verify fresh active and cache per contract |
| exp is a string | Reject schema mismatch; do not auto-coerce |
| exp in milliseconds | Detect wrong unit and reject |
| exp exceeds integer limit | No overflow/precision loss |
| AS/RS clock skew | Test drift and safety margin |
| Token has 20 seconds left, cache policy 60 seconds | Cache TTL does not exceed remaining |
| Cache hit at now >= exp | Reject even if entry remains |
| Token revoked before exp | Fresh introspection inactive; cache bounded |
| Unexpired token yet wrong audience | Reject |
| Unexpired token yet missing scope | Reject operation |
| Token with right scope yet wrong user ownership | Reject per domain policy |
| Unexpired refresh token sent to Resource API | Reject for wrong credential class |
| New token after refresh | Separate expiration; old token does not auto-extend |
| AS timeout, valid cache and now < exp | May use if policy allows |
| AS timeout, no valid cache | Fail closed |
| Database TTL job deletes record late | AS still evaluates against expires_at |
| AS issues in region A, introspection in region B | Metadata consistent after issuance |
| Long-running/streaming request | Explicit re-authentication policy |
| Equivalent UTC/Z and UTC+07 mark | Equivalent |
| Multiple concurrent refresh requests | Does not break rotation |
| Client sends expires_in to API | RS does not trust |
| TTL policy changes after issuance | Old tokens interpreted per stored bindings and valid policy |

### 17.1. Testing exact boundaries

~~~text
exp = 1893489300

now = 1893489299 -> chưa hết hạn
now = 1893489300 -> hết hạn
now = 1893489301 -> hết hạn
~~~

Use a **fake clock** in unit/integration tests, avoiding tests dependent on wall-clock seconds. For apps using milliseconds, conversions must be consistent and never round down in a way that inadvertently extends tokens.

### 17.2. Cross-flow testing

~~~text
AS phát hành
  -> ghi expiration vào trạng thái token
  -> Client nhận expires_in
  -> Client gọi Resource API
  -> RS introspect và nhận active/exp
  -> RS cache metadata đúng hạn
  -> Token hết hạn hoặc bị revoked
  -> RS từ chối đúng chính sách
~~~

A unit test checking only `now < exp` misses store errors, response formatting bugs, multi-region caches, or Resource Server authorization boundaries.

## 18. Expiration time implementation checklist

- [ ] AS selects TTL by Client, grant, scope, audience, and risk level.
- [ ] issued_at and expires_at are computed from a trusted time source.
- [ ] Expiration metadata is stored consistently and bound to the right token.
- [ ] AS persists state successfully before returning the token to the Client.
- [ ] expires_in in the token response reflects the granted lifetime.
- [ ] Resource Server never parses the opaque string itself to look for expiration.
- [ ] AS evaluates expiration when determining active in introspection.
- [ ] exp, if present, is integer Unix epoch seconds, not milliseconds.
- [ ] RS has an explicit policy when exp is absent.
- [ ] RS rejects when now >= exp under strict policy.
- [ ] RS never skips active, scope, audience, credential class, and resource permissions.
- [ ] AS/RS clocks are synchronized, monitoring clock drift and overflow.
- [ ] Positive cache TTL does not exceed remaining lifetime when exp is present.
- [ ] Cache hits always check exp before granting access.
- [ ] Early revocation budget and cache invalidation exist when needed.
- [ ] Refresh tokens and access tokens have separate lifetimes/permissions.
- [ ] Concurrent refresh and rotation are controlled.
- [ ] When AS fails with no valid cache, RS fails closed.
- [ ] Database retention/TTL jobs do not replace validity checks.
- [ ] Tests cover now=exp, wrong units, multi-node, stale cache, and outages.
- [ ] Never log raw bearer tokens/refresh tokens/Client secrets.

## 19. Self-check questions

1. Why do opaque tokens need AS-managed expiration metadata?
2. How does **expires_in** differ from **expires_at** and **exp**?
3. When does a token issued at 09:00 UTC with a 900-second TTL expire?
4. Under RFC 7662, is **exp required** in an introspection response?
5. At **now = exp**, what should the RS do?
6. Is an unexpired token guaranteed to be active?
7. Why does a database TTL job deleting records late not extend the token?
8. What options does an RS have when the AS does not return exp?
9. Why is mixing epoch seconds and milliseconds dangerous?
10. How do clock skew, safety margin, and leeway differ?
11. May `active=true` be cached longer than remaining lifetime?
12. Why does exp not solve the entire early revocation problem?
13. Does a new access token after refresh extend the old access token?
14. On AS timeout, may the RS trust `expires_in` sent by the Client?
15. How is a token with future exp and valid scope yet wrong audience handled?
16. For long-running streaming requests, when must verification policy be defined?
17. What metrics detect tokens accepted past expiration?
18. Why does token expiration not necessarily coincide with user session termination?

**Key takeaway:** **Expiration time** is security metadata **managed by the Authorization Server**. The Client usually receives **expires_in** to schedule requesting a new token; the Resource Server may receive **exp** via introspection to enforce time bounds and avoid cache-extended validity. **exp is optional under RFC 7662**, yet when present must be interpreted strictly as **integer epoch seconds** with boundary **now >= exp**. Lifetime does not replace **active, revocation, audience, scope, token type, or resource permissions**; when unable to verify, **fail closed**.

## Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, expires_in, grant, scope, and access token lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active and exp in opaque token status check responses.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): semantics of exp, iat, and nbf when using time metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting access tokens at Resource APIs and invalid_token errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): limiting audience/resource for access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens when replay reduction is needed.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security practices.
