# Limits of functions and sequences

Limits describe the trend of a quantity as the input approaches a value or grows without bound. For a sequence, we ask what the terms approach as the index grows indefinitely. For a function, we ask what the value of the function approaches as the independent variable approaches a point. This concept is the foundation for defining continuity, derivatives, and integrals.

In computer science, limits help analyze the error of an algorithm, the behavior of an approximation sequence, the stability of iterations, and the trends of growth functions. This lesson belongs to the **Single-Variable Calculus** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where mathematical notation and reasoning are used to model and analyze processes. We will build the epsilon–N definition for sequences and the epsilon–delta definition for functions, and then use limit theorems for computation and proof.

## 1. Intuitive idea of a limit

A sequence is an ordered list:

\[
a_1,a_2,a_3,\ldots
\]

We say the sequence approaches the number \(L\) if the later terms get closer and closer to \(L\), and from a sufficiently large position onward all terms lie within any small interval around \(L\).

Example:

\[
a_n=\frac{n}{n+1}
=1-\frac{1}{n+1}.
\]

As \(n\) increases, the terms approach 1. We write:

\[
\lim_{n\to\infty}\frac{n}{n+1}=1.
\]

For a function, the idea is similar, except the input approaches a point:

\[
\lim_{x\to 2}(x^2+1)=5.
\]

When \(x\) is sufficiently close to 2 but may differ from 2, the value \(x^2+1\) is sufficiently close to 5. The value of the function right at \(x=2\) is not what determines the limit; what matters is the behavior at nearby points.

## 2. Limit of a sequence: the epsilon–N definition

Given a real sequence \((a_n)\). We say the sequence converges to \(L\in\mathbb R\), denoted:

\[
\boxed{\lim_{n\to\infty}a_n=L}
\]

if for every \(\varepsilon>0\), there exists a positive integer \(N\) such that:

\[
\boxed{n\ge N\Rightarrow |a_n-L|<\varepsilon.}
\]

This definition is commonly called the epsilon–N definition.

- \(\varepsilon\) is the maximum deviation we accept around the limit.
- \(N\) is the index threshold depending on \(\varepsilon\).
- When \(n\ge N\), all terms lie in the interval \((L-\varepsilon,L+\varepsilon)\).

The key point is that from a sufficiently large index onward, **all** terms must lie within the required interval. Having only some terms close to \(L\) is not enough to prove convergence.

### Example 1: prove \(1/n\to 0\)

We need to prove that for every \(\varepsilon>0\), we can choose \(N\) such that:

\[
n\ge N\Rightarrow \left|\frac1n-0\right|<\varepsilon.
\]

Since \(1/n<\varepsilon\) is equivalent to \(n>1/\varepsilon\), we choose an integer \(N>1/\varepsilon\), for example:

\[
N=\left\lfloor\frac1\varepsilon\right\rfloor+1.
\]

When \(n\ge N\), we have \(n>1/\varepsilon\), hence \(1/n<\varepsilon\). Thus:

\[
\boxed{\lim_{n\to\infty}\frac1n=0.}
\]

### Example 2: prove \(n/(n+1)\to 1\)

We rewrite the deviation:

\[
\left|\frac{n}{n+1}-1\right|
=\frac1{n+1}.
\]

For \(\varepsilon>0\), choose \(N>1/\varepsilon\). When \(n\ge N\):

\[
\frac1{n+1}<\frac1n\le\frac1N<\varepsilon.
\]

Therefore:

\[
\boxed{\lim_{n\to\infty}\frac{n}{n+1}=1.}
\]

## 3. Non-convergent sequences

Not every sequence has a finite limit.

### Oscillating sequences

Consider:

\[
a_n=(-1)^n.
\]

The terms alternate between \(-1\) and \(1\). For \(\varepsilon=1/2\), there is no threshold \(N\) such that all terms thereafter lie in an interval of radius \(1/2\) around the same number \(L\). The sequence does not converge.

