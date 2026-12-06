# Change of logarithm base and conditions for dropping constants

In algorithm analysis, logarithms appear when the problem size decreases by a fixed ratio, when we partition data into multiple groups, or when counting the number of levels of a branching tree. Expressions may use base 2, 10, or \(e\), but in asymptotic analysis, changing between fixed bases greater than 1 only alters a multiplicative factor. Similarly, we often drop constant coefficients and lower-order terms when determining the growth class. These simplifications have a mathematical basis and specific conditions; if those conditions are ignored, one can reach wrong conclusions about complexity.

This lesson belongs to the **Mathematical Tools** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The evaluation also combines lower bounds, hardness, parallel algorithms, input/output cost, and empirical measurement. This lesson focuses on two mathematical operations used frequently in those analyses: changing logarithm bases and removing components that do not determine the growth rate.

## 1. Logarithms in algorithm analysis

For a base \(b>0\), \(b\ne 1\), the logarithm \(\log_b x\) is the exponent to which \(b\) must be raised to obtain \(x\):

\[
\log_b x=y \quad\Longleftrightarrow\quad b^y=x.
\]

In algorithm analysis, we usually use a base \(b>1\), because the logarithm then increases with \(x\) on the domain \(x>0\). Common bases are:

- \(\log_2 n\): base-2 logarithm, natural when halving data or analyzing binary trees.
- \(\log_{10} n\): base-10 logarithm, sometimes convenient when interpreting the number of decimal digits.
- \(\ln n=\log_e n\): natural logarithm, frequently appearing in calculus and limits.

In asymptotic notation, if the base is a fixed constant greater than 1, we often write \(\log n\) without specifying the base. This does not mean all logarithms are equal; they differ only by a constant factor, and that factor does not change the \(\Theta\) class.

Logarithms frequently appear in algorithms such as binary search, traversing along the height of a balanced tree, recursive problem halving, and loops that multiply or divide a counter variable by a fixed ratio.

## 2. Change-of-base formula for logarithms

For bases \(a,b>0\), \(a\ne1\), \(b\ne1\), and \(x>0\), the change-of-base formula is:

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}.
\]

In particular, we have:

\[
\log_a x=\frac{\ln x}{\ln a}
=\frac{\log_2 x}{\log_2 a}.
\]

### 2.1. Proof of the formula

Let \(y=\log_a x\). By definition:

\[
a^y=x.
\]

Take the base-\(b\) logarithm of both sides:

\[
\log_b(a^y)=\log_b x.
\]

Use the logarithm power rule:

\[
y\log_b a=\log_b x.
\]

Since \(a\ne1\) and \(b>0,b\ne1\), we have \(\log_b a\ne0\). Divide both sides by \(\log_b a\):

\[
y=\frac{\log_b x}{\log_b a}.
\]

Substituting \(y=\log_a x\) yields the change-of-base formula.

### 2.2. Calculation examples

We have:

\[
\log_4 64=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}=3,
\]

because \(4^3=64\).

Similarly:

\[
\log_{10} 1000
=\frac{\ln 1000}{\ln 10}=3.
\]

When changing the base in an algorithmic expression, the key point is to recognize that the denominator \(\log_b a\) is merely a fixed number if \(a\) and \(b\) are fixed bases.

## 3. Why do fixed bases not affect the growth class?

Choose a fixed base \(b>1\). By the change-of-base formula:

\[
\log_a n=\frac{1}{\log_b a}\log_b n.
\]

Let:

\[
c=\frac{1}{\log_b a}.
\]

Since \(a,b\) are positive constants not equal to 1 and both are greater than 1, \(c\) is a positive constant. Therefore:

\[
\log_a n=c\log_b n.
\]

By the definition of \(\Theta\) notation, two positive functions that can be bounded above and below by constant multiples of each other belong to the same growth class. Thus:

\[
\boxed{\log_a n=\Theta(\log_b n)}
\]

for all fixed bases \(a,b>1\).

We can also write simply:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

For example, binary search takes approximately \(\log_2 n\) halving steps. If converted to natural logarithms, the number of steps is expressed as \(\ln n/\ln2\). The factor \(1/\ln2\) does not depend on \(n\), so the complexity remains \(\Theta(\log n)\).

### 3.1. The base must be a constant independent of the input

The “fixed base” condition is very important. If the base varies with \(n\), the change-of-base factor can also vary with \(n\), so it cannot be dropped automatically.

For example:

\[
\log_n n=1,
\qquad
\log_2 n=\Theta(\log n).
\]

These two expressions do not belong to the same growth class. The first base is \(n\), not a fixed constant.

