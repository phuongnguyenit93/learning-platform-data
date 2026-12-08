# Discount precedence — Discount application precedence

In the **Discounts** chapter, **discount precedence** is the set of rules deciding which promotion is evaluated first, which promotion is selected upon conflict, and which value serves as the basis for the next discount step. If these decisions depend on request order, client-supplied data, or a stale validation check, users can receive off-policy discounts even though every API call is syntactically valid.

Within business logic security, the goal is to protect invariants regarding pricing, promotion entitlements, and usage limits across the entire path from cart to payment. This lesson uses a hypothetical store policy to clarify the design; the priorities, thresholds, and rounding rules in the example are decisions of that policy, not universal rules for every platform.

After this lesson, you should be able to:

- Distinguish eligibility, stackability, application order, and calculation basis.
- Specify a discount policy clearly enough that all sales channels produce the same result.
- Prevent tampering with precedence, reusing quotes, duplicate code application, and bypassing limits via concurrent requests.
- Design pricing decision traces and test scenarios to prove discount decisions.

## 1. Distinguishing decisions often lumped together as "priority"

| Concept | Question to answer | Example |
| --- | --- | --- |
| Eligibility | Can the promotion apply to this subject and transaction? | VIP customers only in the right tenant, order meets threshold, and campaign is active |
| Compatibility | Can two eligible promotions be used together? | Employee code cannot combine with partner code |
| Selection | Among competing options, which criterion selects the winner? | Select the highest-ranked campaign or the option yielding the lowest payable amount |
| Precedence | Which step runs first, and who wins when competing? | Line-level discounts first; within order-level group, smaller priority number wins |
| Calculation basis | On which amount are percentages or thresholds calculated? | Order-level code threshold evaluated on merchandise amount after line-level discounts |
| Rounding and cap | When does rounding occur and what limits apply? | Floor each percentage discount to 1 dong; total merchandise discount capped at 30% |
| Reservation and consumption | When are uses reserved and when are they consumed? | Reserve at order lock, consume upon payment confirmation |

A single priority number does not describe an entire policy. The top-ranked promotion must still pass authorization, validity, eligibility, and conflict checks. Similarly, two individually valid promotions do not automatically imply they can be combined.

Distinguish **submitted codes**, **eligible candidates**, **selected promotions**, and **consumed promotions**. A code appearing in a request does not mean the system granted a discount or deducted a use for that code.

## 2. Why changing order changes amounts

Suppose merchandise amount is 1,000,000 VND. Two stackable promotions exist:

- A: 10% off the remaining amount.
- B: fixed 100,000 VND off.

If A is applied first:

~~~text
1,000,000 - 10% × 1,000,000 = 900,000
900,000 - 100,000           = 800,000 VND
~~~

If B is applied first:

~~~text
1,000,000 - 100,000       = 900,000
900,000 - 10% × 900,000   = 810,000 VND
~~~

The difference is 10,000 VND. If policy specifies B before A, yet the API iterates through the code list sent by the client, a customer can reorder the list to be calculated as A before B.

Some systems specify that both discounts take the original price as their basis. In that case the calculation differs again. Therefore, saying "percentage discount first" is only meaningful when also specifying which price the percentage applies to, whether discounts stack, and where rounding occurs.

Precedence can also alter eligibility itself. For instance, a code requiring remaining merchandise of at least 900,000 VND may be valid before a discount step, yet become invalid after that step. Specify the exact threshold evaluation point rather than checking at whatever point happens to be convenient for each API.

## 3. Specifying a concrete policy

Consider a store using VND. The example calculates only merchandise and shipping fees; taxes are outside this calculation model.

### 3.1. Published policy for the pricing engine

| Item | Rule in example |
| --- | --- |
| Price source | Product prices and customer entitlements come from server data |
| Stages | Line-level discounts → order-level discounts → shipping promotions |
| Intra-group priority | Lower priority number takes precedence |
| Tie-breaker | Earlier start time wins; if still tied, compare stable server-assigned ID |
| Order-level group | At most one promotion selected in group `ORDER_MAIN` |
| Selection in `ORDER_MAIN` | `BUSINESS_PRIORITY`: pick the highest-ranked eligible candidate |
| Combining | Line-level discounts combine with one `ORDER_MAIN` code and shipping promotions |
| `ORDER_MAIN` threshold | Evaluated on merchandise after line-level discount stage, before order-level stage |
| Free-shipping threshold | Evaluated on merchandise after all merchandise discounts |
| Rounding | Each percentage discount rounded down (floored) to 1 dong |
| Merchandise discount cap | Maximum 30% of original merchandise in snapshot; excludes shipping discounts |
| When hitting cap | Subsequent discount is bounded by remaining cap, per approved rule |
| On cart edit or policy change | Uncommitted quotes must be recalculated |

