# Enforce at the Service: Enforcing Authorization at Server-Side Business Boundaries

A system may hide the **Delete report** button in the UI, check roles at the API gateway, and place authentication middleware on controllers, yet still suffer privilege escalation if an internal service called from a worker, GraphQL resolver, or event handler **executes an operation without checking permissions on the real object**. In that case, the original HTTP path may be safe while the exact same business action via another path remains unprotected.

**Enforcing at the service** means the business use-case service layer—where decisions happen to **read, write, approve, share, export data, or trigger side effects**—must ensure a **valid authorization decision** is enforced for the **exact subject, action, resource, tenant, and context**. Services must never infer permission from the fact that a request passed through the frontend, gateway, authentication middleware, or from the technical identity of a calling service.

This lesson belongs to the **Server-side enforcement** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects fundamentals of RBAC, ABAC, object/tenant permissions, separating authentication from authorization decisions, PEP/PDP/PIP/PAP, policy management, auditing, and testing BOLA/IDOR. The focus is the **control point at the business service** and preventing every entry point from bypassing it.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how a **service-level Policy Enforcement Point (PEP)** differs from hiding UI buttons, auth middleware, or gateway authorization.
2. Identify where permissions must be enforced across `read`, `create`, `update`, `delete`, `approve`, `share`, and `export` use cases.
3. Pass **trusted identity and authorization context** into services without trusting client-declared `role`/`tenantId`.
4. Combine functional permissions, RBAC/ABAC, tenant, object-level/field-level rules, business state, and mandatory constraints.
5. Implement service methods and **conditional read/write** repository patterns to mitigate BOLA/IDOR and TOCTOU.
6. Handle internal call paths, workers, events, batches, caches, PDP/PIP failures, and auditing under fail-closed principles.
7. Write negative tests proving **zero unauthorized side effects or data disclosure** when any entry point calls the service.

## 2. Why Checking Only at the Controller or Gateway Is Not Enough

Consider a report management application:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-user-token>
Content-Type: application/json

{"title":"New quarterly plan"}
```

The controller contains:

```ts
// WRONG: protects only the controller, while the service has many other callers.
if (!req.user.roles.includes("editor")) return forbidden();
await reportService.updateReport(req.params.reportId, req.body);
```

The `reportService.updateReport` function may be called from:

- The REST controller shown above.
- A GraphQL mutation `updateReport`.
- An admin console using an internal endpoint.
- A worker processing a job from a queue.
- A webhook/event consumer.
- Another service over gRPC/message bus.
- A CLI/batch script using the same service library.

If a new caller forgets to check `report:update` on the **real report R42**, data can be modified with broad technical privileges. Checking a role in the controller also does not guarantee the actor is an **owner/editor ACL on R42**, nor that R42 belongs to the same tenant.

**Principle:** Edge protection helps block early, but **the business service must be an unbypassable choke point before sensitive operations**. Across multi-service architectures, each resource-owning service should be responsible for protecting the operations it exposes per the authorization contract, even when callers are internal services.

### A Boundary Matrix

| Layer | Primary Protection | Should Not Be Assumed Complete |
|---|---|---|
| **UI/client** | Display features for UX, avoid wasted interactions | Client can send arbitrary requests, alter ID/role/tenant |
| **API gateway** | Verify some tokens, rate limits, routing, coarse scopes | Does not necessarily know owner/ACL/state of the **real resource** |
| **Controller/transport adapter** | Parse/validate requests, authn, map HTTP → use case, CSRF where needed | Other callers can invoke the service directly |
| **Application/service PEP** | Check permissions **before running use case**; context/tenant/object & obligations | Calling PDP once then writing unconditionally risks races |
| **Repository/DB** | Tenant predicates, ACL predicates, transactions/conditional writes/RLS | Does not know all business rules, MFA, purpose, or function permissions |
| **Worker/downstream** | Protect boundary when using fresh permissions, files/jobs/new objects | Never treat service credentials as end-user permissions |

Layers **complement each other**. An application can have service methods unreachable over HTTP that still require enforcement before side effects. "Enforcing at the service" also does not mean removing edge authentication/rate-limiting/input-validation or DB constraints.

## 3. Identifying Use-Case Boundaries Requiring Enforcement

You do not need a PDP call inside every pure calculation helper. Identify **entry points that can disclose or mutate protected resources**:

| Service Use Case | Canonical Action | Resource to Resolve | Example Conditions |
|---|---|---|---|
| `ReportService.getById` | `report:read` | Requested report | Right tenant, owner/reader ACL, classification |
| `ReportService.list` | `report:list` + `report:read` per row | Collection and returned reports | Row filter, field projection, pagination |
| `ReportService.create` | `report:create` | Collection, parent/project | Membership, create permission under parent, quota |
| `ReportService.updateTitle` | `report:update` | Current report | Role + owner/editor ACL + draft state |
| `ReportService.delete` | `report:delete` | Current report | Dedicated permission, owner, retention policy |
| `ReportService.approve` | `report:approve` | Report and workflow | Maker-checker, approval rules, step-up |
| `ReportService.share` | `report:share` | Report and recipient | Can-delegate, tenant, recipient/expiry |
| `ReportExportService.request` | `report:export` | Collection/each report/fields | Per-object scope, fields/sensitivity, job/download |

**Name actions after business semantics**, rather than inferring permissions from generic HTTP verbs like "GET is always safe" or "POST means create." `POST /reports/search` is still **reading data**; `GET /exports/:id/download` can disclose bulk data; `PATCH /approve` is the `approve` action, not simply `update`.

### Resources That May Not Exist Yet During Creation

During `report:create`, there is no report ID yet to check ownership. The service must authorize the action on the **collection/tenant and real parent** (project/folder) and then **assign `tenantId` and `ownerId` from context or policy** during creation. Never use client-sent `ownerId` or `tenantId` as proof.

### Resources Produced in Later Steps

A command may produce an email, invoice, export file, webhook, or transaction. Getting a `Permit` to read a report does not authorize **sending email, exporting files, paying, or sharing**. Define dedicated actions/permissions for significant side effects and protect them before commit/dispatch.

## 4. The Actor – Action – Resource – Context Model at the Service

For a command updating a report's title:

```text
Subject: user:alice (authenticated, active identity)
Action: report:update
Resource: report:R42 (id, tenantId, ownerId, status, version from DB)
Context: verified active tenant=alpha, session, assurance, policy version
Additional facts: tenant-scoped role, editor/owner ACL, classification

