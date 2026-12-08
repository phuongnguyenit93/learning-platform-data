# Discount rounding: consistent discount rounding and abuse prevention

## 1. Discount rounding is a business rule

Suppose a cart has three line items, each priced at 3.35 currency units, with a 10% discount. If the discount is rounded per line to two decimal places, each line receives a 0.34 discount for a total discount of 1.02. If computed on the cart total of 10.05 and then rounded, the total discount is 1.01.

Both approaches can be implemented with exact decimals, yet they produce different results because their rounding scopes differ. If the backend, checkout screen, and refund service pick different approaches, the system no longer has a single consistent amount to validate and record.

Attackers can exploit this by splitting lines, splitting orders, altering quantities, or issuing repeated partial refunds. A single smallest-unit discrepancy can become systematic gain when operations are repeated.

*Discount rounding* is the rule for quantizing a discount amount to supported currency units at a defined business step and scope. To protect business logic, you must simultaneously control eligible amounts, rates, discount caps, application order, remainder allocation, and refund handling.

The goal of this lesson is to design a flow in which the calculated discount, approved discount, payable amount, and refunded amount reconcile cleanly. Rounding does not replace coupon eligibility checks, usage limits, transactions, or idempotency.

## 2. Specify the policy clearly before writing a rounding function

A configuration containing only `discount_percent = 10` is insufficient. Policy must answer the following questions:

| Component | Must specify |
|---|---|
| Calculation base | Original price, price after prior discounts, eligible item total, or entire order total? |
| Scope | Per item, per line, per order, or periodic total? |
| Unit | Currency, smallest unit, and payment step if applicable |
| Rounding | Mode, timing, and number of rounding points |
| Limits | Maximum discount, minimum order value, budget, usage counts |
| Stacking | Which codes can combine, application order, and subsequent calculation base |
| Allocation | How is an order-level total discount assigned back to lines? |
| Returns | Refunded per original allocation or recalculated conditions, under which policy? |
| Versioning | Which policy version do quotes and orders bind to? |

Illustrative policy used throughout this lesson's core calculations:

- Each order has a single currency, configured with two decimal places.
- Eligible line values are represented as integer minor units.
- Percentage discount is computed on the sum of eligible lines after any prior defined adjustments.
- Shipping fees and taxes are excluded from the calculation base in this example.
- Total discount is rounded once using `HALF_UP` to integer minor units.
- Apply an order-level discount cap; discount cannot exceed the eligible base.
- Allocate the final discount back to lines via integer floor and largest remainder.
- Returns reference the original order's persisted allocations.

This is an illustrative choice, not a mandatory policy for all products. When taxes, fees, or other program rules exist, define the corresponding order and bases; do not infer them automatically from this example.

## 3. Invariants to maintain

Let:

- `b_i`: eligible value of line `i`, in smallest units.
- `B = Σ b_i`: total discountable base.
- `D`: final total discount.
- `d_i`: discount allocated to line `i`.
- `p_i = b_i - d_i`: remaining payable portion of that base.

Minimum invariants are:

```text
0 <= D <= B

0 <= d_i <= b_i

Σ d_i = D

Σ p_i = B - D

All b_i, D, d_i, p_i share the same currency and unit.
```

If an order has ineligible lines, fees, or taxes, the full payable total also includes those components per policy. Do not confuse `B - D` in this example with the final total of every order type.

Additional security invariants:

- Calculation bases and policies come from authoritative backend data.
- The caller is authorized to apply the coupon to the target order and account.
- Finalized orders are never silently recalculated under a different policy version.
- Coupon redemptions and monetary effects are never duplicated on retry.
- Total refunded or reserved refund limit never exceeds the refundable allowance.
- Changes in quantity, item type, or buyer that invalidate conditions are handled per a defined state machine.

Arithmetic correctness does not prove coupon authorization. A coupon reserved for another customer can still yield completely balanced arithmetic.

## 4. Computing total discount at the right scope

### 4.1. Integer rates avoid ambiguous inputs

In this example, rates are stored in basis points (bps):

```text
10000 bps = 100%
 1000 bps =  10%
  125 bps = 1.25%
```

This is the rate resolution of the illustrative product. If a program requires rates finer than 0.01%, choose another representation with an explicit contract; never round rates silently upon config entry.

