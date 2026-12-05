# Exponents, logarithms, and essential transformation rules

When analyzing algorithms, we often encounter expressions such as \(2^k\), \(n^3\), \(\log_2 n\), or \(n^{\log_2 3}\). These expressions appear when counting loop iterations, determining the height of a recursion tree, computing the number of elements after each halving, and comparing the growth rates of algorithms. Mastering the rules for exponents and logarithms helps transform those expressions into forms that are easy to read, compare, and prove.

This lesson presents definitions, calculation rules, change of base, relationships commonly used in complexity analysis, and transformation mistakes that are easy to make. In algorithm examples, \(n\) is usually the input size and the bases are treated as positive constants.

## 1. Conventions and notation

- \(a^k\) is the power with base \(a\) and exponent \(k\). For example, \(2^4=16\).
- \(\log_a x\) is the base-\(a\) logarithm of \(x\), i.e., the number \(y\) satisfying \(a^y=x\).
- \(\ln x\) is the natural logarithm, with base \(e\), where \(e\approx 2.71828\).
- In algorithm analysis, the notation \(\log n\) usually denotes a logarithm with a fixed base greater than 1. When we only care about the asymptotic growth class, we often do not need to write the base.

For the real logarithm in \(\log_a x\) to be defined, we need \(a>0\), \(a\ne 1\), and \(x>0\). For powers with integer exponents, the base can be negative; however, the transformations using logarithms in this lesson assume both the base and the argument lie within the domain stated above.

## 2. Exponents and basic rules

For \(a\ne 0\) and integers \(m,n\), we have:

| Rule | Formula | Meaning |
|---|---|---|
| Multiplying with the same base | \(a^m\cdot a^n=a^{m+n}\) | Add the exponents |
| Dividing with the same base | \(a^m/a^n=a^{m-n}\) | Subtract the exponents |
| Power of a power | \((a^m)^n=a^{mn}\) | Multiply the exponents |
| Power of a product | \((ab)^n=a^n b^n\) | Distribute the exponent over the factors |
| Power of a quotient | \((a/b)^n=a^n/b^n\), \(b\ne0\) | Distribute the exponent over the numerator and denominator |
| Zero exponent | \(a^0=1\) | For \(a\ne0\) |
| Negative exponent | \(a^{-n}=1/a^n\) | Convert to the reciprocal |

Examples:

\[
2^3\cdot 2^5=2^{3+5}=2^8=256,
\qquad
\frac{5^7}{5^2}=5^{7-2}=5^5.
\]

\[
(3^2)^4=3^{2\cdot4}=3^8,
\qquad
4^{-2}=\frac{1}{4^2}=\frac{1}{16}.
\]

For a positive base \(a>0\), the exponent can be extended to real numbers. In particular, if \(r=p/q\) with \(q>0\), then \(a^{p/q}=\sqrt[q]{a^p}\). This extension is useful when solving equations and transforming expressions, but in many algorithm loops the exponent remains an integer.

### 2.1. Exponents representing growth

If \(a>1\), the sequence \(a^0,a^1,a^2,\ldots\) grows exponentially. If \(0<a<1\), the positive values decrease toward 0. Therefore, in running-time analysis, the expression \(a^n\) with \(a>1\) typically describes exponential growth.

A commonly encountered sum is the geometric series:

\[
1+r+r^2+\cdots+r^k=
\begin{cases}
\dfrac{r^{k+1}-1}{r-1}, & r\ne1,\\[6pt]
k+1, & r=1.
\end{cases}
\]

When \(r>1\) is a constant, this sum has order \(\Theta(r^k)\), because the last term dominates the sum. For example:

\[
1+2+4+\cdots+2^k=2^{k+1}-1=\Theta(2^k).
\]

If \(0<r<1\), the sum \(1+r+\cdots+r^k\) is upper-bounded by \(1/(1-r)\), so it has order \(\Theta(1)\) as \(k\) grows. If \(r=1\), the sum has \(k+1\) terms equal to 1 and equals \(\Theta(k)\).

## 3. Logarithms and basic rules

The logarithm is the inverse operation of exponentiation. For \(a>0\), \(a\ne1\), \(x>0\):

\[
y=\log_a x\quad\Longleftrightarrow\quad a^y=x.
\]

For example, \(\log_2 8=3\) because \(2^3=8\); \(\log_{10}1000=3\) because \(10^3=1000\). Some basic values:

\[
\log_a 1=0,\qquad \log_a a=1,\qquad
\log_a(a^x)=x,\qquad a^{\log_a x}=x.
\]

For \(x,y>0\), we have the following rules:

| Rule | Formula |
|---|---|
| Logarithm of a product | \(\log_a(xy)=\log_a x+\log_a y\) |
| Logarithm of a quotient | \(\log_a(x/y)=\log_a x-\log_a y\) |
| Logarithm of a power | \(\log_a(x^r)=r\log_a x\) |
| Logarithm of 1 | \(\log_a 1=0\) |
| Logarithm of the base | \(\log_a a=1\) |

Example:

\[
\log_2(8n^3)=\log_2 8+\log_2(n^3)
=3+3\log_2 n,\qquad n>0.
\]

One point to remember: a logarithm does not turn a sum into a sum of logarithms. In general,

\[
\log_a(x+y)\ne \log_a x+\log_a y.
\]

For instance, \(\log_2(2+2)=2\), while \(\log_2 2+\log_2 2=2\) happens to be equal by coincidence; but with \(x=1,y=2\), \(\log_2(1+2)=\log_2 3\) whereas \(\log_2 1+\log_2 2=1\), two different results. The rules for splitting logarithms apply only to multiplication, division, and exponentiation as shown in the table above.

## 4. Change of logarithm base

For two valid bases \(a,b\) and \(x>0\), the change-of-base formula is:

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}.
\]

We can choose \(b=10\) or \(b=e\), hence:

\[
\log_a x=\frac{\ln x}{\ln a}.
\]

Example:

\[
\log_2 n=\frac{\ln n}{\ln2},
\qquad
\log_3 n=\frac{\ln n}{\ln3}.
\]

It follows that:

\[
\log_2 n=\frac{\ln3}{\ln2}\,\log_3 n.
\]

The factor \(\ln3/\ln2\) is a positive constant. Therefore, for fixed bases greater than 1, two logarithmic functions differ only by a constant factor and belong to the same asymptotic growth class:

\[
\log_a n=\Theta(\log_b n),\qquad \text{fixed } a,b>1.
\]

This is why when writing complexity, we often write \(O(\log n)\) without needing to specify the base. However, the condition that the base is fixed is very important. One cannot arbitrarily treat \(\log_n x\) as equivalent to \(\log_2 x\), because the base \(n\) varies with the input size.

## 5. Transformations commonly used in algorithm analysis

### 5.1. Converting a power of a logarithm into a power of the input

For \(a>0\), \(b>1\), \(n>0\), we have:

\[
\boxed{a^{\log_b n}=n^{\log_b a}}.
\]

To see this formula, let \(t=\log_b n\), which implies \(b^t=n\). By change of base, \(\log_b a\) is a constant and:

\[
a^t=(b^t)^{\log_b a}=n^{\log_b a}.
\]

Examples:

\[
8^{\log_2 n}=n^{\log_2 8}=n^3,
\qquad
3^{\log_9 n}=n^{\log_9 3}=n^{1/2}=\sqrt n.
\]

This transformation helps recognize that an expression that looks like an exponential function of a logarithm is actually a power function of \(n\).

### 5.2. Bringing an exponent down in front of a logarithm

For \(a>0\), \(a\ne1\), \(n>0\), and a real number \(c\):

\[
\log_a(n^c)=c\log_a n.
\]

Therefore, \(\log_2(n^5)=5\log_2 n\). In asymptotic analysis, multiplying \(\log n\) by a positive constant does not change the \(\Theta(\log n)\) class.

### 5.3. Finding the number of repeated multiplications or divisions needed

Suppose we need to find the smallest integer \(k\) such that \(a^k\ge n\), with \(a>1\) and \(n>0\). Taking the base-\(a\) logarithm of both sides:

\[
a^k\ge n\quad\Longleftrightarrow\quad k\ge\log_a n.
\]

Since \(k\) is an integer, the smallest value is \(\lceil\log_a n\rceil\). Similarly, to reduce a quantity from \(n\) down to at most 1 by dividing by \(a\) at each step, approximately \(\log_a n\) steps are needed.

For example, if at each step a loop multiplies the variable \(i\) by 2, the values of \(i\) are \(1,2,4,8,\ldots\). After \(k\) updates, \(i=2^k\). The number of updates for \(i\) to reach or exceed \(n\) is \(\lceil\log_2 n\rceil\), so the loop takes \(\Theta(\log n)\) time.

### 5.4. Interval between two consecutive powers

