# PTAS and exponent dependence on accuracy

## Learning objectives

After this lesson, you can:

- Define a polynomial-time approximation scheme (PTAS).
- Distinguish multiplicative approximation guarantees from additive errors.
- Explain the meaning of the phrase "polynomial when \(\varepsilon\) is fixed".
- Analyze why the exponent of the input size may depend on \(1/\varepsilon\).
- Recognize cases where runtime is no longer polynomial when \(\varepsilon\) decreases with input size.
- Distinguish PTAS, EPTAS, and FPTAS.
- Read and interpret time bounds such as \(n^{O(1/\varepsilon)}\), \(f(1/\varepsilon)n^c\), and \(\operatorname{poly}(n,1/\varepsilon)\).
- Understand profit scaling in the FPTAS for the Knapsack problem.
- Prove the \((1-\varepsilon)\)-approximation guarantee of the Knapsack example.
- Evaluate the trade-off among accuracy, time, memory, and input encoding length.

## 1. Why are approximation schemes needed?

Many optimization problems can be very hard to solve exactly when input size is large. For example, a problem may require choosing the best subset, optimal scheduling, or finding a structure of minimum cost. If the problem is NP-hard, exact algorithms may require time growing exponentially in the worst case.

In some applications, a near-optimal solution is already useful enough. We can accept a solution whose cost is slightly higher than optimal by a small fraction, provided the algorithm runs significantly faster.

An approximation scheme is a family of algorithms that takes an additional accuracy parameter \(\varepsilon\). The user chooses \(\varepsilon\), and the algorithm returns a feasible solution with a quality guarantee depending on \(\varepsilon\).

Typically:

- Smaller \(\varepsilon\) gives a solution closer to the optimum.
- Larger \(\varepsilon\) lets the algorithm run faster or use less memory.
- How fast cost grows when reducing \(\varepsilon\) depends on the structure of the scheme.

PTAS is a class of approximation schemes with polynomial runtime in the input size when \(\varepsilon\) is held fixed. The subtle point is that the degree of the polynomial may depend on \(\varepsilon\).

## 2. Multiplicative approximation guarantees

Let \(OPT(I)\) be the optimal value of a problem instance \(I\). An approximation algorithm must return a feasible solution, not merely a number close to the optimum.

For **minimization** problems with non-negative costs, the guarantee is usually written:

\[
\boxed{
ALG(I)\leq(1+\varepsilon)OPT(I).
}
\]

This means the cost of the returned solution does not exceed the optimum by more than a fraction \(\varepsilon\).

For **maximization** problems with non-negative values, the guarantee is usually written:

\[
\boxed{
ALG(I)\geq(1-\varepsilon)OPT(I).
}
\]

The obtained solution retains at least a fraction \(1-\varepsilon\) of the optimal value.

For example, if a maximization problem has \(OPT=100\):

- With \(\varepsilon=0.1\), the algorithm must return a solution of value at least 90.
- With \(\varepsilon=0.02\), the solution must have value at least 98.

If a minimization problem has \(OPT=100\):

- With \(\varepsilon=0.1\), solution cost does not exceed 110.
- With \(\varepsilon=0.02\), solution cost does not exceed 102.

This is a proportional guarantee, also called relative error. Absolute error is a different concept.

## 3. Additive error and relative error

The absolute error of an estimated value \(A\) relative to benchmark \(OPT\) is:

\[
|A-OPT|.
\]

The relative error, when \(OPT\ne0\), is:

\[
\frac{|A-OPT|}{|OPT|}.
\]

A guarantee of the form:

\[
ALG\leq OPT+\delta
\]

is an additive error guarantee \(\delta\). Meanwhile:

\[
ALG\leq(1+\varepsilon)OPT
\]

is a relative guarantee proportional to the optimum.

The two guarantees have different meanings when \(OPT\) is very large or very small. For instance, an additive error of 5 can be very good when the optimum is 10,000, yet huge when the optimum is only 6.

For problems with \(OPT=0\), multiplicative guarantees need separate handling. In many non-negative minimization problems, if the optimum equals 0, a solution with cost at most \((1+\varepsilon)0=0\) must attain exactly 0. An approximation algorithm usually needs to detect or handle this case according to the problem structure.

## 4. Definition of PTAS

A PTAS (Polynomial-Time Approximation Scheme) is a family of algorithms \(A_\varepsilon\) such that for every constant \(0<\varepsilon<1\) in the specified domain:

1. \(A_\varepsilon\) returns a feasible solution.
2. The solution satisfies the corresponding approximation guarantee.
3. When \(\varepsilon\) is fixed, the runtime is polynomial in the input size.

Let \(L\) be the encoding length of the input. The runtime condition can be written generally:

\[
T(L,\varepsilon)\leq L^{c(\varepsilon)}
\]

or:

\[
T(L,\varepsilon)=O\left(L^{g(1/\varepsilon)}\right),
\]

where for each fixed \(\varepsilon\), the exponent \(c(\varepsilon)\) or \(g(1/\varepsilon)\) is a constant.

Both constants and exponents can grow when demanding a more accurate solution. A PTAS does not require a shared exponent across all values of \(\varepsilon\).

This definition must be read in the exact order: first fix \(\varepsilon\) as a constant; then examine runtime as input size \(L\) grows.

## 5. Why is "polynomial for fixed epsilon" an important condition?

Consider an illustrative time bound:

\[
T(n,\varepsilon)=O\left(n^{1/\varepsilon}\right).
\]

If we choose \(\varepsilon=1/2\), we get:

\[
T(n,1/2)=O(n^2).
\]

If we choose \(\varepsilon=1/5\), we get:

\[
T(n,1/5)=O(n^5).
\]

If we choose \(\varepsilon=1/10\), we get:

\[
T(n,1/10)=O(n^{10}).
\]

For each fixed value of \(\varepsilon\), runtime remains a polynomial in \(n\). However, the exponent grows very rapidly as \(\varepsilon\) decreases.

That can make a PTAS hard to use in practice when high accuracy is needed. An algorithm with a theoretically polynomial guarantee can still run far too long if the exponent is large.

PTAS speaks about growth shape in input size for each fixed \(\varepsilon\). It does not automatically guarantee the algorithm is fast at every accuracy level.

## 6. When epsilon shrinks with input size

The definition of PTAS does not allow automatically replacing \(\varepsilon\) with an arbitrary function of \(n\) and still concluding polynomial time.

Consider further:

\[
T(n,\varepsilon)=n^{1/\varepsilon}.
\]

If we choose:

\[
\varepsilon=\frac1{\log_2 n},
\]

then the exponent is \(\log_2 n\), and:

\[
T(n,\varepsilon)
=
n^{\log_2 n}
=
2^{(\log_2 n)^2}.
\]

This is quasi-polynomial time, not polynomial in \(n\).

If we choose:

\[
\varepsilon=\frac1n,
\]

then:

\[
T(n,\varepsilon)=n^n,
\]

which grows very rapidly with input size.

Therefore, the statement "PTAS runs in polynomial time" must always be accompanied by the condition "for each fixed \(\varepsilon\)". If the user wants \(\varepsilon\) to approach 0 as data grows, the specific runtime formula must be re-analyzed.

## 7. A PTAS is not necessarily an FPTAS

The difference lies in how runtime depends on the accuracy parameter.

A PTAS may have runtime:

\[
T(L,\varepsilon)=L^{O(1/\varepsilon)}.
\]

For fixed \(\varepsilon\), this is polynomial in \(L\). But if \(1/\varepsilon\) is treated as an input parameter, the exponent of \(L\) depends on that parameter.

An FPTAS requires runtime polynomial simultaneously in input size and \(1/\varepsilon\):

\[
\boxed{
T(L,\varepsilon)=\operatorname{poly}(L,1/\varepsilon).
}
\]

For example, a bound of the form:

\[
O\left(\frac{L^3}{\varepsilon^2}\right)
\]

is polynomial in both \(L\) and \(1/\varepsilon\).

FPTAS is stronger than PTAS. Every FPTAS is a PTAS, but not every PTAS is an FPTAS.

## 8. PTAS, EPTAS, and FPTAS

The three classes can be distinguished as follows:

| Scheme | Typical runtime form | Exponent in input size |
|---|---|---|
| PTAS | \(L^{g(1/\varepsilon)}\) | May depend on \(\varepsilon\) |
| EPTAS | \(f(1/\varepsilon)L^c\) | Constant \(c\) independent of \(\varepsilon\) |
| FPTAS | \(\operatorname{poly}(L,1/\varepsilon)\) | Independent of \(\varepsilon\), and polynomial dependence on \(1/\varepsilon\) |

