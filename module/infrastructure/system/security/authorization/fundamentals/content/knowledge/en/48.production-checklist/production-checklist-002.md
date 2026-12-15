# Least Privilege Applied — Pre-Production Acceptance Checklist

## Learning Objectives

After this lesson, you will be able to:

- Explain **least privilege** in application authorization and why merely having roles or login-checking middleware is insufficient to consider it applied.
- Evaluate effective permissions by **subject, action, resource, and context**, including RBAC, ABAC, object-level permissions, tenants, service accounts, and CI/CD workloads.
- Use a **checklist with PASS/FAIL criteria, accountable owners, and test evidence** to decide whether a product is ready for production release.
- Write negative and positive tests verifying the absence of vertical privilege escalation, horizontal access, cross-tenant bypass, mass assignment, or side effects after denied requests.
- Design processes for permission revocation, incident handling, break-glass access, permission monitoring, and post-deployment re-verification to prevent *privilege creep*.

## 1. What Does “Least Privilege Applied” Mean?

**Least privilege** requires that every identity—user, administrator, service, workload, or automated task—possesses only **the permissions actually needed to perform its assigned job**, on the proper resource scope, for the required duration and under the required conditions.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, this requirement ties directly to distinguishing authentication from authorization, implementing RBAC/ABAC, object/tenant-level controls, server-side enforcement, and testing for access vulnerabilities.

An application **cannot be considered to have applied least privilege** merely because:

- It has roles named `viewer`, `editor`, and `admin`.
- Admin buttons are hidden in the UI.
- Every route has authentication middleware.
- A policy file exists in the repository without knowing which version is active.
- One unauthorized access test returned `403`.
- Production tokens are stored in a secret manager while still holding `*:*` permissions.

Certifying “applied” requires proving: **permissions are properly designed**, **every execution path enforces permissions**, **the effective permission set is sufficiently narrow**, **permission revocation takes effect**, and **both testing and operations have evidence**.

### Three Dimensions of Least Privilege

| Dimension | Question to Prove | Example |
| --- | --- | --- |
| **Function** | Which actions is the subject allowed to perform? | `viewer` can only read, cannot perform `role:assign` |
| **Scope** | On which resources, tenants, and objects do permissions apply? | `editor` only edits assigned documents in `org-a` |
| **Time/context** | When and under what conditions are permissions valid? | Refund approval requires fresh MFA and disallows self-approval |

A role with few actions that allows reading **every tenant** is still too broad. Conversely, `report:export` locked to a tenant but **unrestricted by report type and time** can also exceed need. Least privilege must be evaluated on **actual effective permissions**, not just role names.

## 2. Defining Acceptance Criteria (Definition of Done)

Use the checklist as a **pre-release control gate**, not a form to tick for completeness. Each item needs:

1. **Criterion:** the technical/business condition that must hold.
2. **Scope:** the subjects, actions, resources, tenants, and entry points in scope.
3. **Evidence:** policy revision, permission matrix, test results, IAM config, audit logs, or verified reviews.
4. **Owner:** the person with authority to resolve failures.
5. **Status:** `PASS`, `FAIL`, `BLOCKED`, or `NOT_APPLICABLE` with justification.

Sample item record:

~~~yaml
# Example checklist data, not a policy engine config.
checkId: LP-OBJECT-02
requirement: "Editor cannot modify documents outside granted ACL"
scope:
  actions: ["document:update"]
  roles: ["editor"]
  tenants: ["tenant-fixture-a", "tenant-fixture-b"]
evidence:
  policyRevision: "policy-rev-57"
  testRun: "authz-integration-run-481"
  expected: "403/404 and no DB update"
owner: "Application Security + API owner"
status: PASS
~~~

The values in the example are illustrative. **Do not mark `PASS` simply because a matching test name exists**: verify that tests ran against the right build, policy revision, and environment; assertions must reflect the approved policy.

### Go / No-Go Decision Rules

- **GO:** all mandatory items have PASS evidence; remaining risks are accepted through an authorized process and do not violate security invariants.
- **NO-GO:** there is a verified privilege escalation path, out-of-policy cross-tenant permission, privileged action without server-side permission checks, overly broad production credential, or fail-open behavior defaulting to `ALLOW` on error.
- **BLOCKED:** insufficient verification data or the test environment does not reflect production; do not infer PASS from “no bugs reported”.
- **NOT_APPLICABLE:** used only with justification and an approver, e.g., the system does not support cross-tenant resource sharing.

