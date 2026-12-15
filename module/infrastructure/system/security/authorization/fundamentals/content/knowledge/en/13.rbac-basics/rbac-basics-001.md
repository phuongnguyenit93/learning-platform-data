# What Is a Role in RBAC?

A document management application has three groups of needs: employees who view documents, editors who update documents, and approvers who review and approve documents. If an administrator assigns individual permissions directly to each employee, the number of permission bindings grows rapidly, making auditing difficult and over-provisioning likely. Instead, the application defines **roles** such as **Viewer**, **Editor**, and **Approver**, configures permissions for each role, and then assigns the appropriate roles to users.

That is the core idea of **Role-Based Access Control (RBAC)**. However, having the Editor role in tenant T-ALPHA does not automatically allow editing documents in tenant T-BETA. Even within the same tenant, a locked document or a user without a relationship to the document may still be denied. **A role is one input to an authorization decision**, not a passkey to every resource.

This lesson belongs to the **RBAC Fundamentals** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects roles to the **subject – action – resource – context** model; distinguishes authentication from authorization; applies RBAC alongside ABAC, object-level permissions, and tenancy; covers server-side enforcement; and addresses role management, auditing, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a role and distinguish it from a user, principal, permission, action, group, job title, and tenant membership.
2. Explain user–role and role–permission relationships, including the case where one user holds multiple roles.
3. Distinguish **role definition**, **role assignment**, **scope**, and **active role in a session**.
4. Explain candidate permissions, role hierarchy, and separation of duties constraints.
5. Design roles according to least privilege and avoid role explosion.
6. Implement role/permission checks on the backend with verification of tenant, resource, and state.
7. Identify when ABAC or object relationships must be used in addition to RBAC alone.
8. Design mechanisms for granting, revoking, auditing, and testing roles, especially to prevent privilege escalation and cross-tenant access.

## 2. Role Definition

A **role** is a named collection of permissions representing a **responsibility or function** in a system. A principal can be assigned one or more roles; each role is defined by the operations it allows, typically within a specific scope.

Examples:

| Role | Permission | Function |
|---|---|---|
| **DocumentViewer** | document:list, document:read | View lists and permitted documents |
| **DocumentEditor** | document:list, document:read, document:update | Read and modify eligible documents |
| **DocumentApprover** | document:read, document:approve | View and approve eligible documents |
| **TenantRoleManager** | role:list:tenant, role:assign:tenant, role:revoke:tenant | Manage assignments within a permitted tenant |

A role name is only a **business label**. A role carries security value only when the system binds it to specific permissions, assigns it to an authorized principal, and enforces conditions on the server. Naming a role **Admin** does not implicitly grant access to every tenant.

### 2.1. Three Independent Questions

To avoid confusion, consider three questions:

1. **Who?** Which subject is calling? For example, user U-17, authenticated via a session/token.
2. **What?** Which permissions does the subject's role carry? For example, DocumentEditor has document:update.
3. **Where and under what conditions?** In which tenant/project is the role assigned, what scope does the document belong to, what is its state, and does any Deny rule apply?

Only by combining all of these facts can a decision be made on a specific resource.

**Authentication is not authorization:** successful authentication establishes a trusted principal; it does not replace permission evaluation. A client can log in properly and still receive Deny when requesting an action outside its role.

## 3. Subject, Role, Permission, and Resource

| Concept | Question Answered | Example |
|---|---|---|
| **Subject/principal** | Who sent the request? | U-17 or export-worker |
| **Role** | What responsibility does the caller hold in the system? | DocumentEditor |
| **Permission** | What kind of operation is granted? | document:update |
| **Action** | What action is currently being requested? | update |
| **Resource** | Which object is affected? | Document D-101 |
| **Context/scope** | In which tenant, project, state, and at what time? | T-ALPHA, P-10, draft |
| **Policy decision** | Is the specific action allowed? | Permit or Deny |

For example, U-17 has the DocumentEditor role in tenant T-ALPHA. When calling PATCH /documents/D-101, the system must check whether D-101 belongs to that tenant, whether the document:update permission is present, and whether the document satisfies business conditions such as status=draft.

### 3.1. A Role Is Not a Permission

A role is a **collection of permissions**, whereas a permission is a unit expressing the capability to perform an action on a defined resource or scope.

- The **InvoiceApprover** role may contain invoice:read, invoice:list, and invoice:approve.
- The **invoice:approve** permission does not specify who holds that permission.
- Assigning the **InvoiceApprover** role to user U-17 in T-ALPHA does not create approval rights in T-BETA.

Learners often confuse "having the Approver role" with "being allowed to approve invoice I-500." The system must also evaluate invoice state, tenant, and the no-self-approval rule if policy requires it.

