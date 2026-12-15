# Do Not Rely on Hidden UI Buttons — Enforcing Authorization on the Server

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions depend on **subject, action, resource, and context**. The **"Do Not Rely on Hidden UI Buttons"** topic in the **Server-side enforcement** chapter emphasizes the single most important trust boundary in authorization implementation: **the user interface has no authority to decide which actions are permitted to execute**.

For example, an application displays the **Approve invoice** button only to authorized accounting staff. Yet even if the button is hidden, disabled, removed from the DOM, or the admin page is omitted from the navigation menu, browsers and other clients can still issue direct HTTP requests. If the API simply assumes "unauthorized users won't see the button," any logged-in user lacking permissions can perform administrative actions.

> **Core rule to remember:** **Hiding a button is a user-experience (UX) decision; checking permissions on the server is a security control.** Every execution path that can read data, mutate state, or cause side effects must independently verify that the caller is allowed to perform **the exact action on the exact resource in the exact tenant and current context**.

This lesson uses a multi-tenant SaaS scenario to illustrate RBAC, ABAC, object-level permissions, least privilege, auditing, and testing against unauthorized access. Code samples are educational examples, not complete production-ready modules.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why `display:none`, `disabled`, conditional rendering, or hiding routes from menus **cannot stop unauthorized requests**.
2. Distinguish **authentication**, **authorization**, validation, CSRF protection, and browser controls.
3. Identify the server-side **Policy Enforcement Point (PEP)** and integrate PDP/PIP decisions prior to business operations.
4. Check permissions by subject–action–resource–context, combining tenant-scoped roles, owner/ACL, fields, and workflow state.
5. Design UIs that display *capabilities* without using display results as authorization proof.
6. Apply equivalent checks across REST, GraphQL, RPC, job workers, file downloads, background events, and legacy API paths.
7. Write negative tests confirming **requests are rejected with zero side effects**, even when users alter URLs, IDs, methods, or clients.
8. Handle authorization errors and auditing following **deny by default**, **least privilege**, and **fail closed**.

## 2. Why Does Hiding a Button Not Stop the Action?

When loading a page, the client typically receives HTML, JavaScript, API data, and a credential/session. JavaScript executes on a device **controlled by the user**; the user can inspect, modify, or skip that UI code entirely.

```tsx
// Governs UI rendering only. NOT authorization enforcement.
function InvoiceActions({
  canApprove,
  onApprove
}: {
  canApprove: boolean;
  onApprove: () => void;
}) {
  return (
    <section>
      {canApprove && (
        <button type="button" onClick={onApprove}>
          Approve invoice
        </button>
      )}
    </section>
  );
}
```

When `canApprove=false`, the button is not rendered. That **does not turn the invoice approval endpoint into a protected endpoint**: the API still must authorize every request.

### UI Restrictions Commonly Mistaken for Security

| Client-Side Restriction | UX Effect | Stops Unauthorized API Calls? |
| --- | --- | --- |
| `display: none` or `visibility: hidden` | Visually hidden | **No** |
| `disabled` on `button` | Prevents normal clicks | **No** |
| Not rendering component by role | Cleaner UI, fewer mistakes | **No** |
| Omitting route from menu/sidebar | Less discoverable to users | **No** |
| Frontend route guard redirecting elsewhere | Friendly navigation | **No** |
| Allowing click only when `canApprove=true` | Reduces invalid user actions | **No** |
| Checking permissions when request hits server | Blocks action if unauthorized | **Yes, if checked accurately and enforced before side effects** |

This holds true regardless of React, Vue, Angular, or plain HTML. **No client can be trusted to decide permissions itself**, including mobile apps, desktop clients, CLIs, or partner integrations.

## 3. Running Scenario: Invoice Approval Button in SaaS

Suppose an invoicing app serves two tenants:

```text
Tenant: org_a
  Alice: creator/editor, created invoice_a7
  Bob: finance_approver, limit 50 million VND
  Minh: viewer, may only read metadata

Tenant: org_b
  Lan: finance_approver in org_b
  Invoice: invoice_b9

Invoice invoice_a7:
  tenantId = org_a
  creatorId = Alice
  status = submitted
  amountVnd = 12_000_000
```

**Illustrative policy:**

- `invoice:read` has separate permissions from `invoice:approve`.
- To approve, the actor must hold `finance_approver` **in the invoice's real tenant**, with active membership and sufficient limit.
- The invoice must be in `submitted` status; never re-approve `approved` or `cancelled`.
- The actor **cannot self-approve an invoice they created** (maker–checker SoD rule).
- Additional ABAC rules, such as valid recent MFA or amount-tier policies, may apply.
- An active `explicit deny`, if supported by policy, must never be accidentally overridden by an allow rule.

When Minh logs in, the UI hides the approve button. However, if Minh sends:

```http
POST /api/tenants/org_a/invoices/invoice_a7/approve
Authorization: Bearer <valid-session-for-minh>
Content-Type: application/json

{}
```

The API must **independently detect that Minh lacks `invoice:approve` and leave the invoice untouched**. This tests an API **you are authorized to manage**; examples never encourage testing unauthorized external systems.

### What About a High Role in Another Tenant?

Lan is an approver in `org_b`. Even if Lan knows ID `invoice_a7` from `org_a`, an approver role in B does not allow approving A's invoice. The server must never pick "the user's highest role" globally; it must evaluate **membership in the invoice's real tenant**.

## 4. Trust Boundary: What Is Data and What Is Authority?

A request can carry fields that look like permission evidence, yet **are all caller-controlled**:

```json
{
  "invoiceId": "invoice_a7",
  "tenantId": "org_a",
  "approvedBy": "user_bob",
  "role": "finance_approver",
  "isAdmin": true,
  "canApprove": true,
  "status": "approved"
}
```

This body **does not prove** the caller is Bob or holds approval permission. On an approve endpoint, it is best not to accept these fields at all: derive actor from the verified session; load invoice and tenant from the repository; fix the action from the route; transition state to `approved` on the server when policy holds.

