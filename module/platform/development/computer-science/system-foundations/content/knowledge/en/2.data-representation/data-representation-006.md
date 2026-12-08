# IEEE 754 Floating-Point Numbers: Representation, Precision, and Rounding

Computers store integers using bits according to a finite rule. For real numbers, the problem is harder: there are infinitely many real numbers, yet each format has only finitely many bits. IEEE 754 solves this by representing numbers in terms of sign, exponent, and significand, while specifying rounding rules, handling of very large/very small numbers, and special values.

Therefore, a floating-point number is typically a **controlled approximation** of a mathematical real number. Addition, subtraction, multiplication, division, and type conversions can round results. Understanding representation and rounding explains why 0.1 + 0.2 may not equal exactly 0.3, why addition order changes results, and why a calculation can overflow or lose precision.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson bridges binary representation with CPU architecture, memory, compilers, and program behavior. We will examine binary32 and binary64, normal and subnormal numbers, ULP and machine epsilon, rounding modes, numerical errors, special values, and how to write numerically stable programs.

## 1. Why Is Floating-Point Representation Needed?

Integers can be represented exactly within a finite range. However, science, graphics, simulation, signal processing, and machine learning often require numbers with fractional parts or magnitudes spanning many orders of magnitude.

One way to represent real numbers is fixed-point: dedicating a fixed number of bits to the integer and fractional parts. This is useful when range and resolution are known in advance, but struggles to cover both very small and very large numbers simultaneously.

Floating-point uses an idea similar to decimal scientific notation:

\[
6.25 \times 10^3
\]

In binary, a number is represented in the form:

\[
(-1)^s \times significand \times 2^{exponent}
\]

The exponent allows the binary point to float, so a single format can represent very small and very large numbers. In return, the spacing between two representable numbers is not constant: near 0 it can be tiny, while at larger magnitudes the spacing increases.

IEEE 754 defines binary and decimal formats, operations, rounding rules, and exception handling. In most mainstream programs, float usually corresponds to binary32 and double usually corresponds to binary64, though languages and platforms can have their own rules; verify the types and ABI of the specific environment.

## 2. Structure of an IEEE 754 Binary Floating-Point Number

A standard binary floating-point number consists of three fields:

- **Sign bit (s):** sign of the number, 0 for positive and 1 for negative.
- **Exponent field (E):** the exponent stored as a biased exponent.
- **Fraction field (F):** the fractional bits of the significand.

~~~text
Binary32 — 32 bits
+---+----------------+-------------------------------+
| s | exponent (8)   | fraction (23)                 |
+---+----------------+-------------------------------+
 1 bit    8 bits                23 bits

Binary64 — 64 bits
+---+----------------------+---------------------------------------------+
| s | exponent (11)        | fraction (52)                               |
+---+----------------------+---------------------------------------------+
 1 bit      11 bits                     52 bits
~~~

For normal numbers, a leading 1 bit before the binary point is implicit, so the significand has one more bit of precision than the stored fraction bits. This implicit 1 bit does not apply to subnormal numbers.

## 3. Binary32 and Binary64

The two common binary formats have the following structure:

| Property | Binary32 (common float) | Binary64 (common double) |
|---|---:|---:|
| Total bits | 32 | 64 |
| Sign | 1 bit | 1 bit |
| Exponent | 8 bits | 11 bits |
| Stored fraction | 23 bits | 52 bits |
| Normal significand precision | 24 bits | 53 bits |
| Exponent bias | 127 | 1023 |
| Guaranteed round-trip decimal digits (often called max_digits10) | 9 | 17 |

Binary32 typically has roughly 6–9 significant decimal digits depending on conversion; binary64 typically has roughly 15–17. The numbers 9 and 17 are the number of decimal digits sufficient to convert a binary value to a string and parse it back to restore the exact original binary value when using appropriate conversion rules.

### Biased Exponent

The exponent is stored by adding a bias to the actual exponent e:

\[
E = e + bias
\]

Hence:

\[
e = E - bias
\]

Binary32 uses bias 127; binary64 uses bias 1023. This storage allows the exponent field to be treated like an unsigned integer in normal cases, while reserving boundary values for zero, subnormals, infinity, and NaN.

## 4. Value Formula for Normal Numbers

