# Discount maximum value — Protecting discount caps

## 1. Discount caps are business invariants

A notice stating "20% off, up to 100,000 VND" creates two distinct commitments: the rate determines the benefit proportional to eligible item value, and the cap limits the maximum amount the business allows to be discounted. If the server computes only 20% and skips the cap, a 5,000,000 VND order receives a 1,000,000 VND discount instead of 100,000 VND. The HTTP request is valid, the buyer is properly authenticated, and the multiplication is mathematically right, yet the business rule is broken.

Within the **Discounts** chapter of the business logic security module, **discount maximum value** is a boundary that must hold across the entire transaction lifecycle: quoting, code application, order confirmation, payment, cancellation, and refunds. Displaying the cap in the UI or checking it once at the apply-code API is insufficient to protect this commitment.

After this lesson, you will be able to:

- Translate "maximum discount" conditions into testable invariants.
- Determine the calculation basis, cap scope, and stacking rules.
- Compute discounts in Java without relying on client-submitted values.
- Preserve limits under concurrent requests, retries, or order state transitions.
- Design tests that detect cap bypasses via business operations.

Policies, amounts, and code names in this lesson are design examples. In production, translate actual business policy into an explicit contract before writing formulas.

## 2. Clarifying what "maximum" applies to

Consider code `P20` with the following illustrative contract:

| Attribute | Sample policy |
| --- | --- |
| Rate | 20% of remaining eligible merchandise value after prior promotions |
| Per-order code cap | 100,000 VND |
| Per-order aggregate merchandise cap | 120,000 VND |
| Order cap scope | One logical purchase order, even if split into multiple shipments |
| Stacking | Only with permitted promotion groups; server-defined order |
| Customer quota | 150,000 VND per day in `Asia/Ho_Chi_Minh` |
| Campaign budget | 10,000,000 VND, including used and currently reserved amounts |
| Calculation basis | Eligible merchandise price before tax in the example; excludes shipping |
| Unit and rounding | Whole VND; `HALF_UP` once at the order level |
| When accumulated quota is short | Reject applying the code to new transactions; do not silently clamp to remaining quota |

The tax rule in the table merely defines the basis for this example, not general tax guidance. If a system uses tax-inclusive prices or discounts shipping fees, model the corresponding basis and specify which caps cover each promotion type.

Distinguish the following limits:

| Limit | Question to answer | Bug if scopes are confused |
| --- | --- | --- |
| Code discount cap | How much can this code contribute to one order? | Multiplying the cap by item count |
| Order aggregate cap | How much total discount can promotions in scope give? | Each code respects its own cap while their sum exceeds the order cap |
| Customer quota | How much total benefit can a customer receive in a period? | Placing many small orders to bypass the cap |
| Campaign budget | What is the maximum total committed promotion spend? | Multiple orders concurrently claiming the final budget slice |
| Usage count limit | How many times may the code be applied? | One valid use still discounts too much money |

Monetary limits and usage-count limits must be enforced independently. A "once per customer" code still needs a monetary cap; a code with a per-order monetary cap can still be abused repeatedly unless policy caps usage.

Per-account quotas only enforce limits for that account. If the business goal is limiting per real person, appropriate identity criteria and multi-account abuse controls are required; that guarantee cannot be inferred from `customer_id` alone.

## 3. Expressing invariants and formulas

### 3.1. Caps during a single discount calculation

Let:

- `E`: remaining eligible merchandise value after previously applied promotions.
- `r`: discount rate, within `[0, 1]`.
- `C_coupon`: cap on this code's contribution per order.
- `C_order`: cap on aggregate merchandise discounts per order.
- `D_previous`: total discounts already applied within the `C_order` scope.
- `D_new`: new discount amount for the code under evaluation.

Before calculating, verify all amounts are non-negative, share the same currency and unit, and `D_previous <= C_order`. The server reconstructs `E` from line items, authoritative prices, and valid promotion allocations. Never compute `E` by subtracting total order discounts from an unrelated set of items.

Under the sample contract:

```text
raw_discount        = E × r
rounded_discount    = round(raw_discount, currency unit, rounding rule)
remaining_order_cap = C_order - D_previous

D_new = min(
    rounded_discount,
    C_coupon,
    remaining_order_cap,
    E
)
```

