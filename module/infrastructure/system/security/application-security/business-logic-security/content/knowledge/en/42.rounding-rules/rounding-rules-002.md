# Rounding point: determining the exact timing of monetary rounding

## 1. Where rounding occurs is also a business rule

The *rounding point* is the stage in a processing pipeline where a value is converted to the specified monetary subdivision. This may happen when finalizing a line item price, computing an order's total discount, determining tax, calculating fees, or booking a payment amount.

In the **Rounding Rules** chapter, what needs protection is not just choosing a mode like `HALF_UP`. The backend must also define **which value is rounded, at what level, before or after which calculation, and which result becomes the official monetary obligation**.

Consider a hypothetical currency **U** whose smallest accounting unit is **0.01 U**. All rates and calculations in this article are illustrative policies and do not represent tax, accounting, or payment regulations of any jurisdiction.

There are three line items, each with a taxable base of `0.05 U`. The illustrative tax rate is `10%`, rounded to two decimal places with `HALF_UP`:

~~~text
Calculate and round tax per line:
  round(0.05 × 10%) = round(0.005) = 0.01
  Total tax = 0.01 + 0.01 + 0.01 = 0.03 U

Calculate tax on the invoice total:
  round((0.05 + 0.05 + 0.05) × 10%)
  = round(0.015)
  = 0.02 U
~~~

Same data and same rounding mode, yet different rounding points produce two different results. Either method can be valid if it is the policy selected for that business process. Bugs arise when components mix the two methods or allow callers to pick whichever favors them.

In business logic security, small differences can become an abuse vector when repeated across thousands of line splits, payment splits, currency conversions, or refunds. A discrepancy of even one smallest unit can still violate a business invariant.

## 2. Distinguishing precision, subdivision, mode, and rounding point

### 2.1. Four distinct concepts

| Concept | Question to answer | Example |
|---|---|---|
| Calculation precision | How much information must be kept in intermediate calculations? | Keep unit price `1.005 U` to multiply by quantity |
| Accounting subdivision, or quantum | Which unit must official amounts be a multiple of? | `0.01 U` |
| Rounding mode | Which value is chosen when the exact number falls between two steps? | `HALF_UP`, `HALF_EVEN`, or another rule |
| Rounding point | At which business step is rounding performed? | After summing tax for the entire invoice |

Scale is the number of digits after the decimal point in a numerical representation. A scale of two can represent a `0.01` step, but does not by itself express a rule requiring cash settlement in `0.05` increments. When the quantum is not a power of ten, calling `setScale` alone is insufficient.

Subdivisions used for display, accounting, and cash settlement can also differ. When multiple subdivisions exist, give each its own name and application point, such as accounting total and cash total. Never silently overwrite one value with another.

### 2.2. Having the same mode is not enough

With a high-precision unit price of `1.005 U` and a quantity of three:

~~~text
Round unit price first:
  round(1.005) × 3 = 1.01 × 3 = 3.03 U

Multiply by quantity then round the line:
  round(1.005 × 3) = round(3.015) = 3.02 U
~~~

If the product model allows official unit prices to have three decimal places, truncating the unit price to two digits when reading a request is a policy change, not mere input sanitization.

If the product only accepts unit prices in `0.01 U` increments, the backend should reject invalid prices or route through a defined pricing flow. Do not arbitrarily round input and treat it as the price the user confirmed.

### 2.3. Using exact decimals does not automatically fix the rounding point

`BigDecimal` avoids many binary floating-point representation errors, yet can still yield wrong business results if `setScale` is called too early or at the wrong level.

Risky example:

~~~java
// Wrong if policy requires calculating tax on the invoice total.
BigDecimal tax = lines.stream()
        .map(line -> line.taxableBase()
                .multiply(taxRate)
                .setScale(2, RoundingMode.HALF_UP))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

The snippet has no syntax error. What must be verified is whether policy specifies per-line or per-invoice tax.

