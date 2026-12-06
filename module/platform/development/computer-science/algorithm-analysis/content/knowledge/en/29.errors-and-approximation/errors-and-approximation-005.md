# Trading runtime and solution quality via parameter ε

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Error and Approximation** chapter. Many optimization problems can be very time-consuming if an exact solution is required. In some cases, we can accept a near-optimal solution with controlled error in exchange for lower runtime or memory. The parameter ε (epsilon) represents the allowed deviation; as ε gets smaller, the quality requirement becomes stricter and the algorithm usually needs more work.

This trade-off must be described with a mathematical guarantee. A fast algorithm without an explicit error bound is not yet a guaranteed approximation algorithm. Conversely, a strong quality guarantee has little operational value if runtime or memory grows too rapidly as ε decreases.

This lesson builds additive and relative error models, defines approximation ratios for minimization and maximization problems, distinguishes PTAS from FPTAS, and presents an approximate dynamic programming example for the knapsack problem. We also examine how to choose ε under a time budget, control cumulative error, and design benchmarks to evaluate the quality–time trade-off curve.

## 1. Optimization problem and reference solution

An optimization problem has:
- A feasible solution set \(\mathcal F(I)\) for input I.
- An objective function \(g(x)\) evaluating a solution x.
- The goal of finding the best feasible solution according to the objective function.

For a minimization problem:

\[
OPT(I)=\min_{x\in\mathcal F(I)}g(x)
\]

For a maximization problem:

\[
OPT(I)=\max_{x\in\mathcal F(I)}g(x)
\]

OPT is the optimal value. An approximation algorithm returns a feasible solution \(\hat x\) and value \(ALG(I)=g(\hat x)\).

The feasibility condition is essential. A solution with a very good objective value that violates constraints is not a valid approximate solution, unless the problem explicitly defines constraint violation levels as well.

### 1.1. Exact solution and approximate solution

An exact algorithm guarantees:

\[
ALG(I)=OPT(I)
\]

An approximation algorithm may return a value different from OPT, but must satisfy a declared guarantee, for example:

\[
ALG(I)\leq(1+\varepsilon)OPT(I)
\]

for minimization problems, or:

\[
ALG(I)\geq(1-\varepsilon)OPT(I)
\]

for maximization problems.

In both cases, the closer ε is to 0, the closer the solution is required to be to the optimum. When ε = 0, the guarantees become exact optimality requirements; an approximation scheme does not necessarily have an efficient finite algorithm at ε = 0.

### 1.2. Why is a reference solution needed?

To state how much a solution deviates, we need a comparison benchmark:
- Exact OPT if it can be computed or proved.
- Proven lower and upper bounds.
- A best known solution, if used solely for empirical evaluation.
- A small dataset solvable exactly to test the algorithm.

One must distinguish theoretical guarantees from measured gaps relative to a best known solution. If comparing only against a reference solution not guaranteed to be optimal, one cannot yet conclude that it is the error relative to OPT.

## 2. Additive error and relative error

There are two common ways to describe quality.

### 2.1. Additive error

The additive error of a solution is:

\[
E_{\mathrm{add}}=|ALG-OPT|
\]

An algorithm has an additive error guarantee δ if:

\[
|ALG-OPT|\leq\delta
\]

In minimization problems, since a feasible solution has value at least OPT, the condition is often written:

\[
ALG\leq OPT+\delta
\]

Additive error is suitable when measurement units have a fixed meaning, such as:
- Coordinate deviation at most 1 mm.
- Time error at most 5 ms.
- Total cost error at most 100 currency units.
- Absolute numerical error not exceeding \(10^{-8}\).

The drawback is that the same δ may be very strict for small values yet too loose for large values.

### 2.2. Relative error

For \(OPT>0\), relative error is:

\[
E_{\mathrm{rel}}=\frac{|ALG-OPT|}{OPT}
\]

A relative error guarantee ε corresponds to:

\[
|ALG-OPT|\leq\varepsilon OPT
\]

For minimization problems:

\[
ALG\leq(1+\varepsilon)OPT
\]

For maximization problems, a feasible solution does not exceed OPT, so one can require:

\[
ALG\geq(1-\varepsilon)OPT
\]

Relative error is useful when quality needs to be evaluated relative to the scale of the optimal value. For example, a deviation of 10 units may be very large if OPT = 20, yet small if OPT = 1,000,000.

### 2.3. Approximation ratio conventions

Some texts use a ratio convention for both problem types:

- Minimization: \(ALG/OPT\leq\rho\).
- Maximization: \(OPT/ALG\leq\rho\).

Then the algorithm is a ρ-approximation. With ρ = 1+ε, this maximization condition gives \(ALG\geq OPT/(1+\varepsilon)\). We have:

\[
\frac{1}{1+\varepsilon}\geq1-\varepsilon
\quad\text{for }\varepsilon\geq0
\]

Thus, the guarantee \(ALG\geq(1-\varepsilon)OPT\) is slightly weaker than \(ALG\geq OPT/(1+\varepsilon)\). When reading or publishing results, state the exact convention rather than merely writing "ratio 1+ε".

### 2.4. Case where OPT equals 0

Relative error is undefined when OPT = 0. A multiplicative guarantee against OPT can also become too weak or fail to distinguish a 0-value solution from a positive-value solution.

Ways to handle this:
- Use additive error.
- Normalize by another positive upper bound or scale of the input.
- Separate the OPT = 0 case and prove the algorithm handles that case exactly.

Do not divide by OPT without proving OPT is positive.

## 3. What does parameter ε control?

ε is a quality parameter supplied to the algorithm. It is not the input size, nor is it automatically a probability.

Suppose runtime has the form:

\[
T(n,\varepsilon)
\]

where n is the input encoding size. An approximation design typically has these characteristics:
- Smaller ε permits less error.
- Smaller ε may increase the number of states, iterations, or refinement steps.
- Larger ε usually yields faster results but looser quality guarantees.
- Time and memory may depend on \(1/\varepsilon\), \(\log(1/\varepsilon)\), or another function of ε.

There is no universal rule that every algorithm has runtime proportional to \(1/\varepsilon\). The dependence on ε must be derived from the algorithm's structure.

### 3.1. Example of the time–quality relationship

Suppose a method has:

\[
T(n,\varepsilon)=O\left(\frac{n^2}{\varepsilon}\right)
\]

Holding n fixed:
- Reducing ε from 0.1 to 0.01 increases the \(1/\varepsilon\) factor by 10x.
- Reducing ε from 0.01 to 0.001 increases it by another 10x.

This is only an example of one type of dependence. Another algorithm may take \(O(n\log(1/\varepsilon))\) time, while another may have the exponent of n depend on ε.

### 3.2. ε must be represented as an input

In complexity analysis, ε is usually a positive rational number passed to the algorithm. If ε = a/b, the encoding size of a and b can also affect the computational model.

For an FPTAS, the standard definition requires polynomial time in n and \(1/\varepsilon\). This is stronger than merely saying polynomial time in the bit length of ε's representation.

When ε is entered as a floating-point number, the implementation must handle representation and rounding errors. Theoretical guarantees typically assume parameter comparisons or arithmetic are performed accurately enough under the stated model.

### 3.3. Choosing ε under a budget

If there is a time budget D, we want to choose the smallest ε such that:

\[
T(n,\varepsilon)\leq D
\]

If runtime grows as ε decreases, ε can be found via experimentation, formula analysis, or binary search over feasible ε values. One must leave headroom for allocation, I/O, and hardware variance.

ε should not be chosen by gut feeling. It must be linked to error units, business requirements, or a verifiable quality level.

## 4. Approximation schemes: PTAS and FPTAS

A parameterized approximation algorithm with ε can provide a near-optimal solution for any requested error level. An important class is the approximation scheme.

### 4.1. Polynomial-Time Approximation Scheme (PTAS)

A PTAS is a family of algorithms parameterized by ε > 0 such that:
- For each fixed ε, the algorithm returns a solution with the desired approximation guarantee.
- Runtime is polynomial in the input size n when ε is held fixed.

The exponent of the polynomial may depend on ε. For example, runtime may have the form:

\[
T(n,\varepsilon)=n^{O(1/\varepsilon)}
\]

This is a common illustrative form, not a mandatory formula for every PTAS.

If ε = 0.1 is constant, the algorithm remains polynomial in n. However, if ε decreases with n, such as ε = 1/n, the exponent may grow with n and the runtime is no longer polynomial in n.

### 4.2. Fully Polynomial-Time Approximation Scheme (FPTAS)

An FPTAS is a PTAS whose runtime is simultaneously polynomial in:
- Input size n.
- \(1/\varepsilon\).

In other words, there exists a polynomial p such that:

\[
T(n,\varepsilon)\leq p(n,1/\varepsilon)
\]

For example, a form like:

\[
T(n,\varepsilon)=O\left(\frac{n^3}{\varepsilon}\right)
\]

is polynomial in n and \(1/\varepsilon\).

An FPTAS allows reducing ε in a controlled manner while maintaining a polynomial guarantee in the required accuracy. Nevertheless, if ε is extremely small, \(1/\varepsilon\) can still be very large and the algorithm remains expensive in practice.

### 4.3. How do PTAS and FPTAS differ?

