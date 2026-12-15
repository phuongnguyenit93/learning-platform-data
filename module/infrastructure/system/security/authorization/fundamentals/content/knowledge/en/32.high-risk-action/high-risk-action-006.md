# Confirmation binding: Binding Confirmation to the Exact High-Risk Action

An "Are you sure?" dialog does not guarantee the system will execute the **exact action the user just reviewed and agreed to**. Between displaying confirmation details and processing the command, parameters can be altered, the login session can change, permissions can be revoked, or the same request can be submitted again. **Confirmation binding** is the mechanism that ties a confirmation act to a **specific operational intent**—covering who acts, in which tenant, which action, affecting which object, with which parameters, and within which time window.

This lesson belongs to the **High-risk action** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The goal is to apply subject–action–resource–context, RBAC/ABAC, and object- and tenant-level permissions to sensitive confirmation flows; enforce permissions server-side, preserve audit trails, and test privilege bypass vectors.

## 1. The problem: confirming one thing yet executing another

Suppose an organization-management platform lets tenant owners grant the **admin** role to another member. This operation expands privileges across a broad scope.

An insecure flow might unfold as follows:

1. The UI displays: "Grant admin role to **Binh** in **Organization A**?"
2. The operator clicks **Confirm**.
3. The browser sends the final request with `targetUserId`, `tenantId`, and `newRole` from client-held state.
4. The server checks only `confirmed: true` and updates the database.

If client state is modified from `targetUserId=Binh` to another account, from `newRole=editor` to `admin`, or across tenants, the server may execute a command mismatching what was shown. If confirmation is merely a boolean flag, that flag can also be reused for an entirely different action.

Distinguish four related mechanisms:

| Mechanism | Question to answer | What that mechanism does **not** guarantee by itself |
|---|---|---|
| **Authorization** | Does the subject have permission to perform this action on this resource right now? | That the user intentionally confirmed the action |
| **Confirmation binding** | Does this confirmation match the exact frozen operational intent? | That the subject still holds permission at execution time |
| **Step-up authentication** | Has the actor proven identity at an appropriate assurance level? | That the authentication proof was bound to *this specific transaction* |
| **Replay / idempotency control** | Is the same intent prevented from executing twice? | That all parameters or permissions are valid |

Therefore, a valid confirmation **does not replace** authorization checks. At execution time, RBAC/ABAC permissions and record state must still be re-evaluated.

## 2. Components that must be bound together

Treat a confirmation request as a **pending intent**. The server creates this intent after authenticating the caller and normalizing parameters. A pending record may contain:

| Field | Purpose |
|---|---|
| `confirmationId` | Random, unpredictable ID referencing a unique confirmation flow |
| `actorId` | Subject who created the intent, taken from the verified session |
| `sessionBinding` | Server-managed session identifier or authentication context; restricts confirming from another session |
| `tenantId` | Verified tenant boundary |
| `action` | Exact business verb, e.g., `membership.promote_to_admin` |
| `resourceId`, `targetId` | Affected object and privilege recipient |
| `payload` | Immutable business parameters, e.g., `newRole=admin` |
| `expectedVersion` | Target record version at preparation time; detects stale data |
| `expiresAt` | Confirmation expiration timestamp |
| `status`, `consumedAt` | State: `pending` / `consumed` / `expired` / `cancelled` |
| `intentDigest` (optional) | Fingerprint of the canonicalized intent for binding step-up proofs and audits |

These components must be bound at both **preparation time** and **execution time**. For instance, confirming "grant admin to Binh in tenant A" must not be usable to grant admin to An, grant privileges in tenant B, delete an account, or modify another record's role.

`confirmationId` is not a credential granting privilege bypass. Even if someone obtains this ID, the server must still verify actor, tenant, session, permissions, and active conditions. An unpredictable ID is only one layer of defense.

### What should be frozen?

- **Object:** target resource ID and meaningful business relationships.
- **Action:** action name, business operation, privilege tier, or impact level.
- **Values:** fields that change outcomes, such as new role, transfer amount/recipient, or explicit record list in bulk deletion.
- **Relevant context:** tenant, actor, session, step-up method, deadline.
- **Execution preconditions:** expected version or state to reject stale intents.

You do not need to store the entire raw HTTP request. Store the **server-validated, canonicalized business payload**, since variations in JSON key order, Unicode forms, or defaults easily make raw-request hashing inconsistent. When using a digest, compute it from a well-defined canonical format and still retain or verify the original content.