### 3.2. A Role Is Neither a Group Nor a Job Title

A group is a set of members, such as **finance-team**. An organization may define that the finance-team group is assigned the InvoiceViewer role, but the group–role relationship must be explicitly governed and have a revocation lifecycle.

A job title such as "department manager" is not automatically a Role. Two department managers in two departments may need different permissions, or one person may hold different responsibilities across different systems.

### 3.3. Workloads Can Also Use Roles

RBAC is not only for human users. A service account or workload principal such as **report-export-worker** can hold the **ReportExporter** role. Even with a verified workload identity, the system must still check the job, tenant, and permitted dataset; having an export role does not mean the worker should accept arbitrary files or resource IDs supplied by the caller.

## 4. User–Role–Permission Relationships

In basic RBAC, there are typically two relationships:

- **UA (User Assignment)**: which principal is assigned which role.
- **PA (Permission Assignment)**: which role contains which permission.

For example, U-17 and U-29 both have document:read, but only U-17 has document:update:

~~~mermaid
flowchart LR
    U1["U-17: An"] -->|"assignment"| E["Role: DocumentEditor"]
    U2["U-29: Bình"] -->|"assignment"| V["Role: DocumentViewer"]
    E -->|"permission"| P1["document:read"]
    E -->|"permission"| P2["document:update"]
    E -->|"permission"| P3["document:list"]
    V -->|"permission"| P1
    V -->|"permission"| P3
    P2 --> X["PEP verifies resource and scope"]
    X --> D["Permit or Deny"]
~~~

One user can hold multiple roles; one role can be assigned to multiple users; one permission can belong to multiple roles.

The **candidate permission set** can be expressed as:

\[
\operatorname{CandidatePermissions}(u)
= \bigcup_{r\in \operatorname{AssignedRoles}(u)}
\operatorname{Permissions}(r)
\]

This formula only describes the union of permissions across roles; it **does not include assignment scope, active status, tenant, owner, resource attributes, or explicit Deny**. In an application, only assignments matching the **current context and resource** are considered.

### 4.1. Holding Multiple Roles Is Normal

For example, An is both a **Viewer** in project P-10 and an **Editor** in project P-20. When accessing P-10, An must not automatically use Editor permissions from P-20. Permission union only applies across roles that are **valid and whose scope covers the resource under evaluation**.

### 4.2. A Role Is Not Directly the Final Decision

A permission belonging to a role can produce a **candidate Permit**. Boundaries such as a different tenant, a confidential document, a disabled principal, or an invoice not in pending status can still result in **Deny**. The system must define how rules combine rather than ignoring them once a matching permission is found.

## 5. Role Definition and Role Assignment

### 5.1. Role Definition: What Permissions Does a Role Contain?

A sample definition:

~~~yaml
roles:
  DocumentViewer:
    permissions:
      - document:list
      - document:read
  DocumentEditor:
    permissions:
      - document:list
      - document:read
      - document:update
  DocumentApprover:
    permissions:
      - document:read
      - document:approve
~~~

This is an **illustrative** configuration, not the syntax of every policy engine.

A role definition typically has a **roleId**, stable role code, description, owning group, permission set, and version. Changing the Editor definition to add **document:export** can give **every active Editor assignment** the ability to export within its corresponding scope. Therefore, changing a role definition requires review, testing, and auditing as a policy change.

### 5.2. Role Assignment: Who Is Assigned a Role and Where?

| Principal | Role | Scope | Status |
|---|---|---|---|
| An U-17 | DocumentEditor | tenant:T-ALPHA | active |
| An U-17 | DocumentViewer | project:P-90, tenant:T-BETA | active |
| Bình U-29 | DocumentViewer | tenant:T-ALPHA | active |
| Chi U-34 | DocumentApprover | tenant:T-BETA | revoked |

A role assignment must contain the minimum information needed to identify the principal, role, and **scope**. It may also include **assignedBy**, **assignedAt**, **expiresAt**, **reason**, and approval version/source.

**Role definition differs from role assignment**: updating the Editor structure affects many people; assigning Editor to U-17 only changes the permissions of one principal within the specified scope.

### 5.3. Active Session Role

In some RBAC systems, a user may be assigned multiple roles but **activate only a subset of roles in a session**. Activated roles must be a subset of assigned and currently valid roles; the client must not be allowed to pass an arbitrary role name in a request and have it treated as a granted role.

Session roles are useful for workflows requiring separation of duties, such as an account assigned both InvoiceCreator and InvoiceApprover that is prohibited from operating both functions in the same transaction under the configured policy.

## 6. Scope: In What Scope Is a Role Effective?

This is especially critical in **multi-tenant** systems. A role can be assigned at:

- **Global scope:** Platform-wide; use only when the function truly requires it.
- **Tenant scope:** Only one organization/customer such as T-ALPHA.
- **Project scope:** Only one project such as P-10 within a specific tenant.
- **Resource scope:** Only one object or set of objects; usually better modeled with ACL/ReBAC than creating too many roles.
- **Environment scope:** Production, staging, or development, when administrative systems require separated permissions.

Example:

~~~text
Role definition:
  DocumentEditor -> document:read, document:update

Role assignment:
  principal = U-17
  role = DocumentEditor
  scope = tenant:T-ALPHA

Request:
  action = document:update
  resource = Document D-201
  resource.tenantId = T-BETA

Decision:
  DENY because the assignment does not cover tenant T-BETA
~~~

A **TenantAdmin** role in T-ALPHA is not automatically a **GlobalAdmin** or TenantAdmin of T-BETA. A ProjectEditor in P-10 does not automatically have edit rights across the entire tenant either.

### 6.1. Tenant Scope and Resource Attributes

For document D-101 in T-ALPHA, knowing that the principal holds Editor in T-ALPHA is still insufficient if business rules require the user to be the document owner or a collaborator to edit.

You must evaluate:

1. Is the Editor assignment active and applicable in the document's tenant?
2. Does the principal hold the required tenant membership?
3. Which project does the resource belong to, and does a project role apply?
4. Is the document in a state that allows editing?
5. Is there an explicit deny rule based on sensitive data or time?

**Tenant ID and resource state must come from trusted server-side sources**, not from body/header values set by the client to widen role scope.

### 6.2. Distinguishing Tenant-Wide Permissions from Object-Level Permissions

| Role/Permission | May Do | Still Must Verify |
|---|---|---|
| Tenant Viewer | Read the dataset allowed by the tenant's read policy | Correct tenant, object visibility, and allowed fields |
| Project Editor | Edit documents belonging to the assigned project | Project membership, state, and object |
| Tenant Approver | Approve invoices belonging to the tenant | Permission, status, creator, and separation of duties |
| Tenant RoleManager | Manage a set of roles for the tenant | Assignable target roles, recipient, and scope |
| GlobalSecurityAuditor | Audit within a separately granted scope | Purpose, sensitive data, audit logging, and expiration |

Do not use the role name **Viewer** to implicitly mean "can read every object." Specifications must explicitly state **which objects, which fields, and which scope**.

## 7. How Are Permissions Named and Governed?

A good permission clearly describes the **business action** and the **resource**.

| Permission | Action | Resource |
|---|---|---|
| document:list | List documents | DocumentCollection |
| document:read | View content | Document |
| document:update | Modify | Document |
| document:delete | Delete | Document |
| document:share | Share permissions | Document |
| invoice:approve | Approve | Invoice |
| invoice:export | Bulk export | InvoiceCollection |
| role:assign:tenant | Assign role within tenant | RoleAssignment |

**document:read does not implicitly allow document:export**, because export may extract many more objects and columns. Similarly, permissions on documents do not automatically grant permission to modify another person's roles.

A system may define **document:read:own**, **document:read:project**, and **document:read:tenant**. These suffixes express **policy semantics** and do not automatically protect data. Code must verify the actual resource.ownerId, projectId, or tenantId.

### 7.1. A Permission Is an Action, Not a Single URL

A REST endpoint, GraphQL mutation, queue consumer, or background worker may all perform the **invoice:approve** action. Every access path must bind to the right permission and enforce checks where the resource is actually read or written. Changing a URL must never bypass authorization controls.

## 8. Hierarchical RBAC: Role Inheritance of Permissions

Some systems support **role hierarchy**:

~~~text
DocumentViewer
  -> document:list, document:read

DocumentEditor
  -> inherits DocumentViewer
  -> document:update

DocumentManager
  -> inherits DocumentEditor
  -> document:share
~~~

A senior role inherits the valid permissions of junior roles according to the defined relationship. This reduces configuration duplication, but requires checking:

- There are no cycles in the role graph.
- Inherited permissions **do not automatically widen scope** from project to tenant or global.
- Sensitive permissions such as export, delete, or role:assign are not accidentally inherited.
- The final decision still evaluates explicit Deny, resource state, and object-level authorization.
- Changing permissions on a lower role can impact all inheriting roles; impact scope must be reviewed.

**Hierarchy is not mandatory for every RBAC system.** For small applications, independent roles can be easier to control. Do not design a SuperAdmin role as the default ancestor of every role merely for development convenience.

## 9. Separation of Duties and Role Constraints

RBAC supports the concept of **separation of duties (SoD)**: preventing a single individual from executing all steps that require independent control.

There are two common models:

- **Static SoD:** Prohibits assigning conflicting roles simultaneously, such as the person who grants production permissions also being the approver of their own access.
- **Dynamic SoD:** A principal may hold multiple roles but cannot activate them simultaneously or perform conflicting steps within the same workflow.

