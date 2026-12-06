# Polynomial-time reductions versus fine-grained tight-bound reductions

A reduction is a way of transforming one problem into another to use an algorithm or hardness result of the target problem. In complexity theory, polynomial-time reductions usually answer the question: “If we can solve problem B in polynomial time, can we solve problem A in polynomial time?” It preserves easiness or hardness at the level of polynomial classification.

In algorithm analysis, sometimes the question needs to be more detailed: “If B has an \(O(n^{1.4})\) algorithm, what exponent do we deduce for A?” An ordinary polynomial-time reduction can cause the output size to grow to \(n^2\), \(n^3\), or larger. When composed with the algorithm for B, the time exponent can be multiplied. Therefore, polynomial-time reductions do not automatically preserve tight time bounds.

Fine-grained reductions are designed to track more precisely the construction time of the new instance, the output size, and how parameters change. The goal is to turn a small exponent improvement on the target problem into a meaningful improvement for the source problem, thereby proving conditional lower bounds such as “no \(O(n^{2-\varepsilon})\) algorithm” if a standard hardness hypothesis holds.

This lesson builds the cost formula when composing a reduction with a target algorithm, explains reduction direction, distinguishes preserving polynomiality from preserving exponents, and then presents how to read and use fine-grained reductions in lower-bound proofs.

## 1. Learning objectives

After this lesson, you can:

- Define polynomial-time many-one reductions between two decision problems.
- Explain the right reduction direction and the consequence when the target problem has a fast algorithm.
- Compute the running time of the source algorithm constructed by reducing and then calling a target solver.
- Analyze the effect of construction time and output size on the exponent.
- Explain why polynomial-time reductions preserve polynomiality but usually do not preserve tight time bounds.
- Distinguish many-one reductions from Turing reductions.
- Describe the requirements of fine-grained reductions: low overhead, output size, and parameter mapping.
- Derive the condition under which an improved target algorithm contradicts the source problem's lower-bound hypothesis.
- Distinguish unconditional lower bounds from conditional lower bounds.
- Identify common mistakes when transferring lower bounds through a reduction.

## 2. What is a reduction between two problems?

Let \(A\) and \(B\) be two decision problems. An instance \(x\) of \(A\) needs to be transformed into an instance \(f(x)\) of \(B\).

A many-one reduction (or Karp reduction) requires:

\[
x\in A \iff f(x)\in B.
\]

In other words, the “yes” or “no” answer of the source instance is preserved across the transformation.

In addition to correctness, we also bound the time to compute \(f\). If \(f\) is computable in polynomial time in the input size, we write:

\[
A\le_p B.
\]

This notation means A polynomial-time reduces to B.

### 2.1. Two core conditions

A valid reduction must satisfy two conditions:

1. **Answer preservation:** \(x\) is an accepted instance of A if and only if \(f(x)\) is an accepted instance of B.
2. **Efficient computability:** there exists an algorithm constructing \(f(x)\) in polynomial time in the size of \(x\).

The first condition ensures the problem is translated correctly. The second condition ensures the translation step does not itself step outside polynomial time.

### 2.2. Reduction direction is very important

If:

\[
A\le_p B
\]

and B has a polynomial-time algorithm, we can solve A in polynomial time:

1. Receive input \(x\) of A.
2. Compute \(y=f(x)\).
3. Run the algorithm solving B on \(y\).
4. Return the answer of B.

Therefore:

\[
B\in P \implies A\in P.
\]

If A is an NP-hard problem and A polynomial-time reduces to B, then B is also NP-hard. A polynomial-time algorithm for B would imply a polynomial-time algorithm for A and hence for every problem in NP.

Diagram:

    Input x of A
          |
          v
    Compute y = f(x)
          |
          v
    Run solver B on y
          |
          v
    Answer for A

Do not reverse the inference direction. From \(A\le_p B\) and A being easy to solve, one cannot conclude B is easy to solve. Nor can one automatically conclude \(B\le_p A\).

### 2.3. Conceptual example: 3-SAT and CLIQUE

A classic reduction transforms a 3-SAT formula into a graph together with an integer \(k\), such that the formula is satisfiable if and only if the graph has a clique of size at least \(k\).

