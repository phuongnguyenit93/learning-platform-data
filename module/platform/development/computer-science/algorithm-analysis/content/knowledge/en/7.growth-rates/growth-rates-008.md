# Logarithm base is a constant factor, while exponential base creates huge differences

*Chapter: Growth Rates*

In algorithm analysis, we often encounter two expressions \(O(\log n)\) and \(O(a^n)\). Both have a "base", yet the role of the base is very different. For a logarithm with a fixed base greater than 1, changing from base 2 to base 10 only alters a constant multiplicative factor, so it does not change the asymptotic order. For an exponential function \(a^n\), replacing base 2 with 3 causes the ratio of the two values to grow as \((3/2)^n\); the difference can become huge as \(n\) increases.

This distinction helps us read results correctly, such as binary search \(O(\log n)\), enumerating all subsets \(O(2^n)\), or trying all three-state assignments \(O(3^n)\). Two algorithms belonging to the same broad growth group can still differ substantially in the number of steps executed.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. The lesson focuses on the meaning of the base in logarithms and exponentials, as well as how to compare those growth rates.

## 1. Two kinds of bases, two different roles

Logarithm and exponentiation are two interrelated operations:

\[
y=\log_b x\quad\Longleftrightarrow\quad b^y=x
\]

where \(b>0\), \(b\ne1\), and \(x>0\). When analyzing growth rates, we typically examine:

- **Logarithm:** \(\log_b n\), with a fixed base \(b>1\).
- **Exponential:** \(a^n\), with a fixed base \(a>1\) and exponent \(n\) growing with input size.

In a logarithmic expression, changing a fixed base only multiplies the entire function by a constant. In an exponential expression, changing the base alters the multiplicative coefficient of \(n\) when rewritten under a common base, meaning it changes the exponential growth rate.

The condition "fixed base" is very important. If the base also depends on \(n\), we must analyze the new expression such as \(\log_{b(n)}n\) or \(a(n)^n\), and cannot mechanically apply conclusions meant for constant bases.

## 2. Why does changing the logarithm base not change the asymptotic order?

For two fixed bases \(b,c>1\), the change-of-base formula states:

\[
\log_b n=\frac{\ln n}{\ln b},\qquad
\log_c n=\frac{\ln n}{\ln c}.
\]

It follows that:

\[
\log_b n=\frac{\ln c}{\ln b}\log_c n.
\]

Because \(b,c\) are constants, the ratio \(\frac{\ln c}{\ln b}\) is also a positive constant. Therefore:

\[
\boxed{\log_b n=\Theta(\log_c n)}
\]

for all fixed bases \(b,c>1\).

Example:

\[
\log_2 n=(\log_2 10)\log_{10}n.
\]

The factor \(\log_2 10\) does not depend on \(n\), so:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

This is why algorithm analysis textbooks often write \(O(\log n)\) without stating a base. The base is usually understood to be a constant greater than 1; if the exact number of levels in a specific algorithm is needed, we can explicitly write \(\log_2 n\).

### 2.1. Meaning in binary search

Binary search repeatedly halves the interval under consideration. After \(t\) divisions, the remaining size does not exceed:

\[
\frac{n}{2^t}.
\]

For the interval to have at most one element left, we need \(2^t\ge n\), i.e.:

\[
t\ge\log_2 n.
\]

Therefore the number of steps is \(O(\log_2 n)\). If written using base-10 logarithms, the number of steps does not change; only the mathematical expression is multiplied by a base-conversion constant. The algorithm still has \(\Theta(\log n)\) complexity.

### 2.2. The logarithm base must be a constant

The above conclusion assumes \(b\) and \(c\) do not change as \(n\) increases. If the base is \(b(n)\), the formula:

\[
\log_{b(n)}n=\frac{\ln n}{\ln b(n)}
\]

shows that the denominator also changes with \(n\). In that case the result can differ completely from \(\Theta(\log n)\).

Examples:

- \(\log_2 n=\Theta(\log n)\).
- \(\log_n n=1\), for \(n>1\).
- \(\log_{\sqrt n}n=2\), for \(n>1\).

Because the bases in the latter two examples depend on \(n\), we cannot treat changing the base as multiplying by a fixed constant.

## 3. The base of an exponential directly affects growth rate

Consider two functions:

\[
f(n)=a^n,\qquad g(n)=b^n,
\]

with constants \(a,b>1\).

Their ratio is:

\[
\frac{f(n)}{g(n)}
=\frac{a^n}{b^n}
=\left(\frac{a}{b}\right)^n.
\]

There are three cases:

1. If \(a>b\), then \((a/b)^n\to\infty\). Therefore \(a^n\) grows faster than \(b^n\), and \(b^n=o(a^n)\).
2. If \(a<b\), then \((a/b)^n\to0\). Then \(a^n=o(b^n)\).
3. If \(a=b\), the two functions are equal.

Thus, for two fixed bases greater than 1:

\[
a>b\quad\Longrightarrow\quad b^n=o(a^n).
\]

Unlike logarithms, two exponential functions with different bases do not usually belong to the same \(\Theta\) order. A larger base creates a gap that grows exponentially with \(n\).

## 4. Example: 2^n and 3^n

Consider:

\[
f(n)=2^n,\qquad g(n)=3^n.
\]

Ratio:

\[
\frac{g(n)}{f(n)}=\left(\frac32\right)^n.
\]

This ratio grows without bound as \(n\) increases. Therefore \(3^n\) is not merely larger than \(2^n\) by a fixed factor; the gap between them grows ever larger.

| \(n\) | \(2^n\) | \(3^n\) |
|---:|---:|---:|
| 5 | 32 | 243 |
| 10 | 1,024 | 59,049 |
| 20 | 1,048,576 | 3,486,784,401 |

The numbers in the table illustrate that the difference already grows sharply even at moderate sizes. Asymptotically:

\[
2^n=o(3^n),\qquad 2^n\notin\Theta(3^n).
\]

## 5. Both being exponential does not mean equivalent

In complexity analysis, we sometimes group algorithms into the exponential-time category. For example:

\[
2^n,\quad 3^n,\quad 10^n.
\]

For any constant \(a>1\), we can write:

\[
a^n=2^{n\log_2 a}=2^{\Theta(n)}.
\]

Therefore, \(2^n\), \(3^n\), and \(10^n\) all have the form \(2^{\Theta(n)}\). However, that does not mean they are \(\Theta\) of one another:

\[
2^n=o(3^n),\qquad 3^n=o(10^n).
\]

The two statements answer two different questions:

- \(a^n=2^{\Theta(n)}\) says that the function belongs to the group of exponential growth in \(n\), with a positive coefficient in the exponent.
- Whether \(a^n\) and \(b^n\) have the same \(\Theta\) order is a question comparing the ratio of the two functions. When \(a\ne b\), the ratio or its reciprocal grows unboundedly, so they do not share the same \(\Theta\) order.

When classifying complexity broadly, we can call both exponential time. When choosing a practical algorithm or optimizing a combinatorial algorithm, the base remains very important.

## 6. External multiplicative coefficient differs from base in the exponent

Compare two expressions:

\[
f(n)=100\cdot2^n,\qquad g(n)=3^n.
\]

One expression has a coefficient of 100, while the other has a larger base. Ratio:

\[
\frac{g(n)}{f(n)}
=\frac{1}{100}\left(\frac32\right)^n.
\]

Since \((3/2)^n\) grows unboundedly, eventually \(3^n\) will exceed \(100\cdot2^n\), and the ratio continues to grow. A fixed coefficient of 100 cannot forever compensate for a smaller base.

In general, for fixed \(C,D>0\) and \(a>b>1\):

\[
\frac{C b^n}{D a^n}
=\frac{C}{D}\left(\frac ba\right)^n\longrightarrow0.
\]

Therefore:

\[
C b^n=o(D a^n).
\]

### 6.1. Yet coefficients can still matter for finite n

Asymptotic notation describes the trend when \(n\) is sufficiently large. For small or medium sizes, coefficients and fixed costs can make actual running-time order differ from the eventual trend.

For example, an algorithm costing \(1000\cdot n\) can be slower than an algorithm costing \(n^2\) when \(n\) is still small. As \(n\) grows sufficiently large, \(n^2\) will eventually surpass \(1000n\). Similarly, \(100\cdot2^n\) can be larger than \(3^n\) at some small values, even though \(3^n\) grows faster in the long run.

Therefore, we must distinguish:

- Asymptotic comparison: which function grows faster as \(n\to\infty\).
- Empirical comparison: which algorithm runs faster at specific sizes and on specific hardware.

## 7. A base close to 1 still creates exponential growth

A base only slightly greater than 1 still produces an exponential function:

\[
f(n)=1.01^n.
\]

This function grows slower than \(2^n\), yet still grows faster than every fixed polynomial when \(n\) is sufficiently large. The ratio:

\[
\frac{2^n}{1.01^n}
=\left(\frac{2}{1.01}\right)^n
\]

grows without bound. Therefore \(1.01^n=o(2^n)\).

