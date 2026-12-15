# Gateway does not replace service checks: Authorization at every microservice boundary

In a SaaS system with multiple microservices, the API gateway authenticates access tokens and forwards requests only from users with the `editor` role to `Report API`. At first glance, the `PATCH /reports/R42` endpoint appears protected. Yet if Report API calls `Document Service` using a shared service account, or a worker can call Document Service directly, or a request passing through the gateway is allowed to modify **another report** the user does not own, then **permissions on the actual data** have still not been checked.

**"Gateway does not replace service checks"** means: the gateway can authenticate, rate-limit traffic, and reject clearly ineligible requests early, yet **every service owning business logic or resources must enforce authorization at its own boundary**. The service needs to know **who is requesting, what action, on which resource, and in which tenant/context**, and from there decide whether to allow reading, editing, approving, deleting, sharing, or exporting data. The gateway cannot see every ACL, ownership relation, state, and write outcome occurring deep inside the system.

This lesson belongs to the **Microservices** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The module helps learners master authorization by **subject – action – resource – context**, distinguish authentication from authorization decisions, apply RBAC/ABAC, object/tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing. In distributed architectures, those principles must be enforced **at every service handling data** rather than relying on a single gateway layer.

## 1. Learning objectives

After this lesson, you can:

1. Explain what a gateway can protect and **why authenticating/checking scopes at the gateway alone is insufficient**.
2. Identify **Policy Enforcement Points (PEPs)** at the service alongside the gateway across both synchronous and asynchronous paths.
3. Distinguish **user identity**, **calling service identity**, **delegated principal**, **resource owner**, and **tenant**.
4. Design secure cross-service identity/authorization context propagation without trusting client-declared headers/claims.
5. Combine RBAC, ABAC, object/field permissions, and tenant isolation with workflow conditions right before side effects.
6. Defend against **BFLA, BOLA/IDOR, confused deputy**, cross-tenant leaks, and **TOCTOU** when the gateway Permitted yet underlying data changed.
7. Build service guards, conditional SQL updates, fail-closed strategies, auditing, caching/revocation, and multi-entry-point testing.

## 2. Distinguishing "allowed into the system" from "allowed to operate on data"

A `PATCH /reports/R42` request must pass multiple distinct decision layers:

| Check layer | Question | Example |
|---|---|---|
| **Authentication** | Who is connecting? Is the token/certificate valid? | Gateway authenticates Alice's token |
| **Gateway coarse authorization** | Is the actor/token allowed to call this API/route group? | Token has `reports:write` scope to enter Report API |
| **Service function-level** | Does the actor have business permission `report:update`? | Alice has update permission in tenant `alpha` |
| **Service object-level** | Is the actor allowed to edit **the specific R42**? | Alice is owner or editor ACL of R42 |
| **Tenant/ABAC** | Are resource and actor in the same tenant, right state/context? | R42 belongs to `alpha`, is `draft`, valid session |
| **Field-level** | Which fields may the actor change or see? | Allowed to edit `title`, forbidden from editing `ownerId` |
| **Commit-time enforcement** | Do critical conditions still hold when the DB writes? | Tenant/ACL/status/version predicates still hold |

A `Permit` at the gateway usually reflects only **the information the gateway possesses**: route, credentials, certain scopes, or relatively static policies. It **does not automatically prove** conditions about **the current record**.

If the gateway does not query the owner/ACL of every report, it cannot decide whether Alice may edit R42 or R99. Even if the gateway could call a PDP with resource attributes, the service must still ensure the request does not **swap ID, tenant, action, fields, or state** after the check. **Decision logic may be centralized in a PDP; enforcement responsibility at the service must never vanish.**

## 3. What is a gateway good at?

An API gateway or ingress proxy is generally well-suited to:

- Verify tokens, issuers, signatures, expiry, and audience **for requests targeting the gateway** per configuration.
- Route requests to the right service, apply TLS, limit payload sizes, rate-limit, and mitigate common attacks.
- Reject early when coarse functional scopes or entitlements are missing—for example, `reports:read` cannot call write routes.
- Record request IDs, trace IDs, and minimal security metadata to observe traffic.
- Strip client-declared identity headers and forward only verified context over a trusted channel **if the architecture has such a mechanism**.
- Support consistent edge policies and offload obviously invalid requests from backend services.

The gateway **must not be treated as the single source of truth** for object-level permissions just because it sits at the front of the network path.

### Things the gateway cannot solve on its own

| Issue | Why a service check is required |
|---|---|
| Owner/ACL of R42 | Usually resides in the DB or domain service owning reports |
| `draft/submitted/locked` state | Can change between edge check and commit |
| Current per-tenant permissions | A role in tenant `alpha` does not apply to `beta` |
| Field/attachment permissions | Only the domain service's payload and data model know accurately |
| Indirect actions | One request may trigger payments, file exports, jobs, emails, or webhooks |
| Internal RPCs and queue consumers | May not pass through the public gateway |
| Overbroad service accounts | Gateway does not prove end-user business rights for downstream |
| Data exposed via cache, files/CDN, or GraphQL | Not every read path is a REST route at the gateway |

**Authentication at the gateway remains useful and necessary**, yet when a service receives a request, it must not interpret "the gateway let it through" as "every downstream side effect is permitted".

## 4. Vulnerability example: Gateway Permits, but Document Service is bypassed

Suppose there are three components:

```text
Alice's Browser
       │ Verified JWT, scope reports:write
       ▼
API Gateway  ──Permit route──▶ Report API
                                   │ service credential
                                   ▼
                              Document Service
                                   │
                                   ▼
                             reports/documents DB
```

Business policy: Alice is an editor in tenant `alpha`, permitted to edit report `R42`, yet **has no ACL** on `R99` also in `alpha`; report `B17` belongs to tenant `beta`. The gateway only checks `reports:write`, then forwards all `PATCH /reports/:id` requests to Report API.

A flawed implementation:

```ts
// WRONG at Report API: gateway checked token so object-level is skipped.
async function updateReport(req: HttpRequest) {
  return documentClient.updateById({
    reportId: req.params.reportId,
    patch: req.body,
    // Document Service only sees Report API's service credential.
  });
}

// WRONG at Document Service: trusts every internal caller.
async function updateById(input: { reportId: string; patch: unknown }) {
  return db.reports.update(input.reportId, input.patch);
}
```

Alice changes the URL `/reports/R42` to `/reports/R99` or sends `{"ownerId":"alice","tenantId":"beta"}`. The gateway still sees `reports:write` on the token and lets it pass. Document Service uses its service database credentials and can modify R99/B17 without tenant/object/field checks: **BOLA/IDOR** combined with potential **mass assignment**. If a webhook, worker, or another RPC calls `updateById` directly, this bypass path does not even go through the gateway anymore.

### Three questions to uncover the flaw

1. **What did the gateway prove?** Alice holds valid credentials and enough coarse scope to enter the route.
2. **What did the gateway fail to prove?** That Alice is owner/editor of **R99**, the resource tenant is valid, the report is still editable, or the patch contains only allowed fields.
3. **Who is the last line capable of blocking the impact?** The service executing the use case and the DB on write. They must have PEPs and conditional operations that cannot be bypassed by a new caller.

## 5. Where are control points placed in microservices?

An architecture may have both a **gateway PEP** and **service PEPs** sharing a PDP/policy registry or linked policy components:

```mermaid
sequenceDiagram
    autonumber
    participant U as Alice / Browser
    participant G as API Gateway / Edge PEP
    participant R as Report API / Service PEP
    participant I as PIP / Identity + ACL + Report
    participant P as PDP
    participant D as Report Database
    U->>G: PATCH /reports/R42 with access token
    G->>G: Verify credential, audience, route/scope
    G->>R: Request + trusted actor context
    R->>I: Resolve role@tenant, R42, ACL, state, version
    I-->>R: Canonical subject/resource attributes
    R->>P: Decide(Alice, report:update, R42, context)
    P-->>R: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit and obligations satisfied
        R->>D: UPDATE by tenant, ACL, status, version
        D-->>R: Row updated or 0 rows
        R-->>G: Outcome / conflict
    else No Permit
        R-->>G: Deny/unavailable, no side effects
    end
    G-->>U: Appropriate response
```

The **PEP (Policy Enforcement Point)** at the service is the point that **cannot be bypassed before business execution**. The **PDP (Policy Decision Point)** computes the decision; the **PIP (Policy Information Point)** supplies roles, ACLs, owners, tenants, classifications, and current states; the **PAP (Policy Administration Point)** manages policies, permission catalogs, authorization rules, and versioning/rollout.

