# Permission Catalog — The Directory of Permissions in an Authorization Model

## Learning Objectives

After this lesson, learners can:

1. Explain what a **permission catalog** is and distinguish the catalog from **roles**, **role assignments**, **policies**, **grants**, and Permit/Deny decisions.
2. Design clean permission IDs with clear **action, resource type, scope, business impact, and sensitivity level**, never confusing read permission with data export, sharing, or ownership transfer.
3. Use the catalog to build RBAC while adding ABAC, object-level relationships, and tenants when rendering decisions for each request.
4. Define a permission governance workflow: proposal, review, versioning, deployment, revocation, replacement, and auditing.
5. Implement a registry and server-side permission checks following **explicit allow / deny by default**, accompanied by tests ensuring no unauthorized access is opened.

## 1. What Is a Permission Catalog?

A **permission catalog** is a governed, well-defined directory of the **protected operation types** that a system understands and can control. Each entry has a stable identifier (*permission ID*), business meaning, associated resource, and usage rules.

In a document management SaaS application, a few permissions are:

- `document.read`: request reading permitted document content.
- `document.update`: request editing eligible content fields of a document.
- `document.share`: request modifying sharing relationships of a document.
- `document.transferOwnership`: request changing a document's owner.
- `attachment.download`: request downloading an attached file.
- `report.export`: request exporting a dataset.

The catalog **does not state which user already holds access**. It only defines **which permissions exist in the system, what each means, and where it must be enforced**. Whether a specific user may perform an operation still depends on subject, roles/grants, resource, tenant, context, and active policies.

### A Permission Differs from an Authorization Decision

| Concept | What does it describe? | Example |
| --- | --- | --- |
| **Permission definition** | Protected action type | `document.update` |
| **Permission catalog** | Directory of permissions and metadata | List of `document.read`, `document.update`, `document.share`... |
| **Role** | Collection of permissions grouped by function | `editor` contains read/update request rights |
| **Role assignment** | Who holds a role within which scope | Minh has role `editor` in tenant `T-A` |
| **Object grant / relationship** | Concrete relation between subject and resource | Minh is owner of `D-1` or project editor of `P-7` |
| **Policy** | Permit/Deny conditions over subject–action–resource–context | Active editor edits only draft documents they own |
| **Decision** | Evaluation result for a specific request | `Permit` or `Deny` |
| **Enforcement** | Server behavior based on the decision | Reject update when lacking Permit |

For example, Minh has the editor role in `T-A` and `document.update` permission, yet that does not mean Minh can edit Lan's document `D-2`. If policy requires ownership, the PDP still returns Deny for that request.

**Authentication** answers who the caller is. **Authorization** answers which action they may perform on which object under which circumstances. The permission catalog belongs to **authorization capability design**, not authentication.

## 2. Why Does a System Need a Unified Catalog?

Without a catalog, development teams often invent ad-hoc strings in code:

~~~text
canEditDoc
edit_document
document:write
updateDocument
manageFiles
DOC_EDITOR
~~~

They may mean the same thing, different things, or different scopes without anyone knowing for sure. Consequences:

- **Lack of control:** new endpoints omit permissions or inherit overly broad rights.
- **Inconsistency:** REST requires `document.update` while a GraphQL mutation checks only `document.read`.
- **Over-privileging:** the `editor` role inherits share, delete, or export via a vague `manage` group.
- **Hard to review:** administrators do not know which actual operations a permission allows.
- **Hard to change:** renaming permissions breaks policies, tokens, role mappings, or historical audits.
- **Hard to audit:** there is no canonical list to determine which sensitive permissions are granted, used, or missed.

The catalog serves as a **shared contract** across product, engineering, security, operations, and QA. However, a catalog does not protect data by itself; every access path still requires a PEP enforcing permissions properly.

## 3. Modeling Permissions by Action and Resource

An easy-to-read naming pattern is:

~~~text
<resource-type>.<business-action>

document.read
document.update
document.share
document.transferOwnership
invoice.approve
member.invite
role.grant
~~~

In this Markdown, `<` and `>` illustrate segments of the naming rule; they are not required characters inside permission IDs.

Chosen names must be **stable, consistent, and traceable in meaning**. A project may use `document:read` instead of `document.read`; there is no need to force one universal separator on all systems.

### Three Levels to Distinguish

1. **Permission ID:** `document.update` — the controlled logical operation.
2. **Resource instance:** `D-1` — the specific document the user wants to edit.
3. **Policy constraints:** tenant, owner, status, field allowlists, step-up, and other rules.