### Unbounded increasing sequences

For \(a_n=n\), the terms grow without bound. The sequence does not converge to a finite real number. We may say the sequence tends to \(+\infty\) in the extended sense.

### Sequences whose terms get smaller but are not monotonic

Example:

\[
a_n=\frac{(-1)^n}{n}.
\]

The sequence alternates in sign, but its magnitude approaches 0:

\[
|a_n|=\frac1n\to0.
\]

Since \(-1/n\le a_n\le1/n\), the squeeze theorem shows that \(a_n\to0\).

## 4. Infinite limits of sequences

We write:

\[
\lim_{n\to\infty}a_n=+\infty
\]

if for every \(M>0\), there exists \(N\) such that:

\[
n\ge N\Rightarrow a_n>M.
\]

Similarly, \(a_n\to-\infty\) if for every \(M>0\), from a sufficiently large index onward \(a_n<-M\).

This is not convergence to a real number; \(+\infty\) and \(-\infty\) are notations describing unbounded increase or decrease.

Example:

\[
\lim_{n\to\infty}n^2=+\infty,
\qquad
\lim_{n\to\infty}(-n)=-\infty.
\]

## 5. Monotonic sequences and the monotone convergence theorem

A sequence \((a_n)\) is increasing if \(a_{n+1}\ge a_n\) for all \(n\); it is decreasing if \(a_{n+1}\le a_n\).

**Monotone convergence theorem:**

- Every increasing sequence that is bounded above converges.
- Every decreasing sequence that is bounded below converges.

The limit of an increasing sequence bounded above equals the least upper bound (supremum) of the set of terms. The theorem relies on the completeness of the real numbers.

### Example

Consider:

\[
a_n=1-\frac1n,\qquad n\ge1.
\]

We have:

\[
a_{n+1}-a_n
=\frac1n-\frac1{n+1}
=\frac1{n(n+1)}>0.
\]

The sequence is increasing. At the same time \(a_n<1\), so it is bounded above by 1. By the monotone convergence theorem, the sequence converges; directly from the formula, the limit is 1.

This theorem is useful when it is difficult to find the limit by algebraic manipulation, yet easy to prove monotonicity and boundedness.

## 6. Cauchy criterion for sequences

A sequence \((a_n)\) is a Cauchy sequence if for every \(\varepsilon>0\), there exists \(N\) such that:

\[
m,n\ge N\Rightarrow |a_m-a_n|<\varepsilon.
\]

That means terms sufficiently far out in the sequence are pairwise close to one another, without needing to know the limit in advance.

**Cauchy criterion in \(\mathbb R\):** a sequence of real numbers converges if and only if it is a Cauchy sequence.

The completeness of \(\mathbb R\) makes the Cauchy condition sufficient to guarantee a real limit. In the set of rational numbers \(\mathbb Q\), this statement does not hold if the limit must remain in \(\mathbb Q\): there are rational Cauchy sequences that converge to irrational numbers.

The Cauchy criterion is particularly useful in proving convergence of iterative algorithms and approximation sequences.

## 7. The epsilon–delta definition of a function limit

Let \(f\) be defined on a domain containing points sufficiently close to \(a\), except possibly at \(a\) itself. We say:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

if for every \(\varepsilon>0\), there exists \(\delta>0\) such that:

\[
\boxed{0<|x-a|<\delta
\Rightarrow |f(x)-L|<\varepsilon.}
\]

This is the epsilon–delta definition.

- \(\varepsilon\) specifies how close the function value is to \(L\).
- \(\delta\) specifies how close the input is to \(a\).
- The condition \(0<|x-a|\) excludes the point \(x=a\); the limit only examines behavior when approaching that point.

The order of quantifiers is very important: for each \(\varepsilon>0\), we must find a \(\delta>0\). The value \(\delta\) usually depends on \(\varepsilon\), \(f\), and \(a\), but it must not depend on \(x\).

