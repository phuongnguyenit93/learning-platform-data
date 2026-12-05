# Revocation on Risk Detection

In OAuth 2.0, an **access token** represents an access permission granted by the Authorization Server (AS) to a client. With **opaque access tokens**, the token is usually a random secret string; the Resource Server (RS) cannot decode it on its own to tell whether the token is still valid, was revoked, or what permissions it holds. The RS typically calls **token introspection** per RFC 7662 to verify `active`, scope, audience, expiration, and metadata published by the AS.

An **unexpired** token may still need to be invalidated immediately when risk arises: a bearer token leaks into logs, a refresh token is reused after rotation, a client secret is exposed, a device loses control, or an account is taken over. That is the goal of **risk-triggered revocation**: instead of waiting for `exp` to arrive naturally, trigger measures to restrict or terminate credential usability according to an **explainable, verifiable, and recoverable risk policy**.

The key point is that **there is no OAuth 2.0 rule forcing every suspicious signal to revoke every token of the user**. RFC 7009 describes how to request token revocation; RFC 7662 describes how an RS queries token state. **Risk detection, trigger thresholds, revocation scope, enforcement latency, false-positive management, and recovery workflows** are the system's design responsibilities.

This lesson belongs to the **Revocation** chapter, focusing on turning risk signals into a **safe and properly scoped** revocation action, especially in an opaque token architecture with a token store, introspection, caching, refresh token rotation, multiple AS instances, and multiple Resource Servers.

## 1. How does risk-triggered revocation differ from token expiration?

Tokens expire by time; revocation is a **decision to terminate validity early** or make the token no longer accepted per policy.

| Event | Triggering condition | Desired effect |
|---|---|---|
| **Expiration** | `now >= exp` | Do not accept expired tokens |
| **Manual revocation** | User/admin proactively withdraws permission | Token or related grant invalidated per policy |
| **Risk-triggered revocation** | System or security team confirms signal with risk above threshold | Revoke the right target and scope, with audit and verification |
| **Refresh token rotation** | Valid RT consumed in exchange for new RT/AT | Old RT cannot be reused; reuse may signal an attack |
| **Client disabled** | OAuth client registration disabled | Block issuing new tokens; old tokens handled per AS policy |
| **User/session disabled** | Account or session locked | Related tokens invalidated only if AS has a mechanism linking the corresponding state |

**Do not infer a token is revoked from its age.** For instance, a token with 15 minutes left on `exp` yet confirmed as leaked credentials needs early blocking. Conversely, a newly issued token may still be valid even if the client made a single anomalous request; before revoking broadly, assess signal confidence.

### 1.1. Three layers must operate together

1. **Detection:** identify risk associated with a token, client, grant, session, or account.
2. **Enforcement:** transition the token/grant/family/client into a state where the credential is no longer accepted.
3. **Effectiveness verification:** check that the AS wrote the new state and RSs actually reject requests after caches/replicas update.

A SIEM event named `token_compromised` **does not mean** the token is already blocked at the API. A `DELETE` operation in the token store **does not mean** every gateway has cleared its `active:true` cache.

## 2. Threat model of opaque access tokens

Opaque tokens can have **high entropy** and expose no claims in the string; that protects against *guessing* tokens and reduces direct metadata reading. Yet when the token is a **bearer token**, anyone holding the still-valid string can present it at a matching RS, absent other sender constraints.

Some credential leak vectors:

- HTTP `Authorization: Bearer ...` written verbatim into access logs, APM, reverse proxies, or HAR files.
- XSS, extensions, or malware stealing tokens in the browser or device.
- Client secrets/private keys leaked via code repositories, CI/CD, or public configs.
- Refresh tokens stolen, which attackers then use to obtain new access tokens.
- A downstream service receives a token with the wrong audience or an untrusted resource harvests the Bearer header.
- Snapshots/databases/telemetry read unauthorizedly; raw tokens stored as Redis keys or record values.

An **unexpired token** can still have the AS return `active:false` when revocation state is enforced. That is a major advantage of opaque tokens with introspection in shrinking the abuse window, yet **results depend on consistency and caching**, not automatically instantaneous.

### 2.1. Copied tokens differ from guessable tokens

If an opaque token is generated from a 32-byte CSPRNG, the theoretical entropy of the secret part is 256 bits. Yet someone who already read the token string **does not need to guess**. Appropriate countermeasures are:

1. Block use of the leaked token and related credentials per incident scope.
2. Investigate the leak vector, delete or restrict the source of ongoing dissemination.
3. Assess whether to revoke the RT family, grant, session, or client credential.
4. Re-issue credentials via a valid flow after resolving root cause.

Do not try to "increase entropy" of a leaked token; you must **invalidate that specific credential**.

## 3. Which signals should trigger risk evaluation?

A system can collect signals from the token endpoint, introspection, API gateway, client telemetry, IdP, and admin events. **Not every signal is reliable enough for automatic revocation**.

| Signal | Relative evidence strength | Explanation and potentially suitable reaction |
|---|---|---|
| **Consumed refresh token re-submitted** | Stronger if AS has proper single-use rotation | May be a copied RT; check concurrent-refresh races and family revoke policy |
| **Bearer token confirmed leaked to public source** | Strong if fingerprint/token match is reliable | Revoke token, trace leak source, and review RT/grant |
| **Private key/client secret leaked, with signs of unauthorized use** | Strong | Disable/rotate credential, block issuance, revoke potentially affected tokens/grants |
| **DPoP proof `jti` replayed** | Strong for proof replay, though check clocks/caches | Reject proof, investigate related token/key, consider revoking |
| **mTLS proof/cert mismatch** | Sign of invalid request, insufficient alone to prove compromise | Reject request; escalate evaluation if attack pattern exists |
| **Many random tokens guessed at introspection/API** | May be scanning/DoS | Rate limit, monitor source; do not auto-lock innocent users en masse |
| **Sudden IP/country/device change** | Weak in isolation | Use as supplemental signal; avoid firm conclusions from VPN, roaming, NAT |
| **Spike in API calls beyond normal profile** | Moderate, context-dependent | Rate limit and further evaluate scope, object, caller |
| **User reports lost device or spots unfamiliar session** | Has trusted context from authenticated support flow | Revoke related session/RT and AT per verified request |
| **Admin confirms offboarding/incident** | Strong if command is authenticated/authorized | Apply revocation runbook per target and audit |

