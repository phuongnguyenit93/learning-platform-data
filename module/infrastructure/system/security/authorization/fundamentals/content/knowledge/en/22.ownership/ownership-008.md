# Owner change audit

## Learning objectives

After this lesson, you can:

1. Explain why **ownership change (owner change)** is a sensitive authorization operation and why it requires reliable **auditing**, not merely an HTTP log line.
2. Distinguish **object owner**, **tenant owner**, creator, manager, and the **actor performing the operation**; identify the exact subject and scope for each event.
3. Design audit records capturing **before/after**, actor, action, tenant, resource, request origin, policy decision, version, and execution outcome without trusting client-asserted facts.
4. Implement **server-side PEP/PDP**, transactions/conditional updates, and **atomic audit + outbox in the same commit** to prevent unauthorized owner changes, BOLA/IDOR, cross-tenant bypass, privilege escalation, and TOCTOU bugs.
5. Verify **completeness, traceability, integrity, and audit read permissions**, handle retries, concurrency, approval/revocation workflows, and design a security test matrix.

## 1. Why does owner change need dedicated auditing?

In multi-tenant systems, **ownership** frequently affects permissions directly: an owner may view, edit, share, transfer, or delete a resource depending on policy. Transferring ownership from Lan to Minh can alter **both users' permissions** even if no role or other ACL was touched.

Example:

```text
Document D42, tenant North
  ownerId: user:lan
  status: active
  version: 7

Request: transfer owner to user:minh

Upon success:
  ownerId: user:minh
  version: 8
  audit: owner_changed(D42, North, Lan -> Minh, who acted, why...)
```

**It is insufficient** if the server simply updates `ownerId` and logs "D42 updated". Investigators need to know **who** requested it, **which permission** allowed it, who the **before/after** owners were, in **which tenant**, at **what time**, under which request/job, whether the transaction **truly committed**, and whether records were tampered with or missing.

Owner change is an especially high-risk operation:

- **Privilege transfer:** the new owner may gain broader rights; the old owner may lose rights.
- **Self-escalation:** an attacker submits their own `newOwnerId` to hijack someone else's resource.
- **Cross-tenant:** transferring rights/objects to a user in another tenant forbidden by policy.
- **BOLA/IDOR:** swapping `documentId` to act on a document outside the actor's scope.
- **Repudiation:** after an incident, inability to prove who acted if audits are missing or inaccurate.
- **TOCTOU:** checking ownership at T1 while owner or membership changes before commit at T2.

Auditing provides **evidence for traceability and compliance**; it **never replaces** PEP/PDP rejection of unauthorized actions.

## 2. Different meanings of "owner"

| Concept | Example | Must distinguish |
| --- | --- | --- |
| **Resource owner** | `document.ownerId=user:lan` | Principal owning a **specific document** per policy |
| **Tenant owner** | Ngoc owns tenant North | **Tenant** administration/transfer rights via dedicated workflow |
| **Creator** | `createdBy=user:hoa` | Who originally created the resource; usually **unchanged** on owner change |
| **Manager/custodian** | Operational steward | Not implicitly owner for authorization |
| **Requester/actor** | User Lan calling the transfer API | Authenticated user currently **requesting** the change |
| **Approver** | Admin or target owner consenting | Approver under a dedicated **workflow** |
| **Executor/service** | `service:ownership-worker` | Workload executing a job; **distinct** from requester |
| **Beneficiary/new owner** | Minh receiving D42 | Transferee; must be eligible to receive |

A record can carry `ownerId`, `createdBy`, and `tenantId`. Changing only `ownerId` **must never** silently overwrite `createdBy` or `tenantId`.

**Tenant ownership transfer** usually carries far greater impact than document ownership transfer (billing, identity, SSO, administration). It requires dedicated actions and workflows, potentially fresh MFA, mutual consent, support approval, and "last owner" protection. Code examples in this lesson focus on **intra-tenant document owner changes**, granting no authority to transfer tenant ownership.

## 3. Minimal actions and permissions

Do not reuse a generic `document:update` action for owner transfers if the product requires strict ownership governance. Use dedicated actions:

| Action | Purpose | Illustrative conditions |
| --- | --- | --- |
| `document:read` | Read document | Role + tenant + owner/ACL + classification |
| `document:update` | Edit normal metadata/content | Editor role + object grant |
| `document:owner:transfer` | **Change document owner** | Current owner + valid role + MFA + same-tenant target |
| `document:owner:request` | Propose owner transfer | Current owner and eligible target |
| `document:owner:accept` | Recipient accepts | Exact recipient and unexpired request |
| `document:owner:override` | Admin emergency owner change | Special permission + approval/JIT + audit |
| `tenant:ownership:transfer` | Change tenant owner | Separate tenant workflow; never reuse document rules |
| `audit:owner-change:read` | View owner-change history | Audit read permission scoped by tenant/object/field |

In the lesson's **illustrative policy**:

1. Actor is authenticated, account active, with active `editor` membership in **D42's tenant**.
2. Actor is the **current owner** of D42; never trust `oldOwnerId` in the body as evidence.
3. D42 is `active`, no `legalHold`, tenant active.
4. Recipient is a **different user** with active membership in the same tenant and eligible to receive.
5. Actor's MFA was verified by IdP/session within **5 minutes**.
6. Successful transfer must be recorded in the **same transaction** as the audit and outbox events.

This is a technical learning policy. A production system may require recipient **acceptance** beforehand, or let another role transfer via workflow; make such rules and audits **explicit** rather than adding unlogged exceptions.

## 4. First establish the right resource and right tenant

Suppose the client sends:

```http
POST /tenants/North/documents/D42/transfer-owner
Authorization: Bearer <token>
Content-Type: application/json

{"newOwnerId":"user:minh"}
```

Each field must be interpreted properly:

- `tenantId=North` in the path is the **requested target tenant**, not proof the caller belongs to North.
- `D42` is a **client-selected Object ID**; fetch from DB constraining `id + tenantId`.
- `newOwnerId=user:minh` is a **proposed recipient**, not proof Minh exists or is eligible.
- `oldOwnerId` must come from the **actual DB record at check/commit time**, never copied from body.
- Actor ID must come from the **verified session/token**, never from an `X-Actor` header or `requestedBy` body field.
- `action=document:owner:transfer` must be bound by the handler, never letting the client downgrade it to `document:update`.

```text
Insufficient:
  authenticated(actor)
  AND syntacticallyValid(documentId)
  AND clientBody.oldOwnerId == actor.id

Required:
  authenticatedActor == currentDbOwner
  AND actorMembership.tenantId == document.tenantId == requestedTenant
  AND newOwnerMembership.tenantId == requestedTenant
  AND actionPermission AND contextPolicy
  AND commit time guards
```

