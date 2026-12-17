# Function-Level Authorization

## Learning Objectives

After this lesson, you will be able to:

1. Explain **function-level authorization**: permitting a principal to execute only those **business functions/actions** granted by policy, regardless of whether they invoke them via UI, URL, HTTP method, GraphQL mutation, message, or background job.
2. Distinguish **authentication (AuthN)**, **function-level authorization (BFLA)**, **object-level authorization (BOLA)**, and **property-level authorization**, avoiding checking one layer while neglecting the rest.
3. Design a **permission catalog, actor–action–resource matrix**, tenant, state, and context constraints; apply **deny by default, least privilege, separation of duties, and complete mediation**.
4. Structure enforcement points in APIs/use-cases/services without relying solely on hidden UI buttons, `/admin` prefixes, Gateways, VPNs, or internal IPs.
5. Control permissions across REST, GraphQL, gRPC, WebSocket, message consumers, scheduled tasks, and internal service-to-service calls, including batch operations and indirect actions.
6. Handle changing permissions, policy outages, caching, delegation, break-glass, auditing, and race conditions without unintentionally opening privileges.
7. Write negative tests proving **a logged-in user lacking permission** cannot invoke unauthorized functions; document decisions in ADRs and pre-deployment checklists.

## 1. Scenario: An Ordinary User Invokes an Administrative Function

A document-management SaaS has a web UI. Regular users see only the **View Document** button, whereas administrators see **Export All Records** and **Manage Roles**. The frontend hides administrative buttons when `user.role !== "admin"`.

The backend implements:

```ts
// Anti-pattern: endpoint checks only login, NOT function permission.
app.post("/api/admin/documents/export-all", requireLogin, async (req, res) => {
  const job = await exportService.exportAllDocuments(req.body.tenantId);
  res.json({ jobId: job.id });
});
```

A logged-in user can call the endpoint directly using an HTTP client, without needing to see the button in the UI:

```http
POST /api/admin/documents/export-all HTTP/1.1
Host: app.example.invalid
Content-Type: application/json

{"tenantId":"another-tenant"}
```

There are **two independent bugs** here:

- **Broken Function-Level Authorization (BFLA):** the user lacks permission to perform the `documents.export-all` function, yet the endpoint executes it anyway.
- **Broken Object-Level Authorization (BOLA):** the target tenant or resource is taken from the body without verifying the user has rights on it.

Even if the tenant is fixed to the right tenant, an ordinary user must still **not** be allowed to call `export-all` if policy grants it only to a data-export role. Conversely, even an admin with `export-all` permission is not automatically allowed to export data across **every tenant**.

> **Core takeaway:** Identity verification answers "**who** is requesting?". Function-level authorization answers "is that person allowed to perform **this action**?". Resource-level authorization answers "on **this specific object/scope**?".

## 2. What Is Function-Level Authorization?

**Function-level authorization** is the mechanism that decides whether a principal (user, workload, job, or delegated subject) may **invoke/execute a function**. A "function" is an operation designed at the business layer, not merely an HTTP route.

Examples:

- `document.read` — view a document.
- `document.update` — edit a document.
- `document.export-one` — export a single document.
- `document.export-all` — bulk export.
- `access.grant` — grant permissions to others.
- `user.role.assign` — modify roles.
- `billing.refund.approve` — approve a refund.
- `audit.export` — export audit data.
- `secret.rotate` — rotate credentials.
- `policy.change` — modify security policies.

Two actions touching the same `documents` table can require vastly different privilege levels. A route name or HTTP verb does not sufficiently express sensitivity.

### 2.1. Why Functions Instead of Checking Only "Logged In"?

Most valid accounts **do not have permission to do everything**. A BFLA bug often occurs when an app checks the session and assumes a logged-in user can invoke any operation not blocked by the Gateway.

| Operation | Viewer User | Editor | Tenant Admin | Platform Security Admin |
| --- | --- | --- | --- | --- |
| `document.read` | Conditional | Conditional | Conditional | Only when granted scope |
| `document.update` | No | Conditional | Conditional | Not by default |
| `document.export-one` | Per grant | Per grant | Per tenant policy | Not by default |
| `document.export-all` | No | No | Per approval | Not by default |
| `user.role.assign` | No | No | Only assignable roles within tenant | Not by default |
| `security.audit.export` | No | No | Possibly no | Per dedicated audit permission |
| `iam.trust-policy.change` | No | No | No | Per control-plane workflow |

The matrix above is an **example policy**, not a universal permission table for all products. "Conditional" means tenant, resource, state, expiration, delegation, and relevant constraints must still be verified.

### 2.2. Function Names Should Express Business Meaning

`POST /documents` does not clarify whether it creates a draft, publishes a document, or imports thousands of records. Name operations/permissions by their impact:

```text
document.create-draft
document.publish
document.delete
document.export-one
document.export-bulk
document.share
document.manage-retention
```

The more sensitive the scope, the more permissions should be separated. Do not use a single `documents.write` permission to cover editing titles, permanent deletion, public sharing, and modifying ACLs when their risk levels differ widely.

### 2.3. Functions Exist Across Multiple Surfaces

A refund approval operation may be invoked via:

1. A UI button.
2. REST route `POST /refunds/{id}/approve`.
3. GraphQL mutation `approveRefund`.
4. gRPC method `ApproveRefund`.
5. Internal CLI.
6. Queue event or scheduled job.
7. Admin tool/batch script.

If only the REST route checks permissions while the GraphQL mutation or worker path does not, policy **is not completely enforced**. An appropriate checkpoint is needed on each **permitted execution path**.

## 3. How BFLA Differs from BOLA and Property-Level Authorization

These bug classes often co-occur, yet their fixes are not identical.

| Control Layer | Question | Flawed Example | Primary Control |
| --- | --- | --- | --- |
| **AuthN** | Who is the caller? | Accepting `X-User-Id: admin` from browser | Verify session/token/workload identity |
| **Function-level AuthZ** | May caller invoke this operation? | Viewer calls `POST /admin/users/assign-role` | `user.role.assign` policy before execution |
| **Object-level AuthZ** | Which object/tenant may caller act on? | Tenant A editor modifies `document-B` | Resource scope, ACL, tenant, share grants |
| **Property-level AuthZ** | Which attributes may caller read/write? | User sets `isSuperAdmin` via mass assignment | DTO allowlists, field policies, output filtering |
| **State/Context AuthZ** | Under which state/time is it allowed? | Re-approving closed invoice or self-approving | State machine, SoD, transactions, approvals |
| **Data boundary** | Which consumer receives data for what purpose? | Sending entire entity so a service can grab an email | Projections, data owners, egress policy |

API Security Top 10 typically separates **Broken Function Level Authorization** and **Broken Object Level Authorization** into distinct risk categories. Fixing BFLA with a role check does not automatically fix BOLA; adding `WHERE tenant_id = ...` does not prove the user may call `export-all`.

### 3.1. One Decision Needs Multiple Conditions Simultaneously

For `document.export-bulk`:

```text
ALLOW =
  AuthN valid
  AND function permission "document.export-bulk"
  AND valid tenant scope
  AND permitted resource selection
  AND valid business policy/state
  AND approval/quota if required
  AND grant still active when needed
```

Required conditions cannot be inferred from one another. A `tenant-admin` may be allowed to manage users yet **barred** from bulk-exporting sensitive records if that function also demands approval.

### 3.2. "Hiding Buttons" Is UX, Not Enforcement

The frontend should still hide/disable unauthorized functions to prevent confusion. However, users control the browser, HTTP requests, and client code. Every security-impacting decision must be enforced **on the trusted server/receiver**, never trusting roles self-asserted in JavaScript/localStorage/cookies.

### 3.3. "Internal Endpoint" Does Not Grant Authority

A route `/internal/admin/rebuild-index` can be called by a compromised workload in a private subnet. NetworkPolicy and mTLS restrict callers, yet the endpoint must still bind **workload identity to function permissions**. A valid peer certificate does not mean the caller may invoke every admin operation.

## 4. Building a Permission Catalog from Business Functions

A clean permission catalog helps teams design policies, tests, and audits consistently.

### 4.1. Separate Operations with Different Impact Levels

| Group | Illustrative Permissions | Risk Assessment |
| --- | --- | --- |
| Documents | `document.read`, `document.edit-draft` | Usually object-scoped |
| Publication | `document.publish`, `document.unpublish` | Impacts data/publication flow |
| Export | `document.export-one`, `document.export-bulk` | Can leak data at scale |
| Sharing | `document.share-user`, `document.share-public` | Expands recipients and access |
| Roles | `tenant.role.assign`, `tenant.role.revoke` | Can create privilege-escalation paths |
| Billing | `invoice.refund.request`, `invoice.refund.approve` | Financial risk and SoD |
| Audit | `audit.search`, `audit.export`, `audit.retention.change` | Protects evidence and investigations |
| Keys | `key.use-sign`, `key.rotate`, `key.policy.change` | Key usage differs from key administration |
| Infrastructure | `deploy.release`, `iam.policy.edit` | Separates runtime rights from control plane |

### 4.2. Do Not Equate Permissions with Roles

**Permissions** describe allowed capabilities/actions; **roles** group permissions; **policies** can add actor–resource–environment–state conditions.

```yaml
# Sample catalog for review, not a live engine-enforced policy.
permissions:
  - id: document.read
    owner: documents
    resourceType: document
  - id: document.export-bulk
    owner: documents
    resourceType: document-collection
    risk: high
  - id: tenant.role.assign
    owner: identity
    resourceType: tenant-membership
    risk: high

roles:
  viewer:
    - document.read
  editor:
    - document.read
    - document.edit-draft
  export-operator:
    - document.read
    - document.export-one
  tenant-access-admin:
    - tenant.role.assign
```

This is a **sample contract**. Do not copy YAML into production and assume policy works; the policy engine/handler must actually verify permissions and resource scopes. An `editor` does not receive `document.export-bulk` unless granted by policy.

### 4.3. Catalogs Need Owners and Lifecycles

Each permission should have:

- **A stable name** and description of actual impact.
- **Data/action owner** responsible for approvals.
- **Applicable resource type/tenant scope**.
- **Risk level** and extra requirements: MFA/approval/SoD/TTL/transactions if needed.
- **Entry points** executing the function, including routes, commands, events, and workers.
- **Audit events** to log and failure behavior.
- **Change/deprecation owner**, role migration, and tests.

