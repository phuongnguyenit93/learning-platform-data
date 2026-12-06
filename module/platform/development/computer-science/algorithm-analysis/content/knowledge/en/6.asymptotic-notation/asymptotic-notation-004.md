# Little-o, little-ω, and strictly smaller or larger growth

When analyzing algorithms, two functions may belong to the same asymptotic order yet still differ in growth rate. For instance, \(n^2\) and \(7n^2+4n\) both belong to \(\Theta(n^2)\), whereas \(n\log n\) grows slower than \(n^2\) in a stronger sense than merely saying it has an upper bound \(O(n^2)\). To express this strict difference, we use the notations \(o\) and \(\omega\).

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, asymptotic notations help describe time, memory, number of operations, and other resources as a function of input size. This lesson focuses on the quantitative definitions of \(o\) and \(\omega\), their relationships with \(O\), \(\Omega\), and \(\Theta\), how to use ratio limits for proofs, and how to interpret the results when comparing algorithms.

## 1. Reviewing cost functions and the domain under consideration

Let \(f(n)\) and \(g(n)\) be two functions describing cost as a function of input size \(n\). For example:

- \(f(n)\) may be the number of comparisons of algorithm A.
- \(g(n)\) may be the number of comparisons of algorithm B.
- A function may represent auxiliary memory, number of I/O block transfers, or total number of operations.

In most algorithm analyses, \(n\) is a non-negative integer and we are interested in behavior as \(n\to\infty\). Cost functions are usually non-negative. To use the ratio \(f(n)/g(n)\), we assume \(g(n)>0\) from a sufficiently large index onward. Initial small values do not change asymptotic relationships.

We also need to compare functions on the same parameter and in the same cost model. For example, one cannot directly conclude algorithm A is better than B solely from \(o\) if \(f\) counts word operations while \(g\) counts bytes transmitted over a network. First, the same quantity being compared must be specified.

## 2. Notation \(o\): strictly smaller growth

Given two functions that are non-negative from a sufficiently large index and \(g(n)>0\) on that domain, we say:

\[
f(n)=o(g(n))
\]

if for **every** constant \(c>0\), there exists an index \(n_0\) such that:

\[
0\le f(n)<c\,g(n)
\qquad\text{for all }n\ge n_0.
\]

The key point is that the statement must hold for every \(c>0\), no matter how small \(c\) is. When \(n\) is sufficiently large, \(f(n)\) eventually becomes smaller than every fixed positive multiple of \(g(n)\).

In other words, the ratio \(f(n)/g(n)\) approaches 0:

\[
f(n)=o(g(n))
\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,
\]

when the ratio limit is considered under the stated positivity conditions.

### 2.1. Intuitive meaning

If \(f(n)=o(g(n))\), then when the input size is sufficiently large, \(g(n)\) exceeds \(f(n)\) by a factor not bounded by any fixed constant. Not only is \(g\) slightly larger than \(f\); the ratio \(f/g\) also approaches 0.

Example:

\[
n=o(n\log n),
\]

because:

\[
\frac{n}{n\log n}=\frac1{\log n}\longrightarrow0.
\]

Similarly:

\[
n\log n=o(n^2),
\]

because:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0.
\]

### 2.2. Does not mean smaller at every input

The \(o\) notation is an asymptotic relation. It does not require \(f(n)<g(n)\) at every value of \(n\). For example, some initial terms of \(f\) may be larger than \(g\); as long as from an appropriate threshold onward, the ratio \(f/g\) approaches 0.

Example:

\[
f(n)=1000n,\qquad g(n)=n^2.
\]

For values of \(n\) smaller than 1000, \(f(n)\) can be larger than \(g(n)\). However:

\[
\frac{f(n)}{g(n)}=\frac{1000}{n}\longrightarrow0,
\]

so \(1000n=o(n^2)\).

## 3. Notation \(\omega\): strictly larger growth

