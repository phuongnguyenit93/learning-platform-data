# Absolute error, relative error, and significant digits

In numerical computation, the result is usually an approximate value rather than an exact value. Computers store numbers with a finite number of bits; measurements have finite resolution; iterative algorithms usually stop when the discrepancy is sufficiently small. Therefore, when reporting a result, we need to know how far it deviates from the true value and whether that deviation is significant relative to the scale of the quantity.

**Absolute error** measures deviation in the original units. **Relative error** compares the deviation to the magnitude of the true value. **Significant digits** indicate the precision conveyed in the notation of an approximate number. These three concepts help evaluate computational results, choose stopping thresholds, compare measurements, and avoid reporting more digits than the data's reliability supports.

This lesson belongs to the **Numerical Computation** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures.

After this lesson, learners can:

- Distinguish between an exact value, an approximate value, and signed error.
- Compute absolute error, relative error, and percentage error.
- Choose an error measure suitable for the units, scale, and the case where the true value is 0.
- Interpret an error bound when the true value is not known exactly.
- Determine the number of significant digits and round properly as required.
- Distinguish significant digits from digits after the decimal point.
- Describe rounding error in floating-point systems.
- Analyze how error propagates through addition, subtraction, multiplication, division, and differentiable functions.
- Recognize cancellation of significant digits and the difference between data accuracy and algorithm stability.
- Use error criteria to evaluate results and set stopping conditions for numerical algorithms.

## 1. Exact value, approximate value, and error

Let \(x\) be the exact value of a quantity and \(\hat{x}\) be the computed or measured approximate value.

**Signed error** is defined as:

\[
e=\hat{x}-x.
\]

- If \(e>0\), the approximate value is greater than the exact value.
- If \(e<0\), the approximate value is less than the exact value.
- If \(e=0\), the two values are equal.

Signed error shows the direction of deviation, but when evaluating the magnitude of the difference, we usually use the absolute value.

### 1.1. Absolute error

**Absolute error** is:

\[
\boxed{E_{\mathrm{abs}}=|\hat{x}-x|=|e|.}
\]

Absolute error has the same units as the quantity being measured or computed.

For example, if the exact length is \(2.5\) m and the measured result is \(2.47\) m:

\[
E_{\mathrm{abs}}=|2.47-2.5|=0.03\text{ m}.
\]

Absolute error indicates that the measurement deviates by 3 cm.

### 1.2. Relative error

If \(x\ne0\), **relative error** is:

\[
\boxed{
E_{\mathrm{rel}}
=\frac{|\hat{x}-x|}{|x|}.
}
\]

Relative error is dimensionless. It indicates what fraction of the magnitude of the exact value the absolute error represents.

Percentage error is:

\[
\boxed{
E_{\%}=100E_{\mathrm{rel}}\%.
}
\]

With the length example:

\[
E_{\mathrm{rel}}=\frac{0.03}{2.5}=0.012,
\]

so:

\[
E_{\%}=1.2\%.
\]

### 1.3. Why are both measures needed?

Consider two measurements:

| Exact quantity | Approximate value | Absolute error | Relative error |
|---:|---:|---:|---:|
| 1000 | 1001 | 1 | 0.1% |
| 2 | 3 | 1 | 50% |

Both have an absolute error of 1, yet the extent of the discrepancy differs greatly relative to the scale of the quantity. Relative error helps compare accuracy across quantities with different magnitudes or units.

Conversely, absolute error remains important when tolerances are given in the original units, for example when a deviation must not exceed 1 millisecond or 0.1 mm.

## 2. The case where the exact value is 0

If \(x=0\), the relative error formula:

\[
\frac{|\hat{x}-x|}{|x|}
\]

is undefined. In this case, one must use absolute error or another well-defined reference scale.

For example, if the exact root of an equation is 0 and the algorithm returns \(10^{-8}\), the absolute error is \(10^{-8}\). One cannot divide by the exact root's magnitude of 0 to form a standard relative error.

In some applications, people normalize by a reference quantity \(s>0\), such as:

\[
E_{\mathrm{scaled}}=\frac{|\hat{x}-x|}{s}.
\]

