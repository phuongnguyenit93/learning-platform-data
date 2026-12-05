# Exact values vs. approximations vs. asymptotic bounds

In mathematics and computer science, the same quantity can be described at several levels of detail. We can state an exact value, provide an approximate value accompanied by an error, or merely describe the growth rate when the input is large. These three ways of speaking serve different purposes.

For example, the number of operations of an algorithm can be modeled exactly by \(T(n)=3n^2+5n+2\). For \(n=100\), the model gives exactly \(30\,502\) operations. When \(n\) is large, the highest-degree term \(3n^2\) can serve as a relatively good approximation. To classify the growth rate, we can conclude \(T(n)\in\Theta(n^2)\). Exact values, approximations, and asymptotic bounds all speak about \(T\), yet cannot replace one another.

This lesson defines each concept, presents ways to measure error, explains asymptotic notations, and shows how to choose the right level of description when computing or analyzing algorithms.

## 1. Exact values

An **exact value** is a value completely determined by a definition or model, with no implicitly accepted rounding error.

Example:

\[
\frac{1}{8}=0.125
\]

These are two exact ways of writing the same rational number.

Another number:

\[
\sqrt{2}
\]

is an exact expression. The decimal \(1.41421356\ldots\) is its infinite expansion; if we only write \(1.4142\), we are using an approximate value.

An exact value does not have to be written as a finite decimal. Expressions such as \(\pi\), \(\sqrt{2}\), \(e\), \(2^{100}\), or a reduced fraction can all represent values exactly.

### Exact values depend on the model

In a mathematical model, a formula can give an exact result under the stated assumptions. For instance:

\[
T(n)=3n^2+5n+2
\]

is an exact model of the operation count if we have specified clearly which operations are counted and the algorithm always executes that exact number of steps.

For actual running time, this formula is usually not an exact value because time also depends on the processor, memory, operating system, input data, and execution environment. One must distinguish exactness inside a model from how well the model reflects the real system.

### Different representations with the same value

The following expressions are exactly equal:

\[
\frac{3}{4}=0.75=\frac{6}{8}
\]

Notations can differ while referring to the same value. Conversely, two digit strings that look close are not necessarily representing the same value.

## 2. Approximate values

An **approximate value** \(\hat{x}\) is used to represent an exact value \(x\) when we do not need or cannot keep the entire exact representation.

We usually write:

\[
x\approx\hat{x}
\]

Example:

\[
\sqrt{2}\approx1.4142
\]

The symbol \(\approx\) indicates that two values are close within some level of error; it does not assert that they are equal.

An approximate value must be evaluated alongside its precision, error, or rounding rule. Writing only a decimal without stating the precision requirement can cause misunderstanding.

### Rounding and truncation

**Rounding** chooses the nearest representable value according to the number of digits kept. For example, rounding \(\sqrt{2}\) to four decimal places gives:

\[
\sqrt{2}\approx1.4142
\]

**Truncation** drops the digits after the specified position without adjusting the last digit. For positive numbers, truncating \(\sqrt{2}\) to four decimal places also gives \(1.4142\), yet this is the result of a different rule. For other values, rounding and truncation can produce different results.

If rounding to \(k\) decimal places under the nearest rule, the absolute error does not exceed:

\[
\frac{1}{2}\cdot10^{-k}
\]

This bound assumes we are rounding a real number to a decimal grid with step \(10^{-k}\), without considering tie-breaking rules for values halfway between two representable levels.

## 3. Measuring the error of an approximation

Suppose \(x\) is the exact value and \(\hat{x}\) is the approximate value.

### Absolute error

**Absolute error** is the magnitude of the difference:

\[
E_{\mathrm{abs}}=|x-\hat{x}|
\]

For example, with:

\[
x=\sqrt{2},\qquad \hat{x}=1.4142
\]

we have:

\[
E_{\mathrm{abs}}=|\sqrt{2}-1.4142|
\approx0.00001356
\]

Absolute error has the same units as the measured quantity. If length is measured in meters, absolute error is also in meters.

### Relative error

When \(x\ne0\), **relative error** is defined as:

\[
E_{\mathrm{rel}}=\frac{|x-\hat{x}|}{|x|}
\]

