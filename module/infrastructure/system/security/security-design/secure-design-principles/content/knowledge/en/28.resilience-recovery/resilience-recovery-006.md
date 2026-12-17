# Sessions and Tokens After an Incident

A system may restore its databases, restart APIs, and route traffic to a standby region, yet still **not be safe to serve** if old login sessions and tokens continue to be accepted improperly. When an account is compromised, a signing key leaks, an authentication system fails, or data is restored from an older backup, the critical question is: **who is still allowed access, with what evidence, for how long, and under what revocation state?**

**Sessions and Tokens After an Incident** belongs to the **Resilience and Recovery** chapter of the **Secure Design Principles** module. This topic combines availability with secure design principles: **least privilege**, **deny by default**, **defense in depth**, **trust boundary identification**, **attack surface reduction**, and **fail-secure error handling**. The goal is not merely to bring services back online, but to prevent an incident from resurrecting revoked access.

> **Core Principle:** restoring infrastructure does not automatically restore trust in every session, access token, refresh token, or key that existed before the incident.

## Learning Outcomes

After this lesson, you can:

1. Distinguish server-side sessions, session cookies, access tokens, refresh tokens, ID tokens, and workload identity tokens during incident response and recovery.
2. Choose between **preserving validity, selective revocation, requiring re-authentication, or mass invalidation** based on incident severity and scope.
3. Design authoritative revocation state sources, session versioning mechanisms, and synchronization across caches, deployment regions, API Gateways, resource servers, and Identity Providers (IdPs).
4. Explain the revocation limits of self-contained JWTs, refresh token rotation flows, and compromised signing key handling.
5. Design safe behavior when an IdP, session store, introspection service, JWKS endpoint, or inter-region network is unavailable.
6. Test backup recovery, region failover, concurrent refresh, token replay, and auditing to ensure canceled privileges are not re-granted unintentionally.

## 1. An Incident Often Affects Multiple Layers of Authentication State

Consider an e-commerce platform where customers log in via an IdP, a Gateway receives requests, APIs validate access tokens, and a BFF stores sessions. After an incident, operations fails traffic over to a standby region using backup data created 20 minutes before the outage.

Before failover, security revoked the sessions of account `user-42` due to suspected compromise and changed the permissions of `operator-9`. If the standby region merely restores an old session/permission snapshot, the locked account may be able to **sign back in using an old cookie** or old token even though the business database recovered cleanly.

| Component | State to Distinguish | Post-Incident Risk |
|---|---|---|
| **Server-side session** | Session ID, subject, revocation state, creation time, auth level, expiration | Old backup resurrects canceled sessions; session fixation |
| **Session cookie** | Reference credential pointing to the session, protection attributes | Stolen cookie continues working if the server still accepts it |
| **Access token** | Subject, audience, scope, issuer, lifetime, proof-of-possession if any | Old JWT remains valid by signature; leaked token keeps calling APIs |
| **Refresh token** | Associated grant/session, token family, rotation history, revocation state | Old copy is used to mint new access tokens after revocation |
| **ID token** | Authentication proof for OIDC client, not API authorization | Misused as a bearer token at resource servers |
| **Signing keys and JWKS** | Key version, trust state, publication/revocation timestamps | Resource servers keep trusting a leaked key or fail to adopt the new key |
| **Workload/service token** | Machine identity, scope, certificate/credential, TTL | Compromised service continues acting on behalf of a recovered workload |
| **Policy/permission cache** | Roles, groups, revocation markers, policy version | Allows requests based on stale information |

**Do not equate token expiration time with account safety status.** An unexpired JWT may have to be rejected immediately due to compromise; an unexpired cookie may point to a canceled session. Conversely, if the IdP temporarily loses connectivity, already-authenticated sessions may continue for a limited time **only if the policy and verification mechanisms remain trustworthy**.

## 2. Distinguishing Credential Types and Revocation Mechanisms

| Type | Who Issues / Stores? | How Resource Servers Verify | Revocation Mechanisms to Account For |
|---|---|---|---|
| Session ID in cookie | Application/BFF; state lives server-side | Look up session, check expiry, revocation, principal, auth level | Delete/invalidate session record or increment security version |
| JWT access token | Authorization Server/IdP | Verify signature, issuer, audience, timestamps, scope, and policy | Short TTL; revocation state/epoch/introspection if early revocation is needed |
| Opaque access token | Authorization Server | Query introspection or state from an authoritative source | Authorization Server marks inactive; requires sufficiently fresh checks |
| Refresh token | Authorization Server | Sent only to token endpoint by valid client/grant | Revoke grant/token family, rotation, and replay detection |
| ID token | OpenID Connect Provider | Client validates per OIDC, audience is the client | Not used to call APIs; manage login session separately |
| Client credentials / workload token | IdP/workload issuer | Verify workload identity, audience, scope, TTL | Revoke credential/permissions, keys/certificates, and outstanding tokens |

