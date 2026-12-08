# Partial refund policy: partial refunds by entitlement and actual collected amount

## 1. A partial refund is a policy, not just an amount

A **partial refund** returns part of the funds from a captured transaction, while the remainder stays tied to retained goods, services, or obligations. A partial refund policy defines who may request, which cases are eligible, which components are refundable, and how cumulative refunds are bounded.

In the Refund Rules chapter, this is a critical point of business logic security. An endpoint that takes `orderId` and `amount` and calls the payment provider can be abused to refund more than was captured, refund the same item multiple times, bypass approval, or turn promotional discounts into cash.

For example, an order contains three items, yet the customer returns only one. The refund amount does not necessarily equal the item's current listed price: the original order may have used coupons, included taxes, shipping fees, and multiple payment instruments. Furthermore, another refund may already be processing without a final outcome.

The goal of this lesson is to design a partial refund policy with clear business invariants connected to state machines, object-level permissions, transactions, idempotency, and testing logic attack scenarios.

### Distinguishing related operations

| Operation | Meaning | Must not be inferred as |
|---|---|---|
| Return request | Request to return goods or handle an item | Money has been refunded |
| Refund assessment | Evaluating eligibility and refundable amount | Provider has agreed to pay out |
| Refund approval | Person or policy authorized to permit the refund | Refund transaction has succeeded |
| Refund operation | Operation returning part of the funds from the source transaction | A new payout to an arbitrary recipient |
| Credit or compensation | Store credit, promotion, or compensation under a separate policy | Always a refund of collected money |

Not every refund requires the customer to return goods, such as service adjustments or price differences accepted per policy. However, waiving return must be a grounded business decision, not a `returnNotRequired` flag sent by the client to skip conditions.

## 2. Invariants to preserve across multiple scopes

### 2.1. Object scope and entitlement conditions

- The refund belongs to the right tenant, order, and source transaction the caller is authorized to operate on.
- Items, quantities, and reasons are evaluated from server data; permission to request does not equate to permission to approve or execute a refund.
- An entitlement portion cannot be reused across multiple cases to receive duplicate refunds.
- Return, acceptance, service-cancellation, or exception conditions are checked by request type and applicable policy version.
- Approved amount, receiving method, and scope must match the execution decision; content changes require re-evaluating permissions and approval.

### 2.2. Funds and source transaction scope

In a simple model—one succeeded capture, one currency, and no other adjustments:

```text
C = verified captured funds
R = total succeeded refund amount
P = total amount reserved for refunds without a final outcome

remainingCapacity = C − R − P

Condition to grant a new refund A:
    A > 0
    A <= remainingCapacity
```

Do not compute only `C − R`. Items accepted for processing or with unknown outcomes also occupy refund capacity, because they may already have caused or will cause funds to leave the source transaction.

This is the system's admission condition for new grants, not a reason to refuse recording external financial facts. If a refund from the provider's admin portal or another adjustment causes actual figures to diverge, record the transaction, block further issuance as needed, and reconcile.

### 2.3. Individual order component scope

Total remaining refundable funds are insufficient to prove a specific request valid. An order with 500,000 VND of remaining capacity still does not allow a second refund for the same item already processed.

Simultaneously control:

- Monetary budget per capture or payment source.
- Entitlements per line item, unit, or refunded service portion.
- Tax, fee, and shipping portions already refunded or reserved.
- Cumulative limits and approvals per case, order, or policy scope.

Addition and subtraction must use exact monetary representations in the same currency and unit; never use `double` to decide refund amounts. Constrain value domains and detect arithmetic overflow.

## 3. Calculation sources: original transaction and versioned policy

A trustworthy refund quote must rely on authoritative data:

| Data source | Content used | Risk if taken from wrong source |
|---|---|---|
| Accepted price snapshot | Unit price, quantity, discount, tax, fees, and currency | Refunding at new catalog price instead of purchased amount |
| Verified capture | Actual collected amount and refundable source transaction | Refunding amounts only authorized or never collected |
| Original allocation | Allocation of coupons, taxes, and payments across entitlement units | Refunding more than actually paid or turning promotions into cash |
| Return/service case | Eligible goods/services and verified evidence | Reusing the same return event for multiple refunds |
| Refund ledger/reservations | Refunded, reserved, and unknown-outcome amounts | Over-allocating budget across concurrent requests |
| Policy version and approval decision | Calculation rules, refundable components, handling authority | Changing policy or amount after approval |

