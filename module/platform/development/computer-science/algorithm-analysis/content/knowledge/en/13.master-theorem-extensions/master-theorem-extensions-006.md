# Polynomial gap and why simple inequality is not enough

When applying the Master theorem to divide-and-conquer recurrences, we usually compare the non-recursive cost \(f(n)\) with the cost of the leaves in the recursion tree, which has order \(n^{\log_b a}\). A common mistake is merely asking whether \(f(n)\) is larger or smaller than \(n^{\log_b a}\). The two words “larger” and “smaller” are not enough to choose the case of the theorem.

The crucial condition is a **polynomial gap**: a function must be smaller or larger than the benchmark function by a power \(n^\varepsilon\), where \(\varepsilon>0\) is a constant independent of \(n\). If two functions differ only by a logarithmic factor, they may have an asymptotic order relation yet lack a polynomial gap. Then, costs across many levels of the recursion tree can accumulate and produce an extra logarithmic factor, or even \(\log\log n\).

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and space using asymptotic notation, recurrence relations, loop analysis, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. This lesson focuses on the polynomial gap condition, the cases of the Master theorem, and how to recognize recurrences that lie between the basic cases.

## 1. Recurrence model and benchmark function

Consider a divide-and-conquer recurrence of the form:

\[
T(n)=aT(n/b)+f(n),
\]

with:

- \(a\ge1\) is the number of subproblems at each call.
- \(b>1\) is the size reduction factor.
- \(f(n)\ge0\) is the cost of splitting the problem, combining results, and processing at the current node.
- \(T(1)=\Theta(1)\) is the base case.

For simplicity when building the recursion tree, we may assume \(n\) is a power of \(b\). For sizes that are not exact powers, rounding with floor or ceil usually does not change the order of the result if child sizes still decrease by a comparable ratio and the necessary conditions are satisfied.

Let:

\[
d=\log_b a.
\]

We have:

\[
a=b^d.
\]

After \(i\) levels, the tree has \(a^i\) nodes, each processing a problem of size \(n/b^i\). Upon reaching the leaves, the depth is approximately \(\log_b n\), and the number of leaves is:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Since each leaf has constant cost, the total cost at the leaves is:

\[
\Theta(n^d).
\]

The quantity \(n^d\) is the **benchmark function** to compare against \(f(n)\). It represents the total cost at the leaf layer, not a threshold where simply being larger or smaller lets one conclude immediately.

## 2. What is a polynomial gap?

Suppose \(g(n)=n^d\) is the benchmark function.

A function \(f(n)\) is **polynomially smaller than the benchmark function** if there exists a constant \(\varepsilon>0\) such that:

\[
f(n)=O(n^{d-\varepsilon}).
\]

Equivalently, \(f(n)\) is bounded above by the benchmark function divided by a positive power of \(n\):

\[
f(n)=O\left(\frac{n^d}{n^\varepsilon}\right).
\]

A function \(f(n)\) is **polynomially larger than the benchmark function** if there exists a constant \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{d+\varepsilon}).
\]

This condition is stronger than \(f(n)=\Omega(n^d)\). It requires \(f\) to be larger than the benchmark function by at least a factor of \(n^\varepsilon\), rather than merely larger by a logarithmic factor or a constant.

### 2.1. Why must epsilon be fixed?

In the conditions above, \(\varepsilon\) must be a positive constant independent of \(n\). One cannot pick an epsilon value that shrinks with the input size and call that a polynomial gap.

For example:

\[
f(n)=\frac{n^d}{\log n}
\]

is smaller than \(n^d\), but there is no fixed \(\varepsilon>0\) such that:

\[
\frac{n^d}{\log n}=O(n^{d-\varepsilon}).
\]

Indeed, the ratio between the two functions is:

\[
\frac{n^d/\log n}{n^{d-\varepsilon}}
=\frac{n^\varepsilon}{\log n},
\]

and this ratio grows without bound as \(n\) approaches infinity. Therefore, \(n^d/\log n\) is not polynomially smaller than \(n^d\).

Similarly:

\[
f(n)=n^d\log n
\]

is larger than \(n^d\), but there does not exist a fixed \(\varepsilon>0\) such that:

\[
n^d\log n=\Omega(n^{d+\varepsilon}).
\]

Because:

\[
\frac{n^d\log n}{n^{d+\varepsilon}}
=\frac{\log n}{n^\varepsilon}\longrightarrow0.
\]

Hence, “smaller” and “larger” in asymptotic order are not enough to satisfy the polynomial gap condition.

## 3. Three cases of the Master theorem

For the recurrence:

\[
T(n)=aT(n/b)+f(n),
\qquad d=\log_b a,
\]

the following three common cases can be used. The conditions are understood for sufficiently large \(n\) and non-negative \(f(n)\).

| Case | Comparison condition | Result |
|---|---|---|
| 1. Leaf cost dominates | \(f(n)=O(n^{d-\varepsilon})\) with \(\varepsilon>0\) | \(T(n)=\Theta(n^d)\) |
| 2. Balanced | \(f(n)=\Theta(n^d\log^k n)\) with \(k\ge0\) | \(T(n)=\Theta(n^d\log^{k+1}n)\) |
| 3. Internal node cost dominates | \(f(n)=\Omega(n^{d+\varepsilon})\), and satisfies the regularity condition | \(T(n)=\Theta(f(n))\) |

In case 3, the regularity condition is usually written:

\[
a f(n/b)\le c f(n)
\]

for a constant \(c<1\) and all sufficiently large \(n\). This condition ensures that the cost at upper levels decreases fast enough when going from the root downward.

Case 2 is the balanced region. When \(k=0\), the cost at each level has order \(\Theta(n^d)\), and there are \(\Theta(\log n)\) levels, so the total is \(\Theta(n^d\log n)\). When \(k>0\), the costs at higher levels have an additional logarithmic factor; the sum produces one more logarithmic power.

## 4. Case 1: smaller by a polynomial gap

Suppose there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{d-\varepsilon}).
\]

At level \(i\) of the recursion tree:

- There are \(a^i\) nodes.
- Each node has size \(n/b^i\).
- The cost at each node is \(O((n/b^i)^{d-\varepsilon})\).

Total cost at level \(i\):

\[
\begin{aligned}
C_i
&=O\left(a^i\left(\frac{n}{b^i}\right)^{d-\varepsilon}\right)\\
&=O\left(n^{d-\varepsilon}
\left(\frac{a}{b^{d-\varepsilon}}\right)^i\right).
\end{aligned}
\]

Since \(a=b^d\), we have:

\[
\frac{a}{b^{d-\varepsilon}}=b^\varepsilon>1.
\]

Therefore the cost of each level increases when going down the tree, and the leaves dominate the sum. The total cost at the leaves is \(\Theta(n^d)\), so:

\[
T(n)=\Theta(n^d).
\]

### 4.1. Example

Consider:

\[
T(n)=4T(n/2)+n.
\]

Here:

\[
a=4,\quad b=2,\quad d=\log_2 4=2.
\]

The benchmark function is \(n^2\). The non-recursive cost is \(f(n)=n\), and:

\[
n=O(n^{2-1}).
\]

We can choose \(\varepsilon=1\). Therefore, case 1 applies:

\[
T(n)=\Theta(n^2).
\]

The linear cost at each node is smaller than the total cost at the leaves by a polynomial gap; adding \(n\) at each node does not change the total order.

## 5. Case 3: larger by a polynomial gap

Suppose there exists \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

and there is a constant \(c<1\) satisfying:

\[
a f(n/b)\le c f(n)
\]

for sufficiently large \(n\).

At the root, the cost is \(f(n)\). The total cost at the next level does not exceed \(c f(n)\). The level after that does not exceed \(c^2 f(n)\), and so on.

Therefore the total cost of the internal nodes is bounded by a geometric progression:

\[
f(n)+cf(n)+c^2f(n)+\cdots
\le\frac{f(n)}{1-c}.
\]

Hence, the total cost of the internal nodes is \(O(f(n))\). On the other hand, the root node alone already takes \(\Omega(f(n))\), so:

\[
T(n)=\Theta(f(n)).
\]

The regularity condition is necessary in this statement. Knowing only that \(f(n)\) is larger than \(n^d\) by a polynomial gap is not sufficient if the cost at lower levels can rise again or fails to decrease at an appropriate rate.

### 5.1. Example

Consider:

\[
T(n)=2T(n/2)+n^2.
\]

We have:

\[
a=2,\quad b=2,\quad d=1.
\]

The benchmark function is \(n\). Non-recursive cost:

\[
f(n)=n^2=\Omega(n^{1+1}),
\]

so there is a polynomial gap with \(\varepsilon=1\).

Checking the regularity condition:

\[
2f(n/2)
=2(n/2)^2
=\frac{n^2}{2}
=\frac12f(n).
\]

One can choose \(c=1/2<1\). Therefore:

\[
T(n)=\Theta(n^2).
\]

## 6. Case 2: cost between the two extremes

If \(f(n)\) has the same polynomial degree as the benchmark function, but with an extra logarithmic factor:

\[
f(n)=\Theta(n^d\log^k n),
\qquad k\ge0,
\]

then the cost at each level has the form:

\[
C_i=\Theta\left(n^d
\left(\log\frac{n}{b^i}\right)^k\right).
\]

Let \(L=\log_b n\). As \(i\) runs from 0 to \(L\), the logarithm of the size decreases from \(\Theta(\log n)\) down to a constant. The total cost has the form:

\[
\Theta\left(
n^d\sum_{j=1}^{L}j^k
\right).
\]

For \(k\ge0\):

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1}).
\]

Hence:

\[
T(n)=\Theta(n^d\log^{k+1}n).
\]

### 6.1. Example with k = 0

Consider:

\[
T(n)=2T(n/2)+n.
\]

We have \(d=1\) and \(f(n)=n=\Theta(n^d)\), i.e., \(k=0\). Each level costs \(\Theta(n)\), and there are \(\Theta(\log n)\) levels:

\[
T(n)=\Theta(n\log n).
\]

### 6.2. Example with k = 1

Consider:

\[
T(n)=2T(n/2)+n\log n.
\]

The non-recursive cost is larger than \(n\), but only larger by a logarithmic factor, not by a power \(n^\varepsilon\).

At level \(i\), the total cost is:

\[
2^i\cdot\frac{n}{2^i}
\log\left(\frac{n}{2^i}\right)
=
n(\log n-i\log2).
\]

Summing over \(\Theta(\log n)\) levels yields:

\[
T(n)=\Theta(n\log^2 n).
\]

This is a classic example showing that “\(f(n)\) larger than \(n\)” does not mean case 3 applies. A logarithmic gap leads to the balanced case and produces an extra logarithmic factor.

## 7. Smaller without a polynomial gap: n/log n

Consider the recurrence:

\[
T(n)=2T(n/2)+\frac{n}{\log n},
\]

where \(n\) is a power of 2 and the base cases are defined separately for small sizes.

We have \(d=1\), the benchmark function is \(n\), and:

\[
f(n)=\frac{n}{\log n}=o(n).
\]

However, \(f(n)\) is not \(O(n^{1-\varepsilon})\) for any fixed \(\varepsilon>0\). Therefore, case 1 does not apply.

At level \(i\), there are \(2^i\) problems of size \(n/2^i\). The total cost of that level is:

\[
C_i
=
2^i\frac{n/2^i}{\log(n/2^i)}
=
\frac{n}{\log n-i\log2}.
\]

Let \(m=\log_2 n\). Ignoring the change-of-base constant, the total cost of the internal levels is:

\[
\Theta\left(
n\sum_{j=1}^{m}\frac1j
\right).
\]

The harmonic sum has order \(\Theta(\log m)\). Since \(m=\Theta(\log n)\), we obtain:

\[
T(n)=\Theta(n\log\log n).
\]

The leaf cost is \(\Theta(n)\), smaller than the total cost of the internal levels. The result is:

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

This example shows that a function smaller than \(n\) without being polynomially smaller than \(n\) can contribute significantly across many levels.

## 8. Finer boundary: n/log^alpha n

We can generalize the example above:

\[
T(n)=2T(n/2)+\frac{n}{\log^\alpha n},
\]

with \(\alpha>0\) and \(n\) a power of 2.

The total cost at the internal levels is proportional to:

\[
n\sum_{j=1}^{\log n}\frac1{j^\alpha}.
\]

There are three regimes:

| Value of \(\alpha\) | Sum of internal levels | Overall result |
|---|---|---|
| \(0<\alpha<1\) | \(\Theta(n\log^{1-\alpha}n)\) | \(\Theta(n\log^{1-\alpha}n)\) |
| \(\alpha=1\) | \(\Theta(n\log\log n)\) | \(\Theta(n\log\log n)\) |
| \(\alpha>1\) | \(O(n)\) | \(\Theta(n)\), due to leaf cost |

