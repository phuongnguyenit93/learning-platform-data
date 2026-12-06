# Approximating factorials with Stirling's formula

Factorials appear when counting arrangements, analyzing permutations, computing probabilities, and estimating the number of states of a problem. The value \(n!\) grows very rapidly, so directly expanding the product \(1\cdot2\cdots n\) soon becomes inconvenient. **Stirling's formula** gives a very accurate approximation of the factorial when \(n\) is large, while also giving us a clearer understanding of its growth rate.

In mathematical foundations for computer science, this formula is especially useful when analyzing brute-force algorithms, permutation counts, binomial coefficients, discrete probabilities, and expressions involving factorials. We will learn its main form, its logarithmic form, how to interpret error, and caveats when using the approximation in calculations.

## 1. Review of factorials

For a non-negative integer \(n\), the **factorial** of \(n\), denoted \(n!\), is defined as:

\[
n!=1\cdot2\cdot3\cdots n\qquad(n\ge1),
\]

and by convention:

\[
0!=1.
\]

Factorials can also be defined recursively:

\[
n!=n\cdot(n-1)!,\qquad n\ge1.
\]

Some initial values:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 10 | 3.628.800 |

Factorials grow rapidly because when moving from \(n!\) to \((n+1)!\), we multiply by an additional factor of \(n+1\):

\[
(n+1)!=(n+1)n!.
\]

For large \(n\), the value can far exceed the range of fixed-size integer types.

## 2. Stirling's formula

For positive integer \(n\) as \(n\) approaches infinity, the basic Stirling's formula is:

\[
\boxed{n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n}
\]

In which:

- \(e\approx2.718281828\) is the base of the natural logarithm.
- \(\pi\approx3.141592654\).
- \(\sqrt{2\pi n}\) is the square-root factor.
- \((n/e)^n\) is the main growth component.

The symbol \(\sim\) means the two sides are asymptotically equivalent:

\[
\lim_{n\to\infty}
\frac{n!}{\sqrt{2\pi n}(n/e)^n}=1.
\]

Therefore, for sufficiently large \(n\), one can use:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

This is an approximation, not an exact equality for every \(n\).

### 2.1. Equivalent forms

We can rewrite:

\[
\sqrt{2\pi n}\left(\frac ne\right)^n
=\sqrt{2\pi n}\,\frac{n^n}{e^n}.
\]

Hence one also commonly sees the form:

\[
n!\sim\sqrt{2\pi n}\,n^n e^{-n}.
\]

Or written concisely by growth order:

\[
n!=\Theta\left(\sqrt n\left(\frac ne\right)^n\right).
\]

The Big-Theta expression drops the constant \(\sqrt{2\pi}\), while still preserving the exact growth order.

## 3. Example using the formula

Approximate \(10!\) using Stirling's formula:

\[
10!\approx\sqrt{2\pi\cdot10}\left(\frac{10}{e}\right)^{10}.
\]

The approximate value is:

\[
10!\approx3.598.696.
\]

Whereas the exact value is:

\[
10!=3.628.800.
\]

The two values are already quite close; the relative error of the basic approximation is around \(0,83\%\).

As \(n\) increases, the ratio between the approximate value and the true factorial approaches 1. The formula is especially useful when an exact integer value is not needed, and only an estimate of scale or growth rate is required.

## 4. Logarithmic form of Stirling's formula

For very large expressions, computing \(n!\) or \((n/e)^n\) directly can cause overflow. Take the natural logarithm of Stirling's formula:

\[
\ln(n!)\approx
\ln\left(\sqrt{2\pi n}\left(\frac ne\right)^n\right).
\]

Using logarithm rules:

\[
\boxed{
\ln(n!)\approx
n\ln n-n+\frac12\ln(2\pi n)
}
\]

Or expanding the logarithm of the square root:

\[
\ln(n!)\approx
n\ln n-n+\frac12\ln n+\frac12\ln(2\pi).
\]

When only the main growth order is needed, we often write:

\[
\boxed{\ln(n!)=n\ln n-n+O(\ln n)}.
\]

If using base-2 logarithm:

\[
\log_2(n!)=
n\log_2 n-(\log_2 e)n+O(\log n).
\]

The logarithmic form allows comparing large factorials and products without producing gigantic values.

## 5. Why does the formula have that form?

We can see the origin of the formula by taking logarithms:

\[
\ln(n!)=\ln1+\ln2+\cdots+\ln n
=\sum_{k=1}^{n}\ln k.
\]

This sum can be estimated by the area under the curve \(y=\ln x\). Because \(\ln x\) is increasing on the domain \(x>0\), the integral:

\[
\int_1^n\ln x\,dx
=n\ln n-n+1
\]

gives the main growth part of the sum.

However, using the integral alone is not enough to determine the exact \(\sqrt{2\pi n}\) factor. Finer methods such as the Euler–Maclaurin formula or the Wallis product supply the correction and constant, leading to:

\[
\ln(n!)=
n\ln n-n+\frac12\ln(2\pi n)+o(1).
\]

Exponentiating both sides yields Stirling's formula. The key takeaway is: the integral explains the \(n\ln n-n\) component, while finer analysis determines the square-root factor and the constant \(2\pi\).