### Example: prove \(\lim_{x\to2}(3x+1)=7\)

We have:

\[
|(3x+1)-7|=3|x-2|.
\]

For a given \(\varepsilon>0\), choose:

\[
\delta=\frac{\varepsilon}{3}.
\]

If \(0<|x-2|<\delta\), then:

\[
|(3x+1)-7|
=3|x-2|<3\delta=\varepsilon.
\]

Thus:

\[
\boxed{\lim_{x\to2}(3x+1)=7.}
\]

## 8. An epsilon–delta example with the squaring function

Prove:

\[
\lim_{x\to2}x^2=4.
\]

We factor:

\[
|x^2-4|=|x-2||x+2|.
\]

The factor \(|x+2|\) still depends on \(x\), so we bound it by additionally requiring \(|x-2|<1\). Then:

\[
1<x<3\Rightarrow |x+2|<5.
\]

We choose:

\[
\delta=\min\left(1,\frac{\varepsilon}{5}\right).
\]

If \(0<|x-2|<\delta\), then:

\[
|x^2-4|
=|x-2||x+2|
<5|x-2|
<5\delta
\le\varepsilon.
\]

Thus the limit is 4.

This example illustrates a common technique in epsilon–delta proofs: factoring the deviation into a product, then bounding one factor by choosing a sufficiently small neighborhood.

## 9. Limits do not depend on the value at the point

Suppose two functions \(f\) and \(g\) are equal at every point in a punctured neighborhood of \(a\), meaning there exists \(\delta_0>0\) such that:

\[
0<|x-a|<\delta_0\Rightarrow f(x)=g(x).
\]

Then \(f\) and \(g\) have the same limit at \(a\), if either limit exists.

In particular, changing or reassigning the value of a function right at the point \(a\) does not change the limit as \(x\to a\).

Example:

\[
f(x)=
\begin{cases}
\frac{x^2-1}{x-1},&x\ne1,\\
100,&x=1.
\end{cases}
\]

For \(x\ne1\), we simplify:

\[
\frac{x^2-1}{x-1}=x+1.
\]

Therefore:

\[
\lim_{x\to1}f(x)=2,
\]

even though \(f(1)=100\).

## 10. Left-hand and right-hand limits

A two-sided limit at \(a\) considers values of \(x\) approaching \(a\) from both sides. We can also consider each side separately.

**Left-hand limit:**

\[
\lim_{x\to a^-}f(x)=L
\]

if \(f(x)\) approaches \(L\) as \(x<a\) approaches \(a\).

**Right-hand limit:**

\[
\lim_{x\to a^+}f(x)=L
\]

if \(f(x)\) approaches \(L\) as \(x>a\) approaches \(a\).

When the domain is an interval, the one-sided epsilon–delta definitions respectively use:

\[
0<a-x<\delta
\]

or:

\[
0<x-a<\delta.
\]

### Step function example

Consider:

\[
f(x)=
\begin{cases}
-1,&x<0,\\
1,&x\ge0.
\end{cases}
\]

As \(x\to0^-\), \(f(x)=-1\); as \(x\to0^+\), \(f(x)=1\). The two one-sided limits differ, so the two-sided limit at 0 does not exist.

## 11. Condition for existence of a two-sided limit

If \(a\) is an interior point of the domain and both one-sided limits exist and are finite, then:

\[
\boxed{\lim_{x\to a}f(x)=L
\iff
\lim_{x\to a^-}f(x)
=\lim_{x\to a^+}f(x)=L.}
\]

If the two one-sided limits differ, the two-sided limit does not exist.

For example, the function:

\[
f(x)=|x|
\]

has:

\[
\lim_{x\to0^-}|x|=0,\qquad
\lim_{x\to0^+}|x|=0.
\]

Therefore \(\lim_{x\to0}|x|=0\).

At an endpoint of the domain, usually only the one-sided limit from inside the domain is considered.