**Logout, revoke, and expire are three different actions.** A user clicking logout ends the session the application knows about; revocation is a system decision to no longer accept a credential; expiration is the time boundary baked in at issuance. Logging out at a BFF does not automatically invalidate a JWT already issued to a third-party API unless a linked revocation mechanism exists.

### 2.1. Request Flow After Recovery

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as BFF / Session PEP
    participant S as Session Store
    participant A as Resource API
    participant R as Revocation / Policy State
    U->>B: Session cookie + request
    B->>S: Lookup session, expiry, revoked, auth epoch
    S-->>B: Current trusted state
    alt Session canceled, expired, or unverifiable
        B-->>U: Reject / require re-authentication
    else Session valid
        B->>A: Audience-scoped access token over TLS
        A->>A: Verify issuer, signature, exp, aud, scope
        A->>R: Check revocation state if policy requires
        R-->>A: Current epoch / state / permissions
        alt Credential valid and authorized
            A-->>B: Scoped result
            B-->>U: Response
        else Token revoked or conditions unmet
            A-->>B: 401 / 403
            B-->>U: Re-authenticate / deny
        end
    end
```

The diagram shows one **architectural approach**. Other systems may use opaque tokens with introspection, or locally verified tokens paired with synchronized revocation data. The mandatory point is that **post-incident trust state must never be overwritten by an old snapshot without controls**.

## 3. Classify the Incident Before Deciding to Keep or Revoke Sessions

Not every buggy deployment requires forcing every customer to log in again. Conversely, restarting services is never enough after a token signing key leaks.

| Incident Type | Risk to Sessions/Tokens | Initial Response Direction |
|---|---|---|
| API or infrastructure region outage, no evidence of identity compromise | Usually loss of verification or synchronization capability | Keep valid sessions if auth/revocation state remains trustworthy; verify consistency before accepting traffic |
| Session store lost/restored from backup | Snapshot may contain already-revoked sessions | Reconcile revocation/epoch and prevent stale snapshots from recreating access |
| Single account compromised or cookie/session stolen | Specific credential compromised | Revoke account's sessions/grants; require re-authentication, review associated devices and tokens |
| Refresh token reuse/replay detected | A branch of the token family may be stolen | Revoke the token family/grant per policy, force re-login |
| Access token signing key or IdP compromised | Forged tokens may be minted within the key's scope | Isolate issuer, rotate key, untrust leaked key per emergency plan, revoke/screen affected tokens |
| Workload secret/certificate leaked | Service impersonation or privilege escalation | Revoke/replace credential, reduce workload privileges, inspect issued tokens and impact |
| Permission changes/account locks before failover | Permission data in standby region may lag | Prefer latest permission/revocation state or deny sensitive operations when uncertain |
| IdP/introspection/revocation store outage | Cannot verify certain credentials or conditions | Bounded degraded policy for low-risk flows; deny operations needing fresh decisions |

**Choose the smallest scope that still preserves safety**: depending on evidence, you may invalidate one session, all sessions of one user, one OAuth grant, all tokens signed by a specific key, or all sessions across a system. Too broad a scope hurts availability; too narrow a scope leaves unauthorized access open.

## 4. Server-Side Session Revocation Model

For server-side sessions, cookies usually carry an **unpredictable random session ID**, while the server holds authentication state. At each decision point, the service should check:

1. Does the session ID exist and fall within its valid time bounds?
2. Is the session marked `revoked`, `disabled`, or `locked`?
3. Is the owning user/workload still active and currently authorized for this action?
4. Does the session still satisfy `auth_time` and MFA requirements for sensitive operations?
5. Is the session valid under the currently enforced **security epoch/session version**?

### 4.1. Security Epoch to Invalidate All Old Sessions

One design stores the following in a trusted source:

```text
UserSecurityState:
  userId = "user-42"
  sessionEpoch = 12
  accountDisabled = false

Session:
  sessionIdHash = "<hash-identifier>"
  userId = "user-42"
  issuedEpoch = 11
  expiresAt = "<trusted-expiry>"
  revoked = false
