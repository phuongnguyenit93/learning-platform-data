# Using limit ratios to determine growth relationships

In algorithm analysis, we often need to compare two cost functions to know which one grows faster as input size increases. For instance, one algorithm takes \(n\log n\) time, and another takes \(n^{1.2}\) time. For small inputs, implementation constants can make measured results differ from predictions; when \(n\) is sufficiently large, growth relationships tell us the trend of the two functions.

A direct tool for comparison is the **limit ratio**. Instead of looking at each function in isolation, we examine the ratio \(f(n)/g(n)\) as \(n\) approaches infinity. The limit of the ratio tells us whether the two functions have the same order, one function is strictly smaller, or one function is strictly larger asymptotically. When computing the limit directly is difficult, we can use limit rules, L'Hôpital's rule, or the ratio of consecutive terms.

This lesson belongs to the **Growth Rates** chapter of the course analyzing correctness, time, and memory of algorithms. The content places comparing cost functions in the context of evaluating algorithms by input scale. After this lesson, the learner will be able to:

- Use the limit of \(f(n)/g(n)\) to compare the growth rates of two non-negative functions.
- Deduce \(o\), \(O\), \(\Omega\), and \(\Theta\) relationships from limit ratios.
- Apply limit rules and L'Hôpital's rule under appropriate conditions.
- Compare polynomials, logarithms, exponentials, and factorials using limits or logarithmic transformations.
- Use the ratio of consecutive terms to study certain growing sequences.
- Recognize cases where the limit ratio equals 1 or does not exist and avoid over-concluding.

## 1. Comparing two cost functions by ratio

Suppose \(f(n)\) and \(g(n)\) are two non-negative functions and \(g(n)>0\) when \(n\) is sufficiently large. Consider:

\[
R(n)=\frac{f(n)}{g(n)}
\]

If the limit of \(R(n)\) exists in the extended real numbers, we have three main cases:

| Limit ratio | Growth relationship | Meaning |
|---|---|---|
| \(\lim_{n\to\infty}R(n)=0\) | \(f(n)=o(g(n))\) | \(f\) grows strictly slower than \(g\) |
| \(\lim_{n\to\infty}R(n)=c\), \(0<c<\infty\) | \(f(n)=\Theta(g(n))\) | Both functions have the same growth order |
| \(\lim_{n\to\infty}R(n)=+\infty\) | \(f(n)=\omega(g(n))\) | \(f\) grows strictly faster than \(g\) |

In the first case, because the ratio approaches 0, for every constant \(\varepsilon>0\), from a sufficiently large threshold onward we have \(f(n)\leq\varepsilon g(n)\). Hence \(f=O(g)\), and the stronger relation is \(f=o(g)\).

In the second case, the ratio approaches a positive constant. Choosing two positive constants \(c_1,c_2\) on either side of the limit, we have:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

when \(n\) is sufficiently large. This is precisely the definition of \(f=\Theta(g)\).

In the third case, the ratio \(f(n)/g(n)\) grows without bound. Then \(g(n)/f(n)\to0\), so \(g=o(f)\), or equivalently \(f=\omega(g)\).

The above conclusions assume the cost functions are non-negative and the denominator is positive from some threshold onward. This condition fits operation counts, time, and memory. If a function can change sign or the denominator equals 0 infinitely often, one must examine the domain and definition of asymptotic relations more carefully.

## 2. Connection to O, Ω, Θ and o, ω

Asymptotic notations can be understood through ratios:

- \(f=O(g)\) if the ratio \(f/g\) is upper-bounded by a constant from a sufficiently large threshold onward.
- \(f=\Omega(g)\) if the ratio \(f/g\) is lower-bounded by a positive constant from a sufficiently large threshold onward.
- \(f=\Theta(g)\) if both the upper and lower bounds above hold simultaneously.
- \(f=o(g)\) if \(f/g\to0\).
- \(f=\omega(g)\) if \(f/g\to+\infty\), for the non-negative functions under consideration.