The value \(s\) must be meaningful for the problem, such as a physical scale or a norm of the data. One should not arbitrarily replace the denominator with \(|\hat{x}|\) and call it the standard relative error without stating the convention.

### 2.1. When the exact value is very close to 0

Even when \(x\ne0\), relative error can be very large if \(|x|\) is very small. This does not necessarily mean the absolute error is large.

For example:

\[
x=10^{-9},\qquad \hat{x}=2\times10^{-9}.
\]

Then:

\[
E_{\mathrm{abs}}=10^{-9},
\qquad
E_{\mathrm{rel}}=1=100\%.
\]

The absolute error is very small on the unit scale, yet the approximate result is twice the true value. One must examine which quantity is meaningful in the application before evaluating the result.

## 3. Error bounds when the exact value is unknown

In practical computation, we often do not know \(x\) exactly. Thus, we cannot directly compute \(|\hat{x}-x|\). Instead, we may know or prove a bound:

\[
\boxed{|\hat{x}-x|\leq\varepsilon.}
\]

Then \(\varepsilon\) is an **upper bound on the absolute error**.

If we also know \(|x|\geq m>0\), we deduce:

\[
E_{\mathrm{rel}}
=\frac{|\hat{x}-x|}{|x|}
\leq\frac{\varepsilon}{m}.
\]

This bound is useful when the exact solution is not explicitly known, but it can be proven to lie outside a neighborhood of 0.

### 3.1. The true value lies in an interval

Suppose we only know:

\[
x\in[a,b]
\]

and have an approximate result \(\hat{x}\). The absolute error bound is:

\[
\boxed{
E_{\mathrm{abs}}
\leq\max(|\hat{x}-a|,|\hat{x}-b|).
}
\]

If \(\hat{x}\) is the midpoint of the interval \([a,b]\), this bound equals half the interval width:

\[
E_{\mathrm{abs}}\leq\frac{b-a}{2}.
\]

For example, a measurement is reported as \(12.4\) with a rounding uncertainty of \(\pm0.05\). We can represent:

\[
x\in[12.35,12.45]
\]

according to the convention of rounding to one decimal place, aside from tie-breaking rules for exact midpoints. Then the absolute error bound is approximately \(0.05\).

### 3.2. Error and measurement uncertainty

In metrology, **error** is the deviation between a result and a true reference value; **measurement uncertainty** describes the doubt or dispersion interval associated with the measurement result. The two concepts are related but not identical.

A measurement may be reported in the form:

\[
x=12.40\pm0.03.
\]

The \(\pm\) sign must be interpreted according to the report's convention: error bound, standard uncertainty, or expanded interval. The meaning should be stated explicitly rather than treating every \(\pm\) symbol as the same type of guarantee.

## 4. Comparing absolute and relative error in numerical problems

### 4.1. Absolute error is suitable when

- The tolerance is specified in the original units.
- The true value can be 0.
- The quantity has a fixed scale and an absolute deviation threshold suffices for evaluation.
- A direct bound on the deviation is needed.

For example, a controller must keep temperature deviation within \(0.2^\circ C\). Here, an absolute error bound is the natural criterion.

### 4.2. Relative error is suitable when

- Comparing accuracy across values of different magnitudes.
- Caring about the proportion of deviation relative to the true value.
- Checking the relative accuracy of a calculation.
- Setting a stopping criterion based on proportional change.

For example, an error of 1 unit in computing \(10^6\) has a different significance from an error of 1 unit in computing 2.

### 4.3. Combining both criteria may be needed

A commonly used acceptance condition is:

\[
|\hat{x}-x|
\leq \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
\]

Where:

- \(\varepsilon_{\mathrm{abs}}\) controls the error when values are near 0.
- \(\varepsilon_{\mathrm{rel}}\) controls the error according to the magnitude of the quantity.

In a program, if \(x\) is unknown, a comparison may use the scale of the two approximate values, but the convention must be clearly stated and care must be taken when both are near 0.

## 5. Significant digits

**Significant digits** (or significant figures) are the digits that express the precision of a number according to its notation and rounding rules.

