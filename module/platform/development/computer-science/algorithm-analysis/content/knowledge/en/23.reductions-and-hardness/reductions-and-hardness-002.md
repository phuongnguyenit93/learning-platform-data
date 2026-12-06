# Reduction direction when proving lower bounds or hardness

## Reduction direction when proving lower bounds or hardness

A reduction is a way of transforming one problem into another so that a solution for the target problem can be used to solve the source problem. The direction of transformation determines which way the hardness conclusion is transferred.

The notation:

\[
A\le_p B
\]

means that every instance of A can be transformed into an instance of B in polynomial time while preserving the correct answer. If B can be solved efficiently, then we can also solve A efficiently by transforming the input and then calling the algorithm for B.

Therefore, if A is already known to be hard, and \(A\le_p B\), then B is at least as hard as A under the reduction model being considered. This is the direction needed when trying to prove B is hard. Conversely, \(B\le_p A\) only tells us that A can solve B; that relation alone does not prove B is hard.

This lesson belongs to the chapter **Reductions and Hardness** of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also incorporates lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Reductions build a bridge between problems: we can transfer lower bounds or hardness results from an understood problem to a new problem, provided the transformation direction, correctness, and reduction cost are controlled.

After this lesson, learners can:

- Define reductions and read the notation \(A\le_p B\) correctly.
- Identify the source problem and target problem in a proof.
- Explain why \(A\le_p B\) means B is at least as hard as A.
- Distinguish the direction required when proving hardness from the direction used to transfer a fast algorithm.
- Prove correctness of a transformation using both directions of implication.
- Compute the transformation cost and the length of the new instance.
- Transfer time lower bounds when the reduction cost is sufficiently small.
- Use polynomial-time reductions to prove NP-hard and NP-complete.
- Understand the reduction example from 3SAT to CLIQUE.
- Distinguish many-one reductions from Turing reductions.
- Recognize the limitations of reductions in optimization, approximation, and exact time analysis.
- Avoid reversing the reduction direction or overlooking size blow-up.

## 1. What is a reduction?

A reduction describes how to solve a problem A using a solver for a problem B. We call:

- **Source problem A:** the original problem that needs to be solved or whose hardness is already known.
- **Target problem B:** the problem whose solver we want to use.
- **Transformation f:** converts input x of A into input y of B.
- **Solver B:** an algorithm that decides or solves problem B.
- **Interpretation step:** converts the answer or solution of B into an answer or solution for A.

Execution diagram:

    Input x of A
          |
          v
    Transformation f
          |
          v
    Input y = f(x) of B
          |
          v
    Algorithm solving B
          |
          v
    Map result back to answer of A

If the transformation and auxiliary processing steps have low cost, a fast algorithm for B yields a fast algorithm for A.

### 1.1. Reductions for decision problems

A decision problem has a Yes or No answer. For two decision problems A and B, a many-one reduction from A to B is a function f such that:

\[
\boxed{x\in A\iff f(x)\in B}
\]

This condition has two directions:

- If x is a Yes instance of A, f(x) must be a Yes instance of B.
- If x is a No instance of A, f(x) must be a No instance of B.

Equivalently, the transformation preserves the Yes/No answer.

If f is computable in polynomial time with respect to the input size, we write:

\[
A\le_m^p B
\]

or often write concisely:

\[
A\le_p B
\]

in a context discussing polynomial-time many-one reductions.

### 1.2. Why must both directions be preserved?

Suppose we only prove:

\[
x\in A\Rightarrow f(x)\in B
\]

then a Yes instance of A is transformed into a Yes instance of B, but a No instance of A might also be transformed into a Yes instance of B. When solver B answers Yes, that is not enough to conclude A is Yes.

Similarly, if we only prove the reverse direction, we have not ensured that Yes instances of A are transformed properly.

For a many-one reduction of decision problems, one must prove the equivalence:

\[
x\in A\iff f(x)\in B
\]

### 1.3. Simple example

Suppose A asks: “Is integer x divisible by 2?” and B asks: “Does integer y have remainder 0 when divided by 2?”

The transformation f(x)=x preserves the answer. This is a very simple example of a reduction; it does not show that the two problems differ significantly in hardness.

In hardness proofs, the transformation typically encodes the structure of one problem into an instance of another problem.

## 2. Reading the direction \(A\le_p B\) correctly

The notation \(A\le_p B\) is read as “A polynomial-time reduces to B”. Understand it via the question:

