# BFLA (Broken Function Level Authorization): Function-Level Authorization Flaws

## 1. What is BFLA and why is it dangerous?

**Broken Function Level Authorization (BFLA)** is a vulnerability that occurs when an application **omits or improperly checks permission to invoke a function or action** on the server. A user may be validly authenticated yet lack authority to perform functions like deleting accounts, approving invoices, changing roles, exporting full reports, or modifying configuration. If an endpoint only checks login state, or relies on the UI having hidden a button, users can call privileged functions directly.

Example: an admin page renders the **Assign Role** button only for administrators. Yet the server implements:

```http
PATCH /api/tenants/tenant-A/users/user-19/role
Authorization: Bearer <regular-user-access-token>
Content-Type: application/json

{ "role": "tenant-admin" }
```

If the endpoint merely validates the access token without checking the **`tenant:role:assign`** permission, a regular user can escalate their own privileges or alter someone else's roles. Hiding buttons on the frontend is **not** an authorization mechanism; any client can craft HTTP requests directly.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, BFLA highlights confusion between **authentication** (identifying the subject) and **authorization** (deciding what the subject may do). Preventing BFLA belongs in the **subject – action – resource – context** model, combining RBAC, ABAC, object-level rights, tenants, server-side enforcement, policy management, auditing, and testing.

### Typical warning signs

- A privileged function has an API route or handler missing the corresponding action/permission check.
- Middleware uses only `requireLogin`, without checking the invoked function.
- Services accept an overly broad role, apply the wrong tenant scope, or reuse `read` permission for `update`/`delete`.
- Multiple entry points reach the same business operation; the primary path checks permissions while another API, GraphQL mutation, or worker skips it.
- The backend trusts client-asserted `isAdmin`, `role`, `canApprove`, or `action`.

**BFLA is a failure to authorize function execution**, not merely URL guessability. Guessing admin URLs merely exposes an unprotected function; the root flaw is the server executing an ungranted action.

## 2. Distinguishing BFLA from BOLA/IDOR and related flaws

| Flaw Type | Missed Authorization Question | Example |
|---|---|---|
| **BFLA** | *Is the subject allowed to invoke this function/action?* | A read-only user calls `POST /invoices/{id}/approve`. |
| **BOLA/IDOR** | *Is the subject allowed to act on this specific object?* | A user permitted to read their own document changes `documentId` to read someone else's. |
| **Broken authentication** | *Were identity and credentials verified properly?* | API accepts forged JWTs or expired tokens. |
| **Mass assignment** | *Which data fields may be modified?* | A profile update API lets clients write `isAdmin=true`. |
| **Tenant authorization failure** | *Are privileges bounded to the right tenant?* | Tenant A admin exercises admin rights on accounts in tenant B. |

BFLA and BOLA frequently **occur together**. A user may hold `invoice:approve` for their department's invoices, yet lack authority to approve `invoice-88` in another department: right function, wrong object (BOLA). Conversely, a `viewer` lacks permission to approve **any** invoice; if the endpoint allows `approve`, that is BFLA even within the same tenant.

Complete protection checks both dimensions:

```text
ALLOW = authenticated(subject)
    AND has_permission(subject, action, tenant, context)
    AND allowed_on_object(subject, action, resource, context)
    AND resource_and_tenant_constraints_hold
```

This is a **conceptual** formula. In systems with delegated access, explicit denies, multiple policies, or ABAC, evaluation algorithms can be richer; the invariant is **without proof of authorization, deny by default**.

## 3. Modeling functions as explicit actions and permissions

If policies only check coarse `admin` or `user` roles without naming individual actions, new endpoints become hard to review. Establish a catalog of actions with stable business semantics:

| Function | Suggested Action | Key Resource and Conditions |
|---|---|---|
| View document details | `document:read` | Document ID, owner/ACL, tenant, classification. |
| Edit document | `document:update` | Ownership, status, tenant, workflow. |
| Delete document | `document:delete` | Higher privilege than update, locked state, retention. |
| Export report | `report:export` | Tenant, report type, MFA, record count, data limits. |
| Approve invoice | `invoice:approve` | Approver role, tenant, `PENDING` status, separation of duties. |
| Assign role | `tenant:role:assign` | Actor rights, target's tenant, target role, anti-self-escalation. |
| Activate policy | `policy:activate` | Approver, version, tenant/service scope, separation of duties. |
| View audit logs | `audit:read` | Tenant scope, data classification, auditor permissions. |