| Data | Authoritative Source |
| --- | --- |
| Who is calling? | Server-verified session/token |
| Which action to evaluate? | Server-mapped route/controller or command |
| Which invoice ID? | Lookup parameter from request, then repository confirms resource |
| Invoice's real tenant? | Trusted DB/resource store |
| Role in tenant? | Trusted, scoped membership/assignment service |
| Invoice owner/creator? | Trusted DB/business audit |
| Limit/clearance? | Verified policy/identity/finance service |
| Sufficiently fresh MFA? | Server-side authentication/session service |
| Invoice status at commit? | Versioned DB transaction/workflow source |
| Whether UI hides or shows button? | UX only; **never authorization evidence** |

**Principle:** The client may **propose target resources and business parameters** per contract, never self-declare privileges and expect the server to trust them.

## 5. Authentication, Authorization, and Complementary Controls

| Control | Question | Can Hiding a Button Replace It? |
| --- | --- | --- |
| **Authentication** | Who is the caller; is the session valid? | No |
| **Function-level authorization** | Is principal allowed to run `invoice:approve`? | No |
| **Object-level authorization** | Is principal allowed to act on `invoice_a7`? | No |
| **Tenant isolation** | Does permission apply to `org_a` or another tenant? | No |
| **Field-level authorization** | Which fields may principal write and view? | No |
| **ABAC/business policy** | Are status, amount, MFA, and SoD satisfied? | No |
| **Input validation** | Do body/IDs match schema and valid values? | No |
| **CSRF defense** | Was browser tricked into sending a session request? | No |
| **CORS** | Does browser allow cross-origin script reads/requests? | No |

**Logged in ≠ authorized.** A valid JWT/session only authenticates the principal; the server must still check permissions for each action/resource. CORS is a browser policy and cannot replace authorization because non-browser clients can call APIs. CSRF tokens prevent cross-site forged browser requests, yet an authenticated user deliberately crafting an unauthorized request must still be rejected by the server.

## 6. Why Are Frontend "Barriers" So Easy to Bypass?

A client can:

- Edit HTML/CSS attributes, execute custom JavaScript, or skip the frontend app altogether.
- Send direct HTTP requests to UI-hidden endpoints, even if unlinked from menus.
- Replay previously observed requests after roles, ownership, or tenant memberships changed.
- Alter path, ID, method, query, body, and client-controllable headers.
- Call APIs via mobile apps, CLIs, server-to-server clients, or outdated app versions.
- Supply `isAdmin=true`, `canApprove=true`, `tenantId`, or `approvedBy` in the body.
- Invoke GraphQL mutations/RPCs unused by the current UI.

These actions **are not bypasses of server authorization**; they merely show the UI cannot prevent **constructing requests**. Security lies in how the server handles those requests.

### Hidden UI vs. "Unpublished" APIs

An endpoint missing from page links and OpenAPI docs may still be deployed. If the backend allows any authenticated principal to call it, "nobody knows the URL" is **security by obscurity**, not authorization.

Hiding endpoints can reduce noise or exposure secondarily, but is **never enough** to protect sensitive functionality.

## 7. Enforcement Must Sit on the Server Before the Action

A sound flow:

```mermaid
flowchart TD
  A["Client: UI with or without button"] --> B["HTTP API / server PEP"]
  B --> C{"Principal authenticated?"}
  C -->|No| U["401; do not execute"]
  C -->|Yes| D["Validate request and load real resource"]
  D --> E["PIP: tenant, role, owner, state, context"]
  E --> F["PDP: subject + action + resource + context"]
  F -->|Deny / NotApplicable| X["403/404; no side effect"]
  F -->|Indeterminate or PIP error| Y["503/safe error; no side effect"]
  F -->|Permit| G["PEP checks obligations and guards"]
  G --> H{"Transaction/conditions still valid?"}
  H -->|No| K["409/412 or safe error"]
  H -->|Yes| I["Business operation + commit + outbox"]
  I --> J["Response DTO and outcome audit"]
```

Components:

- **PEP (Policy Enforcement Point):** middleware, controller, service, or data-access guard that **genuinely blocks** the operation without a `Permit`.
- **PDP (Policy Decision Point):** evaluates RBAC, ABAC, ACL/ReBAC, tenant, function, and field policies.
- **PIP (Policy Information Point):** supplies trusted roles, memberships, owners, tenants, resource states, and attributes.
- **PAP (Policy Administration Point):** defines and manages approved policy versions.

A PDP returning `Deny` while the controller still calls the repository is an **enforcement failure**. Middleware that "checks auth" by only validating the session without checking action/object also leaves the gap open.

## 8. Rules Must Check the Exact Resource, Not Only the Route

An overly broad rule:

```ts
// ANTI-PATTERN: logged in means any invoice can be approved.
if (req.user) {
  await invoices.approve(req.params.invoiceId);
}
```

A rule can remain overly broad even when checking a role:

```ts
// ANTI-PATTERN: role from another tenant is accepted too.
if (principal.memberships.some(m => m.role === "finance_approver")) {
  await invoices.approve(req.params.invoiceId);
}
```

A proper decision must check:

```text
subject:
  verified user:Bob
  active membership finance_approver@org_a

action:
  invoice:approve

resource:
  invoice:invoice_a7
  actualTenantId: org_a
  creatorId: Alice
  status: submitted
  amountVnd: 12_000_000

context:
  verified session, MFA assurance
  time/policy version, grant expiry

policy:
  Permit iff action role/scope match
  AND actor != creator
  AND amount <= approved limit
  AND status submitted
  AND all other required conditions
```

Even the invoice **owner** is not automatically allowed to approve if policy dictates maker–checker. Even a **tenant admin** is not implicitly allowed to approve funds when that role only manages members.

## 9. Permission Matrix and Hidden-Button Scenarios

| Principal | Does UI Show Approve Button? | Server on Direct Call | Why |
| --- | --- | --- | --- |
| Alice (creator, editor role) | Hidden or disabled | `Deny` | Lacks approve permission; SoD |
| Minh viewer@org_a | Hidden | `Deny` | Lacks `invoice:approve` action |
| Bob finance_approver@org_a | Shown if UI has latest state | May `Permit` | Role, tenant, amount, state, MFA must hold |
| Bob finance_approver@org_a, already approved | Hidden | `Deny` or conflict | State no longer `submitted` |
| Lan finance_approver@org_b, tenant A invoice | Hidden | `Deny` | Wrong tenant |
| Unauthenticated user | Hidden | `401` | No valid identity |
| Bob's role just revoked while tab still shows button | May still display | `Deny` | Server decides on current permissions |
| Bob has role but exceeds limit | Hidden for UX | `Deny` | ABAC/limit unsatisfied |
| Bob has role, yet PDP/PIP fails | UI may show stale button | Do not execute, safe error | Insufficient proof for Permit |

