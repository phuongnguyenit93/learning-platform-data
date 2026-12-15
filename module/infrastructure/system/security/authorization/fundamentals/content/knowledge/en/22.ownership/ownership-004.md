# Ownership approval — Securely approving ownership changes

> **Chapter:** Ownership  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Designing a workflow to **request, approve, accept, and finalize ownership transfer** with controls over subject, action, resource, and context.

A document owner `u17` is leaving a project and wants to transfer `doc42` to `u18`. If the server lets any user with `document.update` send `{"ownerId":"u18"}`, renaming a document becomes a path to transfer governance authority—or even grant ownership to the caller. When an owner can manage shares or assign others, the impact far exceeds editing an ordinary attribute.

**Ownership approval** controls **who may propose, who may approve, who may accept, and when the owner relationship actually changes**. This workflow belongs to authorization, not merely checking whether the caller is logged in. In multi-tenant systems, it must pair with RBAC/ABAC, object-level authorization, ReBAC relation-change policies, auditing, and server-side enforcement.

This lesson uses an illustrative policy: **current owner initiates the request, an independent reviewer approves, the new owner accepts**, and the backend transfers ownership only while all conditions remain valid. Another product may use a two-step flow or multiple reviewers; differences must be **explicitly** defined in policy rather than emerging accidentally from code.

After this lesson, learners can:

- Distinguish owner, admin, reviewer, requester, recipient, and service executor.
- Distinguish an **approval decision** from a **committed ownership transfer**.
- Define per-action permissions and Separation of Duties controls.
- Design state machines, expiration, cancellation, acceptance, and ownership revisions.
- Enforce via PEP/PDP/PIP/PAP, TypeScript, and guarded SQL transactions.
- Handle consistency, caches, ReBAC relation stores, race conditions, and break-glass recovery.
- Test self-approval, forged approvals, cross-tenant bypass, wrong objects, and rollbacks.

## 1. Why is changing owner a sensitive operation?

Ownership may be an attribute like `document.ownerId` or a relation like `document:doc42#owner@user:u17`. Depending on policy, an owner may manage sharing, request transfers, edit drafts, or bear legal/business accountability.

**Never assume an owner holds all permissions.** An owner may be forbidden from approving their own document, exporting restricted data, deleting records under retention, or changing owner without an approval workflow.

| Impact of changing owner | Risk | Countermeasure |
|---|---|---|
| Changes owner-based access | Self-privilege escalation | Dedicated transfer permission and reviewer |
| Changes accountable person | Transferring to a non-consenting user | Target acceptance |
| Affects ACLs/ReBAC | Old/new owners hold different management rights | Revisions, consistency, invalidation |
| Overwrites another current owner | Lost update/race | Transactions and optimistic concurrency |
| Leaves resource without owner | Orphaned resource | Invariants and atomic replacement |
| Changes owner across tenants | Cross-tenant escalation | Validate resource and target scopes |
| Drops workflow trail | Unknown who approved | Audit provenance and outcome |

**Warning sign:** `ownerId` updated alongside `title`, `description`, or `timezone` via a generic PATCH.

## 2. Distinguishing owner, requester, reviewer, recipient, and executor

| Role | Responsibility | Must not assume |
|---|---|---|
| **Current owner** | Current owner of the resource | Cannot unilaterally approve every transfer |
| **Requester / maker** | Submits the transfer proposal | Does not automatically hold approve permission |
| **Ownership reviewer / checker** | Evaluates proposal against policy | Does not automatically read all resource contents |
| **Recipient / target** | Intended future owner | Not yet owner before commit |
| **Tenant admin** | Manages tenant members | Not implicitly an ownership reviewer |
| **Executor service** | Executes transfer once conditions are met | Cannot unilaterally create requests or alter policy |
| **Auditor** | Audits the approval chain | Cannot unilaterally change owner |

For example, a reviewer only needs metadata: tenant, resource type, old owner, new owner, classification, status, reason, and expiration. If reading document content is unnecessary, **do not grant content-read permission** merely to review a transfer.

## 3. Separate permissions for each action

An action registry might contain:

~~~text
document.ownership.requestTransfer
document.ownership.approveTransfer
document.ownership.rejectTransfer
document.ownership.acceptTransfer
document.ownership.cancelTransfer
document.ownership.executeTransfer
document.ownership.recover
document.ownership.viewAudit
~~~

Authorize by business action:

| Action | Eligible subjects | Mandatory checks |
|---|---|---|
| `requestTransfer` | Current owner | Exact object/tenant, eligible target |
| `approveTransfer` | Independent reviewer | Role, scope, SoD, MFA, request state |
| `rejectTransfer` | Authorized reviewer | Valid non-terminal request |
| `acceptTransfer` | Exact target | Identity matches target, request still valid |
| `cancelTransfer` | Requester/current owner or authorized admin | Not yet completed |
| `executeTransfer` | Backend/worker | Valid approval and acceptance, recheck state |
| `recover` | Dedicated break-glass actor | Exception evidence, independent controls |

**Holding `document.updateContent` does not imply `requestTransfer`.** Holding approve permission does not imply execute permission or changing requester/target.

New actions must **DENY by default**; avoid wildcards like `document.manage` silently granting high-risk ownership operations as software evolves.

## 4. Running scenario: two tenants

Hypothetical data:

~~~text
Tenant t1:
  u17: owner doc42, active
  u18: member proposed to receive doc42, active
  u19: ownership_reviewer, active
  u20: editor, active
  u21: tenant_admin, active

Tenant t2:
  u19: viewer
  u30: owner doc44

Documents:
  doc42: tenant=t1, owner=u17, active, unlocked,
         ownershipVersion=8
  doc43: tenant=t1, owner=u20, archived, locked,
         ownershipVersion=4
  doc44: tenant=t2, owner=u30, active, unlocked,
         ownershipVersion=2

