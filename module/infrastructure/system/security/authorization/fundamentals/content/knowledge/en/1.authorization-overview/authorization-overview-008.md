# Actions That Need Control

A user logged into a project management system may be allowed to **view** a project but not **edit**, **archive**, **export data**, or **invite members**. To enforce that distinction, the system must accurately identify the *action* the user is requesting and decide whether to authorize that action.

This is the foundation of **authorization**: after knowing who is sending the request, the system checks **what that user is allowed to do, on which resource, under which conditions**. Authentication only answers "who is this?"; a valid logged-in account does not automatically have permission to perform every action.

## 1. Where Does Action Fit in an Authorization Decision?

An authorization decision typically consists of four components:

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is performing it? | User Lan, member of tenant A with role editor |
| **Action** | What do they want to do? | `project.update` |
| **Resource** | On which object? | Project P-17 belonging to tenant A |
| **Context** | Which conditions apply? | Project is active; membership has not been revoked |

An authorization check can be expressed as:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

**An action is not a UI button or an HTTP method.** An action is a business-meaningful operation that must be controlled. One action can be invoked from many places: a web page, mobile app, API, background job, or third-party integration.

For example, "download customer list as CSV" might be implemented as `GET /customers/export` or `POST /exports`, yet it should still be identified as `customer.export`, distinct from `customer.read`. Permission to view individual records does not necessarily imply permission to download thousands of records.

## 2. Identifying Actions That Need Control

When listing a system's features, do not just write "has access to the Projects module." Ask: **what specific effects can a user cause?**

| Category | Example actions | Why separate control is needed |
| --- | --- | --- |
| Access | `project.read`, `project.list` | Prevents viewing or enumerating resources outside authorized scope |
| Modification | `project.create`, `project.update` | Mutates data and can affect multiple users |
| Deletion or archival | `project.delete`, `project.archive` | High impact, hard to recover, or disrupts workflows |
| State transitions | `invoice.approve`, `order.refund` | Requires specialized business authority, not derivable from generic edit rights |
| Extraction | `report.export`, `customer.download` | Can move sensitive data outside the system |
| Member management | `member.invite`, `member.remove`, `member.role.change` | Changes who can access data in the future |
| System administration | `policy.update`, `audit_log.read` | Affects permission policies and audit visibility |
| Indirect actions | `report.schedule`, `webhook.configure` | Can create a job that reads or transmits data later |

Three questions help determine the required granularity of an action:

1. **Impact**: is it read-only, mutating data, changing workflow state, or performing a privileged business operation?
2. **Sensitivity**: do its risk and consequences differ significantly from other operations?
3. **Target and scope**: does the action apply to a single record, a result set, an entire tenant, or system configuration?

Do not assume CRUD (`create`, `read`, `update`, `delete`) is enough. In billing workflows, `invoice.approve` may need its own permission even though technically it only updates a `status` column. Similarly, changing `member.role` to `owner` must be controlled separately from updating a member's display name.

### Naming Actions After Business Operations

A scalable naming convention is `<resource>.<verb>`:

```text
project.read
project.update
project.archive
project.export
member.invite
member.role.change
invoice.approve
audit_log.read
```

Action names should be **stable, clear, and independent of URLs**. `project.archive` retains the same meaning if an API shifts from `POST /projects/:id/archive` to a GraphQL mutation `archiveProject`.

Balance granularity carefully:

- Too broad: `project.manage` grants edit, delete, and export together to someone who only needs to rename a project.
- Too fine-grained: creating a separate permission for every non-sensitive display field makes policies hard to understand and test.
- Well-balanced: split when **consequences, allowed actors, or authorization conditions** differ, such as `project.update` and `project.archive`.

An action can also carry a **scope**. For instance, `project.read` on P-17 does not automatically allow reading P-18. Do not define `project.read.all` and skip object-scope checks; even for tenant-wide viewing rights, policy must still enforce the specific tenant and conditions.

## 3. Translating Technical Requests into Business Actions

One endpoint can contain multiple behaviors, and the same action can appear across multiple endpoints.

