# Missing authorization check

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **missing authorization check** is and why an already authenticated user can still perform unauthorized access or actions.
- Identify where authorization must be enforced by **subject, action, resource, and context** across APIs, services, data queries, and background jobs.
- Distinguish missing function-level checks, missing object-level checks, missing tenant checks, and missing field-level authorization.
- Fix code paths with missing permission checks by applying **deny by default** and the principle of **least privilege** on the server.
- Write regression tests that detect cases where an API appears to respond properly yet still reads, modifies data, or triggers unauthorized side effects.

## 1. What is a missing authorization check?

A **missing authorization check** occurs when an execution point processes a sensitive request **without verifying that the current subject is authorized to perform the exact action on the exact resource within the current context**. This flaw also occurs when an alternative call path, conditional branch, background job, or newly added endpoint bypasses the authorization check enforced by other paths.

Two distinct steps must be separated:

| Step | Question to answer | Example |
| --- | --- | --- |
| **Authentication** | Who is sending the request? Is the session/token valid? | A valid token belongs to `alice` |
| **Authorization** | Is `alice` allowed to perform that action on that resource, in this tenant and context? | Does `alice` have `report:export` permission on `report-42` in `org-a`? |

A validly signed JWT, an unexpired session cookie, or an HTTP request that has passed authentication middleware **does not by itself prove** that the user is authorized to perform all functions.

A system can model an authorization decision as:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY

subject: alice, tenant-scoped roles, account status
action:  report:export
resource: report-42, tenant, owner, status, classification
context: effective tenant, MFA, time, business conditions
~~~

If the system only checks `subject != null` and then executes `report:export`, the `ALLOW` or `DENY` decision step has been skipped.

### Illustration: authenticated successfully but insufficiently authorized

Suppose Binh is only a `viewer` in tenant `org-a`. The API provides:

~~~http
POST /api/tenants/org-a/reports/report-42/export
Authorization: Bearer <binh-token>
~~~

Binh authenticates validly, but the policy requires the `report:export` permission. If the server only verifies the token and immediately generates the export file, **the flaw is a missing authorization check**, even though the response is `202 Accepted` and there is no authentication error.

To prevent this flaw, the backend must verify at least: Binh is still active, holds `report:export` permission, the report belongs to the right tenant, report/session conditions are satisfied, and the operation is permitted at execution time.

## 2. Why are checks often missed?

Applications rarely omit authorization intentionally. Many flaws stem from checking permissions in **one place** while actual execution flows through **another path**:

| Cause | Symptom | Consequence |
| --- | --- | --- |
| Only hiding buttons in the UI | `Delete` button is hidden from viewer, but URL remains callable | Calling the API directly to delete |
| Middleware only checks login | Handler runs if `req.user` exists | Any authenticated user can call privileged functions |
| Checking broad role while omitting resource | `hasRole("editor")` is the only condition | An editor in tenant A modifies tenant B's object |
| New endpoint lacks guard | `GET` has guard, `PATCH` or `/bulk` route does not | An API variant bypasses policy |
| Check at controller but service has other callers | Job, event consumer, or GraphQL calls service directly | Internal execution path bypasses authorization |
| Ignoring policy store errors | Timeout is interpreted as `ALLOW` | Infrastructure failure opens access |
| Trusting client-supplied attributes | Client supplies `role=admin`, `tenantId`, or `ownerId` | Forging authorization attributes |
| Checking only before enqueueing | Worker uses stale decision after permission is revoked | Asynchronous execution exceeds privileges |

These flaws share a root cause: **failing to define and enforce a consistent authorization policy at every point capable of producing an effect**.

## 3. Distinguishing missing checks across levels

### 3.1. Missing function-level authorization — Broken Function Level Authorization (BFLA)

A user lacking permission to access a **function** can still execute that function.

Example: any authenticated user can call `POST /api/admin/users/{id}/disable` because the route only uses authentication middleware and lacks a `user:disable` check.

Mitigation: bind each action to the appropriate policy and verify on the server, even when the function is hidden in the UI.