## 3. Flow: prepare → display → confirm → execute

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant S as Server
    participant D as Database

    U->>C: Choose grant admin to member
    C->>S: POST prepare (action + target)
    S->>D: Check role, tenant, state
    S->>D: Save immutable pending intent
    S-->>C: confirmationId + summary + expiresAt
    C-->>U: Display exact server summary
    U->>C: Confirm (and step-up if required)
    C->>S: POST confirm (confirmationId + proof)
    S->>D: Lock intent, check session, TTL, proof
    S->>D: Re-check permissions, version; update + consume
    D-->>S: Commit or rollback
    S-->>C: Outcome/receipt
~~~

**Prepare phase:**

1. Authenticate caller, determine tenant, and check initial permissions.
2. Validate input data and verify recipient/object belongs to the exact tenant.
3. Create a pending record with **immutable** action and payload; generate random ID via a secure CSPRNG; set a short TTL, such as 5 minutes (value depends on product risk).
4. Generate a **summary from the exact pending intent** for display: "You are about to grant Admin role to Binh (ID …) in Organization A." Display friendly names alongside distinguishing identifiers to disambiguate same-named entities.

**Confirm phase:**

1. Accept only `confirmationId` and necessary confirmation/step-up evidence. Never let the client alter role, target, or tenant of a pending intent.
2. Authenticate the request and enforce CSRF protection if using session cookies; verify actor, session, tenant, action, TTL, and unconsumed state.
3. If the operation requires step-up, verify valid evidence **for this exact pending intent**.
4. Re-read data and authorization decisions **immediately before writing**. If permissions, status, or version changed so conditions no longer hold, reject and require creating a new intent.
5. Perform the update, consume the intent once, and write audit logs **within the same transaction** for internal data that shares transactional boundaries.

If the user changes their selection in the UI (picks someone else, edits role, switches tenant), they must **re-prepare** and view fresh content. Never reuse an old confirmation for a new payload.

## 4. API example: granting tenant administrator privileges

The example below uses two steps to grant admin to member `u_binh` in tenant `t_a`. Paths and structures are framework-agnostic illustrations.

### Step 1: prepare the intent

~~~http
POST /tenants/t_a/high-risk-actions/prepare
Content-Type: application/json

{
  "action": "membership.promote_to_admin",
  "targetUserId": "u_binh"
}
~~~

The server resolves `actorId` from the session, verifies the actor is an **active owner** of tenant A and the target member is valid, then saves an intent with `targetUserId=u_binh`, `newRole=admin`, and the member's current version. The `admin` role is fixed by the **server-declared action**; clients cannot arbitrarily escalate roles by injecting extra fields outside the API contract.

~~~json
{
  "confirmationId": "ci_7nDqvU9r",
  "expiresAt": "2026-11-28T12:10:00Z",
  "summary": {
    "action": "Grant administrative privileges",
    "tenant": "Organization A",
    "target": "Binh (u_binh)",
    "newRole": "admin"
  }
}
~~~

IDs and timestamps are illustrative only. Summaries must be rendered safely (escaping user data) to prevent XSS. In production, IDs should use cryptographic random generators with sufficient entropy.

### Step 2: confirm

~~~http
POST /tenants/t_a/high-risk-actions/confirm
Content-Type: application/json
X-CSRF-Token: <valid-token>

{
  "confirmationId": "ci_7nDqvU9r",
  "stepUpProof": "<proof-bound-to-this-intent>"
}
~~~

The server loads the pending record by `confirmationId`, reads **target and role from server storage**, and re-checks actor, session, tenant, action, version, and authorization conditions. Never trust privilege-granting payloads sent back from the client during confirm.

A `confirmed: true` field, a checked box, or the client resending the original request body is **not** secure intent-binding evidence.

## 5. Storage design and single-use execution

Pending intents can be backed by a database table:

~~~sql
CREATE TABLE pending_confirmations (
    id                 UUID PRIMARY KEY,
    actor_id           UUID NOT NULL,
    session_hash       BYTEA NOT NULL,
    tenant_id          UUID NOT NULL,
    action             TEXT NOT NULL,
    target_member_id   UUID NOT NULL,
    target_version     BIGINT NOT NULL,
    payload            JSONB NOT NULL,
    intent_digest      BYTEA NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    status             TEXT NOT NULL DEFAULT 'pending',
    consumed_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (status IN ('pending', 'consumed', 'expired', 'cancelled'))
);
~~~

