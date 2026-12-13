# Administrative dual control

## 1. Objectives and scope

In the **Administrative Controls** chapter, *administrative dual control* is a mechanism requiring authorized participation from at least two independent people before a sensitive administrative operation is executed. The goal is to reduce the likelihood that one person proposes, authorizes, and causes high-impact changes alone.

In business logic security, a validly logged-in administrator can still break rules: refunding more than allowed, adjusting prices without basis, granting permissions to an account they control, or disabling duplicate-submission protections. Dual control places change authorization into a workflow that can be verified and enforced on the backend.

After this lesson, learners can:

- Select operations requiring multi-person control based on business impact.
- Distinguish two independent people from two accounts, two roles, or two authentication steps.
- Bind approval decisions to the exact action, object, version, and data.
- Design state machines, object-level permission checks, and transactions for approval and execution.
- Combine idempotency with invariant checks to prevent duplicate execution.
- Test bypass paths via admin APIs, asynchronous processing, and emergency exceptions.

NIST describes dual authorization in AC-3(2) and separation of duties in AC-5. This lesson translates those principles into an illustrative application model; specific monetary thresholds, roles, and headcounts must be defined by the system's policy. See [NIST SP 800-53 Rev. 5, AC-3(2) and AC-5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf).

## 2. How do two people control one action?

### 2.1. The maker–checker model

The model used throughout this lesson consists of:

- **Maker — creator:** prepares the proposal, locks the data, and confirms submitting that proposal into the workflow.
- **Checker — reviewer and approver:** a different person with appropriate permissions who reviews the proposal and then approves or rejects it.
- **Executor — executing component:** a service or authorized person permitted only to perform the exact authorized action.

In this model, the maker's submission must be a recorded decision on finalized content. An auto-generated draft or a data-entry-only account does not automatically count as a person authorizing the transaction.

How people are counted must be clearly specified in policy:

| Configuration | Minimum participants | Meaning |
| --- | --- | --- |
| Maker confirms and one independent checker approves | Two people | The lesson's maker–checker model |
| Maker and two independent checkers besides maker | Three people | Workflow with two additional approvals |
| One person using two admin accounts | One person | Does not satisfy independence requirement |
| One person logging in and confirming with MFA | One person | Increases identity assurance, does not create dual control |
| Maker and a bot auto-clicking approve under maker's permissions | One person and automation | Does not create a second person's independent decision |

If a specific requirement mandates two approvers in addition to the creator, two checkers must be configured. Calling something "dual control" in the UI does not determine which policy the system actually satisfies.

An automated service executor does not count as an additional approver. Whether the executor needs to be a third human is a separate policy condition.

### 2.2. Separation of duties and dual control

*Separation of duties* splits conflicting responsibilities—for instance, someone managing permissions does not simultaneously manage all audit evidence. *Dual control* requires multiple people to participate in authorizing a specific action.

Static separation can be applied: one person cannot simultaneously hold maker and checker roles for the same business group. Or dynamic separation: one person may hold both roles, but may not approve a request they created themselves.

Even with static role assignment, the backend must verify each request. Role configurations can change, users can have multiple accounts, and permissions from multiple groups can accumulate.

## 3. Running scenario: manual refund

Suppose an e-commerce platform lets the operations team create manual refund requests. Illustrative data:

```text
Tenant: TENANT-DEMO-A
Order: ORDER-DEMO-17
Server-computed valid refund limit: 10,000,000 VND
Already refunded successfully: 2,000,000 VND
Reserved for other refund commands: 1,000,000 VND
New proposal: 6,000,000 VND
```

In terms of available balance, the proposal satisfies:

```text
2,000,000 + 1,000,000 + 6,000,000 <= 10,000,000
```

However, that is not sufficient for execution. The server must also verify that the creator has permission on the order, the amount and refund method are valid, the request is locked, enough independent approvers have approved, and no corresponding execution exists yet.

A hypothetical policy for this lesson:

| Operation | Authorization requirement |
| --- | --- |
| Manual refund up to 5,000,000 VND | Maker confirms and one checker from Finance |
| Manual refund above 5,000,000 VND | Maker confirms, one Finance checker, and one Risk Control checker; all three are different people |
| Change payout destination where permitted by business | Dedicated workflow verifying recipient subject and appropriate approval level |
| Grant sensitive admin permissions | Requester, approver, and grantee must satisfy conflict-of-interest rules |
| Temporarily disable duplicate-refund check | Security-control modification permission and separate time-bounded approval workflow |

