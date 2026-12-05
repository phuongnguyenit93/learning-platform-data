# Comparing polylogarithmic powers with powers of n

In algorithm analysis, we often encounter functions such as \((\log n)^3\), \(n^{1/4}\), \(n^2\log n\), or \(n^2(\log n)^5\). Looking at the expression, the exponent of the logarithm and the exponent of \(n\) can make it difficult to guess which function grows faster. The important rule is: for any positive fixed exponents, a power of \(n\) eventually grows faster than any fixed power of \(\log n\).

This rule is the foundation for comparing time and memory bounds. It helps us determine when a logarithmic factor can be absorbed into a small power of \(n\), when an algorithm incurs extra polylogarithmic cost, and why some dynamic programming or divide-and-conquer algorithms can have very different growth components.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we learn how to evaluate correctness, time, and memory by input scale using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. This lesson belongs to the **Growth Rates** chapter and focuses on directly comparing logarithmic powers with powers of \(n\), while extending to functions that contain both components.

After this lesson, you will be able to:

- Explain why \((\log n)^k\) grows slower than \(n^\varepsilon\) for all fixed \(k,\varepsilon>0\).
- Prove the relation \( (\log n)^k = o(n^\varepsilon) \) using a change of variable and exponential inequalities.
- Compare two functions of the form \(n^a(\log n)^b\) and \(n^c\).
- Distinguish the effects of the exponent of \(n\), the exponent of the logarithm, and the logarithm base.
- Apply the growth hierarchy to simplify time and memory bounds.
- Recognize common mistakes when dropping logarithmic factors or applying asymptotic conclusions to small sizes.

## 1. Meaning of comparing growth rates

Two functions can both increase as \(n\) grows yet have different growth rates. For example, \(\log n\) grows without bound, yet grows very slowly compared to \(n\). Similarly, \((\log n)^{20}\) still grows slower than \(n^{0.01}\) when \(n\) is sufficiently large, even though over a finite range of sizes the logarithmic power may have larger values.

We use asymptotic notation to describe this relationship:

- \(f(n)=O(g(n))\): \(g\) is an asymptotic upper bound for \(f\).
- \(f(n)=\Omega(g(n))\): \(g\) is an asymptotic lower bound for \(f\).
- \(f(n)=\Theta(g(n))\): the two functions have the same growth order.
- \(f(n)=o(g(n))\): \(f\) is smaller than \(g\) in the sense that the ratio \(f(n)/g(n)\) approaches 0.

In this lesson, the most important relation is:

\[
(\log n)^k=o(n^\varepsilon)
\]

for all fixed \(k>0\) and \(\varepsilon>0\).

In other words, when \(n\) is sufficiently large, the ratio between a logarithmic power and a positive power of \(n\) becomes arbitrarily small. Therefore, \(n^\varepsilon\) eventually exceeds \((\log n)^k\) by an unbounded factor.

### 1.1. Fixing the exponents is an important condition

The above conclusion applies when \(k\) and \(\varepsilon\) are constants independent of \(n\). If the exponent also varies with \(n\), such as \(k=k(n)\), this theorem cannot be applied mechanically.

In standard complexity analysis, the exponents in \(n^a\) or \((\log n)^b\) are usually constants. This is an assumption that should be stated explicitly when comparing functions.

### 1.2. The logarithm base does not change the hierarchy

For two fixed bases \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

The factor \(1/\log_b a\) is a positive constant. Therefore, changing the base of the logarithm only multiplies the function by a constant and does not change the asymptotic order.

Thus, when comparing growth rates, we often use \(\ln n\), \(\log_2 n\), or \(\log_{10}n\) according to convenience. What matters is that the base must be a constant greater than 1.

## 2. Theorem: logarithmic powers are smaller than every positive power of n

**Theorem.** For all constants \(k>0\) and \(\varepsilon>0\):

\[
(\log n)^k=o(n^\varepsilon)
\]

Equivalent statement:

\[
\lim_{n\to\infty}\frac{(\log n)^k}{n^\varepsilon}=0
\]

We can prove this by changing variables to turn the logarithm into a linear variable and the power of \(n\) into an exponential function.

### 2.1. Proof by change of variable

Choose the natural logarithm for simplicity. Set:

\[
x=\ln n
\]

As \(n\to\infty\), we also have \(x\to\infty\), and:

\[
n^\varepsilon=e^{\varepsilon\ln n}=e^{\varepsilon x}
\]

The ratio to examine becomes:

\[
\frac{(\ln n)^k}{n^\varepsilon}
=
\frac{x^k}{e^{\varepsilon x}}
\]

We need to prove that this expression approaches 0.

Choose an integer \(m>k\). From the series expansion of the exponential function, for \(x>0\):

\[
e^{\varepsilon x}
=
1+\varepsilon x+\frac{(\varepsilon x)^2}{2!}+\cdots
+\frac{(\varepsilon x)^m}{m!}+\cdots
\]

All terms are non-negative, so:

\[
e^{\varepsilon x}\geq \frac{(\varepsilon x)^m}{m!}
\]

It follows that:

\[
0\leq \frac{x^k}{e^{\varepsilon x}}
\leq
\frac{m!}{\varepsilon^m x^{m-k}}
\]

Since \(m-k>0\), as \(x\to\infty\), the denominator \(x^{m-k}\) grows without bound. Therefore:

\[
\lim_{x\to\infty}\frac{m!}{\varepsilon^m x^{m-k}}=0
\]

By the squeeze theorem:

\[
\lim_{n\to\infty}\frac{(\ln n)^k}{n^\varepsilon}=0
\]

Logarithms with any base greater than 1 differ from \(\ln n\) only by a constant factor. Therefore, the conclusion holds for every fixed logarithm base greater than 1.

### 2.2. Meaning of the proof

The proof does not rely on testing a few large values of \(n\). It shows that the ratio approaches 0 by the definition of a limit.

We can express the result as follows: for any constant \(M>0\), there exists a threshold \(n_0\) such that:

\[
(\log n)^k \leq M n^\varepsilon
\]

for all \(n\geq n_0\). In fact, since the ratio approaches 0, we can choose the coefficient on the right-hand side to be arbitrarily small by making the threshold sufficiently large.

This is why even a small positive power of \(n\) still eventually surpasses every fixed logarithmic power.

## 3. Corollary: powers of n are larger than logarithmic powers

From the above theorem, for \(a>0\) and \(k>0\):

\[
(\log n)^k=o(n^a)
\]

Equivalently:

\[
n^a=\omega((\log n)^k)
\]

Here \(\omega\) is the dual relation to \(o\): \(n^a\) is larger than \((\log n)^k\) in the sense that their ratio approaches infinity.

Examples:

\[
\log^5 n=o(n^{1/3})
\]

\[
(\log n)^{100}=o(n^{0.01})
\]

\[
(\log n)^2=o(\sqrt n)
\]

Logarithmic exponents can be large, and the exponent of \(n\) can be very small; as long as all are positive constants, the power of \(n\) still wins in the long run.

### 3.1. Direct comparison by ratio

To compare \((\log n)^k\) with \(n^a\), we examine:

\[
R(n)=\frac{(\log n)^k}{n^a}
\]

If \(R(n)\to 0\), then \((\log n)^k=o(n^a)\). If the ratio approaches infinity, the comparison direction is reversed. If the ratio approaches a finite positive constant, the two functions have the same order.

Example:

\[
\frac{(\log n)^4}{n^{1/2}}\to 0
\]

so \((\log n)^4=o(n^{1/2})\).

Conversely:

\[
\frac{n^{1/2}}{(\log n)^4}\to\infty
\]

so \(n^{1/2}\) grows faster than \((\log n)^4\).

### 3.2. The zero-exponent case

If \(k=0\), we have \((\log n)^0=1\) for \(n>1\). Then:

\[
1=o(n^\varepsilon)
\]

for all \(\varepsilon>0\). The conclusion still holds.

If \(\varepsilon=0\), the theorem no longer holds for \(k>0\), because \((\log n)^k\) grows without bound and is not \(o(1)\). Therefore the condition \(\varepsilon>0\) is essential.

## 4. Comparing n^a(log n)^b with n^c

In algorithm analysis, we often encounter functions combining a power of \(n\) with a logarithmic factor:

\[
f(n)=n^a(\log n)^b
\]

Suppose \(a,c\) are real constants and \(b\geq 0\) is a constant. We want to compare \(f(n)\) with \(n^c\).

Divide the two functions:

\[
\frac{n^a(\log n)^b}{n^c}
=
\frac{(\log n)^b}{n^{c-a}}
\]

There are three main cases.

### 4.1. Case where a is less than c

If \(a<c\), set \(\varepsilon=c-a>0\). By the theorem above:

\[
(\log n)^b=o(n^{c-a})
\]

Therefore:

\[
\frac{n^a(\log n)^b}{n^c}\to 0
\]

