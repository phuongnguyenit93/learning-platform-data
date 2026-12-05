# Invalidating Suspected Tokens

An access token may **not yet be expired**, still hold sufficient `scope`, and match the right `audience`, yet the system detects signs it is being used by an **unauthorized** party. For instance: an access token appears in public logs; an already-replaced refresh token gets reused; or multiple requests carrying the same DPoP proof hit an API within a short interval. The critical question is not just "are there suspicious signs?", but **when to invalidate the token, where to invalidate it, to what scope, and how to ensure the Resource Server actually rejects it**.

The **"Invalidating Suspected Tokens"** lesson belongs to the **Replay protection** chapter, in the **OAuth 2.0 opaque access token** module. The focus is detecting signs of token exposure or replay, classifying signal confidence, deciding whether to **temporarily block, revoke, or require re-issuance**, coordinating the **Authorization Server (AS)** with **Resource Servers (RS)**, managing **Token Introspection (RFC 7662)**, **Token Revocation (RFC 7009)**, caches, refresh token lifecycles, sender-constrained tokens, and handling incidents across multiple replicas.

**Core point:** Token invalidation is an **authoritative security decision**, not merely deleting a token in the browser, flagging a warning in logs, or returning HTTP 401 once. With opaque tokens, the AS can turn the token into `active: false`; however, an RS using an `active: true` cache may continue accepting the old token until it receives the updated status or is blocked by a trusted internal mechanism.

## 1. What is replay, and what makes a token "suspected"?

In an OAuth context, a **replay attack** is when a party reuses a captured credential or authentication proof to execute requests the issuer did not intend to permit.

However, **the same Bearer access token appearing across multiple requests does NOT itself prove a replay attack**. A normal access token is designed for a legitimate client to use many times within its lifetime:

```text
10:00:00  Browser/BFF gửi token T tới GET /orders
10:00:02  Cùng client gửi token T tới GET /orders/123
10:00:05  Cùng client gửi token T tới GET /profile
```

This can be **legitimate usage** if the token has the right audience, scope, and resource policy. Never revoke a token solely for "seeing the token a second time."

Suspicious signals vary in confidence:

| Signal | Possible meaning | Certainty |
| --- | --- | --- |
| Real access token found in logs or public repositories | Credential exposed; must treat as incident | High once verified to be a real token |
| Replaced refresh token resent after AS recorded rotation | Could be theft-driven reuse, yet also race/network retry | Strong, requires evaluating concurrency and AS policy |
| Same DPoP proof `jti` re-presented outside allowed policy | Proof replay indicator or client bug | Strong once key/context/timestamp verified |
| Token used across disparate networks in a short time | Proxy/VPN, roaming, distributed workload, or theft | Only a heuristic |
| Requests with wrong-audience token or blocked at multiple RSs | Client bug, token scanning, or cross-API replay | Needs further correlation |
| Client uses token after logout or after AS already revoked | Client has stale cache, race, or attacker holds a copy | Needs source assessment |
| Unusual request frequency or sensitive endpoints | Legitimate automation, abuse, or bot | Insufficient conclusion in isolation |
| High-`scope` token used from an unseen environment | Could be valid admin job or incident | Must verify principal and context |

**Suspicion** is a risk assessment; **revocation** is an authorization state change. The two concepts need a clear boundary to avoid accidentally invalidating legitimate users' tokens.

### 1.1. Distinguishing token theft, token replay, and request replay

- **Token theft**: an attacker obtains a Bearer token string, and may or may not have used it yet.
- **Token replay**: a captured token/proof is re-presented without authorization.
- **Request replay**: a business HTTP request is resent; can duplicate operations even with a valid token.
- **Refresh-token reuse**: an already-rotated or invalidated refresh token is used again.
- **DPoP proof replay**: a signed DPoP proof whose `jti`/request context is reused against rules.

An **idempotency key** preventing duplicate business operations **does not replace** access-token validation. Conversely, revoking a token cannot undo a transaction already executed prior to revocation.

## 2. Roles of components in the system

| Component | Primary responsibility | Limits to remember |
| --- | --- | --- |
| **Client / BFF / SPA** | Holds and presents tokens per grant, reacts when tokens are rejected | Does not decide on its own whether a token is revoked at AS |
| **Authorization Server (AS)** | Manages token/grant state, issuance, revocation, introspection | Does not by default know all per-record behaviors at RS |
| **Resource Server (RS)** | Verifies tokens, audience, scope, data permissions, and emits risk signals | Should not trust suspicion signals from unauthenticated requests |
| **API gateway** | Controls ingress, may verify tokens and block per policy | Must prevent bypasses and forged headers |
| **Risk/Detection service** | Correlates signals, applies rules, sends authoritative decisions/events | Heuristics are not cryptographic proof |
| **Token/session store** | Stores active/revoked status, versions, tenants, and grant relationships | Must avoid races and stale replication |
| **Introspection cache** | Reduces RS calls to AS | Cached `active: true` can become stale |
| **Incident response / SOC** | Verifies incidents, decides scope, tracks enforcement effectiveness | Requires auditing, least privilege, and abuse prevention |

A request is allowed only when **all conditions hold**:

```text
ALLOW =
    tokenPresentAndSyntacticallyAcceptable
    AND trustedIntrospection.active === true
    AND expectedAudienceMatchesExactly
    AND requiredScopesAreGranted
    AND tokenTimeAndSenderConstraintsPass
    AND notBlockedByAuthoritativeLocalRevocationPolicy
    AND principalHasPermissionForRequestedResource
```

Even without signs of replay, the RS must still check **owner/tenant/ACL** to prevent Broken Object Level Authorization (BOLA).

## 3. Opaque tokens do not themselves prove who holds the token

An opaque access token might look like:

```text
opq_A7X2d...unstructured-reference...
```

