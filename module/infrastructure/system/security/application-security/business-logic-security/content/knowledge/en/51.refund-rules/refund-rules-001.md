# Refund eligibility

## 1. Refunding is an asset-transfer decision

In the **Refund Rules** chapter, refund eligibility determines whether a request meets the conditions to be accepted for a refund. This is a business security boundary: a flaw in checking permissions, amounts, or state can move money out of the system even if the caller does not exploit any injection vulnerability.

Common abuse scenarios:

- Requesting a refund for someone else's order.
- Modifying the amount or redirecting funds to an account specified by the caller.
- Refunding at the listed price even though the customer purchased at a discounted price.
- Splitting a request into multiple smaller ones to exceed limits or bypass approval.
- Reusing the same return evidence to receive multiple refunds.
- Sending concurrent requests before the system subtracts the remaining refundable amount.
- Exploiting a timeout to cause the system to send another refund command.
- Refunding an amount that was never actually captured or has already been handled through another flow.

A secure API needs to answer three separate questions:

1. **Who is allowed to request or approve on this exact object?**
2. **Which business and financial conditions does the request satisfy?**
3. **Is the refund budget reserved atomically before a command leaves the system?**

An "eligible" result does not mean the money has already been refunded. It only allows proceeding to acceptance and reserving the refund right under a controlled workflow.

## 2. Defining scope and terminology

### 2.1. Baseline model

This lesson first considers the following model:

- An order is linked to one verified capture, in one currency.
- Full or partial refunds are allowed according to server policy.
- Funds are refunded to the original payment method.
- Requests may require return inspection or approval.
- The system reserves the budget upon accepting the refund, before sending the command to the payment gateway.
- Local transactions do not encompass effects at the payment gateway.

Multiple captures, split payments, paying with points, or refunding to another method require separate allocation and permission models. Do not extend the model merely by letting the client pass `paymentId` or `recipientAccount`.

### 2.2. Distinguishing related facts

| Concept | Meaning |
| --- | --- |
| Authorization | Permission to collect funds under the payment protocol; does not automatically mean funds were collected |
| Capture/collection | A collected amount that the system has verified according to policy |
| Refund request | A request to review a refund, not yet guaranteed to be accepted |
| Refund approval | A decision permitting a refund within a defined scope and amount |
| Refund reservation | The portion of the budget held for an active refund command |
| Refund success | Authoritative evidence that the refund operation succeeded |
| Reversal/dispute adjustment | Other changes that may affect the refundable source of funds; must be handled under a separate model |

If the funds are only authorized and not yet captured, the appropriate operation may be voiding/canceling the authorization under the payment source's protocol. Do not label every transaction reversal as a refund and apply the same formula.

An order in the `CANCELLED` state also does not prove that money has been returned to the customer. Order, return, and refund lifecycles must be linked together but should not be collapsed into a single status field.

## 3. Separating action permissions from refund eligibility

### 3.1. Object-level permissions

A customer may be allowed to create a request for their own order. That does not mean the customer is allowed to:

- Approve a request they created themselves.
- Choose an arbitrary source transaction.
- Choose a new recipient.
- Record that the warehouse received the returned item.
- Set the refund status to succeeded themselves.

Staff with the `REFUND_OPERATOR` role must still be restricted by tenant, store, region, refund type, or assigned limit.

An illustrative policy:

```text
Customer creates request:
    same tenant
    AND is order owner
    AND is allowed to create a request for this transaction type

Staff approves:
    same tenant
    AND has REFUND_APPROVE permission
    AND order is within operational scope
    AND amount is within authority limit
    AND satisfies separation-of-duties rules if applicable
```

`tenantId`, identity, and permission limits must be established from an authoritative source. Do not use `approvedBy`, `role`, or `tenantId` in the request body as the basis.

### 3.2. Checking relationships between objects

Even if each individual ID exists, the server must still verify the relationships:

```text
refund request
    belongs to the right order
    belongs to the right tenant
    references the right capture collected for the order
    applies the right line/return entitlement
    refunds to the right original method established by the system
```

One attack pattern is using one's own orderId while substituting someone else's transaction as the captureId. Checking permissions only on the order without verifying the relationship to the source of funds can still cause severe discrepancies.

Unpredictable IDs do not replace permission checks and object-linking verification.

### 3.3. Refunding to a different method is a different permission

In the baseline model, the server derives the refund destination from the original capture; the client does not send a destination account number.

If the business has an alternate payout workflow, it must separately verify the beneficiary, execution permission, approval, and duplicate-payout prevention. Do not let an `alternateDestination` parameter become a bypass around refund rules.

## 4. Business condition groups

Refund eligibility is typically the logical AND of multiple conditions:

```text
canApproveRefund =
    actorCanApproveThisRequest
    AND sourcePaymentIsEligible
    AND orderAndReasonAllowRefund
    AND requestIsWithinApplicableWindow
    AND requiredReturnEvidenceIsValid
    AND requestedScopeIsNotAlreadyConsumed
    AND serverCalculatedAmountIsPositive
    AND refundBudgetCanBeReserved
    AND requiredApprovalIsSatisfied
    AND noBlockingHold
```

Do not replace AND with OR to make the flow "easier to run." Returned goods do not by themselves prove there is money to refund; captured funds do not by themselves prove every user is allowed to request a refund.

| Condition group | Example check | Illustrative reason code |
| --- | --- | --- |
| Source of funds | Verified capture, matching account and currency | `PAYMENT_NOT_REFUNDABLE` |
| State/reason | Pre-fulfillment cancellation, return, or policy-based adjustment | `REFUND_REASON_NOT_ALLOWED` |
| Time window | Based on server-established anchor and timestamp | `REFUND_WINDOW_EXPIRED` |
| Return evidence | Warehouse has acknowledged the right items and quantities | `RETURN_EVIDENCE_REQUIRED` |
| Remaining entitlement | Not yet refunded or reserved for the same scope | `REFUND_SCOPE_ALREADY_RESERVED` |
| Amount | Calculated from finalized transaction values, not client input | `INVALID_REFUND_AMOUNT` |
| Source budget | Sufficient remaining after succeeded and reserved amounts | `REFUND_BUDGET_EXCEEDED` |
| Approval | Appropriate tier and no separation-of-duties violation | `APPROVAL_REQUIRED` |
| Blocking state | No mandatory hold present | `REFUND_ON_HOLD` |

Order status name is not the sole condition. A delivered order may be eligible for a refund through a return flow; a cancelled order may need no refund if no funds were collected. Policy must express the actual business obligation.

## 5. Authoritative decision data vs. untrusted data

| Data | Authoritative source | Input insufficient as evidence |
| --- | --- | --- |
| Captured amount | Verified transaction and source-of-funds ledger | `paid=true` or redirect success page |
| Price and discount | Server-finalized transaction snapshot | Current catalog price or client-sent price |
| Currency | Source transaction and finalized order | Arbitrary currency in request |
| Refunded/pending amounts | Ledger and active refund reservations | Client-calculated total or stale cache |
| Recognized returned goods | Authoritative warehouse receiving workflow | "Item shipped back" button clicked by customer |
| Request time | Immutable server-recorded timestamp per policy | Self-declared `requestedAt` from client |
| Refund destination | Link to the original payment method | New account in request body |
| Approval authority | Managed identity, scope, and limits | Role, approver, or override flag from client |

Read models and caches can be used for display, but the decision to accept a refund requires sufficiently fresh data or a reservation protocol from the owning source.

If the system merely reads a replica saying "500,000 remaining refundable" and sends the command, it has not protected those funds against concurrent requests.

## 6. Deadlines, returns, and approvals

### 6.1. Deadlines must have clear anchors and semantics

A rule such as "refundable within N days" is missing:

- Measured from payment, handover, or delivery confirmation?
- Evaluated at customer submission time or staff approval time?
- Which timezone and interval calculation rule are used?
- Does requesting additional evidence preserve eligibility based on the initial intake time?

These are system policies that must be defined; this lesson does not impose a specific legal or commercial time limit.

If policy evaluates intake time, the server must record that timestamp and prevent the client from backdating. If processing takes longer, do not arbitrarily switch to approval time to reject, nor arbitrarily extend eligibility by editing timestamps.

### 6.2. Return evidence must bind to the exact scope

Verify the return request, line items, quantities, and receiving outcome. The same receiving event must not be used to open multiple duplicate refund rights.

If policy permits refunding before receiving goods or without a return, that must be a defined branch with appropriate permissions and limits. Do not treat `returnRequired=false` sent by the client as a valid exception.

### 6.3. Approval limits must prevent splitting

Suppose a staff tier can approve up to a certain threshold. If only each individual request's amount is checked, a caller can split a large refund obligation into multiple small requests to bypass higher-tier approval.

Policy must specify whether the threshold applies per request, order, incident, or total related scope. If it is cumulative, both approved and reserved amounts within the same scope must be included, with appropriate synchronization.

Approval should bind to the amount, currency, source of funds, line-item scope, and approved content revision. Modifying those fields must invalidate the prior approval or be disallowed.

## 7. Calculating refund amounts from finalized transactions

### 7.1. Refund based on actual paid value, not listed price

Suppose an order has two items:

| Item | Pre-discount price | Allocated discount | Captured item value |
| --- | ---: | ---: | ---: |
| A | 600,000 VND | 60,000 VND | 540,000 VND |
| B | 400,000 VND | 40,000 VND | 360,000 VND |
| Total | 1,000,000 VND | 100,000 VND | 900,000 VND |

In this example considering only item amounts, refunding item A has a basis of at most 540,000 VND based on the captured value and applicable policy, not 600,000 VND taken from the listed price.

Shipping fees, taxes, vouchers, reward points, and other components require separate rules. Do not assume everything is refundable or non-refundable by default. Allocation data must be saved at transaction finalization or have a reproducible calculation procedure.

If the current product price is used, a post-purchase catalog price increase could cause the user to receive back more than they paid.

### 7.2. Rounding and currency units

Use the smallest unit by currency/protocol convention or exact decimal types. Do not use binary floating-point numbers for refund decision calculations.

Ensure that:

```text
sum of allocated discounts = total applied discount
sum of component values = finalized transaction value
total refunded + reserved does not exceed the corresponding limit
```

When allocation produces remainders, use deterministic rules so the total still matches. Do not round each request in a way that favors the caller every time, allowing multiple small refunds to accumulate past the original value.

Check numeric type bounds, addition/subtraction, and unit conversions. Do not assume all currencies share the same number of decimal places.

### 7.3. Two ceiling layers must be controlled

The **source-of-funds ceiling** protects the capture:

```text
Total refund obligations do not exceed the remaining refundable portion of the source of funds.
```

The **business entitlement ceiling** protects the refund reason and scope:

```text
Do not refund multiple times for the same quantity,
do not refund beyond the permitted value of the line item,
do not reuse the same replacement/adjustment right outside policy.
```

Controlling only the capture total is insufficient. A customer might attempt to over-refund item A while still staying under the total amount of an order that also contains item B.

For return-based refunds, track acknowledged quantities and used/reserved refund entitlements. For price adjustments or goodwill credits not based on quantity, enforce separate amount ceilings and obligation types; do not use the absence of quantity deduction to bypass value limits.

## 8. Refund limits must account for reserved amounts

### 8.1. Budget model per capture

In a single-capture, single-currency model, denote:

- `C`: verified captured amount.
- `F`: acknowledged succeeded refund amount.
- `P`: amount currently reserved for refund commands without a final outcome.
- `E`: portion of the source of funds no longer refundable due to other acknowledged adjustments, not overlapping with F or P.

```text
availableRefundBudget = C - F - P - E
```

A new request may only have budget reserved when:

```text
requestedAmount > 0
AND requestedAmount <= availableRefundBudget
```

The formula holds only when all figures share the same capture and currency and groups are not double-counted. An unresolved dispute should not be arbitrarily turned into E; it may require a hold and reconciliation per policy.

If the system has multiple captures, each refund portion must be allocated to each source and the limit enforced per source. The order total does not allow sending a refund exceeding the refundable portion of the selected capture.

### 8.2. Example with an in-flight request

```text
Captured C                      = 1,000,000
Succeeded refunds F             =   200,000
Reserved for other refund P     =   500,000
Other non-overlapping adj. E    =         0

Available to reserve for new    =   300,000
```

A request for 400,000 must be rejected or adjusted under a valid new decision. If only F were subtracted, the system would think 800,000 remained and could easily over-accept.

States such as approved, submitting, provider processing, and outcome unknown may all belong in P. Do not count only succeeded refunds.

### 8.3. Moving buckets atomically upon completion

When there is evidence that a refund succeeded:

```text
P = P - refundAmount
F = F + refundAmount
refund.state = SUCCEEDED
```

These three changes must be consistent within the local transaction. Do not add to F while forgetting to subtract from P, nor subtract from P first and leave a gap for a new request.

When there is conclusive evidence that the command failed finally and created no refund:

```text
P = P - refundAmount
refund.state = FAILED_FINAL
```

Releasing line-item entitlements must follow the corresponding rule. If P is simply reduced while leaving the old command in a state a worker can still retry, the same amount could be used twice.

Redelivered success events must not execute the bucket transition again. Check command state, deduplicate events, and/or enforce uniqueness on the corresponding accounting entry.

### 8.4. Timeouts do not increase remaining budget

A refund call may have succeeded at the provider while the response was lost. In that case, the funds must remain reserved.

Do not do:

```text
timeout -> treat as failed -> release P -> create new refund
```

Instead:

```text
timeout -> OUTCOME_UNKNOWN
        -> keep P
        -> query or reconcile with the same identifier
        -> finalize SUCCEEDED/FAILED_FINAL only with sufficient evidence
```

"Haven't seen success yet" is not equivalent to "definitely not refunded."

### 8.5. External sources can change outside the local flow