Permit when:
  subject has a valid session
  AND subject holds an active membership in tenant alpha
  AND subject has report:update in alpha
  AND R42.tenantId == alpha
  AND (R42.ownerId == alice OR valid editor ACL)
  AND R42.status == draft
  AND request updates only permitted fields
  AND all session/classification/deny constraints hold
```

The service must receive the **canonical action** defined by the use case, **never** accepting an arbitrary `action` from the client to downgrade to a weaker check. For instance, an `approveReport` service method must never let a caller pass `"report:read"` and use the read decision to approve.

### Do Not Merge Permissions Across Different Scopes

Suppose Alice is an `editor` in tenant `alpha` and a `viewer` in `beta`. The service may only read roles for the verified resource/context tenant. If the request targets `beta`, `report:update` in `alpha` has no effect. Likewise, an ACL on R42 does not apply to R99, and permission on a parent report does not automatically apply to attachments if policy defines a separate boundary.

**Permission to use a function** and **permission on an object** are two separate checks. A user with `report:update` cannot automatically edit every report; the owner of R42 does not automatically hold `report:approve` or `report:export`.

## 5. Passing Trusted Context into the Service

A service method requires a **request actor/context** constructed at a **trusted boundary**. Never turn a user payload into a `TrustedContext` via a mere TypeScript cast.

| Attribute | Proper Source | Data Never Used Directly for Authority |
|---|---|---|
| `actorId`, session ID | Authn middleware/IdP verifying signature/token/session | `userId` in body, arbitrary `X-User-Id` |
| `tenantId` | Tenant-bound session or membership-verified tenant selection | Unverified `X-Tenant-Id` |
| Role/permission | Authoritative entitlement/PIP, right tenant & freshness | Client-sent `role:"admin"` |
| Owner/ACL/resource status | Database/resource-owning service | `ownerId`, `canEdit` in request |
| Session assurance | Session/IdP/step-up authority | Self-declared `mfa:true` or timestamps |
| Policy version | PDP/PAP policy registry | Client-supplied version claims |
| Clock/deadline | Server and appropriate time source | Client timestamps extending grants |

A suitable context might contain:

```ts
type VerifiedRequestContext = Readonly<{
  actorId: string;
  activeTenantId: string;
  sessionId: string;
  sessionValid: boolean;
  identityActive: boolean;
  authzRevision: number;
  requestId: string;
}>;
```

`Readonly` prevents **type-level** mutation but does not prove runtime trustworthiness; controlled factories/middleware and runtime validation are necessary. Services must not expose public methods allowing callers to set `identityActive=true` without verification.

### Why Not Just Pass `userId`?

Because decisions can depend on tenant, role, session assurance, token scopes, policy revision, or the real actor during impersonation. A `userId` alone cannot prove the request is valid, especially for services with multiple callers. Conversely, an overly broad context packed with unfiltered user data carries security risks; pass only what is genuinely needed, from authoritative sources.

## 6. How Service-Level PEP, PDP, PIP, and PAP Work Together

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / API adapter
    participant S as ReportService / PEP
    participant I as PIP (resource, role, ACL)
    participant D as PDP
    participant DB as Repository / Database
    C->>G: PATCH /reports/R42
    G->>G: Verify credential, validate input, map action
    G->>S: updateTitle(trustedActorContext, R42, title)
    S->>I: Resolve R42 in tenant + verified attributes
    I->>DB: Read owner/status/version/tenant
    DB-->>I: Canonical resource metadata
    I-->>S: R42 attributes
    S->>D: Decide(actor, report:update, R42, context)
    D-->>S: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit
        S->>DB: UPDATE with tenant, object policy, version
        DB-->>S: Affected rows, new version
        S-->>G: Success or conflict if state changed
    else Not Permit
        S-->>G: Safe denial, no write
    end
    G-->>C: Appropriate HTTP status / response
```

- **PEP (Policy Enforcement Point):** blocks business effects, residing inside `ReportService` or an application service layer guaranteed to mediate all callers. A PEP is not merely a "check generic role" interceptor.
- **PDP (Policy Decision Point):** evaluates subject/action/resource/context across RBAC/ABAC/ACL paths and Deny constraints.
- **PIP (Policy Information Point):** supplies tenant membership, permissions, owner, ACLs, resource states, and assurance from trusted services.
- **PAP (Policy Administration Point):** manages policies, permission catalogs, versions, and approved exceptions; never let individual callers decide "what editors may edit."

Decisions may include `Permit`, `Deny`, `Indeterminate`, or `StepUpRequired` effects (depending on the system). **Only a valid `Permit` allows proceeding.** `Indeterminate` due to timeouts, missing attributes, or policy errors must never be treated as `Permit`. When step-up is needed, the service returns only the extra authentication requirement; afterward, it must **re-evaluate** the resource and permissions before writing.

### Obligations and Field Restrictions

A `Permit` may carry `allowedFields`, `maskSensitiveFields`, `auditRequired`, `maxRows`, or assurance-level requirements. The PEP must **enforce obligations** before returning data or causing side effects; never inspect only `effect=Permit` and ignore field restrictions. If a mandatory obligation cannot be fulfilled, fail safely per policy.

## 7. Where to Place Enforcement in an Architecture

| Architecture | Primary Enforcement Point | Bypass Prevention Measures |
|---|---|---|
| **Multi-controller monolith** | Application service/use-case method | All REST/GraphQL/admin controllers call the same service; repositories are not exposed directly to adapters |
| **Microservices** | Service owning data/commands and every public/internal RPC entry point | Caller service authn, trusted actor context, authorization at resource-owning service |
| **CQRS** | Both command handlers and query handlers | Never check only the write side; queries/exports also disclose data |
| **Event-driven** | Consumer before causing side effects or emitting data | Trusted events/clear scope, recheck or grant/snapshot per policy |
| **Background workers** | Before executing job, generating files, sending emails, updating DB | Never use full-privilege service credentials to bypass the source subject's permissions |
| **Repository/Data access** | Tenant/ACL predicates, row-level security, conditional updates | Defense in depth, not the sole location for business permissions |