## 12. Sequential criterion for function limits

One way to test a function limit is to use input sequences.

**Sequential criterion (Heine):** if \(a\) is a limit point (accumulation point) of the domain, then:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

if and only if for every sequence \((x_n)\) in the domain satisfying:

\[
x_n\ne a,\qquad x_n\to a,
\]

we have:

\[
f(x_n)\to L.
\]

This criterion connects function limits with sequence limits. It is especially useful for proving that a limit does not exist: one only needs to find two sequences both approaching \(a\) whose images have different limits, or one sequence whose image sequence does not converge.

### Example proving non-existence of a limit

Consider:

\[
f(x)=\sin\left(\frac1x\right),\qquad x\ne0.
\]

Choose:

\[
x_n=\frac1{\frac{\pi}{2}+2\pi n},
\qquad
y_n=\frac1{\frac{3\pi}{2}+2\pi n}.
\]

Both sequences approach 0, yet:

\[
f(x_n)=1,\qquad f(y_n)=-1.
\]

Since the two image sequences have different limits, \(\lim_{x\to0}\sin(1/x)\) does not exist.

## 13. Basic limit theorems

Suppose:

\[
\lim_{x\to a}f(x)=L,\qquad
\lim_{x\to a}g(x)=M.
\]

When the expressions are defined in the neighborhood under consideration, we have the following rules:

### Constant and identity limits

\[
\lim_{x\to a}c=c,\qquad
\lim_{x\to a}x=a.
\]

### Sum and difference

\[
\boxed{\lim_{x\to a}(f(x)\pm g(x))=L\pm M.}
\]

### Constant multiple

\[
\boxed{\lim_{x\to a}cf(x)=cL.}
\]

### Product

\[
\boxed{\lim_{x\to a}f(x)g(x)=LM.}
\]

### Quotient

If \(M\ne0\) and the denominator is nonzero in a sufficiently small punctured neighborhood:

\[
\boxed{\lim_{x\to a}\frac{f(x)}{g(x)}=\frac{L}{M}.}
\]

### Positive integer power

\[
\lim_{x\to a}f(x)^k=L^k,\qquad k\in\mathbb N.
\]

### nth root

For even-index roots, the expressions must lie in the domain and have an appropriate limit:

\[
\lim_{x\to a}\sqrt[n]{f(x)}=\sqrt[n]{L}
\]

when \(n\) is even, \(f(x)\ge0\) on the domain considered, and \(L\ge0\). For odd-index roots, the root function is continuous on the entire real line.

Similar rules hold for sequence limits.

## 14. Composite functions and the limit theorem

If:

\[
\lim_{x\to a}g(x)=b
\]

and \(f\) is continuous at \(b\), then:

\[
\boxed{\lim_{x\to a}f(g(x))=f(b).}
\]

This is what justifies direct substitution in many problems. For instance, polynomials, trigonometric functions, exponential functions, and logarithmic functions are continuous on their domains, so continuity can be used to evaluate limits of composite functions.

Example:

\[
\lim_{x\to1}\sqrt{3x+1}
=\sqrt{3(1)+1}=2.
\]

Direct substitution is valid because the inner expression approaches 4 and the square root is continuous at 4.

## 15. Squeeze theorem

If there exists a punctured neighborhood of \(a\) such that:

\[
f(x)\le g(x)\le h(x),
\]

and:

\[
\lim_{x\to a}f(x)
=\lim_{x\to a}h(x)=L,
\]

then:

\[
\boxed{\lim_{x\to a}g(x)=L.}
\]

The squeeze theorem also holds for sequences: if from a sufficiently large index onward \(a_n\le b_n\le c_n\), and the two outer sequences both approach \(L\), then the middle sequence also approaches \(L\).

### Example: limit of \(x\sin(1/x)\)

Since:

\[
-1\le\sin(1/x)\le1,
\]

we have:

\[
-|x|\le x\sin(1/x)\le|x|.
\]