**If a solver for B is already available, can we use it to solve A in polynomial time?**

If the answer is Yes, the reduction direction is A to B.

Therefore:

\[
A\le_p B
\quad\Longrightarrow\quad
B\text{ is at least as hard as }A
\]

The phrase “at least as hard as” should be understood within the scope of the model and reduction type defined.

### 2.1. Mnemonic table

| What is known | Reduction to construct | Conclusion |
|---|---|---|
| A is hard, want to prove B is hard | \(A\le_p B\) | Hardness of A transfers to B |
| B is easy, want to deduce A is easy | \(A\le_p B\) | Transform x then call solver B |
| B reduces to A | \(B\le_p A\) | A can solve B if A can be solved |
| A is hard, only know \(B\le_p A\) | Wrong direction for proving B is hard | Cannot deduce B is hard yet |

### 2.2. Why does the reduction direction carry hardness meaning?

Suppose A is a problem already known to be hard. If we have a very fast algorithm for B, we can:

1. Take input x of A.
2. Compute y=f(x).
3. Run the fast algorithm for B on y.
4. Use the correctness of f to answer A.

If all these steps run efficiently, we have obtained an efficient algorithm for A. Since A is known to be hard in the model under consideration, this shows that B cannot have an efficient solver as assumed, unless the corresponding complexity classes collapse.

### 2.3. Do not mechanically read the arrow as easy-to-hard ordering

One can say A reduces to B means B is powerful enough to solve A. B is generally considered at least as hard as A. However, this relation does not assert that B is strictly harder.

Two problems can reduce to each other:

\[
A\le_p B
\quad\text{and}\quad
B\le_p A
\]

In that case, they are equivalent under polynomial-time many-one reductions within the scope under consideration.

## 3. Hardness-transfer theorem

**Theorem.** If \(A\le_p B\), then any polynomial-time algorithm solving B can be used to create a polynomial-time algorithm solving A.

Suppose:

- f is computable in polynomial time.
- The length of f(x) is bounded by a polynomial in |x|.
- B has a polynomial-time algorithm.

The algorithm solving A executes f and then calls the solver for B. The composition of two polynomial times remains polynomial.

### 3.1. Corollary on hardness

If A is NP-hard and \(A\le_p B\), then B is NP-hard.

Reason: every problem C in NP polynomial-time reduces to A. By transitivity:

\[
C\le_p A,\quad A\le_p B
\quad\Longrightarrow\quad C\le_p B
\]

Thus every problem in NP reduces to B, matching the definition of NP-hard under polynomial-time many-one reductions.

### 3.2. Proving NP-completeness requires an additional condition

To prove B is NP-complete, two things are needed:

1. Prove B is NP-hard.
2. Prove B belongs to NP.

Reducing from a known NP-complete problem only completes the NP-hard part. We still must show that a certificate for a Yes instance of B can be verified in polynomial time.

### 3.3. Inference example

Suppose A is 3SAT, a known NP-complete problem, and we construct:

\[
3SAT\le_p B
\]

Then B is NP-hard. If we also prove \(B\in NP\), we conclude B is NP-complete.

If we only construct:

\[
B\le_p 3SAT
\]

then the result shows that B can be solved using a 3SAT solver. This does not prove B is NP-hard.

## 4. Example: reduction from 3SAT to CLIQUE

We illustrate the reduction direction with a familiar transformation:

\[
\boxed{3SAT\le_p CLIQUE}
\]

### 4.1. Source problem 3SAT

A 3SAT instance is a Boolean formula in conjunctive form of clauses, each clause having at most three literals:

\[
\varphi=C_1\land C_2\land\cdots\land C_k
\]

A literal is a variable \(x\) or its negation \(\neg x\).

Question: is there an assignment of True/False values to the variables so that the entire formula \(\varphi\) is true?

### 4.2. Target problem CLIQUE

A CLIQUE instance consists of an undirected graph G=(V,E) and an integer t.

Question: does G have a clique consisting of at least t vertices?

A clique is a set of vertices such that every pair of distinct vertices in the set has an edge between them.

### 4.3. Graph construction

For a formula with k clauses, create one vertex for each literal occurrence in each clause.

If each clause has exactly three literals, the number of vertices is 3k. For ease of interpretation, we label each vertex with the pair (clause, literal).

Create an edge between two vertices if and only if:

1. The two vertices belong to two different clauses.
2. The two corresponding literals do not contradict each other.

