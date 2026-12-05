# Distinguishing solution approximation, numerical approximation, and cost-function approximation

In algorithm analysis, the word "approximation" can refer to very different objects. An algorithm may return a suboptimal solution; a numerical computation may only approximately represent a mathematical value; or the model used to evaluate plans may merely be an approximate cost function compared to the true cost. These three situations cannot share a single error metric.

Properly distinguishing the object being approximated helps us set accurate guarantees: whether the solution is feasible and how far it is from optimal; how much a numerical value deviates from the mathematical value; or how severely a surrogate cost function can distort the ordering of choices. A practical system often encounters all three layers simultaneously, so each error source must be tracked separately before combining them.

This lesson belongs to the **Error and Approximation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. These aspects connect directly to choosing approximation algorithms, evaluating numerical error, and building usable cost models.

## 1. Three different questions

Suppose a system needs to choose a plan \(x\) to minimize cost. There are three questions:

1. **Solution approximation:** Is the plan found by the algorithm close to the optimal plan under the defined objective function?
2. **Numerical approximation:** Is the value computed by the computer close to the exact mathematical value of the expression?
3. **Cost-function approximation:** Is the cost function used to evaluate plans close to the true cost function we actually care about?

The three objects can be denoted separately:

- \(x^*\): an optimal solution to the original problem.
- \(\hat x\): the solution returned by the algorithm.
- \(f(x)\): the true cost function or defined objective function.
- \(\tilde f(x)\): a surrogate, simulated, or approximate cost function approximating \(f(x)\).
- \(\widehat{f(x)}\): the numerical value computed by the program to represent \(f(x)\).

Hat notation alone does not reveal the type of approximation. One must identify the object clearly: \(\hat x\) is a plan; \(\tilde f\) is a function; and \(\widehat{f(x)}\) is an approximately computed numerical value.

| Approximation type | Object approximated | Main question | Common metrics |
|---|---|---|---|
| Solution approximation | Optimal solution \(x^*\) | How good is the found plan? | Approximation ratio, regret, objective error |
| Numerical approximation | Mathematical value \(f(x)\) | How much does computation deviate? | Absolute error, relative error, residual |
| Cost-function approximation | Function \(f\) | Does the surrogate describe cost well? | Uniform error, average error, order preservation |

A solution approximation ratio does not prove numerical computation is exact. Exact numerical computation also does not prove the cost function models the real world accurately. Similarly, an approximate cost function does not automatically guarantee the algorithm finds a good solution for that function.

## 2. Basic optimization model

Consider the minimization problem:

\[
x^*\in\arg\min_{x\in\mathcal F} f(x),
\qquad
OPT=f(x^*)=\min_{x\in\mathcal F}f(x),
\]

where \(\mathcal F\) is the feasible solution set and \(f\) is the objective function.

An algorithm may produce \(\hat x\). If \(\hat x\in\mathcal F\), it is a feasible solution. Otherwise, even if \(f(\hat x)\) is small, we do not yet have a valid solution to the original problem.

If the program uses a surrogate function \(\tilde f\), it may solve:

\[
\tilde x\in\arg\min_{x\in\mathcal F}\tilde f(x).
\]

Afterward, the evaluated value may in turn be computed in finite arithmetic:

\[
\widehat{f(\tilde x)}.
\]

Thus a workflow can have three gaps:

- Gap from the algorithm not optimizing completely with respect to the function used.
- Gap between the function used and the true objective function.
- Error when representing and computing values on a machine.

Analysis must indicate where each gap is measured, what assumptions it rests on, and by what formulas it can add or multiply with other gaps.

## 3. Solution approximation: finding a near-optimal plan

Solution approximation arises when an optimization problem is hard to solve exactly or when we want fast solutions within a limited time, memory, or I/O budget.

The algorithm returns a plan \(\hat x\) in the feasible set and we compare its objective value with \(OPT\).

For minimization problems, an algorithm has a factor-\(\rho\ge1\) approximation guarantee if:

\[
f(\hat x)\le\rho\cdot OPT
\]

for all inputs within the theorem's scope.

For maximization problems, a commonly used equivalent convention is:

\[
f(\hat x)\ge\frac{OPT}{\rho}.
\]

This is a guarantee on plan quality under the chosen objective function. It does not say the coordinates of \(\hat x\) are close to those of \(x^*\), nor does it say computing \(f(\hat x)\) has no numerical error.

## 4. Solution error can be measured by objective value

For minimization problems, the absolute objective error of a solution is:

\[
E_{\mathrm{sol}}=f(\hat x)-OPT\ge0.
\]

If \(OPT>0\), relative error can be defined as:

\[
e_{\mathrm{sol}}=\frac{f(\hat x)-OPT}{OPT}.
\]

However, \(OPT\) is often unknown. When a lower bound \(LB\le OPT\) and a feasible solution of cost \(U=f(\hat x)\) are available, we have:

\[
0\le E_{\mathrm{sol}}\le U-LB.
\]

If \(LB>0\):

\[
\frac{U-OPT}{OPT}\le\frac{U-LB}{LB}.
\]

This certification interval allows evaluating a solution without knowing the exact optimum. The lower bound must be proved valid; an empirical estimate does not automatically create a guarantee.

## 5. Solution approximation is not necessarily geometrically close

A solution may have an objective value close to optimal yet be far from the optimal solution in coordinates or structure.

For example, the function:

\[
f(x)=(x^2-1)^2
\]

has two optimal solutions \(x=-1\) and \(x=1\). If an algorithm returns \(x=0.999\), it is close to one optimal solution. Yet in problems with multiple discrete optimal solutions, two plans very different in structure can still have the same objective value.

Conversely, two plans close in coordinates are not necessarily close in objective value if the objective function changes very rapidly or the problem has sensitive constraints.

Therefore, when saying "near-optimal solution", one must usually clarify whether referring to:

- Distance in solution space.
- Difference in objective value.
- Ratio relative to optimal value.
- Constraint violation level.

In combinatorial approximation algorithms, guarantees usually speak about objective values and feasibility, not geometric distance between solution structures.

## 6. Example: solution approximation for Vertex Cover

Given an undirected graph \(G=(V,E)\). The Vertex Cover problem asks to select a set \(C\subseteq V\) such that each edge has at least one endpoint in \(C\), while minimizing \(|C|\).

A simple algorithm:

1. Pick an uncovered edge.
2. Add both endpoints of the edge to \(C\).
3. Remove from consideration all edges already covered.
4. Repeat until no uncovered edge remains.

The resulting set \(C\) is feasible because every edge is covered upon termination. The edges picked during the process form a matching: they pairwise share no endpoints. Every vertex cover must select at least one endpoint of each matching edge, so:

\[
OPT\ge |M|.
\]

The algorithm picks two endpoints for each matching edge, therefore:

\[
|C|=2|M|\le2OPT.
\]

This is a factor-2 approximation guarantee. This conclusion evaluates the algorithm's solution quality under objective function \(|C|\); it does not depend on floating-point computation and does not use a surrogate cost function.

## 7. Numerical approximation: computing a mathematical value approximately

Computers usually represent numbers with finitely many bits. Many real numbers cannot be represented exactly in finite binary, and many operations produce results requiring rounding.

Numerical approximation occurs when we want to compute a mathematical value \(y\), yet the program returns \(\hat y\).

Absolute error:

\[
E_{\mathrm{abs}}=|\hat y-y|.
\]

If \(y\ne0\), relative error:

\[
E_{\mathrm{rel}}=\frac{|\hat y-y|}{|y|}.
\]

Absolute error measures the difference in original units. Relative error measures the difference relative to the magnitude of the true value.

For example, an error of 0.01 can be tiny when computing a quantity around 1,000,000, yet huge when the true result is around 0.001. Hence one should not report a single error number without stating the scale.

## 8. Numerical approximation does not necessarily produce an approximate solution

A program may approximately compute integrals, square roots, equation roots, or sums of sequences. Those computations can be part of an optimization algorithm, yet by themselves are not algorithms finding optimal solutions.

Examples:

- Approximating \(\pi\) is approximating a numerical value.
- Approximating a root \(z\) of equation \(g(z)=0\) is approximating an equation solution.
- Finding a schedule with makespan at most \(1.2OPT\) is approximating an optimization problem's solution.

The first two cases can be analyzed using absolute error, relative error, or residual. The third case usually needs an approximation guarantee relative to the global optimum.

Note that "approximating an equation's root" and "approximating an optimization problem's solution" also differ: an equation root is a value making the residual small, whereas an optimal solution is a plan achieving the best objective value in the feasible set.

## 9. Truncation error and rounding error

Two basic sources of numerical error:

**Truncation error:** arises when replacing an infinite mathematical process or complex expression with a finite computation.

For example, using finitely many terms of the series:

\[
e^x=\sum_{k=0}^{\infty}\frac{x^k}{k!}
\]

to approximate \(e^x\). The omitted terms create truncation error.

**Rounding error:** arises when intermediate or final results are rounded to be stored in finitely many bits.

Both sources can coexist. Increasing the number of steps or terms can reduce truncation error yet increases the number of operations, which can accumulate more rounding error.