**Signal confidence is not identical to severity.** Weak evidence involving the `payments:create` scope may be prioritized for investigation, rate limiting, or step-up requirements, rather than locking all clients across the platform.

### 3.1. Do not convict a credential on a single factor

A user may switch from Wi-Fi to 4G, change IPs via corporate proxy, or change countries via VPN. If you rely solely on IP changes to revoke all RT families, an attacker could even deliberately trigger fake requests to cause **denial-of-service** for legitimate users.

Policies should combine:

- **Event source authenticity:** signed events/ACLs, trusted emitters, correlation IDs.
- **Direct evidence:** RT reuse, verified leak, key replay behavior.
- **Usage context:** audience, scope, client type, tenant, and operation value.
- **Blast radius:** one token, one session, or an entire client.
- **Action sensitivity:** prioritize immediate revocation on strong evidence; use step-up/review when uncertain.

## 4. Workflow from risk signal to revocation

```mermaid
flowchart TD
    S[Nhận tín hiệu rủi ro] --> V{Nguồn đáng tin và bằng chứng hợp lệ?}
    V -->|Không| L[Ghi nhận / rate limit / giám sát, không khóa diện rộng]
    V -->|Có| C[Liên kết token, client, grant, session và tenant]
    C --> P{Mức độ nghiêm trọng và độ tin cậy}
    P -->|Chưa chắc chắn| Q[Kiểm tra bổ sung, step-up hoặc hạn chế tạm có kiểm soát]
    P -->|Bằng chứng mạnh| A[Chọn phạm vi thu hồi nhỏ nhất đủ chặn rủi ro]
    A --> W[Ghi trạng thái thu hồi nguyên tử hoặc policy epoch]
    W --> N[Invalidate cache / phát tín hiệu cập nhật có kiểm soát]
    N --> T[Kiểm chứng introspection và Resource Server từ chối]
    T --> D{Đạt SLO và phạm vi mong muốn?}
    D -->|Không| E[Escalate: đường kiểm tra mạnh hơn / khắc phục propagation]
    D -->|Có| R[Audit, xử lý nguyên nhân gốc và recovery]
```

This workflow is an **operational design model**, not a mandatory flow from an RFC. The goal is separating **detection**, **decision-making**, **persisting revocation**, and **verifying actual blocking**.

### 4.1. Questions to answer before issuing the command

1. Does the signal link to **which token**, or only to an IP, client, or user?
2. Is the token an **access token**, **refresh token**, or another credential type?
3. Are there signs **only one token** was copied, or the entire session/grant/client?
4. For **which audience and scope** was the token issued? Are there sensitive permissions?
5. Is **refresh-token rotation** enabled and is there reuse evidence? Could it be legitimate client concurrency?
6. Within **how many seconds** must it be blocked? What is the current introspection cache TTL?
7. Who is authorized to confirm broad actions, and what is the recovery procedure?

## 5. Choosing revocation scope by blast radius

Broader revocation lowers the risk of related credentials still being used, yet increases user and availability impact. Choose the **smallest scope sufficient to neutralize the confirmed attack path**, then expand when evidence warrants.

| Action scope | When to consider | Outcome and things to remember |
|---|---|---|
| **One access token** | Only specific AT confirmed leaked; RT/grant show no signs of impact | AS marks AT inactive; other ATs may remain valid |
| **One refresh token** | Specific RT compromised or user requests stopping renewals | Blocks refreshing from that RT; **old ATs are not automatically inactive** if policy does not link them |
| **Entire RT family** | RT rotation reuse/replay, attacker may hold RT branch | Blocks RTs in family; consider ATs created from the family |
| **One authorization grant** | Consent/grant abused, multiple ATs/RTs belong to one grant | Blocks issuance via grant; introspection must check grant-state to invalidate related ATs |
| **One client credential / OAuth client** | Client secret/private key or app compromised | Disable/rotate client credential; block token issuance and handle old ATs per policy |
| **One session/device** | Lost device, hijacked session | Invalidate session and bound RTs/ATs if reliable mapping exists |
| **Entire account** | Broad takeover evidence, multiple sessions/clients affected | May revoke multiple grants/sessions, yet needs recovery controls and false-lock safeguards |
| **One tenant/organization** | Confirmed organization-wide incident | High-impact emergency action, requires authorization/approval and testing |

**There is no single automatic cascade relationship** among AT, RT, grant, and client across all OAuth 2.0 systems. Specs define recommended behaviors, yet each system must publish its own **revocation policy** per event type.

### 5.1. One leaked token vs a compromised client are not the same

If token AT1 accidentally appears in a short log line while client and RT show no leak signs, revoking AT1 alongside scrubbing logs may be an appropriate step.

If a CI/CD system containing a **client secret** leaks, an attacker can keep **requesting new ATs** using that credential. Revoking only AT1 will not suffice. You must block/rotate the credential at the AS and identify grants/tokens potentially created with the leaked credential.

## 6. RFC 7009: requesting token revocation

RFC 7009 defines **OAuth 2.0 Token Revocation**: the client sends the token it wants to revoke to the AS's **revocation endpoint**.

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Key points:

- `token` is the credential to revoke; form body uses `application/x-www-form-urlencoded`.
- `token_type_hint` is a **hint** for AS lookup, not cryptographic proof that the token belongs to the declared type.
- The AS must authenticate the client using a method suitable for **client type** and endpoint rules; verify the token belongs to the client/permissions the caller may revoke.
- The revocation endpoint **differs** from the introspection endpoint: one **mutates state**, the other **returns state**.
- Communicate over TLS; never send tokens/secrets in URLs or logs.

**During a security response, the AS may have an internal revocation flow triggered by administrators or a risk engine**, not necessarily going through an OAuth client sending an RFC 7009 request. However, the internal flow must still have equivalent or stronger **authentication, authorization, auditing, race protection, and state policies**.

### 6.1. Response of the revocation endpoint

Per RFC 7009, the AS returns **HTTP 200** when processing a valid revocation request, **even if the token does not exist or is already invalid**, so as not to disclose token state to callers:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**HTTP 200 from the revocation endpoint is not proof that every Resource Server cleared its cache** or that all other ATs under the same grant were blocked. It only reflects request handling per the endpoint contract.

The AS can return protocol errors like `unsupported_token_type` in spec-defined situations, or client authentication errors when callers are rejected. **Never treat HTTP 200 from revocation as a certificate of zero system-wide revocation latency**.