When \(\alpha>1\), the sum of the internal levels is bounded by \(O(n)\), but the tree has \(\Theta(n)\) leaves with constant cost, so the total still has a lower bound \(\Omega(n)\).

These cases fall outside the three simple formulas if one only applies the Master version with \(k\ge0\). The recursion tree or an extended version of the theorem helps analyze them more accurately.

## 9. Larger without a polynomial gap: n log n

Consider:

\[
T(n)=2T(n/2)+n\log n.
\]

We know:

\[
n\log n=\omega(n),
\]

but there is no fixed \(\varepsilon>0\) such that:

\[
n\log n=\Omega(n^{1+\varepsilon}).
\]

Therefore, case 3 does not apply. Case 2 gives:

\[
T(n)=\Theta(n\log^2 n).
\]

This can be seen directly from the recursion tree. At the root, the cost is \(n\log n\). At the next level, each node has size \(n/2\), and there are two nodes, so the total cost is:

\[
2\cdot\frac n2\log(n/2)
=n(\log n-\log2).
\]

Subsequent levels continue to have total cost near \(n\) multiplied by a decreasing logarithm. Summing \(\Theta(\log n)\) levels produces \(\Theta(n\log^2 n)\).

## 10. Comparing asymptotic order using limits

One way to check for a polynomial gap is to examine the ratio:

\[
\frac{f(n)}{n^d}.
\]

- If the ratio is bounded above by \(O(n^{-\varepsilon})\) with \(\varepsilon>0\), there is a polynomial gap on the smaller side.
- If the ratio is bounded below by \(\Omega(n^\varepsilon)\), there is a polynomial gap on the larger side.
- If the ratio is only \(\log^k n\), \(1/\log^k n\), or a function growing/shrinking more slowly than every positive power of \(n\), then there is no polynomial gap in the sense above.

Examples:

| \(f(n)\) compared to \(n^d\) | Order | Polynomial gap? |
|---|---|---|
| \(n^{d-1}\) | Smaller | Yes, \(\varepsilon=1\) |
| \(n^d/\log n\) | Smaller | No |
| \(n^d\) | Same order | No |
| \(n^d\log n\) | Larger | No |
| \(n^{d+1/2}\) | Larger | Yes, \(\varepsilon=1/2\) |

Note that comparing the ratio alone does not replace the other assumptions of the theorem. In particular, case 3 also requires the regularity condition.

## 11. Why is the regularity condition in case 3 important?

The condition:

\[
a f(n/b)\le c f(n),\qquad c<1
\]

helps guarantee that the total cost of the lower levels does not exceed a decreasing geometric progression starting from the root cost.

If \(f\) grows smoothly like \(n^{d+\varepsilon}\), the condition is usually satisfied. However, a function can be larger than \(n^d\) by a polynomial gap at many points while still oscillating sharply, causing certain child sizes to have very large costs.

Therefore, knowing only:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

is not enough to conclude \(T(n)=\Theta(f(n))\) for every arbitrary function.

### 11.1. Verification with a power function

If:

\[
f(n)=n^{d+\varepsilon},
\]

then:

\[
\begin{aligned}
a f(n/b)
&=a(n/b)^{d+\varepsilon}\\
&=\frac{a}{b^{d+\varepsilon}}n^{d+\varepsilon}\\
&=b^{-\varepsilon}f(n).
\end{aligned}
\]

Since \(b>1\) and \(\varepsilon>0\), we have:

\[
c=b^{-\varepsilon}<1.
\]

Hence the regularity condition is satisfied.

### 11.2. Do not omit the condition in a solution

When using case 3, both steps should be written down:

1. Prove \(f(n)=\Omega(n^{d+\varepsilon})\) for some \(\varepsilon>0\).
2. Prove there exists \(c<1\) such that \(a f(n/b)\le c f(n)\) when \(n\) is sufficiently large.

If the second step is missing, the conclusion \(\Theta(f(n))\) is not yet justified by this version of the theorem.

## 12. When the function f oscillates or is non-monotonic

Master statements are usually presented for non-negative cost functions with sufficiently regular growth behavior. If \(f(n)\) oscillates sharply, merely comparing \(f(n)\) with \(n^d\) at the same \(n\) may fail to describe the total cost at sizes \(n/b,n/b^2,\ldots\).