For binary32, when the exponent field ranges from 1 to 254, the value is:

\[
x = (-1)^s \times (1.F)_2 \times 2^{E-127}
\]

where (1.F)₂ has a 1 bit before the binary point and 23 fraction bits after it.

For binary64, the formula is analogous:

\[
x = (-1)^s \times (1.F)_2 \times 2^{E-1023}
\]

The implicit 1 bit is called the hidden bit or implicit leading bit. It gives binary32 24 bits of significand precision even though only 23 fraction bits are stored; binary64 has 53 bits of precision even though only 52 fraction bits are stored.

### Example: Representing 13.25

Convert the integer and fractional parts to binary:

\[
13_{10} = 1101_2
\]

\[
0.25_{10} = 0.01_2
\]

Therefore:

\[
13.25_{10} = 1101.01_2 = 1.10101_2 \times 2^3
\]

For binary32:

- Sign s = 0.
- Actual exponent e = 3, so exponent field E = 3 + 127 = 130 = 10000010₂.
- Fraction is the bits after the hidden bit: 10101, padded with zeros to fill 23 bits.

~~~text
0 | 10000010 | 10101000000000000000000
~~~

This bit pattern corresponds to 0x41540000. Because 13.25 has a terminating binary representation, both binary32 and binary64 represent this value exactly.

## 5. Normal Numbers, Subnormal Numbers, and the Region Near Zero

The exponent field has special values. For binary32:

- E = 1..254: normal numbers.
- E = 0: zero or subnormal.
- E = 255: infinity or NaN.

For binary64, the corresponding ranges are 1..2046, 0, and 2047.

### Normal Numbers

Normal numbers use a hidden bit of 1. For binary32, the actual exponent of normal numbers runs from -126 to +127. The smallest positive normal value is \(2^{-126}\); the largest finite value is:

\[
(2 - 2^{-23}) \times 2^{127}
\]

For binary64, the actual exponent runs from -1022 to +1023. The smallest positive normal value is \(2^{-1022}\); the largest finite value is:

\[
(2 - 2^{-52}) \times 2^{1023}
\]

### Subnormal Numbers

When the exponent field is 0 and the fraction is nonzero, the hidden bit is no longer 1 but 0. The value is calculated as:

\[
x = (-1)^s \times (0.F)_2 \times 2^{1-bias}
\]

Subnormals allow representing values smaller than the smallest positive normal number, evenly spaced near 0. This is **gradual underflow**: magnitude can decrease gradually through subnormals instead of jumping directly from the smallest normal number to zero.

| Positive quantity | Binary32 | Binary64 |
|---|---:|---:|
| Smallest normal number | \(2^{-126}\) | \(2^{-1022}\) |
| Smallest subnormal number | \(2^{-149}\) | \(2^{-1074}\) |
| Largest finite number | \((2-2^{-23})2^{127}\) | \((2-2^{-52})2^{1023}\) |

Subnormals have fewer significant bits than normal numbers, so relative precision decreases as values approach 0. Some CPUs or optimization modes may enable flush-to-zero (FTZ) or denormals-are-zero (DAZ), causing subnormals to be treated as zero in certain operations. This can improve performance on some platforms but changes arithmetic behavior; do not assume all environments use this mode.

## 6. Zero, Infinity, and NaN

IEEE 754 reserves special bit patterns to represent outcomes that finite real numbers cannot conveniently describe.

### Two Signed Zeros

Both exponent and fraction equal to 0 produce zero. There are two bit patterns:

- +0: sign bit 0.
- -0: sign bit 1.

In standard comparisons, +0 == -0 is true. However, the sign can be observed in certain operations:

\[
1/(+0) = +\infty, \qquad 1/(-0) = -\infty
\]

Signed zero is useful in complex floating-point arithmetic, limits, and some numerical algorithms. Do not use equality comparisons to distinguish the two zeros; use a sign-bit inspection function if actually needed.

### Infinity

An all-1s exponent field and a 0 fraction produce positive or negative infinity depending on the sign bit. Infinity can result from overflow or dividing a nonzero finite number by zero in default IEEE mode.

Common rules:

- Positive finite number divided by +0 produces +∞ and sets the divide-by-zero flag.
- Negative finite number divided by +0 produces -∞.
- A finite number divided by infinity typically produces signed zero.
- ∞ plus a finite number remains infinity with the same sign.
- ∞ - ∞ is an invalid operation and produces NaN in default mode.

### NaN — Not a Number

An all-1s exponent field and a nonzero fraction produce NaN. NaN typically arises from operations without a valid real numeric result, such as 0/0, ∞-∞, or the square root of a negative number in real-valued arithmetic.

NaN can be a quiet NaN (qNaN) or signaling NaN (sNaN). qNaN propagates through many operations without necessarily trapping; sNaN is designed to signal an error when used in an operation. Some fraction bits can carry a payload for diagnostics, though payload usage depends on platform and library.

Comparison rules to remember:

- NaN does not equal itself: NaN == NaN is false.
- NaN != NaN is true.
- Ordering comparisons such as <, >, <=, >= with NaN typically return false.
- Check for NaN using isnan() or an equivalent function; do not rely solely on x == x in optimized code.

## 7. Why Does 0.1 Have No Terminating Binary Representation?

A reduced fraction has a terminating binary representation if and only if its denominator is a power of 2. Examples:

\[
0.5 = \frac{1}{2} = 0.1_2
\]

\[
0.25 = \frac{1}{4} = 0.01_2
\]

However:

\[
0.1 = \frac{1}{10} = \frac{1}{2\times5}
\]

The denominator contains an extra factor of 5, so its binary representation repeats infinitely:

\[
0.1_{10} = 0.00011001100110011\ldots_2
\]

Binary32 or binary64 only retains finitely many fraction bits, so it must round to the nearest representable value.

### Stored Approximate Values

In binary32, the number closest to 0.1 typically has bit pattern 0x3DCCCCCD, whose exact value is:

\[
0.100000001490116119384765625
\]

In binary64, the number closest to 0.1 has bit pattern 0x3FB999999999999A; the exact value of that bit pattern is:

\[
0.1000000000000000055511151231257827021181583404541015625
\]

When printing, libraries usually pick the shortest decimal string that parses back to the exact bit pattern. Thus the screen may simply show 0.1, even though the value stored in memory does not equal exactly one-tenth.

Common example:

~~~c
#include <stdio.h>

int main(void) {
    printf("%.17g\n", 0.1 + 0.2);
    return 0;
}
~~~

On environments using binary64 and common rounding rules, the program typically prints 0.30000000000000004. Both literals 0.1 and 0.2 were already rounded when converted to binary64; the addition then rounds the exact sum of those two stored binary values.

## 8. Decimal-to-Binary Conversion and Rounding

When a program reads a literal or parses the string "0.1" into binary floating-point, the runtime/compiler must find the nearest representable value according to the target format and rounding mode. This process is not simply truncating trailing bits; it must examine the discarded bits to decide whether to round up or down.

A general outline:

1. Parse the sign, integer part, fractional part, and decimal exponent.
2. Convert the value to binary form or use exact integer arithmetic to determine its position between representable numbers.
3. Normalize the significand and determine the exponent.
4. Keep the number of precision bits permitted by the format.
5. Inspect the discarded bits and choose the result according to the rounding mode.
6. Handle carry if rounding causes the significand to overflow and requires incrementing the exponent.

For instance, 13.25 has a terminating binary representation so no significant bits are dropped. Conversely, 0.1 has an infinitely repeating bit sequence, so binary32/binary64 must select a nearest value.

### Round-Trip and Decimal Strings

A decimal string can be printed with enough digits so that parsing it back reproduces the exact same floating-point value. This is the round-trip property. If too few digits are printed, two distinct binary values may display as the same short string, making it impossible to recover the exact original bit pattern.

When writing data for interchange, choose a serialization format with clear conversion rules. JSON represents numbers as decimal text; parsing into binary32/binary64 can still round. If exact bit patterns must be preserved, use a binary format with explicit type, width, and byte order, or use an appropriate round-trip decimal string.

## 9. Rounding Modes and Round-to-Nearest, Ties-to-Even

When an exact result falls between two representable values, IEEE 754 needs a rule to choose which one to pick. Common rounding modes include:

| Mode | Behavior |
|---|---|
| Round to nearest, ties to even | Choose the nearest value; if exactly halfway between two values, pick the one whose last significand bit is even |
| Round toward zero | Discard excess toward 0 |
| Round toward +∞ | Round in the direction of positive infinity |
| Round toward -∞ | Round in the direction of negative infinity |

Modern versions of IEEE 754 also define roundTiesToAway. However, round-to-nearest, ties-to-even is the common default mode for binary floating-point operations on mainstream CPUs.

### Why Ties-to-Even?

If ties were always rounded upward, errors could bias in one direction across repeated calculations. Ties-to-even chooses the result with an even final significand digit, helping reduce systematic bias in many scenarios.

When rounding decimal numbers to integers using ties-to-even:

- 2.5 rounds to 2.
- 3.5 rounds to 4.
- -2.5 rounds to -2.
- -3.5 rounds to -4.

This illustrates the tie-breaking rule; the round() function in individual languages may use a different rule than the hardware rounding mode. For instance, some library functions round halves away from zero. Distinguish language API rounding functions from IEEE 754 arithmetic rounding modes.

### Guard, Round, and Sticky Bits

Hardware can retain extra bits beyond the target precision to decide rounding:

- **Guard bit:** the first bit to be discarded.
- **Round bit:** the next bit.
- **Sticky bit:** the OR of all remaining discarded bits.

These bits help distinguish cases less than half a ULP, exactly half a ULP, and greater than half a ULP. From there, the rounding unit selects the result matching the rounding mode. This is a conceptual explanation; real circuit designs may use equivalent structures.

## 10. Precision, ULP, and Machine Epsilon

**Precision** describes how many significant bits a format retains. Binary32 has 24 bits of significand precision; binary64 has 53 bits.

**ULP (Unit in the Last Place)** is the spacing between two adjacent floating-point values in a given magnitude region. For a format with p bits of precision, in the interval [2^e, 2^(e+1)), the spacing between two adjacent normal numbers is:

\[
ULP = 2^{e-(p-1)}
\]

Therefore, ULP scales with the exponent. Near 1, the spacing between 1 and the next larger number is:

| Format | Next number after 1 | Spacing at 1 |
|---|---|---:|
| Binary32 | \(1 + 2^{-23}\) | \(2^{-23}\) |
| Binary64 | \(1 + 2^{-52}\) | \(2^{-52}\) |

**Machine epsilon** is commonly defined as the distance from 1 to the smallest floating-point number greater than 1:

\[
\epsilon_{32}=2^{-23}, \qquad \epsilon_{64}=2^{-52}
\]

In error analysis with round-to-nearest, **unit roundoff** u is often used, equal to half of epsilon:

\[
u_{32}=2^{-24}, \qquad u_{64}=2^{-53}
\]

For a properly rounded operation whose exact result is finite and normal without overflow/underflow, the standard relative error model is:

\[
fl(x)=x(1+\delta), \qquad |\delta|\leq u
\]

where fl(x) is the rounded result and u is the format's unit roundoff. This model aids algorithm error analysis, though it cannot be applied mechanically to subnormal results, overflow, NaN, or arbitrary long operation chains.

Do not confuse machine epsilon with the maximum error of every calculation. Epsilon describes spacing near 1; ULP varies with magnitude; actual error also depends on data, algorithm, operation count, and rounding mode.

## 11. Why Can Adding Two Numbers of Vastly Different Magnitudes Lose the Small One?

A format has only finitely many significand bits. If two numbers have a large difference in exponents, adding them requires right-shifting the smaller number's significand to align exponents. Low bits may be discarded during rounding.

For example, in binary64, at a magnitude of \(10^{16}\), the spacing between representable numbers is already larger than 1. Thus, the addition 1e16 + 1 can yield exactly 1e16: the number 1 is too small to alter the bit pattern at that magnitude.

~~~c
#include <stdio.h>

int main(void) {
    double large = 1e16;
    double result = large + 1.0;
    printf("large  = %.17g\n", large);
    printf("result = %.17g\n", result);
    printf("equal  = %d\n", result == large);
    return 0;
}
~~~

On systems using binary64 with standard rounding, the output typically shows result == large. The addition is not buggy under floating-point rules; it rounds the exact result to the nearest representable value.

## 12. Floating-Point Operations Are Not Associative

In real arithmetic, addition is associative:

\[
(a+b)+c = a+(b+c)
\]

