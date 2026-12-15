# SOD exception — Exceptions to separation of duties

> **Chapter:** Separation of duties  
> **Module:** §SECURITY_AUTHORIZATION_FUNDAMENTALS§  
> **Focus:** Identifying, approving, constraining, and enforcing **Separation of Duties (SoD) exceptions** without creating an authorization bypass. Exceptions must bind to a specific rule, subject, action, resource, tenant, and context; all mandatory conditions must still be enforced.

An invoicing system requires that the creator **must not self-approve** an invoice they created. Over the weekend, the independent checker is absent and an urgent request arrives. If the backend adds a parameter:

~~~http
POST /tenants/t1/invoices/inv42/approve
Content-Type: application/json

{"ignoreSod": true}
~~~

and writes:

~~~ts
// UNSAFE: client decides its own exception.
if (request.body.ignoreSod) {
  await invoices.approve(invoiceId);
}
~~~

then an unauthorized request can bypass maker–checker control with a single Boolean. That **turns an exception into a bypass**, not risk governance.

A sound design starts by finding an **independent backup approver**. Only when organizational policy permits waiving a specific SoD rule and safer alternatives are infeasible does the system consider an **exception** with an independent reviewer, reason/ticket, short duration, specific resource scope, usage limit, compensating controls, and auditing.

Most importantly: **an SoD exception never waives other mandatory conditions** such as authentication, tenant isolation, business permissions, resource state, and hard constraints. If regulations strictly require two genuinely independent people, one person must not self-approve by creating an exception.

This lesson belongs to the authorization module covering **subject – action – resource – context**, using RBAC/ABAC, object- and tenant-scoped permissions, server-side enforcement, policy management, auditing, and testing authorization bypasses.

### Learning objectives

After this lesson, you can:

- Distinguish **Static SoD (SSD)**, **Dynamic SoD (DSD)**, and SoD exceptions.
- Recognize waivable rules vs. **non-waivable hard constraints**.
- Prioritize assigning an independent backup approver before granting a waiver.
- Model requesting, approving, activating, revoking, expiring, and consuming an exception.
- Design independent reviewer permissions, MFA, TTL, `maxUses`, and tenant/resource/action scoping.
- Combine SoD exceptions with RBAC, ABAC, object-level authorization, and PDP/PEP.
- Implement TypeScript, SQL transactions, TOCTOU controls, and caching.
- Write audits and a test matrix covering self-approval, cross-tenant, concurrent consumption, replay, and workers.

## 1. Reviewing the Separation of Duties principle

**Separation of Duties** divides responsibilities so one individual cannot independently complete an entire risky action chain. For example:

~~~text
invoice.createDraft -> invoice.submit -> invoice.approve
payment.prepare -> payment.authorize -> payment.execute
access.request -> access.approve -> access.grant
~~~

In an invoicing workflow, the creator and approver need independence to reduce the risk of someone fabricating an invalid document and legitimizing it themselves.

| Mechanism | Rule | Example |
|---|---|---|
| **SSD** | Cannot simultaneously receive conflicting roles in the same scope | Forbid assigning both §payroll_preparer§ and §payroll_final_approver§ to the same user if policy specifies |
| **DSD** | Check conflicts on a specific transaction | Even with approver role, a user cannot approve an invoice they created |
| **Maker–checker** | Creator and verifier differ | §invoice.createdBy != approver.id§ |
| **Four-eyes** | At least two independent people participate when policy requires | One prepares, another verifies and approves |

Do not conflate SSD and DSD. One user may hold both requester and approver roles to handle **different documents**, while **still being blocked by DSD from self-approving their own document**.

## 2. What is an SOD exception?

An **SOD exception** is an **intentionally granted** waiver for an SoD rule **designated by policy as waivable**, within strictly bounded circumstances, scope, and time.

Example record:

~~~text
Exception ex42:
  actorId = u17
  tenantId = t1
  action = invoice.approve
  resourceType = invoice
  resourceId = inv42
  ruleId = CREATOR_CANNOT_APPROVE_OWN_INVOICE
  reviewerId = u19
  reason = "Missing on-call reviewer per incident response plan"
  ticketId = INC-12345
  state = ACTIVE
  maxUses = 1
  expiresAt = 2026-12-01T10:15:00Z
~~~

When u17 calls approve on inv42, the policy engine can inspect ex42 to allow **only that DSD rule on inv42 to be waived**. If the actor lacks §invoice.approve§ permission, the invoice belongs to t2, the invoice is cancelled, or ex42 is expired, it must still **DENY**.

**An exception is not an omnipotent role, not a Boolean flag on a user, and not a request body containing §ignoreSod§.**

## 3. How does a valid exception differ from a bypass?

| Case | Meaning | Assessment |
|---|---|---|
| Client sends §ignoreSod=true§ | Client self-declares exemption | Unsafe |
| Backend §if(isAdmin) skipSoD()§ | Broad role skips all SoD | Creates function-escalation risk |
| Removing middleware on emergency endpoint | Drops PEP | Unsafe |
| Assigning an independent backup approver | Preserves DSD | Preferred whenever feasible |
| Waiver scoped by actor/action/invoice with independent reviewer | Narrow policy-governed exception | May be valid if rule is waivable |
| Break-glass with scope/TTL/MFA/audit | Separate emergency workflow | Does not waive hard constraints |
| Exception violating mandatory two-person rule | Waives a non-waivable control | Prohibited |

If the system must comply with a rule requiring two independent people, **never use an exception to replace two people with one**. Post-facto reviews or post-transaction alerts **cannot turn an unconditionally prohibited action into a valid one**.

## 4. Classifying waivable and non-waivable rules

A policy may contain:

~~~text
rule: CREATOR_CANNOT_APPROVE_OWN_INVOICE
waivable: true (only in defined environments/business contexts)
exceptionApproval: independentReviewer
maxUses: 1
ttlMinutes: 15

rule: PAYMENT_MUST_HAVE_TWO_INDEPENDENT_ACTORS
waivable: false

rule: TENANT_ISOLATION
waivable: false
~~~

The **waivable** classification must be governed through PAP, reviewed, and versioned. Never let clients change §waivable=false§ to §true§.

### Conditions that must remain enforced when evaluating an exception