The token has no trusted JWT structure for the RS to inspect `iss`, `aud`, or `exp` on its own. The RS typically uses **OAuth 2.0 Token Introspection (RFC 7662)**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_A7X2d...unstructured-reference...&token_type_hint=access_token
```

Illustrative response:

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

Per RFC 7662, `active` is required in a successful introspection response; metadata like `aud`, `scope`, `exp` are optional per standard yet may be **mandatory per the API's AS–RS contract**. The RS must check schema, trusted AS source, caller authentication, TLS, and API-required conditions.

**`active: true` does not prove the request came from the legitimate client.** With non-sender-constrained Bearer tokens, AS/RS cannot distinguish two parties holding the same token string. Therefore risk signals must be **correlated**, never deduced with certainty from a single event.

### 3.1. Bearer tokens can be replayed even when opaque

**Bearer** is the authorization model for whoever holds the token string. **Opaque** is a format property. A copied opaque token can still be used as Bearer if:

- The token remains `active`.
- The token matches the target API's audience.
- The token holds sufficient scope.
- The attacker bypasses or faces no sender constraint.
- Object protection policies do not block that request.

Never conclude that "hard-to-read claims" equals "hard to use a stolen token."

### 3.2. Opaque vs JWT in detecting invalidation

| Aspect | Opaque access token | Signed JWT access token |
| --- | --- | --- |
| Verifying token info | Lookup AS/introspection or authoritative source | Verify signature, issuer, audience, `exp`, and profile |
| Reflecting revocation | Fresh introspection can return `active: false` | Offline verification does not automatically know revocation |
| Cache issues | Stale `active: true` metadata cache | Cache/denylist/auxiliary state if pre-`exp` revocation is needed |
| Stolen token | Bearer can still be replayed | Bearer JWT can also be replayed |
| Sender constraint | Can use DPoP/mTLS when supported by system | Can use DPoP/mTLS when supported by system |
| Object/tenant checks | Mandatory per policy | Mandatory per policy |

The difference is not that opaque tokens are "unreplayable," but that **the AS can provide updated status via introspection** if the RS does not hold stale caches too long.

## 4. Classifying signals and response levels

Not every anomaly should trigger instant revocation. A system can define **internal response levels**, which are not mandatory OAuth states.

| Level | Illustrative scenario | Suggested response |
| --- | --- | --- |
| **Observe** | IP shifts due to mobile network, no other signals | Controlled logging, rate limit, and monitoring |
| **Medium risk** | Route, traffic pattern, and new device anomalies | Step-up/re-auth when suitable, reduce business privileges, inspect further |
| **High risk** | Token appears in unauthorized data sources or clear replay evidence | Block/revoke token, investigate grant and leak source |
| **Confirmed compromise** | Attacker proven to hold token or related key leaked | Immediate revoke, review RT/grant/session, system-wide invalidation and incident response |

**Do not auto-revoke every token just because IP location changed.** Due to VPNs, NAT, corporate proxies, mobile networks, and multi-region deployments, such heuristics create high false positives. Wrongly locking out many users can also become a DoS vector if attackers deliberately trigger false signals.

### 4.1. Which signal sources are trustworthy?

Prioritize:

1. **AS state**: refresh-token rotation reuse, revoked tokens, grant invalidation.
2. **Authenticated RS/gateway**: observing token fingerprints, audience mismatches, proof replays, requests to sensitive routes.
3. **Verified credential exposure**: token/secret discovered in an unauthorized system.
4. **Behavior analytics**: IP/device/traffic patterns, noisy data needing context evaluation.
5. **Client-reported data**: helpful for alerts yet **must never be used alone** to command revoking someone else's credentials.

Never let an unauthenticated endpoint like `POST /report-suspicious?token=...` become a tool for anyone to invalidate another user's token.

### 4.2. Two state axes: risk and validity

A clear design **separates** two questions:

```text
riskAssessment:
    NORMAL / SUSPECTED / CONFIRMED_COMPROMISE

tokenAuthorizationState:
    ACTIVE / BLOCKED_BY_POLICY / REVOKED / EXPIRED
```

`SUSPECTED` only indicates a signal needing review. If policy chooses **quarantine**, specify clearly whether the backend/AS returns inactive or the RS blocks the token. Putting a "suspicious" label in logs **has no enforcement effect** if the request path does not check it.

## 5. Deciding token invalidation: choosing the right scope

The key question upon detecting suspicion: should you invalidate **one access token**, **the entire refresh-token family**, the **grant**, the **session**, or **all tokens of the client/user**?

| Scope | When to consider? | Trade-off |
| --- | --- | --- |
| **One access token T** | Only T leaked, no evidence of grant/RT compromise | Limits impact, yet valid RT can mint new ATs |
| **Session's access token + refresh token** | Session tokens leaked or session logout/compromise | Blocks current requests and refreshing from that session |
| **Refresh-token family/grant** | Refresh-token reuse/compromise, risk of minting new ATs | Can force user to re-authorize |
| **All sessions of a device** | Lost device or session hijack | Impacts that device, preserves others if policy allows |
| **All user sessions/grants** | Account takeover or broad incident | Major disruption; needs admin authority and accurate subject ID |
| **An OAuth client registration** | Client credentials compromised or client untrusted | Affects all users/flows of that client |
| **A signing/sender key** | JWT/DPoP/mTLS key exposed | Must handle trust/keys, not just one session's token |

**Prefer the smallest scope that still eliminates the risk**. Yet when a refresh token or client credential leaks, revoking only the current AT can be **insufficient** because the attacker can obtain new ATs.

### 5.1. Do not assume identical cascades across all ASs

**RFC 7009** standardizes the revocation endpoint and how to request token revocation. However, impact on **other tokens in the grant** depends on token type and AS policy/capability.

- Revoking an **access token** does not automatically revoke all related refresh tokens.
- Revoking a **refresh token** may invalidate related ATs depending on implementation/policy.
- Revoking a **grant/family** typically requires AS-specific state management; it is not a universal logout-all API across every system.
- When an AS can revoke RTs yet does not support blocking already-issued ATs immediately, document the limitation and use appropriate TTLs/RS measures.

Never claim "everything is safe" solely because a revocation request returned success.

## 6. Flow diagram: detect → decide → invalidate

```mermaid
flowchart TD
    A["RS/AS ghi nhận tín hiệu bất thường"] --> B["Xác thực nguồn tín hiệu và loại credential"]
    B --> C{"Tín hiệu có đáng tin và vượt ngưỡng policy?"}
    C -->|Không| O["Quan sát, rate-limit hoặc đánh giá thêm"]
    C -->|Có| D["Đánh giá phạm vi: AT, RT, grant, session, key"]
    D --> E{"Cần ngăn token ngay?"}
    E -->|Có| F["Áp local deny/quarantine có thẩm quyền"]
    E -->|Không| G["Step-up/review theo policy"]
    F --> H["Ghi revoke state tại AS"]
    G --> H
    H --> I["Phát invalidation có xác thực đến RS/gateway"]
    I --> J["RS từ chối cache active cũ; introspect/kiểm tra state mới"]
    J --> K["Kiểm thử revoke-to-deny, audit và phục hồi client"]
```

This is a **sample workflow**, not a requirement to revoke every suspected token after review. The `Step-up/review` branch only leads to revocation when policy/review decides so. In practice, a token may remain active with reduced privileges or require re-verification; any such behavior must be an **actively enforced policy on the request path**.

### 6.1. "Contain first" principle for severe incidents

With strong evidence, the top priority is **stopping the credential from accessing resources**, then investigating deeper. If log analysis waits minutes while the token still holds read access to sensitive data, the risk can outweigh revocation disruption.

With weak signals, system-wide auto-revocation can create both false positives and a DoS tool. Standardized rules for **severity, confidence, blast radius, rate limits, and approval authority** are needed.

## 7. Revoking access tokens via RFC 7009

A client or AS-authorized component can request token revocation at the **revocation endpoint**, if the AS supports that token type.

Illustrative example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_A7X2d...unstructured-reference...&token_type_hint=access_token
```