### 6.2. Relationship between RT and AT revocation

RFC 7009 outlines behaviors that can cascade by grant:

- When revoking a **refresh token**, if the AS supports access token revocation, the AS **should** also invalidate access tokens based on the same authorization grant.
- When revoking an **access token**, the AS **may** revoke related refresh tokens, though that is not a mandatory result in every implementation.

Therefore you must **actually confirm the AS's policy**. Do not assume "since RT was revoked, all old ATs are surely inactive" or "revoking AT naturally logs out every session."

### 6.3. Prevent the revocation endpoint from becoming a DoS tool

If an attacker can submit revocation requests for someone else's tokens without proving authority, they can cause mass logouts. You must:

1. Authenticate/authorize callers by client ownership and grant.
2. Enforce rate/quota limits, check CSRF/caller origin per appropriate client model.
3. Avoid leaking token existence via detailed error messages.
4. Record audits using token fingerprints/correlation IDs, **never logging raw tokens**.
5. For admin/risk-engine revocation paths, apply least privilege and approval workflows for broad scope.

## 7. RFC 7662: verifying tokens after revocation

Opaque access tokens are usually checked by RSs using introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Here, the **Resource Server's Basic credential** differs from the **token being checked** in the form body. The AS must authenticate and restrict introspection callers.

Before revocation, a response might be:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Once the AS enforces effective revocation, fresh introspection may return:

```json
{
  "active": false
}
```

**`active:false` need not state the revocation reason**. Per RFC 7662, the AS can use this result when the token is inactive, nonexistent, or the caller is not permitted to learn metadata. The RS only needs to **reject the token**, and should not require the AS to send reasons like `compromised`, `logout`, or `client_disabled`.

### 7.1. Introspection does not decide full authorization alone

If the AS returns `active:true`, the RS must still:

- Verify the **audience** matches the Resource Server.
- Check the **scope** required for the endpoint.
- Check `exp`/time limits and token type.
- Verify DPoP proof/mTLS binding if applicable.
- Check **business permissions on the specific object/tenant**.

**Revocation is one validity condition; it is not the entire authorization model.** After revocation, never use old scopes/audiences from logs or expired caches to allow requests.

## 8. Designing revocation state in the token store

With opaque tokens, the AS can store metadata keyed by a **fingerprint/HMAC lookup key** instead of storing raw bearer tokens as keys:

```text
lookup_key = "at:v4:" + hex(
    HMAC_SHA256(server_key, "access-token:" || opaque_token)
)
```

Illustrative token record:

```json
{
  "kind": "access_token",
  "client_id": "orders-portal",
  "grant_id": "grant-123",
  "session_id": "session-456",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "status": "REVOKED",
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "revoked_at": "2026-12-05T09:05:00Z",
  "revocation_reason_code": "confirmed_token_exposure",
  "security_epoch": 7
}
```

This is an **internal design schema**, not a mandatory OAuth format. The `revocation_reason_code` field serves restricted-access auditing and is **not required** to be disclosed to Resource Servers or clients.

### 8.1. Delete record or mark `REVOKED`?

| Approach | Advantage | Limitation |
|---|---|---|
| **Delete token key** | Lookup finds no record, simple for short-lived ATs | Hard to distinguish never-existed vs revoked tokens; needs separate audit/tombstone |
| **Change status to REVOKED** | Preserves analytical info, allows event correlation | Must retain proper TTL/retention, avoid overwriting back to ACTIVE |
| **Revocation tombstone** | Records fingerprint and invalidation timestamp to block old restores | Storage cost, requires retention and propagation |
| **Grant/client epoch** | Quickly invalidates large token sets without scanning every key | Needs version metadata and consistent epoch source checks at introspection |

**Do not consider "key deletion succeeded" sufficient if the system has replicas, backups, or caches with stale data.** You must verify against **resurrecting revoked tokens** after restore/failover.

### 8.2. Simple state machine

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Phát hành token hợp lệ
    ACTIVE --> REVOKED: Security event / admin / client revoke
    ACTIVE --> EXPIRED: Hết thời hạn
    REVOKED --> [*]: Sau retention/cleanup
    EXPIRED --> [*]: Sau cleanup
```

In a standard security model, **REVOKED is an irreversible state for the same credential**. When restoring permissions, issue new tokens through a valid grant; never flip an old token from `REVOKED` back to `ACTIVE` merely because the client/user was unlocked.

## 9. Revoking RT family on refresh token reuse detection

A critical signal is **a refresh token already used after rotation appearing again**. With a single-use model:

```text
RT1 ACTIVE
  -> client refresh hợp lệ
  -> RT1 CONSUMED, RT2 ACTIVE

RT1 xuất hiện lại:
  -> reuse/replay signal
  -> đánh giá nguy cơ client race và credential compromise
  -> revoke family theo chính sách
```

RFC 9700 requires **public clients** to apply **sender-constrained refresh tokens or refresh token rotation** against replay, per the spec's conditions. Under rotation, if an RT is reused, the AS usually cannot tell the legitimate client from the attacker solely from the old token; it can revoke the **family's active RT**, forcing re-authorization.

### 9.1. Race conditions do not necessarily prove an attacker

Two browser tabs or two BFF instances might accidentally use RT1 concurrently:

```text
Process A: refresh(RT1)  -> thành công, nhận RT2
Process B: refresh(RT1)  -> RT1 đã CONSUMED, reuse detected
```

Do not disable replay detection assuming it is "probably a race," yet you should:

- Verify RT family/generation and correlation/request IDs.
- Implement **single-flight** on the client per session/grant and multi-instance coordination.
- Implement **atomic compare-and-swap/rotation** at the AS.
- Distinguish client concurrency issues from attack patterns using corroborating evidence.
- Have a UX policy enabling legitimate users to safely re-authorize after a family is invalidated.

### 9.2. Atomic rotation and family revocation

```text
refresh_with_rotation(rt):
    BEGIN_ATOMIC_OPERATION
        family = load_family(rt.family_id)
        if family.status != ACTIVE:
            DENY
        if rt.status == CONSUMED:
            family.status = REVOKED
            family.revoked_reason = REUSE_DETECTED
            invalidate_current_family_refresh_credential()
            COMMIT
            DENY_AND_RAISE_SECURITY_EVENT
        if rt != family.current_refresh or rt.status != ACTIVE:
            DENY
        verify_client_grant_scope_and_sender_binding()
        rt.status = CONSUMED
        issue_new_rt_and_at_with_allowed_permissions()
        family.generation += 1
    COMMIT
    return NEW_CREDENTIALS