Avoid constructing monetary amounts with `new BigDecimal(0.1)` because the `double` value already carries a binary approximation before conversion. For decimal inputs, parse from validated strings or from integer representations in an appropriate smallest unit.

## 3. Invariants to protect

### 3.1. One policy applied consistently

A monetary outcome must be computed under a defined policy version, comprising at least:

~~~text
Currency unit and quantum.
Rounding mode per component.
Application level: item unit, line, tax group, order, or operation.
Order of discounts, fees, taxes, and currency conversions.
Rounding point for each component.
Remainder allocation rules.
Refund or reversal rules.
~~~

Do not let frontend, backend, workers, and payment systems make conflicting assumptions. Even sharing a single math helper is insufficient if parties call that helper at different points.

### 3.2. Clients must not decide economic boundaries

Callers can request a quantity to purchase or return items, but the backend must determine the authoritative business objects: orders, line items, fee items, payment attempts, or original transactions.

If a fee applies per order, letting the client submit that order across multiple requests must not automatically create multiple independent fee scopes. If the fee genuinely applies per payment transaction, splitting into multiple payments may be valid and yield a different result. Policy must state clearly which scope applies.

Do not impose split invariance across every product. A difference becomes a security vulnerability only when it violates the boundary or condition chosen by the product.

### 3.3. Sum of parts must match the finalized total

Within the same currency:

~~~text
Sum of discounts allocated to lines = order discount.
Sum of taxes allocated to lines = finalized tax of group or invoice.
Sum of payable parts = approved payment total.
Sum of successful refunds does not exceed original refundable entitlement.
~~~

Components may follow different rules, yet once finalized they must reconcile. Never discard remainders or add one smallest unit to every line just to make numbers look valid.

If full refund of an amount is allowed, the sum of refunds must reach the exact refundable amount when fully refunded. Merely guaranteeing "no over-refund" while perpetually withholding a non-policy remainder is also a bug.

### 3.4. Repeatability must be stable

Identical immutable business inputs and the same policy version must yield identical official results, independent of request order, line iteration order, or retry count.

An accepted quote must not be recalculated under a new policy to alter the committed amount. Refunds or reconciliations must reference stored original values.

### 3.5. Permissions and state must still be checked

Calculating the right amount does not grant authority to collect or refund money. The backend must still enforce object-level permissions, approvals, payment state, and corresponding limits.

A `0.01 U` refund request can still be abuse if the caller lacks permission on the original transaction or reuses the same return event multiple times.

## 4. Commonly confused rounding points

### 4.1. Before versus after addition

Let `R(x)` denote rounding to the chosen quantum. In general:

~~~text
R(a) + R(b) does not necessarily equal R(a + b).
~~~

With `HALF_UP` to `0.01 U`:

~~~text
R(0.005) + R(0.005) = 0.02
R(0.005 + 0.005)   = 0.01
~~~

Consequently, moving `setScale` from after `sum` into `map` can alter prices even when the author believes they are merely refactoring.

### 4.2. Per item unit versus per line item

A line with quantity three can be calculated as exact unit price times three, then rounded. If the frontend splits this into three separate lines and the backend rounds per line, the result can differ.

If policy is based on server-constructed business lines, do not let client JSON grouping create three new rounding boundaries. Define when lines with the same product and pricing terms must be merged or evaluated in the same group.

Do not mechanically merge lines that genuinely have different conditions, such as different tax rates, promotions, sellers, or price versions. A line's economic identity must be established before pricing.

### 4.3. Before versus after discount

For example, three item units priced at `0.05 U`, with a `10%` discount:

~~~text
Group-level discount:
  gross = 0.15
  discount = R(0.15 × 10%) = R(0.015) = 0.02
  net = 0.13 U

Per-unit discount:
  discountPerUnit = R(0.05 × 10%) = 0.01
  totalDiscount = 0.03
  net = 0.12 U
~~~

Both calculations use `HALF_UP`. If the promotion is defined at order level, allowing line splitting to obtain a `0.03` discount instead of `0.02` is a business logic bypass.

### 4.4. Which scope does the fee apply to?

