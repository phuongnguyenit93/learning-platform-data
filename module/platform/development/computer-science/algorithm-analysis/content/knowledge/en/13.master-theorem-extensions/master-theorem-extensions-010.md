# Why the Master Theorem does not apply directly to T(n-1) or unequal splits

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input size.

This lesson belongs to the **Master Theorem and Extensions** chapter. The Master Theorem is a powerful tool for solving many divide-and-conquer recurrences, but it has a specific structural form: each call creates a fixed number of subproblems of nearly equal size, typically n/b with b greater than 1. When subproblem size is n−1, or when branches have different sizes, we cannot mechanically plug them into the Master formula.

The key is to recognize how size decreases across each call. If sizes shrink by a fixed ratio, a general theorem such as Akra–Bazzi can be used under appropriate conditions. If size decreases by one unit at a time or depends heavily on the data, recursion trees, recurrence expansion, substitution, and upper/lower bounds are usually better choices.

## 1. Standard form and assumptions of the Master Theorem

The standard recurrence form is usually written as:

\[
T(n)=aT(n/b)+f(n)
\]

where:

- a is the number of subcalls, a positive integer constant.
- b is the shrinking factor, a constant greater than 1.
- Each subproblem has size approximately n/b.
- f(n) is the cost at the current call, excluding the cost of the subcalls.
- There is a base condition at sufficiently small sizes.

The Master Theorem compares f(n) with:

\[
n^{\log_b a}
\]

This quantity represents the total work at the leaves of the recursion tree in the equal-split case.

The three familiar cases:

1. If \(f(n)=O(n^{\log_b a-\varepsilon})\) for some \(\varepsilon>0\), then:
   \[
   T(n)=\Theta(n^{\log_b a})
   \]

2. If \(f(n)=\Theta(n^{\log_b a}\log^k n)\) for \(k\geq 0\), then:
   \[
   T(n)=\Theta(n^{\log_b a}\log^{k+1}n)
   \]

3. If \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) for some \(\varepsilon>0\), and an appropriate regularity condition holds, such as \(a f(n/b)\leq c f(n)\) for a constant \(c<1\) when n is sufficiently large, then:
   \[
   T(n)=\Theta(f(n))
   \]

Standard versions may allow floors or ceilings in subproblem sizes, under appropriate technical conditions. However, they do not cover every recurrence with recursive calls.

### 1.1. Meaning of proportional splitting

When a problem of size n creates a subproblems of size n/b, after one level, each subproblem shrinks by the same ratio again. After j levels, the size of each node is approximately:

\[
\frac{n}{b^j}
\]

The tree depth is about:

\[
\log_b n
\]

This is the geometric structure that makes the Master Theorem work. If each step only reduces the size from n to n−1, the depth is no longer logarithmic and can be linear in n.

### 1.2. Why separate local cost from recursive cost?

In a recurrence, f(n) must include all work at the current call outside the subcalls: partitioning, copying, allocation, and combining data. If copying subproblem data is omitted, one may write the wrong recurrence and then apply the theorem correctly to a model that does not reflect the program.

The Master Theorem does not determine the recurrence for us. We must model the algorithm correctly first.

## 2. Why does T(n−1) not have the form n/b?

Consider the recurrence:

\[
T(n)=T(n-1)+1,\qquad T(1)=\Theta(1)
\]

Each call creates only one subcall of size n−1. To write this in the standard form \(T(n)=aT(n/b)+f(n)\), we would need:

\[
\frac{n}{b}=n-1
\]

which gives:

\[
b=\frac{n}{n-1}
\]

This value depends on n and approaches 1 as n grows. It is not a constant b greater than 1. Therefore, the recurrence does not satisfy the standard form of the Master Theorem.

Nor can we set b = 1, because the theorem requires b > 1 so that problem size shrinks by a genuine ratio at each level.

### 2.1. Solving by direct expansion

We expand the recurrence:

\[
\begin{aligned}
T(n)&=T(n-1)+1\\
&=T(n-2)+2\\
&=T(n-3)+3\\
&\ \vdots\\
&=T(1)+(n-1)
\end{aligned}
\]

Since \(T(1)=\Theta(1)\), we have:

\[
T(n)=\Theta(n)
\]

Here the recursion tree is just a path of length n−1 edges. Each node has one subcall, and each level contributes one unit of cost. There are n levels in total, so the time is linear.

### 2.2. If the cost per call is n

Consider:

\[
T(n)=T(n-1)+n,\qquad T(1)=\Theta(1)
\]

Expanding:

\[
T(n)=T(1)+2+3+\cdots+n
\]

Using the summation formula:

\[
2+3+\cdots+n
=\frac{n(n+1)}2-1
\]

yields:

\[
T(n)=\Theta(n^2)
\]

The two recurrences differ only in local cost, yet neither belongs to the standard Master form. A constant cost per level yields a linear sum; a cost proportional to the current size yields a quadratic sum.

### 2.3. Looking through recursion depth

For T(n−1), size decreases by one unit after each call. Going from n down to 1 requires n−1 steps. Therefore, the recursion depth is \(\Theta(n)\).

Conversely, for T(n/2), size decreases by half after each call and requires about \(\log_2 n\) steps to reach 1.

This is a practical, easy-to-spot indicator:

- Shrinking by a fixed ratio: depth is typically logarithmic.
- Decreasing by a fixed amount: depth is typically linear.
- Shrinking by a data-dependent rule: one must analyze the reduction bound at each step.

## 3. Decrement-by-one recurrence with general cost

Consider the form:

\[
T(n)=T(n-1)+f(n)
\]

with base condition T(1). Repeated expansion gives:

\[
T(n)=T(1)+\sum_{i=2}^{n}f(i)
\]

Thus, the problem becomes analyzing the sum of f(i), not comparing with \(n^{\log_b a}\).

A few examples:

| Recurrence | Sum after expansion | Time order |
|---|---|---|
| \(T(n)=T(n-1)+1\) | \(\Theta(n)\) | \(\Theta(n)\) |
| \(T(n)=T(n-1)+\log n\) | \(\sum_{i=2}^n\log i\) | \(\Theta(n\log n)\) |
| \(T(n)=T(n-1)+n\) | \(\sum_{i=2}^n i\) | \(\Theta(n^2)\) |
| \(T(n)=T(n-1)+n^2\) | \(\sum_{i=2}^n i^2\) | \(\Theta(n^3)\) |

The second example has:

\[
\sum_{i=2}^{n}\log i=\log(n!)
\]

By Stirling's approximation, \(\log(n!)=\Theta(n\log n)\).

The last example uses the sum-of-squares formula:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

### 3.1. Application: processing one element at a time

An algorithm may remove one element after each recursive call:

~~~text
PROCESS-ONE-AT-A-TIME(data, n):
    if n == 0:
        return

    process(data[n - 1])
    PROCESS-ONE-AT-A-TIME(data, n - 1)
~~~

If process takes O(1), the time is \(\Theta(n)\), while stack depth is also \(\Theta(n)\). If each processing step takes \(\Theta(n)\) in the current size, total time can be \(\Theta(n^2)\).

This example shows that time and stack memory need to be analyzed separately. With the same number of calls, depth can be linear and each frame may hold additional data.

## 4. Why do unequal splits not fit the Master Theorem directly?

Consider the recurrence:

\[
T(n)=T(n/3)+T(2n/3)+n
\]

The current call creates two subproblems, but their sizes are unequal. We cannot choose a single pair of constants a, b to represent both n/3 and 2n/3 simultaneously as a calls of the same size n/b.

The standard Master Theorem assumes subproblems have the same size, or small floor/ceiling differences around the same ratio. The two branches n/3 and 2n/3 have fixed distinct ratios, so a more general tool is needed.

