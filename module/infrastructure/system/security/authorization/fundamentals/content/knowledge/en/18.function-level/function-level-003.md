# Sensitive operation — Protecting high-impact operations at the function level

> **Chapter:** Function-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Identify high-consequence functions, authorize **by business action**, verify the exact object and tenant, add verification/approval conditions, and enforce on the server under deny-by-default principles.

An employee can read invoices and submit refund requests. When the application adds an **"Approve refund"** button, the developer reuses the `isStaff` middleware because "both are finance features." Result: every employee with the staff role can call `POST /refunds/:id/approve`, even when they were never granted approval authority.

This is an example of **Broken Function Level Authorization (BFLA)**: the system fails to protect the **business function** properly. If the API also lets callers swap IDs to approve records in another tenant, the system may simultaneously suffer from **Broken Object Level Authorization (BOLA/IDOR)**.

A **sensitive operation** is an operation capable of causing significant impact to money, access privileges, private data, business state, integrity, or system recoverability. The core issue is not whether a button sits under an "Admin" page, but **whether the caller is permitted to execute that exact action on the exact resource in the exact context**.

After this lesson, learners will be able to:

- Distinguish sensitive operations from ordinary functions and classify them by risk.
- Design dedicated permission names for approve, execute, export, changeRole, publish, and delete.
- Combine RBAC, ABAC, object-level permissions, tenant isolation, separation of duties, and MFA.
- Build policies/PDPs and server-side PEPs with **fail-closed** behavior.
- Protect state transitions and defend against TOCTOU, retries, replay, CSRF, asynchronous tasks, and self-grants.
- Test real end-to-end flows from API to DB/provider, combined with auditing and abuse detection.

## 1. What is a sensitive operation?

An action is considered sensitive when **even a single unauthorized execution can cause major harm** or be hard to reverse. Examples:

| Function group | Action | Typical risk |
|---|---|---|
| User administration | `tenant.membership.changeRole` | Self-escalation or granting wrong privileges |
| Security policy | `policy.publish` | Expanding permissions system-wide |
| Payments | `refund.approve`, `payment.transfer` | Unauthorized approval or fund transfer |
| Invoicing | `invoice.approve` | Self-approving documents one created |
| HR data | `payroll.exportBulk` | Bulk exposure of compensation data |
| Customer data | `customer.exportPII` | Exporting personal data out of scope |
| Documents | `document.shareExternal` | Sharing private documents externally |
| Documents | `document.deletePermanently` | Hard-to-recover data loss |
| System secrets | `apiKey.create`, `credential.rotate` | Issuing or rotating sensitive secrets |
| Infrastructure | `backup.restore`, `production.deploy` | Altering production system state |
| Auditing | `audit.retention.change` | Reducing investigation and traceability capability |

Not every system treats the same operations as equal risk. The level of protection depends on **impact, data type, transaction value, tenant scope, and business workflow**. For instance, updating an internal title is usually less sensitive than permanently deleting a record or exporting all contracts.

### Identification indicators

A function should be placed in the special-protection category if it:

1. Modifies **permissions, roles, policies, access keys, or service identities**.
2. Initiates **monetary transactions**, approves obligations, or alters resources that are difficult to undo.
3. Discloses or exports data **at large scale** or to external recipients.
4. Permanently deletes data, disables safeguards, or alters critical operational processes.
5. Has **cross-tenant, multi-object, or cross-system** effects.
6. Requires **two independent people** or workflow approval evidence.
7. Requires only a single erroneous command to cause major impact, even if the API is not called frequently.

## 2. Distinguishing function-level from object-level and authentication

Three distinct questions must be answered separately:

| Layer | Question | Example |
|---|---|---|
| **Authentication** | Who is calling? | Valid token representing `u18` |
| **Function-level authorization** | May they use this function? | Does `u18` hold the `refund.approve` permission? |
| **Object-level authorization** | May they act on this record? | Does `refund-r42` belong to an allowed tenant and is it assigned to `u18`? |
| **Context-aware authorization** | Are current conditions met? | Is the refund still pending, MFA fresh, and not self-approved? |
| **Enforcement** | Is the decision properly enforced? | DB transitions `pending -> approved` only when all conditions hold |

A logged-in user does not automatically get approval rights. A user authorized to read refunds does not automatically get execution rights. An approver with a valid role in tenant A does not automatically get to approve tenant B records.

**BFLA** occurs when a sensitive endpoint is not bound to the right function/permission. **BOLA** occurs when per-object permissions are not checked. Both can exist in the same API.

### Fundamental mistake

~~~ts
// UNSAFE: any staff member can approve.
if (actor.role === "staff") {
  await refunds.approve(refundId);
}
~~~

Instead of relying on a generic label, the API must require `refund.approve`, and the policy must evaluate the real refund record, membership, tenant, assignment, and workflow.

