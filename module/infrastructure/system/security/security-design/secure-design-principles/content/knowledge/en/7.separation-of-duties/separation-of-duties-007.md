# Preventing One Actor from Completing an Entire Workflow with Separation of Duties

In a high-impact workflow, allowing one person to **initiate, approve, execute, and self-confirm results** creates a concentrated point of risk. That person could make an undetected mistake, or intentionally bypass business rules to transfer funds, alter permissions, delete data, or deploy unreviewed code.

**Separation of Duties (SoD)** is the principle of dividing potentially conflicting responsibilities among appropriate principals or authority scopes. The goal of **"Preventing one actor from completing an entire workflow"** is to design **technical constraints** so a single actor cannot self-complete a sensitive action chain merely by clicking UI buttons or holding a highly privileged account.

Within the **Secure Design Principles** module, SoD works with **least privilege**, **default deny**, **defense in depth**, and **fail-secure error handling**. During architectural analysis, define *trust boundaries, who controls each step, alternate paths, and verifiable evidence* before implementation. Multi-step UIs or paper procedures are insufficient if APIs, service accounts, or administrative paths still let one actor bypass the approval layer.

## 1. Who is an actor and what does "completing an entire workflow" mean?

An **actor** is an agent capable of performing actions—such as an employee, administrator, service account, pipeline, or automated system. In SoD evaluation, distinguish:

- **Login identity:** account ID used to invoke APIs.
- **Actual accountable principal:** the human, group, or system controlling the account and making decisions.
- **Roles and permissions:** set of actions the identity is allowed to perform under policy.
- **Action on a specific record:** e.g., person A creates transfer request `PAY-118`, person B approves that exact request.
- **Indirect control rights:** who can impersonate others, swap approvers, edit policies, or control service accounts?

If one person owns two accounts `requester-1` and `approver-2`, checking `requesterAccountId !== approverAccountId` **is insufficient** when the business rule requires two **different humans**. Likewise, a worker having a separate machine identity does not represent an independent reviewer if the original actor can edit the payload, trigger the worker, and change its policies.

"Completing an entire workflow" should be defined **per transaction type and risk level**. For routine expense requests, two different people at the proposal and approval steps may satisfy policy. For critical changes, an independent executor or reconciler may also be needed. Do not impose the exact same approver count on every operation.

## 2. Distinguishing SoD from related principles

| Principle | Question it addresses | Example |
| --- | --- | --- |
| **Least privilege** | What is each actor allowed to do within what scope? | Creator only has `payment.submit`, not `payment.approve` |
| **Separation of duties** | Which actions cannot be performed by the same actor in the same workflow? | Request creator cannot approve a request they created |
| **Dual control / four-eyes** | How does an action require additional independent consent? | Production permission changes require one proposer and one approver |
| **Defense in depth** | If one control fails, which layer limits damage? | Even if API fails, scoped executor privileges block out-of-scope operations |
| **Fail secure** | What if approval conditions cannot be verified? | Do not execute, log failure, and await re-verification |
| **Auditability** | Is it traceable who decided and what changed? | Immutable logs of proposal, approval, execution, and reconciliation |

SoD **does not replace** authentication, authorization checks, data limits, or monitoring. Two people can still jointly approve an invalid operation if the system lacks business limit checks; an attacker could also collude or compromise both accounts. SoD reduces the risk of a single actor subverting an entire workflow, leaving residual risks that require complementary controls.

## 3. Three common ways to separate duties

### 3.1. Static SoD: never grant conflicting roles simultaneously

**Static separation** defines roles or permission sets that cannot be assigned simultaneously to one principal. For example, an employee cannot simultaneously be both **vendor manager** and **vendor payment approver** if those duties conflict.

Pros: straightforward to audit role assignments, prevents dangerous privilege accumulation. Cons: hard to apply in small organizations or when users hold multiple legitimate duties; checking roles alone also does not solve one person controlling two accounts.

### 3.2. Dynamic SoD: check action history per transaction

**Dynamic separation** allows one person to perform different types of work across the system, yet **prohibits performing conflicting steps on the same record**.

For example, A has general permissions to create and approve payment vouchers, yet cannot approve **a voucher created by A**. B can approve A's voucher; A can approve vouchers created by B if policy permits.

To enforce this, the system must store **who created the record**, **who approved it**, **which version was approved**, and **which target object the decision applies to**. Role-only checks are insufficient.