### 3.2. Missing object-level authorization — Broken Object Level Authorization (BOLA/IDOR)

A user has permission to perform the **type of action**, but lacks permission on the **specific object**.

Example: Alice is allowed to read her own `document-101`, but changes the ID in the URL to `document-102` belonging to Bob and can still read its data.

Mitigation: after fetching or querying the resource, verify ownership, sharing, ACL, relationships, and current policy attributes. A generic `viewer` role is not sufficient to grant read access to every document.

### 3.3. Missing tenant check

A subject holds a valid role in tenant `org-a` yet operates on a resource in `org-b`. This may be a variant of BOLA or a tenant-scope authorization flaw.

Example: a `tenant-admin` of `org-a` sends `POST /api/tenants/org-b/members/{id}/roles` and is allowed to update roles in `org-b`.

Mitigation: obtain the resource's tenant from an authoritative source, verify against membership, and **scope roles to the tenant**. Do not trust a tenant merely because the client placed it in the URL or header.

### 3.4. Missing field-level authorization

An API allows users to edit their profile, but inadvertently accepts `role`, `isAdmin`, `approvedBy`, or sensitive fields outside the allowed scope.

Example: sending `PATCH /users/me` with `{"displayName":"Alice","isAdmin":true}`. If the server automatically updates all fields, Alice can escalate privileges.

Mitigation: restrict fields by action and role; clearly separate administrative APIs from personal profile editing APIs. Also check **returned** data to avoid leaking restricted fields in responses.

These flaw categories are related but not identical. BFLA focuses on **functions**, BOLA on **objects**, tenant checks on **organizational scope**, and field-level checks on data **attributes**. A single endpoint can suffer from multiple flaw types simultaneously.

## 4. Flowchart of how the flaw occurs

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Authentication middleware"]
    B --> C{"Valid session/token?"}
    C -->|No| X["401 / reject"]
    C -->|Yes| D["Handler fetches resource"]
    D --> E{"Current authorization check present?"}
    E -->|No| F["FLAW: executes despite lacking permission"]
    E -->|Yes| G["Evaluate subject, action, resource, context"]
    G --> H{"Decision = ALLOW?"}
    H -->|No| I["Fail safely, no side effects"]
    H -->|Yes| J["Execute within allowed scope"]
~~~

Authorization enforcement must not exist only in the UI. The **Policy Enforcement Point (PEP)** must reside on the server where it can block access, data writes, or job creation; the **Policy Decision Point (PDP)** evaluates the policy. The PEP and PDP may live in the same service or be separate components.

A system with an API gateway and shared middleware still needs decisions based on the **specific resource** when an action depends on owner, object state, tenant, or ABAC. Specialized constraints can be checked at the service or data query layer, provided no bypass path exists.

## 5. Code example: from an unprotected endpoint to a protected endpoint

### 5.1. Vulnerable code

Suppose an Express/TypeScript API handles report exports:

~~~ts
// Insecure example: requireLogin only authenticates identity.
app.post(
  "/api/tenants/:tenantId/reports/:reportId/export",
  requireLogin,
  async (req, res) => {
    const report = await reportRepository.findById(req.params.reportId);
    if (!report) return res.sendStatus(404);

    const job = await exportQueue.enqueue({
      reportId: report.id,
      requestedBy: req.user.id
    });

    return res.status(202).json({ jobId: job.id });
  }
);
~~~

This code knows who the user is, yet **never asks whether the user is allowed to perform `report:export`**. It also fails to verify that `report.tenantId` matches a valid tenant of the caller, fails to check mandatory context, and enqueues the job without an authorization decision.

### 5.2. Safer code pattern

The following example uses a policy service to evaluate the current permission set. Function names are illustrative interfaces that must be implemented according to the application's specific framework and data model.

~~~ts
type Principal = {
  id: string;
  sessionId: string;
};

type AuthzDecision = "ALLOW" | "DENY";

