# Invalidated Tokens

## Lesson Objectives

After this lesson, you will be able to:

- Explain what an **invalidated token** means and distinguish the states **expired**, **revoked**, **not yet valid**, **unrecognized**, and **unsuitable for the usage context**.
- Describe how the **Authorization Server (AS)** manages the state of an **opaque access token**, while the **Resource Server (RS)** verifies via **introspection** per RFC 7662.
- Distinguish an **inactive** token from a token that is **active but lacks scope**, **has the wrong audience**, or lacks permissions for the data object.
- Explain why revoking a token at the AS might not make every RS reject the token immediately, especially with **caching**, multiple regions, and network failures.
- Design RS responses and how Clients handle **401**, **403**, and **503** scenarios, renewing or re-requesting tokens safely.
- Distinguish the effects of invalidating an **access token**, **refresh token**, **login session**, and **locally verified JWT**.

## 1. What is an "invalidated token"?

In OAuth 2.0, an **access token** is an authorization credential that a **Client** presents to a Resource Server to access protected resources. A token is considered **no longer accepted** when the conditions for using the token are no longer satisfied.

With **opaque access tokens**, the Client and RS must not infer expiration, subject, or status from the token string themselves. The Authorization Server is the source managing tokens; the RS typically verifies status through **OAuth 2.0 Token Introspection**. A valid result may be:

~~~json
{"active": false}
~~~

The `active: false` field states that the AS does not consider the token active **in that introspection context**. This result **does not indicate the exact reason why** the token is inactive; the AS may intentionally withhold detailed information.

The phrase **"invalidated token"** in technical communication may be used in two senses that must be separated:

1. **Inactive token:** the status returned by the AS, e.g., expired, revoked, or unrecognized.
2. **Token not accepted by the RS for the current request:** besides an inactive token, this can also happen because the token is meant for **another API**, **lacks scope**, or the subject lacks permission for the specific resource.

In the second sense, **the token may still be active**: only the specific request is rejected. Separating these is important when investigating incidents and deciding whether the Client needs a new token, additional permissions, or to report unauthorized access.

## 2. Reasons why a token is no longer accepted

| Cause or scenario | Example | Accurate interpretation |
|---|---|---|
| **Expired** | Access token has a 10-minute lifetime; request arrives after that point. | Token is no longer valid because allowed usage time ran out. |
| **Revoked** | User reports a lost device; AS cancels the token before expiration. | Token was deliberately terminated by admin/AS; RS needs to learn the new state. |
| **Not yet valid** | Token has `nbf` in the future, or AS has not activated usage rights yet. | Token cannot be used at the current time. |
| **Non-existent / unrecognized** | Random token string, or token modified by one character. | AS does not recognize the token; do not treat it as eligible for permission checks. |
| **Not disclosed to the querying RS** | RS is not allowed to introspect tokens of another resource. | AS may return `active: false` to avoid leaking token information. |
| **Wrong audience** | Token meant for `billing-api` is sent to `orders-api`. | RS must reject the request; token is not necessarily revoked or inactive at the AS. |
| **Insufficient scope** | API requires `orders:write`, but token only has `orders:read`. | Token may be active but lacks permission for the operation. |
| **No business permission** | `user-42` wants to edit an order belonging to `user-99`. | Token may be active with valid scope/audience, yet the subject is not allowed to edit the order. |
| **Unverifiable due to outage** | Introspection endpoint times out or RS fails auth with the AS. | **Indeterminate state**; RS must handle the failure safely, not infer inactive or active. |

Do not lump all these cases into one cause of "the token was revoked." They have different remedies: requesting a new token can resolve an expired token, but **does not** grant access to someone else's data.

### Typical lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đến thời điểm được phép sử dụng
    Issued --> Inactive: Bị thu hồi trước khi có hiệu lực
    Active --> Expired: Đến thời hạn hết hiệu lực
    Active --> Revoked: AS thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]
~~~