Permissions must never have vague names like `canAccessInternal` or `isTrusted`; it makes scope hard to evaluate when new routes are added.

## 5. RBAC, ABAC, and ReBAC for Functions

### 5.1. RBAC — Role-Based Access Control

RBAC assigns permissions to roles and roles to principals. Useful when responsibilities are stable and clearly divided.

```text
Principal "u-17"
  └─ Role "editor" in tenant-A
        ├─ document.read
        └─ document.edit-draft
```

**Risk:** Roles can "bloat" over time, creating an all-encompassing `admin`. A role bound to tenant A must not count as a role in tenant B in a multi-tenant system.

### 5.2. ABAC — Attribute-Based Access Control

ABAC decides from verified attributes of the principal, operation, resource, and environment:

```text
ALLOW document.export-one when:
  actor has export-one permission in tenant;
  document belongs to right tenant or has share grant;
  document.status == "published";
  job is within quota/retention;
  policy time and risk context requirements hold.
```

Attributes like `department`, `clearance`, `riskLevel`, and `tenant` must have **trusted sources**. If the client sends `clearance: high` in JSON, trusting it blindly turns ABAC into a privilege escalation path.

### 5.3. ReBAC — Relationship-Based Access Control

ReBAC evaluates relationships such as `user is owner/editor of document` or `group was shared read access on folder`. Fits hierarchical resources and collaborative sharing.

Relationships must be checked against current data/approved staleness bounds, handling **inheritance, removal, and cycles** per policy. A user permitted to edit `doc A` does not necessarily have permission to administer ACLs on the folder containing `doc A`.

### 5.4. Controlled Combination

In practice, these can be combined:

```text
Function permission: actor holds document.export-one
AND Relation: actor may read document-91
AND Attribute: document-91.status = published
AND Tenant: actor/job matches scope
AND Context: action is within TTL/quota limits
```

You do not need to pick a single acronym. Define the **decision contract** and verify conditions at enforcement points.

### 5.5. Role Hierarchies Must Not Imply Every Permission

If `manager` inherits `editor`, model inheritance explicitly. Never assume a "higher-named" or higher-numbered role automatically gets every function—especially break-glass, IAM, auditing, and payments.

Many systems require **separation of duties**: a refund requester must not self-approve their own request even if they hold both general permissions. This is a **relational and stateful constraint**, not mere role membership.

## 6. Authorization Matrix by Actor, Function, and Context

A route-based table helps code reviews; a **business-function matrix** is better at uncovering bypass paths.

| Function | Viewer | Editor | Tenant Admin | Export Operator | Additional Conditions |
| --- | --- | --- | --- | --- | --- |
| `document.read` | Conditional | Conditional | Conditional | Conditional | Resource ACL/tenant |
| `document.edit-draft` | Deny | Allow within scope | Possibly | Deny | Draft state, version |
| `document.publish` | Deny | Per approval | Possibly | Deny | No self-approval if policy forbids |
| `document.export-one` | Per explicit grant | Per explicit grant | Per policy | Conditional | Data/recipient/TTL |
| `document.export-bulk` | Deny | Deny | Per extra approval | Per extra approval | Quota, list scope |
| `tenant.role.assign` | Deny | Deny | Bounded | Deny | Only assign roles within allowed set |
| `audit.export` | Deny | Deny | Not by default | Not by default | Independent audit permission |

"Conditional" must translate into concrete policy: who grants it, what evidence, which resource, which environment/state, when it expires, and who may revoke it.

### 6.1. One Permission, Multiple Resources

`document.read` does not equal `readAllDocumentsInTenant`. An authorization function typically needs:

```text
authorize(
  subject,                  // verified principal
  operation = document.read,
  resource = document-91,   // real resource
  context = tenant/job/time // authoritative state/delegation
)
```

If policy returns ALLOW purely by operation without resource scope, a route viewing any document becomes BOLA.

### 6.2. One Route, Multiple Functions

A route `POST /documents/{id}/actions` might accept `action="publish"`, `action="archive"`, or `action="delete"`. Checking a generic `document.update` permission is insufficient when impacts differ.

**Map validated input actions to specific permissions**; never let clients send an arbitrary `permissionToCheck` string and trust that the check matches the business action.

### 6.3. Permission to Read Data Differs from Triggering Jobs

A user permitted to read a file cannot automatically bulk-export. A worker permitted to process an export job cannot automatically create jobs to export other data. Actor, executor, and grant must be distinguished.

## 7. Policy Decision and Policy Enforcement Points (PDP / PEP)

The **Policy Decision Point (PDP)** produces permission decisions from data and policies. The **Policy Enforcement Point (PEP)** enforces decisions by **permitting or blocking the action**. Both roles may reside in the same process or separate services depending on architecture.

```mermaid
flowchart LR
    CLIENT["Client / caller"]
    GATE["Gateway<br/>AuthN + rate limit"]
    ROUTE["Route Adapter<br/>schema validation"]
    USE["Use Case / Command Handler<br/>PEP"]
    PDP["Policy Evaluator<br/>PDP"]
    RES["Resource Context<br/>owner + tenant + state"]
    DB[("Repository / DB<br/>scoped query")]
    AUD[("Audit<br/>decision + outcome")]

    CLIENT -->|"Request"| GATE
    GATE -->|"Verified identity context"| ROUTE
    ROUTE -->|"Canonical command"| USE
    USE -->|"subject, action, resource"| PDP
    PDP -->|"load trustworthy attributes"| RES
    PDP -->|"ALLOW / DENY / error"| USE
    USE -->|"only after authorization"| DB
    USE -. "Log minimal event" .-> AUD
```

**Crucial:** The PDP returning `ALLOW` protects nothing if the use-case handler ignores the result or a direct DB path bypasses the PEP. Enforcement must sit where **every path executing the function passes through**, ensuring no unauthorized bypasses exist.

### 7.1. Check at the Route or in the Use Case?

**Route middleware** is convenient for blocking functions early, especially simple routes. Yet a use case may be invoked from GraphQL, queues, CLI, or admin jobs. A defense-in-depth approach:

1. **Route/Gateway:** authenticate caller, rate limit, validate schema, block early when clearly lacking permissions.
2. **Use case/command handler:** check permissions **for the exact business function** with resource context; own enforcement.
3. **Data API/repository/DB:** constrain tenants, resources, and credentials realistically to limit blast radius.
4. **External side effects:** check recipient/action, approval, and scope/TTL when issuing links, sending emails, or calling KMS.

There is no need to duplicate identical logic everywhere; define **authority and enforcement** so layers do not make contradictory decisions.

### 7.2. Policies Can Live in a Separate Service

Separating a central PDP unifies policies while introducing dependencies on latency, consistency, availability, and policy edit rights. When the PDP fails, a PEP must never treat "no response = ALLOW." Consider controlled TTL/invalidation policy caches, approved policy snapshots, or denying sensitive operations.

### 7.3. Deny by Default and Explicit Grants

A new function must be **denied by default** until it has an owner, permission, and explicit policy. Never put `@AllowAllInternal` on a new route because "we haven't implemented permissions yet."

Every public exception must be tagged and reviewed specifically, such as health endpoints holding no sensitive data. Avoid catch-all `if (user) return true` rules spanning an entire internal namespace.

## 8. API Enforcement Example: Checking Function and Resource

The example below depicts a service letting an editor export **one** document if they hold the matching permission and resource read access. It intentionally exposes no endpoint to read signing keys or export the entire tenant.

### 8.1. Defining the Use-Case Security Contract

```ts
type Permission =
  | "document.read"
  | "document.export-one"
  | "document.export-bulk"
  | "document.edit-draft"
  | "tenant.role.assign";

type VerifiedPrincipal = Readonly<{
  actorId: string;
  activeTenantId: string;
  sessionId: string;
}>;

type AuthorizedExportCommand = Readonly<{
  actorId: string;
  tenantId: string;
  documentId: string;
  operation: "document.export-one";
}>;

async function requireFunctionAuthorization(
  principal: VerifiedPrincipal,
  permission: Permission,
  resource: { type: string; id: string; tenantId: string }
): Promise<void> {
  // policyService fetches role/membership/grants from trusted sources and
  // checks action, state, tenant, resource, and expiration.
  const decision = await policyService.evaluate({
    subject: principal,
    action: permission,
    resource
  });

  if (decision.effect !== "ALLOW") {
    throw new ForbiddenError();
  }
}

async function exportOneDocument(
  principal: VerifiedPrincipal,
  rawDocumentId: unknown
): Promise<{ jobId: string }> {
  const documentId = documentIdSchema.parse(rawDocumentId);

  // Do not search across all tenants by ID; load only within verified scope.
  const document = await documentsRepository.findInTenant(
    principal.activeTenantId,
    documentId
  );
  if (!document) {
    throw new NotFoundError();
  }

  await requireFunctionAuthorization(
    principal,
    "document.export-one",
    {
      type: "document",
      id: document.id,
      tenantId: document.tenantId
    }
  );

  const job = await exportJobService.createAuthorizedJob({
    actorId: principal.actorId,
    tenantId: document.tenantId,
    documentId: document.id,
    operation: "document.export-one"
  } satisfies AuthorizedExportCommand);

  return { jobId: job.id };
}
```

**This is structural pseudocode**, not a standalone TypeScript project. `VerifiedPrincipal` must be produced by a real AuthN layer from a verified token/session, not from `req.body` or self-asserted client headers; type names are not cryptographic proof.

Even a `policyService.evaluate()` returning `ALLOW` is insufficient if callers can alter policies, impersonate principals, or bypass the check. Implementation requires defining **attribute provenance, policy versions, failure handling, auditing, and decision timing**.

### 8.2. Never Trust `req.body.permission` or `req.body.role`

A buggy API might do:

```ts
// Anti-pattern: caller chooses which permission the server checks.
const permission = req.body.permission ?? "document.read";
await policyService.requirePermission(user, permission);
await runOperation(req.body.operation);
```

The caller can ask to run `delete` while requesting a `read` check. **Permissions must derive from the backend-determined operation**; users supply only permitted business data.

If an endpoint supports multiple actions, use an explicit enum/dispatcher:

```ts
const operationPermissions = {
  publish: "document.publish",
  archive: "document.archive",
  delete: "document.delete"
} as const;

type DocumentOperation = keyof typeof operationPermissions;

async function handleDocumentAction(
  principal: VerifiedPrincipal,
  rawAction: unknown,
  document: ScopedDocument
) {
  const operation: DocumentOperation =
    actionSchema.parse(rawAction); // Strictly publish/archive/delete enum.

  const permission = operationPermissions[operation];
  await policyService.require({
    principal,
    permission,
    resource: document
  });

  return documentCommandBus.executeAuthorized({
    principal,
    operation,
    document
  });
}
```

`executeAuthorized` here is an illustrative interface name; it **must never accept a caller-fabricated `authorized: true` flag** to skip checks. A command handler may accept a context bearing security proof issued by trusted code or verify policies itself at the service boundary, depending on architecture.

### 8.3. Applying in the Controller

```ts
// HTTP adapter performs only AuthN, parsing, and forwarding to the use case.
app.post(
  "/api/documents/:documentId/export",
  requireVerifiedSession,
  async (req, res) => {
    const principal = req.verifiedPrincipal;
    const result = await exportOneDocument(
      principal,
      req.params.documentId
    );
    res.status(202).json(result);
  }
);
```

If a route omits `requireVerifiedSession`, the use case must never "grant admin by default" when the principal is empty. The contract must require a verified principal; defense in depth can re-verify mandatory preconditions inside the PEP.

### 8.4. Checking Permissions at Side-Effect Time

If the system checks export permissions on enqueue, a worker may process the job hours later after roles are revoked. Define clear policies:

- **Re-evaluate at execution:** worker requests a grant/re-checks permission before reading data.
- **Approved immutable job:** job carries an independent approval snapshot and short-lived grant; never use an infinitely lived user session token.
- **Revocation semantics:** if a job is cancelled or permissions revoked, is an in-flight job halted? If immediate termination is impossible, what latency is acceptable?

Never let a queue row act as permanent `document.export-bulk` permission.

## 9. Controlling Sensitive Functions: Admin, Bulk Export, and Role Changes

Some functions need more than a generic `admin` permission:

- Changing another user's permissions.
- Enabling public sharing.
- Exporting reports across tens of thousands of documents.
- Altering retention or permanently deleting.
- Changing IAM/SSO settings.
- Exporting audit trails.
- Approving payments, refunds, account locks.

### 9.1. Prevent Self-Privilege Escalation via Role Assignment

```text
Caller holds tenant.role.assign
    ≠
Caller may assign any role to any subject
```

For example, a tenant admin may assign `viewer` or `editor` to members in the same tenant, yet **must not** grant themselves `platform-admin`, `security-audit-admin`, or alter memberships in another tenant. If the role assignment API checks only `tenant.role.assign` and writes `roleId` from the body, that is **parameter-level privilege escalation on the function**.

A minimum policy must check:

1. Caller holds `tenant.role.assign` in the target tenant.
2. Target membership belongs to that exact tenant.
3. Target role is in the **assignable allowlist** for the caller's role/capabilities.
4. No self-assignment of policy-forbidden rights, including via groups or role hierarchies.
5. Sensitive roles require approval/MFA/step-up per threat model.
6. Role writes use transactions/optimistic locking to prevent races and write audits.
7. After changes, the target's sessions/tokens/permission caches follow revocation rules.

### 9.2. Pseudocode: Checking Function and Role-Assignment Constraints

```ts
async function assignTenantRole(
  principal: VerifiedPrincipal,
  targetUserId: string,
  targetRoleId: string
): Promise<void> {
  const membership = await tenantMemberships.findInTenant(
    principal.activeTenantId,
    targetUserId
  );
  if (!membership) throw new NotFoundError();

  await policyService.require({
    principal,
    permission: "tenant.role.assign",
    resource: {
      type: "tenant-membership",
      id: membership.id,
      tenantId: principal.activeTenantId
    },
    context: { targetRoleId }
  });

  // Enforce via conditional transaction/stored policy,
  // not just checking first and running an unconditional UPDATE.
  const updated = await tenantMemberships.assignRoleIfStillAllowed({
    tenantId: principal.activeTenantId,
    actorId: principal.actorId,
    membershipId: membership.id,
    roleId: targetRoleId,
    expectedVersion: membership.version
  });
  if (!updated) throw new ConflictOrForbiddenError();
}
```

`assignRoleIfStillAllowed` **must genuinely re-verify relevant invariants within the transaction or designed consistency mechanism**. Updating `role_id` by version alone without checking changes to the actor's role-assignment rights still leaves TOCTOU.

### 9.3. Separation of Duties (SoD)

Someone allowed to create a refund request may not approve the same request:

```text
ALLOW refund.approve when:
  holds function permission refund.approve;
  AND request.creatorId != approver.actorId;
  AND request.status == "pending";
  AND amount is within approver's limit;
  AND current approval policy/assurance level holds;
  AND transition is recorded atomically.
```

**Holding a permission does not override SoD constraints.** The `finance-manager` role might include both `refund.request` and `refund.approve` to handle distinct workflows, yet still forbid self-approving an item the user created if policy prohibits it.

### 9.4. Break-Glass and Just-In-Time (JIT) Privilege

For emergencies, temporary privileges can be designed:

- Granted to a **specific principal**, with explicit scope/action/risk.
- Requires approval or step-up auth commensurate with urgency.
- Carries TTL, justification, ticket/case reference, auditing, and alerts.
- Prevents users from editing policies to extend rights or delete audits.
- Includes post-incident review and revocation.

Never use an unbounded `superadmin=true` fallback when AuthZ fails. Break-glass must be a **governed workflow**, not an intentional backdoor.

## 10. HTTP Routes, Methods, and Hidden Functions

Every route needs a **protected function**, though not via mechanical 1:1 mapping:

| HTTP Request | Business Operation | Required Conditions |
| --- | --- | --- |
| `GET /documents/{id}` | `document.read` | AuthN + document ACL |
| `PATCH /documents/{id}` | `document.edit-draft` | Role + field allowlist + draft state |
| `POST /documents/{id}/publish` | `document.publish` | Approval/SoD + state |
| `POST /documents/export` | `document.export-bulk` | Dedicated permission + scope + quota |
| `DELETE /documents/{id}` | `document.delete` | Dedicated permission + retention policy |
| `POST /users/{id}/roles` | `tenant.role.assign` | Target role/tenant constraints |
| `POST /audit/export` | `audit.export` | Dedicated audit role, recipient/data scope |
| `POST /keys/{id}/rotate` | `key.rotate` | Key scope and control-plane approval |

`GET` does not mean safe to make public; GET routes can expose confidential data or trigger poorly designed side effects. `POST` does not automatically mean admin-only. **Permissions follow business semantics**, not HTTP methods alone.

### 10.1. Where BFLA Often Hides

- `/admin` endpoints missing middleware or rules placed after the handler.
- Alias routes (`/v1`, `/internal`, `/legacy`, `/mobile`) reusing a function without AuthZ.
- Functions exposed via RPC/GraphQL omitted from the REST route table.
- A URL redirect/forward invoking another handler under weaker checked permissions.
- Overly broad route allowlist prefixes, e.g., `/api/publication/admin` matching `/api/public*`.
- Middleware guarding `POST` while the equivalent route also accepts `PUT` or `PATCH`.
- Admin imports/exports running via a task queue lacking consumer-side checks.
- Frameworks exposing debug/actuator/admin endpoints in production.

One defense is **maintaining a route/function inventory** requiring each entry point to attach a policy or an explicit-public exception with owner and rationale.

### 10.2. Do Not Rely on Hard-to-Guess URLs

Renaming `/admin/export-all` to `/internal/x9d2/export` creates no authorization. Endpoints unlisted in the UI, API docs, or search engines can still be invoked. **Security through obscurity** is at best a minor supplemental layer, never a replacement for AuthZ.

### 10.3. Request Bodies Can Dispatch Functions

An endpoint `POST /actions` receiving `{"operation":"deleteAll"}` must check permissions **after parsing the operation**, before executing it. Never use a single `generic.action` permission for operations with differing risk levels.

### 10.4. Mass Assignment and Indirect Functions

A profile-update API allowing `isAdmin` to be set creates the **ability to execute administrative functions on a subsequent request**, even though the current route is merely called "update profile."

Avoid:

```ts
// Anti-pattern: writes every field sent by the client.
await usersRepository.update(userId, req.body);
```

Use DTO allowlists and dedicated policies for privilege-granting operations; never let users alter `roles`, `permissions`, `tenantId`, `ownerId`, or `isSuperAdmin` through ordinary APIs.

## 11. GraphQL: One Endpoint with Many Operations and Fields

GraphQL typically has a single HTTP endpoint `/graphql` serving numerous queries and mutations. Checking "logged in to call `/graphql`" **does not protect individual mutations**.

### 11.1. Schema Example

```graphql
type Mutation {
  updateDocumentTitle(id: ID!, title: String!): Document!
  publishDocument(id: ID!): Document!
  exportTenantDocuments(tenantId: ID!): ExportJob!
  assignTenantRole(userId: ID!, roleId: ID!): Membership!
}

type Query {
  document(id: ID!): Document
  auditEvents(tenantId: ID!): [AuditEvent!]!
}
```

Different mutations require different permissions. DataLoaders/resolvers must also enforce scope so they never read/write another tenant's data.

### 11.2. Checks at Resolvers and Use Cases

```ts
const resolvers = {
  Mutation: {
    publishDocument: async (
      _: unknown,
      args: { id: string },
      context: VerifiedGraphQLContext
    ) => documentCommands.publish({
      principal: context.principal,
      documentId: args.id
    }),

    exportTenantDocuments: async (
      _: unknown,
      args: { tenantId: string },
      context: VerifiedGraphQLContext
    ) => exportCommands.exportBulk({
      principal: context.principal,
      requestedTenantId: args.tenantId
    })
  }
};
```

Command handlers must check `document.publish` and `document.export-bulk` alongside tenant/resource constraints. If a resolver calls an unprotected function, BFLA occurs even when HTTP middleware enforces AuthN.

### 11.3. Query Fields and Nested Relations

