# Owner transfer: safely transferring resource ownership

Document **D-101** in tenant **T-ALPHA** is currently managed by An. When An moves to another department, Binh is assigned to take over the document and become the new owner. If the API merely accepts **newOwnerId=U-29** and updates the **owner_user_id** column, multiple issues can arise: An lacks authority to transfer, Binh does not belong to the tenant, another user assigns themselves as owner, An's permissions are not revoked, or a write occurs after the owner has already changed.

**Owner transfer** is the operation of changing the subject or entity recognized by the system as the **owner of a resource**. In authorization, this is not a routine field edit: it alters a **relationship that can be used to grant permissions**. Therefore, the system must thoroughly verify **who may propose**, **who must approve/accept**, **who may become owner**, **which tenant owns the resource**, **which policies apply**, and **which permissions change afterward**.

This lesson belongs to the **Ownership** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects owner transfer with the **subject – action – resource – context** authorization model, distinguishing AuthN from AuthZ, scoped RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policies, auditing, and access-control vulnerability testing.

## 1. Learning objectives

After this lesson, you can:

1. Define owner, ownership relation, and owner transfer; distinguish owner from creator, tenant, and administrator.
2. Distinguish **intra-tenant owner transfer**, **cross-tenant resource migration**, **temporary delegation**, and **role changes**.
3. Define the actors: requester, current owner, recipient, approver, and executing service.
4. Design permissions and guardrails for the **document:transfer_owner** action without assuming an owner has all permissions.
5. Specify when recipient acceptance is required, when independent approval is required, and how to handle deactivated owners.
6. Build a secure workflow with versioning, expiry, tenant membership, transactional updates, and audit/outbox.
7. Prevent self-takeover of ownership, IDOR/BOLA, mass assignment, TOCTOU, stale caches, and cross-tenant owner transfers.
8. Evaluate the impact on read/write/ACL/sharing permissions of old and new owners, along with parent–child relationships.
9. Create a test matrix covering direct APIs, concurrency, rollbacks, revocations, jobs, GraphQL, and administrative scenarios.

## 2. What is an owner?

An **owner** is a subject or entity bound by the system to a resource through an **ownership relation with security/business semantics**. In SaaS, a document may have **ownerUserId**, a project **ownerTeamId**, a tenant **billingOwner**, and a service **technicalOwner**. These owner types are **not identical** and permissions should not be inferred across them.

Example:

~~~text
Document:
  id: D-101
  tenantId: T-ALPHA
  ownerUserId: U-17
  createdBy: U-34
  status: draft
  version: 7
~~~

- **ownerUserId=U-17**: An is currently responsible under the document ownership policy.
- **createdBy=U-34**: The user who created the record; historical metadata usually does not change during owner transfer.
- **tenantId=T-ALPHA**: The organization owning/isolating the resource; must not change merely because the owner changed.
- **status/version**: Attributes used to verify transfer eligibility and protect against concurrent updates.

### 2.1. Owner is not creator

Creator describes **who created** the resource; owner describes **who is currently responsible or holds permissions derived from the owner relation**. During an owner transfer, normally only the **owner relation** changes; creator history and audit logs are not rewritten.

If policy prohibits self-approving documents or invoices one created, transferring ownership **must not erase creator history to bypass separation of duties (SoD)**.

### 2.2. Owner is not tenant

A document in T-ALPHA is transferred from An to Binh, both members of T-ALPHA. The document's tenant **remains T-ALPHA**. Changing **resource.tenantId** to T-BETA is a **migration/ownership-across-tenants** operation with different conditions, foreign keys, retention, keys, and policies; it is not a simple owner transfer.

### 2.3. Owner is not automatically SuperAdmin

A system may let an owner edit the title or propose shares, while forbidding changing classification, deleting audit logs, exporting all data, editing global policies, or arbitrarily transferring ownership. Owner-based permissions are **defined by policy**, not unlimited default privileges.

A **TenantAdmin** role likewise only has permissions within its tenant and for policy-granted actions, rather than arbitrarily transferring ownership of any object or across any tenant.

## 3. Running example: two tenants and a document

Sample hypothetical data:

| Resource | Tenant | Owner | Creator | Project | Status | Version |
|---|---|---|---|---|---|---:|
| D-101 | T-ALPHA | U-17 (An) | U-34 | P-10 | draft | 7 |
| D-102 | T-ALPHA | U-29 (Binh) | U-29 | P-20 | approved | 3 |
| D-201 | T-BETA | U-70 (Dung) | U-70 | P-90 | draft | 12 |

Principals:

| User | Role/relation | Scope |
|---|---|---|
| U-17 (An) | DocumentOwner; transfer-own permission per policy | T-ALPHA/P-10 |
| U-29 (Binh) | ProjectMember, eligible to receive ownership | T-ALPHA/P-10 |
| U-34 (Chi) | TenantOwnershipManager with bounded approval | T-ALPHA |
| U-70 (Dung) | DocumentOwner | T-BETA |
| ownership-worker | Executes authorized transfers | Assigned jobs and verified tenant |

A request for **An to transfer D-101 to Binh** can receive Permit if both belong to the same tenant, Binh has an active membership, D-101 is in an eligible state, policy allows the owner to propose transfer, and Binh accepts per workflow.

A request for **An to transfer D-101 to Dung (T-BETA)** must be rejected in the intra-tenant transfer flow; it cannot be legitimized by submitting **tenantId=T-BETA**. If Chi manages ownership for T-ALPHA, she still does not become GlobalAdmin and may not use that permission to transfer D-201 in T-BETA.

### 3.1. Permissions before and after transfer

| Capability | Before transferring D-101 | After valid transfer |
|---|---|---|
| U-17 has owner-based permissions | Yes if policy allows | No longer via owner relation |
| U-29 has owner-based permissions | Not yet | Yes if roles/policies and other guardrails hold |
| U-17 retains other permissions via share/project? | Possibly | May still hold via independent grants |
| createdBy | U-34 | Remains U-34 |
| tenantId | T-ALPHA | Remains T-ALPHA |
| resource version | 7 | Incremented via controlled update |
| audit trail | Previous history | Appended with transfer event |

**Do not equate losing owner status with losing all permissions.** If An remains a ProjectViewer or holds an explicit share, An may continue reading via that independent grant. Revoking all access requires corresponding policies and revocation actions.

## 4. Owner transfer is an action requiring its own permission

The owner transfer action should be modeled explicitly, for example:

~~~text
document:read
document:update
document:share
document:transfer_owner
document:transfer_owner:request
document:transfer_owner:accept
document:transfer_owner:approve
document:transfer_owner:cancel
~~~

Not every system needs every separate permission. However, **document:update** should not automatically imply **document:transfer_owner**, because changing the owner changes an authorization input.

### 4.1. Decision model

~~~text
Subject:
  actor U-17, authenticated, enabled
Action:
  document:transfer_owner:request
Resource:
  Document D-101, tenant T-ALPHA, owner U-17, status draft, version 7
Context:
  active tenant T-ALPHA,
  target owner U-29,
  policy version v13,
  purpose = responsibility_handover,
  request timestamp,
  approval/consent state
Decision:
  Permit | Deny | Indeterminate
~~~

**newOwnerId** is not just a standalone resource; it is the **target subject of the new relationship**. The policy must evaluate both the actor's authority and the **recipient's eligibility**. Checking only one side and ignoring the recipient risks creating inaccessible owners, wrong-tenant owners, or non-consenting owners.

### 4.2. Two layers of checks

1. **Function/action-level:** Is the caller allowed to request/accept/execute transfers?
2. **Object/relationship-level:** Does the caller have authority over the specific D-101 and target U-29 within the tenant/scope and current state?

If an API merely checks that the user holds an Editor role somewhere without evaluating resource scope, it becomes vulnerable to both BFLA and BOLA.

