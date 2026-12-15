# Ending Impersonation: Safely Terminating Delegated User Access

## 1. Why Is Ending Impersonation a Security Control Point?

In a SaaS system, **impersonation** is a controlled mechanism enabling an authorized person, such as a support agent, to **operate within another user's context** to investigate or resolve an issue. Impersonation does not turn the support agent into the real user: the system must still know both the **real actor** and the **impersonated user**.

When a support agent clicks **"End impersonation"**, the application must not merely swap the UI label from "Viewing as customer" back to "My account". Authority to use the customer's context must **terminate on the server**, associated credentials and requests must be handled, and only a valid original identity may continue operating.

Example:

```text
Real actor:        support-17
Impersonated user: customer-42
Target tenant:     T1
Impersonation:     IMP-91 (ACTIVE)

10:00  Impersonation begins with reason/ticket.
10:07  Support views customer page per policy.
10:10  Support clicks "End".
10:10+ No new requests may use IMP-91 privileges.
       Returns to support-17 context, if original session remains valid.
```

If the frontend already displays the support account yet old cookies/tokens can still invoke APIs as `customer-42`, termination **has no security effect**. If the backend deletes the original identity and sets `userId=support-17` from browser-supplied data, it introduces risks of **session fixation, actor spoofing, and improper privilege restoration**.

This lesson belongs to the **Impersonation** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module: understanding subject–action–resource–context; distinguishing authentication from authorization; coordinating RBAC, ABAC, object and tenant permissions; server-side enforcement, policy management, auditing, and testing access vulnerabilities.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **voluntary stop**, **expiration**, **revocation**, **logout**, and **expired base session**.
2. Design a state machine so an ended impersonation session **cannot be resurrected** via refresh, old tabs, or retries.
3. Accurately restore the **original actor**, inheriting none of the target's roles, tenants, ACLs, or tokens.
4. Control sessions, cookies, access/refresh tokens, CSRF, caches, WebSockets, background jobs, and in-flight requests.
5. Handle races between **stop** and impersonation-authorized actions, especially at commit time.
6. Design audit events, alerts, and inspection/retest processes when privileges are misused post-termination.
7. Write TypeScript/SQL sample implementations and a test matrix covering bypass paths.

## 2. Terms to Distinguish

| Term | Meaning | What Must Happen on End? |
| --- | --- | --- |
| **Real actor / operator** | Person actually controlling the session | Continue recording original identity, never altered by client |
| **Target / effective user** | User whose context is impersonated | Cease using target privileges after session ends |
| **Base session** | Real actor's login session | May be retained and restored if still valid |
| **Impersonation session** | Specific impersonation scope with ID, tenant, duration | Mark ended or invalid, never reactivate |
| **Delegated/impersonation credential** | Credential representing authority to act during impersonation | Revoke/block usage per revocation model |
| **Session version / security epoch** | Version used to detect stale state | Increment on stop and require downstream checks |
| **PEP** | Point enforcing authorization decisions | Disallow operations using ended context |
| **PDP/PIP** | Evaluates policy and supplies trusted facts | Use current status, roles, tenant, and timestamp |
| **Audit trail** | Evidence of who started/stopped/did what | Preserve real actor, target, tenant, reason, and outcome |

**Ending impersonation is not "logging out the target".** The impersonated user may be using their own independent valid session; clicking stop in a support session **must not log out all of the customer's devices** unless a separate approved security workflow dictates it.

### Distinguishing Session Contexts

```text
Base context:
  authenticatedActorId = support-17
  effectiveSubjectId   = support-17
  activeTenant         = tenant-support / verified scope

Active impersonation:
  authenticatedActorId = support-17   (immutable)
  effectiveSubjectId   = customer-42
  activeTenant         = T1           (verified)
  impersonationId      = IMP-91

After STOP:
  authenticatedActorId = support-17
  effectiveSubjectId   = support-17
  impersonationId      = null
  permissions/tenant   = reloaded and rechecked from base session
```

Never overwrite `authenticatedActorId` with `effectiveSubjectId`. Every audit of actions during active impersonation must preserve **both**.

## 3. Reasons Impersonation Terminates

| Cause | Scenario | Handling Direction |
| --- | --- | --- |
| **STOPPED** | Operator selects "End" | Revoke impersonation context, return to base session if still valid |
| **EXPIRED** | Time limit reached | Disallow further target privileges, may require fresh initialization |
| **REVOKED** | Admin/security revokes due to risk or closed ticket | Block immediately per revocation commitment and log command source |
| **BASE_SESSION_ENDED** | Operator session logs out, is revoked, or expires | Disallow independent impersonation access outside contract |
| **TARGET_STATE_CHANGED** | Target locked, moved tenant, lost eligibility | Terminate / forbid execution per policy |
| **POLICY_CHANGED** | Impersonation conditions tightened | Cancel / re-evaluate per policy and published effective time |
| **INCIDENT_RESPONSE** | Anomalous behavior detected | Security can revoke and invalidate related credentials |

In the database, states `active`, `stopped`, `expired`, `revoked` may suffice, storing causes like `BASE_SESSION_ENDED` as **reason codes**. What matters is **consistent semantics**, not specific enum names.

Timeout termination **does not automatically equal** operator-initiated stop: record the exact reason for investigations. However, **neither may allow further operations** under target context once validity ends.

## 4. Mandatory Invariants

```text
I1. Real actor identity:
    actorId must be authenticated and stored intact, never from client.

I2. No use after stop:
    impersonation.status != active => no PERMIT grounded in impersonation.

I3. Target scope:
    impersonation permits only approved target/tenant/action/resource.

I4. No privilege carryover:
    post-stop, target's roles/ACLs/MFA/tenant must not exist in base context.

I5. No silent resume:
    refresh, back/forward, old tabs, retries, and stale tokens cannot reactivate ended IMP.

I6. Revocation authority:
    caller stopping/revoking must hold authority for that action.

I7. In-flight operations:
    sensitive write operations check preconditions at execution/commit per policy.

I8. Evidence:
    both stop decision and revoke/cleanup outcomes are audited, without logging secrets.
```

**Without a valid final `PERMIT` for subject–action–resource–context, the PEP must not execute**, even if the request carries a once-valid impersonation ID.

### Restoration Invariants

```text
STOP(IMP-91) succeeds
  => IMP-91 is no longer a source of authority
  => original session support-17 may be used ONLY if authentication remains valid
  => if original session expired, require re-login
  => never read role/identity from body to "return"
```

