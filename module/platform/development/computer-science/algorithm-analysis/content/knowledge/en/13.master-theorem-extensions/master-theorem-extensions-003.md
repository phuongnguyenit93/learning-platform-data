# Leaf-dominated cost case

When analyzing a recursive algorithm, we often split the work into smaller child calls and the work performed at each call itself. A recursion tree shows that total time does not depend only on the cost at the root node: a growing number of calls can cause the levels near the bottom and the base cases to determine the complexity.

For an equal-split recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

where \(a\ge1\) is the number of child calls, \(b>1\) is the size-reduction factor, and \(f(n)\) is the work at one node excluding child calls. If \(f(n)\) is smaller than a power of \(n\) relative to the total work at the leaves, the total cost is dominated by the leaves. This is the first case of the Master Theorem.

This lesson explains why the number of leaves has the form \(n^{\log_b a}\), how to compute work level by level, the condition for leaf cost to dominate, how to prove it via a recursion tree and substitution, and examples that help recognize cases where this conclusion cannot be applied.

## 1. Recurrence model and meaning of each component

Consider the recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

with base condition \(T(n)=\Theta(1)\) when \(n\le n_0\), where \(n_0\) is a constant threshold.

The components mean:

- \(T(n)\): total time or total number of operations when processing an input of size \(n\).
- \(a\): number of subproblems created at each call.
- \(n/b\): size of each subproblem in the equal-split model.
- \(f(n)\): work at the current node, such as splitting data, creating indices, checking, or combining results.
- \(T(n/b)\): cost of solving one subproblem.

One must distinguish \(f(n)\) from \(T(n)\). \(f(n)\) is only the work at one node; \(T(n)\) includes the entire call tree below that node.

### 1.1. Why must the base condition be examined?

Recursion stops when the problem size is sufficiently small. If each leaf has cost \(\Theta(1)\), the total cost at the leaves is proportional to the number of leaves. If the cost at each leaf is not constant, one must multiply the number of leaves by the corresponding base cost.

For example, if a call stops when \(n\le n_0\), directly sorting a segment of at most \(n_0\) elements takes constant time because \(n_0\) is fixed. Thus, the model \(T(n)=\Theta(1)\) at the leaves is reasonable.

## 2. Shape of the recursion tree

At level 0, the tree has only the root call of size \(n\).

At level 1, there are \(a\) child calls, each processing size \(n/b\).

At level 2, there are \(a^2\) calls, each processing size \(n/b^2\).

Continuing in this way, at level \(i\):

\[
\boxed{\text{number of nodes}=a^i,\qquad
\text{size of each node}=\frac{n}{b^i}.}
\]

This follows from two rules: each node spawns \(a\) child nodes, and the size of each subproblem shrinks by a factor of \(b\).

### 2.1. Tree height

Assume \(n=b^h\) so that the levels have integer sizes and the tree is balanced. After \(h\) splits:

\[
\frac{n}{b^h}=1.
\]

Hence:

\[
h=\log_b n.
\]

If the base condition is \(n\le n_0\), the exact height may differ by a constant:

\[
h=\left\lceil\log_b\frac{n}{n_0}\right\rceil.
\]

Since \(n_0\) is a constant, the height is still \(\Theta(\log n)\).

### 2.2. Number of leaves

If every non-leaf node spawns exactly \(a\) child nodes and the tree has height \(h\), the number of leaves is:

\[
L=a^h.
\]

Substituting \(h=\log_b n\):

\[
L=a^{\log_b n}.
\]

Using the identity \(x^{\log_y z}=z^{\log_y x}\), we get:

\[
\boxed{L=n^{\log_b a}.}
\]

Set:

\[
p=\log_b a.
\]

Then the number of leaves is \(\Theta(n^p)\). If each leaf has cost \(\Theta(1)\), the total cost at the leaves is also:

\[
\boxed{W_{\mathrm{leaf}}(n)=\Theta(n^p).}
\]

The quantity \(n^p\) is the key benchmark to compare against the work \(f(n)\) at internal nodes.

## 3. Work at a single level

At level \(i\), there are \(a^i\) nodes. Each node processes a problem of size \(n/b^i\), so the work at one node is \(f(n/b^i)\).

Total work of level \(i\):

