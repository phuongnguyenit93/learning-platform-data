# How Policies Make Decisions

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a **policy** transforms information about **subject, action, resource, and context** into an enforceable decision.
2. Distinguish the steps of **finding applicable policies**, **evaluating conditions**, **resolving conflicts**, **default deny**, and **enforcing the decision**.
3. Understand how **PEP, PDP, PIP, and PAP** coordinate, as well as the roles of RBAC, ABAC, object-level permissions, and tenant boundaries.
4. Read and implement transparent, testable policy examples, and identify spots prone to over-permissioning.
5. Build test matrices, audit logs, and safe policy-update workflows.

## 1. A Policy Is a Set of Rules to Answer a Specific Question

**Authentication** verifies who a request represents. **Authorization** verifies whether that subject **is allowed** to perform an action on a resource in the current context. A valid login session or JWT alone does not guarantee permission to read, edit, approve, or delete an object.

An **authorization policy** is a set of rules describing **when to permit and when to deny**. Rules can be based on:

- **RBAC:** the user's role, such as `approver` or `viewer`, usually scoped to a tenant or organization.
- **ABAC:** attributes of the subject, resource, operation, and context, such as approval limits, voucher status, time, or risk.
- **Object-level permissions (ACL / relationships):** permissions on **a specific record**, such as document owner or explicitly shared recipients.
- **Tenant boundaries:** whether the subject holds valid membership and which tenant the resource belongs to.

For example, in a multi-company accounting system: **Is Lan allowed to approve expense voucher `inv-82` for company A?** The answer comes not from Lan's name or the fact that Lan logged in, but from policies combining her role in A, voucher status, approval limit, creator/approver relationship, and transaction-freeze conditions.

An authorization decision request can be viewed as:

```text
authorize(subject, action, resource, context) -> decision

subject  = Lan, member of tenant A, role approver, limit 25 million
action   = invoice:approve
resource = inv-82, tenant A, 18 million, pending, created by Minh
context  = tenant A selected, transaction not frozen
decision = PERMIT (if all applicable conditions are met)
```

**Decision** and **enforcement** are two separate steps: a policy may return `PERMIT`, yet only the API/service executing the action after receiving and validating the result actually protects the data.

## 2. Which Inputs Does a Decision Need, and Which Sources Are Trusted?

| Component | Example attributes | Typical trusted source |
| --- | --- | --- |
| **Subject** | `subject.id`, whether account is suspended, tenant membership, role, limit | Verified session/token; account and membership databases read by the server |
| **Action** | `invoice:read`, `invoice:approve`, `invoice:cancel` | Fixed action handled by the endpoint/service; do not use a self-declared `action` in the body to alter permissions |
| **Resource** | `invoice.id`, `tenantId`, `createdBy`, `amount`, `status`, `frozen` | Real record loaded from the DB within a verified tenant scope |
| **Context** | Active tenant, time, device, session, temporary lock flag, environment | Combination of request metadata with server-side verification and policy state |

Two critical principles:

**First, attributes used to grant permissions must be verified.** A client can send `tenantId=A`, `role=admin`, or `ownerId=Lan`, but those are merely raw inputs. The server must verify that the user actually belongs to tenant A, holds that role, and that the resource actually belongs to the selected tenant. An `X-Tenant-Id` header does not prove membership.

**Second, checks must bind to the real object.** Having `invoice:approve` does not mean permission to approve every invoice. When handling an ID from a URL, the server must load the exact object and verify its tenant, status, and attributes. Checking only the role and then fetching by client-supplied ID exposes the system to **BOLA/IDOR (Broken Object Level Authorization / Insecure Direct Object Reference)**.

An object can legitimately be shared across tenants, but that requires **explicit sharing rules** and verified relationship data. Never create implicit exceptions by skipping tenant checks.

## 3. Decision Flow from Request to Action

An execution flow can be described as follows:

```mermaid
flowchart TD
    A[Client requests operation] --> B[PEP: authenticate and identify action]
    B --> C{Valid identity?}
    C -->|No| U[401 / reject]
    C -->|Yes| D[PIP: load membership, resource, attributes]
    D --> E{Resource and tenant valid?}
    E -->|No| N[403 or 404 per policy]
    E -->|Yes| F[PDP: find and evaluate rules]
    F --> G[Resolve conflicts and default deny]
    G --> H{Final decision}
    H -->|DENY| I[PEP denies and logs]
    H -->|PERMIT| J[PEP enforces attached conditions]
    J --> K[Execute operation with DB guards]
    K --> L[Return result and audit]
```

Common architectural components:

| Abbreviation | Name | Responsibility |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Interception point that requests a decision and **enforces** `PERMIT`/`DENY`; typically in controllers, services, or the data layer |
| **PDP** | Policy Decision Point | Evaluates policy over verified data; returns the decision and reason codes |
| **PIP** | Policy Information Point | Supplies attributes needed for the decision, such as tenant role, ACLs, transaction status |
| **PAP** | Policy Administration Point | Where policies are managed, reviewed, versioned, and published |

The flow typically has eight steps:

1. **Identify subject:** verify session/token, expiration, and identity bindings. If unauthenticated or invalid, APIs typically return `401`.
2. **Determine business action:** select the exact permission the endpoint requires, e.g., `invoice:approve`, rather than relying solely on the HTTP method.
3. **Load resource and scope:** fetch the object by ID and selected tenant; verify membership. Out-of-scope objects may be represented as `404` to avoid disclosing existence.
4. **Gather attributes:** fetch tenant role, limits, owner/creator, status, ACLs, and context from trusted sources.
5. **Evaluate rules:** assess rules whose conditions match the request.
6. **Combine results:** handle multiple applicable rules, permit/deny conflicts, or the case where no rule matches.
7. **Enforce:** execute the operation only if the final result is `PERMIT`; apply any additional obligations required by policy.
8. **Record:** store the decision, policy version, and actual execution outcome for auditing and debugging.

**HTTP note:** `401` usually indicates missing valid authentication; `403` usually indicates insufficient authorization. `404` can be chosen to hide the existence of forbidden resources. Information-disclosure policy must be consistent; HTTP status codes cannot replace permission checks.

## 4. How Do Rules Match? Which Rule Wins?

A **rule** typically has a name/ID, target scope, `when` condition, and `effect`. In this simple model, a rule returns `PERMIT` or `DENY` if its condition matches; otherwise it returns `NOT_APPLICABLE`.

Suppose the request is to approve an expense voucher, with the following rules:

| ID | Condition | Effect if matched | Meaning |
| --- | --- | --- | --- |
| `G1` | Subject is unauthenticated, suspended, lacks active tenant membership, or voucher belongs to another tenant | `DENY` | Mandatory guardrail, never bypassed |
| `D1` | Voucher is frozen (`frozen=true`) | `DENY` | Blocks operation regardless of user permissions |
| `D2` | Approver is also the voucher creator | `DENY` | Separation of duties |
| `P1` | `action=invoice:approve`; tenant role is `approver`; voucher is `pending`; amount is within limit | `PERMIT` | Permits under business conditions |
| Default | No permit rule matches | `DENY` | Does not implicitly open access for undefined requests |

The **combining algorithm** must be stated clearly. For example, using **deny-overrides**: if at least one matching deny rule applies, the final decision is `DENY`, even if a permit rule also matches. If no deny rule applies and at least one permit rule matches, the decision is `PERMIT`. If no rule applies, the decision is `DENY`.

```text
Rule results               Decision under deny-overrides
-----------------------------------------------------
PERMIT, NOT_APPLICABLE     PERMIT
PERMIT, DENY               DENY
DENY                       DENY
NOT_APPLICABLE             DENY (default)
Error/missing required data DENY (fail closed)
```

Rule authoring order should not accidentally become the grant order. If using a "first-applicable rule wins" mechanism, document and test precedence explicitly. Other algorithms such as permit-overrides or first-applicable can be useful in different problems, but they are **not equivalent** to deny-overrides: picking the wrong algorithm changes effective permissions.

