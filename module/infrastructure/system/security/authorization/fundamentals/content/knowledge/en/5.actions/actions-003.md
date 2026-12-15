# Update action in Authorization

## 1. What is an update action?

In an **authorization** system, an **update action** is an operation that **changes the state or data of an existing resource**. Examples include editing a document's title, updating a task assignee, changing a shipping address, or modifying a tenant's configuration.

An update request does not merely ask *"does this user have permission to edit?"*—it needs to ask completely:

> **Which subject** wants to **change what**, on **which object**, from **what current state** to **what new state**, in **what context**?

For example, Binh has the `editor` role in tenant `T1`. Binh is allowed to edit the content of draft document `D12` that he owns, but may not necessarily be allowed to edit published documents, change the owner, downgrade security classification, or edit documents in tenant `T2`.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the update action connects the **subject – action – resource – context** model with RBAC, ABAC, object-level and tenant authorization, while requiring server-side enforcement, policy management, auditing, and testing for access vulnerabilities.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish update permissions from read, create, delete, and special business operations.
2. Identify the object, data fields, and state transitions that a policy must check before updating.
3. Write update policies combining role, tenant, per-object permissions, and current attributes.
4. Enforce update permissions on the server, restrict modifiable fields, and prevent unauthorized changes via the request body.
5. Test for vulnerabilities such as **BOLA/IDOR**, **mass assignment**, privilege escalation, missing field-level authorization, and **TOCTOU**.

## 2. What does an update request contain?

Suppose the API receives:

```http
PATCH /api/tenants/T1/documents/D12
Content-Type: application/json

{
  "title": "New Operations Guide",
  "body": "Revised content"
}
```

Authorization check model:

```text
decision = authorize(
  subject,       // authenticated user + membership / role
  action,        // document:update-content
  resource,      // document D12 with trusted original data
  proposedChange,// set of fields and proposed new values
  context        // tenant, MFA, session, timestamp, ...
)
```

| Component | Question to answer | Example |
| --- | --- | --- |
| **Subject** | Who is editing? Where do they have active membership? | `user:Binh`, role `editor` in `T1` |
| **Action** | What operation is actually intended? | `document:update-content` |
| **Resource** | Which specific object is being edited? What is its pre-update state? | `D12`, belongs to `T1`, `ownerId=Binh`, `status=draft` |
| **Proposed change** | Which fields will be changed, and to what values? | `title`, `body`; no `ownerId` |
| **Context** | Which session or business conditions apply? | Verified active tenant, valid session |
| **Policy** | What conditions allow or deny? | `editor` may edit content of a draft they own, in the same tenant |

`Proposed change` can be treated as an **action attribute**, **request context**, or **intended resource state**, depending on engine design. What matters is that the policy can evaluate **which fields are modified** and **the impact of the new values**, rather than only knowing the request uses `PATCH`.

### Distinguishing HTTP methods and authorization actions

| API/HTTP | Permission action to consider | Why? |
| --- | --- | --- |
| `GET /documents/D12` | `document:read` | Data access only; grants no edit rights |
| `PATCH /documents/D12` to change `title` | `document:update-content` | Routine data editing |
| `PATCH /documents/D12` to change `ownerId` | `document:transfer-ownership` | Transfers object control, higher risk |
| `PATCH /documents/D12` to change `classification` | `document:change-classification` | May expose or restrict sensitive data |
| `POST /documents/D12/publish` | `document:publish` | Business state change with separate conditions |
| `DELETE /documents/D12` | `document:delete` | Different consequences and conditions from editing content |

The `PUT`, `PATCH`, or `POST` method **does not determine the permission by itself**. One API may use `PATCH` for many changes with vastly different sensitivity levels. Bundling them into a single broad `update` permission can allow someone permitted to edit content to also change ownership or lower security classification. Therefore, **name actions by business meaning and required privilege level**, rather than only by HTTP method.

## 3. Layers of conditions to check before updating

### 3.1. Authentication and subject permissions

The server must verify the session/token, determine a trusted `subjectId`, and load active roles or entitlements at the appropriate scope. **Authentication** only proves a valid session; **authorization** decides whether the subject can modify a specific resource.