Action names should reflect **business semantics**, never inferred solely from HTTP methods. `POST` can create a document, approve an invoice, or activate a policy—each carrying different risk. Likewise, `GET /reports/export` can generate or return sensitive data despite using `GET`. HTTP method is an important signal, not a complete permission definition.

### Distinguishing functional rights from object rights

In RBAC, roles carry tenant-scoped permissions:

```text
tenant-A:
  viewer       -> document:read
  editor       -> document:read, document:update
  approver     -> invoice:read, invoice:approve
  tenant-admin -> tenant:role:assign, audit:read
```

This table is a **policy illustration**; production systems require versioned role-permission mappings following least privilege. Role `tenant-admin` in tenant A does not make someone an admin in tenant B. Moreover, `document:update` does not grant editing rights on **every** document; object-level and ABAC checks still apply at access time.

## 4. Which entry points commonly suffer from BFLA?

| Entry Point | Common Mistake | What Must Be Checked |
|---|---|---|
| **REST routes** | Has `requireAuth` but lacks `requirePermission` | Action per route, tenant-scoped role/permission, object scope. |
| **Legacy/hidden admin paths** | Removed from UI yet endpoint remains live | Enforce server-side or retire/lock routes cleanly. |
| **HTTP method swaps** | `GET` guarded, `PATCH`/`DELETE` share unguarded handler | Permissions per method **and actual behavior**. |
| **GraphQL** | Queries guarded yet mutations/field resolvers left unguarded | Authorization in resolver/service per action. |
| **gRPC/WebSocket** | Authenticated only on connect, never per message | Permissions per method/message, resource, and tenant. |
| **Bulk endpoints** | Checked one object then modified many others | Check entire scope/each object and per-item outcomes. |
| **Search/export/download** | Detail view guarded, listing/exporting unguarded | `list/export/download` function rights and resource filtering. |
| **Background jobs/queues** | Enqueue API checked rights, worker runs broad credentials unbound | Caller, action, resource, tenant, validity time, workload rights. |
| **Internal services/admin tooling** | Assumed internal network or service accounts are always trusted | Service authentication and action policy to prevent confused deputy. |

API gateway controls help, yet cannot be assumed to cover everything: routes can be invoked via internal paths, event consumers, workers, or later APIs. Preventing BFLA requires **a shared authorization decision point at the service layer** alongside explicit guards at entry points.

## 5. Threat model: path from UI to privileged operation

```mermaid
flowchart TD
  U[Logged-in regular user] --> C[Client / HTTP request]
  C --> A[API route to assign role]
  A --> B{Valid authentication?}
  B -->|No| R401[401]
  B -->|Yes| P[PEP: build subject/action/resource/context]
  P --> D[PDP: RBAC/ABAC/tenant/object policy]
  D --> E{Decision}
  E -->|DENY| R403[403/404, no data changes]
  E -->|ERROR| R503[Fail closed + log error]
  E -->|ALLOW| S[Service executes business logic]
  S --> DB[(DB: enforce tenant and state)]
  DB --> AU[Audit outcome + policy version]
```

Key boundary: **clients never choose their own permissions; endpoints never infer permissions from login status; services never lend their technical privileges to bypass caller policies**.

During review, ask at least three questions:

1. Which business **action** does the endpoint execute? Does it have a dedicated permission or rely on an overly broad role/flag?
2. Are subject and tenant obtained from **authoritative** sources? Can the service be invoked bypassing the UI/gateway?
3. If the PEP denies or the PDP errors, can any branch still update the DB, emit events, create files, or enqueue worker commands?

## 6. Insecure code: authenticating without checking function rights

The TypeScript/Express snippet below intentionally demonstrates the flaw:

```ts
// INSECURE — for recognizing BFLA only
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  const invoiceId = req.params.id;
  // Any authenticated user reaches the invoice approval branch.
  const result = await invoiceRepository.approve(invoiceId);
  res.json(result);
});
```

`requireAuthenticated` may validate JWTs strictly. Yet it fails to answer: *Does this user have `invoice:approve`? May they approve this specific invoice? Is it in their tenant? Is the invoice in an approvable state? Is the approver the same person who created it?*

### Second flaw: trusting client-supplied role or permission

```ts
// INSECURE — client data is never proof of authority
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  if (req.body.role !== "approver") return res.sendStatus(403);
  await invoiceRepository.approve(req.params.id);
  return res.sendStatus(204);
});
```

Clients control `role` in the body, rendering the check worthless. Replacing it with `req.user.role` remains insufficient if that role is global, belongs to another tenant, or comes from a token whose role was revoked when fresh permission data is required.

## 7. Safer server-side implementation

The example below models **invoice approval**, requiring simultaneously the functional permission `invoice:approve`, object-level authority on the invoice, and workflow constraints. It intentionally separates **PDP** from **PEP**, obtaining the principal from authentication middleware and invoice metadata from an authoritative repository.

```ts
type VerifiedPrincipal = {
  subjectId: string;
  activeTenantId: string; // membership verified by server
};

type InvoiceAuthz = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "PENDING" | "APPROVED" | "CANCELLED";
  authzVersion: number;
};

type AuthzDecision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function approveInvoice(
  principal: VerifiedPrincipal,
  invoiceIdFromRoute: string,
  requestId: string
) {
  // Route ID is client input; metadata comes from authoritative source.
  const invoice: InvoiceAuthz | null =
    await invoiceRepository.getAuthorizationSnapshot(invoiceIdFromRoute);
  if (!invoice) throw new NotFoundError();

  let decision: AuthzDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: principal.subjectId,
      subjectTenantId: principal.activeTenantId,
      action: "invoice:approve", // server-assigned per operation, never from body
      resource: invoice,
      context: { separationOfDuties: true }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.record({
    requestId,
    subjectId: principal.subjectId,
    action: "invoice:approve",
    resourceId: invoice.id,
    tenantId: invoice.tenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP blocks both DENY and ERROR before calling mutation.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Prevent TOCTOU: state/tenant/version could change after PDP check.
  const updated = await invoiceRepository.approveIfAuthorizedState({
    invoiceId: invoice.id,
    tenantId: principal.activeTenantId,
    expectedStatus: "PENDING",
    checkedAuthzVersion: invoice.authzVersion,
    expectedCreatorNotEqualTo: principal.subjectId
  });
  if (!updated) throw new ConflictOrForbiddenError();
  return updated;
}
```

**Limitations of the example:** `policyEngine` must independently verify `invoice:approve` from the subject's role/permissions **within the valid tenant**, anti-self-approval rules, invoice status, and all real ABAC rules. Middleware, repository, audit, exceptions, and transactions are left as adapters to implement. `context.separationOfDuties` is a server-selected business configuration, not proof of approval rights. If permission also depends on monetary thresholds, organizational relationships, or MFA, those must be evaluated and kept consistent at execution time.

`approveIfAuthorizedState` must genuinely **enforce the passed conditions inside the query or transaction**; merely naming the method safely provides no security. If the action emits events, ledger entries, or external side effects, use transactions/outboxes so `DENY` or concurrency conflicts never trigger unintended side effects.

### SQL enforcing state at execution time

Illustrative query for a policy forbidding creators from self-approving:

```sql
UPDATE invoices
SET status = 'APPROVED',
    authz_version = authz_version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND authz_version = :checked_authz_version
  AND created_by <> :verified_subject_id;
```

The application must verify the updated row count; never report success when zero rows changed. This is a **data-use guard**, not a replacement for the PDP checking the **`invoice:approve` functional permission**. A user lacking that permission must never execute the `UPDATE` even if DB predicates match.

### Service methods must also be protected