"Earlier start time" is merely the tie-breaker chosen for the example. A business may choose another rule, provided it forms a total, deterministic order. Never rely on unguaranteed database return ordering as an implicit rule.

The 30% aggregate cap also requires an explicit basis: it is 30% of original merchandise in the snapshot, not 30% of the remaining amount after each step. The rule bounding a discount when hitting the cap is part of the policy; do not silently insert clamping just to hide configuration errors.

### 3.2. Cart and promotions

The cart has two lines:

| Line | Quantity | Unit price | Subtotal |
| --- | ---: | ---: | ---: |
| P-1 | 2 | 300,000 | 600,000 |
| P-2 | 1 | 400,000 | 400,000 |
| **Original merchandise total** | | | **1,000,000** |

Candidates:

- LINE10: 10% off line P-1, belonging to the line-level discount stage.
- SAVE100: 100,000 VND off, requires threshold basis ≥ 900,000 VND, belongs to `ORDER_MAIN`, priority = 10.
- VIP15: 15% off, for VIP customers, belongs to `ORDER_MAIN`, priority = 20.
- SHIPFREE: free shipping if post-discount merchandise reaches at least 1,000,000 VND.
- Initial shipping fee is 30,000 VND.

Assume the buyer is VIP, campaigns are active, and limits permit reservations.

### 3.3. Calculating per policy

1. LINE10 discounts 10% × 600,000 = 60,000 VND.
2. Merchandise after line-level discounts is 940,000 VND.
3. SAVE100 meets the 900,000 threshold; VIP15 is also eligible.
4. SAVE100 wins in `ORDER_MAIN` because priority = 10 precedes 20.
5. Merchandise after order-level discount is 840,000 VND.
6. Total merchandise discount is 160,000 VND, below the 300,000 VND cap.
7. SHIPFREE fails the threshold because 840,000 < 1,000,000.
8. Total payable is 840,000 + 30,000 = **870,000 VND**.

VIP15, if chosen, would discount 141,000 VND on the 940,000 VND basis, making total payable 799,000 + 30,000 = 829,000 VND. However, the example policy selects by business priority, so the official result remains 870,000 VND.

Do not explain `BUSINESS_PRIORITY` as "always best for the customer". These two strategies address different requirements.

## 4. Selecting by priority vs. selecting best price

### 4.1. BUSINESS_PRIORITY

This strategy expresses a business decision: which campaign takes precedence when multiple promotions compete. Given identical normalized inputs, the order must be deterministic.

In a simple exclusive group:

~~~text
Gather candidates belonging to the right group and scope
→ filter eligibility on the specified snapshot
→ sort by priority, startsAt, id
→ pick the first candidate
→ calculate discount per defined basis, rounding, and cap
~~~

A high-ranked but ineligible candidate must be filtered out before selection. Conversely, never treat an error reading VIP status or loading policy as evidence that the customer is eligible.

### 4.2. BEST_PRICE

If the business commits to choosing the option that leaves the customer paying the least, the system must compare permitted combinations after fully applying:

- Eligibility and scope of each promotion.
- Conflicts between promotions.
- Calculation basis, calculation order, rounding, and caps.
- Impact on shipping fees if the objective is total payable.

One cannot always greedily pick the largest individual discount. A large discount might block two others whose combined benefit is higher, or disqualify free shipping.

Bound the number of candidates and computational complexity. When hitting limits or failing to load mandatory data, return a controlled result per the API contract; do not silently fall back to another strategy that shifts prices away from published policy.

### 4.3. Scoped exclusivity

A "only one promotion in group" rule must bind to a scope, for example:

~~~text
(scopeType, scopeId, exclusiveGroup)
~~~

Exclusivity on line P-1 does not automatically exclude a promotion dedicated to P-2. Conversely, two differently named codes belonging to the same order-level campaign may still compete within the same group.

If conflicts exist across multiple groups, describe how to resolve them at the combination level. One may iterate in stable rank order and reject candidates conflicting with prior selections if that is the approved policy, or use global optimization. Never assume independently picking one winner per group resolves all conflict types.

A `stopProcessing` flag also needs a defined scope: stop the rest of the line item, the group, or the entire stage. An ineligible promotion must not trigger the stop flag. Stopping after a selected promotion must not bypass final invariant checks.

## 5. Invariants that must be protected

The invariants below must hold in the preview API, at order lock, and on request retries.

### 5.1. Authorization and eligibility

- Apply only campaigns belonging to the right tenant, channel, and target audience.
- The caller must be authorized for the cart, quote, and order being operated on.
- Manual promotions must carry valid approval if required by policy.
- Never substitute presence of `campaignId`, `quoteId`, or a hard-to-guess code for authorization checks.

### 5.2. Pricing and selection

