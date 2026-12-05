# Balanced cost across recursion tree levels

## Learning Objectives

After this lesson, you can:

- Recognize the balance condition between the number of subproblems and the processing cost at each node.
- Explain why the total cost of the levels has the same order in the balanced case.
- Derive the result from the recursion tree instead of only memorizing the Master theorem formula.
- Compute the cost of the internal levels and the cost at the leaves separately.
- Apply the balanced case to recurrences with linear, quadratic, or other polynomial costs.
- Extend the calculation when the cost per node has an additional logarithmic factor.
- Distinguish cases whose total is \(n^d\log n\), \(n^d\log^2 n\), \(n^d\log\log n\), or \(n^d\).
- Check assumptions before applying the formula, especially for uneven recurrences or those with extra terms.

## 1. What is the balanced case?

A divide-and-conquer algorithm usually splits a problem of size \(n\) into a number of subproblems, solves them recursively, and then combines the results. A basic recurrence form is:

\[
T(n)=aT(n/b)+f(n),
\]

where:

- \(a\) is the number of subproblems at each node.
- \(n/b\) is the size of each subproblem.
- \(f(n)\) is the cost at the current node, excluding the time to solve the subproblems.
- \(a\geq 1\), \(b>1\) are constants.
- Problems with size below a fixed threshold are solved in constant time.

The recursion tree helps divide the total time into the cost at each level. At deeper levels, there are more nodes, but each node processes a smaller problem. These two trends can offset each other.

The **balanced case** occurs when the increase in the number of nodes just offsets the decrease in cost at each node. For a polynomial node cost of the form \(f(n)=\Theta(n^d)\), the balance condition is:

\[
a=b^d.
\]

Then, the total cost of each internal level has order \(\Theta(n^d)\). If the tree has \(\Theta(\log n)\) levels, the total cost of the internal part is:

\[
\Theta(n^d\log n).
\]

This is the balanced case of the Master theorem, often called case 2 when \(d=\log_b a\).

## 2. Computing the total cost of a level

At level 0 there is one node, which is the root problem with size \(n\).

At level 1 there are \(a\) nodes, each with size \(n/b\).

At level 2 there are \(a^2\) nodes, each with size \(n/b^2\).

In general, at level \(i\):

- Number of nodes: \(a^i\).
- Size of each node: \(n/b^i\).
- Cost at one node: \(f(n/b^i)\).
- Total cost of the entire level:

\[
C_i=a^i f\left(\frac{n}{b^i}\right).
\]

This is the quantity to compare across levels. An increase in the number of nodes does not by itself prove that the total level cost increases; one must multiply the number of nodes by the cost of a single node.

If \(f(n)=\Theta(n^d)\), we have:

\[
\begin{aligned}
C_i
&=a^i\Theta\left((n/b^i)^d\right)\\
&=\Theta\left(a^i n^d/b^{id}\right)\\
&=\Theta\left(n^d(a/b^d)^i\right).
\end{aligned}
\]

The ratio:

\[
r=\frac{a}{b^d}
\]

shows how the total level cost changes when going down the tree.

- \(r=1\): the costs of the levels are equal in order.
- \(r>1\): the costs of the levels increase with depth.
- \(0<r<1\): the costs of the levels decrease with depth.

The case this lesson focuses on is \(r=1\), that is, \(a=b^d\).

## 3. Balance condition equivalent to the critical exponent

Let:

\[
d=\log_b a.
\]

By logarithm properties:

\[
a=b^d.
\]

Therefore, the condition \(a=b^d\) can also be written as:

\[
d=\log_b a.
\]

The exponent \(d\) is the critical exponent of the recurrence. It determines the number of leaves when the tree splits evenly.

If the tree stops when the problem size reaches a constant, the height of the tree is:

\[
L=\log_b n.
\]

Number of leaves:

\[
a^L
=a^{\log_b n}
=n^{\log_b a}
=n^d.
\]

Therefore, if each leaf has cost \(\Theta(1)\), the total cost at the leaves is:

\[
C_{\mathrm{leaf}}=\Theta(n^d).
\]

This result is very important: in the balanced case, the leaf cost is smaller by a factor of \(\log n\) than the total cost of the internal levels. Hence, the leaves do not change the order \(\Theta(n^d\log n)\).

## 4. Why does each level have the same cost?

When \(a=b^d\), substituting into the level cost expression:

\[
\begin{aligned}
C_i
&=\Theta\left(n^d(a/b^d)^i\right)\\
&=\Theta\left(n^d\cdot 1^i\right)\\
&=\Theta(n^d).
\end{aligned}
\]

