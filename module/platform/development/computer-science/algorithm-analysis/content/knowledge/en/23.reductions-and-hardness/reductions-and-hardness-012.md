# Hardness assumptions and clearly stating conditional lower bounds

An algorithm may already be proved to require at least \(\Omega(n\log n)\) comparisons in a specific model. Yet for many practical problems, we do not yet know an unconditional lower bound strong enough to rule out all significantly faster algorithms. In such cases, researchers often rely on a **hardness assumption** and a reduction to prove that: if the problem considered has an algorithm faster than a threshold, then a problem believed to be hard will also have a corresponding fast algorithm.

The resulting outcome is a **conditional lower bound**. It is a mathematical statement of the form “if hypothesis \(H\) holds and the reduction satisfies the stated conditions, then problem \(Q\) cannot have an algorithm belonging to time class \(X\)”. This bound can be very useful for evaluating algorithms, yet must not be presented as an unconditional theorem.

This lesson explains the role of the hypotheses \(P\ne NP\), ETH, SETH, and fine-grained hypotheses such as 3SUM, Orthogonal Vectors, and APSP; clarifies reduction direction; analyzes input-size growth and transformation overhead; and then gives guidelines for writing an accurate conditional conclusion. Examples focus on distinguishing what has been proved, what is assumed, and what is merely a consequence if the assumption holds.

This lesson belongs to the chapter **Reductions and Hardness** of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When analyzing hardness, every bound must be tied to the computational model, input size, algorithm type, and guarantee considered. There are no additional notes for this lesson.

## 1. Unconditional lower bounds and conditional lower bounds

A time lower bound has the form:

\[
T_Q(n)=\Omega(f(n)).
\]

Its exact meaning depends on problem \(Q\), the computational model, and the guarantee type. For instance, a statement may say every deterministic algorithm in the comparison model requires at least \(\Omega(n\log n)\) comparisons in the worst case.

### 1.1. Unconditional lower bounds

An unconditional lower bound is proved directly from the model and problem definition, without needing to assume another problem is hard.

For example, in the comparison-based model, sorting \(n\) distinct keys requires at least:

\[
\log_2(n!)=\Omega(n\log n)
\]

comparisons in the worst case. The proof relies on the number of input orderings to distinguish and the height of the decision tree.

Such a bound still must state the model. “Unconditional” does not mean true in every computational model.

### 1.2. Conditional lower bounds

A conditional lower bound relies on two components:

1. A hypothesis stating that source problem \(A\) has no algorithm faster than a certain threshold.
2. An efficient reduction from \(A\) to target problem \(Q\), preserving size and structure sufficiently to turn a fast algorithm for \(Q\) into a fast algorithm for \(A\).

If both components are proved or accepted as true per the statement, we deduce the bound for \(Q\).

Example phrasing:

> Assume the 3SUM hypothesis holds in the stated word-RAM model. Then, due to a fine-grained reduction from 3SUM to \(Q\) with controlled size and transformation overhead, there does not exist an algorithm for \(Q\) with running time \(O(N^{2-\varepsilon})\) for any fixed constant \(\varepsilon>0\).

This sentence has three distinct parts: the hypothesis, the reduction, and the conclusion. If one part fails to hold, the conclusion is no longer guaranteed.

### 1.3. Why must they be distinguished?

Conditional lower bounds are often the best available way to describe a problem's hardness. They can indicate that an \(O(n^2)\) algorithm is optimal up to its exponent in a broad model, unless an important hardness hypothesis is refuted.

However, that bound is not proof that no faster algorithm exists in all possibilities. A faster algorithm, if discovered, might:

- Refute the source hypothesis.
- Show that the reduction had an overlooked assumption.
- Use a stronger computational model.
- Lie outside the class of algorithms that the hypothesis ruled out.

Therefore, one must state the condition explicitly rather than omitting it in the conclusion.

## 2. Decision problems and reductions

A reduction transforms one problem into another. The direction of transformation is the deciding factor when deducing hardness.

### 2.1. Many-one reductions

For two decision problems \(A\) and \(B\), a polynomial-time many-one reduction from \(A\) to \(B\), denoted:

\[
A\le_m^p B,
\]

is a polynomial-time computable transformation \(f\) such that:

\[
x\in A
\iff
f(x)\in B.
\]

That means the answer for input \(x\) of \(A\) matches the answer for transformed input \(f(x)\) of \(B\).

If there is a polynomial-time algorithm for \(B\), we can:

1. Compute \(f(x)\).
2. Run the algorithm of \(B\) on \(f(x)\).
3. Use that answer to answer \(A\).

Hence:

\[
A\le_m^p B
\quad\text{and}\quad
B\in P
\quad\Longrightarrow\quad
A\in P.
\]

### 2.2. Reduction direction and hardness

If \(A\) is already known to be NP-hard and:

