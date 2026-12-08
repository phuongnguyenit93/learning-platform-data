# Discount stacking — Controlled promotion combining

## 1. Objectives and scope

Discount stacking is the application of multiple promotions to the same order, line item, or different components such as merchandise and shipping. Combining promotions can be a legitimate feature. Security flaws arise when the system permits an out-of-policy combination, applies the same benefit multiple times, or produces an unapproved monetary outcome.

This lesson belongs to the **Discounts** chapter and focuses on protecting business rules against code alternation, mixing automatic promotions with manually entered codes, changing calculation order, bypassing per-customer limits, and budget contention during concurrent checkouts. Key mechanisms include business invariants, object-level authorization, state machines, transactions, idempotency, and logic attack scenario testing.

After this lesson, you will be able to:

- Distinguish the validity of individual promotions from the validity of the combined set.
- Specify combinability, calculation order, aggregate caps, and benefit scope.
- Design a centralized pricing engine with deterministic and traceable results.
- Protect usage counts, budgets, and consumption states against replay or concurrent requests.
- Handle cart edits, cancellations, and refunds without creating unintended extra benefits.

## 2. Valid individual promotions do not make every combination valid

Suppose the pre-discount merchandise price is 1,000,000 VND. The system has:

- A: 20% off eligible products.
- B: 10% off the remaining merchandise value after product promotions.
- C: fixed 100,000 VND off, cannot be used with A or B.
- S: free shipping, allowed to be used with A and B.

A, B, C, and S may all be unexpired and the user may be individually eligible for each. However, that does not allow applying A + B + C + S.

A classic bug is a code-application endpoint that only remembers the last code:

```text
apply(A): applies discount, lastApplied = A
apply(A): blocked because it matches lastApplied
apply(B): applies further discount, lastApplied = B
apply(A): discounts again because A differs from lastApplied
```

An attacker can alternate A, B, A, B to repeat the benefit. A single `lastApplied` variable does not represent the set of applied promotions, and subtracting from the running total causes errors to accumulate.