```

Even if a session is restored with `revoked=false`, it is still rejected because `issuedEpoch != sessionEpoch`. When all sessions for a user must be invalidated, increment the epoch atomically in the **authoritative store** rather than relying on finding and deleting every scattered session record.

**Critical condition:** the epoch must be persisted durably and must never **decrease due to a restore**. If the epoch store itself is restored from the same old backup, this technique fails; an independently protected revocation log/source, a newer checkpoint, or a decision to force re-authentication for unverifiable scopes is needed.

### 4.2. Session Cookie Protection Layers

- Sensitive cookies require `Secure` and `HttpOnly`; set `SameSite` appropriately for the authentication flow and CSRF defense.
- Store only the session identifier in the cookie, avoiding self-asserted personal data or roles; validate session state server-side.
- Rotate the session ID after login, privilege elevation, or trust-level changes to mitigate *session fixation*; verifiably invalidate the old ID.
- Apply idle timeouts and absolute lifetimes commensurate with risk; do not treat browser cookie renewal as sufficient if the session was revoked server-side.
- On logout or revocation, invalidate server-side and clear the cookie on the client. Clearing the cookie **alone** does not prevent a stolen copy from still being sent.
- Limit concurrent sessions if policy requires; log session creation, termination, and anomalies without logging raw cookies or session IDs.

Anti-CSRF tokens and `SameSite` cookies do not replace authentication or authorization. CSRF protections must match application flows and must not be weakened simply because services are recovering from an incident.

## 5. Access Tokens: Why Short Expiration Is Not Immediate Revocation

A JWT access token typically self-contains `iss`, `sub`, `aud`, `exp`, and permission/role claims. If a Resource API only validates signature and expiration, a leaked token can remain usable until `exp`. Logging out or removing permissions at the IdP **does not alter already-issued JWT payloads**.

Explicitly choose among these mechanisms:

| Mechanism | Benefit | Limitation / Cost |
|---|---|---|
| Short-lived access token, no online revocation check | Resource server validates locally, low latency | Cannot revoke immediately before `exp` without additional controls |
| Introspection/opaque token | Status can be verified by Authorization Server at call time | Depends on network and Authorization Server availability; caches require bounded TTL |
| Revocation list by `jti`/grant/session | Rejects specific tokens before expiry | Must protect, synchronize, and bound cache staleness of revocation state |
| User/grant epoch/`valid_after` | Invalidates groups of tokens issued before a watermark | Requires compatible claims (`iat` or version), clock/epoch protection, authoritative state lookup |
| Sender-constrained tokens (mTLS/DPoP where supported) | Reduces usability of stolen tokens without client key | Does not solve client key compromise; relies on proper protocol and binding verification |

For tokens carrying sensitive privileges, the system must define the **maximum acceptable revocation latency**. If revocation within seconds is required, a self-contained 1-hour JWT **does not satisfy the requirement** unless the Resource API also enforces sufficiently fresh revocation/policy checks.

### 5.1. JWT Verification Order at the Resource Server

Before using claims to grant access:

1. Verify the token matches the accepted token type; use only **pre-configured trusted** issuers, algorithms, and public keys.
2. Verify signature and allowed algorithms, resolving `kid` against trusted key sets; never fetch arbitrary keys from URLs specified inside the token.
3. Verify `iss`, API-specific `aud`, `exp`, `nbf` if present, and profile constraints such as `typ` when required.
4. Verify scope/roles alongside resource, tenant, and user/workload state permissions.
5. Apply revocation/session epoch or introspection if policy requires; confirm state freshness is sufficient.
6. Only when all conditions pass, establish the principal and execute the action.

**Decoding a JSON payload is not JWT verification.** A token with a valid signature whose `aud` targets a different API must also be rejected.

## 6. Refresh Tokens After an Incident and Replay Risk

Refresh tokens can outlive access tokens and mint new tokens; therefore, they are high-value assets during account compromise or snapshot recovery.

### 6.1. Rotation and Token Families

For appropriate clients and token types, **refresh token rotation** operates as follows:

1. Client presents refresh token `RT-1` at the token endpoint.
2. Authorization Server issues `RT-2` and **invalidates `RT-1`** per protocol/design.
3. If `RT-1` is presented again in violation of protocol, the system flags replay; per policy, it revokes the token family or entire grant and requires re-authentication.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant Store as Token Family Store
    C->>AS: Refresh with RT-1
    AS->>Store: Check active + rotate atomically
    Store-->>AS: RT-1 consumed, RT-2 active
    AS-->>C: New access token + RT-2
    Note over AS,Store: RT-1 is no longer usable
    C->>AS: RT-1 re-sent / attacker replay
    AS->>Store: Detect reuse by token family
    Store-->>AS: Replay / compromised
    AS-->>C: Reject; revoke grant per policy
```

