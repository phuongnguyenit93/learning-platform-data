# Ownership revoke: revoking ownership relationships and derived permissions

In a contract management system, Lan is the **owner** of document D-17 in tenant A, project P-10. Lan is allowed to edit drafts and share the document per policy. When Lan moves to another department, an administrator must **revoke Lan's ownership**. However, simply clearing an `ownerId` column in the database may not suffice:

- Lan may still hold an `editor` role or an explicit read grant on D-17.
- The system may have cached `document.update = PERMIT` from when Lan was owner.
- A PDF export worker may have already queued a job under Lan's authority that has not yet executed.
- A download URL issued prior to revocation may remain valid.
- If Lan is the sole owner, deleting the relation may leave the document **unmanaged**.
- When replacing the owner with Mai, revoking the old owner and adding the new owner must have a consistent effective point.

**Ownership revoke** is the process of **invalidating an active ownership relationship granting permissions** to a subject on a specific resource under an authoritative policy, while handling ripple effects across derived permissions, replicated authorization data, in-flight jobs, and auditing.

This lesson belongs to the **Ownership** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: learners apply the **subject–action–resource–context** model, distinguish authentication from authorization decisions, combine **RBAC, ABAC, object-level and tenant permissions**, enforce server-side, manage policy lifecycles, audit, and test access-control vulnerabilities.

## 1. What gets revoked during ownership revocation?

An ownership relationship can be modeled as a ReBAC edge:

```text
(document:D-17, relation:owner, subject:user:Lan, tenant:A)
```

In a real system, this edge also needs status, version, and provenance:

```json
{
  "bindingId": "own-501",
  "resourceType": "document",
  "resourceId": "D-17",
  "tenantId": "tenant-A",
  "relation": "owner",
  "subjectId": "user-lan",
  "status": "active",
  "version": 8,
  "grantedAt": "2026-11-01T03:00:00Z",
  "grantedBy": "user-mai",
  "revokedAt": null
}
```

Once revocation succeeds, that `owner` edge **can no longer serve as a basis to permit actions**. For instance, if Lan held `document.share` solely via ownership, that permission must cease under the revocation contract.

Yet if Lan holds an **independent editor grant**, Lan may still be allowed `document.update` on drafts. Blocking Lan completely requires addressing those other permission sources rather than assuming revoking ownership revokes everything.

### Distinguishing commonly confused operations

| Operation | Primary meaning | What remains intact? |
| --- | --- | --- |
| **Revoke owner** | Deactivates a subject's owner edge on a resource | Resource, `createdBy`, independent grants, history |
| **Transfer owner** | Shifts responsibility/owner rights from old to new subject | Resource; new owner replaces old per policy |
| **Remove member** | Terminates tenant/project membership | Owner relation may remain in storage yet **grants no access** if policy requires active membership |
| **Revoke direct grant** | Revokes an explicit `read/update/share` grant | Owner relation may remain active |
| **Delete resource** | Deletes/soft-deletes resource | Ownership/audit history governed by retention |
| **Deactivate user** | Disables account or principal | Historical records and old relations may need handover |
| **Change owner-derived policy** | Alters which actions owners may perform | All existing owners' effective rights shift without deleting any edge |

**`createdBy` is not the current `owner`.** The document's creator can remain recorded in history after losing ownership. Never fall back to `createdBy=user-lan` once the owner relation has been revoked.

## 2. Why is ownership revoke a sensitive security action?

Revoking ownership alters the permission set on a resource, often impacting multiple people or business workflows. It poses two opposite risk profiles:

**Insufficient revocation:** the former owner continues viewing/editing/sharing via caches, tokens, group relations, separate grants, or workers that do not recheck.

**Unauthorized or overly broad revocation:** an unauthorized actor strips someone else's ownership, hijacks the document, leaves it without accountability, stalls approval workflows, or opens emergency-recovery loopholes.

Example: Binh is a project editor in P-10. If `DELETE /documents/D-17/owners/user-lan` only checks `role=editor`, Binh can strip Lan's ownership despite lacking ownership-governance authority.

### Relationship to authentication and authorization

- **Authentication:** establishes who executes the revoke (user, service account, delegated actor) and verifies the session/token.
- **Authorization of the revoke:** does the actor hold `document.owner.revoke` on the **target binding on that specific document**?
- **Post-revoke resource authorization:** subsequent requests re-evaluate the revoked subject against the updated relation set.
- **Enforcement:** relation changes must take effect at the PDP/PEP, not merely update a UI view.
- **Audit:** record who initiated, which binding was revoked, reason, policy, timestamp, and committed outcome.

A subject with `document.update` on D-17 **is not automatically permitted** to execute `document.owner.revoke`. Likewise, a current owner is not automatically permitted to revoke **another** owner when multiple owners are supported.

## 3. Owner relationships and derived permissions

Suppose the ReBAC policy defines:

```text
permission document.read   = owner OR editor OR viewer
permission document.update = owner OR editor
permission document.share  = owner
permission document.revoke_owner = ownership_admin (scoped and controlled)
```

Diagram before and after revocation:

```mermaid
flowchart LR
    L["Lan"] -->|owner ACTIVE| D["D-17, tenant A"]
    L -->|editor ACTIVE| D
    D --> P["document.update"]
    D --> S["document.share"]
    R["Revoke Lan's owner binding"] -.-> L
```

After the owner edge is deactivated, the editor edge **still exists** if policy does not remove it. Thus `document.update` may still Permit, whereas `document.share` (owner-only) must Deny.

| Before revoke | After revoke | Meaning |
| --- | --- | --- |
| Lan only had `owner` | Loses `read/update/share` derived from owner | No remaining owner-based grant |
| Lan had `owner` and `editor` | Loses owner rights; retains editor if eligible | Revokes one edge, not every relation |
| Lan had `owner` and temporary `viewer` | Retains read via grant until expiry/revocation | Must audit all permission sources |
| Lan owns parent folder | Revoked on child document, may retain inherited access | Check parent/graph policies |
| Lan belongs to `LegalOwners` group | Direct owner revoked, group owner still derives | Must govern group membership/relations |
| User leaves tenant | Old owner relation may remain stored | If active membership is mandatory, never Permit |

