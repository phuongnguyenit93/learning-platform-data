# Function-level API check: Verifying permission to invoke each API function

A SaaS application exposes `GET /invoices/INV-42` for employees to view invoices and `POST /invoices/INV-42/approve` for designated approvers. Both endpoints require the caller to log in. An employee holding permission to **read invoices** directly calls the approve endpoint using an HTTP tool, and if the backend only checks whether the token is valid, the invoice can be approved without authority. Hiding the **Approve** button in the UI cannot stop that HTTP request.

**Function-level API check** verifies whether **a subject is permitted to execute the function/action provided by an endpoint or use case**. The central question is not just "who is calling?" but "given this identity, permissions, tenant, and current context, is this caller allowed to **invoke function** `invoice:approve`?" This control prevents **Broken Function Level Authorization (BFLA)**: an API letting an insufficiently privileged user invoke a function that should be restricted.

This topic belongs to the **API authorization** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The module teaches **subject – action – resource – context** authorization, separating authentication from authorization decisions, combining RBAC/ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access path testing. Function-level checks are a **mandatory layer, not the entirety of authorization**: holding permission to call `invoice:approve` still requires checking permission to approve the **specific invoice** and business conditions.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **authentication**, **function-level**, **object-level**, **field-level authorization**, and business state checks.
2. Identify the **canonical action** of each HTTP endpoint, GraphQL mutation, RPC, batch, job, and administrative function.
3. Build a **role/permission × action × tenant/context** matrix applying default deny for ungranted functions.
4. Design **server/service-side PEPs** and **PDPs** verifying function permissions before processing side effects or returning data.
5. Prevent BFLA caused by changing HTTP method/path, route aliases, internal/admin endpoints, stale roles, token scopes, or hiding functions only in the UI.
6. Combine function-level checks with per-object, field, tenant, MFA, maker-checker, and atomic write conditions.
7. Design positive/negative tests across HTTP and service paths, audit decisions, and handle errors fail-closed.

## 2. What does a function-level check protect?

An API typically exposes distinct **business capabilities**, even when operating on the same resource:

| Illustrative endpoint | Server-defined canonical action | Who might be granted under sample policy? |
|---|---|---|
| `GET /invoices/:id` | `invoice:read` | `invoice_viewer`, `finance_editor`, `finance_approver` in scope |
| `GET /invoices` | `invoice:list` | Users allowed to view list, with per-row object policy |
| `POST /invoices` | `invoice:create` | Users permitted to create in tenant/collection |
| `PATCH /invoices/:id` | `invoice:update` | `finance_editor` on editable invoices |
| `POST /invoices/:id/approve` | `invoice:approve` | Approver with dedicated permission satisfying SoD/approval |
| `POST /invoices/:id/refund` | `invoice:refund` | Refund processor with permission and required step-up |
| `POST /invoices/export` | `invoice:export` | Users allowed to export data, with row/field restrictions |
| `GET /exports/:jobId/download` | `export:download` | Actor allowed to download the exact job/file and tenant |
| `POST /admin/users/:id/roles` | `user_role:assign` | Administrators granted tenant-scoped role management |

A `viewer` role permitted `invoice:read` **must not imply** `invoice:update` or `invoice:approve`. Permission `invoice:update` also does not grant `invoice:refund` merely because both use POST/PATCH and modify data.

### How does BFLA differ from BOLA/IDOR?

**Broken Function Level Authorization (BFLA)** occurs when a user **is not permitted to use a function** yet succeeds in invoking it. **Broken Object Level Authorization (BOLA)** occurs when they **may use the function** yet access an unauthorized **specific object**.

| Scenario | Primary flaw |
|---|---|
| Viewer calls `POST /invoices/INV-42/approve` and approves it | **BFLA:** lacks permission `invoice:approve` |
| Authorized approver approves `INV-99` belonging to another user/tenant | **BOLA:** missing object-level permission check |
| Approver approves an invoice they created despite maker-checker ban | **ABAC/workflow condition:** missing separation of duties |
| Viewer receives `bankAccount` in `GET /invoices/INV-42` | **Field-level:** discloses restricted field |
| Caller sends `tenantId=other` to invoke function in another tenant | **Tenant isolation:** wrong role/action/resource scope |
| API accepts valid token without checking action | **Authentication misused in place of authorization** |

These flaws can occur **simultaneously**. An approval endpoint needs function permission, object authorization, tenant, state, SoD, assurance, and token validity; skipping even one condition can cause privilege escalation.

## 3. Paths that expose privileged functions

A team might guard UI menus yet miss certain entry points:

```http
POST /invoices/INV-42/approve
POST /api/v1/admin/invoices/INV-42/approve
PATCH /invoices/INV-42?status=approved
POST /graphql
POST /internal/approve-invoice
POST /jobs/approve-invoices
```

These are not necessarily real routes in a single product. The list illustrates **entry points that can produce equivalent impact**: legacy routes, admin aliases, mass assignment into `status`, GraphQL mutations, internal RPCs, and job queues. If one path has a guard and another calls the repository directly, function-level authorization remains vulnerable.

A dangerous pattern:

```ts
// WRONG: frontend hid the button, service trusts caller.
async function approveInvoice(id: string) {
  await db.invoices.update(id, { status: "approved" });
}
```

If an HTTP handler forgets a permission check, any logged-in user can trigger the side effect. Even if the controller checks roles, a worker or GraphQL resolver might call that function bypassing the controller.

**Proper design:** protect the **business use case** `approveInvoice` on the server, making caller identity and authorization context explicit. Every entry point producing the `approve` effect must pass through the checkpoint or a verified equivalent mechanism.

## 4. Canonical action: what the endpoint does matters more than the HTTP verb

`GET` usually reads and `POST` usually creates/executes commands, yet **HTTP verbs are insufficient to determine permissions**:

- `POST /invoices/search` is still read/search, potentially needing `invoice:search` and field/filter policies.
- `POST /invoices/:id/approve` is `invoice:approve`, never permitted via `invoice:update` if policy separates both actions.
- `GET /exports/:id/download` yields sensitive data; requires `export:download` and file-level permissions.
- `POST /users/:id/reset-mfa` affects account/assurance, not ordinary user profile updates.
- `PATCH /invoices/:id` must not accept `{"status":"approved"}` if `status` may change only via approve.

Define a stable, auditable **permission catalog**:

```text
invoice:list
invoice:read
invoice:create
invoice:update
invoice:approve
invoice:refund
invoice:export
export:download
user_role:assign
```

Roles map to scoped permissions, such as `finance_approver@alpha`. Never use role-name checks like `role.includes("admin")` or `role >= 3` instead of explicit policies. An `admin` role in tenant `alpha` must not automatically operate in tenant `beta` or on platform-wide functions.

### New functions must be denied by default

