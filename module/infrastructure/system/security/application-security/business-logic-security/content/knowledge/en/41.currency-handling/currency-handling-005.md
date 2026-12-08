# Currency precision: protecting monetary precision in business logic

## 1. One extra digit can break a business rule

Suppose an API receives a request to pay 10.009 currency units. The balance-checking layer truncates down to 10.00, while the recipient-crediting layer rounds to 10.01. On each operation, the system can create a small discrepancy. Repeated many times or split across many parts, that discrepancy becomes a business logic abuse vector.

Another scenario: the backend accepts values with three decimal places, the database implicitly rounds to two decimal places, and the idempotency key is computed from the unnormalized input string. The same monetary meaning has multiple representations; one request can be validated, stored, and reconciled under different values.

*Currency precision* is defining and maintaining the precision of monetary amounts by currency, representation unit, and processing stage. In business logic security, the goal is preserving the invariant: **the amount validated, approved, debited, credited, and reconciled must share the same business meaning**.

This lesson focuses on representing money, validating fractional digits, rounding, unit conversion, and preventing discrepancy exploitation. These mechanisms must combine with object-level permissions, state machines, transactions, and idempotency; exact arithmetic can still send money to the wrong person if authorization checks are missing.

## 2. Distinguishing precision, scale, and currency units

### 2.1. Precision and scale are not the same concept

In Java's `BigDecimal`:

- **Precision** is the number of digits in the unsigned integer used to represent the value, i.e., the unscaled value.
- **Scale** describes the decimal point position: the value equals `unscaledValue × 10^(-scale)`.

Example:

| String constructing `BigDecimal` | Unscaled value | Precision | Scale |
|---|---:|---:|---:|
| `123.45` | 12345 | 5 | 2 |
| `10.000` | 10000 | 5 | 3 |
| `0.10` | 10 | 2 | 2 |

Precision does not mean "number of digits after the decimal point." `new MathContext(2)` limits to two significant digits; it is not equivalent to a rule for money with two decimal places. For example, rounding `123.45` with precision 2 can produce `1.2E+2`, i.e., 120, depending on the rounding mode.

`BigDecimal` can also have a negative scale, such as after certain trailing-zero stripping operations. Never use the sign of scale or a naive string check to infer the currency of a value.

### 2.2. Display units and storage units

Suppose a product configures USD with two decimal places:

```text
Major unit: 12.34 USD
Minor unit: 1234 units, with scale = 2

major = minor / 10^scale
minor = major × 10^scale
```

In this lesson, examples use USD with scale 2, JPY with scale 0, and KWD with scale 3. These are illustrative per-currency configurations; real implementations must maintain a governed catalog and cross-check provider contracts. Never hardcode a constant `100` for every currency.

Distinguish three kinds of rules:

| Rule | Example | Meaning |
|---|---|---|
| Amount precision | Allow two decimal places | Domain of recordable monetary amounts |
| Transaction step (quantum) | Allow amounts only in multiples of 0.05 | Additional constraint of a product or payment method |
| Intermediate calculation precision | Exchange rates or unit prices have more digits than final amounts | Preserve information to compute and quantize at the defined point |

An amount representable with two decimal places is not necessarily a multiple of 0.05. Conversely, do not apply a cash-rounding rule from one payment method to all electronic transactions.

### 2.3. Money always travels with context

`1000` standing alone is insufficient to interpret money. It could be 1,000 major units or 10.00 major units depending on the contract.

A monetary value must be bound to:

```text
currency + amount + representation unit + applied unit rule
```

If storing minor-unit integers, you must know which currency and unit definition that integer belongs to. When rules change, never reinterpret historical data under a new scale without an explicit migration plan.

## 3. Lock invariants before choosing data types

For a money transfer API, you can define these invariants:

1. Currency belongs to the allowed catalog for the product and involved accounts.
2. Amount is positive, meets the minimum, and does not exceed business limits.
3. Input represents the allowed unit exactly; never silently drop invalid fractional digits.
4. Converting between major and minor units loses no information and does not overflow.
5. All additions, multiplications, fee calculations, and refunds follow the same defined rules.
6. The executed amount matches the approved contents.
7. Total money after allocation still equals total money before allocation per policy.
8. Retries create no new financial effect and do not alter amount meaning.