**Unpredictable UUIDs or checking only an editor role do not replace object-level authorization.** If D43 is in the same tenant yet owned by someone else, Lan cannot transfer D43 merely because she knows ID D43.

## 5. Two distinct audit types: decisions vs. committed changes

To avoid false conclusions, separate:

| Event | When? | What does it state? |
| --- | --- | --- |
| **Authorization decision** | PDP evaluated | `PERMIT`/`DENY` for action given facts and policy version |
| **Owner change committed** | Owner-write transaction committed | Owner truly changed from A to B at a specific version |
| **Attempt denied** | Caller refused with no DB write | An unauthorized owner-change attempt occurred |
| **Attempt failed/conflict** | Check may have returned PERMIT yet commit failed | Must not report success; must not emit "changed" event |
| **Approval/acceptance** | Transfer workflow step completed | One step consented; **owner has not necessarily changed** |
| **Outbox delivery** | Relay publishes notification post-commit | Event delivered to consumer; may redeliver |

**`PERMIT` does not mean "owner changed"**; HTTP `200` may only be returned after the operation commits per API contract. `202 Accepted` in async workflows means only that the request/job was accepted, not that ownership changed.

If audit logs write `"owner_changed"` before the database update, or emit an external event before the transaction rolls back, the system produces **false evidence**. Conversely, updating ownership in the database without recording an audit is a **traceability gap**.

## 6. Minimum fields of an owner change audit record

An audit event typically needs:

| Field | Example | Meaning |
| --- | --- | --- |
| `eventId` | `evt-9c...` | Unique event identifier supporting deduplication |
| `eventType` | `document.owner.changed` | Clear semantic event name |
| `occurredAt` | DB/server timestamp | When the change committed |
| `tenantId` | `North` | Security scope of the resource |
| `resourceType`, `resourceId` | `document`, `D42` | Exact object |
| `oldOwnerId` | `user:lan` | **Prior** owner, read from locked DB row |
| `newOwnerId` | `user:minh` | **New** owner, verified same-tenant membership |
| `actorId`, `actorType` | `user:lan`, `user` | Authenticated principal making the request |
| `executorId` (if any) | `service:ownership-worker` | Workload executing the operation |
| `action` | `document:owner:transfer` | Actual action evaluated by policy |
| `decision`, `policyVersion` | `PERMIT`, `ownership-transfer-v1` | Policy authorizing at decision time |
| `resourceVersionBefore/After` | `7 → 8` | Identifies the exact transition |
| `requestId`, `traceId` | System correlation IDs | Links API, PDP, DB, worker, support |
| `approvalId`, `transferRequestId` | Verified ref or `null` | Links workflow without exposing signed tokens |
| `reasonCode` | `OWNER_INITIATED` | Structured reason code; never trust free text |
| `outcome` | `COMMITTED` | Distinguishes from attempted/denied |

**Never log:** raw JWTs, passwords, session cookies, invitation tokens, MFA recovery codes, full bodies, document contents, bank details, or unnecessary PII. If `actorId` or `ownerId` constitutes PII under organizational rules, enforce access controls, retention limits, and privacy mechanisms.

### Example post-commit audit event

```json
{
  "eventId": "evt-0942",
  "eventType": "document.owner.changed",
  "occurredAt": "2026-11-28T10:15:00Z",
  "tenantId": "North",
  "resourceType": "document",
  "resourceId": "D42",
  "oldOwnerId": "user:lan",
  "newOwnerId": "user:minh",
  "actorId": "user:lan",
  "actorType": "user",
  "action": "document:owner:transfer",
  "decision": "PERMIT",
  "policyVersion": "document-ownership-transfer-v1",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "requestId": "req-7e",
  "reasonCode": "OWNER_INITIATED",
  "approvalId": null,
  "outcome": "COMMITTED"
}
```

These timestamps, IDs, and version numbers are **illustrative learning data**, not real people's records. When approval is required, `approvalId` must reference a server-verified record, never a client-typed string posing as approved.

## 7. Before/after owner evidence must come from trusted state

Anti-pattern:

```ts
// WRONG: client self-asserts oldOwnerId; audit can be forged.
audit.insert({
  oldOwnerId: request.body.oldOwnerId,
  newOwnerId: request.body.newOwnerId,
  actorId: request.body.actorId,
});
await db.documents.update({
  where: { id: request.params.documentId },
  data: { ownerId: request.body.newOwnerId },
});
```

With this code, logs might record "Lan → Minh" when the true previous owner was Hoa; an attacker can spoof `actorId`; D42 might belong to another tenant; and the audit record persists even if the update fails.

Instead:

1. Load **document by ID + tenant** under appropriate locking/versioning.
2. Capture `oldOwnerId` and `versionBefore` from the **current DB record**.
3. Verify target user/membership and policy for the exact resource.
4. `UPDATE` constraining `tenantId, id, oldOwnerId, version, status`; require exactly **one row** updated.
5. Write the **owner-change event** and **outbox** in the **same transaction** as the mutation; return success only post-commit.
6. Upon post-audit verification, `newOwnerId` must equal the committed owner; transaction/row version IDs must align.

When old owner and new owner **are identical**, never emit an `owner_changed` event claiming a transition occurred. Return an idempotent no-op and optionally log a distinct `owner.transfer.noop` event if business tracks intent, clearly separate from a `COMMITTED` change.

## 8. Ownership transfer workflow with approval and acceptance

Not every system allows immediate owner changes in one request. For critical objects:

```mermaid
flowchart TD
    A[Old owner proposes transfer] --> B[PEP verifies actor + tenant + object]
    B --> C[PDP checks document:owner:request]
    C --> D{PERMIT?}
    D -->|No| X[DENY + attempt audit]
    D -->|Yes| E[Create pending transfer + audit requested]
    E --> F[New owner authenticates and accepts]
    F --> G[Check acceptance + expiry + tenant]
    G --> H[Revalidate old owner / role / document]
    H --> I{Final policy PERMIT?}
    I -->|No| Y[Expired / revoked / denied, owner unchanged]
    I -->|Yes| J[Transaction: update owner + committed audit + outbox]
```

**Every state must be named accurately**:

```text
requested -> pending_acceptance -> accepted -> committed
                |                  |
                +-> rejected       +-> expired/conflicted
                +-> cancelled
```

An `owner_transfer_requested` or `owner_transfer_accepted` event **is not yet** `owner_changed`. A stale acceptance is not automatically valid if the document changed owner/tenant or the requester's role was revoked. Finalization must revalidate under the active contract.

**Tenant owner:** workflows may require dual approval, fresh MFA, and "last owner" safeguards. Never directly reuse `document:owner:transfer` to alter `tenant.ownerId`.

## 9. PEP, PDP, PIP, PAP, and source of truth

