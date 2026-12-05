# Floating-point representation and precision limits

Computers store numbers using a finite number of bits. Therefore, many real numbers cannot be represented exactly; they must be rounded to a nearest machine value. This small discrepancy can accumulate over many operations, changing an algorithm's output or causing two mathematically equivalent expressions to produce different numerical results.

**Floating-point representation** is a way of encoding real numbers using sign, exponent, and significand fields. The IEEE 754 standard specifies common formats such as binary32 and binary64, rounding modes, special numbers, and operation behavior. Understanding this model helps us estimate errors, avoid loss of precision, and design more stable computations.

## 1. Why can computers not store every real number?

The set of real numbers \(\mathbb R\) contains infinitely many numbers and infinitely many digits after the decimal point. A computer word has only finitely many bits, so there are only finitely many bit patterns and finitely many representable values in each format.

A small integer such as 12 can be represented exactly. However, numbers such as:

\[
\frac13=0.333333\ldots,\qquad
\sqrt2=1.41421356\ldots
\]

have infinite decimal representations. In binary, many terminating decimal numbers also become infinite bit sequences. For instance:

\[
0.1_{10}=0.0001100110011\ldots_2.
\]

Therefore, when storing 0.1 in a finite-length binary format, the system must choose a nearest representable number.

## 2. Structure of a floating-point number

A binary floating-point number is typically described by three fields:

- **Sign bit** \(s\): determines whether the number is positive or negative.
- **Exponent field** \(E\): encodes magnitude as a power of 2.
- **Significand field** \(F\): stores the significant bits of the number.

For a normal number, the value form is:

\[
\boxed{
x=(-1)^s(1.F)_2\,2^{E-\text{bias}}.
}
\]

The notation \((1.F)_2\) is a binary number with a leading bit 1 and the bits after the binary point taken from the significand field. The leading bit 1 is implicit and does not need to be stored directly.

If the significand field has \(q\) bits, the precision is:

\[
\boxed{p=q+1\text{ significant bits}.}
\]

The implicit bit increases the precision by one bit over the number of stored significand bits.

### 2.1. Exponent bias

The exponent field is stored as an unsigned integer \(E\), while the actual exponent value is decoded by subtracting the **bias**:

\[
\boxed{\text{exponent}=E-\text{bias}.}
\]

With a \(k\)-bit exponent field, the bias of common IEEE 754 binary formats is:

\[
\text{bias}=2^{k-1}-1.
\]

Using a biased exponent allows encoding both negative and positive exponents without needing a separate signed exponent field.

## 3. Two common binary formats

| Property | binary32 (single precision) | binary64 (double precision) |
|---|---:|---:|
| Total bits | 32 | 64 |
| Sign bit | 1 | 1 |
| Exponent bits | 8 | 11 |
| Stored significand bits | 23 | 52 |
| Precision \(p\) | 24 bits | 53 bits |
| Bias | 127 | 1023 |
| Commonly used significant decimal digits | about 7 | about 15–17 |
| Smallest positive normal number | \(2^{-126}\) | \(2^{-1022}\) |
| Smallest positive subnormal number | \(2^{-149}\) | \(2^{-1074}\) |

The decimal digit counts are approximate interpretations of precision; the required number of round-trip digits depends on conversion requirements between decimal and binary representations.

### 3.1. Example of encoding 13.25

Convert to binary:

\[
13.25_{10}=1101.01_2.
\]

Normalize:

\[
1101.01_2=1.10101_2\times2^3.
\]

Since the number is positive, the sign bit \(s=0\). For binary32:

- The true exponent is 3.
- The bias is 127.
- The exponent field has value \(E=3+127=130\), which is \(10000010_2\).
- The stored significand is the bits after the implicit leading 1: 10101000000000000000000.

This value is represented exactly because the finite binary fraction fits within the 23 significand bits.

## 4. Normal, subnormal, and special values

Not all bit patterns are decoded according to the normal number formula.

### 4.1. Normal numbers

If the exponent field \(E\) is neither 0 nor all 1-bits, the number is represented by:

\[
x=(-1)^s(1.F)_2\,2^{E-\text{bias}}.
\]

The leading bit 1 before the binary point is implicit. This makes use of one extra significant bit.

### 4.2. Subnormal numbers