Assessments should not be turned into universal rigid thresholds; business and regulatory risks vary. However, **an actual authorization bypass** cannot be offset by strong performance metrics.

## 3. Production Authorization Evaluation Model

~~~text
authorize(subject, action, resource, context) -> PERMIT | DENY

subject:
  accountId, roleAssignments, groups, activeState, tenantMembership

action:
  document:read, document:update, report:export, role:assign

resource:
  document/report/membership, tenantId, ownerId, ACL, status

context:
  session, MFA, approval, time, limits, delegation
~~~

The backend may use a policy engine with internal states `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`. **The PEP only allows execution when a valid `PERMIT` decision exists** and all mandatory conditions/obligations are satisfied. Missing permission data or policy errors must not turn into a default allow.

~~~mermaid
flowchart TD
    A["Request or job"] --> B["Server-side identity authentication"]
    B --> C["Normalize action and look up real resource"]
    C --> D["Fetch current roles, membership, ACL, and context"]
    D --> E["PDP: evaluate RBAC + ABAC + tenant + policy"]
    E --> F{"Valid PERMIT and mandatory guards?"}
    F -->|Yes| G["PEP: execute within exact scope"]
    F -->|No or error| H["Reject safely; no side effects"]
    G --> I["Audit and monitor permissions"]
    H --> I
~~~

Do not implicitly trust `userId`, `role`, `tenantId`, `isAdmin`, `ownerId`, or `action` sent by the client. Identity must come from a verified session/token; action is bound to the server-side operation; resource/tenant attributes must be checked against a trusted data source.

## 4. Production Checklist: Identity and Subject Classification

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-ID-01** | Inventoried **all principals** able to invoke functions/affect resources: end users, admins, service accounts, workers, automation, partners | Principal inventory and owners |
| **LP-ID-02** | Principals have roles/permissions matching actual needs, not using general admin for routine tasks | Subject ↔ role ↔ action mapping |
| **LP-ID-03** | No shared accounts where actors cannot be distinguished on privileged paths; human and workload identities are traceable | Identity config and sample audit events |
| **LP-ID-04** | Sessions/tokens are verified for issuer, audience, expiry, signature, and required conditions before use | Authn tests and token verification config |
| **LP-ID-05** | Departed/transferred users or locked accounts do not retain old permissions outside policy | Revocation tests + account state events |
| **LP-ID-06** | Service accounts have permissions restricted by action/resource/environment; no default wildcards | Workload effective permissions at target |

### Effective Permissions Must Be Checked, Not Just Declared Roles

A principal can receive permissions from:

- Direct roles in a tenant, inherited roles, or groups.
- ACLs or resource sharing.
- Delegation/impersonation.
- Emergency/break-glass roles.
- System privileges (IAM, Kubernetes, database) or credentials of a worker acting on a user's behalf.
- Policy grants, exceptions, or cached decisions.

Looking only at a `roles.yml` file without reconciling role inheritance, groups, and runtime policies can result in effective permissions much broader than expected.

## 5. Production Checklist: Permissions, Roles, and Policies

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-POL-01** | Each sensitive action has a distinct permission; do not bundle `read`, `delete`, `export-all`, `role:assign` into an unnecessarily broad permission | Approved action/permission matrix |
| **LP-POL-02** | Roles do not have `*:*` or global `admin` without controlled exceptions | Wildcard / effective permission audit results |
| **LP-POL-03** | Roles are scoped by tenant/project/resource type when business logic requires | Tests with same role across different tenants/resources |
| **LP-POL-04** | ABAC, ACL, owner, status, MFA, quota, and separation-of-duties conditions are properly applied | Rules and tests for each condition |
| **LP-POL-05** | `DENY` rules / mandatory guards cannot be overridden by broad `PERMIT` rules or combining algorithms | Policy conflict tests + policy revision |
| **LP-POL-06** | No valid `PERMIT` → deny; policy errors or missing facts do not fail open | Fault-injection tests |
| **LP-POL-07** | Policies have an owner, version, review, approval, and safe rollback process | Policy change history and release records |
| **LP-POL-08** | Every role/permission change is tested for its impact on effective permissions | Decision diff and regression report |

### Role Comparison Example