```mermaid
sequenceDiagram
    actor U as Lan / Client
    participant PEP as Ownership API / PEP
    participant PIP as Membership + Identity PIP
    participant DB as Document DB
    participant PDP as Policy / PDP
    participant OUT as Audit + Outbox
    U->>PEP: POST /North/D42/transfer-owner -> Minh
    PEP->>PIP: Verify actor, membership, and MFA
    PEP->>DB: Load D42 in North, lock/version
    PEP->>PIP: Load active Minh in North
    PEP->>PDP: actor, action, resource, target, context
    PDP-->>PEP: PERMIT / DENY + policyVersion
    alt PERMIT and guards still hold
        PEP->>DB: Update owner Lan -> Minh, version 7 -> 8
        PEP->>OUT: Insert owner_changed + outbox in SAME transaction
        DB-->>PEP: Commit succeeded
        PEP-->>U: 200 + safe result
    else DENY / conflict / dependency error
        PEP-->>U: 403/404/409/503, owner unchanged
        PEP->>OUT: Separate attempt audit, no owner_changed
    end
```

The **PEP** protects every owner-change execution path; the **PDP** decides on facts; the **PIP** supplies authoritative accounts, memberships, ownership, and permissions; the **PAP** manages policies, roles, and approval workflows.

On the same document, holding `document:update` does not grant `document:owner:transfer`. Audits help detect abuse **after the fact**, whereas the PEP must stop abuse **before writing**.

## 10. TypeScript: facts and PDP for owner transfer

The following TypeScript example illustrates a **direct transfer workflow**: the current owner holds the editor role in the tenant, fresh MFA, and transfers ownership to another active user in the same tenant. External helpers require real implementations, runtime validation, and database transactions.

### 10.1. Data contracts

```ts
type Effect = "PERMIT" | "DENY";
type MemberRole = "viewer" | "editor" | "tenant_admin";

type Subject = {
  id: string;                  // Verified by session/IdP.
  active: boolean;
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: MemberRole;
  active: boolean;
  expiresAtMs: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  legalHold: boolean;
  version: number;
};

type VerifiedContext = {
  verifiedSubjectId: string;
  requestedTenantId: string;
  action: string;
  nowMs: number;                // Server clock.
  verifiedMfaAtMs: number | null; // From IdP/session.
};

type OwnershipFacts = {
  subject: Subject | null;
  tenant: Tenant | null;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  document: Document | null;
  context: VerifiedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-ownership-transfer-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;

function decision(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function recentVerifiedMfa(
  timestamp: number | null, nowMs: number
): boolean {
  return typeof timestamp === "number" &&
    Number.isSafeInteger(timestamp) &&
    timestamp >= 0 &&
    timestamp <= nowMs &&
    nowMs - timestamp <= MFA_MAX_AGE_MS;
}
```

### 10.2. PDP computes decisions, never mutates DB

```ts
function authorizeOwnerTransfer(f: OwnershipFacts): Decision {
  const { subject, tenant, actorMembership: actor,
    targetMembership: target, document: doc, context: c } = f;

  if (!c || c.action !== "document:owner:transfer" ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decision("DENY", "INVALID_ACTION_OR_CONTEXT");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id ||
      subject.id !== c.verifiedSubjectId) {
    return decision("DENY", "UNVERIFIED_OR_INACTIVE_ACTOR");
  }
  if (!tenant || tenant.id !== c.requestedTenantId ||
      tenant.status !== "active") {
    return decision("DENY", "TENANT_NOT_ACTIVE_OR_MISMATCHED");
  }
  if (!doc || typeof doc.id !== "string" || !doc.id ||
      doc.tenantId !== tenant.id ||
      typeof doc.ownerId !== "string" || !doc.ownerId ||
      doc.status !== "active" ||
      doc.legalHold !== false ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    return decision("DENY", "INVALID_OR_RESTRICTED_DOCUMENT");
  }
  if (doc.ownerId !== subject.id) {
    return decision("DENY", "ACTOR_NOT_CURRENT_OWNER");
  }
  if (!actor || actor.active !== true ||
      actor.subjectId !== subject.id ||
      actor.tenantId !== tenant.id ||
      actor.role !== "editor" ||
      !Number.isSafeInteger(actor.expiresAtMs) ||
      actor.expiresAtMs <= c.nowMs) {
    return decision("DENY", "NO_TRANSFER_PERMISSION_AT_TENANT");
  }
  if (!target || target.active !== true ||
      typeof target.subjectId !== "string" ||
      !target.subjectId ||
      target.subjectId === subject.id ||
      target.tenantId !== tenant.id ||
      (target.role !== "viewer" &&
       target.role !== "editor" &&
       target.role !== "tenant_admin") ||
      !Number.isSafeInteger(target.expiresAtMs) ||
      target.expiresAtMs <= c.nowMs) {
    return decision("DENY", "INVALID_NEW_OWNER_OR_TENANT");
  }
  if (!recentVerifiedMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return decision("DENY", "RECENT_MFA_REQUIRED");
  }
  return decision("PERMIT", "OWNER_TRANSFER_ALLOWED");
}
```

**Explanation:** The policy verifies **the actor is the real owner**, holds an active `editor` role in the **exact tenant**, the recipient holds a valid membership in the **same tenant**, the document is active without legal hold, and MFA is fresh. It does not grant `PERMIT` to `tenant_admin` merely by title, nor accept recipients outside the tenant.

**Important limitations:** This is an **illustrative policy**, not a claim that all owners must always hold `editor` or always need 5-minute MFA. Real products add recipient acceptance/approval, sensitivity, data residency, legal-hold workflows, role activation, SoD, admin overrides, and resource semantics.

The PDP accepts facts only from **trusted PEP/PIP/DB sources**. Clients must never submit `Membership`, `Document`, `verifiedMfaAtMs`, or `subject.active` objects expecting trust. TypeScript types do not replace runtime schema validation.

## 11. TypeScript PEP: updating owner and writing audit in the same transaction

The next example implements a **direct transfer** endpoint. The goal is binding **exact document, tenant, old owner, new owner, and version**, and emitting zero owner-change events unless a change commits.

