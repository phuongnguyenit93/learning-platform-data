# Approve action: controlling approval permissions

An employee drafts a payment request worth 80 million VND and submits it for approval. This person has permission to **create** and **edit drafts**, but should not **approve** their own expense. A manager with permission to view and edit requests may still not be allowed to approve amounts exceeding a threshold. Therefore, the system must treat **approve** as an *independent business action* and protect it with its own authorization policy.

In authorization, a decision is always tied to **subject, action, resource, context**. Authentication tells who sent the request; it does not prove that person has permission to approve.

```text
authorize(
  subject = manager Mai,
  action  = "invoice.approve",
  resource = invoice INV-107,
  context = { tenant, amount, status, approvalStage, ... }
) -> ALLOW | DENY
```

**Approve action** is the operation of confirming that an object meets the criteria to advance in a business workflow—such as approving an invoice, leave request, access request, contract, or deployment request. Because this action typically carries greater impact than editing a normal field, the system must verify **who may approve, what can be approved, at which stage, and on what basis**.

## 1. Approval differs from updating and authentication

In a database, approving is sometimes just changing `status` from `submitted` to `approved`. If treated merely as an `UPDATE`, someone permitted to edit the object might abuse the API to flip the status themselves.

| Business operation | Suggested action | Meaning and permissions to separate |
| --- | --- | --- |
| Create draft | `invoice.create` | Initialize document |
| Edit draft content | `invoice.update` | Change amount, description, attachments while still editable |
| Submit for approval | `invoice.submit` | Enter workflow, lock revision to be approved |
| View content for review | `invoice.read` | Read permitted data; does not imply approval permission |
| **Approve** | **`invoice.approve`** | Confirm under authority, changing state and accountability |
| Reject | `invoice.reject` | Record reason for disapproval; separate policy |
| Withdraw request | `invoice.withdraw` | Allow requester to retract before cutoff |
| Revoke approval decision | `invoice.revoke_approval` | Special post-review action, not equivalent to editing a draft |
| Record disbursement | `payment.execute` | Subsequent action requiring separate financial authority |

**Being approved does not mean being paid.** A system may allow management to approve a request, while only accounting or an authorized payment service can actually disburse funds. Separating actions prevents concentrating excessive authority in a single “manage” function.

Action names should reflect **business consequences**, independent of URLs or HTTP methods. `POST /invoices/INV-107/approve` and the GraphQL mutation `approveInvoice` must both map to the same policy for `invoice.approve`.

Also distinguish **approving an access request** from **directly granting permissions**. For example, `access_request.approve` may allow a manager to endorse a request, whereas `permission.grant` performing the actual grant must be a separate controlled step that verifies scope and records the result.

## 2. Subject, action, resource, and context in an approval decision

| Component | Question to answer | Example |
| --- | --- | --- |
| **Subject** | Who is requesting approval? | Mai, active member of tenant A |
| **Action** | What action is intended? | `invoice.approve`, not `invoice.update` |
| **Resource** | Which specific object is being approved? | INV-107 belonging to tenant A, submitted by Lan |
| **Context** | Which current conditions must hold? | Amount 80 million VND, status submitted, timestamp, limit, document revision |

Beyond role, the object often has critical attributes:

- **Tenant/organization:** Which organization owns INV-107? Does the approver hold a valid membership **in that exact tenant**?
- **Creator/requester:** Who drafted and submitted the request? Is there a rule forbidding self-approval?
- **Approval stage:** Is it awaiting manager approval, finance approval, or already finalized?
- **Amount, currency, classification:** Do approval limits or sensitive document classifications differ? Never compare amounts across different currencies arbitrarily.
- **Content revision:** Which revision did the approver review? Did content change after submission or a prior approval?
- **Policy version:** Which policy applies, and did it change during processing?
- **Delegation:** If the approver acts on someone else's behalf, is the delegation valid, unexpired, and properly scoped?

For the same manager Mai, INV-107 worth 5 million may be **ALLOW**ed at the initial stage; INV-108 worth 80 million requires an additional finance approver; INV-109 belonging to tenant B must be **DENY**ed. Role is a necessary condition, not the entire decision.

## 3. Approve action tied to lifecycle and state transitions

Approval is typically a conditional **state transition**. Example payment request workflow:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: submit
    submitted --> rejected: reject
    submitted --> approved: approve (within limit)
    submitted --> pending_finance: manager approve (over limit)
    pending_finance --> approved: finance approve
    pending_finance --> rejected: finance reject
    rejected --> draft: revise per workflow
    approved --> [*]