The diagram illustrates **common lifecycle milestones**, not a mandatory RFC state diagram. Some systems issue tokens that are active immediately. A token losing access to an API due to **wrong audience/insufficient scope** does not necessarily transition from `Active` to `Inactive`; the RS simply rejects that request.

## 3. Who detects an invalidated token?

Parties in OAuth 2.0 have different perspectives:

| Component | Typically known info | Duty when token loses validity |
|---|---|---|
| **Authorization Server** | Token/session records, grants, revocation state, lifetimes, and policies. | Stop recognizing the token per rules; reflect state to introspection. |
| **Resource Server** | Token presented to the API, introspection results, or other trusted verification evidence. | Reject inactive tokens; continue checking scope, audience, and data permissions. |
| **Client** | Held token, reported lifetime, and responses from AS/RS. | Stop using rejected tokens; refresh or re-request per permitted flows. |
| **Resource Owner** | Can log out, request session revocation, or change consent. | Trigger permission management actions when supported by the system. |

In particular, **the Client cannot assert an opaque token is still active merely because the string still exists in local storage**. Likewise, **the RS must not trust a `{"active":true}` JSON sent by the Client itself**: status results must come from the AS or from a trusted mechanism designed by the system.

## 4. Detecting invalid tokens via introspection

Per **[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)**, the RS can send the token to the introspection endpoint provided by the AS. This endpoint must be protected so the caller is authenticated/authorized per AS policy.

Illustrative request example (both token and credentials are dummy values):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-rs>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_7eL9q2R5pT4c8N1d&token_type_hint=access_token
~~~

- **`token`** is a required parameter; real values must be properly **form URL-encoded**.
- **`token_type_hint`** is an optional parameter, not a verification result.
- Introspection credentials are kept confidential by the RS/backend and sent over **HTTPS/TLS**. Never issue RS credentials to public SPAs or mobile apps.
- The AS should control what metadata is disclosed depending on the caller, avoiding turning introspection into an identity/token probing tool.

### Before the token is invalidated

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

**Only `active` is a required field** of the introspection structure; fields `sub`, `scope`, `aud`, `exp`, and `client_id` may or may not be present depending on token type and the AS/RS contract. The `exp` time value uses **Unix timestamp in seconds**. `active: true` does not mean the Client may perform every action.

### After the token is invalidated

If the AS revoked the token, the token expired, does not exist, or cannot be inspected by the caller, the response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 here only states that the introspection request was processed**, not that the token is still usable. The RS must verify `active === true`; if `active: false`, it must reject the token.

RFC 7662 allows the AS to avoid disclosing details of inactive tokens. Therefore:

- Do not expect the response to explicitly say `revoked`, `expired`, or `unknown token`.
- Do not display speculated internal causes to the Client.
- If diagnosis is needed, use AS event logs and observability data **that do not contain raw tokens**, distinguishing "AS revoked" from "RS rejected".

### When introspection fails

Cases where **the AS returns 401/403 due to bad RS credentials**, **the AS returns 5xx**, **the network times out**, or **the body lacks a proper Boolean `active`** all mean **the RS does not have a trusted verification result yet**. Never treat these errors as a valid `active: false` response, and certainly never flip them into `active: true`.

## 5. Revoking tokens at the Authorization Server

**Token revocation** is the operation asking the AS to invalidate a token before expiration. **[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)** describes an endpoint for Clients to request token revocation when appropriate.

Example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded

token=opq_7eL9q2R5pT4c8N1d&token_type_hint=access_token
~~~

**Note:** The example assumes the Client is permitted by the AS to use an appropriate authentication method; not every public client has a client secret. `token_type_hint` is a hint for the AS, not an arbitrary command allowing revocation of any token.

The AS can mark the token record inactive, invalidate the related session, or process related tokens per policy. One easily misunderstood point: **RFC 7009 uses an HTTP 200 success response even when the submitted token is invalid**. Thus the Client cannot use HTTP 200 to prove that the just-revoked token actually existed, or that all RSs stopped accepting it immediately.