Important rules:

1. `token` is a required parameter.
2. `token_type_hint` is an optional hint, **not an authorization proof mechanism**.
3. The endpoint must run over TLS; callers are authenticated/authorized by client type and policy.
4. Never let RSs/clients arbitrarily revoke tokens **outside their authorized scope**.
5. Never put raw tokens into URLs, logs, analytics, tickets, or event buses.
6. Never assume all ASs support access token revocation with identical semantics; verify actual capability.
7. A **security operator/risk service** may use a separate permissioned admin interface, rather than calling RFC 7009 like a normal client.

### 7.1. HTTP 200 response does not state whether the token existed

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Per RFC 7009, an AS can return HTTP 200 whether a token **was revoked** or **was invalid/nonexistent**, reducing token probing. This result **does not prove every Resource Server has received the new status**.

If a token was previously active, the operational goal is that after revocation, fresh policy-compliant introspection calls return **`active: false`**, or an equivalent authoritative mechanism blocks RS acceptance.

### 7.2. Direct invalidation at the AS

In an internal system with a token registry, the AS might have an administrative operation:

```text
revokeToken(tokenId, reason, operationId):
    authorizeOperatorOrRiskService()
    markTokenRevokedAtomically()
    incrementTokenOrGrantSecurityVersion()
    commitAuthoritativeState()
    publishTrustedRevocationEvent()
```

This is **architectural pseudocode**, not an RFC 7009 API. Regardless of implementation, an **authoritative state** is needed, not merely evicting the token from one cache replica.

## 8. How the Resource Server sees an invalidated token

Before revocation, introspection may return:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

After the AS revokes the token, a fresh lookup usually returns:

```json
{
  "active": false
}
```

The RS must require `active` to be **exact boolean `true`** with matching audience/scope evidence. HTTP 200 from introspection **does not mean the token is active**; `active: false` also normally arrives inside HTTP 200.

### 8.1. Audience and scope checks are never skipped

An active token with audience Billing **must not be accepted** at the Orders API. A token with the right audience yet missing `orders.read` cannot read orders. Even a token matching all token attributes cannot read records belonging to another tenant.

```text
tokenActive ?  -> chỉ điều kiện số 1
audienceMatch? -> điều kiện số 2
scopeMatch?    -> điều kiện số 3
objectPolicy?  -> điều kiện số 4
senderProof?   -> nếu profile yêu cầu, điều kiện bổ sung
```

**Invalidating suspected tokens** does not replace ordinary **authorization**. Systems need both.

### 8.2. Introspection errors differ from revoked tokens

| Response / status | Meaning | RS behavior |
| --- | --- | --- |
| HTTP 200, `active: true`, sufficient metadata | Token active per AS | Proceed to audience/scope/permissions |
| HTTP 200, `active: false` | Token inactive | 401/`invalid_token` when appropriate |
| HTTP 200, missing `active` or wrong type | Response violates contract | Do not grant access |
| HTTP 401/403 from introspection endpoint | RS caller unauthenticated/unauthorized or integration error | Do not grant access; handle dependency |
| HTTP 5xx/timeout/TLS failure | No fresh verification result | Use unexpired policy-compliant cache or fail closed |
| Cached active yet authoritative deny has newer version | Token blocked per policy | **Deny takes precedence**, ignore active cache |

If the AS is unavailable without a valid cache and tokens cannot be verified, return **503 Service Unavailable** instead of mislabeling all failures as expired/revoked tokens.

## 9. Caching introspection: the hardest part of token invalidation

The RS can cache introspection results to lower latency and AS load. Yet **`active: true` results can become stale right after AS revocation**.

### 9.1. Replay window while cache has not expired

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker/Client
    participant RS as Resource Server
    participant C as Introspection Cache
    participant AS as Authorization Server
    A->>RS: Request với token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>C: Lưu active=true, TTL 30 giây
    Note over AS: Sự cố được xác nhận; revoke T
    A->>RS: Replay T sau 10 giây
    RS->>C: Cache lookup
    C-->>RS: active=true cũ
    Note over RS: Nếu không invalidation/deny overlay, vẫn có thể nhận T
    AS-->>RS: Revocation event đáng tin
    RS->>C: Invalidate T; ghi deny marker theo version
    A->>RS: Replay T lần nữa
    RS-->>A: 401 - token không được chấp nhận
```

**There is no guarantee** every system has revocation events. Without them, how long a token can still be accepted depends on TTLs, revalidation, and policy.

### 9.2. TTL must be bounded by `exp`

When introspection includes `exp` in Unix seconds:

```text
remaining = max(0, exp - now - clockSkewMargin)
positiveTtl = min(maxConfiguredIntrospectionTtl, remaining)
```

Example:

| Value | Illustrative figure |
| --- | --- |
| Remaining token lifetime per `exp` | 12 seconds |
| Configured max cache TTL | 60 seconds |
| Safety margin | 2 seconds |
| Actual positive cache TTL used | **10 seconds** |

If the AS **does not provide `exp`**, the RS needs an agreed finite TTL per security policy, or skip caching on sensitive endpoints. Never treat "`active: true` without `exp`" as license for infinite caching.

**Note:** Bounding TTL by expiration **does not solve immediate revocation**. A revoke-to-deny SLO additionally requires a fitting TTL or proactive invalidation/revalidation.

### 9.3. "Deny overlay" and safe precedence order

An architectural option is storing a **local deny marker** emitted by an authoritative AS/risk service, independent of the introspection cache.

```text
tokenFingerprint = HMAC(cacheSecret, rawAccessToken)

if authoritativeLocalDenySet.contains(tokenFingerprint):
    return DENY

metadata = trustedIntrospectionCache.get(tokenFingerprint)
if metadata is missing:
    metadata = introspectFromTrustedAS(token)

if metadata.active !== true:
    return DENY