| Condition | Bypassed by an SoD exception? |
|---|---|
| Authenticated subject, active account | **No** |
| Actor holds action permission in scope | **No**, unless a **separate** valid temporary grant exists |
| Membership in the right tenant | **No** |
| Resource exists and matches tenant/owner/scope | **No** |
| Invoice is in a state allowing approval | **No** |
| Amount and mandatory business constraints | **No** |
| SoD rule marked non-waivable | **No** |
| Independent reviewer for the **exception itself** | **No** |
| MFA/compensating controls per exception policy | Must not be skipped |
| SoD rule marked waivable | **Possibly**, only with a valid exception |

Logical formula:

~~~text
PERMIT =
  AuthenticatedAndActive
  AND ActionAuthorized
  AND TenantAndObjectAuthorized
  AND ResourceStateAllowed
  AND HardConstraintsSatisfied
  AND (
       NormalSoDSatisfied
       OR (
           SodRuleIsWaivable
           AND ExceptionIsApprovedAndActive
           AND ExceptionScopeMatches
           AND ExceptionConditionsSatisfied
       )
  )
~~~

**Only a specific SoD rule is replaced by the exception condition.** All other §DENY§ branches remain in force.

## 5. When is an exception needed and when is it not?

Situations that may prompt an exception request:

- Regular reviewer is on leave or unavailable during an urgent processing window.
- A production incident renders the normal approval workflow unavailable.
- On-call team has limited staff and must handle a high-risk action.
- Staff handovers or organizational changes leave role assignments incomplete.
- A service recovery operation has a mandatory deadline under the response plan.

**Before waiving SoD**, check better options:

1. Hand off to an **independent backup checker**.
2. Grant time-bound approver permissions to someone **not involved in creating the transaction**.
3. Engage a centralized control team or cross-tenant reviewer **if policy authorizes that exact scope**.
4. Defer the task until sufficient people are available.
5. Split the operation so a technical step can be automated **after** independent approval.
6. Re-evaluate business requirements instead of turning exceptions into a routine habit.

When another independent person can be validly delegated to approve, that is **delegation**, usually not a self-approval waiver.

## 6. Types of exceptions and their scope

| Mechanism | Purpose | Limitation |
|---|---|---|
| **Temporary SSD waiver** | Grant conflicting roles simultaneously for a short time | Only if SSD rule allows; per-transaction DSD still checked |
| **Transaction-specific DSD waiver** | Waive one rule on one record | Bound to actor, rule, action, object, tenant, TTL, uses |
| **Delegated approval** | Another reviewer covers for an absent one | Preserves independence; does not waive SoD |
| **Emergency break-glass** | Restore service during an incident | Separate policy, narrow action/scope, MFA, monitoring |
| **Post-use review** | Assess reasonableness after using an exception | Supplementary; never replaces mandatory pre-conditions |

Never lump everything into an §emergency_admin§ or §bypass_all_sod§ role. Depending on the type, constraints and consequences differ completely.

## 7. Running example: invoices across two tenants

Suppose:

~~~text
Tenant t1:
  u17: invoice_creator and invoice_approver
  u18: invoice_creator
  u19: sod_exception_reviewer
  u20: invoice_approver
  u21: tenant_admin

Tenant t2:
  u17: viewer
  u30: invoice_approver
  u31: sod_exception_reviewer

Invoices:
  inv42: tenant=t1, createdBy=u17, status=submitted,
         amountMinor=3500000, version=12
  inv43: tenant=t1, createdBy=u18, status=submitted,
         amountMinor=1400000, version=6
  inv44: tenant=t2, createdBy=u30, status=submitted,
         amountMinor=1000000, version=3
  inv45: tenant=t1, createdBy=u17, status=cancelled,
         amountMinor=800000, version=4
~~~

Illustrative policy:

- Normal approve requires §invoice_approver§ role in the resource's tenant and actor ≠ creator.
- Rule §CREATOR_CANNOT_APPROVE_OWN_INVOICE§ is **assumed waivable** for transactions below policy threshold in approved circumstances.
- §tenant isolation§, account state, invoice state, action permission, and other hard rules are **non-waivable**.
- Exception is requested by requester, approved by independent reviewer; valid for one actor, one invoice, one action, one rule, one tenant.
- Exception has short TTL, max one use, MFA, and compensating controls; audited at grant and at use.
- §invoice.executePayment§ is never permitted using an exception meant for §invoice.approve§.

### Decision matrix

| Actor and operation | Outcome |
|---|---|
| u20 approves inv42 with proper permission, not creator | May PERMIT normal |
| u17 approves inv42 without exception | DENY per DSD |
| u17 approves inv42 with valid exception | May PERMIT exception |
| u17 uses inv42 exception to approve inv43 | DENY wrong resource |
| u17 uses t1 exception on t2's inv44 | DENY wrong tenant/role |
| u17 approves cancelled inv45 | DENY wrong state |
| u18 has exception but lacks approver permission | DENY |
| u17 self-approves own exception | DENY |
| u21 tenant_admin lacks reviewer permission | DENY |
| Expired or already used once exception | DENY |
| Exception attempts to waive a non-waivable rule | DENY |
| Approve exception used to execute payment | DENY wrong action |

Monetary thresholds, durations, and waiver forms in the example **are not mandatory rules across all systems**; real products must have business, security, and compliance sign-off.

## 8. Permissions per step

Can define:

~~~text
invoice.approve
sodException.request
sodException.approve
sodException.reject
sodException.revoke
sodException.view
sodException.audit
~~~

- Holding §invoice.approve§ does not grant permission to request exceptions for any user.
- Holding §sodException.request§ only lets you propose, **not grant usage rights**.
- Holding §sodException.approve§ lets you evaluate exceptions within scope, **not approve invoices directly**.
- Holding §sodException.revoke§ does not let you alter amount, tenant, or resource of an exception.
- Holding an ACTIVE exception does not supply a missing §invoice_approver§ role.

If a **JIT role assignment** is needed, that is a separate grant workflow with its own authorization/TTL/SoD, not an implicit side effect of an exception record.

## 9. Requesting an exception: scope must be specific

A request may contain:

~~~json
{
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "reason": "Backup approver unavailable during shift",
  "ticketId": "INC-12345"
}
~~~

Route and actor determine resource/scope:

~~~http
POST /tenants/t1/invoices/inv42/sod-exception-requests
~~~

Server loads the invoice and membership, then determines:

~~~text
actorId = authenticatedUser.id
tenantId = invoice.tenantId
resourceId = invoice.id
action = invoice.approve
ruleId = allowlisted catalog
maxUses = 1 per policy
startsAt / expiresAt = determined by server
policyVersion = currently active version
~~~

**Never accept** §actorId§, §tenantId§, §approvedBy§, §state=ACTIVE§, §maxUses=9999§, or §expiresAt=2099§ as client-decided authorization values.

The request must be rejected if the action/rule is non-waivable, the invoice belongs to another tenant, required reason/evidence is missing, the resource is in an invalid state, or the actor is suspended.

## 10. Independent reviewers and preventing self-approval

A reviewer approving an exception must:

1. Hold §sodException.approve§ permission in **the right tenant/scope**.
2. Not match the requester or the actor benefiting from the exception.
3. Not be a beneficiary or hold another conflict of interest per policy.
4. Not have been granted the role by the requester via a §changeRole§ vulnerability.
5. Have valid evidence/ticket and understand the rule proposed for waiver.
6. Satisfy step-up MFA or required assurance.
7. Not arbitrarily change target/action/rule after review.
8. Record identity and timestamp from authentication/server clock.

A dangerous pattern is **circular approval**: u17 approves u19's exception, and u19 approves u17's exception. Depending on risk, organizations may require reviewers from an independent team, multiple approvers, or conflict-of-interest checks.

Two different user IDs do not prove two independent humans if one person controls both accounts. When two-person integrity is required, add identity controls and account governance.

## 11. Compensating controls and their limits

The stronger the exception, the stronger the compensating controls needed:

| Control | Effect |
|---|---|
| **Independent pre-approval** | Challenges reason and scope before execution |
| **Fresh MFA/reauth** | Limits session abuse |
| **Resource-specific scope** | Prevents expanding to multiple invoices |
| **Short TTL** | Limits grant lifetime |
| **MaxUses = 1** | Prevents repeating the same exception |
| **Amount/field cap** | Limits financial or data impact |
| **Mandatory ticket + reason** | Provides business and investigative basis |
| **Real-time alert** | Immediately surfaces exception activity |
| **Post-use review** | Inspects outcomes and prevents recurrence |
| **Tamper-evident audit** | Preserves traceability |
| **Automatic revoke/expiry** | Avoids long-lived grants |

**Post-execution auditing does not replace pre-approval if policy or regulation requires an independent approver before the action.**

Exceptions must not be "persuaded" merely by a well-written §reason§ string; compensating conditions must be **verified by the reviewer and the system**.

## 12. Exception state machine

~~~mermaid
flowchart TD
  A[REQUESTED] --> B{Reviewer decides}
  B -- Rejected --> C[REJECTED]
  B -- Approved --> D[APPROVED]
  D --> E[ACTIVE]
  E --> F{Actor uses exact scope?}
  F -- No --> G[DENY]
  F -- Yes --> H[Transaction uses exception and action]
  H --> I[CONSUMED when uses exhausted]
  A --> J[CANCELLED or EXPIRED]
  D --> J
  E --> J
  E --> K[REVOKED]
  H --> L[Audit and post-use review]
  I --> L
~~~

| State | Meaning | Allows waiving SoD? |
|---|---|---|
| §REQUESTED§ | Not yet approved | No |
| §APPROVED§ | Reviewer approved, may await activation | Not necessarily; per workflow |
| §ACTIVE§ | Activated | Only while scope/TTL/usage/context match |
| §REJECTED§ | Rejected | No |
| §CANCELLED§ | Cancelled | No |
| §REVOKED§ | Revoked | No |
| §EXPIRED§ | Past expiration | No |
| §CONSUMED§ | Uses exhausted | No |

Every exception use must check **§now < expiresAt§** directly at the PDP/enforcement point; never depend on a cleanup job flipping state to EXPIRED.

An §APPROVED§ exception also must not be used automatically if policy requires a separate ACTIVE step or unfulfilled obligations remain.

## 13. PEP – PDP – PIP – PAP flow

~~~mermaid
flowchart TD
  A[Actor requests approve invoice] --> B[Authentication]
  B --> C[PEP identifies actor action object]
  C --> D[PIP loads invoice membership and exception]
  E[PAP supplies waivable rules and policy version] --> F[PDP checks hard constraints]
  D --> F
  F --> G{Hard constraints met?}
  G -- No --> H[DENY]
  G -- Yes --> I{Normal SoD met?}
  I -- Yes --> J[PERMIT normal]
  I -- No --> K{Valid exception?}
  K -- No --> H
  K -- Yes --> L[PERMIT exception with obligations]
  L --> M[Transaction action and consume]
  J --> N[Guarded normal transaction]
  M --> O[Audit decision and outcome]
  N --> O
  H --> O
~~~

**PEP** must block before side effects. **PDP** evaluates waivers only for registered rules, never relaxing hard constraints. **PIP** supplies invoice, membership, creator, exception, reviewer provenance, and MFA. **PAP** manages waivability, TTL, `maxUses`, amount thresholds, approval requirements, and policy versions.

A small service may combine these responsibilities in one backend; what is mandatory is that every API path, worker, and data mutation enforces the same policy.

## 14. Policy evaluation: waive only the designated condition

A testable design **separates non-waivable conditions from the SoD rule**:

~~~text
Step 1: Authenticate actor.
Step 2: Resolve action, resource, and tenant from validated request.
Step 3: Check action permission, membership, owner/scope,
        resource state, amount, and hard deny rules.
Step 4: If any hard condition fails -> DENY.
Step 5: If normal SoD passes -> PERMIT normal.
Step 6: If DSD/SSD rule is violated, identify exact ruleId.
Step 7: If ruleId is not in waivable catalog -> DENY.
Step 8: Load exception by actor/action/resource/tenant/ruleId.
Step 9: Check approval provenance, start/expiry, usage,
        amount/resource version, MFA, compensating controls.
Step 10: If satisfied -> PERMIT exception with consume/audit obligations.
Step 11: If facts missing -> DENY or STEP_UP_REQUIRED;
         never execute business action yet.
~~~

**Never put `if (exception) return PERMIT` at the top of the PDP.** That would let an exception bypass RBAC, tenant isolation, resource state, and high-priority deny rules.

An exception must be evaluated against the specific **subject – action – resource – context**. Having an approved exception for `invoice.approve` on `inv42` means nothing for `invoice.executePayment` or `inv43`.

## 15. TypeScript: subject, policy, and exception model

