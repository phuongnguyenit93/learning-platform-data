# Execute action — Executing an action after an authorization decision

## Learning objectives

After this lesson, learners will be able to:

1. Explain the **execute action** in authorization: from requesting an operation, evaluating permissions, to executing it and recording the outcome.
2. Distinguish **permission to request an action**, a **Permit decision**, and **an action that executed successfully**.
3. Design server-side enforcement points for each **subject – action – resource – context**, combining RBAC, ABAC, object-level permissions, and tenant boundaries.
4. Prevent privilege bypass via command parameters, concurrent state changes, bulk execution, background tasks, and actions with side effects.
5. Build audits and tests verifying **zero unauthorized side effects** when the final decision is not Permit.

## 1. What does “Execute action” mean in authorization?

In an information system, an **action** is the operation a subject wants to perform on a resource: read, edit, delete, approve, transfer ownership, refund, download a file, or start a background task. **Execute action** is the phase where the system **carries out the requested operation** after satisfying allow conditions and relevant business rules.

Example in a multi-tenant invoicing system:

- **Subject:** An, a member with the `finance_approver` role in tenant `T-A`.
- **Action:** `invoice.approve`.
- **Resource:** invoice `INV-104`, belonging to tenant `T-A`, amount 8,000,000 VND.
- **Context:** invoice is `pending`, An is not the creator, An's approval limit is high enough, and the session satisfies step-up authentication requirements.

If the policy is satisfied, the system can return **Permit** for the approval request. Only then does the server execute the command transitioning the invoice to `approved`, record the approver, and emit the corresponding business event.

**A Permit does not mean the action executed successfully.** The command can still fail due to version conflicts, changed data, additional business rules, or infrastructure errors. Conversely, an API returning HTTP 200 is not sufficient proof that permissions were checked accurately.

### Three phases to distinguish

| Phase | Question | Illustrative outcome |
| --- | --- | --- |
| **Receive request** | Who is requesting to perform which operation on which resource? | An sends `POST /invoices/INV-104/approve` |
| **Evaluate permission** | Does the policy allow An to approve this invoice, right now, in this context? | `Permit` or `Deny` |
| **Execute action** | Can data be modified and side effects completed within the permitted scope? | Invoice is approved, audit and outbox are written; or rejected/conflict |

**Authentication** proves the caller is An; **authorization** determines whether An is allowed to do this; **execution** carries out the permitted business operation. All three must agree on the same trusted identity and resource.

## 2. Defining actions aligned with business semantics

An action is a **business intent** that needs authorization, not necessarily identical to an HTTP method name or an SQL statement. For example, both `invoice.approve` and `invoice.reject` may use HTTP `POST` yet carry different meanings and conditions; `PATCH /invoices/:id` may be permitted to edit descriptions while forbidden from changing approval status.

| Action | Possible authorization conditions | Effect after execution |
| --- | --- | --- |
| `document.read` | Allowed to read the specific document in the tenant | Returns permitted data fields |
| `document.update` | Active editor, owner, document `draft` | Modifies permitted content |
| `invoice.approve` | Suitable approver, within limit, no self-approval | Transitions `pending → approved` |
| `invoice.reject` | Authorized to reject in workflow | Transitions `pending → rejected`, saves reason |
| `membership.grant` | Member administration permission in right tenant | Creates permission grant for another subject |
| `report.export` | Access to target dataset and export permission | Creates job/exports file within allowed scope |
| `attachment.download` | Permission to download the specific file | Sends file or issues scoped download URL |

Use **stable, semantically clear action identifiers** in policies, handlers, audits, and tests. UI button labels like “Approve”, URLs, or HTTP methods are only transport vehicles; **the server must map the route or command to the canonical action itself**, instead of letting the client assign a permissive permission name.

Example:

~~~text
POST /api/invoices/INV-104/approve
    -> action = invoice.approve

PATCH /api/invoices/INV-104
    -> action = invoice.updateDraft
    -> only allow modifying permitted fields
~~~