Policy must specify which version applies: terms tied to the original transaction, current approved handling rules, or a grounded exception. Do not automatically run the newest rule set and treat it as the entitlement of an old transaction.

Store a refund quote or calculation snapshot containing the requested portion, calculation components, valid deductions, total refundable, input versions, and policy. Upon execution, verify the quote still matches; if entitlements or capacity changed, re-evaluate instead of arbitrarily using a stale figure.

## 4. Example: calculating refund for one item from a discounted and taxed order

Suppose an order uses VND with three units of the same product. Prices exclude tax; the 8% tax rate below is hypothetical data to illustrate the calculation. The example policy refunds the item portion and corresponding tax, while shipping fees are non-refundable in the case under consideration.

| Original order component | Amount |
|---|---:|
| Three items, 100,000 VND each | 300,000 VND |
| Discount allocated to line item | 30,000 VND |
| Post-discount price | 270,000 VND |
| Illustrative 8% tax on post-discount price | 21,600 VND |
| Shipping fee | 15,000 VND |
| Total captured | 306,600 VND |

Original allocation per unit in the example:

```text
Pre-discount price:        100,000
Allocated discount:         10,000
Actual item price paid:     90,000
Allocated tax:               7,200
Refundable portion:         97,200 VND
```

The customer returns one eligible unit, so the calculated refund is 97,200 VND. Refunding 108,000 VND based on pre-discount price plus tax would return more than that unit's actual paid share.

After the first refund succeeds, the remaining amount in the transaction is 209,400 VND, comprising two purchased units and the shipping fee. If the remaining two units are later refunded under the same policy, total item and tax refunded is 291,600 VND; the 15,000 VND shipping fee remains retained in this example.

Do not infer that all policies exclude shipping refunds. The requirement to preserve is that results must be explainable from original components and applicable rules, rather than subtracting or adding fees via an unspecified default.

## 5. Allocating discounts, taxes, shipping, and deductions

### 5.1. Discounts must follow actual paid shares

Order-level coupons must be allocated down to refundable entitlement units using deterministic rules. If reliable allocations are not stored or reproducible, users could selectively refund the most favorable items to receive back more money than they spent on them.

Separate example, without tax and fees: three units each priced at 100,000 VND share a total discount of 10,000 VND. The discount can be allocated as 3,334, 3,333, and 3,333 VND by a fixed rule. The corresponding actual paid portions are 96,666, 96,667, and 96,667 VND, totaling exactly 290,000 VND.

If every refund independently rounds the actual paid share to 96,667 VND, three refunds would over-refund by 1 VND. Store per-unit allocations or a deterministic remainder mechanism, along with which unit is consumed, so multiple refunds still match the original total.

Do not assume coupons are always refunded as cash. A discount code is not collected money; reissuing coupons or points is a separate business operation and also requires duplicate prevention.

### 5.2. Post-refund promotional conditions must be predefined

A campaign may impose conditions on cart total or item bundles. If a partial refund alters promotional conditions, the system must apply the policy defined for the transaction, display the calculation clearly, and keep the policy version basis.

Do not recompute retained items at current catalog prices to take the difference and deduct it from the refund. If a promotion-adjustment mechanism exists, it must be a calculation component with clear rules, never used to charge arbitrary fees or let clients pick a favorable allocation post-purchase.

### 5.3. Tax must not be recomputed arbitrarily

Compute refundable tax from data and rules applied to the transaction, at the appropriate calculation level such as unit, line, or document. Tax-inclusive and tax-exclusive pricing require different breakdowns.

Do not multiply the current unit price by a new tax rate and treat that as tax on previously purchased goods. Total tax refunded across multiple refunds must also match the eligible portion of the original transaction, including handling rounding remainders.

### 5.4. Shipping and other fees have separate budgets

Policy may distinguish partial returns due to customer change of mind, missing items, delivery errors, or unfulfilled services. Certain fee components may be refundable only under specific conditions.