The example focuses on an invoice policy. Illustrative amounts use **integer minor currency units**, never floating-point numbers as financial basis; production must handle currencies and decimal/BigInt per contract.

~~~ts
type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "invoice_creator" | "invoice_approver"
      | "sod_exception_reviewer" | "tenant_admin" | "viewer";
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  currency: "VND";
  version: number;
};

type SodRule =
  | "CREATOR_CANNOT_APPROVE_OWN_INVOICE"
  | "PAYMENT_REQUIRES_TWO_INDEPENDENT_ACTORS";

type ExceptionState =
  | "REQUESTED" | "APPROVED" | "ACTIVE"
  | "REJECTED" | "CANCELLED" | "REVOKED"
  | "EXPIRED" | "CONSUMED";

type SodException = {
  id: string;
  actorId: string;
  requesterId: string;
  tenantId: string;
  action: "invoice.approve";
  resourceType: "invoice";
  resourceId: string;
  ruleId: SodRule;
  approvedBy: string | null;
  state: ExceptionState;
  startsAtMs: number;
  expiresAtMs: number;
  maxUses: number;
  usedCount: number;
  maxAmountMinor: number;
  expectedInvoiceVersion: number;
  policyVersion: string;
};

type SecurityContext = {
  tenantId: string;
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  compensatingControlsReady: boolean;
  exception: SodException | null;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  path: "NORMAL" | "EXCEPTION" | "NONE";
  reasonCode: string;
  policyVersion: string;
  exceptionId?: string;
};

const POLICY_VERSION = "sod-invoice-v4";
const MAX_MFA_AGE_MS = 5 * 60_000;

const WAIVABLE_RULES = new Set<SodRule>([
  "CREATOR_CANNOT_APPROVE_OWN_INVOICE"
]);

function outcome(
  effect: Decision["effect"],
  path: Decision["path"],
  reasonCode: string,
  exceptionId?: string
): Decision {
  return {
    effect, path, reasonCode,
    policyVersion: POLICY_VERSION,
    exceptionId
  };
}

function hasFreshMfa(
  verifiedAtMs: number | null,
  nowMs: number
): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MAX_MFA_AGE_MS;
}
~~~

**Note on data sources:** Actor comes from authentication; membership, invoice, and exception from DB/PIP; MFA timestamp from authentication service; `nowMs` from server; policy and `WAIVABLE_RULES` governed by PAP. TypeScript types do not replace runtime validation of client JSON.

Never accept `approvedBy` or `state=ACTIVE` from the request body as proof that a reviewer approved.

## 16. TypeScript: PDP evaluating normal and exception paths

~~~ts
function decideInvoiceApproval(
  actor: Subject,
  membership: Membership | null,
  invoice: Invoice,
  ctx: SecurityContext
): Decision {
  const deny = (reason: string) =>
    outcome("DENY", "NONE", reason);

  // Hard constraints - preserved on both normal and exception paths.
  if (actor.suspended) {
    return deny("ACCOUNT_SUSPENDED");
  }
  if (!membership?.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== invoice.tenantId ||
      invoice.tenantId !== ctx.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (membership.role !== "invoice_approver") {
    return deny("APPROVER_PERMISSION_REQUIRED");
  }
  if (invoice.status !== "submitted") {
    return deny("INVALID_INVOICE_STATE");
  }
  if (!Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor <= 0) {
    return deny("INVALID_AMOUNT");
  }

  // Normal path with no DSD conflict.
  if (invoice.createdBy !== actor.id) {
    return outcome(
      "PERMIT", "NORMAL", "NORMAL_SOD_SATISFIED"
    );
  }

  // Evaluate only one rule marked waivable by PAP.
  const rule: SodRule =
    "CREATOR_CANNOT_APPROVE_OWN_INVOICE";

  if (!WAIVABLE_RULES.has(rule)) {
    return deny("SOD_RULE_NON_WAIVABLE");
  }

  const ex = ctx.exception;
  if (!ex ||
      ex.state !== "ACTIVE" ||
      ex.actorId !== actor.id ||
      ex.requesterId !== actor.id ||
      ex.tenantId !== invoice.tenantId ||
      ex.action !== "invoice.approve" ||
      ex.resourceType !== "invoice" ||
      ex.resourceId !== invoice.id ||
      ex.ruleId !== rule ||
      ex.policyVersion !== POLICY_VERSION) {
    return deny("NO_MATCHING_ACTIVE_EXCEPTION");
  }
  if (!ex.approvedBy ||
      ex.approvedBy === actor.id ||
      ex.approvedBy === invoice.createdBy) {
    return deny("INDEPENDENT_EXCEPTION_APPROVAL_REQUIRED");
  }
  if (!Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(ex.startsAtMs) ||
      !Number.isFinite(ex.expiresAtMs) ||
      ctx.nowMs < ex.startsAtMs ||
      ctx.nowMs >= ex.expiresAtMs) {
    return deny("EXCEPTION_OUTSIDE_VALID_WINDOW");
  }
  if (!Number.isSafeInteger(ex.maxUses) ||
      ex.maxUses <= 0 ||
      !Number.isSafeInteger(ex.usedCount) ||
      ex.usedCount < 0 ||
      ex.usedCount >= ex.maxUses) {
    return deny("EXCEPTION_USAGE_LIMIT");
  }
  if (!Number.isSafeInteger(ex.maxAmountMinor) ||
      ex.maxAmountMinor <= 0 ||
      invoice.amountMinor > ex.maxAmountMinor ||
      invoice.version !== ex.expectedInvoiceVersion) {
    return deny("EXCEPTION_SCOPE_OR_VERSION_CHANGED");
  }
  if (!ctx.compensatingControlsReady) {
    return deny("COMPENSATING_CONTROLS_MISSING");
  }
  if (!hasFreshMfa(ctx.mfaVerifiedAtMs, ctx.nowMs)) {
    return outcome(
      "STEP_UP_REQUIRED", "NONE", "RECENT_MFA_REQUIRED"
    );
  }

  return outcome(
    "PERMIT", "EXCEPTION",
    "APPROVED_EXCEPTION_SCOPE_MATCH",
    ex.id
  );
}
~~~

### Key guarantees

1. Actor must hold `invoice_approver` role in the right tenant.
2. Invoice must be `submitted` with a valid amount.
3. If actor is not the creator, use the normal path without consuming any exception.
4. If actor is the creator, only a rule marked waivable is evaluated.
5. Exception must match **actor, action, rule, resource, tenant, and policy version**.
6. Reviewer must not be the actor/creator.
7. Exception must be ACTIVE, within validity window, and under usage limit.
8. Invoice amount and revision must not change beyond approved scope.
9. MFA and compensating controls must be ready.
10. `STEP_UP_REQUIRED` is not PERMIT; the PEP must not update the invoice yet.

**Intentional limitation:** the sample function checks `approvedBy` differs from actor, **but does not itself prove the real reviewer held permission, was assigned, had no conflict of interest, and had valid MFA when granting the exception**. That must be enforced in the approval workflow and rechecked when policy requires. Nor may a client-constructed exception record replace an authoritative source.

## 17. PDP unit tests and handling invalid data

~~~ts
const now = 1_800_000_000_000;
const actor: Subject = { id: "u17", suspended: false };
const membership: Membership = {
  userId: "u17", tenantId: "t1",
  role: "invoice_approver", active: true
};
const invoice: Invoice = {
  id: "inv42", tenantId: "t1", createdBy: "u17",
  status: "submitted", amountMinor: 3_500_000,
  currency: "VND", version: 12
};
const exception: SodException = {
  id: "ex42", actorId: "u17",
  requesterId: "u17", tenantId: "t1",
  action: "invoice.approve",
  resourceType: "invoice", resourceId: "inv42",
  ruleId: "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  approvedBy: "u19", state: "ACTIVE",
  startsAtMs: now - 10_000,
  expiresAtMs: now + 900_000,
  maxUses: 1, usedCount: 0,
  maxAmountMinor: 5_000_000,
  expectedInvoiceVersion: 12,
  policyVersion: POLICY_VERSION
};
const ctx: SecurityContext = {
  tenantId: "t1", nowMs: now,
  mfaVerifiedAtMs: now - 60_000,
  compensatingControlsReady: true,
  exception
};

expect(decideInvoiceApproval(
  actor, membership, invoice, ctx
).effect).toBe("PERMIT");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: null }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, resourceId: "inv43" } }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, approvedBy: "u17" } }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, mfaVerifiedAtMs: null }
).effect).toBe("STEP_UP_REQUIRED");