\[
\boxed{W_i(n)=a^i f(n/b^i).}
\]

The total time of the algorithm consists of the work at all internal nodes and the leaves:

\[
T(n)=\sum_{i=0}^{h-1}a^i f(n/b^i)+W_{\mathrm{leaf}}(n).
\]

In the model where each leaf has constant cost:

\[
T(n)=\sum_{i=0}^{h-1}a^i f(n/b^i)+\Theta(a^h).
\]

To know whether the leaves dominate, we need to compare the sum of the \(W_i\) against \(a^h\), rather than only comparing \(f(n)\) at the root node against the cost of a single leaf.

## 4. Condition for leaf cost to dominate

Set:

\[
p=\log_b a.
\]

The leaf-dominated case occurs when there exists a constant \(\varepsilon>0\) such that:

\[
\boxed{f(n)=O(n^{p-\varepsilon}).}
\]

In other words, the work at each node grows more slowly than \(n^p\) by at least a polynomial power.

Then:

\[
\boxed{T(n)=\Theta(n^p)=\Theta(n^{\log_b a}).}
\]

This result assumes:

- \(a\ge1\) and \(b>1\) are constants.
- The subproblems have size approximately \(n/b\).
- There are \(a\) child calls at each internal node.
- The node cost is non-negative and bounded as in the condition above.
- The cost per leaf is \(\Theta(1)\).

### 4.1. Geometric series intuition

Suppose:

\[
f(n)=O(n^d),\qquad d=p-\varepsilon.
\]

The cost at level \(i\) is bounded by:

\[
\begin{aligned}
W_i(n)
&=a^i O((n/b^i)^d)\\
&=O(n^d(a/b^d)^i).
\end{aligned}
\]

Since \(p=\log_b a\), we have \(a=b^p\). Therefore:

\[
\frac{a}{b^d}
=b^{p-d}
=b^\varepsilon>1.
\]

The level costs grow geometrically as we move toward the bottom. The levels near the leaves have the largest total work, and their sum is of the same order as the cost at the leaves.

### 4.2. The polynomial gap condition is necessary

The condition \(f(n)=O(n^{p-\varepsilon})\) is stronger than merely saying \(f(n)=o(n^p)\).

For example, \(f(n)=n^p/\log n\) is smaller than \(n^p\), but not smaller than \(n^p\) by a fixed power. This case does not directly belong to Case 1 of the Master Theorem.

This distinction matters: levels near the root can contribute more in total than one leaf level if the cost decreases too slowly.

## 5. First case of the Master Theorem

For the standard recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

set \(p=\log_b a\). If there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{p-\varepsilon}),
\]

then:

\[
\boxed{T(n)=\Theta(n^p).}
\]

This is the first case of the Master Theorem. The conclusion states that the total cost has the same order as the number of leaves times the base cost, because the work at internal nodes is not large enough to change that growth order.

### 5.1. Quick identification steps

1. Identify \(a\), \(b\), and \(f(n)\) from the recurrence.
2. Compute \(p=\log_b a\).
3. Write \(n^p\), which is the growth benchmark for the number of leaves.
4. Compare \(f(n)\) against \(n^p\).
5. Check whether there is a fixed \(\varepsilon>0\) such that \(f(n)=O(n^{p-\varepsilon})\).
6. Check whether the base condition has constant cost and the tree has the proper structure.
7. If all conditions are satisfied, conclude \(T(n)=\Theta(n^p)\).

Do not replace the condition in step 5 with a vague remark that \(f(n)\) is “a bit smaller”.

## 6. Example 1: eight subproblems, each of size one half

Consider:

\[
T(n)=8T(n/2)+n^2,\qquad T(1)=\Theta(1).
\]

We have:

\[
a=8,\qquad b=2,\qquad f(n)=n^2.
\]

Exponent of the number of leaves:

\[
p=\log_2 8=3.
\]

Therefore:

\[
n^p=n^3.
\]

We can choose \(\varepsilon=1\), because:

\[
f(n)=n^2=O(n^{3-1}).
\]

The Case 1 condition is satisfied. Therefore:

\[
\boxed{T(n)=\Theta(n^3).}
\]

### 6.1. Checking with a recursion tree

At level \(i\):