| UI / API | Action to check | Common pitfall |
| --- | --- | --- |
| `GET /projects/P-17` | `project.read` on P-17 | Being logged in still requires checking permission on **P-17** |
| `GET /projects` | `project.list` and filter results by permission | Never return the full list and hide rows in the browser |
| `PATCH /projects/P-17` to change title | `project.update` on P-17 | Check object permissions and status |
| `POST /projects/P-17/archive` | `project.archive` on P-17 | Ordinary edit permission is insufficient |
| `GET /projects/P-17/export` | `project.export` on P-17 | HTTP GET does not mean "read-only" behavior |
| `PATCH /members/M-4` to change role | `member.role.change` on member M-4 in the corresponding tenant | Must not share a generic "edit profile" permission |
| `POST /projects/bulk-archive` | `project.archive` for **each** submitted project | Permission on one item does not authorize the whole batch |
| `POST /reports/schedules` | `report.schedule` and permissions on the data the schedule will use | Deferred jobs can still leak data |

Pay special attention to APIs that update multiple fields. If `PATCH /members/M-4` accepts both `displayName` and `role`, the server must distinguish renaming from changing roles. Never allow assigning `role: "owner"` simply because the user has `member.update` or because the UI omits the role input. This is a variant of **mass assignment** and over-broad authorization.

For indirect actions like scheduling reports, define clearly **who the executing subject is when the job runs**, whether permissions are captured at creation time or re-evaluated at run time, and what data scope is accessible. A background job should not implicitly run with system-wide privileges to bypass limits applied to the original request.

## 4. Combining Actions with Roles, Attributes, and Object Scope

Consider a multi-tenant project management service. Tenant A has three member roles:

- **viewer**: view projects;
- **editor**: view and update active projects;
- **owner**: the permissions above, plus exporting and archiving projects they own.

A baseline role-based permission matrix (**RBAC**) might look like:

| Action | viewer | editor | owner |
| --- | :---: | :---: | :---: |
| `project.read` | ✓ | ✓ | ✓ |
| `project.update` | — | ✓ | ✓ |
| `project.archive` | — | — | ✓ |
| `project.export` | — | — | ✓ |

This matrix is **not the final decision**. Additional rules (**ABAC** and object-level permissions) apply:

1. The subject must be a valid member of the project's tenant; the role must come from membership **in that tenant**.
2. `project.update` and `project.archive` apply only when the project is in `active` state.
3. `project.archive` requires `project.ownerId === subject.id`.
4. Default to **DENY** if no defined action matches or any condition fails.

Example with P-17 in `active` state, belonging to tenant A, and owned by Minh:

| Subject | Action on P-17 | Result | Reason |
| --- | --- | --- | --- |
| Lan, editor of A | `project.read` | ALLOW | Permitted by role and matching tenant |
| Lan, editor of A | `project.update` | ALLOW | Update permitted; project is still active |
| Lan, editor of A | `project.archive` | DENY | Editor lacks archive permission |
| Minh, owner of A | `project.archive` | ALLOW | Permitted, owns P-17, project is active |
| Minh, owner of A when P-17 is archived | `project.archive` | DENY | State is no longer valid |
| User with role owner in tenant B | `project.read` | DENY | No permission on tenant A resources |

This is why **an action alone is not enough to decide permission**. `project.archive` allowed by RBAC can still be denied because of tenant, owner, or object state. Conversely, knowing two users share the role name "owner" does not mean they have the same permissions across all tenants.

### Example Decision Function

The following TypeScript snippet illustrates the rules; `subject.role` must be loaded by the backend from verified tenant membership, not taken directly from client-supplied JSON or parameters:

```ts
type Role = "viewer" | "editor" | "owner";
type Action =
  | "project.read"
  | "project.update"
  | "project.archive"
  | "project.export";

type Subject = { id: string; tenantId: string; role: Role };
type Project = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
};

const grants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["project.read"]),
  editor: new Set(["project.read", "project.update"]),
  owner: new Set([
    "project.read",
    "project.update",
    "project.archive",
    "project.export",
  ]),
};

function can(subject: Subject, action: Action, project: Project): boolean {
  if (subject.tenantId !== project.tenantId) return false;
  if (!grants[subject.role].has(action)) return false;

  if (
    (action === "project.update" || action === "project.archive") &&
    project.state !== "active"
  ) {
    return false;
  }

  if (action === "project.archive" && project.ownerId !== subject.id) {
    return false;
  }

  return true;
}
```