The `document:update-content` permission is typically granted via role (`editor`, `admin`), ACL, group, `owner` relationship, or a combination thereof. A role in tenant `T1` has no default effect in `T2`.

### 3.2. Right object and right tenant

The object must be looked up from trusted data. If a request contains `documentId=D12` or `tenantId=T1`, these strings are **object/scope selector parameters**, not proof of authorization.

Two conditions must be examined separately:

1. The subject's membership is active in the working tenant verified by the server.
2. The resource actually belongs to that tenant and any parent/child relationships used in the policy are valid.

Checking only the role without checking the object ID can cause **Broken Object Level Authorization (BOLA/IDOR)**: a user replaces `D12` with another document's ID and edits content beyond their permissions.

### 3.3. Current state and state transitions

Update permissions may depend on `status`, `lock`, `version`, `classification`, `assigneeId`, `ownerId`, or approval workflows.

Example:

```text
ALLOW document:update-content WHEN:
  membership is active in the verified tenant
  AND document.tenantId == activeTenantId
  AND (
    role == admin
    OR (role == editor AND document.ownerId == subject.id)
  )
  AND document.status == draft
  AND proposedChange contains only [title, body]

DEFAULT: DENY
```

If a document is already `published` or `archived`, a different action such as `document:create-revision` may be required instead of allowing direct edits. If an operation changes status from `draft` to `published`, write a separate rule for **valid state transitions** and who is allowed to approve them. Do not allow clients to change the `status` field via a general content update command.

### 3.4. Allowed fields and new values

Two users who both have `document:update-content` may have different field restrictions. For instance, an `editor` may edit `title` and `body`; an `admin` may also update metadata, yet changing `classification`, `ownerId`, or `tenantId` still requires specific policies and actions.

The policy must answer both questions:

- **Field-level authorization:** is the subject allowed to modify this field?
- **Value / transition authorization:** is the new value allowed and is the transition from the old state valid?

For example, being allowed to change `assigneeId` does not mean a user can assign it to a user in a different tenant. Someone allowed to change `classification` might only be allowed to raise security levels; downgrading from `restricted` to `public` needs separate approval.

## 4. RBAC, ABAC, ACL, and field-level permissions for update

| Check mechanism | Required facts | Illustrative update rule |
| --- | --- | --- |
| **RBAC** | Subject's role by scope | `editor` has `document:update-content` |
| **ABAC** | Subject, resource, context attributes | Edit only when `document.status=draft` and session meets required assurance level |
| **ACL** | Direct permissions assigned per object | `(subjectId, documentId, write)` is active |
| **ReBAC** | Subject – resource relationship | Owner or collaborator with `can_edit` relation |
| **Tenant isolation** | Membership and actual tenant of resource | `membership.tenantId = document.tenantId = activeTenantId` |
| **Field-level policy** | List of fields and proposed values | `editor` edits only `title`, `body`; changing `ownerId` needs a different permission |

These mechanisms complement one another. A policy can simultaneously require `editor` (RBAC), matching `ownerId` (attribute/relation), document still `draft` (ABAC), belonging to the user's tenant, and updated fields within the allowed set.

**A granted entitlement** such as the `editor` role is only one input. **The authorization decision** must be computed based on the ongoing update request, the current resource, and the context. Having an entitlement does not automatically allow editing every resource.

## 5. Business example: editing documents in a multi-tenant SaaS

Suppose there are two tenants `T1` and `T2`. A document has attributes `id`, `tenantId`, `ownerId`, `status`, `classification`, `title`, `body`, `version`.

Business rules of the **illustrative example**:

1. The user must have an active membership in the active tenant.
2. The document must belong to that exact tenant.
3. Only the `editor` who owns the document or an `admin` of the tenant may edit **`title` and `body`** when the document is in `draft` status.
4. Changing `ownerId`, `tenantId`, `classification`, or `status` is not part of `document:update-content`; it must have a separate action and workflow.
5. When updating, version/status must be checked to avoid overwriting a version that has changed.