Never take `rate`, `cap`, original prices, or eligibility flags directly from client payloads to compute discounts. The backend must load authorized policy and determine bases from verified order data.

### 4.2. Formula for the illustrative policy

Let `r` be basis points and `C` be the order-level discount cap, both verified:

```text
raw_discount = B × r / 10000

rounded_discount = round_to_integer_minor_unit(raw_discount, HALF_UP)

D = min(B, C, rounded_discount)
```

Here `C` is an integer in the same unit as `B`. If campaign-wide or per-user budget caps exist, those are also shared limits requiring concurrency control rather than a simple `min` over just-read data.

Negative values for base, rate, or cap must be rejected according to operation domain. Never use `abs()` or coerce to 0 to mask invalid configuration.

### 4.3. Three-line example

Each line has a base of 335 minor units, totaling 1005. Discount is 1000 bps (10%), assuming the cap does not reduce the result:

```text
B = 335 + 335 + 335 = 1005

raw_discount = 1005 × 1000 / 10000 = 100.5

D = HALF_UP(100.5) = 101

Remaining payable on this base = 1005 - 101 = 904
```

Rounding each line independently yields `34 + 34 + 34 = 102`. That outcome violates the chosen order-total discount policy.

To display per-line discounts, allocate `D = 101` across the lines. Do not calculate three independent discounts and hope the sum matches.

### 4.4. Do not round discount and remaining payable independently

With a base of 1 minor unit and a 50% rate:

```text
Raw discount  = 0.5 -> HALF_UP -> 1
Raw remaining = 0.5 -> HALF_UP -> 1

If both results are kept: discount 1 + payable 1 = 2, differing from base 1.
```

Under a policy that rounds the discount, compute `D = 1` and obtain the remainder via exact subtraction `1 - 1 = 0`.

Another policy may choose to round the payable amount first and derive the discount. What matters is naming one authoritative rounded quantity and deriving the complementary quantity from it to preserve invariants.

## 5. Allocating remainders without creating extra discount

### 5.1. Proportional allocation by base weight

When `B > 0`, the ideal share for line `i` is:

```text
ideal_i = D × b_i / B

floor_i = non-negative integer part of ideal_i

remaining = D - Σ floor_i
```

Then distribute one unit at a time to the lines with the largest remainders. On tied remainders, use a stable backend-determined key order.

Never use the array order submitted by the client to decide which line receives extra discount. Keys must also remain stable within the order snapshot; generating random keys on each calculation can change allocations across views.

### 5.2. Continuing the total discount 101 example

All three lines have base 335, so their weights are equal:

| Line | Base | Ideal share | Integer part | Final allocation | Remaining payable |
|---|---:|---:|---:|---:|---:|
| L1 | 335 | 33.666... | 33 | 34 | 301 |
| L2 | 335 | 33.666... | 33 | 34 | 301 |
| L3 | 335 | 33.666... | 33 | 33 | 302 |
| Total | 1005 | 101 | 99 | 101 | 904 |

Two remainder units go to L1 and L2 under the chosen stable key order. Line L3 does not receive its exact standalone 10% rounded discount; this is expected because the policy applies and rounds at order total, then allocates.

If a cap reduces `D` below the initial percentage discount, allocate the final capped `D`. Do not allocate the uncapped amount and merely patch the order's summary field.

### 5.3. Avoid precision errors when comparing remainders

Do not compute `ideal_i` with `double` and sort nearly equal fractions. With integer bases and total discount, compute exactly:

```text
numerator_i = D × b_i

floor_i     = numerator_i DIV B
remainder_i = numerator_i MOD B
```

All lines share the same denominator `B`, so comparing `remainder_i` suffices to rank remainders. Multiplying `D × b_i` can overflow `long` even when final results fit; use arbitrary-precision integers or checked arithmetic.

## 6. Java example for exact calculation and allocation

This code targets Java 17 or higher. It assumes lines share the same currency, bases are backend-verified, and `lineId` is a backend-managed stable key. The 1000-line limit and ID format are choices of this example.