These numbers are instructional examples. For a 6,000,000 VND proposal, one checker is insufficient under this hypothetical policy. To illustrate a two-person model, consider a 4,000,000 VND proposal under the remaining conditions.

Dual control does not make an inherently invalid transaction valid. Even with enough approvers, total refunds must still stay within business limits, the tenant must still be right, and the payout destination must still be allowed.

## 4. Writing invariants before designing APIs

### 4.1. Human independence

For a maker and one checker model:

```text
makerHumanId != checkerHumanId
```

With multiple checkers, every checker counted toward the required quorum must differ from the maker and from one another according to a trusted human identity.

Do not compare only `username`, email address, or session ID. One person may own multiple accounts or use both SSO and local accounts. Map authenticated identities to an employee ID or equivalent principal provided by the identity management system.

If the system cannot link multiple accounts belonging to the same person, record that limitation and manage it per risk policy; do not claim independence is guaranteed merely because two `userId` values differ. Shared accounts and shared credentials destroy the ability to prove participation.

Maker and checker identities are obtained from the server-side authentication context. Client-sent `createdBy`, `approvedBy`, or `humanId` fields are never authoritative.

### 4.2. Right permission on the right object

Permissions must be evaluated by the combination:

```text
actor + action + tenant + target + scope + current policy
```

Permission to approve refunds for tenant A does not permit approving tenant B requests. Approval permission up to a limit does not permit approving any amount. Permission to view details does not equal permission to approve or execute.

All business entry points must use the same rules: admin UI, internal APIs, batch jobs, support tools, queue workers, and automated integrations.

OWASP recommends denying by default and checking permissions on every request. Apply this principle even to users holding administrative roles. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.3. Exact authorized content

An approval decision applies to a specific action, not a "blank check" for subsequent changes.

The snapshot used for approval in the example may contain:

```text
{
  tenantId,
  requestId,
  revision,
  operationType,
  orderId,
  relevantOrderVersion,
  paymentId,
  refundAmountMinor,
  currency,
  refundDestinationRef,
  reasonCode,
  evidenceManifestHash,
  makerHumanId,
  policyVersion,
  submittedAt,
  expiresAt
}
```

Money is represented as an integer in the smallest unit defined by the system for that currency, or an exact decimal type with defined scale and rounding rules. Do not use `double` for financial limit decisions. Do not assume every currency has two decimal places.

The server creates a canonical representation of the snapshot and computes a fingerprint. Every approval decision binds to `requestId`, `revision`, and that fingerprint. If the amount, object, destination, or meaningful evidence changes, create a new revision and collect approvals again.

Hashing only aids data verification. Write permissions, decision history, and trust boundaries are what prevent one person from modifying both the snapshot and the hash to forge an approval.

### 4.4. Sufficient valid decisions at execution time

Execution conditions can be described as:

```text
canExecute =
    requestIsApproved
    AND makerConfirmationMatchesSnapshot
    AND requiredIndependentApprovalsAreValid
    AND authorizationIsCurrent
    AND policyStillAllowsExecution
    AND now < expiresAt
    AND targetPreconditionsStillHold
    AND businessLimitsStillHold
    AND requestHasNotBeenCancelled
```

The lesson's policy requires the permissions of transaction authorizers to remain valid at the execution gate. Old decisions remain historical evidence if someone later loses permission, but stop counting as eligible decisions for a new execution.

If an organization uses a different policy on decision validity after staff changes, document it clearly. Do not let permission-cache TTL accidentally dictate business rules.

### 4.5. Execute at most once per intent

One request and revision may have at most one corresponding business execution record. Changing the client's idempotency key does not grant permission to execute again.

Financial invariant in the example:

```text
settledRefunds + activeRefundReservations + proposedRefund
    <= refundableLimit
```

`refundableLimit` is calculated by the server from payment data and product rules. This check must be kept atomic with creating the reservation; two different requests can still compete for the same remaining amount.

