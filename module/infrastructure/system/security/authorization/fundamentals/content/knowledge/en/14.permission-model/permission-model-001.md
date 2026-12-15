# Action-Based Permissions: Defining Permissions from Business Actions

A user may be allowed to view a document but not edit it, view a report but not export it to CSV, or create a payment request but not approve their own request. If the system only asks "does the user have the `editor` role?" and then opens up all operations on documents, these boundaries are easily broken.

**Action-based permissions** are a way of modeling permissions based on the **allowed action to be performed**, such as `document:read`, `document:update`, `document:publish`, or `report:export`. Actions are defined by **business semantics**, not merely by URL or HTTP method. When evaluating a request, the system combines the matching permission with **subject – action – resource – context** to decide whether the specific operation can be executed.

This lesson belongs to the **Permission model** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content connects action-based authorization with RBAC, ABAC, ACL/object-level authorization, tenant isolation, server-side enforcement, policy governance, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **action**, **permission**, **role**, **resource**, **scope**, and **authorization decision**.
- Design an action catalog from business requirements with clear names, such as `document:read`, `document:approve`, `document:share`.
- Understand why `read` does not implicitly include `list`, `download`, `export`, or `share`; and `update` does not implicitly include `publish` or `delete`.
- Link action-based permissions with role assignment (RBAC), attributes (ABAC), owner/ACL, and tenant principal.
- Map routes, GraphQL resolvers, background jobs, and business events to **independent authorization check actions**.
- Design policies/PEPs with the principle of **only Permit when the action is validly granted**, even for new or unrecognized actions.
- Build data structures, illustrative code, audits, and tests to prevent BFLA, BOLA/IDOR, and cross-tenant access.

## 2. Action, Permission, and Decision Are Not the Same

### Action Is the Desired Operation

An **Action** describes an operation on a resource type or business domain:

```text
document:read
document:create
document:update
document:delete
document:publish
document:share
document:export
member:invite
role:assign
invoice:approve
```

An action name is only a **stable identifier**. It does not grant permission by itself. A user calling a data export endpoint may request the `document:export` action, while the PDP must evaluate the user, resource, tenant, specific conditions, and policy to return a decision.

### Permission Is a Capability Granted by Policy

A permission can be understood as the right to perform an **action on a defined resource type or scope**. For example:

```text
Permission definition:
  code          = "document:update"
  resourceType  = "document"
  action        = "update"

Grant:
  principal     = "tp-A-17"
  permission    = "document:update"
  scope         = "project-A1"
  tenant        = "tenant-A"
```

In RBAC, permissions are usually assigned to a **role**, and the role is then assigned to a principal. In systems with ACLs, a grant may be attached directly to an object; in ABAC, permissions also depend on attributes at evaluation time. It is necessary to distinguish **permission definition** from **grant/assignment** and **evaluation result**.

### Decision Is the Result Given Full Inputs

```text
AuthorizationDecision = Evaluate(
  subject = tenantPrincipal + roles + grants,
  action = "document:update",
  resource = document("doc-A-42"),
  context = request + state + policy environment
)
```

| Component | Example | Answers the question |
| --- | --- | --- |
| **Subject** | Lan, `tp-A-17`, role `editor` | Who is making the request, in what capacity? |
| **Action** | `document:update` | What operation do they want to perform? |
| **Resource** | `doc-A-42`, owner Lan, tenant A | On which resource? |
| **Context** | State `DRAFT`, timestamp, authentication level | What are the current conditions? |
| **Decision** | `PERMIT` or `DENY` | Is this action allowed to execute? |

**Having a permission in a role's list does not mean every request with that action is allowed.** If a user has `document:update` but the document belongs to another tenant or is in `PUBLISHED` state, the PDP/PEP can still deny it.

## 3. Building an Action Catalog from Business Logic

A good action catalog reflects **important capabilities that need to be controlled separately**, not just CRUD operations.

### Document Lifecycle Example

| Action | Business meaning | Common conditions |
| --- | --- | --- |
| `document:create` | Create a document within a granted scope | Has permission to create in the tenant/project |
| `document:list` | List document sets/metadata | Filter by tenant, visibility, and per-item permissions |
| `document:read` | View content of a specific document | ACL, classification, owner |
| `document:update` | Edit allowed content or attributes | `DRAFT` state, edit grant, field restrictions |
| `document:delete` | Delete or move to trash | Not under legal hold; separate delete permission |
| `document:submit` | Submit document to review workflow | Role and valid state transition |
| `document:approve` | Approve document | Approver, does not violate SoD |
| `document:publish` | Publish to a new audience | Has publish permission, appropriate state |
| `document:download` | Download original file or attachments | Matching artifact and sharing policy |
| `document:export` | Export data into a file/dataset | Row, field, tenant, and destination limits |
| `document:share` | Grant access capability to others | Has share management permission, valid recipients |
| `document:manage_permissions` | Modify document ACL | Must have permission management rights, not just read |