A ledger-adjustment endpoint may allow negative numbers, yet that is a different action type from a positive transfer. Never drop sign checks across the entire payment API merely because adjustments need them.

Choosing integers or `BigDecimal` is only part of the solution. Both require input bounds, explicit units, and validation on every write path.

## 4. Designing an unambiguous API contract

### 4.1. Two common representations

The first is minor-unit integers, represented as strings to avoid precision loss in JSON-processing systems:

```json
{
  "currency": "USD",
  "amount_minor": "1234"
}
```

The second is decimal strings in major units:

```json
{
  "currency": "USD",
  "amount": "12.34"
}
```

Within a single endpoint, there should be one authoritative representation. If both `amount = "12.34"` and `amount_minor = "9999"` are accepted simultaneously, define a rule rejecting conflicts; never let validation inspect one field while posting uses the other.

If receiving currency from the client, the backend must cross-check it against the currency of the related account, order, or quote. Clients must never pass `scale = 0` to cause `1234` to be interpreted in a more favorable unit.

### 4.2. Machine money strings differ from human display strings

A machine contract can specify `.` as the decimal separator with no thousands separators. Display strings such as `1.234,56` or `1,234.56` must be parsed according to locale in the UI and converted into the defined API format.

Never replace all commas with dots to parse money. The string `1,234` can mean one point two three four or one thousand two hundred thirty-four depending on locale.

The contract must explicitly state whether to accept:

- Scientific notation such as `1e3`.
- Whitespace, plus signs, and leading zeros.
- All-zero fractional parts, such as `10.000` for a scale-2 currency.
- Negative numbers, zero, and overly long inputs.

Limit length before parsing. Inputs containing millions of digits or huge exponents can exhaust resources even in arbitrary-precision arithmetic libraries.

### 4.3. Do not pass money through floating point

Decimal numbers like `0.1` usually lack an exact finite binary representation. Therefore, never use `float` or `double` as an intermediate path for money requiring exactness.

In Java:

```java
// Does not reliably preserve the original decimal meaning.
BigDecimal fromBinary = new BigDecimal(0.1);

// Exact decimal value from a string contract.
BigDecimal fromText = new BigDecimal("0.10");
```

`BigDecimal.valueOf(double)` converts more safely than calling the `double` constructor, yet cannot recover information already lost in an earlier floating-point calculation. Keep exact decimal strings or integers end-to-end across the flow.

Similarly, never let a JavaScript client convert very large integers into `Number` before stringifying them; precision may already be lost. A string contract only helps if all components respect that contract.

## 5. Representing amounts as minor-unit integers

### 5.1. Benefits and limitations

For a currency with a fixed scale, integers allow adding and subtracting final amounts without fractional parts. For example, `1234` minor units plus `66` equals `1300` exactly.

However:

- You must check for integer overflow.
- You cannot add two values of different currencies simply because both are `long`.
- Unit prices, exchange rates, and fee percentages may require decimals in intermediate steps.
- Provider units may differ from internal units.

`long` has a finite range. If multiplying amount by quantity with plain `*` overflows, the system may mischeck limits or record negative values.

```java
long lineTotalMinor = Math.multiplyExact(unitPriceMinor, quantity);
long orderTotalMinor = Math.addExact(previousTotalMinor, lineTotalMinor);
```

Exact arithmetic still needs business bounds on quantities and amounts. Overflow errors must become handled input or domain errors, never caught and turned into `0`.

### 5.2. Integer inputs still require validation

For `amount_minor`, accept only integer strings matching the defined schema, enforce length bounds, convert exactly, and check against limits. Never parse strings via `double`, and never call `longValue()` on a fractional value to silently truncate it.

`BigInteger` can fit larger ranges, yet does not mean accepting unbounded input. Databases, protocols, and providers still have their own supported ranges.

## 6. Using `BigDecimal` and rejecting invalid fractions

### 6.1. Rejection is not rounding

When an API receives a final payment amount, it usually needs to verify that the value is already within the allowed domain. `RoundingMode.UNNECESSARY` is useful for this purpose:

```java
BigDecimal accepted = new BigDecimal("10.000")
    .setScale(2, RoundingMode.UNNECESSARY); // 10.00, value unchanged

BigDecimal rejected = new BigDecimal("10.001")
    .setScale(2, RoundingMode.UNNECESSARY); // ArithmeticException
```