In some policy engines, **internal** evaluation results can include `NOT_APPLICABLE` and `INDETERMINATE` (unable to evaluate due to errors or missing data). Neither is a reason for the server to grant access. At the enforcement boundary, a safe default maps cases where permission cannot be confirmed to **deny**, while logging an appropriate reason and alert.

### Decision Trace Example

Suppose Lan has an `approver` membership in tenant A with a **25 million VND** limit. Voucher `inv-82` belongs to tenant A, is `pending`, has amount **18 million VND**, was created by Minh, and has `frozen=false`.

1. G1 does not block: Lan is authenticated, membership is active, and voucher belongs to A.
2. D1 does not match: voucher is not frozen.
3. D2 does not match: Lan is not the creator.
4. P1 matches: right action, right role, right state, and within limit.
5. PDP returns `PERMIT`; PEP proceeds with approval only while preserving write-time safety conditions.

If the voucher changes to `frozen=true`, both **D1 and P1** can match, yet the final result is **`DENY`**. If the amount increases to 35 million, P1 no longer matches and the result is also **`DENY`**. If Lan switches to tenant B and tries to approve `inv-82` in A, guardrail G1 denies before checking the limit.

## 5. TypeScript Example: A Deny-by-Default Policy Decision Point

The following example simulates the approval rules above. `Subject`, `Membership`, and `Invoice` **must be loaded by the server from trusted sources**, never constructed directly from client-sent `role`, `approvalLimit`, or `frozen` fields. Limits and amounts are represented as **integer VND or smallest currency units** to avoid floating-point inaccuracies.

```ts
type Role = "viewer" | "approver";
type Effect = "PERMIT" | "DENY";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimit: number; // Integer in agreed currency units.
};

type Subject = {
  id: string;
  suspended: boolean;
  memberships: Record<string, Membership | undefined>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  amount: number;
  status: "draft" | "pending" | "approved";
  frozen: boolean;
};

type AuthorizationRequest = {
  subject: Subject | null;
  action: string;
  invoice: Invoice;
  activeTenantId: string;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  matchedRule?: string;
};

type Facts = {
  subject: Subject;
  membership: Membership;
  invoice: Invoice;
};

type Rule = {
  id: string;
  effect: Effect;
  matches: (facts: Facts) => boolean;
};

const POLICY_VERSION = "invoice-approval-v1";

const rules: Rule[] = [
  {
    id: "D1_FROZEN",
    effect: "DENY",
    matches: ({ invoice }) => invoice.frozen,
  },
  {
    id: "D2_SELF_APPROVAL",
    effect: "DENY",
    matches: ({ subject, invoice }) => invoice.createdBy === subject.id,
  },
  {
    id: "P1_APPROVER_WITHIN_LIMIT",
    effect: "PERMIT",
    matches: ({ membership, invoice }) =>
      membership.role === "approver" &&
      invoice.status === "pending" &&
      invoice.amount <= membership.approvalLimit,
  },
];

function decide(
  effect: Effect,
  reason: string,
  matchedRule?: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION, matchedRule };
}

function authorizeInvoice(request: AuthorizationRequest): Decision {
  const { subject, action, invoice, activeTenantId } = request;

  // Guardrail G1: authentication, tenant, and membership are preconditions.
  if (!subject) return decide("DENY", "UNAUTHENTICATED");
  if (typeof subject.id !== "string" || subject.id.length === 0 ||
      typeof subject.suspended !== "boolean") {
    return decide("DENY", "INVALID_POLICY_ATTRIBUTES");
  }
  if (subject.suspended) return decide("DENY", "ACCOUNT_SUSPENDED");
  if (invoice.tenantId !== activeTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }

  const membership = subject.memberships[activeTenantId];
  if (!membership || !membership.active ||
      membership.tenantId !== activeTenantId) {
    return decide("DENY", "NO_ACTIVE_MEMBERSHIP");
  }

  // Deny any action not declared by this policy.
  if (action !== "invoice:approve") {
    return decide("DENY", "ACTION_NOT_SUPPORTED");
  }

  // Ensure values from PIP are valid before evaluating policy.
  if (typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amount) || invoice.amount < 0 ||
      !Number.isSafeInteger(membership.approvalLimit) ||
      membership.approvalLimit < 0) {
    return decide("DENY", "INVALID_POLICY_ATTRIBUTES");
  }

  const facts: Facts = { subject, membership, invoice };
  try {
    const applicable = rules.filter(rule => rule.matches(facts));

    // deny-overrides: deny rules always take precedence.
    const blocked = applicable.find(rule => rule.effect === "DENY");
    if (blocked) return decide("DENY", "EXPLICIT_DENY", blocked.id);

    const permitted = applicable.find(rule => rule.effect === "PERMIT");
    if (permitted) return decide("PERMIT", "RULE_MATCHED", permitted.id);

    return decide("DENY", "NO_PERMIT_RULE");
  } catch {
    // Never turn policy evaluation errors into access grants.
    return decide("DENY", "POLICY_EVALUATION_ERROR");
  }
}
```

