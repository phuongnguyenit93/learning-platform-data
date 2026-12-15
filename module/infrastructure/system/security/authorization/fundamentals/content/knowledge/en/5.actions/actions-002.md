# Create action

## Learning objectives

After this lesson, you will be able to:

- Explain the **create action** in authorization and why checking creation permissions differs from checking permissions to read, update, or delete an existing object.
- Model a creation request using **subject – action – target resource – context**, even when the new object **does not yet have an ID**.
- Design policies combining **RBAC, ABAC, permissions on the parent/container object**, and **tenant scope** to decide who can create what, where, and with which attributes.
- Enforce `document:create` on the server; prevent **mass assignment**, tampering with `tenantId`/`ownerId`, indirect creation via other APIs, and permission check errors before writing.
- Build a test matrix, audit logs, and policy management practices for the create action.

## 1. What is a create action?

In an authorization system, an **action** is a business operation that a subject wants to perform, such as `document:read`, `document:update`, `invoice:approve`, or **`document:create`**. A **create action** is a request to **create a new resource** or **create a business-meaningful record**.

Example: Lan sends `POST /tenants/A/projects/P1/documents` to create a new document in project P1. The API must answer:

> Is Lan, in tenant A, allowed to create a **document** in **project P1** with the requested attributes?

This is an **authorization decision**. Prior to this, the **authentication** step only determines who is actually calling the API. Lan having a valid login session does not mean Lan is allowed to create documents in every project.

What is special about `create` is that **the object being created does not yet exist**. The policy cannot rely on `newDocument.id` or an ACL attached to the new object itself as in `read/update/delete` operations. Instead, it typically evaluates permissions on the **resource type**, **tenant**, **parent object**, **intended creation scope**, and **proposed attributes**.

| Action | Resource to inspect when deciding | Example |
| --- | --- | --- |
| `document:read` | An **existing** document and its ACL/status | Can Lan view document D1? |
| `document:update` | An existing document and the fields to modify | Can Lan change the title of D1? |
| `document:delete` | An existing document and deletion constraints | Can Lan delete D1? |
| **`document:create`** | Resource type to be created, **containing project**, tenant, and **intended attributes** | Can Lan create a new document in P1? |

**Terminology distinction:** Here, “Create action” refers to **the operation of creating a resource**. **Declaring a new action/permission in the policy catalog** (e.g., defining the `document:create` permission for the first time) is a separate policy administration task; clients must never be exposed to an API that lets them arbitrarily create permission names and assign permissions to themselves.

## 2. Properly representing a create request

We can write a general authorization request as:

```text
authorize(subject, action, target, context) -> PERMIT | DENY

subject = user:lan, member of tenant A, role contributor
action  = document:create
target  = type:document, parent:project/P1 (tenant A)
context = project is active, wants to create with visibility=private
```

For create, `target` needs to represent **the location and scope that will contain the new object**. It can be broken down into parts:

| Component | Data to check | Trusted source |
| --- | --- | --- |
| **Subject** | `subject.id`, account status, tenant membership, and role | Authenticated identity, membership store looked up by the server |
| **Action** | `document:create` | Endpoint/service fixed according to business logic |
| **Target resource type** | Creating a `document` or a `project`, not confused with the parent object | The API or command being executed |
| **Parent/scope** | `project.id`, `project.tenantId`, project membership, project status | Project record loaded and verified by the server |
| **Proposed attributes** | `visibility`, data classification, name, constrained content | Client-submitted data **after validation**, checked against trusted policy |
| **Context** | Active tenant, timestamp, request origin, quota, lock flags | Context verified or computed by the server |

A crucial point: `tenantId` and `projectId` values may appear in the URL, but the client **only proposes where to create**. The server must verify that:

1. The subject is a valid member of the selected tenant.
2. The project actually belongs to that tenant.
3. The subject has the `document:create` permission **in that project**.
4. The attributes of the document to be created do not violate policy, for example not publishing to the entire tenant when the project forbids broad sharing.

