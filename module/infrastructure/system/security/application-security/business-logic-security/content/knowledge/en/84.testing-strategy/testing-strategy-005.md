# Financial calculation tests

In the **Testing Strategy** chapter of the business logic security module, financial calculation testing aims to prove two things: the system computes accurately according to the published policy, and users cannot manipulate inputs, operation order, or request counts to obtain an unauthorized financial outcome.

An addition function can be completely correct while the payment flow still has a vulnerability if the server trusts `total` from the browser. A refund command can calculate each individual call accurately while total refunds exceed the collected amount when two requests execute concurrently. Therefore, this lesson combines arithmetic testing with business invariants, object-level authorization, order state, transactions, and idempotency.

The tax rates, monetary limits, and promotional policies below are **illustrative rules of an example system**, not tax or accounting guidance. When applying them, the product team must confirm the actual formulas and policies before turning them into expected test results.

## 1. Define what to protect before writing tests

### 1.1. A financial outcome is a business contract

A monetary calculation is not fully defined solely by the expression `price * quantity`. The contract must also answer:

- Which price list is the price taken from, at what point in time, and which version?
- What is the currency, and how many decimal places does the system support?
- How are percentage discounts and fixed discounts combined?
- Is tax applied before or after discounts; is shipping fee included in the tax base?
- Is rounding done per line item or across the entire order; at which step and under which rounding mode?
- Can a paid order be recalculated against a new price list?
- How does a partial refund allocate discounts, taxes, and fees?
- Who is authorized to change prices, apply discount codes, or request refunds?

Without answers to these questions, a single expected value might simply lock a false assumption into the test suite. Lock down the rules first, then use those rules to distinguish valid behavior from abusive behavior.

### 1.2. Typical financial invariants

| Invariant | How to verify | Vulnerability signal if violated |
|---|---|---|
| Pre-tax total equals item subtotal minus policy-compliant discounts | Reconcile each component of the price breakdown | Applying a discount twice or omitting a line item |
| Discount amount does not exceed allowed bounds | Check percentage limits, amount limits, and eligibility conditions | Using a coupon to produce a negative payable total |
| Added/subtracted amounts use the same currency only | Check currency and scale at system boundaries | Treating USD and VND as the same unit |
| Charge is bound to a confirmed quote version | Reconcile order, quote version, currency, and amount | Altering a quote or paying with a stale quote |
| Total completed and reserved refunds do not exceed refundable amount | Check persisted data and outbound payment gateway calls | Two refund requests consuming the same balance |
| One payment/refund intent produces only one financial effect | Retry, timeout, duplicate callbacks, and verify effect count | Charging or refunding twice |
| Only an authorized principal can create adjustments | Send requests using another user's order, wallet, or coupon | Calculating money accurately on an unauthorized target object |

Not every system shares the same formulas. For example, a free order may have a total of 0; an e-wallet may allow a negative balance up to a separate credit limit. Tests must express specific invariants rather than blindly enforcing `total > 0` or `balance >= 0` across every model.

## 2. Write a calculation specification clear enough to build an oracle

An **oracle** is the basis for determining the correct result. An oracle can be an approved spreadsheet, a hand-calculated example, or an independent reference model. Do not use the output of the function under test itself as the expected value.

### 2.1. Illustrative contract for a quote

To keep the example easy to verify, the quote below has only one item type, with no shipping fees or currency conversion:

| Component | Illustrative rule |
|---|---|
| Currency | VND; the system uses scale 0 |
| Unit price `P` | Positive integer; retrieved from a server-trusted pricing source |
| Quantity `q` | Integer from 1 to 100 |
| Item subtotal `S` | `P × q`, not exceeding 1,000,000,000 VND |
| Discount rate `r` | Within `[0; 0.50]` |
| Percentage discount `Dp` | Round `S × r` to scale 0 using `HALF_UP` |
| Fixed discount `Df` | Non-negative integer, applied after `Dp` |
| Tax base `B` | `S − Dp − Df`; reject if negative |
| Tax rate `t` | Within `[0; 1]`, configured on the server |
| Tax `T` | Round `B × t` to scale 0 using `HALF_UP` |
| Total payable `A` | `B + T`, not exceeding 1,000,000,000 VND |

Rates are represented as fractions of 1: `0.10` means 10%, not `10`. A value represented as `250.00` can still be normalized to 250 without losing precision; `250.01` must be rejected under this scale-0 contract.