`discountMinor` comes from authoritative policy, not a client-requested total. This code handles arithmetic and allocation; permission checks, coupon usage limits, and transactions belong to the surrounding business workflow.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class DiscountRounding {
    public record Line(String lineId, long eligibleMinor) {}
    public record Allocation(String lineId, long discountMinor) {}

    private record Share(
        String lineId,
        long baseMinor,
        long floorMinor,
        BigInteger remainder
    ) {}

    public static long percentageDiscount(
        long eligibleMinor,
        int basisPoints,
        long capMinor
    ) {
        if (eligibleMinor < 0 || capMinor < 0
                || basisPoints < 0 || basisPoints > 10000) {
            throw new IllegalArgumentException("Invalid discount inputs");
        }

        long rounded = BigDecimal.valueOf(eligibleMinor)
            .multiply(BigDecimal.valueOf(basisPoints))
            .divide(BigDecimal.valueOf(10000), 0, RoundingMode.HALF_UP)
            .longValueExact();

        return Math.min(eligibleMinor, Math.min(capMinor, rounded));
    }

    public static List<Allocation> allocate(
        long discountMinor,
        List<Line> lines
    ) {
        if (lines == null || lines.size() > 1000 || discountMinor < 0) {
            throw new IllegalArgumentException("Invalid allocation inputs");
        }

        long total = 0;
        Set<String> ids = new HashSet<>();
        for (Line line : lines) {
            if (line == null || line.lineId() == null
                    || !line.lineId().matches("[A-Za-z0-9_-]{1,64}")
                    || !ids.add(line.lineId()) || line.eligibleMinor() < 0) {
                throw new IllegalArgumentException("Invalid eligible line");
            }
            total = Math.addExact(total, line.eligibleMinor());
        }

        if (discountMinor > total) {
            throw new IllegalArgumentException("Discount exceeds eligible total");
        }
        if (total == 0) {
            return lines.stream()
                .map(line -> new Allocation(line.lineId(), 0))
                .sorted(Comparator.comparing(Allocation::lineId))
                .toList();
        }

        BigInteger denominator = BigInteger.valueOf(total);
        BigInteger discount = BigInteger.valueOf(discountMinor);
        List<Share> shares = new ArrayList<>();
        long assigned = 0;

        for (Line line : lines) {
            BigInteger[] qr = discount
                .multiply(BigInteger.valueOf(line.eligibleMinor()))
                .divideAndRemainder(denominator);
            long floor = qr[0].longValueExact();
            assigned = Math.addExact(assigned, floor);
            shares.add(new Share(
                line.lineId(), line.eligibleMinor(), floor, qr[1]
            ));
        }

        long remaining = Math.subtractExact(discountMinor, assigned);
        shares.sort(
            Comparator.comparing(Share::remainder).reversed()
                .thenComparing(Share::lineId)
        );

        List<Allocation> result = new ArrayList<>();
        for (int i = 0; i < shares.size(); i++) {
            Share share = shares.get(i);
            long allocated = Math.addExact(
                share.floorMinor(), i < remaining ? 1L : 0L
            );
            if (allocated > share.baseMinor()) {
                throw new IllegalStateException("Allocation exceeds line base");
            }
            result.add(new Allocation(share.lineId(), allocated));
        }

        return result.stream()
            .sorted(Comparator.comparing(Allocation::lineId))
            .toList();
    }
}
```

Key properties to preserve during integration:

- Percentage calculation uses exact decimal arithmetic, rounding to integer only at the chosen final step.
- Base summation uses `Math.addExact`; overflows must be handled rather than continuing with a corrupted total.
- Allocation multiplication uses `BigInteger`, avoiding intermediate product overflow.
- Duplicate line keys are rejected; two lines must never overwrite each other when keyed by ID.
- Allocation ranking uses remainder then `lineId`, never input list order.
- A zero total base yields a zero total discount without dividing by zero.

With `0 <= D <= B` and non-negative bases, the number of remaining units is strictly less than the number of lines; awarding at most one extra unit to the largest remainders preserves the sum and never discounts past any line's base. These assumptions must remain true if the algorithm is modified.

## 7. Rounding abuse patterns to anticipate

### 7.1. Splitting lines to inflate total discount

Suppose there are 10 item units, each priced at 5 minor units, with a 10% discount:

```text
Computed on total:
  B = 10 × 5 = 50
  D = HALF_UP(50 × 10%) = 5

Computed per unit:
  D_i = HALF_UP(5 × 10%) = 1
  Total discount = 10 × 1 = 10