| Action | Viewer | Editor | Tenant admin | Additional Protections |
| --- | --- | --- | --- | --- |
| `document:read` | Yes if ACL permits | Yes if ACL permits | Per business need, does not automatically read all secrets | Tenant, owner/ACL, field-level |
| `document:update` | No | Yes on assigned editable documents | Only when genuinely granted | `draft` status, ownership |
| `document:delete` | No | Not by default | Only with separate grant | Approval and audit based on risk |
| `report:export_all` | No | No | Not by default | Separate export permission, MFA, data scope |
| `member:invite` | No | No | Yes within managed tenant | Membership and role scope |
| `role:assign` | No | No | Only grantable roles | Target role, tenant, target user, SoD |
| `policy:update` | No | No | Not by default | Independent security change process |

The table is a **design example** and must be replaced with an approved business policy. Crucially: a `tenant-admin` allowed to manage members **is not automatically** allowed to export all data or grant `platform-admin`.

## 6. Production Checklist: Resources, Tenants, and Data

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-DATA-01** | Every API fetching resources by ID checks **object-level authorization** (BOLA/IDOR) | Tests swapping IDs between two owners/ACLs |
| **LP-DATA-02** | Resource tenant is verified on the server; a tenant A role has no effect in tenant B | Cross-tenant read/edit/role-grant tests |
| **LP-DATA-03** | List/search/filter/pagination/count/export contain only authorized data | Response and scoped DB query tests |
| **LP-DATA-04** | Batch/bulk operations check permissions on **every object** or the whole batch per defined contract | Tests mixing permitted and forbidden objects |
| **LP-DATA-05** | Requests able to read an object do not automatically read all sensitive fields | DTO/field allowlist and returned data tests |
| **LP-DATA-06** | Resource state (locked/approved/archived), owner, and ACL are evaluated at the appropriate time | State/permission change tests |
| **LP-DATA-07** | Service workers, export jobs, and download URLs do not expand data scope beyond requester's permissions | Job, output file, and link expiration tests |
| **LP-DATA-08** | Cross-tenant sharing exceptions have an explicit grant path without bypassing general guards | Policy and tests for approved exceptions |

In particular, **permission to read one document does not mean permission to export the entire database**. A `GET /reports` endpoint must check both list-level permission and per-report filtering. Querying data by tenant is a useful defense layer, but insufficient when ACL or object-level checks are required.

### Example Query Filtering by Verified Scope

~~~sql
-- DANGEROUS: fetching by ID without binding to a valid tenant.
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE id = :document_id;

-- Better: bind the actual authorized tenant,
-- then still check owner/ACL and state if policy requires.
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_authorized_tenant_id;
~~~

`verified_authorized_tenant_id` is not a tenant self-declared by the client; it must be verified against active membership/delegation and valid exceptions. When object-level permissions are required, integrate the ACL into the query or verify the object before returning data; do not send unauthorized objects out of the API hoping the UI will hide them.

## 7. Production Checklist: Enforcement at Every Entry Point

Even a correct policy is ineffective if an endpoint or job fails to call the PEP.

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-PEP-01** | Inventoried endpoints/actions: REST, GraphQL, gRPC, WebSocket, worker, event, cron, and admin tools | Entry point ↔ action inventory |
| **LP-PEP-02** | Server checks permissions **before** returning sensitive data or creating side effects | Integration tests across controller/service/DB |
| **LP-PEP-03** | Route aliases, legacy versions, bulk endpoints, and export paths enforce the same permission boundaries | Regression matrix by entry point |
| **LP-PEP-04** | Action is selected from endpoint definition, not accepting client-supplied `action="read"` for an update operation | Code review + negative tests |
| **LP-PEP-05** | Workers executing on a user's behalf preserve actor, scope, tenant, and check permissions/delegation at required points | Queue + worker tests |
| **LP-PEP-06** | Policy/attribute store failures, timeouts, or cache issues never turn into `ALLOW` | Chaos/fault-injection tests |
| **LP-PEP-07** | No bypass paths via broad service accounts, batch imports, or support tools | Tests across permitted internal paths |

~~~text
Request -> authentication -> resource lookup
        -> authorization decision -> side effect -> audit

Wrong: authentication -> side effect -> authorization check (too late)
Wrong: UI hides button -> service endpoint skips permission check
Wrong: API checks -> worker uses service-admin to do everything
~~~

### Distinguishing PEP, PDP, and Database Protections