For a nonzero decimal number, it can be written in scientific notation:

\[
x=\pm m\times10^e,
\qquad 1\leq |m|<10.
\]

The digits in the significand \(m\) are the significant digits. Scientific notation helps clearly determine the number of significant digits, especially for numbers with many leading or trailing zeros.

### 5.1. Rules for identifying significant digits

- Nonzero digits are always significant.
- Zeros between two nonzero digits are significant.
- Leading zeros before the first nonzero digit are not significant; they only locate the decimal point.
- Trailing zeros in the fractional part are significant if written to indicate precision.
- Trailing zeros in an integer without a decimal point can be ambiguous; scientific notation should be used to make it clear.

Examples:

| Notation | Significant digits | Explanation |
|---|---:|---|
| \(0.00450\) | 3 | Leading zeros are not significant; 4, 5, and the trailing 0 are significant |
| \(105.0\) | 4 | The middle 0 and the 0 after the decimal point are significant |
| \(7.020\) | 4 | The middle 0 and the trailing 0 are significant |
| \(3.4\times10^5\) | 2 | The significand has two digits |
| \(3.400\times10^5\) | 4 | The significand has four digits |
| \(1500\) | Ambiguous | Unclear whether trailing zeros indicate precision or only place value |

### 5.2. Significant digits differ from decimal places

- \(123.45\) has 5 significant digits and 2 digits after the decimal point.
- \(0.0012345\) also has 5 significant digits but has 7 digits after the decimal point.
- \(12300\) can be interpreted in multiple ways if precision is not specified.

Therefore, one cannot determine the number of significant digits merely by counting digits after the decimal point.

## 6. Rounding to n significant digits

To round a decimal number to \(n\) significant digits:

1. Ignore leading zeros.
2. Identify the \(n\)-th significant digit.
3. Look at the digit immediately following it.
4. If the next digit is from 5 to 9, increment the last retained digit by 1; if from 0 to 4, keep it unchanged.
5. Handle carries if the last retained digit is 9.
6. Keep necessary trailing zeros to express the exact number of significant digits.

The rule above describes common round-to-nearest rounding. Some systems use a different rule for exact halfway cases, such as round half to even.

### 6.1. Rounding examples

| Original number | Significant digits to keep | Result |
|---:|---:|---:|
| 12345.6 | 4 | \(1.235\times10^4\) |
| 0.00456789 | 3 | 0.00457 |
| 98.765 | 3 | 98.8 |
| 9.996 | 3 | 10.0 |
| 0.00081234 | 2 | \(8.1\times10^{-4}\) |

In the example \(9.996\), rounding to three significant digits produces \(10.0\). Writing \(10.0\) expresses three significant digits; writing simply \(10\) would not make the intended precision clear.

### 6.2. Rounding an approximate value can change the error

Suppose the exact value is:

\[
x=12.34567.
\]

Rounding to four significant digits gives:

\[
\hat{x}=12.35.
\]

Absolute error:

\[
E_{\mathrm{abs}}=|12.35-12.34567|=0.00433.
\]

Relative error:

\[
E_{\mathrm{rel}}
=\frac{0.00433}{12.34567}
\approx3.51\times10^{-4}.
\]

The number of retained significant digits does not directly tell the absolute error; both the decimal position and the magnitude of the number must be considered.

## 7. Relationship between significant digits and relative error

With round-to-nearest in base 10, if a nonzero number is rounded to \(n\) significant digits, the absolute error does not exceed half a unit in the position of the last significant digit.

If:

\[
x=m\times10^e,\qquad1\leq |m|<10,
\]

then the place value of the \(n\)-th significant digit is \(10^{e-n+1}\). Hence:

\[
E_{\mathrm{abs}}
\leq\frac12\,10^{e-n+1}.
\]

Since \(|x|\geq10^e\), we have the relative bound:

\[
\begin{aligned}
E_{\mathrm{rel}}
&=\frac{E_{\mathrm{abs}}}{|x|}\\
&\leq
\frac{\frac12\,10^{e-n+1}}{10^e}\\
&=\frac12\,10^{1-n}.
\end{aligned}
\]