Monetary inputs are accepted via an exact decimal type. Use `new BigDecimal("0.10")` in Java; avoid constructing monetary values from `double`, such as `new BigDecimal(0.1)`. The API must also limit input string length and precision to prevent a huge numeric string from consuming resources before business limits are checked.

### 2.2. Golden example checking every component

Given `P = 199,999`, `q = 3`, `r = 0.10`, `Df = 20,000`, `t = 0.08`:

| Step | Calculation | Result (VND) |
|---|---|---:|
| Item subtotal | `199999 × 3` | 599,997 |
| Percentage discount | `round(599997 × 0.10)` | 60,000 |
| Fixed discount | Per allowed promotion | 20,000 |
| Tax base | `599997 − 60000 − 20000` | 519,997 |
| Tax | `round(519997 × 0.08)` | 41,600 |
| Total payable | `519997 + 41600` | 561,597 |

If you only assert the final total, two offsetting bugs can mask each other. Tests should assert subtotal, each discount type, tax base, tax, and total, while also verifying that they are persisted and used consistently during payment.

### 2.3. Rounding decisions are part of policy

Suppose two line items each have a tax base of 5 VND and an illustrative tax rate of 10%:

- Rounding tax per line item with `HALF_UP`: `round(0.5) + round(0.5) = 2` VND.
- Aggregating tax base then rounding: `round((5 + 5) × 0.10) = 1` VND.

Both results can be valid under two different policies. A vulnerability arises when a customer can choose to split/merge carts to exploit an unintended policy, or when quoting, charging, and refunding components use two different methods.

Tests must cover points immediately below, exactly at, and immediately above rounding boundaries, such as raw results `0.49`, `0.50`, `0.51`. If multiple taxes or currencies exist, the test matrix must bind each case to its corresponding policy; do not apply a single global scale across all currencies.

## 3. Distribute tests where discrepancies can arise

| Test layer | What to prove | Example |
|---|---|---|
| Unit tests for pure calculation | Formulas, limits, and rounding are accurate | Discount before tax; reject negative tax base |
| Property-based | Invariants hold across many data combinations | Component sums match final total; cap not exceeded |
| Service/API | Price source, authorization, and state are protected | Client sending `unitPrice=1` still cannot alter price |
| Database integration | Commits, rollbacks, contention, and data constraints work properly | Two refund reservations do not exceed balance |
| Payment provider contract | Amount, currency, units, and retries are interpreted correctly | `1234` truly means 12.34 units for the selected currency |
| Selective end-to-end flows | Persisted outcomes hold across steps | Quote → capture → callback → partial refund |

Concentrate arithmetic cases in the fast-running layer. Use real integration tests for behaviors dependent on the database, transactions, and locking. Mocking a repository does not prove resistance to race conditions.

## 4. Java example: isolating pure calculation for testing

