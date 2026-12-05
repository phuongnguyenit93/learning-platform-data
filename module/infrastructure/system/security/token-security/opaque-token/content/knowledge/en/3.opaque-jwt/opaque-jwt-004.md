# Revocation Capability Differences

## Learning objectives

After this lesson, you can:

- Distinguish **natural expiration**, **early revocation**, and **logout**; explain why these are three different events.
- Clearly state the mechanism that allows **opaque access tokens** to reflect revocation status via **OAuth 2.0 Token Introspection**.
- Explain why **JWT access tokens** locally verified by a Resource Server typically continue to be accepted until expiration, even though the Authorization Server has recorded a revocation.
- Compare JWT revocation strategies: short-lived tokens, refresh token revocation, denylist, session/permission-version checks, introspection, and event push.
- Estimate the **window during which a token remains accepted after revocation**, including with caching, synchronization delay, and system failures.
- Choose a design aligned with the Resource Server's security, performance, and fault-tolerance goals.

## 1. What does token revocation actually mean?

In OAuth 2.0, an **access token** is authorization proof presented by a Client to a **Resource Server (RS)** to call an API. The **Authorization Server (AS)** issues and manages the token lifecycle. In systems using **opaque access tokens**, the RS usually queries the AS via **introspection** to learn whether the token is still active. With a **signed JWT access token**, the RS can check several conditions locally.

To compare revocation capabilities, three actions must be distinguished:

| Concept | Interpretation | Example |
|---|---|---|
| **Expiration** | The token cannot be used after the expiration timestamp or lifetime set by the AS. | Token issued at 10:00, expires at 10:10. |
| **Revocation** | The system invalidates a token prior to its expected expiration time. | User discovers a lost device and invalidates the session at 10:03. |
| **Logout** | Ending a usage session on one or more components; may include deleting tokens on the Client, revoking at the AS, and deleting sessions. | Client deletes the token from memory when the user clicks Logout. |

**Deleting a token from a browser or phone does not mean the token has been revoked on the server.** If the token was previously stolen, an attacker can still use a copy until a Resource Server actually rejects it. Logout and revocation need to be designed together depending on product requirements.

A key principle:

> **Successful revocation at the Authorization Server only takes effect on requests if the Resource Server recognizes and enforces that revocation state.**

The key difference between an opaque token and a JWT therefore lies in the **state-checking architecture**, not solely in the appearance of the token string. A JWT can also be revoked by the AS; an opaque token can also continue to be accepted by the RS due to caching or slow synchronization.

## 2. Two verification models produce different revocation behaviors

### 2.1. Opaque access token: verification via server-side state

An opaque access token is usually a string with no content that the RS is allowed to interpret on its own, for example:

~~~text
opq_9fV5Q2hT7xR0mL3nA8
~~~

The AS can store a record linking the token with status, subject, Client, scope, audience, expiration, and authorization session. When the token is revoked, the AS updates that state. If the RS **calls introspection on every request** and the AS has recorded the revocation, the RS can receive an **active: false** response on the very next verification.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Gọi API với opaque access token
    RS->>AS: Introspection token
    AS-->>RS: active: true
    RS-->>C: Trả kết quả nếu đủ quyền
    Note over AS: Token bị thu hồi
    C->>RS: Gọi API với cùng token
    RS->>AS: Introspection token
    AS-->>RS: active: false
    RS-->>C: 401 - token không hợp lệ
~~~

Per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), an introspection response must include the **active** field. Information such as **scope**, **aud**, **exp**, and **sub** is optional and subject to AS disclosure controls. Example of post-revocation status:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

**HTTP 200 from introspection does not mean the token is valid**: it is the status code indicating the endpoint processed the query; the RS must read **active**. When **active: false**, the RS must not infer whether the token was revoked, expired, or nonexistent, because the AS may intentionally withhold the reason.

This mechanism favors revocation because the AS is where state is controlled. However, for revocation to be reflected quickly at the RS, several things must hold simultaneously: the AS updates/synchronizes state promptly, the RS actually re-queries, caches do not hold stale results too long, and the RS rejects tokens when unable to verify.

