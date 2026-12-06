# Reductions as transforming one problem into another

*Chapter: Reductions and Hardness*

A new problem can be difficult to analyze because we do not yet know any efficient algorithm to solve it. Instead of starting from scratch, we can transform each instance of the new problem into an instance of a well-understood problem. If the transformation preserves the answer and runs fast enough, an algorithm that solves the target problem becomes an algorithm that solves the original problem.

That transformation is called a **reduction**. For two decision problems \(A\) and \(B\), a polynomial-time many-one reduction from \(A\) to \(B\), denoted:

\[
A\le_p B,
\]

is a polynomial-time computable function \(f\) such that for every valid input \(x\):

\[
\boxed{x\in A\iff f(x)\in B.}
\]

The biconditional ensures that the transformation preserves the YES/NO answer. If there is an efficient algorithm for \(B\), we can solve \(A\) by computing \(f(x)\), calling the algorithm for \(B\), and then using that result as the answer for \(A\).

The direction of the reduction is very important. From \(A\le_p B\), we deduce that \(B\) is at least as hard as \(A\) in the appropriate sense: if \(A\) is already hard, \(B\) must also be hard. Conversely, if \(B\) is easy, then \(A\) is also easy. Reversing the direction of the reduction reverses the conclusion about hardness.

This lesson belongs to the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Reductions connect algorithm construction with proving lower bounds and classifying problem hardness.

## 1. Problems as a set of YES instances

A decision problem can be modeled as a set \(L\) consisting of input encodings whose answer is YES:

\[
L=\{x\mid \text{the answer for input }x\text{ is YES}\}.
\]

For example, the Vertex Cover problem:

- Input: an undirected graph \(G=(V,E)\) and an integer \(k\).
- Question: is there a vertex set \(C\subseteq V\), \(|C|\le k\), such that every edge has at least one endpoint in \(C\)?

The set of all pairs \((G,k)\) with a YES answer is the language of the problem.

A reduction transforms an encoding \(x\) of problem \(A\) into an encoding \(f(x)\) of problem \(B\). To be a valid many-one reduction, the transformation must preserve membership/non-membership in the language:

\[
x\in L_A\iff f(x)\in L_B.
\]

Preserving only one direction is not enough. Both directions are required so that the result of problem \(B\) accurately answers problem \(A\).

## 2. Polynomial-time many-one reductions

A polynomial-time many-one reduction from \(A\) to \(B\) consists of:

1. A transformation function \(f\) taking an input of \(A\).
2. An algorithm computing \(f(x)\) in polynomial time with respect to the encoding size of \(x\).
3. A proof that:

\[
x\in A\iff f(x)\in B.
\]

Notation:

\[
A\le_p B.
\]

“Many-one” means that each input of \(A\) is transformed into exactly one input of \(B\). After that, only one instance of \(B\) needs to be solved.

If \(f\) takes time \(T_f(n)\), produces an output of size \(m(n)\), and the algorithm solving \(B\) takes time \(T_B(m)\), the resulting algorithm for \(A\) takes time:

\[
T_A(n)=T_f(n)+T_B(m(n))+T_{\mathrm{decode}}(n).
\]

For a polynomial-time reduction, \(T_f(n)\), \(m(n)\), and the decoding cost are all bounded by polynomials in \(n\). If \(B\) has a polynomial-time algorithm, \(A\) also has a polynomial-time algorithm.

## 3. Structure of an algorithm using a reduction

Suppose we need to solve \(A\) and already have a solver for \(B\). We construct:

~~~text
solve_A(x):
    y = reduce_A_to_B(x)
    answer_B = solve_B(y)
    return answer_B
~~~

This short pseudocode relies on three obligations:

- The function reduce_A_to_B must always produce a valid input of \(B\).
- The YES/NO result of \(y\) must be equivalent to the result of \(x\).
- The total time of the transformation step and the solver call must lie within the desired bound.

If the reduction produces an output whose size grows exponentially in \(n\), a solver for \(B\) that runs in polynomial time with respect to the output size does not necessarily yield a polynomial-time algorithm with respect to the original input size. Therefore, both the transformation time and the output size must be bounded.

## 4. Proving a reduction requires two directions