Transfer tr42:
  documentId=doc42, tenantId=t1
  fromOwnerId=u17, toOwnerId=u18, requesterId=u17
  state=PENDING, targetAcceptedBy=null
  expectedOwnershipVersion=8
  expiresAt=2026-12-05T00:00:00Z
~~~

Learning policy:

1. Current owner may request transfer if the document is active and unlocked.
2. Target must hold active membership in the **same tenant**.
3. Reviewer must hold `ownership_reviewer` in that tenant, independent of requester, old owner, and target.
4. Reviewer must meet MFA freshness per policy; never use client timestamps.
5. Target self-accepts using an authenticated identity.
6. Finalize only while approval + acceptance remain valid and the resource is unchanged.
7. `tenant_admin` is not implicitly a reviewer; cross-tenant transfers use a separate action.
8. Pending requests grant no new owner status or permissions.

### Decision matrix

| Request | Outcome | Reason |
|---|---|---|
| u17 creates tr42 transferring doc42 to u18 | Valid PENDING | Current owner, target in t1 |
| u18 creates transfer for doc42 on behalf of u17 | DENY | Not yet owner |
| u17 approves tr42 themselves | DENY | Not independent |
| u19 in t1 approves tr42 with recent MFA | May PERMIT | Scoped reviewer |
| u20 approves tr42 | DENY | Editor is not reviewer |
| u21 tenant admin approves tr42 | DENY | Lacks reviewer permission |
| u19 reviewer in t1 approves transfer for doc44 in t2 | DENY | Only viewer in t2 |
| u18 accepts tr42 | May PERMIT | Exact recipient |
| u20 accepts on behalf of u18 | DENY | Not the target |
| Reviewer approves, recipient has not accepted | Owner unchanged | Missing acceptance |
| Recipient accepts, reviewer has not approved | Owner unchanged | Missing approval |
| tr42 approved, then doc42 changes owner/version | Cannot finalize | Stale facts |
| tr42 expired | Cannot finalize | Past expiration |
| u17 transfers doc42 to u30 in t2 | DENY | Target not in tenant t1 |
| Create transfer on archived/locked doc43 | DENY under standard policy | Ineligible resource |

## 5. Ownership state differs from approval state

Never treat `state=APPROVED` as proof the owner has already changed.

~~~mermaid
flowchart TD
    A[Request PENDING] --> B[Reviewer approval]
    A --> C[Target acceptance]
    B --> D[APPROVED]
    C --> E[Acceptance recorded]
    D --> F{Accepted and current state still valid?}
    E --> F
    F -- Not yet --> G[Keep old owner]
    F -- Yes --> H[Transaction changes owner]
    H --> I[COMPLETED]
    A --> J[REJECTED CANCELLED EXPIRED]
    D --> J
~~~

Target can accept before or after approval; acceptance is **separate metadata**, not owner state. Transitions must honor contracts:

| Transfer state | Real owner | Allowed actions |
|---|---|---|
| `PENDING` | Old owner | Review, accept, cancel per permissions |
| `APPROVED` | Old owner | Awaiting finalization conditions |
| `REJECTED` | Old owner | Cannot execute |
| `CANCELLED` | Old owner | Cannot execute |
| `EXPIRED` | Old owner | Cannot execute |
| `COMPLETED` | New owner | Owner relation changed |

**Invariant:** Only `COMPLETED` after commit represents an ownership change. Never write logic like "if a pending transfer exists, treat `toOwner` as owner".

## 6. Approvals must bind to a specific proposal

A valid approval must bind to a **specific request**, not a blanket "allowed to transfer owner" flag.

~~~text
transferRequestId
resourceType, resourceId, tenantId
fromOwnerId, toOwnerId
requesterId
reviewerId
policyVersion
ownershipVersionAtRequest
approvalTimestamp
approvalExpiry
reason or evidence
~~~

If after reviewer approval the target changes from `u18` to `u20`, the prior approval **must not be reused**. For material field changes, usually cancel the old request and require a new one rather than letting PATCH swap targets on an approved request.

**Transfer ID is also an object requiring authorization.** A reviewer holding a tenant-level role may still receive DENY for a request in another project if policy scopes reviewers by project or classification.

## 7. Separation of Duties: maker–checker

In the illustrative three-party policy:

~~~text
reviewerId != requesterId
reviewerId != fromOwnerId
reviewerId != toOwnerId
~~~

Policies can enforce:

- Reviewer must not be the requester.
- Reviewer must not be the current owner or proposed owner.
- Reviewer holds approval permission in the exact tenant/project.
- If two reviewers are required, approvals must come from **two independent identities**.
- Reviewer role must remain active when policy enforces it.
- Users cannot self-assign the reviewer role via an unprotected `changeRole` API to self-approve.

**Static SoD** forbids conflicting roles at assignment time. **Dynamic SoD** lets a user hold multiple roles while forbidding self-approval on a **specific request** involving them. Comparing user IDs alone does not guarantee two accounts belong to two distinct human beings; that requires additional identity governance if needed.

## 8. Target acceptance is evidence from the new owner

A transfer request must never record:

~~~json
{
  "targetAcceptedBy": "u18",
  "targetAccepted": true,
  "approvedBy": "u19"
}
~~~

merely because the client sent it. The backend must verify the target itself:

~~~text
actor.id from authentication == transfer.toOwnerId
AND target has active membership in transfer.tenantId
AND transfer is not cancelled/rejected/expired/completed
AND resource and target have not changed
=> record targetAcceptedBy = actor.id
~~~

If email invitations are used, acceptance links must bind identity/resource/expiry; a forwarded link **does not prove** the clicker is the designated recipient.

Acceptance prevents dumping accountability onto an unaware or ineligible account. Yet **target acceptance is neither reviewer approval nor an immediate owner change**.

