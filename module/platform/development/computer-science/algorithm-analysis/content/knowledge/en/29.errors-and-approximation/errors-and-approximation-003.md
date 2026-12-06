# Additive error versus multiplicative error

*Chapter: Error and Approximation*

When computing with measurements, floating-point numbers, or approximation algorithms, results often do not match the true value exactly. To evaluate the degree of deviation, one must first choose an appropriate measurement method. The two fundamental ways to measure error are **additive error** and **multiplicative error**.

Given the true value \(x\) and an approximate value \(\widehat{x}\):

- Absolute error is \(|\widehat{x}-x|\). It measures the distance in the units of the quantity.
- Relative error is \(|\widehat{x}-x|/|x|\), when \(x\ne0\). It measures the deviation relative to the magnitude of the true value.

An additive guarantee usually has the form:

\[
|\widehat{x}-x|\le\varepsilon,
\]

while a multiplicative guarantee usually has the form:

\[
|\widehat{x}-x|\le\varepsilon |x|,
\]

or equivalently:

\[
(1-\varepsilon)|x|
\le|\widehat{x}|
\le(1+\varepsilon)|x|
\]

when values and signs are handled appropriately. For \(x>0\), we often write compactly:

\[
(1-\varepsilon)x\le\widehat{x}\le(1+\varepsilon)x.
\]

Additive error is suitable when a fixed deviation is meaningful, such as a position error of at most 1 mm. Multiplicative error is suitable when the deviation should be proportional to scale, such as a measurement error of at most 1% whether the quantity is 10 or 10 million. The two metrics behave very differently when values are near 0, when adding many numbers, or when multiplying many factors.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Distinguishing additive and multiplicative error helps state accuracy properly, analyze error propagation, and select suitable numerical algorithms.

## 1. True value, approximate value, and error

Notation:

- \(x\): the true value or reference value treated as exact in the model.
- \(\widehat{x}\): the value returned by the algorithm or measured.
- \(e=\widehat{x}-x\): signed error (deviation).
- \(E_{\mathrm{abs}}=|e|\): absolute error.

Absolute error:

\[
\boxed{E_{\mathrm{abs}}=|\widehat{x}-x|.}
\]

If \(x=100\) and \(\widehat{x}=101\), the absolute error is 1. If \(x=1\,000\,000\) and \(\widehat{x}=1\,000\,001\), the absolute error is still 1.

Both results have the same absolute error, yet their levels of relative precision are very different. In the first example, the deviation is 1% of the true value; in the second example, the deviation is only 0.0001%.

## 2. Additive error (absolute/additive error)

An additive error guarantee has the form:

\[
\boxed{|\widehat{x}-x|\le\varepsilon.}
\]

Here \(\varepsilon\) has the same units as \(x\). For example:

- Position error of at most \(0.5\) mm.
- Temperature error of at most \(0.1^\circ C\).
- Distance error of at most 2 m.
- Error of a function not exceeding \(10^{-6}\) over the stated domain.

The strength of an additive guarantee is that it remains meaningful when \(x=0\). If the true value is 0, we can still require:

\[
|\widehat{x}|\le\varepsilon.
\]

However, a fixed additive error can be too loose for small quantities and too strict for very large quantities. A 1 m error is significant when measuring a 2 m segment, but may be negligible when measuring the distance between two cities.

## 3. Multiplicative error (relative/multiplicative error)

For \(x\ne0\), relative error is defined as:

\[
\boxed{
E_{\mathrm{rel}}=
\frac{|\widehat{x}-x|}{|x|}.
}
\]

A multiplicative error guarantee is usually written as:

\[
E_{\mathrm{rel}}\le\varepsilon,
\]

or:

\[
|\widehat{x}-x|\le\varepsilon |x|.
\]

For \(x>0\), this is equivalent to:

\[
(1-\varepsilon)x\le\widehat{x}\le(1+\varepsilon)x.
\]

For example, a 1% relative error gives:

- True value 100: maximum absolute error 1.
- True value 10,000: maximum absolute error 100.
- True value 0.01: maximum absolute error 0.0001.

Multiplicative error scales automatically. It is suitable for positive quantities that can span multiple orders of magnitude, such as runtime, distance, positive probabilities, function values, or costs.

## 4. Why cannot relative error be used at 0?

