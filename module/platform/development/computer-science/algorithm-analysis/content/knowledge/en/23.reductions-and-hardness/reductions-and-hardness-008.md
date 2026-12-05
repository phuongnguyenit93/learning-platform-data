# NP-hard, NP-complete, and corresponding proof requirements

When studying a problem, we often want to know whether it can be solved in polynomial time in the input size. For some problems, we find polynomial-time algorithms. For other problems, many known algorithms still require time growing very rapidly with the input, and finding a polynomial-time algorithm remains an open question. Computational hardness theory provides a way to compare problems using **reductions**.

Two key concepts are **NP-hard** and **NP-complete**. An NP-hard problem is at least as hard as every problem in the class NP under the reduction type considered. An NP-complete problem is both in NP and NP-hard. Therefore, to prove a problem is NP-complete, we must complete two independent proof parts: prove that solutions can be verified in polynomial time, and prove that the problem is hard enough via a polynomial-time reduction from a known NP-complete problem.

This lesson presents the decision-problem model, certificates and verifiers, the definition of polynomial-time many-one reductions, how to determine the correct reduction direction, and the required conditions for NP-hardness and NP-completeness proofs. The reduction example from 3-SAT to CLIQUE illustrates how to construct a transformation and prove both directions. We also examine chains of reductions, optimization problems, consequences if an NP-hard problem has a polynomial-time algorithm, and common pitfalls in hardness reasoning. The content falls within **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, where we evaluate correctness, time, and space of algorithms; in the chapter **Reductions and Hardness**, the focus is on comparing hardness via transformations computable in polynomial time.

## 1. Decision problems and the class P

In the standard definition of NP, we typically represent a decision problem by a language:

\[
L\subseteq\Sigma^*,
\]

where \(\Sigma^*\) is the set of all finite strings over alphabet \(\Sigma\). An input \(x\) in \(L\) has answer YES; if \(x\notin L\), the answer is NO.

Examples:

- **CLIQUE:** Given graph \(G=(V,E)\) and integer \(k\). Ask whether \(G\) has a clique of at least \(k\) vertices?
- **VERTEX-COVER:** Given graph \(G=(V,E)\) and integer \(k\). Ask whether there is a vertex set of size at most \(k\) such that every edge has at least one endpoint in that set?
- **3-SAT:** Given a logical formula as a conjunction of clauses, each clause having three literals. Ask whether there is a truth assignment making the formula true?

The class **P** consists of decision problems that have a deterministic algorithm solving them in polynomial time in the input encoding length. If the input length is \(N\), polynomial time has the form \(O(N^c)\) for a constant \(c\) independent of the input.

Encoding length is critical. If an integer \(M\) is written in binary, its representation length is \(O(\log M)\), not \(O(M)\). When speaking of polynomial time, we measure in the number of input bits, unless another model is explicitly specified.

## 2. The class NP and certificates

The class **NP** consists of decision problems for which every input with a YES answer has a polynomial-length certificate that a deterministic verifier can verify in polynomial time.

We can describe this using a verifier \(V\):

\[
x\in L
\iff
\exists y,\ |y|\le \operatorname{poly}(|x|)
\text{ such that }V(x,y)=1,
\]

where \(V\) runs in polynomial time in the total length of the input and certificate.

The certificate \(y\) is candidate evidence for the YES answer. The verifier does not need to find the certificate; it only needs to check a certificate that is provided.

### 2.1. Certificate example for CLIQUE

The input is graph \(G=(V,E)\) and integer \(k\). The certificate is a list of \(k\) vertices:

\[
y=(v_1,v_2,\ldots,v_k).
\]

The verifier confirms:

1. Exactly \(k\) vertices are listed.
2. All vertices belong to \(V\) and are pairwise distinct.
3. For every pair \(i<j\), edge \((v_i,v_j)\) belongs to \(E\).

There are \(O(k^2)\) pairs to check. If the graph is encoded as an edge list or adjacency matrix, the checks can be executed in polynomial time in the input size. Therefore, CLIQUE belongs to NP.

