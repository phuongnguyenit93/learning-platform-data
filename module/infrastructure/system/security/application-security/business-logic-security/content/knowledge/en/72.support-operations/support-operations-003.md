# Support evidence requirements — Evidence Requirements for Support Handling

In the **Support Operations** chapter, evidence requirements are the set of conditions allowing the system and operators to determine whether a support request has sufficient basis for a specific operation. That operation might be viewing sensitive data, issuing a refund, adjusting a price, recovering an account, or transferring administrative ownership.

Within the scope of **Business Logic Security**, in the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, the goal is to preserve business rules when handling requests through support channels. If a customer-facing flow checks ownership, limits, and approvals, support tools must enforce corresponding conditions. Having a ticket or a logged-in staff member is not enough to legitimize a change.

After this lesson, you will be able to:

- Identify what each piece of evidence proves and the limitations of each source.
- Write evidence requirements bound to the object, tenant, action, parameters, and timestamp.
- Design a controlled workflow for collection, verification, approval, and execution.
- Combine evidence with state machines, object-level authorization, transactions, and idempotency.
- Construct test scenarios to detect abuse of support channels.

System names, case IDs, amounts, limits, and durations in this lesson are illustrative data. Actual policies must be defined by business owners according to the risk of each product.

## 1. Why Do Support Channels Need Separate Evidence Requirements?

A customer opens a ticket: "Order `ORD-2048` has not been refunded yet, please transfer immediately to this new account." They attach a screenshot of a payment confirmation email and an error status screen. Seeing the customer's urgency, the support agent uses the manual refund feature.

Many things remain unproven in this scenario:

1. Does the sender have authority to request a refund for that order?
2. Do the email and screenshot belong to the right order, tenant, and payment?
3. Has the amount already been refunded via another ticket or self-service channel?
4. Is changing the payout destination permitted?
5. Does the support agent have authority over this object and amount?
6. Does the request require an independent approver?

Screenshots can help locate a transaction, but they do not answer all six questions. An admin UI that allows skipping those steps can turn a convincing story into an unauthorized business change.

Evidence requirements must therefore specify **which conditions must be proven, which sources are accepted, who verifies them, and where the server blocks the operation**. A note field saying "verified" is meaningful only when backed by traceable data and decisions.

## 2. Distinguishing Evidence, Authentication, Permissions, and Approval

| Concept | Question to Answer | Example | Limitation |
| --- | --- | --- | --- |
| Requester statement | What does the requester say happened? | "I was charged twice" | May be mistaken or intentionally false |
| Evidence | What basis supports a claim? | Two reconciled capture ledger entries | Source, scope, and timestamp must be checked |
| Authentication | Who is interacting, or what factor do they control? | Login session, step-up verification result | Does not prove authority over every order |
| Object-level permission | Can the principal perform this action on this object? | Authorized representative for specific tenant and order | Does not replace refund eligibility conditions |
| Approval | Has an authorized person agreed to the specific proposal? | Approved 600,000 VND refund for a payment | Does not carry blanket validity for any amount |
| Audit trail | Who made decisions and performed what actions? | Verification, approval, execution events | Post-event recording does not prevent violations on its own |

Separating authentication from authorization aligns with OWASP guidance: an authenticated identity must still be checked for authorization on every request. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

An accurate order code is usually an identifier for lookup. If that code appears in a forwarded email or screenshot, knowing the code does not prove the sender is the owner. Similarly, a customer controlling a new email address does not prove they have the right to change the account's old email.

## 3. Starting from Business Invariants

Before deciding which screenshots or forms to require, write down the conditions that must always hold after a support operation. These are **business invariants**.

Example for a multi-tenant commerce system:

| Invariant | Required Evidence or Data | Enforcement Point |
| --- | --- | --- |
| Request affects only objects in the right tenant | System-verified links between ticket, customer, order, payment, and tenant | When reading records and executing commands |
| Requester has authority for the action | Valid ownership or delegation relationship for that action | Object-level authorization checker |
| Support staff act only within assigned scope | Staff identity, current permissions, tenant scope, and limits | Business API, not just the UI |
| Total succeeded refunds plus reserved refunds do not exceed refundable captured amount | Transaction ledger and in-progress refund requests | Transaction or consistent reservation mechanism |
| Refund destination follows policy | Original payment method reference | When creating provider-bound command |
| Over-limit actions have independent approval | Decision bound to approver and specific proposal | Pre-execution gate |
| Evidence cannot be used for out-of-scope actions | Links among evidence, proposal, and target object | During verification and decision consumption |
| Retries produce no extra business impact | Idempotency record and business deduplication keys | During command intake and async handling |

For the refund example, an invariant can be expressed as:

```text
successfulRefunds + activeRefundReservations + requestedAmount
    <= refundableCapturedAmount
```

All quantities must belong to the same payment, currency, and currency unit. The calculation rule for `refundableCapturedAmount` must clearly define excluded portions, such as funds held by a dispute workflow. A single ledger entry must not be subtracted from the refundable amount while also being deducted again in another component.

Customer-submitted evidence cannot replace this calculation. Even if every document is valid, the system must still block requests exceeding the remaining refundable amount.

## 4. Evaluating the Quality of Evidence

### 4.1. Provenance and Verifiability

Classify sources by how the system can verify them, rather than calling everything "attached documents."

| Source | Appropriate Use | Caution Needed |
| --- | --- | --- |
| Controlled internal business data | Determine relationships among order, buyer, payment, and state | May suffer sync lag or prior incorrect updates |
| Provider reconciliation results via authenticated channel | Confirm transaction or refund outcome | Must match merchant, tenant, transaction ID, and time |
| Events from verification system | Prove a specific challenge was completed | Must know purpose, scope, and expiration |
| Customer-uploaded documents | Provide context, assist investigation | Can be forged, copied, or belong to someone else |
| Support agent notes | Explain handling steps | Are assertions needing backing, not independent confirmation |

"Internal sources" must also be evaluated against the system's trust model. An internal field whose content was copied verbatim from a customer request still carries the trust level of customer data.

### 4.2. Relevance and Object Binding

Good evidence must answer the exact claim under evaluation. A valid invoice may prove an invoice was issued, but it does not necessarily prove payment was captured or that the sender has the right to receive a refund.

For each piece of evidence, specify at minimum:

- The tenant and business object it pertains to.
- The requester or representative relationship it helps verify.
- The specific claim proven, e.g., `PAYMENT_CAPTURE_CONFIRMED`.
- The source and verification method.
- Event occurrence time, collection time, and verification time.
- Usage constraints and conditions that invalidate the result.

A file must not become evidence for every ticket merely because it shares a customer name. When referencing past evidence, the system must re-evaluate its applicability to the new request.

### 4.3. Freshness and Contradictions

Distinguish two concerns:

- **Historical facts:** A payment captured days ago remains a fact to retain for reconciliation.
- **Current conditions:** Remaining refundable amount, delegation authority, or account lock status may have changed.

A valid snapshot at approval time does not guarantee eligibility at execution time. When data sources change, re-check volatile conditions and require re-approval if the change affects approved content.

If a customer screenshot shows "not refunded," yet the ledger records a completed refund, the case must transition to reconciliation. Picking whichever source is more convenient to close the ticket hides a contradiction that requires explanation.

### 4.4. Integrity and Limits of Hashing

A hash value detects whether a file differs from a previously recorded version, provided the reference hash is protected. It does not prove the file's contents are authentic, who created it, or that the sender has authority over the transaction.

Thus, a forged screenshot uploaded and hashed is still a forged screenshot. Maintain provenance, handling history, and reconciliation results; do not replace the entire process with a `sha256` field.

## 5. Action-Based Evidence Requirements Matrix

No single document set fits every operation. The table below is an illustrative matrix for translating business requirements into verification checks.