Normally, **do not create permission IDs per individual document**, like `document.D-1.update` or `document.D-2.update`. Documents belong in request data and object-level relationships. Avoid creating a role or permission definition per resource when action semantics are identical.

### Do Not Merge Actions with Different Risk Levels

| Permission | Business action | Risk if merged into an overly broad permission |
| --- | --- | --- |
| `document.read` | View content and allowed fields | Reading all sensitive fields of a resource |
| `document.update` | Edit allowed content | Overwriting owner, tenant, or status via mass assignment |
| `document.delete` | Delete document per retention rules | Loss of critical data |
| `document.share` | Share document with another subject | Creating out-of-scope access paths |
| `document.transferOwnership` | Change owner | Altering the basis for future authorization |
| `document.approve` | Approve business status | Bypassing approval workflows and separation of duties |
| `attachment.download` | Download file attached to document | Extracting files when only permitted metadata |
| `report.export` | Export multiple resources | Exposing a large dataset or persistent output files |
| `role.grant` | Grant roles to others | Privilege escalation or tenant takeover |

`document.read` **does not automatically unlock** `attachment.download` or `report.export`; `document.update` does not automatically permit `document.share` or `document.transferOwnership`.

Actions named `manage` or wildcards like `document.*` should exist only if **all child permissions and obligations** are explicitly defined, have an approving owner, and have tests preventing unintended expansion. Never assign wildcards as a shortcut to avoid designing a catalog.

## 4. What Metadata Belongs in Each Catalog Entry?

Each permission needs enough metadata for review, enforcement, and operations.

| Attribute | Purpose | Example |
| --- | --- | --- |
| `id` | Unique, stable identifier | `document.share` |
| `description` | Clear business meaning | "Share document with valid recipients" |
| `resourceType` | Protected object type | `document` |
| `action` | Standardized action | `share` |
| `riskLevel` | Sensitivity for review, not an automatic grant condition | `high` |
| `scopeKinds` | Grant/role scopes supported by the system | `tenant`, `project`, or `resource` |
| `conditions` | Mandatory policy attributes | active membership, owner, draft, step-up |
| `obligations` | Actions required on Permit | mandatory audit |
| `enforcementPoints` | Where requests must be intercepted | REST handler, GraphQL resolver, worker |
| `ownerTeam` | Team accountable for permission semantics | Document Platform |
| `lifecycleStatus` | Definition lifecycle state | proposed/active/deprecated/retired |
| `introducedIn` | Version where permission appeared | `authz-policy-v3` |
| `replacement` | Replacement permission when deprecated | `document.updateContent`, if any |

**Catalog metadata does not mean a PDP automatically understands all those fields.** For example, `riskLevel=high` tightens review workflows, yet does not block requests unless policy reads that field. `scopeKinds` lists designed scope types; it is not proof that a user belongs to those scopes.

### Readable Documentation Catalog Example

| Permission ID | Conceptual scope | Typical grant conditions | Illustrative risk level |
| --- | --- | --- | --- |
| `document.read` | One document | Active member in same tenant; restricted needs matching relation | Medium |
| `document.update` | One document | Active editor, owner or project grant, draft status | High |
| `document.share` | Document + recipient | Owner, valid recipient, step-up/audit | High |
| `document.transferOwnership` | Document + new owner | Dedicated transfer permission; both subjects valid | High |
| `attachment.download` | One attachment | Download permission and parent document relation | High |
| `report.export` | Set of resources | Export permission and filtered scope | High |
| `role.grant` | Assignment in tenant | Admin with role-grant permission and grantable limits | Critical |

Risk levels are **illustrative application assessments**, not a universal industry ranking.

## 5. From Business Requirement to a New Permission

Suppose the product adds a **transfer document ownership** feature. Developers should not reuse `document.update` merely because the API uses HTTP `PATCH`.

### Step 1 — Describe the Business Requirement

Ask: Who can transfer ownership? To whom? When? Can ownership transfer across two tenants? Are approvals or notifications required? Are history and revocation needed?

### Step 2 — Create a Dedicated Named Permission

Propose `document.transferOwnership`. Explicitly define that it guards **an ownership change**, excluding granting roles, changing tenants, or public sharing.

### Step 3 — Define Policy

Example policy:

~~~text
PERMIT document.transferOwnership IF
  authenticated(subject)
  AND activeMembership(subject, document.tenantId)
  AND subject has transferOwnership permission in exact tenant
  AND document.status is in a transferable state
  AND newOwner has valid membership in same tenant
  AND context.stepUpSatisfied
  AND no mandatory blocking policy Denies

