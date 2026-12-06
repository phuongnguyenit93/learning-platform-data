# Applicability conditions, balance exponent, and integral term in Akra-Bazzi

*Chapter: Master Theorem and Extensions*

The Master Theorem is a familiar tool for solving recurrences of the form \(T(n)=aT(n/b)+g(n)\): each call creates the same number of subproblems, and each subproblem has size equal to the same fraction of the parent problem. Many practical algorithms, however, divide the input into unequal parts. A call may create subproblems of sizes \(n/3\) and \(2n/3\), or multiple sizes with different ratios. In that situation, the Akra–Bazzi theorem provides a more general framework.

Akra–Bazzi determines a balance exponent \(p\) from the counts and contraction ratios of the subproblems, then combines \(p\) with the non-recursive cost \(g(n)\) through an integral. The exponent \(p\) indicates the baseline growth produced by the branching structure; the integral shows how work at internal nodes modifies that result.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input size.

## 1. Why is Akra–Bazzi needed?

Consider two recurrences:

\[
T(n)=2T(n/2)+n
\]

and:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

The first recurrence has two subproblems of the same size \(n/2\). The second recurrence also has two subproblems, but one accounts for about one third and the other accounts for about two thirds of the input. Both have subproblem sizes summing to \(n\), yet their recursion tree shapes differ.

The standard Master Theorem is designed for a single common contraction ratio \(1/b\). One cannot replace \(n/3\) and \(2n/3\) with the same \(n/b\) and apply it mechanically. Akra–Bazzi handles a finite number of subproblems with different contraction ratios, while allowing small deviations from rounding or specific splitting schemes.

The core of the theorem consists of two steps:

1. Find \(p\) such that the sum of powered scales of the subproblems balances the scale of the parent problem.
2. Evaluate the integral of \(g(u)/u^{p+1}\) to determine the non-recursive cost accumulated across levels.

## 2. The Akra–Bazzi recurrence form

A commonly used form of the Akra–Bazzi recurrence is:

\[
\boxed{
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
}
\]

Where:

- \(k\) is the number of subproblem types, a finite constant.
- \(a_i>0\) is the coefficient or multiplicity of the \(i\)-th subproblem type.
- \(b_i\) is a fixed contraction ratio, satisfying \(0<b_i<1\).
- \(h_i(x)\) is an additive deviation in the subproblem size, typically representing the effect of rounding or the splitting method.
- \(g(x)\) is the cost at the current call, excluding the cost of subcalls.
- \(T(x)\) is defined by base conditions over a domain of sufficiently small sizes.

In algorithms on integer inputs, arguments to \(T\) must be integers. Expressions such as \(\lfloor x/3\rfloor\) or \(\lceil 2x/3\rceil\) can be represented as \(b_i x+h_i(x)\), where \(h_i(x)\) is the rounding deviation and typically has magnitude \(O(1)\).

For example:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil 2n/3\rceil)+n
\]

has two main contraction ratios \(1/3\) and \(2/3\), each appearing once, while the non-recursive cost is \(g(n)=n\).

## 3. Important applicability conditions

Not every recurrence satisfies the assumptions of Akra–Bazzi. A common set of sufficient conditions requires:

1. **Finite number of subproblem types:** \(k\) does not grow with \(x\).
2. **Positive coefficients:** \(a_i>0\).
3. **Fixed contraction ratios:** \(0<b_i<1\), independent of input size.
4. **Small deviations:** typically requires \(|h_i(x)|=O(x/\log^2 x)\) for sufficiently large \(x\).
5. **Suitable non-recursive cost:** in a common formulation, \(g(x)\) is continuous, non-negative from a sufficiently large threshold onward, and bounded above by a polynomial function.
6. **Base conditions and termination:** calls must eventually enter a base domain with finite cost.

References may state the theorem with slightly different technical assumptions on continuity, positivity, integrability, or the growth of \(g\) and \(h_i\). When using a specific version, one must check the exact assumptions of that version. The conditions above describe a standard framework commonly used in algorithm analysis.

### 3.1. Why is \(0<b_i<1\) needed?

This condition ensures that the main size of each subproblem is smaller than the parent size by a fixed ratio. If \(b_i=1\), size might not decrease; if \(b_i>1\), the subproblem could be larger than the parent problem. In that case, tree structure and termination are no longer guaranteed by this contraction form.

### 3.2. Why must the deviation \(h_i(x)\) be small?