## 5. Who is allowed to transfer owner?

A system must specify actors by **business semantics**, not just role names.

| Actor | Possible authority | Typical constraints needed |
|---|---|---|
| Current owner | Propose transfer of owned resource | Requires transfer-own permission, matching tenant, state, eligible recipient |
| Recipient (new owner) | Accept/reject offer | Only for transfers explicitly addressed to them |
| TenantOwnershipManager | Assist transfers when owner departs | Tenant scope, reason, approval, cannot bypass policies |
| Independent approver | Approve high-risk transfers | Cannot self-approve under SoD if policy forbids |
| System/workflow worker | Execute approved requests | Job identity, expiry, version, and scope |
| Global operator (if any) | Assist under dedicated break-glass workflow | Short-lived privilege, audit, explicit purpose, minimal scope |

**An owner who has lost tenant membership** may no longer be allowed to self-transfer. The system should provide a controlled **admin recovery workflow**, rather than skipping membership checks for all requests.

### 5.1. Why must the recipient be eligible?

A recipient might:

- Not belong to the tenant or be suspended.
- Have membership, yet not belong to the project containing the resource.
- Lack sufficient clearance to take responsibility for a confidential document.
- Be a service account disallowed from owning that resource type.
- Hold a role that conflicts with current duties.
- Not accept retention, approval, or SLA obligations.

Therefore, verify **recipient membership, status, principal type, scope, and resource policies**, rather than only checking that `userId` exists.

### 5.2. Not every case requires consent

Some workflows let an owner immediately transfer internal documents. Sensitive resources, privileged roles, tenant/account ownership, or legal accountability may require **recipient acceptance** and **dual approval**.

The required steps depend on product requirements; define the flow explicitly rather than assuming every transfer is immediate or follows the exact same approval pattern.

## 6. Owner transfer vs. Delegation, Share, and Tenant migration

| Action | What changes? | Old owner's permissions | Tenant |
|---|---|---|---|
| **Owner transfer** | Owner relation of resource | Loses owner-derived permissions after commit | Usually unchanged |
| **Share/ACL grant** | Adds reader/writer | Owner unchanged | Unchanged except controlled cross-tenant sharing |
| **Delegation** | Delegates certain actions for a limited time | Owner unchanged | Scoped to delegation |
| **Role assignment** | Grants role/permission to principal | Resource owner unchanged | Scoped assignment |
| **Team ownership change** | Object's team owner changes | Depends on team membership policy | Usually unchanged |
| **Tenant migration** | Resource changes owning organization | Requires full mapping and permission handling | **Changes tenant**, separate workflow |
| **Delete ownership** | Removes owner without replacement | May orphan resource | Requires orphan/retention policy |

**Do not use transfer to solve problems that only require sharing.** If a newcomer needs to co-edit while An remains accountable, share/collaborator access is usually more appropriate. If An is away for a week, a time-bounded delegation may be needed instead of permanent ownership transfer.

### 6.1. Owner vs. legal/controller ownership

An application may have an operational owner, an approval owner, and a legal data controller under contract. These are distinct relationships. **Changing `document.owner_user_id` does not transfer legal data ownership between enterprises** unless a corresponding workflow is defined.

## 7. Policy for intra-tenant owner transfer

An illustrative policy, **not standard DSL for every engine**:

~~~text
PERMIT document:transfer_owner IF
  actor.authenticated == true
  AND actor.enabled == true
  AND verifiedTenantId == document.tenantId
  AND actor has active membership in document.tenantId
  AND actor has transfer permission scoped to document
  AND (
    actor.id == document.ownerId
    OR actor has tenant:ownership:manage in document.tenantId
  )
  AND target.id != document.ownerId
  AND target is active member of document.tenantId
  AND target eligible for document.projectId/classification
  AND document.status is transferable
  AND document.legalHold does not forbid transfer
  AND required recipient consent/approval has been satisfied
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

The condition **actor.id == document.ownerId** only lets **the owner be evaluated in that policy branch**; it does not replace the permission requirement. If a public API allows any owner to transfer any resource they own, document clearly that this policy was intentionally reviewed.

### 7.1. Source of truth

- **actor.id** from authenticated session/token.
- **verifiedTenantId** from server-verified tenant context.
- **document.tenantId/ownerId/status/version** from trusted database or resource service.
- **target.id, active membership, eligibility** from IAM/membership/project policies.
- **approval/consent** from verified records, never from caller-sent body booleans.
- **policy version/effect** from the actual PDP in force.

Never trust **currentOwnerId**, **tenantId**, **isApproved**, or **force** fields asserted by the client as truth.

### 7.2. Explicit Deny and missing values

If a resource is locked or under a legal hold forbidding transfer, a TenantAdmin role must not override that guardrail simply because the role name sounds broad. If the PIP cannot fetch the recipient's membership, the result is **no trustworthy Permit**; never assume "unknown denial means allow".

## 8. Two workflow models: direct and acceptance-based

### 8.1. Direct transfer

A simple flow suitable when permissions and conditions are already satisfied:

1. Actor sends transfer target request.
2. Server performs AuthN and verifies tenant, resource, and actor permissions.
3. Server verifies recipient eligibility.
4. Check state, version, SoD, and guardrails.
5. Transaction updates owner, version, and audit/outbox.
6. Return result, invalidate cache, and publish post-commit event.

Use direct transfer when business rules permit **transfer without consent**. Never expose a direct route as a shortcut for resources requiring recipient acceptance.

### 8.2. Transfer requiring recipient acceptance

When consent is required, submitting a request only creates a **transfer intent** without changing the owner yet.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Owner requests transfer
    Pending --> Accepted: Recipient accepts
    Pending --> Rejected: Recipient rejects
    Pending --> Cancelled: Authorized caller cancels
    Pending --> Expired: Expired
    Accepted --> PendingApproval: If policy requires approval
    Accepted --> Committed: If no approval needed, re-authorize + commit
    PendingApproval --> Committed: Valid approver, re-authorize + commit
    PendingApproval --> Rejected: Approval rejected
    Committed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
~~~

The diagram is an illustrative model; a system may have separate **approved** or **executing** states. What matters is that **Pending grants no owner permissions** and **Committed occurs only after a successful update**.

### 8.3. Why re-authorize upon Accept?

Between request creation and recipient acceptance, the following can happen:

- An loses transfer permission.
- Binh leaves the tenant or project.
- D-101 changes owner due to another request.
- D-101 becomes locked/archived.
- Policy changes to require additional approval.
- The intent expires or is cancelled.

Therefore, **acceptance is not permanent proof that the transfer remains valid**. Immediately before commit, re-evaluate policy and appropriate version/freshness. An old token or decision may no longer be valid.

### 8.4. Recipients cannot "accept on behalf of others"

The accept API must verify **recipient principal == intent.toOwnerId**, barring an explicit authorized delegation mechanism. Never trust **recipientId** in the body claiming "I am the recipient" if AuthN differs.

## 9. Permission matrix for workflow actions

| Step | Action | Valid actor | Related resource |
|---|---|---|---|
| Request | document:transfer_owner:request | Owner or authorized manager | Document and target user |
| View pending | document:transfer_owner:read_request | Parties permitted by policy | TransferIntent |
| Accept | document:transfer_owner:accept | Recipient or authorized delegate | Addressed TransferIntent |
| Reject | document:transfer_owner:reject | Recipient or eligible approver | TransferIntent |
| Cancel | document:transfer_owner:cancel | Requester/owner/manager per policy | Pending intent |
| Approve | document:transfer_owner:approve | Scoped independent approver | TransferIntent and Document |
| Commit | document:transfer_owner:execute | Controlled worker/service | Document and Intent |
| Audit review | audit:ownership:read | Auditor with dedicated permission | Scoped AuditEvent |

