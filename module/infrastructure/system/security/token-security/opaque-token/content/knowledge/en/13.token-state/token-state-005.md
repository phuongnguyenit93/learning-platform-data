# Suspended State

**Suspended** (temporarily suspended) is a **system-defined state or condition** used to temporarily stop accepting an access token, even though that token has not expired. Unlike **revoked** (revoked, normally irreversible), the suspended state can be **lifted under control** if security policy allows. However, lifting a suspension does not mean the token automatically becomes valid again: expiration, permissions, subject, and other conditions must still be verified.

**Important:** OAuth 2.0 **does not define a standard token state named `suspended`**. In **Token Introspection (RFC 7662)**, the Resource Server (RS) receives the `active` attribute to know whether the token is currently recognized by the Authorization Server (AS). If AS policy determines the token is suspended and **must not be used**, the appropriate response to the RS is normally **`{"active": false}`**, rather than requiring the RS to understand a separate `suspended` state.

This lesson belongs to the **Token state** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: learn how to model the suspended state for **opaque access tokens**, distinguish it from expiration/revocation, relate it to scope and audience, handle introspection, caching, consistency, and fault tolerance so access is not accidentally granted while a token is suspended.

## 1. When is it necessary to temporarily suspend a token?

The suspended state is useful when needing to **block access for a period of time or until another decision is made**, without wanting to treat the decision as permanent revocation yet:

| Situation | Affected target | Applicable policy |
| --- | --- | --- |
| Anomalous login or API calling behavior detected | One access token or one session | Temporarily suspend token/session to investigate |
| Account temporarily locked after risk check | All tokens related to the user | Apply subject-level policy at AS, not just mutating one token |
| Customer/organization service temporarily paused | Tokens belonging to tenant or access to that tenant | Block permissions by tenant at AS/RS |
| OAuth client suspected of credential exposure | Client's tokens and permission to request new tokens | Temporarily lock client, token endpoint, refresh, and access tokens per policy |
| Awaiting additional approval for sensitive action | Group of tokens or a specific operation | May need to suspend permissions/tokens, or only block the business operation |
| Verification system maintenance or outage | Not necessarily a token state | **Do not** mark every token suspended simply because AS is failing |

Not every case needs a `token.state = suspended` column. If wanting to invalidate all tokens of a user or tenant, a **resource/subject-level policy** model may be better than updating millions of token records. What matters is that AS/RS agree on the token's **effective validity** at check time.

### Distinguishing token suspension from business permission suspension

A token with scope `orders.read` issued for `orders-api` might remain active while the user is removed from a tenant. The RS must deny access to that tenant's orders **even if the token itself is not suspended**. Conversely, if the AS suspends the entire token due to a security incident, the RS must stop accepting the token for **all operations within the suspension scope** as soon as it receives the new state.

Do not use `scope` or `audience` to represent suspended. Those two attributes answer "what can be done" and "where it can be used", whereas suspended answers "**whether it may be used at the current time**".

## 2. Comparing active, suspended, revoked, and expired

| State or condition | Meaning | Can return to active automatically? | Typical introspection result |
| --- | --- | --- | --- |
| **Active** | Token recognized by AS, satisfies current validity conditions | Currently active | `active: true` if RS is allowed to introspect |
| **Suspended** | System actively blocks token usage temporarily | **Possible** after authorized action, if unexpired and still valid | `active: false` |
| **Revoked** | Token revoked per policy, usually terminal | **Should not** restore same token; request/issue new token | `active: false` |
| **Expired** | Current time has reached or exceeded `expires_at` | **No**; must request/issue new token | `active: false` |
| **Unknown/invalid** | Token unrecognized or invalid | No valid state to restore | `active: false` if introspection request is permitted to process |
| **AS unavailable** | Unable to verify due to infrastructure failure | Cannot conclude about token state | **No reliable introspection response** |

