# Objective value conditions for meaningful approximation ratios

In approximation algorithm analysis, we typically compare the value of a solution produced by an algorithm with the optimal value. For minimization problems, an algorithm may be called an \(\alpha\)-approximation if its cost does not exceed \(\alpha\) times the optimal cost. For maximization problems, we usually require the benefit to achieve at least \(1/\alpha\) of the optimal value.

Ratio-based comparison is intuitive, but it is only meaningful when objective values satisfy appropriate conditions. If the optimal value is 0, division by OPT is undefined. If the optimal value is negative, the direction of the inequality and the "better" meaning of the ratio can be inverted. Even when all values are positive, adding an arbitrary constant to the objective function can change the ratio dramatically even though the ordering of solutions does not change.

Therefore, before claiming that an algorithm has approximation ratio \(\alpha\), one must check the range of the objective function, the sign of OPT, the case where OPT equals 0, and the meaning of the zero baseline. If a multiplicative ratio is unsuitable, we can use additive error, a mixed guarantee, or a relative scale with a well-defined denominator.

This lesson establishes conditions for approximation ratios in minimization and maximization problems, analyzes zero or negative objective cases, explains sensitivity to shifting the objective function, and builds alternative evaluation methods through numerical examples.

## 1. Learning objectives

After this lesson, you can:

- Define approximation ratios for minimization and maximization problems.
- Explain why the condition \(\mathrm{OPT}>0\) is usually needed for multiplicative guarantees.
- Recognize issues when the optimal value is 0 or negative.
- Distinguish scaling the objective function by a constant from adding a constant.
- Explain why shifting an objective function can change the ratio without changing optimal solutions.
- Choose additive error when multiplicative ratios are unsuitable.
- Use mixed multiplicative–additive guarantees.
- Distinguish a ratio relative to OPT from a relative error relative to a reference target.
- Analyze problems whose objective values are net benefit or costs with a fixed baseline.
- Check conditions for an \(\alpha\)-approximation claim to be meaningful.
- Understand the relationship between objective value conditions and approximation schemes.

## 2. Objective values and optimal solutions

### 2.1. Objective function

An optimization problem can be described by:

- An input set \(I\).
- A feasible solution set \(\mathcal{F}(I)\).
- An objective function \(f_I(x)\) for each feasible solution x.
- A minimization or maximization rule.

For a minimization problem:

\[
\mathrm{OPT}(I)=\min_{x\in\mathcal{F}(I)}f_I(x).
\]

For a maximization problem:

\[
\mathrm{OPT}(I)=\max_{x\in\mathcal{F}(I)}f_I(x).
\]

Let OPT denote the objective value of an optimal solution, and \(x^*\) a solution achieving that value. One must distinguish an optimal solution from the optimal value: multiple different solutions may achieve the same OPT value.

### 2.2. Algorithm value

Let A be an approximation algorithm and \(x_A\) be the solution it returns. The algorithm's value is:

\[
A(I)=f_I(x_A).
\]

If A always returns a feasible solution, then value A must be compared with OPT on the same input and the same objective function.

For a minimization problem:

\[
A(I)\ge\mathrm{OPT}(I).
\]

For a maximization problem:

\[
A(I)\le\mathrm{OPT}(I).
\]

These two relationships follow from the definition of optimality. They are the basis for constructing approximation ratios.

### 2.3. Feasibility cannot be ignored

An algorithm cannot be called a good approximation merely because its numerical value looks good. The solution must satisfy all constraints of the problem.

For example, in the shortest path problem, a path with very small total weight that traverses a non-existent edge is not a feasible solution. In the knapsack problem, a set of items exceeding capacity cannot be used to claim high benefit.

Approximation analysis compares feasible solutions of the same problem.

## 3. Approximation ratio for minimization problems

### 3.1. Definition

For a minimization problem with:

\[
0<\mathrm{OPT}(I),
\]

the ratio of algorithm A on input I is:

\[
R_A(I)=\frac{A(I)}{\mathrm{OPT}(I)}.
\]

Because \(A(I)\ge\mathrm{OPT}(I)>0\), we have:

\[
R_A(I)\ge1.
\]

Algorithm A is an \(\alpha\)-approximation if for all valid inputs in the considered class:

\[
\boxed{
A(I)\le\alpha\cdot\mathrm{OPT}(I)
}
\]

or equivalently:

\[
\boxed{
\sup_I\frac{A(I)}{\mathrm{OPT}(I)}\le\alpha.
}
\]

The factor \(\alpha\ge1\). The closer the value is to 1, the tighter the guarantee.

### 3.2. Example

Suppose the optimal cost is 80 and the algorithm returns a solution with cost 92:

\[
R_A=\frac{92}{80}=1.15.
\]

On this input, the algorithm costs 15% more than the optimum.

If it is proved for all inputs that:

\[
A(I)\le1.2\mathrm{OPT}(I),
\]

then A is a 1.2-approximation algorithm. A measurement on a single input only tells the ratio for that input, and does not prove the guarantee for all inputs.

### 3.3. Relative error

For a minimization problem with positive OPT, the relative error compared to the optimum is:

\[
E_{\mathrm{rel}}
=
\frac{A(I)-\mathrm{OPT}(I)}{\mathrm{OPT}(I)}
=
R_A(I)-1.
\]

If A is an \(\alpha\)-approximation, then:

\[
E_{\mathrm{rel}}\le\alpha-1.
\]

For example, \(\alpha=1.1\) corresponds to exceeding the optimal cost by at most 10%.

Distinguish this relative error from absolute error:

\[
E_{\mathrm{abs}}=A(I)-\mathrm{OPT}(I).
\]

Absolute error measures the difference in the units of the objective function; relative error measures the difference relative to the scale of OPT.

## 4. Approximation ratio for maximization problems

### 4.1. Definition

For a maximization problem, a feasible solution satisfies:

\[
A(I)\le\mathrm{OPT}(I).
\]

If:

\[
0<A(I)\le\mathrm{OPT}(I),
\]

a common convention is to define the ratio:

\[
R_A(I)=\frac{\mathrm{OPT}(I)}{A(I)}\ge1.
\]

Algorithm A is an \(\alpha\)-approximation if:

\[
\boxed{
A(I)\ge\frac{\mathrm{OPT}(I)}{\alpha}
}
\]

for all inputs in the guaranteed domain.

If \(\mathrm{OPT}(I)>0\) but A returns a value of 0, the inequality \(A(I)\ge\mathrm{OPT}(I)/\alpha\) cannot hold for any finite \(\alpha\). Therefore, the condition \(A(I)>0\) in this ratio definition must also be guaranteed, not only the positivity of OPT.

### 4.2. Example

Suppose the optimal benefit is 120 and the algorithm achieves benefit 100:

\[
R_A=\frac{120}{100}=1.2.
\]

The algorithm achieves:

\[
\frac{100}{120}=\frac56
\]

of the optimal benefit, or about 83.33%.

If it is proved that:

\[
A(I)\ge\frac{\mathrm{OPT}(I)}{1.25},
\]

then A is a 1.25-approximation algorithm under this convention.

### 4.3. Ratio conventions must be stated clearly

Some texts use \(A(I)/\mathrm{OPT}(I)\le1\) for maximization problems, calling that value the achieved ratio. This notation is usable, but should not be mixed with the convention where the ratio is always at least 1.

When reporting results, write the guarantee inequality directly. For example:

\[
A(I)\ge\mathrm{OPT}(I)/\alpha
\]

is clearer than merely writing "ratio 1.2".

## 5. Why is positive OPT needed?

### 5.1. Division requires a nonzero denominator

The approximation ratio uses OPT as the denominator. Thus, the minimum condition for division to be defined is:

\[
\mathrm{OPT}(I)\ne0.
\]

However, to interpret the approximation factor according to the usual ordering, we usually need the stronger condition:

\[
\boxed{\mathrm{OPT}(I)>0.}
\]

The positivity condition ensures that the ratio for a minimization or maximization problem has the expected direction and ordering.

### 5.2. OPT equals 0

Suppose a minimization problem has:

\[
\mathrm{OPT}(I)=0
\]

but the algorithm returns a solution with cost:

\[
A(I)=5.
\]

The ratio:

\[
\frac{5}{0}
\]

is undefined.

If writing a multiplicative guarantee:

\[
A(I)\le\alpha\mathrm{OPT}(I),
\]

then on this input we must have:

\[
A(I)\le0.
\]

That forces the algorithm to return the exact value 0. A pure multiplicative guarantee allows no positive deviation, however small, on an input with OPT equal to 0.

