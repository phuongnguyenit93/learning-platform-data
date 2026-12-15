# Operation-Based Permissions: Controlling Every Permitted Business Operation

An authenticated user may be allowed to **view** an invoice, yet not **approve**, **cancel**, **export**, or **refund** that invoice. If an application only has a broad `invoice:access` permission, someone permitted to view could accidentally receive high-risk operations too. **Operation-based permissions** organize permissions around individual business-meaningful operations so the system distinguishes accurately **what** a user may do on **which** resource, under **which** conditions.

For example, `invoice:read`, `invoice:approve`, and `invoice:refund` are three distinct operations. Having `invoice:read` does not grant the other two; having `invoice:approve` only permits approving invoices that satisfy policy, such as matching tenant, pending status, and not created by the approver.

The **Operation-Based Permissions** lesson belongs to the **Permission model** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, separates authentication from authorization decisions, and combines RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy governance, auditing, and access vulnerability testing.

> **Terminology:** In this lesson, an *operation* is a business operation or protected behavior at the application boundary, typically mapped to an **action** in an authorization request. A system may call the same concept an *action*, *capability*, or *permission verb*. There is no single mandatory operation naming syntax across all products; establish a clear contract within the system being built.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **operation**, **permission**, **role**, **endpoint**, and **authorization decision**.
2. Decompose business logic into sufficiently granular operations following **least privilege**, avoiding overly broad permissions.
3. Map routes, GraphQL resolvers, commands, background jobs, and bulk operations to specific operations on the **server**.
4. Check operation permissions alongside **role**, **tenant**, **record-level rights**, **resource state**, and **context**.
5. Implement a TypeScript example and test privilege escalation, IDOR/BOLA, mass assignment, new actions, workflows, and stale permission caches.

## 2. What Is an Operation? Why Not Use Only `read/write`?

An operation describes the **intent of the action** that a subject wants to perform on a resource. For example, in invoicing software:

| Operation | Purpose | Typical risk |
| --- | --- | --- |
| `invoice:read` | View permitted invoice details | Commercial information disclosure |
| `invoice:update-draft` | Edit an unissued invoice | Altering amounts or customer details |
| `invoice:submit` | Move invoice into pending-approval state | Initiating business workflow |
| `invoice:approve` | Approve invoice | Financial impact and payment liability |
| `invoice:reject` | Reject pending invoice | Disrupting workflow |
| `invoice:export` | Generate export/download data | Creating easily distributed copies |
| `invoice:refund` | Refund a paid transaction | High financial risk |
| `invoice:delete` | Delete per retention policy | Loss of data or evidence |

Bundling all of these into `invoice:write` means an employee who only needs to update drafts could perform `approve`, `refund`, or `delete`. Specific permissions allow **granting rights matched to duties**, **auditing accurately**, and **applying distinct conditions** to sensitive operations.

### 2.1. Operations Differ from HTTP Methods

HTTP methods describe protocol usage, **not business authorization decisions**:

| HTTP endpoint | Business operation | Why it differs from HTTP method |
| --- | --- | --- |
| `GET /invoices/:id` | `invoice:read` | Reads a specific record |
| `POST /invoices/search` | `invoice:search` | Uses POST yet is a data query |
| `PATCH /invoices/:id/draft` | `invoice:update-draft` | Only allows editing drafts and specific fields |
| `POST /invoices/:id/approve` | `invoice:approve` | POST expresses a business decision |
| `POST /invoices/:id/refund` | `invoice:refund` | Also POST, yet has different risk and policy |
| `GET /exports/:id/download` | `invoice:export-download` | GET can move sensitive data outside the system |

Never assume `GET = always safe`, `POST = write`, or `PATCH = allowed to make any change`. A single HTTP endpoint can also trigger multiple internal behaviors; identify and protect **every side effect** impacting permissions or data.

### 2.2. Operations Differ from Permissions and Roles

- **Operation/action:** a concrete behavior, such as `invoice:approve`.
- **Permission/grant:** the capability to perform an operation granted to a subject or role within a defined scope.
- **Role:** a collection of permissions commonly used for a job function, such as `approver` containing `invoice:read` and `invoice:approve`.
- **Authorization decision:** the `ALLOW` or `DENY` conclusion for **a specific request** based on subject, operation, resource, context, and policy.

In RBAC, roles bind permissions and users are assigned roles. With ABAC, attributes like `invoice.createdBy`, `invoice.status`, and MFA authentication time further constrain use of that permission.