## 9. Tenant isolation and target eligibility

A document in `t1` can only be transferred to someone in `t1` under the sample policy. The server must check:

- Actual tenant of the document, never trusting a tenant string in the URL.
- Memberships of old owner, requester, reviewer, and target per policy.
- Target is active/unsuspended and eligible for ownership.
- Project/classification/SoD/quota constraints if any.
- Reviewer permission matches scope.
- Never use `reviewer@t1` permission to approve a `t2` object.

**Do not solve cross-tenant transfers by editing `document.tenantId` to match the target.** Moving data across tenants is a distinct migration operation requiring governance/approval and protection of ACLs, data, and audits.

If a target still has a `pending` invitation, policy must explicitly define when they become eligible to own; never treat an unverified email address as active membership.

## 10. RBAC, ABAC, ReBAC, and object-level controls working together

| Mechanism | Example |
|---|---|
| RBAC | `ownership_reviewer@t1` is permitted to approve |
| ABAC | Document active/unlocked, request unexpired |
| ReBAC | `document:doc42#owner@user:u17` |
| Object-level | Transfer `tr42` matches doc42 and reviewer scope |
| Tenant | Reviewer/target belong to the document's tenant |
| Context | Fresh MFA, policy version, ownership revision |
| SoD | Reviewer differs from maker/oldOwner/target |
| Deny by default | Insufficient evidence -> refuse execution |

Owner may be resolved from a graph, yet **permission to mutate the owner relation** remains a separate permission. Never allow injecting `document#owner@user:u18` through a generic viewer-sharing endpoint.

## 11. PEP – PDP – PIP – PAP architecture

~~~mermaid
flowchart TD
    A[Requester submits proposal] --> B[PEP authenticates actor and action]
    B --> C[PIP loads current owner, tenant, target]
    D[PAP supplies policy/version] --> E[PDP checks requestTransfer]
    C --> E
    E --> F{PERMIT?}
    F -- No --> G[Block]
    F -- Yes --> H[Create PENDING transfer]
    H --> I[Reviewer and target use separate APIs]
    I --> J[PDP checks approve/accept]
    J --> K{Conditions met to finalize?}
    K -- No --> L[Wait or deny]
    K -- Yes --> M[Transaction changes owner]
    M --> N[Audit, revision, cache/outbox]
    G --> N
    L --> N
~~~

- **PEP:** Blocks before side effects across APIs/services/workers.
- **PDP:** Decides authorization per distinct action.
- **PIP:** Fetches owner, membership, resource state, transfer, MFA, and approvals.
- **PAP:** Manages policies, MFA freshness, reviewer scopes, expirations, and versions.
- **Data layer:** Re-checks conditions at commit time with transactions and constraints.
- **Audit/consistency:** Tracks decisions and propagates updated permissions.

Separating these responsibilities does not mandate microservices, but there must be no backdoor endpoint able to alter ownership while bypassing policy.

## 12. TypeScript: trusted evidence model

~~~ts
type TenantRole =
  | "member" | "editor" | "ownership_reviewer" | "tenant_admin";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  locked: boolean;
  ownershipVersion: number;
};

type TransferState =
  | "PENDING" | "APPROVED" | "REJECTED"
  | "CANCELLED" | "EXPIRED" | "COMPLETED";

type Transfer = {
  id: string;
  documentId: string;
  tenantId: string;
  fromOwnerId: string;
  toOwnerId: string;
  requesterId: string;
  state: TransferState;
  targetAcceptedBy: string | null;
  reviewerId: string | null;
  expiresAtMs: number;
  expectedOwnershipVersion: number;
  policyVersion: string;
};

type ReviewContext = {
  requestedTenantId: string;
  reviewerMembership: Membership | null;
  targetMembership: Membership | null;
  nowMs: number;
  mfaVerifiedAtMs: number | null;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
};

const permit = (code: string): Decision =>
  ({ effect: "PERMIT", reasonCode: code });
const deny = (code: string): Decision =>
  ({ effect: "DENY", reasonCode: code });
const stepUp = (code: string): Decision =>
  ({ effect: "STEP_UP_REQUIRED", reasonCode: code });
~~~

**Authoritative sources:** Subject from authentication; roles, documents, and transfers from DB/PIP; MFA timestamp from authentication service; `now` from server clock; `policyVersion` from PAP. Never accept these fields as evidence from the request body.

## 13. TypeScript: transfer approval policy

~~~ts
const MFA_MAX_AGE_MS = 5 * 60_000;

function recentMfa(
  verifiedAt: number | null,
  nowMs: number
): boolean {
  return verifiedAt !== null &&
    Number.isFinite(verifiedAt) &&
    Number.isFinite(nowMs) &&
    verifiedAt <= nowMs &&
    nowMs - verifiedAt <= MFA_MAX_AGE_MS;
}

