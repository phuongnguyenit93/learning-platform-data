# Transition postconditions: conditions that must hold after a state transition

## 1. Learning objectives

In the **State Transitions** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), restricting valid state machine edges only solves part of the problem. After a state transition completes, data, usage entitlements, and resulting obligations must also remain consistent with the new state.

This lesson focuses on **transition postconditions** — conditions that must hold after a state transition succeeds. They help protect business rules against abuse such as bypassing approvals, altering approved amounts, using another object's entitlements, sending duplicate requests, or exploiting concurrent execution.

After this lesson, you will be able to:

- Distinguish preconditions, invariants, and postconditions of a state transition.
- Write verifiable postconditions, including data that must change and data that must stay unchanged.
- Determine what must hold immediately at commit and what completes asynchronously.
- Design transactions, version control, and idempotency to protect postconditions.
- Build test cases capable of detecting business logic attacks.

## 2. Why can changing to the right state still violate business logic?

Consider a refund workflow:

~~~text
REQUESTED ──approve──> APPROVED ──schedule──> PAYOUT_PENDING
    │                                         │
    └──reject──> REJECTED                      └──confirm──> PAID
~~~

A system might allow only the REQUESTED → APPROVED edge yet still suffer from these flaws:

- Recorded APPROVED without saving who approved or what amount was approved.
- The approver altered the amount in the same request, detaching the approval evidence from the original request.
- Two requests were both approved against the same remaining refundable balance.
- An APPROVED record exists while quota has not been reserved because an update failed.
- A PAID record exists simply because a message was queued, even though no payout confirmation was received.
- The request returned an error after commit; the client retried and created another reservation.

The question to answer does not stop at "is going from A to B allowed?", but must include:

> When the system announces that a state transition has succeeded, which facts must coexist and what must never have occurred?

## 3. Mental model: preconditions, invariants, postconditions

A command can be described as a contract:

~~~text
{ I(S) ∧ Pre(S, actor, command) }
              execute(command)
{ I(S') ∧ Post(S, command, S', effects) }
~~~

Where:

- S is the snapshot of business state before the transition.
- S' is the committed state after the transition.
- I is the set of invariants that must hold in every published valid business state.
- Pre represents the conditions that must hold to execute the command at decision and write time.
- Post describes the relationship between before and after, along with required or forbidden effects.

This is the contract for the **success** branch. A complete contract must also specify business errors, conflicts, retries, and cases where the client does not know whether the transaction committed.

| Condition type | Question | Example when approving a refund |
|---|---|---|
| Precondition | Is execution allowed right now? | Request is REQUESTED; actor has permission for the right tenant and object; actor differs from creator |
| Invariant | What must always hold in committed states? | Total paid and reserved amounts do not exceed total captured amount |
| Postcondition | What must exist after success, and how did it change? | Status is APPROVED; approver saved; reserved amount increased by exact approved amount |
| Frame condition | What must the command not modify? | Do not change paymentId, tenantId, creator, or requested amount |

One rule can appear in multiple roles. "Amount must be positive" can be an approval precondition and also a refund request invariant. The difference lies in check timing and guarantee scope.

### 3.1. Postconditions must describe exact changes

Saying "balance is valid after processing" is too vague. Describe it with explicit relations:

~~~text
reservedAfter = reservedBefore + approvedAmount
paidAfter     = paidBefore
versionAfter  = versionBefore + 1
~~~

"Does not exceed limit" protects a boundary; "increases by exact amount" protects the operation's meaning. Both are needed, because incrementing by too little might stay within the limit while still corrupting business obligations.

### 3.2. Success, failure, and unknown outcomes

Three outcomes must be distinguished:

1. **Commit succeeded:** all local postconditions of the transition must hold.
2. **Rejected before commit or rolled back:** no partial business changes from that execution may remain. Security logs about the attempt may be written separately.
3. **Unknown from the client's perspective:** a dropped connection or timeout does not prove the transaction rolled back. The client must have a way to look up or safely retry with the same idempotency key.

Relying solely on HTTP 200 or HTTP 500 to infer final state easily causes duplicate processing during network failures.

## 4. A concrete contract: approving a refund request

The example below uses a chosen business policy for illustration:

- One captured payment can have multiple refund requests.
- Each request is approved for its entire requested amount; changing the amount requires a separate revision workflow.
- Approving reserves quota. It does not yet mean money has been transferred to the customer.
- All amounts in the example are integers in minor units of **the same currency**.
- The requester must not self-approve. Approval rights also depend on tenant, object, and the actor's approval limit.