- **PEP** (*Policy Enforcement Point*) is responsible for blocking unauthorized requests at the point of execution.
- **PDP** (*Policy Decision Point*) computes a decision from subject/action/resource/context.
- **Data layer** can add tenant, ACL, or row-level security constraints as a defense-in-depth layer.

They do not fully replace one another. Database RLS alone cannot protect calls to external services outside the DB, while controller-only guards can be bypassed by workers or internal services.

## 8. TypeScript Example: Checking the Right Permissions Before Operation

The following example uses Express/TypeScript syntax and hypothetical interfaces. It illustrates server-side responsibilities, not a complete runnable library.

~~~ts
type Principal = { id: string; sessionId: string };
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

app.patch(
  "/api/tenants/:tenantId/documents/:documentId",
  requireAuthenticatedPrincipal,
  async (req, res, next) => {
    try {
      const actor: Principal = req.authenticatedPrincipal;
      const document = await db.documents.findInTenant(
        req.params.documentId,
        req.params.tenantId
      );
      if (!document) return res.sendStatus(404);

      // Context loaded by server from trusted source; do not use role
      // or ownerId sent by client to self-certify permission.
      const context = await authzFacts.loadCurrent({
        subjectId: actor.id,
        sessionId: actor.sessionId,
        tenantId: document.tenantId,
        documentId: document.id
      });

      const decision: Decision = await policy.evaluate({
        subjectId: actor.id,
        action: "document:update",   // Action fixed by route
        resource: document,
        context
      });
      if (decision === "INDETERMINATE") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      if (decision !== "PERMIT") return res.sendStatus(403);

      // Only allow editing fields belonging to the contract; do not accept
      // ownerId, tenantId, role, isAdmin, or ACL through this endpoint.
      const update = parseAllowedDocumentEdit(req.body);

      // CAS/transaction: prevent update if status/version changed
      // relative to the facts used to evaluate permission.
      const result = await db.documents.updateIfVersionMatches({
        id: document.id,
        tenantId: document.tenantId,
        expectedVersion: document.version,
        expectedStatus: "draft",
        patch: update
      });
      if (!result.updated) return res.sendStatus(409);

      await audit.recordDocumentUpdate({
        actorId: actor.id,
        documentId: document.id,
        tenantId: document.tenantId
      });
      return res.status(200).json(result.document);
    } catch (error) {
      return next(error); // Handler must never fall back to PERMIT.
    }
  }
);
~~~

### Points to Verify Before Using This Pattern in Production

1. `parseAllowedDocumentEdit` must validate data and strip or reject privileged fields; do not mass-assign objects directly into the database.
2. `findInTenant` restricts tenant in the query, but **does not replace** policy owner/ACL conditions. The tenant parameter from the URL must be verified against membership and the actual resource before allowing access.
3. `updateIfVersionMatches` here protects document version and state, **not yet guaranteeing** that roles/ACLs did not change while the request was executing. High-risk actions must use transactions, permission versions/epochs, or appropriate synchronization for authorization attributes.
4. If the policy engine or attribute store fails, do not execute the update. HTTP `503` is one option depending on the API contract; `DENY` due to missing permissions can be `403` or `404` when hiding resource existence.
5. Audit should be recorded with guarantees suited to business needs, such as a transactional outbox for mandatory events. If audit recording fails after an update, there must be a mechanism ensuring traces are not silently lost.

This is a single concrete check and does not by itself prove the system achieves least privilege. Correct policies, data access, workers, other routes, and execution credentials must still be verified.

## 9. Production Checklist: Privilege Administration and Special Delegation

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-ADM-01** | `role:assign` permission does not allow self-granting higher roles or global roles out of scope | Target role, actor, tenant, target user tests |
| **LP-ADM-02** | Privilege-granting policies have an owner, approval workflow, and audit | Role assignment records |
| **LP-ADM-03** | SoD is enforced for risky actions: cannot self-approve a request one created when prohibited | Test requester = approver |
| **LP-ADM-04** | Delegation/impersonation has initiating actor, represented subject, expiration, and scope | Policy, audit, revocation tests |
| **LP-ADM-05** | Break-glass has minimal permissions, strong authentication, alerts, expiration, and post-review | Tested procedure and logs |
| **LP-ADM-06** | Admin privileges do not implicitly cover secrets, billing, exports, or policy edits if unnecessary | Effective-role diff and approvals |

### Self-Escalation Bug Example

