# Growth sequences, limits, and ratio comparisons

When analyzing algorithms, we often need to compare functions such as \(n\), \(n\log n\), \(n^2\), \(2^n\), or \(n!\). For small inputs, constants and implementation details can make the actual running order differ from what the formula predicts. As the input size grows, the growth rate of the functions tells us which algorithm scales better.

Limits of sequences and ratio comparisons are mathematical tools that help reach that conclusion systematically. In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we use them to evaluate correctness, time, memory, operation counts, and other resources by input scale. This lesson presents how to read limits, compare two positive sequences, recognize growth hierarchies, use ratios between consecutive terms, and avoid conclusions that go beyond what the calculation actually proves.

## 1. Sequences and growth rates

A numerical sequence is a function with an integer index domain, often written:

\[
a_0,a_1,a_2,\ldots \quad\text{or}\quad a_n.
\]

In algorithm analysis, \(a_n\) usually represents the number of operations, amount of memory, or a resource quantity when the input size is \(n\). We are interested in the behavior as \(n\) grows without bound, i.e., \(n\to\infty\).

For example:

- \(a_n=n\) describes linear growth.
- \(a_n=n^2\) describes quadratic growth.
- \(a_n=2^n\) describes exponential growth.
- \(a_n=\log_2 n\) describes logarithmic growth.

Two functions may differ at small values yet have a clear growth hierarchy when \(n\) is sufficiently large. For instance, \(n^2+100n+500\) has additional linear and constant components, but the \(n^2\) component dominates as \(n\) increases.

We usually consider non-negative or positive sequences because operation counts and memory usage are non-negative. When comparing by ratios, one must ensure the denominator is nonzero at the indices under consideration; for asymptotic conclusions, this condition usually only needs to hold from a sufficiently large index onward.

## 2. Limits of sequences

We say a sequence \(a_n\) converges to \(L\) if its terms get arbitrarily close to \(L\) when \(n\) is sufficiently large. Notation:

\[
\lim_{n\to\infty}a_n=L.
\]

This statement means that for every tolerance \(\varepsilon>0\), there exists an index \(N\) such that:

\[
n\ge N\quad\Longrightarrow\quad |a_n-L|<\varepsilon.
\]

In algorithm analysis, we also often consider infinite limits:

\[
\lim_{n\to\infty}a_n=+\infty.
\]

This means that for every threshold \(M>0\), there exists \(N\) such that \(n\ge N\) implies \(a_n>M\). The sequence does not need to increase at every step; what is required is that it eventually exceeds every fixed threshold.

### 2.1. Basic limit rules

If two finite limits exist, we have:

\[
\begin{aligned}
\lim(a_n+b_n)&=\lim a_n+\lim b_n,\\
\lim(a_n-b_n)&=\lim a_n-\lim b_n,\\
\lim(a_nb_n)&=(\lim a_n)(\lim b_n).
\end{aligned}
\]

If \(\lim b_n\ne0\), then:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}
=\frac{\lim a_n}{\lim b_n}.
\]

These rules may only be applied when the corresponding conditions are satisfied. Expressions such as \(0/0\), \(\infty/\infty\), \(\infty-\infty\) are indeterminate forms, not results. We must perform algebraic manipulation, divide by the dominant term, apply an appropriate theorem, or compare with a known sequence.

### 2.2. Simple limit examples

Consider:

\[
a_n=\frac{3n^2+5n+7}{n^2-2n+4}.
\]

Divide both numerator and denominator by \(n^2\):

\[
a_n=
\frac{3+5/n+7/n^2}{1-2/n+4/n^2}.
\]

As \(n\to\infty\), the terms \(1/n\) and \(1/n^2\) approach 0. Therefore:

\[
\lim_{n\to\infty}a_n=3.
\]

The result shows that the numerator and denominator have the same order of growth, and the ratio approaches a positive constant.

Another example:

\[
\lim_{n\to\infty}\frac{n+1}{n^2}
=\lim_{n\to\infty}\left(\frac1n+\frac1{n^2}\right)=0.
\]