The **expired** state can be a **time-derived condition**, not necessarily a physical database value. A token can also be **both suspended and expired**, or revoked before expiring. Instead of forcing every aspect into a single enum, the system should define clear evaluation ordering and rules.

Example: token `T1` expires at 14:00 and is suspended at 13:30. At 14:05, even if an administrator lifts the suspension, `T1` **is still expired**. The resume action must not automatically extend `expires_at`.

## 3. State model and allowed transitions

A simple model for the **administrative state of a token**:

```mermaid
stateDiagram-v2
    [*] --> Active: Phát hành hợp lệ
    Active --> Suspended: Đình chỉ có thẩm quyền
    Suspended --> Active: Gỡ đình chỉ + tái kiểm tra điều kiện
    Active --> Revoked: Thu hồi
    Suspended --> Revoked: Thu hồi
    Active --> Expired: Đến hạn
    Suspended --> Expired: Đến hạn
    Revoked --> [*]
    Expired --> [*]
```

The diagram shows a **logical view**, not requiring the database to write `Expired` via a time event. In a stronger model, `expires_at` is a constraint always checked outside administrative state; even a token in `Active` state loses validity once expired.

Several invariants should be set as implementation requirements:

1. **No `revoked → active` path** for the same bearer secret; after revocation, issue a new token when allowed.
2. **No `expired → active` path** merely by changing state; `exp`/expiration still applies.
3. **`suspended → active` only when conditions are met**: proper approval authority, unexpired, unrevoked, client/subject/consent/scope/audience still valid.
4. **Lifting suspension does not widen scope or audience**, does not extend TTL, and does not automatically legitimize refresh tokens.
5. **Every state transition must be durably written, race-protected, and audited**, especially in multi-instance systems.

On high-risk systems, one may choose **never to resume the same raw token** even if business calls it "unsuspending": instead, revoke the old token and require the client to complete authentication/authorization to obtain a new token. This is a sound security choice when the token may have been stolen.

## 4. Data design: stored state vs. effective state

Example of an internal model an AS can manage for an opaque access token:

```json
{
  "token_lookup_key": "hmac_lookup_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "administrative_state": "suspended",
  "suspended_at": "2026-12-05T09:03:00Z",
  "suspension_reason_code": "risk_review",
  "revoked_at": null,
  "state_version": 8
}
```

Values are illustrative only. `token_lookup_key` is a lookup identifier, **not the raw bearer token**; the HMAC key must be protected. Suspension reason codes are **internal** data, not required to be disclosed in introspection responses.

| Field | Purpose | Design note |
| --- | --- | --- |
| `token_lookup_key` | Identifies a token without storing raw secret | Prevents credential exposure in database/logs |
| `administrative_state` | Active/suspended/revoked per administrative state | Does not replace expiration check |
| `suspended_at`, `suspension_reason_code` | Audits suspension reason and timestamp | Restrict view permissions; do not leak sensitive reasons |
| `revoked_at` | Irreversible revocation trace per policy | Do not reset to resurrect old token |
| `expires_at` | Time when token expires | Do not extend on resume |
| `state_version` | Prevents overwriting updates under concurrent commands | Use optimistic locking/CAS or equivalent transactions |
| `client_id`, `subject`, `audiences`, `scopes` | Original authorization constraints | Do not escalate privileges via resume command |

**Distinguish two state levels:**

- **Direct token state**: record T1 has `administrative_state=suspended`.
- **Derived effective state**: record T1 is still active, yet the **user, client, session, or tenant** is suspended; therefore T1 is no longer recognized for access per policy.

If checking only the `administrative_state` column while forgetting client/user/tenant locks, the AS could return `active: true` for a suspended account's token. Rules computing `effective_active` must include **all applicable suspension conditions**, not only the enum on the token record.

## 5. Computing `active` when introspecting a suspended token