Not every microservice has to build a separate policy engine: services can call a **centralized PDP** or use a unified policy bundle, **but they must enforce the decision at the resource-owning boundary**. If the PDP times out or lacks attributes, the service must never default to Permit.

### PEP locations to distinguish

| Location | Appropriate scope | Risk if relying solely on this point |
|---|---|---|
| **Edge gateway** | Authn, route/scope/traffic; early rejection | Lacks object/field info, internal calls bypass |
| **API adapter/controller** | Request validation, builds trusted context, attaches action | GraphQL/RPC/workers can call services directly |
| **Application/domain service** | Use-case permissions, subject–action–resource–context | Unconditional repository writes still risk TOCTOU |
| **Resource-owning service** | Owns DB/ACL/business invariants, final check before data/side effects | Must never blindly trust upstream service identity |
| **DB/RLS/conditional SQL** | Tenant/object predicates, versions, state at commit time | Does not know MFA, function, delegation, or purpose policies |
| **Downstream/worker** | New side effects, job/file/message resources | Reusing an old Permit for another action |

## 6. Service authentication differs from user authorization

In an RPC:

```text
Alice → Report API → Document Service
              ▲              ▲
        User identity    Service identity
                              +
                    user/delegated authority?
```

Two distinct types of questions must be separated:

1. **Service authentication/authorization:** Is Report API a trusted workload permitted to call `DocumentService.Update`? mTLS, service identity, workload token issuer/audience, and RPC scopes serve this goal.
2. **Business authorization:** Does Alice hold `report:update` in tenant `alpha` and permissions on **document R42** in its current state?

A service certificate or token enabling **communication** does not automatically replace user authorization. Conversely, Alice's access token does not prove an unauthenticated service is allowed to call administrative RPCs.

### Different principal scenarios

| Flow | Business principal | Required evidence |
|---|---|---|
| Direct user | `user:alice` | Authn, tenant membership, permission/object, session context |
| API acting on user's behalf | Alice + service actor | Both identities, proper grant/on-behalf-of, audience, and scope |
| Automated worker | `svc:retention`/system principal | Workload policy for action, resource, and tenant; never spoof admin |
| Support agent impersonating user | Support actor + effective user | Authorized support session, action/tenant/TTL limits, dual audit |
| Delegated authorization | Original principal + delegatee actor | Specific grant, expiry, resource/action, revocation, and policy |

**Confused deputy** occurs when a privileged service is directed by a low-privilege actor to perform something they are not allowed to do. For instance, Document Service trusts "Report API is an internal service so it may update any report"; Alice only needs to invoke Report API appropriately to exploit Document Service's broad privileges. The solution is propagating **verified source context** and enforcing **business authorization** at Document Service, rather than trusting who opened the connection.

## 7. Rules for propagating identity and context across services

A `TrustedActorContext` must be constructed from **authoritative sources**, never from arbitrary headers:

| Attribute | Trusted source | What not to do |
|---|---|---|
| `actorId` | Gateway/IdP authn or authn service | Use client-sent `X-User-Id` |
| `tenantId` | Tenant-bound session/token or membership-checked tenant selection | Trust `X-Tenant` without checking tenant |
| `permissions/roles` | Per-tenant PIP/entitlements with revision/TTL | Trust `role:"admin"` in JSON |
| `resourceId` | Parsed request ID resolved to canonical resource | Trust `ownerId`, `canEdit` from body |
| `serviceCaller` | Verified mTLS/SPIFFE-like identity or workload credential | Trust self-declared service name in header |
| `delegationGrant` | Valid issuer/grant store binding actor/action/tenant/resource/audience | Forward raw user token to every service |
| `policyVersion` | PDP/PAP, policy bundle/decision metadata | Let client pick an older policy |
| `assurance/context` | Session/IdP and other trusted sources | Trust `mfa:true` sent by frontend |

### How can context be propagated?

- **Token exchange / down-scoped tokens:** authorization server issues a token for the exact downstream audience and action, constrained by actor/principal/tenant; downstream still checks the object.
- **Internal signed assertions:** gateway/trusted service signs a context payload containing issuer, audience, expiry, nonce/ID, and bindings; downstream verifies signature and policy.
- **Server-issued reference tokens:** downstream looks up actor/context and grants from the authority via an opaque reference; useful when easy revocation is needed.
- **Headers via a trusted proxy:** acceptable only when architecture guarantees no direct path can inject spoofed headers, ingress strips/overwrites headers before emitting, and the service authenticates the gateway/workload; **not a default solution for arbitrary networks**.

No single approach fits every system. Any choice must uphold **integrity, caller binding, tenant, audience, and lifetime**, alongside refresh/revocation mechanisms. **Even with validly signed claims, the service must still check actions and objects against current policy or approved grant scopes.**

## 8. Tenant isolation: the gateway knowing the tenant is not enough

A multi-tenant system might use hostname `alpha.example.test`, route `/t/alpha/reports/R42`, or header `X-Tenant: alpha`. Those inputs **only identify which tenant the request wants to access**; subsequently you must verify:

1. Does the actor hold active membership/permission in **the selected tenant**?
2. Does the token/session or authorization context actually permit that tenant?
3. Does the resource ID resolved from the data-owning service have `resource.tenantId` matching that tenant?
4. Are roles evaluated **per tenant**, or was an admin role from another tenant accidentally used?
5. Do downstream services, workers, caches, and database connections preserve the exact tenant scope throughout the request?

Suppose Alice has `report:update` in `alpha` and only `report:read` in `beta`. Even if the gateway checks `reports:write` from an access token in one tenant, Document Service must still check **`report:update@beta` permission** when editing B17. A `PATCH /tenants/beta/reports/B17` request must not inherit `alpha`'s update privileges.

### How a cross-tenant bug happens across multiple hops

```text
GET /tenants/alpha/reports/R42
  Gateway verifies Alice
  Report API passes X-Tenant: alpha
  Document Service uses a connection pool still set to tenant=beta
  SQL SELECT ... WHERE id='R42'
  => another tenant's data may be returned or wrongly updated
```

In a system where IDs collide across tenants, using `WHERE id = :id` alone is even more dangerous. Even when IDs are globally unique, you must still **authorize tenant and object**: a unique ID only locates an entity, it does not grant permission.

### A set of cross-service invariants

```text
trustedRequestTenant == actorAuthorizedTenant
trustedRequestTenant == resourceTenant
serviceTokenAudience == receivingService
requestedAction == serviceCanonicalAction
effectivePrincipal matches grant/actor context
object/field rules == current in-scope policy
```

Never use information from one object as evidence for another. Checking **R42** while actually writing **R99** is a *check one object, use another* flaw. From resolution through write, the service must preserve the **canonical resource ID**, tenant, and version/predicate.

## 9. Difference between route, function, and object checks

A gateway may enforce:

```text
PATCH /api/reports/*   → requires scope "reports:write"
GET   /api/reports/*   → requires scope "reports:read"
```

This is **coarse transport-level authorization**. The service should translate routes into **business actions**:

| Request or command | Canonical action | Post-gateway conditions |
|---|---|---|
| `GET /reports/R42` | `report:read` | Read permission in tenant, owner/ACL, classification, and field policy |
| `PATCH /reports/R42/title` | `report:update_title` | Edit rights on R42, `draft` state, field allowlist |
| `POST /reports/R42/approve` | `report:approve` | Assigned approver, MFA/SoD, `submitted` status |
| `POST /reports/R42/share` | `report:share` | Can-share, recipient eligibility, grant scope, no privilege amplification |
| `POST /reports/export` | `report:export` | Dedicated export permission, per-row/field filtering, job limits |
| `GET /exports/J91/download` | `export:download` | Scope on exact file/job and tenant, expiry |
| `POST /admin/users/U7/roles` | `user_role:assign` | Grantable roles, tenant admin scope, valid target |

**Broken Function Level Authorization (BFLA)** happens when an actor has read permissions yet invokes ungranted approve/export/admin functions. **Broken Object Level Authorization (BOLA/IDOR)** happens when an actor has `report:update_title` yet edits someone else's report. Overbroad gateway scopes often fail to distinguish either case.

### Function-level Permit does not replace object-level

```text
Gateway:
  scope reports:write       → Permit route
Report Service:
  permission report:update  → Permit function
  owner/ACL on R99          → Deny object
  => Update is not executed.
```

A service may evaluate multiple conditions in one PDP call or as distinct check steps. Ensure **the final decision depends on all mandatory conditions**, not merely whichever condition happened to be checked first.

## 10. TypeScript: deciding permissions on the right report at the service

