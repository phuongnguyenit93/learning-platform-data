# Decision, search, optimization, and counting problems

## Learning objectives

After this lesson, you can:

- Distinguish four problem forms on the same combinatorial structure: decision, search, optimization, and counting.
- Represent solutions using a verification relation \(R(x,y)\) between input and certificate.
- Explain the role of certificates and polynomial-time verifiers in the class NP.
- Convert certain search problems into a sequence of decision queries to recover a solution.
- Convert optimization problems into decision problems via a threshold and find the optimal value via binary search.
- Understand why counting problems are often harder than their corresponding decision problems.
- Conceptually distinguish P, NP, co-NP, FNP, FP, and #P.
- Read the direction of a polynomial-time reduction correctly and use it in hardness proofs.
- Identify the types of reductions used for decision, search, optimization, and counting.
- Analyze versions of SAT, TSP, and Knapsack to see the relationships among the four problem forms.

## 1. Same structure, four different questions

Many algorithmic problems start from the same object: a graph, a set of items, a logical formula, or a set of jobs. We can ask different questions about that object.

For example, given a graph \(G\), we can ask:

1. **Decision:** Does there exist a Hamiltonian cycle in \(G\)?
2. **Search:** Find a Hamiltonian cycle if one exists.
3. **Optimization:** Find a cycle with the smallest total weight.
4. **Counting:** How many distinct Hamiltonian cycles are there?

The questions look close to each other yet require different outputs. Therefore, they can have different computational hardness and require different complexity models.

Four common forms:

| Problem form | Question | Output |
|---|---|---|
| Decision | Does there exist a solution satisfying the condition? | YES or NO |
| Search | Produce one solution satisfying the condition | A solution or a report that none exists |
| Optimization | What is the best solution under an objective function? | An optimal solution or optimal value |
| Counting | How many solutions satisfy the condition? | An integer |

One should not treat these four forms as four different algorithms for the same output. They are four ways of stating a computational task.

## 2. Solution model and verifier

Let \(x\) be the input. A candidate solution is represented by a string \(y\). We use the relation:

\[
R(x,y)
\]

to indicate that \(y\) is a valid certificate for input \(x\).

A suitable verification relation usually has two properties:

- The length of \(y\) is bounded by a polynomial in the input size.
- \(R(x,y)\) can be verified in polynomial time.

For example, with Hamiltonian cycle:

- \(x\) is the graph \(G=(V,E)\).
- \(y\) is the list of vertices in traversal order.
- The verifier confirms that each vertex appears exactly once and consecutive vertices are connected by edges, including the edge closing the cycle.

The verifier does not need to find the cycle itself. It only verifies a cycle that has already been provided.

This is an important difference between finding a solution and verifying a solution. A solution can be easy to verify even if finding it from scratch is very hard.

## 3. Decision problems

A decision problem only needs to answer a yes/no question.

For a relation \(R\), the corresponding language is:

\[
L_R=\{x\mid \exists y,\ R(x,y)\}.
\]

In other words, \(x\) belongs to \(L_R\) if there exists at least one valid certificate.

Examples:

- SAT: is a Boolean formula satisfiable?
- Hamilton Cycle: does a graph have a Hamiltonian cycle?
- TSP-Decision: is there a tour with total cost at most \(B\)?
- Knapsack-Decision: is there a subset of items with weight at most \(W\) and profit at least \(P\)?

The output of a decision algorithm is only YES or NO. The algorithm is not required to output a specific solution.

Decision problems are especially useful in complexity theory because sets of inputs can be described as formal languages and classified by classes such as P, NP, and co-NP.

## 4. Search problems

A search problem requires finding a certificate \(y\) such that:

\[
R(x,y)=\text{true}.
\]

If no certificate exists, the algorithm must report that there is no solution.

Examples:

- SAT-Search: find a variable assignment making the formula true.
- Hamilton-Search: output a Hamiltonian cycle.
- TSP-Search: output a tour satisfying a cost threshold.
- Knapsack-Search: output a subset of items satisfying the required weight and profit.

The output of a search problem contains more information than YES/NO. The verifier can still verify the solution in polynomial time.

