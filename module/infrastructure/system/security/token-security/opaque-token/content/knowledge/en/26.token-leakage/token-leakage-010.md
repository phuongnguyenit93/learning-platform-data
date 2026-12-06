# Leakage Incident Response

An **opaque access token** written to logs, a **refresh token** committed to a public repository, or an `Authorization` header mistakenly sent to an analytics system: these are **credential leakage incidents**, not merely technical data exposure bugs. If the token uses the **Bearer** scheme, anyone holding a copy of the token string can attempt to access Resource Servers (RS) within the permissions and lifetime where the token remains valid. **Opaque** only means the RS cannot read claims from the string itself; **it does not render a copied token useless**.

The lesson **"Leakage Incident Response"** belongs to the **Token leakage** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The material presents the workflow **detect → verify → triage scope → contain → revoke → verify RS denial → investigate → recover → prevent**, grounded in OAuth 2.0 mechanisms, **Token Revocation RFC 7009**, and **Token Introspection RFC 7662**. It also addresses scope, audience, expiration, refresh-token rotation, caching, fail-closed behavior, BFF/SPA, DPoP/mTLS, and multi-replica coordination.

> **Most important principle:** Do not end the response merely because the token was deleted from the leak site or the revocation endpoint returned HTTP 200. You must know **which tokens/grants were invalidated at the Authorization Server (AS)**, **whether new tokens could still be minted**, and **whether relevant Resource Servers actually reject old credentials**.

## 1. How does token leakage differ from token compromise/abuse?

**Token leakage** means a credential appeared to people or systems **not authorized to access it**. **Compromise** may include attackers obtaining and using the credential. Leakage does not prove active use; conversely, seeing no strange requests **does not prove the token was never abused**.

| Leak location | Example cause | Risk |
| --- | --- | --- |
| **API gateway logs** | Printing raw `Authorization: Bearer ...` | Log readers can extract tokens |
| **URL / query string** | `?access_token=...` | Enters browser history, proxy logs, analytics, referrers depending on context |
| **Browser storage** | XSS/dependencies/extensions reading tokens | Copying or using AT/RT |
| **Backend APM/tracing** | Instrumentation capturing HTTP headers/bodies | Tokens traverse multiple auxiliary systems |
| **Git repositories** | Committing configs or sample requests holding real tokens | Tokens forked, cloned, cached |
| **CI/CD pipelines** | Debug commands printing secrets or saving artifacts | Tokens readable by multiple jobs/personas |
| **Tickets/chat/screenshots** | Copy-pasting curl or browser DevTools | Tokens enter channels lacking commensurate protection |
| **Token stores/caches/backups** | Overly broad ACLs, unencrypted dumps | Multiple tokens exposed simultaneously |
| **BFF open proxy / SSRF** | BFF attaches tokens to caller-chosen URLs | Tokens sent to attacker domains |
| **Network misconfiguration** | TLS disabled or credentials redirected to wrong host | Tokens read or forwarded unintentionally |

### 1.1. An opaque token is still a credential

Example opaque string:

```text
opq_7Dk2...opaque-example-value...
```

The RS usually cannot decode scope, subject, or expiration itself. It must call the AS or consult a trusted state source. Yet an attacker holding the token string can present:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7Dk2...opaque-example-value...
```

If the token is still active, matches audience, holds required scope, and has no extra presenter binding, the RS **can accept the request** when the attacker holds/uses that string. Therefore, opaque Bearer tokens must not be logged just because humans "cannot read the payload".

### 1.2. Classifying the exposed credential type

| Credential | Primary risk | Actions to consider |
| --- | --- | --- |
| **Access token (AT)** | API access while token remains valid | Revoke AT, ensure RS denies |
| **Refresh token (RT)** | Minting new access tokens from grant | Revoke RT/family/grant, evaluate issued ATs |
| **BFF session cookie** | Session hijacking or sending requests via BFF | Invalidate session server-side, review related tokens |
| **OAuth client secret** | Impersonating confidential client | Disable/rotate secret, audit token issuance |
| **`private_key_jwt` private key** | Forging client assertions | AS stops trusting old key, evaluate issued grants/tokens |
| **DPoP private key** | Generating valid proofs for bound tokens | Revoke token/key binding and issue new tokens/keys |
| **mTLS private key** | Impersonating certificate holder | Rotate cert/key, revoke related tokens |
| **AS JWT signing key** | Forging JWTs per trust profile | Emergency key rotation/trust invalidation |
| **RS introspection credential** | Querying token metadata beyond authorized scope | Rotate/revoke credential, investigate |

**Revoking only the AT is insufficient if an RT or client credential also leaked.** During incident response, pinpoint exactly what was exposed instead of applying one generic runbook to every token and key.

## 2. Defining roles and sources of authority

| Component | Responsible rights/actions | Does not guarantee by itself |
| --- | --- | --- |
| **Client / SPA** | Stop usage, wipe local tokens, coordinate reauth | Local deletion does not make AS revoke attacker copies |
| **Backend for Frontend (BFF)** | Invalidate sessions, block refreshes, manage tokens server-side | Deleting cookies does not make AT/RT inactive at AS |
| **Authorization Server** | Decide active/revoked, issue, revoke tokens/grants | HTTP 200 does not guarantee RS caches expired |
| **Resource Server** | Verify tokens, audience, scope, object authorization | Active token does not mean caller may read all data |
| **API Gateway** | TLS, routing, token policies, deny/cache if delegated | Backends may be bypassed if trust boundaries fail |
| **Risk/SOC service** | Triage and coordinate incidents, approve scope | Heuristics alone are not proof of an attacker |
| **SRE/platform** | Cache invalidation, event delivery, failover, secrets | Fail-open is never a valid fix for AS outages |
| **Privacy/legal** | Assess data impact and notification obligations | Not every incident shares identical legal deadlines |

Allowing a request still requires all conditions:

```text
ALLOW =
    trustedTokenStatusActive
    AND expectedAudienceMatches
    AND requiredScopeIsPresent
    AND expirationAndRevocationPolicyPass
    AND senderConstraintPassIfRequired
    AND principalHasResourceAndTenantPermission