return CONTINUE_AUDIENCE_SCOPE_AND_OBJECT_AUTHORIZATION
```

However, conditions apply:

- Deny markers must come from an **authenticated source**, never trusting requests or events from the Internet.
- Cache keys avoid using raw tokens as display/log names; use HMAC or keyed derived identifiers.
- Token fingerprints are **internal lookup identifiers**, not new credentials usable to call APIs.
- **An older `active: true` introspection result must not delete a newer deny marker**.
- Deny markers may need to survive at least until the token is unusable by expiry/policy, including across restarts.
- If ultra-fast anti-replay is required, the RS must check deny state **before** the allow cache and ensure proper state distribution.

### 9.4. Race between introspection response and revoke event

Example:

```text
T0 RS gửi introspection T tới AS.
T1 AS trả active=true nhưng response đang trên đường mạng.
T2 AS ghi revoke(T) và phát event version=42.
T3 RS nhận event, đặt local deny T tại version=42.
T4 Response introspection active=true từ T1 đến RS.
```

Bug: the stale `active=true` response overwrites the new deny state, "resurrecting" the token.

A safe design needs:

1. Separating **authoritative deny/version** from allow caches.
2. Prioritizing deny when a newer version exists.
3. Placing **tombstones** or version fences so old responses cannot revive tokens.
4. Clarifying semantics when events arrive late, duplicated, or out of order.
5. Re-checking permissions after cache updates on the request path if policy demands.

If the AS provides no token security version, an **absolute-precedence local deny overlay** for decided revocations can still be used. Never invent an inconsistent fake versioning scheme and treat it as a guarantee.

### 9.5. Multi-region and cache context

Across multiple RSs/gateways:

```text
AS --revocation--> Gateway EU
  |--------------> Gateway APAC
  |--------------> Orders RS region 1
  |--------------> Orders RS region 2
```

Clearing just one local cache is insufficient. Determine:

- Does every replica receive/sync events?
- If the event bus disconnects, what TTL caps stale allows?
- Is the cache namespaced by issuer/caller/resource context?
- Which APIs require instant deny and which tolerate bounded lag?
- When a region loses fresh state, should sensitive routes stop granting access?
- During failover, might standby replicas hold stale active caches?

**Never use Orders' introspection result as authorization for Billing**. Even for multi-audience tokens, each RS must check its own route's audience and scope.

## 10. Revoke-to-deny SLO: measuring effectiveness, not just HTTP 200

An important security target is the **latency from authoritative revocation until RSs block the token**.

```text
t_authoritative_revoke = AS commit token T thành revoked
t_effective_deny(rs)   = thời điểm RS thực tế từ chối T

revokeToDenyLatency(rs) =
    t_effective_deny(rs) - t_authoritative_revoke
```

To evaluate the whole system:

```text
globalRevokeToDeny = max(
    revokeToDenyLatency(rs1),
    revokeToDenyLatency(rs2),
    ...,
    revokeToDenyLatency(rsN)
)
```

These formulas are an **observability model**, not standard OAuth metrics. If a system promises "blocked within 5 seconds" while an RS holds an active cache for 30 seconds without invalidation, the architecture **fails to meet it**.

### 10.1. Defining concrete guarantees

An operational document can define:

| Protection level | Reference mechanism | Limits to disclose |
| --- | --- | --- |
| Standard | Finite introspection cache TTL | Delayed revocation visibility up to one TTL window |
| Sensitive | Revalidate before critical operations or short TTL | Increases AS dependency and latency |
| Token leak incident | Push invalidation + deny overlay | Requires explicit event delivery/replica health |
| Unverifiable | Fail closed, never use expired cache | Can reduce availability |
| Sender-constrained token | mTLS/DPoP proof + token validation | Reduces replay outside key holder, does not eliminate all risk |

Trade-offs should be **formally documented** instead of making unsubstantiated claims that "opaque tokens allow instant revocation."

## 11. Refresh-token reuse: strong evidence yet races must be avoided

Refresh token rotation may operate as:

```text
AS cấp RT1 cho phiên S.
Client gửi RT1 hợp lệ.
AS cấp RT2 và vô hiệu hóa RT1.

Một yêu cầu khác gửi RT1:
    -> RT1 đã dùng.
    -> AS phát hiện reuse theo cơ chế triển khai.
```

**RFC 9700 — OAuth 2.0 Security Best Current Practice** specifies appropriate replay protections for public client refresh tokens, such as sender-constrained refresh tokens or refresh token rotation.

Yet reusing RT1 **could** result from:

- An attacker stealing RT1.
- Two browser tabs refreshing simultaneously.
- Two uncoordinated BFF replicas.
- Client retrying after a lost AS response.
- A job or older service version keeping RT1 cached.
- Rotation implementation bug or non-atomic token-store update.

The AS cannot necessarily distinguish an attacker from the client purely from observing reuse. Thus it may need to **revoke the token family/grant, require re-authorization, and log investigation signals**, rather than claiming it identified the attacker.

### 11.1. What should be invalidated upon reuse detection?

A conservative policy may:

1. Mark the associated refresh-token family/grant **compromised** or invalidate per AS.
2. Refuse further refreshes with the current RT.
3. Consider revoking **access tokens issued from that grant** or requiring them rejected per policy.
4. Send notifications and require user re-authentication/re-authorization when needed.
5. Investigate legitimate races to cut false positives in subsequent releases.

**Never assume** every AS auto-revokes all access tokens on RT reuse; test actual behavior.

### 11.2. Single-flight and CAS to avoid self-inflicted alerts

```text
function obtainToken(sessionId):
    entry = tokenStore.read(sessionId)

    if entry.accessTokenStillUsable():
        return entry.accessToken

    acquireDistributedLease(sessionId)
    try:
        latest = tokenStore.read(sessionId)
        if latest.accessTokenStillUsable():
            return latest.accessToken

        result = AS.refresh(latest.refreshToken)

        success = tokenStore.compareAndSwap(
            sessionId,
            expectedVersion = latest.version,
            newAccessToken = result.accessToken,
            newRefreshToken = result.rotatedRefreshToken
        )

        if !success:
            triggerSafeReconciliation()
            return DO_NOT_REUSE_OLD_REFRESH_TOKEN

        return result.accessToken
    finally:
        releaseOwnedLease(sessionId)
