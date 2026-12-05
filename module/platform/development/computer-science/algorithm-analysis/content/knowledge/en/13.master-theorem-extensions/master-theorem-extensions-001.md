# Form T(n) = aT(n/b) + f(n) and assumptions of the Master Theorem

The Master Theorem is a fast tool for solving many recurrence relations of divide-and-conquer algorithms. When a problem of size \(n\) is divided into \(a\) subproblems, each of size approximately \(n/b\), and the remaining work is \(f(n)\), we often have the form:

\[
T(n)=aT(n/b)+f(n).
\]

However, not every recurrence that resembles the formula above satisfies the theorem's conditions. The parameters \(a,b\) must be fixed, the subproblem sizes must decrease by the same ratio, the cost \(f(n)\) must be comparable to a benchmark function, and in the top-heavy case a regularity condition is also needed. If these assumptions are ignored, applying the theorem can lead to wrong conclusions.

This lesson explains the meaning of each component of the recurrence, identifies the assumptions of the classical Master version, presents the three cases using a recursion tree, and shows how to verify before applying it. The examples also show recurrences for which the theorem is inconclusive and how to proceed using recursion-tree analysis.

## 1. Learning objectives

After this lesson, you can:

- Explain the meaning of \(a\), \(b\), \(f(n)\), and the base condition in a divide-and-conquer recurrence.
- State the necessary assumptions of the classical Master Theorem.
- Compute the critical exponent \(d=\log_b a\).
- Distinguish the three cases according to the relationship between \(f(n)\) and \(n^d\).
- Check the regularity condition in the case where \(f(n)\) is larger than the critical polynomial.
- Use a recursion tree to understand why each case yields its corresponding result.
- Recognize recurrences that are not in Master form or fall outside all three cases.
- Handle floors, ceilings, and base conditions in a controlled manner.
- Present the conclusion together with the assumptions and the resource quantity being analyzed.

## 2. Reading the recurrence structure

Consider the relation:

\[
T(n)=aT(n/b)+f(n).
\]

Each component has its own meaning:

| Component | Meaning | What to check |
|---|---|---|
| \(T(n)\) | Cost of the algorithm on an input of size \(n\) | Is it measuring time, number of operations, or another resource? |
| \(a\) | Number of subproblems called at each node | Is it a positive integer constant? |
| \(n/b\) | Size of each subproblem | Is the reduction ratio the same across all branches? |
| \(b\) | Size-reduction factor | Is it a constant greater than 1? |
| \(f(n)\) | Non-recursive work in one call | Is it non-negative and asymptotically comparable? |

For example, the merge sort algorithm divides the array into two halves, recursively sorts each half, and then merges the two sorted halves. We model this as:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Here:

- There are two recursive calls, so \(a=2\).
- Each call processes half of the data, so \(b=2\).
- Merging two halves takes linear time, so \(f(n)=\Theta(n)\).

### 2.1. Meaning of \(f(n)\)

\(f(n)\) is the total cost at one node, excluding the cost of child recursive calls. It may include:

- Splitting the data into parts.
- Copying or distributing data.
- Combining the results of the subproblems.
- Initializing auxiliary structures.
- Other operations performed directly at the current call.

Do not double-count costs. If a merge operation is included in \(f(n)\), do not add that merge operation again to the cost of each subproblem.

### 2.2. Base condition

The recurrence only describes sufficiently large inputs. When the size is smaller than a fixed threshold \(n_0\), the algorithm stops recursing and solves directly.

In the classical version, we usually assume:

\[
T(n)=\Theta(1)
\qquad\text{when }n\le n_0.
\]

The threshold \(n_0\) is a constant independent of \(n\). A constant base cost lets the number of leaves of the recursion tree reflect the total cost at the final level.

If the algorithm has a different base cost, that cost must be included in the analysis instead of automatically assuming it is constant.

## 3. Assumptions of the classical Master Theorem

A standard form of the theorem considers:

\[
T(n)=aT(n/b)+f(n)
\]

with the following conditions.

### 3.1. The branching factor \(a\) is constant

\[
a\in\mathbb Z,\qquad a\ge1.
\]

Each call creates the same number of subproblems. \(a\) does not grow with \(n\).

If the number of branches is \(a(n)\), for instance each call creates \(n\) subproblems, the recurrence is no longer in this classical form. One must analyze the number of nodes in the tree directly or use a more suitable tool.