If a product has these actions, the important thing is to **define clear boundaries**, without forcing names to match the table verbatim. For example, an application may treat `download` as a variant of `read` if that is an **intentional policy decision that has been risk-assessed and consistently enforced**. Never assume two operations are equivalent just because both return data.

### Tenant Administration Example

| Action | Not synonymous with |
| --- | --- |
| `member:read` | `member:invite` |
| `member:invite` | `member:remove` |
| `role:read` | `role:assign` |
| `role:assign` | `role:publish_definition` or `policy:publish` |
| `api_key:create` | `api_key:read_secret` |
| `billing:read` | `billing:update_payment_method` |

High-risk administrative actions require a **least privilege** policy, reviewer/approval if needed, and clear auditing of actor, target, and tenant.

## 4. Systematic Action Naming

A common convention:

```text
<resource-type-or-domain>:<verb>

Example:
  document:read
  document:update
  document:export
  invoice:approve
  team:manage_members
  role:assign
```

This is an **application-chosen convention**, not a mandatory syntax for every policy engine. What must be maintained is that action names are **unique, semantically stable, and unambiguous**.

### Practical Rules

1. **Use business verbs:** `publish`, `approve`, `refund` express boundaries better than `write` if the two operations have different sensitivity levels.
2. **Avoid overly broad names:** `document:manage` can easily imply update, delete, share, and export unintentionally.
3. **Avoid UI-based names:** `click_publish_button` can change when the UI is redesigned, whereas `document:publish` remains stable.
4. **Avoid path/HTTP-verb-based names:** `POST_/documents` is both hard to govern and does not reflect the operation.
5. **Include namespace/resource type:** distinguish `invoice:approve` from `document:approve`.
6. **Define semantics for each action:** conditions, returned data, side effects, object scope, and logging.
7. **Controlled versioning/migration:** renaming an action requires updating code, policies, tests, catalog, and audits.

A new action without an allow rule must be **denied by default**, rather than being placed into `all_actions` without control.

### What Should a Permission Catalog Record?

| Attribute | Example |
| --- | --- |
| `code` | `document:export` |
| `resourceType` | `document` |
| `description` | Export document data or document list |
| `riskLevel` | `HIGH` |
| `scopeType` | `tenant/project/object` |
| `requiresObjectCheck` | `true` |
| `dataClassification` | Allowed per data policy |
| `auditCategory` | `DATA_EXPORT` |
| `status` | `ACTIVE` or `DEPRECATED` |

These fields are an **illustrative application schema**. The catalog helps teams avoid creating semantically equivalent names with different spellings, such as `doc:export` and `document:download_all`, when in reality they share the same side effect that must be checked.

## 5. Business Actions Differ from HTTP Methods

HTTP methods describe resource handling intent at the HTTP protocol level; **they do not determine business permissions**.

| HTTP request | Suggested business action | Why method checks alone are insufficient |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Requires checking permission on the exact object |
| `GET /documents` | `document:list` | Can leak metadata or record counts |
| `PATCH /documents/:id` | `document:update` | Requires checking fields and state |
| `POST /documents/:id/submit` | `document:submit` | This POST is not "create document" |
| `POST /documents/:id/approve` | `document:approve` | Approval permission is separate from edit |
| `POST /documents/export` | `document:export` | Bulk export is not a normal create |
| `POST /documents/:id/share` | `document:share` | Can create a grant for another user |
| `DELETE /documents/:id` | `document:delete` | Separate delete permission, legal hold |
| `POST /roles/:id/assignments` | `role:assign` | Must check role management permission and target |

A `POST` URL can perform any business operation; a `GET` can also leak sensitive information. **Do not design permissions solely as `GET_ALLOWED` or `POST_ALLOWED`**.

### Actions Are Not Frontend Event Names

Hiding an "Export" button in the frontend for viewers is a UX improvement, but callers can still send HTTP requests directly, call GraphQL mutations, WebSocket actions, or equivalent messages. **The server must map every entry path performing the same side effect to the same action policy**, never trusting that a button was hidden.

## 6. One Action Can Cover Multiple Endpoints — and Vice Versa

Sometimes one action is used across multiple endpoints:

```text
GET  /documents/:id
POST /graphql { document(id: ...) { ... } }
gRPC DocumentService.GetDocument

All may require checking document:read on the exact object.
```

Conversely, a single endpoint can contain multiple independent actions:

```http
POST /api/documents/:id/actions
Content-Type: application/json

{"operation": "publish"}
```

If the backend branches on `operation`, it must **explicitly map each value to an allowed action**:

```ts
const DOCUMENT_OPERATIONS = {
  submit: "document:submit",
  approve: "document:approve",
  publish: "document:publish"
} as const;

type DocumentOperation = keyof typeof DOCUMENT_OPERATIONS;

function resolveAction(input: unknown) {
  if (typeof input !== "string" ||
      !Object.prototype.hasOwnProperty.call(DOCUMENT_OPERATIONS, input)) {
    throw new BadRequestError("Unknown document operation");
  }
  return DOCUMENT_OPERATIONS[input as DocumentOperation];
}
```