```ts
// PSEUDOCODE: helpers must be implemented on real infrastructure.
async function transferDocumentOwnerHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseDocumentTransferPathStrict(request.params);
  const body = parseOwnerTransferBodyStrict(request.body);
  // Body may contain only newOwnerId; reject actorId/oldOwnerId/tenantId.
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, documentId } = path.value;
  const requestedNewOwnerId = body.value.newOwnerId;
  const requestId = verifiedRequestCorrelationId(request);
  const action = "document:owner:transfer";

  let committed: {
    documentId: string;
    tenantId: string;
    ownerId: string;
    version: number;
  };
  try {
    // Business write + committed audit + outbox form one atomic unit.
    committed = await db.transaction(async tx => {
      const nowMs = tx.trustedNowMs();
      const tenant = await tx.lockTenant(tenantId);
      const doc = await tx.lockDocument({
        id: documentId, tenantId,
      });
      if (!doc) throw new NotFoundError();

      const actorMembership = await tx.loadMembership({
        subjectId: session.subjectId, tenantId,
      });
      const targetMembership = await tx.loadMembership({
        subjectId: requestedNewOwnerId, tenantId,
      });
      const actorActive = await tx.loadAccountActive(session.subjectId);

      // MFA source is verified session/IdP, never body.
      const mfaAtMs = await verifiedMfaTimestamp(session);
      const facts: OwnershipFacts = {
        subject: {
          id: session.subjectId,
          active: actorActive === true,
        },
        tenant,
        actorMembership,
        targetMembership,
        document: doc,
        context: {
          verifiedSubjectId: session.subjectId,
          requestedTenantId: tenantId,
          action, nowMs,
          verifiedMfaAtMs: mfaAtMs,
        },
      };

      const pdp = authorizeOwnerTransfer(facts);
      if (pdp.effect !== "PERMIT") {
        throw new AuthorizationDeniedError(pdp.reason);
      }

      // TypeScript does not automatically narrow nullable facts after PDP PERMIT.
      if (!targetMembership ||
          targetMembership.subjectId !== requestedNewOwnerId) {
        throw new AuthorizationDeniedError("TARGET_BINDING_MISMATCH");
      }

      // oldOwnerId always comes from locked DB record, never request body.
      const oldOwnerId = doc.ownerId;
      const newOwnerId = targetMembership.subjectId;
      const before = doc.version;
      const after = before + 1;

      // UPDATE succeeds only if the exact checked document and state
      // remain valid. Revoke/ACL paths must share the consistency protocol.
      const changed = await tx.updateDocumentOwnerScoped({
        documentId,
        tenantId,
        expectedOldOwnerId: oldOwnerId,
        expectedVersion: before,
        expectedStatus: "active",
        requireLegalHoldFalse: true,
        newOwnerId,
        nextVersion: after,
      });
      if (changed !== 1) throw new ConcurrentChangeError();

      const eventId = tx.newOwnerChangeEventId();
      const audit = {
        eventId,
        eventType: "document.owner.changed",
        occurredAt: tx.trustedTimestamp(),
        actorId: session.subjectId,
        tenantId,
        resourceType: "document",
        resourceId: documentId,
        action,
        oldOwnerId,
        newOwnerId,
        resourceVersionBefore: before,
        resourceVersionAfter: after,
        policyVersion: pdp.policyVersion,
        decision: "PERMIT",
        reasonCode: "OWNER_INITIATED",
        requestId,
        outcome: "COMMITTED",
      };

      // Audit failure -> roll back owner update as well.
      await tx.insertOwnerChangeAudit(audit);
      // Outbox in same commit; relay may redeliver, consumers must dedupe.
      await tx.insertOutbox({
        id: eventId,
        eventType: audit.eventType,
        eventPayload: safeOwnerChangeEventPayload(audit),
      });
      return { documentId, tenantId, ownerId: newOwnerId, version: after };
    });

  } catch (error) {
    try {
      await auditOwnerTransferAttemptSeparately({
        actorId: session.subjectId,
        tenantId, documentId, requestId, action,
        outcome: classifyOwnerTransferFailure(error),
      });
    } catch {
      // Never let secondary audit failure turn a rolled-back transaction
      // into a success response. Alert audit outage separately.
      reportSecurityAuditSinkFailureSafely({ requestId, action });
    }
    return safeTransferError(error); // Appropriate 403/404/409/503.
  }
  // Success response is constructed ONLY AFTER transaction commit.
  return http(200, committed);
}
```

**This is pseudocode, not a standalone runnable endpoint.** Depending on framework/DB, helpers differ. Mandatory implementation requirements:

- `verifyUserSession` must verify issuer/audience, expiry, and principal; `verifiedMfaTimestamp` returns facts only from the verified session/IdP.
- `parseOwnerTransferBodyStrict` rejects `actorId`, `oldOwnerId`, `tenantId`, `status`, `version`, and unknown fields; validates `newOwnerId` type/format.
- `tx.loadMembership` binds **`subjectId + tenantId`**, checking status and role via policy. Never accept client-submitted role objects.
- `tx.lockDocument` loads within the **exact tenant**, with no bypass by `documentId` alone; applies suitable versioning/locks.
- `tx.updateDocumentOwnerScoped` enforces predicates on the **updated row itself**; returns exact affected count and fails on `0`.
- `insertOwnerChangeAudit` and `insertOutbox` run **inside the same transaction** as the owner update, never via external calls prior to commit.
- `auditOwnerTransferAttemptSeparately` records failed attempts on an appropriate audit channel; never emits `owner.changed` on uncommitted writes and never logs sensitive data.

If the audit channel for **denied attempts** fails, raise alerts and track completeness loss. A failing secondary attempt-audit **must never** flip authorization to `PERMIT`; policy may mandate pausing sensitive operations whenever auditing is unavailable.

**An important caveat:** The sample checks target membership without verifying whether `newOwnerId`'s account is disabled if membership stays temporarily active across stores. When required by policy, PEP/PIP must load verified target account status into the PDP. Similarly, organizations may enforce target consent, approvals, and legal-hold exceptions via dedicated workflows.

### Issues when authorization data spans multiple services

Do not assume `db.transaction` locks everything across the system. If roles, accounts, approvals, or MFA reside in **other services**, the document DB transaction cannot freeze external changes. Define **revocation effective points**, authoritative reads, versions/epochs, and revalidation or synchronization protocols. Never claim "instant safe owner transfer" solely from a single PDP `PERMIT`.

## 12. SQL: update conditions, versioning, and audit events

A PostgreSQL-style skeleton (parameters already validated by schema/policy):

```sql
BEGIN;

-- Lock document inside the selected tenant.
SELECT id, tenant_id, owner_id, status, legal_hold, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- After PEP/PDP verifies actor, target membership, MFA, and action:
UPDATE documents
SET owner_id = :verified_new_owner_id,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :db_old_owner_id
  AND status = 'active'
  AND legal_hold = FALSE
  AND version = :expected_version
  AND owner_id <> :verified_new_owner_id
RETURNING id, owner_id, version;

-- Proceed ONLY if UPDATE returned EXACTLY ONE row.
-- old_owner_id must come from locked SELECT; new_owner_id from update.
INSERT INTO owner_change_audit (
  event_id, tenant_id, resource_type, resource_id,
  old_owner_id, new_owner_id,
  actor_id, action, policy_version, request_id,
  version_before, version_after, outcome
) VALUES (
  :event_id, :tenant_id, 'document', :document_id,
  :db_old_owner_id, :verified_new_owner_id,
  :verified_actor_id, 'document:owner:transfer',
  :policy_version, :request_id,
  :expected_version, :expected_version_plus_one, 'COMMITTED'
);

INSERT INTO outbox_events (event_id, event_type, safe_payload)
VALUES (:event_id, 'document.owner.changed', :safe_event_payload);

COMMIT;
```