EPTAS (Efficient PTAS) separates the parameter dependence into a function \(f(1/\varepsilon)\), while the exponent of input size is a constant independent of \(\varepsilon\).

FPTAS (Fully Polynomial-Time Approximation Scheme) requires the dependence on \(1/\varepsilon\) to be polynomial as well.

Inclusion relations:

\[
\boxed{
\text{FPTAS}\subseteq\text{EPTAS}\subseteq\text{PTAS}.
}
\]

Illustrative examples:

- \(L^{1/\varepsilon}\): PTAS form, though one cannot conclude it is an EPTAS.
- \(2^{1/\varepsilon}L^3\): EPTAS form; exponent of \(L\) is fixed, yet accuracy dependence is exponential.
- \(L^3/\varepsilon^2\): FPTAS form.

These are illustrative runtime forms, not claims about a specific problem.

## 9. Accuracy is an algorithm parameter

In an approximation scheme, \(\varepsilon\) is not merely a constant appearing in proofs. It can directly affect:

- Grid size or rounding step.
- Number of partition levels.
- Number of dynamic programming states.
- Number of configurations to examine.
- Candidate set size.
- Number of iterations or refinement passes.
- Memory required to store states.

For example, if an algorithm partitions a value domain into intervals of width proportional to \(\varepsilon\), decreasing \(\varepsilon\) can increase the interval count as \(1/\varepsilon\).

If the algorithm tries all combinations of \(O(1/\varepsilon)\) elements from \(n\) candidates, the number of combinations can be:

\[
\binom{n}{O(1/\varepsilon)}
\]

which is bounded by an expression of the form \(n^{O(1/\varepsilon)}\).

This is a mechanism that commonly makes the exponent depend on accuracy.

## 10. Reading a parameterized time bound properly

When encountering the expression:

\[
T(n,\varepsilon)=O(n^{3+2/\varepsilon}),
\]

do not shorten it to "polynomial time" while omitting \(\varepsilon\).

It should be interpreted as:

- For \(\varepsilon=1\), the exponent is 5.
- For \(\varepsilon=1/2\), the exponent is 7.
- For \(\varepsilon=1/10\), the exponent is 23.

Each fixed choice still gives a polynomial, yet demanding higher accuracy increases the exponent.

A bound of the form:

\[
T(n,\varepsilon)=O(2^{1/\varepsilon}n^3)
\]

has an exponent in \(n\) independent of \(\varepsilon\), so it has EPTAS form. However, the \(2^{1/\varepsilon}\) part can be huge when \(\varepsilon\) is small; EPTAS is not synonymous with FPTAS.

A bound of the form:

\[
T(n,\varepsilon)=O(n^3/\varepsilon^2)
\]

is polynomial in both \(n\) and \(1/\varepsilon\), so it has FPTAS form.

## 11. Input size must be measured by encoding length

In complexity analysis, \(n\) is sometimes used to denote the number of items, vertices, or variables. Yet for integer data, input size also depends on the number of bits needed to represent the values.

Let \(L\) be the total encoding length of the input. An algorithm can be polynomial in the number of items yet not polynomial in \(L\) if it loops over very large numerical values.

When analyzing a PTAS or FPTAS, check:

- Whether integers are encoded in binary or unary.
- Whether addition, multiplication, and comparison handle big integers.
- Encoding length of \(\varepsilon\).
- Size of states and intermediate results.
- Cost of constructing and outputting the solution.

The definition of FPTAS usually requires runtime polynomial in the encoding size of the instance and in \(1/\varepsilon\). This is a stronger guarantee than merely being polynomial in item count.

## 12. Example: 0/1 Knapsack problem

The 0/1 Knapsack problem has \(n\) items, non-negative integer weights and profits, and capacity \(W\). Item \(i\) has:

- Weight \(w_i\).
- Profit \(p_i\).
- A decision to pick or not pick.

The problem asks to choose an item set \(S\) such that:

\[
\sum_{i\in S}w_i\leq W
\]

and maximize:

\[
\sum_{i\in S}p_i.
\]

Exact dynamic programming by total profit or weight can be pseudo-polynomial: runtime depends on the numerical value \(W\) or total profit, while those values can be huge compared to the number of encoding bits.

Knapsack has an FPTAS based on scaling and rounding profits. This example shows how parameter \(\varepsilon\) can turn a state space dependent on large values into a space polynomial in \(n\) and \(1/\varepsilon\).

## 13. First step of Knapsack FPTAS: discarding impossible items