If a client sends `operation="delete_everything"`, it must not fall back to `document:read` or `document:manage` by default. **Unknown action -> no Permit**. Also avoid letting the client send a string like `permission="document:publish"` and having the backend trust that the user has that permission.

### Bulk Endpoints

A single request can contain 100 documents:

```json
{
  "action": "document:update",
  "documentIds": ["doc-1", "doc-2", "doc-3"],
  "changes": { "tag": "reviewed" }
}
```

Having `document:update` permission on **one** object does not automatically grant permission on the **entire batch**. Atomicity must be clearly defined:

- **All-or-nothing:** execute only if every object is allowed and meets conditions.
- **Partial success:** execute each allowed object and safely return per-item results.

Do not update unauthorized items while returning a generic "some items failed" message. A new batch request may require a separate action if it introduces additional risks such as bulk export or bulk modification.

## 7. RBAC: Roles Simply Group Action-Based Permissions

In RBAC, **Permission–Role Assignment (PA)** maps permissions to roles, while **User–Role Assignment (UA)** assigns principals to roles:

```mermaid
flowchart LR
    U["Lan / tenantPrincipal tp-A-17"] -->|"UA"| E["role: editor"]
    E -->|"PA"| P1["document:read"]
    E -->|"PA"| P2["document:create"]
    E -->|"PA"| P3["document:update"]
    V["Minh / tenantPrincipal tp-A-24"] -->|"UA"| A["role: approver"]
    A -->|"PA"| P1
    A -->|"PA"| P4["document:approve"]
    P2 --> C["Policy + tenant/object/context"]
    P3 --> C
    P4 --> C
    C --> D["PEP decides action for specific request"]
```

Example:

| Role | Assigned actions | Additional conditions not belonging to the role itself |
| --- | --- | --- |
| `viewer` | `document:read`, `document:list` | Only objects permitted to view |
| `editor` | `document:read`, `document:create`, `document:update` | Drafts belonging to granted project/owner |
| `approver` | `document:read`, `document:approve` | Cannot approve documents they created |
| `exporter` | `document:export` | Row/field/tenant scope and export policy |
| `tenant_admin` | `member:invite`, `role:assign_limited` | Only grantable roles, cannot self-elevate to system admin |

Roles help manage permissions by job function, but they cannot replace object and context checks. **Candidate permissions from a role** are only one of the conditions:

```text
CanPerform(subject, action, resource, context) =
  HasActionPermission(subject, action, tenant)
  AND ResourceScopeAllowed(subject, resource)
  AND ContextConditionsAllowed(subject, resource, context)
  AND NoApplicableBlockingPolicy(...)
```

This is a conceptual representation; how Permit/Deny/NotApplicable are combined depends on the policy engine. If a mandatory condition cannot be proven, the PEP **must not allow** the request.

### Multiple Roles Do Not Remove Restrictions

A user with `viewer` and `exporter` has candidate permissions `document:read` and `document:export`. However, the export permission only takes effect when they belong to the tenant, have permission on the exported document set, and field/destination policies are satisfied. Do not use role union to bypass deny rules or ABAC.

## 8. Permission Scope: Tenant, Project, and Object

An action definition does not state **where** it is allowed. Scopes can be:

| Scope | Example | Risk if unconstrained |
| --- | --- | --- |
| Global/system | `policy:publish_global` | Tenant admin affects the entire system |
| Tenant | `member:invite` in tenant A | Role in A used to invite members into B |
| Project | `document:create` in project A1 | User creates data outside the project |
| Object | `document:update` on `doc-A-42` | User modifies someone else's object |
| Field | Edit `title` but not `classification` | Mass assignment alters data labels |
| Relation/ownership | Owner or collaborator can edit | Guessing another user's object ID to edit |

A grant can be expressed as:

```text
grant:
  principal = tp-A-17
  action = "document:update"
  tenant = tenant-A
  resource_scope = "project:A1"
  condition = "document.state == DRAFT"
```

This is an illustrative schema, not a universal standard syntax. In RBAC systems, scope may be attached to the **role assignment** or **principal**, then combined with ABAC. In ACL systems, object grants contain the resource ID. Crucially, the evaluator must know the **effective scope at request time**.

### Action-Based Permissions and Tenant Principals

Lan is an editor in tenant A and a viewer in tenant B:

```text
tenant-A / tp-A-17:
  permissions = document:read, document:update

tenant-B / tp-B-17:
  permissions = document:read
```

When Lan calls `PATCH /tenants/tenant-B/documents/doc-B-1`, the backend **must not use `document:update` from tenant A**. Even if action names are identical, roles/grants must be resolved within tenant B itself and checked against document B.

## 9. Designing Fine-Grained Actions Without Permission Explosion

