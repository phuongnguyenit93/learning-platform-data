# Root-dominated cost case

When solving a recurrence relation using a recursion tree, each node represents a subproblem and carries the local cost of that call. In many divide-and-conquer algorithms, the problem size decreases across levels, while the number of nodes increases. Therefore, the total cost at each level can decrease, stay the same, or increase when going from the root to the leaves. The case where the cost at the root and the levels near the root is significantly larger than the total cost at deeper levels is called the root-dominated cost case.

This lesson belongs to the **Master Theorem and Extensions** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on case 3 of the Master theorem, the conditions for the root cost to dominate, how to prove it using a geometric sum, and the limitations to check before applying it.

## 1. Standard recurrence relation of the Master theorem

The Master theorem is commonly applied to the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

where:

- \(a\geq1\) is the number of subproblems created at each call.
- \(b>1\) is the size reduction factor; each subproblem has size approximately \(n/b\).
- \(f(n)\) is the local cost at one call, excluding the time to solve the subproblems.
- \(T(n)\) is the total time of the algorithm, including local costs at all calls and the base cases.

In the basic statement, \(a\) and \(b\) are constants, \(n\) is a sufficiently large input size, and rounding values such as \(\lfloor n/b\rfloor\) or \(\lceil n/b\rceil\) do not change the asymptotic result if the stopping condition is suitable.

A familiar example is Merge sort:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Each call creates two subproblems of half the size and takes linear time to merge the results. The Master theorem compares the growth rate of \(f(n)\) with a reference function:

\[
n^{\log_b a}.
\]

Let:

\[
p=\log_b a.
\]

The function \(n^p\) represents the total scale of the leaves of the recursion tree, up to a constant factor when dividing evenly down to the base size. It serves as the benchmark for comparing the local cost.

## 2. Three basic situations

For the recurrence \(T(n)=aT(n/b)+f(n)\), we compare \(f(n)\) with \(n^p\), where \(p=\log_ba\).

| Situation | Typical condition | Result |
|---|---|---|
| Leaf cost dominates | \(f(n)=O(n^{p-\varepsilon})\) with \(\varepsilon>0\) | \(T(n)=\Theta(n^p)\) |
| Levels have costs of the same order | \(f(n)=\Theta(n^p\log^k n)\), \(k\geq0\), according to the corresponding theorem version | \(T(n)=\Theta(n^p\log^{k+1}n)\) |
| Root-adjacent cost dominates | \(f(n)=\Omega(n^{p+\varepsilon})\) and satisfies the regularity condition | \(T(n)=\Theta(f(n))\) |

This lesson focuses on the third situation. When \(f(n)\) is larger than \(n^p\) by a positive power, the local cost at the root can be larger than the total cost at deep levels. However, the condition \(f(n)=\Omega(n^{p+\varepsilon})\) alone is not sufficient for the standard version of the theorem; we also need the regularity condition to guarantee that the cost decreases fast enough when going down the tree.

## 3. Statement of the root-dominated cost case

Consider:

\[
T(n)=aT(n/b)+f(n),
\]

with \(a\geq1\), \(b>1\), \(p=\log_ba\), and \(f(n)\) non-negative for sufficiently large \(n\).

If there exists a constant \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{p+\varepsilon}),
\]

and there also exists a constant \(c<1\) such that for all sufficiently large \(n\):

\[
\boxed{a f(n/b)\leq c f(n),}
\]

then:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

The second condition is called the **regularity condition**. It requires that the total local cost of all subproblems at the next level does not exceed a fixed fraction less than 1 of the cost at the parent node.

The two conditions play different roles:

- \(f(n)=\Omega(n^{p+\varepsilon})\) guarantees that the root cost is polynomially larger than the total scale at the leaves.
- \(a f(n/b)\leq c f(n)\) guarantees that the local cost decreases geometrically when moving from one level to the next.

The conclusion \(T(n)=\Theta(f(n))\) means that the total time has the same order as the local cost at the root. Levels near the root may contribute an additional constant factor, but the sum of all levels does not create an order larger than \(f(n)\).