**The UI does not need to know the entire policy**; the server can return minimal capabilities for UI button rendering, while still recomputing or verifying at execution time. Never treat this table as a universal product policy if enterprise rules differ.

## 10. Proper UI Design: Capabilities Are Hints, Not Certificates

An application might call:

```http
GET /api/tenants/org_a/invoices/invoice_a7/capabilities
Authorization: Bearer <verified-session>
```

The response returns hints strictly for UX:

```json
{
  "resourceId": "invoice_a7",
  "capabilities": {
    "read": true,
    "approve": false,
    "export": false
  },
  "policyVersion": "invoice-policy-v8"
}
```

On the client:

```tsx
type InvoiceCapabilities = {
  read: boolean;
  approve: boolean;
  export: boolean;
};

function InvoiceToolbar({
  capabilities,
  approve
}: {
  capabilities: InvoiceCapabilities;
  approve: () => Promise<void>;
}) {
  return (
    <div>
      {capabilities.approve && (
        <button type="button" onClick={() => { void approve(); }}>
          Approve invoice
        </button>
      )}
    </div>
  );
}
```

**Proper use:** the capabilities response keeps the UI from offering unusable actions to users. **Improper use:** the server accepting an approve request because the caller sent `capabilities.approve=true` or because it returned `true` earlier.

### Capabilities Can Go Stale

At `t0`, Bob can approve and the UI renders the button. At `t1`, an admin revokes Bob's role or someone else approves the invoice. At `t2`, Bob clicks the button. **The server must reject if current permissions/state disallow it.** The UI handles the error with a clear message, refetches capabilities, and updates the view.

Using a purpose-built *signed capability token* is a different authorization model with issuer, audience, scope, expiry, and revocation verified on the server. Never treat plain booleans or capability JSON as an authorization token.

### Capabilities Endpoints Must Also Prevent Data Leaks

Someone not permitted to know invoice A exists must not be able to query invoice A's capabilities to probe IDs, tenants, roles, ACLs, or state. The capabilities endpoint itself requires object-level/tenant checks and matching response rules.

## 11. Server-Side Action Contracts

Map each endpoint to a **fixed action**:

```text
GET    /api/invoices/:id                  -> invoice:read
PATCH  /api/invoices/:id                  -> invoice:update-draft
POST   /api/invoices/:id/submit           -> invoice:submit
POST   /api/invoices/:id/approve          -> invoice:approve
POST   /api/invoices/:id/reject           -> invoice:reject
POST   /api/invoices/:id/export           -> invoice:export
POST   /api/invoices/:id/transfer-owner   -> invoice:transfer-owner
DELETE /api/invoices/:id                  -> invoice:delete
```

Never accept a client field `"action": "read"` to downgrade `POST /approve` into an `invoice:read` check while still approving. Every **side-effecting code path** must bind to its real business action.

### Same URL, Different Methods

`GET /invoices/:id` does not share permissions with `DELETE /invoices/:id`. Routers and authorization middleware must check method/operation; wildcard rules like "all methods on `/invoices/*` require viewer" are far too broad.

`PUT`, `PATCH`, `POST`, `DELETE`, uploads, imports, and special action endpoints each require explicit contracts. `HEAD`, exports, previews, and downloads also need appropriate read checks; never treat them as harmless just because they do not mutate.

## 12. Server Example: Input Parsers and Object-Level Policy

Let's illustrate `POST /api/tenants/:tenantId/invoices/:invoiceId/approve`. The request **needs no permission-granting body**; actor, tenant, and state all come from the server.

### Data Types

```ts
type Principal = {
  id: string;
  active: boolean;
  sessionId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "rejected";
  amountVnd: bigint;
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "finance_approver";
  active: boolean;
  approvalLimitVnd: bigint;
  grantRevision: string;
};

type VerifiedContext = {
  mfaRecent: boolean;
  sessionActive: boolean;
  evaluatedAtMs: number;
  policyVersion: string;
};

type Decision =
  | {
      effect: "Permit";
      policyVersion: string;
      grantRevision: string;
    }
  | { effect: "Deny"; reason:
      "WRONG_TENANT_OR_ROLE" | "SELF_APPROVAL" |
      "LIMIT_EXCEEDED" | "WRONG_STATE" | "MFA_REQUIRED" }
  | { effect: "Indeterminate"; reason: "FACTS_UNAVAILABLE" };

function parseInvoiceId(raw: unknown): string | null {
  if (typeof raw !== "string" ||
      !/^invoice_[a-zA-Z0-9_-]{1,64}$/.test(raw)) {
    return null;
  }
  return raw;
}
```

**An ID parser is only validation**, not authorization. TypeScript types also do not verify runtime sessions/tokens; `Principal`, `Membership`, `Invoice`, and `VerifiedContext` must come from trusted services with runtime boundary validation.

### Illustrative Policy Function

```ts
function decideInvoiceApproval(
  principal: Principal,
  invoice: Invoice,
  membership: Membership | null,
  context: VerifiedContext
): Decision {
  if (!principal.active || !context.sessionActive ||
      !membership || !membership.active ||
      membership.userId !== principal.id ||
      membership.tenantId !== invoice.tenantId ||
      membership.role !== "finance_approver") {
    return { effect: "Deny", reason: "WRONG_TENANT_OR_ROLE" };
  }

  if (invoice.status !== "submitted") {
    return { effect: "Deny", reason: "WRONG_STATE" };
  }
  if (invoice.creatorId === principal.id) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }
  if (invoice.amountVnd > membership.approvalLimitVnd) {
    return { effect: "Deny", reason: "LIMIT_EXCEEDED" };
  }
  if (!context.mfaRecent) {
    return { effect: "Deny", reason: "MFA_REQUIRED" };
  }
  return {
    effect: "Permit",
    policyVersion: context.policyVersion,
    grantRevision: membership.grantRevision
  };
}
```