- Each discount is non-negative and does not exceed the remaining basis it is permitted to reduce.
- Total discount per scope does not exceed the configured cap.
- Merchandise, shipping fee, and total payable are non-negative.
- No two promotions are selected together within the same exclusive group and scope.
- A discount entitlement is not multiplied merely by submitting multiple aliases or hitting multiple endpoints.
- A zero payable total is only processed if allowed by policy; never confuse it with a payment-gateway paid status.

### 5.3. Determinism

The pure pricing calculation can be described as:

~~~text
evaluate(
  cartSnapshot,
  policySnapshot,
  customerFactsSnapshot,
  normalizedPromotionIntent,
  evaluatedAt
) → pricingDecision
~~~

Holding all these inputs constant must produce the same result. Evaluation timestamp is fixed as an input for the run, not read from the clock multiple times so steps see different times.

An unreserved quote does not prove budget or usage count remains at commitment time. Ability to commit promotions is a condition checked atomically at commit.

### 5.4. Side effects and lifecycle

- Re-submitting the same already-succeeded operation does not create another order or extra usage count.
- No two transactions consume the same single-use entitlement.
- Finalized pricing decision data must match the payment request data.
- On refund, never return more than the net paid amount allocated to the returned item.

Checking only that total payable is non-negative is insufficient. An order discounted 40% instead of a 30% cap still has a positive total yet violates policy.

## 6. Trust boundary: client sends intent, server decides price

A preview request may look like:

~~~json
{
  "cartId": "cart-42",
  "expectedCartVersion": 7,
  "couponCodes": ["SAVE100", "VIP15"]
}
~~~

This is an intent to use codes on a cart version. It grants the client no authority to choose discount percentages, VIP status, or application order.

The server must determine or verify on its own:

| Data | Authoritative source |
| --- | --- |
| Cart owner, tenant, access rights | Authenticated identity and server-side relationship data |
| Products, unit prices, permitted quantities | Server cart and price catalog |
| VIP tier, employee group, private code rights | Versioned or point-in-time customer entitlement data |
| Priority, exclusive group, scope, rounding rules | Activated policy |
| Discount amounts, discounted prices, active thresholds | Server calculation output |
| Exception approval | Approval record bound to the exact object and transaction data |
| Budget, usage counts | Authoritative state checked during reservation |

Fields such as `unitPrice`, `discountAmount`, `priority`, `stackable`, `isVip`, or `approved` in the payload must never be used to calculate prices or grant rights. If the API does not declare such fields, reject them to detect out-of-contract clients early. If an expected amount from the UI is needed, use it only to detect discrepancies, never to replace server calculations.

OWASP recommends enforcing transaction authorization and generating critical transaction data on the server. Applied here, the client must not decide the final price or mark an exception as approved. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 6.1. Normalizing codes without creating extra entitlements

If the code policy is ASCII and case-insensitive, one can specify:

~~~text
trim permitted whitespace
→ uppercase using locale-independent rules
→ map to server-side campaignId
→ deduplicate by actual discount entitlement
~~~

Do not apply arbitrary Unicode normalization or strip characters not specified by the issuer. Two visually similar strings are not necessarily the same code.

The list `["SAVE100", "save100", " SAVE100 "]` creates only one request for `SAVE100` under the example policy. If two different codes map to one single-use entitlement, the system must likewise not apply that entitlement twice.

Normalization ensures the same code set has the same meaning. It does not mean different code sets must yield the same price, because the user-requested code set can itself be a valid policy input.

### 6.2. Object-level authorization must be checked on every operation

Someone may have permission to read cart A yet lack permission to lock a quote on cart B. An agent permitted to submit a discount support request is not necessarily authorized to:

- Edit campaign priority.
- Approve a discount they proposed themselves.
- Create an override exceeding the cap.
- Apply an internal code to a customer in another tenant.

If amount, line scope, or subject changes after approval, the old approval must expire per defined policy. Never reuse a generic `approved` flag across cart edits.

## 7. Ordered and explainable pricing pipeline

~~~mermaid
flowchart TD
    A[Request with cart and requested codes] --> B[Check identity and object authorization]
    B --> C[Load price, cart, customer, and policy snapshots]
    C --> D[Normalize intent and deduplicate entitlements]
    D --> E[Filter candidates by stage eligibility]
    E --> F[Resolve conflicts per chosen strategy]
    F --> G[Compute discount, round, and apply caps]
    G --> H{More stages?}
    H -->|Yes| E
    H -->|No| I[Verify invariants and record trace]
    I --> J[Unreserved quote]
    J --> K[Commit: re-verify and reserve atomically]
~~~

A concrete pipeline should proceed as follows:

1. **Verify authorization before returning pricing or private code data.** Load the cart with a predicate including tenant and valid ownership/permission relations.
2. **Fix the snapshot.** Record `cartVersion`, price version, `policyVersion`, necessary entitlement facts, and `evaluatedAt`.
3. **Build the candidate set.** Include automatic promotions and user-requested codes per contract; manual exceptions enter only after approval checks.
4. **Process the line-level discount stage.** Filter eligibility on the designated basis, resolve exclusive groups, compute discounts, and update remaining cap.
5. **Freeze the order-level threshold basis.** In the example, this is merchandise after line-level discounts. Every candidate in the same stage sees this same basis.
6. **Select order-level promotion.** Apply the published strategy and conflict rules; then compute the actual discount.
7. **Process shipping fees.** Evaluate eligibility on merchandise after order-level discounts and reduce only the shipping fee basis.
8. **Verify invariants.** Never skip this step even when `stopProcessing` triggers.
9. **Persist decision.** Include selection/rejection reasons, calculation bases, and input versions.

Freezing the threshold basis at step 5 prevents the loop "code drops total below its own threshold, removing code restores threshold". Another policy might intentionally check thresholds post-discount, but must define a clear resolution rule rather than iterating until a result happens to stabilize.

Likewise, never allow "A must follow B" and "B must follow A" to be active simultaneously. Detect dependency cycles during configuration validation. Stage ordering and intra-group priority are two distinct kinds of relationships.

## 8. Java examples for ordering and monetary math

The code below illustrates two small parts: stable tie-breaking and percentage calculation in integer minor units. It does not replace the full authorization, eligibility, or transaction engine.

### 8.1. Comparator accepts only pre-validated candidates

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

record EligibleDiscount(
        String id,
        int priority,
        Instant startsAt
) {}

final class DiscountSelection {
    private static final Comparator<EligibleDiscount> ORDER =
            Comparator.comparingInt(EligibleDiscount::priority)
                    .thenComparing(EligibleDiscount::startsAt)
                    .thenComparing(EligibleDiscount::id);

    static Optional<EligibleDiscount> chooseOne(
            List<EligibleDiscount> sameScopeAndExclusiveGroup
    ) {
        return sameScopeAndExclusiveGroup.stream().min(ORDER);
    }
}
~~~

Input contract of `chooseOne`:

- Every element is already valid on the same snapshot and eligibility basis.
- Every element belongs to the same exclusive group and same scope.
- `id` is unique, stable, and server-managed.
- Required fields are validated and non-null.
- Group strategy is `BUSINESS_PRIORITY`.

Never pass raw client DTOs directly into this function. A stable comparator cannot fix a candidate set that already contains promotions the customer has no right to receive.

### 8.2. Money in smallest units and explicit rounding

In the VND example, one whole unit is one dong:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class DiscountMoney {
    static long percentageFloor(long basisMinor, int rateBps) {
        if (basisMinor < 0 || rateBps < 0 || rateBps > 10_000) {
            throw new IllegalArgumentException("Invalid discount input");
        }

        return BigDecimal.valueOf(basisMinor)
                .multiply(BigDecimal.valueOf(rateBps))
                .divide(BigDecimal.valueOf(10_000), 0, RoundingMode.DOWN)
                .longValueExact();
    }
}
~~~

One basis point equals 0.01 percentage point; 1,000 bps corresponds to 10%. Because the basis is non-negative, rounding down in the example means dropping fractions smaller than one dong.

Design points to preserve:

- Do not use binary floating-point numbers to represent monetary policy and round arbitrarily.
- Check for overflow when multiplying quantities, summing line totals, and adding fees; choose numeric types suited to business bounds.
- Every monetary comparison must use the same currency and same unit.
- Fixed discounts and caps must also be validated as non-negative.
- Out-of-range rates must prevent configuration activation; never silently clamp to 100%.
- Only bound a discount by remaining basis or remaining cap when policy specifies that mechanism.

For example, 15% off 940,001 VND yields 141,000.15 VND before rounding; under the lesson's rule, the discount is 141,000 VND. If the preview engine rounds once at the end while the commit engine rounds after each promotion, the two results can diverge.

## 9. A quote is a versioned state

Do not store merely `total = 870000` and treat it as proof of payment eligibility. A quote must bind to the data that produced it.

A quote snapshot may contain:

~~~json
{
  "quoteId": "q-42",
  "tenantId": "shop-1",
  "customerId": "customer-7",
  "cartId": "cart-42",
  "cartVersion": 7,
  "priceVersion": 12,
  "policyVersion": 23,
  "customerFactsVersion": 4,
  "currency": "VND",
  "evaluatedAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2026-11-22T03:05:00Z",
  "reservationMode": "NONE",
  "selectedPromotionIds": ["LINE10", "SAVE100"],
  "merchandiseBeforeDiscountMinor": 1000000,
  "merchandiseDiscountMinor": 160000,
  "shippingPayableMinor": 30000,
  "totalMinor": 870000
}
~~~