Let:

~~~text
C = capturedMinor          # Captured payment amount
P = paidRefundMinor        # Amount already paid out
R = reservedRefundMinor    # Amount currently reserved
A = requestedAmountMinor   # Amount of the request under evaluation
~~~

In this simplified model, the quota invariant is:

~~~text
C ≥ 0, P ≥ 0, R ≥ 0
P + R ≤ C
availableMinor = C - P - R
~~~

C is treated as fixed in the example. If the system also has chargebacks, captured-amount adjustments, or other reservation types, the model must incorporate those amounts and related transitions.

### 4.1. Preconditions of approve

At the time of acceptance and persistence:

- The request exists in the tenant where the actor is operating.
- Current state is REQUESTED.
- Actor is authorized to approve this exact request under active policy.
- Actor is not the request creator.
- A > 0 and A ≤ C - P - R.
- Request currency matches the payment currency.
- Request version matches the version viewed by the client, if the API requires version checking.
- The idempotency key has not been used for a different payload in the same scope.

These are server-side checks. Hiding an approve button in the UI or having a matching role in a JWT is insufficient to verify permission on a specific object.

### 4.2. Postconditions of a fresh approve

| Group | Condition after commit |
|---|---|
| State | refund.status = APPROVED |
| Approval trail | approvedBy is the authenticated actor; approvedAt is set by the server |
| Approved content | approvedAmountMinor = A at transition time; do not take a replacement amount from the approve request |
| Quota | reservedAfter = reservedBefore + A; paidAfter = paidBefore |
| Consistency | Quota remains valid; every APPROVED request has a corresponding reservation |
| Anti-reexecution | One valid transition increases the reservation only once |
| Business audit | One approval record exists linking refundId, actor, amount, version, and transitionId |
| Result recovery | A receipt exists so the same idempotency key and same content can retrieve the result |
| Event emission | An intent to emit RefundApproved exists in the outbox in the same transaction, if the design uses events |
| Unchanged | tenantId, paymentId, requestedBy, requestedAmountMinor, and currency remain unchanged |
| Forbidden | Do not disburse money and do not mark PAID merely because approval succeeded |

"Quota remains valid" and "reservation increases by exact A" must be enforced within the same consistency boundary. They cannot be guaranteed by two independent write commands that can succeed separately.

### 4.3. Postconditions of a replay

Retrying with **the same key and same content** is a separate contract branch:

~~~text
responseReplay = storedReceipt
businessStateAfterReplay = businessStateBeforeReplay
newReservations = 0
newApprovalTransitions = 0
newApprovalOutboxRows = 0
~~~

If the current state has already moved to PAYOUT_PENDING, the receipt can still describe the earlier approve outcome. The API should clarify that this is the result of the executed command; to check the latest state, query the current resource.

Do not define the replay postcondition as "resource is still APPROVED," because another valid transition may have occurred after the first approval.

## 5. Placing postconditions inside the right transaction boundary

For the example above, a database transaction should encompass:

~~~text
Lock data needed for decision
    → verify permissions and check receipt
    → check state, version, amount
    → write reservation and APPROVED state
    → write audit, receipt, and outbox
    → commit
    → return success result
~~~

If any mandatory step fails, all business changes from that approve attempt must roll back. The transaction wrapper must return a success result externally only after commit succeeds.

### 5.1. Do not check postconditions after the transaction has ended

The following pattern detects errors only after wrong data has already become observable:

~~~java
refundRepository.markApproved(refundId); // Committed separately.
paymentRepository.reserve(paymentId, amount); // May fail.
checkReservation(refundId); // Too late to roll back both operations.
~~~

If a check is part of the contract, evaluate it against data protected from concurrent updates and let violations abort the transaction. Database constraints should provide an additional safety layer at write/commit time.

An in-memory check does not replace concurrency control. Two transactions can both check successfully against the same stale data.

### 5.2. Shared resources must be protected

Suppose:

~~~text
captured = 100
paid = 0
reserved = 40
request A = 40
request B = 40
~~~

Both A and B read available = 60. If only individual refund rows are locked, both transactions can still approve simultaneously.

Two distinct failure modes exist:

- A read-then-set update can lose an increment: reserved stays 80 while total reservations require 120.
- An additive update can push reserved to 120, exceeding captured = 100.

Both violate postconditions, in two different ways.

One implementation locks the shared payment row first, then locks the refund row. All transitions increasing or decreasing reserved amounts—including approve, cancel, and payout result processing—must follow the same locking convention. For operations touching multiple payments, add a consistent ordering across payments to reduce deadlock risk.