These conditions must remain true after applying the code:

```text
0 <= D_new <= C_coupon
D_new <= E
D_previous + D_new <= C_order
Total merchandise discount <= Corresponding total merchandise price
Post-discount merchandise >= 0
```

Example with `E = 800,000`, rate 20%, code cap 100,000, and order cap 120,000:

| Prior discount | Rate-based discount | Remaining order cap | New discount | Total discount |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 160,000 | 120,000 | 100,000 | 100,000 |
| 50,000 | 160,000 | 70,000 | 70,000 | 120,000 |
| 120,000 | 160,000 | 0 | 0 | 120,000 |

In the last two rows, `E` is held at 800,000 to illustrate the order cap's effect. In a real transaction, `E` must reflect the remaining value of the exact eligible items after prior promotions.

Never use `max(0, remaining_order_cap)` to mask `D_previous > C_order`. That indicates data or flow has already violated an invariant; abort the transaction and record the root cause.

If a code gives a fixed amount `A`, replace `rounded_discount` with the policy-valid fixed amount. Limits by item value and aggregate order cap still apply.

### 3.2. Stateful accumulated quotas

Let `U_used` be what the customer already used, and `U_reserved` be what is held for unconfirmed orders in the same period. The campaign has `B_used`, `B_reserved`, and total budget `B_total`.

When creating a new reservation, atomically enforce:

```text
U_used + U_reserved + D_new <= C_user_period
B_used + B_reserved + D_new <= B_total
```

Both formulas apply to a new reservation not yet reflected in counters. When retrying an existing reservation, return the previous result or update by the delta; never add all of `D_new` again.

Under the sample policy, if a customer has only 30,000 VND of quota left yet the code calculates 100,000 VND, the system rejects applying the code. Another product might grant 30,000 VND, but must publish that partial-discount rule and reflect that exact amount in the customer-confirmed quote. Never turn this product decision into an accidental side effect of a `min(...)` call.

A displayed cap "up to 100,000" bounds valid discounts. Negative inputs, currency mismatches, stale versions, or unauthorized requests must be rejected—never silently coerced into another transaction.

## 4. Blocking client tampering of caps and calculation basis

A dangerous API accepts both control data and calculation outputs:

```json
{
  "orderId": "ORDER-DEMO-42",
  "couponCode": "P20",
  "eligibleSubtotal": 800000,
  "discountRate": 0.20,
  "maxDiscount": 100000,
  "discountAmount": 100000,
  "approved": true
}
```

If the server maps the entire payload onto the order or policy, a user can inflate `maxDiscount`, alter `discountRate`, declare extra eligible value, or set `approved`. Authentication confirms who sent the request; it does not prove these fields are truthful.

A narrower apply-code contract:

```http
POST /orders/ORDER-DEMO-42/coupon
Idempotency-Key: demo-apply-42-v1
Content-Type: application/json

{
  "couponCode": "P20",
  "expectedOrderVersion": 7
}
```

The server obtains prices, quantities, code rules, caps, and status from authoritative sources. `expectedOrderVersion` detects when the client is acting on an old version; the client cannot use it to bypass locks or conflict checks.

Before calculating or persisting a promotion, verify:

1. The order belongs to the customer or an authorized role, in the right tenant and sales channel.
2. Order state allows price changes; orders locked for payment cannot have codes re-applied.
3. The code is active, within its validity window, matches currency, and applies to this subject.
4. Eligible item set, prices, and quantities are verified server-side.
5. The code is allowed to combine with existing promotions and has not been used against policy.
6. No client-sent field is used to override caps, calculated amounts, or approval outcomes.

Pricing fields outside the contract should be explicitly rejected to catch integration bugs early. Even if unknown fields are ignored, never feed them into pricing or persist them onto the order.

Principles for server-side transaction authorization and protecting transaction data are covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). Applied here, the business service retains sole authority over caps and discount amounts.

### Staff-approved exceptions

If the business permits exceeding normal caps, model an exception promotion with dedicated permissions, scope, and limits. Approvals must bind to the order, amount, data version, approver, and expiration. When related data changes, re-evaluate approval validity.