An illustrative fee of `1%` of the amount, rounded with `HALF_UP`:

~~~text
One fee scope of 0.50 U:
  R(0.50 × 1%) = R(0.005) = 0.01 U

Two separate scopes of 0.25 U each:
  R(0.25 × 1%) + R(0.25 × 1%) = 0.00 U
~~~

If the right scope is the order, splitting payment requests should not make the order fee disappear. If the right scope is per payment, the product must accept the difference or define additional rules such as a minimum fee. Do not hardcode a minimum fee in code just to mask a scope-identification bug.

### 4.5. Currency conversion and double rounding

Suppose an intermediate value is `1.0049`:

~~~text
Direct rounding to two digits:
  R2(1.0049) = 1.00

Round to three digits then two digits:
  R2(R3(1.0049)) = R2(1.005) = 1.01
~~~

This is a double rounding bug across different subdivisions. Whenever monetary calculations require division or foreign exchange conversion, specify intermediate precision and final booking points. An arbitrary number of guard digits is not enough to prove correctness for all inputs.

For rates representable exactly as numerator and denominator, rational arithmetic or arbitrary-precision integers can decide rounding directly at the required boundary. If fixed-precision decimal division is used, specify and evaluate the error margin across the supported data range.

Do not repeatedly convert back and forth between official booking money and display numbers within a processing pipeline. Values rounded for display should never become new inputs to pricing.


## 5. Turning rounding points into a verifiable policy

### 5.1. Describe each boundary using business data

An illustrative policy for currency U, one tax group, and discount-eligible lines:

| Step | Input | Rounding point | Official outcome |
|---|---|---|---|
| Raw line price | Exact unit price × quantity | Unrounded | Intermediate value |
| Sum raw line prices | All lines in pricing group | Finalize gross total at `0.01 U` | `gross` |
| Order discount | `gross × discountRate` | Round at order total discount | `discount` |
| Tax base | `gross - discount` | No unnecessary rounding | `net` |
| Tax calculation | `net × taxRate` | Round at group tax total | `tax` |
| Payable total | `net + tax` | Already a sum of official amounts | `payable` |
| Allocation | Finalized totals and eligible weights | Allocate remainders deterministically | Per-line components |

This is a chosen illustrative policy. Do not infer that actual tax must always be calculated on the invoice total or always after discounts. With multiple tax groups, sellers, or fee types, each group has its own predefined scope and order.

The table also shows that "round only at the very end of everything" is not a universal answer. Whenever a discount or tax is an independently finalized monetary obligation, it needs its own rounding point. What matters is that those points are named, scoped, and versioned.

### 5.2. Complete worked example

Suppose three lines A, B, and C, each `0.05 U`, order-level discount `10%`, group-level tax `10%`, all using `HALF_UP`:

~~~text
gross    = R(0.05 + 0.05 + 0.05) = 0.15
discount = R(0.15 × 10%)         = 0.02
net      = 0.15 - 0.02          = 0.13
tax      = R(0.13 × 10%)         = 0.01
payable  = 0.13 + 0.01          = 0.14 U
~~~

After finalizing the total, allocate the `0.02` discount proportionally by line price weight. All three lines have equal weight, so the remainder is prioritized by server-established stable line ID order. The discount allocation is A `0.01`, B `0.01`, C `0.00`.

The `0.01` tax is allocated by post-discount base. C has the largest base and therefore receives the remaining tax unit in this example:

| Line | Gross | Allocated discount | Net | Allocated tax | Payable |
|---|---:|---:|---:|---:|---:|
| A | 0.05 | 0.01 | 0.04 | 0.00 | 0.04 |
| B | 0.05 | 0.01 | 0.04 | 0.00 | 0.04 |
| C | 0.05 | 0.00 | 0.05 | 0.01 | 0.06 |
| Total | 0.15 | 0.02 | 0.13 | 0.01 | 0.14 |

This is allocation of a finalized total, not independent per-line tax calculation forcing their sum to alter the `0.01` result.

