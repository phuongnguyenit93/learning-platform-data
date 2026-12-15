# Logout and invalidation: terminating session and token access

## Lesson objectives

Within the **Session and token** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson explains how **logout** and **invalidation/revocation** stop subsequent requests from using stale credentials or permissions. This is the practical application of authorization by **subject, action, resource, context**: login only verifies identity, while each request must still have RBAC, ABAC, object-level, and tenant permissions verified on the server.

After this lesson, you can:

- Distinguish **clearing client-side login state**, **terminating server-side sessions**, **revoking refresh tokens**, and **blocking access token usage**.
- Explain why deleting cookies or clearing tokens in a browser is insufficient to invalidate a leaked bearer token.
- Design **single-device logout**, **all-device logout**, **administrator-initiated session revocation**, and handle users changing roles or leaving a tenant.
- Choose revocation strategies suited to server-side sessions, stateful tokens, self-contained JWTs, and distributed systems.
- Handle retries, refresh rotation, race conditions, caches, background jobs, and long-lived connections; emit audits and test when access genuinely ceases.

## 1. Logout, expiration, and authorization are distinct concerns

A user Alice logs in and receives credentials to call an API:

```http
GET /tenants/tenant-a/invoices/INV-42
Authorization: Bearer <access-token>
```

At access time, the server performs at least two groups of checks:

1. **Authentication:** Is the credential still valid, unexpired, carrying the right issuer/audience, and unrevoked per system mechanisms?
2. **Authorization:** Does Alice have permission to perform `invoice:read` on **invoice INV-42** of **tenant-a** in the current context?

When Alice clicks **Log out**, the goal is to terminate the selected session/credential. When an administrator **removes Alice's role**, the goal is to terminate Alice's **corresponding permission**, though Alice may stay logged in and retain other permissions. These two events require different mechanisms, audit events, and notifications.

| Term | What changes? | Not synonymous with |
| --- | --- | --- |
| **Client logout** | App clears session state and in-memory tokens, navigates to login screen | Previously leaked tokens already rejected by server |
| **Session invalidation** | Server marks session inactive or deletes session in a controlled way | All session-independent JWTs automatically losing validity |
| **Refresh-token revocation** | Blocks minting new access tokens from revoked refresh tokens/families | Previously issued access tokens necessarily stopping immediately |
| **Access-token invalidation** | Server/API rejects access token even if signature/expiry remain valid | Happening automatically just because the user closed a tab |
| **Token expiration** | Credential expires per configured lifetime | Immediate revocation when the user clicks logout |
| **Authorization revocation** | Role, grant, membership, or policy condition turns an action from ALLOW to DENY | User having to be logged out of their entire session |

In HTTP, `401 Unauthorized` typically fits missing or no-longer-valid credentials; `403 Forbidden` fits authenticated users lacking permission for the requested action. For private resources, systems may return `404` under a policy not to disclose resource existence.

## 2. Threat model: what must logout protect against?

Consider three scenarios:

- **Shared computer:** Alice logs out, Bob reopens the application. Bob must not see Alice's data via cookies, app memory, history, cache, or an active server session.
- **Stolen refresh token:** an attacker obtained a copy of the refresh token before Alice logged out. Removing the token from Alice's browser does not affect that copy. The server must reject revoked refresh tokens.
- **Stolen access token:** an attacker holds an unexpired JWT access token. If the API only verifies signature and `exp` without checking session/revocation state, that JWT remains usable until it expires.

Security requirements must be explicit: **logout on current device**, **logout all devices**, and **immediate revocation of compromised credentials** offer different guarantees. Never report "logout succeeded" if only client-side state was cleared.

### What remains allowed after logout?

If a session is properly invalidated, any new call using that session fails during authentication, **before** reaching authorization decisions for an invoice, user, or tenant. However, already-initiated background tasks, committed transactions, downloaded data, and sent notifications cannot be "undone" solely by logout.

For requests already in flight when logout happens, define an explicit policy: block at request receipt, re-check before sensitive operations, cancel long-running tasks, or accept operations finished prior to revocation. Security evidence must reflect those exact boundaries.

## 3. Logging out a server-side session