If shipping is refundable only once when an overall condition is met, maintain a separate claim or allocation for that fee. Do not allow every item-level refund request to reclaim the entire shipping fee.

Fees charged to the merchant by the payment provider do not automatically become deductible from the customer. If business rules impose deductions or processing fees, they require clear policy grounds, execution authority, and formulas. Amounts needing extra collection or compensation exceeding original funds must have separate business operation types, not negative refunds or exceeding source limits.

## 6. Reserving budget for in-progress and unknown-outcome refunds

Suppose a capture collected 1,000,000 VND:

```text
Succeeded refunds R:          300,000
Reserved for processing P:    200,000
Remaining new capacity:       500,000 VND
```

If two concurrent requests both read 500,000 VND and each requests 400,000 VND, checking each request with `amount <= remaining` outside a transaction will let both pass. Total refunded and reserved funds will exceed captured funds.

Grant reservations via atomic operations, such as locking the capture balance before checking and reserving, or conditional updates by version and balance. Item/unit entitlements must be reserved correspondingly so two requests do not claim the same item portion.

Reservations may follow a lifecycle:

```text
HELD → SETTLED: source confirms refund succeeded
HELD → RELEASED: confirmed operation can no longer refund
```

When amount A succeeds, move A from reserved to refunded within the same local transaction. Do not both keep the reservation intact and add succeeded amount, reducing capacity twice. When final failure is verified, release the exact reserved portion via an idempotent operation.

Timeout is insufficient to release a reservation. The provider may have already refunded while the response was lost. Exhausted retry budgets or UI timeouts likewise do not prove the item will not be executed.

If an unsent item must be cancelled, ensure workers can no longer dispatch that operation after the reservation is released. If already sent or uncertain whether dispatch succeeded, reconcile or cancel under the source contract before considering the budget safe to reuse.

## 7. State machine and approvals bound to refund content

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ASSESSED: Evaluate conditions and calculate amount
    ASSESSED --> APPROVAL_PENDING: Needs approval
    ASSESSED --> APPROVED_RESERVED: Auto-approved per policy and reserve budget
    APPROVAL_PENDING --> APPROVED_RESERVED: Valid approval and reserve budget
    APPROVAL_PENDING --> REJECTED: Not accepted
    APPROVED_RESERVED --> SUBMITTING: Dispatch fixed operation
    SUBMITTING --> PROCESSING: Source processing
    SUBMITTING --> UNKNOWN: Dispatch outcome unclear
    SUBMITTING --> SUCCEEDED: Verified completion succeeded
    SUBMITTING --> FAILED_FINAL: Verified final failure
    PROCESSING --> SUCCEEDED: Succeeded outcome
    PROCESSING --> FAILED_FINAL: Final failure outcome
    UNKNOWN --> PROCESSING: Reconciliation shows processing
    UNKNOWN --> SUCCEEDED: Reconciliation shows refunded
    UNKNOWN --> FAILED_FINAL: Confirmed impossible to execute