In a model supporting **multi-tier impersonation**, define clearly whether stop exits "one tier" or "all tiers". For typical apps, a simpler and more auditable design **forbids nested impersonation** and always stops back to the original actor; if nesting is genuinely supported, each tier needs independent identity, scope, expiry, and revocation.

## 5. State Machine: Never Transition From STOPPED Back to ACTIVE

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Approved start
    ACTIVE --> STOPPED: Operator stops
    ACTIVE --> EXPIRED: Time limit reached
    ACTIVE --> REVOKED: Admin/security revokes
    ACTIVE --> REVOKED: Base session no longer valid
    STOPPED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Terminal states **must not** have transitions back to `ACTIVE`. If the operator needs to impersonate the same target again, the system must create a **new impersonation with a new ID, new authorization, and new audit**.

| Prior State | Event | Next State | Target Privileges Usable? |
| --- | --- | --- | --- |
| `ACTIVE` | Action allowed by PDP and not stopped | `ACTIVE` | Possible, if all conditions hold |
| `ACTIVE` | Valid `STOP` | `STOPPED` | No, past defined effective point |
| `ACTIVE` | Reaches expiry | `EXPIRED` or recognized expired | No |
| `ACTIVE` | Security revoke | `REVOKED` | No |
| `STOPPED` | Retry `STOP` | `STOPPED` | No; handle idempotently |
| `STOPPED` | Refresh/retry action | `STOPPED` | No |
| `REVOKED` | Request carrying stale token | `REVOKED` | No |
| `EXPIRED` | Client alters local clock | `EXPIRED` | No |

In systems using self-contained tokens, a `STOPPED` database record **takes effect only** if services check live status/revocation or a synchronized epoch mechanism. You cannot just flip a DB status and assume every service immediately rejects old JWTs.

## 6. Stop Differs from Logout, Switch-User, and Refresh

| Action | Affected Entity | Desired Behavior |
| --- | --- | --- |
| **Stop impersonation** | Target context currently in use | Invalidate target privileges, return to valid original actor |
| **Logout base account** | Operator login session | Sign operator out; all dependent child impersonations become invalid |
| **Switch target** | Transition from target A to B | Stop/revoke A, then issue a new IMP for B per policy |
| **Refresh session** | Renew current credentials | Must never resurrect a stopped IMP |
| **Security revoke** | Revocation by authorized party | Block target access even if operator never clicked stop |
| **Target logout** | Target's own login session | Depending on policy whether it affects IMP; never equate automatically |

**Common mistake:** `POST /stop-impersonation` simply assigns `session.userId = originalUserId` taken from the request body. This lets clients choose session identity and opens privilege escalation. The original actor must be bound immutably inside the session/transaction starting impersonation and verified by the server.

### When the Base Session Has Expired

Never "restore login" by setting a fresh cookie for the old `actorId` without authentication proof. Stop must terminate target privileges, then the app **routes the operator back to re-login** if the base session is no longer valid.

Do not force the user through fresh MFA **just to stop a risky session** unless policy has a clear reason; however, you may require **step-up** before the operator resumes sensitive administrative functions.

## 7. Two Common Session Architectures and How They End

### A. Single Base Session with Server-Side Impersonation Overlay

```text
Opaque cookie SID-BASE-7
  -> auth_sessions.actorId = support-17
  -> auth_sessions.activeImpersonationId = IMP-91
  -> impersonation_sessions[IMP-91] = ACTIVE, target=customer-42, tenant=T1
```

**Stop:** transaction verifies actor, session, and IMP; writes `STOPPED`; clears `activeImpersonationId` pointer; bumps `sessionVersion`; invalidates caches; writes audit/outbox. The base session cookie may be retained or rotated per design, yet every middleware must read authoritative server state.

**Pros:** avoids shipping original-identity tokens to the frontend, easily preserves original actor. **Risks:** if a service trusts stale cache entries or incoming request cookies, target privileges might linger post-stop.

### B. Base Session Plus Impersonation Child Session/Credential

```text
Base session:  SID-BASE-7 (actor=support-17)
Child session: SID-IMP-91  (actor=support-17, effective=customer-42)
```

**Stop:** revoke child session/refresh credential, mark IMP terminal; use the valid base session to create/resume real-actor context, optionally rotating browser cookies and CSRF tokens. Avoid exposing the **base session's refresh token** to the client as an uncontrolled "return ticket".

**Pros:** cleanly bounds target token lifespans. **Risks:** managing multiple cookies, tabs, credentials, and revocation is harder; must prevent APIs from accepting child cookies post-stop.

Both models can be secure if they preserve **identity provenance, permission validity, and revocation semantics**. Neither can be declared inherently safer without examining downstream systems.

## 8. UX on Exit and Safe Order of Operations

UI typically displays a clear banner:

> Operating as customer-42 (tenant T1). Real actor: support-17. [End impersonation]

The banner is only a UX signal, **not a PEP**. Stop flow:

```mermaid
flowchart TD
    A["Operator clicks End"] --> B["POST stop + CSRF if cookie-based"]
    B --> C["Server authenticates actor and session scope"]
    C --> D["Lock/CAS: IMP ACTIVE to STOPPED"]
    D --> E["Clear active IMP pointer / bump session epoch"]
    E --> F["Audit + outbox/invalidation"]
    F --> G{"Base session still valid?"}
    G -->|Yes| H["Return original actor state, reload permissions"]
    G -->|No| I["Require re-login"]
    H --> J["Client clears target state/cache, reloads"]
    I --> J
```

Essential order: **server confirms stop first**, only then does the UI report "exited". If the stop call fails, UI must not pretend context ended; lock sensitive actions and prompt retrying or full logout. On network loss, the client cannot tell if the server committed: use idempotent retries and fetch server state.

### Never Confuse the "Close" Button

Closing a popup, tab, or browser **is not proof of stop** unless the system has another reliable mechanism. Never rely on `beforeunload` or client beacons to guarantee revocation. **Server-side expiry** must bound lifetimes even if the user leaves abruptly.

## 9. Stop API Requires Dedicated Authorization

Illustrative endpoint:

```http
POST /api/impersonations/current/stop
Cookie: session=<opaque_session>
X-CSRF-Token: <validated_value>

{}
```

`POST` fits state changes; never use `GET` for side-effecting stop actions. The body typically needs no `actorId`, `originalUserId`, `targetUserId`, `tenantId`, or `newRole`: all come from authoritative sessions and grants.

### Who May Stop?

| Caller | Allowed to Stop? | Conditions |
| --- | --- | --- |
| Real actor of IMP | Yes | Validated base session or stop mechanism |
| Security admin | Can revoke | Dedicated admin action, scope, and audit |
| Target being impersonated | Not by default via operator's stop endpoint | May have a dedicated termination-request or alert workflow |
| User in another tenant | No | Cannot alter another's session/IMP |
| Caller holding IMP ID without credentials | No | ID is not a credential |
| Job/service account | Only per dedicated policy | Workload identity with explicit revoke/stop permission |

