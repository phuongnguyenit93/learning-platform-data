# Revocation on Logout

The user clicks **Logout** on an application using OAuth 2.0 and **opaque access tokens**. The UI redirects to the login page, the session cookie disappears, yet can a previously copied access token still call the API? If the token has not expired and the **Authorization Server (AS)** has not invalidated it, the answer may be **yes**. This is the core difference between **ending a session at the application** and **revoking tokens at the authorization system**.

The lesson **"Revocation on Logout"** in the **Revocation** chapter explains how to build secure logout in a system with a Client, Authorization Server, and Resource Server. The focus is on **OAuth 2.0 Token Revocation (RFC 7009)**, **Token Introspection (RFC 7662)**, access/refresh tokens, session cookies, BFF and SPA architectures, multi-audience APIs, introspection caches, network errors, race conditions, revocation timing, and end-to-end testing.

> **Principle:** "The user logged out" does not automatically prove "all access tokens were revoked." The system must define **logout scope**, **which credentials need invalidation**, **which party makes the decision**, and **how long until all Resource Servers stop accepting the token**.

## 1. Logout and revocation are two distinct actions

In a typical web system, there are at least three kinds of state:

1. **Application session:** the browser may use a cookie/session ID to call a Backend for Frontend (BFF) or web backend.
2. **Login session at Identity Provider/Authorization Server:** may support Single Sign-On (SSO), allowing re-authorization without re-entering a password.
3. **OAuth token/grant state:** the AS manages access tokens, refresh tokens, `scope`, `aud` audience, `exp` expiration, revoked status, and permission to issue subsequent tokens.

These states **do not necessarily expire at the same time**.

| Event | Direct effect | What does it NOT automatically guarantee? |
| --- | --- | --- |
| Clearing token from SPA memory | SPA no longer holds the token string in that runtime | A copy of the token elsewhere is revoked |
| Deleting session cookie in browser | Browser stops sending that cookie | The session record on the server is invalidated |
| Invalidating server-side BFF session | Old cookie/session is no longer accepted by BFF | Old access token is inactive at the AS |
| Calling RFC 7009 to revoke refresh token | AS processes RT revocation request | All related access tokens are immediately revoked at every RS |
| Calling RFC 7009 to revoke access token | AS processes access token revocation request | `active: true` caches at every RS vanish instantaneously |
| SSO logout at IdP | Central login session may end | All application sessions and OAuth tokens across all devices automatically become invalid |
| Access token expiration | Token is no longer valid by expiration | BFF session, SSO, or refresh token terminates |

Therefore, when designing logout functionality, clearly specify the product guarantees, such as:

- **Log out current device:** the BFF session and tokens tied to that session are invalidated per policy.
- **Log out all devices:** invalidate all sessions/grants associated with the subject within the application or organization scope.
- **Log out of SSO:** terminate the session at the Identity Provider and coordinate related applications when an appropriate protocol exists.
- **Revocation due to token leak:** block a token/grant even if the user has not actively logged out.

These levels **are not equivalent**, and OAuth 2.0 does not define a single "system-wide logout" operation applicable to all products.

### 1.1. Opaque token context

Example of an access token:

```text
opq_u8R2k...random-reference-value...
```

This token may be a reference string to data managed by the AS. The Resource Server should not decode the string looking for a "logout flag." Instead, it checks via the **introspection endpoint** or an authoritative state mechanism.

Before logout:

```json
{
  "active": true,
  "token_type": "Bearer",
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Once the AS actually invalidates the token and the RS re-introspects, the response may be:

```json
{
  "active": false
}
```

**`active: false` is a state outcome**, not proof that the AS physically deleted every record or every cache. Revocation is performed by the AS's mechanism, while the RS must observe the new result to reject the request.

## 2. Roles and sources of authority in logout

| Component | Responsibility | What it should NOT do on its own |
| --- | --- | --- |
| **Browser/SPA** | Initiate logout, clear local state, coordinate UI | Conclude on its own that all tokens at the AS are revoked |
| **Backend for Frontend (BFF)** | Invalidate server-side session, block further token issuance, request revocation | Merely clear cookies while leaving usable sessions/tokens |
| **Authorization Server (AS)** | Execute revocation per token, grant, client, and policy; issue/revoke tokens | Trust revocation requests from unauthorized callers |
| **Resource Server (RS)** | Verify `active`, audience/scope, and data permissions before processing requests | Pass tokens based on a client-asserted logout notice |
| **API gateway** | May introspect and cache tokens for multiple APIs | Forward unprotected context to backends |
| **Session/token store** | Store session state, token handles, refresh rotation locks, and audits | Store raw tokens in logs or unrestricted replicas |
| **Identity Provider/SSO** | Manage login sessions and logout signals per supported protocol | Be assumed to automatically revoke every app's access tokens |

For a request to the Orders API, the actual authorization condition remains:

```text
ALLOW =
    verifiedTokenStatusActive
    AND correctAudienceForOrders
    AND requiredScopePresent
    AND tokenTimeAndSenderBindingAcceptable
    AND principalAllowedForRequestedOrder
```

Logout involves the **token status**, session, and grant steps. It does not replace audience, scope, and resource permission checks.

## 3. Logout flow with revocation in a BFF architecture

A web application using a **BFF** can keep OAuth access tokens and refresh tokens entirely on the server. The browser only holds an `HttpOnly` session cookie.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF
    participant S as Session/Token Store
    participant AS as Authorization Server
    participant RS as Orders API
    B->>F: POST /logout + session cookie + CSRF proof
    F->>S: Đánh dấu session revoked, chặn refresh mới
    S-->>F: Session không còn được chấp nhận
    F->>AS: Revoke refresh token nếu có
    F->>AS: Revoke access token theo policy
    AS-->>F: Kết quả xử lý revocation
    F-->>B: Xóa cookie phiên, phản hồi logout
    B->>F: Request sau logout với cookie cũ
    F-->>B: 401 - session không hợp lệ
    Note over RS,AS: Nếu token cũ bị trình trực tiếp, RS vẫn phải introspect
```