Actions that are too broad or too narrow both have drawbacks.

| Design approach | Risk | Balancing direction |
| --- | --- | --- |
| Single `document:manage` action for all operations | Being able to edit means being able to delete, share, and export | Split actions with distinct risks and side effects |
| New action for every UI field | Role/permission explosion, hard to review and synchronize | Keep business actions, use field-level policies for sensitive data |
| All APIs use `resource:read` | Hard to detect special download/export/list operations | Separate operations with different volume or leakage potential |
| Dynamic actions per ID, e.g., `document:read:doc-42` | Huge catalog that is hard to maintain | Fixed actions + separate resource scope/ACL |
| Every action implicitly includes all "smaller" actions | Unclear permission expansion | Only use implication/hierarchy if documented and tested |

Guiding principle: **split an action when an administrator has a legitimate reason to grant one operation while denying another**. Operations that alter permissions, publish publicly, approve, permanently delete, bulk export, or expose sensitive fields are typical candidates for separation.

### Should `admin` Own Every Action?

Do not define an "all permissions" role and apply it without scope boundaries. System admins and tenant admins have different responsibilities. Even someone with `policy:manage` may not be allowed to arbitrarily run `data:export` if the organization enforces separation of duties. For sensitive actions, stronger authentication, approval, or a separately governed break-glass process may be required.

### Action Hierarchy: Only When Explicitly Specified

A policy may **intentionally** define `document:manage` to include `document:update` and `document:delete`. However, once such semantics are chosen, they must be explicitly documented and tested; never assume "write definitely includes read" or "admin definitely can export." In many systems, data reading or exporting capabilities can be controlled independently from update capabilities.

## 10. Action Permissions by State and Workflow

Actions often depend on resource state:

```mermaid
flowchart LR
    D["DRAFT"] -->|"document:submit"| R["IN_REVIEW"]
    R -->|"document:approve"| A["APPROVED"]
    A -->|"document:publish"| P["PUBLISHED"]
    R -->|"document:reject"| D
```

A user with `document:publish` permission is not necessarily allowed to publish a `DRAFT` document, because the business workflow only permits publishing from `APPROVED`. An approver with `document:approve` is also not necessarily allowed to approve a document they created themselves.

| Action | Potentially mandatory conditions |
| --- | --- |
| `document:update` | `DRAFT` state, edit grant on the object |
| `document:submit` | `DRAFT` state, actor has submit permission |
| `document:approve` | `IN_REVIEW` state, actor differs from creator, appropriate role |
| `document:publish` | `APPROVED` state, publish role/grant |
| `document:delete` | No legal hold; retention policy permits |

**Permissions answer "what type of action is granted"; state machines and ABAC answer "is that action valid for this object and context right now."** Both must be enforced on the server.

## 11. SQL Schema for Permission Catalog and Role Mapping

A PostgreSQL design can separate **permission definitions** from **roles** and **assignments**. For example, the catalog uses system-wide action codes while roles belong to tenants:

```sql
CREATE TABLE permission_definitions (
  code TEXT PRIMARY KEY,
  resource_type TEXT NOT NULL,
  action_name TEXT NOT NULL,
  description TEXT NOT NULL,
  risk_level TEXT NOT NULL
    CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'DEPRECATED')),
  UNIQUE (resource_type, action_name)
);

CREATE TABLE tenant_roles (
  id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  code TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'DISABLED')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, code)
);

CREATE TABLE role_permissions (
  tenant_id UUID NOT NULL,
  role_id UUID NOT NULL,
  permission_code TEXT NOT NULL
    REFERENCES permission_definitions(code),
  PRIMARY KEY (tenant_id, role_id, permission_code),
  FOREIGN KEY (tenant_id, role_id)
    REFERENCES tenant_roles(tenant_id, id)
);

CREATE TABLE tenant_principals (
  id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  account_id UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, account_id)
);

CREATE TABLE role_assignments (
  tenant_id UUID NOT NULL,
  principal_id UUID NOT NULL,
  role_id UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'REVOKED')),
  PRIMARY KEY (tenant_id, principal_id, role_id),
  FOREIGN KEY (tenant_id, principal_id)
    REFERENCES tenant_principals(tenant_id, id),
  FOREIGN KEY (tenant_id, role_id)
    REFERENCES tenant_roles(tenant_id, id)
);
```

**This is an educational schema**, not yet complete for production. It needs foreign keys to tenant/account, expiration and history of role assignments, policy versions, migrations, audit/outbox, and a source of truth for object grants. Using a shared permission catalog does not mean **shared assignments**: roles and principals remain bound to tenants.

### Querying Candidate Permissions

```sql
SELECT DISTINCT pd.code
FROM tenant_principals tp
JOIN role_assignments ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN tenant_roles tr
  ON tr.tenant_id = ra.tenant_id
 AND tr.id = ra.role_id
JOIN role_permissions rp
  ON rp.tenant_id = tr.tenant_id
 AND rp.role_id = tr.id
JOIN permission_definitions pd
  ON pd.code = rp.permission_code
WHERE tp.tenant_id = :requested_tenant_id
  AND tp.id = :resolved_tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND tr.status = 'ACTIVE'
  AND pd.status = 'ACTIVE';
```