With stateful sessions, clients usually store an **opaque session cookie**. The server looks up the matching session record in an authoritative store:

```text
session = {
  id: "sid-8d2",            // Illustrative ID; real clients receive unpredictable values
  subject_id: "usr-alice",
  tenant_context: "tenant-a",
  created_at: "...",
  expires_at: "...",
  revoked_at: null,
  authn_version: 12
}
```

A secure logout flow typically includes:

1. Authenticate and identify the **current session** from server-verified cookies/tokens. Never choose which session to terminate solely from a client-declared `sessionId`.
2. Mark that session `REVOKED` or delete it atomically in the authoritative session store; ensure all subsequent lookups no longer treat the session as active.
3. Invalidate refresh tokens or token families bound to the session (if used by the architecture).
4. Emit an audit event capturing actor, session reference, logout scope, and outcome; never log secret credentials.
5. Return a response and instruct the client to clear cookies/memory and purge sensitive locally cached app data.

Session-identifying cookies should use protective attributes such as `HttpOnly`, `Secure`, and `SameSite`. When clearing a cookie, match the **name, Path, and Domain (if set)** of the created cookie; `Secure` and `SameSite` must be configured compatibly. A `Set-Cookie` with a past expiration prompts browsers to delete the cookie, **but never replaces invalidating the session record on the server**.

Because logout mutates state, cookie-based endpoints must be protected against CSRF per the application model, such as `SameSite`, `Origin` checks, and/or appropriate CSRF tokens. Forged logout requests disrupt user experience and generate misleading security events.

## 4. Access tokens and refresh tokens need different mechanisms

### 4.1. Refresh tokens

Refresh tokens generally outlive access tokens and are exchanged for new access tokens. On logout, revoke the token or **token family** belonging to the targeted session so leaked tokens cannot mint fresh credentials.

When using **refresh-token rotation**, each successful refresh can issue a new refresh token and mark the old one used. The server must handle refresh and logout atomically to avoid a concurrent refresh minting an active token after logout.

If **refresh token reuse detection** is enabled, reusing an old token can lock the family or session per policy. Events should enable investigating such incidents without logging raw tokens.

### 4.2. Opaque access tokens

APIs or gateways validate opaque access tokens against an authoritative store/introspection service and can see `active=false` after revocation. However, if introspection results are cached, include cache latency and invalidation behavior in revocation guarantees.

### 4.3. Self-contained JWT access tokens

JWTs can be verified locally by signature, issuer, audience, `exp`, and other conditions. **An issued JWT does not automatically become invalid just because the server recorded "logout" in a DB** if APIs do not consult revocation state. Common options:

| Approach | Post-logout capability | Trade-offs and requirements |
| --- | --- | --- |
| Short-lived JWT + stop re-issuing after logout | Blocks renewal; old JWT usable until `exp` | Simple, but leaves a residual validity window |
| Check trusted session ID/version on every request | Can reject old JWTs once session/revision is revoked | Requires lookups or state distribution; must guard cache freshness |
| Denylist by `jti`/token hash with TTL until expiry | Rejects specific tokens if APIs check denylist | Requires storage, synchronization, expiry cleanup, and lookup failure handling |
| Introspection / reference token | Server can decide whether token remains active | Depends on lookup service and caching policy |
| Rotate JWT signing keys | Can invalidate batches of tokens signed by old key | Very broad, affects many users; rarely appropriate for single-session logout |

Depending on the threat model, combine short-lived JWTs with session checks/denylists for sensitive actions. Never claim "instant JWT revocation" if resource servers keep accepting JWTs solely based on `exp` and signature.

## 5. End-to-end logout flow

```mermaid
sequenceDiagram
    autonumber
    actor A as Alice
    participant UI as Client
    participant API as Auth / Session API
    participant DB as Session + Refresh Store
    participant AU as Audit Outbox
    participant RS as Resource Server
    A->>UI: Click Log out
    UI->>API: POST /sessions/current/logout
    API->>API: Verify credentials and current session
    API->>DB: Transaction: lock session/family, revoke
    API->>AU: Store event in same transaction
    DB-->>API: Commit
    API-->>UI: 204 + clear-cookie if applicable
    UI->>UI: Clear state/tokens and local private data
    A->>UI: Attempt resource access again
    UI->>RS: Request with old credentials if copied
    RS->>DB: Check session/token status per architecture
    DB-->>RS: Revoked
    RS-->>UI: 401 Unauthorized
```