```

This is **illustrative pseudocode**. In multi-replica systems, fenced leases, transactions/atomic updates, timeouts, and handling cases where the AS processed the refresh yet the client missed the response are required.

Client races do not justify disabling reuse detection to "improve UX." Fix concurrency and choose intentional replay policies.

## 12. DPoP proof replay differs from Bearer token reuse

**DPoP (RFC 9449)** creates signed proofs showing the client holds the key bound to a token. Proofs usually bind the request via attributes such as `htm`, `htu`, `iat`, `jti`, plus the access token hash `ath` when sent to an RS per spec.

Illustrative DPoP proof payload example:

```json
{
  "htm": "GET",
  "htu": "https://api.orders.example/v1/orders/ord-123",
  "iat": 1893455700,
  "jti": "proof-random-4a8f...",
  "ath": "BASE64URL-SHA256-ACCESS-TOKEN"
}
```

With DPoP, **repeating a proof `jti` outside allowed windows/policies** can be a clearer replay signal than seeing the same access token across multiple requests. Yet the system must verify **proof signature, key, method, URL, timestamp, nonce (if used), access-token hash, and token binding** per RFC and profile, not merely read the `jti` string.

### 12.1. Protecting proof replay

- Cache seen proof `jti` values under **the right key/endpoint/issuer context**, with TTL bounded by how long proofs are accepted.
- Reject duplicate proofs per policy; the cache must be coordinated across replicas if distributed anti-replay is required.
- Use DPoP nonces when required by AS/RS to support freshness and curb replay risk.
- Never treat a self-asserted `jti` from unverified JSON as a trusted identifier.
- A duplicate proof can stem from a buggy client; distinguish **rejecting a proof** from **auto-revoking the entire grant** by signal strength.

### 12.2. Sender constraints do not eliminate compromise

DPoP/mTLS reduces an attacker stealing only the token string and replaying elsewhere, yet cannot prevent all cases:

- Attacker steals the **private key/certificate** or access to use the key.
- XSS in an SPA can call APIs or invoke the runtime's Web Crypto key.
- Server/proxy misconfigures sender binding.
- Gateway forwards tokens while dropping proofs/verified identities.

When a key is suspected exposed, you may need to **rotate keys, revoke tokens bound to the old key, and issue new tokens**. Simply loading a new key into the client does not make old tokens inactive at the AS.

## 13. mTLS certificate-bound tokens and invalidation

With **RFC 8705**, an access token can be bound to a client certificate. The RS must verify TLS/certificate binding evidence per architecture.

Scenario:

```text
Token T được AS cấp, bind với certificate A.
Client gửi T cùng certificate A -> có thể được nhận nếu đủ policy.
Attacker chỉ lấy chuỗi T, không có private key A -> bị RS từ chối.
Attacker lấy cả private key A -> rủi ro replay vẫn tồn tại.
```

When private key A leaks:

1. Revoke token T/associated grant per AS policy.
2. Block certificate A at the trust layer per policy.
3. Issue certificate/key B from trusted infrastructure.
4. Issue **new tokens bound to B** if still authorized.
5. Monitor all RSs rejecting T/cert A per security goals.

Never treat "changed the client certificate" as enough to block a still-active token bound to A.

## 14. Token replay across multiple audiences and API gateways

An access token may have:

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

If this token leaks, it can be tried at **both** Resource Servers if there is no sender constraint. Thus a revocation event must take effect across **every API within the token's scope**, not just the first API that flagged suspicion.

### 14.1. When a gateway verifies tokens on behalf of backends

A valid design may have:

- Gateway introspects the opaque token.
- Gateway checks the route's expected audience and scope.
- Gateway applies local deny overlays.
- Gateway passes identity context over an authenticated backend channel.

Backends must **block direct calls bypassing the gateway** or verify credentials themselves. Never trust client-asserted headers like:

```http
X-Verified-Subject: admin
X-Token-Active: true
X-Scopes: orders.read
```

These strings have no authenticity merely because their names look verified.

### 14.2. Token forwarding and service-to-service replay

Having multiple audiences does not give backend A free rein to forward a client's token to B. **Delegation** must follow trust/authorization policies, sender constraints, and audits. When appropriate, **OAuth 2.0 Token Exchange (RFC 8693)** can let the AS issue a new token for the target audience and narrower scope.

If the source token is suspected exposed, verify whether **exchanged tokens** are revoked by the AS alongside the source/grant. Never assume revoking one token auto-invalidates all descendant tokens unless the AS supports tested cascade policies.

## 15. Designing admin APIs to invalidate suspected tokens

A system may have an internal **security action service** receiving verified events and executing decisions.

Example **internal request, not an OAuth standard**:

```http
POST /internal/security/token-actions HTTP/1.1
Host: security-control.internal
Authorization: Bearer <authorized-security-service-token>
Content-Type: application/json

{
  "action": "REVOKE_ACCESS_TOKEN",
  "tokenFingerprint": "hmac-sha256:fp_4f1c...",
  "reasonCode": "VERIFIED_CREDENTIAL_EXPOSURE",
  "operationId": "incident-2026-0042",
  "scope": "ONE_ACCESS_TOKEN"
}
```

**Never revoke using only a fingerprint unless the AS has a trusted mapping to token IDs**. An RS fingerprint and AS fingerprint might use different secrets. A registry/secure lookup is needed, preventing callers from swapping fields to target another party's tokens.

### 15.1. Permissions to call security actions

- Only **risk services/operators** with appropriate roles authenticated by strong credentials may call.
- Separate **propose**, **approve**, and **execute** privileges when blast radius is large.
- Check **tenant/client/resource ownership** to prevent cross-organization revocations.
- Use operation IDs/idempotency keys, auditing who/where/why.
- Apply rate limits and anomaly detection to the control API itself.
- Avoid passing raw Bearer tokens in queries; if passing a token is mandatory, protect the channel, storage retention, and logs.
- Never let untrusted clients set `reasonCode=CONFIRMED_COMPROMISE` to skip review.

### 15.2. Do not let the detection system become a DoS tool

A detector relying only on "new IP" can be triggered by an attacker testing a token or sending forged requests. If the detector auto-locks all sessions, attackers can trigger widespread outages.

Designs should combine:

1. **Strong signals** from the AS and verified evidence.
2. **Thresholds/context** for weak heuristics.
3. **Limiting impact scope** to one token, session, or client before expanding.
4. **Human review** or extra approvals for high-blast-radius actions.
5. **Separating immediate request blocking from full-grant revocation**.
6. **Safe recovery mechanisms** on false positives without re-enabling exposed credentials.

## 16. State machine: active, suspected, blocked, revoked

A reference business state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: AS phát hành token
    ACTIVE --> SUSPECTED: Tín hiệu cần xem xét
    SUSPECTED --> ACTIVE: Đánh giá sai, chưa revoke
    SUSPECTED --> BLOCKED: Policy tạm chặn có thẩm quyền
    ACTIVE --> BLOCKED: Compromise nghiêm trọng
    BLOCKED --> REVOKED: AS ghi revoke state
    ACTIVE --> REVOKED: Chủ động revoke/logout
    SUSPECTED --> REVOKED: Quyết định revoke trực tiếp
    ACTIVE --> EXPIRED: Đến hạn
    SUSPECTED --> EXPIRED: Đến hạn
    BLOCKED --> EXPIRED: Đến hạn
    REVOKED --> [*]
    EXPIRED --> [*]
```

**This is an internal state machine**, not RFC 7662 `active` values. If a token is marked `SUSPECTED` without being blocked, the AS may still return `active: true` per policy. If the state is `BLOCKED`, the design must ensure the RS actually rejects via introspection or deny overlay; never just record a label and keep returning ALLOW.

### 16.1. Never resurrect a revoked token

A false-positive incident can be remediated by **issuing a new access token** after re-verifying the user/client and grant. Avoid "re-enabling" the old revoked token, because:

- An attacker might still hold that token string.
- Replicas/caches may already have synced the revoked state.
- Restoring old tokens scrambles state versions and audits.
- An exposed token does not become safe merely because a detector later lowered its risk level.

If `SUSPECTED` was only an unrevoked label, the label can be cleared after review; that is completely different from reactivating a `REVOKED` token.

## 17. Pseudocode for handling a suspected exposed token

This example illustrates **AS + risk service** and **RS** following separation of privileges:

```text
function processSuspicion(event):
    assert verifyEventSourceAndIntegrity(event)
    assert event.hasTrustedTokenReferenceOrMapping()
    assert authorizedToEvaluate(event.issuer, event.tenant, event.clientId)

    evidence = riskEngine.correlate(event)
    action = policy.decide(
        confidence = evidence.confidence,
        severity = evidence.severity,
        blastRadius = evidence.estimatedBlastRadius
    )

    if action == OBSERVE:
        audit.recordMetadataOnly(event, action)
        return

    if action == STEP_UP_OR_REVIEW:
        applyApprovedActionOnlyToAffectedSession(event)
        audit.recordMetadataOnly(event, action)
        return

    if action == BLOCK_OR_REVOKE:
        tokenRecord = authoritativeTokenStore.lookupSecurely(event.tokenRef)
        if tokenRecord is absent:
            return SAFE_NOT_FOUND_WITH_AUDIT

        authorizeScopeOfRevocation(tokenRecord, action)

        // Chặn quyền bằng trạng thái có thẩm quyền, không chỉ log.
        result = authoritativeTokenStore.atomicallyBlockOrRevoke(
            tokenRecord.id,
            expectedStateOrVersion = tokenRecord.version,
            operationId = event.operationId
        )

        if result alreadyRevoked:
            return IDEMPOTENT_SUCCESS

        publishAuthenticatedRevocationEvent(
            tokenRef = tokenRecord.internalId,
            stateVersion = result.version,
            context = tokenRecord.issuerAndResourceScope
        )

        if policy.requiresGrantOrRefreshFamilyRevoke:
            revokeRelatedGrantAndRefreshFamilyUnderASPolicy(tokenRecord)

        audit.recordMetadataOnly(event, action)
        scheduleRevokeToDenyVerification(tokenRecord.id)
```

**Pseudocode is not a standard RFC API**. State operations need transactions, access controls, idempotency, retries, AS replica sync, and blast-radius bounding policies. Never trust fields in `event` if the event source is unauthenticated.

### 17.1. Pipeline at the Resource Server

```text
function handleProtectedRequest(request, route):
    token = extractExactlyOneBearerToken(request)
    if token absentOrMalformed:
        return 401 with Bearer challenge

    fingerprint = HMAC(localFingerprintKey, token)

    if trustedLocalDenyOverlay.contains(fingerprint):
        return 401

    metadata = introspectOrReadTrustedUnexpiredCache(
        token,
        configuredIssuerAndCallerContext
    )

    if metadata unavailable:
        return 503 or policyDefinedDependencyFailure

    if metadata.active is not exactly boolean true:
        return 401

    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401

    if !scopeSetContainsRequiredAction(metadata.scope, route.requiredScope):
        return 403 insufficient_scope

    if !timeAndSenderProofValid(metadata, request):
        return 401

    // Deny có thể đến trong lúc introspect; kiểm tra lại nếu cần.
    if trustedLocalDenyOverlay.contains(fingerprint):
        return 401

    principal = buildPrincipalFromVerifiedMetadata(metadata)
    if !resourcePolicy.permits(principal, request.resource):
        return 403 or 404 by concealment policy

    return processAuthorizedRequest(request, principal)
```

The correctness of "rechecking deny" depends on state consistency guarantees. For long or sensitive operations, rechecking at commit time may be required per policy. **There is no way to retroactively cancel an operation already executed prior to revocation** simply by changing token state.

## 18. Race conditions and event ordering

Three notable races:

### 18.1. Stale introspection response arrives after revoke

```text
RS gọi introspection -> AS đọc active=true.
AS revoke token và phát event.
RS nhận event, đặt deny.
Response introspection cũ đến: active=true.
```

Solution: **deny markers/tombstones take precedence**; old active responses do not overwrite revoked state. Monotonically increasing versions can be used if the architecture supports them.

### 18.2. Refresh token used during revocation

```text
Risk service quyết định revoke grant G.
Client gửi RT1 gần đồng thời.
AS cấp AT2/RT2 trước khi state revoke G được commit.
```

Requires **grant-level fencing**, transactions, or reconciliation ensuring tokens minted during the race are also handled per policy. Do not just revoke AT1 and assume G is terminated.

### 18.3. Revoke events resent or arriving out of order

```text
event v42: token REVOKED
event v41: token ACTIVE (đến trễ)
```

Do not let v41 erase v42's state. Event consumers must be **idempotent** and preserve **state precedence ordering**. A revoked token must never be "unrevoked" because of an old event or cache revival.

### 18.4. Meaningful race testing

Use controlled delays at AS, queues, and caches:

- Delay the `active` introspection response on the network.
- Commit revocation and emit the event.
- Deliver the stale `active` response afterward.
- Call the RS across all replicas.
- Verify **no replica returns ALLOW past the defined guarantee point**.

This test is far more valuable than calling revoke and rechecking a single cacheless instance.

## 19. Audit and privacy design when investigating suspected tokens

A replay detection system needs enough data to correlate events, yet must not turn logs into a **Bearer token distribution center**.

### 19.1. What should be logged?

- Verified **issuer**, client ID, and resource/audience.
- **Safe token fingerprint**: HMAC with internally managed key, not the raw token.
- Timestamp, request ID, endpoint category, scrubbed 401/403/200 outcomes.
- Signal type: `REFRESH_REUSE`, `DPOP_PROOF_REPLAY`, `VERIFIED_EXPOSURE`, `AUDIENCE_MISMATCH`.
- Confidence/severity, policy version, and human/automation decision maker.
- Operation ID, token/grant state version, revoke commit timestamp, and event propagation.
- Revoke-to-deny results by RS/region.
- Network/device data only as **necessary and within retention limits** per privacy policy.

### 19.2. What should not be logged?

- Raw `Authorization: Bearer ...`.
- Raw access tokens or refresh tokens in error bodies, event buses, and dashboards.
- Client secrets, DPoP/mTLS/JWT private keys.
- Copies of request bodies containing personal data when unneeded for investigation.
- URL queries containing tokens or sensitive auth parameters.
- Fingerprints usable as credentials if an API accidentally accepts them.

### 19.3. Limiting false positives and protecting users