Do not use `createdBy`, `ownerId`, `tenantId`, `role`, or `acl` fields from the request body as the basis for authorization: these are fields a client can spoof. They must be **determined by the server or controlled through separate administrative APIs**.

## 3. Server-side create decision flow

```mermaid
flowchart TD
    A[Client sends create request] --> B[Server authenticates actor]
    B --> C{Valid identity?}
    C -->|No| X[401]
    C -->|Yes| D[Parse and validate input data]
    D --> E[Read tenant membership and parent from DB]
    E --> F{Parent and tenant in valid scope?}
    F -->|No| Y[403 or 404 per policy]
    F -->|Yes| G[PDP evaluates action:create, role, attributes, context]
    G --> H{PERMIT?}
    H -->|No| Z[403 / deny, write log]
    H -->|Yes| I[Re-verify required conditions at write time]
    I --> J[Server assigns tenant, owner, ID and creates object]
    J --> K[201 Created / result and audit]
```

According to policy architecture:

- **PEP – Policy Enforcement Point:** Controller/service intercepts the operation and enforces the `PERMIT/DENY` result.
- **PDP – Policy Decision Point:** Function or service that makes a decision based on subject, action, target, and context.
- **PIP – Policy Information Point:** Trusted store of information on roles, groups, projects, tenants, quotas, and status.
- **PAP – Policy Administration Point:** Place where policies, permissions, and versions are managed, with review and testing.

Not every create request ends with `201`. Invalid data may return `400/422`; lack of valid authentication is usually `401`; lack of permission is `403`; a parent object that does not exist within scope may be `404`. If a version/unique key conflict occurs, `409` may be used. **HTTP status codes describe the outcome**, not replace the authorization decision.

## 4. Combining RBAC, ABAC, parent permissions, and tenant

Consider a product storing documents in projects belonging to each tenant. We specify:

| Condition | Rule |
| --- | --- |
| **Tenant isolation** | The actor and the project must belong to the active tenant; there is no default cross-tenant permission. |
| **RBAC** | Only `contributor` or `admin` **in that tenant** has permission to create documents. |
| **Parent-level permission** | The actor must be in the list of allowed document creators of the **specific project** (or an equivalent ACL/group). |
| **ABAC – status** | The project must be `active`; if `archived`, deny. |
| **ABAC – proposed data** | Do not create a document with `visibility=tenant` when the project only allows `private`. |
| **Default** | If any mandatory condition is not met, `DENY`. |

Suppose Lan is a `contributor` in tenant A and is allowed to create documents in P1; Minh is also a `contributor` in A but only has creation permission in P2. Lan can create in P1, while Minh is denied in P1 despite having the **same role**. Neither can use their role in A to create data in tenant B.

A policy can be expressed as:

```text
PERMIT document:create if and only if:
    subject.active
    AND membership(subject, tenant).active
    AND membership.role IN {contributor, admin}
    AND project.tenantId == tenant
    AND project.status == active
    AND subject has create permission in project
    AND proposedAttributes comply with project rules
DENY in all other cases.
```

The allow conditions **must be combined with AND** under this illustrative policy. An explicit `DENY` ACL grant, if supported by the system, also needs a clear precedence rule such as **deny-overrides**. Do not turn `admin` into a flag that bypasses all tenant, status, or business safety constraints.

## 5. Authorization for create: permissions on an object that does not yet exist

Create exposes a design trap: **“object-level permission checking” does not mean “only checking an existing object ID”**.

Common target types:

| Create type | Target to check | Permission example |
| --- | --- | --- |
| Create an object **inside a container** | Tenant + containing folder/project | `document:create` on project P1 |
| Create a **tenant-level** resource | Tenant + resource type + quota/policy | `project:create` in tenant A |
| Create a **child** of an object | Parent object and relation to actor | `comment:create` on ticket T9 |
| Create an account or member | Tenant + invited target + admin permission | `member:invite` into tenant A |
| Create a sensitive object | Parent object + proposed attributes + separation of duties | `payment:create` under an allowed account |