The diagram illustrates an architecture where **resource servers can check revocation**. If resource servers only verify JWTs offline, the final check branch does not exist and old tokens continue working until expiration.

### TypeScript example: logging out the current session

This illustrates an application using session cookies and database-stored refresh-token families. `requireVerifiedSession` must verify credentials and derive `sessionId` from trusted results; the repository layer shares a transaction with an outbox.

```typescript
type VerifiedSession = {
  sessionId: string;
  subjectId: string;
  tenantId: string;
};

async function logoutCurrent(req: Request, res: Response) {
  const auth: VerifiedSession = await requireVerifiedSession(req);
  const operationId = req.context.requestId;

  await db.transaction(async (tx) => {
    const session = await tx.oneOrNone(
      `SELECT id, subject_id, status
       FROM sessions
       WHERE id = $1 AND subject_id = $2
       FOR UPDATE`,
      [auth.sessionId, auth.subjectId]
    );

    // Repeated logout: do not emit a second "revoked" event.
    if (!session || session.status === "revoked") return;

    await tx.none(
      `UPDATE sessions
       SET status = 'revoked', revoked_at = CURRENT_TIMESTAMP
       WHERE id = $1 AND subject_id = $2`,
      [auth.sessionId, auth.subjectId]
    );

    // All refresh tokens of the session are locked by family.
    await tx.none(
      `UPDATE refresh_token_families
       SET revoked_at = CURRENT_TIMESTAMP
       WHERE session_id = $1 AND revoked_at IS NULL`,
      [auth.sessionId]
    );

    await tx.none(
      `INSERT INTO audit_outbox(event_id, event_type, payload)
       VALUES ($1, $2, $3)`,
      [
        newUuid(),
        "session.revoked",
        JSON.stringify({
          actor_id: auth.subjectId,
          session_ref: auth.sessionId,
          tenant_id: auth.tenantId,
          scope: "current_session",
          reason_code: "USER_LOGOUT",
          operation_id: operationId
        })
      ]
    );
  });

  // Cookie must be cleared with Path/Domain matching the issued cookie.
  res.clearCookie("sid", {
    path: "/",
    httpOnly: true,
    secure: true,
    sameSite: "lax"
  });
  return res.status(204).end();
}
```

Details to add in production:

- The system needs a **session store checked by every resource server**, or an equivalent revocation mechanism. Otherwise, `UPDATE sessions` may not invalidate old access tokens.
- The refresh endpoint must also lock/check the session before issuing new tokens; concurrent logout and refresh must be resolved via transactions or equivalent atomic controls.
- If the API checks active session status directly inside `requireVerifiedSession`, a retried logout request after the first call may receive `401`. This does not recreate the session; server state remains revoked. To return the same response on retries, design dedicated auth/idempotency handling.
- The `session.revoked` outbox event must commit in the same transaction. Failed audit attempts or authn failures must be logged via a separate channel, avoiding logging "revoked" when transactions roll back.
- For leaked opaque sessions, never log raw cookie/session secret values. Use internal references or appropriate hashes for tracing.

## 6. Multi-device logout and administrative revocation

### Current session logout

Revokes only the active session/refresh-token family. Alice's other valid sessions on other devices can continue working. Logout scope must be clear so users do not mistakenly assume all devices were signed out.

### Logout all devices

The server must identify all sessions belonging to the **exact principal** and revoke them all via durable transactions/processes. A `user_session_epoch` or `authn_version` can invalidate credentials issued under older versions, **provided resource servers actually check that version**.

Across dozens of services and deployment regions, propagation times may vary. Designs requiring immediate revocation must read fresh state from an authoritative source or use a synchronization mechanism meeting SLAs; asynchronous event propagation alone does not guarantee immediacy.

### Administrator or security-system revocation

An admin may request revoking Bob's session upon detecting intrusion. This decision must verify the **admin's permissions** over the **affected session/subject/tenant**:

```text
authorize(
  subject  = security-admin,
  action   = "session:revoke",
  resource = { target_user: Bob, target_session: S, tenant: A },
  context  = { approval, reason, risk_level, policy_version }
)
```

Never let an admin of tenant A revoke a session of tenant B simply by knowing `sessionId`. Never treat `targetUserId` or tenant from the URL as proof of actor permission. Audits must separate **actor (admin)**, **target (Bob/session)**, **reason**, **policy decision**, and **committed revocation result**.

### Logging out of SSO and identity providers

Logging out of an application typically ends only **that application's** session. Sessions at the identity provider (IdP) or other relying parties may remain active. **Single Logout**, back-channel logout, and session-linking mechanisms depend on protocols and configuration; never promise "logged out of all apps" just from clearing one cookie on one domain.

If federated logout is supported, validate the sender/issuer of logout notifications, session identifier, audience, replay protection, and how apps receive, process, and acknowledge events.

## 7. Logout differs from revoking roles or object permissions

This is crucial for the module's RBAC, ABAC, tenant, and object-level authorization concepts.

Suppose Alice is logged in with the `invoice-editor` role in tenant A. An administrator removes that role, yet Alice remains a tenant A member and retains `invoice:read:own`. The system **is not required to log Alice out**; instead, it must ensure requests after role removal are evaluated against the updated policy.

| Event | Authentication impact | Required authorization impact |
| --- | --- | --- |
| Alice logs out of current session | Session/credentials for that session are invalidated | New requests using that session fail before reaching data access |
| Admin removes `invoice-editor` role | Alice can remain logged in | `invoice:update` becomes DENY if no other grant exists |
| Alice is removed from tenant A | Session may still exist for other tenants | All tenant A APIs must re-check membership and deny |
| Invoice owner changes from Alice to Bob | No impact on token/session | Owner-level permissions recomputed on current resource |
| Session flagged high-risk | May require re-authentication or session revocation | ABAC changes based on session security posture |
| Bob still holds another role granting the same permission | Credentials unchanged | Effective access may remain ALLOW; do not conclude from a single role assignment |

**Common pitfall:** embedding roles in JWTs and trusting those claims until `exp` even after role revocation. If authorization must reflect changes nearly immediately, use revision/membership lookups, introspection, short-lived tokens, proper invalidation, or a combination; never rely on "logging out later" to replace checking permissions against current data.

## 8. Caches, multiple nodes, and revocation lag

In microservice environments, revocation may be persisted in a Session Service and emitted as events to API Gateways, Auth middleware, Redis caches, and WebSocket nodes.

```mermaid
flowchart TD
    U[Logout or admin revoke] --> S[Session/Token Store]
    S --> E[Emit event via outbox]
    E --> G[Gateway cache]
    E --> A[API A cache]
    E --> B[API B cache]
    E --> W[WebSocket / worker]
    G --> C[New requests must read valid state]
    A --> C
    B --> C
    W --> C
```

Define the **maximum acceptable stale window**:

- If APIs query an authoritative session record every time, commit time can serve as the guarantee boundary for requests starting **after commit** (still accounting for replicas and transaction races).
- If session state is cached for 60 seconds, APIs might treat a revoked session as active for up to roughly the cache TTL—or longer if invalidation fails.
- If JWTs are verified completely offline, the residual window can last until `exp`, regardless of session DB updates.
- If events are emitted yet a consumer disconnects, implement retries, backlog monitoring, and policies for when fresh state cannot be confirmed.

For high-risk operations such as fund transfers, sensitive exports, or role administration, typically re-verify both session and **authorization policy** at an execution point close to action time; long-lived `ALLOW` caches can bypass role or session revocations.

**Fail closed:** if a resource server cannot verify a mandatory condition for sensitive access, do not treat a session as active just because the most recent cache entry was active. Operational error responses must be intentionally designed without leaking internal details.

## 9. Race conditions, in-flight requests, and background jobs

### Concurrent refresh and logout

Consider the timeline:

```text
T1  Refresh endpoint validates Alice's refresh token.
T2  Logout endpoint revokes the session and refresh-token family.
T3  Refresh endpoint issues a new token if it does not re-check state after T2.
```