- There are \(8^i\) nodes.
- Each node has size \(n/2^i\).
- The work at each node is \((n/2^i)^2\).

Total work of the level:

\[
W_i=8^i(n/2^i)^2
=n^2\cdot2^i.
\]

The height is \(\log_2 n\). At the last level before the leaves:

\[
W_{h-1}
=\Theta(n^2\cdot n)
=\Theta(n^3).
\]

The total work of internal nodes is an increasing geometric series, with sum \(\Theta(n^3)\). The number of leaves is:

\[
8^{\log_2 n}=n^3,
\]

so the cost at the leaves is also \(\Theta(n^3)\). The two calculations match.

## 7. Example 2: three subproblems, each of size one half

Consider:

\[
T(n)=3T(n/2)+n.
\]

We have:

\[
p=\log_2 3\approx1.585.
\]

Choose \(\varepsilon=p-1>0\). Then:

\[
n=O(n^{p-\varepsilon}).
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^{\log_2 3}).}
\]

### 7.1. Level-by-level analysis

At level \(i\):

\[
W_i=3^i\frac{n}{2^i}
=n(3/2)^i.
\]

The ratio between two consecutive levels is \(3/2>1\). The work increases toward the bottom.

At depth \(h=\log_2 n\):

\[
W_h=n(3/2)^{\log_2 n}
=n^{\log_2 3}.
\]

Therefore, the levels near the bottom and the leaves determine the total time.

## 8. Example 3: four subproblems, each of size one half

Consider:

\[
T(n)=4T(n/2)+n.
\]

We have:

\[
p=\log_2 4=2.
\]

Since \(f(n)=n=O(n^{2-1})\), choose \(\varepsilon=1\). Hence:

\[
\boxed{T(n)=\Theta(n^2).}
\]

At level \(i\), the work is:

\[
W_i=4^i\frac{n}{2^i}=n2^i.
\]

The cost doubles at every level. At the bottom, the total work reaches order \(n^2\), the same order as the number of leaves.

## 9. Example 4: constant cost at a node

Consider:

\[
T(n)=2T(n/2)+1.
\]

We have \(p=\log_2 2=1\) and \(f(n)=1=O(n^{1-\varepsilon})\), for instance \(\varepsilon=1/2\).

Therefore:

\[
\boxed{T(n)=\Theta(n).}
\]

Each level has \(2^i\) nodes, each costing one unit. The total cost at the final level is \(\Theta(n)\), and the number of leaves is also \(n\). The total cost over the whole tree is \(\Theta(n)\).

This example shows that even if each internal node does only a constant amount of work, the rapid growth in the number of nodes still makes the total work at levels near the bottom large.

## 10. Example 5: one child call

Consider:

\[
T(n)=T(n/2)+n^{-1}.
\]

Here \(a=1\), \(b=2\), so:

\[
p=\log_2 1=0.
\]

The cost per internal node is \(f(n)=n^{-1}\). Choosing \(\varepsilon=1\), we have:

\[
f(n)=O(n^{-\varepsilon}).
\]

If the base cost is \(\Theta(1)\), Case 1 gives:

\[
T(n)=\Theta(1).
\]

There is exactly one leaf. The total cost at internal nodes is:

\[
\frac1n+\frac2n+\frac4n+\cdots+\Theta(1),
\]

understood over sizes \(n,n/2,n/4,\ldots\). This is a geometric series increasing toward the bottom, yet the sum is still bounded by a constant.

Note: if \(f(n)=n^{-1}\) is replaced by \(f(n)=1\), the Case 1 condition no longer holds. Then each level costs one unit and there are \(\Theta(\log n)\) levels, so \(T(n)=\Theta(\log n)\). Do not apply Case 1 merely because \(a=1\).

## 11. Proof using geometric series summation

We prove the Case 1 result using a recursion tree.

Set:

\[
p=\log_b a,\qquad h=\lfloor\log_b n\rfloor.
\]

Assume:

\[
f(n)=O(n^{p-\varepsilon})
\]

for some \(\varepsilon>0\).

At level \(i\), the total work at internal nodes:

\[
\begin{aligned}
W_i
&=a^i f(n/b^i)\\
&=O\left(a^i(n/b^i)^{p-\varepsilon}\right)\\
&=O\left(n^{p-\varepsilon}
\left(\frac{a}{b^{p-\varepsilon}}\right)^i\right).
\end{aligned}
\]

Since \(a=b^p\):

\[
\frac{a}{b^{p-\varepsilon}}
=\frac{b^p}{b^{p-\varepsilon}}
=b^\varepsilon>1.
\]

Therefore:

\[
W_i=O(n^{p-\varepsilon}b^{\varepsilon i}).
\]

Total work of internal nodes:

\[
\begin{aligned}
W_{\mathrm{internal}}
&=O\left(n^{p-\varepsilon}
\sum_{i=0}^{h-1}b^{\varepsilon i}\right)\\
&=O\left(n^{p-\varepsilon}b^{\varepsilon h}\right).
\end{aligned}
\]

Since \(h=\Theta(\log_b n)\) and \(b^h=\Theta(n)\), we have:

\[
b^{\varepsilon h}=\Theta(n^\varepsilon).
\]

Hence:

\[
W_{\mathrm{internal}}=O(n^p).
\]

On the other hand, the number of leaves is \(\Theta(n^p)\) and each leaf costs \(\Theta(1)\), so:

\[
W_{\mathrm{leaf}}=\Theta(n^p).
\]

Since total costs are non-negative:

\[
T(n)=W_{\mathrm{internal}}+W_{\mathrm{leaf}}
=O(n^p)+\Theta(n^p).
\]

Hence the upper and lower bounds have the same order:

\[
\boxed{T(n)=\Theta(n^p).}
\]

This is the mathematical reason for the conclusion “leaf cost dominates”.

## 12. Proof using substitution and induction

The recursion tree provides clear intuition, while substitution checks the result by induction.

Consider the recurrence:

\[
T(n)=aT(n/b)+O(n^{p-\varepsilon}),
\qquad p=\log_b a.
\]

Assume that for sufficiently large \(n\):

\[
f(n)\le d n^{p-\varepsilon}
\]

for some constant \(d>0\). To make the induction close, we use the stronger hypothesis:

\[
T(n)\le Cn^p-Dn^{p-\varepsilon},
\]

where \(C,D>0\) will be chosen appropriately. Assume the inequality holds for the subproblems. Substituting into the recurrence:

\[
\begin{aligned}
T(n)
&\le a\left(C(n/b)^p-D(n/b)^{p-\varepsilon}\right)
+dn^{p-\varepsilon}\\
&=Cn^p-D b^\varepsilon n^{p-\varepsilon}
+dn^{p-\varepsilon}.
\end{aligned}
\]

Here we used \(a=b^p\). If we choose:

\[
D(b^\varepsilon-1)\ge d,
\]

then:

\[
T(n)\le Cn^p-Dn^{p-\varepsilon}.
\]

Next choose \(C\) sufficiently large so that the inequality holds at the base cases. Thus, induction gives \(T(n)=O(n^p)\). Together with the lower bound from the number of leaves in the next paragraph, we have \(T(n)=\Theta(n^p)\).

For the lower bound, use the number of leaves: there are \(\Theta(n^p)\) leaves, each costing at least a positive constant, so:

\[
T(n)=\Omega(n^p).
\]

Combining the two bounds gives \(T(n)=\Theta(n^p)\).

## 13. Why is comparing at the root not enough?

A common mistake is looking at \(f(n)\) at the root node and concluding it is smaller than the cost at the leaves. However, a level can have very many nodes.

For example, if each node performs \(n\) operations, at depth \(i\) each node performs only \(n/b^i\) operations. Yet the number of nodes is \(a^i\). The level total is the product of the two quantities:

\[
W_i=a^i f(n/b^i).
\]

Therefore, the work at a single node decreasing does not mean the total work of the whole level decreases. The number of nodes can grow faster than the per-node cost decreases.

The Case 1 condition is designed to account for both of these effects simultaneously.

## 14. Boundary with the balanced-cost case

If:

\[
f(n)=\Theta(n^p),
\]

the cost at each level has the same order:

\[
W_i=\Theta(n^p).
\]

There are \(\Theta(\log n)\) levels, so:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

This is the balanced case of the Master Theorem, not the leaf-dominated case.

Example:

\[
T(n)=2T(n/2)+n.
\]

Here \(p=1\), \(f(n)=n^p=n\), so:

\[
T(n)=\Theta(n\log n).
\]

If one mistakes this for Case 1 and concludes \(\Theta(n)\), one has ignored the contribution of all the levels.

## 15. Boundary when node cost is larger than leaf cost

If:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

with \(\varepsilon>0\), the cost at nodes near the root can dominate. In the standard Master Theorem, the regularity condition is also needed:

\[
af(n/b)\le c f(n)
\]

for some constant \(c<1\) and sufficiently large \(n\). When the appropriate conditions hold, the total cost is of order:

\[
T(n)=\Theta(f(n)).
\]

This is the third case. The regularity condition ensures the cost decreases fast enough down the tree so that the sum does not accumulate too much at deep levels.

Example:

\[
T(n)=2T(n/2)+n^2.
\]

We have \(p=1\), while \(f(n)=n^2\) is larger than \(n^{1+\varepsilon}\) with \(\varepsilon=1\). The cost at the root and upper levels dominates, giving:

\[
T(n)=\Theta(n^2).
\]

## 16. Case without a polynomial gap

Consider:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

Here \(p=1\), since \(a=b=2\). We have:

\[
f(n)=\frac{n}{\log n}=o(n),
\]

but there exists no fixed \(\varepsilon>0\) such that:

\[
\frac{n}{\log n}=O(n^{1-\varepsilon}).
\]

At level \(i\), the size of each problem is \(n/2^i\), and the number of nodes is \(2^i\). Ignoring constant-size levels, the level work is:

\[
W_i
=2^i\frac{n/2^i}{\log(n/2^i)}
=\frac{n}{\log(n/2^i)}.
\]

Let \(j\) be the number of remaining levels to the leaves. The sum over the levels has an equivalent form:

\[
n\sum_{j=1}^{\Theta(\log n)}\frac1j
=\Theta(n\log\log n).
\]

The leaf cost is \(\Theta(n)\), but the sum of internal levels is \(\Theta(n\log\log n)\), larger by a factor of \(\log\log n\). Therefore:

\[
T(n)=\Theta(n\log\log n),
\]

not \(\Theta(n)\).

This example shows that \(f(n)=o(n^p)\) is still not enough to conclude that the leaves dominate.

## 17. Leaf cost is not always constant

The conclusion \(T(n)=\Theta(n^p)\) depends on the assumption that each leaf has cost \(\Theta(1)\).

If each leaf directly processes a problem of size at most \(n_0\), where \(n_0\) is a constant, this assumption usually holds.

However, if the stopping condition is a size \(m(n)\) that grows with \(n\), or each leaf must write a large object, the leaf cost may not be constant.

Suppose:

- There are \(\Theta(n^p)\) leaves.
- Each leaf has cost \(\Theta(g(n))\).

Then:

\[
W_{\mathrm{leaf}}(n)=\Theta(n^p g(n)).
\]

One must compare the work at internal nodes against this new quantity. One cannot apply the Case 1 conclusion verbatim if the base condition no longer has constant cost.

## 18. Sizes that are not exact powers

Tree analysis often assumes \(n=b^h\) to keep expressions tidy. In real algorithms, \(n\) may not be a power of \(b\), and subproblem sizes are often:

\[
\lfloor n/b\rfloor
\quad\text{or}\quad
\lceil n/b\rceil.
\]

If child sizes still shrink by a constant ratio and rounding differences only affect constants, the tree height remains \(\Theta(\log n)\) and the number of leaves remains of order \(\Theta(n^p)\) in the standard model.

When proving rigorously, one can:

- Assume \(n\) is a power of \(b\) to find the growth order.
- Then argue that rounding does not alter the asymptotic result.
- Or use the recurrence with \(\lfloor n/b\rfloor\), \(\lceil n/b\rceil\) and prove by induction.

Rounding should not be treated as negligible if it changes the number of branches, branch sizes, or stopping condition in a way not bounded by a constant.

## 19. Unbalanced trees and limits of the basic Master Theorem

The basic Master Theorem assumes every node spawns the same number of child calls and the subproblems have equal sizes. Some algorithms produce different branches, for example:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

