# Rounding mode selection

## 1. Rounding is a business decision

In the **Rounding Rules** chapter, rounding mode selection determines which value is debited, credited, charged as a fee, or refunded when a calculation result does not fall exactly on a unit supported by the system. A discrepancy of a single small unit can accumulate across many transactions, or be exploited by splitting requests and choosing boundary-adjacent values.

A complete rounding policy is not just `HALF_UP` or `HALF_EVEN`. It must define:

```text
calculation type and business scope
currency code, booking unit, and quantization step
rounding mode
rounding point and calculation order
aggregation scope: per line, per order, or per period
remainder allocation method
policy version and input data
```

This lesson focuses on designing Java applications that process money. Specific rules from contracts, payment channels, or applicable obligations must be placed into controlled configuration; do not infer a single mandatory default mode for all products.

## 2. Separating scale, precision, and quantum

### 2.1. Scale: the number of decimal places to represent

For example, `12.34` has a scale of 2. If the booking policy supports a unit of `0.01`, a final monetary amount can be represented as an integer minor unit such as `1234`.

Scale must be obtained from the contract of the specific product and operation. Do not assume that every currency code, account, charge, and payout uses two decimal places. Stripe's documentation, for instance, describes minor units and several exceptions by currency and operation. See [Stripe: Supported currencies](https://docs.stripe.com/currencies).

### 2.2. Precision: total number of significant digits

Precision is not synonymous with the number of digits after the decimal point. Rounding to 2 significant digits can turn `123.45` into `120`, whereas rounding to 2 decimal places keeps `123.45`.

In Java, distinguish `MathContext` by precision from `setScale` by decimal places. If you inadvertently set a small precision for an intermediate multiplication, data may already be rounded before the final booking policy is applied.

### 2.3. Quantum: the allowed value step

A channel may require a step of `0.05` while the data still has a scale of 2. In that case, `1.03` has two decimal places but does not lie on a valid step.

Quantization formula for step `q > 0`:

```text
units = exact_amount / q
rounded_units = round units to an integer according to mode
booked_amount = rounded_units × q
```

With step `0.05` and `HALF_UP`, `1.03` becomes `1.05`, while `1.02` becomes `1.00`. Calling `setScale(2, ...)` alone does not enforce the `0.05` step rule.

API units, cash steps, and calculation precision can differ. Name and version each concept separately instead of combining them all into a single `decimalPlaces` field.

## 3. Rounding modes in Java

The following table uses exact decimal inputs and rounds to scale 2:

| Mode | Selection rule | `2.345` | `-2.345` |
| --- | --- | --- | --- |
| `UP` | Away from zero | `2.35` | `-2.35` |
| `DOWN` | Toward zero | `2.34` | `-2.34` |
| `CEILING` | Toward positive infinity | `2.35` | `-2.34` |
| `FLOOR` | Toward negative infinity | `2.34` | `-2.35` |
| `HALF_UP` | Nearest; ties away from zero | `2.35` | `-2.35` |
| `HALF_DOWN` | Nearest; ties toward zero | `2.34` | `-2.34` |
| `HALF_EVEN` | Nearest; ties to even last retained digit | `2.34` | `-2.34` |
| `UNNECESSARY` | Requires exact representation of result | Throws error | Throws error |

The names and semantics of these modes are specified in [Java SE 21: RoundingMode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html).

In the example `2.355`, `HALF_EVEN` yields `2.36` because the selected hundredths digit is 6. It does not mean every value ending in 5 is rounded down.

A "tie" is the case where a value lies exactly halfway between two allowed values. A number received from `double` may no longer lie exactly halfway even if it looks like it when displayed. Boundary test cases must be constructed from exact decimal strings.

### UNNECESSARY for checking representability

At scale 2, `2.3400` can be converted to `2.34` without changing its value; `UNNECESSARY` allows this case. `2.341` requires changing the value and is therefore rejected.

If an API contract also requires a string format with exactly two digits, validate the format separately. Arithmetic representability and input formatting rules are two different conditions.

## 4. Choosing a mode based on the specific obligation

No single mode solves every rule. A decision table can start as follows:

| Requirement type | Selection direction | Conditions to clarify |
| --- | --- | --- |
| Nearest rounding per contract | Choose an appropriate `HALF_*` mode | Tie-breaking rule, scale/quantum, and timing of application |
| Reduce bias when ties occur frequently | Consider `HALF_EVEN` | Data distribution, aggregation scope, and ability of users to choose inputs |
| Positive fee must be raised to a unit per policy | May need `CEILING` on positive magnitude | Money direction, minimum fee, fee cap, and refund handling |
| Booking allowed only with exact values | `UNNECESSARY` at the validation boundary | Which step computed the input according to policy |
| Reversing a booked entry | Reverse the exact booked minor units | Do not recalculate the original value and re-round with a new configuration |
| Allocating a finalized total | Sum-preserving allocation algorithm | Per-part mode, remainder handling order, and line identity |

`HALF_EVEN` can reduce tie-induced bias under suitable conditions. It does not by itself guarantee unbiased real-world data, nor does it prevent users from deliberately choosing favorable values. You must still protect aggregation scopes, fees, and business limits.

If a policy source requires a different rule, implement that exact rule and record the version. Do not substitute a mode considered "more reasonable" merely because a library uses it as a default.

### Clearly define who bears the rounding difference

When `booked_amount` differs from `exact_amount`, you must know whether the difference belongs to the buyer, seller, platform, or a rounding-difference handling account. Do not let this decision arise accidentally from one service using `FLOOR` and another using `HALF_UP`.

You can store:

```text
rounding_delta = booked_amount - exact_amount
```

The sign convention must be consistent and bound to the currency code. If the delta is smaller than the ledger booking unit, it may exist only as calculation evidence; accumulating or posting fractional amounts requires its own model.

## 5. Negative numbers, refunds, and posting direction

### 5.1. DOWN is not synonymous with FLOOR

For negative numbers, `DOWN` moves toward 0 while `FLOOR` moves toward negative infinity. `-2.345` becomes `-2.34` with `DOWN`, but `-2.35` with `FLOOR`.

Many systems store business amounts as positive magnitudes and use an operation type to indicate money direction. Other systems use signed numbers for ledger movements. Policy must specify which quantity is being rounded; do not infer "favorable to the recipient" solely from the mode name.

### 5.2. Reverse a booked amount using the booked value

Suppose the exact fee is `0.001` and the positive-fee policy uses `CEILING` to `0.01`, so `0.01` was collected.

To reverse the full collected fee, you must reverse the exact `0.01` per business rules. Taking `-0.001` and rounding with `CEILING` to two digits yields `0.00`; that operation does not cancel the recorded fee.

Therefore, the snapshot and minor units of the finalized transaction are critical inputs for refunds and reversals. Partial refunds require a dedicated allocation policy and cumulative totals that do not exceed the refundable allowance; do not re-apply the current pricing formula on each attempt while ignoring history.

### 5.3. Do not assume every mode is sign-symmetric

For nearest modes with symmetric tie-breaking rules, you can check `R(-x) = -R(x)` within the valid domain. For `CEILING` and `FLOOR`, the corresponding relation is `CEILING(-x) = -FLOOR(x)`.

Only assert properties appropriate to the chosen mode. A default test suite that requires every mode to be symmetric will misjudge an intentional design.

## 6. Choosing the rounding point and aggregation scope

### 6.1. Sum of rounded values can differ from rounding the sum

Suppose there are three lines, each with an exact value of `0.335`, using `HALF_UP` to scale 2:

```text
Rounding each line:
  0.335 -> 0.34
  0.335 -> 0.34
  0.335 -> 0.34
  Total = 1.02

Summing exact values then rounding the total:
  0.335 × 3 = 1.005
  1.005 -> 1.01
```

Both results may fit a particular contract, but they must not be swapped arbitrarily between services. If the finalized order total is `1.01`, allocating down to lines must preserve `1.01` rather than generating `1.02`.

Policy must explicitly state whether rounding occurs per line, per tax/fee group, per order, or per period. Using a single consistent mode can still yield different results if rounding points differ.

### 6.2. Avoid unintended intermediate rounding

For example, using `HALF_UP`:

```text
Directly to 2 digits:
  1.2449 -> 1.24

Through a 3-digit step then to 2 digits:
  1.2449 -> 1.245 -> 1.25
```

This is double rounding. Retain sufficient calculation precision up to the policy boundary instead of repeatedly forcing scale to match storage columns or display formats.

Some divisions require finite intermediate precision. In such cases, design the precision and error analysis so the final decision is reliable, or use rational representations or suitable algorithms. Do not arbitrarily pick a few intermediate digits and assume the final result always matches exact arithmetic.

### 6.3. Splitting requests can alter obligations

If the exact fee per part is `0.0049` and the system rounds each part down to `0.00` using a nearest mode, 100 parts can yield a total fee of 0. Meanwhile, calculating on the corresponding combined base and rounding once can yield a fee of `0.49`.