This is an **illustrative** flow. Steps calling revocation at the AS can time out; the application needs to choose a failure-handling policy and secure continuation mechanism. You must **invalidate the local session before or right at the start of logout processing**, avoiding network errors leaving old cookies usable.

### 3.1. Why is clearing cookies not enough?

If the client only receives:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

then the browser may delete the cookie, yet a previously **copied session ID** may still remain usable if the BFF has not invalidated the server-side session record.

Proper logout requires:

1. Marking the **session record** revoked or deleting it in a controlled manner.
2. Blocking new requests using the old session ID.
3. Preventing **refresh/access token issuance races** for the closing session.
4. Clearing the cookie with matching Path/Domain attributes.
5. Revoking tokens/grants per policy and tracking enforcement status.

`HttpOnly` prevents ordinary JavaScript from reading cookies; it **does not turn a session ID into an unstealable token** and does not eliminate XSS risks executing requests with an active session.

### 3.2. Why not revoke first and lock the session later?

Suppose:

```text
T0 BFF bắt đầu gọi revocation tới AS.
T1 Một request khác của browser vẫn dùng session active.
T2 Request đó refresh token hoặc lấy access token mới.
T3 BFF hoàn tất revoke token đã biết từ T0.
```

If the BFF lacks a session fence, **a newly issued token in this race can survive past logout**. Therefore, before calling the AS, the BFF must execute **local session invalidation** and block pending token acquisition flows.

Multi-replica designs must use **shared session state with appropriate consistency**, not merely flip an in-memory variable on one replica.

## 4. OAuth 2.0 Token Revocation per RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint for clients to request the Authorization Server to invalidate a token and, depending on token type, **possibly affect related tokens/grants**.

Example request revoking a refresh token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=RT_EXAMPLE_SECRET&token_type_hint=refresh_token
```

Example request revoking an access token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=opq_u8R2k...opaque-value...&token_type_hint=access_token
```

Important conditions:

- `token` is a **required** parameter.
- `token_type_hint` is **optional**, merely a hint for AS token lookup; not proof the token is that type or the caller has revocation authority.
- Body uses `application/x-www-form-urlencoded`, sent over **HTTPS/TLS**.
- The AS must authenticate/authorize the caller per client type and endpoint policy; confidential clients typically use client authentication.
- **Public clients** must not embed client secrets into JavaScript to call revocation; the AS has client authentication rules appropriate to client type and token/client binding.
- Do not record tokens or client credentials in URLs, access logs, tracing, telemetry, or error reports.
- Clearing tokens solely on the frontend has no effect; the AS must process authoritative state.

### 4.1. What does HTTP 200 from the revocation endpoint mean?

A typical success response is:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

According to RFC 7009, the AS returns **HTTP 200** both when the token was invalidated **and when the submitted token is invalid/nonexistent**. This handling reduces the risk of using the endpoint to probe whether a token exists.

Therefore:

- **200 does not prove the token ever existed.**
- **200 does not prove every RS's cache has expired and is rejecting the token.**
- **200 does not by itself prove all refresh/access tokens of the user were invalidated.**
- **200 must also not be used to infer the cause or scope of token revocation.**

Conversely, the AS may return error codes for invalid requests, unauthorized clients, or unsupported token types per contract. Clients must handle those errors separately from "whether the token previously existed."

### 4.2. Do both access tokens and refresh tokens need to be revoked?

The answer depends on **token type** and **AS policy**.

| Action | Direct goal | Must note |
| --- | --- | --- |
| **Revoke refresh token** | Prevent using that RT to issue further access tokens | Impact on related access tokens depends on AS and policy |
| **Revoke access token** | Prevent using that AT to call Resource Servers | May not invalidate RT/grant, depending on AS |
| **Revoke both RT and AT** | Block both obtaining new tokens and using existing ones | Must manage idempotency/races and state across all replicas |
| **Revoke entire grant/session family** | End the scope of granted delegated authority | Support and management API are AS details; not default behavior of every RFC 7009 endpoint |

RFC 7009 permits revocation mechanisms to affect related tokens and permissions; **do not assume every Authorization Server cascades the exact same way**. If logout requires guaranteeing old access tokens are rejected, **verify access token revocation capability** or the AS mechanism making tokens/grants inactive per policy, then test directly at the RS.

### 4.3. Why prioritize blocking further token issuance?

In many flows, a **refresh token** can mint new access tokens. If only the current access token is revoked while the RT remains valid, a client or attacker holding the RT can request another token. When logout aims to terminate a session's access, **token issuance after logout** must be blocked prior to or concurrently with revoking issued ATs.

If the AS supports refresh-token families and grant revocation, leverage the corresponding mechanism, yet verify concrete effects through testing. If unsupported, the BFF must at least **invalidate the local session**, block further refreshes, and revoke tokens it manages per policy.

## 5. Logout and Token Introspection: how does the RS know a token was revoked?

