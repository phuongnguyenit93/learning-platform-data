# Economic abuse scenario

## 1. Objective and context

In the **Abuse Cases** chapter, an economic abuse scenario describes how application features are used to obtain benefits or incur costs exceeding business policy. Individual requests may be well-formed, the caller may be authenticated, and the target object may belong to them; the violation lies in the outcome of the operation sequence.

Exploited benefits are not limited to cash. They can be discount codes, reward points, promotional balances, licenses, merchandise, free usage quotas, or costs the system must pay to third parties.

After this lesson, you will be able to:

- Write an abuse scenario with specific assets, subjects, preconditions, action sequences, and erroneous outcomes.
- Trace value flows across ordering, discounts, payments, refunds, and rewards.
- Express invariants that prevent extra benefits from being created outside policy.
- Bind controls to trusted data, state machines, object-level authorization, transactions, and idempotency.
- Identify observations and tests to prove there is no value leakage.

Examples use integer VND amounts and omit taxes, shipping fees, chargebacks, and multiple payment methods. The illustrative policy is stated explicitly for security design; it is not a universal refund rule for all products.

## 2. Identify value before looking at endpoints

A list of APIs does not yet show where money or entitlements can be created artificially. Start by asking: **what does the system grant, when does it grant it, what basis authorizes the grant, and when a transaction is reversed, where does that value go?**

| Asset or cost | Point of origin | What to protect |
| --- | --- | --- |
| Collected money | Verified payment | Do not refund beyond permitted budget |
| Discounts | Promotional campaign acceptance | Do not convert promotions into out-of-policy cash refunds |
| Reward points | Qualifying event | Do not reward lost eligibility or replayed events |
| Delivery entitlement | Order meets fulfillment conditions | Do not ship beyond purchased quantity or after revocation |
| Free trials/uses | Registration or activation | Do not re-issue the same entitlement per business identity |
| External SMS/API costs | Calling billable services | Do not generate unbounded jobs or spending |