```mermaid
flowchart LR
    A[User Lan in tenant T1] --> B[Role approver]
    B --> C[Permission invoice:read]
    B --> D[Permission invoice:approve]
    E[Approve API] --> F[Operation invoice:approve]
    D --> G[PDP checks permissions and policy]
    F --> G
    H[Resource INV-42: tenant, creator, status] --> G
    I[Context: account, MFA, time] --> G
    G --> J{ALLOW / DENY}
```

**A role containing a permission only indicates the action may be considered; it does not prove the user can perform that action on every record.**

## 3. Designing a Clear Operation Catalog

### 3.1. Use Resource Namespaces and Business Semantics

A consistent naming pattern is `<resource>:<operation>`: `document:read`, `document:update`, `invoice:approve`, `member:invite`, `role:assign`. With colon-separated names, clarify whether `invoice:approve` approves one record, bulk-approves, or only initiates an approval request.

Design principles:

1. **Each operation has clear meaning:** implementers know which behaviors are allowed and which are out of scope.
2. **Separate operations with different risks:** `read` does not imply `export`, `edit` does not imply `publish`, `invite` does not imply `grant-admin`.
3. **Keep names and semantics stable:** changing the meaning of a widely granted operation requires review/migration like any policy change.
4. **Deny undeclared actions:** if `invoice:refund` appears, do not automatically grant it via an `invoice:*` wildcard to roles that only need approval.
5. **Describe resource scope:** `invoice:approve` may apply to invoices of a tenant, project, or invoice type; the scope part must be explicitly represented and evaluated.

### 3.2. Illustrative Role–Operation Matrix

Suppose an application defines these minimal roles:

| Role | `read` | `update-draft` | `submit` | `approve` | `export` | `refund` |
| --- | --- | --- | --- | --- | --- | --- |
| `viewer` | Yes | — | — | — | — | — |
| `author` | Yes | Yes | Yes | — | — | — |
| `approver` | Yes | — | — | Yes | — | — |
| `reporter` | Yes | — | — | — | Yes | — |
| `refund_operator` | Yes | — | — | — | — | Yes |

The table above **describes only baseline grants**; an assigned `approver` still cannot approve their own invoices if policy enforces *separation of duties*. A `reporter` still cannot export invoices from another tenant or `restricted` data if policy forbids it.

### 3.3. Granularity: Too Coarse and Too Fine Both Have Costs

**Too coarse:** a single `invoice:manage` permission for every operation lets someone who only edits drafts issue refunds. **Too fine:** defining hundreds of permissions tied to every UI button or meaningless field makes roles hard to manage and easy to misconfigure.

A practical balance is having each operation represent **a business capability worth granting/revoking independently**. Constraints specific to a document/invoice (owner, project, status, tenant, data class) belong in **ABAC policies or ACLs** rather than creating `approver_INV_42` roles per record. When access truly needs to be granted for one exact record, use an **object-level grant** with clear scope and expiration.

## 4. Operation-Based Permissions in Subject–Action–Resource–Context

To decide an operation, the server must evaluate the full tuple:

```text
authorize(subject, operation, resource, context) -> ALLOW | DENY

ALLOW only when:
    principal is authenticated and active
    AND role/grant permits operation in resource's tenant
    AND subject has permission on the specific object
    AND resource status/attributes match operation requirements
    AND all mandatory context conditions are met
```

### 4.1. Tenant Is Part of Scope, Not a Client Flag

Lan is an `approver` in `T1` and a `viewer` in `T2`. Lan cannot use `invoice:approve` from `T1` to approve an invoice in `T2`, even if the URL points to the exact invoice ID. `tenantId` in the URL only identifies the **requested target**; membership and the resource's actual tenant must be verified by the server.

### 4.2. Object-Level Authorization Prevents IDOR/BOLA

A role with `document:update` does not mean every `documentId` can be edited. If policy only permits owners to edit drafts, compare `resource.ownerId` against the authenticated subject and check `draft`/`locked` status. Never treat a client-sent `ownerId` in the body as truth.

### 4.3. Context and State Can Change the Decision

With the same `invoice:approve` operation, same approver, and same record, outcomes can differ over time: the invoice transitions from `pending` to `paid`; the role is revoked; or the session no longer satisfies step-up authentication. Operation permissions do not replace state checks **at execution time**.