### 2.2. Certificate example for 3-SAT

For a formula with \(n\) variables, the certificate is an assignment of \(n\) TRUE/FALSE values. The verifier substitutes the values into each literal, checks each clause, and confirms whether the entire formula is true.

The verification requires linear time in the formula size under a suitable representation. Hence, 3-SAT belongs to NP.

### 2.3. NP does not mean “non-polynomial”

The name NP originates from nondeterministic polynomial time. The certificate view shows that NP is the class of problems whose YES certificates can be verified in polynomial time.

We know:

\[
P\subseteq NP.
\]

If there is a polynomial-time algorithm to find the answer directly, we can also verify the answer in polynomial time. The question of whether \(P=NP\) or \(P\ne NP\) remains unsolved.

One should not interpret NP as “non-polynomial”. A problem in NP can belong to P; for instance, shortest-path or connectivity-testing problems have polynomial-time algorithms.

## 3. Polynomial-time many-one reductions

Given two decision problems \(A\) and \(B\). We say \(A\) polynomial-time reduces to \(B\), denoted:

\[
\boxed{A\le_p B,}
\]

if there exists a transformation function \(f\) satisfying:

1. \(f\) is computable in polynomial time.
2. For every input \(x\):

   \[
   x\in A\iff f(x)\in B.
   \]

This is a polynomial-time many-one reduction (also called a Karp reduction). One input of \(A\) is transformed into exactly one input of \(B\), such that the YES/NO answer is preserved.

### 3.1. Meaning of the two conditions

The polynomial-time computability condition ensures the transformation does not itself spend excessive time. The answer-equivalence condition ensures that a solution for the transformed input gives accurate information about the original input.

If \(x\in A\) yet \(f(x)\notin B\), or vice versa, the transformation is not a valid reduction.

### 3.2. Important consequence

If:

\[
A\le_p B
\]

and \(B\in P\), then \(A\in P\). We solve \(A\) by:

1. Computing \(f(x)\) in polynomial time.
2. Running the polynomial-time algorithm for \(B\) on \(f(x)\).
3. Returning the same answer for \(x\).

The composition of two polynomial times remains polynomial, because the size of \(f(x)\) is also polynomially bounded in \(|x|\).

Therefore, the direction \(A\le_p B\) means \(B\) is at least as hard as \(A\) under this hardness comparison. We transform problem \(A\) into an instance of \(B\).

## 4. Definition of NP-hard

A decision problem \(B\) is **NP-hard** if every problem in NP polynomial-time reduces to \(B\):

\[
\boxed{
\forall A\in NP,\quad A\le_p B.
}
\]

In other words, \(B\) is at least as hard as every problem in NP under polynomial-time many-one reductions.

To prove this definition directly, one would have to give a reduction from every problem \(A\in NP\), which is generally impractical. We use a foundational theorem:

If \(A\) is already known to be NP-complete and:

\[
A\le_p B,
\]

then \(B\) is NP-hard.

Reason: for every \(C\in NP\), since \(A\) is NP-complete, \(C\le_p A\). By transitivity of reductions:

\[
C\le_p A\le_p B,
\]

so \(C\le_p B\). This holds for every \(C\in NP\), matching the definition of NP-hard.

### 4.1. NP-hard does not require the problem to belong to NP

The definition of NP-hard does not require \(B\in NP\). Therefore, an NP-hard problem can:

- Belong to NP, in which case if it also satisfies this condition it is NP-complete.
- Not belong to NP, for instance because it lacks a polynomial-length YES certificate verifiable in polynomial time.
- Be a decision problem outside NP; the definition of NP-hard does not require the target problem to have a polynomial-time verifier.
- Be called NP-hard by an extended convention for optimization problems. In that case, one must clearly state the corresponding decision version or the type of reduction used to transfer hardness.

Therefore, one must not conclude “NP-hard therefore in NP”.

## 5. Definition of NP-complete

A problem \(B\) is **NP-complete** if and only if it satisfies both conditions:

\[
\boxed{B\in NP}
\]

and:

\[
\boxed{B\text{ is NP-hard}.}
\]

Or written concisely:

\[
\boxed{B\in NP\ \land\ \forall A\in NP,\ A\le_p B.}
\]

The two conditions answer two different questions:

- \(B\in NP\): if the answer is YES, there is a short certificate verifiable in polynomial time.
- \(B\) is NP-hard: every problem in NP can be transformed into \(B\) in polynomial time.

An NP-complete problem both lies inside NP and is one of the hardest problems in NP under the reduction used.

## 6. Three types of conclusions to distinguish

| Conclusion | Conditions to prove |
|---|---|
| \(B\in NP\) | Has a polynomial-length YES certificate and a polynomial-time verifier |
| \(B\) is NP-hard | Every problem in NP reduces to \(B\); in practice usually uses a known NP-complete problem \(A\) with \(A\le_p B\) |
| \(B\) is NP-complete | Both \(B\in NP\) and \(B\) is NP-hard |

A proof that only gives a certificate for \(B\) only completes the membership-in-NP part. It says nothing about hardness. Conversely, a reduction from a known NP-complete problem proves hardness, yet does not automatically prove \(B\in NP\).

## 7. Correct reduction direction when proving NP-hard

This is the easiest point to confuse.

To prove a new problem \(B\) is NP-hard, we must take a problem \(A\) already known to be hard and prove:

\[
\boxed{A\le_p B.}
\]

We transform an input of source problem \(A\) into an input of target problem \(B\). If \(B\) can be solved fast, we can solve \(A\) fast.

Diagram:

~~~text
Đầu vào x của A
       |
       | biến đổi f trong thời gian đa thức
       v
Đầu vào f(x) của B
       |
       | thuật toán giải B
       v
Đáp án của B = đáp án của A
~~~

If one proves the reverse:

\[
B\le_p A,
\]

one only shows that \(A\) is at least as hard as \(B\). This does not prove \(B\) is hard; problem \(B\) could be much easier.

### 7.1. Mnemonic

- Source \(A\): problem already known to be hard.
- Target \(B\): new problem we want to prove hard.
- Arrow goes from source to target: \(A\le_p B\).
- If we can solve the target, we can solve the source.

Ask yourself: “If I have a black box solving \(B\), can I use it to solve \(A\)?” If the answer is yes and the transformation is polynomial-time, the reduction direction is right for an NP-hardness proof.

## 8. Conditions of a valid transformation

A transformation \(f\) used in a reduction must be checked in three aspects.

### 8.1. Correctness of the transformation

One must prove for every input \(x\):

\[
x\in A\iff f(x)\in B.
\]

Usually split into two directions:

- If \(x\) is a YES-instance of \(A\), prove \(f(x)\) is a YES-instance of \(B\).
- If \(f(x)\) is a YES-instance of \(B\), prove \(x\) is a YES-instance of \(A\).

Proving only one direction is insufficient for a many-one reduction.

### 8.2. Construction time

One must describe how to construct \(f(x)\) and prove the algorithm constructing it runs in polynomial time in the size of \(x\).

It is not enough to say “we create a corresponding graph”. One must show that the number of vertices, edges, variables, clauses, or created components are all polynomially bounded.

### 8.3. Output size

If \(f\) runs in polynomial time, the output cannot have length greater than the number of writing steps in a standard computing model. Nevertheless, in a proof, one should still state the output size clearly so the reader can check polynomiality.

For example, if creating one vertex per literal occurrence and one edge per pair of vertices satisfying a condition, the vertex count is linear and the edge count is at most the square of the number of literal occurrences. Both are polynomial.

## 9. Foundational example: Reducing 3-SAT to CLIQUE

We use 3-SAT as the source problem. 3-SAT is already known to be NP-complete. The target problem is CLIQUE:

**CLIQUE:** Given undirected graph \(G=(V,E)\) and integer \(k\), ask whether there is a set of \(k\) pairwise adjacent vertices?