app.post(
  "/api/tenants/:tenantId/reports/:reportId/export",
  requireLogin,
  async (req, res, next) => {
    try {
      const principal: Principal = req.authenticatedPrincipal; // Server-authenticated
      const requestedTenantId = req.params.tenantId;

      // Scope in resource query; tenantId from path does NOT grant permission by itself.
      const report = await reportRepository.findByIdAndTenant(
        req.params.reportId,
        requestedTenantId
      );
      if (!report) return res.sendStatus(404);

      // Load status, membership, roles, ACL, and context from authoritative sources.
      const context = await authorizationContext.loadCurrent({
        principalId: principal.id,
        tenantId: report.tenantId,
        resourceId: report.id,
        sessionId: principal.sessionId
      });

      const decision: AuthzDecision = await policyEngine.authorize({
        subjectId: principal.id,
        action: "report:export",
        resource: report,
        context
      });

      if (decision !== "ALLOW") return res.sendStatus(403);

      // The system must re-check authorization at the worker upon execution
      // or use a scoped delegation mechanism with an explicit expiration.
      const job = await exportQueue.enqueue({
        reportId: report.id,
        tenantId: report.tenantId,
        requestedBy: principal.id
      });

      return res.status(202).json({ jobId: job.id });
    } catch (error) {
      return next(error); // Error handler must never default to ALLOW.
    }
  }
);
~~~

**Important assumption:** `authorizationContext.loadCurrent` and `policyEngine.authorize` must determine account status, tenant-scoped permissions, object-level permissions, and business conditions from authoritative data. If authorization data cannot be verified due to a dependency failure, the system must **fail closed** for sensitive actions.

The code must also address race conditions if permissions or resource states can change between check time and job creation. For high-risk operations, use transactions, data versioning, or appropriate synchronization to keep checks and effects consistent; **do not treat a single `ALLOW` as an indefinite permit**.

### 5.3. Workers must verify authorization at execution time

If an export task is enqueued at 10:00 but executes at 10:10, the user's permission may have been revoked at 10:05. A worker running with a service account permitted to read all reports **must not automatically convert its system privilege into permission to export anything for the requester**.

~~~ts
async function processReportExport(job: ExportJob) {
  const report = await reportRepository.findByIdAndTenant(
    job.reportId,
    job.tenantId
  );
  if (!report) throw new JobRejectedError("RESOURCE_NOT_FOUND");

  const decision = await policyEngine.authorizeFresh({
    subjectId: job.requestedBy,
    action: "report:export",
    resource: report,
    context: await authorizationContext.loadForJob(job, report)
  });

  if (decision !== "ALLOW") {
    await audit.recordExportRejected(job.id, "ACCESS_DENIED");
    throw new JobRejectedError("ACCESS_DENIED");
  }

  return exportService.generateWithinAuthorizedScope({
    reportId: report.id,
    tenantId: report.tenantId
  });
}
~~~

If the business genuinely requires granting a job authority **independent of subsequent user permission changes**, a delegation mechanism with explicit scope, expiration, revocation policy, and audit must be designed. Never substitute a boolean flag `isAuthorized=true` saved at enqueue time for that mechanism.

## 6. Where to place authorization checks so none are missed

### 6.1. API gateway and middleware

Middleware fits uniform requirements such as "must have a logged-in session", "token matches audience", or "authenticated service". Middleware can also check the scope of an explicit action.

However, a guard like `hasRole("editor")` may lack information about owner, tenant, or resource state. Push object-level authorization checks to the point that holds authoritative data, while ensuring **every path to a side effect** passes through the required check.

### 6.2. Service layer and data mutation points

If `ReportService.deleteReport()` can be invoked from REST, GraphQL, scheduled jobs, or event consumers, placing a guard only on the REST controller is insufficient. Consider a service interface that requires `principal` and `authorization context`, enforcing permissions before execution.

Special execution paths must be explicitly defined: does an internal task run under a service account's authority or on behalf of a user? If on behalf of a user, preserve actor, tenant, action, and resource details and apply the corresponding delegation policy.

### 6.3. Data queries and bulk access