For example, `comment:create` on a ticket differs from `ticket:update`. A user may be allowed to comment but not change the ticket owner or status. Similarly, creating a new project does not grant permission to add oneself as a tenant admin.

For systems using **ACL** or **ReBAC**, the policy can rely on `canCreateChild(subject, parent)`. For **ABAC**, the policy can control `draft.classification`, `draft.visibility`, and security labels. With **RBAC**, the role permits performing the operation type. They must be combined with tenant boundaries.

Once created, **read/update/delete** permissions on the new object are **separate decisions**. The policy must determine the initial owner and ACL at creation time; do not implicitly assume “the creator gets full permissions” unless business rules specify so.

## 6. TypeScript example: document creation permission decision

The example below is a **pure PDP** for `document:create`. Data about the actor, membership, and project is loaded by the server from authoritative sources; `draft` is created after validation. The example requires both `admin` and `contributor` to have create permission on the project. Requiring a project-specific permission is an **illustrative policy choice**, not a universal rule for all systems.

```ts
type Role = "viewer" | "contributor" | "admin";
type Visibility = "private" | "tenant";
type Action = "document:create";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Principal = {
  id: string;
  active: boolean;
  memberships: Record<string, Membership | undefined>;
};

type Project = {
  id: string;
  tenantId: string;
  status: "active" | "archived";
  creatorIds: string[]; // Set of IDs allowed to create, managed by the server.
  allowTenantVisibility: boolean;
};

type DocumentDraft = {
  title: string;
  body: string;
  visibility: Visibility;
};

type CreateRequest = {
  subject: Principal | null;
  action: Action;
  activeTenantId: string;
  parent: Project;
  draft: DocumentDraft;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-create-v1";

function decision(
  effect: Decision["effect"], reason: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function authorizeCreate(req: CreateRequest): Decision {
  const { subject, action, activeTenantId, parent, draft } = req;
  if (!subject || !subject.active) {
    return decision("DENY", "NO_ACTIVE_SUBJECT");
  }
  if (action !== "document:create") {
    return decision("DENY", "UNSUPPORTED_ACTION");
  }
  if (!activeTenantId || parent.tenantId !== activeTenantId) {
    return decision("DENY", "TENANT_MISMATCH");
  }

  const membership = subject.memberships[activeTenantId];
  if (!membership?.active ||
      membership.tenantId !== activeTenantId) {
    return decision("DENY", "NO_TENANT_MEMBERSHIP");
  }
  if (membership.role !== "contributor" &&
      membership.role !== "admin") {
    return decision("DENY", "ROLE_NOT_ALLOWED");
  }
  if (parent.status !== "active") {
    return decision("DENY", "PROJECT_NOT_ACTIVE");
  }
  if (!parent.creatorIds.includes(subject.id)) {
    return decision("DENY", "NO_PARENT_CREATE_RIGHT");
  }

  // Also check the attributes that the NEW object is intended to carry.
  if (draft.visibility !== "private" &&
      draft.visibility !== "tenant") {
    return decision("DENY", "INVALID_VISIBILITY");
  }
  if (draft.visibility === "tenant" &&
      !parent.allowTenantVisibility) {
    return decision("DENY", "TENANT_VISIBILITY_FORBIDDEN");
  }
  if (typeof draft.title !== "string" ||
      draft.title.trim().length === 0 ||
      typeof draft.body !== "string") {
    return decision("DENY", "INVALID_DRAFT");
  }

  return decision("PERMIT", "CREATE_ALLOWED");
}
```

The function above **does not write to the database itself**. It can be unit tested independently and invoked by an API, service command, or batch job. Key points to understand:

- `activeTenantId` selected by the client is only a **target parameter**; tenant permission is checked via trusted membership and `parent.tenantId`.
- `creatorIds` illustrates permission at the parent object. When using groups/ACLs/role bindings, the PIP must compute **effective permissions** from currently active relationships, avoiding trusting client-sent group lists.
- `visibility` is an **intended attribute of the new document**; it must be checked before creation so a document is not inadvertently published to a broader scope.
- In production code, **runtime schema validation** is needed for all critical attributes, because TypeScript types do not prevent forged JSON payloads at runtime.
- A `PERMIT` decision is only valid for the **data and point in time checked**; before committing, sensitive conditions need to be protected again.