Do not use a broad `invoice.manage` permission for everything if approving, editing, deleting, and refunding carry different risks. Sensitive actions such as granting permissions or transferring ownership must have dedicated policies and execution points.

## 3. Path from request to executed action

Commonly used concepts:

- **PEP (Policy Enforcement Point):** the server component that intercepts requests and **enforces decisions** (blocking or allowing execution to proceed).
- **PDP (Policy Decision Point):** the component that evaluates policies to produce a result.
- **PIP (Policy Information Point):** supplies required attributes such as tenant, role, owner, status, and limits.
- **PAP (Policy Administration Point):** where policies are managed and versioned.

~~~mermaid
flowchart TD
    A["Client requests execute action"] --> B["Authenticate actor"]
    B --> C["Map route/command to canonical action"]
    C --> D["Resolve resource on server, load trusted context"]
    D --> E["PDP: evaluate subject/action/resource/context permissions"]
    E --> F{"Final decision = Permit?"}
    F -->|No or error| G["Do not execute; record denial"]
    F -->|Yes| H["Validate operation data and business conditions"]
    H --> I{"Resource still in valid state/version?"}
    I -->|No| J["Deny or conflict; create no side effects"]
    I -->|Yes| K["Execute with constraints, transaction if needed"]
    K --> L["Write audit, outbox, return result"]
~~~

**Execute only when there is an explicit final Permit.** Results such as `Deny`, `NotApplicable`, `Indeterminate`, timeouts, or policy-loading errors must never turn into allow. A policy engine may combine multiple policies; the PEP must consume the **combined decision**, not take a single Permit and ignore another forbidding rule.

If a Permit comes with mandatory **obligations** such as restricting returned fields, additional authentication, or required audit logging, the PEP must fulfill them properly before returning data or creating corresponding side effects. Failing to satisfy mandatory obligations means the action is not eligible to execute.

## 4. Four dimensions of permission when executing an action

### 4.1. Subject: who is actually requesting?

Identity must come from a server-verified session/token. Check relevant attributes at decision time: roles, active membership, groups, delegated grants, and step-up authentication conditions.

For example, An's `finance_approver` role in tenant `T-A` does not allow An to approve invoices in `T-B`. If An is using an **impersonation** or **delegation** session, preserve both the **real actor** and the **effective subject** along with session restrictions; never use a client-sent `userId` field to spoof identity.

### 4.2. Action: what change is requested?

Editing an invoice description and approving an invoice are two distinct operations. A standard update API must not accept `status: "approved"` to bypass `invoice.approve`.

For an action with multiple parameters, **each parameter affecting authorization** may need checking. For example:

- `payment.refund`: refund amount must be within limit and match the transaction.
- `membership.grant`: granted role must not exceed the grantor's delegation scope.
- `document.share`: recipient and share level must comply with tenant and policy.
- `invoice.approve`: limits and no-self-approval rules must rely on trusted data.

### 4.3. Resource: which object is being acted upon?

The server must resolve the resource by real ID, verifying **owner/tenant/parent–child relationships** and sensitive attributes. Knowing an ID or holding a functional role is insufficient to operate on objects belonging to another user or tenant.

When an action affects a **collection of resources** (bulk update, export, multi-invoice approval), the policy must determine validity **across the entire set** or have explicit partial-allow rules. Never check only the first item and execute across all of them.

### 4.4. Context: what are the conditions at execution time?

Context may include resource status, data version, timestamp, limits, request channel, step-up authentication, tenant health, and multi-level approvals. These attributes can change within milliseconds between authorization evaluation and data write, requiring appropriate execution mechanisms.

Example decision table for `invoice.approve`:

| Condition | Valid value | If not met |
| --- | --- | --- |
| Actor authenticated | Yes | Must not execute |
| Membership | `active` in invoice's tenant | Deny |
| Role | Has `finance_approver` in tenant | Deny |
| *Separation of duties* | Actor is not the creator | Deny |
| Limit | Actor's limit covers invoice amount | Deny |
| Status | `pending` | Cannot re-approve |
| Step-up | Meets policy requirement for action | Deny |
| Resource version | No unexpected modification | Conflict or re-evaluate |