OWASP treats re-applying codes or unintended promotion combinations as business logic flaws and recommends server-side verification and discount calculation. See [Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

The target design is: from authoritative data and a set of candidates, the server builds **a complete discount plan**; the plan is validated before producing monetary effects or consuming entitlements.

## 3. Bringing all promotion sources into the same evaluation scope

| Source | Example | Risk if calculated separately |
| --- | --- | --- |
| Customer-entered code | `WELCOME10` | Unaware of existing automatic promotions |
| Automatic promotion | Seasonal or category discount | Not counted toward promotion count limits |
| Membership benefit | Tier pricing or group discount | Applied as a hidden layer outside the discount cap |
| Shipping promotion | Free or reduced delivery fee | Applied repeatedly, creating negative shipping fees |
| Buy X get Y | Buying qualifying quantity for free items | The same item unit misused in multiple roles |
| Manual discount | Support agent adjustment | Bypasses combination checks and approvals |
| Partner promotion | Partner-funded discount | Shared funding budget left uncontrolled |

Do not run the validator solely on the codes present in the request. Automatic promotions, membership benefits, and operational adjustments must also be recognized during aggregate evaluation. Exceptions for a source must be expressed as an explicitly authorized policy, not a call path that bypasses the pricing engine entirely.

Gift cards or prepaid balances are typically **payment methods**, not discounts. If an order after promotions is 720,000 VND, paying 100,000 via gift card and 620,000 via another method still settles a 720,000 obligation. Do not both subtract the gift card from the price as a discount and deduct the gift card balance as payment.

Reward points must be modeled according to the product's nature: as benefit redemption, a discount, or a payment asset. Do not use the label "points" to bypass value, budget, and usage-limit controls.

## 4. Combining policies require multi-layer checks

Shopify's documentation distinguishes discount classes across products, orders, and shipping, and requires settings on promotions to permit combining with one another. This is a real-world product example with an explicit combining policy, not a universal rule set for every platform. See [Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations).

A policy model might store:

```text
promotion_id, campaign_id, policy_version
class: PRODUCT | ORDER | SHIPPING
mechanism: PERCENT | FIXED_AMOUNT | BUY_X_GET_Y
eligible_subjects, eligible_items, eligible_channels
valid_from, valid_until
minimum_basis_rule, maximum_benefit
combinable_classes, explicit_allow_pairs, explicit_deny_pairs
exclusive_group, family_limit, line_overlap_rule
application_stage, priority, basis_rule, rounding_rule
max_count_per_order, aggregate_discount_cap
usage_limit, subject_limit, budget_rule
```

These fields are server-managed. The client proposes codes or selections and must not send `canStack: true`, `priority`, `discountAmount`, or policy version expecting the server to trust them.

### 4.1. Per-promotion checks

Each candidate must match the tenant, campaign, validity window, items, channel, customer, quantity, and spend threshold. Knowing a code does not imply authorization to use it. Fixed discount amounts must match the currency; percentages must have valid ranges and monetary caps per policy.

### 4.2. Pairwise checks

A symmetric combining rule in the example might be:

```text
pairAllowed(A, B, context) =
    A allows B
    AND B allows A
    AND no deny rule applies
    AND no conflict on allocated line portions
```

Do not check only from the newly added promotion's side. If A allows B but B forbids A, the combination is still invalid under this symmetric contract. If a product chooses an asymmetric rule, it must be specified clearly and enforced consistently.

Matrix for the opening example:

| Pair | Combinable? |
| --- | --- |
| A + B | Yes |
| A + C | No |
| B + C | No |
| A + S | Yes |
| B + S | Yes |
| C + S | Yes |

Combinability can be scope-dependent. Two product promotions used on two different lines may not be permitted to apply to the same item unit. A global boolean `stackable` does not adequately express this case.

### 4.3. Whole-set checks

Valid pairs still do not prove the whole set is valid. A campaign might allow every pair among three codes to combine while permitting at most two codes per order. Total discount might also exceed a cap, multiple codes might belong to the same promotion family, or they might draw from a shared budget.

Verify:

- Promotion counts by class and overall total, including relevant automatic/manual sources.
- Count of promotions in the same campaign/family or exclusive group.
- Eligibility to apply to the same line or same item unit.
- Total discount per scope and each sponsor's funding share.
- Usage counts per customer, campaign, and remaining budget.

Never treat a pairwise matrix check as a complete validation.

## 5. Calculation order and basis are part of the contract

### 5.1. Two discount rates are not additive by default

With A = 20%, B = 10%, and merchandise price 1,000,000 VND, sequential calculation in the example is:

```text
A = 1,000,000 × 20% = 200,000
remaining_after_A = 800,000
B = 800,000 × 10% = 80,000
net_merchandise = 720,000
Total discount = 280,000, equivalent to 28%
```

If policy calculates both on the original price, the total discount would be 300,000, equivalent to 30%. Both are different contracts; the server must choose one deterministically in advance. Do not infer a formula merely from the words "can be combined".

### 5.2. Fixed and percentage discounts can yield different results by order

```text
100,000 off then 20% off:
    (1,000,000 - 100,000) × 80% = 720,000

20% off then 100,000 off:
    1,000,000 × 80% - 100,000 = 700,000
```

Do not let the client dictate order by reversing the code array or calling endpoints in a more favorable sequence. The server sorts by stage, priority, and a stable tie-breaker rule. For pure percentage operations without caps or intermediate rounding, some orders may produce the same result; that guarantee disappears once fixed amounts, caps, or rounding are involved.

### 5.3. Defining caps on the right scope

In the A + B example, total merchandise discount is 280,000. If the merchandise discount cap is 30% of eligible merchandise price before discounts, the cap is 300,000. The initial shipping fee of 30,000 is waived separately by S:

```text
Merchandise price:                 1,000,000
Merchandise discount A + B:         -280,000
Shipping fee:                         30,000
Shipping discount S:                 -30,000
Payable before tax/other fees:       720,000
```

If a cap is for merchandise only, shipping discounts must not silently be included in or excluded from another cap. Every cap must have an explicit basis, currency, and scope.

If a combination exceeds a cap, policy may reject it, select a different combination, or trim the benefit according to published rules. Trimming must also be reflected in the quote prior to approval. Do not accept an invalid total discount and mask the error with `max(0, payable)`; a non-negative final amount does not prove the benefits are valid.

### 5.4. Rounding and allocation

Use exact monetary arithmetic; do not sum totals using `double`. Define where rounding occurs at each stage and how order-level discounts are allocated down to lines. Total allocations must equal the finalized discount amount per currency.

Tax is calculated according to the applicable tax basis and policy. Do not invent a single formula for all promotion types or re-add tax already included in prices. The final snapshot must clearly show merchandise, discounts, shipping, tax, fees, and total payable.

## 6. Threshold conditions and item scopes must be evaluated consistently

A code saying "100,000 off orders from 500,000" is underspecified. The 500,000 threshold could be evaluated on:

- Listed merchandise price before promotions.
- Eligible merchandise price after item-level promotions, before order-level codes.
- A specific set of lines, excluding shipping, gift cards, or non-participating items.

Choose the basis according to policy. If the threshold is checked before the code itself, then the code reducing the final total below the threshold does not automatically invalidate it. Conversely, do not use pre-discount prices if policy requires evaluation after item-level promotions.

Avoid circular rules such as "B is valid only if total after B remains above the threshold, yet removing B brings total back above the threshold" and looping until it appears to stabilize. Design explicit stages and dependencies; detect circular configuration dependencies before publishing.

After adding/removing items or changing quantity, channel, address, or customer identity, recalculate the entire plan from authoritative data. Do not retain accumulated discounts and only adjust the subtotal.

For Buy X get Y, define which units act as the qualifying condition and which units receive the benefit. Free items must not automatically trigger additional freebies if policy forbids it. When the same item unit appears across multiple campaigns, role reuse must follow allocation rules rather than simply counting total quantity.

Do not multiply a fixed discount by the number of client-split lines if the benefit is once per order. Two lines with the same SKU do not automatically create two entitlements.

## 7. Java example checking set validity and symmetric compatibility

The code below illustrates a small model: all rules in the list belong to the same evaluation scope, IDs have been normalized by the server, `allowedPeers` is an explicit allowlist, and each exclusive group permits at most one rule.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record PromotionRule(
        UUID id,
        String exclusiveGroup,
        Set<UUID> allowedPeers) {
    PromotionRule {
        Objects.requireNonNull(id, "id");
        allowedPeers = Set.copyOf(allowedPeers);
    }
}

final class StackingGuard {
    static void validateSelectedSet(
            List<PromotionRule> selected,
            int serverConfiguredMaximum) {

        Objects.requireNonNull(selected, "selected");
        if (serverConfiguredMaximum < 0
                || selected.size() > serverConfiguredMaximum) {
            throw new IllegalArgumentException("STACK_COUNT_EXCEEDED");
        }

        Set<UUID> ids = new HashSet<>();
        Set<String> groups = new HashSet<>();
        for (PromotionRule rule : selected) {
            if (!ids.add(rule.id())) {
                throw new IllegalArgumentException("DUPLICATE_PROMOTION");
            }
            if (rule.exclusiveGroup() != null
                    && !groups.add(rule.exclusiveGroup())) {
                throw new IllegalArgumentException("EXCLUSIVE_GROUP_CONFLICT");
            }
        }

        for (int i = 0; i < selected.size(); i++) {
            for (int j = i + 1; j < selected.size(); j++) {
                PromotionRule a = selected.get(i);
                PromotionRule b = selected.get(j);
                if (!a.allowedPeers().contains(b.id())
                        || !b.allowedPeers().contains(a.id())) {
                    throw new IllegalArgumentException("STACK_PAIR_NOT_ALLOWED");
                }
            }
        }
    }
}
```

Rule data and maximums must come from versioned server configuration. This snippet does not check eligibility, amounts, aggregate caps, expiration, authorization, usage limits, or budgets; those layers remain mandatory.

The global group model in the example cannot substitute for per-line conflict rules. A product allowing two promotions on two different lines needs evaluation against specific allocations rather than putting them in an order-wide exclusive group.

Normalize codes per contract and resolve to authoritative IDs. Two spellings or two aliases pointing to the same promotion must not become two benefits. If multiple promotions with different IDs belong to a campaign allowing only one use, additionally enforce campaign/family limits; checking duplicate IDs is not enough.

Bound the number of input codes, string lengths, and expanded automatic candidates before running expensive algorithms. Pairwise checks have quadratic complexity, so never let the client construct an unbounded set.

## 8. Building a discount plan from scratch, not accumulating effects

A pricing engine should take a cart snapshot and candidates, then compute a fresh outcome:

```text
cart snapshot + verified subject + pricing context
  -> authoritative base prices and eligibility
  -> candidates from all relevant sources
  -> normalize IDs and check eligibility
  -> select valid set per pair/global/line rules
  -> calculate per defined stage, basis, and rounding
  -> verify caps, allocations, and total payable
  -> discount plan with ID and version
```

Do not take a client-sent `currentTotal` and subtract another coupon. Nor read an already-discounted total that lost component details and then apply further discounts as if it were the original price.

A plan can store:

```text
plan_id, tenant_id, subject_id
cart_id, cart_version
pricing_snapshot_id, policy_version
canonical_candidate_ids
selected_promotion_ids + promotion_versions
application_order
eligible_line_allocations
basis_before_each_stage
benefit_by_promotion_and_line
funding_by_campaign_or_sponsor
subtotal, discount_totals, shipping, tax, fees, payable
currency, valid_until
state, fingerprint
```

Unselected candidates should carry reasons such as `NOT_ELIGIBLE`, `EXCLUSIVE_GROUP_CONFLICT`, `STACK_PAIR_NOT_ALLOWED`, `COUNT_LIMIT`, `AGGREGATE_CAP`, or `BETTER_VALID_PLAN_SELECTED`. Never expose private codes or other tenants' data in responses to explain exclusions.

If the product automatically chooses the most beneficial combination, define the objective function and constraints. Greedily picking the largest single discount at each step does not always yield the globally optimal result. Combinations can be evaluated within a bounded set or via an algorithm with an explicit contract; do not claim "best" if the selector uses a heuristic without that guarantee.

If the product requires the customer to select a specific combination, an invalid combination can be rejected while returning valid options. Do not silently drop a code, alter the total, and charge under a stale approval.

### Pricing result invariants

```text
selected promotions do not duplicate entitlements per policy
every pair and the whole set satisfy policy
every allocation affects only eligible lines/units
sum(line allocations) = promotion benefit per currency
merchandise_discount <= defined merchandise cap
shipping_discount <= eligible shipping fee
payable = sum of finalized components, with no double counting
```

A zero-total cart may be valid if policy allows it. It must still pass authorization, eligibility, budget, and state checks. Never use "no charge needed" to bypass the entire checkout.

## 9. Distinguishing preview, reservation, and consumption

Previewing a price does not mean a coupon has been used. If every preview increments usage counters, opening a cart or retrying could drain a campaign. Conversely, a quote promising held budget without actually reserving it can fail when multiple people check out.

An illustrative reservation lifecycle:

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold uses and budget for plan
    HELD --> CONSUMED: Order accepted per policy
    HELD --> RELEASED: Confirmed cancellation or expiration
    CONSUMED --> [*]
    RELEASED --> [*]
```

This is the benefit lifecycle, not the full order or payment state machine. A system may also consume directly at checkout without pre-holding; in that case, previews must accurately describe the commitment level and never guarantee unreserved budget.

For reservations, define:

- Expiration time and which subject/order/plan is authorized to use it.
- How many uses, monetary budget, or free items are held per campaign.
- The transition trigger from held to consumed: order acceptance, charge, or another event.
- When budget is returned or entitlements are re-granted.
- How pending payments or unknown external outcomes are handled.

A modified plan must not continue using an old reservation for a different amount or different items. Replacing a reservation must be a controlled update: verify new entitlements and complete the swap within the same transaction, avoiding holding both old and new or releasing the old one and losing fallback if the new step fails.

Clock-based expiration and transitions to `RELEASED` must be coordinated. A consumer must not consume an expired hold merely because a cleanup worker has not yet run. Nor must a worker release it again after checkout has consumed it.

## 10. Holding uses and budgets safely under contention

A campaign may have both a usage count limit and a total funding budget limit. Neither replaces the other. A free-shipping promotion also incurs cost; budget cannot be ignored just because the discount is not on merchandise.

Let:

```text
budget_limit_minor = budget cap of a bucket per currency
spent_minor = consumed portion
held_minor = held portion
available_minor = budget_limit_minor - spent_minor - held_minor
```

The schema must enforce non-negative invariants, `spent_minor <= budget_limit_minor`, and `held_minor <= budget_limit_minor - spent_minor`. Example budget hold guard:

```sql
UPDATE promotion_budget
SET held_minor = held_minor + :server_computed_cost_minor
WHERE tenant_id = :verified_tenant_id
  AND budget_id = :resolved_budget_id
  AND currency = :plan_currency
  AND :server_computed_cost_minor >= 0
  AND :server_computed_cost_minor
      <= budget_limit_minor - spent_minor - held_minor
RETURNING held_minor;
```

Values and columns must stay within supported integer ranges; the constraints above prevent addition from exceeding the budget cap. Server-computed cost comes from the allocated funding share, not blindly defaulting to the full discount if multiple sponsors share funding. For currency-converted budgets, an explicit exchange-rate policy is required rather than adding raw amounts of different currencies.

Exactly one row must be returned. If a plan uses A and B and succeeds in holding A's budget but fails on B, the failure must roll back A's hold as well. Update usage counts, customer limits, and reservations in the same transaction as the budget. Reading available funds and updating in a later unguarded step lets two requests both claim the remainder.

When consuming a hold with cost D:

```text
held_minor := held_minor - D
spent_minor := spent_minor + D
reservation: HELD -> CONSUMED
```

When releasing:

```text
held_minor := held_minor - D
reservation: HELD -> RELEASED
```

State transition and counter updates must be in the same transaction, conditioned on the prior state. Two workers receiving the same release event must only return budget once. Never blindly decrement counters merely upon receiving a message containing the word "cancel".

### Business constraints

Example of an application table storing only the final outcome per promotion on an order:

```sql
CREATE UNIQUE INDEX uq_order_promotion_application
ON discount_application (tenant_id, order_id, promotion_id);
```

Columns must be `NOT NULL`. If storing multiple preview versions in the same table, use a separate model or appropriately scoped constraint; do not apply the index above and break pricing history.

For a campaign allowing at most one active hold or use per subject:

```sql
CREATE UNIQUE INDEX uq_campaign_subject_active_claim
ON promotion_claim (tenant_id, campaign_id, subject_id)
WHERE state IN ('HELD', 'CONSUMED');
```

This is a single-use limit example—do not copy it verbatim for multi-use campaigns. For limits greater than one, use counters or slots controlled under concurrency. `subject_id` must be determined from authoritative identity/entitlement; reading it from the request body allows swapping IDs to evade limits.

Account-based limits only prove policy enforcement on that account. If the campaign requires limiting by another identity type, model the corresponding subject; never assume one account always equals one human being.

## 11. Checkout must use the exact approved plan

The following pseudocode assumes reservations, orders, budgets, and decisive pricing data reside in the same transactional database:

```text
checkoutWithDiscounts(actor, cartId, planId, approvalId, key):
    requireAuthenticated(actor)
    validateCommandShapeAndInputBounds()

    begin transaction
        command = canonicalCommand(actor, cartId, planId, approvalId)
        idem = claimOrLoadIdempotency(actor, operation, key)
        requireSameFingerprintIfExisting(idem, command)

        cart = lockCartInVerifiedTenant(cartId)
        requireActorMayAccessCart(actor, cart)
        if idem has a committed result:
            requireActorMayReadResult(actor, idem.result)
            commit and return stored result

        requireNoExistingCheckoutForThisCartOperation()
        plan = lockPlan(planId)
        approval = lockApproval(approvalId)
        lockPromotionAndPermissionStateInStableOrder()
        lockReservationsBudgetsAndUsageCountersInStableOrder()
        lockRelevantMoneyAndInventoryState()

        requirePlanBelongsToActorAndExactCartVersion(plan, cart)
        requireApprovedPlanFingerprintAndPayableMatch(approval, plan)
        requireCurrentPermissionsAndEligibility()
        requireCombinationsAndGlobalCapsStillPermittedByContract(plan)
        requireReservationsMatchPlanAndRemainExecutable(serverTimeNow())
        requireAllocationSumsAndMoneyInvariants(plan)

        consumeAllRequiredReservationsAndClaimsOnce(plan)
        createImmutableOrderWithDiscountAllocations(plan)
        applyLocalPaymentAndResourceEffects(plan.payable)
        appendBalancedLedgerIfMoneyIsPosted()
        consumeApprovalOnce(approval)
        markCartOperationCompleted()
        appendOutboxEvents()
        saveIdempotencyResult(idem)
    commit
    return committed result
```

Every conditional update must check affected row counts. Any failed step must roll back all local effects; never commit promotion A and then try B in another transaction for a checkout requiring the full combination.

Campaigns can change after preview. Policy must clarify whether reservations retain old-version benefits or must apply new conditions. If execution conditions require changing monetary outcomes, create a new plan/version and re-approve via workflow. Never silently reduce a discount and charge more than the customer approved.

Check expiration at the final guard after acquiring relevant locks, using authoritative time. "First-time buyer" eligibility also needs an authoritative data source and race protection: two different carts from the same customer must not both rely on reading "no prior orders" and both claim a one-time entitlement.

### Idempotency does not replace anti-reuse checks on entitlements

Scope can be `(tenant, authenticated actor, operation, key)`. Content must bind to cart/version, plan/version, and corresponding approval. Reusing the same key while changing the promotion set or plan must not become a new checkout.

A new key must not reuse the same cart operation or an already-consumed entitlement. Thus business constraints remain necessary alongside idempotency. After commit with a lost response, a retry returns the original order/posting without recalculating or consuming extra budget.

Before returning a cached result, continue verifying access permissions. Knowing a key, plan ID, or promotion code does not grant permission to read or spend another customer's entitlement.

If an external party also applies automatic discounts, ensure no double discounting occurs on an amount already discounted internally. Adapters and reconciliation must agree on amount semantics; a valid callback signature does not prove the amount, currency, or discount plan matches the order.

Never call slow external payment services inside a transaction and expect local rollback to undo external charges. Use payment attempts and provider idempotency where supported, persist outcomes durably, and handle unknown states. Never release a reservation tied to an unknown charge outcome merely due to an HTTP timeout, allowing the same budget to be used by another transaction without resolving that risk.

## 12. Cancellations and refunds must not create extra benefits

### 12.1. Releasing is not restoring every entitlement

Cancelling an unused reservation may return uses and budget. Cancelling or refunding a consumed order depends on policy: some campaigns allow reuse, some do not, and funding shares may be settled at different milestones.

Do not blindly flip `CONSUMED` back to `HELD` or delete claims upon seeing an order state change. Record a dedicated reversal/adjustment operation referencing the original application. Each budget return must have an identifier and single-use guard.

If a cancellation callback and a payment-success callback race, both flows must follow a unified state protocol. Never let one side return budget while the other records a successful discounted order.

### 12.2. Refund by allocated net paid, not list price

Suppose a product has original price 1,000,000 VND, and after A + B the customer actually paid 720,000 VND for the merchandise. Refunding that product at list price 1,000,000 would return more money than the customer paid, unless an extra benefit is separately authorized.

The order must store discount allocations by line and refundable unit/portion. Refunds use the net paid of that portion, refundable tax/fees per policy, and corresponding funding shares. Total allocated discounts must still match the original snapshot, including rounding remainders.

For Buy X get Y or spend thresholds, a partial refund may invalidate the original condition. Policy must define how to handle it: keep original allocation, adjust the refund amount, or perform another approved operation. Never retroactively debit the customer using a rule introduced after purchase.

Do not restore coupons or budgets multiple times when the same refund event is redelivered. Two refunds with different keys must also safely contend for the remaining capacity of the same application; per-request idempotency does not protect the aggregate across independent commands.

### 12.3. Cashback and post-purchase benefits require the same lineage

If a campaign also grants cashback, points, or gifts post-purchase, tie issuance to the original order/application and eligibility state. A refunded order must not both retain full post-purchase benefits and receive refunds exceeding policy. Reversal or retention rules must be explicit and never executed repeatedly on duplicate events.

## 13. Attack patterns and corresponding guards

| Action | Design flaw | Guard |
| --- | --- | --- |
| Alternating A, B, A | Remembering only the last applied code | Canonical entitlement set and full plan recalculation |
| Sending aliases/different spellings | Comparing raw code strings | Resolve to the same canonical promotion/entitlement |
| Using two different codes from the same campaign | Deduplicating only by promotion ID | Campaign/family limits |
| Mixing codes with overlooked automatic promotions | Checking each source in isolation | Aggregate all relevant sources in the selector |
| Reversing request order | Applying sequentially in client order | Server-managed stage/priority |
| Sending `canStack`, `discountAmount` | Trusting benefit attributes from client | Authoritative policy and amounts |
| Sending three codes where all pairs are allowed | Pairwise checks only | Whole-set count limits and caps |
| Splitting lines to multiply fixed discounts | Confusing application units | Explicit order/line/unit scope specification |
| Removing qualifying items after applying code | Not re-evaluating eligibility | Cart version, recalculation, and invalidating old plans |
| Using someone else's personal code | Treating the code as full authorization | Authoritative subject, tenant, and entitlement |
| Two checkouts racing for budget | Unguarded read-then-update | Conditional updates and transactions |
| New key for an already-used plan | Deduplicating only by key | Single-use state and business uniqueness constraints |
| Refunding multiple times to regain uses | Resetting claims based on order state | Lineage-tracked reversal with single-use conditions |
| Using support APIs to add manual discounts | Internal role bypasses validation | Scoped permissions, limits, and explicit approvals |

Rate limiting code attempts can slow brute-forcing or automation, but does not replace invariants. A single request can also carry an invalid combination if the server permits it.

Admin configurations also require validation. For instance, A allows B while B denies A; a promotion both belongs to an exclusive group and is marked combinable with all groups; or circular dependency chains. Never arbitrarily pick the more favorable branch to resolve conflicting config. Block publishing or normalize to a defined, explainable policy behavior.

## 14. Logic attack test specification

The cases below serve as an implementation testing guide, not a report of executed tests. Observe the pricing plan, allocations, order, claim, budget, ledger, and idempotency result.

| Test case | Setup/action | Expected result |
| --- | --- | --- |
| Valid combination | Sequential A 20%, B 10% on 1,000,000 | Merchandise discount 280,000; net merchandise 720,000 |
| Individually valid codes, forbidden pair | Apply A + C per example | Forbidden combination is not executed |
| One-way allowance | A allows B, B does not allow A | Rejected per symmetric policy |
| Three-element constraint | Every pair allowed, maximum is 2 | Three-code set rejected even though pairwise checks pass |
| Repeated application | A then B then A | A does not grant a second benefit |
| Duplicate alias | Two codes mapping to same canonical promotion | Not discounted twice |
| Duplicate campaign | Two promotions with different IDs in a one-per-family limit | Cannot bypass family limit |
| Hidden off-request promotion | Auto discount active, incompatible code added | Selector considers auto discount too |
| Reversed order | Same code set, reversed array/call order | Same plan per server order, if call history has no business meaning |
| Fixed and percent | 100,000 fixed with 20% | Outcome matches configured stages, not client choice |
| Aggregate cap | Pairwise-valid set exceeding cap | Rejected/reselected/trimmed per policy before approval |
| Shipping | Two shipping promotions competing for one fee | No negative fee or exceeding allowed promotion count |
| Threshold after cart edit | Apply code then delete qualifying item | Old plan cannot be checked out for new cart |
| Line scope | Two promotions on the same unit forbidden | Does not breach overlap rule even if order total remains valid |
| Line splitting | Split same SKU to multiply once-per-order fixed-off | Does not create extra entitlements |
| Wrong currency | VND discount code on order in another currency | Does not subtract raw amounts across currencies |
| Different subject/tenant | Use personal code or plan of another user | No data leakage or misallocated benefits |
| Partial remaining budget | Two different orders racing for remaining funds | Only holds/consumptions within cap commit |
| Two promotions, one budget fails | A held, B out of budget | No partial hold left on A |
| Concurrent first-time entitlement | Two carts of same customer checking out together | Single-use entitlement not used by both |
| Retry after commit | Lost response, resend same key | Same order; no extra spent or count increase |
| New key | Resubmit same already-used cart operation/claim | Does not create a second consumption |
| Plan changed after approval | Alter promotion set or payable | Old approval cannot be used to charge new total |
| Duplicate release | Two workers release the same reservation | Budget returned exactly once |
| Refund | Return item bought with multiple promotions | Based on net/allocations and refund limits, not arbitrary list price |
| Mid-transaction failure | Failure after budget update, before order/ledger | Local effects rolled back |

Properties to preserve in the model:

```text
no entitlement applied twice outside policy
every selected set satisfies pair rules and global rules
every discount has matching line, basis, and currency
sum(allocations) = finalized total discount
spent_minor + held_minor <= budget_limit_minor
one checkout operation consumes corresponding claims once
retries do not alter totals or create extra benefits
refunds/releases do not return money or budget beyond permitted limits
```

Permutation tests must keep the same candidate set, snapshot, and policy version. If policy assigns distinct business meaning to the customer's selection order, that order must be part of the approved content; do not assume all permutations are equivalent.

Budget contention tests must use two different orders and two different keys. Repeating the same key primarily proves deduplication, not the shared cap against independent transactions. Use synchronization barriers or transaction coordination to reproduce contention deterministically; mock repositories do not prove database locking or unique constraint behavior.

## 15. Decision logs and design review

A checkout should connect a chain of evidence:

```text
actor/workload + tenant
  -> cart ID/version + pricing snapshot
  -> canonical candidates from all sources
  -> selected set + policy/promotion versions
  -> application order + basis + line allocations
  -> reservation/claim + funding bucket
  -> approved payable + order/payment/posting
  -> idempotency result + refund/release references
```

Structured logs should record selection/rejection reasons, IDs/versions, and amounts with currency. Do not log full personal promo codes, tokens, or sensitive customer data unless needed for investigation; access-controlled internal references can be used instead.

Monitor frequent code alternation, duplicate aliases, repeated cap conflicts, unusually high unused reservations, rapid refund/cancel-then-reuse cycles, and budget discrepancies against application totals. Correlate these signals with policy and history rather than automatically treating any customer seeking a better combination as fraudulent.

When reviewing a design, you must be able to answer:

1. Which discount sources are included in the same decision and which sources have authorized exceptions.
2. How eligibility, pairwise compatibility, whole-set limits, and line overlap are determined.
3. How order, calculation basis, rounding, caps, and allocations affect total amounts.
4. Whether holding, consuming, and returning uses/budget are protected inside transactions.
5. Whether cart/plan/approval share the same versions and monetary contents.
6. Whether retries, new keys, cancellations, and refunds can produce any side effects beyond granted entitlements.

Safe discount stacking keeps promotion selection within a fully deterministic and verified plan. When combinations, totals, and benefit lifecycles are all protected, changing codes, changing order, or replaying requests is no longer enough to multiply benefits outside policy.