Opaque tokens typically do not carry claims an RS can verify offline. The RS sends the token to a trusted **introspection endpoint**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_u8R2k...opaque-value...&token_type_hint=access_token
```

Before revocation is applied:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

After the token is invalidated and the RS **actually queries fresh state**:

```json
{
  "active": false
}
```

According to **RFC 7662**, the **`active`** field is required in a successful introspection response and must be a **JSON boolean**, not the string `"false"` or number `0`.

The RS must distinguish:

| Introspection result | Interpretation | Action |
| --- | --- | --- |
| HTTP 200, `{"active": true, ...}` | AS currently recognizes token as active | Proceed with aud, scope, expiry, binding, and object authorization |
| HTTP 200, `{"active": false}` | AS considers token inactive | Reject token |
| HTTP 200, `active` missing/wrong type | Response violates contract | Do not authorize |
| HTTP 401/403 from introspection | RS/caller failed auth/authz with AS | Do not authorize; investigate dependency |
| Timeout/HTTP 5xx/TLS error | No fresh verification evidence | Use unexpired cache if policy allows; otherwise fail closed |

**Do not equate HTTP 200 with `active: true`**: both active true and active false can appear inside an HTTP 200 introspection response.

### 5.1. Audience and scope still must be checked after logout

Suppose a token has not been revoked, so introspection still returns:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

When this token is presented to the **Orders API**, the RS must reject due to **audience mismatch**, regardless of `active` and scope. Conversely, a token with matching audience and scope still grants no permission to read another user/tenant's orders.

Therefore, logout/revocation should not replace ongoing RS controls. They are **one protective layer** in the request evaluation pipeline.

## 6. Why did revoke succeed yet the API still accepts the token?

A common reason is the **introspection cache**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant CACHE as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CACHE: Cache active=true, TTL 30s
    C->>AS: Revoke T lúc 10:00:01
    AS-->>C: HTTP 200
    C->>RS: Trình lại T lúc 10:00:10
    RS->>CACHE: Đọc metadata còn TTL
    CACHE-->>RS: active=true (stale so với AS)
    Note over RS: Có thể vẫn nhận token theo policy cache
    C->>RS: Trình lại T sau cache expiry
    RS->>AS: Introspect T lại
    AS-->>RS: active=false
    RS-->>C: 401
```

Even after the AS revokes the token, an `active: true` cache can stay valid until its TTL ends. This lag is especially critical for logouts triggered by credential exposure, account disablement, or sensitive data protection.

### 6.1. Timeline table

| Time | Event | Behavior that may occur |
| --- | --- | --- |
| 10:00:00 | RS introspects `active: true`, caches 30 seconds | RS holds valid evidence per cache policy |
| 10:00:01 | AS revokes token | Authoritative state changes to inactive |
| 10:00:10 | Attacker presents old token | RS may use stale cache, continues validation |
| 10:00:30 | Cache TTL expires, RS re-introspects | AS returns `active: false` |
| After 10:00:30 | Token is re-presented | RS rejects after receiving new state |

A 30-second TTL is **an example only**, not a default recommendation.

### 6.2. Bounding cache by `exp` and revocation targets

If the AS provides `exp` in introspection, you can set:

```text
remaining = max(0, exp - now - clockSkewMargin)
positiveCacheTtl = min(configuredMaxTtl, remaining)
```

Where:

- `exp` is a Unix timestamp in **seconds**.
- `configuredMaxTtl` is the maximum cap per AS–RS policy.
- `clockSkewMargin` is a conservative buffer.
- **TTL must be finite** and must not keep an active conclusion past the token's known expiration.

However, this formula only prevents caching past `exp`. It **does not by itself guarantee revocation takes effect immediately**.

If the product promises logout blocks old tokens within **5 seconds**, a 30-second cache without invalidation or revalidation **fails that promise**.

### 6.3. Proactive cache invalidation

To cut revocation latency, the AS or an authoritative component can emit **revocation events** to RSs/gateways to purge cache entries.

The design must handle:

1. **Every replica/region** receives or synchronizes the invalidation signal.
2. **Duplicate/out-of-order events** do not "resurrect" a revoked token.
3. **Disconnections/lost events** have a finite TTL and recovery mechanism.
4. **Safe cache keys**: keep raw tokens out of event buses/logs; use derived identifiers or protected token handles.
5. **Event source authentication**: prevent attackers from injecting fake messages to cause DoS or alter state.
6. **Measure revoke → RS deny time** at every critical API, not just the time AS takes to return HTTP 200.

A reference cache key:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

If the AS restricts introspection per caller/audience, the cache must bind the appropriate context; do not reuse results from API A to permit API B by default.

### 6.4. Do not cache AS errors as inactive or active

HTTP 401 due to wrong RS credentials, HTTP 5xx, timeouts, and TLS errors **are not** reliable `{"active": false}` responses. Do not cache these errors as token state conclusions, and **never fail open** when the AS has an outage.

## 7. Logout in an SPA: clearing local state and revoking tokens

A **Single-Page Application (SPA)** is typically a **public OAuth client**, using **Authorization Code + PKCE**, and may hold access tokens in memory. If the AS issues refresh tokens to an SPA, refresh tokens must be protected per the OAuth Security BCP (RFC 9700).

A logout flow can be:

1. User clicks Logout.
2. SPA sets **UI state to logged out** and blocks all new requests/refreshes.
3. Cancels or invalidates in-flight requests/refreshes where possible.
4. Sends revocation request for appropriate tokens/grants via a channel supported by the AS.
5. Deletes access/refresh tokens from application memory/storage.
6. Deletes or invalidates backend session state if present.
7. Displays logged-out state and handles revocation errors per policy.

**Technical ordering must be carefully designed**: if tokens are deleted before retaining a safe copy for the revocation request, the client may lack the token needed to request revocation. Yet the UI must also not keep using the token while logout is in progress.

### 7.1. Public clients cannot hold long-lived client secrets

SPAs should not be configured with a static `client_secret` in JavaScript to call the revocation endpoint. The Authorization Server must support appropriate public client authentication/authorization, such as identification/binding of tokens to `client_id` or another method per policy.

The client must verify upfront:

- Does the AS support the revocation endpoint for public clients?
- Which access tokens and refresh tokens are permitted to be revoked?
- Does the endpoint enforce CORS compatible with browsers?
- On network errors, how does the app retain or delete local token state?
- Is a backend needed as a secure intermediary for revocation?

**CORS is not authentication**; allowing an origin to call an endpoint does not mean the caller is authorized to revoke another client's tokens.

### 7.2. XSS risks and stolen tokens

Suppose an access token was extracted by an XSS script before logout. Having the SPA merely execute:

```javascript
// Chỉ dọn local state; chưa phải revocation tại AS.
accessToken = null;
refreshToken = null;
localStorage.removeItem("access_token");
```