The \(\omega\) notation is the dual of \(o\). Given two functions that are non-negative from a sufficiently large index and \(g(n)>0\), we say:

\[
f(n)=\omega(g(n))
\]

if for **every** constant \(c>0\), there exists \(n_0\) such that:

\[
f(n)>c\,g(n)
\qquad\text{for all }n\ge n_0.
\]

This means \(f(n)\) eventually becomes larger than every fixed positive multiple of \(g(n)\). When the ratio limit exists, the definition is equivalent to:

\[
f(n)=\omega(g(n))
\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.
\]

Example:

\[
n^2=\omega(n\log n),
\]

because:

\[
\frac{n^2}{n\log n}=\frac{n}{\log n}\longrightarrow+\infty.
\]

Another example:

\[
2^n=\omega(n^k)
\]

for every constant \(k>0\), because the exponential function grows faster than every polynomial of fixed degree.

### 3.1. Intuitive meaning

If \(f(n)=\omega(g(n))\), then \(f\) grows faster than \(g\) in the sense that the ratio \(f/g\) is not merely larger than a constant; it also exceeds every fixed constant when \(n\) is sufficiently large.

For example, \(n^3=\omega(n^2)\) because:

\[
\frac{n^3}{n^2}=n\longrightarrow+\infty.
\]

Conversely, \(n^2=o(n^3)\). The two statements describe the same relationship while swapping the positions of the two functions.

## 4. Duality relationship between \(o\) and \(\omega\)

For non-negative functions with positive denominators from a sufficiently large index:

\[
f(n)=o(g(n))
\quad\Longleftrightarrow\quad
g(n)=\omega(f(n)).
\]

This follows directly from:

\[
\frac{f(n)}{g(n)}\to0
\quad\Longleftrightarrow\quad
\frac{g(n)}{f(n)}\to+\infty,
\]

when the corresponding denominators are positive.

For example, from \(n\log n=o(n^2)\), we also have:

\[
n^2=\omega(n\log n).
\]

Duality helps check the direction of the notation. To express that \(f\) grows slower than \(g\), write \(f=o(g)\); to express that \(f\) grows faster than \(g\), write \(f=\omega(g)\).

## 5. Comparing \(o\), \(\omega\) with \(O\), \(\Omega\), \(\Theta\)

These notations are related but cannot be substituted arbitrarily for one another.

| Notation | Ratio condition when limit exists | Meaning |
|---|---|---|
| \(f=O(g)\) | \(f/g\) is bounded above | \(f\) has an upper bound by a constant multiple of \(g\) |
| \(f=\Omega(g)\) | \(f/g\) is bounded below by a positive constant | \(f\) has a lower bound by \(g\) |
| \(f=\Theta(g)\) | \(f/g\) is bounded above and below by positive constants | Same growth order |
| \(f=o(g)\) | \(f/g\to0\) | \(f\) is strictly smaller than \(g\) asymptotically |
| \(f=\omega(g)\) | \(f/g\to+\infty\) | \(f\) is strictly larger than \(g\) asymptotically |

Important consequences:

- \(f=o(g)\) implies \(f=O(g)\).
- \(f=\omega(g)\) implies \(f=\Omega(g)\).
- If \(f=\Theta(g)\), then \(f\) cannot be \(o(g)\) or \(\omega(g)\).
- \(f=O(g)\) is not sufficient to conclude \(f=o(g)\).
- \(f=\Omega(g)\) is not sufficient to conclude \(f=\omega(g)\).

For example, \(3n+5=O(n)\), but not \(o(n)\), because:

\[
\frac{3n+5}{n}=3+\frac5n\longrightarrow3.
\]

The ratio approaches a positive constant, so the two functions have the same order \(\Theta(n)\).

Similarly, \(n^2+4n=\Omega(n^2)\), but not \(\omega(n^2)\), because the ratio with \(n^2\) approaches 1.

## 6. Using ratio limits to prove

When the functions are positive from some point onward, the ratio limit is the fastest way to prove \(o\) or \(\omega\).