### 3.2. The reduction factor \(b\) is a constant greater than 1

\[
b>1.
\]

Each subproblem has size close to \(n/b\), so the size decreases geometrically across levels. If \(b=1\), the size does not decrease and the recursion may not terminate. If \(b\) varies with \(n\), the depth and sizes of the levels need separate analysis.

### 3.3. The subproblems have the same asymptotic size

The basic version assumes there are \(a\) subproblems, each of size \(n/b\).

In real code, the sizes may be:

\[
\left\lfloor\frac nb\right\rfloor
\quad\text{or}\quad
\left\lceil\frac nb\right\rceil.
\]

Rounding usually does not change the asymptotic order when the branching factor and reduction ratio remain fixed, the base condition is reasonable, and the cost varies smoothly with size. However, one must check the actual sizes to ensure every call reaches the base case.

If the branches have different reduction ratios, for example one branch of size \(n/2\) and another of size \(n/3\), the classical Master formula cannot be applied directly with a single \(b\).

### 3.4. The cost \(f(n)\) is asymptotically non-negative

Since \(f(n)\) represents an execution cost, we usually require \(f(n)\) to be non-negative from a sufficiently large threshold onward. The cases of the theorem compare the growth rate of \(f(n)\) against a benchmark function.

If \(f(n)\) oscillates strongly or has an inappropriate sign, the usual comparison conditions cannot be used without reproving them.

### 3.5. Base conditions have bounded cost

Calls terminate at sizes not exceeding a constant threshold, and each leaf has cost \(\Theta(1)\). This allows us to compute the number of leaves and the total cost at the final level.

### 3.6. Regularity condition in the third case

When \(f(n)\) is larger than \(n^{\log_b a}\) by a polynomial factor, that condition alone is not enough for the third case. An additional regularity condition is required:

\[
a f(n/b)\le c f(n)
\]

for some constant \(c<1\), from a sufficiently large threshold onward.

This condition ensures that the total cost at lower levels decreases geometrically as we go deeper into the tree. Section 7 explains this in detail.

## 4. The critical exponent \(d=\log_b a\)

Let:

\[
d=\log_b a.
\]

This is the critical exponent of the recurrence. It determines the scale of the total number of subproblems at the leaf level.

Assume for simplicity that \(n\) is a power of \(b\). After \(k\) levels:

- The number of nodes at level \(k\) is \(a^k\).
- The size of each node is \(n/b^k\).

The tree stops when:

\[
\frac{n}{b^h}=1.
\]

Hence the depth is:

\[
h=\log_b n.
\]

The number of leaves is:

\[
a^h=a^{\log_b n}.
\]

Using the change-of-base identity:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Therefore, if each leaf has constant cost, the total cost at the leaves is:

\[
\Theta(n^d).
\]

This is why \(n^d\) is the benchmark function to compare against \(f(n)\).

### 4.1. Understanding through the recursion tree

At each level, the number of subproblems increases by a factor of \(a\), while the size of each subproblem decreases by a factor of \(b\).

~~~text
Mức 0:              1 nút, kích thước n
                    |
Mức 1:              a nút, kích thước n/b
                    |
Mức 2:              a^2 nút, kích thước n/b^2
                    |
                    ...
                    |
Mức h:              a^h nút, kích thước 1
                    h = log_b(n)
~~~

The number of nodes grows as \(a^k\), while the cost at each node decreases with the subproblem size. One must multiply these two factors to obtain the total work at a level.

### 4.2. Cost at level \(k\)

At level \(k\), each node has non-recursive cost:

\[
f\left(\frac{n}{b^k}\right).
\]

There are \(a^k\) nodes, so the total cost of that level is:

\[
W_k=a^k f\left(\frac{n}{b^k}\right).
\]

The total time consists of the cost at all internal nodes in the tree plus the cost of the leaves:

\[
T(n)=
\sum_{k=0}^{h-1}
a^k f\left(\frac{n}{b^k}\right)
+\Theta(n^d).
\]

The three cases of the Master Theorem are precisely the three ways of comparing the terms \(W_k\) with one another and with the leaf cost.

## 5. Case 1: Non-recursive work is smaller than the benchmark function

Condition:

\[
f(n)=O(n^{d-\varepsilon})
\]

for some constant \(\varepsilon>0\).

Conclusion:

\[
\boxed{T(n)=\Theta(n^d)}.
\]

### 5.1. Intuition from the recursion tree

If \(f(n)\) is smaller than \(n^d\) by a polynomial factor, the work at internal nodes is not large enough to exceed the total cost at the leaves.

At level \(k\):

\[
W_k
=
a^k O\left(
\left(\frac{n}{b^k}\right)^{d-\varepsilon}
\right).
\]

Since \(a=b^d\), we have:

\[
W_k
=
O\left(
n^{d-\varepsilon}
\left(\frac{a}{b^{d-\varepsilon}}\right)^k
\right).
\]

Moreover:

\[
\frac{a}{b^{d-\varepsilon}}
=
\frac{b^d}{b^{d-\varepsilon}}
=b^\varepsilon>1.
\]

Therefore the level costs grow as we go down the tree, yet the sum is still bounded by a constant times the leaf cost \(\Theta(n^d)\). The leaf cost also provides the lower bound.

### 5.2. Example

Consider:

\[
T(n)=4T(n/2)+n.
\]

We have:

\[
a=4,\qquad b=2.
\]

Critical exponent:

\[
d=\log_2 4=2.
\]

Therefore:

\[
n^d=n^2.
\]

The non-recursive cost is:

\[
f(n)=n.
\]

We have:

\[
n=O(n^{2-1}),
\]

so we choose \(\varepsilon=1\). Case 1 applies:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

### 5.3. Another example

Consider:

\[
T(n)=8T(n/2)+n^2.
\]

We have:

\[
d=\log_2 8=3.
\]

Since:

\[
n^2=O(n^{3-1}),
\]

Case 1 applies with \(\varepsilon=1\). Conclusion:

\[
T(n)=\Theta(n^3).
\]

## 6. Case 2: Non-recursive work has the same order as the benchmark function

Classical condition:

\[
f(n)=\Theta(n^d\log^k n)
\]

for some constant \(k\ge0\).

Conclusion:

\[
\boxed{
T(n)=\Theta(n^d\log^{k+1}n)
}.
\]

### 6.1. Intuition from the recursion tree

At level \(i\), the cost is:

\[
W_i
=
a^i
\Theta\left(
\left(\frac{n}{b^i}\right)^d
\log^k\left(\frac{n}{b^i}\right)
\right).
\]

Since \(a=b^d\), the power part cancels:

\[
\frac{a^i}{b^{di}}=1.
\]

Therefore:

\[
W_i
=
\Theta\left(
n^d(\log n-i\log b)^k
\right).
\]

Each level has cost on the order of \(n^d\) multiplied by a decreasing power of log. There are \(\Theta(\log n)\) levels. Summing over the levels adds one extra log factor:

\[
T(n)
=
\Theta(n^d\log^{k+1}n).
\]

### 6.2. Example: merge sort

Consider:

\[
T(n)=2T(n/2)+n.
\]

We have:

\[
d=\log_2 2=1.
\]

Since \(f(n)=n=\Theta(n^1\log^0 n)\), we have \(k=0\), which falls under Case 2.

Conclusion:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

### 6.3. Example: adding a log factor

Consider:

\[
T(n)=2T(n/2)+n\log n.
\]

We still have \(d=1\), but:

\[
f(n)=\Theta(n\log^1 n).
\]

We choose \(k=1\). Therefore:

\[
\boxed{T(n)=\Theta(n\log^2 n)}.
\]

### 6.4. Example: a single recursive branch

Consider:

\[
T(n)=T(n/2)+1.
\]

We have \(a=1\), \(b=2\), so:

\[
d=\log_2 1=0.
\]

Since \(f(n)=\Theta(1)=\Theta(n^0\log^0 n)\), Case 2 applies with \(k=0\):

\[
\boxed{T(n)=\Theta(\log n)}.
\]

This is the number of levels of a chain of calls that halves at each step, with constant work per level.

## 7. Case 3: Non-recursive work is larger than the benchmark function

First condition:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

for some constant \(\varepsilon>0\).

In addition, the regularity condition must hold: there exists \(c<1\) such that:

\[
a f(n/b)\le c f(n)
\]

for all sufficiently large \(n\).

When both conditions hold, the conclusion is:

\[
\boxed{T(n)=\Theta(f(n))}.
\]

### 7.1. Why is the regularity condition needed?