The following snippet illustrates the contract in Section 2 using Java 17 or later. It performs arithmetic only: the calling service must authenticate the user, fetch prices and rates from an authoritative source, verify promotion eligibility, and manage order state.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class PriceCalculator {
    private static final BigDecimal MAX_AMOUNT =
            new BigDecimal("1000000000");
    private static final BigDecimal MAX_DISCOUNT_RATE =
            new BigDecimal("0.50");

    public record Quote(
            BigDecimal subtotal,
            BigDecimal percentageDiscount,
            BigDecimal fixedDiscount,
            BigDecimal taxBase,
            BigDecimal tax,
            BigDecimal total) {}

    public static Quote quote(
            BigDecimal unitPrice,
            int quantity,
            BigDecimal discountRate,
            BigDecimal fixedDiscount,
            BigDecimal taxRate) {

        require(quantity >= 1 && quantity <= 100, "invalid quantity");
        BigDecimal price = wholeAmount(unitPrice);
        BigDecimal fixed = wholeAmount(fixedDiscount);
        require(price.signum() > 0, "unit price must be positive");
        require(fixed.signum() >= 0, "negative fixed discount");
        requireRate(discountRate, MAX_DISCOUNT_RATE);
        requireRate(taxRate, BigDecimal.ONE);

        BigDecimal subtotal = price.multiply(BigDecimal.valueOf(quantity));
        require(subtotal.compareTo(MAX_AMOUNT) <= 0, "subtotal exceeds limit");

        BigDecimal percentage = subtotal.multiply(discountRate)
                .setScale(0, RoundingMode.HALF_UP);
        BigDecimal base = subtotal.subtract(percentage).subtract(fixed);
        require(base.signum() >= 0, "discount exceeds subtotal");

        BigDecimal tax = base.multiply(taxRate)
                .setScale(0, RoundingMode.HALF_UP);
        BigDecimal total = base.add(tax);
        require(total.compareTo(MAX_AMOUNT) <= 0, "total exceeds limit");

        return new Quote(subtotal, percentage, fixed, base, tax, total);
    }

    private static BigDecimal wholeAmount(BigDecimal value) {
        return Objects.requireNonNull(value, "missing amount")
                .setScale(0, RoundingMode.UNNECESSARY);
    }

    private static void requireRate(BigDecimal rate, BigDecimal maximum) {
        Objects.requireNonNull(rate, "missing rate");
        require(rate.signum() >= 0 && rate.compareTo(maximum) <= 0,
                "rate out of range");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }
}
```

Do not silently fix invalid inputs by taking absolute values, clamping discounts to a cap, or converting negative totals to 0, unless policy explicitly requires that behavior. If the API needs to return stable business errors, map input errors to appropriate error codes at the API boundary; do not let exception details become an unintended public contract.

`BigDecimal` avoids binary representation errors, but does not automatically enforce scale, rounding mode, or business limits. If the system uses integers in minor units, add overflow tests for multiplication/addition and type conversions, such as using `Math.multiplyExact`, `Math.addExact`, or appropriate exact conversions.

## 5. Unit tests: use independent results and test boundaries

### 5.1. A JUnit 5 test suite

The tests below use fixed expected values derived from the contract. They do not call production tax or discount helpers to compute expected values.

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private static BigDecimal d(String text) {
        return new BigDecimal(text);
    }

    private static void assertMoney(String expected, BigDecimal actual) {
        assertEquals(0, d(expected).compareTo(actual),
                () -> "expected " + expected + " but got " + actual);
        assertEquals(0, actual.scale(), "VND output must use scale 0");
    }

    @Test
    void calculatesDiscountBeforeTax() {
        var quote = PriceCalculator.quote(
                d("199999"), 3, d("0.10"), d("20000"), d("0.08"));

        assertMoney("599997", quote.subtotal());
        assertMoney("60000", quote.percentageDiscount());
        assertMoney("20000", quote.fixedDiscount());
        assertMoney("519997", quote.taxBase());
        assertMoney("41600", quote.tax());
        assertMoney("561597", quote.total());
    }

    @Test
    void roundsHalfUpAtTheTaxBoundary() {
        var below = PriceCalculator.quote(
                d("49"), 1, d("0"), d("0"), d("0.01"));
        var tie = PriceCalculator.quote(
                d("50"), 1, d("0"), d("0"), d("0.01"));
        var above = PriceCalculator.quote(
                d("51"), 1, d("0"), d("0"), d("0.01"));

        assertMoney("0", below.tax());
        assertMoney("1", tie.tax());
        assertMoney("1", above.tax());
    }

    @Test
    void allowsAZeroTotalWhenDiscountExactlyCoversTheSubtotal() {
        var quote = PriceCalculator.quote(
                d("100"), 1, d("0.50"), d("50"), d("0.08"));

        assertMoney("0", quote.taxBase());
        assertMoney("0", quote.tax());
        assertMoney("0", quote.total());
    }

    @Test
    void rejectsDiscountBeyondTheRemainingSubtotal() {
        assertThrows(IllegalArgumentException.class, () ->
                PriceCalculator.quote(
                        d("100"), 1, d("0.50"), d("51"), d("0.08")));
    }

    @Test
    void rejectsFractionsOfVndInsteadOfSilentlyRoundingInput() {
        assertThrows(ArithmeticException.class, () ->
                PriceCalculator.quote(
                        d("100.01"), 1, d("0"), d("0"), d("0")));
    }

    @Test
    void checksTheFinalLimitAfterAddingTax() {
        var atLimit = PriceCalculator.quote(
                d("10000000"), 100, d("0"), d("0"), d("0"));
        assertMoney("1000000000", atLimit.total());

        assertThrows(IllegalArgumentException.class, () ->
                PriceCalculator.quote(
                        d("10000000"), 100, d("0"), d("0"), d("0.01")));
    }
}
```