- IPs can represent NAT/VPN; "country change" does not itself confirm theft.
- Many legitimate requests with the same token are normal for Bearer ATs.
- Provide re-verification, safe notifications, and fresh token issuance after step-up.
- For broad revocations, require review/approval scaled to blast radius.
- Never reveal details of another user's tokens to unauthorized clients.
- Store evidence in permissioned systems with proper retention and deletion workflows.

## 20. HTTP responses when a token is invalidated

The **RS** should return error codes helping clients react properly without leaking sensitive investigation causes.

| Scenario | Typically appropriate response | Notes |
| --- | --- | --- |
| Token revoked or introspection `active: false` | `401 Unauthorized`, `invalid_token` when appropriate | No need to say "attacker from IP X" |
| Token blocked by authoritative deny policy | Usually 401 per invalid-token contract | Avoid exposing sensitive risk scores |
| Token active yet missing scope | `403 Forbidden`, `insufficient_scope` | Refreshing with same scope does not grant new permissions |
| Token active and sufficient scope yet missing object permission | `403` or `404` per policy | Prevent BOLA and resource disclosure |
| Wrong-audience token | Usually 401 as invalid token for the API | Prevent cross-API replay |
| AS introspection failure, no trusted cache | `503 Service Unavailable` when appropriate | Never fail open |
| Public endpoint not requiring tokens | Per public route policy | Do not misapply credential guards on public endpoints |

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

When missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Never push clients into infinite refreshes on RS 401s**; if the grant/refresh token was also revoked, clients must prompt re-login/re-authorization per policy. Never use HTTP 503 as proof an access token was compromised: it may be a dependency failure.

## 21. Scenario 1: Bearer token appears in logs

A security team discovers a string matching access token format inside logs accessible outside authorized boundaries.

### Reference handling procedure

1. **Verify the signal** safely, avoiding spreading the raw token further through search tools or tickets.
2. **Identify the token record** via permissioned lookup channels and fingerprints/secure lookup.
3. **Contain:** issuer, client, token/grant, audience, scope, expiration, session links.
4. If the token is real and still valid, **revoke the AT immediately** per risk policy.
5. If an attacker could also hold the **refresh token/client credential**, expand scope to RT/grant and appropriate credential rotation.
6. **Push invalidation** to relevant RSs, address stale caches, and measure revoke-to-deny.
7. **Find the leak source**: reverse proxies, exception handlers, tracing, analytics, copy/paste, CI artifacts.
8. **Reissue credentials/tokens** via trusted flows for legitimate users/clients.
9. **Keep safe audits**, reviewing requests executed before the token was blocked.

Do not wait for expiration just because only 2 minutes remain if the permission scope is sensitive. And never paste the full token string into logs during investigation.

## 22. Scenario 2: two regions still see the token after logout

An app uses opaque tokens at Orders and Inventory, deployed across two regions:

```text
10:00:00 AS revoke token T sau logout.
10:00:01 Gateway EU nhận invalidation.
10:00:02 EU trả 401 cho T.
10:00:04 APAC chưa nhận invalidation, còn cache active tới 10:00:30.
10:00:10 T vẫn gọi Inventory ở APAC thành công nếu không có guard bổ sung.
```

This is an example of a **revoke propagation gap**.

Remediation:

- Measure **every region** instead of probing only one endpoint.
- Keep cache TTLs lower than revocation targets or have authenticated event/invalidation mechanisms.
- When a region disconnects from the revocation control plane, have a policy switching to direct verification or **failing closed** for sensitive actions.
- If using multi-audience tokens, ensure all applicable RSs receive status updates.
- Never restore `active: true` from old caches once local deny has taken effect.

**UI logout success and revoke HTTP 200 are not enough to declare T globally rejected.**

## 23. Scenario 3: DPoP proof replayed while token isn't certainly exposed

The RS receives two requests with **the same proof `jti`** in a context where policy requires each proof to be unique.

What the RS should do:

1. Verify proof signature and token binding per RFC 9449.
2. Check `htu`, `htm`, `iat`, `ath`, nonce if any, and freshness.
3. Reject duplicate proofs when policy is violated.
4. Emit a trusted **proof replay** signal; correlate with client version, network, and other errors.
5. Only revoke the entire token/grant if risk level/policy demands; do not equate client retry bugs with certain compromise.
6. Check proof replay caches across multiple RS replicas so attackers cannot route around via another node.

An ordinary Bearer access token repeated across multiple requests **does not** equate to a DPoP proof repeating `jti`.

## 24. Scenario 4: refresh token reused due to a race

A BFF has two replicas lacking distributed coordination:

```text
Replica A đọc RT1, gọi refresh.
Replica B cũng đọc RT1, gọi refresh.
AS xử lý A, cấp RT2; RT1 hết hiệu lực.
AS nhận B với RT1 -> reuse detected.
```

The AS may apply token family revocation policy because it cannot reliably tell an attacker from a buggy client.

Prevention:

- Distributed single-flight refresh.
- Token-store versioning, compare-and-swap, lease fencing.
- Atomic update of new access/refresh tokens.
- Never retry the same RT after timeout without handling uncertain state.
- Multi-replica/multi-tab testing so self-inflicted alarms are avoided.
- Treat reuse at the AS as a serious security event, **never disabling detection unconditionally**.

## 25. Test matrix for invalidating suspected tokens