DEFAULT: do not execute
~~~

`document.tenantId` and memberships must come from trusted sources; client-supplied `newOwnerId` is merely a target parameter requiring verification. Never use a permission name to skip tenant or ownership checks.

### Step 4 — Identify Enforcement Points

Every route/mutation/command handling ownership transfer must invoke enforcement; the repository must update conditionally and write audits. Never allow `document.update` to directly mutate `ownerId`.

### Step 5 — Review and Test

Create test cases for valid access, missing permission, cross-tenant, invalid new owner, locked document, expired step-up, PDP/PIP failures, duplicate requests, and concurrent modifications.

### Step 6 — Version/Rollout

Add the new permission in a state **not auto-assigned to existing roles**. Policy administrators decide which roles may carry the new permission; each role mapping undergoes review. A new endpoint without a Permit rule must deny by default.

## 6. Relationship Between Catalog, RBAC, ABAC, and Object-Level Access

The catalog provides the **permission vocabulary**. RBAC/ABAC/ReBAC use that vocabulary to decide access on requests.

~~~mermaid
flowchart TD
    C["Permission catalog: defined actions"] --> P["Policy / PDP"]
    R["Role-permission mapping (RBAC)"] --> P
    M["Tenant membership / assignment"] --> P
    O["Owner / project relationship / ACL"] --> P
    A["Resource status, limits, step-up (ABAC)"] --> P
    Q["Request: subject + action + resource + context"] --> P
    P --> D{"Final decision?"}
    D -->|Valid Permit| E["PEP executes within scope"]
    D -->|Deny / error / not applicable| F["PEP blocks, audits"]
~~~

Suppose the editor role has `document.update` in tenant `T-A`. When Minh edits `D-1`:

- **Catalog:** `document.update` is a valid action.
- **RBAC:** the editor role in `T-A` has permission to request this action.
- **Tenant isolation:** `D-1` truly belongs to `T-A` and Minh's membership in `T-A` is active.
- **Object-level:** Minh owns `D-1` or holds a project grant per policy.
- **ABAC:** `D-1` is in draft; if restricted, step-up must be satisfied.
- **PDP:** combines conditions to render the final decision.
- **PEP:** modifies only eligible fields while Permit and write guards remain valid.

**Having a permission in a role is only a necessary condition in this model, not automatically a sufficient one.**

### Tenant Scope Differs from Permission Type

Two users in two tenants can both hold the editor role and `document.update`. That does not mean they share resource scope. Assignments must include tenant:

~~~text
Role definition:
  editor -> document.read, document.update

Role assignment:
  (Minh, T-A, editor)
  (Hoa, T-B, editor)

Request:
  (Minh, document.update, D-9 in T-B)
Result:
  Deny due to no matching membership/assignment in T-B.
~~~

Do not create new permissions `document.update.T-A` and `document.update.T-B` just because tenants differ, unless a product has a specialized requirement with genuinely different permission semantics and explicit design. Mixing tenants into every permission ID causes **permission explosion**, just like role explosion.

### Resource-Level Grants

When a user is shared an individual document, do not invent a new permission definition `document.D-9.read`. Keep `document.read` and store a resource-level grant:

~~~text
Grant: user Lan has viewer relationship on document D-9 in T-A
Policy: document.read Permit if tenant membership is valid
        AND (document is normal per general rule OR valid viewer grant).
~~~

Define who can **create grants** and who can **revoke grants** via a separate permission, such as `document.share`; never assume read permission includes granting read access to others.

## 7. Illustrative Registry/Manifest for a Permission Catalog

A catalog should have a **versioned source of truth**. This can be YAML/JSON in a repository, database tables, or an appropriate policy administration tool. The example below is a **descriptive manifest**, not an executable syntax accepted directly by every engine.

~~~yaml
catalogVersion: 3
permissions:
  - id: document.read
    resourceType: document
    action: read
    description: Read document content within permitted scope
    riskLevel: medium
    scopeKinds: [tenant, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-detail-api, document-list-query]

  - id: document.update
    resourceType: document
    action: update
    description: Edit allowed document content fields
    riskLevel: high
    scopeKinds: [tenant, project, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-update-api, document-command-service]

  - id: document.share
    resourceType: document
    action: share
    description: Modify document sharing relationships
    riskLevel: high
    scopeKinds: [tenant, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-sharing-api]

  - id: role.grant
    resourceType: tenant-role-assignment
    action: grant
    description: Assign roles within a tenant per delegation policy
    riskLevel: critical
    scopeKinds: [tenant]
    ownerTeam: identity-security
    status: active
    enforcementPoints: [role-assignment-service]
