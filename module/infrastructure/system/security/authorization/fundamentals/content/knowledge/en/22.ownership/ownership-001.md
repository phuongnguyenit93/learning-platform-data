# Resource owner: resource ownership in authorization

Lan creates document `doc-A-42` in tenant A. Initially, Lan is the document owner and is allowed to edit the draft. Later, the document is transferred to Minh to manage. If the backend continues granting edit permission to Lan solely because `created_by=Lan`, or lets Lan submit `ownerId=Lan` herself to bypass checks, the system has confused the **actual ownership relationship** with caller-asserted information. Conversely, if merely being the owner grants permission to delete or export all data, the system can bypass legal holds, approvals, and security restrictions.

A **resource owner** is a subject or entity identified by the system as the **current owner of a resource**, according to clear business rules. In authorization, ownership can be **one condition** for allowing reading, editing, or managing a resource, but it **does not automatically grant all actions**. The final decision must combine **subject – action – resource – context**, role-based permissions, ABAC, ACL/ReBAC, tenant, resource state, and restriction policies.

This lesson belongs to the **Ownership** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content connects object- and tenant-level permission models, server-side enforcement, policy governance, auditing, and tests against BOLA/IDOR, cross-tenant access, mass assignment, and self-privilege escalation via owner changes.

## 1. Learning objectives

After this lesson, you can:

- Define a resource owner and distinguish **current owner**, **creator**, **data owner**, **assignee**, **custodian**, **approver**, and principals with ACLs.
- Determine whether the owner is a **tenant principal**, user account, team, or organization in each model; avoid ID ambiguity or cross-tenant permissions.
- Design ownership as a relationship/attribute with an **authoritative data source**, without trusting client-submitted `ownerId`.
- Combine owner conditions with action permissions (RBAC), resource/context attributes (ABAC), ACLs, and ReBAC relationships.
- Understand why an owner may have `document:update` permission without having `document:publish`, `document:export`, or `document:delete` by default.
- Design workflows for assigning an owner at creation, transferring ownership, accepting transfers, revoking, and handling owner offboarding.
- Protect ownership in SQL schemas, object-scoped queries, PEP/PDP, concurrency, conditional updates, and transactions.
- Verify list/search/export, caches, background jobs, events, auditing, and negative test suites across the entire owner lifecycle.

## 2. What is a resource owner, and what is it not?

Ownership is a **business relationship maintained by the system**, for example:

```text
resource:
  type = document
  id = doc-A-42
  tenant = tenant-A

currentOwner:
  type = tenant_principal
  id = tp-A-17
```

A policy may stipulate that the owner can edit **drafts they are responsible for**, yet still require the `document:update` permission and a valid state condition. Ownership is **evidence of a relationship**, not a `PERMIT` result.

| Term | Common meaning | Can replace the owner? |
| --- | --- | --- |
| **Current owner** | Subject currently holding responsibility/ownership of the object | Is the subject of ownership transfer |
| **Creator / created_by** | User who initially created the record | Usually does not change even when owner changes |
| **Data owner** | Person/unit responsible for data governance | May differ from operational owner; does not implicitly read all data |
| **Custodian** | Unit operating/storing the data | Holds technical responsibility, not implicit business permissions |
| **Assignee** | Person assigned to handle a task | May change per workflow, not necessarily the owner |
| **Approver** | Subject authorized to approve a workflow step | May need to differ from creator/owner under SoD |
| **Collaborator** | Person granted access via ACL/share/group | Does not automatically have permission to transfer owner |
| **Tenant admin** | Administrator of a tenant within granted scope | Not implicitly the owner of every object |

### Example: owner differs from creator

```text
document.created_by = tp-A-17 (Lan)
document.owner_id   = tp-A-24 (Minh)
document.updated_by = tp-A-31 (Hoa)
```

If the policy states "the current owner may update drafts", Minh can satisfy the **owner condition**, whereas Lan cannot invoke `created_by` to continue editing unless Lan holds **another valid permission path** (for example, an editor ACL or a project role).

### Who is the owner legally and functionally?

In some systems, assets or data legally belong to the **organization**, while a user is merely the "person in charge" in the application. Therefore, it must be clearly documented whether `owner` refers to:

- **The person authorized to operate** at the object level.
- **The person responsible for the work** (business owner).
- **The data-owning unit** under data governance.
- **The organization/tenant owning the resource** under contract.

Do not conflate these concepts into a single column and infer permission to delete data. For example, tenant A is the organizational owner of the data, whereas `owner_principal_id=Minh` merely indicates the person responsible for the document inside A.

## 3. Ownership in the subject – action – resource – context model

```text
subject:
  actorId = account-17
  tenantPrincipalId = tp-A-17
  roles = [editor]
  status = ACTIVE

action:
  document:update

resource:
  id = doc-A-42
  tenantId = tenant-A
  ownerPrincipalId = tp-A-17
  state = DRAFT
  classification = INTERNAL

context:
  authenticatedTenant = tenant-A
  requestId = req-842
  policyVersion = doc-policy-v8
```

A simple condition:

```text
OwnerMatch(subject, resource) =
  subject.tenantPrincipalId == resource.ownerPrincipalId
  AND subject.tenantId == resource.tenantId
```

However, **OwnerMatch is not Allow**. An update policy might be:

```text
CanUpdate(subject, document, context) =
  Authenticated(subject)
  AND ActiveMembership(subject, document.tenantId)
  AND HasPermission(subject, "document:update", document.tenantId)
  AND (IsOwner(subject, document) OR HasWriterGrant(subject, document))
  AND document.state == "DRAFT"
  AND document.legalHold == false
  AND ClassificationAllowed(subject, document)
  AND ContextRequirementsSatisfied(context)
  AND NoApplicableDeny
```

This is a **mental model**, not standard syntax for every PDP. How denies, not-applicable results, obligations, and policy exceptions are combined depends on the engine; the PEP may only execute when there is a valid Permit decision and mandatory obligations have been ensured.

## 4. How can an owner relation be represented?

Three common approaches:

| Representation | Illustration | Suitable when |
| --- | --- | --- |
| **Direct column on resource** | `documents.owner_principal_id` | Single current owner, simple queries, same-DB transactions |
| **Relationship/ACL table** | `document_owners(tenant_id, document_id, principal_id)` | Co-ownership, history, or multiple relationship types |
| **ReBAC graph tuple** | `document:D42#owner@principal:tp-A-17` | Usersets, parent/child, groups/teams, and graph-derived permissions |

No single approach is always best. For documents with **a single owner**, an explicit owner column and composite foreign key can reduce ambiguity. If business requirements call for multiple owners and inherited permissions, define semantics for **primary owner**, co-owner, and the permissions each relationship grants.

