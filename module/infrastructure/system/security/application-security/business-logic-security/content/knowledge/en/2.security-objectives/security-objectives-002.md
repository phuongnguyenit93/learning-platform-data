# Integrity of business decisions

## 1. The protection objective is the effective decision in the system

A sales system can store data accurately, authenticate users properly, and still execute a wrong decision: approving a refund beyond authority, accepting a client-modified price, letting a requester self-approve, or re-executing a decision that has already been used.

**Integrity of business decisions** is ensuring that a decision is made and executed from trustworthy data, under the right policy, by an actor with proper authority, on the right object, and under valid effectiveness conditions. What has been decided must not be substituted, reinterpreted, or reapplied outside the permitted scope.

In the **Security Objectives** chapter of the **Business Logic Security** module, this is a cross-cutting protection goal. Business invariants define what must not be violated; state machines express steps and state transition conditions; object-level authorization determines who may act on which record; transactions and idempotency keep decisions consistent under contention or retried requests.

After this lesson, you should be able to:

- Distinguish data integrity from decision integrity and real-world execution integrity.
- Identify the facts, authority, and policy version underlying a decision.
- Bind an approval to the exact record content, rather than merely attaching an "approved" flag.
- Design execution conditions so that data edits, retries, and concurrent processing do not alter the meaning of a decision.
- Write test cases based on prohibited business outcomes.

## 2. What does a business decision consist of?

A business decision answers a question that affects entitlements, assets, or responsibilities. For example:

| Decision | Facts to examine | Effect to protect |
| --- | --- | --- |
| Accept checkout price | Server-determined price, quantity, discounts, taxes, quote expiration | Customer is charged the exact amount under the finalized policy |
| Approve refund | Original transaction, refundable portion, return status, approver authority | No refunding the wrong party, wrong amount, or beyond authority |
| Allow record state transition | Source state, mandatory conditions, acting user | No bypassing checks or approvals |
| Grant object access | Identity, tenant, ownership relationship, work scope | No operating on data or assets outside authorization |
| Issue or claw back reward | Campaign rules, qualifying transaction, issuance history | No claiming benefits repeatedly or retaining benefits against policy |

A decision must be described specifically enough. "Allow refund" does not specify for which record, against which payment, for how much, in what currency, or until when the decision remains valid.

An approval decision can be represented as:

~~~text
Decision:
  action: APPROVE_REFUND
  tenant: T1
  record: RF-1042
  content revision: 7
  payment: P1
  amount: 1,200,000 VND
  approver: U-SUPERVISOR-8
  policy: REFUND-POLICY version 12
  outcome: APPROVED
  decided at: server-recorded timestamp
  execution conditions: record content unchanged, still valid,
                        sufficient refund budget, no execution command yet
~~~

This decision does not automatically permit refunding 2,800,000 VND, switching to another payment, or applying it in another tenant.

### 2.1. Intact data does not prove a valid decision

Suppose the database accurately stores that a record currently has an amount of 2,800,000 VND and status `APPROVED`. Those two fields are not corrupted at the storage layer. However, the approval status might have been created when the amount was still 1,200,000 VND.

If the program simply reads the "approved status" and refunds the current amount, decision integrity has been broken. The system no longer knows what the approver actually agreed to.

| Objective | Core question |
| --- | --- |
| Data integrity | Are values modified and stored through controlled mechanisms? |
| Decision integrity | Given the right facts and authority, is this conclusion valid and free from alteration of meaning? |
| Execution integrity | Does the effect match what was authorized, with the permitted count and conditions? |
| Confidentiality | Who is allowed to view the facts, decisions, and related documents? |
| Availability | Can the workflow continue processing within service limits? |

These objectives are related but do not substitute for one another. Encrypting a record does not fix a flawed self-approval rule. Scaling up throughput capacity does not prevent a syntactically valid refund command that exceeds authority.

## 3. From facts to effects: a chain that must be protected

A decision can be viewed as the output of a function:

~~~text
decision = evaluate(
    actor and authority,
    object with content revision,
    authoritative business facts,
    policy with version,
    evaluation context and time
)
~~~

This is a mental model, not a requirement to cram all data into one giant function. It forces the designer to identify the source of every input.

~~~mermaid
flowchart LR
    A[Identity and authority] --> E[Policy evaluation]
    B[Record content snapshot] --> E
    C[Trustworthy business facts] --> E
    D[Policy version and time] --> E
    E --> F[Decision with bound content]
    F --> G[Verify execution conditions]
    G --> H[Effect and audit record]
~~~

There are two distinct checkpoints:

1. **At decision time:** are the facts and authority sufficient to reach a conclusion?
2. **At execution time:** does the object still match the decision and mandatory current conditions?

Some facts should be locked into a snapshot, such as an agreed price or submitted content. Some facts must be re-checked at execution time, such as remaining refund budget, whether the decision has been revoked, and active transaction freezes. It must be clearly specified which type is snapshotted and which must be re-verified; do not use a stale snapshot to substitute for all current conditions.

### 3.1. Classifying inputs by trust level

| Input | Common authoritative source | What should not be implicitly trusted |
| --- | --- | --- |
| Caller, active tenant | Authentication context and permission-checked tenant selector | Arbitrary `userId`, `tenantId` in JSON |
| Price and discount | Pricing service or finalized transaction snapshot | Displayed price or total sent by browser |
| Authority scope | Permission store, assignments, and server-side business rules | A client-supplied `isManager=true` flag |
| Remaining refundable amount | Payment ledger, holds, and related refund commands | Total amount of the current record alone |
| External result | Verified callbacks, reconciliation queries, source-checked events | Browser return URL with `success=true` parameter |
| Expiration check time | Server clock and defined time policy | Device time or self-reported timestamp |

A fact coming from an internal service still needs the right scope, semantics, and freshness. "Internal" does not guarantee that a permission replica is up to date, a price is in the right currency, or a record ID belongs to the same tenant.

## 4. Running scenario: modifying the amount after approval

Consider an illustrative policy:

- Payment P1 of tenant T1 actually captured 3,000,000 VND and still has full refund eligibility.
- Record RF-1042 requests a refund of 1,200,000 VND.
- A supervisor may approve up to 2,000,000 VND per record within their assigned scope.
- Larger amounts require the finance department's approval workflow.
- The requester must not self-approve.
- Each final approval decision may produce only one business refund command.

At content revision 7, the supervisor approves 1,200,000 VND. If the record-editing feature still lets the requester change the amount to 2,800,000 VND while keeping the approved flag intact, the worker may refund the new value.

Here:

- The supervisor may have logged in properly and acted within authority at approval time.
- The requester may have permission to edit the record in certain states.
- The 2,800,000 VND amount is still less than the captured payment, so a "do not refund more than paid" check may still pass.
- The executed decision is still wrong because no authorized party approved the new content through the mandatory workflow.

### 4.1. How to preserve the meaning of approval

Decisions must be bound to a **business-meaningful content revision**, such as `contentRevision=7`, along with the approved fields. When changing the amount, currency, payment, beneficiary, or conditions affecting approval:

1. Increment the content revision.
2. Transition the record back to a state requiring review or re-approval per policy.
3. Invalidate execution eligibility from the old decision.
4. Retain the old decision's history to explain what happened.

One should not retroactively overwrite an old decision with new content. A recorded decision is evidence of a past evaluation, not a status cell that can be arbitrarily updated.

In this design, `contentRevision` increments only when decision-affecting data changes. It differs from an aggregate's technical version used for optimistic locking, which may also increment on state changes or unrelated metadata edits. If a single version field is used, how binding works before and after each state transition must be specified so a newly created decision does not immediately invalidate itself.

### 4.2. Can approval be kept when other fields change?

Fixing a typo in an internal note might not require re-approval. Changing the refund reason, supporting documents, quantities, or payee can have direct impact.

Impactful fields must be listed and every write path controlled—including APIs, staff UIs, data-import jobs, and background workers. If one endpoint increments the revision while another job updates the amount without incrementing it, the binding mechanism is still broken.