Services may implement PEPs via decorators, policy guards, explicit `authorize` calls, or use-case wrappers. Regardless of mechanism, tests must prove **no public/alternate method can cause side effects while skipping the guard**. Keep policy evaluation consistent instead of scattering hundreds of hard-to-audit `if` statements.

## 8. TypeScript Example: `ReportService` as the Gate Before Writing

This example uses tenant `alpha`, report `R42`, permission `report:update`, and owner/editor ACL relations. Data in `SubjectFacts`, `RequestContext`, and `Report` **is assumed to have been runtime-validated by PIP/authn adapters**. In production, never cast `as TrustedContext` on client JSON to bypass verification.

### 8.1. Data Types and Dependency Ports

```ts
type Action = "report:read" | "report:update";
type Classification = "internal" | "restricted";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  clearance: Classification;
}>;

type RequestContext = Readonly<{
  subjectId: string;
  sessionValid: boolean;
  tenantId: string;
  requestId: string;
  nowMs: number;
}>;

type Report = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  editorIds: readonly string[];
  status: "draft" | "published" | "locked";
  classification: Classification;
  title: string;
  version: number;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

interface SubjectPip {
  loadSubject(subjectId: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  // Never implement SELECT by id ignoring tenant.
  findWithinTenant(
    reportId: string, tenantId: string,
  ): Promise<Report | null>;

  // Conditional write directly in DB (owner/ACL, tenant, status, version).
  updateTitleIfAuthorized(input: {
    reportId: string;
    tenantId: string;
    subjectId: string;
    expectedVersion: number;
    newTitle: string;
  }): Promise<
    | { kind: "updated"; reportId: string; newVersion: number }
    | { kind: "no_match" }
  >;
}

interface AuthorizationAudit {
  recordAttempt(entry: {
    actorId: string;
    tenantId: string;
    reportId: string;
    action: Action;
    requestId: string;
    decision: Decision;
  }): Promise<void>;
  recordOutcome(entry: {
    actorId: string;
    tenantId: string;
    reportId: string;
    requestId: string;
    outcome: "updated" | "stale_or_denied";
  }): Promise<void>;
}

type UpdateResult =
  | { kind: "updated"; id: string; version: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };
```

### 8.2. Pure PDP: Functional Permission and Conditions on Reports

```ts
function decideReportAction(
  subject: SubjectFacts,
  ctx: RequestContext,
  action: Action,
  report: Report,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const unknown = (reason: string): Decision =>
    ({ effect: "Indeterminate", reason });

  // When source attributes are missing/malformed, fail closed.
  if (!subject.id || !report.id || !report.ownerId ||
      !report.tenantId || !Number.isSafeInteger(report.version) ||
      report.version < 0 || !Number.isFinite(ctx.nowMs) ||
      !Array.isArray(report.readerIds) ||
      !Array.isArray(report.editorIds))
    return unknown("invalid_authorization_attributes");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.subjectId)
    return deny("subject_or_session_inactive");
  if (report.tenantId !== ctx.tenantId ||
      !subject.activeTenantIds.includes(ctx.tenantId))
    return deny("tenant_boundary");

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return unknown("tenant_permissions_unavailable");
  if (!permissions.includes(action))
    return deny("missing_action_permission");

  if (report.classification !== "internal" &&
      report.classification !== "restricted")
    return unknown("classification_missing");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_required");

  const isOwner = report.ownerId === subject.id;
  const isReader = report.readerIds.includes(subject.id);
  const isEditor = report.editorIds.includes(subject.id);

  if (action === "report:read") {
    return isOwner || isReader || isEditor
      ? { effect: "Permit", reason: "object_read_grant" }
      : deny("no_object_read_grant");
  }
  if (action === "report:update") {
    return report.status === "draft" && (isOwner || isEditor)
      ? { effect: "Permit", reason: "draft_edit_grant" }
      : deny("not_editable_by_subject");
  }
  return deny("unknown_action");
}
```

This function illustrates a **sample policy**, not a mandatory authorization library:

- `report:update` requires **tenant-scoped permission**, **owner or editor ACL**, and `draft` status.
- `report:read` has different object grant paths yet still needs functional and tenant permissions.
- Having `report:update` does not substitute for `report:read`; an API may allow an editor to update without granting a separate data export endpoint.
- Classification is a **mandatory condition for both actions**. Neither owner nor internal admin may bypass it with insufficient clearance.
- If the PIP returns invalid schemas for roles, ACLs, owner, or classification, the adapter/logic must return `Indeterminate` and the PEP must block.

### 8.3. Application Service Acting as PEP, Never Trusting Callers

```ts
function parseTitle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const title = value.trim();
  return title.length >= 1 && title.length <= 200 ? title : null;
}

function parseReportId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  return /^R[0-9]{1,10}$/.test(value) ? value : null;
}

class ReportService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: AuthorizationAudit,
  ) {}

  async updateTitle(
    ctx: RequestContext,
    candidateReportId: unknown,
    candidateTitle: unknown,
  ): Promise<UpdateResult> {
    const reportId = parseReportId(candidateReportId);
    const title = parseTitle(candidateTitle);
    if (!reportId || title === null)
      return { kind: "denied" }; // validation error mapping at adapter

    // ctx is issued by a security factory; never constructed from body.
    if (!ctx.sessionValid || !ctx.subjectId || !ctx.tenantId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    let report: Report | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadSubject(ctx.subjectId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      // PIP/DB error -> never attempt writes with default privileges.
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };
    if (!report) return { kind: "not_found_or_denied" };

    const decision = decideReportAction(
      subject, ctx, "report:update", report,
    );
    try {
      await this.audit.recordAttempt({
        actorId: ctx.subjectId,
        tenantId: ctx.tenantId,
        reportId: report.id,
        action: "report:update",
        requestId: ctx.requestId,
        decision,
      });
    } catch {
      // Assumes policy requires mandatory audit before mutation.
      return { kind: "unavailable" };
    }
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    try {
      const outcome = await this.reports.updateTitleIfAuthorized({
        reportId: report.id, // canonical ID just checked
        tenantId: ctx.tenantId,
        subjectId: ctx.subjectId,
        expectedVersion: report.version,
        newTitle: title,
      });
      await this.audit.recordOutcome({
        actorId: ctx.subjectId, tenantId: ctx.tenantId,
        reportId: report.id, requestId: ctx.requestId,
        outcome: outcome.kind === "updated"
          ? "updated" : "stale_or_denied",
      });
      return outcome.kind === "updated"
        ? { kind: "updated", id: report.id, version: outcome.newVersion }
        : { kind: "conflict" };
    } catch {
      // Repo/audit failure: never report success. Requires separate transaction
      // and reconciliation handling if DB commits while outcome audit fails.
      return { kind: "unavailable" };
    }
  }
}
```

