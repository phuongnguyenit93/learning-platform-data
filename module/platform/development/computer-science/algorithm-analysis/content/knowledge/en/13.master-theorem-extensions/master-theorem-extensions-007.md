# Regularity condition in the root-dominated case

In the Master Theorem, there is a case where the processing cost at each recursive call \(f(n)\) is significantly larger than the benchmark cost of the leaves \(n^{\log_b a}\). In that situation, we want to conclude that the total time has the same order as \(f(n)\). However, merely knowing that \(f(n)\) is larger than the benchmark function by a polynomial gap is still not enough in the commonly used general version of the Master Theorem.

We also need the **regularity condition**:

\[
a f(n/b)\le c f(n)
\]

for some constant \(c<1\), holding for all sufficiently large \(n\). This condition says that the total cost of all subproblems at the next level does not exceed a fixed fraction less than 1 of the cost at the parent node. Therefore, the total cost at internal levels decreases geometrically as we move down the recursion tree.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, recurrence relations, loop analysis, amortized analysis, and probability. The scope of study also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. This lesson focuses on the regularity condition in the case dominated by the cost \(f(n)\), how to prove the condition, how to interpret it, and situations where it cannot be applied mechanically.

## 1. Context: the non-recursive cost-dominated case

Consider the divide-and-conquer recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

where:

- \(a\ge1\) is the number of subproblems per call.
- \(b>1\) is the size reduction factor.
- \(f(n)\ge0\) is the cost at the current node, including dividing the problem, auxiliary processing, and combining results.
- \(T(1)=\Theta(1)\) is the base-case cost.

Set:

\[
d=\log_b a.
\]

The number of leaves in the recursion tree has order:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Since each leaf has constant cost, the total leaf cost is \(\Theta(n^d)\). The quantity \(n^d\) is the benchmark function to compare against \(f(n)\).

Case 3 of the Master Theorem gives the result:

\[
T(n)=\Theta(f(n))
\]

when the following two sets of conditions are satisfied together:

1. \(f(n)\) is larger than the benchmark function by a polynomial gap: there exists \(\varepsilon>0\) such that
   \[
   f(n)=\Omega(n^{d+\varepsilon}).
   \]
2. Regularity condition: there exists a constant \(c<1\) such that
   \[
   a f(n/b)\le c f(n)
   \]
   for all sufficiently large \(n\).

Both \(\varepsilon\) and \(c\) are constants independent of \(n\). They cannot be chosen to vary with the input size.

## 2. Intuitive meaning of the regularity condition

At the root node, the processing cost at the node is \(f(n)\).

The root node spawns \(a\) subproblems, each of size \(n/b\). The total processing cost directly at the child nodes is:

\[
a f(n/b).
\]

The regularity condition requires:

\[
a f(n/b)\le c f(n),\qquad 0<c<1.
\]

Thus, the total cost at the child level does not exceed \(c\) times the cost at the root. Applying this repeatedly to each node at subsequent levels, the total cost of the next level decreases by at least the same ratio.

We can visualize this as:

~~~text
Mức 0:       f(n)                         <= f(n)
             /   \
Mức 1:   tổng chi phí các nút con          <= c f(n)
           /   \   /   \
Mức 2:   tổng chi phí mức 2                <= c^2 f(n)
             ...
Mức i:   tổng chi phí mức i                <= c^i f(n)
~~~

Since \(c<1\), the powers \(c^i\) tend to 0. The total cost of the internal nodes is bounded by a convergent geometric series.

This condition does not merely say that \(f(n)\) grows fast. It says that when dividing the input size, **the total cost at the subproblems decreases by a fixed ratio**.

## 3. Proof using a recursion tree

Consider level \(i\) of the recursion tree. If each node has \(a\) children and the size shrinks from \(n\) to \(n/b\), level \(i\) has:

- \(a^i\) nodes.
- The size of each node is \(n/b^i\).
- The total processing cost at that level is:
  \[
  C_i=a^i f(n/b^i).
  \]

From the regularity condition:

\[
a f(n/b)\le c f(n).
\]

Applying this repeatedly:

\[
a^2 f(n/b^2)\le c^2 f(n),
\]

and in general:

\[
a^i f(n/b^i)\le c^i f(n).
\]