### 2.2. JWT access token: local verification via signature and claims

A signed JWT (usually JWS) contains readable claims, for example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893453000,
  "jti": "tok-724"
}
~~~

This is only an **illustrative payload**, not a complete JWT or a token with a valid signature. An RS using local verification typically checks the signature with a trusted public key, allowed algorithms, **iss**, **aud**, **exp**, **nbf** if present, and required permissions/claims.

If the AS marks **jti = tok-724** as revoked after issuance, the RS only learns of that event when there is **an additional channel communicating revocation state**. The JWT signature remains valid, **exp** has not yet arrived, and the signed contents do not change on their own. Consequently, an RS checking JWTs locally only may continue accepting the JWT until it expires.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Gọi API bằng JWT
    RS->>RS: Xác minh chữ ký, iss, aud, exp và quyền
    RS-->>C: Trả kết quả nếu đủ quyền
    Note over AS: AS thu hồi JWT hoặc phiên liên quan
    C->>RS: Gọi lại API bằng cùng JWT
    RS->>RS: Vẫn chỉ xác minh chữ ký và claim cục bộ
    RS-->>C: Có thể tiếp tục chấp nhận trước exp
    Note over RS: Không biết sự kiện thu hồi nếu thiếu kiểm tra trạng thái
~~~

A JWT **is not an “unrevocable” token**. It can be rejected early if the RS queries a denylist, checks sessions, uses introspection, or receives reliable revocation events. Once state checks are added, the JWT design is no longer completely independent of the state management system.

## 3. Revocation capability comparison table

| Criterion | Opaque token + introspection | JWT + purely local verification |
|---|---|---|
| Who knows the revocation status? | AS or the system's trusted state store. | AS may know, but RS does not know on its own without an extra channel. |
| How does RS recognize revocation? | Queries AS on re-introspection; result is usually **active: false**. | Not recognized via signature/claim checks; must add state checks or wait for expiration. |
| Early revocation | Usually easy to implement with centralized state. | Requires solutions like denylist, session version, introspection, or short TTL. |
| Latency to reflect revocation | Depends on AS synchronization, introspection result, and RS cache. | Without state checks: depends on remaining time until **exp**. |
| Verification cost | May add network/I/O and load to AS; cache reduces cost but widens post-revocation acceptance window. | Local signature check; low runtime dependency on AS. |
| When AS/introspection fails | RS needs a safe error-handling policy; may have to reject temporarily. | RS can continue verifying unexpired tokens if trusted keys and config are already present. |
| Scope, audience checks | RS must check after introspection or per trusted bindings. | RS must check from trusted claims alongside other policies. |

The table compares **two common implementation approaches**, without asserting that every opaque token always introspects or every JWT always verifies locally. A **JWT can also be introspected**, and an opaque system can use a state buffer at a gateway or RS. The final determinant is how parties synchronize and enforce token usage rights.

## 4. Post-revocation acceptance window: the factor determining security level

Call the **post-revocation acceptance window** the period after a revocation decision during which the RS might still accept the token if another request arrives.

Suppose at **10:00:00** the AS issues a token with a **10-minute** lifetime. At **10:02:00**, the user requests revocation due to a lost device.

### Case A — Opaque token, no introspection cache

If the revocation state is ready at the AS right at 10:02:00 and the RS calls introspection on the next request, that request receives **active: false**. The delay can be very small, yet still incurs processing time, transport, and data replication between AS nodes.

### Case B — Opaque token, RS caches **active: true** for 60 seconds

Suppose the RS just cached a valid result at **10:01:50**. After the AS revokes at **10:02:00**, the RS may use the stale result until **10:02:50**. That is **50 seconds** during which the revoked token can still be accepted at that RS, provided other checks pass. A request after cache expiration must fetch fresh state and will be rejected once the AS has updated.

### Case C — JWT, checking signature/claims locally only