A good numerical algorithm must balance accuracy, runtime, memory, and computational stability.

## 10. Residual, forward error, and backward error

When solving a system of equations:

\[
Ax=b,
\]

the program returns \(\hat x\). The residual is:

\[
r=b-A\hat x.
\]

A small residual indicates \(\hat x\) nearly satisfies the equation as measured on the right-hand side. However, a small residual does not always mean \(\hat x\) is close to the exact solution \(x^*\).

**Forward error** measures the difference between the computed result and the true solution:

\[
E_{\mathrm{forward}}=\|\hat x-x^*\|.
\]

**Backward error** asks whether result \(\hat x\) is the exact solution of a slightly perturbed problem. In a linear system, we seek the smallest perturbations \(\Delta b\) or \(\Delta A\) such that:

\[
(A+\Delta A)\hat x=b+\Delta b.
\]

A stable algorithm usually has small backward error: the result is the exact solution of a problem close to the input problem. Yet to deduce small forward error, the problem must also be well-conditioned.

## 11. Problem conditioning and algorithm stability

Condition number describes the sensitivity of the solution or result to small changes in input. Algorithm stability describes how computational errors arise and propagate.

The two concepts differ:

- **Well-conditioned problem:** output does not change too drastically when input changes slightly.
- **Stable algorithm:** the computation process does not amplify errors unnecessarily compared to the problem itself.

An inherently sensitive problem can make output error large even with a stable algorithm. Conversely, a well-conditioned problem can still give poor results if the numerical algorithm is unstable.

For example, solving a linear system with a nearly singular matrix can be sensitive to noise. A small residual then does not guarantee small solution error.

In numerical analysis, one must examine input data, problem conditioning, and algorithm implementation together.

## 12. Floating-point numbers and unit roundoff

A commonly used model for floating-point operations is:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

where \(\circ\) is an arithmetic operation, \(u\) is unit roundoff, and the model assumes results do not overflow or underflow outside the normal representation range.

This model helps analyze error accumulation across many operations. However, do not apply it mechanically when there is:

- Overflow.
- Underflow.
- NaN or infinity.
- Subtraction of two nearby numbers causing cancellation.
- Type conversions or evaluation orders differing from assumptions.

A computation may have small relative error at each step yet still produce an unreliable final result if steps amplify errors or the problem is very sensitive.

## 13. Example of numerical cancellation

Consider the expression:

\[
\sqrt{x+1}-\sqrt{x}
\]

when \(x\) is very large. The two square roots are close together, so subtraction can lose many significant digits.

We transform algebraically:

\[
\sqrt{x+1}-\sqrt{x}
=\frac{(x+1)-x}{\sqrt{x+1}+\sqrt{x}}
=\frac{1}{\sqrt{x+1}+\sqrt{x}}.
\]

Mathematically equivalent, yet the second form is usually much more stable for large \(x\) because it avoids subtracting two nearly equal numbers.

This is a numerical computation improvement. It does not change the solution of an optimization problem, nor does it change the mathematical objective function; it makes the machine-computed value closer to the true value.

## 14. Approximating a cost function

In many systems, the true cost function \(f(x)\) is hard to evaluate or too expensive. We use a surrogate function \(\tilde f(x)\) to estimate it.

Examples:

- Using estimated travel time instead of measured real-world time.
- Using a linear model instead of nonlinear cost.
- Using samples to estimate expected cost.
- Using a cheaper surrogate function to replace expensive physical simulation.
- Using approximate path costs to shortlist routes before exact evaluation.

Here, the object being approximated is an entire function:

\[
\tilde f:\mathcal F\to\mathbb R
\]

used in place of:

\[
f:\mathcal F\to\mathbb R.
\]

Error at a plan \(x\) can be measured by:

\[
e(x)=|\tilde f(x)-f(x)|.
\]

Yet evaluating a few points does not suffice to prove the surrogate is good over the whole domain. One must specify whether error is controlled for all \(x\), under a distribution, or only on an observed dataset.

## 15. Uniform error of a cost function

A strong guarantee is uniform additive error:

\[
\boxed{
|\tilde f(x)-f(x)|\le\varepsilon
\quad\text{for all }x\in\mathcal F.
}
\]

This states that the surrogate function errs by at most \(\varepsilon\) at any feasible plan.

If we only know:

\[
\mathbb E_{x\sim D}
[|\tilde f(x)-f(x)|]\le\varepsilon,
\]

then this is an average guarantee over distribution \(D\), not a uniform guarantee. A specific plan may exist with very large error.

Three types of statements must be distinguished:

1. Pointwise error: at only one specific \(x\).
2. Average or expected error: over a data distribution.
3. Uniform error: for all \(x\) in the stated domain.

Do not use average results to assert worst-case guarantees.

## 16. An approximate cost function can alter choice ordering

Suppose two plans \(a,b\) have true costs:

\[
f(a)=100,\qquad f(b)=104.
\]

The surrogate function might estimate:

\[
\tilde f(a)=103,\qquad \tilde f(b)=101.
\]

Under the true function, \(a\) is better than \(b\). Under the surrogate, the order reverses and the system picks \(b\).

Pointwise error is only about 3, yet the true cost gap between the two plans is only 4. Hence model error is large enough to change the decision.

If the gap between two plans is much larger than model error, ordering can be preserved. A sufficient condition is if:

\[
f(b)-f(a)>2\varepsilon
\]

and uniform error is at most \(\varepsilon\), then:

\[
\tilde f(a)<\tilde f(b).
\]

Indeed:

\[
\tilde f(a)\le f(a)+\varepsilon
<f(b)-\varepsilon
\le\tilde f(b).
\]

This condition is useful when needing to ensure a surrogate model does not invert the ordering between plans with a sufficiently large cost gap.

## 17. Optimization consequences when function error is uniformly bounded

Suppose:

\[
|\tilde f(x)-f(x)|\le\varepsilon
\quad\forall x\in\mathcal F.
\]

Let:

\[
x^*\in\arg\min_{x\in\mathcal F}f(x)
\]

and:

\[
\tilde x\in\arg\min_{x\in\mathcal F}\tilde f(x).
\]

Since \(\tilde x\) is optimal for the surrogate:

\[
\tilde f(\tilde x)\le\tilde f(x^*).
\]

From uniform error:

\[
f(\tilde x)
\le\tilde f(\tilde x)+\varepsilon
\le\tilde f(x^*)+\varepsilon
\le f(x^*)+2\varepsilon.
\]

Therefore:

\[
\boxed{
f(\tilde x)-f(x^*)\le2\varepsilon.
}
\]

This means the exact optimal solution of the surrogate has an additive objective error of at most \(2\varepsilon\) with respect to the true function.

If the algorithm only finds a near-optimal solution for \(\tilde f\), such as:

\[
\tilde f(\hat x)\le
\min_{x\in\mathcal F}\tilde f(x)+\eta,
\]

then:

\[
\boxed{
f(\hat x)-OPT_f\le2\varepsilon+\eta.
}
\]

Here \(\eta\) is the optimization error with respect to the surrogate. This formula clearly separates two sources: function model error \(2\varepsilon\) and algorithmic error \(\eta\).

## 18. Multiplicative guarantee for surrogate cost functions

If costs are non-negative and the surrogate has a multiplicative guarantee:

\[
(1-\delta)f(x)
\le\tilde f(x)
\le(1+\delta)f(x)
\]

for all \(x\in\mathcal F\), where \(0\le\delta<1\), we can deduce a guarantee for the optimal solution of the surrogate.

Let \(\tilde x\) be optimal for \(\tilde f\), and \(x^*\) optimal for \(f\). Then:

\[
(1-\delta)f(\tilde x)
\le\tilde f(\tilde x)
\le\tilde f(x^*)
\le(1+\delta)f(x^*).
\]

It follows that:

\[
\boxed{
f(\tilde x)
\le\frac{1+\delta}{1-\delta}OPT_f.
}
\]

If the algorithm only solves the surrogate within factor \(\rho\ge1\):

\[
\tilde f(\hat x)
\le\rho\min_x\tilde f(x),
\]

then:

\[
\boxed{
f(\hat x)
\le\rho\frac{1+\delta}{1-\delta}OPT_f.
}
\]

This is a combined guarantee linking algorithm quality on the surrogate and multiplicative model error. Non-negativity and \(\delta<1\) are important so division and inequality directions remain meaningful.

## 19. Cost-function approximation may not preserve solutions

Even when \(\tilde f(x)\) is close to \(f(x)\) at many points, the optimal solution can shift significantly if:

- Many plans have close costs.
- The function has wide flat regions.
- Model error concentrates near the optimal region.
- Constraints split the feasible region into disconnected parts.
- The surrogate has large error at a rare yet very good plan.

A model with low average error can still pick the wrong best plan. If the goal is selecting the optimal plan, beyond average prediction error, care about error in the region the algorithm actually searches and order preservation among candidates.

## 20. Approximating an algorithm's resource cost model

"Cost function" can also refer to the function describing resources used by an algorithm, such as:

\[
T(n)=\text{steps or time for size }n,
\]