A user may query a document summary yet be **barred from reading `privateBody`, `auditTrail`, or `accessPolicy`**. GraphQL requires field-level/output authorization and limits on traversing nested relations.

GraphQL aliases, fragments, and batching can execute multiple operations in one request; check permissions per operation/resolver, never relying on client-supplied query names.

### 11.4. Why Schema-Level GraphQL Checks Are Not Enough

A decorator/annotation on a mutation stops GraphQL paths, yet REST routes or queue consumers calling the use case directly can still bypass it. **Enforcing permissions at the business layer** ensures every entry point is checked or supplies equivalent authorization proof.

## 12. gRPC, WebSocket, and Event-Driven Entry Points

### 12.1. gRPC Service Methods

```proto
service DocumentAdmin {
  rpc PublishDocument(PublishDocumentRequest)
      returns (PublishDocumentResponse);
  rpc ExportAllDocuments(ExportAllDocumentsRequest)
      returns (ExportJobResponse);
  rpc AssignTenantRole(AssignTenantRoleRequest)
      returns (AssignTenantRoleResponse);
}
```

A gRPC interceptor can authenticate peer/token and block early by **full method name**, yet resource/context policies still belong in handlers/use cases. Never treat mTLS authenticating the calling workload as permission to call every method.

### 12.2. WebSocket: A Valid Connection Does Not Authorize Every Message

After handshake, clients can send many messages:

```json
{
  "type": "document.publish",
  "documentId": "doc-901"
}
```

Checking authentication at handshake is insufficient if the server dispatches every `type` without permission checks. Protective behavior:

1. Verify session/token when establishing the connection per protocol.
2. Parse/validate each message type and map it to a server-controlled permission.
3. Check resource/tenant scope for each sensitive action.
4. Handle session expiration/revocation/reconnection per policy.
5. Restrict subscribe/publish channels and receivable data.
6. Enforce rate limits, max payload, auditing, and connection termination on violations as appropriate.

For WebSocket subscriptions, **data-receipt permissions** must also be checked, not only send rights. An internal topic broadcasting across all tenants can leak data via subscriptions.

### 12.3. Queue Consumers Are Another Entry Point

A queued job might contain `{"action":"exportAll","tenantId":"tenant-A"}`. Broker ACLs prove the producer was allowed to publish, **not that the producer or end user holds `document.export-bulk`**.

Consumers should:

- Authenticate producers/workloads per broker model.
- Validate event type/schema and accept only declared actions.
- Look up job records/grants from an authoritative issuer containing **operation, actor, tenant, resource, TTL, and state**.
- Verify the worker identity is allowed to execute that job type.
- Never treat permissions inside a message as a self-asserted claim.
- Check permissions/approvals when required before side effects.
- Handle idempotency/replays/leases; prevent duplicate unauthorized exports.

### 12.4. Scheduled Tasks and Maintenance CLIs

A scheduled job running under a production service account must not be assumed to hold **all business permissions**. Define job identity, purpose, data scope, dedicated policy, and auditing. For admin CLIs/repair batches, grant task- and time-scoped permissions rather than shared untraceable root accounts.

### 12.5. Not Every Job Requires the User to Stay Online Forever

A system may issue a job grant once a user approves a long-running task. Whether a job continues after user logout is a **business decision** documented in the grant and lifecycle. Never reuse expired user session tokens to authorize workers; nor trust messages indefinitely after a job is cancelled.

## 13. Policy-as-Code and Verifiable Enforcement

As operations and roles grow, scattered `if (role === "admin")` checks easily diverge. Versioned **policy-as-code** helps govern permissions systematically, provided all execution paths invoke policy and identities/attributes come from trusted sources.

### 13.1. Conceptual Operation Policy

```text
FUNCTION: document.publish
SUBJECT: authenticated actor with permission document.publish
RESOURCE: document in actor's authorized tenant
STATE: reviewed and ready to publish
CONSTRAINT: creator cannot self-approve if SoD requires
CONTEXT: policy/approval still valid
DECISION: ALLOW only when all required predicates hold
DEFAULT: DENY
```

**Permission is one condition**; tenant/resource/state/SoD are also conditions. Never isolate role checks into a separate step and assume `tenant-admin` covers everything.

### 13.2. Rego (OPA) Example for Discussion

The snippet below illustrates policy language syntax. It does not execute on an endpoint by itself and omits full business logic, authz caching, attribute provenance, and transactions.

```rego
package documents.function_authz

default allow := false

allow if {
  input.action == "document.publish"
  input.subject.authenticated == true
  input.subject.permissions[_] == "document.publish"
  input.subject.active_tenant_id == input.resource.tenant_id
  input.resource.status == "reviewed"
  input.resource.creator_id != input.subject.actor_id
}

allow if {
  input.action == "document.read"
  input.subject.authenticated == true
  input.subject.permissions[_] == "document.read"
  input.subject.active_tenant_id == input.resource.tenant_id
  input.resource.readable_by[_] == input.subject.actor_id
}
```

Here:

- `default allow := false` expresses **deny by default**.
- Each rule defines **exactly one operation** and its conditions.
- `permissions` and actor/resource attributes **must be server-verified**; never let clients inject them into policy input.
- Fields like `readable_by` are illustrative models; large ACLs require relationship/permission services or architectural DB queries.
- If SoD does not apply to every publication, express it according to the business contract rather than copying mechanically.
- The PEP must **mandatorily enforce the result** before side effects; a correct Rego rule that is never called protects nothing.

### 13.3. Policies Require Versioning and Review

Suppose a policy changes to grant `editor` `document.export-bulk`. This is a **privilege-expanding change** requiring:

1. Business owner and security review commensurate with risk.
2. Impact assessment across tenants, active sessions, job grants, and API clients.
3. Positive tests for the newly granted case.
4. Negative tests for actors who must still be denied.
5. A release/rollback plan that leaves no forgotten legacy permission paths.
6. Policy version auditing and independent control-plane permissions for editing policies.

Never allow a runtime service holding `policy.evaluate` to also edit the policies granting its own permissions.

## 14. Authorization at Data and the TOCTOU Problem

A request may flow through:

```text
Load resource → Check function/ACL → Wait on dependency → Write DB
```

If permissions or resource state change between check and use, the prior decision may no longer hold. This is **time-of-check to time-of-use (TOCTOU)**.

### 14.1. Do Not Just Check and Unconditionally UPDATE

Anti-pattern:

```ts
// Anti-pattern: state can change after check.
const doc = await documentsRepository.findAny(documentId);
await policy.require(principal, "document.publish", doc);
await documentsRepository.updateStatus(documentId, "published");
```

Between check and write, the document may be locked, transferred across tenants via a special workflow, or have approval revoked. `updateStatus` enforces no invariants.

### 14.2. Enforce Conditions at Write Time

```sql
UPDATE documents
SET status = 'published',
    version = version + 1
WHERE document_id = :authorized_document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'reviewed'
  AND version = :expected_version
RETURNING document_id, version;
```

The query preserves **tenant, state, and version invariants** at DB write time. However, it **does not check whether the actor holds `document.publish`**, which belongs in the policy/use-case layer.

If actor permissions or approvals can also change right before write and strong consistency is needed, use transactions, locking, or corresponding policy checks within the same transactional/authoritative boundary. A conditional update protects only **the conditions expressed in the statement**.

### 14.3. Functions Spanning Multiple Systems

Data export may require reading DB, rendering PDF, writing object storage, and issuing signed URLs. A single transaction rarely spans all of them. Designs need:

- Job records with state, leases, and idempotency.
- Narrow grants for the Data API and object storage.
- Re-checking permissions/approvals before sensitive side effects per policy.
- Output cleanup when jobs fail/cancel or permissions are revoked.
- Auditing separating `ALLOW` from `EXECUTED`.

Never treat an API `ALLOW` at job creation as a blank check for the worker to perform any future action.

## 15. Batch and Bulk Authorization: Permissions per Operation and per Item

A common mistake: a user holds `document.read` for individual documents, so the API allows `export-all` because "it just loops read." **Bulk export is a distinct function** with different data-volume risks, quotas, recipients, and monitoring.

### 15.1. Bulk Functions Need Dedicated Policies

```text
ALLOW export-bulk when:
  actor holds permission document.export-bulk;
  AND tenant lies within actor/job scope;
  AND resource set is verified against policy;
  AND data belongs to exportable classifications;
  AND approval/quota/batch size constraints hold;
  AND output/recipient/retention are approved.
```

If a user holds only `document.export-one`, they must not be allowed to substitute `document.export-bulk`. Calling `export-one` repeatedly to scrape bulk data also requires commensurate quota/abuse policies, yet does not imply bulk permission.

### 15.2. A List of IDs Does Not Imply All IDs Are Authorized

```json
{
  "documentIds": ["doc-91", "doc-92", "doc-93"],
  "format": "pdf"
}
```

The server must verify each ID against tenant, ACL, state, and grants. Batch policies should define clearly:

- **All-or-nothing:** if one item is unauthorized, reject the entire request; suitable for many sensitive operations.
- **Partial result:** process only authorized items; be extremely careful not to expose ID existence, denial reasons, or out-of-scope metadata.

Never assume partial success is safe by default; decide based on business requirements and non-disclosure policies.

### 15.3. Quotas and Rate Limiting Differ from Permissions

Quotas bound frequency/data volume; **they do not grant permission**. A user lacking `export-bulk` with unused quota must still be denied. A user holding `export-bulk` who exceeds quota may also be throttled.

### 15.4. Export Outputs Also Require Authorization

Even when a user is permitted to **initiate an export**, the download path needs:

- Exact recipient or policy-issued bearer grant.
- Exact object/job scope and TTL.
- No issuing download links to other users merely because they know the job ID.
- Defined behavior when the actor loses permissions or the job is cancelled.
- No logging signed URLs or sending them to unnecessary consumers.

## 16. API Gateways, Networks, and IAM Do Not Replace Function Authorization

A Gateway can block routes by role, yet business services must still evaluate permissions when use cases are called directly from workers, GraphQL, or admin CLIs. A **private network** reduces reachability without automatically conferring authority.

### 16.1. Three Distinct Defense Layers