## 5. State machine for administrative requests

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Maker locks and confirms snapshot
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    PENDING_APPROVAL --> REJECTED: Rejected
    PENDING_APPROVAL --> CANCELLED: Validly cancelled
    PENDING_APPROVAL --> EXPIRED: Expired
    APPROVED --> NEEDS_REVIEW: Data or conditions changed
    APPROVED --> EXPIRED: Expired before execution
    APPROVED --> CANCELLED: Cancelled before execution commit
    APPROVED --> EXECUTION_COMMITTED: Transaction creates reservation and outbox
    EXECUTION_COMMITTED --> SUCCEEDED: Success outcome confirmed
    EXECUTION_COMMITTED --> FAILED_FINAL: Confirmed not executed and finalized
    EXECUTION_COMMITTED --> OUTCOME_UNKNOWN: External outcome undetermined
    OUTCOME_UNKNOWN --> SUCCEEDED: Reconciliation succeeded
    OUTCOME_UNKNOWN --> FAILED_FINAL: Reconciliation confirmed not executed
```

States represent business decisions. An implementation may add operational retry states, but must not use a network error to revert to `APPROVED` and create a new execution.

Important rules:

- `DRAFT` is editable. On submit, the server freezes the snapshot and records the maker's confirmation.
- Approval decisions may only be created for the pending revision, with proper permissions and identities.
- A rejected request does not automatically become approved merely because a late approval arrives.
- To modify a submitted proposal, create a new revision; the old revision and its decision history are preserved.
- `NEEDS_REVIEW`, `REJECTED`, and `EXPIRED` lead to a new proposal cycle when continuing, without silently reusing old decisions.
- After `EXECUTION_COMMITTED`, canceling the request does not undo side effects that already occurred. Task cancellation or compensation workflows matching actual state are required.

OWASP emphasizes controlling step ordering, protecting transaction data, and enforcing pre-execution validation gates. This state machine applies those practices to administrative operations. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 6. Designing an enforceable approval workflow

### 6.1. APIs express actions, not arbitrary states

An illustrative API set:

```text
POST /admin/change-requests
POST /admin/change-requests/{id}/submit
POST /admin/change-requests/{id}/approve
POST /admin/change-requests/{id}/reject
POST /admin/change-requests/{id}/cancel
POST /admin/change-requests/{id}/execute
GET  /admin/change-requests/{id}
```

Each endpoint checks identity, object-level permission, and current state. The approve request body may contain the expected revision, the fingerprint the approver reviewed, and notes. The server derives checker identity, timestamp, and policy from trusted sources.

Disallow mass assignment of fields such as:

```json
{
  "status": "APPROVED",
  "approvedBy": "other-admin",
  "requiredApprovals": 0,
  "skipApproval": true,
  "executed": false
}
```

The example above represents data that must be rejected or stripped per the DTO contract; it must not alter security decisions. Generic PATCH endpoints must not re-expose these fields either.

The approve API does not accept a new amount, order, or destination account to pass to execution. If the client displays revision 3 while the current version is revision 4, the server returns a conflict so the approver reviews again.

### 6.2. Submission flow

Within an appropriate transaction, the server:

1. Loads the request for the correct tenant and checks creation permission on the object.
2. Validates operation type, currency, destination, and business data from authoritative sources.
3. Computes approval requirements per policy, including role groups and cumulative limits.
4. Freezes snapshot, revision, and fingerprint.
5. Records the maker's confirmation on that snapshot.
6. Transitions to `PENDING_APPROVAL` and writes audit logs.

The client must not self-declare that a request is "low risk." A `riskLevel=LOW` field or an amount tampered with in the browser must not downgrade approval requirements.

Checking limits at submission helps catch invalid requests early. It does not reserve funds unless the system explicitly designs for that; execution must still re-verify remaining capacity.

### 6.3. Approval flow

The server locks the request or uses equivalent concurrency control, then verifies:

- Revision and fingerprint match the submitted content.
- The request is still pending, not expired, not canceled, and not rejected.
- The checker has permissions for the exact tenant, action, object, and amount level.
- The checker differs from the maker by human identity.
- The checker's decision has not already been counted.
- Step-up authentication requirements, if any, have been satisfied for this action.

Then record the decision and recompute valid approver count within the same transaction boundary.

For requests requiring both a finance checker and a risk checker, two distinct people must satisfy the two slots. One person holding both roles must not occupy both slots simultaneously to meet headcount.

Eligibility counting can be described as:

```text
Required slots: [FINANCE_REVIEWER, RISK_REVIEWER]