Procedure:

1. Choose the right ratio \(f(n)/g(n)\).
2. Simplify algebraically or divide by the dominant component.
3. Compute the limit as \(n\to\infty\).
4. If the limit equals 0, conclude \(f=o(g)\).
5. If the limit equals \(+\infty\), conclude \(f=\omega(g)\).
6. If the limit is a finite positive constant, conclude \(f=\Theta(g)\).

### 6.1. Example: \(n\log n\) and \(n^{3/2}\)

Consider:

\[
\frac{n\log n}{n^{3/2}}
=\frac{\log n}{\sqrt n}.
\]

We know logarithms grow slower than any positive power, therefore:

\[
\lim_{n\to\infty}\frac{\log n}{\sqrt n}=0.
\]

Hence:

\[
n\log n=o(n^{3/2}).
\]

### 6.2. Example: \(n^2+10n\) and \(n^2\)

Consider:

\[
\lim_{n\to\infty}\frac{n^2+10n}{n^2}
=\lim_{n\to\infty}\left(1+\frac{10}{n}\right)=1.
\]

The limit is a positive constant, so:

\[
n^2+10n=\Theta(n^2).
\]

Neither \(o\) nor \(\omega\) can be used to describe this pair of functions.

### 6.3. Example: \(3^n\) and \(n!\)

We have:

\[
\frac{3^n}{n!}
=\frac{3}{n}\cdot\frac{3^{n-1}}{(n-1)!}.
\]

Let \(a_n=3^n/n!\). Then:

\[
\frac{a_{n+1}}{a_n}=\frac{3}{n+1}\longrightarrow0.
\]

From a sufficiently large index onward, the consecutive ratio is smaller than a constant \(q<1\), so \(a_n\to0\). Therefore:

\[
3^n=o(n!).
\]

This example shows that consecutive ratios can be used to prove the initial ratio approaches 0, if a geometric bound is established for terms past a threshold.

## 7. Proving directly from the definition

Computing limits is not always necessary. We can prove directly using inequalities and the quantifiers in the definition.

### 7.1. Proving \(n=o(n^2)\)

We need to prove that for every \(c>0\), there exists \(n_0\) such that:

\[
n<c n^2\quad\text{for all }n\ge n_0.
\]

For \(n>0\), the inequality is equivalent to:

\[
1<cn.
\]

Choose \(n_0=\lfloor1/c\rfloor+1\). When \(n\ge n_0\), we have \(cn>1\), so \(n<cn^2\). Since this holds for every \(c>0\), it follows that:

\[
n=o(n^2).
\]

### 7.2. Proving \(n^2=\omega(n)\)

By definition, for every \(c>0\), we need to find \(n_0\) such that:

\[
n^2>cn\quad\text{for all }n\ge n_0.
\]

For \(n>0\), this is equivalent to \(n>c\). Choose \(n_0=\lfloor c\rfloor+1\). Thus:

\[
n^2=\omega(n).
\]

Both proofs show that strict small and large notations are quantified statements. One must find a threshold \(n_0\) depending on the constant \(c\), rather than just giving a few test values.

## 8. Algebraic properties

Assume the functions under consideration are non-negative from a sufficiently large index and the necessary positivity conditions are satisfied.

### 8.1. Transitivity

If:

\[
f=o(g)\quad\text{and}\quad g=o(h),
\]

then:

\[
f=o(h).
\]

Indeed:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}.
\]

Both factors approach 0, so the product approaches 0. Similarly, if \(f=\omega(g)\) and \(g=\omega(h)\), then \(f=\omega(h)\).

### 8.2. Multiplying by a positive constant

For a constant \(c>0\):

\[
f=o(g)\Longleftrightarrow cf=o(g),
\]

and:

\[
f=\omega(g)\Longleftrightarrow cf=\omega(g).
\]

A positive constant factor does not change strict growth rates.

### 8.3. Adding a smaller component