Because the denominator grows faster than the numerator, the ratio approaches 0.

## 3. Comparing two functions using the limit of their ratio

Given two functions \(f(n)\) and \(g(n)\) that are positive from a sufficiently large index onward. Consider:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

If the limit exists, the three important cases are:

| Limit | Conclusion | Meaning |
|---|---|---|
| \(L=0\) | \(f(n)=o(g(n))\) | \(f\) grows slower than \(g\) in the sense that the ratio approaches 0 |
| \(0<L<\infty\) | \(f(n)=\Theta(g(n))\) | Both functions have the same order of growth |
| \(L=+\infty\) | \(g(n)=o(f(n))\) | \(f\) grows faster than \(g\) in the sense that the ratio grows without bound |

This is a direct tool for comparing growth rates. The positivity condition makes the ratio meaningful and avoids sign issues; if the functions can be negative, one must state it using absolute values or handle signs separately.

### 3.1. Ratio approaching 0

Consider:

\[
\lim_{n\to\infty}\frac{n\log n}{n^2}
=\lim_{n\to\infty}\frac{\log n}{n}=0.
\]

Therefore:

\[
n\log n=o(n^2).
\]

In other words, \(n\log n\) grows slower than \(n^2\). An algorithm with \(\Theta(n\log n)\) time has a lower asymptotic growth rate than a \(\Theta(n^2)\) algorithm, if both are evaluated on the same input class and the same cost model.

### 3.2. Ratio approaching a positive constant

Consider:

\[
\lim_{n\to\infty}\frac{4n^2+3n+1}{7n^2-2n+5}
=\frac47.
\]

The limit is a positive finite constant, so:

\[
4n^2+3n+1=\Theta(7n^2-2n+5)=\Theta(n^2).
\]

Two functions may differ in coefficients, but constant factors do not change the asymptotic order.

### 3.3. Ratio approaching infinity

Consider:

\[
\lim_{n\to\infty}\frac{n^3}{n\log n}
=\lim_{n\to\infty}\frac{n^2}{\log n}
=+\infty.
\]

Hence \(n\log n=o(n^3)\). The cubic function eventually exceeds \(n\log n\) by a factor that grows without bound.

### 3.4. Relationship among \(O\), \(\Omega\), \(\Theta\), and \(o\)

For functions that are non-negative from some point onward:

- \(f(n)=O(g(n))\) means there exist constants \(c>0\) and \(n_0\) such that \(f(n)\le c g(n)\) when \(n\ge n_0\).
- \(f(n)=\Omega(g(n))\) means there exist \(c>0,n_0\) such that \(f(n)\ge c g(n)\) when \(n\ge n_0\).
- \(f(n)=\Theta(g(n))\) means having both an upper bound and a lower bound as above simultaneously.
- \(f(n)=o(g(n))\) means that for every \(c>0\), eventually \(f(n)<c g(n)\); when the ratio limit exists, this is equivalent to \(\lim f(n)/g(n)=0\).

If the limit of the ratio is a finite positive constant, we have a \(\Theta\) relation, not necessarily \(o\). If the limit equals 0, we have \(o\), and also \(O\). This is how to read a limit and translate it into asymptotic notation.

## 4. Common growth hierarchy

For constants \(k>0\), \(0<a<b\), and \(c>1\), the typical growth order is:

\[
1
\prec \log^k n
\prec n^a
\prec n^b
\prec c^n
\prec n!
\prec n^n.
\]

The symbol \(\prec\) here indicates that the function on the left is \(o\) of the function on the right. A few notes:

- \(\log^k n\) means \((\log n)^k\), not \(\log(n^k)\).
- The base of the logarithm only changes a constant factor: \(\log_a n=\log_b n/\log_b a\), for \(a,b>1\).
- For a fixed exponential base greater than 1, the exponential function eventually surpasses every polynomial of fixed degree.
- The factorial grows faster than \(c^n\) for any constant \(c>1\).

### 4.1. Logarithms are smaller than any positive power