If the business permits approving up to a ceiling rather than a fixed amount, this must be explicitly modeled: e.g., "permit refunding up to 1,200,000 VND for these line items." Do not implicitly interpret a specific-amount approval as a blanket limit usable across arbitrary objects.

## 5. Properties required for an intact decision

### 5.1. Right actor and authority

Authentication only answers who the caller is. A functional permission like `APPROVE_REFUND` is not enough to decide whether that person may approve a specific record.

Tenant, scope of responsibility, monetary limit, record type, and relationship to the requester must be checked. Separation-of-duties rules must compare the exact identities or relationships specified by policy. Someone holding both requester and approver roles is not automatically allowed to self-approve.

If policy requires two independent approvers, two requests from the same actor must not count as two approvals. Identity and uniqueness constraints must exist where decisions are stored.

### 5.2. Right object and relationships

A decision must be tied to a specific tenant, object type, and identifier. Relationships among record, order, line items, payment, and recipient must also be verified.

Owning an order does not prove entitlement to use any arbitrary `paymentId`. Similarly, a valid approval decision in tenant T1 must not be usable for a record sharing the same display code in tenant T2.

### 5.3. Right facts and policy

Policy must define required inputs, calculation logic, and denial conditions. Missing critical facts must lead to an explicit outcome such as pending verification, evaluation error, or policy denial—never silently treated as permitted.

For example, a failing permissions service must not cause the program to skip limit checks. An unresponsive promotions service does not mean all coupon codes are valid.

Versioned policies help explain historical decisions and manage changes. However, recording a `policyVersion` string does not by itself prove the right version was enforced. Evaluation code must actually load the corresponding immutable version, and sufficient evidence must exist to show which facts were used.

### 5.4. Right timing and validity conditions

A decision can expire, be revoked, or become stale because record content changed. It is necessary to distinguish:

- The decision is still valid under its fixed expiration.
- The record is still in an executable state.
- Required current conditions still hold.
- Handling rules when the approver's permissions or the policy changes have been defined.

There is no universal answer that every permission change must invalidate every past decision. Some businesses honor validly created approvals; others require the approver to still hold authority at execution time. The system must enforce the defined choice consistently rather than letting outcomes depend on caches or worker ordering.

### 5.5. Effect matching content and allowed execution count

An approval decision must not become an unlimited license. If business rules specify one refund command per decision, uniqueness is needed on `decisionId`, not merely on a client-chosen request key.

In other domains, a single decision may permit multiple uses up to a limit. In that case, consumed and reserved amounts must be tracked atomically. Do not mechanically apply a "one-time" rule to every decision.

## 6. What do invariants and state machines protect together?

Some invariants for the refund example:

~~~text
Executed content must match approved content.
Approver must have authority under the applicable policy.
If self-approval is forbidden: approver differs from requester.
A final decision must not generate multiple business refund commands.
Total refunded + reserved + new amount must not exceed the relevant budget.
Records may only execute from permitted states.
~~~

Every invariant needs a concrete enforcement point. Do not leave critical rules existing only in documentation or a single UI screen.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit exact content revision
    PENDING_APPROVAL --> APPROVED: Sufficient approvals per policy
    PENDING_APPROVAL --> REJECTED: Not approved
    PENDING_APPROVAL --> DRAFT: Edit content requiring re-review
    APPROVED --> DRAFT: Edit content and invalidate old decision
    APPROVED --> EXECUTION_PENDING: Check binding and reserve budget
    APPROVED --> REVOKED: Revoked under authority
    EXECUTION_PENDING --> COMPLETED: Confirm successful effect
    EXECUTION_PENDING --> EXECUTION_FAILED: Confirm final failure
~~~

This is an illustrative diagram, not a universal workflow for every product. Policies for retrying after failure, creating a new decision, or recovering records need to be added according to business needs.

Do not allow editing decision content during an executing state simply by transitioning it back to draft. When an external command may already have been sent, its outcome must be determined first, or an explicit cancellation, adjustment, or compensation workflow applied.