Route guards are insufficient when `approveInvoice()` can also be invoked via GraphQL, admin CLI, or workers. Place authorization at the **shared business entry point** or ensure every independent entry point calls the PEP before any side effects. When an operation legitimately runs under a service identity, define policies for **service-initiated operations** rather than passing arbitrary `skipAuth=true` flags.

## 8. Roles, functions, and least privilege

Preventing BFLA requires an explicit permission model that is testable and avoids unintended exposure when new endpoints are added:

- **Deny by default:** functions/actions lacking a permission mapping must never open automatically to all logged-in users.
- **Explicit route-to-action mapping:** every operation has a distinct permission name; renaming routes preserves controls by actual behavior.
- **Properly scoped roles:** a subject holding `approver` in tenant A holds no approval rights in tenant B.
- **ABAC and business rules:** actions may require business hours, valid resource state, MFA, or that the user is not the creator.
- **Least privilege:** common roles do not bundle dangerous actions like `user:role:assign`, `policy:activate`, or `audit:export` unless strictly needed.
- **Separation of duties:** the account creating an invoice cannot also approve it when independence is required, even if holding the approver role.
- **Versioned and audited policies:** changes to role-to-permission/ABAC mappings are reviewed, rolled out, tested, and versioned so decisions can be reconstructed.

### Permission matrix as a testing contract

| Subject in matching tenant | `document:read` | `document:update` | `invoice:approve` | `tenant:role:assign` |
|---|---|---|---|---|
| `viewer` | Allow if object/context valid | Deny | Deny | Deny |
| `editor` | Allow if object/context valid | Allow if object/context valid | Deny | Deny |
| `approver` | Per explicitly granted read rights | Deny unless explicitly granted | Allow if invoice/context valid | Deny |
| `tenant-admin` | Per policy | Per policy | Per policy, not by default | Allow within tenant for permitted target roles |
| User with no relevant role | Deny by default | Deny | Deny | Deny |

This table is a **design assumption for this lesson**, not a universal default role matrix. Development and security teams must agree on expectations per action and test against the matrix rather than inferring intent from running code.

## 9. Same function across multiple APIs: ensuring no bypasses

All of these paths can execute the same `invoice:approve` action:

```text
POST /api/invoices/{id}/approve          (REST)
mutation approveInvoice(id: ID!)         (GraphQL)
InvoiceApprovalService.approve(id)       (internal call)
InvoiceApprovalJob(invoiceId)            (background worker)
admin-cli invoices approve <id>          (admin tooling)
```

Placing checks only in the REST route fails if workers or GraphQL call the repository directly. Maintain an **entry-point inventory**, map functions to actions, and mandate PEPs on every execution path. Paths sharing an action can share a policy engine, while passing accurate principal/actor, tenant, object, and context.

A flaw akin to **confused deputy** arises when a worker holds a service account permitted to approve invoices across all tenants, yet pulls `invoiceId` from a job enqueued by a regular user. If the worker validates only its own service credentials, it executes BFLA on the caller's behalf. Bind jobs to requester, `invoice:approve` permission, resource, tenant, and lifetime, re-checking permissions at the appropriate time.

For bulk operations, check permissions across the **entire list** or per item, with clear contracts on partial results. Checking only the first item and applying to the rest is a scope flaw. For search/export, check the action's permission and filter data at the source by object/tenant rights rather than hiding the export button in the UI.

## 10. Testing BFLA against real APIs and policy unit tests

**Testing objective:** users **authorized** for a function must succeed, **unauthorized** users must be blocked **before side effects**, and object/tenant boundaries must hold. Verify status codes, bodies, DB state, events, and audits.