Stop should be **idempotent**: valid retries after IMP became terminal must not reactivate it, must not spawn new target sessions, and may return the known terminal state. An unauthorized caller **must not abuse idempotency to read another user's IMP status**.

## 10. CSRF, Session Fixation, and Cookie Protections

If APIs use browser cookies that auto-attach credentials, stop and in-session operations need **CSRF** protections matching app architecture: anti-CSRF tokens, SameSite, Origin/Referer validation where appropriate, and strict cookie policies.

Useful cookie attributes when environment-appropriate:

```text
Secure      -- transmit only over HTTPS
HttpOnly    -- JavaScript cannot read session cookie
SameSite    -- supplementary defense limiting cross-site cookies
Path/Domain -- minimal cookie scope required
```

**SameSite is not a complete CSRF solution**, and **CORS is not authorization**. Also:

- Never put `baseSessionToken` or `originalActorToken` in URLs/localStorage merely to ease returning.
- When switching modes, defend against **session fixation** and verify session binding; rotate session IDs/tokens if threat model requires.
- Never let the frontend alter `actorId` in a JWT/custom header and treat that as stop.
- Never let impersonation and base session cookies overlap paths causing routes to pick the wrong identity.
- For long-lived tokens, enforce refresh token rotation/revocation and subject limits.

**Returning to the real actor does not mean "freshly granting admin rights"**: the actor's roles and MFA freshness must be rechecked against current time.

## 11. Stop, Expiry, and Revocation in Token Environments

| Credential or State | Handling on Stop |
| --- | --- |
| Opaque server session | Mark terminal / clear pointer in authoritative store |
| Self-contained JWT access token | Check session status/epoch, introspection, or ultra-short TTL within accepted bounds |
| Impersonation refresh token | Revoke so no new access tokens are minted |
| Downstream token exchange | Revoke/scope to grant or base session, block post-expiry refresh |
| Decision cache | Invalidate by impersonation ID/epoch/actor/tenant |
| Object/response cache | Never return target data to base actor post-stop |
| WebSocket/SSE session | Close or reauthorize subscriptions and message emission |
| Enqueued workers/jobs | Per policy, recheck permissions at run time or use approved capabilities |

**Note on JWTs:** A signed JWT with unexpired `exp` continues passing verifiers checking only signature/expiry. To guarantee "immediate stop effect", enforce **downstream revocation**, such as checking server-side session/epoch on every sensitive request. If relying solely on short-lived tokens, **publish the revocation latency window** rather than promising immediate revocation.

### Scope Revocation Without Deleting Customer Sessions

Invalidate credentials spawned by session `IMP-91`; **never** revoke `customer-42`'s independent login tokens. If a credential spans multiple tenants or was mis-scoped, treat that as a broader architectural issue to investigate and fix, not an operator's arbitrary stop action.

## 12. Race Condition: Stop vs. In-Flight Action

A request may be permitted while impersonation is active yet finish after the operator stops:

```mermaid
sequenceDiagram
    actor O as Support operator
    participant API as API / PEP
    participant PDP as PDP / Session store
    participant DB as Database
    O->>API: PATCH customer-42/profile (IMP-91)
    API->>PDP: Check IMP-91 ACTIVE
    PDP-->>API: PERMIT at version 8
    O->>API: POST /impersonations/current/stop
    API->>PDP: STOP and bump version
    PDP-->>API: IMP-91 STOPPED, version 9
    API->>DB: Old PATCH with session version precondition
    DB-->>API: Mismatch / rejected per policy
```

**There is no universal silver bullet canceling operations already completed before stop.** Define the **linearization point** of stop and what happens to in-flight requests:

1. **Strict policy:** sensitive/write tasks must check IMP status and version at commit time; if stop won, never commit.
2. **Request-snapshot policy:** requests permitted prior to stop may finish; document latency, operation types, and risk acceptance. Never call this immediate revocation.
3. **Distributed tasks:** require cross-service and worker consistency mechanisms; an API-side transaction **does not lock** another service.

To prevent stop and write from crossing the boundary together, both must share a **trusted serialization/fencing point**. Sending a "cancel" signal to the client alone does not stop a request already inside the server from mutating data.

## 13. Data to Store So Stop Is Verifiable

Never store only `isImpersonating=true` and `originalUserId` in a client-editable cookie. A server-side model can look like:

```ts
type BaseSession = {
  id: string;
  actorId: string;                // Never changed to targetId.
  activeImpersonationId: string | null;
  status: "active" | "revoked";
  expiresAtUtc: string;
  sessionVersion: number;
};

type ImpersonationSession = {
  id: string;
  baseSessionId: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  status: "active" | "stopped" | "expired" | "revoked";
  reasonCode: string | null;
  startedAtUtc: string;
  expiresAtUtc: string;
  endedAtUtc: string | null;
  version: number;
  approvalId: string;
  supportTicketId: string;
  policyVersion: string;
};
```

Type definitions are illustrative only; real systems need **runtime schema validation**, indexes, unique constraints, parent session checks, retention, and session management. A `stopped` `ImpersonationSession` must never revert to `active` even under server retries.

### Key Attributes

| Key/Attribute | Goal |
| --- | --- |
| `baseSessionId` | Specifies which original actor session owns IMP |
| `actorId` in both records | Detects cross-wiring another person's session |
| `targetId` | Identifies simulated user for policy/audit |
| `tenantId` | Bounds data and permission space |
| `activeImpersonationId` on base | Prevents one base session silently targeting multiple users concurrently |
| `version`/`sessionVersion` | Fences stale requests and detects concurrent modifications |
| `status`, `endedAtUtc`, `reasonCode` | Irrevocable terminal outcome |
| `expiresAtUtc` | Expiration per server clock |
| `supportTicketId`, `approvalId` | Traces business justification, not sole proof of permission |

### Managing Historical Records

Do not delete IMP records immediately on stop if audits must prove who did what. Instead retain **access-controlled terminal records** under a retention policy. Purging/anonymizing past retention deadlines must follow internal regulations; never turn "keeping audits" into an excuse to store tokens or customer payloads forever.

## 14. TypeScript: Atomic Server-Side Stop Transaction

The following is **TypeScript pseudocode** for a *base session + server-side overlay* architecture. It assumes opaque session cookies, CSRF defenses, and a transactional repository. Functions like `lockById` and `appendOutbox` are adapters to implement, not built-in library APIs.