The example chooses to accept trailing zeros because the value is still exact at scale 2. If the contract requires an exact digit count in the string, add a syntax check; that is a representation rule distinct from a value rule.

`BigDecimal` is immutable. Calling `amount.setScale(...)` and ignoring its return value does not change the `amount` variable.

### 6.2. Java example converting input into exact integer money

The class below illustrates Java 17+. `CurrencyRule` must be retrieved by the backend from trusted configuration after verifying the currency and product; never build the rule from client-supplied `fractionDigits` or limits.

The `0..6` scale range and 32-character max length in the example are illustrative product limits, not universal definitions for all assets or currencies.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

public final class MoneyAmount {
    private static final Pattern DECIMAL =
        Pattern.compile("[0-9]+(?:\\.[0-9]+)?");

    public record CurrencyRule(
        String code,
        int fractionDigits,
        long maxMinor
    ) {
        public CurrencyRule {
            if (code == null || !code.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException("Invalid currency rule");
            }
            if (fractionDigits < 0 || fractionDigits > 6 || maxMinor <= 0) {
                throw new IllegalArgumentException("Invalid monetary limits");
            }
        }
    }

    private final String currency;
    private final long minor;
    private final int fractionDigits;

    private MoneyAmount(String currency, long minor, int fractionDigits) {
        this.currency = currency;
        this.minor = minor;
        this.fractionDigits = fractionDigits;
    }

    public static MoneyAmount parsePositiveMajor(
        String raw,
        CurrencyRule rule
    ) {
        if (rule == null) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (raw == null || raw.length() > 32 || !DECIMAL.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid amount format");
        }

        final long units;
        try {
            BigDecimal major = new BigDecimal(raw)
                .setScale(rule.fractionDigits(), RoundingMode.UNNECESSARY);
            units = major.movePointRight(rule.fractionDigits())
                .longValueExact();
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Unsupported amount precision or range", ex
            );
        }

        if (units <= 0 || units > rule.maxMinor()) {
            throw new IllegalArgumentException("Amount outside allowed range");
        }

        return new MoneyAmount(rule.code(), units, rule.fractionDigits());
    }

    public String currency() {
        return currency;
    }

    public long minor() {
        return minor;
    }

    public String toMajorString() {
        return BigDecimal.valueOf(minor, fractionDigits).toPlainString();
    }
}
```

Key takeaways from the example:

- The regex intentionally rejects signs, exponents, whitespace, and thousands separators.
- Length checking happens before parsing.
- `UNNECESSARY` forbids dropping unrepresentable value.
- `longValueExact()` forbids truncating fractions or overflowing `long`.
- Final limits are compared in the same integer unit.
- The resulting value retains its currency and scale so it is never formatted using a different arbitrary rule.

This class does not yet handle permissions, source/target objects, balances, transactions, or idempotency. Those checks belong to the business flow consuming the normalized monetary value.

Illustrative behavior, assuming sufficiently large configured limits unless noted:

| Rule | Input string | Outcome |
|---|---|---|
| USD, scale 2 | `10.00` | 1000 minor units |
| USD, scale 2 | `10.000` | 1000, value unchanged |
| USD, scale 2 | `10.001` | Fraction rejected |
| KWD, scale 3 | `0.001` | 1 minor unit |
| JPY, scale 0 | `10.0` | 10, value remains whole |
| JPY, scale 0 | `10.5` | Fraction rejected |
| USD, scale 2 | `0` | Rejected because transfer requires positive |
| USD, scale 2 | `1e3` | Rejected under example schema |
| USD, scale 2 | `92233720368547758.08` | Rejected for overflowing `long` after unit conversion |

### 6.3. Money comparisons must inspect both value and currency

In Java, `new BigDecimal("10.0").equals(new BigDecimal("10.00"))` is `false` due to differing scales, whereas `compareTo()` returns 0 because the numeric values match.

When checking monetary values, use a canonical comparison rule while also checking currency. Never merely switch `equals()` to `compareTo()` and then allow adding or comparing limits between USD and JPY.

For objects used as map keys, fingerprints, or signed payloads, enforce a single canonical representation. Two objects representing "the same money" must not unexpectedly become two distinct business keys due to differing string scales.

## 7. Rounding at defined business points

### 7.1. Distinguish validation from calculation

Final input amounts may need rejection if they contain excess fractions. Meanwhile, calculating fees, taxes, splits, or conversions can produce results requiring rounding. These two situations should not share a single "normalize money" function that always auto-rounds.

A rounding rule must specify:

- At which step it applies: per line, per invoice, per transaction, or periodic total.
- Target scale or monetary quantum.
- Rounding mode.
- How allocation discrepancies are handled.
- Policy version bound to the quote or approval decision.

Example with positive values at scale 2:

| Value | `HALF_UP` | `HALF_EVEN` |
|---|---:|---:|
| 1.005 | 1.01 | 1.00 |
| 1.015 | 1.02 | 1.02 |

There is no single right rounding mode for every business case. Choose according to product policy and applicable contracts, then apply consistently. Never let each service pick its own default.

`RoundingMode.DOWN` rounds toward zero, whereas `FLOOR` rounds toward negative infinity; they differ for negative numbers. If using negative numbers for adjustments, test them explicitly rather than extrapolating from positive examples.

### 7.2. Rounding order affects totals

Suppose there are three intermediate lines, each equal to 0.335 currency units. With `HALF_UP` at scale 2:

```text
Round each line then sum:
  0.34 + 0.34 + 0.34 = 1.02