The token has **exp = 10:10:00**. After revocation at 10:02:00, the RS is unaware of the revocation event, so the JWT may be accepted until **10:10:00**, i.e., another **8 minutes** if there are no other rejection conditions and ignoring allowed clock skew.

~~~mermaid
gantt
    title Minh họa thời gian còn có thể chấp nhận token sau thu hồi
    dateFormat HH:mm:ss
    axisFormat %H:%M:%S
    section Sự kiện
    Thu hồi token                    :milestone, m1, 10:02:00, 0s
    section Opaque + cache 60 giây
    Cache cũ có thể còn được dùng    :crit, o1, 10:02:00, 50s
    section JWT kiểm tra cục bộ
    JWT chưa hết hạn                 :crit, j1, 10:02:00, 480s
~~~

*The diagram only illustrates one scenario. Cache update timing, event delivery, clocks, and each system's architecture can produce different results.*

### Risk estimation formulas

For a simple design, one can picture:

~~~text
R  = thời gian còn lại tới lúc access token hết hạn ở thời điểm thu hồi
P  = độ trễ tối đa để trạng thái thu hồi trở nên nhìn thấy tại AS/nguồn kiểm tra
C  = TTL tối đa của kết quả introspection active:true được RS lưu

JWT chỉ tự xác minh cục bộ:
    cửa_sổ_tối_đa ≈ R

Opaque + AS kiểm tra trạng thái + RS cache theo TTL:
    cửa_sổ_tối_đa ≤ min(R, P + C)
~~~

The second expression is a **conservative estimate**, meaningful only when every RS always re-checks upon cache expiration, bounds P/C are truly guaranteed, and the RS does not accept stale results past expiration. If there are multiple cache tiers, gateways, asynchronous events, cache renewals, or clock skew, those bounds must be included in the real model. For JWT, allowed clock skew when checking **exp** can also extend the window slightly.

**A design with introspection that caches for hours can revoke more slowly than a JWT living for a few minutes.** Therefore, one should compare **actual acceptance time**, rather than only comparing token format names.

## 5. What can OAuth 2.0 Token Revocation do?

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) defines the **Token Revocation Endpoint**, allowing a Client to notify the AS that a token is no longer to be used. Illustrative example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-hop-le>
Content-Type: application/x-www-form-urlencoded

token=TOKEN_CAN_THU_HOI&token_type_hint=access_token
~~~

The AS authenticates the Client where applicable and performs revocation according to policy. The **token_type_hint** parameter is a lookup hint, not proof that the token is valid. Per RFC 7009, a successful response is normally **HTTP 200** even when the submitted token is invalid; therefore, the Client must not treat status code 200 as proof that the token was previously valid or has immediately stopped being accepted by all RSs.

Points to distinguish:

1. **Revoking a refresh token** prevents using that refresh token to obtain new access tokens. It **does not automatically invalidate all previously issued access tokens**; related behavior depends on the AS and relationships between tokens.
2. **Revoking an access token** aims to stop use of the existing token. Effectiveness at the RS still depends on how the RS checks and synchronizes state.
3. **Processing revocation at the AS** can be fast, but **propagating state** to RSs, AS nodes, or caches is a separate problem.
4. **Logout at the Client** may require deleting the session, deleting local tokens, and calling the revocation endpoint per workflow; it is not a command that guarantees deleting all leaked copies.
5. One should not assume every AS supports revoking **access tokens** the same way, or that every JWT-formatted token is automatically linked to an individual state record.

Using the endpoint must also follow the AS's permissions, authentication mechanism, and policy. Do not send tokens in URLs or write raw tokens into logs.

## 6. Strategies for revoking JWTs before expiration

Locally self-verified JWTs reduce latency and avoid calling the AS on every request. When the business requires early revocation, one or a combination of the approaches below can be chosen.

### 6.1. Short-lived access tokens + refresh token revocation

The AS issues JWT access tokens that live only a few minutes. The Client uses a refresh token or an appropriate token-request flow to obtain new tokens. When an incident is detected, the AS revokes the refresh token, blocking subsequent issuances. Already-issued access tokens **may still be accepted by the RS until expiration** if the RS only verifies locally.