Design for concurrency: two near-simultaneous refresh requests must be handled **atomically**. When network responses are lost, a client may not know whether the first rotation succeeded; the system must specify protocol-compliant retry/grace handling without turning the acceptance window into an uncontrolled replay window.

### 6.2. Restores Must Not Resurrect Refresh Tokens

Suppose `RT-1` was consumed and `RT-2` issued, but a standby region restores a snapshot from when `RT-1` was still active. Without newer rotation/revocation state, `RT-1` becomes accepted again and an attacker could mint new tokens.

Design solutions:

- Store token family/grant state in a consistent, durable store replicated across failure domains within acceptable RPO.
- Do not use stale *read-only* replicas as authority for minting new refresh tokens.
- Preserve sequence/version numbers or rotation and revocation event logs that can be reconciled after recovery.
- If state continuity is lost and token validity cannot be proven, **revoke the affected scope and require re-login** rather than honoring old tokens from an outdated backup.
- Assess whether tokens persist in caches, messages, logs, and data copies before reopening the token endpoint.

Refresh tokens should not be forwarded through microservice chains, written to logs, placed in URLs, or stored in job queues.

## 7. Signing Key Incidents: Rotating Keys and Untrusting Leaked Keys

Token signing keys are a special trust boundary: if a **private signing key** leaks, an attacker can mint validly signed tokens anywhere resource servers trust that key. Resetting user passwords or restarting the IdP alone is insufficient.

### 7.1. Planned Rotation vs. Compromised Key Handling

| Scenario | Approach |
|---|---|
| **Planned rotation**, old key still trusted | Publish new public key first, issue tokens with new key, retain old key for the validation window of existing valid tokens, then retire old key on schedule |
| **Suspected key compromise**, scope unclear | Isolate signing operations, investigate scope, reduce key acceptance window per risk; prepare cutover to a new key |
| **Confirmed key compromise** | Untrust the leaked key via emergency procedure, invalidate affected tokens or require re-auth, issue a new key; anticipate availability impact |

In an emergency, **do not keep trusting a leaked key merely because existing access tokens have not expired**. There must be a way to push trust updates to Gateways, APIs, and JWKS caches, along with knowing each verifier's actual TTL and refresh behavior. If resource servers keep trusting the old public key from cache for too long, rotating keys at the IdP does not stop forged tokens.

### 7.2. Secure Key Recovery Procedure

1. **Determine scope:** issuer, `kid`, applications, environments, audiences, issuance timestamps, and private key storage locations; assess whether other credentials leaked simultaneously.
2. **Stop signing capability of the compromised component:** revoke access to secret manager/KMS, lock abused pipelines, and isolate the actor.
3. **Generate a new key in an appropriate trust domain** with separate signing permissions; never copy new private keys through tickets or chat.
4. **Publish the new trust set** with provenance verification; verify verifiers receive the right key and never accept weak algorithms or arbitrary key URLs.
5. **Untrust the leaked key** at verifiers when emergency strategy requires; identify tokens/grants/sessions to revoke or re-authenticate.
6. **Resume token issuance** with the new key, monitor authentication failure rates, and test that forged/old-key tokens are rejected.
7. **Post-incident review:** signing logs, KMS permissions, deployment history, JWKS distribution paths, caches, and recurrence vectors.

Issuing new tokens must follow current authorization policies; **do not re-grant all old permissions from a snapshot** if permissions were revoked during the incident.

## 8. When the IdP, Session Store, or Revocation Service Is Unavailable

Resilience is a conditional design decision. "Temporarily allow login with unverified tokens" can turn an infrastructure outage into privilege escalation, whereas "wipe all sessions on a single request timeout" can cause a system-wide outage.

### 8.1. Decisions by Operation Type and Remaining Trust

| Activity | Required Dependencies | Behavior When Authoritative Source Is Missing |
|---|---|---|
| New login | IdP/identity source, MFA mechanism when required | Do not forge fake sessions; return temporary error and retry guidance |
| Refresh new token | Token endpoint + grant/rotation state | Do not issue new tokens if token family/grant cannot be checked |
| View low-risk content with authenticated session | Unexpired session + revocation state within policy freshness | May continue within an **approved** degradation window if verifiable and not violating revocation rules |
| Read sensitive data, export, change security settings | Principal, current permissions, trustworthy session/revocation | Deny if mandatory requirements cannot be verified |
| Modify IAM, grant admin roles, delete data | Strong authentication and fresh authorization decision | Fail closed; never bypass MFA/PDP automatically |
| Infrastructure recovery actions | Pre-prepared admin/break-glass authority | Use controlled emergency path, log, and reconcile post-incident |