For example, literal x and literal \(\neg x\) contradict each other, so do not add an edge between those two vertices. Two literals y and z do not negate each other, so an edge can be added if they belong to two different clauses.

Set the target:

\[
t=k
\]

### 4.4. Why does a satisfiable formula give a clique of size k?

Suppose \(\varphi\) is satisfiable. In each clause C_i, at least one literal must be true under the chosen assignment.

Choose one vertex representing a true literal in each clause. We select exactly k vertices, with each clause contributing one vertex.

No two selected literals can contradict each other, because an assignment cannot make both x and \(\neg x\) true simultaneously. They also belong to different clauses. By the construction rules, every pair of selected vertices has an edge.

Therefore, these k vertices form a clique of size k.

### 4.5. Why does a clique of size k make the formula satisfiable?

Suppose the graph has a clique consisting of k vertices.

There are no edges between two vertices belonging to the same clause. Since every pair of vertices in the clique must have an edge, the clique cannot contain two vertices from the same clause.

There are k clauses and the clique has k vertices, so the clique must contain exactly one vertex from each clause.

By the edge-creation rule, the literals corresponding to these vertices do not contradict each other. Therefore we can assign values to the variables so that all selected literals are true: if x is chosen, set x=True; if \(\neg x\) is chosen, set x=False. Unconstrained variables can be assigned arbitrarily.

Each clause has a selected literal and that literal is true. Hence the entire formula is satisfiable.

### 4.6. Equivalence conclusion

We have proved:

\[
\varphi\in3SAT
\iff
(G,k)\in CLIQUE
\]

The transformation creates O(k) vertices. There are at most O(k²) pairs of vertices to examine for adding edges, so the construction time is polynomial in the formula size.

Therefore:

\[
3SAT\le_p CLIQUE
\]

Since 3SAT is NP-complete, CLIQUE is NP-hard. Combined with proving CLIQUE belongs to NP, we can conclude CLIQUE is NP-complete.

### 4.7. What happens if the direction is reversed?

If the goal is to prove CLIQUE is hard, the transformation just shown has the right direction: take a 3SAT formula and create a CLIQUE instance.

If we only transform a CLIQUE instance into a 3SAT instance, i.e.:

\[
CLIQUE\le_p3SAT
\]

then we have only proved that a 3SAT solver can be used to solve CLIQUE. This does not show CLIQUE is hard; the target problem 3SAT is already a known hard problem.

A reverse reduction can still be useful for another goal, such as proving CLIQUE is no harder than 3SAT under the reduction considered, but it does not replace an NP-hardness proof for CLIQUE.

## 5. Reductions as algorithm simulation

One can verify the reduction direction by writing an algorithm that solves the source problem from the solver of the target problem.

Suppose \(A\le_p B\) via function f. Algorithm solving A:

    Solve-A(x):
        y = f(x)
        answer = Solve-B(y)
        return answer

If f preserves Yes/No, the result of Solve-B(y) is the answer for x.

### 5.1. Correctness

One must prove:

\[
x\in A\iff f(x)\in B
\]

When Solve-B answers correctly for f(x), algorithm Solve-A also answers correctly for x.

### 5.2. Complexity

Let:

- \(n=|x|\): input size of A.
- \(r(n)\): time to compute f.
- \(s(n)\): upper bound on the size of f(x).
- \(T_B(m)\): time of solver B on an input of size m.

Then:

\[
\boxed{
T_A(n)=O(r(n)+T_B(s(n)))
}
\]

This formula is the basis for transferring both polynomial-time computability results and quantitative time bounds.

### 5.3. Size blow-up

The transformation must produce an instance of B with controlled size. If f creates an output whose length is exponential in n, a polynomial-time algorithm in the output size can become an exponential-time algorithm in the original input size.

For a polynomial-time reduction, we need:

\[
r(n)\le n^{O(1)}
\]

and:

\[
s(n)\le n^{O(1)}
\]

Not only the time to compute f, but also the output size must be polynomially bounded.

### 5.4. Post-processing step

Some reductions do not merely need a Yes/No answer, but also need to convert a certificate or solution from B back to A. In that case, the post-processing cost must also be counted.

For many-one reductions of decision problems, the transformation f preserves the answer, so one only needs to return Yes/No. For search or optimization problems, one must specify how to convert the solution and prove that the resulting solution is valid.

## 6. Using reductions to transfer time lower bounds

Reductions are not only used for NP-hardness. They can also transfer quantitative lower bounds between problems.