**Pros:** Simple; RS keeps operating during temporary AS disruptions for valid tokens/keys; does not require an online state store on every request.

**Limitations:** Has a maximum risk window equal to the remaining access token lifetime. The shorter the TTL, the more frequently Clients must issue/refresh tokens; the AS, refresh token storage, and network must handle the corresponding load.

**Example:** With a 5-minute JWT, if the token is revoked 1 minute after issuance, it can still be accepted for nearly 4 minutes without additional state checks.

### 6.2. Denylist by token identifier

The AS or session management service stores revoked tokens in a lookup store (e.g., Redis). The RS checks the token identifier against the revocation list **before allowing the request**.

When a JWT contains a unique **jti**, jti can be used as the lookup key within the appropriate **issuer** scope. Without a reliable jti, the system can use a cryptographic hash of the token as an identifier, but must design data protection to avoid token leakage and context collisions.

~~~text
JWT đến RS
  |
  +--> Xác minh chữ ký, issuer, audience, thời hạn, scope
  |
  +--> Tạo khóa thu hồi tin cậy (ví dụ iss + jti)
  |
  +--> Hỏi kho denylist
        |-- Có trong danh sách  --> từ chối
        |-- Không có            --> tiếp tục kiểm tra quyền nghiệp vụ
        |-- Kho lỗi             --> xử lý theo chính sách fail-closed
~~~

**Pros:** Can revoke individual tokens near real time when the data store and synchronization are fast enough.

**Limitations:** Each request or cache miss incurs a state check; latency, availability, and caching become issues again. The denylist store must cover **all relevant RSs**, have TTL rules that do not delete records too early, and ensure identifiers are not reused. This reduces the completely self-verifying advantage of JWTs.

### 6.3. Session or permission-version checking

The JWT carries a **session_id**, **session_version**, or **authz_version** issued by a trusted AS. The RS verifies the JWT, then compares it against the current session/permission state in a managed data store.

Example:

~~~text
JWT:   sub=user-42, session_id=sess-9, session_version=4
Store: sess-9 hiện tại là version=5 hoặc đã bị vô hiệu hóa
=> RS từ chối JWT phiên bản cũ dù chữ ký và exp hợp lệ
~~~

It is possible to revoke all tokens belonging to a session, user, or permission scope depending on the designed check key. However, needing to look up updated state on every request makes the model depend on an online data store again. Session caching also creates a post-revocation validity window.

**Note:** Custom fields like **session_version** are an agreement between systems; they are not mandatory default claims in every JWT. Changing a password or reducing permissions does not automatically invalidate old JWTs if the RS has no mechanism to know and enforce that change.

### 6.4. Using introspection for JWT

A JWT can be sent by the RS to the introspection endpoint per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). The AS checks revocation state and returns **active** along with permitted metadata. In that case, JWT revocation capability approaches that of an opaque token using introspection, depending on caching and how the AS stores state.

**In return**, the RS no longer verifies completely offline; introspection cost, failure policy, latency, and trust boundaries must be accounted for. The name JWT does not guarantee revocation speed in every architecture.

### 6.5. Pushing revocation events to RS or API gateway

The AS emits events when a token/session is revoked; gateways and RSs update a local block state set. Normal requests can check local memory and avoid calling the AS each time.

**Pros:** Can achieve low latency and reduce centralized lookup load.

**Limitations:** Needs mechanisms to handle lost events, redeliveries, out-of-order delivery, node restarts, regional sync, and when a node is considered fully up to date. If an event is missed, the RS may still accept a revoked token. The design needs reliable snapshots/reconciliation and a rejection policy when state certainty is insufficient.

### 6.6. Signing key rotation: broad measure, not individual revocation

When a signing key is compromised, the AS can remove the old key from the trusted key set or execute a key replacement procedure. However, stopping trust in a key can affect **a great many JWTs signed with that key**, causing widespread errors. In addition, RSs typically **cache JWKS**, so changing keys at the AS does not take immediate effect if RSs have not updated their key configuration.

