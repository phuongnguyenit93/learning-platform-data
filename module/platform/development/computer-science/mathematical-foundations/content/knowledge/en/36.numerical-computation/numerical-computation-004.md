# Rounding, loss of significance, and catastrophic cancellation

Computers store numbers with a finite number of bits, whereas many real numbers require infinitely many digits to represent exactly. Therefore, a computed result is usually an approximate value. Rounding error in individual operations can accumulate, and subtracting two nearly equal values can cause significant digits to be lost from the result.

This phenomenon appears in scientific simulation, graphics, signal processing, statistics, and machine learning algorithms. To write reliable numerical programs, one must understand floating-point representation, distinguish rounding error from problem sensitivity, recognize cancellation, and choose more stable algebraic transformations.

## 1. Why must computers round?

The set of real numbers \(\mathbb{R}\) contains infinitely many values. A floating-point number type has only a finite number of bits, so it can represent only a finite set of values. When a mathematical result does not fall exactly on a representable value, the system must choose a nearby machine number according to a rounding rule.

For example, the fraction:

\[
\frac{1}{3}=0.333333333\ldots
\]

has an infinite repeating decimal representation. Similarly, the decimal number \(0.1\) has no finite binary representation. When stored in a binary floating-point type, the computer must use a value close to \(0.1\).

Consequently, machine computations often operate on approximate values. The result may differ from the exact mathematical result by a small amount, even when the source code looks completely sound.

## 2. Floating-point representation

A normalized binary floating-point number typically has the form:

\[
x=(-1)^s(1.f)_2\,2^e,
\]

where:

- \(s\) is the sign bit.
- \(f\) is the fraction/significand field.
- \(e\) is the exponent after applying the bias.
- \((1.f)_2\) is the significand in binary.

A floating-point format divides its bits into a sign field, an exponent field, and a significand field. The number of bits allocated to the significand determines relative precision; the number of bits allocated to the exponent determines the representable range of values.

### IEEE 754 binary64

The standard floating-point type in Python on common platforms typically uses the IEEE 754 binary64 format:

| Component | Number of bits |
|---|---:|
| Sign | 1 |
| Exponent | 11 |
| Explicitly stored significand | 52 |
| Significand precision of normal numbers | 53 bits, including the implicit leading 1 |

Binary64 has about 15–17 significant decimal digits. This is a useful precision level for many applications, though it does not mean every decimal number with up to 17 digits is represented exactly.

## 3. Rounding and representation error

Suppose \(x\) is the mathematical value to represent and \(\operatorname{fl}(x)\) is the stored floating-point value. The absolute representation error is:

\[
E_{\mathrm{abs}}=|\operatorname{fl}(x)-x|.
\]

If \(x\neq0\), the relative error is:

\[
E_{\mathrm{rel}}
=\frac{|\operatorname{fl}(x)-x|}{|x|}.
\]

Absolute error measures the deviation in the units of the quantity. Relative error measures the deviation relative to the magnitude of the true value. A small absolute error can still be a large relative error if the true value is very close to 0.

### Rounding to the nearest representable number

With round-to-nearest mode, the system selects the representable floating-point number closest to the exact result. IEEE 754 commonly uses the *round to nearest, ties to even* rule: if the result lies halfway between two representable numbers, choose the one whose last significand bit is even.

This rule helps avoid systematic rounding bias when processing many operations. However, it does not eliminate representation error.

### Decimal example

In Python:

~~~python
print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3)
~~~

The output typically displays near 0.30000000000000004 and the equality comparison evaluates to False. The reason is that 0.1, 0.2, and 0.3 are all approximated in binary; the addition rounds the result of those approximated values.

When comparing real numbers, error tolerances should usually be used:

~~~python
def nearly_equal(a, b, abs_tol=1e-12, rel_tol=1e-9):
    return abs(a - b) <= max(
        abs_tol,
        rel_tol * max(abs(a), abs(b))
    )


print(nearly_equal(0.1 + 0.2, 0.3))
~~~

Tolerance values must be chosen according to the units, scale, and requirements of the problem. There is no single threshold suitable for every program.

## 4. Unit roundoff and machine epsilon

For normalized floating-point numbers, the spacing between two adjacent representable numbers depends on the magnitude of the number. Near 1, the spacing between 1 and the next larger representable number in binary64 is:

\[
\varepsilon_{\mathrm{machine}}=2^{-52}
\approx2.220446049250313\times10^{-16}.
\]

In error analysis, the **unit roundoff** of binary64 round-to-nearest is typically denoted \(u\):

\[
u=2^{-53}\approx1.1102230246251565\times10^{-16}.
\]

