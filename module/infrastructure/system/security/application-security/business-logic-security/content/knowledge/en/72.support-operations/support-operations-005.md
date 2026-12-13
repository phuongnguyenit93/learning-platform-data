# Support escalation: Safe Support Escalation for Business Operations

## 1. Objectives and Scope

Support escalation is the process of routing a support request to a person or team with the required expertise, accountability, and authority to handle it. Within the **Support Operations** chapter, this topic focuses on preventing support workflows from becoming a bypass to skip approvals, alter prices, act without proper authorization, or execute a transaction multiple times.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on protecting business rules when humans intervene via internal tools: business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack scenario testing.

After this lesson, learners will be able to:

- Distinguish specialist escalation, approval-authority escalation, and security incident escalation.
- Design escalation records with clear evidence, object scope, and accountable owners.
- Bind approvals to the exact action and reviewed data.
- Preserve business invariants when support staff act concurrently or resubmit requests.
- Handle timeouts, emergency access, and case closure while retaining reconcilability.

The roles, limits, and timelines below are illustrative designs for an e-commerce system. In practice, each organization must define its own policies; do not treat the numbers in this lesson as mandatory standards.

## 2. Why Can Support Escalation Create Logic Vulnerabilities?

A customer reports that a cancelled order has not been refunded. Frontline staff see a "processing" status, while the customer sends a banking app screenshot asserting they have not received the funds. The agent asks a supervisor to "re-issue the refund quickly."

There are at least three distinct possibilities:

1. The refund command was never created, so creating a valid command may be needed.
2. The refund command was sent, but the system has not received the outcome yet, so lookup and reconciliation are needed.
3. The refund already succeeded, while the UI or statement cycle has not reflected it yet, so creating another command will cause financial loss.

If the handler relies solely on verbal claims or screenshots, the support workflow can turn an undetermined outcome into a duplicate refund. The fact that the operator holds an internal account does not prove the action is valid.

| Pressure Situation | Common Mistake | What Must Be Protected |
| --- | --- | --- |
| Customer claims a manager already agreed | Skipping the approval record | Approvals must be verified inside the system |
| Frontline staff asks a higher-privileged person to act on their behalf | Borrowing the escalation recipient's authority | Permissions must bind to the action, object, and actual accountability |
| Two agents pick up two tickets for the same order | Each agent creates a refund | Limits and state must be checked concurrently on the backend |
| Customer changes payout account while awaiting approval | Reusing the old approval for the new destination | Changing critical data must invalidate prior approvals |
| Customer repeatedly demands a higher manager | Hunting for someone willing to bypass process | History and decisions must follow the same business case |
| Widespread incident increases request volume | Granting broad permissions or running ad-hoc scripts | Narrow operations, control impact, and reconcile in batches |

One boundary must stay clear: urgency determines coordination speed; it does not grant authority to alter money, state, or recipients.

## 3. Choosing the Right Escalation Type and Recipient

### 3.1. Three Escalation Paths

**Specialist escalation** applies when frontline staff lack diagnostic capability. For example, the payments team checks why a webhook was not recorded. This escalation may require only permission to view masked data.

**Business-approval escalation** applies when the action is valid but exceeds the intake handler's decision authority. For instance, a goodwill reimbursement needs confirmation from an authorized person. The approver is accountable for the decision within their granted scope.

**Security or fraud escalation** applies when there are signs of impersonation, account takeover, anomalous beneficiary changes, multiple accounts claiming benefits together, or suspicious insider behavior. The security/fraud team decides appropriate controls; support staff do not make ad-hoc conclusions by intuition.

A single case may need all three paths. In that situation, there must be one primary coordinator while each team accepts specific tasks. Bouncing a ticket across queues without an accountable owner wastes time and easily triggers overlapping actions.

### 3.2. Illustrative Responsibility Matrix