```

If an API computes per line submitted by the client, an attacker can turn one line of quantity 10 into 10 lines of quantity 1 to double the discount in this example.

If policy applies at order total, the total base of equivalent items must be computed from canonical data; line representation must not alter total discount. Merging or identifying equivalent lines per backend rules may be required.

Order-total calculation does not by itself stop splitting across multiple separate orders. If a program limits per user, period, or transaction group, enforce corresponding aggregation rules and usage limits.

### 7.2. Splitting orders to reuse caps or budgets

A "maximum discount of 100" cap can be per order, per code, per customer, or campaign-wide. Ambiguous scoping lets clients reuse the cap on every request.

If the cap is per user per day, independently evaluating `min(raw, 100)` per order fails to enforce that limit. Track consumed and reserved usage within the proper scope, updating safely under concurrent requests.

Auditing discount amounts does not replace database constraints or conditional updates that prevent budget overruns at write time.

### 7.3. Discounts rounding to zero still triggering side effects

A percentage code can yield 0 on a very small order. Explicitly define whether the code counts as used, consumes a redemption quota, unlocks free perks, or qualifies for campaign rules.

Never infer "free shipping unlocked" solely from a `coupon_applied = true` flag if that perk requires a minimum discount amount or separate conditions. Side effects must rely on explicit rules rather than a UI flag.

### 7.4. A 100% discount must not bypass security checks

An order with a payable total of 0 can be legitimate after a discount. It still requires coupon authorization checks, inventory checks, redemption limits, state transitions, and idempotency upon confirmation.

Do not call a payment gateway with `amount = 0` if the contract does not support it. Provide a controlled zero-payment checkout completion flow; never let skipping the payment step also skip required authentication or approvals.

## 8. Minimum thresholds and coupon stacking must be ordered

### 8.1. Avoid minimum-threshold oscillation loops

Suppose a code requires a minimum eligible base of 1000 minor units. A cart with base 1005 gets a 101 discount, leaving 904 payable.

If policy evaluates the threshold before discount, the order remains eligible. Do not use the 904 post-discount payable to revoke the code, which raises the base back to 1005 and triggers re-applying the code.

Clearly document which component and step each threshold evaluates. Shipping, ineligible items, or taxes must not be automatically included in the threshold if the program excludes them.

### 8.2. Two 10% codes do not default to 20%

If two codes apply sequentially to the remaining amount:

```text
Initial base:            1000
Code 1 discounts 10%:     100 -> 900 remaining
Code 2 discounts 10%:      90 -> 810 remaining