In this example, `can` is the **decision** part (policy decision). The application also needs an **enforcement point** (policy enforcement) that calls this function before protected actions. In larger systems, the policy may live in a separate service, but action semantics and ALLOW/DENY outcomes must stay consistent across entry points.

This is an illustrative model and does not yet include account suspension, expired sessions, custom roles, sharing policies, or permission revocation while a request is in flight.

## 5. Enforcing Actions on the Server

Hiding the "Archive" button from an editor account improves UX, but an editor can still call the API directly. Therefore, **the server must check authorization on every path that executes an action**, even when the client has already checked it.

Typical flow:

```mermaid
flowchart TD
    A["Request to update project P-17"] --> B["Authenticate caller"]
    B --> C["Load membership from server"]
    C --> D["Load P-17 within valid tenant"]
    D --> E{"Has project.update permission on P-17?"}
    E -- "No" --> F["Deny"]
    E -- "Yes" --> G["Validate input and business invariants"]
    G --> H["Update with tenant and state constraints"]
    H --> I["Return result / record audit event"]
```

The pseudocode below emphasizes checking the action after loading the real resource:

```ts
async function updateProject(request) {
  const user = await authenticate(request); // Invalid: 401

  // tenantId in URL is only a selection; membership must be verified on the server.
  const membership = await loadVerifiedMembership(user.id, request.params.tenantId);
  if (!membership) return forbidden();

  const project = await db.projects.findOne({
    id: request.params.projectId,
    tenantId: membership.tenantId,
  });
  if (!project) return notFound();

  const subject = {
    id: user.id,
    tenantId: membership.tenantId,
    role: membership.role,
  };
  if (!can(subject, "project.update", project)) return forbidden();

  const title = validateProjectTitle(request.body.title);
  // Conditions on the write prevent updating if state changed
  // after the permission check.
  const result = await db.projects.updateOne(
    { id: project.id, tenantId: membership.tenantId, state: "active" },
    { $set: { title } }
  );
  if (result.matchedCount !== 1) return conflict();
  return ok();
}
```

For permissions depending on mutable attributes such as owner, member role, or approval state, ensure the attributes at write time still match the authorization decision (for example, using transactions, locks, or conditional updates). Checking once and writing based on stale data can introduce *time-of-check/time-of-use* bugs.

**Places that must enforce consistent action semantics:**

| Entry point | Required controls |
| --- | --- |
| REST / GraphQL / RPC | Map every sensitive operation to an action; check every accessed object |
| List and search queries | Fetch only records within authorized scope; pagination and result counts must not leak other tenants |
| Bulk operations | Check each object individually; define all-or-nothing vs. partial-success behavior |
| WebSocket, upload, download, export | Do not bypass actions just because transport differs from standard HTTP CRUD |
| Queue, cron, worker, webhook | Verify task identity/delegation and constrain scope at the right point in time |
| Admin portals and internal tools | Admin privileges are also bounded grants and must leave an audit trail |

For resources that do not exist or whose existence the caller is not permitted to know, the app can return `404` to avoid leaking existence; for authenticated callers lacking permission, `403` is typically appropriate. Use a consistent convention and avoid exposing sensitive details in error messages. Choosing `403` vs. `404` does not substitute for actual permission checks.

## 6. Authorization Bugs Stemming from Misidentifying Actions

| Flaw | Exploitable scenario | Fix |
| --- | --- | --- |
| Checking only "is logged in" | Regular user calls `/projects/P-17/archive` | Explicitly check `project.archive` on P-17 |
| Checking only role, ignoring object | Editor in tenant A swaps ID to tenant B project (IDOR/BOLA) | Check tenant and resource after loading from server |
| Bundling overly broad actions | Holding `member.update` allows self-promotion to owner | Split out `member.role.change` and restrict editable fields |
| Inferring action from HTTP method | Treating `GET /reports/export` as mere `read` | Map actions by business impact |
| Protecting only single-item operations | Bulk API updates records lacking permission | Check each object or filter via a safe query |
| Checking only in the UI | Sending requests via curl or SDK still succeeds | Server is the mandatory enforcement point |
| Trusting client-supplied roles | Client sends `role: "admin"` | Load roles, membership, and policy from trusted sources |
| Ignoring indirect execution paths | Creating an export job whose worker uses system privileges to dump all data | Define and check the job's action, subject, tenant, and scope |