It follows that:

\[
n^a(\log n)^b=o(n^c)
\]

Thus a positive difference between the two exponents of \(n\) is enough for the power \(n^c\) to beat any logarithmic factor with a fixed exponent.

**Example:**

\[
n^{1/3}(\log n)^7=o(n^{1/2})
\]

Because \(1/2-1/3=1/6>0\), and:

\[
(\log n)^7=o(n^{1/6})
\]

Similarly:

\[
n^2(\log n)^{100}=o(n^3)
\]

Even though the logarithmic exponent is 100, a gap of one unit between the exponents of \(n\) is still enough for \(n^3\) to grow faster.

### 4.2. Case where a equals c

If \(a=c\), the ratio is:

\[
\frac{n^a(\log n)^b}{n^a}=(\log n)^b
\]

- If \(b=0\), the two functions are algebraically equal and have the same order.
- If \(b>0\), the ratio grows without bound; the function \(n^a(\log n)^b\) is asymptotically larger than \(n^a\).
- If we consider only \(b\geq0\), there is no case where the logarithmic factor makes the function smaller.

Example:

\[
n^2\log n=\omega(n^2)
\]

yet:

\[
n^2\log n=o(n^{2.1})
\]

Therefore, adding a logarithmic factor makes the function larger than \(n^2\), yet still smaller than every power \(n^{2+\varepsilon}\) with fixed \(\varepsilon>0\).

### 4.3. Case where a is greater than c

If \(a>c\), the ratio has the form:

\[
n^{a-c}(\log n)^b
\]

With \(a-c>0\), the component \(n^{a-c}\) grows without bound. When \(b\geq0\), the logarithmic factor does not make the ratio smaller. Therefore:

\[
n^a(\log n)^b=\omega(n^c)
\]

Example:

\[
n^3\log n=\omega(n^2)
\]

because the ratio equals \(n\log n\), which approaches infinity.

### 4.4. Decision table

| Relationship between a and c | Conclusion for \(b\geq0\) |
|---|---|
| \(a<c\) | \(n^a(\log n)^b=o(n^c)\) |
| \(a=c,\ b=0\) | \(n^a(\log n)^b=\Theta(n^c)\) |
| \(a=c,\ b>0\) | \(n^a(\log n)^b=\omega(n^c)\) |
| \(a>c\) | \(n^a(\log n)^b=\omega(n^c)\) |

This table is a useful rule when comparing time expressions. First compare the exponents of \(n\); only when the exponents are equal is it necessary to examine the logarithmic exponent.

## 5. Comparing logarithmic powers with one another

If two functions are both powers of logarithms:

\[
f(n)=(\log n)^p,\qquad g(n)=(\log n)^q
\]

then:

\[
\frac{f(n)}{g(n)}=(\log n)^{p-q}
\]

With \(p,q\) being non-negative constants:

- If \(p<q\), then \(f(n)=o(g(n))\).
- If \(p=q\), the two functions have the same order.
- If \(p>q\), then \(f(n)=\omega(g(n))\).

Example:

\[
\log^2 n=o(\log^5 n)
\]

and:

\[
\log^5 n=o(n^{0.01})
\]

Combining the two relations:

\[
\log^2 n=o(\log^5 n)=o(n^{0.01})
\]

A more precise way to write this is that both ratios \(\log^2 n/\log^5 n\) and \(\log^5 n/n^{0.01}\) approach 0; from that it follows that \(\log^2 n=o(n^{0.01})\).

## 6. Common growth hierarchy

The results above form a useful hierarchy. Choose constants \(k>1\), \(b>0\), \(0<\varepsilon<a<c\), and \(d>1\). Then a typical hierarchy chain is:

\[
1 \prec \log n \prec (\log n)^k \prec n^\varepsilon
\prec n^a \prec n^a(\log n)^b \prec n^c \prec d^n
\]

The stated conditions ensure each relation in the chain: \(k>1\) gives \(\log n\prec(\log n)^k\), \(0<\varepsilon<a\) gives \(n^\varepsilon\prec n^a\), \(b>0\) gives \(n^a\prec n^a(\log n)^b\), and \(a<c\) gives \(n^a(\log n)^b\prec n^c\). Finally, the exponential function \(d^n\) with \(d>1\) grows faster than every fixed power of \(n\). The symbol \(\prec\) here denotes the \(o\) relation, not a value comparison at all small sizes.

A commonly used summary form:

- Polylogarithmic powers: \((\log n)^k\).
- Positive powers of \(n\): \(n^\varepsilon\).
- Polynomials with a logarithmic factor: \(n^a(\log n)^b\).
- Exponential functions: \(c^n\), with fixed \(c>1\).

In this group of functions, every fixed logarithmic power is smaller than every fixed positive power of \(n\). Powers of \(n\) are compared by their exponents; if they have the same exponent, then the logarithmic factor determines the ordering.

### 6.1. Powers of n are also smaller than exponential functions

Although the main topic is comparing logarithms with powers of \(n\), we can extend the hierarchy:

\[
n^a(\log n)^b=o(c^n)
\]

with fixed \(a,b\) and \(c>1\). The proof idea is similar: exponential functions grow faster than every polynomial. This explains why an algorithm with \(2^n\) time eventually grows faster than a polynomial algorithm, even though at some small sizes practical constants may make measured results differ from intuition.

## 7. Complexity analysis examples

### 7.1. Comparing two algorithms with an extra logarithmic factor

Suppose algorithm A has running time:

\[
T_A(n)=n^2\log n
\]

and algorithm B has running time:

\[
T_B(n)=n^{2.1}
\]

We examine the ratio:

\[
\frac{T_A(n)}{T_B(n)}
=
\frac{\log n}{n^{0.1}}
\]

By the theorem that logarithmic powers are smaller than positive powers of \(n\), the ratio approaches 0. Therefore:

\[
T_A(n)=o(T_B(n))
\]

Even though A has an extra logarithmic factor, it grows slower than \(n^{2.1}\) in the long run.

### 7.2. Comparing n log n with n to the power 1.01

Consider:

\[
T_1(n)=n\log n,\qquad T_2(n)=n^{1.01}
\]

Ratio:

\[
\frac{T_1(n)}{T_2(n)}
=
\frac{\log n}{n^{0.01}}
\to0
\]

It follows that \(n\log n=o(n^{1.01})\). The exponent gap is only 0.01 yet still beats the logarithmic factor when \(n\) is sufficiently large.

### 7.3. Comparing n² with n² log³ n

Consider:

\[
T_1(n)=n^2,\qquad T_2(n)=n^2\log^3 n
\]

The ratio \(T_2/T_1=\log^3 n\) approaches infinity. Therefore:

\[
n^2=o(n^2\log^3 n)
\]

The two algorithms share the \(n^2\) part, yet the logarithmic factor creates an asymptotic difference.

### 7.4. Comparing n⁵ with n² log¹⁰⁰ n

Ratio:

\[
\frac{n^2\log^{100}n}{n^5}
=
\frac{\log^{100}n}{n^3}
\to0
\]

It follows that:

\[
n^2\log^{100}n=o(n^5)
\]

This is an example showing one should not look at the exponent 100 of the logarithm and conclude the function is larger than \(n^5\). One needs to compare the power-of-\(n\) part first.

### 7.5. Comparing memory

Suppose algorithm A uses auxiliary memory \(S_A(n)=O((\log n)^2)\), while algorithm B uses \(S_B(n)=O(n^{0.1})\). When \(n\) is sufficiently large, \((\log n)^2=o(n^{0.1})\). Therefore, the memory bound of A grows slower than the memory bound of B.

This does not automatically mean A always uses fewer bytes on every practical input. Constants, implementation details, and auxiliary data can affect finite sizes. The conclusion only describes the asymptotic trend.

## 8. Logarithmic factors in algorithms and asymptotic notation

A logarithmic factor often appears when an algorithm performs an operation at each level of a balanced tree, halves data, or searches on a structure with logarithmic height.

For example:

- Traversing \(n\) elements, each needing a binary search: \(O(n\log n)\).
- An algorithm processing \(n\) elements over \(O(\log n)\) passes: \(O(n\log n)\), if each pass costs \(O(n)\).
- A balanced tree structure has height \(O(\log n)\), so a root-to-leaf operation can cost \(O(\log n)\).

When comparing \(n\log n\) with \(n^{1+\varepsilon}\), we know \(n\log n=o(n^{1+\varepsilon})\) for every fixed \(\varepsilon>0\). This conclusion helps compare a nearly linear algorithm with algorithms whose exponent is slightly greater than 1.

### 8.1. Do not drop logarithmic factors arbitrarily

From \(n\log n\), one cannot conclude \(\Theta(n)\). We have:

\[
n=o(n\log n)
\]

because the ratio \((n\log n)/n=\log n\) grows unboundedly.

However, we can say:

\[
n\log n=O(n^{1+\varepsilon})
\]

for every fixed \(\varepsilon>0\). This shows that a logarithmic factor can be absorbed into a small positive power of \(n\), but cannot be dropped when a tight bound is desired.

### 8.2. Polylogarithmic and polynomial

A function is called polylogarithmic if it has the form \((\log n)^k\) or is bounded by a fixed logarithmic power. A polynomial function usually has the form \(n^a\) with a fixed exponent.

Algorithms with polylogarithmic time usually have a very slow growth rate with respect to input size. However, one must consider the work the algorithm actually has to perform. An algorithm that reads an entire array of n elements cannot take less than \(\Omega(n)\) time in a model where every element must be read, even though a computation step on an index might be \(O(\log n)\).

Therefore, growth classification must go together with the input model and output requirements.

## 9. Finite sizes and crossover

The asymptotic theorem describes what happens when \(n\) is sufficiently large. It does not guarantee that the function with the slower growth rate will have a smaller value at all practical sizes.

For example, \((\log n)^{100}\) is eventually smaller than \(n^{0.01}\), yet the threshold at which that begins to hold can be huge. Before that threshold, the logarithmic power can have larger values.

When comparing two practical algorithm implementations, one needs to consider:

- Commonly encountered input sizes.
- Constants hidden inside the O notation.
- Initialization and memory allocation costs.
- Cache effects and data access patterns.
- I/O and communication costs.
- Input distribution and worst-case guarantees needed.

Asymptotic analysis shows the long-term trend; empirical measurement shows the crossover point and behavior on specific hardware. The two evaluation approaches complement each other.

### 9.1. Crossover example

Suppose:

\[
T_A(n)=100n\log n,\qquad T_B(n)=n^{1.2}
\]

Asymptotically, \(n\log n=o(n^{1.2})\), so ignoring constants, A grows slower than B. Yet the factor of 100 can make A slower than B over a range of inputs. From asymptotic notation alone, one cannot determine the exact size at which the two times become equal.

To find the crossover point, we need to solve or estimate:

\[
100n\log n=n^{1.2}
\]

and better yet, measure on the real environment if this is a deployment decision.

## 10. Common mistakes when comparing

**Looking at the logarithmic exponent while ignoring the exponent of n.** \(n^2\log^{100}n\) is still smaller than \(n^3\) in the long run. The exponent of \(n\) needs to be compared first.

**Assuming the logarithm is a constant.** \(\log n\) grows without bound. It grows slowly, but it is not \(O(1)\).

**Assuming every logarithmic power is smaller than every growing function.** The conclusion holds only for every fixed positive power of \(n\), not for an arbitrary function. For example \(\log n\) is not smaller than \(\log\log n\) under every comparison, and a function can grow slower than a logarithm.

**Forgetting the fixed-exponent condition.** If the exponent depends on \(n\), one must re-analyze instead of applying the theorem directly.

**Dropping logarithmic factors when tight bounds are needed.** \(n\log n\) is not \(\Theta(n)\), even though it is \(O(n^{1+\varepsilon})\) for every \(\varepsilon>0\).

**Confusing logarithm bases.** Changing between fixed logarithm bases only introduces a constant factor; it does not change the hierarchy.

**Using asymptotic conclusions to claim practical speed at all sizes.** Constants and crossover points can make the empirical ordering differ within a finite input range.

**Ignoring the model of computation.** If an algorithm must read the entire input or output a lot of data, read and write costs can impose a lower bound larger than a polylogarithmic expression.

## 11. Procedure for comparing two growth functions

When comparing two expressions involving logarithms and powers of \(n\), one can follow these steps:

1. **Write the function form clearly.** Separate the power-of-\(n\) part and the logarithmic part.
2. **Confirm that the exponents are constants.** If they depend on \(n\), analyze separately.
3. **Compare the exponents of \(n\).** If they differ, take the difference of the two exponents to obtain a positive power.
4. **Use the theorem that logarithms are smaller than powers.** For every \(\varepsilon>0\), \((\log n)^k=o(n^\varepsilon)\).
5. **If the exponents of n are equal, compare the logarithmic exponents.**
6. **Use the ratio to confirm the direction of the relation.** Examine \(f(n)/g(n)\) and its limit.
7. **Write the conclusion at the right level.** Distinguish O, Ω, Θ, o, and \(\omega\).
8. **If the goal is deployment, consider crossover and empirical measurement.** Asymptotic bounds do not replace measurements on real data.

## 12. Self-check exercises

