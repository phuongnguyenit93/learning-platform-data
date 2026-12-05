# Strict asymptotic growth with little-o and little-omega

When analyzing algorithms, the notations \(O\), \(\Omega\), and \(\Theta\) describe upper bounds, lower bounds, and tight growth orders. However, they do not fully express a commonly asked question: does one function grow **strictly slower** than another function, or **strictly faster**?

Two small asymptotic notations address that question:

- \(f(n)=o(g(n))\), read as "\(f\) is little-o of \(g\)", means \(f\) grows slower than \(g\) in the sense that the ratio \(f/g\) approaches 0.
- \(f(n)=\omega(g(n))\), read as "\(f\) is little-omega of \(g\)", means \(f\) grows faster than \(g\) in the sense that the ratio \(f/g\) grows without bound.

These two notations express strict growth relationships. They help distinguish an algorithm whose cost is of the same order as \(n^2\) from an algorithm that genuinely grows slower than quadratic, or determine whether a function far exceeds \(n\log n\) when the input size is large.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, where learners develop the ability to analyze algorithm growth using mathematical notation. We will establish the formal definitions, connect them to limits, compare them with \(O,\Omega,\Theta\), prove common rules, and apply them to complexity analysis.

## 1. Context: comparing growth rates

Let \(f(n)\) and \(g(n)\) be two functions, usually representing the running time, memory, or operation count of an algorithm in terms of input size \(n\).

Example:

\[
f(n)=3n+10,\qquad g(n)=n^2
\]

When \(n\) is large, the term \(3n+10\) is much smaller than \(n^2\). The ratio of the two functions is:

\[
\frac{f(n)}{g(n)}
=\frac{3n+10}{n^2}
=\frac3n+\frac{10}{n^2}
\]

As \(n\to\infty\), this ratio approaches 0. Therefore \(f\) grows strictly slower than \(g\), and we write:

\[
3n+10=o(n^2)
\]

Conversely, if:

\[
f(n)=n^3,\qquad g(n)=n^2
\]

then:

\[
\frac{f(n)}{g(n)}=n\to\infty
\]

Therefore:

\[
n^3=\omega(n^2)
\]

The key point is comparing the **ratio** between two functions as the input approaches infinity, rather than merely comparing values at a few specific sizes.

## 2. Conditions and domain

In algorithm analysis, cost functions are usually non-negative. To state definitions cleanly and avoid division by 0, this lesson assumes:

- \(f(n)\) and \(g(n)\) are non-negative from some threshold onward.
- \(g(n)>0\) for all sufficiently large \(n\).
- \(n\) is a positive integer and limits are considered as \(n\to\infty\).

The definitions can also be written for real-valued or signed functions using absolute values. In the remainder, we use the non-negative convention appropriate for algorithm cost functions.

A finite number of initial values of a function do not affect asymptotic relationships. If two functions differ only on a finite number of inputs, they still have the same \(o\), \(\omega\), \(O\), \(\Omega\), and \(\Theta\) relationships.

## 3. Definition of little-o

We say:

\[
\boxed{f(n)=o(g(n))}
\]

if for every constant \(c>0\), there exists \(n_0\) such that:

\[
0\le f(n)<c\,g(n)
\qquad\text{for all }n\ge n_0
\]

In other words, no matter how small a positive ratio is chosen, eventually \(f(n)\) becomes smaller than that ratio times \(g(n)\).

The definition above is equivalent to the limit:

\[
\boxed{
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
}
\]

When the ratio approaches 0, \(f\) becomes negligible relative to \(g\) in terms of growth.

### 3.1. Example: linear is little-o of quadratic

Let:

\[
f(n)=5n+7,\qquad g(n)=n^2
\]

We have:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{5n+7}{n^2}
&=\lim_{n\to\infty}
\left(\frac5n+\frac7{n^2}\right)\\
&=0
\end{aligned}
\]

Thus:

\[
5n+7=o(n^2)
\]

This is a stronger conclusion than saying \(5n+7=O(n^2)\): it states that the ratio of linear cost to quadratic cost approaches 0.

### 3.2. Example: logarithm is little-o of every positive power

For every constant \(\alpha>0\):

\[
\boxed{\log n=o(n^\alpha)}
\]

This can be proved using natural logarithms. Let \(t=\ln n\); as \(n\to\infty\), \(t\to\infty\):