| Role | Primary Responsibility | Illustrative Operation Scope |
| --- | --- | --- |
| L1 Support | Intake, verify per procedure, gather evidence | View masked status; create proposals |
| L2 Support | Analyze flows and cross-check records | Propose actions within assigned tenant and case group |
| Business Approver | Evaluate validity and limits | Approve or reject a specific proposal |
| Payments Team | Verify money outcomes and handle reconciliation | Query provider; execute commands via controlled service |
| On-Call Engineering | Diagnose app bugs and recover flows | Fix bugs or run defined recovery jobs |
| Security/Fraud | Assess abuse signals | Apply restrictions within granted scope |
| Case Coordinator | Track owner, deadlines, and outcomes | Coordinate; coordination permission does not include money approval |

Team names alone are insufficient to grant permissions. An engineer with system access must still hold appropriate authorization to create a refund transaction. Likewise, a manager outside the tenant or above their limit does not become a valid approver merely by title.

The backend must check permissions on every request and every object, apply least privilege, and deny when no allowing policy exists. These foundational principles are stated in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. Escalation Record: Sufficient, Trustworthy Data

A good record must let the recipient answer: who requested, which object is involved, what change is desired, which evidence has been verified, and who is currently accountable.

| Data Group | Recommended Contents | Control Requirements |
| --- | --- | --- |
| Case identity | `caseId`, related request IDs, assignee | Can link tickets sharing the same issue |
| Scope | Tenant, customer, order, payment transaction | Derived from backend-authorized data |
| Requester verification | Method, timestamp, assurance level, outcome | Separate account ownership from transaction decision authority |
| Issue description | Observed behavior, timestamp, expected state | Distinguish verified facts from statements |
| History | Created commands, prior attempts, external outcomes | Look up before creating any new action |
| Proposed action | Operation type, amount, currency, target, reason | Structured; not merely free-form text |
| Risk and routing | Fraud signals, impact, receiving team | Never let customers self-determine risk level |
| Decision | Approver, proposal version, expiration, reason | Persisted in system; revocable |
| Evidence | Log references, documents, reconciliation IDs | Separate access control and limit sensitive data |

Customer-submitted screenshots are input data to evaluate. Payment outcomes should be checked against the transaction ledger and authenticated provider channels. A phone number typed in a ticket does not automatically become a trusted verification channel.

When account takeover is suspected, route to a dedicated recovery or investigation workflow. Never ask customers to send passwords, OTPs, or tokens to support staff. If step-up verification is required, the customer completes it on an official interface; staff receive only the outcome permitted by their role.

Escalation info can be summarized as follows; all identifiers are synthetic:

```json
{
  "caseId": "CASE-205",
  "tenantId": "TENANT-A",
  "paymentId": "PAY-481",
  "verification": {
    "status": "VERIFIED",
    "method": "AUTHENTICATED_SUPPORT_PORTAL"
  },
  "facts": {
    "capturedAmountMinor": 1200000,
    "confirmedRefundAmountMinor": 300000,
    "pendingRefundAmountMinor": 200000,
    "currency": "VND"
  },
  "proposedAction": "RECONCILE_EXISTING_REFUND",
  "assignedTeam": "PAYMENTS",
  "ownerId": "STAFF-17",
  "evidenceRefs": ["EVIDENCE-91", "TRACE-481"]
}
```

This example chooses to reconcile the pending item. It does not yet propose a new refund. Tenant and payment values in the record must have their relationships validated by the backend; their presence in JSON creates no trust.

## 5. Classifying Urgency and Escalation Conditions

Distinguish **operational impact** from **action risk**. An outage preventing many customers from viewing status has high operational impact, whereas a single request changing a payout beneficiary can still carry high risk.

| Illustrative Case | Routing | Immediate Action |
| --- | --- | --- |
| Status question, consistent data | L1 or L2 | Explain status within permitted scope |
| Internal state diverges from provider | Payments and engineering | Reconcile; block duplicate compensating commands while outcome is unknown |
| Proposal exceeds handler's limit | Appropriate approver | Keep proposal in pending-approval state |
| Beneficiary change or suspected takeover | Security/fraud and business | Step-up verification; restrict sensitive actions per policy |
| Multiple cases sharing same refund bug | Incident coordinator, payments, engineering | Group signals into shared incident; preserve per-transaction history |
| Suspected staff abuse | Authorized internal investigation channel | Restrict disclosure; preserve evidence and review access rights |