**Fail closed** means not executing actions whose authorization is unproven. For already-authenticated requests where policy permits cached data, define **maximum freshness** and permitted actions; an expired cache never becomes permanent proof of access.

### 8.2. Revocation State Caching

An API using a revocation cache can reduce latency and avoid calling the IdP on every request, but must define:

- Maximum state staleness and acceptable window by operation type.
- Invalidation mechanisms when a user is locked, a token family is revoked, or a security epoch increments.
- Distinguishing "token not present in an **up-to-date** revocation list" from "unable to reach the revocation list."
- When the cache is empty or expired, which systems may deny, re-query, or degrade per policy.
- Synchronization across multiple Gateways, resource APIs, BFFs, and standby regions so Region A does not reject while Region B still permits.

Never treat a network failure while checking revocation as "token valid" when revocation checking is mandatory for that action.

## 9. Disaster Recovery and Identity State Consistency

Recovery targets include both **RTO** (Recovery Time Objective) and **RPO** (Recovery Point Objective). For authentication state, add the question: **does RPO allow resurrecting revoked sessions or tokens?**

In some systems, losing a few minutes of analytics data is acceptable; losing a few minutes of **revocation events** can replay unauthorized access. Therefore, the RPO requirements for security state can be **stricter** than those for ordinary business data.

### 9.1. Sources to Verify Before Failover

| State | Must Guarantee After Recovery |
|---|---|
| Account lock, MFA level, active status | Do not roll back to a pre-lock state or downgrade authentication |
| Revoked sessions, session epoch | Preserve latest changes or invalidate unverifiable scopes |
| Refresh token families and revoked grants | Do not mint tokens from consumed/canceled refresh tokens |
| JWKS and signing key trust status | Do not restore leaked private keys or re-trust retired keys |
| Role/policy/permission management | Removed admin privileges do not reappear |
| Clocks and TTL configurations | Do not accept expired tokens due to large clock skew |
| Audit and incident markers | Able to distinguish pre- vs. post-failover actions |

### 9.2. A Safe Failover Sequence

```mermaid
flowchart TD
    A["Incident / failover decision"] --> B["Isolate suspected sources"]
    B --> C["Restore identity + revocation + key trust"]
    C --> D{"Is trusted state verified?"}
    D -->|No| E["Invalidate untrusted scope, force re-auth"]
    D -->|Yes| F["Compare epochs, grants, policies, key versions"]
    E --> G["Test rejection of old tokens/sessions"]
    F --> G
    G --> H{"Checks pass?"}
    H -->|No| I["Keep blocked / investigate and fix"]
    H -->|Yes| J["Phased traffic opening"]
    J --> K["Monitor auth, revocation, errors, and replay"]
```

Do not open full traffic merely because DB and API are up. Run **negative tests**: revoked cookies must be rejected; old refresh tokens after rotation must not mint new tokens; tokens signed by retired keys must be rejected.

### 9.3. Active-Active: Consistency and Network Partitions

In multi-region topologies, each region may have its own session cache and verifiers. If inter-region connectivity is severed:

- Never auto-issue a lower `sessionEpoch` or overwrite newer revocation watermarks from another region.
- Changes that elevate privileges or mint new refresh tokens require synchronization/quorum strategies aligned with policy.
- Use version/sequence numbers with clear authority; on conflicting data or unknown revocation state, do not default to the permissive state.
- If low-risk requests must continue using local data, bound the duration, action types, and reconciliation upon reconnection.
- Avoid unbounded state caches without expiry; monitor replication lag and **revocation propagation lag**.

**No single consistency choice fits every endpoint.** Every case must explicitly state the risk boundary and which operations must not be served when rights cannot be affirmed.

## 10. Pseudocode: Verifying Sessions with a Security Epoch

The TypeScript below illustrates **verification logic**, not a complete library. Sessions, user security state, and caches must come from protected authoritative sources.