~~~

### Criteria for a Good Registry

1. No two permission IDs collide.
2. IDs and meanings are clear; avoid undocumented `manage_all`.
3. Every permission has an owner and lifecycle status.
4. Action/resource types follow the same conventions as APIs and policies.
5. Changes in meaning that **expand permissions** must be reviewed as security changes, not harmless doc edits.
6. When renaming or deprecating, plan migrations for role mappings, policies, audits, and dependent clients.
7. Unknown or retired permissions never grant access by default.

## 8. Data Model for Managing Catalog and Role-Permissions

In a simple RBAC model, separate tables can hold **permission definitions**, **role–permission mappings**, and **role assignments**.

~~~sql
-- Permission catalog: actions recognized by the system.
CREATE TABLE permission_catalog (
    permission_id TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    action_name TEXT NOT NULL,
    description TEXT NOT NULL,
    risk_level TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL
        CHECK (lifecycle_status IN ('active', 'deprecated', 'retired'))
);

-- Functional role definitions; shared across tenants in this example.
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL
        REFERENCES permission_catalog(permission_id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
        REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

**Schema is illustrative only.** Production requires custom tenant-role management policies if supported, constraints on role-grant privileges, versioning, timestamps, auditing, soft-delete/revocation, and indexes. A foreign key to `permission_catalog` does not guarantee the permission is `active` or that policy permits the action on the resource.

### Checking RBAC Conditions in the Resource's True Tenant

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
JOIN permission_catalog AS p
  ON p.permission_id = rp.permission_id
WHERE m.user_id = :authenticated_subject_id
  AND m.tenant_id = :resource_tenant_id
  AND m.status = 'active'
  AND p.permission_id = :canonical_permission_id
  AND p.lifecycle_status = 'active'
LIMIT 1;
~~~

This query verifies that **the permission exists in an active role within the tenant**, yet does not prove access to a **specific resource**. `document.update` still needs owner/grant, status, field, and context checks; `invoice.approve` also requires monetary limits and separation of duties.

### Never Let Users Self-Grant Permissions

Operations modifying `roles`, `role_permissions`, `tenant_role_assignments`, and ACLs/resource grants must go through dedicated permissions like `role.grant` or `policy.manage` evaluated in the proper scope, with approval and audit. Never allow `PATCH /users/:id` to let users inject `role_id=tenant_admin` or send JSON `permissions=["role.grant"]` and trust it.

## 9. TypeScript: Typed Catalog and Standard Action Mapping

An in-code registry eliminates ad-hoc permission strings and supports development-time reviews.

~~~ts
const PERMISSIONS = {
  "document.read": {
    resourceType: "document",
    risk: "medium"
  },
  "document.update": {
    resourceType: "document",
    risk: "high"
  },
  "document.share": {
    resourceType: "document",
    risk: "high"
  },
  "attachment.download": {
    resourceType: "attachment",
    risk: "high"
  },
  "report.export": {
    resourceType: "report",
    risk: "high"
  },
  "role.grant": {
    resourceType: "tenant-role-assignment",
    risk: "critical"
  }
} as const;

type PermissionId = keyof typeof PERMISSIONS;

function isKnownPermission(value: string): value is PermissionId {
  return Object.prototype.hasOwnProperty.call(PERMISSIONS, value);
}

// Server determines the action corresponding to an endpoint/command.
function permissionForDocumentCommand(
  command: "read" | "update" | "share"
): PermissionId {
  switch (command) {
    case "read": return "document.read";
    case "update": return "document.update";
    case "share": return "document.share";
  }
}
~~~

**Important:** the registry's `risk` metadata is not permit logic. A syntactically valid permission still **grants the user nothing**; policies and memberships/grants must be evaluated at request time.

`isKnownPermission` only checks whether the ID exists in the object; enforcing active/deprecated/retired lifecycle rules requires integrating catalog lifecycle state from the data store/manifest and deployment policy.

### Policy Example with Tenant and Object-Level Permissions

Hypothetical application:

- `viewer` has `document.read`;
- `editor` has `document.read` and `document.update`;
- `owner` is a **relationship to a document**, not a tenant-wide role name in this example;
- `document.update` is only for active editors who own a draft document.

~~~ts
type Role = "viewer" | "editor";
type Action = "document.read" | "document.update";

type Subject = { id: string; authenticated: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};
type Decision =
  | { effect: "Permit"; permissionId: Action }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Record<Role, readonly Action[]> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

function decideDocumentAccess(input: {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
}): Decision {
  const { subject, action, resource, membership } = input;
  const deny = (reasonCode: string): Decision =>
    ({ effect: "Deny", reasonCode });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (action !== "document.read" && action !== "document.update") {
    return deny("UNKNOWN_OR_UNSUPPORTED_PERMISSION");
  }
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (!ROLE_PERMISSIONS[membership.role].includes(action)) {
    return deny("ROLE_LACKS_PERMISSION");
  }

  if (action === "document.update") {
    if (resource.ownerId !== subject.id) {
      return deny("NOT_RESOURCE_OWNER");
    }
    if (resource.status !== "draft") {
      return deny("RESOURCE_STATE_BLOCKED");
    }
  }
  return { effect: "Permit", permissionId: action };
}
~~~

This function demonstrates **RBAC + ownership + tenant + status**. It does not allow `document.share` or `role.grant` even though those IDs appear in the registry: those actions **have no rule in this policy function**, so they require dedicated policies/PEPs and deny by default until defined.

In production, inputs must be runtime-validated, including `membership.role` and `resource` fields. If the PIP/database times out or attributes are missing, **fail closed** instead of filling default role/owner values to let the request pass.

## 10. Enforcing Permissions on the Server, Not Only in the UI

A document update endpoint must obtain identity from authentication, the resource from the database, and the permission from server mapping:

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Auth/db/response functions are illustrative interfaces.
  const actor = await requireAuthenticatedSubject(request);

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentById(documentId);
    if (!doc) return notFound();
    membership = await db.findMembership(actor.id, doc.tenantId);
  } catch {
    // Unable to load critical attributes => do not grant access.
    return serviceUnavailable();
  }

  const action = permissionForDocumentCommand("update");
  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action,
    resource: doc,
    membership
  });
  await auditAuthorizationDecision(actor.id, doc.id, action, decision);
  if (decision.effect !== "Permit") return forbidden();

  // Only update content fields; never let client alter owner/tenant/status.
  const changes = validateEditableFields(request);
  const updated = await db.updateOwnedDraftConditionally({
    documentId: doc.id,
    tenantId: doc.tenantId,
    ownerId: actor.id,
    expectedVersion: doc.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

This illustrative handler omits full exception handling; real code must ensure **PDP errors, mandatory audits, or transactions** never produce a Permit or let unauthorized side effects run. If auditing is a mandatory obligation, handle failures per policy contract.

### Preventing TOCTOU on Writes

Permissions can change between the moment the PDP returns Permit and the moment the database executes the update. Write-time conditions should bind tenant, owner, status, version, and active membership appropriately:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND rp.permission_id = 'document.update'
  )
RETURNING d.id, d.version;
~~~

If the SQL returns 0 rows, the action must not report success. Depending on isolation level and how memberships/roles are revoked, add transactions, locking, attribute versioning, or synchronization. **A single SQL statement alone does not solve all concurrent revocation cases.**

## 11. Catalog for Collection Reads, Data Fields, and Background Tasks

The catalog must cover not only single-resource CRUD, but also **indirect extraction or modification paths**.

### Detail Reads vs. Lists

`document.read` on one object does not automatically let a list query return every document. The catalog may reuse the read permission, yet list/search policies must enforce **per-resource filtering** or equivalent set-level rights prior to counting and pagination.

Example SQL for a policy: active viewers/editors in the tenant can read `normal` documents, while active owners can also read `restricted` ones:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
JOIN tenant_role_assignments AS a
  ON a.tenant_id = m.tenant_id
 AND a.user_id = m.user_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
 AND rp.permission_id = 'document.read'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_subject_id)
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