For example, a user with the **InvoiceApprover** role still must not approve Invoice I-500 if they are the **creatorId** of that invoice.

~~~text
ALLOW invoice:approve
WHEN subject has invoice:approve in resource.tenantId
 AND resource.status == pending
 AND subject.userId != resource.createdBy
 AND no higher-priority Deny applies
ELSE DENY
~~~

This rule must compare **subjectId with resource.createdBy**, not just role names. It can be written using ABAC or object-level permissions combined with RBAC.

## 10. How RBAC Differs from ABAC and Relationship-Based Permissions

RBAC is well suited to modeling **relatively stable functions**: Viewer, Editor, Reviewer, Operator. However, some conditions are highly dynamic:

| Condition | Example | Appropriate Mechanism |
|---|---|---|
| Functional role | User is an Editor | RBAC |
| Tenant scope | User has the Editor role in T-ALPHA | Scoped RBAC and tenant authorization |
| Document owner | D-101 belongs to U-17 | Object-level/ABAC |
| Project member | U-17 is assigned to P-10 | Relationship/ABAC |
| Document state | status=draft | ABAC |
| Classification level | restricted and clearance | ABAC |
| Direct share | D-101 is shared with U-29 | ACL/ReBAC |
| Prohibit self-approval | creatorId matches principalId | Object-level/SoD |

Do not create roles like **EditorOfDocumentD101**, **EditorOfDocumentD102** for every document. That leads to **role explosion**: the number of roles grows rapidly, becoming hard to audit, hard to update in policy, and prone to misassignment.

A sound design typically uses **Roles to determine the candidate action set**, and then uses **tenancy, relationships, and attributes** to determine which specific resources can be operated on.

## 11. Checking Roles Properly on the Backend

A document update request should follow this flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API/PEP
    participant RS as Role/Assignment store
    participant DB as Document store
    participant P as PDP/Policy

    C->>API: PATCH /documents/D-101
    API->>API: AuthN, build trusted principal
    API->>DB: Read resource metadata (tenant, owner, status)
    DB-->>API: Document metadata
    API->>RS: Query active assignments by principal/scope
    RS-->>API: Valid roles and permissions
    API->>P: Check subject, update, document, context
    P-->>API: Permit / Deny / Indeterminate
    alt Permit
        API->>DB: Conditional UPDATE on tenant/status/version
        DB-->>API: Result
        API-->>C: 200/204 or business status
    else Not Permit
        API-->>C: 403/404 or appropriate transient error
    end
~~~

The UI may hide the Edit button when a user lacks permission, but **the server-side PEP is the real enforcement boundary**. Calls via direct URLs, HTTP tools, GraphQL, or workers must still enforce authorization.

### 11.1. Two Common Mistakes

~~~ts
// WRONG: Trusting a role sent by the client.
if (req.body.role === "DocumentEditor") {
  await documents.update(req.params.id, req.body);
}

// WRONG: Real role, but no tenant/resource check.
if (req.principal.roles.includes("DocumentEditor")) {
  await documents.update(req.params.id, req.body);
}
~~~

The first example allows role spoofing. The second allows editing documents belonging to another tenant, already approved, or outside the Editor's scope.

## 12. TypeScript: Role-Based Permissions and Tenant Scope

The following example assumes:

- The **requireAuthentication** middleware has already verified the principal.
- **roleStore** reads assignments from trusted storage, not taking roles from the body.
- **roleDefinitionStore** returns vetted permissions.
- **documentShares** returns true edit relationships per document/tenant.
- Business rules require the document to be in draft state and the user to be the owner or a collaborator with edit permission.

~~~ts
type Principal = { id: string; enabled: boolean };