function decideApproveTransfer(
  reviewer: Subject,
  document: Document,
  transfer: Transfer,
  context: ReviewContext
): Decision {
  if (reviewer.suspended) return deny("ACCOUNT_SUSPENDED");

  const reviewerRole = context.reviewerMembership;
  if (!reviewerRole?.active ||
      reviewerRole.userId !== reviewer.id ||
      reviewerRole.role !== "ownership_reviewer") {
    return deny("REVIEWER_PERMISSION_REQUIRED");
  }
  if (
    reviewerRole.tenantId !== context.requestedTenantId ||
    document.tenantId !== context.requestedTenantId ||
    transfer.tenantId !== context.requestedTenantId ||
    transfer.documentId !== document.id
  ) return deny("TENANT_OR_RESOURCE_MISMATCH");

  if (transfer.state !== "PENDING") {
    return deny("NOT_PENDING");
  }
  if (!Number.isFinite(context.nowMs) ||
      !Number.isFinite(transfer.expiresAtMs) ||
      context.nowMs >= transfer.expiresAtMs) {
    return deny("TRANSFER_EXPIRED");
  }
  if (
    document.status !== "active" || document.locked ||
    document.ownerId !== transfer.fromOwnerId ||
    document.ownershipVersion !==
      transfer.expectedOwnershipVersion
  ) return deny("OWNER_OR_STATE_CHANGED");

  if (transfer.fromOwnerId === transfer.toOwnerId) {
    return deny("NO_OP_TRANSFER");
  }
  if (
    reviewer.id === transfer.requesterId ||
    reviewer.id === transfer.fromOwnerId ||
    reviewer.id === transfer.toOwnerId
  ) return deny("REVIEWER_NOT_INDEPENDENT");

  const target = context.targetMembership;
  if (!target?.active ||
      target.userId !== transfer.toOwnerId ||
      target.tenantId !== document.tenantId) {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (!recentMfa(
    context.mfaVerifiedAtMs, context.nowMs
  )) return stepUp("RECENT_MFA_REQUIRED");

  return permit("INDEPENDENT_APPROVAL_ALLOWED");
}
~~~

Layers of defense:

1. Reviewer holds role in the exact tenant, not borrowed from another tenant.
2. Transfer binds to the **actual document**.
3. Cannot approve cancelled, rejected, completed, or expired requests.
4. Owner/status/ownershipVersion unchanged since request creation.
5. Reviewer differs from requester, `fromOwner`, and target.
6. Target remains eligible to receive ownership.
7. MFA must be sufficiently fresh; `STEP_UP_REQUIRED` performs no state mutation.
8. No default allow branch.

**Example limitations:** Does not model project-scoped reviewer assignment or multi-tier approvals; add them to policy if required. This function only evaluates; the DB needs write-time guards.

## 14. Unit tests for reviewer policy

~~~ts
const now = 1_800_000_000_000;
const reviewer: Subject = {
  id: "u19", suspended: false
};
const doc: Document = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  status: "active", locked: false, ownershipVersion: 8
};
const transfer: Transfer = {
  id: "tr42", documentId: "doc42", tenantId: "t1",
  fromOwnerId: "u17", toOwnerId: "u18",
  requesterId: "u17", state: "PENDING",
  targetAcceptedBy: null, reviewerId: null,
  expectedOwnershipVersion: 8,
  expiresAtMs: now + 3_600_000,
  policyVersion: "ownership-v3"
};
const ctx: ReviewContext = {
  requestedTenantId: "t1",
  reviewerMembership: {
    userId: "u19", tenantId: "t1",
    role: "ownership_reviewer", active: true
  },
  targetMembership: {
    userId: "u18", tenantId: "t1",
    role: "member", active: true
  },
  nowMs: now,
  mfaVerifiedAtMs: now - 60_000
};

expect(decideApproveTransfer(
  reviewer, doc, transfer, ctx
).effect).toBe("PERMIT");

expect(decideApproveTransfer(
  reviewer, { ...doc, ownershipVersion: 9 },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc,
  { ...transfer, requesterId: "u19" }, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, mfaVerifiedAtMs: now - 10 * 60_000 }
).effect).toBe("STEP_UP_REQUIRED");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, requestedTenantId: "t2" }
).effect).toBe("DENY");
~~~

Unit tests **do not prove the real API calls the PDP**, nor that the DB refuses writes before checks. Integration tests and concurrency tests are mandatory.

## 15. Policy for finalizing transfer after approval

Owner may only be updated when **approval, acceptance, and current facts are all satisfied**.

~~~ts
function decideFinalizeTransfer(
  document: Document,
  transfer: Transfer,
  targetMembership: Membership | null,
  nowMs: number
): Decision {
  if (transfer.state !== "APPROVED") {
    return deny("NOT_APPROVED");
  }
  if (transfer.targetAcceptedBy !== transfer.toOwnerId) {
    return deny("TARGET_ACCEPTANCE_REQUIRED");
  }
  if (!Number.isFinite(nowMs) ||
      nowMs >= transfer.expiresAtMs) {
    return deny("TRANSFER_EXPIRED");
  }
  if (
    document.id !== transfer.documentId ||
    document.tenantId !== transfer.tenantId ||
    document.ownerId !== transfer.fromOwnerId ||
    document.ownershipVersion !==
      transfer.expectedOwnershipVersion ||
    document.status !== "active" ||
    document.locked
  ) return deny("DOCUMENT_CHANGED");
  if (!targetMembership?.active ||
      targetMembership.userId !== transfer.toOwnerId ||
      targetMembership.tenantId !== document.tenantId) {
    return deny("TARGET_NOT_ELIGIBLE");
  }

  return permit("READY_TO_COMMIT");
}
~~~

**Limitation:** This only checks business preconditions. The backend must verify **approval provenance** (which reviewer, valid authority, policy version, whether approval was revoked), acceptance source, executor service identity, and all other conditions right at execution time.

A JSON object with `state="APPROVED"` crafted by a client **is not a valid approval**.

## 16. Workflow APIs must separate actions

| Illustrative endpoint | Action | Acceptable body fields |
|---|---|---|
| `POST /documents/:id/ownership-transfers` | requestTransfer | targetUserId, reason |
| `POST /ownership-transfers/:id/approve` | approveTransfer | reviewNote |
| `POST /ownership-transfers/:id/reject` | rejectTransfer | reason |
| `POST /ownership-transfers/:id/accept` | acceptTransfer | confirmation |
| `POST /ownership-transfers/:id/cancel` | cancelTransfer | reason |
| Internal finalize service | executeTransfer | Transfer ID with provenance |

PEP example:

~~~ts
async function approveTransferEndpoint(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const transferId = parseTransferId(request.params.transferId);
  if (!transferId) return http(400);

  const { transfer, document, reviewerMembership,
    targetMembership } = await loadTrustedTransferContext({
    transferId, actorId: actor.id
  });
  if (!transfer || !document) return http(404);

  const context = await trustedReviewContext(
    request, transfer.tenantId,
    reviewerMembership, targetMembership
  );
  const result = decideApproveTransfer(
    actor, document, transfer, context
  );
  await auditDecision(actor, transfer, result);

  if (result.effect === "STEP_UP_REQUIRED") {
    return startMfaChallenge(actor, transferId);
  }
  if (result.effect !== "PERMIT") return http(403);

  const outcome = await ownershipTransfers.approveWithGuard({
    reviewerId: actor.id,
    transferId,
    expectedOwnershipVersion:
      transfer.expectedOwnershipVersion
  });

  return outcome.applied ? http(204) : http(409);
}
~~~

This is **pseudocode**, not a prebuilt library API. `approveWithGuard` must re-verify relevant conditions in the database/transaction. Never treat a precomputed PERMIT decision as a permanent pass.

For `acceptTransfer`, the authenticated actor **must equal `toOwnerId`**. For finalize, the service identity must be authorized for that action and scope, never treating a client-supplied queue message as proof.

## 17. Field-level authorization: never let the body set state

An unsafe endpoint:

~~~ts
// WRONG: client arbitrarily chooses state, reviewer, owner.
await transferRepository.update(transferId, request.body);
~~~

An attack payload:

~~~json
{
  "state": "COMPLETED",
  "reviewerId": "u19",
  "targetAcceptedBy": "u18",
  "toOwnerId": "attacker",
  "expectedOwnershipVersion": 99
}
~~~

The server must manage:

- `requesterId` from the authenticated subject creating the request.
- `fromOwnerId` from the actual document.
- `reviewerId` from the authenticated, authorized reviewer.
- `targetAcceptedBy` from the authenticated recipient.
- `approvedAt` and `completedAt` from the server clock.
- `state` from the state machine.
- `expectedOwnershipVersion` from the resource.
- `policyVersion` from the PAP/registry.

The transfer-request action may accept only `targetUserId` and `reason`. Never permit document PATCH or JSON Patch to `/ownership/ownerId` to alter `ownerId`, even if the actor has permission to update titles.

## 18. SQL: transfer table and foundational constraints

PostgreSQL example:

~~~sql
CREATE TABLE ownership_transfer_requests (
  id                         text PRIMARY KEY,
  tenant_id                  text NOT NULL,
  document_id                text NOT NULL,
  from_owner_id              text NOT NULL,
  to_owner_id                text NOT NULL,
  requester_id               text NOT NULL,
  state                      text NOT NULL
    CHECK (state IN (
      'PENDING', 'APPROVED', 'REJECTED',
      'CANCELLED', 'EXPIRED', 'COMPLETED'
    )),
  reviewer_id                text NULL,
  target_accepted_by         text NULL,
  expected_ownership_version bigint NOT NULL,
  policy_version             text NOT NULL,
  expires_at                 timestamptz NOT NULL,
  approved_at                timestamptz NULL,
  completed_at               timestamptz NULL,
  created_at                 timestamptz NOT NULL DEFAULT now(),
  CHECK (from_owner_id <> to_owner_id),
  CHECK (
    target_accepted_by IS NULL OR
    target_accepted_by = to_owner_id
  ),
  CHECK (
    reviewer_id IS NULL OR (
      reviewer_id <> requester_id AND
      reviewer_id <> from_owner_id AND
      reviewer_id <> to_owner_id
    )
  )
);

-- Example policy: one open transfer per document.
CREATE UNIQUE INDEX ux_active_ownership_transfer
ON ownership_transfer_requests(tenant_id, document_id)
WHERE state IN ('PENDING', 'APPROVED');
~~~

**Illustrative schema**, lacking full FKs/composite keys, resource-tenant constraints, indexes, append-only audits, and multi-approval policies. Checking `reviewer_id <> requester_id` in the DB is useful, yet **does not replace** reviewer authentication and MFA.

Note: expired requests still in `state=PENDING` remain inside the unique index. The workflow must authoritatively mark them `EXPIRED` before allowing a new request; never rely on non-immutable time predicates in a partial index.

## 19. SQL: guarded approval

An illustrative statement verifying state, old owner, reviewer, and target at write time:

~~~sql
-- $1 = transferId
-- $2 = reviewerId from authentication
-- $3 = tenantId from trusted context
UPDATE ownership_transfer_requests AS tr
SET state = 'APPROVED',
    reviewer_id = $2,
    approved_at = CURRENT_TIMESTAMP
FROM documents AS d
WHERE tr.id = $1
  AND tr.tenant_id = $3
  AND tr.state = 'PENDING'
  AND tr.expires_at > CURRENT_TIMESTAMP
  AND tr.requester_id <> $2
  AND tr.from_owner_id <> $2
  AND tr.to_owner_id <> $2
  AND d.id = tr.document_id
  AND d.tenant_id = tr.tenant_id
  AND d.owner_id = tr.from_owner_id
  AND d.ownership_version =
    tr.expected_ownership_version
  AND d.status = 'active'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $2
      AND m.tenant_id = tr.tenant_id
      AND m.role = 'ownership_reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS target
    WHERE target.user_id = tr.to_owner_id
      AND target.tenant_id = tr.tenant_id
      AND target.active = TRUE
  )
RETURNING tr.id, tr.state;
~~~

If `RETURNING` yields no rows, **never report that approval succeeded**.

This query does not check MFA or project-scoped reviewer policies by itself, and an `EXISTS` under weak isolation does not protect against all concurrent membership changes. Use **transactions/locking and policy checks** matching the product's assurance requirements.

## 20. SQL: atomic owner switch upon finalization

Finalization must update the owner **in the same transaction** as marking the transfer completed:

~~~sql
BEGIN;