| Support Action | Minimum Basis in Example | Additional Conditions | When Basis Is Insufficient |
| --- | --- | --- | --- |
| Routine order info lookup | Identity, relationship to order, and staff scope | Display only necessary fields | Restrict access, require verification |
| Refund | Authority to request, original payment, refundable balance, policy-allowed reason | Independent approval if over limit; permitted refund destination | Wait for additional input or reconcile |
| Price adjustment for unfinalized order | Promotion or pricing-error basis, order version, pricing rules | Approve discounts beyond authority; recalculate related totals | Keep current state |
| Account recovery or auth channel change | Result from dedicated recovery workflow and risk signals | Stronger verification per policy, notify via appropriate channel | Transfer to recovery team |
| Transfer organization ownership | Requester authority, representation basis, and target recipient | Approval per organization policy; check current permissions | Route to authorized person |
| Resend timed-out command | Prior operation ID, processing state, and idempotency record | Reconcile external outcome before deciding to issue a new command | Keep unknown-outcome state |
| Emergency intervention | Incident, reason, scope, and authorizer | Bounded temporary grant, auto-expiring and post-reviewed | Activate defined emergency path |

Each row must be concretized into a policy with an owner and version. For example, "over-limit requires approval" must specify how limits are calculated, currency, approver authority, and whether multiple small requests are summed. Checking only individual tickets allows users to split one large request into many small ones.

For account recovery, design an alternate verification path for users who have lost their login factors. One cannot assume everyone still has access to old channels; nor can a new channel self-declared by the requester be treated as sufficient substitute proof.

## 6. Executable Specification of Evidence Requirements

A requirement like "supporting documents needed" is hard to implement consistently. It can be rewritten as a contract comprising:

```text
Action: SUPPORT_REFUND
Policy: support-refund-v3

Required claims:
  - requester_authorized_for_payment
  - original_payment_capture_confirmed
  - refund_reason_allowed

Binding:
  tenant + case + requester + payment + action
  amount + currency + approved_destination_ref
  proposal_version

Execution gates:
  - staff permission is currently valid
  - current payment permits refund
  - remaining capacity includes all active reservations
  - independent approval exists when required
  - evidence/decision is not expired, revoked or consumed
  - operation has no conflicting prior execution

On missing evidence: WAITING_FOR_EVIDENCE
On conflicting evidence: RECONCILIATION_REQUIRED
On policy denial: REJECTED
On unknown provider outcome: OUTCOME_UNKNOWN
```

`Required claims` describe what must be verified. `Binding` describes the scope within which the result is valid. `Execution gates` contain conditions that must be checked right before producing an impact.

Expiration milestones must come from policy. For instance, an execution-authorizing decision may have a shorter lifetime than document retention in the case file. Execution expiration does not imply immediately deleting all reconciliation data; retention periods are managed separately.

If exceptions are allowed, the contract must define exception types, who can approve them, and which invariants still hold. An `override=true` checkbox is not an exception specification.

## 7. Modeling Evidence Records

Separate three types of records:

1. **Evidence artifact:** Collected content or source reference.
2. **Verification result:** Verification conclusion for a specific claim, including method and verifying person or service.
3. **Decision:** Approved or rejected proposal after applying policies and required approvals.

Uploading a file creates only an artifact. It does not automatically yield a successful verification result, nor does it authorize execution.

Below is an abridged server-generated decision snapshot. All identifiers are synthetic data; `ref` values point to access-controlled records.

```json
{
  "decisionId": "DEC-701",
  "caseId": "CASE-481",
  "tenantId": "TENANT-A",
  "requesterRef": "CUSTOMER-018",
  "action": "SUPPORT_REFUND",
  "target": {
    "orderId": "ORD-2048",
    "paymentId": "PAY-9001"
  },
  "proposal": {
    "version": 4,
    "amountMinor": 600000,
    "currency": "VND",
    "destinationRef": "ORIGINAL-PAYMENT-METHOD",
    "reasonCode": "DUPLICATE_CAPTURE"
  },
  "verificationRefs": ["VER-101", "VER-102", "VER-103"],
  "evidenceSetVersion": 3,
  "paymentVersionAtReview": 17,
  "policyVersion": "support-refund-v3",
  "makerId": "AGENT-12",
  "approverId": "SUPERVISOR-08",
  "approvedAt": "2026-11-22T02:00:00Z",
  "expiresAt": "2026-11-22T02:10:00Z",
  "status": "APPROVED"
}
```