## 3. Designing permissions around business actions

Do not name sensitive permissions with overly broad words:

~~~text
admin
finance.manage
invoice.write
refund.*
system.all
~~~

Prefer clear, meaningful actions:

~~~text
refund.request
refund.approve
refund.execute
refund.cancel
invoice.submit
invoice.approve
tenant.membership.changeRole
policy.publish
report.exportBulk
document.shareExternal
document.deletePermanently
~~~

**A permission name is not a PERMIT.** `refund.approve` identifies the action to check, whereas the final decision depends on subject/resource/tenant/context.

### Separating distinct steps

~~~text
Requester:
  refund.request

Approver:
  refund.approve

Executor service:
  refund.execute
~~~

Separating actions helps:

- Grant the right roles and enforce least privilege.
- Enforce Separation of Duties (SoD).
- Constrain the scope and conditions of each step.
- Audit who created, who approved, and who executed the transaction.
- Revoke individual capabilities without revoking an entire finance role.

Even if a single endpoint chains multiple steps automatically, every **sensitive effect** must still be covered by an intentional policy. Never use draft-update permission to implicitly allow publishing or transferring funds.

## 4. Risk assessment and matching protection layers

A system may define internal tiers:

| Illustrative tier | Function | Protection layers to consider |
|---|---|---|
| Normal | `document.updateTitle` | Permission, owner, tenant, state |
| Elevated | `document.shareExternal` | Dedicated permission, classification, recipient, audit |
| Elevated | `customer.exportPII` | Export permission, field scope, fresh MFA, audit |
| Critical | `refund.execute` | SoD, approved state, idempotency, reconciliation |
| Critical | `membership.changeRole` | Anti-self-grant, target role limits, step-up |
| Critical | `policy.publish` | Review, approval, versioning, rollback, audit |
| Critical | `audit.retention.change` | Separation of duties and governance evidence |

This is a **design suggestion**, not a mandatory standard classification table. A policy change in a small system and an org-wide permission change may require very different control levels.

**Do not confuse "MFA completed" with "authorized."** MFA raises authentication assurance; it does not replace roles or permissions.

## 5. End-to-end example: refund requests across two tenants

Suppose we have this data:

~~~text
Tenant t1:
  u17 = refund_requester
  u18 = refund_approver
  u19 = tenant_admin

Tenant t2:
  u18 = viewer
  u20 = refund_approver

Refunds:
  r42: tenant=t1, createdBy=u17, assignedApprover=u18,
       status=pending, amountMinor=3500000, currency=VND
  r43: tenant=t1, createdBy=u18, assignedApprover=u18,
       status=pending, amountMinor=1200000, currency=VND
  r44: tenant=t1, createdBy=u17, assignedApprover=u19,
       status=pending, amountMinor=1500000, currency=VND
  r45: tenant=t2, createdBy=u20, assignedApprover=u18,
       status=pending, amountMinor=1000000, currency=VND
~~~

Illustrative policy:

- `refund.request` is for requesters belonging to the request's tenant.
- `refund.approve` is only for role `refund_approver` on assigned requests.
- The approver **must not be the creator**.
- The refund must be `pending` and the amount within the approval limit.
- Sensitive operations require recent MFA and a managed device complying with policy if specified.
- `refund.execute` runs only after valid approval, via an actor/service with separate permission.
- `tenant_admin` does not implicitly hold approve or execute permission.

| Request | Decision | Reason |
|---|---|---|
| `u18` approves `r42`, recent MFA | `PERMIT` | Valid role, tenant, assignment, SoD |
| `u17` approves `r42` | `DENY` | Lacks role and is the creator |
| `u18` approves `r43` | `DENY` | Self-approving own request |
| `u18` approves `r44` | `DENY` | Not assigned |
| `u19` approves `r42` | `DENY` | Tenant admin is not automatically an approver |
| `u18` approves `r45` | `DENY` | Holds only `viewer` role in t2 |
| `u20` approves `r45` | `DENY` | Creator and approver are the same |
| Approver calls again when already approved | Cannot approve twice | Status is no longer pending |
| Approver with right role but expired MFA | Not yet `PERMIT` | Needs step-up and re-evaluation |

Amounts and roles are hypothetical learning data. In real systems, transaction thresholds and multi-level approvals must be defined by business owners.

## 6. RBAC, ABAC, object-level, and tenant in one decision

Logic:

~~~text
PERMIT refund.approve if:
  valid subject
  AND membership.active
  AND membership.tenantId = refund.tenantId
  AND membership.userId = subject.id
  AND membership.role = refund_approver
  AND refund.assignedApproverId = subject.id
  AND refund.createdBy != subject.id
  AND refund.status = pending
  AND amount within policy threshold
  AND required MFA/device/context valid
Otherwise: do not execute approval.
~~~