Sum first then round:
  0.335 × 3 = 1.005 -> 1.01
```

Both results differ even with zero floating-point error. This is a policy difference in the rounding point.

An attacker can vary line splits, quantities, or transaction counts to obtain favorable rounding. If business rules require calculating fees on the order total, never let the client split the payload into multiple parts and compute fees independently to lower the total fee.

Conversely, if the contract specifies per-line calculation, the system must preserve that rule and account for variances consistently. Never silently switch to total-level rounding merely because the output is smaller.

### 7.3. Monetary step is not the same as decimal places

To enforce multiples of 0.05 within a scale-2 domain, check that the minor-unit integer is divisible by 5. `setScale(2)` guarantees only precision to the hundredth; it still accepts `0.03`.

If a product requires step rounding, explicitly specify the step-rounding method and when it applies. Do not use two-digit display formatting to simulate this rule.

## 8. Allocations and refunds must not create extra fractions

### 8.1. Splitting a total can produce remainders

Dividing 0.05 currency units among three people at scale 2 cannot yield three strictly equal parts. If each `0.01666...` share rounds to `0.02`, the sum becomes `0.06`, exceeding the original amount.

One way to allocate equal-weight shares is working in integers:

```text
Total: 5 minor units
Parts: 3

Integer quotient: 5 / 3 = 1
Remainder:        5 % 3 = 2

Allocation: 2, 2, 1
Total:      5
```

The rule choosing which two parts receive the extra unit must be deterministic, such as ordering by a stable object key. Never let clients reorder an array arbitrarily to consistently route remainders to a favored recipient.

For unequal weights, allocate integer parts and remainders using a clearly defined algorithm. Preserve these invariants:

- The sum of parts equals the exact initial total.
- Every part uses a supported unit.
- No negative parts exist outside permitted business meaning.
- Identical inputs and policy version yield identical outputs.

### 8.2. Refunds depend on captured amounts and original allocations

When refunding partially, do not recalculate everything at current prices, rates, or rounding rules if the business requires refunding against the original transaction. Reference the captured amounts, original allocations, and corresponding refund policy.

For example, an order capturing only 0.05 where three independent refunds each round up to 0.02 would create a 0.06 total refund. Cap total succeeded refunds plus pending held refund capacity so they never exceed the refundable amount.

This sum check must be concurrency-safe. Two requests reading "0.03 refundable remaining" must not both refund 0.02 without coordination via transactions or conditional updates.

Idempotency stops the same request from repeating its effect. Refund caps protect the aggregate across multiple distinct requests, even when an attacker changes idempotency keys.

## 9. Exchange rates have their own precision separate from money

### 9.1. Do not round exchange rates to the scale of money

An exchange rate is a directed ratio, not an amount in the source currency. A money scale of 2 does not mean the exchange rate should also retain only two decimal places.

Hypothetical example, not a market quote:

```text
Source: 10.01 USD
Rate:   25000 VND per 1 USD