| Layer | Role | Failure When Over-Trusted |
| --- | --- | --- |
| **Network/Gateway** | Reduce entry points, authenticate, rate limit, block early | Compromised internal caller/bypass route gets admin rights |
| **Application function PEP** | Verify actor/workload may call the use case | Omitting checks lets public routes run sensitive functions |
| **Data service/DB/IAM** | Constrain data/resources and runtime privileges | Shared admin credentials let RCE bypass all service checks |

If a single service suffers RCE while holding DB admin credentials, it can run SQL directly despite proper BFLA policies on REST endpoints. **Runtime least privilege** reduces blast radius without replacing business policies.

### 16.2. mTLS/Identity Still Needs Specific Functions

`mTLS peer=analytics-prod` may prove workload identity without conferring `tenant.role.assign` or `audit.export`. Receiving services must map identities to **actions/grants**.

### 16.3. Token Scopes and OAuth Audiences

An access token scoped to `documents:read` must not be accepted for `documents:delete`. A validly signed token with `aud` intended for Document API is invalid for Admin API. Verifiers must check issuer, audience, token profile/time, and relevant attributes.

**Scope** does not necessarily pinpoint a single object; when tokens carry broad scopes, resource ACL/tenant checks remain mandatory. Never confuse an OIDC ID token with an API access token.

### 16.4. Service Accounts and Delegated Execution

A worker holding `job:execute-approved-export` does not automatically hold `job:create-export-all`. A user at the Gateway may create a job only if holding `document.export-one`; the Job Service binds operation/tenant/resource to the grant. The worker must not let messages alter `operation=export-bulk`.

## 17. Permission Revocation, Decision Caching, and Role Changes

Authorization state changes: roles are revoked, users leave tenants, files change owners, grants expire, business state moves to `locked`.

### 17.1. Why Caching `ALLOW` Is Risky

A policy cache holding `allow(user-17, export-bulk)=true` for 24 hours can keep accepting the user after an admin revokes permissions at 10:00. Revocation latency must match risk levels.

Cache keys should consider:

- Principal/tenant/resource/action and attributes influencing decisions.
- Policy version and grant/session version if applicable.
- TTL not exceeding evidence validity and revocation SLAs.
- Invalidation when roles/ACLs/grants change.
- Failure mode when PDP/cache is unavailable.

A cache key of just `userId` lets a `document.read` decision be misused for `document.export-bulk` if action is omitted.

### 17.2. JWTs Carrying Roles Can Go Stale

If a token embeds old roles and remains unexpired, services checking only signature/`exp` will honor unrevoked roles. For sensitive functions, consider:

- Appropriate access token TTLs.
- Looking up current permissions or policy/grant state server-side.
- Session revocation and policy versioning.
- Token exchange/short-lived JIT grants for privileged tasks.

No single revocation mechanism fits every system; document the **validity window of stale permissions** and verify it.

### 17.3. Delegated Grants Have Independent Lifetimes

A job approved yesterday may execute today under business contracts. That does not mean user sessions stay alive forever or admin roles are inherited indefinitely. Worker grants need issuer/subject/audience/action/resource/expiry/state and cancellation rules.

### 17.4. Policy Versioning and Compatibility

When adding a new operation, legacy roles must not inherit it automatically via wildcard mappings like `document.*`. Review **role expansion**, wildcard scopes, and version diffs to prevent silent privilege widening.

## 18. Fail Securely, Error States, and Preventing Side Channels

### 18.1. Failure Behavior Table

| Case | Recommended Behavior | Mistake |
| --- | --- | --- |
| No valid AuthN | Do not execute private functions; respond per protocol | Creating a default `admin` principal |
| Valid session, lacks function permission | Deny; zero side effects | Hiding only the UI button |
| Has function permission, wrong tenant/resource | Deny or hide existence per policy | Dropping tenant filter |
| Policy Service timeout | Issue no new unverified access | `catch { return ALLOW; }` |
| JWT wrong issuer/audience | Reject even on same network/CA | Accepting any internal token |
| ACL changes between check and use | Transaction/conditional action handles conflict | Unconditional data write |
| Batch has out-of-scope items | Reject or partial per approved policy | Export all first then filter file |
| Job cancelled/revoked | Grant no new Data API access | Trusting queue messages forever |
| Mandatory audit policy unavailable | Defined behavior: deny privileged tasks or durable fallback channel | Logging "success/audited" without evidence |
| Policy change causes errors | Controlled rollback, no wildcard opening | Disabling middleware on `/admin/*` |

### 18.2. HTTP Statuses Differ from Enforcement

Typically:

- **401 Unauthorized:** missing/invalid authentication; the code's name does not mean "authenticated but lacking permission."
- **403 Forbidden:** principal is authenticated yet unauthorized for the action.
- **404 Not Found:** usable to avoid disclosing unauthorized resources; must stay consistent with the API contract.
- **409 Conflict:** state/version changed, operation no longer valid.
- **429 Too Many Requests:** quota/rate limit, not proof of permission.
- **503 Service Unavailable:** dependency/policy unavailable; **zero side effects** if required permission is unverified.

Status codes are API contracts; **the invariant is zero unauthorized execution**. Never leak detailed roles/ACLs, resource names, or private data in error messages enabling existence probing.

### 18.3. Preventing Enumeration

If `GET /admin/users/{id}` returns `403` for existing IDs and `404` for nonexistent ones, callers can enumerate users. Evaluate returning uniform responses for unauthorized resources and managing latency/error details appropriately.

Do not blindly return `404` for every error as a universal rule: legitimate clients still need to distinguish auth/quota/conflict errors per contract. Choices must align with threat models and product requirements.

### 18.4. Log Denies with Minimal Metadata

```json
{
  "event": "function_authorization.decision",
  "actorId": "verified-user-17",
  "executorId": "document-api-prod",
  "tenantId": "tenant-A",
  "operation": "document.export-bulk",
  "resourceType": "document-collection",
  "policyVersion": "authz-2026-12",
  "decision": "DENY",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "requestId": "req-218"
}
```

Never log raw access tokens, cookies, bodies, signed URLs, or lists of thousands of resource IDs in audits. Actor/resource metadata can still be sensitive and requires read access controls and proper retention. Decision logs and **actual outcomes** can be two distinct events.

## 19. Threat Model for Function-Level Authorization

### 19.1. Assets and Impact

Unauthorized function invocation can impact:

- **Confidentiality:** bulk-exporting documents, customer lists, or audit records.
- **Integrity:** altering ACLs, publishing unreviewed documents, deleting records, or changing policies.
- **Availability:** running maintenance/rebuild/truncate, spawning millions of jobs, deleting backups.
- **Financial/business impact:** unauthorized refunds, altering payment recipients, locking accounts.
- **Control-plane compromise:** modifying IAM, signing configs, service accounts, or destroying audits.

Never assess risk solely from `GET/POST` or `internal` naming. A `runReport` function can indirectly expose more data than `getDocument`.

### 19.2. Adversary Capabilities

Assume an attacker can:

1. Hold a valid viewer/editor account in tenant A.
2. Alter URLs, HTTP methods, bodies, GraphQL operations, or WebSocket messages.
3. Guess/know resource IDs of another tenant.
4. Use old app versions or mobile clients sending requests outside new UI flows.
5. Call direct internal endpoints after compromising a workload.
6. Replay existing queue events/job IDs.
7. Exploit unrevoked roles/permissions in caches.
8. Abuse service accounts with broad DB/IAM privileges after RCE.

BFLA is especially dangerous when the **attacker is an authenticated user with lower legitimate privileges**. They need not steal an admin session if a function is exposed.

### 19.3. Attack Tree: Executing an Unassigned Function

```mermaid
flowchart TD
    ROOT["Goal: execute unauthorized function"]
    UI["UI hides button, backend skips check"]
    ALIAS["Route alias / legacy / alternate HTTP method"]
    RPC["GraphQL / gRPC / WebSocket"]
    JOB["Queue / scheduled task / job replay"]
    ROLE["Role assignment / mass assignment"]
    BYPASS["DB / IAM / private service bypass"]
    STALE["Cached ALLOW / stale token / long-lived grant"]

    UI --> ROOT
    ALIAS --> ROOT
    RPC --> ROOT
    JOB --> ROOT
    ROLE --> ROOT
    BYPASS --> ROOT
    STALE --> ROOT
```

This is a tree of **attack paths to evaluate**, not a claim that every app has all flaws. Each branch must have at least one enforcement/control and corresponding test/observability.

### 19.4. Blast Radius When a Route or Workload Is Compromised

| Compromised / Flawed Point | Abuse Path | Constraining Boundary |
| --- | --- | --- |
| Viewer session | Calls `document.export-bulk` directly | Function PEP + tenant/data policy |
| Editor with update rights | Changes role/owner fields via body | DTO allowlist + separate permissions |
| GraphQL resolver | Calls unchecked admin use case | Use-case PEP |
| Queue producer | Submits forged `exportAll` job | Job Service issues grants, consumer rechecks |
| Internal worker | Calls Admin API via private IP/mTLS | Workload-to-function AuthZ |
| Document API RCE | Queries DB directly outside policy helper | Separate DB roles/RLS/Data API/IAM |
| Tenant admin | Grants platform-admin or self-approves | Role assignment constraints/SoD |
| Policy administrator | Expands wildcard permissions | Review, SoD, independent audit, drift detection |

**Defense in depth** requires layers with independent enforcement power. Multiple helper functions inside one process running under a single DB superuser create few real boundaries against RCE.

## 20. Matrix-Driven BFLA Test Suite Design

A test checking `viewer gets 403 on /admin` is necessary yet insufficient. Test **real operations**, every entry point, and actor–tenant–resource contexts.

### 20.1. Minimum Permission Matrix

| Test Actor | Operation | Resource / State | Expected |
| --- | --- | --- | --- |
| Unauthenticated | `document.read` | Private document A | DENY |
| Tenant A viewer | `document.read` | Document A with ACL | ALLOW |
| Tenant A viewer | `document.edit-draft` | Draft A | DENY |
| Tenant A viewer | `document.export-bulk` | Tenant A | DENY |
| Tenant A editor | `document.edit-draft` | Granted Draft A | ALLOW |
| Tenant A editor | `document.publish` | Unreviewed Draft A | DENY |
| Tenant A editor | `document.edit-draft` | Tenant B Document B | DENY |
| Tenant A export operator | `document.export-one` | Doc A with grant | ALLOW |
| Tenant A export operator | `document.export-bulk` | Tenant A | DENY without extra grant |
| Tenant A access admin | `tenant.role.assign` | Assign viewer in tenant A | ALLOW per policy |
| Tenant A access admin | `tenant.role.assign` | Assign platform-admin | DENY |
| Tenant A access admin | `tenant.role.assign` | Tenant B user | DENY |
| Role-less workload | `audit.export` | Tenant A | DENY |
| Platform ops workload | `iam.policy.edit` | Production | Only with separate valid grant/approval |