The RS typically uses **OAuth 2.0 Token Introspection (RFC 7662)** to verify opaque tokens. Illustrative request from RS to AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_T1&token_type_hint=access_token
```

`Basic` only illustrates the placement of RS authentication; example credentials are non-functional. The AS must protect the endpoint with TLS, authenticate, and authorize callers per policy. `token_type_hint` is only a hint, never proof of a valid token.

Suppose T1 was issued by the AS for `orders-api` but is currently suspended. The introspection result should not recognize validity:

```json
{
  "active": false
}
```

Once validly unsuspended **and** the token remains unexpired, unrevoked, and violates no policy, the AS may return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

Values are illustrative only. Per RFC 7662, **`active` is the core field**, while `aud`, `scope`, `exp`, and others depend on the AS–RS contract. The RS must have sufficient trusted information to check audience, scope, and required constraints; `active: true` alone **does not permit reading all data**.

### Should introspection return `suspended: true`?

OAuth 2.0 **does not define a standard `suspended` field**. An AS may support custom extension fields under a private contract with the RS, but must control information disclosure and never let the RS ignore `active: false`.

Typically, **`{"active": false}` is sufficient** for the RS to reject the token without revealing whether the token was revoked, expired, suspended, or nonexistent. Internal reasons can be written to access-controlled audits instead of returned to callers that do not need to know. An unauthorized introspecting party must also not use the endpoint to probe others' token status.

## 6. Validity evaluation rules at the AS

Python pseudocode example checking an opaque token after looking up the record by fingerprint and authenticating introspection caller permissions:

```python
from datetime import datetime, timezone


def effective_active(token, principal_policy, now: datetime) -> bool:
    # token đã được lấy từ kho tin cậy; now là UTC aware datetime.
    if token is None:
        return False
    if token.revoked_at is not None:
        return False
    if now >= token.expires_at:
        return False
    if token.administrative_state != "active":
        return False
    if not principal_policy.client_enabled(token.client_id):
        return False
    if not principal_policy.subject_enabled(token.subject):
        return False
    if not principal_policy.grant_still_allowed(token):
        return False
    return True


def introspection_payload(token, principal_policy):
    now = datetime.now(timezone.utc)
    if not effective_active(token, principal_policy, now):
        return {"active": False}

    return {
        "active": True,
        "client_id": token.client_id,
        "sub": token.subject,
        "aud": token.audiences,
        "scope": " ".join(token.scopes),
        "exp": int(token.expires_at.timestamp()),
    }
```

This is **conceptual illustrative code**, not a complete verification library: it omits caller authentication, metadata filtering by RS, token binding, tenant/session suspension, caching, database error handling, and type validation. Real implementations must define required policies per grant; for example with **Client Credentials**, `subject` might not be an end user and should not default to querying user account status.

**Do not confuse policy query failures with `False`**: when a database/AS dependency fails and cannot decide, the endpoint must handle infrastructure errors safely rather than arbitrarily faking `active: true`. Whether `active: false` should be returned when policy lacks data also requires an explicit contract; audits must distinguish "token blocked by policy" from "unverifiable due to outage".

## 7. Safe suspension and unsuspension procedures

Administrative APIs such as `POST /admin/tokens/{id}/suspend` and `POST /admin/tokens/{id}/resume`, if implemented, **are not standard OAuth endpoints**. They are internal APIs requiring strong authentication, role-based authorization, business justification, audit control, and restricted access.

### Suspending a token

1. Verify that the person or service issuing the suspension order has authority over the corresponding token/subject.
2. Determine **suspension scope**: one token, entire token family, user/session, client, or tenant; avoid suspending too narrowly while the actor can continue requesting new tokens.
3. Persist suspended state **durably and atomically**, including a taxonomy-coded reason, actor, timestamp, and `state_version`.
4. Emit state-change/cache-invalidation events via a reliable mechanism, ideally using a transactional outbox so events are not lost after commit.
5. Monitor effectiveness: AS introspection returns `active: false`, RS stops accepting after the designed cache/invalidation lag.

### Unsuspending a token

1. Require an authorized approver and evidence that the suspension cause has been resolved.
2. Read the latest state and verify the token is **not revoked**, **not expired**, and client/subject/grant/consent remain valid.
3. Transition `suspended → active` only when conditions are met in **one transaction/CAS condition**, never overwriting a concurrent revoke command.
4. Audit the unsuspension reason, approver, and updated state version.
5. Refresh/invalidate necessary caches; if there is risk the token was leaked, **do not resume the same raw token**—require issuing a new token instead.

If someone unsuspends a token at the same time security revokes it, **revocation must win** per policy. A late-arriving resume command must never resurrect a newly revoked token.

### Conditional update pseudocode

```sql
-- Chỉ minh họa ý tưởng CAS; kiểm tra quyền ở tầng quản trị trước khi chạy.
UPDATE token_state
SET administrative_state = 'suspended',
    suspended_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE token_id = :token_id
  AND administrative_state = 'active'
  AND revoked_at IS NULL
  AND state_version = :expected_version;

