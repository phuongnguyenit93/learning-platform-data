# Boundary cases leading to log log n

In divide-and-conquer recurrence relations, the cost of each level in the recursion tree may decrease, stay the same, or increase. When the cost per level is nearly equal, the total typically gains an extra factor of \(\log n\). However, there is a subtler boundary case: the cost at each level decreases proportionally to the reciprocal of the remaining depth. When summing across levels, we obtain a harmonic sum and the result acquires a \(\log\log n\) factor.

The typical case is:

\[
T(n)=aT(n/b)+\Theta\left(\frac{n^d}{\log n}\right),
\qquad d=\log_b a
\]

where \(a\geq1\), \(b>1\) are constants. Under standard assumptions on problem sizes and base cases, the solution has the form:

\[
\boxed{T(n)=\Theta(n^d\log\log n)}
\]

This is the boundary point between two types of level sums: if the cost per level decreases more slowly than \(1/j\), the sum grows faster than \(\log\log n\); if it decreases faster than \(1/j\), the sum across levels is bounded and the leaf cost can dominate.

This lesson belongs to the **Master Theorem and Extensions** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we use a recursion tree to explain the exact origin of \(\log\log n\), compare neighboring cases, and recognize the assumptions required before applying the result.

## Learning objectives

After this lesson, you will be able to:

- Identify the balanced term \(n^d\) in a divide-and-conquer recurrence.
- Explain why the case \(f(n)=\Theta(n^d/\log n)\) lies at the boundary of the extended Master Theorem.
- Use a recursion tree to derive the harmonic sum and the \(\log\log n\) factor.
- Solve examples such as \(2T(n/2)+n/\log n\) and \(4T(n/2)+n^2/\log n\).
- Compare \(n^d/\log^p n\) when \(p<1\), \(p=1\), and \(p>1\).
- Distinguish \(\log\log n\) arising from the sum of level costs from \(\log\log n\) arising from recursion depth.
- Check base conditions, rounding conventions, and cost models before drawing a conclusion.

## 1. Review of divide-and-conquer recurrences and the balanced term

Consider the recurrence relation:

\[
T(n)=aT(n/b)+f(n)
\]

Where:

- \(a\) is the number of subproblems at each call.
- Each subproblem has size approximately \(n/b\), with \(b>1\).
- \(f(n)\) is the cost of creating subproblems, splitting data, combining results, and any work outside the recursive calls.

Assume \(T(n)=\Theta(1)\) when \(n\) does not exceed a fixed threshold. The depth of the recursion tree is approximately:

\[
L=\log_b n
\]

The number of nodes at level \(i\) is \(a^i\), and the size of each problem at that level is \(n/b^i\).

We define the balanced exponent:

\[
d=\log_b a
\qquad\Longleftrightarrow\qquad
a=b^d
\]

If the non-recursive cost has the form \(f(n)=\Theta(n^d)\), the total cost at level \(i\) is:

\[
a^i\left(\frac{n}{b^i}\right)^d
=n^d\frac{a^i}{b^{id}}
=n^d
\]

Since \(a=b^d\), the cost of every level has the same order \(\Theta(n^d)\). There are \(\Theta(\log n)\) levels, so the total internal cost is \(\Theta(n^d\log n)\), provided the base conditions and leaf cost match.

This is the familiar balanced case of the Master Theorem. The case studied in this lesson has cost smaller by a factor of \(\log n\):

\[
f(n)=\Theta\left(\frac{n^d}{\log n}\right)
\]

Therefore, the cost per level is no longer constant with respect to depth; it grows as problems get closer to the leaves. It is the sum across levels that produces \(\log\log n\).

## 2. Derivation via a recursion tree

To simplify the calculation, assume \(n=b^L\), with \(L=\log_b n\) an integer. We stop the recursion when the problem size does not exceed a constant greater than 1, avoiding \(\log 1=0\) in the cost expression.

At level \(i\):

- There are \(a^i\) subproblems.
- The size of each problem is \(n/b^i\).
- The non-recursive cost of each problem is \(\Theta((n/b^i)^d/\log(n/b^i))\).