If \(f(n)\) is larger than the benchmark function by a polynomial factor, we expect the work at the root to dominate. However, comparing \(f(n)\) with \(n^d\) alone does not guarantee that the total work at deeper levels does not accumulate to a large amount.

The condition:

\[
a f(n/b)\le c f(n),\qquad c<1
\]

states that the total cost at the next level does not exceed a fixed fraction of the current level's cost.

Applying it repeatedly:

\[
a^2f(n/b^2)\le c^2f(n),
\]

and in general:

\[
a^k f(n/b^k)\le c^k f(n).
\]

Since \(0<c<1\), the total cost of internal nodes is bounded by a geometric series:

\[
f(n)(1+c+c^2+\cdots)=O(f(n)).
\]

The leaf cost is \(\Theta(n^d)\), and the condition \(f(n)=\Omega(n^{d+\varepsilon})\) ensures it does not exceed \(O(f(n))\). The cost at the root is already \(f(n)\), so the total also has a lower bound of \(\Omega(f(n))\). Combining both sides:

\[
T(n)=\Theta(f(n)).
\]

### 7.2. Example: quadratic work

Consider:

\[
T(n)=2T(n/2)+n^2.
\]

We have:

\[
d=\log_2 2=1.
\]

And:

\[
f(n)=n^2=\Omega(n^{1+1}).
\]

Regularity condition:

\[
2f(n/2)
=
2\left(\frac n2\right)^2
=
\frac{n^2}{2}
\le\frac12 f(n).
\]

Choose \(c=1/2<1\). Case 3 applies:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

### 7.3. Example: three subproblems

Consider:

\[
T(n)=3T(n/2)+n^2.
\]

We have:

\[
d=\log_2 3\approx1.585.
\]

Choosing \(\varepsilon=2-\log_2 3>0\), we have:

\[
f(n)=n^2=\Omega(n^{d+\varepsilon}).
\]

Check the regularity condition:

\[
3f(n/2)
=
3\frac{n^2}{4}
=
\frac34n^2.
\]

Choose \(c=3/4\). Therefore:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

## 8. Summary table of the three cases

Let:

\[
d=\log_b a.
\]

| Case | Condition on \(f(n)\) | Additional condition | Result |
|---|---|---|---|
| 1 | \(O(n^{d-\varepsilon})\) | \(\varepsilon>0\) | \(\Theta(n^d)\) |
| 2 | \(\Theta(n^d\log^k n)\) | \(k\ge0\) fixed | \(\Theta(n^d\log^{k+1}n)\) |
| 3 | \(\Omega(n^{d+\varepsilon})\) | \(a f(n/b)\le c f(n)\), \(c<1\) | \(\Theta(f(n))\) |

The three cases are based on whether \(f(n)\) is smaller than, of the same order as, or larger than the benchmark function \(n^d\).

Do not pick a case simply by looking at the exponent while ignoring the remaining conditions. In particular, Case 3 requires checking the regularity condition.

## 9. Step-by-step procedure for applying the theorem

When encountering a recurrence, follow this sequence:

1. **Put the recurrence into standard form.** Identify the number of subproblems, the size of each subproblem, and the non-recursive cost.
2. **Check the assumptions.** Are \(a\) and \(b\) constants? Are there exactly \(a\) branches of the same asymptotic size \(n/b\)?
3. **Check the base condition.** Do calls stop at a constant size?
4. **Compute the critical exponent.** Compute \(d=\log_b a\).
5. **Compare \(f(n)\) with \(n^d\).** Find an \(\varepsilon>0\) if needed.
6. **Choose the appropriate case.** Verify all conditions of that case.
7. **Check the regularity condition if using Case 3.**
8. **Write the conclusion.** State the result and the assumptions used clearly.
9. **If no case fits, stop applying Master.** Switch to a recursion tree, expansion, induction, or a more general theorem.

### 9.1. Quick check examples

Given:

\[
T(n)=9T(n/3)+n^2.
\]

We have:

\[
d=\log_3 9=2.
\]

Since \(f(n)=\Theta(n^2)\), Case 2 applies with \(k=0\). Result:

\[
T(n)=\Theta(n^2\log n).
\]

Given:

\[
T(n)=9T(n/3)+n^3.
\]

We still have \(d=2\), but \(f(n)=n^3\) is larger than the critical polynomial. Check:

\[
9f(n/3)
=9\frac{n^3}{27}
=\frac13n^3.
\]