```

A leakage incident impacts token status and replay risk, yet never replaces authorization policies the RS must enforce at all times.

## 3. Objectives and response sequence

An incident response workflow must achieve five goals:

1. **Containment:** stop credentials from continuing to leak and be used.
2. **Eradication:** fix root causes, remove unauthorized copies within control.
3. **Verification:** prove AS/RS enforced blocking within required scope and time.
4. **Recovery:** safely issue replacement credentials/sessions for legitimate clients.
5. **Learning:** investigate prior activity, update controls/monitoring, prevent recurrence.

**Do not wait for every log investigation to finish before revoking a production token with sensitive permissions.** Emergency revocation and forensics can run in parallel per organizational authority/processes.

### 3.1. Workflow diagram

```mermaid
flowchart TD
    A["Phát hiện nguồn nghi token leakage"] --> B["Xác minh loại credential<br/>không phát tán raw token"]
    B --> C{"Credential thật và có nguy cơ?"}
    C -->|Fixture / false positive| D["Ghi nhận và điều chỉnh detector"]
    C -->|Có| E["Triage issuer, grant,<br/>audience, scope, expiry, exposure"]
    E --> F["Khóa nguồn rò rỉ<br/>và chặn session/issuance khi cần"]
    F --> G["AS revoke token / RT family / grant<br/>đúng phạm vi"]
    G --> H["Invalidate cache / authoritative deny overlay"]
    H --> I{"Các RS đã từ chối token<br/>theo SLO?"}
    I -->|Chưa| J["Xử lý cache, event, region, bypass<br/>và escalation"]
    J --> I
    I -->|Có| K["Điều tra misuse, thu dọn bản sao<br/>và lưu evidence an toàn"]
    K --> L["Cấp lại credential và phục hồi<br/>theo policy"]
    L --> M["Post-incident review và regression tests"]
```

This is an illustrative flow. Investigation, cleanup, and recovery can proceed in parallel depending on severity; the diagram does not imply every risk can be auto-verified through one API.

### 3.2. Internal management states

```text
DETECTED
TRIAGED
CONTAINMENT_STARTED
REVOKE_REQUESTED
AS_REVOKE_COMMITTED
RS_DENY_VERIFIED
SOURCE_REMEDIATED
CREDENTIAL_REISSUED
CLOSED

Nếu trạng thái không chắc chắn:
  PENDING_VERIFICATION / RETRY_WITH_BOUNDS / ESCALATED
```

These are **not standard OAuth token states**. Never mark `RS_DENY_VERIFIED` merely after receiving revocation HTTP 200 or checking only the AS database.

## 4. Step 1 — Detect without spreading the token further

Detection sources include repository/CI secret scanners, log token-detection rules, DLP, user reports, AS alerts (refresh-token reuse), RS/gateway metrics, and internal incident tickets.

### 4.1. Alerts should contain protected references

Example:

```json
{
  "eventType": "POSSIBLE_TOKEN_LEAK",
  "incidentId": "inc-example-220",
  "source": "restricted-api-log-scanner",
  "evidenceRef": "restricted-log://event-8241",
  "credentialFingerprint": "hmac-sha256:example-fingerprint",
  "firstObservedAt": "2026-12-05T02:00:00Z",
  "environment": "production",
  "confidence": "HIGH"
}
```

This is an **illustrative format**. Detectors need not send raw tokens to Slack, chat, pagers, tickets, emails, or dashboards. When verifying real tokens, on-call responders use a **secure lookup/registry** or access-controlled evidence store.

Wrong:

```text
ALERT: leaked access_token = opq_REAL_SECRET_VALUE
```

Right direction:

```text
ALERT: credential exposure suspected
Incident ID: inc-example-220
Evidence: restricted reference, access requires incident role
Fingerprint: internal HMAC-derived identifier
```

### 4.2. Secret detection does not equal verified compromise

An `opq_EXAMPLE` string in documentation might just be a fixture. An expired token might sit in a backup. Determine:

- **Real or synthetic?** Never test by calling an unauthorized business API.
- **Production or staging?**
- **Access token, refresh token, or ordinary identifier?**
- **Does a record/metadata exist at the AS?**
- **Still active or capable of issuing new tokens?**
- **Public or restricted exposure?** Who accessed it?
- **Evidence of active use** or exposure only?

Use an **authoritative AS/token registry** to assess; never send raw tokens to online checking websites or unapproved tools.

### 4.3. Limiting false positives and DoS

A detector that automatically locks every user upon seeing a suspicious string pattern can be abused by attackers for **Denial of Service**. Separate **confidence** from **severity**, bound automated actions, authenticate alert sources, and require review for broad impact.

## 5. Step 2 — Triage severity and impact scope

A central question: **if an attacker holds this credential, what can they do, for how long, and on which APIs?**

| Factor | What to collect | Significance |
| --- | --- | --- |
| **Token/grant type** | AT, RT, client secret, key | Single-period replay or ability to mint more credentials |
| **Issuer/AS** | Authoritative AS | Exact revoke endpoint and token registry |
| **Audience** | Orders, Billing, multiple RSs? | Which APIs can be called |
| **Scope** | Read, write, admin/export? | Maximum impact within grant |
| **Expiration** | `expires_in`, `exp`, or policy | Remaining time window |
| **Revocation status** | Active/revoked/expired per AS | Whether still usable |
| **Sender binding** | Bearer, DPoP, mTLS | Does string exposure alone suffice to replay |
| **Subject/tenant/client** | Who/which org is affected | Scope of recovery/investigation |
| **Exposure surface** | Public repo, internal log, third-party analytics | Who likely holds copies |
| **Observed use** | Frequency, endpoints, post-leak behavior | Estimate exploitation extent |
| **RS caches** | TTL, invalidation, stale state | When blocking truly takes effect |

### 5.1. Illustrative response classification

| Illustrative tier | Scenario | Action |
| --- | --- | --- |
| **Informational** | Placeholder token or unprivileged fixture | Verify, tune scanner/logging |
| **Medium** | Narrow-scope production AT in internal logs with broad ACLs | Revoke AT, restrict logs, audit access |
| **High** | Active Bearer AT in public/third-party source | Urgent revoke, invalidation, API audit |
| **Critical** | RT/client credential/key leaked or confirmed abuse | Block grant/issuance, rotate secrets/keys, coordinate across services |

This is an **illustrative internal scale**, not a mandatory OAuth lifetime or classification standard.

### 5.2. Choosing handling scope

```text
One AT leaked, no evidence of RT compromise
    -> revoke AT
    -> verify RS deny
    -> assess session and grant risk

RT leaked or RT reuse detected
    -> block/revoke RT family or grant per AS policy
    -> evaluate all issued ATs
    -> prevent new issuance from compromised session

Client secret or client signing key leaked
    -> disable/rotate client credential
    -> inspect token issuance during exposure window
    -> revoke affected grants/tokens when necessary

AS signing key leaked
    -> emergency signing-key trust revocation
    -> evaluate all token profiles signed with that key