Meaning of the example:

- The formula is an instance of the source problem.
- The graph and \(k\) are an instance of the target problem.
- The reduction must preserve satisfiability.
- Creating the graph requires polynomial time.

If a polynomial-time solver for CLIQUE exists, composing it with this transformation gives a polynomial-time solver for 3-SAT. The conclusion here is about polynomiality; to compare specific time exponents, one must separately analyze graph construction cost and graph size.

## 3. Running time of the composed algorithm

This is the most important calculation when trying to transfer a time bound through a reduction.

Suppose:

- The input of A has size \(n\).
- The reduction \(f\) runs in \(O(n^c)\).
- The size of the target instance \(f(x)\) does not exceed \(O(n^d)\).
- B has an algorithm running in \(O(m^k)\), where \(m\) is the input size of B.

When solving A by reducing to B, the total time is:

\[
T_A(n)
=
T_f(n)+T_B(|f(x)|).
\]

Substituting the upper bounds:

\[
T_A(n)
=
O(n^c)+O((n^d)^k).
\]

It follows that:

\[
\boxed{
T_A(n)=O(n^c+n^{dk})
=O(n^{\max(c,dk)}).
}
\]

This formula shows two sources of cost:

- The cost of constructing the target instance itself.
- The cost of running the target algorithm on the expanded instance.

An algorithm for B with a small exponent can still produce an algorithm for A with a large exponent if the target instance grows rapidly in size.

### 3.1. Exponent calculation example

Suppose the reduction has:

\[
T_f(n)=O(n^{1.2}),
\qquad
m=O(n^{1.5}).
\]

If B has an algorithm:

\[
T_B(m)=O(m^{1.1}),
\]

then:

\[
T_A(n)
=
O(n^{1.2}+n^{1.5\cdot1.1})
=
O(n^{1.65}).
\]

The target algorithm has exponent 1.1, but the resulting source algorithm has exponent 1.65.

If solver B is replaced by \(O(m^{1.4})\), we get:

\[
T_A(n)
=
O(n^{1.2}+n^{2.1})
=
O(n^{2.1}).
\]

Therefore, to transfer a lower bound near \(n^2\), the reduction may need to control output size very tightly.

### 3.2. When output size is near-linear

If:

\[
m=O(n),
\]

and the reduction time is \(O(n^c)\), then:

\[
T_A(n)=O(n^c+n^k).
\]

If \(c\le k\), the exponent \(k\) is preserved in the upper bound of the composed algorithm.

However, if the goal is to prove no algorithm below \(n^\alpha\) can exist, the reduction cost must be smaller than the threshold \(\alpha\). A reduction step taking \(n^\alpha\) already consumes the entire budget to be proved, no matter how fast the target solver is.

### 3.3. Output size and output creation time cannot be separated

An algorithm cannot write out an instance of length \(n^d\) in \(o(n^d)\) time if it must explicitly output every symbol in a standard computational model.

Thus, reduction time and output size are related. Nevertheless, both still need to be recorded:

- Output size determines the cost of the target solver.
- Reduction time determines the cost paid before calling the solver.

If the target instance has a compressed structure or is represented implicitly, one must state clearly which representation the target solver receives and which size is used to measure time.

## 4. What do polynomial-time reductions preserve?

Polynomial-time reductions are designed to preserve solvability in polynomial time.

Suppose:

\[
T_f(n)=O(n^c),\qquad |f(x)|=O(n^d)
\]

and B has a polynomial-time algorithm:

\[
T_B(m)=O(m^k)
\]

where \(c,d,k\) are constants.

Then:

\[
T_A(n)=O(n^{\max(c,dk)}),
\]

which is still a polynomial in \(n\).

That is why polynomial-time reductions are well suited for results such as:

- Proving a problem belongs to P.
- Proving NP-hardness.
- Proving NP-completeness.
- Transferring polynomial-time solvability between problems.

However, the exponent \(\max(c,dk)\) can be very different from \(k\). Therefore, polynomial-time reductions do not automatically preserve:

- Time exponents.
- Constant factors.
- Logarithmic factors.
- Near-linear time.
- Time bounds of the form \(n^{\alpha-o(1)}\).
- Space bounds or number of data accesses.

### 4.1. Example of exponent loss

Suppose B has an \(O(m^2)\) algorithm. A reduction from A to B creates an instance of size \(m=O(n^3)\), and the reduction itself runs in \(O(n^4)\).

The composed algorithm for A has running time:

\[
O(n^4+(n^3)^2)=O(n^6).
\]

This result is still polynomial. But it does not give us an \(O(n^2)\), \(O(n^3)\), or even \(O(n^4)\) algorithm for A.

If the goal is to study the boundary between \(n^2\) and \(n^{2-\varepsilon}\), this reduction is too expensive to preserve the necessary information.

### 4.2. A reduction can suffice for NP-hardness yet not suffice for fine-grained bounds

A reduction with polynomial output-size growth suffices to prove NP-hardness in the standard sense. When proving fine-grained lower bounds, that polynomial growth can destroy the exponent.

This is not a flaw of polynomial-time reductions. They were simply designed to preserve a coarser property: polynomiality.

## 5. Many-one reductions and Turing reductions

Not every reduction calls the target solver only once.

### 5.1. Many-one reduction

A many-one reduction computes a single instance \(f(x)\) and translates the answer of B into the answer of A:

\[
x\in A\iff f(x)\in B.
\]

This is the easiest model in which to analyze the composed cost.

### 5.2. Turing reduction

A Turing reduction allows the algorithm solving A to call the solver for B as an oracle multiple times, possibly choosing the next query based on previous answers.

The general cost includes:

\[
T_A(n)
=
T_{\mathrm{coordination}}(n)
+
\sum_{i=1}^{q}T_B(m_i),
\]

where:

- \(q\) is the number of oracle calls.
- \(m_i\) is the size of the \(i\)-th query.
- \(T_{\mathrm{coordination}}\) is the cost of generating queries and processing answers.

A polynomial-time Turing reduction can still preserve polynomiality, whereas preserving exponents requires controlling the number of calls, the size of each query, and the coordination cost.

### 5.3. Why must the reduction type be stated?

When a theorem states “A reduces to B”, one needs to know:

- One call or multiple calls?
- Is it allowed to use previous answers to choose the next query?
- What is the maximum query size?
- What is the total time to generate and process queries?

Without this information, the exact cost of the composed algorithm cannot be computed.

## 6. Reductions preserving tight time bounds

Fine-grained reductions aim to transfer a hypothesis or lower bound on the time exponent of the source problem to the target problem with small loss.

A general form of analysis uses three parameters:

- \(\alpha\): conjectured lower-bound exponent of the source problem.
- \(\gamma\): time exponent of the reduction.
- \(\delta\): output-size growth exponent.

Suppose:

\[
T_{\mathrm{red}}(n)=O(n^{\gamma+o(1)}),
\]

\[
m=O(n^{\delta+o(1)}).
\]

If the target problem has an algorithm:

\[
T_B(m)=O(m^{\beta+o(1)}),
\]

then the source problem has an algorithm:

\[
T_A(n)
=
O(n^{\gamma+o(1)}+n^{\delta\beta+o(1)}).
\]

Hence, the exponent of the resulting source algorithm is approximately:

\[
\boxed{\max(\gamma,\delta\beta).}
\]

If the source hypothesis states there is no algorithm below \(n^\alpha\) (in the sense of \(n^{\alpha-o(1)}\)), then a target algorithm with:

\[
\gamma<\alpha
\quad\text{and}\quad
\delta\beta<\alpha
\]

will create a contradiction.

If \(\gamma<\alpha\), the remaining condition is:

\[
\beta<\frac{\alpha}{\delta}.
\]

Therefore, the reduction can transfer the source lower bound into a target lower bound with an exponent threshold adjusted by the size-growth factor \(\delta\).

### 6.1. Near-linear case

A common goal is to have:

\[
m=n^{1+o(1)}
\]

and reduction time:

\[
T_{\mathrm{red}}(n)=n^{1+o(1)}.
\]