For \(a>0\) and \(k>0\):

\[
\lim_{n\to\infty}\frac{(\log n)^k}{n^a}=0.
\]

One way to see this is to set \(x=\log n\), in which case \(n^a=e^{ax}\). The ratio becomes \(x^k/e^{ax}\), and the exponential in the denominator grows faster than any power of \(x\). Therefore:

\[
(\log n)^k=o(n^a).
\]

This result explains why a logarithmic factor usually does not change the polynomial degree, yet can still distinguish two algorithms with complexities \(n\) and \(n\log n\).

### 4.2. Higher powers grow faster

For \(0<a<b\):

\[
\lim_{n\to\infty}\frac{n^a}{n^b}
=\lim_{n\to\infty}\frac1{n^{b-a}}=0.
\]

Hence \(n^a=o(n^b)\). If two polynomials have different degrees and nonzero leading coefficients, the polynomial with the higher degree dominates when \(n\) is sufficiently large.

### 4.3. Exponentials surpass polynomials

For \(c>1\) and \(k>0\), consider:

\[
\frac{n^k}{c^n}.
\]

The ratio between two consecutive terms of this sequence is:

\[
\frac{(n+1)^k/c^{n+1}}{n^k/c^n}
=\frac{(1+1/n)^k}{c}
\longrightarrow \frac1c<1.
\]

Since the ratio is eventually less than a constant strictly less than 1, the sequence approaches 0 at an exponential upper-bound rate. It follows that:

\[
n^k=o(c^n).
\]

### 4.4. Factorial and Stirling's formula

The factorial is defined as:

\[
n!=1\cdot2\cdot3\cdots n.
\]

Stirling's formula gives the approximation:

\[
n!\sim \sqrt{2\pi n}\left(\frac ne\right)^n,
\]

where \(a_n\sim b_n\) means \(a_n/b_n\to1\). The formula shows that the factorial grows faster than any exponential \(c^n\) with fixed \(c\), because the base \(n/e\) grows with \(n\).

In algorithm analysis, \(n!\) often appears when enumerating all permutations or examining a state space consisting of all orderings of \(n\) objects. This is a very large growth rate; even a slight increase in \(n\) can sharply increase the number of cases to inspect.

## 5. Comparing expressions by keeping the dominant term

The limit of a ratio is often simpler if we divide both numerator and denominator by the fastest-growing component or transform the expression to expose the dominant component.

### 5.1. Polynomials

Given:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_0,
\]

with \(a_k>0\). Dividing by \(n^k\):

\[
\frac{f(n)}{n^k}
=a_k+\frac{a_{k-1}}n+\cdots+\frac{a_0}{n^k}
\longrightarrow a_k.
\]

Since \(a_k\) is positive and finite, \(f(n)=\Theta(n^k)\). The highest degree determines the growth rate; lower-degree terms and constant coefficients do not change the order.

### 5.2. Sum of non-negative components

If \(f(n),g(n)\ge0\), we have:

\[
\max(f(n),g(n))
\le f(n)+g(n)
\le 2\max(f(n),g(n)).
\]

Therefore:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n)))
\]

when the functions are considered on a sufficiently large domain. Hence:

\[
n^2+n\log n+100=\Theta(n^2).
\]

This rule is especially useful when counting parts of an algorithm that run sequentially: the total cost usually has the order of the largest component if the components are non-negative.

### 5.3. Product of components

If \(f(n)=\Theta(g(n))\) and \(p(n)=\Theta(q(n))\), with non-negative functions, then:

\[
f(n)p(n)=\Theta(g(n)q(n)).
\]

For example, if an algorithm executes \(n\) loop iterations and each iteration processes \(O(\log n)\) elements, the total work can be \(O(n\log n)\), provided the work per iteration is bounded as stated.

### 5.4. Caution with subtraction

One cannot always drop smaller terms in a difference if cancellation is possible. For example:

\[
n^2-(n^2-n)=n,
\]