Using a version only on each refund does not resolve contention between **two different refunds** consuming a shared quota.

### 5.3. Illustrative Java code

The code below is an application-layer sketch using hypothetical repositories and a transaction wrapper. It illustrates contract enforcement order, not a standalone copy-pasteable program.

Key assumptions:

- Route only looks up the refund → payment relation within the right tenant; this relation does not change in the example.
- `lockForUpdate` methods hold row locks until transaction end; all related write paths follow the same protocol.
- All repositories participate in the same transaction and same database.
- `approveWithoutChangingRequest` preserves request fields and increments version once.
- `require...` methods throw business exceptions causing rollback; never use Java `assert` for security checks.

~~~java
ApprovalResult approve(Actor actor, ApproveCommand cmd) {
    return transactions.required(() -> {
        var route = refunds.findRoute(actor.tenantId(), cmd.refundId())
                .orElseThrow(NotFound::new);

        // Lock shared resource first, transitioning object second.
        var payment = payments.lockForUpdate(
                actor.tenantId(), route.paymentId());
        var refund = refunds.lockForUpdate(
                actor.tenantId(), cmd.refundId());

        requireSameParent(refund, payment);
        access.requireCanAccessApprovalResult(actor, refund);

        var scope = new ReceiptScope(
                actor.tenantId(), actor.id(), "APPROVE_REFUND");
        var fingerprint = fingerprints.of(
                scope, cmd.refundId(), cmd.expectedVersion());

        var oldReceipt = receipts.find(scope, cmd.idempotencyKey());
        if (oldReceipt.isPresent()) {
            requireSameFingerprint(oldReceipt.get(), fingerprint);
            return oldReceipt.get().result();
        }

        requireState(refund, REQUESTED);
        requireVersion(refund, cmd.expectedVersion());
        approvalPolicy.requireCanApprove(actor, refund, payment);

        long amount = refund.requestedAmountMinor(); // Server data.
        requireSameCurrency(refund, payment);
        requireNonNegativePaymentAmounts(payment);
        long available = Math.subtractExact(
                Math.subtractExact(payment.capturedMinor(),
                                   payment.paidRefundMinor()),
                payment.reservedRefundMinor());
        requirePositiveAndWithin(amount, available);

        var before = ApprovalSnapshot.of(refund, payment);
        var transitionId = transitionIds.next();
        var approvedAt = clock.instant();

        payment.reserveExact(amount);
        refund.approveWithoutChangingRequest(
                actor.id(), approvedAt, amount, transitionId);

        var result = ApprovalResult.from(refund);
        payments.save(payment);
        refunds.save(refund);
        audit.insertApproval(before, refund, actor, transitionId);
        outbox.insertRefundApproved(transitionId, refund);
        receipts.insert(scope, cmd.idempotencyKey(), fingerprint, result);

        postconditions.requireApproval(before, refund, payment);
        return result;
    });
}
~~~

In this example, the final postcondition check compares the before snapshot with the after entities: reserved amount increased accurately, paid amount remained unchanged, approval evidence is complete, and protected fields did not change. Inserts for audit, outbox, and receipt must fail loudly if unsuccessful; they are not "best effort" operations.

`Math.subtractExact` surfaces arithmetic overflow instead of silently wrapping. `reserveExact` must also check for overflow when adding. Corrupted input data or arithmetic failure must trigger rollback rather than turning into a default success result.

If the same idempotency key is used concurrently on **two different refunds**, locking payment may not serialize both transactions. Therefore, `receipt` must still have a unique constraint on scope and key. The losing transaction must roll back; then an outer handler outside the transaction reads the receipt in a fresh transaction, compares fingerprints, and returns a replay or reports a conflict. Never catch a unique violation and continue using the failed transaction.

### 5.4. Constraints and conditional updates

Depending on the storage model, defense layers can include:

| Mechanism | Protected condition | Limitation |
|---|---|---|
| CHECK on amounts | Non-negative; paid ≤ captured; reserved ≤ captured - paid | Does not automatically prove the sum of reservations across all refunds matches a counter |
| NOT NULL or state-conditional CHECK | APPROVED must have approvedBy, approvedAt, approvedAmount | Subsequent states may also need to preserve this evidence |
| UNIQUE on transitionId or approval record | No two approval records for the same transition | Does not protect shared quota on its own |
| UNIQUE on receipt scope and key | Does not accept two independent results for the same key | Must compare fingerprints to detect key reuse for another payload |
| Foreign keys | Audit, reservation, or outbox references valid objects by design | Business permissions must still be checked separately |
| Update by state and version | A stale snapshot cannot overwrite a newer state | Needs a separate mechanism for cross-object invariants |