First, discard every item with:

\[
w_i>W,
\]

because they cannot lie in any feasible solution.

After the filtering step, let \(n\) continue to denote the number of remaining items; the DP formulas and loops from here use the post-filter item count.

Let:

\[
P_{\max}=\max_i p_i
\]

over the remaining items.

If no feasible item remains or \(P_{\max}=0\), the empty solution is optimal with profit 0 and can be returned immediately.

In the remaining case, \(P_{\max}\) is the profit of a feasible item. Since the optimal solution could pick that item, we have:

\[
P_{\max}\leq OPT.
\]

This inequality will be used to prove relative error.

## 14. Scaling and rounding profits

Choose parameter:

\[
\boxed{
K=\frac{\varepsilon P_{\max}}{n}.
}
\]

For each item, define the scaled profit:

\[
\boxed{
\tilde p_i=
\left\lfloor\frac{p_i}{K}\right\rfloor
=
\left\lfloor
\frac{np_i}{\varepsilon P_{\max}}
\right\rfloor.
}
\]

The new profits are integers much smaller than the original profits.

If \(\varepsilon\) is supplied as a fraction, the rounded expression can be computed using integer division to avoid floating-point errors. For instance, with \(\varepsilon=a/b\), compute \(\left\lfloor np_i b/(aP_{\max})\right\rfloor\).

Because \(p_i\leq P_{\max}\):

\[
\tilde p_i
\leq
\frac{P_{\max}}{K}
=
\frac n\varepsilon.
\]

The total scaled profit is bounded:

\[
\boxed{
\sum_{i=1}^{n}\tilde p_i
\leq
\frac{n^2}{\varepsilon}.
}
\]

This is the key point: the dynamic programming state space over total rounded profit becomes polynomial in \(n\) and \(1/\varepsilon\).

## 15. Dynamic programming on scaled profits

Define:

\[
DP[i,v]
\]

as the minimum total weight achievable using only the first \(i\) items with total scaled profit equal to \(v\).

Initialization:

\[
DP[0,0]=0
\]

and:

\[
DP[0,v]=+\infty
\quad\text{for }v>0.
\]

For item \(i\), we have two options:

- Do not pick the item: keep \(DP[i-1,v]\).
- Pick the item: if \(v\geq\tilde p_i\), use state \(DP[i-1,v-\tilde p_i]\) and add weight \(w_i\).

Recurrence:

\[
\boxed{
DP[i,v]=
\min\left(
DP[i-1,v],
DP[i-1,v-\tilde p_i]+w_i
\right)
}
\]

where the second branch is only valid when the previous state exists and \(v\geq\tilde p_i\).

After processing all items, pick the largest value \(v\) such that:

\[
DP[n,v]\leq W.
\]

This state yields the item set with the largest scaled profit that still satisfies capacity.

## 16. Pseudocode for Knapsack FPTAS

~~~text
knapsackFPTAS(items, capacity W, epsilon):
    remove every item with weight > W

    if no feasible item remains:
        return empty set

    Pmax = maximum profit among remaining items

    if Pmax == 0:
        return empty set

    K = epsilon * Pmax / n

    for each item i:
        scaledProfit[i] = floor(profit[i] / K)

    Psum = sum(scaledProfit)

    DP[0, 0] = 0
    DP[0, v > 0] = infinity

    for i from 1 to n:
        for v from 0 to Psum:
            DP[i, v] = DP[i - 1, v]

            if v >= scaledProfit[i]:
                candidate =
                    DP[i - 1, v - scaledProfit[i]] + weight[i]

                DP[i, v] = min(DP[i, v], candidate)

    vStar = largest v with DP[n, v] <= W
    reconstruct selected items from DP
    return selected items
~~~

The full DP table uses \(O(nP_{\text{sum}})\) memory. Two rows or a single array updated in descending order can be used to reduce value memory; when outputting the item set, backtracking info must also be stored or a solution reconstruction strategy used.

## 17. Time and memory analysis

We already have:

\[
P_{\text{sum}}
=
\sum_i\tilde p_i
\leq\frac{n^2}{\varepsilon}.
\]

Each of the \(n\) items updates at most \(P_{\text{sum}}+1\) states.

Therefore, the number of state transitions is:

\[
O(nP_{\text{sum}})
=
\boxed{O(n^3/\varepsilon)}.
\]

With a 2D DP table, memory is:

\[
O(nP_{\text{sum}})
=
O(n^3/\varepsilon).
\]