In this example, `amountMinor` uses the smallest unit configured by the payment system for VND; the illustrative convention is one unit equals one dong. Do not infer conventions for other currencies from this example. During implementation, align currency metadata with the provider and avoid binary floating-point numbers for money.

Key constraints of the model:

- The server derives the tenant and staff permissions from the authenticated context, never accepting those attributes as fact from the browser.
- The browser may send record references, but the server must check access permissions and relationships among all references.
- Verification results are stored with the verifying person or service, timestamp, source, and method version.
- The proposer does not self-approve the proposal if policy requires separation of duties.
- Changing the amount, object, destination, or material scope creates a new proposal version and invalidates the prior approval.
- If evidence is revoked or superseded after approval, decisions depending on it must be invalidated or re-evaluated.
- Consuming an execution decision must be an atomic update; one decision must not create two commands simply because two different idempotency keys are used.

Storing `paymentVersionAtReview` helps detect modified data. How changes are handled must be specified: re-check relevant fields or require re-approval. Do not merely compare versions and ignore why the change occurred.

## 8. Collection, Verification, and Execution Workflow

### 8.1. Support Case State Machine

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> WAITING_FOR_EVIDENCE: Missing basis
    OPEN --> VERIFYING: Data available to check
    WAITING_FOR_EVIDENCE --> VERIFYING: Evidence added
    VERIFYING --> WAITING_FOR_EVIDENCE: Insufficient
    VERIFYING --> RECONCILIATION_REQUIRED: Conflicting data
    RECONCILIATION_REQUIRED --> VERIFYING: Reconciled
    VERIFYING --> REJECTED: Policy not met
    VERIFYING --> READY: Sufficient basis, no separate approval needed
    VERIFYING --> PENDING_APPROVAL: Independent approval required
    PENDING_APPROVAL --> READY: Approved on exact version
    PENDING_APPROVAL --> REJECTED: Rejected
    READY --> VERIFYING: Proposal changed or decision expired
    READY --> EXECUTING: Passed final gate
    EXECUTING --> COMPLETED: Confirmed succeeded
    EXECUTING --> OUTCOME_UNKNOWN: Outcome undetermined
    EXECUTING --> FAILED_CONFIRMED: Confirmed not executed
    OUTCOME_UNKNOWN --> COMPLETED: Reconciled succeeded
    OUTCOME_UNKNOWN --> FAILED_CONFIRMED: Reconciled not executed
    FAILED_CONFIRMED --> VERIFYING: Re-evaluate request
    COMPLETED --> [*]
    REJECTED --> [*]