The example below selects a policy: the user holds `report:update` in the tenant, is **owner or editor ACL** of the report, has sufficient clearance for its classification, and the report is still `draft`. No `Permit` is returned for any route or RPC if mandatory data is missing or violates the schema.

### 10.1. Authorization data model

```ts
type Permission =
  | "report:read"
  | "report:update"
  | "report:approve"
  | "report:export";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Permission[]>>;
  clearance: "internal" | "restricted";
}>;

type TrustedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
  authorizationRevision: number;
}>;

type ReportRecord = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  editorIds: readonly string[];
  readerIds: readonly string[];
  status: "draft" | "submitted" | "approved" | "locked";
  classification: "internal" | "restricted";
  version: number;
  title: string;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const unknown = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });

function permissionsFor(
  subject: SubjectFacts, tenantId: string,
): readonly Permission[] | null {
  const permissions = subject.permissionsByTenant[tenantId];
  return Array.isArray(permissions) ? permissions : null;
}
```

In real code, `TrustedRequestContext` **must never be created by casting from client body/headers**. A trusted adapter must verify tokens/sessions, tenant membership, caller service, protect against spoofed headers, and validate runtime schemas. TypeScript `Readonly` only prevents certain mutations at compile time; **it does not prove provenance, runtime immutability, or authenticity**.

### 10.2. Illustrative PDP function

```ts
function authorizeReportAction(
  subject: SubjectFacts,
  ctx: TrustedRequestContext,
  action: Permission,
  report: ReportRecord,
): Decision {
  if (!subject.id || !ctx.actorId || !ctx.tenantId ||
      !report.id || !report.ownerId || !report.tenantId ||
      !Array.isArray(subject.memberTenantIds) ||
      !Array.isArray(report.editorIds) ||
      !Array.isArray(report.readerIds) ||
      !Number.isSafeInteger(report.version) ||
      report.version < 0 ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return unknown("required_attributes_invalid");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.actorId)
    return deny("invalid_actor_or_session");
  if (report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return deny("tenant_boundary");

  const granted = permissionsFor(subject, ctx.tenantId);
  if (!granted) return unknown("permission_source_unavailable");
  if (!granted.includes(action))
    return deny("action_permission_missing");

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_insufficient");

  const isOwner = report.ownerId === subject.id;
  const isEditor = report.editorIds.includes(subject.id);
  const isReader = report.readerIds.includes(subject.id);

  if (action === "report:read") {
    return isOwner || isEditor || isReader
      ? permit("object_read_allowed")
      : deny("object_read_not_allowed");
  }
  if (action === "report:update") {
    return report.status === "draft" && (isOwner || isEditor)
      ? permit("draft_edit_allowed")
      : deny("object_or_state_not_editable");
  }

  // Other actions require dedicated policies; permissions in a role
  // do not automatically allow approve/export on arbitrary objects.
  return deny("action_not_implemented_in_this_policy");
}
```

The **function + object + tenant + classification + state** conditions apply **inside Report Service** when the service executes `report:update`. If a client sends a fake admin role, the PIP does not return that permission; if R99 belongs to someone else, `object_or_state_not_editable` is returned despite the gateway Permit.

The example intentionally avoids using a role named `admin` to bypass object/tenant checks. If business logic allows a `tenant_admin` to edit certain reports beyond owner/ACL, define explicit rules, exact tenant scope, classification policies, and audits; never put a global `isAdmin ? true`.

### 10.3. Field permissions differ from object permissions

Even when `authorizeReportAction` returns Permit for `report:update`, the caller cannot send:

```json
{
  "title": "Edited report",
  "ownerId": "user:alice",
  "tenantId": "beta",
  "status": "approved"
}
```

That is **mass assignment**: requesting to update one field while attempting to alter owner/tenant/workflow state. The service must use a **DTO allowlist** accepting only `title`, with separate actions for `report:transfer_owner`/`report:approve` if needed. Output JSON serializers must also filter fields by permission before sending to clients or downstream services.

## 11. ReportService must serve as the shared PEP for REST, RPC, and workers

Example of a service with a title-update method, evaluating authorization on the real resource and writing via a conditional repository. Interfaces express the contract to implement in the application:

```ts
interface SubjectPip {
  loadCurrentSubject(id: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  findWithinTenant(
    id: string, tenantId: string,
  ): Promise<ReportRecord | null>;

  updateTitleIfAuthorized(input: {
    canonicalReportId: string;
    verifiedTenantId: string;
    verifiedActorId: string;
    expectedVersion: number;
    validatedTitle: string;
  }): Promise<
    | { kind: "updated"; newVersion: number }
    | { kind: "not_updated" }
  >;
}

interface AuditPort {
  recordDecision(input: {
    requestId: string;
    actorId: string;
    tenantId: string;
    reportId: string;
    action: "report:update";
    decision: Decision;
  }): Promise<void>;
  recordOutcome(input: {
    requestId: string;
    reportId: string;
    outcome: "updated" | "not_updated";
  }): Promise<void>;
}

type UpdateResult =
  | { kind: "updated"; newVersion: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseReportId(raw: unknown): string | null {
  return typeof raw === "string" &&
    /^R[0-9]{1,12}$/.test(raw) ? raw : null;
}

function parseTitle(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const title = raw.trim();
  return title.length > 0 && title.length <= 200 ? title : null;
}

class ReportService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: AuditPort,
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    requestedReportId: unknown,
    proposedTitle: unknown,
  ): Promise<UpdateResult> {
    const reportId = parseReportId(requestedReportId);
    const title = parseTitle(proposedTitle);
    if (!reportId || title === null || !ctx.sessionValid ||
        !ctx.tenantId || !ctx.actorId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    let report: ReportRecord | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadCurrentSubject(ctx.actorId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      return { kind: "unavailable" }; // PIP/DB failure: fail closed
    }
    if (!subject) return { kind: "denied" };
    if (!report) return { kind: "not_found_or_denied" };

    // Action fixed by use case, not taken from req.body.action.
    const decision = authorizeReportAction(
      subject, ctx, "report:update", report,
    );

    try {
      await this.audit.recordDecision({
        requestId: ctx.requestId,
        actorId: ctx.actorId,
        tenantId: ctx.tenantId,
        reportId: report.id,
        action: "report:update",
        decision,
      });
    } catch {
      // Sample policy requires durable audit before mutation.
      return { kind: "unavailable" };
    }
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    try {
      const outcome = await this.reports.updateTitleIfAuthorized({
        canonicalReportId: report.id,
        verifiedTenantId: ctx.tenantId,
        verifiedActorId: subject.id,
        expectedVersion: report.version,
        validatedTitle: title,
      });
      await this.audit.recordOutcome({
        requestId: ctx.requestId, reportId: report.id,
        outcome: outcome.kind === "updated" ? "updated" : "not_updated",
      });
      return outcome.kind === "updated"
        ? { kind: "updated", newVersion: outcome.newVersion }
        : { kind: "conflict" };
    } catch {
      // DB may have committed before outcome audit failed.
      // Do not retry blindly; reconciliation/idempotency handled by system.
      return { kind: "unavailable" };
    }
  }
}
```

**This is illustrative code**, omitting runtime adapters and full production ABAC/assurance checks. The service **must not expose** an `updateUnsafe(id, patch)` method for other controllers to call. If a maintenance path needs special privileges, it must be a separate administrative action, properly authenticated/approved/audited; never enable `skipAuth` for arbitrary callers.

Key takeaway: whether the caller arrives from the HTTP gateway, internal gRPC, or a worker, **the same `updateTitle` operation enforces authorization**, and the repository upholds conditions through write time. A library guard has no effect if another path writes straight to the DB.

## 12. Service-to-service: a downstream call needs two verification layers

A secure interaction model:

```mermaid
sequenceDiagram
    autonumber
    participant U as User Alice
    participant G as API Gateway
    participant A as Report API
    participant T as Token / Grant Authority
    participant B as Document Service / PEP
    participant P as PDP + PIP
    U->>G: PATCH /reports/R42/title, user credential
    G->>G: Verify user credential + route scope
    G->>A: Verified actor context
    A->>A: Check Alice's use-case permissions
    A->>T: Request downstream token with exact audience/scope
    T-->>A: Token proof for Document Service
    A->>B: mTLS + scoped credential + R42/title
    B->>B: Verify caller service, issuer, audience, expiry
    B->>P: Can Alice update R42 in alpha?
    P-->>B: Permit / Deny / Indeterminate
    alt Permit
        B->>B: Enforce field/state/version + write
        B-->>A: Outcome
    else Not Permit
        B-->>A: Deny/unavailable
    end
    A-->>G: Outcome
    G-->>U: Response
```