## 6. Error and bounds of Stirling's formula

Asymptotic equivalence notation tells us that the relative error approaches 0, but does not by itself tell the error at a specific value of \(n\).

A tighter bound form is Robbins' inequality. For every integer \(n\ge1\):

\[
\sqrt{2\pi n}\left(\frac ne\right)^n
<n!
<
\sqrt{2\pi n}\left(\frac ne\right)^n
e^{1/(12n)}.
\]

Hence, the basic approximation:

\[
S_n=\sqrt{2\pi n}\left(\frac ne\right)^n
\]

is always a lower bound of \(n!\), and the upper correction factor does not exceed \(e^{1/(12n)}\).

The relative error of the upper bound compared to the basic approximation is bounded by:

\[
e^{1/(12n)}-1.
\]

When \(n\) is large, \(1/(12n)\) is small and:

\[
e^{1/(12n)}-1\approx\frac1{12n}.
\]

Therefore, the relative error of the basic approximation decreases on the order of \(1/n\).

## 7. Correction terms

If greater accuracy is needed, Stirling's series expansion can be used:

\[
n!=\sqrt{2\pi n}\left(\frac ne\right)^n
\left(1+\frac1{12n}+O\left(\frac1{n^2}\right)\right).
\]

The term \(1/(12n)\) is the first correction. It shows that the basic approximation is typically lower than the true value by a relative amount of about \(1/(12n)\) when \(n\) is large.

In logarithmic form:

\[
\ln(n!)=
n\ln n-n+\frac12\ln(2\pi n)
+\frac1{12n}+O\left(\frac1{n^3}\right).
\]

Adding correction terms improves accuracy, though for practical computing applications one must use an appropriate number of terms and control the remainder. An asymptotic expansion should not be treated as a finite exact formula.

## 8. Comparing the growth rate of the factorial

From Stirling's formula:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Taking logarithms:

\[
\ln(n!)=n\ln n-n+O(\ln n).
\]

Therefore:

\[
\boxed{\log(n!)=\Theta(n\log n)}.
\]

This is a very important result when analyzing the number of ways to arrange \(n\) elements.

The factorial grows faster than every exponential function \(c^n\) with fixed \(c>0\), because:

\[
\ln\left(\frac{n!}{c^n}\right)
=n\ln n-n-n\ln c+O(\ln n)
\rightarrow\infty.
\]

However, the factorial is smaller than \(n^n\), because:

\[
n!=1\cdot2\cdots n<n\cdot n\cdots n=n^n
\]

for \(n>1\). Thus, in terms of scale, the factorial lies between fixed-base exponentials and \(n^n\).

## 9. Application: counting permutations

The number of ways to arrange \(n\) distinct elements is:

\[
P(n)=n!.
\]

Reason: the first position has \(n\) choices, the second position has \(n-1\) choices left, continuing until the last position has only one choice left:

\[
P(n)=n(n-1)\cdots2\cdot1=n!.
\]

If an algorithm must generate or inspect all permutations, the number of cases to consider grows like \(n!\). Using Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

We see the search space grows very rapidly. Even when \(n\) increases by just one, the number of permutations increases by a factor of:

\[
\frac{(n+1)!}{n!}=n+1.
\]

This is why brute-force algorithms over all orderings are usually feasible only for small inputs.

## 10. Application: approximating binomial coefficients

The binomial coefficient:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\]

counts the number of ways to choose \(k\) elements from \(n\) elements. When the numbers are large, Stirling can be applied to all three factorials.

For \(0<k<n\), the approximation obtained is:

\[
\binom nk\approx
\sqrt{\frac{n}{2\pi k(n-k)}}
\frac{n^n}{k^k(n-k)^{n-k}}.
\]

Special case \(k=n/2\), for even \(n\):

\[
\boxed{\binom n{n/2}\approx
\frac{2^n}{\sqrt{\pi n/2}}}.
\]

A commonly encountered example is the central binomial coefficient:

\[
\binom{2m}{m}\approx\frac{4^m}{\sqrt{\pi m}}.
\]

These approximations are useful in combinatorics, probability, and state-count analysis. When \(k\) is near 0 or \(n\), one must pay attention to applicability conditions and the accuracy of each factor; for \(k=0\) or \(k=n\), the binomial coefficient is exactly 1 and should be handled directly.

## 11. Applications in computing with large numbers

### 11.1. Computing the logarithm of a factorial

If only \(\ln(n!)\) is needed, there is no need to compute \(n!\) first. For large \(n\), use:

\[
\ln(n!)\approx n\ln n-n+\frac12\ln(2\pi n).
\]

This approach avoids overflow caused by the factorial exceeding the representation range.

### 11.2. Comparing two factorial expressions

To compare \(a!\) and \(b!\) for large values, one can compare their logarithms:

\[
\ln(a!)\quad\text{and}\quad\ln(b!).
\]

Because the natural logarithm is strictly increasing on positive numbers, the ordering of the two values is preserved. If two logarithms are very close and an exact decision is needed, appropriate arithmetic precision or exact comparison must be used instead of relying on an approximation.