This also shows that the label "exponential time" is quite broad. Two algorithms can both take exponential time, yet one can be practically useful at substantially larger sizes thanks to a smaller base.

### 7.1. The base must be greater than 1

For the function \(a^n\) as \(n\) increases:

- \(a>1\): the function grows exponentially.
- \(a=1\): the function always equals 1.
- \(0<a<1\): the function decays toward 0.

In running-time analysis, cost is usually non-negative and does not decay toward 0 in this manner; when saying an algorithm has exponential time, we usually consider a fixed base \(a>1\).

## 8. Comparing exponentials using logarithms

When expressions are complex, taking the natural logarithm helps convert multiplication into addition and brings exponents down in front:

\[
\ln(a^n)=n\ln a.
\]

To compare \(a^n\) and \(b^n\), we compare:

\[
n\ln a\quad\text{and}\quad n\ln b.
\]

Since \(n>0\), the ordering is determined by \(\ln a\) and \(\ln b\), that is, by \(a\) and \(b\).

More generally, to compare:

\[
a^{u(n)}\quad\text{and}\quad b^{v(n)},
\]

with \(a,b>1\), compare:

\[
u(n)\ln a\quad\text{and}\quad v(n)\ln b.
\]

For example, compare \(2^n\) and \(4^{n/2}\):

\[
4^{n/2}=(2^2)^{n/2}=2^n.
\]

The two functions are equal. Having different bases is not enough to conclude one function is larger; the exponent must also be taken into account.

Another example:

\[
2^{2n}=4^n.
\]

Here too the two expressions represent the exact same function. The comparison rule must examine the entire expression, not just look at the number in the base position.

## 9. Exponentials and polynomials

For every constant \(a>1\) and every fixed exponent \(k>0\):

\[
n^k=o(a^n).
\]

That is, an exponential function with a fixed base greater than 1 eventually grows faster than every fixed polynomial.

This can be seen by taking the logarithm:

\[
\ln\left(\frac{n^k}{a^n}\right)
=k\ln n-n\ln a.
\]

Because \(\ln a>0\) is a constant and \(\ln n/n\to0\), the \(n\ln a\) component eventually becomes much larger than \(k\ln n\). Therefore:

\[
\frac{n^k}{a^n}\longrightarrow0.
\]

### 9.1. Consequences for algorithms

An \(O(n^5)\) algorithm eventually grows slower than a \(\Theta(1.01^n)\) algorithm, even if at small sizes the exponential algorithm may have low constants. For sufficiently large inputs, exponential growth will dominate.

This explains why brute-force algorithms with \(2^n\) or \(3^n\) time are usually suitable only for small sizes, whereas polynomial algorithms usually scale better asymptotically.

### 9.2. High-degree polynomials and small exponential bases

One should not infer that exponentials are always faster across all practical sizes. For instance \(n^{100}\) has a fixed polynomial degree, while \(1.001^n\) is exponential. The exponential will eventually surpass the polynomial, yet the crossover point can be huge. When choosing an implementation, one needs to check the expected input domain and measure empirically, while not confusing finite results with asymptotic conclusions.

## 10. Example in algorithms: enumerating all subsets

An \(n\)-element set has \(2^n\) subsets, because each element has two independent choices: selected or not selected.

One way to enumerate using bitmasks:

~~~python
def duyet_tap_con(a):
    n = len(a)
    for mask in range(1 << n):
        tap_con = []
        for i in range(n):
            if mask & (1 << i):
                tap_con.append(a[i])
        xu_ly(tap_con)
~~~

The outer loop runs \(2^n\) times. Each iteration may check \(n\) bits, so this direct implementation runs in \(O(n2^n)\) time, not counting the cost of processing the subset. If only counting the number of subsets generated, the quantity is \(2^n\).

If a problem has three states for each element, such as assigning to group A, group B, or skipping, the number of configurations is:

\[
3^n.
\]

The ratio of configuration counts:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n.
\]

Thus increasing from two choices to three choices per element can make the search space exponentially larger. This is a major difference even though the number of choices increases by only one per element.

## 11. Exponential base in brute-force and backtracking algorithms

A backtracking algorithm usually builds a solution step by step. If at each step there are at most \(b\) choices and the depth is \(n\), the full search tree can have at most:

\[
1+b+b^2+\cdots+b^n
=\frac{b^{n+1}-1}{b-1}
\]

nodes for \(b>1\). This sum is \(O(b^n)\).