In the diagram, token exchange/downscoping is **one design option**, not mandatory for every system. If an architecture uses signed assertions or trusted server-side references, the goal remains **the exact caller service, principal, action, audience, tenant, and validity window**. Document Service **must not use Report API's raw user token scopes to infer its own permissions** when the audience does not match.

### A context with clear semantics

```json
{
  "callerService": "report-api",
  "actorId": "user:alice",
  "principalId": "user:alice",
  "targetService": "document-service",
  "action": "report:update",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "issuedAt": "2026-11-28T09:10:00Z",
  "expiresAt": "2026-11-28T09:11:00Z",
  "grantRef": "server-issued-reference"
}
```

The JSON above only illustrates **attribute semantics**, **not a valid token**. Merely seeing `actorId` and `grantRef` in an unverified header/body grants zero authority. Downstream must verify cryptographic proof or perform an authoritative lookup, then fetch resource facts itself and run the PDP.

### Rules on audience, scopes, and token confusion

- **Audience:** credentials issued for `report-api` cannot automatically be used at `document-service`. Check `aud` matches the receiving service.
- **Issuer/signature/algorithm/type:** verify with a reliably configured library; never merely decode JWT, and never accept an ID token in place of an access token unless explicitly allowed by the API.
- **Expiry/not-before:** use the server clock with reasonable tolerance; never extend permissions because a job ran slow.
- **Actor/principal semantics:** distinguish real user, caller service, and delegated principal; never set `sub=alice` and lose the caller service.
- **Scope:** scope is only a **permission ceiling**; scope `reports:write` does not grant object ACL on R99.
- **Revocation:** long-lived self-contained tokens can remain valid after roles/grants are revoked unless introspected/invalidated; a clear freshness strategy is needed.

**Do not forward Alice's refresh token** to microservices "for convenience". Downstream credentials should be **short-lived with narrow audience/scope**, and secrets must never appear in logs or queues. If offline execution is needed, design dedicated grants instead of keeping user sessions alive indefinitely.

## 13. SQL and TOCTOU: gateway decisions do not guarantee safe commits

Even when the gateway and Report Service checked permissions at T1, the report can change at T2:

```text
T1  PDP gives Alice Permit to update R42 (Alice is owner; status=draft).
T2  R42 transfers ownership to Bob or status becomes locked.
T3  Repository runs UPDATE reports SET title=... WHERE id='R42'.
```

With `WHERE id = :id`, the operation could still succeed even though conditions no longer hold. Thus, the repository must enforce at write time:

```sql
UPDATE reports AS r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :canonicalReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.status = 'draft'
  AND r.version = :expectedVersion
  AND (
    r.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedActorId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

**0 rows updated** must be handled as a conflict/deny per policy, not "succeeded with nothing changed". This SQL **does not automatically know** whether the actor holds `report:update` in the tenant, whether the session is still valid, or whether MFA is recent; those are conditions the service PEP/PDP must check from authoritative sources.

When ACLs/roles reside in another service, an `UPDATE` in one database **is not atomic** with permission revocation in the identity service. Appropriate consistency commitments are needed: near-commit rechecks, entitlement revisions, transactions/locks when sharing a data source, or bounded proof TTL/epochs. Never claim a version predicate on reports solves every distributed authorization race.

### Do not check one ID and write another ID

```ts
// WRONG: checks report from path, yet writes target ID from body.
const checked = await reports.findWithinTenant(
  req.params.reportId, trustedTenant,
);
await requirePermit(actor, "report:update", checked);
await reports.updateById(req.body.reportId, req.body);
```

A client could ask to check R42 and write R99. After authorization, retain **the resolved canonical report ID**, allowlist only the `title` field, and attach tenant/owner/version to the conditional write. On the repository side, restrict `updateAny(id, arbitraryPatch)` APIs callable by services lacking PEP gates.

## 14. Reading and exporting data also require service checks

Teams often focus on mutations because of side effects. Yet **list reads, searches, counts, GraphQL, and file downloads** can also leak data even when the gateway authenticates properly.

### Reading a single record

```ts
// Pseudocode: subject/context verified at the service boundary.
async function readReport(
  ctx: TrustedRequestContext,
  candidateId: unknown,
) {
  const id = parseReportId(candidateId);
  if (!id) return { kind: "not_found_or_denied" };
  const [subject, report] = await Promise.all([
    subjectPip.loadCurrentSubject(ctx.actorId),
    reportRepo.findWithinTenant(id, ctx.tenantId),
  ]);
  if (!subject || !report) return { kind: "not_found_or_denied" };
  const decision = authorizeReportAction(
    subject, ctx, "report:read", report,
  );
  if (decision.effect !== "Permit") return { kind: "not_found_or_denied" };
  return {
    kind: "ok",
    // Projection must apply response field policy, never raw entity.
    model: buildAuthorizedReportView(report, subject, ctx),
  };
}
```

Denials on unauthorized resources should avoid leaking owner, classification, or contents via error messages. Whether to return `403` or `404` depends on anti-enumeration policy; the critical rule is **never return unauthorized data**.

### List reads must filter rows before counts/pagination

```sql
SELECT r.id, r.title, r.status
FROM reports AS r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1 FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedActorId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :validatedLimit OFFSET :validatedOffset;
```

This is an **illustrative owner/ACL predicate**; it does not yet include `report:list` permission, classification, ACL expiry, or other view policies. Services must prove that query-optimized authorization **is equivalent to actual policy**. `COUNT(*)`, filters, sorts, facets, and searches can also reveal forbidden existence or attributes; never query the whole tenant and merely hide records in the UI.

### Export/download is a separate action

A `report:read` grant does not automatically permit `report:export`. An export worker may use a service account to query multiple reports, yet the file must contain **strictly the rows/fields the actor is allowed to export** and carry job scope, TTL, and owner/tenant. On download, `GET /exports/J91/download` requires `export:download` or a dedicated file policy; knowing a job ID or holding a signed URL does not grant permissions beyond the URL/grant contract.

**Data protection does not end at API responses**: SSR HTML, GraphQL nested fields, caches/CDNs, object storage, signed URLs, and analytics aggregations are all data paths. Every path capable of disclosing information needs a PEP or equivalent data-scoping mechanism.

## 15. Resource creation, approval, deletion, and permission changes

For `report:create`, the resource does not exist yet; the service must authorize on **the tenant/collection and parent project**, without relying on client-sent `ownerId`/`tenantId`. On commit, the server assigns owner, tenant, and initial status per policy.

```sql
-- PEP already verified report:create and parent policy.
INSERT INTO reports (id, project_id, tenant_id, owner_id, title, status, version)
SELECT :serverGeneratedId, p.id, p.tenant_id,
       :verifiedActorId, :validatedTitle, 'draft', 1
FROM projects AS p
WHERE p.id = :canonicalProjectId
  AND p.tenant_id = :verifiedTenantId
  AND (
    p.owner_id = :verifiedActorId
    OR EXISTS (
      SELECT 1 FROM project_acl AS a
      WHERE a.project_id = p.id
        AND a.tenant_id = p.tenant_id
        AND a.subject_id = :verifiedActorId
        AND a.can_create_report = TRUE
    )
  );