-- Thao tác resume chỉ được thực hiện sau khi kiểm tra lại toàn bộ policy.
UPDATE token_state
SET administrative_state = 'active',
    suspended_at = NULL,
    state_version = state_version + 1
WHERE token_id = :token_id
  AND administrative_state = 'suspended'
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND state_version = :expected_version;
```

The SQL example is **insufficient for production**: it also needs transactions containing audit/outbox writes, subject/client/tenant/grant checks, handling `rows_affected=0`, authority limits, and lost-update prevention. Specifically, **do not rely solely on the SQL `expires_at` condition** while skipping session, consent, client, or organizational policy checks.

## 8. When suspended, how must refresh tokens and new tokens be handled?

Suspending access token T1 might **not automatically invalidate refresh token R1**. If R1 is still accepted by the token endpoint, the client can obtain access token T2 and keep accessing, defeating the temporary lock goal.

The AS must clearly define what scope suspension covers:

| Suspension scope | What must be protected | Example decision |
| --- | --- | --- |
| **One access token T1** | RS rejects T1 | Introspection of T1 returns `active: false` |
| **Token family / session** | Both existing tokens and refresh capability in the same session | R1 is blocked or revoked per policy |
| **User** | User's tokens and ability to request/issue new tokens | Token endpoint and introspection check subject state |
| **Client** | Issued tokens, refreshes, and new grants per risk level | Block client credentials/refresh and update token validity |
| **Tenant** | Access within a tenant, including multi-tenant tokens | AS/RS apply corresponding tenant policy |

Suspending one token does not always require revoking all refresh tokens. However, when the goal is **locking an account or stopping an attacker from using a session**, the design must also lock the **new token issuance path**. Suspension and new token issuance must be checked under the same policy; never allow clients to use refresh to "bypass" suspended.

For token exchange to call other services, the AS must also inspect the source token's state and grant/subject/client. A suspended token **must not serve as input to issue new privileges** while policy forbids using it.

## 9. Introspection caching and latency in enforcing suspended

The hardest part is not writing `state=suspended` in the AS, but ensuring **the RS stops accepting the token within committed bounds**. When the RS caches `active: true` introspection, the new suspended state may not reach the RS immediately.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T1
    RS->>AS: Introspection T1
    AS-->>RS: active=true, aud, scope, exp
    Note over RS: Cache active=true trong TTL đã phê duyệt
    AS->>AS: Admin suspend T1
    Note over AS: T1 không còn được công nhận
    C->>RS: Bearer T1 lần nữa
    Note over RS: Có thể dùng cache cũ còn TTL
    RS-->>C: Quyết định theo cache và quyền tài nguyên
    Note over RS: Cache hết hạn / bị invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Example timeline with a 20-second TTL:

| Timestamp | What does AS know? | What might RS know? |
| --- | --- | --- |
| 09:00:00 | T1 active | Introspection `active: true`, cached until 09:00:20 |
| 09:00:05 | T1 transitions to suspended | RS may not know yet if old cache is unexpired |
| 09:00:10 | T1 suspended | RS may still accept if using cache and other permissions hold |
| 09:00:20 onward | T1 suspended | RS must re-introspect or use trusted invalidation info and deny |

TTL is only an example, not a recommended duration for every API. If business requires near-instant suspension, reduce TTL, add **proactive invalidation**, or perform an additional online check. This trades off against latency and fault tolerance.

### Caching `active: false` results upon resume

Not only **positive caching** creates risk. If the RS caches `active: false` for too long, after the AS lifts suspension, the client may still receive `401` even though T1 is valid again per policy. Therefore design:

- Separate TTLs for positive and negative results; consider **no caching** or very short negative caching if the system permits resuming the same token.
- Invalidation events upon suspend, revoke, or resume (if RS caches state).
- Cache keys binding token fingerprint with issuer/AS and RS context; never put raw bearer tokens where they can easily be logged.
- Never cache longer than token lifetime; manage clock skew and policy versions.
- Avoid trusting cached payloads mixed across environments/issuers/audiences, even with identical scope strings.

When an access token risks having been stolen, **issuing a new token** instead of unsuspending T1 avoids letting an old copy of T1 regain access too.

## 10. AS errors and the fail-closed principle

An introspection timeout **is not equivalent** to `active: false`. The AS may be under maintenance or experiencing network errors while the token is actually active, suspended, or revoked. The RS **lacks sufficient grounds** to assert a new state when no trusted response arrives.

| RS observation | Interpretation | Protective behavior |
| --- | --- | --- |
| AS returns `active: false` | Token unrecognized; may be suspended, expired, revoked, or nonexistent | Deny, usually `401 invalid_token` |
| AS returns `active: true` and full metadata | Token active in the context AS disclosed | Check audience, scope, tenant, object permissions |
| AS timeout, no valid cache | Token state unknown | **Do not allow access**; may return `503` |
| AS timeout, cache within approved TTL | Previously verified result still valid per cache policy | May use strictly within TTL limit; do not extend indefinitely |
| Cache expired, AS still failing | No trusted result remaining per policy | Reject as dependency failure, do not wave through |
| AS returns `active: true` while user/tenant is suspended at RS | Token valid per AS, yet business policy still blocks | RS denies resource access |

**Do not "fix" an outage by skipping suspended checks.** Use timeouts, bounded retries, backoff/jitter, circuit breakers, latency/error-rate alerts, and sufficiently available AS infrastructure. If a system deliberately chooses to accept stale cache past TTL for availability requirements, that is a **risk exception that must be approved and clearly bounded**, never default behavior.

## 11. HTTP codes and client experience when token is suspended

For a suspended opaque bearer access token, the RS usually only knows **the token is inactive** via introspection. Per **RFC 6750**, the appropriate response is typically:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

There is no need to disclose the `suspended` reason in public responses. Clients generally cannot unsuspend a token themselves by resending the same token or modifying characters in the opaque token string.

Distinguish:

| Situation | Common HTTP | Appropriate action |
| --- | --- | --- |
| Token suspended → introspection `active: false` | `401 invalid_token` | Do not retry infinitely; depending on policy, may prompt re-authentication or temporary block notice |
| Token active, valid audience, lacking scope | `403 insufficient_scope` | Do not mistake for suspended; may need flow requesting additional scope |
| Token active, valid scope, resource not permitted | `403` or `404` | Deny per business rules |
| Introspection outage, no valid cache | Possibly `503 Service Unavailable` | Bounded retry per HTTP/API policy |
| Client attempts refresh while account/client suspended | Token endpoint refuses issuance with appropriate grant/client/policy error | Do not treat refresh as a bypass around lock |

If a system wants to display an "account temporarily locked" notice to the authenticated subject itself, there must be a **separate disclosure channel and policy**; do not use detailed introspection reasons as an oracle letting arbitrary callers guess account states.

## 12. How does suspended differ between JWT access tokens and opaque tokens?

With **opaque tokens**, the AS owns the state store; the RS typically introspects the token to receive `active: false` after suspension. With **JWT access tokens**, the RS can verify signature and `exp` locally; a valid signature **contains no information about a suspend event that occurred after the JWT was issued**.

| Characteristic | Opaque token + introspection | Locally verified JWT |
| --- | --- | --- |
| Post-issuance suspend | AS can change state and return `active: false` | RS does not automatically know new suspend events |
| Detection latency | Depends on introspection, cache TTL, invalidation | Usually until expiration without extra online checks |
| Resuming same token | Possible per policy if unexpired/eligible | No standard suspend/resume state from signature alone |
| AS dependency on request path | Present on cache miss | Less dependent once trusted signing keys are held |
| Extra cost for near-instant suspend | Real-time invalidation/state checks | Denylist, session version, online state, or equivalent |

JWTs are not inherently less secure; the design must choose between **local verification** and **rapid invalidation requirements**. When risk is high, short-lived tokens, sender-constrained access tokens (DPoP/mTLS where supported), online state checks, or requiring new token issuance are measures to consider.

## 13. Auditing and detecting state discrepancies

The system needs to trace **administrative state transitions**, while strictly never writing raw access tokens into logs/audits.

Example internal audit event:

```json
{
  "event_type": "token.state_changed",
  "event_id": "evt_demo_0027",
  "timestamp": "2026-12-05T09:03:00Z",
  "token_ref": "tokref_demo_91",
  "actor_id": "security-operator",
  "previous_state": "active",
  "new_state": "suspended",
  "reason_code": "risk_review",
  "state_version": 8,
  "correlation_id": "req_demo_118"
}
```

This is dummy data. `token_ref` must be an internal ID or controlled fingerprint, **not a bearer credential**. Audit read permissions must be restricted because they can contain sensitive data about subjects and security events.

Useful operational metrics/checks:

- Count of tokens suspended/resumed/revoked by standardized reason and subject type (without attaching raw tokens as metric labels).
- Latency from when AS commits suspended until **the last RS stops accepting** the token, separating AS responses and cache hits.
- Rate of `active: false` introspection results, distinguishing causes in **internal audits** when authorized; do not disclose details publicly.
- Rate of requests denied due to suspended at the business policy layer vs. inactive tokens at the AS.
- Failed resume attempts because the token had expired, was revoked, or the principal remained locked.
- Delayed/lost invalidation events, caches still using `active: true` past policy TTL.

Audits must also record who authorized a resume, approval evidence, and which state version was updated. For high risk, use a **two-person approval** process or separate permission controls for the resume function.

## 14. Practical scenario: temporarily locking and reopening an account

Suppose the AS issues access token `T1` at 10:00 for `sales-portal`, audience `orders-api`, scope `orders.read`, TTL 15 minutes. The RS caches introspection for at most 15 seconds per approved policy.

1. **10:00** — T1 is active; `GET /orders/42` can succeed if the user has permission on order `42`.
2. **10:03** — AS detects risk signals and suspends T1. AS writes `state=suspended`, increments `state_version`, audits the event, and blocks new token issuance if this is a full-session/account suspension.
3. **10:03:05** — If the RS holds an unexpired `active: true` cache, the RS might not know about the suspended event yet. Compare against the suspension SLO and invalidation mechanism effectiveness.
4. **After cache expires/invalidates** — RS re-introspects T1, AS returns `active: false`, RS denies `401 invalid_token`.
5. **10:10** — Security concludes it is safe and wants to lift suspension. AS verifies T1 is unexpired, unrevoked, principal/consent/scope/audience remain valid, and proper approval exists. If policy allows, T1 can return to active; if token exposure is suspected, **issue a new token instead of resuming T1**.
6. **10:15** — Even though resumed at 10:10, T1 expires and is no longer accepted; resume **does not shift expiration**.

If the client holds refresh token R1 during suspension, the design team must determine whether R1 is blocked. Missing R1 can let the client obtain T2 and render the "account lock" ineffective.

## 15. Testing suspended state transitions

| Case | Expectation |
| --- | --- |
| Active → suspended per valid command | Record updates atomically; introspection after update returns `active: false` |
| Client calls API with suspended T1 | RS denies after seeing new state; no need to know detailed reason |
| Client tries to refresh while session is suspended | AS refuses to issue new token per policy |
| Suspended → resume while unexpired and policy allows | Authorized state transition, complete audit, no scope/audience expansion |
| Suspended → resume when already expired | Does not restore validity of T1 |
| Suspended → resume when already revoked | Does not restore validity of T1 |
| Concurrent revoke and resume | Revoke wins; no lost update resurrecting the token |
| Suspend entire user while checking only direct per-token state | Test must catch other tokens of the user leaking through if principal policy is missing |
| RS holds positive cache before suspend | Accepted at most within approved TTL/invalidation bounds, never infinitely |
| RS holds negative cache after resume | Check negative TTL/invalidation to avoid overlong rejections |
| AS introspection timeout, no valid cache | Do not grant access; classify as dependency failure rather than fake `active: false` |
| Wrong audience or missing scope despite resume | Still denied per audience/scope/resource permissions |
| Audit/telemetry on suspend and resume | Includes event, correlation ID, state_version; contains no raw bearer token |

## 16. Implementation checklist

- Document `suspended` as an **internal state/policy**, never assuming it is a standard OAuth state field.
- AS and RS agree suspended tokens **are no longer `active` within policy scope**; introspection normally returns `active: false`.
- Model clearly distinguishes **suspended, revoked, expired, unknown, and AS unavailable**.
- Suspend/resume commands are protected by strong authentication, authorization, auditing, and conditional updates to prevent race conditions.
- Resume **never resurrects revoked/expired tokens**, never expands scope/audience/TTL, and must evaluate client, subject, grant, consent, and tenant.
- If suspending at account/client/session scope, **refresh and new token issuance paths** must not bypass this policy.
- RS has introspection cache TTLs matching **suspension and revocation SLOs**, plus invalidation and negative-cache controls if resume is supported.
- RS still validates **audience, scope, object permissions, and tenant** once a token becomes active again.
- AS/RS exhibit fail-closed behavior when lacking sufficient verification grounds, distinguishing timeouts/retries/circuit breakers and `401/403/503` errors.
- Do not log raw tokens, refresh tokens, introspection credentials, or sensitive suspension reasons to public channels.
- Include negative tests for concurrent suspend/resume/revoke, expiration, lost cache events, multi-audience tokens, and refresh token bypasses.

### Self-check questions

1. Why should `suspended` not be treated as a standard state understood by every OAuth Resource Server?
2. What should introspection return when a token is suspended yet has 10 minutes left before expiration?
3. What is the security difference between suspended and revoked, and why must resume never resurrect a revoked token?
4. If T1 is suspended while the client still holds refresh token R1, what could allow the "session lock" policy to be bypassed?
5. When the AS transitions a token to suspended while the RS still holds an `active: true` cache, what does access still depend on?
6. Why must a resume operation re-check scope, audience, expiration, client, and subject permissions?
7. How can a late-arriving resume command be prevented from overwriting a just-committed revoke command?

**Takeaway:** `suspended` is a **system-defined state control mechanism**, not a new opaque token format or mandatory OAuth 2.0 field. The bearer token value does not change during temporary suspension; what changes is **the validity recognition decision at the AS**. For suspension to be effective, introspection, caching/invalidation, refresh, subject permissions, state-transition consistency, and infrastructure failure handling must all be addressed. When lifting a suspension, always weigh whether to resume the old token or **issue a new token** to reduce exposed-token risk.

**Standard references:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