If refresh and logout check independently, a logged-out session can be "resurrected." Use locking/CAS/transactions over session and family state, or an orchestration mechanism with equivalent guarantees. Inside the refresh transaction, **never issue new tokens if the session or family is already revoked**. After logout commits, APIs must still reject access tokens from the old session per the chosen revocation mechanism.

### Requests started before logout

A long-running request started before Alice logged out might be generating a report. Policy must specify:

- Are in-flight requests allowed to finish, or must the session be re-checked before export/commit?
- For sensitive actions, check **permissions on the exact resource** immediately before executing per business requirements.
- Audits record request time, policy decision time, and commit time; do not infer a post-logout request purely from completion timestamps.

### WebSockets and long-lived connections

Authentication at connection handshake is only a point-in-time check. If a session is revoked after a WebSocket opens, the server must have a strategy to close the connection or re-evaluate state upon receiving messages/revocation events. Never treat an open socket as permanent authorization.

### Background jobs and message queues

A job may have been enqueued while Alice still had permission. After Alice logs out, the worker remains a separate **service principal** and does not automatically lose its own identity. Policy must define whether jobs may proceed under workload authority or must re-verify Alice's delegation before exporting data.

A payload containing `requestedBy=alice` is not proof of ongoing permission; use authenticated contexts, bounded delegation, and server-side tenant/resource checks at execution time. The same applies if a user's role is revoked or they leave a tenant while the job sits in the queue.

## 10. Audits, API responses, and client-side data protection

An audit event for a successful logout may look like:

```json
{
  "event_type": "session.revoked",
  "timestamp": "2026-11-28T10:15:30Z",
  "actor": { "kind": "user", "id": "usr-alice" },
  "target": { "kind": "session", "reference": "session-ref-28" },
  "action": "session:revoke",
  "scope": "current_session",
  "reason_code": "USER_LOGOUT",
  "outcome": "COMMITTED",
  "request_id": "req-2ef",
  "policy_version": "authz-v12"
}
```

If an admin revokes all of Bob's sessions, the actor is the **admin** and the target is **Bob and Bob's sessions**. The `scope` field should reflect `all_sessions`, optionally adding `approval_ref` and per-session or batch outcomes. Never log a "logout completed" event if the transaction did not commit.

Logs should distinguish:

- **User-initiated logout**, **administrator-initiated revocation**, **suspicious refresh reuse**, **session expiration**, and **revoke failed**.
- **Requested only**, **authenticated**, **authorized**, **committed**, and **propagated to target services**.
- **Revoked session** vs. **revoked authorization grant**; the two do not carry the same meaning.

Never log raw access tokens, refresh tokens, cookies, or passwords. When correlation IDs are needed for reconciliation, use non-secret references or appropriate digests and protect log read access. Logging/audit pipelines should avoid dropping post-commit events, e.g., via a transactional outbox with retries and deduplication.

### What must the client still do?

Once the server confirms logout, the UI should purge authentication state, in-memory credentials, user/tenant-specific cached data, sensitive storage items if used, and close session-bound subscriptions/connections. However, **client cleanup is a UX aid and local-leakage mitigation**, never proof of revocation for the server.

For SPAs, synchronize logout state across same-origin tabs so other tabs stop displaying private caches. For offline-capable apps, synced or downloaded data requires its own protection and wipe policies; logout cannot invalidate copies users already saved outside the app.

## 11. Logout and invalidation testing matrix

Set up Alice/Bob, tenants A/B, two Alice sessions (`session-1` on laptop, `session-2` on phone), short-lived access tokens, refresh-token families, and `invoice:read` / `invoice:export` APIs.