In the example, the quote is stored server-side and does not yet reserve budget or usage counts. IDs and versions merely illustrate data structure. `quoteId` is not a substitute for authorization checks.

The lesson's policy requires before commit:

- Quote belongs to the exact cart, exact customer, and exact tenant.
- Quote is unexpired and has not been finalized into another order.
- Cart, price, policy, and entitlement versions still comply with validity rules.
- Any time-sensitive or state-sensitive conditions have been re-verified.
- Budget and usage counts are atomically reserved.

If changes occurred, return a requirement to fetch a new quote before creating a payment. Never compute a different amount and charge against a quote the user has not confirmed.

A system may proactively commit to holding a price for a short period. In that case, design dedicated price-hold, budget-hold, and revocation mechanisms. A valid signature or unexpired quote token does not by itself reserve uses or prove current entitlement.

### 9.1. Suggested state machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> QUOTED: Generate quote
    QUOTED --> DRAFT: Edit cart or inputs invalidated
    QUOTED --> COMMITTED: Verify and reserve successfully
    COMMITTED --> PAID: Valid payment confirmed
    COMMITTED --> CANCELLED: Confirmed cancellation or final failure
    PAID --> PARTIALLY_REFUNDED: Partial refund
    PAID --> REFUNDED: Full refund
    PARTIALLY_REFUNDED --> PARTIALLY_REFUNDED: Refund additional remaining portion
    PARTIALLY_REFUNDED --> REFUNDED: Refund all remaining portion
~~~

After `COMMITTED`, order amounts are locked to the committed snapshot. Editing the old cart must not alter an existing payment request.

Never release a reservation simply because a payment gateway request timed out: the external transaction may have succeeded. Reconcile or obtain an authoritative result, then transition states via controlled rules. Late callbacks must follow the same state machine and never resurrect a cancelled order.

## 10. Transactions, limits, and idempotency

### 10.1. Check-then-update bug

Suppose a code has exactly one use remaining. Two requests can both read `remainingUses = 1`, both pass the check, and both create orders. Accurate discount ordering does not prevent this concurrency flaw.

Both the **discount selection decision** and the **ability to commit that decision** must be protected.

A commit flow within the same database might look like:

~~~text
BEGIN

1. Authenticate and check authorization on cart/quote.
2. Claim or lock idempotency record by tenant, actor, operation, key.
   - Same key, same payload already completed: return stored result.
   - Same key, different payload: reject conflict.
   - In progress: handle per retry contract, do not start a second commit branch.
3. Lock cart or use conditional update on version and state.
4. Verify quote, snapshot, and validity; recompute decision if verification needed.
5. Reserve campaign resources in a deterministic lock order.
   - Check single-use entitlement or per-customer limit.
   - Check budget against actual discount amount.
6. Create order snapshot, allocation lines, and discount reservations.
7. Transition cart/quote to committed state.
8. Persist idempotency result and outbox events.

COMMIT

Outbox worker initiates payment using the order's stable ID.
~~~

This is design pseudocode, not an executable transaction script. Locking or conditional updates must be implemented to suit the database and isolation level in use. Simply adding a transaction annotation does not prove concurrency invariants are protected.

Never hold database locks while calling a remote payment service. An outbox binds persisting the order and the intent to emit an event in one transaction; the receiver still needs idempotent handling.

### 10.2. Protecting budget and single-use entitlements

If a campaign has a monetary budget, the reservation invariant is:

~~~text
reservedAmount + consumedAmount <= budgetLimit
~~~

The reserved amount equals the actual discount assigned to the campaign after rounding and caps. It does not equal a client-suggested figure.

Incrementing `reservedAmount` must be an atomic conditional update or occur under an appropriate lock on the budget record. Check affected row count to confirm reservation succeeded; do not rely solely on a prior read.

For a per-customer single-use entitlement, a unique slot record can be keyed by:

~~~text
(tenantId, campaignId, customerId)
~~~

Reserve the slot via conditional state transition. On cancellation, the slot returns to available only if policy allows. Once consumed, re-opening the entitlement after a refund is also a separate policy decision.

A unique constraint on the ledger by `orderId` and `campaignId` only prevents double-recording on the same order; it does not prevent the same customer from using the code across two different orders. Constrain the exact entity to which the limit applies.

If multiple budgets must be reserved together, fix the lock order and roll back everything when one resource is insufficient. Never leave a selected promotion half-succeeded.

### 10.3. Retries with the same key and same business operation

Idempotency keys should bind to tenant, caller, and operation type. Payload hash should cover meaningful fields such as `cartId`, `expectedCartVersion`, `quoteId`, and the normalized code set.

There are two distinct deduplication layers:

| Layer | What does it prevent? |
| --- | --- |
| Idempotency by key and payload | Retrying the same request does not duplicate side effects |
| Business constraints on cart, quote, and order | Two different keys still cannot commit the same cart/version into two orders |