```

The pseudocode omits many implementation details such as storage transactions, PKCE, client authentication, resource indicators, HMAC keys, and response delivery. If ATs are issued in the same workflow, decide **whether ATs already issued from the family are invalidated via grant-state gating when the family is revoked**.

**Do not delete all RT1 metadata immediately if the system needs to detect reuse.** A tombstone/fingerprint with suitable retention helps recognize consumed RTs.

## 10. DPoP and mTLS: reducing replay without eliminating revocation

Pure bearer tokens risk immediate reuse if the string is copied. **Sender-constrained access tokens** can reduce that risk:

### 10.1. DPoP

With RFC 9449, the access token is bound to a public key and requests carry a DPoP proof. The RS must verify proof signature, HTTP method, URI, `iat`, `jti`, `ath`, and nonce when required; matching the proof key against the token binding.

Typical risks:

- **Only token leaked, key not leaked:** attacker cannot prove key possession; still investigate and potentially revoke token.
- **Both token and key leaked:** sender constraint loses anti-replay value; revoke related tokens/grants and rotate keys.
- **Proof replayed:** RS must reject duplicate/invalid proofs per policy; investigate if an attack pattern exists.

Do not treat every duplicate `jti` as conclusive proof of account compromise if the system has buggy retries/proxies; yet never skip anti-replay checks.

### 10.2. mTLS-bound tokens

With RFC 8705, access tokens can be bound to a client certificate. The RS must verify the actual certificate matches the binding confirmation metadata.

If the client's private key/certificate is compromised, determine the affected credential scope, rotate/revoke certificates per policy, and revoke tokens open to abuse. **`token_type=Bearer` does not mean a token lacks mTLS binding** in every profile.

### 10.3. Never downgrade tokens on failure

When detecting a proof error or missing proof, **do not fall back from DPoP to Bearer** to "keep the system working." A token requiring proof must still present a valid proof on the current request.

## 11. Broad revocation via grant/client/security epoch

With millions of access tokens, deleting individual records can be slow or resource-heavy. The AS can use a **security epoch** or **revocation watermark** to invalidate a set of tokens at introspection.

Example:

```text
client.security_epoch = 7
AT1.issued_epoch       = 7
AT2.issued_epoch       = 7

Security event:
  atomically set client.status = DISABLED
  atomically increment client.security_epoch -> 8

Introspection:
  active = token.status == ACTIVE
           AND now < token.expires_at
           AND client.status == ENABLED
           AND token.issued_epoch == client.security_epoch
           AND grant_and_other_policies_valid
```

While the client is disabled, AT1/AT2 can return `active:false` even though the token records still show `status=ACTIVE`. After re-enabling, old tokens with epoch 7 **do not return to active** because the client epoch is already 8.

**Epoch is an implementation model, not a mandatory RFC 7662 field.** If the AS uses grant epochs, client epochs, or session versions, it must designate the authoritative source and guarantee consistent checks. Never use second-level timestamps `iat < disabled_at` alone as an absolute boundary when issuance and disablement can happen in the same second.

### 11.1. Dangerous condition when reading stale replicas

If an AS instance reads `client.security_epoch=7` from a lagging replica after primary already incremented to 8, it can continue returning `active:true`. For urgent revocation requirements, you need:

- Appropriate read consistency for token/grant/client state.
- State cache invalidation across AS instances.
- A durable version source that does not roll back on failover.
- Measurement of state read lag after revoke across regions.

**You cannot guarantee global instant revocation merely because one database row was updated.**

## 12. Revocation workflow must be atomic at the decision point

A risk engine service may propose revocation, yet the **final decision point** must sit in a mechanism authorized to manage token/grant state reliably, avoiding race conditions.

```text
revoke_due_to_risk(event):
    verify_event_authenticity_and_deduplicate(event.id)
    target = resolve_scoped_credential_or_grant(event)
    policy = evaluate_risk_and_required_authorization(event, target)

    if policy.requires_manual_review:
        queue_for_review_with_temporary_controls()
        return PENDING_REVIEW

    BEGIN_TRANSACTION_OR_CONSISTENT_STATE_CHANGE
        ensure_target_is_correct_and_policy_version_current()
        set_status_or_increment_security_epoch(target)
        persist_revocation_event_and_reason_code()
        commit_with_durability_required_by_policy()
    COMMIT

    publish_cache_invalidation_with_revision(target)
    verify_as_and_rs_denial_within_slo(target)
    return REVOCATION_ACCEPTED_FOR_PROPAGATION
```

**Do not return "revoked across all APIs"** merely because the main transaction committed. Enforcement at the AS and verification at the RS are two distinct milestones.

### 12.1. Repeated revocation commands must be safe

An event may be processed multiple times due to queue retries:

```text
event_id = "security-incident-123/revoke-session-456"
```

Processing must be **idempotent**: repeating the same revoke command does not mint new tokens, lower security epochs, or accidentally re-enable clients. You can use `event_id`, revisions, and audit tables to prevent unintended duplicate side effects.

Never use an automatic "undo" to fix false positives by switching a revoked token back to `ACTIVE`. Safe recovery typically means **minting new tokens via a valid grant**.

### 12.2. Revoking during token issuance

```text
09:05:00.000 AS instance A bắt đầu refresh RT1
09:05:00.010 Admin disable client / revoke grant
09:05:00.020 AS instance A chuẩn bị ghi AT2/RT2
```

If the AS only checks the grant at the beginning of the request, new tokens can be issued after revocation already committed. You need a state check **near commit time** via transactions/versions/CAS or an equivalent mechanism.

With multi-system stores (Redis + SQL + event bus), an atomic Redis operation **does not by itself create a cross-infrastructure transaction**. Designate a canonical state source and verifiable compensation/recovery mechanisms.

## 13. Introspection cache: why can revocation reach the RS slowly?

The RS can cache `active:true` responses to avoid calling the AS on every request. When a token is revoked at the AS, **cached positive entries do not automatically disappear** without invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Attacker
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant E as Risk Engine
    C->>R: AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>K: Cache positive TTL=20 giây
    E->>A: Xác nhận leak, revoke AT1
    A->>A: Commit REVOKED
    C->>R: Dùng lại AT1
    R->>K: Cache lookup
    K-->>R: active=true còn TTL
    Note over R: Có thể còn chấp nhận nếu policy cho phép
    R->>A: Introspect sau TTL hoặc cache invalidation
    A-->>R: active=false
    R-->>C: 401 invalid_token khi phù hợp
```