Both quantities are often referred to together as machine epsilon across different texts. One must check the definition used: the distance from 1 to the next representable number is \(2^{-52}\), whereas the relative error bound of a single round-to-nearest operation in the standard model is \(2^{-53}\).

For a basic arithmetic operation \(\circ\), the floating-point model is usually written:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),\qquad |\delta|\leq u,
\]

provided the result is a normal number, does not overflow, and does not fall into the subnormal region. This is a local relative error model; it does not mean the total error of a sequence of operations is always bounded by u.

## 5. Overflow, underflow, and subnormal numbers

In addition to ordinary rounding, floating-point numbers have range limits.

- **Overflow:** a result has a magnitude exceeding the largest finite value of the format. In binary64, the operation may produce \(+\infty\) or \(-\infty\).
- **Underflow:** a result is too small in magnitude to be represented as a normal number. It may become a subnormal number or be rounded to 0.
- **Subnormal:** very small values near 0 represented with decreasing absolute precision, providing a gradual transition toward 0 instead of jumping directly from the smallest normal number to 0.

Example:

~~~python
large = 1e308
print(large * 1e10)  # có thể thành inf

tiny = 1e-300
print(tiny * 1e-100)  # có thể bị làm tròn về 0
~~~

When a result overflows or underflows, the simple relative error model from the previous section no longer applies directly. The program should check value ranges and choose an appropriate computation method.

## 6. Loss of significant digits

An approximate number may be stored with many digits, yet not all of them have the same reliability. **Significant digits** are the digits that contribute to the accuracy of the value.

When subtracting two nearly equal numbers, their leading digits can cancel. The result has fewer reliable significant digits than either operand.

Example of measurement data precision:

\[
a=9.87654,\qquad b=9.87651.
\]

The difference is:

\[
a-b=0.00003.
\]

If each initial number is only reliable to about \(5\times10^{-6}\), the absolute error of the difference can be on the order of \(10^{-5}\) in the worst case. Relative to the result \(3\times10^{-5}\), the relative error can be very large. The leading digits of the two numbers have canceled out, making the remaining information sensitive to input error.

Loss of significant digits does not necessarily mean the machine just rounded inaccurately in the final subtraction. Often, each operand already carried errors from earlier steps; the subtraction makes those errors large relative to the small result.

## 7. Catastrophic cancellation

**Cancellation** occurs when adding or subtracting quantities that are nearly opposite or nearly equal, making the result much smaller than each operand.

Mathematical example:

\[
(10^8+1)-10^8=1.
\]

In exact arithmetic, the result is 1. However, if \(10^8+1\) has been rounded to \(10^8\) in a format or computation procedure with insufficient precision, the subsequent subtraction gives 0.

An example in binary64 is:

~~~python
x = 1e16
print((x + 1.0) - x)
~~~

The value x + 1.0 can round to x because the spacing between representable numbers near \(10^{16}\) is greater than 1. The subsequent subtraction returns 0, even though the exact mathematical expression equals 1.

### Cancellation does not always create new rounding error in subtraction

A subtle point: for two positive floating-point numbers satisfying Sterbenz's lemma:

\[
\frac{x}{2}\leq y\leq2x,
\]

the subtraction \(x-y\) can be performed exactly in binary floating-point, provided no subnormal exception occurs. This does not fix errors already present in x and y prior to the subtraction.

Therefore, the primary concern is usually the **sensitivity of the difference to errors in the operands**, rather than simply assuming the machine always rounds poorly in the subtraction instruction itself.

## 8. Conditioning of subtracting two close numbers

Consider the result:

\[
r=a-b.
\]

If a and b are nearly equal, \(|a-b|\) is small while \(|a|\) and \(|b|\) are large. Small absolute errors in a or b can become a large relative error in r.

A simple relative condition number for subtraction is:

\[
\boxed{
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
}
\]

with \(a\neq b\). When a and b are close, the denominator is small and thus \(\kappa_{\mathrm{sub}}\) is large.

If each operand has a relative error on the order of \(\epsilon\), the relative error of the difference in the worst case can be amplified by roughly:

\[
\kappa_{\mathrm{sub}}\epsilon.
\]

This is why subtracting two close numbers is considered an ill-conditioned operation. The result can be sensitive to very small changes in the inputs.

## 9. Classic example: square root near 1

Consider the expression:

\[
f(x)=\sqrt{1+x}-1
\]

when x is positive and very small.

Algebraically, we can multiply both numerator and denominator by the conjugate expression:

\[
\begin{aligned}
\sqrt{1+x}-1
&=\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{\sqrt{1+x}+1}\\
&=\boxed{\frac{x}{\sqrt{1+x}+1}}.
\end{aligned}
\]