An alternative to explicit locking is a conditional update:

~~~sql
UPDATE payment
SET reserved_refund_minor = reserved_refund_minor + :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :payment_id
  AND :amount > 0
  AND :amount <= captured_minor
                 - paid_refund_minor
                 - reserved_refund_minor;
~~~

The transaction must verify **exactly one row** was updated; never proceed to write APPROVED when the row count is 0. Updating refund by state/version, audit, receipt, and outbox must still remain in the same transaction; failure in any mandatory step must roll back the reservation as well.

This is an illustrative option replacing unprotected read-then-write steps. You must verify the concurrency semantics of your DBMS and isolation level. For complex multi-row invariants, locking the appropriate dataset or a stronger isolation level with full transaction retry handling may be required.

Do not infer that "having opened a transaction" means every invariant is automatically guaranteed.

## 6. Which postconditions must hold immediately, and which can arrive later?

### 6.1. Separating internal state from external-system reality

After approve, the system can commit to:

~~~text
APPROVED
+ quota has been reserved
+ intent to emit event has been durably recorded
~~~

It cannot yet commit to:

~~~text
customer has received money
all consumers have processed the event
notification email was delivered successfully
~~~

A local database cannot automatically roll back a payout that already occurred at a payment gateway. Do not put payment gateway calls inside the transaction and assume the two systems become atomic.

To reach PAID, a separate contract must require trusted payout completion evidence: verify notification source or query result, match transaction ID, payment/refund, amount, currency, and provider status. Duplicate or late notifications must not increment paidRefundMinor a second time.

In this model, upon confirming payout A succeeded:

~~~text
reservedAfter = reservedBefore - A
paidAfter     = paidBefore + A
refundAfter.status = PAID
~~~

Those internal changes must be committed together. Multi-step payout models may need additional states and artifacts; do not assume a single boolean success suffices for every integration.

### 6.2. Outbox protects intent, not exactly-once delivery

An appropriate local postcondition is "one outbox row exists for transitionId committed." It is not "the broker received it exactly once."

The publisher may re-emit after sending successfully but before marking sent. Therefore:

- Each event has a stable eventId, aggregateId, and appropriate version/sequence.
- Consumers have a mechanism to recognize already-processed events.
- Local effects and the consumer's processed marker should commit in the same transaction if in the same data store.
- If the consumer calls external systems, idempotency and reconciliation are again required at that boundary.
- Consumers must not infer order from arrival time; events can be delayed or reordered.

If the flow requires asynchronous processing, also specify deadlines and timeout actions, such as: "unprocessed outbox after operational threshold triggers alerts and retries." That is a liveness requirement, distinct from conditions that must hold immediately after commit.

### 6.3. Compensation is also a transition needing a contract

If a request is APPROVED but not yet paid and business rules allow cancellation, cancellation may release the reservation. The contract must verify it releases only once and does not run concurrently with the step making the payout irreversible.

If the provider has already transferred funds, flipping state back to REQUESTED and decrementing paid does not undo the real world. A separate business recovery workflow with its own evidence and postconditions is required.

## 7. Protecting data and permissions bound to transitions

### 7.1. Commands accept only data the caller is allowed to decide

For approve in the example, the API may only need refundId, expectedVersion, and idempotency key. The following values are determined by the server:

- actorId from the authenticated identity.
- tenantId from the verified context and bound into queries.
- approvedAmount from the locked request.
- approvedAt from the server clock.
- approvedBy, transitionId, and document links set by business logic.

Do not bind full client JSON directly onto entities and save them. If the client sends extra approvedAmount, paymentId, approvedBy, or status fields, the API contract must reject disallowed fields or enforce an explicit ignore policy; those fields must never affect business outcomes.

### 7.2. Postconditions include the "unchanged" part

A list of fields required to have values still does not stop operating on the wrong object. You can explicitly write:

~~~text
refundAfter.id                   = refundBefore.id
refundAfter.tenantId             = refundBefore.tenantId
refundAfter.paymentId            = refundBefore.paymentId
refundAfter.requestedBy          = refundBefore.requestedBy
refundAfter.requestedAmountMinor = refundBefore.requestedAmountMinor
refundAfter.currency             = refundBefore.currency
~~~