```

The diagram combines execution eligibility approval and budget reservation into `APPROVED_RESERVED`. A system that separates these two states must clarify that permission approval does not guarantee sufficient budget still remains at execution time.

Approval decisions should bind to refund case revision, entitlement list, total amount, source of funds, and calculation/policy version. If amount or content changes afterward, do not continue using an old approval signature for new content.

For the rule that proposers cannot self-approve, verify actual identity and delegation authority, rather than merely comparing two self-declared `requestedBy`/`approvedBy` fields in the request. For approval thresholds, evaluate appropriate cumulative scopes so a large amount cannot be split into multiple small ones to bypass controls.

`SUCCEEDED` means the source confirmed the refund effect per contract, not necessarily that the customer immediately sees funds in every bank interface. Approval, dispatch, and success must have distinct status names and messages.

## 8. Java example: assessing and reserving a refund in a transaction

The following snippet describes business ports; it is not a standalone compilable class. The example uses one capture, one currency, and a local database holding refund balance, case, allocation, reservation, operation, command, and outbox. Do not call the payment provider inside this transaction.

```java
RefundView reserveRefund(RefundCommand command, AuthenticatedActor actor) {
    return transactions.required(() -> {
        var reference = cases.requireScopedReference(
                actor.tenantId(), command.caseId());
        authorization.requireRequestOrExecuteRefund(actor, reference);

        var claim = commands.claimOrRead(
                actor,
                "RESERVE_PARTIAL_REFUND",
                command.idempotencyKey(),
                fingerprints.forRefund(command));

        if (claim.isCompleted()) {
            return views.currentAuthorizedRefund(claim.refundId(), actor);
        }

        var balance = refundBalances.lock(
                actor.tenantId(), reference.captureId());
        var refundCase = cases.lock(reference.caseId());
        var entitlements = allocations.lockOrdered(refundCase.entitlementIds());

        rules.requireCurrentCaseRevision(refundCase, command.caseVersion());
        rules.requireVerifiedEligibility(refundCase);
        authorization.requireCurrentRefundAuthority(actor, refundCase);

        var plan = calculator.fromOriginalTransaction(
                refundCase,
                snapshots.requireOriginal(refundCase.orderId()),
                entitlements,
                policies.resolveFor(refundCase));

        approvals.requireValidForExactPlan(
                actor, refundCase, plan, cumulativeExposure.forCase(refundCase));
        limits.requireCapacity(balance, entitlements, plan);

        var reservation = reservations.create(plan, balance);
        refundBalances.reserveIfVersionMatches(balance, reservation);
        allocations.reserve(entitlements, reservation);
        reservations.insert(reservation);

        var refund = refunds.createWithImmutablePlan(refundCase, plan, reservation);
        var operation = operations.createRefundWithStableKey(
                refund, balance.originalProviderTransaction());

        refunds.insert(refund);
        operations.insert(operation);
        outbox.appendRefundRequested(operation);

        commands.complete(claim, refund.id());
        return views.forReservedRefund(refund);
    });
}
```

Mandatory conditions when implementing this example:

- Every refund-granting path, including jobs and admin tools, must use the same budget and allocation protection mechanisms.
- Locks must have a consistent order; using multiple captures or multiple orders requires extending the locking protocol to avoid deadlocks and missing scope checks.
- Tenant, order, case, and capture relationships must be verified; a reference used to look up data is not by itself proof of access permission.
- `reserveIfVersionMatches` verifies affected row count is exactly one and triggers rollback on conflict or insufficient capacity. Never ignore update results.
- Cumulative approval checks also require concurrency protection; two requests must not both exceed the threshold merely by reading the same stale total.
- Allocation and balance are reserved in the same transaction, rather than locking only one side and leaving the other open to duplicate claims.
- `claimOrRead` uses uniqueness and checks fingerprints. Same key with different intent is rejected; different keys still face budget and entitlement limits.
- Plan, amount, currency, source transaction, and provider key are immutable once the operation is created for dispatch. Failure at any local write step must roll back the entire reservation.

Having reserved budget does not allow bypassing still-valid execution conditions such as risk holds or source status. If new conditions arise before dispatch, apply clear rules for hold/wait/cancel states; do not edit the amount on a finalized operation and still use the old approval.

## 9. Sending refunds, retries, and handling source outcomes

Each refund operation has a stable idempotency key at the provider. Retrying the same operation keeps the same source transaction, amount, currency, and key; do not create a new refund solely due to a timeout.

```text
Commit plan + reservation + operation + outbox
  → worker dispatches with stored provider key
  → response/webhook/query is verified and reconciled
  → outcome applied through a single shared flow