Therefore:

\[
C_i\le c^i f(n).
\]

If the tree has \(L=\Theta(\log n)\) internal levels, the total cost of the internal nodes is:

\[
\begin{aligned}
\sum_{i=0}^{L-1}C_i
&\le f(n)\sum_{i=0}^{L-1}c^i\\
&\le f(n)\frac{1}{1-c}.
\end{aligned}
\]

Since \(c<1\), \(1/(1-c)\) is a constant. It follows that:

\[
\sum_{i=0}^{L-1}C_i=O(f(n)).
\]

On the other hand, the root node alone already costs \(\Omega(f(n))\). Hence, the total cost of the internal nodes is \(\Theta(f(n))\).

We still need to account for the leaves. The total leaf cost is \(\Theta(n^d)\). The polynomial gap condition gives:

\[
f(n)=\Omega(n^{d+\varepsilon}),
\]

so:

\[
n^d=O(f(n)).
\]

The leaf cost does not exceed the order of the internal node cost. Combining the two parts:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

This is why Case 3 needs both the polynomial gap and the regularity condition.

## 4. Checking the condition using a ratio

When \(f(n)>0\), we can examine the ratio:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

The regularity condition holds if there exists a constant \(c<1\) such that:

\[
R(n)\le c
\]

for all sufficiently large \(n\).

A convenient way to verify this is to prove:

\[
\limsup_{n\to\infty}R(n)<1.
\]

When this limit superior is strictly less than 1, we can choose a constant \(c\) strictly between it and 1.

It is important to distinguish:

- \(R(n)\to0\): the condition is satisfied.
- \(R(n)\to r\) with \(0<r<1\): the condition is satisfied.
- \(R(n)\to1\): no fixed constant \(c<1\) satisfies this condition.
- \(R(n)\) is unbounded or takes arbitrarily large values greater than 1: the condition is not satisfied.
- \(R(n)<1\) at each \(n\), yet approaches 1: still not sufficient.

For example, if:

\[
R(n)=1-\frac{1}{\log n},
\]

then \(R(n)<1\) for sufficiently large \(n\), but there is no fixed constant \(c<1\) upper-bounding \(R(n)\) for all sufficiently large \(n\). For any \(c<1\), once \(n\) is sufficiently large, \(1-1/\log n\) will exceed \(c\).

## 5. Basic example: f(n) is a power function

Consider:

\[
T(n)=aT(n/b)+n^p,
\]

with:

\[
p>\log_b a=d.
\]

We have:

\[
f(n)=n^p.
\]

Since \(p>d\), set \(\varepsilon=p-d>0\), which gives:

\[
f(n)=n^{d+\varepsilon}.
\]

The polynomial gap condition is satisfied.

Check the regularity condition:

\[
\begin{aligned}
a f(n/b)
&=a(n/b)^p\\
&=\frac{a}{b^p}n^p\\
&=b^{d-p}f(n)\\
&=b^{-\varepsilon}f(n).
\end{aligned}
\]

Since \(b>1\) and \(\varepsilon>0\):

\[
c=b^{-\varepsilon}<1.
\]

Therefore the regularity condition is satisfied, and:

\[
\boxed{T(n)=\Theta(n^p).}
\]

### 5.1. Concrete example

Consider:

\[
T(n)=2T(n/2)+n^2.
\]

We have:

\[
a=2,\quad b=2,\quad d=\log_2 2=1.
\]

The benchmark function is \(n\). The non-recursive cost is \(f(n)=n^2\), which is larger than \(n\) by a polynomial gap with \(\varepsilon=1\).

The ratio is:

\[
\begin{aligned}
R(n)
&=\frac{2f(n/2)}{f(n)}\\
&=\frac{2(n/2)^2}{n^2}\\
&=\frac12.
\end{aligned}
\]

Choose \(c=1/2\). Conclusion:

\[
T(n)=\Theta(n^2).
\]

Intuitively, the cost at the root is \(n^2\), the total cost at the next level is \(n^2/2\), the level after that is \(n^2/4\), and it keeps decreasing. The sum over internal levels is a geometric series with sum \(O(n^2)\).

## 6. Example with an extra logarithmic factor

Consider:

\[
f(n)=n^p\log^k n,
\]