### Is the owner an account or a tenant principal?

In multi-tenant SaaS, one account can belong to multiple tenants with different roles:

```text
account-17 (Lan)
  -> tenant-A / tp-A-17 / editor
  -> tenant-B / tp-B-17 / viewer
```

If a tenant A document stores the owner as `account-17` and services only compare account IDs, there is a risk of overlooking that membership in A has been revoked. Storing `owner_principal_id=tp-A-17` per tenant ties ownership to a **specific organizational identity**. Even so, the principal must still be checked to be active and authorized for the action; a composite ID **does not guarantee Permit by itself**.

If the system chooses account ID as the owner for business reasons, the policy must still bind that account to a valid membership or external-sharing grant within the resource's tenant.

## 5. Who can own a resource?

A model should define the **owner types** that may be accepted:

| Owner type | Example | Design note |
| --- | --- | --- |
| **Tenant principal** | Lan is responsible for document D42 | Easily tied to tenant membership/roles |
| **Team/group** | Finance team owns the report | Requires collective permission rules, member add/remove handling |
| **Project/organization** | Project A1 holds shared ownership | Do not automatically grant all project members full permissions |
| **Service principal** | Bot managing generated artifacts | Authenticate workload, scope, and audit executor |
| **System/governed owner** | Object without a valid individual owner | Requires intake and reassignment workflow |

If the schema only has `owner_principal_id`, **do not silently stuff a team ID** into the same column without a type discriminator and foreign-key validation. One option is an owner relation model with `owner_kind` validated against the corresponding table/graph; another is assigning a **governed service/tenant principal** as the owner when no individual applies.

### Co-ownership

With multiple owners:

```text
document:D42#owner@principal:tp-A-17
document:D42#owner@principal:tp-A-24
```

You must explicitly decide:

- Can one owner **unilaterally add another owner**?
- Can one owner **remove the last owner**?
- Is there a **primary owner** responsible for approvals/transfers?
- Do owners have independent authority, or do certain operations require **two-person approval**?
- When an owner leaves the tenant, how are permissions handled?

Do not simply replace a single column with a many-to-many table and assume permissions work identically.

## 6. Owners do not get to do everything by default

An illustrative permission matrix:

| Action | Can owner qualify? | Other conditions |
| --- | --- | --- |
| `document:read` | Usually yes | Active membership, clearance, state, policy |
| `document:update` | Possibly | Update permission, draft state, not locked |
| `document:comment` | Possibly | Comment permission, collaboration state/capability |
| `document:share` | Only if policy allows | Grantable relation, recipient, tenant |
| `document:publish` | Not automatically | Publisher role, approval, state, obligations |
| `document:approve` | May be **denied** for self-approval | Separation of duties |
| `document:delete` | Not automatically | Retention/legal hold, delete permission |
| `document:export` | Not automatically | Export permission, field/row/destination policy |
| `document:transfer_ownership` | Needs separate action | Active target, impact/approval, audit |
| `document:manage_acl` | Needs separate evaluation | Owner may be restricted from granting admin |

**Principle of least privilege:** grant permissions per required action; never write `if (isOwner) return allowEverything`.

### Legal hold and classification still override the owner

If a document is under `legal_hold=true`, even the owner can be forbidden from deleting it. If `classification=RESTRICTED` exceeds the current owner's clearance, read policies may deny access or require a special workflow. Owning an object does not make its data less sensitive.

### SoD: creator, owner, approver

In a document approval workflow:

```text
invoice.creator = Lan
invoice.owner = Minh
invoice.approver = Hoa
```

A policy may forbid an approver from approving an invoice they created or are responsible for. If a user transfers ownership to the approver before approval to evade the rule, the policy must reference **`created_by` or appropriate workflow history**, not only the current owner. **Owner does not replace all attributes in SoD.**

## 7. Differences between ownership, ACL, and ReBAC

Ownership is a relationship with special semantics, yet it can coexist with multiple permission paths:

```mermaid
flowchart LR
    LAN["Lan / tp-A-17"] -->|"owner"| DOC["Document D42"]
    MINH["Minh / tp-A-24"] -->|"direct editor"| DOC
    HOA["Hoa / tp-A-31"] -->|"member"| TEAM["Team reviewers"]
    TEAM -->|"viewer userset"| DOC
    DOC -->|"parent"| FOLDER["Folder F7"]
    FOLDER -->|"in project"| PROJ["Project A1 / tenant A"]
```

ReBAC can represent `document:D42#owner@principal:tp-A-17` and derive `can_edit` from owner or editor. ACLs grant specific permissions to Minh. ABAC restricts state, classification, and legal hold. RBAC determines whether the actor is permitted to invoke `document:update` within the tenant/project.

A policy:

```text
candidate_editors = owner UNION direct_editor UNION eligible_project_editor
can_edit =
  candidate_editors
  INTERSECT active_tenant_principals
  INTERSECT principals_with_update_action
  subject_to resource_state_and_classification_policy
```

This is **pseudocode**, not official graph-engine syntax. If explicit deny exists, precedence must be clearly defined. **Removing an owner relation** does not necessarily strip a user of edit access if the user still has an editor grant via ACL/team; effective permission checks must evaluate all paths.

## 8. Authoritative source for owner

A PDP with a correct policy can still issue an incorrect Permit if the PEP sends a forged `ownerId`.

Dangerous example:

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "Edited content",
  "ownerPrincipalId": "tp-A-attacker",
  "tenantId": "tenant-A",
  "state": "DRAFT"
}
```

If the backend checks `req.body.ownerPrincipalId === currentPrincipal.id` and allows the edit, the attacker has **self-asserted ownership**. The server must load ownership from a trusted resource repository/PIP, never using body/headers/query parameters to prove the relationship.

| Data | Trusted source | Must not trust |
| --- | --- | --- |
| Actor identity | Verified session/token | `userId`/`actorId` in body |
| Tenant principal | Membership/identity service | Self-asserted role or tenant |
| Current owner | Database/relationship store with controlled writes | `ownerId` in the read/edit request |
| Creator | Record set server-side at creation | `createdBy` supplied by client |
| Resource tenant | Canonical resource store | Tenant path without checking object |
| State and classification | State machine/metadata store | `state=DRAFT`, `classification=PUBLIC` from body |
| ACL/editor grant | Permission/relationship store | `canEdit=true` sent by frontend |
| Grant target | Validated tenant principal/team registry | Unverified target ID |

### What if the owner attribute has not been loaded?

If a policy **requires** the owner to decide and the source of truth cannot return it, do not default to `owner=currentUser` or `owner=public`. Depending on the PDP, evaluation may return `Indeterminate`/`NotApplicable`; at the PEP, **without a valid Permit, do not execute**.

### Consistency between resource DB and graph store

If the owner is stored in the DB while a ReBAC service holds a tuple copy:

```text
DB: owner = Minh
Graph: document#owner@Lan (not yet synced)
```

The two sources yield different results. The system must define the **source of truth**, change-publication order, consistency/revision handling, and reconciliation mechanism. Do not arbitrarily pick whichever source yields the most permissive Permit.

## 9. SQL schema: owner within a tenant and change history

Simplified PostgreSQL model with a **single current owner as a tenant principal**:

```sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED'))
);

CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    status TEXT NOT NULL CHECK (
        status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE projects (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    created_by_principal_id UUID NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('DRAFT', 'IN_REVIEW', 'APPROVED', 'PUBLISHED', 'ARCHIVED')
    ),
    classification_rank SMALLINT NOT NULL CHECK (
        classification_rank BETWEEN 0 AND 3
    ),
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    title TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, created_by_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);

CREATE TABLE ownership_events (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    old_owner_principal_id UUID,
    new_owner_principal_id UUID NOT NULL,
    actor_principal_id UUID NOT NULL,
    reason_code TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    document_version BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id),
    FOREIGN KEY (tenant_id, actor_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);
```

This is an **educational schema**, not a complete production design. Soft deletes, history, deleted accounts, or team/organization owners require appropriate FK and retention strategies. `ownership_events` may need partitioning, idempotency keys, immutable auditing, approval references, and an outbox. Most importantly:

- Composite FK `(tenant_id, owner_principal_id)` prevents the owner from pointing to a principal of another tenant.
- `created_by_principal_id` is stored separately and is not altered when transferring owner.
- `NOT NULL` owner forces explicit design of unowned or controlled system-owned states.
- FKs ensure the owner principal **exists**, not that the principal is **active** or sufficiently authorized.
- Never expose uncontrolled `UPDATE documents.owner_principal_id` privileges to application clients.

### Preventing owners from vanishing when employees leave the organization

If you want to preserve historical owner IDs after a principal is revoked, **you do not necessarily have to delete the principal record**. You can retain the record in `REVOKED` status per security/data policy while transferring the resource to a new owner or service principal. Do not equate "deleting a login account" with "erasing all ownership history".

## 10. Checking owner directly in SQL

Query to read metadata for the exact object within the tenant:

```sql
SELECT d.id, d.owner_principal_id, d.state,
       d.classification_rank, d.legal_hold, d.version
FROM documents AS d
JOIN tenant_principals AS tp
  ON tp.tenant_id = d.tenant_id
 AND tp.id = :resolved_principal_id
 AND tp.status = 'ACTIVE'
WHERE d.tenant_id = :effective_tenant_id
  AND d.id = :document_id;
```

The query above **only loads data needed for evaluation**; it does not yet perform authorization. The PEP/PDP must check `document:read/update` and object policies before returning metadata to the client or writing data.

A bare owner condition:

```sql
SELECT EXISTS (
  SELECT 1
  FROM documents d
  JOIN tenant_principals tp
    ON tp.tenant_id = d.tenant_id
   AND tp.id = :resolved_principal_id
   AND tp.status = 'ACTIVE'
  WHERE d.tenant_id = :effective_tenant_id
    AND d.id = :document_id
    AND d.owner_principal_id = tp.id
) AS is_current_owner;
```

`is_current_owner=true` still does not mean `CanUpdate=true`. The subject may lack the action permission, hit a deny policy, or the object may have an ineligible state/label.

### Queries to prevent cross-tenant IDOR

Unsafe:

```sql
-- WRONG: omits tenant scope; may read the wrong object with the same ID.
SELECT owner_principal_id FROM documents WHERE id = :id;
```

The right approach is always identifying the object by the `(tenant_id, document_id)` pair or a canonical locator and verifying the tenant before using the result.

## 11. Resource creation: who gets to choose the initial owner?

A `document:create` action typically has no existing child resource on which to check owner, so the policy must rely on the **parent container** (tenant/project) and validated proposed attributes.

Workflow:

1. Authenticate the actor; resolve the active tenant principal and project scope.
2. Check `document:create` within the **exact project/tenant**, not just a global role.
3. Determine the initial owner per **server rules**:
   - Creator is the initial owner; or
   - Project/team is the owner per policy; or
   - Actor is permitted to designate another owner via a specific action/delegation.
4. Verify the target owner belongs to a valid tenant/type and is active if required by policy.
5. Validate classification, default visibility, state, and field values.
6. Write the document, audit record, and outbox inside an appropriate transaction.
7. Do not let the caller assign an owner from another tenant or grant sensitive roles via create.

Example payload:

```json
{
  "projectId": "project-A1",
  "title": "Contract draft",
  "initialOwnerId": "tp-A-24"
}
```

`initialOwnerId` is only a **request** if the endpoint supports creating on behalf of someone else. The backend must check whether the actor has `document:create_for_other` or equivalent policy; otherwise, ignore or reject this field and assign the owner server-side. **Do not assume "create" implies "own or grant permissions to any user".**

### Creation by worker

Documents created by a worker can belong to the tenant/project or a governed service principal, rather than arbitrarily assigning ownership to the worker's ID. Record the initiator, executor, and clear ownership semantics; prevent a broad-privilege worker from creating private documents in unrequested tenants.

## 12. Transferring owner is a security action

**Transfer ownership** can change who is allowed to edit, share, manage, or bear responsibility for a resource. Therefore, it requires a dedicated action, such as `document:transfer_ownership`, rather than `document:update`.

```mermaid
flowchart TD
    A["Actor requests owner transfer"] --> B["Authentication + tenant principal"]
    B --> C["Load document + current owner + version"]
    C --> D{"Has transfer_ownership permission on object?"}
    D -- "No" --> X["DENY; owner unchanged"]
    D -- "Yes" --> E["Validate target owner in tenant"]
    E --> F["Check SoD/approval/acceptance/risk"]
    F --> G{"Current conditions satisfied?"}
    G -- "No" --> X
    G -- "Yes" --> H["Conditional update/transaction"]
    H --> I["Audit + bump version + invalidate cache/graph"]
    I --> J["Respond with actual state"]
```

### Who can transfer?

Some valid policies:

- Current owner may transfer to an active principal **in the same project**.
- Project manager may transfer owner when the assignee leaves.
- Tenant admin has transfer permission without reading document content.
- Transferring a `RESTRICTED` document requires approval or sufficient recipient clearance.
- A special object type cannot change owner after signing/approval.

There is no universal rule that "owner can always transfer" or "admin can always transfer". There must be a **policy per action, resource type, and context**.

### Self-transferring can be a vulnerability

If a controller accepts:

```http
PATCH /documents/doc-A-private
Content-Type: application/json