| Subject | Resource / proposed change | Outcome | Explanation |
| --- | --- | --- | --- |
| Binh: `editor` in `T1` | Binh's draft document in `T1`; change `title` | `ALLOW` | Role, owner, status, and field are all valid |
| Binh: `editor` in `T1` | An's draft document in `T1`; change `body` | `DENY` | Not the owner |
| Binh: `editor` in `T1` | Binh's draft document in `T2`; change `title` | `DENY` | Violates tenant boundary |
| An: `admin` in `T1` | Someone else's draft document in `T1`; change `body` | `ALLOW` | Admin in the right tenant can edit content |
| An: `admin` in `T1` | `published` document in `T1`; change `title` | `DENY` | Direct editing of published documents is disallowed |
| Binh: `editor` in `T1` | Binh's document in `T1`; change `ownerId` | `DENY` | This field requires another action |
| An: `admin` in `T1` | Draft document in `T1`; change `classification` via content edit API | `DENY` | Must use a separate rule to change classification |
| An: `admin` in `T1` | Draft document in `T1`; stale version | Conflict, do not overwrite | Permission may be valid, but write precondition no longer holds |

The last case highlights a distinction: **authorization allowing** does not mean **the write command is guaranteed to succeed**. The update command must still obey data constraints, version checks, and actual state at write time.

## 6. Designing the server-side update enforcement point

A system can separate the **Policy Decision Point (PDP)**—which evaluates policies—and the **Policy Enforcement Point (PEP)**—which enforces the decision. In small applications, both can live in the same service; what matters is that no update path bypasses the PEP.

```mermaid
flowchart TD
    A["Client sends ID + update content"] --> B["PEP: authenticate session and tenant"]
    B --> C["Parse/validate payload by action"]
    C --> D["Load membership and resource from server"]
    D --> E["PDP evaluates subject + action + resource + changes + context"]
    E --> F{"Decision ALLOW?"}
    F -->|No| G["Deny, do not write data"]
    F -->|Yes| H["Write with tenant, status, version constraints"]
    H --> I{"Write conditions still hold?"}
    I -->|No| J["409 Conflict / appropriate retry handling"]
    I -->|Yes| K["Save update successfully"]
    G --> L["Log decision / appropriate result"]
    J --> L
    K --> L
```

### 6.1. Pure policy function (TypeScript)

The code below models the **decision** for `document:update-content` and accepts only the `title` and `body` fields. Authentication, database queries, and updates happen outside the function:

```ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "archived";
  version: number;
};

type ContentPatch = {
  title?: string;
  body?: string;
};

type UpdateDecision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

function authorizeContentUpdate(input: {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  resource: DocumentRecord | null;
  patch: ContentPatch;
}): UpdateDecision {
  const { subjectId, activeTenantId, membership, resource, patch } = input;
  const deny = (reason: string): UpdateDecision => ({ effect: "DENY", reason });

  if (!membership?.active || !resource) return deny("missing-access-data");
  if (
    membership.tenantId !== activeTenantId ||
    resource.tenantId !== activeTenantId
  ) return deny("tenant-mismatch");
  if (resource.status !== "draft") return deny("document-not-draft");

  const mayEdit = membership.role === "admin" ||
    (membership.role === "editor" && resource.ownerId === subjectId);
  if (!mayEdit) return deny("insufficient-permission");

  // Defensive check; the API must still validate actual types/values.
  const keys = Object.keys(patch);
  if (
    keys.length === 0 ||
    keys.some((key) => key !== "title" && key !== "body")
  ) return deny("disallowed-update-field");

  return { effect: "ALLOW", reason: "update-content-permitted" };
}
```

**Note:** `ContentPatch` is a TypeScript type that only assists at compile time; a malicious client can still send JSON containing extra fields. The server must **parse, type-check, and restrict fields and values at runtime** before passing data into the policy and before writing to the database.

### 6.2. Parsing payload against an allowlist of fields

The input validation example below rejects payloads containing unknown fields; never spread raw input JSON directly into a persistence object:

```ts
function parseContentPatch(raw: unknown): ContentPatch {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new ValidationError("Body must be an object");
  }

  const data = raw as Record<string, unknown>;
  const keys = Object.keys(data);
  if (
    keys.length === 0 ||
    keys.some((key) => key !== "title" && key !== "body")
  ) {
    throw new ValidationError("Unsupported update field");
  }

  const patch: ContentPatch = {};
  if ("title" in data) {
    if (typeof data.title !== "string" || data.title.length === 0 || data.title.length > 200) {
      throw new ValidationError("Invalid title");
    }
    patch.title = data.title;
  }
  if ("body" in data) {
    if (typeof data.body !== "string" || data.body.length > 100_000) {
      throw new ValidationError("Invalid body");
    }
    patch.body = data.body;
  }
  return patch;
}
```