### 4.1. Recursion tree analysis

At each node of size m, the two children have sizes m/3 and 2m/3. The sum of the two children's sizes equals m:

\[
\frac m3+\frac{2m}3=m
\]

The cost at a node of size m is m. Therefore, the total cost of a level where all nodes are still being expanded can be bounded by the sum of node sizes at that level, which does not exceed n.

We also need to bound the number of levels:

- The largest branch has size at most 2m/3, so every path terminates after at most \(O(\log n)\) levels.
- Before roughly \(\log_3 n\) levels, even the smallest branch has not yet shrunk down to the base size (ignoring constant rounding errors), so there are \(\Omega(\log n)\) levels still contributing a total cost proportional to n.

Hence each level contributes \(O(n)\), and there are \(O(\log n)\) levels. There are also \(\Omega(\log n)\) levels contributing \(\Omega(n)\). It follows that:

\[
T(n)=\Theta(n\log n)
\]

### 4.2. Solving with the Akra–Bazzi theorem

A general tool for many divide-and-conquer recurrences with unequal subproblem sizes is the Akra–Bazzi theorem.

Typical form:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_ix+h_i(x))+g(x)
\]

where coefficients \(a_i>0\), ratios \(0<b_i<1\) are constants, perturbation functions h_i are suitably bounded, and g satisfies the regularity conditions of the theorem.

We find p satisfying:

\[
\sum_{i=1}^{k}a_i b_i^p=1
\]

When the theorem's assumptions are met, the solution has the form:

\[
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right)
\]

For the recurrence:

\[
T(n)=T(n/3)+T(2n/3)+n
\]

we have \(a_1=a_2=1\), \(b_1=1/3\), \(b_2=2/3\). The equation determining p is:

\[
(1/3)^p+(2/3)^p=1
\]

Choosing p = 1 satisfies:

\[
\frac13+\frac23=1
\]

With \(g(u)=u\), the integral is:

\[
\int_1^n\frac{u}{u^2}\,du
=\int_1^n\frac1u\,du
=\ln n
\]

Therefore:

\[
T(n)=\Theta(n(1+\ln n))
=\Theta(n\log n)
\]

The result matches the recursion tree analysis.

### 4.3. Akra–Bazzi is not a license for every recurrence

The general theorem still has conditions. The ratios b_i must be constants strictly between 0 and 1; the number of branches must be finite; the perturbation functions and local cost must satisfy regularity assumptions.

One cannot directly put an n−1 branch into the form above by choosing \(b_i=1\), because the condition requires \(b_i<1\). Nor can it be applied automatically when partition ratios vary arbitrarily with the data or can approach 0 or 1 without a uniform bound.

If a recurrence does not satisfy Akra–Bazzi's conditions, return to recursion trees, expansion, substitution, or proving bounds by bounding branch sizes.

## 5. Unequal branches with fixed ratios

Not every recurrence with unequal branches is hard to solve. If the branches have fixed ratios and shrink by a factor less than 1, we can analyze them quite systematically.

Example:

\[
T(n)=T(n/4)+T(3n/4)+1
\]

Here p still satisfies:

\[
(1/4)^p+(3/4)^p=1
\]

p = 1 is a solution since \(1/4+3/4=1\). With constant local cost \(g(n)=1\), the Akra–Bazzi formula gives:

\[
T(n)=\Theta(n)
\]

This matches intuition: the tree has a total number of leaves proportional to n when parts are split in fixed ratios and each node costs only a constant.

If we replace the local cost with n:

\[
T(n)=T(n/4)+T(3n/4)+n
\]

then p is still 1, but the integral becomes \(\ln n\), so:

\[
T(n)=\Theta(n\log n)
\]

With the same branching structure, changing the cost at each node can change the time complexity order.

## 6. Data-dependent partitioning: same general recurrence, different results