This is an **illustrative policy**; implementation uses your product's actual permissions and use cases. Tests should initialize actors without excess privileges to avoid "passing because the fixture is an admin."

### 20.2. Negative Tests by Surface

| Surface | How to Test | Invariant to Prove |
| --- | --- | --- |
| UI | User without visible button sends HTTP manually | UI visibility grants no permission |
| REST | Viewer calls `POST /admin/export-all` directly | BFLA denied before enqueuing |
| Method alias | Use `PUT/PATCH` or equivalent legacy route | No weaker-permission path exists |
| Internal route | Same-VPC workload with wrong identity/permission | Internal IP is not trusted blindly |
| GraphQL | Admin mutation via `/graphql` | Resolver/use case checks function |
| GraphQL batch/alias | Single request containing multiple mutations | Each operation is checked |
| gRPC | Admin method over mTLS peer lacking grant | mTLS does not imply admin role |
| WebSocket | After handshake, send `document.publish` | Authorization per action |
| Queue | Producer publishes unauthorized `exportAll` job | Consumer/Job Service DENY |
| Scheduled task | Different-purpose job calls shared handler | No shared service admin privilege |
| Mass assignment | Client sends `roles:["platform-admin"]` on profile edit | No privilege changes |
| Role assignment | Tenant admin assigns role higher than own | Denied |
| SoD | Refund creator self-approves | Denied despite holding general permission |
| BOLA + BFLA | Actor has function permission, wrong tenant | Denied |
| Stale authorization | Revoke role, then reuse old session/cache | Matches revocation SLA, no overdue ALLOW |
| Job replay | Re-send event after job cancellation | No unauthorized side effects |
| PDP outage | Policy service timeout | No fail-open |
| DB bypass | Workload caller tries raw table UPDATE | DB/IAM constrains per architecture |
| Audit | Actor triggers deny | Minimal audit written without raw tokens |

### 20.3. Policy Unit Tests

```ts
describe("function authorization", () => {
  it("denies export-bulk to a viewer", async () => {
    const decision = await testPolicy.evaluate({
      subject: fixtureViewer("tenant-A"),
      action: "document.export-bulk",
      resource: fixtureTenant("tenant-A")
    });
    expect(decision.effect).toBe("DENY");
  });

  it("denies role escalation by tenant admin", async () => {
    const decision = await testPolicy.evaluate({
      subject: fixtureTenantAccessAdmin("tenant-A"),
      action: "tenant.role.assign",
      resource: fixtureMembership("tenant-A", "user-77"),
      context: { targetRoleId: "platform-admin" }
    });
    expect(decision.effect).toBe("DENY");
  });
});
```

Policy unit tests thoroughly exercise condition combinations, yet **do not prove real routes actually invoke the policy**. Integration and end-to-end tests are required.

### 20.4. HTTP Integration Tests

```ts
describe("POST /api/admin/documents/export-all", () => {
  it("does not create a job for logged-in viewer", async () => {
    const viewer = await fixtureIdentityWithRole("viewer", "tenant-A");
    const before = await exportJobs.countForTenant("tenant-A");

    const response = await apiTestClient
      .asAuthenticated(viewer)
      .post("/api/admin/documents/export-all")
      .send({ tenantId: "tenant-A" });

    expect(response.status).toBe(403);
    expect(await exportJobs.countForTenant("tenant-A")).toBe(before);
  });
});
```

This test syntax **depends on a specific test runner/fixture**, not standalone. The key point is verifying **zero side effects** rather than just status codes: a handler could enqueue a job and still return 403.

### 20.5. Testing with Real Policy Versions and Real Identities

In an authorized test environment:

- Call APIs with a **valid viewer session/access token**, not just a mocked `role=viewer` object.
- Use real client certificates/service identities to test internal routes.
- Test DB roles, broker ACLs, and worker grants through real enforcement.
- Check policy caches, session revocation, and resource conditions.
- Test before/after migrations or role hierarchy edits.
- Never attempt exploitation on systems outside authorized scope.

### 20.6. Mutation Testing: Ensuring Tests Catch Missing AuthZ

In the test environment, temporarily:

1. Remove `requirePermission("document.export-bulk")` on the export route.
2. Give `editor` the wildcard `document.*`.
3. Remove the `targetRoleId` check in role assignment.
4. Drop `tenant_id` in the repository.
5. Disable AuthZ on GraphQL mutations while keeping REST checks.
6. Let the queue consumer trust `actorRole` in messages.
7. Change the PDP timeout handler to `ALLOW`.

The test suite or policy gate **must catch** these mutations. Otherwise, the tests do not prove function-level authorization invariants.

## 21. Route/Operation Inventory and CI Gate

Evolving systems easily add an endpoint while forgetting to attach a policy. One preventative control is **requiring security metadata on every operation**.

### 21.1. Entry-Point Inventory

```yaml
# Illustrative contract inventory, not live runtime config.
operations:
  - entryPoint: "POST /api/documents/{id}/export"
    operation: document.export-one
    owner: documents-team
    access: authenticated
    permission: document.export-one
    resourceType: document

  - entryPoint: "POST /api/admin/documents/export-all"
    operation: document.export-bulk
    owner: documents-team
    access: authenticated
    permission: document.export-bulk
    resourceType: document-collection

  - entryPoint: "GraphQL Mutation.assignTenantRole"
    operation: tenant.role.assign
    owner: identity-team
    access: authenticated
    permission: tenant.role.assign
    resourceType: tenant-membership

  - entryPoint: "Queue document.export.requested.v1"
    operation: job.execute-document-export
    owner: export-team
    access: workload-and-job-grant
    permission: job.execute-document-export
    resourceType: export-job

  - entryPoint: "GET /health/live"
    operation: health.liveness
    owner: platform-team
    access: explicit-public
    permission: null
    resourceType: none
```

Never slap `explicit-public` onto a sensitive endpoint just to pass CI. Every public exception needs an owner, returned data bounds, abuse limits, and clear rationale.

### 21.2. CI Verifying "Every Operation Has a Policy"

A route inventory test should:

1. Extract the **actually registered** routes/resolvers/RPC methods/consumer handlers from framework/build artifacts.
2. Reconcile them against the operations and permission catalog.
3. Fail if a new entry point lacks a policy or an explicit-public exception.
4. Check the role/permission catalog against unauthorized wildcard grants.
5. Run negative tests generated from the matrix of disallowed roles.
6. Require matching owner/security review for role/permission mapping changes.

Do not merely grep for `authorize` in source code: a function may exist unused, or execute after side effects.

### 21.3. OpenAPI and GraphQL Schemas Help but Are Insufficient

OpenAPI security schemes describe auth types and protocol scopes; they rarely express resource/tenant BFLA or approval workflows. GraphQL schemas list mutation names without proving enforcement.

Treat schemas/inventories as **inputs for test generation and review**, while verifying actual enforcement at runtime.

## 22. Observability, Auditing, and Responding to BFLA Signals

A strong system does not just DENY—it detects when a principal probes unauthorized functions.

### 22.1. Relevant Signals

| Signal | What It May Indicate |
| --- | --- |
| Spike in `MISSING_FUNCTION_PERMISSION` on `export-bulk` | User probing admin routes or UI/client bug |
| Viewer invoking `tenant.role.assign` | BFLA probing or client error |
| New workload calling Admin API | Lateral movement or integration change |
| Role assignment to unusually high roles | Unauthorized privilege escalation or policy bug |
| Export job created despite policy DENY | PEP bypassed / wrong operation order |
| New GraphQL mutation lacking permission | Schema drift introducing BFLA |
| Newly granted `document.*` permission | Role expansion or unreviewed policy edit |
| Sudden spike in bulk jobs/bytes exported | Misuse even when actor holds permission |
| PDP outages rising while ALLOWs also jump | Possible fail-open |
| Deny logged in audit yet side effect succeeded | Enforcement decoupled from execution |

### 22.2. Tracing Decisions and Outcomes

Security audits should log **verified principal**, executing workload, action, relevant resource/tenant, policy version, decision, reason code, and outcome. Never log raw tokens, contract contents, full batch payloads, or signed URLs.

If an action spawns an async job, the API audit can log `REQUEST_ACCEPTED`, while the consumer/worker logs `EXECUTED` or `DENIED_AT_EXECUTION`. Never equate job-creation approval with permission for the job to execute all side effects.

### 22.3. Responding When BFLA Exploitation Is Detected

1. **Scope:** which function was abused, which principals, tenants/resources/roles are affected?
2. **Block the execution path:** patch/disable the operation per procedure, fix PEP, and tighten runtime/broker privileges.
3. **Revoke:** abused sessions/grants/roles or credentials; handle queued jobs and unexpired tokens.
4. **Reconcile side effects:** export files, role edits, audit logs, object storage, notifications, and third parties.
5. **Recover:** revert unauthorized changes where feasible, restore permissions, and notify per incident procedure.
6. **Add tests:** route aliases, every RPC surface, token scopes, resource policies, and fail-secure paths.
7. **Re-check blast radius:** could a DB/IAM bypass allow impact to persist after patching the route?

Once data has been downloaded by a user/attacker, revoking links or fixing roles **cannot recall already-issued copies**. Hence least privilege and function checks before data export are vital.

## 23. Migration: From Scattered `isAdmin` Checks to Function-Level Policies

A mature application may contain hundreds of handlers checking:

```ts
// Legacy: overly broad and prone to omitting business conditions.
if (!user.isAdmin) throw new ForbiddenError();
```

Do not simply replace every `isAdmin` with `hasPermission("admin")`. Classify **actual actions**, picking scopes and constraints per use case.

### 23.1. Step-by-Step Plan