With floating-point numbers, each operation can perform intermediate rounding. Therefore, changing evaluation order can alter the result.

Example in binary64:

~~~c
double a = 1e20;
double x = (a + -a) + 3.0;
double y = a + (-a + 3.0);
~~~

- For x, a + -a cancels to 0, then adding 3 yields 3.
- For y, -a + 3 drops the 3 when rounded at a very large magnitude; the intermediate result is essentially -a, and adding a gives 0.

Hence, x and y can differ even though the expressions are mathematically equivalent. Non-associativity also appears in multiplication, summation, and mixed operations.

### Parallelizing Summation

When a compiler or library splits a sum into multiple parts and combines results in a tree, the addition order changes. The result may differ from the sequential version while remaining within the application's acceptable error tolerance. If bit-for-bit reproducibility is required, fix the reduction order, rounding mode, architecture, and appropriate optimization flags.

## 13. Catastrophic Cancellation and Writing Stable Expressions

Cancellation occurs when subtracting two nearly equal numbers. Leading significant digits cancel out, which can make the relative error of the result large.

Example:

\[
\sqrt{x+1}-\sqrt{x}
\]

When x is very large, the two square roots are close together. If each square root has already been rounded, subtracting them can lose many significant digits. Using an algebraic transformation:

\[
\sqrt{x+1}-\sqrt{x}
=\frac{(x+1)-x}{\sqrt{x+1}+\sqrt{x}}
=\frac{1}{\sqrt{x+1}+\sqrt{x}}
\]

The right-hand expression avoids subtracting two nearly equal numbers and is typically much more stable for large x.

Not all cancellation can be avoided. Some problems are inherently sensitive to input errors; in such cases, analyze the problem's condition number and choose an algorithm with suitable numerical error properties.

## 14. Overflow, Underflow, and Gradual Underflow

### Overflow

Overflow occurs when a result exceeds the largest finite magnitude of the format. In standard round-to-nearest mode, the result usually becomes signed infinity and the overflow/inexact flags are raised. With rounding toward zero, the result may be the largest finite value of the same sign instead of infinity.

For instance, multiplying a near-maximum binary32 number by 2 can overflow. Programs should check for finite results if computations can exceed the value range.

### Underflow

Underflow relates to results of very small magnitude, below the normal number range. Subnormals retain values smaller than the smallest normal number with decreasing precision. When a result is too small to represent, it can round to zero.

Underflow is typically signaled when a result is tiny and inexact under IEEE rules; setting the flag also depends on the definition of tininess and implementation details. An exact subnormal result does not necessarily raise the underflow flag.

### Gradual Underflow

Gradual underflow creates a transition zone between normal numbers and zero using subnormals. This helps certain subtractions or algorithms near 0 preserve better continuity. However, subnormals can be slower on some microarchitectures or receive special handling under FTZ/DAZ modes.

## 15. IEEE 754 Exceptions

IEEE 754 defines five common arithmetic exception categories:

| Exception | Example | Common default behavior |
|---|---|---|
| Invalid operation | 0/0, ∞-∞, square root of negative in real domain | Produce NaN and set invalid flag |
| Division by zero | Nonzero finite number divided by 0 | Produce signed infinity and set divide-by-zero flag |
| Overflow | Result larger than finite range | Produce infinity or max finite value depending on rounding mode; set overflow and usually inexact |
| Underflow | Very small, inexact result | May produce subnormal or zero and set underflow flag per standard rules |
| Inexact | Exact result not representable in format | Return rounded result and set inexact flag |

In default mode, many environments do not halt the program on an exception, instead returning a special result and setting a sticky flag. Some languages/libraries allow inspecting, clearing, or modifying exception state; some platforms also support trapping to transfer control when an exception occurs.

Do not confuse IEEE 754 exceptions with programming language exceptions. For example, integer division by 0 in C is undefined behavior; floating-point division by zero can produce infinity and the divide-by-zero flag under IEEE environments.

## 16. Fused Multiply-Add (FMA)

FMA evaluates a × b + c with a single final rounding, rather than rounding the product a × b first and then adding c:

\[
fma(a,b,c)=round(a\times b+c)
\]

Here, multiplication and addition are performed with sufficient intermediate precision per the FMA definition before rounding once to the target format.