We will construct the reduction:

\[
\boxed{3SAT\le_p CLIQUE.}
\]

### 9.1. Input of 3-SAT

Suppose the formula has the form:

\[
\varphi=C_1\land C_2\land\cdots\land C_m,
\]

where each clause \(C_j\) contains exactly three literals. A literal is a variable \(x\) or its negation \(\neg x\).

Example:

\[
\varphi=(x_1\lor\neg x_2\lor x_3)
\land(\neg x_1\lor x_2\lor x_4).
\]

We need to transform the formula into a graph such that the formula is satisfiable if and only if the graph has a clique of size \(m\).

### 9.2. Graph construction

Create a vertex for each literal occurrence in each clause. A vertex is labeled by the pair (clause, literal occurrence). If there are \(m\) clauses and each clause has three literals, the graph has \(3m\) vertices.

Connect two vertices only when both conditions hold:

1. The two vertices come from two different clauses.
2. The two labeled literals do not contradict each other, meaning they are not \(x\) and \(\neg x\) of the same variable.

Set:

\[
k=m.
\]

There are no edges between two vertices belonging to the same clause. Edges only connect literal choices that can be true simultaneously.

### 9.3. Forward direction: satisfiable formula implies clique

Suppose there is an assignment making \(\varphi\) true. Because \(\varphi\) is the AND of the clauses, each \(C_j\) has at least one true literal.

For each clause, pick a vertex representing a true literal in that clause. We pick exactly \(m\) vertices, each clause contributing one vertex.

Consider two chosen vertices from two different clauses. Both literals are true under the same assignment, so they cannot be a contradictory pair \(x\) and \(\neg x\). By the construction rules, these two vertices have an edge between them.

Every pair of chosen vertices is adjacent. Thus, the vertices form a clique of size \(m\).

Hence:

\[
\varphi\in3SAT\implies(G,m)\in CLIQUE.
\]

### 9.4. Reverse direction: clique implies satisfiable formula

Suppose \(G\) has a clique consisting of \(m\) vertices.

Since there are no edges between two vertices in the same clause, the clique cannot contain two vertices from the same clause. There are exactly \(m\) clauses and the clique has \(m\) vertices, so the clique must contain exactly one vertex from each clause.

The vertices in the clique are pairwise connected by edges. By the construction rules, no two chosen literals contradict each other. We can assign the variables so that every chosen literal is true; variables not appearing in the chosen literals can be assigned arbitrarily.

Each clause has a chosen literal and that literal is true. Therefore, every clause is true, so \(\varphi\) is satisfiable.

Hence:

\[
(G,m)\in CLIQUE\implies\varphi\in3SAT.
\]

Combining both directions:

\[
\boxed{
\varphi\in3SAT
\iff
(G,m)\in CLIQUE.
}
\]

### 9.5. Construction time

The graph has \(3m\) vertices. We can examine every pair of vertices, checking whether they belong to different clauses and have non-contradictory literals. There are \(O(m^2)\) pairs of vertices, and each check can be done in polynomial time in the length of variable names.

Therefore, the graph is constructed in polynomial time. The transformation is a polynomial-time many-one reduction:

\[
3SAT\le_p CLIQUE.
\]

Since 3-SAT is NP-complete, CLIQUE is NP-hard.

### 9.6. Completing the NP-completeness condition for CLIQUE

We have proved CLIQUE is NP-hard. In the certificates section, we also showed that a list of \(k\) vertices is a certificate verifiable in polynomial time. Therefore:

\[
CLIQUE\in NP.
\]

Combining:

\[
\boxed{CLIQUE\text{ is NP-complete}.}
\]

This example demonstrates the structure of a complete proof: reduce from an NP-complete source problem, prove two-way equivalence, prove the transformation is polynomial-time, and then prove the target problem belongs to NP.

## 10. Another reduction chain: CLIQUE, Independent Set, and Vertex Cover

Reductions can be chained together. We illustrate with two graph problems.

### 10.1. Reducing CLIQUE to INDEPENDENT SET