## 4. Intuition from the recursion tree

At level 0 there is only the root, of size \(n\), so the cost is:

\[
W_0=f(n).
\]

At level 1 there are \(a\) nodes, each of size \(n/b\). The total cost of this level is:

\[
W_1=a f(n/b).
\]

At level 2 there are \(a^2\) nodes, each of size \(n/b^2\):

\[
W_2=a^2f(n/b^2).
\]

Continuing, at level \(i\):

\[
W_i=a^i f(n/b^i).
\]

If the regularity condition holds, we have:

\[
W_1\leq cW_0.
\]

Applying this condition repeatedly:

\[
W_2\leq cW_1\leq c^2W_0,
\]

and in general:

\[
\boxed{W_i\leq c^i f(n).}
\]

Since \(0\leq c<1\), the level-by-level cost is bounded by a decreasing geometric progression:

\[
f(n)+cf(n)+c^2f(n)+\cdots.
\]

The infinite sum of the geometric series is:

\[
\frac{f(n)}{1-c}.
\]

Therefore, the total local cost across all levels does not exceed:

\[
O(f(n)).
\]

The root cost \(f(n)\) is itself already part of the total time, so:

\[
T(n)=\Omega(f(n)).
\]

When we also show that the leaf cost does not exceed \(O(f(n))\), we obtain:

\[
T(n)=\Theta(f(n)).
\]

The condition \(f(n)=\Omega(n^{p+\varepsilon})\) is precisely what guarantees that the leaf cost \(O(n^p)\) is asymptotically smaller than \(f(n)\).

## 5. Why compare against \(n^{\log_ba}\)?

If the tree divides evenly until each problem has size 1, the number of levels is approximately:

\[
L=\log_b n.
\]

At level \(L\), the number of nodes is:

\[
a^L=a^{\log_b n}=n^{\log_ba}=n^p.
\]

If each leaf has constant cost, the total cost at the leaves is \(\Theta(n^p)\).

Thus, \(n^p\) is the total cost at the bottom of the tree in the standard model. If \(f(n)\) is only of the same order as \(n^p\), levels can contribute comparably and the sum may gain a logarithmic factor. If \(f(n)\) is larger than \(n^p\) by a positive power and the cost decreases steadily across levels, the root and the levels near the root will dominate.

For example, with:

\[
T(n)=2T(n/2)+n^2,
\]

we have \(p=\log_2 2=1\). The leaf cost is \(\Theta(n)\), whereas the root cost is \(n^2\). The root is larger than the leaf cost by a polynomial degree.

## 6. Example 1: \(T(n)=2T(n/2)+n^2\)

Consider the recurrence:

\[
T(n)=2T(n/2)+n^2,\qquad T(1)=\Theta(1).
\]

We identify:

\[
a=2,\qquad b=2,\qquad p=\log_2 2=1.
\]

Local cost:

\[
f(n)=n^2.
\]

### 6.1. Checking the polynomial condition

Choose \(\varepsilon=1\). Then:

\[
f(n)=n^2=\Omega(n^{1+1}).
\]

The polynomial condition is satisfied.

### 6.2. Checking the regularity condition

We compute:

\[
a f(n/b)
=2\left(\frac n2\right)^2
=\frac{n^2}{2}.
\]

Since:

\[
\frac{n^2}{2}\leq\frac12n^2,
\]

we can choose \(c=1/2<1\). The regularity condition is satisfied.

### 6.3. Conclusion

By the root-dominated cost case:

\[
\boxed{T(n)=\Theta(n^2).}
\]

### 6.4. Verification via sum of level costs

At level \(i\), there are \(2^i\) nodes, each of size \(n/2^i\). Level cost:

\[
W_i=2^i\left(\frac{n}{2^i}\right)^2
=\frac{n^2}{2^i}.
\]

Total local cost:

\[
\sum_{i=0}^{\log_2n-1}\frac{n^2}{2^i}
<2n^2.
\]