If \(x=0\), the expression:

\[
\frac{|\widehat{x}-x|}{|x|}
\]

is undefined because the denominator is 0.

Even when \(x\) is very close to 0, a small absolute deviation can produce a very large relative error. For example:

\[
x=10^{-9},\qquad \widehat{x}=2\cdot10^{-9}.
\]

The absolute error is \(10^{-9}\), yet the relative error is 100%.

Therefore, for quantities that can equal or approach 0, one should consider:

- Using absolute error.
- Using both absolute and relative thresholds.
- Switching to another meaningful quantity or normalization.
- Stating errors separately by value region.

One should not publish a global relative error bound if the input domain allows the true value to be 0 without handling this case.

## 5. Mixed absolute–relative guarantees

Many numerical libraries and APIs use a mixed criterion:

\[
\boxed{
|\widehat{x}-x|
\le \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
}
\]

Where:

- \(\varepsilon_{\mathrm{abs}}\) is the absolute threshold.
- \(\varepsilon_{\mathrm{rel}}\) is the relative threshold.

When \(x\) is near 0, the absolute term protects the comparison from dividing by a very small number. When \(|x|\) is large, the relative term allows the absolute error to grow with scale.

For example, set:

\[
\varepsilon_{\mathrm{abs}}=10^{-8},
\qquad
\varepsilon_{\mathrm{rel}}=10^{-6}.
\]

If \(x=0\), the allowed error is \(10^{-8}\). If \(x=1000\), the allowed error is:

\[
10^{-8}+10^{-6}\cdot1000
=0.00100001.
\]

When verifying numerical results, use the exact criterion required by the problem; do not substitute absolute error for relative error or vice versa.

## 6. Direct comparison by example

Suppose an algorithm returns \(\widehat{x}\) for the true value \(x\):

| True value \(x\) | Approximate value \(\widehat{x}\) | Absolute error | Relative error |
|---:|---:|---:|---:|
| 100 | 101 | 1 | 1% |
| 10,000 | 10,001 | 1 | 0.01% |
| 0.01 | 0.02 | 0.01 | 100% |
| 0 | 0.01 | 0.01 | Undefined |

An additive threshold \(\varepsilon=0.01\) accepts all deviations of magnitude at most 0.01, regardless of the true value's scale. A multiplicative threshold of 1% allows different absolute errors depending on \(|x|\), and cannot be applied directly when \(x=0\).

## 7. Error propagation through addition

Suppose two values are represented approximately:

\[
\widehat{x}=x+\Delta_x,\qquad
\widehat{y}=y+\Delta_y.
\]

When adding:

\[
\widehat{s}=\widehat{x}+\widehat{y}.
\]

True value:

\[
s=x+y.
\]

Deviation:

\[
\widehat{s}-s
=(x+\Delta_x+y+\Delta_y)-(x+y)
=\Delta_x+\Delta_y.
\]

By the triangle inequality:

\[
\boxed{
|\widehat{s}-s|
\le|\Delta_x|+|\Delta_y|.
}
\]

This is the additive error propagation rule: absolute error bounds add up.

For \(n\) numbers:

\[
\widehat{x_i}=x_i+\Delta_i,
\]

we have:

\[
\widehat{S}-S=\sum_{i=1}^{n}\Delta_i
\]

and:

\[
\boxed{
|\widehat{S}-S|
\le\sum_{i=1}^{n}|\Delta_i|.
}
\]

If each number has an absolute error of at most \(\varepsilon\), the simple total bound is \(n\varepsilon\).

## 8. Relative error of a sum

From the absolute bound:

\[
|\widehat{S}-S|
\le\sum_i|\Delta_i|,
\]

with \(S\ne0\), we deduce:

\[
\frac{|\widehat{S}-S|}{|S|}
\le
\frac{\sum_i|\Delta_i|}{|S|}.
\]

If each number has a relative error of at most \(\varepsilon\), meaning:

\[
|\Delta_i|\le\varepsilon|x_i|,
\]

then:

\[
\boxed{
\frac{|\widehat{S}-S|}{|S|}
\le
\varepsilon
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
}
\]

The factor:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

measures the sensitivity of addition to relative noise on the summands. If the summands have the same sign, the denominator equals the sum of magnitudes and the factor is 1. If there is heavy cancellation between positive and negative numbers, the denominator can be very small and the factor very large.