Given a graph \(G=(V,E)\), the complement graph \(\overline G\) has the same vertex set and has an edge between two distinct vertices if and only if that edge is not in \(E\).

A vertex set is a clique in \(G\) if and only if it is an independent set in \(\overline G\). Therefore:

\[
(G,k)\in CLIQUE
\iff
(\overline G,k)\in INDEPENDENT\ SET.
\]

Constructing the complement graph runs in polynomial time. Hence:

\[
CLIQUE\le_p INDEPENDENT\ SET.
\]

### 10.2. Reducing INDEPENDENT SET to VERTEX-COVER

A set \(S\subseteq V\) is independent when no edge connects two vertices in \(S\). This is equivalent to the complement set \(V\setminus S\) covering every edge: every edge must have at least one endpoint outside \(S\).

Therefore:

\[
(G,k)\in INDEPENDENT\ SET
\iff
(G,|V|-k)\in VERTEX\text{-}COVER.
\]

The transformation only needs to compute \(|V|-k\), so it runs in polynomial time.

### 10.3. Transitivity

We have:

\[
3SAT\le_p CLIQUE
\le_p INDEPENDENT\ SET
\le_p VERTEX\text{-}COVER.
\]

By transitivity, both INDEPENDENT SET and VERTEX-COVER are NP-hard. Each also belongs to NP because the corresponding certificates can be verified in polynomial time. Hence, both are NP-complete.

## 11. Transitivity of reductions

If:

\[
A\le_p B
\quad\text{and}\quad
B\le_p C,
\]

then:

\[
\boxed{A\le_p C.}
\]

Suppose \(f\) transforms inputs of \(A\) into inputs of \(B\), and \(g\) transforms inputs of \(B\) into inputs of \(C\). We use the composition:

\[
h(x)=g(f(x)).
\]

Since both \(f\) and \(g\) are computable in polynomial time, and the output size of each transformation is polynomially bounded, \(h\) is also computable in polynomial time.

Simultaneously:

\[
x\in A
\iff f(x)\in B
\iff g(f(x))\in C.
\]

Therefore, \(h\) is a polynomial-time reduction from \(A\) to \(C\).

Transitivity allows starting from a familiar NP-complete problem and building chains of reductions to new problems.

## 12. Proving a new problem is NP-hard

Suppose \(B\) is a new problem. A standard proof template:

1. Choose a source problem \(A\) already known to be NP-complete.
2. Clearly state the inputs of \(A\) and \(B\).
3. For each input \(x\) of \(A\), construct an input \(f(x)\) of \(B\).
4. Prove \(f\) is computable in polynomial time.
5. Prove the forward direction: \(x\in A\Rightarrow f(x)\in B\).
6. Prove the reverse direction: \(f(x)\in B\Rightarrow x\in A\).
7. Conclude \(A\le_p B\), then use the NP-completeness of \(A\) to conclude \(B\) is NP-hard.

One does not need to prove every problem in NP reduces directly to \(B\), because the transitivity theorem handles that part.

## 13. Proving a new problem is NP-complete

To conclude \(B\) is NP-complete, an additional part is needed:

### Part A: prove \(B\in NP\)

- Give the certificate form for all YES inputs.
- Prove the certificate has polynomial length.
- Describe the verifier.
- Prove the verifier runs in polynomial time.
- Ensure the verifier accepts if and only if the certificate is valid.

### Part B: prove \(B\) is NP-hard

- Choose \(A\) already known to be NP-complete.
- Construct the reduction \(A\le_p B\).
- Prove the transformation is polynomial-time.
- Prove the two-way equivalence.

### Conclusion

Only after both parts are complete may we conclude:

\[
\boxed{B\text{ is NP-complete}.}
\]

If only Part B is completed, the right conclusion is NP-hard. One must not automatically add the condition \(B\in NP\).

## 14. Optimization problems and decision versions

Many practical problems ask to find the best solution, not just answer YES/NO:

- Find the largest clique.
- Find the smallest vertex cover.
- Find a tour with minimum total weight.
- Find a schedule with minimum makespan.