Therefore:

\[
f=o(g)\Rightarrow f=O(g)
\]

\[
f=\omega(g)\Rightarrow f=\Omega(g)
\]

\[
f=\Theta(g)\iff f=O(g)\ \text{and}\ f=\Omega(g)
\]

A finite positive limit ratio is a convenient way to prove \(\Theta\), though not the only way. If the limit does not exist, one can still prove upper and lower bounds using direct inequalities.

### Example: two polynomials of the same degree

Consider:

\[
f(n)=3n^2+5n+7,\qquad
g(n)=n^2-2
\]

For sufficiently large \(n\), \(g(n)>0\). Dividing both numerator and denominator by \(n^2\):

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=\lim_{n\to\infty}
\frac{3+5/n+7/n^2}{1-2/n^2}
=3
\]

The limit equals 3, which is a finite positive constant. Therefore:

\[
3n^2+5n+7=\Theta(n^2-2)=\Theta(n^2)
\]

The coefficient 3 and lower-order terms do not change the growth order.

## 3. Comparing polynomials by highest-degree coefficient

For two polynomials:

\[
f(n)=a_dn^d+\cdots+a_1n+a_0
\]

\[
g(n)=b_kn^k+\cdots+b_1n+b_0
\]

assume \(a_d,b_k>0\). As \(n\to\infty\), lower-order terms become negligible compared to the highest-degree term.

- If \(d=k\), the limit ratio is \(a_d/b_k\), so \(f=\Theta(g)\).
- If \(d<k\), the limit ratio equals 0, so \(f=o(g)\).
- If \(d>k\), the limit ratio is \(+\infty\), so \(f=\omega(g)\).

Example:

\[
\frac{5n^3+2n}{7n^4+4}
=\frac{5/n+2/n^3}{7+4/n^4}
\longrightarrow0
\]

Thus \(5n^3+2n=o(7n^4+4)\). Conversely:

\[
\frac{7n^4+4}{5n^3+2n}\longrightarrow+\infty
\]

For polynomials, comparing the highest degree is usually faster than expanding the full limit. However, this method applies directly only when the expressions are truly polynomials and the leading coefficients do not vanish.

## 4. Comparing logarithms and powers

Logarithmic functions grow slower than any positive power of \(n\). For \(a>0\) and fixed \(p\):

\[
\lim_{n\to\infty}\frac{(\log n)^a}{n^p}=0
\]

This can be seen by setting \(x=\ln n\), so \(n^p=e^{px}\), and the ratio becomes a constant times \(x^a/e^{px}\). The exponential function in the denominator grows faster than the power in the numerator.

Example:

\[
\lim_{n\to\infty}\frac{n\log n}{n^{3/2}}
=\lim_{n\to\infty}\frac{\log n}{\sqrt n}=0
\]

Therefore:

\[
n\log n=o(n^{3/2})
\]

A calculation using L'Hôpital's rule is presented in a later section. This result explains why an \(O(n\log n)\) algorithm has a lower asymptotic growth rate than an \(O(n^{3/2})\) algorithm, even though on small data empirical constants can still affect the time ordering.

## 5. Comparing exponentials and polynomials

For \(a>1\) and fixed \(k\):

\[
\lim_{n\to\infty}\frac{n^k}{a^n}=0
\]

To see this clearly, examine the logarithm of the ratio:

\[
\ln\left(\frac{n^k}{a^n}\right)
=k\ln n-n\ln a
\]

Because \(\ln a>0\) and \(n\) grows faster than \(\ln n\), the expression approaches \(-\infty\). Therefore the original ratio approaches 0. It follows that:

\[
n^k=o(a^n)
\]

For example, \(n^{10}=o(2^n)\). Even though \(n^{10}\) has a fairly large polynomial exponent, the exponential function eventually surpasses it.

Similarly, for \(0<a<b\):