## 9. Catastrophic cancellation and adding numbers of similar magnitude

Consider:

\[
x_1=1\,000\,000.01,\qquad
x_2=-1\,000\,000.
\]

True sum:

\[
S=0.01.
\]

Sum of magnitudes:

\[
|x_1|+|x_2|=2\,000\,000.01.
\]

Sensitivity factor:

\[
\kappa_{\mathrm{sum}}
=\frac{2\,000\,000.01}{0.01}
\approx2\cdot10^8.
\]

A tiny relative noise in each term can produce a very large deviation compared to the small sum after cancellation.

This is the phenomenon of cancellation. The issue does not necessarily lie in the final addition itself; input data or intermediate values already containing errors can be amplified when taking the difference of two nearly equal numbers.

## 10. Error propagation through multiplication

Suppose:

\[
\widehat{x}=x+\Delta_x,\qquad
\widehat{y}=y+\Delta_y.
\]

Approximate product:

\[
\widehat{p}=\widehat{x}\widehat{y}.
\]

Expanding:

\[
\widehat{p}
=(x+\Delta_x)(y+\Delta_y)
=xy+y\Delta_x+x\Delta_y+\Delta_x\Delta_y.
\]

The true product is \(p=xy\). Absolute deviation:

\[
\boxed{
\widehat{p}-p
=y\Delta_x+x\Delta_y+\Delta_x\Delta_y.
}
\]

Therefore:

\[
|\widehat{p}-p|
\le |y||\Delta_x|
+|x||\Delta_y|
+|\Delta_x||\Delta_y|.
\]

Unlike addition, the absolute error of a product depends on the magnitudes of both factors. A small error in \(x\) can be multiplied by \(|y|\), and vice versa.

## 11. Relative error of a product

For \(x,y\ne0\), write the errors in multiplicative form:

\[
\widehat{x}=x(1+\varepsilon_x),
\qquad
\widehat{y}=y(1+\varepsilon_y).
\]

When multiplying:

\[
\widehat{p}
=xy(1+\varepsilon_x)(1+\varepsilon_y).
\]

Since \(p=xy\), the signed relative error is:

\[
\frac{\widehat{p}-p}{p}
=\varepsilon_x+\varepsilon_y
+\varepsilon_x\varepsilon_y.
\]

If:

\[
|\varepsilon_x|\le\varepsilon,\qquad
|\varepsilon_y|\le\varepsilon,
\]

then:

\[
\left|\frac{\widehat{p}-p}{p}\right|
\le2\varepsilon+\varepsilon^2.
\]

When \(\varepsilon\) is small, the quadratic term is smaller than the linear term, so the relative error of the product is approximately the sum of the relative errors of the factors:

\[
E_{\mathrm{rel}}(xy)
\approx E_{\mathrm{rel}}(x)+E_{\mathrm{rel}}(y).
\]

This is why multiplicative error is commonly used to analyze chains of multiplications and quantities spanning many orders of magnitude.

## 12. Product of many factors

Suppose:

\[
\widehat{x_i}=x_i(1+\varepsilon_i)
\]

for all \(x_i\ne0\). Approximate product:

\[
\widehat{P}
=\prod_{i=1}^{n}\widehat{x_i}
=\left(\prod_{i=1}^{n}x_i\right)
\left(\prod_{i=1}^{n}(1+\varepsilon_i)\right).
\]

Therefore, the signed relative error is:

\[
\boxed{
\frac{\widehat{P}-P}{P}
=\prod_{i=1}^{n}(1+\varepsilon_i)-1.
}
\]

If \(|\varepsilon_i|\le\varepsilon\), with \(0\le\varepsilon<1\), a simple bound is:

\[
\left|\frac{\widehat{P}-P}{P}\right|
\le(1+\varepsilon)^n-1
\]

when treating the case where all deviations have the same direction as the worst case under this bound.

When \(\varepsilon\) is small and \(n\varepsilon\) is not too large:

\[
(1+\varepsilon)^n-1
\approx n\varepsilon.
\]

As the number of multiplications increases, multiplicative errors can accumulate as a product of factors. If deviations have different signs, they may partially cancel, but one should not rely on cancellation in a worst-case guarantee.