**Key point:** because **the exact same `updateTitle` method** is invoked from HTTP, GraphQL, or jobs, permissions are always checked. `ReportRepository.updateTitleIfAuthorized` must still enforce tenant/owner-or-ACL/status/version in the database. If the repository writes based on `id` alone, the service still risks TOCTOU and scoping bugs.

The example does not pretend to guarantee atomic auditing with the DB: if `recordOutcome` fails after a successful update, the API returns `unavailable` even though data changed. In real systems, use a **transactional outbox, audit transaction, or reconciliation/idempotency** to distinguish commit success from audit failures; never blindly retry causing duplicate writes. You may return conflict or masked denial depending on your existence-disclosure model, but never unauthorized data.

### Adapter Boundary: HTTP Does Not Choose Permissions

```ts
// Pseudocode: framework helper verifying token/session and tenant.
async function patchReportRoute(req: HttpRequest) {
  const ctx = await buildVerifiedRequestContext(req);
  // Never pass req.body.userId, req.body.tenantId, req.body.action.
  const result = await reportService.updateTitle(
    ctx, req.params.reportId, req.body.title,
  );
  return mapServiceResultToHttp(result);
}
```

Never expose a **public** `updateReportUnsafe(id, patch)` for arbitrary controllers or admin tools to call. If a maintenance path truly needs to bypass certain end-user permissions, it must be a **dedicated administrative operation** with explicit identity, permission, scope, auditing, and approval—never a `skipAuth=true` parameter open to any caller.

## 9. SQL Conditional Write: Enforcing at the Moment of Update

In Section 8's example, the repository can use an `UPDATE` enforcing the owner-or-editor-ACL policy:

```sql
UPDATE reports AS r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.version = :expectedVersion
  AND r.status = 'draft'
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

**Never** replace the `owner/ACL` predicate with `WHERE r.id=:id` just because the service already called the PDP. Filtering by `tenant_id` and `version` prevents a request from using stale data or colliding IDs across tenants. **0 rows** updated is never success; the service must handle it as conflict/ineligible per its safety contract.

### Query Predicates Do Not Automatically Create Permissions

The SQL above does not verify whether the subject has the `report:update` permission in the tenant or a valid session. That is a precondition the PEP/PDP must guarantee from authoritative sources. If a role/entitlement is revoked **between** the PDP decision and the write statement, define the freshness policy; for sensitive operations, use an entitlement revision inside the transaction/conditional update if data shares the same store, or appropriate re-checks/versions/short TTLs for distributed systems.

### Never Check One Scope and Write Another

Flawed pattern:

```ts
const checkedReport = await repo.findWithinTenant(pathId, ctx.tenantId);
await authorize(ctx, checkedReport, "report:update");
await repo.updateById(req.body.reportId, req.body); // WRONG: different ID!
```

The client can ask to check R42 while writing R99. The service must use the **resolved canonical resource ID** across every step and reject payloads containing security attributes such as `tenantId`, `ownerId`, or `status=approved` when the action only updates `title`.

## 10. Data Reads at the Service Must Also Be Enforced

Many teams protect only mutations, thinking GET has no side effects. In reality, `ReportService.getById`, `list`, `search`, `count`, `download`, and `subscribe` can all disclose data.

### Single Record

```ts
// Pseudocode: server-defined response projection.
async function readReport(
  ctx: RequestContext, requestedId: unknown,
): Promise<ReportView | null> {
  const id = parseReportId(requestedId);
  if (!id) return null;
  const [subject, report] = await Promise.all([
    subjectPip.loadSubject(ctx.subjectId),
    reportRepository.findWithinTenant(id, ctx.tenantId),
  ]);
  if (!subject || !report) return null;
  const decision = decideReportAction(
    subject, ctx, "report:read", report,
  );
  if (decision.effect !== "Permit") return null;
  return buildAllowlistedReportView(report, subject, ctx);
}
```

**`buildAllowlistedReportView` must apply field-level policy** and never serialize raw entities containing `ownerId`, `internalNote`, or PII. Object read permission differs from exporting thousands of records to a file, and differs from accessing attachments that carry their own policies.

### Collection/List

Do not obtain a `report:list` decision and run `SELECT * FROM reports WHERE tenant_id=...`. Every row must be filtered by owner/ACL/classification and return only valid fields. Example SQL for users permitted to read a report as owner or ACL reader/editor:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND (a.can_read = TRUE OR a.can_update = TRUE)
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

This is an **illustrative object-level predicate**; it does not yet include the `report:list` permission, clearance, ACL validity, or Deny rules. The service must prove that optimized queries match policy; if filtering in application code after querying, **never return raw rows externally**, and beware of leaks via counts, pagination, filtering, or sorting prior to filtering.

### New Fields Are Withheld by Default

When a `bankAccount` column is added to the `reports` table, response DTOs must not automatically expose it. Use policy-governed column/serializer allowlists; client requests like `?fields=bankAccount` do not grant permission. Derived data, GraphQL nested fields, and CSV exports must enforce matching rules at the data-returning service boundary.

## 11. Inter-Service Calls: Do Not Confuse Service Identity with User Permissions

In a microservice architecture:

```text
Client → API Gateway → Report API → Billing Service
                        ↘ Export Worker → Object Storage