OWASP API6:2023 describes the risk when a sensitive business flow is used excessively and harms the business, even without a traditional technical bug. What counts as abuse must be tied to product policy. [Source: OWASP Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

### 2.1. Distinguish legitimate benefits from policy flaws

A customer using a published promotion or requesting a valid return is not inherently committing fraud. You must identify the exact rule violated: refunding more than allowed, rewarding multiple times for the same condition, or transferring value to an unauthorized destination.

If an outcome causes a loss yet strictly conforms to the chosen policy, the program design may need to change. Do not label behavior as an attack merely because customers optimize their benefits. A useful abuse scenario must pinpoint the flawed assumption or condition that should have been enforced.

### 2.2. Do not arbitrarily sum different types of value

Cash, points, and merchandise must be tracked in their own units. One point does not inherently equal one VND; list price does not automatically equal the actual cost of goods.

When assessing impact, keep at least over-paid cash, wrongly issued points/entitlements, and incurred external costs separate. Only convert units when an explicit valuation assumption exists, avoiding double-counting the same loss.

## 3. Primary scenario: refunding at list price after a discount

### 3.1. Assumed valid flow

An order has two items, one unit each:

| Line | Pre-discount price | Allocated discount | Allocated paid amount |
| --- | --- | --- | --- |
| A | 100,000 VND | 25,000 VND | 75,000 VND |
| B | 100,000 VND | 25,000 VND | 75,000 VND |
| Total | 200,000 VND | 50,000 VND | 150,000 VND |

The example policy allocates the 50,000 VND discount evenly across the two equal-priced lines. When an approved return occurs for one line, the maximum refund for that line is the unrefunded portion of its allocated paid amount. If both are returned, total refund is 150,000 VND.

Additionally, the order is expected to earn 20 reward points. Points only become usable after the order reaches a defined reward-eligibility condition; an order returned in full before that point must not yield 20 available points.

### 3.2. Behavior and flaws leading to leakage

In the illustrative environment, the sequence to test is:

1. Customer creates an order for A and B, applies the promotion, and pays 150,000 VND.
2. The system stores the list prices but does not store the paid-amount allocation basis per line.
3. Customer requests returns for the items through the workflow and the return requests are approved.
4. The refund processor takes the 100,000 VND list price for each line instead of the refundable paid amount.
5. Without an aggregate cap, the system can refund 200,000 VND despite collecting only 150,000 VND.
6. If a decoupled rewards processor does not recognize that eligibility was lost, 20 points can also be unlocked for use outside policy.

The cash discrepancy in the full-return case is:

```text
collected amount   = 150,000 VND
erroneous refund   = 200,000 VND
over-disbursed     =  50,000 VND
```

Do not add the 50,000 VND discount again as a second over-disbursement: it is already the cause of the gap between list price and actual amount collected. Twenty erroneous reward points are a separate type of value, not converted to cash in this example.

This bug can appear even under sequential processing, without concurrent requests. Concurrency or retries are simply additional ways that can worsen leakage if controls are missing.

### 3.3. Recording the scenario as a verifiable description

| Attribute | Illustrative content |
| --- | --- |
| ID | `ECON-REFUND-001` |
| Asset | Refund budget of the original payment and reward entitlement |
| Actor | Authenticated customer operating on an order within their scope |
| Preconditions | Order has a promotion; payment capture is verified; return qualifies |
| Weakness | Refunding by pre-discount price; missing total or line-level budget; rewards detached from source lifecycle |
| Prohibited outcome | Refund exceeding permitted portion or available points when reward eligibility no longer holds |
| Observations | Collected amount, allocation snapshot, refund intent, external outcome, and reward ledger |
| Prevention criteria | Returning both lines refunds only 150,000 VND; no available points from an ineligible order |

This description can be turned into requirements and tests. Saying "prevent coupon fraud" fails to specify what must be proved.

## 4. Invariants and sources of truth

### 4.1. Protect budgets per payment and per line

Within the scope of a single VND payment in the example:

```text
confirmedRefundVnd + reservedRefundVnd <= capturedVnd

For each line:
  confirmedLineRefundVnd + reservedLineRefundVnd
      <= refundablePaidAllocationVnd
```

`reserved` is the portion already earmarked for refund intents that do not yet have a final outcome. Omitting the reserved portion lets two intents consume the same budget simultaneously.

The payment-level limit prevents total refunds from exceeding actual collected funds. The line-level limit and return-decision binding also prevent using multiple return claims to repeatedly refund the same entitlement, even when the order still has remaining budget on other lines.

### 4.2. Preserve snapshots of accepted prices and allocations

The server must store or deterministically reconstruct accepted values: prices, quantities, promotions, paid portions, and policy version. Do not take refund amounts directly from the client or current catalog pricing.

For prices and ratios that do not divide evenly, rounding and remainder-allocation rules are needed so line totals match the order total. Proportional allocation is one design choice, not a universal rule. Campaigns with minimum spend thresholds or partial-return rules require dedicated policies with sufficient stored data.

OWASP Business Logic Security emphasizes computing sensitive values from server-side sources and protecting invariants against action ordering, replays, and concurrency. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

### 4.3. Separate refundable money sources from promotions and points

If payment combines deposited cash, gift cards, points, and promotional credits, model value sources and the refund policy for each source. Do not merge them into one figure and allow refunding the entire sum as cash.

A cash-purchased source may carry different obligations from a free promotional credit. Product policy must state how refunds, limits, and bases work; a field named `credit` does not answer that by itself.

### 4.4. Object-level authorization remains mandatory

Customers may only submit requests on orders and returns within their own scope. Staff must hold appropriate processing capabilities and monetary limits; if independent approval is required, self-approval must be prohibited.

Blocking over-budget refunds is insufficient if a caller can spend someone else's budget or redirect the refund destination. Refund destinations must be derived from trusted payment and policy records, not from a self-declared account in the request.

## 5. Java example: refund budget model

The following value type enforces only budget arithmetic. It does not implement authorization, return checks, payment sources, or cross-process synchronization.

```java
public record RefundBudget(
        long capturedVnd,
        long confirmedVnd,
        long reservedVnd) {

    public RefundBudget {
        if (capturedVnd < 0 || confirmedVnd < 0 || reservedVnd < 0
                || confirmedVnd > capturedVnd
                || reservedVnd > capturedVnd - confirmedVnd) {
            throw new IllegalArgumentException("INVALID_REFUND_BUDGET");
        }
    }

    public long remainingVnd() {
        return capturedVnd - confirmedVnd - reservedVnd;
    }

    public RefundBudget reserve(long amountVnd) {
        if (amountVnd <= 0 || amountVnd > remainingVnd()) {
            throw new IllegalArgumentException("REFUND_BUDGET_EXCEEDED");
        }

        return new RefundBudget(
                capturedVnd,
                confirmedVnd,
                Math.addExact(reservedVnd, amountVnd));
    }
}
```

With `new RefundBudget(150_000, 0, 0)`, reserving 75,000 VND twice is valid. Afterward, no budget remains to reserve more. A command to reserve 100,000 VND after 75,000 VND has already been reserved must be rejected.

Input amounts must come from server-calculated and verified refund decisions. Do not use `double` for monetary calculations in this model. When multiple currencies exist, carry the currency and unit rules rather than implicitly adding values of different units.

An in-memory Java object only validates the copy it holds. Two processes can both observe 150,000 VND remaining and each reserve 100,000 VND if the persistence layer does not protect against concurrency.

## 6. Enforcing controls in transactions and state machines

### 6.1. Reserve funds before emitting external side effects

A conceptual flow for an approved refund proposal:

```text
BEGIN TRANSACTION
  1. Load the exact order, payment, and return decision within the tenant.
  2. Verify actor permissions, state, content, and decision version.
  3. Recognize identical intent or reject an already-consumed decision.
  4. Atomically reserve payment budget and line budget.
  5. Create refund intent, source allocation, and outbox entry.
COMMIT
```

Consistent locking order or versioning strategy across write paths is required. If payment budget reservation succeeds but line budget reservation fails, roll back the entire operation; never leave funds reserved without a corresponding intent.

Example budget update fragment:

```sql
UPDATE refund_budget
SET reserved_vnd = reserved_vnd + :approved_amount_vnd,
    row_version = row_version + 1
WHERE tenant_id = :trusted_tenant_id
  AND payment_id = :verified_payment_id
  AND :approved_amount_vnd > 0
  AND :approved_amount_vnd <= captured_vnd
                              - confirmed_vnd
                              - reserved_vnd;
```

Monetary columns require non-null, non-negative, and model-balanced constraints. Proceed only if `affectedRows = 1`; otherwise, do not create any refund side effect. This SQL statement does not replace authorization or line-budget checks and must run inside the same transaction as related changes.

### 6.2. Unknown outcomes still occupy budget

A minimal state machine can distinguish intents that are reserved, executing, succeeded, terminally failed, and outcome-unknown.

- Upon verified success: convert the reserved amount into confirmed refunded amount in the same consistent operation.
- Upon verified terminal failure with no possibility of late success: release the reserved portion.
- Upon timeout or lost response: keep an unknown status for lookup/reconciliation, without assuming money did not leave.

A local transaction cannot roll back a refund the provider already executed. Retrying the same intent requires a stable identifier and adherence to the recipient's idempotency/lookup contract.

### 6.3. Prevent duplicates at the right business unit

API idempotency keys identify retried identical commands, scoped to subject, organization, action, and payload. Same key with different payload must be rejected; returning cached results still requires authorization checks.

Additionally, a business key is needed for the approved refund decision. In a model where each decision executes at most once, enforce uniqueness on `(tenant_id, approved_refund_decision_id)`. Changing the HTTP key must not trigger another refund from the same decision.

If two different return claims target the same returned line, line budgets, returned quantities, and allocation history must continue protecting it. A request-level unique key does not automatically detect two differently keyed requests consuming the same entitlement.

## 7. Rewards must follow the lifecycle of their source condition

### 7.1. Distinguish pending, eligible, and redeemed

Example reward-point lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> AVAILABLE: Meets eligibility under policy
    PENDING --> CANCELLED: Source condition lost before unlock
    AVAILABLE --> REDEEMED: Redeemed with valid permission and balance
    AVAILABLE --> REVOKED: Unused portion revoked under policy
```

For an order fully returned before points qualify, `PENDING` must be cancelled or prevented from transitioning to `AVAILABLE`. Unlock jobs must verify the appropriate source state, rather than merely checking whether a time period has elapsed.

Cancellation and unlocking can race. Decisions must use consistent-version data or proper synchronization; emitting two unordered events and hoping the cancel event arrives first does not protect the rule.

### 7.2. Spent points cannot be handled like unused points

If points have already been redeemed for benefits elsewhere, simply decrementing `availablePoints` can produce negative balances or mask already-realized effects. Dedicated modeling is needed for adjustments, recoverable clawbacks, or balances requiring policy-driven handling.

Delaying point unlock until stable conditions are met reduces risk, yet does not prove late reversal events are impossible. Loss caps and reconciliation paths are needed for late cases.

### 7.3. Grant rewards once per genuine condition

A reward entitlement must link to the campaign, beneficiary, and source condition. Two different event IDs reporting the same qualifying order must not grant two rewards.

In referral programs, "a new email" is not automatically a qualifying new customer. Policy is needed on subjects, qualifying transactions, program limits, and appropriate risk signals. No single signal such as IP or device conclusively proves two accounts belong to the same person.

Simultaneously, measure false positives; many legitimate customers share networks or devices. Anti-abuse measures should not simply replace economic abuse with blocking legitimate groups' entitlements.

## 8. Expanding scenarios while keeping test goals sharp

| Variant | Potentially erroneous economic outcome | Invariant or control to define |
| --- | --- | --- |
| Stacking incompatible promotions | Total discount exceeds policy | Combination rules, discount caps, and campaign versions |
| Cancel and recreate to earn rewards | One condition produces multiple benefits | Reward entitlement identity and source history |
| Refunding points as cash outside policy | Invalid value-type conversion | Source allocation and permitted refund routes |
| Concurrent use of the same voucher | Exceeds usage count or budget | Atomic claim, business lock, and total quota |
| Splitting requests below thresholds | Each part passes while total exceeds | Aggregate scope by order/subject/period defined |
| Repeatedly calling features with external cost | Business pays unbounded expenses | Limits on job count, frequency, total spend, and purpose |
| Modifying price or beneficiary from client | Transfers value to wrong content or recipient | Server data sources and object-level authorization |

No single measure solves all variants. Rate limits slow speed, yet one excessive refund is still wrong. Format checks block invalid numbers, yet do not prove refunds match paid amounts. Adding an extra UI step does not protect APIs that bypass that step.

When prioritizing remediation, consider potential value loss, repeatability, detection difficulty, reversibility, and the time window before reconciliation. Estimates should carry explicit assumptions and units rather than an unexplained score.

## 9. Observe actual value, not just request counts

To investigate the primary scenario, you must correlate:

```text
tenant, actor, order, and order lines
price/allocation snapshot along with policy version
verified payment and actual captured amount
approved return/refund decision
refund intent, reserved budget portion, and external outcome
point grant source, point state, and related adjustments
operationId, correlationId, timestamps, and reason codes
```

Do not log tokens, payment secrets, or personal data beyond necessity. Evidence of committed changes must be persisted consistently with those changes; logs of rejected attempts must not be reported as successful refunds.

Useful indicators include discrepancies between refunds and budgets, multiple claims consuming one line, points remaining available after lost eligibility, grant counts per entitlement, and external costs per feature.

A high return or refund rate does not by itself prove abuse. Compare against policy, product category, operational incidents, and real data. Valid sequences must continue to be served even when they resemble a risk signal.

Reconciliation must account for both confirmed and outcome-unknown amounts. Excluding pending intents from reports can make budgets appear to have remaining room while funds have already been processed externally.

## 10. Testing scenarios by economic outcomes

| Situation | Outcome that must be observed in the model |
| --- | --- |
| Return only A of illustrative order | Refund at most 75,000 VND per snapshot, not 100,000 VND list price |
| Return both A and B | Total refund 150,000 VND; no 50,000 VND over-disbursement |
| Change return order of A/B | Totals and refund sources still match chosen policy |
| Current catalog price or promo config changed | Do not recalculate using new data and corrupt old entitlement |
| Allocation has rounding remainder | Allocated sum matches paid total; no extra currency units created across partial refunds |
| Create multiple claims targeting same line | No duplicate refund of same funds/entitlement despite different claim IDs |
| Two intents contend for last budget portion | Only valid portion reserved; confirmed plus reserved never exceeds |
| Resubmit same decision with new HTTP key | No new business execution created |
| Provider processed but response lost | Do not release reserved funds for another intent to reuse |
| Order fully returned before point unlock | No 20 available points from lost condition |
| Point unlock races with source-condition cancellation | Final state obeys policy; does not rely on lucky event ordering |
| Replay qualifying event | No second reward issued |
| Swap order, tenant, or refund destination out of scope | Blocked and produces no side effect |
| Client sends negative amount, wrong unit, or oversized number | Rejected before ledger write and external call |

Unit tests suit allocation arithmetic, budget checks, and condition tables. Database integration tests must verify transactions, locks, and constraints using independent transactions. Mocking a repository that always succeeds does not prove aggregate limits hold under contention.

Flow tests must simulate both refund and reward services, duplicate events, lost responses, and restarts. Test oracles must check balances, ledgers, entitlements, and external side-effect counts; a correct HTTP response is insufficient if the system disbursed extra money.

A property worth testing is: for any valid return sequence in the model, total confirmed plus reserved refunds never exceeds collected funds; replaying a decision never increases total granted value. These cases are learning specifications, not test results from a specific implementation.

## 11. Responding when leakage is detected

First, restrict the path generating erroneous value at the right scope: campaign version, refund type, reward source, or affected operation group. Keep legitimate requests operating using known controls rather than shutting down the entire feature without assessing impact.

Preserve source records, intents, outcomes, and policies active at the time of occurrence. Reconcile per order or decision to distinguish funds already disbursed, funds currently reserved, unused points, and already-redeemed entitlements.

Do not arbitrarily edit balance totals to make reports look balanced. Adjustments, clawbacks, or compensations require separate authority, reasons, evidence, and appropriate workflows. Do not treat a valid promotional reward or policy-compliant refund as something to claw back merely because it was grouped into a risk signal.

If the business wants to provide extra goodwill beyond the original transaction's refund, model it as a separate decision type with its own budget source and permissions. Do not remove refund caps and reuse the same operation name to mask different kinds of payouts.

After fixing controls, add tests at the exact broken invariant and re-measure issued value, not just blocked request counts.

## 12. Template for writing an economic abuse scenario

```text
Asset and unit:
  Which money, points, goods, entitlements, or costs can be wrongly created/spent?

Actor and preconditions:
  What legitimate permissions do they have? Which states or features are needed?

Normal flow:
  Under which policy is value granted and reclaimed?

Abuse sequence:
  Which operations are combined, repeated, or reordered?

Flawed assumption:
  Where does the system misplace trust in data, drop a condition, or decouple decisions?

Prohibited outcome:
  How is over-disbursement or extra entitlement concretely measured?

Invariants and enforcement points:
  What are the actor, object, state, and budget conditions?
  Which parts do transactions, business locks, and idempotency protect?

Observation and testing:
  Which data proves presence/absence of leakage?
  How are happy path, retries, contention, and mid-flight failures tested?
```

An economic abuse scenario is valuable when it pinpoints **the value source, grant conditions, reversal handling, and limits that must not be exceeded**. From there, engineering teams can turn seemingly ordinary operation sequences into protective requirements and tests measured against business outcomes.