When the source problem has exponent \(\alpha>1\), near-linear reduction cost can be smaller than the source budget. Near-linear target size also helps preserve the target solver's exponent nearly intact.

This is why fine-grained reductions often focus on avoiding producing instances significantly larger than the source input.

### 6.2. Distinguish \(O(n^{1+o(1)})\) from \(O(n)\)

The notation \(n^{1+o(1)}\) allows factors growing slower than any fixed power of \(n\), such as certain polylogarithmic factors.

It is not necessarily equal to \(O(n)\). In fine-grained analysis, polylogarithmic factors can be viewed as smaller than any power \(n^\varepsilon\), yet must still be written accurately when conclusions require tighter bounds.

## 7. Numerical example: transferring a lower-bound hypothesis

Suppose source problem A has the hypothesis:

\[
\text{No }O(n^{2-\varepsilon})\text{ algorithm}
\]

for every constant \(\varepsilon>0\) in the model under consideration.

We have a reduction from A to B with:

\[
T_{\mathrm{red}}(n)=O(n^{1.2}),
\qquad
m=O(n^{1.5}).
\]

### 7.1. Target algorithm with exponent 1.2

Suppose B has an algorithm:

\[
T_B(m)=O(m^{1.2}).
\]

Then:

\[
T_A(n)
=
O(n^{1.2}+n^{1.5\cdot1.2})
=
O(n^{1.8}).
\]

This is an \(O(n^{2-0.2})\) algorithm for A, contradicting the source hypothesis.

Therefore, under the stated hypothesis, B cannot have an \(O(m^{1.2})\) algorithm in a model compatible with the reduction.

### 7.2. Target exponent threshold

The condition to avoid contradiction is:

\[
1.5\beta\ge2,
\]

so:

\[
\beta\ge\frac43.
\]

With the stated conditions and asymptotic conventions, hypothesis A transfers into a conditional lower bound of approximately \(m^{4/3-o(1)}\) for B.

This is a conditional conclusion, not an unconditional lower bound for every problem B.

### 7.3. When the reduction cost is too large

If instead:

\[
T_{\mathrm{red}}(n)=O(n^2),
\]

then even if B is solved almost instantaneously, the resulting algorithm for A still takes \(O(n^2)\).

The reduction does not produce a sub-\(n^2\) algorithm, so it cannot be used to contradict the source hypothesis of no \(n^{2-\varepsilon}\) algorithm.

This shows that reduction time is an essential part of the proof, not merely an implementation detail.

## 8. Preserving parameters and instance size

In some problems, input size is not the only quantity that matters. A parameter \(k\) may measure structural complexity, number of chosen elements, or number of edits.

A fine-grained reduction needs to track both:

\[
n\longmapsto m,
\qquad
k\longmapsto k'.
\]