```

The Report API may call the Billing Service over an internal network using mTLS or service credentials. Those credentials identify **which calling service it is**, not whether Alice is permitted to read Bob's invoice. A downstream PEP must distinguish:

1. **Caller/service identity:** Service A is authenticated—which RPCs is it allowed to call?
2. **End-user actor/principal:** Did Alice actually request this action, or is this an autonomous system task?
3. **Delegated/on-behalf-of authority:** Which grant/token scopes does Service A hold for the specific action and target tenant/resource?
4. **Resource authorization:** May the actual invoice, report, or file be read/written by that actor/principal in this context?

Untrusted headers such as client-sent `X-User-Id: alice` or `X-Tenant: alpha` **are insufficient sources** for internal services. When a gateway/proxy forwards actor context, ensure a trusted channel: accept only from mTLS/attested gateways with headers set by the gateway after **stripping or overwriting spoofed client headers**, or use verified signed assertions / short-lived audience-bound tokens. Service B must evaluate policies on the resources it owns.

### System Processes Without a Direct User

Not every job acts "on behalf of a user." A retention job deleting expired files may run under a **system principal** granted `retention:delete_expired` for the workload within a defined scope. That is not a license for every service account to bypass checks. Policies must define the **service-type actor**, permitted actions/resources, tenant restrictions, and auditing rather than borrowing an admin token for convenience.

### Is "Called Only from the Internal Network" Enough?

No. An internal network or allowlisted service name only reduces attack surface. A compromised consumer, a new import path, a proxy misconfiguration, or SSRF can invoke RPCs that were unconditionally trusted. Services must authenticate callers, verify credential audience/scope, and enforce per resource rather than assuming "it already passed the gateway."

## 12. Enforcing Create, Approve, Cancel, and Side-Effect Flows

### Create: Permissions on Collections and Parents

For `ReportService.create`, there is no report yet to check `ownerId`. The service must:

1. Verify actor, session, tenant membership, and `report:create` permission.
2. Resolve the target project/folder **within the verified tenant**; check permission to create under that parent.
3. Validate content fields and quotas; never accept client-sent `ownerId`, `tenantId`, or `approvedBy` as trusted attributes.
4. In an appropriate transaction, assign owner/tenant from context and insert the report in a valid initial state.
5. Publish events/workflows only after commit via an outbox or equivalent; never emit side effects before knowing the commit succeeded.

```sql
-- Previously PEP/PDP Permitted report:create on parent P7.
INSERT INTO reports (
  id, project_id, tenant_id, owner_id, title, status, version
)
SELECT
  :serverGeneratedId, p.id, p.tenant_id,
  :verifiedSubjectId, :validatedTitle, 'draft', 1
FROM projects p
WHERE p.id = :resolvedProjectId
  AND p.tenant_id = :verifiedTenantId
  AND (
    p.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM project_acl a
      WHERE a.project_id = p.id
        AND a.tenant_id = p.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_create_report = TRUE
    )
  );
```

This is a sample parent/object predicate; `report:create` entitlement, active parent status, and other service policies are still needed. **Never** treat 0 inserted rows as creation success or fall back to "create at root" when the actor lacks parent permission.

### Approve: Dedicated Action and Separation of Duties

A user with `report:update` does not automatically have `report:approve`. The `approve` service must check the approver, `submitted` status, current version, and **maker-checker** or separation of duties (SoD) policy:

```sql
UPDATE reports
SET status = 'approved', version = version + 1,
    approved_by = :verifiedApproverId
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND status = 'submitted'
  AND created_by_id <> :verifiedApproverId
  AND version = :expectedVersion
RETURNING id, version;
```

This SQL enforces part of SoD, yet **does not grant approve permission on its own**; the PDP must verify `report:approve`, workflow/clearance rules, MFA, and Deny rules before the service runs it. If the conditional write returns 0, handle conflict/deny safely.

### Delete, Share, and Export Must Not Be Lumped into Update

Do not expose a public `execute(action, id, payload)` taking any client-supplied action when each action has distinct policies. If using a shared dispatcher, map the action from a **server-controlled command type**, check the right policy, and constrain fields and side effects per command.

| Operation | Specific Guards Beyond Baseline Permissions |
|---|---|
| **Delete** | Retention/hold, owner, state, soft/hard delete, version |
| **Share/delegate** | Can-share differs from can-read, recipient, tenant, grant expiry, no privilege amplification |
| **Export** | Export permission, each allowed row and field, sensitivity, job/file/download |
| **Approve** | Workflow state, maker-checker, audit and assurance obligations |
| **Transfer owner** | Can-transfer, eligible recipient, tenant, version, post-transfer ACL/grants |

For multi-resource operations, check **every object** or an equivalent query predicate; never let a `Permit` on R42 unlock R99.

## 13. Enforcing in Workers, Event Handlers, and Asynchronous Tasks

A flawed pattern:

```ts
// WRONG: consumer trusts a queue payload anyone might create or forge.
queue.on("report.export", async job => {
  await db.exportAllReports(job.tenantId);
});
```

Simply arriving from a queue does not prove a user holds `report:export` or owns each row. A worker should receive a **server-issued job with trusted resource scope and actor**, then re-evaluate against execution-time policy:

```json
{
  "jobId": "exp_opaque_481",
  "requestedBy": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "selectionRef": "server-validated-report-selection",
  "requestedAt": "2026-11-28T09:00:00Z",
  "policyVersion": "report-export-v5",
  "state": "queued"
}
```

`selectionRef` points only to a server-validated selection; **never a client-supplied SQL statement**. The worker must never use service-account privileges to dump every report in the tenant. Recommended flow:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Export API / Service PEP
    participant Q as Queue / Job store
    participant W as Worker / PEP
    participant P as PDP / PIP
    participant D as Data store
    U->>A: Request export with filters/IDs/columns
    A->>P: Check report:export + tenant + selection
    P-->>A: Permit/Deny/Indeterminate
    alt Permit
        A->>Q: Store server-verified job scope
        A-->>U: Job ID
        Q-->>W: Trusted-source job
        W->>P: Reauthorize actor/action/object/field per policy
        P-->>W: Valid remaining permissions & scope
        W->>D: Query/stream only authorized rows/fields
        D-->>W: Scoped data
        W->>Q: Mark ready once file is complete/private
    else Not Permit
        A-->>U: Create no unauthorized file or job
    end
```