The regularity condition holds with \(c=1/3\), so:

\[
T(n)=\Theta(n^3).
\]

The two recurrences differ only in \(f(n)\), yet the results differ because the cost at each node changes relative to the total number of leaves.

## 10. When the Master Theorem is inconclusive

The classical Master Theorem has three cases, but not every \(f(n)\) belongs to one of those three classes.

### 10.1. Gap is only an inverse log factor

Consider:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

We have:

\[
d=\log_2 2=1.
\]

However:

\[
f(n)=\frac{n}{\log n}.
\]

This function is not \(O(n^{1-\varepsilon})\) for any fixed \(\varepsilon>0\), because \(n^\varepsilon/\log n\) grows unboundedly.

It is also not \(\Theta(n\log^k n)\) with \(k\ge0\), nor is it larger than \(n^{1+\varepsilon}\). Thus none of the three classical cases apply.

We can solve it using a recursion tree. Assume \(n=2^L\). At level \(i\), there are \(2^i\) nodes, each with cost:

\[
\frac{n/2^i}{\log(n/2^i)}.
\]

Total level cost:

\[
W_i
=
2^i\frac{n/2^i}{\log(n/2^i)}
=
\frac{n}{\log n-i\log2}.
\]

Reindexing from the level near the root to the level near the leaves, the sum has the form:

\[
n\left(
1+\frac12+\frac13+\cdots+\frac1L
\right)
\]

up to a constant factor depending on the logarithm base. Since \(H_L=\Theta(\log L)\), we obtain:

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

This example shows that “Master does not apply” does not mean the recurrence cannot be solved. It only means another method or an extended version is needed.

### 10.2. Unequal subproblem sizes

Consider:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

There are two branches, but their sizes are \(n/2\) and \(n/3\), respectively. There is no common factor \(b\) such that both branches have size \(n/b\).

One cannot set \(a=2\) and choose an arbitrary \(b\) to use the classical Master Theorem. One can analyze it using an unbalanced recursion tree or use the Akra–Bazzi theorem under the appropriate assumptions.

### 10.3. Size decreases by one

Consider:

\[
T(n)=T(n-1)+n.
\]

The subproblem size is \(n-1\), not \(n/b\) with a fixed \(b>1\). Expanding directly:

\[
T(n)=T(1)+2+3+\cdots+n
=\Theta(n^2).
\]

This recurrence is easy to solve, but it is not in classical Master form.

### 10.4. Branching factor depends on size

If:

\[
T(n)=nT(n/2)+f(n),
\]

the branching factor \(a=n\) is not a constant. The recursion tree has node counts growing according to a different rule; direct analysis is required.

## 11. Distinguishing the polynomial condition from the regularity condition

A common mistake is to assume that:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

is already sufficient to conclude \(T(n)=\Theta(f(n))\).

This condition says that the cost at the root is larger than the benchmark function by a polynomial factor. However, to ensure the total work of subsequent levels does not exceed a constant times the root cost, we also need:

\[
a f(n/b)\le c f(n)
\]

with \(c<1\).

### 11.1. Practical way to check

For a function \(f(n)\), compute:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

If one can prove:

\[
R(n)\le c<1
\]

from a sufficiently large threshold onward, the regularity condition is satisfied.

For example, with \(f(n)=n^p\):

\[
R(n)
=
\frac{a(n/b)^p}{n^p}
=
\frac{a}{b^p}.
\]

Therefore the regularity condition holds when:

\[
a<b^p.
\]

This corresponds to \(p>\log_b a=d\), meaning the function \(f(n)=n^p\) is larger than the benchmark function by a polynomial factor.

### 11.2. Not every large function is regular

A function may grow rapidly in some regions and drop relatively sharply in others. In that case, comparing overall growth orders alone may not suffice to control the ratio between two consecutive levels.

If the regularity condition cannot be proved, do not automatically use Case 3. Sum the level costs or use a theorem with more suitable conditions.

## 12. Handling floors, ceilings, and non-power sizes

In the idealized model, one often assumes \(n\) is a power of \(b\) so that the tree has uniform levels. Real code usually handles all positive integers.

For example:

\[
T(n)=2T(\lfloor n/2\rfloor)+\Theta(n).
\]

When \(n\) is odd, the two halves may differ by one unit. However, both sizes are still \(\Theta(n)\), and after a logarithmic number of levels, they reach the base threshold.