| Test Case | Expectation |
|---|---|
| `viewer` calls valid document read API | `ALLOW` if resource/tenant/context match. |
| `viewer` calls `invoice:approve` | `DENY`; invoice remains `PENDING`. |
| `editor` calls `document:delete` with only update rights | `DENY`; data is not deleted. |
| Valid `approver` approves `PENDING` invoice | `ALLOW` if tenant, object rights, and separation of duties hold. |
| `approver` of tenant A approves tenant B invoice | `DENY`; A's role does not apply in B. |
| `approver` approves an invoice they created | `DENY` if policy forbids self-approval. |
| `tenant-admin` in A assigns role to tenant B user | `DENY`; B's membership unchanged. |
| Regular user sends `isAdmin=true` or `role=admin` in body | Does not alter effective rights; API checks verified principal. |
| Same action via REST/GraphQL/job | Every entry point calls PEP and applies identical or equivalent policy. |
| Client calls admin endpoint despite hidden UI button | `DENY`; UI is not a control layer. |
| PDP timeout or role lookup failure | `ERROR`/fail closed; no side effects. |
| New policy revokes permission while cache holds `ALLOW` | Cache invalidated/version-checked; user can no longer execute forbidden function. |
| Swapped HTTP method/path or legacy endpoint version | Guard still protects the underlying action; no open legacy path. |
| Mass-assignment mutation adds sensitive fields | Only permitted fields updated; privileged fields separately controlled. |

### 10.1. Policy unit test example

Assume the policy evaluator receives normalized subject/action/resource/context. The Vitest snippet below is a **conceptual test template**; `evaluateInvoicePolicy` and fixtures must be implemented by the system:

```ts
import { describe, expect, it } from "vitest";
import { evaluateInvoicePolicy } from "./invoice-policy";

const validInvoice = () => ({
  id: "invoice-42",
  tenantId: "tenant-A",
  createdBy: "user-creator",
  status: "PENDING"
});

const actor = (role: string, tenantId = "tenant-A") => ({
  id: "user-approver",
  activeTenantId: tenantId,
  rolesInTenant: [role]
});

describe("invoice:approve permission", () => {
  it("denies viewer even within same tenant", () => {
    expect(evaluateInvoicePolicy(actor("viewer"), "invoice:approve", validInvoice())
      .effect).toBe("DENY");
  });

  it("allows authorized approver on in-scope invoice", () => {
    expect(evaluateInvoicePolicy(actor("approver"), "invoice:approve", validInvoice())
      .effect).toBe("ALLOW");
  });

  it("denies approver from another tenant", () => {
    expect(evaluateInvoicePolicy(actor("approver", "tenant-B"),
      "invoice:approve", validInvoice()).effect).toBe("DENY");
  });

  it("denies invoking an ungranted action", () => {
    expect(evaluateInvoicePolicy(actor("approver"),
      "tenant:role:assign", validInvoice()).effect).toBe("DENY");
  });

  it("denies self-approval per separation of duties", () => {
    const invoice = { ...validInvoice(), createdBy: "user-approver" };
    expect(evaluateInvoicePolicy(actor("approver"),
      "invoice:approve", invoice).effect).toBe("DENY");
  });
});
```

A policy unit test returning `DENY` **does not prove** that routes actually invoke the evaluator. Pair with integration tests using two principals differing in role/tenant, hitting real endpoints, and asserting the invoice remains unchanged. When probing alternate URLs or methods, verify no unguarded execution paths exist rather than assuming `404` automatically implies safety.

### 10.2. HTTP integration and side-effect testing

Example test harness using Supertest, local test API/DB, and fixture-issued test tokens:

```ts
// ILLUSTRATIVE: app, testTokens, testDb, seedInvoice are test fixtures.
it("viewer cannot approve an invoice via the API", async () => {
  const invoice = await seedInvoice({
    id: "invoice-42", tenantId: "tenant-A", status: "PENDING"
  });

  const response = await request(app)
    .post(`/api/invoices/${invoice.id}/approve`)
    .set("Authorization", `Bearer ${testTokens.viewerTenantA}`);

  expect(response.status).toBe(403);
  expect((await testDb.getInvoice(invoice.id)).status).toBe("PENDING");
  expect(await testDb.countApprovalEvents(invoice.id)).toBe(0);
});
```

This code relies on hypothetical fixtures and is not standalone runnable. In real projects, verify downstream systems such as outboxes, message queues, and audits to catch "API returns 403 yet side effects occurred". Status `404` may be chosen to conceal objects per API contract; assertions must match the agreed contract.

## 11. Observing and auditing unauthorized function attempts