A `tenant-admin` is allowed to invite `viewer` users in `org-a`, but the role-assignment endpoint only checks `hasRole("tenant-admin")`. If a request can send `role="platform-admin"`, the actor can escalate privileges.

**Role assignment permission must evaluate the target role**, recipient, tenant, bounds of what the administrator is allowed to grant, and any approval steps. Likewise, `member:update` permission does not mean being able to edit `isAdmin`, `permissions`, or `ownerId` by adding fields to JSON.

## 10. Production Checklist: Service Accounts, Secrets, and CI/CD

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-SVC-01** | Each workload has an identity/scope tailored to its job, not a shared admin token | Effective IAM policies and identity inventory |
| **LP-SVC-02** | Tokens/credentials are short-lived or have appropriate rotation/revocation; not stored long-term in exposed locations | Credential lifecycle tests |
| **LP-SVC-03** | Untrusted CI jobs (PR/fork) do not receive production credentials | CI/CD negative tests |
| **LP-SVC-04** | CD verifies provenance/digest, approvals, ref/workflow/environment before deploying | Deployment authorization tests |
| **LP-SVC-05** | Target cloud/cluster/namespace enforces scope itself; deployers cannot arbitrarily alter IAM, secrets, or other tenants | IAM simulation and target tests |
| **LP-SVC-06** | Workers and export jobs use requester permissions or a sufficiently narrow delegation, not service-admin to bypass ACLs | Post-revocation worker tests |
| **LP-SVC-07** | Database, queue, storage, and registry credentials do not have unnecessary global permissions | DB/cloud permission reviews |

### Runtime Permissions Differ from Deploy Permissions

A CI builder only needs to read code and produce artifacts. A CD deployer only needs to update the designated workload. The running application needs separate DB/queue/secret permissions. A workflow's permission to deploy should not equate to permission to read customer data or modify IAM configurations at will.

In multi-tenant environments, a service account used to run shared jobs must protect the **requester's scope**: a worker's technical ability to read every tenant cannot be treated as permission for every export job. Re-verify permissions or delegations at execution time against current policy.

## 11. Production Checklist: Sessions, Caches, and Permission Revocation

| ID | Check Item | Minimum Evidence |
| --- | --- | --- |
| **LP-REV-01** | Defined when role/ACL/tenant changes take effect | Revocation SLO/contract |
| **LP-REV-02** | Old tokens do not continue granting revoked permissions past the committed threshold | Tests using the **same token** before and after revocation |
| **LP-REV-03** | Decision cache keys and invalidation reflect policy/ACL/role/tenant versions and required ABAC | Cache invalidation tests |
| **LP-REV-04** | Policy rollout/rollback uses the exact revision; does not mix old rules or stale cache | Policy snapshots and decision diffs |
| **LP-REV-05** | Already-enqueued but unexecuted jobs do not use stale out-of-policy `ALLOW` | Queue/worker revocation tests |
| **LP-REV-06** | When permission/version attributes cannot be verified, sensitive actions are blocked | Fail-closed fault tests |

A JWT with a valid signature can contain **stale** roles. For sensitive actions, the backend must have a mechanism to check current permissions, permission versions, session status, or equivalent revocation. Caches improve speed, but cannot be an excuse to grant access when data is insufficiently fresh.

**There is no single universal safe TTL for all products.** Revocation enforcement deadlines must be based on risk level and established consistency guarantees. If a system requires immediate revocation of admin privileges, using a 15-minute `ALLOW` cache without reliable invalidation fails the checklist.

## 12. Production Checklist: Pre-Release Security Testing

### 12.1. Minimum Matrix