type Assignment = {
  principalId: string;
  tenantId: string;
  roleId: string;
  active: boolean;
  expiresAt?: Date;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

async function hasTenantPermission(
  principal: Principal,
  tenantId: string,
  permission: string
): Promise<boolean> {
  if (!principal.enabled) return false;

  const now = new Date();
  const assignments: Assignment[] =
    await roleStore.getAssignments(principal.id, tenantId);

  for (const a of assignments) {
    if (a.principalId !== principal.id || a.tenantId !== tenantId) {
      continue;
    }
    if (!a.active || (a.expiresAt && a.expiresAt <= now)) {
      continue;
    }

    const permissions: ReadonlySet<string> =
      await roleDefinitionStore.permissionsFor(a.roleId);

    if (permissions.has(permission)) return true;
  }
  return false;
}

async function mayUpdate(
  principal: Principal,
  document: DocumentMeta
): Promise<boolean> {
  if (document.status !== "draft") return false;
  if (!(await hasTenantPermission(
    principal, document.tenantId, "document:update"
  ))) return false;

  if (document.ownerId === principal.id) return true;

  return documentShares.hasEditRelationship({
    principalId: principal.id,
    documentId: document.id,
    tenantId: document.tenantId
  });
}

app.patch("/api/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = req.principal as Principal;

    // Do not trust req.body.role, req.body.tenantId, req.body.ownerId.
    const document = await documents.findMetadataById(req.params.id);
    if (!document) return res.sendStatus(404);

    let allowed: boolean;
    try {
      allowed = await mayUpdate(principal, document);
    } catch {
      // Role store/PDP unavailable: do not fail open.
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (!allowed) return res.sendStatus(403);

    const updated = await documents.updateDraftIfVersionMatches({
      id: document.id,
      tenantId: document.tenantId,
      expectedVersion: document.version,
      patch: validateDocumentPatch(req.body)
    });

    if (!updated) return res.status(409).json({ code: "STATE_CHANGED" });
    return res.json({ id: document.id, status: "updated" });
  }
);
~~~

This is an **illustrative pattern**, not a complete production implementation. You must verify **tenant membership** from a trusted source; prevent the caller from arbitrarily choosing roles/scopes; ensure role permissions are active for the current version; and maintain auditing and field-level edit controls. When permissions, owner, or relationships can change between decision and update, design checks close to write/transaction time according to risk level. Checking **document.version** only guards against stale document state and does not by itself handle role revocation.

### 12.1. Why Must the Document Be Fetched from the Server?

If a caller sends tenantId=T-ALPHA for document D-201 that actually belongs to T-BETA, trusting the body creates cross-tenant access. The backend must read tenantId from the authoritative record or data source. You can perform a tenant-scoped query from the start and consistently return **404** to limit ID enumeration.

## 13. Storing Roles and Assignments in SQL

A basic relational data model may use these tables:

- **roles** defines roles.
- **permissions** defines permissions.
- **role_permissions** binds permissions to roles.
- **tenant_memberships** confirms a principal belongs to a tenant.
- **user_role_assignments** binds a user to a role within a tenant.

Illustrative PostgreSQL example, excluding project-level roles and all audit fields:

~~~sql
CREATE TABLE roles (
  id bigint PRIMARY KEY,
  code text NOT NULL UNIQUE,
  description text NOT NULL
);

CREATE TABLE permissions (
  id bigint PRIMARY KEY,
  code text NOT NULL UNIQUE
);

CREATE TABLE role_permissions (
  role_id bigint NOT NULL REFERENCES roles(id),
  permission_id bigint NOT NULL REFERENCES permissions(id),
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
  user_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  role_id bigint NOT NULL REFERENCES roles(id),
  active boolean NOT NULL DEFAULT true,
  expires_at timestamptz,
  assigned_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

A foreign key guarantees that an assignment references an **existing** membership, but it does not automatically verify that the membership is **active** or that the actor performing the assignment is authorized to assign the role. Those conditions must be handled in the service/policy layer and appropriate transactions.

### 13.1. Querying Permissions Within a Tenant

~~~sql
-- Parameters are obtained server-side from the authenticated principal and resource.
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS ura
  JOIN tenant_memberships AS tm
    ON tm.user_id = ura.user_id
   AND tm.tenant_id = ura.tenant_id
  JOIN role_permissions AS rp
    ON rp.role_id = ura.role_id
  JOIN permissions AS p
    ON p.id = rp.permission_id
  WHERE ura.user_id = :user_id
    AND ura.tenant_id = :tenant_id
    AND ura.active = true
    AND tm.active = true
    AND (ura.expires_at IS NULL OR ura.expires_at > now())
    AND p.code = :permission_code
) AS has_permission;
~~~

This query answers "does the user have the role-based permission in the tenant?", and **does not answer** whether they may edit D-101 specifically. Owner, state, classification, project relationship, and any Deny conditions must still be evaluated. If a role hierarchy is used, extend the inheritance resolution logic according to the reviewed model.

### 13.2. Modeling Scope Accurately

If the system also has project-level roles, use a **project_role_assignments** table or a typed-scope schema keyed to project and tenant, rather than an ambiguous **scopeId** whose object type is unknown. Avoid JOINs missing a tenant predicate that could pull assignments from another organization.

Use stable role and permission codes; do not use display names as security identifiers. Renaming a display label like **"Editor"** should not alter permissions when roleId and policy have not changed.

## 14. Who Is Authorized to Assign and Modify Roles?

**Role management is also an action requiring authorization.** If the **POST /tenant/members/roles** API only authenticates the user and allows passing an arbitrary roleId, users can escalate their own privileges.

Mandatory questions:

1. Does the actor hold the **role:assign:tenant** permission in the target tenant?
2. Is this tenant genuinely the tenant of both the actor and the assignment?
3. Does the recipient hold a valid membership?
4. Is the target role in the **list of roles the actor is permitted to assign**?
5. Is the actor prevented from self-assigning a higher role or conflicting role?
6. Do privileged roles require independent approval, expiration, and audit logging?
7. Does role revocation invalidate caches/tokens according to the risk level?

**TenantAdmin of T-ALPHA must not assign GlobalAdmin or roles in T-BETA** unless policy permits. A generic role:assign permission must never be interpreted as authority to manage every role.

### 14.1. Role Grant and Revocation Lifecycle

A secure role management workflow may include:

- Defining the task and scope before granting.
- Selecting the least-privileged role sufficient for the work.
- Verifying the actor, target role, membership, and SoD.
- Obtaining approval if the role is sensitive.
- Creating the assignment with an appropriate expiration, recording actor and reason.
- Notifying and enforcing changes across relevant systems.
- Revoking when the user changes duties, leaves the tenant, or the grant expires.
- Testing to ensure a cached Permit never outlives the allowed validity window.

Changes to **role definitions** and **role assignments** should be separate event types with separate audit trails.

## 15. Least Privilege and Avoiding Role Explosion

**Least privilege** means a role contains only the permissions needed to fulfill a responsibility within the permitted scope. An employee viewing reports does not need a role that can delete documents, export tenant-wide data, or assign GlobalAdmin.

| Task | Suggested Role | Required Permissions | Permissions to Avoid Bundling |
|---|---|---|---|
| View tasks in a project | ProjectViewer | task:list, task:read | task:delete, role:assign |
| Update assigned tasks | TaskEditor | task:read, task:update | task:approve, project:delete |
| Approve invoices | InvoiceApprover | invoice:read, invoice:approve | policy:publish, user:manage |
| Send notifications | NotificationWorker | notification:send | invoice:export, tenant:manage |
| Manage tenant memberships | TenantMemberManager | member:list, member:invite | role:assign:global |

A role with only **a single invoice:read:global permission** can be more dangerous than a role with five permissions scoped to one small project. Therefore, evaluate both **scope** and the risk of each permission rather than mechanically counting permissions.

### 15.1. Role Explosion

When creating a new role for every document, every owner, every state, or every user combination, the number of roles explodes and becomes error-prone:

- EditorD101, EditorD102, EditorD103,...
- ApproverPendingTenantA, ApproverPaidTenantA,...
- ViewerProjectAOwnerAn, ViewerProjectBOwnerBinh,...

The usual solution is to keep roles aligned to **stable responsibilities**, and use ABAC/relationships to check dynamic attributes such as owner, project membership, status, or sharing.

## 16. Caching, Tokens, and Role Revocation

An access token may carry role claims, but:

- A **valid token** does not mean the role assignment is still active.
- An Editor role without a tenant scope can be misinterpreted across multiple tenants.
- A cached Permit may have been created before the role was revoked.
- Changing a role definition can affect many users simultaneously.
- A running job may need to re-check the initiator's permissions according to freshness policy.

The system should define a **maximum time to effective permission revocation**. Mitigations may include short-lived tokens, server-side role lookups, permission/policy versioning, cache invalidation, and re-verification for sensitive actions.

**The cache key for an authorization decision** must bind principal, action, resource, tenant, context, and policy version as appropriate. Caching by URL alone can cause one user's permissions to be reused for the next user.

### 16.1. Role Store or PDP Unavailable

If current assignments or policies cannot be retrieved, the system **must not infer Permit**. The PEP blocks sensitive actions, distinguishes a legitimate Deny from an evaluation failure, and returns an appropriate transient error code (such as 503) per the API contract. Never turn an infrastructure outage into broadened access.

## 17. Auditing Roles and Authorization Decisions

Auditing should cover two groups of events (plus runtime decisions):

| Group | Data to Record | Meaning |
|---|---|---|
| **Assignment changes** | Actor, target, role, scope, timestamp, reason, approval | Who assigned or revoked a role |
| **Definition changes** | RoleId, permission diff, policyVersion, reviewer | Which permissions were added to or removed from a role |
| **Runtime decisions** | Principal, action, resource, tenant, decision, policyVersion | Whether access was enforced according to policy |

Example record when denying an edit on another tenant's document:

~~~json
{
  "principalId": "U-17",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-201",
  "tenantId": "T-BETA",
  "decision": "Deny",
  "reasonCode": "NO_ROLE_ASSIGNMENT_IN_SCOPE",
  "policyVersion": "v7",
  "requestId": "req-26c"
}
~~~

Do not include details of another tenant's resources in public responses if that risks revealing existence. Internal audit logs require read access control, retention policies, and integrity protection; do not log access tokens, passwords, or unnecessary document contents.

## 18. Common RBAC Mistakes

### A. Trusting Client-Supplied Roles

The client sends **role=TenantAdmin** or an X-Role header and the API treats it as a granted permission. This is a privilege escalation vulnerability. Roles must be sourced from a trusted store bound to the authenticated principal.

### B. Ignoring Role Scope

An Editor in T-ALPHA edits a document in T-BETA because the backend checks only the role name. Assignments must be bound to the resource's actual tenant/project.

### C. Treating Read Permission as Export Permission

A Viewer role is allowed to call tenant-wide export even though it can only read a few documents. Export may have its own permission and scope; verify the dataset and fields exported.

### D. Failing to Protect the Role Assignment API

A regular user can assign Editor/Admin to themselves because the server does not check permissions and target roles. This is a direct privilege escalation vector.

### E. Only Hiding Buttons in the UI

Hiding the Delete button does not stop a direct HTTP DELETE call. The server must block before producing side effects.

### F. Overly Broad Roles

An Admin role inadvertently carries permissions to edit policies, export confidential data, and manage other tenants. Separate responsibilities and scope permissions appropriately.

### G. Ignoring Owner, Status, and ABAC Attributes

An Editor role is allowed to modify approved documents or another user's private documents in the same tenant despite policy restrictions. Evaluate the actual action and resource, not just the permission.

### H. Uncontrolled Role Inheritance

A project role inherits tenant/global permissions, or a senior role accidentally inherits sensitive permissions. Test hierarchy and scope thoroughly.

### I. Revoking a Role While Cached Permits Persist

A user leaves a tenant or is disabled, yet cached permissions remain accepted. Design TTL/revocation controls and test effective revocation.

### J. Returning 403 After Mutating Data

The API executes an UPDATE or enqueues a job before checking authorization. Check before side effects, and protect critical invariants with transactions or conditional updates.

## 19. RBAC Role Testing Matrix

Assumed fixture data:

- **An/U-17** is DocumentEditor in T-ALPHA, with no Editor role in T-BETA.
- **Bình/U-29** is DocumentViewer in T-ALPHA.
- **D-101:** tenant T-ALPHA, owner U-17, draft.
- **D-102:** tenant T-ALPHA, owner U-29, approved.
- **D-201:** tenant T-BETA, owner U-34, draft.
- Illustrative rule: an Editor may edit draft documents in the proper scope only if they are the owner or a collaborator with edit permission.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | Unauthenticated user calls update API | No execution, typically 401 |
| 2 | An edits their own D-101 | Permit if remaining conditions hold |
| 3 | Bình only has Viewer, edits D-101 | Deny |
| 4 | An edits D-201 in T-BETA | Deny, no scope bypass |
| 5 | An reads D-101 with appropriate read permission | Permit per read policy |
| 6 | An edits already-approved D-102 | Deny by status |
| 7 | An edits draft D-102 without being owner/collaborator | Deny by object-level rule |
| 8 | An is an edit collaborator on draft D-102 | May Permit if permission and scope are valid |
| 9 | Editor assignment expired | Deny |
| 10 | Editor assignment revoked | Deny per validity rules |
| 11 | Principal disabled while role still exists | Deny |
| 12 | Client sends role=Admin in body | No privilege elevation |
| 13 | Client changes tenantId to T-BETA | No scope expansion |
| 14 | An is Viewer in T-BETA and Editor in T-ALPHA | No Editor in T-BETA |
| 15 | T-ALPHA TenantAdmin assigns GlobalAdmin | Deny |
| 16 | T-ALPHA TenantAdmin assigns a role in T-BETA | Deny |
| 17 | User self-assigns Editor without role:assign | Deny, no assignment created |
| 18 | Assigning a role to a user not in the tenant | Blocked by membership policy |
| 19 | Editor definition adds export | Check impact across all active assignments |
| 20 | Viewer calls document:delete | Deny |
| 21 | Role hierarchy inherits read/list | Computed accurately without crossing scope |
| 22 | Hierarchy contains a cycle or invalid inheritance | Validation detects it |
| 23 | Session activates an unassigned role | Not activated |
| 24 | Two conflicting roles under SoD | Blocked per policy |
| 25 | Approver self-approves an invoice | Deny when policy prohibits |
| 26 | List/search/count returns unreadable documents | No item or metadata leakage |
| 27 | Export worker receives a job for the wrong tenant | No unauthorized data exported |
| 28 | Role store/PDP unavailable | Must not fail open |
| 29 | Cached Permit after role revocation | Cache does not outlive validity window |
| 30 | API returns 403 yet database still executes UPDATE | Test fails; no side effects allowed |
| 31 | Audit after role assignment | Records actor, target, role, scope, and approval if any |
| 32 | Audit after Deny on D-201 | Accurate reason, no data leaked to client |

**A complete test does not check only the HTTP status code.** Verify the response, database state, jobs/queues, exported files, and audit logs. For Deny or non-Permit cases, the sensitive operation must not occur.

### 19.1. Short Decision Test Sample

~~~text
principal  role/scope                  action           resource       expected
U-17       Editor / T-ALPHA            update document  D-101 draft    Permit
U-29       Viewer / T-ALPHA            update document  D-101 draft    Deny
U-17       Editor / T-ALPHA            update document  D-201 T-BETA   Deny
U-17       Editor / T-ALPHA            update document  D-102 approved Deny
U-17       Viewer / T-BETA             update document  D-201 draft    Deny
U-17       Editor expired / T-ALPHA    update document  D-101 draft    Deny
~~~

These results are based on the **lesson's hypothetical policy**, not the default behavior of every RBAC system.

## 20. Scenario Exercise

A SaaS platform defines:

- **Viewer:** document:list, document:read.
- **Editor:** inherits Viewer, adds document:update.
- **TenantAdmin:** authorized to manage members and assign certain roles within a tenant.
- **GlobalAdmin:** platform-wide administration under a separate policy.

U-17 is assigned **TenantAdmin in T-ALPHA** and **Viewer in T-BETA**. The API is written as:

~~~ts
// WRONG: Having TenantAdmin somewhere allows assigning any role.
if (req.principal.roles.includes("TenantAdmin")) {
  await assignRole(req.body.userId, req.body.roleId, req.body.tenantId);
}
~~~

**Questions:**

1. Identify at least five risks in the code snippet.
2. Design the required checks before assigning a role to another user.
3. May U-17 edit a document belonging to T-BETA? Why or why not?
4. If document:export is added to Editor, which assignments are affected?
5. What tests are needed to prevent self-granting GlobalAdmin and cross-tenant role assignment?
6. Why does the ProjectEditor role not by itself prove permission to edit every document?

**Suggested Answers:**

1. Missing tenant scope on TenantAdmin, no check for the role:assign action, trusting client-supplied target role and tenant, potential self-escalation, no recipient restriction, and missing SoD/approval and audit logging.
2. Verify the authenticated principal, membership and role assignment in the target tenant, role:assign:tenant permission, target role in the grantable allowlist, relationship to the recipient, self-assignment rules, and approval.
3. No. Viewer in T-BETA lacks document:update, and TenantAdmin in T-ALPHA does not grant permissions in T-BETA.
4. Active Editor assignments and roles inheriting Editor may receive the export permission in their respective scopes. This is a policy change that must be reviewed because export is typically sensitive.
5. Submit GlobalAdmin roleId and tenantId T-BETA with U-17's credentials; it must Deny and create no assignment record.
6. You must determine which project/tenant the document belongs to, whether the user has a relationship to the resource, its current state, and whether any Deny rule applies.

## 21. Secure Role Implementation Checklist

- [ ] Roles are defined around specific responsibilities, not just job titles.
- [ ] Permissions have clear action and resource names.
- [ ] Role definitions, role assignments, and active sessions are kept distinct.
- [ ] Assignments include tenant/project scope, status, and expiration.
- [ ] Principals are authenticated and roles come from a trusted source.
- [ ] The server verifies action, resource, context, and role assignment scope.
- [ ] Global, tenant, and project roles are not mixed together.
- [ ] Owner/state/relationship permissions are additionally evaluated when needed.
- [ ] Hierarchies do not introduce cycles or unintended scope expansion.
- [ ] Separation of duties is checked for sensitive operations.
- [ ] Role assignment/revocation APIs have their own authorization and constrain target roles.
- [ ] Permissions follow least privilege, separating read from export/delete/share.
- [ ] Default deny and fail-closed handling apply when a decision cannot be made.
- [ ] Role definition/assignment changes have appropriate review, auditing, and versioning.
- [ ] Caches/tokens have mechanisms to enforce revocation within an acceptable window.
- [ ] Same-tenant, cross-tenant, expired role, different owner, and privilege escalation cases are tested.
- [ ] Real side effects are tested, not only HTTP status codes or UI behavior.

## Key Takeaways

**A role is a named collection of permissions representing a responsibility in RBAC.** A principal is assigned a role within a specific **scope**; holding a role only provides a basis for evaluation and does not automatically permit actions on every resource. On the server, authenticate the subject, check the permission matching the action, match the role assignment against the tenant/project and actual resource, and apply object-level/ABAC and required Deny rules. Design roles around **least privilege**, govern grants and revocations, audit decisions, and test for privilege bypasses so RBAC does not degenerate into protection based solely on role names.
