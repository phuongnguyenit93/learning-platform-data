# Boundaries of Integers, Floating-Point Numbers, and Representation Precision

Boundary value analysis focuses on points where system behavior can switch from valid to invalid, or from one business outcome to another. With numeric data, defects frequently surface at minimum and maximum limits, smallest increment steps, data-type limits, and rounding points. An off-by-one comparison, arithmetic overflow, or small representation error can alter the system's decision.

Designing tests for integers and real numbers requires understanding the business-allowed domain, how data is stored, and comparison rules. Integers have discrete values, so adjacent elements can be determined by adding or subtracting one unit. Real numbers mathematically take infinitely many values in an interval, yet computers represent only a finite set. For decimal numbers with rounding rules, "adjacent values" depend on the specified business precision.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with clear inputs, expected outcomes, and traceability. This article presents how to identify integer boundaries, real-number boundaries, representation precision, and how to build reproducible tests.

## 1. Identifying the Right Boundary Type to Test

A numeric field can be subject to several types of limits simultaneously. Before selecting data, distinguish these boundary types:

| Boundary type | Meaning | Example |
|---|---|---|
| Business boundary | Limit imposed by product rules or policies | Age 18 to 65; minimum order 100,000 VND |
| Data-type boundary | Limit representable by storage type or protocol | Signed 32-bit integer; decimal type with fixed precision and scale |
| Format boundary | Limit on digit count, decimal digits, or input form | At most 2 digits after decimal point |
| Calculation boundary | Limit arising during addition, multiplication, division, or conversion | Sum of quantities exceeds integer domain; multiplication causes overflow |
| Rounding boundary | Point where rounding rules change the result | 1.005 rounds to 1.01 under half-up at two decimal places |
| Floating-point comparison boundary | Point near a value where representation error affects a condition | Comparing calculated result against threshold 0.3 |

A value may lie inside the business domain yet be unrepresentable by the data type in use. Conversely, a data type may store a huge value that business rules forbid. Tests must cover both limit layers and verify proper handling at each layer.

## 2. Integer Boundaries

Integers have a discrete domain. If a field accepts every integer from `min` to `max`, inclusive on both endpoints, the valid value set is:

`min <= x <= max`

For this domain, values typically chosen on both sides of each boundary are:

- Lower side: `min - 1`, `min`, `min + 1`.
- Upper side: `max - 1`, `max`, `max + 1`.

For example, a policy allows users aged 18 to 65, inclusive of both limit ages:

| Test | Age value | Expected outcome |
|---|---:|---|
| INT-01 | 17 | Reject as below minimum age |
| INT-02 | 18 | Accept at lower boundary |
| INT-03 | 19 | Accept immediately inside lower boundary |
| INT-04 | 64 | Accept immediately inside upper boundary |
| INT-05 | 65 | Accept at upper boundary |
| INT-06 | 66 | Reject as exceeding maximum age |

If the requirement specifies a strict condition, such as `min < x < max`, then `min` and `max` themselves are invalid. You cannot reuse the same expected results as when endpoints are included. Express specification conditions clearly before writing tests.

### 2.1. Boundaries When Increment Step Is Greater Than One

Not every integer field accepts every consecutive integer. A field might require quantities to be multiples of 5, page numbers starting at 1 and incrementing by 1, or version numbers spaced by specific rules.

If the valid domain increases by step `s`, valid values near the boundary can be `min` and `min + s` on the inside, and the closest out-of-domain value `min - s` (if that value can be sent by the input domain). For example, package quantity must be a multiple of 5 and not less than 10:

| Value | Expected outcome |
|---:|---|
| 5 | Invalid as below minimum |
| 10 | Valid at lower boundary |
| 15 | Valid at next step |
| 12 | Invalid for not matching increment step |

In this case, testing only `min - 1`, `min`, and `min + 1` is insufficient to verify the step rule. Add a value off the valid grid, such as 12, and the adjacent valid value 15.

### 2.2. Integer Type and Calculation Boundaries

Integer types have their own storage limits. For instance, a signed 32-bit integer typically ranges from `-2^31` to `2^31 - 1`. If a calculation exceeds this domain, depending on language and data type, the system may report an error, wrap around, promote to a wider type, or exhibit undefined behavior per platform contract.

Tests should check:

- Minimum and maximum values allowed by the data type.
- Values immediately outside the representable domain when the input protocol permits sending them.
- Addition or subtraction at boundaries, such as `MAX + 1` and `MIN - 1`.
- Multiplication whose product exceeds the domain even though each operand is valid.
- Conversions between signed and unsigned types, or between narrow and wide types.
- Parsing numeric strings with many digits, negative signs, plus signs, or leading zeros per API contract.

For example, two quantities are both within limits yet their sum exceeds storage-type limits. Validating only individual inputs can miss overflow during addition. Therefore, test inputs, intermediate results, and final results.

## 3. Real and Decimal Number Boundaries

Real numbers can be described in several ways. In business workflows, users commonly enter decimals like 12.50 or 0.125. Internally, values may be stored as binary floating-point numbers, exact decimal numbers, or scaled integers. These storage representations behave differently during comparison and arithmetic.

### 3.1. Real Numbers with Specified Decimal Precision

If a requirement states a monetary field has two decimal places, the smallest valid unit is 0.01. With threshold 500,000.00, adjacent values at business precision are:

| Position | Value | Meaning |
|---|---:|---|
| Immediately below | 499,999.99 | Valid value immediately below threshold |
| At boundary | 500,000.00 | Value right at threshold |
| Immediately above | 500,000.01 | Valid value immediately above threshold |

This boundary selection fits when the system accepts only two decimal places. Do not use a number like `499999.999999` if the input contract specifies at most two decimal places; that would be a format or scale test, not an adjacent value at business precision.

### 3.2. Binary Floating-Point Numbers

Types like `float` or `double` typically store numbers in binary floating-point format. A terminating decimal such as 0.5 has an exact binary representation, whereas numbers like 0.1 and 0.2 usually lack finite binary representations. Computers store the nearest representable value, so an operation like `0.1 + 0.2` can yield a result close to 0.3 rather than exact 0.3.

This can affect comparison conditions:

```text
if (calculatedTotal == 0.3) {
    // branch might not execute as expected
}
```

For floating-point numbers, exact equality comparison is usually unsuitable for computed results. Verification should rely on a tolerance derived from requirements and calculation precision. A common comparison form is:

`abs(actual - expected) <= max(absTolerance, relTolerance * max(abs(actual), abs(expected)))`

Where:

- `absTolerance` is absolute tolerance, useful when values are near 0.
- `relTolerance` is relative tolerance, scaling tolerance with value magnitude.
- Thresholds must stem from requirements on precision, units, and acceptable error.

Do not pick an arbitrary epsilon for all numeric fields. Too wide a tolerance lets tests accept significant errors; too narrow a tolerance causes tests to fail on representation differences with no business significance.

### 3.3. Adjacent Representable Values

For floating-point numbers, a fixed decimal step cannot describe the next value across all magnitudes. The spacing between adjacent representable values depends on number magnitude. At larger magnitudes, spacing between consecutive representable values generally increases.

When testing closely around a threshold `b`, you can use the concept of the immediately preceding and succeeding representable values, typically generated by equivalents of `nextafter(b, -infinity)` and `nextafter(b, +infinity)` where supported. These values are useful for testing numerical algorithms, math libraries, or comparison conditions at machine representation level.

However, not every business test needs ULP (unit in the last place) or adjacent representable value testing. If requirements accept only two decimal places, use step 0.01 for business tests; reserve binary-adjacent value testing for components where floating-point error matters.

## 4. Precision, Scale, and Rounding

Precision and scale are commonly used to describe decimal types. Precision is the total number of digits that can be stored; scale is the number of digits in the fractional part. For example, `DECIMAL(8,2)` typically allows up to eight digits total, with two digits to the right of the decimal point. Maximum type bounds and sign conventions must be checked against the specific database engine or platform used.

For decimal fields, test these groups:

- Values matching exact scale, such as 12.34 when scale is 2.
- Values with fewer decimal digits, such as 12.3; verify whether the system zero-pads automatically.
- Values with more decimal digits, such as 12.345; verify whether the system rejects or rounds.
- Values at precision limits and values exceeding limits.
- Negative values, 0, and very small values if business rules allow or must reject them.

Rounding is a business rule, not something left to language or database defaults inadvertently. Common policies include half-up, half-even, floor, and truncate; they can yield different outcomes at midpoints. For instance, when rounding to two decimal places, 1.005 may yield 1.01 under half-up or 1.00 under half-even depending on retained digits and tie-breaking rules. Clarify negative number handling and when rounding happens.