The total cost at level \(i\) is:

\[
\begin{aligned}
C_i
&=a^i\cdot
\Theta\left(
\frac{(n/b^i)^d}{\log(n/b^i)}
\right)\\
&=\Theta\left(
\frac{a^i n^d/b^{id}}{\log(n/b^i)}
\right)\\
&=\Theta\left(
\frac{n^d}{\log(n/b^i)}
\right)
\end{aligned}
\]

Because \(a=b^d\), the factor \(a^i/b^{id}\) cancels to 1.

Set \(j=L-i\). Then:

\[
\frac{n}{b^i}=b^{L-i}=b^j
\]

and:

\[
\log(n/b^i)=j\log b
\]

Since \(\log b\) is a constant, the cost at level \(i\) can be written as:

\[
C_i=\Theta\left(\frac{n^d}{j}\right)
\]

As \(i\) runs from the root to near the leaves, \(j\) runs from \(L\) down to a constant. The total cost across levels is:

\[
\begin{aligned}
T_{\mathrm{levels}}(n)
&=\Theta\left(
n^d\sum_{j=1}^{L}\frac1j
\right)\\
&=\Theta(n^d H_L)
\end{aligned}
\]

Where \(H_L\) is the \(L\)-th harmonic number:

\[
H_L=1+\frac12+\frac13+\cdots+\frac1L
\]

We know:

\[
H_L=\Theta(\log L)
\]

Since \(L=\Theta(\log n)\), we have:

\[
\log L=\Theta(\log\log n)
\]

It follows that:

\[
T_{\mathrm{levels}}(n)=\Theta(n^d\log\log n)
\]

The number of leaves in the tree is:

\[
a^L=a^{\log_b n}=n^{\log_b a}=n^d
\]

Each leaf has base cost \(\Theta(1)\), so the total leaf cost is \(\Theta(n^d)\). This component is smaller than \(\Theta(n^d\log\log n)\) when \(n\) is sufficiently large. Therefore:

\[
\boxed{T(n)=\Theta(n^d\log\log n)}
\]

The key point is the harmonic sum. Each level does not itself cost \(\log\log n\); this factor emerges after summing the costs of all levels.

## 3. Concrete example: \(T(n)=2T(n/2)+n/\log n\)

Consider:

\[
T(n)=2T(n/2)+\Theta\left(\frac{n}{\log n}\right)
\]

Here \(a=2\), \(b=2\), so:

\[
d=\log_2 2=1
\]

The non-recursive cost is:

\[
f(n)=\Theta(n/\log n)=\Theta(n^d/\log n)
\]

This is precisely the boundary case.

Assume \(n=2^L\). At level \(i\):

- There are \(2^i\) nodes.
- Each node processes \(n/2^i\) elements.
- The cost per node is \(\Theta((n/2^i)/\log(n/2^i))\).

The total level cost is:

\[
\begin{aligned}
C_i
&=2^i\cdot
\Theta\left(\frac{n/2^i}{\log(n/2^i)}\right)\\
&=\Theta\left(\frac{n}{\log(n/2^i)}\right)
\end{aligned}
\]

Since \(n=2^L\):

\[
\log_2(n/2^i)=L-i
\]

Therefore:

\[
C_i=\Theta\left(\frac{n}{L-i}\right)
\]

Summing the levels from the root down to just before the leaves:

\[
T(n)=\Theta\left(
n\left(1+\frac12+\frac13+\cdots+\frac1L\right)
\right)
\]

Since \(L=\log_2 n\):

\[
T(n)=\Theta(n\log L)
=\boxed{\Theta(n\log\log n)}
\]

The number of leaves is \(2^L=n\), so the leaf cost is \(\Theta(n)\), which does not change the final result.

### Intuitive interpretation

At the root, the level cost has order \(n/\log n\), which is quite small compared to \(n\). At deeper levels, the problem size shrinks so the \(\log\) denominator also shrinks. The total level costs are respectively proportional to:

\[
\frac nL,\frac n{L-1},\ldots,\frac n2,n
\]