Two principles should be applied consistently:

- **Least privilege:** grant only the actions genuinely required for the task. Someone allowed to read a report is not automatically allowed to bulk-export, approve, or share it.
- **Deny by default:** if an action has no policy, tenant info is missing, membership is not found, or conditions cannot be evaluated, never infer `ALLOW`.

Policy determines *whether the caller has permission to act*; input validation and business rules determine *whether the request is valid*. Both are required. For example, someone with `invoice.approve` still cannot approve a canceled invoice if business rules forbid that transition.

## 7. Action-Based Testing and Auditing

For each sensitive action, test at least across these dimensions:

1. **Roles:** who is allowed and who is not; does switching `viewer` to `editor` change the result properly?
2. **Objects:** does the same action fail when changing from authorized project P-17 to unauthorized project P-18?
3. **Tenants:** can an account in A guess an ID of a resource in B and read, edit, export, or delete it?
4. **State:** does `project.update` still work after the project is archived?
5. **Execution paths:** do REST, GraphQL, export, and bulk produce the same authorization outcomes?
6. **Permission changes and timing:** if membership is revoked or ownership changes right before the write, can the operation still succeed?

Example behavioral test suite for `project.archive`:

```text
ALLOW  owner A + P-17 in A + ownerId matches + active
DENY   editor A + P-17 in A + active
DENY   owner A + P-18 in A owned by someone else
DENY   owner A + P-17 in A but archived
DENY   owner B + P-17 in A
DENY   no valid login session
```

In a real system, add test cases for actions via bulk APIs, tampered `tenantId` values, newly revoked permissions, and concurrent requests. Tests should hit **real server entry points**, in addition to unit tests of `can`, to catch routes that forgot to invoke permission checks.

When recording **audit logs**, you can store fields such as `actorId`, tenant, `action`, resource type and ID, ALLOW/DENY outcome, timestamp, request/correlation ID, and a coded reason (such as `ROLE_DENIED`, `TENANT_MISMATCH`). Avoid logging tokens, passwords, or unnecessary private data. Logging is a tool for investigation and anomaly detection; it does **not** prevent an unauthorized action if prior enforcement is missing.

## 8. Scenario Exercise

A collaboration app has the following requirements:

- Regular members may view documents in their workspace.
- Editors may modify document content while still in `draft` state.
- Only managers may `publish` documents.
- Managers may export workspace data if tenant policy permits it.
- Only tenant admins may change member roles.

**Task:** Identify the actions needing control, the corresponding resources, and at least one non-role condition.

| Feature | Suggested action | Resource | Conditions to check |
| --- | --- | --- | --- |
| View document | `document.read` | Document | Same workspace/tenant and object-level access |
| Edit draft | `document.update` | Document | Editor role, `status = draft` |
| Publish | `document.publish` | Document | Manager role, valid state transition |
| Export data | `workspace.export` | Workspace or dataset within it | Export enabled by policy, right tenant, right data scope |
| Change role | `member.role.change` | Member's membership | Tenant admin role; cannot escalate beyond own privilege bounds |

Suppose a manager in tenant A sends `POST /documents/D-9/publish` while D-9 belongs to tenant B. The outcome must be **DENY**, even though the "manager" role normally allows publishing. Next, if D-9 belongs to A but is already in `archived` state, the request must also be denied if the workflow prohibits publishing from that state.

## Takeaways

When designing a new feature, describe actions by **business impact**, specify the **resource** and **object scope**, define who may perform them (**RBAC**) alongside additional conditions (**ABAC**, tenant, state, ownership), and ensure **the server enforces the decision on every call path**. This practice prevents confusing login with authorization and reduces object-level and cross-tenant privilege escalation vulnerabilities.