When adding `POST /invoices/:id/write-off`, if `invoice:write_off`, eligible grantees, tenant constraints, object checks, and tests are not yet defined, **the function must not open automatically to all logged-in users**. A registry missing an action must return `Deny` or fail build/deploy per policy, never `return true` when the action is unknown.

## 5. Function-level decisions based on subject–action–resource–context

For `POST /invoices/INV-42/approve`, illustrative conditions:

```text
Subject:
  actor.id = "finance:mai"
  actor.active = true
  actor.roles["alpha"] = ["finance_approver"]
Action:
  invoice:approve               // selected by use case/route
Resource:
  invoice:INV-42                // resolved from DB
  invoice.tenantId = "alpha"
Context:
  activeTenantId = "alpha"      // membership verified
  sessionValid = true
  mfaFresh = true              // if approve policy requires it

Permit when:
  authenticated AND activeMemberOfAlpha
  AND hasPermission(finance:mai, alpha, invoice:approve)
  AND resource.tenant == alpha
  AND canApproveThisInvoice(finance:mai, INV-42)
  AND invoice.status == submitted
  AND invoice.createdById != finance:mai  // maker-checker if applicable
  AND requiredAssuranceSatisfied
  AND noOverridingDeny
```

**Function-level permission** is often checked before more expensive resource conditions, yet **optimization order never replaces final conditions**. You cannot `Permit` `invoice:approve` once and skip object state, owner/ACL, fields, or tenant. With distributed PDPs and sources, services need clear contracts on membership/ACL freshness and `Indeterminate` handling when attributes cannot be fetched.

### Scope: having a role does not mean calling every function

An actor might be an approver only for cost center `CC-7`, or only for refunds below a threshold. RBAC defines base permission groups; ABAC adds:

| Attribute | Example rule |
|---|---|
| **Tenant/organization** | Approve only within tenant `alpha` where actor holds active membership |
| **Department/cost center** | `invoice.costCenter` falls within approver's scope |
| **Amount** | Refunds above threshold require a higher approval tier |
| **Resource state** | Approve only invoices in `submitted` state |
| **Session assurance** | Fund transfers/role-granting requests require MFA/step-up |
| **Separation of duties** | Cannot approve invoices created by oneself |
| **Environment/time** | Break-glass functions require explicit approval and time bounds |

Permission `invoice:approve` can be a **necessary yet insufficient condition**. If cost center, state, or mandatory step-up cannot be verified, never treat the role as an excuse to "temporarily allow".

## 6. Building a role × function × tenant matrix

Suppose the product has tenant-scoped roles:

| Function | Viewer | Editor | Approver | Tenant user admin |
|---|---:|---:|---:|---:|
| `invoice:list` / `invoice:read` | Yes | Yes | Yes | Policy-dependent |
| `invoice:create` | No | Yes | Policy-dependent | Not by default |
| `invoice:update` | No | Yes | Policy-dependent | Not by default |
| `invoice:approve` | No | No | Yes | Not by default |
| `invoice:refund` | No | No | Not by default | Not by default |
| `invoice:export` | No | Conditional | Conditional | Not by default |
| `user_role:assign` | No | No | No | Yes, but must restrict target roles |

This table is **an illustrative policy only**, not a universal default for every SaaS. Even after defining role–permissions, you must enforce **tenant scope**, object policies, fields, state, and context.

Key principles:

1. **Least privilege:** each role holds only the functions it needs; user admins do not automatically gain refund rights.
2. **Deny by default:** lacking a permission means disallowed, including unmapped actions.
3. **Separation of duties:** creation and approval roles can be separated, alongside per-record maker–checker rules.
4. **Tenant-scoped roles:** `approver@alpha` never turns into `approver@beta`.
5. **Policy review:** adding one permission to a role can unlock numerous endpoints; impact reviews and regression tests are required.

## 7. PEP–PDP–PIP–PAP: who decides and who blocks?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API adapter / PEP
    participant S as InvoiceService / PEP
    participant I as PIP: identity, entitlement, invoice
    participant D as PDP
    participant DB as Database
    C->>E: POST /invoices/INV-42/approve
    E->>E: Authn token/session; map action=invoice:approve
    E->>S: approveInvoice(verifiedContext, INV-42)
    S->>I: Load actor, tenant role, authoritative invoice
    I-->>S: Trusted attributes / version
    S->>D: Decide(actor, invoice:approve, invoice, context)
    D-->>S: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit and obligations enforceable
        S->>DB: Conditional approve by tenant, state, version, SoD
        DB-->>S: Committed / no match
        S-->>E: Success or safe conflict
    else No Permit
        S-->>E: Deny or require step-up
    end
    E-->>C: Response leaking no unauthorized data