### 3.3. Workflow SoD: separate proposal, approval, execution, and reconciliation

For high-risk workflows, clearly separate four responsibilities:

| Role in workflow | Responsibility | Privileges they should not hold on the same transaction |
| --- | --- | --- |
| **Maker / Requester** | Create and submit proposal content | Self-approve their own decision |
| **Checker / Approver** | Check conditions, review evidence, and approve/reject | Alter approved content without triggering a new approval cycle |
| **Executor** | Execute exact approved version using scoped privileges | Edit proposals, self-authorize, or execute beyond scope |
| **Reconciler / Reviewer** | Compare actual outcome against request and receipts | Alter reconciliation evidence and mark it valid |

Not every system needs four distinct humans. The executor can be an automated service, provided its privileges bind strictly to **valid approval and locked content**. If the business requires three independent humans, verify three genuinely distinct principals rather than relying on a job running under a differently named service account.

## 4. Identifying conflicting actions and testable requirements

Before writing code, business and engineering teams should list **assets, actions, consequences, and prohibited duty combinations**.

| Workflow | Conflicting actions | Consequence if one actor controls all | Example security invariant |
| --- | --- | --- | --- |
| Payments | Create payee → draft order → approve → transfer funds | Self-transfer funds to unauthorized payee | Order creator cannot approve order; payee controls undergo separate checks on sensitive edits |
| IAM provisioning | Propose admin grant → approve → self-apply | Self-elevate privileges, hide tracks | Cannot self-approve or self-execute high privilege grants outside verified flow |
| Production CI/CD | Edit code → self-approve → release | Push unreviewed changes to production | Sensitive changes require independent review per policy and deploy via scoped release identity |
| Payroll data | Edit payroll bank account → approve edit → reconcile | Divert salaries or hide irregularities | Proposer of edit cannot approve editing that same record |
| Data or backup deletion | Propose deletion → approve → delete backups too | Loss of recovery capability | Independent approval, bounded deletion scope, backups protected by separate rights |

**Example functional security requirements:**

> SR-SOD-01: A payment request may transition from `SUBMITTED` to `APPROVED` only when the approving actor is authenticated, authorized for the request's scope, and **distinct from the actual principal who created the request**.

> SR-SOD-02: Execution may process strictly the **exact content and version** approved. Changing beneficiary, amount, destination account, or material attributes must invalidate the prior approval.

> SR-SOD-03: If identity, permissions, actor independence, or approval validity cannot be verified, the system **does not transfer funds** and records the error for handling.

> SR-SOD-04: No routine runtime identity holds permission to alter both approval policies and audit evidence for that transaction.

These requirements must become **acceptance tests**: self-approval rejected, secondary accounts controlled by the same human cannot bypass rules (when policy mandates human separation), post-approval edits invalidate decisions, and authz service failures produce zero side effects.

## 5. Trust boundaries in a multi-step workflow

Consider a workflow to create, approve, and execute fund transfers:

```mermaid
flowchart TD
    U["Request creator"] -->|"Submit"| API["API / PEP"]
    A["Independent approver"] -->|"Approve"| API
    API --> ID["Identity system<br/>and principal mapping"]
    API --> AUTH["Authorization + SoD policy"]
    API --> ST[("Transaction state<br/>and version store")]
    ST -->|"Validly approved request"| W["Scoped Executor"]
    W --> P["Payment system"]
    W --> EV["Logs / evidence"]
    API --> EV
    P --> REC["Independent reconciliation"]
```

**Trust boundaries** to define:

1. **Browser ↔ API:** client-supplied data may carry record IDs and proposed values, yet flags like `approved=true`, self-declared `requesterId`, or `role=admin` must never serve as privilege proof.
2. **API ↔ identity/policy:** identities must be verified and mapped to real actors per organizational rules; permissions are evaluated in the backend for the exact transaction, action, and scope.
3. **API ↔ database:** state transitions must preserve SoD invariants under concurrent requests; only authorized applications or tasks may write.
4. **Queue ↔ executor:** payloads must bind to committed transactions/approvals; workers must never treat "job appeared in queue" as sufficient proof to execute.
5. **Executor ↔ external systems:** execute strictly approved orders, scope service accounts, and prevent duplicate side effects.
6. **Logs and reconciliation:** executing actors must not arbitrarily edit/delete evidence used to evaluate their own actions.