For example, a function can be very small at powers of \(b\) yet very large at intermediate sizes. The recursion tree only visits a specific sequence of sizes; the costs at the visited points determine the sum.

In this situation:

- Rewrite the recurrence with the exact domain of sizes that the algorithm produces.
- Compute the cost level by level or branch by branch.
- Find an upper bound for the total cost.
- Find a lower bound using levels or nodes with sufficiently large costs.
- Do not apply case 3 without checking the regularity condition.

If the conditions of the Master theorem cannot be proven, the recursion tree or the substitution method is usually a safer choice.

## 13. Distinguishing “larger”, “smaller”, and “polynomially separated”

Three concepts need to be separated:

**Smaller in little-o:**

\[
f(n)=o(n^d)
\]

only means the ratio \(f(n)/n^d\) approaches 0. It does not say the ratio decreases as fast as a negative power of \(n\).

**Larger in little-omega:**

\[
f(n)=\omega(n^d)
\]

only means the ratio \(f(n)/n^d\) grows without bound. It does not say the ratio increases as fast as a positive power of \(n\).

**Polynomial gap:**

\[
f(n)=O(n^{d-\varepsilon})
\quad\text{or}\quad
f(n)=\Omega(n^{d+\varepsilon})
\]

requires the rate of being smaller or larger to be strong enough to be separated by a positive power of \(n\).

For example:

\[
\frac{n}{\log n}=o(n),
\qquad
n\log n=\omega(n),
\]

yet neither of these functions is separated from \(n\) by a polynomial gap.

## 14. Procedure for applying the Master theorem

For a recurrence, one can follow this sequence:

1. **Put the recurrence into a suitable form.** Identify \(a\), \(b\), \(f(n)\), the base case, and the size domain.
2. **Compute the benchmark exponent.** Compute \(d=\log_b a\), which gives the benchmark function \(n^d\).
3. **Compare the ratio.** Examine \(f(n)/n^d\), not just whether \(f\) is larger or smaller.
4. **Look for a polynomial gap.** Check whether there is a fixed epsilon so that \(f=O(n^{d-\varepsilon})\) or \(f=\Omega(n^{d+\varepsilon})\).
5. **Check the balanced case.** If \(f(n)=\Theta(n^d\log^k n)\) with \(k\ge0\), use case 2.
6. **Check the regularity condition.** If planning to use case 3, prove \(a f(n/b)\le c f(n)\) with \(c<1\).
7. **If none match, build the recursion tree.** Sum the cost of each level, including the leaves.
8. **Conclude the right kind of bound.** Write \(\Theta\) only when both upper and lower bounds hold; if only one side is proven, write \(O\) or \(\Omega\).

## 15. Summary example table

The following examples all use \(T(n)=2T(n/2)+f(n)\), so \(d=\log_2 2=1\) and the benchmark function is \(n\).

| Cost \(f(n)\) | Relation to \(n\) | Result |
|---|---|---|
| \(1\) | Polynomially smaller | \(\Theta(n)\) |
| \(n^{1/2}\) | Polynomially smaller | \(\Theta(n)\) |
| \(n\) | Same order | \(\Theta(n\log n)\) |
| \(n\log n\) | Larger without polynomial gap | \(\Theta(n\log^2 n)\) |
| \(n/\log n\) | Smaller without polynomial gap | \(\Theta(n\log\log n)\) |
| \(n/\log^2 n\) | Smaller without polynomial gap | \(\Theta(n)\) |
| \(n^{3/2}\) | Polynomially larger, regular | \(\Theta(n^{3/2})\) |
| \(n^2\) | Polynomially larger, regular | \(\Theta(n^2)\) |

This table assumes the functions are suitably defined at small sizes, such as replacing \(\log n\) with \(\log(n+2)\) when needed to avoid a zero denominator. Intermediate results can be derived using the recursion tree; not all of them belong to the three basic cases of the simple Master version.

## 16. Common mistakes