One cannot simply substitute \(a=2\), \(b=3/2\) and apply the formula \(n^{\log_b a}\), because the two branches do not have the same size.

In the case of unequal splits, one must use a recursion tree with per-branch sizes or a more general tool such as the Akra–Bazzi theorem when the theorem's assumptions are satisfied.

The core idea remains comparing the total work by level and the cost at the leaves, but node counts and node sizes must be computed according to the true structure of the tree.

## 20. When to use Akra–Bazzi?

A more general recurrence form is:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x),
\]

where \(0<b_i<1\), \(a_i>0\), and the perturbation functions satisfy suitable growth conditions, typically stated in the form \(h_i(x)=O(x/\log^2 x)\). The function \(g(x)\) must also satisfy the regularity and polynomial-boundedness conditions of the theorem.

Under the standard conditions of the Akra–Bazzi theorem, find \(p\) as the solution to:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Then one form of the result is:

\[
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right).
\]

If the integral is bounded by a constant, the result is \(\Theta(x^p)\), corresponding to the situation where the work at the base branches dominates in terms of growth. If the integral grows, the work at internal nodes also contributes to the final order.

Akra–Bazzi has a broader scope than the equal-split Master Theorem, but one must still verify the conditions of the recurrence. Do not use this formula merely because a recurrence has multiple branches.

## 21. Separating leaf work from the number of leaves

When reading a recursion tree, ask two separate questions:

1. How many leaves are there?
2. How much does each leaf cost?

If there are \(L(n)\) leaves and each leaf costs roughly the same \(c_{\mathrm{leaf}}(n)\), the total leaf cost is:

\[
W_{\mathrm{leaf}}(n)
=L(n)c_{\mathrm{leaf}}(n).
\]

If the leaves have different costs:

\[
W_{\mathrm{leaf}}(n)
=\sum_{\ell\in\mathrm{Leaves}}c_\ell.
\]

Counting leaves without considering the cost per leaf can lead to wrong conclusions. For example, one tree has many leaves where each leaf only returns a value; another tree has the same number of leaves, but each leaf must also process a large block of data.

## 22. Connection to real algorithms

### 22.1. Splitting into many small subproblems

An algorithm may split the input into \(a\) parts, recursively process each part, and then do an amount of work \(f(n)\) to combine the results. If the combining work is small enough compared to the total base work, the number of final subproblems determines the total time.

For example, an algorithm may create many child branches and at each node inspect only a small amount of information. Even though each inspection is cheap, the number of nodes near the bottom can be very large.

### 22.2. Analyzing operation counts instead of only wall-clock time

In theoretical analysis, \(T(n)\) usually counts basic operations. On real systems, leaves may access different data, causing cache misses or I/O. Then:

- The number of leaves still describes the number of base tasks.
- The cost per leaf may vary depending on data location.
- Data transfer and synchronization costs may not be in the original \(f(n)\).

If the goal is actual running time, those costs must be incorporated into the model or measured separately.

## 23. Identification table for the three Master cases

Set \(p=\log_b a\). The following table summarizes the three standard cases:

| Comparing \(f(n)\) with \(n^p\) | Condition | Result |
|---|---|---|
| Smaller by a power | \(f(n)=O(n^{p-\varepsilon})\) with \(\varepsilon>0\) | \(\Theta(n^p)\) |
| Same order, possibly times log | \(f(n)=\Theta(n^p\log^k n)\), \(k\ge0\) | \(\Theta(n^p\log^{k+1}n)\) in the standard form |
| Larger by a power | \(f(n)=\Omega(n^{p+\varepsilon})\), with regularity condition | \(\Theta(f(n))\) |

For this lesson, the first case is the focus. The other two cases are stated to avoid misapplying the conditions.

## 24. Common mistakes