**Effective permission** is typically the composition of many relations and conditions: RBAC, ReBAC, ACLs, tenant, state, and ABAC. Revoking one edge does not guarantee the final decision flips from Permit to Deny; **re-evaluate**.

### Do not turn revoke into erasing history

Audits must preserve `previous owner was Lan` under retention policies. Use a `revoked` status with `revokedAt`, `revokedBy`, and version rather than hard-deleting, while ensuring **revoked edges never grant permissions**.

If a graph store physically deletes tuples, maintain separate audit/event logs. **Storage layout** does not alter the rule: active permissions rely strictly on currently valid relations.

## 4. Ownership models requiring dedicated revoke policies

| Owner model | Revocation conditions to review | Common pitfall |
| --- | --- | --- |
| **Single-owner** | Can resource become unowned? Is atomic transfer required? | Revoking last owner orphans the document |
| **Multi-owner** | Who can revoke another owner? Minimum owner threshold? | One owner unilaterally ousts all co-owners |
| **Group owner** | Revoke group owner edge or remove user from group? | Another inheritance path retains access |
| **Parent-derived owner** | Which parent relations apply; validity after move? | Deleting direct edge leaves parent-derived rights |
| **Temporary/delegated owner** | Expiry, root grant, grantor, revoke rights | Expired grant stays alive in cache |
| **IdP/provisioned owner** | Which source of truth re-syncs it? | Local deletion overwritten by next IdP sync |
| **Business steward** | Is accountability distinct from security ownership? | Revoking accountability metadata instead of permissions |
| **Service-owned resource** | Who assumes stewardship when service retires? | Deleting service account orphans technical resources |

Never standardize all models onto `UPDATE documents SET owner_id = NULL`. Define **owner-count rules, eligible successors, sources of truth, and revocation side effects**.

## 5. Last owner: preventing orphaned resources

For active documents, policy may require **at least one active owner** at all times to manage sharing, lifecycle, and incidents.

Example:

```text
D-17 active, active owners: [Lan]
Request: revoke owner Lan
=> DENY: LAST_ACTIVE_OWNER
=> Recommended operation: transfer_owner(D-17, Lan -> Mai)
```

For archived resources, policy may allow **zero active owners**, provided a custodian or retention/audit process remains accountable. That is a **business rule**, not a universal standard; products must specify it explicitly.

### Revoke and transfer are two distinct transactions

- **Revoke:** removes an ownership edge; strips the subject of permissions without necessarily naming a replacement.
- **Transfer:** invalidates the old owner and activates the new owner **at one atomic boundary**, with appropriate approval/recipient checks.
- **Reassign orphan:** assigns a new owner to an unowned or invalid-owner resource under governance policy; must never turn into self-takeover.

In a single-owner model, when a user departs while the document stays active, **transferring before/atomically** is safer than "revoke now, assign later", because the gap can halt operations or let another job seize ownership.

### Race condition when revoking two owners concurrently

Document D-17 has two owners, Lan and Mai. Two concurrent requests try to revoke one each. If both read `activeOwnerCount=2` and update unlocked, post-commit **0 owners** remain despite policy forbidding it.

All owner mutations on the **same document** must share one consistency protocol: lock the resource row, use strong isolation/serialization, versioning, constraints, or equivalent invariant guards. Checking `COUNT(*)` outside a transaction before updating is insufficient.

## 6. Who is permitted to revoke ownership?

Consider an illustrative policy:

1. **Self-revoke:** an owner may renounce their own ownership when multiple owners exist or non-orphan guarantees hold.
2. **Administrative revoke:** a principal granted `document.owner.revoke_other` in the **exact tenant/project** may revoke someone else after independent approval if policy requires it.
3. **Security emergency revoke:** security teams can halt permissions during incidents, constrained by scope, reason, SLA duration, and audit.
4. **Transfer:** never use self-revoke to swap ownership to an arbitrary ID. That is a distinct action requiring recipient checks and approvals.
5. **Cross-tenant:** an admin role in tenant A never grants permission to revoke owners in resource B.

Decision interface:

```text
authorize(
  subject = user-mai,
  action = "document.owner.revoke",
  resource = {
    documentId: "D-17",
    tenantId: "A",
    bindingId: "own-501",
    targetSubjectId: "user-lan"
  },
  context = {
    actorMembership: ...,
    activeOwners: ...,
    approval: ...,
    reason: ...,
    documentLifecycle: ...
  }
) -> PERMIT | DENY | INDETERMINATE
```

The **subject** of a revoke request is the **executing actor**, whereas `targetSubjectId` is the user whose owner binding is revoked. These are two distinct identities when an admin revokes someone else.

### Do not require the target to remain active in order to revoke

A common bug: allowing revocation only when `targetMembership.active=true`. When an owner has already been disabled or left the tenant, that condition **blocks cleaning up lingering bindings**.

Allow authorized administrators to revoke old bindings of inactive principals, provided the binding exists and scope matches. The **actor** must hold active authority; the **target** need not be active for old privileges to be stripped.

### Self-revoke policies must be explicit

Some products forbid abandoning ownership while legal duties remain or when only one owner exists. Others permit self-revoke with confirmation or handover.

Never conflate `document.share` with `document.owner.revoke_other`. These actions carry distinct risks and should be granted separately.

## 7. Lifecycle of a revoke request

```mermaid
stateDiagram-v2
    [*] --> active: owner binding is effective
    active --> revoke_requested: revoke request received
    revoke_requested --> rejected: actor/scope/last-owner invalid
    revoke_requested --> approved: policy and approval satisfied
    approved --> revoked: commit atomically
    approved --> failed: transaction/conflict error
    failed --> revoke_requested: retry with re-checks
    revoked --> [*]: binding no longer grants access
    rejected --> active: unchanged
```

These state names form an **illustrative workflow model**. You do not have to store `revoke_requested` on the owner-binding table itself; the system can track requests separately and flip the binding from `active` to `revoked` only once conditions hold.

**Effective boundary:** when the system declares revocation succeeded, specify exactly when all enforcement points stop honoring the binding:

- When policies and bindings share one DB, commit time plus consistent invalidation can serve as the boundary.
- With distributed graph services, sync lag can exist; high-risk policies require a **revocation fence**, rejecting stale Permits or awaiting acknowledgment before declaring completion.
- For already-issued tokens/capabilities or signed URLs, design TTLs, versions/revocation lists, or use-time rechecks. Never promise "instant revocation" if the architecture cannot enforce it.

An **approved** request has not revoked ownership until commit completes.

## 8. Storing ownership in the database: safe schema and queries

Assume a system with:

```text
documents(
  tenant_id, id, project_id, lifecycle_state, version
)
owner_bindings(
  id, tenant_id, document_id, subject_id, relation,
  status, version, granted_at, granted_by,
  revoked_at, revoked_by, revoke_reason_code
)
project_memberships(
  tenant_id, project_id, user_id, role, active
)
```

Simplified PostgreSQL DDL example:

```sql
CREATE TABLE documents (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  lifecycle_state TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE owner_bindings (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  document_id UUID NOT NULL,
  subject_id UUID NOT NULL,
  relation TEXT NOT NULL CHECK (relation = 'owner'),
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  version BIGINT NOT NULL DEFAULT 1,
  granted_at TIMESTAMPTZ NOT NULL,
  granted_by UUID NOT NULL,
  revoked_at TIMESTAMPTZ,
  revoked_by UUID,
  revoke_reason_code TEXT,
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents (tenant_id, id)
);

-- Prevent duplicate active owner bindings for the same subject.
CREATE UNIQUE INDEX uq_owner_active_subject
ON owner_bindings (tenant_id, document_id, subject_id)
WHERE status = 'active';
```

This schema is **illustrative**, not a standard schema for every ReBAC engine. If the product requires **exactly one active owner**, a **different** invariant is needed (e.g., unique active on `tenant_id, document_id`). Never impose single-owner constraints on multi-owner products.

**Note:** a unique index `(tenant_id, document_id, subject_id) WHERE active` does not ensure **at least one active owner**. Last-owner invariants generally require transactions/locks or tailored schemas to stop races; counting owners in application code without locking is insufficient.

### Querying bindings within exact tenant/resource

```sql
SELECT ob.id, ob.subject_id, ob.status, ob.version
FROM owner_bindings AS ob
JOIN documents AS d
  ON d.tenant_id = ob.tenant_id
 AND d.id = ob.document_id
WHERE ob.tenant_id = :trustedTenantId
  AND ob.document_id = :documentId
  AND ob.subject_id = :targetSubjectId
  AND ob.relation = 'owner'
  AND ob.status = 'active';
```

`:trustedTenantId` comes from server-verified membership/context. `:documentId` and `:targetSubjectId` may be request selectors, yet mean nothing until **resolved against real data**, never serving as permission proof.

Never write:

```sql
-- WRONG: ID collisions or wrong tenant let actor revoke across scopes.
UPDATE owner_bindings
SET status = 'revoked'
WHERE subject_id = :targetSubjectId;
```

Such a statement revokes all owner bindings for that user across every resource and tenant the actor does not even administer.

### Conditional revoke

```sql
UPDATE owner_bindings
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = :verifiedActorId,
    revoke_reason_code = :validatedReasonCode,
    version = version + 1
WHERE id = :bindingId
  AND tenant_id = :trustedTenantId
  AND document_id = :documentId
  AND subject_id = :targetSubjectId
  AND relation = 'owner'
  AND status = 'active'
  AND version = :expectedBindingVersion;
```

Consider the operation succeeded only when **exactly one row** updates after policy Permit and minimum-owner invariants hold. If 0 rows update due to conflict or prior revocation, handle idempotency/non-disclosure per contract without emitting a new success event.

**A well-scoped `UPDATE ... WHERE` does not replace authorization checks** on the revoking actor.

## 9. TypeScript PDP: who may revoke whose ownership?

Concrete example policy:

- Actor must be an active member of the document's tenant.
- Self-revoke is valid only if the actor is currently an active owner and at least **one other owner** remains, or the document is archived and policy permits unowned resources.
- `ownership_admin` may revoke another owner only within projects the actor manages, backed by an independent approval bound to the exact binding, resource, and target.
- Never allow a tenant A role to revoke a tenant B owner.
- Binding state and owner count come from trusted sources at the required consistency level.
- When sources are missing, policy **never defaults to Allow**.

### 9.1. Data types