\[
A\le_m^p B,
\]

then \(B\) is also NP-hard. Reason: every problem in NP reduces to \(A\), and then from \(A\) reduces onward to \(B\).

The reverse direction is not automatically true. If we only know:

\[
B\le_m^p A,
\]

then \(A\) being hard does not prove \(B\) is hard; \(B\) could be easier.

A way to remember:

- To prove \(B\) is at least as hard as \(A\), reduce \(A\) to \(B\).
- If \(B\) can be solved fast then the reduction allows solving \(A\) fast.

### 2.3. Turing reductions

A Turing reduction allows an algorithm solving \(A\) to call an algorithm or oracle solving \(B\) multiple times, possibly adapting to earlier answers.

Common notation is:

\[
A\le_T^p B.
\]

Turing reductions are more flexible than many-one reductions, yet when analyzing running time one must count:

- Number of oracle calls.
- Size of each query.
- Cost of constructing queries.
- Cost of processing answers.
- Whether queries depend on earlier results.

One cannot just say “there is a polynomial-time reduction” and ignore the number of calls when needing to prove an exact time bound.

### 2.4. Reductions for optimization problems

For optimization problems, a reduction needs to preserve solution values or relationships between solutions. A transformation preserving only yes/no answers is not necessarily sufficient to transfer an approximation algorithm.

For example, if needing to prove a problem is hard to approximate within factor \(c\), one usually needs an approximation-preserving reduction capable of turning a near-optimal solution of the target problem into a near-optimal solution of the source problem.

## 3. NP-hardness does not automatically yield a concrete time bound

NP-hardness is a notion of hardness under reductions, not a concrete running-time number.

### 3.1. NP and NP-complete

- \(P\): decision problems solvable in polynomial time by deterministic algorithms.
- \(NP\): problems where a “yes” solution can be verified in polynomial time with an appropriate certificate.
- NP-hard: every problem in NP reduces to that problem under the reduction type considered.
- NP-complete: both in NP and NP-hard.

If an NP-complete problem has a deterministic polynomial-time algorithm, then:

\[
P=NP.
\]

Therefore, under the hypothesis \(P\ne NP\), there is no deterministic polynomial-time algorithm for NP-complete problems.

### 3.2. What \(P\ne NP\) does not say

The hypothesis \(P\ne NP\) does not directly prove a bound such as:

\[
T(n)=\Omega(2^n),
\]

or:

\[
T(n)=\Omega(n^3).
\]

It only rules out polynomial time for NP-complete problems under standard interpretation. An algorithm with time \(2^{\sqrt n}\), \(2^{n/\log n}\), or \(n^{\log n}\) is still superpolynomial, yet \(P\ne NP\) does not distinguish among those rates.

To obtain an exponential bound in the number of variables, a stronger hypothesis such as ETH is required.

### 3.3. Assumptions on randomized algorithms

\(P\ne NP\) is a hypothesis about the class \(P\) and deterministic algorithms. It does not automatically rule out all randomized algorithms with bounded error.

If a conclusion involves randomized algorithms, clearly state:

- Deterministic or randomized algorithm.
- One-sided or two-sided error.
- Zero-error or bounded-error algorithm.
- Whether the source hypothesis rules out randomized algorithms.

A hypothesis saying only that no fast deterministic algorithm exists does not suffice to deduce a corresponding bound for all randomized algorithms.

## 4. ETH: Exponential Time Hypothesis

The Exponential Time Hypothesis (ETH) is used to state that SAT cannot be solved in subexponential time in the number of variables.

A common formulation:

> ETH: 3-SAT with \(n\) variables has no \(2^{o(n)}\) time algorithm in the standard deterministic model.

The notation \(2^{o(n)}\) describes time growing slower than every function \(2^{cn}\) for any fixed constant \(c>0\) in the asymptotic sense. ETH says there exists no 3-SAT algorithm with subexponential time in the number of variables in the stated model.

### 4.1. How does ETH differ from \(P\ne NP\)?

If ETH holds then \(P\ne NP\), because polynomial time is smaller than \(2^{o(n)}\) in the number of variables \(n\) in standard models.

The converse is unknown: \(P\ne NP\) does not imply ETH. An NP-complete problem could, logically, have a superpolynomial yet subexponential algorithm while still not belonging to \(P\).

### 4.2. Input parameters must be stated explicitly

For SAT, input size can be measured by:

- Number of variables \(n\).
- Number of clauses \(m\).
- Total number of literal occurrences.
- Encoding length of the entire formula.

ETH is usually stated in terms of variable count. If a reduction creates a new number of variables \(N\), one must record the relationship between \(N\) and \(n\). Do not replace \(n\) with formula length without proving the size relationship.

### 4.3. ETH and other problems

If a problem \(Q\) has a reduction from 3-SAT such that:

- A formula with \(n\) variables is transformed into an input of \(Q\) of size \(N=O(n)\).
- Transformation cost is polynomial and smaller than the exponential time considered.
- An algorithm for \(Q\) with time \(2^{o(N)}\) would yield a \(2^{o(n)}\) algorithm for 3-SAT.

Then ETH rules out that \(2^{o(N)}\) algorithm for \(Q\).

If the target size grows to \(N=\Theta(n^2)\), a \(2^{o(N)}\) algorithm does not necessarily yield a meaningful \(2^{o(n)}\) algorithm as desired. The concrete transformation must be computed.

## 5. SETH: Strong Exponential Time Hypothesis

The Strong Exponential Time Hypothesis (SETH) is stronger than ETH and is usually stated via \(k\)-SAT problems.

A common formulation:

> For every \(\varepsilon>0\), there exists a constant \(k\) such that \(k\)-SAT on \(n\) variables has no deterministic algorithm of time \(O(2^{(1-\varepsilon)n})\), ignoring or absorbing polynomial factors depending on the statement version.

Intuition: when \(k\) is sufficiently large, the exponent of the \(2^n\) brute-force algorithm cannot be improved down to \(2^{(1-\varepsilon)n}\) by a fixed improvement for all \(k\).

### 5.1. ETH and SETH

| Property | ETH | SETH |
|---|---|---|
| Idea | No subexponential algorithm for 3-SAT | Cannot reduce the exponent of \(k\)-SAT below \(1\) by a fixed amount for sufficiently large \(k\) |
| Strength | Weaker | Stronger |
| Main parameter | Number of variables | Number of variables and constant \(k\) |
| Applications | Lower bounds of the form no \(2^{o(n)}\) | More precise lower bounds for exponential and fine-grained algorithms |

SETH implies ETH under standard statements, whereas ETH is not known to imply SETH.

### 5.2. Versions and conventions

In research literature one may encounter different versions of SETH regarding:

- Deterministic or randomized algorithms.
- Whether polynomial factors are explicitly written.
- Number of variables or encoding length.
- Whether \(k\)-CNF formulas have additional conditions.

When invoking SETH, state which version is needed rather than just writing an acronym.

### 5.3. Phrasing consequences

A properly formed conclusion:

> If SETH holds in the deterministic version used and the reduction from \(k\)-SAT to \(Q\) preserves the exponent in the analyzed parameter, then \(Q\) has no \(O(N^{c-\varepsilon})\) time algorithm in the corresponding model, with constants and \(\varepsilon\) range determined by the reduction theorem.

One should not pick an exponent \(c\) without a reduction proving that relationship.

## 6. Fine-grained hypotheses

Fine-grained analysis studies hardness at the level of specific exponents, e.g., distinguishing \(n^2\) from \(n^{2-\varepsilon}\), or \(n^3\) from \(n^{3-\varepsilon}\).

A fine-grained hypothesis usually has the form:

\[
\text{There exists no }O(n^{c-\varepsilon})\text{ algorithm}
\]

for every constant \(\varepsilon>0\), in a defined model.

Unlike \(P\ne NP\), such a hypothesis can concern a problem that already has a polynomial-time algorithm. The goal is to prove the current algorithm is near-optimal in its exponent.

### 6.1. 3SUM conjecture

The 3SUM problem: given \(n\) numbers, determine whether there exist three elements satisfying:

\[
a_i+a_j+a_k=0
\]

with distinct indices or according to the convention of the problem variant.

A popular conjecture states there exists no algorithm running in:

\[
O(n^{2-\varepsilon})
\]

for any fixed constant \(\varepsilon>0\), in a specified word-RAM or real-RAM model.

The model must be stated because arithmetic operations, comparisons, and word width can alter the set of allowed algorithms.

### 6.2. Orthogonal Vectors conjecture

The Orthogonal Vectors (OV) problem: given two sets of \(n\) binary vectors in \(d\)-dimensional space, ask whether any pair of vectors is orthogonal:

\[
\sum_{j=1}^{d}x_jy_j=0.
\]

A commonly used form: for every \(\varepsilon>0\), there exists a constant \(c>0\) such that, when dimension \(d=c\log n\), there is no \(O(n^{2-\varepsilon})\) algorithm in the corresponding standard model.

OV is closely related to SETH through reduction results. When using OV as the source hypothesis, state precisely the dimension regime, vector representation, and type of running time being ruled out.

### 6.3. APSP conjecture

APSP (All-Pairs Shortest Paths) asks to find the shortest-path distance between every pair of vertices in a weighted graph.

A common fine-grained hypothesis states that in an appropriate model and weight domain, there exists no algorithm running in:

\[
O(n^{3-\varepsilon})
\]

for any fixed constant \(\varepsilon>0\).

Pay attention to APSP variants differing in:

- Directed or undirected graphs.
- Whether negative weights are allowed.
- Whether weights are bounded.
- Arithmetic model and allowed operations.

A conditional bound from APSP only holds for the variant that the reduction and hypothesis actually cover.

### 6.4. Why are these hypotheses useful?

They create a finer yardstick for polynomial-time algorithms.

For example, if a problem already has an \(O(n^2)\) algorithm, \(P\ne NP\) does not say \(O(n^{2-\varepsilon})\) is impossible. A 3SUM or OV hypothesis together with an appropriate reduction can rule out such an improvement.

## 7. Fine-grained reductions: preserving exponents

An ordinary polynomial-time reduction only cares whether the transformation time is polynomial. A fine-grained reduction must control more tightly:

- Target input size.
- Transformation overhead.
- Number of calls to the target algorithm.
- Dependencies among parameters.
- Exponent savings transferable through the reduction.

### 7.1. General model

Suppose source problem \(A\) has input size \(n\). The reduction creates one or more inputs of \(Q\), each of size at most:

\[
N=O(n^c),
\]

with transformation overhead:

\[
O(n^r).
\]

Suppose the algorithm for \(Q\) runs in:

\[
O(N^d).
\]

If only one call is needed, the source algorithm has time:

\[
O(n^r+n^{cd})
=
O(n^{\max(r,cd)})
\]

ignoring constant and log factors when they do not affect the exponent conclusion.

If the source hypothesis rules out all \(O(n^{a-\varepsilon})\) algorithms, then an algorithm for \(Q\) yielding an exponent smaller than \(a\) will contradict the hypothesis, provided:

\[
\max(r,cd)<a.
\]

Therefore, neither \(c\) nor \(r\) can be ignored when transferring bounds.

### 7.2. Near-linear reduction case

If:

\[
N=O(n)
\]

and transformation overhead is \(O(n\log^k n)\), then a target algorithm \(O(N^{a-\varepsilon})\) can yield a source algorithm:

\[
O(n\log^k n+n^{a-\varepsilon}).
\]

For \(a>1\), log factors can usually be absorbed into a slightly smaller exponent still below \(a\). Then a truly sub-\(a\) target algorithm can contradict a source hypothesis of no truly sub-\(a\) algorithm.

This is why reductions keeping size near-linear are very important in fine-grained complexity.

### 7.3. Multiple calls

If the reduction calls the target algorithm \(q(n)\) times, the source time also has the component:

\[
q(n)\cdot T_Q(N).
\]

For example, if \(q(n)=O(n^\gamma)\), each query size is \(O(n^c)\), and \(T_Q(N)=O(N^d)\), then total time is:

\[
O(n^r+n^{\gamma+cd}).
\]

A reduction using many queries can lose the exponent advantage. Hence, one must record the number of calls and total query size.

### 7.4. Logarithmic factors

Fine-grained statements usually distinguish:

- \(O(n^2)\).
- \(O(n^2/\log n)\).
- \(O(n^{2-\varepsilon})\).

A bound saying “no \(O(n^{2-\varepsilon})\)” does not necessarily rule out an \(O(n^2/\log n)\) algorithm. A logarithmic improvement is smaller than a fixed exponent improvement.

Do not interpret “not truly subquadratic” as “no improvement whatsoever over \(n^2\)”.

## 8. Example: transferring a bound from the 3SUM hypothesis

Consider the 3SUM hypothesis in a specific model:

> There is no \(O(n^{2-\varepsilon})\) algorithm for 3SUM for some constant \(\varepsilon>0\).

Suppose there is a reduction from 3SUM to problem \(Q\) with the properties:

- The 3SUM input has \(n\) numbers.
- The transformation creates an instance of \(Q\) of size \(N=\Theta(n)\).
- Transformation overhead is \(O(n\log^k n)\) with constant \(k\).
- One call to \(Q\)'s algorithm gives the answer for 3SUM.
- The transformation preserves the yes/no answer.

Suppose for contradiction that \(Q\) has an algorithm:

\[
T_Q(N)=O(N^{2-\delta})
\]

with a constant \(\delta>0\).

We can solve 3SUM by transforming the input and running \(Q\)'s algorithm. Total time:

\[
\begin{aligned}
T_{\text{3SUM}}(n)
&=O(n\log^k n)+O(N^{2-\delta})\\
&=O(n\log^k n+n^{2-\delta})\\
&=O(n^{2-\delta'})
\end{aligned}
\]

for a suitable constant \(\delta'>0\).

This contradicts the 3SUM hypothesis. Hence, under that hypothesis, \(Q\) has no truly subquadratic algorithm in the allowed model and under the conditions of the reduction.

### 8.1. What has been proved?

The argument above proves a conditional proposition:

The 3SUM hypothesis implies that there exists no algorithm for \(Q\) taking \(O(N^{2-\delta})\) time for any fixed \(\delta>0\), under the stated reduction assumptions.

It does not prove unconditionally that \(Q\) requires \(\Omega(N^2)\). If the 3SUM hypothesis is false, the conclusion may no longer hold.

### 8.2. What if the target size is quadratic?

Suppose instead the reduction produces:

\[
N=\Theta(n^2).
\]

An algorithm for \(Q\) running in \(O(N^{2-\delta})\) would yield a 3SUM algorithm taking time:

\[
O(n^{4-2\delta})
\]

plus transformation overhead.

To contradict the 3SUM hypothesis, we need:

\[
4-2\delta<2,
\]

i.e., \(\delta>1\). A small exponent improvement, such as \(\delta=0.1\), is not enough.

This example shows polynomial-time reductions do not necessarily preserve fine-grained bounds. Size blow-up must be included in the calculation.

## 9. Distinguishing NP hardness from fine-grained hardness

| Result type | Conditions | Typical conclusion |
|---|---|---|
| NP-hardness | Polynomial-time reduction from all NP problems or an NP-hard problem | Target problem is at least NP-hard under the reduction type |
| Under \(P\ne NP\) | NP-complete problem and hypothesis \(P\ne NP\) | No deterministic polynomial-time algorithm |
| Under ETH | Suitable reduction from SAT | No subexponential algorithm in preserved parameter |
| Under SETH | Sufficiently tight exponent-preserving reduction from \(k\)-SAT | Rules out a concrete exponent improvement |
| Under 3SUM/OV/APSP | Suitable fine-grained reduction | Rules out \(n^{c-\varepsilon}\) algorithms |
| Unconditional bound in model | Proved directly in model | Bound holds without a source hardness hypothesis |

One should not treat these types of results as equivalent. NP-hardness does not automatically give an \(n^{2-o(1)}\) bound, and a fine-grained hypothesis for a problem does not necessarily say that problem is NP-hard.

## 10. Types of guarantees that must be preserved

A reduction only transfers the exact type of conclusion that it preserves.

### 10.1. Worst-case and average-case

If the source hypothesis speaks about the worst case, a reduction usually yields a worst-case bound. It does not automatically prove the target algorithm is slow on average data.

To obtain an average-case bound, one needs an average-case hardness hypothesis or a distributional reduction preserving the input distribution.

### 10.2. Deterministic and randomized

If the source hypothesis only rules out deterministic algorithms, one cannot automatically conclude randomized algorithms are also ruled out.

Check:

- Is the reduction randomized?
- Is the target algorithm allowed to use randomness?
- Does error of the target algorithm turn into error of the source algorithm?
- Does the source hypothesis cover randomized algorithms of the same type?

### 10.3. Exact and approximate

A many-one reduction for decision problems preserves yes/no answers. It does not necessarily preserve the approximation ratio of an optimization problem.

To deduce an approximation lower bound, one needs a reduction with properties such as:

- Feasible solutions of the target problem convert to feasible solutions of the source problem.
- Objective values are related by a proved inequality.
- The approximation factor does not degrade beyond the allowed limit.

### 10.4. Expected time and high probability

A deterministic worst-case bound is not automatically a bound on the expected time of a randomized algorithm. Specify clearly:

\[
E[T(n)]
\]

or:

\[
P(T(n)\le t)\ge1-\delta.
\]

If the reduction calls the target algorithm multiple times, one must compute the combined error probability. It may be necessary to repeat the algorithm or use probability amplification, yet repetition cost must be counted in time.

## 11. The computational model is part of the hypothesis

Conditional lower bounds do not depend only on the source problem. They also depend on the target algorithm's model.

### 11.1. RAM and word-RAM

In the RAM model, specify which operations count as one step. In word-RAM, specify the word width and allowed operations.

For example, a bit operation on a \(w\)-bit word can be treated as \(O(1)\) in word-RAM, whereas in the bit-complexity model the cost may depend on \(w\).

### 11.2. Real-RAM

Real-RAM may allow arithmetic operations or comparisons on real numbers at unit cost. A bound proved in this model might not transfer unchanged to finite-bit machine models.

When invoking the 3SUM hypothesis, state clearly whether real-RAM or word-RAM is used, and which operations are allowed.

### 11.3. Parallel models

If an algorithm is allowed to use multiple processors, parallel time differs from total work. A lower bound for sequential algorithms is not automatically a parallel time lower bound.

Record:

- Processor count \(P\).
- Total work \(W\).
- Span \(D\).
- Time \(T_P\).
- Shared or distributed memory model.
- Data communication and synchronization cost.

### 11.4. I/O model

An algorithm can have few CPU operations yet many block reads and writes. An I/O bound must rely on a model with internal memory \(M\), block size \(B\), and data transfer rules.

Do not use a RAM bound to directly conclude the minimum number of I/O operations.

## 12. Hardness hypotheses and parameterized problems

For parameterized problems, input usually has size \(n\) and parameter \(k\). A fixed-parameter tractable algorithm has time:

\[
f(k)n^{O(1)}.
\]

An algorithm with time \(n^{k}\) is XP, yet not necessarily FPT because the exponent of \(n\) depends on \(k\).

Hypotheses such as ETH can be used to prove that certain parameterized problems have no \(f(k)n^{o(k)}\) algorithm, or no \(f(k)n^{O(1)}\) algorithm, depending on the problem and reduction.

### 12.1. Do not confuse parameter with input size

If a bound has the form:

\[
2^{\Omega(k)}
\]

then it is a bound in parameter \(k\), not necessarily a bound in total input bit count.

A problem with small \(k\) and large \(n\) can still be solved fast if the dependence on \(k\) is controlled.

### 12.2. Conditions for transferring parameterized reductions

A parameterized reduction usually needs:

- Target parameter bounded by a function of the source parameter.
- Target input size does not grow beyond the permitted limit.
- Suitable transformation overhead.
- Preserved solution structure.

State clearly which parameter is preserved. Saying only “there is a polynomial reduction” may be insufficient for parameterized conclusions.

## 13. How to write a conditional lower bound

A good statement should include all of the following components.

### 13.1. Statement template

> **Hypothesis:** Assume \(H\) holds in model \(M_H\), in the stated deterministic/randomized version and parameter.
>
> **Reduction:** There is a reduction from \(H\) to \(Q\), taking source inputs of size \(n\) to target inputs of size \(N=O(g(n))\), with transformation overhead \(O(h(n))\), and number of calls to the target algorithm bounded by \(q(n)\).
>
> **Conclusion:** Then, in model \(M_Q\), there does not exist an algorithm for \(Q\) with running time \(T_Q(N)\) in the stated class; if one existed, combining with the reduction would yield an algorithm violating hypothesis \(H\).

### 13.2. Example concise phrasing

> Under the 3SUM hypothesis in the word-RAM model with words wide enough for input keys, and under a reduction of size \(N=\Theta(n)\), transformation overhead \(O(n\log^k n)\), and a single call, problem \(Q\) has no truly subquadratic algorithm in the corresponding model.

This phrasing states the conditions and scope clearly. Omitting the hypothesis or size relationship easily causes the conclusion to be misunderstood as an unconditional bound.

### 13.3. Separating proved parts from assumed parts

Present in three lines:

- **Proved:** the reduction from \(A\) to \(Q\) and the size/cost bounds.
- **Assumed:** \(A\) has no algorithm faster than threshold \(f(n)\).
- **Implied:** \(Q\) has no algorithm in time class \(g(N)\) if model conditions are preserved.

This helps readers distinguish what can be directly verified from what depends on an unproved hypothesis.

## 14. How to check a lower-bound result in research literature

When reading a paper or lower-bound theorem, check in order:

1. **Source problem:** name, variant, and input definition.
2. **Hypothesis:** ETH, SETH, 3SUM, OV, APSP, or another hypothesis.
3. **Version:** deterministic, randomized, worst-case, or average-case.
4. **Model:** RAM, word-RAM, real-RAM, streaming, parallel, or I/O.
5. **Parameters:** number of variables, elements, vertices, dimension, or bit length.
6. **Reduction direction:** is it genuinely \(A\to Q\)?
7. **Size:** how does source \(n\) transform into target \(N\)?
8. **Overhead:** time to construct the instance and number of calls to the target algorithm.
9. **Correctness:** is the answer or solution value preserved?
10. **Conclusion:** does the bound rule out \(O(N^{c-\varepsilon})\), \(2^{o(N)}\), or another class?
11. **Exceptions:** are randomized, approximate, parameterized algorithms, or stronger models outside the statement?

If a paper merely says “by SETH” without showing the reduction and sizes, look up the exact theorem before using that bound in an algorithm comparison.

## 15. Common mistakes when using hardness hypotheses

- **Dropping “under hypothesis”.** Makes a conditional bound look like an unconditional bound.
- **Reversing the reduction direction.** To prove \(Q\) is as hard as \(A\), one must transform \(A\) to \(Q\) under the right reduction type.
- **Stating only polynomial-time reduction.** A polynomial-time reduction can inflate size by a power and ruin exponent bounds.
- **Ignoring transformation overhead.** If overhead is already as large as the hypothesis threshold, a fast target algorithm does not necessarily create a fast source algorithm.
- **Forgetting call count.** Multiple oracle calls increase total time.
- **Confusing NP-hard with exponential bounds.** NP-hardness plus \(P\ne NP\) only rules out deterministic polynomial-time algorithms, without giving a specific exponent.
- **Confusing ETH with SETH.** SETH is stronger and yields more detailed exponent conclusions.
- **Using a deterministic hypothesis to rule out randomized algorithms.** The corresponding hypothesis version is needed.
- **Turning worst-case into average-case.** A distributional hypothesis and distribution-preserving reduction are needed.
- **Turning a decision problem into approximation.** An approximation-quality-preserving reduction is needed.
- **Ignoring weight or number domains.** Different APSP/3SUM variants can have different hardness.
- **Confusing \(n\) variables with encoding length.** The relationship between the two quantities must be calculated.
- **Claiming no improvement at all is possible.** “No \(n^{2-\varepsilon}\)” can still allow logarithmic improvements.
- **Forgetting the word-RAM model.** Word width and allowed operations affect conclusions.
- **Using sequential bounds for parallel.** Work, span, and time on \(P\) processors are different quantities.
- **Treating a hypothesis as a proved theorem.** Preserve the epistemic status of the hypothesis.

## 16. Procedure for constructing a conditional lower-bound proof

### Step 1: Choose a source problem

Pick a hypothesis with scope matching the target problem. For example, use ETH for no-subexponential bounds; use 3SUM or OV for truly subquadratic lower bounds if corresponding reductions exist.

### Step 2: Write the hypothesis accurately

State:

- Model.
- Size parameter.
- Algorithm type.
- Time threshold.
- Constants and quantifiers \(\forall\varepsilon\), \(\exists k\) if applicable.

### Step 3: Define the transformation

Given source input \(x\), describe how to construct target input \(f(x)\). Prove the needed equivalence or solution relationship.

### Step 4: Analyze size

Compute \(N=|f(x)|\) in terms of \(n=|x|\). Do not substitute \(n\) for \(N\) without a concrete relation.

### Step 5: Analyze overhead

Record transformation time, number of calls to the target algorithm, total query size, and result-processing cost.

### Step 6: Assume a fast target algorithm

Make the contradiction assumption, e.g., \(T_Q(N)=O(N^{c-\varepsilon})\).

### Step 7: Compute source algorithm time

Substitute the size relation and overhead into:

\[
T_A(n)
=
T_{\text{reduction}}(n)
+
T_{\text{calls}}(n).
\]

Simplify exponents and logarithmic factors.

### Step 8: Compare with the hypothesis

If the source algorithm is faster than what the hypothesis rules out, we have a contradiction. Then conclude the conditional lower bound for \(Q\).

### Step 9: State scope

Clearly state that the conclusion applies only to the model, algorithm type, guarantee, and problem variant considered.

## 17. Example comparing three conclusions

Suppose we are studying a problem \(Q\).

**Conclusion A — unconditional in the comparison model**

> Every comparison-based algorithm solving \(Q\) requires at least \(\Omega(n\log n)\) comparisons in the worst case.

This conclusion requires a direct proof in the comparison model.

**Conclusion B — under \(P\ne NP\)**

> If \(Q\) is NP-complete and \(P\ne NP\), no deterministic polynomial-time algorithm solves \(Q\) exactly.

This conclusion does not say the algorithm requires \(2^n\) time.

**Conclusion C — under a fine-grained hypothesis**

> If the 3SUM hypothesis holds in word-RAM and a reduction from 3SUM to \(Q\) has linear size, subquadratic overhead, and one call, then \(Q\) has no truly subquadratic algorithm in that model.

This conclusion rules out an exponent improvement, yet depends on the hypothesis and reduction.

The three statements have different scopes. Do not use one conclusion in place of another.

## 18. Notes on approximation and randomized algorithms

A problem can be hard to solve exactly yet easy to approximate. Therefore, a lower bound for decision or exact optimization does not automatically apply to all approximation algorithms.

Similarly, a bound for deterministic algorithms does not automatically cover randomized algorithms. When writing results, state clearly:

- Exact or approximate output.
- If approximate, allowed ratio or error.
- Deterministic or randomized algorithm.
- What the failure probability can be.
- Worst-case or average-case bound.
- Worst-case or expected running time.

If using a randomized reduction, one must control the failure probability of the transformation and target algorithm. If using multiple calls to an algorithm with error, the overall error probability of the procedure needs to be bounded by a clear calculation.

## 19. Glossary table

| Term | Meaning |
|---|---|
| Hardness assumption | Hypothesis that a problem has no algorithm faster than a threshold |
| Reduction | Transformation or simulation of one problem by another |
| Many-one reduction | One source instance is transformed into one target instance |
| Turing reduction | Source algorithm can call target algorithm multiple times |
| NP-hard | Every problem in NP reduces to the problem under the reduction type considered |
| NP-complete | Both in NP and NP-hard |
| ETH | Hypothesis that SAT has no subexponential algorithm in variable count |
| SETH | Stronger hypothesis on the exponent of \(k\)-SAT |
| Fine-grained complexity | Hardness analysis at the level of concrete exponents |
| Truly subquadratic | Time \(O(n^{2-\varepsilon})\) for a fixed \(\varepsilon>0\) |
| Size blow-up | Size increase during a reduction |
| Reduction overhead | Computational cost of the transformation |
| Conditional lower bound | Lower bound deduced when a hypothesis and reduction conditions hold |
| Distributional reduction | Reduction preserving the distributional structure of inputs |
| Approximation-preserving reduction | Reduction preserving approximate solution quality relationships |

## 20. Self-check exercises

1. Distinguish unconditional lower bounds and conditional lower bounds.
2. If \(A\le_m^p B\) and \(B\in P\), what do we deduce about \(A\)?
3. To prove \(B\) is NP-hard from an NP-hard problem \(A\), which reduction direction is needed?
4. Why can reversing the reduction direction make a hardness argument wrong?
5. What does \(P\ne NP\) allow concluding about NP-complete problems?
6. Why does \(P\ne NP\) not directly give a \(2^{\Omega(n)}\) bound?
7. Which parameter of a SAT formula is ETH usually stated in terms of?
8. How is SETH stronger than ETH?
9. What type of running time does the 3SUM conjecture usually rule out?
10. Why is it necessary to specify word-RAM or real-RAM when stating the 3SUM hypothesis?
11. What does Orthogonal Vectors ask about two vectors?
12. What problem is APSP and what time level does the fine-grained hypothesis usually rule out?
13. Which costs must a fine-grained reduction control?
14. If target size is \(N=O(n^2)\), what exponent in \(n\) does an \(O(N^{2-\delta})\) target algorithm produce?
15. Why can an \(O(n^2)\) overhead ruin an argument aiming to prove a truly subquadratic lower bound?
16. Does a worst-case bound automatically give an average-case bound?
17. Does a bound for deterministic algorithms automatically rule out randomized algorithms?
18. Why might a reduction for decision problems not preserve approximation ratios?
19. Give a template sentence stating the hypothesis, reduction, and conclusion clearly.
20. When reading a paper on conditional lower bounds, list at least five conditions to check.

**Suggested answers**

1. Unconditional bounds are proved directly within the model; conditional bounds rely on a hardness hypothesis and a reduction.
2. \(A\in P\).
3. \(A\le_m^p B\) or a clearly stated sufficiently strong reduction type.
4. A reduction \(B\to A\) does not allow using a fast algorithm for \(B\) to solve \(A\).
5. No deterministic polynomial-time algorithm for NP-complete problems.
6. \(P\ne NP\) only rules out polynomials, without determining a specific superpolynomial exponent.
7. Number of variables of the formula, under the common form of ETH.
8. SETH requires that the exponent of \(k\)-SAT cannot be improved below \(1\) by a fixed amount when \(k\) is sufficiently large.
9. No \(O(n^{2-\varepsilon})\) for some \(\varepsilon>0\) in a specific model.
10. Because allowed operations and their costs differ.
11. Whether there exists a pair of vectors whose dot product equals 0.
12. Finding shortest-path distances between all pairs of vertices; common hypothesis rules out \(O(n^{3-\varepsilon})\) in an appropriate model.
13. Target size, overhead, number of calls, total query size, and parameter relationships.
14. \(O(n^{4-2\delta})\), plus overhead of the reduction.
15. Because the source algorithm cannot be faster than the overhead already paid, even if the target algorithm is fast.
16. No. A distribution-preserving hypothesis and reduction are needed.
17. No. A hypothesis version covering randomized algorithms is needed.
18. Because solution values or approximation factors must be preserved, not just yes/no answers.
19. “Assume \(H\) holds in model \(M\). Because reduction \(A\to Q\) has size \(N=...\), overhead \(=...\), if \(Q\) has algorithm \(T_Q=...\) then \(A\) has an algorithm violating \(H\); therefore \(Q\) has no algorithm in that time class.”
20. Source problem, hypothesis version, model, reduction direction, target size, overhead, call count, worst-case/average-case and deterministic/randomized guarantees.

## 21. Key takeaways

A conditional lower bound is a consequence of a hardness hypothesis and a right-directed, sufficiently efficient reduction. \(P\ne NP\) rules out deterministic polynomial-time algorithms for NP-complete problems if the hypothesis holds, yet does not by itself provide a specific time exponent. ETH and SETH give stronger assumptions on exponential time; 3SUM, OV, and APSP are often used to analyze exponent improvements within polynomial-time algorithms.

When transferring bounds through reductions, one must count target input size, overhead, call counts, and preserved guarantees. A complete statement always states the hypothesis, model, algorithm type, parameters, and conditional conclusion. Do not omit the word “if” when the source hypothesis has not been proved.