```typescript
type Action = "profile.read" | "orders.read" | "orders.export" | "iam.update";

async function requireSession(request, action: Action) {
  const sessionId = parseSecureSessionCookie(request);
  if (!sessionId) throw new Unauthorized("NO_SESSION");

  // Hash lookup key if storing session ID hashes; never log raw IDs.
  const session = await sessionStore.readVerifiedSession(sessionId);
  if (!session) throw new Unauthorized("INVALID_SESSION");

  const now = trustedClock.now();
  if (session.revoked || now >= session.expiresAt) {
    throw new Unauthorized("SESSION_EXPIRED_OR_REVOKED");
  }
  if (now - session.lastActivityAt > session.idleTimeoutMs) {
    throw new Unauthorized("SESSION_IDLE_TIMEOUT");
  }

  // Security state must meet freshness required for the action type.
  const security = await identityState.getCurrentState({
    subjectId: session.subjectId,
    freshness: requiredFreshness(action)
  });

  // Unknown state => disallow action requiring verification.
  if (!security || !security.trusted) {
    throw new ServiceUnavailable("SECURITY_STATE_UNAVAILABLE");
  }
  if (security.accountDisabled || session.issuedEpoch !== security.sessionEpoch) {
    throw new Unauthorized("REAUTH_REQUIRED");
  }

  if (requiresRecentMfa(action) &&
      !meetsMfaFreshness(session.authTime, session.amr, now)) {
    throw new Unauthorized("STEP_UP_REQUIRED");
  }

  // Enforce fine-grained resource permissions at the point of execution.
  return {
    subjectId: session.subjectId,
    tenantId: security.tenantId,
    authTime: session.authTime,
    securityEpoch: security.sessionEpoch
  };
}
```

This pseudocode **does not yet** check CSRF, principal-to-resource authorization, session rotation, races where a session is revoked between check and execution, or cookie-writing policies. Those must be implemented at the appropriate enforcement points. Crucially, never read client-supplied `userId`, `tenantId`, or `role` in place of verified state.

### 10.1. Revoking All Sessions Atomically

A conceptual design:

```sql
-- Increment epoch in authoritative store; record audit in same transaction.
UPDATE user_security_state
SET session_epoch = session_epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :verified_subject_id;
```

After commit, emit invalidation events to remaining caches/regions and verify synchronization lag. **Epochs only work if every critical PEP checks the latest value**; prevent stale caches from continuing to authorize access beyond policy limits.

If using JWTs carrying `iat` or a session version, a `valid_after` timestamp or version can be compared against updated state, provided clock skew, trusted issuance timestamps, and boundary comparisons are controlled. Monotonically increasing integer epochs generally avoid some time-based edge cases compared to timestamps.

### 10.2. Checking Revocation Status Before Sensitive Operations

Operations like data export or changing administrative permissions require authorization against **current principal, action, resource, and context**, even when the token already passed signature validation. If the PDP or identity state is unavailable, never return Permit from an expired cache.

## 11. Scenarios That Commonly Create Vulnerabilities During Recovery

| Mistake | What Happens? | Remediation |
|---|---|---|
| Restoring session DB without applying recent revoke events | Old sessions start working again | Authoritative epoch/revocation log; invalidate when uncertain |
| Deleting only browser cookie on logout | Attacker holding stolen cookie can still use it | Invalidate session server-side |
| Long-lived access JWT without revocation mechanism | Leaked token stays usable until expiry | Appropriate TTL, revocation/introspection/epoch per requirements |
| Allowing refresh from old token family snapshot | Replay of already-rotated refresh tokens | Sync durable state or force re-auth on data loss |
| Rotating signing key while verifier caches still trust leaked key | Forged tokens still pass signature verification | Trust distribution plan and verify verifiers dropped old key |
| Skipping `aud` check because IdP is degraded | Token meant for another service can call API | Never bypass validation |
| Letting session cache live forever while IdP is down | New locks/permission removals never take effect | Action-based freshness/TTL; deny once window expires |
| Rehydrating tokens from queues or logs after restart | Credentials leaked or reused improperly | Do not store tokens in messages, do not log credentials |
| Restoring admin account with old roles | Revoked privileges reappear | Restore trusted policy and audit; verify before opening control plane |
| Opening traffic with drifted clock in standby region | Expired or not-yet-valid tokens accepted | Sync clocks, enforce `exp`/`nbf` and small intentional skew |
| Failover path uses shared credential with no TTL | Emergency path becomes permanent privileged account | Scoped break-glass, audit, rotate after use |
| Failing to distinguish `401` and `503` | Hard to diagnose IdP outage, clients flood retries/logins | Report accurate error cause and enforce bounded backoff |

## 12. Phased Incident Response Procedure

For incidents affecting sessions/tokens, a runbook can be structured as follows:

### Phase 1 — Scope and Contain Abuse

1. Identify **affected assets:** clients, users, tenants, IdP, issuer, signing keys, token endpoints, session stores, deployment regions.
2. Record detection timestamp, indicators of token/key compromise, scope of potential forged tokens or refresh token replay.
3. Isolate compromised credentials/endpoints, revoke or narrow identified sessions/grants; reduce attack surface.
4. Preserve forensic evidence under proper permissions and procedures; **never write more secrets into tickets or logs**.

### Phase 2 — Restore Authority

