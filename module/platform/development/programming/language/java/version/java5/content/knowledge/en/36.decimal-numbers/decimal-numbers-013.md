# Impact of Intermediate Rounding on Final Results

In a calculation pipeline, every rounding step can discard information from the value being processed. If rounding occurs after each line, each division, or each transformation step, that discrepancy can propagate to subsequent steps and make the final result differ from retaining precision and rounding only at the specified boundary.

With `BigDecimal`, ordinary addition, subtraction, and multiplication preserve exact decimal results according to their operands. However, `setScale()`, division overloads with scale, or operations taking `MathContext` can round right during the calculation. Therefore, it is necessary to determine **where to round, with which mode, and for what purpose**. Some business rules mandate rounding per line; others only round the total or payable result.

This lesson belongs to the **Decimal Numbers** chapter of module `JAVA_VERSION_JAVA5`. The module focuses on arithmetic APIs still used in modern Java. This lesson analyzes how discrepancies arise, reproducible examples, how to design rounding boundaries, remainder allocation, and testing results.

## 1. What Is Intermediate Rounding?

Intermediate rounding occurs when a program rounds a value before completing all required calculations.

For example, each line is computed and rounded to two digits before summing:

```java
BigDecimal line1 = new BigDecimal("1.235")
    .setScale(2, RoundingMode.HALF_UP);
BigDecimal line2 = new BigDecimal("1.235")
    .setScale(2, RoundingMode.HALF_UP);

BigDecimal total = line1.add(line2);
System.out.println(total); // 2.48
```

If summing the full values first and then rounding:

```java
BigDecimal total = new BigDecimal("1.235")
    .add(new BigDecimal("1.235"))
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(total); // 2.47
```

The two results differ:

- Round per line: `1.235 → 1.24`; sum `1.24 + 1.24 = 2.48`.
- Sum first: `1.235 + 1.235 = 2.470`; rounding total produces `2.47`.

Neither result is automatically right for every system. The right result depends on the rule: whether each line's unit amount must be rounded first, or the full total value is the basis for rounding.

## 2. Why Does Rounding Lose Information?

Rounding maps multiple different exact values onto the same shorter representation. Once the remainder is discarded, subsequent steps cannot recover the lost part.

For example, with scale 2 and `HALF_UP`:

| Initial value | Value after rounding |
| --- | --- |
| 1.231 | 1.23 |
| 1.232 | 1.23 |
| 1.234 | 1.23 |
| 1.235 | 1.24 |
| 1.239 | 1.24 |

After all values have become 1.23, the program no longer knows whether the original remainder was 0.001, 0.002, or 0.004. If continuing to multiply, divide, or add many times, discrepancies can accumulate.

Rounding is not an arithmetic bug. It is an intentional transformation, yet where it is performed must match the calculation contract.

## 3. Deviation When Summing Multiple Lines

Suppose there are three lines, each with value `0.335`, and the total must be represented to two digits:

```java
BigDecimal unit = new BigDecimal("0.335");
BigDecimal roundedLine = unit.setScale(2, RoundingMode.HALF_UP);

BigDecimal lineTotal = roundedLine
    .add(roundedLine)
    .add(roundedLine);

BigDecimal aggregateTotal = unit
    .multiply(new BigDecimal("3"))
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(lineTotal);      // 1.02
System.out.println(aggregateTotal); // 1.01
```

Each line is rounded to `0.34`, then summed to `1.02`. If full values are retained, the sum is `1.005` and rounded once to `1.01`.

This case commonly occurs in:

- Total amount of multiple order lines.
- Taxes or fees calculated on each line.
- Cost allocation across multiple units.
- Calculating commissions, discounts, or rates per transaction.

Determine whether business logic specifies per-line rounding or total rounding. Do not arbitrarily alter the calculation method when refactoring, because the result can change even though every individual operation is valid.

## 4. Deviation When Dividing and Rounding at an Intermediate Step

Decimal division can produce an infinitely repeating result. If rounding the division result too early and then multiplying or dividing further, the lost remainder will affect the final result.

Example:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal third = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    mc
);
BigDecimal reconstructed = third.multiply(new BigDecimal("3"));