Example test set for half-up rule to two decimal places:

| Decimal input | Expected rounded result |
|---:|---:|
| 1.004 | 1.00 |
| 1.005 | 1.01 |
| 1.006 | 1.01 |
| -1.005 | -1.01 if half-up policy is defined as rounding away from 0 at midpoints |

This table holds only when the system uses exact decimal arithmetic and the policy is defined as described. If inputs are converted to binary float before rounding, values near the midpoint may be stored slightly lower or higher, yielding unexpected results. Tests must identify data types at every step, not just values displayed on the UI.

## 5. Selecting Boundary Testing Techniques by Number Type

### 5.1. Two-Value and Three-Value Testing

Two-value boundary testing typically picks values immediately inside and immediately outside the boundary. Three-value testing adds an adjacent value further inside or outside to improve detection of off-by-one errors.

For an inclusive lower boundary `min`, you can choose `min - 1`, `min`, and `min + 1`. For an inclusive upper boundary `max`, choose `max - 1`, `max`, and `max + 1`. For fixed-scale decimals, "immediately adjacent" must follow scale; for binary floats, consider adjacent representable values if the goal is testing numerical algorithms.

### 5.2. Combining Boundaries and Equivalence Partitions

Boundaries are typically where two equivalence partitions meet. Test at least one typical representative of each partition along with values near transition points. If a field has multiple independent boundaries—such as an amount having both min and max—test both sides and values right at each limit.

If a boundary depends on another field—for instance, credit limit varying by account type—test boundaries under each condition that alters the limit. Do not mechanically multiply every boundary across every field; prioritize interactions driven by real rules or risks.

### 5.3. Testing Calculation Output Boundaries

Beyond inputs, calculation results can also hit boundaries. For instance, unit price and quantity are each valid, yet their product exceeds total amount limits; or each item is below max while their sum exceeds max. Design tests for:

- Accumulating sums up to the exact limit and one step beyond.
- Multiplying two valid operands to produce a result exceeding the storage domain.
- Dividing by very small numbers, dividing by 0, or producing non-finite results if the numeric type permits.
- Unit or scale conversions that lose significant digits.
- Per-line rounding versus final-total rounding.

Expected outcomes must specify whether the system rejects, clamps, rounds, or promotes to a wider data type. Never assume overflow will always throw an exception or always be caught.

## 6. Test Design Example for a Monetary Field

Suppose an API accepts `amount` in currency units, allowing 0.00 to 999,999.99, up to two decimal places, disallowing negatives, and using half-up when calculating tax to two decimal places. This is a hypothetical policy for illustration; real systems must use confirmed limits and rules.

| Test ID | Input | Objective | Expected outcome |
|---|---:|---|---|
| AMT-01 | -0.01 | Below lowest boundary | Reject because amount is negative |
| AMT-02 | 0.00 | Right at lowest boundary | Accept if 0 is allowed |
| AMT-03 | 0.01 | Smallest valid step | Accept |
| AMT-04 | 999,999.98 | Immediately below upper boundary | Accept |
| AMT-05 | 999,999.99 | Right at upper boundary | Accept |
| AMT-06 | 1,000,000.00 | Above upper boundary | Reject as exceeding business limit |
| AMT-07 | 12.3 | Fewer digits than scale | Accept and normalize to 12.30 if contract specifies |
| AMT-08 | 12.345 | Exceeds scale | Reject or round per API contract; behavior must not be undefined |
| AMT-09 | 1.005 | Rounding midpoint | 1.01 under half-up |
| AMT-10 | Value exceeding storage precision | Data-type boundary | Return controlled error, do not truncate or store wrong value |

For AMT-08, confirm policy before locking the expected result. If the API rejects more than two decimal places, tests must check the message and error code. If the API rounds automatically, tests must check the rounding rule and stored value. One generic expected result cannot cover two different contracts.

## 7. Example of Testing Floating-Point Error

Suppose a component calculates distance using `double` and decides whether a point lies within radius `r`. The mathematical rule is that distance `d` does not exceed `r`. Tests must examine three cases around the threshold:

| Test | Relation between d and r | Expected outcome |
|---|---|---|
| GEO-01 | `d` less than `r` by a meaningful amount per required precision | Inside region |
| GEO-02 | `d` right at threshold per reference data | Inside region if boundary is inclusive |
| GEO-03 | `d` greater than `r` by an amount exceeding allowed tolerance | Outside region |