The **TransferIntent** resource also requires object-level authorization. One person may be allowed to view D-101 without being allowed to view the recipient or sensitive transfer reason, and vice versa.

### 9.1. SoD for sensitive transfers

If policy requires independent approval, an actor must not request, accept, and approve the same transaction simply by activating different roles. Check **identity and relationship to the intent**, not only role names.

### 9.2. Non-existent recipient case

If `recipientId` does not exist, belongs outside the tenant, or is suspended, the server should reject the request before altering ownership. Public responses can return a generic **RECIPIENT_NOT_ELIGIBLE** error to avoid enumerating users in other tenants.

## 10. Security flow from request to update

~~~mermaid
sequenceDiagram
    participant A as Actor / Client
    participant API as API / PEP
    participant DB as Resource DB
    participant IAM as Membership PIP
    participant PDP as PDP / Policy
    participant O as Audit Outbox

    A->>API: POST transfer D-101 to U-29
    API->>API: Authenticate, resolve verified tenant
    API->>DB: Load D-101 + owner + version
    DB-->>API: owner U-17, tenant T-ALPHA, v7
    API->>IAM: Check actor/recipient membership + eligibility
    IAM-->>API: Verified scoped attributes
    API->>PDP: Check transfer_owner on D-101 to U-29
    PDP-->>API: Permit or Deny/Indeterminate
    alt Permit and required consents satisfied
        API->>DB: Transaction + conditional owner/version update
        DB->>O: Append audit/outbox in same transaction
        DB-->>API: Committed / Conflict
        API-->>A: Transfer result
    else Not Permit
        API-->>A: Denied or unavailable, no owner mutation
    end
~~~

The server-side **PEP** ensures no writes occur before a Permit. The **PDP** evaluates policies, the **PIP** provides membership/owner/status/relationships, and the **PAP** manages policy versions. A single application can house all four responsibilities; component names matter less than **never bypassing the checkpoint**.

### 10.1. Only change owner when all conditions are met

Owner changes must not occur at the **request** step if the workflow requires acceptance. Pending intents must be stored as separate objects without granting owner-derived permissions to the recipient before commit.

### 10.2. Post-commit events

A **DocumentOwnershipTransferred** event can be emitted via a transactional outbox after commit. Consumers update caches, search indexes, and notifications; duplicate events must be handled idempotently. Never emit a "transfer succeeded" event before database commit, letting downstream systems grant permissions for an unpersisted change.

## 11. SQL data model for owner transfer

An illustrative PostgreSQL schema (audit/outbox tables omitted at conceptual level below):

~~~sql
CREATE TABLE tenants (
  id uuid PRIMARY KEY,
  status text NOT NULL
    CHECK (status IN ('active', 'suspended', 'deleted'))
);

CREATE TABLE tenant_memberships (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  user_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  membership_version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  created_by_user_id uuid NOT NULL,
  project_id uuid NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, owner_user_id)
    REFERENCES tenant_memberships (tenant_id, user_id)
);

CREATE TABLE ownership_transfer_requests (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  document_id uuid NOT NULL,
  from_owner_user_id uuid NOT NULL,
  to_owner_user_id uuid NOT NULL,
  requested_by_user_id uuid NOT NULL,
  status text NOT NULL
    CHECK (status IN (
      'pending', 'accepted', 'pending_approval',
      'rejected', 'cancelled', 'expired', 'committed'
    )),
  expected_document_version bigint NOT NULL,
  expires_at timestamptz NOT NULL,
  requested_at timestamptz NOT NULL DEFAULT now(),
  accepted_at timestamptz,
  approved_by_user_id uuid,
  committed_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents (tenant_id, id),
  FOREIGN KEY (tenant_id, to_owner_user_id)
    REFERENCES tenant_memberships (tenant_id, user_id)
);
~~~

### 11.1. Why do foreign keys include tenant_id?

A recipient U-70 who only holds membership in T-BETA cannot become owner of a T-ALPHA document if the system enforces the **(tenant_id, user_id)** pair. Composite FKs help prevent cross-tenant data linking; they still **do not prove `membership.active=true`**, check clearance/SoD, or enforce permissions.

### 11.2. CreatedBy must not be altered with owner

The **created_by_user_id** column records object creation, distinct from **owner_user_id**. Do not update both simultaneously just because the owner changed. If an old user must be erased under personal data policies, handle history/anonymization through a dedicated workflow rather than falsifying audit history.

### 11.3. Why store expected_document_version?

An intent is created when D-101 is at version 7. If the owner or status changes before acceptance, the version may no longer match. Policy may require users to resubmit or revalidate for non-conflicting changes. **Never silently accept an intent based on an outdated owner.**

### 11.4. Constraining a single Pending transfer

You can allow only one pending intent at a time per document, or allow multiple intents with only one committable. To restrict to one pending intent, use a unique index/transaction on **(tenant_id, document_id)** and valid statuses, paired with expiry/cancellation handling. Even with multiple pending intents, commit-time owner/version checks must guarantee **only one valid transfer succeeds**.

### 11.5. Preventing orphaned owners

A document whose `ownerUserId` points to a permanently deleted user can become unmanageable. Implement an offboarding policy: transfer ownership to a valid principal/team before deletion, or provide an authorized, audited recovery workflow. Never treat a null owner as Permit by default for all actions.

## 12. Transaction: atomic owner update and audit

For **direct transfer** in the same database, a transaction outline:

~~~sql
BEGIN;

-- A. Transaction already has authenticated actor and authorized tenant
--    from the service; never trust client-asserted tenant_id.
SELECT id, owner_user_id, status, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
FOR UPDATE;

-- B. Verify actor role/permission, recipient tenant membership,
--    project eligibility, status, and legal hold.
--    If policy requires consent/approval, verify completed intent.
--    If Deny/Indeterminate -> ROLLBACK, no UPDATE.

SELECT user_id, active, membership_version
FROM tenant_memberships
WHERE tenant_id = :verified_tenant_id
  AND user_id = :new_owner_user_id
FOR SHARE;

-- C. Update only if checked owner/version still match.
UPDATE documents
SET owner_user_id = :new_owner_user_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_user_id = :expected_old_owner_user_id
  AND version = :expected_version
  AND status = 'draft'
RETURNING tenant_id, id, owner_user_id, version;

-- D. Only when exact 1 row is updated and policy remains valid:
--    INSERT ownership audit event and outbox event in the SAME transaction.
--    If 0 rows or audit/outbox fails: ROLLBACK.
--    COMMIT/ROLLBACK must be coordinated by transaction code.

COMMIT;
~~~

This is a **sequence outline**, not runnable standalone SQL because policy checks and rollback conditions live in the service/transaction layer. **`status='draft'`** is an illustrative policy; production uses approved conditions. If a resource spans multiple tables with linked updates, define all changes that must stay synchronized.

### 12.1. Why check the updated row count?

If **UPDATE** returns 0 rows, the owner may have changed, version incremented, document locked, or ID out of scope. The API **must not report success** and must not record an "owner transferred" audit entry when no row changed. Consider 404/409 responses based on information-disclosure risk and API contract.

### 12.2. Locking the document does not lock membership in an external IAM

A row lock on the document protects against concurrent document updates in that database. If IAM or membership lives in another service, recipient revocation can occur between check and commit without the document lock blocking it. You need a **freshness/consistency contract**, version fencing, shared transaction if feasible, or near-write recheck, especially for sensitive actions.

### 12.3. Lock ordering and deadlocks

If a transfer touches multiple objects/tables, acquire locks in a deterministic order, keep transactions short, set timeouts, and design deadlock retries. Avoid remote network calls while holding multiple row locks if possible, without skipping reauthorization. Optimal trade-offs depend on architecture and threat model.