This is a **narrowly scoped illustrative policy**: it evaluates only `invoice:approve`. It does not implicitly grant read, update, or admin permissions on invoices. Adding new actions requires defining new rules with separate tests. `DENY` with `UNAUTHENTICATED` inside the function is an internal decision; the PEP can map it to HTTP `401`. Detailed reason codes should stay in internal logs whenever returning them could disclose sensitive information.

In a real application, the check must sit on the server execution path:

```ts
// Pseudocode: helpers depend on project architecture.
async function approveInvoiceHandler(request) {
  const identity = await verifySession(request);  // Do not trust userId in body.
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const subject = await loadTrustedSubjectAndMemberships(identity.id);
  const invoice = await db.invoices.findFirst({
    where: { id: request.params.invoiceId, tenantId },
  });
  if (!invoice) return http(404);

  const decision = authorizeInvoice({
    subject,
    action: "invoice:approve",
    invoice,
    activeTenantId: tenantId,
  });
  auditAuthorizationDecision(identity.id, invoice.id, decision);
  if (decision.effect !== "PERMIT") return http(403);

  // Inside transaction: re-check state and preconditions
  // that could change between policy evaluation and DB write.
  return approveWithRevalidatedGuards(subject, invoice, tenantId);
}
```

The handler function is only **directional pseudocode**, since authentication, DB, audit, and transaction helpers must be implemented in the concrete application. For sensitive writes, protect execution time as well: an account could have permissions revoked or a voucher could be frozen after the PDP decides and before the update (**TOCTOU – time of check to time of use**). Use transactions, state/version-guarded updates, and appropriate permission re-checks. **`PERMIT` does not mean the transaction has committed successfully.**

## 6. How Do Policies Combine RBAC, ABAC, Object Permissions, and Tenant Scope?

Calling `role === "admin"` in a single spot is rarely enough for a safe decision. To evaluate a specific resource, a policy may simultaneously require:

| Check layer | Example question | Bug if omitted |
| --- | --- | --- |
| **Tenant** | Does the user hold an active membership in the voucher's tenant? | Admin of A accesses tenant B's data |
| **RBAC** | Does the user have `approver` in the **right tenant**? | `viewer` calls the approval API directly |
| **ABAC** | Is the voucher `pending`? Amount within limit? Account suspended? | Approving finalized or over-limit vouchers |
| **Relationships / object** | Is the approver different from the creator? Who is the object shared with? | Self-approval or reading someone else's private document |
| **System conditions** | Is the voucher locked? Is the policy still active? | Operating during a workflow freeze |

These layers combine into **one final answer**. A broad role can override another condition only when business policy **explicitly specifies and tests** that exception. Do not let a tenant's `admin` privilege silently bypass tenant scoping or creator/approver separation rules.