When the PEP yields `DENY` or `ERROR`, audit events should capture enough context to answer **who invoked which function on which resource and why it was blocked**:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "event_id": "3932274a-f49d-42bc-90df-ff2ae583a98d",
  "request_id": "req-approve-108",
  "service": "billing-api",
  "subject_id": "user-viewer-17",
  "subject_tenant_id": "tenant-A",
  "action": "invoice:approve",
  "resource": { "type": "invoice", "id": "invoice-42", "tenant_id": "tenant-A" },
  "decision": "DENY",
  "reason_code": "FUNCTION_PERMISSION_MISSING",
  "policy": { "id": "invoices.approve", "version": "v5" },
  "enforcement_result": "BLOCKED"
}
```

Never log raw tokens, session cookies, API keys, or sensitive payloads. A denied request does not automatically prove malicious intent: clients may be outdated or a role may have been recently revoked. Nevertheless, spikes in `DENY` rates on `tenant:role:assign`, `policy:activate`, or `report:export` warrant investigation. Correlate with access logs, role/policy changes, HTTP codes, and **actual data state** to assess impact.

Audit logs never substitute for a PEP: if a service logs `DENY` and then calls the repository anyway, security has failed. Monitor both **denied attempts** and anomalous spikes in privileged functions actually completing.

## 12. Hands-on exercise: spotting BFLA in a role-change endpoint

Consider this pseudocode in a multi-tenant application:

```ts
app.patch("/api/tenants/:tenantId/users/:userId/role", requireLogin,
  async (req, res) => {
    await membershipStore.setRole({
      tenantId: req.params.tenantId,
      userId: req.params.userId,
      newRole: req.body.role
    });
    res.sendStatus(204);
  }
);
```

**Question:** identify at least five authorization flaws and propose how to test them.

**Reference solution:** (1) `requireLogin` only authenticates, missing the `tenant:role:assign` permission; (2) fails to verify the caller holds admin rights in the target tenant; (3) trusts tenant from URL without verifying the target's membership/tenant; (4) fails to validate whether the **target role** is within the allowlist of roles the caller may assign, enabling self-escalation; (5) fails to check whether the actor is modifying their own role or violating separation of duties; (6) lacks object/state bounds and auditing; (7) lacks transaction/race protection when roles change concurrently. Move the PEP into the service, enforce RBAC/ABAC and tenant/object policies, check role escalation, and make DB writes conditional. Test regular users calling the endpoint, admin A modifying B's users, assigning `superadmin` to oneself, assigning ungranted roles, and calling APIs directly instead of UI; all unauthorized attempts must create zero side effects.

## 13. Pre-deployment BFLA review checklist

1. **Inventory functions:** REST methods, GraphQL resolvers, RPCs, WebSockets, CLIs, workers, search/export/download, and admin actions.
2. **Assign explicit actions:** every critical function has a dedicated permission, never relying solely on `requireLogin` or broad roles.
3. **Check server-side:** PEP at the appropriate service/entry point, PDP evaluating subject/action/resource/context and denying by default.
4. **Preserve tenant/object scope:** tenant-scoped roles, owner/ACL/resource-status and target-role checks; repositories protected by predicates/transactions.
5. **Eliminate self-asserted client permissions:** never trust `role`, `isAdmin`, `canApprove`, `tenantId`, or `skipAuthorization` from body/headers.
6. **Eliminate bypass paths:** legacy, internal, GraphQL, batch, scheduled jobs, and workers all enforce appropriate authorization.
7. **Manage permission changes:** version policy/role mappings, review, test `DENY -> ALLOW` cases, and invalidate caches when rights are revoked.
8. **Assert real effects:** negative integration tests verify data, queues, export files, and events stay unchanged after `DENY` or `ERROR`.
9. **Audit safely:** record accurate subject, action, resource, tenant, policy version, reason code, and block outcome; never log secrets.

**BFLA** reminds us that because a function exists in the system does not mean every authenticated user may invoke it. To prevent this flaw, bind permissions **to the business action itself**, enforce on the server across all entry points, combine object/tenant checks, and prove through tests that unauthorized calls trigger zero sensitive effects.