If the exponent field is 0 while the significand field is nonzero, the number is **subnormal**:

\[
\boxed{
x=(-1)^s(0.F)_2\,2^{1-\text{bias}}.
}
\]

There is no implicit leading bit 1. Subnormal numbers fill the gap between 0 and the smallest positive normal number, allowing arithmetic to approach 0 gradually instead of jumping directly from the smallest normal number to 0.

This behavior is called gradual underflow. In return, subnormal numbers have fewer significant bits and operations on them may be slower or subject to special handling policies on some hardware.

### 4.3. Signed zero

When both the exponent field and significand field are 0, the value is 0. The sign bit distinguishes:

\[
+0\quad\text{and}\quad -0.
\]

Both compare equal under ordinary comparison, but can make a difference in certain operations, such as the sign of \(1/(+0)\) and \(1/(-0)\).

### 4.4. Infinity

If the exponent field consists of all 1-bits and the significand field is 0, the value is:

\[
+\infty\quad\text{or}\quad-\infty,
\]

depending on the sign bit. Infinity can arise from overflow or certain operations such as dividing a positive number by \(+0\).

### 4.5. NaN

If the exponent field consists of all 1-bits and the significand field is nonzero, the bit pattern represents **NaN** (Not a Number). NaN typically arises from operations without a valid real result, such as \(0/0\) or \(\infty-\infty\).

NaN has special comparison rules:

- NaN does not equal itself under ordinary arithmetic comparison.
- Ordering comparisons such as less than or greater than with NaN usually evaluate to false.
- NaN usually propagates through subsequent operations.

Therefore, numeric data validation needs to handle NaN and infinity explicitly.

## 5. Representation spacing and precision

Floating-point numbers are not evenly distributed on the number line. The spacing between two consecutive machine numbers depends on the exponent.

For a binary format with \(p\) significant bits, normal numbers in the interval:

\[
[2^e,2^{e+1})
\]

have spacing between two consecutive representable numbers:

\[
\boxed{\operatorname{spacing}=2^{e-(p-1)}.}
\]

When the magnitude doubles and crosses into the next binade, the representation spacing also doubles. Consequently, near very large numbers, two consecutive machine numbers are much farther apart than near 0.

### 5.1. Relative precision

For normal numbers around magnitude \(2^e\), the relative spacing between consecutive machine numbers is on the order of:

\[
2^{-(p-1)}.
\]

Therefore, floating-point maintains nearly uniform relative precision across scales of magnitude, rather than maintaining a fixed absolute spacing.

This differs from fixed-width integers: in the region of large integers, not every consecutive integer can be represented.

### 5.2. Exact integer limits

With binary64 having \(p=53\), every integer with absolute value not exceeding \(2^{53}\) is represented exactly. Above this threshold, the spacing between machine numbers exceeds 1, so some consecutive integers cannot be represented.

Similarly, binary32 has \(p=24\), so every integer with absolute value not exceeding \(2^{24}\) is represented exactly.

This is why a program using floating-point numbers to store large integer identifiers can round and alter those identifiers.

## 6. Machine epsilon and rounding error

**Machine epsilon** describes the resolution of the format around 1. Under the common convention, machine epsilon is the distance from 1 to the next larger floating-point number:

\[
\boxed{\varepsilon_{\text{machine}}=2^{1-p}.}
\]

Hence:

- binary32: \(\varepsilon_{\text{machine}}=2^{-23}\).
- binary64: \(\varepsilon_{\text{machine}}=2^{-52}\).

A related quantity is the **unit roundoff** \(u\), the maximum relative error bound of round-to-nearest in the standard model:

\[
\boxed{u=2^{-p}=\frac12\varepsilon_{\text{machine}}.}
\]

For binary64, \(u=2^{-53}\). Some texts use the term epsilon for unit roundoff rather than the distance from 1 to the next number; when reading documentation, verify the convention.

### 6.1. Rounding error model

For a correctly rounded operation whose exact result is finite and does not hit overflow or underflow, we typically model:

\[
\boxed{
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\le u
}
\]

for a nonzero normal result when using round-to-nearest mode. Here \(\operatorname{fl}(z)\) is the rounded machine value.

This model is a useful analytical approximation, not a formula that applies unconditionally to all special values, subnormal numbers, or all rounding modes.