When per-line refunds or reconciliation are needed, these allocated figures are critical business data. Do not discard them and recalculate from current rates.

### 5.3. Recording calculation evidence

A quote or pricing snapshot can store:

~~~text
pricingSnapshotId
tenantId
orderId
currency
quantum
pricingPolicyVersion
lineInputs or immutable reference to inputs
gross
discount
net
tax
fees
payable
allocatedComponentsByLine
allocationRuleVersion
createdAt
status
~~~

It must be possible to trace the exact prices, rates, and promotional conditions used. A single integer total is insufficient to explain why refunding one line returns a specific amount.

Do not use a single `roundingMode` field if components have different rules. Likewise, do not let clients pass `roundingPoint=PER_LINE` and override backend policy.

## 6. Java illustration of a pricing pipeline with explicit rounding points

The following snippet illustrates the policy from the previous section: same currency U, one tax group, no fees, and no external subsidies. Intermediate multiplications and additions use exact decimal arithmetic; rounding appears only at named boundaries.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

record PriceLine(
        String lineId,
        BigDecimal unitPrice,
        long quantity) {}

record PricingPolicy(
        String version,
        int settlementScale,
        RoundingMode grossMode,
        RoundingMode discountMode,
        RoundingMode taxMode) {}

record QuoteTotals(
        BigDecimal gross,
        BigDecimal discount,
        BigDecimal net,
        BigDecimal tax,
        BigDecimal payable,
        String policyVersion) {}

QuoteTotals calculateOrder(
        List<PriceLine> lines,
        BigDecimal discountRate,
        BigDecimal taxRate,
        PricingPolicy policy) {

    if (discountRate.signum() < 0
            || discountRate.compareTo(BigDecimal.ONE) > 0
            || taxRate.signum() < 0) {
        throw new IllegalArgumentException("Invalid rate");
    }

    BigDecimal rawGross = BigDecimal.ZERO;

    for (PriceLine line : lines) {
        if (line.quantity() <= 0 || line.unitPrice().signum() < 0) {
            throw new IllegalArgumentException("Invalid line");
        }

        // Do not round unit price or line before summing.
        BigDecimal rawLine = line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity()));

        rawGross = rawGross.add(rawLine);
    }

    // Boundary 1: finalize item gross total.
    BigDecimal gross = rawGross.setScale(
            policy.settlementScale(), policy.grossMode());

    // Boundary 2: finalize order discount total.
    BigDecimal discount = gross.multiply(discountRate).setScale(
            policy.settlementScale(), policy.discountMode());

    // Both operands are already in official units.
    BigDecimal net = gross.subtract(discount);

    // Boundary 3: finalize group tax.
    BigDecimal tax = net.multiply(taxRate).setScale(
            policy.settlementScale(), policy.taxMode());

    BigDecimal payable = net.add(tax);

    return new QuoteTotals(
            gross, discount, net, tax, payable, policy.version());
}
~~~

Illustrative policy selected by the backend:

~~~java
PricingPolicy policy = new PricingPolicy(
        "U_ORDER_V1",
        2,
        RoundingMode.HALF_UP,
        RoundingMode.HALF_UP,
        RoundingMode.HALF_UP);
~~~

This snippet omits null checks, object authorization, allocation, quote persistence, limits, and transactions. Production input layers must also bound line counts, digit counts, input scale, item quantities, and amount ranges. `BigDecimal` does not by itself stop a request from triggering excessive computation or exceeding database column precision.

The key point to observe is the placement of `setScale`. Moving it inside the loop, adding it to `unitPrice`, or rounding `discountRate` before multiplying can all change the meaning of the policy.

If an input is required to already be an official amount at scale two, `setScale(2, RoundingMode.UNNECESSARY)` can verify that conversion requires no rounding. `UNNECESSARY` is not a money-saving rounding mode; it throws an error if conversion would lose value.

If the quantum is `0.05`, this example is insufficient. You must convert to quantum units, choose a multiple according to the specified mode, and convert back without intermediate rounding error. Never change `settlementScale` to a different number and expect `0.05` increments.

