# Distinguishing recurrence equalities from recurrence inequalities

When analyzing recursive algorithms, we often translate operation counts into a relation involving the costs of child calls. That relation can be an equality or an inequality. These two forms carry different meanings and permit different conclusions about complexity.

A recurrence equality describes precisely how cost at the current size is formed from subproblem costs and work at the current node, under the chosen model. A recurrence inequality gives only one side of the relationship: it can be an upper bound or a lower bound. From an upper bound, we can usually prove an \(O\) guarantee; from a lower bound, we can prove an \(\Omega\) guarantee. To conclude a tight bound \(\Theta\), both sides of the same order are generally needed.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we learn how to evaluate algorithm correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. This lesson belongs to the **Recursion and Recurrences** chapter and focuses on distinguishing recurrence equalities from recurrence inequalities, understanding the valid scope of conclusions from each form, solving them via repeated substitution, and proving bounds by induction.

After this lesson, you will be able to:

- Distinguish exact recurrence equalities, asymptotic recurrences, and recurrence inequalities.
- Determine whether an inequality gives an upper bound or a lower bound on cost.
- Explain why a one-sided inequality is insufficient to conclude \(\Theta\).
- Set up recurrences for recursive algorithms with fixed or data-dependent subproblem counts.
- Solve recurrences via unrolling and recursion trees.
- Prove bounds by induction, choosing constants and handling base cases.
- Use the Master theorem within its proper scope and recognize when only one side of the result applies.
- Clearly state assumptions about subproblem sizes, per-call costs, and the type of guarantee being analyzed.

## 1. Recurrences in algorithm analysis

A recurrence relation expresses a quantity at size \(n\) in terms of values of that same quantity at smaller sizes, together with a cost incurred at the current step.

For example, an algorithm reduces problem size by one unit, performs a constant amount of work, and calls itself. If \(T(n)\) is the number of operations, the model can be:

\[
T(0)=c_0,\qquad T(n)=T(n-1)+c \quad (n\geq1)
\]

where \(c_0\) is the base-case cost and \(c>0\) is the additional cost at each step. This is a recurrence equality if the model counts those exact operations and each step costs exactly \(c\).

Unrolling:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+2c\\
&=T(n-3)+3c\\
&=\cdots\\
&=T(0)+nc
\end{aligned}
\]

Therefore:

\[
T(n)=c_0+nc=\Theta(n)
\]

An equality allows finding an exact expression in this model. When only the growth rate is needed, we simplify to \(\Theta(n)\).

### 1.1. Components commonly found in a recurrence

A time-analysis recurrence typically contains:

- \(T(n)\): cost of a call processing an input of size \(n\).
- \(a\): number of child calls, if the call count is fixed.
- \(n/b\): size of each subproblem, if size shrinks by a ratio.
- \(f(n)\): cost at the current call, such as splitting data, combining results, or scanning input.
- Base condition: cost when size is small enough that recursion stops.

A familiar form is:

\[
T(n)=aT(n/b)+f(n)
\]

This formula describes \(a\) subproblems, each of size \(n/b\), plus cost \(f(n)\) at the current call. It is an exact equality when call structure and cost are specified exactly; it can be an asymptotic recurrence when \(f(n)\) is known only within a \(\Theta\) class.

Not every recursive algorithm has identical subproblem counts and sizes. When sizes depend on data or branches differ in size, we may need a sum of multiple terms:

\[
T(n)=T(n_1)+T(n_2)+\cdots+T(n_k)+f(n)
\]

If the \(n_i\) depend on data, specify how they are chosen and the type of case being analyzed.

## 2. Exact recurrence equalities

An exact recurrence equality uses the equality sign to express the total cost in a specified model.

Consider an algorithm with one child call of size \(n-1\) and exactly \(c\) operations outside the call. If \(T(n)\) counts those exact operations, we write:

\[
T(n)=T(n-1)+c
\]

If an algorithm divides a problem into two equal halves, solves both halves, and combines results using exactly \(cn\) operations, we can write for \(n\) a power of 2:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

In this model, each call creates two subproblems of size \(n/2\) and performs \(cn\) combining operations. Assuming \(cn\) is the exact operation count, this is an exact equality.