For a reduction \(A\le_p B\), we usually prove two statements:

**Forward direction:**

\[
x\in A\Rightarrow f(x)\in B.
\]

If the original input is YES, the transformed input must also be YES.

**Reverse direction:**

\[
f(x)\in B\Rightarrow x\in A.
\]

If the transformed input is YES, the original input must also be YES.

The two directions combine into:

\[
x\in A\iff f(x)\in B.
\]

For problems with witnesses (certificates), a common proof pattern is:

- From a valid witness for \(x\), construct a valid witness for \(f(x)\).
- From any valid witness for \(f(x)\), deduce a valid witness for \(x\).

The reverse direction is usually the harder part because one must rule out the possibility that the transformed input has a “spurious” solution that does not correspond to a solution of the original problem.

## 5. Example 1: Reducing Independent Set to Vertex Cover

We define the two problems:

**Independent Set**

- Input: an undirected graph \(G=(V,E)\) and an integer \(k\).
- Question: is there a set \(S\subseteq V\), \(|S|\ge k\), such that no edge connects two vertices in \(S\)?

**Vertex Cover**

- Input: an undirected graph \(G=(V,E)\) and an integer \(t\).
- Question: is there a set \(C\subseteq V\), \(|C|\le t\), such that every edge has at least one endpoint in \(C\)?

Assume valid inputs satisfy \(0\le k\le|V|\). We transform:

\[
f(G,k)=(G,|V|-k).
\]

The graph remains unchanged; only the size threshold is changed.

### 5.1. Complement lemma

For any set \(S\subseteq V\):

\[
\boxed{
S\text{ is an Independent Set}
\iff
V\setminus S\text{ is a Vertex Cover}.
}
\]

**First direction.** Suppose \(S\) is an independent set. No edge has both endpoints in \(S\). Therefore, for every edge, at least one endpoint lies outside \(S\), i.e., in \(V\setminus S\). Thus \(V\setminus S\) covers every edge and is a vertex cover.

**Second direction.** Suppose \(V\setminus S\) is a vertex cover. If there were an edge connecting two vertices both in \(S\), that edge would have no endpoint in \(V\setminus S\), contradicting that \(V\setminus S\) covers every edge. Therefore, no edge connects two vertices in \(S\), so \(S\) is an independent set.

### 5.2. Preserving the threshold

We have:

\[
|S|\ge k
\]

if and only if:

\[
|V\setminus S|=|V|-|S|\le|V|-k.
\]

Combining with the lemma:

\[
\begin{aligned}
&(G,k)\text{ is a YES instance of Independent Set}\\
\iff{}&(G,|V|-k)\text{ is a YES instance of Vertex Cover}.
\end{aligned}
\]

Therefore:

\[
\boxed{\text{Independent Set}\le_p\text{Vertex Cover}.}
\]

### 5.3. Transformation cost

We only need to obtain the number of vertices and replace the threshold value \(k\) with \(|V|-k\). Integer subtraction takes polynomial time in the bit length of the numbers. If the output references the same graph representation, the transformation outside the subtraction is very small; if the graph must be copied, the cost is \(O(|V|+|E|)\) with an adjacency list. In both approaches, the output size and transformation time are polynomial in the input size.

If a copy of the graph must be created rather than passing by reference, the copying cost is \(O(|V|+|E|)\) with an adjacency list or proportional to the size of the representation used. In both approaches, the output size grows only polynomially.

## 6. Numerical example for Independent Set and Vertex Cover

Consider the graph with:

\[
V=\{a,b,c,d\}
\]

and:

\[
E=\{\{a,b\},\{b,c\},\{c,d\}\}.
\]

The set:

\[
S=\{a,c\}
\]

is an independent set of size 2 because there is no edge connecting \(a\) and \(c\).

The complement:

\[
C=V\setminus S=\{b,d\}
\]

is a vertex cover of size 2:

- Edge \(\{a,b\}\) is covered by \(b\).
- Edge \(\{b,c\}\) is covered by \(b\).
- Edge \(\{c,d\}\) is covered by \(d\).

With \(k=2\), the reduction produces the threshold:

\[
t=|V|-k=4-2=2.
\]