If \(f=o(g)\), then:

\[
f+g=\Theta(g),
\]

with \(g\) positive from some point onward. Since \(f/g\to0\), we have:

\[
\frac{f+g}{g}=\frac fg+1\longrightarrow1.
\]

Example:

\[
n\log n+n^2=\Theta(n^2).
\]

### 8.4. Product

If \(f=o(g)\) and \(p=O(q)\), for non-negative functions, then:

\[
fp=o(gq).
\]

This follows from:

\[
\frac{fp}{gq}=\frac fg\cdot\frac pq,
\]

where the first factor approaches 0 and the second factor is bounded above.

### 8.5. Adding multiple components

For a finite number of non-negative functions, if each \(f_i=o(g)\), then:

\[
\sum_{i=1}^{k}f_i=o(g),
\]

because the number of components \(k\) is a constant. If the number of components grows with \(n\), this conclusion cannot be applied without further analyzing the growth rate of the number of components.

## 9. Not every pair of functions is comparable using \(o\) or \(\omega\)

Two functions can oscillate so that the ratio neither approaches 0, nor approaches infinity, nor is bounded above and below by positive constants in a way that yields \(\Theta\).

Consider:

\[
f(n)=
\begin{cases}
n^2,&n\text{ even},\\
n,&n\text{ odd},
\end{cases}
\qquad
g(n)=n^{3/2}.
\]

When \(n\) is even:

\[
\frac{f(n)}{g(n)}=\sqrt n\longrightarrow+\infty.
\]

When \(n\) is odd:

\[
\frac{f(n)}{g(n)}=\frac1{\sqrt n}\longrightarrow0.
\]

Therefore the ratio neither approaches 0 nor approaches \(+\infty\). We have neither \(f=o(g)\) nor \(f=\omega(g)\). At the same time, the ratio is neither bounded above nor bounded below by a positive constant, so \(f\) and \(g\) also do not belong to the same \(\Theta\) order.

This example reminds us that \(o\) and \(\omega\) do not form a complete classification for every pair of functions. When oscillation occurs, one must consider \(O\), \(\Omega\) bounds, subsequences, or limit superior and limit inferior.

## 10. Applications when comparing algorithms

### 10.1. Comparing two sorting algorithms

Suppose algorithm A has comparison count \(T_A(n)=\Theta(n\log n)\), while algorithm B has \(T_B(n)=\Theta(n^2)\). We have:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0.
\]

Therefore:

\[
T_A(n)=o(T_B(n))
\]

if the representative functions have the corresponding asymptotic bounds. This states that A's comparison count is strictly smaller than B's when \(n\) is sufficiently large.

The conclusion does not guarantee A runs faster at every practical size. Implementation constants, memory access, stability, data distribution, and I/O can make measurements on small inputs differ from asymptotic predictions.

### 10.2. Comparing linear and near-linear algorithms

We have:

\[
n=o(n\log n).
\]

Therefore, a linear algorithm has a strictly smaller step-count growth rate than an \(n\log n\) algorithm, if both use the same operation model. However, the \(n\log n\) algorithm might need less memory or have better sequential data access locality. The resource being optimized must be specified.

### 10.3. Comparing polynomial and exponential algorithms

For any constants \(k>0\), \(c>1\):

\[
n^k=o(c^n).
\]

This explains why polynomial algorithms usually scale better than exponential algorithms when the input size is large. Still, the polynomial degree and coefficients matter: \(n^{20}\) may be infeasible at moderate sizes, while \(1.01^n\) can be useful over a small domain.

### 10.4. Do not mix resources

Suppose algorithm A has time that is \(o\) of B's, but A's memory is \(\omega\) of B's. We cannot conclude A is strictly better than B overall. System constraints must be considered:

- If time is the bottleneck and RAM is plentiful, A may be suitable.
- If memory is constrained, B may be the more practical choice.
- If data resides outside RAM, the number of reads/writes and amount of data transferred may dominate both.
- For parallel algorithms, total work, span, and communication need to be analyzed separately.