## 13. TypeScript/Express: direct transfer with guardrails

The following illustrative example applies when the product **allows direct owner transfer** by an authorized actor. If business rules require recipient acceptance, this endpoint can only be used inside workflows where acceptance is already satisfied, or must be replaced by the intent flow.

Assumptions:

- **requireAuthentication** establishes a trusted principal.
- **resolveAuthorizedTenantContext** verifies the actor's membership in the tenant.
- **db.transaction** provides row locking and rolls back on exception.
- **tx.memberships**, **tx.documents**, **tx.authorization** use trusted sources.
- **tx.auditOutbox** writes audit and event inside the same transaction.

~~~ts
type Principal = {
  id: string;
  enabled: boolean;
};

type TenantContext = {
  tenantId: string;
  principal: Principal;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  createdByUserId: string;
  projectId: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

type TransferResult =
  | { kind: "success"; documentId: string; newOwnerId: string }
  | { kind: "not_found" }
  | { kind: "denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseTransferInput(body: unknown):
  { newOwnerId: string; expectedVersion: number } | null {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) return null;

  const b = body as Record<string, unknown>;
  const keys = Object.keys(b);
  if (keys.length !== 2 ||
      !keys.includes("newOwnerId") ||
      !keys.includes("expectedVersion")) return null;
  if (typeof b.newOwnerId !== "string" ||
      !/^U-[0-9]+$/.test(b.newOwnerId)) return null;
  if (typeof b.expectedVersion !== "number" ||
      !Number.isSafeInteger(b.expectedVersion) ||
      b.expectedVersion < 1) return null;

  return {
    newOwnerId: b.newOwnerId,
    expectedVersion: b.expectedVersion
  };
}

app.post(
  "/api/tenants/:tenantKey/documents/:id/transfer-owner",
  requireAuthentication,
  async (req, res) => {
    const input = parseTransferInput(req.body);
    if (!input) {
      return res.status(422).json({ code: "INVALID_TRANSFER_INPUT" });
    }

    const actor = req.principal as Principal;
    let ctx: TenantContext;
    try {
      ctx = await resolveAuthorizedTenantContext(
        actor, req.params.tenantKey
      );
    } catch {
      return res.status(503).json({ code: "TENANT_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    let result: TransferResult;
    try {
      result = await db.transaction(async (tx): Promise<TransferResult> => {
        const document: DocumentMeta | null =
          await tx.documents.lockByIdWithinTenant({
            id: req.params.id,
            tenantId: ctx.tenantId
          });
        if (!document) return { kind: "not_found" };

        if (document.version !== input.expectedVersion) {
          return { kind: "conflict" };
        }
        if (document.ownerUserId === input.newOwnerId) {
          return { kind: "conflict" };
        }

        const recipient = await tx.memberships.getForUpdate({
          userId: input.newOwnerId,
          tenantId: ctx.tenantId
        });
        if (!recipient || !recipient.active) {
          return { kind: "denied" };
        }

        const decision = await tx.authorization.decide({
          subject: actor,
          action: "document:transfer_owner",
          resource: document,
          context: {
            tenantId: ctx.tenantId,
            recipientUserId: input.newOwnerId,
            recipientMembershipVersion: recipient.version
          }
        });
        if (decision.effect === "Deny") return { kind: "denied" };
        if (decision.effect !== "Permit") {
          return { kind: "unavailable" };
        }

        // Internal precondition: same tenant, old owner, and version must match.
        const changed = await tx.documents.updateOwnerIfCurrent({
          tenantId: ctx.tenantId,
          id: document.id,
          expectedOwnerId: document.ownerUserId,
          expectedVersion: document.version,
          newOwnerId: input.newOwnerId,
          requiredStatus: "draft"
        });
        if (changed !== 1) {
          throw new Error("CONCURRENT_OWNER_CHANGE");
        }

        await tx.auditOutbox.recordOwnershipTransfer({
          tenantId: ctx.tenantId,
          documentId: document.id,
          oldOwnerId: document.ownerUserId,
          newOwnerId: input.newOwnerId,
          actorId: actor.id,
          policyVersion: decision.policyVersion
        });

        return {
          kind: "success",
          documentId: document.id,
          newOwnerId: input.newOwnerId
        };
      });
    } catch {
      // Transaction must roll back if update/audit/outbox errors.
      return res.status(503).json({ code: "TRANSFER_NOT_COMPLETED" });
    }

    if (result.kind === "not_found") return res.sendStatus(404);
    if (result.kind === "denied") return res.sendStatus(403);
    if (result.kind === "conflict") {
      return res.status(409).json({ code: "OWNER_OR_VERSION_CHANGED" });
    }
    if (result.kind !== "success") {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }
    return res.status(200).json({
      documentId: result.documentId,
      newOwnerId: result.newOwnerId
    });
  }
);
~~~

**This is pedagogical code**, not a production drop-in. In real implementations, **resolveAuthorizedTenantContext** needs typed outcomes rather than treating every exception as unavailable; **tx.authorization.decide** must evaluate scoped RBAC, ABAC, actor permission, project eligibility, status, legal hold, required consent/approval, explicit Denies, and freshness. The membership service must ensure meaningful versioning; **getForUpdate** only locks data if memberships live in the same database/transaction.

**requiredStatus=draft** is an illustrative guardrail; do not assume approved documents can never transfer ownership in every system. For conflicts during UPDATE, return a typed error mapping to 409; the snippet intentionally simplifies error mapping to 503.

### 13.1. Do not accept oldOwnerId or tenantId from the body

`parseTransferInput` only accepts **newOwnerId** and **expectedVersion**. Old owner, tenant, and document state come from server sources. If a client also sends **oldOwnerId**, **tenantId**, **isApproved**, or **force**, this example rejects the payload.

### 13.2. Audit must record old owner from the locked record

Never record old owner from a client-provided value. If an actor sends `oldOwnerId=U-17` while the real owner is already `U-29`, the audit log becomes misleading. Record from resource metadata inside the same transaction.

### 13.3. Transfer success does not mean all permissions are open

After the owner changes, the recipient still needs tenant membership, appropriate roles/permissions, and policy-compliant resource state to perform actions. Ownership transfer must never be used to bypass classification or anti-self-approval rules.

## 14. Acceptance workflow: verifying intent and committing

When policy mandates recipient consent, the API should create a **transfer request** rather than changing owner immediately:

~~~http
POST /api/tenants/T-ALPHA/documents/D-101/ownership-transfer-requests
Content-Type: application/json
Authorization: Bearer <TEST_TOKEN_U17>

{
  "toOwnerUserId": "U-29",
  "expectedDocumentVersion": 7
}
~~~

After the request policy returns Permit, the server stores the intent:

~~~json
{
  "transferId": "OT-701",
  "documentId": "D-101",
  "tenantId": "T-ALPHA",
  "fromOwnerUserId": "U-17",
  "toOwnerUserId": "U-29",
  "status": "pending",
  "expectedDocumentVersion": 7,
  "expiresAt": "2026-12-01T12:00:00Z"
}
~~~

These IDs and timestamps are **illustrative data**, not requirements from a real system.

### 14.1. Accept does not re-accept resource state from the client

~~~http
POST /api/tenants/T-ALPHA/ownership-transfers/OT-701/accept
Authorization: Bearer <TEST_TOKEN_U29>
~~~

The server must fetch the stored intent, verify **U-29 is indeed the recipient**, matching tenant and version, intent not expired/cancelled, and actor/target remain eligible. If approval is required, accept transitions to **pending_approval** without changing the owner yet.

### 14.2. Approve with SoD conditions

When an approver signs off, the system checks scope and independence rules. A policy may forbid the requester or recipient from self-approving. If the approver no longer holds the role or has left the tenant, do not Permit even if the intent was created while they still had authority.

### 14.3. Commit intent once

Once acceptance/approval are satisfied, execute a transaction:

1. Lock the intent and document within the tenant.
2. Verify the intent is still in a ready state.
3. Verify **document.ownerId == intent.fromOwnerUserId** and matching version.
4. Recheck membership, resource policy, and target eligibility.
5. Update owner via CAS/conditional update.
6. Mark intent **committed**; write audit/outbox in the same transaction.
7. On any error, roll back completely; never leave intent committed while owner remains unchanged.

Calling a committed intent again must be handled idempotently per contract, **without transferring the resource a second time**.

## 15. Transactions, TOCTOU, and concurrent transfers

**TOCTOU (time-of-check to time-of-use)** is the window between checking permissions/metadata and writing the change.

### 15.1. Two actors transferring the same document

Suppose D-101 starts with owner=U-17, version=7:

1. An requests transfer to Binh based on version 7.
2. A tenant manager concurrently requests transfer to Chi, also based on version 7.
3. One transaction updates first, incrementing version to 8.
4. The other transaction must detect the version/owner mismatch and **not overwrite**.

~~~mermaid
sequenceDiagram
    participant A as Transfer A: to U-29
    participant DB as Documents DB
    participant B as Transfer B: to U-34

    A->>DB: Read owner U-17, version 7
    B->>DB: Read owner U-17, version 7
    A->>DB: CAS owner U-17/v7 -> U-29/v8
    DB-->>A: 1 row updated
    B->>DB: CAS owner U-17/v7 -> U-34
    DB-->>B: 0 rows / conflict
~~~

A conditional version update prevents **lost updates** on the document. If membership/approval must also be guaranteed unchanged before commit, apply transactions/locks/versions on those sources as well.

### 15.2. Permission revoked between check and commit

If An's transfer permission is revoked while the request is in flight, the outcome depends on the **revocation consistency contract**. It may require reading the current policy version, rechecking at commit time, or using an expiring decision lease. Locking only the document does not freeze IAM in an external system.

### 15.3. Resource changes classification or status

If D-101 becomes confidential or locked before commit, the new state may forbid transfer. Recheck state at write time or use a version fence; never return success merely because policy returned Permit on the old status.

### 15.4. Retries and idempotency

A client may time out after the transaction commits. Retrying the same request **must not transfer the resource again**. You can use an idempotency key bound to actor, tenant, document, target, operation, and payload hash, store the result, set an expiration, and compare request identity.

Never reuse another user's key or a different payload to return an ownership transfer result; that can constitute BOLA on job history.

## 16. Post-transfer permissions: Owner-derived and Explicit ACL

Permission changes should be designed intentionally, not emerge accidentally from code.

### 16.1. Owner-derived permissions

If policy says "the current owner can update draft": after commit,

- Old owner no longer matches **subject.id == resource.ownerId**.
- New owner starts matching the owner condition, **provided** role permissions, tenant membership, and other guardrails are met.
- The API should Deny requests using stale owner caches per freshness/version rules.

An owner-based grant can be **computed dynamically** instead of writing a new ACL row. This reduces forgotten revocations, though cache invalidation is still needed if owner is cached.

### 16.2. Explicit shares and collaborators

After transfer, individually granted ACLs may:

1. Persist if policy treats them as independent of the owner.
2. Be revoked/re-evaluated if policy invalidates shares granted by the previous owner.
3. Require re-approval by the new owner under workflow rules.

There is no single rule for all products. If policy requires revoking shares, perform ACL and owner updates with appropriate consistency to avoid unintended access windows.

### 16.3. Old owner must not retain unlimited "owner permissions"

A common bug occurs when the transfer API succeeds yet a **document_owners_history** table or ACL cache continues giving An owner privileges. Historical owners should serve audit purposes only; if the subject still needs read access, grant it explicitly. Never fall back to **createdBy** after transfer when policy bases permissions on current owner.

### 16.4. Role-based permissions do not change automatically

Transferring ownership does not automatically assign Binh `TenantAdmin` or `ProjectEditor`. If business logic requires adding a role or membership, perform a separate authorized role-assignment workflow; never treat owner transfer as a privilege-escalation shortcut.

## 17. Owner transfer and tenant isolation

A simple payload:

~~~json
{
  "documentId": "D-101",
  "newOwnerId": "U-70",
  "tenantId": "T-BETA"
}
~~~

must be rejected by the intra-tenant transfer flow if U-70 only belongs to T-BETA. Required checks:

- **resource.tenantId == verifiedTenantId**.
- Actor holds transfer permission in that tenant.
- Recipient is a valid member of **resource.tenantId**.
- Project/classification/clearance relationships align.
- The API does not mutate **resource.tenantId** as a side effect.
- FKs/unique constraints and queries never join a tenant B recipient onto a tenant A resource.

### 17.1. Owners may belong to multiple tenants

U-29 may be a member of both T-ALPHA and T-BETA. That is fine; the owner relation must still bind to **D-101's tenant**. When U-29 owns D-101 in T-ALPHA, a Viewer role in T-BETA grants no permission to edit D-101.

### 17.2. Moving an entire resource to another tenant

If the actual requirement is migrating D-101 from T-ALPHA to T-BETA, use a dedicated **cross-tenant migration** workflow: authorization from the data owner, mapping of owner, project, sharing, child resources, storage keys, encryption, retention, search indexes, billing, auditing, and destination handling. Do not simply patch owner and tenantId in a regular PATCH.

### 17.3. TenantOwner transfer differs from document owner transfer

Transferring ownership of the **tenant itself**, billing account, or organizational administration alters administrative authority over many resources. It requires stronger permissions, approvals, and identity verification, protection against losing the last admin, recovery when principals lose access, and auditing. Never blindly reuse **document:transfer_owner** for tenant-level ownership.

## 18. Parent–child relationships, projects, folders, and files

A document may live inside a project/folder alongside comments, attachments, tasks, and exports. Does transferring a document's owner affect child objects?

| Related object | Design question |
|---|---|
| Project | Does the document remain in the current project? |
| Folder | Does the folder owner have management rights over the document? |
| Attachment | Do file download permissions follow the document owner or a separate attachment owner? |
| Comment | Do comment creators/owners change? |
| ACL/share | Do shares granted by the previous owner remain valid? |
| Task | Does task responsibility change with the document owner? |
| Search index | Are owner metadata and visibility synchronized? |
| Export job | Can files exported before transfer still be downloaded? |
| Notification | How are old/new owners notified without leaking data? |

### 18.1. Do not overwrite child createdBy fields

Transferring a document's owner does not mean someone else wrote its comments or uploaded its attachments. Preserve creator history; if children have independent owners, policy must specify whether ownership propagates or stays intact.

### 18.2. Permissions inherited from parent

If a document inherits read access from its project, transferring the owner does not necessarily alter project membership. Post-transfer, policy may still let project members read it. Distinguish **ownership-derived**, **project-derived**, and **explicit ACL** permissions.

### 18.3. Bulk transfers

A folder containing thousands of documents may require transferring all of them. That becomes a **batch function**: permission to invoke batch, per-document authorization, atomic/partial semantics, quotas, jobs, and idempotency. Never treat a folder-level Permit as automatic Permit for every contained file when files have differing owners, tenants, or classifications.

## 19. Owner transfer in GraphQL, internal APIs, and workers

REST is only one access path. If the product offers GraphQL:

~~~graphql
mutation {
  transferDocumentOwnership(
    input: {
      documentId: "D-101"
      newOwnerUserId: "U-29"
      expectedVersion: 7
    }
  ) {
    documentId
    newOwnerUserId
  }
}
~~~

The resolver must enforce the **same domain policy** as REST, not merely check whether the user can call the GraphQL endpoint. Inputs may use global node IDs, aliases, or nested mutations; all must verify tenant, object, action, and target.

### 19.1. Internal APIs are not automatically trusted business actors

Another service calling **POST /internal/documents/transfer-owner** with workload credentials does not imply it is allowed to transfer any document. Specify which workflows, tenant/job scopes, and requesting principals the service is authorized for, and verify their permissions.

### 19.2. Async transfer jobs

A job queued while An had permissions may execute after An leaves the tenant. The worker must:

- Verify job provenance and payload integrity.
- Resolve tenant from server records, not merely from a queue string.
- Check request status, consent/approval, and expiry.
- Re-authorize actor/delegation per contract before commit.
- Verify the document's current owner and version.
- Handle retries/idempotency; audit both actor and executing workload.
- Refuse to run if PDP/PIP is unavailable.

A pending job is not a permanently valid Permit decision.

### 19.3. Notifications and webhooks

After a successful transfer, the system may send notifications/webhooks. Payloads must be authorized per recipient and tenant; do not send confidential content to the former owner if their access has ended—send only the transfer notice. Event consumers must validate tenant/event versions and prevent out-of-order events from reverting permission caches to stale state.

## 20. Caches, search indexes, and effective permission changes

`ownerId` is commonly cached in PIPs, API gateways, DataLoaders, ORMs, Redis, search indexes, or CDNs. If a cache still holds `oldOwner=U-17` after `owner=U-29` commits, a request from An may still receive Permit based on the stale owner relation.

### 20.1. Invalidating owner-derived permissions

After commit, invalidate or version-fence:

- Resource metadata keyed by **(tenantId, resourceId)**.
- Decision caches keyed by **subject, action, resource, context, policyVersion**.
- Owner edges in the ACL/ReBAC graph.
- Search indexes and owner-based list filters.
- Response/SSR caches for affected principals.
- Queued jobs carrying old owner snapshots.

**Even a proper cache key is insufficient if entries outlive the permission revocation SLA.** Combine TTLs, event invalidation, monotonic versions, and reconciliation.

### 20.2. Owner version in policy

You can use **resource.version** or a dedicated **ownershipVersion** to bind policy decisions. A Permit issued for D-101 v7 must not be arbitrarily reused once ownership moves to v8. When systems have frequent non-ownership edits, a dedicated `ownershipVersion` avoids unnecessary invalidation—an architectural trade-off based on risk.

### 20.3. Last-known-good and fail closed

A PIP caching a previous owner is not an indefinitely trusted Permit source when the DB/source is unreachable. For sensitive actions, define policies on maximum attribute age and revocation latency. When owner/membership cannot be verified as required, **do not grant Permit**; return a temporary error rather than silently allowing.

### 20.4. Out-of-order events

An **OwnerChanged v8** event may arrive before **OwnerChanged v7** at a downstream consumer. Only update caches with newer versions; never let an older event revert ownership back to U-17.

## 21. HTTP statuses, messages, and preventing information disclosure

| Scenario | Suggested response | Invariant |
|---|---|---|
| Unauthenticated | 401 or appropriate challenge | No resource access |
| Actor lacks transfer permission | 403/404 per policy | Owner unchanged |
| Document ID in different tenant | Consistent 404 or 403 | Do not confirm out-of-scope data |
| Invalid recipient | Generic 403/422 per contract | Do not disclose membership in other tenants |
| Pending intent awaiting acceptance | 202/201 for intent, do not claim owner changed | `Resource.ownerId` unchanged |
| Expired/cancelled intent | 409/410 or appropriate error | Cannot commit stale intent |
| Version/owner changed | 409 Conflict | Do not overwrite concurrent transfer |
| PDP/PIP unavailable | 503 or safe error | Never fail open |
| Transfer commit succeeded | 200/204 | Owner and audit/outbox consistent |

No single HTTP status table is mandatory for every product; API contracts must be consistent and avoid error bodies that reveal owners or tenants of unauthorized resources.

### 21.1. Distinguishing Deny, Indeterminate, and NotApplicable

**Deny** is a policy refusal with sufficient facts; **Indeterminate** means evaluation failed (e.g., PIP disconnected); **NotApplicable** means no rule matched. Only a valid **Permit** allows writes. Do not log "user lacked permission" when the PDP was actually unavailable.

### 21.2. Responses must not misrepresent state

If an API only creates a pending intent, do not return **ownerTransferred=true**. If an update transaction fails after a retry, do not report success based on an earlier request. Clients must know that **request accepted** and **transfer committed** are distinct events.

## 22. Auditing, investigation, and operating owner transfer

Ownership changes affect future permissions, so auditing must go beyond logging a display field update.

| Field | Example | Meaning |
|---|---|---|
| requestId/transferId | req-own-201 / OT-701 | Correlation |
| actorId/actorType | U-17 / user | Who proposed/executed |
| resourceType/resourceId | Document / D-101 | Resource |
| verifiedTenantId | T-ALPHA | Server-verified scope |
| oldOwnerId | U-17 | Owner prior to commit |
| newOwnerId | U-29 | Owner after commit |
| action | document:transfer_owner | Dedicated authorization action |
| decision / reasonCode | Permit / OWNER_TRANSFER_ALLOWED | Policy outcome |
| policyVersion | v13 | Policy rules evaluated |
| resourceVersionBefore/After | 7 / 8 | Detects TOCTOU |
| intent status / consent / approver | accepted / U-29 / U-34 | Workflow evidence |
| executionOutcome | committed / blocked / conflict | Actual side effect |
| timestamp | UTC from trusted clock | Event time |

Example committed transfer event:

~~~json
{
  "requestId": "req-own-201",
  "transferId": "OT-701",
  "actorId": "U-17",
  "action": "document:transfer_owner",
  "resourceType": "Document",
  "resourceId": "D-101",
  "verifiedTenantId": "T-ALPHA",
  "oldOwnerId": "U-17",
  "newOwnerId": "U-29",
  "policyVersion": "v13",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "executionOutcome": "committed"
}
~~~

Never log access tokens, raw document content, or unnecessary personal data. Internal audit logs must be protected with retention policies, policy-change traceability, and outbox event tracking, preventing new owners from erasing previous owner history.

### 22.1. Metrics and alerts

- Owner transfer volume by tenant, resource type, and actor role.
- Requests Denied due to actor, recipient, tenant, or SoD.
- Owner/version conflicts on transfer; retry rates.
- Pending intents expired or stalled in approval.
- Latency from commit to invalidation in PIP/cache/search.
- Permit decisions evaluated on stale owner versions outside freshness contract.
- Orphaned resources, suspended owners, or out-of-tenant owners.
- Emergency overrides and approvals lacking signatures/verification.
- Audit/outbox failures or event consumer lag.

A spike in transfers may indicate organizational restructuring or suspicious activity. Correlate with context rather than automatically concluding an attack from metrics alone.

## 23. Common implementation mistakes

### Mistake 1: Treating owner transfer as a normal PATCH

~~~ts
// WRONG: client can arbitrarily overwrite ownerUserId via body.
await db.documents.update(req.params.id, req.body);
~~~

**Fix:** `ownerId` is a security-sensitive field; separate the action/endpoint or workflow with dedicated permissions. Title-editing APIs must never modify ownership.

### Mistake 2: Trusting oldOwnerId and tenantId from the request

Client sends a fake old owner to bypass rules or pick another tenant. **Fix:** Load old owner, tenant, and resource status from DB; server verifies active tenant.

### Mistake 3: Holding an Editor role lets you transfer any owner

An Editor only has edit rights in one project, yet code fails to enforce project/tenant bounds. **Fix:** Scoped RBAC and object-level policies on the exact resource.

### Mistake 4: User sets themselves as owner

An endpoint allows `PATCH ownerUserId=actorId` even though the actor lacks transfer rights. **Fix:** Block mass assignment and check actor transfer action; never treat `recipient == actor` as Permit.

### Mistake 5: Recipient does not belong to tenant

The API only checks that the target user exists, giving tenant A an owner U-70 from B. **Fix:** Active membership + composite FK + project/clearance eligibility.

### Mistake 6: Pending intent already grants new owner permissions

The recipient has not accepted yet, but the system already adds owner ACLs. **Fix:** Derive owner permissions only after commit; pending grants no Permit.

### Mistake 7: Accepting on behalf of recipient via body

U-17 calls the accept endpoint with `recipientId=U-29` and the server trusts the body. **Fix:** Match the AuthN recipient principal against `intent.toOwnerId`.

### Mistake 8: Non-independent approval

The requester creates the intent and uses another role to self-approve in a prohibited workflow. **Fix:** Compare actor identity and enforce SoD, not merely role names.

### Mistake 9: Concurrent transfers overwrite each other

Without versioning/CAS, transfer B overwrites transfer A. **Fix:** Row locks, expected owner/version, and conflict handling.

### Mistake 10: Writing audit before commit when UPDATE fails

Logs/events claim transfer succeeded while DB retains the old owner. **Fix:** Transactional audit/outbox and publish events only after commit.

### Mistake 11: Old owner retains cached permissions

Cache/PIP graph is not invalidated, so U-17 still gets owner-derived Permits. **Fix:** Versioning, invalidation, and stale-Permit limits.

### Mistake 12: Transfer accidentally alters creator or tenant

Code assigns all fields to `newOwner` or updates `tenant_id` during transfer. **Fix:** Update only the defined owner relation, preserving `createdBy` and `tenantId`.

### Mistake 13: Changing parent owner automatically rewrites all child owners

A folder/project transfer changes owners of comments/files governed by different rules. **Fix:** Specify inheritance/cascade behavior and per-resource-type permissions.

### Mistake 14: Worker trusts old jobs and policies

A queue job carries an expired/revoked target ID while the worker commits using broad credentials. **Fix:** Verify job, reauthorize, and check intent expiry/status and version at execution time.

### Mistake 15: Sharing one endpoint for documents and TenantOwner

Transferring tenant-wide ownership has far greater impact than an ordinary document. **Fix:** Separate functions/approvals and verify admin continuity and MFA/step-up as needed.

### Mistake 16: No workflow when owner leaves the company

Resources become orphaned or a locked-out user remains treated as fully authorized owner. **Fix:** Authorized, audited offboarding/recovery workflow and ownership reassignment.

## 24. Owner transfer test matrix

Fixtures: D-101 belongs to T-ALPHA, owner U-17, version=7, draft; D-102 belongs to T-ALPHA, owner U-29, approved; D-201 belongs to T-BETA, owner U-70, draft. U-17 has transfer-own per policy in P-10; U-29 is an eligible recipient in T-ALPHA/P-10; U-34 is TenantOwnershipManager for T-ALPHA; U-70 belongs only to T-BETA. Some cases apply to direct mode and others to acceptance mode; expectations follow the stated hypothetical policy.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated caller sends transfer for D-101 | Blocked, owner unchanged |
| 2 | U-17 direct-transfers D-101 to U-29 per policy | Permit and commit in direct mode |
| 3 | U-17 only has `document:update`, lacks transfer action | Deny |
| 4 | U-29 sets D-101 owner to U-29 | Deny without transfer permission |
| 5 | U-17 transfers Binh's D-102 | Deny if lacking permission on D-102 |
| 6 | U-17 transfers D-201 in T-BETA | Deny/404, no cross-tenant access |
| 7 | Body sends `tenantId=T-BETA` for D-101 | Does not change resource tenant |
| 8 | Body sends fake `oldOwnerId` | Reject or ignore input; always verify DB |
| 9 | Header `X-Role=GlobalAdmin` | No privilege escalation |
| 10 | Non-existent recipient ID | No update, response reveals no internal details |
| 11 | Recipient U-70 not in T-ALPHA | Deny |
| 12 | Recipient in tenant with suspended membership | Deny |
| 13 | Recipient in tenant lacking project eligibility | Deny |
| 14 | Recipient lacks clearance for confidential document | Deny |
| 15 | Target equals current user (no-op transfer) | Handle conflict/no-op consistently |
| 16 | Actor disabled or left tenant | Disallow normal transfer |
| 17 | TenantAdmin T-ALPHA transfers T-BETA resource | Deny |
| 18 | Document status forbids transfer | Deny |
| 19 | Document under legal hold forbidding transfer | Deny |
| 20 | Actor subject to policy explicit Deny | Cannot be overridden by role |
| 21 | PIP membership unavailable | Must not fail open |
| 22 | PDP returns Indeterminate | Do not execute update |
| 23 | PDP policy version below minimum | Do not accept Permit |
| 24 | Direct mode invoked on resource requiring consent | Block/require intent, do not bypass consent |
| 25 | Create pending intent for U-29 | D-101 owner remains U-17 |
| 26 | U-29 accepts addressed intent | Advances state only, does not commit if approval needed |
| 27 | U-70 tries to accept U-29's intent | Deny |
| 28 | U-17 sends body `acceptedBy=U-29` | Cannot accept on behalf of another |
| 29 | Recipient rejects intent | Owner unchanged |
| 30 | Requester cancels pending per policy | Owner unchanged, can no longer accept |
| 31 | Expired intent | Cannot commit |
| 32 | Replayed already-committed intent | Do not transfer again; idempotent |
| 33 | Approval requires independent actor, requester self-approves | Deny under SoD |
| 34 | Approver loses role before approving | Deny |
| 35 | Resource owner changed after intent creation | Do not commit stale intent |
| 36 | Document version changed after check | CAS/transaction blocks overwrite |
| 37 | Two concurrent transfers on same version 7 | Only one succeeds, the other conflicts |
| 38 | Recipient leaves tenant before commit | Must not become owner against policy |
| 39 | Actor role revoked after request before commit | Enforce revocation contract; reject stale Permit |
| 40 | DB update fails after Permit evaluation | Do not report success |
| 41 | Mandatory audit/outbox fails | Transaction rolls back, no false committed state |
| 42 | API returns 403 yet `ownerUserId` changed | Test FAILS: unauthorized side effect |
| 43 | Owner transfer succeeds yet `createdBy` changed | Test FAILS |
| 44 | Owner transfer succeeds yet `tenantId` changed | Test FAILS |
| 45 | Former owner without independent grant tries owner-derived action | Deny after commit |
| 46 | Former owner holds valid explicit share | Share access remains per policy, not blanket Deny |
| 47 | New owner holds owner relation but lacks read guardrail | Cannot bypass classification/role |
| 48 | Owner v7 cache returns Permit after v8 transfer past freshness | Test detects and blocks |
| 49 | Event v7 arrives after event v8 | Consumer does not revert owner |
| 50 | GraphQL transfer mutation bypasses REST check | Test detects bypass |
| 51 | Job queued before actor revocation | Worker follows reauthorization contract |
| 52 | API `GET` ownership-transfer-intent with cross-tenant ID | Object-level Deny |
| 53 | Folder transfer containing children with different owners/classifications | No unauthorized cascade |
| 54 | Batch transfer where one item is unauthorized | Atomic/partial per contract |
| 55 | Tenant owner transfer using document transfer permission | Deny, separate function |
| 56 | Emergency reassignment without required reason/approval | Deny, full audit |
| 57 | API returns Deny yet response leaks another tenant's owner | Test FAILS: data exposure |
| 58 | Valid owner transfer audit event | Records actor, old/new owner, tenant, version, and outcome |

### 24.1. Testing beyond status codes

For every Deny or non-valid-Permit case, verify:

- **ownerUserId** and **document.version** are unchanged.
- No unauthorized ACLs, role assignments, notifications, jobs, or files are created.
- No **OwnershipTransferred** event is published on DB rollback.
- Pending intents are not marked committed when owner has not changed.
- Responses do not disclose recipients/owners or tenants outside scope.
- Owner caches and PDP decisions do not serve stale grants after commit/revocation.
- Audit logs record true outcomes without leaking secrets or document contents.

### 24.2. Example integration tests

~~~ts
describe("Owner transfer authorization", () => {
  it("does not allow self-takeover by a non-owner", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ newOwnerId: "U-29", expectedVersion: 7 });

    expect([403, 404]).toContain(response.status);
    const after = await testDb.getDocument("T-ALPHA", "D-101");
    expect(after.ownerUserId).toBe(before.ownerUserId);
    expect(after.version).toBe(before.version);
  });

  it("does not transfer to a recipient from another tenant", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ newOwnerId: "U-70", expectedVersion: 7 });

    expect([403, 422]).toContain(response.status);
    const after = await testDb.getDocument("T-ALPHA", "D-101");
    expect(after.ownerUserId).toBe(before.ownerUserId);
  });

  it("rejects stale version after another transfer", async () => {
    await testFixture.transfer("T-ALPHA", "D-101", "U-29", 7);

    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ newOwnerId: "U-34", expectedVersion: 7 });

    expect(response.status).toBe(409);
    expect(
      (await testDb.getDocument("T-ALPHA", "D-101")).ownerUserId
    ).toBe("U-29");
  });
});
~~~