This query proves that the principal has candidate permission `document:update` **within the tenant**, but **does not prove** permission to edit a specific `doc-X`. If there are ACLs, role scopes, ABAC, dynamic groups, or deny policies, separate evaluation on the exact resource/context is required.

### Do Not Let Clients Choose the Principal to Query

`:resolved_tenant_principal_id` must be determined by the server after authenticating the identity and verifying membership. Do not take a `principalId` field from the request body and use it as the actor's principal. If an API is for admins to inspect another user's permissions, it requires a `permission:inspect` action or equivalent on the target and tenant.

## 12. PEP: Mapping Actions and Enforcing Properly on the Server

High-level flow:

```mermaid
flowchart TD
    A["Client calls endpoint"] --> B["Authentication / resolve tenant principal"]
    B --> C["Route/handler identifies business action"]
    C --> D["Load resource in tenant + trusted attributes"]
    D --> E["PDP evaluates subject/action/resource/context"]
    E --> F{"Valid PERMIT?"}
    F -- "No / error" --> X["DENY or fail closed; no side effects"]
    F -- "Yes" --> G{"Obligations and read/write conditions still valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Execute conditional query/update"]
    H --> I["Audit and properly scoped response"]
```

Most importantly: **the PEP does not grant access just because the action name came from the client, because the user has a seemingly appropriate role, or because the PDP returned HTTP 200**. It must verify a valid evaluation result and enforce obligations along with data limits.

### Illustrative TypeScript

```ts
type DocumentAction =
  | "document:read"
  | "document:update"
  | "document:publish"
  | "document:export"
  | "document:delete";

type Decision = {
  effect: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  obligations?: unknown[];
};

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateEditableFields(req.body);

  // Principal and roles come from the server, not from the request body.
  const principal = await tenantPrincipals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  const action: DocumentAction = "document:update";
  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        tenantPrincipalId: principal.id,
        tenantId,
        roles: principal.roles
      },
      action,
      resource: {
        type: "document",
        id: resource.id,
        tenantId: resource.tenantId,
        ownerPrincipalId: resource.ownerPrincipalId,
        state: resource.state,
        version: resource.version
      },
      context: {
        requestedTenantId: tenantId,
        operation: "edit-content"
      }
    });
    decision = parseValidatedPolicyDecision(raw);
  } catch (error) {
    await auditPdpFailure({ actorId: actor.id, tenantId, documentId });
    throw new ServiceUnavailableError();
  }

  // Only a valid Permit may proceed.
  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDenied({
      actorId: actor.id, tenantId, documentId, action
    });
    throw new ForbiddenError();
  }

  // Mandatory obligations: validate and enforce per PEP contract.
  const obligations = parseRequiredObligations(decision.obligations);
  await obligationEnforcer.prepare(obligations);

  // Protect state/version/tenant at write time.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    expectedOwnerPrincipalId: resource.ownerPrincipalId,
    fields: input
  });
  if (!changed) throw new ConflictError();

  await obligationEnforcer.complete(obligations, changed);
  return res.status(200).json({
    id: changed.id,
    version: changed.version
  });
}
```

This is **illustrative code**. Functions such as `parseValidatedPolicyDecision`, `obligationEnforcer`, and repositories must be implemented for real-world protection. Specifically:

- If a mandatory obligation such as auditing must complete alongside the write operation, a **transactional outbox or suitable atomic mechanism** is required. Do not treat calling `complete` after commit and having it fail as fulfilling the obligation.
- Owner, ACL, role, membership, or policy conditions can change during processing; the system must have a transaction/conditional authorization strategy against **TOCTOU**. `expectedVersion` does not by itself guarantee that membership permissions remain valid.
- When the PDP uses AuthZEN 1.0, the basic response has a Boolean `decision` rather than using the `effect` enum directly as in the example. An adapter with schema validation and fail-closed behavior is needed.
- `NOT_APPLICABLE`, `INDETERMINATE`, timeouts, or malformed responses must not be interpreted as Permit.

### Where Do Action Boundaries Come From?

The backend can use a **central action catalog** or mapper at the controller/service layer to avoid each endpoint inventing inconsistent strings. However, this mapping must not become a bypass point if a developer adds a new route and forgets to register an action. Action metadata can be required for every protected handler, using contract tests or default-deny middleware to detect routes missing metadata.

## 13. Actions for List, Read, Search, and Export

**Being allowed to call `document:list`** does not necessarily grant permission to receive information about **every document**. For resource collections, permissions must also carry query semantics.

Example:

```sql
SELECT d.id, d.title, d.state
FROM documents d
JOIN document_grants g
  ON g.tenant_id = d.tenant_id
 AND g.document_id = d.id
 AND g.principal_id = :tenant_principal_id
 AND g.permission_code = 'document:read'
 AND g.status = 'ACTIVE'
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL;
```

This SQL only illustrates the direct ACL grant case. Real applications may allow reading via owner, tenant role, group, or ABAC; the query must apply the **exact unified policy** rather than replacing all permission types with `JOIN document_grants`. The core requirement is that the server must filter **authorized data rows** before pagination, totals, returning results, or exporting files.

### Lists and Metadata Leaks

A system may use `document:list` to display objects that the actor is allowed to discover, while `document:read` is used to read detailed content. Clearly define which fields are allowed to be exposed during listing; a list containing only `id`, `title`, or `owner` can still leak data. `count`, autocomplete, and search facets must also obey visibility policies.

### Export Requires Separate Evaluation

Suppose a viewer can view 10 documents on screen but is not allowed to export them all to CSV. If the application only checks `document:read` and allows `POST /export`, it creates an unintended **bulk data exfiltration** channel.

A secure export typically requires:

1. A separate `document:export` action or an explicitly defined equivalent policy.
2. Tenant, project, object, and **field-level** scope; not just UI limits.
3. Authorization checks at **job creation**, **worker execution**, and **artifact download** per lifecycle requirements.
4. Private storage, expiring links, and restrictions on who can download.
5. CSV injection controls, export destination checks, file metadata controls, auditing, and quotas if needed.

Never infer "allowed to read a document" means "allowed to download a dataset containing that document in any format."

### Field-Level Permissions

`document:update` may allow editing `title` but not `classification` or `ownerId`. In that case:

- **Action permission** determines the type of operation.
- **Field policy** determines which columns/attributes can be read or written.
- **Object policy** determines which objects fall within the permission scope.

If code uses `Object.assign(document, req.body)` after checking `document:update`, clients can modify `ownerId` or `visibility` themselves. A **field allowlist** must be validated on the server; sensitive fields may require separate actions such as `document:change_owner`.

## 14. Actions Related to Modifying Permissions

Actions that can expand a subject's own permissions must be clearly separated:

```text
permission:read
permission:grant
permission:revoke
role:assign
role:unassign
role:edit_definition
policy:publish
```

**Granting permission** is a high-risk business action. If a user has `document:update`, that does not mean they can grant `document:manage_permissions` to themselves or others.

### Checking Grantable Scope

For example, an administrator in tenant A can assign `viewer` and `editor` within project A1, but must not:

- Create a `system_admin` role.
- Assign `policy:publish_global` permission.
- Assign roles to principals belonging to tenant B.
- Grant themselves an administrative role higher than permitted.
- Grant a recipient access to an object that policy itself prohibits sharing.

A role assignment request needs to evaluate:

```text
Subject: authenticated administrative actor
Action: role:assign
Resource: targetTenantPrincipal + targetRole + scope
Context: grantableRoles, approval, SoD, policyVersion
```

**The permission being proposed for assignment** cannot serve as proof that the actor is authorized to assign it. The backend must check the administrative action and the list of roles/permissions the actor is allowed to grant, while keeping an audit trail.

## 15. Governing the Permission Catalog and Action Lifecycle

An action catalog evolves as the product grows. The lifecycle can include:

| Stage | Required tasks |
| --- | --- |
| **Proposal** | Describe action, side effects, resource type, risk profile |
| **Review** | Determine whether a separate action is needed or an existing permission applies |
| **Registration** | Create stable action code, owner, and default-deny policy |
| **Granting** | Update role/ACL/policy in a controlled way, review impact on existing users |
| **Deployment** | Ensure endpoints/workers invoke the right action; synchronize policy rollout |
| **Testing** | Include Permit/Deny tests, object/tenant/field checks, and failure paths |
| **Observability** | Audit, metrics, and detection of actions without policies |
| **Deprecation** | Stop new grants, migrate callers and policies, remove legacy permissions |

### Risks When Expanding Roles

Adding `document:export` to the `viewer` role **increases permissions for all existing viewers**, not just new users. Changing `PA` (permission–role mapping) can affect multiple tenants if role templates are shared. Therefore, changes to role definitions should include diffs, impact analysis, review, and regression testing.

### New Actions Without Policies

If the backend already has a `document:archive` endpoint but the PDP has not yet defined the corresponding permission, the PEP should **DENY/NotApplicable -> do not execute**, rather than falling back to `document:update` just to avoid errors. During multi-service rollouts, policy/configuration release ordering and `NO_MATCH` alerts are needed to detect inactive features without opening up permissions.

### Policy Ownership and Auditing

Every action should have an owner responsible for its semantics and changes. Audit logs should be recorded when creating/modifying/deleting permission definitions, changing role PA, or issuing direct grants. The Policy Administration Point (PAP) can manage release workflows; the Policy Decision Point (PDP) evaluates; the Policy Enforcement Point (PEP) enforces; and the Policy Information Point (PIP) provides trusted attributes.