A useful positive TTL bound:

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - current_time))
```

If a token has 4 seconds remaining until `exp`, the cache must not retain a positive result for 20 seconds. If the AS does not provide `exp`, the RS needs a strict contract TTL or must reject when policy mandates absolute expiry.

### 13.1. Mechanisms to reduce revocation latency

| Mechanism | Advantage | Limitation |
|---|---|---|
| **Short introspection TTL** | Easy to understand, reduces stale positive duration | Increases AS QPS/latency |
| **Push invalidation** | Can react early to revocations | Must authenticate events, handle loss/reordering, support replay/recovery |
| **RS re-checks sensitive requests** | Shrinks abuse window on critical operations | Increases AS dependency, latency |
| **Central gateway checks tokens** | Policies can be centralized | Risks bypass or multi-layer caches |
| **Epoch/version check on verification path** | Useful for revoking token sets | Needs consistent state source |
| **Short access token TTL** | Limits natural lifetime of tokens | Does not replace emergency revocation; increases refresh frequency |

**Revocation SLO** must account for time from receiving a trusted revocation request until requests using old credentials are rejected, covering **AS store → replication → introspection → RS/gateway cache → in-flight requests**.

### 13.2. Do not reuse caches in the wrong context

Cache keys must not rely solely on the token string if the AS returns caller-dependent metadata. Bind to **trusted issuer/AS, Resource Server/audience, and policy version**, avoiding sharing Orders API introspection results with the Payments API.

Avoid raw bearer tokens in cache keys, metric labels, or logs. Use HMACs/fingerprints with proper key management and access controls.

## 14. When the AS or token store suffers an outage

An important distinction:

- **AS returns `active:false` after verification:** token is not accepted.
- **AS cannot verify due to timeout/`5xx`/store outage:** no fresh result exists.

| Scenario | Classification | Safe RS handling |
|---|---|---|
| HTTP 200 introspection, `active:false` | Inactive token | Reject, typically HTTP 401 |
| HTTP 200, `active:true`, insufficient aud/scope | Insufficient permission | 401 or 403 depending on specific condition |
| HTTP 401 from introspection | **RS** credentials with AS may be wrong | Integration error, do not conclude user token revoked |
| HTTP 429/5xx or timeout | No fresh verification data | Unexpired positive cache if policy permits; otherwise **fail closed** |
| KV key missing and AS verifies successfully | No token record exists | May be `active:false` |
| KV timeout | Unknown whether token has a valid record | Service error, do not assume `active:false` |
| RS cache TTL expired | Stale result no longer permitted | Never extend merely due to AS outage |

When no reliable unexpired cache exists, the RS should return an appropriate service error, such as `503 Service Unavailable`, instead of accepting the token or faking `invalid_token`. **Fail closed does not mean every case must return 401**.

### 14.1. Revoking when the state system is unavailable

If a revoke command to the AS fails due to a store outage, **never report definite success**. Pre-designed interim measures can be activated:

- Block at the gateway using a sufficiently trusted denylist/epoch.
- Temporarily disable client/token issuance via another control plane if appropriate.
- Reduce or disable positive cache usage on high-risk paths.
- Persist the revocation command in a durable queue with `PENDING` status, idempotent retries, and monitoring.
- Escalate the incident when blocking effectiveness cannot be confirmed within SLO.

**An unprocessed revocation queue is not a revoked token.** Dashboards must distinguish `REQUESTED`, `COMMITTED`, `PROPAGATING`, and `VERIFIED`, or equivalent states.

## 15. Choosing HTTP errors for Resource Servers and applications

When a bearer access token is revoked, the RS can respond per RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

If the token is confirmed active by the AS, matches audience, yet lacks scope permission:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

When the AS is unavailable and the RS has no valid cache remaining:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

**Do not disclose investigation details** in responses, e.g., `"device x suspected compromised"`, responsible owner, or SIEM source. Use correlation IDs to support investigation inside restricted-access audits.

### 15.1. How should clients react when AT is revoked?

- On `401 invalid_token`, the client may attempt fetching a new AT **once** if a valid grant/RT remains and policy permits; never retry infinitely.
- If the grant/RT family was also revoked, the token endpoint may return `invalid_grant`; transition to re-authorization or account recovery support.
- `403 insufficient_scope` is not a signal to "keep refreshing the same RT for higher privileges."
- `503` due to outage should not make the client wipe valid sessions or repeatedly prompt for passwords.
- For business requests with side effects, retries must honor **idempotency**; never blindly re-submit payment commands.

## 16. Real-world scenario 1: bearer access token leaked in logs

Platform has `Orders Portal`, `Orders API`, AS, and opaque access token AT1:

```text
AT1: opaque bearer credential
aud: orders-api
scope: orders:read
exp: 09:30:00 UTC
AS introspection cache policy tại RS: tối đa 15 giây
```

Operations detects AT1 written verbatim into an unprotected log at **09:20:00 UTC**.

| UTC milestone | Action | Expected state |
|---|---|---|
| 09:20:00 | Confirm real log, link token via trusted fingerprint | Create security event scoped to AT1 |
| 09:20:03 | AS marks AT1 `REVOKED` or equivalent tombstone | Fresh introspection `active:false` |
| 09:20:04 | Emit invalidation to Orders API/gateway if available | Shrink positive cache window |
| 09:20:05 | Test introspection directly from authorized caller | Receives `active:false` |
| 09:20:07 | Probe requests across all relevant Orders API paths | Receives 401, AT1 cannot be used |
| 09:20:15 | Old cache TTL expires assuming no invalidation | Designed positive cache window ends |
| Post-incident | Redact logs, check log permissions, assess whether RT/grant affected | Fix root cause, not just one-off revoke |

These milestones are **illustrative progress and expectations**, not default guarantees of OAuth or Redis. If the RS has multi-layer caches with TTLs longer than 15 seconds, verification must inspect all those layers.

### 16.1. Should the refresh token also be revoked?

If **only AT1** leaked in logs while the client backend and RT stayed protected, you can start by revoking AT1. If logs also contain refresh requests, client secrets, multi-session bearer tokens, or signs of account compromise, expand to **RT family/grant/client** per risk policy.

**Do not equate "one leaked token" with "every user credential leaked"** without assessment. Yet also do not revoke too narrowly when an attacker can keep minting new tokens.

## 17. Real-world scenario 2: refresh token reuse detected

Client `mobile-orders-app` uses RT rotation. The AS accepted RT7 and issued RT8. Later RT7 is re-submitted via a request violating policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Mobile Client
    participant A as Authorization Server
    participant S as Refresh Family Store
    participant X as Reuse Attempt
    C->>A: Refresh RT7 hợp lệ
    A->>S: Atomic mark RT7 CONSUMED, RT8 ACTIVE
    S-->>A: Commit OK
    A-->>C: AT8 + RT8
    X->>A: Gửi lại RT7
    A->>S: Kiểm tra RT7 = CONSUMED
    S-->>A: Reuse detected
    A->>S: Revoke RT family theo policy
    A-->>X: invalid_grant hoặc lỗi phù hợp
    A->>A: Security event và audit
    Note over A: Cân nhắc AT còn active thuộc grant/family
```