rather than \(\Theta(n^2)\). When adding non-negative functions, the largest component dominates; when subtracting, one must simplify algebraically or examine signs and the degree of cancellation before concluding.

## 6. Ratio test of consecutive terms

In addition to the ratio \(f(n)/g(n)\), we can examine:

\[
r_n=\frac{a_{n+1}}{a_n},
\]

for \(a_n>0\). This comparison indicates by what factor each term changes relative to the previous term.

If:

\[
\lim_{n\to\infty}\frac{a_{n+1}}{a_n}=r,
\]

then:

- If \(r>1\), the sequence eventually grows at least like a geometric progression with common ratio greater than 1; hence \(a_n\) grows without bound.
- If \(0\le r<1\), the sequence approaches 0.
- If \(r=1\), this test does not yet indicate which order the sequence grows at.

If \(r>0\), the limit of the consecutive ratio also gives the \(n\)-th root exponential rate:

\[
\lim_{n\to\infty}a_n^{1/n}=r.
\]

This conclusion determines the base of exponential growth, but does not automatically prove \(a_n=\Theta(r^n)\). Polynomial or subexponential factors may still exist.

### 6.1. Example with an exponential function

Let \(a_n=3^n\). Then:

\[
\frac{a_{n+1}}{a_n}
=\frac{3^{n+1}}{3^n}=3.
\]

At each step the sequence multiplies by 3, so \(a_n\) grows exponentially with base 3.

### 6.2. Example with a polynomial

Let \(a_n=n^k\), with \(k>0\). Then:

\[
\frac{a_{n+1}}{a_n}
=\left(1+\frac1n\right)^k\longrightarrow1.
\]

Although \(n^k\) grows without bound, the consecutive ratio approaches 1. This shows that the conclusion \(r=1\) is insufficient to distinguish linear, quadratic, or higher-degree growth.

### 6.3. Example with the factorial

Let \(a_n=n!\). We have:

\[
\frac{a_{n+1}}{a_n}
=\frac{(n+1)!}{n!}=n+1\longrightarrow+\infty.
\]

The consecutive ratio grows without bound, reflecting the very rapid growth rate of the factorial.

### 6.4. When the ratio equals 1: another tool is needed

Consider three sequences:

\[
a_n=n,\qquad b_n=n^2,\qquad c_n=n\log n.
\]

All three have consecutive-term ratios approaching 1. Therefore, using only \(a_{n+1}/a_n\) cannot distinguish their growth rates. We must directly compare ratios such as \(n/n^2\), \(n\log n/n\), or use other transformations.

## 7. Using logarithms to compare growth rates

For positive functions, logarithms turn products into sums and powers into multiplication:

\[
\log(f(n)g(n))=\log f(n)+\log g(n),
\]

\[
\log(f(n)^k)=k\log f(n).
\]

This helps compare large expressions such as \(n^n\), \(n!\), and \(c^n\).

For example:

\[
\log(n^n)=n\log n,\qquad
\log(c^n)=n\log c.
\]

Since \(\log n\to\infty\) while \(\log c\) is constant, \(n\log n\) eventually exceeds \(n\log c\). It follows that \(n^n\) grows faster than \(c^n\) for all \(c>1\).

For positive functions \(f,g\), comparing \(\log f\) and \(\log g\) can help determine exponential-level growth rates. However, if the goal is to prove \(f/g\to L\) with finite \(L\), one still needs to return to the original ratio or handle the difference \(\log f-\log g\) accurately.

## 8. Common limits in algorithm analysis

Several results appear frequently:

| Limit | Conclusion |
|---|---|
| \(\lim_{n\to\infty}1/n^a=0\), \(a>0\) | A positive power in the denominator drives the ratio to 0 |
| \(\lim_{n\to\infty}(\log n)^k/n^a=0\), \(a,k>0\) | Powers of logarithms grow slower than positive polynomials |
| \(\lim_{n\to\infty}n^a/c^n=0\), \(c>1\) | Exponentials surpass polynomials |
| \(\lim_{n\to\infty}(1+1/n)^n=e\) | Basic limit related to the number \(e\) |
| \(\lim_{n\to\infty}(1+c/n)^n=e^c\) | Common exponential limit form |
| \(\lim_{n\to\infty}\log_a n/\log_b n=\log_a b\) | Changing logarithm base only introduces a constant factor |