| Model | Condition | Meaning |
|---|---|---|
| **RBAC** | Role `refund_approver` | Eligible to request the function |
| **Object-level** | `assignedApproverId` | Only on the assigned record |
| **Tenant isolation** | Membership scope matches refund's tenant | Do not carry tenant A rights into B |
| **ABAC** | Status, amount, currency, classification | Only valid state and threshold |
| **SoD** | `createdBy != actor.id` | Prevents self-approval |
| **Context** | Fresh MFA, posture, risk signals | Reduces session-abuse risk |
| **Deny by default** | No explicit PERMIT | Do not execute |

A policy checking only `role=refund_approver` while omitting tenant and resource leads to object-level flaws. A policy checking only `assignedApproverId` while omitting role may let a previously assigned user keep approving after their privileges were revoked.

## 7. Separation of Duties: maker–checker and four-eyes

**Maker–checker** is the principle that the requester and approver must be independent as specified by policy. The **four-eyes principle** typically requires at least two independent people involved in controlling an operation.

There are two forms of SoD:

- **Static SoD (SSD):** Disallows assigning conflicting role combinations simultaneously under policy. For example, never grant both `refund_requester` and `refund_approver` to the same person in one scope if strictly prohibited by the organization.
- **Dynamic SoD (DSD):** A user may hold multiple roles, yet **cannot self-approve a specific request they created**.

~~~text
Refund r42:
  createdBy = u17
  assignedApprover = u18
  approvedBy = u18  -> allowed if all conditions are met

Refund r43:
  createdBy = u18
  assignedApprover = u18
  approvedBy = u18  -> DENY due to self-approval
~~~

**Clicking Approve twice by the same user is not two-person approval.** When multiple approvers are required, the system must verify **independent actor IDs**, that each approver holds permission at their tier, that the state remains valid, and protect approval records against unauthorized tampering/deletion.

A composite role containing both requester and approver must also be evaluated for SoD across **all derived permissions**, not just direct assignments.

## 8. Step-up authentication: re-verifying before risky operations

A policy may require MFA close to approval time:

~~~text
T0: u18 logs in and holds refund.approve permission.
T1: u18 requests to approve r42.
T2: PDP sees MFA is past its validity window.
T3: PEP returns STEP_UP_REQUIRED, does not update DB.
T4: u18 completes server-verified MFA.
T5: Reload membership/refund and evaluate fresh policy.
T6: Execute only on final PERMIT.
~~~

**STEP_UP_REQUIRED does not mean PERMIT.** The backend must not mutate state before the challenge completes.

Requirements:

1. `mfaVerifiedAt` comes from a trusted authentication system, not the request body.
2. MFA age limits vary by action type and risk value; they need not be identical.
3. Challenges must be bound to the exact session/actor and protected per authentication standards.
4. After step-up, **fully re-evaluate** tenant, resource, status, role, and amount.
5. MFA cannot rescue a request lacking permission.
6. Missing MFA data when required by policy must never be treated as valid.
7. Workers without an interactive user login need a separate service identity and delegation model, not fabricated MFA timestamps.

## 9. Context attributes that may be mandatory

| Attribute | Example use in sensitive operation | Trusted source |
|---|---|---|
| Amount | Refunds above a threshold require higher-tier approval | Transaction value from DB |
| Currency | Different limits per currency | Currency on record and policy config |
| MFA age | Force re-authentication before refund/role change | Authentication service |
| Device posture | Require managed devices when exporting PII | Device management integration |
| Network zone | Managed connectivity channel when needed | Trusted edge/gateway |
| Resource state | Only approve pending refunds | DB/workflow state |
| Assignment | Designated approver | Server-side assignment |
| Time window | Execute only within operational windows | Server clock |
| Approval evidence | Sufficient independent approvals | Controlled approval store |
| Policy version | Which policy governed the decision | PAP/PDP |

IP/GeoIP location signals can be inaccurate due to VPNs or proxies. If used as a condition, verify the source and appropriate scope; **never grant sensitive permissions based on self-reported location**.

Not every operation needs every attribute. Any attribute **mandatory under policy** that is missing or errored must never fail open through optimistic assumptions.

## 10. Server-side protection flow for sensitive operations

~~~mermaid
flowchart TD
    A[Request approve refund] --> B[Authentication verifies actor]
    B --> C[PEP identifies refund.approve]
    C --> D[PIP loads membership refund MFA and device]
    E[PAP manages policy version and thresholds] --> F[PDP evaluates]
    D --> F
    F --> G{Final decision?}
    G -- DENY or error --> H[PEP blocks]
    G -- STEP_UP_REQUIRED --> I[Require MFA, do not execute]
    G -- PERMIT --> J[Guarded state transition]
    J --> K[DB confirms outcome]
    H --> L[Audit]
    I --> L
    K --> L
~~~