### Questions to clarify when designing revocation

1. Revoke **one access token**, **one refresh token**, **the entire session**, or **all sessions of the user**?
2. If a refresh token is revoked, are previously issued access tokens also revoked?
3. Where is revocation state updated and how long does it take for other AS replicas or regions to see it?
4. After how long does the RS re-check state, and what is the maximum cache lifetime in seconds?
5. How are requests that were already authorized by the RS before revocation handled per policy?

These questions are **architectural decisions**. Everything cannot be inferred merely from the token having an opaque format.

### How do expiration and revocation differ?

A 10-minute token expires automatically per issuance policy even without a revocation command. Revocation enables invalidating a token **earlier**, e.g., upon device loss, credential leak, withdrawal of access, or terminating a suspicious session.

Revoking a **refresh token** prevents using that token to request new access tokens. However, **do not assume** this operation automatically makes all old access tokens invalid immediately. The AS may have a linking/cascading revocation mechanism, but the system must verify the AS's specific behavior and how the RS observes it.

## 6. Resource Server handling requests with invalidated tokens

A secure RS needs to make layered decisions:

~~~mermaid
flowchart TD
    A["Request có Bearer token"] --> B{"Token hiện diện?"}
    B -->|"Không"| C["401 Unauthorized"]
    B -->|"Có"| D["Đọc introspection cache còn hạn<br/>hoặc hỏi AS tin cậy"]
    D --> E{"Có kết quả xác minh tin cậy?"}
    E -->|"Không, lỗi phụ thuộc"| F["503 hoặc lỗi phù hợp; không cấp quyền"]
    E -->|"Có"| G{"active là Boolean true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng thời hạn và audience?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Đủ scope cần thiết?"}
    J -->|"Không"| K["403 insufficient_scope"]
    J -->|"Có"| L{"Có quyền với dữ liệu cụ thể?"}
    L -->|"Không"| M["403 hoặc 404 theo chính sách"]
    L -->|"Có"| N["Thực thi request"]
~~~

An `active: true` result only advances the request to the next verification step. The RS must still verify:

- **Audience:** token was issued for the right API; e.g., `orders-api`, not `payments-api`.
- **Scope:** token has `orders:read` to read orders, yet might not have `orders:write` to modify them.
- **Lifetime:** if the AS provides `exp` or `nbf`, enforce time policies; never let caches carry a token past expiration.
- **Identity/subject:** map trusted metadata from the AS.
- **Data authorization:** `user-42` is not automatically permitted to view `user-99`'s orders.

If the AS does not return a needed metadata field, the RS must use pre-configured trusted bindings or reject the request. **Never treat absent audience/scope in a response as "unrestricted".**

### Illustrative pseudocode

~~~text
authorizeOrderRead(request):
    token = readBearerHeader(request)
    if token is missing:
        return 401 Unauthorized

    try:
        data = getApprovedLiveCacheEntry(token, currentRSContext)
        if data is missing:
            data = introspectWithTrustedAS(token)
            validateIntrospectionSchema(data)
            cacheAccordingToRevocationPolicy(token, currentRSContext, data)
    catch network_error or invalid_response or as_unavailable:
        return 503 Service Unavailable

    if data.active is not exactly true:
        return 401 InvalidToken

    if data.exp exists and now >= data.exp:
        return 401 InvalidToken

    if not trustedAudienceMatches(data, "orders-api"):
        return 401 InvalidToken

    if "orders:read" not in parseScope(data.scope):
        return 403 InsufficientScope

    if not canReadOrder(data.sub, request.orderId):
        return 403 Forbidden

    return processRequest()
~~~

This is **pseudocode** to illustrate the decision steps. In a real system, implement standard Bearer errors, clock skew handling, concurrency safety, multi-AS/tenant context, and business permission checks.

### HTTP response codes to distinguish

Per **[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)**:

| Scenario | Typically appropriate response | Meaning for Client |
|---|---|---|
| Missing Bearer token on a resource requiring auth | **401 Unauthorized** with appropriate `WWW-Authenticate: Bearer` | Valid access token required. |
| Token no longer accepted | **401**, usually with `error="invalid_token"` when appropriate | Stop using that token; may proceed to request another token. |
| Token active, but missing scope | **403**, optionally with `error="insufficient_scope"` | Appropriate permission needed; retrying with the same token won't solve it. |
| Authenticated, but lacks permission on the object | **403** or **404** per resource-hiding policy | Must not auto-retry to bypass authorization. |
| RS cannot reach AS / introspection failure | May be **503 Service Unavailable** | Dependent service failure; do not assert the token was revoked. |

Example response for a token no longer valid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Do not include access token strings or sensitive internal details in `error_description`, logs, or returned messages.

## 7. What should the Client do when a token is rejected?

From the Client's perspective, a 401 error does not prove the token was specifically "revoked"; it could be expired, malformed, or another invalid state. The Client must handle it according to error semantics and the OAuth workflows the app is permitted to use.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 (token cũ)
    RS-->>C: 401 invalid_token
    alt Có refresh token hợp lệ và chính sách cho phép
        C->>AS: Xin access token mới theo grant refresh_token
        AS-->>C: Token mới hoặc lỗi từ chối refresh
        opt Xin token mới thành công
            C->>RS: Thử lại request an toàn bằng token mới
            RS-->>C: 200 hoặc lỗi phân quyền thích hợp
        end
    else Không thể refresh
        C->>C: Xóa trạng thái token đã mất hiệu lực
        C->>C: Yêu cầu đăng nhập/ủy quyền lại khi cần
    end
~~~

Handling rules:

1. **Stop reusing the rejected token** after confirming the request was sent to the right API and using the Bearer mechanism.
2. **Only refresh if permitted** and holding a valid refresh token; not every Client or OAuth grant has a refresh token.
3. Upon receiving a new token, store and protect it per application design; if the AS uses **refresh token rotation**, replace the old refresh token with the new value.
4. **Limit retries** to avoid 401 → refresh → 401 loops or multiple concurrent requests triggering uncontrolled repeated refreshes.
5. If refresh fails or the session was disabled, prompt the user to re-authorize appropriately or report loss of access.
6. For **403 insufficient_scope**, do not assume refreshing will create higher permissions; use an authorized flow to request additional permissions.
7. For **503/timeouts**, distinguish dependency failures from credential errors; retry with backoff and avoid replaying write operations with side effects unless idempotency is guaranteed.

**Client-side logout** should delete local state/tokens and perform revocation/logout at the AS per design. Clearing cookies or local storage **cannot delete leaked copies of tokens**; they must be invalidated at the AS and enforced by RSs.

## 8. Why can a revoked token still work for a while?

An advantage of opaque tokens with introspection is that the AS can change state centrally and reply `active: false` when RSs re-query. However, **revoking at the AS** and **the RS learning of the revocation** are two different points in time.

### Example with caching

Suppose an access token expires at **10:10:00**:

| Timestamp | Progression | What RS may see |
|---|---|---|
| 10:02:00 | RS introspects; AS returns `active: true`. RS caches for 30 seconds. | Token active per valid cached result. |
| 10:02:03 | AS revokes token due to lost device. | AS knows token is no longer active. |
| 10:02:05 | Client/token holder calls RS again. | RS **may** still use cached `active: true`. |
| 10:02:30 | Cache at RS expires; RS re-introspects. | Receives `active: false` if AS has synchronized state. |
| After 10:02:30 | Next request to that RS. | RS rejects token. |

In the case above, the token could still be accepted for **nearly 27 seconds** after revocation, even though the AS changed state on time. Multiple RS instances may have different cache timestamps, so evaluate the slowest case.

### Cache bounding rules

When the AS returns a trusted expiration time `exp`:

~~~text
remaining = max(0, exp - now)
cacheTTL = min(maxCacheTTLByPolicy, remaining)
~~~