Staff might issue a refund directly in the provider's dashboard, or the source of funds might be adjusted from another flow. If that change has not synced yet, the local budget may be stale.

Define where refund decision ownership lives, control action paths, and reconcile external changes. When the remaining refundable source cannot be verified, pause or block per policy.

Locking a row in the application database does not lock every operation at the provider. Do not claim system-wide invariants based solely on a single local transaction.

## 9. Classifying eligibility outcomes

An internal decision may have four outcomes:

| Outcome | Meaning | Action |
| --- | --- | --- |
| `ALLOW` | Sufficient grounds to proceed to reserving budget under the designed protocol | Attempt atomic reservation |
| `DENY` | Deterministic condition not met | Reject with appropriate reason code |
| `REVIEW` | Requires additional approval decision or evidence | Route to review queue |
| `DEFER` | Required data cannot yet be verified | Wait for data, retry, or reconcile |

```java
record RefundEligibilityDecision(
        RefundEligibilityOutcome outcome,
        List<String> reasonCodes,
        long requestVersion,
        String policyVersion) {
}

enum RefundEligibilityOutcome {
    ALLOW, DENY, REVIEW, DEFER
}
```

An `ALLOW` from a preview does not promise the command will be accepted later. Another request may reserve the budget first, return data may be adjusted, or a new hold may be added.

If reliable payment status cannot be obtained, do not automatically switch to ALLOW just to avoid making the customer wait. Nor is it necessary to record a permanent DENY for a transient data error.

Reason codes returned to the customer must match access permissions. Internal control details, risk configurations, or other people's transaction info must not leak via responses.

## 10. State machine clarifying when budget is reserved

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> UNDER_REVIEW: needs inspection
    REQUESTED --> REJECTED: ineligible
    UNDER_REVIEW --> REJECTED: not approved
    REQUESTED --> APPROVED: eligible and reserved
    UNDER_REVIEW --> APPROVED: approved and reserved
    APPROVED --> SUBMITTING: begin submitting operation
    SUBMITTING --> PROCESSING: provider accepted
    SUBMITTING --> SUCCEEDED: confirmed succeeded
    SUBMITTING --> OUTCOME_UNKNOWN: outcome lost
    PROCESSING --> SUCCEEDED: confirmed succeeded
    PROCESSING --> FAILED_FINAL: confirmed final failure
    OUTCOME_UNKNOWN --> PROCESSING: reconciliation shows processing
    OUTCOME_UNKNOWN --> SUCCEEDED: reconciliation succeeded
    OUTCOME_UNKNOWN --> FAILED_FINAL: confirmed not refunded
```

Contracts in this model:

- `REQUESTED` and `UNDER_REVIEW` do not reserve funds on their own and do not guarantee approval.
- Transitioning to `APPROVED` simultaneously reserves the amount and entitlement scope.
- `APPROVED`, `SUBMITTING`, `PROCESSING`, and `OUTCOME_UNKNOWN` continue to count toward P.
- `SUCCEEDED` moves the amount from P to F.
- `FAILED_FINAL` releases only with appropriate evidence that the operation did not refund and can no longer be arbitrarily sent.
- A technical error status is not automatically `FAILED_FINAL`.

If the provider returns a definite rejection at submission, the system may add a direct edge to `FAILED_FINAL` after verifying those semantics. Do not infer that edge from arbitrary HTTP errors or timeouts.

Canceling an approved command is a separate workflow. If the outbox might currently be dispatched by a worker, do not merely change status and release funds; coordinate stopping the job and verify no external effect occurred.

## 11. Atomic budget reservation to block race conditions

### 11.1. Why read-then-check is not enough

Suppose 800,000 remains refundable:

```text
Request A reads 800,000 remaining, wants to refund 500,000.
Request B reads 800,000 remaining, wants to refund 500,000.
Both conclude eligible.
Both send to provider.
```

Without atomic reservation, the total new operations reach 1,000,000 even though only 800,000 remained.

Putting reads and writes in the same transaction does not by itself guarantee safety. Appropriate locking, optimistic locking, or conditional updates are required for the data and database engine.

### 11.2. Conditional update on the source-of-funds budget

A budget schema may store `captured_minor`, `refunded_minor`, `reserved_minor`, `unavailable_minor`, `currency`, `state`, and `version`.

Illustrative reservation:

```sql
UPDATE refund_budgets
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND capture_id = :capture_id
  AND currency = :currency
  AND state = 'OPEN'
  AND version = :expected_budget_version
  AND :amount_minor > 0
  AND :amount_minor <= (
      captured_minor
      - refunded_minor
      - reserved_minor
      - unavailable_minor
  );