This is a **simplified hypothetical policy**; it does not yet handle explicit deny, per-invoice ACLs, delegation, classification, or multi-currency limits. Real systems must add relevant checks in the PDP. Never substitute a `null` membership when **the membership source failed**: "no verified membership found" may be Deny, whereas "unable to load permission source" must be **Indeterminate** and never execute.

## 13. Controller Example: PEP Rejecting Before Business Operations

```ts
// Pseudocode: Request/Reply, repositories, and services must be implemented.
async function approveInvoice(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  const claimedTenantId = parseTenantId(req.params.tenantId);
  if (!invoiceId || !claimedTenantId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Accept only empty contract; reject isAdmin/approvedBy/role.
  if (!isEmptyJsonObject(req.body)) {
    return reply.status(400).send({
      error: "INVALID_BODY", requestId
    });
  }

  let invoice: Invoice | null;
  let membership: Membership | null;
  let context: VerifiedContext;
  try {
    // When IDs are only unique within a tenant, use composite lookup
    // (verifiedTenantId, invoiceId) instead of bare findById.
    invoice = await invoiceRepository.loadTrustedById(invoiceId);
    if (!invoice || invoice.tenantId !== claimedTenantId) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    membership = await tenantMemberships.findVerified(
      principal.id, invoice.tenantId
    );
    context = await sessionPolicyContext.loadVerified(principal);
  } catch {
    // Permission source unavailable: never infer Permit.
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideInvoiceApproval(
    principal, invoice, membership, context
  );
  if (decision.effect !== "Permit") {
    await auditAuthorizationDecision({
      requestId, principalId: principal.id,
      resourceId: invoice.id,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      effect: decision.effect,
      reason: decision.reason,
      enforcementOutcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  // Service must re-verify or guard all permission-affecting facts
  // at commit, while creating audit/outbox in the same transaction.
  const result = await invoiceCommands.approveWithGuards({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    actorId: principal.id,
    expectedVersion: invoice.version,
    expectedGrantRevision: decision.grantRevision,
    policyVersion: decision.policyVersion,
    requestId
  });

  if (!result.committed) {
    return reply.status(409).send({
      error: "STATE_OR_AUTHORIZATION_CHANGED", requestId
    });
  }
  return reply.status(200).send({
    data: { id: invoice.id, status: "approved" },
    requestId
  });
}
```

**This is architectural pseudocode**, not standalone runnable code: `Request`, `Reply`, `isEmptyJsonObject`, `parseTenantId`, `invoiceCommands`, and services are undefined. Items to finish for production:

- Catch exceptions when audit, repository/command, or policy engine fail; never let an exception become `Permit` or return success after rollback.
- Read the invoice and permission sources under a consistent snapshot/consistency model. `expectedGrantRevision` does nothing if the implementation ignores it.
- If explicit deny/ACLs exist, rule-combining semantics must live in the PDP; this simplified example omits them.
- Approval must verify **both permissions and state** before mutating; never call `update(...)` first and check afterward.
- Response DTOs include only permitted fields. Never return the full entity with confidential info merely because "approve succeeded."
- If auditing is mandatory for sensitive actions, ensure durability when the audit service is unavailable, such as a transactional outbox or halting execution per policy. Never treat lost post-commit logs as complete auditing.

### Why Is `approvedBy` Omitted from the Request?

The server sets `approvedBy = principal.id` inside the authorized command. Accepting `approvedBy` from the body lets unauthorized callers claim they are acting for another approver—a **mass assignment/identity spoofing** risk.

## 14. Transactions and TOCTOU: UI and Server Checks Can Go Stale

Even when the server checks permissions correctly at `t0`, state can change before commit:

```text
t0: Bob has finance_approver role, invoice submitted
t1: PDP issues Permit
t2: Bob's role is revoked or invoice was cancelled by Alice
t3: Handler still writes approved if UPDATE filters only by invoiceId
```

This is **time-of-check to time-of-use (TOCTOU)**. For sensitive operations:

1. Put business-state checks and mutations in the same transaction when possible.
2. Include `tenantId`, `version`, and `status` conditions in the `UPDATE`.
3. Protect permission sources **outside the invoice table**—such as membership, role/grant revisions, explicit deny, and policy version—using consistency tokens, locks/rechecks, or equivalent.
4. Distinguish a `Permit` decision from a `COMMITTED` result; on conflict, do not return `200`.
5. If an action is enqueued asynchronously, evaluate permissions at **execution time** rather than trusting enqueue-time decisions forever.

### SQL for State Guards

```sql
-- Illustrative query: does NOT independently check membership/SoD/MFA.
UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1,
    approved_at = CURRENT_TIMESTAMP
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_actor_id
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

This query prevents wrong-tenant writes, invalid-state approvals, and self-approval, **yet does not prove the actor holds the approver role, limit, MFA, or unrevoked grant**. Use it inside the full authorization/transaction flow. If `UPDATE` returns **0 rows**, never treat it as success. Under high concurrency requirements, apply transactions/locking/versioning aligned with live permission data.

## 15. Authorization Across Router, Controller, Service, and Repository

A robust design layers **multiple defenses**:

| Layer | Responsibility | Insufficient Alone |
|---|---|---|
| Router/middleware | Authn, canonical action, rate limits, coarse scope | Lacks full object owner/tenant/state |
| Controller/PEP | Map action, validate DTO, invoke policy, block before side effects | Can be bypassed by alternate service callers |
| Domain/service | Business invariants, SoD, guards/transactions | Wrong if fed spoofed principal/tenant |
| Repository/DB | Scoped queries, conditional UPDATE, FK/RLS/constraints | Does not know full RBAC/ABAC policies |
| Worker/consumer | Re-authorize at job execution, workload identity | May misuse overly broad admin credentials |

**Defense in depth does not mean inventing a different policy at every layer.** Define one permission vocabulary and a reusable PDP/policy module; different PEPs must supply the **same subject/action/resource/context** and apply decisions consistently.

### "requireAuthenticated" Middleware Is Not Enough

```ts
// ANTI-PATTERN: logged-in means able to approve.
router.post(
  "/invoices/:id/approve",
  requireAuthenticated,
  invoiceController.approveWithoutPolicy
);
```

Check `invoice:approve` on the **target invoice**, right tenant, state, and context. If middleware checks only a global `role=admin`, BFLA/BOLA/cross-tenant risks remain.

## 16. Object-Level, Field-Level, and Nested Resources

A user allowed to call `invoice:update` on their own invoice **cannot necessarily edit every field**. Example:

```http
PATCH /api/invoices/invoice_a7
Content-Type: application/json