```

**Prefer the narrowest scope that still eliminates risk**; never revoke all users over one token, yet never revoke only one AT when an attacker holds an RT or client credential to mint new tokens.

## 6. Step 3 — Contain the leak source

Containment includes **stopping further dissemination** and **stopping further usage**.

### 6.1. Stop dissemination

- Disable/fix middleware logging raw `Authorization`, `Cookie`, token endpoint bodies.
- Restrict access to affected logs/artifacts/repositories/error trackers.
- Stop sending URLs or credential headers to analytics/third-party endpoints.
- Fix open proxies/SSRF in BFFs, allowlist destinations, and handle redirects safely.
- Check CDNs, proxies, backups, log shipping, APM, and already-created copies.
- Preserve necessary evidence in a **separate store with ACLs/retention**; never blindly erase all traces before deciding forensics.

### 6.2. Stop usage

- Mark BFF sessions invalidated **server-side**, not just deleting cookies.
- Block new refresh/access token issuance from compromised sessions/grants.
- Request the AS to revoke credentials per policy.
- Send trusted invalidation/deny events to gateways/RSs where infrastructure supports it.
- Consider temporary restrictions on sensitive APIs when propagation cannot be guaranteed and per approved policy.

**Never extend expiration or fail open during AS errors** merely to preserve availability.

### 6.3. Why are changing passwords or clearing cookies insufficient?

Changing a password does not by default turn all AT/RTs inactive unless the AS/IdP supports it and policy applies. Clearing browser cookies does not stop an attacker already holding the session ID or OAuth AT from using their copy. **Invalidate at the actual authority deciding permissions.**

## 7. Step 4 — Revoke tokens via RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** provides an endpoint for authorized clients to ask the AS to revoke tokens.

AT example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

RT example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=EXAMPLE_REFRESH_TOKEN&token_type_hint=refresh_token
```

Conditions:

1. `token` is a **required** parameter.
2. `token_type_hint` is an **optional hint**, not proof of token type or revocation authority.
3. The endpoint must come from **trusted AS configuration**, sent over HTTPS.
4. Callers are authenticated/authorized per client type and AS policy; **SPA public clients do not hold secret client credentials in JavaScript**.
5. If SOC/risk controllers revoke tokens not belonging to their client, use an **AS administration/security API** with dedicated RBAC when needed; never spoof an OAuth client.
6. Never put raw tokens into URLs, logs, telemetry, or unprotected message queues.
7. Attach incident/operation IDs for controlled retries and audits without recording raw tokens.

### 7.1. What does HTTP 200 from the revocation endpoint prove?

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Per RFC 7009, the AS may return **HTTP 200** even when the token does not exist or was already invalidated. Therefore:

- **Does not prove the token ever existed.**
- **Does not prove all RSs evicted cached `active: true`.**
- **Does not prove all related AT/RT/grants cascaded.**
- **Does not prove no new tokens were minted in a race.**

To know old tokens are actually rejected by RSs, you need **data-plane verification** or a control-plane mechanism with matching evidence.

### 7.2. Does revoking an RT automatically revoke ATs?

This depends on the AS and token/grant policies. RFC 7009 defines general semantics; **never assume every AS cascades identically**.

| Action | Goal | Must verify additionally |
| --- | --- | --- |
| Revoke AT | Invalidate token used to call APIs | Can RT under the same grant still mint new ATs? |
| Revoke RT | Stop RT from requesting more ATs | Were already-issued ATs revoked per policy? |
| Revoke grant/family | Block issuance from that delegation | Does the AS have complete grant state management APIs? |
| Disable client credential | Stop client authenticating with old credential | Are already-issued ATs still active? |
| Invalidate BFF session | Block session ID at BFF | Are tokens at the AS still active? |

If the AS does not support instant AT revocation, design **RS denylists, token version checks, short TTLs, or compensating policies**; document limits clearly and test rather than inferring from a "revoked" response.

## 8. Step 5 — Resource Server sees revocation via introspection

An opaque access token is usually verified by the RS via **RFC 7662 Token Introspection**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

Before revocation:

```json
{
  "active": true,
  "client_id": "dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

After revocation, if the RS fetches fresh state:

```json
{
  "active": false
}
```

Per RFC 7662, a successful introspection response contains **`active`** as a JSON boolean. `aud`, `scope`, `exp` are optional per standard yet may be **mandatory conditions under the RS–AS contract**.

### 8.1. Do not confuse AS errors with inactive tokens

| Status | Interpretation | Security handling |
| --- | --- | --- |
| HTTP 200 + `active: true` | Token active per AS | Check aud/scope/expiry/permissions |
| HTTP 200 + `active: false` | Token inactive | Reject |
| HTTP 200 + `active: "true"` | Wrong data type | Grant no access |
| HTTP 200 missing `active` | Contract-violating response | Grant no access |
| Introspection HTTP 401/403 | RS caller auth/authorization error | Grant no access, investigate dependency |
| Introspection HTTP 5xx/timeout/TLS error | No fresh verification evidence | Valid cache per policy or fail closed |
| Fresh local authoritative deny | Trusted blocking decision exists | Deny takes priority over cached allow |

**HTTP 200 does not mean token active.** **AS timeout does not prove the token was revoked**, yet also **does not permit the RS to let requests pass** without sufficiently trustworthy evidence.

### 8.2. Do not forget audience, scope, tenant, and object

`orders.read` does not grant permission to read every order. A token with the right audience whose subject does not belong to `ord-999`'s tenant must still be rejected.

```text
ALLOW =
    introspection.active === true
    AND expectedAudience in aud
    AND requiredScope in scopeSet
    AND unexpiredAndNotRevoked
    AND senderProofValidIfRequired
    AND domainPolicyAllows(subject, tenant, object)
```

Revoking leaked tokens never replaces any authorization check.

## 9. Step 6 — Introspection caches and token-blocking lag

RSs may cache `active: true` metadata to reduce AS calls. This creates a **stale window** after a token is revoked.

### 9.1. Illustrative timeline

```mermaid
sequenceDiagram
    autonumber
    participant U as Client / Attacker
    participant RS as Orders Resource Server
    participant CA as Introspection Cache
    participant AS as Authorization Server
    participant SOC as Security Controller
    U->>RS: Bearer token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache active=true TTL 30s
    SOC->>AS: Revoke T
    AS->>AS: Commit revoked state
    AS-->>SOC: Revocation response
    U->>RS: Replay T sau 10 giây
    RS->>CA: Read cache
    CA-->>RS: active=true cũ nếu chưa invalidated
    Note over RS: Có thể vẫn nhận T theo cache policy
    AS-->>CA: Trusted invalidate event (nếu hỗ trợ)
    CA->>CA: Drop active entry, set deny marker
    U->>RS: Replay T
    RS-->>U: 401 - token không hợp lệ
```

**30 seconds is only an example**, not a recommendation. If the system requires blocking within 5 seconds without invalidation or revalidation, a 30-second cache **misses the target**.

### 9.2. TTL must not exceed `exp`

```text
remaining = max(
    0,
    tokenExpSeconds - trustedNowUnixSeconds - smallSkewMargin
)

