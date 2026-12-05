# Expiring Tokens

An access token can be **active at the current moment** yet **expire only seconds later**. This situation is called an **expiring token** — a token **about to expire**, distinct from an **expired token** — a token **that has already expired**. If a client keeps sending a token up to the final second, the application may encounter `401 invalid_token` errors during page loads, parallel API calls, or long-running tasks. However, if it refreshes too early or too often, the Authorization Server may get overloaded, refresh tokens may be reused repeatedly, and security risks may arise.

In an **opaque access token** system in OAuth 2.0, expiration cannot be determined by decoding the access token string. The **Client** typically relies on `expires_in` from the token endpoint and session state; the **Resource Server (RS)** verifies validity via **OAuth 2.0 Token Introspection (RFC 7662)**, using `active` and trusted metadata such as `exp` if provided. With JWT access tokens, the RS can check the `exp` claim after verifying the signature and other required conditions.

The **"Expiring token"** lesson in the **Expiration** chapter guides how to distinguish expiring/expired tokens, calculate a safe refresh time, handle concurrency across multiple requests/replicas, bind introspection caches to expiration, manage refresh token rotation, and handle Authorization Server unavailability. The goal is to maintain a stable experience **without relaxing security conditions**.

> **Core principle:** The Client can **proactively obtain a new access token before the old token expires**, but the Resource Server must **reject tokens whose validity has expired**. Token lifetime cannot be extended simply by increasing cache TTL or altering the client-side clock.

## 1. How does "expiring" differ from "expired"?

Suppose an opaque access token is issued by the AS at **10:00:00**, with a lifetime of **300 seconds**. Then:

| Timestamp | Status by expiration | Appropriate action |
| --- | --- | --- |
| 10:00:00 | Newly issued token, 300 seconds left | Client can use it |
| 10:04:00 | 60 seconds left | Client can prepare to refresh per policy |
| 10:04:45 | 15 seconds left | **Expiring** token; avoid sending new requests that risk exceeding the deadline |
| 10:05:00 | Expiration mark reached | **Expired** token by expiration |
| After 10:05:00 | Already expired | Do not present the old token expecting acceptance |

The timestamps above are only **examples**; OAuth 2.0 does not mandate that every access token live 5 minutes, or must be refreshed exactly 60 seconds before expiration.

Three independent questions must be distinguished:

1. **Still within lifetime?** Has the token's expiration time not yet been reached?
2. **Still active?** Has the AS not revoked or disabled the token per policy?
3. **Permitted for the request?** Does the token have the required audience, scope, subject/client, and resource permissions?

A token with 4 minutes left that **has been revoked** must still be rejected. A token with 4 minutes left and active status but a Billing audience must also not be accepted at the Orders API. Conversely, an expiring access token can still be valid **at verification time** if all other conditions are satisfied.

### 1.1. Lifecycle diagram

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Token bắt đầu có hiệu lực
    Active --> Expiring: Còn ít thời gian theo ngưỡng client
    Expiring --> Expired: Đạt mốc hết hạn
    Active --> Revoked: AS thu hồi trước hạn
    Expiring --> Revoked: AS thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
    note right of Expiring: Expiring là trạng thái theo chính sách client
    note right of Revoked: Revoke và expire là hai nguyên nhân khác nhau