**When permissions change between enqueue and execution**, there must be an explicit policy: re-check current permissions or use an approved, time-bounded authorized snapshot/grant. For multi-page jobs, every batch must preserve tenant/ACL boundaries and the committed consistency model. Partial files must never be exposed and must be cleaned up on failure.

### Events Do Not Self-Authorize

A `ReportApproved` event may be **the result of an already-authorized command**, yet another consumer performing a new side effect (e.g., issuing an invoice) may need additional policy checks for that business step. Design event contracts, producer authentication, signatures/identities where needed, message schemas, and idempotency. Never let an arbitrary service publish `AdminApproved` and have consumers trust it as sufficient permission.

### Retries and Idempotency

Workers may receive the same job/event multiple times. **Retries must never skip permission checks** and must never trigger duplicate payments, exports, or emails. Use idempotency keys, job state, transactions/outbox, and appropriate version checks. If the PIP times out, transition to retryable failure per policy, but **never execute side effects while permissions are unverified**.

## 14. Error Handling, Timeouts, and Fail-Closed Policy

Decisions and failures must carry distinct semantics:

| Scenario | Recommended Service PEP Handling |
|---|---|
| Invalid identity/session | `Deny`, do not read/write |
| User has role but lacks object permission | `Deny`, no write, do not disclose owner/out-of-scope metadata |
| PIP role/ACL/classification timeout | `Indeterminate` → fail safely or return unavailable, never fall back to Permit |
| PDP misses deadline | Do not run side effects, audit system failure if possible |
| Resource not found in tenant | Do not disclose other-tenant resources; handle not-found/deny appropriately |
| Resource status/version changes after Permit | Conditional write returns 0 → conflict/deny, never retry dropping predicate |
| Policy returns Permit but obligations cannot be met | Do not return data/commit dropping obligations |
| Mandatory audit fails before mutation | Do not mutate per fail-closed policy |
| Network fails after DB commit | Never assert operation did not occur; verify outcome/idempotency before retry |
| Expired token/service credential | Never treat "internal caller" as exempt from authentication |
| Cached Permit has stale revision | Recheck/invalidate; never use stale result violating SLA |

**Fail closed does not mean always returning HTTP 403.** `403` expresses denied permission; `503` or an internal error code may fit when unable to evaluate. The invariant is that **without a trustworthy `Permit`, protected actions never execute**. Client messages must never leak details like "R99 belongs to Bob" if R99's existence or owner is confidential.

### Audit Obligations and Atomicity

A `Permit` decision, a successful `UPDATE`, a published event, and a downloaded file are **distinct events**. An `authz_permit` log must never be represented as a completed transaction. For sensitive actions, include necessary business/audit events in the same transaction when feasible, or use a transactional outbox to emit after commit; if independent immutable auditing is required, design correlation and reconciliation. Never retry a write solely because an API response was lost without idempotency/version checks.

## 15. Decision Caching and Revocation Enforcement in Services

A service may cache roles, ACLs, resource metadata, or PDP decisions for performance. Yet keying a cache solely by `reportId` is insufficient:

| Cached Data | Required Scope / Version | Risk |
|---|---|---|
| Entitlements | Subject + tenant + role revision | Reusing `editor` role from another tenant or revoked role |
| Resource metadata | Tenant + type + canonical ID + version | Reading stale owner/ACL/status |
| `Permit` decision | Subject + action + resource + tenant + context/policy revision | Transferring a Permit from R42/update to R99/delete |
| Impersonation/delegation | Actor + principal + grant/session + expiry + audience | Borrowing someone else's or expired permissions |
| Response/query | Tenant + subject + authorized field set + filter | Leaking another user's records/fields via cache |
| Job/file access | Owner/actor, tenant, job ID, status, and TTL | Downloading files post-revocation or cross-tenant |

When ownership changes, ACLs are revoked, tenants switch, or MFA expires, a `Permit` can become invalid. Services need **invalidation, entitlement revisions, short TTLs, and critical-use re-checks** matching their permission SLA. If a grant has `expiresAt=T`, a cached decision must not outlive T; for early revocations, add matching invalidation/revisions or introspection.

**Caching is an optimization, never an authoritative source deciding permissions.** Never use a cached `Permit` as an unconditional fallback when live permission sources are unavailable. For high-impact operations, temporary denial is safer than serving out-of-SLA stale results.

## 16. Auditing at the Service: Recording Decisions and Execution Outcomes

The service PEP is the right place to generate **evidence at the business boundary**: it knows the exact action, resolved resource, and DB/job outcome. Still, auditing must not become another data-leakage channel.

An illustrative authorization event:

```json
{
  "eventType": "authz.decision",
  "requestId": "req-281",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:update",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v7",
  "decision": "Permit",
  "reasonCode": "draft_edit_grant",
  "resourceVersionEvaluated": 8
}
```

After the DB updates, a separate event can record `operationOutcome=updated`, `newVersion=9`. If the conditional update fails, record `outcome=stale_or_denied` without falsely claiming data changed.

Audits need:

1. **Who:** real actor identity; for delegation/impersonation, also principal/effective user and grant/session references per policy.
2. **What:** canonical action, resource type/ID, tenant, method/use case, and request/job correlation ID.
3. **Why:** PDP effect, reason code, policy version, and needed relation/ACL source without leaking secrets.
4. **Outcome:** operation success/failure, DB commit/job/file state appropriately; never equate `Permit` with updated data.
5. **When:** server timestamps, session/assurance or entitlement revisions if needed to explain the decision.

Never log credentials, access tokens, OTPs, signed URLs, raw CSVs, PII, password hashes, or full resource payloads. If mandatory auditing fails, policy must specify failing closed **before the operation** or a durable audit/outbox mechanism; never log secrets to stdout in place of auditing.

### Anomaly Monitoring

Signals worth tracking: spikes in `Deny`/`Indeterminate` on a service, tenant/resource mismatches, requests bypassing controllers, owner/version condition failures, off-hours export spikes, rapid probing of object IDs, worker jobs lacking actor scope, or cached Permits after revocation. Tune alerts appropriately, bound log cardinality, and control access to monitoring data.