| Subject / operation / resource | Context and conditions | Result |
| --- | --- | --- |
| Lan is `approver` in `T1`, approves Binh's `INV-42` in `T1` | Invoice `pending`, unlocked | **ALLOW** |
| Lan is `approver` in `T1`, approves invoice she created | Violates SoD | **DENY** |
| Lan is `approver` in `T1`, approves `INV-42` in `T2` | Lacks approve permission in `T2` | **DENY** |
| Lan is `approver` in `T1`, approves `paid` invoice | Invalid business state | **DENY** |
| Lan has `invoice:read`, requests `invoice:refund` | Lacks sensitive operation permission | **DENY** |
| Lan is `reporter`, exports `restricted` invoice | Data classification policy prohibits | **DENY** |

## 5. Mapping Operations at the Enforcement Point (PEP)

The **Policy Enforcement Point (PEP)** in API servers, GraphQL resolvers, message handlers, or background workers must determine a **fixed business operation**, then query the **Policy Decision Point (PDP)**. The **Policy Information Point (PIP)** supplies roles, memberships, and resource/context attributes; the **Policy Administration Point (PAP)** manages effective policies.

```mermaid
flowchart TD
    A[Client request] --> B[Authentication middleware]
    B --> C[PEP determines operation from endpoint/command]
    C --> D[PIP loads subject, tenant, resource, context]
    D --> E[PDP evaluates RBAC + ABAC + object policies]
    F[PAP publishes policies] --> E
    E --> G{Valid ALLOW?}
    G -->|No / error| H[PEP blocks and audits]
    G -->|Yes| I[PEP executes operation within granted scope]
    I --> J[Audit and state control]
```

### 5.1. Map Endpoints Explicitly, Never Take Operations from Request Bodies

| Call point | Operation to check | Notes |
| --- | --- | --- |
| `GET /invoices/:id` | `invoice:read` | Check permission on each invoice |
| `PATCH /invoices/:id/draft` | `invoice:update-draft` | Block edits to sensitive fields outside allowlist |
| `POST /invoices/:id/submit` | `invoice:submit` | Verify valid state transition |
| `POST /invoices/:id/approve` | `invoice:approve` | SoD, right tenant, `pending` only |
| `POST /invoices/:id/refund` | `invoice:refund` | Dedicated permission, may require MFA/extra approval |
| `POST /invoices/export` | `invoice:export` | Check exported invoice set, not a tenant-wide boolean |
| `GET /exports/:id/download` | `invoice:export-download` | Permission on artifact, link/cache validity, download right still valid |

If a client sends `{"operation":"invoice:read"}` to the `/approve` endpoint, the server must still enforce **`invoice:approve`**. Letting clients pick a less sensitive operation to bypass checks is a critical mapping flaw.

### 5.2. Same Operation May Have Multiple Entry Paths

A single behavior might appear via REST API, GraphQL mutation, admin UI, and internal workers. If one path checks `invoice:approve` while another calls the repository directly without checks, users can bypass authorization. Inventory **every entry point** and enforce consistent policies, never treating requests from an "internal network" as proof of authorization.

### 5.3. An Operation Does Not Grant Editing Every Field

`invoice:update-draft` may permit editing `description` and `dueDate`, but not `tenantId`, `createdBy`, `approvedBy`, `paidAt`, or `totalAmount` at certain stages. Required controls:

- **Field allowlist** accepted by the application in that specific operation.
- **Per-field checks** if fields carry different requirements, e.g., editing `bankAccount` requires a separate permission.
- **State-transition checks**, never accepting `status=paid` from an ordinary PATCH.
- **Database constraints** and transactional logic if changing a field alters policy validity.

This prevents **mass assignment**: a client calling an allowed operation while slipping unauthorized fields into the body to alter sensitive data.

## 6. Data Design: Operation Catalog, Roles, and Grants

Relational model example (illustrative SQL):

```sql
CREATE TABLE operations (
  code VARCHAR(128) PRIMARY KEY,      -- invoice:approve, invoice:read...
  resource_type VARCHAR(64) NOT NULL, -- invoice
  description VARCHAR(255) NOT NULL
);

CREATE TABLE roles (
  id BIGINT PRIMARY KEY,
  code VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE role_operations (
  role_id BIGINT NOT NULL REFERENCES roles(id),
  operation_code VARCHAR(128) NOT NULL REFERENCES operations(code),
  PRIMARY KEY (role_id, operation_code)
);

CREATE TABLE tenant_memberships (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  role_id BIGINT NOT NULL REFERENCES roles(id),
  active BOOLEAN NOT NULL,
  expires_at TIMESTAMP NULL,
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
```