- `exp` and `now` must share the same unit (usually Unix timestamp seconds).
- **Never cache `active: true` past the token's expiration time**.
- If `exp` is absent, use a finite TTL per the trust contract with the AS; never assume a token lives forever.
- Choose TTL based on the **revocation detection window acceptable to the business**, not solely for load reduction.
- Only cache results matching the exact AS, Resource Server, tenant, and introspection permission context; returned results can differ across callers.
- Never allow raw token values to appear in logs, metrics, or publicly observable cache keys.

For example, if the business requires "blocking stolen tokens across all APIs within at most 10 seconds," caching `active: true` for 60 seconds **is unsuitable**. Yet setting a 5-second cache still **does not guarantee** meeting the goal if the AS has an 8-second multi-region sync lag, or the RS serves expired cache on network errors.

### When the AS is unavailable

Introspection makes the RS depend on the AS or network connectivity. When unable to verify a token:

- **Do not guess `active: true`** because the token looks familiar or was accepted earlier.
- Apply **fail closed** when no unexpired/trusted result exists; may return a dependency error like 503.
- Use finite timeouts, bounded retries, backoff, connection pooling, circuit breakers, and monitoring.
- If the business chooses to use expired cache during AS failures, explicitly evaluate the **risk of accepting revoked tokens**, bound duration and scope of application; never treat this as a safe default.
- When multiple regions and gateways have separate caches, measure **revocation visibility lag across the entire request path**.

## 9. How opaque tokens and JWTs differ when invalidated

| Criterion | Opaque token + introspection | Signed JWT + local verification |
|---|---|---|
| How does RS know the token was revoked? | `active: false` result from AS upon re-querying. | Cannot tell from signature and signed claims alone; needs extra state mechanisms. |
| Natural expiration | AS/RS rely on lifetime policies; RS does not use cache past `exp` if present. | RS verifies `exp` claim and time policies. |
| Fast revocation | Can reflect early if AS updates and RS queries in time. | Needs denylist, session state/version, introspection, revocation events, or short-lived access tokens. |
| Online service dependency | Usually present if RS introspects per request; caching reduces frequency. | Can verify offline with still-valid trusted keys/config. |
| Caching risk | Caching `active: true` can prolong the post-revocation usage window. | Caching denylists, sessions, or JWKS can also introduce update lag. |

**JWTs are not "unrevocable."** The RS can check a denylist by `jti`, active sessions, permission versions, or use introspection for JWTs if supported by the AS. In return, whenever fresh state is needed, the system must solve latency, fault tolerance, and synchronization similarly to opaque tokens.

Conversely, **opaque tokens do not guarantee instant revocation** if the RS cached stale results. Therefore, only evaluate invalidation capability based on **the time from when the AS makes the decision until all RSs reject**, rather than based solely on token format.

## 10. Real incident: invalidating tokens when a user loses a device

Suppose user **user-42** loses their phone. The app on the phone holds an opaque access token `orders:read` for `orders-api` and a refresh token.

**Requirement:** After the user reports the lost device, the system must block obtaining new access tokens while stopping acceptance of old access tokens within a published time window.

Reference handling steps:

1. **Identify session:** The system identifies the device's session via account/AS mechanisms, avoiding revoking other sessions if the user only wants to block one device.
2. **Prevent new issuance:** AS revokes the refresh token tied to the session. If refresh token rotation applies, handle the chain/related tokens per AS policy.
3. **Invalidate issued access tokens:** AS marks the token or entire session inactive per policy; define how introspection reflects the change.
4. **Synchronize state:** Verify AS replicas, gateways, and RSs; clarify cache TTLs, revocation events, and cross-region request paths.
5. **RS rejects properly:** API receives old token via Bearer, re-introspects upon cache expiry, gets `active: false`, and returns 401; never lets through if AS fails without an unexpired result.
6. **Monitor:** Measure from when the revocation request was accepted until all RSs stop accepting the token. Test across different nodes and cache timestamps.
7. **Long-term protection:** Shorten token lifetimes, restrict audience/scope, never log tokens, consider sender-constrained tokens such as DPoP/mTLS if suited to the architecture.

