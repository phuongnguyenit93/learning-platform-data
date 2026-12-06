# Decimal Precision Policies in Monetary Calculations and Aggregations

## 1. Context and Objectives

Monetary calculations in applications usually involve multiple steps: multiplying unit price by quantity, applying discounts, calculating taxes, summing line items, allocating fees, and determining the payable amount. Each step can produce more decimal digits than currency amounts typically display. If rounded arbitrarily in different places, invoice totals, taxes, and payable amounts can diverge.

Java provides `BigDecimal` to represent and compute decimal numbers accurately from input values, along with `RoundingMode` and `MathContext` to control precision. However, the API does not decide the accounting policy for the application. The system must specify currency, scale, rounding rules, rounding timing, and how remainders are allocated.

A good policy needs to be applied consistently across backend, database, reports, and API communication. Formatting for users is a separate step depending on locale; display strings must not be used as calculation values.

After this lesson, you will be able to:

- Represent money using `BigDecimal` and a currency code.
- Choose scale by currency and distinguish accounting scale from cash rounding.
- Determine rounding mode and rounding boundaries for unit price, discount, tax, and total.
- Avoid discrepancies caused by line-by-line or step-by-step rounding.
- Allocate discounts/fees so that the sum of parts equals the total to be allocated.
- Store and exchange money without depending on display locale.
- Design tests to reconcile line totals, taxes, and payable amounts.

## 2. Monetary Model: Numeric Value Paired with Currency

A monetary amount is not just a `BigDecimal`. It also has a currency unit. `100` USD and `100` JPY are two different amounts; they cannot be added or compared as the same quantity without a conversion rule.

A minimal monetary model needs to hold:

- `amount`: decimal value, represented by `BigDecimal`.
- `currency`: ISO 4217 currency code, such as USD, EUR, JPY, or VND.
- Scale and rounding policy applicable to the business context.

`double` or `float` should not be used as a monetary storage type. These binary types cannot represent many decimal fractions like 0.1 exactly. Construct `BigDecimal` from decimal strings or from accurately preserved decimal data.

~~~java
import java.math.BigDecimal;

BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.0825");
BigDecimal quantity = new BigDecimal("3");
~~~

Avoid:

~~~java
BigDecimal price = new BigDecimal(19.99);
~~~

The constructor taking `double` preserves the exact approximate binary value present in the double, rather than recovering the original decimal intent. `BigDecimal.valueOf(double)` is usually more predictable than the constructor above, yet if the source is already a decimal string, use the String constructor directly.

### 2.1. Do Not Add Different Currencies

Monetary addition and subtraction must require the same currency:

~~~java
if (!leftCurrency.equals(rightCurrency)) {
    throw new IllegalArgumentException("Currency mismatch");
}

BigDecimal total = leftAmount.add(rightAmount);
~~~

If needing to add USD and EUR, there must first be a foreign exchange conversion business step: which exchange rate is used, rate timestamp, rate source, conversion direction, scale, and rounding mode. Do not automatically add two values just because both are BigDecimals.

## 3. Choosing Scale by Currency and Business Logic

Scale is the number of digits to the right of the decimal point in the `BigDecimal` representation. Currencies do not necessarily have the same number of decimal places:

| Currency code | Common fraction digits | Example scale |
| --- | ---: | --- |
| USD | 2 | 12.34 |
| EUR | 2 | 12.34 |
| JPY | 0 | 1234 |
| KWD | 3 | 12.345 |
| VND | 0 per common currency metadata | 1234 |

These are examples of default fraction digits, not rules applicable to every transaction type. Check currency data and business regulations in the target environment.

Java has the `Currency` class to retrieve currency metadata:

~~~java
import java.util.Currency;

Currency currency = Currency.getInstance("USD");
int fractionDigits = currency.getDefaultFractionDigits();

if (fractionDigits < 0) {
    throw new IllegalArgumentException(
            "Currency has no default fraction digit information");
}
~~~

`getDefaultFractionDigits()` returns the currency's default fractional digits per JDK data; some special codes can return a negative value. Do not assume every currency has scale 2.

This metadata is a starting point for formatting or default policies. It does not replace accounting regulations, taxes, contracts, rule effective dates, or product configuration. A system may need to store applicable scale by transaction type or policy version.