A useful technical invariant of direct rounding to the same quantum is `R(R(x)) = R(x)` under the same policy. However, it does not protect against rounding across two different quanta or feeding already finalized numbers back into a new pricing pipeline.

## 7. Allocating remainders without creating or losing money

### 7.1. Why allocate separately?

Suppose a finalized discount is `0.02 U` and must be split equally across three lines:

~~~text
Ideal share per line = 0.02 / 3 = 0.006666... U

Independent rounding per share with HALF_UP:
  0.01 + 0.01 + 0.01 = 0.03 U
~~~

The result exceeds the total discount by one smallest unit. Rounding each share with `DOWN` produces a sum of zero instead. A sum-constrained allocation rule is required.

### 7.2. Largest remainder method

For a non-negative total `A` represented as an **integer number of smallest units**, non-negative weights `w_i`, and `W = sum(w_i) > 0`:

~~~text
Ideal share:          A × w_i / W
Initial integer part: b_i = floor(A × w_i / W)
Numerator remainder:  r_i = (A × w_i) mod W
Remaining units:      L = A - sum(b_i)
~~~

Then:

1. Assign each line its integer part `b_i`.
2. Sort lines by `r_i` descending.
3. If remainders tie, use a stable line key determined by the server.
4. Add one smallest unit to the first `L` eligible lines.

Numerator arithmetic should use an integer type with sufficient range, such as `BigInteger`, or appropriate overflow checks. Finite decimal weights can be scaled to a common exact integer unit before allocation, subject to validated bounds.

You do not need to truncate `1/3` to a few decimal digits and compare approximate remainders. Comparing numerator remainders with a common denominator `W` avoids discrepancies from arbitrary precision limits.

For example, a `0.02 U` discount corresponds to `A = 2` smallest units, with line weights `5, 5, 5`:

~~~text
W = 15
A × w_i = 10 for each line
b_i = 0 for each line
r_i = 10 for each line
L = 2

After tie-breaking by ID:
  A receives 1 unit = 0.01 U
  B receives 1 unit = 0.01 U
  C receives 0 units = 0.00 U
~~~

For tax `0.01 U` and net weights `4, 4, 5`, the largest remainder belongs to C, so C receives `0.01 U`.

### 7.3. Constraints and stability

Allocate only to eligible lines. Non-taxable or non-discountable lines must not receive remainders for that component.

If per-line caps exist, the algorithm must handle caps during allocation or redistribute across remaining eligible lines. Do not allocate first and then truncate capped lines while losing the remainder, as the sum will no longer match.

Avoid breaking ties using request array position or any client-controlled order. If callers can reorder lines to get an extra discount unit on items they intend to keep while returning others, that rule becomes an advantage-farming tool.

A stable key also does not by itself stop callers from creating new lines to manipulate outcomes. Line scope and allocated groups must still rely on authoritative business identities. If line selection significantly affects pricing or refunds, the product must evaluate that policy explicitly.

Persist the allocation result alongside the snapshot. On retry, do not re-allocate based on a different query order. For partial refunds or reversals, reference the original allocation or defined cumulative rule.

For negative amounts, do not blindly reuse the floor formula for non-negative values. If the operation reverses a booked entry, prefer reversing the exact stored amount. If a new negative total must be allocated, define sign and tie-breaking rules explicitly; you may allocate absolute values and restore signs when policy requires symmetry.

## 8. Pricing, approval, and booking must use the same result

A reference flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Pricing Service
    participant D as Database
    C->>P: Purchase intent and valid lines
    P->>P: Determine scope, policy, rounding points
    P->>D: Persist immutable price & allocation snapshot
    P-->>C: Quote ID and finalized total
    C->>P: Confirm quote + idempotency key
    P->>D: Begin transaction and lock related data
    P->>P: Verify permissions, state, approval, expiration
    P->>D: Book money per snapshot, consume grant, write ledger
    P->>D: Commit all changes
    P-->>C: Committed result