```ts
type AdminRole = "member" | "ownership_admin";

type ActorContext = {
  id: string;
  tenantId: string;
  active: boolean;
  role: AdminRole;
  managedProjectIds: readonly string[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  projectId: string;
  lifecycle: "active" | "archived";
  version: number;
};

type OwnerBinding = {
  id: string;
  tenantId: string;
  documentId: string;
  subjectId: string;
  status: "active" | "revoked";
  version: number;
};

type VerifiedRevokeApproval = {
  approved: boolean;
  actorId: string;
  tenantId: string;
  documentId: string;
  bindingId: string;
  targetSubjectId: string;
  bindingVersion: number;
};

type RevokeContext = {
  activeOwnerCount: number;
  approval: VerifiedRevokeApproval | null;
  allowUnownedWhenArchived: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "REVOKE_AUTHORIZED" }
  | { effect: "DENY"; reason: string };

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

**Limitation:** these types represent server-loaded/verified data. TypeScript cannot guarantee `approval.approved`, `activeOwnerCount`, or `allowUnownedWhenArchived` are valid if populated from `req.body`.

### 9.2. Revocation policy

```ts
function authorizeOwnershipRevoke(input: {
  actor: ActorContext | null;
  document: DocumentResource | null;
  binding: OwnerBinding | null;
  context: RevokeContext;
}): Decision {
  const { actor, document, binding, context } = input;

  if (!actor || !actor.active || !document || !binding) {
    return deny("ACTOR_OR_BINDING_UNAVAILABLE");
  }
  if (actor.tenantId !== document.tenantId ||
      binding.tenantId !== document.tenantId ||
      binding.documentId !== document.id) {
    return deny("TENANT_OR_RESOURCE_MISMATCH");
  }
  if (binding.status !== "active") {
    return deny("BINDING_NOT_ACTIVE");
  }

  const selfRevoke = actor.id === binding.subjectId;
  const canAdminister =
    actor.role === "ownership_admin" &&
    actor.managedProjectIds.includes(document.projectId);

  if (!selfRevoke && !canAdminister) {
    return deny("REVOKE_AUTHORITY_NOT_GRANTED");
  }

  // When revoking another owner, require approval bound to EXACT binding/revision.
  if (!selfRevoke) {
    const approval = context.approval;
    if (!approval || !approval.approved ||
        approval.actorId !== actor.id ||
        approval.tenantId !== document.tenantId ||
        approval.documentId !== document.id ||
        approval.bindingId !== binding.id ||
        approval.targetSubjectId !== binding.subjectId ||
        approval.bindingVersion !== binding.version) {
      return deny("REVOKE_APPROVAL_INVALID");
    }
  }

  if (!Number.isSafeInteger(context.activeOwnerCount) ||
      context.activeOwnerCount < 1) {
    return deny("OWNER_COUNT_INVALID");
  }

  const mayBecomeUnowned =
    document.lifecycle === "archived" &&
    context.allowUnownedWhenArchived === true;

  if (context.activeOwnerCount <= 1 && !mayBecomeUnowned) {
    return deny("LAST_OWNER_MUST_TRANSFER");
  }

  return { effect: "ALLOW", reason: "REVOKE_AUTHORIZED" };
}
```

Reading the policy:

1. Binding is verified against the **exact document and tenant**.
2. Self-revocation is evaluated separately from admin revocation of someone else.
3. `ownership_admin` applies only to **managed projects**, not system-wide.
4. Approval must bind to actor/binding/version/target, not a generic "approved" ID.
5. Last-owner rule protects active resources; archived resources may go unowned under the illustrative policy.
6. **Does not require active target:** an admin can still revoke lingering rights of a departed owner.
7. Policy returns ALLOW solely for revoke; other actions and tenant/object read/update have separate policies.

In production, if self-revocation also requires approval or is disallowed, update the rule accordingly. There is no universal requirement that owners can unilaterally renounce ownership.

### Does an admin's self-revoke need approval?

The example above evaluates **self-revoke based on the owner relation**, even if the actor also holds an admin role. That grants no permission to assign another owner or bypass approvals. If policy distinguishes departure reasons, require a dedicated workflow. Never blend the "is admin" branch with the "is owner" branch in a way that skips target and owner-count checks.

## 10. TypeScript PEP: atomic revoke, audit, and outbox

Suppose the endpoint is:

```http
POST /tenants/A/projects/P-10/documents/D-17/owners/user-lan/revoke
Content-Type: application/json

