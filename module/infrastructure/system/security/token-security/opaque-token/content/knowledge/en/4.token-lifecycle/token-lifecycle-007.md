# Access Token Expiration

> **Chapter:** Token Lifecycle  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Learning Objectives:** Understand when and under what conditions an OAuth 2.0 access token expires; distinguish token lifetime from revocation and verification failures; know how the Client gets a new token, how the Resource Server (RS) verifies opaque tokens via introspection, checks scope/audience, designs caching, and handles failures safely.

## 1. What does "access token expiration" actually mean?

An **access token** is a credential a Client presents to a Resource Server to call a protected API. The **Authorization Server (AS)** issues the token with a lifetime and specific constraints, such as audience, scope, Client, or subject allowed to use it.

**Expiration** is when a token reaches or passes the final point at which the token is permitted to be used. For a token valid until 14:15:00, a request verified at or after that timestamp must be treated as using an expired token under time policy. When a token expires is decided by the **trusted issuing and verification system**; the Client cannot extend the token's lifespan merely by modifying data on its own side.

In OAuth 2.0, access token expiration is a normal state of the token lifecycle, helping limit how long a leaked token can be used. It differs from logging out, revoking a token, user permission changes, and losing connectivity to the AS.

A typical lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS cấp token
    Issued --> Active: Token đã được phép dùng
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: AS thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
    note right of Active
      RS vẫn phải kiểm tra audience,
      scope và quyền trên tài nguyên
    end note
~~~

The diagram depicts logical validity states; it does not mean every AS stores tokens in such a status table. An **opaque token** typically represents information managed by the AS; the RS must not infer expiration itself by reading the token string.

### 1.1. States that must not be confused

| Scenario | Meaning | How RS should handle it |
|---|---|---|
| **Expired token** | Reached the end of validity per AS/policy | Reject the token, typically **401 invalid_token** |
| **Token revoked early** | AS invalidated the token before scheduled expiration | Reject the token, typically **401 invalid_token** |
| **Active token lacking scope** | Valid token, but lacks permission to perform the operation | **403 insufficient_scope** if aligned with Bearer policy |
| **Token intended for another API** | Audience does not allow the current RS to accept it | Reject, typically **401 invalid_token** |
| **AS does not respond to introspection** | RS lacks evidence of whether the token is valid | **Fail closed**, typically **503** or appropriate infrastructure error |
| **Client holds stale lifetime info** | Client's clock or state is outdated | RS still decides based on the trusted source |

A token can be **unexpired** yet still invalid because it was revoked, has the wrong audience, or violates another security policy. Conversely, **a user still being logged in** does not prove that the current access token is unexpired.

## 2. Three types of time information to understand clearly

### 2.1. expires_in: relative lifetime in the token issuance response

The AS may return **expires_in**, indicating the remaining seconds of validity reported at the time the response was issued. Example:

~~~json
{
  "access_token": "V3pM8tQ4rX9aH2sK6wC7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

The value **900** means roughly **15 minutes**. The Client can use this information to estimate when it needs to obtain a new token; this is **not** a guarantee that the token will remain valid for a full 900 seconds, as the token may be revoked earlier.

Per [RFC 6749, Section 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), **expires_in** is a recommended field in a successful response, not a field guaranteed to appear in every implementation. If absent, the Client must rely on its contract with the AS; it should not assume the token lives indefinitely.

### 2.2. exp: absolute expiration timestamp

In many metadata structures such as introspection responses, **exp** indicates the **absolute timestamp** when the token expires, measured in seconds since the Unix epoch. Illustrative example:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

The number **1893456000** corresponds to **01/01/2030 00:00:00 UTC**. If the verification time has reached that timestamp, the token is no longer valid per the lifetime stated in metadata.

Distinguish between:

- **expires_in** is a **duration** in seconds, usually appearing in the token issuance response for Client management.
- **exp** is an **absolute timestamp**, which may appear in introspection info for RS verification.
- **iat**, if present, is the issuance time; by itself it **does not** prove the token is unexpired.
- **nbf**, if present, is the time before which usage is disallowed; it **does not** replace exp.

**Important for opaque tokens:** The RS cannot see exp by parsing the opaque string. The RS only knows exp when retrieving metadata from introspection or an equivalent trusted state source.

### 2.3. active: validity conclusion provided by the AS

In [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), **active** is a required Boolean field in the introspection response:

- **active = true:** the AS confirms the token is currently active under the AS's verification context and rules.
- **active = false:** the token is inactive or cannot be considered active in the query context. The cause may be expiration, revocation, invalidity, or another reason the AS does not disclose.

**active = false does not have to include "expired" info.** For instance, a response for an expired token can simply be:

~~~json
{
  "active": false
}
~~~

Do not rely on the AS returning detailed expiration reasons, and do not treat **active = true** as permission to access all APIs. The RS must still enforce policies for **audience, scope, lifetime if present, additional conditions, and permissions on specific resources**.

Under RFC 7662, **exp** and many other metadata fields are **optional**. If the AS does not provide exp, the RS should not compute an opaque token's expiration from its characters. It may rely on active per a trust contract with the AS and use a short cache TTL per policy; or reject if the system strictly requires receiving exp without an alternative guarantee.

## 3. Illustrative timeline: from issuance to expiration

Suppose an AS issues an opaque access token to a Client at **14:00:00** with a **15-minute** lifetime. The RS is **orders-api**, requiring scope **orders:read** and audience **orders-api**.

| Timestamp | Event | Expectation |
|---|---|---|
| **14:00:00** | AS issues token with expires_in = 900 | Client receives token, schedules getting a new token |
| **14:05:00** | Client uses token to call GET /orders | RS introspects; if active and authorized, accepts |
| **14:14:15** | Client sees token is about to expire | May proactively request a new token early to avoid failed requests |
| **14:14:59** | Token is still before expiration | May be valid if unrevoked and meeting policy |
| **14:15:00** | Expiration reached | Token must be rejected based on lifetime |
| **14:15:05** | Client tries to use old token | RS rejects, typically 401 invalid_token |
| **14:15:10** | Client has received a valid new token | Client retries per policy; RS verifies the new token |

**Note:** The times above are an idealized example. In reality there is network latency, clock drift, AS processing time, and caching. Therefore, the Client should have a **buffer margin** when proactively replacing tokens; the RS must not assume time calculated by the Client is always accurate.

### At the exact boundary timestamp, is the token still valid?

For JWTs, the **exp** claim per RFC 7519 requires the current time to be **strictly less than exp** (a small clock skew leeway may be applied per policy). With opaque tokens, the AS decides the validity window; if exp metadata is used, a strict policy treats **now >= exp** as expired.

If policy allows clock skew leeway, define it explicitly, keep it small, and understand that leeway widens the acceptance window. Never arbitrarily "extend by 5 minutes" because a Client or RS clock is off.

## 4. How does the Resource Server detect an expired opaque token?

### 4.1. Cannot verify by reading the opaque string

The Client calls the API:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer V3pM8tQ4rX9aH2sK6wC7
~~~

From the string above, the RS cannot know **expires_in**, **exp**, **aud**, **scope**, or revocation status. In the OAuth 2.0 opaque token model, the RS usually sends the token to the AS's **introspection endpoint** via an authenticated request:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=V3pM8tQ4rX9aH2sK6wC7&token_type_hint=access_token
~~~

This is an illustrative example. How the RS authenticates with the AS may be client authentication, mTLS, or a method supported by the AS. **Only call the configured trusted AS endpoint, transmit over TLS, and never put access tokens in URLs or logs.**

### 4.2. Response when the token is active

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

The RS must perform at least the steps appropriate to the security contract:

1. Ensure the response comes from the trusted AS, matching the token and context being verified.
2. Check that **active** is strictly Boolean **true**.
3. If **exp** is present, confirm the current time is still before expiration. If policy requires exp and the response lacks it, handle per mandatory-data policy.
4. Verify **audience** is for **orders-api**, via the aud claim or an equivalent trusted binding from the AS.
5. Check that the token has **orders:read** if the API requires that permission.
6. After token verification, continue checking business permissions: is **user-42** allowed to read the requested orders?

If the response has active true yet exp is already in the past, the RS should **reject per lifetime**, while logging the inconsistency for investigation. Do not treat active true as overriding everything if policy requires checking exp.

### 4.3. Response when the token is invalid

~~~json
{
  "active": false
}
~~~

The RS rejects the token. The AS may not disclose why the token is inactive; thus the RS usually only determines that the token **is no longer permitted to be accepted**, rather than always distinguishing expiration from revocation.

### 4.4. Illustrative verification sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as orders-api
    participant K as Cache introspection
    participant A as Authorization Server

    C->>R: GET /orders với bearer token
    R->>K: Tìm metadata cho token/ngữ cảnh
    alt Cache còn hạn
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc hết TTL
        R->>A: POST /introspect (RS xác thực)
        alt AS phản hồi tin cậy
            A-->>R: active, exp, aud, scope...
            R->>K: Cache với TTL giới hạn
        else AS timeout hoặc lỗi
            A--xR: Không xác minh được
            R-->>C: Lỗi tạm thời (fail closed)
        end
    end
    opt Có metadata hợp lệ
        R->>R: Kiểm tra active, exp, aud, scope và quyền dữ liệu
        alt Token và quyền hợp lệ
            R-->>C: 200
        else Token hết hạn/không hợp lệ
            R-->>C: 401 invalid_token
        else Thiếu scope
            R-->>C: 403 insufficient_scope
        end
    end
~~~

The diagram emphasizes that a **cache hit does not mean skipping the exp check**: the RS must still ensure the verified result remains valid for the current request's time and context.

## 5. Caching introspection: avoiding accepting tokens past expiration

Introspection can increase latency, AS load, and network dependency. Caching verification results reduces repeated queries for the same token, but if the TTL is misconfigured, the RS may continue accepting expired or revoked tokens.

### 5.1. Principle: cache TTL must not exceed remaining lifetime

Suppose at **14:10:00**, the AS returns **active = true** with exp corresponding to **14:15:00**. The positive cache policy allows up to 10 minutes. The RS still must not cache **active = true** until **14:20:00**. The cache can live **at most about 5 minutes**, typically minus a safety margin to handle clock skew.

An illustrative formula:

~~~text
ttl_policy = 30 giây
remaining = exp - now
clock_margin = 2 giây

positive_cache_ttl = max(
    0,
    min(ttl_policy, remaining - clock_margin)
)
~~~

If the policy TTL is 30 seconds but the token only has 8 seconds left, with a 2-second safety margin, the TTL should not exceed **6 seconds**. On the next request, the RS can still check exp directly from cached metadata; that avoids accepting expired results even if a cache layer has drift.

The formula is a suggestion for systems with **reliable exp**. If introspection does not return exp, the RS cannot determine remaining lifetime from the token alone; TTL must rely on the AS contract, security requirements, and stale-state tolerance, possibly requiring direct verification for sensitive operations.

### 5.2. Caching active and inactive is not the same

- **Caching active = true:** helps reduce verification load. The longer the TTL, the wider the window of **failing to notice revocation or state changes**.
- **Caching active = false:** can reduce load for repeated bad tokens, but should only be cached briefly with a bounded entry count to prevent abuse and memory exhaustion; do not assume the AS will always return the same inactive reason.
- **Introspection failures:** timeouts, network errors, or 5xx are not evidence of active false. Never record them as "token expired" merely because the AS temporarily failed to respond.

Cache keys must distinguish the **token value and verification context**: AS/issuer, tenant if applicable, Resource Server/audience, and relevant policy. An internal HMAC of the token can be used as part of the key so bearer tokens are not exposed in cache keys or logs. Avoid using only a few prefix characters of the token or reusing responses from another RS.

### 5.3. Caching does not replace lifetime checks on request evaluation

Bug example:

~~~text
14:10:00  RS introspect token: active = true; exp = 14:15:00.
14:10:00  Cache lưu cả kết quả trong 10 phút.
14:16:00  RS đọc cache: active = true.
14:16:00  RS cấp quyền vì chỉ kiểm tra active.
~~~

The RS accepted stale information. Even when the AS behaves correctly, how caching is used can introduce a vulnerability.

The proper handling is to **cap TTL by exp and check exp when making the decision**. If the result is past its usable lifetime, refresh the information or reject.

### 5.4. Be careful with two types of "detection lag"

Expiration and revocation are two different events:

- **Expiration per known exp:** the RS can know exactly when the token expires, so caching must never let the RS keep accepting past that point.
- **Revocation before exp:** the RS may not know the AS just changed state until the cache expires or receives a cache eviction event. TTL is part of the **revocation lag** budget.

A system requiring near-instantaneous revocation needs suitable cache policies, invalidation mechanisms, and end-to-end testing. **Opaque tokens support centralized state, but do not automatically guarantee instant revocation across all RSs.**

## 6. What should the Client do when an access token is about to expire or has expired?

The Client does not decide whether a token is valid before the RS. However, the Client should use the lifetime provided by the AS to **minimize calling APIs with expired tokens**, reducing 401s and improving user experience.

### 6.1. Proactively acquire a new token before expiration

Upon receiving expires_in = 900 seconds, the Client can record the expected expiration time using a **monotonic clock** for remaining duration within a process, or store an appropriate timestamp to recover after restart. To avoid network and clock errors, the Client should **obtain a new token earlier than actual expiration by a buffer**.

Example:

~~~text
AS cấp token lúc khoảng 14:00:00, expires_in = 900 giây.
Client đặt thời điểm thay token dự kiến: 14:14:00.
Ngân sách dự phòng: 60 giây.

14:13:30 -> dùng token cũ nếu còn hợp lệ.
14:14:00 -> bắt đầu lấy token mới theo grant hiện có.
14:15:00 -> token cũ hết hạn theo AS.
~~~

The **60-second** buffer is only an example. Choose it based on real latency, token acquisition method, AS limits, and the expires_in value; do not hardcode it for tokens living only a few dozen seconds. Controlled jitter can be added so many Clients do not all request tokens at the exact same instant.

Because a token can be revoked early, **proactive replacement before expiration does not replace handling 401 from the RS**.

### 6.2. How is a new access token obtained?

This depends on the grant and credentials the Client holds:

| Context | Typical next step |
|---|---|
| Client has a valid, permitted **refresh token** | Call the token endpoint with the refresh token to receive a new access token |
| Client uses **client_credentials** | Use Client authentication credentials to request a new access token; do not assume a refresh token exists |
| User application lacks a refresh token or refresh failed | May need to restart the authorization/login flow per policy |
| Refresh token expired, revoked, or rejected | Do not extend the old access token yourself; rerun the process allowed by the AS |
| AS/token endpoint is failing | Limit retries, handle temporary notifications, and protect Client data; do not accept expired tokens yourself |

**A refresh token differs from an access token.** Refresh tokens are used with the AS/token endpoint to request a new access token; **never send a refresh token to a Resource Server as a bearer access token**. Not every grant or application receives a refresh token.

Example refresh request (when issued and the Client is permitted to use refresh tokens):

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&client_id=order-web
~~~

Minimal example to illustrate data fields. The Client authentication method must follow AS requirements; some Clients must authenticate via secret, private key, mTLS, or another supported mechanism. Do not assume client_id alone suffices for every Client.

A successful response may include:

~~~json
{
  "access_token": "L8qV2nH6mP5zT3wR9x",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "new-refresh-token-if-issued"
}
~~~

If the AS uses **refresh token rotation** and returns a new refresh token, the Client must store the new value securely and use it per AS rules, avoiding reusing invalidated tokens. When multiple concurrent requests detect an expired access token at once, **synchronize the refresh** so multiple threads do not share the old refresh token and cause errors/session locks.

### 6.3. If the RS returns 401, should the Client automatically retry?

Yes, but under clear conditions:

1. Receive 401 and inspect the returned authentication details, such as **invalid_token** per RFC 6750.
2. Determine whether the Client can obtain a valid new token using an issued mechanism.
3. Only retry the request after actually receiving the **new access token**; set a retry limit so it does not create an infinite loop.
4. For operations that create/transfer funds/modify data, design **idempotency** or check business state to avoid duplicate execution when unsure whether the old request was processed.
5. If there is no way to obtain a new token, transition to the appropriate authorization flow; do not "edit" the token or increase lifetime at the Client.

Note: **401 does not always mean the token expired**. The token may be revoked, have the wrong issuer, wrong audience, or be invalid for another reason. Do not assume a single refresh will fix every authentication failure.

## 7. HTTP status codes and errors to distinguish

When protecting APIs with Bearer tokens, refer to [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

| Case | Typically appropriate response | Meaning |
|---|---|---|
| No valid credentials | **401 Unauthorized** with appropriate WWW-Authenticate | Valid token/authorization required |
| Access token expired, revoked, or invalid | **401**, usually with **invalid_token** | Token in use is not accepted |
| Access token valid, but lacking scope | **403**, usually with **insufficient_scope** | Has token, but lacks needed permissions |
| User lacks permission on specific record | **403** or **404** depending on policy | Should not expose resource existence if security requires hiding it |
| Introspection timeout/AS error and no valid cache | **503** or appropriate infrastructure error | Cannot verify token; not proof that the token expired |
| Token valid and access permitted | Appropriate **2xx** | Request can be processed |

Example RS returning 401 when receiving an expired token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Public messages should give the Client enough to handle the response **without disclosing sensitive details** (such as account status, internal causes, or token values). More detail can be recorded in protected logs, per privacy and security policies.

When introspection fails, the RS should avoid mapping every timeout to **401 invalid_token**: doing so causes Clients to refresh pointlessly and can add load to a degraded AS. Distinguishing **verification unavailable** errors from **token determined invalid by the AS** improves operational accuracy.

## 8. Designing safe expiration verification at the Resource Server

### 8.1. Sample policy

Suppose **orders-api** requires:

- Token from the **configured AS** and authenticated introspection.
- Active token.
- Audience must include **orders-api**.
- Scope must contain **orders:read** for read operations.
- If exp is present, **now < exp**; if exp is absent, enforce mandatory-data policy or an explicit alternative AS contract.
- Permissions on orders are verified after token verification.
- Positive cache at most **20 seconds**, never exceeding remaining lifetime; network errors must not turn into active = true.

### 8.2. Pseudocode for verifying a request

This is **Python pseudocode** to explain verification order, not a ready-made library. Functions interacting with the AS, cache, HMAC, and HTTP must be implemented with trusted libraries and concrete contracts.

~~~python
def authorize_orders_read(raw_token, now_utc_seconds):
    if not raw_token:
        return reject(401, "missing_token")

    # Khóa cache phải gắn với token, issuer, audience và ngữ cảnh policy.
    # Dùng HMAC nội bộ thay vì để lộ raw bearer token trong cache key.
    key = safe_cache_key_hmac(
        raw_token,
        issuer="https://auth.example.vn",
        audience="orders-api",
        policy="orders-read-v1",
    )

    info = introspection_cache.get_valid(key, now_utc_seconds)

    if info is None:
        try:
            info = trusted_as.introspect(
                raw_token,
                authenticate_resource_server=True,
                timeout_ms=200,
            )
        except (Timeout, NetworkFailure, ServerFailure):
            # Không có bằng chứng token sai/hết hạn; từ chối vì không xác minh được.
            return reject(503, "token_validation_unavailable")

        if not is_well_formed_trusted_introspection_response(info):
            return reject(503, "invalid_introspection_response")

        if info.get("active") is True:
            expires_at = info.get("exp")
            if expires_at is not None:
                ttl = max(0, min(20, expires_at - now_utc_seconds - 2))
            else:
                # Chỉ dùng nếu hợp đồng AS cho phép không có exp.
                ttl = 5
        else:
            # Cache inactive ngắn, có giới hạn để tránh bị lạm dụng.
            ttl = 3

        if ttl > 0:
            introspection_cache.put(key, info, ttl_seconds=ttl)

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    expires_at = info.get("exp")
    if expires_at is not None and now_utc_seconds >= expires_at:
        return reject(401, "invalid_token")

    # Nếu exp bắt buộc theo policy và thiếu, phải từ chối,
    # thay vì cho rằng token không bao giờ hết hạn.
    if require_exp_by_policy() and expires_at is None:
        return reject(401, "invalid_token")

    if "orders-api" not in normalize_audience(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Còn phải xác minh quyền với từng tài nguyên nghiệp vụ.
    return continue_to_resource_authorization(info.get("sub"))
~~~

**Do not copy pseudocode verbatim into production.** Numbers like **200 ms**, **20 seconds**, **5 seconds**, **3 seconds**, and the **2-second** margin only illustrate trade-offs; choose them based on SLOs, revocation requirements, clock skew, and AS load. This code also assumes the API requires an explicit audience; if the AS has a trusted alternative contract, express it with an equivalent check. Ensure caching storage never uses raw tokens in logs or readable keys.

### 8.3. Distinguishing expiration errors from other security issues in implementation

Token verification is a chain of conditions, not a single time comparison:

~~~text
Token có mặt?
    ├─ Không → 401
    └─ Có
         │
         ▼
Xác minh được token qua AS/cache tin cậy?
    ├─ Không vì lỗi hạ tầng → Fail closed, 503/lỗi tương đương
    └─ Có
         │
         ▼
active = true và chưa hết hạn?
    ├─ Không → 401 invalid_token
    └─ Có
         │
         ▼
Đúng AS, audience và các ràng buộc?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Đủ scope?
    ├─ Không → 403 insufficient_scope
    └─ Có
         │
         ▼
Có quyền trên tài nguyên?
    ├─ Không → 403/404 theo chính sách
    └─ Có → Xử lý request
~~~

## 9. Scenarios prone to production failures

### 9.1. Clock skew between AS and RS

**Problem:** The AS and RS are 40 seconds apart; the RS only looks at exp in metadata and uses its own clock. If the RS clock runs slow, the RS risks accepting a token that has expired in real time.

**Practice:** synchronize time via a reliable mechanism, monitor clock drift, calculate TTL conservatively, avoid extending lifetimes due to lack of sync. For JWT tokens, small clock leeway may exist per policy; for opaque tokens, prioritize AS evaluation of active/exp and time relationships.

### 9.2. Multiple requests simultaneously detect an expired token

**Problem:** 20 requests from a Client receive 401 almost simultaneously, and each request refreshes independently. If the AS uses refresh token rotation, requests can compete using the old token and fail, even causing the session to be invalidated under reuse detection.

**Practice:** use a **single-flight/lock** mechanism when acquiring a new token, update the refresh token store consistently, dispatch requests after obtaining the new access token, and apply retry limits.

### 9.3. Long-running background job

**Problem:** A job processes for 45 minutes while the access token only lives 15 minutes. The job fetches a token at startup and reuses it indefinitely, causing API calls at minute 20 to return 401.

**Practice:** manage tokens with a dedicated component, check remaining lifetime before requests, and obtain a new token per the corresponding grant when needed. Never ask the AS to raise TTL excessively just to avoid writing refresh logic.

### 9.4. Client still shows "logged in"

**Problem:** The application session is still active, yet the access token sent to the API has expired.

**Understanding:** UI sessions, ID tokens (if using OpenID Connect), access tokens, and refresh tokens have **different lifecycles**. Access token expiration does not automatically mean the user was just logged out, nor does it guarantee a token can always be reissued without interaction.

### 9.5. Mistakenly caching active indefinitely

**Problem:** The RS caches active true for 30 minutes when the token only has a 5-minute TTL, and keeps accepting requests past minute 5.

**Practice:** bound cache TTL by remaining lifetime and always check exp when present; add mechanisms to avoid accepting stale data when a token is revoked.

### 9.6. Confusing AS timeout with token expiration

**Problem:** The RS gets an introspection timeout, immediately returns 401, and the Client continuously requests new tokens. The system adds load to the AS without solving the root cause.

**Practice:** classify infrastructure errors, fail closed, apply bounded timeouts/retries, and monitor. Only return invalid_token when grounded in the verification source or token policy.

## 10. Recommended test scenario suite

| Scenario | Simulated data | Expected outcome |
|---|---|---|
| Unexpired token, valid audience/scope | active true; exp in the future | Passes token verification, proceeds to data permission check |
| Exactly at exp timestamp | now = exp | Reject token per strict policy |
| Past exp | now > exp, even if cache has active true | Reject 401 invalid_token |
| AS returns active false | Without exp | Reject; do not guess reason |
| Token revoked before exp | AS returns active false on cache miss | Reject; check detection lag while cache is still valid |
| AS does not provide exp | active true, valid audience/scope | Apply mandatory metadata policy or alternative verification contract |
| Wrong audience | active true, unexpired, aud of another API | Reject |
| Missing scope | active true, right aud, insufficient scope | 403 insufficient_scope |
| Introspection timeout | No valid cache | Fail closed; appropriate infrastructure error |
| Cache near token expiration | Token has only 4 seconds left, policy TTL 30 seconds | Cache TTL does not exceed token remaining life |
| Slow RS clock | exp approaching, skewed clock | Do not accept past expiration; control skew |
| Two requests both receive 401 | Client has refresh token rotation | Only one refresh in flight, avoiding refresh token replay |
| New token after refresh | New token has appropriate lifetime and scope/audience | RS verifies new token independently; does not use old token metadata |

For multi-region or multi-RS systems, also test **distributed caches**, clock drift, delayed state updates at the AS, and actual revocation lag.

## 11. Risk-appropriate expiration strategy

**Short-lived access tokens** reduce the usage window if a token is stolen, but increase token renewal frequency and Client dependency on the AS. **Long-lived access tokens** reduce re-issuance frequency, but widen the abuse window and can let old permissions persist longer without state checks.

When designing, decide based on:

1. **Client type:** backend apps, browsers, mobile, connected devices, and background jobs have different storage and renewal models.
2. **Resource sensitivity:** payments, permission changes, and personal data carry different risk than low-sensitivity reads.
3. **Revocation capability:** can the AS update state quickly; how long are RSs caching introspection?
4. **AS reliability:** can Clients fetch new tokens upon expiration; can introspection handle the load and latency?
5. **Scope and audience restrictions:** tokens only carry permissions needed for a specific API scope, even while unexpired.
6. **Protecting tokens from replay:** TLS, secure Client storage; consider sender-constrained tokens like mTLS or DPoP when needed.

There is no single "standard TTL" suited to every OAuth deployment. Even if an access token has a distant exp, **the AS can still revoke it early**, and the RS must detect this via introspection or trusted state per policy.

### Quick comparison with JWT access tokens

In signed JWTs (JWS), **exp** is usually a claim in the payload that the RS can verify locally after checking signature, issuer, audience, and other conditions. With **opaque tokens**, the RS cannot read exp from the string and typically needs **introspection or a state source**. Thanks to centralized state, the AS can signal when a token has been invalidated early; in return, connectivity, caching, and fault tolerance must be managed.

Both types must reject expired tokens. **Expiration mechanisms do not exempt checking scope, audience, and data permissions.**

## 12. Practical checklist

- [ ] Define access token lifetime based on API sensitivity and Client type.
- [ ] Client reads expires_in when provided by the AS; plans to acquire a new token before expiration with a reasonable buffer.
- [ ] Client knows which grant can be used to obtain a new access token; never assume every Client has a refresh token.
- [ ] When refresh tokens are rotated, store the new token safely and handle refresh contention.
- [ ] RS verifies opaque tokens via the AS/trusted store; never parse opaque strings to extract exp or scope.
- [ ] RS rejects active false and enforces exp, audience, scope, and resource permission policies.
- [ ] Positive cache TTL is bounded by remaining token lifetime if exp is present; accurate cache key context.
- [ ] Policy for handling introspection missing exp is explicitly documented.
- [ ] Distinguish 401 invalid_token, 403 insufficient_scope, and temporary verification errors.
- [ ] Have timeouts, bounded retries, fail closed, and introspection availability monitoring.
- [ ] Synchronize clocks and measure drift; test requests at the exp boundary.
- [ ] Never log raw bearer tokens/refresh tokens in logs, URLs, or telemetry.
- [ ] Test expiration, revocation, caching, concurrent refreshes, and AS failures in a production-like environment.

## 13. Review questions

1. How do **expires_in** and **exp** differ? Can an RS receiving an opaque token read exp from the token itself?
2. Why does **active = false** not definitively indicate the cause is expiration?
3. A token has reached exp, yet cache still has active true: what must the RS do?
4. If the AS returns active true without exp, what policy should guide the RS's decision?
5. When an access token expires, is the Client always issued a refresh token to get a new one?
6. Why should 401 invalid_token and 503 from an introspection timeout be distinguished?
7. Can scope, audience, and per-order permissions be skipped while a token is unexpired?
8. How do you design a cache TTL that both reduces AS load and limits the risk of accepting no-longer-valid tokens?
9. Why must the Client synchronize refreshes when using refresh token rotation?
10. How should a job that runs for 60 minutes be designed when the access token lives for 15 minutes?

**Core takeaway:** Access token expiration is a genuine security boundary. In an **opaque access token** architecture, the RS must obtain validity evidence from the **Authorization Server or a trusted state source**, enforce **active, exp if present, audience, scope, and resource permissions**, and design **caching that never extends token validity**. The Client obtains new tokens via permitted flows; introspection failures must be handled safely without mistaking them for expired tokens.

## Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token issuance responses, expires_in, grants, and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, exp, and metadata for RSs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): invalid_token and insufficient_scope error notices.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): distinguishing early revocation from time-based expiration.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): exp claim and time interpretation in JWTs for comparison.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security practices for tokens, Clients, and refresh tokens.