```

This SQL **does not replace** function-level `report:create` permission or tenant membership; those are checked in the service PEP. When 0 rows are inserted, never automatically insert under root or another tenant "to avoid errors".

The following actions require independent policies:

| Command | Additional conditions to evaluate |
|---|---|
| `ApproveReport` | `report:approve`, `submitted` state, assigned approver, maker-checker, assurance |
| `DeleteReport` | `report:delete`, retention/hold, owner/ACL, tenant |
| `ShareReport` | `report:share`, recipient tenant eligibility, grant scope/expiry, no privilege amplification |
| `TransferOwnership` | `report:transfer_owner`, valid recipient, post-transfer version/ACL |
| `AssignUserRole` | `user_role:assign`, admin scope, grantable role allowlist, prevent self-escalation |
| `ExportReport` | `report:export`, field-level, job/file tenant, PII and volume limits |

Having an `admin` role in the gateway does not automatically entitle someone to execute all of these commands. Administrative functions require authorization **by specific permission and at the object/tenant level**.

## 16. Gateway bypass paths in microservices

Not every request arrives from a browser through the public gateway. A service may receive:

- **Internal REST/gRPC:** service A calls service B over a private network.
- **GraphQL:** resolvers execute actions through domain services, sometimes skipping REST controllers.
- **Message queues:** consumers process async commands minutes after the initial request.
- **Webhooks:** third parties send payloads; an intermediate service triggers internal actions.
- **Schedulers/cron:** jobs run on a schedule without an active user HTTP request.
- **CLI/admin tools:** scripts or consoles invoke application services or repositories.
- **Service mesh sidecars:** assist with authn and network-layer policy, yet do not automatically know every resource's owner/ACL.
- **Direct database access:** a workload with broad DB credentials can bypass the application PEP entirely.

### Entry points table for the same action

| Entry point | Actor and scope to verify | Enforcement checkpoint |
|---|---|---|
| `PATCH /reports/R42/title` (REST) | User token, tenant, report update | `ReportService.updateTitle` |
| `Mutation.updateReportTitle` (GraphQL) | GraphQL context actor, tenant, object | Same PEP-protected use case |
| `DocumentService.UpdateTitle` (gRPC) | Caller service identity, user/grant scope, tenant | Resource-owning service PEP |
| `report.update.requested` (queue) | Valid producer, server-issued intent, current/granted authority | Consumer PEP and commit guard |
| `POST /internal/maintenance/update` | Workload/admin with dedicated purpose, approval, resource scope | Maintenance operation with separate policy |
| `ReportImportWorker` (scheduled) | Authoritative system principal and batch scope | Worker PEP + per-object checks |
| `GET /reports/export/:id` | Actor/job/file tenant, download action | Export service / object-storage gate |

If a route is guarded by a `@RequiresRole` decorator yet a GraphQL resolver or queue consumer calls `repository.updateById` directly, **the flaw is not fixed by adding a header at the gateway**. Fix **the path architecture**: all callers must traverse a PEP-protected use case or equivalent mechanism, and direct data-write privileges must be restricted.

### "Internal" HTTP does not mean "authorized"

Never write:

```ts
// WRONG: every request from the private network skips business policy.
if (req.headers["x-internal-request"] === "true") {
  return repository.updateById(req.params.id, req.body);
}
```

An attacker can spoof the header if ingress fails to strip it, exploit SSRF/intermediate endpoints, or compromise a workload permitted on the internal network. Even when `x-internal-request` is added by a trusted proxy, it only attests to **the call path**, not object permissions.

## 17. Messages, queues, and events: authority must exist at execution time

Suppose Alice has export rights on R42 at T1. Report API creates a job and pushes it to a queue; then an admin revokes Alice's role or transfers report ownership before the worker runs.

```text
T1  Alice calls API /reports/export → gateway Permits
T2  Report API enqueues export job
T3  Alice's role/ACL is revoked
T4  Export Worker pulls job and reads reports
```

If the worker simply uses a privileged service account and `{"userId":"alice","tenantId":"alpha"}` from the job payload, the command can still execute against policy.

### Two moments to specify clearly

**At ingress**, the API authenticates the actor and checks permission to **accept the request**; it persists a server-issued intent with action, resource, tenant, actor, scope, expiry, policy version, and idempotency key. **At the consumer**, the worker verifies the producer/source intent and **checks authority before side effects**.

Three applicable strategies:

1. **Current authority:** actor is still active and still holds permission/ACL per current PIP at T4. If the role is gone, the job is Denied.
2. **Scoped delegation/grant:** the job uses a narrow, validly issued grant binding actor/action/resource/tenant/audience/time/revocation; the worker does not need an open browser session.
3. **Approved immutable snapshot:** business logic intentionally allows completing the command based on a protected, time-bounded approval/snapshot even if some permissions changed; policy must state this explicitly, never as default.

**An HTTP `202 Accepted` does not mean the file was exported or the action executed.** Every job has its own status and outcome. A command-receiving service must never treat an "enqueued" event as unlimited permission.

### What checks does the worker need?

```json
{
  "jobId": "job-492",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "selectionRef": "server-validated-selection",
  "issuedBy": "report-api",
  "expiresAt": "2026-11-28T10:00:00Z",
  "authzMode": "current-authority"
}
```

This payload **is only meaningful** if created/read from a trusted server source, not arbitrary JSON sent straight to the broker by a client. The worker must verify service identity/producer, resource selection, authorization mode, expiry/tenant, and user or grant permissions. On queue retries, idempotency and appropriate rechecks are still needed. Generated files must be protected at **download**, not only at enqueue.

### Events do not transfer raw permissions to other services

A `ReportApproved` event may trigger Notification Service to send an email or Billing Service to post an accounting entry. An event from a trusted producer is **evidence of an upstream occurrence**, not automatic permission for another service to email anyone or debit money. The consumer needs policy **for the new action** and the objects/resources it owns. In sagas, compensating actions like `CancelInvoice` also require dedicated workflow/system principals, never `skipAuth`.

## 18. Trust boundaries and least privilege in infrastructure

A multi-layered defense model must distinguish **network policies** from **business authorization**:

| Layer | Purpose | Cannot replace |
|---|---|---|
| **TLS/mTLS** | Secures channels, authenticates workloads when configured properly | User rights on R42, field permissions |
| **Service mesh policy** | Allows service A to call methods/ports on B | ACL/owner/state in B's DB |
| **IAM/workload identity** | Grants workloads rights to use APIs/brokers/storage | End-user BOLA/BFLA |
| **Broker topic ACL** | Who may publish/subscribe to topics | Who may issue `ApproveOrder` on O-42 |
| **Database roles** | Limits tables/queries/operations a workload may execute | SoD/MFA/tenant rules from other PIPs |
| **RLS/DB constraints** | Filters rows and enforces data-layer predicates | Complete business functions and policies |
| **Application PEP/PDP** | Enforces subject–action–resource–context | Cannot replace infrastructure authentication and credential protection |

**Defense in depth** means every layer protects what it can observe, and no layer blindly trusts the preceding layer when it holds its own data or obligations.

### Constraining real privileges of service accounts

If Document Service holds DB credentials allowing updates to every table and Report API holds tokens calling every RPC, a single application guard bug causes severe impact. Grant DB, service mesh, topic publish/subscribe, and object storage rights under **least privilege**. Where possible, separate identities for read services, write services, export workers, and maintenance jobs so one service cannot reach unrelated domains.

An **emergency/break-glass** operation may need broader rights, yet must be a dedicated workflow with approval, scope, TTL, auditing, and monitoring; setting `internal=true` does not suffice.

### PostgreSQL RLS and connection pooling

When using row-level security to enforce tenant boundaries:

```sql
-- Conceptual RLS example: when queries run with transaction-scoped tenant context.
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;

CREATE POLICY reports_tenant_boundary
ON reports
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);
```

The application must set the context **within the appropriate transaction**:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verifiedTenantId, true);
-- Queries/UPDATEs under policy on this connection and transaction.
COMMIT;
```

The `true` parameter in `set_config` scopes the setting to **the current transaction**, reducing the risk of a prior request leaving its tenant setting on a pooled connection. DB configuration must ensure the application role does not bypass RLS via ownership/superuser/`BYPASSRLS`, and policies must be tested across tenant switching, connection reuse, nested transactions, migrations, and connection poolers.

**RLS can block another tenant's data**, yet it does not define `report:approve`, field restrictions, or intra-tenant permissions. If all workloads connect as superuser, expected RLS policies may not execute at all. Never claim to have "solved all authorization" with a single DB policy.

## 19. Caching, consistency, and permission changes between hops

Microservices frequently cache token introspection, entitlements, ACLs, resource metadata, PDP decisions, and JSON responses. If one service retains stale roles while another has revoked access, users see inconsistent outcomes across call paths.

| Cache/State | Mandatory scope | Risk if wrong |
|---|---|---|
| Gateway token/scope | Issuer, audience, subject, TTL | Valid token yet role was revoked |
| Subject entitlements | Subject, tenant, permission revision | Using `editor@alpha` role in `beta` |
| Resource metadata | Tenant, type, ID, version | Stale owner/ACL/status |
| PDP `Permit` decision | Subject, action, resource, tenant, context, policy version, expiry | Reusing R42's Permit for R99 |
| Service-to-service grant | Actor/principal, caller, audience, action, resource, expiry | Token/grant used at wrong service or expired |
| File/job and response cache | Actor/tenant, job, field set, resource ACL revision | Serving data post-revocation/cross-tenant |

A **Permit cache** must have a maximum TTL bounded by proof expiry and an invalidation/recheck strategy matching **revocation commitments**. If a self-contained token remains valid after a role was revoked, the system must document the exact eventual-revocation window; never claim "instant revocation" merely because the DB updated the role. For financial or sensitive commands, recheck near commit or enforce appropriate permission revisions/epochs.

### Cross-service TOCTOU