The two expressions are equivalent in exact arithmetic, but have different numerical behavior.

If x is very small, \(\sqrt{1+x}\) is close to 1. The original expression subtracts two nearly equal numbers. In binary64, for \(x=10^{-16}\), the calculation \(1+x\) may round to exactly 1, causing the original expression to return 0.

The transformed expression:

\[
\frac{x}{\sqrt{1+x}+1}
\]

does not subtract two nearly equal numbers. The denominator is close to 2, so the result retains the scale of \(x/2\).

~~~python
import math

x = 1e-16

naive = math.sqrt(1.0 + x) - 1.0
stable = x / (math.sqrt(1.0 + x) + 1.0)

print(naive)
print(stable)
~~~

This example illustrates an important principle: when an expression contains the difference of two nearly equal values, look for an algebraically equivalent expression that avoids cancellation.

## 10. Example: quadratic formula

The equation:

\[
ax^2+bx+c=0,\qquad a\neq0
\]

has roots given by the formula:

\[
x_{1,2}=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

If \(|b|\) is large and \(\sqrt{b^2-4ac}\) is close to \(|b|\), one of the two numerators can be the difference of two nearly equal numbers. The corresponding root easily loses precision.

A more stable way to compute is to set:

\[
q=-\frac12\left(b+\operatorname{copysign}
(\sqrt{b^2-4ac},b)\right),
\]

where \(\operatorname{copysign}(r,b)\) takes the magnitude of r and the sign of b. Then compute:

\[
\boxed{x_1=\frac{q}{a},\qquad x_2=\frac{c}{q}}
\]

with special cases such as \(q=0\) handled separately.

The idea is to choose the sign so that the addition inside q does not cancel, and then use the product of the roots \(x_1x_2=c/a\) to compute the remaining root. This formulation generally preserves better precision for the smaller root.

In practical implementations, one must also consider stability when computing the discriminant \(b^2-4ac\), overflow when squaring, and the double-root case. Rescaling coefficients beforehand may be needed.

## 11. Specialized functions that help avoid cancellation

Math libraries often provide functions designed to compute more accurately in regions prone to losing digits.

### expm1(x)

The expression:

\[
e^x-1
\]

can suffer from cancellation when x is near 0 because \(e^x\) is close to 1. The function **expm1(x)** directly computes \(e^x-1\) with better precision in this region.

~~~python
import math

x = 1e-16
print(math.exp(x) - 1.0)
print(math.expm1(x))
~~~

### log1p(x)

The expression:

\[
\ln(1+x)
\]

can lose precision when x is very small because the addition \(1+x\) may round to 1. The function **log1p(x)** is designed to compute \(\ln(1+x)\) more accurately near 0.

~~~python
import math

x = 1e-16
print(math.log(1.0 + x))
print(math.log1p(x))
~~~

When evaluating expressions with special structure, look for library functions designed for those cases rather than naively combining basic operations. For example, functions for log differences, trigonometric functions near 0, or sums of squares may have more stable implementations.

## 12. Cancellation in sums of many numbers

Cancellation also occurs when summing a sequence of numbers with very different magnitudes or containing both positive and negative numbers.

Mathematical example:

\[
10^{16}+1-10^{16}=1.
\]

If the computer adds \(10^{16}+1\) first and rounds the result to \(10^{16}\), then subtracts \(10^{16}\), the result can become 0.

Changing the summation order can help in some cases, but is not a universal solution. Floating-point results depend on execution order, so an appropriate summation algorithm should be chosen.

### Pairwise summation

Instead of summing sequentially from left to right, split the sequence into groups, sum each group, and combine the sums. This usually reduces the depth of error accumulation compared to sequential summation on long sequences, though the result still depends on order and data.

### Kahan compensated summation

Kahan's algorithm maintains a correction variable to track the small part lost in each addition step:

~~~python
def kahan_sum(values):
    total = 0.0
    correction = 0.0

    for value in values:
        adjusted = value - correction
        updated = total + adjusted
        correction = (updated - total) - adjusted
        total = updated

    return total


values = [1e16, 1.0, 1.0, -1e16]
print(sum(values))
print(kahan_sum(values))
~~~

Kahan summation typically improves the accuracy of summing many numbers, but is not a cure-all for every numerical problem. It does not recover information already lost before values enter the algorithm and cannot fix an inherently ill-conditioned problem.

## 13. Problem error and algorithm stability

When a computed result is inaccurate, two causes must be distinguished:

- **Problem conditioning:** how much the mathematical result changes under small changes in the input.
- **Algorithm stability:** how much the algorithm amplifies rounding error during computation.

An ill-conditioned problem is highly sensitive to input data. Even a good algorithm cannot guarantee highly accurate results if the input data is not accurate enough.

Conversely, a well-conditioned problem can still yield inaccurate results if the algorithm is unstable and accumulates excessive error.

### Sensitive problem example

Consider:

\[
r=a-b
\]

with a and b close to each other. The condition number:

\[
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
\]

is large, so small errors in a and b can produce a large relative error in r. This is a conditioning issue of subtraction.

### Unstable algorithm example

If \(\sqrt{1+x}-1\) is computed by taking the square root and then subtracting 1 when x is very small, the computational expression can lose information due to cancellation. Using the conjugate expression makes the algorithm more stable for that domain.

| Concept | Question to answer | How to improve |
|---|---|---|
| Problem conditioning | How sensitive is the true result to inputs? | Measure input error, normalize the model, collect better data |
| Algorithm stability | How does the algorithm create and amplify arithmetic error? | Transform formulas, use stable algorithms, increase precision when appropriate |
| Rounding error | How much does the machine value differ from the exact value? | Analyze errors, choose appropriate formats and computational rules |

## 14. When should higher precision be used?

Increasing precision can help reduce rounding error, but it is not the first solution for every issue.

Options include:

- Using binary64 instead of binary32 if more significant digits are needed.
- Using exact decimal numbers for currency or decimal business rules.
- Using scaled integers when the data domain permits, such as storing money in cents.
- Using arbitrary-precision arithmetic when more digits than fixed formats are required.
- Using a more stable algorithm before increasing precision.

For example, if exact additions and subtractions of monetary amounts with two decimal places are needed, the amounts can be stored as integers in the smallest unit rather than using binary floating-point. If continuous functions or scientific simulations need to be computed, decimal types are not necessarily the best choice; binary floating-point is usually better suited in performance and numerical libraries.

Increasing precision also increases memory and computation time. If a problem is extremely ill-conditioned, adding a few more digits may merely delay the loss of accuracy.

## 15. Techniques for reducing loss of significance

When designing numerical algorithms, the following principles can be applied:

1. **Avoid subtracting two nearly equal values:** look for an equivalent algebraic expression with less cancellation.
2. **Use specialized functions:** prefer expm1, log1p, or corresponding stable functions for small arguments.
3. **Normalize scales:** bring quantities to reasonable magnitudes to avoid overflow, underflow, and large scale disparities.
4. **Sum with suitable structure:** use pairwise or Kahan summation for long sums when needed.
5. **Avoid overly large or small intermediate values:** transform formulas to reduce the risk of overflow and underflow.
6. **Do not use exact equality checks for real numbers:** use tolerances grounded in units and objectives.
7. **Compare against a more accurate reference:** use higher-precision arithmetic or analytical solutions for small test cases.
8. **Analyze conditioning:** if the problem is inherently sensitive, report input uncertainty and result limits.
9. **Preserve meaningful data structure:** avoid premature rounding or unnecessary repeated type conversions.

## 16. Testing and diagnosing errors

A numerical algorithm should be tested on cases prone to error, not just on typical data.

Useful test groups:

- Very large and very small values.
- Two nearly equal values.
- Inputs near 0.
- Positive and negative numbers of nearly equal magnitude.
- Cases where the true result is 0 or near 0.
- Sequences spanning many orders of magnitude.
- Values near overflow or underflow boundaries.

When a reference solution \(r_{\mathrm{ref}}\) is available, one can measure:

\[
E_{\mathrm{abs}}=|r-r_{\mathrm{ref}}|,
\qquad
E_{\mathrm{rel}}=
\frac{|r-r_{\mathrm{ref}}|}{|r_{\mathrm{ref}}|}
\]

if \(r_{\mathrm{ref}}\neq0\). When the reference solution is near 0, relative error may be meaningless; in that case, report absolute error or a mixed tolerance scale.

Another check is comparing two algebraically equivalent expressions over a range of inputs, especially in regions where cancellation is anticipated. A large discrepancy is a signal for deeper investigation, though it does not automatically prove which expression is more accurate without a reference.

## 17. Comprehensive Python example

The following code compares several computation methods and tolerance checks:

~~~python
import math


def nearly_equal(a, b, abs_tol=1e-14, rel_tol=1e-10):
    return abs(a - b) <= max(
        abs_tol,
        rel_tol * max(abs(a), abs(b))
    )


def sqrt_one_plus_x_minus_one(x):
    # Stable form for x near zero.
    return x / (math.sqrt(1.0 + x) + 1.0)


x = 1e-16
naive = math.sqrt(1.0 + x) - 1.0
stable = sqrt_one_plus_x_minus_one(x)

print("naive:", naive)
print("stable:", stable)

print("expm1:", math.expm1(x))
print("log1p:", math.log1p(x))

print("comparison:", nearly_equal(0.1 + 0.2, 0.3))
~~~

The code shows that stable formulas and specialized library functions preserve information better in certain input regions. One should not conclude that a formula is always stable on every domain; domain analysis and boundary testing are required.

## 18. Workflow for analyzing an expression with cancellation risk

When encountering a suspicious numerical expression:

1. **Identify the input domain:** can the expression be near 0, very large, or contain two close numbers?
2. **Estimate term magnitudes:** compare \(|a|\), \(|b|\) with \(|a-b|\).
3. **Check conditioning:** determine whether the output is sensitive to input error.
4. **Examine operation order:** is a small number added to a large number before subtracting back?
5. **Seek equivalent transformations:** multiply by the conjugate, use identities, logarithms, or specialized library functions.
6. **Check overflow/underflow:** evaluate intermediate values, not just the final result.
7. **Compare against a reference:** use higher precision or an analytical solution if available.
8. **Set appropriate tolerances:** base them on the units and accuracy required by the application.

## 19. Common mistakes

- **Assuming short decimals are always represented exactly:** many decimal fractions have infinite binary representations.
- **Comparing real numbers using exact equality:** representation error can cause mathematically equal values to have different representations.
- **Confusing machine epsilon with unit roundoff:** state the convention and format clearly.
- **Assuming every subtraction of close numbers rounds poorly by itself:** operands may already carry prior errors; the subtraction itself can even be exact by Sterbenz's lemma.
- **Ignoring problem conditioning:** a stable algorithm cannot recover information missing from the input data.
- **Increasing precision without changing the formula:** an unstable formula can still lose many digits.
- **Summing numbers in arbitrary order:** summation order affects floating-point results.
- **Ignoring overflow and underflow:** results can become infinity, subnormal numbers, or 0.
- **Using a fixed tolerance for all quantities:** tolerances must match the scale and requirements.
- **Believing algebraically equivalent expressions are numerically equivalent:** operation order and structure affect rounding error.

## 20. Self-check exercises

**Exercise 1.** Why is the value 0.1 usually not represented exactly in binary floating-point?

**Answer:** Because the fraction \(1/10\) has an infinite repeating binary expansion. A finite format must round it to a nearby binary number.

**Exercise 2.** Distinguish between absolute error and relative error.

**Answer:** Absolute error is the magnitude of the difference between the approximate value and the true value. Relative error is the absolute error divided by the magnitude of the true value, if the true value is nonzero.

**Exercise 3.** Why does computing \(a-b\) easily lose significant digits when a and b are close?

**Answer:** The leading digits of both operands cancel out, making the result small. Absolute errors already present in each operand become large relative to the result, causing relative error to rise sharply.

**Exercise 4.** Transform the expression \(\sqrt{1+x}-1\) to reduce cancellation when x is near 0.

**Answer:**

\[
\sqrt{1+x}-1
=\frac{x}{\sqrt{1+x}+1}.
\]

The new expression avoids subtracting two nearly equal numbers.

**Exercise 5.** For binary64, what is the spacing between 1 and the next larger representable number? What is the unit roundoff under round-to-nearest?

**Answer:**

\[
\varepsilon_{\mathrm{machine}}=2^{-52},
\qquad u=2^{-53}.
\]

The spacing to the next representable number and unit roundoff are related but distinct quantities under the stated convention.

**Exercise 6.** Distinguish between problem conditioning and algorithm stability.

**Answer:** Problem conditioning measures how sensitive the true result is to small changes in the input. Algorithm stability measures how arithmetic errors arise and are amplified during computation.

**Exercise 7.** Why is expm1(x) usually better suited than exp(x) - 1 when x is very small?

**Answer:** When x is near 0, \(e^x\) is close to 1, so subtracting 1 can lose significant digits. The expm1 function is designed to compute \(e^x-1\) directly with better precision in this region.

**Exercise 8.** In what situations does Kahan summation help? Does it fix every error?

**Answer:** It usually improves accuracy when summing many numbers of differing magnitudes by tracking the part lost at each step. It does not recover information lost before the inputs were generated and cannot fix an ill-conditioned problem.

Rounding is an inevitable consequence of representing numbers with finitely many bits. Loss of digits and cancellation become severe when a small result is formed from nearly equal large quantities or when the order of calculation loses information. Understanding the differences between rounding error, problem conditioning, and algorithm stability helps us choose appropriate expressions, computational structures, and verification criteria.