Do not rely solely on client-chosen keys. A caller can send two different keys. Cart state, conditional version updates, and order creation constraints must block the second commit branch.

When returning a stored result, continue verifying that the caller has permission to receive it. Do not let guessing an idempotency key leak another account's quote or order.

### 10.4. Payment consumes only once

For a reservation in `RESERVED`:

~~~text
RESERVED → CONSUMED: valid payment confirmed
RESERVED → RELEASED: cancellation confirmed per policy
~~~

Competing state transitions must be protected by locks or conditional updates. Duplicate callbacks must not increment `consumedAmount` again; releases must likewise not subtract `reservedAmount` twice.

Also verify the payment event matches the exact order, exact currency, exact expected amount, and comes from an authentic source. A client-sent `success` flag or `total` is insufficient to mark `PAID`.

If policy allows zero-dong orders, design a separate confirmation flow with the same authorization and promotion consumption checks rather than faking a callback for a non-existent gateway transaction.

## 11. Allocating order-level discounts and handling refunds

Order-level discounts must be allocated down to line items to control refunds. Do not recalculate promotions using the policy active at refund time, as campaigns or priorities may have changed.

In the example, the post-line-discount bases are:

- P-1: 540,000 VND.
- P-2: 400,000 VND.
- Total: 940,000 VND.

Allocating SAVE100 proportionally by line basis:

~~~text
P-1: 100,000 × 540,000 / 940,000 = 57,446.8085... VND
P-2: 100,000 × 400,000 / 940,000 = 42,553.1914... VND
~~~

Using the largest-remainder method:

1. Take the integer part of each allocation: 57,446 and 42,553 VND.
2. Current sum is 99,999 VND, short by 1 VND.
3. Assign the remaining 1 VND to the line with the largest remainder, here P-1.
4. If remainders tie, use a stable line key as tie-breaker.

Result:

| Line | Post-line-discount amount | SAVE100 share | Net merchandise paid |
| --- | ---: | ---: | ---: |
| P-1 | 540,000 | 57,447 | 482,553 |
| P-2 | 400,000 | 42,553 | 357,447 |
| **Total** | **940,000** | **100,000** | **840,000** |

Ensure the sum of allocations equals the order-level discount, each allocation is non-negative, and none exceeds its line basis. When a promotion applies only to a subset of products, the denominator includes only eligible lines.

If all of line P-1 is refunded, the refundable merchandise amount per allocation is 482,553 VND, not the original 600,000 VND. Shipping fees are handled under a separate refund policy.

P-1 has two item units. If single-unit refunds are supported, further allocate the 482,553 VND using a deterministic rule—for example, one unit at 241,277 VND and one unit at 241,276 VND. Store or deterministically reconstruct that exact allocation; do not round both units up to 241,277 and allow over-refunding by 1 VND.

Additional refund invariants needed:

- Sum of refunded amounts and held amounts for concurrent refund requests never exceeds the refundable cap.
- Duplicate refund callbacks or requests do not issue a second refund.
- Refunding does not automatically restore coupon usage counts unless policy permits.
- If returning goods invalidates the original promotion threshold, benefit clawback rules must be explicitly defined; never use current quoting formulas to overwrite history.

## 12. Abuse paths to proactively block

OWASP WSTG recommends testing multi-code usage, applying codes multiple times, modifying the cart after applying discounts, and circumventing checkout sequence. These test directions locate places where the system trusts a previously completed step that no longer holds. [OWASP WSTG — Payment Functionality](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/10-Business_Logic/10-Payment_Functionality/).

### 12.1. Treating request order as business order

**Vulnerable design:** iterating `couponCodes` in received order and updating prices after each code.

**Abuse:** swapping code positions or reordering endpoint calls to alter the calculation basis.

**Control:** normalize into promotion intent, build the server-side candidate set, and run a pipeline with fixed ordering.

### 12.2. Re-applying the same entitlement under another name

**Vulnerable design:** checking duplicates by code string when multiple strings map to the same campaign or same discount entitlement.

**Abuse:** sending codes with different casing, repeating entries in the list, or using aliases.

**Control:** normalize per contract, resolve to authoritative IDs, and enforce limits on the actual business entitlement.

### 12.3. Retaining stale eligibility after cart edits

**Vulnerable design:** setting `couponApplied` once threshold is met and not re-evaluating when items are removed.

**Abuse:** adding items to meet the threshold, obtaining a quote, then removing items before paying.

**Control:** any change affecting eligibility increments `cartVersion` and invalidates uncommitted quotes. Payment totals must come from the committed order snapshot.

### 12.4. Bypassing via a weaker channel

**Vulnerable design:** web uses the new engine while mobile, internal APIs, or customer support tools still run an old formula.