positiveTtl = min(configuredMaxPositiveTtl, remaining)
```

If introspection omits `exp`, a finite TTL per AS–RS contract is needed, or avoid caching sensitive paths. **Bounding TTL by expiration does not solve early revocation before expiry.**

### 9.3. Deny overlays and stale responses

An **authoritative deny marker** issued by a trusted AS or security controller can be bound to a safe token handle/fingerprint. Ensure:

- Fresh denies take precedence over stale cached active entries.
- Events are authenticated and authorized for the right issuer/tenant.
- Duplicate/out-of-order events are handled idempotently.
- Cache entries and deny markers cannot be overwritten by delayed old introspection responses.
- Lost events have retry/TTL fallback mechanisms.
- Never write raw Bearer tokens into events/logs.

Race example:

```text
T0: RS introspect token T, AS trả active=true.
T1: AS commit revoke T.
T2: RS nhận revoke event v42, lưu deny marker.
T3: Response active=true từ T0 đến trễ.
Expected: RS vẫn deny T, không overwrite v42.
```

### 9.4. Revoke-to-deny SLO

Illustrative definition:

```text
t_as_revoke = thời điểm AS commit revoked state
t_rs_deny  = thời điểm RS thực tế từ chối token cũ

revokeToDenyLatency(rs) = t_rs_deny - t_as_revoke
globalLatency = max(latency across in-scope RS/regions)
```

Measure across **all affected Resource Servers/audiences**, not just the introspection endpoint or one easy-to-reach region.

## 10. Step 7 — Block new token issuance from refresh tokens/grants

A leaked RT or client credential can generate new ATs even after the old AT is revoked.

### 10.1. Refresh-token rotation and reuse

```text
AS cấp RT1.
Client gửi RT1 hợp lệ -> AS cấp AT2 + RT2, vô hiệu RT1.

RT1 bị dùng lại:
  - Attacker có thể đang replay.
  - Hai browser tab/BFF replicas có thể gửi đồng thời.
  - Client có thể retry sau khi response RT2 bị mất.
```

Per **RFC 9700 OAuth Security BCP**, public clients need appropriate RT replay protections such as refresh token rotation or sender-constraining. However, **reuse alone does not prove attacker identity**.

### 10.2. Race between refresh and incident revocation

```text
T0: Session S nắm AT1 + RT1.
T1: Worker A bắt đầu refresh RT1.
T2: Incident controller đánh dấu S bị compromise.
T3: AS đã xử lý refresh và có thể cấp AT2 + RT2.
T4: Controller chỉ revoke RT1 cũ.
T5: AT2/RT2 có thể còn tồn tại nếu AS không cascade.
```

Solutions:

1. **Session/grant fencing** in the authoritative store.
2. Block all new refreshes.
3. In-flight refresh flows check session version before saving tokens.
4. If the AS issued new tokens during a race, pass them to **reconciliation/revocation** per policy.
5. Use distributed coordination, CAS/transactions across multiple replicas.
6. Never retry old RTs indefinitely after network timeouts.
7. Verify actual AS family/grant revocation behavior.

### 10.3. BFF fencing pseudocode

```text
function blockCompromisedSession(sessionId, incidentId):
    sessionStore.atomicallyTransition(
        sessionId,
        expectedStates = [ACTIVE, SUSPECTED],
        newState = SECURITY_BLOCKED,
        bumpVersion = true
    )

    stopNewApiRequestsAndRefreshForSession(sessionId)

    refs = protectedTokenStore.snapshotForRevocation(sessionId)
    scheduleDurableRevokeAndReconciliation(incidentId, refs)

function completeRefresh(sessionId, startingVersion, newTokens):
    current = sessionStore.read(sessionId)

    if current.status != ACTIVE or current.version != startingVersion:
        securelyRevokeOrReconcile(newTokens)
        return SESSION_BLOCKED

    if !tokenStore.compareAndSwapVersion(sessionId, startingVersion, newTokens):
        securelyRevokeOrReconcile(newTokens)
        return CONFLICT

    return newTokens.accessToken