## 13. Example of multiplicative error accumulation

Suppose each step introduces a relative deviation in the same direction of 1%:

\[
\widehat{x_i}=1.01x_i.
\]

After \(n\) steps, the total factor is:

\[
(1.01)^n.
\]

For \(n=10\):

\[
(1.01)^{10}\approx1.1046.
\]

The total relative error is about 10.46%, not exactly 10%.

For \(n=100\):

\[
(1.01)^{100}\approx2.7048.
\]

The computed value is about 170.48% larger than the true value. This example shows that linearly adding error percentages is only an approximation when errors are small and the total number of steps has not made the product of deviation factors grow too large.

## 14. Adding additive errors and multiplying multiplicative errors

Two basic rules can be remembered:

| Operation | Input error model | Simple propagation rule |
|---|---|---|
| Addition | \(\widehat{x_i}=x_i+\Delta_i\) | Absolute errors add via the sum \(\sum_i|\Delta_i|\) |
| Multiplication | \(\widehat{x_i}=x_i(1+\varepsilon_i)\) | Deviation factors multiply into \(\prod_i(1+\varepsilon_i)\) |

The rules above describe input error propagation. When executed in floating-point arithmetic, addition or multiplication itself can also introduce rounding; the error from each operation must be added.

One should not mechanically apply the phrase "add absolute errors, multiply relative errors" while ignoring signs, operand magnitudes, cancellation, number of operations, and number representation.

## 15. Floating-point error model

In floating-point arithmetic, a basic operation is commonly modeled as:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

where:

- \(\circ\) is a supported addition, subtraction, multiplication, or division operation.
- \(\operatorname{fl}\) is the result after rounding.
- \(u\) is the unit roundoff, depending on the format and rounding rule.

This relative model applies when the exact result lies in the normalized range and there is no overflow or underflow altering the assumption. For results equal to 0 or very close to the subnormal region, a more suitable absolute error model should be used.

In the IEEE 754 format with round-to-nearest, unit roundoff is usually half the relative spacing between 1 and the next larger floating-point number. For example, with binary64:

\[
u=2^{-53}\approx1.11\cdot10^{-16}.
\]

This is the accuracy of a single basic operation under the model, not a guarantee that an entire program has error of only \(u\).

## 16. Error of a chain of floating-point multiplications

Suppose we compute the product of \(n\) factors using \(n-1\) floating-point multiplications, with no overflow/underflow and each multiplication satisfying the model:

\[
\operatorname{fl}(a\cdot b)=ab(1+\delta_i),
\qquad|\delta_i|\le u.
\]

The final result has the form:

\[
\widehat{P}
=P\prod_{i=1}^{n-1}(1+\delta_i),
\]

where \(P=\prod_{i=1}^{n}x_i\) is the exact product of the given machine inputs.

Let:

\[
\gamma_k=\frac{ku}{1-ku},
\qquad ku<1.
\]

We have the standard bound:

\[
\left|\prod_{i=1}^{k}(1+\delta_i)-1\right|
\le\gamma_k.
\]

With \(k=n-1\):

\[
\boxed{
\frac{|\widehat{P}-P|}{|P|}
\le\gamma_{n-1}.
}
\]

When \(nu\ll1\), we have \(\gamma_{n-1}\approx(n-1)u\). This is a worst-case bound; actual error may be smaller, but one should not assume rounding errors are independent or self-canceling without a probabilistic model.

## 17. Error of floating-point summation of many numbers

Consider the sequential sum:

\[
s=x_1+x_2+\cdots+x_n.
\]

Each addition is rounded. In the standard model and assuming no overflow/underflow, a commonly used absolute error bound is:

\[
|\widehat{s}-s|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|.
\]

If \(s\ne0\), dividing both sides by \(|s|\):