does not stop an attacker holding a copy of the token. To limit replay, you must rely on **AS revocation**, token expiration, sender constraints if any, and RS enforcement of new state via introspection.

XSS can also still perform actions using session permissions before logout. Prevent XSS, enforce CSP, restrict third-party scripts, minimize long-lived token storage, and consider a BFF model.

### 7.3. Multi-tab, background tabs, and logout synchronization

In a browser with multiple tabs:

```text
Tab A: người dùng nhấn Logout.
Tab B: còn access token trong memory.
Tab C: đang chuẩn bị refresh RT1.
```

If tokens are only cleared in tab A, tabs B and C can keep using old tokens or try minting new ones. You must design **cross-tab logout synchronization** using suitable browser mechanisms, paired with an **authoritative state source** on the server/AS.

BroadcastChannel or storage events can help notify the UI, but **are not an authoritative token revocation mechanism**. A paused tab or malicious script may not process the broadcast. AS/RS must still protect via revocation and validation.

## 8. Refresh token rotation and logout races

This is one of the trickiest parts of logout. If a client uses **refresh token rotation**, each successful refresh can issue a new RT and invalidate the old RT per AS policy.

Suppose:

```text
T0: Session S sở hữu AT1 + RT1
T1: Request A bắt đầu refresh RT1
T2: User nhấn Logout, BFF đọc RT1 để revoke
T3: AS xử lý refresh, cấp AT2 + RT2
T4: BFF revoke RT1 đã cũ
T5: AT2 hoặc RT2 có thể vẫn tồn tại nếu AS không cascade theo policy
```

Without coordination, **logout can miss newly issued tokens minted during an in-flight refresh**.

### 8.1. Solution: session fencing and token versioning

A procedure that can be applied:

1. Mark the session `LOGGING_OUT`/`REVOKED` in the shared state store.
2. **Disallow starting new token refreshes** from that session.
3. Any in-flight refresh worker must **recheck the session version** before saving new tokens.
4. If a refresh was already processed by the AS, route the newly issued tokens into a **revocation/incident reconciliation workflow** instead of attaching them to the logged-out session.
5. Revoke the refresh-token family/grant per AS capability, or at least known tokens plus any tokens spawned during the race.
6. Only delete token data once no longer needed for revocation; afterward securely wipe credential copies.

### 8.2. Pseudocode for race control

```text
function refreshForSession(sessionId, expectedVersion):
    session = sessionStore.load(sessionId)
    if session.status != ACTIVE:
        return SESSION_CLOSED

    response = AS.refresh(session.refreshToken)

    latest = sessionStore.load(sessionId)
    if latest.status != ACTIVE or latest.version != expectedVersion:
        // AS có thể đã cấp token, nhưng phiên đã logout.
        securelyScheduleRevocationOfIssuedTokens(response)
        return SESSION_CLOSED

    updated = sessionStore.compareAndSwap(
        sessionId,
        expectedVersion,
        tokens = response,
        status = ACTIVE
    )

    if not updated:
        securelyScheduleRevocationOfIssuedTokens(response)
        return CONFLICT

    return response.accessToken

function beginLogout(sessionId):
    sessionStore.atomicallySetStatus(sessionId, REVOKED)
    blockNewRequestsAndRefreshForSession(sessionId)
    reconcileAndRevokeKnownTokenFamily(sessionId)
    invalidateSessionAndClearCookie(sessionId)
```

This is **conceptual pseudocode**. Implementation needs transactions/locks or compare-and-swap suitable for the session management store. With multiple replicas, merely using `inFlightRefresh = false` inside one process **is insufficient** to stop another instance from refreshing.

### 8.3. Do not arbitrarily retry old refresh tokens on network errors

A refresh request may have been processed by the AS while the response was lost in transit. If the client blindly resends the old RT, it can trigger replay/reuse detection and impact the entire token family. During an active logout, you especially should not perform a refresh "just to fetch tokens for logout."

Prioritize **blocking new token creation**, then revoking remaining valid tokens/grants per AS capabilities. When state certainty is lost, perform security reconciliation or require re-authorization; never silently revive a logged-out session.

## 9. Single-device logout vs all-device logout

Products have varying requirements:

| Requirement | Scope requiring invalidation | Viable design |
| --- | --- | --- |
| **Log out current tab/browser** | Local session and tokens belonging to that session | Revoke session/token family bound to the session |
| **Log out current device** | Sessions/credentials of that device | Trusted device/session identifier, revoke by related grant |
| **Log out all devices** | All user sessions/grants within system scope | Backend/AS provides session, grant/token family management APIs |
| **Log out one client application** | Sessions/grants of one OAuth client | Do not automatically revoke out-of-scope apps |
| **Admin disables user** | All related access per org policy | AS + app + RS coordination, invalidation, and audit |

**RFC 7009 revokes one token per request**, not a single standard API to "find and revoke all user devices." All-device logout typically requires **session/grant management at the AS or IAM product** and clear session identifiers.

### 9.1. Avoid confusing subject with session

A user `sub=user-42` may have:

```text
Browser A session S1 -> grant G1 -> AT1, RT1
Browser B session S2 -> grant G2 -> AT2, RT2
Mobile session M1  -> grant G3 -> AT3, RT3
```

Logging out **S1** does not necessarily revoke S2 and M1. Conversely, a **Logout all devices** feature must be able to locate and handle G1/G2/G3 or an equivalent policy mechanism.

Do not implement "log out all" by merely clearing the cookie on the current device.

### 9.2. Permissions changing while a token remains active

If an account has its order-reading permission removed, the RS can reject the resource immediately per policy even if the token remains active. If the product requires all user tokens to stop working, the AS must have its state/grants updated and the RS must see the new state. **Object authorization remains an independent defense line.**

## 10. How do SSO and OpenID Connect logout differ from OAuth revocation?

OAuth 2.0 focuses on **authorization and access tokens**. **SSO login/logout** concepts typically relate to **OpenID Connect (OIDC)** or Identity Provider systems.