The **PEP (Policy Enforcement Point)** blocks at API, service, and worker; the **PDP (Policy Decision Point)** evaluates policy; the **PIP (Policy Information Point)** provides membership/record/context; the **PAP (Policy Administration Point)** manages policies and versions.

A small application may colocate these roles in one backend, but must never drop enforcement responsibilities. Frontend diagrams only assist rendering; they are not security boundaries.

When the engine returns `NOT_APPLICABLE` or `INDETERMINATE`, the PEP must treat it as **do not execute** lacking a trustworthy final PERMIT. Never default to `ALLOW` when the policy service times out.

## 11. TypeScript: modeling approval permissions

Use **integer minor currency units** to represent amounts, avoiding floating-point precision errors; production systems must choose currency types and threshold configurations appropriate to each currency.

~~~ts
type Role =
  | "refund_requester"
  | "refund_approver"
  | "tenant_admin"
  | "viewer";

type RefundAction =
  | "refund.request"
  | "refund.approve"
  | "refund.execute";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Refund = {
  id: string;
  tenantId: string;
  createdBy: string;
  assignedApproverId: string | null;
  status: "draft" | "pending" | "approved" | "executed" | "rejected";
  amountMinor: number;
  currency: "VND" | "USD";
};

type SecurityContext = {
  requestedTenantId: string;
  mfaVerifiedAtMs: number | null;
  nowMs: number;
  deviceManaged: boolean | null;
};

type PolicyConfig = {
  policyVersion: string;
  maxApprovalMinorByCurrency: Record<Refund["currency"], number>;
  mfaMaxAgeMs: number;
  requireManagedDevice: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
  policyVersion: string;
};

const config: PolicyConfig = {
  policyVersion: "refund-approval-v3",
  maxApprovalMinorByCurrency: {
    VND: 5_000_000,
    USD: 200_00
  },
  mfaMaxAgeMs: 5 * 60 * 1000,
  requireManagedDevice: true
};

function makeDecision(
  effect: Decision["effect"],
  reasonCode: string,
  policy: PolicyConfig
): Decision {
  return { effect, reasonCode, policyVersion: policy.policyVersion };
}

function freshMfa(
  verifiedAt: number | null,
  nowMs: number,
  maxAgeMs: number
): boolean {
  return verifiedAt !== null &&
    Number.isFinite(verifiedAt) &&
    Number.isFinite(nowMs) &&
    verifiedAt <= nowMs &&
    nowMs - verifiedAt <= maxAgeMs;
}
~~~

**Note:** `200_00` is 20,000 minor units (equivalent to 200 USD in cents) purely for illustration; real thresholds must be approved, and `VND` follows its own currency minor-unit representation contract. Never take policy thresholds from the client.

## 12. TypeScript: evaluating the full approval policy

~~~ts
function decideRefundApproval(
  subject: Subject,
  membership: Membership | null,
  action: RefundAction,
  refund: Refund,
  context: SecurityContext,
  policy: PolicyConfig
): Decision {
  const deny = (reason: string): Decision =>
    makeDecision("DENY", reason, policy);

  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.requestedTenantId ||
    refund.tenantId !== context.requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  // This policy only grants the approve action; other actions have separate policies.
  if (action !== "refund.approve") return deny("ACTION_NOT_GRANTED");
  if (membership.role !== "refund_approver") {
    return deny("APPROVER_ROLE_REQUIRED");
  }
  if (refund.assignedApproverId !== subject.id) {
    return deny("NOT_ASSIGNED_APPROVER");
  }
  if (refund.createdBy === subject.id) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (refund.status !== "pending") {
    return deny("REFUND_NOT_PENDING");
  }

  const threshold = policy.maxApprovalMinorByCurrency[refund.currency];
  if (!Number.isSafeInteger(refund.amountMinor) ||
      refund.amountMinor <= 0 ||
      !Number.isSafeInteger(threshold) ||
      refund.amountMinor > threshold) {
    return deny("AMOUNT_OUT_OF_SCOPE");
  }

  if (policy.requireManagedDevice &&
      context.deviceManaged !== true) {
    return deny("MANAGED_DEVICE_REQUIRED");
  }

  if (!freshMfa(
    context.mfaVerifiedAtMs,
    context.nowMs,
    policy.mfaMaxAgeMs
  )) {
    return makeDecision(
      "STEP_UP_REQUIRED",
      "RECENT_MFA_REQUIRED",
      policy
    );
  }

  return makeDecision(
    "PERMIT",
    "ASSIGNED_APPROVER_ALLOWED",
    policy
  );
}
~~~

Characteristics:

- Every PERMIT branch goes through **membership, tenant, and specific action**.
- Approver role alone is insufficient: must match the specific refund and assignee.
- Disallows self-approval or approving records that already transitioned state.
- Real amount and currency must come from the DB, not the request body.
- Device posture/MFA comes from trusted sources; challenges cause no approval effect.
- Other action names (including `refund.execute`) are DENIED by this policy.
- New policies or unrecognized runtime data never automatically yield ALLOW.