Here `role_operations` represents **role -> operation-based permission**, while `user_role_assignments` represents **user -> tenant-scoped role**. Do not use a global role to infer privileges across all tenants. If roles are defined per tenant, the schema needs `tenant_id` on roles with matching foreign keys so one tenant cannot alter another tenant's permissions.

A baseline grant query might look like:

```sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_memberships AS tm
  JOIN user_role_assignments AS ura
    ON ura.user_id = tm.user_id AND ura.tenant_id = tm.tenant_id
  JOIN role_operations AS ro ON ro.role_id = ura.role_id
  WHERE tm.user_id = :authenticated_user_id
    AND tm.tenant_id = :resource_tenant_id
    AND tm.active = TRUE
    AND ura.active = TRUE
    AND (ura.expires_at IS NULL OR ura.expires_at > CURRENT_TIMESTAMP)
    AND ro.operation_code = :server_operation
) AS has_operation_permission;
```

This is only a **baseline grant check**. `:resource_tenant_id` must be the verified tenant of the invoice; `:server_operation` must come from a trusted endpoint mapping, never verbatim from the request body. Conditions such as `createdBy`, `status`, `locked`, MFA, or `DENY` policies are still missing, so **do not rely solely on this SQL result to execute sensitive operations**.

## 7. TypeScript Example: Server-Side Operation Permission Evaluation

Example modeling several invoice operations. Roles and memberships are **server-verified** data; `invoice` is loaded from a trusted repository. The function returns only `ALLOW` or `DENY`, never mutating the database itself. In larger systems, this may live in a PDP or shared policy library.

```ts
type Operation =
  | "invoice:read"
  | "invoice:update-draft"
  | "invoice:submit"
  | "invoice:approve"
  | "invoice:export"
  | "invoice:refund";

type Role = "viewer" | "author" | "approver" | "reporter" | "refund_operator";

const ROLE_OPERATIONS: Readonly<Record<Role, readonly Operation[]>> = {
  viewer: ["invoice:read"],
  author: ["invoice:read", "invoice:update-draft", "invoice:submit"],
  approver: ["invoice:read", "invoice:approve"],
  reporter: ["invoice:read", "invoice:export"],
  refund_operator: ["invoice:read", "invoice:refund"],
};

type TenantMembership = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly TenantMembership[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  createdBy: string;
  version: number; // Record version for conditional updates.
  status: "draft" | "pending" | "approved" | "paid" | "cancelled";
  classification: "standard" | "restricted";
  locked: boolean;
}>;

type Context = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function authorizeInvoiceOperation(
  subject: Subject | null,
  operation: Operation,
  invoice: Invoice,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");

  // Only consider active roles within the invoice's real tenant.
  const hasOperation = subject.memberships.some(m =>
    m.active && m.tenantId === invoice.tenantId &&
    m.roles.some(role => ROLE_OPERATIONS[role]?.includes(operation) === true)
  );
  if (!hasOperation) return deny("OPERATION_NOT_GRANTED_FOR_TENANT");

  // Object and state rules must be evaluated after baseline grant.
  if (operation === "invoice:read") return { effect: "ALLOW" };

  if (operation === "invoice:update-draft" || operation === "invoice:submit") {
    if (invoice.createdBy !== subject.id) return deny("NOT_CREATOR");
    if (invoice.status !== "draft" || invoice.locked) {
      return deny("NOT_EDITABLE_DRAFT");
    }
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:approve") {
    if (invoice.status !== "pending" || invoice.locked) {
      return deny("NOT_PENDING");
    }
    if (invoice.createdBy === subject.id) return deny("SELF_APPROVAL_FORBIDDEN");
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:export") {
    if (invoice.classification === "restricted") return deny("RESTRICTED_EXPORT");
    if (!Number.isFinite(context.nowMs)) return deny("INVALID_TIME");
    const mfaAgeMs = context.verifiedMfaAtMs === null
      ? NaN : context.nowMs - context.verifiedMfaAtMs;
    if (!Number.isFinite(mfaAgeMs) || mfaAgeMs < 0 || mfaAgeMs > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  if (operation === "invoice:refund") {
    if (invoice.status !== "paid") return deny("NOT_PAID");
    // Illustrative condition only. Production must check limits,
    // refundable amount, payment method, and further approvals.
    return { effect: "ALLOW" };
  }

  // Never guess permissions for new operations or invalid runtime actions.
  return deny("UNKNOWN_OPERATION");
}
```