```ts
type StopResult = {
  mode: "base";
  actorId: string;
  sessionVersion: number;
  stopOutcome: "stopped" | "already-in-base";
};

async function stopCurrentImpersonation(
  request: Request,
): Promise<StopResult> {
  // Get actor and session from authentication; never accept actor from body.
  const principal = await requireAuthenticatedBaseSession(request);
  await verifyCsrfForCookieWrite(request, principal.sessionId);
  // Canonical ISO UTC string of uniform precision from trusted server clock.
  // Production should use instant/timestamp types and validate formatting.
  const now = trustedServerNowUtcIso();

  const result = await db.transaction(async tx => {
    // Every mode change on a base session takes the same row lock.
    const base = await tx.authSessions.lockById(principal.sessionId);
    if (!base || base.actorId !== principal.actorId ||
        base.status !== "active" ||
        base.expiresAtUtc <= now) {
      throw new SessionInvalidError();
    }

    if (base.activeImpersonationId === null) {
      return {
        mode: "base" as const,
        actorId: base.actorId,
        sessionVersion: base.sessionVersion,
        stopOutcome: "already-in-base" as const,
      };
    }

    const imp = await tx.impersonations.lockById(
      base.activeImpersonationId
    );
    if (!imp || imp.baseSessionId !== base.id ||
        imp.actorId !== base.actorId) {
      throw new SecurityIntegrityError("impersonation-session-mismatch");
    }

    if (imp.status === "active") {
      await tx.impersonations.markStopped({
        impersonationId: imp.id,
        expectedVersion: imp.version,
        endedAtUtc: now,
        reasonCode: "operator-stop",
      });
    } else if (!["stopped", "expired", "revoked"].includes(imp.status)) {
      throw new SecurityIntegrityError("invalid-impersonation-state");
    }

    const nextVersion = base.sessionVersion + 1;
    await tx.authSessions.clearActiveImpersonation({
      sessionId: base.id,
      expectedImpersonationId: imp.id,
      nextSessionVersion: nextVersion,
    });

    // When audit/outbox durability is required, write in the SAME transaction.
    await tx.auditOutbox.append({
      type: "impersonation.ended",
      actorId: base.actorId,
      targetId: imp.targetId,
      tenantId: imp.tenantId,
      impersonationId: imp.id,
      reasonCode: imp.status === "active"
        ? "operator-stop"
        : "terminal-session-cleanup",
      sessionVersion: nextVersion,
      occurredAtUtc: now,
    });

    return {
      mode: "base" as const,
      actorId: base.actorId,
      sessionVersion: nextVersion,
      stopOutcome: "stopped" as const,
    };
  });

  // Outbox consumer handles cache invalidation, socket disconnect, telemetry.
  // If async cleanup hasn't finished, NEVER claim it already completed.
  try {
    await tryPublishSessionInvalidationBestEffort({
      sessionId: principal.sessionId,
      sessionVersion: result.sessionVersion,
    });
  } catch {
    // Stop committed: durable outbox will retry invalidation.
    // Never resurrect IMP or claim downstream already applied it.
  }
  return result;
}
```

**Conditions for this example to be safe:**

1. `requireAuthenticatedBaseSession` must prove the original actor via **trusted credentials**. In the overlay model, the session cookie still points to the base record while middleware switches mode via the authoritative pointer.
2. `markStopped` and `clearActiveImpersonation` must **check affected row counts**, never reporting success if CAS fails.
3. Base session and IMP locks must follow consistent lock ordering with start/stop/revoke transactions to avoid contention or deadlocks.
4. Database commit must precede reporting "stop succeeded"; the outbox must handle retries/idempotency.
5. `tryPublishSessionInvalidationBestEffort` is only a **fast push signal**. If downstream services ignore session epoch, signals may lag and fail immediate-revocation expectations.
6. `now` is server time; the example assumes both `expiresAtUtc` and `now` are validated **canonical ISO UTC strings of identical precision** so lexicographical comparison matches chronological order. Production should use instant/timestamp types or compare inside the database to avoid format/clock discrepancies.
7. Never automatically restore `admin` or `mfaVerified=true` on returning to base; all original actor rights must be reloaded/reverified.

### Why Should Stop Not Depend on the Target User Still Being Logged In?

Stop is the act of **withdrawing the operator's impersonation privileges**. It must execute based on the base–IMP relation and the actor's authority, without needing the target's session active. If the target was locked, that is even more reason to end target privileges—never use target authentication failure as an excuse to keep IMP active.

## 15. SQL: Atomically Writing Terminal State and Clearing Pointer

In PostgreSQL, a minimal schema might be:

```sql
CREATE TABLE auth_sessions (
  id TEXT PRIMARY KEY,
  actor_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  expires_at TIMESTAMPTZ NOT NULL,
  active_impersonation_id TEXT,
  session_version BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE impersonation_sessions (
  id TEXT PRIMARY KEY,
  base_session_id TEXT NOT NULL REFERENCES auth_sessions(id),
  actor_id TEXT NOT NULL,
  target_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (
    status IN ('active', 'stopped', 'expired', 'revoked')
  ),
  started_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  ended_at TIMESTAMPTZ,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (started_at < expires_at),
  CHECK (
    (status = 'active' AND ended_at IS NULL)
    OR (status <> 'active' AND ended_at IS NOT NULL)
  )
);

-- For products allowing at most one active IMP per base session,
-- add constraints/transaction logic blocking two concurrent active IMPs on one base.
```

Condensed **DDL**, omitting full unique/indexes, composite actor foreign keys, constraints preventing pointers to another session's IMP, RLS policies, audit tables, or triggers. The app must enforce these invariants via constraints/transactions and testing.

### Stop Transaction

```sql
BEGIN;

-- 1. Lock base session; actor_id from trusted authentication.
SELECT id, actor_id, active_impersonation_id, session_version
FROM auth_sessions
WHERE id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP
FOR UPDATE;

-- If zero rows -> never restore login, fail with error.
-- If active_impersonation_id IS NULL -> idempotent no-op.
-- If IMP exists, lock IMP using pointer read from DB:
SELECT id, base_session_id, actor_id, status, version
FROM impersonation_sessions
WHERE id = :active_impersonation_id
  AND base_session_id = :verified_base_session_id
  AND actor_id = :verified_actor_id
FOR UPDATE;

-- 2. When status='active', execute and enforce ROW_COUNT = 1.
UPDATE impersonation_sessions
SET status = 'stopped',
    ended_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :active_impersonation_id
  AND base_session_id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND version = :expected_impersonation_version;

-- 3. Only when update succeeded (or record already terminal per policy),
--    clear pointer and bump epoch; ROW_COUNT must = 1.
UPDATE auth_sessions
SET active_impersonation_id = NULL,
    session_version = session_version + 1
WHERE id = :verified_base_session_id
  AND actor_id = :verified_actor_id
  AND active_impersonation_id = :active_impersonation_id
  AND session_version = :expected_base_version;

-- 4. Write audit/outbox inside transaction per organizational needs.
-- If any step fails -> ROLLBACK, never commit halfway.
COMMIT;
```