The argument \(b_i x+h_i(x)\) allows modeling deviations from ideal contraction. For integer inputs, taking floors or ceilings changes sizes only by a constant amount.

The condition \(O(x/\log^2 x)\) is a sufficient technical condition so that the deviation does not alter the growth order determined by the main contraction ratios. It cannot be replaced by an arbitrary deviation that might account for a large fraction of \(x\), because then the actual subproblem size could shrink at a different rate.

### 3.3. Why are conditions on g(x) needed?

The integral in the result must be well-defined and must describe accumulated cost. If \(g\) is largely negative, oscillates wildly, or lacks sufficient integrability, using the formula directly may be invalid. In running-time analysis, \(g(x)\) is usually a non-negative operation count; we typically assume it is asymptotically positive and has controlled growth.

## 4. The balance exponent p

The balance exponent \(p\) is defined as the root of the equation:

\[
\boxed{\sum_{i=1}^{k}a_i b_i^p=1.}
\]

With \(a_i>0\) and \(0<b_i<1\), the function:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p
\]

is continuous and strictly decreasing in \(p\), because each \(b_i^p\) decreases as \(p\) increases. As \(p\to+\infty\), \(F(p)\to0\); as \(p\to-\infty\), \(F(p)\to+\infty\). Therefore, there is exactly one real root of the equation \(F(p)=1\).

The root \(p\) need not be an integer. We usually find it by algebraic manipulation when possible, or use numerical methods when the equation has no simple closed-form root.

### 4.1. Meaning of balance

Suppose each subproblem has cost proportional to the \(p\)-th power of its size. The sum of powered costs of the subproblems at a node is:

\[
\sum_{i=1}^{k}a_i(b_i x)^p
=x^p\sum_{i=1}^{k}a_i b_i^p.
\]

With \(p\) chosen according to the balance equation:

\[
\sum_{i=1}^{k}a_i(b_i x)^p=x^p.
\]

Therefore, \(x^p\) is the scale at which the total powered scale of the subproblems equals the powered scale of the parent problem. This is why \(p\) is called the balance exponent.

### 4.2. p depends on the branching structure

The exponent \(p\) depends on the coefficients \(a_i\) and contraction ratios \(b_i\). It does not depend directly on \(g(x)\). When changing the non-recursive cost while keeping the subproblem structure unchanged, the root \(p\) stays the same; the time result can still change because the integral changes.

## 5. The Akra–Bazzi formula

For a recurrence satisfying the appropriate assumptions of the theorem, the solution has the form:

\[
\boxed{
T(x)=\Theta\left(
x^p\left(1+\int_{1}^{x}
\frac{g(u)}{u^{p+1}}\,du\right)
\right)
}
\]

where \(p\) is the unique root of:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

If the base domain starts at a constant \(x_0>1\), one can use lower limit \(x_0\) instead of 1. Changing a fixed positive lower limit only changes a constant factor in the expression when the usual assumptions hold.

The formula consists of two parts:

- \(x^p\): the growth scale determined by the branching structure and contraction ratios.
- \(1+\int_1^x g(u)/u^{p+1}\,du\): the adjustment due to cost at internal nodes accumulated across levels.

One should not simply take \(x^p\) and drop the integral. In some recurrences, the integral introduces an extra logarithmic factor or even causes the cost \(g(x)\) to dominate the result.

## 6. How to read the integral term

Consider:

\[
I(x)=\int_1^x\frac{g(u)}{u^{p+1}}\,du.
\]

We compare the growth rate of \(g(u)\) with \(u^p\). There are three intuitive situations:

- If \(g(u)\) grows sufficiently more slowly than \(u^p\), the integral may converge to a constant. Then \(x^p\) dominates.
- If \(g(u)\) has the same order as \(u^p\), the integral typically grows logarithmically. Then an extra logarithmic factor appears.
- If \(g(u)\) grows faster than \(u^p\), the integral grows as a power of \(x\), and the result typically has the same order as \(g(x)\).

To apply this accurately, substitute the form of \(g(u)\) into the integral rather than relying on intuition alone.

## 7. Case g(n)=Theta(n^q)

Suppose:

\[
g(n)=\Theta(n^q)
\]

where \(q\) is a constant. Then:

\[
I(n)=\Theta\left(\int_1^n u^{q-p-1}\,du\right).
\]

We examine the sign of \(q-p\).

### 7.1. If q is less than p

When \(q<p\), the exponent \(q-p-1<-1\). The integral:

\[
\int_1^n u^{q-p-1}\,du
=\frac{1-n^{q-p}}{p-q}
=\Theta(1).
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^p).}
\]

The non-recursive cost is smaller than the balance scale, so it does not produce a larger power.

### 7.2. If q equals p

When \(q=p\):

\[
I(n)=\Theta\left(\int_1^n\frac1u\,du\right)
=\Theta(\log n).
\]

Hence:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

This is the critical case: the non-recursive cost has the same order as the balance scale, so every level contributes comparably and summing over a logarithmic number of levels adds \(\log n\).

### 7.3. If q is greater than p

When \(q>p\):

\[
I(n)=\Theta\left(\int_1^n u^{q-p-1}\,du\right)
=\Theta(n^{q-p}).
\]

It follows that:

\[
\boxed{T(n)=\Theta(n^q).}
\]

The cost at the current node grows faster than the balance scale, so it dominates the total.

### 7.4. Table of the three cases

| Comparison | Integral | Result |
|---|---|---|
| \(q<p\) | Converges to a constant | \(\Theta(n^p)\) |
| \(q=p\) | \(\Theta(\log n)\) | \(\Theta(n^p\log n)\) |
| \(q>p\) | \(\Theta(n^{q-p})\) | \(\Theta(n^q)\) |

This is the basic form of Akra–Bazzi when \(g(n)\) is a pure power.

## 8. When g(n)=Theta(n^q (log n)^r)

Many algorithms have non-recursive costs containing both powers and logarithms:

\[
g(n)=\Theta(n^q(\log n)^r).
\]

Substituting into the integral:

Since \(r\) may be negative, we write the lower limit as a constant \(x_0>1\) so that \((\log u)^r\) is defined and finite over the integration domain. Changing a fixed positive lower limit does not alter the asymptotic order.

\[
I(n)=\Theta\left(
\int_{x_0}^n u^{q-p-1}(\log u)^r\,du
\right).
\]

For \(q\ne p\), the power part determines convergence or growth rate:

- If \(q<p\), the integral converges to a constant for any fixed \(r\).
- If \(q>p\), the integral has order \(\Theta(n^{q-p}(\log n)^r)\).

Therefore:

\[
T(n)=
\begin{cases}
\Theta(n^p),&q<p,\\
\Theta(n^q(\log n)^r),&q>p.
\end{cases}
\]

The case \(q=p\) requires separate analysis:

\[
I(n)=\Theta\left(
\int_{x_0}^n\frac{(\log u)^r}{u}\,du
\right).
\]

Setting \(v=\log u\), we have \(dv=du/u\), so the integral is equivalent to:

\[
\int_{\log x_0}^{\log n}v^r\,dv.
\]

For \(r>-1\):

\[
I(n)=\Theta((\log n)^{r+1}),
\]

and:

\[
T(n)=\Theta(n^p(\log n)^{r+1}).
\]

For \(r=-1\), the integral grows like \(\log\log n\), so:

\[
T(n)=\Theta(n^p\log\log n).
\]

For \(r<-1\), the integral converges to a constant, so:

\[
T(n)=\Theta(n^p).
\]

In introductory applications, \(r\) is usually a non-negative integer; the cases \(r=-1\) and \(r<-1\) show why one must check the integral rather than merely appending a logarithm by habit.

## 9. Example 1: unequal split into one third and two thirds

Consider:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

We have:

- \(a_1=a_2=1\).
- \(b_1=1/3\).
- \(b_2=2/3\).
- \(g(n)=n\).

The balance exponent satisfies:

\[
\left(\frac13\right)^p+\left(\frac23\right)^p=1.
\]

We observe that \(p=1\) is a root because:

\[
\frac13+\frac23=1.
\]

Thus the balance exponent is \(p=1\). The non-recursive cost has \(g(n)=\Theta(n^1)\), meaning \(q=p\). By the critical case:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

This example illustrates that two subproblems of unequal size can still be analyzed precisely with Akra–Bazzi.

## 10. Example 2: two contraction ratios and linear cost

Consider:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Equation determining \(p\):

\[
\left(\frac12\right)^p+\left(\frac13\right)^p=1.
\]

There is no simple closed-form root, but we can locate an interval for the root:

- At \(p=0\), the sum equals \(2>1\).
- At \(p=1\), the sum equals \(1/2+1/3=5/6<1\).

Because the left-hand side decreases continuously, the unique root satisfies \(0<p<1\).

Here \(g(n)=n\), so \(q=1>p\). The \(q>p\) case gives:

\[
\boxed{T(n)=\Theta(n).}
\]

It is not necessary to compute p as a decimal to reach this conclusion; proving \(p<1\) suffices.

## 11. Example 3: non-recursive cost right at the balance threshold

Keep the branching structure of the previous example:

\[
T(n)=T(n/2)+T(n/3)+n^p,
\]

where \(p\) is the root of:

\[
2^{-p}+3^{-p}=1.
\]

Since \(g(n)=\Theta(n^p)\), we are in the \(q=p\) case. The integral is:

\[
\int_1^n\frac{u^p}{u^{p+1}}\,du
=\int_1^n\frac1u\,du
=\Theta(\log n).
\]

Hence:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

This example shows that merely changing \(g(n)\) from \(n\) to \(n^p\) leaves the subproblem structure and balance exponent unchanged while changing the running time from \(\Theta(n)\) to \(\Theta(n^p\log n)\).

## 12. Example 4: case where non-recursive cost is below the threshold

With the same structure:

\[
T(n)=T(n/2)+T(n/3)+1,
\]

we have \(g(n)=\Theta(1)=\Theta(n^0)\). Since the balance root \(p>0\), we have \(q=0<p\).

Integral:

\[
\int_1^n\frac1{u^{p+1}}\,du
=\frac{1-n^{-p}}{p}
=\Theta(1).
\]

Hence:

\[
\boxed{T(n)=\Theta(n^p).}
\]

In this example, the total cost is determined by the branching structure, not the constant cost at each node.

## 13. Case where cost contains a logarithm at the threshold

Suppose a recurrence has balance exponent \(p\) and:

\[
g(n)=\Theta\left(\frac{n^p}{\log n}\right).
\]

The integral has the form:

\[
\int_{x_0}^n
\frac{u^p/\log u}{u^{p+1}}\,du
=\int_{x_0}^n\frac1{u\log u}\,du,
\]

with \(x_0>1\) as a constant so the logarithm is positive. We have:

\[
\int_{x_0}^n\frac1{u\log u}\,du
=\Theta(\log\log n).
\]

Therefore:

\[
T(n)=\Theta(n^p\log\log n).
\]

If we replace \(g(n)\) with \(n^p/(\log n)^2\), the integral:

\[
\int_{x_0}^n\frac1{u(\log u)^2}\,du
\]

converges to a constant. Then the result goes back to \(\Theta(n^p)\). These two examples show that logarithmic factors in \(g(n)\) can create subtle adjustments in the balanced case.

## 14. Akra–Bazzi as an extension of the Master Theorem

Consider the Master recurrence:

\[
T(n)=aT(n/b)+g(n),
\]

with \(a>0,b>1\). This is the Akra–Bazzi case with one subproblem type:

\[
a_1=a,\qquad b_1=1/b,\qquad h_1(n)=0.
\]

Balance exponent equation:

\[
a(1/b)^p=1.
\]

Which gives:

\[
p=\log_b a.
\]

Substituting into the Akra–Bazzi formula:

\[
T(n)=\Theta\left(
n^p\left(1+\int_1^n\frac{g(u)}{u^{p+1}}\,du\right)
\right).
\]

With \(g(n)=\Theta(n^q)\), we obtain three cases:

- \(q<p\): \(\Theta(n^p)\).
- \(q=p\): \(\Theta(n^p\log n)\).
- \(q>p\): \(\Theta(n^q)\).

Those are precisely the three basic growth regimes in the Master Theorem. Akra–Bazzi extends the analysis to distinct contraction ratios rather than just one common ratio.

## 15. Finding p algebraically and numerically

The equation:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p-1=0
\]

often has no root expressible by a closed-form formula. The following properties can be used:

1. \(F(p)\) is continuous.
2. \(F(p)\) is strictly decreasing because \(0<b_i<1\).
3. The root is unique.
4. One can find an interval \([p_{\min},p_{\max}]\) such that \(F(p_{\min})\ge0\) and \(F(p_{\max})\le0\).
5. Use bisection to approximate if a concrete number is needed.

In asymptotic proofs, an exact decimal value is usually unnecessary. One only needs to compare \(p\) with the exponent \(q\) of \(g(n)\). For example, if \(g(n)=n\), proving \(p<1\) or \(p=1\) is enough to select the integral case.

### 15.1. Example of finding a root interval

For:

\[
2^{-p}+3^{-p}=1,
\]

we have:

\[
F(0)=2-1=1>0,
\]

