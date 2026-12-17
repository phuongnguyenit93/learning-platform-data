# Floating-Point Numbers, Precision, and Special Values

## Learning Objectives

Within the **Data Representation** chapter of **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes**, this lesson enables you to:

1. Explain how floating-point numbers represent real numbers using sign, exponent, and significand.
2. Understand why many decimal numbers have no finite binary representation, and why operations can introduce rounding errors.
3. Distinguish precision, resolution, ULP, absolute error, and relative error.
4. Identify normalized numbers, subnormal numbers, signed zero, infinity, and NaN.
5. Predict the impact of rounding, overflow, underflow, cancellation, and operation order.
6. Choose appropriate ways to compare, accumulate, transmit, and test numbers according to program requirements.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not tied to any single programming language. This lesson uses IEEE 754 as a widely adopted model for explanation, without assuming every device, file format, library, or operation shares the exact same numeric types or rounding modes.

## 1. What Problem Do Floating-Point Numbers Solve?

Programs often need to represent quantities with fractional parts or very wide ranges: distances, durations, velocities, temperatures, probabilities, measurements, or intermediate values in scientific computing. Integers have exact precision within their representable range, but cannot directly represent arbitrary fractions. One common approach is to use **floating-point numbers**.

Floating-point numbers store a finite number of bits to approximate a very wide set of values. Rather than storing individual decimal digits, the representation typically consists of:

- **Sign:** whether the number is positive or negative.
- **Exponent:** the scale or order of magnitude of the value.
- **Significand (also called coefficient/mantissa in some literature):** the significant digits.

The idea is close to scientific notation:

~~~text
6.25 × 10^3
6.25 × 10^-3
~~~

In binary representation, the base is typically 2:

~~~text
1.101 × 2^4
1.101 × 2^-4
~~~

The exponent lets a fixed number of significand bits cover both very large and very small numbers. In return, **values that do not fall exactly on the representable grid must be rounded** to a storable value.

## 2. IEEE 754 Structure: Sign, Exponent, and Fraction

IEEE 754 defines multiple floating-point formats and rules for operations. Two common binary formats are binary32 and binary64:

| Format | Total bits | Sign bit | Exponent bits | Stored fraction bits | Significand precision of normalized numbers |
| --- | ---: | ---: | ---: | ---: | ---: |
| **binary32** | 32 | 1 | 8 | 23 | 24 significant bits (with implicit leading 1) |
| **binary64** | 64 | 1 | 11 | 52 | 53 significant bits (with implicit leading 1) |

In a normalized number, the first bit of the base-2 significand is always 1, so it usually does not need to be stored explicitly; it is called the **implicit leading bit**. Consequently, binary32 has 24 bits of significand precision even though the fraction field occupies 23 bits.

### Computing the Value of a Normalized Number

For binary formats whose stored exponent is neither all 0s nor all 1s:

\[
x = (-1)^s \times (1.f)_2 \times 2^{e-\text{bias}}
\]

Where:

- \(s\) is the sign bit: 0 for positive, 1 for negative.
- \(f\) is the fraction field; \((1.f)_2\) is the binary significand with a leading 1 bit.
- \(e\) is the stored exponent value.
- **bias** is the exponent offset, used to store potentially negative exponents in an unsigned bit field.

For binary32, bias is 127; for binary64, bias is 1023.

Example of a normalized binary number:

~~~text
1.101₂ × 2³
= (1 + 1/2 + 0/4 + 1/8) × 8
= 1.625 × 8
= 13
~~~

Flipping the sign bit with the same significand and exponent represents -13.

### Special Bit Patterns

Not every bit pattern follows the normalized number formula:

| Exponent field | Fraction field | Value kind |
| --- | --- | --- |
| All 0 bits | All 0 bits | +0 or -0, depending on sign bit |
| All 0 bits | Non-zero | Subnormal number (or denormal in older terminology) |
| Neither all 0s nor all 1s | Any | Finite normalized number |
| All 1 bits | All 0 bits | +Infinity or -Infinity, depending on sign bit |
| All 1 bits | Non-zero | NaN (Not a Number) |