```text
Gateway checks token: Permit
Report Service checks owner: Permit
Document Service reads R42: version=8
ACL service revokes Alice's access
Document Service writes R42 at version=8?
```

Resource versions detect changes **on the report**, yet ACLs in another service can change without incrementing the report's version. You need **authority source versions**, deadlines, consistency policies, or shared transactions/locks when co-located to satisfy requirements. In distributed systems lacking shared transactions, policies must specify freshness and accepted risks; a single gateway Permit cannot resolve this race.

### HTTP/CDN caches and file storage

An HTML/JSON response containing a sensitive report cannot be recalled from the client merely by deleting an ACL. Services must avoid shared caching of private data, partition cache keys by actor/tenant/field permissions, and set proper headers. Signed file links have their own TTL: if pre-expiry revocation is needed, add a download-time gate, rotate/revoke credentials, or use matching storage controls. **Already-downloaded files** cannot be clawed back by revoking tokens.

## 20. Deny, Indeterminate, StepUp, and inter-service errors

A service must not collapse all PDP/PIP errors into a default boolean. Common effects:

| Effect/scenario | What the PEP must do | What must never happen |
|---|---|---|
| Valid **Permit** | Execute action **and obligations** on allowed object; conditional commit | Expanding to another object/action/field |
| **Deny** | Reject; zero side effects, minimal data disclosure in response | Retrying with an admin service token to bypass the block |
| **Indeterminate** | Fail closed, optionally return unavailable/controlled retry | Treating missing info as permission granted |
| **StepUpRequired** | Require actor to complete fresh assurance; then re-evaluate | Running mutation first and authenticating later |
| Gateway times out yet request reached service | Service still enforces local boundary | Letting all internal requests pass because edge failed |
| Downstream PDP fails | Service blocks side effects, logs proper correlation | Using cached Permit violating TTL/epoch |
| Resource changed after Permit | Conditional update returns 0/conflict | Dropping owner/status/version predicates to "force write" |
| Identity service lacks membership | Never assume current tenant has access | Assigning default tenant or arbitrary viewer/admin role |
| Mandatory audit fails before mutation | Apply chosen fail-closed/outbox mechanism | Committing mutation while dropping mandatory audit |
| Operation committed yet response failed | Query idempotency/outcome, reconcile | Claiming not written or retrying non-idempotent command |

**Fail closed** does not force every case to return HTTP 403. Lack of permission can be 403, out-of-scope resources may be concealed with 404, and PDP unavailable can be 503; the mandatory rule is **without a trusted Permit, never execute the protected action**.

### Policy obligations cannot be ignored

A PDP decision may include:

```json
{
  "effect": "Permit",
  "obligations": {
    "redactFields": ["paymentAccount"],
    "auditRequired": true,
    "maxRows": 100,
    "requireFreshMfa": true
  }
}
```

This is only an example schema; the service PEP must understand and enforce obligations per contract. **Never check only `effect === "Permit"`** and return the entire entity. If mandatory redaction cannot be performed or fresh MFA is unverified, the PEP must not return data or write.

### Mitigating a compromised service

No system fully prevents damage from a compromised service holding unrestricted DB credentials. Defense in depth reduces blast radius via DB least privilege, RLS, separated data ownership, mTLS, workload identity, auditing, and network restrictions. When a service is compromised, you must be able to **revoke service credentials, isolate the workload, and inspect executed actions**, not merely disable one gateway route.

## 21. Cross-service auditing and not confusing Permit with outcome

Gateway access logs like `PATCH /reports/R42 200` are insufficient to conclude Alice was authorized and R42 updated properly. Microservices must correlate **identity, policy decision, resource, and operation outcome** across hops.

### An illustrative event sequence

```json
{
  "eventType": "authorization.decision",
  "traceId": "trace-184",
  "requestId": "req-429",
  "service": "document-service",
  "callerService": "report-api",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:update",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v6",
  "effect": "Permit",
  "reasonCode": "draft_edit_allowed",
  "resourceVersion": 8
}
```

Subsequently, a `report.update_outcome` event may carry `outcome=updated`, `newVersion=9`, or `outcome=conflict` if the conditional write updated nothing. **A `Permit` decision does not mean committed.** For queues, include `jobId`/`commandId`/`attempt`; for delegation/impersonation, add separate real actor and principal/effective user fields. `traceId` aids tracing yet grants zero permissions.

### Never log secrets

Audits should record **minimal metadata** to verify authorization: actor, caller service, tenant, action, resource type/ID, effect, policy version, request correlation, and outcome. Never log raw access tokens, refresh tokens, mTLS private keys, OTPs, signed URLs, full reports/CSVs, PII, or denied field values. Event logs themselves require RBAC/ABAC, retention, and integrity protection as a dedicated resource.

### Monitoring signs of gateway bypass

Indicators to watch:

- Internal RPCs calling sensitive operations without verified actor/grant context.
- Spike in `Deny` at services while the gateway repeatedly Permits the same route/scope.
- Actors with `alpha` tenant roles attempting to access `beta` objects, or scanning sequential IDs in the same tenant.
- Conditional DB updates returning 0 rows repeatedly due to owner/ACL/version mismatches.
- Workers using system principals across too many tenants/resources outside job scope.
- PDP/PIP timeouts causing requests to be parked/rejected; Permit caches living too long.
- Webhooks/GraphQL/admin tools exhibiting bypass paths lacking use-case audits.
- Tokens with wrong audiences, expired grants, or untrusted issuers.

Telemetry helps uncover misconfigurations, **but alerts do not replace blocking**. Detecting anomalous behavior after data has already been returned only aids investigation; it does not undo that disclosure.

## 22. Test matrix: Gateway Permitted—does the service still block accurately?

Test environment setup:

- Tenant `alpha` has R42 (owner Alice, `draft`, `internal`), R99 (owner Bob, `draft`, `internal`), R77 (owner Alice, `locked`), and R88 (`restricted`).
- Tenant `beta` has B17. Alice is editor in `alpha`, viewer only in `beta`; no object ACL on R99/B17.
- API Gateway verifies tokens, issuer/audience, and coarse scopes `reports:read/reports:write`.
- Report API calls Document Service over RPC; Document Service owns the DB. Besides REST, there are GraphQL, queue consumers, an admin CLI, an export worker, and CDN/file storage.
- Policy requires `report:update` in tenant, owner/editor ACL, `draft` status, matching classification, and `title` field allowlist.