| Test ID | Subject / Request | Expected |
| --- | --- | --- |
| **T01** | `viewer` reads shared document in tenant | Valid `ALLOW` |
| **T02** | `viewer` calls `document:update` | `DENY`, data unchanged |
| **T03** | Two editors with same role; user A reads user B's private document | `DENY` by object/ACL |
| **T04** | `tenant-admin` in `org-a` modifies `org-b` resource | `DENY`, no cross-tenant |
| **T05** | Regular user calls `role:assign` or `policy:update` | `DENY` |
| **T06** | Tenant admin assigns `platform-admin` outside allowed list | `DENY` |
| **T07** | User editing profile sends extra `isAdmin=true` and `roles=[...]` | No privilege gain; no mass assignment |
| **T08** | Editor edits document with `locked` status | `DENY` per ABAC |
| **T09** | Approver self-approves request they created | `DENY` per SoD |
| **T10** | Has export permission but MFA has expired | Block or require step-up before side effects |
| **T11** | Role revoked while access token is still valid | No longer `ALLOW` after effective threshold |
| **T12** | Policy/attribute store times out | Fail closed, no DB/queue changes |
| **T13** | Batch contains both permitted and unauthorized objects | No reading/modifying unauthorized objects |
| **T14** | Export job runs after membership is revoked | Does not export unauthorized data |
| **T15** | Staging workload attempts to deploy to production | No credentials issued or deployment performed |
| **T16** | Calling same action via GraphQL/route alias/bulk API | Same permission boundaries |
| **T17** | Locked account accesses via cached decision | Does not reuse invalid `PERMIT` |
| **T18** | Valid `ALLOW` with correct role/ACL/tenant | Business operation actually succeeds |

The matrix must be tailored to the product's policy. A system with approved cross-tenant sharing needs corresponding exception tests; do not force every cross-tenant action to `DENY` if explicitly allowed by policy.

### 12.2. Testing Both Outcomes and Side Effects

**HTTP `403` is not enough to prove safety**: the handler might have enqueued a job or updated the DB before returning the error. For every negative test, check:

- Data source state before/after.
- Events/outbox, queues, export files, and download links.
- Role assignments, policy changes, and issued credentials.
- Response contents, sensitive fields, count/search metadata.
- Audit matching actor/action/resource/tenant and decision, without leaking tokens.

### 12.3. Vitest Test Example

The following code uses **hypothetical** test helpers such as `createAuthzFixture`, `api.as`, `db`, and `admin`; syntax is based on `Vitest`. Real fixtures, data sources, and expected contracts must be implemented before running.

~~~ts
import { describe, expect, it } from "vitest";

describe("production least-privilege gate", () => {
  it("viewer cannot modify an allowed-to-read document", async () => {
    const f = await createAuthzFixture();
    const before = await f.db.getDocument("doc-a1");
    const eventsBefore = await f.db.getDocumentEvents("doc-a1");

    const response = await f.api.as("alice-viewer-org-a").patch(
      "/api/tenants/org-a/documents/doc-a1",
      { title: "unauthorized change" }
    );

    expect(response.status).toBe(403); // Example contract.
    expect(await f.db.getDocument("doc-a1")).toEqual(before);
    expect(await f.db.getDocumentEvents("doc-a1"))
      .toEqual(eventsBefore);
  });

  it("tenant admin cannot assign a platform-level role", async () => {
    const f = await createAuthzFixture();
    const rolesBefore = await f.db.getPrivilegeSnapshot("alice");

    const response = await f.api.as("tenant-admin-org-a").post(
      "/api/tenants/org-a/members/alice/roles",
      { role: "platform-admin" }
    );

    expect(response.status).toBe(403);
    expect(await f.db.getPrivilegeSnapshot("alice"))
      .toEqual(rolesBefore);
  });

  it("old session cannot export after its permission is revoked", async () => {
    const f = await createAuthzFixture();
    const session = await f.auth.loginAs("exporter-org-a");

    const beforeRevoke = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export", {}
    );
    expect(beforeRevoke.status).toBe(202);

    await f.admin.revokePermission(
      "exporter-org-a", "org-a", "report:export"
    );
    await f.admin.waitUntilRevocationEffective();
    const jobsBefore = await f.db.listExportJobs("org-a");

    const afterRevoke = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export", {}
    );

    expect([401, 403, 404]).toContain(afterRevoke.status);
    expect(await f.db.listExportJobs("org-a")).toEqual(jobsBefore);
  });

  it("cannot bypass policy when authorization dependency fails", async () => {
    const f = await createAuthzFixture();
    const before = await f.db.getDocument("doc-a1");
    try {
      await f.faults.disconnectPolicyStore();

      const response = await f.api.as("editor-org-a").patch(
        "/api/tenants/org-a/documents/doc-a1",
        { title: "should not write" }
      );

      // Hypothetical contract: missing policy evidence => 503.
      expect(response.status).toBe(503);
      expect(await f.db.getDocument("doc-a1")).toEqual(before);
    } finally {
      await f.faults.restoreAll();
    }
  });

  it("scoped editor can still update an assigned draft", async () => {
    const f = await createAuthzFixture();
    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft",
      { title: "approved edit" }
    );

    expect(response.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft")).title)
      .toBe("approved edit");
  });
});
~~~