These special patterns let the format represent values outside the finite range and handle boundary cases without introducing separate wrapper types.

## 3. Why Is 0.1 Not Represented Exactly in Binary?

In base 10, 0.1 has a finite representation. In base 2, this fraction is:

\[
0.1_{10} = 0.0001100110011\ldots_2
\]

The bit sequence repeats infinitely, so a format with finite bits cannot store it exactly. The value is rounded to the nearest representable binary number under the active rounding mode.

A reduced rational fraction has a finite binary representation **if and only if its denominator is a power of 2**. For example:

| Decimal value | Binary representation | Finite? |
| --- | --- | --- |
| 0.5 | 0.1₂ | Yes |
| 0.25 | 0.01₂ | Yes |
| 0.125 | 0.001₂ | Yes |
| 0.1 | 0.000110011...₂ | No |
| 0.2 | 0.00110011...₂ | No |
| 0.3 | 0.01001100...₂ | No |

Therefore, the floating-point operation `0.1 + 0.2` can yield a result close to 0.3, yet not necessarily equal to the exact floating-point value produced when writing the literal 0.3. This is a property of finite representation, not a language-specific bug.

### Stored Value vs. Displayed Value

A tool may display a short string like `0.1` even though internally it stores a nearby binary value. Formatters typically choose the shortest decimal string that parses back to the exact original bit pattern. Thus:

- The displayed string does not necessarily reveal all underlying bits.
- Two numbers with different representations may print as the same string if formatted with too few digits.
- Printing more digits can expose representation error without altering the stored value.
- Converting a number to text and parsing it back can lose precision if the digit count or format is insufficient.

## 4. Precision and Resolution Are Not Uniform Across the Number Line

Floating-point numbers have **finite precision**. Within a given format, the number of significant bits is roughly fixed, while the spacing between representable values changes with the magnitude of the number.

Near small values, representable numbers are packed closely together. At large magnitudes, the spacing widens. This differs from integers, whose step size is always 1 within the valid range.

### Example of Spacing Between Consecutive Numbers

For binary64:

- From 1 to the next representable number upward, the spacing is \(2^{-52}\).
- Around \(2^{52}\), the spacing between representable numbers is 1.
- Around \(2^{53}\), the spacing between representable numbers is 2.

Hence, binary64 can represent every integer exactly in the interval \([-2^{53}, 2^{53}]\), but cannot represent **every integer** exactly beyond that threshold. For instance, a sufficiently large odd integer can be rounded to an adjacent even integer.

For binary32, the corresponding boundary for all consecutive integers is ±2^24.

## 5. ULP, Absolute Error, and Relative Error

These three concepts help describe error more accurately:

| Concept | Meaning | Used to answer |
| --- | --- | --- |
| **ULP (unit in the last place)** | Spacing between adjacent representable values in the region under consideration, per ULP measurement convention | By how many units in the last significant digit does the result differ? |
| **Absolute error** | \(|x_{\text{approx}} - x_{\text{ref}}|\) | By how many measurement units does the value deviate? |
| **Relative error** | Absolute error divided by the magnitude of the reference value, when division is meaningful | How large is the error relative to the value's scale? |

ULP varies with the scale of the number; at power-of-2 boundaries, the spacing below and above can differ. Measuring ULP across negative numbers, positive numbers, and NaN also requires specific bit-ordering conventions.

### Intuitive Example

Suppose two measurements share the same absolute error of 0.001:

| Reference value | Absolute error | Relative error |
| ---: | ---: | ---: |
| 1 | 0.001 | 0.1% |
| 1000 | 0.001 | 0.0001% |

The same absolute error can be significant for a small quantity yet negligible for a large one. Conversely, relative error becomes hard to interpret when the reference value is near 0; in that case, an absolute threshold or a combined criterion is needed.

### Choosing a Comparison Threshold

An approximate comparison often combines both absolute and relative thresholds:

\[
|a-b| \leq \max(\varepsilon_{\text{abs}},
\varepsilon_{\text{rel}}\times\max(|a|,|b|))
\]