expect(decideInvoiceApproval(
  actor, membership,
  { ...invoice, tenantId: "t2" }, ctx
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, { ...membership, role: "viewer" },
  invoice, ctx
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, usedCount: 1 } }
).effect).toBe("DENY");
~~~

These tests check the **PDP**. Integration tests must still verify endpoints, DB transactions, workers, audits, and concurrent usage.

## 18. APIs for requesting and approving exceptions

Separate endpoints:

~~~http
POST /tenants/t1/invoices/inv42/sod-exception-requests
Content-Type: application/json

{
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "reason": "Shift lacks independent checker",
  "ticketId": "INC-12345"
}
~~~

~~~http
POST /tenants/t1/sod-exceptions/ex42/approve
Content-Type: application/json

{"reviewNote": "Reviewed justification and limits"}
~~~

For the exception-approval API, the PEP must check:

- Reviewer is authenticated, active, and holds `sodException.approve` in the exact tenant/scope.
- Reviewer is independent from requester, actor, beneficiary, and other conflicts defined by policy.
- Exception is `REQUESTED`, rule is waivable, and resource/action/version remain valid.
- Evidence, ticket, business impact, and compensating-control plan are verified.
- Reviewer satisfies MFA freshness, and approval records provenance.
- TTL, `maxUses`, and amount limit are set by **server/policy**.
- Transaction guards the state transition and audits both decision and outcome.

Never accept:

~~~json
{
  "approvedBy": "u19",
  "state": "ACTIVE",
  "maxUses": 999,
  "expiresAt": "2099-01-01T00:00:00Z",
  "tenantId": "t2"
}
~~~

as authority values from the client. Nor can a reviewer simply choose any `actorId` or `resourceId` at approval time to change the beneficiary of an exception.

## 19. SQL: storing exceptions with explicit structure

PostgreSQL example:

~~~sql
CREATE TABLE sod_exceptions (
  id                          text PRIMARY KEY,
  tenant_id                   text NOT NULL,
  actor_id                    text NOT NULL,
  requester_id                text NOT NULL,
  resource_type               text NOT NULL,
  resource_id                 text NOT NULL,
  action                      text NOT NULL,
  rule_id                     text NOT NULL,
  state                       text NOT NULL
    CHECK (state IN (
      'REQUESTED','APPROVED','ACTIVE','REJECTED',
      'CANCELLED','REVOKED','EXPIRED','CONSUMED'
    )),
  approved_by                 text NULL,
  reason                      text NOT NULL,
  ticket_id                   text NOT NULL,
  starts_at                   timestamptz NOT NULL,
  expires_at                  timestamptz NOT NULL,
  max_uses                    integer NOT NULL CHECK (max_uses > 0),
  used_count                  integer NOT NULL DEFAULT 0
    CHECK (used_count >= 0),
  max_amount_minor            bigint NOT NULL CHECK (max_amount_minor > 0),
  expected_invoice_version    bigint NOT NULL,
  policy_version              text NOT NULL,
  created_at                  timestamptz NOT NULL DEFAULT now(),
  approved_at                 timestamptz NULL,
  revoked_at                  timestamptz NULL,
  CHECK (starts_at < expires_at),
  CHECK (used_count <= max_uses),
  CHECK (approved_by IS NULL OR approved_by <> actor_id),
  CHECK (approved_by IS NULL OR approved_by <> requester_id)
);

CREATE INDEX ix_sod_exception_scope
  ON sod_exceptions (
    tenant_id, actor_id, action, resource_type, resource_id
  );
~~~

**Schema is illustrative only**: production needs foreign keys, tenant-scoped keys, constrained action/rule sets, reviewer assignments, policy versions, append-only auditing, and proper DB privileges. `CHECK` constraints cannot verify the reviewer's MFA or authority at approval time.

### Why not store exceptions on the user?

~~~sql
-- Anti-pattern: overly broad, no object/TTL/reviewer.
ALTER TABLE users ADD COLUMN bypass_sod boolean;
~~~

`bypass_sod=true` opens every transaction, tenant, or action the user invokes, violating **least privilege**. Store exceptions with narrow scope, separate approval, and clear history.

## 20. SQL: guarded exception approval