As \(x\to0\), both bounds approach 0. By the squeeze theorem:

\[
\boxed{\lim_{x\to0}x\sin(1/x)=0.}
\]

### Fundamental trigonometric limit

When the angle is measured in radians:

\[
\boxed{\lim_{x\to0}\frac{\sin x}{x}=1.}
\]

A standard geometric proof uses the inequality:

\[
\cos x\le\frac{\sin x}{x}\le1
\]

for \(0<x<\pi/2\), then applies the evenness of \(\sin x/x\) to address the negative side. Since \(\cos x\to1\), the squeeze theorem gives a limit of 1.

## 16. Limits of sequences using algebraic rules

If:

\[
\lim_{n\to\infty}a_n=A,\qquad
\lim_{n\to\infty}b_n=B,
\]

then:

\[
\lim(a_n\pm b_n)=A\pm B,
\]

\[
\lim(a_nb_n)=AB,
\]

and if \(B\ne0\), the denominator is nonzero from a sufficiently large index onward:

\[
\lim\frac{a_n}{b_n}=\frac AB.
\]

These rules allow computing many limits by algebraic manipulation.

### Example: rational expression

\[
\lim_{n\to\infty}\frac{3n^2-2n+1}{n^2+4}
=\lim_{n\to\infty}
\frac{3-\frac2n+\frac1{n^2}}
{1+\frac4{n^2}}
=3.
\]

We divide both numerator and denominator by the highest power \(n^2\); terms containing \(1/n\) or \(1/n^2\) approach 0.

## 17. Limits of functions as x approaches infinity

We write:

\[
\lim_{x\to+\infty}f(x)=L
\]

if for every \(\varepsilon>0\), there exists \(R>0\) such that:

\[
x>R\Rightarrow |f(x)-L|<\varepsilon.
\]

Similarly, \(x\to-\infty\) considers negative values of sufficiently large magnitude.

Example:

\[
\lim_{x\to+\infty}\frac{2x+1}{x}=2,
\]

because:

\[
\frac{2x+1}{x}=2+\frac1x
\]

and \(1/x\to0\).

If a finite limit \(L\) exists as \(x\to+\infty\), the line \(y=L\) is a horizontal asymptote toward \(+\infty\). There may be two different horizontal asymptotes at the two infinities.

## 18. Infinite limits of functions and vertical asymptotes

We write:

\[
\lim_{x\to a}f(x)=+\infty
\]

if for every \(M>0\), there exists \(\delta>0\) such that:

\[
0<|x-a|<\delta\Rightarrow f(x)>M.
\]

A limit equal to \(-\infty\) is defined similarly with \(f(x)<-M\).

If at least one one-sided limit of the function at \(a\) is \(+\infty\) or \(-\infty\), the line \(x=a\) is commonly called a vertical asymptote of the graph.

Example:

\[
\lim_{x\to0^+}\frac1x=+\infty,
\qquad
\lim_{x\to0^-}\frac1x=-\infty.
\]

Therefore \(x=0\) is a vertical asymptote of the graph \(y=1/x\), even though the two-sided limit in the sense of a single infinite value does not exist.

## 19. Rules for comparing growth rates of polynomials and rational functions

For a polynomial:

\[
P(x)=a_nx^n+\cdots+a_1x+a_0,\qquad a_n\ne0,
\]

we have:

\[
\lim_{x\to+\infty}\frac{P(x)}{x^n}=a_n.
\]

The highest-degree term dominates the behavior when \(x\) is large.

For a rational function \(P(x)/Q(x)\), where the degree of the numerator is \(m\) and the degree of the denominator is \(n\):

- If \(m<n\), the limit as \(x\to\pm\infty\) equals 0.
- If \(m=n\), the limit equals the ratio of the leading coefficients.
- If \(m>n\), the magnitude usually grows without bound; one needs to examine the sign and perform polynomial division to determine the signed limit or oblique asymptote.