Possible mechanisms:

- **RP-Initiated Logout:** the application (Relying Party) initiates logout at the OpenID Provider per supported profile.
- **Front-Channel Logout:** relies on the browser to notify RPs of logout; subject to browser policies, third-party cookies, and connectivity limits.
- **Back-Channel Logout:** IdP sends server-to-server signals to RPs per profile, often better suited for session notifications.
- **Application-local logout:** application invalidates its own session.
- **OAuth token revocation:** AS invalidates tokens/grants per authorized request.

**Do not treat them as a single protocol.** An RP receiving a back-channel logout token may need to terminate its application session, while revoking OAuth access/refresh tokens still depends on the AS and integration design.

### 10.1. Why is logging out of the IdP not enough?

If a user logs out at the Identity Provider yet the app maintains its own BFF session, that session **can remain active** unless the app receives and processes a trusted logout signal.

Similarly, an already issued Bearer access token **can remain active** according to the AS, depending on SSO and grant management policies. If blocking tokens immediately after IdP logout is required, design explicit **propagation/invalidation** and verify end-to-end at the RS.

### 10.2. Authenticating logout notifications

A logout message from the IdP is only trustworthy if verified per profile and trust configuration:

- Matches RP's issuer and audience.
- Signature, expiration, ID, and required claims are valid when mandated by protocol.
- Accurately links session ID/subject to the session needing invalidation.
- Prevents external clients from sending arbitrary headers like `X-Logout-User: user-42` to kill or hijack state.

Separate **receiving a logout signal** from the application's own token and session revocation decision.

## 11. Logout and multi-audience tokens

An opaque access token can be issued for **multiple Resource Servers**:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

When the AS revokes **that specific token**, the new state usually affects its usability across **all audiences** for which it was issued, once RSs query the fresh state.

Consequences:

1. If logout must terminate both Orders and Inventory, ensure **both** RSs receive the state update (cache TTL/invalidation).
2. If you only want to cut access at Inventory while keeping Orders, **do not assume RFC 7009 supports revoking just one audience of the same token**.
3. If independent permission isolation and revocation are needed, use **separate access tokens per audience**.
4. With a gateway, every route must still verify expected audience, scope, and resource permissions; one API's cache must never be misused for another API.
5. With service-to-service delegation, a new token issued via token exchange may have a **different lifecycle** from the source token; logout must specify whether the AS revokes exchanged tokens per policy.

**A multi-audience token is still one specific credential.** Revoking a token usually does not mean the AS automatically finds and revokes all other credentials merely because they share the same subject.

## 12. Logout and sender-constrained tokens

Bearer tokens only require presenting the token string, making stolen tokens especially dangerous. Some systems use **mTLS-bound access tokens** (RFC 8705) or **DPoP** (RFC 9449) to bind tokens to a certificate/key.

On logout:

- You still need to **invalidate the session** and **revoke tokens/grants** per policy.
- DPoP/mTLS reduces replay risk **using only an extracted token string**, yet does not replace revocation.
- If an attacker also controls the key/certificate, or a malicious script can use the key inside the browser, sender constraints **do not guarantee the token cannot be abused**.
- The Resource Server must check the sender proof on the request; never let `active: true` skip proof checks.
- If the client rotates keys on logout or device compromise, old tokens bound to that key still require revocation policies and separate key handling.

Do not treat **deleting a local private key** as proof that every copy of the token is invalidated at the AS.

## 13. Revocation endpoint errors and how the app reacts

Several failure types can occur:

| Case | Meaning | Reaction |
| --- | --- | --- |
| RFC 7009 returns HTTP 200 | Revocation request processed by AS per protocol | Still measure RS state and related token scope |
| Timeout calling revoke | Unknown whether AS processed it | Local session must close; idempotent retry when safe |
| HTTP 401 due to wrong client credentials | Caller failed authentication with AS | Check client authentication, do not report total success |
| HTTP 403 due to lack of permission | Caller not permitted to act | Report integration/authz error, do not relax permissions |
| HTTP 5xx from AS | Service outage | Bounded retry/backoff, reconciliation |
| `unsupported_token_type` per RFC 7009 | Token type AS does not support per hint/endpoint | Review policy, token type, and AS capabilities |
| Revocation applies only to RT | Old AT may remain alive depending on AS | Verify AT directly at RS |
| Revocation succeeded but RS caches active | RS may accept old AT until updated | Cache invalidation/TTL and monitoring |
| Browser closes tab while sending revocation | Request may not complete | With BFF, server processes independently and persists reconciliation state |

### 13.1. How should logout "success" be defined?

Separate the levels:

- **Local logout complete:** application session invalidated and browser can no longer reuse that session.
- **Revocation request accepted:** AS processed submitted revocation requests per protocol.
- **Effective global deny:** relevant RSs have actually stopped accepting old tokens per SLO.

A UI can transition to logged-out state **right after local session invalidation** while the backend continues reconciliation, yet the product **must not claim all tokens are disabled across every system immediately** unless guaranteed.

When revocation temporarily fails, record a pending/failed state **on the server** and maintain controlled durable processing; do not force the browser to keep an active session "waiting for revoke."

### 13.2. Retries must distinguish error types

RFC 7009 returns 200 even when tokens do not exist, so revoking the same token can usually be **safely retried in intent**. However:

- Protect caller credentials and never retry infinitely.
- Limit concurrency, use backoff, and track status to avoid overwhelming the AS.
- Do not infer that an HTTP 200 for an RT made every AT inactive.
- When caller credentials themselves are revoked, retrying the exact request does not fix a configuration error.
- Do not log raw tokens in queue/retry systems; if tokens must be retained to retry revocation, **encrypt, restrict access, and enforce strict TTLs**.

### 13.3. Never fail open at the Resource Server

AS unavailability during logout or introspection **is not a reason** for the RS to pass tokens without active evidence. If an unexpired cache exists, the RS may use it per policy; once expired, it must deny or return a service error.