Escalation conditions should be observable rules: exceeding limits, lacking trusted evidence, unknown state, disputes, or conflicting ownership. They should not be triggered simply because a customer name-drops a titled executive.

SLAs must define response deadlines, recipient takeover deadlines, and fallback routes on breach. If no authorized person is available, the case continues waiting or applies permitted containment measures. Auto-approving because an SLA is about to breach creates a predictable exploitation path.

## 6. Invariants to Maintain Across All Support Tiers

A business invariant is a condition that must always hold after every valid mutation. For the refund system in this lesson, we can define:

### 6.1. Right Object and Right Scope

The operator must be authorized to perform the action on the exact tenant, case, and transaction. The backend must verify relationships among objects rather than merely checking that each ID exists.

For example, permission to view `CASE-205` does not allow attaching a transaction from another tenant to that case. Permission to view a transaction also does not implicitly include permission to refund it.

### 6.2. Never Exceed Refundable Amount

In a simplified model without disputes or other adjustments:

```text
confirmed refunds + reserved for unfinished commands
    + new refund amount <= captured amount
```

Using the earlier figures, the remaining reservable amount is:

```text
1,200,000 - 300,000 - 200,000 = 700,000 VND
```

The pending 200,000 VND still consumes capacity. Never release it automatically just because one call timed out. In real systems, the formula must include disputes, adjustments, and other holds per the product's ledger model.

Money must carry its currency and be represented by an appropriate numeric type, such as integers in the smallest unit or decimal types with explicit rules. Never add or compare amounts across currencies; never use binary floating-point numbers for limit decisions.

### 6.3. Independent Approval Per Policy

In the illustrative design, the proposal creator cannot approve their own proposal. Two accounts belonging to the same employee must still count as the same person for this rule. The backend checks stable personnel identity and assignment relationships rather than merely comparing usernames.

The executor may be the proposer if policy allows, provided they hold valid execution authority. Separating proposer and approver does not mean every system always needs three distinct people.

### 6.4. Approvals Bind to Specific Data

An approval must reference at least:

```text
commandId + commandVersion + tenantId + targetId + action
+ amount + currency + destination + applicable conditions + expiration
```

Changing the amount, destination, or action must create a new version and require re-review. If using a digest to verify content, the backend must build the digest itself from a canonical representation and validate the approval record; a hash string sent by the client proves nothing.

### 6.5. One Business Action Does Not Produce Multiple Effects on Retry

A refund command carries a stable identifier all the way from the support tool to the payment system. Resending the same command returns only existing progress or outcomes. Simultaneously, business rules must prevent creating two distinct commands for the same single refund obligation.

Uniqueness of the obligation must be clearly defined, e.g., by return-request line item ID. Putting a unique constraint solely on `paymentId` would be too strict if the system allows multiple valid partial refunds.

### 6.6. Decisions and Outcomes Are Traceable

Every sensitive mutation must link to the proposer, approver, executor, permissions used, policy version, and actual outcome. Closing a ticket does not invalidate retention requirements or erase financial history.

Exceptions to a product policy may be allowed if a dedicated exception action is defined, such as issuing goodwill credit from an approved budget. That action still needs its own limits and separate accounting; never edit old prices or corrupt totals to represent an exception.

## 7. State Machine: Separating Support Cases from Business Commands

A support case describes human work. A business command describes a state-changing effect in the system. These two objects require separate lifecycles.

A case can move through `OPEN → TRIAGED → ESCALATED → IN_PROGRESS → RESOLVED → CLOSED`. Reopening a case allows continued communication; it does not automatically re-execute an already completed refund command.