{"ownerPrincipalId":"tp-A-attacker"}
```

and updates the owner using `document:update` permission, an attacker can **take over ownership** before editing or reading data. Rule: `ownerPrincipalId` must be excluded from normal updates; changes must go exclusively through an authorized `transferOwnership` use case.

## 13. Ownership transfer protocol: direct or pending acceptance?

A transfer should not always take effect immediately. Options include:

| Model | Sequence | When appropriate |
| --- | --- | --- |
| **Direct transfer** | Authorized actor transfers → atomically change owner | Simple internal workflows |
| **Offer–accept** | Owner sends offer → target accepts → transfer owner | Responsibility requires recipient consent |
| **Admin reassignment** | Administrator transfers when owner is no longer active | Offboarding and orphan handling |
| **Dual approval** | Transfer proposed → reviewer approves → commit | Sensitive resources or SoD |

With offer–accept:

```text
CurrentOwner = Lan
TransferRequest = {from: Lan, to: Minh, status: PENDING}

Minh accepts:
  verify Minh is the target in the tenant
  verify request is not expired / cancelled
  verify Lan is still the current owner
  verify document version/policy match
  atomically transfer owner
  mark transfer request ACCEPTED
```

**A pending transfer is not yet an owner.** Minh should not receive any owner permissions merely from an unaccepted invitation, unless policy explicitly defines a temporary grant.

### Transfer requests also need replay protection

A transfer offer can include `document_id`, `tenant_id`, `from_owner`, `to_owner`, `expires_at`, `version`, and an idempotency token. Upon acceptance, the server re-checks all conditions; never accept an old URL or token to repeatedly transfer an object whose owner has already changed.

## 14. Conditional update to prevent TOCTOU

Scenario:

```text
t1: Lan is owner of D42, version 8.
t2: PDP returns Permit for Lan to transfer owner to Minh.
t3: Admin transfers D42 to Hoa, version 9.
t4: Lan sends UPDATE filtering only by document ID.
```

If the `UPDATE` at `t4` does not constrain version/owner, Lan can overwrite a newer transfer even though the Permit at `t2` is no longer valid.

Illustrative SQL:

```sql
UPDATE documents
SET owner_principal_id = :new_owner_principal_id,
    version = version + 1
WHERE tenant_id = :effective_tenant_id
  AND id = :document_id
  AND owner_principal_id = :expected_old_owner_principal_id
  AND version = :expected_version
  AND state IN ('DRAFT', 'IN_REVIEW')
RETURNING id, owner_principal_id, version;
```

Commit only when the statement actually updates one row **and target/actor/approval checks remain protected within the same consistency domain**. If no row is returned, return conflict or re-evaluate; **never retry by dropping the WHERE owner/version clause**.

**Limitation:** the condition above does not by itself prove the actor is authorized to transfer, that the recipient is active, or that permissions were not revoked in another table. You need transactions, lock/version fencing, policy rechecks, or an appropriate consistency workflow. When an external PDP has high network latency, avoid holding transactions/row locks across network calls; pre-check first and **revalidate invariants at commit time**.

### Audit must be tied to the same commit

If the owner transfer commits while a mandatory audit event fails to write, investigations and cache/graph synchronization can diverge. For mandatory obligations, write the ownership event and transactional outbox **in the same transaction as the owner change**, then dispatch safely.

## 15. TypeScript: PEP for ownership transfer

Typed example code using illustrative interfaces:

```ts
type OwnerTransferDecision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE" };