These problems are optimization problems. The standard definition of NP-complete applies to decision problems, so one usually considers the corresponding decision version.

For example, the Vertex Cover optimization problem asks to find a vertex cover of minimum size. The decision version asks:

\[
\text{Is there a vertex cover of size at most }k?
\]

This decision version is NP-complete.

If there is a polynomial-time algorithm solving the exact optimization problem, we can use it to answer the decision version by computing the size of the optimal solution and comparing it with \(k\). Therefore, a polynomial-time algorithm for the optimization problem implies a polynomial-time algorithm for the decision version.

This is why people often say the Vertex Cover optimization problem is NP-hard. One must distinguish this usage from the formal definition of NP-completeness for decision languages.

## 15. Consequence if an NP-hard problem is solved in polynomial time

Suppose \(B\) is NP-hard and \(B\in P\). For every \(A\in NP\), by definition:

\[
A\le_p B.
\]

As proved, if \(B\in P\), then \(A\in P\). Therefore:

\[
NP\subseteq P.
\]

Since \(P\subseteq NP\), we get:

\[
\boxed{P=NP.}
\]

Thus, if \(P\ne NP\), there is no polynomial-time algorithm for any NP-hard problem under the stated reduction model. This conclusion applies to algorithms that solve every input exactly under the considered guarantee.

That does not mean every specific instance of the problem is hard. Some inputs can be solved very quickly; NP-hardness is a statement about the entire problem and the worst case.

## 16. NP-complete is an equivalence class of hardness

If both \(A\) and \(B\) are NP-complete, then:

\[
A\le_p B
\quad\text{and}\quad
B\le_p A.
\]

Since \(A\in NP\) and \(B\) is NP-hard, the first direction holds. The other direction also holds similarly.

This does not mean the two problems are identical or have the same running time on all inputs. It means each problem can be transformed into the other in polynomial time, so finding a polynomial-time algorithm for one leads to a polynomial-time algorithm for the other.

NP-complete problems can differ greatly in structure, representation, constants, and the difficulty of practical instances.

## 17. Many-one reductions and other types of reductions

In this lesson, the notation \(\le_p\) denotes a polynomial-time many-one reduction:

\[
x\in A\iff f(x)\in B.
\]

Another type is a polynomial-time Turing reduction, in which the algorithm solving \(A\) is allowed to call a solver for \(B\) multiple times, possibly choosing subsequent queries based on previous results.

Polynomial-time Turing reductions are more flexible than many-one reductions. Therefore, when stating NP-hardness, one must clearly state which type of reduction is being used. Standard NP-completeness theorems in textbooks usually use polynomial-time many-one reductions.

Additionally, there are:

- Approximation-preserving reductions, used when studying hardness of approximation algorithms.
- Randomized reductions, allowing the transformation to use randomness with a specified error level.
- Reductions in parameterized complexity, tracking how parameters transform.

One cannot substitute one type of reduction for another without checking the conditions of the theorem being applied.

## 18. Complexity of the transformation is also part of the proof

Suppose a transformation creates a graph with \(2^n\) vertices, while the original input has length only \(O(n)\). Although the graph can be described by a short formula, if the reduction requires explicitly outputting the entire graph then the transformation may require exponential time.

Then, this is not a polynomial-time reduction in the original input size.

A valid reduction must check:

- Number of objects created.
- Number of relations or constraints created.
- Representation length of new integers.
- Time to construct each object and relation.
- Whether the output can be written out in polynomial time.

If a parameter \(k\) is transformed into \(2^k\), one must check how \(k\) is encoded as part of the input. One must not conclude the transformation is polynomial-time merely because the number of operations is polynomial in the numerical value of the parameter.

## 19. Why must the source problem be known to be NP-complete?

When choosing a source problem \(A\), we need to be sure it is NP-complete or at least NP-hard under the same reduction type.

If we only know \(A\in NP\), and then prove:

\[
A\le_p B,
\]