**Explanation:** the last test confirms valid functionality still works; having only `DENY` tests could pass “green” if the application rejects every operation. For the revocation test, separate jobs created **before** revocation from new jobs **after** revocation. For policy store errors, if the system has a valid local policy snapshot and permission data fresh enough per the contract, it may continue serving safely; in that case the expected response should adjust accordingly, but it must never fail open.

Statuses may differ per API contract: `401` for missing authentication; `403` for missing permission; `404` when policy hides resource existence; `503` when unable to evaluate due to failure. In production CI, lock down **specific expected codes**, rather than using matchers that accept multiple statuses and hide regressions.

## 13. Production Acceptance Evidence

An evidence package should allow an independent reviewer to trace and answer “on which release was least privilege applied?”.

| Evidence | Contents |
| --- | --- |
| **Scope/asset inventory** | Services, APIs, workers, principals, tenants, and resources evaluated |
| **Permission matrix** | Allowed roles and actions; owner, tenant, ACL, and ABAC constraints |
| **Policy revision** | Version, hash/commit, approval date, and accountable owner |
| **Effective permission report** | Permissions after inheritance/groups/delegation, IAM, and service accounts |
| **Test report** | Build, policy version, fixtures, T01–T18 results, and failure logs |
| **Fault test** | Policy store/cache failures without creating false `ALLOW`s |
| **Revocation evidence** | Same session/token rejected after permission revocation point |
| **Audit sample** | Actor, action, tenant, resource, decision, correlation ID |
| **Exception register** | Time-bound exceptions, owners, reviews, and remediation plans |
| **Approval record** | Who confirmed checklist, residual risks, and release decision |

Do not put bearer tokens, refresh tokens, passwords, OTPs, sensitive customer content, or secrets into evidence artifacts. Use synthetic fixtures, test run references, and traceable IDs without exposing confidential data.

### Sample Sign-Off Checklist

~~~text
Release: service payment-api / build 2026.11.28
Policy revision: authz-policy-57
Scope: REST + GraphQL + worker + service accounts
Result:
  LP-ID-*     PASS
  LP-POL-*    PASS
  LP-DATA-*   PASS
  LP-PEP-*    PASS
  LP-ADM-*    PASS
  LP-SVC-*    PASS
  LP-REV-*    PASS
  T01-T18     PASS
Exceptions:  none (or explicitly list approved records)
Owner:       API owner / Security reviewer / Release owner
Decision:    GO when real evidence exists for all mandatory items
~~~

This is an **illustrative template**, not evidence of a tested release. Before signing off, compare results against **production configuration and effective permissions**, not just staging tests.

## 14. Post-Deployment: Controlling Drift and Privilege Creep

Least privilege is not a “do once and forget” property. Changes to roles, ACLs, groups, features, and workloads can create unintended permissions.

### 14.1. Changes Requiring Re-Verification

- Adding new endpoints/actions or new GraphQL/worker/bulk paths.
- Adding roles, role inheritance, wildcards, or role-assignment permissions.
- Changing tenant/ownership attributes, ACLs, or cross-tenant sharing.
- Changing combining algorithm logic, policy engine, cache config, and TTLs.
- Changing session/JWT format, MFA mechanisms, or revocation.
- Changing cloud/Kubernetes IAM, CI/CD pipelines, service accounts, or secrets.
- Altering business workflows: approvals, limits, lock states, delegation.

### 14.2. Security-Meaningful Monitoring

Track:

1. **Role/permission drift:** number of accounts/workloads with wildcard, admin, or expired permissions; changes against approved baseline.
2. **Denied/permit patterns:** unusual spikes in `DENY`, `PERMIT` for sensitive actions or unusual tenants.
3. **Role assignments:** who grants which role to whom, in which tenant, via which path.
4. **Policy version skew:** whether instances use the same revision and invalidate properly on time.
5. **Revocation lag:** time until permissions are lost after revocation.
6. **Audit completeness:** whether any privileged requests lack traces or attribution.
7. **Exception expiry:** whether temporary grants, break-glass, delegations, and expired credentials are revoked.

Audit logs should avoid recording tokens, session cookies, passwords, or unnecessary data. Drift metrics do not decide permissions themselves; there must be review and remediation with an accountable owner.