async function transferDocumentOwner(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateTransferOwnerBody(req.body);

  const principal = await tenantPrincipals.findActive({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  const target = await tenantPrincipals.findActiveById({
    tenantId, principalId: input.newOwnerPrincipalId
  });
  if (!target) throw new BadRequestError("Invalid target owner");

  let decision: OwnerTransferDecision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        accountId: actor.id,
        tenantPrincipalId: principal.id,
        tenantId
      },
      action: "document:transfer_ownership",
      resource: {
        type: "document",
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        projectId: document.projectId,
        classification: document.classification,
        state: document.state,
        version: document.version,
        targetOwnerPrincipalId: target.id
      },
      context: { requestId: req.id }
    });
    decision = parseValidatedTransferDecision(raw);
  } catch (error) {
    await audit.recordAuthorizationDependencyFailure({
      actorId: actor.id, tenantId, documentId
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const obligations = validateRequiredObligations(decision.obligations);
  // Must enforce approval, MFA, audit/outbox per contract.
  await obligationEnforcer.assertPrerequisites(obligations);

  const transferred = await ownershipService.transferIfAuthorized({
    tenantId,
    documentId,
    actorPrincipalId: principal.id,
    oldOwnerPrincipalId: document.ownerPrincipalId,
    newOwnerPrincipalId: target.id,
    expectedVersion: document.version,
    obligations,
    requestId: req.id
  });
  if (!transferred) throw new ConflictError();

  return res.status(200).json({
    documentId: transferred.id,
    ownerPrincipalId: transferred.ownerPrincipalId,
    version: transferred.version
  });
}
```

**This code only illustrates processing structure**, not ready-made functions. `ownershipService.transferIfAuthorized` **must** revalidate commit-time conditions (active target, valid actor grant/membership, version, approval, object scope), write events/outbox atomically, and prevent races. `parseValidatedTransferDecision` must map the actual PDP format into a trusted internal decision; for example, AuthZEN Authorization API 1.0 uses a Boolean `decision` in its basic response rather than an `effect` enum as above.

### Why is transfer a resource-aware action?

An admin A permitted to transfer D42 in project A1 may **not be allowed** to transfer D99 outside that project, or to transfer ownership to principal B. The policy must receive the **actor, current document, and target**; checking "actor has admin role" alone is insufficient.

## 16. Owner transfer transaction and invariants to preserve

When resources, owners/memberships, and audit live in the **same PostgreSQL database**, you can build a short transaction flow that enforces key constraints at write time.

```sql
BEGIN;

-- Lock resource to prevent two concurrent transfers from overwriting each other.
SELECT owner_principal_id, version, state
FROM documents
WHERE tenant_id = :tenant_id
  AND id = :document_id
FOR UPDATE;

-- Verify recipient holds valid standing in the exact tenant.
SELECT id, status
FROM tenant_principals
WHERE tenant_id = :tenant_id
  AND id = :new_owner_id
FOR SHARE;

-- Inside transaction/service, verify actor grant, approval,
-- current owner, target status, SoD, state, classification.
-- If any mandatory condition is not proven: ROLLBACK.

UPDATE documents
SET owner_principal_id = :new_owner_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :document_id
  AND owner_principal_id = :expected_owner_id
  AND version = :expected_version
RETURNING id, owner_principal_id, version;

-- Only when UPDATE actually succeeds:
-- INSERT ownership_events + INSERT outbox in the same transaction.
COMMIT;
```

This is a **multi-step outline**, not a self-contained runnable SQL script. The application must verify row counts and returned data from `SELECT`/`UPDATE`, enforce appropriate policies, and roll back if unsatisfied. SQL cannot independently check every policy stored in an external ReBAC/PDP service.

### Consistency gap with external policies

If the PDP decides at `t1` and the actor loses permission at `t2` before `COMMIT`, locking only the document and target principal may not block role changes in other tables. The system must choose a principled strategy:

- **Same data domain:** recheck role/ACL/membership under appropriate transaction/locks; use entitlement version.
- **External graph/PDP:** pass a consistency token, version fence, or recheck at commit time; explicitly specify consistency/revocation bounds.
- **Async approval:** do not hold transactions across human approval wait times; write `PENDING` and re-evaluate at commit time.
- **Distributed update:** use outbox, idempotency, reconciliation, or safe intermediate states; do not claim "owner transferred" before a required source is synced.

### Avoiding deadlocks when locking multiple resources

Bulk transfers across multiple documents can acquire locks in **canonical `(tenant_id, document_id)` order** to reduce deadlocks. Retry only with preserved conditions and idempotency; never retry by dropping validation or using a high-privilege DB account.

## 17. Ownership and workforce lifecycle: joiner, mover, leaver

Owner relationships change as responsible users join, move teams, or leave a tenant.

| Event | Impact on ownership | Safety conditions |
| --- | --- | --- |
| User joins tenant | Can be assigned owner via workflow | Active membership, appropriate scope and approval |
| User changes project | May require object reassignment | Do not expose old or new project data |
| User suspended | Owner relation may remain for audit | Do not use owner relation to bypass suspended state |
| User leaves tenant | Must handle resources they own | Do not erase history, do not leave objects unowned |
| User returns | May be reassigned | Do not automatically restore all previously revoked grants |
| Tenant closed | Ownership still serves retention/audit | Block normal operations, handle per policy |

### Inactive owners

`document.owner_id=tp-A-17` while `tp-A-17.status=REVOKED` **must not grant access**. The document can be placed in a reassignment queue:

```text
Document D42:
  ownerPrincipal = tp-A-17 (REVOKED)
  ownershipReviewState = NEEDS_REASSIGNMENT
  access = apply current policy, do not open access automatically
```

A `tenant_admin` granted `document:reassign_orphaned` can select a new owner within scope, with audit and approval if required. Never use "inactive owner" as an excuse for any editor to self-assign ownership.

### Do not bulk-transfer owners without authorization checks

If a departing user owns 3,000 objects, do not run:

```sql
-- WRONG if target and scope have not been verified and audited:
UPDATE documents
SET owner_principal_id = :whoever_requested
WHERE owner_principal_id = :departed_user;
```

Constrain by tenant, resource type, project, classification, legal hold, and governance policy; batch by scope with approval, versioning, resume/retry capability, and auditing. Sensitive objects may require dedicated workflows.

## 18. Ownership by group, project, and parent–child relationships

A folder belongs to project A1 while a child document is owned by Minh. **The owner of a project or folder is not automatically the owner of every child document.**

```text
tenant-A
  project-A1 (businessOwner = Team Finance)
    folder-F7 (manager = Lan)
      document-D42 (resourceOwner = Minh)
```

If business logic calls for inherited permissions:

```text
document.can_view =
  direct_owner UNION explicit_viewer UNION parent.can_view

document.can_edit =
  direct_owner UNION explicit_editor

document.can_transfer_ownership =
  principals_with_explicit_transfer_permission
```

This is **policy pseudocode**, not a standard definition. `can_view` via parent is a business choice; do not derive `can_transfer_ownership` from parent ownership. For sensitive documents, inheritance can be disabled to preserve confidentiality.

### Moving a resource can change permissions

When moving D42 from project A1 to A2, managers of A2 may gain newly inherited permissions. The `document:move` or `document:change_project` action must check:

- Is the actor authorized to move out of the source scope **and** into the destination scope?
- Does the current owner remain a valid principal in the destination tenant/project?
- Do classification, residency, inherited ACLs, or new parent policies conflict?
- Must share links be revoked, graphs synced, or approvals obtained?
- Does it expose the document to destination project members?

Do not allow `document:update_content` to arbitrarily modify `project_id`/`parent_id` and indirectly alter permissions.

## 19. Ownership, read permissions, and returned data scope

Even when an owner is permitted to open a document, **field-level authorization** can still restrict data:

| Field | Visible to owner? | Example reason |
| --- | --- | --- |
| `title`, `state` | Possibly | Metadata for managing the document |
| `body` | Possibly | Depends on classification and read permission |
| `owner_principal_id` | Possibly | To display accountability |
| `created_by` | May be restricted | Information about another user |
| `personal_id`, `salary` | Not by default | Separate PII/HR sensitivity labels |
| `internal_audit_notes` | Not by default | Auditor/compliance only |
| `access_control_list` | Not by default | Requires inspect/manage ACL permission |

If code returns `SELECT *` to the owner, confidential fields outside read permissions may leak. Choose projections per contract and enforce redaction server-side, rather than sending full JSON and hiding fields in the frontend.

### Owner is not equivalent to export recipient

The owner of document D42 may be allowed to read **one** document, yet still lack `document:export` for the whole project or permission to download artifacts containing other people's data. For exports, check action, objects/rows, fields, storage destination, download links, and initiator scope.

## 20. Filtering collections by owner and ACL

An endpoint `GET /tenants/A/documents` may only expose objects the actor owns or has been shared with. The list must be filtered **before** pagination, COUNT, and export.

### Illustrative SQL filtering the authorized set

```sql
SELECT d.id, d.title, d.state, d.owner_principal_id
FROM documents AS d
WHERE d.tenant_id = :effective_tenant_id
  AND d.classification_rank <= :verified_clearance_rank
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
        AND (a.valid_until IS NULL
             OR a.valid_until > CURRENT_TIMESTAMP)
    )
  )
  AND d.state <> 'ARCHIVED'