```

This is the support case's state machine. Payments and refund requests have their own state machines. Moving a ticket to `COMPLETED` must be based on the corresponding business outcome; it does not by itself alter payment status.

### 8.2. Processing Sequence

1. **Intake:** Record purpose, target object, and reason; do not yet grant permission to modify data.
2. **Scope Check:** Determine which records the staff member may view and what relationship the requester has to the object.
3. **Minimal Collection:** Choose sources per policy; prefer looking up existing data rather than asking again for sensitive information.
4. **Verification:** Cross-check each claim, record structured results; separate observed facts from assumptions.
5. **Proposal Drafting:** Lock in action, parameters, object, reason, and version.
6. **Approval:** If needed, an authorized person approves the exact proposal and evidence set.
7. **Controlled Execution:** Re-check permissions, state, decision validity, and invariants under an appropriate concurrency mechanism.
8. **Outcome Confirmation:** Attach the actual operation ID and reconciliation result to the case; continue tracking if outcome is unknown.

These steps must be server-controlled. OWASP recommends protecting the sequence of transaction authorization steps, invalidating authorization data when transaction details change, and placing final verification tied to execution. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 8.3. Support Tool Behavior

The UI should show which conditions are met, missing, or conflicting, along with the source and verification time. When the amount changes after approval, the UI needs to show that the old decision is invalidated and guide the staff member back to the appropriate step.

The API must still reject out-of-state requests if called directly. Fields such as `evidenceVerified`, `approvalPassed`, `tenantId`, or `makerId` sent by the browser must not determine check outcomes.

For customer-provided evidence, the tool must treat filenames and displayed content as untrusted data. Prevent files or notes from becoming executable browser code or content that can spoof the approval UI.

## 9. Evidence-Controlled Refund Example

Suppose an illustrative policy specifies:

- Payment `PAY-9001` captured 2,000,000 VND.
- 1,000,000 VND already successfully refunded, no active reservations.
- Refund only to the original payment method.
- Proposals above 500,000 VND require an independent approver; the system also checks cumulative totals per customer to detect request splitting.
- Decision `DEC-701` authorizes a 600,000 VND refund, expires after 10 minutes, and can create only one operation.

Valid workflow:

| Time | Event | Basis and Conditions |
| --- | --- | --- |
| T0 | Receive ticket `CASE-481` | Verify customer and tenant |
| T1 | Reconcile payment | Confirm capture, prior refunds, and request authority |
| T2 | Finalize proposal revision 4 | Refund 600,000 VND to original method |
| T3 | Supervisor approves | Approver differs from proposer; matching authority scope |
| T4 | Receive execution command | Check current permissions, decision, evidence, and refundable balance |
| T5 | Record operation and reserve 600,000 VND | Same transaction as consuming the decision |
| T6 | Send request to provider | Use stable operation ID to prevent duplicate submissions |
| T7 | Confirm outcome | Convert reservation to succeeded refund and update case |

If another flow refunds 500,000 VND between T3 and T4, the refundable balance becomes 500,000 VND. The 600,000 VND proposal must be blocked despite having approval. Reducing it to 500,000 VND also requires a new proposal or a policy-permitted adjustment mechanism; do not silently edit the amount on an approved decision.

If the provider times out at T6, it cannot be concluded that the refund failed. The reservation must continue counting against the limit during reconciliation. Release it only when there is confirmed evidence that no late effect can occur, or through a defined risk-handling workflow. Do not generate a new idempotency key simply because the agent sees a spinning button.

## 10. What Do Transactions and Idempotency Protect?

Evidence answers why an action is considered valid. Transactions and idempotency help the system enforce that decision consistently under failures, retries, or contention.

### 10.1. Local Transactions

In an example using the same database for support decisions and refund data, a transaction can include:

- Checking the decision is still usable and bound to the right proposal.
- Checking or protecting data that could change concurrently.
- Recalculating limits against current refunds and reservations.
- Creating a unique refund operation and reserving the corresponding amount.
- Marking the decision consumed by that operation.
- Saving the idempotency result, durable audit record, and outbox event.

Payment locking or conditional updates must apply to **every flow that modifies refundable balance**, including self-service channels and background jobs. Locking only the support endpoint does not prevent another endpoint from breaching limits.

Permissions and evidence may live in separate services. In that case, a local database transaction cannot lock remote state. The design must define consistency, decision revocation, scoped/expiring decision tokens if used, and cross-service reservation or coordination mechanisms. Do not call several APIs sequentially and treat the whole operation as atomic.

### 10.2. Two Layers of Deduplication

| Layer | Illustrative Constraint | Purpose |
| --- | --- | --- |
| Request idempotency | Unique on `(tenant_id, action, idempotency_key)`; store content digest | Retrying same key and same content returns the same operation ID |
| Business uniqueness | Unique on execution decision or decision–operation link | A different key cannot create a new refund from the same decision |

If the same key is used with a changed amount or target, the system must report a conflict. The digest should be computed from a canonical representation of key business fields, independent of arbitrary JSON field order. Client-sent keys do not replace access checks.

A valid retry request still requires checking current permissions before returning stored operation info. If the caller has lost permissions, returning old results could leak data. Policy may define a separate permission to look up results, but it must be explicitly enforced.

Deduplicating by decision also does not prevent two different tickets from obtaining two separate decisions for the same issue. Open cases and related operations must be cross-checked; limit invariants remain the final barrier on total amounts.

### 10.3. Java-Style Pseudocode

The snippet below illustrates control placement, not copy-and-run Java code. Repositories and methods represent contracts to implement in a specific system.

```java
OperationRef executeRefund(RefundCommand cmd, StaffContext staff) {
    // staff comes from the server's authenticated context.
    return tx.required(() -> {
        var supportCase = cases.lockInTenant(staff.tenantId(), cmd.caseId());
        access.requireCurrentRefundPermission(staff, supportCase);

        var slot = idempotency.lockOrCreate(
            staff.tenantId(), "SUPPORT_REFUND", cmd.idempotencyKey());
        slot.requireSameDigest(canonicalDigest(cmd));
        if (slot.hasOperation()) {
            return operations.referenceVisibleTo(staff, slot.operationId());
        }

        var decision = decisions.lockForCase(cmd.decisionId(), supportCase.id());
        var payment = payments.lockInTenant(
            staff.tenantId(), supportCase.paymentId());
        var proposal = supportCase.currentProposal();

        supportCase.requireState(READY);
        decision.requireApprovedUnusedAndUnexpired(clock.instant());
        decision.requireBoundTo(supportCase, payment, proposal, cmd);
        evidence.requireCurrentVerifiedSet(decision, supportCase);
        access.requireRequesterAuthorityFor(supportCase.requester(), payment);
        policy.requireAllowedRefund(staff, payment, proposal);
        approval.requireIndependentApproverWhenNeeded(decision, proposal);
        payment.requireCapacityIncludingReservations(proposal.money());

        var operation = refunds.createUniqueForDecision(decision.id(), proposal);
        payment.reserveRefund(operation.id(), proposal.money());
        decision.consumeFor(operation.id());
        supportCase.markExecuting(operation.id());
        slot.attach(operation.id());

        audit.appendAcceptedDecision(supportCase, decision, operation, staff);
        outbox.appendRefundRequested(operation);
        return operation.reference();
    });
}
```

Key contracts behind the pseudocode:

- `lockInTenant` scopes the query by tenant; object-level permissions are still verified separately.
- Locks on the decision, evidence set, and related data must prevent concurrent revocations or edits from slipping past checks. If optimistic locking is used, version failures must trigger re-evaluation or rejection.
- Flows must acquire locks in the same order to reduce deadlock risk; exact order depends on the data model.
- Uniqueness constraints are enforced by the database. Checking `exists()` at the application layer followed by a separate `insert()` does not prevent race conditions.
- Per-person or per-organization cumulative limit checks need corresponding concurrency controls; locking one payment does not protect totals across multiple payments.
- Currency code and amount are matched against the approved proposal; do not let clients alter the refund destination.
- All writes in the example belong to the same transaction. If commit fails, no reservation or outbox event is considered accepted.

On denial, security events must be persisted using a mechanism that is not lost when the business transaction rolls back. The content should only describe the denial reason and required references, avoiding copying raw sensitive data into logs.

### 10.4. Effects Outside the Database

The outbox persists the sending intent inside the transaction, which is then processed by a worker after commit. Workers may receive or re-send the same event, so use a stable operation identifier and provider-supported deduplication mechanisms. An outbox does not automatically guarantee exactly-once execution in external systems.

When receiving callbacks, verify source authenticity per integration mechanisms, check merchant–transaction–operation relationships, deduplicate by event or operation ID, and handle valid state transitions. Late callbacks must not revert a terminal state to an invalid state.

If the provider does not support idempotency, the system must have a lookup and reconciliation strategy before resending. A timeout is not evidence permitting a second execution.

## 11. Audit Trail and Protecting the Evidence Store

### 11.1. Recording Enough to Explain Decisions

An audit event for a support request should link:

| Data Group | Illustrative Fields |
| --- | --- |
| Context | `eventId`, `tenantId`, `caseId`, `traceId` |
| Principal | `actorId`, principal type, referenced permission or policy decision |
| Action | Operation type, object, proposal revision |
| Basis | Verification result references, evidence set version |
| Approval | `decisionId`, approver, policy version |
| Execution | `operationId`, before/after state, outcome |
| Timestamps | Event occurrence time and system recording time |
| Explanation | Reason code for acceptance, denial, or reconciliation routing |

Someone permitted to view a ticket is not necessarily permitted to download every original document. Document downloads, case exports, decision edits, emergency privilege use, and sensitive evidence access also need appropriate trails.

OWASP recommends logs have sufficient context on time, principal, action, and outcome, while avoiding directly logging passwords, access tokens, and inappropriate sensitive data. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### 11.2. Preserving History Rather Than Editing the Past

When an incorrect verification is discovered, add a revocation or adjustment record with a reason linked to the old record. Do not let staff silently flip "failed" to "passed" in history.

Storage design may use restricted write privileges, append-only records, retention-locked stores, or integrity-checking mechanisms depending on risk. Actual protection also depends on administrative privileges and backup operations; an `immutable=true` flag in data does not itself create immutability.

Timestamps need consistent conventions, clock synchronization, and distinction between source time and ingestion time. If an untrusted source self-reports an event timestamp, the system should record the provenance of that timestamp rather than treating it as authoritative time.

### 11.3. Minimal Collection, Proper Storage

Asking customers to submit as much information as possible creates more data to protect without necessarily increasing trustworthiness. For each field, identify which claim it serves and whether a less sensitive source exists to verify it.

Do not ask customers to send passwords, recovery codes, API keys, or read OTPs aloud to support agents. If challenge verification is needed, the customer completes it on a protected flow; support tools receive only a result with clear scope, expiration, and purpose.

Documents that genuinely need storage should reside in an encrypted evidence store with role- and case-based access control, plus expiring download mechanisms if appropriate. Tickets and logs should store references or masked data. Do not turn support notes into a place to copy full identity documents or payment details.

Retention periods, deletion, and legal-hold handling must be defined by the organization for each record type. Controlled deletion must cover exports, replicas, and backups per policy; retention must never default to indefinite.

## 12. Handling Missing Evidence, Contradictions, and Exceptions

### 12.1. Insufficient Evidence

Move the case to `WAITING_FOR_EVIDENCE`, stating clearly which claim is missing and acceptable ways to provide it. For example, "Authority to represent the organization is not yet confirmed" is more helpful than "Missing documents."

Customer notifications should explain next steps without disclosing data of other accounts or details that help guess verification answers. For difficulties accessing standard flows, a pre-designed alternate handling path is required.

### 12.2. Conflicting Evidence

Transition to `RECONCILIATION_REQUIRED`, document the conflicting sources, and assign an accountable person for reconciliation. Meanwhile, do not create irreversible effects merely to meet a ticket-closing deadline.

For example, a customer provides a screenshot showing "charged twice," but the system sees one capture and one authorization hold. Support must identify transaction types and reconcile sources rather than assuming every line in the screenshot is a completed charge.

### 12.3. Suspected Fraud or Logic Abuse

Signals warranting investigation include multiple tickets for the same object, repeatedly changing payout destinations, reusing someone else's documents, or pressuring staff to skip approvals. Signals justify heightened checks or routing, not an automatic conclusion that the requester is fraudulent.

Handling paths should preserve the history of related tickets and avoid giving the requester details on how detection thresholds are bypassed. Rate limiting and clustering related cases can reduce abuse, while preserving the ability to support legitimate users.

### 12.4. Emergency Intervention

Break-glass mechanisms must specify who can activate them, object scope, actions, duration, reason, and post-incident review requirements. Actions using emergency privileges must be prominently logged with an accountable owner.

If the business allows waiving a specific type of evidence in a particular situation, it must be a named exception decided per policy. Invariants such as not affecting the wrong tenant or duplicating the same operation must still hold. Do not use emergency access as a way to edit data directly and backfill case paperwork arbitrarily afterward.

## 13. Testing Logic Attack Scenarios

The table below specifies behaviors to test in an authorized environment. The goal is to verify side effects and persisted state, not just returned HTTP codes.

| Scenario | Test Condition | Expected Result |
| --- | --- | --- |
| Cross-tenant evidence | Attach `VER-101` from tenant A to a ticket in tenant B | Rejected; no content leaked or operation created |
| Known order ID without authority | Requester lacks ownership or representation relationship | Disallow viewing sensitive data or issuing refund |
| Self-asserted verification | Send `evidenceVerified=true` in request | Server ignores or rejects field; uses stored verification results |
| Skip approval step | Call execute API while case is `PENDING_APPROVAL` | Rejected; no reservation, no refund request in outbox |
| Proposer self-approves | Same identity proposes and approves over-limit proposal | Approval not accepted |
| Edit amount after approval | Change 600,000 to 900,000 VND | Old approval can no longer be used |
| Change object or destination | Keep `decisionId`, change payment or destination | Rejected due to scope mismatch |
| Use expired decision | Set execution time after `expiresAt` | Requires re-evaluation; no effect created |
| Revoked evidence | Revoke verification result before execution | Dependent decision blocked or re-evaluated |
| Staff permissions changed | Revoke tenant scope after approval | New command rejected under current permissions |
| Refundable balance changed | Another flow refunds prior to execution | Recalculates limits and blocks if insufficient |
| Retry same key and content | Resend after response is lost | Same operation ID; no extra reservation |
| Same key, different content | Change amount or decision on retry | Reports conflict; prior effect intact |
| Two keys, same decision | Send two requests concurrently | At most one operation created from the decision |
| Two tickets, same payment | Two decisions compete for refundable balance | Total refunded and reserved never exceeds invariant |
| Contention with self-service | One support command and one self-service command run concurrently | Both obey limit protection mechanisms |
| Provider timeout | No response after sending command | Keep unknown outcome; do not auto-create a new refund |
| Duplicate or late callback | Replay event and invert arrival order | Do not double-credit or enter invalid state |
| Transaction rollback | Inject failure before commit after creating operation | No partial local effect or orphaned outbox exists |
| Unauthorized evidence download | Direct access to out-of-scope artifact | Blocked with appropriate access event logged |
| Split to evade limits | Create multiple small requests on same principal | Aggregation rules applied; not checked per ticket only |

For concurrency tests, synchronize the start of two requests so they genuinely contend for the same data. Afterward, check operation records, consumed decisions, reservations, outbox entries, and simulated external outcomes. Two "success" responses might be two returns of the same operation; looking only at response codes will not distinguish that from executing twice.

In addition to denial cases, include valid cases: cases with sufficient basis execute exactly one operation, retries receive the exact same result, and staff view information within permitted scope. Evidence requirements that are too hard to fulfill can push operators to find workarounds, so support efficiency should also be measured.

## 14. Decision Record Template for a Ticket

The template below is for structured content inside the support tool; it does not replace API enforcement gates.

```text
Case: CASE-481
Action: SUPPORT_REFUND
Tenant / Target: TENANT-A / PAY-9001
Proposal revision: 4
Proposal details: 600,000 VND, original payment method