Never accept `override=true` from the purchasing API. Staff authorized to edit codes are not automatically authorized to approve arbitrary cap overrides. Policy must separate campaign configuration permissions from exception approval permissions, and log before/after changes.

## 5. Calculating caps in Java with exact money types

Using `double` for money introduces binary representation discrepancies. The example below uses `BigDecimal` for VND and builds rates from strings. Rounding is a choice of the sample contract; scale and rounding operations are documented in the [Java SE 21 BigDecimal specification](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

This is a pure calculator for Java 17+. The business layer must verify eligibility, VND currency, and input provenance before calling it. The function calculates only the per-order cap; it does not handle authorization, accumulated quotas, or database transactions.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DiscountCalculator {
    private DiscountCalculator() {}

    public record Policy(
            BigDecimal rate,
            BigDecimal couponCapVnd,
            BigDecimal orderCapVnd) {

        public Policy {
            Objects.requireNonNull(rate, "rate");
            if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException("rate outside [0, 1]");
            }
            couponCapVnd = moneyVnd(couponCapVnd, "couponCapVnd");
            orderCapVnd = moneyVnd(orderCapVnd, "orderCapVnd");
        }
    }

    public static BigDecimal calculateVnd(
            BigDecimal eligibleRemainingVnd,
            BigDecimal previousOrderDiscountVnd,
            Policy policy) {

        Objects.requireNonNull(policy, "policy");
        BigDecimal eligible = moneyVnd(
                eligibleRemainingVnd, "eligibleRemainingVnd");
        BigDecimal previous = moneyVnd(
                previousOrderDiscountVnd, "previousOrderDiscountVnd");

        if (previous.compareTo(policy.orderCapVnd()) > 0) {
            throw new IllegalStateException("existing order cap exceeded");
        }

        BigDecimal remainingOrderCap = policy.orderCapVnd().subtract(previous);
        BigDecimal rounded = eligible.multiply(policy.rate())
                .setScale(0, RoundingMode.HALF_UP);

        return rounded
                .min(policy.couponCapVnd())
                .min(remainingOrderCap)
                .min(eligible);
    }

    private static BigDecimal moneyVnd(BigDecimal value, String name) {
        Objects.requireNonNull(value, name);
        if (value.signum() < 0) {
            throw new IllegalArgumentException(name + " must be non-negative");
        }
        // Reject fractional VND rather than silently rounding an input amount.
        return value.setScale(0, RoundingMode.UNNECESSARY);
    }

    public static void main(String[] args) {
        Policy policy = new Policy(
                new BigDecimal("0.20"),
                new BigDecimal("100000"),
                new BigDecimal("120000"));

        System.out.println(calculateVnd(
                new BigDecimal("800000"),
                new BigDecimal("0"), policy));       // 100000

        System.out.println(calculateVnd(
                new BigDecimal("800000"),
                new BigDecimal("50000"), policy));   // 70000
    }
}
```

Choices to note:

- `rate = 0.20` represents 20%; do not pass `20` into this calculator.
- `setScale(0, UNNECESSARY)` rejects non-zero fractional amounts instead of silently rounding out-of-contract inputs.
- Round the rate result first, then clamp by caps in the same unit. Do not round again into a number exceeding the cap.
- Compare monetary values with `compareTo`; `BigDecimal.equals` also checks scale and is unsuitable for general monetary comparisons.
- Prior discounts include only components inside the aggregate cap scope; each discount line needs an explicit type and scope.
- For currencies with fractional subunits, use the scale and unit defined for that currency. Never turn VND into USD merely by swapping a label.

At system boundaries, bound numeric string length, precision, scale, item quantities, and maximum order value. Although `BigDecimal` avoids fixed-integer overflow in ordinary arithmetic, huge numbers still consume resources or fail to fit database money columns. If using integer minor units, multiplication and addition require overflow detection.

Cap configuration must be validated before activating a campaign. `null`, negative numbers, or wrong currencies must never implicitly mean "unlimited". If a product supports an unlimited mode, model it as an explicit option with dedicated configuration permissions.

## 6. Stacking, allocation, and order splitting

### 6.1. Per-code caps do not guarantee an order cap

Two codes each capped at 100,000 VND can sum to 200,000 VND when the order cap is only 120,000 VND. The pricing engine must check both promotion compatibility and total discount within boundaries.

For ordered stacking policies:

1. Construct promotion candidates from server data.
2. Select a valid combination per policy.
3. Apply the policy-defined deterministic order.
4. Update eligible basis and remaining cap after each step.
5. Verify aggregate totals before persisting.

Never let JSON field order or the sequence of client API calls dictate the most favorable combination. If committed to "automatically pick the best promotion", optimize within the permitted combinations and still verify caps. Identical carts and policy versions must yield reproducible results.

### 6.2. Order caps must not multiply with line items

A "20% off, up to 100,000 VND" code on an order with three items must not turn into three 100,000 VND caps. Splitting a line of quantity three into three lines of quantity one must not create additional allowance either.

A logical order split into multiple shipments, warehouses, or sellers still shares one cap if the contract defines the cap per purchase order. If separate per-seller caps exist, express that clearly in the scope key and promotion rules.

If a customer places two independent orders and policy caps only per order, each order receiving its own cap may be permitted. To restrict total benefit across multiple orders, add a per-customer period quota; an order cap does not stand in for an undefined rule.

### 6.3. Line-item allocation must preserve the sum

Suppose finalized total discount is 100,000 VND across two eligible lines worth 600,000 and 400,000 VND. Proportional allocation yields 60,000 and 40,000 VND. Total allocations must equal exactly 100,000 VND; each line's discount must not exceed that line's value.

When fractions occur, allocate by largest remainder: take the integer floor of each share and distribute leftover currency units in descending order of remainders, with a deterministic tie-breaker. Distribution continues respecting each line's remaining discountable value. Never round each line independently and accept a sum diverging from the finalized discount.

Recorded allocations are critical for refunds, preventing refunding money the customer never actually paid because of a discount.

## 7. Quotes, order status, and policy changes

A quote does not mean budget has been reserved. Responses should disclose discount amount, calculation basis, currency, quote ID, cart version, policy version, expiration, and whether a reservation exists.

A reference lifecycle model for promotion records:

```mermaid
stateDiagram-v2
    [*] --> QUOTED
    QUOTED --> RESERVED: Confirm and reserve quota atomically
    QUOTED --> EXPIRED: Quote expired
    RESERVED --> COMMITTED: Payment outcome verified
    RESERVED --> RELEASED: Cancel or expire via safe workflow
    COMMITTED --> ADJUSTED: Refund per policy