The leaf cost is \(\Theta(n)\), smaller than \(n^2\). The total time is therefore \(\Theta(n^2)\). Most of the work lies at the root and the top levels.

## 7. Example 2: \(T(n)=3T(n/2)+n^2\)

Consider:

\[
T(n)=3T(n/2)+n^2.
\]

We have:

\[
a=3,\qquad b=2,\qquad p=\log_2 3\approx1.585.
\]

Choose \(\varepsilon=2-\log_2 3>0\). Then:

\[
f(n)=n^2=\Omega(n^{p+\varepsilon}).
\]

Regularity condition:

\[
a f(n/b)
=3\left(\frac n2\right)^2
=\frac34n^2.
\]

Choose \(c=3/4<1\). Both conditions hold, so:

\[
\boxed{T(n)=\Theta(n^2).}
\]

At level \(i\), the cost is:

\[
W_i=3^i\left(\frac{n}{2^i}\right)^2
=n^2\left(\frac34\right)^i.
\]

This is a decreasing geometric progression. Although the number of nodes triples at each level, the size of each subproblem halves and the quadratic cost decreases fast enough for the total cost of the entire level to decrease by a ratio of \(3/4\).

## 8. Example 3: \(T(n)=4T(n/2)+n^3\)

Consider:

\[
T(n)=4T(n/2)+n^3.
\]

We have:

\[
a=4,\qquad b=2,\qquad p=\log_2 4=2.
\]

Choose \(\varepsilon=1\), because:

\[
n^3=\Omega(n^{2+1}).
\]

Checking the regularity condition:

\[
4f(n/2)
=4\left(\frac n2\right)^3
=\frac12n^3.
\]

Choose \(c=1/2\). Therefore:

\[
\boxed{T(n)=\Theta(n^3).}
\]

Cost at level \(i\):

\[
W_i=4^i\left(\frac{n}{2^i}\right)^3
=\frac{n^3}{2^i}.
\]

The cost halves after each level. The leaf cost is \(\Theta(n^2)\), smaller than \(\Theta(n^3)\), so it does not dominate the result.

## 9. Example 4: cost larger than the benchmark by a power and a logarithmic factor

Consider:

\[
T(n)=2T(n/2)+n^2\log n.
\]

Here:

\[
a=2,\quad b=2,\quad p=1.
\]

We can choose \(\varepsilon=1/2\), because:

\[
n^2\log n=\Omega(n^{3/2}).
\]

Regularity condition:

\[
2f(n/2)
=2\left(\frac n2\right)^2\log(n/2).
\]

For \(n>2\):

\[
2f(n/2)
=\frac{n^2}{2}(\log n-\log2)
\leq\frac12n^2\log n.
\]

Hence we can choose \(c=1/2\). It follows that:

\[
\boxed{T(n)=\Theta(n^2\log n).}
\]

The logarithmic factor does not change the conclusion once \(f(n)\) is already larger than \(n^p\) by a positive power and the regularity condition still holds.

## 10. Viewing total cost level by level

A visual check is to build a level-cost table:

| Recurrence | Level cost \(W_i\) | Behavior |
|---|---|---|
| \(2T(n/2)+n^2\) | \(n^2/2^i\) | Decreases by ratio \(1/2\) |
| \(3T(n/2)+n^2\) | \(n^2(3/4)^i\) | Decreases by ratio \(3/4\) |
| \(4T(n/2)+n^3\) | \(n^3/2^i\) | Decreases by ratio \(1/2\) |
| \(2T(n/2)+n^2\log n\) | \(2^i(n/2^i)^2\log(n/2^i)\) | Bounded by decreasing geometric progression |

When the level cost decreases geometrically, the sum of all levels has the same order as the first level. This is why we can conclude \(T(n)=\Theta(f(n))\).

One should not look only at the root cost and conclude immediately. One must check whether the total cost of subsequent levels actually decreases fast enough. Some recurrences have a large root cost, yet subsequent levels do not decrease by a fixed ratio smaller than 1.