The difference is a vulnerability only when it violates the defined policy. If policy requires aggregation per order or per period, the system must prevent clients from using multiple requests, lines, or keys to alter that scope. Controls may include business group identifiers, published minimum fees, and atomically updated cumulative counters.

Do not arbitrarily change the mode upon noticing small requests. Rule adjustments must be versioned and applied consistently to the corresponding obligation.

## 7. Allocating remainders while preserving the total

When allocating a finalized total, you cannot simply round each share independently and discard the difference.

For example, splitting a total of 10 cents across three equally weighted lines:

```text
Ideal value: 3.333... cents per line
Take integer part: 3 + 3 + 3 = 9 cents
Remaining: 1 cent
Allocate remainder by stable rule: 4 + 3 + 3 = 10 cents
```

A common algorithm for positive shares is to take the integer floor in the smallest unit, then distribute the remainder by largest fractional part. When fractional parts tie, use a stable line key or published rule. Store the allocation result so partial refunds can reuse it.

A stable key only solves reproducibility. If clients can arbitrarily create extra lines or alter line identities to capture more remainder units, you still need to protect group structure and line creation permissions. Check the invariants:

```text
Sum of allocated shares = finalized total
Each share complies with the currency unit
No allocation to ineligible lines
Replaying with the same inputs and policy produces unchanged results
```

For negative values or groups containing both money directions, do not apply the positive-only algorithm verbatim. You may allocate magnitudes and then attach signs if policy permits, provided you prove the result preserves the total and per-line bounds.

## 8. Java code applying a versioned policy

The example below illustrates a quantizer using a policy from a trusted server-side registry. Currency domain limits, authorization, pricing formulas, and timing still belong to the calling business layer:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record RoundingPolicy(
        String id,
        int version,
        String currency,
        int scale,
        BigDecimal quantum,
        RoundingMode mode) {}