-- 1. Lock request and document.
SELECT tr.id, tr.state, tr.from_owner_id,
       tr.to_owner_id, tr.target_accepted_by,
       tr.reviewer_id, tr.expires_at,
       tr.expected_ownership_version,
       d.owner_id, d.ownership_version
FROM ownership_transfer_requests AS tr
JOIN documents AS d
  ON d.id = tr.document_id
 AND d.tenant_id = tr.tenant_id
WHERE tr.id = $1
FOR UPDATE OF tr, d;

-- 2. Service verifies full approval provenance, policy,
--    target eligibility, and session/context; if invalid, ROLLBACK.

-- 3. Guard on state/acceptance/old owner/version.
UPDATE documents AS d
SET owner_id = tr.to_owner_id,
    ownership_version = d.ownership_version + 1
FROM ownership_transfer_requests AS tr
WHERE tr.id = $1
  AND tr.document_id = d.id
  AND tr.tenant_id = d.tenant_id
  AND tr.state = 'APPROVED'
  AND tr.target_accepted_by = tr.to_owner_id
  AND tr.reviewer_id IS NOT NULL
  AND tr.expires_at > CURRENT_TIMESTAMP
  AND d.owner_id = tr.from_owner_id
  AND d.ownership_version =
    tr.expected_ownership_version
  AND d.status = 'active'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS target
    WHERE target.user_id = tr.to_owner_id
      AND target.tenant_id = tr.tenant_id
      AND target.active = TRUE
  )
RETURNING d.id, d.owner_id, d.ownership_version;

-- If the previous statement did not return exactly 1 row -> ROLLBACK.

UPDATE ownership_transfer_requests
SET state = 'COMPLETED',
    completed_at = CURRENT_TIMESTAMP
WHERE id = $1 AND state = 'APPROVED'
RETURNING id;

-- If the second statement did not return exactly 1 row -> ROLLBACK.
-- Write audit/outbox in the same transaction, then COMMIT.

COMMIT;
~~~

**This is an illustrative workflow**, not a verbatim script that runs without service-layer transaction control between statements. `reviewer_id IS NOT NULL` does not prove the reviewer was validly authorized; verify provenance and policy in step 2.

Invariants:

- Never leave the document owner changed while the transfer stays `APPROVED` after a failed commit.
- Never reach `COMPLETED` if the document owner did not change.
- Never drop the old owner before establishing the new owner.
- Enforce old owner and version to prevent overwriting newer transfers.
- Increment revision exactly once on successful change.
- Retrying the same transfer must not update a second time.

If the product supports **multiple owners**, adapt the invariant accordingly rather than rigidly enforcing "exactly one owner".

## 21. TOCTOU and transfers becoming stale

A race condition:

~~~text
09:00 tr42 created when owner=u17, ownershipVersion=8
09:05 reviewer approves
09:06 another flow transfers doc42 to u20, version=9
09:07 tr42 worker runs, attempts to set owner=u18
~~~

Without checking version and `fromOwnerId`, the worker **overwrites the current owner** using an approval tied to an obsolete state. Required safeguards:

- Bind transfers to `oldOwner` and `ownershipVersion`.
- Recheck resource/tenant/membership at approve and finalize.
- Use DB locks or optimistic concurrency.
- Invalid/stale requests must not auto-mutate `fromOwner`/target.
- Define conflict outcomes and request recreation flows.
- Do not cache transfer Permit decisions for long durations.

### Reviewer loses permissions after approval

Two policies can be valid depending on business rules:

1. **Approval valid at commit time:** A signed/recorded approval stays valid if unrevoked within its scope, version, and expiry.
2. **Approval must remain valid at finalization:** Backend rechecks reviewer membership/role before commit.

**Explicitly choose one of the two**, with auditing and tests. Never let behavior depend accidentally on cache TTLs.

## 22. ReBAC relation stores and dual-writes

Some systems store ownership as a tuple:

~~~text
document:doc42#owner@user:u17
~~~

in a graph service while transfer workflows live in PostgreSQL. Updating DB state and then calling the graph API can cause **divergence**:

~~~text
1. PostgreSQL: transfer.state=COMPLETED
2. Graph: old owner u17 still exists
3. Graph: new owner u18 not yet created
~~~

A PostgreSQL transaction **does not cover an external graph service**.

Solutions include:

- A single **authoritative owner store**; graph acts as derived data.
- Relation service acts as owner source with atomic batch/conditional mutations/revisions per engine capabilities.
- Saga with `FINALIZING` state, retries/idempotency, and a reconciler.
- Transactional outbox to sync the graph while PEPs verify consistency before sensitive actions.
- Temporarily blocking mutations during ownership inconsistency rather than failing open.

With tuple-based ReBAC, `remove(oldOwner)` and `add(newOwner)` must use an atomic mechanism or equivalent safeguard; never assume two sequential API calls form a transaction.

## 23. Caches, consistency, and revoking the old owner's permissions

After transfer, the old owner may still retain a cached `ALLOW`:

~~~text
cache(u17, document.share, doc42) = PERMIT
doc42.ownerId changes to u18
u17 calls share via stale cache decision
~~~

Countermeasures:

- Invalidate cached authorization decisions tied to owner/resource.
- Include ownership revision and `policyVersion` in consistency context.
- For permission-management actions, recheck owner in the backend right before writing.
- Never trust `isOwner=true` claims embedded in long-lived tokens.
- If graph/replica lag occurs, force reads from snapshots meeting security requirements.
- Handle granted ACLs, signed URLs, and prior jobs separately; do not assume transfer revokes everything automatically.

**Losing ownership does not mean losing all permissions:** `u17` may still be a project viewer/editor via another grant path. If policy mandates revoking **all** old access, inspect all relevant grant paths and invoke the corresponding revocation actions.

A consistency token/revision can support read-after-write, yet it is **not a permission** and does not ensure safety unless the PEP applies the engine's exact semantics.