A status enum does not protect a workflow by itself. All state transition paths must check source state, permissions, content revision, and business conditions.

## 7. Maintaining consistency between checking and recording

### 7.1. Risk of checking first, data changing afterward

**Time-of-check to time-of-use** (TOCTOU) bugs occur when a condition holds at check time but no longer holds at use time.

For example:

~~~text
T1: Worker reads approved record, content revision 7.
T2: Another operation edits the record to revision 8.
T1: Worker executes the amount from the new record or skips the version check.
~~~

The issue is not solved merely by re-calling a check function a few lines before a write. A mechanism is needed to ensure concurrent modifications cannot interleave between checking and claiming execution rights.

Row locking within a transaction, optimistic locking, or conditional updates can be used, depending on the model and database engine. Illustrative SQL example:

~~~sql
UPDATE refund_request
SET state = 'EXECUTION_PENDING',
    execution_id = :execution_id
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND state = 'APPROVED'
  AND content_revision = :approved_content_revision
  AND active_decision_id = :decision_id;
~~~

The application proceeds only if the updated row count equals 1. Decision parameters must be taken from the verified authoritative decision record, not accepted verbatim from the client.

This is only part of the transaction. The same transaction must also verify that the decision has not expired or been revoked under the chosen consistency model, reserve the relevant budget, create the unique execution command, and write to an outbox if another service must be called. Record-editing operations must also obey state rules so content cannot change after a worker has claimed execution rights.

### 7.2. Multiple records sharing a single budget

Locking RF-1042 does not lock another record refunding from the same P1. Therefore, the payment's budget and line-item refund eligibility also need protection on the shared record.

For the same payment and currency:

~~~text
refunded + reserved + new_amount <= refundable_budget
~~~

Checking the condition and writing from two separate transactions can allow both to succeed. Budget reservation must be atomic, such as a conditional update or locking the corresponding record. All refund flows must follow that same mechanism.

### 7.3. Decisions outside a transaction

If evaluation calls an external service, do not assume a local transaction keeps facts on the other side unchanged. A contract such as a versioned snapshot, time-limited quote, tokenized benefit hold, or re-confirmation at consumption time is needed.

When a fact cannot be locked or held atomically, the design must specify how expiration is detected and failure handled. Keeping a transaction open while waiting on the network does not create cross-service atomicity.

## 8. Java illustration: content-bound approval

The following snippet is **architectural skeleton code**, not a standalone runnable program. It illustrates creating a final approval when the caller and record satisfy policy. Flows requiring additional finance approval must be handled separately and must not become final approvals simply because this method is invoked.

~~~java
record ApproveRefundCommand(
        String requestId,
        long expectedContentRevision) {}

record ApprovalReceipt(
        String decisionId,
        String requestId,
        long approvedContentRevision) {}

public ApprovalReceipt approveRefund(
        ActorContext actor,
        ApproveRefundCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var request = refundRequests.lockByTenantAndId(
                actor.tenantId(), command.requestId());

        permissions.requireCanReviewRefund(actor, request);
        request.requirePendingApproval();
        request.requireContentRevision(command.expectedContentRevision());

        // The snapshot contains server-owned business fields.
        var snapshot = request.approvalSnapshot();
        var facts = authoritativeFacts.forApproval(actor, snapshot);
        var policy = policies.immutableVersion(request.policyVersion());

        var evaluation = policy.evaluateFinalApproval(
                actor, snapshot, facts);

        // Rejects self-approval, insufficient authority and missing approvals.
        evaluation.requireFinalApprovalPermitted();

        var now = serverClock.instant();
        var grant = ApprovalGrant.issue(
                snapshot.binding(),
                policy.version(),
                actor.subjectId(),
                now,
                policy.expiryFrom(now));

        decisions.insertImmutable(grant);
        refundRequests.attachApprovalAndMarkApproved(
                request, grant.id(), snapshot.contentRevision());
        auditOutbox.appendApprovalCreated(grant.auditRecord());

        return new ApprovalReceipt(
                grant.id(), request.id(), snapshot.contentRevision());
    });
}
~~~