and:

\[
F(1)=\frac12+\frac13-1=-\frac16<0.
\]

Because \(F\) decreases continuously, the unique root lies in the interval \((0,1)\).

### 15.2. Change of form for numerical solving

To compute \(b_i^p\), one can write:

\[
b_i^p=e^{p\ln b_i}.
\]

When \(k\) is small, each evaluation of \(F(p)\) requires \(O(k)\) exponential computations. Bisection over \(t\) steps reduces the interval width by \(2^{-t}\). This is an approximation method for prediction or illustration; theoretical proofs still rely on the unique root and the necessary inequalities.

## 16. Step-by-step application of the formula

When encountering a recurrence with unequal subproblem sizes, follow this procedure:

1. **Write the recurrence with the exact structure.** Separate each subproblem type and the non-recursive cost.
2. **Read the coefficients \(a_i\).** Determine the multiplicity or weight of each subproblem type.
3. **Read the ratios \(b_i\).** Write subproblem sizes in the form \(b_i n+h_i(n)\).
4. **Check conditions.** Confirm finitely many branches, \(a_i>0\), \(0<b_i<1\), sufficiently small deviations, suitable \(g\), and base conditions.
5. **Set up the balance equation.** Solve \(\sum_i a_i b_i^p=1\).
6. **Identify the form of \(g(n)\).** Such as \(n^q\), \(n^q\log^r n\), or another function.
7. **Substitute into the integral.** Evaluate \(\int_1^n g(u)/u^{p+1}\,du\).
8. **Check convergence or growth rate of the integral.** Do not skip the boundary case \(q=p\).
9. **Multiply by \(n^p\).** Combine the baseline part and the integral part to obtain the final bound.
10. **Check the meaning of the result.** Compare with tree structure, node cost, leaf count, and special cases.

## 17. Cases where it should not be applied mechanically

Akra–Bazzi is not a formula replacing all methods of solving recurrences. One must stop if:

- The number of subcalls \(k\) grows with \(n\).
- A contraction ratio \(b_i\) depends strongly on \(n\), without a suitable limiting constant.
- There is a branch that does not shrink in size or may re-call the same state.
- The deviation \(h_i(n)\) has magnitude comparable to \(n\) and changes the contraction ratio.
- \(g(n)\) is negative, oscillatory, or violates the regularity conditions of the theorem version in use.
- The subcalls cannot be described by finitely many fixed contraction-ratio types.
- The base conditions do not guarantee termination.

In such cases, one may need direct recursion tree analysis, substitution, cost summation, multi-parameter recurrences, or another theorem. Do not force a recurrence into Akra–Bazzi form by dropping hard-to-model components.

## 18. Distinguishing time and memory when using Akra–Bazzi

The Akra–Bazzi formula above is typically used to solve time recurrences. It sums the costs of all subcalls because calls are counted in total work.

Peak memory does not necessarily equal total time or total number of nodes. If subcalls are executed sequentially and intermediate data is freed before moving to the next branch, stack memory can be proportional to tree height plus the memory of the currently active branch. If branches run in parallel, multiple subproblems may hold live data simultaneously, increasing peak memory.

For example, for:

\[
T(n)=2T(n/2)+O(n),
\]

time is \(O(n\log n)\). If the two calls are executed sequentially and each level uses a constant number of auxiliary variables besides the merge buffer, the stack has depth \(O(\log n)\). Yet merge sort still needs \(O(n)\) temporary memory for merging. If two branches run in parallel, one must additionally account for the live data of two concurrent branches.

Therefore, after solving the time recurrence, build a separate memory model: stack, temporary buffers, output, shared data, and the number of simultaneously active calls.

## 19. Combining Akra–Bazzi with empirical measurement

The theorem provides asymptotic bounds under a cost model. Experiments help evaluate constants, allocation overhead, memory access, and finite-size effects.

When comparing unequal splits:

- Measure the actual number and sizes of subproblems separately.
- Record call counts, node counts by depth, and total processed sizes.
- Measure the non-recursive cost \(g(n)\), such as merge or partition time.
- Test various input sizes, including sizes not divisible by the denominators.
- Compare actual timings with the trend predicted by the recurrence.
- Keep asymptotic conclusions separate from observations on a specific machine.

If a split creates parts whose sizes deviate significantly from \(b_i n\), check whether that deviation satisfies the theorem's assumptions. Empirical measurement does not replace checking assumptions.