### 2.1. Divide-and-conquer example

Consider the recurrence:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

with \(n=2^m\), and \(c,d\) positive constants.

Unrolling two levels:

\[
\begin{aligned}
T(n)
&=2T(n/2)+cn\\
&=2\left(2T(n/4)+c(n/2)\right)+cn\\
&=4T(n/4)+2cn
\end{aligned}
\]

Unrolling \(k\) levels:

\[
T(n)=2^kT(n/2^k)+kcn
\]

When \(k=\log_2 n\), subproblem size reaches 1:

\[
T(n)=nT(1)+cn\log_2 n
\]

Hence:

\[
T(n)=dn+cn\log_2 n=\Theta(n\log n)
\]

At each level of the recursion tree, total combining cost is \(cn\). There are \(\log_2 n\) levels before the leaf level, and total leaf cost is \(dn\). Therefore, total running time has order \(\Theta(n\log n)\).

### 2.2. Exact equalities still need base conditions

A formula such as:

\[
T(n)=T(n-1)+c
\]

does not uniquely determine a function without base conditions or initial values. For instance, different functions can satisfy the same increment relation \(c\), differing only by the initial constant.

When solving a recurrence, always specify:

- The size domain \(n\), usually non-negative integers.
- Base conditions and base cost.
- The domain over which the recurrence formula holds.
- Rounding conventions if subproblem sizes do not divide evenly.

For asymptotic complexity, rounding differences usually do not change the order, yet assumptions must still be stated so the argument is complete.

## 3. Asymptotic recurrences and the meaning of the equality sign

In algorithm analysis literature, we often encounter:

\[
T(n)=2T(n/2)+\Theta(n)
\]

This expression is not an exact arithmetic equality in the sense of \(f(n)\) being concretely specified. The notation \(\Theta(n)\) represents a function having both linear upper and lower bounds: there exist positive constants \(c_1,c_2\) such that for sufficiently large \(n\):

\[
c_1n\leq f(n)\leq c_2n
\]

Thus, the recurrence above is an **asymptotic description**: two subproblems of size \(n/2\), while cost outside child calls is \(\Theta(n)\).

When solved with the Master theorem, we deduce:

\[
T(n)=\Theta(n\log n)
\]

The key point is that \(\Theta(n)\) in the cost term already encodes both an upper bound and a lower bound. That is why a tight conclusion can be obtained when the recurrence structure and theorem hypotheses match.

### 3.1. Do not confuse three notations

| Notation | Meaning | Direct conclusion |
|---|---|---|
| \(T(n)=2T(n/2)+cn\) | Equality with exact non-recursive cost specified | Can be solved for an exact expression |
| \(T(n)=2T(n/2)+\Theta(n)\) | Asymptotic recurrence with tight linear non-recursive cost | Can deduce tight order if solver conditions hold |
| \(T(n)\leq2T(n/2)+cn\) | An upper bound on cost | Permits concluding only an upper bound from the corresponding solution |

The equality sign in \(T(n)=\Theta(f(n))\) is also a conventional notation saying \(T(n)\) belongs to the class \(\Theta(f(n))\). It does not mean two functions have the exact same value at every \(n\).

## 4. Recurrence inequalities: upper bounds and lower bounds

A recurrence inequality describes only one side of the cost.

**Upper-bound inequality**:

\[
T(n)\leq F(n)
\]

states that actual cost does not exceed \(F(n)\) on the size domain considered. If we solve \(F(n)=O(g(n))\), we usually deduce \(T(n)=O(g(n))\).

**Lower-bound inequality**:

\[
T(n)\geq G(n)
\]

states that actual cost is at least \(G(n)\). If we solve \(G(n)=\Omega(g(n))\), we deduce \(T(n)=\Omega(g(n))\).

If we have both:

\[
c_1g(n)\leq T(n)\leq c_2g(n)
\]

with positive constants and sufficiently large \(n\), we conclude:

\[
T(n)=\Theta(g(n))
\]

This is a relationship between two bounds of the same order. A single inequality alone is usually insufficient to determine the tight growth rate.

### 4.1. An upper bound does not prove a lower bound