### 11.3. Very small probabilities

In probability formulas that have factorials in both the numerator and denominator, direct computation can create huge numbers before dividing them. Taking logarithms helps turn products into sums and reduces overflow risk:

\[
\ln\left(\frac{n!}{k!(n-k)!}\right)
=\ln(n!)-\ln(k!)-\ln((n-k)!).
\]

After computing in log-space, exponentiate only if the final probability value is needed and the numeric range permits it.

## 12. How to use Stirling's formula in algorithm analysis

When an algorithm has a number of cases or operations containing \(n!\), do the following:

1. Identify the exact factorial expression, e.g., \(n!\), \((n-1)!\), or \(\binom nk\).
2. Use Stirling's formula to substitute each factorial when estimating for large \(n\).
3. If comparing growth rates, take logarithms to turn products and powers into sums.
4. Keep the main terms to determine the growth order.
5. If a concrete quantity estimate is needed, keep the \(\sqrt{2\pi n}\) factor and consider correction terms.

Example:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

tells us:

\[
n!=\exp(n\ln n-n+O(\ln n))
=2^{\Theta(n\log_2 n)}.
\]

The two expressions above are equivalent in growth class because changing the exponential base only introduces a multiplicative constant in the exponent. When a more accurate comparison is needed, keep the \(n\ln n-n\) terms and the correction part rather than using Theta notation alone.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using an equals sign instead of \(\sim\) | Stirling is an asymptotic approximation, not an equality | Write \(n!\sim\sqrt{2\pi n}(n/e)^n\) |
| Dropping the \(\sqrt{2\pi n}\) factor when an accurate approximation is needed | The square-root part significantly improves accuracy | Keep the full factor in the basic formula |
| Forgetting the large-\(n\) condition | The approximation is not equally accurate for all \(n\) | Use exact values when \(n\) is small |
| Confusing \(\log(n!)\) with \((\log n)!\) | The logarithm of a factorial differs from the factorial of a logarithm | Use parentheses to clarify the expression |
| Computing the factorial first and then taking the log | The value may overflow before taking the log | Use Stirling's logarithmic formula directly |
| Treating correction terms as an exact equality | The expansion has a remainder | Keep \(O(\cdot)\) notation or use error bounds |
| Applying the binomial coefficient formula at the boundaries without checking | Some expressions involve \(0^0\) or are unsuitable for the approximation form | Handle \(k=0,n\) separately |
| Ignoring floating-point error | Approximate values can lose precision in close comparisons | Use log-gamma, high precision, or exact arithmetic when needed |

## 14. Self-check exercises

**Question 1.** Write the basic Stirling's formula and explain the meaning of the \(\sim\) symbol.

**Question 2.** Write the logarithmic form of Stirling's formula up to the \(\frac12\ln(2\pi n)\) term.

**Question 3.** Use Stirling to estimate \(5!\). Why does the result not necessarily equal exactly 120?

**Question 4.** Prove \(\log(n!)=\Theta(n\log n)\) from Stirling's logarithmic form.

**Question 5.** How many ways are there to arrange 8 distinct elements? Write the expression and state what growth form the number of cases has for an algorithm that iterates over all arrangements.

**Question 6.** For large \(m\), write Stirling's approximation for \(\binom{2m}{m}\).

**Question 7.** Why can computing \(\ln(n!)\) directly from the sum \(\sum_{k=1}^n\ln k\) or Stirling's formula be safer than computing \(n!\) and then taking the logarithm?

### Answer hints

1. \(n!\sim\sqrt{2\pi n}(n/e)^n\); this symbol means the ratio between the two sides approaches 1 as \(n\to\infty\).
2. \(\ln(n!)\approx n\ln n-n+\frac12\ln(2\pi n)\).
3. \(5!\approx\sqrt{10\pi}(5/e)^5\). This is an approximation so it has error; the exact value is still 120.
4. From Stirling, \(\ln(n!)=n\ln n-n+O(\ln n)\). The dominant term has order \(n\ln n\), so \(\ln(n!)=\Theta(n\ln n)\); changing the logarithm base only multiplies by a constant.
5. There are \(8!=40.320\) ways. The number of cases grows factorially. If each permutation is processed at constant cost then the processing part is \(O(n!)\); if all \(n\) elements of each permutation must be output then the output cost alone is \(\Theta(n\cdot n!)\).
6. \(\binom{2m}{m}\approx4^m/\sqrt{\pi m}\).
7. Because \(n!\) can exceed the numeric representation range, whereas the sum of logarithms or the logarithmic formula only adds smaller-scale values and avoids creating a gigantic product.

## Conclusion

Stirling's formula approximates the factorial by \(n!\sim\sqrt{2\pi n}(n/e)^n\), and its logarithmic form is \(\ln(n!)=n\ln n-n+\frac12\ln(2\pi n)+o(1)\). It tells us that \(\log(n!)=\Theta(n\log n)\), helping estimate permutation counts, binomial coefficients, and the cost of algorithms involving factorials. In computation, distinguish approximations from equalities, use the logarithmic form to avoid overflow, and include bounds or correction terms when error control is required.