This is an illustrative business policy; real applications may require multi-tier sign-off workflows, alternate signers, per-currency limits, and other governance rules.

## 5. Server-side control: Permit first, then execute

The TypeScript example below describes an invoice approval policy. Attributes of the actor, membership, invoice, and context must be **verified by the server or loaded from a trusted data store**.

~~~ts
type Subject = { id: string; authenticated: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  approvalLimitMinorUnits: number;
};
type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  amountMinorUnits: number;
  status: "draft" | "pending" | "approved" | "rejected";
  version: number;
};
type Context = { stepUpVerified: boolean };
type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

function authorizeInvoiceApprove(
  subject: Subject,
  membership: Membership | null,
  invoice: Invoice,
  context: Context
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!subject.authenticated) return deny("NOT_AUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== invoice.tenantId) {
    return deny("INVALID_MEMBERSHIP");
  }
  if (!membership.roles.includes("finance_approver")) {
    return deny("MISSING_APPROVER_ROLE");
  }
  if (invoice.createdBy === subject.id) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (invoice.status !== "pending") {
    return deny("INVALID_INVOICE_STATUS");
  }
  if (invoice.amountMinorUnits > membership.approvalLimitMinorUnits) {
    return deny("AMOUNT_EXCEEDS_LIMIT");
  }
  if (!context.stepUpVerified) {
    return deny("STEP_UP_REQUIRED");
  }
  return { effect: "Permit", policyId: "invoice.approve.v1" };
}
~~~

`amountMinorUnits` represents money in the **smallest currency unit per application convention**, avoiding arbitrary floating-point numbers for currency comparisons. In multi-currency systems, limits must be applied per exact currency or via controlled conversion rules; directly comparing amounts in different currencies is wrong.

This function **evaluates permission**; it does not update data. A `Permit` result alone does not guarantee the invoice is still `pending` when the SQL command actually runs.

### Handler and transaction

The handler example below illustrates locking the record inside a transaction, evaluating policy, and binding audit/outbox writes to the state change. Functions like `requireAuthenticatedSubject`, `parseApproveCommand`, `trustedStepUpContext`, `db.transaction`, and response helpers are illustrative components to be implemented per real system.

~~~ts
async function approveInvoice(request: Request, invoiceId: string) {
  const actor = await requireAuthenticatedSubject(request);
  const command = await parseApproveCommand(request);
  const context = await trustedStepUpContext(request, actor);

  const outcome = await db.transaction(async (tx) => {
    // Lock the invoice record until the transaction ends.
    const invoice = await tx.findInvoiceForUpdate(invoiceId);
    if (!invoice) return { kind: "notFound" } as const;

    // Load trusted membership inside the same transaction.
    // If concurrent permission revocation must be guaranteed, use locking/consistency
    // mechanisms aligned with how the system modifies memberships.
    const membership = await tx.findMembershipForUpdate(
      actor.id, invoice.tenantId
    );

    const decision = authorizeInvoiceApprove(
      { id: actor.id, authenticated: true },
      membership,
      invoice,
      context
    );
    if (decision.effect !== "Permit") {
      await tx.recordAuthzDecision(actor.id, invoice.id, decision);
      return { kind: "denied" } as const;
    }

    // Client-sent version only detects version conflicts,
    // and cannot replace authorization conditions on the real resource.
    if (invoice.version !== command.expectedVersion) {
      return { kind: "conflict" } as const;
    }

    const changed = await tx.approveInvoiceIfPending({
      invoiceId: invoice.id,
      tenantId: invoice.tenantId,
      expectedVersion: invoice.version,
      approvedBy: actor.id
    });
    if (!changed) return { kind: "conflict" } as const;

    await tx.recordAuthzDecision(actor.id, invoice.id, decision);
    await tx.recordApprovalAudit(actor.id, invoice.id);
    await tx.insertOutboxEvent({
      type: "invoice.approved",
      invoiceId: invoice.id,
      tenantId: invoice.tenantId
    });
    return { kind: "approved", invoiceId: invoice.id } as const;
  });

  if (outcome.kind === "notFound") return notFound();
  if (outcome.kind === "denied") return forbidden();
  if (outcome.kind === "conflict") return conflict();
  return ok({ id: outcome.invoiceId, status: "approved" });
}
~~~