with \(p>d\) and \(k\) a non-negative constant.

First, since \(p=d+\varepsilon\) with \(\varepsilon>0\), we have:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

when \(n\) is sufficiently large.

Next, consider the ratio:

\[
\begin{aligned}
R(n)
&=\frac{a(n/b)^p\log^k(n/b)}
{n^p\log^k n}\\
&=\frac{a}{b^p}
\left(\frac{\log(n/b)}{\log n}\right)^k\\
&=b^{d-p}
\left(1-\frac{\log b}{\log n}\right)^k.
\end{aligned}
\]

As \(n\to\infty\):

\[
R(n)\longrightarrow b^{d-p}=b^{-\varepsilon}<1.
\]

Since the limit is less than 1, there exists \(c<1\) such that the regularity condition holds for sufficiently large \(n\).

Therefore:

\[
T(n)=\Theta(n^p\log^k n).
\]

Example:

\[
T(n)=2T(n/2)+n^{3/2}\log n.
\]

Here \(d=1\), \(p=3/2\), so \(p-d=1/2>0\). The non-recursive function is larger than the benchmark function by a polynomial gap and the regularity ratio approaches \(2^{-1/2}<1\). Result:

\[
T(n)=\Theta(n^{3/2}\log n).
\]

## 7. Why does n^d log n not satisfy the regularity condition?

Consider:

\[
f(n)=n^d\log^k n
\]

with \(k\ge0\). The regularity ratio is:

\[
\begin{aligned}
R(n)
&=\frac{a(n/b)^d\log^k(n/b)}
{n^d\log^k n}\\
&=\frac{a}{b^d}
\left(\frac{\log(n/b)}{\log n}\right)^k\\
&=\left(1-\frac{\log b}{\log n}\right)^k.
\end{aligned}
\]

Since \(a=b^d\), the polynomial factor cancels out. As \(n\to\infty\):

\[
R(n)\longrightarrow1.
\]

Therefore, there is no fixed constant \(c<1\) that upper-bounds this ratio for all sufficiently large \(n\). The regularity condition is not satisfied.

This matches the balanced case of the Master Theorem:

\[
T(n)=\Theta(n^d\log^{k+1}n),
\]

rather than \(\Theta(f(n))\).

Example:

\[
T(n)=2T(n/2)+n\log n
\]

has \(d=1\), \(f(n)=n\log n\). The result is:

\[
T(n)=\Theta(n\log^2 n).
\]

Here the cost at each level does not decrease by a fixed ratio less than 1; many levels still contribute significantly.

## 8. The regularity condition is not monotonicity

Some references present the Master Theorem under the assumption that \(f(n)\) is non-negative and non-decreasing. The regularity condition is a different requirement.

- **Monotonicity:** as \(n\) increases, \(f(n)\) does not decrease.
- **Regularity:** when the size decreases from \(n\) to \(n/b\), the total cost of the child nodes decreases by at least a fixed ratio.

A function can be monotonic without satisfying regularity. For example:

\[
f(n)=n^d\log n
\]

is increasing for sufficiently large \(n\), yet its regularity ratio approaches 1.

Conversely, when a function is not monotonic, the regularity condition can still be checked directly using the inequality. However, in problems with rounded sizes or uneven branches, the actual subproblem sizes must be used.

Do not replace the regularity condition with the statement “\(f(n)\) grows fast.” Growing fast is an intuitive description; regularity is a quantitative inequality.

## 9. Counterexample: polynomially larger but not regular

We need to see why the regularity condition plays a genuine role. Having only a polynomial gap is still not enough to conclude that the cost at the root dominates the whole tree.

Consider the recurrence on sizes \(n=2^k\):

\[
T(n)=2T(n/2)+f(n),
\]

and define:

\[
f(2^k)=
\begin{cases}
(2^k)^2,& k\text{ even},\\
(2^k)^3,& k\text{ odd}.
\end{cases}
\]

For all \(n=2^k\), we have:

\[
f(n)\ge n^2.
\]

In this recurrence \(a=2,b=2,d=1\), so \(f(n)=\Omega(n^{1+1})\). The polynomial gap condition is satisfied with \(\varepsilon=1\).

But when \(k\) is even, \(f(n)=n^2\), while \(k-1\) is odd so:

\[
f(n/2)=(n/2)^3.
\]

The regularity ratio is:

\[
\frac{2f(n/2)}{f(n)}
=\frac{2(n/2)^3}{n^2}
=\frac n4.
\]

This ratio grows without bound, so there is no \(c<1\) satisfying the regularity condition.

Moreover, the two subproblems at the next level alone already have total cost:

\[
2f(n/2)=\frac{n^3}{4},
\]

which is larger in order than \(f(n)=n^2\) at the root node. Therefore \(T(n)\) cannot be upper-bounded by \(O(f(n))\) along the sequence of sizes with even \(k\).

This example shows that the polynomial gap condition only compares \(f(n)\) with the leaf cost. It does not control whether the cost can spike suddenly when transitioning to the subproblem size. The regularity condition provides exactly that control.

## 10. Regularity is sufficient, not always necessary

The regularity condition is a sufficient condition in this version of Case 3 of the Master Theorem. If a function does not satisfy this condition, we cannot apply Case 3 under that statement.

However, this **does not mean** the result \(T(n)=\Theta(f(n))\) is necessarily false. A specific recurrence might still yield that result due to other structure or a separate proof.

Three conclusions should be distinguished:

1. **Regularity proved:** Case 3 can be used if the polynomial gap and remaining assumptions also hold.
2. **Regularity not proved:** not enough grounds yet to use Case 3; further analysis is needed.
3. **Regularity actually fails:** the conclusion of Case 3 may still be true or false; the recurrence must be solved using a recursion tree, the substitution method, or another tool.

Do not turn the failure of one hypothesis of a theorem into a conclusion that the algorithm necessarily has a different complexity.

## 11. Recurrences with floor, ceil, or uneven branches

In actual code, subproblem sizes are usually integers. If a problem is split into two parts of sizes:

\[
n_1=\lfloor n/2\rfloor,
\qquad
n_2=\lceil n/2\rceil,
\]

then the total cost at the next level is:

\[
f(n_1)+f(n_2).
\]

The directly matching regularity condition is:

\[
f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)
\le c f(n)
\]

for a constant \(c<1\) and sufficiently large \(n\).

For \(a\) branches with sizes \(n_1,\ldots,n_a\), the general condition is:

\[
\sum_{j=1}^{a}f(n_j)\le c f(n).
\]

If the branches have sizes not exceeding \(\lceil n/b\rceil\) and \(f\) is non-decreasing, we can check a sufficient upper bound:

\[
a f(\lceil n/b\rceil)\le c f(n).
\]

This is the form to watch for when an algorithm splits data unevenly. Do not apply \(a f(n/b)\) mechanically if the actual code produces different subproblem sizes.

### 11.1. Example with halving and f(n) = n²

With two branches of floor and ceil sizes:

\[
\begin{aligned}
&f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)\\
&=\lfloor n/2\rfloor^2+\lceil n/2\rceil^2.
\end{aligned}
\]

If \(n=2k\), the sum equals:

\[
2k^2=\frac{n^2}{2}.
\]

If \(n=2k+1\), the sum equals:

\[
k^2+(k+1)^2
=\frac{n^2+1}{2}.
\]

For \(n\ge2\), this expression does not exceed a constant \(c<1\) times \(n^2\); for instance, one can choose \(c=3/4\). Thus the regularity condition still holds when splitting unevenly by one element.

## 12. How to verify regularity in a solution

When Case 3 needs to be applied, present all steps clearly:

**Step 1 — Identify the benchmark function.**

\[
d=\log_b a,\qquad g(n)=n^d.
\]

**Step 2 — Prove the polynomial gap.**

Find a constant \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{d+\varepsilon}).
\]

**Step 3 — Write the regularity inequality.**

\[
a f(n/b)\le c f(n).
\]

**Step 4 — Compute the ratio.**

If \(f(n)>0\), compute:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

**Step 5 — Find a constant less than 1.**

Prove that there exists \(c<1\) such that \(R(n)\le c\) for all sufficiently large \(n\). If the limit of \(R(n)\) is less than 1, one can choose \(c\) larger than the limit yet still less than 1.

**Step 6 — Conclude.**

Only after both the polynomial gap and regularity have been proved should you conclude:

\[
T(n)=\Theta(f(n)).
\]