A helpful perspective is that a search problem has two requirements:

1. If no solution exists, detect that fact.
2. If a solution exists, find a valid certificate.

In some problems, outputting the solution is the hardest part. In self-reducible problems, we can use a decision solver as a tool to construct a solution step by step.

## 5. Optimization problems

An optimization problem has a set of feasible solutions \(F(x)\) and an objective function \(c(x,y)\).

For a minimization problem:

\[
\boxed{
OPT(x)=\min_{y\in F(x)}c(x,y).
}
\]

For a maximization problem:

\[
\boxed{
OPT(x)=\max_{y\in F(x)}c(x,y).
}
\]

The output can consist of the optimal value, a solution achieving that value, or both.

Examples:

- TSP-Optimization: find a tour with the smallest total weight.
- Knapsack-Optimization: choose a set of items with the largest total profit within the capacity limit.
- Minimum Vertex Cover: find a vertex set covering all edges with the fewest vertices.
- Shortest Path: find a path with the smallest total weight.

One must distinguish “finding a feasible solution” from “finding an optimal solution”. An arbitrary TSP tour may be valid yet far more expensive than the best tour.

Optimization problems are often converted into a family of decision problems by asking whether there exists a solution achieving a target threshold.

## 6. Counting problems

A counting problem asks to compute the number of valid certificates:

\[
\boxed{
C(x)=|\{y\mid R(x,y)\}|.
}
\]

Examples:

- #SAT: how many variable assignments make a Boolean formula true?
- #Hamilton: how many Hamiltonian cycles are in a graph?
- #Knapsack: how many sets of items satisfy the constraints?
- Counting paths: how many paths satisfy a given condition?

One must clearly define what counts as two distinct solutions. For undirected Hamiltonian cycles, if two traversals only differ in starting point or direction yet represent the same cycle, we may count them as one solution. Without specifying this convention, the counting answer can differ.

The number of solutions can be very large. With \(n\) Boolean variables, the maximum number of assignments is \(2^n\). Even so, this number only needs \(n+1\) bits to represent, so the binary output size remains polynomial in \(n\).

That does not mean computing the exact number of solutions is easy. Producing a number with few bits can still require a huge number of operations to determine its value.

## 7. Four versions of SAT

Given a Boolean formula \(\varphi(x_1,\ldots,x_n)\).

| Version | Question or task |
|---|---|
| SAT-Decision | Does there exist an assignment making \(\varphi\) true? |
| SAT-Search | Find an assignment making \(\varphi\) true |
| SAT-Optimization | Maximize the number of variables assigned 1 among satisfying assignments, or optimize a secondary criterion |
| #SAT | Count the number of assignments making \(\varphi\) true |

SAT-Decision is the classic NP-complete problem. SAT-Search requires outputting a specific assignment. If the formula is unsatisfiable, the search algorithm must determine there is no valid assignment.

#SAT counts the number of satisfying assignments. Simply knowing the SAT answer is YES does not tell whether there are 1, 10, or millions of satisfying assignments.

The optimization version can vary depending on the objective function added. Therefore, when saying “optimization version of SAT”, one must state the optimization criterion clearly, such as the number of true variables, weight of the assignment, or number of satisfied clauses.

## 8. Four versions of TSP

Given a complete graph with non-negative weights and a threshold \(B\).

- **TSP-Decision:** is there a tour visiting every city exactly once, returning to the starting point, and having total cost at most \(B\)?
- **TSP-Search:** find a tour with total cost at most \(B\), if one exists.
- **TSP-Optimization:** find a Hamiltonian tour with the smallest total cost.
- **#TSP:** count the number of tours satisfying threshold \(B\), or count Hamiltonian tours under the chosen representation convention.

TSP-Decision is in NP because a tour is a polynomial-length certificate and one can sum weights and check each city in polynomial time.

TSP-Optimization is an optimization problem. If there is a polynomial-time algorithm solving exact optimization, we can answer TSP-Decision by finding an optimal tour and comparing its cost with \(B\).