we do not yet have a basis to conclude \(B\) is NP-hard. An easy problem in P also belongs to NP; reducing from an easy problem to \(B\) does not prove \(B\) is hard.

For example, if \(A\in P\), the fact that \(A\le_p B\) only says that an easy problem can be expressed via \(B\). It does not imply that every problem in NP reduces to \(B\).

Therefore, one must clearly note that source \(A\) is already known to be NP-complete or NP-hard before using it as the foundation of a proof.

## 20. Certificates for the target problem need careful design

When proving \(B\in NP\), a certificate is not always an entire optimal solution. It only needs to suffice to verify a YES answer.

Example with CLIQUE:

- No need to certify that the clique is the largest.
- Only need to provide \(k\) pairwise adjacent vertices.
- The verifier confirms the set has size at least \(k\).

For optimization problems, the certificate for the decision version is usually a solution reaching the threshold:

- Vertex Cover: a list of at most \(k\) vertices covering every edge.
- Decision TSP: a tour with total weight at most threshold \(B\).
- Scheduling: a schedule satisfying the constraints and finishing before the deadline.

The verifier does not need to prove the provided solution is optimal; it only needs to confirm the solution achieves the required threshold.

## 21. Conclusions that must NOT be drawn from NP-hardness

NP-hardness does not automatically mean:

- Every input requires exponential time.
- No good practical algorithms exist for common cases.
- No approximation algorithm exists.
- The problem does not belong to NP.
- The problem definitely has no polynomial-time algorithm.
- A heuristic algorithm cannot find good solutions.

The standard conclusion is: if there is a polynomial-time algorithm solving an NP-hard problem exactly under the polynomial-time many-one model, then \(P=NP\). Since \(P\ne NP\) is unknown, this is a conditional consequence, not a proof that a polynomial-time algorithm definitely does not exist.

For optimization problems, hardness of approximation requires approximation-preserving reductions or specific theorems. NP-hardness of the decision version does not automatically tell the best achievable approximation ratio.

## 22. Checking an NP-hardness proof

Before concluding, ask yourself:

| Question | What is required |
|---|---|
| What is the source problem? | A problem already known to be NP-complete or NP-hard |
| Is the reduction direction right? | Hard source \(A\) reduces to new target \(B\) |
| Is the mapping fully defined? | Every input \(x\) produces a valid \(f(x)\) |
| Does it preserve answers? | Prove both \(x\in A\Rightarrow f(x)\in B\) and the reverse |
| Is it polynomial-time? | Both construction time and output size are polynomial |
| Is the right reduction type used? | Many-one, Turing, or other type stated clearly |

If any item is missing, the hardness proof is incomplete.

## 23. Checking an NP-completeness proof

In addition to the NP-hardness checklist, check the membership-in-NP part:

| Question | What is required |
|---|---|
| What is the certificate? | Data sufficient to prove a YES input |
| Certificate length? | Bounded by a polynomial in input size |
| Verifier? | Deterministic algorithm checking the certificate |
| Verifier correctness? | Accepts exactly valid certificates and rejects invalid ones |
| Verification time? | Polynomial in total input and certificate size |
| NP-hard part? | A valid reduction from a known NP-complete problem |

Only when both checklists pass is the NP-completeness conclusion well-founded.

## 24. Common mistakes in proofs

- **Reversing the reduction direction.** To prove \(B\) is NP-hard, one must prove \(A\le_p B\) from a source problem already known to be hard.
- **Proving only one direction of equivalence.** Many-one reductions require \(x\in A\iff f(x)\in B\).
- **Using a source problem only known to be in NP.** The source must be known to be NP-complete or NP-hard.
- **Forgetting to prove the transformation is polynomial-time.** A logically valid mapping requiring exponential time is not a polynomial-time reduction.
- **Ignoring encoding size.** Time must be polynomial in the number of input bits, not only in the numerical value of a parameter.
- **Concluding NP-complete from NP-hard alone.** One must additionally prove \(B\in NP\).
- **Concluding NP-hard from \(B\in NP\) alone.** Easily verifiable certificates do not prove the problem is hard.
- **Confusing NP with non-polynomial.** NP includes P.
- **Treating every optimization problem as an NP problem.** The standard NP definition is for decision problems; optimization problems are usually called NP-hard via a decision version or appropriate reduction.
- **Assuming NP-hard means every instance is hard.** Hardness is a worst-case statement about the problem, not individual inputs.
- **Using NP-hardness bounds to conclude hardness of approximation.** Approximation conclusions require appropriate reductions and theorems.
- **Applying arguments for Monte Carlo as zero-error algorithms.** When positive error probability is allowed, error levels must be handled in the reduction model or complexity bound.