~~~

Clients may send an expected amount for confirmation, but the backend must reconcile it against the finalized figure. Never debit `clientTotal` while the ledger, invoice, or gateway uses a different total.

If prices, quantities, or promotional conditions change before acceptance, create a new version or quote per product workflow. Approvals bound to an old amount and object must not automatically apply to new contents.

Within the booking transaction, balances, order status, limits, and the ledger must jointly satisfy invariants. Never treat a "calculated" status as proof that a charge never occurred.

Idempotency ensures the same command does not trigger additional charges or refunds. The fingerprint must cover the quote or snapshot and command-affecting fields. Same key with a different quote must be treated as a conflict per policy.

Retries after a command has committed return the old result rather than recalculating amounts using a new price list or rounding mode. If the command has not yet committed, retries must continue enforcing current permissions, state, and snapshot validity.

Business constraints must also exist beyond the request key—for example, a single full capture tied to one payment for the order. Using a new idempotency key must not open an extra rounding boundary or an unauthorized payout.


## 9. Partial refunds: do not create a new rounding point per request

### 9.1. Independent recalculation bug

Suppose a group of three identical item units has a finalized refundable total of `0.05 U`. A buggy calculation is:

~~~text
Each single-unit refund:
  R(0.05 / 3) = 0.02 U

Three independent refunds:
  0.02 + 0.02 + 0.02 = 0.06 U
~~~

No single division was wrong under the chosen mode. The bug is that each request created an independent rounding point unconstrained by the original transaction's total refundable entitlement.

Simply adding "each refund cannot exceed the payment amount" is also insufficient. All three `0.02` refunds are less than `0.05`. You must track cumulative refunded amounts and amounts reserved for in-flight refund commands whose outcome is unknown.

### 9.2. Two ways to preserve the total

**Approach 1: use the original allocation.** If the transaction stored refundable entitlements per line or per unit, refund according to those exact shares, with rules for remainders and non-refundable components. Do not recalculate from current unit prices.

**Approach 2: use cumulative refundable entitlement.** For `N` identical units, total refundable `P`, and `k` total accepted returned units:

~~~text
E(k) = R(P × k / N)
refundDelta = E(k_new) - E(k_old)
~~~

`E(k)` is the cumulative entitlement, not the individual request's amount. With `P = 0.05 U`, `N = 3`, rounded `HALF_UP`:

| Total returned units k | Cumulative entitlement E(k) | Incremental refund |
|---|---:|---:|
| 0 | 0.00 | 0.00 |
| 1 | 0.02 | 0.02 |
| 2 | 0.03 | 0.01 |
| 3 | 0.05 | 0.02 |

The incremental refunds sum to `0.05 U`. Taking the difference between two cumulative values ensures the parts add up to the final entitlement.

`P × k / N` should be evaluated as an exact ratio up to the required rounding point rather than truncating `P / N` first and multiplying back.

This formula only models units sharing identical entitlements and policies. For items with differing prices, item-specific coupons, different tax groups, or non-refundable fees, rely on respective weights, components, and original allocations. Never divide the entire order total evenly across all items.

### 9.3. Atomic updates to refund entitlement

The refund workflow must protect concurrently:

~~~text
Original transaction identity and permissions.
Returned, unreturned, and in-progress item units or quantities.
Refundable amount per component.
Successfully refunded amount.
Amount reserved for pending refund commands.
Command identity to prevent duplicate execution.
~~~

Two requests both reading `k_old = 0` and both granting the first unit's refund can break the total. Lock or conditionally update refund data and related entitlements within the same transaction.

Retrying a request must not increment `k` again. If individual item units have distinct identities, enforce constraints so the same unit cannot be returned or refunded multiple times.

When calling an external payment system, a timeout does not prove the refund failed. Entitlement reserved for an unresolved command must not be released automatically so a new request can collect again. Reconcile or resume using the same command identity.

### 9.4. Reversing a transaction is not recalculating a negative number