UUID types assume the system uses UUIDs; adjust if using other ID formats. `session_hash` is a server-generated session-binding value; never write raw access tokens or secrets to the database or audit logs. `intent_digest` can link step-up challenges to the record; the hash itself **does not grant permission**.

The TypeScript pseudocode below clarifies mandatory check points. `tx.*` methods are **illustrative business interfaces**, not built-in ORM APIs:

~~~typescript
type Principal = {
  userId: string;           // from verified session
  tenantId: string;         // verified active tenant
  sessionBinding: string;   // server-managed session identifier
};

async function preparePromoteAdmin(
  db: Db,
  actor: Principal,
  targetUserId: string
) {
  const owner = await db.memberships.find(actor.tenantId, actor.userId);
  const target = await db.memberships.find(actor.tenantId, targetUserId);

  if (!owner || owner.status !== "active" || owner.role !== "owner") {
    throw new ForbiddenError();
  }
  if (!target || target.status !== "active" ||
      target.role === "admin" || target.role === "owner") {
    throw new InvalidTargetError();
  }

  const intent = await db.pendingConfirmations.insert({
    id: secureRandomId(),
    actorId: actor.userId,
    sessionHash: hashSessionBinding(actor.sessionBinding),
    tenantId: actor.tenantId,
    action: "membership.promote_to_admin",
    targetMemberId: target.userId,
    targetVersion: target.version,
    payload: { newRole: "admin" },
    expiresAt: addMinutes(clock.now(), 5),
    status: "pending"
  });

  return {
    confirmationId: intent.id,
    expiresAt: intent.expiresAt,
    summary: makeServerSideSummary(intent, target)
  };
}
~~~

On confirm, load the intent, verify second-factor authentication binds the exact `intentDigest` / `confirmationId`, then lock and update data inside a transaction. Never trust roles embedded long ago in a session if the application supports immediate revocation.

~~~typescript
async function confirmPromoteAdmin(
  db: Db,
  actor: Principal,
  confirmationId: string,
  stepUpProof: StepUpProof
) {
  // verifyIntentProof verifies and records proof for exact intent.
  // Challenge generation/signature verification is implemented separately, never client-confirmed.
  const verified = await verifyIntentProof(actor, confirmationId, stepUpProof);

  return db.transaction(async (tx) => {
    const intent = await tx.pendingConfirmations.lockById(confirmationId);
    // lockById corresponds to SELECT ... FOR UPDATE.

    if (!intent || intent.status !== "pending" ||
        intent.expiresAt <= clock.now()) {
      throw new InvalidConfirmationError();
    }

    if (intent.actorId !== actor.userId ||
        intent.tenantId !== actor.tenantId ||
        !constantTimeMatch(
          intent.sessionHash,
          hashSessionBinding(actor.sessionBinding)
        ) ||
        intent.action !== "membership.promote_to_admin") {
      throw new ForbiddenError();
    }

    // Step-up evidence must belong to exact intent, be unconsumed,
    // meet required strength, and be verified once server-side.
    await tx.stepUpProofs.requireAndConsume({
      verified,
      actorId: actor.userId,
      confirmationId: intent.id,
      digest: digestCanonicalIntent(intent)
    });

    const owner = await tx.memberships.lock(
      intent.tenantId,
      intent.actorId
    );
    const target = await tx.memberships.lock(
      intent.tenantId,
      intent.targetMemberId
    );

    if (!owner || owner.status !== "active" || owner.role !== "owner" ||
        !target || target.status !== "active" ||
        target.role === "admin" || target.role === "owner" ||
        target.version !== intent.targetVersion) {
      throw new StaleOrUnauthorizedError();
    }

    // Version-checked update prevents acting on stale snapshots.
    const changed = await tx.memberships.promoteToAdminIfVersion(
      intent.tenantId,
      intent.targetMemberId,
      intent.targetVersion
    );
    if (changed !== 1) throw new StaleOrUnauthorizedError();

    await tx.pendingConfirmations.consume(intent.id);
    await tx.audit.insertAuthorizationEvent({
      actorId: actor.userId,
      tenantId: intent.tenantId,
      targetMemberId: intent.targetMemberId,
      action: intent.action,
      result: "success",
      confirmationId: intent.id
    });
    return { result: "success", confirmationId: intent.id };
  });
}
~~~