The `ROW_COUNT` comments represent **verification obligations in the application transaction**, not SQL clauses that auto-assert; do not run the script verbatim without those checks. Skip the stop `UPDATE` if IMP is already terminal; take a dedicated idempotent branch. If the base pointer or IMP record mismatches the actor, raise an **integrity failure** instead of picking another target.

### What Can Database Transactions Protect?

If start/stop and write actions use the same base-session lock inside the same database, ordering of effect can be determined. Yet **an UPDATE on session in DB A cannot instantaneously block a write executed by service B in DB B**. Meeting strong cross-service revocation commitments requires fencing tokens, introspection, or an authoritative synchronous authorization source.

## 16. Blocking Stale Requests at Point of Use

An API updating data during impersonation must ensure the **PDP result remains valid at write time**:

```text
BEGIN transaction
  -> lock/read base session with expected sessionVersion
  -> lock/read IMP; verify status=ACTIVE, unexpired
  -> verify actor/target/tenant/action/object/context
  -> lock object and verify state/version/field policy
  -> update object + audit/outbox
COMMIT
```

Example guard inside the same database:

```sql
BEGIN;

-- Stop uses FOR UPDATE on base; write uses FOR SHARE
-- so the two operations cannot race past each other in the same transaction.
SELECT s.id, i.id
FROM auth_sessions AS s
JOIN impersonation_sessions AS i
  ON i.id = s.active_impersonation_id
 AND i.base_session_id = s.id
 AND i.actor_id = s.actor_id
WHERE s.id = :verified_base_session_id
  AND s.actor_id = :verified_actor_id
  AND s.status = 'active'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND s.session_version = :seen_session_version
  AND i.id = :impersonation_id
  AND i.status = 'active'
  AND i.expires_at > CURRENT_TIMESTAMP
  AND i.tenant_id = :verified_target_tenant_id
  AND i.target_id = :target_user_id
FOR SHARE OF s, i;

-- If zero rows -> ROLLBACK, do not execute.
-- Must still evaluate permission + owner/tenant/field/object state afterward.
UPDATE customer_profiles
SET display_name = :validated_name,
    version = version + 1
WHERE tenant_id = :verified_target_tenant_id
  AND id = :target_user_id
  AND version = :expected_profile_version
RETURNING id, version;

-- 0 rows or supplementary policy failed -> ROLLBACK.
COMMIT;
```

Here `SELECT ... FOR SHARE` only **holds the session lock until commit**; it does not prove the actor has permission to edit the profile. Full PEP/PDP checks must accompany it in the same transaction. Every sensitive update path wanting linearizability with stop must use **compatible locking/versioning rules**. If handlers run against a different database, the lock above cannot guarantee safety; use cross-service revocation/fencing.

### When an Action Committed Before Stop

Actions already committed cannot be undone simply by stopping; if emails were sent, roles granted, or money transferred, dedicated business reversal/reconciliation workflows are required. Logs must record **decision time**, **commit time**, and **stop time**. Never rewrite audits to pretend an action didn't happen.

## 17. Caches, Tenant Context, and Permission Contamination

Post-stop, a major risk is **target permissions lingering in memory or caches**:

| Storage Location | Potential Mistake | Control |
| --- | --- | --- |
| Session middleware | Retains `effectiveSubject=customer-42` in cache | Check `sessionVersion`/status at authoritative source |
| PDP decision cache | `PERMIT` from IMP-91 used for base actor | Key by actor, effective subject, IMP, tenant, action, resource, policy/context |
| User profile cache | Target's profile rendered as original actor | Partition caches by identity/mode, purge on stop |
| Tenant resolver | Retains target's `T1` | Re-resolve original actor's tenant |
| Feature flags/entitlements | Target roles become support's roles | Reload permissions, never merge |
| Shared API/CDN cache | Target response served to original actor | Private/no-store or exact permission partitioning |
| Object/GraphQL cache | Target entities reused after mode switch | Clear/segregate normalized cache by session context |
| Client local state | Old forms still hold customer data/IDs | Reset sensitive state, prevent post-stop submission |

**Clearing frontend caches is a privacy/UX measure, not a replacement for server enforcement.** Even if UI clears all state, an old token can still be invoked directly unless the backend enforces revocation.

### Rules for Permission Caches

```text
DecisionCacheKey = hash(
  actorId,
  effectiveSubjectId,
  impersonationId,
  sessionVersion,
  verifiedTenantId,
  action,
  resourceId,
  resourceVersion,
  policyVersion,
  relevantContext
)
```

This is a **conceptual formula**; production keys depend on policy and data models. On stop, session epoch changes so old `PERMIT`s cannot be reused. Any access unable to verify epoch/expiry when policy requires **must not rely on caches to grant access**.

## 18. Multiple Tabs, WebSockets, SSE, and Real-Time Sessions

In a browser, multiple tabs may share one base session:

```text
Tab A: customer page currently impersonated.
Tab B: another page still showing customer data.
Tab C: support dashboard or WebSocket subscription.
```

If Tab A stops, Tabs B and C must **lose target privileges**, not just change Tab A's banner.

### Recommended Rules

1. **Server is source of truth:** every sensitive request/operation must depend on authoritative status/epoch.
2. **Notify other tabs:** `BroadcastChannel` or application events can help refresh UI, never serve as the sole security channel.
3. **Close/re-authorize WebSockets:** authenticating at handshake does not grant eternal message-sending authority.
4. **SSE/subscriptions:** stop streaming target data when IMP reaches terminal state; handle buffered events per policy.
5. **Old tab submits a form:** API must block stale credentials/epochs; never read `userId` from hidden inputs.
6. **Back/forward cache:** navigating back to cached pages must not reactivate IMP; verify status before operating.
7. **Multiple devices:** if IMP binds to one base session, stop ends only that IMP; other sessions belong to separate revocation scope.

Other tabs continuing to display **previously loaded data** is a display/local-retention risk; already-delivered bytes cannot be retracted from the client. Clear state, close views, use `Cache-Control: no-store` where appropriate, and minimize exposed data—never treating them as proof that "all copies were deleted".