```

This is pseudocode, not a standard API. Correctness depends on AS grant state, distributed fencing, token store transactions, and error handling when the AS issued tokens but the client lost the response.

## 11. Step 8 — Investigate usage before and after revocation

Revoking a token only **stops future usage** once RSs receive the state. It cannot undo read data or already-committed transactions.

### 11.1. Timestamps to determine

- **Earliest observed exposure**: when the system first observed the token leaked.
- **Potential exposure window**: timeframe during which the credential could have been accessed.
- **First confirmed misuse**: the earliest proven unauthorized event, if any.
- **AS revoke commit time**: when the token/grant became authoritatively revoked.
- **RS first effective deny**: when RSs actually started rejecting.
- **Source containment time**: when the leak source stopped continuing to emit.
- **Credential reissuance time**: when the client properly received new credentials.

Do not treat "scanner detected at 10:00" as proof that "the token first leaked at 10:00".

### 11.2. Data to inspect

- Issuer, client, subject/tenant, audience, scope, expiry, and grant from trusted sources.
- Requests after the exposure timestamp, routes, methods, response codes, data volume, exports.
- Signs of tokens presented to wrong audiences/scopes or post-logout.
- Refresh-token reuse, DPoP proof replay, or sender-binding failures.
- Side-effecting requests: writes, deletes, payments, permission changes, or data exports.
- Direct backend calls bypassing the gateway.
- Who had read permissions on exposed logs/artifacts; any evidence of access or download.
- Post-revocation requests across regions, especially while caches stayed active.

### 11.3. Three conclusion levels

**Confirmed misuse** means there is proof of unauthorized access. **Potential misuse** means the credential leaked without sufficient proof either way. **No observed misuse** means no signs appeared within the inspected log sources and retention window; **it is not a guarantee it was never used**.

Store evidence in repositories with proper ACLs, encryption, auditing, and retention; avoid copying raw tokens into tickets or general reports. Legal/privacy teams determine notification obligations based on context.

## 12. Step 9 — Fix root causes and clean controllable copies

### 12.1. In logs/APM

- Redact `Authorization`, `Cookie`, `Set-Cookie`, and token endpoint bodies.
- Use **allowlisted fields** for structured logs instead of printing whole requests.
- Inspect error paths, debug modes, tracing SDKs, and response logging.
- Restrict read permissions, retention durations, and copies in SIEM/APM/backups.
- Add negative tests detecting raw tokens into CI.
- Keep minimal evidence in authorized zones if needed for investigation.

### 12.2. In Git and build artifacts

- **Revoke credentials first**, without waiting to rewrite Git history.
- Lock repo/artifact permissions per policy, remembering forks/clones/caches may hold copies.
- Move credentials to a secret manager; never hardcode in code, images, or test fixtures.
- Clean history/artifacts per approved process.
- Apply pre-commit scanning, PR checks, CI secret masking, and artifact retention.
- Evaluate whether old tokens were used before revocation.

**Deleting a commit does not revoke credentials already copied.**

### 12.3. In URLs and analytics

Avoid:

```text
https://api.orders.example/orders?access_token=opq_SECRET
https://app.example/callback#access_token=opq_SECRET
```

Prefer Authorization headers over HTTPS and **Authorization Code + PKCE** for web/public clients instead of implicit flow in new apps. Inspect history, referrer policies, redirect chains, monitoring, and where analytics collects URLs.

### 12.4. In SPA/BFF

If an SPA uses `localStorage` or `sessionStorage`, same-origin scripts can read tokens when XSS occurs. Memory-only reduces persistent traces across reloads, yet running XSS can still use the credential. Where a trusted backend exists, consider a **BFF keeping OAuth tokens server-side**.

BFFs must also protect token stores, session cookies, CSRF, server logs, and prevent open proxies. **HttpOnly cookies do not stop XSS from sending requests as the logged-in user.**

## 13. Step 10 — Recover and issue new credentials

After blocking old credentials per policy, legitimate clients must obtain replacement credentials through trusted flows.

| Scenario | Recovery direction |
| --- | --- |
| Single AT leaked, grant/RT still safe | AS can issue a new AT per grant/policy |
| RT leaked or family revoked | Reauthorization or AS-permitted flow; never retry old RT |
| BFF session compromised | Invalidate session server-side, create new session after proper auth |
| OAuth client secret leaked | Rotate/disable secret, redeploy via vault, audit issuance |
| `private_key_jwt` key leaked | Register new public key with AS, stop trusting old key, inspect grants |
| DPoP/mTLS key leaked | Issue new key/cert and new token bound to the new key/cert |
| User account hijacked | Review all sessions/grants, step-up/re-auth per policy |

**Never "unrevoke" an old token** after confirming exposure; attackers may still hold copies. Issue new credentials instead of reactivating old strings.

### 13.1. Do not let clients retry 401 indefinitely

If the RS returns `401 invalid_token` after revocation:

1. Client stops using the old AT.
2. Attempt fetching a new AT only when the grant is allowed and valid refresh exists.
3. If the token endpoint returns `invalid_grant`, stop refreshing and perform the appropriate auth flow.
4. Never attempt escalating scope when the RS returns `403 insufficient_scope`.
5. For side-effecting POST/PUT/PATCH/DELETE, retry only when idempotency/transaction policies permit.
6. Never log access/refresh tokens in error reporting.

## 14. BFF vs SPA: two different threat models

### 14.1. BFF holds tokens on the server

```mermaid
flowchart LR
    B["Browser<br/>session cookie HttpOnly"] -->|"HTTPS"| F["BFF"]
    F -->|"Bearer access token"| RS["Resource Server"]
    RS -.->|"Introspection"| AS["Authorization Server"]
    F -->|"Refresh / revoke"| AS
```

The browser never holds AT/RTs directly, reducing token extraction risk from JavaScript. Yet exposed session cookies, XSS abusing the session, breached BFF token stores, or backend token logging still cause incidents.

On compromise:

- Invalidate sessions server-side before/concurrently with revocation.
- Stop new refreshes and API requests from blocked sessions.
- Revoke AT/RT/grant per policy.
- Ensure no BFF instance uses stale session/token stores.
- Verify RS denial and issue new sessions after safety evaluation.

### 14.2. SPA holds tokens directly

An SPA is typically a **public OAuth client** using Authorization Code + PKCE. JavaScript reads ATs to attach Authorization headers, so XSS/extensions/dependencies can expose tokens.

| Storage location | Characteristics | Limitation |
| --- | --- | --- |
| JS Memory | Does not persist across reloads | Active XSS can still use tokens |
| `sessionStorage` | Per-tab | Readable by same-origin JS |
| `localStorage` | Persisted | XSS and long retention heighten risk |
| IndexedDB | Flexible storage | Accessible by same-origin JS |
| BFF server token store | Tokens stay out of frontend JS | BFF/session/threat model still requires protection |

Deleting tokens from storage **does not revoke copies an attacker already took**. Coordinate AS revocation and RS verification.

## 15. Sender-constrained tokens: string leakage may not suffice for replay

### 15.1. DPoP per RFC 9449

DPoP binds ATs to a public key, usually via `cnf.jkt`; clients must create a proof JWT signed by the matching private key per request, including `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if required.

| Leakage | Risk |
| --- | --- |
| Only DPoP-bound AT string | Attackers typically lack the private key to build valid proofs |
| AT string + private key | Can impersonate holder and generate valid proofs |
| XSS in SPA | Can invoke signing keys present in runtime |
| RS skips proof validation | Entire binding is downgraded |
| DPoP proof replayed | RS must verify `jti`/freshness/nonce |

Do not automatically lower severity just because a client claims DPoP: verify **the AS genuinely bound the token** and **the RS genuinely enforces proofs**.

### 15.2. mTLS per RFC 8705

Certificate-bound ATs can return metadata:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

The RS must match the thumbprint of the **client certificate authenticated during the TLS handshake** against token metadata. If the token string leaks while the private key/cert stays safe, external attackers can be blocked. If the private key leaks, **rotate certificates/keys and revoke tokens bound to the old cert**.

With TLS termination at a gateway, backends may trust **verified client certificate context** only over authenticated channels. Never trust browser-supplied `X-Client-Cert`.

### 15.3. Binding does not replace revocation and permissions

An attacker holding both token and key can still present the token. Sender constraints do not fix missing object authorization or stale introspection caches. On key compromise, handle **key, token, and grant** together per policy.

## 16. Multiple Resource Servers and audiences

Suppose the AS issues a token:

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

If the token leaks, both Orders and Inventory fall within scope. AS revocation may yield `active: false` on fresh introspection, yet RSs may hold distinct cached metadata.

| Component | What must be verified |
| --- | --- |
| Orders region 1 | T rejected post-revocation |
| Orders region 2 | Cached allow does not outlive SLO |
| Inventory | Multi-audience token also rejected per new state |
| API gateway | No backend bypass paths |
| AS | T/grant/RT status has right scope |
| BFF | Does not mint new tokens from compromised session |
| Logs/telemetry | No remaining raw tokens and safe audit trail |

Other tokens for the same `sub` are not automatically revoked unless within incident scope. Conversely, testing one region successfully **does not prove system-wide denial**.

## 17. Race conditions in incident response