| Test case | Expected result |
| --- | --- |
| One Bearer AT appears multiple times on valid requests | **Not** treated as replay and revoked automatically |
| Real token verified leaked in public logs | Triggers incident policy, revoked/blocked appropriately |
| Suspicious event from unauthenticated source | Cannot drive revocation |
| New IP yet normal behavior | Not auto-revoked from isolated heuristic |
| Multiple weak signals correlate to high level | Risk engine applies policy with audit and scoped impact |
| Token active yet wrong audience | RS rejects even without suspicion |
| Token active, right audience, yet missing scope | 403 insufficient scope |
| Token active/right scope yet different tenant | Object access rejected |
| AS revokes access token T | Fresh introspection returns inactive per policy |
| RFC 7009 revokes nonexistent token | Endpoint does not leak token existence |
| RFC 7009 returns HTTP 200 | Do not automatically conclude every RS denies |
| AS only supports revoking RT, not AT directly | System documents limit and compensating controls |
| Revoke AT while RT remains valid | Detects re-issuance risk; policy handles RT |
| Revoke RT/grant while old AT still active per AS | Do not assume cascade, verify at RS |
| Duplicate revocation event | Idempotent, causes no corrupt state |
| Revocation event arrives out of order | Stale event does not resurrect token |
| Stale active introspection response arrives after deny event | Deny overlay wins, RS rejects |
| RS caches active 60s, token has 10s `exp` left | Cache does not outlive token expiration |
| Token revoked while active cache exists | Measure revoke-to-deny SLO |
| EU gateway receives revoke, APAC does not yet | Test catches propagation gap |
| Region disconnects from control plane | Applies fail-closed/revalidation per route policy |
| AS introspection HTTP 200, `active: false` | Rejected |
| AS introspection HTTP 200, `active: "false"` | Do not coerce into valid boolean |
| AS timeout and no valid cache | Do not grant access; dependency error |
| AS timeout while unexpired cache exists for right caller context | Used only per policy, still checks aud/scope |
| Token locally denied while AS cache returns stale active | Authoritative deny still takes precedence |
| Token revoked then detector lowers suspicion | Does not auto-reactivate old credential |
| Refresh token RT1 rotated to RT2, RT1 reused | AS applies reuse policy and evaluates family/grant |
| Two BFF replicas refresh RT1 concurrently | Test catches race; coordination stops recurrence |
| Refresh response lost after AS processed | Client does not retry old RT infinitely |
| Same DPoP proof `jti` replayed | RS rejects duplicate proof per RFC/profile |
| Same access token with distinct valid DPoP proofs | Does not confuse token reuse with proof replay |
| DPoP proof has wrong `ath` | Sender binding rejected |
| DPoP proof wrong `htu`/`htm` | Rejected |
| DPoP-bound token missing proof | Rejected despite active token |
| mTLS-bound token missing matching cert/key | Rejected |
| Sender private key exposed | Rotate/revoke binding/tokens per incident policy |
| Multi-audience token revoked | All relevant audiences/RSs enforce state |
| Gateway sends identity headers while backend called directly | Backend blocks spoofing/bypass |
| Regular user calls security-action API to revoke another's token | Rejected |
| Risk event contains raw access token in audit log | Security test catches and eliminates |
| AS returns inactive, frontend refreshes in loop | Client bounds retries, handles re-auth |
| Payment request committed before revoke | Never claims "revoke rolled back"; separate business handling |
| New token issued while grant is revoking | Fencing/reconciliation handles issuance race |
| Revocation request retried after timeout | Idempotent/bounded, logs no credentials |
| New token issued for user after false positive | Requires appropriate authentication; never re-enables revoked token |

Tests should run against **live requests through each gateway/Resource Server**, using fake clocks, AS timeouts, cache TTLs, delayed/reordered events, multiple replicas, sender-constrained tokens, and concurrent refresh workloads. Checking status only in the AS database does not prove the token is blocked on the API path.

## 26. Operations, metrics, and alerting

Metrics to track:

- **Suspicious event counts** by type and confidence level.
- **Blocked/revoked token counts** safely aggregated by issuer, client, tenant, and policy reason.
- **False-positive rate** and review outcomes, preventing mass mistaken lockouts.
- **Revoke-to-deny latency** by RS/region at p95/p99 or per published SLO.
- **Cache hit/miss ratio**, invalidated active cache entries, and dropped stale introspection responses.
- **Refresh-token reuse detections** distinguished from concurrency faults.
- **DPoP proof replay/nonce errors** and sender-binding failures.
- **Post-revoke presented tokens** tracked via safe fingerprints.
- **AS/introspection 401/403/5xx**, separating caller auth from inactive tokens.
- **Pending revocation tasks**, dead-letter/retry backlogs, and propagation lag.
- **Client token issuance after session/grant fencing** to spot races.
- **APIs/regions missing revocation SLO**, especially after failover.

### 26.1. Alert fatigue and privacy

No need to page on-call for every user IP change or refresh token timeout. Classify by severity, correlation, and blast radius. Network/device data should be stored within purpose, time, and access bounds. **Security auditing is not an excuse to log raw access tokens**.

## 27. Checklist for designing suspected token invalidation

1. **Define replay per credential type:** Bearer AT reuse is normal; RT reuse, DPoP proof replay, and token theft are distinct scenarios.
2. **Verify signal sources:** never let untrusted requests/events directly drive revocation.
3. **Classify confidence and severity:** weak heuristics need correlation/review, avoiding false-positive DoS.
4. **Select revocation scope:** AT, RT family, grant, session, client credential, or key, matching compromise scope.
5. **Maintain authoritative state at AS:** `active: false` after revocation on fresh policy-compliant introspection.
6. **Follow RFC 7009 accurately** when applicable: caller authentication, HTTPS, `token`, and `token_type_hint`; do not guess cascades.
7. **Sync revocations to RS/gateway:** finite TTL, reliable invalidation, deny overlay if fast blocking is needed.
8. **Prioritize deny over cached allow:** newer versioned events/tombstones cannot be overwritten by stale introspection responses.
9. **Ensure caches never exceed `exp`:** apply token expiry and revoke-to-deny SLO targets.
10. **Fail closed when evidence is missing:** AS, cache, or risk-state dependency failures must never default to ALLOW.
11. **Remember audience, scope, and object authorization:** an active token does not automatically grant access.
12. **Protect refresh-token rotation:** single-flight, distributed CAS/fencing, reuse handling, and atomic token stores.
13. **Support sender-constrained tokens:** DPoP proof validation/replay cache and mTLS certificate binding where applicable.
14. **Prevent gateway bypasses:** trust context only from authenticated components, never client-asserted browser headers.
15. **Restrict security-action API permissions:** enforce tenant/client authorization, audit operation IDs, and rate limit.
16. **Never resurrect revoked credentials:** issue new tokens via trusted flows after safety review.
17. **Handle already-executed requests:** revocation does not roll back transactions; maintain idempotency and separate business handling.
18. **Protect logs and telemetry:** use safely derived fingerprints; never log Bearer/refresh tokens.
19. **Test races and propagation:** multi-region, delayed events, stale caches, AS outages, token issuance races.
20. **Measure real effectiveness:** revoke-to-deny at critical RSs instead of relying solely on HTTP 200 from the revocation endpoint.

**Conclusion:** **Invalidating suspected tokens** is a multi-layered operation: **detecting trusted signals**, **assessing risk**, **choosing blocking/revocation scope**, **updating authoritative state at the Authorization Server**, and **ensuring Resource Servers do not keep accepting the token via caches or bypass paths**. With opaque tokens, introspection is a vital mechanism for RSs to observe `active: false`, yet opaque tokens themselves **do not stop a Bearer string from being replayed**. Refresh-token rotation, DPoP/mTLS, cache invalidation, session fencing, and resource permission checks must be designed cohesively so suspected tokens cannot keep granting out-of-policy access, while avoiding mass lockouts of legitimate users.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access/refresh tokens, clients, and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting Bearer tokens and `invalid_token`, `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint, caller auth, and responses.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`, and opaque token status.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** target audience/resource of access tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation models, audience, and issuing new tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof `jti`, `htm`, `htu`, `ath`, and sender constraints.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting refresh tokens, handling replay, and OAuth Security BCP recommendations.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** per-resource authorization.
- **OWASP Logging Cheat Sheet:** avoiding writing credentials and sensitive data to logs.