Example:

\[
\lim_{x\to\infty}\frac{5x^2+1}{2x^2-3}
=\frac52.
\]

This is one way to find horizontal asymptotes for rational functions.

## 20. Some commonly used standard limits

The following limits appear frequently in calculus:

### Geometric power sequences

For a real number \(r\):

\[
\lim_{n\to\infty}r^n=
\begin{cases}
0,&|r|<1,\\
1,&r=1,\\
\text{does not converge},&r=-1,\\
\text{no finite limit},&|r|>1.
\end{cases}
\]

When \(|r|>1\), if \(r>1\) then the sequence approaches \(+\infty\); if \(r<-1\), the sign alternates and the magnitude grows without bound.

### Limit defining the number e

\[
\boxed{\lim_{n\to\infty}\left(1+\frac1n\right)^n=e.}
\]

This limit is an equivalent definition of the constant \(e\), the base of the natural logarithm.

### Logarithmic and exponential limits

For \(a>0\):

\[
\lim_{x\to0}\frac{e^{ax}-1}{x}=a.
\]

For \(x\to0\) and \(1+x>0\):

\[
\lim_{x\to0}\frac{\ln(1+x)}x=1.
\]

### Trigonometric limits

When \(x\) is measured in radians:

\[
\lim_{x\to0}\frac{\sin x}{x}=1,
\qquad
\lim_{x\to0}\frac{1-\cos x}{x^2}=\frac12.
\]

One must not use the formula \(\sin x/x\to1\) if the angle is measured in degrees without unit conversion.

## 21. Indeterminate forms and how to handle them

Upon direct substitution into an expression, forms sometimes appear that do not provide enough information to conclude:

- \(0/0\)
- \(\infty/\infty\)
- \(0\cdot\infty\)
- \(\infty-\infty\)
- \(1^\infty\), \(0^0\), \(\infty^0\)

These are **indeterminate forms**. They are not limit values; each expression must be transformed or analyzed further.

Common techniques at the introductory level:

1. Factoring and canceling under the condition that the denominator is nonzero in a punctured neighborhood.
2. Finding a common denominator or multiplying by the conjugate for expressions containing radicals.
3. Dividing numerator and denominator by the highest power when the variable approaches infinity.
4. Using the squeeze theorem.
5. Using known standard limits.

### Example of the \(0/0\) form

\[
\lim_{x\to1}\frac{x^2-1}{x-1}
=\lim_{x\to1}\frac{(x-1)(x+1)}{x-1}
=2.
\]

The cancellation is only used for \(x\ne1\), consistent with the domain considered by the limit.

### Example of multiplying by the conjugate

\[
\begin{aligned}
\lim_{x\to0}\frac{\sqrt{1+x}-1}{x}
&=\lim_{x\to0}
\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{x(\sqrt{1+x}+1)}\\
&=\lim_{x\to0}\frac1{\sqrt{1+x}+1}\\
&=\frac12.
\end{aligned}
\]

## 22. Relationship between limits and continuity

A function \(f\) is continuous at \(a\) if:

1. \(f(a)\) is defined.
2. \(\lim_{x\to a}f(x)\) exists and is finite.
3. The limit equals the function value:

\[
\boxed{\lim_{x\to a}f(x)=f(a).}
\]

Thus, continuity connects neighborhood behavior with the value right at the point. A function that has a limit at \(a\) but whose \(f(a)\) is undefined or differs from the limit is not continuous there.

Example:

\[
f(x)=
\begin{cases}
\frac{x^2-1}{x-1},&x\ne1,\\
2,&x=1
\end{cases}
\]

is continuous at 1 because the limit equals 2 and \(f(1)=2\). If we change \(f(1)=100\), the limit still equals 2, but the function is not continuous at 1.

Limits are the foundational concept for defining continuity; subsequently, derivatives are also constructed from the limit of a difference quotient.

## 23. Application: convergence of numerical iterations