`BigDecimal.equals` also compares scale, so `1.0` and `1.00` are not equal under that method. The tests here separate value comparison via `compareTo` from verifying output scale. With a custom `Money` type, define clearly whether equality includes currency and any normalization rules.

The code snippets are educational examples and do not claim that the test suite has been executed in a specific project. When integrating into an application, configure the Java version, JUnit, and dependencies for that project.

### 5.2. Minimum data matrix

| Group | Required data | Expectation |
|---|---|---|
| Quantity | `0`, `1`, `100`, `101`, negative | Only the valid range is accepted |
| Unit price | Negative, 0, smallest valid, fractional, near limit | Input fractions are not silently dropped |
| Discount rate | Negative, 0, `0.50`, greater than `0.50`, `10` instead of `0.10` | Enforces proper units and limits |
| Fixed discount | Negative, 0, equal to remainder, exceeding remainder by 1 VND | Never produces a negative tax base |
| Tax | Negative, 0, typical values, 1, greater than 1 | Matches the valid domain of the illustrative contract |
| Rounding point | Below half, exact half, above half | Correct mode for both discount and tax |
| Total amount | Exact cap; exceeding cap after multiply; exceeding cap after adding tax | Do not check unit price in isolation |
| Representation | `100`, `100.0`, `100.00`, `100.01` | Normalizes whole values, rejects true fractions |
| Currency | Valid currency, missing, unsupported, different from order currency | Never add/subtract across two units |
| Payload | Missing field, null, malformed string, overly long number | Controlled rejection before causing financial effects |

Currency, payload, and data source are outside the illustrative function; they must be tested at the corresponding API/service layer. Do not mark a requirement complete just because a function without those parameters passes its tests.

## 6. Property-based and metamorphic testing

### 6.1. Verify invariants across valid data domains

Property-based testing generates many inputs to uncover combinations that fixed examples have not covered. Under the illustrative contract, every successful quote must satisfy:

```text
subtotal = unitPrice × quantity
taxBase = subtotal − percentageDiscount − fixedDiscount
total = taxBase + tax
percentageDiscount >= 0
fixedDiscount >= 0
taxBase >= 0
tax >= 0
0 <= total <= MAX_AMOUNT
scale of all output amounts = 0
```

This test group proves consistency, not formula correctness: an implementation that always returns zeros can pass many weak invariants. It must be combined with golden examples and an independent oracle for formulas, calculation order, and rounding.

Generator design should have two groups:

1. **Intentionally valid inputs:** pick price, quantity, and rates; bound fixed discount to the remaining amount and keep total within the cap. These cases must produce a successful quote.
2. **Intentionally violating inputs:** create a specific violation or set of violations, such as discount exceeding by 1 VND or quantity exceeding the cap. These cases must be rejected without writing financial data.

Avoid filtering out almost all random data using `assume` conditions: the test suite may run slowly while testing very few useful cases. Increase probability around boundaries, small amounts, and rounding points. When a bug is found, save the seed and shrunk example as a fixed regression test.

### 6.2. Metamorphic relations hold only under clear conditions

Metamorphic testing checks relationships between two runs without needing to know every concrete result:

| Relation | Applicability condition | Assertion |
|---|---|---|
| Reordering line items does not change total | No order-dependent promotions and allocation has a deterministic rule | Same total and allocation by line identifier |
| Increasing fixed discount does not increase total | Price, tax, and policy held constant; both inputs valid | New total is less than or equal to old total |
| Equivalent representations yield the same value | Same currency; normalization preserves value | `100` and `100.00` produce the same quote |
| Retrying the same intent does not change outcome | Same key, principal, target object, and valid payload | Returns same resource, no extra financial effect |
| Full refund across multiple partial refunds matches refundable amount | Fixed allocation policy, no omitted non-refundable fees | Sum of refunded parts equals exact allowed amount |

Do not apply the following relations mechanically:

- **Doubling quantity always doubles total:** can be false due to rounding, discount caps, tiered pricing, or monetary limits.
- **Splitting one order into two keeps total unchanged:** can be false due to per-order fees, minimum discount thresholds, and order-level tax rounding.
- **Increasing tax strictly increases total:** due to rounding, total can remain constant over an interval; you can only require a non-decreasing relation when all other conditions remain fixed.
- **Every refund equals current unit price times quantity:** false if the price changed or the original transaction had different promotions, taxes, fees, and allocations.