ORDER BY d.id
LIMIT :page_size;
```

This query is a **building-block sample**, not the complete policy: you must still check active principal/tenant membership, `document:list` and discovery permissions, deny rules, group/project grants, field policies, retention, and other ABAC conditions as designed. `document_acl` is an illustrative table; if the product does not use this ACL structure, replace it with the real permission source.

### Post-filtering after LIMIT is a design flaw

Unsafe:

```ts
// WRONG: paginates across the whole tenant, then drops unauthorized objects.
const page = await repo.findMany({
  where: { tenantId },
  limit: 20
});
const visible = page.filter(x => x.ownerPrincipalId === currentPrincipalId);
return {
  items: visible,
  totalCount: await repo.count({ tenantId })
};
```

This approach can return falsely empty pages even when valid objects exist on later pages, and `totalCount` leaks the count of unauthorized documents. Build tenant/owner/ACL/ABAC predicates before `LIMIT/OFFSET`; `COUNT`, facets, search suggestions, and aggregations must all operate on the authorized set.

### Search indexes and RAG

Indexes may store `owner_id`, `tenant_id`, and classification. However, **metadata indexes can become stale** after ownership transfer or ACL revocation. Search must restrict tenant and permissions under appropriate snapshot/consistency guarantees; never inject confidential chunks into prompts or logs before filtering. Even search results filtered in the UI can leak data if snippets or total hit counts are computed from unauthorized objects.

## 21. Cache and consistency after ownership transfer

A cached owner-based Permit can become invalid the moment ownership changes:

```text
t1: Lan is owner of D42; Cache["Lan:D42:update"] = PERMIT.
t2: Admin transfers owner to Minh.
t3: Lan uses stale cached Permit to update.
```

Without proper invalidation/freshness, someone who lost ownership can still modify the object.

A cached authorization decision may need to key on:

```text
tenantId + tenantPrincipalId + action + resourceId
  + ownerVersion + ACLVersion + membershipVersion
  + policyVersion + relevantContext