FMA typically reduces error compared to two separate operations and can be faster on supporting CPUs. However, the result can differ from a*b+c if that expression is evaluated as two separate rounding steps. Compilers may contract two operations into FMA depending on language, compiler flags, and permission rules.

If an application requires exact reproducible results, specify whether FMA/contraction is permitted and enforce the same rules across compared platforms.

## 17. More Accurate Summation: Pairwise Sum and Kahan Summation

When summing many numbers of varying magnitudes, rounding error accumulation can become significant. One simple approach is pairwise summation, which reduces the depth of the sequential summation chain. Another approach is Kahan summation, which uses a compensation variable to retain the small part lost in the previous addition.

Kahan example in C:

~~~c
#include <stddef.h>

double kahan_sum(const double *values, size_t count) {
    double sum = 0.0;
    double compensation = 0.0;

    for (size_t i = 0; i < count; ++i) {
        double y = values[i] - compensation;
        double t = sum + y;
        compensation = (t - sum) - y;
        sum = t;
    }

    return sum;
}
~~~

Kahan does not make every calculation completely exact. It improves certain sums by tracking lost error; the algorithm may not be suitable or beneficial in every scenario. Pairwise sum, compensated summation, or higher-precision accumulators should be chosen based on data size and error requirements.

## 18. Comparing Floating-Point Numbers

You should not default to equality comparisons (==) between two floating-point results produced by different sequences of operations. Rounding errors can cause two mathematically equal values to differ by a few ULPs.

A near-equality check typically combines absolute and relative tolerance:

\[
|a-b| \leq \max(absTol, relTol\times\max(|a|,|b|))
\]

- absTol is appropriate when values are near 0 or when a meaningful absolute error unit exists in the problem domain.
- relTol is appropriate when error should scale with value magnitude.
- Handle NaN and infinity separately before applying the formula.
- Do not use a single fixed epsilon for all value ranges; tolerance must come from problem requirements.

Example in C:

~~~c
#include <math.h>
#include <stdbool.h>

bool nearly_equal(double a, double b,
                  double abs_tol, double rel_tol) {
    if (a == b) return true;       // includes +0 and -0; infinities of same sign
    if (!isfinite(a) || !isfinite(b)) return false;

    double diff = fabs(a - b);
    double scale = fmax(fabs(a), fabs(b));
    return diff <= fmax(abs_tol, rel_tol * scale);
}
~~~

This example function must be called with tolerances fitting the application domain. It does not replace error analysis and should not be used to mask algorithmic bugs.

## 19. Currency and Data Requiring Exact Decimal Precision

Binary floating-point suits many measurement and simulation tasks, but is usually a poor choice for representing monetary amounts requiring exact decimal rules.

For example, 0.1 has no terminating binary representation. Summing many monetary values in binary floating-point can accumulate small errors or produce boundary results that differ from business expectations.

Common representations:

- **Integer minor units:** store amounts in the smallest unit (such as cents) using integers; clearly specify the number of decimal places and how currencies with different minor units are handled.
- **Decimal floating-point:** use decimal formats or decimal libraries when common decimal fractions and business rounding rules must be represented exactly.
- **Rational/fixed-point:** use fractions or scaled integers when the data domain and operations permit.

Even when using decimal, still clearly define the rounding mode, scale, rounding timing, and tax/fee handling. Representation accuracy does not automatically determine accounting rules.

## 20. Inspecting Bit Patterns in Programs

When debugging, you can inspect a number's bit pattern to determine its sign, exponent, and fraction. In C, use memcpy to copy the representation into an integer type of the same size, avoiding invalid aliasing:

~~~c
#include <float.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if FLT_RADIX != 2 || FLT_MANT_DIG != 24 || FLT_MAX_EXP != 128
#error "This example requires a binary32-compatible float"
#endif

_Static_assert(sizeof(float) == sizeof(uint32_t),
               "float and uint32_t must have the same size");

int main(void) {
    float value = 13.25f;
    uint32_t bits;
    memcpy(&bits, &value, sizeof bits);
    printf("bits = 0x%08x\n", bits);
    return 0;
}
~~~