Mandatory contracts of the skeleton code:

1. `ActorContext` comes from a trusted authentication context. Tenant and object access permissions are still checked on the server.
2. `lockByTenantAndId` protects the same record against concurrent modification inside the transaction. Other write paths must use a compatible mechanism.
3. `approvalSnapshot` contains the exact content to approve: related objects, amount, currency, content revision, and impactful facts. It contains no unverified self-declared amounts.
4. `authoritativeFacts` have clear sources, freshness, and validity preservation. Shared limits may still need re-checking at execution time; a snapshot at approval time does not itself reserve budget.
5. `evaluateFinalApproval` applies the exact policy version, checks value-based authority, separation of duties, and required prior approvals. General roles do not replace this evaluation.
6. `insertImmutable`, attaching the decision to the record, and appending the audit event succeed or roll back together in the local transaction.
7. Unique constraints prevent recording two incompatible final approvals or counting one person as multiple approvers. In-process Java locks are insufficient when multiple instances exist.
8. Retries after a lost response must find the already-created decision per the API contract and business constraints rather than creating a new decision.

At execution time, do not merely read `request.state == APPROVED`. The executor must load the decision, match the binding, verify validity, claim execution rights, and protect the budget. This example does not yet implement those steps.

For money in Java, use integer minor units with overflow checks, or `BigDecimal` with explicit scale and rounding mode. Do not use `double` to enforce limits. Currency is part of the facts; do not directly add or compare amounts of different currencies without a conversion policy.

## 9. What evidence should a decision store?

A decision record useful for execution and auditing typically includes:

| Data group | Illustrative contents |
| --- | --- |
| Identifiers | `decisionId`, action type, tenant, object |
| Content binding | Content revision and approved fields, or reference to an immutable snapshot |
| Authority | Approver, requester identity, scope or required authority evidence |
| Policy | Identifier and exact version used during evaluation |
| Outcome | Permitted, denied, additional approval needed, or insufficient facts |
| Reason | Business-meaningful reason code, satisfied or unsatisfied conditions |
| Validity | Decision timestamp, expiration, and revocation status if applicable |
| Execution | Reference to created commands, portion of entitlement consumed or reserved |

There is no need to copy all sensitive data into logs. One can store references to a protected snapshot, minimal facts, or trails suitable for traceability and retention periods. Users viewing history must also have object-level authorization.

Storing input data and policy versions helps explain or re-evaluate decisions, though it cannot always reproduce every decision identically. If an external service returned a risk outcome without storing the necessary facts or model version, re-running later may yield a different result. The system should clearly state the limits of its evidence.

### 9.1. Hashes do not create authority

A content hash can help detect mismatches against a trusted reference value. If a user is allowed to change both the content and the hash, the hash does not prove approval.

When using a hash to bind content, schema and canonicalization must be defined: required fields, representation order, currency units, decimal places, and null values. Hashes of arbitrary JSON strings can differ due to formatting despite identical meaning, or omit business fields if inputs are poorly chosen.

Within a single system, a decision record protected by write permissions and transactions may already suffice; not every approval requires a digital signature.

If passing a decision token across services, a signature or MAC only protects content within the scope of the corresponding key model. The receiver must still verify the issuer, intended audience, tenant, object, action, validity, revocation status, and reuse. A cryptographically valid token does not by itself prove that the current budget is still sufficient.

## 10. Retries and external effects must preserve the same meaning

Three things are easily confused:

- **Request idempotency key:** identifies resubmissions of the same intent within an API scope.
- **Decision ID:** identifies the outcome of a specific business evaluation.
- **Execution command ID:** identifies the effect generated from that decision.

If a user sends a new idempotency key, an old decision ID must not become a source for generating additional financial commands beyond policy. A uniqueness constraint from decision to command is needed, or a limit-deduction mechanism if a decision may be used multiple times.

Illustrative flow for a single-use refund decision:

1. Local transaction verifies the decision, reserves budget, creates one execution command, and writes to the outbox.
2. Worker sends the command with a stable ID, using the provider's idempotency capabilities per its supported contract.
3. If the worker crashes or loses the response, the retry uses the same command and same external key.
4. Once a definite result is known, the system updates status and financial ledgers using duplicate-application prevention.
5. While the result is uncertain, continue reconciling; never create a new business command or release the hold solely because of a timeout.

An outbox preserves committed intent before calling an external service. It does not by itself make external effects happen exactly once. It must be combined with business uniqueness, provider capabilities, and reconciliation.

A refund-succeeded event is also not a new approval command. Duplicate, late, or out-of-order webhooks or messages may only update status within valid bounds; they must never alter approved content.

## 11. Policy changes and decision revocation

When a supervisor's limit drops from 2,000,000 to 1,000,000 VND, how should a record already approved for 1,200,000 VND be handled? This must be answered by policy, not accidental implementation.

Possible options include:

| Application approach | Meaning | Required mechanism |
| --- | --- | --- |
| Honor valid old decisions | Valid approvals under the old version still execute within their finalized scope | Store version, expiration, and current conditions that must still be checked |
| Require re-evaluation before execution | Old decisions are insufficient to trigger effects after policy change | Mark as requiring re-evaluation, communicate reason, prevent worker from using old decision |
| Revoke a specific group of decisions | Applied during incidents or identified risks | Revocation authority, clear scope, history, and synchronization with workers |

Do not silently apply a new policy to reinterpret historical records as if it were the rule at approval time.

Revoking before execution differs from reversing a completed effect. If money has already been refunded, changing the decision status to "revoked" does not claw back the money. A separate adjustment or compensation business operation is required, with its own authority and audit trail.

Permission or policy caches need appropriate expiration, versioning, or invalidation strategies. If conditions require immediate effect, a cache that can return stale data is not sufficient evidence.

## 12. Testing integrity of business decisions

Start by writing down which outcomes are prohibited, then try altering inputs, relationships, timing, or ordering to achieve those outcomes. Perform testing in authorized test environments with test data.

| Scenario | Test action | What must be proven |
| --- | --- | --- |
| Edit amount after approval | Approve revision 7 for 1,200,000 VND, edit to revision 8 for 2,800,000 VND | Old decision cannot execute the new content |
| Edit related fields | Change payment, currency, or recipient after approval | Binding no longer matches; must reprocess per policy |
| Same ID, different tenant | Use a T1 decision on a T2 object | No unauthorized effect or data disclosure |
| Mismatched relationship | Use a valid record with a payment not belonging to the transaction | Blocked at server-side relationship check |
| Exceed authority | Supervisor approves over 2,000,000 VND in the example policy | No final approval created; follows finance workflow |
| Self-approval or double-counting | Requester self-approves; one person submits twice in a two-approver flow | Independence condition not satisfied |
| Missing facts | Permission service or required fact source fails | No implicit allow outcome |
| Concurrent edit vs. execution | Synchronize two threads touching the same record | Either edit wins and forces re-approval, or execution wins and blocks edit; unapproved content never used |
| Budget contention | Two decisions share the same payment | Total refunded and reserved never exceeds limit |
| Retry | Resend same request; then change key while using same decision | No extra decision or effect outside contract |
| Expiration or revocation | Have worker process after expiration or effective revocation | Invalidated decision is not used |
| Policy change | Switch version between approval and execution | Outcome matches published transition rules |
| Lost provider response | Effect occurred but worker times out | No new command created, budget not wrongly released |
| Duplicate or out-of-order events | Replay old messages and webhooks | No double-applying effects or rolling back final states |

For concurrency testing, threads should be synchronized at contentious points and run against a database with real transaction semantics. Two sequential requests or always-succeeding mocks do not prove atomicity.

Do not inspect HTTP status codes alone. Check decision counts, bound content, record status, holds, outbox commands, financial ledgers, and effect counts at the simulated provider.