Policies must also apply to **lists, search, and exports**. For example, `GET /invoices` must not return all invoices and enforce authorization only when a user opens a single invoice. Query scope, pagination, and exports must ensure only authorized records are included; where needed, filter sensitive fields at the attribute level before returning responses.

## 7. Enforcing Decisions: Obligations, Errors, and Concurrent Changes

A PDP can return a decision with required post-processing instructions, such as:

```json
{
  "effect": "PERMIT",
  "policyVersion": "invoice-approval-v1",
  "matchedRule": "P1_APPROVER_WITHIN_LIMIT",
  "obligations": ["record_audit_event"]
}
```

`obligations` here is only **an example of a policy protocol that supports obligations**; the TypeScript function above returns a simple decision and does not emit this field. If a system uses obligations, **the PEP must understand and fully execute them** before/when completing the operation. An action should not be allowed if a mandatory obligation is skipped. Some cases require "mask bank account field" or "require second-level approval"; the system must explicitly design whether each is a permission condition, an enforcement obligation, or a separate business step.

Error cases require consistent conventions:

- **PIP fails to return required attributes:** do not guess role, limit, owner, or tenant; deny and log an incident.
- **PDP errors or times out:** the final outcome must fail safely per application policy, normally aborting the action.
- **No rule matches:** default to `DENY`. New endpoints must never become public simply because no rule exists yet.
- **Invalid policy/configuration:** do not load a broken version as permissive policy; provide rejection or rollback to a known-good version in the release workflow.
- **Data changes between check and commit:** protect critical preconditions at the transaction layer or re-check at write time.

For systems using **caches** or embedding roles in JWTs, define when permission revocations take effect. A user who leaves a tenant, gets suspended, or loses object access may still hold an unexpired token. Decisions must therefore rely on sufficiently fresh data; design TTLs, invalidation, or direct lookups according to risk level. Never treat a validly signed token as proof that the roles inside it remain valid.

## 8. Managing Versioned and Auditable Policies

Policies are security business code: every change can grant or revoke access. Management processes should have owners, change review, and test evidence.

**Example change flow:** The accounting team wants to raise a role's approval limit from 25 to 40 million. Before applying it, determine which tenants/departments are affected, which field is the source of the limit, whether dual approval is required, and how to roll back if misconfigured. Passing the change through staging tests and monitored rollout helps catch unintended `PERMIT` expansion.

A minimal decision audit record can contain:

| Field | Illustrative value | Purpose |
| --- | --- | --- |
| `timestamp`, `requestId` | Timestamp, request correlation ID | Trace the full flow |
| `subjectId`, `tenantId` | `lan`, `tenant-A` | Identify subject and scope |
| `action`, `resourceType`, `resourceId` | `invoice:approve`, `invoice`, `inv-82` | Know the exact requested operation |
| `effect`, `reason`, `matchedRule` | `DENY`, `EXPLICIT_DENY`, `D1_FROZEN` | Explain the internal decision |
| `policyVersion` | `invoice-approval-v1` | Trace which policy was evaluated |
| `executionOutcome` | `blocked` / `committed` / `failed` | Distinguish permission decision from actual write outcome |

Avoid logging passwords, raw access tokens, unnecessary personal data, or full request bodies. Restrict log readers, control retention and immutability, and choose client-facing reason codes that do not leak resources from other tenants. For sensitive permissions, monitor signals such as sudden `DENY` spikes, cross-tenant denials, or unusual increases in `PERMIT` outcomes after a policy update.

## 9. Testing a Policy with a Decision Table

Assuming the policy in Section 5, create independent test fixtures for tenants A and B; Lan has role `approver` in A, limit 25 million, is authenticated, and is not suspended unless stated otherwise. Every case must check both the **PDP outcome** and **actual API behavior**.