```

These are **key dimensions to consider**, not a sufficient formula for every application. If the owner resides in an external graph, a graph revision/consistency token may be needed. Role, classification, and state must also be factored in. **TTL/invalidation must meet permission revocation requirements**, especially for sensitive actions.

### Propagation impact when owner changes

- Old owner's cached `can_edit` must be invalidated.
- Cached `can_share` and `can_manage_acl` may change.
- "My documents" list/search results must update.
- Project owner lists, accountability reports, and workflow notifications may change.
- Queued background jobs may need to recheck owner/permissions.
- Graph tuple/ACL mirrors must sync with the source of truth.

**Never let a lost invalidation event keep an Allow alive indefinitely.** Use version fencing, short TTLs, rechecks, or stricter read consistency for high-risk actions.

## 22. Background jobs, service principals, and owner

A worker may run export/delete/migration tasks with broad DB credentials. If a job targets a document whose owner has changed, **worker permissions** and **initiator permissions** must be distinguished:

```json
{
  "jobType": "document_export",
  "tenantId": "tenant-A",
  "documentId": "doc-A-42",
  "initiatorActorId": "account-17",
  "initiatorTenantPrincipalId": "tp-A-17",
  "requestedAction": "document:export",
  "policyVersion": "export-v7",
  "idempotencyKey": "export-A-42-012"
}
```

This payload is an example and is **not trusted if placed directly onto the queue by a client**. The API must authenticate/authorize before creating the job and store details in a protected store. The worker must:

1. Authenticate its service identity and authorization to process the job type.
2. Look up the canonical job and verify message source, tenant, and scope.
3. Load current owner, ACLs, classification, and actual data.
4. Recheck initiator permissions/delegation per SLA at data-emission time.
5. Apply row/field filters rather than using worker privileges to bypass user permissions.
6. Write audit logs and release artifacts only through an authorized/TTL-bound download endpoint.

### Confused deputy

If a viewer submits a job `{"tenantId":"B","documentId":"secret","requestedBy":"admin"}` and the worker trusts the payload and exports the file as service admin, the worker has become a **confused deputy**. Owner must never be inferred from `requestedBy` or worker credentials.

### An owner can be a service, but still requires policy

If a document is auto-generated and owned by a service principal, a user must not call an API with `actor=service-owner` to seize control. Separate workload identity, owner relation, authorized executor, and explicit user delegation.

## 23. Download APIs, sharing, and ownership in object storage

A document attachment may reside at:

```text
private-storage/tenants/tenant-A/documents/doc-A-42/attachment-v2.pdf
```

**Tenant prefixes and paths containing owner IDs do not automatically grant access.** When issuing signed URLs:

- Resolve the attachment ID from trusted metadata within the tenant/document.
- Check `document:download` on the document/attachment.
- Verify owner/ACL/classification and current session/context.
- Have the server fetch the storage key from the DB; never let the client pick out-of-scope keys.
- Apply appropriate TTL and recipient bounds; audit if required.
- Account for revocation of issued URLs: a signed URL can remain usable until expiration.

An owner who downloaded a file prior to ownership transfer may still retain their downloaded copy; authorization cannot revoke copies already made. Design read, share, watermarking, and export permissions under this assumption instead of promising "revoking makes all copies vanish".

## 24. Ownership, Row-Level Security, and defense in depth

PostgreSQL RLS can add a tenant-level barrier, for example:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_boundary
ON documents
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

**This is only a tenant policy**, not an owner policy. An actor in tenant A could still query Minh's private documents if the application/DB lacks proper object-level checks. If adding owner-based RLS, determine:

- How does the DB know the **authenticated principal** via trusted server context?
- Is owner one grant path alongside ACLs/teams?
- Are there explicit denies, classifications, or states?
- Which APIs need different read/list vs. update policies?
- Are there `BYPASSRLS`/superuser DB roles or `SECURITY DEFINER` functions bypassing the policy?

With connection pooling, if using `set_config('app.tenant_id', ..., true)` and similar principal context, set them only from **trusted tenant context inside the same transaction**; never leak session variables from request A to request B. RLS **does not replace PEP/PDP**, especially for `transfer_ownership`, `share`, or worker exports.

## 25. Auditing and explaining ownership permission paths

An owner-change event should reveal **who acted, on which object, from whom to whom, why, and whether the operation actually executed**:

```json
{
  "eventType": "resource_ownership_transferred",
  "requestId": "req-842",
  "actorId": "account-31",
  "actorTenantPrincipalId": "tp-A-31",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "previousOwnerPrincipalId": "tp-A-17",
  "newOwnerPrincipalId": "tp-A-24",
  "action": "document:transfer_ownership",
  "policyVersion": "ownership-v10",
  "resourceVersionAfter": 9,
  "approvalReference": "approval-71",
  "decision": "PERMIT",
  "enforcementOutcome": "COMMITTED"
}
```

This is an **illustrative internal event**. Do not log raw JWTs/session tokens, full documents, confidential reasons, or unnecessary personal data. Resource IDs, transferees, and reason codes can themselves be sensitive; restrict audit viewers, retention, and export permissions.

### Distinguishing decision from enforcement

- **Decision audit:** PDP returned Permit/Deny/Indeterminate for the exact subject/action/resource/context.
- **Ownership mutation audit:** Whether the owner column/graph relation actually changed, at which version, and commit outcome.
- **Permission impact audit:** Effective permissions of old/new owners or affected groups per policy.
- **Policy change audit:** Who modified the rules governing what owners may do, when, and under which approval.

A `decision=DENY` entry offers no protection if code already changed the owner beforehand. Tests must inspect **database, graph tuples, queues, caches, and audit side effects**.

### Explaining "why was the user permitted?"

When Minh reads D42, the system can record the permission source `OWNER`, `ACL_EDITOR`, or `GROUP_VIEWER`. Avoid exposing sensitive grant/owner lists to users lacking `permission:inspect`. Permission to read an object does not implicitly grant permission to inspect the full ACL or ownership history.

## 26. Common vulnerabilities with resource owners

| Mistake | Scenario | Prevention |
| --- | --- | --- |
| **Trusting client-asserted ownerId** | Attacker sends `ownerId=me` to update | Load owner from trusted DB/PIP |
| **Confusing creator with owner** | Former creator keeps editing after transfer | Use current owner, store creator separately |
| **Owner = superuser** | Owner deletes document under legal hold | Action-specific policy + state/retention |
| **BOLA/IDOR** | Guessing ID to change owner/read private object | Tenant+object lookup, object-scoped PEP/PDP |
| **Cross-tenant ownership** | Assigning tenant B owner to doc A | Composite FK, validate target/tenant |
| **Account ID instead of tenant principal** | Tenant A role/owner used in B | Resolve principal in the exact tenant |
| **Mass assignment** | `PATCH /documents` includes `ownerId` | Field allowlist; dedicated transfer action |
| **Unauthorized transfer** | Viewer transfers D42 to themselves | `document:transfer_ownership` and object scope |
| **Invalid transfer target** | New owner revoked or in different tenant | Check status, scope, project, clearance |
| **Approval/SoD bypass** | User self-transfers to self-approve | Policy checks creator/history and SoD |
| **Last-owner removal** | Co-owner removes all remaining owners | Constraints/approvals preserving valid ownership |
| **Orphaned resource** | Owner leaves tenant, leaving no steward | Offboarding/reassignment workflow |
| **Stale owner cache** | Former owner reuses cached Permit | Entitlement/owner version, invalidation |
| **Transfer race/TOCTOU** | Two actors transfer owner simultaneously | Conditional update/transaction/recheck |
| **Graph/DB drift** | DB updates owner but tuple not synced | Source of truth, outbox, reconciliation |
| **List metadata leak** | Owner list filtered after LIMIT, tenant-wide count | Authorized set before pagination/count |
| **Worker confused deputy** | Viewer queues job running as service admin | Check initiator/scope and service identity |
| **Signed URL leak** | Former owner reuses long-lived link | TTL, download PEP/revocation design |
| **PDP fail-open** | Timeout treated as valid owner | Execute only on valid Permit |
| **Hidden ownership change** | Admin/superuser changes owner without audit | Mandatory auditing and security review |

## 27. Resource owner test matrix

Setup:

- Tenant A: Lan (`tp-A-17`, editor), Minh (`tp-A-24`, viewer), Hoa (`tp-A-31`, approver), An (`tp-A-40`, limited tenant admin).
- Tenant B has `tp-B-17`, the same account as Lan but only viewer role, and document `doc-B-1`.
- `doc-A-1` owner Lan, creator Lan, `DRAFT`; `doc-A-2` creator Lan but owner Minh, `DRAFT`; `doc-A-3` owner Lan but `PUBLISHED`; `doc-A-4` owner Lan, `RESTRICTED`/legal hold.
- Minh has an editor ACL on `doc-A-5` despite not being owner; a group has viewer permission on another document.
- Simulate PDP/PIP failures, owner transfer races, member revocation, stale caches, and export workers.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Lan updates `doc-A-1` in DRAFT, has action | Permit if all conditions met |
| 2 | Lan updates `doc-A-2` after ownership transferred to Minh | Do not use `created_by` for permission |
| 3 | Minh updates `doc-A-2` without update permission | Deny despite being owner |
| 4 | Minh has update action and owns `doc-A-2` | Permit when context/ABAC valid |
| 5 | Lan updates `PUBLISHED` `doc-A-3` | Deny if policy allows DRAFT only |
| 6 | Lan deletes `doc-A-4` under legal hold | Deny despite being owner |
| 7 | Lan reads `RESTRICTED` with insufficient clearance | Deny, do not return sensitive fields |
| 8 | Lan uses tenant A ownership on object B | Deny, do not apply A's role/grant |
| 9 | Account Lan is viewer in B while `tp-A-17` owns in A | Do not infer ownership in B |
| 10 | Client sends `ownerPrincipalId=Lan` to edit Minh's object | PEP reads owner from DB, Deny |
| 11 | Client sends `createdBy=Lan` | Does not affect current owner |
| 12 | PATCH updating title includes `ownerPrincipalId` | Reject/ignore field, owner unchanged |
| 13 | Viewer calls `document:transfer_ownership` | Deny, owner unchanged |
| 14 | Owner transfers per policy to active principal in A | Succeeds when state/approval valid |
| 15 | Actor permitted to transfer D1 tries to transfer private D2 | Deny on object scope |
| 16 | Transfer owner to tenant B principal | Reject, composite FK protects |
| 17 | Transfer to REVOKED principal in A | Deny, do not create inactive owner per policy |
| 18 | Self-transfer when not owning the object | Cannot claim ownership |
| 19 | Transfer owner to another user lacking clearance | Deny or require approval per policy |
| 20 | Owner transfers but document version already changed | Conflict/abort; do not overwrite |
| 21 | Two concurrent transfers from same owner/version | No lost update, at most one valid outcome |
| 22 | Actor revoked while waiting for approval | Recheck at commit, reject stale Permit |
| 23 | Unaccepted offer–accept | Old owner stays active per policy, target not owner |
| 24 | Accept expired or cancelled offer | No transfer |
| 25 | User other than target accepts transfer | No transfer |
| 26 | Replay transfer acceptance after owner changed again | Do not transfer twice |
| 27 | Creator tries to use `created_by` to self-approve | SoD cannot be bypassed |
| 28 | Co-owner tries to remove the last owner | Blocked by ownership invariant |
| 29 | Owner leaves tenant | No Permit for revoked principal, reassignment workflow |
| 30 | System/service owner | Do not let user impersonate service actor |
| 31 | Folder owner differs from child document owner | Do not treat parent owner as child owner |
| 32 | Moving D42 between projects alters inherited permissions | Check move action and source/target scopes |
| 33 | Minh is not owner but has editor ACL on D5 | ACL path evaluated, not blocked just for non-owner |
| 34 | Direct owner removed while editor grant remains | Effective permissions computed accurately across paths |
| 35 | List "My documents" after transfer | Old/new owners see updated results upon cache refresh |
| 36 | List contains unauthorized private objects | Do not leak items, counts, or search facets |
| 37 | Export requires separate action | Read-only owner cannot export without export permission |
| 38 | Sensitive field `personal_id` | Not exposed merely because actor is owner |
| 39 | Graph owner tuple stale after DB transfer | Do not allow access beyond consistency SLA |
| 40 | Former owner's cached `canEdit` | No Permit after revocation per policy |
| 41 | Export worker runs after owner/permission changed | Recheck initiator/scope before generating artifact |
| 42 | Client swaps storage key to tenant B file | Do not issue signed URL |
| 43 | PDP timeout or malformed response | No unauthorized transfer/edit/read |
| 44 | PIP fails to return required owner | Do not default to `owner=currentUser` |
| 45 | Audit transfer | Records actor, old/new owner, tenant, resource, version, outcome |
| 46 | Transfer returns Deny | No unauthorized DB, graph, ACL, queue, or outbox changes |
| 47 | Policy changes owner permissions | Regression tests catch unintended escalation from read to share/delete |
| 48 | Internal support transfers ownership without approval | Deny under dedicated admin/break-glass policy |

### Invariants to verify with property-based testing

```text
Invariant 1:
  IsOwner(subject, resource)
  does not imply CanPerform(subject, ANY_ACTION, resource).