\[
\frac{|\widehat{s}-s|}{|s|}
\le\gamma_{n-1}
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

The second factor is precisely the sensitivity factor of addition mentioned earlier. Therefore, the error of a sum can be large when summands strongly cancel, even if each individual addition rounds very little.

If the sum has summands of the same sign, the sensitivity factor is close to 1. If there are both positive and negative numbers with a sum near 0, the factor can be very large.

## 18. Sequential summation and pairwise summation

For summing \(n\) numbers, sequential summation has operation depth \(n-1\). The rounding error bound depends on \(\gamma_{n-1}\).

If the sequence is split into pairs, paired sums are computed in parallel, and sums continue to be added along a balanced tree, the number of levels is only about:

\[
\lceil\log_2 n\rceil.
\]

In a similar rounding model, the error bound of pairwise summation has the form:

\[
|\widehat{s}-s|
\le\gamma_{\lceil\log_2 n\rceil}
\sum_i|x_i|
\]

assuming the corresponding tree implementation and rounding model. This bound is usually better than the sequential bound when \(n\) is large because \(\log n\) is smaller than \(n\).

Pairwise summation also has lower parallel depth. However, the floating-point result can differ from sequential summation due to different parenthesization order. If reproducible results are needed, the tree structure and execution environment must be fixed.

## 19. Example of cancellation in floating-point addition

Consider three values:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

In a floating-point format with finite precision:

- Computing \((a+b)+c\) can give 1 because \(a+b\) cancels to 0 exactly.
- Computing \(a+(b+c)\) can give 0 if \(b+c\) is rounded to \(b\) before adding to \(a\).

This example illustrates that machine addition is not strictly associative. Computation order can affect the result, even though mathematical real addition is associative.

It also shows that error depends not only on the number of operations, but also on the DAG structure and execution order.

## 20. Additive error in approximation algorithms

An approximation algorithm may guarantee:

\[
|\widehat{f(x)}-f(x)|\le\varepsilon.
\]

This is an additive guarantee. For example:

- Distance values estimated with error at most 0.01.
- Numerical solution of an equation having residual or solution error bounded by an absolute threshold.
- Integral value estimated within an additive interval \(\varepsilon\).

Additive guarantees are especially useful when the true value can be near 0, or when the application has a fixed measurement tolerance.

However, for a function with very large values, a fixed \(\varepsilon\) may be an overly strict requirement. When values vary by scale, a relative guarantee may be more appropriate.

## 21. Multiplicative error in approximation algorithms

For non-negative quantities, approximation algorithms often guarantee:

\[
(1-\varepsilon)f(x)
\le\widehat{f(x)}
\le(1+\varepsilon)f(x).
\]

This is a two-sided multiplicative guarantee. Some minimization problems use:

\[
f(x)\le\widehat{f(x)}
\le(1+\varepsilon)f(x),
\]

meaning the returned solution is feasible and costs no more than \((1+\varepsilon)\) times the optimum.

This is a form of approximation ratio. It must be distinguished from numerical rounding error:

- Approximation ratio compares the algorithm's solution quality with the problem's optimum.
- Relative numerical error compares a computed approximate value with the exact mathematical value.

An algorithm can have a good approximation ratio while still computing internal quantities using approximate arithmetic; conversely, exact arithmetic computation does not guarantee that an algorithm solves the optimization problem.

## 22. Choosing the error type by problem

| Situation | Usually appropriate metric | Reason |
|---|---|---|
| Coordinates with mm tolerance | Additive error | Fixed units and tolerance |
| Positive quantities over many orders of magnitude | Multiplicative error | Deviation ratio matters more than absolute distance |
| Result can be 0 | Additive or mixed error | Relative error is undefined at 0 |
| Summation with cancellation | Absolute error and condition number | Relative error can be amplified |
| Product of many positive factors | Multiplicative error | Relative deviations accumulate via product of factors |
| Approximate distances in graphs | Additive or multiplicative guarantee as required | Depends on whether fixed or proportional deviation is accepted |
| Optimization with positive objective values | Approximation ratio | Compares solution cost with the optimum |
| Comparing two numbers near 0 in code | Mixed absolute-relative tolerance | Avoids dividing by very small values |

The metric must originate from the application requirements and algorithm contract, not merely from formula convenience.

## 23. Error, stability, and problem conditioning

Three concepts need to be distinguished:

- **Error:** the difference between the computed result and the exact result.
- **Conditioning:** the sensitivity of the mathematical problem to input noise.
- **Stability:** how well the numerical algorithm controls errors generated during computation.

A problem can be sensitive (ill-conditioned): a tiny change in input causes a large change in the exact output. In that case, a stable algorithm can still yield a result with large relative error because the input data was already noisy and the problem amplifies that noise.

Conversely, a well-conditioned problem can still have its error increased by an unstable algorithm due to how it computes.

For example, the sum:

\[
f(x_1,\ldots,x_n)=\sum_i x_i
\]

has relative condition number:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

If the sum is near 0 due to cancellation, this factor is large. That describes the sensitivity of the summation problem; it does not by itself prove whether a particular summation algorithm is stable or unstable.

## 24. Additive and multiplicative error through a transformed function

Suppose we need to compute \(y=f(x)\), where the input has small noise \(\Delta x\). For a differentiable function and sufficiently small \(\Delta x\):

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x.
\]