\[
\frac{a^n}{b^n}=\left(\frac{a}{b}\right)^n\longrightarrow0
\]

Thus \(a^n=o(b^n)\). The base of the exponential function has a decisive effect on growth rate when the base is greater than 1.

## 6. Comparing factorial with exponential and polynomial

The factorial \(n!\) grows faster than every exponential function \(a^n\) with fixed base \(a>1\). Using Stirling's approximation:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

We have:

\[
\frac{n!}{a^n}
\sim\sqrt{2\pi n}
\left(\frac{n}{ae}\right)^n
\]

When \(n>ae\) sufficiently far, the base \(n/(ae)\) is greater than 1 and continues to grow. Therefore:

\[
\lim_{n\to\infty}\frac{n!}{a^n}=+\infty
\]

It follows that \(a^n=o(n!)\). Because every polynomial is smaller than an exponential with a sufficiently large fixed base as \(n\) approaches infinity, factorial also grows faster than every polynomial.

Another perspective is to examine the ratio of two consecutive terms of the sequence \(c_n=n!/a^n\):

\[
\frac{c_{n+1}}{c_n}
=\frac{(n+1)!/a^{n+1}}{n!/a^n}
=\frac{n+1}{a}
\]

This ratio approaches \(+\infty\). From a sufficiently large index onward, it is greater than a constant \(q>1\), so \(c_n\) grows at least exponentially from that index onward and approaches infinity.

## 7. L'Hôpital's rule for computing limit ratios

When \(f(n)/g(n)\) has a form that is difficult to evaluate directly, we can treat the two expressions as continuous functions \(f(x)\), \(g(x)\) and use L'Hôpital's rule if the conditions are satisfied.

The rule is commonly used for two indeterminate forms:

- \(f(x)\to0\) and \(g(x)\to0\), i.e., the \(0/0\) form.
- \(|f(x)|\to\infty\) and \(|g(x)|\to\infty\), i.e., the \(\infty/\infty\) form.