The test code is illustrative; **TEST_TOKEN_...** credentials and fixtures are solely for authorized test environments. Concurrency tests must ensure fixtures have valid policies/relationships so two requests truly race; if code returns 403 before reaching the version check, adjust assertions to match the contract, while ensuring **the new owner is never overwritten**.

## 25. Case study: transferring project ownership

A project management platform lets a ProjectOwner transfer a project to another user. Project P-10 belongs to tenant T-ALPHA, owner U-17. Binh/U-29 is a member of T-ALPHA but not yet a member of P-10. Moreover, P-10 contains 100 documents—some created by U-17, some by U-34, and some classified confidential.

Current API:

~~~ts
app.patch(
  "/api/projects/:projectId",
  requireAuthentication,
  async (req, res) => {
    await projects.update(req.params.projectId, req.body);
    res.sendStatus(204);
  }
);
~~~

Client sends:

~~~json
{
  "ownerUserId": "U-29",
  "tenantId": "T-ALPHA"
}
~~~

**Questions:**

1. List at least eight risks in the API above.
2. Propose separate permissions to request/approve project owner transfer.
3. Should Binh become owner if not yet a member of P-10? Which policy is needed?
4. Do child documents automatically change owner from U-17 to U-29? Why or why not?
5. Should owner transfer alter the `creator` of child documents?
6. If U-17's membership is revoked while an intent is still pending, how should it be handled?
7. If transfer requests A and B both rely on project version 9, what must happen?
8. If workers update ACLs and search indexes post-commit, how do you protect eventual consistency?
9. Write at least six negative test cases, including cross-tenant and mass assignment.