**Do not use signing key rotation as a revocation mechanism for an individual user.** This is a key management or special incident-response measure with its own rollout and recovery plan.

### Summary of JWT strategies

| Strategy | Revocation unit | Depends on runtime state at RS? | Risks/trade-offs |
|---|---|---|---|
| Short-lived JWT + refresh revocation | Reduces remaining access token validity; blocks new issuance | Not necessarily | Old access tokens can still be used until expiration. |
| Denylist jti/token hash | One specific access token | Yes, via lookup or synced state | Check load, latency, data store, desynchronization. |
| Session/token version | A session or group of tokens | Yes | Must read updated state and control caching. |
| Introspection for JWT | Token/session per AS state | Yes | AS dependency, timeouts, introspection cache. |
| Revocation events | Token/session per event content | Yes, in state pushed to RS | Event loss or slow synchronization. |
| Removing old signing key | All tokens using the key rejected | Depends on updating trusted key set | Broad impact; hard to revoke selectively. |

## 7. Opaque tokens do not revoke instantaneously by default

### 7.1. Introspection caching

Reducing load on the AS by caching **active: true** responses is a common choice. However, the longer it is kept, the longer the RS may use stale validity information. If an access token has 20 seconds left before expiration, the cache **must not extend it by another 60 seconds**.

A baseline rule:

~~~text
TTL_cho_phep = min(TTL_cache_theo_chinh_sach, max(0, exp - now))
~~~

The expression assumes the AS provides **exp** and the RS has a trusted clock. If **exp** is absent, the RS must rely on a finite cache policy agreed with the AS and not assume tokens remain valid forever. For APIs requiring near-immediate revocation, active results may not be cached or may use a very short TTL.

**Caching active: false** also requires caution: the result could be due to expiration, nonexistence, or the RS not being allowed disclosure. If negative caching is used, it needs a bounded TTL and a cache key reflecting the exact context.

### 7.2. Multi-region and multiple Resource Servers

A request may traverse an API gateway, RS instances, multiple data regions, and AS replicas. Each layer may have different caches or state-propagation mechanisms.

~~~mermaid
flowchart TD
    A["AS ghi nhận thu hồi"] --> B["AS replica / kho trạng thái"]
    B --> C["Gateway cache trạng thái"]
    B --> D["RS A: cache introspection"]
    B --> E["RS B: cache introspection"]
    C --> F["Request qua gateway"]
    D --> G["Quyết định cho phép / từ chối"]
    E --> H["Quyết định cho phép / từ chối"]
~~~

If RS A has just refreshed state while RS B still holds stale cache, the same token may be rejected at RS A yet temporarily accepted at RS B. Thus, when stating a commitment like “revocation within 5 seconds”, the **slowest node** and request path must be considered, not only the AS record update time.

### 7.3. Introspection timeout or temporary AS outage

When introspection cannot verify:

- **Do not assume the token is still valid** simply because the token looks well-formed.
- **Fail closed** is the safe default when no trusted check result is available: the RS declines to process the protected request, often returning **503 Service Unavailable** for dependency failure rather than interpreting it as an invalid token.
- Apply bounded timeouts, bounded retries, backoff, circuit breakers, and AS quality monitoring.
- If the business chooses to accept expired cached data during an AS outage, that is a **security exception** requiring specific evaluation; it must not be called immediate revocation capability.

Locally verified JWTs can keep serving requests when the AS fails, provided the RS still has trusted keys and configuration. Yet it also does not learn of new revocation events without an independent state-update path.

## 8. What if scope, audience, and authorization change?

**Revocation** differs from **insufficient permissions**:

- **scope** is the permission granted to the token, e.g., **orders:read**.
- **audience** identifies the target Resource Server or resource, e.g., **orders-api**.
- **business authorization** decides whether the subject is allowed to view a specific order.