**Distinguish two kinds of independence:** the executor account usually differs from the creator account, yet if the creator can edit queues, worker configs, IAM policies, and approval data, they **control the entire flow indirectly**. Thus operational rights and administrative paths also fall inside SoD analysis.

## 6. State machine to prevent workflow shortcuts

An API exposing `POST /requests`, `POST /requests/{id}/approve`, and `POST /requests/{id}/execute` **does not automatically guarantee SoD**. The backend must enforce **valid state transitions**, actor provenance, authorization, and approved content.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Creator submits
    SUBMITTED --> APPROVED: Independent approver confirms
    SUBMITTED --> REJECTED: Approver rejects
    SUBMITTED --> CANCELLED: Cancelled per authority
    APPROVED --> EXECUTING: Worker verifies all conditions
    EXECUTING --> EXECUTED: External system confirms
    EXECUTING --> FAILED: Execution error / needs reconciliation
    REJECTED --> [*]
    CANCELLED --> [*]
    EXECUTED --> [*]
    FAILED --> [*]
```

Accompanying rules:

- `DRAFT → SUBMITTED` must record initiator, approval-relevant content, and version.
- `SUBMITTED → APPROVED` succeeds only when the approving actor is independent and authorized for that scope; backend rejects self-approval or unauthorized callers.
- Any material change after submission must create a **new version** and require re-approval; never silently modify approved content.
- `APPROVED → EXECUTING` only when the approval decision remains valid, unrevoked, and execution scope matches locked content.
- `EXECUTING → EXECUTED` must rely on **trusted outcomes from the execution system**; never mark success merely upon sending a request.
- Errors or timeouts must never create a shortcut transition `SUBMITTED → EXECUTED`.

The state machine shown is **one business model**, not the only standard. A system might add `EXPIRED`, `REQUIRES_REVIEW`, or `PENDING_RECONCILIATION`. Policy must clarify how stalled, cancelled, edited, and error-recovery requests are handled.

## 7. Implementing SoD checks in the backend

A rule like "approver must differ from creator" must be enforced at the **state-transition point**, alongside permission and resource-state checks. Never trust the frontend hiding buttons, and never rely on a client-supplied `X-Approver` header.

### 7.1. Approval pseudocode binding identity, permissions, and version

```ts
type ApprovalOutcome =
  | { kind: "approved"; version: number }
  | { kind: "forbidden" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

// TypeScript pseudocode: helper functions must have clear contracts and tests.
async function approvePayment(request: Request, paymentId: string)
  : Promise<ApprovalOutcome> {
  const session = await identity.requireVerifiedSession(request);

  // personId must be a real principal verified by the identity source,
  // never taken from caller-controlled forms, body, or headers.
  const approverPersonId = await identity.resolveVerifiedPersonId(session);
  if (!approverPersonId) return { kind: "unavailable" };

  const proposal = await payments.findById(paymentId);
  if (!proposal || proposal.status !== "SUBMITTED") {
    return { kind: "conflict" };
  }
  if (proposal.requesterPersonId === approverPersonId) {
    return { kind: "forbidden" }; // Block self-approval.
  }

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await policy.canApprovePayment({
      actor: session,
      personId: approverPersonId,
      paymentId: proposal.id,
      tenantId: proposal.tenantId,
      amount: proposal.amount,
      expectedVersion: proposal.version
    });
  } catch {
    return { kind: "unavailable" };
  }
  if (decision === "INDETERMINATE") return { kind: "unavailable" };
  if (decision !== "PERMIT") return { kind: "forbidden" };

  // Conditional update and audit recording inside the same DB transaction.
  // Repository must re-verify status, version, and requesterPersonId
  // at the write point, not merely trust the prior read.
  const committed = await payments.approveIfUnchanged({
    paymentId: proposal.id,
    expectedVersion: proposal.version,
    expectedStatus: "SUBMITTED",
    expectedRequesterPersonId: proposal.requesterPersonId,
    approverPersonId,
    approvedContentDigest: proposal.canonicalContentDigest
  });

  if (!committed) return { kind: "conflict" };
  return { kind: "approved", version: committed.version };
}
```

Here, `approveIfUnchanged` must enforce **atomic conditions** inside the database transaction while saving the decision and audit evidence alongside the state change. For example, if two approval requests or an amount-edit request arrive simultaneously, only the request still matching expected version and state commits. The function assumes a reliable authorization check if policy can change between evaluation and commit; decision validity and re-checks when risk demands must be explicit.

**Do not treat ID comparison as everything.** Production systems must also verify organizational affiliation, monetary limits, roles, conflict-of-interest constraints, and delegation rules. If one person has multiple accounts, bind decisions to a **governed, verified individual principal** per the org identity model; never infer real identities from IP addresses, display names, or unverified emails.

### 7.2. Binding approval decisions to exact content

Suppose B approves a transfer of 5 million VND to account X. Then A changes the amount to 500 million VND and recipient to Y while keeping `approved=true`. If the system checks only a boolean flag, B's approval has been reused for different content.

A sound design:

1. Upon submission, store an **immutable version** of risk-relevant fields: amount, currency, beneficiary, receiving account, tenant, purpose, and applicable limits.
2. Approval decisions must reference the **exact request ID, version, approver, timestamp, and scope** reviewed.
3. Any material edit creates a new proposal version and returns the request to pending re-approval.
4. Execution jobs read only the **approved snapshot** from a trusted backend store, verifying state and validity rather than reading replacement content from queues or forms.
5. Approval expiration, permission revocation, risk changes, or beneficiary status changes can require re-approval per policy.

A **digest/hash** of canonical data helps verify content stayed unchanged, yet **a hash alone does not prove an actor approved it**. Protect evidence storage and write permissions, and bind the digest to authenticated decisions.

### 7.3. Background tasks may only execute, never self-approve

In many systems, approvers are humans while execution is handled by automated workers. Workers need dedicated service accounts with **permissions scoped by purpose and target**. Having a service account named differently from the creator **does not replace independent approval**.

```ts
// Pseudocode for a worker processing transfer jobs.
async function executeApprovedPayment(jobId: string) {
  const job = await jobs.loadTrusted(jobId);
  const approved = await payments.loadApprovedSnapshot(job.paymentId);

  if (!approved ||
      approved.status !== "APPROVED" ||
      approved.version !== job.approvedVersion ||
      approved.tenantId !== job.tenantId ||
      approved.canonicalContentDigest !== job.contentDigest) {
    return jobs.reject(jobId, "APPROVAL_NOT_VALID");
  }

  // Permission scope and approval validity must be verified
  // against policy at worker execution time.
  const authorized = await executionPolicy.canExecute(job, approved);
  if (authorized !== "PERMIT") {
    return jobs.hold(jobId, "AUTHORIZATION_NOT_VERIFIED");
  }

  // Idempotency key bound to approved transaction / version.
  const result = await paymentProvider.submit({
    amount: approved.amount,
    recipientAccount: approved.recipientAccount,
    currency: approved.currency,
    idempotencyKey: approved.id + ":" + approved.version
  });

  return reconcileTrustedResult(jobId, result);
}
```

The code illustrates conditions, **not claiming an "exactly once" guarantee**. When calling a payment provider, a timeout can occur **after the partner already accepted the order**. The worker must never resend with a new key, which could pay twice; idempotency, trusted status queries, and reconciliation per partner contracts are needed. Restrict worker permissions so it cannot self-grant `APPROVED`, edit beneficiaries, or overwrite audits.

## 8. Commonly overlooked SoD bypass paths

### 8.1. One person holding multiple identities

An employee uses a primary account to create and a secondary account to approve, or grants themselves a new role. When policy requires **two independent humans**, comparing two user IDs can be bypassed. Govern root-identity mappings, account creation, role provisioning, and delegation relationships; verify the humans behind service identities that can cause direct effects.

### 8.2. Creator modifying approvers or limits

Someone able to edit `approverId`, authorization matrices, or monetary limits can designate themselves as approver for a specific request. Permissions to **define policies and assign approvers** must be governed separately, scoped, and audited. Never let workflow-editing rights implicitly include skipping verification steps.

### 8.3. Overlapping delegations and out-of-office substitutes

Approval delegation can be legitimate when a lead is on leave, yet the system must verify the delegate **is not also the proposer** and **did not receive approval authority from the conflicted party** per policy. Delegations require target, duration, conditions, approval source, and trails; prevent circular delegation chains or self-renewal.

### 8.4. Alternate paths via APIs, batches, or internal tools

The UI may enforce approvals, while an internal `PATCH /payment/status` endpoint, direct SQL, support script, or internal command allows writing `EXECUTED`. Protect **every state transition and execution point**, not only `/approve`. Accounts capable of modifying state tables directly must also be separated and controlled.

### 8.5. Approve first, silently alter content afterward

Systems that fail to lock versions or workers trusting client-sourced job payloads can execute actions differing from approved content. Protect with immutable snapshots, versioning, state checks, execution-time validation, and re-approval upon material edits.

### 8.6. Collusion or compromise of two accounts

Two distinct identities **do not automatically stop two people from colluding** or an attacker compromising both accounts. Supplement SoD with amount limits, risk-appropriate MFA, behavioral monitoring, separated admin privileges, anomaly alerts, and independent reconciliation. Never claim "total fraud prevention" merely because a system has four-eyes checks.

## 9. Exception handling and emergency processes

In small organizations or incidents, primary approvers may be absent. **Do not solve this by automatically letting creators self-approve** or skipping checks when IAM fails.

Controlled options include:

| Situation | Handling | Constraints to keep |
| --- | --- | --- |
| Approver absent | Route to authorized backup approver | Differs from conflicted actor; valid delegation with clear scope and trail |
| Insufficient staff for a step | Redesign flow by risk, add independent oversight if appropriate | Never claim "two people" when one person controls every role |
| Authorization system failure | Pause sensitive transactions, report actionable error | Never treat timeout as `Permit`; transfer no money |
| Urgent security config fix needed | Dedicated break-glass workflow, strong auth, monitoring, post-hoc review | Scope, duration, user, approval, and evidence appropriately controlled |
| Urgent payment transaction | Pre-designed backup approval route or bounded compensating controls | Never disable SoD via an unprotected flag |

**Break-glass (emergency access)** differs from an uncontrolled shortcut. It must be a pre-approved architectural decision and procedure: who activates it, under what criteria, what can be done, how credentials are protected, who gets alerted, how access is revoked, and subsequent impact review. For workflows genuinely requiring **pre-execution approval**, post-hoc review alone is not equivalent; exceptions must be evaluated against business needs and applicable obligations.

### Fail secure when a step cannot be verified

Situations requiring halting or pausing: the system cannot identify the real actor, cannot verify approver rights, conflict policy is unavailable, snapshot cannot be confirmed, or session/signature validity cannot be checked. The system may retain drafts and `PENDING` state, yet **must never record as approved or executed**.

User messages should be clear: *"Unable to verify approver or approval permissions. Your request remains pending; please retry or contact the responsible team."* Never disclose internal permission lists, session secrets, or sensitive policy internals.

## 10. Preventing race conditions, duplicate requests, and state abuse

The constraint "A cannot self-approve" can be checked properly at the application layer yet still broken by **two concurrent requests** or a worker consuming a stale event. Scenarios to design for upfront:

- **Concurrent updates:** B approves version 3 while A edits the amount to version 4. Only a validly approved version may execute.
- **Two concurrent approvals:** never produce conflicting final states or count one approval as two independent approvers.
- **Duplicate requests from timeouts:** API resends an order or worker receives the same message again. Never create two transfer orders.
- **Out-of-order events:** an old `approved` message must never overwrite a newer `cancelled` state.
- **Direct state modification:** never grant a runtime account arbitrary rights to set `EXECUTED` bypassing transition rules.
- **Revoked privileges between approval and execution:** define explicitly which conditions invalidate prior decisions; never silently honor stale approvals forever.

Appropriate measures include **version-based optimistic locking**, conditional transactions, unique constraints on approval decisions per record, stable idempotency keys, permission checks at critical points, and separate reconciliation when external system state is uncertain. **Audit events do not replace state checks**, and returning an HTTP error does not prove zero side effects occurred.

## 11. Designing audit evidence and independent reconciliation

An SoD workflow must prove **who performed each step on which content**, not merely store an `approved=true` column.

| Evidence | Why needed | What must be protected |
| --- | --- | --- |
| Request ID, organization, business type | Establishes scope | Prevent cross-tenant record mixing |
| Verified initiator and approver | Verifies actor independence | Identities never sourced from self-declared client fields |
| Role/policy ID, permission scope, decision result | Explains allow or deny rationale | Restrict viewing of detailed policy internals |
| Approved version or content digest | Detects post-approval tampering | Link to trusted snapshot |
| Timestamp, event source, correlation ID | Traces chain and investigates errors | Appropriate clock sync, tamper protection |
| Job ID, partner command, idempotency key | Reconciles execution and prevents duplicates | Avoid logging unnecessary sensitive payment details |
| Partner outcome and reconciler | Verifies execution matches decision | Never let executor freely alter reconciliation evidence |
| Policy edits or break-glass activations | Detects control bypasses | Executing actors cannot delete sensitive history |

Separate log write/read permissions **from** execution privileges. Use storage with risk-appropriate tamper resistance, admin controls, deletion monitoring, and external data cross-checks. Append-resistant logs can still record false facts if initial identities or events are untrusted; therefore bind logs to verified transactional state.

**Independent reconciliation** checks actual outcomes against approved orders and external receipts. For instance, cross-check settled payments from the payment provider against requests involving two eligible actors, matching recipient and amount. Reconcilers should not hold unchecked rights to edit both receipts and outcomes to "make numbers match".

## 12. SoD testing matrix

Test both normal flows **and** scenarios where one actor attempts to complete the entire chain. Tests must inspect **state, data, jobs, permissions, and external outcomes** rather than checking HTTP status codes alone.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | A creates request, authorized B approves current version, worker executes within scope | Flow completes; evidence binds A, B, and approved snapshot |
| T02 | A self-approves a request created by A | Rejected; stays `SUBMITTED`; no execution job created |
| T03 | A uses a secondary account also belonging to A to approve, when policy requires two humans | Rejected per verified underlying principal |
| T04 | B differs from A yet lacks permissions/limits for the request | Rejected; state unchanged |
| T05 | A submits forged `approverId=B` or `approved=true` in request | Backend ignores self-declared proof; grants nothing |
| T06 | B approves version 2 content; A edits amount or beneficiary to version 3 | Old approval invalid for new version; re-approval required |
| T07 | Concurrent edit and approve requests | Only transaction matching state/version commits; unapproved version never executes |
| T08 | PDP unavailable or returns `Indeterminate` | Neither approves nor executes; log error distinctly from `Deny` |
| T09 | Unauthorized actor calls internal API to set `EXECUTED` | State unchanged; authorization enforced at write point |
| T10 | Worker receives forged job or stale approval version | Rejected/held; sends no outbound order |
| T11 | Worker retried after partner timeout | Uses idempotency and reconciliation; no duplicate transfer from retry |
| T12 | Creator edits approver configuration or self-grants strong role | Constrained by independent admin controls; alert emitted |
| T13 | Delegate equals creator or delegated via invalid path | Lacks approval rights per delegation rules |
| T14 | Break-glass used | Strictly per defined workflow; evidence captures user, scope, duration, post-event review |
| T15 | Audit or identity source fails | Follows defined security rules; never flips sensitive step to `Permit` |
| T16 | Operator directly edits DB/queue with runtime credentials | Routine credentials cannot bypass state or alter evidence |

### Pseudocode for testing self-approval and post-approval tampering

```ts
// Business-level pseudocode; test doubles must reflect real policy behavior.
test("creator cannot approve own request", async () => {
  const creator = fixtures.verifiedHuman("person-A");
  const payment = await fixtures.submittedPayment({
    requesterPersonId: creator.personId,
    amount: 5_000_000
  });

  const outcome = await api.approvePayment(creator, payment.id);

  expect(outcome.kind).toBe("forbidden");
  expect((await payments.get(payment.id)).status).toBe("SUBMITTED");
  expect(await jobs.countForPayment(payment.id)).toBe(0);
});