### 6.2. Round to nearest, ties to even

The most common mode is round to nearest, ties to even:

1. Choose the machine number closest to the exact value.
2. If the exact value lies halfway between two machine numbers, choose the one whose last significand bit is even.

This rule reduces systematic bias when rounding many values. IEEE 754 also specifies other rounding directions such as toward 0, toward \(+\infty\), toward \(-\infty\), and an alternative tie-breaking mode.

## 7. Absolute error and relative error

Suppose \(x\) is the exact value and \(\widehat x\) is the computed value.

**Absolute error**:

\[
\boxed{E_{\text{abs}}=|\widehat x-x|.}
\]

Absolute error measures distance in the units of the quantity.

**Relative error** when \(x\ne0\):

\[
\boxed{
E_{\text{rel}}=\frac{|\widehat x-x|}{|x|}.
}
\]

Relative error compares the error to the magnitude of the true value, making it convenient when evaluating quantities at different scales.

For example, if the true value is 1000 and the result is 999:

\[
E_{\text{abs}}=1,\qquad
E_{\text{rel}}=0.001=0.1\%.
\]

If the true value is 0.001 and the result is 0.002:

\[
E_{\text{abs}}=0.001,\qquad
E_{\text{rel}}=1=100\%.
\]

The absolute errors are identical, yet the relative deviations differ drastically.

When the true value is 0 or very close to 0, relative error is undefined or becomes very large. In such cases, absolute error or a combined criterion should be used.

## 8. Why do floating-point operations not obey all algebraic rules?

In exact real arithmetic, addition is associative:

\[
(a+b)+c=a+(b+c).
\]

In floating-point, each operation may be rounded, so two ways of grouping operations can yield different results.

### 8.1. Addition is not associative

In binary64, consider the values:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

When computing:

\[
(a+b)+c,
\]

we obtain \(0+1=1\).

However, when computing:

\[
a+(b+c),
\]

the addition \(b+c\) may round to \(-10^{16}\), because 1 is too small compared to the representation spacing at that magnitude. The final result can be:

\[
10^{16}+(-10^{16})=0.
\]

The two groupings yield different results. Therefore, one cannot arbitrarily reorder or regroup additions in numerical programs.

### 8.2. Loss of small contributions

If a very small number is added to a very large number, the small number can be absorbed:

\[
\operatorname{fl}(10^{16}+1)=10^{16}
\]

in binary64. The contribution of 1 does not alter the stored value.

This phenomenon is often called absorption or loss of significance.

## 9. Catastrophic cancellation

**Catastrophic cancellation** occurs when subtracting two nearly equal values. The matching leading digits are eliminated, causing pre-existing errors in each input value to become large relative to the remaining difference.

For example, for small positive \(x\):

\[
\sqrt{1+x}-1
\]

is the difference of two numbers near 1. If computed directly, many significant digits can be lost.

Multiplying numerator and denominator by the conjugate expression:

\[
\begin{aligned}
\sqrt{1+x}-1
&=\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{\sqrt{1+x}+1}\\
&=\boxed{\frac{x}{\sqrt{1+x}+1}}.
\end{aligned}
\]

This equivalent expression avoids subtracting two nearly equal numbers and is usually more stable when \(x\) is small.

Cancellation does not mean every subtraction of two close numbers creates a large error. The issue is that subtraction can amplify relative errors already present in the terms.

## 10. Overflow and underflow

### 10.1. Overflow

Overflow occurs when a result has a magnitude exceeding the finite range of the format. With round-to-nearest, a sufficiently large result typically becomes:

\[
+\infty\quad\text{or}\quad-\infty.
\]

For example, multiplying two very large numbers can produce infinity even though both initial operands are finite.

### 10.2. Underflow

Underflow occurs when a nonzero result has a magnitude too small to be represented in the normal range. If it still lies in the subnormal range, it can be represented with gradually reduced precision; if smaller still, it can round to 0.

Thus, underflow does not necessarily mean the result immediately becomes 0. Subnormal numbers support gradual underflow.

### 10.3. Checking special values

In critical computations, one should check:

- Whether the result is finite or infinite.
- Whether the result is NaN.
- Whether the inputs are valid.
- Whether any division has a zero or nearly zero denominator.
- Whether the result lies within the value domain supported by the algorithm.