Consider:

\[
T(1)=1,\qquad T(n)\leq T(n-1)+1
\]

Unrolling the inequality:

\[
T(n)\leq T(1)+(n-1)=n
\]

Therefore \(T(n)=O(n)\).

However, we cannot conclude \(T(n)=\Theta(n)\). The function \(T(n)=1\) also satisfies this inequality and has order \(\Theta(1)\). An upper bound only says cost grows no faster than linear; it does not show whether cost actually grows linearly.

### 4.2. A lower bound does not prove an upper bound

Consider:

\[
T(1)=1,\qquad T(n)\geq T(n-1)+1
\]

Unrolling:

\[
T(n)\geq T(1)+(n-1)=n
\]

Therefore \(T(n)=\Omega(n)\).

However, the function \(T(n)=n^2\) also satisfies the inequality above for sufficiently large \(n\). Thus, we cannot conclude \(T(n)=\Theta(n)\) solely from a linear lower bound.

### 4.3. Both sides of the same order yield a tight bound

If we prove:

\[
T(n)\leq T(n-1)+c_2
\]

and:

\[
T(n)\geq T(n-1)+c_1
\]

with \(c_1,c_2>0\) and the same bounded base condition, then unrolling gives:

\[
T(n)=O(n)
\]

and:

\[
T(n)=\Omega(n)
\]

Combining:

\[
T(n)=\Theta(n)
\]

The two inequalities do not need the same constant. What is required is that both the upper bound and the lower bound have the same asymptotic order.

## 5. Example: a one-sided inequality can be very loose

Consider the upper bound:

\[
T(n)\leq 2T(n/2)+n
\]

with \(n\) a power of 2 and bounded base cost. Solving the recurrence on the right-hand side gives the bound:

\[
T(n)=O(n\log n)
\]

Yet no tight bound can be deduced from this information.

For example, \(T(n)=n\) satisfies:

\[
n\leq 2(n/2)+n=2n
\]

while \(T(n)\) only has order \(\Theta(n)\). With a bounded base case and the inequality holding over the whole size domain, every function satisfying this relation is upper-bounded by \(O(n\log n)\); however, it need not attain that bound. The inequality above only proves an upper bound, not a tight bound.

To prove \(\Theta(n\log n)\), a matching lower bound is also needed, such as:

\[
T(n)\geq 2T(n/2)+c_1n
\]

with \(c_1>0\) and suitable base conditions. Solving both sides gives:

\[
T(n)=\Theta(n\log n)
\]

### 5.1. A lower bound can also be loose

If we only know:

\[
T(n)\geq 2T(n/2)+n
\]

we can prove \(T(n)=\Omega(n\log n)\). Yet the function \(T(n)=n^2\) is also greater than the right-hand side at sufficiently large sizes:

\[
n^2\geq 2(n/2)^2+n
=\frac{n^2}{2}+n
\]

Therefore, the lower bound \(n\log n\) does not rule out the possibility that actual cost is quadratic or larger.

## 6. Distinguishing recurrences of exact cost from recurrences of worst-case bounds

When analyzing algorithms, \(T(n)\) can represent various quantities:

- Cost on a specific input.
- Worst-case cost over all inputs of size n.
- Average-case cost under an input distribution.
- Expected cost over the algorithm's internal randomness.
- Operation count of an abstract machine model.

Each quantity may require a different recurrence.

### 6.1. A specific input

If input \(x\) generates subproblems of sizes \(n_1(x),\ldots,n_k(x)\), cost can be written:

\[
C(x)=c(x)+\sum_{i=1}^{k}C(x_i)
\]

This is an equality if all costs and child calls are completely accounted for.

### 6.2. Worst-case cost

Set:

\[
W(n)=\max_{|x|=n}C(x)
\]

If every input of size n creates exactly one subproblem of size \(n-1\) and external cost is c, we have:

\[
W(n)=W(n-1)+c
\]

If subproblem sizes vary with input, an exact recurrence may need maximization:

\[
W(n)=\max_{x:|x|=n}
\left(c(x)+\sum_i C(x_i)\right)
\]