**Step 1 — Inventory:** List REST routes, GraphQL mutations, RPC methods, WebSocket actions, queue consumers, CLIs, and scheduled tasks; never look only at the UI.

**Step 2 — Map to business operations:** Define `document.export-bulk`, `document.publish`, `tenant.role.assign`, `audit.export`, etc. with owners and risk levels.

**Step 3 — Audit current grants:** Check what each role currently does, especially wildcards, shared service accounts, DB superusers, and internal endpoints.

**Step 4 — Design policies:** Permissions, roles, resources, tenants, state, SoD, MFA/approval, TTL, and auditing. Enforce deny-by-default for new operations.

**Step 5 — Place real enforcing PEPs:** Guard use cases/command handlers while also blocking early at routes/mesh/gateway where appropriate. Avoid conflicting duplicate policies.

**Step 6 — Reduce runtime privileges:** Separate DB/IAM/broker/storage roles so a single bypass path lacks system-wide admin rights.

**Step 7 — Write tests before rollout:** Permission matrix, negative/positive tests, route inventory gate, end-to-end side-effect assertions.

**Step 8 — Migrate by functional group:** Use feature flags/rollouts with policy owners, watching deny rates and business metrics. Never let flags open access to all callers.

**Step 9 — Align tokens/caches/grants:** Transition role mappings, policy versions, TTLs, session revocation, and job permissions under unified rules.

**Step 10 — Retire legacy paths:** Remove unchecked routes, shared admin accounts, debug endpoints, and "internal-only" exceptions.

**Step 11 — Reconcile production:** Verify actual permissions, policy behavior, auditing, and post-deploy drift; assign owners to any remaining exceptions.

### 23.2. Do Not Let Two Policy Versions Create an Easier Path

When `/v1/export-all` checks `isAdmin` while `/v2/export-all` enforces new permissions, attackers pick the less restrictive route. Migration requires **security-equivalence tests across aliases/versions** and deadlines to retire old endpoints.

### 23.3. Impact on Existing Permissions

Splitting an `admin` role into granular permissions can break some legitimate workflows. Map real tasks accurately, test critical workflows with representative actors, provide an approval path for requesting needed permissions, and keep safe recovery mechanisms.

Never restore availability by setting `default allow for authenticated users` or granting `*:*` to every role during transition.

### 23.4. Privilege-Expansion Review Table

| Change | Impact to Review | Minimum Tests |
| --- | --- | --- |
| Adding an admin route | Can the new entry point bypass checks? | Unprivileged actor DENY |
| Adding a GraphQL mutation | Does it invoke the same use-case policy? | Appropriate mutation DENY/ALLOW |
| Adding a new role | Does it inherit overly broad functions? | Per-tenant permission matrix |
| Adding a wildcard | Which future functions will it open? | Deny for unapproved new functions |
| Changing token issuer/audience | Does it open cross-service paths? | Wrong audience/type DENY |
| Adding a worker | Does it need DB/queue/KMS admin rights? | Real workload deny tests |
| Changing status workflow | Do SoD/approvals still hold? | State transition tests |
| Changing cache TTL | Is revocation lag acceptable? | Revocation test |

## 24. Case Study Exercise: Admin Role Is Not Omnipotent

### 24.1. Context

An invoice and document management system operates in a multi-tenant model. Key capabilities:

```text
Client UI:
  - View/edit documents
  - Publish documents
  - Request bulk data export
  - Create refund requests

Tenant Admin UI:
  - Manage members and assign roles
  - Approve public sharing within tenant

Security Operations UI:
  - Export security audits
  - Rotate integration keys
  - Approve break-glass access

Current backend:
  1. Any logged-in user can POST /admin/export-all.
  2. /api/v2/export-all checks roles; /api/v1/export-all does not.
  3. GraphQL Mutation.assignRole checks only isAuthenticated.
  4. REST assignRole checks tenant-admin but does not restrict
     targetRoleId; actor can choose platform-admin.
  5. WebSocket message "document.publish" has no permission check.
  6. Queue consumer processes producer-supplied { action, actorRole, tenantId, jobId };
     blindly trusts actorRole.
  7. Export Worker shares DB admin credentials with Document API.
  8. A finance manager can create and self-approve the same refund request.
  9. Policy cache caches ALLOW for 24 hours without invalidation after revocation.
 10. When Policy Service times out, middleware returns ALLOW to avoid outages.
 11. Audit logs only HTTP status without reconciling executed side effects.
 12. CI does not check whether new operations have permissions.
```

### 24.2. Practice Tasks

1. **Identify BFLA/BOLA/property/SoD:** Classify each of the 12 issues; explain why some span multiple categories.
2. **Write the permission catalog:** At minimum `document.read`, `document.publish`, `document.export-one`, `document.export-bulk`, `tenant.role.assign`, `refund.request`, `refund.approve`, `audit.export`, `key.rotate`, and `iam.policy.edit`.
3. **Design roles:** Viewer, Editor, Tenant Admin, Export Operator, Finance Requester, Finance Approver, Security Auditor, and Platform Operator; avoid creating a global `super-admin` across everything.
4. **Build the matrix:** Who may call which operation on which resource/tenant/state? What self-approval, quota, and approval constraints apply?
5. **Map all entry points:** REST v1/v2, GraphQL, WebSocket, queue consumers, CLI/scheduled tasks, and direct service calls.
6. **Choose PEP/PDP:** Where should function checks live so REST/GraphQL/workers cannot bypass them? Where do AuthN and object scope reside?
7. **Fix role assignment:** Block assigning `platform-admin` or out-of-tenant assignments; apply versioning/SoD.
8. **Protect export-bulk:** Separate from export-one, verify tenant/document list, approval, and output access.
9. **Fix workload rights:** Remove shared DB admin; restrict worker, broker ACLs, storage prefixes, and KMS.
10. **Define revocation/failure behavior:** Handle caches, long-running jobs, tokens, policy timeouts, and audit outages.
11. **Write tests:** At least ten negative tests, five positive tests, one mutation test, and one test confirming zero side effects on DENY.
12. **Draft an ADR:** Compare route-only middleware, central PDP, and use-case PEPs; document trade-offs, migration plan, and residual risks.

### 24.3. Reference Solution Guidance

**Sample matrix:**

| Role | Permitted | Not Automatically Permitted |
| --- | --- | --- |
| Viewer | Read documents with ACL | Publish, export-bulk, manage roles |
| Editor | Edit drafts within scope | Publish unreviewed docs, self-assign roles |
| Tenant Admin | Manage memberships/lower roles per policy | Assign platform-admin, export platform-wide audits |
| Export Operator | Export-one with grant | Export-bulk without separate approval |
| Finance Requester | Create refund requests | Approve the same refund created |
| Finance Approver | Approve valid refunds within limit | Approve self-created requests, arbitrarily edit policies |
| Security Auditor | Read/export audits within scope | Edit/delete audits, modify business data DB |
| Platform Operator | Deploy/edit infra per grant | Self-grant business roles, delete audits |

**Target architecture:** Gateway authenticates users, use-case command handlers enforce function permissions, PDP/owner policies check tenant/resource/state/SoD, and repositories/DB constrain privileges independently. GraphQL/gRPC/WebSocket/queues invoke only protected handlers; each entry point still maintains its own AuthN and validation. Export Worker obtains short-lived job grants rather than DB admin. Admin/Platform APIs carry independent policies, never trusting subnets.

**Role assignment:** Selecting `targetRoleId` grants no authority; the server must validate the caller's assignable-roles allowlist, tenant scope, and self-privilege constraints. Role changes are persisted durably with transactions/versioning, auditing, and invalidation.

**Bulk export:** Has its own permission, selection scope/ACL, and approval; rejects requests containing another tenant's document IDs. Signed URLs go only to authorized recipients/jobs with TTLs and revocation rules.

**SoD:** Users creating refunds cannot self-approve the same refund. Enforce creator/approver and state constraints inside transactions, not merely via a `manager` role.

**Error handling:** PDP timeouts never become ALLOW; valid caches may apply only if compliant with policy, otherwise sensitive functions are denied. Revocations address sessions, jobs, grants, and caches within committed time windows.

**Negative tests:** Viewer calling REST export-all; legacy v1 alias; GraphQL assignRole; WebSocket publish; queue forged actorRole; tenant admin assigning platform-admin; finance self-approving; stale role post-revocation; policy timeout; worker reading DB directly — all must be denied at their respective enforcement points.

**Positive tests:** Viewer reading ACL-permitted doc; Editor editing draft; Tenant Admin assigning viewer within tenant; independent Finance Approver approving valid refund; Export Operator exporting a single doc with grant.

**Residual risks:** Callers with valid permissions can still abuse access within granted scope; require quotas, anomaly detection, grant reviews, and export data protection. If the policy engine or identity/control plane is compromised, mitigate blast radius via SoD, independent data boundaries, immutable audits, and credential response.

## 25. Sample Architecture Decision Record (ADR)