{
  "reasonCode": "ROLE_CHANGE",
  "approvalRequestId": "AR-501"
}
```

This is a **revocation** request. Reject client claims like `status="revoked"`, `isAdmin=true`, `ownerCount=2`, or `tenantId` as authorization evidence.

### 10.1. Illustrative endpoint

```ts
async function revokeDocumentOwnerEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const targetUserId = parseUserId(request.params.ownerUserId);
  const reasonCode = parseRevokeReason(request.body.reasonCode);
  const approvalRequestId = parseOptionalApprovalId(
    request.body.approvalRequestId,
  );
  if (!targetUserId || !reasonCode ||
      approvalRequestId === undefined) {
    return badRequest();
  }

  try {
    return await db.transaction(async (tx) => {
      // Every owner mutation on the same resource must follow
      // the same locking/serialization convention.
      const document = await tx.documents.findForUpdate({
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
        documentId: request.params.documentId,
      });
      if (!document) return notFound();

      const actor = await tx.memberships.loadVerifiedActor({
        userId: principal.id,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });
      if (!actor) return forbidden();

      // Match target selector against an actual relation.
      const binding = await tx.owners.findActiveForUpdate({
        tenantId: document.tenantId,
        documentId: document.id,
        subjectId: targetUserId,
      });
      if (!binding) return notFound();

      const activeOwnerCount = await tx.owners.countActiveLocked({
        tenantId: document.tenantId,
        documentId: document.id,
      });

      // Approval must be verified against current content and revision,
      // never from a self-asserted request flag.
      const approval = principal.id === binding.subjectId
        ? null // Self-revoke under sample policy needs no approval.
        : await tx.approvals.loadVerifiedRevoke({
            requestId: approvalRequestId,
            actorId: principal.id,
            tenantId: document.tenantId,
            documentId: document.id,
            bindingId: binding.id,
            targetSubjectId: binding.subjectId,
            bindingVersion: binding.version,
          });

      const decision = authorizeOwnershipRevoke({
        actor,
        document,
        binding,
        context: {
          activeOwnerCount,
          approval,
          allowUnownedWhenArchived:
            await tx.policies.allowsUnownedArchived(document),
        },
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const changed = await tx.owners.revokeConditionally({
        bindingId: binding.id,
        tenantId: document.tenantId,
        documentId: document.id,
        targetSubjectId: binding.subjectId,
        expectedVersion: binding.version,
        expectedStatus: "active",
        revokedBy: principal.id,
        reasonCode,
      });
      if (changed !== 1) throw new Error("STALE_OWNER_BINDING");

      // Audit and outbound event inside the same transaction.
      const eventId = createEventId();
      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        targetSubjectId: binding.subjectId,
        tenantId: document.tenantId,
        documentId: document.id,
        action: "document.owner.revoke",
        relation: "owner",
        bindingId: binding.id,
        reasonCode,
        result: "SUCCESS",
      });
      await tx.outbox.insert({
        eventId,
        kind: "document.owner_revoked",
        tenantId: document.tenantId,
        documentId: document.id,
        bindingId: binding.id,
        revokedSubjectId: binding.subjectId,
      });

      return ok({ bindingId: binding.id, status: "revoked" });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Never claim revoked on error.
  }
}
```

This is **TypeScript pseudocode**, not an official ORM API. `countActiveLocked` implies not just running a SELECT count, but enforcing **synchronization across all owner-mutation transactions**—for example, locking the shared document row prior to every owner grant/revoke/transfer or using suitable transaction isolation. The last-owner invariant breaks if another mutation path skips that locking convention.

In the admin branch, `loadVerifiedRevoke` must check **independent approver per SoD, expiration, status, revision, approved content, and whether the approval was already consumed or revoked**. The self-revoke branch skips the approval service in this illustrative policy; another product may require approval even for self-removal.

### 10.2. Atomicity and idempotency

What must happen together:

```text
BEGIN transaction
  lock document / owner set
  load trusted actor + target binding + approval + policy
  authorize document.owner.revoke
  conditional revoke binding (affectedRows = 1)
  insert audit event
  insert outbox event
COMMIT
```

If writing a **mandatory** audit/outbox row fails, the transaction must roll back the revocation too. If another actor revoked the binding mid-flight, the conditional update returns 0 and must not emit a `"SUCCESS"` event.

When a client retries after losing the response post-commit, the endpoint may return an idempotent result if the request carries a **verified idempotency key** mapped to the exact same actor/resource/action/payload. Prevent retries from creating duplicate success audit events or disclosing binding existence to an unauthorized actor.

Never simply return `"if binding is inactive, return success"` **before checking actor/tenant/scope**, as that leaks relationship existence.

### 10.3. Post-revoke: do not silently delete independent grants

The endpoint above revokes only **one owner binding**. If business requirements call for "full user offboarding", run an authorized, audited workflow evaluating and revoking other permission sources within approved scope:

```text
owner binding        -> revoked
editor relation      -> still active? check/revoke separately if needed
direct ACL read      -> still active? check/revoke separately if needed
project membership   -> still active? decided by offboarding workflow
API token/job grant  -> invalidate if policy requires
signed download URL  -> block/await expiration per contract
```

An offboarding task can bundle steps under an **audited plan**, yet never run `DELETE FROM grants WHERE user_id = ...` across all tenants without scope and purpose checks.

## 11. Revocation in distributed ReBAC or policy graph systems

Some systems store ownership in a **relationship graph store**, while resource metadata lives in a database. Revoking may require updating two separate systems:

```mermaid
sequenceDiagram
    actor Admin as Ownership admin
    participant API as API / PEP
    participant DB as Resource + audit + outbox
    participant GRAPH as Relationship graph
    participant PDP as Policy decision
    Admin->>API: Revoke Lan's owner on D-17
    API->>DB: Verify actor, tenant, binding, last-owner policy
    DB-->>API: Verified context
    API->>DB: Transaction: mark revocation + outbox
    DB-->>API: Commit
    API->>GRAPH: Sync delete/disable owner tuple (retry/idempotency)
    GRAPH-->>API: Acknowledge per contract
    API->>PDP: Next permission check
    PDP-->>API: Must not Permit using old owner
```

The diagram simplifies distributed mechanics. **DB commit and graph ACK are not one atomic transaction** without special coordination. Never record "fully revoked" while the graph can still return Permit on the stale edge.

Architectural options must be documented explicitly:

| Approach | Assurance and requirements |
| --- | --- |
| **Single source of relationships** | PDP reads from the committed source; reduces two-store drift, still requires cache handling |
| **Transactional outbox + graph sync** | May redeliver; idempotent consumers, backlog monitoring, and reconciliation |
| **Revocation fence/epoch** | PEP/PDP reject stale permission versions past the revocation fence, especially before graph updates |
| **Await graph ACK** | Reports completion only after graph confirms; still check caches/workers/tokens |
| **Pending revoke state** | Places subject/resource into a safe state during sync, refusing Permits from old edges |
| **Periodic rebuild/reconcile** | Detects store drift; does not close dangerous access windows without immediate blocking |

**If policy mandates immediate revocation**, the system must prove no sensitive execution path can rely on stale grants during synchronization. Otherwise, document the revocation lag and add compensating controls instead of assuming outbox events process instantaneously.

### How does revoking owner affect inherited permissions?

If policy defines `document.read = owner OR parent.project_member`, a user whose ownership is revoked yet remains a project member **retains read access**.

If policy grants permissions via a group owner (`document.owner → group:Legal#member`), deleting Lan's direct owner edge may not revoke Lan's access derived through the Legal group.

**Recompute all relationship paths leading to a permission**, rather than merely checking whether an `owner_id` row was removed.

## 12. Caches, sessions, and in-flight jobs

### Decision caches and relationship caches

A cached `canUpdate(user-lan, D-17)=true` created prior to revocation must not continue granting access until TTL expiry if the revocation contract requires earlier enforcement.

Cache keys and invalidation strategies should account for:

```text
subject + tenant + action + resource + policyVersion
+ relationshipVersion/epoch + necessary context
```

Or skip caching sensitive decisions and reload relationships at enforcement time. Purging a single cache entry on an API gateway is insufficient if workers or GraphQL maintain separate caches.

### JWTs, sessions, and capabilities

An `ownerOf=["D-17"]` claim inside a token becomes stale immediately upon revocation. If authorization relies on that claim and the token lasts 1 hour, Lan retains ownership for 1 hour.

Solutions depending on requirements:

- Avoid embedding high-risk owner permissions into long-lived tokens.
- Use short-lived tokens, permission versions/epochs, and live lookups for sensitive actions.
- Support token revocation/invalidation or introspection when architecture permits.
- Verify audience/tenant/action accurately when tokens represent services or delegations.

**Never trust a client presenting a freshly minted token with `isOwner=false` as proof of system-wide revocation.** Server-side relationships and enforcement points must stay consistent.

### Background jobs

Scenario:

```text
10:00 Lan owns D-17, queues an export job.
10:02 Mai revokes Lan's ownership, commits.
10:05 Worker starts exporting D-17 data.
```

A model requiring live permission at execution time will **Deny the export**, unless the job holds an independent delegated grant with valid scope/expiry and post-revocation policy approval.

If the product allows completing jobs accepted prior to revocation, define a **clear contract** covering job lifespan, data scope, cancellation conditions, justification, and auditing; never assume "once queued, authorized forever".

### Download links and already-released data

A signed URL issued before revocation may work until it expires. Revoking permissions **cannot recall copies a user already downloaded**. Distinguish:

- Block **new URL requests** and PEP-mediated downloads from revocation onward.
- Shorten URL TTLs and manage objects/signatures/revocation as needed.
- Cancel jobs and block further publication of sensitive files post-revoke.
- Manage retention and alerts for previously released copies per regulations.

Never claim revocation "deleted all data from user devices" when the system does not control user devices/copies.

## 13. Revocation during user offboarding, project moves, or archiving

### Offboarding

When an owner leaves the company, a typical workflow includes:

1. Lock account/membership immediately per policy.
2. Inventory resources owned by the principal **within authorized scope**.
3. Identify resources needing ownership transfer, archivable resources, and multi-owner resources.
4. Require approvals and pick eligible recipients; never dump everything onto a global admin.
5. Transfer or revoke with clear invariants, auditing, and idempotency.
6. Revoke ACLs, delegated access, tokens, groups, or jobs **as required by workflow**.
7. Verify permissions are ineffective across APIs, workers, search, caches, and downloads.
8. Monitor unassigned resources and sync errors.

Never erase creator/owner compliance history simply because an account became inactive.

### Project move / tenant move

When a document moves from P-10 to P-20, the old owner may lack membership in the destination project. Evaluate:

- Should the owner relation stay intact?
- Is the current owner eligible in the destination project?
- Do ACLs and inherited grants from the old project expire?
- Must ownership transfer to ensure accountability in the destination project?
- Are related caches, tokens, and links refreshed or revoked?

Cross-tenant moves are far more sensitive because they touch **tenant and data boundaries**. Never turn `owner.id` into cross-tenant permission just by updating `document.tenantId`.

### Archive, delete, and retention

An archived document may permit dropping the last owner, whereas retention/legal holds may require keeping an accountable custodian. Deleting a resource does not permit deleting audit logs. Moving to `archived` or `deleted` must use dedicated actions and policies so users cannot flip state fields to bypass last-owner rules.

## 14. Bulk revocation and administrative automation

An API `POST /owners/revoke-batch` may receive multiple binding IDs, yet **must never authorize only the first item and delete the entire batch**.

A safe batch operation must:

- Authenticate the actor and verify revoke authorization on **each document/tenant/project/binding**.
- Check last-owner invariants **after applying all batch changes**, not just before the batch starts.
- Define an **all-or-nothing** or **partial-success** contract without leaking out-of-scope bindings.
- Prevent deadlocks via deterministic lock ordering, idempotency, and safe retries.
- Audit outcomes per binding or per batch per contract without marking failed bindings as succeeded.
- Reject client-sent `isAdmin`, `skipApproval`, or `force=true` bypass flags.

Example: a batch revokes both Lan and Mai on D-17, which has two owners. Each item looks "safe individually since count=2", yet **the batch as a whole** leaves 0 owners and must be blocked if active documents require an owner.

### IdP provisioning and re-granting after revocation

If the source of truth is group membership in an IdP, deleting a local binding may be undone by the next sync job. Know:

- Which system is the **authoritative source** for ownership.
- Must revocation occur in that source or be recorded as an effective **explicit deny/tombstone**?
- How does sync detect conflicts?
- When group→owner mappings change, which grants appear or vanish?
- Are sync failures monitored and remediated within revocation deadlines?

Avoid "revoked in the UI" only for the next sync to silently re-grant permissions without auditing.

## 15. Auditing and revocation reasons

Ownership revocation carries security and business accountability; audit records should include **source of truth, executing actor, affected subject, target object, scope, reason, approval, commit outcome, and effective timestamp**.

```json
{
  "schemaVersion": 1,
  "eventId": "evt-901",
  "eventType": "OWNER_BINDING_REVOKED",
  "occurredAt": "2026-11-28T11:00:00Z",
  "actorId": "user-mai",
  "targetSubjectId": "user-lan",
  "tenantId": "tenant-A",
  "projectId": "P-10",
  "resourceType": "document",
  "resourceId": "D-17",
  "bindingId": "own-501",
  "relation": "owner",
  "bindingVersionBefore": 8,
  "bindingVersionAfter": 9,
  "reasonCode": "ROLE_CHANGE",
  "approvalRequestId": "AR-501",
  "outcome": "COMMITTED",
  "policyVersion": "ownership-revoke-v3",
  "correlationId": "req-619"
}
```

An `OWNER_BINDING_REVOKED / COMMITTED` event may be logged as succeeded only after the relation change **actually committed** per contract. If external graphs or caches have not yet consumed the event, emit separate **sync-status** events; never turn `outbox queued` into a claim that every PEP has stopped honoring the old owner.

When a request is blocked, record `AUTHORIZATION_DECIDED / DENY` or `OWNER_REVOKE_DENIED` appropriately, never success. If state is uncertain due to DB/PDP failure, distinguish operational errors from true Denies.

**Never log** raw tokens, cookies, passwords, OTPs, document contents, secrets, unnecessary personal data, or "debug" dumps of full request bodies into audit logs. Audit stores must also enforce **tenant/resource authorization**, retention, and tamper protections.

### Distinguishing three operational milestones

| Milestone | Meaning | What may be claimed? |
| --- | --- | --- |
| **Revoke requested** | Request received | Does not yet invalidate owner |
| **Binding revoked/committed** | Relation store updated | No longer active in this store |
| **Effective revocation verified** | Required enforcement points honor revocation fence/cache/graph | Meets effective contract SLA |

For high-risk actions, verifying the third milestone may be mandatory. No architecture magically guarantees instant revocation across every token, cache, and file from a single UPDATE statement.

## 16. Common vulnerabilities

| Flaw | Consequence | Prevention |
| --- | --- | --- |
| Trusting `ownerId` or `isOwner` in body | Client forges relation or target | Query binding from server scoped to tenant/resource |
| Checking actor has `editor` to allow revoke | Content editor strips owner's rights | Dedicated `owner.revoke` permission and clear scope |
| Tenant A admin revokes owner in tenant B | Cross-tenant privilege escalation | Tenant isolation across actor, document, and binding |
| Revoking solely by `subjectId` | Mass deletion of unintended relations | Constrain document, tenant, binding, version |
| Confusing `createdBy` with active owner | Creator retains rights post-revocation | Policy reads active relation |
| Last-owner check outside transaction | Race leaves document unowned | Locks/serialization and invariants |
| Disallowing revocation of inactive target | Unable to clean up lingering owner rights | Separate actor and target status rules |
| Deleting owner while ignoring independent grants | User keeps access against offboarding intent | Inspect all effective permissions |
| Deleting direct edge while group owner remains active | Derived permissions persist | Check all valid ReBAC paths |
| Cached Permit retains old owner | Continues updating/sharing post-revocation | Invalidate, epoch, or PDP recheck |
| Long-lived JWT holds owner claims | Stale token continues granting access | Freshness limits and revocation strategy |
| Worker relies on enqueue-time permissions | Exports data after revocation | Execution-time verification policy |
| Updating UI only without updating relation | Direct API calls still succeed | Server-side PEP is mandatory boundary |
| Slow graph sync while API claims complete | Access window on stale data | Revocation fence and effectiveness status |
| Batch revoke skips batch-wide last-owner check | Removes last two owners | Transaction across document/batch |
| Revoking and auto-assigning admin as owner | Unintended privilege takeover | Separate transfer/reassign action and approval |
| IdP sync re-grants revoked owner | Non-durable revocation | Authoritative source / tombstones |
| Retries emit duplicate success events | Corrupted audit, duplicate downstream effects | Idempotency keys and event IDs |
| PDP/DB error falls back to ALLOW | Fail-open privilege escalation | Deny by default / fail closed |
| Deleting historical logs on revocation | Loss of traceability | Separate audit store, proper retention |
| Skipping field/export/download checks | Data still served post-revocation | PEPs on every access path |

## 17. Testing ownership revocation

Tests must verify **database/graph relations, effective permissions across all actions, caches, jobs, audits, and API responses**, not merely the revoke endpoint's status code.

Fixture:

```text
Tenant A / Project P-10:
  Lan: active member, owner D-17 and editor D-17
  Mai: active ownership_admin, manages P-10
  Binh: active member, owner D-17
  An: active member, no owner relation on D-17

D-17: tenant A, P-10, active, owners=[Lan,Binh]
D-18: tenant A, P-10, active, owner=[Lan]
D-19: tenant A, P-10, archived, owner=[Lan]
D-20: tenant A, P-20, active, owner=[An]
D-30: tenant B, P-30, active, owner=[Ha]

Sample rules:
  self-revoke when not removing the last owner;
  admin revoke-other needs approval bound to binding/version;
  archived allows unowned per policy.
```

| Case | Request | Expected |
| --- | --- | --- |
| 1 | Lan self-revokes D-17 owner while Binh remains | ALLOW if other conditions hold |
| 2 | Lan self-revokes D-18 active (sole owner) | **DENY: LAST_ACTIVE_OWNER** / **LAST_OWNER_MUST_TRANSFER** |
| 3 | Lan self-revokes archived D-19 (unowned allowed) | ALLOW |
| 4 | Lan revokes Binh's D-17 owner without admin rights | **DENY** |
| 5 | Mai (P-10 admin) revokes Lan's D-17 owner with valid approval | ALLOW |
| 6 | Mai revokes Lan's D-17 owner without approval | **DENY** |
| 7 | Mai uses D-17 approval to revoke D-18 | **DENY** wrong resource |
| 8 | Mai uses Binh's approval to revoke Lan | **DENY** wrong target |
| 9 | Mai uses approval with stale binding version | **DENY/conflict**, do not apply to new version |
| 10 | Mai (P-10 admin) revokes An's owner on D-20/P-20 | **DENY** outside managed project |
| 11 | Mai (tenant A admin) revokes Ha's D-30 in tenant B | **DENY** cross-tenant |
| 12 | An sends `isOwner=true` to self-revoke D-17 | **DENY**, no binding |
| 13 | Client sends `activeOwnerCount=2` in body | Ignore client value |
| 14 | Client sends `approved=true` instead of server approval | Does not produce Permit |
| 15 | Target owner is disabled; authorized admin requests revoke | May ALLOW; target need not be active |
| 16 | Admin actor is disabled; holds old approval | **DENY**, actor must be active |
| 17 | Revoke Lan's D-17 owner while Lan's editor remains active | Owner-derived share lost; editor-derived update may remain |
| 18 | Direct owner revoked while Lan retains group owner | Evaluate group path, do not assume zero access |
| 19 | Lan revoked on D-17, then tries `document.share` | **DENY** without another basis |
| 20 | Old owner calls `document.update` via GraphQL | Re-evaluate effective permissions |
| 21 | Old owner calls `attachment.download` | Do not issue URL from revoked owner relation |
| 22 | Export job queued pre-revoke runs post-revoke | Obey execution-time permission policy |
| 23 | Cache holds `owner=true` from pre-revoke | Must not Permit past consistency allowance |
| 24 | Stale token contains owner claim | Reject stale claim for sensitive actions |
| 25 | Concurrent requests revoke Lan and Binh on D-17 | Active D-17 must never reach 0 owners |
| 26 | Owner transfer and revoke race on same document | Atomic outcome, consistent version |
| 27 | Revoke update returns `affectedRows=0` | No false `"COMMITTED"` event |
| 28 | Audit insert fails inside transaction | Roll back binding, never report success |
| 29 | Outbox insert fails | Roll back if outbox is mandatory |
| 30 | Outbox consumer redelivers same event | Idempotent downstream, no invalid edges |
| 31 | Graph store times out after DB commit | Do not report effective revocation until contract met |
| 32 | Before graph syncs, PEP receives stale decision | Revocation fence blocks invalid Permit |
| 33 | Retry same idempotency key post-commit | Do not duplicate mutations or success evidence |
| 34 | Replay consumed approval on new binding revision | **DENY**, no unauthorized reuse |
| 35 | Batch revoke last two owners of D-17 | Block if policy forbids orphans |
| 36 | Offboarding Lan while IdP retains group-owner mapping | Do not assume local revoke suffices |
| 37 | Archive D-18 before revoking | Outcome follows unowned policy and trusted commit state |
| 38 | Missing/wrong RLS/tenant scope when querying binding | Never touch another tenant's relations |
| 39 | Soft-deleted resource receives normal revoke request | Decide per lifecycle policy; never fail open/public |
| 40 | PDP/DB membership unavailable | **Fail closed**, refuse operation |
| 41 | Former owner retains explicit viewer grant | `document.read` may persist, verify separately |
| 42 | No approval, actor sets `self=true` in payload | Self-revoke determined server-side via `actorId == binding.subjectId` |
| 43 | Owned documents list/search API post-revoke | Must stop listing via revoked owner relation |
| 44 | Admin A queries tenant B audit logs | DENY per audit read permissions |
| 45 | Revoke committed yet UI shows old owner | Refresh UI/cached views; APIs never rely on UI |
| 46 | Legacy endpoint uses `createdBy` to grant rights | Regression test catches and closes bypass |

### Pseudocode tests for transactions and post-revoke permissions

```ts
test("must not revoke last owner of an active document", async () => {
  const response = await api.post(
    "/tenants/A/projects/P-10/documents/D-18/owners/user-lan/revoke",
  ).asUser("user-lan").withBody({ reasonCode: "HANDOVER" });

  expect(response.status).toBe(403);
  expect(await owners.isActive("A", "D-18", "user-lan"))
    .toBe(true);
});

test("revoking owner does not remove independent editor grant", async () => {
  await revokeOwnerAsApprovedAdmin("A", "D-17", "user-lan");

  expect(await owners.isActive("A", "D-17", "user-lan"))
    .toBe(false);
  expect(await grants.hasEditor("A", "D-17", "user-lan"))
    .toBe(true);
  expect(await permissions.can("user-lan", "document.share", "D-17"))
    .toBe(false);
});

test("mandatory audit failure prevents committing revoke", async () => {
  auditRepository.failNextInsert();
  const before = await owners.snapshot("A", "D-17", "user-lan");

  const response = await revokeOwnerAsApprovedAdmin(
    "A", "D-17", "user-lan",
  );

  expect(response.status).not.toBe(200);
  expect(await owners.snapshot("A", "D-17", "user-lan"))
    .toEqual(before);
});

test("concurrent revokes cannot remove the last owner", async () => {
  const results = await Promise.all([
    revokeOwnerAsApprovedAdmin("A", "D-17", "user-lan"),
    revokeOwnerAsApprovedAdmin("A", "D-17", "user-binh"),
  ]);

  expect(await owners.countActive("A", "D-17")).toBeGreaterThanOrEqual(1);
  expect(results.filter((r) => r.status === 200).length).toBeLessThanOrEqual(1);
});
```

This is **testing pseudocode**: helpers, endpoints, and status semantics must match the real product. Concurrency tests must hit real database transactions rather than mocking count functions. If a Deny test still logs an audit record for the **denied attempt**, that is valid; what must be absent is any **false successful relation/audit mutation**.

## 18. Case study

A project file management product enforces:

- Tenants A and B are isolated.
- Every `active` file must have at least one owner.
- Owners hold `file.read`, `file.update` on `draft`, and `file.share` unless classification is `restricted`.
- Editors hold separate `file.read` and `file.update`; cannot revoke other owners.
- Self-removal of ownership is allowed while another owner remains.
- `ownership_admin` of the exact project may revoke another owner after independent approval bound to binding and version.
- `archived` files may have zero owners.
- Revocations must take effect before subsequent sensitive actions per contract; mandatory audit shares the transaction.

Fixture:

| Subject / Object | State |
| --- | --- |
| An | Owner and editor of F-10, tenant A/P-1 |
| Binh | Co-owner of F-10, tenant A/P-1 |
| Mai | Ownership admin, tenant A/P-1 |
| Chi | Sole owner of active F-20, tenant A/P-1 |
| Dung | Owner of F-30, tenant B/P-2 |
| F-10 | Active, draft, internal, owners An+Binh |
| F-20 | Active, draft, internal, owner Chi |
| F-30 | Active, draft, restricted, tenant B |
| F-40 | Archived, owner An, tenant A/P-1 |

**Analyze:**

| Scenario | Suggested outcome |
| --- | --- |
| An self-revokes F-10 owner | **ALLOW** since Binh remains and other rules hold |
| Post-revoke, An attempts `file.share` on F-10 | **DENY** if owner was the sole source of share rights |
| Post-revoke, An attempts `file.update` on F-10 | May **ALLOW** since An remains editor, if policy/state allow |
| Chi self-revokes F-20 owner | **DENY** because active F-20 has only one owner |
| Mai revokes Chi's F-20 owner with valid approval | **DENY** if it creates a policy-forbidden orphan; must transfer |
| Mai revokes Binh's F-10 owner with wrong-version approval | **DENY/conflict** |
| Mai revokes Dung's F-30 in tenant B | **DENY**, does not manage tenant B |
| An requests removing owner on archived F-40 | May **ALLOW** under archived-unowned policy |
| An's worker already queued export before revoke | Must verify execution-time validity/permitted delegation |
| DB revoke commits yet graph still returns old owner | Needs fence or consistency check before declaring complete |
| An and Binh both self-revoke in concurrent requests | Prevent active F-10 from hitting 0 owners post-commit |
| Admin tries `PATCH /files/F-10` to change `ownerId` | **Must not** treat generic update as revoke/transfer |

**Open question:** Why can an organization not rely on a single "revoke An's ownership" command to guarantee An is barred from all data related to F-10?

**Hint:** Ownership is only **one permission source**. An may retain editor/direct grants, group-derived permissions, in-flight tasks, old tokens, or issued URLs. Distinguish "losing owner rights" from "losing all access", enumerate every permission source, and enforce at every PEP before declaring complete cutoff.

## Key takeaways

**Ownership revoke** is the **controlled revocation of an active owner relationship**, not merely clearing an `ownerId` column, deleting the resource, or automatically stripping all grants. The server must authenticate the actor, evaluate `document.owner.revoke` on the **exact binding/resource/tenant**, verify self vs. admin revocation, approvals, and last-owner invariants, then update **atomically** with audit/outbox, anti-race, and idempotency guards. Post-revocation, recompute **effective permissions** across RBAC, ReBAC, ACL, ABAC, memberships, and inheritance; govern caches, tokens, workers, signed URLs, and graph sync under a clear effectiveness contract. Whenever permission facts are missing, conflicts occur, or PDP/DB fails, **deny by default / fail closed**, never letting errors or stale data produce a Permit.