For data required to be immutable after approval, subsequent transitions must protect it too. If editing the amount after APPROVED is permitted without invalidating the old approval and recalculating the reservation, the newly established postcondition loses its meaning.

A request-editing workflow can create a new revision and move back to pending approval, but it needs a dedicated contract for cancelling the old approval, releasing quota, and linking history.

### 7.3. Permissions must bind to the object and decision time

The condition "actor has role APPROVER" does not express:

- Is the actor allowed to operate in this tenant?
- Is the actor allowed to approve this payment/refund?
- Does the amount exceed the actor's approval limit?
- Is the actor the creator or beneficiary restricted by segregation-of-duties policy?

Permission checks must use authoritative data at the decision point, within the chosen consistency boundary. If the business requirement is that permission revocation takes effect immediately even against concurrent transactions, authorization data also needs appropriate coordination, such as locks or policy version checks. Locking only the refund row does not by itself resolve permission-change races.

For replays, verify the caller is currently allowed to view the corresponding result before returning the receipt. Knowing an idempotency key is not proof of access permission.

## 8. Testing postconditions with abuse scenarios

The scenarios below guide test construction. When applying them to a real system, verify committed state using a fresh read after the command rather than inspecting in-memory Java objects alone.

### 8.1. Test matrix

| Scenario | Outcome to verify |
|---|---|
| Valid approve | APPROVED; complete evidence; reservation increases by exact A; paid unchanged; audit, receipt, outbox match contract |
| Creator self-approves | Rejected; state and reservation unchanged |
| Actor from another tenant knows refundId | Object inaccessible; no business changes occur |
| Client sends extra amount, approver, or status | Cannot alter server-decided values; if request rejected, no business effects occur |
| Stale version | Rejected or returns conflict per API; newer data not overwritten |
| Same key, same payload, retried after commit | Returns old receipt to authorized caller; no reservation increase or extra approval event |
| Same key, different refundId or expectedVersion | Reports content conflict; no additional state transition |
| Two different keys concurrently approve one refund | At most one fresh approve; the other receives conflict or existing result per contract |
| Two refunds compete for quota sufficient for only one | At most one request is reserved; total quota remains valid |
| Error writing mandatory audit, receipt, or outbox | Rolls back both refund state and reservation |
| Client times out after commit then retries | Receives stored result; no extra effects |
| Event delivered twice | Consumer does not create the same business effect twice |
| Payout notification with wrong amount, currency, or link | Does not transition to PAID; does not update payout counters |
| Duplicate successful payout result | Does not increment paid or decrement reserved a second time |
| Zero, negative, over-limit, or overflowing amount | Rejected; no corrupted committed state |

For rejected requests, "no business changes" does not prohibit writing security logs about the attempt. Separate **successful approval** audits from logs of a blocked request.

### 8.2. Concurrency tests must create genuine overlap

Sending two requests sequentially does not prove safety under concurrency. A meaningful concurrency test should:

1. Create a payment with available = 60 and two REQUESTED refunds of 40 each.
2. Use two independent transactions or two connections.
3. Coordinate so both commands genuinely contend at the reservation point.
4. Wait for both to finish, including retry branches if the design retries.
5. Re-read in a fresh transaction.
6. Verify only one request is approved, reservation increased by exact 40, and artifacts appear only for the winning attempt.

Do not check only `reserved ≤ captured`. In a lost-update bug, the counter can stay under the limit while both refunds are APPROVED. Verify also the relationship between the counter and reservations represented by each refund's state/records.

### 8.3. Fault injection at mandatory boundaries

Example integration test injecting a controlled fault when inserting outbox:

~~~text
Before:
  refund.status = REQUESTED
  payment.reserved = 20
  refund.amount = 30

Execution:
  update reservation
  update refund
  insert audit
  insert outbox → error

After transaction finishes:
  refund.status = REQUESTED
  payment.reserved = 20
  no new approval audit
  no new approval receipt
  no outbox row from this attempt
~~~

This test proves something more valuable than mocking a repository and asserting `save` was called: operations genuinely roll back together at the data store.

Another case should simulate losing the response **after commit**. The expected outcome on retry is replay, not rollback. These two failure points may appear identical as timeouts to the client yet require different recovery behavior.

### 8.4. Transition-sequence testing

Besides individual commands, generate sequences such as:

~~~text
request → approve → approve again → schedule → confirm → confirm again
request → reject → approve
request → approve → cancel → late callback
~~~