Suppose:

- A has a worst-case time lower bound \(L_A(n)\).
- \(A\le B\) via transformation f.
- Transformation cost is r(n).
- Maximum size of the instance of B created from an input of A of size n is s(n).
- \(T_B^{\le s(n)}\) is the worst-case time of solver B on instances of size at most s(n).

Simulating A using B gives:

\[
T_A(n)\le c\left(r(n)+T_B^{\le s(n)}\right)
\]

for a positive constant c. Because every algorithm solving A must spend at least \(L_A(n)\), we have:

\[
T_B^{\le s(n)}\ge\frac{L_A(n)}c-r(n)
\]

understood as a bound on the instances of B that can be generated from the corresponding inputs of A. In particular, if \(r(n)=o(L_A(n))\), then \(T_B^{\le s(n)}=\Omega(L_A(n))\).

### 6.1. Conditions for transferring a lower bound

To conclude a meaningful lower bound for B, check:

1. The reduction preserves the answer or solution.
2. The transformation cost is smaller than the bound to be proved, or at least does not mask it.
3. The size of the B instance has a sufficiently clear relation to the input size of A.
4. Post-processing cost is accounted for.
5. The computational models of the two bounds are compatible.

If the transformation cost is already larger than the lower bound of A, we cannot deduce a corresponding bound for solver B because the time-consuming part could lie entirely in the transformation step.

### 6.2. Example of transformation cost

Suppose a problem A has a lower bound \(\Omega(n\log n)\), but the transformation to B takes O(n²) time.

If we use a very fast algorithm for B, simulating A can still take O(n²) just to construct the instance of B. Therefore, the \(\Omega(n\log n)\) lower bound of A does not force solver B to spend \(\Omega(n\log n)\).

To transfer that lower bound usefully, we need a transformation with lower cost, such as O(n), or another quantitative argument controlling total time.

### 6.3. Tracking output size

Suppose the instances of B generated in a family of hard inputs have size:

\[
m(n)=\Theta(n^c)
\]

and the lower bound of A is \(\Omega(n^d)\). If the reduction cost is significantly smaller, from \(n=\Theta(m^{1/c})\) we get:

\[
T_B(m)=\Omega(m^{d/c})
\]

on the family of instances generated by the reduction. A sufficiently tight size relation is needed, such as \(m(n)=\Theta(n^c)\), or an appropriate padding argument. Simply knowing \(|f(x)|\le n^c\) is not enough to directly deduce a bound in terms of the exact size m.

One must not simply replace n with m while ignoring the relation between the two sizes.

### 6.4. Lower bounds in terms of number of operations

If a reduction produces an instance of B of linear size in n using only O(n) operations, while A requires \(\Omega(n\log n)\) operations, then solver B must perform enough work to simulate the part exceeding the transformation cost.

This is a common pattern of argument when proving a problem is at least as hard as one with an existing lower bound.

## 7. Reductions and NP-hardness

A problem B is NP-hard if every problem in NP can reduce to B under the chosen type of reduction, usually polynomial-time many-one reductions.

A common proof pattern:

1. Choose a problem A already known to be NP-complete.
2. Construct a polynomial-time reduction \(A\le_p B\).
3. Prove that the transformation preserves the answer.
4. Prove that the transformation runs in polynomial time.
5. Conclude B is NP-hard.
6. If wanting to conclude B is NP-complete, additionally prove \(B\in NP\).

### 7.1. Why is a single known NP-complete problem enough?

Because A is NP-complete, every C in NP has:

\[
C\le_p A
\]

If we also have:

\[
A\le_p B
\]

then transitivity gives:

\[
C\le_p B
\]

Thus every problem in NP reduces to B. This is precisely the NP-hard condition.

### 7.2. B does not need to be in NP to be NP-hard

NP-hard does not require B itself to belong to NP. An optimization problem or a problem outside NP can still be NP-hard under the appropriate reduction definition.

If one wants to use the term NP-complete, B must be both NP-hard and in NP.

### 7.3. Proving B belongs to NP

For a decision problem B, one must show:

- Every Yes instance has a polynomial-size certificate.
- There is a deterministic polynomial-time verifier.
- The verifier accepts valid certificates and rejects invalid certificates.

For example, for CLIQUE, the certificate is a list of t vertices. The verifier checks that the vertices belong to the graph and every pair in the list has an edge, taking O(t²) edge lookups when using an appropriate representation.