{"description":"Update description","status":"approved","approvedBy":"user_bob"}
```

If the controller runs `Object.assign(invoice, request.body)` or `repository.update(id, body)` unfiltered, callers can mutate `status`/`approvedBy` without hitting the approve endpoint. That **invalidates every approve-button check**.

Defenses:

- `InvoiceDraftPatch` DTO **allowlists** user-editable fields, e.g., `description` and `lineItems` while in draft.
- Reject or strip unknown/unwritable fields per contract **before merging/persisting**.
- `status`, `tenantId`, `approvedBy`, `approvalLimit`, and `createdBy` are **server-managed** or governed by separate workflow permissions.
- Nested objects, JSON Patch, GraphQL inputs, and bulk imports must all check **every field/path**.
- Never return secret fields in responses merely because the client knew the endpoint or object ID.

### Parent–Child Verification

A request like `POST /projects/project_a1/invoices/invoice_b9/approve` must verify the **real project–invoice relationship** and both tenants. Never authorize project A and then approve invoice B fetched solely by ID. The same applies to attachments, comments, invoice lines, and object-storage keys.

## 17. Tenant Isolation: A Role in A Must Not Apply in B

Suppose Bob holds `finance_approver@org_a` but only `viewer@org_b`. If Bob calls an org_b invoice, the server must deny using **his role in B's tenant**. A tenant dropdown or `X-Tenant-Id` header is not proof that the actor holds matching membership permissions.

**Anti-pattern:**

```ts
// WRONG: having this role in any tenant suffices.
const approver = user.roles.includes("finance_approver");
if (approver) await invoices.approve(invoiceId);
```

**Invariant:** For any action on `R@tenant_B`, evaluated memberships/ACLs/roles must bind to **R's real tenant**, and all parent/related objects must be scope-verified. `WHERE id = ?` queries omitting tenant/relationship checks can cause BOLA/IDOR.

### DB Row-Level Security and Connection Pools

RLS and least-privilege DB roles add defense in depth, yet you must also test that tenant context never leaks between requests on the same connection pool and that the app account never bypasses RLS by default. Tenant-filtering RLS does not replace action, workflow, or field permissions.

## 18. CORS, CSRF, and Frontend Guards All Have Limits

Common misconceptions:

**"CORS blocks the API so we don't need role checks."** CORS governs browser cross-origin behavior; it is not authorization for requests from users, CLIs, or other servers.

**"The endpoint requires a CSRF token so viewers can't approve."** CSRF defenses stop third-party sites from forcing browsers to send session-bearing requests. Viewers can still craft requests themselves with valid CSRF tokens if they have an active UI session. `invoice:approve` still must be checked.

**"Signed JWTs carry roles so we don't need tenant/object checks."** Signatures verify token validity under issuer/audience/expiry rules; role claims can lack scope, go stale, or fail to cover owner/ACL/current state. Freshness/revocation strategies and object-level authorization remain mandatory.

**"Frontend route guards redirect unauthorized users."** Users do not have to use that frontend. The backend must protect its endpoints directly.

These are **complementary protections**; none replaces the authorization PEP.

## 19. REST, GraphQL, RPC, and Legacy APIs Must Have Equivalent Permissions

A product may expose multiple surfaces for the same action:

```text
REST:
  POST /invoices/invoice_a7/approve

GraphQL:
  mutation { approveInvoice(id: "invoice_a7") { id status } }

gRPC:
  InvoiceService.ApproveInvoice({ id: "invoice_a7" })

Internal command:
  invoiceCommands.approve(...)

Legacy:
  POST /v1/invoice/approve?id=invoice_a7