Verified claims:
- Requester authorized for payment: VER-101
- Original capture reconciled: VER-102
- Refund reason complies with policy: VER-103

Data to re-verify at execution:
- Refundable balance and active reservations
- Payment status
- Current permissions of executor
- Validity of evidence and decision

Policy: support-refund-v3
Proposer / Approver: AGENT-12 / SUPERVISOR-08
Decision: DEC-701
Execution expiration: 2026-11-22T02:10:00Z

Operation: populate operationId returned by system
Outcome: pending / unknown / succeeded / confirmed failed
Reconciliation: reference outcome from authoritative system
```

If a required item cannot be populated, the case must display the missing condition and next accountable owner. Do not enter dummy values to get past a form. Mutable data such as refundable balance must be fetched from the system at execution time rather than trusting numbers copied into notes.

## 15. Criteria for Applying in Design and Operations

When designing a new support operation, answer these questions:

- Which permissions, money, prices, or states does the action change? Which invariants must hold?
- Which source proves each claim? Who is authorized to verify and amend results?
- How is the result bound to the requester, tenant, object, parameters, and version?
- What invalidates evidence or approvals? Where does the server detect that?
- How are concurrent requests, retries, and unknown external outcomes handled?
- Can an investigator reconstruct the decision without hunting for secrets in logs?
- Do legitimate users have a viable alternate or supplemental path when they cannot satisfy the standard flow?

In operations, monitor the rate of cases lacking basis, rate of revoked verification results, post-approval execution blocks, reconciliation duration for unknown outcomes, and exceptions per action type. Metrics must be read alongside handling quality; reducing block counts by turning off checks defeats the protection.

A complete evidence requirement must connect **basis → verification conclusion → scoped decision → unique operation → reconcilable outcome**. This chain enables support teams to resolve issues while upholding the system's business rules.