A proper reversal generally reverses the exact official booked amount within policy limits. Do not take the raw initial input, negate it, and re-round to derive the reversal amount.

For example, with `CEILING` to two decimal places:

~~~text
CEILING( 0.005) = 0.01
CEILING(-0.005) = 0.00
~~~

Thus, recalculating from a negative number fails to reverse the collected `0.01`. `CEILING` rounds toward positive infinity; it does not mean always increasing absolute magnitude. Similarly, `FLOOR` and `DOWN` behave differently on negative numbers.

If the business action is a full reversal of a `+0.01 U` entry, the offsetting entry must reflect `-0.01 U` per the system's ledger model rather than computing `CEILING(-0.005)`. For partial refunds, apply the established refund entitlement and original allocation.

## 10. Ledger, reconciliation, and rounding differences

### 10.1. Official ledgers must use finalized amounts

If the ledger posts in `0.01 U` units, official entries must be representable in that unit. Intermediate values like `0.005 U` may be stored as calculation evidence, but must not be arbitrarily written into balance columns that only support hundredths of U.

In a simple model without external funding, in a single currency with separate components:

~~~text
Total buyer debit
  = seller receivable
  + tax obligation
  + earned fee
  + policy-defined adjustment
~~~

Using the Section 5 example without separate fees or adjustments:

~~~text
0.14 U = 0.13 U + 0.01 U
~~~

When multiple parties, fees, taxes, subsidies, or clearing accounts are involved, the equation must include all such components accurately. Never sum amounts in different currencies directly to claim the ledger is balanced.

### 10.2. Calculation deltas and adjustment entries are two different things

You can store:

~~~text
rawAmount
roundedAmount
roundingDelta = roundedAmount - rawAmount
roundingPoint
roundingMode
quantum
policyVersion
businessReference
~~~

`roundingDelta` can be smaller than the quantum, making it appropriate for high-precision calculation explanation records. It is not by default an independently postable monetary amount.

If the product defines an official rounding adjustment, that entry must be representable in accounting units, with a clear source, sign rule, and appropriate offsetting account.

For example, invoice-level finalized tax is `0.02` whereas the sum of independently line-rounded taxes is `0.03`. Never collect `0.03` at the gateway, book `0.02` in the ledger, and dismiss `0.01` as negligible. Align rounding points, allocate properly, or apply a policy-authorized adjustment.

A "rounding" account is not a dumping ground for discrepancies caused by authorization bugs, double charges, or wrong pricing. Anomalous differences must be investigated, not legitimized via automated entries.

### 10.3. Database and gateway boundaries

Fixed-scale decimal columns or minor-unit conversion libraries can inadvertently introduce a new rounding point. Depending on the system, out-of-scale values may be rejected or silently coerced. The backend must not rely on implicit storage behavior to determine official amounts.

Before persisting or sending externally:

- Convert finalized amounts to transport representations via lossless conversions.
- Validate target integer ranges or column precision.
- Preserve currency and unit consistency.
- Reconcile the amount actually accepted by the provider against the original command.

In the scale-two example, `amount.movePointRight(2).longValueExact()` can convert a validated amount to integer minor units while detecting fractional remainders or overflow. Never substitute `longValue()` and silently truncate fractions.

This conversion applies to the scale-two model under discussion; do not hardcode 2 for all currencies or payment mechanisms.

## 11. Testing the way users might abuse the system

Tests must verify durable amounts, allocations, ledger entries, refund entitlements, command state, and idempotency outcomes. A successful response or an in-memory calculation does not prove invariants hold.