If no \(c<1\) can be found, stop applying Case 3 and switch to recursion tree analysis or the substitution method.

## 13. Common mistakes

- **Only proving \(f(n)\) is larger than \(n^d\).** A polynomial gap with a fixed \(\varepsilon>0\) is required.
- **Forgetting the regularity condition.** Case 3 requires the total cost at the children to decrease by a fixed ratio less than 1.
- **Choosing \(c\) depending on \(n\).** A value \(c(n)<1\) approaching 1 cannot substitute for a fixed constant \(c<1\).
- **Confusing regularity with monotonicity.** An increasing function can still fail to satisfy regularity.
- **Confusing a sufficient condition with a necessary condition.** Failing regularity only means Case 3 cannot be used in this form; a separate analysis is needed.
- **Checking only a few small values.** The inequality must hold for all sufficiently large \(n\).
- **Ignoring the total cost at the child level.** \(a f(n/b)\) must be compared against \(f(n)\), not just a single child call.
- **Ignoring rounding.** With floor/ceil branches, use the actual child sizes or a proved upper bound.
- **Forgetting the leaf cost.** To conclude \(T(n)=\Theta(f(n))\), one must prove the leaf cost is \(O(f(n))\), usually via the polynomial gap condition.
- **Concluding from visual intuition of plots.** Finite plots can suggest trends but do not replace an asymptotic inequality proof.

## 14. Self-check exercises

1. State the regularity condition for the recurrence \(T(n)=aT(n/b)+f(n)\).
2. What properties of the constant \(c\) are required by the condition \(a f(n/b)\le c f(n)\)?
3. Why is the total cost at level \(i\) bounded by \(c^i f(n)\)?
4. For \(f(n)=n^p\) and \(p>\log_b a\), compute the regularity ratio.
5. For \(f(n)=n^d\log n\), what value does the regularity ratio approach?
6. Why is the polynomial gap condition still needed alongside regularity?
7. If \(R(n)<1\) for all large \(n\) but \(R(n)\to1\), is the regularity condition satisfied?
8. Does the failure of regularity prove that the result \(T(n)=\Theta(f(n))\) is false?
9. For two floor/ceil branches, write the appropriate regularity condition.
10. When regularity cannot be proved, how should the analysis proceed?

**Suggested answers**

1. There exists a constant \(c<1\) such that \(a f(n/b)\le c f(n)\) for all sufficiently large \(n\).
2. \(c\) must be a constant independent of \(n\), non-negative, and strictly less than 1.
3. At the first level, the total cost does not exceed \(c f(n)\); applying the same inequality to each node at subsequent levels reduces the sum by another factor of \(c\) per level.
4. \(R(n)=a(n/b)^p/n^p=b^{\log_b a-p}=b^{-(p-d)}<1\).
5. The ratio approaches 1, so no fixed constant \(c<1\) upper-bounds it for all sufficiently large \(n\).
6. Regularity controls the total cost of internal nodes; the polynomial gap ensures the leaf cost \(n^d\) does not exceed the order of \(f(n)\).
7. No. Because for every \(c<1\), the ratio will eventually exceed \(c\).
8. No. It is a sufficient condition of the theorem; when it fails, one must use a recursion tree, the substitution method, or a separate proof.
9. \(f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)\le c f(n)\), with a fixed \(c<1\) and sufficiently large \(n\).
10. Sum the costs level by level or use the substitution method; do not conclude via Case 3 when its conditions are missing.

## 15. Key takeaways

The regularity condition controls the rate of decrease of **the total cost of the subproblems** relative to the cost at the parent node. When \(a f(n/b)\le c f(n)\) for some constant \(c<1\), the costs of the internal levels form a geometric series whose sum is \(O(f(n))\). If simultaneously \(f(n)=\Omega(n^{d+\varepsilon})\), the leaf cost is also bounded by \(O(f(n))\), and the root node provides the \(\Omega(f(n))\) lower bound. Therefore \(T(n)=\Theta(f(n))\).

When applying Case 3 of the Master Theorem, prove the polynomial gap and the regularity condition separately. If the regularity ratio approaches 1, oscillates, or lacks a fixed upper bound strictly less than 1, analyze the recursion tree instead of forcing the recurrence into this case.