Where:

- \(\varepsilon_{\text{abs}}\) handles values near 0.
- \(\varepsilon_{\text{rel}}\) handles error proportional to magnitude.

There is no single epsilon suited for every problem. Thresholds must be grounded in measurement units, sensor accuracy, accumulated error, value scale, and business requirements. If exact bit-structure matching is needed, use appropriate bit/equality comparison instead of epsilon.

## 6. Rounding: Results Must Select a Representable Value

When a mathematical result falls between two representable floating-point values, the system must pick one. This is **rounding**.

IEEE 754 defines multiple rounding directions. Commonly referenced modes include:

| Mode | General meaning |
| --- | --- |
| **Round to nearest, ties to even** | Choose the nearest number; if exactly halfway between two choices, choose the one with an even last digit/significand |
| **Round toward zero** | Drop the excess beyond precision in the direction toward 0 |
| **Round toward +∞** | Choose the result in the direction of positive infinity |
| **Round toward −∞** | Choose the result in the direction of negative infinity |

Many standard operations use round-to-nearest, ties-to-even under the environment's default configuration, but you should not assume every API, hardware unit, or processing mode keeps this default. Special operations, decimal libraries, or performance modes may have different rules.

### Why Is Ties-to-Even Useful?

If every exact tie rounded upward, bias could accumulate in one direction across certain calculation chains. Choosing the side with an even significand helps reduce systematic bias in many statistical cases. It **does not eliminate rounding error** and does not guarantee exact aggregate results.

### Rounding at Every Step

Floating-point operations typically round intermediate results to the target format. Therefore:

~~~text
(a + b) + c
~~~

may differ from:

~~~text
a + (b + c)
~~~

Real-number addition in mathematics is associative, whereas finite-precision floating-point addition **is not always associative**. Evaluation order can change the result.

## 7. Accumulated Error and Numerical Cancellation

### Accumulated Error

When repeating additions or multiplications, rounding error from each step can propagate into subsequent results. The degree of impact depends on step count, data, ordering, and algorithm stability.

Example of adding a very small number to a very large number:

~~~text
x = 1e16
y = -1e16
z = 1

(x + y) + z
x + (y + z)
~~~

In binary64 under round-to-nearest, ties-to-even, computing `x + y` first yields 0; adding `z` then yields 1. In the other grouping, `y + z` lies halfway between two adjacent binary64 values at the 10^16 scale and rounds to `-1e16`; adding `x` therefore yields 0. The two results are 1 and 0 even though real algebra gives the same result. This example demonstrates how evaluation order can substantially alter the outcome.

For summing many numbers, techniques such as **pairwise summation** or **compensated summation (Kahan)** can reduce error in appropriate cases. They do not make the computation exact and incur extra computational cost.

### Catastrophic Cancellation

When subtracting two nearly equal numbers, shared significant digits cancel out. Small absolute errors in each operand can become a large relative error in the result.

Conceptual example:

~~~text
a = 1.23456789
b = 1.23456780
result = a - b
~~~

The result is much smaller than either operand. If `a` and `b` were previously rounded, the relative error of `result` can be large. In numerical algorithms, formulas sometimes need algebraic reformulation to avoid subtracting two nearly equal values.

## 8. Normalized and Subnormal Numbers

Normalized numbers use an implicit leading 1 bit in the binary significand. This maximizes precision across the normal value range.

When a value approaches 0 and can no longer stay normalized without exceeding the lower exponent limit, IEEE 754 formats can use **subnormal numbers**:

\[
x = (-1)^s \times (0.f)_2 \times 2^{1-\text{bias}}
\]

Subnormal numbers have no implicit leading 1 bit; the significand starts with 0. They allow spacing between values to shrink gradually toward 0, providing **gradual underflow** rather than abruptly flushing all small values to 0.

### Benefits and Costs

- Allows representing values smaller than the smallest positive normalized number.
- Retains some information as results approach 0.
- Relative precision decreases within the subnormal range.
- Some hardware or performance modes process subnormals more slowly or enable flush-to-zero / denormals-are-zero; behavior then differs from full gradual underflow.