The reverse direction can also be performed under the conditions that weights are finitely encoded and appropriate search bounds exist: use the decision solver for different thresholds to find the optimal cost, and then recover the tour by fixing choices gradually.

## 9. Converting from optimization to decision via a threshold

Suppose a minimization problem has a non-negative integer objective function \(c(y)\). The decision problem for threshold \(B\) asks:

\[
\exists y\in F(x):c(y)\leq B?
\]

If we have an algorithm solving the optimization problem, the decision problem is very easy to solve:

1. Find an optimal solution \(y^*\).
2. Compute \(c(y^*)\).
3. Return YES if \(c(y^*)\leq B\), otherwise return NO.

Therefore, an exact optimization algorithm can solve the corresponding decision version.

For a maximization problem, the threshold question is usually:

\[
\exists y\in F(x):v(y)\geq B?
\]

If the maximum optimal value \(OPT\) is known, the answer is YES precisely when \(OPT\geq B\).

Hence, an exact optimization algorithm is generally at least as powerful as the corresponding decision solver.

## 10. From decision to optimal value via binary search

Suppose:

- The objective function is integer-valued.
- The optimal value lies in the interval \([L,U]\).
- There is a decision algorithm answering whether there exists a solution of value at least \(B\) for a maximization problem.

Monotonicity property:

- If the answer at \(B\) is YES, every threshold smaller than \(B\) is also YES.
- If the answer at \(B\) is NO, every threshold larger than \(B\) is also NO.

We can find the largest threshold answering YES using binary search.

The number of queries is:

\[
O(\log(U-L+1)).
\]

If \(U-L+1\) has a binary representation of length \(q\) bits, the number of queries is \(O(q)\), i.e., polynomial in the representation length of the threshold.

For a minimization problem, we find the smallest threshold \(B\) such that there exists a solution of cost at most \(B\). The answer is also monotonic in the threshold.

An important condition is that the number of bits representing the search range must be polynomial in the input size. If arithmetic bounds are not compactly represented, one cannot merely look at the number of values and conclude the query count is polynomial.

## 11. Example of finding the optimal TSP value

Suppose there is a decision algorithm answering the question:

“Is there any TSP tour with total cost at most \(B\)?”

Suppose we know the optimal tour cost is an integer in the interval \([0,127]\).

Binary search:

1. Query \(B=63\).
2. If YES, the optimal solution is at most 63; search in \([0,63]\).
3. If NO, the optimal solution is greater than 63; search in \([64,127]\).
4. Continue halving the interval until identifying the smallest value with a YES answer.

The interval has 128 values, so at most 7 queries are needed to find the optimal threshold, not counting initial bound-checking queries or handling the no-tour case.

This example assumes integer costs. If weights are rational numbers, one must represent sums accurately and construct search bounds according to bit length.

## 12. From optimal value to optimal solution

Knowing the optimal value does not mean we already have a solution achieving that value. We need to recover the certificate.

For self-reducible problems, one can fix decisions one by one and ask the decision solver whether the remainder can still complete a solution.

Example with TSP:

1. Find the optimal cost \(B^*\).
2. Choose a candidate edge \(e\).
3. Ask whether there is a tour of cost at most \(B^*\) forced to contain \(e\)?
4. If YES, keep edge \(e\); if NO, exclude that edge from selection.
5. Repeat for subsequent edges or decisions.
6. When enough edges are obtained, an optimal tour is recovered.

The queries must accurately encode the chosen edges, excluded edges, and constraints for forming a valid tour. One cannot just add arbitrary edges and assume the remainder can always be completed.

If each step fixes one choice and the number of steps is polynomially bounded, the recovery process uses a polynomial number of queries.

## 13. From decision to search via self-reducibility

SAT is a clear example of self-reducibility.

Suppose we have a SAT decision oracle, answering whether a formula is satisfiable.

To find a satisfying assignment for \(\varphi(x_1,\ldots,x_n)\):

1. Query SAT of \(\varphi\). If NO, there is no solution.
2. Try setting \(x_1=0\), i.e., query SAT of the formula \(\varphi|_{x_1=0}\).
3. If YES, keep \(x_1=0\). If NO, set \(x_1=1\).
4. For \(x_2\), do the same on the formula with \(x_1\) fixed.
5. Continue through \(x_n\).