### Suggested answers

**1. Risks:** AuthN only; PATCH accepts entire body; arbitrary self-assignment of owner; no tenant/resource scope checks; ineligible recipient; allows changing `tenantId`; ignores project status; lacks consent/approval; ignores SoD; lacks versioning/transaction/auditing; risks unintended cascading to child permissions.

**2. Permissions:** Use **project:transfer_owner:request**, **project:transfer_owner:accept**, **project:transfer_owner:approve**, or a scoped/approved transfer action. Never treat `project:update` as equivalent.

**3. Recipient eligibility:** If policy requires owners to be project members, either add Binh's membership via a separately authorized workflow or block the transfer. Never silently grant high memberships/roles through owner transfer.

**4. Child permissions:** Not by default. If document owners are independent, they do not change; if permissions inherit from the project owner, the new owner relation can dynamically affect authorization. Review the full object graph.

**5. Creator:** Do not change `createdBy`. It is an immutable history record for auditing and SoD.

**6. Pending:** Reauthorize at accept/commit; if the actor lost authority outside policy tolerances, the intent must not commit automatically. Approved admin recovery may be used instead.

**7. Concurrency:** Only one transaction updates version 9 to 10; the other request receives a conflict and does not overwrite.

**8. Eventual consistency:** Transactional outbox, monotonic event versions, cache invalidation, maximum stale permission age, and propagation monitoring. For sensitive data, the PEP must block Permits relying on stale owner metadata past contract bounds.