A token may still be **active: true** yet be rejected by the RS for lacking scope, wrong audience, or lacking permission to view the resource. If a user is removed from an admin group, old JWTs may still carry previously granted scopes/roles. With opaque tokens, the AS can change metadata or return active false, though that also **depends on AS design and contract**.

Do not assume that changing a role in the database will automatically alter claims of already-issued JWTs. To reflect permission changes early, it may be necessary to **revoke tokens**, check permissions at the RS against fresh state, shorten TTLs, or use **permission versions**. State checks must be consistent across all relevant APIs.

Example: user-42 has a valid JWT with scope **orders:read** for audience **orders-api**, but tries to access user-99's order. The RS must still check permission on the specific order and can deny without needing the token to be revoked.

## 9. Sample processing flows at the Resource Server

### 9.1. RS with opaque tokens

~~~text
handleOpaqueRequest(request):
    token = extractBearer(request)
    if token missing:
        return 401

    metadata = getValidCachedIntrospection(token) if cache hit else null

    if metadata is null:
        try:
            metadata = introspectWithTrustedAS(token)
            cacheForAtMostApprovedTTL(metadata)
        catch network_or_AS_failure:
            return 503  # không xác minh được: không cấp quyền

    if metadata.active != true:
        return 401

    if not audienceIsAllowed(metadata, "orders-api"):
        return 401

    if not hasScope(metadata, "orders:read"):
        return 403

    if not isOwnerOrAuthorizedUser(metadata.sub, request.orderId):
        return 403

    return processOrderRequest()
~~~

This is **pseudocode describing decision ordering**, not a production implementation. The cache must ensure validity is not extended past **exp** and matches the Resource Server context; an AS may limit introspection info based on the caller. Policies for handling missing fields, issuers, auditing, and error-code mapping must be clearly defined.

### 9.2. RS with JWT and denylist

~~~text
handleJwtRequest(request):
    token = extractBearer(request)
    if token missing:
        return 401

    claims = verifySignatureAndAllowedAlgorithm(token, trustedKeys)
    if claims invalid or badIssuerAudienceOrTime(claims):
        return 401

    if not hasScope(claims, "orders:read"):
        return 403

    try:
        if denylistContains(trustedIssuerAndTokenId(claims)):
            return 401
    catch denylist_unavailable:
        return 503  # chính sách fail-closed khi cần thu hồi sớm

    if not isOwnerOrAuthorizedUser(claims.sub, request.orderId):
        return 403

    return processOrderRequest()
~~~

The RS only looks up **jti** after the JWT has been reliably verified, avoiding reliance on forged claims. For designs not using a denylist, the lookup step may be omitted and the RS accepts the trade-off that issued tokens remain valid until **exp**. Locally cached denylists also need TTL, sync, and failure planning, similar to introspection.

**Note on Bearer:** anyone holding a valid Bearer access token can try using it before being rejected. Sender-constrained tokens (such as mTLS or DPoP when applied properly) reduce the risk of replaying exposed tokens, but do not replace revocation management and access checks.

## 10. Choosing a revocation design based on business requirements

No single token type fits every system. Before choosing, define the **maximum time a token can remain accepted after a revocation decision**, required availability, and API sensitivity.

| Context | Reference design | Question to confirm |
|---|---|---|
| Financial API or high-risk business operation needing fast permission lockdown | Opaque + introspection with very short/no cache; or JWT + strong state check | When AS/state store fails, must all protected requests be rejected? |
| General read API, very high traffic | Short-lived locally verified JWT + refresh token revocation; extra lookup for sensitive actions | Is a revocation window equal to remaining JWT lifetime acceptable? |
| Multiple APIs sharing a login session, needing remote logout | Opaque + centralized state; or JWT with synchronized session id/version | How long does it take for every RS to know the session is invalidated? |
| Multi-region, needing high availability | Short TTL combined with distributed state, monitoring sync latency; optionally classify endpoints | When cross-region network fails, prioritize denying or accepting bounded risk? |
| Must terminate session after token leak or lost device | Revoke token/refresh token, invalidate session, check at RS; optionally use sender constraint | Which already-issued tokens are still usable and on which RSs? |