The level index \(i\) disappears from the expression. That means the total work at each level has the same order, even though:

- The number of nodes increases as \(a^i\).
- The size of each node decreases as \(b^i\).
- The work at a single node decreases as \(b^{id}\).

The number of nodes increases at exactly the same rate as the cost of each node decreases. This is the meaning of balance.

There are \(\Theta(\log n)\) internal levels. Since each level has cost \(\Theta(n^d)\), the sum is:

\[
C_{\mathrm{internal}}
=
\sum_{i=0}^{L-1}\Theta(n^d)
=
\Theta(n^d\log n).
\]

Adding the leaf cost:

\[
T(n)
=
\Theta(n^d\log n)+\Theta(n^d)
=
\boxed{\Theta(n^d\log n)}.
\]

## 5. Example 1: Merge Sort

Merge Sort splits the array into two halves, sorts each half, and then merges the two halves in linear time:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Here:

- \(a=2\).
- \(b=2\).
- \(f(n)=\Theta(n)\), so \(d=1\).
- \(b^d=2^1=2=a\).

The balance condition is satisfied.

At level \(i\), there are \(2^i\) subproblems, each of size \(n/2^i\). The merge cost at each node is \(\Theta(n/2^i)\). Total level cost:

\[
C_i
=
2^i\Theta(n/2^i)
=
\Theta(n).
\]

There are \(\log_2 n\) internal levels. The leaf cost is \(\Theta(n)\). Therefore:

\[
T(n)=\Theta(n\log n).
\]

| Level | Number of nodes | Size per node | Cost per node | Total level cost |
|---:|---:|---:|---:|---:|
| 0 | \(1\) | \(n\) | \(n\) | \(n\) |
| 1 | \(2\) | \(n/2\) | \(n/2\) | \(n\) |
| 2 | \(4\) | \(n/4\) | \(n/4\) | \(n\) |
| 3 | \(8\) | \(n/8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n/2^i\) | \(n\) |
| Leaves | \(n\) | Constant | Constant | \(n\) |

The number of nodes doubles, while the cost per node halves. The total level cost stays unchanged.

## 6. Example 2: four subproblems and quadratic cost

Consider the recurrence:

\[
T(n)=4T(n/2)+\Theta(n^2).
\]

We have:

- \(a=4\).
- \(b=2\).
- \(d=2\).
- \(b^d=2^2=4=a\).

Therefore, the recurrence is balanced.

At level \(i\), there are \(4^i\) nodes, each with size \(n/2^i\). The cost at one node is \(\Theta((n/2^i)^2)\). Total level cost:

\[
\begin{aligned}
C_i
&=4^i\Theta((n/2^i)^2)\\
&=\Theta(4^i n^2/4^i)\\
&=\Theta(n^2).
\end{aligned}
\]

There are \(\Theta(\log n)\) internal levels, so:

\[
C_{\mathrm{internal}}=\Theta(n^2\log n).
\]

The number of leaves is:

\[
4^{\log_2 n}=n^2.
\]

Each leaf takes constant time, so the total leaf cost is \(\Theta(n^2)\). Final result:

\[
T(n)=\boxed{\Theta(n^2\log n)}.
\]

## 7. Example 3: eight subproblems and cubic cost

Consider:

\[
T(n)=8T(n/2)+\Theta(n^3).
\]

We have \(a=8\), \(b=2\), \(d=3\), and:

\[
b^d=2^3=8=a.
\]

At level \(i\), the total cost is:

\[
\begin{aligned}
C_i
&=8^i\Theta((n/2^i)^3)\\
&=\Theta(8^i n^3/8^i)\\
&=\Theta(n^3).
\end{aligned}
\]

Because there are \(\Theta(\log n)\) levels, the total internal cost is \(\Theta(n^3\log n)\). The number of leaves is \(8^{\log_2 n}=n^3\), so the leaf cost is \(\Theta(n^3)\).

Hence:

\[
T(n)=\boxed{\Theta(n^3\log n)}.
\]

The examples above show that the balanced case does not only occur with linear cost. It can appear at any polynomial degree \(d\), as long as the number of subproblems and the size reduction ratio satisfy \(a=b^d\).

## 8. The balanced case in the Master theorem

The Master theorem considers the recurrence:

\[
T(n)=aT(n/b)+f(n).
\]

Let:

\[
d=\log_b a.
\]

An important form of case 2 is:

\[
f(n)=\Theta(n^d).
\]

Then:

\[
T(n)=\Theta(n^d\log n).
\]

The recursion tree view explains this formula: each level has total cost \(\Theta(n^d)\), and there are \(\Theta(\log n)\) levels.

The point to remember is that \(d\) is not an arbitrarily chosen exponent. It is determined by the decomposition structure \(a,b\). The non-recursive cost must have the same polynomial degree as \(n^d\) to achieve basic balance.

Examples:

| Recurrence | \(d=\log_b a\) | Node cost \(f(n)\) | Result |
|---|---:|---:|---|
| \(2T(n/2)+n\) | \(1\) | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| \(4T(n/2)+n^2\) | \(2\) | \(\Theta(n^2)\) | \(\Theta(n^2\log n)\) |
| \(8T(n/2)+n^3\) | \(3\) | \(\Theta(n^3)\) | \(\Theta(n^3\log n)\) |
| \(9T(n/3)+n^2\) | \(2\) | \(\Theta(n^2)\) | \(\Theta(n^2\log n)\) |

In the last row, \(a=9\), \(b=3\), so \(d=\log_3 9=2\), and \(a=b^d=9\).

## 9. Extension with logarithmic factors

In many recurrences, the cost at each node is not just \(n^d\), but also includes a logarithmic factor:

\[
f(n)=\Theta(n^d\log^k n).
\]

When \(d=\log_b a\), the polynomial part is still balanced. However, the logarithmic factor changes with the subproblem size, so the total costs of the levels are no longer identical.

At level \(i\):

\[
\begin{aligned}
C_i
&=a^i\Theta\left((n/b^i)^d
\log^k(n/b^i)\right)\\
&=\Theta\left(n^d\log^k(n/b^i)\right),
\end{aligned}
\]

because \(a=b^d\).

If \(n=b^L\), we have:

\[
\log_b(n/b^i)=L-i.
\]

Therefore:

\[
C_i=\Theta(n^d(L-i)^k),
\]

with the understanding that the logarithm is taken on sizes larger than the base threshold.

The sum across levels corresponds to:

\[
n^d\sum_{j=1}^{L}j^k.
\]

For \(k\geq0\), the sum of powers has order:

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1}).
\]

Since \(L=\Theta(\log n)\), we obtain:

\[
T(n)=\boxed{\Theta(n^d\log^{k+1}n)}
\]

when \(k\geq0\), under the base condition and standard decomposition assumptions.

This is the common extended form of the balanced case in the Master theorem.

## 10. Example: level cost with one extra logarithm

Consider:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

We have \(d=\log_2 2=1\), so the polynomial part of the node cost is \(n^1\), equal to the critical exponent.

At level \(i\):

\[
C_i
=
2^i\Theta\left(
\frac{n}{2^i}\log\frac{n}{2^i}
\right).
\]

Simplifying:

\[
C_i=\Theta(n(\log n-i))
\]

when using base-2 logarithm and \(n\) is a power of 2.

Levels near the root have a higher cost because the logarithm of the problem size is still large. The cost decreases with depth, yet the polynomial part \(n\) remains balanced between the number of nodes and the size of each node.

Summing the levels:

\[
\begin{aligned}
C_{\mathrm{internal}}
&=\Theta\left(n\sum_{j=1}^{L}j\right)\\
&=\Theta(nL^2)\\
&=\Theta(n\log^2 n).
\end{aligned}
\]

The leaf cost is \(\Theta(n)\), smaller than the internal sum. Therefore:

\[
T(n)=\boxed{\Theta(n\log^2 n)}.
\]

Note: this is not a case where every level has the same cost. This is a case balanced in the polynomial part, while the logarithmic factor creates a systematic variation across levels.

## 11. Extension with negative powers of logarithms

One can consider more broadly:

\[
f(n)=\Theta\left(\frac{n^d}{\log^p n}\right),
\]

with \(d=\log_b a\) and \(p\) a positive constant.

The total level cost has the form:

\[
C_i
=
\Theta\left(
\frac{n^d}{(L-i)^p}
\right).
\]

Changing variables \(j=L-i\), the sum over levels is proportional to:

\[
n^d\sum_{j=1}^{L}\frac{1}{j^p}.
\]

The generalized harmonic sum yields three cases:

| Value of \(p\) | Sum \(\sum_{j=1}^{L}1/j^p\) | Result |
|---|---|---|
| \(0<p<1\) | \(\Theta(L^{1-p})\) | \(\Theta(n^d\log^{1-p}n)\) |
| \(p=1\) | \(\Theta(\log L)\) | \(\Theta(n^d\log\log n)\) |
| \(p>1\) | \(\Theta(1)\) | \(\Theta(n^d)\) |