### 17.1. Revoke times out yet AS already processed it

```text
Controller -> AS: revoke T
AS commits revoked state
Network timeout before response reaches controller
```

The controller is unsure whether the request succeeded. Use idempotency, bounded retries, and authoritative re-verification where possible. Never reopen T or the session just because 200 was not received.

### 17.2. Stale introspection arrives after fresh deny

```text
RS sends introspection, AS reads active=true.
AS revokes T; RS receives authenticated DENY event.
Old active=true response arrives later.
```

**Fresh deny/tombstone must win.** If stale responses overwrite deny, attackers can keep using revoked tokens.

### 17.3. New refresh token issued while session is being blocked

A refresh started before the incident may be processed by the AS, issuing a new RT. BFF/AS need session fencing, versioning, distributed coordination, and reconciliation of new AT/RTs, not just revoking the old RT.

### 17.4. Multi-region propagation gap

One RS receives deny events early while another region still reads stale caches. Track revoke-to-deny metrics, enforce proper TTL/invalidation, and fall back to fail-closed on sensitive routes if verification evidence is lost.

## 18. Distinguishing HTTP errors post-containment

| Situation | Typical appropriate code | What Client/RS should do |
| --- | --- | --- |
| AT revoked, introspection `active: false` | **401** + `invalid_token` when appropriate | Stop reusing AT |
| Active token lacking scope | **403** + `insufficient_scope` | Do not refresh same scope infinitely |
| Active token wrong tenant/owner | **403/404** per policy | Do not disclose cross-tenant objects |
| AS introspection error, cache expired | **503** if appropriate | Never fail open; retry with backoff |
| RS introspection caller auth fails | Dependency/integration error | Fix RS→AS credentials |
| Revocation endpoint 200 | Operation response | Do not conclude RS global deny |
| Wrong DPoP/mTLS proof | **401/challenge** per profile | Do not downgrade to Bearer |

Bearer challenge example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Never give external callers sensitive forensic details like where the token leaked, detection sources, or suspected identities.

## 19. Incident response orchestration pseudocode

```text
function processTokenLeak(signal):
    assert verifySignalOriginAndIntegrity(signal)
    assert responderHasAuthorizedScope(signal.issuer, signal.tenant)

    case = incidentStore.openIdempotent(signal.eventId)
    evidence = secureEvidenceStore.readRestricted(signal.evidenceRef)

    credential = authoritativeRegistry.lookupSafely(evidence)
    if credential is unconfirmed:
        case.markNEEDS_TRIAGE()
        return

    impact = riskPolicy.assess(
        credentialType = credential.type,
        exposureSurface = evidence.source,
        audience = credential.audience,
        scope = credential.scope,
        expiration = credential.expiration,
        senderBinding = credential.binding
    )

    action = approvedPolicy.decide(impact)

    if action.requiresContainment:
        sessionAndGrantControl.blockNewIssuance(action.scope)

        result = asSecurityControl.revokeOrBlock(
            credential,
            requestedScope = action.scope,
            idempotencyKey = case.id
        )

        if result uncertain:
            case.markPENDING_RECONCILIATION()

        revocationBus.publishAuthenticatedEvent(
            safeTokenRef = credential.internalReference,
            trustedStateVersion = result.versionIfKnown,
            operationId = case.id
        )

        verification.scheduleForAffectedResourceServers(
            case.id,
            credential.audience
        )

    audit.recordMetadataWithoutSecrets(case, action)
    return ACTION_STARTED_NOT_GLOBAL_DENY_GUARANTEED
```

Guarantees needed:

- Source events are authenticated; never trust users self-reporting someone else's token.
- Look up tokens in authorized AS/registries; never test tokens on unauthorized business APIs.
- Revocation APIs enforce RBAC, tenant scoping, and auditing.
- Large-scale actions require appropriate approval.
- Never log/store raw tokens on event buses or incident tickets.
- Never report global success before RS verification completes.
- Include retry/reconciliation when AS or event bus does not respond.

**This is architectural pseudocode**, not an RFC 7009 standard API or complete production code.

## 20. Resource Server pseudocode: rejecting leaked tokens

```text
function authorizeOrderRequest(request, route):
    token = parseExactlyOneAccessToken(request, route.expectedScheme)
    if token is missing or malformed:
        return 401

    fingerprint = HMAC(cacheFingerprintSecret, token)
    if trustedDenyOverlay.contains(fingerprint):
        return 401

    metadata = trustedIntrospectionOrUnexpiredCache(
        token,
        issuer = route.configuredIssuer,
        callerContext = route.configuredResourceIdentity
    )

    if metadata unavailable:
        return 503

    if metadata.active is not exactly boolean true:
        return 401
    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401
    if !scopeContainsExact(metadata.scope, route.requiredScope):
        return 403
    if !tokenTimeAndRevocationPolicyPass(metadata):
        return 401
    if !senderConstraintValidIfRequired(metadata, request):
        return 401

    // Có thể có revoke event đến trong lúc introspect.
    if trustedDenyOverlay.contains(fingerprint):
        return 401

    principal = buildVerifiedPrincipal(metadata)
    order = ordersStore.load(request.orderId)

    if !objectPolicy.canAccess(principal, order, route.action):
        return 403 or 404 according to concealment policy

    return ALLOW
```

This is a conceptual example. Checking deny twice **does not guarantee linearizable revocation across all regions** if state is unsynchronized. Sensitive routes may need revalidation at commit points. The RS must verify audience/scope/object authorization on every request, not only post-incident.

### 20.1. Cache keys and token fingerprints

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

Fingerprints enable correlation without emitting raw tokens, yet if the AS uses a different secret than the RS, you cannot trivially assume they map to the same token. Use a secure registry/mapping, and **never treat fingerprints as Bearer credentials**.

## 21. Scenario: AT leaked in reverse-proxy logs

Suppose a user's token T has scope `orders.read`, audience Orders, and 8 minutes left. The proxy accidentally writes the raw Authorization header into a log system with overly broad read rights.

| Illustrative time | Event | State |
| --- | --- | --- |
| 10:00:00 | Proxy writes raw token T | EXPOSED |
| 10:01:00 | Scanner detects fingerprint | DETECTED |
| 10:01:10 | SOC verifies T is a real active credential | TRIAGED |
| 10:01:15 | Restrict log ACLs, disable header logging | SOURCE CONTAINED |
| 10:01:17 | AS commits revocation for T | AS REVOKED |
| 10:01:18 | Broadcast cache invalidation to RS | PROPAGATING |
| 10:01:20 | Orders region 1 rejects T | DENIED |
| 10:01:23 | Orders region 2 rejects T | DENIED |
| Afterward | Investigate requests and patch logging config | INVESTIGATE / REMEDIATE |