For balanced splits, smooth costs, and satisfied theorem conditions, rounding usually does not change the asymptotic result. Even so, one should check:

- The size of each branch is strictly smaller than \(n\).
- The number of branches does not vary with \(n\).
- The depth remains \(\Theta(\log n)\).
- The cost \(f(n)\) and its rounded versions have the same order.
- The base cases cover all small sizes.

Rounding must not be ignored if a branch could retain the same size or if the split becomes unbalanced.

## 13. The Master Theorem analyzes only the quantity in the recurrence

If \(T(n)\) is running time, the theorem's result is a time bound. It does not automatically tell us:

- Peak auxiliary memory.
- Recursion stack depth.
- Total bytes allocated.
- Number of I/O reads/writes.
- Completion time on multiple processors.

For example, for:

\[
T(n)=2T(n/2)+\Theta(n),
\]

the time is \(\Theta(n\log n)\). However, the recursion depth is \(\Theta(\log n)\). If each level only keeps a linear amount of data or reuses buffers, memory can differ significantly from time.

To analyze memory, one must set up a separate recurrence or data-liveness model. To analyze I/O, one needs a block-size and internal-memory model. To analyze parallelism, one must separate total work and critical-path length.

## 14. Comprehensive examples

### Example 1: \(T(n)=2T(n/2)+n\)

\[
d=\log_2 2=1.
\]

\(f(n)=\Theta(n^1)\), Case 2 with \(k=0\):

\[
T(n)=\Theta(n\log n).
\]

### Example 2: \(T(n)=4T(n/2)+n\)

\[
d=\log_2 4=2.
\]

\(f(n)=O(n^{2-1})\), Case 1:

\[
T(n)=\Theta(n^2).
\]

### Example 3: \(T(n)=2T(n/2)+n^2\)

\[
d=1,\qquad f(n)=\Omega(n^{1+1}).
\]

The regularity condition holds because:

\[
2f(n/2)=\frac12f(n).
\]

Therefore:

\[
T(n)=\Theta(n^2).
\]

### Example 4: \(T(n)=3T(n/2)+n^2\)

\[
d=\log_2 3<2.
\]

\(f(n)\) is larger than \(n^d\) by a polynomial factor. The regularity condition has ratio \(3/4\), so:

\[
T(n)=\Theta(n^2).
\]

### Example 5: \(T(n)=T(n/2)+1\)

\[
d=\log_2 1=0.
\]

\(f(n)=\Theta(1)\), Case 2:

\[
T(n)=\Theta(\log n).
\]

## 15. Verification checklist before concluding

A solution applying the Master Theorem should present all of the following steps:

1. Write down the recurrence and the base condition.
2. Confirm that \(a\) is a positive integer constant.
3. Confirm that \(b>1\) is a constant.
4. Check that the subproblems have the same size \(n/b\), or that differences from rounding do not affect the order.
5. Clearly identify \(f(n)\) as the non-recursive cost.
6. Compute \(d=\log_b a\).
7. Compare \(f(n)\) with \(n^d\).
8. If \(f(n)\) is smaller by a polynomial factor, apply Case 1.
9. If \(f(n)\) has the same order \(n^d\log^k n\), with \(k\ge0\), apply Case 2.
10. If \(f(n)\) is larger by a polynomial factor, check the regularity condition before applying Case 3.
11. If no case matches, use a recursion tree, expansion, or an extended theorem.
12. Explicitly state whether the conclusion applies to time, memory, or whichever resource is being modeled.

## 16. Common mistakes

- **Looking only at the surface form of the recurrence.** Having \(aT(n/b)\) in the expression is not enough; the assumptions must be checked.
- **Treating \(a,b\) as constants even when they depend on \(n\).** In that case, the classical Master formula does not apply directly.
- **Merging branches of different sizes.** \(T(n/2)+T(n/3)\) is not \(2T(n/b)\) with a common \(b\).
- **Computing the critical exponent wrongly.** One must use \(d=\log_b a\), not \(\log_a b\).
- **Confusing \(f(n)\) with the total work of the whole tree.** \(f(n)\) is only the non-recursive cost at a single node.
- **Forgetting the base condition.** The tree must stop at a fixed threshold and the leaf cost must be accounted for.
- **Applying Case 3 without checking regularity.** Being polynomially larger alone is not enough.
- **Assuming every function belongs to one of the three cases.** There are functions lying in the gaps between the case conditions, such as \(n/\log n\).
- **Ignoring floors and ceilings.** One must ensure actual sizes decrease and base cases cover small inputs.
- **Using a time result to conclude memory.** The two resources require separate models.
- **Drawing too strong a conclusion from an unstated assumption.** If subproblem sizes are only close to \(n/b\) in certain regimes, state the condition explicitly.