where \(x_i\) are the sub-inputs actually generated from input \(x\), and \(C(x_i)\) is the actual cost of each child call. This is the defining equality of worst-case cost if the input set and all work are completely modeled. One cannot always replace each \(C(x_i)\) with \(W(n_i(x))\) and keep the equality sign: the parent input imposes constraints on subproblems, so the worst cases of individual subproblems might not be simultaneously achievable. That replacement usually yields an upper bound. If we only know each subproblem does not exceed some bound, we likewise write an upper-bound inequality rather than an equality.

### 6.3. Average-case and expected cost

If a branch is selected according to a probability distribution, expected cost often has the form of a weighted sum:

\[
\mathbb{E}[T(n)]
=
f(n)+\sum_i p_i(n)\mathbb{E}[T(n_i)]
\]

where \(p_i(n)\) is the probability of choosing branch i and the probabilities sum to 1.

If only ranges for probabilities or branch sizes are known, one may only be able to write an inequality for expectation. Do not take a worst-case recurrence and call it an average-case recurrence, or vice versa.

## 7. Example: binary search

In binary search, each step checks the middle element and continues in at most half of the array. If analyzing worst-case comparisons and each step costs a constant, we have the bound:

\[
W(n)\leq W(\lceil n/2\rceil)+c
\]

Unrolling repeatedly:

\[
W(n)\leq W(\lceil n/2^k\rceil)+kc'
\]