```

The application proceeds only if exactly one row is updated. If two requests use the same version, one may win; the other must handle the conflict and re-evaluate per contract, and must not proceed to send money.

Amount and source parameters must come from a server-verified quote and link. SQL cannot rescue a design that takes an arbitrary `amount_minor` from the client while bypassing refund scope checks.

### 11.3. Also reserve line-item refund entitlements

Within the same transaction, the system must also reserve the entitlement portion:

```text
capture budget:
    reserve amount

refund entitlement:
    reserve permitted quantity or value per business scope

refund request:
    record APPROVED and immutable quote

audit + outbox:
    persist decision and submission intent
```

If budget reservation succeeds but entitlement reservation fails, roll back the entire transaction. If only the total amount is reserved, two requests could still try to use the same return right for different value slices.

Related rows must be locked in a consistent order or use a shared versioning protocol to reduce deadlocks and avoid decisions based on stale data.

A unique constraint on `refundId` does not prevent two different refundIds from using the same entitlement. Limits must be enforced by source of funds, line-item scope, and corresponding obligation type.

### 11.4. All write paths must participate in the same protocol

Operations affecting eligibility include:

- Creating or releasing a refund reservation.
- Acknowledging a succeeded refund.
- Recording a source-of-funds adjustment.
- Changing return scope.
- Adding a hold.
- Editing content in a way that invalidates approval.
- Executing a refund from an admin tool.

If a job or admin tool directly updates amounts while bypassing the protocol, proper locking in the main API alone is not enough.

When external facts cause figures to no longer match, record them and transition to a reconciliation/hold state. Do not silently clamp negative numbers to 0 and pretend everything is valid; nor discard real transaction evidence just to keep a data check green.

## 12. Illustrative refund approval in Java

The following snippet is a business skeleton, not a standalone application. It assumes the relevant local data can participate in the same transaction. Calling the provider happens after commit.

```java
@Transactional
public RefundApproval approve(
        VerifiedActor actor,
        ApproveRefundCommand command) {

    // Repository loads and locks by trusted tenant,
    // using a consistent lock ordering for related write paths.
    RefundFacts facts = refundFacts.lockForApproval(
            actor.tenantId(), command.refundRequestId());

    RefundRequest request = facts.request();
    access.requireCanApprove(actor, facts.order(), request);

    if (request.version() != command.expectedRequestVersion()) {
        throw new RefundConflictException("REFUND_VERSION_CONFLICT");
    }

    // Compute solely from server-side transaction snapshot, evidence, and policy.
    RefundQuote quote = calculator.calculate(
            facts, request.requestedScope());

    Instant now = trustedClock.instant();
    RefundEligibilityDecision decision =
            eligibility.evaluate(actor, facts, quote, now);

    if (decision.outcome() != RefundEligibilityOutcome.ALLOW) {
        throw new RefundNotEligibleException(decision);
    }

    // Each reserve function must verify state/version/affected row count.
    refundBudgets.reserveOrThrow(
            facts.captureId(),
            facts.budgetVersion(),
            quote.amountMinor(),
            quote.currency());

    refundRights.reserveAllOrThrow(
            request.id(),
            quote.entitlementAllocations());

    refundRequests.markApprovedOrThrow(
            request.id(),
            request.version(),
            quote,
            facts.originalPaymentDestinationRef(),
            actor.id(),
            now);

    audit.appendRefundApproved(
            request.id(),
            actor.id(),
            quote,
            decision.policyVersion(),
            request.version() + 1,
            now);

    outbox.appendSubmitRefund(
            request.id(),
            facts.captureId(),
            quote.amountMinor(),
            quote.currency(),
            facts.originalPaymentDestinationRef());

    return new RefundApproval(
            request.id(),
            "APPROVED",
            quote.amountMinor(),
            quote.currency(),
            request.version() + 1);
}
```

Implementation contracts:

1. `VerifiedActor` is constructed from trusted authentication and permissions, not deserialized directly from the body.
2. `lockForApproval` verifies the right tenant and request–order–capture relationship, protecting data used for the decision.
3. `eligibility` checks source status, approval authority, evidence, policy, and all mandatory holds.
4. `markApprovedOrThrow` only accepts allowed states; approved quote and refund destination must not be arbitrarily modified.
5. Budget, entitlement, request, audit, and outbox commit together or roll back together; exception configuration must actually ensure this.
6. An idempotency layer stores command results and detects retries; the example omits this layer.
7. Do not call the provider while holding the transaction and expect rollback to retrieve the money.
8. An `APPROVED` response indicates acceptance and budget reservation, not completion confirmation.
9. Data in other services requires its own reservation/reconciliation protocol; local locks do not protect remote data.

In case of a version conflict, reload to display the new state. Do not automatically substitute the caller's `expectedVersion` and proceed to approve changed content.

## 13. APIs should express intent, not accept self-declared facts

### 13.1. Client request

A request-creation API may accept scope and reason:

```http
POST /orders/{orderId}/refund-requests
Idempotency-Key: 3c0fe249-...