If the target solver has running time depending on both \(m\) and \(k'\), for example:

\[
T_B(m,k')=O(m^2+k'^3),
\]

then after the reduction one must substitute the exact expressions \(m(n,k)\) and \(k'(n,k)\). One cannot just compare overall sizes and ignore the parameter.

### 8.1. Parameter reduction does not automatically preserve the exponent in n

Suppose:

\[
m=O(n^2),\qquad k'=O(k).
\]

If the target algorithm runs in \(O(m+k'^3)\), the source algorithm after reduction has running time:

\[
O(n^2+k^3+T_{\mathrm{red}}).
\]

A good bound in \(k\) can still be dominated by \(n^2\). One must clarify whether the target is a bound in \(n\), in \(k\), or in both.

### 8.2. Encoding size

A graph with \(v\) vertices can be represented by:

- An adjacency matrix with \(O(v^2)\) bits.
- An adjacency list with size depending on the number of edges.
- A compressed representation if structure permits.

If an algorithm is analyzed in terms of vertex count, but the reduction creates a dense graph, the cost of reading the representation can be significantly larger. One must use the same definition of size when computing bounds.

## 9. Reductions for conditional lower bounds

Many fine-grained lower bounds rely on the hypothesis that a foundational problem has no algorithm faster than an already known or believed-optimal exponent.

The proof procedure is usually:

1. State the hardness hypothesis of A.
2. Construct a reduction from A to B.
3. Prove the reduction preserves the answer or solution.
4. Prove the reduction time is sufficiently small.
5. Prove the output size and parameters do not grow beyond the permitted limit.
6. Assume B has an algorithm faster than the threshold.
7. Compose the reduction with B's algorithm to form an algorithm for A.
8. Compute the exponent of A's algorithm.
9. Show it contradicts the source hypothesis.
10. Conclude B has the corresponding conditional lower bound.

### 9.1. Why is it called a conditional lower bound?

If the source hypothesis has not been proved, the conclusion for B also depends on that hypothesis.

For example, from a hypothesis of no \(O(n^{2-\varepsilon})\) algorithm for A and an appropriate reduction, we can conditionally conclude that B has no algorithm below a certain exponent threshold.

One must not present this result as an unconditional theorem. The right phrasing is:

> If hardness hypothesis A holds and the reduction satisfies the proved conditions, then B has no algorithm with exponent lower than the derived threshold.

### 9.2. Lower bounds and existing algorithms

A conditional lower bound does not necessarily prove the current algorithm is absolutely optimal. It indicates that an improvement past a certain threshold would entail a consequence ruled out by the hypothesis.

To determine the gap between the best existing algorithm and the lower bound, both must be presented:

- Upper bound: a concrete algorithm with proved running time.
- Lower bound: the limit derived from the hypothesis and reduction.

## 10. Example: polynomial-time reductions and fine-grained reductions answer two different questions

Suppose we have two reductions from A to B.

| Property | Ordinary polynomial-time reduction | Fine-grained reduction |
|---|---|---|
| Correctness | Required | Required |
| Construction time | Any polynomial | Must be sufficiently low relative to the threshold to preserve |
| Output size | Can grow to \(n^c\) with \(c>1\) | Usually needs near-linear or controlled growth |
| Goal | Preserve polynomiality / NP-hardness | Preserve exponents or near-tight time bounds |
| Consequence | B easy in P implies A easy in P | A fast algorithm for B can yield an exponent improvement for A |
| Loss | Can be large while still polynomial | Explicitly quantified and kept below threshold |

The two types of reductions are not opposites. A qualifying fine-grained reduction is usually also a polynomial-time reduction, but adds stronger quantitative guarantees.

## 11. What must be proved in a fine-grained reduction

A fine-grained reduction description should provide at least the following components.

### 11.1. Correctness

Prove that the source input is “yes” if and only if the target instance is “yes”, or that a solution of the source problem can be converted into a target solution and vice versa as required by the reduction form.

### 11.2. Construction time

Give a concrete bound:

\[
T_{\mathrm{red}}(n)=O(n^\gamma)
\]

or a form with logarithmic factors:

\[
T_{\mathrm{red}}(n)=O(n^\gamma\log^c n).
\]

If exponents are the object of study, do not simply write “polynomial” and omit \(\gamma\).

### 11.3. Output size

Give a bound:

\[
m=O(n^\delta)
\]

or a tighter relation such as \(m=n^{1+o(1)}\).

One must specify whether \(m\) is the bit count of the representation, number of vertices, number of elements, or whichever quantity the target algorithm uses to measure input.

### 11.4. Parameter mapping

If the problem has multiple parameters, state how each parameter transforms. A parameter growing from \(k\) to \(k^2\) can destroy the usefulness of a parameterized algorithm.

### 11.5. Preserved algorithmic properties

If the target algorithm is:

- Deterministic.
- Randomized with expected running time.
- Randomized with high probability of success.
- An approximation algorithm.
- A bounded-memory algorithm.

then the reduction needs to ensure the composition keeps the corresponding guarantee type.

For example, if the target solver has error probability \(\varepsilon\), the reduction must not amplify error without analysis. If the target solver returns an approximate solution, one must prove the solution quality after conversion.

## 12. Reductions and space complexity

The lesson focuses on time, but the same principle applies to space.

Suppose the reduction creates a target instance of size \(m\), and algorithm B uses \(S_B(m)\) auxiliary memory.

Algorithm A needs to store:

- Input or intermediate structures.
- Instance \(f(x)\).
- Auxiliary memory of algorithm B.
- Data needed to map the result back.

Therefore, the space bound of A has the form:

\[
S_A(n)
=
S_{\mathrm{red}}(n)
+
S_B(m)
+
S_{\mathrm{post}}(n,m),
\]

depending on implementation and whether memory can be reused.

A reduction with good time that produces a very large instance can yield a poor space bound. If the goal is to prove a space lower bound, representation size and working memory must be analyzed separately.

## 13. Reductions in randomized algorithms

If the target algorithm is randomized, the composed time may be an expectation or a high-probability guarantee.

Suppose solver B has:

\[
E[T_B(m)]\le O(m^\beta).
\]

If the reduction step is deterministic, the total expected time of the source algorithm is:

\[
E[T_A(n)]
=
T_{\mathrm{red}}(n)+E[T_B(m)].
\]

If the reduction is also randomized or depends on random data, one must take expectation over both randomness sources and check independence if the argument uses it.

If solver B has error probability \(\varepsilon_B\), and the reduction preserves the answer exactly, the composed algorithm usually inherits that error probability. If there are multiple calls to B, total error probability can increase; a union bound or appropriate probability amplification mechanism is needed.

One should not transfer a deterministic time bound to a randomized algorithm without clearly stating whether worst-case, expected, or high-probability time is being measured.

## 14. How to check a reduction argument

When reading a proof, trace through the following chain of questions:

1. What is the source problem?
2. What is the target problem?
3. Is the reduction direction truly source to target?
4. Is the answer or solution preserved?
5. What is the time to construct the target instance?
6. In what unit is the output size measured?
7. What exponent does the target solver have in terms of that size?
8. Is the composed time a sum or product of which quantities?
9. What is the exponent after composition?
10. Algorithms faster than what threshold does the source hypothesis forbid?
11. Does the hypothesized target algorithm actually create a contradiction?
12. Is the conclusion unconditional or conditional?

A reduction can be completely valid polynomially yet not strong enough to prove a fine-grained time bound. Evaluate it against the goal of the theorem being proved.

## 15. Common mistakes

- **Reversing the reduction direction.** If A reduces to B, a fast algorithm for B helps solve A.
- **Writing only “polynomial time”.** This is insufficient to track exponents.
- **Ignoring target instance size.** Solver B runs in terms of \(m\), not necessarily \(n\).
- **Multiplying exponents wrongly.** If \(m=n^\delta\) and B runs in \(m^\beta\), the cost is \(n^{\delta\beta}\).
- **Ignoring reduction time.** Total time is construction cost plus solver call cost.
- **Assuming polynomial-time reduction preserves \(n^k\).** It only preserves polynomiality in general.
- **Using a reduction whose cost equals the source lower bound.** Then the reduction step itself already spends the entire budget.
- **Not stating the reduction type.** Many-one and Turing have different numbers of oracle calls.
- **Not stating the unit of size.** Number of vertices and number of bits representing a graph can differ in degree.
- **Ignoring parameters.** Parameter size after reduction can grow sharply.
- **Calling a conditional lower bound unconditional.** The source hypothesis must be stated.
- **Not checking error probability.** Multiple calls to a randomized algorithm can increase total error probability.
- **Inferring an optimal algorithm from a lower bound alone.** An upper bound reaching the same order or threshold is needed to conclude the gap.

## 16. Procedure for computing the exponent after a reduction

Given the information:

\[
T_{\mathrm{red}}(n)=O(n^\gamma),
\qquad
m=O(n^\delta),
\qquad
T_B(m)=O(m^\beta).
\]

Proceed:

**Step 1.** Write the composed time:

\[
T_A(n)=T_{\mathrm{red}}(n)+T_B(m).
\]

**Step 2.** Substitute the output size:

\[
T_A(n)=O(n^\gamma+(n^\delta)^\beta).
\]

**Step 3.** Multiply the exponents:

\[
(n^\delta)^\beta=n^{\delta\beta}.
\]

**Step 4.** Take the larger exponent:

\[
\boxed{T_A(n)=O(n^{\max(\gamma,\delta\beta)}).}
\]

**Step 5.** Compare with the source hypothesis \(n^{\alpha-o(1)}\).

If:

\[
\max(\gamma,\delta\beta)<\alpha,
\]

then the composed algorithm is faster than the hypothesis allows and creates a contradiction.

If either exponent equals or exceeds \(\alpha\), this reduction does not yet create the needed contradiction.

## 17. Self-check exercises

### Exercise 1: Reduction direction

Given \(A\le_p B\). If B has a polynomial-time algorithm, what do we deduce?

**Solution.** We can transform an input of A into an input of B, run solver B, and return the answer. Therefore A also has a polynomial-time algorithm.

### Exercise 2: Quadratic output-size growth

A reduction runs in \(O(n^2)\), creating an input of B of size \(m=O(n^2)\). B has an \(O(m^3)\) algorithm. What is the composed time?

**Solution.**

\[
T_A(n)=O(n^2+(n^2)^3)=O(n^6).
\]

### Exercise 3: Computing the exponent threshold

Source A has a hypothesis of no algorithm below \(n^3\). The reduction runs in \(O(n^{1.5})\), creating a target input of size \(m=O(n^2)\). B has an \(O(m^\beta)\) algorithm. For what values of \(\beta\) does the composed algorithm contradict the hypothesis?

**Solution.** The composed time has the largest exponent between \(1.5\) and \(2\beta\). Since \(1.5<3\), we need \(2\beta<3\), i.e., \(\beta<1.5\).

### Exercise 4: Overly expensive reduction

Source A has a conjectured lower bound \(n^{2-o(1)}\), but reducing A to B takes \(O(n^2)\). Why can this reduction not be used to rule out a fast algorithm for B?

**Solution.** Even if solver B is nearly free, the composed algorithm for A still takes \(O(n^2)\) due to the reduction step. It does not produce an \(n^{2-\varepsilon}\) algorithm, so it does not contradict the hypothesis.

### Exercise 5: Near-linear

A reduction produces a target instance of size \(m=n^{1+o(1)}\), with cost \(n^{1+o(1)}\). If the source has a conjectured lower bound \(n^{2-o(1)}\), why is this reduction useful?

**Solution.** The reduction cost has exponent less than 2 and the output size is near-linear. A target algorithm with exponent below 2 by a fixed amount can produce a source algorithm faster than \(n^{2-o(1)}\), leading to a contradiction.

### Exercise 6: Many-one and Turing

A reduction calls solver B multiple times, where the next query depends on the previous answer. Which type of reduction is this?

**Solution.** This is a Turing reduction. One must count the number of calls, the size of each query, and the coordination cost.

### Exercise 7: Conditional lower bound

A lower bound for B is deduced from hardness hypothesis A. Can it be called an unconditional lower bound?

**Solution.** No. The conclusion depends on the source hypothesis and the conditions of the reduction. Its conditional nature must be stated explicitly.

### Exercise 8: Number of vertices and representation size

A reduction creates a graph with \(n\) vertices. Can we always say the target input size is \(O(n)\)?

**Solution.** No. An adjacency matrix has \(O(n^2)\) cells; an adjacency list depends on the number of edges. One must state the representation and measure size according to the right model.

## 18. Conclusion

Polynomial-time reductions preserve solvability in polynomial time: if the target problem has a polynomial-time algorithm, then the source problem also does. However, they do not automatically preserve time exponents, because the transformation may take a lot of time and inflate the target instance size by a power of the source size.

When a reduction runs in \(O(n^\gamma)\), creates a target instance of size \(O(n^\delta)\), and the target solver runs in \(O(m^\beta)\), the composed algorithm for the source problem runs in:

\[
O(n^{\max(\gamma,\delta\beta)}).
\]

Fine-grained reductions control these quantities tightly enough that an exponent improvement in the target problem yields a corresponding improvement in the source problem. Thereby, one can transfer a hardness hypothesis into a conditional lower bound for another problem.

When reading or constructing a reduction, check reduction direction, correctness, construction time, output size, parameter mapping, and the guarantee type of the target algorithm. Only when these factors are fully accounted for can one conclude that a tight time bound has been preserved.