**Potentially appropriate response:** invalidate the RT family, investigate session/device, consider revoking ATs from the family, and require re-authorization. Handle false positives from multi-tab/multi-instance concurrency, yet **never ignore evidence of a consumed RT being reused**.

### 17.1. Limit unnecessary blast radius

If only one session on one device uses a dedicated RT family, do not auto-revoke **all sessions across all devices** absent broader account takeover evidence. If signs of account compromise already exist, expand scope per policy with auditing.

## 18. Real-world scenario 3: partner client credential leaked

Partner `partner-sync` uses `client_credentials` to request access tokens for `Inventory API`. Security detects the private key/client secret leaked and signs of token issuance from unfamiliar infrastructure.

Revoking only the current AT is **insufficient**, because the attacker can keep calling the token endpoint to mint new ATs while the client credential remains valid.

An appropriate runbook:

1. Confirm client registration and when the credential leaked.
2. **Disable or invalidate the client credential** to block new issuance.
3. Revoke still-active ATs from the client if the incident demands immediate cutoff; use epoch/grant-state gating if volumes are large.
4. Rotate credentials/keys, review mTLS/`private_key_jwt` config and client permissions.
5. Verify whether regional APIs/gateways still accept old tokens.
6. Analyze data access/scope/audience during the suspect window.
7. Re-enable upon approval; **never resurrect old tokens**.

With a model checking only `client.status=DISABLED` at introspection, **re-enabling can make unexpired old tokens active again**. You need tombstones or **irreversible security epochs** if policy mandates pre-incident tokens remain permanently invalid.

## 19. Authorization and auditing of revocation commands

A broad revoke command can have major impact. The revocation capability itself needs protection:

| Actor | Capabilities to grant | Limits |
|---|---|---|
| Valid OAuth client | Revoke tokens/grants it is authorized to manage per RFC 7009 | Never revoke another client's tokens |
| Resource owner/user app | Log out devices, disconnect apps via authenticated flow | Never act on another user's sessions |
| Risk engine | Trigger actions per policy/authenticated events | Thresholds, maximum scope, idempotency, and audit |
| SOC/on-call | Emergency revocation after verification | Escalation/two-person rule for broad scope when needed |
| Platform administrator | Manage policies/credentials with proper authority | Never use global privileges for minor events |
| Resource Server | Normally **checks** state, does not arbitrarily manage all tokens | Introspection credentials grant only needed permissions |

### 19.1. What must audits record?

- `event_id`, `incident_id`, and event source.
- Signal type, confidence level, and policy decision.
- Scope: token fingerprint, RT family ID, grant ID, client ID, verified session/tenant.
- Actor or service authorized to issue the command; approvals if any.
- Before/after state and version/revision used at commit point.
- Request time, commit time, invalidation time, and **first RS rejection time**.
- Verification results per API route/region, blockers, or mitigations.
- Root cause and recovery actions.

**Never log raw access/refresh tokens, client secrets, private keys, DPoP proofs, or Authorization headers.** Use fingerprints/HMACs for correlation, segregate audit read access, and set retention per legal/internal policies.

### 19.2. Defending detection systems against abuse

The risk engine can become a DoS vector if event sources are spoofed. You must:

1. Verify source, signatures/authentication channels, and event schema.
2. Deduplicate `event_id`, enforce ordering/revision control.
3. Block events from low-confidence-only sources from revoking an entire tenant.
4. Rate/volume limit revocations per policy, while avoiding delaying confirmed critical incidents if an emergency path exists.
5. Monitor false-positive rates and appeal/recovery capability.

## 20. Fault tolerance of the detection and revocation pipeline

In a distributed system with event queues, stores, and caches, a revocation command can traverse multiple steps:

```text
Detector -> Risk decision -> Revocation service
         -> Token/grant store commit
         -> Invalidation event
         -> AS instances / Gateway / Resource Server
         -> Verification and audit
```

Statuses should be tracked separately:

| Example status | Meaning | Permitted to claim? |
|---|---|---|
| `DETECTED` | New risk signal arrived | **Not yet** revoked |
| `DECISION_APPROVED` | Policy or authorized person approved | **Not yet** sure store persisted |
| `REVOCATION_COMMITTED` | Authoritative state source saved revoke | AS can return inactive when reading right state |
| `INVALIDATION_DISPATCHED` | Cache purge event sent | **Not yet** sure all consumers received |
| `ENFORCEMENT_VERIFIED` | Verified scoped RS paths within SLO | Blocking evidence exists for tested scope |
| `FAILED_OR_DEGRADED` | A step failed or SLO violated | Must report incident, never paint status as success |

Queue **at-least-once delivery** can produce duplicate events; handlers should be idempotent. **Out-of-order delivery** can make caches receive old events after new ones; use monotonic revisions/versions or final-state synchronization mechanisms.

### 20.1. Be careful with "best effort" cache invalidation

If an invalidate event is lost, RSs can accept tokens until TTL expires. Thus **a finite positive TTL remains necessary** even with push invalidation. If the security SLO requires less than the fallback TTL, add stronger synchronization/verification paths rather than assuming events always arrive.

### 20.2. Snapshot restores and resurrected tokens