If \(f,g\) are differentiable in a suitable neighborhood, \(g'(x)\neq0\) there, and the limit:

\[
\lim_{x\to\infty}\frac{f'(x)}{g'(x)}=L
\]

exists (finite or infinite), then under the conditions of L'Hôpital's rule:

\[
\lim_{x\to\infty}\frac{f(x)}{g(x)}=L
\]

This is a calculus rule for differentiable continuous functions. When analyzing a sequence in integer \(n\), one can examine an extended function in real variable \(x\) if the expressions have a suitable extension. One must not directly differentiate a discrete sequence without first defining the corresponding function.

### 7.1. Example: comparing \(\ln n\) and \(n^\alpha\)

For \(\alpha>0\), consider:

\[
L=\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
\]

This is an \(\infty/\infty\) form. Differentiating numerator and denominator:

\[
L=\lim_{x\to\infty}
\frac{1/x}{\alpha x^{\alpha-1}}
=\lim_{x\to\infty}\frac{1}{\alpha x^\alpha}=0
\]

Therefore \(\ln n=o(n^\alpha)\). The result holds for every \(\alpha>0\), even if \(\alpha\) is very small.

### 7.2. Example: comparing \(n\ln n\) and \(n^{1+\alpha}\)

For \(\alpha>0\):

\[
\lim_{x\to\infty}\frac{x\ln x}{x^{1+\alpha}}
=\lim_{x\to\infty}\frac{\ln x}{x^\alpha}=0
\]

By the result above:

\[
n\ln n=o(n^{1+\alpha})
\]

Thus, any fixed exponent greater than 1 eventually surpasses \(n\ln n\), even if the exponent difference is small.

### 7.3. L'Hôpital's rule may need to be applied multiple times

Consider:

\[
\lim_{x\to\infty}\frac{x^2}{e^x}
\]

This is an \(\infty/\infty\) form. First time:

\[
\lim_{x\to\infty}\frac{2x}{e^x}
\]

Still an \(\infty/\infty\) form. Applying a second time:

\[
\lim_{x\to\infty}\frac{2}{e^x}=0
\]

It follows that \(x^2=o(e^x)\). The rule can be repeated if the conditions continue to be satisfied.

### 7.4. What L'Hôpital's rule does not allow

- Do not apply it directly to forms other than \(0/0\) or \(\infty/\infty\) without valid transformation.
- Do not infer the limit of \(f/g\) merely from a few derivative values at isolated points.
- Do not ignore the differentiability condition and the requirement that the denominator's derivative be nonzero in the neighborhood under consideration.
- Do not use this rule to deduce relationships between discrete sequences without first establishing a suitable extended function.
- If the limit of the ratio of derivatives does not exist, that does not automatically prove the original limit also does not exist.

## 8. Using the ratio of consecutive terms

For a positive sequence \(a_n\), sometimes computing \(\lim a_n\) directly is harder than examining:

\[
r_n=\frac{a_{n+1}}{a_n}
\]

If the limit \(r=\lim r_n\) exists:

- If \(0\leq r<1\), then \(a_n\to0\).
- If \(r>1\), then \(a_n\to+\infty\).
- If \(r=1\), this test gives no general conclusion.

Reason in the case \(r<1\): choose \(q\) such that \(r<q<1\). From a sufficiently large index onward, \(a_{n+1}\leq q a_n\). Iterating the inequality shows that the sequence is upper-bounded by a decreasing geometric progression and approaches 0.

In the case \(r>1\), choose \(q\) such that \(1<q<r\). From a sufficiently large index onward, \(a_{n+1}\geq q a_n\), so the sequence grows at least geometrically and approaches infinity.

### 8.1. Comparing two sequences using consecutive ratios

To compare two positive sequences \(a_n\) and \(b_n\), set \(c_n=a_n/b_n\). We have:

\[
\frac{c_{n+1}}{c_n}
=\frac{a_{n+1}/a_n}{b_{n+1}/b_n}
\]

If the limit of the right-hand side is \(r<1\), then \(c_n\to0\), implying \(a_n=o(b_n)\). If the limit is greater than 1, then \(c_n\to+\infty\), implying \(b_n=o(a_n)\). If the limit equals 1, no conclusion can be drawn yet.

For example, set \(a_n=n!\), \(b_n=3^n\). Then:

\[
\frac{a_{n+1}/b_{n+1}}{a_n/b_n}
=\frac{n+1}{3}\longrightarrow+\infty
\]

Therefore \(n!/3^n\to+\infty\), or \(3^n=o(n!)\).

### 8.2. A ratio equal to 1 is insufficient

Consider three positive sequences:

\[
a_n=n,\qquad b_n=n^2,\qquad c_n=2^n
\]

We have:

\[
\frac{a_{n+1}}{a_n}\to1,\qquad
\frac{b_{n+1}}{b_n}\to1
\]

yet both \(a_n\) and \(b_n\) grow to infinity, while \(a_n/b_n=1/n\to0\). Another sequence such as \(d_n=n^3\) also has its consecutive ratio approaching 1, yet grows faster than \(n^2\). Therefore, a consecutive-term limit ratio equal to 1 cannot distinguish these growth rates.

The rule of consecutive-term ratios is often called the ratio test in sequence or series problems. When examining an infinite series \(\sum a_n\), the ratio convergence criterion draws a specific conclusion about the series; do not confuse a series convergence conclusion with a conclusion comparing two cost functions.

## 9. When the limit ratio does not exist

If \(\lim f(n)/g(n)\) does not exist, it does not mean the two functions cannot be compared. The ratio may oscillate yet remain bounded above or below.

Example:

\[
f(n)=n(2+\sin n),\qquad g(n)=n
\]

We have:

\[
\frac{f(n)}{g(n)}=2+\sin n
\]

The ratio has no limit due to oscillation, yet always lies in the interval \([1,3]\). Therefore:

\[
n\leq f(n)\leq3n
\]

and \(f(n)=\Theta(n)\).

One can use limit superior and limit inferior:

- If \(\limsup f(n)/g(n)<\infty\), then \(f=O(g)\), under the conditions of non-negativity and \(g>0\) from some threshold onward.
- If \(\liminf f(n)/g(n)>0\), then \(f=\Omega(g)\).
- If both conditions hold simultaneously, then \(f=\Theta(g)\).

If the ratio is not bounded above, that alone is not enough to conclude \(f=\omega(g)\): the ratio could be very large at times yet also close to 0 at other times. To conclude \(f/g\to+\infty\), the ratio must exceed every positive constant from some threshold onward.

## 10. Comparison table of some growth rates

The following limits are often useful in algorithm analysis:

| Two functions to compare | Limit ratio | Conclusion |
|---|---|---|
| \(\log n\) and \(n^\alpha\), \(\alpha>0\) | \(\log n/n^\alpha\to0\) | \(\log n=o(n^\alpha)\) |
| \(n^a\) and \(n^b\), \(0<a<b\) | \(n^a/n^b\to0\) | \(n^a=o(n^b)\) |
| \(n^k\) and \(c^n\), \(c>1\) | \(n^k/c^n\to0\) | \(n^k=o(c^n)\) |
| \(a^n\) and \(b^n\), \(1<a<b\) | \((a/b)^n\to0\) | \(a^n=o(b^n)\) |
| \(c^n\) and \(n!\), \(c>1\) | \(c^n/n!\to0\) | \(c^n=o(n!)\) |
| \(n^k\) and \(n^k+n^{k-1}\) | Ratio \(\to1\) | Same order \(\Theta(n^k)\) |

All conclusions are considered as \(n\to\infty\) with exponent constants held fixed. If an exponent is also an input parameter, one must analyze with multiple parameters instead of using a single-variable table mechanically.

## 11. Connection to algorithm evaluation

The limit ratio is a mathematical tool for comparing cost functions after an algorithm model has been constructed. It does not replace counting operations, defining the input, or choosing the machine model.

For example, if two algorithms have running times:

\[
T_A(n)=4n\log n+20n,\qquad
T_B(n)=n^{1.2}+3n
\]

we examine:

\[
\frac{T_A(n)}{T_B(n)}
\]

Lower-order terms can be dropped when taking the limit. Since \(n\log n=o(n^{1.2})\), the ratio approaches 0. Therefore, \(T_A=o(T_B)\): under the asymptotic model, algorithm A grows slower than B when \(n\) is sufficiently large.

However, the asymptotic conclusion does not specify the exact crossover threshold. With implementation constants, hardware, and practical input sizes, algorithm B may still run faster over a finite size range. Empirical measurement helps evaluate that size region; the limit ratio explains the trend as size continues to grow.

When running time has multiple parameters, the ratio must be examined over a specified domain and growth regime. For example, \(T(n,m)/G(n,m)\) may approach 0 when \(m=\Theta(n)\), yet not yield the same conclusion if \(m\) is fixed or much larger than \(n\). One must not use a single path to infinity to assert a uniform bound over all pairs \((n,m)\).

## 12. Common mistakes

- **Seeing the ratio approach some number and concluding the two functions are equal.** A finite positive limit only proves the same \(\Theta\) order, not that the two functions are equal.
- **Confusing \(O\) with \(\Theta\).** An upper bound does not automatically provide a lower bound.
- **Treating a limit of 1 as meaning the two functions are equivalent in every sense.** It gives the same asymptotic order under appropriate conditions, but does not mean their values are equal or their difference is bounded by an additive constant.
- **Concluding from the first few values.** Asymptotic relations describe behavior when \(n\) is sufficiently large, not the ordering at every small size.
- **Using L'Hôpital's rule for unsuitable forms.** One must check the indeterminate form and differentiability conditions before applying it.
- **Confusing the derivative of a function with the difference of a sequence.** For discrete sequences, one must argue term-by-term or construct an extended function.
- **Drawing conclusions from a consecutive ratio equal to 1.** This case does not tell whether the sequence goes to 0, a constant, or infinity.
- **Confusing the ratio test for series with comparing growth rates of functions.** The two questions are related, yet conclusions must be stated for the right object.
- **Ignoring the parameter domain.** For multivariable functions, bounds must hold over the stated growth regime.
- **Ignoring large-number arithmetic cost.** An operation on long integers may not be constant time in a bit model.

## 13. Procedure for using limit ratios

When comparing two cost functions, proceed as follows:

1. Identify a domain of \(n\) sufficiently large for both functions to be defined and the denominator to be positive.
2. Write the ratio \(R(n)=f(n)/g(n)\).
3. Divide by the highest power, take logarithms, or perform algebraic manipulation to simplify the expression.
4. If a \(0/0\) or \(\infty/\infty\) form appears, verify the conditions before using L'Hôpital's rule.
5. If dealing with product sequences or factorials, consider the ratio of two consecutive terms.
6. Interpret a limit of 0, a positive constant, infinity, or the non-existence case using the proper asymptotic notation.
7. If the limit does not exist, check upper bounds, lower bounds, limit superior, and limit inferior directly.
8. State clearly which case and which growth regime of the parameters this comparison applies to.

## 14. Practice exercises

**Exercise 1.** Use the limit ratio to compare \(f(n)=7n^3+2n\) and \(g(n)=4n^3-5n^2+1\).

**Suggested answer:** Divide both numerator and denominator of \(f/g\) by \(n^3\):

\[
\lim_{n\to\infty}\frac{7+2/n^2}{4-5/n+1/n^3}
=\frac74
\]

The limit is finite and positive, so \(f(n)=\Theta(g(n))=\Theta(n^3)\).

**Exercise 2.** For \(\alpha>0\), determine the relationship between \(\ln n\) and \(n^\alpha\).

**Suggested answer:** Use L'Hôpital's rule on the real-valued function:

\[
\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
=\lim_{x\to\infty}\frac{1/x}{\alpha x^{\alpha-1}}
=\lim_{x\to\infty}\frac{1}{\alpha x^\alpha}=0
\]

Therefore \(\ln n=o(n^\alpha)\).

**Exercise 3.** Consider \(a_n=n!/5^n\). Use the ratio of two consecutive terms to prove \(a_n\to+\infty\).

**Suggested answer:**

\[
\frac{a_{n+1}}{a_n}=\frac{n+1}{5}\to+\infty
\]

From a sufficiently large index onward, the ratio is greater than 2. Therefore each subsequent term is at least twice the previous term, so the sequence approaches infinity.

**Exercise 4.** Given \(f(n)=n(2+\sin n)\) and \(g(n)=n\). The ratio \(f/g\) has no limit. Prove \(f=\Theta(g)\).

**Suggested answer:** Since \(-1\leq\sin n\leq1\), we have \(1\leq2+\sin n\leq3\). Multiplying by \(n>0\) gives \(n\leq f(n)\leq3n\). Therefore \(f(n)=\Theta(n)=\Theta(g(n))\), even though the limit ratio does not exist.

## Conclusion

The limit ratio \(f(n)/g(n)\) is a direct way to determine growth relationships: a limit of 0 gives the \(o\) relation, a finite positive limit gives the \(\Theta\) relation, and an infinite limit gives the \(\omega\) relation, when domain and sign conditions are satisfied. L'Hôpital's rule helps evaluate limits of indeterminate forms of differentiable functions; the consecutive-term ratio is useful for product sequences and factorials. When the limit does not exist or equals 1 in the consecutive-term test, one still needs to fall back on inequalities and asymptotic definitions. When applied to the proper domain and cost model, this tool provides a clear mathematical basis for comparing algorithms.