Notable points:

1. **Fixed canonical action:** the handler only invokes the `invoice.approve` policy; it never takes the action from the client-sent body.
2. **Canonical resource:** the invoice and tenant are resolved on the server; role and limit are loaded via the corresponding membership.
3. **Permissions enforced at write time:** the transaction holds the invoice and membership records under an appropriate locking model during evaluation and execution.
4. **Conditional update:** the write operation still verifies tenant, version, and `pending`, avoiding unconditional updates.
5. **Durable side effects:** business audit and outbox are written in the same transaction so external consumers perform post-processing after commit.

If a policy attribute lives in a service outside the database, a local transaction cannot lock that attribute. Effective time, permission versions, consistency levels, and revocation handling must be clearly specified; do not claim a single DB transaction resolves every concurrent change.

### Conditional SQL update

~~~sql
UPDATE invoices
SET status = 'approved',
    approved_by = :authenticated_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
  AND created_by <> :authenticated_actor_id
RETURNING id, tenant_id, status, version;
~~~

This query example adds an important invariant check, yet **still requires checking role/membership/limits and step-up** beforehand within the same consistent workflow. An isolated SQL statement cannot serve as the entirety of authorization. If `RETURNING` returns no rows, the server must return an unsuccessful result and not emit an “approved” event.

## 6. Maintaining strict boundaries for actions and parameters

### 6.1. Preventing mass assignment and action switching via body

Suppose the `editor` role is allowed to update `invoice.note`, yet the following API allows updating any field:

~~~ts
// Wrong: checks permission to edit notes but assigns all client attributes.
if (canEditInvoiceNote(actor, invoice)) {
  await repository.updateInvoice(invoice.id, requestBody);
}
~~~

A client can add `status: "approved"`, `approvedBy`, `tenantId`, or `ownerId` to turn note-editing permission into approval/ownership transfer permission. **This is a property-level authorization bug** (*Broken Object Property Level Authorization*, often paired with mass assignment).

Solution: a dedicated input schema and **field allowlist** per action; sensitive fields must only be modified through specialized business operations after evaluating the corresponding policy.

~~~ts
const allowedChanges = validateInvoiceNoteUpdate(requestBody);
// Function returns only { note } with validated type and bounds.
await repository.updateInvoiceNote(invoice.id, allowedChanges.note);
~~~

### 6.2. Actions on child resources

`document.read` does not necessarily allow `attachment.download`; `project.update` does not necessarily allow changing member permissions in the project. When executing an action on a child resource, the server must verify the **actual relationship between child and parent resources**, owner/tenant at every required level, and the policy for the exact action. Changing `attachmentId` in the URL must not grant unauthorized access just because the parent document is readable.

### 6.3. Executing across multiple resources simultaneously

For example, `POST /invoices/bulk-approve` receives 100 invoice IDs. Two models are valid when clearly designed:

- **All-or-nothing:** execute only when the caller is authorized to approve **all** resources and all are in a valid state; any invalid element rejects the transaction/batch.
- **Partial success:** evaluate each invoice individually, process only eligible invoices; return clear results separating successes, denials, and conflicts without leaking data about unreadable objects.

Do not infer permissions from the first ID or check only the request's tenant and then update invoices belonging to other tenants. When executing across multiple objects, consistently manage lock ordering, transactions, batch limits, and separate audit logs for each significant outcome.

## 7. TOCTOU, state, and business correctness

**Time-of-check/time-of-use (TOCTOU)** occurs when a condition holds at check time but changes before the action actually runs.

Example:

~~~text
10:00:00.010 - Invoice INV-104 is pending, An has approver role.
10:00:00.020 - Server A evaluates Permit.
10:00:00.030 - Server B rejects the invoice or revokes An's permission.
10:00:00.040 - Server A writes status = approved without re-checking.
~~~