\[
\frac{\ln n}{n^\alpha}
=\frac{t}{e^{\alpha t}}
\]

Since the series expansion of the exponential function has non-negative terms for \(t>0\):

\[
e^{\alpha t}\ge\frac{(\alpha t)^2}{2}
\]

we obtain:

\[
0\le\frac{t}{e^{\alpha t}}
\le\frac{2}{\alpha^2t}\to0
\]

Hence \(\ln n=o(n^\alpha)\). The logarithm base does not affect the conclusion because logarithms of different bases differ only by a multiplicative constant.

Concrete examples:

\[
\log n=o(\sqrt n),\qquad
\log n=o(n),\qquad
\log n=o(n^{10})
\]

### 3.3. Example: lower-degree polynomial is little-o of higher-degree polynomial

For \(0\le a<b\):

\[
\frac{n^a}{n^b}
=\frac1{n^{b-a}}\to0
\]

Therefore:

\[
\boxed{n^a=o(n^b)}
\]

Examples:

\[
n=o(n^2),\qquad
n^2=o(n^3),\qquad
n^{10}=o(n^{11})
\]

This conclusion still holds when the functions are multiplied by positive constants.

### 3.4. Example: polynomial is little-o of exponential

For \(c>1\) and a fixed integer \(k\ge0\):

\[
\boxed{n^k=o(c^n)}
\]

Consider the logarithm of the ratio:

\[
\ln\left(\frac{n^k}{c^n}\right)
=k\ln n-n\ln c
\]

Since \(\ln n/n\to0\) and \(\ln c>0\), the expression above approaches \(-\infty\). Therefore:

\[
\frac{n^k}{c^n}\to0
\]

It follows that every fixed-degree polynomial grows slower than an exponential function with base greater than 1.

## 4. Definition of little-omega

We say:

\[
\boxed{f(n)=\omega(g(n))}
\]

if for every constant \(c>0\), there exists \(n_0\) such that:

\[
f(n)>c\,g(n)
\qquad\text{for all }n\ge n_0
\]

In other words, no matter how large a positive factor is chosen, eventually \(f(n)\) becomes larger than that factor times \(g(n)\).

Equivalent definition via limit:

\[
\boxed{
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
}
\]

When the ratio grows without bound, \(f\) grows strictly faster than \(g\).

### 4.1. Example: cubic is little-omega of quadratic

Let:

\[
f(n)=n^3,\qquad g(n)=n^2
\]

We have:

\[
\frac{f(n)}{g(n)}=n\to+\infty
\]

Thus:

\[
n^3=\omega(n^2)
\]

### 4.2. Example: quadratic is little-omega of \(n\log n\)

Consider:

\[
\frac{n^2}{n\log n}
=\frac{n}{\log n}
\]

Since \(\log n=o(n)\), the ratio \(n/\log n\) approaches \(+\infty\). Therefore:

\[
\boxed{n^2=\omega(n\log n)}
\]

This indicates that an algorithm with quadratic cost grows strictly faster than an algorithm with \(n\log n\) cost.

### 4.3. Little-omega does not mean exponential growth

Consider:

\[
f(n)=n^{3/2},\qquad g(n)=n\log n
\]

We have:

\[
\frac{f(n)}{g(n)}
=\frac{\sqrt n}{\log n}\to+\infty
\]

so:

\[
n^{3/2}=\omega(n\log n)
\]

However, \(n^{3/2}\) is still a polynomial function and:

\[
n^{3/2}=O(n^2)
\]

Therefore, little-omega only means growing strictly faster than the reference function under consideration; it does not mean growing faster than every polynomial or being exponential.

## 5. Definitions via quantifiers: understanding strictness

You can remember the two definitions by looking at the quantifier "for all \(c>0\)".

| Notation | Eventual condition | Interpretation |
|---|---|---|
| \(f=o(g)\) | \(f(n)<c\,g(n)\) for all \(c>0\) | \(f\) is smaller than every positive ratio of \(g\) when \(n\) is sufficiently large |
| \(f=\omega(g)\) | \(f(n)>c\,g(n)\) for all \(c>0\) | \(f\) is larger than every fixed positive multiple of \(g\) when \(n\) is sufficiently large |

The difference between "some constant" and "all constants" is very important.