In a real system, **every** role-update path must follow consistent locking/transactions and policy checks. `promoteToAdminIfVersion` must check version in its UPDATE predicate, increment version afterward, and never demote an `owner` to `admin`. Other policy rules (such as owner caps, tenant status, policy version, object-level permissions) must also be re-evaluated. If policy changed after prepare, reject the old intent and force re-preparation.

**Why use transactions and row locks?** Two nearly simultaneous confirm requests must not both observe `pending` and execute. With `SELECT ... FOR UPDATE`, the second request waits for the first to finish; it then observes `consumed` and performs no duplicate update. Version predicates further protect the target record before modification. If the transaction fails, both the role update and consumption marker roll back.

If the operation involves side effects outside the database (sending notifications, calling payment providers, deleting cloud resources), do not assume the database transaction rolls back external calls. Record an **outbox event in the same transaction**, and process externally using consumers with idempotency keys and proper retry logic.

## 6. Step-up must bind to the exact transaction when strong assurance is needed

Certain operations require additional authentication, such as transferring ownership, lowering data protection, granting powerful roles, deleting entire tenants, or transferring funds.

**Checking only "completed MFA within 10 minutes"** may satisfy a session-based reauthentication policy, yet fails to prove the user confirmed the **exact content of the current transaction**. If the product requires *transaction-specific confirmation*, bind step-up evidence to the immutable intent:

1. Server generates a challenge bound to `confirmationId`, `intentDigest`, actor, and session; the challenge has a TTL and single-use semantics.
2. The UI displays the exact content the server will execute. For sensitive operations, confirm critical fields such as recipient, amount, tenant, or role.
3. Server verifies proof/signature/challenge per the chosen authentication method, binds the result to the **exact intent**, and marks the proof consumed once.
4. Afterward, re-check authorization and resource state before committing.

For example, WebAuthn proves the user controls an authenticator and satisfied user verification when required. The application can store the association between the WebAuthn challenge and the server-side intent digest to verify binding. However, **standard WebAuthn does not guarantee the authenticator displayed the transaction content**; if you need proof that the user viewed and signed those exact fields on a trusted device, build a dedicated transaction-display/signing flow.

SMS OTP or TOTP merely re-entered in a session, without specific binding to the intent, does not constitute proof of consent to every transaction field. Clearly distinguish the assurance guarantees of each design and chosen threat model.

## 7. Common pitfalls that break binding

| Mistake | Risk | Remediation |
|---|---|---|
| Confirm resends `targetId`, `newRole` and server uses them directly | Swaps recipient or escalates privilege outside approved content | Store payload server-side; confirm looks up pending intent only |
| Stores only `confirmed: true` per user | Reuses confirmation of one action for another | Issue distinct `confirmationId` for each frozen intent |
| Intent unbound to actor/session | Someone else uses the ID to confirm | Check actor, tenant, `sessionBinding`, and proof |
| Missing TTL or consumed flag | Replayed or stale confirmation | Enforce time limits and atomic consumption |
| UI builds summary independently of server payload | User sees one thing, server executes another | Generate summary from the same immutable intent record |
| Checks role at prepare, skips check at confirm | Revoked permissions still execute | Re-check RBAC/ABAC/tenant at commit |
| Resource changes after prepare | Operates on wrong state or values | Check version/state, reject stale intents |
| Shared step-up across all actions | Proof for intent A confirms intent B | Bind proof to action + `intentDigest` and prevent replay |
| Frontend-only confirmation | API called directly or JS bypassed | Enforce checks server-side |
| Uses signed tokens without replay tracking | Valid token used multiple times | Maintain one-time/revocation state or consumed store |
| Batch binds only item count, not target set | Swaps affected objects while keeping count identical | Freeze exact ID list/selection criteria and versions or snapshot |

For bulk operations, define what "selected" means: a specific set of IDs versus a filter whose results shift over time. If the UI displays 27 selected records and the server later re-runs a dynamic query and deletes 31 records, that **alters the intent**, even though the user clicked the same confirm button. Freeze the target set or warn when results change and require re-confirmation.

If choosing **self-contained signed tokens** instead of database pending intents, the token must integrity-protect all bound fields and validate `aud`/`purpose`, actor, tenant, expiration, and single-use consumption. Signatures **do not automatically solve replay, permission revocation, or stale data states**; the system still needs corresponding server-side controls.

## 8. Designing responses, auditing, and user experience

Confirmation UIs should present attributes that directly inform the decision: **action, resource, affected person, tenant, new value, consequences, and irreversibility**. Avoid generic "Continue?" prompts for all operations. When names collide, display IDs or appropriately masked emails to disambiguate. Rendered data must be escaped against XSS.