Thus, a commonly used sufficient condition to say a result is accurate to \(n\) significant digits is:

\[
\boxed{
E_{\mathrm{rel}}<\frac12\,10^{1-n}
=5\times10^{-n}.
}
\]

This bound is tied to round-to-nearest and normalized representation. With chopping (truncation), the error bound can be nearly twice as large:

\[
E_{\mathrm{rel}}<10^{1-n}.
\]

### 7.1. Reference threshold table

| Significant digits \(n\) | Round-to-nearest relative bound |
|---:|---:|
| 1 | \(5\times10^{-1}=0.5\) |
| 2 | \(5\times10^{-2}=0.05\) |
| 3 | \(5\times10^{-3}=0.005\) |
| 4 | \(5\times10^{-4}=0.0005\) |
| 5 | \(5\times10^{-5}=0.00005\) |
| 6 | \(5\times10^{-6}=0.000005\) |

For example, to guarantee at least 4 significant digits under this criterion, a relative error bound smaller than \(5\times10^{-4}\) is required.

### 7.2. Example checking significant digits

Suppose the exact value is \(x=250\), and the computed result is \(\hat{x}=250.08\).

We have:

\[
E_{\mathrm{abs}}=0.08,
\]

\[
E_{\mathrm{rel}}=\frac{0.08}{250}=0.00032.
\]

Since:

\[
0.00032<5\times10^{-4},
\]

the result satisfies the sufficient condition to be accurate to 4 significant digits under round-to-nearest. It also satisfies the threshold for 3 significant digits.

## 8. Rounding error in computers

Computers typically represent real numbers using a finite number of bits. Many decimal numbers cannot be represented exactly in binary, so the stored value is a nearest representable number.

For example, the decimal fraction \(0.1\) has a non-terminating repeating binary representation. In a finite binary floating-point format, it must be rounded.

A commonly used model for the result of a floating-point operation is:

\[
\boxed{
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\leq u,
}
\]

where \(z\) is the exact result of the operation, \(\operatorname{fl}(z)\) is the machine result, and \(u\) is the **unit roundoff**.

This model applies when the result lies in the normal number range, the operation is rounded according to the assumed rule, and there is no overflow or underflow altering the behavior.

### 8.1. Unit roundoff and machine epsilon

In a base-\(\beta\) system with \(t\) digits in the significand, round-to-nearest has the typical bound:

\[
\boxed{u=\frac12\beta^{1-t}.}
\]

If chopping is used instead of round-to-nearest, the corresponding bound can be:

\[
u_{\mathrm{chop}}=\beta^{1-t}.
\]

In IEEE 754 binary arithmetic with \(p\) bits of precision in the significand, the standard unit roundoff for round-to-nearest is:

\[
u=2^{-p}.
\]

One must distinguish unit roundoff from machine epsilon as defined in some libraries. In a binary system with \(p\) significand bits, the distance from 1 to the next larger machine number is typically:

\[
\varepsilon_{\mathrm{mach}}=2^{1-p}=2u.
\]

Naming conventions in software may differ; when using a machine constant, check the library's definition.

### 8.2. Representation error and algorithmic error

- **Representation error** arises when an input value cannot be stored exactly in the machine number format.
- **Operation rounding error** arises after addition, multiplication, division, or other operations.
- **Algorithmic error** can accumulate from many computation steps and from the design of the method.

A result can be inaccurate because the input data is already approximate, because each operation rounds, or because the algorithm amplifies perturbations.

## 9. Error propagation through arithmetic operations

Suppose:

\[
\hat{x}=x+\Delta x,\qquad
\hat{y}=y+\Delta y.
\]

Input errors can affect the result after performing arithmetic operations.

### 9.1. Addition

We have:

\[
\hat{x}+\hat{y}=(x+y)+(\Delta x+\Delta y).
\]

The absolute error of the sum before accounting for additional rounding is:

\[
\boxed{
|\Delta(x+y)|
\leq|\Delta x|+|\Delta y|.
}
\]

If the two errors have opposite signs, they may cancel; however, when a safe bound is needed, we use the sum of absolute values.