Total discount:           190
```

Combining rates into 20% gives a 200 discount, which is a different policy. When caps and rounding are present, code application order affects results even more.

The calculation pipeline must specify:

1. Which codes are allowed to stack.
2. Backend-determined application order.
3. Each code's base after preceding steps.
4. Per-code caps and combined caps if any.
5. How allocations for each discount are persisted per line.

Do not let clients reorder codes to cherry-pick a more favorable result when the program defines an order. If the product lets users pick the best combination, implement that as a bounded, rule-governed feature.

### 8.3. Pinning policy versions

Quotes must bind to cart contents, price versions, discount policies, and expiration windows per design. At order confirmation, the backend must verify the quote is still valid or recalculate and require user acceptance of the new outcome per product workflow.

Never approve a discount under an old version and then execute with a different rounding rule, cap, or base. For finalized orders, keep snapshots sufficient to explain collected amounts.

## 9. Returns must respect recorded discounts

### 9.1. Why recalculating from percentage can over-refund

In the three-line example, the net payable total on the base is 904, allocated as `301, 301, 302`.

If on per-line returns the system recalculates `335 × 90% = 301.5` and rounds to 302, three returns will refund `302 × 3 = 906`. The customer receives 2 units more than they actually paid in the example.

If policy refunds according to amounts paid, use each line's persisted post-allocation payable amount. Never work backward from the discount rate and re-round independently.

### 9.2. Partial quantity returns require allocation at the right granularity

A line with multiple item units may need a partial return. Never divide post-discount line value by quantity and round up on every refund without tracking remaining refundable balances.

Store allocations down to logical units or use stateful cumulative refund calculation with deterministic remainder distribution. Maintain:

```text
Successful refunds
+ amounts reserved for in-flight requests that could still succeed
<= refundable amount for that item portion
```

For goods or services lacking discrete physical units, choose an appropriate allocation scope. Fees, taxes, and other adjustments must have dedicated refund rules; never assume they mirror discounted item prices.

### 9.3. Losing eligibility after a return

A program may specify clawing back part of a promotion when a return drops the order below a threshold. If this rule exists, explicitly model the calculation, clawback limits, and presentation to the user.

Never silently rewrite order history by re-running current policy. Preserve the original record and book a linked, versioned, reasoned adjustment entry. If policy does not claw back discounts, do not inject that recalculation.

### 9.4. Retries and concurrency

Two refund requests can concurrently observe the same unrefunded balance. Checking totals with a read query followed by a write in another transaction is insufficient.

Coordinate checking and reserving limits inside a transaction or conditional update, paired with a unique constraint for each refund effect. Idempotency keys identify retries of the same action; refund limits must still block requests with different keys trying to claim the same money.

A refund request timing out at a provider might still have succeeded. Never release the limit merely because no response arrived; use an unknown state and an outcome verification workflow.

## 10. Integrating calculations into a trustworthy backend flow

### 10.1. Client sends selections; backend decides amounts

Payloads can contain promo codes and desired quantities. Fields such as `discount_total`, `line_discount`, `final_price`, `rate`, or `rounding_mode` must never be treated as authoritative merely because they passed type validation.

The backend must verify:

- The order and lines belong to the actor within the current tenant.
- Prices, product categories, quantities, and discount eligibility.
- Coupon validity, target eligibility, and usage or budget limits.
- Calculation contents match the accepted approval or quote.

Unpredictable UUIDs do not replace authorization checks on coupons, orders, and accounts.

### 10.2. Transactions protect state and quotas

An order confirmation flow can be structured as follows; this is a control model, not executable SQL:

```text
BEGIN
  Identify request by idempotency key and business payload.
  Lock or version-check the cart and required resources.
  Verify permissions, state, and coupon eligibility from backend data.
  Compute base, total discount, caps, and allocation under chosen policy.
  Reserve or consume quota under the same consistency mechanism.
  Persist order with monetary snapshot and final allocations.
  Write audit, coupon redemption record, and outbox if needed.