```

State transitions are checked server-side. Never allow clients to send `state=COMMITTED` to skip reservation. Never commit the same reservation twice, or both record success and release quota.

Changing quantities, removing items, changing delivery methods, or adding promotions changes the cart version. The system must recalculate or reject the stale quote. Never keep a 100,000 VND discount after eligible item value dropped to 50,000 VND.

When policy changes between quote and confirmation, choose between:

- Recalculating under current policy, requiring customer confirmation if amounts change.
- Honoring unexpired quotes under the snapshotted policy version, if allowed by contract and quotas are protected by design.

Make an explicit choice. Signed quotes still require checking expiration, subject, cart version, and prior usage; a signature does not guarantee budget remains. If a quote ID references server data, still verify authorization to access that data.

## 8. Atomically reserving quotas under concurrent requests

### 8.1. "Read then check" can fail

A campaign has 100,000 VND left, and two orders both need a 100,000 VND discount:

```text
A reads remaining budget = 100,000
B reads remaining budget = 100,000
A checks: sufficient
B checks: sufficient
A writes promotion for order A
B writes promotion for order B
```

Both requests pass the check, yet the system commits 200,000 VND. Reading a fresher balance does not eliminate the gap between check and write.

Two orders from one customer can also both claim the last daily quota slice. Two requests on the same order can both assume no prior promotion exists and exceed the aggregate cap.

### 8.2. Local transactions protect related mutations

When data resides in the same transactional database, an illustrative flow:

```text
BEGIN
  Acquire idempotency lock or find existing result.
  Lock/check order version; verify authorization and status.
  Read active policy version, reconstruct pricing data.
  Lock needed quota rows in a consistent order.
  Compute D_new; check code eligibility and aggregate order cap.
  Reserve customer quota and budget via conditional updates.
  Persist promotion, reservation, allocations, and idempotency result.
  Write outbox event if external notification is needed.