First-order absolute error:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|.
\]

If \(x\ne0\) and \(f(x)\ne0\), first-order relative error:

\[
\frac{|\Delta y|}{|f(x)|}
\approx
\left|\frac{x f'(x)}{f(x)}\right|
\frac{|\Delta x|}{|x|}.
\]

The quantity:

\[
\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|
\]

is called the local relative condition number in the single-variable case when the above conditions hold.

If \(\kappa_f(x)\) is large, a small relative error in the input can produce a large relative error in the output. If \(f(x)=0\), this relative formula cannot be used; one must analyze using absolute error or another benchmark.

## 25. Logarithms turn multiplicative error into additive error

For positive quantities, multiplication can be analyzed via logarithms:

\[
\log(xy)=\log x+\log y.
\]

If:

\[
\widehat{x}=x(1+\varepsilon_x),
\]

then:

\[
\log\widehat{x}-\log x
=\log(1+\varepsilon_x).
\]

When \(|\varepsilon_x|\) is small:

\[
\log(1+\varepsilon_x)\approx\varepsilon_x.
\]

Therefore, small relative error in a positive value domain corresponds closely to additive error in the log domain. This is useful when:

- Data spans many orders of magnitude.
- Computing products of many factors.
- Modeling proportional growth.
- Comparing very small multiplicative factors or probabilities.

However, logarithms do not apply directly to negative or zero values; signs and domains must be handled separately.

## 26. One-sided error and interval guarantees

Not every problem only requires symmetric error magnitude. There are cases where one only cares that the algorithm does not underestimate or does not exceed a threshold.

For example:

- A distance lower bound must be no greater than the true distance.
- A cost upper bound must be no less than the true cost.
- A minimization solution must have cost at most \((1+\varepsilon)\) times the optimum.

An interval guarantee has the form:

\[
L\le x\le U.
\]

If the algorithm returns the midpoint:

\[
\widehat{x}=(L+U)/2,
\]

then the absolute error does not exceed:

\[
\frac{U-L}{2}.
\]

If \(L>0\), one can convert to a relative bound by comparing the interval width with the scale of \(L\) or \(U\), but the denominator used in the definition must be explicitly stated.

## 27. How to check error in code

When checking an approximate result:

1. Generate or obtain a sufficiently accurate reference value.
2. Compute the signed deviation \(\widehat{x}-x\).
3. Compute the absolute error.
4. If \(x\ne0\), compute the relative error.
5. If \(x\) is near 0, use an absolute threshold or a mixed criterion.
6. Check sign and one-sided conditions if required by the problem.
7. Test across multiple value scales, not just one dataset.
8. Test cancellation cases and very small values.

A common comparison:

\[
|\widehat{x}-x|
\le \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
\]

In code, pay attention to the data type used in the error calculation. If subtracting two very large numbers or computing norms in the same insufficient precision format, the check step itself can overflow or round.

## 28. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Calling absolute error a percentage | Absolute error has units, not a ratio | Use the proper definition and units |
| Dividing by a true value of 0 to compute relative error | The expression is undefined | Use additive error or a mixed criterion |
| Treating additive error 1 as the same at all scales | Relative impact changes | Report both absolute and relative error when appropriate |
| Adding error percentages over many multiplications without checking the product | Multiplicative errors actually form a product of factors | Use \(\prod_i(1+\varepsilon_i)-1\) |
| Adding relative errors of summands while ignoring cancellation | The sum may be near 0 | Use \(\kappa_{\mathrm{sum}}\) |
| Assuming rounding errors cancel out | Worst-case errors may align in the same direction | Use deterministic bounds or state a probabilistic model |
| Confusing condition number with stability | One property belongs to the problem, one to the algorithm | Analyze conditioning and backward/forward error separately |
| Confusing approximation ratio with numerical relative error | One compares a solution with the optimum, the other compares an approximate number with the exact value | Clearly state what is being compared |
| Using a relative-only threshold near 0 | The absolute threshold shrinks toward 0 | Use mixed tolerance or separate value regions |
| Ignoring overflow/underflow in the floating-point model | The standard relative model may no longer hold | Check representable range and use an appropriate model |

## 29. Procedure for choosing and analyzing error metrics

When designing or evaluating an approximate algorithm:

1. **Identify the reference value.** Is the true value a mathematical solution, an optimal solution, or a high-precision result?
2. **Identify the value domain.** Can the result be 0, near 0, negative, or span many orders of magnitude?
3. **Choose the metric.** Absolute error, relative error, mixed, one-sided, or interval?
4. **State units and thresholds.** \(\varepsilon_{\mathrm{abs}}\) shares the units of the result; \(\varepsilon_{\mathrm{rel}}\) is unitless.
5. **Analyze operations.** Addition accumulates absolute errors; multiplication multiplies deviation factors.
6. **Check conditioning.** Verify whether the problem amplifies input noise.
7. **Analyze rounding.** Use unit roundoff and \(\gamma_n\) bounds when the floating-point model applies.
8. **Examine computation structure.** Summation order, reduction trees, and step counts can affect error.
9. **Compute output bounds.** Distinguish numerical error guarantees from approximation ratios.
10. **Check boundary cases.** Include 0, very small/large values, cancellation, overflow, and underflow.
11. **Measure empirically.** Report maximum error, quantiles, or distribution over the input set.
12. **State assumptions.** Specify number format, rounding rule, input domain, and guarantee type.

## 30. Self-check exercises

### Exercise 1

The true value is 200, and the approximate result is 202. What are the absolute and relative errors?

**Answer:** The absolute error is 2; the relative error is \(2/200=1\%\).

### Exercise 2

An algorithm guarantees \(|\widehat{x}-x|\le0.01\). Is this an additive or multiplicative guarantee?

**Answer:** An additive (absolute) error guarantee, because the threshold 0.01 does not depend on \(|x|\).

### Exercise 3

If two factors have signed relative errors \(\varepsilon_x=0.01\) and \(\varepsilon_y=0.02\), what is the relative error of the product under the exact model?

**Answer:**

\[
(1.01)(1.02)-1=0.0302=3.02\%.
\]

### Exercise 4

Why can the sum \(10^8+(-10^8+1)\) be sensitive to input errors?

**Answer:** Two large summands nearly cancel, yielding a small sum. The factor \(\sum|x_i|/|\sum x_i|\) is large, so small relative noise in each term can become a large relative error in the sum.

### Exercise 5

For a chain of \(k\) floating-point multiplications with unit roundoff \(u\) and \(ku<1\), what is the standard bound commonly used for relative error?

**Answer:**

\[
\gamma_k=\frac{ku}{1-ku}.
\]

### Exercise 6

When the true value is 0, should one use relative error or absolute error?

**Answer:** Relative error is undefined. Use absolute error or a mixed criterion.

### Exercise 7

Is an approximation ratio of \((1+\varepsilon)\) synonymous with relative numerical error?

**Answer:** No. The approximation ratio compares solution quality with the optimum; relative numerical error compares a computed approximate value with the exact mathematical value.

## 31. Conclusion

Additive error measures deviation in absolute units:

\[
|\widehat{x}-x|\le\varepsilon,
\]

while multiplicative error measures proportional deviation:

\[
|\widehat{x}-x|\le\varepsilon|x|.
\]

Additive error remains meaningful when the true value is 0; multiplicative error is appropriate when accuracy should scale proportionally, though it is undefined at 0. Under addition, absolute error bounds add; under multiplication, relative deviation factors multiply. Cancellation can amplify the relative error of a sum, while chains of multiplications can cause relative error to accumulate.

In floating-point arithmetic, unit roundoff and \(\gamma_n\) bounds help quantify rounding error, but assumptions regarding overflow, underflow, and result magnitude must be checked. One must also distinguish numerical error, problem sensitivity, and optimization approximation ratios. By choosing the right metric, propagation model, and domain of applicability, we can state accurate guarantees and fairly evaluate algorithm quality.