Using two DP rows can reduce value memory to:

\[
O(P_{\text{sum}})
=
O(n^2/\varepsilon),
\]

though information must be stored or regenerated to recover the item set.

Operations on original weights and profits also have costs depending on bit length. If \(L\) is the encoding size of the input, bit costs for each integer addition or comparison must also be counted. Even so, the number of states is polynomial in \(n\) and \(1/\varepsilon\), and the integers processed have bit length polynomial in the input.

Therefore this is an FPTAS: runtime is polynomial in input size and \(1/\varepsilon\).

## 18. Proof of the \((1-\varepsilon)\)-approximation guarantee

Let \(S^*\) be an optimal set of items, with total profit:

\[
\sum_{i\in S^*}p_i=OPT.
\]

For each item:

\[
\tilde p_i
=
\left\lfloor\frac{p_i}{K}\right\rfloor
>
\frac{p_i}{K}-1.
\]

Summing over items in \(S^*\), the number of items does not exceed \(n\):

\[
\sum_{i\in S^*}\tilde p_i
>
\frac{OPT}{K}-n.
\]

Dynamic programming finds a feasible set whose total scaled profit is at least as large as set \(S^*\). Let \(S\) be the set returned by the algorithm:

\[
\sum_{i\in S}\tilde p_i
\geq
\sum_{i\in S^*}\tilde p_i.
\]

On the other hand, due to rounding down:

\[
p_i\geq K\tilde p_i.
\]

It follows that:

\[
\begin{aligned}
\sum_{i\in S}p_i
&\geq K\sum_{i\in S}\tilde p_i\\
&\geq K\sum_{i\in S^*}\tilde p_i\\
&> OPT-nK.
\end{aligned}
\]

By the choice of \(K\):

\[
nK=\varepsilon P_{\max}.
\]

And since \(P_{\max}\leq OPT\):

\[
OPT-nK
=
OPT-\varepsilon P_{\max}
\geq
(1-\varepsilon)OPT.
\]

Therefore:

\[
\boxed{
\sum_{i\in S}p_i
\geq(1-\varepsilon)OPT.
}
\]

The algorithm always returns a feasible set because DP only selects states with total weight at most \(W\). At the same time, profit achieves at least fraction \(1-\varepsilon\) of the optimum. This is the required guarantee of an FPTAS for the Knapsack maximization problem.

## 19. Numerical example of scaling

Suppose we have:

- \(n=5\) feasible items.
- Maximum profit \(P_{\max}=100\).
- Required accuracy \(\varepsilon=0.1\).

Then:

\[
K=\frac{0.1\times100}{5}=2.
\]

The scaled profit of an item with profit 37 is:

\[
\tilde p=\left\lfloor\frac{37}{2}\right\rfloor=18.
\]

For an item with profit 100:

\[
\tilde p=\left\lfloor\frac{100}{2}\right\rfloor=50.
\]

Each item loses less than \(K=2\) profit units when converting back from the rounded value. The total loss over at most 5 items is less than:

\[
nK=5\times2=10.
\]

Since \(P_{\max}\leq OPT\), the total loss does not exceed \(\varepsilon OPT\). Hence the solution achieves at least 90% of the optimum.

Total scaled profit is bounded by:

\[
P_{\text{sum}}\leq\frac{5^2}{0.1}=250.
\]

Dynamic programming only needs to examine at most about 251 total scaled profit values, rather than depending on original total profits that could be very large.

## 20. Comparing a PTAS and an FPTAS

Suppose two schemes both return solutions of quality at least \(1-\varepsilon\) of the optimum.

Scheme A has runtime:

\[
T_A(n,\varepsilon)=O(n^{2+1/\varepsilon}).
\]

Scheme B has runtime:

\[
T_B(n,\varepsilon)=O(n^3/\varepsilon^2).
\]

For every fixed \(\varepsilon\), both are polynomial in \(n\). However:

- Scheme A has an exponent dependent on \(\varepsilon\), so from this bound alone one can only conclude PTAS form.
- Scheme B is polynomial in both \(n\) and \(1/\varepsilon\), so it has FPTAS form.

With \(\varepsilon=0.1\):

\[
T_A=O(n^{12}),
\qquad
T_B=O(100n^3).
\]

These expressions omit constants and do not suffice to predict exact real-world runtime, but show different levels of sensitivity to accuracy.