An illustrative query checking reviewer role, tenant, state, and exact rule:

~~~sql
-- $1 exceptionId, $2 reviewerId from authentication
-- $3 verified tenantId
UPDATE sod_exceptions AS e
SET state = 'ACTIVE',
    approved_by = $2,
    approved_at = CURRENT_TIMESTAMP
FROM invoices AS inv
WHERE e.id = $1
  AND e.tenant_id = $3
  AND e.state = 'REQUESTED'
  AND e.action = 'invoice.approve'
  AND e.rule_id = 'CREATOR_CANNOT_APPROVE_OWN_INVOICE'
  AND e.resource_type = 'invoice'
  AND e.actor_id = e.requester_id
  AND e.actor_id <> $2
  AND e.requester_id <> $2
  AND e.starts_at <= CURRENT_TIMESTAMP
  AND e.expires_at > CURRENT_TIMESTAMP
  AND e.used_count = 0
  AND e.max_uses = 1
  AND inv.id = e.resource_id
  AND inv.tenant_id = e.tenant_id
  AND inv.status = 'submitted'
  AND inv.created_by = e.actor_id
  AND inv.version = e.expected_invoice_version
  AND inv.amount_minor > 0
  AND inv.amount_minor <= e.max_amount_minor
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $2
      AND m.tenant_id = e.tenant_id
      AND m.role = 'sod_exception_reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING e.id, e.state, e.approved_by;
~~~

**Limitations:** This SQL does not check reviewer MFA, verified tickets, conflicts of interest, or policy-approved thresholds. Those conditions must be enforced by PEP/PDP and bound to the transaction. Nor does the query prevent all races with roles/memberships revoked in concurrent transactions; use isolation/locking matched to requirements.

If `RETURNING` yields zero rows, the exception is **not ACTIVE**. Never write a false audit claiming approval completed.

## 21. TOCTOU and atomic exception consumption

A common bug:

~~~text
T0: API A reads ex42 ACTIVE, usedCount=0.
T1: API B also reads ex42 ACTIVE, usedCount=0.
T2: Both execute invoice approval.
T3: ex42 is used beyond maxUses=1.
~~~

This is **TOCTOU**. For single-use exceptions, **check, execute, and consume** under the same transaction or an equivalent synchronization guarantee.

Illustrative SQL sequence:

~~~sql
BEGIN;

-- 1. Lock the exception and the invoice it protects.
SELECT e.id, e.state, e.used_count, e.max_uses,
       e.actor_id, e.tenant_id, e.action,
       e.rule_id, e.resource_id,
       e.starts_at, e.expires_at,
       e.approved_by, e.policy_version,
       e.expected_invoice_version, e.max_amount_minor,
       inv.created_by, inv.status, inv.version, inv.amount_minor
FROM sod_exceptions AS e
JOIN invoices AS inv
  ON inv.id = e.resource_id
 AND inv.tenant_id = e.tenant_id
WHERE e.id = $1
FOR UPDATE OF e, inv;

-- 2. Service rechecks all hard constraints, policy
--    waivability, actor authorization, reviewer provenance,
--    MFA, and compensating controls.
--    If any check fails: ROLLBACK.

-- 3. Transition business state only in exact scope.
UPDATE invoices AS inv
SET status = 'approved',
    approved_by = $2,
    approved_at = CURRENT_TIMESTAMP,
    version = inv.version + 1
FROM sod_exceptions AS e
WHERE e.id = $1
  AND e.actor_id = $2
  AND e.tenant_id = inv.tenant_id
  AND e.resource_id = inv.id
  AND e.action = 'invoice.approve'
  AND e.rule_id = 'CREATOR_CANNOT_APPROVE_OWN_INVOICE'
  AND e.state = 'ACTIVE'
  AND e.starts_at <= CURRENT_TIMESTAMP
  AND e.expires_at > CURRENT_TIMESTAMP
  AND e.used_count < e.max_uses
  AND e.approved_by IS NOT NULL
  AND e.approved_by <> $2
  AND inv.created_by = $2
  AND inv.status = 'submitted'
  AND inv.version = e.expected_invoice_version
  AND inv.amount_minor > 0
  AND inv.amount_minor <= e.max_amount_minor
RETURNING inv.id;

-- If UPDATE does not return exactly one row: ROLLBACK.

-- 4. Consume the exact exception.
UPDATE sod_exceptions
SET used_count = used_count + 1,
    state = CASE
      WHEN used_count + 1 >= max_uses THEN 'CONSUMED'
      ELSE 'ACTIVE'
    END
WHERE id = $1
  AND state = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP
  AND used_count < max_uses
RETURNING id, state, used_count;

-- If UPDATE does not return exactly one row: ROLLBACK.
-- Write appropriate audit/outbox within the same transaction.
COMMIT;
~~~

This is a **sequence with application checks and control between statements**, not a verbatim SQL script that guarantees security on its own. If the service skips step 2, the queries are insufficient: they do not verify actor roles, MFA, reviewer authority, policy hard constraints, or data sources outside the DB.

### Invariants to verify

- No new `invoice.status=approved` without consuming the used exception.
- No wasted exception use when the business transition fails.
- Never exceed `maxUses` under concurrent requests.
- Never apply an exception across mismatched action, tenant, actor, rule, resource, or version.
- Never allow use if the exception is revoked/expired before commit.
- Emit `APPLIED` audit only after the transaction succeeds.
- External side effects outside the DB require **outbox, idempotency, and reconciliation** where appropriate.

**Using an idempotency key does not replace authorization.** Even on a retry, if permissions were revoked or the exception is no longer valid, the workflow must obey the published security contract.

## 22. SSD exceptions and temporary role elevation

If the system has an SSD rule:

~~~text
Do not simultaneously grant:
  invoice_creator
  invoice_approver
to the same user/tenant
~~~

then granting an extra approver role is **an authorization change**, not an ordinary metadata edit.

If the SSD rule is **non-waivable**, any request creating the conflicting role combination is DENIED. If the rule permits temporary exceptions:

1. Require dedicated role-management permission and independent approval.
2. Role grant has tenant/project/action scope and TTL.
3. Forbid requester from self-granting.
4. Never grant wildcard/global admin when only specific invoice approval is needed.
5. DSD may still forbid **self-approving an invoice one created**.
6. Refresh or revoke caches/role claims properly.
7. Audit grant, expiry, usage, and review.