**Key points in this example:**

1. `ROLE_OPERATIONS` expresses which **operation types** a role grants, without automatically granting cross-tenant access.
2. `invoice:approve` is denied if the approver created the invoice, even when holding the `approver` role.
3. `invoice:export` requires fresh MFA and appropriate data classification, differing from `invoice:read`.
4. `invoice:refund` is a separate operation; allowing it in the sample function is **insufficient for real financial operations**, which also require limits, transaction state, duplicate-refund protection, and approval workflows.
5. The `Operation` type does not protect runtime data automatically. Validate action and policy inputs from routers, queues, or the network; casting invalid strings to `Operation` can break assumptions.

### 7.1. Sample Outcomes per Operation

```ts
const lan: Subject = {
  id: "usr_lan", active: true,
  memberships: [
    { tenantId: "T1", active: true, roles: ["approver"] },
    { tenantId: "T2", active: true, roles: ["viewer"] },
  ],
};

const inv: Invoice = {
  id: "INV-42", tenantId: "T1", createdBy: "usr_binh",
  version: 3, status: "pending", classification: "standard", locked: false,
};
const ctx: Context = { nowMs: Date.now(), verifiedMfaAtMs: null };

authorizeInvoiceOperation(lan, "invoice:read", inv, ctx);
// { effect: "ALLOW" }: approver in T1 has baseline read permission.

authorizeInvoiceOperation(lan, "invoice:approve", inv, ctx);
// { effect: "ALLOW" }: right tenant, pending, not self-approval.

authorizeInvoiceOperation(lan, "invoice:refund", inv, ctx);
// { effect: "DENY", reason: "OPERATION_NOT_GRANTED_FOR_TENANT" }.

authorizeInvoiceOperation(lan, "invoice:approve", { ...inv, tenantId: "T2" }, ctx);
// { effect: "DENY", reason: "OPERATION_NOT_GRANTED_FOR_TENANT" }.

authorizeInvoiceOperation(lan, "invoice:approve", { ...inv, createdBy: "usr_lan" }, ctx);
// { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" }.
```

In this example, `invoice:read` applies to all invoices in the tenant where `approver` is granted. If a product requires private invoices or project-level boundaries, **object-level rules (owner/ACL/project relation) must be added** before permitting `read`, `export`, or `refund`. Never treat this minimal example as a complete policy when data demands finer protection.

### 7.2. Mapping in an API Handler

```ts
// Pseudocode: authentication, invoices, audit, and transactions provided by app.
app.post("/tenants/:tenantId/invoices/:id/approve", requireAuth,
  async (req, res) => {
    const subject = await directory.loadVerifiedSubject(req.auth.userId);
    const invoice = await invoices.findWithinTenant(req.params.tenantId, req.params.id);
    if (!invoice) return res.sendStatus(404);

    const decision = authorizeInvoiceOperation(
      subject,
      "invoice:approve", // Fixed by endpoint; never taken from req.body.
      invoice,
      { nowMs: Date.now(), verifiedMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    auditAuthorization(req.auth.userId, invoice.id, "invoice:approve", decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Conditional write by tenant, status=pending, and version to prevent TOCTOU.
    const updated = await invoices.approveConditionally({
      invoiceId: invoice.id,
      tenantId: invoice.tenantId,
      expectedStatus: "pending",
      expectedVersion: invoice.version,
      approverId: req.auth.userId,
    });
    if (!updated) return res.sendStatus(409);
    return res.json(updated);
  });
```

**This is integration pseudocode**, not a standalone runnable application: the `version` property on `Invoice` and the repository must mirror the real database's optimistic concurrency mechanism. Write conditions must also prevent self-approval if `createdBy` changes or keep status/creator immutable within the transaction. If PIP/PDP cannot query decision data, the API must **fail closed**, never defaulting to allow.

## 8. Composite, Bulk, and Background Operations

### 8.1. Multi-Operation Workflows Cannot Be Replaced by One Permission

A workflow might consist of:

```text
invoice:read -> invoice:approve -> payment:execute -> invoice:export
```

Having `invoice:approve` does **not automatically grant** `payment:execute`. Each operation occurring at each step must be verified at that step for the executing principal (user or service account), resource, and matching policy. Steps may require **two different people** to preserve SoD.