**This is an example policy for single-level approval.** Multi-signature or role-based approval tiers require additional rules, evidence, and dedicated state transitions.

### Unit tests for critical conditions

~~~ts
const now = 1_800_000_000_000;
const approver: Subject = { id: "u18", suspended: false };
const membership: Membership = {
  userId: "u18", tenantId: "t1",
  role: "refund_approver", active: true
};
const refund: Refund = {
  id: "r42", tenantId: "t1",
  createdBy: "u17", assignedApproverId: "u18",
  status: "pending", amountMinor: 3_500_000, currency: "VND"
};
const context: SecurityContext = {
  requestedTenantId: "t1",
  mfaVerifiedAtMs: now - 60_000,
  deviceManaged: true,
  nowMs: now
};

expect(decideRefundApproval(
  approver, membership, "refund.approve", refund, context, config
).effect).toBe("PERMIT");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  { ...refund, createdBy: "u18" }, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  { ...refund, tenantId: "t2" }, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.execute", refund, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  refund, { ...context, mfaVerifiedAtMs: null }, config
).effect).toBe("STEP_UP_REQUIRED");
~~~

PDP unit tests **do not prove the real API actually calls the PDP**. Integration tests through the controller/repository verifying DB outcomes are required.

## 13. Sensitive endpoints must map the right permission

| API/operation | Permission to evaluate | Should not reuse |
|---|---|---|
| `GET /refunds/:id` | `refund.read` | Do not use for approve |
| `POST /refunds` | `refund.request` | Not equivalent to execute |
| `POST /refunds/:id/approve` | `refund.approve` | Do not use `isStaff` |
| `POST /refunds/:id/execute` | `refund.execute` | Do not infer from approve |
| `POST /reports/export` | `report.exportBulk` | Do not infer from `report.read` |
| `PATCH /tenant/members/:id/role` | `tenant.membership.changeRole` | Do not infer from `tenant.read` |
| `POST /policies/:id/publish` | `policy.publish` | Do not infer from `policy.read` |
| `DELETE /documents/:id/permanent` | `document.deletePermanently` | Do not infer from `document.update` |

HTTP `POST`, `PATCH`, or `DELETE` alone does not describe permissions. Permission names and security contracts must **follow business consequences**.

### Action-aware middleware alone is not object-level

~~~ts
// Wrong: only checks staff role.
router.post("/refunds/:id/approve", requireStaff, approve);

// Insufficient: holds approve permission yet could approve any ID.
router.post("/refunds/:id/approve",
  requirePermission("refund.approve"), approve);
~~~

You must still check **membership in the right tenant**, the actual refund, assigned approver, creator, amount, status, MFA, SoD, and execution guards.

Hiding the "Approve" button in the UI does not protect the endpoint. Users can call it directly using HTTP tools or an older API client.

## 14. Server-side PEP and behavior when policy disallows

Pseudocode:

~~~ts
async function approveRefund(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const refundId = parseRefundId(request.params.refundId);
  if (!tenantId || !refundId) return http(400);

  const [membership, refund] = await Promise.all([
    memberships.findForUserAndTenant(actor.id, tenantId),
    refunds.findByIdAndTenant(refundId, tenantId)
  ]);
  if (!membership || !refund) return http(404);

  const ctx = await trustedSecurityContext(request, tenantId);
  const result = decideRefundApproval(
    actor, membership, "refund.approve", refund, ctx, config
  );
  await auditDecision(request, actor, refund, result);

  if (result.effect === "STEP_UP_REQUIRED") {
    return beginStepUpMfa(actor, refund, request);
  }
  if (result.effect !== "PERMIT") return http(403);

  const updated = await refunds.approveIfStillAuthorized({
    actorId: actor.id, tenantId, refundId
  });
  await auditEnforcement(request, refundId, updated);
  return updated ? http(204) : http(409);
}
~~~

`http`, `parse...`, `trustedSecurityContext`, and repositories are **illustrative interfaces**, not built-in libraries. Production code must define error/transaction handling, audit durability, and write-time policy conditions.

**Inviolable rule:** The PEP may allow the action only after a valid final `PERMIT`. If the PDP fails, the PIP lacks data, or no policy applies, there is no right to execute; `STEP_UP_REQUIRED` is merely a pending verification step.

## 15. State machine and TOCTOU in the database

A policy may yield `PERMIT` while the refund is `pending`, yet by write time the status has changed or membership was revoked:

~~~text
T0: PDP -> PERMIT approve r42.
T1: Another worker rejects r42.
T2: PEP still runs UPDATE r42 by ID.
~~~