```

This diagram is an example, not a mandatory workflow for every enterprise. Another product might require two co-approvers, three tiers, group approvals, or digital signatures.

What matters is that **only specific state transitions are permitted**. Holding `invoice.approve` does not permit re-approving an `approved` invoice, approving a `cancelled` invoice, or skipping the finance stage.

| Current state | Who can approve? | Conditions | Next state |
| --- | --- | --- | --- |
| `draft` | Nobody | Must be submitted first | Approval disallowed |
| `submitted`, amount ≤ 10M VND | Valid manager | Right tenant, no self-approval, content unchanged | `approved` |
| `submitted`, amount > 10M VND | Valid manager | Right tenant, no self-approval, content unchanged | `pending_finance` |
| `pending_finance` | Valid finance approver | Different from prior-tier approver, matching revision | `approved` |
| `approved` or `rejected` | Nobody in standard flow | Needs separate action/workflow to reprocess | Approval disallowed |

The **10 million VND threshold is only an assumed rule for learning**, not a legal requirement or default financial process. Actual limits must come from the tenant's or organization's authoritative policy, with clear versioning and effective dates.

### Immutability of submitted content

A business-logic attack pattern:

1. Lan submits request INV-107 for 8 million VND.
2. Mai reviews and approves the 8 million version.
3. Lan or another request alters the amount to 80 million.
4. The system treats the old decision as valid approval for the new version.

To prevent this, bind the approval decision to a **content version** (such as `contentRevision` or a reliably computed digest) and invalidate previous approvals when material fields change. Checking “already approved” without knowing **which content was approved** is insufficient.

## 4. Authorizing approvals with RBAC, ABAC, and object permissions

**RBAC** determines which role groups *may* perform the action. **ABAC** adds conditions based on subject, resource, and context attributes; object-level permissions check the scope of the specific document.

Example RBAC matrix:

| Role | `invoice.read` | `invoice.submit` | `invoice.approve` | `payment.execute` |
| --- | :---: | :---: | :---: | :---: |
| Requester | ✓ | ✓ | — | — |
| Manager | ✓ | — | ✓ (manager tier) | — |
| Finance approver | ✓ | — | ✓ (finance tier) | — |
| Payment operator | ✓ (scoped) | — | — | ✓ |

A manager holding `invoice.approve` **must** still satisfy other conditions, such as:

- Active membership and role retrieved from a trusted source in the **tenant containing the invoice**.
- Assigned to approve that document or belonging to an authorized organizational unit; knowing the ID alone is not enough.
- Not the creator/requester if **separation of duties** (SoD) applies.
- Appropriate current state, e.g., `submitted`.
- Amount does not exceed the threshold for the stage the person is authorized to handle.
- Current content matches the content submitted for approval.
- No forbidding policy based on sensitivity level, conflict of interest, account status, or time window.

Policy expression:

```text
ALLOW invoice.approve when:
  membership matches tenant and is active
  AND role is allowed to approve the current stage
  AND resource is within assigned scope
  AND subject is not requester (if maker-checker rule applies)
  AND amount/currency meet threshold and policy
  AND status, revision, and prior approvals are valid
  AND no mandatory DENY rule applies
All other cases => DENY / do not execute if unevaluated.
```

### Maker-checker and separation of duties

**Maker-checker** requires the person creating a transaction and the person reviewing/approving it to be different individuals. This guards against self-approval, fraud, and accidental errors.

Distinguish:

- **Static SoD:** one person cannot simultaneously hold two conflicting roles per policy.
- **Dynamic SoD:** one person may hold multiple roles, yet **cannot perform two conflicting steps on the same object**.

For example, Mai holds both manager and finance roles. If the enterprise requires *two distinct human individuals* to approve an over-limit expense, Mai cannot approve both the manager tier and the finance tier on the **same invoice**, despite holding both roles. To enforce this, the system must record the **identity of the performer of each step** and compare them, rather than just counting approval records.

A “two-person” rule must also specify how service accounts, delegated approvals, or personnel changes are handled. Recording two audit lines does not prove two independent humans acted.

## 5. TypeScript policy example

Consider a two-stage workflow:

- Every invoice starts at `submitted` and must be approved by a manager.
- If the total amount is **at most 10 million VND**, the manager can finalize it; if higher, it routes to finance.
- Finance must be a **different person** from the preceding manager.
- The submitter must not self-approve.
- Content revision must not have changed since submission or manager approval.

The function below is a **policy decision** and performs no database writes. It assumes invoice and membership data were loaded by the backend from authoritative sources.

```ts
type Role = "requester" | "manager" | "finance";
type State =
  | "draft"
  | "submitted"
  | "pending_finance"
  | "approved"
  | "rejected";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  submittedByUserId: string;
  amountVnd: number; // Integer VND; validation happens at input parsing
  state: State;
  version: number; // Record version for optimistic concurrency
  contentRevision: number;
  submittedRevision: number;
  managerApprovedRevision: number | null;
  managerApprovedBy: string | null;
};