For example, \(f(n)=3n\) is always smaller than \(4n\), so \(f=O(n)\). Yet \(3n\) is not smaller than \(0.1n\) when \(n\) is large. Therefore \(3n\ne o(n)\).

Similarly, \(3n\) is larger than \(2n\), yet not larger than \(4n\). Hence \(3n\ne\omega(n)\).

## 6. Comparison with Big-O, Big-Omega, and Theta

The three common asymptotic notations are defined as:

\[
f(n)=O(g(n))
\]

if there exists \(C>0\) such that \(f(n)\le Cg(n)\) for all sufficiently large \(n\).

\[
f(n)=\Omega(g(n))
\]

if there exists \(c>0\) such that \(f(n)\ge cg(n)\) for all sufficiently large \(n\).

\[
f(n)=\Theta(g(n))
\]

if there exist \(c_1,c_2>0\) such that:

\[
c_1g(n)\le f(n)\le c_2g(n)
\]

for all sufficiently large \(n\).

Little-o and little-omega use a stronger condition: the inequality must hold for **all** positive constants beyond an appropriate threshold.

Implied relations:

\[
\boxed{f=o(g)\Rightarrow f=O(g)}
\]

\[
\boxed{f=\omega(g)\Rightarrow f=\Omega(g)}
\]

However, the converse does not hold.

### 6.1. Example showing Big-O does not imply little-o

For:

\[
f(n)=7n^2,\qquad g(n)=n^2
\]

we have:

\[
f(n)=O(g(n))
\]

yet:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=7\ne0
\]

so \(f\ne o(g)\). In fact, \(f=\Theta(g)\).

### 6.2. Example showing Big-Omega does not imply little-omega

With the same two functions:

\[
f(n)=7n^2,\qquad g(n)=n^2
\]

we have \(f=\Omega(g)\), yet the ratio equals 7 rather than approaching infinity. Therefore \(f\ne\omega(g)\).

### 6.3. General comparison table

| Notation | Ratio \(f(n)/g(n)\) | Meaning |
|---|---|---|
| \(f=O(g)\) | Bounded above by a constant | Grows no faster than \(g\) up to a fixed factor |
| \(f=\Omega(g)\) | Bounded below by a positive constant | No smaller than \(g\) up to a fixed factor |
| \(f=\Theta(g)\) | Bounded above and below by positive constants | Same growth order |
| \(f=o(g)\) | Approaches 0 | Grows strictly slower than \(g\) |
| \(f=\omega(g)\) | Approaches \(+\infty\) | Grows strictly faster than \(g\) |

A helpful way to remember:

- Lowercase \(o\) and \(\omega\) describe strict relationships by ratio.
- Uppercase \(O\) and \(\Omega\) only require the existence of one bounding constant.
- \(\Theta\) combines upper and lower bounds of the same order.

## 7. Classifying by limit of the ratio

If the limit:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}
\]

exists, we can classify quickly:

| Limit value | Conclusion |
|---|---|
| \(L=0\) | \(f=o(g)\) |
| \(0<L<+\infty\) | \(f=\Theta(g)\) |
| \(L=+\infty\) | \(f=\omega(g)\) |

Examples:

**Case 1:**

\[
\lim_{n\to\infty}\frac{n\log n}{n^2}
=\lim_{n\to\infty}\frac{\log n}{n}=0
\]

so \(n\log n=o(n^2)\).

**Case 2:**

\[
\lim_{n\to\infty}\frac{4n^2+3n}{n^2}=4
\]

so \(4n^2+3n=\Theta(n^2)\).

**Case 3:**

\[
\lim_{n\to\infty}\frac{n^3+2n}{n^2}
=\lim_{n\to\infty}\left(n+\frac2n\right)
=+\infty
\]

so \(n^3+2n=\omega(n^2)\).

If the limit does not exist or does not fall into the three forms above, this table cannot be used to draw a conclusion. We must return to the definition or find bounds directly.

## 8. When the ratio limit does not exist

A ratio without a limit may still indicate some \(O\) or \(\Omega\) relationship, though it does not necessarily allow concluding little-o or little-omega.

Consider:

\[
f(n)=
\begin{cases}
n,&n\text{ even}\\
2n,&n\text{ odd}
\end{cases},
\qquad g(n)=n
\]

When \(n\) is even, the ratio \(f(n)/g(n)=1\); when \(n\) is odd, the ratio equals 2. Since the ratio neither approaches 0 nor approaches infinity, we have \(f\ne o(g)\) and \(f\ne\omega(g)\). However:

\[
1\le\frac{f(n)}{g(n)}\le2
\]

for all \(n\), so \(f=\Theta(g)\). This example shows that \(\Theta\) does not require the ratio to converge to a constant; it only needs the ratio to be bounded above and below by positive constants.

Another example:

\[
h(n)=
\begin{cases}
n^2,&n\text{ even}\\
1,&n\text{ odd}
\end{cases}
,\qquad g(n)=n
\]

The ratio \(h/g\) equals \(n\) on even indices and \(1/n\) on odd indices. It is neither bounded above nor bounded below by a positive constant. Hence \(h\) does not belong to \(O(n)\), does not belong to \(\Omega(n)\), and also does not belong to \(o(n)\) or \(\omega(n)\).

## 9. Common algebraic rules

The following rules assume the functions are non-negative and the relevant denominators are positive when \(n\) is sufficiently large.

### 9.1. Duality between little-o and little-omega

\[
\boxed{f=o(g)\iff g=\omega(f)}
\]

By the quantifier definition, this relation still holds even when \(f\) can equal 0 at some indices: if \(f=o(g)\), then for every \(c>0\), eventually \(f(n)<g(n)/c\), i.e., \(g(n)>c f(n)\). If \(f\) is eventually positive, one can also view it directly via the reciprocal ratio \(g/f\to+\infty\).

Interpretation: if \(f\) is strictly smaller than \(g\), then \(g\) is strictly larger than \(f\).

### 9.2. Relationship with Big-O and Big-Omega

\[
f=o(g)\Rightarrow f=O(g)
\]

\[
f=\omega(g)\Rightarrow f=\Omega(g)
\]

Conversely, \(f=O(g)\) does not guarantee \(f=o(g)\), and \(f=\Omega(g)\) does not guarantee \(f=\omega(g)\).

### 9.3. Transitivity

If:

\[
f=o(g),\qquad g=o(h)
\]

then:

\[
f=o(h)
\]

Indeed:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}\to0\cdot0=0
\]

Similarly, if \(f=o(g)\) and \(g=O(h)\), then \(f=o(h)\). If \(f=O(g)\) and \(g=o(h)\), then we also have \(f=o(h)\).

For little-omega, if \(f=\omega(g)\) and \(g=\omega(h)\), then \(f=\omega(h)\), because:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}\to+\infty
\]

### 9.4. Adding little-o functions

If:

\[
f=o(h),\qquad g=o(h)
\]

then:

\[
f+g=o(h)
\]

Because:

\[
\frac{f+g}{h}=\frac fh+\frac gh\to0+0=0
\]

A finite sum of functions that are all little-o of the same reference function has the same property.

### 9.5. Multiplying by a constant

For a fixed constant \(c\ge0\):

\[
f=o(g)\Rightarrow cf=o(g)
\]

if \(c\) is finite. A constant factor does not change whether the ratio approaches 0.

Similarly, if \(f=\omega(g)\) and \(c>0\), then \(cf=\omega(g)\).

### 9.6. Raising to a positive power

If \(f,g\) are eventually positive, \(f=o(g)\), and \(\alpha>0\), then:

\[
f^\alpha=o(g^\alpha)
\]

Because:

\[
\frac{f^\alpha}{g^\alpha}
=\left(\frac fg\right)^\alpha\to0
\]

Similarly, \(f=\omega(g)\) implies \(f^\alpha=\omega(g^\alpha)\).

## 10. Comparing growth function families

Common function families in algorithm analysis have the growth order:

\[
1
\prec
\log n
\prec
n^\alpha
\prec
n^\beta
\prec
c^n
\prec
n!
\]

with \(0<\alpha<\beta\) and \(c>1\). The notation \(f\prec g\) in this diagram means \(f=o(g)\).

Some representative relations:

\[
\log n=o(n^\alpha)\quad(\alpha>0)
\]

\[
n^\alpha=o(n^\beta)\quad(0\le\alpha<\beta)
\]

\[
n^k=o(c^n)\quad(k\ge0,\ c>1)
\]

\[
c^n=o(n!)\quad(\text{fixed }c>0)
\]

The last relation holds because:

\[
\frac{c^n}{n!}\to0
\]

This can be seen from the ratio of two consecutive terms:

\[
\frac{c^{n+1}/(n+1)!}{c^n/n!}
=\frac{c}{n+1}\to0
\]

From some threshold onward, this ratio is smaller than a constant \(q<1\), so the sequence \(c^n/n!\) is bounded by a decreasing geometric progression and approaches 0.

The growth hierarchy only makes sense when the parameters are fixed. For example, if \(k\) grows with \(n\), the conclusion \(n^k=o(c^n)\) no longer holds automatically.

## 11. Using L'Hôpital's rule when comparing continuous functions

In some problems, we can replace \(n\) with a real variable \(x\) and take the limit as \(x\to\infty\). If the ratio has an appropriate indeterminate form, L'Hôpital's rule can help evaluate the limit.

Example:

\[
\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
\]

has the form \(\infty/\infty\). Differentiate the numerator and denominator:

\[
\lim_{x\to\infty}
\frac{1/x}{\alpha x^{\alpha-1}}
=
\lim_{x\to\infty}\frac1{\alpha x^\alpha}
=0
\]

Hence:

\[
\ln n=o(n^\alpha)
\]

L'Hôpital's rule may only be applied when the conditions of the theorem are satisfied: the functions are differentiable on an appropriate neighborhood, the denominator has a nonzero derivative, and the limit of the ratio of derivatives exists or is infinite in an allowed form. One should not apply this rule merely upon seeing a fraction whose numerator and denominator both grow.

In algorithm analysis, proofs using inequalities are often easier to control and do not require extending a discrete function to a real variable. L'Hôpital's rule is a supplementary tool when the limit expression is suitable.

## 12. Applications in algorithm analysis

Little-o and little-omega are often used when we want to make a strict claim about efficiency or growth rate.

### 12.1. Proving an algorithm grows slower than quadratic

Suppose an algorithm has operation count:

\[
T(n)=12n\log n+4n
\]

We examine:

\[
\frac{T(n)}{n^2}
=\frac{12\log n}{n}+\frac4n
\to0
\]

Thus:

\[
\boxed{T(n)=o(n^2)}
\]

The result states that the algorithm has cost growing strictly slower than \(n^2\). We also deduce \(T(n)=O(n^2)\), yet little-o expresses more clearly that there is no fixed positive constant allowing \(T(n)\) to maintain a ratio at least equal to that constant relative to \(n^2\).

### 12.2. Proving a cost grows faster than \(n\log n\)

Suppose:

\[
T(n)=n^{3/2}+n
\]

Then:

\[
\frac{T(n)}{n\log n}
=\frac{\sqrt n}{\log n}+\frac1{\log n}
\to+\infty
\]

Therefore:

\[
\boxed{T(n)=\omega(n\log n)}
\]

The algorithm grows strictly faster than \(n\log n\), even though it may still lie under a larger bound such as \(O(n^2)\).

### 12.3. Comparing two algorithms

Suppose:

\[
T_A(n)=20n\log n+5n
\]

and:

\[
T_B(n)=n^{1.4}+100n
\]

Consider the ratio:

\[
\frac{T_A(n)}{T_B(n)}
\]

The dominant term in the numerator is \(n\log n\), while in the denominator it is \(n^{1.4}\). Because:

\[
\frac{n\log n}{n^{1.4}}
=\frac{\log n}{n^{0.4}}\to0
\]

we have:

\[
T_A=o(T_B)
\]

In terms of asymptotic growth, algorithm A has strictly smaller cost than algorithm B. This does not guarantee A is faster for all small input sizes, because constant factors and implementation overhead can still have practical effects.

### 12.4. Reading a complexity statement

If a document says:

\[
T(n)=o(n^2)
\]

we understand that:

\[
\lim_{n\to\infty}\frac{T(n)}{n^2}=0
\]

If a document says:

\[
T(n)=\omega(n\log n)
\]

we understand that:

\[
\lim_{n\to\infty}\frac{T(n)}{n\log n}=+\infty
\]

These statements compare the cost function with a specific benchmark. They do not by themselves determine an exact complexity class such as \(O(n\log n)\) or \(\Theta(n^2)\); additional bounds are needed if a tighter classification is desired.

## 13. Process for proving a little-o or little-omega relation

When you need to prove \(f=o(g)\) or \(f=\omega(g)\), you can follow this sequence:

1. **Identify the two functions:** clearly state \(f(n)\), \(g(n)\), and the domain of sufficiently large \(n\).
2. **Check the denominator:** ensure \(g(n)>0\) from some threshold onward.
3. **Form the ratio:** write \(f(n)/g(n)\).
4. **Simplify the expression:** divide by the highest power, split terms, or take logarithms if needed.
5. **Compute the limit:** find the limit as \(n\to\infty\).
6. **Conclude with the right notation:** limit 0 for little-o; limit \(+\infty\) for little-omega.
7. **If the limit does not exist:** do not jump to a conclusion; use the quantifier definition or find separate bounds.
8. **Distinguish from Big-O/Big-Omega:** a one-sided bound is not enough to prove a strict relationship.

Example, prove:

\[
4n\log n+9n=o(n^{3/2})
\]

We divide by \(n^{3/2}\):

\[
\frac{4n\log n+9n}{n^{3/2}}
=
\frac{4\log n}{\sqrt n}
+\frac9{\sqrt n}
\]

Both terms approach 0, so the limit of the sum equals 0. Hence the little-o relationship is concluded.

## 14. Common mistakes

1. **Confusing \(o\) with \(O\):** \(f=O(g)\) only requires a constant upper bound; \(f=o(g)\) requires the ratio to approach 0.
2. **Confusing \(\omega\) with \(\Omega\):** \(\Omega\) requires a fixed lower bound; \(\omega\) requires the ratio to approach infinity.
3. **Using a finite example to draw an asymptotic conclusion:** one must examine behavior as \(n\) approaches infinity.
4. **Forgetting the positive denominator condition:** the ratio \(f/g\) must be defined from some threshold onward.
5. **Concluding little-o from \(f(n)<g(n)\):** being smaller at every \(n\) is not enough; the ratio must approach 0.
6. **Concluding little-omega from \(f(n)>g(n)\):** being larger at every \(n\) is not enough; the ratio must grow without bound.
7. **Assuming little-omega must be exponential:** \(n^{3/2}=\omega(n\log n)\) is an example that grows faster yet is still polynomial.
8. **Assuming that if the ratio has no limit, comparison is impossible:** one can still prove \(O\), \(\Omega\), or other relationships via direct bounds.
9. **Ignoring constants and lower-order terms:** these components can affect practical values, though they usually do not change little-o/omega relationships once the dominant term is determined.
10. **Applying limit rules without checking conditions:** L'Hôpital's rule can only be used when the conditions of the theorem are satisfied.

## 15. Self-check exercises

**Exercise 1.** Determine the relationship between \(f(n)=4n+9\) and \(g(n)=n^2\).

**Answer:** 

\[
\lim_{n\to\infty}\frac{4n+9}{n^2}=0
\]

so \(f=o(g)\).

**Exercise 2.** Determine the relationship between \(f(n)=n^3+2n\) and \(g(n)=n^2\).

**Answer:**

\[
\lim_{n\to\infty}\frac{n^3+2n}{n^2}
=\lim_{n\to\infty}\left(n+\frac2n\right)
=+\infty
\]

so \(f=\omega(g)\).

**Exercise 3.** Can we conclude \(3n^2+5n=o(n^2)\)?

**Answer:** No. The ratio approaches 3, so \(3n^2+5n=\Theta(n^2)\).

**Exercise 4.** Prove \(n\log n=o(n^{1.2})\).

**Hint:** divide the ratio by \(n^{1.2}\), obtaining \(\log n/n^{0.2}\), then use the result \(\log n=o(n^\alpha)\) with \(\alpha=0.2\).

**Exercise 5.** If \(f=o(g)\), can we conclude \(g=\omega(f)\)?

**Answer:** Yes, by the duality relationship of the two notations, for eventually positive functions.

## Conclusion

Little-o notation describes a function growing strictly slower than a reference function:

\[
f=o(g)
\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Little-omega notation describes a function growing strictly faster:

\[
f=\omega(g)
\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
\]

They are stronger than the one-sided bounds \(O\) and \(\Omega\), while \(\Theta\) describes two functions of the same growth order. These relationships help prove that logarithms are smaller than every positive power, polynomials are smaller than exponentials, and compare algorithm costs strictly. When using them, form the ratio, check domain conditions, and evaluate the limit or prove directly from the definition; do not infer solely from one function being larger or smaller than another at some inputs.