1. Restore identity verification sources, revocation state, grants/token families, and policies from verifiable sources.
2. If keys leaked, rotate and untrust keys according to incident severity; verify verifiers/JWKS/caches.
3. Identify sessions whose validity cannot be proven and prepare re-authentication for the necessary scope.
4. Verify admin privileges, workload credentials, and break-glass paths without relying on stale permission snapshots.

### Phase 3 — Controlled Service Restoration

1. Run **positive tests:** new sessions with valid permissions access the right APIs and tenants.
2. Run **negative tests:** canceled sessions, refresh token replays, wrong-audience tokens, retired keys, and revoked permissions are all rejected.
3. Open traffic in stages; monitor `401/403/503` rates, token exchange/refresh rates, revocation latency, and replay detection.
4. Prevent clients from simultaneously refreshing/logging in and overwhelming the IdP; apply rate limits, retry budgets, exponential backoff, and appropriate user guidance.

### Phase 4 — Reconciliation and Improvement

1. Cross-check sessions/tokens used during the suspect window against business audit events.
2. Identify unauthorized access, privilege changes, or data exports requiring further investigation.
3. Verify backup/restore, security state RPO, revocation propagation time, and measured key rotation capability.
4. Update playbooks, tests, and system permissions; close any validation-bypass paths discovered.

Do not treat successful user re-login as proof that the entire incident is over: workload tokens, API accounts, webhooks, and long-lived tokens in downstream systems must be assessed separately.

## 13. Post-Incident Monitoring and Auditing

Key signals to watch:

| Group | Metrics/Events to Monitor | Why |
|---|---|---|
| Session | Active/revoked sessions, force logouts, session epoch mismatches | Detect old sessions still being accepted |
| Token | Refresh success/failure, reuse detection, revoked grants | Detect replay and rotation failures |
| Trust/key | Active issuer/`kid`, JWKS errors, verifiers still trusting old keys | Confirm key rotation actually completed |
| Authorization | `401`/`403` by action, tenant, system | Distinguish authn/authz and impact on legitimate users |
| Dependency | IdP latency, token endpoint errors, introspection failures, revocation store lag | Detect insufficiently fresh decision sources |
| Recovery | Inter-region state sync duration, sessions rejected due to stale snapshots | Measure risk of resurrecting canceled permissions |
| Abuse | Token used from anomalous location, concurrent refreshes, same credential in multiple locations | Prioritize account-takeover investigation |

Logs should record **subject ID, sensitivity-reduced session/grant identifier, issuer, `kid`, action, resource, policy version, decision, trace ID, and timestamp** where appropriate. Never log raw cookies, refresh tokens, access tokens, private keys, or MFA codes. Identifiers that can link back to users still require access control, retention management, and protection per data policy.

If the incident involves the IdP or audit permissions, protect and reconcile logs independently so a highly privileged attacker cannot erase traces. Log protection policies must not themselves become a new source of outage during recovery.

## 14. Architecture Exercise: Failover After Detecting Refresh Token Compromise

**Context:** A SaaS platform spans two regions, A and B. Region A is the primary writer for refresh token families; Region B replicates data every minute. At 10:03 the system detects replay of customer Lan's `RT-17`, revokes the token family, and increments `sessionEpoch` from 7 to 8 in A. At 10:03:30 Region A loses power. Region B recovers from a 10:02:30 snapshot and therefore still records `RT-17` as active and `sessionEpoch=7`.

**Question:** If DNS cuts over to B immediately, what happens if the attacker uses `RT-17`? What must the system do to prevent this without forcing all customers to log in again unnecessarily?

One approach:

1. Do not bring B's token endpoint and sensitive APIs into full service while grant/epoch freshness **has not been verified**.
2. Read revocation events from an independent authoritative log/store or confirmed replication source; ensure the 10:03 event is present in B.
3. If Lan's state segment cannot be recovered, revoke Lan's grants/sessions and require re-authentication; keep other sessions if independent grounds for trust exist.
4. Reject `RT-17` and refresh tokens from the canceled family even though B's snapshot marks it active; determine user permissions using the latest epoch.
5. Run negative tests in Region B before opening traffic; monitor refresh reuse and revocation lag after failover.

**Takeaway:** restoring from backup can age security state backward. Failover procedures must **prove the freshness of revocation state or invalidate uncertain scopes**.

### 14.1. Minimum Test Matrix