## 7. Endpoint example: never let the client choose owner, tenant, or ACL

A common vulnerability in create APIs is **mass assignment**: taking the entire JSON body and passing it directly into the ORM. If the body contains `createdBy`, `tenantId`, `acl`, or `isPublished`, an attacker may try to create a record under someone else's identity, in another tenant, or with broad access rights.

**Dangerous pattern:**

```ts
// BAD EXAMPLE — do not use in a real application.
const document = await db.documents.create({
  data: request.body, // Body may contain tenantId, createdBy, acl...
});
```

**Safer flow (pseudocode, framework/ORM dependent):**

```ts
async function createDocumentHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const projectId = request.params.projectId;

  // Accept only title, body, visibility; reject unknown/forbidden fields
  // such as id, tenantId, projectId, createdBy, ownerId, role, acl.
  const draft = parseDocumentDraftStrict(request.body);
  if (!draft.ok) return http(422);

  const subject = await loadTrustedPrincipal(identity.id);
  const project = await db.projects.findFirst({
    where: { id: projectId, tenantId },
  });
  if (!project) return http(404);

  const check = authorizeCreate({
    subject,
    action: "document:create",
    activeTenantId: tenantId,
    parent: project,
    draft: draft.value,
  });
  auditAuthorizationDecision(identity.id, project.id, check);
  if (check.effect !== "PERMIT") return http(403);

  return db.transaction(async tx => {
    // Re-protect project/membership/permission state at commit time,
    // combining locks or write conditions depending on DB consistency requirements.
    const current = await reloadCreatePolicyFacts(tx, identity.id,
      projectId, tenantId);
    const recheck = current && authorizeCreate({
      subject: current.subject,
      action: "document:create",
      activeTenantId: tenantId,
      parent: current.project,
      draft: draft.value,
    });
    if (!recheck || recheck.effect !== "PERMIT") {
      throw new AccessDeniedError();
    }

    const created = await tx.documents.create({
      data: {
        tenantId: current.project.tenantId,
        projectId: current.project.id,
        createdBy: identity.id,
        title: draft.value.title,
        body: draft.value.body,
        visibility: draft.value.visibility,
        // ID, default ACL, timestamps are determined by the server/DB.
      },
    });
    return http(201, allowedCreateResponse(created));
  });
}
```

This is **pseudocode**: functions like `verifySession`, `parseDocumentDraftStrict`, `reloadCreatePolicyFacts`, `AccessDeniedError`, and `allowedCreateResponse` must be implemented in the application. Transaction conditions are **only strong enough** if the database's locking/isolation/conditional write mechanism prevents invalid changes between the final check and the write operation. For sensitive permissions, clearly define immediate revocation requirements and choose an appropriate synchronization mechanism.

**Trusted value sources after creation:**

| Field | Who decides? | Why? |
| --- | --- | --- |
| `id` | Server/DB | Avoid ID squatting or creating invalid links |
| `tenantId` | From the real loaded and verified project | Prevent cross-tenant creation |
| `projectId` | From the verified parent object | Prevent attaching a document to an unauthorized project |
| `createdBy` | From the authenticated principal | Prevent owner/creator spoofing |
| `acl`/default permissions | Server policy; separate sharing operations when needed | Prevent self-granting elevated permissions |
| `title`, `body`, `visibility` | Proposed by client after validation **and** policy | Business data must still obey constraints |

Just because a document was created successfully does not mean the creator has unlimited edit/delete/share rights. Post-creation permissions must follow separate read/update/delete policies, and default ACLs must be applied consistently.

## 8. Indirect creation paths that are easily overlooked

In real applications, new data can originate from many call paths, not just the “Create” button in the UI:

| Operation path | What must be controlled |
| --- | --- |
| `POST /documents` | Check `document:create` on tenant and parent before inserting |
| `PUT /documents/{id}` with upsert | The **insert** branch needs create permission, the update branch needs update permission; do not use a single vague check |
| Copy document (`duplicate/copy`) | Check permission to **read the source** and **create at the destination**; do not automatically copy sensitive ACLs |
| CSV import or bulk creation | Check each target object/scope, limit count, handle partial errors safely |
| Creation via internal API/GraphQL | Enforce permissions in shared service/command, not only at gateway or UI |
| Background jobs, events, workflows | Check service principal or appropriate delegation context; clearly identify who the real actor is |
| Create comment, invitation, file attachment | Separate `comment:create`, `member:invite`, `attachment:create` permissions; do not infer from parent edit permission |
| Creation with admin privileges | Still enforce tenant boundaries, resource status, audit, and business obligations unless explicitly exempted |

For example, a user is only allowed to view a source document in tenant A but wants to **copy it to project B**. Being allowed to read the source does not mean being allowed to create in B; **two actions on two resources/scopes** must be checked. If the data classification attribute forbids moving it to another tenant, it must also be denied even if the user has create permission in B.

In systems using asynchronous events, a user's permissions can change after a job is enqueued. The design must clarify whether to handle permissions at **request submission time** or **execution time**, matching the risk level; never let a worker use a broadly privileged account to inadvertently bypass tenant boundaries (**confused deputy**).

## 9. Policy management and auditing create

An action should have a **stable, business-meaningful permission name**, such as `document:create`, `invoice:create`, `project:create`. Avoid inferring all permissions from the HTTP verb: `POST` could be a search, approve, import, or create operation; `PUT` can sometimes create a new object.

When adding a new action:

1. Clearly define the **resource type**, **scope**, and **allow conditions**.
2. Assign permissions to roles/groups/ACLs with appropriate scope, reviewed under **least privilege**.
3. Update the PDP/PEP, input schema, and default owner/ACL rules.
4. Test different permissions across tenants and parents, defaulting to `DENY` for unconfigured actions.
5. Version policies and maintain a rollback plan if permissions are opened too broadly.

Record audit logs for both **the decision** and **the insert outcome**. A useful record may include:

| Field | Example | Meaning |
| --- | --- | --- |
| `timestamp`, `requestId` | Timestamp and correlation ID | Correlate the request across processing steps |
| `subjectId`, `tenantId` | `user:lan`, `tenant:A` | Who requested and in which tenant |
| `action`, `resourceType`, `parentId` | `document:create`, `document`, `project:P1` | What type is created and inside which container |
| `decision`, `reason`, `policyVersion` | `DENY`, `ROLE_NOT_ALLOWED`, `v1` | Explain the decision by policy version |
| `createdResourceId` (if succeeded) | `document:D20` | Link to the new object |
| `executionOutcome` | `committed`, `blocked`, `failed` | Distinguish authorization grant from successful transaction |

Do not log access tokens, passwords, full request bodies containing document content, or unnecessary sensitive data. Detailed reason codes may stay in internal logs only, because overly specific client messages can leak the existence of other projects or tenants.

## 10. Create permission test matrix

Suppose Lan is a `contributor` in tenant A and is allowed to create documents in project P1; P1 belongs to A, is `active`, and only allows `visibility=private`. P2 also belongs to A but Lan does **not** have create permission there; P3 belongs to tenant B. The following cases verify both the **decision** and **actual API/DB behavior**:

| Case | Scenario | Expected decision | Server-side verification |
| --- | --- | --- | --- |
| 1 | Lan creates a private document in P1 | `PERMIT` | New record exists, tenant/owner come from server |
| 2 | Lan creates a `visibility=tenant` document in P1 | `DENY` | No record created |
| 3 | Lan creates a document in P2 | `DENY` | Tenant role cannot be used to bypass project ACL |
| 4 | Lan calls tenant A with `projectId=P3` belonging to B | `DENY`/`404` | No record in A or B |
| 5 | A `viewer` in A is added to P1's creator list | `DENY` | Parent permission does not replace create role |
| 6 | Lan's account is disabled or loses membership in A | `DENY` | No new writes after revocation takes effect |
| 7 | P1 transitions to `archived` | `DENY` | No creation in closed project |
| 8 | Body spoofs `createdBy`, `tenantId`, `acl` | Reject input or ignore fields per safe convention | Spoofed values are not accepted |
| 9 | `PUT` upsert on nonexistent ID; actor only has update permission | `DENY` for create branch | No insert via update permission |
| 10 | Allowed to read document in A, copies to project P3 of B without create permission in B | `DENY` | No copy created in B |
| 11 | Permission in P1 is revoked between check and insert | Must not write against revocation contract | Transaction/conditional write protects conditions |
| 12 | Server lacks membership/role or PDP fails | `DENY` (fail closed) | Errors do not turn into `PERMIT` |
| 13 | New action `document:publish-and-create` has no policy yet | `DENY` | Do not fall back to “logged in” |

Testing methods should be combined:

- **PDP unit tests:** generate combinations of role, project status, tenant, and draft; test exact `visibility` boundaries, missing permissions, and deny/permit conflicts.
- **API/DB integration tests:** call endpoints directly with multiple principals, swapping `tenantId`, `projectId`, and body; confirm **no record is created** in denied cases.
- **Property-based tests:** for every project belonging to tenant B, an actor with permissions only in A cannot create in B; for every `archived` project, no actor can create unless policy explicitly exempts them.
- **Race/concurrency tests:** revoke membership, change project status, and alter ACLs while a request is awaiting commit.
- **Indirect creation paths:** test copy, import, upsert, GraphQL, and background jobs rather than only the UI create button.

When policies change, the expected results table must be reviewed against business requirements before updating tests, avoiding tests that merely mirror whatever conditions are currently written in code.

## 11. Scenario exercise

A project management platform has two tenants `North` and `South`:

- An is a `contributor` of `North`, listed as allowed to create in project `N-1` but not in `N-2`.
- `N-1` is `active` and allows only `private` documents; `N-2` is `archived`.
- Binh is an `admin` of `South`, not a member of `North`.
- The API `POST /tenants/{tenantId}/projects/{projectId}/documents` applies the policy in section 4.

Determine whether creation is allowed, and why:

1. An creates a `private` document in `North/N-1`.
2. An creates a `tenant` document in `North/N-1`.
3. An creates a `private` document in `North/N-2`.
4. Binh creates a document in `North/N-1` using the admin role in `South`.
5. An creates a document in `North/N-1` while sending a body with `createdBy="binh"` and `tenantId="South"`.
6. A job already accepted a creation request in N-1, but right before writing, An's permission is revoked.

**Reference answers:**

| Question | Result | Reason |
| --- | --- | --- |
| 1 | `PERMIT` | Valid tenant, role, parent permission, status, and visibility |
| 2 | `DENY` | Proposed data has visibility exceeding project policy |
| 3 | `DENY` | Project is archived and An lacks permission in N-2 |
| 4 | `DENY` | Admin in South does not grant permission in North |
| 5 | Do not create from spoofed body | Strict schema rejects forbidden fields; server always controls owner/tenant |
| 6 | Depends on revocation contract; must not write against permissions when immediate effect is required | Needs re-evaluation and appropriate transaction constraints |

## 12. Key takeaways

**A create action is decided before the new object exists.** Therefore, the right question is: **who wants to create what resource type, in which tenant and parent, with what attributes, at what time?** The decision must use authenticated identity, tenant-scoped role, parent/ACL permissions, ABAC attributes, and trusted context. The server must enforce `document:create`, determine ID/owner/tenant/ACL itself, prevent indirect creation paths from bypassing policy, and re-verify critical preconditions at write time. Policies must **deny by default, be audited, and be tested at both the PDP and API/DB layers**.