final class MoneyRounding {
    static BigDecimal apply(
            BigDecimal exact,
            String currency,
            RoundingPolicy policy) {
        Objects.requireNonNull(exact);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(policy.quantum());
        Objects.requireNonNull(policy.mode());

        if (!currency.equals(policy.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        if (policy.scale() < 0 || policy.scale() > 6) {
            throw new IllegalArgumentException("Unsupported scale");
        }
        if (policy.quantum().signum() <= 0) {
            throw new IllegalArgumentException("Invalid quantum");
        }

        // Quantum must be representable in the policy's minor units.
        policy.quantum()
                .movePointRight(policy.scale())
                .toBigIntegerExact();

        BigDecimal units = exact.divide(
                policy.quantum(), 0, policy.mode());
        return units.multiply(policy.quantum())
                .setScale(policy.scale(), RoundingMode.UNNECESSARY);
    }
}
```

The scale range `0..6` is only an example of the supported domain for this product, not a `BigDecimal` limit or a rule for all currencies. Policies must be validated when loading configuration, with valid currency codes, valid values, and allowed versions.

Division into whole quantum units is the intentional rounding point. The final `setScale(..., UNNECESSARY)` only verifies representation and does not silently introduce another rounding step.

Usage example:

```java
RoundingPolicy policy = new RoundingPolicy(
        "order-total-usd", 3, "USD", 2,
        new BigDecimal("0.01"), RoundingMode.HALF_EVEN);

BigDecimal exact = new BigDecimal("2.345");
BigDecimal booked = MoneyRounding.apply(exact, "USD", policy);
long bookedMinor = booked.movePointRight(policy.scale()).longValueExact();
// booked = 2.34; bookedMinor = 234
```

Scale, precision, division, and exact conversion operations are described in [Java SE 21: BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

### Checks that belong outside the quantizer

- Amounts originate from trusted pricing rules, not client-chosen prices.
- Input length, precision, exponent, and absolute value bounds are limited before expensive calculations.
- The sign of the value matches the business operation; charge APIs do not silently accept negative numbers.
- The quantized result lies within bounds, does not overflow integer types, and does not violate minimums.
- The policy is selected by business type, currency code, channel, and version, not by arbitrary user parameters.

If `UNNECESSARY`, `longValueExact()`, or range checks fail, do not catch the exception and retry with `DOWN` to "salvage" the transaction. Classify the cause: unrepresentable data, incompatible configuration, or result outside supported bounds.

## 9. Aligning rules across API, Java, database, and adapters

### 9.1. Avoid relying on per-layer default modes

A calculation can pass through frontend, Java services, databases, and providers. Identical `round` function names do not guarantee identical semantics.

For example, PostgreSQL `numeric` rounds ties away from 0. Therefore:

```sql
SELECT round(2.345::numeric, 2);
-- 2.35
```

Whereas Java with `HALF_EVEN` and scale 2 gives `2.34`. PostgreSQL can also round when a value is inserted into a `numeric` column with constrained scale. See [PostgreSQL 18: Numeric Types](https://www.postgresql.org/docs/18/datatype-numeric.html).

Do not let type coercion on storage choose the business outcome. One design approach is to store finalized amounts as integer minor units while storing calculation snapshots separately with appropriate precision. If using decimal columns, ensure inserted values are already in domain so no unintended rounding occurs.

### 9.2. Separate display from execution amounts

The UI can format amounts by locale, separators, and digit counts for readability. Display strings must not be fed back as authoritative billing inputs.

Clients should submit intents such as orders, quotes, or funding sources; the server determines the amount and policy. When user approval of an obligation is required, display the exact amount to be booked and bind approval to that snapshot.

At adapters, explicitly specify API units, limits, and rules per operation type. Do not habitually divide/multiply by 100 and let the provider adjust remainders. If both sides cannot represent the same amount, reject or follow a designed flow before creating external side effects.

### 9.3. Use a shared canonical dataset

Layers can share a test suite containing:

```text
policy_id, policy_version
currency, scale, quantum, mode, stage
exact_input and its constituent components
expected_booked_minor
expected_allocation if applicable
expected_failure when unrepresentable
```

Use the same dataset to verify pricing services, payment APIs, reconciliation jobs, and adapters. The goal is to test the contract, not merely call the exact same implementation function and assert it matches itself.

## 10. Binding policies to transactions and change permissions

### 10.1. Do not let clients choose a favorable mode

A payment request should not control `roundingMode`, scale, or aggregation formulas. The server selects the policy from verified facts such as product, currency, channel, and operation type.

Changing from `HALF_UP` to `DOWN` may be a single enum change yet alters obligations across many transactions. Permission to modify money configuration must be restricted, versioned, effective-dated, and approved appropriately for its impact.

Execution paths such as admin APIs, imports, batches, and consumers must use the same rules or an explicitly defined dedicated policy. Do not let internal tools bypass the mode by default simply because the caller is staff.

### 10.2. Execute against the exact approved snapshot

A flow might look like:

```text
Calculate price under versioned policy
  -> create snapshot of components and final amount
  -> display/request approval per business workflow
  -> execute the exact valid snapshot
  -> record amount, policy, and effects in the appropriate transaction
```

If prices, fees, modes, or aggregation scopes change, the new snapshot may need re-approval. A mere `approved = true` flag is insufficient if the execution amount changed.

Limit checks must evaluate the final contractual execution amount. For instance, an exact value of `99.995` rounded via `HALF_UP` becomes `100.00`; if the user only authorized spending up to `99.99`, the system must not approve it just because the pre-rounding value looked close to the limit.

For minimum thresholds, a positive value may round to 0. Explicitly decide whether to waive the item, accumulate it, or reject it. Do not let it accidentally fall into a free-checkout branch when policy requires collection.

### 10.3. Idempotency and configuration changes

Replaying an already accepted intent must return the prior result or snapshot rather than recalculating with the current mode. The fingerprint must bind the intent and relevant data versions; the finalized outcome stays tied to the policy actually used.

If a pending request is still allowed to use the old policy, persist that decision. If it must transition to the new policy, require a new intent version and corresponding confirmation workflow. Do not let a network retry silently alter the amount.

Idempotency mechanisms do not stop clients from splitting an obligation into multiple new intents. Protecting aggregation scopes and cumulative limits must still rely on business identifiers, transactions, and appropriate constraints.

## 11. Storing evidence and handling adjustments

A minimal rounding snapshot can include:

```json
{
  "calculationId": "calc-62",
  "currency": "USD",
  "exactAmount": "2.345",
  "bookedMinor": "234",
  "scale": 2,
  "quantum": "0.01",
  "mode": "HALF_EVEN",
  "stage": "ORDER_TOTAL",
  "policyId": "order-total-usd",
  "policyVersion": 3,
  "roundingDelta": "-0.005",
  "deltaConvention": "BOOKED_MINUS_EXACT"
}
```

A complete record also needs pricing components, approval data, execution, journals, timestamps, and relevant configuration versions. Storing only `mode` cannot tell you whether rounding occurred before or after tax, fees, or allocation.

Reconstruct from historical data and compare against booked amounts. An explainable rounding delta does not prove the initial pricing was authoritative; you still need to verify price sources, modification permissions, and business formulas.

When a policy or implementation bug is discovered:

1. Identify the affected versions, time range, and transaction group.
2. Compute discrepancies using original facts and the confirmed correct rule.
3. Decide business handling for differences, approval authority, and who bears the cost.
4. Create identified, deduplicated adjustments linked to the original transactions.
5. Preserve old evidence and append remediation and reconciliation outcomes.

Do not bulk-overwrite historical amounts under a new mode without corresponding financial effects and audit trails. Do not lump wrong prices, wrong fees, or wrong exchange rates into "rounding error" just to bypass checks.

## 12. Designing tests for mode selection

### 12.1. Ties and neighborhoods

Use exact decimal strings and independently determined expected values:

| Input | Policy | Result |
| --- | --- | --- |
| `2.3449` | scale 2, `HALF_EVEN` | `2.34` |
| `2.3450` | scale 2, `HALF_EVEN` | `2.34` |
| `2.3451` | scale 2, `HALF_EVEN` | `2.35` |
| `2.3550` | scale 2, `HALF_EVEN` | `2.36` |
| `-2.3450` | scale 2, `HALF_EVEN` | `-2.34` |
| `-2.3550` | scale 2, `HALF_EVEN` | `-2.36` |
| `2.3400` | scale 2, `UNNECESSARY` | `2.34` |
| `2.3410` | scale 2, `UNNECESSARY` | Exact representation error |
| `1.025` | quantum `0.05`, `HALF_EVEN` | `1.00` |
| `1.025` | quantum `0.05`, `HALF_UP` | `1.05` |

Add the remaining modes, zero, very small values, and maximum bounds of the product domain. Test invalid quanta, unsupported scales, and overflow when converting to minor units.

### 12.2. Arithmetic properties matching policy

Let `R` be the quantization operation over the valid domain:

```text
R(R(x)) = R(x) under the same policy.
R(x) is an integer multiple of quantum.
Nearest modes: |R(x) - x| <= quantum / 2.
Outcomes and errors are deterministic from the same snapshot/policy.
Allocation sum equals the finalized total.
```

Do not apply the `quantum / 2` bound to `CEILING`, `FLOOR`, `UP`, or `DOWN`; they round directionally. Do not assume `R(x + y) = R(x) + R(y)` because that exact inequality is a risk source that must be tested.

### 12.3. Logic attack scenarios

- Modifying mode, scale, or quantum in the request: does not alter the authoritative policy.
- Creating multiple lines or requests to reduce fees outside aggregation scope: total obligation still follows policy.
- Reordering lines to capture remainder units: outcome follows the allocation rule, not arbitrary client order.
- Refunding multiple times with different keys: total refunded and allocations do not exceed the allowed original value.
- Supplying negative values on a charge API: blocked by business operation type, never turning rounding into a credit.
- Choosing values so the post-rounding amount exceeds the approved limit: never executes above the limit.
- Replaying after a configuration change: never recalculates finalized effects under the new policy.
- Using admin or batch APIs to write unquantized values: still subject to corresponding checks.

If period-based fee aggregation or fractional carry-over is supported, test concurrent transactions to verify there are no lost updates and no remainder is consumed twice.

### 12.4. Cross-layer and failure tests

Run the same dataset through services, database, adapters, and reconciliation. Verify no coercion or formatting alters values. Inject failures while saving snapshots, journals, or processing state, and verify no monetary effect commits without mandatory backing.

These scenarios are test designs for real implementations, not assertions that the code examples in this article are already integrated into a specific application.

## 13. Questions to finalize before releasing a policy

- Is the quantity being rounded a price, tax, fee, payment total, or allocated amount?
- Where are the booking unit and quantum sourced from, and for which operation and currency code?
- Why is the chosen mode appropriate for the committed obligation?
- Are intermediate steps and aggregation scopes fully defined?
- By what rules are negative numbers, refunds, and remainders handled?
- Who has permission to change the policy, and how do new versions affect pending requests?
- Which snapshot enables reconstruction, replay, and reconciliation of historical results?
- Do API, batch, admin, and adapter paths produce the same contractual results?

Mode selection is complete only when bound to the right unit, timing, scope, and decision authority. Those constraints turn rounding into a controllable part of business logic rather than an obscure library default.