**Abuse:** submitting valid operations through a less-checked channel to keep a discount rejected by the main channel.

**Control:** all channels invoke the same authoritative policy enforcement point; check authorization and eligibility on the final write path. Policies may differ by channel if explicitly defined, but clients must not select a privileged channel by tampering with a `channel` field.

### 12.5. Reusing approvals or quotes

**Vulnerable design:** approval bound only to `customerId`, or `quoteId` accepted for any cart.

**Abuse:** transferring an approved promotion to a larger order, another person, or another cart.

**Control:** bind approvals to meaningful content such as tenant, subject, scope, amount, and versions; re-verify when content changes.

### 12.6. Exploiting concurrency to exceed policy

**Vulnerable design:** reading remaining uses before the transaction and only recording usage after creating payment.

**Abuse:** sending concurrent checkout requests to all pass the read check.

**Control:** atomic reservation, properly scoped unique constraints, and state checks on ledger transitions. Rate limiting can reduce load but does not replace concurrency invariants.

If a selected promotion cannot be reserved, abort that commit transaction and return a status requiring a new quote or confirmation. Never silently select another promotion and charge a changed amount that the customer has not confirmed.

## 13. Designing test scenarios

The table below is a test specification for the example policy, not the results of an executed test suite. Payment and concurrency cases must be run in an authorized test environment.

| Scenario | Action | Result to prove |
| --- | --- | --- |
| Standard flow | Use example cart with VIP customer and valid codes | Selects LINE10, SAVE100; total 870,000 VND |
| Input permutation | Change `["SAVE100", "VIP15"]` to `["VIP15", "SAVE100"]` | Same selection and total when remaining inputs stay constant |
| Higher priority invalid | Expire SAVE100 while VIP15 remains active | SAVE100 rejected; if other conditions hold, total is 829,000 VND |
| Duplicate codes | Send SAVE100 multiple times and via equivalent normalized variants | Only one SAVE100 entitlement evaluated and recorded |
| Tampering priority | Add or alter `priority` in payload | Does not alter ranking from server policy |
| Same-group stacking | Attempt to apply both SAVE100 and VIP15 | At most one `ORDER_MAIN` promotion selected |
| Threshold boundaries | Test `ORDER_MAIN` basis at 899,999, 900,000, and 900,001 VND | SAVE100 meets threshold only at the latter two |
| Wrong threshold basis | Example cart has 1,000,000 original price but 840,000 post-discount | Does not receive free shipping |
| Cart edit after quote | Remove items then use old quote | Commit rejected due to changed version or eligibility |
| Object authorization | Use valid quote of another customer or tenant | Rejected, without leaking private promotion details |
| Policy change before commit | Activate another version after quote creation | Under lesson policy, a new quote is required |
| Same request retry | Resend same key and already-succeeded payload | Returns same result, creates no extra order or reservation |
| Misused key | Reuse key with different `quoteId` or code set | Returns conflict, does not apply old result to new request |
| Two keys, same cart | Commit same cart/version with two different keys | At most one order committed |
| Last use | Two orders concurrently racing for one last use | At most one valid reservation; other request gets no unreserved discount |
| Budget near limit | Two commits whose combined holds would exceed budget | Sum of reserved and consumed does not exceed limit |
| Duplicate callback | Resend valid payment event | Only one `RESERVED → CONSUMED` transition and one fulfillment effect |
| Duplicate refund | Repeat full refund request for line P-1 | Merchandise refund does not exceed 482,553 VND |
| Rounding | 15% off 940,001 VND basis | 141,000 VND discount per lesson rule |
| Hitting cap | Create discounts nominally summing over 300,000 VND on 1,000,000 original cart | Total merchandise discount <= 300,000 and trace records capped portion |

At threshold boundaries, distinguish **a code meeting its condition** from **that code being selected**. SAVE100 meeting its threshold can still be superseded by a higher-priority candidate if group configuration changes.

### 13.1. Property-based testing

Beyond specific examples, generate many carts and promotion sets to verify:

- With the same snapshot, policy, and evaluation time, permuting the same code set does not change the result.
- Adding a duplicate of the same discount entitlement does not increase benefit or consumption count.
- Within each exclusive group and scope, at most one promotion is selected.
- Sum of line allocations equals the allocated discount amount.
- Total payable equals post-discount merchandise plus payable fees in this model.
- Re-running the pure evaluator on the same inputs does not mutate the usage ledger.
- Two competing transactions do not break budget caps or per-customer limits.

Do not assume the property "adding a promotion always makes the customer pay less". With `BUSINESS_PRIORITY`, a newly added higher-ranked promotion can replace a more generous one. Only test monotonicity if the policy actually guarantees it.

Nor assume splitting one line into two always preserves the price. Per-line rounding can alter results. If business rules forbid profiting from splitting lines, normalize equivalent lines or compute over an appropriate aggregate scope, and test that exact requirement.