for a constant \(c'\) large enough to handle rounding. After \(k=\Theta(\log n)\) steps, size reaches a constant. Thus:

\[
W(n)=O(\log n)
\]

For a worst-case lower bound, consider an input that causes the process to continue through nearly all halving levels before stopping. The number of levels is \(\Omega(\log n)\), so:

\[
W(n)=\Omega(\log n)
\]

Combining:

\[
W(n)=\Theta(\log n)
\]

An equality recurrence can be written for an exact counting model if the exact number of comparisons per step and rounding rules are fully specified. Yet when only proving the worst-case order, the pair of inequalities above is often easier to present.

## 8. Example: divide-and-conquer algorithm with two subproblems

Consider an algorithm creating two subproblems of size \(n/2\), then combining results with linear work. In the standard model:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

If the combining work has exact operation count \(cn\), this is an equality. If we only know combining work is bounded above and below by positive multiples of n, we can write:

\[
2T(n/2)+c_1n
\leq T(n)\leq
2T(n/2)+c_2n
\]

with \(c_1,c_2>0\).

Both bounding recurrences have solutions of order \(\Theta(n\log n)\). Therefore:

\[
T(n)=\Theta(n\log n)
\]

The two-sided formulation is particularly useful when we do not need the exact number of combining operations, but know it has linear order.

### 8.1. Do not flip the inequality sign arbitrarily

If we know:

\[
T(n)\leq F(n)
\]

and prove \(F(n)=O(g(n))\), we deduce \(T(n)=O(g(n))\).

If we know:

\[
T(n)\geq G(n)
\]

and prove \(G(n)=\Omega(g(n))\), we deduce \(T(n)=\Omega(g(n))\).

Do not reverse direction just to obtain a tight conclusion. To get a lower bound, an independent lower-bound argument is required. To get an upper bound, an independent upper-bound argument is required.

## 9. Solving recurrence inequalities by repeated substitution

Repeated substitution (unrolling) replaces an inequality by the same inequality at smaller sizes, continuing until reaching base conditions.

Consider:

\[
T(n)\leq T(n/2)+c
\]

with \(n\) a power of 2 and \(T(1)\leq d\).

Substituting once:

\[
T(n)\leq T(n/4)+2c
\]

Substituting k times:

\[
T(n)\leq T(n/2^k)+kc
\]

Choosing \(k=\log_2 n\), we obtain:

\[
T(n)\leq T(1)+c\log_2 n
\]

Hence:

\[
T(n)=O(\log n)
\]

Replacing \(\leq\) with \(\geq\), the same unrolling gives a lower bound:

\[
T(n)=\Omega(\log n)
\]

With both sides having positive constants, we conclude \(\Theta(\log n)\).

### 9.1. Repeated substitution with cost growing in n

Consider:

\[
T(n)\leq 2T(n/2)+cn
\]

After k substitutions:

\[
T(n)\leq 2^kT(n/2^k)+kcn
\]

Because at each level the number of subproblems doubles while the size of each subproblem halves, total external cost at a level does not exceed \(cn\). There are \(\Theta(\log n)\) levels, and total leaf cost is \(O(n)\). Therefore:

\[
T(n)=O(n\log n)
\]

To prove the lower bound \(\Omega(n\log n)\), an inequality in the opposite direction with positive linear cost at each level is needed, or a direct argument showing there are \(\Theta(\log n)\) levels each costing at least \(\Omega(n)\).

## 10. Proving by induction and the substitution method

After guessing a bound, we can prove it by induction. With a recurrence inequality, the direction of induction must match.

### 10.1. Proving an upper bound

Suppose:

\[
T(n)\leq 2T(n/2)+cn
\]

Assume n is a power of 2. We want to prove \(T(n)\leq Cn\log_2 n\) for sufficiently large n.

Inductive hypothesis:

\[
T(n/2)\leq C\frac n2\log_2(n/2)
\]

Substitute into the recurrence:

\[
\begin{aligned}
T(n)
&\leq 2C\frac n2\log_2(n/2)+cn\\
&=Cn(\log_2 n-1)+cn\\
&=Cn\log_2 n-(C-c)n
\end{aligned}
\]

Choosing \(C\geq c\), we have:

\[
T(n)\leq Cn\log_2 n
\]

Fix the base case at \(n=2\) (and smaller sizes if needed); for \(n\geq4\), the inductive hypothesis applies to \(n/2\geq2\). Choosing C large enough to cover the base cases gives \(T(n)=O(n\log n)\). Choosing this starting point avoids using the expression \(n\log n\) at \(n=1\), where its value is 0.

### 10.2. Proving a lower bound

Suppose:

\[
T(n)\geq 2T(n/2)+c_1n
\]

with \(c_1>0\) and n a power of 2. To prove \(T(n)\geq C_1n\log_2 n\), use the inductive hypothesis:

\[
T(n/2)\geq C_1\frac n2\log_2(n/2)
\]

It follows that:

\[
\begin{aligned}
T(n)
&\geq C_1n(\log_2 n-1)+c_1n\\
&=C_1n\log_2 n+(c_1-C_1)n
\end{aligned}
\]

Choosing \(C_1\leq c_1\) and compatible with the base conditions yields the lower bound:

\[
T(n)=\Omega(n\log n)
\]

Combining the upper bound and lower bound yields the conclusion \(\Theta(n\log n)\).

### 10.3. Why do constants matter?

In an inductive proof, constants cannot be dropped arbitrarily. A bound of the right asymptotic order may require choosing C large enough for an upper bound or small enough for a lower bound.

If substitution leaves a remainder term with an unwanted sign, adjust the hypothesis by adding a lower-order term, such as:

\[
T(n)\leq Cn\log n-Dn
\]

or choose a more suitable bound form. Do not conclude a proof fails merely because an initial constant choice did not work.

## 11. Using recursion trees for equalities and inequalities

A recursion tree displays the child calls at each level. Each node has a local cost; total cost is the sum of costs of all nodes.

With a recurrence equality:

\[
T(n)=2T(n/2)+cn
\]

each level has total cost exactly \(cn\) in the chosen model. The tree has \(\log_2 n\) internal levels, so total internal cost is \(cn\log_2 n\), plus leaf cost.

With an inequality:

\[
T(n)\leq 2T(n/2)+cn
\]

we know only that actual cost does not exceed the cost described by the upper-bound tree. The total cost of the tree gives an upper bound, not necessarily the actual cost.

Similarly, if:

\[
T(n)\geq 2T(n/2)+c_1n
\]

then the tree describes a minimum amount of work. We can use it to prove a lower bound.

### 11.1. Summing by level

At level i of a halving tree:

- Node count is \(2^i\).
- Size of each node is \(n/2^i\).
- Cost at each node has order \(n/2^i\).

Total level cost:

\[
2^i\cdot c\frac{n}{2^i}=cn
\]

There are \(\Theta(\log n)\) internal levels. Therefore, total cost has order \(n\log n\).

When working with inequalities, replace the equality in the level-cost step with the appropriate inequality sign. Do not use an upper-bound tree to claim actual cost achieves the exact value of the tree.

## 12. The Master theorem and its scope of applicability

The Master theorem is typically used for recurrences of the form:

\[
T(n)=aT(n/b)+f(n)
\]

with assumptions on subproblem count, size-reduction ratio, and non-recursive cost function. In standard versions, \(a\geq1\), \(b>1\), and regularity or growth conditions must hold for each case.

If the recurrence has the asymptotic form:

\[
T(n)=aT(n/b)+\Theta(f(n))
\]

we can apply the appropriate Master theorem case to find the tight order.

If we only have:

\[
T(n)\leq aT(n/b)+cf(n)
\]

then the corresponding upper-bound argument can be used to prove \(O\), if the required conditions hold. We must not take the \(\Theta\) conclusion of an equality recurrence and automatically apply it to a function T bounded only on one side.

Similarly, a lower-bound inequality supports only an \(\Omega\) conclusion.

### 12.1. When the Master theorem is not appropriate

Other methods are needed if:

- Subproblem count is not fixed.
- Subproblem sizes do not share a single ratio.
- There are multiple distinct child sizes that cannot be reduced to the standard form.
- Non-recursive cost fails the conditions of the Master case being used.
- The recurrence reduces by one unit such as \(T(n-1)+f(n)\).
- Only a one-sided inequality is known and the missing side is to be proved.
- Base cases, monotonicity, or rounding have not been handled.

Alternative tools include repeated substitution, recursion trees, induction, summation, and more general recurrence theorems.

## 13. Case where subproblem sizes do not divide evenly

In real programs, n is usually not a power of b. Hence, we may encounter:

\[
T(n)\leq T(\lfloor n/2\rfloor)+c
\]

or:

\[
T(n)\leq 2T(\lceil n/2\rceil)+cn
\]

Rounding should not be ignored arbitrarily in proofs. However, for ordinary asymptotic bounds, floor and ceiling usually only change constants or lower-order terms.

One approach is choosing \(k=\lceil\log_2 n\rceil\). After k halvings via floor or ceiling, subproblem size does not exceed a constant. Thus, the number of levels remains \(O(\log n)\).

If a tight proof is needed, state base conditions for all sizes below a fixed threshold and choose constants large enough to absorb rounding.

## 14. Recurrence inequalities for time and space

Recurrence inequalities are not limited to running time. We can also describe the auxiliary space of a recursive algorithm.

For example, if an algorithm processes one subproblem of size \(n/2\) sequentially and each frame needs a constant amount of memory, stack space may satisfy:

\[
S(n)\leq S(n/2)+c
\]

Repeated substitution gives:

\[
S(n)=O(\log n)
\]

If an algorithm calls two subproblems concurrently or retains the first branch's result while processing the second branch, space may need a different recurrence. Clarify call order and which data remains alive at each moment.

For a divide-and-conquer algorithm processing two branches sequentially, one does not always add the memory of both branches as when adding time. Peak memory depends on the memory regions alive simultaneously, not the total memory ever allocated.

Therefore, when setting up a space recurrence, specify whether the quantity is:

- Peak stack memory.
- Peak auxiliary memory live simultaneously.
- Total allocation volume across the run.
- Output space, if counted toward the requirement.

These quantities can have different recurrences.

## 15. Procedure for choosing and solving the right recurrence type

When analyzing a recursive algorithm, follow this sequence:

1. **Identify the quantity to measure.** Time, comparison count, stack space, auxiliary space, or expected cost.
2. **Identify the analysis case.** Specific input, worst case, best case, average case, or expected case.
3. **List child calls.** Determine the count and size of each subproblem.
4. **Count local cost.** Include data splitting, combining results, condition checks, and state updates.
5. **Choose the appropriate sign.** Use equality when the model describes exactly; use \(\leq\) for upper bounds and \(\geq\) for lower bounds.
6. **Write base conditions.** Never leave a recurrence without initial values.
7. **Solve the recurrence.** Choose repeated substitution, recursion tree, induction, or an appropriate theorem.
8. **Preserve direction of inference.** Upper bounds lead to O; lower bounds lead to \(\Omega\).
9. **Find the missing side.** If \(\Theta\) is needed, prove both sides of the same order.
10. **Verify assumptions.** Re-check rounding, monotonicity, data sizes, and the cost model.

When presenting, state explicitly whether the conclusion is an upper bound, lower bound, or tight bound. A solution can be valid even before \(\Theta\) is established, provided it does not claim more than has been proved.

## 16. Self-check exercises

### Exercise 1: Linear recurrence equality

Given:

\[
T(0)=2,\qquad T(n)=T(n-1)+3
\]

Solve the recurrence.

**Reference answer:**

\[
T(n)=2+3n
\]

Therefore \(T(n)=\Theta(n)\).

### Exercise 2: One-sided upper bound

Given:

\[
T(1)=1,\qquad T(n)\leq T(n-1)+4
\]

What can be concluded?

**Reference answer:** Repeated substitution gives \(T(n)\leq 1+4(n-1)\), so \(T(n)=O(n)\). Insufficient information to conclude \(\Theta(n)\), because a constant function can also satisfy the upper bound.

### Exercise 3: One-sided lower bound

Given:

\[
T(1)=1,\qquad T(n)\geq T(n-1)+2
\]

What can be concluded?

**Reference answer:** Repeated substitution gives \(T(n)\geq 1+2(n-1)\), so \(T(n)=\Omega(n)\). Without an upper bound, \(\Theta(n)\) cannot yet be concluded.

### Exercise 4: Both sides of a recurrence

Given two inequalities:

\[
T(n)\leq T(n-1)+c_2
\]

and:

\[
T(n)\geq T(n-1)+c_1
\]

with \(c_1,c_2>0\) and bounded base condition. What order is concluded?

**Reference answer:** The upper bound gives \(O(n)\), and the lower bound gives \(\Omega(n)\). Combining yields \(T(n)=\Theta(n)\).

### Exercise 5: Halving recurrence

Given:

\[
T(1)=1,\qquad T(n)=2T(n/2)+n
\]

with n a power of 2. Solve by repeated substitution.

**Reference answer:** After k levels:

\[
T(n)=2^kT(n/2^k)+kn
\]

Choosing \(k=\log_2 n\) yields \(T(n)=n+n\log_2 n=\Theta(n\log n)\).

### Exercise 6: Halving inequality

Given:

\[
T(n)\leq 2T(n/2)+cn
\]

Can \(\Theta(n\log n)\) be concluded?

**Reference answer:** No. We can only conclude \(O(n\log n)\) from the upper bound. A matching lower bound is also needed to conclude \(\Theta(n\log n)\).

### Exercise 7: Distinguishing time and space

An algorithm calls two subproblems of size n/2 sequentially. Time sums the costs of the two branches, but does peak memory necessarily equal the sum of the memories of both branches?

**Reference answer:** No. If the first branch finishes and releases its memory before the second branch runs, peak memory may consist only of the current frame, retained data, and one child branch's memory. One must model concurrently live memory.

### Exercise 8: Choosing the inequality sign

An algorithm makes at most three child calls, each of size not exceeding n/2, and local cost does not exceed cn. What kind of recurrence should be set up for the worst-case bound?

**Reference answer:** An upper bound can be set up of the form:

\[
W(n)\leq 3W(\lceil n/2\rceil)+cn
\]

along with base conditions. This is an upper bound; it cannot be treated as an equality if the algorithm does not always spawn all three subproblems of maximum size.

## 17. Takeaways

A recurrence equality describes cost under an exact model or a clearly stated asymptotic description. A recurrence inequality provides only one side of the relationship: \(\leq\) supports proving an upper bound \(O\), whereas \(\geq\) supports proving a lower bound \(\Omega\). One side is not enough to conclude a tight bound \(\Theta\).

Determine accurately the quantity being measured, the analysis case, subproblem count and sizes, local cost, and base conditions before setting up the recurrence. When solving, preserve inequality direction, handle constants and rounding, and obtain the missing side if \(\Theta\) is needed.