An FPTAS does not necessarily always run faster than every PTAS on every input; constants, memory, and implementation structure still matter. The difference here is the guarantee on parameter growth form.

## 21. When should epsilon not be shrunk too small?

Decreasing \(\varepsilon\) always tightens the approximation guarantee, yet computational cost can increase sharply.

Before choosing \(\varepsilon\), examine:

- The error level the application can genuinely tolerate.
- Sensitivity of the final decision to error.
- Maximum allowed runtime.
- Available memory.
- Expected input size.
- The algorithm's form of dependence on \(1/\varepsilon\).
- Existing errors from data, measurement, or modeling.

If input data already has error much larger than \(\varepsilon\), reducing the parameter very low may bring no practical value.

For a PTAS with an \(\varepsilon\)-dependent exponent, estimate runtime at the specific \(\varepsilon\) value before running on large data.

For an FPTAS, runtime polynomial in \(1/\varepsilon\) can still be large if \(1/\varepsilon\) is very large. "Fully polynomial" is an asymptotic classification, not a promise that every configuration is fast.

## 22. Having a PTAS does not automatically mean exact solutions are achievable

A PTAS allows choosing arbitrarily small positive \(\varepsilon\), yet runtime can grow with an exponent dependent on \(1/\varepsilon\).

Setting \(\varepsilon=0\) is invalid in the standard definition. As \(\varepsilon\) approaches 0, runtime can approach infinity or exceed any practical computing budget.

If a problem has integer objective values and a sufficiently large gap between feasible values, sometimes a very tight approximation level can force the algorithm to return an optimal solution. Yet choosing that level may depend on value bounds and encoding length, and does not automatically yield a polynomial exact algorithm.

One must not deduce that "having a PTAS" is synonymous with "solvable optimally in polynomial time".

## 23. Theoretical constraints and existence of schemes

Not every optimization problem has a PTAS or FPTAS.

The existence of a scheme depends on problem structure and complexity assumptions. Some problems have an FPTAS, such as 0/1 Knapsack; some have a PTAS without a known FPTAS; some have no PTAS unless familiar complexity classes coincide.

For many strongly NP-hard problems, the existence of an FPTAS often implies very strong consequences like \(P=NP\) under standard conditions. However, one must inspect the exact problem, value domain, and assumptions; this conclusion cannot be applied blindly to every NP-hard problem.

When reading a research result, check:

- Whether the problem is maximization or minimization.
- Whether inputs have special restrictions.
- Whether the guarantee is multiplicative or additive.
- Whether the scheme is deterministic or randomized.
- Whether time depends on \(n\), encoding length, or \(1/\varepsilon\).
- The theoretical assumptions used in the theorem.

## 24. Deterministic schemes and randomized schemes

PTAS and FPTAS are generally used for deterministic schemes, unless the author explicitly states randomization.

Some related terms:

- **PTAS:** polynomial-time approximation scheme.
- **FPTAS:** fully polynomial-time approximation scheme.
- **RPTAS:** randomized polynomial-time approximation scheme, usually guaranteed to succeed with high probability.
- **FPRAS:** fully polynomial-time randomized approximation scheme.

RPTAS usually returns a feasible solution to an optimization problem with the approximation guarantee achieved at a specified probability. FPRAS is often used for counting problems or estimating a non-negative quantity, such as the number of solutions; it does not necessarily return a feasible solution of an optimization problem.

For randomized schemes, state the probability with which the algorithm returns a guarantee-satisfying result or the allowed failure probability. Do not omit failure probability when comparing with deterministic algorithms.

Exact names and conventions may vary slightly across texts; read the definition used in the specific result.

## 25. Procedure for evaluating a PTAS

When reading or designing an approximation scheme, carry out:

1. Identify whether the objective is maximization or minimization.
2. Explicitly note multiplicative guarantee or additive error.
3. Determine the valid domain of \(\varepsilon\).
4. Determine input size by encoding length \(L\).
5. Write runtime in the form \(T(L,\varepsilon)\).
6. Check whether the exponent of \(L\) depends on \(\varepsilon\).
7. Check whether the algorithm is PTAS, EPTAS, or FPTAS.
8. If FPTAS, determine the polynomial degree in \(1/\varepsilon\).
9. Compute the number of states or configurations depending on accuracy.
10. Compute memory and size of intermediate numbers.
11. Check \(OPT=0\) or negative objective cases if the problem allows them.
12. Verify whether the returned solution is actually feasible.
13. Estimate runtime at practical values of \(\varepsilon\).
14. Compare solution quality with OPT on small traces or exactly solvable test suites.
15. Clearly state all assumptions on data, arithmetic, and probability.