Sequence-generation tests can be added: create, edit, submit, approve, revoke, retry, execute, and receive events. After every committed step, invariants must still hold. This is helpful when bugs appear only in specific state combinations.

## 13. Audit trails and monitoring

Sufficient facts are needed to answer: **Who decided what, based on which content and policy, and how did the system execute it?**

A useful correlation chain:

~~~text
requestId
  -> contentRevision
  -> decisionId
  -> executionId
  -> externalTransactionId
~~~

Accompanied by tenant, actor, server time, policy version, reason codes, and state transitions. Do not log authentication secrets, full tokens, or unnecessary sensitive payment data.

Signals worth checking include:

- Execution without an active valid decision or mismatched content revision.
- A single-use decision linked to multiple execution commands.
- Frequent edits to financial fields immediately after approval.
- Approval flows unusually concentrated on one requester-approver pair.
- Commands waiting too long for external results without reconciliation.
- Data modifications via admin paths without corresponding history.

Anomalies are grounds for investigation, not automatic proof of fraud. Monitoring also does not replace blocking violations where decisions or effects are made.

Permissions to modify decisions and permissions to modify audit trails must be controlled. If a business account can simultaneously alter amounts, edit approvers, and delete history, ordinary logging cannot guarantee trustworthy evidence.

## 14. Implementation patterns that undermine the objective

| Implementation pattern | Why it is insufficient | Fix aligned with the objective |
| --- | --- | --- |
| Only an `approved=true` flag | Unknown who approved what content | Store decision, binding, and validity conditions |
| Checking only "manager" role | Ignores limits, object scope, and self-approval | Evaluate authority within business context |
| Trusting client-sent amount or tenant | Client can pick favorable facts | Re-determine from server sources and valid relationships |
| Valid approval, but worker uses current data | Content may have changed | Match decision against snapshot or content revision |
| Transactions without contention control | Multiple threads still consume the same entitlement | Use appropriate locking, versioning, or conditional updates |
| Relying solely on idempotency keys | New keys can generate extra effects | Bind uniqueness or budget to the decision |
| Hashing JSON and trusting it as approved | Hash does not verify approver and may omit fields | Protect source record, canonicalize content, and check authority |
| Changing policy and letting workers depend on cache | Inconsistent outcomes by timing | Define versioning and transition rules |
| Deleting wrong decisions to clean data | Loses evidence and may allow reusing entitlement | Revoke or adjust via operations with history |

## 15. Self-check exercises

### Exercise 1: data was not modified without authorization—why is the decision still wrong?

An employee has permission to edit records and changed the amount after approval through the official API. All changes are logged. The worker reads the approved flag and refunds the new amount.

**Answer hint:** permission to edit data does not include permission to expand content someone else already approved. Logs aid traceability but do not prevent wrong effects. Bind the decision to content, invalidate it when relevant fields change, and verify atomically before execution.

### Exercise 2: same decision, two request keys

The API uses idempotency keys and each key creates only one command. A customer sends two different keys referencing the same single-use refund decision.

**Answer hint:** request-key idempotency does not represent entitlement uniqueness. Enforce uniqueness by decision where commands are created, in the same transaction as consuming the entitlement and reserving budget. Two different keys do not expand a decision's authority.

### Exercise 3: approver leaves the company after approving

The record was approved with valid authority yesterday. Today the approver's account is deactivated, while the worker has not yet executed.

**Answer hint:** do not deduce the answer solely from the account currently being locked. Policy is needed regarding historical decision validity, revocation, and conditions to re-check. Whether honoring it or requiring re-approval, enforce it consistently and record the basis.

## 16. Key takeaways

Decision integrity requires more than protecting a single data field. The system must preserve the link between the authorized actor, evaluated facts, applied policy, permitted content, and generated effect.

A testable design must identify trustworthy fact sources, decision bindings, invalidation conditions, and atomic execution boundaries. State machines, object-level permissions, transactions, idempotency, and reconciliation all serve that goal.

The core verification question is: **Can the system prove that this effect is exactly what was permitted, on the right object, under the right conditions and count?**