Relative error tells what fraction the discrepancy represents compared to the magnitude of the true value. It can be expressed as a percentage:

\[
E_{\%}=100\%\cdot E_{\mathrm{rel}}
\]

With the example above:

\[
E_{\mathrm{rel}}\approx
\frac{0.00001356}{1.41421356}
\approx9.58\cdot10^{-6}
\]

That is, about \(0.000958\%\).

Relative error is useful when comparing accuracy across quantities of different scales. It is undefined by this formula when the exact value \(x=0\); in that case one must use absolute error or another normalization suited to the problem.

### Signed error and bias

Sometimes we need to know whether the approximate value is larger or smaller than the exact value. Then we use the signed error:

\[
e=\hat{x}-x
\]

- If \(e>0\), the approximation is larger than the exact value.
- If \(e<0\), the approximation is smaller than the exact value.
- If \(e=0\), the two values are equal.

Absolute error only measures magnitude and therefore does not retain information about the direction of deviation.

## 4. Error bounds and enclosing intervals

In many cases, we do not know the exact error, but we can prove a limit:

\[
|x-\hat{x}|\le\varepsilon
\]

where \(\varepsilon\ge0\) is an absolute error bound. Then the exact value lies in the interval:

\[
\hat{x}-\varepsilon\le x\le\hat{x}+\varepsilon
\]

For example, if a measurement yields \(\hat{x}=12.5\) cm with error at most \(0.1\) cm, we write:

\[
12.4\le x\le12.6\quad\text{(cm)}
\]

This interval expresses what we know about the true value. It is more informative than writing \(12.5\) cm without stating precision.

### Bracketing interval for a square root

We have:

\[
1.4142^2=1.99996164<2
\]

and:

\[
1.4143^2=2.00024449>2
\]

Since the squaring function is increasing on non-negative numbers:

\[
1.4142<\sqrt{2}<1.4143
\]

This is a mathematically justified bracketing interval for \(\sqrt2\). From this, if \(1.4142\) is used as an approximation, we know the absolute error is less than \(0.0001\), even though the actual distance is even smaller.

### Precision is not the same as the number of displayed digits

A number displayed with many digits does not automatically mean it is accurate to all of those digits. If the original measured data is only accurate to 0.1 units, printing six decimal places adds no information.

When reporting results, one must clearly state one of the following forms:

- An exact value, such as \(\sqrt2\).
- An approximate value, such as \(1.4142\).
- An approximate value with error, such as \(1.4142\pm0.0001\).
- An interval containing the value, such as \(1.4142<x<1.4143\).

## 5. Asymptotic bounds describe growth rate

Exact values and approximate values usually focus on a specific value. **Asymptotic bounds** describe how a function grows or shrinks as the input becomes very large.

In algorithm analysis, we typically consider a function:

\[
T:\mathbb{N}\to\mathbb{R}_{\ge0}
\]

where \(T(n)\) is the cost, such as operation count, in terms of input size \(n\).

Asymptotic bounds ignore differences that do not change the growth class, such as constant factors and lower-order terms. Common notations include \(O\), \(\Omega\), \(\Theta\), \(o\), and \(\omega\).

In the definitions below, consider functions that are non-negative from a sufficiently large index onward and \(g(n)>0\) from a sufficiently large index onward. This condition ensures that ratio comparisons are meaningful.

### Big O: asymptotic upper bound

For functions that are non-negative from a sufficiently large index onward, we write:

\[
f(n)\in O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\quad\text{for all }n\ge n_0
\]

This says that from a threshold onward, \(f\) grows no faster than \(g\) up to a constant factor.

Big O is an upper bound; it is not necessarily a tight bound. For example, \(n^2\in O(n^3)\) is also true, even though \(n^3\) grows much faster.

### Big Omega: asymptotic lower bound

We write:

\[
f(n)\in\Omega(g(n))
\]

if there exist \(c>0,n_0\) such that:

\[
0\le c\,g(n)\le f(n)
\quad\text{for all }n\ge n_0
\]

This is a lower bound: from a threshold onward, \(f\) is at least as large as \(g\) multiplied by a positive constant.