```

**Expiring is not a mandatory protocol state.** It is an **operational threshold defined by the client** to prepare to fetch a new token. The AS does not necessarily have a stored state named `EXPIRING`.

## 2. Distinguishing `expires_in`, `exp`, `iat`, and `nbf`

When working with expiration, it is easy to confuse **duration** and **absolute point in time**.

| Property | Where commonly seen | Meaning | Unit |
| --- | --- | --- | --- |
| **`expires_in`** | OAuth token endpoint response | Duration the access token is valid, e.g. `300` | **Seconds** |
| **`exp`** | Introspection metadata if AS returns it; JWT claim | Absolute expiration timestamp (*expiration time*) | **Unix seconds / NumericDate** |
| **`iat`** | JWT or introspection metadata when present | Time when the token was issued | Unix seconds |
| **`nbf`** | JWT or metadata when present | Time before which the token is not yet accepted | Unix seconds |
| **`active`** | Introspection response | AS assessment that the token is active in context | Boolean |

### 2.1. Example of `expires_in` at the token endpoint

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "opq_6hP9...opaque-value...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

**`expires_in: 300` is not a Unix timestamp.** It represents a duration of **300 seconds**, not "Jan 1, 1970 plus 300 seconds." Per RFC 6749, `expires_in` is **recommended** in the token response; if absent, the AS must provide the lifetime via other means or the client needs a specific contract.

The client should use the value advertised by the AS, rather than assuming all tokens have the same TTL.

### 2.2. Example of `exp` in an introspection response

The RS may receive:

```json
{
  "active": true,
  "token_type": "Bearer",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Suppose the RS's trusted clock reads:

```text
nowEpochSeconds = 1893455700
exp             = 1893456000
remaining       = exp - nowEpochSeconds = 300 giây
```

`exp` means an **absolute point in time**, unlike `expires_in`. In JWT, RFC 7519 specifies that a token **must not be accepted on or after `exp`** (a small clock skew allowance may be applied per policy). When using opaque tokens, the AS typically evaluates expiration when determining `active`; the RS must still respect time limits in the contract and must not use positive caches past token expiration.

### 2.3. `exp` is not required to be present in introspection

**RFC 7662 requires `active` in a successful introspection response**; `exp`, `scope`, `aud`, and other metadata are optional fields. Therefore:

```json
{"active": true}
```

may be a structurally valid introspection response, **but not necessarily enough data** for the RS to enforce audience, scope, and caching policies.

If an API requires `exp` to bound caching but the AS does not return it, there are two safe approaches:

- Use a **finite introspection TTL** per AS–RS policy, or **do not cache** positive results on sensitive paths.
- Agree with the AS to provide `exp` or an equivalent trusted guarantee if accurate revocation/expiration SLOs must be met.

**Do not decode an opaque token yourself to fabricate `exp` or extract it from a substring that looks like Base64/JWT.**

## 3. Who is responsible for an expiring token?

The **Authorization Server** determines the lifetime when issuing the token, checks policies, and manages revocation. The **Client** decides when to request a new token to avoid a disrupted experience. The **Resource Server** decides whether to accept the token at request processing time based on trusted evidence.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    C->>AS: POST /token
    AS-->>C: opaque access token + expires_in=300
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: Introspection khi cần
    AS-->>RS: active=true, aud, scope, exp
    RS-->>C: 200 nếu đủ quyền
    Note over C: Token gần hết hạn theo ngưỡng client
    C->>AS: Xin access token mới bằng grant được phép
    AS-->>C: Access token mới (và RT mới nếu rotate)
    C->>RS: Request mới bằng access token mới
```

Important: a client does not always have a refresh token. With **client credentials**, the client can request a new access token via client authentication. With **Authorization Code + PKCE**, issuing subsequent tokens depends on a refresh token and AS policy or requires re-authorization.

### 3.1. Do not treat the client's countdown as an authoritative source

A client may have a timer estimating the token expires in 20 seconds, yet the AS may have already **revoked the token** or changed policy right then. Browsers/mobile devices can also have skewed clocks or be paused. The client uses the countdown to **optimize user experience**, not to decide whether the token is accepted by the RS.

## 4. Choosing when to refresh before expiration

Do not wait until `expires_in` hits 0 to request a new token. Network round trips, AS processing time, queue delays, and clock skew can cause the token to expire before the final request reaches the RS.

One approach is to use a **safety window**:

```text
remainingLifetime = estimatedExpiration - currentTime

if remainingLifetime <= refreshWindow:
    acquireNewAccessToken()
else:
    reuseCurrentToken()
```

For example, a token TTL of 300 seconds and a refresh window of 45 seconds:

```text
T0         = 10:00:00  nhận token
T_refresh  = 10:04:15  bắt đầu xin token mới
T_expire   = 10:05:00  token cũ không còn hợp lệ theo hạn
```

**45 seconds is only an illustrative choice**, not a mandatory OAuth value.

### 4.1. Factors determining the refresh window

- **P95/P99 time to AS**: how long does calling the token endpoint take under high load?
- **Remaining time when the request reaches the RS**: network latency and queue time must be included.
- **Clock skew and clock accuracy**: are client/AS/RS nodes synchronized?
- **Token TTL**: do not use a 60-second window for a token that only lives 30 seconds without handling edge cases.
- **Client type**: BFF, batch worker, server-to-server, and SPA background tabs behave differently.
- **System load**: many clients refreshing at the same point can cause a thundering herd.
- **Data/task requirements**: long tasks or sensitive operations may require ensuring the token is still valid at processing start.

A design can choose the window based on a **fraction of TTL with min/max bounds** and **bounded jitter** to spread load. Do not use a generic formula that immediately treats every freshly issued token as "expiring."

### 4.2. Example of choosing the refresh point

```text
function refreshLeadTime(tokenTtlSeconds):
    if tokenTtlSeconds <= 0:
        return IMMEDIATE_REFRESH_OR_REAUTH

    // Policy minh họa: 10% TTL, tối thiểu 5s, tối đa 60s.
    lead = min(60, max(5, tokenTtlSeconds * 0.10))

    // Không đặt lead >= toàn bộ TTL.
    return min(lead, tokenTtlSeconds * 0.5)
```

The function above is only an example. A real system must measure latency, choose thresholds matching AS reliability, avoid continuous refreshing if token TTL is very short, and handle cases where the refresh token is no longer valid.

## 5. Computing a safe deadline with clock skew and network latency

Suppose a client records a token response after a 2-second request. If the client only takes `responseReceivedAt + expires_in` as the absolute deadline, it may **estimate slightly late** compared to when the AS started counting the TTL.

A more conservative approach:

```text
requestStartMonotonic = monotonicClock.now()
response = callTokenEndpoint()

ttl = response.expires_in
safety = chosenRefreshLeadTime + networkAndClockAllowance
refreshDeadlineMonotonic = requestStartMonotonic + max(0, ttl - safety)
```

Two types of clocks must be distinguished:

- **Wall clock / Unix time**: used to compare `exp` in metadata/JWT; requires NTP sync and appropriate clock skew handling.
- **Monotonic clock**: used to measure duration from when a token is received or requested within the same process, less affected by system clock adjustments.

If a process restarts, you cannot carry a monotonic clock value over to the new process like a Unix timestamp. A cache shared across processes/regions needs to **store appropriate expiration metadata** and apply its own trusted TTL calculation. Do not reuse a deadline computed in process A as process B's monotonic deadline.

### 5.1. Do not arbitrarily extend token lifetime to "compensate" for clock skew

With JWTs, verifying `exp` may permit a **small clock skew** per policy, but increasing leeway too much widens the token acceptance window. With opaque tokens, the AS is the source of status evaluation, and the RS should not **cache or assume a token remains valid past a known expiration**.

Safe principle: **the client refreshes early to avoid risk**, rather than **the Resource Server allowing expired tokens arbitrarily later**.

## 6. Checking expiring tokens in BFF and service-to-service

A **Backend for Frontend (BFF)** can keep access tokens and refresh tokens in a server-side token store. When the browser calls the BFF with a session cookie, the BFF picks a token with sufficient remaining time and matching audience/scope.

Pseudocode:

```text
function getTokenForOrders(session):
    entry = tokenStore.get(session, audience="Orders")

    if entry exists and entry.hasSufficientRemainingLifetime():
        return entry.accessToken

    return singleFlightRefresh(session, audience="Orders")
```

Key points:

1. The browser **does not need to hold a Bearer token** if the BFF can call the RS on its behalf.
2. The token store must partition by session/client, audience, scope, and access permissions.
3. Refreshes must be **synchronized across requests in the same session**, avoiding reusing an old refresh token.
4. If a new token cannot be safely obtained, do not return data as though the request were authorized.
5. Forward tokens only to **allowlisted backend destinations**, avoiding an open proxy leaking tokens.

### 6.1. Client credentials: no refresh token needed

A batch service can use:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

When an access token is about to expire, the service can **request a new access token using `client_credentials`**, if credentials and policy remain valid. **Do not assume every grant receives a refresh token**; with client credentials, refresh tokens are typically not issued per RFC 6749 recommendations.

Credentials used to call the AS also require separate lifecycle management and rotation. Rotating a client secret **does not mean** changing the expiration of old access tokens; the AS/RS still evaluates old tokens by state and policy.

## 7. SPAs and paused browser tabs: do not rely solely on timers

A browser may put a tab into the background, throttle timers, sleep the machine, or recover from session restore. Thus a `setTimeout` scheduled right at the refresh time **does not guarantee the callback runs on time**.

Approach:

- When the app **starts, resumes, returns a tab to foreground, or right before an API call**, re-evaluate estimated remaining lifetime.
- Do not rely solely on a scheduled timer; include an **on-demand freshness check**.
- Prevent multiple tabs from refreshing simultaneously.
- If the refresh token has expired or the grant is invalid, perform a new authorization flow when needed; do not retry the old token infinitely.
- For public browser clients, apply **Authorization Code + PKCE**; do not embed client secrets in JavaScript.
- Reduce exposure of access/refresh tokens via XSS; consider a server-side BFF holding tokens when possible.

### 7.1. Do not confuse an expiring token with an expired user session

An SPA may still have an active login session with the Identity Provider while the Orders access token has expired; a BFF may still have a session cookie while the access token in the token store has expired. **Sessions and access tokens have different lifecycles.**

Conversely, an unexpired access token does not mean the user still has an active session or may use the token despite logout/grant revocation.

## 8. Refresh token rotation and concurrent request risks

Per **RFC 9700 — OAuth 2.0 Security Best Current Practice**, refresh tokens issued to public clients must have appropriate replay protection such as **sender-constrained refresh tokens** or **refresh token rotation**. Under rotation, using a refresh token successfully can cause the AS to invalidate that token and issue a new refresh token.

Example:

```text
Access token AT1 gần hết hạn
Refresh token RT1 đang hợp lệ

Request A gửi RT1 tới AS
    -> AS cấp AT2 + RT2
    -> RT1 không còn được dùng lại

Request B đồng thời gửi RT1
    -> AS phát hiện token cũ/reuse theo policy
    -> Có thể kích hoạt xử lý token family hoặc grant
```

**If two flows use the same RT1, it is not simply an error you can retry indefinitely.** The exact behavior on reuse depends on the AS, and may lead to revoking the token family and requiring re-authorization.

### 8.1. Single-flight refresh in a single instance

Pseudocode idea:

```text
inFlightRefreshBySession = Map()

function getFreshToken(sessionId):
    entry = tokenStore.get(sessionId)
    if tokenHasEnoughLifetime(entry):
        return entry.accessToken

    if inFlightRefreshBySession has sessionId:
        return await inFlightRefreshBySession[sessionId]

    promise = refreshWithCurrentTokenVersion(sessionId)
    inFlightRefreshBySession[sessionId] = promise
    try:
        return await promise
    finally:
        if inFlightRefreshBySession[sessionId] == promise:
            delete inFlightRefreshBySession[sessionId]
```

This model is for **one process**. With a multi-replica BFF, **distributed coordination**, locks/leases, or versioned compare-and-swap per token family is additionally needed. An in-memory map on one instance **does not protect other instances**.

### 8.2. Updating refresh tokens must be atomic

Suppose the AS returns AT2 and RT2, but the client **succeeds in saving AT2 and fails to save RT2**. The next refresh will try to use the invalidated RT1, potentially triggering reuse detection.

Design requirements:

1. Protect the refresh token store with a transaction or **atomic version update** mechanism.
2. Mark the RT version as used so only one worker is authorized to send the old RT.
3. If a network error occurs **after the AS processed the refresh but before the client received the response**, do not automatically resend RT1 indefinitely; state may be uncertain.
4. Perform safe recovery per AS policy: re-authorization or a client-usable recovery procedure.
5. Do not write RTs to logs, tracing, error responses, or unprotected message queues.

### 8.3. Thundering herd when many clients expire together

If tens of thousands of clients were issued tokens at the same time, all of them may refresh right at `T-60s`. Solutions:

- Use **small bounded jitter** within the refresh window.
- Limit concurrency, back off on transient errors, and apply an appropriate circuit breaker.
- Reuse tokens that still have sufficient lifetime when valid; do not refresh on every request.
- Monitor token endpoint request rates, `invalid_grant` errors, latency, and AS load.
- Do not replay refresh requests in ways that violate rotation/replay policy.

## 9. When a token expires while a request is in flight

A request sent with a token having 5 seconds left may reach the RS after 2 seconds; the RS checks and accepts or rejects it per policy at verification time. For very long processing tasks, the token may expire **while the work is running**.

OAuth **has no universal rule** that every RS must immediately cancel an already-authenticated task if the token expires mid-execution. Policy must be defined per operation type:

| Situation | Approach |
| --- | --- |
| Short GET request, token unexpired when RS verifies | Verify/authorize the request normally |
| Request arrives at RS after token expires | Reject the token |
| Task lasting many minutes/hours | Authenticate at start; optionally re-check permissions at sensitive points per policy |
| Async job after returning 202 | Use properly scoped identity/grant, job authorization, and dedicated credentials; do not store old tokens indefinitely |
| Long download/stream | Have policies on start checks, timeouts, revocation rights, and stream protection |
| Retry after 401 on a write request | Do not blindly replay operations with side effects; use idempotency keys/transaction semantics |

**Do not send an expiring token hoping the RS will "let it slide."** The client should refresh early and have a strategy if a request hits the deadline boundary.

## 10. 401 response: when should you refresh and retry?

Per **RFC 6750**, the RS may return `401 Unauthorized` and a Bearer challenge if the token has expired or is invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

However, **401 does not always mean you just need to refresh**. The token could be revoked, wrong audience, missing grant, or rejected by a sender constraint. Clients must bound their handling mechanism.

A client strategy:

1. Detect `401` and inspect the Bearer error per contract.
2. If the token may have expired and **the client has a valid way to request a new token**, perform one coordinated refresh/acquire.
3. Retry the request only when safe, the new token has the right audience/scope, and the allowed retry count is not exceeded.
4. If the token request returns `invalid_grant` or the refresh token is no longer valid, stop retrying and re-authorize if appropriate.
5. If the RS keeps rejecting the new token, **break the loop** and report a clear error.
6. For **POST/PUT/PATCH/DELETE**, evaluate idempotency/replay safety before retrying; do not repeat a payment or double-effect operation.

### 10.1. Distinguishing 401, 403, and 503

| Outcome | Common meaning | Appropriate action |
| --- | --- | --- |
| **401 + `invalid_token`** | Token not accepted (expired, revoked, or other cause) | Request a new token only if a valid grant exists; bounded retry |
| **403 + `insufficient_scope`** | Token lacks permission for the operation | Do not refresh infinitely with the same scope; valid permissions are needed |
| **403/404 per object policy** | Subject lacks data access permissions | Do not try refreshing to bypass permissions |
| **503 from RS** | Introspection/AS or verification dependency unavailable | Retry with backoff if appropriate; do not conclude the user's session ended |
| **400 + `invalid_grant` from token endpoint** | Grant/refresh token invalid per AS | Stop refresh loop, handle session/re-authorization |
| **401/403 from introspection endpoint** | RS caller may not be authenticated/authorized | RS-side integration error, not the client's token naturally going inactive |

There is no single HTTP mapping for every deployment; follow RFCs and specific API contracts, and **never mask dependency errors by allowing the request**.

## 11. Resource Server verifying an expiring opaque access token

With opaque tokens, the RS typically receives:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_6hP9...opaque-value...
```

The RS calls introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_6hP9...opaque-value...&token_type_hint=access_token
```

Response when active:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Response when inactive can be minimal:

```json
{"active": false}
```

The RS must check:

- Response comes from a **trusted AS**, over HTTPS with introspection caller authentication.
- `active` must be **JSON boolean `true`**, not the string `"true"` or merely HTTP 200.
- **Audience** matches the current Resource Server, not just the same issuer.
- **Scope** is sufficient for the route and matches exact elements, not substrings.
- **Lifetime** is still acceptable per AS/RS contract; if `exp` is present, do not use results past expiration.
- **Sender constraint** (mTLS/DPoP) if required by token/profile.
- **Current object/tenant permissions**, not inferring from scope that all data can be read.

**`active: true` does not replace checking expiration, audience, scope, and resource permissions.** A token near `exp` may be acceptable to complete a short request, but the RS does not guarantee that token will be accepted on the next request.

### 11.1. Where do JWT access tokens differ?

For **signed JWT access tokens (JWS)**, the RS can verify offline:

```text
verify signature + trusted issuer + audience + token profile
AND now < exp (theo clock-skew policy)
AND token not before its valid time
AND scope + request authorization
```

Decoding the Base64URL payload **without verifying the signature** is not validation. Offline JWTs avoid calling the AS per request, but **do not automatically detect revocation before `exp`** without an additional state/denylist mechanism.

| Characteristic | Opaque access token | JWS JWT access token |
| --- | --- | --- |
| How client knows when expiring | `expires_in` or AS contract | `expires_in`; may read claims, but unverified claims must not be trusted blindly |
| How RS proves status | Trusted introspection/lookup | Signature + claims + policy; optionally additional state |
| How RS knows expiration | `active` and `exp` metadata if provided by AS | Verified `exp` claim |
| Early revocation | Fresh introspection can see inactive | Offline signature/`exp` does not automatically see revocations |
| Cache risk | Stale `active` metadata | JWKS/profile cache and state/revocation policy |
| Scope/audience/object | Always must be checked | Always must be checked |

## 12. Introspection cache when a token is about to expire

Caching introspection reduces latency and AS load, but is only safe if **the cache TTL does not extend the token's life**.

Suppose at 10:04:50 a token has 10 seconds left, yet the RS wants to cache metadata for 60 seconds. If the RS uses the full 60 seconds, it may continue accepting the token **after `exp` has passed**.

### 12.1. TTL formula preventing expiration overrun

```text
now = trustedUnixTimeSeconds()
remaining = max(0, exp - now - clockSkewMargin)
positiveTtl = min(configuredMaxCacheTtl, remaining)

if positiveTtl <= 0:
    doNotCacheAsActive()
```

`configuredMaxCacheTtl` must also satisfy revocation latency targets, not just expiration. If the AS does not return `exp`, use a finite TTL agreed with the AS or do not cache positive results on sensitive APIs.

**Do not extend the cache until the client's next refresh**: the old access token and new access token are **two different credentials**; the new token does not grant the old token extra lifetime.

### 12.2. Different types of caches

| Cache | Consumer | Contents | Rules |
| --- | --- | --- | --- |
| **Client-side token cache** | SPA/BFF/service | Issued access token and expected expiration | Refresh/acquire before expiry; do not present expired credentials |
| **RS introspection cache** | RS/gateway | `active`, `aud`, `scope`, `exp` metadata | Finite TTL; do not exceed `exp`; bound stale revocation |
| **Authorization/object cache** | RS/policy engine | Permissions on records, tenants, or objects | Must be invalidated when data permissions change per policy |

Caching token metadata **does not mean caching permission to read all resources**. A token with `orders.read` does not let a user read another tenant's orders just because the RS cached `active: true`.

### 12.3. Cache keys and context

A cache key idea:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + configuredIssuerNamespace
         + introspectionCallerOrResourceContext
```

Do not write raw tokens into logs, URLs, or easily collected cache keys. When the AS scopes metadata by caller, the cache must preserve the proper **RS context**; Orders API must not use Billing API's `active` result as substitute evidence.

### 12.4. Revocation differs from expiration

A token with 5 minutes left can still be revoked right now. If the RS caches `active: true` for 30 seconds, a revoke at the AS may take up to the cache window before being observed by the RS.

| Timestamp | Event | Consequence |
| --- | --- | --- |
| 10:00:00 | RS introspects `active: true`, caches 30 seconds | Token has unexpired metadata |
| 10:00:01 | AS revokes token | AS considers token inactive |
| 10:00:15 | Old token is presented | RS may still use active cache |
| 10:00:30 | Cache TTL expires or is invalidated | RS re-introspects and rejects |

**The TTL formula based on `exp` only prevents caches from outliving expiration**; it does not by itself solve **immediate revocation**. For tight revocation SLOs, use shorter TTLs, proactive invalidation, or fresh verification on sensitive requests.

## 13. Handling errors when refresh or introspection is unavailable

**Expiring tokens** often come with the question: "If the AS fails right when a token is about to expire, what should the system do?"

### 13.1. Client-side: what if time remains?

If the token **still has remaining time and is accepted by the RS**, the client can keep using it per policy while retrying to acquire a new token with appropriate backoff. However:

- Do not extend expiration simply because the token endpoint is failing.
- If the token expires before a new one is obtained, stop presenting the old token and handle the unauthenticated state.
- If the refresh token has been revoked, continuing to use the old access token for its remaining lifetime **is not guaranteed to always be permitted**; AS/RS policy decides.
- Do not retry the old refresh token infinitely when unsure whether the AS already processed the previous request, especially with rotation.

### 13.2. Resource Server: AS errors do not prove a token is active

| Case | Safe behavior |
| --- | --- |
| AS returns HTTP 200 + `active: true` and valid metadata | Proceed to check aud/scope/expiration/permissions |
| AS returns HTTP 200 + `active: false` | Reject token |
| AS timeout, no valid cache | **Do not grant access**, return appropriate service error |
| AS timeout, valid unexpired cache in right context | Can use per defined policy |
| AS timeout, expired cache | Do not reuse stale `active: true` |
| AS returns JSON missing `active` or wrong type | Do not grant access, protocol/integration error |
| RS caller introspection authentication fails | Do not grant access, report integration error |
| Token passed `exp` yet cache hasn't expired due to bug | Do not grant access; fix TTL and test |
| Permission store fails when checking data permissions | Do not default to ALLOW |

**Fail closed** means not granting access when mandatory evidence is missing. It does not mean returning 401 for every error: for dependency failures, **503** may be more appropriate so frontends do not pointlessly force users to log in again.

### 13.3. Controlled retries and request safety

- Set **explicit timeouts** for the token endpoint and introspection.
- Use **bounded retries, exponential backoff, and jitter** when transient errors are retryable.
- With refresh-token rotation, assess whether **the request may already have been processed by the AS** before retrying with the same refresh token.
- Do not automatically retry operations with side effects without an idempotency key or duplicate-execution prevention.
- Stop looping on `invalid_grant`, failed caller auth, or policy rejections unrecoverable by retry.
- Monitor error rates to separate AS outages from revoked credentials/grants.

## 14. Decision flow when a token is near expiration

```mermaid
flowchart TD
    A["Client sắp gọi API"] --> B{"Có access token hiện tại?"}
    B -->|Không| R["Xin token bằng grant/flow được phép"]
    B -->|Có| C{"Còn đủ lifetime sau safety window?"}
    C -->|Có| D["Gửi API request với token hiện tại"]
    C -->|Không| E{"Đang có refresh/acquire in-flight?"}
    E -->|Có| F["Đợi kết quả chung"]
    E -->|Không| G["Thực hiện refresh/acquire có điều phối"]
    G --> H{"Nhận token mới hợp lệ?"}
    F --> H
    R --> H
    H -->|Có| I["Cập nhật token store nguyên tử"]
    I --> D
    H -->|Không| J["Không gửi credential hết hạn; xử lý auth/dependency"]
    D --> K{"RS chấp nhận?"}
    K -->|200/đúng policy| L["Tiếp tục xử lý kết quả"]
    K -->|401| M["Phân loại và retry tối đa có điều kiện"]
    K -->|403| N["Thiếu quyền; không refresh vô hạn"]
    K -->|503| O["Lỗi dependency; retry backoff có giới hạn"]
```

The diagram focuses on the **client flow**. The RS must still verify tokens itself; a client-side `hasSufficientRemainingLifetime` check does not replace introspection or JWT verification.

## 15. Token manager pseudocode for a BFF

Design illustration; not yet production code.

```text
function getUsableToken(session, targetAudience, neededScope):
    key = (session.id, targetAudience, neededScope)

    entry = tokenStore.read(key)

    if entry exists
       and not entry.isRevokedLocally
       and entry.remainingLifetime() > configuredSafetyWindow:
        return entry.accessToken

    lease = distributedRefreshCoordinator.acquireSingleFlight(key)
    if lease not acquired:
        return await distributedRefreshCoordinator.waitForFreshToken(key)

    try:
        latest = tokenStore.read(key)
        if latest exists and latest.remainingLifetime() > configuredSafetyWindow:
            return latest.accessToken

        if latest.refreshToken available:
            newTokens = safelyRefreshUsingCurrentVersion(latest)
        else if clientCredentialsGrantAllowed(session):
            newTokens = requestNewTokenWithClientAuthentication(
                audience = targetAudience,
                scope = neededScope
            )
        else:
            return REAUTHORIZATION_REQUIRED

        if newTokens not valid for requested audience/scope:
            return CANNOT_USE_TOKEN

        tokenStore.atomicReplaceIfVersionMatches(
            key,
            expectedVersion = latest.version,
            accessToken = newTokens.accessToken,
            refreshToken = newTokens.refreshTokenIfRotated,
            expiry = deriveConservativeExpiry(newTokens)
        )

        return tokenStore.read(key).accessToken
    finally:
        distributedRefreshCoordinator.releaseOwnedLease(key)
```

Constraints to handle during implementation:

- **Distinguish refresh-token flow from client credentials**; not every grant has an RT.
- **Do not log tokens and refresh tokens**, even in exceptions from the token endpoint.
- **Validate the token response** for `token_type`, granted scope, and audience via a trusted mechanism/contract; do not trust inferences from opaque strings.
- **Distributed leases must have fencing/versioning** so stale workers do not overwrite newer tokens after a lease expires.
- **Failing to save a new RT can lose refresh capability**, not just be a harmless cache miss.
- **Do not send backend requests without a usable credential**, unless the endpoint is truly public.
- **AS timeouts** differ from `invalid_grant`; do not handle everything with a login loop.

### 15.1. Version race between two replicas

Suppose replica A reads token version 7; replica B has already refreshed and stored version 8. A must not write stale results (or reuse RT version 7) overwriting version 8. Locks/CAS and a policy for resolving uncertain state are needed.

If the system has **refresh token reuse detection**, these races can cause a larger security impact than a single 401 request. Test multi-replica setups, high AS latency, and restarts during refresh.

## 16. Designing lifetimes by sensitivity and system load

Choosing the right lifetime is a trade-off between security and operations:

| Design | Advantage | Trade-off |
| --- | --- | --- |
| **Short-lived access tokens** | Reduces abuse window for leaked tokens | More frequent refresh/acquire, higher AS load |
| **Long-lived access tokens** | Fewer token endpoint calls | Leaked credentials remain useful longer if unrevoked |
| **Early refresh** | Reduces requests using nearly expired tokens | Increases token issuance if threshold is too large |
| **Refresh right at expiry** | Fewer extra tokens fetched early | Prone to 401s, timeouts, and races |
| **Direct per-request introspection** | Fresher state, earlier revoke detection | Higher latency and AS dependency |
| **TTL-bounded introspection cache** | Reduces AS load | Can delay revoke detection |
| **Per-audience isolated tokens** | Isolates permissions and lifecycles by API | Client/BFF manages multiple credentials |

**There is no single standard TTL for every OAuth system.** The AS should consider data sensitivity, token type, client type, sender constraints, token leakage risk, introspection capacity, and revocation SLO requirements. Numbers in this lesson are illustrative only.

### 16.1. Why not use a refresh token to create a "forever" access token?

Refresh tokens help obtain new access tokens within a valid grant/policy; they **do not mean authorization exists forever**. Refresh tokens can expire, be revoked, undergo rotation/reuse detection, or be bounded by inactivity. The AS must evaluate policy when handling new requests.

### 16.2. Long-running workers need to separate tokens from job identity

A worker processing a multi-hour report should not store an expiring access token and assume it remains usable at every stage. The worker needs a validly issued credential **whenever calling protected APIs** and must determine whether user consent/authorization still applies. For sensitive jobs, consider separate permissions, token exchange, or controlled task delegation mechanisms.

## 17. Common implementation mistakes

**Mistake 1 — Self-decoding opaque tokens to find `exp`.** Opaque tokens have no claims a client/RS may trust on its own. Use `expires_in` on the client; introspection or a trusted source on the RS.

**Mistake 2 — Treating `expires_in` as a Unix timestamp.** `expires_in=300` is 300 seconds, not an absolute timestamp.

**Mistake 3 — Refreshing at the exact moment the token expires.** Network time, clock skew, and queues can cause final requests to be rejected by the RS. A reasonable safety window is needed.

**Mistake 4 — Relying on browser timers as the sole trigger for refresh.** Background tabs/sleep can delay timers; re-check on resume or before API calls.

**Mistake 5 — Multiple requests simultaneously using one rotating refresh token.** Races can trigger reuse detection. Use single-flight and synchronize across replicas/tabs as needed.

**Mistake 6 — Client refreshing infinitely when the API returns 403.** Insufficient scope/object permissions are not fixed by refreshing with the same grant.

**Mistake 7 — Retrying sensitive POSTs after 401 without checking idempotence.** Can execute operations multiple times. Classify responses and use idempotency/transaction policies.

**Mistake 8 — Caching `active: true` longer than `exp`.** The RS may accept expired tokens even after the AS expires them. Bound TTL by `exp` and policy.

**Mistake 9 — Extending token TTL during an AS outage.** Missing verification results cannot justify allowing expired tokens; fail closed.

**Mistake 10 — Confusing expired tokens with revoked tokens.** Expired is time-based termination; revoked is invalidation by AS policy before/outside expiration. Handling, audits, and messages differ.

**Mistake 11 — Extending access tokens by altering metadata at the RS.** The RS has no authority to extend grants/lifetimes decided by the AS. A new token must be issued by the AS via a valid process.

**Mistake 12 — Checking only active while skipping aud/scope/record permissions.** An unexpired token may still not be intended for the API or the subject may lack data access permissions.

**Mistake 13 — Ignoring mTLS/DPoP bindings just because a token was refreshed.** New tokens must still be presented with valid sender proofs if required by profile.

**Mistake 14 — Global token cache across users/tenants/audiences.** Can send another user's or API's token. Cache keys and access checks must bind to trusted context.

**Mistake 15 — Logging access/refresh tokens when refresh fails.** Bearer tokens are credentials. Use error codes, request IDs, safe token fingerprints, and redaction.

## 18. "Expiring token" test matrix

| Test case | Expected result |
| --- | --- |
| Token has 120 seconds left, refresh window 30 seconds | Client can use current token if policy permits |
| Token has 20 seconds left, refresh window 30 seconds | Client requests new token before new requests |
| Token just reaches `exp` | RS rejects at expiration mark |
| Token expired while client still has BFF session | BFF requests valid new token or handles error; does not use old token |
| Token expired while refresh token still valid | Client can request new access token via AS |
| Token unexpired but revoked | RS rejects once current state is observed |
| Token active, unexpired, but wrong `aud` | RS rejects |
| Token active, right aud, but missing scope | 403 per policy |
| Token active/scope valid, but no permission on order | RS rejects due to object authorization |
| Token response `expires_in=300` | Client interprets as 300 seconds, not a timestamp |
| Introspection has `exp` in Unix seconds | RS/cache uses correct units |
| Introspection lacks `exp` | Cache still has a finite TTL or is not cached |
| Introspection returns `active: false` | RS rejects |
| Introspection HTTP 200 but missing `active` | RS does not grant access |
| AS timeout, no valid cache | RS fails closed |
| AS timeout, unexpired cache in right context | Used only per policy; does not exceed TTL/`exp` |
| Token has 5 seconds left, cache configured 60 seconds | Cache TTL capped at remaining lifetime, does not keep 60 seconds |
| AS revokes token while active cache is 30 seconds | Measure revoke → deny latency |
| Client clock moved back 2 minutes | Client uses safe estimate; does not self-extend token |
| Client process restarts between two calls | Does not reuse monotonic deadline from another process |
| Browser background tab passes refresh time | On resume/API call, re-checks and requests new token if needed |
| Two requests refresh RT1 concurrently | Only one refresh or race handled per AS policy |
| Two BFF replicas refresh the same session concurrently | Distributed coordination/atomic versioning avoids reuse |
| RT1 consumed and RT2 issued | Client saves RT2 safely and does not resend RT1 |
| AS received RT1 but response lost on network | Client does not retry RT1 infinitely; safe recovery |
| Client credentials access token expiring | Service requests new token with proper client auth, does not require RT |
| Token request returns `invalid_grant` | Stop refresh loop, handle reauthorization |
| Token request transient 5xx error, old token still valid | Bounded retry; does not self-extend lifetime |
| API returns 403 insufficient scope | Do not refresh infinitely |
| API returns 401, POST request has side effects | Do not auto-replay without idempotency guarantee |
| Sender-constrained token missing proof after refresh | RS rejects |
| User A's token placed under user B's cache key | System does not cross-use credentials |
| High AS latency right near token expiry | Client has appropriate safety window/backoff |
| Clients refresh en masse at the same timestamp | Jitter/rate limiting reduces thundering herd |
| Async job runs past access token expiration | Uses new valid credentials for subsequent API calls |

Tests should run with **fake clocks**, **clock skew**, **network delays**, **AS outages**, multiple tabs/replicas, distributed caches, and high concurrency. Testing the full **Client → AS → RS** path directly proves expired tokens are actually rejected in the system.

### 18.1. Useful observability metrics

- **Time-to-expiry at API call start** distribution.
- **Number of refreshes/acquires per session or client**.
- **Refresh success, `invalid_grant`, timeout, and retry rates**.
- **Token endpoint p95/p99 latency**, offset relative to refresh window.
- **Count of 401s from expired tokens**, separated from 403 insufficient permissions.
- **Introspection cache TTL, hit/miss, and stale-response rejections**.
- **Revoke-to-deny latency** across multiple RSs and replicas.
- **Concurrent refresh rate with same RT/token version**, count of reuse incidents.
- **API retry counts**, especially non-idempotent operations.

Do not record raw tokens/RTs in metrics; use buckets, safe log identifiers, and access-controlled audits.

## 19. Secure implementation checklist

1. **Define lifetimes at AS:** TTL by client type/grant/sensitivity, do not assume a single universal TTL.
2. **Separate `expires_in` from `exp`:** one is duration, the other is Unix seconds.
3. **Define expiring threshold on client:** based on network latency, skew, and risk; do not refresh right at expiry.
4. **Use safe deadlines:** measure duration with monotonic clocks in-process, sync wall clocks when `exp` is needed.
5. **Do not rely on browser timers:** re-check before requests and on resume.
6. **Distinguish grants:** client credentials request new tokens; public clients/BFFs use RTs or reauthorization per AS.
7. **Coordinate concurrent refreshes:** single-flight; multi-tab/multi-replica needs a distributed strategy.
8. **Persist refresh token rotation atomically:** manage versions, handle lost responses and reuse detection.
9. **Safe retries:** bound retries for AS and API; do not replay side-effect operations when uncertain.
10. **Do not self-extend token lifetime:** AS/RS decide per contract; caches must not turn expired tokens active.
11. **Introspect opaque tokens reliably:** check boolean `active`, audience, scope, exp/binding, and object permissions.
12. **Cache introspection with proper TTL:** never exceed `exp`, limit stale-revocation windows, and include context keys.
13. **Fail closed:** AS, cache, or policy dependency errors must never default to ALLOW.
14. **Separate logout, revoke, and expire:** account for access/refresh tokens, sessions, and RS lag.
15. **Protect tokens:** never put tokens in URLs/logs; use TLS, secrets managers, and appropriate browser threat models.
16. **Test time boundaries:** before, at, after `exp`, refresh races, clock skew, and long-running jobs.
17. **Operational observability:** detect refresh storms, rising 401/403/503s, revoke latency, and token-store CAS errors.

**Conclusion:** An **expiring token** is an access token **approaching its expiration mark**, not a token already revoked by the AS or invalid in every circumstance. Clients should **conservatively estimate expiration and request new tokens before expiry**, handling concurrency and refresh-token rotation properly. With **opaque access tokens**, the Resource Server still relies on **introspection** and policies to verify `active`, lifetime, scope, audience, and resource permissions. **Caching, retries, and fault tolerance must never extend token validity past expiration or cause the system to fail open.**

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `expires_in`, token endpoint, access/refresh tokens, and scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `exp`, `aud`, and opaque token metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** early token revocation.
- **RFC 7519 — JSON Web Token (JWT):** `exp`, `iat`, `nbf`, and NumericDate.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting the authorization code flow.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience matching the target API.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token lifetime and validation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, replay mitigation, and OAuth 2.0 security guidance.