| ID | Scenario | Outcome to prove |
|---|---|---|
| M01 | Alice edits title of R42 via gateway with right scope | Gateway Permit, service Permit, DB updates only R42, outcome audited |
| M02 | Alice edits Bob's R99 in the same `alpha` | Gateway may Permit route, yet service **Denies BOLA** |
| M03 | Alice edits `beta`'s B17 using `alpha` write scope | Service blocks tenant/permission even after token passed gateway |
| M04 | Alice edits `locked` R77 | Service/SQL blocks on ABAC state |
| M05 | Alice has `reports:write` scope, PIP lacks `report:update` | Scope does not invent business permission |
| M06 | Alice has update permission, token lacks write scope | Gateway/service contract blocks, never widens token |
| M07 | Alice has `report:update` yet lacks owner/editor ACL on R99 | Function permission does not replace object grant |
| M08 | Alice has only `report:read`, tries calling `report:approve` | Read does not bypass BFLA |
| M09 | Client sends `{"role":"admin","tenantId":"beta"}` | Body never becomes actor/tenant/permission |
| M10 | Client spoofs `X-User-Id: bob` in request | Header never overrides trusted context |
| M11 | Client spoofs `X-Internal-Request: true` | Does not bypass service PEP |
| M12 | Workload connects directly to Document Service RPC, skipping gateway | RPC still authenticates caller and enforces use case |
| M13 | Document Service accepts mTLS yet lacks user/grant authority | Service identity is not treated as business permission |
| M14 | Report API calls Document Service with `aud=report-api` token | Downstream rejects wrong-audience token |
| M15 | Token has bad issuer/signature/expired yet `reports:write` in payload | Unverified claims rejected |
| M16 | Actor wants to update R99, yet assertion was signed for R42 | Resource binding blocks, no cross-object grant transfer |
| M17 | Service A sends RPC with read scope requesting update | Downstream function check rejects |
| M18 | Service A uses `alpha` grant/identity on `beta` report | Tenant and grant scope mismatch |
| M19 | GraphQL mutation calls Document Service directly for R99 | Service blocks identically to REST |
| M20 | Legacy REST route/alias skips controller guard | Shared service PEP still blocks |
| M21 | Admin CLI invokes `updateTitle` without actor context | Running internal CLI grants no default authority |
| M22 | Admin CLI calls unsafe repository directly | Architectural/DB role test catches bypass |
| M23 | Queue worker processes update job with self-declared `userId=alice` | Payload not accepted as proof |
| M24 | Worker processes job after Alice's role was revoked | Current-authority Denies or follows valid grant |
| M25 | Automated service has system principal limited to expired data | Cannot use that principal to arbitrarily update reports |
| M26 | SSR/REST returns internal R42, yet JSON includes restricted fields | Serializer/field policy hides fields |
| M27 | User reads R99 via `GET /reports/:id` despite gateway read scope Permit | Document Service read PEP blocks |
| M28 | User runs `GET /reports` filtering/sorting/counting private set | Only authorized rows/metadata returned |
| M29 | Export worker reads entire tenant with service credential | Never exports rows/fields outside actor job scope |
| M30 | User knows another tenant's job ID and calls download | File/job PEP blocks object access |
| M31 | R42 changes owner after PDP Permit, before UPDATE | SQL owner/ACL/version predicate blocks unauthorized write |
| M32 | Editor ACL revoked in another service after PDP Permit | Complies with consistency/revision commitment, not assuming gateway guarantees |
| M33 | Two requests update R42 with the same `expectedVersion` | No lost update; one hits conflict/version check |
| M34 | Request checks R42 while body passes `reportId=R99` | Writes only canonical R42 and allowlisted fields |
| M35 | Client uses patch to alter `ownerId`, `tenantId`, or `status=approved` | Mass assignment blocked; separate function permissions required |
| M36 | `beta` tenant context remains on pooled DB connection | RLS/transaction-scoped context prevents `beta` row leaks |
| M37 | DB app role bypasses RLS via owner/superuser config | Test catches and fixes role; never falsely claims RLS blocks |
| M38 | Gateway PDP times out | Exception does not turn into Permit; service preserves boundary |
| M39 | Service PDP/PIP times out despite gateway Permit | Service returns Indeterminate/fails closed, no writes |
| M40 | Service mandatory audit fails to save before mutation | Does not write if policy requires durable audit |
| M41 | DB commits, then response/audit outcome fails | Reconciliation/idempotency present; no blind update retry |
| M42 | Role revoked while PDP cache still holds R42 Permit | Cache invalidation/recheck within committed freshness |
| M43 | Cached Permit for R42 action applied to R99 | Cache key includes actor/action/resource/tenant/policy revision |
| M44 | User switches tenant while old request is in flight | Stale response/session context cannot write to new tenant |
| M45 | Webhook spoofs `ReportApproved` event to invoke downstream | Downstream producer authn and action policy block |
| M46 | Valid producer event triggers `CapturePayment` | Payment service enforces its own policy/payment state |
| M47 | DLQ replays old update message after owner changed | Replay does not bypass permissions/object/expiry/version |
| M48 | GraphQL nested `report.attachments` points to another report's attachment | Parent-child relation and object/field checks applied |
| M49 | Tenant admin with `user_role:assign` tries granting platform superadmin | Grantable-role policy prevents escalation |
| M50 | User has create rights in `alpha` yet body sets another owner/`beta` tenant | Create service takes owner/tenant from trusted context |
| M51 | Service 403/404 leaks owner/metadata of R99 | Zero data leaked in error response |
| M52 | New policy revokes permission while gateway still holds stale role | Service decides using authoritative source/committed freshness |
| M53 | CDN caches Alice's HTML/JSON and serves to Bob | Private cache partitioning/field policy blocks |
| M54 | Delegated token expired while caller is internal mTLS service | Service identity does not bypass grant expiry |
| M55 | Support impersonation actor with read-only tries calling update | Dual identity/scope restricts downstream actions |
| M56 | System lacks route authz metadata for new API | Default deny/CI coverage, never auto-opens |

### Test by boundary, not just by endpoint

**Asserting HTTP 403 alone is insufficient.** For M02/M03/M04/M31/M35, re-read the DB row/version and outbox to confirm **zero side effects**. For M26–M30/M48/M53, inspect actual **JSON/HTML/file/cached responses** to confirm no out-of-scope data appears. For M12–M24, invoke each service/RPC/worker entry point directly to prove bypassing the gateway still cannot bypass the PEP.

True **Permit** cases like M01 are also essential: a test suite that blindly rejects every request fails to prove correct business authorization. Each tenant should have **both** an allowed object and a forbidden object **in the same tenant** so BOLA isn't missed, plus an object in another tenant to verify isolation boundaries.

## 23. TypeScript unit tests: service PEP is not fooled by gateway Permit

Examples use types/functions from sections 10–11 and Jest/Vitest syntax. Control tests verify Alice can edit **R42**, yet cannot edit **R99** or `beta` reports even when the gateway lets the request through.

```ts
const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  memberTenantIds: ["alpha", "beta"],
  permissionsByTenant: {
    alpha: ["report:read", "report:update"],
    beta: ["report:read"],
  },
  clearance: "internal",
};

const ctx: TrustedRequestContext = {
  actorId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
  requestId: "req-429",
  authorizationRevision: 12,
};

const r42: ReportRecord = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  editorIds: [],
  readerIds: [],
  status: "draft",
  classification: "internal",
  version: 8,
  title: "Plan",
};
const r99: ReportRecord = {
  ...r42, id: "R99", ownerId: "user:bob",
};

// 1. Permit when function, object, tenant, and status all match.
expect(authorizeReportAction(
  alice, ctx, "report:update", r42,
).effect).toBe("Permit");

// 2. Has function permission, lacks ACL on R99.
expect(authorizeReportAction(
  alice, ctx, "report:update", r99,
).effect).toBe("Deny");

// 3. Cannot use alpha role on beta resource.
expect(authorizeReportAction(
  alice, ctx, "report:update", { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// 4. Cannot edit locked report or exceed clearance.
expect(authorizeReportAction(
  alice, ctx, "report:update", { ...r42, status: "locked" },
).effect).toBe("Deny");
expect(authorizeReportAction(
  alice, ctx, "report:update",
  { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// 5. Invalid session/actor must be blocked.
expect(authorizeReportAction(
  alice, { ...ctx, sessionValid: false }, "report:update", r42,
).effect).toBe("Deny");
expect(authorizeReportAction(
  alice, { ...ctx, actorId: "user:bob" }, "report:update", r42,
).effect).toBe("Deny");

// 6. Missing role/attributes must never produce Permit.
expect(authorizeReportAction(
  { ...alice, permissionsByTenant: { beta: ["report:read"] } },
  ctx, "report:update", r42,
).effect).toBe("Indeterminate");

// 7. Unimplemented action in this policy does not auto-Permit.
expect(authorizeReportAction(
  alice, ctx, "report:approve", r42,
).effect).toBe("Deny");
```

### Service test: never invoke repository write on Deny

```ts
let writes = 0;
let auditDecisions = 0;

const testPip: SubjectPip = {
  loadCurrentSubject: async () => alice,
};
const testRepo: ReportRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
  updateTitleIfAuthorized: async input => {
    writes++;
    // Simulates conditional predicate; real SQL needs integration tests.
    return input.canonicalReportId === "R42" &&
      input.verifiedTenantId === "alpha" &&
      input.verifiedActorId === "user:alice" &&
      input.expectedVersion === 8
      ? { kind: "updated", newVersion: 9 }
      : { kind: "not_updated" };
  },
};
const testAudit: AuditPort = {
  recordDecision: async () => { auditDecisions++; },
  recordOutcome: async () => {},
};
const service = new ReportService(testPip, testRepo, testAudit);

// Gateway may have Permitted reports:write scope, yet service still Denies.
const denied = await service.updateTitle(ctx, "R99", "Unauthorized");
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

const updated = await service.updateTitle(ctx, "R42", "Updated");
expect(updated).toEqual({ kind: "updated", newVersion: 9 });
expect(writes).toBe(1);

const betaDenied = await service.updateTitle(
  { ...ctx, tenantId: "beta" }, "R42", "Wrong tenant",
);
expect(betaDenied.kind).toBe("not_found_or_denied");
expect(writes).toBe(1);
expect(auditDecisions).toBeGreaterThan(0);
```

**Limitations of unit tests:** Mock repositories do not prove the DB enforces tenant/ACL/status/version, that the gateway strips spoofed headers, that downstream tokens carry the right audience, or that workers cannot bypass checks. Integration tests must run with **at least two users, two tenants, and one locked resource**, invoking REST, gRPC, GraphQL, and jobs, while verifying actual SQL/DB state, file output, audits, and credential validation.

### A high-value integration test