## 11. Distinguishing strict growth from case bounds

The \(o\) and \(\omega\) notations describe relationships between functions. They do not by themselves determine whether that function is best-case, worst-case, average-case, or expected-case.

For example, if \(T_{\mathrm{worst}}(n)\) is the worst-case time of A and \(T_{\mathrm{avg}}(n)\) is the average-case time of B, proving:

\[
T_{\mathrm{avg}}(n)=o(T_{\mathrm{worst}}(n))
\]

does not create a fair comparison between the two algorithms. We are comparing two quantities defined in different ways.

Before using the notation, establish:

1. The same problem and the same input size.
2. The same model of computation and cost unit.
3. The same type of analysis, such as worst-case versus worst-case.
4. The same type of resource, such as time versus time or memory versus memory.

Only when these conditions are kept consistent is an \(o\) or \(\omega\) relation meaningful for comparison.

## 12. Common mistakes

- **Confusing \(o\) with \(O\).** \(O\) only requires an upper bound by a constant factor; \(o\) requires the ratio to approach 0.
- **Confusing \(\omega\) with \(\Omega\).** \(\Omega\) gives a lower bound by a constant factor; \(\omega\) requires the ratio to approach infinity.
- **Misreading the ratio direction.** To prove \(f=o(g)\), examine \(f/g\), not \(g/f\).
- **Thinking \(f=o(g)\) means \(f(n)<g(n)\) for all \(n\).** The conclusion only needs to hold from a sufficiently large threshold and for every constant multiple.
- **Using a positive constant limit to conclude \(o\) or \(\omega\).** That limit only gives a \(\Theta\) relation.
- **Assuming every pair of functions is comparable.** Oscillating functions may have no \(o\), \(\omega\), or \(\Theta\) relationship with each other.
- **Omitting the positivity condition of the denominator.** One must ensure the denominator is positive from a sufficiently large index when using ratios.
- **Comparing two different resource types or two different analysis cases.** The conclusion then fails to answer the question of efficiency of the same kind.
- **Inferring actual runtime from asymptotic hierarchy.** The notation contains no information about constants, hardware, I/O, and implementation costs.

## 13. Self-check

**Question 1.** If \(\lim_{n\to\infty}f(n)/g(n)=0\), what can we conclude?

**Answer:** \(f(n)=o(g(n))\), and therefore \(f(n)=O(g(n))\), under the appropriate domain and sign conditions.

**Question 2.** If \(\lim f(n)/g(n)=7\), can we conclude \(f=o(g)\)?

**Answer:** No. The limit is a finite positive constant, so \(f=\Theta(g)\).

**Question 3.** Write the dual relation of \(n\log n=o(n^2)\).

**Answer:** \(n^2=\omega(n\log n)\).

**Question 4.** Why is \(1000n=o(n^2)\) even though \(1000n\) can be larger than \(n^2\) for some small values?

**Answer:** Because \(1000n/n^2=1000/n\to0\). The \(o\) relation only requires the inequality for every positive factor from a sufficiently large threshold onward.

**Question 5.** If \(f=O(g)\) and \(g=O(f)\), can we conclude \(f=o(g)\)?

**Answer:** No. These two bounds give \(f=\Theta(g)\); the ratio can approach a positive constant.

**Question 6.** Two functions have a ratio oscillating between near 0 and very large along subsequences. Must one function be \(o\) of the other?

**Answer:** No. Limits and bounds must be checked directly. Two functions may be incomparable under \(o\), \(\omega\), or \(\Theta\).

---

The \(o\) and \(\omega\) notations express two strict growth relationships: one function is smaller than every constant multiple of the other, or larger than every constant multiple of it when the input is sufficiently large. Start from the quantified definition, use ratio limits when appropriate, and keep the cost model consistent. In doing so, we can clearly distinguish algorithms that share an upper bound yet differ in their actual growth rates.