In many problems, branches are pruned early so the number of nodes actually visited can be much smaller. However, the worst-case bound can still depend on the branching base \(b\). Reducing the number of choices at each step from \(b=3\) to \(b=2\) can yield a gap ratio growing as \((3/2)^n\) in the full-tree model.

### 11.1. Pruning can change the actual node count

If the algorithm checks conditions and eliminates a branch before going deeper, the actual search tree can be smaller than the full tree. When analyzing:

- The maximum branching factor gives a simple worst-case bound.
- The number of remaining branches after pruning reflects problem structure.
- An expected bound may be appropriate if choice ordering or data has randomness.

One should not take \(b^n\) as the exact node count if branches are uneven or pruned. One must count the actual tree or establish an appropriate bound.

## 12. Coefficients inside the exponent also matter

Two expressions:

\[
2^n\quad\text{and}\quad2^{0.1n}
\]

are both exponential in \(n\), because:

\[
2^{0.1n}=(2^{0.1})^n.
\]

Yet the effective base \(2^{0.1}\) is smaller than 2. The ratio:

\[
\frac{2^n}{2^{0.1n}}=2^{0.9n}
\]

grows exponentially. Therefore the multiplicative coefficient of \(n\) inside the exponent also has a major impact.

In algorithms solving combinatorial problems, we often try to reduce the exponent from \(n\) down to \(cn\) with \(0<c<1\), or reduce the effective base. These improvements can make a much larger difference than reducing an external multiplicative coefficient.

### 12.1. General comparison

For \(a,b>1\) and \(c,d>0\):

\[
a^{cn}\quad\text{and}\quad b^{dn}
\]

can be compared via:

\[
c\ln a\quad\text{and}\quad d\ln b.
\]

If \(c\ln a<d\ln b\), then:

\[
a^{cn}=o(b^{dn}).
\]

This is a useful way to compare when two algorithms differ in both base and exponent.

## 13. When the exponential base is not fixed

The conclusions about \(a^n\) above assume \(a>1\) is a constant. If the base is a function of \(n\), direct analysis is needed.

Example:

\[
\left(1+\frac1n\right)^n\longrightarrow e.
\]

This expression does not grow exponentially with a fixed base greater than 1; it approaches a constant.

Meanwhile:

\[
n^n=2^{n\log_2 n}
\]

grows faster than \(a^n\) for every constant base \(a>1\), because the exponent \(n\log_2 n\) is larger than a constant multiple of \(n\) when \(n\) is sufficiently large.

Another example is:

\[
2^{\log_2 n}=n.
\]

Here the exponent grows as the logarithm of \(n\), so the result is merely linear. One cannot see the number 2 and conclude this is exponential time in \(n\); the entire exponent must be examined.

## 14. Comparison table of growth forms

For constants \(k>0\), \(a>1\), and \(b>a\):

| Function form | Growth rate observation |
|---|---|
| \(\log_a n\) and \(\log_b n\) | Same order \(\Theta(\log n)\) |
| \(n^k\) | Fixed-degree polynomial |
| \(a^n\) | Exponential with fixed base |
| \(b^n\) | Grows faster than \(a^n\), since \(a^n=o(b^n)\) |
| \(n!\) | Grows faster than \(a^n\) for any constant base \(a>1\) |
| \(n^n\) | Grows faster than \(n!\) and \(a^n\) for any fixed \(a\) |

A typical growth ordering is:

\[
\log n\ll n^k\ll a^n\ll n!\ll n^n,
\]

with fixed \(k>0\) and fixed \(a>1\). The symbol \(\ll\) here denotes that the function on the left is \(o\) of the function on the right.

This ordering does not replace detailed analysis if the exponent, base, or other parameters also depend on \(n\).

## 15. Choosing an algorithm: the base affects feasibility

When two algorithms solve the same problem, we should not simply label both "exponential time" and treat them as equivalent.

Suppose:

- Algorithm A requires about \(2^n\) steps.
- Algorithm B requires about \(3^n\) steps.

The ratio of B's work to A's is \((3/2)^n\). As \(n\) grows, B quickly requires vastly more steps. If algorithm B can be turned into algorithm A by reducing the number of choices per step, that improvement is significant.

However, actual running time also depends on:

- Fixed coefficients and cost per step.
- Pruning capability.
- Memory and data access costs.
- Input structure.
- Parallelizability.

An algorithm with a smaller base yet very expensive per-step cost may still be slower at small sizes. Asymptotic bounds explain the trend, while empirical measurement helps decide within a specific data domain.

## 16. Procedure for comparing two growth functions

When needing to compare two expressions with logarithms or exponentials, follow these steps:

1. **Determine whether the base is fixed.** If the base depends on \(n\), do not apply the constant change-of-base rule directly.
2. **Write out the exponent in full.** For \(a^{u(n)}\), both \(a\) and \(u(n)\) can affect the rate.
3. **Use the change-of-base formula for logarithms.** \(\log_b n=\ln n/\ln b\); if \(b\) is fixed, the conversion factor is a constant.
4. **Form a ratio when comparing two functions.** For \(a^n,b^n\), examine \((a/b)^n\).
5. **Take logarithms when expressions are complex.** Compare \(u(n)\ln a\) with \(v(n)\ln b\) instead of manipulating huge numbers directly.
6. **Distinguish same group from same order.** \(2^n\) and \(3^n\) are both exponential, yet are not \(\Theta\) of each other.
7. **Separate asymptotics from practical sizes.** Coefficients and crossover thresholds can matter on small data.
8. **State model assumptions.** If each step has non-constant cost, that cost must be multiplied into the expression.

## 17. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| \(\log_2 n\) is larger than \(\log_{10}n\) so it has a different asymptotic order | The two functions differ only by a fixed constant, so they share \(\Theta(\log n)\) |
| \(2^n\) and \(3^n\) are both exponential so they share \(\Theta\) | The ratio \((3/2)^n\) grows unboundedly; they do not share the same \(\Theta\) order |
| A coefficient of 100 in front of \(2^n\) always makes it larger than \(3^n\) | A fixed coefficient cannot beat a larger exponential base when \(n\) is sufficiently large |
| A base closer to 1 stops being exponential | Every fixed base greater than 1 creates exponential growth |
| Seeing \(2^n\) in part of an expression means exponential time in \(n\) | The exponent must be checked; \(2^{\log_2 n}=n\) |
| The base of a logarithm can always be ignored | Only ignored when the base is a positive constant not equal to 1; in growth analysis we usually choose a base greater than 1 |
| \(a^n\) and \(a^{2n}\) differ only by a coefficient | \(a^{2n}=(a^2)^n\); the difference also grows exponentially |
| Asymptotic bounds determine actual running time at all n | Coefficients, per-step cost, and crossover thresholds can dominate finite sizes |

## 18. Self-check exercises

### Exercise 1

Explain why \(\log_2 n\) and \(\log_{10}n\) have the same asymptotic order.

**Answer:** By the change-of-base formula, \(\log_2 n=(\ln 10/\ln 2)\log_{10}n\). This factor is a positive constant, so both functions share \(\Theta(\log n)\).

### Exercise 2

Compare \(2^n\) and \(4^n\) using a ratio.

**Answer:** \(4^n/2^n=2^n\to\infty\), so \(2^n=o(4^n)\).

### Exercise 3

Two algorithms have running times \(50\cdot2^n\) and \(3^n\). Which algorithm grows faster asymptotically?

**Answer:** \(3^n\), because \(3^n/(50\cdot2^n)=(1/50)(3/2)^n\to\infty\). The coefficient 50 only affects the initial range.

### Exercise 4

Why can \(2^n\) and \(3^n\) both be written in the form \(2^{\Theta(n)}\), yet are not \(\Theta\) of each other?

**Answer:** \(a^n=2^{n\log_2 a}\), so for fixed \(a>1\), the exponent is a positive multiple of \(n\). However, the ratio \(3^n/2^n=(3/2)^n\) is unbounded, so the two functions do not share the same \(\Theta\) order.

### Exercise 5

What growth rate does the expression \(2^{\log_2 n}\) have?

**Answer:** It equals \(n\), so it is \(\Theta(n)\), not exponential in \(n\).

### Exercise 6

For fixed \(a>1\) and fixed \(k>0\), which function grows faster: \(n^k\) or \(a^n\)?

**Answer:** \(a^n\) grows faster; \(n^k=o(a^n)\).

## 19. Conclusion

For logarithms, changing between fixed bases greater than 1 only introduces a constant multiplicative factor, so \(\log_2 n\), \(\log_{10}n\), and \(\ln n\) share the same order \(\Theta(\log n)\). For exponentials, the base is a decisive part of the growth rate: if \(a>b>1\), then \(b^n=o(a^n)\), and the ratio between them grows as \((a/b)^n\).

When comparing algorithms, examine both the base and the exponent, distinguish external coefficients from coefficients inside the exponent, and do not confuse belonging to the exponential group with having the same \(\Theta\) order. Finally, use asymptotic analysis to understand trends as size grows, and combine it with coefficients, data structures, and empirical measurement to evaluate runtime feasibility in the practical input domain.