Illustrative state machine for a sensitive command:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Verify and submit proposal
    PENDING_APPROVAL --> APPROVED: Authorized approver approves
    PENDING_APPROVAL --> REJECTED: Rejected with reason
    APPROVED --> NEEDS_REVIEW: Data or preconditions changed
    NEEDS_REVIEW --> PENDING_APPROVAL: Submit new version
    APPROVED --> EXPIRED: Expired before execution
    APPROVED --> REVOKED: Revoked before execution
    APPROVED --> EXECUTING: Checked and reserved successfully
    EXECUTING --> SUCCEEDED: Confirmed succeeded
    EXECUTING --> FAILED_CONFIRMED: Confirmed no effect
    EXECUTING --> RECONCILING: Outcome undetermined
    RECONCILING --> SUCCEEDED: Reconciled succeeded
    RECONCILING --> FAILED_CONFIRMED: Reconciled confirmed failed
    SUCCEEDED --> [*]
    FAILED_CONFIRMED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Transition conditions must be enforced server-side. The UI only displays eligible options; hiding buttons does not protect the API. OWASP likewise recommends preserving step ordering, protecting authorized data, and checking transaction authorization right before execution in the [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Contested state transitions must be explicitly defined:

- If a proposal is modified before execution starts, prior approval becomes invalid.
- If permissions are revoked before the execution check point, the system rejects the command.
- If revocation arrives after the command has been accepted and dispatched externally, it cannot be assumed the external effect stopped. Track the outcome and use cancellation or compensation flows if available.
- `FAILED_CONFIRMED` is used only with proof that no effect occurred. Timeouts or dropped connections are insufficient for that conclusion.

The execution acceptance boundary is an engineering decision that must be documented. Services must agree on that boundary to avoid one screen showing "revoked" while another system silently dispatches the transaction.

## 8. Designing Support Tools and Temporary Grants

Support tools should expose clear business-meaningful actions, such as `requestRefund`, `approveRefund`, `reconcileRefund`, or `freezeSensitiveChanges`. Avoid an endpoint that edits arbitrary order fields or a generic `skipValidation=true` parameter.

Every action must simultaneously check:

```text
actor + action + tenant + object + current state
+ limits + assignment + approval + permission expiration
```

The backend obtains the staff identity from the authenticated session or trusted service context. Never use `actorId`, `approvedBy`, or roles sent by the client as authorization grounds. If an internal service calls on someone's behalf, preserve both the service identity and the initiating staff member.

For temporary privileges, a grant might carry scope such as:

```json
{
  "grantId": "GRANT-31",
  "staffId": "STAFF-17",
  "caseId": "CASE-205",
  "tenantId": "TENANT-A",
  "actions": ["refund.execute"],
  "resourceIds": ["PAY-481"],
  "maxAmountMinor": 700000,
  "currency": "VND",
  "expiresAt": "2026-11-22T10:15:00Z"
}
```

This grant merely illustrates structure. Final authorization still depends on current state, approvals, and remaining refundable amount. Expiration must be checked on the backend; closing a browser tab or hiding a button does not revoke issued authority.

If the system caches permissions, define acceptable revocation latency. For high-risk monetary actions, this design requires checking authoritative grant status right at the command acceptance point rather than trusting a non-expired token whose underlying grant was revoked.

## 9. Safe Execution: Transactions, Reservations, and Idempotency

### 9.1. A Ticket Is Not a Database Transaction

An escalation workflow can span hours. Do not hold database transactions or locks open while waiting for approval. Persist proposals and approvals as durable records, then open a short transaction when accepting execution.

Inside that transaction, the system must re-check mutable data, reserve limits, create the execution record, and write the outbox event. Balance checks made when creating the ticket do not substitute for checking at this moment.

### 9.2. Java Pseudocode for the Command Acceptance Point

The snippet below illustrates responsibility boundaries, not standalone runnable code. Repositories must implement real database locking or conditional updates and uniqueness constraints.

```java
ExecutionReceipt executeApprovedRefund(UUID commandId, StaffPrincipal actor) {
    return transactions.required(() -> {
        // Load related objects from server-stored relationships.
        // Lock in the exact same order across all related mutation flows.
        ExecutionContext ctx = repository.lockContextInFixedOrder(commandId);
        Instant now = clock.instant();

        authorization.requireScopedExecution(actor, ctx, now);

        // Resending the same command does not create an extra transaction.
        if (ctx.command().hasExecution()) {
            return executions.currentReceipt(ctx.command().executionId());
        }

        ctx.command().requireState(APPROVED);
        approvals.requireValidForCurrentVersion(ctx, now);
        approvals.requireIndependentRequesterAndApprover(ctx);
        businessRules.requireRefundAllowed(ctx);

        // Include unfinished reservations when calculating limits.
        Reservation reservation = ledger.reserveRefundWithinLimit(ctx);
        Execution execution = executions.createUniqueForCommand(ctx);

        // Same transaction as reservation and execution record.
        outbox.appendRefundRequested(execution, reservation, ctx);
        ctx.command().markExecuting(execution.id());
        audit.appendAcceptedExecution(actor, ctx, execution, now);

        return ExecutionReceipt.accepted(execution.id());
    });
}
```

`authorization.requireScopedExecution` must check both current permissions and the case–tenant–transaction linkage. `requireValidForCurrentVersion` checks approval status, approver, authority scope, expiration, and approved data. `requireRefundAllowed` checks business conditions such as disputes or payment state.

All flows that alter refundable amounts must participate in the same synchronization mechanism. Locking only the command record is insufficient when two different commands affect the same payment. Aggregate record locks, conditional updates, or appropriate isolation levels may be used, provided the invariant is proven under concurrency.

If a unique constraint faces contention, the failed transaction must roll back. On retry, re-run the entire decision using fresh state; never continue using values read from a failed transaction.

### 9.3. Provider Communication and Unknown States

Never hold internal transactions open during network calls to a payment provider. The first transaction records the reservation, execution, and outbox. A worker reads the outbox and dispatches externally.

The worker must:

1. Use a stable execution identifier as the basis for the provider-side idempotency key, if supported by the provider.
2. Reuse that same key across attempts for the same execution; never generate new keys per button click or per ticket.
3. Handle duplicate outbox deliveries and multiple concurrent workers.
4. Verify callbacks, reconcile transactions, and prevent recording the same outcome twice.
5. In an outcome-update transaction, convert the reservation to a refunded amount or release it once confirmed no effect occurred.

An outbox preserves consistency between internal mutations and the intent to emit an event. It does not by itself guarantee the external system creates only one effect. Review the provider's idempotency contract, key scope, and key retention duration.

Once the key retention window expires, resending the same key string may no longer be treated as duplicate by the provider. When outcomes are uncertain, prioritize lookup by transaction reference and reconciliation. For providers lacking both deduplication and reliable lookup, a dedicated handling procedure is needed; do not promise "exactly once" solely from the internal backend.

### 9.4. Two Layers of Deduplication

| Layer | What Does It Prevent? | Example |
| --- | --- | --- |
| Transport or command retry duplicates | One command executed multiple times | Resending a `commandId` that already has an execution returns the current outcome |
| Business obligation duplicates | Multiple distinct commands claiming the same entitlement | Two tickets referencing one refund line item can consume that obligation only once |

If the API accepts an idempotency key from clients, the key must have explicit scope and bind to canonicalized request content. Same key with different content must be rejected. Clients rotating keys must never bypass monetary invariants or refund-obligation constraints.

## 10. End-to-End Case Handling Workflow

Suppose a customer in `TENANT-A` requests an additional 700,000 VND refund on a 1,200,000 VND payment. The internal ledger records 300,000 VND refunded and 200,000 VND pending.

**Step 1 — Intake and Verification.** L1 verifies via the official support channel, identifies the right payment, and links related tickets to one coordination case. Staff clearly record the 200,000 VND as inconclusive, never marking it "failed" based solely on customer claims.

**Step 2 — Diagnostic Escalation.** The payments team looks up the pending command. If that transaction succeeded, the system records the outcome once. If confirmed failed with no effect, release the reservation per designed rules.

**Step 3 — Define New Action.** If additional refund need remains valid, L2 drafts a proposal with specific amount, currency, refund obligation, and destination. The backend recalculates limits. If unresolved factors could affect refund eligibility, the proposal must wait for clarification per policy.

**Step 4 — Approval.** An authorized person reviews the captured snapshot for the proposal version, inspects evidence, and decides. Approval records the version, expiration, and conditions. If the customer changes the request afterward, re-review is triggered.

**Step 5 — Execution Acceptance.** The backend checks current permissions and invariants in a short transaction, reserves limits, and creates a unique execution. If another agent just consumed the limit, the proposal must be re-evaluated; never execute using stale balances.

**Step 6 — Outcome Tracking.** A worker sends the command, receives the outcome, or routes to reconciliation. Support staff view the progress of the existing execution rather than creating a new execution "just to be safe."

**Step 7 — Resolution and Case Closure.** Communicate only verified outcomes. If an undetermined transaction remains, the case must continue tracking or explicitly link to a reconciliation case with an accountable owner. Closure criteria must ensure pending items are never dropped from tracking.

An appropriate message when the outcome is unknown might be: "Your refund request for this transaction is under reconciliation. Our payments team has received case CASE-205. We will update you once the result is verified." External messages need not disclose fraud detection rules or other staff members' details.

## 11. Break-Glass: Scoped Emergency Access

Break-glass is a pre-designed emergency privilege mechanism for exceptional situations. For this lesson, it grants only defined actions, scoped to specific cases or incidents, for a short duration.

For example, a duplicate-refund incident might require granting the on-call engineer authority to pause a payment-flow worker or block new command creation within the affected scope. Pause authority does not mean editing the ledger, changing beneficiaries, or deleting audit logs.

A break-glass request must record:

- Situation, impact, and reason emergency access is required.
- User, resource scope, permitted actions, and expiration timestamp.
- Strengthened authentication mechanism per policy and the authorizing party.
- Plan for outcome monitoring, revocation, and post-incident review.

In the illustrative design, refunds still require independent approval; route rapidly to an on-call approver rather than dropping approval. If an organization allows certain protective actions to run first and be reviewed afterward, list those exact actions and conditions explicitly. Exception privileges must never generalize to monetary mutations.

When no authorized person is available, continue collecting evidence or apply already-permitted containment measures. Shared accounts, shared passwords, or arbitrary database access destroy accountability and are not suitable break-glass designs for this workflow.

After the incident, revoke access in the authorization system, verify effective permissions have expired, inventory actions taken, and reconcile impact. Closing the incident ticket does not substitute for these steps.

## 12. Audits and Evidence to Trace Decisions

Chat transcripts and ticket notes explain context, while the backend needs structured audits for sensitive decisions. Key events include creating or editing proposals, approvals, rejections, permission revocations, execution acceptance, reconciliation, and outcome recording.

Illustrative synthetic event:

```json
{
  "eventType": "SUPPORT_REFUND_EXECUTION_ACCEPTED",
  "occurredAt": "2026-11-22T10:00:00Z",
  "actorStaffId": "STAFF-17",
  "approverStaffId": "STAFF-42",
  "caseId": "CASE-205",
  "tenantId": "TENANT-A",
  "paymentId": "PAY-481",
  "commandId": "CMD-63",
  "commandVersion": 3,
  "executionId": "EXEC-63",
  "grantId": "GRANT-31",
  "amountMinor": 700000,
  "currency": "VND",
  "stateBefore": "APPROVED",
  "stateAfter": "EXECUTING",
  "policyVersion": "refund-policy-7",
  "correlationId": "CORR-821",
  "outcome": "ACCEPTED"
}
```

`ACCEPTED` indicates the system accepted execution; it does not confirm the money was refunded. Confirmed success requires a separate event based on authoritative confirmation.

OWASP recommends logging sufficient details on when, where, who, and what happened, while stripping or protecting sensitive info such as passwords, tokens, and payment details in the [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Applying this to our workflow:

- Store necessary reference IDs; restrict data viewing by tenant and role.
- Do not copy entire conversations or sensitive documents into every event.
- Normalize reason fields and sanitize inputs to prevent log-line forging.
- Protect the audit store against unauthorized modification/deletion, synchronize clocks, and maintain cross-system correlation.
- Log denied actions as well, especially attempts to swap objects or bypass ordering.

Denial records inside a rolled-back transaction are lost without a separate write mechanism. Audit design must distinguish events tied to committed mutations from denial events without business mutations.

For monetary operations in the example, if the mandatory audit record cannot be durably stored alongside the acceptance decision, the transaction must fail. If only a centralized log analytics pipeline is temporarily down while the local audit/outbox remains durable, execution may continue and resync per policy. Explicitly define behavior for each failure type rather than treating all logging failures identically.

## 13. Testing Logic Attack Scenarios

Tests must go directly through the API or authorized application services using synthetic data in a controlled environment. A UI displaying correctly does not prove the backend upholds invariants.

| Test Scenario | Observable Expected Outcome |
| --- | --- |
| Staff authorized only in tenant A submits payment from tenant B | Rejected; no data modified; audit does not leak B's data to A |
| Attach a different payment to a viewable case | Relationship check fails if payment is outside permitted case scope |
| Call execute while proposal is unapproved | No reservation, execution, or external command created |
| Creator uses another account of the same employee to approve | Independence rule by personnel identity still blocks |
| Change amount or destination after approval | Old version cannot be executed; requires re-approval |
| Call execute after grant or approval expired | Backend rejects at command acceptance point |
| Revoke permissions concurrently with execution | Outcome follows published acceptance boundary; no contradictory state |
| Resend the same command multiple times | Only one execution and one valid effect; subsequent calls receive existing result |
| Reuse same idempotency key with different content | Rejected due to content conflict |
| Create two commands with different keys for same refund obligation | Obligation constraint prevents double consumption |
| Two different refunds compete for remaining limit | Total refunded and reserved never exceeds limit |
| Provider processes successfully, but response is lost | Transitions to tracking/reconciliation; does not auto-create compensating refund |
| Callback or outbox redelivered | Outcome and ledger entry recorded only once |
| Mandatory audit store fails to write | Monetary operation does not commit in this design |
| Close and reopen ticket | Does not re-execute completed commands |
| Break-glass expires while login session remains open | Backend rejects subsequent actions outside active permissions |

For concurrency tests, use synchronization points so two requests genuinely contend for the same resource and verify post-commit data. Do not just count HTTP codes: cross-check reservations, executions, ledger entries, outbox, and simulated provider-side effects.

For timeout tests, simulate the case where the provider received the command but the response was lost. This differs from a connection failure before sending the command; both must be handled according to the ability to determine the actual outcome.

## 14. Short Runbook for On-Call Responders

1. Identify coordinator, tenant, business object, and related tickets.
2. Check requester verification level; separate unverified claims from confirmed facts.
3. Look up existing commands, reservations, and external outcomes before creating new actions.
4. Classify escalation path: specialist, approval, security, or multi-path coordination.
5. Create a structured, versioned proposal; allow decisions only from properly authorized personnel.
6. Execute through services enforcing invariants, short transactions, and deduplication.
7. When outcomes are unknown, monitor the existing execution and reconcile; release reservations only with basis.
8. Confirm outcome, revoke temporary grants, verify audit logs, and close the case per defined criteria.

Useful metrics for process improvement include takeover time, count of cases bounced across multiple teams, age of transactions under reconciliation, count of duplicate actions blocked, expired grants not yet verified revoked, and unreviewed break-glass actions.

Never evaluate support effectiveness solely by ticket-closure speed. If speed rises while unreconciled items are forgotten or permission exceptions multiply, the system is accumulating operational and business risk.