System.out.println(third);         // 0.333
System.out.println(reconstructed); // 0.999
```

In exact mathematics, `1 / 3 × 3 = 1`. Yet the program replaced `1/3` with `0.333` before multiplying, so the result is `0.999`.

If division is only an intermediate step, consider retaining higher precision than final display needs or changing algebraic transformations to avoid premature rounding. Finite precision cannot represent every fraction exactly.

## 5. Deviation Across Multiple Transformation Steps

A pipeline can consist of multiple steps: computing a ratio, applying a factor, adding fees, subtracting discounts, and finally rounding. If every step applies scale or MathContext, each step can introduce a new deviation.

Illustrative example:

```java
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal base = new BigDecimal("123.456");
BigDecimal rate = new BigDecimal("0.075");
BigDecimal factor = new BigDecimal("1.015");

BigDecimal roundedTax = base.multiply(rate, mc);
BigDecimal roundedAdjusted = roundedTax.multiply(factor, mc);
BigDecimal finalValue = roundedAdjusted.setScale(2, RoundingMode.HALF_UP);

System.out.println(roundedTax);
System.out.println(roundedAdjusted);
System.out.println(finalValue);
```

In the example, `MathContext` rounds after each multiplication taking context; then `setScale()` rounds further to two decimal places. If business logic wants to keep full precision until the final step, do not pass MathContext into intermediate operations and only round at the defined point.

## 6. Distinguishing Operation Precision from Display Precision

A result can be stored with more digits than the number of displayed digits. These are two different requirements:

- **Calculation precision:** the level of information needed to retain for subsequent steps.
- **Representation precision:** the number of digits needed to present, store per schema, or send to another system.

Example:

```java
BigDecimal calculated = new BigDecimal("12.34567");
String display = calculated.setScale(
    2,
    RoundingMode.HALF_UP
).toPlainString();

System.out.println(calculated); // 12.34567
System.out.println(display);    // 12.35
```

If only display is needed, the calculated value can be retained and the rounded string created separately. If the rounded result is a business value that must be stored, construct and store the rounded BigDecimal right at that boundary.

Do not use display strings as the source for subsequent calculations if a more exact decimal value still exists.

## 7. Exact Addition vs. Addition with MathContext

`BigDecimal.add()` operations not taking `MathContext` perform exact decimal addition per operands. With exact addition, changing how numbers are grouped does not change the mathematical value (ignoring representation scale differences).

Conversely, the `add(other, mathContext)` overload rounds the result by the context's precision. When each addition is precision-bounded, grouping of operations can affect the result:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);
BigDecimal a = new BigDecimal("10000");
BigDecimal b = new BigDecimal("-10000");
BigDecimal c = new BigDecimal("1.23");

BigDecimal firstOrder = a.add(b, mc).add(c, mc);
BigDecimal secondOrder = a.add(b.add(c, mc), mc);

System.out.println(firstOrder);  // 1.23
System.out.println(secondOrder); // 0
```

In the second order, `-10000 + 1.23` is rounded to `-1.00E+4` with precision 3; adding `10000` yields 0. The example shows rounding inside each operation can break associativity of addition.

If the algorithm needs exact summation, add BigDecimals without MathContext and then round at the specified point. If bounded precision is needed for the entire algorithm, understand and test the impact of each operation with context.

## 8. Intermediate Rounding and Accumulated Error

When repeating the same calculation over many elements, small deviations in each element can accumulate. Total deviation depends on:

- Number of elements.
- Magnitude and sign of discarded remainders.
- RoundingMode.
- Whether remainders share the same direction or cancel out.
- Rounding per line or on the total.

Do not assume deviations always grow in one direction. Positive and negative remainders can partially cancel each other; in other cases, the same policy can create systematic bias.

To evaluate, test on representative data and boundary cases rather than checking only a single isolated operation.

## 9. Step-by-Step Rounding Can Be a Business Requirement

Keeping precision as long as possible is not always right. Some business processes require each line's result to be rounded before summing, such as:

- Invoices displaying and storing per-line amounts per regulations.
- Taxes calculated and rounded separately for each item or tax group.
- Accounting systems needing to reconcile per journal entry.
- Contracts stipulating rounding after each period or stage.