## 11. Accuracy when summing many numbers

When summing many numbers of differing magnitudes, the summation order affects the error. A simple way to reduce loss is to sum numbers in increasing order of magnitude, though this does not guarantee optimality in all cases.

### 11.1. Pairwise summation

Pairwise summation splits a sequence into small groups, sums pairs, and then continues summing intermediate sums. This usually has better accumulated error than sequential summation for long sequences, and is also easy to parallelize.

### 11.2. Kahan compensated summation

Kahan's algorithm maintains a compensation variable to track the small part lost during addition:

~~~text
sum = 0
correction = 0

for x in values:
    y = x - correction
    t = sum + y
    correction = (t - sum) - y
    sum = t

return sum
~~~

The idea is to feed the error from the previous addition back into the next addition. Kahan summation usually improves sum accuracy, though it remains subject to format limits and does not fix all error sources.

## 12. Comparing floating-point numbers

One should not assume two computed results must be strictly equal after passing through different floating-point operations.

A comparison standard combining absolute and relative error is:

\[
\boxed{
|a-b|\le \text{atol}
+\text{rtol}\cdot\max(|a|,|b|).
}
\]

Where:

- atol is the absolute tolerance, useful near 0.
- rtol is the relative tolerance, useful as magnitude varies.

Choose tolerances based on the required accuracy of the application and the scale of the data; there is no single pair of atol, rtol suitable for every problem.

### 12.1. Why should an arbitrary epsilon not be used?

If the tolerance is too large, two significantly different values may be treated as equal. If too small, valid results may be treated as different solely due to rounding error.

One should consider:

1. The units and scale of magnitude of the quantity.
2. Accumulated error of the algorithm.
3. Input precision.
4. Consequences of accepting or rejecting a result.

## 13. Rules for stable computation

Several practices help limit numerical errors:

1. **Avoid subtracting two nearly equal numbers** if a more stable equivalent algebraic expression exists.
2. **Avoid adding a very small number to a very large number** when the small part needs to be preserved; the computation can be reorganized.
3. **Choose a proper summation order**, using pairwise or Kahan summation for long sums when necessary.
4. **Avoid overly large or overly small intermediates** by rescaling or transforming formulas.
5. **Use stable library functions**, such as specialized functions for log(1+x) or exp(x)-1 when x is small.
6. **Check for NaN, infinity, and input domain** at algorithm boundaries.
7. **Use appropriate data types**; do not store large integer identifiers as floats if exact unit precision must be preserved.
8. **Do not assume operations are associative** when refactoring or parallelizing programs.
9. **Evaluate error with test data containing edge cases**, not just typical examples.

## 14. Example with decimal numbers 0.1 and 0.2

In binary, 0.1 and 0.2 have infinite expansions. They are rounded to the nearest binary64 numbers. Hence, a common computing environment can yield:

~~~python
0.1 + 0.2
0.30000000000000004

(0.1 + 0.2) == 0.3
False
~~~

This result is not a bug specific to one programming language; it is a consequence of finite binary representation and rounding. When displaying, formatting libraries typically choose a short decimal string that converts back to the exact stored binary64 value.

If a problem requires exact decimal arithmetic under financial rules, a decimal type or integers in the smallest unit (e.g., storing cents instead of dollars) can be used. If the problem is scientific computation, an appropriate error tolerance should be used instead of exact equality comparison.

## 15. Rational numbers, decimals, and data types

A rational number \(m/n\) has a finite binary representation when, in lowest terms, the denominator \(n\) contains only factors of 2. For example:

\[
\frac18=0.001_2
\]

terminates in binary, whereas:

\[
\frac1{10}
\]

has a denominator containing a factor of 5, so its binary representation repeats infinitely.

Therefore:

- Integers within the precision range are represented exactly.
- Fractions whose denominators are powers of 2 have finite binary representations.
- Many common decimals such as 0.1, 0.2, and 0.3 are not represented exactly in binary floating-point.
- Irrational numbers do not have exact finite binary representations.

When choosing a data type, consider the meaning of the quantity:

| Need | Typically suitable choice |
|---|---|
| Scientific computation, graphics, simulation | binary32 or binary64 depending on error and performance |
| Computation requiring higher precision | binary64, extended-precision floating-point, or arbitrary-precision arithmetic libraries |
| Currency in fixed smallest units | Integer in the smallest unit |
| Business decimal and rounding rules | Decimal type with explicit rounding policy |
| Large integer identifiers or counters | Wide-enough integer type or arbitrary-precision integers |

## 16. Common mistakes

| Mistake | Why it is wrong | How to fix it |
|---|---|---|
| Assuming every terminating decimal is represented exactly in binary | The reduced denominator may contain factors other than 2 | Check representation or use decimal when needed |
| Comparing two real numbers with exact equality after approximate calculations | Rounding error can create a tiny discrepancy | Use an appropriate absolute/relative tolerance criterion |
| Thinking binary64 has 64 significand bits | Only 52 bits are stored for the significand plus one implicit 1-bit | Distinguish stored bits from 53-bit precision |
| Confusing machine epsilon with unit roundoff | The two quantities differ by a factor of 2 under common conventions | State clearly which definition is used |
| Assuming floating-point numbers are evenly spaced | Representation spacing grows with the exponent | Examine ULP/spacing at the magnitude scale under consideration |
| Assuming addition is associative | Rounding after each operation makes results order-dependent | Maintain a suitable order and use stable summation algorithms |
| Subtracting two close numbers without checking cancellation | Input error can be relatively amplified | Transform the formula to avoid cancellation |
| Assuming underflow always immediately gives 0 | There is a subnormal number range | Check subnormals and hardware policy |
| Failing to check for NaN or infinity | Special values have different propagation and comparison rules | Check finiteness and NaN |
| Storing large integers in floats | Not every large integer can be represented | Use a sufficiently wide integer type |

## 17. Self-check exercises

**Question 1.** What fields make up a binary floating-point number? What is the role of each field?

**Question 2.** For binary64, how many sign, exponent, and stored significand bits are there? How many significant bits of precision does it have?

**Question 3.** Write the value form of a normal number in terms of the sign bit, significand, and biased exponent.

**Question 4.** Distinguish between normal and subnormal numbers.

**Question 5.** Under the convention of distance from 1 to the next machine number, what is machine epsilon for binary64?

**Question 6.** Distinguish between absolute error and relative error.

**Question 7.** Why can \((a+b)+c\) differ from \(a+(b+c)\) in floating-point arithmetic?

**Question 8.** Explain catastrophic cancellation and state one way to avoid it.

**Question 9.** Distinguish between overflow and underflow.

**Question 10.** Why should a tolerance criterion be used instead of exact equality comparison for approximate results?

### Suggested answers

1. The sign bit determines the sign; the exponent field determines magnitude by a power of the base; the significand field stores the significant bits.
2. 1 sign bit, 11 exponent bits, 52 stored significand bits; 53 significant bits due to the implicit leading 1 in normal numbers.
3. \(x=(-1)^s(1.F)_2\,2^{E-\text{bias}}\).
4. Normal numbers have an implicit leading 1 bit; subnormal numbers use \(0.F\) and exponent \(1-\text{bias}\), allowing representation of very small numbers near 0.
5. \(2^{-52}\).
6. Absolute error is \(|\widehat x-x|\); relative error is \(|\widehat x-x|/|x|\) when \(x\ne0\).
7. Each addition may be rounded, so different groupings of operations may round at different stages and magnitudes.
8. Subtracting two close numbers removes matching leading digits, making pre-existing errors large relative to the difference; rewrite the expression algebraically to avoid direct subtraction.
9. Overflow occurs when magnitude exceeds the finite range; underflow occurs when a result is too small, potentially becoming a subnormal number or rounding to 0.
10. Approximate results often deviate by a few units in the last place; tolerances combine absolute and relative error levels according to application requirements.

## Conclusion

Floating-point numbers use finitely many bits to approximate real numbers via sign, exponent, and significand fields. IEEE 754 defines formats, normal and subnormal numbers, and special values such as signed zero, infinity, and NaN. Precision is limited by the number of significant bits; each operation may round, so computations do not always preserve the algebraic rules of exact real numbers. Understanding machine epsilon, unit roundoff, absolute/relative error, cancellation, overflow, and underflow helps design more stable algorithms. In practice, choose data types according to quantity semantics, control errors, and use numerical formulas appropriate to the value domain.