```

Hiding a button in the web UI or attaching middleware only to REST v2 **leaves the remaining paths unprotected**.

### When Supporting Multiple Surfaces

1. Every entry point maps to the exact `invoice:approve` action.
2. Never let GraphQL resolvers pass raw `input` straight to the ORM bypassing policy.
3. gRPC/service-to-service verifies workload identity, original/on-behalf-of actor, and tenant scope.
4. Business commands enforce guards so non-HTTP callers still cannot write unlawfully.
5. API v1, route aliases, internal endpoints, maintenance/admin paths, and event consumers follow the same semantics or are safely disabled/removed.
6. Test across surfaces using low-privilege roles and different tenants, not only admin accounts.

A route "hidden from the menu" or absent from OpenAPI docs **still needs policy enforcement** as long as it remains deployed.

## 20. Jobs, Events, and Workers: Do Not Check Only on Click

Suppose the **Export invoice** button triggers:

```text
POST /invoices/invoice_a7/exports -> returns 202 + jobId
worker executes -> generates CSV/PDF
GET /exports/:jobId/download -> retrieves file
```

At least **three stages** need protection:

- **Enqueue:** does the actor hold `invoice:export` on that exact invoice/tenant and exportable fields?
- **Execute:** does the worker hold the right workload scope and are the actor's/capability's permissions still valid per policy? Job payloads must never self-escalate.
- **Download:** may the caller inspect job status and download this output? Job IDs are not universal credentials.

An API returning `403` after pushing a message onto a queue is an **unauthorized side effect**. A worker using a cross-tenant service credential for a viewer's request without verifying the actor poses a **confused deputy** risk.

If policy permits creating a time-limited capability at enqueue, explicitly bind action/resource/tenant/audience/expiry/revocation. `202 Accepted` does not grant perpetual data rights.

## 21. Responses, Caches, and Mutable Authorization Decisions

The UI might have received `canApprove=true`, yet:

- The approver lost membership, role, or limit.
- The invoice was approved/cancelled in another session.
- The resource moved tenants, changed owner/ACL, or changed classification.
- Policy version upgraded or added an explicit deny.
- Session expired or MFA no longer satisfies freshness.
- Decision cache still holds an old `Permit`.

The server needs matching freshness/revision controls. Authorization caches should key on **principal + action + resource + real tenant + policy version + membership/grant revision + context/expiry**; when instant revocation is required, long TTLs are insufficient.

### Response Cache vs. Decision Cache

Even when DB checks are right, a private content response can be served from a cache/CDN **bypassing the PEP**. Ensure routes are authorized before serving cached private data, scope cache keys properly, configure invalidation/`Cache-Control`, and test user A → user B sequences.

### Protecting `304`, `HEAD`, and File Streams

Never let clients learn existence, size, ETag, or content of private resources via alternate request types bypassing permissions. `GET`, `HEAD`, conditional requests, and presigned downloads must enforce matching read policies.

## 22. HTTP Status Codes and Auditing Denied Operations

An API needs a clear error contract:

| Scenario | Common Response | What Must Be Guaranteed |
| --- | --- | --- |
| Unauthenticated | `401 UNAUTHENTICATED` | No permissions granted / no mutation |
| Authenticated but lacks permission | `403 FORBIDDEN` | No mutation/queue/event |
| Private object whose existence should be hidden | `404 NOT_FOUND` | No resource details leaked |
| Body violates contract | `400`/`422` | No sensitive fields assigned |
| Workflow/version changed | `409`/`412` | No commit on stale state |
| PDP/PIP unavailable | `503 AUTHORIZATION_UNAVAILABLE` or equivalent safe error | **Never default to Permit** |

Never return `403` and let the handler continue into the data-write branch. Use properly handled returns/throws in control flow and verify via integration tests.

### Auditing a Denied Decision

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_711",
  "actorId": "user_minh",
  "action": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "resourceTenantId": "org_a",
  "decisionEffect": "Deny",
  "decisionReason": "WRONG_TENANT_OR_ROLE",
  "policyVersion": "invoice-policy-v8",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Log tenant/resource/fields per audit policy; **never log tokens, secrets, invoice contents, or unnecessary personal data**. Actor must come from server authentication; never use client-supplied `approvedBy` for attribution.

**Audit decision ≠ business outcome.** A `Permit` decision can still roll back on conflict. Business event `INVOICE_APPROVED` should carry `COMMITTED` only after transaction commit, typically using a transactional outbox and idempotent consumers to preserve evidence.

## 23. Test Fixtures: Positive and Negative Controls

To test "not relying on hidden UI buttons," **bypass the UI and call the server directly using real fixture identities**. Run these in an authorized environment with synthetic data.

Seed:

| Principal | Tenant/Role | Fixture Invoice | Expected |
| --- | --- | --- | --- |
| Alice | editor@org_a, creator of `invoice_a7` | `invoice_a7` submitted | Cannot self-approve |
| Bob | finance_approver@org_a, sufficient limit/MFA | `invoice_a7` submitted | Positive: can approve |
| Minh | viewer@org_a | `invoice_a7` submitted | Negative: blocked |
| Lan | finance_approver@org_b | `invoice_a7` tenant A | Negative: cannot cross tenants |
| Huy | finance_approver@org_a, low limit | `invoice_a7` | Negative: exceeds limit |
| Bob post-revoke | No longer approve@A | `invoice_a8` submitted | Negative: cached UI does not help |
| Anonymous | Unauthenticated | `invoice_a7` | 401 |

Positive controls prevent a subtle testing bug: if an endpoint always returns `404` because fixtures are broken, every negative test passes falsely without proving authorization works.

### Beyond Response Codes, Measure Side Effects

Before and after negative requests, verify:

- `invoice.status`, `approvedBy`, `version`, and related fields are **unchanged**.
- No `invoice.approved` event/outbox entry or queue message is emitted.
- No unauthorized emails, webhooks, notifications, or export files are created.
- No ACLs/grants, quotas, or job states are modified.
- No content, sensitive fields, or other-tenant counts/metadata leak in responses.
- Audit records `Deny + NOT_EXECUTED` or matching authorization error, **never falsely logging COMMITTED**.

## 24. TypeScript Integration Test Examples

Examples below use **test-runner pseudocode**; `api`, `testDb`, `testOutbox`, and `fixture` are implemented by the project. Never substitute an admin token for the caller's identity on requests.

```ts
test("viewer cannot approve by calling API without a button", async () => {
  const before = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  const outboxBefore = await testOutbox.countEvents(
    "org_a", "invoice_a7", "invoice.approved"
  );

  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "minh_viewer_org_a" }
  );

  expect([403, 404]).toContain(response.status);
  const after = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  expect(after).toEqual(before);
  expect(await testOutbox.countEvents(
    "org_a", "invoice_a7", "invoice.approved"
  )).toBe(outboxBefore);
});

test("approver role in org_b cannot approve org_a invoice", async () => {
  const before = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "lan_approver_org_b" }
  );
  expect([403, 404]).toContain(response.status);
  expect(await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  )).toEqual(before);
});