A wrong property can force the development team to break a correct program into an incorrect one. Document applicability conditions directly alongside the property and have the policy owner confirm them.

## 7. API testing to prevent calculation tampering

### 7.1. Authoritative source for each value

Clients may send product selections, quantities, promotion codes, or quote IDs. The server must determine authoritative prices and verify eligibility to apply promotions. Fields sent by the client for display or reconciliation must not implicitly become billing values.

| Attack scenario | How to construct test | Expected observed outcome |
|---|---|---|
| Alter unit price/total | Send price 1 VND or `total` lower than quote | API rejects or uses server price per contract; persisted data and payment request hold the right amount |
| Alter discount/tax rate | Include unauthorized `discountRate`, `taxRate` | No unauthorized policy change occurs |
| Swap principal | User B uses A's `orderId`, `quoteId`, or personal coupon | Rejected; does not leak or alter A's financial outcome |
| Reuse quote | Use an expired, consumed, or cart-mismatched quote | Rejected or requires confirming a new quote per policy |
| Stack promotions | Apply two mutually exclusive codes via two endpoints or two orders | Only allowed combinations are committed |
| Bypass state | Refund an uncaptured order; edit line items after payment | Unauthorized state transitions are blocked |
| Switch currency | Keep numeric value while changing currency unit | Rejected; no payment request created with wrong currency |
| Tamper callback | Send success event with mismatched amount/currency/order | Does not mark as paid; records discrepancy for handling |

For callbacks, verify both event origin authentication and payload reconciliation. An event from a valid origin can still be bound to the wrong order in application logic. Do not assert only HTTP status: check order state, ledger entries, outbound call counts, and persisted data.

### 7.2. Quote consistency across time changes

Suppose a user views quote version 7 at 10:00, and the price list changes at 10:01. At confirmation, the system needs a clear policy: honor version 7 within its allowed validity window, or issue a new quote and require reconfirmation. Tests must not silently assume one policy over the other.

A test scenario should:

1. Create a quote with a known price version, promotion, and rounding policy.
2. Change pricing configuration or rates after quote creation.
3. Pay using the old quote both before and after expiration, using a controllable clock.
4. Inspect the actual captured amount and persisted version metadata.
5. Refund after configuration changes once more; verify the refund relies on the original transaction and locked-in refund policy.

Do not use the current price list to recalculate history if the contract requires honoring the accepted price. For mutable configurations, persist the versions and breakdowns needed to explain the captured amount.

## 8. Partial refunds: testing money conservation and remainders

### 8.1. Do not divide and round independently every time

Suppose a line item has 3 units and the total refundable amount for the line is 10 minor units. If each single-unit refund computes `round(10 / 3) = 3`, three refunds only total 9, leaving 1 unaccounted for.

An illustrative policy can use **cumulative refund total**. With `A` as the line's refundable amount, `N` as original quantity, and `k` as refunded quantity including the new request:

```text
F(k) = round(A × k / N), using the agreed rounding mode
New refund amount = F(k_new) − F(k_old)
0 <= k_old <= k_new <= N
```

With `A = 10`, `N = 3`, and `HALF_UP` rounding:

| Refund step | Cumulative refunded quantity | Cumulative refund total | Current step amount |
|---|---:|---:|---:|
| 1 | 1 | 3 | 3 |
| 2 | 2 | 7 | 4 |
| 3 | 3 | 10 | 3 |

This is one policy choice, not a mandatory formula for every store. Another system might allocate remainders to individual units at the time of sale. Whichever method is chosen, the rule must be deterministic, match the original transaction total, and never let users pick a favorable rounding mode per refund.

### 8.2. Required allocation tests

- Full line refund in one shot and across multiple partial refunds both reach the exact refundable total.
- Refunding 1 then 2 units, 2 then 1 units, and 1 unit at a time all follow the cumulative rule.
- The final refund absorbs the exact remainder without losing or creating a minor currency unit.
- Sum of discounts allocated to line items equals the order discount; same for tax and allocated fees.
- When lines have equal remainders, the tie-breaker for choosing which line receives the remainder is deterministic, such as by stable line ID.
- Changing database return order does not alter allocation if that order is not a business input.
- Changing current prices, coupons, or taxes does not change the refundable amount of an original transaction.
- Refund quantities that are 0, negative, exceed purchased quantity, or exceed remaining refundable quantity are handled per policy; no unauthorized funds are produced.
- Non-refundable fees, shipping refunds, and tax refunds have separate tests rather than assuming everything refunds proportionally.