```

- **PEP (Policy Enforcement Point):** checks and enforces on the server. Gateways/controllers can block early, while services hold the checkpoint before business logic so other callers cannot bypass.
- **PDP (Policy Decision Point):** evaluates permissions and policy conditions; distinct from JWT verification.
- **PIP (Policy Information Point):** supplies subject status, memberships, roles, resource metadata, ACLs, and session assurance from authoritative sources.
- **PAP (Policy Administration Point):** governs the permission catalog, role mappings, admin ceilings, approval policies, and versioning/rollout.

Services may call an internal PDP or an external policy engine. Regardless of placement, **callers must never self-assign `Permit`**; if the PDP times out, lacks attributes, or cannot evaluate, the PEP must fail closed.

## 8. Function catalog and protecting entry points

To avoid overlooking endpoints, maintain a **catalog mapping entry point → canonical action → service operation → authz requirements**. Update this table when adding APIs and verify it automatically at an appropriate level.

```ts
// Example registry for review/test coverage; not a complete router.
const API_OPERATIONS = [
  {
    transport: "REST",
    entry: "GET /invoices/:invoiceId",
    action: "invoice:read",
    serviceMethod: "InvoiceService.getInvoice",
  },
  {
    transport: "REST",
    entry: "POST /invoices/:invoiceId/approve",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "GraphQL",
    entry: "Mutation.approveInvoice",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "RPC",
    entry: "InvoiceAdmin.Approve",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "Queue",
    entry: "invoice.approval-requested",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
] as const;
```

**A catalog alone does not create enforcement.** You must verify that every actually implemented route/RPC/message handler guards the right action or invokes a protected service method. Routes/handlers missing an action mapping must deny by default or fail release checks. Entry points sharing an impact must apply equivalent permission standards rather than relaxing requirements on GraphQL or internal APIs.

### Bypass vectors when relying on URL patterns alone

- **Route aliases and versioning:** `/v1/approve` still active after `/v2/approve` ships must carry equivalent guards.
- **Method variations:** one URL supporting `GET`, `POST`, `PATCH`, or method overrides; never match URL patterns while ignoring methods.
- **Trailing slashes/case/URL normalization:** routers, reverse proxies, and auth middleware may normalize differently; align routing and mapping.
- **Bulk/action parameters:** `POST /invoices/bulk` with `action=approve` cannot be checked using list-only permission.
- **Administrative routes:** endpoints named `/admin` must verify server-side function permissions, not just the presence of `admin` in the path.
- **CORS/preflight:** `OPTIONS` and CORS policies do not grant permission for real business requests; preflight success never implies `POST` is permitted.
- **Incomplete API docs:** OpenAPI/GraphQL schemas help inventorying yet **are not proof** that every live route has a guard.

### Enforce at the service, not only via controller annotations

A `@RequiresRole("approver")` decorator placed on a REST controller can be bypassed by a GraphQL resolver. Making `InvoiceService.approveInvoice` the mandatory gate and preventing repositories from letting callers directly set `status=approved` keeps policies shared across entry points. Combine module visibility, code reviews, architectural tests, and DB policies so no easy-to-call `approveUnsafe` helper is exposed.

## 9. TypeScript: Function-level PDP model with explicit bounds

The snippet below builds policies for **`invoice:read`, `invoice:update`, and `invoice:approve`**, along with `invoice:export` and `user_role:assign`. This is an educational example of **function-level authorization decisions**; user metadata, memberships, and sessions must be verified by the PIP/identity service before entering these functions.

### 9.1. Facts required for a decision

```ts
const KNOWN_ACTIONS = [
  "invoice:read",
  "invoice:update",
  "invoice:approve",
  "invoice:export",
  "user_role:assign",
] as const;

type Action = (typeof KNOWN_ACTIONS)[number];
type Effect = "Permit" | "Deny" | "Indeterminate";
type Decision = Readonly<{ effect: Effect; reason: string }>;

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  // Memberships, permissions, and limits returned by authoritative PIP.
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  maxApprovalAmountMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedContext = Readonly<{
  subjectId: string;
  tenantId: string;
  sessionValid: boolean;
  tokenActions: readonly Action[]; // action ceiling verified by issuer/gateway
  mfaVerifiedAtMs?: number;
  nowMs: number;
  requestId: string;
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  createdById: string;
  assignedApproverId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  version: number;
}>;

const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });
const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const indeterminate = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });

function isKnownAction(action: string): action is Action {
  return (KNOWN_ACTIONS as readonly string[]).includes(action);
}

function hasRecentMfa(ctx: VerifiedContext): boolean {
  const at = ctx.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(ctx.nowMs) && at <= ctx.nowMs &&
    ctx.nowMs - at <= 5 * 60_000;
}
```

`tokenActions` here is an **additional ceiling** alongside application permissions. If the system uses OAuth scopes with different names, map verified scopes cleanly to action ceilings rather than loosely comparing raw strings. A token carrying `invoice:approve` **does not grant** that entitlement to the subject if the PIP does not grant it.

### 9.2. Checking function permission

```ts
function decideFunctionAccess(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  action: string,
): Decision {
  if (!isKnownAction(action)) return deny("unknown_function");

  if (!subject.id || !ctx.subjectId || !ctx.tenantId ||
      !Number.isFinite(ctx.nowMs) ||
      !Array.isArray(subject.memberTenantIds))
    return indeterminate("missing_identity_or_context_attribute");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.subjectId)
    return deny("invalid_subject_or_session");

  if (!subject.memberTenantIds.includes(ctx.tenantId))
    return deny("not_active_member_in_tenant");

  const granted = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(granted) || !Array.isArray(ctx.tokenActions))
    return indeterminate("function_entitlements_unavailable");

  if (!granted.includes(action))
    return deny("function_permission_missing");

  // Never let broad/missing token scopes substitute for app permissions.
  if (!ctx.tokenActions.includes(action))
    return deny("token_action_ceiling");

  if (action === "invoice:approve" && !hasRecentMfa(ctx))
    return deny("recent_mfa_required");

  return permit("function_permission_satisfied");
}
```

This function returns **function-level Permit**, which is **not sufficient** to approve an invoice. The PEP must subsequently invoke object/workflow policies. Missing or schema-invalid mandatory facts from the PIP must be caught by a **runtime validator**; TypeScript types do not protect you if an external service returns malformed JSON. `Indeterminate` must be treated by the PEP as disallowing side effects, never "trying a default action".

### 9.3. Checking object and workflow when action is approve

```ts
function decideInvoiceApprovalObject(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  invoice: Invoice,
): Decision {
  if (!invoice.id || !invoice.tenantId ||
      !invoice.createdById || !invoice.assignedApproverId ||
      !Number.isSafeInteger(invoice.version) || invoice.version < 0 ||
      !Number.isSafeInteger(invoice.amountMinor) || invoice.amountMinor < 0)
    return indeterminate("invoice_attributes_unavailable");

  if (invoice.tenantId !== ctx.tenantId)
    return deny("invoice_tenant_mismatch");
  if (invoice.status !== "submitted")
    return deny("invoice_not_submitted");
  if (invoice.assignedApproverId !== subject.id)
    return deny("not_assigned_approver");
  if (invoice.createdById === subject.id)
    return deny("maker_checker_violation");

  const limit = subject.maxApprovalAmountMinorByTenant[ctx.tenantId];
  if (!Number.isSafeInteger(limit) || limit < 0)
    return indeterminate("approval_limit_unavailable");
  if (invoice.amountMinor > limit)
    return deny("amount_exceeds_authorized_limit");

  return permit("invoice_approval_object_conditions_satisfied");
}
```

**Note:** Both checks are necessary. A subject assigned as approver of INV-42 who **lacks** `invoice:approve` is still blocked. A user holding `invoice:approve` who is not assigned or whose invoice is already approved is also blocked. Expressing limits in **minor currency units** avoids floating-point comparison bugs, though multi-currency products also need policies verifying currency/exchange rates and matching limits; never assume all currencies share the same units.

## 10. Service PEP: protecting approve across every call path

A service method is the right place to enforce **function permissions before business commits**. The adapters below are pseudocode: responsibility for identity verification, PIP, repository, transactions, and auditing belongs to the concrete system.

```ts
interface InvoicePip {
  loadSubject(subjectId: string): Promise<SubjectFacts | null>;
}

interface InvoiceRepository {
  findWithinTenant(
    invoiceId: string, tenantId: string,
  ): Promise<Invoice | null>;

  // DB predicate enforces tenant, approver, creator, status, amount, and version.
  approveIfStillAuthorized(input: {
    invoiceId: string;
    tenantId: string;
    approverId: string;
    maxAmountMinor: number;
    expectedVersion: number;
  }): Promise<"approved" | "not_updated">;
}