{
  "reason": "RETURN_ACCEPTED",
  "items": [
    {
      "orderLineId": "line-a",
      "quantity": 1
    }
  ]
}
```

`reason` is the customer's proposed reason, not proof that the warehouse received the item. The server maps it to the appropriate evidence and policy.

Fields that must not be mass-assigned from the request:

```text
approvedBy
approvedAmount
paidAmount
refundSucceeded
providerRefundId
returnAccepted
destinationAccount
tenantId used as authority source
```

If the product lets the customer propose an amount, that amount is merely an intent to be checked against the quote and policy. It must never become the amount sent to the provider before the server establishes it.

### 13.2. Preview and approval are two different steps

A preview response might be:

```json
{
  "outcome": "REVIEW",
  "proposedAmountMinor": 540000,
  "currency": "VND",
  "requestVersion": 3,
  "policyVersion": "refund-policy-5",
  "reasonCodes": [
    "APPROVAL_REQUIRED"
  ]
}
```

The example uses integer minor units per the illustrative transaction's convention.

Preview does not reserve budget. Approval must re-check data and atomically reserve the budget.

A signed quote or token only proves the content was issued and not tampered with under that mechanism. It does not by itself prove the budget has not been used, approval has not been revoked, or the source of funds is still eligible.

### 13.3. Error codes and statuses must express reality accurately

| Case | Illustrative response |
| --- | --- |
| Unauthorized or out-of-scope resource | `403` or `404` per policy |
| Stale version, changed state, or budget reserved by another request | `409` with business error code |
| Invalid payload/quantity | `400` or `422` per contract |
| Task accepted pending processing | `202` if the API has asynchronous acceptance semantics |
| Returning committed request/approval result | `200` or contract-appropriate code, with clear business status |

Do not return `REFUNDED` when merely writing to the outbox. The customer needs to know whether the system is reviewing, has approved, is processing, or has received confirmation of success.

## 14. Idempotency from request to provider

### 14.1. Retrying the same command

Key scope must bind to tenant, caller/client scope, and operation. Fingerprint must include resource, line-item scope, reason, and meaningful business fields.

Key rules:

- Same key and same fingerprint return the same recorded result.
- Same key with a different order, quantity, or content must be rejected.
- Authentication and access permissions are still checked before returning the stored result.
- Two requests with the same key must not both run business logic and only save the result afterward.
- Local acceptance result and reservation are recorded consistently.
- Using a new key cannot exceed money ceilings or already-reserved entitlements.

When retrying an already-committed approval command, the idempotency layer must look up that result per contract. Do not let a new command's version check misinterpret a valid retry as a completely different approval.

### 14.2. Retrying outbound operations

Workers use a stable refund identifier, such as `refundRequestId`, to link every delivery attempt. If the provider supports idempotency, use it according to the exact scope and semantics of that protocol.

Do not generate a new business refund ID on each worker run.

When uncertain whether the operation succeeded:

```text
keep reservation
query by reference/provider id
ingest verified webhook
reconcile amount, currency, capture, and status
finalize outcome with conditional update
```

The provider's idempotency retention period may differ from how long an operation stays stuck. Do not automatically resend after a long delay assuming the old key still prevents duplicates; reconcile according to the integration contract.

If the source lacks sufficiently strong deduplication or query capabilities, the system must have a way to handle operations with unknown outcomes. Local outboxes and retries do not by themselves guarantee that monetary effects happen only once.

### 14.3. Events with different IDs can still describe the same refund

A provider may send multiple events about one transaction. Deduplicating by `sourceEventId` protects against reprocessing the same message; refund state and ledger constraints protect against recording the same effect multiple times.

A second success webhook with a different eventId must not add to F again or release P again for the same refund.

Do not infer ordering via "later-arriving webhook overwrites earlier-arriving webhook." When outcomes conflict, retain evidence and reconcile against the authoritative source.

## 15. Cases requiring model extension

### 15.1. Multiple payment sources

If an order is paid with two captures or a mix of money and other entitlements, store explicit allocations.

For example:

```text
total refund = portion refunded from capture A
             + portion refunded from capture B
             + portion restoring entitlements per policy