## 16. Auditing Action-Based Permissions

Audits must make it possible to trace **who** performed **which action** on **which resource**, in **which tenant**, along with the decision and execution outcome.

```json
{
  "eventType": "authorization_evaluated",
  "requestId": "req-726",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:export",
  "resourceType": "document",
  "resourceScope": "project-A1",
  "policyVersion": "doc-policy-v8",
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "executed": false
}
```

The example above is an illustrative internal event. A **reason code** may be permitted in logs/telemetry, but should not necessarily be exposed to the caller if it risks leaking information about roles, objects, or tenants.

A few principles:

- Log **stable action codes**, not just URLs or HTTP methods.
- Separate **decision audits** (the PDP said Permit/Deny) from **enforcement audits** (whether the action was actually executed or blocked).
- For asynchronous jobs, retain initiator, executor service, requested action, and outcomes at each checkpoint.
- Do not log raw tokens, credentials, sensitive PII, or full documents.
- Control audit read access and retention by tenant and sensitivity.
- If auditing is a mandatory obligation, use durable mechanisms to avoid "Permit succeeded but audit failed silently."

## 17. Common Security Mistakes

| Mistake | Scenario | Prevention |
| --- | --- | --- |
| **BFLA (Broken Function Level Authorization)** | Viewer calls `POST /roles/assign` and grants themselves admin | Separate administrative actions, enforced on server |
| **BOLA/IDOR** | Editor changes `documentId` to edit someone else's object | Action + object/ACL/tenant checks |
| **Overly broad action** | `document:manage` allows both delete and export | Split actions by risk |
| **Trusting HTTP methods** | Treating any `POST` as `document:create` | Map routes/mutations to business actions |
| **UI-only enforcement** | Export button hidden, but API still works | Server-side and worker-side PEP |
| **Spoofed action input** | Client sends `permission="admin"` to bypass checks | Action determined from validated operation |
| **Cross-tenant role** | Admin in A allowed to operate on roles in B | Scope principals, assignments, and resources to tenant |
| **Field mass assignment** | `document:update` also updates `ownerId` | Field-level allowlist and specialized permissions |
| **Read implies export** | Viewer pulls CSV of entire tenant | Separate `document:export` and data scoping |
| **Share implies assign-all** | User shares document and grants tenant-wide admin rights | Scope share permission to exact resource/recipient |
| **Policy no-match defaults to allow** | New action has no rule yet, but API is open | Deny by default |
| **PDP timeout fails open** | Network error treated as no deny | Only valid Permit executes |
| **TOCTOU** | Object changes owner/state after evaluation | Conditional update/transaction and recheck |
| **Unprotected batch** | Permission on one ID lets endpoint update 100 IDs | Evaluate per object or enforce strict batch policy |
| **Uncontrolled permission aliases** | `download` mistaken for `read` in another service | Catalog/adapter and contract tests |
| **Wrong grant cache key** | `document:update` from A reused for B | Key by subject/tenant/action/resource/context, invalidation |
| **Worker bypass** | API blocks export, but background job runs as superuser | Service principal + authorization checkpoints |
| **Metadata leak on DENY** | Response reveals owner and classification of a secret object | Minimal response, controlled internal audit |

### Avoiding Policy Drift Across Services

One service using `document:export` while another uses `document:read` for the same CSV generation creates inconsistent access control. Contract tests are needed across paths that produce side effects, along with catalog versioning and policy rollout monitoring. Centralized middleware/mapping can be used, but individual services still need ownership so background paths or non-HTTP entry points are not missed.

## 18. Test Matrix for Action-Based Permissions

Assumptions:

- Tenant A: Lan has role `editor` with `document:read/create/update`; Minh has `viewer` with `document:read`; Hoa has role `exporter` for project A1 only.
- Tenant B has separate documents and roles; Lan only has `viewer` in B.
- `doc-A-1` belongs to Lan, `DRAFT` state; `doc-A-2` belongs to Minh, private; `doc-A-3` is `APPROVED`.
- Some documents have a sensitive `personalId` field; the editor role cannot modify classification/owner.
- A mock PDP is available for Permit/Deny/NotApplicable/timeout.