For \(a>0\), \(k>0\), \(c>1\), the results on logarithms and exponentials are important tools for proving growth hierarchies. They also help simplify expressions in recurrence relations and loop sums.

### 8.1. Harmonic sum

The sum:

\[
H_n=\sum_{i=1}^{n}\frac1i
\]

is called the \(n\)-th harmonic number. It grows without bound, yet very slowly:

\[
H_n=\ln n+\gamma+o(1),
\]

where \(\gamma\) is the Euler–Mascheroni constant. Therefore \(H_n=\Theta(\log n)\).

The harmonic sum often appears when the number of operations at step \(i\) is proportional to \(1/i\), or in probability and data structure analysis. When the asymptotic order is needed, we usually use \(H_n=\Theta(\log n)\).

### 8.2. Sums of powers

For integer \(k\ge0\):

\[
\sum_{i=1}^{n}i^k=\Theta(n^{k+1}).
\]

For example:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2=\Theta(n^2),
\]

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6=\Theta(n^3).
\]

These sums help analyze nested loops or algorithms where the cost per iteration depends on the loop index.

## 9. When the limit of the ratio does not exist

Not every pair of functions has a simple ratio limit. Consider two positive sequences:

\[
f(n)=
\begin{cases}
n^2,&n\text{ even},\\
n,&n\text{ odd},
\end{cases}
\qquad
g(n)=n.
\]

When \(n\) is even, \(f(n)/g(n)=n\), whereas when \(n\) is odd, the ratio equals 1. The ratio does not converge to a single limit.

In that case, one must not arbitrarily pick one of the limits. Instead, one can:

- Find upper and lower bounds directly.
- Examine subsequences to prove the limit does not exist.
- Use limit superior and limit inferior (limsup, liminf) if appropriate.
- Split input cases according to structural properties.

In the example above, \(f(n)\ge n\), so \(f(n)=\Omega(n)\), and simultaneously \(f(n)\le n^2\), so \(f(n)=O(n^2)\). However, one cannot conclude \(f(n)=\Theta(n)\) or \(\Theta(n^2)\) from these expressions; in fact, the ratio \(f(n)/n\) is not bounded above, while \(f(n)/n^2\) is not bounded below by a positive constant.

When the limit does not exist, \(O\), \(\Omega\), \(\Theta\) notation can still be proved using direct inequalities. A ratio limit is not mandatory in order to use asymptotic notation.

## 10. Rules for using limits in algorithm analysis

When comparing two cost functions, one can follow this procedure:

1. **Determine domain and sign.** Check whether \(f(n)\), \(g(n)\) are non-negative and \(g(n)>0\) from a sufficiently large index onward.
2. **Write the ratio properly.** To prove \(f\) is smaller than \(g\), consider \(f/g\), without inverting the denominator.
3. **Simplify algebraically.** Divide by the highest power, separate logarithms, or reduce to a known form.
4. **Compute the limit.** Determine whether the limit is 0, a positive constant, infinity, or does not exist.
5. **Deduce the asymptotic relation.** Use \(o\), \(\Theta\), \(O\), or \(\Omega\) matching the result.
6. **State conditions.** Clearly specify positive constants, the sufficiently large \(n\) domain, and the cost model if the conclusion is used for an algorithm.
7. **Check boundary cases.** Handle \(n=0\), logarithms, zero denominators, or separate finite input domains if the problem requires it.

For example, to compare \(f(n)=n^2+3n\) and \(g(n)=n\log n\), we have:

\[
\frac{f(n)}{g(n)}
=\frac{n^2+3n}{n\log n}
=\frac{n+3}{\log n}\longrightarrow+\infty.
\]