Timestamps are **educational assumptions**, not standard OAuth SLAs.

**Questions to clarify:** Who read the logs? Were other users' tokens recorded? Did an RT also leak? Does T have multi-RS audiences? How long do RSs cache? Were there suspicious requests before/after revocation? Will replacement tokens keep getting logged if root cause isn't fixed?

## 22. Scenario: RT leaked in CI artifact

If a build artifact contains refresh token RT1, attackers can request new access tokens within the valid grant scope.

Workflow:

1. Restrict artifact access and fix the secret-printing script.
2. Verify client/grant/tenant via a trusted store.
3. Block token issuance for the compromised grant/session.
4. Revoke RT/family/grant; check whether issued ATs need separate revocation per AS policy.
5. Check RT1→RT2 races and token issuance after the containment timestamp.
6. If client secret/private key also leaked, rotate/disable that credential.
7. Audit AS token endpoint calls and API activity during the exposure window.
8. Reissue workload credentials via vault/secrets manager.
9. Test CI logs, stdout, artifacts, and image layers contain zero raw tokens.

**Do not revoke only RT1 if the AS already issued RT2 in a refresh race and RT2 remains valid.**

## 23. Scenario: SPA exploited via XSS stealing tokens

SPAs using `localStorage` risk same-origin scripts reading ATs. Switching to memory-only reduces persistent storage across reloads, yet running XSS can still use the credential.

Response includes:

1. Block the XSS injection point or compromised dependency.
2. Revoke AT and RT/grant if potentially exposed.
3. Invalidate related sessions; coordinate tabs as needed.
4. Audit signs of unauthorized data reads/writes.
5. Verify RS denial of old tokens after cache propagation.
6. Issue new tokens only after the client/app is safely patched.
7. Add CSP, sanitization, dependency policies, and security regression tests.
8. Consider a BFF so OAuth tokens stay out of JavaScript when a suitable backend exists.

**Never issue new tokens into the same SPA while XSS remains and assume the incident is over**: the attacker can grab the new token immediately.

## 24. Scenario: client secret and AT leaked together

When logs hold both an AT and an OAuth client secret, two distinct risk paths exist:

```text
AT compromise
  -> revoke T
  -> RS deny old token

Client credential compromise
  -> disable / rotate secret
  -> review AS issuance
  -> revoke related grants/tokens if necessary
```

Rotating the client secret **does not automatically make old ATs inactive**. Revoking the AT **does not prevent the leaked client secret from continuing to authenticate** under active grants.

New secrets must be distributed via secrets manager/vault, never sent over chat/tickets. Ensure workloads adopt the new credential properly and plan responses if emergency disabling of the old secret causes disruption.

## 25. Incident response test matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| 01 | Scanner detects placeholder token | Does not mistakenly revoke user |
| 02 | Scanner finds production AT with trusted reference | Incident created and triaged |
| 03 | Alert accidentally contains raw AT | Test detects and blocks dissemination |
| 04 | Token appears in URL/log/analytics | Leak source found and remediated |
| 05 | Commit deleted yet token unrevoked | Test flags incomplete containment |
| 06 | RFC 7009 revokes AT, returns HTTP 200 | Not yet marked RS_DENY_VERIFIED |
| 07 | RFC 7009 revokes nonexistent token | Endpoint does not disclose token existence |
| 08 | Revoke RT, AS does not cascade AT | Pipeline detects and handles AT separately |
| 09 | Revoke AT, RT stays valid | Grant/issuance risk assessed |
| 10 | AS revoke times out yet succeeded | Safe retry/reconciliation; never reopens T |
| 11 | Introspection HTTP 200 + `active: false` | RS rejects |
| 12 | Introspection HTTP 200 + `active: "true"` | RS does not type-coerce falsely |
| 13 | Introspection missing `active` | RS grants no access |
| 14 | Introspection HTTP 401 due to wrong RS credential | Grants no access, reports integration error |
| 15 | AS introspection 5xx, cache expired | Fails closed, dependency error |
| 16 | Active token with wrong audience | RS rejects |
| 17 | Token scope `orders.readall` vs `orders.read` | Exact scope match, rejected |
| 18 | Token right aud/scope yet different tenant | RS rejects object |
| 19 | Expired token while positive cache remains | Never allows past `exp` |
| 20 | AT revoked while active cache is 30 seconds | Measures revoke-to-deny against SLO |
| 21 | Fresh deny event vs stale active introspection | Deny takes precedence |
| 22 | Stale active response arrives after deny event | Does not resurrect T |
| 23 | Region A already denies, B still caches active | Propagation gap detected |
| 24 | Gateway denies yet backend has bypass path | No auth bypass permitted |
| 25 | Revoke event from unauthenticated producer | Rejected |
| 26 | Tenant A tries revoking tenant B's token | RBAC/tenant scoping blocks |
| 27 | RT1 rotation concurrent with grant revocation | Reconciles RT2/AT2 properly |
| 28 | BFF replicas refresh RT1 concurrently | Coordination/reuse policy handles |
| 29 | Browser logs out, BFF session store stays active | Test catches bug |
| 30 | DPoP-bound AT string leaks, attacker lacks key | RS rejects invalid proof |
| 31 | DPoP AT and private key leak together | Revokes key-bound tokens and rotates key |
| 32 | DPoP proof wrong `ath`/`htu`/`jti` | RS rejects |
| 33 | mTLS-bound AT sent over different cert | RS rejects thumbprint mismatch |
| 34 | Proxy trusts `X-Client-Cert` from Internet | Test catches and blocks spoofing |
| 35 | Multi-audience token revoked | All relevant RSs reject within SLO |
| 36 | Other tokens for same subject outside incident scope | Not revoked outside policy |
| 37 | Client secret leaked with AT | Secret rotated, AS issuance audited |
| 38 | Private-key JWT client key leaked | AS stops trusting key, grants reviewed |
| 39 | AS signing key compromised | Emergency trust/key rollover |
| 40 | Token leaked in retained backup | Backups protected and token ensured inactive |
| 41 | Exception handler still logs tokens on AS error | Regression test blocks |
| 42 | SIEM/APM holds raw Bearer token | Redaction and copy handling |
| 43 | Incident controller restarts mid-revocation | Durable work/idempotency |
| 44 | Duplicate/out-of-order revocation events | Does not corrupt state |
| 45 | Client receives 401 post-revocation | Does not refresh infinitely if grant invalid |
| 46 | Side-effecting POST occurred before 401 | Does not retry without idempotency |
| 47 | No misuse logs observed | Reports "no observed misuse", never absolute guarantee |
| 48 | Token revoked after transaction committed | Does not claim transactions rolled back |
| 49 | Detector clears risk flag after confirmed revoke | Token not auto-unrevoked |
| 50 | RS drops events, cannot introspect, cache expired | Fails closed |
| 51 | Wrong cache issuer/caller/audience context | Metadata not reused across contexts |
| 52 | New token issued into unpatched-XSS frontend | Test catches repeated leak risk |
| 53 | Raw token appears in test snapshot | Blocked, synthetic token used |
| 54 | Revoked AT yet queue retains unencrypted raw AT | Detected and replaced with secure reference |
| 55 | UI announces global revoke before RS denies | Test flags inaccurate claim |