### 5.3. OPT equal to 0 is not necessarily a flaw in the problem

Some problems naturally have cases where the optimum equals 0.

Examples:

- A path from a vertex to itself has length 0.
- A problem minimizing the number of operations may require zero operations.
- A loss function may be 0 when predictions match exactly.
- A benefit maximization problem may have no feasible positive benefit.

One should not exclude these cases from analysis merely to make the ratio look nicer, unless the problem's input domain is explicitly defined to exclude them.

### 5.4. How to handle inputs with OPT equal to 0

One can choose among the following approaches:

1. Prove that the algorithm detects and returns an optimal solution on all OPT = 0 cases.
2. State the multiplicative guarantee only on the class of inputs with positive OPT, while stating how the remaining class is handled.
3. Use additive error or a mixed guarantee to cover the OPT = 0 case as well.
4. Use another relative scale with a positive denominator meaningful to the problem.

The choice depends on the research objective. Edge cases should not be silently dropped.

## 6. Why does negative OPT destroy the usual meaning of the ratio?

### 6.1. The ratio can invert the ordering

Consider a minimization problem with two solutions:

\[
\mathrm{OPT}=-10,\qquad A=-8.
\]

Since \(-10<-8\), the optimal solution is better than A. Yet the ratio is:

\[
\frac{A}{\mathrm{OPT}}
=
\frac{-8}{-10}=0.8.
\]

The ratio is less than 1, even though the algorithm has a larger cost than the optimal solution. This contradicts the usual interpretation of an approximation ratio in minimization problems.

### 6.2. Maximization problems also run into trouble

Consider a maximization problem with:

\[
\mathrm{OPT}=-8,\qquad A=-10.
\]

A is worse than OPT because \(-10<-8\). Yet:

\[
\frac{\mathrm{OPT}}{A}
=
\frac{-8}{-10}=0.8.
\]

Once again, a ratio less than 1 cannot be interpreted as a standard approximation factor.

### 6.3. Net values can often be negative

Problems involving net profit, net utility, or scores after deducting penalties can take negative values.

For example:

\[
\text{net benefit}
=
\text{revenue}
-
\text{cost}
-
\text{penalty}.
\]

If every option loses money, OPT remains negative. Then, a direct multiplicative guarantee on net benefit may be unsuitable.

One can separate revenue and cost, use an equivalent cost objective with a sensible lower bound, or use an additive guarantee. One must ensure the transformation preserves the true meaning of the problem.

## 7. Shifting the objective function changes the ratio

### 7.1. Adding a constant does not change optimal solutions

Suppose every feasible solution has value:

\[
f'(x)=f(x)+C
\]

for the same constant C.

The ordering among solutions does not change:

\[
f(x_1)\le f(x_2)
\iff
f'(x_1)\le f'(x_2).
\]

Therefore, the optimal solutions remain unchanged.

### 7.2. Yet the ratio can change

Suppose:

\[
\mathrm{OPT}=10,\qquad A=20.
\]

Original ratio:

\[
\frac{A}{\mathrm{OPT}}=2.
\]

Add 1000 to all objective values:

\[
\mathrm{OPT}'=1010,\qquad A'=1020.
\]

New ratio:

\[
\frac{A'}{\mathrm{OPT}'}
=
\frac{1020}{1010}
\approx1.0099.
\]

The optimal solution and the solution produced by the algorithm did not change, yet the ratio changed from 2 down to nearly 1.

Hence, the approximation ratio depends on the zero baseline of the objective function. One cannot arbitrarily add a constant to make the ratio look nicer and then claim the algorithm has a better guarantee.

### 7.3. What about multiplying by a positive constant?

If the entire objective function is multiplied by \(\lambda>0\):

\[
f'(x)=\lambda f(x),
\]

then:

\[
\frac{\lambda A}{\lambda\mathrm{OPT}}
=
\frac{A}{\mathrm{OPT}}.
\]

The ratio does not change.

This shows that a multiplicative ratio is invariant to changing units by a positive factor, but not invariant to adding a fixed baseline amount.

### 7.4. Example of a cost with a baseline part

Suppose a system has total cost consisting of:

\[
\text{Total cost}
=
\text{fixed baseline cost}
+
\text{processing cost}.
\]

Two algorithms have processing costs of 10 and 20 respectively. If both include 1000 units of baseline cost, the total ratio is only about 1.01 even though the second algorithm's processing part costs twice as much.