At each step, we keep a choice if the remaining part of the formula is still satisfiable.

Pseudocode:

~~~text
findSatisfyingAssignment(phi):
    if SAT(phi) == NO:
        return NO_SOLUTION

    fixed = empty assignment

    for variable x in variables(phi):
        if SAT(restrict(phi, fixed plus x = 0)) == YES:
            fixed[x] = 0
        else:
            fixed[x] = 1

    return fixed
~~~

The algorithm uses at most \(n+1\) SAT queries and a polynomial amount of work to construct the simplified formulas.

This is an example showing that in a self-reducible problem, a decision solver can be used to construct a search solution.

## 14. When can decision support search?

The approach above needs a relation capable of checking feasibility of completion after fixing part of a certificate.

Common conditions:

- The certificate has polynomial length.
- A partial certificate can be expressed as additional constraints on the input.
- The extended decision problem answers whether a full certificate exists consistent with the fixed part.
- The number of steps fixing certificate components is polynomial.

Without self-reducibility or if the oracle cannot express partial-certificate constraints, having a decision solver may not suffice to find a solution via this simple procedure.

Therefore, one should not state generally that all decision and search problems are always equivalent without stating the conditions.

## 15. How do counting problems relate to decision?

For a relation \(R(x,y)\), the counting problem returns:

\[
C(x)=|\{y:R(x,y)\}|.
\]

The corresponding decision problem asks:

\[
C(x)>0?
\]

Thus, if we can count exactly, we can decide existence of a solution by checking whether the count result is greater than 0.

The reverse direction is not automatically true. A YES answer only indicates there is at least one solution; it does not reveal the number of solutions.

For example, both of the following formulas give SAT = YES:

- Formula A has exactly one satisfying assignment.
- Formula B has thousands of satisfying assignments.

A SAT oracle returns the same YES bit for both, whereas #SAT must return two different numbers.

## 16. Why is counting usually harder than decision?

A decision problem only needs to distinguish zero solutions from a positive number of solutions.

A counting problem must determine the exact number of solutions. That number can grow exponentially, even though the number of bits to write the result grows only polynomially.

For #SAT:

\[
\#SAT(\varphi)
=
|\{\alpha\in\{0,1\}^n:\varphi(\alpha)=1\}|.
\]