On systems using an IEEE 754-compatible binary32, the bit pattern of 13.25 is 0x41540000. The checks at the top of the example verify certain required properties of float; to guarantee full IEEE 754 compliance, you must still verify the ABI and platform. When analyzing data at the byte level, distinguish the format's bit layout from byte order in RAM.

In C++20, std::bit_cast<uint32_t>(value) can be used when both types have the same size and satisfy trivially copyable requirements. In Python, struct.pack/struct.unpack can convert between floats and bytes under a specified format.

## 21. Formatting Output and Parsing Numbers

A floating-point value can be displayed as many different decimal strings. For example, the same binary64 bit pattern can be printed with 6, 15, or 17 digits; shorter strings may fail to round-trip back to the exact bit pattern.

In C:

~~~c
printf("%.6f\n", value);   // fixed 6 digits after decimal point
printf("%.17g\n", value); // enough digits typically needed for binary64 round-trip
~~~

%f and %g have different formatting rules. %.17g is a common choice to show enough digits for binary64, though it is not the shortest serialization format. Shortest-round-trip algorithms can produce shorter strings while still recovering the exact value.

When parsing data, determine the locale and decimal separator rules. Some locale-aware functions may expect a comma instead of a dot; cross-system interchange data generally requires a locale-independent format.

## 22. Common Mistakes When Working with Floating-Point

| Misconception | Accurate understanding |
|---|---|
| float stores every decimal number with absolute exactness | Binary32 stores the nearest binary value; many decimal fractions repeat infinitely in binary |
| double completely eliminates error | Binary64 increases precision and range, but remains finite |
| Machine epsilon is the maximum error of every operation | Epsilon is the spacing from 1 to the next number; error depends on magnitude, algorithm, and operations |
| Equivalent addition expressions always yield the same result | Each step can round, so floating-point addition is non-associative |
| Comparing a == b is always appropriate for computed results | Choose tolerance based on the problem domain; handle NaN and infinity separately |
| -0 and +0 are always completely identical | They compare equal, yet the sign can affect certain operations |
| NaN is greater than or less than every number | Ordering comparisons with NaN are unordered and typically return false |
| Increasing precision solves every numerical problem | Unstable algorithms or sensitive input data can still produce large errors |
| Printing 0.1 proves the stored value equals exactly 1/10 | The printed string may be the shortest round-trip representation of a binary value near 0.1 |
| FMA always gives the same result as separate multiply then add | FMA rounds only once, so it can differ from two separate operations |

## 23. Checklist for Analyzing a Floating-Point Calculation

- [ ] Is the data type binary32, binary64, or another format?
- [ ] Do the input numbers have a terminating binary representation?
- [ ] Is there a decimal-text-to-binary conversion, and where does rounding occur?
- [ ] Are values in the normal range, subnormal range, or prone to overflow?
- [ ] What are the precision and ULP at the current magnitude?
- [ ] Is the rounding mode round-to-nearest, ties-to-even?
- [ ] Are intermediate operations rounded individually or combined via FMA?
- [ ] Can summation or reduction order change the result?
- [ ] Is there subtraction of nearly equal numbers causing cancellation?
- [ ] Do NaN, infinity, signed zero, or exception flags need checking?
- [ ] Is the comparison tolerance derived from the problem's units and error budget?
- [ ] Does the print/serialization format preserve enough digits for round-trip?

## 24. Connection to CPU, Memory, and Compiler

CPUs execute floating-point operations using dedicated arithmetic units such as the FPU or vector/SIMD execution units. Registers hold binary32/binary64 bit patterns; hardware decodes sign, exponent, and significand, performs the operation, normalizes the result, and rounds it to the target format. Exception flags may be recorded in the CPU's floating-point status state.

Compilers influence results through precision choices, operation ordering, vectorization, FMA contraction, and optimization flags that make assumptions about arithmetic. Some fast-math options enable aggressive algebraic transformations, potentially ignoring rules regarding NaN, infinity, signed zero, or rounding order. Consequently, results can differ when changing compilers, optimization flags, or architectures.

IEEE 754 provides a contract so systems handle binary numbers more consistently, yet programmers still need to choose sound algorithms and understand acceptable error bounds. When an unexpected result appears, trace **input bit patterns, precision, rounding mode, intermediate rounding steps, and value ranges**. That is how bit-level data representation connects to the numerical behavior observed in programs.