| Criterion | PTAS | FPTAS |
|---|---|---|
| Approximation guarantee | Yes, in terms of ε | Yes, in terms of ε |
| Time for fixed ε | Polynomial in n | Polynomial in n |
| Dependence on \(1/\varepsilon\) | May be non-polynomial | Must be polynomial |
| Exponent of n | May depend on ε | Does not need to grow with ε in a joint polynomial in n and 1/ε |
| When ε is very small | Can become very slow | Has a polynomial bound in 1/ε, though still possibly large |

Every FPTAS is a PTAS, but not every PTAS is an FPTAS.

### 4.4. Distinguishing from fixed-ratio approximation algorithms

A 2-approximation algorithm always guarantees a ratio of at most 2, but does not take ε to control quality. It is not automatically a PTAS.

A PTAS can achieve ratio \(1+\varepsilon\) for a minimization problem for any fixed positive ε. When ε is set arbitrarily small, quality approaches the optimum, though runtime may grow in a manner dependent on ε.

### 4.5. Distinguishing from parameterized algorithms

In parameterized analysis, a parameter k may describe the structural hardness of the input, and runtime is typically analyzed in the form \(f(k)n^{O(1)}\). In an FPTAS, \(1/\varepsilon\) controls accuracy and runtime is polynomial in this parameter.

The two concepts can appear together in an algorithm, but are not synonymous. An algorithm that is FPT in \(1/\varepsilon\) is not necessarily an FPTAS if its runtime is not polynomial in \(1/\varepsilon\).

## 5. FPTAS example: 0–1 knapsack problem

The 0–1 knapsack problem has n items. Item i has weight w_i and profit p_i. The knapsack has capacity W. Each item can be chosen at most once.

Objective:

\[
\max\sum_{i=1}^{n}p_ix_i
\]

subject to:

\[
\sum_{i=1}^{n}w_ix_i\leq W,\qquad x_i\in\{0,1\}
\]

Exact dynamic programming by total profit can take time depending on the magnitudes of the p_i. If profits are binary-encoded and have very large values, the number of states by total profit can be huge compared to the input bit length.

The FPTAS solves this issue by rounding profits down to a scaling unit K. The number of states is controlled in terms of n and 1/ε instead of the original profit values.

### 5.1. Preparing the input

Discard items with weight greater than W because they cannot be chosen. Let:

\[
P_{\max}=\max_i p_i
\]

over the remaining items with weight not exceeding W.

If no feasible item has positive profit, OPT = 0 and the empty set is an optimal solution. We consider the case P_max > 0.

Choose parameter:

\[
0<\varepsilon<1
\]

and rounding factor:

\[
\boxed{K=\frac{\varepsilon P_{\max}}{n}}
\]

Scaled profit of item i:

\[
p'_i=\left\lfloor\frac{p_i}{K}\right\rfloor
\]