```text
10:00  Backup: token AT1 = ACTIVE
10:05  Security event: revoke AT1
10:10  Restore backup từ 10:00
10:11  Nếu không có revocation log/epoch bền vững, AT1 có thể ACTIVE lại
```

This is especially dangerous during incidents. You need **revocation tombstones, durable event logs, security epochs from an independent source, or a workflow locking all potentially affected tokens upon restore**, depending on architecture. Never restore an old backup and turn introspection back on without checking for token resurrection.

## 21. Pseudocode: risk evaluation and revocation execution

The example below is an **architectural model** only, not production code and not a replacement for reviewed security policies:

```text
handle_security_signal(signal):
    if not authenticate_event_source(signal):
        reject_untrusted_signal()
        return

    if already_processed(signal.event_id):
        return previous_result

    context = correlate_signal_to_token_family_grant_client(signal)
    if context is ambiguous:
        record_for_investigation()
        apply_narrow_non_destructive_controls_if_authorized()
        return PENDING_REVIEW

    risk = assess_confidence_severity_and_blast_radius(signal, context)
    if risk.requires_manual_approval:
        return PENDING_APPROVAL

    target = choose_smallest_sufficient_revocation_scope(risk, context)

    result = commit_irreversible_revocation(
        target,
        reason_code=risk.reason_code,
        expected_revision=context.state_revision,
        event_id=signal.event_id
    )

    if not result.committed:
        raise_incident_and_retry_safely()
        return FAILED_OR_PENDING

    enqueue_authenticated_invalidation(target, result.new_revision)
    verify_denial_via_trusted_introspection_and_api_paths(target)
    return COMMITTED_WITH_VERIFICATION_STATUS
```

### 21.1. Example risk-based policy

```yaml
# Policy minh họa; KHÔNG phải cú pháp OAuth chuẩn.
rules:
  - event: confirmed_access_token_exposure
    confidence: high
    action: revoke_specific_access_token
    verify_enforcement: true

  - event: refresh_token_reuse_after_rotation
    confidence: high
    action: revoke_refresh_family
    consider_related_access_tokens: true

  - event: unverified_ip_change
    confidence: low
    action: monitor_or_step_up
    auto_revoke_all_user_sessions: false

  - event: confirmed_client_private_key_compromise
    confidence: high
    action: disable_client_and_revoke_affected_grants
    require_recovery_approval: true
```

**Do not deploy this template without aligning semantics across AS, SIEM, and incident response teams.** The example shows policies must distinguish **evidence**, **scope**, **action**, and **required verification level**.

## 22. Risk-triggered revocation test matrix

Tests must run end-to-end across **risk engine → AS/token store → introspection → RS/gateway**, not just checking a `REVOKED` flag in the database.

| Test case | Scenario | Expectation |
|---|---|---|
| Proven leaked AT | Fingerprint links accurately to AT1 | Revoke AT1, fresh introspection `active:false` |
| Isolated IP signal | User switches IP via mobile/VPN | Does not auto-revoke whole account on low-evidence rule |
| Forged event | Unauthorized caller submits incident | Reject event, no token state change |
| Duplicate event | Same `event_id` arrives three times | Idempotent revocation, no unbounded side effects |
| Out-of-order event | Old revision event arrives after new | Does not restore revoked token state |
| Unknown token at revoke endpoint | Token nonexistent yet caller valid | RFC 7009 may return 200, no token existence leak |
| Unauthorized client | Client A tries to revoke client B's token | Rejected per client ownership/authorization |
| Revoke AT only | Same-grant RT valid per policy | Do not assume RT auto-revoked; test cascade policy |
| Revoke RT | Related ATs already issued | Verify AS policy on invalidating or keeping old ATs |
| RT reuse after rotation | Consumed RT1 re-submitted | Reuse detected, family handled per policy |
| Refresh concurrency | Two tabs concurrently send RT1 | Does not issue two new RTs; audit separates race/replay |
| Client credential compromise | Secret/key leaked and AS disables client | No new ATs issued, old ATs handled per policy |
| Re-enable client | Pre-incident tokens still have `exp` | Do not resurrect if policy is irreversible revoke |
| DPoP proof replay | Duplicate `jti`/wrong `ath` | RS rejects proof, investigates/revokes per policy |
| Wrong mTLS binding | Certificate mismatches token | RS rejects even if token active |
| Wrong scope/audience | Token active yet wrong target/permission | RS still rejects |
| Introspection inactive | AS HTTP 200 `active:false` | RS returns 401 / invalid_token when appropriate |
| Wrong RS introspection credential | AS HTTP 401 | Classify integration error, do not infer user token revoked |
| AS timeout, no cache | No fresh verification result | RS fails closed, service error |
| AS timeout, unexpired cache | Positive cache within permitted TTL | Use strictly within bounds and check policy, do not extend |
| Positive cache after revoke | 20s TTL, not yet invalidated | Measure remaining acceptance window; do not claim instant revoke |
| Lost invalidation | One RS misses event | TTL fallback and alerts/SLO must still operate |
| Multi-region replica lag | Revoke in A, introspect in B | Does not exceed committed consistency/SLO |
| Revoke concurrent with refresh | AS mints AT2 right as grant revokes | Transaction/version check blocks out-of-policy issuance |
| KV write failure | Revoke command fails to commit | Never report completed; escalation and interim controls |
| Old snapshot restore | Pre-incident snapshot holds AT ACTIVE | Revoked AT does not return active per recovery design |
| Batch revoke | Millions of ATs under one client | Epoch/grant-state gating blocks right set without unbounded scans |
| Confirmed false positive | Initial event determined not an attack | Never reactivate old revoked credentials; support safe re-issuance |
| Multi-tenant incident | Signal in tenant A | Does not affect tenant B outside approved scope |
| Log redaction | Event contains real access token | No raw tokens/secrets leaked in SIEM, queues, caches, or metrics |

## 23. SLOs, metrics, and response procedures

Do not just count `revoke` calls made. Measure **actual blocking capability** after a security decision.

### 23.1. Important metrics