SAT asks whether \(\#SAT(\varphi)>0\). #SAT needs to compute the entire value exactly.

Counting problems often require tracking many branches of possibilities or summing numbers of ways. A standard decision solver can stop as soon as it finds one solution; it does not need to traverse or aggregate all solutions.

Therefore, having a polynomial-time algorithm for the decision version does not automatically provide a polynomial-time algorithm for the counting version.

## 17. From decision to counting: what can and cannot be deduced?

Some self-reducible problems allow using a decision oracle to find one solution. Afterward, we can block the found solution and find the next solution. This method can enumerate solutions with a polynomial number of queries per output solution.

However, if the number of solutions is exponential, enumerating all solutions can take exponential time simply because the output is too large.

Even if one only wants to count, a polynomial number of decision queries does not automatically suffice to determine the exact solution count. Each YES/NO query provides one bit of information; the number of possible counts can be very large. Moreover, the oracle's structure may not allow asking queries that partition the solution set into parts of known size.

There are stronger reductions or richer oracles for counting problems. Therefore, when stating whether counting and decision versions are equivalent, one must state clearly the reduction type and assumptions used.

## 18. Counting example by branching on SAT

For a formula \(\varphi(x_1,\ldots,x_n)\), we can partition assignments into two disjoint groups:

- The group with \(x_1=0\).
- The group with \(x_1=1\).

Thus:

\[
\#SAT(\varphi)
=
\#SAT(\varphi|_{x_1=0})
+
\#SAT(\varphi|_{x_1=1}).
\]

Continuing to branch on each variable builds a binary search tree. At each leaf, a full assignment is determined; if the formula is true, add 1.

Direct traversal can require up to \(2^n\) leaves. A SAT oracle can help skip branches with no solution, yet there can still remain exponentially many branches with solutions.

The addition formula above shows that counting problems need to aggregate solution counts across many branches, not merely ask whether any branch exists.

## 19. Corresponding complexity classes

Some commonly used classes:

| Class | Task type | General meaning |
|---|---|---|
| P | Decision | Has a polynomial-time decision algorithm |
| NP | Decision | YES has a certificate verifiable in polynomial time |
| co-NP | Decision | Complement of a language in NP |
| FP | Function/search | Output can be computed in polynomial time |
| FNP | Search | Solution relation has polynomial certificates and is polynomially verifiable |
| #P | Counting | Counts accepting branches or certificates under a polynomial relation |

P, NP, and co-NP primarily describe decision languages. FP and FNP describe tasks of computing functions or finding certificates. #P describes counting functions.

One should not put these classes on the same axis without distinguishing output types. For example, NP is a class of decision languages, whereas #P is a class of counting functions.

## 20. P and NP via certificates

A language \(L\) belongs to P if there is an algorithm deciding \(x\in L\) in polynomial time in the input size.

A language \(L\) belongs to NP if there exists a polynomial-time verifier \(V(x,y)\) and a polynomial \(q\) such that:

\[
x\in L
\iff
\exists y,\ |y|\leq q(|x|),\ V(x,y)=1.
\]

In other words, if the answer is YES then there exists a short certificate that can be verified efficiently.

For example, with Hamilton Cycle, the certificate is the list of vertices of the cycle. The verifier confirms:

- The list has exactly \(|V|\) vertices.
- Every vertex appears exactly once.
- Every consecutive pair has an edge.
- The last edge connects back to the first vertex.

This proves Hamilton Cycle belongs to NP. It does not prove the problem belongs to P; finding or deciding existence can still be hard.

We know:

\[
P\subseteq NP.
\]

Whether \(P=NP\) remains an open question.

## 21. co-NP and NO answers

co-NP contains languages whose complements belong to NP.

If a problem asks “does a solution exist?”, a NO answer means no certificate exists at all. Verifying a NO certificate can be harder than verifying a YES certificate.

Examples:

- SAT: YES has a satisfying assignment as certificate.
- UNSAT: the YES answer for the language UNSAT corresponds to the formula having no satisfying assignment.

A simple certificate for SAT=YES is a concrete assignment. No analogous short certificate is known for all UNSAT formulas under the ordinary NP model.

If \(NP=co\text{-}NP\), that would entail major consequences for complexity structure. It is currently unknown whether the two classes are equal.

## 22. FNP and FP for search problems

A search relation belongs to FNP if:

- Solution \(y\) has length polynomial in \(x\).
- \(R(x,y)\) can be verified in polynomial time.

A problem belongs to FP if the required output can be computed in polynomial time.

For search problems, the question is usually whether a certificate can be found if one exists. For suitable self-reducible relations, a decision solver can help construct the certificate.

One must distinguish:

- “Has a polynomial-time verifier” is the ability to verify a solution.
- “Has a polynomial-time search algorithm” is the ability to generate a solution from scratch.
- The two statements are not the same without additional assumptions on problem structure.

If \(P=NP\), search problems in FNP with polynomial-length certificates that are polynomially verifiable can be solved in FP by using decision queries for prefixes of the certificate, under an appropriate encoding.

## 23. #P and counting functions

A function \(f\) belongs to #P if there exists a polynomial-time verifiable relation \(R(x,y)\) and a polynomial bounding certificate length such that:

\[
f(x)=|\{y:|y|\leq q(|x|),\ R(x,y)\}|.
\]

One can imagine a nondeterministic machine generating candidate certificates; the #P function counts the number of accepted certificates.

Example:

\[
\#SAT(\varphi)
=
|\{\alpha:\varphi(\alpha)=1\}|.
\]

#SAT is #P-complete under standard counting reductions.

This shows that counting problems can carry their own hardness, even when the decision version of the same structure has already been classified in NP.

The count result can have a very large value. The binary length of the count can still be polynomially bounded, yet computing that value remains a hard task.

## 24. Polynomial-time reductions for decision problems

For two languages \(A\) and \(B\), a polynomial-time many-one reduction (Karp reduction) is a polynomial-time computable function \(f\) such that:

\[
\boxed{
x\in A
\iff
f(x)\in B.
}
\]

Notation:

\[
A\leq_p B.
\]

The direction of reduction is very important:

- An input of \(A\) is transformed into an input of \(B\).
- If there is a polynomial-time algorithm solving \(B\), we can solve \(A\) by computing \(f(x)\) and then calling the algorithm for \(B\).
- Hence, \(B\) is at least as hard as \(A\) under this reduction.

If \(A\leq_p B\) and \(B\in P\), it follows that \(A\in P\).

If every language in NP polynomial-time reduces to \(B\), then \(B\) is NP-hard. If simultaneously \(B\in NP\), \(B\) is NP-complete.

## 25. Why is the reduction direction often confused?

To prove problem \(B\) is hard, we must take a problem \(A\) already known to be hard and reduce:

\[
A\leq_p B.
\]

This says that solving \(B\) suffices to solve \(A\).

If one only proves:

\[
B\leq_p A,
\]

we only know \(B\) is no harder than \(A\) under that reduction. The result does not prove \(B\) is NP-hard.

A tip to check direction:

> If there is a fast algorithm for the reduction target, can we use it to solve the source problem?

If the answer is yes, the reduction direction supports the argument that the target is at least as hard as the source.

## 26. Reductions among problem forms

Not every reduction merely transforms a YES/NO question.

- **Many-one reduction:** transforms one instance of the source problem into one instance of the target problem, preserving the answer.
- **Turing reduction:** allows the source algorithm to call an oracle of the target problem multiple times, possibly adapting to previous results.
- **Search reduction:** converts a solution of the target problem into a solution of the source problem or uses an oracle to construct a source solution.
- **Approximation reduction:** preserves a solution-quality level with a proved relationship.
- **Counting reduction:** preserves or transforms the number of solutions according to a defined arithmetic relationship.

When comparing hardness, one must state the type of reduction. A result under Turing reductions is not automatically a result under many-one reductions.

## 27. Solution-count-preserving reductions: parsimonious reductions

For counting problems, a parsimonious reduction maps each source instance \(x\) to a target instance \(f(x)\) such that the number of solutions is preserved exactly:

\[
\boxed{
\#A(x)=\#B(f(x)).
}
\]

This is a very strong form of reduction because it not only preserves the YES/NO answer, but also keeps the exact count of solutions unchanged.

An ordinary decision reduction only needs to preserve existence:

\[
\#A(x)>0
\iff
\#B(f(x))>0.
\]

That is not enough to preserve counts. For instance, an instance with 2 source solutions can be mapped to an instance with 20 target solutions while the decision answer remains YES on both sides.

Therefore, #P-hardness proofs usually need to specify which type of counting reduction is used.

## 28. Metric reductions and Turing reductions for counting problems

Not all counting reductions preserve the solution count intact.

Some reductions allow computing the source count from one or more count values of the target problem via a transformation function. Common forms include:

- Metric reduction: uses the result of the target problem and a computable transformation to obtain the source result.
- Turing reduction: uses the counting oracle multiple times, possibly choosing the next query based on previous results.

These forms can be more expressive than parsimonious reductions, yet also need to be stated explicitly in the definition of completeness.

When reading a statement “#P-complete”, check whether the author uses parsimonious, metric, or Turing reductions. This detail should not be overlooked.

## 29. Conversions among the four forms: overview map

Some common relationships:

| From form | To form | Condition or conversion method |
|---|---|---|
| Optimization | Decision | Compare optimal value with threshold |
| Decision | Optimization | Binary search on monotonic threshold; needs compactly represented bounds |
| Decision | Search | Self-reducibility and fixing certificate parts one by one |
| Search | Decision | Find a solution then check; must handle the non-existence case |
| Counting | Decision | Check whether count is greater than 0 |
| Decision | Counting | Not automatic; needs structure or stronger counting reductions |

This map is an overview, not a theorem that every problem in one column converts to every other form in polynomial time.

Each conversion must check:

- Can the output be represented in a polynomial number of bits?
- Is the number of queries polynomial?
- Is each query constructed in polynomial time?
- Is a self-reducibility assumption needed?
- Does the conversion preserve solutions or objective values accurately?

## 30. Knapsack example across four forms

Given \(n\) items, each item having weight \(w_i\) and profit \(p_i\), with capacity \(W\).

### Decision

Is there a set \(S\) such that:

\[
\sum_{i\in S}w_i\leq W
\quad\text{and}\quad
\sum_{i\in S}p_i\geq P?
\]

### Search

Find a set \(S\) satisfying the two inequalities above.

### Optimization

Find a set \(S\) with maximum profit among sets having total weight at most \(W\).

### Counting

Count the number of sets \(S\) satisfying the two inequalities above, or count feasible sets depending on definition.

A verifier for a set \(S\) can sum weights and profits in polynomial time in the number of items and the bit lengths of the numbers.

The decision version is a way of querying by profit threshold \(P\). With a decision solver, we can find the optimal profit value by binary search over a value range with polynomial bit length, and then recover the item set by gradually fixing select/skip decisions.

## 31. Hardness of versions is not automatically identical

A problem can have:

- Its decision version in NP.
- Its search version in FNP.
- Its optimization version in an optimization problem class.
- Its counting version in #P.

The versions can be closely related, yet complexity conclusions need to be based on specific reductions.

For example, SAT-Decision is NP-complete. Using self-reducibility, SAT-Search can be solved with a polynomial number of queries to SAT-Decision if a decision oracle is available. However, #SAT is #P-complete; an oracle returning only YES/NO does not directly provide the count of satisfying assignments.

Similarly, TSP-Decision is NP-complete in the standard model, while TSP-Optimization is NP-hard. The tour-counting version is a separate counting problem and requires counting reductions for classification.

## 32. Proving NP-completeness for the decision version

A standard procedure:

1. Prove problem \(B\) belongs to NP by describing a certificate.
2. Describe a certificate verifier running in polynomial time.
3. Choose a known NP-complete problem \(A\).
4. Construct a polynomial-time transformation \(f\).
5. Prove both directions:
   - If \(x\in A\), then \(f(x)\in B\).
   - If \(f(x)\in B\), then \(x\in A\).
6. Prove the size of \(f(x)\) and the time to compute \(f(x)\) are polynomial.
7. Conclude \(B\) is NP-hard; combine with \(B\in NP\) to conclude NP-complete.

Both true/false directions are the core part. Merely describing how to transform without proving equivalence is not enough for a valid reduction.

## 33. Proving hardness for optimization problems

To prove an optimization problem \(OPT_B\) is NP-hard, a common approach is to examine the threshold decision version \(B\).

For example, with TSP:

- Optimization problem: find a tour with minimum cost.
- Decision problem: is there a tour with cost not exceeding threshold \(K\)?

If there is a polynomial-time algorithm solving exact TSP-Optimization, we can solve TSP-Decision by taking the optimal solution and comparing it with \(K\).

Since TSP-Decision is NP-hard, a polynomial-time exact optimization algorithm would imply a polynomial-time algorithm for an NP-hard problem. Therefore, TSP-Optimization is NP-hard.

This argument must ensure the optimization version actually returns the optimal value or an optimal-achieving solution in polynomial time.

## 34. Proving hardness for counting problems

For a counting problem \(C\), the goal is to compute the exact number of solutions.

A way to prove #P-hard:

1. Choose a counting problem known to be #P-hard, such as #SAT.
2. Construct a transformation from the source instance to the target instance.
3. Show the relationship between the source solution count and target solution count.
4. If using a parsimonious reduction, prove the number of solutions is preserved exactly.
5. Prove the transformation runs in polynomial time.
6. Combine with the target function belonging to #P to conclude #P-complete, if the reduction type and completeness definition match.

Merely proving that the source instance has a solution if and only if the target instance has a solution only proves the decision relationship. It does not prove the number of solutions is preserved.

## 35. Value of separating the four versions clearly

When analyzing a problem, state clearly which question you are solving.

If only feasibility needs checking, the decision version may suffice.

If the application needs a concrete object, the search version and certificate recovery are needed.

If the application needs the best option, the objective function and optimization version must be stated.

If the application needs probabilities, numbers of ways, or numbers of configurations, the counting version must be used and the cost of computing solution counts analyzed.

Separating versions clearly also helps read research results accurately. An NP-completeness theorem for a decision version is not automatically a #P-completeness theorem for the counting version.

## 36. Common mistakes

- **Confusing search with decision.** Returning YES does not provide a concrete solution.
- **Confusing a feasible solution with an optimal solution.** A valid solution can have very low quality.
- **Confusing counting with decision.** Knowing at least one solution exists does not tell how many solutions exist.
- **Saying a polynomial-time verifier means polynomial-time search.** Verifying a certificate and generating a certificate from scratch are two different tasks.
- **Using binary search without monotonicity.** One must prove that threshold answers form a YES segment followed by a NO segment, or vice versa.
- **Not checking the bit length of search bounds.** The number of queries must be polynomial in the input representation.
- **Fixing choices without checking completability.** Self-reducibility requires querying whether the remainder can still form a solution.
- **Using a decision reduction to conclude #P-hard.** One must preserve counts or state an appropriate counting reduction.
- **Reversing the reduction direction.** To prove \(B\) is hard, one usually needs to reduce a known hard problem \(A\) into \(B\).
- **Not specifying whether two solutions are considered distinct.** This can change the counting result.
- **Ignoring the reduction type.** Many-one, Turing, and parsimonious have different powers.
- **Equating NP with #P.** NP is a class of decision languages; #P is a class of counting functions.
- **Concluding all versions have the same hardness.** Each version requires clear output definitions and conversions.

## 37. Self-check

### Question 1

How does a decision problem differ from a search problem?

**Answer:** Decision only returns YES/NO about solution existence; search must output a valid certificate if a solution exists.

### Question 2

For TSP, which form does the question “is there any tour with cost at most \(B\)?” belong to?

**Answer:** Threshold decision problem.

### Question 3

Why can binary search be used to find the optimal value from a decision oracle?

**Answer:** Because the threshold answer is monotonic and the value range can be searched in a number of queries polynomial in the bit length of the bounds.

### Question 4

In SAT, how is a decision oracle used to construct a satisfying assignment?

**Answer:** Fix variables one by one. Try value 0 by querying SAT on the reduced formula; if still satisfiable, keep 0, otherwise choose 1. Repeat until every variable is assigned.

### Question 5

Why does a SAT oracle not directly give the #SAT value?

**Answer:** A SAT oracle only answers whether the number of solutions is 0 or greater than 0. Many formulas with different positive solution counts all receive a YES answer.

### Question 6

To prove a counting problem \(B\) is #P-hard via a parsimonious reduction from #SAT, what must be proved?

**Answer:** One must construct a polynomial-time transformation \(f\) such that the number of satisfying assignments of the source formula equals the exact number of counted solutions of the target instance, not merely preserving whether a solution exists.

### Question 7

If \(A\leq_p B\) and \(B\in P\), what do we deduce?

**Answer:** \(A\in P\), because an input of \(A\) can be transformed into an input of \(B\), and then a polynomial-time algorithm can be used to solve \(B\).

## Conclusion

Decision, search, optimization, and counting are four different ways of asking questions about the same solution set. Decision asks whether a solution exists; search requires outputting a certificate; optimization selects the best solution under an objective function; counting computes the number of valid certificates. In self-reducible problems, a decision oracle can help recover a solution by fixing choices one by one. With a monotonic objective and polynomial bit-length bounds, a decision oracle can also help find the optimal value via binary search. However, YES/NO answers do not reveal solution counts on their own, so counting problems require separate reductions and analysis. When proving hardness, one must identify the right version, describe the certificate or objective function, choose the right reduction direction, and prove the transformation preserves what is needed: existence, solution quality, or solution count.