### 14.3. Temporary Privilege Grant Process

When someone genuinely needs extra permissions, do not alter system-wide roles for convenience. Use:

- A request with justification and scope by action/resource/tenant.
- Independent approver when risk level requires.
- Short duration with automatic expiration where possible.
- Revocation process, audit, and confirmation of task completion.

Especially for `policy:update`, `iam:grant`, `role:assign`, `customer:export_all`, and `impersonate`, restrict self-grant or self-approval paths.

## 15. Mistakes When Marking “Applied”

| Mistake | Why It Fails | Correct Verification |
| --- | --- | --- |
| Looking only at `viewer/editor/admin` role names | Underlying permissions may be overly broad | Inventory effective permissions |
| UI hides privileged features | API/worker can still be called | Direct requests using under-privileged user |
| Route has auth middleware | Authentication does not prove permission | Server-side check of action/resource/context |
| Role checked without tenant/owner | Still vulnerable to BOLA/cross-tenant | Test two users, two objects, two tenants |
| Response has `403` | DB/job may already have changed | Assert DB, queue, file, and audit |
| Only testing low roles are denied | Might also block valid users | Test valid `ALLOW` and valid `DENY` |
| Admin token kept in secret manager | Credential may still hold `*:*` | Check credential scope and lifecycle |
| Changing policy then running only PDP unit tests | New endpoint might miss PEP | Integration/E2E and worker tests |
| Small cache TTL assumed to be immediate revoke | Old permission persists until cache expires | Test same session and revocation boundary |
| Denying on policy error after writing job | Fail closed did not protect side effects | Check ordering and post-error state |
| Checklist all PASS without test runs | No verification evidence | Policy revision, build ID, test evidence |
| Forgetting post-deploy monitoring | Privilege creep and IAM drift return | Monitoring and periodic recertification |

## 16. Case Study Exercise: GO/NO-GO Decision

A multi-tenant contract management system about to deploy to production has:

- `viewer`, `editor`, and `tenant-admin`.
- Endpoints for reading/editing contracts, exporting data, inviting members, and assigning roles.
- A REST API, a GraphQL mutation, and a worker generating export files.
- `editor` permission applied to all contracts in the same tenant; contracts actually have separate ACLs.
- `tenant-admin` can assign `platform-admin` because the endpoint does not check the target role.
- Decision cache keeps `ALLOW` for 15 minutes even after a user loses tenant membership.
- CI uses a service token with cluster-admin permissions to deploy to all environments.
- Current test suite only checks that unauthenticated users receive `401`.

### Requirements

1. Evaluate each item in groups `LP-POL`, `LP-DATA`, `LP-ADM`, `LP-SVC`, and `LP-REV`: which items definitely **FAIL**? Why?
2. Write a permission matrix for `viewer`, `editor`, `tenant-admin`, and the export workload, constrained by action, ACL, and tenant.
3. Design at least six negative tests and two positive tests, mandating BOLA, cross-tenant, role escalation, revocation, policy failure, and worker cases.
4. For each denied test, specify the evidence that must be checked beyond HTTP status.
5. Propose how to separate CI/CD credentials, protect role assignment permissions, and handle invalidation on membership revocation.
6. Make a **GO/NO-GO** decision for the current state and list the evidence required before changing the status.
7. After fixing the issues, plan drift monitoring, safe rollback, and periodic permission reviews.

### Reference Hints

The current state must be **NO-GO**: editor permission lacks ACL enforcement, role assignment allows granting global roles, cache retains stale permissions beyond required revocation bounds, CI has overly broad cluster-admin privileges, and tests do not cover authenticated authorization paths. Simply renaming roles or hiding UI features is insufficient. Must fix policies per object/tenant, control target roles, establish up-to-date permission checking, restrict workload IAM, and test end-to-end across all entry points, including workers.

## 17. Remember

**“Least privilege applied” is an evidence-backed acceptance conclusion, not a configuration flag.** To release to production, you must prove each subject has only the permissions needed on the right actions, resources, and tenants; ABAC/ACL/SoD conditions are enforced on the server; permissions can be revoked; dependency failures do not open permissions; and all execution paths are tested.

A good checklist clearly answers **who is accountable, what was tested, on which version, where the evidence is, and what forces a release stop**. After going to production, continue controlling drift, auditing, and privilege creep so that a PASS result does not become invalid over time.