**Note:** This SQL is a **transactional sequence skeleton**, not a standalone script checking `rowCount`. The application must check **exactly one updated row** and `ROLLBACK` if unsatisfied or if audit/outbox inserts fail; SQL transactions do not automatically treat a 0-row update as an error.

For stronger protection:

- Add a **unique constraint** on `(tenant_id, resource_id, version_after)` in committed audits when each ownership version represents at most one valid change. Account for non-ownership version bumps if `version` is shared.
- Use **foreign keys / composite tenant keys** so recipients belong to the valid tenant; still enforce role/MFA policies server-side.
- If using **row-level security (RLS)**, set DB session context from trusted server values inside the exact transaction, never leaking across connection pools.
- Enforce status/legal hold in both PDP and SQL to block changes arriving between check and write.
- Placing the audit schema in the same database enables atomic commits; restrict `UPDATE/DELETE` on audit logs via appropriate DB roles.

**Never** run `UPDATE documents SET owner_id=:new WHERE id=:id` and insert audits outside the transaction: that invites cross-tenant bugs, stale owners, and missing audits on crash.

## 13. Does auditing need immutability, append-only logs, and tamper resistance?

A record can exist yet be **untrustworthy** if an actor can edit or delete it. Audit design balances operational, legal, and risk requirements.

### 13.1. Logical append-only

Once an owner-change event has committed:

- Never update `oldOwnerId`, `newOwnerId`, `actorId`, or `occurredAt` on old events to "rewrite history".
- If a record contains an error, append a **correction event** referencing `originalEventId`, preserving original history and justification per governance policy.
- Separate permission to **write new events** from **reading audits** and **managing retention**. Tenant admins generally must not delete audits of their own actions.
- Use DB/storage grants, WORM/immutable retention where required, backups, and monitoring to curb unauthorized edits/deletions.

**Application-level append-only is not tamper-proof.** A privileged DBA or compromised service could still alter logs without independent protections.

### 13.2. Tamper-evidence when needed

Systems can build hash/signature chains over scoped events, e.g.:

```text
canonicalEvent = canonicalSerialize(
  eventId, tenantId, resourceId, oldOwnerId, newOwnerId,
  actorId, versionBefore, versionAfter, occurredAt
)

eventHash = SHA256(previousEventHash || canonicalEvent)
```

This helps **detect** modifications or chain breaks when hashes are verified against an **external trust anchor** (e.g., periodic signing/anchoring in separate storage). Storing hashes right next to events inside the same writable DB is **insufficient** against someone with full DB privileges. Concurrent writers also require ordering, chain scoping, gap detection, key rotation, and deterministic canonicalization.

Digital signatures, encryption, and immutable storage **never replace** authorization, tenant scoping, or recording true old/new owners inside the transaction.

### 13.3. Limiting personal data

Audits may require historical user IDs without needing emails, full names, detailed IP addresses, or bank info. Store **stable IDs** and enforce read policies; manage retention, archival, and erasure per law, contracts, and organizational policy. When a user is erased, a **tombstone/pseudonym** may preserve audit traceability without retaining unnecessary personal identifiers.

## 14. Atomic audit, transactional outbox, and eventual delivery

Distinguish three concerns:

1. **Atomic owner + audit:** Never commit an **owner change** without its corresponding committed audit.
2. **Atomic intent + outbox:** In the same transaction, persist the event for later relay; if DB commits, the event is in the outbox.
3. **Delivery to consumers/SIEM:** Relays may lag or redeliver messages; consumers must be **idempotent** by `eventId`.

```mermaid
flowchart LR
    PEP[PEP transaction] --> DOC[(Document owner version+1)]
    PEP --> AUD[(Committed audit)]
    PEP --> OUT[(Outbox event)]
    OUT --> RELAY[Outbox relay]
    RELAY --> BUS[Event bus]
    BUS --> IDX[History/Search index]
    BUS --> SIEM[Security monitoring]
    BUS --> NOTIFY[Owner notification]
```

**Outbox does not create exactly-once delivery**; it provides atomicity between DB state changes and the **intent to emit events**. Consumers must deduplicate, verify schemas/sources/tenants, and never trust unverified messages to re-trigger owner changes.

If the outbox relay temporarily fails post-commit, the DB audit record still exists for querying; monitor backlog and retry. If the DB audit insert fails under mandatory auditing, **roll back the owner change**. If an organization deliberately trades audit completeness for availability on low-risk actions, make that an **explicit** risk decision rather than a silent fallback.

## 15. Retries, idempotency, no-ops, and concurrent operations

Clients may retry after timeouts post-commit. Workers may receive duplicate queue deliveries. Distinguish:

| Scenario | Safe behavior |
| --- | --- |
| Same `requestId`/idempotency key resent with identical payload | Look up committed outcome scoped to actor/tenant/action/resource and return valid result; no second change |
| Same key with different payload / different new owner | Reject conflict; never reuse another request's result |
| Client requests `newOwner` equal to current owner | No-op/reject per contract; **never** emit fake `owner_changed` |
| Two actors concurrently transfer D42 from Lan to two targets | Lock/CAS commits **one** transition; other gets conflict/recheck |
| Request received PERMIT yet owner changed pre-commit | Conditional update fails; emit no committed audit |
| Worker crashes after DB commit before ack | Relay/worker deduplicates by `eventId`, no duplicate change |
| Transfer job cancelled/expired | Do not execute; audit attempt/state transition appropriately |
| Approval revoked | Reject stale approval as evidence; refuse finalization |

**An idempotency key is not a permission.** Lookup endpoints returning prior outcomes must verify the caller is currently authorized to view the result; never treat `idempotencyKey` as a bearer token to retrieve another user's transfer history.

A sound design enforces a unique constraint on `(actorId, tenantId, action, idempotencyKey)` plus a payload fingerprint, keeping keys across the retry window. Never let a retried request **skip fresh authorization** if policy demands live checks and the caller asks for a different mutation.

## 16. Auditing in workflow systems, migrations, and admin overrides

Not all owner changes come directly from the old owner:

| Change source | Actor/executor | Additional audit fields needed |
| --- | --- | --- |
| **Direct user transfer** | Current owner | MFA, tenant membership, old/new, action, decision |
| **Accepted transfer** | Current owner + recipient, optionally worker finalize | Transfer request ID, acceptance, expiry, final authorization |
| **Tenant admin override** | Admin with special permission | Approval ID, ticket, reason, temporary privilege, SoD |
| **Support break-glass** | Support principal under JIT | Ticket, approver, duration, tenant scope, reason, heightened monitoring |
| **Scheduled reallocation** | Service workload | Service identity, policy/action allowlist, job record, owner mapping |
| **Data migration** | Migration principal | Change ticket, source/target scope, batch ID, per-object/version, checkpoint |
| **Rollback/correction** | Principal authorized to roll back | **New owner transfer** with real old/new; never edit/delete past audits |

**Important:** Never use a generic `actorId=system` for all scripted changes. When a service executes on behalf of a user/admin, log **both `requesterId` and `executorId`**, plus source reason/ticket. For bulk migrations, never log merely "migrated 1000 rows": preserve per-object traceability recording at least ID/scope/old/new/version and batch reference.

If cross-tenant owner transfers are supported, they constitute **combined owner and data-tenancy migrations** requiring dedicated workflows for data residency, ACLs, billing, encryption keys, child resources, and dual-tenant authorization. The direct-transfer policy in this lesson **forbids** cross-tenant transfers to prevent accidentally turning it into a data-migration path.

## 17. Reading owner-change history is also a permission

An endpoint:

```http
GET /tenants/North/documents/D42/ownership-history
```

must not return history merely because the caller knows `D42` or `eventId`. Required:

1. Verify actor, tenant membership, and `audit:owner-change:read` or policy-defined history-read permission.
2. Fetch D42 in **North**; check object-level/tenant-level visibility.
3. Query `owner_change_audit` by **`tenantId + resourceType + resourceId`**, never globally by `eventId` alone.
4. Project fields by permission: regular users might see old/new owners, while IP/ticket/approval details belong to internal auditors.
5. Restrict audit search/filter/count/export so other tenants' data cannot be inferred.
6. Audit **reads or exports of sensitive history** if required by policy.

```sql
SELECT event_id, occurred_at, old_owner_id, new_owner_id,
       actor_id, resource_id, version_before, version_after
FROM owner_change_audit
WHERE tenant_id = :authorized_tenant_id
  AND resource_type = 'document'
  AND resource_id = :authorized_document_id
ORDER BY version_after ASC;
```

This sample query runs **after authorizing history reads**. Filtering by tenant alone does not authorize a user to read every audit record in that tenant. Pagination/cursors must stay bound to policy and tenant; history caches must prevent cross-tenant leakage.

If a former owner has left the tenant, policy may restrict viewing history based on current relationships; never assume "once an owner" grants perpetual read access.

## 18. Common audit pitfalls

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Recording `oldOwner` from client body | Forged history, broken traceability | Read from locked DB row |
| Logging only `PATCH D42 200` | Unknown who → whom or which policy | Dedicated owner-change audit event |
| Audit insert outside transaction | DB updates without audit, or audit claims change when DB rolled back | Atomic update + audit + outbox |
| Emitting `changed` event pre-commit | Consumers act on uncommitted state | Transactional outbox, publish post-commit |
| Logging `PERMIT` as `COMMITTED` | Confuses authorization with execution | Separate decision from committed outcome |
| Reading `actorId` from header/body | Impersonation of true actor | Verify session/IdP; workload identity |
| Updating solely by `documentId` | Cross-tenant/BOLA | Tenant + resource ID + old owner + version + ACL |
| Letting any editor/tenant admin swap any owner | Privilege escalation | Dedicated action, owner/approval, and scope |
| Accepting out-of-tenant `newOwnerId` | Unauthorized data/privilege transfer | Verify same-tenant target membership |
| Admin deletes own audit logs | Covers up abuse | Append-only, separated permissions, integrity monitoring |
| Audits contain raw JWTs, bank cards, notes | Data exposure via logs | Minimization, masking, access controls |
| Rolling back by editing old events | Destroys audit trail | New owner transfer + separate correction event |
| Every retry logs another `owner_changed` | Duplicate history, duplicate alerts | Idempotency + version + `eventId` |
| Unaudited cron/migration owner changes | Untraceable bypass | Shared PEP/DB event protocol |
| History API dumps whole tenant | Leaks actors/owners/tenancy | Authorize audit reads by tenant/object/field |
| Hash chain stored only inside same DB | Attacker edits events and hashes together | Trusted external anchor, monitoring, storage protections |

**Sanity check:** If someone swaps a URL from D42 to D43, or sets a header `actor=admin` or `tenant=South`, does ownership remain untouched with **zero fake `"changed"` events**? If an audit says `"changed"` when no row changed, the audit system fails accuracy.

## 19. Audit completeness and reconciliation

For critical ownership, periodically verify:

- Every **committed owner transition** has exactly one matching audit event for `(tenant, object, versionAfter)`.
- Every `owner.changed` event satisfies `oldOwnerId != newOwnerId` and `before + 1 = after` under the illustrative model.
- If object versions also increment on non-ownership edits, do not treat **every version gap** as an owner change; use a dedicated ownership sequence or linked events.
- Outbox events left unprocessed by consumers past threshold trigger alerts rather than silent drops.
- Audit events visible to tenant A contain zero objects actually belonging to tenant B.
- `actorId`, `policyVersion`, and `requestId`/approval references reconcile against records/retention within system capabilities.

**Reconciliation limits:** If ownership was altered directly bypassing PEP/auditing, inspecting current state alone cannot reconstruct lost history. Enforce DB permissions, triggers/CDC if appropriate, change-management on migrations, and write-path monitoring to close bypasses. Even CDC alone cannot prove the actor was authorized without trusted identity and correlation metadata.

## 20. Owner change audit test matrix

**Fixture:** Lan is an authenticated actor, active account, unexpired `editor@North`, and owns D42 in North. D42 is `active`, no legal hold, `version=7`. Minh is an active `viewer@North` eligible to own; Hoa owns D43 in North; Binh is `editor@South`. Lan's MFA was verified by IdP 2 minutes ago unless overridden by a test case. The demo policy lets the **current owner with `editor` role transfer D42 to another active member in the same tenant**, forbidding cross-tenant transfers or admin overrides on the standard endpoint.