The later terms are larger than the earlier terms. The sum of this reciprocal sequence grows as \(\log L\), not as \(L\). Since \(L\) is already \(\log n\), we obtain \(\log\log n\).

## 4. Extended form with powers of the logarithm

To see why \(1/\log n\) is the boundary point, consider the family of recurrences:

\[
T(n)=aT(n/b)+
\Theta\left(\frac{n^d}{(\log n)^p}\right),
\qquad d=\log_b a
\]

with \(p\) a real constant and base cost \(\Theta(1)\).

By the same recursion tree analysis, the level cost has the form:

\[
C_i=\Theta\left(\frac{n^d}{(L-i)^p}\right)
\]

Therefore:

\[
T_{\mathrm{levels}}(n)
=\Theta\left(n^d\sum_{j=1}^{L}\frac1{j^p}\right)
\]

The sum of inverse powers has three regimes:

| Value of \(p\) | Sum \(\sum_{j=1}^{L}1/j^p\) | Solution after including leaves |
| --- | --- | --- |
| \(p<1\) | \(\Theta(L^{1-p})\) | \(\Theta(n^d(\log n)^{1-p})\) |
| \(p=1\) | \(\Theta(\log L)\) | \(\Theta(n^d\log\log n)\) |
| \(p>1\) | \(\Theta(1)\) | \(\Theta(n^d)\) |

When \(p<1\), the sum across levels grows faster than a constant and dominates the leaf cost. When \(p>1\), the sum across levels is bounded; the leaves have cost \(\Theta(n^d)\), which becomes the same-order component and gives the solution \(\Theta(n^d)\). At exactly \(p=1\), the sum grows slowly as \(\log L\), producing the factor \(\log\log n\).

### Connection to the positive-log case

If \(p=0\), the non-recursive cost is \(\Theta(n^d)\). The level sum has \(L=\Theta(\log n)\) terms of the same order, giving:

\[
T(n)=\Theta(n^d\log n)
\]

If we write \(p=-q\) with \(q>0\), we have \(f(n)=\Theta(n^d\log^q n)\), and the sum across levels produces:

\[
T(n)=\Theta(n^d\log^{q+1}n)
\]

Hence, the \(1/\log n\) case lies right on the boundary between a power-divergent sum and a convergent sum.

## 5. Some recurrences of the same form

### Example A: one subproblem at each level

Consider:

\[
T(n)=T(n/2)+\Theta(1/\log n)
\]

We have \(a=1\), \(b=2\), hence \(d=\log_2 1=0\) and \(n^d=1\). The non-recursive cost is:

\[
f(n)=\Theta(1/\log n)=\Theta(n^0/\log n)
\]

This is the boundary case \(p=1\), so:

\[
T(n)=\Theta(\log\log n)
\]

Here each level has only one node. The node cost increases as the size decreases, and the sum of the costs is the harmonic sum over the remaining depth.

### Example B: four subproblems, each of size one-half

Consider:

\[
T(n)=4T(n/2)+\Theta(n^2/\log n)
\]

We have \(d=\log_2 4=2\). Since \(f(n)=\Theta(n^d/\log n)\), the result is:

\[
T(n)=\Theta(n^2\log\log n)
\]

The number of leaves is \(4^{\log_2 n}=n^2\), while the total cost of the levels above adds a factor of \(\log\log n\).

### Example C: three subproblems

Consider:

\[
T(n)=3T(n/2)+
\Theta\left(\frac{n^{\log_2 3}}{\log n}\right)
\]

Here \(d=\log_2 3\). The non-recursive part matches the exact form \(n^d/\log n\), so:

\[
T(n)=\Theta(n^{\log_2 3}\log\log n)
\]

It is not necessary for \(a\) to equal \(b\). The key condition is that the exponent of \(n\) in \(f(n)\) coincides with \(d=\log_b a\).

## 6. Why is this a boundary point of the extended Master Theorem?

The non-recursive cost can be written in the form:

\[
f(n)=\Theta(n^d\log^k n)
\]