| Test Case | Stimulus | Expected Outcome |
|---|---|---|
| Valid session | Active session, matching epoch, valid permissions | Permitted within exact scope |
| Revoked session | Cookie unexpired but `revoked=true` | Rejected |
| Epoch changed | Session epoch 7, authoritative epoch 8 | Rejected, re-auth required |
| Stale backup | Restore `revoked=false` session from pre-incident snapshot | Does not resurrect permissions |
| Expired JWT | Validly signed JWT past `exp` | Rejected |
| Wrong audience | Token meant for API A sent to API B | Rejected |
| Compromised key | Token signed with `kid` removed at resource server | Rejected |
| Valid key rotation | New token signed with newly trusted key | Permitted if all claims/permissions valid |
| JWKS error | Verifier lacks trusted key or cache expired | Never auto-permits unverified token |
| Logout | Browser clears cookie, attacker holds copy | Old session rejected server-side |
| Refresh rotation | `RT-1` rotated to `RT-2` | `RT-1` can no longer mint tokens |
| Refresh replay | `RT-1` reused after rotation | Detected and token family handled per policy |
| Concurrent refreshes | Two requests with same token in two regions | Does not fork two valid token family branches outside design |
| Refresh store restore | Region B uses pre-rotation snapshot | Does not mint tokens from stale state |
| IdP outage | Cannot perform new logins | Does not issue fake sessions or skip MFA |
| Revocation timeout | Sensitive API cannot confirm if token was canceled | Does not execute action requiring fresh decision |
| Stale cache | One region missed epoch increment event | Blocked once freshness exceeded or invalidated per policy |
| Clock drift | Recovery region clock drifted heavily | Does not accept expired or not-yet-valid tokens |
| Cookie fixation | Same session ID before and after login | Old ID does not become the new session |
| Admin role removed | Role restored from old backup | Admin permission not re-granted |
| Workload token leaked | Service credential revoked | Cannot call admin APIs with old credential |
| Observability | Force logout / refresh reuse / key rotation | Safely audited, no raw tokens logged |
| Retry storm | Many clients re-authenticate after failover | Rate limits/backoff/queues protect IdP |

### 14.2. Review Questions

- Where is the **authoritative source** for each session/token type? Under what RPO is it replicated/backed up?
- If a user is revoked in Region A, how long until Region B knows? During an inter-region partition, which actions may continue?
- When Resource APIs validate self-contained JWTs, how can a token be rejected before `exp`?
- If a signing key leaks, how long until all verifiers stop accepting the old key? Are there tests proving this?
- Is refresh token rotation atomic with reuse detection across **multiple regions**?
- When restoring an old snapshot, could epochs decrease or canceled sessions/grants/admin roles resurrect?
- If the IdP fails, which operations are permitted with existing sessions, for how long, and at what risk?
- Is auditing sufficient to investigate token replay and unauthorized access without leaking more credentials?
- Have break-glass and SSO outages been simulated to ensure recovery workflows truly work?

## 15. Pre-Deployment Checklist

- [ ] Clearly distinguish sessions, cookies, access/refresh/ID tokens, workload tokens, and signing keys.
- [ ] Define revocation policies per session, per user, per grant/family, per key, and per incident scope.
- [ ] Server-side sessions check revocation, idle/absolute expiry, and security epoch as required.
- [ ] Every API checks issuer, audience, signature, timestamps, scope, and resource permissions; never trust a token merely because it parses.
- [ ] Have a mechanism to revoke access tokens before expiry if business needs require short revocation latency.
- [ ] Refresh rotation/reuse detection is atomic, handling retries and cross-region synchronization gaps.
- [ ] Revocation/epoch/token family state and trust sets cannot be rolled back by old snapshots; have a plan when unrecoverable.
- [ ] Have procedures to rotate keys, remove leaked keys, and measure JWKS/verifier cache propagation.
- [ ] Have explicit policies when IdP, introspection, session store, or revocation sources disconnect.
- [ ] Session cookies are hardened, session IDs rotate, and logout invalidates server-side.
- [ ] Control plane and workload credentials have separate revocation plans and are not re-privileged by restores.
- [ ] Run negative tests before opening traffic after failover, especially for revoked sessions/tokens.
- [ ] Monitor auth errors, revocation lag, token reuse, key status, and login/refresh storms.
- [ ] Define separate RTO/RPO for security state, rehearsed runbooks, and audit logs free of raw credentials.

## Key Takeaways

**Sessions and tokens after an incident** is a problem of **restoring trust in identity and access rights**. The system must know which credentials remain valid, which must be canceled, and whether the recovered region/backup is running on stale state. Cookies, JWTs, refresh tokens, session stores, permission stores, signing keys, and caches all require coherent policies. Recovery is considered safe when **revoked privileges remain denied after failover**, legitimate requests are served within verified boundaries, and operations can measure, test, and reconcile the process.