| Scenario | What to verify |
| --- | --- |
| Alice logs out of `session-1` | Session-1 revoked; new requests using it fail; session-2 stays active on single-device logout |
| Alice selects "log out all devices" | All Alice sessions revoked within SLA; Bob unaffected |
| Browser deletes cookie while server keeps session live | Test catches server still accepting copied credentials; fails server-side logout requirement |
| Refresh token stolen before logout | Post-logout, token/family cannot exchange for new access tokens |
| Access JWT has remaining `exp` after session revocation | APIs with revocation checks reject; offline-JWT designs measure and document residual window |
| Refresh runs concurrently with logout | No active session/token produced once logout commits |
| Logout retried | Does not recreate session or emit duplicate "revoked" events for same change |
| Invalid signature, issuer, audience, or expired token | Consistent `401`; no data operations allowed |
| Tenant A admin attempts to revoke tenant B user session | DENY; tenant B session untouched; accurate actor and target audit |
| Alice's `invoice-editor` role removed while session stays active | Alice can still authenticate; `invoice:update` returns DENY absent other grants |
| Alice removed from tenant A membership | All tenant A data requests rejected even if sessions in other tenants remain active |
| Session store fails when API needs revocation check | No stale ALLOW used for sensitive data access |
| Redis cache/session replica receives events late | Measure lag; ensure stated SLA boundaries hold |
| WebSocket opened before logout | Connection closed or new messages rejected per policy |
| Export job enqueued before logout | Continue/halt decision aligns with workload/delegation and tenant policy |
| Logout in one tab while another tab stays open | Other tab clears session UI/cache via cross-tab sync and API rejects revoked credentials |
| User logs out of app while IdP session stays active | Do not claim IdP or other apps are logged out without federated logout |
| Audit store unavailable | Behavior honors durability requirements; never falsely logs COMMITTED on rollback |

### Integration test example (pseudocode)

```typescript
const session1 = await loginAs("alice", "laptop");
const session2 = await loginAs("alice", "phone");

expect(await getInvoice(session1, "tenant-a", "INV-42")).toHaveStatus(200);

await logoutCurrentSession(session1);

// Test with a copy of old credentials, not just checking UI cleared cookies.
expect(await getInvoice(session1, "tenant-a", "INV-42")).toHaveStatus(401);
expect(await refresh(session1.refreshToken)).toBeRejected();

// Single-session logout must not affect remaining devices by default.
expect(await getInvoice(session2, "tenant-a", "INV-42")).toHaveStatus(200);

await logoutAllSessions(session2);
expect(await getInvoice(session2, "tenant-a", "INV-42")).toHaveStatus(401);

const events = await auditStore.find({ actorId: "alice" });
expect(events).toIncludeCommittedRevocation("current_session");
expect(events).toIncludeCommittedRevocation("all_sessions");
```

The example assumes test infrastructure provides `loginAs`, `getInvoice`, `refresh`, and `auditStore`. In real environments, separately test malformed tokens/sessions, refresh/logout races, cross-service sync windows, data exports, and privileged actions. Avoid arbitrary `sleep` calls instead of verifying actual revisions/revocation states.

## 12. Applied exercise

A customer data application has an **API Gateway**, **Identity Service**, **Report Service**, and **Export Worker**. Alice is an admin of tenant A. A 15-minute access JWT and a 30-day refresh token were issued to Alice; Report Service verifies JWTs offline. At 10:00, Alice logs out on her laptop. At 10:01, an admin revokes Alice's `customer:export` role; at 10:03, an export job queued at 09:59 starts running.

Answer the following:

1. If logout only deletes the browser cookie, can a previously leaked access JWT still be used? Why?
2. What must Identity Service revoke to block a stolen refresh token? What additional checks does Report Service need to reject unexpired JWTs?
3. Why is removing `customer:export` an **authorization revocation** distinct from logout? Where should checks be placed to avoid exporting another tenant's data or unauthorized data?
4. Under what conditions is Export Worker allowed to run the 09:59 job? When must it re-verify Alice's permissions at 10:03?
5. Identify the audit milestones needed to prove logout committed, export permission was removed, and the worker allowed or denied the export based on current policy.
6. Write at least six tests covering old access JWTs, refresh tokens, two concurrent sessions, cross-tenant access, delayed jobs, and stale revocation caches.

**Takeaway:** Logout provides security value only when **the server can prevent reuse of sessions and tokens within the stated scope**. This requires pairing expiration with resource-server-enforced revocation, handling concurrent refreshes/transactions, auditing, and testing. In authorization systems, **role, tenant, or object-permission changes must be re-evaluated on the server** even if a session remains alive; meanwhile, logout must terminate access for revoked credentials even if an old token was once valid.