**Fail closed** means denying authorization when mandatory evidence is absent. Returned HTTP status can be **503** for dependency errors rather than mislabeling every outage as **401 invalid_token**.

## 14. Logout pseudocode at a BFF

Illustrative example of an app with server-side sessions and protected access/refresh tokens.

```text
function logoutCurrentSession(request):
    sessionId = verifySessionCookie(request)
    if sessionId missing:
        return clearCookieAndReturnSafeLogoutResponse()

    verifyCsrfAndLogoutIntent(request)

    result = sessionStore.atomicTransition(
        sessionId,
        expectedStates = [ACTIVE, LOGGING_OUT],
        newState = REVOKED,
        incrementVersion = true
    )

    if result.status == ALREADY_REVOKED:
        return clearCookieAndReturnSafeLogoutResponse()

    blockNewTokenRefreshAndApiRequests(sessionId)

    knownTokens = tokenStore.snapshotTokensForRevocation(
        sessionId,
        encryptedReferencesOnly = true
    )

    revocationWork = createDurableRevocationWork(
        sessionId,
        grantOrRefreshToken = knownTokens.refreshToken,
        accessTokens = knownTokens.accessTokens,
        includeInFlightRefreshReconciliation = true
    )

    // Chính sách có thể xử lý revoke đồng bộ hoặc qua worker,
    // nhưng không mở lại session nếu AS chưa phản hồi.
    dispatchRevocationWorkWithAudit(revocationWork)

    response = clearProtectedSessionCookie()
    response.cacheControl = "no-store"
    return response
```

Revocation worker:

```text
function processRevocationWork(work):
    assert work.originSessionIsRevoked()

    if work.refreshToken available:
        revokeAtConfiguredAS(work.refreshToken, hint="refresh_token")

    for accessToken in work.accessTokens:
        revokeAtConfiguredAS(accessToken, hint="access_token")

    reconcileTokensIssuedBeforeSessionFence(work.sessionId)

    if allRequiredRevocationsVerifiedPerPolicy():
        markRevocationTaskCompleted()
    else:
        scheduleBoundedRetryAndEscalation()
```

**This is pseudocode**, not a promise that every AS supports querying all tokens spawned during a race. If an AS only exposes per-token revocation and lacks grant-level revocation, the architecture must acknowledge that limitation and plan to prevent new token creation as well as handle lingering tokens.

### 14.1. Security constraints during implementation

- Block new requests based on **server-side session state**, not just clearing cookies.
- Prevent refresh workers from writing new AT/RT into a `REVOKED` session.
- Store credentials needed for revocation in a **protected temporary store**; destroy once completed or processing window expires per policy.
- Maintain idempotency and auditing with **operation IDs**, never storing raw tokens in logs.
- Never use client-supplied revocation URLs; fetch endpoints from trusted AS configuration.
- Have circuit breakers, bounded retries, and alerts when pending revocations exceed SLO.
- Distinguish **entire-grant revocation** from **per-token revocation**, never treating them as equivalent by default.
- If logout notifications come from an IdP, verify source/claims before linking to the session to invalidate.

## 15. Logout CSRF, session fixation, and other security issues

Logout can also be abused to **force a user to log out** or create confusing session states. Applications must defend against **logout CSRF** when appropriate.

### 15.1. Why is POST /logout usually better than GET?

A GET link from another site can trigger when the browser prefetches content or loads a page. If GET has the side effect of invalidating sessions, an attacker can try **forced logout** and create login confusion opportunities.

Use:

```http
POST /logout HTTP/1.1
Host: app.example
Cookie: __Host-session=...
Content-Type: application/x-www-form-urlencoded

csrf_token=PROTECTED_CSRF_TOKEN
```

**CSRF tokens**, appropriate Origin/Referer validation, and `SameSite` cookie attributes can work together to protect the operation. SameSite **does not completely replace CSRF defense**. Depending on the app, logout may be considered low data-risk yet still needs protection against abusive session disruption.

### 15.2. Session fixation and cookie reuse

- Session IDs must be **random, unpredictable**, and regenerated on login/privilege changes.
- Logged-out sessions must never be reused even if an old cookie is re-submitted.
- Unauthenticated tokens/cookies cannot self-assign new identities.
- Prevent new logins from inheriting previously revoked sessions/tokens.
- When clearing cookies, match the `Path`/`Domain` originally set; for `__Host-`, omit `Domain` and require `Secure; Path=/`.
- If a user has multiple sessions, invalidate only the requested and authorized scope.

### 15.3. Permission to call revocation must be restricted

An attacker may try submitting another client's token to the revocation endpoint to cause disruption. The AS must determine whether the caller is authorized to revoke the presented token per policy. An RFC 7009 endpoint **should not be an arbitrary control interface** for any user who knows a token string, beyond protocol-permitted constraints.

### 15.4. Logs and telemetry must never expose Bearer tokens

A revoked token remains a sensitive credential until it can no longer be abused. Never record raw access/refresh tokens in:

- Reverse proxy access logs.
- `Authorization` headers.
- Request/response body debug traces.
- Message queues, audit logs, or incident tickets.
- Browser consoles, analytics, and crash reports.

You can use **safely derived fingerprints**, client IDs, issuers, protected subject IDs, revocation operation IDs, and timestamps to observe without exposing raw credentials.

## 16. When logout is triggered by suspected account or token compromise

**Routine user-initiated logout** differs from **emergency logout** when session/token theft is detected.

For incidents, you must:

1. Define scope: one session, one device, one OAuth client, or all grants of the user.
2. Invalidate sessions and stop new token issuance within the risk scope.
3. Revoke refresh tokens/grants and related access tokens per AS capabilities.
4. If client credentials also leaked, **rotate/revoke client credentials separately**; merely revoking access tokens does not stop attackers from minting new tokens with those credentials.
5. Shrink the active cache window at RSs via invalidation or revalidation when supported by the architecture.
6. Consider password resets, step-up authentication, device locks, or user disablement per the system's security procedures.
7. Check token usage signs before and after revocation, including APIs with other audiences.
8. Do not treat "AS returned 200" as completing the entire incident; measure **effective deny** at RSs.
9. Generate appropriate audits and notifications without disclosing sensitive incident details.