test("do not execute content modified after approval", async () => {
  const payment = await fixtures.paymentApprovedAtVersion(2);
  await fixtures.forceNewProposalVersion(payment.id, {
    version: 3,
    amount: 500_000_000
  });

  const result = await executor.run({
    paymentId: payment.id,
    approvedVersion: 2
  });

  expect(result.kind).not.toBe("executed");
  expect(await provider.countTransfersFor(payment.id)).toBe(0);
});
```

For T03, a **source mapping both accounts to the same real principal** is needed; if the product lacks that capability, explicitly document the limitation and design compensating controls when reviewing business requirements. For T11, duplicate-prevention depends on the external service's idempotency contract or reconciliation, never solely on API tests.

### Complete test evidence

A PASS record should capture: request ID, identities/actors used, inputs and version, applied policy, check points, final state, side effects in DB/queue/partner, and audit events. When a fail-secure branch blocks a transaction, verify **no order was silently dispatched** before the API reported failure.

## 13. Applied scenario: production permission changes

An engineering team manages a production system. Currently developers can request `cluster-admin`, self-assign roles, release configs, and edit logs. Upon account compromise or error, one actor can escalate privileges and conceal changes.

Proposed workflow organization:

```mermaid
flowchart LR
    DEV["Proposing engineer"] -->|"Specify scope + reason"| REQ["Change request"]
    REQ -->|"Check permissions & conflicts"| APR["Independent approver"]
    APR -->|"Approve exact version"| PIPE["Pipeline with dedicated deploy identity"]
    PIPE -->|"Only required privileges"| PROD["Production resources"]
    PROD --> LOG["Deployment evidence"]
    LOG --> REV["Reviewer / reconciler"]