## 14. Decision traces and operations

A correct total that cannot be explained is hard to investigate when disputes or abuse signals arise. Store structured traces for each calculation and order snapshot:

| Field | Purpose |
| --- | --- |
| `decisionId`, `quoteId`, `orderId` | Link preview, commit, and payment |
| `tenantId`, `cartVersion`, `policyVersion`, `priceVersion` | Reconstruct the exact context |
| `evaluatedAt`, `customerFactsVersion` | Explain validity and entitlements at calculation time |
| `candidateId`, `scope`, `exclusiveGroup` | Explain candidate set and competition scope |
| `basisMinor`, `thresholdBasisMinor`, `rate` or `fixedAmount` | Explain calculation and threshold bases |
| `priority` and tie-breaker keys | Explain selection order |
| `selected` or `rejectedReason` | Explain decision |
| `discountMinor`, `capRemainingMinor`, `allocations` | Reconcile money and refunds |
| `reservationId` and status | Reconcile budget and usage effects |

Example internal reasons:

~~~text
LINE10   SELECTED              basis=600000 discount=60000
SAVE100  SELECTED              thresholdBasis=940000 discount=100000
VIP15    EXCLUSIVE_GROUP_LOST  winner=SAVE100 group=ORDER_MAIN
SHIPFREE MIN_SPEND_NOT_MET     thresholdBasis=840000 required=1000000
~~~

This is an internal trace. Public UIs might say only "code does not apply to this order" if detailed reasons would leak customer segments or private campaigns. Do not log authentication tokens or plaintext secret codes merely for reconciliation.

Useful operational signals include:

- Rate of quotes invalidated due to cart edits or policy version changes.
- Discrepancy between displayed total, committed total, and gateway-confirmed payment amount.
- Multiple requests reusing a key with different payloads.
- Frequent contention for final uses or multiple accounts showing identical operation patterns.
- Violated invariants, discounts exceeding caps, or unbalanced ledgers.

Do not treat every retry or expired quote as an attack. Network drops and cart edits are normal behavior; correlate states and repetition patterns before concluding.

### 14.1. Protecting the policy administration path as well

Users may be unable to alter priority via checkout, yet misconfiguration or overly broad admin permissions still break invariants. The admin path needs:

- Separate permissions for campaign creation, policy editing, and exception approval.
- Validation of rate bounds, currency, validity windows, exclusive groups, and dependency cycles before activation.
- Immutable policy versions so committed orders can reference them.
- Activating an entire configuration snapshot, avoiding mixing priority from one version with eligibility from another.
- Recording who changed what and why; enforcing approval workflows if business policy requires them.
- Defining clearly whether open quotes remain valid or must be re-fetched upon policy changes.

Caches must not cause different steps of the same calculation to see different policy versions. For budgets and single-use entitlements, reading a cache for display never replaces conditional updates on the authoritative source at commit.

## 15. Exercises

### Exercise 1: Clarify an ambiguous requirement

A requirement states: "VIP customers get 15% off and can enter a 100,000 VND code; prioritize the better promotion."

Rewrite this into an implementable specification answering at least:

1. Are the two promotions stackable?
2. Does "better" mean larger merchandise discount or lower total payable after shipping?
3. Is the percentage discount applied before or after the fixed amount?
4. On which price is the minimum threshold evaluated?
5. On a tie, which promotion wins?
6. If budget runs out between quote and commit, what does the API return and how does the customer re-confirm?

Do not start by picking priority numbers before resolving these questions.

### Exercise 2: Locate where invariants break

A system has three endpoints:

~~~text
POST /cart/apply-coupon
PATCH /cart/items
POST /checkout
~~~

The first endpoint checks the threshold and saves `couponApplied = true`. The second endpoint only updates item quantities. The checkout endpoint trusts the `couponApplied` flag and subtracts the discount.

Identify what condition becomes stale after editing the cart, propose which version must be incremented, and design how checkout re-validates. Then add a concurrent two-checkout scenario to show why price recalculation still needs concurrency protection.

### Exercise 3: Design a reconstructible decision

Using the example cart, construct a decision record sufficient to prove:

- Why SAVE100 beat VIP15.
- Why free shipping was not granted.
- Why the refundable merchandise portion for P-1 is 482,553 VND.
- Why a second payment callback does not consume another code use.

## 16. Key takeaways

Discount precedence must be an explicit policy covering stages, eligibility, conflicts, ranking, calculation basis, rounding, and caps. Results must not depend on data ordering controllable by the caller.

The server must check object-level authorization and compute prices from authoritative data. Quotes must bind to snapshots; commits must protect versions, budgets, and usage counts atomically.

Getting the price right in a single preview is not enough. The decision must remain intact across retries, concurrency, payment, and refunds, with traces retained to explain every discount.