In these cases, intermediate rounding is part of the contract. What needs to be done is to encode that rule clearly, consistently, and with tests; do not move the rounding point simply to retain more digits.

## 10. Defining Rounding Boundaries in Design

Before implementing, describe the pipeline in steps and mark positions requiring rounding:

```text
Input
  -> Parse decimal chính xác
  -> Tính đơn giá / số lượng
  -> [Làm tròn dòng?]
  -> Cộng các dòng
  -> [Làm tròn tổng?]
  -> Tính thuế / phí
  -> [Làm tròn thuế / phí?]
  -> Tổng phải trả
  -> [Làm tròn kết quả thanh toán?]
  -> Lưu / hiển thị / gửi hệ thống khác
```

For each point, answer:

1. Which value is rounded: unit price, line amount, tax, ratio, balance, or total?
2. What is the scale or precision?
3. Which RoundingMode is used?
4. Is the rounded result used for the next step or only for display?
5. Does the rule apply per line, per group, per period, or across the whole transaction?

Documenting these answers ensures code authors and testers share the exact same arithmetic contract.

## 11. Separating Calculated Values and Rounded Values

When business logic needs to keep both the full value and the rounded value, use separate variables and name them to express meaning:

```java
BigDecimal rawTax = taxableAmount.multiply(taxRate);
BigDecimal roundedTax = rawTax.setScale(2, RoundingMode.HALF_UP);

BigDecimal rawTotal = taxableAmount.add(rawTax);
BigDecimal invoiceTotal = taxableAmount.add(roundedTax);
```

In the example, `rawTax` is the unrounded calculation result; `roundedTax` is the specified tax amount used for the invoice. `rawTotal` and `invoiceTotal` have different meanings, so a single variable should not be reused and overwritten across multiple steps.

Only store both values if required for auditing, explaining results, or reproducing calculations. Otherwise, keep the structure simple while still clearly naming the business boundary.

## 12. Do Not Round Just to Fix Display Issues

A UI wanting to display two decimal places does not mean internal values must be rounded immediately. Formatting can be done separately:

```java
BigDecimal balance = new BigDecimal("123.456789");
String display = balance.setScale(2, RoundingMode.HALF_UP)
    .toPlainString();

// balance vẫn giữ 123.456789.
// display là "123.46".
```

If the rounded value is used for subsequent calculations just because the UI does not display the excess part, the application can accumulate deviations without a business reason.

Conversely, if the storage schema or external protocol requires a fixed scale, convert at that boundary and check the result before sending.

## 13. Proportional Division and Remainder Allocation

A special situation is allocating a total across multiple objects. Each rounded part can cause the sum of parts to no longer equal the original total.

Example dividing 1.00 into three equal parts, each part rounded to two digits:

```java
BigDecimal total = new BigDecimal("1.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal part = total.divide(
    divisor,
    2,
    RoundingMode.HALF_UP
);

BigDecimal allocated = part.multiply(new BigDecimal("3"));
BigDecimal remainder = total.subtract(allocated);

System.out.println(part);      // 0.33
System.out.println(allocated); // 0.99
System.out.println(remainder); // 0.01
```

The remainder 0.01 does not vanish. Business rules must specify how to handle it, for example:

- Assign the remainder to an object in a deterministic order.
- Allocate one additional smallest unit to some objects according to a fair algorithm.
- Store the remainder as a separate line.
- Keep full fractions/ratios until the payment step if the system allows.

Do not arbitrarily discard the remainder or add it unevenly in a way that could make one run produce a different result from another. The allocation rule must be deterministic and auditable.

## 14. Rounding Quantity and Unit Price Can Differ from Rounding Amount

A commercial calculation often has different quantities:

- Unit price has its own scale.
- Quantity can have multiple decimal places.
- Line amount is calculated by unit price times quantity.
- Tax is calculated on the determined taxable base.

Example:

```java
BigDecimal unitPrice = new BigDecimal("0.3333");
BigDecimal quantity = new BigDecimal("3");

BigDecimal amountFromFullPrice = unitPrice.multiply(quantity)
    .setScale(2, RoundingMode.HALF_UP);

BigDecimal roundedUnitPrice = unitPrice.setScale(2, RoundingMode.HALF_UP);
BigDecimal amountFromRoundedPrice = roundedUnitPrice.multiply(quantity)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(amountFromFullPrice);   // 1.00
System.out.println(amountFromRoundedPrice); // 0.99
```