In the recursion tree, after the growth in the number of nodes cancels out the reduction in problem size, the cost of the \(j\)-th level counted from near the leaves is proportional to \(j^k\). Thus we need to examine the sum:

\[
\sum_{j=1}^{L}j^k,\qquad L=\Theta(\log n)
\]

The three regimes of the power sum are:

- If \(k>-1\), the sum has order \(\Theta(L^{k+1})\), giving \(T(n)=\Theta(n^d\log^{k+1}n)\).
- If \(k=-1\), the sum becomes the harmonic sum \(\Theta(\log L)\), giving \(T(n)=\Theta(n^d\log\log n)\).
- If \(k<-1\), the sum is bounded by a constant; the leaf cost has the same order \(n^d\), so \(T(n)=\Theta(n^d)\).

The case \(k=-1\) is a special boundary point. One cannot substitute \(k=-1\) into the formula \(\log^{k+1}n\) derived for the regime \(k>-1\), because the harmonic sum is not bounded by a constant. It grows slowly as the logarithm of the number of levels.

This also explains why the basic Master Theorem formula usually does not state the case \(f(n)=n^d/\log n\) directly. One must use the extended form or analyze the recursion tree directly.

## 7. Distinguishing two sources of log log n

The notation \(\log\log n\) can arise from different mechanisms. One must check whether it comes from a sum of costs or from the recursion depth.

### First source: harmonic sum of level costs

With:

\[
T(n)=aT(n/b)+\Theta(n^d/\log n),
\qquad d=\log_b a
\]

the tree depth is still \(\Theta(\log n)\). Each level has a cost depending on the remaining depth \(j\), specifically \(\Theta(n^d/j)\). Summing the levels produces:

\[
n^d\sum_{j=1}^{\Theta(\log n)}\frac1j
=\Theta(n^d\log\log n)
\]

Here the number of levels is \(\Theta(\log n)\), while \(\log\log n\) is a factor arising from the harmonic sum.

### Second source: recursion depth itself is log log n

Consider a different recurrence:

\[
R(n)=R(\sqrt n)+\Theta(1)
\]

Set \(m_0=n\) and \(m_{i+1}=\sqrt{m_i}\). Taking logarithms:

\[
\log m_{i+1}=\frac12\log m_i
\]

After \(i\) steps:

\[
\log m_i=\frac{\log n}{2^i}
\]

The process stops when \(m_i\) does not exceed a constant, equivalent to \(\log m_i=O(1)\). Therefore:

\[
2^i=\Omega(\log n)
\quad\Longrightarrow\quad
i=\Theta(\log\log n)
\]

Each level costs only \(\Theta(1)\), so:

\[
R(n)=\Theta(\log\log n)
\]

In this example, the tree depth itself is \(\Theta(\log\log n)\). It differs from the boundary Master recurrence above, where the depth is \(\Theta(\log n)\) but the sum of level costs produces \(\log\log n\).

### How to distinguish when reading a problem

Ask yourself:

1. Does the problem size shrink as \(n/b\), or as \(\sqrt n\), \(\log n\), or another transformation?
2. How many recursion levels are there?
3. Is the total cost at a level equal across levels or varying by level?
4. Does the \(\log\log n\) factor come from the number of levels or from summing the level costs?

Merely seeing the notation \(\log\log n\) in the answer is not enough to identify the solution method.

## 8. Conditions and assumptions for application

The result \(\Theta(n^d\log\log n)\) relies on assumptions that need to be stated explicitly:

- \(a\) and \(b\) are constants, \(a\geq1\), \(b>1\).
- Subproblem sizes decrease by factor \(b\), possibly using floor or ceiling.
- \(d=\log_b a\), meaning the \(n^d\) part of the non-recursive cost balances the number of nodes.
- \(f(n)\) is non-negative and of order \(\Theta(n^d/\log n)\) for sufficiently large \(n\).
- The base case has cost bounded by a constant and recursion stops at a fixed size.
- Subcalls are counted under the sequential time model; if run in parallel, span and concurrent resources must be analyzed separately.