| Case | Condition changed from baseline | Outcome | Expected reason |
| --- | --- | --- | --- |
| 1 | Voucher A, 18M, `pending`, created by Minh, not frozen | `PERMIT` | P1 matches, no deny rule |
| 2 | Voucher A, 18M, `pending`, created by **Lan** | `DENY` | D2 overrides P1, prohibits self-approval |
| 3 | Voucher A, 18M, `pending`, `frozen=true` | `DENY` | D1 overrides P1 |
| 4 | Voucher A, **35M**, `pending` | `DENY` | Exceeds limit, no permit rule |
| 5 | Voucher A, 18M, `approved` | `DENY` | Status does not satisfy P1 |
| 6 | Lan only has role `viewer` in A | `DENY` | No permitted role |
| 7 | Lan's membership in A is inactive | `DENY` | G1: missing active membership |
| 8 | Lan's account is suspended | `DENY` | G1: `ACCOUNT_SUSPENDED` |
| 9 | Real voucher belongs to B, URL picks A | `DENY` | G1: tenant mismatch; API may return `404` |
| 10 | Action `invoice:cancel` or undefined action | `DENY` | `ACTION_NOT_SUPPORTED` |
| 11 | Missing authenticated subject | `DENY` | `UNAUTHENTICATED`, API typically `401` |
| 12 | PIP returns invalid `amount`, limit, or required attribute | `DENY` | `INVALID_POLICY_ATTRIBUTES` |
| 13 | Rule engine fails to evaluate or errors | `DENY` | Never turn errors into permits |

Testing should include:

1. **PDP unit tests:** pass representative attribute combinations, verify `effect`, `reason`, and `matchedRule`; include `PERMIT`/`DENY` conflict tests.
2. **API/DB integration tests:** call endpoints with real users in test fixtures, swapping resource IDs, route tenants, request bodies, and methods. Verify no unauthorized reads or writes occur.
3. **Boundary tests:** amount equal to limit, just over limit, negative or non-integer amounts, unexpected statuses, expired memberships.
4. **Concurrency/revocation tests:** freeze the voucher, revoke membership, or change limits mid-flight; confirm valid contracts at commit time.
5. **Property-based tests:** for any voucher in tenant B, a user with permissions **only** in tenant A can never approve it when calling under tenant A; for any frozen voucher, `PERMIT` is never returned.

To avoid tests merely mirroring function code, write the **decision table from business requirements** first; testing the API and post-request DB state is just as important as testing the decision function's return value. When changing a policy, deliberately update business reviews and test expectations.

## 10. Practice Exercise: Determine Decisions and Explain Causes

The system uses policy `invoice-approval-v1` with rules G1, D1, D2, and P1 described above. Huy is an active `approver` in tenant `East` with a 50 million limit. Determine `PERMIT` or `DENY`:

1. Huy approves a 40 million voucher in `East`, status `pending`, created by Mai, `frozen=false`.
2. The voucher from item 1 is frozen before Huy calls the API.
3. Huy approves a 40 million `pending` voucher created by Huy himself.
4. Huy tries to approve voucher `inv-West` belonging to tenant `West` with `activeTenantId=East` in the URL.
5. An administrator adds a new action `invoice:force-approve` without publishing a policy for it yet.

**Reference answers:**

| Item | Decision | Explanation |
| --- | --- | --- |
| 1 | `PERMIT` | Valid tenant/membership, P1 matches, no deny rule |
| 2 | `DENY` | D1 matches and takes precedence over P1 |
| 3 | `DENY` | D2 blocks self-approval even within limit |
| 4 | `DENY` | Wrong tenant; knowing the ID does not grant permission |
| 5 | `DENY` | Undeclared action; default deny applies |

## 11. Takeaways

A policy reaches a decision along a chain: **gather trusted attributes → establish tenant/resource scope → evaluate rules → combine outcomes → default deny if conditions are unmet → PEP enforces → record for audit**. Roles, attributes, and object relationships are inputs to the decision, not claims to be trusted from the client. Whenever reviewing an API, always ask: **which rule allows it, which rule can deny it, which rule wins in a conflict, is the data fresh enough, and what prevents a stale `PERMIT` decision from becoming an unauthorized write at commit time?**