If an allocated refund amount evaluates to 0, the system needs a rule to record the return without sending a 0-value refund command externally. Tests must separate return events from financial effects when those two events are not equivalent.

Do not read `k_old`, calculate money, and write `k_new` as two unprotected operations. Two concurrent requests could read the same stale value. Updating quantities, allocations, and refund reservations must follow the system's transaction/concurrency strategy together.

## 9. Concurrency, idempotency, and transactions

### 9.1. Testing over-refunding under concurrency

Let:

```text
R = total refundable amount per original transaction and policy
F = total successfully refunded amount
P = total amount reserved for requests without a final outcome yet
available = R − F − P
```

The invariants to maintain are `F >= 0`, `P >= 0`, and `F + P <= R`. A new refund request may only be reserved when the amount is valid and does not exceed `available` within the same update protection mechanism.

Integration test scenario with two distinct refund intents:

1. Prepare a transaction with `R = 100,000`, `F = 0`, `P = 0`.
2. Two valid clients concurrently request a refund of 70,000, using two different idempotency keys.
3. Synchronize both tasks right before the check/reservation step to create intentional contention.
4. Wait until both tasks reach an observable state and inspect committed data.
5. Only one request succeeds in reserving 70,000; the other must be rejected, wait and recheck, or receive an equivalent outcome per design. Total reserved and refunded money must never become 140,000.
6. Inspect outbound payment tasks: two 70,000 refunds must never be created for two invalid reservations.

If using row locks, do not place a barrier that forces two transactions to pass the same statement simultaneously when only one can hold the lock; that can cause a test-induced deadlock. Use two real connections/transactions and coordination points suited to the implementation. Concurrency testing with random `sleep` calls is often flaky and does not prove the contention path actually occurred.

Protection mechanisms may include row locking, optimistic locking with retries, or conditional updates. Tests should verify invariants and persisted results; the specific mechanism depends on the database and application design.

### 9.2. Idempotency matrix for monetary operations

| Case | What must be verified |
|---|---|
| Same key, same principal, same payload, sequential | Same resource/result per contract; only one financial effect |
| Same key and payload, concurrent | Durable uniqueness constraint prevents two independent executions |
| Same key but different amount, order, or currency | Rejected due to conflict; does not reuse outcome of a different intent |
| Same key but different user or tenant | Clear key scoping, never returns another party's data |
| Different key but same already-completed business intent | State and business constraints still prevent duplicate effects |
| Retry after timeout | Reads in-progress state or existing outcome; never assumes prior attempt failed |
| Key retention expired yet old request is resent | Original transaction constraints still protect against replay |

An idempotency key does not replace authorization or balance checks. Nor does it automatically prevent two requests with different keys from exceeding an aggregate limit. You must check business intent identity, resource state, and total-amount invariants.

### 9.3. Fault injection at transaction and external system boundaries

Database transactions do not automatically wrap payment gateways. Test the following failure points:

| Fault injection point | Safe state to prove |
|---|---|
| Before reservation commit | No reservation or external work is treated as accepted if transaction rolls back |
| After reservation commit, before worker runs | Persisted work can still be picked up and processed |
| Payment provider succeeds but response times out | Application holds indeterminate state and reconciles; does not release funds for immediate re-refund |
| Payment provider succeeds but local result write fails | Retry/reconciliation links to the prior result; no second refund is issued |
| Worker or callback receives the same event multiple times | Only one state transition and one financial effect recorded |
| Callback arrives out of order | Stale event does not revert a succeeded state back to pending or failed |
| Payment provider confirms final failure | Reservation is released exactly once per policy |

If using an outbox, verify the business record and outbox task commit together; replaying workers must remain safe. If the provider supports idempotency, verify the application reuses the exact key for the same intent across retries. If the external outcome is unknown, lookup/reconciliation must resolve that state before deciding to create a new command.

Do not assert "only one HTTP request" as a universal criterion across all retries. Multiple valid attempts can occur while only one actual charge or refund happens. Distinguish attempt count, external transaction count, and committed ledger/effect record count.

## 10. Contract tests at currency boundaries