If data goes through multiple floating-point operations, tests must specify a tolerance fitting the unit and algorithmic error. You may add near-threshold cases within tolerance to verify handling policy, but do not treat every small discrepancy as valid. Include tests on both sides of the tolerance threshold to detect overly wide epsilons.

When checking machine representation level, generate floating-point values immediately before and after the threshold using language-appropriate tools. Record numeric type, printed decimal value, and actual representation if possible. This helps reproduce defects where recording only a rounded decimal string may be insufficient.

## 8. Writing Traceable Test Cases

A boundary value test needs enough details for others to understand why those values were chosen and re-run them:

| Field | Information to record |
|---|---|
| Test ID | Unique identifier |
| Requirement | Requirement ID and confirmed limit expression |
| Data type | Integer, float, double, decimal, or specific API/database type |
| Boundary | Business boundary, data-type boundary, scale, or rounding point |
| Input value | Exact value, unit, and transmitted format |
| Preconditions | Account state, precision/scale configuration, and related data |
| Execution steps | API, action, or calculation to run |
| Expected outcome | Accept, reject, normalized/rounded value, or controlled error |
| Evidence | Return value, stored data, logs, or error code |

For real numbers, record both how data is constructed and data types at each step. A literal `0.3` and the result of adding `0.1 + 0.2` can enter the program along different paths. For currency, record smallest unit, scale, rounding rule, and when rounding occurs.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `min - 1` for every numeric field | Wrong for decimals with scale or fields with step > 1 | Identify smallest valid unit and step |
| Confusing business boundaries with data-type boundaries | May miss overflow or wrongly reject valid values | Test both domains and intermediate calculations |
| Exact equality comparison on floats | Flaky tests or wrong comparison branches | Use justified tolerance or appropriate decimal type |
| Using one epsilon for all magnitudes | Accepts errors that are too large or too small | Define absolute/relative tolerance per domain |
| Treating displayed decimals as actual stored values | Misses binary-float conversion error | Inspect storage types and conversions |
| Leaving rounding unspecified | Results differ across languages, libraries, or databases | Explicitly specify half-up, half-even, truncate, or other policy |
| Testing only inputs without testing calculation outputs | Misses overflow, scale loss, or wrong rounding | Write tests for addition, multiplication, division, and aggregation |
| Choosing non-homogeneous partitions | Representative values fail to cover all branches | Partition by behavior and confirm rules |

## 10. Design and Review Process

1. **Read business conditions:** determine min, max, boundary inclusivity/exclusivity, unit, step, and rounding rule.
2. **Identify data types:** clarify types at UI, API, processing layer, and database; record precision, scale, and storage domain.
3. **Partition inputs:** separate valid, invalid, and distinct-behavior partitions; do not merge invalid inputs if responses differ.
4. **Select boundary values:** take values at the boundary, immediately inside, and immediately outside at the smallest meaningful step.
5. **Check calculations:** inspect overflow, underflow, accumulated error, type conversions, rounding, and intermediate results.
6. **Choose comparison method:** use exact comparison for integers/exact decimals; use tolerance or adjacent representable value checks for floating-point numbers as required.
7. **Write expected results:** specify accept, reject, normalization, rounding, or controlled error; confirm unclear rules with the business owner.
8. **Trace and maintain:** link tests to requirements, boundaries, and data types; update when limits, scale, or storage platforms change.

Before finishing, check: are both sides of every boundary covered; is the exact boundary value tested; does the smallest step match the business unit; are business boundaries separated from data-type boundaries; can intermediate calculations overflow; are scale and rounding rules clear; and is floating-point tolerance grounded in measurement?

## 11. Conclusion

Integer boundary testing relies primarily on adjacent discrete values, type limits, and calculation outputs. Real-number testing must consider both business precision and how computers represent values. For fixed-scale decimals, the smallest step comes from allowed decimal places; for binary floating-point numbers, spacing between representable values varies with magnitude and comparisons require appropriate tolerance.

A strong test suite must establish the right boundary type, unit, data type, and rounding policy; test at the boundary and both sides; and verify calculation results. When every value links to requirements and clear expected outcomes, boundary tests expose off-by-one errors, overflows, scale bugs, and representation errors before they reach users.