Test in authorized environments using synthetic credentials, fake clocks, AS timeouts, stale caches, multi-region setups, and event reordering. **Never test real leaked tokens against unauthorized APIs** to "evaluate attacker capability".

## 26. Metrics, auditing, and evidence

### 26.1. Indicators

- **Detection latency**: from earliest observed exposure until detection.
- **Containment latency**: from detection until session/grant/credential blocked.
- **Revoke-to-deny latency**: from AS revoke commit until RS actually denies.
- **Percentage of RSs/regions receiving revocation** by audience/issuer.
- **AS revocation/introspection errors**, separating 401 caller auth from inactive tokens.
- **Cache hit/miss, stale active, and invalidation failures**.
- **Refresh-token reuse/issuance after session fence**.
- **Count of old tokens replayed post-revocation**, using safe fingerprints.
- **Pending reconciliation/retry tasks** and backlog past SLO.
- **Credential exposure recurrence** after logging fixes.
- **False positive rate** of detectors to prevent broad mistaken lockouts.

### 26.2. Incident summary without raw tokens

```text
Incident ID: INC-example
Credential type: OAuth 2.0 opaque Bearer access token
Environment: Production
Exposure: Gateway logs with overly broad ACL
Affected audience: Orders API
Scope: orders.read
Reference: internal token ID or restricted safe fingerprint
Containment: AS revoked token
Verification: all in-scope RS regions confirmed deny
Root cause: Authorization header logging
Remediation: redaction + CI regression test
Residual risk: documented separately with evidence limitations
```

Information in this example is hypothetical. Raw tokens, RTs, secrets, private keys, and unnecessary PII details **must not appear in widely shared reports**.

Maintain chain of custody/evidence access audits when legal or investigative needs require. Conclude only "no misuse observed in inspected log sources" rather than asserting zero misuse if telemetry is incomplete.

## 27. Long-term preventive controls

### 27.1. Token/grant design

- Bound **audience and scope** minimally per API, potentially using RFC 8707 resource indicators.
- Balance access token TTL between security and operability.
- Apply refresh-token rotation or sender constraints per RFC 9700 where appropriate.
- Use DPoP/mTLS for sensitive tokens when threat models and clients support them.
- Support revoking/denying tokens before expiration, never relying solely on natural expiry.
- Design RS cache TTL/invalidation to meet revoke-to-deny SLOs.

### 27.2. Application

- Avoid putting Bearer tokens into URLs, DOM, consoles, and unnecessary persistent storage.
- Use Authorization Code + PKCE for public clients.
- Guard against XSS/CSRF; audit third-party scripts and dependencies.
- Evaluate a BFF when a trusted backend exists to keep tokens out of JavaScript.
- Do not allow BFFs to forward tokens to non-allowlisted URLs/redirects.
- Never trust self-declared identity headers; block gateway bypasses.

### 27.3. Logging and CI/CD

- **Allowlist log fields**, redacting credentials before logging/tracing.
- Test both success and error paths, debug modes, and HTTP middleware.
- Secret scanning across commits/PRs/build artifacts/container images.
- Least privilege for logs/APM/backups and secrets managers.
- Keep client secrets out of repositories, images, or environment dumps.
- Run periodic incident drills with synthetic tokens and measure RS enforcement.

## 28. Implementation checklist

1. **Detect** from controlled sources, sending no raw credentials into alerts.
2. **Verify** credential type, environment, issuer, and authenticity via authorized channels.
3. **Triage** audience, scope, subject/client/tenant, expiration, and exposure surface.
4. **Determine scope** of tokens, RT families, grants, sessions, or credentials/keys to block.
5. **Stop dissemination**: logging, URLs, repositories, CI, telemetry, open proxies.
6. **Lock sessions/issuance** when compromises involve RTs, sessions, or client credentials.
7. **Revoke authoritatively** per RFC 7009 or AS security APIs with proper caller rights.
8. **Never guess AS cascading** across ATs, RTs, grants, and sessions.
9. **Invalidate caches/deny overlays** when fast revocation is required and infrastructure supports it.
10. **Measure RS denial** across all protected audiences/regions/routes.
11. **Never cache active past `exp`**, and never let stale allows overwrite denies.
12. **Fail closed** when valid introspection evidence is missing.
13. **Check sender constraints** and evaluate whether private keys/certificates also leaked.
14. **Investigate prior requests**, including data exports/side-effecting transactions.
15. **Separate evidence** from speculation; never treat missing logs as proof of safety.
16. **Preserve/clean copies** per ACLs, retention, and forensics procedures.
17. **Issue new credentials**, never reactivating revoked tokens.
18. **Prevent retry bugs**: RT rotation, 401 loops, and non-idempotent POSTs.
19. **Notify** appropriate people/units per policy and applicable obligations.
20. **Post-incident review**: root cause, owner, controls, regression tests, and SLOs.

**Conclusion:** Responding to **opaque access token** leakage spans **clients, BFFs, Authorization Servers, Resource Servers, gateways, caches, and monitoring systems**. Distinguish **leaking one Bearer AT** from **leaking RTs, sessions, or keys**, as they enable different attack capabilities. After isolating the leak source, revoke the right credential/grant scope at the AS and **verify Resource Servers genuinely reject** old tokens, including under stale caches, refresh races, and multi-region setups. Deleting raw tokens from Git/logs or receiving HTTP 200 from the revocation endpoint **does not prove risk is eliminated**. A safe workflow concludes with misuse evaluation, credential reissuance, root-cause remediation, negative tests, and clear revoke-to-deny metrics.

### Standards and Reference Documentation

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, AS, RS, grants, access and refresh tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer credentials, `invalid_token`, and `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, semantics, and revocation scope.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`, and opaque token state source.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization codes for public clients.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** scoping tokens by resource/audience.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and proofs.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh-token replay protection and OAuth security.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection responses when deployed.
- **NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management:** organizing incident response.
- **OWASP Logging Cheat Sheet:** protecting credentials in logs and telemetry.
- **OWASP Session Management Cheat Sheet:** session invalidation and cookies.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** preventing XSS and session abuse.
- **OWASP API Security Top 10:** object-level authorization and API security controls.