When an intent expires or data changes, return a clear response, such as "Content or access permissions have changed. Please review and confirm again." Never silently create another intent and proceed using the old click.

A workable API convention:

- **401 Unauthorized:** no valid authenticated session.
- **403 Forbidden:** caller currently lacks permission for the operation.
- **404 Not Found:** usable when hiding the existence of an unauthorized resource/intent.
- **409 Conflict:** resource data or version changed; a new intent is required.
- **410 Gone** or **409 Conflict:** intent expired or already consumed; choose one consistent convention and avoid info leaks.
- **200/201/204:** completed; if a request arrives again because a success response was lost, you may return the processed receipt **for the exact actor and intent** without re-executing.

Audit logs should capture at minimum appropriate fields: `actorId`, `tenantId`, `action`, `targetId`, `confirmationId`, intent fingerprint, prepare/confirm timestamps, outcome, normalized denial reasons, and correlation ID. **Never log raw OTPs, WebAuthn secrets, session tokens, or unnecessary sensitive details.** Audit read permissions and retention periods are also part of security policy.

Reducing repetitive confirmation prompts is a reasonable UX goal, yet never drop binding for genuinely high-risk operations. Step-up strength, TTL, and summary detail should match the action's impact.

## 9. Confirmation binding test matrix

Test against real APIs with at least two tenants, two subjects, multiple sessions, and multiple target records—not merely unit-testing a token comparison helper.

| Scenario | Expectation |
|---|---|
| Tenant A owner prepares and confirms valid target, same session, unexpired | Succeeds exactly once |
| Same `confirmationId` sent twice consecutively | Data mutated at most once |
| Two concurrent confirm requests | Only one transaction recorded; the other produces no duplicate effect |
| Attacker alters `targetUserId` or `newRole` in confirm | Cannot alter stored payload; better to reject off-schema fields |
| Tenant A confirmation ID used in tenant B | Denied |
| User B obtains user A's `confirmationId` | Denied, reveals none of A's data |
| Same actor in different session when session binding required | Denied |
| Expired confirmation | Does not execute; requires re-prepare |
| Owner loses privileges after prepare | Denied at confirm |
| Target member changes role/version after prepare | Reject stale intent |
| Step-up proof generated for another intent | Denied |
| Step-up proof already consumed | Denied |
| Missing CSRF token with cookie session | Reject state-changing request |
| Confirm succeeds yet client drops response | Retry causes no duplicate effect |
| Audit or outbox fails inside transaction | Consistent rollback per policy |
| Batch target set changes after prepare | No side effects outside confirmed target set |

Beyond happy paths, run input fuzzing, multiple actions with similar payload shapes, switching users/tenants mid-flow, reusing IDs post-logout, modifying permissions during confirm, and testing under the application's actual database role (if using Row-Level Security).

## 10. Implementation checklist

1. **Canonicalize and freeze intent server-side** at prepare; build summaries from that exact intent.
2. **Bind full subject–action–resource–context:** actor, tenant, session, action, target, and all critical business parameters.
3. **Enforce TTLs and single-use:** generate IDs/challenges with cryptographically secure randomness.
4. **Re-verify authorization at execution time**, including tenant roles, object permissions, status, and required versions.
5. **Bind step-up proofs to the intent** when transaction-specific confirmation is needed; distinguish identity verification from intent verification.
6. **Lock/consume/update atomically**, design idempotency for retries, and use an outbox for off-database effects.
7. **Defend against CSRF, XSS, error/log leakage**, and test all cross-user/cross-tenant/replay/race cases.
8. **Reject on change**, surface updated details, and require fresh user confirmation.

### Self-check

- Why does a dialog with "Cancel" and "Agree" buttons not guarantee confirmation binding?
- If a user completed MFA 5 minutes ago, what does that prove and what does it fail to prove about the current admin-grant request?
- When an actor loses owner privileges or the target member changes roles after preparation, how must the server handle the old confirmation?
- How do you ensure two concurrent confirm requests do not trigger two fund transfers, role grants, or deletions?
- Why can signing a payload with HMAC without tracking one-time state still allow replay?

**Key takeaway:** a trustworthy confirmation must point to **one immutable, active intent belonging to the right subject and context**, with permissions re-checked before execution. This binding turns "the user just clicked Agree" into a verifiable, auditable, and safely executable decision even if clients, permissions, or data change between steps.