## 17. Self-check exercises

### Exercise 1: Compute the critical exponent

Given:

\[
T(n)=9T(n/3)+n.
\]

Compute \(d\) and determine the Master case.

**Solution.**

\[
d=\log_3 9=2.
\]

Since \(f(n)=n=O(n^{2-1})\), Case 1 applies:

\[
T(n)=\Theta(n^2).
\]

### Exercise 2: Merge sort recurrence

Given:

\[
T(n)=2T(n/2)+n.
\]

Determine \(a,b,d,k\) and the result.

**Solution.** \(a=2\), \(b=2\), \(d=1\). We have \(f(n)=\Theta(n^1\log^0 n)\), so \(k=0\), which belongs to Case 2:

\[
T(n)=\Theta(n\log n).
\]

### Exercise 3: Check regularity

Given:

\[
T(n)=3T(n/2)+n^2.
\]

Prove the regularity condition.

**Solution.** We have:

\[
3f(n/2)
=3(n/2)^2
=\frac34n^2
=\frac34f(n).
\]

Choose \(c=3/4<1\). Since \(d=\log_2 3<2\), \(f(n)\) is larger than the benchmark function by a polynomial factor. Case 3 applies:

\[
T(n)=\Theta(n^2).
\]

### Exercise 4: Recognize a non-standard recurrence

Can the classical Master Theorem be applied directly to:

\[
T(n)=T(n/2)+T(n/3)+n
\]

?

**Solution.** No. The two subproblems have different reduction ratios, namely \(1/2\) and \(1/3\). There is no single common factor \(b\) for both branches. A recursion tree or a more general theorem can be used.

### Exercise 5: Function between cases

Given:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

Why do the three classical cases not apply?

**Solution.** \(d=1\). The function \(n/\log n\) is not smaller than \(n\) by a fixed polynomial factor, is not \(\Theta(n\log^k n)\) with \(k\ge0\), and is not larger than \(n\) by a polynomial factor. Therefore it matches none of the cases. A recursion tree must be used; the result is \(\Theta(n\log\log n)\) in the standard halving model.

### Exercise 6: Distinguish time and depth

For:

\[
T(n)=2T(n/2)+n,
\]

what are the recursion depth and running time, respectively?

**Solution.** The depth is \(\Theta(\log n)\), because the size halves at each level. The total time is \(\Theta(n\log n)\), because the total work at each level is \(\Theta(n)\) and there are \(\Theta(\log n)\) levels.

### Exercise 7: Check the base assumption

If calls stop when \(n\le16\), instead of only when \(n=1\), does that change the asymptotic order?

**Solution.** No, provided 16 is a constant independent of \(n\), the cost of processing every base input is bounded by a constant, and calls continue to shrink by a factor \(b>1\). The number of levels remains \(\Theta(\log n)\), and the number of leaves remains of the same order \(n^d\).

## 18. Conclusion

The Master Theorem solves divide-and-conquer recurrences of the form \(T(n)=aT(n/b)+f(n)\) when the branching factor and reduction factor are constants, the subproblems have the same asymptotic size, the base cost is controlled, and \(f(n)\) satisfies one of three sets of conditions. The critical exponent \(d=\log_b a\) determines the scale of work at the leaves and serves as the benchmark for comparing the cost at internal nodes.

If \(f(n)\) is smaller than \(n^d\) by a polynomial factor, the leaves dominate and the time is \(\Theta(n^d)\). If \(f(n)\) is of the same order \(n^d\log^k n\), every level contributes comparably and the sum produces an extra log factor. If \(f(n)\) is larger by a polynomial factor, the regularity condition must be checked to conclude that the root cost dominates.

When a recurrence has unequal subproblem sizes, a varying branching factor, or an \(f(n)\) lying between the cases, one should not force the formula onto the theorem. Switch to a recursion tree, expansion, or a more general tool. A sound conclusion always clearly states the assumptions, base conditions, and resource being analyzed.