## 24. Expiration, cancellation, rejection, and retries

Transfer `expiresAt` is a condition for the PDP/executor:

~~~text
tr42.state = PENDING
tr42.expiresAt = 2026-12-05T00:00:00Z
~~~

If expired even when cleanup has not transitioned state to `EXPIRED`, **do not finalize**. Never rely on a background cleanup job as the sole authorization check.

Terminal states:

- **REJECTED:** Reviewer declined; approval cannot be reused.
- **CANCELLED:** Requester/authorized actor cancelled before completion.
- **EXPIRED:** Past deadline; cannot continue to approve/accept/finalize.
- **COMPLETED:** Owner changed on commit; retries must not transfer again.

Idempotency keys prevent duplicate requests and handle retries cleanly, yet idempotency **does not replace authorization**. Once a request is completed, retries must not bump versions or re-transfer.

## 25. Break-glass when the owner is inactive

An owner may be suspended or leave the organization before proposing a transfer. You need a dedicated **ownership recovery** flow, not a backdoor letting admins freely edit `ownerId`.

Break-glass policy can require:

1. Highly restricted `document.ownership.recover` permission.
2. Clear incident/ticket ID and emergency justification.
3. Two independent reviewers or senior security approval.
4. Strong MFA/reauth and short duration.
5. Eligible target scoped strictly to the exact resource/tenant.
6. Prohibiting the handler from self-transferring if policy forbids it.
7. Auditing, alerts, and post-incident review.
8. Commit/consistency invariants equivalent to normal transfers.

**Break-glass is a controlled policy, not a backdoor.**

## 26. Bypass paths to audit

| Path | Risk | Defense |
|---|---|---|
| PATCH `document.ownerId` | Bypasses approval | Field-level allowlist, dedicated command |
| Generic admin update | Tenant admin unilaterally changes owner | Same policy/SoD |
| GraphQL mutation | Resolver writes owner directly to DB | PDP/PEP in resolver/service |
| Internal gRPC | Service accepts arbitrary owner | Service identity and scope |
| Worker/queue | Executes stale approval | Recheck at finalization |
| ReBAC tuple writer | Unilaterally adds owner relation | Mutation authorization |
| Role management | User self-grants reviewer role | Anti-self-grant controls |
| Parent/group changes | Indirectly alters inherited permissions | Dedicated policy and impact review |
| Bulk ownership update | Checks only the first object | Authorize every object |
| Stale `PERMIT` cache | Old owner continues sharing | Invalidation/revisions |
| DB migration script | Modifies owner without audit | DB roles and change governance |
| Guessable Transfer ID | Reads/approves cross-tenant requests | BOLA check on transfer |
| Response leaks tokens/PII | Exposes audit secrets | DTOs and field-level read policies |

**One secure transfer API is not enough if a legacy endpoint can still update `ownerId`.** Audit every entry point capable of producing equivalent side effects.

## 27. Auditing and approval evidence

Audits should record both decisions and enforcement outcomes:

~~~json
{
  "eventType": "authorization.ownership_approval",
  "transferId": "tr42",
  "tenantId": "t1",
  "resourceId": "doc42",
  "requesterId": "u17",
  "fromOwnerId": "u17",
  "toOwnerId": "u18",
  "reviewerId": "u19",
  "action": "document.ownership.approveTransfer",
  "decision": "PERMIT",
  "policyVersion": "ownership-v3",
  "ownershipVersion": 8,
  "approvedAt": "2026-11-28T10:00:00Z"
}
~~~

Post-commit:

~~~json
{
  "eventType": "authorization.ownership_transfer",
  "transferId": "tr42",
  "resourceId": "doc42",
  "tenantId": "t1",
  "oldOwnerId": "u17",
  "newOwnerId": "u18",
  "newOwnershipVersion": 9,
  "enforcementResult": "APPLIED",
  "completedAt": "2026-11-28T10:02:00Z"
}
~~~

If the PDP returns PERMIT while SQL returns a conflict, the outcome must be `CONFLICT` or `NOT_APPLIED`, never a false `APPLIED`.

Audits must answer **who proposed, who approved, who accepted, which policy applied, which conditions were rechecked, whether owner truly changed, and whether stale permissions persisted**. Never store MFA secrets, access tokens, cookies, or sensitive document contents. Restrict audit read access by tenant and job need.

## 28. Comprehensive test matrix

| Test | Expected outcome |
|---|---|
| Owner creates valid request to same-tenant target | PENDING |
| Non-owner creates transfer | DENY |
| Tenant admin without `requestTransfer` | DENY |
| Target outside tenant | DENY |
| Inactive target | DENY |
| Locked/archived document | DENY |
| Target equals owner | Reject or no-op per contract |
| Client sends fake `reviewerId` | No privilege escalation |
| Client sends `state=COMPLETED` | Reject |
| Reviewer has exact role, tenant, fresh MFA | PERMIT approval |
| Reviewer from different tenant | DENY |
| Requester self-approves | DENY |
| Target self-approves | DENY |
| Reviewer equals current owner | DENY |
| Reviewer lacks fresh MFA | STEP_UP_REQUIRED; no write |
| MFA succeeds but role was just revoked | Recheck, DENY |
| Approval request in another tenant | DENY |
| Already REJECTED/CANCELLED request | DENY |
| Expired request | DENY |
| Resource `ownershipVersion` changed | DENY/stale |
| Target accepts with matching identity | Records acceptance, owner unchanged |
| Someone else accepts on behalf of target | DENY |
| Approved but not yet accepted | Do not finalize |
| Accepted but not yet approved | Do not finalize |
| Target leaves tenant before finalization | Owner unchanged |
| Two racing transfers | At most one valid commit |
| SQL owner update succeeds, transfer update fails | Roll back entire transaction |
| Retry finalize after completed | Do not increment version twice |
| PDP/PIP failure | Do not execute |
| Worker lacks execute permission | DENY |
| GraphQL/admin PATCH tries direct owner change | No bypass |
| ReBAC/DB out of sync | Handle per consistency policy |
| Old owner uses stale `PERMIT` cache | Refuses unauthorized write |
| Audit PERMIT yet DB conflicts | Outcome NOT_APPLIED |