| Case | Input or scenario | Mandatory expectation |
| --- | --- | --- |
| 1 | Lan transfers D42 to Minh with valid facts | `PERMIT`; D42 owner=Minh, version 7→8, audit `Lan→Minh` in same transaction |
| 2 | Audit has `eventId`, `requestId`, `policyVersion`, actor/action/tenant | Full provenance with server-sourced values |
| 3 | Lan transfers D42 to Lan (same owner) | Reject or no-op per contract; **no** fake `owner.changed` |
| 4 | Lan changes URL to Hoa's D43 | `DENY`/`404`, D43 unchanged; may log attempt audit |
| 5 | Lan requests D42 North with `tenantId=South` | `DENY`/`404`, never loads wrong object |
| 6 | Lan sends `newOwnerId=Binh` (member only in South) | `DENY`; no cross-tenant transfer |
| 7 | Target user Minh disabled or ineligible | No `PERMIT` when target account status is checked by policy |
| 8 | Target membership expired/removed | `DENY`, no update |
| 9 | Lan holds viewer in North instead of editor | `DENY` per demo policy |
| 10 | Lan holds editor in South, none in North | `DENY`, never borrow cross-tenant role |
| 11 | Lan's account locked pre-request | `DENY`, owner unchanged |
| 12 | D42 transitioned to `archived` | `DENY`, unchanged |
| 13 | D42 placed under legal hold | `DENY`, barring an allowed privileged workflow |
| 14 | Lan's MFA is 20 minutes old | `DENY` due to 5-minute MFA requirement |
| 15 | Client sends `mfaVerified=true` in body | Invalid MFA; verify session/IdP |
| 16 | Body adds fake `oldOwnerId=Hoa` | Reject schema; audit never uses client-asserted owner |
| 17 | Body adds `actorId=tenant_admin` | Reject; actor remains session Lan |
| 18 | Body adds `tenantId=South` | Reject extra/mismatched field; tenant unchanged |
| 19 | Body swaps `action=document:update` | Handler still enforces `document:owner:transfer` |
| 20 | Target ID malformed/nonexistent | Safe refusal, no committed audit |
| 21 | `documentId` is a syntactically valid ID from another tenant | Never touch out-of-scope object |
| 22 | PIP returns another user's membership | PDP `DENY` due to subject binding |
| 23 | PIP/PDP/DB timeout or exception | No valid `PERMIT`, transaction never commits |
| 24 | Transaction owner UPDATE affects 0 rows | Conflict/deny, **no** `owner.changed` inserted |
| 25 | D42 owner changed Lan→Hoa between PDP and UPDATE | CAS/lock blocks stale write and false audit |
| 26 | D42 version changed 7→8 between check and commit | Stale request fails, no lost update |
| 27 | Lan's membership/role revoked pre-commit | Refuse writes past revocation under consistency contract |
| 28 | Minh's target membership removed pre-commit | Refuse granting ownership once target invalidated |
| 29 | Concurrent requests transfer D42 to Minh and Hoa | One transition commits; event matches winner, loser conflicts |
| 30 | Audit insert fails after UPDATE in transaction | Rolls back owner update; no half-written event/outbox |
| 31 | Outbox insert fails | Rolls back entire transaction; owner unchanged |
| 32 | DB commits owner+audit, HTTP response lost | Idempotent retry emits no second owner-change event |
| 33 | Relay publishes event and crashes pre-ack | Consumer deduplicates by `eventId`; no duplicate notifications/effects |
| 34 | Client replays request with same key but different `newOwner` | Reject conflict; never reuse prior outcome |
| 35 | Audit logs `oldOwnerId` from body while DB owner differed | Failure; must read prior owner from DB |
| 36 | `owner.changed` event has `oldOwnerId=newOwnerId` | Failure; separate no-op events if needed |
| 37 | Actor holds `document:update` without transfer permission | `DENY`; separate actions require separate permissions |
| 38 | North tenant admin transfers Hoa's D43 without approval | `DENY` under direct transfer policy |
| 39 | Support operator holds expired ticket | Refuse override; `DENY` |
| 40 | Pending transfer accepted, D42 changed owner pre-finalization | Do not commit stale snapshot; revalidate |
| 41 | Transfer request cancelled/expired | Never finalize or emit committed audit |
| 42 | Worker receives self-asserted `actorId=system`, `tenantId=South` | Untrusted payload; load job record, verify workload/delegation |
| 43 | Data migration transfers 100 documents | Per-object/version audit or equivalent traceable record + batch ID |
| 44 | Low-privilege user calls `ownership-history` on D42 | Return only if granted history-read; tenant/object filtered |
| 45 | North user reads South `owner-change` via event ID | Return zero cross-tenant data, including counts/metadata |
| 46 | Tenant admin edits/deletes own audit | Blocked; log/audit integrity protected |
| 47 | Event payload contains access/invitation tokens | Failure; minimize sensitive data |
| 48 | Event emitted pre-DB-commit before transaction rolls back | Failure; require post-commit outbox |
| 49 | GraphQL/gRPC owner change bypasses REST authz | Failure; service-level PEP enforces equivalent checks |
| 50 | Backup restore leaves owner mismatched with history | Reconciliation detects drift, triggers investigation/recovery |

**Note on tests 7 and 27–28:** The demo code checks `targetMembership.active` and expiry, so catching **disabled target accounts** requires loading target account status when mandated by business rules. Catching **timely revocations** relies on the consistency protocol and effective boundary, which unit tests on a pure PDP alone cannot prove.

### Testing by layer

1. **PDP unit:** Test owner, role, target, tenant, MFA, status, legal hold, unknown actions, and empty/null/invalid facts; no `default allow`.
2. **PIP/IdP contract:** Principal mismatches, cross-tenant roles, valid token with stale grants, revoked target membership, future MFA timestamps.
3. **API/DB integration:** Swap `documentId`, `tenantId`, `oldOwnerId`, `actorId`, `newOwnerId`; assert **DB owner/version and audit/outbox**.
4. **Concurrency:** Two transfers on the same object, CAS conflicts, mid-flight revocations, owner locks, target disablement, deadlocks/retries, and idempotency.
5. **Failure injection:** Audit storage errors, outbox errors, transaction rollbacks, post-commit network timeouts, relay redelivery.
6. **Audit integrity/reads:** Events bound to exact tenant/object/version, immutable, authorized history reads, privacy/retention, reconciliation.
7. **Alternate paths:** REST, GraphQL, gRPC, workers, batch migrations, scheduled jobs, support overrides, and UI must never bypass shared policy.

**Never assert only status codes.** A `403` after owner already mutated is a severe bug; a `200` missing an audit entry fails requirements too. Assert **DB before/after, committed audits, outbox rows, event visibility, and side effects**.

## 21. Automated invariant-based testing

An oracle independent of the authorization code prevents writing tests that mirror buggy PDP logic:

```ts
// UNIT TEST PSEUDOCODE: fixtures/assert helpers come from test framework.
const cases = [
  { actor: "lan", target: "minh", tenant: "North",
    expected: "PERMIT" },
  { actor: "hoa", target: "minh", tenant: "North",
    expected: "DENY" },   // Hoa is not current owner of D42.
  { actor: "lan", target: "binh", tenant: "North",
    expected: "DENY" },   // Binh is only in South.
  { actor: "lan", target: "lan", tenant: "North",
    expected: "DENY" },   // Never emit owner_changed for no-op.
] as const;

for (const c of cases) {
  const facts = buildTrustedOwnershipFixture({
    documentId: "D42",
    actorId: c.actor,
    newOwnerId: c.target,
    tenantId: c.tenant,
  });
  const result = authorizeOwnerTransfer(facts);
  assertEqual(result.effect, c.expected);
}
```