### Scenarios to test

| Test | Expected behavior |
|---|---|
| Unrevoked token, valid audience/scope and data permissions | RS allows. |
| Token just revoked by AS, RS has no cache | RS introspects and rejects. |
| Token just revoked, yet RS has `active: true` cached | Behavior stays within published TTL window; must reject once cache expires. |
| Token expires before cache TTL ends | RS rejects, does not use cache to extend token. |
| AS returns `active: false` with HTTP 200 | RS returns invalid-token error, does not treat HTTP 200 as access permission. |
| AS returns 401 due to wrong RS credentials | RS reports verification/dependency error; alerts on config; never allows through. |
| AS times out and cache expired | RS refuses to process protected request per failure policy. |
| Token active, yet wrong audience | RS rejects request; does not assign cause as "revoked". |
| Token active, lacking scope or permission on order | RS returns appropriate authorization error, does not alter permissions itself. |
| Refresh token revoked, yet issued access token still active | Confirm whether this is current AS policy or a design flaw against product requirements. |
| Two RS instances have different cache timestamps | System-wide revocation lag must be measured at the slowest instance. |

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "`active: false` always means the token was revoked." | Could be due to expiration, non-existence, not allowed to introspect, or another cause. |
| "`active: true` means the request is definitely allowed." | RS also checks audience, scope, lifetime, and business permissions. |
| "HTTP 200 from introspection means the token is valid." | Must read Boolean `active`; `active: false` usually accompanies HTTP 200. |
| "HTTP 200 from revocation means every RS already blocked the token." | Still depends on state updates, distributed systems, and caching. |
| "Deleting the token from the Client invalidates it at the AS." | Local deletion does not automatically invalidate stolen copies. |
| "Revoking a refresh token kills old access tokens immediately." | Only true if AS and RS have corresponding mechanisms; do not assume. |
| "JWTs cannot be revoked early." | Can add revocation state checks or use short lifetimes. |
| "If the AS fails, let old tokens through to avoid downtime." | Without trusted verification, default to fail closed; cache exceptions must be risk-assessed individually. |
| "Wrong scope means the token was revoked." | Token may be active while the request lacks permission; authorization errors differ from validity errors. |

## 12. Self-check questions

1. Distinguish an **expired** token, a **revoked** token, and a token **lacking scope** with one example for each case.
2. The AS returns `HTTP 200` with body `{"active":false}`. May the Resource Server continue processing the API call? Why or why not?
3. The AS returns `active: true`, audience `orders-api`, scope `orders:read`. The user calls `DELETE /orders/123`. What must the RS check?
4. An RS caches `active: true` at 10:00:00 for 45 seconds. The AS revokes the token at 10:00:10. Under ideal conditions, up to how much longer might this RS accept the old token?
5. Why should a Client receiving HTTP 401 not run an unbounded token refresh loop?
6. A system only revokes the refresh token when a user loses a device. If the old access token lives for 20 minutes, what risk remains?
7. When the introspection endpoint times out, why should **unverifiable** be distinguished from **token expired/invalidated**?
8. A locally signature-verified JWT at the RS still has 8 minutes left. The AS just marked the session revoked. What extra mechanism does the RS need to reject the JWT before `exp`?
9. To commit "revoked tokens are blocked across all APIs within 5 seconds," what sources of lag must be measured and bounded?

**Takeaway:** "Invalidated token" must be understood in terms of both **validity state managed by the AS** and **access decisions made by the RS**. With opaque access tokens, introspection tells the RS whether the token is still active; **`active: false` must lead to rejection**. To invalidate tokens reliably across the system, simultaneously control **revocation at the AS, caching at the RS, token lifetimes, state synchronization, scope/audience, business permissions, and behavior when introspection fails**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