Hence \(n\log n=o(n^2+3n)\), or the two functions have different growth orders and the quadratic function dominates.

## 11. L'Hôpital's rule and limits of real functions

In some problems, we can convert a sequence into a real function \(F(x)\) and take the limit as \(x\to\infty\). L'Hôpital's rule allows computing the limit of a ratio under certain conditions: the numerator and denominator are differentiable on a suitable neighborhood, the denominator has a nonzero derivative, and the initial ratio is of the form \(0/0\) or \(\infty/\infty\), together with the existence conditions for the limit of the ratio of derivatives.

For example:

\[
\lim_{x\to\infty}\frac{\ln x}{x}
=\lim_{x\to\infty}\frac{1/x}{1}=0.
\]

Therefore the corresponding limit over integers also equals 0:

\[
\lim_{n\to\infty}\frac{\ln n}{n}=0.
\]

Do not apply L'Hôpital's rule directly to discrete sequences without first constructing an appropriate real function and checking the conditions. For many expressions, dividing by the highest power or using simple inequalities is shorter and easier to verify.

## 12. Common mistakes

- **Equating a limit of 1 with same order.** If \(f/g\to1\), we have \(f\sim g\), whereas if the limit equals a positive constant other than 1, we still conclude \(\Theta\).
- **Concluding from a consecutive ratio equal to 1.** Many different growing sequences have \(a_{n+1}/a_n\to1\).
- **Asserting \(a_n=\Theta(r^n)\) solely from the consecutive ratio.** The ratio limit can give the base of exponential growth, yet there can still be extra factors.
- **Ignoring the denominator condition.** The ratio \(f/g\) may only be considered when \(g\) is nonzero on the domain under consideration.
- **Mishandling indeterminate forms.** \(0/0\) or \(\infty/\infty\) does not automatically yield a limit value.
- **Ignoring the possibility of oscillation.** A ratio may fail to converge even when both functions still have asymptotic bounds.
- **Treating subtraction like addition.** Large terms can cancel out, so one must simplify before identifying the dominant component.
- **Confusing operation counts with actual running time.** Limits compare cost functions in a model; measured time also depends on hardware, memory, and I/O.

## 13. Self-check

**Question 1.** If \(\lim_{n\to\infty}f(n)/g(n)=0\), with \(g(n)>0\) from a sufficiently large index onward, what can we conclude?

**Answer:** \(f(n)=o(g(n))\), and therefore \(f(n)=O(g(n))\).

**Question 2.** If \(\lim f(n)/g(n)=5\), what is the relationship between the two functions?

**Answer:** \(f(n)=\Theta(g(n))\), because the limit is a finite positive constant. One cannot conclude \(f=o(g)\).

**Question 3.** Why is \(n^2=o(3^n)\)?

**Answer:** The ratio \(n^2/3^n\) has consecutive-term ratio approaching \(1/3<1\), so the original ratio approaches 0.

**Question 4.** If \(a_{n+1}/a_n\to1\), can we conclude that the sequence \(a_n\) is bounded?

**Answer:** No. For example, \(a_n=n^2\) is unbounded, yet the consecutive ratio \((n+1)^2/n^2\) approaches 1.

**Question 5.** When does \(n^2+4n+10\) have the same order as \(n^2\)?

**Answer:** As \(n\to\infty\), the ratio \((n^2+4n+10)/n^2\to1\), so the two functions have the same order \(\Theta(n^2)\), and are even asymptotically equivalent.

**Question 6.** If the limit of \(f(n)/g(n)\) does not exist, can the two functions still be compared asymptotically?

**Answer:** Yes. We can still prove \(O\), \(\Omega\), \(\Theta\) bounds using inequalities, or use limsup, liminf, and case analysis.

---

Ratio limits allow turning an algebraic comparison into a conclusion about growth hierarchy. Distinguish the ratio of two functions from the ratio of two consecutive terms, check applicability conditions, and only conclude what the limit actually proves. When combining these tools with loop analysis, recurrence relations, and resource models, we can clearly compare algorithms by input scale.