You should not assume every CPU/runtime always preserves subnormals or handles them at the same cost. If a problem depends on very small values, check the actual arithmetic mode and hardware.

## 9. Overflow, Underflow, and Infinity Values

### Overflow

Overflow occurs when a result exceeds the finite range of the target format. Under common IEEE 754 operations and default rounding modes, the result may be +Infinity or -Infinity. Under certain other rounding modes, the result may be the largest finite value of the same sign instead of infinity.

Example:

~~~text
very_large_finite_number * 2
    -> +Infinity   (under applicable rounding)
~~~

Infinity can continue participating in operations. For example, a finite number divided by infinity can give 0; infinity plus a finite number remains infinity of the same sign; infinity minus itself produces NaN.

### Underflow

Underflow relates to very small results near 0. With gradual underflow, results may become subnormal before eventually rounding to 0. The underflow flag in IEEE 754 has specific conditions tied to tiny and inexact results; not every subnormal result necessarily sets the underflow flag.

### Positive and Negative Infinity

Two infinity values represent the upper positive and lower negative bounds in floating-point arithmetic:

- +Infinity is greater than every finite number.
- -Infinity is less than every finite number.
- +Infinity + (+Infinity) = +Infinity.
- +Infinity + (-Infinity) produces NaN.
- Dividing a non-zero finite number by 0 can produce infinity and the division-by-zero flag, per IEEE 754 rules.

Infinity is not an extremely large finite number. When it appears, check whether it is a valid result of the mathematical model or a sign that data or calculations have gone out of range.

## 10. NaN — Not a Number

**NaN** is a special value representing a non-numeric result under floating-point rules. It can arise from operations that have no real result in that arithmetic domain, such as:

- 0/0.
- +Infinity - Infinity.
- 0 × Infinity.
- Square root of a negative number in real floating-point operations.

IEEE 754 has **quiet NaN (qNaN)** and **signaling NaN (sNaN)**. qNaN typically propagates through operations without trapping; sNaN is designed to signal when used in certain operations and may raise an invalid-operation exception before becoming a qNaN. Specific behavior also depends on the operation and environment.

### NaN Behaves Differently from Ordinary Numbers

- NaN is not equal to itself under standard arithmetic comparison.
- Ordered comparisons `<`, `>`, `<=`, `>=` with NaN typically return false.
- Inequality checks may return true because NaN does not equal itself.
- Use the `isNaN` check provided by the environment rather than testing `x != x` in general code.
- NaN can carry payload bits to aid diagnostics, though payloads may be altered or lost across operations/conversions.

Logic example:

~~~text
x = NaN
x == x       -> false
x < 10       -> false
x > 10       -> false
isNaN(x)     -> true
~~~

If NaN enters an aggregate calculation, it can propagate and turn the final result into NaN. Therefore, input data must be validated when the contract forbids special values.

## 11. Signed Zero: +0 and -0

IEEE 754 has two representations of zero: **positive zero (+0)** and **negative zero (-0)**. They compare equal in ordinary arithmetic comparisons, yet can yield different results in certain operations:

| Operation | Observable result |
| --- | --- |
| +0 = -0 | true in arithmetic comparison |
| 1 / +0 | +Infinity, under default non-trapping IEEE 754 rules |
| 1 / -0 | -Infinity |
| signbit(-0) | indicates negative sign if supported by API |
| abs(-0) | +0 |

Negative zero can arise from rounding a very small negative value, operations involving negative numbers, or negation. It is useful in certain limit algorithms and mathematical functions where the direction approaching 0 carries information.

Do not indiscriminately replace every -0 with +0 if an algorithm relies on sign. Conversely, when displaying to users, normalization may be needed to avoid confusion if the sign of zero carries no business meaning.

## 12. Exceptions and Status Flags in IEEE 754

IEEE 754 defines several exception conditions commonly reflected via status flags:

| Condition | Meaning | Example |
| --- | --- | --- |
| **Invalid operation** | Operation has no valid arithmetic result in the format | 0/0, Infinity - Infinity |
| **Division by zero** | Non-zero finite number divided by 0 | 1/0 |
| **Overflow** | Result exceeds finite range | Very large number multiplied by 2 |
| **Underflow** | Result is too small and inexact per standard conditions | Small value rounded into subnormal/0 range |
| **Inexact** | Result had to be rounded because it could not be represented exactly | Many additions, divisions, or base conversions |

In many common environments, operations return a value (such as infinity or NaN) and set a flag instead of halting the program. Some APIs allow trapping or configurable exception handling. **Not every language or runtime exposes flags and traps in the same way.**

If a program checks only the final result, it may miss the initial operation that caused overflow or an invalid condition. In numerical analysis, checking flags after critical computation blocks or checking finiteness of results can be useful.

## 13. Comparing Floating-Point Numbers Properly

### Do Not Use Exact Equality for Every Approximate Calculation

If two values are produced by different sequences of operations, rounding errors may separate them by a few ULPs. Direct comparison with exact equality may fail even when they are considered equivalent from a business perspective.

However, **you should not always replace exact equality with epsilon**:

- When checking a sentinel or an exact value (such as 0, or a specified bit pattern), exact comparison may be necessary.
- When comparing measurements or approximate results, error thresholds must be based on units and requirements.
- When comparing very small numbers, using relative error alone can be unstable.
- If data contains NaN or infinity, handle them separately before approximate comparison.

### Combined Comparison Pattern

~~~text
approx_equal(a, b, abs_epsilon, rel_epsilon):
    if a or b is NaN:
        return false

    if a == b:
        return true   // includes same-sign infinities and +0/-0

    if either value is infinite:
        return false

    diff = abs(a - b)
    threshold = max(
        abs_epsilon,
        rel_epsilon * max(abs(a), abs(b))
    )
    return diff <= threshold
~~~

This is illustrative pseudocode, not a drop-in function for every numeric type. You must decide policies for NaN, signed zero, infinity, units, data types, and thresholds based on the problem.

## 14. Converting Between Binary, Decimal, and Text

A floating-point number may be:

- Parsed from a decimal string into a binary representation.
- Printed from a binary representation into a decimal string.
- Converted to a lower- or higher-precision format.
- Stored in a file or transmitted over a network protocol.

Each conversion can introduce rounding. If a string lacks enough digits to recover the exact original bit pattern, reading it back can produce a different value.

### Binary Storage

Storing the raw bit pattern of the format (binary32/binary64) preserves the exact value of that format, provided that:

- Format and size are clearly defined.
- Byte order is handled properly.
- Both sides follow the same representation rules.
- No intermediate conversion or normalization alters the bits.

This is a suitable option when exchanging binary data between systems that agree on a protocol.

### Text Storage

Text is readable and easy to debug, but enough digits must be chosen to recover the intended value. Number formatters often provide a **round-trip** mode so that the string parses back into the exact bit pattern of the original value.

Do not arbitrarily truncate strings to 2 or 3 decimal places when data requires high precision. For exchange formats like JSON, the JSON standard does not define NaN or Infinity tokens; applications need an explicit convention, such as `null`, tagged strings, or a structure with `kind` and `value` fields. Both sides must agree on how to handle them.

### Monetary Amounts and Unit-Exact Quantities

Do not use binary floating-point as the default choice for monetary values or discrete quantities requiring exact unit precision. Alternatives include:

- **Integers in the smallest unit** (e.g., cents or the smallest currency unit permitted by business rules).
- **Decimal/fixed-point** with defined decimal places and rounding rules.
- A rational/fraction representation when exact numerator and denominator must be kept.

Choose the representation based on business rules, not merely the convenience of built-in data types.

## 15. Reproducibility Across Platforms

The exact same formula does not always yield the exact same bit pattern across all environments. Differences can arise from:

- Different intermediate formats or internal precision.
- Different addition/multiplication ordering due to parallelization.
- **Fused multiply-add (FMA):** multiply and add performed with one rounding instead of two, producing different results.
- Different rounding modes or floating-point environment state.
- Flush-to-zero / denormals-are-zero options.
- Different math libraries and approximation algorithms for functions like `sin`, `cos`, `exp`, or `log`.
- Compiler/runtime optimizations that reorder or elide intermediate operations where permitted.

If **bitwise reproducibility** is required, you must control format, rounding mode, operation order, library algorithms, FMA, subnormal handling, and parallelization. If results only need to stay within a tolerance, define the tolerance and verify against the error bound rather than demanding identical bits.

## 16. Practical Principles

1. **Choose a format with sufficient precision:** binary32 uses less memory than binary64 but has fewer significant bits; evaluate range, resolution, and allowable error.
2. **Do not assume decimal numbers have exact binary representations:** especially for fractions like 0.1, 0.2, or ratios.
3. **Avoid exact equality for approximate results:** pick thresholds based on units and scale; handle NaN/infinity separately.
4. **Check ranges:** identify risks of overflow, underflow, and invalid operations.
5. **Pay attention to accumulation order:** for long sums or data spanning wide scales, consider more stable summation algorithms.
6. **Do not truncate digits arbitrarily:** use round-trip formatting or specified conversion rules.
7. **Define conventions for special values:** are NaN, Infinity, and signed zero allowed across APIs, files, or protocols?
8. **Measure on the target platform:** inspect numeric types, subnormal modes, FMA, and math libraries in the deployment environment.

## 17. Self-Check Exercises

**Question 1.** Why cannot binary64 represent 0.1 as a finite binary fraction?

**Suggested answer:** The reduced fraction 1/10 has a denominator containing a factor of 5, which is not a power of 2. Its binary bit sequence repeats infinitely and must be rounded.

**Question 2.** Binary64 has 52 fraction bits. Why do we say normalized numbers have 53 bits of significand precision?

**Suggested answer:** Normalized numbers have an implicit leading 1 bit that is not stored in the fraction field. Thus, 52 stored bits plus one implicit bit give 53 significant bits.

**Question 3.** Is ULP fixed for all values in the same format?

**Suggested answer:** No. Spacing between representable values changes with the magnitude of the number; as magnitude increases, spacing generally grows by powers of 2.

**Question 4.** Why can `(a + b) + c` differ from `a + (b + c)`?

**Suggested answer:** Floating-point addition rounds at intermediate steps; changing rounding order can alter intermediate values and the final result.

**Question 5.** Is NaN equal to itself?

**Suggested answer:** Not under standard arithmetic comparison. Use a dedicated NaN check.

**Question 6.** Are +0 and -0 equal? Can they be distinguished?

**Suggested answer:** They compare equal, yet can be distinguished via the sign bit or certain operations—for example, taking their reciprocal yields opposite signs of infinity.

**Question 7.** Is a very small result represented as a subnormal necessarily an error?

**Suggested answer:** No. Subnormals are part of the format to represent values near 0. However, relative precision is lower and performance may depend on hardware/processing modes.

**Question 8.** Why should binary floating-point not be the default representation for money?

**Suggested answer:** Many decimal fractions cannot be represented exactly in binary; business rounding rules often require fixed-point, integers in the smallest unit, or decimal representation.

**Question 9.** Does getting results differing by a few ULPs for the same calculation on two machines prove one machine is buggy?

**Suggested answer:** No. Differences can stem from evaluation order, FMA, math libraries, rounding modes, or subnormal handling. You must determine whether the requirement is bitwise reproducibility or numerical tolerance.

## 18. Key Takeaways

Floating-point numbers use a finite number of bits to represent sign, exponent, and significand. They offer a wide value range, but many decimals must be approximated; rounding error, ULP, operation order, and format bounds all influence the outcome. IEEE 754 also defines **subnormals, signed zero, infinity, NaN**, and exception conditions to handle boundary values.

When working with floating-point numbers, select formats and tolerances based on the problem, check for special values, avoid assuming operations are associative, and use decimal/fixed representations when business logic requires exact unit precision. **A cleanly printed value does not mean internal calculations are mathematically exact.**