## 8. Many-one and Turing reductions

Not all reductions have the same power.

### 8.1. Many-one reduction

A many-one reduction transforms an instance x of A into exactly one instance f(x) of B. The answer of B directly gives the answer of A:

\[
x\in A\iff f(x)\in B
\]

This is the type of reduction commonly used in basic NP-hardness proofs.

### 8.2. Turing reduction

A Turing reduction allows an algorithm solving A to call a solver for B as an oracle multiple times, possibly using previous results to construct subsequent queries.

A Turing reduction can be more powerful than a many-one reduction because it does not need to pack all of problem A into a single instance of B.

### 8.3. Consequence for direction

If A Turing-reduces to B, an oracle for B suffices to solve A. Therefore, an efficient algorithm for B can also be used to solve A in the corresponding reduction model.

However, when stating NP-hard or NP-complete, one must state the type of reduction being used. Standard results are usually stated under polynomial-time many-one reductions.

### 8.4. Do not interchange reduction types

A proof using multiple adaptive queries is not automatically a many-one proof. If a theorem requires many-one, one must construct a single target instance and prove equivalence.

## 9. Transitivity of reductions

If:

\[
A\le_p B
\quad\text{and}\quad
B\le_p C
\]

then:

\[
\boxed{A\le_p C}
\]

Suppose f transforms instances of A into B and g transforms instances of B into C. We use the composition:

\[
h(x)=g(f(x))
\]

Correctness:

\[
x\in A
\iff f(x)\in B
\iff g(f(x))\in C
\]

Since both f and g are computable in polynomial time and the output size of f is polynomially bounded, the composition h also runs in polynomial time.

### 9.1. Chains of reductions

If:

\[
A\le_p B,\quad B\le_p C,\quad C\le_p D
\]

then:

\[
A\le_p D
\]

This allows constructing a chain of hardness proofs. We can use the known result of A to prove D is hard, provided every arrow goes in the right direction and each transformation satisfies the conditions.

### 9.2. Inference diagram

    A is known NP-hard
          |
          | A <=p B
          v
    B is NP-hard
          |
          | B <=p C
          v
    C is NP-hard

Each arrow must have a proved transformation. One cannot deduce hardness of the final node if any arrow is reversed.

## 10. Choosing a suitable source problem

To prove B is hard, choose A such that:

- A already has a proved hardness result.
- A has a structure suitable for encoding into B.
- The transformation from A to B is easy to describe and prove.
- The size of the new instance grows not too quickly.
- The constraints of A are accurately represented in B.

### 10.1. Choosing a problem with known hardness

Usually use a familiar NP-complete problem such as 3SAT, CLIQUE, VERTEX-COVER, HAMILTONIAN-CYCLE, or SUBSET-SUM, depending on the structure of B.

One does not need to pick the source problem that looks closest to B in name. What matters is having a valid and provable encoding.

### 10.2. Choosing a convenient transformation direction

If B describes a graph structure, one can choose A to be a logic problem or combinatorial problem whose constraints can be encoded as vertices, edges, or weights.

If B describes scheduling, one can choose a source problem with choices and conflicts that can be encoded as resources and time slots.

Start from the question: “If there is a solver for B, how do we use it to solve A?” This question usually helps determine the right direction.

### 10.3. Avoid choosing an overly complex source

A source problem known to be NP-hard whose transformation is very hard to prove can make the proof long and error-prone. Choosing a source with a matching structure usually clarifies both directions of correctness.

## 11. Proving correctness of a reduction

A transformation usually requires two proof parts.

Suppose f maps instance x of A to instance y=f(x) of B.

### 11.1. Forward direction

Suppose x is a Yes instance of A. From a solution of A, construct or deduce a solution of B.

Goal:

\[
x\in A\Rightarrow f(x)\in B
\]

### 11.2. Reverse direction

Suppose f(x) is a Yes instance of B. From a solution of B, construct or deduce a solution of A.

Goal:

\[
f(x)\in B\Rightarrow x\in A
\]

This direction is usually where one detects whether the transformation creates spurious solutions.

### 11.3. Proving cost

After proving equivalence, analyze:

- Number of objects created.
- Number of edges, constraints, or elements added.
- Cost of checking pairs.
- Cost of encoding data.
- Output size.
- Execution time of each step.

If input A has size n, one must prove these quantities are bounded by a polynomial in n.

### 11.4. Template

A reduction proof can be presented as:

**Construction:** From instance x of A, create instance y=f(x) of B according to rule ...

**Correctness:** Prove x is Yes if and only if y is Yes.

**Complexity:** The transformation creates at most ... objects and ... relations, hence runs in polynomial time.

**Conclusion:** \(A\le_p B\). Since A is already known to be NP-hard, B is NP-hard.

## 12. Reductions for optimization problems

An optimization problem asks to find a best solution according to an objective function, rather than just answering Yes/No.

For example:

- Find the largest clique.
- Find the shortest path.
- Find a schedule with minimum total tardiness.
- Find a vertex cover of minimum size.

A transformation between two optimization problems needs to preserve more information than just keeping the Yes/No answer unchanged.

### 12.1. Preserving solutions

An optimization reduction usually needs to show:

- Feasible solutions of A transform into feasible solutions of B.
- Solutions of B can be mapped back into solutions of A.
- Objective values are related by a defined formula or bound.
- An optimal solution of B helps deduce an optimal solution of A.

Not every many-one reduction between decision versions automatically gives a reduction between optimization versions.

### 12.2. Decision threshold

An optimization problem can be turned into a decision problem using a threshold K.

For example, for the maximum clique problem, the decision question is:

“Does the graph have a clique of size at least K?”

If the optimization version can be solved, we can answer the decision version by comparing the optimal value with K.

The reverse direction may require multiple decision queries or binary search on the threshold, depending on the value domain and how the solution is extracted.

### 12.3. Approximation-preserving reductions

In studying approximation algorithms, reductions are needed that preserve the relationship between solution qualities, such as:

\[
\text{OPT}_B \quad\text{and}\quad \text{OPT}_A
\]

A reduction that only preserves the existence of exact solutions may not preserve the approximation ratio. Therefore, when proving hardness of approximation, one must state the specific type of reduction and how it transforms the objective value.

## 13. Reductions and finer quantitative lower bounds

NP-hardness tells us there is no polynomial-time algorithm if \(P\ne NP\), but it usually does not immediately provide a time bound such as \(\Omega(n^2)\) or \(\Omega(n\log n)\).

To prove quantitative bounds, a reduction is needed that keeps size and time sufficiently tight.

### 13.1. Fine-grained reduction

A fine-grained reduction precisely controls:

- Source input size.
- Target input size.
- Transformation cost.
- Number of calls to the target solver.
- Assumed time improvement.

The goal is to show that a significantly faster algorithm for B would yield an algorithm faster than assumed for A.

### 13.2. Reasoning example

Suppose A has a conjectured lower bound of \(n^2\) in a specific model. If each instance of A of size n is transformed into an instance of B of size \(\Theta(n)\) in O(n) time, and an algorithm for B runs in \(O(m^{2-\varepsilon})\), then the simulation solves A in:

\[
O(n+n^{2-\varepsilon})
=O(n^{2-\varepsilon})
\]

This contradicts the lower-bound conjecture for A. Therefore B cannot have an \(O(m^{2-\varepsilon})\) time algorithm if the source conjecture is true.

This is a form of conditional argument based on a complexity hypothesis. One must not present that hypothesis as a proved theorem.

### 13.3. Reduction cost must not mask the improvement

If the transformation takes O(n²), then even if solver B runs very fast, the simulated algorithm for A can still take O(n²). In that case we cannot deduce a contradiction with the source lower bound.

To transfer a fine-grained bound, the reduction cost usually must be smaller than the target time or controlled by another analysis.

## 14. Different types of conclusions from the same reduction

Suppose \(A\le_p B\) has been proved. Depending on known information, we can conclude:

| Additional information | Valid conclusion |
|---|---|
| A is in P | Not enough to conclude B is in P |
| B is in P | A is in P |
| A is NP-hard | B is NP-hard |
| B is in NP and A is NP-hard | B is NP-complete |
| A has a quantitative lower bound | Can transfer to B if reduction cost and size are suitable |
| B is NP-hard | Does not deduce A is NP-hard from \(A\le_p B\) alone |
| A is NP-complete | B is NP-hard, not yet enough to conclude B is in NP |

Point to remember: a reduction allows transferring solvability from the target problem back to the source problem; therefore, hardness is transferred from source to target.

## 15. Equivalence relation under reductions

If both directions hold:

\[
A\le_p B
\quad\text{and}\quad
B\le_p A
\]

then A and B are equivalent under polynomial-time many-one reductions.