```

When the source confirms success, within the appropriate local boundary:

1. Deduplicate the observation and identify the source refund effect.
2. Verify provider account, capture, operation, amount, and currency.
3. Record monetary record or refund ledger keyed by source effect identifier.
4. Transition reservation from reserved to settled and allocation to refunded, without double-counting.
5. Update refund state, history, and outbox for subsequent effects.

Synchronous responses and webhooks may report on the same refund. Deduplicating by message ID is insufficient if two different messages refer to the same monetary effect. A refund transaction identifier within the appropriate source scope and idempotent application rules are required.

If the outcome is unclear, keep holding the reservation and reconcile. Release only when there are grounds that the operation can no longer refund, not merely because of an HTTP error or exhausted retry attempts. The source's idempotency guarantee window must also be considered before resending an old operation.

Providers may enforce limits on refund counts, minimum amounts, remainders, or transaction refundability under their specific contracts. Adapters must check applicable conditions and save true final outcomes; do not automatically alter the amount to what the source accepts without a new plan/approval.

## 10. Multiple captures, multiple instruments, and store credit

### 10.1. Limits per capture

An order may be collected across multiple captures. Total order refund capacity does not mean any single capture can fund the entire request.

For example, capture C1 collected 400,000 VND and C2 collected 600,000 VND. If C1 has already refunded all 400,000 VND, a new request for 200,000 VND cannot continue attaching to C1 even though the order overall still has funds. The plan must select and reserve corresponding shares on valid sources.

If one business refund splits into multiple source operations, track per-part status. One part succeeding while another is unclear must not report everything refunded, nor release all reservations as if nothing executed.

### 10.2. Do not arbitrarily convert funding sources into cash

An order using a card and a gift card or credit wallet requires a source-allocation policy upon refund. Do not automatically refund the entire item value to the card if part of the transaction was paid with non-withdrawable credit.

Distinguish:

- Discounts/coupons: price portions never collected.
- Used wallet balance or gift card: stored-value sources to be refunded under dedicated policy.
- Funds collected via card/bank transfer: money sources with an original transaction to reconcile.
- Additional granted points or compensation credits: a different business effect from refunding original funds.

The plan total must match per-source portions and not exceed each source's entitlements or budget. Refunding to the original method should follow policy and integration capabilities; if changing destination is required, that is an exception flow with separate beneficiary verification, permissions, and audit, not an arbitrary `bankAccount` field in the refund request.

### 10.3. Do not sum different currencies as same-unit integers

If a transaction involves multiple currencies or conversion, explicitly store obligations and source transactions per currency, along with applicable rules/rates when needed. Do not compute refund capacity by directly adding VND and USD, or using the current exchange rate as if it were the original captured amount.

## 11. Common abuse paths

| Scenario | Business logic flaw | Control point |
|---|---|---|
| Edit `amount` in request | Client decides refundable amount | Server computes plan or verifies adjustment under separate policy and permission |
| Swap orderId/captureId | Refund from another user's or tenant's money | Object-level permissions and order–capture–case relationship checks |
| Refund same unit across multiple cases | Not reserving and consuming entitlement by item portion | Identified claim/allocation with concurrency control |
| Subtract only succeeded refunds | Omitting processing or unknown items | Reservations counted toward remaining new capacity |
| Split to evade approval | Threshold checks only per request | Cumulative evaluation by policy scope, including reserved amounts |
| Edit plan after approval | Approval not bound to execution content | Plan revision/fingerprint and re-approval upon change |
| Refund at listed price | Not subtracting coupons or using new prices | Original transaction snapshot and allocations |
| Refund shipping fee repeatedly | Not treating fee as a separate entitlement portion | Dedicated budget/claim per fee component |
| Redirect to new account | Refund becomes arbitrary cash-out channel | Policy-defined source/destination; exceptions separately verified and authorized |
| Timeout then release | Old refund may still succeed while new one is granted | Keep reservation until well-grounded outcome |
| Use support role to self-refund | View or case-creation permission treated as execution permission | Separate request, approval, dispatch, and exception permissions |

Do not block every request containing a user-proposed amount if the product has a manual amount-adjustment workflow. However, the proposed amount is only an input: the server still verifies reason, budget, authority, beneficiary, and appropriate approval. A valid support case must not become a bypass for all refunds.

## 12. Disputes, out-of-band adjustments, and error correction

A capture may be refunded from the provider's tool, reversed, or enter a dispute. Local refund capacity must reconcile with those effects; do not assume all money changes originate from internal services.

When extending the capacity formula, define non-overlapping deductions and holds. Do not subtract both a held dispute and the finalized deduction of that exact item as two independent lines. Conversely, do not ignore a source restriction merely because the order is still `PAID`.

If an external event makes available balance negative or inconsistent with existing reservations, preserve source reality, stop further issuance per policy, and resolve the conflict. Do not edit the original capture amount or delete succeeded refunds to force the balance table back into a fake invariant.

A succeeded refund must not be "cancelled" by setting local status to `CANCELLED` and refunding again. If an erroneous refund must be handled, use a grounded business operation with separate authority; do not assume money can be recovered from a customer simply by flipping a flag in the database.

Policy changes or calculation bug fixes also require history. Old calculation snapshots must continue explaining why that figure was refunded; subsequent adjustment items reference the prior decision and are evaluated within remaining budget or an appropriate separate compensation type.

## 13. Testing by entitlement, funds, and concurrency

| Scenario | Setup and action | Outcome to prove |
|---|---|---|
| Normal flow | Use example order, refund one eligible item | Plan 97,200 VND, matching breakdown, and accurate source reservation |
| Catalog change | Change product price after purchase | Refund still relies on applied snapshot/policy, not new catalog price |
| Discount and tax | Refund units sequentially with allocations | Total item/tax does not exceed original eligible portion |
| Rounding remainder | Refund three units of 10,000 VND coupon example | Total 290,000 VND, does not gain 1 VND across multiple rounds |
| Shipping fee | Submit multiple cases for same order with once-refundable fee | Entire fee not refunded repeatedly across cases |
| Spoofed request | Modify amount, approvedBy, source transaction, or return-waiver flag | Client data does not decide authority or canonical result |
| Object-level permissions | Swap tenant/order/capture or use read-only account | Cannot create, execute, or read out-of-scope refunds |
| Stale approval | Approve plan then change quantity or amount | Cannot dispatch new operation using approval of old content |
| Refund splitting | Multiple individual requests below threshold on same order/case | Cumulative and concurrency checks prevent bypassing threshold |
| Duplicate item refund | Two cases claiming the same unit allocation | Only one entitlement reserved/consumed, even if order still has money |
| Budget contention | Two 400,000 VND requests competing for 500,000 VND left | Both cannot succeed; no reservation exceeds capacity |
| Pending item | 200,000 VND reserved then request more | New capacity already subtracts reserved amount, not only succeeded |
| Timeout after source refund | Source completed but response lost | Keep reservation, retry/reconcile same operation, no double grant |
| Final failure | Verify operation can no longer refund | Exact money and entitlement released once per policy |
| Worker cancel race | Attempt to release reservation while worker may dispatch | Protocol prevents post-release dispatch or holds for reconciliation when unsafe |
| Duplicate messages | Response, webhook, and retry report same refund | Single ledger effect, reservation settled once |
| Different client keys | Send two keys for same entitlement or capacity | Allocation/balance invariants still prevent duplicate refund |
| Multiple sources | Part already refunded on C1, other source has funds | Does not exceed any single source; plan total matches operations |
| Partial execution | Refund split across two sources, one succeeds, other times out | Per-part status and reservation accurate, no false all-succeeded/failed |
| Gift card/coupon | Order combining cash and promotions | Does not turn uncollected portion into arbitrary cash refund |
| Transaction failure | Inject failure writing operation/outbox after holding balance | Balance, allocation, reservation, and command roll back consistently |
| Out-of-band refund | Ingest refund observation from provider tool | Cash flow recorded, capacity updated/reconciled, wrong extra issuance blocked |

Tests must observe plan, allocation, balance/reservation, source operations, and monetary effects, not just HTTP status codes. For race conditions, use synchronization points so requests enter the check/reserve region together; sequential runs do not test stale-balance-read bugs.

For timeouts, the simulated provider must actually create the refund before dropping the response. For rollbacks, inject failures right after holding funds or entitlements to prove no data is stranded outside the designed transaction.

## 14. Audit and explaining a partial refund

Every refund should link to the order, capture and funding sources, case/return evidence, refunded entitlement portion, calculation snapshot, policy version, requester, approver, reservation, and dispatched operation. Do not put payment secrets or excessive personal data into audit logs.

Monitor indicators such as multiple small refunds near approval thresholds, the same product appearing in multiple cases, long-lived unknown reservations, fees refunded multiple times, unusually rising manual adjustments, and discrepancies between internal ledger and providers.

When reviewing a refund, you must be able to answer: which entitlement the customer held, how the amount was derived from the original transaction, whether that portion was already refunded or reserved, who authorized it, and which source the money actually flowed through. Only when the answers tie to authoritative data and atomic operations will partial refunds avoid becoming a shortcut past business rules.