Invariant 2:
  resource.tenant != subject.effectiveTenant
  => no Permit under standard tenant-isolation policy.

Invariant 3:
  ClientBody.ownerId != AuthoritativeResource.ownerId
  => decision is unaffected by client body.

Invariant 4:
  OwnershipTransfer without action permission/grantable scope
  => document.owner remains unchanged.

Invariant 5:
  Resource owner/version changes between evaluation and commit
  => write must revalidate or abort.

Invariant 6:
  created_by remains unchanged across ownership transfer,
  except for a separately governed data migration policy.

Invariant 7:
  Inactive/revoked owner
  => owner relation does not bypass membership/account policy.

Invariant 8:
  DENY/timeout/invalid decision
  => protected side effects and protected data release = 0.
```

For each test, verify **HTTP response, DB owner/created_by/version, relationship graph, queue/outbox, cache, exported files, signed URLs, and audit logs**. Simply asserting HTTP `403` is insufficient if the owner was mutated before the backend returned the error.

## 28. Case study: transferring owner through a regular update

A development team wrote:

```ts
async function updateDocument(req, res) {
  const user = requireLogin(req);
  const document = await db.documents.findById(req.params.id);

  if (document.createdBy === user.id ||
      user.roles.includes("admin")) {
    await db.documents.update(document.id, req.body);
    return res.json({ success: true });
  }

  throw new ForbiddenError();
}
```

Identify the flaws:

1. **Using `createdBy` instead of current owner:** former creator can still edit after transfer.
2. **Unscoped admin role:** an admin in tenant A can edit objects in B.
3. **Looking up object by ID alone:** lacks tenant binding, vulnerable to cross-tenant BOLA.
4. **Trusting raw body on update:** caller can overwrite owner, tenant, classification, ACL.
5. **No action separation:** updating title and transferring owner require different permissions.
6. **Ignoring state and legal hold:** published or held documents can still be modified.
7. **Ignoring object ACL/ABAC:** valid collaborators may be wrongly denied, unauthorized principals wrongly allowed.
8. **Not checking active principal:** valid token of a user who left the tenant can still be used.
9. **No TOCTOU protection:** owner/state changes between check and write.
10. **No audit/version/outbox:** impossible to trace who changed ownership or permissions.
11. **No field-level checks:** updates and responses can expose sensitive metadata.

### Alternative design

```text
PATCH /tenants/:tenantId/documents/:id
  -> document:update
  -> check current owner/ACL, role, tenant, ABAC/state
  -> allowlist editable content fields
  -> conditional write on version/tenant/state

POST /tenants/:tenantId/documents/:id/transfer-ownership
  -> document:transfer_ownership
  -> check grantable actor, old owner, active target, SoD/approval
  -> atomic ownership update + audit/outbox
```

Both paths should rely on **one consistently governed policy**, while using distinct actions. The frontend can hide the Transfer button for viewers; the backend **must still enforce permissions independently** on every request.

## 29. Resource owner design and operations checklist

- Have you defined **current operational owner** distinctly from `created_by`, assignee, custodian, data owner, and approver?
- Is the owner a tenant principal, team, or organization? Are IDs and types bound to the exact tenant?
- Have you specified **which actions** the owner may perform, rather than `isOwner => allow all`?
- Are RBAC action permissions, ABAC classification/state, ACL/ReBAC, and context checked **alongside ownership**?
- Are object/owner/tenant loaded from the source of truth rather than trusting client-sent `ownerId`/`tenantId`?
- Is the owner field protected by composite FKs and business validators (status/tenant/project)?
- Is `created_by` stored separately and immutable across transfers per policy?
- Does resource creation verify parent/project scope and assign the initial owner by server rules?
- Does owner transfer have a dedicated action, target validation, approval/acceptance/SoD, and anti-replay?
- Do transfers use conditional updates/transactions/versions, auditing, and durable invalidation?
- Is there an orphan/reassignment workflow when an owner leaves the tenant or is suspended?
- For multiple owners, are there primary/last-owner rules and conditions for adding/removing owners?
- Do ReBAC owner tuples/ACL mirrors have a source of truth, consistency tokens, and outbox/reconciliation within SLA?
- Do list/search/COUNT/export filter properly by owner/ACL/tenant and field policy before pagination?
- Do `PERMIT` caches include principal/tenant/action/resource/owner version and handle revocation?
- Do background jobs, storage signed URLs, download PEPs, and service principals preserve initiator/scope?
- Does auditing distinguish decision, mutation commit, old/new owner, policy version, and side effects?
- Do tests cover BOLA/IDOR, cross-tenant, mass assignment, owner races, stale caches, self-grants, orphans, and PDP failures?

## Summary

A **resource owner** is a relationship/attribute identifying the **current owner of the exact resource**, not the original creator and **not omnipotent privilege**. In authorization, ownership helps determine which objects may be read, edited, or managed, but the final decision must still combine **tenant-scoped principal, action permissions, ACL/ReBAC, ABAC, state, classification, context, and mandatory denies/obligations**. Systems must source ownership from **trusted data**, protect owner changes with **dedicated actions, target validation, and transaction/TOCTOU safeguards**, and recompute effective permissions when personnel move, groups change membership, or data transfers owners. Only by combining tenant-scoped schemas, server-side PEPs, cache/graph consistency, auditing, and side-effect-verifying negative tests can we enforce **least privilege, deny by default, and object-level authorization** without opening privilege-escalation paths through ownership.