With opaque tokens, if the AS has a centralized state store and direct introspection, revocation can be reflected faster than a JWT self-verified offline by RSs. However, **caches, multi-region distribution, and AS outages can still create lag**.

## 17. Comparing logout with opaque tokens vs JWT access tokens

| Aspect | Opaque access token | Signed JWT access token |
| --- | --- | --- |
| Does token carry claims RS can self-read/verify? | Typically no; RS looks up metadata from AS | Can read/verify signature and claims |
| Detect revocation before `exp` | Fresh introspection can return `active: false` | Offline signature + `exp` check does not inherently know revoke |
| Cache impact | `active: true` cache can be stale | RS needs denylist/state lookup or short token TTL to reflect early revoke |
| Logout at client | Clearing local/session is not enough | Clearing local/session is also not enough |
| Refresh token revocation | Depends on AS/grant policy | Depends on AS/grant policy |
| Audience and scope | Verify trusted metadata | Verify validated claims |
| Expiration | Per AS and `exp` if returned | Per verified `exp` |
| "Instant revoke" capability | Depends on time RS receives new state | Depends on stateful revocation/denylist or TTL and policy |

**Do not claim opaque tokens are always revoked "immediately."** The advantage of introspection is that the RS has a **path to query AS state**, yet that advantage is bounded if the RS caches too long or the AS is unavailable.

### 17.1. A JWT can also be introspected

JWTs do not preclude introspection. A system can use JWT access tokens while still providing a status-check endpoint or denylist. Conversely, opaque tokens can be verified by an RS through a trusted state source other than HTTP introspection when architecture permits.

The main difference is **how validity evidence is obtained**, not that a token format name guarantees a single logout model.

## 18. Common implementation mistakes

**Mistake 1 — Logout only clears browser cookies/tokens.** Stolen token copies can keep working. Must revoke at the AS if the goal is blocking access tokens.

**Mistake 2 — Revoking only the access token, skipping the refresh token.** Client can mint a new AT using the still-valid RT, depending on policy.

**Mistake 3 — Revoking only the refresh token and assuming all old ATs are inactive.** Cascade behavior must be confirmed on the specific AS.

**Mistake 4 — Revoking tokens before locking the session.** Concurrent refresh requests can issue new tokens during the race.

**Mistake 5 — Clearing the token store before sending revocation.** The app no longer has the token/handle to revoke; safe snapshot management is required.

**Mistake 6 — Interpreting HTTP 200 from revoke as all RSs already rejecting.** Introspection caches can still be active.

**Mistake 7 — Implementing "log out all devices" by clearing a single browser cookie.** Sessions/grants must be managed at the right scope.

**Mistake 8 — Trusting logout notifications from unauthenticated headers.** Must verify IdP/gateway and binding to the session.

**Mistake 9 — Letting the RS skip introspection when the AS errors.** Timeouts are not `active: true`; fail closed.

**Mistake 10 — Introspection cache without TTL or unbounded by `exp`.** Tokens can be accepted past revocation or expiration.

**Mistake 11 — Confusing revoke and expire.** Revoke is invalidation by AS decision, potentially before expiry; expiry is timing out by schedule.

**Mistake 12 — Using a client secret in an SPA to revoke.** Secrets in JS are not trusted secrets; public clients must use appropriate methods.

**Mistake 13 — Ignoring multi-tab or multi-replica.** Another tab/worker can keep refreshing logged-out tokens.

**Mistake 14 — Using API A's token to conclude API B logged out properly.** Check each audience/RS and cache context.

**Mistake 15 — Writing raw tokens to audits/retry queues.** Logout orchestration becomes a credential leak source.

**Mistake 16 — Retrying infinitely when AS returns invalid client or unsupported token type.** Classify errors, alert, and reconcile.

**Mistake 17 — Parsing `active: "false"` as truthy.** Enforce strict boolean type checks; non-conforming responses must be rejected.

**Mistake 18 — Stopping object authorization checks once revocation exists.** An active/right-audience token still needs permission on the specific object.

## 19. Revocation-on-logout test checklist

| Test case | Expected result |
| --- | --- |
| User logs out of valid BFF session | Server-side session invalidated, cookie cleared |
| Old cookie/session ID re-submitted after logout | BFF rejects, does not restore session |
| BFF clears cookie but session store stays active | Test catches the bug |
| Logout request missing CSRF proof when required by policy | BFF rejects |
| Logout without a valid session | Handled safely, does not leak others' token states |
| RFC 7009 revoke valid AT | AS processes revocation; fresh introspection confirms state per policy |
| RFC 7009 revoke already revoked token | Endpoint handles idempotently per protocol, does not disclose existence |
| Revoke nonexistent random token | Cannot use endpoint to probe tokens |
| Revoke RT, AS cascades to AT per policy | Verify AT inactive via RS once cache expires/invalidates |
| Revoke RT, AS does **not** cascade to AT | System does not assume AT is inactive |
| Revoke AT while RT stays valid | Detect ability to obtain new AT; logout policy handles RT |
| AS revokes one token, user holds another on a different device | Does not automatically terminate other out-of-scope tokens |
| User requests log out all devices | All related sessions/grants within defined scope invalidated |
| Revoked token, RS introspection returns `active: false` | RS rejects |
| Introspection HTTP 200, `active: false` | RS does not treat 200 as allowed |
| Introspection HTTP 200, missing `active` | RS does not authorize |
| Active token with wrong audience | RS rejects |
| Active token with right audience but missing scope | RS rejects operation |
| Active token, right aud/scope but wrong tenant/owner | RS denies data |
| RS caches active 30 seconds after revoke | Measure revoke → RS deny latency |
| AS sends invalidation, RS has multiple replicas/regions | Each replica purges right entry, does not restore stale entry |
| AS introspection timeout, cache expired | RS fails closed |
| AS introspection timeout, valid unexpired cache in right context | Used only per policy; still checks permissions |
| Expired token but active cache has wrong TTL | RS rejects, catches bug |
| SPA deletes local token without AS revoking | Test proves token copy can still be presented, flags policy gap |
| SPA logout with multiple tabs | Tabs sync UI; AS/RS still enforce revocation |
| Concurrent BFF refresh and logout | Session fencing blocks saving new tokens after logout |
| AS mints RT2 right while revoking RT1 | Reconciliation/AS grant policy does not miss RT2 |
| Two BFF replicas handle logout concurrently | Idempotent; session closes once and revoke work is not lost |
| AS revoke times out after processing | Bounded retries, local session stays revoked |
| Revocation HTTP 401 due to wrong client credentials | System reports integration error, does not claim all tokens revoked |
| Revocation HTTP 5xx | Retry/reconcile work, does not reopen session |
| Browser closes tab immediately after logout request | BFF persists logout/revocation state durably if designed |
| SSO logout yet BFF missed signal | Test catches active session remaining, adds propagation |
| Back-channel logout notification with wrong issuer/audience/signature | RP rejects untrusted notification |
| Multi-audience token Orders + Inventory revoked | Both RSs reject within latency target |
| Logging out one app must not log out all | Invalidates only requested scope |
| DPoP/mTLS-bound token presented without proof | RS rejects, independent of logout |
| Raw token appears in logs/retry queues | Security check detects and eliminates |