Another example:

\[
\log_{n^2}n=\frac{1}{2},
\]

for \(n>1\). Meanwhile, \(\log_2 n\) grows without bound. Therefore, one must not say “a logarithm can always drop its base” if the base depends on the input size.

## 4. Commonly used logarithm rules

For \(x,y>0\) and base \(a>0\), \(a\ne1\), we have:

**Logarithm of a product**

\[
\log_a(xy)=\log_a x+\log_a y.
\]

**Logarithm of a quotient**

\[
\log_a\left(\frac{x}{y}\right)=\log_a x-\log_a y.
\]

**Logarithm of a power**

\[
\log_a(x^r)=r\log_a x.
\]

**Logarithm of 1**

\[
\log_a 1=0.
\]

**Logarithm of the base itself**

\[
\log_a a=1.
\]

These rules help simplify expressions that appear when counting loop iterations, solving recurrence relations, and comparing growth rates.

### 4.1. Simplification examples

For \(n>0\):

\[
\log_2(8n^3)
=\log_2 8+\log_2(n^3)
=3+3\log_2 n.
\]

Since the term 3 is a constant and the coefficient 3 is a positive constant:

\[
3+3\log_2 n=\Theta(\log n).
\]

Similarly:

\[
\log_2(n^4)=4\log_2 n=\Theta(\log n).
\]

A fixed power of \(n\) inside a logarithm only produces a constant factor outside the logarithm.

### 4.2. Do not confuse the logarithm of a product with a product of logarithms

The correct rule is:

\[
\log(xy)=\log x+\log y,
\]

not \(\log x\cdot\log y\).

For example:

\[
\log_2(n^2)=2\log_2 n,
\]

rather than \((\log_2 n)^2\). These two expressions have different growth rates: \(\log n\) and \((\log n)^2\).

## 5. When can constant coefficients be dropped?

Asymptotic notation describes the growth rate when \(n\) is sufficiently large. A constant coefficient does not change the \(\Theta\) class, provided that the coefficient is a finite positive constant.

Suppose:

\[
T(n)=7n+12.
\]

For \(n\geq1\):

\[
7n\leq 7n+12\leq 19n.
\]

Hence there exist positive constants \(c_1=7\), \(c_2=19\), and a threshold \(n_0=1\) such that:

\[
c_1n\leq T(n)\leq c_2n
\]

for all \(n\geq n_0\). By definition:

\[
T(n)=\Theta(n).
\]

We drop the coefficient 7 and the term 12 when only the growth class is needed. However, if we are predicting actual running time or comparing two implementations at a specific scale, these coefficients can still matter.

### 5.1. Constant factors in \(O\), \(\Omega\), and \(\Theta\)

The three asymptotic notations use constants in different ways:

- \(T(n)=O(g(n))\): there exist \(c>0\) and \(n_0\) such that \(T(n)\leq c g(n)\) for all \(n\geq n_0\).
- \(T(n)=\Omega(g(n))\): there exist \(c>0\) and \(n_0\) such that \(T(n)\geq c g(n)\) for all \(n\geq n_0\).
- \(T(n)=\Theta(g(n))\): there exist \(c_1,c_2>0\) and \(n_0\) such that \(c_1g(n)\leq T(n)\leq c_2g(n)\) for all \(n\geq n_0\).

The constants may differ between the upper bound and the lower bound. We do not need to find them exactly if the goal is only to determine the growth class, but we must ensure they exist and do not depend on \(n\).

### 5.2. Does the factor depend on the input?

An expression like \(100n\) has a fixed coefficient 100, so it belongs to \(\Theta(n)\). But \(n\cdot n\) is not a “coefficient \(n\) multiplying \(n\)” that can be dropped; here the factor varies with the input and forms \(n^2\).

Similarly, one must not drop \(\log n\) in \(n\log n\) on the grounds that “the logarithm is just a factor”. It is not a constant, because its value grows with \(n\).

## 6. When can lower-order terms be dropped?

Suppose the running time is a polynomial:

\[
T(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0,
\]

where \(a_k>0\) and all coefficients are constants. When \(n\) grows large, the highest-degree term dominates the lower-order terms. We have:

\[
T(n)=\Theta(n^k).
\]

Example:

\[
T(n)=4n^3+7n^2+20n+9=\Theta(n^3).
\]

We can drop the terms \(7n^2\), \(20n\), \(9\) and the coefficient 4 when only describing the \(\Theta\) class.

### 6.1. Proof by dividing by the largest term

Divide the expression by \(n^k\):

\[
\frac{T(n)}{n^k}
=a_k+\frac{a_{k-1}}{n}+\cdots+\frac{a_1}{n^{k-1}}+\frac{a_0}{n^k}.
\]

As \(n\to\infty\), every term whose denominator contains a positive power of \(n\) approaches 0. Therefore:

\[
\lim_{n\to\infty}\frac{T(n)}{n^k}=a_k>0.
\]

The ratio approaches a positive constant, so \(T(n)\) and \(n^k\) belong to the same \(\Theta\) class.

### 6.2. Example with a logarithm and a constant

Consider:

\[
T(n)=5n\log_2 n+20n+100.
\]

Changing the base does not change the logarithmic class. For sufficiently large \(n\), \(n\log n\) grows faster than \(n\), and \(n\) grows faster than a constant. Therefore:

\[
T(n)=\Theta(n\log n).
\]

This can be seen by dividing by \(n\log n\):

\[
\frac{T(n)}{n\log_2 n}
=5+\frac{20}{\log_2 n}+\frac{100}{n\log_2 n}
\longrightarrow 5.
\]

The limit is a positive constant, confirming the \(\Theta(n\log n)\) conclusion.

### 6.3. Caution when terms have negative signs

The rule of keeping the highest-order term requires checking signs and the domain. For example:

\[
T(n)=n^2-100n.
\]

For sufficiently large \(n\), the expression is positive and has class \(\Theta(n^2)\). However, for small sizes, the expression can be negative and cannot directly be treated as an operation count. In algorithm analysis, the final cost function must be non-negative; a polynomial expression is usually an exact counting formula or a valid approximation on the appropriate size domain.

If the highest-order terms cancel out because their coefficients sum to 0, one must find the remaining highest-order term with a non-zero coefficient. One must not keep a term that has canceled out.

## 7. Common simplification rules

As \(n\to\infty\), the following rules are very useful:

| Expression | Growth class |
|---|---|
| \(c\), with fixed \(c>0\) | \(\Theta(1)\) |
| \(cn+d\), with fixed \(c>0\) | \(\Theta(n)\) |
| \(an^2+bn+c\), with fixed \(a>0\) | \(\Theta(n^2)\) |
| \(c\log_a n\), with fixed \(a>1,c>0\) | \(\Theta(\log n)\) |
| \(\log_a(n^k)\), with fixed \(a>1,k>0\) | \(\Theta(\log n)\) |
| \(n\log_a n\), with fixed \(a>1\) | \(\Theta(n\log n)\) |
| \(n^k+n^{k-1}+\cdots+1\), with fixed \(k\) | \(\Theta(n^k)\) |

Some general rules:

1. Multiplying a function by a positive constant does not change its \(\Theta\) class.
2. Adding a constant to an unboundedly growing function does not change its \(\Theta\) class.
3. For a sum of non-negative functions, the fastest-growing term usually determines the \(\Theta\) class.
4. Changing between fixed logarithm bases greater than 1 does not change the \(\Theta\) class.
5. A fixed exponent inside a logarithm becomes a multiplicative coefficient outside the logarithm.

These rules assume that the expressions under consideration have appropriate domains and that the coefficients are treated as constants independent of \(n\).

## 8. Comparing growth rates using limits

A systematic way to determine which function grows faster is to examine the ratio:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

If the limit equals a finite positive constant, the two functions belong to the same \(\Theta\) class. If the limit equals 0 and the functions are positive from some threshold onward, \(f\) grows more slowly than \(g\) in the sense that \(f(n)=o(g(n))\). If the limit is infinite, \(f\) grows faster than \(g\).

Example:

\[
\lim_{n\to\infty}\frac{\log n}{n}=0,
\]

so \(\log n=o(n)\).

And:

\[
\lim_{n\to\infty}\frac{n}{n\log n}
=\lim_{n\to\infty}\frac{1}{\log n}=0,
\]

so \(n=o(n\log n)\).

Meanwhile:

\[
\lim_{n\to\infty}\frac{\log_a n}{\log_b n}
=\frac{\ln b}{\ln a},
\]

which is a finite positive constant when \(a,b>1\) are fixed. This once again proves that fixed logarithm bases yield the same \(\Theta\) class.

Limits are not always needed to analyze algorithms. Rules about constants and lower-order terms are often sufficient. However, ratios are a good tool when comparing functions that are not easy to simplify directly.

## 9. Rounding iteration counts: floor and ceiling

In algorithms, the number of loop iterations must be an integer. Mathematical analysis may yield a non-integer logarithmic expression, so floor \(\lfloor x\rfloor\) or ceiling \(\lceil x\rceil\) operations often appear.

For \(n\geq1\), the minimum number of doublings for a variable starting from 1 to reach at least \(n\) is:

\[
k=\lceil\log_2 n\rceil.
\]

Because:

\[
2^k\geq n
\quad\Longleftrightarrow\quad
k\geq\log_2 n.
\]

The number of times a range of \(n\) elements is halved until at most one element remains also has growth order \(\Theta(\log n)\), even though a specific implementation may use floor or ceiling at each step.

For every real number \(x\):

\[
x-1<\lfloor x\rfloor\leq x
\]

and:

\[
x\leq\lceil x\rceil<x+1.
\]

Therefore, floor and ceiling only change the value by less than 1 at most. When \(x\) grows without bound, they do not change the \(\Theta(x)\) class. For example:

\[
\lceil\log_2 n\rceil=\Theta(\log n).
\]

However, when exact iteration counts or termination proofs are needed, floor/ceiling must not be erased too early. They do not affect the asymptotic class, but they remain important for implementation correctness.

## 10. Applications in loop analysis

### 10.1. Variable growing geometrically

~~~text
k = 1
while k < n:
    xu_ly()
    k = 2 * k
~~~

After \(i\) iterations, \(k=2^i\). The loop stops when \(2^i\geq n\), so the number of iterations is \(\lceil\log_2 n\rceil\). Changing the base or dropping rounding does not change the class:

\[
T(n)=\Theta(\log_2 n)=\Theta(\ln n)=\Theta(\log n).
\]

### 10.2. Variable growing arithmetically

~~~text
i = 1
while i < n:
    xu_ly()
    i = i + 1
~~~

The loop runs roughly \(n\) times, so \(T(n)=\Theta(n)\). One cannot replace \(n\) with \(\log n\) merely because a variable has a name or an expression involves some operation; one must solve the loop condition to find the execution count.

### 10.3. Linear outer loop, logarithmic inner loop

~~~text
for i = 1 to n:
    k = 1
    while k < n:
        xu_ly()
        k = 2 * k
~~~

The inner loop runs \(\Theta(\log n)\) times for each iteration of the outer loop. The outer loop runs \(n\) times. The total number of executions of the inner body is:

\[
T(n)=\Theta(n\log n).
\]

Here, base 2 of the logarithm can be changed to another fixed base in \(\Theta\) notation, but the entire factor \(\log n\) cannot be dropped, because it is not a constant.

## 11. Applications in recurrence relations

Change of base often helps simplify the number of levels of a recursion tree. Consider:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

At each level of the recursion tree, the total work outside the recursive child calls is \(\Theta(n)\). Because the problem size halves after each level, the number of levels is about \(\log_2 n\). The total work across the levels is:

\[
\Theta(n)\cdot\Theta(\log_2 n)
=\Theta(n\log n).
\]

By the change-of-base formula, \(\log_2 n\) can be replaced by \(\ln n\) or \(\log_{10}n\) when only describing the growth class:

\[
T(n)=\Theta(n\log n).
\]

In detailed analysis, base 2 still has meaning because each step halves the size. When simplifying the asymptotic result, the fixed base no longer matters.

## 12. Things that must not be omitted

### 12.1. Do not drop factors that depend on \(n\)

In:

\[
T(n)=n\cdot\log n,
\]

the factor \(\log n\) grows with \(n\), so it is not a constant coefficient. The result is \(\Theta(n\log n)\), not \(\Theta(n)\).

### 12.2. Do not change base without recalculating when the base varies with \(n\)

The expression \(\log_n n=1\) is completely different from \(\log_2 n\). The change-of-base formula still holds, but the factor \(1/\log_b n\) now depends on \(n\), so it cannot be dropped as a constant.

### 12.3. Do not drop the largest term if its coefficient is 0

If after simplification the coefficient of \(n^k\) is 0, one must consider the next-degree term. The growth class is determined by the highest-degree term that actually remains with a non-zero coefficient.

### 12.4. Do not use simplification to alter the specification

Asymptotic notation ignores constant factors and lower-order terms, but it does not ignore problem requirements, output costs, or input constraints. If an algorithm must output \(k\) results, a cost of at least \(\Omega(k)\) still exists, even if another part of the cost has a lower growth class.

### 12.5. Do not infer actual running time solely from the \(\Theta\) class

Two algorithms in the same \(\Theta(n)\) class can have vastly different constant factors. A \(100n\) algorithm can be slower than a \(2n\) algorithm at all practical sizes, even though both are linear. Asymptotic analysis describes trends, while empirical measurement helps evaluate constants, memory, I/O, and hardware.

## 13. Composite example: simplifying a cost expression

Suppose an algorithm's operation count gives:

\[
T(n)=6n\log_2 n+4n+3\log_{10}n+25.
\]

We proceed step by step:

1. Change bases to unify logarithms if needed. Since \(\log_2 n=\Theta(\log_{10}n)\), the two bases have the same growth class.
2. The term \(6n\log_2 n\) grows faster than \(4n\), because the ratio between them has a \(\log n\) factor that grows without bound.
3. The term \(n\) grows faster than \(\log n\), so \(3\log_{10}n\) is also a lower-order term.
4. The constant 25 does not determine the growth rate when \(n\) is large.

Conclusion:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

One way to verify is to divide the entire expression by \(n\log_2 n\). The first term approaches 6; the remaining terms approach 0. The ratio approaches a positive constant, confirming the \(\Theta(n\log n)\) class.

## 14. Procedure for simplifying expressions in analysis

When given a cost expression, follow this sequence:

1. **Identify input variables:** explicitly state \(n\) or the independent parameters and the value domain under consideration.
2. **Check logarithm bases:** ensure bases are valid; if changing bases, determine whether the conversion factor is truly a constant or depends on the input.
3. **Simplify logarithms:** use product, quotient, and power rules to put the expression in an easy-to-compare form.
4. **Group terms:** identify the fastest-growing term, while checking that its coefficient is non-zero and that the functions have appropriate signs.
5. **Eliminate constant factors:** drop only coefficients that do not depend on input size.
6. **Eliminate lower-order terms:** show that they are bounded by the dominant term from a sufficiently large threshold onward.
7. **Choose notation:** use \(O\) for an upper bound, \(\Omega\) for a lower bound, and \(\Theta\) when both bounds have the same order.
8. **Retain information needed for practical decisions:** if comparing running times at a concrete scale, do not eliminate constant factors from the measurement model.

## 15. Self-check

**Question 1.** Write \(\log_a n\) in terms of base-\(b\) logarithm.

**Answer:** \(\log_a n=\log_b n/\log_b a\), for \(a,b>0\), \(a,b\ne1\), and \(n>0\).

**Question 2.** Why do \(\log_2 n\) and \(\ln n\) have the same \(\Theta\) class?

**Answer:** Because \(\log_2 n=\ln n/\ln2\), where \(1/\ln2\) is a positive constant independent of \(n\).

**Question 3.** Can \(\log_n n\) be regarded as having the same growth class as \(\log_2 n\)?

**Answer:** No. \(\log_n n=1\), while \(\log_2 n\) grows without bound. The base \(n\) depends on the input size, so the change-of-base factor is not a constant.

**Question 4.** Simplify \(8n^3+5n^2+20\) in \(\Theta\) notation.

**Answer:** \(\Theta(n^3)\), because the highest-degree term has a fixed positive coefficient and dominates lower-order terms when \(n\) is sufficiently large.

**Question 5.** Simplify \(\log_2(n^5)+7\log_{10}n+4\).

**Answer:** \(\Theta(\log n)\), because \(\log_2(n^5)=5\log_2 n\), logarithms with fixed bases belong to the same \(\Theta\) class, and 4 is a constant.

**Question 6.** Why cannot the \(\log n\) factor in \(n\log n\) be dropped?

**Answer:** Because \(\log n\) grows with \(n\) and is not a constant. Therefore \(n\log n\) grows faster than \(n\) and does not belong to \(\Theta(n)\).

**Question 7.** What is the minimum number of doublings for the variable \(k=1\) to reach at least \(n\)?

**Answer:** \(\lceil\log_2 n\rceil\) for \(n\geq1\). In asymptotic analysis, this count belongs to \(\Theta(\log n)\).

**Question 8.** When can constant coefficients in a time expression be dropped, and when should they not be dropped?

**Answer:** They can be dropped when determining the asymptotic growth class and the coefficient does not depend on the input. When predicting actual running time or comparing two implementations at finite sizes, constant coefficients can still decide the outcome.

## Conclusion

Change of logarithm base is an exact transformation; when all bases are fixed and greater than 1, it only produces a positive factor independent of input size. Therefore, all logarithms with fixed bases belong to the same \(\Theta(\log n)\) class. Similarly, in a cost expression, constant coefficients and lower-order terms can be dropped when finding the growth rate, provided the coefficient truly does not depend on \(n\), the dominant term does not cancel out, and the expression is considered on a sufficiently large domain. These simplifications help compare algorithms by scale, but do not replace analyzing assumptions, proving bounds, and measuring performance in a real environment.