| Test case | Input/scenario | Expected |
| --- | --- | --- |
| Valid read | Minh reads document allowed by ACL | `PERMIT`, data contains only allowed fields |
| Read outside ACL | Minh reads Lan's private object | Appropriate `DENY`/`404`, no content leaked |
| Edit draft | Lan edits `doc-A-1` in `DRAFT` state | Succeeds while scope/state/version remain valid |
| Edit unowned object | Lan edits private `doc-A-2` | Denied even though role has `document:update` |
| Edit wrong state | Lan updates `doc-A-3` in `APPROVED` | Denied if policy only allows DRAFT |
| Change owner field | Lan sends `ownerId=Lan` on Minh's object | Owner unchanged; field validation blocks |
| Missing export | Lan calls `POST /export` with only editor role | Denied if editor is not granted `document:export` |
| Scoped export | Hoa exports project A1 | Only allowed rows/fields within A1 |
| Out-of-scope export | Hoa exports project A2 | Denied, no file/job created |
| Separate download | Minh has read but not download per policy | Download artifact not served |
| Unauthorized share | Lan has update but not share | No ACL created for others |
| Unauthorized publish | Lan has update but not publish | No `APPROVED -> PUBLISHED` transition |
| Approve SoD | Approver tries to approve document they created | Denied per SoD rule |
| Cross-tenant | Lan uses `document:update` from tenant A to edit B | Not executed; only tenant B roles/grants apply |
| New action | Calls `document:archive` with no policy yet | NotApplicable/default deny |
| Unknown operation | Body has `operation="dropAll"` | Does not fall back to a valid action |
| GET/POST different semantics | Same HTTP `POST` for submit and approve | Separate action checks, no generic POST permission |
| GraphQL resolver | Calls publish mutation instead of REST | Enforces `document:publish` just like REST |
| Bulk mixed scope | Batch contains permitted and unpermitted objects | Follows all-or-nothing or safe partial contract |
| List metadata | List request includes private documents | Does not leak unauthorized items/counts/facets |
| Spoofed client role | Body sends `roles=["admin"]` | Does not affect principal/decision |
| Unauthorized role grant | Viewer calls `role:assign` | No assignment created, attempt audited |
| Grantable role | Tenant admin tries to assign system admin | Denied for exceeding grantable privileges |
| Role definition change | Adds export to viewer | Broad privilege increase detected, requires review |
| Cross-tenant cache | Cached Permit A, request B | Permit from wrong tenant not reused |
| Cross-object cache | Cached update `doc-A-1`, request `doc-A-2` | Permit from wrong object not reused |
| PDP timeout | No valid decision received | Fail closed, no side effects |
| Malformed decision | PDP returns response missing `decision` | Access not granted |
| TOCTOU | State changes DRAFT -> APPROVED between evaluation and commit | Update does not bypass constraints |
| Background job | Worker exports after permission was revoked | Artifact generation blocked per effective policy |
| Audit | Action denied/allowed/failed | Logs action/resource/tenant/actor and side effect accurately |

### Invariant Testing

```text
Invariant 1:
  action without matching Permission/Permit
  => protected action is not executed.

Invariant 2:
  HasActionPermission(subject, action)
  but ResourceScopeAllowed == false
  => DENY.

Invariant 3:
  ActionPermission in tenant A
  does not create ActionPermission in tenant B.

Invariant 4:
  document:read does not implicitly grant document:export,
  document:share, document:delete, or document:publish.

Invariant 5:
  Request causing side effects via REST, GraphQL, worker, or batch
  => the same action and mandatory policies are checked on the server.
```

Tests must not only assert HTTP `403`/`200`. Inspect **databases, exported files, audits, queues, outgoing messages, object storage, signed URLs, and permission assignments** to ensure no unauthorized side effects occurred before returning an error.

## 19. Action-Based Permission Design Checklist

- Does every sensitive business capability have a clear action in the catalog?
- Are action names stable, semantically meaningful, and independent of HTTP methods or UI buttons?
- Are `read`, `list`, `download`, `export`, `share`, `update`, `publish`, and `delete` separated when risks differ?
- Are permission definitions separated from role assignments and grant scopes?
- Does the PEP obtain subject/tenant from authenticated identity and verified membership rather than trusting client-supplied claims?
- Are tenant, project, object, field, and context scopes checked **alongside the action**?
- Are routes, GraphQL, batches, background jobs, exports, and other side-effect paths protected?
- Are new actions or unmatched actions **denied by default**?
- If action hierarchies/aliases exist, are their semantics and tests explicitly documented?
- Do role/permission management APIs have dedicated actions, grantable scopes, and SoD checks?
- Do list/search/count/export filter data on the server rather than hiding items in the UI?
- Are TOCTOU, revocation, caching, and PDP failures protected against?
- Are changes to role permission mappings impact-reviewed across all users/tenants?
- Do audits distinguish action, decision, and enforcement without leaking sensitive data?
- Does the test matrix cover BFLA, BOLA, cross-tenant, mass assignment, nonexistent actions, and background jobs?

## Summary

**Action-based permissions** help a system precisely describe **what a subject is allowed to do** rather than inferring permissions from role names, HTTP methods, or UI elements. A permission like `document:update` or `document:export` identifies the **type of action**, while effective access still depends on **tenant, resource/object, data fields, context, and restrictive policies**. Designing a clear action catalog, assigning permissions to roles with proper controls, mapping every execution path to the right action, applying **deny by default** at the PEP, and testing actual side effects ensure that RBAC/ABAC operate consistently, support **least privilege**, and reduce the risk of BFLA, BOLA/IDOR, and cross-tenant data leakage.