This is a minimal example; real implementations must also account for string normalization, request size limits, nested JSON structures, business logic validation, and output encoding/XSS protection when rendering content. Do not rely on the frontend hiding sensitive fields.

### 6.3. Permission check point in the API

The data access functions below are **illustrative interfaces**, not built-in libraries:

```ts
async function updateDocumentContent(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const patch = parseContentPatch(await request.json());

  const membership = await loadMembership(session.userId, activeTenantId);
  const resource = await findDocumentInTenant(documentId, activeTenantId);
  const decision = authorizeContentUpdate({
    subjectId: session.userId,
    activeTenantId,
    membership,
    resource,
    patch,
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "document:update-content",
    tenantId: activeTenantId,
    resourceId: documentId,
    decision: decision.effect,
    reasonCode: decision.reason,
    policyVersion: "content-update-v1",
  });

  if (decision.effect !== "ALLOW" || !resource) {
    throw new ForbiddenError();
  }

  // The write function must re-verify DB conditions at update time.
  const updated = await updateDraftDocumentWithVersion({
    tenantId: activeTenantId,
    documentId: resource.id,
    expectedVersion: resource.version,
    patch,
  });

  if (!updated) throw new ConflictError("Document has changed");
  await auditDocumentChanged({
    subjectId: session.userId,
    tenantId: activeTenantId,
    documentId: resource.id,
    newVersion: updated.version,
  });

  return toAuthorizedDocumentView(updated);
}
```

Looking up the object within tenant scope and checking the tenant in the policy provides two layers of defense. The `updateDraftDocumentWithVersion` function must also update matching `tenantId`, `id`, `status=draft`, and `version=expectedVersion`; if the system must guarantee that permission revocation takes effect immediately during a write, it must design a mechanism to check membership/permissions consistently with the update operation rather than relying only on a stale snapshot.

`toAuthorizedDocumentView` must also apply **field-level read permissions** before returning the result; permission to edit one field does not automatically mean permission to view every other field of the resource.

### 6.4. Conditional constraints in the database

The SQL example demonstrates the principle of checking at write time, using **bound parameters** and a verified record:

```sql
UPDATE documents
SET title = COALESCE(:new_title, title),
    body = COALESCE(:new_body, body),
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, tenant_id, owner_id, status, version;
```

This example assumes `null` means **no change**; therefore, if the business logic allows clearing a value with `null`, you must distinguish *an omitted field* from *a field set to null*, rather than using `COALESCE`. The `:verified_tenant_id` parameter must be verified by the server, not taken directly from JSON. The `version` clause detects concurrent updates, but does not replace policy evaluation.

For systems requiring prevention of writes after concurrent permission revocation, transaction-level permission checks, data constraints, or appropriate synchronization mechanisms can be added. Never assume that checking permissions before an asynchronous operation guarantees permissions remain valid at write time.

## 7. Special update types and why actions should be separated

| Business update | Suggested action | Conditions beyond content editing permission |
| --- | --- | --- |
| Edit title/body | `document:update-content` | Correct owner/role, tenant, `status=draft`, allowed fields |
| Change owner | `document:transfer-ownership` | Actor has transfer rights; new owner is valid within allowed scope |
| Change data classification | `document:change-classification` | Data governance permission, MFA/approval if needed; validate new value |
| Submit for review | `document:submit-review` | Valid workflow transition from `draft` to `in-review` |
| Publish | `document:publish` | Allowed role only, document eligible and approved |
| Lock document | `document:lock` | Management permission, check current state |
| Change sharing permissions | `document:manage-access` | Cannot grant oneself higher rights or share outside policy |
| Update tenant settings | `tenant-settings:update` | Tenant admin of the exact scope only, may require MFA |