This means each problem can be solved in polynomial time using a solver for the other problem, with polynomial-time transformation cost.

### 15.1. Does not mean the two problems are identical

Two problems can have very different formulations, data structures, outputs, and concrete algorithms. Equivalence under reduction only says they can simulate each other within the scope of the reduction.

### 15.2. Equivalence does not determine time constants

A reduction can increase the input size significantly. Therefore, two problems equivalent under polynomial-time reductions can differ greatly in practical running time or fine-grained asymptotic bounds.

### 15.3. NP-hardness equivalence

If A and B are NP-complete, they polynomial-time reduce to each other by the standard definition. However, to prove a new problem is NP-complete, we usually only need one direction from a known NP-complete problem to the new problem, and then prove the new problem belongs to NP.

## 16. Procedure for checking reduction direction

Before writing a proof, answer in order:

1. Which problem is already known to be hard?
2. Which problem are we trying to prove hard?
3. If there is a solver for the target problem, can we solve the source problem?
4. Which problem's input does the transformation receive?
5. Which problem's input does the transformation produce?
6. Is the Yes/No answer preserved in both directions?
7. Does the transformation run in polynomial time?
8. At most how much does the output size grow?
9. Is there a post-processing or solution-extraction step?
10. Does the reduction type match the theorem to be applied?
11. If transferring a time bound, is the transformation cost smaller than the bound to be proved?
12. If concluding NP-complete, has the target problem been proved to belong to NP?

### 16.1. Question to check the arrow direction

Try assuming there is a very fast algorithm for B.

- Can we use it to solve A?
- If yes, then A reduces to B.
- If A is already known to be hard, B must be at least as hard as A.

This is a way to self-check the reduction direction before starting a proof.

## 17. Common mistakes

1. **Reversing the reduction direction.** To prove B is hard from A being hard, we need \(A\le_p B\), not \(B\le_p A\).
2. **Proving only one direction of correctness.** A many-one reduction for decision problems requires \(x\in A\iff f(x)\in B\).
3. **Not clearly stating source and target problems.** Readers do not know where the transformation is going from and to.
4. **Describing only how to build the instance without proving equivalence.** Constructing a structure is not enough to prove a reduction.
5. **Ignoring construction cost.** The transformation must run in polynomial time to use a polynomial-time reduction.
6. **Ignoring output size.** A solver B running in polynomial time in the new input only makes A run in polynomial time if the new input has polynomial size.
7. **Confusing NP-hard with NP-complete.** NP-complete requires the additional condition of belonging to NP.
8. **Thinking B is NP-hard implies every problem A reducing to B is NP-hard.** Hardness conclusions do not transfer backward in that direction.
9. **Using a Turing reduction when a theorem requires many-one.** The reduction type must match.
10. **Ignoring the solution-mapping step.** For search or optimization problems, one must show how to recover a valid solution.
11. **Transferring time bounds without subtracting reduction cost.** Transformation cost can dominate total time.
12. **Not tracking the size relation between n and m.** Bounds in n must be accurately converted to the instance size of B.
13. **Using a decision reduction to conclude hardness of approximation.** An appropriate approximation-preserving reduction is required.
14. **Treating NP-hard as meaning no algorithm exists.** NP-hard does not mean unsolvable; it speaks to complexity consequences if an algorithm in a certain class exists.
15. **Treating polynomial-time reduction as guaranteeing fast practical execution.** High-degree polynomials or large constants can still be very expensive.
16. **Not checking transitivity of steps.** Each arrow in a reduction chain must be proved separately.

## 18. Self-check exercises

### Exercise 1: Reading notation

What does \(A\le_p B\) mean?

**Answer:**

There exists a polynomial-time computable transformation, preserving the answer, that takes an instance of A to an instance of B. If B can be solved efficiently, then A can be solved efficiently.

### Exercise 2: Direction for proving NP-hardness

A is known to be NP-complete. To prove B is NP-hard, which direction should be constructed?

**Answer:**

\[
A\le_p B
\]

One must transform instances of A into instances of B.

### Exercise 3: Reverse direction

If one only proves \(B\le_p A\) and A is NP-hard, can one conclude B is NP-hard?

**Answer:**

No. The result only tells us that a solver for A can be used to solve B. It does not transfer hardness from A to B.

### Exercise 4: Proving NP-completeness

Besides proving A is NP-complete and \(A\le_p B\), what else must be proved to conclude B is NP-complete?

**Answer:**

One must additionally prove \(B\in NP\).