This example uses joins that can return duplicate rows if a user holds multiple roles granting `document.read`; real code must use `EXISTS`, `DISTINCT`, or another pattern so pagination and counts remain accurate. More importantly, all remaining read rules (sharing, project, field masking, state) must be enforced equivalently to the final policy.

### Data Fields

Permitting `document.read` **does not mean every field is readable**. Some systems need dedicated permissions like `document.readSensitive` or obligations to mask sensitive fields. Likewise, `document.update` only edits content fields; `ownerId`, `tenantId`, and `status=approved` require different actions and separate controls.

Choosing separate per-field permissions vs. ABAC/obligations depends on complexity and audit needs. Avoid creating a permission ID per column when columns share protection semantics and can use clear field-level policies.

### Downloads, Exports, and Background Jobs

- `attachment.download` must verify the actual file, parent document, and tenant before issuing a signed URL.
- `report.export` must determine the dataset the actor may export, when permissions are locked in, and output expiration.
- `export.download` can be a separate permission governing who downloads files generated by an earlier job.
- A worker service account with broad DB rights **must never use its technical privileges to bypass the requester's scope**.
- Bulk actions must evaluate each element or the entire set per the defined all-or-nothing/partial-success model.

## 12. Lifecycle of a Permission: Add, Modify, Deprecate, Retire