COMMIT
```

If any step fails, roll back all changes in the transaction. Each database has its own locking and isolation semantics; implementation must ensure requests cannot concurrently claim the same quota slice. Adding `@Transactional` alone without conditional updates, appropriate locks, or conflict handling does not prove correctness.

The SQL below illustrates conditional budget reservation; adapt it to the database engine:

```sql
UPDATE campaign_budget
SET reserved_amount = reserved_amount + :discount
WHERE campaign_id = :campaign_id
  AND currency = :currency
  AND :discount > 0
  AND used_amount + reserved_amount + :discount <= total_amount;
```

Only when exactly one row is updated is budget reservation considered successful. A previously read balance cannot replace this proof. Counters need non-negative constraints, monetary types with sufficient range, and storage-level invariants `used_amount + reserved_amount <= total_amount` where suitable.

Customer quotas need a similar mechanism keyed by tenant, campaign, customer, and period. If the counter row does not exist yet, create it safely under contention with a unique constraint; never let two requests create two independent counters.

If budget reservation succeeds yet customer quota reservation fails, the transaction rolls back the budget hold too. When `D_new = 0`, do not run the positive update pattern above and do not create a "promotion enjoyed" record unless policy counts zero-value uses.

### 8.3. When data spans multiple services

If orders and budgets live in independent databases, a local transaction cannot span both. Use a reservation protocol with unique IDs, expiration, durable state, and idempotent compensation.

The budget service can hold 100,000 VND for `reservation_id`, after which the order service persists the reference before allowing payment. On network loss, query the same `reservation_id`; never create a new reservation when the prior outcome is unknown. If the order cannot complete, release the exact reservation once.

An outbox helps deliver events from a local transaction reliably with retries, but does not turn multiple databases into one atomic transaction. Each side must still deduplicate and validate state transitions.

## 9. Multi-layer idempotency and deduplication

Idempotency handles retrying the same operation due to timeouts. Atomic quotas handle multiple operations competing for resources. The two mechanisms complement each other.

Idempotency keys need clear scope such as tenant, customer, and operation type. The server stores a fingerprint of the normalized command, status, and result. For the same key:

- Same business payload: return old result or in-progress status, do not reserve quota again.
- Different payload: return conflict error, do not turn an old key into a new operation.
- Concurrent arrivals: at most one request claims execution rights via a durable storage constraint.

The fingerprint must include order ID, order version, and relevant code choices. Never use idempotency to skip authorization checks when returning cached results.

Customers can send different keys, so business-identifier uniqueness constraints are also needed. For instance, an active promotion slot must not appear twice for the same order and code; or an order has at most one committed record for a locked pricing version. Constraints must reflect whether replacing or re-applying codes after release is allowed.

Changing codes or cart versions must transfer the old reservation to the new one under control, or update by the delta within a transaction. Never keep both merely because they used two different keys.

After idempotency records expire from storage, order state and business constraints must still block duplicate commits. Retention windows should cover realistic retry windows, never replacing long-term transaction constraints.

## 10. Payment, cancellation, expiration, and refunds

### 10.1. Committing a benefit does not spend budget a second time

When finalizing a reservation, move the amount from `reserved` to `used` in a guarded operation:

```text
Before: reserved = R,     used = U
After:  reserved = R - D, used = U + D
```

Total committed spend does not increase in this step. Reservation state transition and counter updates must stay consistent. Duplicate payment webhooks must not add to `used` again.

Payment amount originates from the locked post-cap order version. Upon receiving gateway results, match transaction, amount, and currency against that order before marking payment successful. Never take a browser-calculated price as the amount to charge.

If payable equals zero, provide a payment-free completion flow protected by equivalent checks and state transitions. Never require a fake payment transaction as the sole condition for promotion correctness.

### 10.2. Timeouts do not prove payment failed

Sending a payment request that times out may leave an unknown outcome. Do not release immediately without verification, because payment may have succeeded while budget just became reused for another order.

Expiration jobs must race safely against payment confirmation jobs. If a reservation was released and a late payment success arrives, follow a defined workflow such as attempting to re-reserve quota or refunding/voiding the transaction. Never transition straight to `COMMITTED` if doing so exceeds budget.

### 10.3. Refunds rely on committed allocations

With two lines of 600,000 and 400,000 VND allocated discounts of 60,000 and 40,000 VND, net merchandise paid for the first line is 540,000 VND. Returning only that line has a merchandise refund basis of 540,000 VND before applying tax, fee, and other refund rules.

Never default to refunding 600,000 VND while letting the buyer keep the promotion benefit. Nor recalculate under today's campaign and overwrite committed order history.

Restoring customer quota or budget after a refund is a separate policy decision. If enabled, release the exact eligible portion once; if not, preserve usage history. For daily quotas, adjust against the reservation's original period rather than blindly subtracting from the day the webhook was redelivered.

If a partial refund drops the order below a minimum spend threshold, promotion clawback rules must be designed and communicated clearly. All adjustments must respect limits based on captured funds and total already refunded; never silently create new charges outside approved flows.

## 11. Testing cap abuse scenarios

The API and concurrency checks below are for test environments with simulated orders, accounts, and budgets. Verify persisted results, counters, and states; observing HTTP success or failure alone is insufficient.

Repeating benefit-granting functions and altering sequences align with [OWASP WSTG — Test Number of Times a Function Can Be Used Limits](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/10-Business_Logic_Testing/05-Test_Number_of_Times_a_Function_Can_Be_Used_Limits). The scenarios below apply that testing approach to discount monetary limits.

### 11.1. Arithmetic and scope boundaries

With rate 20%, code cap 100,000, order cap 120,000, no prior discount, and sufficient other quotas:

| `E` (VND) | Expected result | What is tested |
| ---: | ---: | --- |
| 0 | 0 | No discount generated from empty basis |
| 499,997 | 99,999 | Below rounding threshold hitting cap |
| 499,998 | 100,000 | 99,999.6 rounds up to 100,000 |
| 500,000 | 100,000 | Exact rate matches cap |
| 500,001 | 100,000 | Larger basis does not exceed cap |
| 800,000 | 100,000 | Excess is capped |
| Negative | Rejected | Invalid data is not silently fixed |
| Non-zero fractional amount | Rejected in this VND model | Currency unit contract |

With `E = 800,000` and `D_previous = 50,000`, the new discount must be 70,000. With `D_previous = 120,001`, the transaction must be blocked because state already exceeds the cap; never return "0 additional discount".

Beyond negative rates and rates above 100%, test missing caps, zero caps, wrong currencies, extreme numeric values, and prior discounts exceeding item value.

### 11.2. Data tampering and path changes

| Scenario | Expected protective result |
| --- | --- |
| Adding `maxDiscount=999999999` | Reject out-of-contract field or ignore; discount per server config |
| Sending `approved=true` or `override=true` | No effect outside authorized approval workflow |
| Changing `orderId` to someone else's order | Rejected before mutating order or consuming quota |
| Using a code from another tenant | Cannot access or apply out-of-scope policy |
| Resubmitting the same code repeatedly | No improper stacking or multiplied reservations |
| Applying two codes both below individual caps | Combined total still does not exceed order cap |
| Reversing code application order | Result follows server-policy ordering |
| Splitting one line into multiple lines | Does not increase caps per order |
| Splitting order into multiple shipments | Cap remains per logical order if contract specifies so |
| Removing items after quote | Old quote invalidated or recalculated |
| Applying code to payment-locked order | Rejected per state |
| Using expired or version-mismatched quote | Rejected or re-quoted per contract |
| Submitting via web, mobile, and integration API | All enforce identical rules and cap scopes |

### 11.3. Retries and concurrent contention

Set remaining budget to 100,000 VND and have two independent orders each request a 100,000 VND discount. Synchronize both requests near the budget reservation step and release them concurrently. Under the no-partial-discount policy, at most one reservation may succeed. Then reconcile:

```text
used_amount >= 0
reserved_amount >= 0
used_amount + reserved_amount <= total_amount
Sum of active reservation records = reserved_amount
Sum of committed records after valid adjustments = used_amount
```

Repeat at the customer quota and order cap scopes. On the same order, version guards or locks must prevent two pricing results from overwriting one another.

Additional cases:

- Two requests with same key and same payload: single business effect, identical retry result.
- Same key but different code or version: conflict error, no new reservation.
- Different keys for the same business operation: no duplicate active promotions created.
- Connection drop after commit before HTTP response: retry locates persisted result.
- Failure after budget hold before customer quota hold: rollback leaves no orphaned budget hold.
- Payment webhook, expiration job, and cancellation racing: only valid state transitions win.
- Repeated payment and refund webhooks: never increment consumption or release quota multiple times.
- Spanning midnight day boundary: each reservation uses the exact period key in the policy time zone.

Sequential runs do not prove concurrency safety. Synchronize in tests to produce deterministic contention rather than merely firing many requests and hoping bugs surface.

### 11.4. Property-based testing

With valid inputs and unchanged quota state, generate many combinations of item totals, rates, and caps to check:

```text
0 <= D_new
D_new <= E
D_new <= C_coupon
D_previous + D_new <= C_order
Sum of line allocations = finalized discount
Each allocation <= remaining discountable value of corresponding line
Retries do not increase total reserved or used amounts
```

Holding configuration, prior promotions, and eligibility fixed, increasing `E` does not push the discount past the cap; once capped, adding items does not increase the discount further. Do not apply unconditionally if cart edits alter customer tier, promotion groups, or eligibility thresholds.

## 12. Audit data and operations

To explain why an order received a 70,000 VND discount instead of 100,000 VND, decision records should retain:

| Group | Suggested details |
| --- | --- |
| Identity, scope | Order, customer, tenant, code, campaign, quota period |
| Pricing | Currency, eligible basis, rate, prior discounts, code and order caps |
| Outcome | Rate-based amount, accepted discount, limiting constraint that capped result |
| Versions | Cart, policy, quote, and pricing engine version if needed for replay |
| Transaction | Reservation, state, expiration, payment and adjustment references |
| Deduplication | Idempotency key scope, fingerprint, processed events |
| Approval | Approver, permissions, reason, and approved data if an exception |

Store only necessary data per security policy; avoid logging still-usable secret codes or personal data not needed for reconciliation. History must explain the decision as of that moment rather than merely pointing to a campaign config editable later.

Monitor committed discounts exceeding caps, allocation sums differing from total discounts, negative counters, overdue holds, spikes in conflicts, or unusual requests trying to tamper with pricing fields. Reconciling promotion ledgers, counters, orders, and payments surfaces discrepancies invisible in isolated API responses.

When lowering budgets or caps in configuration, account for existing commitments. Never lower a budget below `used + reserved` and continue operating in a violated state. Policy for existing commitments versus new transactions must be explicit.

## 13. Discount cap implementation checklist

- [ ] Define caps per code, order, customer, period, and campaign; each with explicit unit and scope.
- [ ] Unify calculation basis, stacking order, rounding, and which promotion types fall under each cap.
- [ ] Verify prices, rates, caps, permissions, and state on the server.
- [ ] Calculator preserves invariants; never mask already-invalid state with a 0 result.
- [ ] Order caps never multiply by lines, shipments, or API call counts.
- [ ] Quota reservation and promotion persistence are protected against concurrent requests.
- [ ] Retries have idempotency; distinct keys remain controlled by business constraints.
- [ ] Cart edits, code changes, or policy updates never reuse invalidated quotes.
- [ ] Commits, releases, and adjustments apply once to the exact reservation and period.
- [ ] Captured money, refunds, and allocations reconcile with committed data.
- [ ] Tests cover arithmetic boundaries, authorization, flow tampering, and concurrency.
- [ ] Auditing and reconciliation exist to explain, detect, and remediate discrepancies.

Discount caps are protected when every path that creates or adjusts benefits enforces the committed limits—including paths triggered by retries, concurrency, and state transitions.