An example of a testable requirement:

> “After a user selects **Revoke all sessions**, all Resource Servers must reject access tokens bound to revoked sessions within at most 10 seconds, unless the request was authorized prior to the revocation time.”

Such a requirement forces the engineering team to specify sync latency, cache TTL, ordering of in-flight requests, clocks, behavior on state-store failure, and measurement/testing methods. Merely saying “choose opaque because revocation is easy” is not enough to establish this guarantee.

### Implementation example: handling a lost device

Suppose a user loses a phone holding an access token and a refresh token.

1. **Receive request:** The AS identifies the device session and revokes the refresh token, preventing further requests for new access tokens.
2. **Invalidate existing access:** If using opaque, the AS marks the access token/session inactive; if using JWT, the system updates the denylist or session state, or relies on the published short lifetime.
3. **Notify RSs:** Accomplished via introspection, state synchronization, or events, depending on architecture.
4. **Enforce:** The RS rejects revoked tokens or invalid sessions; still checks scope, audience, and data permissions for active tokens.
5. **Verify:** Test old tokens across multiple RSs, multiple regions, before/after cache TTL, during AS failure, and near token expiration.

If the requirement is only “do not let the lost device request new tokens”, revoking the refresh token may suffice. If the requirement is “leaked tokens must stop calling APIs nearly immediately”, the design **must handle already-issued access tokens** at the RS.

## 11. Common thinking errors

| Misconception | Correct understanding |
|---|---|
| “Opaque tokens always revoke instantaneously.” | They reflect changes quickly only when the RS checks fresh state and does not hold stale cache too long. |
| “JWTs can never be revoked.” | JWTs can be rejected early via denylist, session state, introspection, or revocation events. |
| “RFC 7009 returning 200 means all APIs have blocked the token.” | HTTP 200 confirms processing of the revocation request; RS visibility depends on architecture. |
| “Revoking a refresh token immediately invalidates all old access tokens.” | Not guaranteed; depends on AS policy and RS checking mechanisms. |
| “Signed JWTs cannot be abused if stolen.” | Valid Bearer JWTs can be replayed; a signature does not prevent unauthorized use by whoever holds the token. |
| “Deleting the token from local storage is enough for secure logout.” | Copies of the token on other devices may still exist and be accepted. |
| “active true means permission to access all resources.” | The RS must still check scope, audience, and permissions on the actual object. |
| “When AS has a temporary error, RS allows old tokens to preserve uptime.” | This is a risky choice; by default verification failures must be handled safely with clear bounds. |

## 12. Self-check exercises

1. An opaque token has 15 minutes of TTL left and the RS caches introspection for 2 minutes. If the token is revoked one second after a successful cache entry, how long can it continue to be accepted? What factors change that number?
2. A 10-minute JWT is marked revoked at the AS after 3 minutes. The RS only checks the signature, **exp**, **aud**, and **scope**. What happens if the Client keeps sending that JWT?
3. Can a JWT be turned into a token with near-real-time revocation while keeping every offline-verification advantage? Why or why not?
4. Why might revoking a refresh token fail to block current requests using an already-issued access token?
5. In a three-region system, two regions learn a token is revoked while the remaining region loses the sync message. What must be designed and tested to commit to a revocation deadline?
6. A transaction-writing API must reject tokens within 5 seconds of revocation, yet the AS occasionally fails to respond. How do you choose state checking, cache TTL, and error handling?
7. When a user's permission to view orders is removed, why is business authorization checking at the RS still necessary even if the token has not been revoked?

**Remember:** Opaque tokens generally simplify centralized revocation management via **introspection**, whereas locally verified JWTs generally prioritize **speed and Resource Server independence**. Actual revocation capability is determined by the **state-checking mechanism, token lifetime, caching, synchronization, failure policy, and when the RS enforces rejection**. When adding state checks to JWTs, a design can achieve revocation levels similar to opaque tokens, while paying the corresponding operational cost.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