- **Only comparing \(f(n)>n^d\) or \(f(n)<n^d\).** One must check whether there is a polynomial gap or only a logarithmic difference.
- **Choosing epsilon depending on \(n\).** Epsilon in the polynomial gap condition must be a positive constant.
- **Using case 1 for \(n^d/\log n\).** This function is smaller than \(n^d\) but not smaller by a fixed polynomial power.
- **Using case 3 for \(n^d\log n\).** The function is larger than \(n^d\), but not larger by a polynomial gap, and the standard regularity condition also lacks a fixed bound \(c<1\).
- **Forgetting the regularity condition.** Case 3 additionally requires the geometric decrease condition of the level costs.
- **Ignoring leaf costs.** Even when the total internal node cost is small, the leaves can still contribute \(\Theta(n^d)\).
- **Examining only a single level.** Total time is the sum of the costs of all levels and the leaves.
- **Applying Master to an improperly formed recurrence.** If the branching factor, child sizes, or costs vary, one must prove the conditions or use the recursion tree.
- **Confusing little-o with a polynomial gap.** \(o(n^d)\) is weaker than \(O(n^{d-\varepsilon})\).
- **Concluding \(\Theta\) from one bound.** Both an upper bound and a lower bound are required.

## 17. Self-Check Exercises

1. For \(T(n)=4T(n/2)+n\), identify \(a\), \(b\), \(d\), and the Master case.
2. For \(T(n)=2T(n/2)+n^2\), check the polynomial gap condition and the regularity condition.
3. Why is \(n/\log n\) smaller than \(n\) yet fails to satisfy the case 1 condition?
4. Why is \(n\log n\) larger than \(n\) yet fails to satisfy the polynomial gap condition of case 3?
5. Solve \(T(n)=2T(n/2)+n\log n\).
6. Solve \(T(n)=2T(n/2)+n/\log n\) using the sum of level costs.
7. For \(T(n)=2T(n/2)+n/\log^2 n\), why is the result still \(\Theta(n)\)?
8. State the regularity condition and explain the role of the constant \(c<1\).
9. If \(f(n)=\Omega(n^{d+\varepsilon})\) but the regularity condition cannot be proven, can one immediately conclude \(T(n)=\Theta(f(n))\) by case 3?
10. When a recurrence does not belong to any case of the Master version being used, what should be done?

**Suggested Answers**

1. \(a=4\), \(b=2\), \(d=2\). Since \(f(n)=n=O(n^{2-1})\), case 1 gives \(T(n)=\Theta(n^2)\).
2. \(d=1\), \(f(n)=n^2=\Omega(n^{1+1})\). We have \(2f(n/2)=n^2/2\), so the regularity condition holds with \(c=1/2\); the result is \(\Theta(n^2)\).
3. Because for every \(\varepsilon>0\), the ratio \((n/\log n)/n^{1-\varepsilon}=n^\varepsilon/\log n\) grows without bound.
4. Because for every \(\varepsilon>0\), the ratio \(n\log n/n^{1+\varepsilon}=\log n/n^\varepsilon\) approaches 0.
5. \(d=1\), \(f(n)=n\log n\), corresponding to \(k=1\) in case 2; the result is \(\Theta(n\log^2 n)\).
6. The total cost of the internal levels is proportional to \(n\sum_{j=1}^{\log n}1/j=\Theta(n\log\log n)\); the leaves cost \(\Theta(n)\), so the total is \(\Theta(n\log\log n)\).
7. The sum of internal levels is proportional to \(n\sum_{j=1}^{\log n}1/j^2=O(n)\), while the leaves cost \(\Theta(n)\); the result is \(\Theta(n)\).
8. We need \(a f(n/b)\le c f(n)\) with \(c<1\). This condition makes the total cost of the levels decrease geometrically, so it is bounded by a constant times the cost at the root.
9. No. Case 3 of the theorem requires both the polynomial gap and the regularity condition.
10. Build the recursion tree, sum the costs of each level and the leaves, or use the substitution method / an extended version of the theorem with verified conditions.

## 18. Key Takeaways

The Master theorem does not split all functions into two simple groups: larger and smaller than \(n^{\log_b a}\). Cases 1 and 3 require a polynomial gap with a fixed positive epsilon; case 3 also requires the regularity condition. Functions that differ from the benchmark function only by logarithms can accumulate costs across many levels and produce results such as \(n\log n\), \(n\log^2 n\), or \(n\log\log n\).

When solving a recurrence, compute \(d=\log_b a\), compare the ratio \(f(n)/n^d\), check the polynomial gap and the regularity condition, and only then choose the case. If the conditions are not satisfied, return to the recursion tree to sum the costs at each level and at the leaves.