## 19. Background Jobs and Asynchronous Operations

A request during IMP may enqueue a job; the worker runs **after IMP has stopped**:

```text
10:09:59  IMP-91 ACTIVE, operator creates export job for R42.
10:10:00  Operator STOPS; IMP-91 becomes STOPPED.
10:10:05  Worker picks up job.
```

At least two business models must be distinguished:

| Model | Post-Stop Behavior | Security Condition |
| --- | --- | --- |
| **Authorize-at-use** | Job blocked if it needs IMP active at run time | Worker checks actor/IMP/tenant/action/resource at execution |
| **Approved delegated capability** | Job may complete under separate granted authority | Capability has explicit scope, audience, expiry, approval, and revocation policy |

Never place `{authorized:true}` in a queue payload and let a worker read multi-tenant data using a broad service account. **An impersonation token and a worker's background privileges do not combine into a valid grant.**

### Illustrative Job Envelope

```json
{
  "jobId": "JOB-61",
  "jobType": "report.export",
  "requestedByActorId": "support-17",
  "effectiveSubjectId": "customer-42",
  "impersonationId": "IMP-91",
  "verifiedTenantId": "T1",
  "resourceId": "R42",
  "requestedAction": "report:export",
  "requestId": "req-615"
}
```

The payload is **metadata**, not authority. The worker must verify message source and policy; it may need a dedicated capability issued by an authoritative service, or verify IMP remains active on use. If an export file was generated pre-stop yet not delivered, evaluate **file publication time** and signed URLs per policy, not merely job creation time.

### Cancel Does Not Equal Revoke

Queues may be unable to delete jobs already picked up by consumers. Sending `cancel` is a **best-effort operation**; PEPs at workers and resource services must still enforce authorization/epoch rules, or stopping impersonation fails its security objective.

## 20. Auditing: Recording Who Stopped, Why, and What Actually Completed

An audit event for the **stop command** must be distinct from events **confirming downstream privilege invalidation**. For example:

```json
{
  "event": "security.impersonation_ended",
  "requestId": "req-620",
  "impersonationId": "IMP-91",
  "realActorId": "support-17",
  "effectiveSubjectIdBeforeStop": "customer-42",
  "targetTenantId": "T1",
  "terminationReason": "operator-stop",
  "priorState": "active",
  "newState": "stopped",
  "sessionEpochBefore": 8,
  "sessionEpochAfter": 9,
  "policyVersion": "support-impersonation-v5",
  "decision": "PERMIT",
  "commitResult": "SESSION_TERMINATED",
  "downstreamInvalidation": "PENDING"
}
```

And a separate event when invalidation completes:

```json
{
  "event": "security.impersonation_invalidation_ack",
  "impersonationId": "IMP-91",
  "sessionEpoch": 9,
  "service": "report-export-api",
  "result": "APPLIED",
  "correlationId": "req-620"
}
```

This is an **illustrative schema**; real systems must decide logging granularity, omit sensitive data, and protect records. **Never log `downstreamInvalidation=COMPLETED`** merely upon committing stop in the database if services have not yet confirmed applying revocation.

### Events to Correlate

| Event | Meaning | Key Data |
| --- | --- | --- |
| `impersonation.started` | Session started | Actor, target, tenant, purpose, approval, expiry |
| `impersonation.action_decision` | Action while impersonating | Real actor, effective subject, action, object, IMP, decision |
| `impersonation.ended` | Voluntary stop committed | Who stopped, which session, terminal state, epoch |
| `impersonation.expired` | Expired per clock | IMP, timestamp, actor, target, policy |
| `impersonation.revoked` | Security/admin revoked | Revoking actor, reason, scope, approval |
| `impersonation.invalidation_ack` | Service applied revocation | Service, epoch/version, outcome |
| `impersonation.post_stop_attempt` | Attempt to reuse stale credential | IMP, actor, action, reason code; no secret logged |
| `impersonation.job_outcome` | Job completed/canceled post-stop | Job ID, policy, result, effective status |

Never log passwords, session cookies, refresh tokens, bearer credentials, MFA secrets, customer payloads, or signed URLs. Internal IDs may also need access controls since they can reveal tenant information.

### Audit Pass Criteria

**A stop event only proves an operation was recorded**, not that every permission path closed. Require evidence that APIs/services stop issuing `PERMIT` from terminal IMPs, and where immediate revocation is required, downstream services enforce epochs or confirm invalidation within bounds.

## 21. Common Implementation Mistakes Table

| Anti-Pattern | Risk | Fix |
| --- | --- | --- |
| Only flip banner from target to original actor | Target tokens stay usable | Server-side stop with terminal state |
| Use client-sent `originalUserId` to return | Principal spoofing / session fixation | Immutable original actor in base session |
| Delete entire actor session to stop then auto-login | Resurrects invalid authentication | Revalidate base; if expired, re-login |
| Stop target by logging out all target devices | Disrupts customer needlessly | Revoke only impersonation credentials |
| Leave IMP `active` while hiding mode in UI | Secondary API paths retain permissions | Transition terminal + PEP status check |
| Update DB status while verifiers check only JWT `exp` | Old access tokens stay accepted | Explicit introspection/epoch/TTL design |
| `catch` revocation error and default `PERMIT` | Fail-open | Without valid evidence, disallow IMP |
| `GET /stop` mutates mode | Side effects via links/crawlers | Use POST + proper CSRF |
| Use standalone cookie unbound to base session | Wrong-actor session splicing | Verify parent, issuer/audience, actor |
| Reuse target PDP cache post-stop | Target rights stick to original actor | Context- and epoch-keyed cache; invalidation |
| Stop in Tab A while Tab B keeps sending requests | Bypass because UI updated only one tab | Server PEP + reauthorize tabs/connections |
| WebSocket checks auth only at handshake | Target subscription persists | Recheck per action/scope, close/re-subscribe |
| Old job carries `authorized=true` | Post-stop export runs with broad service rights | Authorize-at-use or separate policy-bound capability |
| Stop and writes use unsynchronized checks | Stale requests commit post-stop | Shared serialization/fencing/transactions |
| Stop succeeds without audit | Operator untraceable | Terminal event with real actor, target, reason |
| Log only `effectiveUserId` | Actions misattributed to target | Log real actor and effective subject |
| Cleanup fails yet reports `STOPPED` while downstream permits | Broken revocation commitment | Define effective point and invalidation state |
| Retry stop spawns a new IMP | Resurrects terminal session | Idempotent terminal; new flows initialize separately |
| Return target data in error/debug responses | Post-stop info leak | Error sanitization, field-level filtering |
| Use target's `tenantId` as default for original actor | Cross-tenant/permission bleed | Re-resolve original active tenant and membership |