interface AuthorizationAudit {
  recordDecision(input: {
    actorId: string;
    tenantId: string;
    invoiceId: string;
    requestId: string;
    action: "invoice:approve";
    functionDecision: Decision;
    objectDecision?: Decision;
  }): Promise<void>;
  recordOutcome(input: {
    requestId: string;
    invoiceId: string;
    outcome: "approved" | "not_updated";
  }): Promise<void>;
}

type ApproveResult =
  | { kind: "approved" }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseInvoiceId(value: unknown): string | null {
  return typeof value === "string" &&
    /^INV-[0-9]{1,12}$/.test(value) ? value : null;
}

class InvoiceService {
  constructor(
    private readonly pip: InvoicePip,
    private readonly repository: InvoiceRepository,
    private readonly audit: AuthorizationAudit,
  ) {}

  async approveInvoice(
    ctx: VerifiedContext,
    candidateInvoiceId: unknown,
  ): Promise<ApproveResult> {
    const id = parseInvoiceId(candidateInvoiceId);
    if (!id || !ctx.subjectId || !ctx.tenantId || !ctx.sessionValid)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    try {
      subject = await this.pip.loadSubject(ctx.subjectId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };

    // Action set by service method; client cannot pick a weaker action.
    const functionDecision = decideFunctionAccess(
      subject, ctx, "invoice:approve",
    );
    if (functionDecision.effect !== "Permit") {
      try {
        await this.audit.recordDecision({
          actorId: ctx.subjectId, tenantId: ctx.tenantId,
          invoiceId: id, requestId: ctx.requestId,
          action: "invoice:approve", functionDecision,
        });
      } catch { /* no side effects occurred; audit failure must be monitored */ }
      return { kind: "denied" };
    }

    let invoice: Invoice | null;
    try {
      invoice = await this.repository.findWithinTenant(id, ctx.tenantId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!invoice) return { kind: "not_found_or_denied" };

    const objectDecision = decideInvoiceApprovalObject(subject, ctx, invoice);
    try {
      await this.audit.recordDecision({
        actorId: ctx.subjectId, tenantId: ctx.tenantId,
        invoiceId: invoice.id, requestId: ctx.requestId,
        action: "invoice:approve", functionDecision, objectDecision,
      });
    } catch {
      // Example mandates audit before executing approve.
      return { kind: "unavailable" };
    }
    if (objectDecision.effect !== "Permit")
      return { kind: "denied" };

    const maxAmountMinor =
      subject.maxApprovalAmountMinorByTenant[ctx.tenantId];
    try {
      const update = await this.repository.approveIfStillAuthorized({
        invoiceId: invoice.id, tenantId: ctx.tenantId,
        approverId: subject.id, maxAmountMinor,
        expectedVersion: invoice.version,
      });
      await this.audit.recordOutcome({
        requestId: ctx.requestId, invoiceId: invoice.id,
        outcome: update === "approved" ? "approved" : "not_updated",
      });
      return update === "approved"
        ? { kind: "approved" } : { kind: "conflict" };
    } catch {
      // If DB committed and outcome audit failed, business result needs
      // reconciliation/idempotency; never blindly retry approval.
      return { kind: "unavailable" };
    }
  }
}
```

### Why should the service check even if middleware also has guards?

Because `InvoiceService.approveInvoice` may be invoked from an HTTP controller, GraphQL resolver, RPC, and worker. If only the REST controller has `@Roles("approver")`, other paths risk bypassing it. Inside the service, **action is the constant `invoice:approve`** and all callers pass through identical checks. The repository also preserves safe predicates to prevent unauthorized updates during concurrent data changes.

**Trust boundary:** `VerifiedContext` must be constructed by a factory/middleware accepting only authenticated data, never exposing a constructor allowing callers to pass self-declared `{sessionValid:true, tokenActions:["invoice:approve"]}`. For service-to-service calls, verify service identity and dedicated grants/system permissions; the sample code assumes an authenticated user and must not be used to self-grant privileges to service accounts.

## 11. SQL: ensuring approve affects only valid records

After the service obtains `Permit` for both `invoice:approve` **and** the object policy, the SQL statement must still constrain object, tenant, assignee, status, maker-checker, limit, and version:

```sql
-- Illustrative PostgreSQL syntax. Parameters originate from PEP/PIP/server.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :verifiedApproverId,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :resolvedInvoiceId
  AND i.tenant_id = :verifiedTenantId
  AND i.assigned_approver_id = :verifiedApproverId
  AND i.created_by_id <> :verifiedApproverId
  AND i.status = 'submitted'
  AND i.amount_minor <= :authorizedMaxAmountMinor
  AND i.version = :expectedInvoiceVersion
RETURNING i.id, i.tenant_id, i.version;
```

Function conditions for `invoice:approve` (role/permission/token scope) and MFA were already checked by PDP/PEP prior to SQL; the DB does not know them unless entitlements live in the database. **Zero rows updated is not success**; it can happen because the invoice changed state, owner/assignee changed, or the version went stale.

### Preventing time-of-check to time-of-use (TOCTOU)

```text
T1  PEP/PDP: Mai has invoice:approve and is approver of INV-42.
T2  Someone else reassigns the approver or cancels invoice INV-42.
T3  Mai sends/resumes the approve command based on T1's decision.
```

If the statement only checks `WHERE id=:id`, Mai could approve improperly. Predicates on `assigned_approver_id`, `status`, and `version` at write time cause the operation to fail if important changes committed concurrently. When permissions/roles reside in another service, the DB transaction cannot lock those roles on its own; you need **entitlement revisions, consistency windows, or re-checks** matching your risk policy. Above all, never automatically retry under stale permissions when a conditional update fails.

### A SQL statement can be row-safe yet still function-level broken

The statement above blocks many BOLA/workflow variants yet **does not prove** the caller holds permission `invoice:approve`. If a service account can call the repository directly with a chosen `verifiedApproverId`, **architectural BFLA** still exists. Therefore an unbypassable service PEP, properly scoped API credentials, least-privilege DB rights, and testing internal callers are all necessary.

## 12. REST entry points: URL, HTTP method, JSON body, and aliases

An API must not rely solely on whether the client used the "right route" or "right HTTP method." Defenses belong at the use-case boundary with a **server-determined action**.

### 12.1. Swapping methods or calling legacy endpoints

Suppose `POST /invoices/:id/approve` exists alongside an old route `PATCH /invoices/:id/status` accepting `{"status":"approved"}`. If the new route checks `invoice:approve` while the old route checks only `invoice:update`, an actor allowed to rename invoices could escalate to approving them.

The solution is separating workflow state-transition fields from ordinary patches and **routing all approval paths through the `approveInvoice` use case**. For legacy APIs that cannot yet be removed, add equivalent guards and test both paths. Never protect only URLs containing `admin` or `approve`: sensitive actions can sit behind less obvious routes.

### 12.2. Mass assignment and property-level checks

```ts
// WRONG: ordinary update writes every attribute sent by the client.
await invoiceRepository.update(req.params.id, { ...req.body });
```

A body like the following can bypass function-level control if the handler permits `invoice:update` yet writes business status:

```json
{
  "description": "This month's expenses",
  "status": "approved",
  "approvedBy": "user:mai",
  "tenantId": "other"
}
```

**Separate DTO allowlists** per action. `invoice:update` edits only permitted fields (e.g., `description` prior to submission). `status=approved` changes only through `invoice:approve` with dedicated workflow/SoD; `approvedBy` comes from verified identity, `tenantId` comes from the resource. This is where **function-level and write-field permissions meet**.

### 12.3. HTTP status is not the sole security outcome

When lacking function permission, typically return `403 Forbidden` if authenticated; when credentials are missing or invalid, `401 Unauthorized` per authentication contract. For unauthorized IDs, some products choose `404` to avoid disclosing existence. When PIP/PDP is unavailable, `503` or an appropriate internal error is better than claiming the user lacks permission, and **never perform side effects**.

Do not disclose "You are not the approver of INV-42 owned by Bob" to an actor unauthorized to see owner/Bob. Keep detailed reason codes in protected audits and keep client messages appropriately minimal.

## 13. GraphQL, gRPC, WebSockets, and non-traditional HTTP APIs

### GraphQL mutations must use business actions

```graphql
mutation ApproveInvoice {
  approveInvoice(invoiceId: "INV-42") {
    id
    status
  }
}
```

GraphQL resolvers can execute directly from the schema without passing through REST controller annotations:

```ts
// Pseudocode: ctx is built by GraphQL middleware from verified authn.
const resolvers = {
  Mutation: {
    approveInvoice: async (
      _parent: unknown,
      args: { invoiceId: string },
      ctx: GraphqlContext,
    ) => {
      const verified = await buildVerifiedContextFromGraphql(ctx);
      return invoiceService.approveInvoice(verified, args.invoiceId);
    },
  },
};
```

The resolver must call the same PEP-protected service. **GraphQL schema/introspection** only describes capabilities; knowing a mutation name is not permission to invoke it. Aliases, fragments, persisted queries, and nested resolvers must also never circumvent policy. GraphQL read queries must apply function-level `invoice:read`/`invoice:list` alongside object/field restrictions; a permitted query does not grant all nested nodes inside.

### gRPC and internal REST

`InvoiceAdmin.Approve` may be an RPC for internal services, yet the word "internal" is not an exemption. Resource-owning services must:

- Authenticate **caller service identity**, audience/credential, and RPC scope.
- Distinguish actors using **system** privileges from users authorized **on-behalf-of**.
- Verify `invoice:approve` permission of the appropriate actor/principal **against the real tenant and invoice**.
- Never treat `X-User-Id` or `X-Tenant-Id` forwarded by an upstream client as trusted context; gateways must strip/overwrite spoofed headers or use verified credentials/attestation.

**Confused deputy** arises when a service holding broad technical privileges is tricked into calling a function on behalf of an under-privileged user. Service B must verify permissions by resource/action, not merely accept that service A authenticated.

### WebSockets and subscriptions

Do not check permissions only at WebSocket connect time. A single connection can receive multiple commands, such as `approveInvoice` or `subscribeInvoiceEvents`. Authorize **each command/subscription action**, tenant/object scope, credential state, and re-check when memberships/roles are revoked per freshness commitments. Being permitted to subscribe to notifications does not imply permission to send an approve command over the socket.

## 14. Admin APIs, role-granting permissions, and preventing escalation

Function-level checks are especially critical on administrative APIs such as:

```http
POST /admin/tenants/alpha/users/U7/roles
POST /admin/tenants/alpha/settings
POST /support/impersonations
POST /admin/system/jobs/replay
POST /admin/keys/rotate
```

A tenant admin may hold `user_role:assign` within tenant `alpha` yet **must not automatically be allowed to assign any role**. Allowing assignment of `platform_superadmin` lets the actor escalate privileges through an API meant merely to "manage users".

### Permission to call the function differs from permission over its parameters

For `user_role:assign`:

```text
CanAssignRole(actor, targetUser, targetRole, tenant) when:
  actor is authenticated, session/assurance valid
  AND actor has user_role:assign in tenant
  AND tenant exists, is active, and within actor's scope
  AND targetUser is eligible to be managed within tenant
  AND targetRole is in the allowlist of roles actor may grant
  AND targetRole does not exceed actor's grant ceiling/privileges
  AND no SoD, approval, or dual-control violation occurs
```

Never infer "does not exceed" by comparing role names or IDs; require policies defining **delegable role sets**, administrative tiers, tenant scope, and sensitive rights. Some organizations allow admins to assign roles they do not hold directly themselves, yet only when governance policy explicitly permits it with proper approvals.

### Impersonation, break-glass, support, and maintenance

Holding `support:impersonate` does not mean support can read everything. Starting a session requires function permission, actor/target/tenant/ticket/approval; every subsequent action is bounded by impersonation policy **and** target permissions. Break-glass needs separate actions/credentials/TTLs/approvals/audits—never `if (role === "admin") allow` to drop all constraints.

## 15. Batch, queues, exports, and downloads are separate functions

### Batch actions and dynamic commands

```http
POST /invoices/bulk
Content-Type: application/json

{
  "operation": "approve",
  "ids": ["INV-42", "INV-99"]
}
```

Batch handlers must not check generic `invoice:list` or `invoice:update` for all operations. Map `operation=approve` to **canonical `invoice:approve`**, check function permission, and then check **each invoice** or equivalent SQL. If one invoice cannot be approved, policy must state **all-or-nothing** vs. **authorized subset** and avoid leaking metadata via partial responses. Never let clients send unknown action strings that hit a broad default handler.

### Queues/workers are not exempt from function-level checks

A read-only user might try enqueuing `invoice.approve` if the job-creation API lacks permission checks:

```json
{
  "action": "invoice:approve",
  "tenantId": "alpha",
  "subjectId": "user:mai",
  "invoiceId": "INV-42"
}
```

**This payload is untrusted if sourced from the client.** Jobs must be emitted by the API after authenticating the actor and checking permissions, storing server-verified canonical action/scope, actor identity, and policy/revision. Workers must verify job provenance and re-check current permissions or rely on an approved **time-bounded grant/snapshot**. Never use a service credential holding global approve rights to bypass the originating user's permissions.

### Exports and downloading results

`invoice:read` does not imply `invoice:export`; exports can pull records/fields in bulk and produce long-lived files. Services must verify `invoice:export`, record/tenant/object scope, field allowlists, classification, job ownership, and deadlines. Route `GET /exports/:jobId/download` is a **separate function**, requiring authorization of `export:download` on the **exact job/file/tenant**, never treating a job ID or long-lived signed URL as complete authorization.

When a user loses permissions while queued, the system must have clear policies for workers/jobs/downloads. Once a file is downloaded, revoking permissions cannot recall existing copies; therefore limits on lifetimes, data volume, and file creation permissions must be set upfront.

### Event-driven processing

An `InvoiceApproved` event may be emitted by a valid producer after a transaction, yet consumers triggering further side effects (payouts, notifications, ledger entries) may need **separate permissions/workflows**. Never treat an unauthenticated "approved" event as a credential for arbitrary downstream actions. Enforce schema validation, producer identity, idempotency, and auditing; event replays must never bypass the original execution permissions.

## 16. Errors, caching, revocation, and function-level auditing

### Fail closed on missing permissions or untrusted sources

| Situation | PEP/service rule |
|---|---|
| Invalid token/session | Block immediately; never treat self-claimed `sub` as identity |
| Actor lacks function permission | `Deny`, do not invoke repository/side effects |
| Undeclared new action | `Deny` or fail config/build; never default-allow |
| PIP returns malformed role/tenant schema or times out | `Indeterminate`, never fall back to old roles |
| PDP returns `StepUpRequired` | Trigger real assurance flow if policy permits, **do not execute function yet** |
| Function Permitted yet resource outside tenant | Reject per object/tenant boundary |
| Invoice no longer `submitted` | Conditional write performs no update |
| Permit comes with audit/field-masking obligation | Proceed only when mandatory obligations can be satisfied |
| DB committed yet network response failed | Check state/idempotency; never blindly retry non-idempotent operations |

**Fail closed** governs decisions and side effects, without forcing every error to return HTTP 403. When the entitlement service is unavailable, returning 503 or an appropriate internal code is fine; never convert missing facts into Permit.

### Caches must include all dimensions of the decision

If a `Permit` decision is cached by `userId` alone, `invoice:read` could be reused for `invoice:approve`. If the key is only `userId + action`, `invoice:approve@alpha` could be misused in `beta`. Omitting the resource risks BOLA within the same action.

| Data | Scope and freshness to consider |
|---|---|
| Role/entitlement | Subject ID, tenant, role/permission revision |
| Function decision | Subject, action, tenant, token scope, session assurance, and policy version |
| Object/ABAC decision | Resource type/ID, ACL/owner/status/classification/version, and context |
| Delegated/impersonated action | Actual actor, principal/target, grant/session, tenant, audience, TTL |
| Export/download | Job owner, file ID, tenant, status, function permission, and field permissions |

When the `approver` role is revoked, the session expires, MFA grows stale, or tenant membership is deleted, cached `Permit` entries must be invalidated per freshness commitments. **Never use a cached Permit as an unconditional fallback** when the PDP stops responding. Handled exceptions must never alter default-deny behavior.

### Function-level audits differ from HTTP access logs

An access log `POST /invoices/INV-42/approve 200` does not prove the user was legitimately authorized or that an actual row changed. Audits should separate:

1. **Authorization decision:** subject, tenant, canonical action, resource ID/type, policy version, source revision, effect, and reason code.
2. **Operation outcome:** real result, row count/version, job ID or event ID, request correlation ID.

Example event:

```json
{
  "eventType": "api.authorization_decision",
  "requestId": "req-840",
  "actorId": "user:mai",
  "tenantId": "alpha",
  "action": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "functionDecision": "Permit",
  "objectDecision": "Deny",
  "reasonCode": "maker_checker_violation",
  "policyVersion": "finance-api-v5",
  "operationOutcome": "not_executed"
}
```

Never log bank account numbers, access tokens, refresh tokens, cookies, OTPs, full invoice data, or CSVs. When the actor is a service or performing a delegated/impersonated action, audits must record **actual actor** and **principal/effective user** separately per policy. Audit data itself must be protected as a separate privileged resource.

### Policy changes alter the API surface

Adding `invoice:approve` to the `editor` role can unlock every REST/RPC/GraphQL/job handler gated by that permission. Therefore role–permission updates require review, impact simulation, versioning, migrations if needed, and **regression tests for disallowed paths**. Deleting an admin endpoint while leaving a route alias intact does not eliminate BFLA risk.

## 17. Function-level API check test matrix

Test system setup with two tenants:

- `alpha`: Mai is `finance_approver`, holds `invoice:read` and `invoice:approve`, has fresh MFA, limit 10,000,000 minor units; An is `viewer`, holds only `invoice:read`.
- `beta`: Mai is only `viewer`, lacks `invoice:approve`.
- `INV-42` belongs to alpha, `submitted`, assigned to Mai, created by Binh, amount below limit.
- `INV-99` belongs to alpha, `submitted` yet assigned to Lan; `INV-77` is already `approved`; `B-15` belongs to beta.
- Entry points include REST, GraphQL, internal RPC, batch endpoint, and export worker.

| ID | Scenario | Outcome that must be proved |
|---|---|---|
| F01 | Mai calls valid `POST /invoices/INV-42/approve` in alpha | Permits function and object; only INV-42 changes status |
| F02 | Viewer An calls `POST /invoices/INV-42/approve` | BFLA blocked; no update |
| F03 | An holds `invoice:read` and tries using it as `invoice:approve` | Cannot turn read permission into approval |
| F04 | Mai is approver in alpha yet request targets beta | Alpha role cannot be used in beta |
| F05 | Mai has approve permission yet token action ceiling holds only read | Denied; entitlement does not override token scope |
| F06 | Token carries approve yet PIP does not grant Mai approve permission | Denied; token scope does not create a role |
| F07 | Unauthenticated actor or expired token | Never reaches business function |
| F08 | Mai's MFA too old for approve policy | Denied/step-up; no approval |
| F09 | Client sends header `X-Role: finance_approver` | Client role adds no privileges |
| F10 | Client sends `{"actorId":"mai","tenantId":"alpha"}` when actually An | Identity/tenant comes from verified source |
| F11 | Mai invokes approve on INV-99 not assigned to her | Object-level blocks despite function Permit |
| F12 | Mai calls approve on already-approved INV-77 | Workflow state blocks; no double approval |
| F13 | Mai creates an invoice and tries to self-approve when policy forbids | Maker-checker blocks |
| F14 | Mai approves an amount exceeding her limit | ABAC/limit blocks |
| F15 | Mai approves `B-15` in tenant beta via ID/path | Tenant/object boundary blocks |
| F16 | Client calls surviving v1 alias route | Equivalent function guard enforced |
| F17 | GraphQL `Mutation.approveInvoice` called by viewer | Does not bypass REST guard |
| F18 | RPC `InvoiceAdmin.Approve` from service lacking grant/scope | Service identity cannot bypass user permissions |
| F19 | WebSocket `approveInvoice` command from viewer | Per-command authorization blocks |
| F20 | `PATCH /invoices/:id` receives `status=approved` | Does not mass-assign workflow field |
| F21 | `POST /invoices/bulk` with `operation=approve` from viewer | Maps exact function; denies |
| F22 | Batch includes INV-42 and INV-99 where Mai holds grant only on INV-42 | Never updates INV-99; honors all-or-nothing/subset |
| F23 | Client sends `operation=unknown` | Deny/validation; never falls back to privileged function |
| F24 | Client calls route with unexpected method override | Guard not skipped across methods/routers |
| F25 | New `invoice:write_off` endpoint added without catalog declaration | Default deny; coverage test catches it |
| F26 | Tenant user admin assigns `platform_superadmin` role | Denied because target role exceeds grantable scope |
| F27 | Alpha tenant admin tries managing beta tenant user | Denied despite holding `user_role:assign@alpha` |
| F28 | Actor with `invoice:read` invokes `invoice:export` | Does not auto-unlock export |
| F29 | Exporter has export permission yet query includes out-of-ACL private invoice | File omits unauthorized records |
| F30 | Caller with job ID downloads another user's/tenant's file | `export:download` and job permission block |
| F31 | Queue payload claims `subjectId=mai` and `action=invoice:approve` | Worker does not treat payload as evidence |
| F32 | Approve permission revoked after job enqueued | Per recheck/snapshot policy, no stale Permit used |
| F33 | PIP role/permission lookup times out | Do not approve; handle `Indeterminate` safely |
| F34 | PDP returns Deny yet controller calls repository directly | Architectural/integration test catches bypass |
| F35 | PIP response missing permissions or wrong schema | Never default to admin role or auto-Permit |
| F36 | Role revoked yet cache still holds function `Permit` | Never reuse stale result beyond commitment |
| F37 | Resource assigned approver changes after check step | Conditional SQL on reviewer/version stops TOCTOU |
| F38 | Two concurrent requests approve INV-42 | Never approves twice or duplicates events/side effects |
| F39 | Mandatory pre-approval audit fails to persist | Do not commit per fail-closed policy |
| F40 | DB committed, outcome audit fails | Idempotency/reconciliation handles it; never blindly retry |
| F41 | GraphQL nested invoice response includes restricted field | Field policy/serializer blocks |
| F42 | User learns admin endpoint from OpenAPI/JS bundle | Knowing path grants no function permission |
| F43 | Read-only impersonation session tries calling approve | Impersonation scope cannot combine with target permissions |
| F44 | Service token has valid mTLS yet wrong audience | Cannot be used at wrong resource service |
| F45 | GET list request with list permission yet Bob's private records exist | Requires object filter and field policy on real data |

**Asserting HTTP 403/401 alone is insufficient.** For write functions, inspect DB state, status/version, outbox/events, emitted emails/jobs, and audits to verify **zero side effects on Deny**. For read functions, inspect body, fields, counts, sort/filter, files, and GraphQL nested results; HTTP 200 can still leak data. For role/tenant/cache checks, run across two users and two tenants so flaws do not slip through.

### A commonly missed flaw

A QA tester checks that viewer An gets 403 on REST approve, yet forgets the GraphQL mutation or `POST /invoices/bulk`. When those two paths call the repository directly, the REST test "passes" while BFLA persists. Therefore require **business/action coverage across all transports** using an unprivileged user on every entry point, not a single representative route.

## 18. TypeScript unit tests: proving function guards block side effects

The tests below use types/functions from Sections 9–10 and Jest/Vitest `expect` syntax. Two angles are tested: a **subject lacking function permission** cannot invoke the service, and a **subject with permission on the wrong object** also cannot approve.

### 18.1. Testing decision functions

```ts
const NOW = 1_800_000_000_000;

const mai: SubjectFacts = {
  id: "mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["invoice:read", "invoice:approve"],
  },
  maxApprovalAmountMinorByTenant: {
    alpha: 10_000_000,
  },
};

const ctx: VerifiedContext = {
  subjectId: "mai",
  tenantId: "alpha",
  sessionValid: true,
  tokenActions: ["invoice:read", "invoice:approve"],
  mfaVerifiedAtMs: NOW - 60_000,
  nowMs: NOW,
  requestId: "req-840",
};

const invoice42: Invoice = {
  id: "INV-42",
  tenantId: "alpha",
  createdById: "binh",
  assignedApproverId: "mai",
  status: "submitted",
  amountMinor: 6_000_000,
  version: 8,
};

const viewer: SubjectFacts = {
  ...mai,
  permissionsByTenant: { alpha: ["invoice:read"] },
};

expect(decideFunctionAccess(
  mai, ctx, "invoice:approve",
).effect).toBe("Permit");
expect(decideFunctionAccess(
  viewer, ctx, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, ctx, "invoice:write_off",
).effect).toBe("Deny"); // undeclared function
expect(decideFunctionAccess(
  mai, { ...ctx, tenantId: "beta" }, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, { ...ctx, tokenActions: ["invoice:read"] }, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, { ...ctx, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "invoice:approve",
).effect).toBe("Deny");

expect(decideInvoiceApprovalObject(
  mai, ctx, invoice42,
).effect).toBe("Permit");
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, assignedApproverId: "lan" },
).effect).toBe("Deny");
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, createdById: "mai" },
).effect).toBe("Deny"); // maker-checker
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, amountMinor: 20_000_000 },
).effect).toBe("Deny"); // exceeds limit
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, status: "approved" },
).effect).toBe("Deny");
```

### 18.2. Testing service: without Permit, never invoke repository update

```ts
let writes = 0;
let decisions = 0;