**Holding the approver role does not waive DSD.** SSD exceptions and DSD transaction waivers must be managed separately rather than merged into one flag.

## 23. Break-glass and service accounts

**Break-glass** is a **predefined** emergency access path usable for service recovery, not a license to skip all SoD.

A workflow may require:

- Activator holds `emergencyAccess.activate` in the exact scope.
- Ticket/incident has valid emergency severity.
- MFA/reauth, session monitoring, and short TTL.
- Independent pre-approval whenever feasible; post-review is only supplementary per policy.
- Non-waivable hard constraints remain enforced.
- Immediate alerts, automatic revocation, post-incident review.
- Never use break-glass as an everyday operational tool.

### Workers and confused deputy

A service account allowed to modify multiple invoices can be manipulated by a low-privilege user via a queue:

~~~text
T0: u17 receives exception ex42 for inv42.
T1: Approve job is enqueued.
T2: ex42 is revoked.
T3: Worker uses old PERMIT and approves inv42.
~~~

To prevent **confused deputy**, the worker must authenticate service identity and **specific delegation/operation**, checking the exception and current resource at execution time per policy; never let queue payloads manufacture roles, reviewers, or exception state.

If permission was committed as an immutable approval artifact valid under policy, define its semantics, expiration, and revocation clearly; never reuse an old PERMIT indefinitely.

## 24. Secondary APIs, caching, and policy versions

| Path | Common mistake | Prevention |
|---|---|---|
| REST approve | `ignoreSod=true` | Reject/ignore bypass flags |
| GraphQL mutation | Resolver skips PDP | Shared PEP/domain policy |
| Legacy PATCH status | Writes `approved` directly | Field-level allowlist, workflow commands |
| Admin console | Admin skips SoD | Dedicated permissions, SoD on admins too |
| Batch approve | One exception applied to many records | Scope and consume per object |
| Internal gRPC | Trusts internal network alone | Workload identity + authorization |
| Async worker | Uses stale snapshot | Recheck and transaction |
| DB maintenance | Direct writes without audit | DB roles/change process |
| Permission cache | Reuses exception after revoke | Revision/invalidation/recheck |
| Event consumer | Trusts message `approved=true` | Verify source, current state, provenance |

A flawed cache key:

~~~text
allow[userId, invoice.approve] = true
~~~

fails to distinguish invoice, tenant, rule, exception state, expiry, and policy version.

Even when the cache key contains all right attributes, **single-use exceptions must never be consumed from a final ALLOW cache**. Always lock/consume and inspect current state to prevent replay.

When PAP updates policy v4 to v5 and marks a rule non-waivable, v4 exceptions must be rejected or migrated/re-approved under an authoritative policy decision, **never silently retaining old rights**.

## 25. Auditing, monitoring, and post-use review

An exception-approval event may record:

~~~json
{
  "eventType": "authorization.sod_exception_approved",
  "exceptionId": "ex42",
  "tenantId": "t1",
  "actorId": "u17",
  "requesterId": "u17",
  "reviewerId": "u19",
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "action": "invoice.approve",
  "resourceId": "inv42",
  "policyVersion": "sod-invoice-v4",
  "maxUses": 1,
  "decision": "PERMIT",
  "stateAfter": "ACTIVE"
}
~~~

When used:

~~~json
{
  "eventType": "authorization.sod_exception_consumed",
  "exceptionId": "ex42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "invoice.approve",
  "resourceId": "inv42",
  "decisionPath": "EXCEPTION",
  "decisionEffect": "PERMIT",
  "enforcementResult": "APPLIED",
  "usageBefore": 0,
  "usageAfter": 1,
  "correlationId": "req-approve-inv42"
}
~~~

**Decision differs from outcome.** If PDP returns PERMIT yet SQL fails to update the invoice due to conflict, log `CONFLICT`/`NOT_APPLIED`; never emit a false `APPLIED` event.

Monitoring should look for:

- Actors/reviewers repeatedly requesting or granting exceptions.
- Unusual reviewer–requester pairs approving each other back and forth.
- High concentration of exceptions on a rule, tenant, or resource.
- Timing correlation between role changes and waiver requests.
- Exception usage right near expiration or attempts exceeding `maxUses`.
- High-value exceptions or exceptions on restricted data.
- Discrepancies between exception usage and business outcomes.
- Exceptions missing timely post-use review/closure.

**Post-use review** should conclude whether the justification was genuine, scope was respected, compensating controls worked, and backup reviewers can replace exceptions in the future.

Do not log access tokens, MFA secrets, payment credentials, or full sensitive payloads in audits. Audit read access also needs tenant/scope isolation.

## 26. SoD exception test matrix

| Test case | Outcome |
|---|---|
| Approver is not creator, valid tenant/state | PERMIT normal |
| Creator self-approves, no exception | DENY |
| Creator has ACTIVE exception in exact scope | May PERMIT exception |
| Actor lacks `invoice.approve` | DENY despite exception |
| Actor is suspended | DENY |
| Membership does not belong to invoice's tenant | DENY |
| Invoice in t2 while exception is in t1 | DENY |
| Invoice is cancelled/approved | DENY |
| Amount exceeds exception cap | DENY |
| Exception action differs from `invoice.approve` | DENY |
| Exception `resourceId` mismatch | DENY |
| Wrong exception `ruleId` | DENY |
| Non-waivable rule | DENY |
| Exception only REQUESTED or APPROVED not yet active | DENY |
| Exception REJECTED/CANCELLED/REVOKED | DENY |
| Exception expired or not yet started | DENY |
| `usedCount` already equals `maxUses` | DENY |
| Old invalid `policyVersion` | DENY |
| `approvedBy` matches actor/requester | DENY |
| Reviewer lacks role/tenant scope | Cannot activate |
| Reviewer suspended before approval | Cannot activate |
| Reviewer MFA expired | STEP_UP_REQUIRED |
| Actor MFA expired at use time | STEP_UP_REQUIRED |
| Compensating controls incomplete | DENY |
| `Invoice.version` differs from exception | DENY |
| Client sends `ignoreSod=true` | Never produces PERMIT |
| Client sends `approvedBy` and `state=ACTIVE` | Untrusted |
| Exception ex42 used on inv43 | DENY |
| Two requests use ex42 concurrently | At most one business transition |
| Invoice update fails | Exception not consumed |
| Exception revoked before worker executes | Never executes against policy |
| Policy/PIP failure | Never fail-open |
| GraphQL/legacy approve paths | Must enforce same policy |
| Batch of multiple invoices, one exception | Never applied to other items |
| Audit PERMIT yet DB conflicts | Outcome CONFLICT, not APPLIED |
| Normal SoD passes yet broken exception exists | May PERMIT normal if hard conditions hold |