## 22. End-Impersonation Test Matrix

Test suites need **positive, negative, concurrency, failure-injection, and UI/integration** coverage. Each case should inspect terminal states, effective permissions, response bytes, databases, files, and corresponding events.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| IE01 | Support actor stops own active IMP | Terminal + clear pointer + original actor |
| IE02 | Click stop twice (retry after network timeout) | Idempotent, no reactivation |
| IE03 | Another user knowing IMP ID tries stopping it | Cannot manage another person's session |
| IE04 | Client sends `originalUserId=platform_admin` | Field ignored/rejected; actor unchanged |
| IE05 | Base session already expired on stop | Never auto-restores login; IMP unusable |
| IE06 | IMP expired, UI not yet refreshed | Backend grants no target permissions |
| IE07 | Security admin revokes IMP in another session | All requests using that IMP blocked per SLA |
| IE08 | Stop while target account is locked | Never revives target rights; ends cleanly |
| IE09 | Original actor loses admin role during impersonation | Returns to actor without retaining old admin rights |
| IE10 | Actor has stale MFA upon return | Sensitive operations require step-up if policy demands |
| IE11 | Target in T1, original actor has different tenant scope | Does not retain T1 as original actor's right |
| IE12 | Actor stops IMP in T1 then tries reading T1 object via target rights | `DENY` if base lacks permission |
| IE13 | Stop does not log out target's own session | Target remains independently logged in |
| IE14 | Old IMP cookie reused post-stop | Grants no target rights |
| IE15 | Old JWT still has valid `exp` yet IMP stopped | Downstream checks epoch/revocation and rejects per policy |
| IE16 | IMP refresh token used post-stop | Mints no new access token |
| IE17 | Base session token revoked | Cannot recover via saved actor ID |
| IE18 | Spoofed CSRF hits stop endpoint from another site | Blocked per browser security model |
| IE19 | GET request to stop URL | No state change |
| IE20 | Session ID / IMP ID mismatched parent | Never stops wrong session; raises integrity error |
| IE21 | Stale `sessionVersion` | Old context rejected post-stop |
| IE22 | Two concurrent stop requests | Single state transition, no unauthorized double side effects |
| IE23 | Stop and edit race; stop locks first | Edit fails to commit under strict policy |
| IE24 | Edit commits completely before stop | Audit reflects exact order, never fakes rollback |
| IE25 | Stop and new IMP start race | No two active pointers/sessions violating policy |
| IE26 | Tab A stops, Tab B submits target form | Backend rejects old IMP authority |
| IE27 | Old tab restored from browser bfcache | Does not reactivate IMP |
| IE28 | Handshaken WebSocket sends mutation post-stop | Message rejected or socket closed |
| IE29 | Old SSE subscription emits further target events | Stops publishing beyond approved window |
| IE30 | PDP cache returns old `PERMIT` after epoch increment | Never reuses stale decision |
| IE31 | Target response cache reused for base actor | Never returns out-of-scope target data |
| IE32 | List/search/GraphQL APIs use stale context | No access to target objects/fields |
| IE33 | Queued job created pre-stop, runs post-stop | Blocked under authorize-at-use |
| IE34 | Job holds approved independent capability | Runs only within capability's scope/time/audience |
| IE35 | Signed download URL generated inside IMP | Expiry/revocation per policy; none issued post-stop |
| IE36 | Export file created yet unpublished | Rechecked at publication if policy requires |
| IE37 | Role grant from old IMP request commits post-stop | Blocked if action requires live IMP at-use |
| IE38 | PIP times out checking IMP status | Never falls back to allow |
| IE39 | Session store returns IMP missing actor/tenant | Rejects incomplete context |
| IE40 | Policy version changes during impersonation | Enforces defined effective policy |
| IE41 | Outbox invalidation delayed | Logs PENDING state; enforces per SLA |
| IE42 | Duplicate invalidation delivered | Idempotent consumer, never revives credentials |
| IE43 | Actor logs out while IMP active | Dependent IMP invalidated per policy |
| IE44 | Target logs out of own session | Does not create privileges or mis-stop session if unrelated per policy |
| IE45 | Stop audit logs only target, omitting original actor | Test catches missing evidence |
| IE46 | Audit says `STOPPED` yet API mutates target data post-stop | Detects violation and investigates |
| IE47 | Retry stop while base already in ordinary mode | Does not resurrect IMP/target |
| IE48 | T2 user calls stop with T1 credential of another actor | No cross-tenant/session impact |
| IE49 | Session cookie rotated at stop | Client receives valid cookie, no session fixation |
| IE50 | Stop fails due to DB rollback | Never reports stop success; session re-evaluated |

In IE03, "another user" lacks stop permission. If an organization grants security admins **revoke** authority from a control plane, use a dedicated action and audit; never use admin privileges as a blanket bypass on the operator's endpoint.

### Automated Testing Invariants

```text
IMP.status in {STOPPED, EXPIRED, REVOKED}
  => Zero actions grounded in IMP authority receive PERMIT.

Stop succeeds
  => activeImpersonationId no longer points to the stopped IMP.

actorId before / during / after IMP
  => Cannot be mutated into targetId by the client.

sessionVersion incremented
  => Contexts/cached PERMITs from old epochs are invalid.

Responses in base mode
  => Zero target roles, ACLs, tokens, or data carried over unlawfully.

STOP racing WRITE under strict policy
  => Ordering at serialization point preserved with consistent audit.
```

### Unit Tests for the State Machine

```ts
// Pseudocode: mock fixtures and repositories solely for testing.
test("stop is terminal and idempotent", async () => {
  const env = await fixtures.activeImpersonation({
    actorId: "support-17",
    targetId: "customer-42",
    impersonationId: "IMP-91",
  });

  const first = await env.stopAsActor();
  expect(first.mode).toBe("base");
  expect(first.stopOutcome).toBe("stopped");
  expect(await env.impersonationStatus()).toBe("stopped");

  const second = await env.stopAsActor();
  expect(second.stopOutcome).toBe("already-in-base");
  expect(await env.impersonationStatus()).toBe("stopped");
  expect(await env.actorId()).toBe("support-17");
});

test("stale impersonation credential cannot mutate target", async () => {
  const env = await fixtures.activeImpersonation({
    actorId: "support-17",
    targetId: "customer-42",
    impersonationId: "IMP-91",
  });
  const credential = env.currentImpersonationCredential();
  await env.stopAsActor();

  const before = await env.profileSnapshot("customer-42");
  const response = await env.api.patchProfileWithCredential(
    credential, "customer-42", { displayName: "Must not write" }
  );
  expect([401, 403, 409]).toContain(response.status);
  const after = await env.profileSnapshot("customer-42");
  expect(after).toEqual(before);
});
```