Test suites must include **test clocks**, **distributed caches**, **multiple instances**, **AS timeouts**, **token endpoint response races**, and repeated revoke commands. Every passing test must verify both **local session** and **actual Resource Server denial behavior** when required by the security goal.

### 19.1. Metrics to monitor

- **Logout completion latency:** from receiving request until local session is no longer valid.
- **Revocation request success/error rate** by token type and client.
- **Pending revocation tasks** and tasks exceeding SLO processing time.
- **Revoke-to-deny latency:** from AS invalidating token to RS rejecting it.
- **Count of session refreshes after logout** or token issuance races.
- **Introspection cache hits/misses**, TTLs, and failed invalidations.
- **Count of old tokens presented after revoke**, tracked by safe fingerprint.
- **AS 401/403/5xx errors**, separating caller auth from inactive tokens.
- **Retry rates, dead-letters, and reconciliation jobs needing intervention**.
- **Incidents of lingering sessions on other devices after "logout all"**.

Never use raw access/refresh tokens as metric labels or in detailed logs.

## 20. Secure logout/revocation design checklist

1. **Define logout scope:** current session, device, app, SSO, or all devices?
2. **Inventory credentials:** access tokens, refresh tokens, session cookies, client credentials, token exchange, and multi-audience tokens.
3. **Invalidate server-side sessions:** do not rely on clearing browser cookies; protect against session fixation.
4. **Prevent refresh races:** session fencing, token versioning, distributed coordination, and reconciliation.
5. **Revoke RT/grant per policy:** block minting new tokens after logout.
6. **Revoke AT when required:** check AS support and cascade behavior; do not guess.
7. **Use RFC 7009 per protocol:** `token`, optional `token_type_hint`, caller auth, HTTPS, no credential logging.
8. **Distinguish HTTP 200 from RS state:** success at the revocation endpoint does not mean all caches are invalidated.
9. **Verify opaque tokens at RS:** boolean `active` introspection, audience, scope, expiration, and resource permissions.
10. **Design caching/invalidation:** finite TTL, never exceeding `exp`, handle multi-replica, and measure revoke → deny SLO.
11. **Fail closed when AS errors:** unexpired cache only per policy, never pass based on timeout or malformed JSON.
12. **Match SPA/BFF to threat model:** public clients hold no secrets; BFF keeps tokens server-side; defend XSS/CSRF.
13. **Sync across tabs/devices:** UI notifications do not replace authoritative revocation.
14. **Handle SSO/OIDC logout separately:** support protocol logout signals, verify issuer/subject/session, and clean up RP sessions.
15. **Handle errors durably:** bounded retries, idempotency, error classification, never reopen revoked sessions.
16. **Protect tokens operationally:** vault/secret store, encryption, log redaction, role-restricted audits, and data minimization.
17. **Test end-to-end:** call APIs with old tokens after logout at each RS, including while caches remain warm.
18. **Align product promises with reality:** publish guaranteed revoke latency and AS/RS limitations.

**Conclusion:** **Revocation on logout** is a multi-layered workflow: close the **application session**, prevent further **access token issuance** from refresh tokens/grants, request the **Authorization Server to revoke appropriate credentials**, and ensure **Resource Servers observe the inactive state** within the policy-permitted window. With opaque tokens, **introspection** lets RSs query fresh state, though caches and distributed systems can create lag. **Merely clearing tokens in the browser or receiving HTTP 200 from the revocation endpoint is insufficient to claim all APIs have blocked old tokens**. A sound design scopes logout properly, handles races, tracks effective revocation, and always **fails closed** when unable to verify a token.

### Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, grants, clients, and Authorization Servers.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer tokens, `invalid_token`, `insufficient_scope`, and HTTP errors at the Resource Server.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, `token` parameter, `token_type_hint`, and success responses.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` state and metadata for opaque access tokens.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting public client authorization code flows.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** access token audience/resource scoping.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing delegated tokens with appropriate audience/actor.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constraining access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, replay detection, and token lifecycle recommendations.
- **OpenID Connect RP-Initiated Logout 1.0:** logging out from a Relying Party at an OpenID Provider when supported.
- **OpenID Connect Back-Channel Logout 1.0:** trusted logout notifications via server-to-server channel.
- **OWASP Session Management Cheat Sheet:** protecting session IDs, logout, and session invalidation.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** protecting logout requests carrying session cookies.