Both answers are YES. If an algorithm solving Vertex Cover answers YES for \((G,2)\), we can conclude that Independent Set answers YES for \((G,2)\).

## 7. Example 2: Reducing 3SAT to Independent Set

This example illustrates a reduction that constructs a new structured graph from a logical formula.

Given a 3-CNF formula:

\[
\varphi=C_1\land C_2\land\cdots\land C_m,
\]

where each clause \(C_i\) is the OR of exactly three literal occurrences. A literal is a variable \(x\) or its negation \(\neg x\).

We want to decide whether the formula is satisfiable.

### 7.1. Graph construction

For each literal occurrence in each clause, create a vertex. Since there are \(m\) clauses and each clause has three literals, the graph has \(3m\) vertices.

Add edges according to two rules:

1. Connect the three vertices belonging to the same clause into a clique, so that an independent set cannot select more than one literal from the same clause.
2. Connect two vertices if they represent opposite literals, such as \(x\) and \(\neg x\), so that an independent set cannot select two conflicting literals.

Set the threshold:

\[
k=m.
\]

The reduction produces the input \((G,m)\) of Independent Set.

### 7.2. If the formula is satisfiable, the graph has an independent set of size m

Suppose there is an assignment that makes every clause true. In each clause, choose one literal that has the value TRUE.

We select exactly one vertex for each clause, for a total of \(m\) vertices.

- No two selected vertices belong to the same clause because only one vertex is chosen per clause.
- No two selected literals are opposites because an assignment cannot make both \(x\) and \(\neg x\) TRUE simultaneously.

Therefore, no edge connects any two selected vertices. They form an independent set of size \(m\).

### 7.3. If the graph has an independent set of size m, the formula is satisfiable

Suppose the graph has an independent set \(S\) with \(|S|\ge m\).

In each clause, the three vertices form a clique, so \(S\) selects at most one vertex from that clause. There are \(m\) clauses, so:

\[
|S|\le m.
\]

Combining with \(|S|\ge m\), it follows that \(|S|=m\) and \(S\) selects exactly one literal from each clause.

The vertices in the independent set have no edges between opposite literals. Thus the selected literals do not conflict. We can assign the variables so that every selected literal is TRUE; any unconstrained variables can be assigned arbitrarily.

Each clause has a selected literal and that literal is TRUE, so every clause is TRUE. Therefore the formula is satisfiable.

We have proved:

\[
\boxed{
\varphi\in3SAT
\iff
(G,m)\in IndependentSet.
}
\]

### 7.4. Construction time

There are \(3m\) vertices. Each clause creates three internal edges. Edges connecting opposite literals can be created by indexing by variable and sign of the literal; the number of occurrence pairs does not exceed the square of the number of occurrences, so it remains polynomial in the formula size.

Because the graph is constructed in polynomial time and the YES condition is preserved:

\[
3SAT\le_p IndependentSet.
\]

## 8. Why does the direction of reduction determine the hardness conclusion?

Suppose:

\[
A\le_p B.
\]

We can solve \(A\) by:

1. Transforming input \(x\) into \(f(x)\).
2. Solving \(B\) on \(f(x)\).
3. Returning the result of \(B\).

Therefore, if \(B\) has a polynomial-time algorithm, then \(A\) also has a polynomial-time algorithm:

\[
B\in P\Rightarrow A\in P.
\]

Taking the logical contrapositive:

\[
A\notin P\Rightarrow B\notin P,
\]

when phrased under the assumption that \(A\) has no polynomial-time algorithm.

In complexity theory, the more common conclusion is:

\[
A\text{ is NP-hard and }A\le_p B
\Rightarrow B\text{ is NP-hard}.
\]

If \(B\) also belongs to NP, we conclude \(B\) is NP-complete.

One cannot reverse a reduction arbitrarily. From \(A\le_p B\) and \(B\) being NP-hard, it does not follow that \(A\) is NP-hard. The right direction to prove \(B\) is hard is to start from a problem \(A\) already known to be hard and reduce \(A\) to \(B\).

## 9. Chains of reductions

Reductions are transitive:

\[
A\le_p B,\qquad B\le_p C
\]

implies:

\[
A\le_p C.
\]

We can compose the two transformations:

\[
f:A\to B,\qquad g:B\to C.
\]