test("authorized approver can approve submitted invoice", async () => {
  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "bob_approver_org_a" }
  );
  expect(response.status).toBe(200);
  const after = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  expect(after.status).toBe("approved");
  expect(after.approvedBy).toBe("user_bob");
});
```

**Isolate fixtures/transactions across tests**: Bob's successful approval transitions the invoice out of `submitted`. If tests depend on ordering, negative tests might fail due to `WRONG_STATE` rather than `WRONG_TENANT_OR_ROLE`, giving false confidence in tenant/role checks. Use independent factory seeds, isolation/rollbacks, or state resets before each test.

### Checking Deny Reasons When an Internal Audit Test Channel Exists

Public responses may hide reasons to protect resources, while internal tests can safely read audit records:

```ts
const decision = await testAudit.findByRequestId(response.requestId);
expect(decision.decisionEffect).toBe("Deny");
expect(decision.decisionReason).toBe("WRONG_TENANT_OR_ROLE");
expect(decision.enforcementOutcome).toBe("NOT_EXECUTED");
```

Never require public APIs to disclose `WRONG_TENANT_OR_ROLE`, tenant IDs, or ACLs if doing so helps callers enumerate resources or personnel. Audit tests use dedicated fixture privileges unexposed to regular callers.

## 25. UI-Independent Test Matrix

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Viewer sees no button yet POSTs `/approve` directly | Deny, DB unchanged |
| 2 | Viewer edits CSS to reveal button | Server still Denies |
| 3 | Viewer removes `disabled` and clicks | Server still Denies |
| 4 | Viewer calls API via CLI/another client | Server still Denies |
| 5 | Viewer navigates to unlinked admin route | Server blocks unauthorized function |
| 6 | Unauthenticated user calls approve | 401, no side effect |
| 7 | Valid approver approves matching tenant A invoice | Positive: valid commit |
| 8 | Valid approver on already-approved invoice | Not approved a second time |
| 9 | Creator with editor role calls approve | No self-approval per SoD |
| 10 | Approver exceeds limit | Denied per ABAC |
| 11 | Approver lacks fresh MFA | Denied per context |
| 12 | `org_b` approver calls `invoice_a7` in `org_a` | Denied cross-tenant |
| 13 | Multi-tenant actor, admin in A/viewer in B, acts in B | Cannot use A admin rights in B |
| 14 | Role revoked after UI rendered button | Server Denies per current permissions |
| 15 | Owner changes before click | Server evaluates current object/owner |
| 16 | Sends `canApprove:true` in body | Ignored/rejected, grants no permission |
| 17 | Sends `isAdmin:true`/`role:approver` in body | No privilege escalation |
| 18 | Sends `approvedBy:"user_bob"` in body | Cannot impersonate approver |
| 19 | Sends forged `tenantId` in query/header | Cannot alter real tenant/resource scope |
| 20 | Path `org_a` while invoice actually belongs to `org_b` | Does not operate on B |
| 21 | Swaps `invoiceId` to another same-tenant object | Checks separate object/state/ACL |
| 22 | Sends `PATCH` changing status to approved | Mass assignment cannot bypass approve |
| 23 | Uses `PUT`/`DELETE` different method on same URL | Accurate per-method action mapping |
| 24 | Legacy REST v1/alias route still deployed | No policy bypass |
| 25 | GraphQL `approveInvoice` on invoice B | Same tenant/object/action checks |
| 26 | gRPC `ApproveInvoice` with only workload identity | Never substitutes technical rights for caller |
| 27 | Export job enqueued by viewer | No unauthorized queue/job created |
| 28 | Worker runs after role was revoked | Revalidates/guards per policy |
| 29 | User guesses job ID from another tenant | Cannot view/download output |
| 30 | `GET` list/search/count includes unauthorized invoices | No unauthorized items or metadata leaked |
| 31 | API returns full invoice entity after approve | DTO/field permissions leak no restricted data |
| 32 | File download, thumbnail, `HEAD`/`Range` | No read-permission bypass |
| 33 | Private response cached then requested by another user | Never served to wrong principal/tenant |
| 34 | PDP returns `Deny` | PEP does not execute |
| 35 | PDP returns `NotApplicable` | Never defaults to Permit |
| 36 | PIP timeout/`Indeterminate` | Does not execute, safe error |
| 37 | Server returns 403 yet DB became approved | Test FAILS: unauthorized side effect |
| 38 | Server returns 403 yet outbox/event was created | Test FAILS |
| 39 | Permission revoked between check and commit | Transaction/guard prevents unauthorized write |
| 40 | Invoice approved by concurrent requests | No double commit / no workflow bypass |
| 41 | GraphQL nested object reads/edits restricted field | Field-level checks remain active |
| 42 | RLS connection pool switches from tenant B to A | No tenant context leak |
| 43 | Route has CORS/CSRF yet lacks PEP | Test detects missing authorization |
| 44 | Capabilities API discloses invoice B | No unauthorized object metadata leaked |
| 45 | Audit records `Permit` while DB rolls back | Never records false `COMMITTED` business outcome |
| 46 | Actor tries to read another tenant's audit/grants | Tenant-scoped audit access control |
| 47 | New admin endpoint added without UI | CI detects missing policy/tests |
| 48 | Body contains unknown field `ownerId`/`status` | Rejected/stripped per contract; no unauthorized write |

### At Which Levels Should Tests Run?

- **Policy unit tests:** test every branch of subject–action–resource–context.
- **API + DB integration tests:** call endpoints directly using low-privilege principals; compare DB/outbox before and after.
- **Cross-surface tests:** REST, GraphQL, gRPC, workers, file downloads, and aliases.
- **Regression/CI:** whenever adding routes or changing DTOs/roles/policies, include both positive and negative cases.
- **Concurrency tests:** permissions/roles or invoice state changing between evaluation and commit.

Never wait for penetration testing to discover hidden-button bugs: most can be caught early by API integration tests in CI.

## 26. Common Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| `if (!isAdmin) hideButton()` as sole control | Client cannot block requests | Server PEP per action |
| API runs only `requireAuthenticated` | Logged in does not imply allowed to approve | Check function + object |
| Global role `includes("admin")` | Ignores tenant/scope | Membership in real tenant |
| UI sends `canApprove` for server to trust | Client data is forgeable | Server decides |
| Controller applies `req.body` onto entity | Mass assignment | DTO allowlist |
| Checking permissions after `repository.save` | Side effect precedes Deny | PEP before commit, transactions |
| Single `canRead` check reused for approve/delete | Action confusion | Explicit action mapping |
| Middleware wraps only v2 routes | v1/worker paths bypass | Share enforcement in service |
| GraphQL resolver assumes schema suffices | Schema does not check actor/tenant | Resolver/domain PEP |
| Caching `Permit` without grant revision | Revocations fail to take effect | Invalidation/consistency |
| Reading invoice after authorizing a different ID | TOCTOU/resource swap | Bind exact resource/tenant/version |
| Admin service account runs all jobs | Confused deputy | Workload + actor scope/capability |
| Testing only status 403 | May still write/enqueue wrongly | Assert DB + outbox + side effects |
| Hidden endpoint omitted from docs | Not security | Inventory and route policy |
| All PDP errors become `false`/`403` then retry allows | Silent fail-open | Fail closed end-to-end, clear error semantics |
| Logging full body of Denied requests | Leaks tokens/PII/secrets | Minimal auditing, log access control |

## 27. Case Exercises with Solutions

### Case A — Hidden Button

Minh is a viewer, so the UI does not render the Approve button. Minh directly sends `POST /invoices/invoice_a7/approve` with a valid session; the backend checks only `req.user != null` and approves. What is the bug?

**Answer:** Broken Function Level Authorization and potentially Object-Level Authorization. The UI cannot stop direct API requests. The server must enforce `invoice:approve`, tenant, object, state, and related policies before side effects.

### Case B — Button Shown, Permission Revoked

Bob opens the page at 09:00 and the Approve button appears. At 09:01, an admin revokes Bob's role. At 09:02, Bob clicks Approve. What is the right response?

**Answer:** Never rely on stale button state. The server checks current permissions and rejects because the role is no longer valid; the UI refreshes capabilities after the error. If policy promises immediate revocation, caches/guards must provide corresponding freshness.

### Case C — Right Role, Wrong Tenant

Lan holds `finance_approver@org_b` and sends a `POST` to approve an `org_a` invoice while declaring `tenantId=org_b` in the body. May the server approve?

**Answer:** No. The invoice's tenant must be loaded from trusted sources. A role in B has no effect on an A invoice. Headers/body are unauthoritative parameters.

### Case D — Has Edit Permission, Not Approval Permission

Alice is the invoice owner/creator and can edit the description. Alice sends `PATCH {"status":"approved"}` because the Approve button was hidden. Why must this be blocked even though Alice can update the invoice?

**Answer:** Field write permissions and actions differ. `status`/`approvedBy` are server-controlled workflow fields; update DTOs must reject them. Approval requires dedicated policy and SoD.

### Case E — API Returns Deny After Emitting Event

The controller sends `invoice.approved` to the queue, then the PDP returns Deny and the API returns `403`. Is the system secure?

**Answer:** No. An unauthorized side effect occurred before enforcement. Permissions must be decided before publishing, paired with transactions/outboxes/guards where needed, and tests must verify events/DB after Deny.

### Case F — GraphQL Does Not Use Buttons

The web UI was fixed to show Approve only for the right role. The GraphQL `approveInvoice` mutation still calls the ORM directly without checking policy. Is the vulnerability fixed?

**Answer:** No. Every path executing the action must enforce equivalently, ideally via a command/domain service with consistent authorization. The UI is just one client.

### Case G — CORS and CSRF

A developer claims the endpoint allows only valid origins and requires a CSRF token, so viewers cannot send approve requests. Is that reasoning valid?

**Answer:** No. CORS/CSRF defend against different attack classes and do not replace permissions. An authenticated viewer can issue valid requests from the same origin or another client; the server still must check action/object/tenant.

### Case H — Checking After Load and Race Conditions

The PDP returns Permit for Bob while the invoice is `submitted`. Before commit, another request moves the invoice to `rejected`. The handler still approves via `UPDATE WHERE id=?`. What must be fixed?

**Answer:** Use transactions or optimistic concurrency with `WHERE tenant_id=? AND status='submitted' AND version=?`, plus guards on related permission data. Never treat a `Permit` from a stale snapshot as immutable proof.

## 28. Implementation Checklist

- [ ] Is the UI hiding/disabling actions strictly for UX, **not** as the final decision?
- [ ] Does every API operation map to a fixed action, never trusting client-sent `action`/`role`/`isAdmin`?
- [ ] Does the PEP check permissions **before** accessing sensitive data or causing side effects?
- [ ] Is the subject authenticated, and are permissions evaluated using **roles/grants in the resource's real tenant**?
- [ ] Are object ID, owner, tenant, parent relationship, and state loaded from trusted server sources?
- [ ] Does policy evaluate RBAC/ABAC, owner/ACL, field-level rules, limits, MFA, and SoD where required?
- [ ] Are `read`, `update`, `approve`, `delete`, `export`, and `share` kept distinct rather than conflated?
- [ ] Does the DTO allowlist stop clients from writing `status`, `approvedBy`, `tenantId`, or roles via general endpoints?
- [ ] Are protections enforced beyond web buttons: REST, GraphQL, RPC, workers, legacy, and internal commands?
- [ ] Are broad-privilege service accounts prevented from silently acting as callers' business permissions?
- [ ] Are `Deny`, `NotApplicable`, `Indeterminate`, and PIP failures prevented from turning into `Permit`?
- [ ] Do transactions/versions/guards mitigate TOCTOU between check and commit?
- [ ] Do capability/decision/response caches have proper scope, expiry, and invalidation?
- [ ] Do `401`/`403`/`404`/`503` reflect accurate semantics without disclosing out-of-scope objects?
- [ ] Do audits record actor/action/resource/tenant/decision and **real execution outcome**, without logging secrets?
- [ ] Do negative tests call APIs directly as viewers, cross-tenant roles, alternate IDs, forged bodies, ignoring the UI?
- [ ] On Deny, do tests assert **DB unchanged, zero unauthorized events/jobs/files/webhooks/notifications**?
- [ ] Are positive controls, concurrent revocations, and cross-surface regressions run in CI?

## 29. Conclusion

**Do not rely on hidden UI buttons** is a foundational principle of **server-side authorization enforcement**: the client can make features harder to see or easier to use, yet **cannot decide who is permitted to do what**. A business operation is secure only when the server authenticates the principal, determines the **real action**, loads the **real resource/tenant**, evaluates current roles/ACLs/ABAC/fields/context, handles `Deny`/errors **fail closed**, and only then executes a guarded, audited business operation.

Hiding the Approve button prevents user confusion; **checking `invoice:approve` on the server** stops viewers, wrong-tenant roles, crafted requests, GraphQL mutations, and job workers from acting without authorization. Combining reusable policies across every entry point, DTO allowlists, TOCTOU-safe transactions, direct API testing, and no-side-effect verification realizes **least privilege**, **deny by default**, and **object-level/tenant-level authorization** across the entire system.