### Why must we stop at a threshold greater than 1?

The expression \(n^d/\log n\) is undefined at \(n=1\), because \(\log 1=0\). An asymptotic recurrence only needs to hold for sufficiently large \(n\). We can choose a fixed threshold \(n_0>1\), apply the recurrence formula when \(n>n_0\), and define the base cost for \(n\leq n_0\).

Changing the base threshold or using a logarithm of a different base only changes constant factors, not the asymptotic order.

### Sizes that are not exact powers of \(b\)

When \(n\) is not a power of \(b\), subproblems typically have size \(\lfloor n/b\rfloor\) or \(\lceil n/b\rceil\). The depth is still \(\Theta(\log n)\). With monotonic costs and sizes, standard rounding differences do not alter the asymptotic result of the tree analysis.

If subproblem sizes or costs exhibit irregular behavior, non-monotonicity, or special thresholds, they must be checked separately rather than applying the result mechanically.

## 9. Common mistakes

- **Confusing \(n^d/\log n\) with \(n^d\):** the logarithmic denominator makes the level costs vary, and the final sum differs from the standard balanced case.
- **Concluding \(n^d\) because the root cost is smaller than \(n^d\):** all levels must be summed; the harmonic sum grows as \(\log\log n\).
- **Concluding \(n^d\log n\) because the tree has \(\log n\) levels:** the costs of the levels are not equal, so you cannot multiply the root cost by the number of levels.
- **Ignoring the number of leaves:** when the sum across levels is bounded, the leaf cost \(\Theta(n^d)\) must still be counted.
- **Using the basic Master formula outside its domain:** the log exponent \(-1\) case is a boundary point requiring the harmonic sum.
- **Plugging \(k=-1\) into the formula for \(k>-1\):** this misses \(\log\log n\).
- **Confusing the two sources of log log:** one comes from the harmonic sum, the other from recursion depth.
- **Forgetting the logarithm base:** changing bases only changes a multiplicative constant, but consistency is needed when converting from \(\log_b n\) to natural log.
- **Using \(\log 1\) at the leaves:** one must separate the base case or set a fixed stopping threshold greater than 1.
- **Ignoring the parallel model:** depth, total work, and concurrent memory are distinct quantities.

## 10. Procedure for solving a recurrence in the boundary case

When encountering a recurrence that appears to lie on the Master boundary, follow these steps:

1. Put the recurrence into the form \(T(n)=aT(n/b)+f(n)\).
2. Compute \(d=\log_b a\).
3. Compare \(f(n)\) with \(n^d\).
4. If \(f(n)=\Theta(n^d/\log n)\), mark this as the boundary case.
5. Assume \(n=b^L\) to build the tree; record the number of nodes and problem size at each level.
6. Compute the total cost of a level, not just the cost at the root.
7. Change index to remaining depth \(j=L-i\).
8. Identify the harmonic sum \(\sum 1/j\).
9. Use \(H_L=\Theta(\log L)\) and \(L=\Theta(\log n)\).
10. Compute the leaf cost separately, then compare it with the total level cost.
11. State assumptions regarding the base threshold, rounding, and computation model.
12. If \(\log\log n\) appears, verify whether it comes from the level sum or from recursion depth.

## Conclusion

In a balanced divide-and-conquer recurrence \(T(n)=aT(n/b)+f(n)\), set \(d=\log_b a\). When the non-recursive cost has the exact form \(f(n)=\Theta(n^d/\log n)\), the cost of each level after canceling node counts with problem sizes has the form \(n^d/j\), where \(j\) is the remaining depth. The sum of levels is \(n^d\) times the harmonic number \(H_{\Theta(\log n)}\), therefore:

\[
T(n)=\Theta(n^d\log\log n)
\]

This is the boundary case between sums growing as powers of logarithms and bounded sums. To apply it correctly, identify the balanced exponent, sum the level costs, include the leaves, and state assumptions explicitly. At the same time, distinguish this result from recurrences such as \(R(n)=R(\sqrt n)+\Theta(1)\), where \(\log\log n\) arises directly from the recursion depth.