**Run integration tests** across controller, database, queue/worker, read-only replicas, and audit. On DENY or STEP_UP_REQUIRED, verify **DB is unchanged, no payment event is emitted, and zero side effects occur**.

## 27. Practice exercise

Suppose tenant t1 has:

~~~text
u17: invoice_creator + invoice_approver
u19: sod_exception_reviewer
u20: invoice_approver
u30: approver in t2, not in t1

inv42: tenant=t1, creator=u17,
       status=submitted, amountMinor=3500000, version=12
inv43: tenant=t1, creator=u17,
       status=cancelled, amountMinor=1000000, version=3

ex42: actor=u17, tenant=t1, action=invoice.approve,
      resource=inv42, rule=CREATOR_CANNOT_APPROVE_OWN_INVOICE,
      reviewer=u19, state=ACTIVE, maxUses=1, usedCount=0,
      amountCap=5000000, expectedVersion=12,
      expires in 15 minutes
~~~

**Questions:**

1. Why prefer u20 approving inv42 over letting u17 self-approve?
2. Should client-sent `ignoreSod=true` ever be trusted?
3. If ex42 exists yet the actor lost the approver role, can they approve?
4. If inv42 moves to `cancelled`, does ex42 still allow approving?
5. If ex42 is used on inv43, why is it DENIED?
6. Why must reviewer u19 not be requester u17?
7. Do two different account IDs suffice to prove two independent people?
8. If the reviewer sets `approvedBy=u19` in JSON, what must the server do?
9. Why are `ruleId` and `policyVersion` needed?
10. The rule becomes non-waivable in v5; how should v4's ex42 be handled?
11. If u17's MFA expired, can approval proceed first and challenge afterward?
12. If ex42 expired yet cleanup hasn't run, can it still be used?
13. What risk arises if two parallel requests try using ex42?
14. If updating the invoice succeeds yet updating `usedCount` fails, what must happen?
15. When a worker runs after ex42 was revoked, what must it check?
16. Does tenant admin automatically carry exception-reviewer authority?
17. Why does an idempotency key not replace authorization?
18. Does post-review replace mandatory pre-transaction approval?
19. Does an exception covering all t1 invoices for one year satisfy least privilege?
20. If PDP returns PERMIT yet SQL conflicts, what does the audit record?
21. Holding both creator and approver roles while approving someone else's invoice—is a DSD waiver needed?
22. Does an SoD exception allow executing `payment.execute`?
23. When are temporary role grants and DSD waivers two separate issues?
24. If a team requests exceptions daily, how should the system improve?

### Suggested answers

1. An independent reviewer **preserves SoD**, carrying less risk than a waiver.
2. **No**; clients never grant exceptions.
3. **No**; exceptions do not grant role/action permissions.
4. **No**; state hard constraints still apply.
5. The exception applies only to inv42, not inv43.
6. The reviewer must be independent from the actor benefiting from the exception.
7. Not yet; identity governance checks are needed when two-person integrity is required.
8. Reject/ignore server-managed fields; reviewer identity comes from authentication.
9. To waive the exact rule and block waivers matching the wrong policy or changed rules.
10. Deny or run formal migration/re-approval; never silently honor old exceptions.
11. **No**; step-up and re-evaluation must occur before any side effect.
12. **No**; expiration is checked immediately by PDP/PEP.
13. Double consumption or duplicate side effects without locking.
14. **ROLLBACK** the entire transaction.
15. Recheck exception state, resource, actor, and policy before commit.
16. No; tenant admin differs from exception reviewer permission.
17. Idempotency prevents duplicates, not prove authorization.
18. No, if policy mandates pre-approval.
19. No, scope and duration are far too broad.
20. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED.
21. No, if DSD only forbids self-approval and hard conditions pass.
22. No; that is a separate action.
23. Temporary role grants address only SSD/permissions; per-invoice DSD must still be checked.
24. Review staffing, backup checkers, workflows, automation, and SoD policy.

## 28. SOD exception implementation checklist

- [ ] SoD rules clearly classified into SSD/DSD, waivable, and non-waivable.
- [ ] Prioritize finding an independent backup reviewer before considering a waiver.
- [ ] Never accept `ignoreSod` or client-supplied reviewer/state/TTL as authority.
- [ ] Separate request/approve/revoke/audit permissions; deny by default.
- [ ] Verify actor, reviewer, and resource/tenant from trusted sources.
- [ ] Reviewer independent from requester, exception-benefiting actor, and beneficiary per policy.
- [ ] Exception specifies exact actor, action, `resourceId`, tenant, `ruleId`, and `policyVersion`.
- [ ] Short TTL, low `maxUses`, amount cap, resource version, and clear reason/ticket.
- [ ] Enforce MFA, compensating controls, alerts, and post-use review.
- [ ] Keep action roles, tenant/object, state, and hard constraints intact on the exception path.
- [ ] Unactivated, expired, revoked, or exhausted exceptions never produce PERMIT.
- [ ] PEP protects REST, GraphQL, gRPC, admin APIs, batch, workers, and legacy updates.
- [ ] Consume exceptions atomically with the business transition or equivalent mechanism.
- [ ] Transactions protect against TOCTOU, concurrent consumption, retries, and idempotency issues.
- [ ] Workers/caches recheck state, revision, policy version, and permission revocations.
- [ ] Audits separate reviewer approval, PDP decision, exception consumption, and business outcome.
- [ ] Test negative cases: self-approval, cross-tenant, non-waivable, expired, races, stale state.
- [ ] Never allow temporary role grants or break-glass to expand scope beyond policy.
- [ ] Track recurring exceptions to improve processes and staffing.
- [ ] Never use exceptions to legitimize violations of non-waivable controls.

**Key takeaway:** **An SOD exception is not a switch to turn off authorization.** It is a **narrow, independently reviewed, policy-governed, evidenced waiver** applied only to waivable rules within exact **subject – action – resource – context**. The server must check all hard constraints, validity windows, usage counts, and consistency, then **consume the exception atomically alongside the real transaction**, backed by auditing and post-use review.