Since \(p_i\leq P_{\max}\), each \(p'_i\) does not exceed n/ε. The total scaled profit of all items does not exceed:

\[
\sum_i p'_i\leq\frac{n^2}{\varepsilon}
\]

This bounds the size of the dynamic programming state axis.

### 5.2. Dynamic programming over scaled profits

Let:

\[
DP[i,v]
\]

be the minimum total weight achievable when selecting from the first i items with total scaled profit exactly equal to v. If v cannot be achieved, set the state to infinity.

Initialization:

\[
DP[0,0]=0
\]

and:

\[
DP[0,v]=+\infty\quad(v>0)
\]

For item i:

\[
DP[i,v]=
\min\left(
DP[i-1,v],
DP[i-1,v-p'_i]+w_i
\right)
\]

if \(v\geq p'_i\); otherwise, only the option of not taking item i exists.

After processing all n items, pick the largest v such that:

\[
DP[n,v]\leq W
\]

and backtrack the decisions to obtain the item set.

Pseudocode:

~~~text
KNAPSACK-FPTAS(items, W, epsilon):
    remove items with weight > W
    if no feasible item has positive profit:
        return empty set

    Pmax = maximum feasible profit
    K = epsilon * Pmax / n

    for each item i:
        scaled_profit[i] = floor(profit[i] / K)

    Vmax = sum(scaled_profit)

    dp[0..Vmax] = infinity
    dp[0] = 0
    parent = structure for reconstruction

    for each item i:
        update dp in descending profit order
        record choices needed for reconstruction

    v = largest index with dp[v] <= W
    return reconstructed feasible set
~~~

When using a 1D array, update v in descending order so an item is not used multiple times in the same pass. If backtracking is needed, decisions must be stored or an appropriate reconstruction technique used; keeping only a 1D DP array may lack sufficient information to reconstruct the solution.

### 5.3. Time and memory analysis

The maximum total scaled profit is O(n²/ε). Dynamic programming processes n items and at most O(n²/ε) states per item:

\[
\boxed{T(n,\varepsilon)=O\left(\frac{n^3}{\varepsilon}\right)}
\]

If storing the full table for backtracking, the number of states is O(n³/ε) cells. If using a 1D DP array, value memory is O(n²/ε) cells, plus a solution reconstruction structure if needed.

These upper bounds count arithmetic operations on weights and scaled profits. In the bit model, adding and comparing binary weights also incur costs proportional to their bit length; the polynomial factor in input encoding length is still preserved.

Runtime is polynomial in n and 1/ε, so this is an FPTAS.

### 5.4. Proof of quality guarantee

For each item:

\[
Kp'_i\leq p_i<K(p'_i+1)
\]

Hence, the true profit lost when rounding down is less than K per item.

Let S* be an optimal set and S be the set chosen by dynamic programming. The algorithm maximizes total scaled profit, so:

\[
\sum_{i\in S}p'_i
\geq
\sum_{i\in S^*}p'_i
\]

Multiplying both sides by K and using \(Kp'_i\leq p_i\):

\[
\sum_{i\in S}p_i
\geq K\sum_{i\in S}p'_i
\geq K\sum_{i\in S^*}p'_i
\]

On the other hand, since each item is rounded down by less than K and S* has at most n items:

\[
K\sum_{i\in S^*}p'_i
>
OPT-nK
\]

Substituting \(K=\varepsilon P_{\max}/n\):

\[
\sum_{i\in S}p_i
>
OPT-\varepsilon P_{\max}
\]

Each remaining item is individually feasible, so the largest profit P_max does not exceed OPT:

\[
P_{\max}\leq OPT
\]

Therefore:

\[
\boxed{
\sum_{i\in S}p_i
\geq(1-\varepsilon)OPT
}
\]

Set S still satisfies capacity W because DP only selects states with weight at most W. Thus the algorithm is both feasible and guarantees profit at least (1−ε)OPT.

### 5.5. Meaning of scaling

The algorithm does not round weights to ignore the capacity constraint; it rounds profits to reduce the number of value levels considered. Each item loses less than K profit in the rounded model. Total maximum loss is bounded by nK = εP_max ≤ εOPT.

This is a common FPTAS pattern:
1. Choose a rounding unit proportional to ε.
2. Prove the error of each component is bounded.
3. Sum the error across at most n components.
4. Choose parameters so total error does not exceed εOPT.
5. Prove the scaled state space has polynomial size in n and 1/ε.

## 6. Ways to create time–quality trade-offs

Not every approximation algorithm uses dynamic programming or value rounding. There are many mechanisms to control ε.

### 6.1. Rounding or quantization

We replace continuous values or large integers with discrete levels. A smaller quantization step reduces representation error, but increases the number of levels to process.

For example, if a value in [0,R] is rounded down in steps of Δ, the error of a single value is less than Δ. When aggregating n values, total error can be less than nΔ. To guarantee additive error at most δ, one can choose:

\[
\Delta\leq\frac{\delta}{n}
\]

If wanting relative error at most ε compared to positive OPT, Δ must be tied to a suitable lower or upper bound on OPT. One cannot automatically set Δ = ε without considering units and component count.

### 6.2. Limiting the number of iterations

An iterative algorithm can stop when the estimated error is smaller than ε. If error decreases exponentially:

\[
E_k\leq Cq^k,\qquad0<q<1
\]

to ensure \(E_k\leq\varepsilon\) requires:

\[
k\geq
\frac{\ln(C/\varepsilon)}{\ln(1/q)}
\]

Thus the iteration count is O(log(1/ε)) when C and q are suitable constants.

If error only decreases as 1/k, it requires k = O(1/ε) iterations. If it decreases as 1/√k, it requires k = O(1/ε²) iterations. Runtime dependence on ε is determined by the convergence rate, not merely by the algorithm having parameter ε.

### 6.3. Reducing the search space

An algorithm can partition the solution domain into cells, keeping only a representative for each region or pruning regions that cannot contain a solution better than the current threshold. ε controls the granularity of the partition.

Smaller cells yield a more accurate approximation, but the number of cells grows. If each dimension is divided into O(1/ε) parts and there are d dimensions, the cell count can grow to O((1/ε)^d). When d is large, the method can suffer from the curse of dimensionality.

### 6.4. Sampling

A statistical algorithm can take fewer samples to reduce time, in exchange for wider confidence intervals. However, parameter ε then usually comes paired with failure probability δ.

One must distinguish:
- ε: allowed accuracy or error level.
- δ: probability that the result violates the guarantee.

For example, an algorithm may guarantee relative error at most ε with probability at least 1−δ. Complexity usually depends on both \(1/\varepsilon\) and \(\log(1/\delta)\), though the exact formula depends on the sampling method and distributional assumptions.

### 6.5. Preprocessing and data structures

An approximate index or data structure can be built faster than an exact structure, or use less memory. ε can control:
- Number of buckets or resolution level.
- Table size.
- Error rate of probabilistic filters.
- Number of representative points.
- Accuracy of approximate queries.

One must separately specify query error, false positive/false negative probabilities, and construction cost. A filter with false positives is not necessarily an approximate solution to an objective function.

## 7. Cumulative error across multiple steps

An algorithm may perform multiple consecutive approximations. In that case, the final error does not necessarily equal the error of a single step.

### 7.1. Adding absolute errors

Suppose a sequence of computations generates additive errors of magnitude at most δ₁, δ₂, ..., δ_k respectively. By the triangle inequality, the final error does not exceed:

\[
E_{\mathrm{total}}\leq\sum_{i=1}^{k}\delta_i
\]

To keep total error at most δ, one can allocate the budget so that:

\[
\sum_{i=1}^{k}\delta_i\leq\delta
\]

A simple way is to choose δ_i = δ/k for all steps. If steps have different sensitivities, the budget can be allocated unevenly to reduce total runtime.

### 7.2. Multiplying relative errors

If each step can increase the value by at most a factor \(1+\varepsilon_i\), then after k steps:

\[
\frac{ALG}{OPT}
\leq\prod_{i=1}^{k}(1+\varepsilon_i)
\]

One cannot simply sum the ε_i without checking the product. To guarantee total error at most ε, one can choose:

\[
\varepsilon_i=(1+\varepsilon)^{1/k}-1
\]

Then the product of factors equals exactly 1+ε.

For small ε, the approximation \(\varepsilon_i\approx\varepsilon/k\) can be useful, but exact guarantees should rely on the product or a proved inequality.

### 7.3. Error reduction by contraction and amplification

A transformation can reduce prior error or amplify it. If function F is Lipschitz with constant L:

\[
|F(x)-F(y)|\leq L|x-y|
\]

then an input error δ transforms into an output error of at most Lδ. If L < 1, error shrinks; if L > 1, error can grow.

When designing a chain of approximation algorithms, analyze the sensitivity of each step rather than assuming every error stays the same size.

### 7.4. Error budget example

A pipeline has 4 steps, each generating an additive error of at most 0.002. Total error by the triangle bound does not exceed:

\[
4\cdot0.002=0.008
\]

If the final requirement is 0.01, this budget meets the requirement and leaves 0.002 headroom for measurement or other rounding errors.

If each step instead has a multiplicative error of 1.002, the total factor is:

\[
(1.002)^4\approx1.008024
\]

Total relative error is about 0.8024%, not exactly 0.8%. The difference is small here, but can become significant when there are very many steps.

## 8. Early stopping via upper and lower bounds

A practical way to control runtime is to maintain upper and lower bounds on the optimal value. When the gap between them is small enough, the algorithm can stop with a quality certificate.

### 8.1. Minimization problems

Suppose:
- L is a proven lower bound: \(L\leq OPT\).
- U is the value of a feasible solution: \(OPT\leq U\).

If:

\[
U\leq(1+\varepsilon)L
\]

then:

\[
U\leq(1+\varepsilon)OPT
\]

Since OPT ≥ L, the solution with value U achieves the 1+ε approximation guarantee.

This is a certified stopping criterion. It does not require knowing OPT exactly.

### 8.2. Maximization problems

Suppose:
- L is the value of a feasible solution: \(L\leq OPT\).
- U is a proven upper bound: \(OPT\leq U\).

If:

\[
L\geq(1-\varepsilon)U
\]

then because U ≥ OPT:

\[
L\geq(1-\varepsilon)OPT
\]

Hence the current solution achieves the guarantee of minimizing relative error under the stated maximization convention.

### 8.3. Additive gap

If an additive error δ is required, for minimization problems it suffices that:

\[
U-L\leq\delta
\]

For maximization problems, one also uses the gap between upper bound U and feasible solution L:

\[
U-L\leq\delta
\]

Then the optimal value lies in interval [L,U], so the current solution is within δ of OPT.

### 8.4. Applications in branch-and-bound and iterative search

Branch-and-bound maintains the best solution found so far and bounds for unexplored branches. If the gap between a bound and the current solution is below threshold ε, the algorithm can stop early with a quality guarantee.

An iterative algorithm can also maintain:
- U_k: upper bound at iteration k.
- L_k: lower bound at iteration k.
- Gap_k: difference or ratio between the two bounds.

When Gap_k meets the requirement, the algorithm stops. Without valid bounds, a criterion such as "two consecutive iterations change very little" is merely a heuristic and does not prove global error.

### 8.5. ε and time limits

If an algorithm can stop at any point while always maintaining a feasible solution and valid bounds, it can return the best current result when the time budget runs out. This is a useful property of an anytime algorithm.

Record the certified quality at stopping time, not just the number of iterations run.

## 9. Algorithmic error and floating-point numerical error

Both types of error often appear together, yet have different causes.

### 9.1. Algorithmic approximation error

This is intentional deviation introduced because the algorithm skips part of the solution space, rounds values, samples, or stops early. Parameter ε usually controls this type of error.

For example, the knapsack FPTAS rounds profits down to shrink the state space, then proves the obtained profit is at least (1−ε)OPT.

### 9.2. Numerical error

Computers typically represent real numbers using finitely many bits. Many decimal numbers have no exact finite binary representation; addition, multiplication, and division can round.

Numerical error depends on:
- Precision of the numeric type.
- Order of operations.
- Ill-conditioning of the problem.
- Number of operations.
- Overflow, underflow, and cancellation.

An algorithm that is mathematically exact yet implemented in floating-point can produce numerical error. Conversely, an approximation algorithm with theoretical guarantees can still break if the numerical implementation lacks sufficient precision to preserve the inequalities in the proof.

### 9.3. Total error budget

Total error can be decomposed into components:

\[
E_{\mathrm{total}}
\leq E_{\mathrm{algorithm}}
+E_{\mathrm{rounding}}
+E_{\mathrm{measurement}}
\]

This is a simple additive bound when the components are measured on the same error scale and the triangle inequality applies. For relative errors or nonlinear transformations, appropriate propagation analysis must be used.

If total error must not exceed ε, budget must be allocated across algorithm, arithmetic, and measurement. One cannot spend all of ε on the algorithm and ignore rounding error.

### 9.4. Interval arithmetic and certification

Interval arithmetic represents a value as a segment [L,U] guaranteed to contain the true value. If every operation is rounded outward, the output interval still contains the mathematical result.

Intervals can be used to produce upper and lower bounds for solutions, check stopping criteria, and certify error. In return, interval operations can widen over many steps; designs are needed to limit interval bloat.

### 9.5. Checking boundary conditions

When ε is very small, expressions like 1/ε or εP_max/n can encounter representation issues:
- ε rounds to 0.
- K is too small or too large.
- Total states exceed numeric type limits.
- Comparisons near thresholds behave unstably.

Implementations should validate the domain of ε, use sufficiently wide arithmetic, and avoid type conversions that break guarantees.

## 10. Designing benchmarks for the quality–runtime curve

An approximation benchmark should not report runtime alone. Runtime, memory, and solution quality must be measured simultaneously.

### 10.1. Testing multiple levels of ε

Choose a sequence of values, such as:

\[
\varepsilon\in\{0.5;\ 0.2;\ 0.1;\ 0.05;\ 0.02\}
\]

For each ε:
- Run on the same input set.
- Record runtime and memory.
- Check whether the solution is feasible.
- Measure error against OPT or a reliable reference bound.
- Verify whether theoretical guarantees are met.

Values do not need to be evenly spaced. A logarithmic scale can be used to observe behavior when ε is very small.

### 10.2. Selecting datasets

The dataset should include:
- Small, medium, and large sizes n.
- Structurally easy and hard cases for the algorithm.
- Objective values near 0 if the problem allows.
- Cases with multiple optimal solutions or near-optimal solutions.
- Cases where theoretical bounds may be loose.
- Synthetic inputs and inputs close to real workloads.

If small inputs can be solved exactly, use them to measure true error. For large inputs, upper/lower bounds or best known solutions can be used, but it must be stated explicitly that those are not necessarily OPT.

### 10.3. Measuring runtime and quality

Each run should record:
- n and input encoding size.
- Requested ε.
- Total time and per-phase time.
- Peak memory and number of states.
- Objective value ALG.
- OPT or reference bound.
- Additive error, relative error, or approximation ratio.
- Seed if the algorithm is randomized.
- Feasibility status and whether a certificate exists.

Run multiple repetitions if there is randomness or system variance. Report medians, quantiles, and ranges rather than picking only the fastest run.

### 10.4. Plotting the Pareto curve

Each configuration of ε produces a point:

\[
(\text{time},\text{error})
\]

A configuration is dominated if another configuration exists that is both faster and has no larger error. Non-dominated points form the Pareto frontier.

This curve helps users select a configuration matching a practical budget. If memory or energy is included, this can expand into multi-dimensional evaluation.

### 10.5. Do not conclude on the entire algorithm from one ε

An algorithm may perform well at ε = 0.1 yet increase runtime sharply at ε = 0.001. Multiple levels must be measured to confirm ε dependence, especially if intending to use an FPTAS at high accuracy.

Benchmarks do not prove approximation guarantees for all inputs. Guarantees must come from proofs; benchmarks only check practical behavior and quality on selected workloads.

## 11. How to choose ε from application requirements

### 11.1. Start from quality units

Ask which error is meaningful to the user:
- By what percentage is cost allowed to exceed OPT at most?
- What minimum percentage of OPT must profit achieve?
- What absolute distance error is acceptable?
- What probability error or confidence level is required?

If the requirement is 2% relative error, one can set ε = 0.02 under the chosen convention. If the requirement is 0.5 units of absolute error, one must use δ = 0.5 or convert to ε using a valid reference bound.

### 11.2. Estimate cost before running

If runtime is bounded by:

\[
T(n,\varepsilon)=O(n^3/\varepsilon)
\]

then reducing ε 10x increases the ε-dependent factor 10x. If runtime is \(O(n^{1/\varepsilon})\), reducing ε can make the exponent grow dramatically.

Read the exact runtime expression rather than assuming every PTAS/FPTAS has the same sensitivity.

### 11.3. Adaptive choice of ε

A system can start with a large ε for a quick result, then progressively reduce ε if budget remains. Each improvement must retain the best previous feasible solution.

This workflow suits anytime algorithms:
1. Generate a feasible solution quickly.
2. Improve quality across iterations.
3. Update upper/lower bounds.
4. Stop when reaching ε or exhausting the budget.
5. Return the best solution along with the current certificate.

If iterations do not guarantee monotonic improvement, store the best solution seen and do not report a worse iteration as the final result.

### 11.4. Choosing different ε for different components

A pipeline can allocate different errors to each step. Error-sensitive steps receive smaller budgets; less sensitive steps can use larger ε to save time.

Allocation must be based on error propagation analysis. Choosing identical ε_i for every step is only the simplest approach, not always the optimal one.

### 11.5. Guarantees and business requirements

A theoretical guarantee may be insufficient for an application. For example, a solution with profit at least 99% of OPT can still violate safety constraints or deadlines. Feasibility, resource limits, and operational conditions must be checked independently of the approximation ratio.

## 12. Common mistakes

**Confusing additive error with relative error.** A fixed threshold δ and a ratio ε relative to OPT have different meanings.

**Failing to define optimization direction.** For minimization, feasible solutions have values at least OPT; for maximization, at most OPT. Guarantee formulas must have the right direction.

**Dividing by OPT when OPT can be 0.** Use additive error or separate the OPT = 0 case.

**Assuming ε is a probability.** ε usually represents the error level; failure probability typically uses another parameter such as δ.

**Saying PTAS runs in polynomial time in both n and 1/ε.** That is the stronger condition of an FPTAS. For a PTAS, the polynomial exponent in n can depend on ε.

**Assuming every FPTAS is fast when ε is very small.** Polynomial time in 1/ε can still be large if 1/ε is very high.

**Failing to prove the solution remains feasible.** A solution close to the optimal value that violates constraints is not a valid approximate solution.

**Ignoring the number of components when rounding.** Error less than K per item can sum to nK over the whole solution.

**Adding relative errors like absolute errors.** Multiplicative errors over multiple steps must be analyzed via products of factors or proper bounds.

**Using uncertified stopping criteria.** Two close iterations do not automatically prove the solution is near-optimal.

**Ignoring floating-point errors.** Algorithmic guarantees and numerical errors are two separate components that must be controlled.

**Evaluating quality using only a suboptimal reference solution.** Measured results do not prove error relative to OPT if the reference is not optimal or lacks bounds.

**Benchmarking only runtime.** Quality, memory, feasibility, and guarantee levels must be recorded alongside runtime.

**Choosing ε without tying it to the application.** Parameters must derive from quality requirements or operational budgets.

## 13. Procedure for analyzing an approximation algorithm

When evaluating an algorithm parameterized by ε:

1. **Define the problem:** minimization or maximization; describe feasible set and objective function.
2. **Define OPT:** specify the optimal value and the positive OPT condition if using relative error.
3. **Choose the metric:** additive error, relative error, or approximation ratio.
4. **State guarantee direction:** e.g., \(ALG\leq(1+\varepsilon)OPT\) or \(ALG\geq(1-\varepsilon)OPT\).
5. **Check feasibility:** prove the output solution satisfies all constraints.
6. **Specify the domain of ε:** e.g., \(0<\varepsilon<1\), and rules for boundary values.
7. **Analyze runtime:** write T(n,ε), noting dependence on 1/ε.
8. **Analyze memory:** number of states, representation length, and solution reconstruction structures.
9. **Prove error:** analyze rounding, sampling, early stopping, or multi-step accumulation.
10. **Classify the scheme:** PTAS, FPTAS, or fixed-ratio approximation algorithm.
11. **Check numerics:** rounding error, overflow, underflow, and precision.
12. **Design benchmarks:** multiple n, multiple ε, multiple data structures, and multiple runs.
13. **Report Pareto curve:** runtime, quality, memory, and certification status.
14. **State limitations:** input assumptions, adversary model, arithmetic model, and scope of guarantee.

### 13.1. Report template

A report can use the template:

- Problem: ...
- Optimization type: minimization / maximization.
- Input size: n = ...
- Parameter: ε = ...
- Guarantee: ...
- Feasibility condition: ...
- Runtime: T(n,ε) = ...
- Memory: ...
- Additive or relative error: ...
- OPT or reference bound: ...
- Arithmetic model: ...
- Benchmark data: ...
- Limitations and assumptions: ...

## 14. Self-check exercises

**Exercise 1.** Distinguish additive error δ and relative error ε.

**Exercise 2.** For a minimization problem, write the approximation guarantee in terms of ε.

**Exercise 3.** For a maximization problem, write the approximation guarantee in terms of ε.

**Exercise 4.** Why must the OPT = 0 case be handled separately when using relative error?

**Exercise 5.** Distinguish PTAS and FPTAS via runtime dependence on ε.

**Exercise 6.** An algorithm has runtime O(n³/ε). When ε decreases from 0.1 to 0.01, by what factor does the ε-dependent part change?

**Exercise 7.** In the knapsack FPTAS, why is K = εP_max/n chosen?

**Exercise 8.** If there are n items and each rounding down loses less than K profit, what bounds the maximum total loss?

**Exercise 9.** Why does dynamic programming over scaled profits run in polynomial time in n and 1/ε?

**Exercise 10.** A k-step chain has relative error factors 1+ε_i respectively. What is the total factor?

**Exercise 11.** For a minimization problem, we have lower bound L and feasible solution U. What condition certifies a 1+ε ratio?

**Exercise 12.** Distinguish algorithmic error and floating-point error.

**Exercise 13.** Why is benchmarking a single value of ε insufficient to evaluate an approximation scheme?

**Exercise 14.** Name two metrics besides runtime that should be recorded when measuring an approximation algorithm.

### Answer hints

1. δ measures absolute difference in original units; ε measures relative difference compared to OPT or a reference scale.
2. \(ALG\leq(1+\varepsilon)OPT\).
3. \(ALG\geq(1-\varepsilon)OPT\), under the problem's guarantee convention.
4. Because division by OPT is undefined when OPT = 0; additive error or separate handling is needed.
5. PTAS is polynomial in n for each fixed ε, though the exponent may depend on ε; FPTAS is polynomial simultaneously in n and 1/ε.
6. The 1/ε factor increases 10x, so the ε-dependent runtime part increases 10x.
7. So that total rounding error across at most n items does not exceed εP_max ≤ εOPT.
8. Less than nK.
9. Total scaled profit does not exceed O(n²/ε); there are n passes, each updating a number of states polynomial in n and 1/ε.
10. \(\prod_{i=1}^{k}(1+\varepsilon_i)\).
11. \(U\leq(1+\varepsilon)L\), since \(L\leq OPT\leq U\).
12. Algorithmic error is intentional deviation from approximation; floating-point error comes from finite number representation and operations.
13. Because runtime and quality can change sharply with ε; one needs to observe the trade-off curve across multiple levels.
14. Solution quality/error and memory; one should also record feasibility, state count, and iteration count.

## Conclusion

Parameter ε represents the allowed deviation and creates a trade-off between runtime, memory, and solution quality. For minimization problems, a common guarantee is \(ALG\leq(1+\varepsilon)OPT\); for maximization problems, one may require \(ALG\geq(1-\varepsilon)OPT\). Additive error suits absolute thresholds, while relative error suits cases where quality should be measured relative to the scale of positive OPT.

PTAS guarantees polynomial time in input size for each fixed ε; FPTAS additionally requires polynomial time in \(1/\varepsilon\). The knapsack example shows that rounding profits by K = εP_max/n shrinks the state domain while preserving profit at least (1−ε)OPT. In practice, one must prove feasibility, control cumulative and numerical errors, use upper/lower bounds for certified stopping, and benchmark multiple ε values to pick an appropriate balance point.