Find a distinct eligible human for each slot.
Exclude maker and any conflicted participant.
Count only decisions for the exact submitted revision.
```

A simple `COUNT(*) >= 2` cannot replace these checks.

### 6.4. Ensuring the approver understands the action

The approval UI needs to display tenant, operation type, object, before and after values, amount with currency, destination, reason, evidence, and expiration. Creator-entered data must be labeled with its source; do not present self-reported explanations as automated verification results.

For example, the approver should see "Refund 6,000,000 VND for payment PAYMENT-DEMO-9" rather than a context-free "Approve request #817" button.

Step-up authentication reduces the risk of hijacked admin sessions. If using an approval challenge, bind it to the approver, request, revision, fingerprint, purpose, and expiration; do not reuse one confirmation across different requests.

An MFA login at the start of a shift does not prove the person reviewed and agreed to a specific transaction. Likewise, MFA still does not replace the second-person requirement.

## 7. Data and storage constraints

A minimal model:

| Entity | Contents | Constraints to note |
| --- | --- | --- |
| `admin_request_revision` | Tenant, request ID, revision, snapshot, fingerprint, maker, status, expiration | Submitted snapshot immutable; unique per tenant, request, and revision |
| `maker_confirmation` | Confirmer, revision, fingerprint, timestamp | Tied to exact proposal; not inferred from draft existence |
| `approval_decision` | Approver, role group used, revision, fingerprint, decision | Do not count one person multiple times for the same revision |
| `approval_revocation` | Revoked decision, actor, reason, timestamp | Keep history; exclude revoked decisions when evaluating execution |
| `admin_execution` | Request, revision, operation type, snapshot, outcome | Unique by business execution identity |
| `refund_reservation` | Payment, amount, execution ID, status | Do not create two reservations for the same execution |
| `outbox_event` | Event ID, execution ID, event type | Written in the same transaction as execution commitment |
| `audit_event` | Subject, object, state transition, outcome, reason | Protect access and change history |

If the design permits at most one approval decision per person per revision, a unique key `(tenant_id, request_id, revision, reviewer_human_id)` can be used. Retries return the existing decision; conducting a new approval round after revocation creates a new revision. If multiple decisions on the same revision are supported, an explicit model of history and effective decisions is needed—never sum all historical rows.

Relationships among request, order, payment, and execution must preserve exact tenant boundaries. Unpredictable UUIDs reduce ID guessing, but do not replace relationship verification.

Fingerprints and identity fields must not be arbitrarily writable by clients. Executing service accounts should only hold necessary privileges; they should not simultaneously be able to fabricate human decisions and alter audit history.

## 8. Execution transactions and preserving invariants

### 8.1. Checking and writing effects within the same boundary

A common bug is:

```text
1. Read request: approved.
2. Read remaining refundable amount: sufficient.
3. Wait or call another service.
4. Create refund command.
```

In between steps, the request might be canceled, permissions revoked, or another command might consume the remaining funds. This is the time-of-check to time-of-use problem, commonly abbreviated TOCTOU.

For data residing in the same database, the transaction must coordinate state checks, precondition checks, financial reservation, and recording the execution intent. Row locking, conditional updates, or an isolation level matching the design can be used.

Locking only the request is insufficient: two different requests can refund against the same payment concurrently. Aggregate data governing that payment's limit must also be protected.

### 8.2. Java pseudocode for execution commitment

The code below illustrates business logic, not a directly runnable implementation. Transaction, repository, and policy functions express mandatory checks; they must be implemented to fit the concrete architecture.

```java
ExecutionReceipt executeRefund(
        Actor executor,
        RequestId requestId,
        long expectedRevision) {

    return transactions.required(() -> {
        var request = requests.lockForTenant(
                executor.tenantId(), requestId);

        authorization.requireCanExecute(executor, request);
        request.requireRevision(expectedRevision);

        var key = ExecutionKey.forRequest(
                request.tenantId(), request.id(), request.revision());

        var previous = executions.findByBusinessKey(key);
        if (previous.isPresent()) {
            // Return existing result; do not create a new effect.
            return ExecutionReceipt.from(previous.get());
        }

        request.requireState(APPROVED);
        request.requireNotExpired(clock.instant());

        var snapshot = request.submittedSnapshot();
        confirmations.requireValidMakerConfirmation(snapshot);

        var currentPolicy = policies.forExecution(snapshot);
        currentPolicy.requireSnapshotAcceptable(snapshot);

        // Re-verify human independence, permissions, and approval slots.
        approvals.requireCurrentEligibleQuorum(
                snapshot, currentPolicy);

        var ledger = refundLedgers.lockForPayment(
                snapshot.tenantId(), snapshot.paymentId());

        ledger.requireTargetPreconditions(snapshot);
        ledger.requireRefundCapacity(snapshot.amount());
        currentPolicy.requireAggregateLimits(
                snapshot, ledger.currentExposure());

        var execution = executions.createUnique(
                key, snapshot.fingerprint());

        ledger.reserve(execution.id(), snapshot.amount());

        outbox.addUnique(new RefundExecutionRequested(
                execution.id(), snapshot.reference()));

        request.markExecutionCommitted(execution.id());
        audit.recordExecutionCommit(executor, request, execution);

        return ExecutionReceipt.from(execution);
    });
}
```

Returning `previous` occurs after checking access permission and revision. It does not create a new execution, even if the prior outcome is pending or undetermined. The system must not let unauthorized users guess request IDs to view receipts.

All changes creating the execution, reservation, outbox, state, and durable audit in the example commit or roll back together. If required authorization evidence cannot be recorded per design, the transaction must not report success and proceed without a trace.

Permission or policy data in external services does not automatically participate in this database transaction. `requireCurrentEligibleQuorum` is not magic creating cross-system consistency; the next section covers the necessary boundaries.

### 8.3. Two requests competing for the same limit

Suppose a payment only has 7,000,000 VND remaining refundable. Two separate requests, each sufficiently approved, both propose refunding 6,000,000 VND.

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Locks payment limit record | Waits on same resource or encounters conflict requiring retry |
| T2 | Verifies 6,000,000 available and creates reservation | Has not made a decision on stale balance |
| T3 | Commits, 1,000,000 remaining | Re-reads new state |
| T4 | Proceeds with created execution | Rejected due to insufficient remaining limit |

Having sufficient approval only permits the system to evaluate execution; it does not reserve balance at approval time unless a reservation was made.

When locking multiple objects, use a consistent lock order to reduce deadlocks. When a transaction retries due to deadlock or conflict, re-run all relevant checks and preserve the original execution-intent identity.

### 8.4. No splitting to evade thresholds

If requests above 5,000,000 VND require higher approval, someone could split 6,000,000 into two 3,000,000 requests. In the example, each still needs maker–checker, but could evade Risk Control.

Therefore, policies may evaluate totals by payment, customer, beneficiary, or time window. Pending reservations must also be counted if they consume the corresponding limit.

If the current total causes a request to need additional checkers, the execute step must halt for the appropriate approval round. Do not reuse old approval levels just because individual requests are small.

When multiple currencies exist, conversion rules, exchange rate sources, lock-in timestamps, and rounding must be defined on the server. Comparing raw integers of two different currencies directly does not produce a meaningful limit check.

## 9. Asynchronous execution and idempotency

### 9.1. Transactional outbox preserves execution intent

After commit, a process reads the outbox and sends the request to the payment service. An outbox avoids two bugs:

- The database records authorization, but the execution event is lost before sending.
- An event is sent even though the command-creating transaction rolled back.

Events can be replayed. The receiving service must load the authoritative execution and snapshot, rather than taking a new amount from a payload mutable outside the workflow.

An "outbox created" result only means the intent was durably persisted. It does not prove money was successfully refunded.

### 9.2. Idempotency at both API and business layers

Distinguish between:

| Layer | Illustrative key | What is protected |
| --- | --- | --- |
| HTTP request retry | Client-supplied key, with scope and payload binding | Same call does not create new results on retry |
| Business execution | Tenant + request ID + revision + operation | Changing HTTP key still does not re-execute same proposal |
| Provider-side effect | Stable key derived from execution ID | Communication retries do not create extra refunds if provider honors contract |

Same idempotency key with a different payload must be rejected per API contract. A new key for a request that already has an execution must resolve to the existing execution without creating a second reservation.

Key retention period, deduplication scope, and provider retry limits must be verified against the provider's own documentation. Internal unique constraints do not guarantee an external effect happens exactly once.

### 9.3. Undetermined outcomes must preserve financial protection

If the provider received the request but the response was lost, the system must not treat it as "definitely not refunded."

In the `OUTCOME_UNKNOWN` state:

1. Retain the execution and old idempotency key.
2. Keep the reservation or equivalent obligation to prevent reusing the same limit.
3. Query by transaction ID or reconcile with the provider.
4. Transition to a final outcome only with sufficiently reliable evidence.
5. Record all manual intervention decisions through an authorized workflow.

When success is confirmed, move the amount from reserved to refunded in a consistent update. Only release the reservation when confirmed not to have occurred and the command is finalized. A timeout alone is insufficient to release funds.

If the provider lacks idempotency or reliable lookup, a pre-defined ambiguity handling workflow is needed. Automatically creating a new execution after each timeout can cause duplicate refunds even with two human approvers.

## 10. Permission changes, cancellation, and commitment point

### 10.1. Defining when a decision takes effect

In the pseudocode above, the commitment point is the transaction transitioning the request to `EXECUTION_COMMITTED` and creating a durable execution. Authorization conditions must be valid at that point under the chosen consistency model.

If a cancellation request is recorded before the commitment point, the execute transaction must see the canceled state and stop. Once execute commits, changing the request state cannot automatically erase a command already at the provider.

Post-commit, the execution can be treated as a scoped delegation: exact operation, snapshot, and execution count already specified. An approver leaving the company afterward does not turn historical approvals into forgeries, though the system still needs clear rules for executions not yet handed off externally.

A stricter policy may require re-checking permissions or revocation signals at the gateway sending to the provider. When applied, halt states, reservations, and races with handoff must all be managed. Never release a reservation unless it is confirmed the command did not occur or was successfully canceled.

### 10.2. Consistency between permission store and business store

If permissions reside in the same database, versions or locks can be coordinated by design to order permission revocation against execution commitment. If permissions reside in a separate service, freshness checks, permission versions, decision validity periods, and failure handling when unverifiable must be defined.

A cache read before the transaction does not guarantee concurrent revocations will be seen. Likewise, calling the permission service twice only narrows the window without creating an atomic cross-system transaction.

For high-risk operations, when sufficiently fresh permission evidence per policy cannot be obtained, the request should wait or be rejected. Never lower the required approver count just because the permission service or review team is experiencing an outage.

### 10.3. Changing data or policy

If payout destination, operation type, or amount changes, a new revision must be created. If the object loses business eligibility, even enough approvers must not allow execution.

For policy changes, the system must know whether an already-approved version remains accepted or returns to review. A conservative approach requires re-approval when meaningful safety conditions change. Never let the client choose between old or new policy versions depending on which is easier to pass.

Normal fluctuations such as another refund consuming part of the limit should be handled via current checks and reservations. Not every metadata change needs to invalidate approval; specify clearly which fields matter to decisions and preconditions.

## 11. Emergency exceptions and protecting the governance workflow itself

### 11.1. Designing scoped break-glass

Some situations require urgent intervention, such as stopping a loss-causing flow. Emergency workflows should define upfront:

- Which actions are allowed.
- Who has authority to activate it and what basis must be recorded.
- Whether a second person is still required or a separately granted single-person exception applies.
- Validity duration, target objects, and impact limits.
- Alerting, monitoring, and post-use review procedures.
- How temporary permissions are revoked and how needed rollbacks are handled.

If policy permits one person to act under a specific exception, that is an exception to dual control and must be recorded as such. Post-incident review detects and addresses deviations, but does not retroactively create independent pre-action participation.

Never turn an emergency case into a public endpoint accepting `force=true`. Exception permissions must be checked on the backend, restricted by action, and logged separately.

### 11.2. Preventing administrators from removing constraints themselves

A design with two refund approvers remains weak if the maker can themselves:

- Create a second checker account for themselves.
- Assign the approval role to a person or account they control.
- Lower thresholds or reduce checker count in configuration.
- Edit request state directly in the database.
- Alter execution code or jobs to bypass validation gates.
- Delete approval traces and execution history.

Proportionate controls must be applied to permission grants, policy edits, code changes, and privileged data access. Separate application operational privileges from evidence-modification privileges; restrict direct writes and route remaining privileged actions through traceable workflows.

For support impersonation flows, both the original operator and the impersonated subject must be preserved. "View as customer" mode must not turn a support engineer into another independent human to self-approve.

System bootstrap before checkers exist also needs a separately controlled procedure. Do not keep an omnipotent account permanently bypassing every step solely because it was once needed for initialization.

### 11.3. Limits against collusion

Dual control makes solo abuse harder and helps a second person catch errors. It does not eliminate collusion, compromise of both accounts, or rubber-stamping culture.

Additional measures may include appropriate group-based checker selection, job rotation, conflict-of-interest reviews, alerting on unusual maker–checker pairs, and risk-based independent audits. The system must still preserve financial invariants even if all parties agree.

## 12. Auditing and operational metrics

An authorization record must be able to trace:

```text
Who proposed and confirmed?
Who approved, under which role and scope?
Were those people independent per policy?
Which revision did they inspect and authorize?
Which rule determined the required number of checkers?
Which person or service committed execution?
Which execution reserved capacity and caused the effect?
Which outcome was confirmed?
```

Illustrative audit data:

```json
{
  "event": "ADMIN_APPROVAL_GRANTED",
  "tenantId": "TENANT-DEMO-A",
  "requestId": "REQ-DEMO-81",
  "revision": 3,
  "makerHumanId": "HUMAN-DEMO-11",
  "reviewerHumanId": "HUMAN-DEMO-28",
  "reviewerSlot": "FINANCE_REVIEWER",
  "policyVersion": "REFUND-POLICY-DEMO-7",
  "result": "RECORDED",
  "correlationId": "CORR-DEMO-92"
}
```

Actual implementations add server timestamps, snapshot or fingerprint references, necessary authentication context, and execution links. Do not put secrets, OTPs, access tokens, or full supporting documents into operational logs. Snapshots and evidence belong in access-controlled storage.

OWASP guides protecting logs and avoiding unnecessary sensitive data logging. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Evidence of successful changes must be durably persisted alongside internal effects or via equivalent guarantees. Rejected events need an appropriate write path so they are not lost to transaction rollbacks; do not create business side effects merely to capture failure audits.

Useful monitoring signals:

- Attempting self-approval, using another account with the same human identity, or switching tenants.
- Editing data after approval, calling execute from invalid states.
- Multiple small requests near thresholds or targeting the same beneficiary within a short window.
- Maker–checker pairs with unusual frequency or abnormally short review times.
- Repeated emergency exceptions, policy changes right before large transactions.
- Approved requests expiring, undetermined executions, and unresolved reservations.

Short review time is a signal to inspect, not automatic proof of fraud. Also monitor legitimate wait times and workload so the process stays operationally viable and avoids pressuring staff into bypassing controls.

## 13. Logic attack scenario test matrix

The scenarios below guide testing the design. Failure tests must check both API responses and effects: no forged decisions, unauthorized executions, reservations, or outbox events.

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Self-approval | Maker calls approve on a request they created | Rejected by human identity |
| Two accounts, same person | Use a second account linked to the same human ID | Not counted as an independent checker |
| Impersonating checker | Send someone else's `approvedBy` in body | Field is not used as decision identity |
| Cross-tenant | Use tenant A permissions with tenant B request | Rejected, no out-of-scope details leaked |
| Approving above limit | Checker with low limit approves large amount | Not counted as an eligible decision |
| One person fills two slots | Checker holds both finance and risk roles | Counts toward at most one slot requiring independent people |
| Missing one checker group | Two checkers both only hold finance permissions | Does not satisfy risk-group requirement |
| Skipping steps | Call execute while in `DRAFT` or under-approved | Rejected, no execution created |
| Post-approval edit | Change amount, destination, or object | Revision or fingerprint invalid; requires new review |
| Approving stale version | Page displays revision 2, server already has revision 3 | Conflict reported, decision not applied to new revision |
| Concurrent duplicate votes | Same checker sends two approve requests in parallel | At most one effective decision counted |
| Approve vs reject race | Two competing transactions on a pending request | State is serialized; never both rejected and sufficiently approved |
| Revocation before commit | Revoke permission under chosen consistency model before execute commit | Decision no longer counted for execution |
| Expiration boundary | Test before, at, and after `expiresAt` with controlled server clock | `now < expiresAt` rule applied consistently |
| Repeat execute with new key | Change HTTP idempotency key for same request and revision | Returns existing execution, no extra reservation |
| Same key, different payload | Reuse key with modified data | Conflict rejected; old intent not overwritten |
| Two requests exceed total | Each individually valid, but sum exceeds remaining capacity | Only valid portion reserved; total invariant preserved |
| Splitting to lower approval level | Create multiple amounts below threshold in same aggregate scope | Detected or escalated per server policy |
| Concurrent cancel and execute | Synchronize contention before commit | Clear ordering recorded; pre-commit cancel prevents execution |
| Crash post-commit pre-publish | Stop process after writing execution and outbox | Resumable from outbox; no second execution created |
| Timeout after provider accepts | Response lost for an accepted command | Keep undetermined outcome and protect limit; no arbitrary new command |
| Duplicate or spoofed webhook | Replay callback, wrong source, or wrong execution | Verify source and reconcile; never credit refund repeatedly |
| Downgrading policy from client | Send `requiredApprovals=0`, `riskLevel=LOW`, or `force=true` | Does not alter control requirements |
| Editing policy to bypass | Maker tries changing threshold or granting checker role | Controlled by corresponding permissions and governance workflow |

For concurrency testing, make two transactions meet at the shared check or update point. Two sequential calls test retries, but do not prove locking and invariants withstand contention.

For payment integrations, simulate failures before acceptance separately from response loss after acceptance. Verify execution count, reservations, events, and effects on the provider mock—not just HTTP response codes.

## 14. Common design pitfalls

**Only hiding the approve button on the UI.** Users can still call the API directly or use another tool. Independence and state rules must be enforced by the backend.

**Checking only two different user IDs.** This misses multiple accounts for the same person, shared accounts, and impersonated sessions. An identity model matching the desired assurance level is required.

**Letting through once decision row count is met.** Rows may include retries, revoked decisions, stale revisions, or insufficiently scoped users. Count eligible individuals for exact policy slots.

**Approving one amount, executing another.** Re-reading mutable fields or letting workers accept new payloads defeats approval. Execution must stick to the authorized snapshot.

**Assuming approval guarantees limit availability.** Other requests may consume balance while waiting. Checking and reserving at commitment time is what protects financial totals.

**Automatically bypassing when permissions or policies fail to load.** Outages are not proof of authorization. Pending states, clear errors, or separately granted exception paths are needed.

**Using database rollback to undo external effects.** A refund accepted by the provider does not disappear when a local transaction rolls back. Idempotency, reconciliation, and proper compensation are required.

**Treating post-action review as pre-action approval.** The two timings have different effects. If an exception exists, record its true type and manage its limits.

## 15. Applying to other administrative operations

The model is not limited to refunds. Snapshots and invariants can be adapted per action:

| Action | Data that must be bound on approval | Invariants to re-verify |
| --- | --- | --- |
| Product price edit | SKU, tenant, old price, new price, currency, effective schedule | Within granted scope; valid pricing rules and schedule |
| Grant admin permissions | Grantee, role, scope, validity period | No self-escalation via linked accounts; proper separation of duties |
| Change transaction limits | Object, old and new limits, unit, duration | Does not exceed overall policy; no wrong-tenant application |
| Unblock an object | Object, block reason, unblock basis, scope | Approver authorized; does not reopen permanently banned object |
| Temporarily disable a control | Control, scope, duration, compensating measures | Does not expand beyond scope; recovery and monitoring in place |

Every operation needs a clear business intent, modifiable data fields, and commitment boundary. Dual control works when participants' decisions bind to the exact mutation that will occur, and the entire execution path upholds object-scoped permissions, valid states, business invariants, and replay protection.