## 11. Exact meaning of the regularity condition

The condition:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

does not merely say \(f(n/b)<f(n)\). It compares **the total cost of all \(a\) subproblems** with the local cost at the parent.

For example, if \(f(n/b)\) equals \(0.8f(n)\) and there are \(a=2\) subproblems, the total cost of the next level is \(1.6f(n)\), which is larger than the cost at the parent. In that case the regularity condition does not hold.

Conversely, if:

\[
a f(n/b)=0.6f(n),
\]

then the total cost of the next level is at most 60% of the current level. Over many levels, the total contribution decays geometrically.

The regularity condition is a sufficiently strong upper bound for applying case 3. If the condition does not hold, it does not mean the result is definitely different from \(\Theta(f(n))\); it only means this version of the theorem has not proven the conclusion yet. We may need to use a detailed recursion tree, substitution, or an appropriate extended theorem.

## 12. Why is the polynomial condition alone not enough?

The condition:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

states that the root cost is larger than the benchmark cost at the leaves by a polynomial gap. However, it does not automatically guarantee that \(f(n)\) decreases steadily when the size shrinks from \(n\) to \(n/b\).

If \(f\) oscillates sharply with size, child levels may appear with relatively large local costs. In that situation, the total cost is not necessarily bounded by a decreasing geometric progression with a fixed common ratio smaller than 1.

Therefore, when using case 3, both must be verified:

1. \(f(n)\) is larger than \(n^p\) by a positive power.
2. The total local cost of the next level does not exceed \(c f(n)\) for some \(c<1\), from a sufficiently large threshold onward.

If one checks only the first condition and applies \(T(n)=\Theta(f(n))\), the conclusion may lack justification.

## 13. How to verify the regularity condition in practice

A commonly used procedure:

1. Write out \(f(n)\) clearly.
2. Replace \(n\) with \(n/b\).
3. Multiply the result by \(a\).
4. Divide by \(f(n)\), assuming \(f(n)>0\) when \(n\) is sufficiently large.
5. Examine the limit or find a fixed upper bound smaller than 1.

That is, examine:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

If:

\[
\limsup_{n\to\infty}R(n)<1,
\]

then there exists \(c<1\) such that \(R(n)\leq c\) for all sufficiently large \(n\). Then the regularity condition is satisfied.

For example, with \(f(n)=n^q\), \(q>p\):

\[
R(n)=\frac{a(n/b)^q}{n^q}
=\frac{a}{b^q}.
\]

Since \(a=b^p\):

\[
R(n)=b^{p-q}<1.
\]

Because \(q>p\) and \(b>1\), the regularity condition holds automatically for this power function.

For \(f(n)=n^q\log^r n\), \(q>p\) and \(r\) a real constant, we have:

\[
R(n)
=\frac{a}{b^q}
\left(\frac{\log(n/b)}{\log n}\right)^r.
\]

The logarithmic ratio approaches 1 as \(n\to\infty\), so:

\[
\lim_{n\to\infty}R(n)=b^{p-q}<1.
\]

Thus functions of this form also satisfy the regularity condition when \(q>p\), for sufficiently large \(n\).

## 14. Handling rounding and base conditions

In real code, subproblem sizes are usually:

\[
\lfloor n/b\rfloor
\quad\text{or}\quad
\lceil n/b\rceil.
\]

The basic Master theorem usually ignores rounding differences when they do not affect the asymptotic order. However, one must check:

- Each subproblem has a smaller size than the parent problem when \(n\) is sufficiently large.
- The base case covers all small sizes.
- Divisions do not create loops at boundary sizes.
- The cost \(f(n)\) and the regularity condition still hold after accounting for rounding, or can be bounded by functions of the same order.

If the recurrence has the form \(T(n)=aT(\lfloor n/b\rfloor)+f(n)\), one can usually use close upper and lower bounds to preserve the result. For unevenly divided recurrences or a number of subproblems varying with \(n\), a separate analysis is needed instead of directly applying the standard form.