type ApprovalDecision =
  | { effect: "ALLOW"; nextState: "approved" | "pending_finance" }
  | { effect: "DENY"; reason: string };

const DIRECT_APPROVAL_LIMIT_VND = 10_000_000;

function deny(reason: string): ApprovalDecision {
  return { effect: "DENY", reason };
}

function authorizeInvoiceApproval(
  member: Membership | null,
  invoice: Invoice | null,
  isAssignedApprover: boolean,
): ApprovalDecision {
  if (!member || !member.active) return deny("INACTIVE_MEMBERSHIP");
  if (!invoice) return deny("RESOURCE_NOT_FOUND");

  // Tenant boundary and object permission must hold before checking role.
  if (member.tenantId !== invoice.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!isAssignedApprover) return deny("NOT_ASSIGNED_APPROVER");

  // Do not allow the submitter to self-approve.
  if (member.userId === invoice.submittedByUserId) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }

  if (!Number.isSafeInteger(invoice.amountVnd) || invoice.amountVnd < 0) {
    return deny("INVALID_INVOICE_AMOUNT");
  }

  if (invoice.state === "submitted") {
    if (member.role !== "manager") return deny("MANAGER_REQUIRED");
    if (invoice.contentRevision !== invoice.submittedRevision) {
      return deny("CONTENT_CHANGED_AFTER_SUBMISSION");
    }
    return {
      effect: "ALLOW",
      nextState:
        invoice.amountVnd <= DIRECT_APPROVAL_LIMIT_VND
          ? "approved"
          : "pending_finance",
    };
  }

  if (invoice.state === "pending_finance") {
    if (member.role !== "finance") return deny("FINANCE_REQUIRED");
    if (!invoice.managerApprovedBy ||
        invoice.managerApprovedRevision === null) {
      return deny("MANAGER_APPROVAL_MISSING");
    }
    if (invoice.managerApprovedBy === member.userId) {
      return deny("TWO_PERSON_RULE_REQUIRED");
    }
    if (invoice.managerApprovedRevision !== invoice.contentRevision) {
      return deny("CONTENT_CHANGED_AFTER_MANAGER_APPROVAL");
    }
    return { effect: "ALLOW", nextState: "approved" };
  }

  return deny("INVALID_APPROVAL_STATE");
}
```

In the example, `isAssignedApprover` must be **computed by the server** from assignments or organizational relationships. Accepting it directly from the client as `true` nullifies all object-scope control. Likewise, `role`, `tenantId`, `amountVnd`, `state`, and revision values must never be treated as authorization evidence when self-declared by the caller.

Furthermore, the `requester` role and `draft` state depict a simplified model. Production systems often involve multiple memberships, multi-currency thresholds, per-tenant policy configs, delegated approvers, and exception workflows. Those rules must be added explicitly; never assume the illustrative code covers every edge case.

### Illustrative outcomes

| Subject and resource | Action | Outcome |
| --- | --- | --- |
| Mai, manager A, assigned, INV-11 of A worth 6M and `submitted` | `invoice.approve` | ALLOW → `approved` |
| Mai, manager A, assigned, INV-12 of A worth 80M and `submitted` | `invoice.approve` | ALLOW → `pending_finance` |
| Binh, finance A, assigned, INV-12 passed manager Mai | `invoice.approve` | ALLOW → `approved` if revision matches |
| Mai uses finance role to also approve INV-12 that Mai approved earlier | `invoice.approve` | DENY if policy requires two people |
| Lan, submitter of INV-11, also holds manager role | `invoice.approve` | DENY because self-approval is forbidden |
| Manager of tenant B approves invoice of tenant A | `invoice.approve` | DENY due to wrong tenant |
| Mai approves INV-13 already `approved` | `invoice.approve` | DENY due to invalid state |
| Mai approves INV-11 edited after submission | `invoice.approve` | DENY because content revision no longer matches |

## 6. Enforcing approve on the server and preventing race bugs

Merely hiding the “Approve” button in the UI does not protect the API. Users can call the endpoint directly or send a forged payload:

```http
POST /tenants/A/invoices/INV-107/approve
Authorization: Bearer <token>
Content-Type: application/json