If rounding unit price from 0.3333 to 0.33 before multiplying, the line amount differs from multiplying the full unit price and then rounding. The contract must specify at which scale unit price is stored and used, and from which value line amount is calculated.

## 15. Rounding Percentages and Taxes

Percentages often have more digits than the final monetary amount. Rounding the rate too early and then multiplying by the calculation base can create deviations:

```java
BigDecimal base = new BigDecimal("1234.56");
BigDecimal exactRate = new BigDecimal("0.0825");
BigDecimal roundedRate = exactRate.setScale(2, RoundingMode.HALF_UP);

BigDecimal taxUsingExactRate = base.multiply(exactRate);
BigDecimal taxUsingRoundedRate = base.multiply(roundedRate);

System.out.println(taxUsingExactRate); // 101.851200
System.out.println(taxUsingRoundedRate); // 98.7648
```

A rate of 8.25% is represented as 0.0825. Rounding the rate to 0.08 significantly altered the calculation policy. Do not round a rate just because the final monetary result has two digits; round the monetary amount at the point required by regulations.

## 16. MathContext and Guard Digits Precision

In algorithms requiring finite precision, additional intermediate digits (guard digits) can be retained to reduce the impact of rounding before the final result. However, the number of extra digits must be determined by error analysis of the algorithm; there is no single universal number for every problem.

Example using a wider context for intermediate division and then rounding to output scale:

```java
MathContext working = new MathContext(20, RoundingMode.HALF_EVEN);

BigDecimal ratio = BigDecimal.ONE.divide(
    new BigDecimal("7"),
    working
);

BigDecimal output = ratio.setScale(6, RoundingMode.HALF_EVEN);
System.out.println(output); // 0.142857
```

Guard digits reduce deviation caused by truncating precision too early, yet do not turn repeating division into absolute exactness. For strict financial or scientific requirements, determine tolerance, analyze error, and define rounding boundaries.

## 17. Do Not Mix double into a Decimal Pipeline

If a pipeline starts with `double`, binary representation error can appear before applying RoundingMode. Rounding at the end cannot automatically restore the desired decimal value.

```java
double binaryValue = 0.1 + 0.2;
BigDecimal fromDouble = new BigDecimal(binaryValue);
BigDecimal fromText = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));

System.out.println(fromDouble);
System.out.println(fromText); // 0.3
```

For decimal data with business meaning, keep inputs as strings or use BigDecimal throughout the pipeline. If a source API only provides double, clearly define the conversion contract; `BigDecimal.valueOf(double)` usually yields a concise decimal representation corresponding to the double value, yet cannot recover information lost earlier.

## 18. Testing the Impact of Rounding Points

A test suite should include multiple kinds of data:

- Values just below the tie point, right on the tie point, and just above the tie point.
- Positive, negative, and zero values.
- Values with many excess digits and values with trailing zeros.
- Single line vs. multiple lines; small and large element counts.
- Divisions with finite results and repeating divisions.
- Line-by-line rounding vs. total rounding.
- Allocations with a remainder and without a remainder.
- Changing operation order when MathContext is applied.

Example test checking that two policies must produce two known results:

```java
BigDecimal value = new BigDecimal("1.235");
BigDecimal lineRounded = value.setScale(2, RoundingMode.HALF_UP);
BigDecimal eachLine = lineRounded.multiply(new BigDecimal("2"));
BigDecimal aggregate = value.multiply(new BigDecimal("2"))
    .setScale(2, RoundingMode.HALF_UP);

if (eachLine.compareTo(new BigDecimal("2.48")) != 0) {
    throw new AssertionError("Unexpected per-line result");
}
if (aggregate.compareTo(new BigDecimal("2.47")) != 0) {
    throw new AssertionError("Unexpected aggregate result");
}
```

Use `compareTo()` when checking numeric values because `BigDecimal.equals()` also considers scale. For example, 2.0 and 2.00 have the same numeric value yet are not equal under equals.

## 19. Auditing and Reproducibility of Results

For important calculations, sufficient information is needed to explain why the final result has that value:

- Initial input values and scale/unit.
- Formula or calculation rule version.
- Rounding boundaries of each step.
- Scale/precision and RoundingMode used.
- Intermediate values if reconciliation is needed.
- Configuration version or business rule in effect at calculation time.

It is not necessary to store every intermediate variable in every system. Log traces according to audit requirements, reproducibility, storage cost, and data sensitivity. Do not log personal information or secrets just for arithmetic debugging.

## 20. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Rounding each line and summing when rules require total rounding | Total deviates from expected result | Define rounding boundaries in the contract |
| Rounding only at the end when regulations require per line | Result cannot reconcile invoices/entries | Round properly for each business unit |
| Rounding rates before multiplying | Deviation can be much larger than one smallest unit | Keep exact rate from source data |
| Dividing with low precision then multiplying/dividing further | Deviation propagates to later steps | Choose sufficient intermediate precision or transform algorithm |
| Passing MathContext to every addition out of habit | Changes result and can make addition order-dependent | Only apply context when the algorithm needs precision limits |
| Dropping the remainder during allocation | Sum of parts does not equal original total | Have a deterministic residual distribution rule |
| Using display strings as input to later calculations | Loses un-displayed precision | Keep calculation values and display values separate |
| Creating BigDecimal from double and only rounding at the end | Source error remains | Use decimal input and BigDecimal throughout |
| Using equals to compare numbers without considering scale | Tests fail despite equal numeric values | Use compareTo when comparing numeric values |
| Testing only a single sample value | Misses ties, negative numbers, and cumulative remainders | Test boundaries and multiple lines |

## 21. Practice Exercises

### Exercise 1: Round Per Line or Total?

There are two lines, each equal to 1.235. Use HALF_UP and scale 2.

**Question:** How do the sum of line-rounded values and the sum rounded after adding differ?

**Answer:** Round per line: 1.24 + 1.24 = 2.48. Add first: 2.470 rounded to 2.47.

### Exercise 2: Intermediate Division

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);
BigDecimal result = BigDecimal.ONE.divide(new BigDecimal("3"), mc)
    .multiply(new BigDecimal("3"));
```

**Question:** Why is the result 0.999 instead of 1?

**Answer:** 1/3 was rounded to 0.333 before multiplying by 3.

### Exercise 3: Remainder Allocation

Divide 1.00 among three objects, each part scale 2 and HALF_UP.

**Question:** What is the sum of the three parts and what is the remainder?

**Answer:** Each part 0.33, sum 0.99, remainder 0.01. The system needs a remainder allocation rule.

### Exercise 4: Unit Price and Line Amount

Unit price is 0.3333, quantity is 3.

**Question:** Why does rounding unit price before multiplying produce a different result?

**Answer:** 0.3333 × 3 rounds to 1.00; whereas rounding 0.3333 to 0.33 and multiplying by 3 becomes 0.99.

### Exercise 5: Comparing BigDecimal

**Question:** Why does `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` return false?

**Answer:** equals considers both value and scale. Use compareTo to check whether two numeric values are equal.

## 22. Rules for Application in Modern Java

1. Define rounding boundaries per the business contract before writing calculations.
2. Distinguish line-by-line, step-by-step, group-by-group, and total rounding.
3. Keep BigDecimal exact in intermediate additions/multiplications when a rounding point has not been reached.
4. Only pass MathContext into an operation when wanting to limit precision right at that step.
5. Choose intermediate precision sufficient for the algorithm; there is no universal guard digit count for every problem.
6. Explicitly specify how to handle remainders when allocating a total across multiple objects.
7. Keep calculation values, rounded business values, and display strings separate when they have different meanings.
8. Do not introduce double into a decimal pipeline if the contract requires exact decimals.
9. Test ties, negative numbers, zero, multiple lines, repeating division, residuals, and changing operation order.
10. Use compareTo when checking BigDecimal numeric values and record rounding rules needed for audit.

The impact of intermediate rounding is not limited to a few trailing digits. It can change total amounts, ratios, allocations, and the outcome of the entire pipeline. When rounding points, scale/precision, modes, and remainder handling are clearly specified, results will be consistent and explainable/reconcilable in modern Java.

## API References

- [BigDecimal — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [MathContext — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
- [RoundingMode — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