## 15. Comparison with the other two cases

The three situations help indicate where the cost is concentrated:

### 15.1. Leaf cost dominates

If:

\[
f(n)=O(n^{p-\varepsilon}),
\]

the local cost is smaller than the total cost at the bottom of the tree. The number of leaves \(\Theta(n^p)\) can dominate:

\[
T(n)=\Theta(n^p).
\]

### 15.2. Levels contribute the same order

If:

\[
f(n)=\Theta(n^p),
\]

then each level usually has total cost \(\Theta(n^p)\). There are \(\Theta(\log n)\) levels, so:

\[
T(n)=\Theta(n^p\log n).
\]

Variants with logarithmic factors in \(f(n)\) require the corresponding extended version of the Master theorem.

### 15.3. Root-adjacent cost dominates

If \(f(n)\) is larger than \(n^p\) by a positive power and satisfies the regularity condition, the level cost decreases geometrically:

\[
T(n)=\Theta(f(n)).
\]

Proper classification helps avoid using the wrong theorem case. One should determine \(p=\log_ba\) first, then compare \(f(n)\) with \(n^p\), and finally check the additional conditions.

## 16. When does case 3 not apply directly?

One should not apply it mechanically when:

- The recurrence does not have the form \(aT(n/b)+f(n)\), for example when subproblem sizes are unequal.
- The number of subproblems depends on \(n\) or the data.
- \(f(n)\) can take arbitrary negative values at large sizes, or lacks a stable growth bound.
- Only \(f(n)=\Omega(n^{p+\varepsilon})\) is known, without having proven the regularity condition.
- The costs of child calls have dependencies making the time not a simple sum.
- The cost model includes I/O, allocation, or big-integer operations that \(f(n)\) has not accounted for.

In these cases, the recursion tree remains a useful tool. We can compute the cost per level, bound the sum by a series, use substitution to prove bounds, or look for a more general theorem.

## 17. Impact on memory and parallel execution

The conclusion:

\[
T(n)=\Theta(f(n))
\]

is a conclusion about **running time**. It does not automatically mean the auxiliary memory is \(\Theta(f(n))\).

For a balanced recursion tree of a standard recurrence, the depth is usually \(\Theta(\log n)\), so the stack can be \(\Theta(\log n)\) if each frame has constant size. However, if the algorithm allocates auxiliary data at every level, total memory also depends on the lifetime and size of those data regions.

In the parallel model, the total work \(W(n)\) can equal the sequential time, while the span \(S(n)\) follows the longest dependency path. A large cost near the root can create a significant sequential work portion at the top of the tree and limit speedup. The Master theorem for sequential time does not automatically resolve scheduling or memory issues for parallel tasks.

When evaluating a complete algorithm, one must report separately:

- Sequential time.
- Recursion depth and stack memory.
- Allocated auxiliary memory.
- Work and span if executed in parallel.
- Read/write cost if data does not fit entirely in main memory.

## 18. Procedure for applying the root-dominated cost case

When encountering a recurrence, follow these steps:

1. **Put into standard form:** identify \(a\), \(b\), \(f(n)\), and the base condition.
2. **Compute the benchmark exponent:** compute \(p=\log_ba\).
3. **Compare costs:** determine whether \(f(n)\) is \(\Omega(n^{p+\varepsilon})\) for some \(\varepsilon>0\).
4. **Check sign and stability:** ensure \(f(n)\) is non-negative from a sufficiently large threshold onward.
5. **Check regularity:** compute \(R(n)=a f(n/b)/f(n)\).
6. **Find the common ratio:** prove there exists \(c<1\) such that \(R(n)\leq c\) when \(n\) is sufficiently large.
7. **Sum the level costs:** use \(W_i=a^if(n/b^i)\) and bound by \(c^if(n)\).
8. **Check leaf cost:** verify \(O(n^p)=O(f(n))\).
9. **Conclude:** combine the upper bound with the lower bound from the root cost to obtain \(\Theta(f(n))\).
10. **State limitations:** explicitly note assumptions on equal division, local cost, rounding, and execution model.