In the case \(p>1\), the sum of internal levels is bounded by a constant times \(n^d\). The leaf cost is also \(\Theta(n^d)\), so the two components have the same order.

In the case \(p=1\), the sum grows slowly as \(\log L=\Theta(\log\log n)\). This is a different result from \(n^d\log n\), even though the polynomial part is still balanced.

These formulas require interpreting the logarithm at sizes larger than a fixed threshold, such as using \(\log(\max\{2,m\})\), to avoid an undefined expression at the base problem.

## 12. Summary table of balanced forms with logarithms

With \(d=\log_b a\) and non-recursive cost of the form \(n^d\log^k n\), the levels contribute according to a sum of logarithmic powers.

| Node cost form | Typical total time |
|---|---|
| \(\Theta(n^d)\) | \(\Theta(n^d\log n)\) |
| \(\Theta(n^d\log n)\) | \(\Theta(n^d\log^2 n)\) |
| \(\Theta(n^d\log^2 n)\) | \(\Theta(n^d\log^3 n)\) |
| \(\Theta(n^d\log^k n)\), \(k\geq0\) | \(\Theta(n^d\log^{k+1}n)\) |
| \(\Theta(n^d/\log n)\) | \(\Theta(n^d\log\log n)\) |
| \(\Theta(n^d/\log^p n)\), \(p>1\) | \(\Theta(n^d)\) |

The table only applies when the decomposition part is balanced and the assumptions of the recurrence model are satisfied. One should not use the table as a substitute for identifying \(a,b,d\), the leaf cost, and the base condition.

## 13. Distinguishing the balanced case from the other two cases

With \(f(n)=\Theta(n^d)\), let \(d=\log_b a\) and consider:

\[
r=\frac{a}{b^d}.
\]

| Relation | Cost per level going down | Dominant part |
|---|---|---|
| \(a=b^d\) | Constant in order | Sum of all levels |
| \(a>b^d\) | Increasing | Levels near leaves and leaf cost |
| \(a<b^d\) | Decreasing | Root and top levels |

The balanced case gains an extra factor of \(\log n\) because the number of levels grows logarithmically and every level contributes the same order.

If the level cost grows geometrically, the sum is dominated by the end of the geometric progression. If it decreases geometrically, the sum is dominated by the root end. One should not apply the balanced-case result to those two cases.

## 14. When does the balanced formula not apply directly?

The standard formula assumes a uniform recurrence of the form:

\[
T(n)=aT(n/b)+f(n),
\]

where \(a,b\) are constants, the subproblems have comparable sizes, and the base condition is defined.

Careful analysis is required when encountering the following situations:

- The number of subproblems varies with input size.
- The subproblems have significantly different sizes.
- The extra term is not \(n^d\) or the logarithmic forms stated above.
- The base cost is not constant.
- There are recursive branches that only appear in certain input cases.
- The number of levels is no longer \(\Theta(\log n)\).
- The costs at nodes on the same level are not uniform.

For example:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

is not a uniform tree with \(a\) subproblems of the same size \(n/b\). It can be analyzed using an uneven tree, but one must sum the actual sizes and costs at each node. One cannot set \(a=2\), \(b=2\) and apply the balance condition as if both children had size \(n/2\).

## 15. Upper and lower bounds in the balanced argument

To conclude \(\Theta(n^d\log n)\), both an upper bound and a lower bound are needed.

**Upper bound:** if each level has cost at most \(O(n^d)\) and there are \(O(\log n)\) levels, the total internal cost does not exceed:

\[
O(n^d\log n).
\]

If the leaf cost is \(O(n^d)\), the total is still \(O(n^d\log n)\).

**Lower bound:** if there are \(\Omega(\log n)\) levels where each level has cost at least \(\Omega(n^d)\), the total internal cost is at least:

\[
\Omega(n^d\log n).
\]

Combining both sides:

\[
T(n)=\Theta(n^d\log n).
\]

Showing only that each level has an upper bound \(O(n^d)\) is not enough to conclude \(\Theta\). To obtain Theta notation, one must ensure that the levels actually contribute at least an amount of the same order and that the number of levels is sufficiently large.

## 16. Procedure for solving a balanced recurrence

When encountering a recurrence suspected to belong to the balanced case, follow these steps:

1. **Write out the recurrence clearly:** identify \(a\), \(b\), \(f(n)\), and the base condition.
2. **Compute the critical exponent:** \(d=\log_b a\).
3. **Compare the node cost:** check whether \(f(n)\) has the same order as \(n^d\) or has an extra logarithmic factor.
4. **Compute the cost of one level:** use \(C_i=a^i f(n/b^i)\).
5. **Check balance:** for \(f(n)=\Theta(n^d)\), verify \(a/b^d=1\).
6. **Compute the height:** determine the number of levels before hitting the base condition.
7. **Sum the level costs:** if equal, multiply by the number of levels; if logarithmic factors exist, compute the corresponding sum.
8. **Compute the leaf cost:** determine the number of leaves and the cost per leaf.
9. **Combine the components:** take the largest order of the sum of non-negative parts.
10. **State assumptions:** clearly note subproblem sizes, rounding, base case, and applicability conditions.

## 17. Common mistakes

- **Looking only at the number of subproblems.** One must multiply the number of nodes by the cost of each node.
- **Confusing \(d\) with an arbitrary exponent.** \(d=\log_b a\) is determined from the decomposition structure.
- **Assuming \(a=b^d\) is enough for all levels to be equal for any \(f(n)\).** This holds directly only when the node cost has the form \(\Theta(n^d)\); logarithmic factors change the cost across levels.
- **Forgetting the number of levels.** The cost of one level is multiplied by \(\Theta(\log n)\) when there are many equal levels.
- **Forgetting the leaf cost.** One must check the number of leaves and the base cost.
- **Confusing the total \(\Theta(n^d\log n)\) with \(\Theta(n^d)\).** The bound of a single level is not the bound of the entire tree.
- **Applying the formula to an uneven tree.** One must sum the cost at individual nodes when child sizes differ.
- **Using logarithmic formulas without handling the base domain.** For negative powers of logarithms, one must avoid evaluating the log at size 1.
- **Concluding Theta from an upper bound alone.** A lower bound argument is also needed.
- **Ignoring the base condition.** The number of leaves and the cost per leaf can affect the result if they do not follow standard assumptions.

## 18. Self-Check

### Question 1

For the recurrence \(T(n)=2T(n/2)+n\), why is the cost of each level equal to \(\Theta(n)\)?

**Answer:** Level \(i\) has \(2^i\) nodes, and each node performs \(\Theta(n/2^i)\) work. Multiplying the two quantities gives \(\Theta(n)\).

### Question 2

For the recurrence \(T(n)=4T(n/2)+n^2\), what is the critical exponent \(d\) and what is the result?

**Answer:** \(d=\log_2 4=2\). Since \(f(n)=\Theta(n^2)\), the recurrence is balanced and \(T(n)=\Theta(n^2\log n)\).

### Question 3

If \(f(n)=\Theta(n^d\log n)\) and \(d=\log_b a\), what is the extended result?

**Answer:** The total cost of the levels is \(\Theta(n^d\log^2 n)\), because the levels contribute according to the sum of logarithmic powers from 1 to \(\log n\).

### Question 4

Why can \(T(n)=2T(n/2)+n/\log n\) have the result \(\Theta(n\log\log n)\)?

**Answer:** The polynomial part is balanced with \(d=1\). The level cost is proportional to \(n/j\), where \(j\) is the level distance to the leaves. The harmonic sum \(\sum 1/j\) grows as \(\log\log n\); the leaf cost is \(\Theta(n)\), which is smaller than that sum.

### Question 5

Is the condition \(a=b^d\) enough to apply the balanced result to a recurrence with two subproblems of sizes \(n/3\) and \(2n/3\)?

**Answer:** No. The two subproblems do not have the same size \(n/b\), so the level cost formula \(a^i f(n/b^i)\) does not apply directly. An uneven tree analysis is required.

## Conclusion

The balanced case occurs when the number of subproblems grows just enough to offset the decrease in cost at each node. For a uniform recurrence with \(f(n)=\Theta(n^d)\), the condition \(a=b^d\), equivalently \(d=\log_b a\), makes the total cost of each level have order \(\Theta(n^d)\). The tree has \(\Theta(\log n)\) levels, so the total time is \(\Theta(n^d\log n)\), after separately checking the leaf cost. When the node cost has additional logarithmic powers, one must sum the level costs to obtain extended forms such as \(n^d\log^{k+1}n\) or \(n^d\log\log n\). Always correctly identify the recurrence structure, level costs, and base condition before applying the Master formula.