This code **illustrates test structure**, not an existing runner or helpers. When stop succeeds yet a request committed **before** stop, data cannot magically roll back; tests must use barriers/transactions or traces to distinguish exact ordering.

## 23. Post-Stop Incident Response Playbook

Suppose audit records `IMP-91 STOPPED` at 10:10 yet the system discovers `report-export-api` still allowed downloading target files at 10:12. Required steps:

1. **Contain:** action type, resource, tenant, service, token/grant, session epoch, timestamps, and potentially exposed data.
2. **Close exposure:** invalidate related credentials, caches, and signed URLs where possible; temporarily gate sensitive features per incident response procedures.
3. **Trace decision:** did PEP check IMP status/epoch; did PDP use stale caches or fail PIP?
4. **Verify timeline:** when did stop commit, when did services sync revocation, when did requests start and commit?
5. **Measure blast radius:** only IMP-91 or multiple sessions/tenants affected by the same buggy code; which files/events were released?
6. **Remediate root cause:** add enforcement, fencing, token revocation, or proper cache partitioning.
7. **Regression test:** reproduce with stale tokens, WebSockets, workers, caches, and alternate routes.
8. **Preserve evidence:** audits/correlations and remediation owners; decide notifications/compliance actions per organizational procedures.

Never delete IMP records or related logs to "clean up" before investigating. At the same time, preserve evidence with privacy controls and retention governance.

## 24. Hands-On Exercise: Ending a Multi-Tenant Support Impersonation Session

An invoice-management SaaS has:

```text
Actor: support-17, session SID-BASE-7.
Target: finance-user-42 in tenant T1.
IMP-91: active, target T1, scope invoice:read and invoice:comment.
Original actor holds support:ticket:read yet lacks invoice:read in T1.
IMP access token has 10-minute TTL, separate refresh credential.
Export jobs can be enqueued via a secondary API.
```

Simultaneously:

```text
10:05:00  Support opens invoice INV-42.
10:09:50  Tab A sends PATCH comment on INV-42.
10:09:51  Tab B holds an open WebSocket subscribed to invoice events.
10:10:00  Tab C sends POST /impersonations/current/stop.
10:10:01  Background worker picks up job from queue.
10:10:02  API retry request carries stale access token.
```

**Tasks:**

1. Distinguish `actorId`, `effectiveSubjectId`, `verifiedTenantId`, `baseSessionId`, and `impersonationId`.
2. Design the state machine and explain why `STOPPED → ACTIVE` is invalid.
3. Choose base-overlay or child-session architecture; list trade-offs on stop.
4. Write a stop API accepting no `originalUserId`/`actorId` from the client; protect CSRF if cookie-based.
5. Design a transaction/CAS to set IMP terminal, clear pointer, bump session epoch, and write outbox.
6. Choose policy for handling the in-flight PATCH: linearization point and at-commit guard.
7. Explain why an old JWT with unexpired `exp` may still work if downstream skips revocation checks.
8. Propose how to block IMP refresh credentials from minting new tokens post-stop.
9. Describe handling Tab B's WebSocket and Tab A's stale data, distinguishing UX from server authorization.
10. Choose authorize-at-use or independent capability for background jobs; write worker guardrails.
11. Explain why `support-17` does not inherit `finance-user-42`'s invoice rights post-stop.
12. Create an audit event with real actor, target, IMP, tenant, reason, version, and execution outcome.
13. Write at least 15 tests: double stop, stale JWT, forged body, stale cache, wrong tenant, CSRF, stop/write race, worker, and socket.
14. Design an incident report if INV-42's file was still exported post-stop and how to measure revocation lag.

**Reference Hints:** True termination means **the server stops granting permissions based on IMP-91** and returns to the original actor **only if base authentication remains valid**. Swapping the UI banner is insufficient. Stop neither automatically undoes previously committed requests nor automatically invalidates distributed JWTs unless downstream enforcement exists.

## 25. Implementation and Evaluation Checklist

- [ ] Clearly define STOP, EXPIRE, REVOKE, LOGOUT, and original-actor restoration policies.
- [ ] Real actor ID is immutable, separate from effective subject/target across all contexts.
- [ ] Impersonation has trusted ID, parent/base session, tenant, target, scope, expiry, and version.
- [ ] Stop protected by authentication and authorization matching actor/session; security revoke uses a dedicated action.
- [ ] Never trust client-sent actor/target/role/tenant to switch identities.
- [ ] Terminal states never revert to ACTIVE; retry stop is idempotent.
- [ ] Use POST and CSRF protections whenever browser cookies may attach automatically.
- [ ] Never require target login to stop; never accidentally log out target's independent sessions.
- [ ] Base session re-verified; if expired, require re-login—never auto-login.
- [ ] Post-stop, carry over zero target roles, MFA, ACLs, tenants, resources, or credentials.
- [ ] IMP access/refresh tokens enforce revocation/introspection/epoch/TTL matching real SLA.
- [ ] APIs and workers never accept stale JWTs/credentials beyond approved bounds.
- [ ] Stop and sensitive writes share clear consistency models/fencing to prevent TOCTOU.
- [ ] Multi-tab, back/forward, WebSockets/SSE, and secondary APIs never retain target authority.
- [ ] PDP, resource, and client caches partitioned/invalidated by actor–target–IMP–epoch–tenant.
- [ ] Background jobs, file exports, and signed URLs enforce authorization at use/publication per policy.
- [ ] Audits distinguish real actor, target, tenant, IMP, reason, decision, commit, and invalidation.
- [ ] On session/PIP/PDP/policy failure, never fall back to `PERMIT`.
- [ ] Post-stop tests verify responses, DB, files, queues, sockets, caches, and audits.
- [ ] Explicitly document distributed revocation latency commitments; never promise instant revocation unverified.
- [ ] If break-glass/support exceptions exist, govern scope, approval, expiry, and review separately.

## 26. Takeaways

**Ending impersonation is a server-side authorization state transition, not a UI toggle.** A `STOPPED`, `EXPIRED`, or `REVOKED` session can no longer produce `PERMIT`s for the target context; the original actor is restored **only with valid current authentication and permissions**. Designs must preserve real actor identity, atomically update state and epochs, invalidate credentials and caches per scope, handle concurrent requests and async jobs per policy, and record clear audits of both decisions and outcomes. **Without a valid final `PERMIT` for subject–action–resource–context, the PEP must not execute protected operations.**