\[
M(n)=\text{memory for size }n.
\]

In algorithm analysis, we may use a simple model to approximate actual cost. For example:

\[
T(n)=an^2+bn+c
\]

fitted from empirical measurements or operation counts.

This model can be useful for forecasting trends, yet one must distinguish:

- \(T(n)\) under an operation model can be an analytical expression.
- Actual runtime also depends on hardware, cache, I/O, parallelism, and system load.
- A function fitted from data is reliable only within the measured size range and environment.

Notation \(O(n^2)\) is an asymptotic statement about the growth rate of a cost function, not a guarantee that actual runtime equals \(n^2\), nor a solution approximation guarantee.

## 21. Big-O is not a solution approximation ratio

The following two statements describe different quantities:

\[
T(n)=O(n\log n)
\]

and:

\[
f(\hat x)\le1.5OPT.
\]

The first statement describes the growth rate of computational cost as input size grows. The second describes solution quality relative to the optimum.

An algorithm may:

- Run very fast yet return low-quality solutions.
- Run long yet find an optimal solution.
- Have a strong approximation guarantee yet rapidly growing runtime cost.
- Have polynomial complexity yet fail real-time deadlines due to large constants or I/O cost.

When designing a system, report both solution quality and computational cost. One cannot use \(O(n\log n)\) to conclude a solution is near-optimal, nor use an approximation factor to conclude the algorithm runs fast.

## 22. Three types of approximation in the same workflow

Consider a delivery routing system:

1. **Cost-function approximation:** the system predicts travel time using \(\tilde f\) instead of true time \(f\), due to incomplete traffic data.
2. **Solution approximation:** the algorithm finds a route \(\hat x\) near-optimal for \(\tilde f\), rather than solving the routing problem exactly on that model.
3. **Numerical approximation:** total route time is summed in floating-point, so the displayed value \(\widehat{f(\hat x)}\) can deviate slightly from the mathematical sum of weights.

Three outcomes can diverge:

- A route may be optimal for model \(\tilde f\), yet the model predicts true time inaccurately.
- A route may only be near-optimal for \(\tilde f\), even if the model is very accurate.
- The total value may suffer rounding, even when both route and model are exact by definition.

If merely reporting "5% error", the reader does not know whether 5% is model error, optimization error, or numerical error. Each component needs a separate measurement.

## 23. Decomposing composite error

Suppose:

- \(f\) is the true cost function.
- \(\tilde f\) is the surrogate function.
- \(\hat x\) is the plan returned by the algorithm.
- \(x^*\) is optimal for \(f\).
- \(x_{\tilde f}^*\) is optimal for \(\tilde f\).

We can decompose:

\[
\begin{aligned}
f(\hat x)-f(x^*)
={}&[f(\hat x)-\tilde f(\hat x)]\\
&+[\tilde f(\hat x)-\tilde f(x_{\tilde f}^*)]\\
&+[\tilde f(x_{\tilde f}^*)-\tilde f(x^*)]\\
&+[\tilde f(x^*)-f(x^*)].
\end{aligned}
\]

Since \(x_{\tilde f}^*\) is optimal for \(\tilde f\), the third term is non-positive:

\[
\tilde f(x_{\tilde f}^*)-\tilde f(x^*)\le0.
\]

If uniform function error is at most \(\varepsilon\), and the algorithm has optimization error \(\eta\):

\[
\tilde f(\hat x)-\tilde f(x_{\tilde f}^*)\le\eta,
\]

then:

\[
f(\hat x)-f(x^*)\le2\varepsilon+\eta.
\]

If numerical computation shifts each function evaluation by at most \(\nu\), and the algorithm effectively optimizes over those numerical values, evaluation error must be included in the analysis. A simple bound when every function value used for comparison has absolute error at most \(\nu\) adds at most \(2\nu\) to the gap between two compared plans:

\[
f(\hat x)-OPT_f
\le2\varepsilon+\eta+2\nu,
\]

assuming error \(\nu\) applies to all relevant evaluations and feasibility conditions are not altered by numerical error.

This is an illustrative additive bound for uniform error. In concrete systems, one must prove how errors enter comparisons; do not arbitrarily add percentages with different denominators or domains of applicability.

## 24. Numerical error can affect feasibility

Numerical error does not only shift objective values. It can also cause a program to misjudge a constraint.

For example, the constraint:

\[
g(x)\le0
\]

may be checked using floating-point numbers. If the true value is very close to 0, rounding error can cause the program to:

- Accept a solution that actually violates the constraint.
- Reject a solution that is actually feasible.

Possible remedies include:

- Using integers or rational numbers when the value domain permits.
- Using proved error intervals.
- Using interval arithmetic to enclose true values.
- Setting tolerances by problem units and conditioning, not arbitrarily.
- Re-checking solutions with higher-precision arithmetic.

Tolerances must not turn a large violation into "valid". Clearly state the acceptable error level and verification method.

## 25. Numerical approximation in continuous optimization algorithms

Continuous optimization algorithms frequently use gradients, matrix multiplications, linear system solvers, or objective evaluations. All these computations can carry numerical error.

For example, gradient descent updates:

\[
x_{k+1}=x_k-\alpha\nabla f(x_k).
\]

In implementation, the computed gradient may be:

\[
\widehat{\nabla f(x_k)}
=\nabla f(x_k)+e_k.
\]

Error vector \(e_k\) may come from rounding error, approximate computation, or noisy data. If error is large relative to the true gradient, the update direction may no longer be a descent direction of the objective function.

Thus, a numerical optimization algorithm must analyze:

- Convergence conditions of the ideal method.
- Gradient or function value error.
- Sensitivity of update steps to error.
- Stopping conditions and residual criteria.
- Gradient computation cost, memory, and data transfer.

## 26. Cost-function approximation via sampling

A cost function may be an expectation:

\[
f(x)=\mathbb E_{\omega}[C(x,\omega)],
\]

where \(\omega\) represents a random scenario. We use \(m\) samples to estimate:

\[
\tilde f_m(x)=\frac1m\sum_{i=1}^{m}C(x,\omega_i).
\]

This is cost-function approximation via sampling. Error depends on distribution, sample count, variance, and sampling method.

If evaluating only one fixed plan, error of the estimate at that plan can be analyzed. If optimizing \(\tilde f_m\) over very many plans, watch out for simultaneous error across the entire search space: the algorithm may pick a plan whose estimate happens to be overly optimistic by chance.

Using one sample set to select plans and an independent test set can help evaluate model generalization. However, empirical testing does not automatically replace a uniform guarantee or probabilistic theorem.

## 27. Cost-function approximation via machine learning models

A machine learning model can predict time, energy, latency, or monetary cost of a plan:

\[
\tilde f_\theta(x)
\]

with parameters \(\theta\) learned from data.

Low average prediction error does not guarantee the optimal plan under the model is also good under true cost. When the optimizer actively searches, it can exploit regions where the model predicts most inaccurately.

To use safely:

- Measure error on independent data.
- Inspect input regions actually generated by the optimizer.
- Track maximum error or high quantiles if risk guarantees are needed.
- Re-evaluate final plans with a more accurate model or the real system.
- Update the model when the input distribution shifts.

If mathematical guarantees are required, error bounds appropriate to the usage domain are needed. A good test score does not imply guarantees for all inputs.

## 28. Choosing an appropriate metric

No single metric fits every type of approximation.

| Situation | Appropriate metric | What must be specified |
|---|---|---|
| Minimization solution | \(f(\hat x)/OPT\), \(f(\hat x)-OPT\) | Whether OPT is known or only bounded |
| Maximization solution | \(OPT/f(\hat x)\), \(OPT-f(\hat x)\) | Ratio convention and sign |
| Numerical value | Absolute/relative error | Reference value and units |
| Equation solving | Residual, forward/backward error | Norm and problem conditioning |
| Surrogate function | Uniform, average, probabilistic error | Domain and distribution |
| Runtime model | Prediction error, asymptotic bounds | Hardware, sizes, I/O |

If the reference value is 0 or near 0, relative error can be undefined or unstable. Then report absolute error or a meaningful normalization.

## 29. Complexity and accuracy budget

Increasing accuracy typically increases computational cost:

- Increasing optimization algorithm iterations.
- Increasing sample count to estimate functions.
- Increasing precision digits in arithmetic.
- Using more complex cost models.
- Computing additional bounds or certificates.

Design can be described as a budget problem:

\[
\text{minimize error}
\quad\text{subject to}\quad
T\le T_{\max},\ M\le M_{\max}.
\]

Or conversely:

\[
\text{minimize }T
\quad\text{subject to}\quad
\text{error}\le\varepsilon.
\]

This is an important perspective in real systems: accuracy, runtime, and memory are all design resources.

For example, increasing sample count from \(m\) to \(4m\) can halve the standard deviation of a mean estimate under i.i.d. finite-variance conditions, yet sampling cost increases roughly fourfold. Compare error benefit against budget.

## 30. When to use worst-case, expected, or high-probability guarantees?

For each type of approximation, pick the right guarantee scope:

- **Worst-case:** error is bounded for every input in the domain.
- **Expected:** average error over a distribution or algorithm randomness.
- **High-probability:** error does not exceed threshold with probability at least \(1-\delta\).
- **Empirical:** error measured on a specific dataset and environment.

A randomized algorithm may have an approximation ratio in expectation yet occasionally return a poor result. A cost model may have small average error yet err largely on a rare case. A numerical computation may be stable on tested data domains yet fail upon overflow.

Do not drop phrases like "in expectation", "with probability at least", or "on the test set" when reporting results.

## 31. Designing tests for the three types of approximation

**For solution approximation:**

- Check solution feasibility.
- Compare with optimal solutions if small inputs can be solved exactly.
- Use lower/upper bounds to construct certification intervals when optimum is unknown.
- Report approximation ratio or regret using the proper convention.

**For numerical approximation:**

- Compare against higher-precision reference results.
- Check absolute and relative error.
- Test very large, very small, near-zero values, and cancellation cases.
- Check residual, problem conditioning, and stability.

**For cost-function approximation:**

- Measure error pointwise and across the sample domain.
- Check maximum error, quantiles, and regional error.
- Check choice ordering among plans.
- Evaluate on independent data.
- Check plans actively generated by the optimizer itself.

A test suite can only detect issues on the cases run. To obtain general guarantees, a proof or probabilistic analysis with explicit assumptions is needed.

## 32. Integrated example: warehouse location selection

A company needs to choose a warehouse location \(x\) to minimize total customer service cost.

**Cost-function layer:** true cost includes travel time, rent, and operating cost. Because traffic data fluctuates, the system uses prediction function \(\tilde f(x)\). Prediction error relative to true cost \(f(x)\) must be evaluated.

**Solution layer:** the algorithm chooses an approximately optimal location \(\hat x\) for \(\tilde f\). Near-optimality relative to the surrogate must be measured, e.g., via a lower bound or ratio guarantee.

**Numerical layer:** total cost across customers is summed in floating-point. Cumulative error and currency rounding must be controlled.

A complete report may include:

| Component | Result to report |
|---|---|
| Cost model | Error of \(\tilde f\) relative to \(f\) |
| Optimization algorithm | Error or ratio of \(\hat x\) relative to \(\tilde f\) optimum |
| Numerical computation | Total error when computing and summing costs |
| Resources | Time, memory, function evaluation count, and data cost |
| Scope | Worst-case, expected, high-probability, or testing |

If merely reporting "cost deviates 3%", readers cannot tell whether that is model error, optimization error, or numerical error.

## 33. How to construct an error budget

A system needing total error at most \(\tau\) can split the budget:

\[
\tau_{\mathrm{total}}
\ge
\tau_{\mathrm{model}}
+\tau_{\mathrm{optimization}}
+\tau_{\mathrm{numeric}},
\]

when components are proved to be additive error bounds on the same quantity and units.

Example:

- Model error at most 0.4 units.
- Optimization error at most 0.3 units.
- Numerical error at most 0.05 units.

When additive bounds apply properly, total error is bounded by 0.75 units.

Not all errors add directly. If guarantees are multiplicative ratios, corresponding factors must be multiplied. If one error is measured as a percentage of \(f(x)\) and another in absolute units, convert to the same scale or keep separate expressions.

For independent chained multiplicative guarantees, e.g., model factor \(\rho_m\) and algorithm factor \(\rho_a\), total factor \(\rho_m\rho_a\) may be obtained if assumptions and inequality directions align. Do not add two ratios as though they were additive errors.

## 34. Choosing methods by the object to be approximated

| Goal | Common methods | Evidence required |
|---|---|---|
| Find a good plan fast | Approximation algorithms, heuristics, local search | Feasibility, ratio, or certification interval |
| Compute numerical values more accurately | Stable arithmetic, higher precision, numerical methods | Error bounds, residual, stability analysis |
| Replace expensive function with cheap one | Surrogate, sampling, relaxation, learned model | Function error on usage domain |
| Forecast runtime | Operation counting, model fitting, empirical measurement | Model assumptions and size domain |
| Make safe decisions | Upper/lower bounds, interval arithmetic, independent checking | Verifiable certificate |

Choose the method matching the question actually needing an answer. If the problem is a wrong cost model, increasing optimizer iterations will not fix the model. If the problem is unstable numerical computation, finding an exact optimum on wrong values can still lead to wrong results.

## 35. Report template distinguishing three layers

A technical report can use the following template:

~~~text
Bài toán:
Tập nghiệm khả thi:
Hàm chi phí mục tiêu f:

1. Xấp xỉ hàm chi phí
   Hàm thay thế:
   Miền áp dụng:
   Loại bảo đảm: đều / kỳ vọng / xác suất / thực nghiệm
   Cận sai số:

2. Xấp xỉ nghiệm
   Nghiệm trả về:
   Kiểm tra khả thi:
   Cận trên/cận dưới:
   Sai số hoặc tỷ lệ xấp xỉ:
   Phạm vi bảo đảm:

3. Xấp xỉ số học
   Phương pháp tính:
   Độ chính xác:
   Sai số tuyệt đối/tương đối:
   Residual hoặc kiểm tra ổn định:

4. Tài nguyên
   Thời gian:
   Bộ nhớ:
   Số lần đánh giá hàm:
   Chi phí I/O:
   Môi trường đo:
~~~

This template forces the reporter to state the exact object, metric, and scope. One should not fill in a single shared percentage across all three layers.

## 36. Common mistakes

- **Calling every discrepancy solution error:** shifted numerical values or wrong models can occur even when the algorithm optimizes its received input perfectly.
- **Confusing approximation ratio with Big-O:** approximation ratio addresses solution quality; Big-O addresses computational cost growth rate.
- **Assuming a small residual implies an accurate solution:** ill-conditioned problems can turn small residuals into large forward errors.
- **Using average error to claim uniform error:** a model can err hugely in sparsely sampled regions.
- **Optimizing a surrogate and evaluating as if optimizing the true function:** the error between the two functions must be analyzed.
- **Ignoring feasibility:** a solution with low objective value that violates constraints is not a valid solution.
- **Adding error percentages with different denominators:** convert to the same quantity or use appropriate multiplicative combination.
- **Ignoring numerical error when checking constraints:** rounding can cause solutions to be wrongly accepted or rejected.
- **Assuming more digits are always better:** higher precision can increase cost and fails to fix a wrong model or sensitive problem.
- **Evaluating a surrogate only on training data:** the model may fail on plans actively discovered by the optimizer.
- **Omitting domain of applicability:** a guarantee is only valid within the proved domain and conditions.
- **Confusing geometric closeness of solutions with near-optimality:** geometric distance and objective value distance are two distinct metrics.
- **Reporting a percentage without stating its source:** readers cannot tell whether it is model error, optimization error, or numerical error.

## 37. Self-check

**Question 1.** How do the three types of approximation in this lesson differ?

**Answer:** Solution approximation evaluates a plan against the optimum; numerical approximation evaluates machine-computed values against mathematical values; cost-function approximation evaluates a surrogate function against the true function.

**Question 2.** What does an algorithm with guarantee \(f(\hat x)\le1.2OPT\) prove?

**Answer:** It proves solution quality is at most a factor of 1.2 worse than optimal under the stated objective function. It does not prove the cost model is accurate or numerical computation is error-free.

**Question 3.** How are absolute and relative error of a numerical value defined?

**Answer:** Absolute error is \(|\hat y-y|\); relative error is \(|\hat y-y|/|y|\) when \(y\ne0\).

**Question 4.** Why does a small residual not guarantee small solution error?

**Answer:** Because problem sensitivity can amplify noise. An ill-conditioned problem can have a small residual yet large forward error.

**Question 5.** If \(|\tilde f(x)-f(x)|\le\varepsilon\) uniformly and \(\tilde x\) is exact optimal for \(\tilde f\), what guarantee do we have?

**Answer:** \(f(\tilde x)-OPT_f\le2\varepsilon\), with the same feasible set and uniform error assumption over the entire domain.

**Question 6.** If only average error of a surrogate is known to be small, can we conclude error at every plan is small?

**Answer:** No. Average error over a distribution does not produce a uniform bound; rare points can still have very large errors.

**Question 7.** What do Big-O and solution approximation factor describe?

**Answer:** Big-O describes growth rate of computational cost with input size; approximation factor describes objective value quality of the returned solution relative to the optimum.

**Question 8.** When combining model, optimization, and numerical errors, what must be watched?

**Answer:** Only add additive bounds of the same quantity and units; for multiplicative errors combine factors appropriately; always specify domain, denominator, and guarantee scope.

## Conclusion

Solution approximation, numerical approximation, and cost-function approximation are three distinct layers. Solution approximation concerns plan quality relative to the optimum; numerical approximation concerns the difference between machine-computed values and mathematical values; cost-function approximation concerns fidelity of a surrogate model relative to the true function. A system can incur all three error types simultaneously. To provide reliable guarantees, state the right object, pick suitable metrics, specify domain and guarantee type, and combine errors via formulas with clear assumptions. Time, memory, and I/O analysis remain necessary because accuracy is always produced within a finite computational budget.