### 9.2. Subtraction and cancellation of significant digits

For the difference:

\[
\hat{x}-\hat{y}
=(x-y)+(\Delta x-\Delta y).
\]

The absolute error bound is still:

\[
|\Delta(x-y)|\leq|\Delta x|+|\Delta y|.
\]

However, if \(x\) and \(y\) are very close to each other, \(|x-y|\) is small. Small input absolute errors can become a very large relative error in the difference. This phenomenon is related to **cancellation**.

For example:

\[
x=1.23456,\qquad y=1.23455.
\]

The exact difference is:

\[
x-y=0.00001.
\]

If each input already has an absolute error of about \(0.000005\), then the error of the difference can be on the same order as the difference itself. Many significant digits of the result are lost even though both inputs appear quite accurate.

### 9.3. Multiplication

We have:

\[
\begin{aligned}
\hat{x}\hat{y}
&=(x+\Delta x)(y+\Delta y)\\
&=xy+x\Delta y+y\Delta x+\Delta x\Delta y.
\end{aligned}
\]

Therefore, the absolute error is:

\[
\Delta(xy)
=x\Delta y+y\Delta x+\Delta x\Delta y.
\]

If \(x,y\ne0\), let the signed relative errors be:

\[
\delta_x=\frac{\Delta x}{x},\qquad
\delta_y=\frac{\Delta y}{y},
\]

then:

\[
\frac{\hat{x}\hat{y}-xy}{xy}
=
\delta_x+\delta_y+\delta_x\delta_y.
\]

When the errors are small, the product term is usually smaller than the first-order terms, so the relative error of the product is approximately the sum of the two signed relative errors.

### 9.4. Division

Suppose \(y\ne0\) and \(|\Delta y|<|y|\), so the approximate denominator is nonzero. We have:

\[
\frac{\hat{x}}{\hat{y}}
=
\frac{x(1+\delta_x)}{y(1+\delta_y)}.
\]

The signed relative error of the quotient is:

\[
\frac{\hat{x}/\hat{y}-x/y}{x/y}
=
\frac{1+\delta_x}{1+\delta_y}-1
=
\frac{\delta_x-\delta_y}{1+\delta_y}.
\]

For small \(|\delta_y|\), the relative error of the quotient is approximately \(\delta_x-\delta_y\). If the denominator is very close to 0, the quotient can be very sensitive to perturbations.

## 10. Error propagation through differentiable functions

Suppose input \(x\) is perturbed by a small amount \(\Delta x\), and \(f\) is differentiable at \(x\). The first-order Taylor approximation gives:

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x.
\]

Hence the output absolute error is approximately:

\[
\boxed{
|\Delta f|\approx|f'(x)|\,|\Delta x|.
}
\]

If \(x\ne0\) and \(f(x)\ne0\), the relative error is approximately:

\[
\frac{|\Delta f|}{|f(x)|}
\approx
\left|\frac{xf'(x)}{f(x)}\right|
\frac{|\Delta x|}{|x|}.
\]

The quantity:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=
\left|\frac{xf'(x)}{f(x)}\right|
}
\]

is the local relative condition number of the problem \(f\) at \(x\), when the quantities are nonzero.

If \(\kappa_{\mathrm{rel}}\) is large, a small relative error in the input can produce a large relative error in the output.

### 10.1. Square function example

For:

\[
f(x)=x^2,
\]

we have:

\[
f'(x)=2x.
\]

Therefore:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(2x)}{x^2}\right|=2
\]

for \(x\ne0\). A small relative error in the input is amplified approximately twofold in the output.

### 10.2. Reciprocal function example

For:

\[
f(x)=\frac1x,
\]

we have:

\[
f'(x)=-\frac1{x^2}.
\]

It follows that:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(-1/x^2)}{1/x}\right|=1.
\]

For \(x\ne0\), a small input relative error is transmitted to the output at the same order in the first-order approximation.

## 11. Problem conditioning and algorithm stability

Two concepts must be distinguished:

- **Problem conditioning** describes how sensitive the output is to small changes in the input data.
- **Algorithm stability** describes whether an algorithm keeps errors well controlled during computation.