If the research goal is to compare processing efficiency, one must measure the processing cost part or clearly explain why the baseline cost belongs in the objective function. The zero baseline must reflect a meaningful quantity, not merely an algebraic choice.

## 8. Additive error when ratios are unsuitable

### 8.1. Definition

For a minimization problem, the additive error of an algorithm is:

\[
E_{\mathrm{add}}(I)
=
A(I)-\mathrm{OPT}(I).
\]

An additive error guarantee has the form:

\[
\boxed{
A(I)\le\mathrm{OPT}(I)+\varepsilon.
}
\]

Here \(\varepsilon\ge0\) is an absolute threshold in the units of the objective function.

For a maximization problem:

\[
A(I)\ge\mathrm{OPT}(I)-\varepsilon.
\]

### 8.2. When is additive error useful?

Additive error is suitable when:

- OPT can be 0.
- Objective values can be negative.
- The quantity has a meaningful absolute unit.
- The application cares that the difference does not exceed a specific threshold.
- There is no natural positive baseline to divide by.

For example, a scheduling algorithm may guarantee that completion time exceeds the optimum by at most 2 milliseconds. If a 2-millisecond tolerance is a meaningful operational requirement, an additive guarantee is appropriate.

### 8.3. Limitations

A fixed additive error can be too loose for large inputs and too tight for small inputs.

For example, an error of 5 units is significant if OPT equals 10, but almost negligible if OPT equals 1,000,000.

Therefore, units and threshold \(\varepsilon\) must be chosen according to application requirements.

## 9. Mixed multiplicative and additive guarantees

### 9.1. Mixed form

To cover both small or zero OPT and large OPT, one can use:

\[
\boxed{
A(I)\le\alpha\mathrm{OPT}(I)+\beta
}
\]

for minimization problems, with \(\alpha\ge1\), \(\beta\ge0\).

For maximization problems, a corresponding form is:

\[
A(I)\ge\frac{\mathrm{OPT}(I)}{\alpha}-\beta.
\]

The additive constant handles fixed costs; the multiplicative factor controls the cost component that scales with OPT.

### 9.2. Example

Suppose a minimization algorithm satisfies:

\[
A(I)\le1.1\mathrm{OPT}(I)+3.
\]

If OPT is 0, the algorithm cost does not exceed 3. If OPT is 100, the cost does not exceed 113. If OPT is 10,000, the cost does not exceed 11,003.

This guarantee is meaningful across both small and large OPT regions, though one still needs to check whether 3 additive units and factor 1.1 match the application units.

### 9.3. When does it reduce to a multiplicative guarantee?

If it is known that all inputs in the considered domain satisfy:

\[
\mathrm{OPT}(I)\ge L>0,
\]

then:

\[
\alpha\mathrm{OPT}(I)+\beta
\le
\left(\alpha+\frac{\beta}{L}\right)\mathrm{OPT}(I).
\]

Thus, the mixed guarantee implies a multiplicative guarantee with factor:

\[
\alpha'=\alpha+\frac{\beta}{L}.
\]