A list endpoint like `GET /documents` may have read-permission middleware yet still return documents from another tenant if the query lacks tenant or ACL conditions.

Illustrative example:

~~~sql
-- Missing tenant scope: can return unauthorized documents.
SELECT id, title, tenant_id
FROM documents
WHERE status = 'published';

-- Example query scoped to a server-verified tenant.
SELECT id, title, tenant_id
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND status = 'published';
~~~

A tenant condition is only **one layer of control**. Where object-level sharing, ownership, or complex ACLs apply, queries must enforce the corresponding authorization filters or check each object before returning. Avoid loading all results and paginating **before** filtering permissions: out-of-scope data can skew totals, pagination, search suggestions, or leak metadata.

For batch APIs, never authorize an entire batch based solely on the first element being valid; define a policy for unauthorized items (reject the whole batch or return partial results) and check permissions **per resource**.

### 6.4. Alternative endpoints and API variants

The same functionality may be exposed through:

- REST `GET`/`POST`/`PATCH`/`DELETE`; `/bulk`, `/export`, `/download` endpoints.
- GraphQL queries, mutations, nested resolvers, and subscriptions.
- gRPC services, message consumers, and background workers.
- WebSockets, streaming responses, or long-lived connections.
- Legacy API versions `/v1`, route aliases, callbacks/webhooks, internal admin paths.

**Adding a single execution point while forgetting its guard is enough to introduce a vulnerability.** Authorization checks should be bound to the **business action** in a layer shared by all callers, while keeping protocol-specific guards at the boundary.

### 6.5. Field-level permissions and responses

Write-permission checks do not protect read data. A user may be permitted to read general account information without being allowed to view `secretKey`, `salary`, or sensitive attributes.

Once object-level read access is confirmed, apply **field-level authorization** when selecting returned data. Prefer DTOs/field allowlists per permission; do not return raw ORM objects assuming the client will hide unauthorized fields.

## 7. Deny by default and error handling

A sound policy treats **the absence of an explicit `ALLOW`** as unauthorized. This includes missing roles, resource not found, missing tenant information, malformed ACL data, or a policy engine failing to return a trustworthy decision.

| Situation | Recommended behavior |
| --- | --- |
| No valid session/token | `401` per API contract |
| Authenticated but lacking permission | `403` or `404` if policy conceals resource existence |
| Resource does not exist or out of access scope | `404` or appropriate response, no data leakage |
| Policy service timeout or missing required attribute | Fail safely or service error; **execute no side effects** |
| Permission revoked after session issuance | Check current permissions; do not rely on stale `ALLOW` |
| Client sends self-asserted `role`/`isAdmin`/`tenantId` | Do not use as proof of authority; read server source |

Avoid `try/catch` blocks with a fallback like "if policy service fails, allow to preserve availability". Choice of HTTP status may vary by contract, but **protecting side effects** must be consistent.

Additionally, avoid exposing excessive detail about internal roles, policies, or confidential resource names in error responses. Audit logs may record details needed for operations, but should not contain bearer tokens, cookies, passwords, or unnecessary sensitive data.

## 8. Testing to uncover missing authorization paths

Testing only **unauthenticated** users is insufficient. You must test **authenticated but unauthorized** users across different objects and tenants.

### 8.1. Baseline test matrix

| Scenario | Illustrative request | What to verify |
| --- | --- | --- |
| Function-level permission | Viewer calls `POST /admin/users/disable` | Denied; target account is not disabled |
| Object-level permission | Alice reads a document shared only with Bob | Denied or existence concealed; no content leaked |
| Cross-tenant | Admin of `org-a` modifies member of `org-b` | Denied; `org-b` role unchanged |
| Field-level permission | User sends `isAdmin=true` in profile update | No privilege escalation in DB or new tokens |
| ABAC | Editor updates report in `locked` state | Denied; content unchanged |
| MFA / high-risk action | Has export role but MFA expired | Requires step-up or denied |
| Revocation | Reusing same token after permission revocation | Can no longer exercise old permission |
| Batch/list | Batch containing authorized and unauthorized resources | Does not leak or modify out-of-scope items |
| Async | Revoke permission after enqueue, before execute | Worker enforces policy at execution time |
| Infrastructure failure | Policy store timeout | Sensitive endpoint does not grant default access |
| Bypass route | Calling REST alias or corresponding GraphQL mutation | Enforces same constraints as primary API |
| Race condition | Permission revoked concurrently with resource update | Outcome preserves consistency, no unauthorized write |