An ill-conditioned problem can be sensitive to input data even when using a stable algorithm. Conversely, a well-conditioned problem can still yield poor results if the algorithm is unstable.

### 11.1. Cancellation example

Consider the expression:

\[
f(x)=\sqrt{x+1}-\sqrt{x}
\]

for very large \(x\). The two square roots are close to each other, so subtraction can lose many significant digits.

We perform an algebraic transformation:

\[
\begin{aligned}
f(x)
&=\frac{(\sqrt{x+1}-\sqrt{x})(\sqrt{x+1}+\sqrt{x})}
{\sqrt{x+1}+\sqrt{x}}\\
&=\frac1{\sqrt{x+1}+\sqrt{x}}.
\end{aligned}
\]

The second equivalent expression avoids subtracting two nearly equal numbers and is usually more numerically stable when \(x\) is large.

Lesson: the same mathematical function can have multiple equivalent computational expressions, yet their sensitivity to rounding error differs.

## 12. Error criteria and algorithm stopping conditions

In an iterative algorithm, the exact solution is usually unknown, so we cannot compute the true error directly. We typically use an **estimated error** between two consecutive iterates.

If \(x_k\) and \(x_{k+1}\) are two consecutive approximations, the absolute difference is:

\[
d_k=|x_{k+1}-x_k|.
\]

The estimated relative difference can be defined as:

\[
r_k=
\frac{|x_{k+1}-x_k|}
{|x_{k+1}|}
\]

if \(x_{k+1}\ne0\).

A commonly used combined stopping criterion is:

\[
\boxed{
|x_{k+1}-x_k|
\leq
\varepsilon_{\mathrm{abs}}
+
\varepsilon_{\mathrm{rel}}|x_{k+1}|.
}
\]

This criterion controls the change between two iterates; it does not automatically prove that the error relative to the true solution is smaller than that threshold. To have a guarantee on the true error, further convergence analysis or a suitable error bound is needed.

### 12.1. Stopping criterion example

Suppose:

\[
x_k=2.7180,\qquad x_{k+1}=2.7183,
\]

and choose:

\[
\varepsilon_{\mathrm{abs}}=10^{-5},
\qquad
\varepsilon_{\mathrm{rel}}=10^{-4}.
\]

Absolute difference:

\[
d_k=0.0003.
\]

Allowable threshold:

\[
10^{-5}+10^{-4}(2.7183)=0.00028183.
\]

Since \(0.0003>0.00028183\), the stopping condition is not yet met.

If the next step gives \(x_{k+2}=2.71828\), the new difference is:

\[
|2.71828-2.7183|=0.00002.
\]

Threshold:

\[
10^{-5}+10^{-4}(2.71828)=0.000281828.
\]

The stopping condition is met at this step. The precise conclusion is that two consecutive approximations are sufficiently close according to the chosen criterion; to assert the error relative to the true solution, an additional argument is required.

## 13. Implementing error computation

Small functions can be written to compute absolute error, relative error, and the number of guaranteed significant digits according to the round-to-nearest threshold.

### 13.1. Python code

~~~python
def absolute_error(approx, exact):
    return abs(approx - exact)


def relative_error(approx, exact):
    if exact == 0:
        raise ValueError("relative error is undefined when exact is zero")
    return abs(approx - exact) / abs(exact)


def percent_error(approx, exact):
    return 100.0 * relative_error(approx, exact)


def guaranteed_significant_digits(approx, exact):
    """
    Return the largest n for which
    relative error < 0.5 * 10**(1-n).
    This criterion assumes decimal rounding-to-nearest.
    """
    if exact == 0:
        raise ValueError("significant-digit relative criterion needs nonzero exact value")

    rel = relative_error(approx, exact)
    if rel == 0:
        return None  # exact equality: no finite upper limit

    n = 0
    while rel < 0.5 * 10 ** (1 - (n + 1)):
        n += 1
    return n


x = 12.34567
x_hat = 12.35