## 26. Common mistakes

- **Saying PTAS is uniformly polynomial in \(n\) and \(1/\varepsilon\).** That is the requirement of FPTAS, not general PTAS.
- **Ignoring exponent dependence on \(\varepsilon\).** A bound \(n^{1/\varepsilon}\) can be huge when \(\varepsilon\) is small.
- **Replacing \(\varepsilon\) with \(1/n\) and still concluding polynomial time.** The PTAS definition only guarantees polynomial time for fixed \(\varepsilon\).
- **Confusing additive error with relative error.** The two guarantees have different meanings when OPT changes magnitude.
- **Returning only an objective value without constructing a feasible solution.** An approximation scheme must answer the optimization problem with a valid solution.
- **Ignoring the OPT = 0 case.** Approximation ratios need a convention or separate handling.
- **Counting only item count while ignoring bit length.** Large integers can increase arithmetic costs.
- **Calling a heuristic a PTAS.** A proved approximation guarantee is required for all instances within the defined scope.
- **Assuming EPTAS and FPTAS are the same.** EPTAS allows an arbitrary function \(f(1/\varepsilon)\); FPTAS requires polynomial dependence on \(1/\varepsilon\).
- **Using a time bound for one \(\varepsilon\) without stating it.** The requested accuracy level must be stated.
- **Ignoring memory.** An algorithm with polynomial runtime can still require too many states or too much memory.
- **Forgetting success probability of randomized schemes.** RPTAS and FPRAS must clearly state probability guarantees.

## 27. Self-check

### Question 1

What does a PTAS guarantee about runtime?

**Answer:** For each fixed \(\varepsilon>0\), runtime is polynomial in input size. The exponent of the polynomial may depend on \(\varepsilon\).

### Question 2

With bound \(T(n,\varepsilon)=O(n^{1/\varepsilon})\), if \(\varepsilon=0.1\), what is the exponent of \(n\)?

**Answer:** \(1/\varepsilon=10\), so the bound is \(O(n^{10})\).

### Question 3

Why does a PTAS with runtime \(n^{1/\varepsilon}\) not automatically guarantee polynomial time if \(\varepsilon=1/\log n\)?

**Answer:** When substituting the parameter, the exponent becomes \(\log n\), yielding time \(n^{\log n}\), which is quasi-polynomial rather than polynomial.

### Question 4

How does FPTAS differ from PTAS?

**Answer:** FPTAS has runtime polynomial simultaneously in input encoding size and \(1/\varepsilon\). PTAS only requires polynomial time in input size when \(\varepsilon\) is fixed.

### Question 5

In the Knapsack FPTAS, why is \(K=\varepsilon P_{\max}/n\) set?

**Answer:** Each item loses less than \(K\) profit from rounding down. A solution has at most \(n\) items, so total loss is less than \(nK=\varepsilon P_{\max}\leq\varepsilon OPT\), yielding a \((1-\varepsilon)\)-approximation guarantee.

### Question 6

An algorithm with runtime \(2^{1/\varepsilon}n^3\) belongs to what scheme form according to the given bound?

**Answer:** This is EPTAS form because the exponent of \(n\) is constant 3, while dependence on \(1/\varepsilon\) lies in the function \(2^{1/\varepsilon}\). This bound is not FPTAS because the accuracy dependence is exponential.

## Conclusion

PTAS allows tuning solution quality via parameter \(\varepsilon\), yet only guarantees polynomial runtime in input size when \(\varepsilon\) is held fixed. The polynomial exponent can grow when higher accuracy is demanded; therefore, if \(\varepsilon\) decreases with input size, runtime can become quasi-polynomial or worse. EPTAS keeps the input size exponent independent of \(\varepsilon\), whereas FPTAS requires runtime polynomial in both encoding size and \(1/\varepsilon\). The Knapsack FPTAS illustrates how rounding profits limits state count to \(O(n^2/\varepsilon)\), yielding \(O(n^3/\varepsilon)\) dynamic programming time and guaranteeing value at least \((1-\varepsilon)OPT\). When evaluating a scheme, one must read the full approximation guarantee, parameter dependence form, encoding length, memory, and arithmetic cost; the label "polynomial" alone is insufficient to predict practical performance.