### 3.1. Accounting Scale Differs from Cash Rounding

Two concepts need to be separated:

- **Accounting scale / minor unit:** the number of decimal digits used to record monetary values.
- **Cash rounding increment:** rounding step when paying in cash, such as rounding to multiples of 0.05 in some regulations.

An amount can be recorded exactly as 10.02, while the cash amount collected is rounded to 10.00 or 10.05 depending on rules and payment method. Do not alter the posted amount just because a payment channel has cash rounding.

Cash rounding is not necessarily rounding to an integer or simply setting scale to 1 or 2. It can require rounding to a multiple of a specific increment.

## 4. Choosing Rounding Mode per Business Contract

`RoundingMode` specifies how discarded portions are handled:

| Mode | Meaning |
| --- | --- |
| `HALF_UP` | Nearest; exact midpoint rounds away from 0. |
| `HALF_EVEN` | Nearest; exact midpoint chooses result with even last digit. |
| `DOWN` | Truncate toward 0. |
| `UP` | Round away from 0. |
| `CEILING` | Round toward positive infinity. |
| `FLOOR` | Round toward negative infinity. |
| `UNNECESSARY` | Rounding not allowed; throw ArithmeticException if rounding is required. |

There is no single right mode for every monetary calculation system. The rule must be based on contracts, accounting policies, taxes, and applicable regulations. For example, HALF_UP is often easy to explain to users, whereas HALF_EVEN can reduce cumulative bias in some calculation sets; do not switch modes arbitrarily across services.

In particular, modes behave differently with negative numbers. `HALF_UP` rounds exact midpoint cases away from 0; `CEILING` always points toward positive infinity, while `FLOOR` points toward negative infinity. When processing refunds, downward adjustments, or negative amounts, test both signs.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal positive = new BigDecimal("2.5");
BigDecimal negative = new BigDecimal("-2.5");

System.out.println(positive.setScale(0, RoundingMode.HALF_UP)); // 3
System.out.println(negative.setScale(0, RoundingMode.HALF_UP)); // -3
~~~

## 5. Compute Exactly First, Round at Chosen Boundaries

`BigDecimal` addition, subtraction, and multiplication without a context can retain mathematically exact results from input values. Division usually requires deciding precision or scale because the quotient can be a repeating decimal.

A useful design principle:

1. Read exact decimal values and currency.
2. Compute intermediate components using BigDecimal.
3. Clearly define boundaries where rounding must occur per policy.
4. Store rounded results along with currency information and applicable rule.
5. Format strings at the presentation layer.

Do not round after every multiplication or addition just to make numbers look neat. Premature rounding can change totals. Conversely, keeping infinite precision everywhere is also wrong if laws or contracts require rounding at line level, tax level, or invoice level. Boundaries must be decided explicitly.

### 5.1. Multiplying Unit Price by Quantity

~~~java
BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal quantity = new BigDecimal("3");

BigDecimal lineSubtotal = unitPrice.multiply(quantity);
System.out.println(lineSubtotal); // 59.97
~~~

If quantity is an integer, use an appropriate integer type or a BigDecimal validated to be an integer. If quantity is weight, duration, or divisible units, specify quantity's scale/precision and the line amount's rounding policy.

### 5.2. Calculating Discount Percentages and Taxes

Percentages should be represented with explicit decimals:

~~~java
BigDecimal subtotal = new BigDecimal("59.97");
BigDecimal discountRate = new BigDecimal("0.10");
BigDecimal taxRate = new BigDecimal("0.0825");

BigDecimal discountExact = subtotal.multiply(discountRate);
BigDecimal taxableExact = subtotal.subtract(discountExact);
BigDecimal taxExact = taxableExact.multiply(taxRate);
~~~

Here 10% is represented as 0.10, and 8.25% as 0.0825. Do not divide or multiply rates using double.

When monetary scale 2 and HALF_UP policy are needed, an illustrative policy might round discount at the invoice level, then calculate tax on the rounded taxable amount:

~~~java
RoundingMode mode = RoundingMode.HALF_UP;

BigDecimal discount = discountExact.setScale(2, mode);
BigDecimal taxable = subtotal.subtract(discount);
BigDecimal tax = taxable.multiply(taxRate).setScale(2, mode);
BigDecimal payable = taxable.add(tax);
~~~

With this example:

| Component | Value |
| --- | ---: |
| Subtotal | 59.97 |
| Exact discount | 5.997 |
| Rounded discount | 6.00 |
| Taxable amount | 53.97 |
| Exact tax | 4.452525 |
| Rounded tax | 4.45 |
| Payable | 58.42 |

This is an illustrative policy, not a universal legal formula. Some systems calculate tax on each line before summing; some round tax at the invoice level; there are separate rules for allocated discounts, tax-exempt items, and multiple tax rates. Implement the exact regulations applicable to the product and region.

## 6. Round Per Line or Round Total?

Line-by-line rounding and rounding after summing can yield different results. Example of two taxable lines, each with taxable amount 0.05 and a 10% tax rate:

~~~java
BigDecimal rate = new BigDecimal("0.10");
RoundingMode mode = RoundingMode.HALF_UP;

BigDecimal lineTax1 = new BigDecimal("0.05")
        .multiply(rate).setScale(2, mode);
BigDecimal lineTax2 = new BigDecimal("0.05")
        .multiply(rate).setScale(2, mode);

BigDecimal taxByLine = lineTax1.add(lineTax2);

BigDecimal taxOnTotal = new BigDecimal("0.10")
        .multiply(rate).setScale(2, mode);
~~~

Results:

- Round per line: 0.005 becomes 0.01 on each line, total tax is 0.02.
- Sum taxable amount first: 0.10 × 10% = 0.010, rounded to 0.01.

The two results differ by 0.01. This is not a BigDecimal bug; those are two different rounding policies. The system must specify the rounding level for taxes and apply it consistently across quotes, invoices, reports, and reconciliation.

### 6.1. Ensuring Invoice Total Matches Components

If displaying the total by individually rounded lines while computing payable from the exact unrounded sum, users might see:

`sum(displayed line totals) != displayed invoice total`

To avoid hard-to-explain discrepancies:

- Clearly define which line total is the recorded value.
- Specify whether the invoice total is computed from rounded line totals or from exact unrounded values.
- The exact same policy must be used in billing, invoice printing, APIs, and reports.
- If there is an adjustment due to remainder allocation, display or store a traceable adjustment.

Do not alter the final number with a hidden addition/subtraction just to make the screen "match"; record the adjustment rule.

## 7. Allocating Discounts, Fees, and Remainders

When allocating a total amount across multiple lines, individual rounded parts may not sum back to the exact original total.

Example allocating a discount of 0.05 across three lines with equal weights. Exact equal division yields parts 0.016666..., yet each part is only recorded to two decimal places. If rounding each part independently to 0.02, the sum becomes 0.06, exceeding the 0.05 discount by 0.01.

An allocation policy must specify:

1. Allocation weights (line value, quantity, or other criteria).
2. Scale and rounding mode of each part.
3. How to handle rounding remainders.
4. Stability rules when line order changes.

A common approach is allocating parts down to the smallest unit, then distributing the remaining residual in a deterministic order (such as largest remainder, or a fixed line order). The specific approach must be agreed upon and explainable during reconciliation.

### 7.1. Computing a Verifiable Remainder

~~~java
BigDecimal allocationTotal = new BigDecimal("0.05");
BigDecimal allocated1 = new BigDecimal("0.02");
BigDecimal allocated2 = new BigDecimal("0.02");
BigDecimal allocated3 = new BigDecimal("0.01");

BigDecimal allocated = allocated1.add(allocated2).add(allocated3);
BigDecimal remainder = allocationTotal.subtract(allocated);

if (remainder.compareTo(BigDecimal.ZERO) != 0) {
    throw new IllegalStateException("Allocation does not reconcile");
}
~~~

The example above illustrates a reconciliation condition: the sum of parts must equal the total to be allocated. Actual algorithms need to compute parts by weight and distribute the residual per the chosen policy; do not default to adding the remainder to the last line if doing so violates fairness or tax rules.

## 8. Cash Rounding by Increment

If a payment channel requires rounding to a 0.05 increment, you cannot simply call `setScale(1)`: that operation rounds to one decimal place, i.e., multiples of 0.1, which differs from multiples of 0.05.

Example helper rounding to a positive increment:

~~~java
public static BigDecimal roundToIncrement(
        BigDecimal amount,
        BigDecimal increment,
        RoundingMode mode) {
    if (increment == null || increment.compareTo(BigDecimal.ZERO) <= 0) {
        throw new IllegalArgumentException("increment must be positive");
    }

    BigDecimal units = amount.divide(increment, 0, mode);
    return units.multiply(increment);
}
~~~

Usage:

~~~java
BigDecimal cashTotal = roundToIncrement(
        new BigDecimal("10.03"),
        new BigDecimal("0.05"),
        RoundingMode.HALF_UP);
System.out.println(cashTotal); // 10.05
~~~

This is only an illustration of increment rounding. In a real system, apply it only at the cash payment step when policy requires; store the pre-cash-rounding amount and adjustment separately if needed for reconciliation. Test negative values, exact midpoints, and increments of specific currencies.

## 9. Dividing Money and Allocating Fractional Units

Dividing money often produces repeating quotients. For instance, dividing 10.00 among 3 people cannot be represented exactly with a finite number of decimal places:

~~~java
BigDecimal total = new BigDecimal("10.00");
BigDecimal share = total.divide(
        new BigDecimal("3"), 2, RoundingMode.DOWN);
~~~

Each share is 3.33; three shares only add up to 9.99. The 0.01 remainder must be allocated to one person or one line according to a fair and deterministic rule. Do not multiply back the share and assume the total will match.

One strategy is:

- Divide base shares at the smallest permitted scale.
- Compute residual = total - sum(shares).
- Distribute the residual in a stable order, possibly adding one minor unit sequentially to some shares.
- Verify the sum of shares equals exactly total.

~~~java
BigDecimal total = new BigDecimal("10.00");
BigDecimal baseShare = total.divide(
        new BigDecimal("3"), 2, RoundingMode.DOWN);

BigDecimal share1 = baseShare.add(new BigDecimal("0.01"));
BigDecimal share2 = baseShare;
BigDecimal share3 = baseShare;

BigDecimal check = share1.add(share2).add(share3);
// 3.34 + 3.33 + 3.33 = 10.00
~~~

This example picks the first share to receive the residual; real products may need a rotating rule or remainder-based distribution so as not to favor one person/line.

## 10. Display Formatting Is Not Calculation

`NumberFormat` and `DecimalFormat` are for displaying numbers by locale. They should not decide posted values or replace `BigDecimal` calculations.

Example:

~~~java
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

BigDecimal amount = new BigDecimal("1234.50");
Currency currency = Currency.getInstance("USD");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(Locale.US);
formatter.setCurrency(currency);
formatter.setMinimumFractionDigits(2);
formatter.setMaximumFractionDigits(2);

String display = formatter.format(amount);
~~~

Locale affects decimal separators, grouping separators, symbol placement, and whitespace. If the business currency does not match the locale's default currency, the currency must be set explicitly. Calling `setCurrency` should not be seen as a substitute for configuring fraction digits; set min/max fraction digits per the chosen display policy.

Do not parse formatted strings to continue calculating. Keep `BigDecimal` and currency code as canonical data; only convert to strings at the presentation layer.

## 11. Storing and Exchanging Money

In the database, use decimal/numeric types with precision and scale chosen per the value domain, instead of FLOAT or REAL. Store the currency code separately alongside the monetary amount:

| Field | Suggested data type | Purpose |
| --- | --- | --- |
| amount | DECIMAL/NUMERIC(p, s) | Exact decimal monetary value. |
| currency_code | CHAR(3) or appropriate VARCHAR | ISO 4217 currency code. |
| rounding_policy_version | Version code or policy reference | Trace applied rules if business logic requires. |
| cash_rounding_adjustment | DECIMAL/NUMERIC(p, s), if needed | Adjustment specific to the payment method. |

Choose precision large enough for maximum values, quantities, rates, and intermediate calculations. Check column limits before writing; do not assume the database automatically rounds according to Java's exact policy.

With JSON or APIs, transmit decimals as strings if the contract requires keeping decimal exactness and clients might parse using floating-point. Another option is explicitly specifying the decimal type in the schema and how clients handle it. Do not send locale-dependent display strings like `1.234,50` as machine-readable values if the protocol requires a decimal dot.

## 12. Testing Monetary Calculation Policies

Testing must verify both individual steps and overall invariants. A test suite can include:

- Values with exact fractional digits and values with trailing extra zeros.
- Values needing rounding, especially exact midpoint cases.
- Negative numbers for refunds, reductions, or adjustments.
- Currencies with 0, 2, and 3 fraction digits.
- Tax calculated per line vs. on invoice total.
- Discounts/fees allocated with a residual.
- Dividing a total across multiple people/lines.
- Cash rounding by increment.
- Values near database precision/scale limits.
- Comparing BigDecimals with the same value yet different scales.

Important invariants:

1. Payable total equals the sum of components per the exact published policy.
2. Sum of allocated parts equals the exact amount to be allocated.
3. Refund/credit note totals properly reference the value and currency of the original transaction.
4. Do not add different currencies without a defined FX step.
5. Stored values do not depend on the machine's running locale.
6. Display does not alter stored values.

### 12.1. compareTo and equals

`BigDecimal.equals` considers both value and scale; `compareTo` compares numeric value:

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
~~~

When reconciling monetary amounts by value, usually use `compareTo(...) == 0` after confirming currency. If scale is part of the storage or output contract, check scale separately.

## 13. Common Mistakes

| False assumption | Reality |
| --- | --- |
| Every currency has two fractional digits. | Fraction digits vary by currency; take metadata and business policy. |
| Currency fraction digits decide every rounding rule. | It does not decide taxes, accounting, cash increments, or rounding points. |
| Rounding after every multiplication is always safe. | Premature rounding can alter totals; boundaries must be chosen per business logic. |
| Rounding total is always equivalent to rounding each line. | The two approaches can diverge, especially with taxes and small amounts. |
| Dividing money then multiplying back will match the total. | Quotients can repeat; residual distribution and reconciliation are needed. |
| Cash rounding is setScale(1) or setScale(2). | Cash rounding can be by increments like 0.05, differing from fractional digit counts. |
| Any BigDecimal amounts can be added. | Only add amounts of the same currency directly. |
| NumberFormat is a calculation tool. | It only formats display; calculations must use BigDecimal. |
| BigDecimal(double) keeps the exact decimal the user entered. | It keeps the binary double value; prefer constructing from decimal strings. |
| Database DECIMAL automatically knows the application's rounding policy. | Schema only specifies precision/scale; the application must control rounding and overflow. |
| equals is enough to compare every monetary BigDecimal. | equals considers scale; compareTo compares numeric value. |

## 14. Self-Check Exercises

**Question 1.** Why does a monetary amount need both BigDecimal and a currency code?

**Answer:** BigDecimal represents numeric value; currency identifies the unit. Monetary amounts in different currencies cannot be added or compared as the same quantity.

**Question 2.** Why should scale not default to 2 for every currency?

**Answer:** Currencies have different fraction digits; furthermore, accounting scale also depends on regulations and business logic.

**Question 3.** Are rounding tax per line and rounding after summing always the same?

**Answer:** No. Fractional parts rounded on each line can add up to a different result than rounding once on the total.

**Question 4.** Why does allocating 10.00 among three people require handling a residual?

**Answer:** Dividing at scale 2 gives each person 3.33, totaling only 9.99; the remaining 0.01 must be distributed per a deterministic rule.

**Question 5.** How does cash rounding to 0.05 differ from setScale(1)?

**Answer:** setScale(1) rounds to multiples of 0.1; cash rounding to 0.05 rounds by a 0.05 increment.

**Question 6.** Should formatted NumberFormat strings be used as API data?

**Answer:** Not if the string is locale-dependent; APIs need a stably specified decimal representation that preserves exactness.

**Question 7.** When should compareTo be used instead of equals for BigDecimal?

**Answer:** When needing to compare numeric values without treating different scales as different values.

## Key Takeaways

Monetary policies must bind BigDecimal values with currency code, scale, and rounding rules. Construct BigDecimal from decimal strings, choose fraction digits per currency and business rules, clearly specify rounding at line or invoice level, and handle residuals when allocating. Cash rounding by increment is a separate step from accounting scale. Store decimals with currency in databases/APIs; only use NumberFormat at the display layer. All totals, taxes, discounts, and payments must reconcile under the same traceable policy.

### References

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimals, operations, precision, and scale.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): rounding rules.
- [Java SE API — Currency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): currency codes and default fraction digits.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): locale-based number and currency formatting.
- [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html): currency codes.