10.01 USD × 25000 VND/USD = 250250 VND
```

If taking the source integer `1001` and forgetting to undo scale 2 before multiplying by the rate, the result will be off by a factor of 100. Explicitly state whether the rate applies to major units or minor units on each side.

### 9.2. Quantize only at defined boundaries

A conversion flow can consist of:

1. Convert source integer to exact major units.
2. Multiply by a decimal rate with appropriate precision.
3. Compute fees or spread in the defined order.
4. Round target amount per product and target currency policy.
5. Convert to target minor units via exact conversion.

Dividing rates can produce non-terminating decimals; specify intermediate precision or scale and rounding mode designed for that formula. `BigDecimal.divide()` without a rounding mode throws an exception when the result has no finite decimal representation. Never catch the exception and arbitrarily lower precision until it stops throwing.

Intermediate calculation precision must suffice for the supported value range and defined tolerance. There is no single default precision number guaranteed to be accurate for all multi-step formulas.

### 9.3. Bind quotes to executed contents

A quote may need to store source/target currencies, amounts, rate direction, fees, rounding mode, expiration, and policy version. The backend must verify the quote belongs to the exact person or business context.

Never let clients swap the rate, currency code, or source amount while reusing an old approval decision. If only the final amount is stored without saving or referencing the applied calculation, reconciling variances later will be difficult.

Converting back and forth between two currencies repeatedly can expose rounding bugs or inconsistent fee rules. Testing must cover operation chains, not just isolated single conversions.

## 10. Preserving precision across database and providers

### 10.1. Fixed-scale decimal types can silently auto-round

In PostgreSQL, a `NUMERIC(18, 2)` column restricts precision and scale, yet inputs with excess fractional digits may be rounded to scale before storage. Never treat choosing that column type as proof that over-precise inputs were rejected.

A `CHECK` constraint on an already scale-2 stored value cannot recover digits stripped during type coercion. A condition like "value equals itself rounded to two decimals" will not detect `10.009` if it already became `10.01` before the check ran.

If excess fractions must be rejected, validate before lossy conversions and guard all other write paths. Where the database layer itself must inspect original inputs, choose a storage structure or ingestion procedure that preserves raw precision for validation rather than relying on a constraint evaluated after a rounding cast.

### 10.2. Integer storage must still bind the exact currency

A design can store:

```text
tenant_id
movement_id
currency_code
unit_policy_version
amount_minor
```

`amount_minor` can use an integer type matching the value range. Enforce sign and range constraints, foreign keys or relationships ensuring currency matches the account, and object-level permission checks in business flows.

JDBC must bind with exact types, such as `setLong` for integers or `setBigDecimal` for decimals. Never go through `setDouble` or mapping layers that coerce money through floating point.

Batch jobs, imports, admin scripts, and webhook handlers must follow the exact same units and rules. Validation residing only in controllers fails to protect write paths that bypass controllers.

### 10.3. Convert through adapters with explicit contracts

Providers may accept integers, decimal strings, or custom unit conventions. Adapters must define clearly:

- Which unit the internal value uses.
- Which unit the external API field expects.
- Whether exact conversion is possible or which quantization rules apply.
- Minimums, maximums, and supported currencies.

Never merely rename `amount_minor` to `amount` and send it out. Test the actual serialized payloads, especially for scale-0 or scale-3 currencies where multiply/divide-by-100 assumptions commonly fail.

When receiving responses or webhooks, match amounts and currencies under the declared units. Never take a browser display string as the source confirming payment.

## 11. Normalization, approval, and idempotency must use the same value

### 11.1. One monetary amount can have multiple representations

Under a policy accepting trailing zeros, the strings `10`, `10.0`, and `10.00` can all represent 1000 minor units of USD.

If a business fingerprint hashes raw JSON, those representations produce different hashes for the same money. Conversely, normalizing by rounding `10.001` down to `10.00` can mask invalid input.

The safe order for a value contract is:

```text
Validate schema and resource limits
  -> verify currency and unit rules from authoritative source
  -> verify exact amount representation
  -> construct canonical Money value
  -> compute business-content fingerprint
  -> check idempotency and execute under authorization