## 20. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using standard Master for different contraction ratios | Standard form assumes the same contraction ratio | Use Akra–Bazzi if conditions hold |
| Computing \(p\) by summing branch counts | \(p\) depends on both coefficients and contraction ratios | Solve \(\sum a_i b_i^p=1\) |
| Assuming \(p\) depends on \(g(n)\) | \(p\) depends only on subproblem structure | Compute \(p\) first, account for \(g\) in the integral |
| Dropping the integral term | Can miss a logarithmic factor or dominant cost | Evaluate \(\int g(u)/u^{p+1}\,du\) |
| Mishandling the \(q=p\) case | This is the boundary case generating logarithms | Evaluate \(\int du/u\) separately |
| Forgetting rounding deviations | Subproblem arguments are not always exactly \(b_i n\) | Express as \(b_i n+h_i(n)\) and check conditions |
| Using the formula when a branch does not contract | Tree might not reach base cases | Prove all contraction ratios are valid |
| Using time results to conclude memory | Total work and live memory are different | Analyze stack, temporary space, and parallel execution separately |
| Believing the root \(p\) always has a closed form | Many equations cannot be solved by elementary algebra | Use monotonicity to bound the root or solve numerically |

## 21. Self-check exercises

### Exercise 1

For the recurrence:

\[
T(n)=T(n/3)+T(2n/3)+n,
\]

what is the balance exponent \(p\) and what is the running time?

**Answer:** The equation is \((1/3)^p+(2/3)^p=1\). \(p=1\) is the root. Since \(g(n)=n^p\), the integral grows as \(\Theta(\log n)\), so \(T(n)=\Theta(n\log n)\).

### Exercise 2

For:

\[
T(n)=T(n/2)+T(n/3)+n,
\]

prove \(p<1\) and find the time bound.

**Answer:** \(F(0)=2>1\), while \(F(1)=1/2+1/3=5/6<1\), so the unique root \(p\) lies in \((0,1)\). Since \(g(n)=n^1\) has exponent greater than \(p\), the result is \(\Theta(n)\).

### Exercise 3

If \(g(n)=\Theta(n^p)\), what order does the integral term have?

**Answer:** The integral becomes \(\int_1^n du/u=\Theta(\log n)\), so \(T(n)=\Theta(n^p\log n)\).

### Exercise 4

If \(g(n)=\Theta(n^p/\log n)\), what is the result?

**Answer:** The integral is \(\int du/(u\log u)=\Theta(\log\log n)\), so \(T(n)=\Theta(n^p\log\log n)\).

### Exercise 5

For the Master recurrence \(T(n)=aT(n/b)+g(n)\), what does the Akra–Bazzi equation for \(p\) reduce to?

**Answer:** \(a(1/b)^p=1\), so \(p=\log_b a\). This is the exponent in the Master Theorem.

### Exercise 6

Why can we not conclude that Akra–Bazzi applies to a recurrence with a branch of size \(n+1\)?

**Answer:** That branch does not contract because the ratio is not in \(0<b_i<1\). The size even grows, so termination and the decomposition structure required for the theorem are not guaranteed.

### Exercise 7

A recurrence satisfying Akra–Bazzi conditions has balance root \(p=2\), and \(g(n)=\Theta(n\log n)\). What is the result?

**Answer:** \(q=1<p=2\). The integral \(\int_1^n u\log u/u^3\,du=\int_1^n \log u/u^2\,du\) converges to a constant, so \(T(n)=\Theta(n^2)\).

## 22. Conclusion

Akra–Bazzi solves recurrences with finitely many subproblem types having different contraction ratios, provided the coefficients, contraction ratios, deviations, and non-recursive cost satisfy the conditions of the theorem version used. The balance exponent \(p\) is the unique root of \(\sum_i a_i b_i^p=1\), reflecting the balance between the total powered scale of the subproblems and the parent problem.

The final result is determined by:

\[
T(n)=\Theta\left(n^p\left(1+\int_1^n\frac{g(u)}{u^{p+1}}\,du\right)\right).
\]

The integral indicates whether the non-recursive cost is smaller than, equal to, or larger than the balance scale. When \(g(n)=n^q\), the three cases \(q<p\), \(q=p\), and \(q>p\) give \(\Theta(n^p)\), \(\Theta(n^p\log n)\), and \(\Theta(n^q)\), respectively. With logarithmic factors, the integral must be evaluated carefully, especially at the boundary case. Always check assumptions before applying the theorem and analyze memory separately from running time.