This can lead to invalid state transitions or execution after revocation. Mitigations depend on architecture:

| Risk | Suitable mechanism |
| --- | --- |
| Invoice state changes during approval | Row lock or `UPDATE ... WHERE status='pending'` |
| Two concurrent approval commands | Version check/compare-and-swap, transaction, and single-transition guard |
| Owner or tenant changes | Resolve fresh data, bind owner/tenant conditions to the write operation |
| Role/membership revoked | Read from trusted source, appropriate lock/version/re-evaluation |
| One action updates multiple tables | Transaction ensures atomic changes within the same database |
| Calling payment gateway or external service | Intermediate states, idempotency, outbox/saga, and explicit error handling |

**Authorization and business invariants are related but not identical.** Someone permitted to approve invoices still cannot approve a cancelled invoice. Do not represent every business error as “unauthorized”; responses and audits can distinguish `Deny`, `Conflict`, or `Validation error` for accurate operations, within limits that do not disclose sensitive information.

## 8. Actions with external side effects

An action may trigger emails, financial transactions, webhooks, export jobs, or updates to other systems. These side effects must be designed alongside authorization boundaries.

### 8.1. Never execute side effects before Permit

~~~text
Wrong:
  Send email/refund/change status
  -> Check permission
  -> Discover Deny, but side effects already happened

Right:
  Authenticate -> Resolve resource -> Authorization decision
  -> Check invariants -> Write state and outbox
  -> Commit -> Consumer executes side effects in a controlled manner
~~~

Do not place an irreversible operation before the authorization step. In distributed systems, sending emails/webhooks directly *inside* a DB transaction can cause state drift if the transaction rolls back after the email was sent. **Transactional outbox** is one way to record events in the same transaction and deliver them afterward, though consumers must be designed to handle duplicate deliveries.

### 8.2. Idempotency and retries

Clients may retry `POST /payments/:id/refund` due to timeouts. Without protection, an action could execute twice. For sensitive actions, design an **idempotency key** scoped correctly to actor/action/resource/tenant, unique constraints, or state records to detect duplicate requests. An idempotency key created by another user must never be usable to read their results without authorization.

On retry, establish clear rules regarding **current permissions**: having received a Permit once does not grant an indefinite license to re-execute an action, especially if permissions were revoked. Distinguish *returning the result of an already-completed operation* from *executing a new operation*.

### 8.3. Asynchronous tasks, background jobs, and service accounts

When a user requests `report.export`:

1. The API authenticates the requester and evaluates permission to create the export.
2. The allowed resource set, tenant, and scope are determined from trusted data; references to the subject and required policy/version are bound to the job.
3. A worker running under a service account **must not treat its database access privileges as the user's business permissions**.
4. When the job actually queries and exports data, the worker must obey the designed policy on permission validity, including re-evaluation if permissions are revoked.
5. When the user downloads the output, the API checks `export.download`, job ownership, tenant, and allowed scope; signed URLs, if used, must be issued only after a valid decision.

**Creating a job successfully** and **the job processing successfully** are two separate outcomes. The API should report statuses such as `queued`, `running`, `completed`, `failed`; audit logs record both the requester and the executing technical actor. For operations on a user's behalf, store both the original actor and the effective subject.

## 9. Executing actions across multiple entry points

A business operation may be triggered via REST, GraphQL mutation, gRPC, internal CLI, scheduled job, or message consumer. Protecting only one HTTP route while leaving other paths calling directly into repositories is insufficient.

Policy checks can be placed right in the shared **service/command handler**, with PEPs at each ingress to authenticate and validate requests. When an internal service calls another service, clarify whether the service has **its own permissions** or is **acting on behalf of a subject**, which scopes and tenants are propagated, and how identities are trusted across services.

**Never assume “being on the internal network” grants full permissions.** Service accounts or workers with broad technical access must have their actions and data scopes restricted by business rules.

### HTTP outcomes and information security