### Exercise 5: Two-way correctness

For a many-one reduction of decision problems, what is the answer-preservation condition?

**Answer:**

\[
x\in A\iff f(x)\in B
\]

Both forward and reverse directions must be proved.

### Exercise 6: Simulation cost

Transformation f takes O(n²), the instance of B has size O(n²), and solver B takes O(m). What is the simulation time for A?

**Answer:**

\[
O(n^2)+O(n^2)=O(n^2)
\]

since m=O(n²).

### Exercise 7: Output size

Why must a polynomial-time reduction control the size of f(x), besides the time to compute f?

**Answer:**

Solver B runs in polynomial time in the size of the new instance. If f(x) has exponential size in n, polynomial time in m can become exponential time in n.

### Exercise 8: 3SAT to CLIQUE

In the reduction from 3SAT to CLIQUE, how many vertices are created when the formula has k clauses, each with three literals?

**Answer:**

There are 3k vertices, one vertex created for each literal occurrence.

### Exercise 9: Edge creation condition

Why is no edge added between two vertices representing literal x and \(\neg x\)?

**Answer:**

The two literals contradict each other and cannot both be true under an assignment. A clique chooses compatible literals so it must not contain that pair.

### Exercise 10: Clique of size k

Why must a clique of size k in the constructed graph choose exactly one vertex from each of the k clauses?

**Answer:**

There are no edges between two vertices from the same clause. A clique cannot choose two vertices from the same clause. There are k vertices and k clauses, so each clause contributes exactly one vertex.

### Exercise 11: Transitivity

If \(A\le_p B\) and \(B\le_p C\), what do we conclude?

**Answer:**

\[
A\le_p C
\]

Using the composition of the two transformations.

### Exercise 12: Transferring lower bounds

A has lower bound \(\Omega(n\log n)\), but transforming A to B takes O(n²). Can we deduce that solver B requires \(\Omega(n\log n)\)?

**Answer:**

Not from that argument. The reduction cost O(n²) is already larger than the source bound, so it could account for the entire simulation time of A.

### Exercise 13: Turing reduction

An algorithm solving A is allowed to call solver B multiple times, with later queries depending on earlier query results. Is this the basic many-one form?

**Answer:**

No. This is characteristic of a Turing reduction. Many-one creates a single B instance from each A instance.

### Exercise 14: NP-hard and NP-complete

A problem B has been proved NP-hard but has not been proved to belong to NP. Can B be called NP-complete?

**Answer:**

No. One must additionally prove \(B\in NP\).

### Exercise 15: Direction for using a fast algorithm

If \(A\le_p B\) and B has a polynomial-time algorithm, what do we deduce?

**Answer:**

A also has a polynomial-time algorithm: transform the input of A into an instance of B, run solver B, and return the result.

### Exercise 16: Checking the arrow direction

To prove scheduling problem B is hard using a partitioning problem A already known to be NP-hard, which question should we ask first?

**Answer:**

“How do we transform an instance of A into an instance of B so that the answer is preserved?” If a polynomial-time transformation can be built, we have \(A\le_p B\), the right direction to transfer hardness.

## 19. Conclusion on reduction direction when proving lower bounds or hardness

A reduction \(A\le_p B\) means we can transform an instance of A into an instance of B in polynomial time and preserve the answer. Therefore, an efficient solver for B yields an efficient solver for A. Hardness is transferred from the source problem A to the target problem B.

To prove B is NP-hard from a problem A already known to be NP-hard, one must construct:

\[
A\le_p B
\]

and prove the transformation is correct in both directions, runs in polynomial time, and produces an input of polynomial size. To conclude B is NP-complete, one must also prove B belongs to NP. The example \(3SAT\le_p CLIQUE\) creates a vertex for each literal occurrence and connects compatible literals from different clauses; the formula is satisfiable if and only if the graph has a clique of size equal to the number of clauses.

Reductions also transfer time lower bounds if the transformation cost and size blow-up are sufficiently small. One must account for the post-processing step and express the bound in terms of the target input size. A polynomial-time reduction suffices for NP-hardness conclusions, but may not suffice to transfer a fine-grained time bound if the transformation cost is already larger than the source bound.

Before finalizing a proof, ask yourself: “If I have a solver for the target problem, can I solve the source problem?” The answer determines the arrow direction. Maintaining this correct direction, proving two-way answer preservation, and controlling reduction cost are the foundation for transferring hardness results accurately.