Many algorithms produce a sequence of approximations:

\[
x_0,x_1,x_2,\ldots
\]

We want:

\[
\lim_{n\to\infty}x_n=x^*,
\]

where \(x^*\) is the root or value sought.

For example, simple fixed-point iteration has the form:

\[
x_{n+1}=g(x_n).
\]

If the sequence converges to \(x^*\) and \(g\) is continuous at \(x^*\), taking the limit of both sides gives:

\[
x^*=g(x^*).
\]

This is the fixed-point condition. However, the existence of a fixed point does not automatically guarantee that the iterative sequence converges; additional conditions on the function \(g\), the initialization domain, or the contraction rate are needed.

A common sufficient condition is that \(g\) is a contraction mapping on an appropriate closed domain: there exists \(0\le q<1\) such that:

\[
|g(x)-g(y)|\le q|x-y|.
\]

When the hypotheses of the Banach fixed-point theorem are satisfied, the iteration converges to the unique fixed point in that domain.

## 24. Checking limits numerically and with Python code

Evaluating at points increasingly close to a point can help form conjectures, but it **does not replace a limit proof**. A finite number of trials cannot confirm the condition “for every epsilon, there exists delta” or “from some N onward.”

Example of checking the sequence \(a_n=n/(n+1)\):

~~~python
def sequence_value(n):
    return n / (n + 1)

for n in [1, 2, 5, 10, 100, 1000]:
    print(n, sequence_value(n))
~~~

The values approach 1. The exact proof is based on:

\[
|a_n-1|=\frac1{n+1}\to0.
\]

Example of examining the function \(f(x)=(x^2-1)/(x-1)\) near 1:

~~~python
def f(x):
    return (x * x - 1) / (x - 1)

for x in [0.9, 0.99, 1.01, 1.1]:
    print(x, f(x))
~~~

The results are all close to 2. Algebraically, for \(x\ne1\), the function equals \(x+1\), so the limit equals 2.

## 25. Common mistakes

**Confusing the function value at a point with the limit.** The limit only examines points near \(a\), not necessarily \(f(a)\).

**Forgetting the condition \(0<|x-a|\).** The definition of a limit ignores the point \(a\) itself; the function value there may not exist.

**Testing only one sequence to conclude a function limit.** The sequential criterion requires every valid sequence to give the same limit. To prove non-existence, two sequences whose images approach two different limits are enough.

**Assuming an oscillating sequence definitely diverges.** A sequence can alternate in sign and still converge, such as \((-1)^n/n\to0\).

**Reversing an inequality direction incorrectly.** When multiplying or dividing an inequality by a negative number, the direction must be flipped.

**Using the quotient rule when the denominator's limit is 0.** The quotient rule requires the denominator's limit to be nonzero. The \(0/0\) case is an indeterminate form and must be handled separately.

**Treating \(0/0\) as equal to 0.** That is not a result; expressions of the form \(0/0\) can have a limit equal to 0, a nonzero number, infinity, or not exist.

**Using the squeeze theorem without two bounds having the same limit.** One must prove the inequalities in a neighborhood or from a sufficiently large index, and the two bounds must share the same limit.

**Confusing an infinite limit with a finite limit.** \(f(x)\to+\infty\) describes unbounded growth, not convergence to a real number.

**Forgetting radian units in standard trigonometric limits.** The formula \(\sin x/x\to1\) uses \(x\) in radians.

**Relying on a few numerical values to assert a limit.** Numerical calculation is a tool for exploration and verification, not a substitute for a general proof.

## 26. Workflow for solving limit problems