### Big Theta: asymptotic tight bound

We write:

\[
f(n)\in\Theta(g(n))
\]

if there exist \(c_1,c_2>0,n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{for all }n\ge n_0
\]

This is equivalent to \(f\) belonging to both \(O(g)\) and \(\Omega(g)\). Two functions have the same growth rate up to constant factors.

### Little-o and little-omega

The notation \(o(g(n))\) describes a stricter upper bound:

\[
f(n)\in o(g(n))
\]

if for every \(c>0\), there exists \(n_0\) such that:

\[
0\le f(n)<c\,g(n)\quad(n\ge n_0)
\]

When the functions are positive and the limit exists, this is usually checked via:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Similarly, \(f(n)\in\omega(g(n))\) means \(f\) grows faster than \(g\) in a strict sense; if the limit exists then:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
\]

## 6. Example of proving an asymptotic bound

Consider:

\[
f(n)=3n^2+5n+2,\qquad n\ge1
\]

We prove \(f(n)\in\Theta(n^2)\).

Since \(n\ge1\), we have \(5n\le5n^2\) and \(2\le2n^2\). Therefore:

\[
f(n)=3n^2+5n+2
\le3n^2+5n^2+2n^2=10n^2
\]

On the other hand:

\[
f(n)=3n^2+5n+2\ge3n^2
\]

Thus for all \(n\ge1\):

\[
3n^2\le f(n)\le10n^2
\]

Choosing \(c_1=3,c_2=10,n_0=1\), we conclude:

\[
f(n)\in\Theta(n^2)
\]

This is a proof of an asymptotic bound. It does not tell us the exact value of \(f(n)\) at a specific input; only the original formula can do that.

## 7. Dominant terms and asymptotic approximation

For the polynomial:

\[
f(n)=3n^2+5n+2
\]

the term \(3n^2\) dominates the growth rate when \(n\) is large. We can write:

\[
f(n)\sim3n^2
\]

The symbol \(\sim\) here means the ratio approaches 1:

\[
\lim_{n\to\infty}\frac{f(n)}{3n^2}=1
\]

Indeed:

\[
\frac{3n^2+5n+2}{3n^2}
=1+\frac{5}{3n}+\frac{2}{3n^2}
\longrightarrow1
\]

This is **asymptotic equivalence**, which is stronger than merely saying \(f(n)\in\Theta(n^2)\). It tells us that \(3n^2\) is an increasingly accurate relative approximation as \(n\) approaches infinity.

However, \(f(n)\sim3n^2\) does not mean the two functions are equal for all \(n\). For \(n=100\):

\[
f(100)=30\,502,\qquad3\cdot100^2=30\,000
\]

The two values differ by 502. Asymptotic approximation is meaningful when considering relative trends at large inputs, not as a replacement for exact computation at a finite input.

## 8. Three levels of description on the same example

Still considering the model:

\[
T(n)=3n^2+5n+2
\]

For \(n=100\), we can express it in three ways:

| Description level | Statement | Meaning |
|---|---|---|
| Exact | \(T(100)=30\,502\) | Value according to the formula at input 100 |
| Approximation | \(T(100)\approx30\,000\) | Using the \(3n^2\) term to estimate |
| Asymptotic | \(T(n)\in\Theta(n^2)\) | Growth rate of the function when \(n\) is sufficiently large |

The approximation statement in the table has a discrepancy of 502 operations, corresponding to about \(1.64\%\) relative to the exact value. The asymptotic statement is not intended to measure the error at \(n=100\); it classifies the growth rate as \(n\) grows without bound.

A bound \(O(n^2)\) is also not a close numerical estimate of \(T(100)\). It merely asserts that there exist a constant and a threshold such that the function is bounded above by a multiple of \(n^2\) beyond that threshold.

## 9. Asymptotic bounds are not actual running time

Complexity analysis typically counts operations or memory usage in terms of input size. Actual time, on the other hand, is measured in seconds, milliseconds, or another time unit.

Two algorithms with the same \(\Theta(n\log n)\) complexity can still have very different running times due to:

- Hidden constant factors in the model.
- Memory access and cache costs.
- Characteristics of input data.
- Language, compiler, and implementation.
- Hardware and system load.