### 8.2. Integration test example

The TypeScript snippet below illustrates testing real API behavior using `Vitest` syntax. Helpers `createFixture`, `api.as`, and `db` are assumed components of the project's test suite.

~~~ts
import { describe, it, expect } from "vitest";

describe("missing authorization check regression", () => {
  it("rejects export without permission and creates no job", async () => {
    const f = await createFixture();
    const before = await f.db.listExportJobsForReport("report-a1");

    const res = await f.api.as("alice-viewer").post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );

    expect(res.status).toBe(403); // Per example API contract.
    expect(await f.db.listExportJobsForReport("report-a1"))
      .toEqual(before);
  });

  it("blocks an editor from updating an object in another tenant", async () => {
    const f = await createFixture();
    const before = await f.db.getReport("report-b1");

    const res = await f.api.as("bob-editor-org-a").patch(
      "/api/tenants/org-b/reports/report-b1",
      { title: "unexpected change" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getReport("report-b1")).toEqual(before);
  });

  it("does not accept role escalation through profile update", async () => {
    const f = await createFixture();
    const before = await f.db.getPrivilegeSnapshot("alice-viewer");

    await f.api.as("alice-viewer").patch("/api/users/me", {
      displayName: "Alice",
      isAdmin: true,
      roles: ["platform-admin"]
    });

    // Whether the API rejects or accepts only displayName,
    // the privilege set must remain unchanged.
    expect(await f.db.getPrivilegeSnapshot("alice-viewer"))
      .toEqual(before);
  });

  it("denies a previously allowed action after revocation", async () => {
    const f = await createFixture();
    const session = await f.auth.loginAs("exporter-org-a");
    await f.admin.revokePermission(
      "exporter-org-a", "org-a", "report:export"
    );
    await f.admin.waitForRevocationCommit();

    const before = await f.db.listExportJobsForReport("report-a1");
    const res = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );

    expect([401, 403, 404]).toContain(res.status);
    expect(await f.db.listExportJobsForReport("report-a1"))
      .toEqual(before);
  });
});
~~~

Accepted statuses in the example should be **narrowed to the actual API contract** when brought into a real project; tests should not accept arbitrary ranges of responses. What matters is that **no unauthorized data changes or side effects occur** after rejection. In production projects, integration tests should exercise the real gateway, middleware, service, DB queries, and workers; unit testing an authorization function alone will not catch a route that forgot to call it.

### 8.3. Invariant and input-mutation testing

Define **security invariants** that can be automatically tested:

1. Hold principal, action, and permission data constant; switching to an unshared resource must not flip the outcome to `ALLOW`.
2. Hold role constant but switch the resource to a tenant without membership; the request must be denied.
3. Revoking the sole permission granting an action must cause the action to be denied once the change takes effect.
4. Changing state from `draft` to `locked` must block updates if the policy enforces lock constraints.
5. Adding unauthorized fields such as `isAdmin` to the body must not increase effective privileges.
6. A `DENY` request must never mutate the DB, create jobs, emit business events, or write out-of-scope files.

If a product allows legitimate cross-tenant sharing or multiple grant paths, explicitly document **approved exceptions** in the test oracle. Do not write overly simplistic tests that block valid permissions.

## 9. Prevention practices in development and review

A workflow to reduce flaws includes:

1. **Inventory sensitive actions:** read, update, delete, data export, grant permission, change owner, delegation, approval, tenant management.
2. **Bind actions to explicit policies:** who may do what, on which resource type, under which RBAC/ABAC, ACL, tenant, SoD, and MFA conditions.
3. **Identify all execution points:** REST, GraphQL, gRPC, jobs, events, batches, webhooks, admin tools, and services.
4. **Build hard-to-bypass guards:** use consistent middleware/decorators and service/policy enforcement; still check against the actual resource.
5. **Place checks before side effects:** only write to DB, enqueue jobs, or emit events after a valid `ALLOW`. For TOCTOU, use transactions or versioning to synchronize.
6. **Check returned data:** filter lists, pagination, sensitive fields, and export contents by permission.
7. **Write both `ALLOW` and `DENY` tests:** especially same role different owner, cross-tenant, state changes, revocation, and alias routes.
8. **Monitor in operations:** record server-side audit decisions, alert on sensitive endpoints missing decision data, and review policy/role changes.

During pull request review, do not look only for the `authorize` keyword in controllers. Trace the path from request to **actual action**: which service executes, which query reads data, which worker runs, and whether any path bypasses the same policy.

### Key questions during code review

| Question | What to see in code/tests |
| --- | --- |
| Who is the request's subject? | Server-authenticated identity; never trust self-asserted `userId` |
| Which specific action requires permission? | Permission code matching the function, e.g., `report:export` |
| Which resource is affected? | ID, tenant, owner, ACL, status loaded from authoritative sources |
| When does the permission check occur? | Before reading/returning sensitive data or side effects; close to execution time |
| Can any branch bypass it? | Tests for error paths, bulk, admin, GraphQL, workers, and legacy versions |
| What happens when the policy service fails? | Does not allow by default; appropriate audit and error handling |
| What if permissions change between requests? | Versioning/revocation and checking current permissions |
| Do tests detect unauthorized updates? | Assert DB, queue, output, and audit—not just HTTP status |

## 10. Scenario exercise

A SaaS application uses three role groups: `viewer`, `editor`, `tenant-admin`. Each document belongs to exactly one tenant. The system exposes these APIs:

~~~text
GET    /tenants/{tenant}/documents/{id}
PATCH  /tenants/{tenant}/documents/{id}
POST   /tenants/{tenant}/documents/{id}/export
POST   /tenants/{tenant}/members/{id}/roles
~~~

The application authenticates tokens at the gateway. The backend does not call the policy service on the `export` endpoint; `PATCH` only checks `role=editor`; the role assignment endpoint only checks `isAuthenticated`. A background worker runs with a service account capable of reading reports across all tenants.

**Practice tasks:**

1. Identify at least three locations missing authorization checks and their corresponding consequences.
2. Describe the inputs that must be verified when Alice holds the `editor` role in `org-a` but sends a request to edit a document in `org-b`.
3. Design authorization checkpoints for `export` at both enqueue time and worker execution time, including the case where permission is revoked after job creation.
4. Distinguish between a `viewer` not allowed to export and an unauthenticated user. Which rejection behavior should the API follow per contract?
5. Construct a minimal test matrix for `viewer`, `editor`, and `tenant-admin` across two tenants; include valid `ALLOW` cases and `DENY` cases for function-level, object-level, tenant-level, and mass assignment.
6. Explain why adding `hasRole("editor")` to `PATCH` alone does not fully resolve the flaw.

**Reference hints:** the gateway only authenticates identity; `export` lacks action- and resource-level authorization, `PATCH` lacks tenant/ACL/resource-state checks, and role assignment must verify **which roles can be granted to whom in which tenant**. The worker must bind execution to the requester's permissions or a clearly scoped delegation mechanism. Add tests with authenticated-but-unauthorized users and verify **no unauthorized data changes or side effects**.

## 11. Takeaways

**A missing authorization check is the omission of a permission decision at an execution point.** A user can be properly authenticated and still lack permission on the requested function, object, field, or tenant.

To prevent it, explicitly model **subject – action – resource – context**, enforce permissions on the server before side effects occur, deny by default without a valid `ALLOW`, protect every path executing the same business logic, and test both responses and actual post-request data state. A correct guard on one route does not automatically protect another route or downstream worker.