After every accepted step, verify global invariants and that exact transition's postconditions. After a rejected step, verify business state parts remain unchanged.

Sequences with late callbacks especially need explicit rules: the system must not cancel an already disbursed payout solely via internal state, nor trust a callback that mismatches records of the tracked payout attempt.

## 9. Design flaws that commonly invalidate postconditions

| Practice | Why it can be abused | Remediation |
|---|---|---|
| Checking only target enum | Missing reservation, evidence, or related data | Define a contract for each command |
| Checking before transaction then writing later | Decision based on state that may have changed | Check under appropriate locking/version mechanism |
| Locking only refund | Other refunds still consume shared quota | Protect shared resource or use conditional updates |
| Using `assert` for security rules | Assertions may be disabled at runtime | Mandatory validation/exceptions and constraints |
| Trusting client-supplied fields | Allows changing amount, actor, or object | Narrow commands; server derives authoritative data |
| Seeing APPROVED and returning success to every request | Masks different payloads or out-of-scope replays | Scoped receipts, fingerprints, and permission checks |
| Generating random eventId on every retry | Each call can still become a new effect | Bind effects to valid transitions and durable idempotency |
| Ignoring 0 updated rows and continuing | Marks APPROVED even when funds were not reserved | Conflicts must abort or roll back the whole command |
| Checking postconditions after commit | Invalid data has already been published | Enforce constraints before or at commit |
| Publishing to broker and assuming refunded | Equates "requested" with "completed" | Intermediate states and payout evidence |
| Auto-retrying after every exception | Can repeat effects already executed externally | Classify errors, bound retries, and protect idempotency |

Specifically, `UNIQUE(transitionId)` only blocks duplicates with **the same ID value**. If each erroneous execution generates a new ID, that constraint can still let it pass. "One approval per valid transition" must be protected by state/version and appropriate business locks, not by ID randomness.

## 10. Applying the same mindset to other domains

| Transition | Notable postconditions |
|---|---|
| Order DRAFT → CONFIRMED | Freeze price per server policy; total matches line items; inventory reservation recorded accurately |
| Voucher PENDING → APPROVED | Approval evidence tied to exact revision; segregation of duties preserved; approved content not editable |
| Promo code AVAILABLE → REDEEMED | Records user and order; usage quota decrements once; retries do not consume extra uses |
| Account ACTIVE → SUSPENDED | Execution paths within suspension scope enforce the published permission revocation policy |
| Invitation PENDING → ACCEPTED | Creates membership in exact organization, exact identity, and permitted role; token reuse cannot create extra memberships |

For a suspended account, if access tokens or permission caches remain valid, updating only a status column may not satisfy the desired postcondition. You must specify whether permission revocation takes effect immediately or within an allowed lag, and every execution path must align with that commitment.

## 11. Transition specification template

Use this template when designing or reviewing a command:

~~~text
Command name:
Object, tenant, and shared resources:
Source state → target state:

Preconditions:
- Object-level permissions, segregation of duties, limits
- State, version, authoritative data

Protected invariants:
- Single-object and cross-object scope

Postconditions of fresh execution:
- State and data that must change
- Data that must remain unchanged
- Artifacts, audit, receipt, outbox
- Effects forbidden at this step

Replay contract:
- Scope and fingerprint
- Stored result; permission check for re-reading
- No additional effects generated

Consistency boundary:
- What commits together
- Locks/version/conditional update/constraints
- Conflict and retry policy

External system effects:
- Success evidence
- Idempotency, reconciliation, intermediate states
- Actions on failure or timeout

Testing:
- Success, wrong permission, altered data
- Duplicate calls, concurrent execution, mid-flight failures
- Re-reading data after commit/rollback
~~~

## 12. Self-check questions

1. Why is the APPROVED state alone insufficient to conclude an approval process is valid?
2. Two different refunds have independent versions. Why can optimistic locking on each refund still allow exceeding shared quota?
3. After a timeout, based on what evidence do you distinguish retrying an old command from a new request?
4. How do replay postconditions differ from the postconditions of the first approve?
5. What does a committed outbox prove, and what does it not yet prove?
6. Besides state and amount, which fields in your domain must remain unchanged after approval?
7. If a mandatory step such as writing an audit fails, what data must be observed after rollback?
8. How must a consumer receiving duplicate payout notifications protect both monetary counters and records?

When answering, specify concretely **which data**, **how much it changes**, **within what boundary**, and **how it is verified**. A useful postcondition must be clear enough for implementers, reviewers, and testers to agree on the exact right state after each transition.