This is **time-of-check to time-of-use (TOCTOU)**. For sensitive operations, verify that conditions remain valid at write time.

PostgreSQL example:

~~~sql
-- $1: validated refund ID
-- $2: validated tenant ID
-- $3: actor ID from authenticated session
-- $4: amount threshold from approved policy
UPDATE refunds AS r
SET status = 'approved',
    approved_by = $3,
    approved_at = CURRENT_TIMESTAMP
WHERE r.id = $1
  AND r.tenant_id = $2
  AND r.status = 'pending'
  AND r.assigned_approver_id = $3
  AND r.created_by <> $3
  AND r.amount_minor > 0
  AND r.amount_minor <= $4
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = r.tenant_id
      AND m.role = 'refund_approver'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING r.id, r.status;
~~~

If no row appears in `RETURNING`, **do not report approval succeeded**.

**Limitation:** This query does not verify MFA or device posture. Those must be verified by the PEP with trusted facts before running. When memberships and refunds change concurrently, transaction isolation, locking/versioning, and synchronization must satisfy revocation requirements. A single `UPDATE` query does not automatically solve all cross-service races.

### Valid state transitions

~~~text
draft -> pending -> approved -> executed
                \-> rejected
~~~

Do not allow `draft -> executed` or `rejected -> approved` merely because the actor holds a powerful role. Both the action and the state transition must be protected.

## 16. Idempotency, retries, and financial transactions

Even with correct permissions, an execute operation can create **duplicate transactions** if a client or worker retries:

~~~text
Attempt 1: execute refund -> provider succeeds, response times out.
Attempt 2: client retries -> executes a second time if not idempotent.
~~~

You must combine:

1. **Idempotency key** scoped to actor, tenant, action, and resource/operation.
2. **Unique constraint** on the execution state or table.
3. **Conditional state transitions** that cannot run repeatedly uncontrolled.
4. **Transactional outbox** when bridging DB with queues/events.
5. **Idempotent consumers**, retries, and reconciliation with the payment provider.
6. Auditing every attempt and outcome—never assuming a timeout means the transaction failed.

~~~sql
CREATE UNIQUE INDEX ux_refund_execution_refund
ON refund_executions(refund_id);
~~~

This constraint only prevents duplicate execution records in the DB; it **does not automatically guarantee** the provider API didn't run twice if the service crashed between sending the request and saving the outcome. Use the provider's idempotency and reconciliation mechanisms where supported.

**Idempotency is an execution safeguard, not authorization.** A user lacking execute permission must still be DENIED even with a valid idempotency key.

## 17. CSRF, replay, rate limiting, and UI confirmation

Auxiliary protections play distinct roles:

| Mechanism | What does it prevent? | Does not replace |
|---|---|---|
| **Authorization** | Actor executing an ungranted function | Still needs object/context |
| **MFA/step-up** | Session abuse without additional verification | Does not grant roles |
| **CSRF defense** | External sites triggering actions when cookies auto-send | Does not prove permission |
| **Idempotency/replay protection** | Duplicate side effects on retry/replay | Does not verify actor is permitted |
| **Rate limit** | Brute attempts or high-frequency abuse | Does not deny a single unauthorized request |
| **UI confirmation** | Accidental clicks or unaware operations | Does not block direct API calls |
| **Audit** | Traceability, detection, and reconciliation | Does not block unauthorized actions by itself |

If the application uses **cookie authentication**, state-changing endpoints typically need appropriate CSRF defenses such as CSRF tokens, Origin validation, and SameSite per architecture. For webhooks, source signatures and timestamps help stop forged/replayed messages, yet a valid signature **does not replace** checking operation state and scope.

An "Are you sure you want to refund?" modal improves UX, yet the server PEP must still check permission and real amount. If a single unauthorized request is sent, a high or low rate limit never makes it valid.

## 18. Preventing self-grants through role-change operations

One particularly sensitive operation is `tenant.membership.changeRole`.

If a tenant admin can assign **any role**, they could grant themselves `refund_executor` or `security_policy_admin`, then perform actions initially DENIED.

Role-change policies must check:

- Does the actor hold `changeRole` in the **target tenant**?
- Is the target role in the **list of roles the actor is permitted to grant**?
- Is this a self-escalation or granting a global role from a tenant scope?
- Does it violate SSD/DSD or same-role constraints?
- Does the grant require MFA, a second approver, or an expiration?
- Does auditing log actor, target, before/after roles, and reason?
- Are caches/sessions refreshed appropriately after the change?

~~~ts
// UNSAFE: target role chosen freely by client without policy checks.
if (actor.role === "tenant_admin") {
  await membershipRepo.setRole(
    request.params.userId,
    request.body.targetRole
  );
}
~~~

Never treat membership-management authority as implying **every** data permission. Role administration and financial approval are independent business responsibilities.

## 19. Service accounts, delegation, and background jobs