| Metric | Question |
|---|---|
| `risk_event_to_decision_latency` | How long from trusted signal to decision? |
| `decision_to_commit_latency` | How long to persist revocation state? |
| `commit_to_introspection_inactive_latency` | How long until verifying AS instances report inactive? |
| `revocation_to_denial_latency` | How long until RS/gateway rejects credentials? |
| `invalidation_delivery_lag` | How delayed are cache invalidation events? |
| `revocation_failure_rate` | How many commands fail/timeout or stay pending? |
| `refresh_reuse_detected` | How many RT reuse events occur? |
| `false_positive_rate` | How many events were misjudged? |
| `forced_reauthorization_rate` | How often are users forced to re-login after revocations? |
| `client_disable_issuance_block_rate` | Is AS still issuing new tokens to disabled clients? |
| `restore_revocation_integrity_checks` | Did recovery preserve revoked states? |

With an SLO like "95% of tokens blocked within 5 seconds," specify **start milestone**, **scoped Resource Server set**, **percentile/p99 tail**, and **in-flight request handling**. A good p95 does not rule out a subset of regions accepting tokens much longer.

### 23.2. Short incident runbook

1. **Authenticate the signal:** verify event source and direct evidence.
2. **Determine scope:** fingerprint/token → session/RT family → grant → client → tenant if needed.
3. **Stop new issuance when needed:** disable client/credential or revoke grant/RT, not just deleting ATs.
4. **Persist revoke at trusted state source:** with transaction/version and audit.
5. **Invalidate caches/propagate revision** using authenticated events.
6. **Verify actual denial:** introspection and requests across relevant RSs/regions.
7. **Eliminate leak source:** logs, secrets, client devices, configs, or compromised hosts.
8. **Controlled recovery:** issue new credentials, rotate keys, re-authenticate if needed.
9. **Post-incident review:** false positives, SLOs, abuse window, and regression tests.

## 24. Common misconceptions

**"The token hasn't expired yet so it can't be revoked."** Wrong. Revocation can turn a token `active:false` prior to `exp` per AS policy.

**"Simply writing `REVOKED` at the AS makes every API block immediately."** Wrong. Introspection caches, replicas, and in-flight requests introduce lag; verification is required.

**"HTTP 200 from the revocation endpoint proves the token is blocked globally."** Wrong. It reflects endpoint processing, not test results across all RSs/caches.

**"Revoking a refresh token surely invalidates all already issued access tokens."** Not automatically. RFC 7009 has recommended rules and cascade options, yet specific policies must be checked.

**"Refresh token reuse always proves an attacker."** Not absolutely: client concurrency/timeouts/rotation races can also cause reuse. Still enforce replay policies and investigate.

**"One strange IP should revoke all sessions of a user."** Not necessarily. IP changes have many legitimate causes; weigh evidence and false-positive impact.

**"DPoP/mTLS needs no revocation."** Wrong. Tokens and keys/certificates can still leak together or lose permission to be used.

**"Disabling a client automatically revokes all old ATs under standard OAuth."** Wrong. An AS policy linking client state and token/grant state is required.

**"Re-enabling a client should restore all old tokens."** Unsafe during incidents. Use epochs/tombstones or fresh issuance to avoid resurrecting revoked credentials.

**"Not finding a token in KV and KV timeout are the same."** Wrong. Key missing may be an inactive token; timeout means no fresh verification result.

**"Fail closed means every error must return 401 invalid_token."** Wrong. Introspection outages usually require service errors like `503`, avoiding faking token info.

**"Revoking one access token strips all permissions across all tenants."** Not by default. Action scope must be defined and checked to avoid impacting other tenants.

**"Storing raw bearer tokens in audits makes lookup easier."** Dangerous. A leaked audit turns into a new token stash; use fingerprints/HMACs and restrict access.

## 25. Risk-triggered revocation design checklist

1. **Define a signal catalog** and confidence levels: token leak, RT reuse, client secret compromise, anomalous behavior, user reports.
2. **Never auto-revoke broadly on weak signals**; validate events, correlate, and review when needed.
3. **Define blast radius** for AT, RT family, grant, client, session, account, and tenant.
4. **Establish explicit cascade policies** for RT → AT and AT → RT revocation, rather than relying on assumptions.
5. **Support RFC 7009** when appropriate, protect the revocation endpoint, and never disclose token existence.
6. **AS manages opaque token state** via token store/fingerprints, revoke flags, tombstones, or epochs.
7. **Never reactivate revoked credentials** during recovery or re-enable; issue valid new tokens.
8. **Implement atomic refresh rotation** and replay detection per RFC 9700/applied profile.
9. **Verify sender constraints** of DPoP/mTLS; never downgrade on proof failures.
10. **Commit revokes consistently** with client/grant state; handle issuance/refresh races.
11. **Separate requested/committed/verified states** to avoid reporting success before RSs block.
12. **RS uses trusted introspection** and `active:false` to reject; still verifies scope/audience/exp/permissions when active.
13. **Bound introspection cache TTL**, never exceeding `exp`; support authenticated invalidation and versioning.
14. **Measure revocation-to-denial latency** across gateways/RSs/regions and in-flight requests.
15. **Fail closed when AS/store errors** and no unexpired cache exists; distinguish outages from inactive tokens.
16. **Create audits sufficient for investigation without logging raw tokens**, secrets, or DPoP proofs.
17. **Protect revocation permissions** per least privilege, with special approvals for broad-impact events.
18. **Test recovery/failover/restore**, preventing revoked tokens from reviving from old snapshots.
19. **Provide a user recovery path** once false positives/incidents are resolved, without reviving old tokens.
20. **Test end-to-end** including positive/negative cases, RT replay, cache delays, multi-region, and infra outages.

## 26. Conclusion

**Risk-triggered revocation** is the capability to turn **incident evidence** into a **properly scoped and timely token/grant/client invalidation decision**, without waiting for access tokens to expire naturally. With **opaque access tokens**, the Authorization Server can persist revocation state and let Resource Servers verify via **introspection `active:false`**, while still handling **positive caching, replication lag, race conditions, and failure recovery**.

A secure design combines **evaluating trusted signals, picking a right-sized blast radius, RFC 7009 revocation, RFC 7662 introspection, refresh token rotation/replay detection, DPoP/mTLS protection when present, revocation epochs/tombstones, fail-closed behavior, and verifiable auditing**. The ultimate goal is not merely "having called the revoke API," but ensuring **at-risk credentials are genuinely no longer accepted by Resource Servers within the published SLO**, while curbing false positives and maintaining a safe recovery path.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage, `invalid_token` and `insufficient_scope`); **RFC 7009 (OAuth 2.0 Token Revocation)**; **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9449 (Demonstrating Proof-of-Possession — DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