### Additional unit tests

~~~ts
expect(decideApproveTransfer(
  reviewer, doc, transfer, ctx
).effect).toBe("PERMIT");

expect(decideApproveTransfer(
  reviewer,
  { ...doc, ownerId: "u20" },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer,
  { ...doc, ownershipVersion: 9 },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc,
  { ...transfer, requesterId: "u19" }, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, mfaVerifiedAtMs: null }
).effect).toBe("STEP_UP_REQUIRED");
~~~

**Integration tests** must verify request/approval/acceptance records in the DB, transaction outcomes, events/outbox, old/new owner permissions on live APIs, and zero side effects on DENY or step-up.

## 29. Case study

Suppose `doc42` belongs to tenant `t1`, owner=`u17`, `ownershipVersion=8`; `u18` is target, `u19` is reviewer in `t1`. Transfer `tr42` is PENDING, target has not accepted, expires in seven days.

**Questions:**

1. Can `ownerId` be changed directly using `document.updateTitle` permission?
2. Why must request, approve, accept, and execute permissions be separated?
3. Once `u19` approves `tr42`, has `u18` become owner yet?
4. If `u18` accepts before the reviewer, has the owner changed yet?
5. If the reviewer is `u17` or `u18`, what rule is violated?
6. What if the reviewer holds the role in `t2` but not in `t1`?
7. What if the target loses membership before finalization?
8. If `doc42` changes owner to `u20` after the request is created, does the old approval still apply?
9. What bug does `ownershipVersion` prevent?
10. Why not accept `approvedBy` from the body?
11. If the DB updates owner yet fails to mark the transfer completed, what must happen?
12. If owners live in an external ReBAC graph, are two calls (remove/add) atomic?
13. If the old owner remains a group viewer, is that a transfer bug?
14. What risk does caching the old owner's permissions pose?
15. Expiration passed while cleanup hasn't run—can it execute?
16. Should an idempotent retry increment `ownershipVersion` again?
17. Does a tenant admin automatically hold reviewer permission?
18. Which controls are needed for break-glass when an owner loses access?
19. How should a reviewer losing their role after approving be handled?
20. How must auditing distinguish decision from outcome?

**Suggested answers:**

1. **No**; it must go through a dedicated transfer command and policy.
2. Each step has distinct actors, conditions, and consequences.
3. **Not yet**; approval does not transfer ownership by itself.
4. **Not yet**; approval and commit are still required.
5. **Separation of Duties**: the reviewer is not independent.
6. **DENY**; roles are scoped per tenant.
7. Do not finalize; target is no longer eligible.
8. No; the request is bound to a stale owner/version.
9. Prevents race conditions and overwriting another valid owner.
10. Reviewer identity must come from authentication and authoritative records.
11. Roll back the entire transaction.
12. No, unless the relation engine supports atomic mutations or an equivalent mechanism.
13. Not necessarily; losing ownership does not strip independent grants.
14. Old owner may continue sharing/updating against current policy.
15. **No**; PDP/executor must check `expiresAt`.
16. **No**; a completed request must have no repeated side effect.
17. No; administration and approval roles are distinct.
18. Separate recovery permission, MFA, independent approval, auditing, strict scope.
19. Explicitly choose whether approval validity is evaluated at signing time or execution time.
20. PERMIT is the policy decision; APPLIED/CONFLICT is the real DB result.

## 30. Ownership approval implementation checklist

- [ ] Ownership is resolved from a single clear authoritative source.
- [ ] Owner status is never interpreted as blanket admin/approval authority.
- [ ] Separate actions exist for request, approve, accept, reject, cancel, execute, and recover.
- [ ] Actor comes from authentication; current owner, tenant, and membership from trusted data.
- [ ] Reviewer is authorized within tenant/resource scope and independent of requester/from/to.
- [ ] Target is verified, within scope, and accepts when required by policy.
- [ ] Transfer binds from/to, resource, tenant, `policyVersion`, expiration, and `ownershipVersion`.
- [ ] Pending/Approved states create no owner relation prior to commit.
- [ ] State machine forbids jumping directly from cancelled/rejected/expired to completed.
- [ ] `ownerId`, `reviewerId`, `approvedAt`, `completedAt`, and `state` are written exclusively by the server.
- [ ] MFA/step-up and multi-review are enforced when mandated by policy.
- [ ] PEP/PDP protect REST, GraphQL, gRPC, admin APIs, batches, and workers.
- [ ] Guarded transactions recheck owner, target, state, expiry, and version.
- [ ] Owner transfer, request state, revision, and audit/outbox commit consistently.
- [ ] ReBAC graph/DB dual-writes have a consistency and partial-failure strategy.
- [ ] Caches, roles/tokens, and old owner permissions refresh within revocation guarantees.
- [ ] Break-glass has dedicated recovery policy, SoD, and auditing.
- [ ] Decision audits are separated from enforcement outcomes and log no secrets.
- [ ] Tests cover self-approval, forged targets, cross-tenant, stale owners, concurrency, expiry, and bypasses.
- [ ] Every policy/role change permitting transfers undergoes impact review.

**Key takeaway:** **Ownership approval is neither an `approved=true` flag nor a routine `ownerId` edit.** It is a **multi-step authorization workflow** where requester, reviewer, and recipient are verified across **subject – action – resource – context**; only a **valid completed transaction** changes ownership, backed by tenant isolation, SoD, state/version checks, consistency, and auditing.