Separating actions makes the **principle of least privilege** clearer. Sensitive operations can have dedicated policies, strong authentication, approvals, separate logs, or stronger consistency guarantees.

### Updates on parent/child resources

Suppose a user updates task `K5` in project `P9`:

```text
PATCH /tenants/T1/projects/P9/tasks/K5
```

The server must verify that `K5` actually belongs to `P9` and that both belong to the allowed scope. Do not trust the string `P9` in the URL and apply that project's permissions to just any task with ID `K5`. If a task moves to another project, parent-based authorization conditions must be evaluated against the current relationship.

### Bulk updates

With `PATCH /tasks/bulk-update`, each item may belong to a different owner, project, tenant, or status. Do not check permission on the first item and then update all of them. Policy must be evaluated for **each resource and each change**; the system must clearly define **all-or-nothing** transactions vs. **partial success**, while ensuring no denied resource is ever updated.

## 8. Common vulnerabilities around update actions

| Vulnerability/mistake | Manifestation | Mitigation |
| --- | --- | --- |
| **BOLA/IDOR** | Swapping `documentId` to edit someone else's document | Check resource instance, owner/ACL, and tenant on the server |
| **Broken Function Level Authorization** | Regular user calls an admin update endpoint | Protect action/endpoint by role and policy, not just hiding UI buttons |
| **Mass assignment / overposting** | Adding `isAdmin`, `ownerId`, or `tenantId` in JSON to alter permissions/scope | Parse payload using an allowlist, separate actions for sensitive fields |
| **Missing field-level authorization** | Has permission to edit title yet can change `classification` | Check allowed field set and new values; restrict written columns in DB |
| **Cross-tenant access** | `editor` role in `T1` edits resource in `T2` | Bind tenant at membership, queries, and policy |
| **Unauthorized state transition** | Sending `status=published` via content edit API | Dedicated workflow actions with old/new state checks |
| **TOCTOU / race condition** | Document is locked or changes owner after check, before write | Transactions, conditional updates, version checks, and re-verification when needed |
| **Stale entitlement/cache** | Revoked user still uses old role to edit | Synchronize revocation, check trusted permissions, appropriate TTL/invalidation |
| **Frontend check instead of server** | Edit button hidden, yet direct API call still updates | Server must act as PEP for every write path |
| **Unprotected secondary update paths** | Imports, background jobs, webhooks, GraphQL mutations bypass policy | Design shared policies and service guards, test all write entry points |

**CSRF** must also be considered if the API relies on cookies automatically sent by the browser: an update request can be triggered from another site if proper CSRF protections are missing. User-based authorization checks are still required, but **do not replace** CSRF defenses. Likewise, data validation does not replace authorization.

## 9. Policy management, auditing, and error responses

Update policies should have an **ID, version, owner, and default-deny rule**. When changing permissions (e.g., allowing `editor` to edit `in-review` documents), review and test the impact on other tenants, roles, and states. Do not use a blanket `ALLOW` for all actions, as it easily disables object-level and field-level guardrails.

Distinguish **two types of events**:

- **Authorization decision:** subject, action, resource ID/type, tenant, policy version, `ALLOW`/`DENY`, appropriate reason code, timestamp.
- **Mutation outcome:** whether the write succeeded or failed, before/after ID/version, names of changed fields, actor, and correlation ID to match with the authorization decision.

Example internal log (without sensitive field contents):

```json
{
  "event": "document.update",
  "subjectId": "u17",
  "tenantId": "T1",
  "resourceId": "D12",
  "action": "document:update-content",
  "policyVersion": "content-update-v1",
  "authorizationDecision": "ALLOW",
  "mutationResult": "SUCCESS",
  "changedFields": ["title", "body"],
  "oldVersion": 7,
  "newVersion": 8
}
```

Do not log access tokens, passwords, full document content, or unnecessary personal data. Detailed reason codes such as `tenant-mismatch` should be kept internal and not necessarily exposed to clients, as they can reveal resource existence or scope.

For HTTP APIs, unauthenticated requests are typically handled with `401`; authenticated but unauthorized with `403`; nonexistent resources or hiding resource existence may use `404` per API contract; **version conflict** errors after permission checks usually fit `409`. Status `409` is not evidence of authorization denial. Responses must be consistent across APIs and avoid leaking information through error messages.