```

Each part has its own limit, asset type, identifier, and status. Do not add different currencies or reward points into a single number and send it to an arbitrary source.

Any currency conversion must follow policy and sourced exchange-rate data, never a client-supplied rate. Refunds across multiple sources may complete at different times; the overall status must reflect the remaining pending parts.

### 15.2. Order cancellation that already commits a refund obligation

In the earlier model, `REQUESTED` is a review ticket, not yet a refund commitment.

If a cancellation command already **accepts a refund obligation**, a reservation or equivalent source-holding mechanism must be recorded at the boundary where that obligation is accepted. Do not wait until staff approve on the refund screen to start reserving funds, while other operations can still consume the source of funds.

Avoid two flows both creating obligations for one event:

```text
order cancellation auto-creates refund
+ customer submits manual refund request for the same items
```

They must link to the same obligation or be governed by entitlement/budget limits so they do not create duplicate refunds.

### 15.3. Refunding before receiving returned goods

This can be a business option, but it requires defining:

- Who has permission to accept the exception.
- Permitted scope and amount.
- Alternative evidence or applicable criteria.
- How to prevent repeated abuse by order and entitlement.
- How to handle cases where goods are not returned as promised.

Do not let the customer choose this branch by omitting return fields or changing the reason code.

### 15.4. Adjustments, compensation, and replacements

A price adjustment, compensation, or points restoration may differ from refunding returned item money. Classify obligations so entitlements are not double-granted for the same incident outside policy.

If staff have already granted a replacement, an additional refund request must still be evaluated under company policy. Do not assume all forms are mutually exclusive, nor assume all are stackable. Explicit linked data and clear decisions are required.

## 16. Walkthrough of a refund race

Suppose:

```text
Capture C1 collected: 1,000,000
Succeeded refunds: 200,000
No other reservations
Remaining available to reserve: 800,000
```

Two requests R1 and R2, each for 500,000, are submitted for approval concurrently. Suppose both have separate valid business scopes, yet share budget C1.

### Step 1: R1 wins the reservation

```text
P increases from 0 to 500,000
R1 -> APPROVED
write audit and outbox
commit
```

### Step 2: R2 re-evaluates protected data

```text
Remaining available to reserve:
    1,000,000 - 200,000 - 500,000 = 300,000

R2 needs 500,000:
    insufficient budget