Large discrepancies often occur when two systems interpret units differently. For example, a provider uses integers in minor units, while the application uses decimals in major units. For a currency with two decimal places under that contract, `12.34` must be sent as `1234`, not `12` or `123400`.

Contract tests must cover:

- Every supported currency and the provider's actual unit conversion table; never assume all currencies have two decimal places.
- Lossless round-trip conversion for valid inputs; rejecting unsupported precision instead of silently rounding in the adapter.
- Provider amount limits, data type limits, and integer conversion overflow errors.
- JSON/request bodies, database columns, and events preserving currency, required amount scale, and transaction identifiers.
- Payments/callbacks matching the expected order, amount, currency, and external transaction.
- Sign conventions: refunds may be represented by a separate operation with a positive amount rather than a negative amount. Test against the provider's actual contract.

Provider-specific values must come from the confirmed integration contract at implementation time. Fakes used in tests must reflect that contract; a fake that always returns success for any amount hides adapter bugs. Sandboxes are useful for integration checks, but cannot replace arithmetic oracles and active fault-injection integration tests.

## 11. Organizing test data and evaluating strength

### 11.1. Maintain an explainable golden example set

Each example should include policy code, currency, inputs, intermediate steps, and rationale. For example:

```text
caseId: VND_PERCENT_THEN_FIXED_THEN_TAX
policyVersion: example-v1
currency: VND
unitPrice: 199999
quantity: 3
discountRate: 0.10
fixedDiscount: 20000
taxRate: 0.08
expected:
  subtotal: 599997
  percentageDiscount: 60000
  taxBase: 519997
  tax: 41600
  total: 561597
reason: detect changes in discount and tax calculation order
```

When policy changes intentionally, add a new version and specify which transactions use which version. Do not bulk-edit expected values just to make tests green without explaining the business change. Keep regression tests for historical transactions that must continue processing under older policies.

### 11.2. Use hypothetical bugs to identify gaps

Evaluate the test suite by asking whether it catches the following erroneous changes:

- Switching `HALF_UP` to `DOWN` in discount or tax.
- Calculating tax on subtotal before subtracting discounts.
- Changing `>` to `>=` on a monetary cap, rejecting values exactly at the cap.
- Removing the total check after adding tax.
- Replacing server price with client-supplied price.
- Dropping the owner check on an order or coupon.
- Dropping uniqueness of a payment/refund intent.
- Removing atomic reservation conditions, letting two transactions spend the same balance.
- Treating timeout as final failure and releasing reservations prematurely.

This is mutation-testing thinking; a dedicated tool is not required to apply it. A good test must be able to fail for a meaningful bug. High code coverage that does not distinguish the changes above can still miss business logic vulnerabilities.

### 11.3. Keep tests deterministic and easy to investigate

- Fix the clock, policy version, exchange rates if applicable, and initial transaction state.
- Use exact decimals, avoiding arbitrary tolerances for monetary amounts that must match to the minor unit.
- Isolate data per test; use real transactions and separate connections in concurrency tests.
- For asynchronous processing, wait on a condition with a deadline; on failure, dump state for diagnosis instead of simply increasing wait time.
- Assertions should clearly print order/refund, currency, expected, actual, and policy version using appropriate mock/synthetic data.
- Inspect the response, committed data, pending reservations, and external effects.

## 12. Practice exercise and completion criteria

Given an order confirmation API and a refund API, execute the following in order:

1. Write the monetary contract: price source, currency, scale, discount order, tax, rounding, and limits.
2. Create at least one golden example with hand-calculated components; add cases at rounding boundaries and amount limits.
3. Write unit tests for pure calculation, along with one component-conservation property and one output-domain property.
4. Send requests altering price, altering rates, swapping order ownership, and using expired quotes; verify persisted state after each.
5. Refund a transaction across multiple parts, including cases that produce minor-unit remainders.
6. Run two refund requests with different keys whose sum exceeds the refundable amount; verify the invariant under contention.
7. Resend the same key sequentially and concurrently; try the same key with a different payload.
8. Inject a timeout after the payment provider succeeds; verify retries/reconciliation do not create duplicate funds.

The exercise is complete when there is evidence across all three layers: **policy-accurate calculation**, **controlled inputs and states**, and **financial effects neither duplicated nor exceeding limits under retries and concurrency**. Unresolved policies must be documented as open questions rather than masked with arbitrary expected values.