```

**Specific constraints:**

- The proposing engineer cannot self-approve their own request, even if allowed to review code on other changes.
- Pipeline executes strictly **approved artifacts/manifests and versions**; a new commit or config requires a new confirmation cycle per policy.
- Deploy role only updates permitted resources/namespaces; lacks rights to alter all IAM or self-assign cluster-admin unless required by duty.
- Rights to create/edit approval policies and delete logs sit under separate control from code editors or deploy triggers.
- Maintenance tasks use **short-lived privilege elevation**, never making `cluster-admin` a standing default for developer or CI accounts.

**Practical evaluation:** "Someone approved the PR" is insufficient if that person lacks authority for that change type and production scope. A separate pipeline is also insufficient if engineers can directly edit pipeline secrets, alter protected branches, or self-grant deployment control. Map **effective permissions**, not just roles written on paper.

## 14. Practical exercise

**Context:** A platform allows creating and approving customer refund requests. Currently support staff hold `refund.create`, `refund.approve`, and `refund.execute`; the backend checks only the role per API without storing who created/approved. The worker transfers money to the receiving account supplied in the queue payload. When the authorization service fails, the API falls back to allow to avoid processing delays.

Perform these tasks:

1. Identify **assets, actors, and at least four trust boundaries** in the refund flow.
2. Write **three testable security requirements** preventing single-actor completion, protecting approved content, and keeping fail-secure behavior on errors.
3. Design states from **proposal → approval → execution → reconciliation**, specifying actors and conditions for each step.
4. Build a permission matrix for creator, approver, worker, and reconciler; list permissions denied to each role.
5. Point out **three bypass paths** arising from secondary accounts, post-approval payload edits, or queue/worker tampering.
6. Write at least **six tests**: valid case, self-approval, exceeding limit, post-approval recipient change, policy failure, and retry after payment-system timeout.
7. Propose handling when approvers are absent while preserving clear accountability, and how to verify an emergency admin account does not become routine workflow.

**Reference hints:** Scope permissions by duty and resource; store **verified principal, snapshot, and request version**; creator cannot approve the same transaction; approver cannot silently alter content; worker consumes jobs from trusted sources, executes strictly active approvals, and enforces idempotency. When permissions cannot be verified, workflow pauses in pending state and issues no refund commands. Reconcilers inspect real outcomes from trusted sources and cannot arbitrarily edit both evidence and transactions.

## 15. Pre-deployment architecture review checklist

1. Can any actor **propose, approve, execute, and confirm** the same record through direct or indirect permissions?
2. Does the system distinguish **accounts** from **real humans or controlling parties** when business rules require independent individuals?
3. Are conflicting actions defined per **transaction type, limit, and risk tier**?
4. Is SoD enforced in the backend, service, or database? Do any routes, batch jobs, or admin tools skip it?
5. Do approvals bind to **exact content, version, resource, actor, and timestamp**?
6. What happens on two concurrent requests, replayed old versions, or revoked privileges?
7. Can an actor alter approver lists, delegation rules, policies, executor rights, or audit history?
8. When identity or policy systems fail, do sensitive actions **fail secure** with zero side effects?
9. Do substitute-approver and break-glass processes have criteria, time limits, accountability, and re-verification evidence?
10. Are **valid paths, bypass paths, post-commit data, and external side effects** all tested?

## Key takeaway

**Preventing one actor from completing an entire workflow** requires separating responsibilities at **both the permission level and the individual transaction level**. An effective SoD design verifies real actors, blocks self-approval in the backend, locks approved content and versions, constrains executors and admin paths, fails securely without self-granting rights, and maintains independent reconciliation evidence. **UI step counts or differently named accounts are not enough**; prove through testing that no single principal can bypass all mandatory controls within the defined risk scope.