The permission catalog is a **living product**, not a one-time list generated and forgotten.

~~~mermaid
flowchart LR
    A["Proposed"] --> B["Reviewed"]
    B --> C["Active"]
    C --> D["Deprecated"]
    D --> E["Retired"]
    C --> F["New version / replacement"]
    F --> B
~~~

### 12.1. Creating a New Permission

Describe action/resource, risk level, owner, attribute sources, enforcement points, and test matrix. New permissions **must not auto-assign** to legacy roles simply because the product added a feature.

### 12.2. Modifying Permission Semantics

If `document.update` previously only edited title and content, and later becomes able to transfer ownership, that is a **critical privilege expansion**. Never silently alter definitions; create a dedicated `document.transferOwnership` permission, migrate policies, and review impact on existing assignments.

Editing a description without changing rights can be a metadata update; altering the action set, scope, or Permit rules must be reviewed as a security change.

### 12.3. Deprecating and Retiring

When replacing `file.manage` with `file.read`, `file.upload`, and `file.delete`:

1. Inventory which roles, policies, endpoints, jobs, and tokens currently use the old ID.
2. Define new mappings **without expanding privileges**; approve each permission by duty.
3. Run comparison tests across **old decision / new decision / business expectation**.
4. Gradually migrate role assignments and enforcement, monitoring discrepancies.
5. Mark deprecated, then retired once no valid path uses the old ID.
6. Preserve historical audit readability; never erase old meanings so logs become inexplicable.

`retired` means the permission is no longer used for granting new access under policy; stopping acceptance of old tokens/cached decisions requires an explicit handling plan.

### 12.4. Caching and Revocation

A permission newly removed from a role may not take effect immediately if PDPs cache decisions, tokens embed roles, or workers hold stale permission snapshots. Specify **TTL, invalidation, versioning, revocation events, and consistency levels**; sensitive actions like `role.grant` may require fresh decisions and forbid stale Permits.

## 13. Governing the Permission Catalog and Preventing Privilege Escalation

### Who May Edit the Catalog and Role-Permissions?

Editing the catalog or role–permission mappings can impact thousands of users. Separate responsibilities:

- **Proposer:** product/engineer describing the business need.
- **Reviewer:** security and resource owner assessing risk.
- **Approver:** authorized authority matched to risk level.
- **PAP / policy deployment system:** manages versioning, publishing, and rollback.
- **Operator:** monitors, audits, and handles incidents without self-elevating for quick fixes.

Permissions like `role.grant` or `permission.manage` must carry **strict self-protecting policies**. For instance, a tenant admin can only assign **grantable roles** within their own tenant, never assigning `superadmin` or granting permissions stronger than their own delegated authority.

### Never Trust Client-Declared Permissions

Example request body:

~~~json
{
  "documentId": "D-1",
  "permission": "role.grant",
  "role": "tenant_admin",
  "tenantId": "T-B"
}
~~~

Never treat a `permission` string sent by the browser as proof the user holds that permission. The server must authenticate the actor, determine the **canonical action from the endpoint/command**, load real resource and tenant data, evaluate policy, and then block or execute.

### Recording Audits

A catalog-change audit event might look like:

~~~json
{
  "event": "authorization.permission.updated",
  "permissionId": "document.share",
  "catalogVersionBefore": 2,
  "catalogVersionAfter": 3,
  "actorId": "admin-17",
  "approvedBy": "security-reviewer-9",
  "reason": "Add mandatory approval for external sharing",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

These IDs and timestamps are only examples. For live requests, audits should store subject/action/resource/tenant, policy version, effect/reason, and **execution outcome**. Never log tokens, secrets, or unnecessary customer data.

## 14. Common Catalog Design Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Using `manage_all` without specification | Over-privileging | Split actions with clear meanings |
| Reusing one ID for two business meanings | Wrong decisions or ambiguous audits | Unique registry, CI checks |
| Separate permission ID per tenant/project | Permission explosion | Scopes and object grants |
| Treating a permission as final Permit | Skips tenant/owner/status | Combine RBAC/ABAC/ReBAC policies |
| New endpoint lacks attached permission | Authorization bypass | Default deny, coverage tests |
| Auto-adding sensitive permissions to old roles | Unreviewed privilege expansion | Approvals and role-permission diffs |
| Admin role has all permissions via wildcard | Privilege escalation | Least privilege, controlled break-glass |
| Letting client send role/permission/owner | Permission spoofing | Server-verified attributes |
| `document.update` also edits owner/status | Mass assignment | Field allowlists and separate actions |
| Filtering UI with catalog without API checks | Direct API calls bypass authorization | Server-side PEPs on all paths |
| List/export ignores read permissions | Indirect data leakage | Row/field filters and export scope |
| Ignoring deprecated/retired lifecycle | Old permissions persist indefinitely | Versioning, rollout, and revocation |
| Allowing access on PDP/PIP failure | Fail-open | Execute only on trusted Permit |

## 15. Testing the Permission Catalog

### Catalog Integrity Tests

Automated checks during build or review:

1. Permission IDs are unique, follow conventions, and have descriptions.
2. Resource types, actions, risks, and statuses belong to intentional value sets.
3. Every permission in role mappings exists and is usable under its lifecycle status.
4. Every sensitive endpoint/command has an explicit permission mapping, never defaulting to `allow`.
5. New sensitive permissions are not auto-assigned to overly broad roles.
6. Renamed/deprecated permissions have migration plans and preserve historical audit readability.
7. Role hierarchies and wildcards (if any) do not grant unintended permissions.

### Test Matrix by Subject–Action–Resource–Context

Suppose:

- Minh is an active editor in `T-A`, owner of `D-1`.
- Lan is an active viewer in `T-A`, owner of `D-2`.
- Hoa is an active editor in `T-B`, owner of `D-3`.
- `D-1`: tenant `T-A`, draft.
- `D-2`: tenant `T-A`, draft.
- `D-3`: tenant `T-B`, draft.
- `D-4`: tenant `T-A`, owner Minh, approved.

| Request | Expected result | Reason |
| --- | --- | --- |
| Minh reads `D-1` | Permit | Active editor, same tenant |
| Minh edits `D-1` | Permit | Active editor, owner, draft |
| Lan reads `D-1` | Permit | Active viewer, same tenant, per normal read policy |
| Lan edits `D-2` | Deny | Viewer lacks update permission |
| Minh edits `D-2` | Deny | Has role but not owner |
| Minh edits `D-4` | Deny | Document is already approved |
| Hoa edits `D-1` | Deny | Role in `T-B` has no effect in `T-A` |
| Minh calls `document.share` with only update right | Deny | Share permission must be granted separately |
| Minh calls `document.transferOwnership` lacking policy | Deny | Unknown/unimplemented action grants no access |
| Stranger sends `permission=role.grant` in body | Deny | Client cannot self-grant permissions |
| PDP timeout when Minh edits `D-1` | Not executed | No final Permit |
| Minh's membership is suspended | Deny | No longer has active membership |
| Editor gets Permit yet `D-1` version changes before SQL | Conflict/not updated | Authorization differs from execution outcome |

### Short Policy Unit Tests

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const subject: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh", tenantId: "T-A",
  role: "editor", status: "active"
};
const document: Document = {
  id: "D-1", tenantId: "T-A",
  ownerId: "minh", status: "draft", version: 1
};

test("editor can edit draft they own", () => {
  const decision = decideDocumentAccess({
    subject,
    action: "document.update",
    resource: document,
    membership
  });
  assert.equal(decision.effect, "Permit");
});

test("permission in catalog does not mean automatically granted", () => {
  const decision = decideDocumentAccess({
    subject,
    action: "document.share",
    resource: document,
    membership
  });
  assert.equal(decision.effect, "Deny");
});

test("wrong owner, wrong tenant, or wrong state is denied", () => {
  for (const resource of [
    { ...document, ownerId: "lan" },
    { ...document, tenantId: "T-B" },
    { ...document, status: "approved" as const }
  ]) {
    assert.equal(
      decideDocumentAccess({
        subject, action: "document.update",
        resource, membership
      }).effect,
      "Deny"
    );
  }
});