## 25. Proof writing procedure

When asked to “prove \(B\) is NP-complete”, you can proceed in sequence:

1. **Identify the decision version:** write out the input and YES/NO question clearly.
2. **Prove \(B\in NP\):** state the certificate, verifier, length, and verification time.
3. **Choose a source problem:** prefer a known NP-complete problem structurally close to \(B\).
4. **Construct the mapping:** describe how to create \(f(x)\) from the source input.
5. **Prove the forward direction:** a YES solution of the source creates a YES solution of the target.
6. **Prove the reverse direction:** a YES solution of the target implies a YES solution of the source.
7. **Analyze time:** count the objects and operations needed to construct \(f(x)\).
8. **Conclude the reduction:** explicitly write \(A\le_p B\), then conclude \(B\) is NP-hard.
9. **Conclude NP-complete:** combine with \(B\in NP\).
10. **State the conditional consequence:** if \(B\) has a polynomial-time algorithm then \(P=NP\).

In the write-up, clearly name the source input, target input, parameters, and certificates to avoid confusing the two problems.

## 26. Self-check exercises

**Question 1.** How is the class NP defined using certificates?

**Answer:** A YES input has a polynomial-length certificate that a deterministic verifier can verify in polynomial time; NO inputs have no accepted certificate.

**Question 2.** What conditions must a polynomial-time many-one reduction \(A\le_p B\) satisfy?

**Answer:** There exists a function \(f\) computable in polynomial time that preserves answers: \(x\in A\) if and only if \(f(x)\in B\).

**Question 3.** To prove a new problem \(B\) is NP-hard, which direction must the reduction go?

**Answer:** From a source problem \(A\) already known to be NP-complete to the new problem: \(A\le_p B\).

**Question 4.** What are the two conditions for \(B\) to be NP-complete?

**Answer:** \(B\in NP\) and \(B\) is NP-hard.

**Question 5.** Why is a reduction from a problem only known to be in NP insufficient to prove NP-hardness?

**Answer:** The source problem could lie in P; reducing from an easy problem does not show that every problem in NP reduces to the target problem.

**Question 6.** In the reduction from 3-SAT to CLIQUE, why must a clique of size \(m\) choose one literal from each clause?

**Answer:** There are no edges between two vertices belonging to the same clause, so a clique has at most one vertex from each clause. There are \(m\) clauses and the clique has \(m\) vertices, so there must be exactly one vertex from each clause.

**Question 7.** If an NP-hard problem has a polynomial-time algorithm solving every input exactly, what is the consequence?

**Answer:** Every problem in NP also has a polynomial-time algorithm via reductions, so \(P=NP\).

---

NP-hard and NP-complete are two concepts defined via polynomial-time reductions. To prove \(B\) is NP-hard, we take a source problem \(A\) already known to be NP-complete and construct a reduction \(A\le_p B\), accompanied by a proof of answer preservation in both directions and a polynomial-time analysis. To prove \(B\) is NP-complete, we must also prove \(B\in NP\) using a polynomial-length certificate and a polynomial-time verifier. The reduction must go from the problem already known to be hard to the new problem; reversing the direction does not prove hardness of the target. If an NP-hard problem has a polynomial-time algorithm solving every input exactly, we deduce \(P=NP\), though that does not mean every specific instance is hard or that near-optimal solutions cannot be found.