The composite function:

\[
h(x)=g(f(x))
\]

is a reduction from \(A\) to \(C\).

If both \(f\) and \(g\) are computable in polynomial time and the intermediate size grows polynomially, the composition remains computable in polynomial time.

Chains of reductions allow using a few standard benchmark problems to prove hardness for many other problems.

## 10. Many-one reduction and Turing reduction

Not all reductions have the same access power to the target problem.

**Many-one reduction (Karp reduction):**

- Computes a single input \(f(x)\).
- Calls the solver for \(B\) once.
- The YES/NO result of \(B\) directly gives the answer for \(A\).

**Turing reduction (Cook reduction):**

- The algorithm solving \(A\) is allowed to call an oracle solving \(B\) multiple times.
- Subsequent queries may depend on previous answers.
- The number of queries and work outside the oracle must be bounded according to the reduction model.

A many-one reduction is a special case of a Turing reduction. When saying \(A\le_p B\) in this lesson, we are using a polynomial-time many-one reduction, unless another type is explicitly stated.

Turing reductions are more flexible, but many basic NP-hardness proofs use many-one reductions because a single-shot transformation is easier to verify and easier for transferring hardness.

## 11. Reductions between decision problems and optimization problems

An optimization problem asks to find the best solution, such as the smallest vertex cover. The corresponding decision problem asks whether there is a solution with value not exceeding a threshold \(k\).

For example:

- Optimization: find a vertex cover of minimum size.
- Decision: is there a vertex cover of size at most \(k\)?

If there is an exact optimization algorithm, we can answer the decision problem by running the optimization algorithm and comparing its value with \(k\).

The reverse direction may require multiple decision queries. For example, if upper and lower bounds on the optimal value are known, we can find the smallest threshold that still answers YES using binary search, and then an additional technique is needed to construct the solution if we want to output the specific vertex set.

When reducing optimization problems, one must specify:

- How the objective value is transformed.
- Whether a solution of the target problem can be mapped back to a solution of the original problem.
- Whether the optimal value is preserved or only related by an inequality.
- Whether the approximation ratio is preserved.

A decision reduction preserving YES/NO does not automatically preserve the quality of approximate solutions.

## 12. Solution-preserving reductions and approximation-preserving reductions

For decision problems, the main condition is:

\[
x\in A\iff f(x)\in B.
\]

For search problems, we usually also need a solution-mapping function \(g\):

\[
y\text{ is a solution of }f(x)
\Rightarrow g(y)\text{ is a solution of }x.
\]

For approximation problems, a quantitative relation between solution values is needed:

\[
\operatorname{value}_A(g(y))
\quad\text{and}\quad
\operatorname{value}_B(y).
\]

A transformation that only preserves the existence of solutions can drastically change the approximation ratio. Therefore, when studying hardness of approximation, one must use a type of reduction with appropriate approximation-preserving properties, rather than just using a many-one reduction for the decision version.

## 13. Reductions and the classes P, NP

The class \(P\) consists of decision problems solvable by a deterministic algorithm in polynomial time with respect to input size.

The class \(NP\) consists of decision problems such that for YES instances, there exists a witness (certificate) verifiable in polynomial time. Equivalently, they can be solved by a nondeterministic machine in polynomial time.

A problem \(B\) is NP-hard if every problem in NP polynomial-time reduces to \(B\). A problem \(B\) is NP-complete if it is both NP-hard and in NP.

To prove a problem \(B\) is NP-complete, the standard procedure is:

1. Choose a problem \(A\) already known to be NP-complete.
2. Construct a polynomial-time reduction \(A\le_p B\).
3. Prove that the transformation preserves YES/NO.
4. Prove that the time and output size are polynomial.
5. Prove \(B\in NP\), usually by describing a certificate and a polynomial-time verifier.

Proving \(A\le_p B\) with \(A\) NP-complete gives that \(B\) is NP-hard. The step proving \(B\in NP\) is required to conclude NP-completeness.

## 14. Witnesses and verifiers in reductions

One way to organize a proof is by tracking witnesses:

- If \(x\) is a YES instance of \(A\), a witness \(w\) for \(x\) can be transformed into a witness \(w'\) for \(f(x)\) of \(B\).
- If \(f(x)\) has a valid witness \(w'\), a valid witness for \(x\) must be deduced.

Example of Independent Set:

- A witness for \((G,k)\) is a set \(S\) of at least \(k\) vertices with no internal edges.
- The corresponding witness for Vertex Cover is \(C=V\setminus S\).
- The verifier can check the set size and scan edges to verify the property in polynomial time.

Explicitly mapping witnesses helps verify both correctness and representation size.

## 15. Reductions must not blow up the output excessively

A transformation function can be logically valid yet fail to be a polynomial-time reduction if it produces an input that is too large.

For example, if input \(x\) has length \(n\) but the transformation creates a string of length \(2^n\), merely writing out that string already takes exponential time.

To confirm a polynomial-time reduction, one must prove:

\[
T_f(n)\le n^{O(1)}
\]

and:

\[
|f(x)|\le n^{O(1)}.
\]

In practice, output size is usually bounded by the number of vertices, edges, variables, clauses, or constraints generated.

One must not simply say “the graph can be constructed” while omitting the number of vertices/edges and the time to create them.

## 16. Reductions and algorithm lower bounds

Suppose \(A\le_p B\) and we know \(A\) requires at least \(L(n)\) time in an appropriate computational model. An algorithm for \(B\) can be used to solve \(A\), plus the cost of the reduction. Hence, a lower bound for \(A\) can transfer to \(B\), provided the transformation size and conversion cost are controlled.

If there is an algorithm for \(B\) running in time \(T_B(m)\), the wrapper for \(A\) runs in:

\[
T_A(n)=T_f(n)+T_B(m(n))+T_g(n).
\]

If \(T_f,T_g\) are low-degree polynomials and \(m(n)\) has a controlled relationship with \(n\), a strong lower bound for \(A\) can rule out overly fast algorithms for \(B\).

However, one cannot transfer a numerical bound verbatim between two problems if the transformation changes the size too much. One must substitute \(m(n)\) into the cost expression of the solver for \(B\) and compare it against the bound for \(A\).

## 17. Reductions and practical efficiency

A polynomial-time reduction only guarantees that the size increase is polynomial. It does not guarantee that the resulting algorithm is useful in practice.

For example:

- The transformation may produce a graph with a very large number of vertices.
- The polynomial degree or coefficients may be large.
- The solver for the target problem may have a high constant factor.
- The output structure may put pressure on memory or I/O.
- Solution decoding may be significantly costly.

Therefore, there are two separate questions:

1. **Complexity question:** does the reduction run in polynomial time and preserve the answer?
2. **Engineering question:** do the size and constants allow using the transformation in an application?

A reduction can be very important theoretically even if it is not the fastest practical way to solve the problem.

## 18. Other types of reductions

Besides many-one reductions, there are several other forms:

- **Turing reduction:** uses an oracle of the target problem multiple times, possibly adaptively.
- **Log-space reduction:** the transformation function is computed with \(O(\log n)\) working space, while still being able to stream out the output.
- **Parsimonious reduction:** preserves the exact number of solutions, not just the existence of solutions.
- **Approximation-preserving reduction:** preserves the approximation quality relationship according to a specific definition.

Each type suits a specific goal. When proving hardness, one must explicitly state the type of reduction because the permissible conclusions may differ.

## 19. Common mistakes when constructing reductions

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Reducing in the wrong direction | Fails to transfer hardness in the intended direction | Start from a problem known to be hard and transform into the problem whose hardness you want to prove |
| Proving only the YES direction | May create false YES instances in the target problem | Prove equivalence in both directions |
| Describing only the transformation idea | Does not prove the function is polynomial-time computable | Count vertices, edges, variables, constraints, and construction time |
| Exponential output size | The reduction is no longer polynomial-time | Bound the encoding size of the output |
| Not ensuring valid output | The solver for the target problem might not apply | Prove every original input produces a valid target input |
| Confusing NP-hard with NP-complete | Missing the membership in NP condition | Also prove a polynomial-time certificate verifier |
| Thinking \(A\le_p B\) and \(B\) hard implies \(A\) hard | The inference direction is reversed | To prove \(B\) hard, reduce an already hard \(A\) to \(B\) |
| Using a decision reduction for approximation conclusions | May not preserve the solution ratio | Use an approximation-preserving reduction |
| Omitting solution decoding cost | The wrapper might not achieve the claimed bound | Include input transformation, solver, and solution mapping |
| Not stating the encoding model | Input size is unclear | Use bit size or a clearly specified standard encoding model |

## 20. Procedure for proving a reduction

When proving \(A\le_p B\), follow this order:

1. **State both problems.** Clearly write the input and YES condition of \(A\) and \(B\).
2. **Determine the direction.** Write \(A\le_p B\) before designing the transformation.
3. **Define the function \(f\).** Describe exactly how to construct an input of \(B\) from an input of \(A\).
4. **Check validity.** Prove that \(f(x)\) is always a valid instance of \(B\).
5. **Prove the forward direction.** From a solution/YES of \(A\), construct a solution/YES of \(B\).
6. **Prove the reverse direction.** From a solution/YES of \(B\), deduce a solution/YES of \(A\).
7. **Bound the size.** Compute the number of objects created and encoding length.
8. **Bound the time.** Prove that \(f(x)\) is computed in polynomial time.
9. **Analyze the wrapper.** Sum the costs of transformation, solver call, and result mapping.
10. **Draw the conclusion.** Transfer solvability or hardness only in the correct direction.
11. **Check the reduction type.** Many-one, Turing, log-space, or approximation-preserving.
12. **State limitations.** Distinguish theoretical conclusions from practical implementation efficiency.

## 21. Self-check exercises

### Exercise 1

If \(A\le_p B\) and \(B\in P\), what can be concluded?

**Answer:** \(A\in P\), because an input of \(A\) can be transformed in polynomial time and then the corresponding input of \(B\) can be solved.

### Exercise 2

To prove \(B\) is NP-hard from a problem \(A\) known to be NP-complete, which direction must the reduction go?

**Answer:** One must prove \(A\le_p B\).

### Exercise 3

In the reduction from Independent Set to Vertex Cover, what is the new threshold if the graph has \(N\) vertices and the Independent Set threshold is \(k\)?

**Answer:** \(N-k\), because the complement of an independent set of size at least \(k\) is a vertex cover of size at most \(N-k\).

### Exercise 4

Why must both directions \(x\in A\Rightarrow f(x)\in B\) and \(f(x)\in B\Rightarrow x\in A\) be proved?

**Answer:** To ensure the YES/NO answer is preserved. Missing one direction can create false YES instances or miss valid solutions.

### Exercise 5

A transformation produces an output of length \(2^n\) even though computing the output formula takes only a few steps. Is it a polynomial-time reduction?

**Answer:** No. Merely writing the entire output requires time at least proportional to its length \(2^n\), so the transformation does not run in polynomial time in \(n\).

### Exercise 6

If \(A\le_p B\) and \(A\) is NP-hard, which conclusion is valid?

**Answer:** \(B\) is NP-hard. If \(B\) also belongs to NP, then \(B\) is NP-complete.

### Exercise 7

How do a many-one reduction and a Turing reduction differ?

**Answer:** A many-one reduction transforms each input into a single input of the target problem and calls the solver once. A Turing reduction can call the oracle multiple times, and later queries may depend on earlier results.

## 22. Conclusion

A reduction is a transformation of an input of one problem into an input of another problem such that the answer is preserved. For a polynomial-time many-one reduction \(A\le_p B\), we have a function \(f\) computable in polynomial time satisfying:

\[
x\in A\iff f(x)\in B.
\]

Because of this, an algorithm solving \(B\) forms an algorithm solving \(A\) by transforming, calling the solver, and mapping the result. The direction of reduction determines how hardness transfers: to prove \(B\) is hard, reduce a problem \(A\) already known to be hard to \(B\). The examples from Independent Set to Vertex Cover and from 3SAT to Independent Set illustrate how solutions are preserved via vertex-set structure, complements, and conflict graphs.

A complete proof must include the definition of the transformation, two-way equivalence, time and output-size bounds, and wrapper cost analysis. One must also distinguish many-one from Turing reductions and decision reductions from approximation-preserving reductions. These conditions allow using reductions properly to build algorithms, prove lower bounds, and classify hardness.