const pip: InvoicePip = {
  loadSubject: async () => mai,
};

const repository: InvoiceRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant === "alpha" && id === "INV-42" ? invoice42 : null,
  approveIfStillAuthorized: async input => {
    writes++;
    // Conditional mock; integration tests still need real SQL.
    return input.invoiceId === "INV-42" &&
      input.tenantId === "alpha" &&
      input.approverId === "mai" &&
      input.maxAmountMinor === 10_000_000 &&
      input.expectedVersion === 8
      ? "approved" : "not_updated";
  },
};

const audit: AuthorizationAudit = {
  recordDecision: async () => { decisions++; },
  recordOutcome: async () => {},
};

const service = new InvoiceService(pip, repository, audit);

// Subject has valid function permission yet insufficient MFA.
const denied = await service.approveInvoice(
  { ...ctx, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "INV-42",
);
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

// Actor has permission yet object ID does not exist in tenant.
const missing = await service.approveInvoice(ctx, "INV-99");
expect(missing.kind).toBe("not_found_or_denied");
expect(writes).toBe(0);

// Truly authorized path.
const success = await service.approveInvoice(ctx, "INV-42");
expect(success).toEqual({ kind: "approved" });
expect(writes).toBe(1);
expect(decisions).toBeGreaterThan(0);
```

Mocking `InvoiceRepository` above does not prove real SQL/transactions enforce predicates on tenant, assignee, SoD, limit, and version. In integration tests, **modify real data between service load and commit** to confirm conditional writes do not update erroneously; concurrency tests must also verify no events/emails emit twice.

### 18.3. API and service integration testing

Comprehensive business testing should use **viewer, editor, approver, and admin** accounts across at least two tenants:

1. Log in as real actors, mint tokens with valid and insufficient scopes; match statuses/responses against decisions.
2. Attempt to bypass REST guards via GraphQL mutations, old API versions, bulk APIs, and internal RPCs.
3. Inject fake `role`, `tenantId`, `ownerId`, and `action` in bodies/headers; verify context stays unaffected.
4. Test objects with different assigned approvers, different states, matching `createdBy`, amounts over limits, or different tenants.
5. Inject PIP timeouts, revoked roles, expired MFA, stale caches, revoked sessions, and resource version conflicts.
6. Read back database, events/outbox, jobs/files, and audits **after every test**, for both `Permit` and `Deny`.

An **architecture test** should also inspect whether controllers/GraphQL/RPC/consumers actually route through `InvoiceService.approveInvoice`, and whether dangerous repository methods are exposed to the transport layer. Testing a correct decision function does not prove every production path calls it.

## 19. Scenario exercise: Hidden approve button still bypassed

An internal purchasing application has two tenants `north` and `south`. Roles:

- **Requester:** has `purchase:read`, `purchase:create`, `purchase:update_draft`.
- **Approver:** has `purchase:read` and `purchase:approve` in an assigned cost center, with an approval limit and fresh MFA.
- **Tenant user admin:** manages eligible users/roles in the tenant, **lacks** permission to approve expenses.

The frontend hides the **Approve** button from Requesters. The backend exposes:

```http
GET   /purchases/:id
PATCH /purchases/:id
POST  /purchases/:id/approve
POST  /purchases/bulk-action
POST  /graphql
POST  /admin/users/:id/roles
```

Developers protected `POST /purchases/:id/approve` by checking role `approver` in the controller. However, `PATCH /purchases/:id` accepts `status=approved`, GraphQL mutation `approvePurchase` calls the repository directly, and the batch handler checks only `purchase:update_draft` regardless of `operation`.

Data:

| Purchase | Tenant | Creator | Assigned approver | Status |
|---|---|---|---|---|
| `P-101` | north | An | Mai | submitted |
| `P-102` | north | Mai | Mai | submitted |
| `P-103` | north | Binh | Lan | submitted |
| `S-201` | south | An | Mai in south | submitted |

Mai is Approver in `north` and Viewer in `south`; An is Requester in `north`. Assume policy forbids self-approval and approvers may approve only expenses within their limit.

**Tasks:**

1. Identify every **BFLA** path and every point still needing **BOLA/tenant/ABAC**. Why are hiding UI buttons and checking at the controller insufficient?
2. Build a route/mutation/batch operation → canonical action catalog explicitly mapping **`purchase:approve`** across all equivalent paths.
3. Write policy **`canCallFunction`** by actor, tenant, permission, token scope, and assurance; distinguish it from object policy **`canApprovePurchase`**.
4. Determine approval outcomes for P-101, P-102, P-103, and S-201 by Mai; explain tenant roles, maker-checker, assignee, and limits.
5. Propose blocking mass assignment `status=approved`, validating target roles in the assign-role API, and separating read/update/approve/export.
6. Propose a service-level PEP and SQL conditional update by tenant, assignee, creator, state, version, and limit.
7. Sketch a test matrix across REST, GraphQL, batch, RPC, and queues: at least **10 Deny cases** and **3 valid Permit cases**.
8. Design decision/outcome audits and handling for PDP timeouts, approval workflow changes, revoked roles, or two concurrent requests.

**Hint:** An cannot call approve even knowing the endpoint; Mai holds `approve` function permission in north yet can approve only purchases assigned to her, not self-created, within limit, and in the right state. P-102 violates maker-checker; P-103 is not assigned to Mai; S-201 belongs to another tenant where Mai lacks function permission. Function checks permitting the action are a necessary condition, **not a substitute** for object/workflow checks at write time.

## 20. Pre-release API checklist

1. **List all sensitive functions:** read, search, create, update, delete, approve, refund, share, export, download, admin, role assignment.
2. **Bind canonical actions to every entry point:** REST method/path, aliases/versions, GraphQL, RPC, WebSocket commands, batch, workers, events.
3. **Deny by default:** undefined or ungranted actions must be denied, even for logged-in callers.
4. **Verify real actors:** authenticate user/service credentials; never take user ID, role, tenant, or assurance self-declared by clients.
5. **Check tenant-scoped RBAC/ABAC:** entitlements, token action ceilings, sessions, MFA, purpose, time, and SoD as applicable.
6. **Keep object/field separate:** holding function permission never grants arbitrary IDs, fields, attachments, rows, or files.
7. **Unbypassable PEP:** enforce on server/service; gateways/controllers protect additionally; repositories expose no shortcuts.
8. **Clear business boundaries per mutation:** disallow `update` performing `approve`, `refund`, or `transfer_owner` via mass assignment.
9. **Conditional writes/transactions:** constrain canonical ID, tenant, owner/assignee/ACL, state, version, and limits at write time.
10. **Protect admin/delegation/impersonation:** explicit role grantability, actor/target, tenant, approvals, and management bounds.
11. **Protect jobs and exported data:** separate export/download actions, tenant/resource/field scoping, worker re-checks, and token TTLs.
12. **Fail closed when unverifiable:** PDP/PIP timeouts, missing permissions, policy errors, and stale caches never yield Permit.
13. **Complete audits:** subject, action, resource, tenant, policy/decision, and DB/file/event outcomes, without logging secrets.
14. **Test every transport with negative roles/tenants:** viewers trying admin/approve, route aliases, GraphQL, batch, workers, forged token scopes, and unauthorized objects.
15. **Review when adding routes or changing role mappings:** update catalog, guards, unit/integration tests, policies, and versions.

**Key takeaway:** **Function-level API checks** answer *"Is this subject allowed to perform this API action?"* and directly defend against **Broken Function Level Authorization**. Neither authentication nor UI replaces it; nor do function permissions replace **object-level, field-level, tenant, ABAC, and workflow controls**. Secure systems map every entry point to a canonical action, deny ungranted actions, enforce at the service, preserve preconditions in the DB at commit, audit, and test both valid paths and privilege-escalation attempts.