```text
ADR-101: Protecting business functions at the use-case boundary

Context:
- Multi-tenant SaaS with REST, GraphQL, WebSocket, queues, and workers.
- Some endpoints check only isAuthenticated or isAdmin at UI/route.
- publish, export-bulk, assign-role, refund-approve, and audit-export
  carry differing impacts and risks.
- A legacy route or internal call can bypass REST middleware;
  worker/DB accounts hold overly broad permissions.

Decision:
- Every sensitive function is declared with a stable permission/action,
  owner, resource type, scope, and corresponding business conditions.
- New functions default to DENY; public exceptions must be explicit and reviewed.
- Entry-point adapters authenticate callers, validate inputs, and map operations
  to backend-defined permissions, never trusting self-asserted permissions.
- Use-case/command handlers serve as mandatory PEPs across all execution paths.
- PDP/policy evaluator checks principal, tenant, resource, state, grant,
  approval, time/expiry, and SoD using trusted attribute sources.
- Never infer admin rights from source IP, VPN, generic mTLS, or login alone.
- Role management scopes assignable roles, blocking self-escalation
  or editing one's own IAM/policies.
- Bulk export has its own permission; item/resource scope and output
  recipient/TTL remain enforced at point of use.
- Workers use workload identities and narrow job grants; never read admin roles
  from events or share DB superusers.
- Repository/DB/IAM/storage enforce independent privilege bounds where suitable
  to reduce blast radius upon service compromise.
- Sensitive side-effect decisions are verified when needed using transactions,
  conditional updates, job leases, revocations, and idempotency.
- Session/role/grant caches use TTLs/invalidation aligned with revocation SLAs.
- PDP failures never auto-ALLOW; cache/fallback behavior follows approved policy.
- Security audits record actor, executor, operation, resource, policy version,
  decision/outcome; never log raw tokens or excess sensitive data.
- CI checks operation inventory, schemas, permissions, and negative tests;
  privilege-expanding changes require security/owner review.

Alternatives not chosen:
- Hiding admin buttons only in the frontend.
- Checking roles only at the API Gateway/REST route.
- Treating all logged-in users or VPC workloads as internally privileged.
- One admin role or wildcard permission for all business functions.
- Sending full user session tokens or shared admin credentials over queues.

Trade-offs:
- Additional policy definitions, AuthZ calls, and role migration effort.
- Higher complexity when roles/resources change or Policy Service fails.
- Need to balance latency, cache TTLs, and near-real-time revocation requirements.
- Must maintain permission catalog, operation inventory, test matrix,
  and role request/approval workflows.

Acceptance criteria:
- Viewers cannot run export-bulk/role assignment via any entry point
  (legacy REST, GraphQL, WebSocket, queue, internal).
- Tenant A admin cannot assign platform-admin or modify tenant B users.
- Refund requester cannot approve their own created request.
- Valid function permission with wrong resource/tenant/state still DENYs.
- Expired job grants, wrong audiences, or revoked jobs are rejected.
- DENY occurs before enqueue, DB mutation, provider calls, and output issuance.
- PDP outage grants no broad permissions and uses no admin credential fallback.
- Real workload identities cannot query DB/KMS/storage outside scope.
- Policy rollouts/role changes preserve legitimate positive paths.
- Audits link decisions to outcomes and catch routes lacking policies.

Residual risks:
- Principals with valid grants can still abuse access within granted scope;
  mitigate with quotas, monitoring, and data/recipient controls.
- Self-contained tokens and async jobs have designed revocation windows.
- Policy/Identity Services, data owners, and control planes are shared points of
  authority requiring hardening, SoD, audits, and incident response.
```

## 26. Function-Level Authorization Review Checklist

### 26.1. Defining Functions and Policies

- [ ] All sensitive functions are listed, including CRUD, publish, export, role assignment, audit, key operations, maintenance, and billing.
- [ ] Each function has a specific permission ID and owner, avoiding vague `isTrusted` or `admin` as sole policies.
- [ ] Impacts are classified across **read, write, admin, data export, privilege modification, and control plane**.
- [ ] Default permission for new functions is **DENY**, except reviewed public exceptions.
- [ ] A role/permission matrix exists covering actor, tenant/resource, state, and environment.
- [ ] RBAC, ABAC, ReBAC, or a risk-appropriate combination has been evaluated with trusted attribute sources.
- [ ] Role hierarchies and wildcards never auto-grant new permissions outside approved scope.
- [ ] User login, tenant membership, private IP, or mTLS are never treated as blanket permission for all functions.
- [ ] Clear policies exist for high-risk operations: MFA/step-up, JIT, approval, or SoD where needed.

### 26.2. Entry Points and Enforcement Locations

- [ ] REST v1/v2, route aliases, admin endpoints, GraphQL mutations/queries, gRPC, WebSocket actions, CLIs, and job handlers are inventoried.
- [ ] Each entry point maps to a **server-defined operation**, never trusting `req.body.permission`.
- [ ] Backend enforces permissions right at the use case/PEP before side effects, not merely hiding UI buttons or checking at the Gateway.
- [ ] Middleware/route guards cannot be bypassed via path aliases, HTTP methods, proxies, or direct service calls.
- [ ] GraphQL and RPC check permissions per method/mutation/resolver rather than just `/graphql` or handshake.
- [ ] WebSocket subscriptions and message actions are authorized individually.
- [ ] Queue consumers and scheduled jobs carry per-operation identities/grants, never trusting `role` inside events.
- [ ] A command invoked from multiple entry points enforces identical security requirements or proven equivalent policies.
- [ ] Resource/data owners continue verifying tenant, object ACL, fields/attributes, and state—not function permission alone.

### 26.3. Admin Rights and State Transitions

- [ ] `tenant.role.assign` verifies whether the target role is assignable, target membership, and tenant scope.
- [ ] No mass assignment of `roles`, `permissions`, `ownerId`, `isAdmin`, or `tenantId` in standard APIs.
- [ ] Creators of sensitive actions cannot self-approve where SoD prohibits it.
- [ ] `export-bulk`, `delete-all`, `key-rotate`, and `policy-change` never share overly broad generic update/read permissions.
- [ ] Batch operations define clear handling for unauthorized items without leaking resource metadata.
- [ ] Transactions/conditional writes enforce execution-time invariants; TOCTOU has been evaluated.
- [ ] Access to output files, signed URLs, and provider side effects has dedicated authorization.
- [ ] Break-glass has scope, TTL, approval, auditing, and revocation; no infinite master admin fallback.

### 26.4. Infrastructure and Operational Boundaries

- [ ] Caller/workload identities are verified; tokens carry appropriate issuer, audience, token type, expiry, and scope.
- [ ] Raw user tokens/shared admin credentials are never passed through messages or uninvolved services.
- [ ] DB accounts, IAM roles, broker ACLs, KMS, and object storage deny system-wide privileges to regular runtime workloads.
- [ ] Permission to **use a service** is separated from permission to **edit authorization policies/role catalogs** of that service.
- [ ] Policy caches key by action/resource/principal/tenant with TTLs and invalidation aligned to revocation policy.
- [ ] Job grants and delegated rights have subject/audience/action/resource/expiry/state, never infinite lifetimes.
- [ ] When PDP/token verifier/Job Service fails, no fail-open or running admin operations via fallback credentials.
- [ ] Error responses never disclose resources, policies, or out-of-scope data.
- [ ] Audits distinguish principal, executor, operation, resource, decision, and outcome without raw tokens/unnecessary PII.
- [ ] Drift monitoring tracks role grants, wildcards, route inventories, policy versions, IAM, and effective runtime rights.

### 26.5. Testing and Deployment

- [ ] Negative tests verify authenticated viewers calling admin functions across **all protocols/route versions**.
- [ ] Positive tests cover legitimate tasks; policies do not merely "block everything."
- [ ] Tests cover permitted functions paired with wrong resource/tenant/state.
- [ ] Tests cover role escalation, target-role constraints, self-approval, and mass assignment.
- [ ] Tests assert DENY **before any side effect**, not just checking HTTP 403.
- [ ] Tests cover worker message replays, stale roles, job cancellation, and authorization expiration.
- [ ] Tests cover policy outages and stale caches commensurate with risk.
- [ ] Tests run against real identities/DB roles/broker policies in authorized sandboxes, not mocked policies alone.
- [ ] Operation catalog catches new entry points lacking permissions.
- [ ] Policy changes undergo code review, CI checks, auditing, and post-deploy verification of actual state.
- [ ] ADR documents rationale, rejected alternatives, trade-offs, rollback, and residual risks.

## 27. Self-Assessment Questions

1. A logged-in user successfully calls `/admin/export-all` — is this an AuthN or function-level authorization flaw?
2. Why is hiding admin buttons on the frontend insufficient to stop BFLA?
3. How does BFLA differ from BOLA when a user holds export permission yet selects another tenant's document?
4. How can property-level authorization be bypassed via mass assignment?
5. Why should `document.edit-draft` never implicitly grant `document.publish`?
6. How does a permission differ from a role? Can a role serve as proof of resource rights?
7. When do RBAC, ABAC, and ReBAC fit best? Can they be combined?
8. Why can role hierarchies and wildcard permissions unintentionally expand privileges?
9. What roles do PEP and PDP play? Does a correct PDP never invoked by handlers protect an endpoint?
10. Why should functions be checked in use cases when the same business action has REST, GraphQL, and queue paths?
11. If a client sends `{"permission":"document.read","operation":"delete"}`, how must the backend respond?
12. Does the Gateway verifying a session prove resource-level AuthZ in the Documents API?
13. May a gRPC client using mTLS invoke every method on the service? Why or why not?
14. For WebSockets, why is checking permissions at handshake insufficient for individual messages/subscriptions?
15. Can a broker ACL replace `job.execute-document-export` authorization in the consumer?
16. Can a tenant admin allowed to assign `viewer` self-assign `platform-admin`? What checks are required?
17. What conditions does Separation of Duties require when a refund requester also holds the approver role?
18. Why does `export-bulk` need its own permission/approval even if users can export individual documents?
19. In a batch request with IDs from multiple tenants, what disclosure risks does partial success carry?
20. Which invariants does a tenant- and version-scoped SQL `UPDATE` protect? Does it check function permissions itself?
21. How should you handle a policy revoked between API enqueueing and worker execution?
22. How can caching `ALLOW` for long periods violate permission revocation commitments?
23. Should a resource server accept a validly signed JWT with the wrong audience/token type?
24. When Policy Service times out, why is defaulting to ALLOW fail-open?
25. Why does returning HTTP 403 not prove safety if a job was already enqueued earlier?
26. Which BFLA flaws can a route inventory/CI gate catch that per-permission unit tests miss?
27. If an endpoint is properly protected yet the worker holds DB admin credentials, what is the blast radius under RCE?
28. To prove proper GraphQL authorization, which mutations and side effects would you test?
29. To verify a migration, why must you test REST v1, REST v2, internal routes, and CLI?
30. Which attributes must audits record to trace decisions and outcomes without leaking raw credentials?

**Key Takeaways:** **Function-level authorization** ensures a principal can **execute only granted business actions**, rather than "logged in means allowed," "inside the VPC means trusted," or "hidden button means uncallable." Bind each operation to an explicit permission along with resource/tenant/state constraints; enforce policies at use cases/entry points before side effects, covering REST, GraphQL, RPC, WebSockets, and queues. Combine **deny by default, least privilege, complete mediation, separation of duties, fail-secure error handling, and negative tests with side-effect assertions** to prevent a single route, role, or worker from turning low privilege into system-wide admin control.