## 17. Service-Level Enforcement Test Matrix

Setup with two tenants `alpha` and `beta`:

- Alice is an `editor` of `alpha`, owner of `draft` report `R42`.
- Bob owns `R99` in `alpha`; Alice is not in R99's ACL.
- `B17` is a `beta` report; Alice has no permissions in `beta`.
- `R77` belongs to Alice but is `locked`.
- Some reports have `restricted` classification and sensitive fields.
- Callers include REST, GraphQL, workers, internal RPC, and admin scripts.

| ID | Scenario | What to Prove |
|---|---|---|
| S01 | Alice edits R42 title via REST, valid session/permissions | `Permit`, DB updates only that report, version increments, accurate audit |
| S02 | Alice edits Bob's R99 in same tenant | `Deny`, R99 unchanged despite editor role |
| S03 | Alice edits B17 in another tenant | `Deny`, beta metadata neither read nor written |
| S04 | Alice edits locked R77 | No update per policy/status |
| S05 | User has read ACL on R42 but lacks `report:update` | Read does not imply write |
| S06 | User has `report:update` but lacks object ACL | Cannot edit out-of-scope objects |
| S07 | Client adds `{"role":"admin","ownerId":"alice"}` | Service uses verified subject/resource, ignores body |
| S08 | REST controller guard removed, still calls ReportService | Service PEP still blocks R99 |
| S09 | GraphQL mutation calls same ReportService on R99 | Blocked identically to REST, no bypass |
| S10 | Internal RPC calls ReportService with service identity lacking user grant | Does not auto-gain user/update rights |
| S11 | Worker calls update using only client-claimed job ID/tenant | No trusted context => no write |
| S12 | Admin tool calls repository directly bypassing ReportService | Architectural test catches bypass / not publicly exposed |
| S13 | Checks R42 while request body specifies `reportId=R99` | Does not write R99; written ID is resolved canonical ID |
| S14 | R42 ownership transferred before SQL update | Conditional write rejects stale owner/version |
| S15 | Editor ACL revoked between check and commit | Honors published consistency/epoch model, never drops guard |
| S16 | Session expired or actor suspended | Does not continue updating via cached role |
| S17 | `alpha` tenant membership revoked | Never uses cached `Permit` beyond SLA |
| S18 | PIP role/ACL timeout | `Indeterminate` → no write, safe error response |
| S19 | PDP returns Deny, controller catches exception and calls repo | Zero side effects; test catches fail-open |
| S20 | PDP Permits with PII redaction obligation | Actual response omits PII, not merely flagged |
| S21 | Report gains new `bankAccount` field | Serializer allowlist does not leak field |
| S22 | `GET /reports` and `count` over set containing private reports | Only permitted data/metadata, no unauthorized counts |
| S23 | Batch with R42 and R99, authorized only for R42 | R99 untouched; atomic/partial mode explicit |
| S24 | Authorized export job created, worker runs broad query | File excludes unauthorized records/fields, tests worker/DB |
| S25 | User loses permissions before job runs | Job follows recheck/snapshot policy, ignores stale grant |
| S26 | Same `ReportApproved` event retried twice | No duplicate side effects, preserves scope and idempotency |
| S27 | GraphQL nested `report.comments` with different comment ACL | Checks child object permissions where policy requires |
| S28 | Service-to-service token has valid mTLS but lacks audience/scope | Cannot run command via service identity |
| S29 | Caller spoofs `X-User-Id`/`X-Tenant-Id` through API gateway | Spoofed headers never become trusted context |
| S30 | Connection pool reuses connection with prior RLS tenant | Never returns or writes previous tenant's rows |
| S31 | Policy changes while cached Permit persists | Recheck/invalidate per policy and freshness rules |
| S32 | DB update succeeds while outcome audit fails | Never falsely claims uncommitted; uses reconciliation/idempotency |
| S33 | Mandatory audit fails before mutation | Does not mutate if policy requires fail-closed |
| S34 | Approver tries to approve self-created report | Maker-checker blocks despite approve permission |
| S35 | Client calls update to set `status=approved` or `ownerId=...` | Field allowlist prevents mass assignment |
| S36 | Resource belongs to different parent/project than checked path | Cannot abuse wrong parent rights to edit child |
| S37 | Signed URL download for another tenant's job | File/job PEP blocks, never treats link/ID as permission |
| S38 | Unauthorized user where UI successfully hid the button | Direct HTTP/RPC still rejected by server |
| S39 | Missing policy/attribute facts cause PDP `Indeterminate` | No fallback to admin role or "retry with `SELECT *`" |
| S40 | Create operation with body `tenantId=beta` in `alpha` context | Server sets tenant/owner from context, creates nothing in `beta` |

**Testing must not inspect only HTTP status codes.** For S02/S03/S04, re-read the DB to verify row, owner, and version **did not change**. For S22/S24/S27, inspect **actual response/file contents**, counts, and metadata. For S14/S15/S31, simulate real races and revocations. For S08–S12, execute the same use case across all entry points to prove every path hits a PEP.

### Sample Unit Tests for Service Decision and Enforcement

The checks below use the types/functions from Section 8. `expect` syntax assumes Jest/Vitest. The mock repository counts writes, so `Deny` must ensure `updateTitleIfAuthorized` is never called:

```ts
const NOW = 1_800_000_000_000;
const ctx: RequestContext = {
  subjectId: "alice",
  sessionValid: true,
  tenantId: "alpha",
  requestId: "req-281",
  nowMs: NOW,
};
const alice: SubjectFacts = {
  id: "alice",
  active: true,
  activeTenantIds: ["alpha"],
  permissionsByTenant: { alpha: ["report:read", "report:update"] },
  clearance: "internal",
};
const r42: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "alice",
  readerIds: [],
  editorIds: [],
  status: "draft",
  classification: "internal",
  title: "Draft",
  version: 8,
};
const r99: Report = { ...r42, id: "R99", ownerId: "bob" };

expect(decideReportAction(alice, ctx, "report:update", r42).effect)
  .toBe("Permit");
expect(decideReportAction(alice, ctx, "report:update", r99).effect)
  .toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, tenantId: "beta",
}).effect).toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, status: "locked",
}).effect).toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, classification: "restricted",
}).effect).toBe("Deny");

let writes = 0;
const testRepo: ReportRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
  updateTitleIfAuthorized: async input => {
    writes++;
    // Conditional mock; integration tests must test real SQL.
    return input.reportId === "R42" && input.tenantId === "alpha" &&
      input.subjectId === "alice" && input.expectedVersion === 8
      ? { kind: "updated", reportId: "R42", newVersion: 9 }
      : { kind: "no_match" };
  },
};
const testSubjectPip: SubjectPip = {
  loadSubject: async () => alice,
};
const testAudit: AuthorizationAudit = {
  recordAttempt: async () => {},
  recordOutcome: async () => {},
};
const service = new ReportService(testSubjectPip, testRepo, testAudit);

const denied = await service.updateTitle(ctx, "R99", "Unauthorized");
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

const updated = await service.updateTitle(ctx, "R42", "Edited");
expect(updated).toEqual({ kind: "updated", id: "R42", version: 9 });
expect(writes).toBe(1);

const blockedTenant = await service.updateTitle(
  { ...ctx, tenantId: "beta" }, "R42", "Bypass tenant",
);
expect(blockedTenant.kind).toBe("not_found_or_denied");
expect(writes).toBe(1);
```

These are **unit tests mocking the repository**, so they do not prove real DB queries enforce `tenant_id`/ACLs or block TOCTOU. Integration tests must seed two tenants, two owners, distinct roles, call real REST/GraphQL/workers, and verify bypasses fail even when a controller guard is intentionally disabled in the test environment; never do that in production.

## 18. Case Study: One Service, Four Call Paths

A SaaS platform has tenants `north` and `south`:

| Report | Tenant | Owner | Status |
|---|---|---|---|
| `N-101` | `north` | An | `draft` |
| `N-102` | `north` | Binh | `draft` |
| `N-103` | `north` | An | `locked` |
| `S-201` | `south` | An | `draft` |

An has the `editor` role in `north` but `viewer` in `south`. `ReportService.updateTitle(id, title)` currently takes no subject/tenant context and runs SQL:

```sql
UPDATE reports SET title = :title WHERE id = :id;
```

Four callers share the service:

1. REST controller `PATCH /reports/:id` with middleware checking role `editor`.
2. GraphQL mutation `updateReport` that only authenticates the user.
3. Worker receiving queue payload `{"userId":"an","tenantId":"north","reportId":"N-102"}`.
4. Admin CLI holding full-privilege service credentials and calling the repository directly.

**Requirements:**

1. Identify the authorization bypass in each call path and distinguish caller authentication from business permission.
2. Rewrite the service signature to accept verified context; should `userId` and `tenantId` in the queue be trusted?
3. For N-101, N-102, N-103, and S-201, what are the conditions for An to update? Why is the north editor role not enough for all of them?
4. Design `decide(subject, report:update, report, context)` combining RBAC/ABAC and ownership/ACL.
5. Write SQL conditional update enforcing tenant, owner/ACL, draft, and version; explain how it blocks TOCTOU.
6. Propose how to protect the worker if An's role/ACL changes after enqueueing; how to handle service tokens and the originating user's permissions.
7. Design two-step auditing (`decision` and `operation outcome`) without recording sensitive titles.
8. Create at least ten test cases covering success, different owner, cross-tenant, locked, GraphQL bypass, forged queue payload, CLI direct DB, PIP timeout, stale cache, and concurrent update.

**Hints:** The service is an unbypassable boundary, yet cannot build context from client data. N-101 can be edited if An has matching permission, ownership, and draft status; N-102 lacks owner/ACL; N-103 is locked; S-201 is in another tenant where the north editor role has no validity. Every caller must authenticate and go through the service PEP; any maintenance bypass must be a separately controlled admin operation. SQL must retain tenant/owner-or-ACL/status/version right at commit.

## 19. Implementation Checklist and Takeaways

Before shipping a business feature:

1. **Determine action and resource in the service**, never letting the client pick a weaker permission name than the real operation.
2. **Route every entry point through the PEP**, including REST, GraphQL, RPC, workers, queues, webhooks, CLIs, and admin paths; no public unsafe shortcuts.
3. **Trusted actor/context:** identity, tenant, session, roles/entitlements from authoritative sources, never arbitrary headers/bodies.
4. **Enforce both functional and object permissions:** tenant-scoped roles, owner/ACL, classification, status, session assurance, and Deny policies evaluated together.
5. **Filter returned data:** list, search, sort, count, field projection, nested resources, and exports must never disclose out-of-scope data.
6. **Conditional DB mutations:** canonical resource ID, tenant, owner/ACL, status, and version constrained to mitigate races/TOCTOU.
7. **Create/share/approve/export/delete have distinct policies**, never borrowing a broad `report:update` or `report:read` to cover everything.
8. **Service-to-service is not trusted by default:** caller service must authenticate, and delegation/system permissions plus resource scope must be checked.
9. **Jobs/retries preserve scope**, never trusting self-declared queue payloads or full-privilege service accounts as user rights.
10. **Fail closed and enforce obligations:** `Indeterminate`, timeouts, missing attributes, or audit/field-policy failures must never allow unverified side effects.
11. **Caching and revocation match commitments:** decisions depend on subject/action/resource/tenant/revisions, never reusing out-of-scope stale Permits.
12. **Audit decisions and outcomes separately**, verify real DB/file/event state, never log credentials or sensitive content.
13. **Test multiple callers and failure paths:** two tenants, multiple owners, revoked sessions/roles, races, spoofed headers, and direct RPC/workers.

**Key takeaways:** **Enforcing at the service** ensures **no call path can execute a protected business operation unless the service holds a valid `Permit` decision for the exact subject–action–resource–context**. Gateways, middleware, and UIs stop requests early; the service PEP protects the use case; repository/DB preserve read/write conditions; workers and downstream services guard their own boundaries. Whenever tenant, ownership, permission, or data provenance cannot be proven, **never execute under default privileges**. This design keeps authorization effective even as APIs, microservices, and background jobs scale.