{
  "role": "finance",
  "tenantId": "A",
  "amountVnd": 1000,
  "state": "submitted",
  "approved": true
}
```

This **illustrates an untrusted request**: the server must use the authenticated identity, membership from the database, and the current invoice. Never take client-sent `role`, `approved`, or amount values as authorization evidence.

Typical server flow:

```mermaid
flowchart TD
    A["POST /invoices/:id/approve"] --> B["Authenticate caller"]
    B --> C["Load membership and resource by tenant"]
    C --> D{"Policy data complete?"}
    D -- "No" --> Z["Do not execute / appropriate error"]
    D -- "Yes" --> E["Check role + assignment + SoD + amount + state + revision"]
    E --> F{"ALLOW?"}
    F -- "No" --> X["Deny"]
    F -- "Yes" --> G["Write conditional state transition in transaction"]
    G --> H{"Write succeeded for right version?"}
    H -- "No" --> Y["Conflict / re-evaluate"]
    H -- "Yes" --> I["Write audit / outbox in same transaction"]
    I --> J["Commit and return result"]
```

**Checking first and then updating with an unconstrained write is insufficient.** Two users might approve simultaneously, or someone might alter values between check and write (*time-of-check/time-of-use*, TOCTOU). Reading authorization facts and writing the decision must rely on consistent state.

Pseudocode illustrating transaction and data locking:

```ts
async function approveInvoice(request: Request) {
  const actor = await authenticate(request); // Invalid => 401
  const tenantId = request.params.tenantId;
  const invoiceId = request.params.invoiceId;

  return db.transaction(async (tx) => {
    // Pseudocode: getForUpdate locks the record until the transaction ends.
    const invoice = await tx.invoices.getForUpdate(tenantId, invoiceId);
    if (!invoice) return notFound();

    // Never use self-declared role or tenant from the request body.
    const membership = await tx.memberships.findActive(
      actor.id,
      invoice.tenantId,
    );
    const assigned = await tx.approvals.isAssigned(
      actor.id,
      invoice.id,
      invoice.state,
    );

    const decision = authorizeInvoiceApproval(
      membership,
      invoice,
      assigned,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Apply only the state change determined by policy.
    const updated = await tx.invoices.setApprovalState({
      id: invoice.id,
      tenantId: invoice.tenantId,
      expectedState: invoice.state,
      expectedContentRevision: invoice.contentRevision,
      expectedVersion: invoice.version,
      nextState: decision.nextState,
      approverId: actor.id,
    });
    if (!updated) return conflict();

    // Outbox is committed with data; workers dispatch events after commit.
    await tx.outbox.insert({
      kind: "invoice.approval_recorded",
      invoiceId: invoice.id,
      actorId: actor.id,
      nextState: decision.nextState,
    });
    return ok({ state: decision.nextState });
  });
}
```

This pseudocode is intentionally simplified: `getForUpdate` and `setApprovalState` represent equivalent database operations, not standard APIs of any specific ORM. Before adoption, design consistent **locking/transactions**, duplicate-request protection, per-stage approver storage, revision updates, and commit error handling. For databases without row locking, use **optimistic concurrency** via `version` with atomic conditional updates.

A subtle point: an approver's permissions or limit policies can **change while the transaction is running**. If the system requires immediate permission revocation, a consistency strategy is needed (e.g., locking appropriate membership rows, policy versioning, or re-evaluating before commit), rather than assuming a single membership read stays valid.

### Preventing double approval and duplicate event emission

A client may retry when the network drops right after the server commits. If each call emits another email or creates a payment order, consequences can be severe.

Design should consider an **idempotency key** scoped to tenant, action, resource, and actor; an already-processed request returns the corresponding result on valid retry. The idempotency key and result must be bound in a consistent data store. After approval, downstream payment tasks still need their own duplicate-execution protection.

Never emit an `invoice.approved` event or invoke a payment service **before committing** the state update. The **transactional outbox** pattern or an equivalent mechanism keeps the approval decision and accompanying event consistent.

## 7. Multi-tier approvals, delegation, and sensitive cases

### Multi-tier approvals and quorum

Some workflows require:
- one manager for small amounts;
- manager **and** finance for large amounts;
- at least two members from a five-person committee;
- two sequential steps, or two concurrent votes with a deadline.

When **quorum** is required, policy must count **valid decisions from independent identities** on the **same content revision**, not API call counts. Rules must define how rejections, vote withdrawals, expired approvals, assignee changes, and ties are handled.

### Delegated approval

Mai may travel and delegate approval to Binh. Binh authenticating successfully or sending `onBehalfOf=Mai` **is not enough** to validate an approval.

If business rules allow delegated approval, verify the **actual actor** (Binh), the **represented principal** (Mai), active delegation evidence, exact `invoice.approve` action, right tenant, limits, and resource, while obeying SoD. A delegation must never expand Mai's authority; nor may a submitter self-approve through a delegated account.

Audits must store both the **acting actor** and the **represented subject** when delegation occurs. For a “two independent persons” rule, define clearly whether a proxy vote counts as a separate approver based on **real human identities and business rules**, preventing maker-checker bypass.

### Boundaries between approve, publish, and execute

For contracts, internal approval (`contract.approve`) does not automatically mean signing (`contract.sign`) or publishing (`contract.publish`). For payments, `invoice.approve` does not automatically grant `payment.execute`. For access requests, `access_request.approve` does not mean `permission.grant`.

Separating actions supports **least privilege** and clean auditing of who created, who approved, and who executed the final outcome.

## 8. Common authorization mistakes for approve actions

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Checking login only | Any valid account can approve | Check `invoice.approve` on the specific resource |
| Using `invoice.update` for approve | Draft editors set `status=approved` themselves | Separate action and allowlist of updatable fields |
| Checking role only | Manager A approves tenant B's invoice (IDOR/BOLA) | Tenant-scoped membership and object-level permission |
| Self-approval | Creator/editor approves their own transaction | Maker-checker, dynamic SoD by real person ID |
| One person approves both tiers | Bypassing two-person independent policy | Store `approverId` and enforce distinct individuals |
| Missing amount/currency conditions | Approving over-limit amounts or wrong currency | Policy using normalized amount/currency |
| Skipping state checks | Re-approving cancelled, already approved, or unsubmitted items | State machine and valid transitions |
| Not binding approval to revision | Content altered after approval | Snapshot/version/digest and invalidate prior approvals |
| Non-atomic check-then-write | Race between edit and approve or two approve calls | Transactions, locks, or conditional updates |
| Trusting client/header for actor | Spoofing role, assignment, or delegated approver | Load identity and policy from trusted sources |
| Worker approvals bypassing permissions | Background tasks use all-powerful service account | Define and enforce job delegation scope |
| Logging only the new status | Cannot prove who approved or what was approved | Audit actor, tenant, resource, revision, policy |
| Retries causing double side effects | Sending emails, orders, or payments twice | Idempotency and transactional outbox |

**Deny by default:** if no allow policy matches, Deny. When the membership or policy service errors and mandatory conditions cannot be evaluated, **do not execute** the action (*fail closed*) and return an appropriate operational error. Do not arbitrarily treat system errors as proof of malicious user intent.

### API responses

- `401 Unauthorized`: not validly authenticated.
- `403 Forbidden`: authenticated but lacks approve permission or violates authorization conditions.
- `404 Not Found`: may be used when the resource does not exist or policy avoids revealing existence of out-of-scope objects.
- `409 Conflict`: state or revision changed, making the request no longer applicable.
- `503 Service Unavailable` or equivalent service error: unable to evaluate policy due to infrastructure unavailability.

HTTP codes describe the response; **whether approval is permitted** must be enforced on the server. Never leak sensitive details in error messages.

## 9. Auditing and testing approve actions

Approvals typically involve financial, legal, or operational accountability. Audit logs should answer **who**, **when**, **which revision was viewed**, **what was decided**, **under which policy**, and **which state outcome resulted**.

Example audit metadata:

```json
{
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-107",
  "contentRevision": 9,
  "approvalStage": "manager",
  "previousState": "submitted",
  "nextState": "pending_finance",
  "decision": "ALLOW",
  "policyVersion": "approval-policy-v3",
  "reasonCode": "MANAGER_APPROVAL_ACCEPTED",
  "correlationId": "req-621"
}
```

Include `delegatedSubjectId` and delegation evidence reference if approving on behalf of another. Do not log access tokens, passwords, full account numbers, or sensitive document contents. Audit logs require protection, access control, and their own retention policy.

Minimum test cases:

| Case | Setup | Expected |
| --- | --- | --- |
| 1 | Right-tenant manager, assigned, submitted invoice 6M, matching revision | ALLOW → approved |
| 2 | Right-tenant manager, submitted invoice 80M | ALLOW → pending_finance |
| 3 | Finance distinct from manager approves at right stage and revision | ALLOW → approved |
| 4 | Requester who also holds manager role approves own invoice | DENY |
| 5 | User with manager role in tenant B approves invoice in tenant A | DENY |
| 6 | Manager not assigned to approve the resource | DENY |
| 7 | Manager-tier approver tries to approve finance step | DENY |
| 8 | Finance is the same person who approved the manager step | DENY per two-person SoD |
| 9 | Already approved/rejected/draft invoice receives approve call | DENY/invalid state transition |
| 10 | Content edited after submission/prior step approval | DENY, requires re-review |
| 11 | Two concurrent approve requests for same revision | Only one valid state transition |
| 12 | Retry with same idempotency key after successful commit | No extra side effects created |
| 13 | Policy infrastructure unavailable | Action does not execute |
| 14 | Client sends forged role, tenantId, state, amount, or approverId | No change to permissions or state |
| 15 | Approval via GraphQL, bulk API, worker, or mobile API | Complies with same policy |
| 16 | Approval permission revoked before commit | Must not execute against chosen consistency policy |

Run both **unit tests for the policy** and **integration tests against real endpoints**, since an endpoint might forget to call `authorize` even when the policy function is right. For DENY tests, verify that the database state did not change, no valid approval record was saved, no events were emitted, and no payment tasks were created.

## 10. Scenario exercise

A multi-tenant procurement approval system has this policy:

1. Employees can create and submit their own purchase requests.
2. Managers can approve requests belonging to their assigned department, **except requests they submitted themselves**.
3. Requests ≤ 20 million VND need only a manager. Requests > 20 million need a manager followed by **one** different finance person.
4. Only eligible `submitted` or `pending_finance` records may be approved; any edits to purchase amount after submission invalidate prior approvals.
5. Approvers may only act within tenants where they hold active membership.

Suppose Phuong is the manager of the Sales department in tenant A, assigned to approve PR-21 (12 million) and PR-22 (45 million). Both requests were submitted by other employees and have not been edited. An is finance in tenant A and is a different person from Phuong.

**Question 1:** What happens when Phuong approves PR-21 and PR-22?

**Question 2:** After Phuong approves PR-22, can An approve next? What if PR-22 increased from 45 to 60 million before An's step?

**Question 3:** If Phuong also holds the finance role or submits PR-23 himself, can he complete the approval steps?

**Question 4:** If a manager in tenant B guesses ID PR-21 and calls `POST /purchase-requests/PR-21/approve`, what must the outcome be?

### Answer hints

- PR-21: Phuong is ALLOWed if all conditions hold; the request reaches `approved` status.
- PR-22: Phuong approves the manager tier, transitioning to `pending_finance`. An can be ALLOWed at the finance tier if different from the previous approver, holding right object permission, right tenant, and same content revision.
- If PR-22's amount changed before An's approval, the prior decision must be invalidated/re-evaluated; An must not approve altered data without going through the workflow again.
- Phuong cannot self-approve PR-23; holding the finance role also does not allow him to act as two distinct people on PR-22.
- Tenant B's manager is DENYed for PR-21 due to tenant boundaries, despite holding a manager role.

## Key takeaways

**Approve action is a distinct business permission** capable of changing state, establishing accountability, and triggering downstream consequences. Secure design must examine **subject, action, resource, context**, separate approve from update and execute, and verify roles alongside **RBAC/ABAC conditions, tenant, object permissions, state, limits, separation of duties, and data revisions**. The server must control all call paths, perform consistent state transitions under concurrency, and preserve audit trails. Whenever ALLOW grounds are missing or policy cannot be evaluated, do not execute the approval.