This code is a **test illustration**, not runnable standalone without `buildTrustedOwnershipFixture` and `assertEqual`. Unit tests evaluating `PERMIT/DENY` do not prove transaction correctness; integration tests reading DB/audit state are mandatory.

### Property-based and metamorphic tests

- **Scope monotonicity:** Changing resource or target `tenantId` to a mismatch must turn any valid `PERMIT` into **non-PERMIT**.
- **Owner dependency:** When `doc.ownerId != subject.id` in direct transfer, never `PERMIT`, regardless of role or MFA.
- **No-op integrity:** When `oldOwnerId == newOwnerId`, zero committed `owner.changed` events occur.
- **Atomicity:** Whenever audit/outbox insertion fails, post-transaction `doc.ownerId` equals pre-transaction value.
- **Correct transition:** On successful commit, audit `oldOwnerId` matches prior owner, `newOwnerId` matches new owner, and version increments per policy.
- **Uniqueness:** For a given document/version transition, no two distinct valid committed owner-change audits exist.
- **Fail closed:** Unverified actor/membership/tenant/target/MFA facts or PIP failures produce zero owner changes.
- **Revocation:** Past the system's guaranteed revocation point, no new transfer commits on revoked grants.

Fuzz ID parsers, extra body fields, duplicate JSON keys, timestamps, role enums, replays, concurrent owners, transaction failures, and outbox redelivery. Never treat a client `requestId` as permission evidence, though it helps as a correlation ID once server-validated/normalized.

## 22. Applied exercise

A document platform manages tenants North and South. Document D42 belongs to North, owned by Lan, `active`, `version=7`. Lan holds `editor@North` with fresh MFA; Minh is an active North member. Hoa owns D43 in North; Binh belongs only to South. The system mandates auditing owner changes and forbids cross-tenant direct transfers.

Answer:

1. Lan calls `POST /tenants/North/documents/D42/transfer-owner` with `newOwnerId=Minh`. What minimum fields must the audit record capture? Where does old owner come from?
2. Lan calls similarly with `oldOwnerId=Hoa` in the body. Can the server use that field for auditing?
3. Lan swaps `documentId=D43` while keeping her North editor role and fresh MFA.
4. Lan transfers ownership to Binh, who belongs only to South.
5. DB update succeeds, then audit write fails. May the server return 200 and backfill the log "when convenient"?
6. PDP returns `PERMIT`, yet before commit D42 was transferred to Hoa at version 8.
7. Client retries after losing the response; the system sees D42 is already owned by Minh.
8. A tenant admin wants to edit past audit records to hide an accidental transfer.
9. A migration worker transfers 300 documents using a service account. Is logging `"300 rows updated"` sufficient?
10. A North user obtains a South audit event ID and calls the history endpoint; how must the server respond?

**Reference answers:**

| Q | Handling | Reason |
| --- | --- | --- |
| 1 | Check `PERMIT`; record actor Lan, D42/North, owner Lan→Minh, action, policy version, `requestId`, version 7→8, outcome committed | Read old owner from **locked DB**, never body |
| 2 | No; reject extra field or ignore per strict contract, never trust as evidence | Clients cannot write their own history |
| 3 | `DENY`, leave D43 untouched and emit no changed event | Editor role does not substitute for object ownership |
| 4 | `DENY` | Target membership must belong to exact tenant |
| 5 | **No**; roll back owner and audit/outbox in the same transaction | Prevent un-audited mandatory owner changes |
| 6 | Conflict/recheck; never log `Lan→Minh` for stale snapshot | Protects against TOCTOU and version skew |
| 7 | Use verified idempotency record/fingerprint; emit no duplicate `owner_changed` | Post-commit retry differs from a new transfer |
| 8 | Forbid editing/deleting events; if wrong, append authorized correction event | Preserves append-only/integrity |
| 9 | Insufficient; emit traceable audit per object/version/owner change linked to batch ID | "300 rows" obscures who→whom on each resource |
| 10 | Deny cross-tenant access; expose zero South actors/owners/metadata | Audit history also requires tenant/object-level authorization |

## 23. Design and delivery checklist

- [ ] Dedicated **action** for owner changes, never reusing `document:update` or generic admin roles.
- [ ] Actor and MFA **verified**; target and document loaded from authoritative sources.
- [ ] Queries and writes bind `tenantId + resourceId`, checking current owner.
- [ ] Recipient has eligible membership/account in exact tenant, distinct from old owner.
- [ ] Acceptance/approval workflows and overrides enforce rules, TTLs, and SoD where needed; reject self-asserted approval IDs.
- [ ] PDP evaluates roles/ACLs, tenant, status, legal hold, action, and context.
- [ ] Transactions use **row locks or conditional updates** matching expected old owner and version.
- [ ] `owner_changed` events record **DB-sourced old/new owner**, actor/action/policy, tenant, `requestId`, versions, and outcome.
- [ ] Committed audits and outbox write in the **same transaction**; roll back on insert failure.
- [ ] `DENY`/`FAILED` attempts are logged separately, never mixed with committed changes.
- [ ] Retries/idempotency and worker redelivery create no duplicate events or side effects.
- [ ] Owner history queries enforce dedicated permissions, tenant/object filters, and field projection.
- [ ] Audits are logically append-only per policy, edit/delete privileges separated, with integrity checks and retention.
- [ ] Never log raw tokens, secrets, document contents, or unnecessary PII.
- [ ] Tests cover cross-tenant, BOLA/IDOR, self-escalation, revocation, TOCTOU, conflicts, and DB/audit/outbox failures.
- [ ] Reconciliation monitors actual state changes, committed audits, and outbox backlog.
- [ ] All entry points (REST/GraphQL/gRPC/worker/migration) enforce equivalent invariants.

## 24. Key takeaways

**Owner change audits must reflect a genuinely committed ownership change, not client assertions or merely a `PERMIT` decision.** To protect authorization, the server must authenticate the **subject**, verify the specialized action, tenant, exact resource, **current old owner**, eligible new owner, and context. PEP/PDP apply RBAC, ABAC, and object/tenant permissions; write conditionally on owner/version and revalidate under the permission contract. **Old/new owners come from authoritative data**, committed events and outbox persist atomically with the owner update, and `DENY`/`FAILED` attempts remain distinct events. Records must stay traceable, policy-append-only, read-protected, and verified against a **matrix of BOLA, cross-tenant, revocation, retry, TOCTOU, transaction failure, and tamper-detection tests**.