A flow may involve:

~~~text
u18 approves refund r42.
payment-worker receives job to execute r42.
Worker has its own service identity.
Worker executes after verifying valid approval.
~~~

Control points:

1. Worker holds properly scoped `refund.execute` service permission.
2. Refund has a valid approval, is not rejected/cancelled, and matches the tenant.
3. Original actor, approver, and executor have clear **provenance** for auditing.
4. Job holds operation ID and resource scope, never expanded by client payload.
5. User/permissions may be revoked between enqueue and execution; policy must define how to re-check.
6. If output is an export file, **download permission** must be protected separately.
7. Consumers must verify event origin and state so forged messages cannot trigger transfers.
8. Never use an all-powerful service account as a shortcut for low-privilege users (**confused deputy**).

**A PERMIT at job creation is not necessarily a PERMIT at job execution.** For sensitive operations, specify actor, revocation rules, evaluation timing, and committed state. Services must not be granted permissions merely because requests originate from the internal network.

## 20. Auditing and monitoring sensitive operations

An audit record for a decision:

~~~json
{
  "eventType": "authorization.decision",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-approve-42",
  "evaluationId": "eval-approve-17",
  "actorId": "u18",
  "tenantId": "t1",
  "action": "refund.approve",
  "resourceId": "r42",
  "effect": "PERMIT",
  "reasonCode": "ASSIGNED_APPROVER_ALLOWED",
  "policyVersion": "refund-approval-v3",
  "mfaAssurance": "RECENT"
}
~~~

And the execution outcome separately:

~~~json
{
  "eventType": "authorization.enforcement",
  "requestId": "req-approve-42",
  "evaluationId": "eval-approve-17",
  "operationId": "approve-r42",
  "decisionEffect": "PERMIT",
  "enforcementResult": "APPLIED",
  "transition": "pending_to_approved"
}
~~~

**Decision differs from outcome.** The PDP may return PERMIT while the DB updates 0 rows because the refund was cancelled. In that case, the enforcement result must be `CONFLICT` or `NOT_APPLIED`—never falsely log `APPLIED`.

Auditing should help answer:

- Who created, who approved, and who executed? Are they independent?
- Who attempted an ungranted action?
- Which policy version/role/tenant/resource was used?
- Were there multiple approvals, threshold breaches, or abnormal state transitions?
- Were there discrepancies between PDP decisions and DB/provider outcomes?
- Did a revoked grant or session still execute?

Never log tokens, passwords, card data, or unnecessary financial payloads. The audit store itself needs access control, retention, integrity controls, and reconciliation capability.

## 21. BFLA and sensitive-operation test matrix

| Test | Expected decision | Must verify |
|---|---|---|
| Requester t1 calls approve r42 | DENY | DB unchanged |
| Assigned approver t1 for r42, valid context | PERMIT | Only transitions pending -> approved |
| Approver t1 self-approves r43 | DENY | SoD works |
| Approver t1 approves unassigned r44 | DENY | Exact object check |
| Approver t1 approves refund in t2 | DENY | Tenant isolation |
| Tenant admin t1 approves r42 | DENY | Admin does not implicitly hold financial rights |
| Approve called on rejected refund | DENY | State machine |
| Amount exceeds threshold | DENY/requires higher tier | No threshold bypass |
| Expired MFA | STEP_UP_REQUIRED | DB not updated |
| MFA completes but role was revoked | DENY after re-evaluation | Do not reuse stale PERMIT |
| Mandatory device posture missing | Non-PERMIT | Fail closed |
| PDP/PIP timeout | Non-PERMIT | Zero side effects |
| New action `refund.bulkApprove` | DENY by default | Not granted via wildcard |
| Body self-declares role, owner, amount | No privilege escalation | Uses DB/server data |
| Client swaps tenant/refund ID | DENY | BOLA/IDOR |
| User self-assigns `refund_executor` | DENY per role-management policy | Prevents self-grant |
| Cookie-based CSRF request | Blocked per CSRF design | No cross-origin approval |
| Two approvers send concurrent requests | At most one valid transition | DB concurrency |
| Retry execute with same idempotency key | No duplicate payment | Unique key/provider idempotency |
| Worker runs after permission revocation | Per re-check policy | Does not use stale scope |
| GraphQL/admin API calls approve | Same policy | No PEP bypass |
| Legacy PATCH sets status=approved | DENY | Blocks mass assignment |
| Batch approve multiple IDs | Evaluates each object | Never infers PERMIT for all from one ID |
| PERMIT but DB conflict | Outcome CONFLICT | No false success audit |

**PDP unit tests** check only decision logic. **Integration/API tests** must send real requests and confirm **zero DB changes, zero payment events, and zero provider transfers** on DENY or STEP_UP_REQUIRED. For retries/concurrency, re-inspect data and events after transactions settle.