COMMIT
```

Shared resources such as per-customer redemptions and campaign budgets must be updated safely under contention. Use consistent lock ordering or conditional updates; accurate rounding alone does not stop two concurrent orders from spending the same remaining budget.

When payment runs on an external service, local transactions do not span that call. Define reservation, confirmation, cancellation, and promo release upon known outcomes to prevent double coupon application on retry or premature release.

### 10.3. Data to persist so recalculation never goes wrong

A snapshot can include:

| Data level | Key fields |
|---|---|
| Order or calculation | Currency, unit, total eligible base, total discount, related payable |
| Policy | Code/campaign, version, rate, cap, threshold, and order |
| Rounding | Scope, mode, currency step, and allocation algorithm version |
| Line | Stable key, base, allocated discount, payable portion, and quantity |
| Permissions and effects | Requester, approval if any, redemption count, movement, and related idempotency |

Do not store only a string like "10% off" or a reference to a mutable policy. Keep enough evidence to reconstruct results at order finalization time.

## 11. Database and audits supporting invariants

### 11.1. Local constraints and aggregate constraints

With integer minor units, enforce local invariants such as:

```text
eligible_minor >= 0
discount_minor >= 0
discount_minor <= eligible_minor
payable_minor = eligible_minor - discount_minor
```

Aggregate constraints like `Σ line_discount = order_discount` are not enforced by simple per-row `CHECK` constraints alone. Use constrained write paths, in-transaction validation, or database mechanisms suited to the data model.

Unique constraints for coupon redemptions or monetary effects must scope accurately to tenant, program, and business object. Never merely check "not exists" in Java prior to an `INSERT` lacking storage-level uniqueness.

Fixed-scale decimal columns may round inputs upon insertion depending on the database engine. Never let the database quietly fix invalid inputs and then treat stored data as proof the original request was valid.

### 11.2. Audits that explain discrepancies

Audits should reveal which base was discounted, raw figures or calculation evidence, final total, caps, allocation method, and policy version. When two lines differ by one unit, audits explain it as rule-based remainder allocation rather than suspecting lost money.

Write mandatory audits in the same database transaction as finalizing amounts and redeeming codes. When publishing messages post-commit, use patterns like an outbox with proper deduplicating consumers.

Do not log internal promo secrets, payment tokens, or unnecessary personal data. High-value codes require access controls; knowing a code does not prove entitlement to use it.

### 11.3. Reconciling stored amounts

Periodic checks can look for:

- Line discount sums mismatching order discount totals.
- Discounts exceeding persisted bases or caps.
- Payable amounts mismatching policy-defined components.
- Multiple redemption records for a single allowed effect.
- Total refunds exceeding net paid amounts or policy limits.
- Orders using allocations inconsistent with the stored algorithm version.

Reconciliation catches historical data issues and bypassed write paths, but never replaces preventive controls at confirmation time.

## 12. Testing logic attack scenarios

### 12.1. Arithmetic and policy matrix

| Scenario | Result to prove |
|---|---|
| Three 335 lines, 10% order-total discount | Total discount 101; allocation preserves exact total |
| Raw discount just below, at, and just above half a unit | Outcome matches exact mode, not library defaults |
| Very small base, 50% or 100% discount | Complementary quantities never rounded independently; no negatives |
| Total discount exceeds cap | Capped total used for allocation |
| Negative rate or rate above allowed domain | Faulty configuration or request rejected |
| Ineligible line | Excluded from base and receives no unauthorized allocation |
| Zero base, empty list, or zero-value line | No division by zero and no discount generated from empty base |
| Very large intermediate product | No overflow or precision loss |
| Reorder lines while preserving keys and content | Identical allocation by stable key |
| Duplicate line key | Rejected rather than overwriting allocation |
| Stacking two codes | Exact order, base, and cap at each step |
| Order near minimum threshold | Evaluates exact specified component and timing |

### 12.2. Abuse and concurrency matrix

| Manipulation | Invariant to preserve |
|---|---|
| Split one high-quantity line into many small lines | Total discount unchanged if items are equivalent under order-total policy |
| Split into multiple orders | Per-user/period caps or redemption counts still enforced if policy defines them |
| Modify rate, cap, or `final_price` in JSON | Backend never uses client fields as authoritative |
| Use another person's or another tenant's code | Blocked by permission and scope checks |
| Modify cart after approval step | Calculation no longer matching approved content never executes |
| Retry after commit before response | Never consumes quota or applies monetary effect twice |
| Two concurrent orders claiming the last redemption | Both cannot exceed redemption limit |
| Two refund requests targeting the same money | Never refunds more than allowed |
| Multiple per-line refunds | Total refunded follows original allocation without adding extra remainders |
| Timeout during payment or refund | Entitlement or limit not released while outcome could still succeed |

For race conditions, use two connections and explicit synchronization points to control read, reservation, and commit order. Sequential testing alone cannot uncover shared-budget read races.

### 12.3. Properties to test across diverse inputs

```text
0 <= total discount <= total base

Sum of allocations = total discount

Each allocation stays within its line base

Total remaining payable = total base - total discount

Same snapshot and same policy -> same outcome

Reordered inputs with preserved keys -> same outcome per key

Retrying the same action -> same business effect
```

Do not assert that every line always gets the exact percentage discount after rounding: order-total policies and remainder allocation can make lines differ by one unit. Likewise, do not assert that splitting into independent orders always produces the same total as one order if the program intentionally applies per-order caps.

After tests run, inspect orders, lines, redemption counts, audits, collected amounts, and refunded amounts. Matching HTTP responses or displayed totals alone do not prove underlying side effects are consistent.

## 13. Decisions to finalize upon implementation

- On which base is the discount calculated, and at which scope is it rounded?
- Is the authoritative rounded quantity total discount or total payable, and how is the other derived?
- Do caps, redemption limits, and budgets belong to the order, user, or campaign?
- Which stable key drives remainder allocation, and can clients manipulate it?
- How are stacking order, minimum thresholds, and policy versions preserved?
- Do partial refunds use original allocations and concurrency-safe remaining limits?
- Do backend, database, audits, and providers agree on currencies and units?

A secure discount rule must yield deterministic amounts, preserve totals, and resist changing transaction representation for extra gain. When discounts, allocations, redemption authority, and refund effects are all protected together, rounding becomes a verifiable part of business logic.