### Exercise 1: Comparing a logarithm with a power

Prove:

\[
(\log n)^4=o(n^{1/5})
\]

**Hint:** Apply the theorem with \(k=4\) and \(\varepsilon=1/5\). You can substitute \(x=\ln n\) and then use a term of degree \(m>4\) in the exponential series expansion.

### Exercise 2: Comparing two functions with different exponents of n

Compare:

\[
n^{2/3}(\log n)^8
\quad\text{and}\quad
n^{3/4}
\]

**Reference answer:** The difference in the exponents of \(n\) is \(3/4-2/3=1/12\). Since \((\log n)^8=o(n^{1/12})\), we have:

\[
n^{2/3}(\log n)^8=o(n^{3/4})
\]

### Exercise 3: Comparing when the exponents of n are equal

Compare \(n^3\log^2 n\) and \(n^3\log^5 n\).

**Reference answer:** The ratio of the first function to the second function is \(1/\log^3 n\), which approaches 0. Therefore \(n^3\log^2 n=o(n^3\log^5 n)\).

### Exercise 4: Absorbing a logarithmic factor

Prove:

\[
n^4(\log n)^{12}=O(n^{4.1})
\]

**Reference answer:** Dividing both expressions being compared by \(n^4\), we need to prove \((\log n)^{12}=O(n^{0.1})\). The theorem states that the ratio \((\log n)^{12}/n^{0.1}\) approaches 0, so the upper bound is satisfied from a sufficiently large threshold onward.

### Exercise 5: Refuting an incorrect conclusion

Someone says \(n\log n=\Theta(n)\) because the logarithm grows very slowly. Point out the mistake.

**Reference answer:** The ratio \((n\log n)/n=\log n\) approaches infinity, so there is no constant upper bound on \(n\log n\) in terms of \(n\). Therefore \(n\log n\) does not belong to \(O(n)\), and certainly cannot belong to \(\Theta(n)\).

### Exercise 6: Comparing with a small exponent

Compare \((\log n)^{50}\) with \(n^{0.001}\) as \(n\) approaches infinity.

**Reference answer:** Both 50 and 0.001 are positive constants. By the theorem, \((\log n)^{50}=o(n^{0.001})\). The threshold where the relation becomes evident may be very large, yet the asymptotic conclusion remains true.

### Exercise 7: Comparing two time bounds

Algorithm A has \(T_A(n)=n\log^4 n\), and algorithm B has \(T_B(n)=n^{1.05}\). Which algorithm has the smaller asymptotic growth rate?

**Reference answer:** The ratio \(T_A/T_B=\log^4 n/n^{0.05}\) approaches 0. Therefore \(T_A=o(T_B)\), so A has the smaller asymptotic growth rate.

## 13. Connection to algorithm analysis

In an algorithm analysis problem, we often obtain a time or memory expression consisting of multiple terms. For instance:

\[
T(n)=4n^2+3n\log^5 n+20(\log n)^8
\]

The \(n^2\) term dominates because:

\[
n\log^5 n=o(n^2)
\]

and:

\[
(\log n)^8=o(n^2)
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

This reasoning helps simplify expressions after costs have been counted or estimated. However, logarithmic components must be retained when they affect tight bounds or when comparing two algorithms that share the same exponent of \(n\).

For example, \(n\log n\) and \(n\log^2 n\) are both smaller than \(n^{1+\varepsilon}\) for every \(\varepsilon>0\), yet they do not have the same order as each other. The logarithmic factor still matters when the two polynomial parts match.

When evaluating solutions by input scale, combine asymptotic proofs with resource models and empirical measurement. An \(O(n\log n)\) bound does not directly state running time in seconds; memory access cost, I/O, constants, and actual data sizes can still decide the choice.

## 14. Key takeaways

For all fixed \(k>0\) and \(\varepsilon>0\):

\[
(\log n)^k=o(n^\varepsilon)
\]

This is the core rule for comparing logarithmic powers with powers of \(n\). When comparing \(n^a(\log n)^b\) with \(n^c\), examine the exponent of \(n\) first. If \(a<c\), the power \(n^c\) beats the logarithmic factor; if \(a=c\), the logarithmic exponent decides; if \(a>c\), the function with exponent \(a\) is larger in the long run.

Remember that this is an asymptotic conclusion with fixed exponents. At finite sizes, constants and crossover points can make measured results differ from intuition. Use the theorem to prove the growth hierarchy, and then use model analysis and empirical measurement to evaluate effectiveness in a specific environment.