```

This does not require HTTP signing schemes to discard raw bodies. If a signature covers raw request bytes, still verify that signature per protocol before processing. Business fingerprints and transport signatures serve different purposes.

### 11.2. Fingerprints must include sufficient context

Beyond the canonical amount, include tenant, operation type, currency, source, destination, and references affecting business meaning. `1000` USD is not equivalent to `1000` JPY, even as the exact same integer string.

Reusing an idempotency key with different business content must be rejected per contract. Changing number formatting must never create extra effects or bypass permission checks.

If an amount requires approval, bind the approval decision to the canonical value and applied policy version. Never approve a string in the UI while letting the backend execute a value recalculated under different rules.

### 11.3. Audit sufficient to reconstruct calculations

For sensitive operations, store or reference:

- Canonical amount, currency, and unit definition.
- Intermediate values needed to explain fees, allocations, or conversions.
- Rounding mode, rounding point, and policy version.
- Approved contents and executed movements.
- Actual amounts sent to or received from the provider in their units.

Never unconditionally log secrets or full payment payloads. The goal is sufficient, structured, access-controlled calculation evidence.

## 12. Testing by logic attack scenario

### 12.1. Input and boundary matrix

| Scenario group | Example | What to prove |
|---|---|---|
| Fraction boundary | `0.001` with scale 2 | Rejected; not silently rounded |
| Trailing zeros | `10.000` | Follows exact representation policy; does not alter monetary meaning |
| Varying currency scales | Scale 0, 2, 3 | No hardcoded multiply/divide by 100 |
| Signs and zero | `-1`, `0`, `-0.00` | Cannot bypass positive-amount rule on transfer APIs |
| Locales | `1,234`, `1.234,56` | Not interpreted ambiguously in machine APIs |
| Number syntax | `1e3`, `+10`, whitespace | Follows strict schema; no mismatch between pre- and post-parsers |
| Large range | Exceeding `long` limits, large multi-line sums | No overflow or truncation |
| Resources | Very long strings, huge exponents | Blocked early by input limits |
| Wrong currency | USD order, request specifies JPY | Rejected even though integer amount is valid |
| Wrong unit | Internal minor, provider major | Serialized value is accurate; no 10x, 100x, or 1000x error |

### 12.2. Testing action chains and concurrency

Scenarios must go beyond calling a parse function in isolation:

1. Split one transaction into many parts to gain from fees or rounding.
2. Alter quantities, line order, or recipient order to capture allocation remainders.
3. Partially refund multiple times so the sum of rounded parts exceeds what was captured.
4. Send two concurrent refund requests competing for the remaining cap.
5. Change scale or currency in the request after approval.
6. Resend the same idempotency key with equivalent numeric spellings or genuinely different contents.
7. Convert back and forth across multiple rounds to expose inconsistent rounding or fees.
8. Write via imports, background jobs, and webhooks to find paths bypassing API validation.

For contended cases, verify final post-commit state and use synchronization points to trigger controlled races. Exact arithmetic functions do not protect caps by themselves when two transactions write concurrently.

### 12.3. Properties that can be tested

Beyond specific examples, generate inputs across valid ranges to verify:

```text
major -> minor -> major preserves the accepted numeric value.

Sum of allocated parts = initial total.

Total refunded + pending held cap <= refundable amount.

Same canonical data and same policy -> same calculation output.

Executing once or retrying the same request -> same financial effect.
```

Do not require round-trip currency conversion to always return the exact starting amount: fees, exchange spreads, and rounding can reduce amounts per policy. Tested properties must reflect the business model rather than asserting a mathematical rule false for the product.

After tests, inspect the database, ledger entries, balances, audit records, and provider payloads. A green HTTP status does not prove money precision held across the whole flow.

## 13. Decisions that must be aligned

- Which unit does each currency, product, and payment method use?
- Will final client-submitted amounts with excess fractions be rejected or rounded?
- Which policy governs intermediate precision, rounding point, and rounding mode?
- How are totals, line items, fees, and allocation remainders kept consistent?
- Do APIs, Java, databases, and providers convert through lossy types or units?
- Do approvals, idempotency, and audit records reference the same canonical monetary value?
- How are refund caps, balances, and totals guarded under concurrent requests?

When these decisions are modeled explicitly, monetary precision becomes a verifiable invariant. Every layer handles the same monetary value with unified meaning, instead of each layer interpreting, rounding, or scaling units on its own.