- **Looking only at the cost at the root node.** One must multiply the cost per node by the number of nodes at the same level.
- **Forgetting the number of leaves.** The base cost must be multiplied by the number of leaves, not taken as the cost of a single base call.
- **Confusing \(a\) with \(b\).** \(a\) determines the number of branches; \(b\) determines the size of each branch.
- **Computing the exponent wrongly.** The number of leaves is \(n^{\log_b a}\), not \(n^{\log_a b}\).
- **Using \(f(n)=o(n^p)\) instead of the Case 1 condition.** A polynomial gap \(n^{p-\varepsilon}\) with a fixed \(\varepsilon>0\) is required.
- **Ignoring the base cost.** The conclusion depends on the cost at the leaves.
- **Applying Master to unequal branches.** Recurrences with different subproblem sizes need a different analysis.
- **Ignoring the regularity condition in Case 3.** A lower bound on \(f(n)\) is not enough.
- **Confusing total cost with the maximum cost of a single level.** One must sum the work across all levels.
- **Ignoring rounding and stopping conditions.** One must check whether they affect the asymptotics.
- **Equating operation counts with wall-clock time.** I/O, cache, and synchronization can alter the cost.
- **Using the number of leaves as the conclusion when leaf cost is not constant.** One must compute the true total cost of the leaves.

## 25. Procedure for solving a recurrence in the leaf-dominated case

When encountering an equal-split recurrence, proceed as follows:

1. Write down the base condition and the domain of \(n\) clearly.
2. Identify the number of child calls \(a\), the division factor \(b\), and the node cost \(f(n)\).
3. Compute \(p=\log_b a\).
4. Compute the tree height \(h=\Theta(\log_b n)\).
5. Compute the number of leaves \(a^h=\Theta(n^p)\).
6. Determine the cost per leaf; if it is \(\Theta(1)\), the total leaf cost is \(\Theta(n^p)\).
7. Check whether there is an \(\varepsilon>0\) such that \(f(n)=O(n^{p-\varepsilon})\).
8. If the condition holds, use Case 1 to conclude \(T(n)=\Theta(n^p)\).
9. If the condition does not hold, compute \(W_i=a^if(n/b^i)\) and sum by level or use an appropriate theorem.
10. Double-check the result with a small example or substitution.

## 26. Self-check exercises

**Question 1.** In the recurrence \(T(n)=aT(n/b)+f(n)\), how many nodes are at level \(i\)?

**Answer:** \(a^i\).

**Question 2.** If the tree height is \(\log_b n\), what order is the number of leaves?

**Answer:** \(a^{\log_b n}=n^{\log_b a}\).

**Question 3.** What is the main condition of Case 1 in the Master Theorem?

**Answer:** There exists \(\varepsilon>0\) such that \(f(n)=O(n^{\log_b a-\varepsilon})\), together with the standard assumptions on the recurrence and base cost.

**Question 4.** Solve \(T(n)=8T(n/2)+n^2\).

**Answer:** \(p=\log_2 8=3\), \(n^2=O(n^{3-1})\), so \(T(n)=\Theta(n^3)\).

**Question 5.** Solve \(T(n)=3T(n/2)+n\).

**Answer:** \(p=\log_2 3>1\), the node cost is smaller than \(n^p\) by a power, so \(T(n)=\Theta(n^{\log_2 3})\).

**Question 6.** Why does \(f(n)=n/\log n\) not satisfy the Case 1 condition directly when \(p=1\)?

**Answer:** Because there exists no fixed \(\varepsilon>0\) such that \(n/\log n=O(n^{1-\varepsilon})\).

**Question 7.** If there are \(\Theta(n^p)\) leaves and each leaf costs \(\Theta(g(n))\), what is the total cost at the leaves?

**Answer:** \(\Theta(n^p g(n))\).

**Question 8.** Why does the recurrence \(T(n)=T(n/2)+1\) not belong to Case 1 with \(p=0\)?

**Answer:** \(f(n)=1\) is not bounded by \(O(n^{-\varepsilon})\) for any \(\varepsilon>0\); the total cost is \(\Theta(\log n)\).

---

In the leaf-dominated cost case, the number of child calls grows fast enough that work at the levels near the bottom determines the total time. For the standard recurrence \(T(n)=aT(n/b)+f(n)\), the number of leaves is of order \(n^{\log_b a}\). If the cost at each leaf is constant and \(f(n)=O(n^{\log_b a-\varepsilon})\) for some \(\varepsilon>0\), the total work of internal nodes does not exceed the same order as the leaf cost. Therefore \(T(n)=\Theta(n^{\log_b a})\). The polynomial-gap condition, equal-split structure, and base cost must be verified before applying the conclusion.