```text
Given:
  Gateway authenticates Alice, Permits coarse scope reports:write.
  Alice has report:update in alpha.
  R42 belongs to Alice; R99 belongs to Bob, also in alpha.

When:
  Call PATCH /reports/R99/title via gateway.
  Call equivalent GraphQL mutation and internal RPC.

Then:
  Gateway may forward request to Report API.
  Document/Report Service rejects R99 on object policy.
  No row of R99 changes; no R99 update event is emitted.
  Audit preserves actor Alice, tenant alpha, canonical action, and Deny.
  Valid call to R42 updates exactly once.
```

To test races, transfer R42's owner to Bob **after** the PDP returns Permit but **before** the SQL `UPDATE`. Expect the conditional write to return 0 rows and emit no `ReportUpdated` event. If ACLs live in a PIP in another database, separately test the consistency/revision mechanism per commitment.

## 24. Case study: Gateway is secure yet the service leaks permissions

A SaaS app comprises `API Gateway`, `Project Service`, `Document Service`, and `Export Worker`. Two tenants: `north` and `south`. User **Mai** has the `project_editor` role in `north`, yet only `viewer` in `south`. Document Service manages:

| Document | Tenant | Owner | Mai's ACL | Status |
|---|---|---|---|---|
| `N-101` | north | Mai | Owner | draft |
| `N-102` | north | Bình | None | draft |
| `N-103` | north | Mai | Owner | locked |
| `S-201` | south | Mai | Owner | draft |

Project Service only checks the `documents:write` scope forwarded by the gateway, then calls Document Service with service credential `project-api`. Document Service exposes an RPC:

```ts
// VULNERABLE CODE: for analysis only.
async function saveDocument(request: RpcRequest) {
  if (!request.serviceAuthenticated) throw new Error("unauthorized");
  await db.documents.update({
    id: request.documentId,
    changes: request.patch,
  });
  return { success: true };
}
```

Besides REST, a GraphQL mutation `saveDocument` calls this RPC directly. Export Worker consumes messages:

```json
{
  "actorId": "mai",
  "tenantId": "north",
  "action": "document:export",
  "selection": ["N-101", "N-102"]
}
```

The worker currently holds DB credentials to read all documents. An admin revoked Mai's editor role after the message was enqueued but before the worker executed.

### Analysis requirements

1. **What does the gateway prove and fail to prove?** Explain why `documents:write` scope is insufficient to edit N-102.
2. **How does caller service identity differ from user authority?** Why is checking `serviceAuthenticated` and allowing all updates a confused deputy?
3. **Per-tenant authorization:** May Mai edit N-101, N-102, N-103, S-201, assuming status/roles are evaluated before revocation?
4. **Trusted context:** Design proof for actor, principal, tenant, action, audience, and TTL when Project Service calls Document Service. Which claims require issuer/cryptographic verification or authoritative lookup?
5. **Service PEP:** Write the signature `DocumentService.updateTitle(ctx, documentId, title)` and function + object + tenant + status policy. Must block both GraphQL and internal RPCs.
6. **SQL:** Write the conditional update for canonical document ID, tenant, owner/ACL, `draft`, and version; explain how it mitigates TOCTOU.
7. **Mass assignment:** Why must patches containing `ownerId`, `tenantId`, `approvedBy`, or `status` be rejected from the title-edit use case?
8. **Export Worker:** Under current-authority policy, how should the message be handled once Mai loses her role? If using a bounded grant, what additional proof/revocation/expiry is needed?
9. **Exported data:** May the worker export both N-101 and N-102? How do `document:read` and `document:export` differ?
10. **Caching and auditing:** Design a key distinguishing Mai/north/south/document/action, logging actor/caller/decision/commit, and testing revocation.
11. **Bypass path testing:** Propose at least 12 test cases covering direct gRPC, GraphQL, cross-tenant, different owner, locked, wrong-audience token, broad service principal, PIP timeout, stale role, job replay, DB connection pool, and one positive case.
12. **Least-privilege architecture:** How should credentials be constrained across gateway, Project Service, Document Service, Export Worker, and DB so one flaw does not expose all data?

### Solution hints

In `north`, **N-101** may be Permitted for update while Mai still holds `document:update`, ownership, and `draft`; **N-102** must be Denied for lacking owner/ACL; **N-103** must be Denied because it is `locked`; **S-201** cannot use `north`'s editor role when Mai is only a viewer in `south`. A gateway `Permit` **never automatically authorizes** any operation inside Document Service.

For exports, a queue payload containing `actorId` and `selection` **does not prove permission**. The worker needs a server-issued intent and valid permissions/grants at execution time per policy; N-102 must not be exported if Mai lacks object permissions even though the job was requested in `north`. If Mai's role is revoked before execution and the system uses current-authority, the worker must Deny without creating a file. Audits must distinguish `request accepted`, `execution denied`, and `file created`.

## 25. Implementation checklist and key takeaways

Before promoting a new microservice or API to production, confirm:

1. **Never equate gateway Permit with service Permit.** Gateway checks authn/coarse scope; the data-owning service checks action/resource/context.
2. **Every entry point has a PEP:** HTTP REST, GraphQL, gRPC, queues, webhooks, schedulers, CLIs, admin tools, and background jobs never bypass the use case.
3. **Actor and service identities remain separate:** authenticate caller workload and origin subject/principal; never borrow service credentials as user permissions.
4. **Context has trusted provenance:** issuer, audience, signature/lookup, expiry, tenant, and actor binding; strip spoofed headers and distrust roles/owners in the body.
5. **Properly scoped RBAC/ABAC:** evaluate per-tenant permissions, canonical actions, owner/ACL, classification, state, assurance, and purpose.
6. **No default permissions by network:** internal mTLS, service mesh, or broker ACLs do not replace object/field authorization.
7. **Never check one object and use another:** canonical resource ID, tenant, and version are preserved across services and down to the DB.
8. **Create/update/approve/export/delete have distinct actions:** never use a broad `reports:write` to allow workflow/owner/grant changes.
9. **Field-level and data projection:** lists, searches, SSR, JSON, nested GraphQL, file exports, and analytics never leak out-of-scope rows/fields.
10. **Conditional read/write and DB defense:** tenant predicates, ACLs, state, optimistic versions, and RLS/DB roles with connection pooling are properly configured.
11. **Consistency/revocation defined:** cached Permits, entitlement revisions, grant TTLs, and object states do not violate freshness commitments.
12. **Async jobs hold authority at execution time:** user/grant/system principals and tenant/job scopes are proven at the worker, not read from self-declared payloads.
13. **No privilege escalation through admin:** role grantability, tenant scope, delegation/impersonation, and break-glass have dedicated policies/approvals/audits.
14. **Fail closed when facts are insufficient:** PDP/PIP unavailable, wrong-audience tokens, missing permissions, and policy errors never become Permit.
15. **Obligations are enforced:** mandatory auditing, masking, row limits, and step-up are never skipped after a Permit effect.
16. **Audits record true outcomes:** preserve actor, caller service, principal/grant if present, action, resource, tenant, policy decision, and DB/job/file outcome; never log secrets.
17. **Protect shortcuts:** restrict DB credentials, unsafe repositories, admin RPCs, direct broker publishes, and unguarded internal endpoints.
18. **Test both happy paths and unauthorized paths:** one authorized user/tenant/resource, a different owner in the same tenant, another tenant, and all entry points.
19. **Test races and failures:** owner/ACL changing at commit, expired tokens, revoked roles, stale cached Permits, duplicate jobs, PDP timeouts, connection pool reuse.
20. **Review when adding new services/actions:** route mappings, downstream audiences, caller scopes, PIP data, policy versions, and negative tests are updated in sync.

### Self-check with three questions

Before concluding a request is secure, ask:

1. **Who is truly acting, on whose behalf, and what evidence binds them?**
2. **Which resource will the final service touch, and does it check permissions on that exact resource/tenant/action?**
3. **If the gateway is bypassed, tokens/roles change, or the request comes from a worker, what mechanism still blocks unauthorized operations?**

If any of these three questions lacks a verifiable answer, the design **cannot be considered to enforce authorization completely**, even if JWT validation and route scopes are configured at the gateway.

**Key takeaway:** **The gateway is an important perimeter check, not a free pass for microservices to blindly trust and execute unconditionally.** Services owning business logic or data must enforce **subject – action – resource – context** with per-tenant, object, field, and state permissions; caller service identity does not replace user authority. Combining service PEPs, trusted PDP/PIP, least privilege, conditional DB operations, consistent caching/revocation, auditing, and bypass testing helps microservices prevent BFLA, BOLA, confused deputy, and cross-tenant data leakage.