Therefore:

- Asymptotic analysis helps predict trends as input size increases.
- Empirical measurement reveals time on a specific environment.
- Exact formulas for operation counts can help compare models if the counting rules are clearly defined.
- Numerical estimates can support forecasting, though they require stated assumptions and error bounds.

One cannot deduce exact real-world running time solely from \(O\), \(\Omega\), or \(\Theta\) notation.

## 10. Choosing the appropriate description

When presenting results, ask yourself what question needs to be answered:

1. **Need the value at a specific input?** Use an exact formula or exact calculation if possible.
2. **Need an approximate value?** State the approximation along with absolute error, relative error, or an enclosing interval.
3. **Need to compare growth rates?** Use asymptotic bounds \(O\), \(\Omega\), \(\Theta\), \(o\), or \(\omega\).
4. **Need to predict time on a real machine?** Use measurements or empirical models, stating the environment and applicability limits.

A good report can combine all three levels. For example, an algorithm report can state the operation-count formula, provide average measurements on a test dataset, and prove a \(\Theta(n\log n)\) bound.

## 11. Common mistakes

- **Using an equals sign for an approximate value:** \(1.4142\ne\sqrt2\); one should use \(\approx\).
- **Writing an approximation without stating the error:** the number of displayed digits does not by itself determine measurement precision.
- **Confusing absolute error with relative error:** absolute error measures the difference in original units; relative error normalizes by the magnitude of the true value.
- **Using relative error when the true value is 0:** the formula dividing by \(|x|\) does not apply at \(x=0\).
- **Confusing \(O(g)\) with \(\Theta(g)\):** \(O(g)\) is only an upper bound; \(\Theta(g)\) requires both upper and lower bounds of the same order.
- **Treating Big O as an approximate value:** \(O(n^2)\) does not give a close numerical estimate at a specific input.
- **Assuming Big O is always a tight bound:** \(n^2\in O(n^3)\) is still true, though not tight.
- **Ignoring the threshold \(n_0\):** the asymptotic definition only requires the inequality to hold from a sufficiently large threshold onward.
- **Ignoring coefficients and lower-order terms in finite calculations:** they can significantly affect medium and small inputs.
- **Deducing running time from asymptotic class alone:** constants, environment, and measurements are also needed to estimate real time.
- **Confusing asymptotic equivalence with equality:** \(f(n)\sim g(n)\) says the ratio approaches 1, not that \(f(n)=g(n)\) for all \(n\).

## 12. Self-check

**Exercise 1.** Between the two expressions \(3/8\) and \(0.375\), which one is exact?

Both are exact and equal because \(3/8=0.375\).

**Exercise 2.** If \(1.4142\) is used to approximate \(\sqrt2\), how is the absolute error calculated?

\[
E_{\mathrm{abs}}=|\sqrt2-1.4142|
\approx0.00001356
\]

**Exercise 3.** Does the statement \(f(n)\in O(n^3)\) prove \(f(n)\in\Theta(n^3)\)?

No. It only gives an upper bound. A lower bound \(\Omega(n^3)\) is also needed to conclude \(\Theta(n^3)\).

**Exercise 4.** Given \(f(n)=4n^2+7n+1\). What is the asymptotic growth rate?

For \(n\ge1\), we have \(4n^2\le f(n)\le12n^2\), so:

\[
f(n)\in\Theta(n^2)
\]

**Exercise 5.** If a measurement reports \(20.0\) ms with error at most \(0.2\) ms, what is the guaranteed interval of values?

\[
19.8\le t\le20.2\quad\text{ms}
\]

**Exercise 6.** Does \(f(n)\sim3n^2\) mean \(f(n)=3n^2\)?

No. It means:

\[
\lim_{n\to\infty}\frac{f(n)}{3n^2}=1
\]

The two functions have a ratio approaching 1, yet may differ at every finite input.

An exact value answers "what is the quantity equal to according to the model?", an approximation answers "how closely can it be represented?", and an asymptotic bound answers "at what rate does the quantity grow when the input is large?". Distinguishing these three questions helps report results honestly, choose the right mathematical tool, and avoid confusing numerical error with algorithm complexity.