print("Absolute error:", absolute_error(x_hat, x))
print("Relative error:", relative_error(x_hat, x))
print("Percent error:", percent_error(x_hat, x))
print("Guaranteed significant digits:",
      guaranteed_significant_digits(x_hat, x))
~~~

The last function uses the sufficient relative bound to guarantee the number of significant digits under round-to-nearest; it does not replace the rounding rules of a specific measurement system. In real programs, floating-point error when computing the error quantities themselves must be considered.

### 13.2. Checking near-equality in programs

Comparing real numbers using exact equality is usually inappropriate when results are produced by floating-point operations. Instead, one can use:

\[
|a-b|\leq\text{atol}+\text{rtol}\cdot|b|.
\]

Here atol is the absolute tolerance and rtol is the relative tolerance. Some libraries use a more symmetric scale, such as normalizing by \(\max(|a|,|b|)\). Be sure to read the exact convention of the comparison function being used.

## 14. Common mistakes

**Confusing absolute error with relative error.** Absolute error has units; relative error is a dimensionless ratio.

**Dividing by the approximate value instead of the exact value without stating the convention.** The standard definition uses \(|x|\) in the denominator. When \(x\) is unknown, it should be explicitly called an estimated relative error or an alternative criterion.

**Computing relative error when the true value is 0.** Division by 0 is undefined; use absolute error or another normalized scale.

**Assuming the same absolute error means the same accuracy.** An error of 1 on a value of 1000 is vastly different from an error of 1 on a value of 2.

**Counting leading zeros as significant digits.** In \(0.00045\), there are only two significant digits.

**Dropping trailing zeros that indicate precision.** \(2.50\) indicates three significant digits, whereas \(2.5\) indicates two digits in standard notation.

**Confusing significant digits with decimal places.** Two numbers with the same number of significant digits can have very different numbers of digits after the decimal point.

**Reporting too many digits.** A result printed to 15 digits does not mean the data or algorithm is accurate to 15 digits.

**Adding signed errors when a safe bound is needed.** Errors may cancel in a specific case, but a general bound usually uses the sum of absolute values.

**Ignoring cancellation of significant digits.** Subtracting two nearly equal numbers can cause the relative error of the result to increase sharply.

**Equating small iteration error with small solution error.** Two consecutive iterates being close does not necessarily mean they are close to the true solution if the algorithm has not converged or is stalling in a flat region.

**Confusing problem conditioning with algorithm stability.** A problem sensitive to input and an algorithm amplifying errors are two different sources of difficulty.

**Ignoring overflow and underflow.** The simple floating-point relative error model may not apply when the result exceeds the representable range or falls into the subnormal region.

## 15. Error evaluation and result reporting workflow

When obtaining a computational or measurement result, carry out the following steps:

1. **Identify the reference value.** State the exact value, standard value, or interval containing the true value.
2. **Specify the error convention.** Use signed error, absolute error, relative error, or percentage error.
3. **Check the denominator.** If the true value is 0 or near 0, avoid using standard relative error without explanation.
4. **Compute or prove an error bound.** Distinguish known true error from a guaranteed bound.
5. **Determine the number of significant digits.** Use scientific notation to clarify trailing zeros.
6. **Round consistently.** Do not retain digits beyond what the data supports.
7. **Consider error propagation.** Analyze operations and functions that may amplify errors.
8. **Check sensitivity and stability.** Distinguish ill-conditioned problems from unstable algorithms.
9. **Choose a stopping criterion.** Use both absolute and relative tolerances when the scale of results varies.
10. **Report completely.** Record the value, units, significant digits, error or uncertainty, and relevant assumptions.

## 16. Self-check exercises

**Exercise 1 — Absolute error.** The exact value is 25.0, and the approximate value is 24.7. Compute the signed error and absolute error.

**Exercise 2 — Relative error.** Using the data from Exercise 1, compute the relative error and percentage error.

**Exercise 3 — Comparing measures.** Two measurements both have an absolute error of 0.5. The exact values are 10 and 1000, respectively. Compute the relative errors and explain which measurement is proportionally more accurate.

**Exercise 4 — Exact value equal to 0.** An exact solution is 0, and an algorithm returns \(10^{-7}\). Can standard relative error be computed? Which quantity should be reported?