## 10. Testing the update action

From the example policy in section 5, the test suite should include both `ALLOW` and `DENY` cases, executed through actual APIs to ensure the PEP is invoked:

| Case | Input facts | Expected result |
| --- | --- | --- |
| Valid editor update | `editor` owns `draft` document in their tenant, edits only `title` | `ALLOW`, update succeeds |
| Admin edits same-tenant document | `admin`, `draft` document owned by someone else | `ALLOW` for `title/body` |
| Viewer attempts edit | `viewer`, `draft` document | `DENY`, data unchanged |
| Editor edits someone else's document | `editor`, `ownerId` differs from subject | `DENY`, data unchanged |
| Editor swaps ID to another tenant | URL has document ID from `T2`, subject only in `T1` | `DENY`/`404`, no cross-tenant update |
| Inactive membership | Role `editor` but `active=false` | `DENY` |
| Published document | Valid subject, `status=published` | `DENY` for `update-content` |
| Attempt to change owner | Payload contains `ownerId` | Rejected by validation, owner not overwritten |
| Attempt to change tenant or classification | Payload has `tenantId` or `classification` | Rejected by validation |
| Attempt to change status | Payload has `status=published` | Rejected by validation; separate workflow |
| Wrong payload type | `title` is an object, array, too long, or empty payload | Rejected by validation |
| Concurrent write | Document changes `version` after policy allows | No silent overwrite; returns conflict |
| Document locked during update | `status` changes from `draft` right before `UPDATE` | Write condition fails; no update |
| Bulk update | Multiple IDs, some unauthorized | No forbidden resource is modified |
| Other APIs/background workers | Mutations via GraphQL, import, job, or other endpoint | Protection rules are still enforced |

### Testing a security invariant

A strong invariant is:

```text
For every subject with membership only in T1,
for every resource belonging to T2,
for every proposed update and every update action,
the final decision must not be ALLOW,
unless there is an explicit and valid cross-tenant sharing policy.
```

Table-driven tests or *property-based testing* can be used to generate many combinations of roles, resources, states, and field sets. Beyond verifying status codes, **re-read the data** to verify that denied requests cause zero mutations, including implicitly updated fields such as `updatedAt`, `ownerId`, or `version`.

## 11. Applied exercise: updating customer support tickets

A customer support system has `ticket` resources with attributes:

```text
ticket = {
  id, tenantId, assigneeId, status,
  priority, description, containsSensitiveData, version
}
```

Roles: `agent`, `lead`, `auditor`. Business requirements:

1. `agent` may edit **`description`** of a ticket assigned to them, in the same tenant, when `status=open`.
2. `lead` may edit **`priority`** and reassign `assigneeId` of a same-tenant ticket; the assignee must be a valid member of the tenant.
3. `auditor` may only read, never update.
4. A `closed` ticket must not be edited directly; reopening requires a separate action and policy.
5. Any update involving sensitive data must satisfy MFA conditions if required by policy.

**Practice tasks:**

- Define separate actions such as `ticket:update-description`, `ticket:change-priority`, `ticket:assign`, `ticket:reopen`.
- Write `ALLOW`/`DENY` rules by role, tenant, `assigneeId`, `status`, field set, new value, and MFA.
- Design an API handler with authentication, server-side loading of ticket/membership, policy invocation, conditional write on `tenantId + id + status + version`, and result logging.
- Create at least eight test cases, including BOLA/IDOR, mass assignment of `assigneeId`, out-of-tenant assignee, closed ticket, stale version, and missing MFA.

**Self-check hints:** an `agent`'s permission to edit `description` does not imply permission to change `assigneeId`; a `lead`'s permission to assign tickets does not mean choosing just any recipient; `closed` status must block ordinary update actions; every write path must verify the resource and field set on the server.

## 12. Key takeaways

**An update action is the permission to modify a specific resource**, conditioned on **subject, business action, tenant scope, current data, proposed fields/values, and access context**. A general `update` permission should never accidentally encompass sensitive operations such as changing owner, classification, or granting permissions. A secure system must check policies on the server, accept only allowed fields, perform conditional writes to prevent race conditions, and test direct update paths that bypass the UI.