## 22. Case study exercise

A company has three permissions:

~~~text
refund.request
refund.approve
refund.execute
~~~

Roles are requester, approver, and executor service. Each refund has tenant, creator, assigned approver, status, and amount/currency.

Answer the following:

1. Can `refund.read` be used to protect the Approve button?
2. Is checking only `role=refund_approver` sufficient?
3. An approver in t1 tries to approve a refund in t2; what is the decision?
4. An approver is assigned a refund they created; should they be allowed to approve?
5. Valid MFA without approve permission—is that allowed?
6. If MFA expired, can we approve first and challenge afterward?
7. How do SSD and DSD differ?
8. Client sends a smaller `amountMinor` than the DB value to bypass a threshold; how to handle?
9. Is it valid for a tenant admin to grant themselves `refund_executor`?
10. An execute request retries after a timeout; what mechanisms are needed?
11. A webhook has a valid signature, yet the refund is not approved; may it execute?
12. A role is revoked after a worker receives a job; what must be decided?
13. Why doesn't a valid CSRF token mean having approve permission?
14. PDP returns PERMIT yet DB updates 0 rows; what should audit record?
15. A new `refund.massApprove` action appears; do old roles gain it automatically?

**Suggested answers:**

1. **No.** Read and approve are distinct functions.
2. **Not sufficient.** Need tenant, object, assignment, SoD, status, threshold, and context.
3. **DENY.** A t1 role has no validity in t2.
4. **No.** DSD/maker–checker blocks self-approval.
5. **No.** MFA does not create permissions.
6. **No.** Only after step-up and re-evaluation yields PERMIT.
7. SSD checks role combinations at grant time; DSD checks specific behavior at execution time.
8. Use the real amount/currency from the DB and approved policy.
9. Not by default; must check role-grant policy, SoD, and self-escalation.
10. Idempotency, unique constraint, state transitions, outbox, and provider reconciliation.
11. **No.** Source signature does not replace approved state and execute permission.
12. Define enqueue-time vs. execution-time authority and validity of committed approvals.
13. CSRF protects the request origin, not business permissions.
14. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED, never log APPLIED.
15. **No.** Deny by default and review wildcards.

### Self-check questions

**Should an admin be allowed to run every sensitive operation?** No. Administrative roles and business operational roles should be explicitly separated and granted.

**Does successful MFA grant approve permission?** No.

**Is a DENIED request returning 200 safe if it wrote first and checked later?** No; permission checks must precede side effects.

**Does rate limiting replace authorization?** No.

**Can an enqueue-time PERMIT be used indefinitely by a worker?** No; permissions across actor, resource, and time must be explicitly designed.

## 23. Sensitive operation protection checklist

- [ ] Maintain an inventory of actions affecting money, PII, roles, policies, secrets, deletion, and export.
- [ ] Sensitive actions have **dedicated permissions**, avoiding `isStaff`/`manage`/broad wildcards that grant implicit access.
- [ ] New actions default to DENY until intentionally granted.
- [ ] Actor/membership is active in the **resource's tenant**.
- [ ] Object ID, assignment, creator, amount, currency, and status are loaded from a trusted server source.
- [ ] RBAC, ABAC, ACL/SoD, and data scope are checked before PERMIT.
- [ ] MFA/step-up is an additional condition; it does not replace roles and nothing executes while challenged.
- [ ] Missing policies/attributes or PDP/PIP failures never fail open.
- [ ] PEPs enforce across REST, GraphQL, gRPC, admin APIs, internal services, event consumers, and workers.
- [ ] Legacy endpoints/fields have no path to alter status or roles outside policy.
- [ ] DB uses conditional state transitions, transactions, and appropriate TOCTOU guards.
- [ ] Idempotency, unique constraints, outbox, and reconciliation are used for non-repeatable effects.
- [ ] Cookie-based mutations have CSRF protection; sensitive requests have appropriate replay/rate-abuse protection.
- [ ] Role/policy granting permissions are protected against self-grant and privilege escalation.
- [ ] Jobs/service accounts have dedicated identities, action/scope/tenant bindings, delegations, and contract-based re-checks.
- [ ] Audits separate PDP decision, enforcement outcome, and business outcome, minimizing sensitive data.
- [ ] Tests cover wrong role, wrong tenant, self-approval, stale MFA, wrong state, retries, concurrency, batches, and secondary endpoints.
- [ ] Revocation/rollback mechanisms and monitoring exist for dangerous actions or anomalous PERMITs.

**Key takeaway:** **Sensitive operations must be protected by function-specific permissions, not merely login status or broad roles.** A `PERMIT` result is valid only when all **subject – action – resource – context** conditions hold, including tenant, state, SoD, and additional verification when required; server-side PEPs must enforce this strictly alongside transaction, idempotency, and audit safeguards.