The positive lower bound L must be proved for the entire input class. If L depends on the input and can approach 0, the factor \(\alpha'\) may be unbounded.

## 10. Using a relative scale with a denominator other than OPT

Sometimes OPT can be 0 yet the application still has an appropriate positive scale.

Let \(B(I)>0\) be a reference quantity, such as:

- Input size.
- Sum of absolute weights of the data.
- A declared budget or tolerance.
- A positive upper bound on the objective scale.
- A meaningful physical standard.

We can define the normalized error:

\[
E_{\mathrm{norm}}(I)
=
\frac{|A(I)-\mathrm{OPT}(I)|}{B(I)}.
\]

If it is proved that:

\[
E_{\mathrm{norm}}(I)\le\varepsilon,
\]

then the deviation does not exceed \(\varepsilon\) times the reference scale.

### 10.1. Choosing a meaningful B

B must not be chosen arbitrarily just to make the error look smaller. It must be tied to the scale or requirements of the problem and defined before evaluating the algorithm.

For example, when summing real numbers, using:

\[
B=\sum_i|x_i|
\]

can be appropriate for normalizing error, provided B is positive. If all \(x_i=0\), B is 0 and must be handled separately.

### 10.2. Distinguishing from the approximation ratio

The ratio A/OPT measures quality relative to the optimal value. Normalized error relative to B measures deviation on another scale.

The two quantities can complement each other, but cannot replace one another without changing the interpretation.

## 11. Objectives that can be negative: re-choosing the representation

### 11.1. Using an equivalent non-negative objective function

If a problem has a natural non-negative cost quantity, one can optimize that quantity instead of negative net benefit.

For example, instead of maximizing net profit that could be negative, the problem can be modeled as minimizing total cost if the two objectives are genuinely equivalent over the same set of plans.

However, one must check whether the transformation preserves the ordering of solutions and the meaning of the objective.

### 11.2. Shifting by a known lower bound

Suppose there is a common lower bound:

\[
f(x)\ge L
\]

for all feasible solutions. One can define:

\[
g(x)=f(x)-L.
\]

Then \(g(x)\ge0\). However, a ratio on g measures the excess over lower bound L, not the ratio on f.

If \(f(x)\) is net benefit, subtracting L can yield a non-negative quantity, but changes the economic meaning of the approximation factor. One must state the baseline L clearly and explain why distance to L is an appropriate quantity.

### 11.3. Do not use arbitrary shifts

If a large enough C is chosen so that \(f(x)+C>0\), the new ratio depends on C. As C grows, every ratio can approach 1.

Therefore, a shift may only be used when C has a meaning determined by the model, not as an arbitrary constant chosen to improve the numbers.

## 12. Approximation ratios and approximation schemes

### 12.1. PTAS

A polynomial-time approximation scheme (PTAS) takes parameter \(\varepsilon>0\) and produces a solution:

- For minimization problems:

\[
A_\varepsilon(I)\le(1+\varepsilon)\mathrm{OPT}(I).
\]

- For maximization problems:

\[
A_\varepsilon(I)\ge
(1-\varepsilon)\mathrm{OPT}(I).
\]

For a fixed \(0<\varepsilon<1\), the runtime is polynomial in the input size. The runtime may grow very fast as \(\varepsilon\) decreases.

These multiplicative guarantees typically assume the optimal value lies in an appropriate positive domain or that OPT = 0 cases are handled separately.

### 12.2. FPTAS

A fully polynomial-time approximation scheme (FPTAS) has runtime polynomial in both the input size and \(1/\varepsilon\).

FPTAS often relies on scaling or rounding objective values, so conditions on sign, integer domain, and objective scale are very important.

One cannot deduce an FPTAS merely from the existence of an algorithm with a good approximation ratio. One must prove the runtime in both parameters.

### 12.3. Relative error and approximation factor

For a minimization problem, the guarantee:

\[
A_\varepsilon\le(1+\varepsilon)OPT
\]

is equivalent to:

\[
\frac{A_\varepsilon-OPT}{OPT}\le\varepsilon
\]

when OPT is positive.

Therefore, the parameter \(\varepsilon\) is a bound on the relative error compared to the optimum. If OPT equals 0, the relative expression is no longer defined and must be handled separately.

## 13. Checking conditions before publishing a ratio

Before writing "the algorithm has approximation factor \(\alpha\)", check:

| Question | Condition or action |
|---|---|
| Is this a minimization or maximization problem? | State the optimization direction clearly |
| Does A always return a feasible solution? | Prove or verify |
| Is OPT always positive? | If not, separate the OPT = 0 case |
| Can the objective function be negative? | If yes, reconsider the guarantee form |
| Does the zero baseline have a natural meaning? | Avoid arbitrary shifts |
| Is there a fixed baseline cost? | Consider separating the baseline or using a mixed guarantee |
| Do all inputs share the same units and objective function? | Ensure consistent comparison |
| Is there an additive constant? | State clearly that it is independent of input |
| Is the ratio a worst-case guarantee or empirical result? | Distinguish proof and measurement |

### 13.1. Case where OPT is positive but approaches 0

Merely knowing OPT is positive on each individual input may not suffice to guarantee a finite multiplicative factor without a uniform positive lower bound.

For example, if:

\[
\mathrm{OPT}(I_n)=1/n
\]

and the algorithm has a fixed additive error of 1, then:

\[
\frac{A(I_n)}{\mathrm{OPT}(I_n)}
\]

can grow with n.

Therefore, one must distinguish:

- OPT positive on each input.
- OPT bounded below by a positive constant independent of the input.
- Algorithm error decreasing at the same rate as OPT.

The second condition is particularly useful when converting a mixed guarantee into a multiplicative guarantee.

## 14. Comprehensive example: comparing two algorithms

Suppose a minimization problem has three groups of inputs.

| Input | OPT | Algorithm A | Ratio A/OPT |
|---|---:|---:|---:|
| \(I_1\) | 100 | 110 | 1.10 |
| \(I_2\) | 10 | 13 | 1.30 |
| \(I_3\) | 0 | 2 | Undefined |

On the two inputs with positive OPT, the ratios are 1.10 and 1.30 respectively. Yet on \(I_3\), A has an additive deviation of 2 compared to the optimum.

One cannot conclude that A is a 1.3-approximation over the entire input class from just the first two ratios. One needs to:

- Prove that A returns the exact value 0 when OPT is 0; or
- State the multiplicative guarantee only for the positive-OPT class and add a separate guarantee for the OPT = 0 class; or
- Prove a mixed guarantee over the entire class.

Suppose we prove:

\[
A(I)\le1.3OPT(I)+2.
\]

Then:

- For \(I_1\): upper bound is 132, A equals 110.
- For \(I_2\): upper bound is 15, A equals 13.
- For \(I_3\): upper bound is 2, A equals 2.

The mixed guarantee describes all three cases.

## 15. Example with net benefit objective

Suppose a system chooses a plan with revenue R and cost C. The goal is to maximize net benefit:

\[
U=R-C.
\]

There are three feasible plans:

| Plan | Revenue | Cost | Net benefit |
|---|---:|---:|---:|
| X | 100 | 120 | -20 |
| Y | 150 | 160 | -10 |
| Z | 80 | 100 | -20 |

OPT is -10 at plan Y. If the algorithm chooses X, the benefit is -20.

The ratio commonly used for maximization:

\[
\frac{OPT}{A}
=
\frac{-10}{-20}=0.5.
\]

A ratio less than 1 cannot be interpreted as a standard maximization approximation factor. Moreover, shifting all net benefits by a fixed amount can change the ratio even though the optimal plan remains Y.

In this case, one can:

- Report the absolute benefit error: \(OPT-A=10\).
- Separate revenue and cost if the business objective allows.
- Use a well-defined meaningful positive benefit scale.
- State an additive guarantee instead of a multiplicative guarantee.

## 16. Procedure for choosing an approximation metric

A practical procedure:

**Step 1: Identify the original objective function.**

Write the exact quantity to be minimized or maximized.

**Step 2: Determine the value domain.**

Prove whether objective values can be positive, 0, or negative.

**Step 3: Determine the meaning of the zero baseline.**

Check whether 0 represents "zero cost", "zero benefit", or another meaningful state.

**Step 4: Check whether division by OPT is valid.**

If OPT can be 0 or negative, do not use a multiplicative ratio mechanically.

**Step 5: Identify units and baseline component.**

Separate fixed amounts if the research goal only cares about variable processing cost; do so only when appropriate for the problem.

**Step 6: Choose the guarantee form.**

Choose multiplicative ratio, additive error, normalized error, or mixed guarantee.

**Step 7: State the input domain.**

If the multiplicative guarantee holds only when OPT is positive, define that input class precisely and handle the remaining cases.

**Step 8: Prove across all inputs.**

Do not infer a worst-case guarantee from a few empirical examples.

**Step 9: Report boundary cases.**

Include OPT equal to 0, OPT near 0, negative values, and the case where no feasible solution exists.

## 17. Common mistakes

- **Dividing by OPT without checking OPT ≠ 0.** Division may be undefined.
- **Assuming positive OPT is an unimportant formality.** The sign of OPT determines the direction and meaning of the ratio.
- **Using ratios with negative values.** The ratio can be less than 1 even when the solution is worse than optimal.
- **Ignoring the OPT = 0 case.** A pure multiplicative guarantee can force the algorithm to be exact in that case.
- **Adding a constant to make the ratio look nicer.** Shifting changes the factor without changing optimal solutions.
- **Confusing unit scaling with shifting.** Multiplying the objective function by a positive constant preserves the ratio; adding a constant does not.
- **Using additive error without stating units.** An absolute threshold must be tied to actual units and tolerances.
- **Using a multiplicative factor on a class where OPT approaches 0.** Small additive errors can still yield huge ratios.
- **Confusing net benefit with revenue.** The two objective functions can have different sign domains.
- **Ignoring feasibility.** A good objective value cannot rescue a solution that violates constraints.
- **Equating empirical results with approximation guarantees.** Ratios measured on a few inputs do not prove bounds for all inputs.
- **Not stating the convention for maximization problems.** One must write the explicit inequality.

## 18. Self-check exercises

### Exercise 1: Minimization ratio

A minimization problem has OPT = 50 and an algorithm returns cost 60. What are the ratio and relative error?

**Solution.**

\[
R=\frac{60}{50}=1.2,
\qquad
E_{\mathrm{rel}}=1.2-1=0.2.
\]

The ratio is 1.2 and the relative error is 20%.

### Exercise 2: Maximization

OPT = 200, and an algorithm achieves 160. What is the approximation factor under the \(\mathrm{OPT}/A\) convention?

**Solution.**

\[
R=\frac{200}{160}=1.25.
\]

The algorithm achieves 80% of the optimal value and is a 1.25-approximation on this input.

### Exercise 3: OPT equals 0

A minimization problem has OPT = 0, and an algorithm returns cost 0.01. Can the ratio be computed?

**Solution.** No. \(0.01/0\) is undefined. One can report an additive error of 0.01 or handle the OPT = 0 case separately.

### Exercise 4: Negative objective

In a minimization problem, OPT = -12 and A = -9. Why is A/OPT not a standard approximation ratio?

**Solution.** A is worse than OPT because -9 is greater than -12, yet A/OPT = 0.75 is less than 1. The ratio reverses the good/bad meaning.

### Exercise 5: Shifting the objective

OPT = 20, A = 30. After adding 100 to all objective values, how does the ratio change?

**Solution.**

Initially:

\[
30/20=1.5.
\]

After shifting:

\[
130/120\approx1.0833.
\]

The optimal solution does not change, yet the ratio changes.

### Exercise 6: Changing units

If all objective values are multiplied by 1000, does the ratio A/OPT change?

**Solution.** No, because:

\[
\frac{1000A}{1000OPT}=\frac{A}{OPT}.
\]

### Exercise 7: Mixed guarantee

A minimization algorithm satisfies:

\[
A\le1.2OPT+4.
\]

If OPT = 10, what is the upper bound for A?

**Solution.**

\[
A\le1.2\cdot10+4=16.
\]

### Exercise 8: Converting to a multiplicative guarantee

Suppose \(A\le1.1OPT+2\) and all inputs satisfy OPT ≥ 10. What multiplicative factor can be deduced?

**Solution.**

\[
2\le0.2OPT.
\]

Therefore:

\[
A\le1.1OPT+0.2OPT=1.3OPT.
\]

The multiplicative factor is 1.3.

### Exercise 9: Normalized error

An absolute error is 5 and the reference scale is B = 200. What is the normalized error?

**Solution.**

\[
E_{\mathrm{norm}}=5/200=0.025.
\]

That is 2.5% of the reference scale.

### Exercise 10: Choosing a metric

A net benefit maximization problem can yield negative OPT. What should be done before publishing an approximation factor?

**Solution.** Check the sign domain of the objective function and the meaning of the zero baseline. Then choose an additive guarantee, a meaningful positive scale, or an appropriate equivalent objective; do not directly apply standard multiplicative ratios on negative values.

## 19. Conclusion

Approximation ratios are only meaningful when objective values and the zero baseline satisfy appropriate conditions. For minimization problems, we usually require \(\mathrm{OPT}>0\) to use \(A/OPT\). For maximization problems, we usually require both optimal and algorithm values to be positive to use \(OPT/A\). When OPT is 0, division is undefined; when OPT is negative, the ratio can invert the interpretation of good and bad.

Multiplying the objective function by a positive constant preserves the ratio, whereas adding a constant can alter the ratio even though optimal solutions remain unchanged. This makes the zero baseline a meaningful part of the model, not an arbitrary presentation detail.

When positivity is not guaranteed, one can use additive error, normalized error under a meaningful positive scale, or a mixed guarantee:

\[
A(I)\le\alpha OPT(I)+\beta.
\]

A sound approximation claim must explicitly state the objective function, value domain, ratio convention, boundary cases, and input scope. Before computing a ratio, check OPT; before transforming an objective function, check the meaning of the zero baseline.