1. **Identify the object:** limit of a sequence or a function; finite point, one-sided, or infinity.
2. **Check the domain:** determine in what neighborhood the expression is defined and whether one-sided limits are needed.
3. **Try direct rules:** use the sum, difference, product, and quotient theorems when their conditions are met.
4. **Recognize indeterminate forms:** if \(0/0\), \(\infty/\infty\), or another form appears, do not conclude immediately.
5. **Choose a tool:** factoring, conjugates, dividing by the highest power, squeeze theorem, or standard limits.
6. **For epsilon proofs:** express the deviation in terms of \(\varepsilon\), and find an appropriate threshold \(N\) or radius \(\delta\).
7. **Check both sides:** when evaluating a two-sided limit, compute left-hand and right-hand limits if needed.
8. **Check the result:** verify signs, range, units, and behavior of the expression.
9. **Interpret:** state clearly whether the result is a finite limit, an infinite limit, or a limit that does not exist.

## 27. Self-check

1. State the epsilon–N definition for a sequence \(a_n\to L\).
2. Prove \(\lim_{n\to\infty}1/n=0\).
3. Does the sequence \((-1)^n\) converge? Why?
4. State the epsilon–delta definition for \(\lim_{x\to a}f(x)=L\).
5. Find \(\lim_{x\to2}(5x-1)\).
6. Why does changing \(f(a)\) not necessarily change the limit at \(a\)?
7. When does a two-sided limit exist in terms of one-sided limits?
8. State the sequential criterion for function limits.
9. Compute \(\lim_{x\to1}(x^2-1)/(x-1)\).
10. Compute \(\lim_{n\to\infty}(3n^2+n)/(n^2-4)\).
11. State the squeeze theorem.
12. Compute \(\lim_{x\to0}x\sin(1/x)\).
13. Distinguish between the limits \(f(x)\to L\) and \(f(x)\to+\infty\).
14. If \(g\) is continuous at \(b\) and \(g(x)\to b\) as \(x\to a\), what is the limit of \(f(g(x))\) when \(f\) is continuous at \(b\)?
15. State the necessary condition to use the quotient limit rule.

**Answer hints:**

1. For every \(\varepsilon>0\), there exists \(N\) such that \(n\ge N\Rightarrow |a_n-L|<\varepsilon\).
2. Choose \(N>1/\varepsilon\); when \(n\ge N\), \(1/n<\varepsilon\).
3. No. The sequence alternates between -1 and 1 and does not approach a single value.
4. For every \(\varepsilon>0\), there exists \(\delta>0\) such that \(0<|x-a|<\delta\Rightarrow |f(x)-L|<\varepsilon\).
5. \(5(2)-1=9\).
6. The limit depends only on the behavior of the function in a punctured neighborhood around the point.
7. When both one-sided limits exist and are equal.
8. Every sequence \(x_n\ne a\) in the domain with \(x_n\to a\) must satisfy \(f(x_n)\to L\).
9. Simplify to \(x+1\) for \(x\ne1\), giving 2.
10. Divide numerator and denominator by \(n^2\), giving 3.
11. If \(f\le g\le h\) and the two outer functions have the same limit \(L\), then the middle function also has limit \(L\).
12. Since \(-|x|\le x\sin(1/x)\le|x|\), the result is 0.
13. A finite limit requires values to approach a real number; a \(+\infty\) limit means exceeding every positive threshold from a sufficiently close or sufficiently large point onward.
14. \(f(b)\).
15. The limit of the denominator must be nonzero and the denominator must be nonzero in the considered neighborhood sufficiently close to the limit point.

## Conclusion

Limits of sequences are precisely described by the epsilon–N definition; limits of functions are described by the epsilon–delta definition. The two concepts are connected via the sequential criterion. One-sided limits determine the existence of a two-sided limit; algebraic rules and the squeeze theorem help compute many limits without returning to the definition each time. Infinite limits describe unbounded growth, whereas limits as the variable approaches infinity describe far-field behavior. Continuity is defined by having the limit at a point equal the function value at that point. When proving or computing, one should check the domain, the hypotheses of each theorem, and distinguish finite and infinite results from the case where a limit does not exist. This is the foundation for subsequent concepts in calculus and for analyzing convergence in algorithms.