test("unrecognized action is denied by default", () => {
  assert.equal(
    decideDocumentAccess({
      subject, action: "document.unknown",
      resource: document, membership
    }).effect,
    "Deny"
  );
});
~~~

These tests only prove the **policy function**. Integration tests must call real APIs and inspect databases, object storage, queues, and audits: a Denied request must never modify records, create grants, issue signed URLs, or run unauthorized jobs.

## 16. Applied Exercise: Designing a Catalog for an Invoicing App

An invoicing application has:

- Employees create and view their own invoices in a tenant.
- Accountants edit `draft` invoice details.
- Managers approve `pending` invoices within limits, cannot approve invoices they created.
- Tenant admins invite members and assign certain delegated roles, **not** superadmin.
- Someone allowed to read invoices is not necessarily allowed to export summary reports or download attachments.

### Requirements

1. Create a list of clearly meaningful permission IDs instead of `invoice.manage`.
2. Distinguish the permission catalog from role–permission mappings.
3. Select non-role policy conditions for `invoice.approve`.
4. Propose a sensitive permission requiring separate review.
5. List three tests when adding `invoice.export` to ensure existing roles do not gain unintended rights.

### Suggested Solution

| Permission ID | Meaning | Example roles eligible for consideration |
| --- | --- | --- |
| `invoice.create` | Create invoice in valid tenant/project | Employee |
| `invoice.read` | Read invoices within allowed scope | Employee, Accountant, Manager |
| `invoice.updateDraft` | Edit permitted draft fields | Accountant |
| `invoice.submit` | Submit invoice for approval | Employee or owner per policy |
| `invoice.approve` | Approve pending invoice | Manager |
| `invoice.reject` | Reject invoice per workflow | Manager |
| `invoice.export` | Export permitted set of invoices | Dedicated export role or controlled grant |
| `invoice.attachmentDownload` | Download valid attachment | Eligible role per policy |
| `member.invite` | Invite member into tenant | Tenant admin |
| `role.grant` | Assign roles within delegated authority | Restricted tenant admin |

The `invoice.approve` policy must check **active membership in the exact tenant**, manager role, pending invoice, server-verified limit, non-self-approval (`invoice.createdBy != actor.id`), and additional workflow conditions. The catalog only identifies the action; it does not enforce those conditions on its own.

When adding `invoice.export`, three key tests:

1. A role holding only `invoice.read` **cannot** export data.
2. Export includes only invoices within the permitted tenant/resource set; neither counts nor output files leak another tenant's data.
3. On PDP/PIP failure, the permission does not default to Permit and creates no export job or unauthorized file.

## 17. Checklist for Completing a Permission Catalog

- [ ] Every permission has a stable ID, resource/action, and clear business meaning.
- [ ] The catalog is not confused with role assignments, policies, or Permit decisions.
- [ ] Sensitive actions like share, export, delete, transferOwnership, and role.grant have separate permissions where needed.
- [ ] Role–permission mappings have owners and review workflows; new permissions are not auto-assigned to old roles.
- [ ] Tenants are enforced in assignments/resources; permissions are not system-wide by default.
- [ ] Object-level grants/relationships and ABAC handle owner, project, status, limits, and step-up.
- [ ] Unknown, deprecated/retired, or unimplemented permissions are not permitted by default.
- [ ] UI, REST, GraphQL, services, workers, attachments, and exports all enforce exact scope.
- [ ] Never trust client-declared `permission`, `role`, `tenantId`, or `ownerId`.
- [ ] Tests cover Permit/Deny, cross-tenant, ownership, PDP/PIP failures, TOCTOU, bulk, and side effects.
- [ ] Catalog and role mappings have versioning, auditing, migration/rollback plans, and cache revocation.
- [ ] Authority to edit the catalog, role–permissions, and grants is governed by dedicated policies.

## 18. Key Takeaways

**A permission catalog is the canonical map of actions requiring protection**, not a list of permissions already granted to a user. A well-structured catalog gives every permission a **clear identifier, consistent business scope, owner, lifecycle status, and enforcement points**. Roles may contain permissions, yet request decisions must still evaluate **subject – action – resource – context**, encompassing RBAC, ABAC, object-level permissions, and tenants. **Only a trusted final Permit may be executed by the server-side PEP**; unknown permissions, missing policies, missing data, or evaluation errors must **deny by default**. Governing, versioning, testing, and auditing the catalog allow features to expand without accidentally expanding privileges.