```

R2 must not create a payout outbox entry. If product rules allow proposing a different amount, that must be new content accepted by an authorized actor; the system does not silently lower the proposed amount and treat it as the same decision.

### Step 3: R1 times out at provider

```text
R1 -> OUTCOME_UNKNOWN
P stays = 500,000
```

R2 still cannot take another 500,000. Timeout does not release the source.

### Step 4: R1 reconciles as succeeded

```text
P decreases from 500,000 to 0
F increases from 200,000 to 700,000
R1 -> SUCCEEDED
```

Remaining budget is 300,000. Replayed success webhooks do not increase F further.

If instead of succeeding, the authoritative source confirms R1 failed finally and can no longer be executed, the system releases the reservation per protocol. A new request is then evaluated against the new budget; do not use an old ALLOW result as an indefinite permit.

## 17. Audit and reconciliation supporting eligibility checks

An approval decision should have sufficient evidence to explain:

```text
refundRequestId, commandId, tenantId
orderId, captureId
actorId and applied permission scope
reasonCode
requestVersion, businessRevision, policyVersion
amountMinor, currency
line-item/entitlement allocations
payment, return, and approval evidence
reservation reference
original destination reference
acceptedAt, correlationId
```

Do not log full account numbers, tokens, or sensitive payment data just to create a sense of "complete audit." Use controlled references to appropriate evidence.

Rejections due to insufficient permissions, exceeded ceilings, or entitlement reuse must be recorded by a mechanism that is not lost upon business rollback. Internal details are viewable only by authorized personnel.

Useful reconciliations:

- Total reservations match refunds still holding budget.
- Succeeded refunds have corresponding evidence and ledger entries.
- Amount, currency, and capture of provider results match the approved command.
- No reservation was released while a worker could still send that operation.
- No manual refund at the provider is missing from decision data sources.
- No entitlement was consumed beyond line-item limits.

If a success event arrives contradicting a prior `FAILED_FINAL` conclusion, do not blindly apply another decrement to P. Record the evidence, block at-risk scopes, and reconcile the financial reality along with why the wrong conclusion occurred.

Signals to monitor include repeated budget-exceeding attempts, multiple small requests just below approval thresholds, attempts to change refund destination, long-lived `OUTCOME_UNKNOWN` operations, and discrepancies between payment sources and the local ledger.

## 18. Logic attack test matrix

Tests must observe post-commit state, balances, entitlements, audit, and outbox. Checking only HTTP status can miss cases where the API returns an error yet still creates a refund operation.

| Scenario | Test approach | Required outcome |
| --- | --- | --- |
| Wrong order owner | Customer B requests refund for Customer A's order | Rejected; no unauthorized data leaked |
| Wrong tenant | Tenant A staff operates on Tenant B request | Cannot access or alter source of funds |
| Swapped capture | Valid order with capture from another order | Rejected by object-relationship check |
| Changed destination | Add destination account to payload | Original destination unchanged; no out-of-process transfer |
| Spoofed approver | Pass `approvedBy` or higher role | Server does not use those values as authority |
| Uncaptured payment | Request refund on uncaptured authorization | Not processed as refunding collected funds |
| Modified price | Request refund at listed price instead of discounted price | Amount calculated/capped by finalized transaction |
| Wrong currency | Change currency to inflate value | Rejected or non-contract field ignored; source transaction unchanged |
| Invalid amount | Send negative, 0, oversized, or wrong unit | No budget reserved and no operation created |
| Repeated rounding | Send multiple small refunds at allocation boundaries | Total does not exceed permitted value |
| Unacknowledged return | Mark only that customer shipped item | Not treated as receiving evidence if policy requires warehouse confirmation |
| Reused evidence | Two requests using the same returned items | Entitlement prevents exceeding scope |
| Post-approval edit | Change amount, capture, or line items | Blocked or requires re-evaluation/re-approval |
| Backdating | Send timestamp inside window when actually expired | Decision uses server time and applicable policy |
| Approval threshold evasion | Split large obligation into many small requests | Policy's cumulative scope applied correctly |
| Balance race | Two requests with different keys sharing budget | Total reservation does not exceed remaining permitted source |
| Ignored reserved amount | Request additional refund while another is processing | P is counted in the limit |
| Retry same key | Resend after client timeout | Finds same request/result; reserves no additional funds |
| Key content mismatch | Same key with different line items or amount | Rejected due to different fingerprint |
| Key rotation for duplicate | Create new command for already-reserved scope | State machine and entitlement prevent duplicate refund |
| Provider timeout | Provider may have processed but response lost | Keep reservation; reconcile same operation |
| Duplicate webhook | Replay same event or same success under different ID | Does not increase F or decrease P a second time |
| Spoofed source | Callback with invalid signature/account/capture | Completion not recognized |
| Audit/outbox write failure | Inject failure before approval commit | Budget, entitlement, and state roll back together |
| Post-commit error | Response lost after acceptance | Retry finds old result, creates no new command |
| Out-of-band refund | Add refund directly at provider | Reconciled; old source does not over-issue under false assumptions |
| Cancellation and manual refund | Two flows create obligations for same event | Linked or capped to prevent duplicate refund |
| Premature release | Attempt to drop reservation while worker may be sending | Blocked until safe conclusion |

### 18.1. Coordinated concurrency tests

Create real races using two independent transactions:

```text
approve refund A vs approve refund B
approve vs add hold
approve vs modify return evidence
confirm success vs redeliver same result
release reservation vs start sending operation
```

Use a barrier or synchronization mechanism to control contention timing, rather than inserting sleep and hoping a race occurs.

For data in the normal model, verify:

```text
F >= 0
P >= 0
E >= 0
F + P + E <= C
```

Also verify line-item and entitlement ceilings, not just capture ceilings.

External facts that do not fit the model must enter the designed detection/reconciliation flow. Do not write tests that force anomalous events to be ignored just so the equation always holds.

### 18.2. Fault-injection tests

Deliberately inject faults:

```text
after reserving budget
after reserving first entitlement
after writing APPROVED
before writing outbox
before commit
after commit but before response
after provider processes but before recording outcome
```

Core expectations:

- Pre-commit failures leave no partially accepted obligation.
- Post-commit failures do not cause retries to create additional refund commands.
- No provider operation originates from a rolled-back transaction.
- Unknown external effects do not allow budget reuse.
- Success is recorded only once per operation.

Transaction and concurrency tests require an environment matching the target database's behavior. Mock repositories do not prove the effectiveness of locks, unique constraints, or conditional updates.

## 19. Self-assessment questions

1. Who is allowed to request and who is allowed to approve a refund on this exact order?
2. Does the capture actually belong to the order and tenant being processed?
3. From which snapshot is the amount calculated, and have discounts and related components been allocated?
4. By what mechanism does the system enforce capture ceilings and line-item entitlements?
5. Do refunds that are sending, processing, or outcome-unknown still hold budget?
6. Which anchor and authoritative timestamp source does the deadline policy rely on?
7. Does approval remain valid if the amount or scope changes?
8. Can splitting requests bypass approval thresholds?
9. Can a timeout cause a new operation to be created and reuse reserved funds?
10. When the provider and local data conflict, who owns reconciliation and blocking further processing?

Secure refund eligibility requires binding object-level permissions, source-of-funds evidence, and policy to an atomic budget-reservation step. Once a command is accepted, stable identifiers, state machines, and reconciliation must continue protecting those funds until the outcome is determined.