Depending on architecture, a service may hold scoped permission to execute the next step, yet must never pass an unbounded `authorized=true` flag inside an event/queue in place of controlled evidence. Any forwarded delegation must bind action, resource, tenant, expiration, and service identity.

### 8.2. Bulk Operations: Action Permission Does Not Replace Per-ID Checks

Suppose `POST /invoices/bulk-approve` receives 20 invoices, one of which belongs to another tenant or was created by the user themselves. Checking `hasPermission(invoice:approve)` once upfront is **not enough**. Check scope/conditions per invoice:

```text
1. Authenticate subject and determine operation invoice:approve.
2. Fetch each invoice from a trusted source, querying only within allowed tenant scope.
3. For EACH invoice: check operation grant + owner/creator + status + policy.
4. If atomic mode: lacking permission on any item => reject entire batch.
5. If partial-success mode: execute only valid items, never expose details
   of forbidden items; record per-ID outcomes safely.
6. Enforce concurrency controls, auditing, and rate/quantity limits.
```

An `invoice:bulk-approve` permission **if separately defined** can protect the right to initiate bulk operations, yet must still not skip per-object `invoice:approve` checks when business policy requires them.

### 8.3. Operations in Background Jobs and Derived Resources

A report/export job may finish after a user has lost permission. Workers must enforce policy at execution time or rely on delegation proof with explicit scope and expiration, rather than trusting `canExport=true` supplied by the client or an earlier request. Exported files, thumbnails, caches, search indexes, and signed URLs are **derived resources** that also require suitable read/download permission models.

### 8.4. Do Not Confuse Operation Permissions with Letting Clients Choose Workflows

If a client sends JSON with `operation: "invoice:approve"` to a generic endpoint, the server must maintain an **allowlist of permitted operations on that endpoint** and use a controlled policy/dispatcher. Users must not invoke arbitrary actions merely because the application has an operations table. In particular, passing client method names into dynamic dispatch (e.g., `service[req.body.operation]`) easily creates unintended execution paths unless strictly allowlisted and authorized.

## 9. Operation and Permission Lifecycle Governance

New operations emerge as features are added. If roles use wildcards like `invoice:*`, adding `invoice:refund` can **automatically open refund access** to users who previously only needed read/edit rights. Therefore:

1. **Register operations in a catalog**, documenting resource, side effects, sensitivity, and enforcement points.
2. **Do not assign new operations to roles by default**, unless explicitly evaluated and approved.
3. **Review role–operation mappings**, especially roles granted to many tenants/users.
4. **Bind ABAC and SoD constraints** for sensitive operations: owner, state, limits, MFA, device, data region.
5. **Version policies**, run regression tests, and roll out in a controlled manner.
6. **Revoke when no longer needed**, updating tokens, caches, and active role/grant sessions per permission freshness requirements.
7. **Retire legacy operations on a roadmap**: remove mappings/entry points, migrate consumers, then retire definitions; missing operations must deny rather than falling back to broad permissions.

A seemingly minor rename like `invoice:update-draft` to `invoice:update` can widen update boundaries. Treat changing an operation's semantics as a policy change, not just a technical rename.

## 10. Auditing and Monitoring Operation-Based Decisions

Audits should log **business operations** rather than merely HTTP methods. Two `POST` requests could be `invoice:search` vs. `invoice:refund` with vastly different risk profiles.

```json
{
  "requestId": "req_640",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "operation": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "roleMatched": "approver",
  "grantMatched": true,
  "decision": "DENY",
  "reason": "SELF_APPROVAL_FORBIDDEN",
  "policyVersion": "invoice-operations-v3"
}
```

In this example, the role had the operation permission, yet was denied by **object-level/SoD policy**. `grantMatched=true` is not synonymous with `decision=ALLOW`. If no role matched, do not record a bogus `roleMatched`. Avoid logging access tokens, payment details, confidential content, or unnecessary personal data; audits must have proper access control and retention.

Useful operational signals include: frequency of sensitive operations per role/tenant; requests denied due to wrong tenant/owner; calls to unregistered operations; spikes in permits after modifying role mappings; discrepancies between PDP decisions and actual PEP actions; errors from stale permission caches or missing rules.

## 11. Test Matrix for Operation-Based Permissions

Testing must verify not only the role–permission table, but also the **mapping operation -> entry point -> policy -> real data**:

| Test case | Condition | Expected |
| --- | --- | --- |
| Valid read | `viewer` in T1 calls `invoice:read` in T1 | **ALLOW** if object rule passes |
| View cannot approve | `viewer` calls `invoice:approve` | **DENY** |
| Author edits draft | `author` edits own draft invoice | **ALLOW** |
| Author edits approved invoice | Has `update-draft` but status is `approved` | **DENY** |
| Valid approver approval | Approver role, pending, different creator, right tenant | **ALLOW** |
| Self-approval | Approver is also creator | **DENY** |
| Wrong tenant | Approver T1 tries to approve T2 invoice | **DENY** |
| Inactive account | Has role but user is disabled | **DENY** |
| Refund with read only | Viewer/author calls `invoice:refund` | **DENY** |
| Refund wrong state | Refund operator calls refund on draft invoice | **DENY** |
| Restricted export | Reporter has export, but invoice is restricted | **DENY** |
| Failed MFA | Reporter exports without/with stale MFA | **DENY** |
| POST yet read-only | `POST /invoices/search` has explicit search operation | Does not imply write or approve permission |
| Spoofed client operation | Client sends `operation=invoice:read` to approve route | Server still checks `invoice:approve` |
| New action | Adds `invoice:refund` unassigned to roles | **DENY** by default |
| Bypass UI HTTP | Calls API directly when Approve button is hidden | Does not bypass PEP |
| GraphQL/worker vs. REST | Same operation via another entry point | Consistent policy enforced |
| Unauthorized PATCH fields | Update payload includes `tenantId`, `approvedBy`, `paidAt` | Unauthorized fields unchanged |
| Mixed-tenant bulk-approve | List includes item outside tenant | Unauthorized item not approved |
| Self-approval in bulk-approve | One item created by actor | Rejects item/batch per policy |
| Revoked role | Old token/cache still holds role | Does not use permit past revocation validity |
| PIP/PDP timeout | Cannot retrieve membership or policy | **Fail closed**, no operation executed |
| TOCTOU | State changes between check and commit | Conditional update/transaction prevents wrong outcome |
| Created export | Downloading file via separate URL/download | Checks artifact permission and policy validity |

Use **unit tests** for the operation catalog, role mappings, and authorization functions with fixed inputs; **integration tests** calling real endpoints, GraphQL, workers, repositories, and storage; and **negative tests** confirming no unauthorized reads/writes happen on error. When adding an operation, test at least one **granted** role and one **ungranted** role, alongside tenant and object conditions.

### Scenario Exercise

In tenant `T1`, Lan has role `approver` with `invoice:read` and `invoice:approve`. Binh has role `author` with `invoice:read`, `invoice:update-draft`, and `invoice:submit`. Invoice `A` was created by Binh in `T1` and is `pending`; invoice `B` was created by Lan in `T1` and is `pending`; invoice `C` belongs to `T2` and is `pending`. Nobody has `invoice:refund` permission.

**Questions:** Can Lan (1) approve `A`, (2) approve `B`, (3) approve `C`, (4) refund `A`? Can Binh (5) edit `A` once it is `pending`?

**Answers:** (1) **ALLOW**: has operation permission, right tenant, `pending`, not creator. (2) **DENY**: violates anti-self-approval rule. (3) **DENY**: `T1` role does not apply in `T2`. (4) **DENY**: lacks `invoice:refund` and invoice is not `paid`. (5) **DENY**: `invoice:update-draft` only allows editing while `draft`, not `pending`. These decisions illustrate that **operation-based permission is a necessary condition, not a sufficient one**.

## 12. Key Takeaways

- **Operation-based permissions** split access by clear business operations, such as `read`, `approve`, `refund`, `export`, instead of an overly broad `manage` permission.
- **Operations differ from HTTP methods and roles:** the server maps each endpoint/job/command to a fixed action; roles only supply baseline permissions.
- **Authorization must evaluate subject, operation, resource, and context**, including tenant, object-level rules, business state, SoD, and ABAC/MFA conditions.
- **New operations are denied by default;** changing role mappings or operation semantics must undergo review, versioning, and regression testing.
- **Workflows/bulks/background jobs require checks at every execution point**, never relying on a single generic boolean for all IDs or subsequent business steps.
- **Auditing and testing both decisions and actual outcomes** uncover IDOR/BOLA, spoofed operations, mass assignment, tenant mismatches, stale caches, and API paths bypassing the PEP.