| Case | Common handling |
| --- | --- |
| No valid authentication evidence | `401 Unauthorized` per appropriate API mechanism |
| Authenticated but lacks permission | `403 Forbidden` or `404` if existence must be hidden |
| Resource does not exist or caller not allowed to know | `404 Not Found` per anti-disclosure strategy |
| Permitted but state/version unsuitable | `409 Conflict` or corresponding business error |
| Valid action, completed synchronously | `200 OK`, `204 No Content`, or `201 Created` depending on effect |
| Task accepted for asynchronous processing | `202 Accepted` with permission-controlled status tracking |

HTTP status codes only express the **API response**, not replace policy decision audits. If choosing `404` to hide resources, avoid leaking tenant, owner, or unauthorized object details via error messages or timing/metadata.

## 10. Policy management and execution auditing

Policies must be managed with versioning, approvers, and a review process. When adding a new action, update in parallel the **action catalog, PDP, PEP, role permissions, tests, and audit**. Adding `invoice.bulkApprove` while forgetting the check point on a new job can create an authorization bypass.

### What should audits record?

~~~json
{
  "event": "action.execution",
  "requestId": "req-b42",
  "actorId": "user-an",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-104",
  "tenantId": "T-A",
  "policyId": "invoice.approve.v1",
  "authorizationDecision": "Permit",
  "executionOutcome": "Succeeded",
  "previousStatus": "pending",
  "newStatus": "approved",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative. **Separate the decision from the execution outcome**:

- `Deny + NotExecuted`: blocked before side effects.
- `Permit + Succeeded`: action completed.
- `Permit + Conflict`: permitted, but state or version is no longer suitable.
- `Permit + Failed`: error occurred during processing; actual state of data/side effects must be determined.

Record the actor, effective subject when impersonation applies, action type, resource ID, tenant, policy/version, and reason code at an appropriate level. Never log access tokens, passwords, sensitive content, or full payment card details in audits. For high-impact actions, maintain a reconciliation plan for outbox and execution logs to verify whether side effects occurred.

## 11. Common vulnerabilities at the execution step

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Checking authentication only | Logged-in user performs any action | PDP/PEP verifies exact subject, action, resource, context |
| Checking role only, omitting resource | **BOLA/IDOR**: operating on others' objects | Resolve owner/tenant, check at object level |
| Trusting client-sent `tenantId`, `ownerId`, `role` | Cross-tenant access, privilege takeover | Load trusted data on the server |
| Using broad edit rights for approve/delete | Action-level escalation | Separate permissions per business action |
| Using `requestBody` for arbitrary updates | Mass assignment modifying status, role, owner | Property allowlists and dedicated commands |
| Calling external services before authorization | Action takes effect despite Deny | Check first; transactions/outbox for side effects |
| Skipping state checks at write time | TOCTOU and executing on invalid resource state | Locks/versions/conditional writes, transactions |
| Reusing a single Permit indefinitely | Continuing execution after permission changes | TTL, invalidation, or policy-driven re-evaluation |
| Bulk action checking only the first item | Modifying out-of-scope resources | Evaluate each resource or verify whole set first |
| Service-account job ignoring user scope | Exporting/writing wrong-tenant data | Preserve actor/scope, enforce in worker and at download |
| Non-idempotent retries | Duplicate transfers/refunds/processing | Scoped idempotency and unique constraints |
| Protecting only UI buttons | Direct API calls still execute unauthorized | Shared server-side enforcement |

## 12. Practice scenario

Suppose a system has the following policy:

- Users with an **active** `finance_approver` role in a tenant can approve `pending` invoices of that tenant if they are not the creator, have sufficient limit, and satisfy step-up auth.
- Users with `finance_viewer` may only view invoices within tenant scope, never approve.
- Action `invoice.updateNote` modifies only the `note` field and cannot change status.
- Once an invoice is `approved` or `rejected`, it cannot be approved again.
- Any request failing policy or missing evaluation facts is denied.

**Example data:**

| Invoice | Tenant | Creator | Amount | Status |
| --- | --- | --- | ---: | --- |
| `I-1` | `T-A` | Lan | 4,000,000 VND | pending |
| `I-2` | `T-A` | An | 1,000,000 VND | pending |
| `I-3` | `T-A` | Lan | 4,000,000 VND | approved |
| `I-4` | `T-B` | Hoa | 2,000,000 VND | pending |
| `I-5` | `T-A` | Lan | 20,000,000 VND | pending |

An has an active `finance_approver` role in `T-A`, limit 10,000,000 VND, with step-up verified; Binh only has an active `finance_viewer` role in `T-A`; Hoa is an approver in `T-B`.

| Request | Expected decision/outcome | Reason |
| --- | --- | --- |
| An approves `I-1` | **Permit; executes if version still matches** | Correct tenant, role, limit, no self-approval |
| An approves `I-2` | **Deny; does not execute** | Separation of duties: An is the creator |
| An approves `I-3` | **Deny; does not execute** | Invoice is no longer pending |
| An approves `I-4` | **Deny; does not execute** | Cross-tenant |
| An approves `I-5` | **Deny; does not execute** | Exceeds limit |
| Binh approves `I-1` | **Deny; does not execute** | Lacks approver role |
| An approves `I-1` with expired step-up | **Deny; does not execute** | Context condition not met |
| An edits `note` on `I-1` with proper permission | Executes **only** on note field | Cannot modify status/owner |
| An sends updateNote with `status=approved` | `status` field **is not updated** | No escalation from updateNote to approve |
| Two approvers simultaneously approve `I-1` | At most one transition `pending → approved` | Version/lock/conditional update |

### Reasoning questions

1. Why can't a Permit result for `invoice.updateNote` authorize executing `invoice.approve`?
2. If An gets a Permit to approve `I-1`, yet right before write another request rejects `I-1`, how should the server handle it?
3. If the export job creation API checks the tenant, yet the worker uses an admin account to export all invoices, which step failed?
4. If `403` is returned yet an “Invoice approved” notification email is still sent, which enforcement point failed?
5. If a refund request is retried three times due to connection loss, what mechanism prevents duplicate refunds?

**Comparison hints:**

1. Both actions have distinct semantics and policies; canonical action codes and parameter allowlists must be enforced.
2. Do not re-approve; conditional write checking status/version affects 0 rows or conflicts, emitting no approval event.
3. The worker dropped resource/subject scoping and used technical privileges instead of business permissions; data must be scoped and verified at processing/download time.
4. Side effects occurred before a final Permit or the workflow was not bound to the execution outcome.
5. Scoped idempotency key, durable transaction state, and unique constraints; also control permissions for any new execution.

### Testing checklist

Tests must inspect not just the response, but also **resource state, side effect count, and audits**:

1. **Valid Permit:** action produces expected changes and modifies only allowed fields.
2. **Deny:** no data written, no outbox emitted, no emails/refunds sent, no unauthorized jobs created.
3. **Cross-tenant/object-level:** changing IDs to resources of other tenants/users still does not execute.
4. **Role and context:** suspended membership, expired step-up, low limits, or wrong status are all blocked.
5. **Mass assignment:** `status`, `ownerId`, `tenantId`, and `roles` cannot be changed via unprivileged actions.
6. **Concurrency:** two requests updating simultaneously; permissions revoked, status and version modified near write time.
7. **Bulk and async:** out-of-scope items are not processed; jobs/exports/file downloads are protected separately.
8. **Retry and idempotency:** no duplicate side effects; job results are never returned to another actor.
9. **Audit:** accurate decision and execution outcome logs; complete actor, action, resource, tenant, and policy details.

## 13. Key takeaways

**Execute action** is the stage that turns a valid request into an actual system operation. An action should execute only when **subject, action, resource, and context** have been checked on the server and the **final decision is Permit**. Business conditions, parameters, and resource state must still be enforced at write time; side effects, background jobs, and retries must obey the same authorization scope. Separate the **authorization decision** from the **execution outcome**, audit both, and verify via tests that every denied request **causes no unauthorized changes**.