**9. Tests:** Non-owner modifies `ownerUserId`; owner transfers to another tenant's user; PATCH `tenantId`; suspended recipient; intent missing consent; same actor approves; stale version; policy timeout; improper cascade; audit/outbox failure; DB owner changes despite 403.

## 26. Safe owner transfer implementation checklist

- [ ] Define ownership per resource type, distinguishing owner, creator, and tenant.
- [ ] Do not treat owner as SuperAdmin or allow owner transfer via regular PATCH.
- [ ] Separate actions/permissions for request, accept, approve, and execute per workflow.
- [ ] Actor is AuthN'd and holds scoped role/permission in the verified tenant.
- [ ] Resource is fetched tenant-scoped from server sources; never trust client-asserted ID/owner/tenant.
- [ ] Recipient has active membership and meets project/classification/role eligibility.
- [ ] Clearly define when consent, approval, SoD, step-up, and emergency overrides apply.
- [ ] Pending intents grant no new owner permissions; include expiry, cancellation, and auditing.
- [ ] Every accept/approve/commit step verifies the corresponding principal and scope.
- [ ] Reauthorize and verify version/freshness near commit time.
- [ ] Use CAS/conditional updates/transactions to prevent concurrent transfers from overwriting each other.
- [ ] Owner, intent, audit, and outbox maintain consistency within required transactions.
- [ ] Do not silently modify `createdBy`, `tenantId`, or external ACLs/roles outside defined policy.
- [ ] Former owner's owner-derived permissions expire after commit per freshness contract.
- [ ] Remaining valid explicit shares/roles are handled separately; do not confuse owner with all permissions.
- [ ] Specify parent–child, attachment, file, folder, and project inheritance semantics.
- [ ] Treat cross-tenant migration as a distinct workflow, not an intra-tenant owner transfer.
- [ ] Apply distinct conditions to TenantOwner/account ownership instead of reusing document permissions.
- [ ] Enforce the same domain policy across GraphQL, internal APIs, workers, batches, and webhooks.
- [ ] Version and scope-invalidate caches, relationship graphs, and search indexes.
- [ ] Retries/idempotency must not duplicate transfers or leak others' transfer intents.
- [ ] Unavailable PDP/PIP or missing attributes must never fail open.
- [ ] Audit records actor, old/new owner, resource, tenant, approval, version, and outcome.
- [ ] Test self-takeover, out-of-tenant target, suspended recipient, policy Deny, and stale owner.
- [ ] Test rollbacks, concurrency, partial side effects, event ordering, and permission revocation.
- [ ] Verify responses, DB, ACLs, queues, files, caches, and audits—not merely HTTP status codes.

## Key takeaways

**Owner transfer alters the ownership relation and therefore alters the basis for future authorization decisions.** Transferring ownership does not equate to changing creator, tenant, roles, or all ACLs. The system must evaluate **subject – action – resource – context**, transfer permissions, recipient eligibility, resource state, and consent/approval/SoD requirements within the correct tenant. Commit only when there is a **valid Permit and concurrency conditions still hold**, update ownership atomically with audit/outbox, and invalidate stale owner-derived permissions. Separate direct transfer, pending workflows, and tenant migration; test permissions, TOCTOU, cross-tenant boundaries, side effects, and caches so resource handover never becomes a privilege-escalation vector.