A common situation in algorithms is splitting a sequence around a pivot. Let k be the number of elements falling into the left branch. The recurrence can be written:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

The size k depends on the data and the pivot selection method. Without a guarantee on k, one cannot assume the two branches have fixed ratios.

### 6.1. Balanced partitioning

If each partition produces two branches of size close to n/2:

\[
T(n)=2T(n/2)+\Theta(n)
\]

The Master Theorem applies and gives:

\[
T(n)=\Theta(n\log n)
\]

### 6.2. Skewed partitioning

If one branch has only one element while the other has nearly n elements:

\[
T(n)=T(n-1)+\Theta(n)
\]

Expanding the total cost:

\[
n+(n-1)+\cdots+1=\Theta(n^2)
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

### 6.3. Need to state the type of guarantee

For quicksort, the result can be analyzed in terms of:

- Worst case: repeatedly skewed partitions, \(\Theta(n^2)\) time.
- Best case: balanced partitions, \(\Theta(n\log n)\) time.
- Expected: depends on the pivot selection rule and the input model or internal randomness.

One should not apply the Master Theorem to a recurrence with data-dependent k and assume k = n/2 by default. One must prove the balance assumption, or analyze worst-case and expected bounds separately.

## 7. When can unequal branches be bounded by a balanced recurrence?

Sometimes we do not need to solve each branch exactly. If we can prove that every subproblem is smaller than a fixed fraction of the parent problem, we can use bounds.

Suppose a node creates at most a subproblems, each of size at most \(\rho n\), with \(0<\rho<1\). The tree depth does not exceed:

\[
O(\log_{1/\rho}n)
\]

If the total local cost at each level does not exceed O(n), total time is bounded by:

\[
O(n\log n)
\]

This is an upper-bound argument based on depth and per-level total cost. It does not automatically give a lower bound \(\Omega(n\log n)\). To conclude Θ, one must prove that enough levels actually contribute the corresponding cost.

### 7.1. The sum of branch sizes can exceed n

The sum of subproblem sizes does not always equal n. For instance, an algorithm may create overlapping subproblems or copy the same data into multiple branches.

If the sum of children's sizes is \(cn\) with c > 1, the total cost per level may grow by a factor of c instead of being preserved. One must compute the sum of sizes or total child cost according to the actual recurrence.

For algorithms with overlapping subproblems such as naive recursive dynamic programming, the same state may be solved multiple times. In that case, the call tree can grow very rapidly even though the number of distinct states is much smaller. Memoization or dynamic programming can eliminate redundant computation.

### 7.2. Lower bound for depth

If every child branch has size at least \(\lambda n\) for some constant \(\lambda>0\) while still above the base size, we can deduce that the tree has at least a logarithmic number of levels before all branches terminate. However, to deduce total time, we still need to know the number of nodes and costs at those levels.

Merely saying "the depth is logarithmic" is not enough to conclude that time is \(n\log n\). A tree of depth log n with only one branch per level can have a completely different total cost from a tree with many nodes at each level.

## 8. A combined example: three ways to split the same problem

Suppose at each call, we need to process data with local cost proportional to n.

| Split method | Recurrence | Recursion tree | Time |
|---|---|---|---|
| Equal split into two halves | \(2T(n/2)+n\) | Two balanced branches, log n levels | \(\Theta(n\log n)\) |
| Unequal split in ratios 1/3 and 2/3 | \(T(n/3)+T(2n/3)+n\) | Two branches with different depths, yet logarithmic | \(\Theta(n\log n)\) |
| Reduce by one element each time | \(T(n-1)+n\) | A single path of n levels | \(\Theta(n^2)\) |

The first two splits have a logarithmic number of levels and linear total cost across many levels. The third has n levels, with cost decreasing from n down to 1, so the sum is quadratic.

This is why the shape of the recursion tree matters more than merely counting the number of calls at the first level.

## 9. Alternatives to the Master Theorem

When a recurrence does not belong to the standard form, choose the tool according to its actual structure.

### 9.1. Recurrence expansion

Suitable for decrement-by-one recurrences or a simple single term:

\[
T(n)=T(n-1)+f(n)
\]

Expand into a sum:

\[
T(n)=T(1)+\sum_{i=2}^{n}f(i)
\]

Then use summation formulas, integral comparison, or asymptotic bounds.

### 9.2. Recursion tree

Suitable when there are multiple branches of different sizes. Compute the cost at each node, total cost per level, and number of levels. One must account for the deepest branch, shallowest branch, and the portion of the tree actually expanded.

### 9.3. Substitution method

Guess a bound and prove it by induction. For unequal recurrences, the hypothesis needs to cover different subproblem sizes. A correction term may be needed to close the inequality.

### 9.4. Akra–Bazzi

Used for many divide-and-conquer recurrences with a finite number of branches and distinct fixed shrinking ratios, under the theorem's regularity conditions. Find p from the equation where the weighted sum of ratios raised to p equals 1, then compute the corresponding integral.

### 9.5. Bounding with simpler recurrences

If the exact recurrence cannot be solved, find simpler upper and lower recurrences. For example, if every branch is at most \(\rho n\), one can build an upper bound using a tree with a branches of size \(\rho n\). If one branch is always at least \(\lambda n\), that branch can be used to build a lower bound when local cost is sufficiently large.

One must prove the bounding relation for all sizes in the domain considered; do not rely solely on a few test cases.

## 10. Common mistakes

**Setting b = 1 for the recurrence T(n−1).** The Master Theorem requires b > 1 and b to be constant. Decreasing by one unit is not shrinking by a fixed ratio.

**Treating n−1 as approximately n/b for a fixed b.** The ratio n/(n−1) depends on n and approaches 1, violating the standard assumption.

**Merging two branches of different sizes into two n/2 branches.** Doing so changes the recursion tree and can change the result, especially when partitioning is data-dependent.

**Assuming every recurrence with unequal branches is unsolvable.** If the subproblem ratios are fixed and satisfy the conditions, Akra–Bazzi can be applied.

**Applying Akra–Bazzi to a branch with ratio 1.** The condition \(0<b_i<1\) is violated for an n−1 branch.

**Considering only tree depth.** Time also depends on the number of nodes and local cost at each level.

**Considering only the sum of children's sizes.** One must check whether branches overlap, whether copies are created, and the actual total cost at each node.

**Ignoring base conditions and rounding.** Floors, ceilings, and small sizes must be handled in the proof or bounded by appropriate constants.

**Concluding Θ from an upper bound.** A recursion tree giving an upper bound does not necessarily give a lower bound; both sides must be proved.

**Applying the average-case result to all inputs.** If partitioning depends on the pivot or data, one must distinguish worst-case, best-case, and expected bounds under a probabilistic model.

## 11. Workflow for choosing a recurrence-solving method

When encountering a new recurrence, proceed in order:

1. **Write the exact size of each subcall.** Do not simplify n−1 to n/2 or different branches to a common size.
2. **Determine the number of branches.** Is the number of calls fixed, or does it depend on n and the data?
3. **Check shrinking ratios.** Does each branch have the form \(b_i n\) with fixed \(0<b_i<1\)?
4. **Separate local cost.** Account for partitioning, copying, allocation, combining, and other operations.
5. **If decreasing by a fixed amount:** expand into a sum or use substitution.
6. **If having unequal fixed ratios:** consider Akra–Bazzi or a recursion tree.
7. **If sizes depend on data:** determine bounds for the split in each case, then analyze best, worst, or expected cases.
8. **Compute depth and per-level total cost.** Do not infer time solely from depth.
9. **Prove both upper and lower bounds** if concluding Θ.
10. **Check base conditions and rounding.** Clearly state the domain of n and the convention for subproblem sizes.

A quick decision table:

| Recurrence form | Tool to try first |
|---|---|
| \(aT(n/b)+f(n)\), fixed b > 1 | Master Theorem |
| \(T(n-1)+f(n)\) | Expansion into a sum |
| \(\sum_i T(b_i n)+f(n)\), fixed b_i in (0,1) | Akra–Bazzi or recursion tree |
| \(T(k(n))+T(n-k(n))+f(n)\) with data-dependent k | Partition bounds, recursion tree, substitution |
| Multiple branches with overlapping states | Recurrence, call tree, and memoization analysis |
| Subproblem sizes without clear shrinking bounds | Construct a progress measure or new upper/lower bounds |

## 12. Self-check exercises

**Exercise 1.** Why does the recurrence \(T(n)=T(n-1)+1\) not belong to the standard form of the Master Theorem?

**Exercise 2.** Expand the recurrence \(T(n)=T(n-1)+n\), with \(T(1)=1\), and determine its growth order.

**Exercise 3.** For \(T(n)=T(n/3)+T(2n/3)+n\), find p in the Akra–Bazzi equation and determine the asymptotic solution.

**Exercise 4.** An algorithm partitions a sequence into two parts of sizes k and n−k−1. Why can we not immediately conclude that the time is \(\Theta(n\log n)\)?

**Exercise 5.** If every child branch has size at most \(2n/3\), what can we conclude about the depth of the recursion tree?

**Exercise 6.** A recursion tree has depth \(\Theta(\log n)\). Why is that not enough to conclude \(\Theta(n\log n)\) time?

**Exercise 7.** When can Akra–Bazzi be used for a recurrence with unequal branches? State one key condition that makes the recurrence T(n−1) unsuitable.

**Exercise 8.** Compare the recurrences \(2T(n/2)+n\) and \(T(n/3)+T(2n/3)+n\). Why can both have solution \(\Theta(n\log n)\) even though only the first belongs to the standard Master form?

### Answer hints

1. There is only one branch of size n−1. No constant b > 1 exists such that n−1 = n/b for all n; the ratio n/(n−1) depends on n and approaches 1.
2. \(T(n)=T(1)+\sum_{i=2}^{n}i\), so \(T(n)=\Theta(n^2)\).
3. p = 1 since \(1/3+2/3=1\). With g(n)=n, the integral is \(\ln n\), so \(T(n)=\Theta(n\log n)\).
4. k can vary with the data. If k is close to n/2, the tree is balanced; if k is close to 1, the recurrence is close to \(T(n-1)+\Theta(n)\), which can be \(\Theta(n^2)\).
5. Depth does not exceed \(O(\log_{3/2}n)=O(\log n)\), because the largest size along each path shrinks by at least a factor of 2/3.
6. Total time also depends on the number of nodes and the cost at each node. A tree with only one branch per level can still have depth log n while total work is only O(log n) if each node costs a constant.
7. Subproblem ratios must be constants in (0,1), the number of branches must be finite, and other regularity conditions must be satisfied. T(n−1) corresponds to a ratio approaching 1, not a fixed shrinking factor less than 1.
8. Both have linear cost per level and a logarithmic number of levels. The first splits equally so the Master Theorem applies; the second has two unequal fixed ratios, which can be solved by Akra–Bazzi or a recursion tree.

## Conclusion

The Master Theorem applies directly to divide-and-conquer recurrences with a fixed number of branches and subproblems shrinking together by a fixed ratio greater than 1. The recurrence T(n−1) has linear depth, whereas unequal branches may require recursion trees, expansion, substitution, or the Akra–Bazzi theorem.

Keep the true size of each subproblem intact, determine how they shrink across levels, and account fully for local cost. If subproblem ratios are fixed yet different, a general tool can give a clean result. If partitioning is data-dependent, one must prove bounds on the partition before concluding best-case, worst-case, or average-case time.