| Scenario | Result to prove |
|---|---|
| Three `0.05` lines, `10%` tax on group total, no discount | Tax is `0.02`, does not accidentally become `0.03` |
| Allowed unit price `1.005`, quantity three, finalized after total | Gross is `3.02`, not rounded early per unit to `3.03` |
| Discount and tax example from Section 5 | Gross `0.15`, discount `0.02`, net `0.13`, tax `0.01`, payable `0.14` |
| Splitting one line into equivalent lines within the same economic scope | Grants no extra benefit beyond server line-grouping policy |
| Two lines with different tax rates or pricing terms | Not wrongly merged just to reduce rounding variance |
| Reordering lines in the request | Totals and allocations remain unchanged if economic line identity is unchanged |
| Splitting an order across multiple payment requests | Does not bypass fees defined at the order level |
| Multiple quotes for the same intent | Each quote follows policy; confirmation cannot alter total with client data |
| Client sends favorable `roundingMode`, `scale`, or `clientTotal` | Does not alter backend monetary decisions |
| Value `1.0049` at two-digit boundary | Not intermediately rounded to `1.01` when policy requires direct rounding |
| Value at exact half-quantum | Outcome matches each component's mode, independent of library defaults |
| Allocating `0.02` across three equal weights | Parts sum to exactly `0.02`; stable tie-breaking |
| Line ineligible for promotion | Receives no discount remainder |
| Per-line capped allocation | Never exceeds cap, loses no remainder, preserves valid total |
| Refunding three units with total entitlement `0.05` | Total refunded is `0.05` when fully returned, never `0.06` |
| Two refund requests racing for remaining entitlement | Only valid portion accepted; entitlement updated atomically |
| Retrying committed refund or charge command | Returns prior result; creates no extra calculations or money postings |
| Using a new idempotency key to re-refund the same item unit | Grants no additional refund entitlement |
| Same key with altered snapshot or amount | Reports conflict; leaves prior command unchanged |
| Rounding policy changes after payment | Refunds, reversals, and reconciliation follow original entitlements under saved policy |
| Reversing an amount calculated with `CEILING` | Reverses exact booked amount rather than re-rounding negative raw input |
| Database column or adapter cannot hold the amount | Controlled rejection; no truncation or partial update |
| Request with excessive digits, scale, or quantity | Blocked by limits; prevents out-of-range computation |
| Ledger error after balance update statement | Transaction rolls back all related changes |
| Provider timeout on unresolved refund | Does not release entitlement for extra payouts before confirmation |
| Settlement quantum is `0.05` | Enforces exact quantum rules rather than treating scale two as sufficient |

For concurrency tests, coordinate transaction timing for concurrent reads or updates using barriers or equivalent test synchronization. Two sequential requests do not verify lost-update bugs.

Beyond specific examples, test the following properties on valid data within the model:

~~~text
Same inputs and policy version produce the same official monetary result.
Every finalized amount is a multiple of its corresponding quantum.
Sum of allocated parts equals the total to allocate.
Reordering list items does not change results when business identities stay intact.
Total refunded does not exceed original entitlement.
When all refundable parts are refunded, total refunded matches final entitlement.
Retries produce no additional monetary effects.
Every monetary movement traces to a snapshot and policy version.
~~~

Split or merge invariance should only be asserted where policy requires it. Do not write a property forcing per-payment fees to match per-order fees if they are genuinely distinct business rules.

Half-quantum boundaries, zero, numeric limits, and non-terminating divisions are key inputs. Negative values require dedicated rules for adjustments or reversals; do not extend a positive-transaction test suite simply by mechanically flipping signs.

## 12. Reading a money flow through rounding boundaries

When reviewing a business flow, trace:

~~~text
Inputs and economic line identity
    → application scope of prices, discounts, fees, and taxes
    → exact intermediate calculations
    → named, versioned monetary booking points
    → sum-preserving remainder allocation
    → quote and approval matching exact contents
    → atomic booking and deduplication
    → refunds, reversals, and reconciliation using original data
~~~

At every step, identify which transformations can lose fractional amounts. This includes divisions, formatting helpers, serializers, database columns, and payment adapters—not just obvious `setScale` calls.

A design that properly protects rounding points can explain **why rounding occurs at that step, over which scope, under which policy, and where the remainder goes**. Once those answers are persisted with the transaction, the system has a solid basis to prevent request splitting for unauthorized gain, over-refunding, or balance drift across components.