**Exercise 5 — Significant digits.** Count the number of significant digits in: \(0.003040\), \(120.50\), \(7.001\), \(5.0\times10^3\).

**Exercise 6 — Rounding.** Round \(0.00987654\) to 3 significant digits.

**Exercise 7 — Significant-digit bound.** To guarantee 5 significant digits under the round-to-nearest criterion, below what threshold must the relative error be?

**Exercise 8 — Sum error.** Two numbers have absolute errors not exceeding 0.01 and 0.02. Give an upper bound on the absolute error of their sum before considering addition rounding.

**Exercise 9 — Relative error of a product.** Two inputs have signed relative errors of \(0.001\) and \(-0.002\), respectively. Compute the exact signed relative error of the product before considering multiplication rounding.

**Exercise 10 — Cancellation.** Explain why subtracting two nearly equal numbers can make the relative error of the result large even when the input absolute errors are small.

**Exercise 11 — Condition number.** For \(f(x)=x^3\), compute the local relative condition number at \(x\ne0\). Approximately how many times is a small input relative error amplified?

**Exercise 12 — Stopping condition.** Given \(x_k=5.0000\), \(x_{k+1}=5.0004\), \(\varepsilon_{\mathrm{abs}}=10^{-4}\), \(\varepsilon_{\mathrm{rel}}=10^{-4}\). Check the condition:
\[
|x_{k+1}-x_k|
\leq\varepsilon_{\mathrm{abs}}+\varepsilon_{\mathrm{rel}}|x_{k+1}|.
\]

**Suggested answers:**

1. \(e=24.7-25.0=-0.3\); \(E_{\mathrm{abs}}=0.3\).
2. \(E_{\mathrm{rel}}=0.3/25=0.012\); percentage error is 1.2%.
3. For 10: \(0.5/10=5\%\). For 1000: \(0.5/1000=0.05\%\). The second measurement is proportionally more accurate.
4. No, because the denominator is 0. Report the absolute error \(10^{-7}\), or use another normalized scale if specified by the problem.
5. \(0.003040\): 4; \(120.50\): 5; \(7.001\): 4; \(5.0\times10^3\): 2.
6. \(0.00988\).
7. \(5\times10^{-5}=0.00005\).
8. Not exceeding \(0.01+0.02=0.03\).
9. \(\delta=\delta_x+\delta_y+\delta_x\delta_y=0.001-0.002-0.000002=-0.001002\), or \(-0.1002\%\).
10. The true difference is small, so the same absolute error accounts for a much larger proportion of the difference; leading digits may cancel.
11. \(\kappa_{\mathrm{rel}}=|x(3x^2)/x^3|=3\). Small input relative error is amplified approximately 3 times.
12. Left-hand side \(=0.0004\). Right-hand side \(=0.0001+0.0001(5.0004)=0.00060004\). Since \(0.0004\leq0.00060004\), the stopping condition is met.

## 17. Learning summary

For an exact value \(x\) and an approximate value \(\hat{x}\), absolute error and relative error are:

\[
E_{\mathrm{abs}}=|\hat{x}-x|,
\qquad
E_{\mathrm{rel}}=\frac{|\hat{x}-x|}{|x|}
\quad(x\ne0).
\]

Absolute error measures deviation in the original units; relative error measures deviation relative to the scale of the true value. When \(x=0\), one must use absolute error or a clearly defined normalized scale.

Significant digits express precision in numerical notation. With round-to-nearest in base 10, a commonly used sufficient condition to guarantee \(n\) significant digits is:

\[
E_{\mathrm{rel}}<5\times10^{-n}.
\]

In computers, representation error and rounding error arise due to finite precision. Errors can propagate through operations, increase sharply when subtracting two nearly equal numbers, or grow when the problem is sensitive to input data. Therefore, evaluating a result requires considering error, significant digits, problem conditioning, and algorithm stability.

In computer science, these concepts support checking numerical results, choosing stopping thresholds, analyzing algorithms, and reporting measurements. Always state the error metric, units, rounding rule, and assumptions before concluding that a result is sufficiently accurate.