## 19. Common mistakes

- **Forgetting to compute \(p=\log_ba\):** comparing \(f(n)\) with \(n^p\) before determining \(p\) can misclassify the case.
- **Checking only that \(f(n)\) is larger than \(n^p\):** case 3 requires being larger by a positive power, not just larger by an arbitrary logarithmic factor.
- **Omitting the regularity condition:** \(f(n)=\Omega(n^{p+\varepsilon})\) is not enough to conclude without checking the total cost of child levels.
- **Checking \(f(n/b)<f(n)\) instead of the right condition:** one must compare \(a f(n/b)\) with \(f(n)\), because there are \(a\) subproblems.
- **Using \(c=1\):** the condition requires a constant \(c<1\), so that the sum of level costs is bounded by a convergent geometric series.
- **Treating the root cost as the entire time:** child levels still contribute; the result \(\Theta(f(n))\) relies on proving their total contribution is \(O(f(n))\).
- **Confusing time cost with memory:** case 3 does not directly determine stack or heap usage.
- **Applying to unevenly divided recurrences:** the standard form of the theorem requires a suitable subproblem structure; uneven recurrences may need a separate recursion tree.
- **Ignoring I/O and big-number operation costs:** if the practical model makes local operations more expensive, \(f(n)\) must be updated.

## 20. Self-Check

**Question 1.** For the recurrence \(T(n)=aT(n/b)+f(n)\), what is the benchmark quantity used to compare against \(f(n)\)?

**Answer:** \(n^{\log_ba}\), where \(a\) is the number of subproblems and \(b\) is the size reduction factor.

**Question 2.** What is the polynomial condition of the root-dominated cost case?

**Answer:** There must exist an \(\varepsilon>0\) such that \(f(n)=\Omega(n^{\log_ba+\varepsilon})\).

**Question 3.** What does the regularity condition require?

**Answer:** There exists \(c<1\) such that \(a f(n/b)\leq c f(n)\) for all sufficiently large \(n\).

**Question 4.** Why must \(f(n/b)\) be multiplied by \(a\) when checking the regularity condition?

**Answer:** Because at the next level there are \(a\) subproblems, each with local cost \(f(n/b)\); the total cost of that level is \(a f(n/b)\).

**Question 5.** For \(T(n)=2T(n/2)+n^2\), what is the result?

**Answer:** \(p=\log_2 2=1\), both the polynomial and regularity conditions hold, so \(T(n)=\Theta(n^2)\).

**Question 6.** If the regularity condition is not proven, can one automatically conclude that case 3 of the theorem is false?

**Answer:** No. It only means this version of the theorem cannot be used yet; one must analyze the recursion tree or prove it by another method.

**Question 7.** Why can the total cost of the levels be of the same order as the root cost?

**Answer:** Because the regularity condition bounds the cost of level \(i\) by \(c^if(n)\) with \(c<1\), so the sum of the levels is bounded by a geometric progression with sum \(O(f(n))\).

**Question 8.** Does the conclusion \(T(n)=\Theta(f(n))\) indicate that auxiliary memory is also \(\Theta(f(n))\)?

**Answer:** No. This is a conclusion about time. Memory must be analyzed separately via stack depth, frame size, heap data, and live memory regions.

## Conclusion

In the root-dominated cost case, \(f(n)\) is larger than \(n^{\log_ba}\) by a positive power and the total local cost of the subproblems decreases by a fixed ratio smaller than 1. Then, the level costs form a decreasing geometric progression, their sum has the same order as the cost at the root, and the leaf cost is smaller. Therefore \(T(n)=\Theta(f(n))\). To apply case 3 of the Master theorem properly, one must identify \(a,b\), check the polynomial condition and the regularity condition, and only then conclude. This time result must be kept separate from memory, I/O, and parallelism analyses of the algorithm.