For \(n\ge1\), let \(k=\lfloor\log_2 n\rfloor\). Then:

\[
2^k\le n<2^{k+1}.
\]

This relation tells us that the exponent \(k\) is the largest integer such that \(2^k\) does not exceed \(n\). It is commonly used to determine the number of bits needed to represent a positive integer, or to determine the level of a tree whose number of branches grows as powers of 2.

## 6. Comparing growth rates

In algorithm analysis, we need to know which function grows faster as \(n\) becomes large. With constants \(k>0\), \(\varepsilon>0\), \(c>0\), and fixed \(a,b\) satisfying \(1<a<b\), the commonly used relations are:

\[
(\log n)^k=o(n^\varepsilon),
\qquad
n^c=o(a^n),
\qquad
a^n=o(b^n).
\]

These relations express three things:

1. Any fixed power of a logarithm grows more slowly than any positive power of \(n\).
2. An exponential function with a fixed base greater than 1 eventually grows faster than any polynomial of fixed degree.
3. Between two exponential functions with fixed bases greater than 1, the larger base produces a faster growth rate.

A familiar growth order, with \(0<\varepsilon<c\) and the remaining parameters being appropriate constants, is:

\[
1\ \prec\ \log n\ \prec\ (\log n)^k\ \prec\ n^\varepsilon\ \prec\ n^c\ \prec\ a^n\ \prec\ n!\ \prec\ n^n.
\]

The notation \(f\prec g\) here means \(f(n)=o(g(n))\), i.e., the ratio \(f(n)/g(n)\) approaches 0 as \(n\) increases without bound. To compare a polynomial with an exponential function, one can take the natural logarithm: comparing \(n^c\) with \(a^n\) is equivalent to comparing \(c\ln n\) with \(n\ln a\). Because \(\ln a>0\) and \(\ln n/n\) approaches 0, the term \(n\ln a\) eventually becomes much larger.

One should not use the order above while ignoring the conditions on constants. For example, \(n^{100}\) can be larger than \(2^n\) at many small values of \(n\), even though in the long run \(2^n\) will surpass \(n^{100}\). Asymptotic analysis describes trends when the input is sufficiently large, not necessarily predicting exact running times at all practical sizes.

## 7. Applications in algorithmic structures

### 7.1. Loops that multiply or divide the control variable

Consider the pseudocode:

```text
i = 1
while i < n:
    xử_lý_một_công_việc()
    i = 2 * i
```

After the \(j\)-th update, the value of \(i\) is \(2^j\). The loop stops when \(2^j\ge n\), so the number of iterations grows as \(\log_2 n\). If the processing inside each iteration has constant cost, the total time is \(\Theta(\log n)\).

Similarly, a loop that reduces a variable using integer division by 2 also typically has \(\Theta(\log n)\) iterations, provided each step reduces the variable to a constant fraction of its previous value and stops when the variable is sufficiently small.

### 7.2. Binary search

In binary search on a sorted sequence, each step eliminates at least roughly half of the search range. If there are \(n\) elements initially, after \(t\) steps the number of remaining elements does not exceed roughly \(n/2^t\). To make the remaining range have size at most 1, we need:

\[
\frac{n}{2^t}\le1
\quad\Longrightarrow\quad
t\ge\log_2 n.
\]

Therefore, the number of steps is \(\Theta(\log n)\). If each step only performs a constant-cost number of comparisons and updates, the time of binary search is \(O(\log n)\).

### 7.3. Uniformly branching trees

A tree with a fixed branching factor \(b>1\) and height \(h\) has at most \(b^h\) nodes at level \(h\). If the number of nodes at the last level is approximately \(n\), we have \(b^h\approx n\), so:

\[
h\approx\log_b n.
\]

This is the origin of many logarithmic expressions in balanced search trees, decision trees, and divide-and-conquer algorithms. One must distinguish the height of a tree from the total number of nodes: if every level has a number of nodes growing exponentially, the total number of nodes up to level \(h\) is usually computed using the geometric series in Section 2.1.

## 8. Clarifying easily confused notation

The expression \((\log n)^2\) means the square of the logarithm. In some texts, authors write \(\log^2 n\) with the same meaning. Meanwhile, the iterated logarithm is \(\log(\log n)\), often written explicitly as \(\log\log n\). These two expressions grow very differently:

\[
\log\log n\ll \log n\ll(\log n)^2.
\]

When reading or writing technical documents, parentheses should be used to eliminate ambiguity. In addition:

- \(\log_a(xy)\) is split into a sum because the inside is multiplication; \(\log_a(x+y)\) must not be split in the same way.
- \((a^m)^n\) has exponent \(mn\); whereas \(a^m a^n\) has exponent \(m+n\).
- Change of base produces a constant factor only when both bases are fixed. If a base depends on \(n\), that dependence must be kept during analysis.
- When dropping the base in the notation \(\log n\), it should be implicitly understood that the base is a constant greater than 1.
- Logarithmic formulas require positive arguments. Do not apply them to expressions outside the domain.

## 9. Worked composite examples

**Example 1 — Simplifying an expression.** For \(n>0\), simplify \(\log_2(32n^4)\).

We have \(32=2^5\), so:

\[
\log_2(32n^4)=\log_2 32+\log_2(n^4)
=5+4\log_2 n.
\]

**Example 2 — Converting to a power of \(n\).** Simplify \(16^{\log_2 n}\), for \(n>0\).

Since \(16=2^4\), applying the conversion formula gives:

\[
16^{\log_2 n}=n^{\log_2 16}=n^4.
\]

**Example 3 — Counting loop iterations.** A loop starts with \(i=1\), assigns \(i=3i\) after each iteration, and stops when \(i\ge n\). After \(k\) updates, \(i=3^k\). The stopping condition is equivalent to \(k\ge\log_3 n\). Since each iteration has constant cost, the running time is \(\Theta(\log_3 n)=\Theta(\log n)\).

**Example 4 — Comparing two logarithm bases.** Consider \(\log_2 n\) and \(\log_{10}n\). By the change-of-base formula:

\[
\log_2 n=\frac{\ln10}{\ln2}\log_{10}n.
\]

The ratio between the two expressions is a constant, so they have the same order \(\Theta(\log n)\).

**Example 5 — Computing total work across levels.** An algorithm performs \(1,2,4,\ldots,2^k\) operations at consecutive levels. The total number of operations is:

\[
1+2+4+\cdots+2^k=2^{k+1}-1.
\]

If \(2^k\) has the same order as \(n\), the total number of operations has order \(\Theta(n)\). There is no need to sum each level individually once this is recognized as a geometric series.

## 10. How to apply this when analyzing an algorithm

When encountering an expression with exponents or logarithms, you can process it in the following order:

1. **Determine the domain and base.** Check that the logarithm argument is positive, the logarithm base is valid, and whether the base is a constant.
2. **Normalize the expression.** Use exponent rules to combine or split exponents; use logarithm rules for products, quotients, and powers.
3. **Change the base when comparison is needed.** Convert to \(\ln\) or a convenient base, while identifying which factors are constants.
4. **Relate to the number of steps of the algorithm.** If a quantity is multiplied or divided by a constant at each step, set up an equation of the form \(a^k\approx n\) to deduce \(k\approx\log_a n\).
5. **Compare growth rates.** Bring expressions to familiar forms such as \(\log n\), \((\log n)^k\), \(n^c\), or \(a^n\), then apply the appropriate asymptotic relations.

The result of the transformation needs to be interpreted according to the actual structure of the algorithm. A \(\log n\) expression usually appears when the problem size shrinks by a fixed ratio; an \(a^n\) expression usually appears when the number of cases grows exponentially. Recognizing the origin of the expression helps verify whether the calculation accurately describes the number of steps or amount of work.

## 11. Self-check

1. Simplify \(5^3\cdot5^4/5^2\).
2. Write \(\log_2(4n^3)\) as a constant plus a multiple of \(\log_2 n\).
3. Convert \(9^{\log_3 n}\) into a power of \(n\).
4. Explain why a loop that multiplies its control variable by 2 after each iteration has \(\Theta(\log n)\) iterations, if the variable starts at 1 and stops when it reaches at least \(n\).
5. Why can we replace \(\log_2 n\) with \(\log_{10}n\) when considering only the \(\Theta\) class, yet cannot apply that argument to a base that varies with \(n\)?

**Suggested answers:**

1. \(5^{3+4-2}=5^5\).
2. \(2+3\log_2 n\), because \(4=2^2\).
3. \(n^{\log_3 9}=n^2\).
4. After \(k\) updates, the variable has value \(2^k\); the stopping condition gives \(k\) on the order of \(\log_2 n\), and each iteration has constant cost.
5. Two fixed bases only change the logarithm by a constant factor. If the base depends on \(n\), the change-of-base factor may also depend on \(n\), so it cannot be dropped as a constant.
