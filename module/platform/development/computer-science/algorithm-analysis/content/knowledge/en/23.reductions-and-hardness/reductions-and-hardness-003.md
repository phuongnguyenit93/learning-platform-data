# Cost of transforming inputs and mapping solutions back

A reduction allows using an algorithm for a known problem to solve another problem. A practical reduction usually has at least two steps: transforming the input of the original problem into an input of the target problem, and then mapping the solution of the target problem back into a solution for the original problem. Both steps have costs and must be counted toward the overall complexity.

If one only proves that two problems are logically related while ignoring the transformed input size or the cost of recovering the solution, one may misjudge the efficiency of the constructed algorithm. A reduction useful for complexity analysis must ensure that the transformation runs in appropriate time, the new instance size does not grow too quickly, and the result of the target problem can be interpreted as a valid result of the original problem.

This lesson belongs to the chapter **Reductions and Hardness** of the course analyzing correctness, time, and space of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Model a reduction via input transformation and solution mapping.
- Compute the total cost of an algorithm constructed from a target-problem solver.
- Analyze the transformed input size and size blow-up.
- Distinguish decision reductions, search reductions, and optimization reductions.
- Prove the correctness of the solution-mapping step.
- Identify when a reduction preserves polynomial time.
- Avoid wrong conclusions from ignoring copying, encoding, or solution-recovery costs.

## 1. Reductions transform one problem into another

Suppose there are two problems:

- \(A\): the original problem we want to solve.
- \(B\): the target problem for which we already have a solving algorithm.

One way to build an algorithm for \(A\) is to transform an instance \(x\) of \(A\) into an instance \(f(x)\) of \(B\), call the solver for \(B\), and use the obtained result to produce the answer for \(x\).

\[
x\in A
\xrightarrow{\ f\ }
y=f(x)\in B
\xrightarrow{\ \text{solve }B\ }
z
\xrightarrow{\ g\ }
w
\]

Here:

- \(f\) is the input transformation.
- \(z\) is the answer or solution of instance \(y\).
- \(g\) is the mapping of the result back to the original problem.
- \(w\) is the answer or solution to return for instance \(x\).

For decision problems, the result is usually just YES or NO. For search or optimization problems, the result can be a structure such as a vertex set, a path, a variable assignment, or an execution schedule. Step \(g\) plays a particularly important role in problems that require returning a concrete witness.

## 2. Two core conditions of a valid reduction

A reduction must guarantee two groups of properties.

### 2.1. Preserving the answer

For decision problems, the condition usually takes the form:

\[
x\in A\iff f(x)\in B
\]

That is, the original instance has a YES answer if and only if the transformed instance has a YES answer.

If only one direction holds, for instance:

\[
x\in A\Rightarrow f(x)\in B
\]

then a YES answer can appear in the target problem without corresponding to a YES answer in the original problem. In that case, solver \(B\) is not sufficient to decide \(A\).

For search problems, one must ensure that a solution of \(B\) can be converted into a valid solution of \(A\). For optimization problems, one must also determine the relationship between the objective values of the two solutions.

### 2.2. Transformation and result mapping have controlled cost

Both functions \(f\) and \(g\) must be computable by algorithms with appropriate running time. In polynomial-time reductions, both steps need to run in polynomial time in the size of the original instance.

One cannot merely state that a mapping exists mathematically. If computing \(f(x)\) requires trying all \(2^n\) possibilities, that transformation may already take exponential time and can no longer help prove a polynomial-time algorithm for the original problem.

Similarly, if solver \(B\) returns a very large structure and converting that structure back to a solution of \(A\) takes time exceeding the allowed bound, the cost of the final step must be added in.

## 3. Input size after transformation

Let \(n=|x|\) be the encoding length of the original instance and:

\[
m=|f(x)|
\]

be the encoding length of the target instance. The running time of solver \(B\) depends on \(m\), not necessarily directly on \(n\).

Suppose:

\[
T_f(n)=\text{time to construct }f(x)
\]

\[
T_B(m)=\text{time to solve target instance of size }m
\]

\[
T_g(n,m)=\text{time to map solution back to the original problem}
\]

When solver \(B\) runs once and returns a convertible result, the total time is bounded by:

\[
\boxed{
T_A(n)\leq
T_f(n)+T_B(m)+T_g(n,m)+O(1)
}
\]

If the target instance has size:

\[
m\leq p(n)
\]

for a polynomial \(p\), and all of \(T_f,T_g,T_B\) are polynomial in their respective input sizes, the constructed algorithm for \(A\) still runs in polynomial time.

### 3.1. Do not replace \(m\) with \(n\) arbitrarily

Suppose solver \(B\) has running time:

\[
T_B(m)=O(m^3)
\]

If the transformation produces \(m=O(n^2)\), then:

\[
T_B(m)=O((n^2)^3)=O(n^6)
\]

One cannot conclude the solver takes only \(O(n^3)\) in the original size.

Conversely, if \(m=O(n)\), the solver keeps an \(O(n^3)\) bound. Tracking the post-transformation size avoids underestimating the time exponent.

## 4. Analyzing size blow-up

Size blow-up describes how much larger the target instance is compared to the original instance.

Some cases:

| Post-transformation size | Meaning |
|---|---|
| \(m=O(n)\) | Linear growth |
| \(m=O(n\log n)\) | Near-linear growth |
| \(m=O(n^2)\) | Quadratic polynomial growth |
| \(m=2^{O(n)}\) | Exponential growth |

Polynomial-time reductions allow polynomial growth. If the target instance length is exponential in \(n\), an algorithm polynomial in \(m\) can become exponential in \(n\).

### 4.1. Size is encoding length

The number of objects does not always equal the input length. A graph with \(V\) vertices and \(E\) edges requires encoding vertex labels, adjacency lists, or an adjacency matrix. An integer \(K\) written in binary requires only \(O(\log K)\) bits, even though its numerical value is \(K\).

When a transformation alters numeric parameters, one must distinguish:

- The value of the parameter.
- The number of bits needed to represent the parameter.
- The number of objects created from that parameter.

For instance, creating \(K\) vertices from a binary-encoded parameter \(K\) can take time proportional to \(K\), while the input length is only \(O(\log K)\). If \(K\) can be very large relative to the encoding length, the instance-creation step does not necessarily run in polynomial time in the input.

## 5. Cost of mapping the result back to the original problem

After solving instance \(f(x)\), the algorithm needs to answer the original problem. This mapping step may include:

- Reading the solution of the target problem.
- Mapping vertices, edges, variables, or indices back to original objects.
- Adding auxiliary elements or structures.
- Verifying whether the resulting solution satisfies the constraints of the original problem.
- Encoding the result in the required output format.

If the target solution has \(s\) elements, iterating over and mapping each element usually requires at least \(O(s)\) time. If a new structure must be built or the result sorted, the cost can be higher.

### 5.1. Lower bound from output size

If the output needs to contain \(s\) elements or \(L\) bits, merely writing the output already requires:

\[
\Omega(s)
\quad\text{or}\quad
\Omega(L)
\]

under the corresponding operation model or bit model.

Therefore, one cannot claim the result-mapping step is \(O(1)\) if it must output a set of thousands of elements. When the result is merely YES/NO, the output cost can be constant, though one must still count the cost of reading and interpreting a witness if the algorithm needs it.

## 6. Example: Reducing Independent Set to Vertex Cover

Consider the **Independent Set** problem:

- Input is an undirected graph \(G=(V,E)\) and an integer \(k\).
- Ask whether there exists an independent vertex set \(S\subseteq V\) with \(|S|\geq k\).
- An independent set is a set that does not simultaneously contain both endpoints of any edge.

Consider the **Vertex Cover** problem:

- Input is a graph \(G=(V,E)\) and an integer \(b\).
- Ask whether there exists a vertex cover \(C\subseteq V\) with \(|C|\leq b\).
- A vertex cover must contain at least one endpoint of every edge.

Set:

\[
b=|V|-k
\]

Input transformation:

\[
f(G,k)=(G,|V|-k)
\]

The graph is kept unchanged; only the vertex-count threshold is changed.

### 6.1. Equivalence proof

For a set \(S\subseteq V\), let:

\[
C=V\setminus S
\]

We prove:

\[
S\text{ is an independent set}
\iff
C\text{ is a vertex cover}
\]

**Forward direction:** Suppose \(S\) is independent. For every edge \((u,v)\in E\), we cannot have both \(u,v\in S\). Thus at least one of the two endpoints lies outside \(S\), i.e., in \(C\). Hence \(C\) covers every edge.

**Reverse direction:** Suppose \(C\) is a vertex cover and let \(S=V\setminus C\). If there were an edge with both endpoints in \(S\), that edge would have no endpoint in \(C\), contradicting the assumption that \(C\) covers every edge. Thus \(S\) is independent.

The two sets are complements, so:

\[
|S|=|V|-|C|
\]

Hence:

\[
|S|\geq k
\iff
|C|\leq |V|-k=b
\]

It follows that:

\[
(G,k)\in\text{Independent Set}
\iff
(G,|V|-k)\in\text{Vertex Cover}
\]

### 6.2. Cost of transforming the input

If the graph is kept by reference, the transformation only needs to compute \(b=|V|-k\), whose arithmetic cost depends on the representation length of the parameters.

If the graph must be copied into an independent structure, the cost is:

\[
T_f=O(|V|+|E|)
\]

in the operation model on adjacency lists or edge lists.

The graph size does not increase in number of vertices or edges. The new parameter \(b\) has an encoding length of the same order as the input parameters.

### 6.3. Cost of mapping the solution

Suppose the Vertex Cover solver returns the set \(C\). We construct:

\[
S=V\setminus C
\]

We can mark vertices in \(C\) using a Boolean array and then scan the vertices of \(V\) to output those not marked. Cost:

\[
T_g=O(|V|+|C|)
=O(|V|)
\]

With a Vertex Cover solver taking time \(T_{VC}(|V|,|E|)\), the algorithm solving Independent Set has total time:

\[
T_{IS}
=O(|V|+|E|)
+T_{VC}(|V|,|E|)
+O(|V|)
\]

If the Vertex Cover solver runs in polynomial time, the constructed algorithm for Independent Set also runs in polynomial time.

## 7. Example with size growth: Reducing 3SAT to CLIQUE

This example illustrates that the target instance can be significantly larger and the solution-mapping step needs to be analyzed.

Given a 3-CNF formula with \(r\) clauses, each clause consisting of three literals. We construct a graph:

1. For each literal occurrence in each clause, create a vertex. There are at most \(3r\) vertices.
2. Do not connect two vertices belonging to the same clause.
3. Connect two vertices belonging to different clauses if the two corresponding literals do not contradict each other, i.e., are not a variable and the negation of that same variable.
4. Set the target clique parameter equal to \(r\).

The input to CLIQUE is the graph \(H\) and the integer \(r\).

### 7.1. Why does the transformation preserve the answer?

If the 3SAT formula is satisfiable, each clause has at least one true literal. Pick one true literal from each clause. The chosen literals cannot contain a contradictory pair, because a variable cannot be simultaneously true and false in the same assignment. Therefore, every pair of chosen vertices in different clauses has an edge. We obtain a clique of size \(r\).

Conversely, if the graph has a clique of size \(r\), the clique cannot contain two vertices from the same clause because there is no edge between them. Since there are \(r\) clauses and \(r\) vertices, the clique selects exactly one literal from each clause. The selected literals are pairwise non-contradictory, so variables can be assigned values to make all selected literals true. Then every clause has at least one true literal and the formula is satisfied.

Therefore:

\[
\varphi\in3SAT
\iff
(H,r)\in CLIQUE
\]

### 7.2. Cost and size of the target instance

The graph has:

\[
|V(H)|\leq3r
\]

The number of vertex pairs to check when creating edges is \(O(r^2)\). A direct implementation takes time:

\[
T_f=O(r^2)
\]

and the number of edges also does not exceed \(O(r^2)\). Thus the graph size is polynomial in the number of clauses. If counting the bit length of vertex-label and edge encodings, there is an additional logarithmic factor for indices, which remains polynomial.

### 7.3. Mapping a clique back to a satisfying assignment

Suppose the CLIQUE solver returns a clique \(K\) of size \(r\). We iterate over the vertices in \(K\), read the corresponding literal, and assign variables:

- If literal \(x_i\) is chosen, set \(x_i=\text{true}\).
- If literal \(\neg x_i\) is chosen, set \(x_i=\text{false}\).
- Variables not appearing in the chosen literals can be assigned arbitrarily.

Since the clique contains no contradictory literal pairs, the assignments do not conflict. Iterating over \(r\) vertices and creating the assignment for the variables has cost linear in the number of chosen literals plus the number of variables:

\[
T_g=O(r+v)
\]

where \(v\) is the number of variables in the formula.

The example shows that not only the time to solve CLIQUE, but also the cost of constructing the graph and recovering the assignment must be accounted for.

## 8. Total time of an algorithm using a reduction

For a reduction that runs the target solver exactly once:

\[
T_A(n)
=T_f(n)+T_B(m)+T_g(n,m)
\]

If the steps involve additional costs for reading input, allocating memory, or writing output, they must be added according to the model under consideration.

Suppose:

\[
T_f(n)=O(n^a),\quad
m=O(n^b),\quad
T_B(m)=O(m^c),\quad
T_g(n,m)=O(n^d+m^e)
\]

then:

\[
T_A(n)=
O(n^a+n^{bc}+n^d+n^{be})
\]

and the overall degree is the largest exponent among the components.

### 8.1. Degree calculation example

Suppose:

- Input transformation takes \(O(n^2)\).
- Target size \(m=O(n^2)\).
- Target solver takes \(O(m^3)\).
- Mapping result back takes \(O(n^2)\).

Then:

\[
T_A(n)=O(n^2+(n^2)^3+n^2)
=O(n^6)
\]

The target solver cost dominates the total time. The transformation step and result-mapping step must still be recorded, even though in this example they have lower degree.

## 9. Decision, search, and optimization reductions

### 9.1. Decision reductions

For decision problems, we only need to preserve the YES/NO answer:

\[
x\in A\iff f(x)\in B
\]

After solving \(B\), the answer can be returned directly or flipped according to a proved rule. If no concrete witness is needed, the result-mapping step can take just \(O(1)\).

### 9.2. Search reductions

For search problems, the target problem returns a witness or structure. We need a function \(g\) that converts that witness into a valid solution for the original input:

\[
z\in Sol_B(f(x))
\Rightarrow
g(x,z)\in Sol_A(x)
\]

This condition must hold for every valid solution that solver \(B\) can return, unless the reduction explicitly specifies that the solver must choose a particular form of solution.

### 9.3. Optimization reductions

For optimization problems, merely preserving the existence of solutions is insufficient. One must examine whether and by what formula the objective value is preserved or transformed:

\[
OPT_A(x)=h(OPT_B(f(x)))
\]

In the Independent Set and Vertex Cover example:

\[
\alpha(G)+\tau(G)=|V|
\]

where \(\alpha(G)\) is the size of a maximum independent set and \(\tau(G)\) is the size of a minimum vertex cover.

Therefore:

\[
\alpha(G)=|V|-\tau(G)
\]

An optimal solution of one problem converts to an optimal solution of the other problem by taking the complement.

## 10. Do reductions preserve approximation quality?

A reduction valid for exact solutions does not automatically preserve the quality of approximate solutions.

Suppose the target problem is minimization and the solver returns a solution with value at most:

\[
\rho\cdot OPT_B
\]

To transfer that solution back to the original problem, one must prove a relationship between the objective value after conversion and the original optimum. If the mapping alters the objective by addition, subtraction, or a nonlinear function, the approximation ratio can change.

An approximation-preserving reduction must clearly state:

- How the original solution is constructed from the target solution.
- How the objective values of the two solutions are related.
- How the optimal bounds of the two problems are related.
- To what extent the ratio or error is preserved.

For instance, Independent Set and Vertex Cover have a complement relation in vertex count, yet approximation ratios for maximization and minimization are not automatically identical. Subtracting from \(|V|\) does not directly preserve the ratio.

## 11. Reductions with multiple solver calls

Not every reduction calls solver \(B\) exactly once. An algorithm can:

- Create multiple target instances.
- Call solver \(B\) multiple times.
- Use earlier results to decide the next instance.
- Combine answers to construct the final result.

If there are \(q(n)\) calls, where the \(i\)-th instance has size \(m_i\), the total time has the form:

\[
T_A(n)
=T_{\text{setup}}(n)
+\sum_{i=1}^{q(n)}T_B(m_i)
+T_{\text{combine}}(n)
\]

To preserve polynomial time, one needs:

- \(q(n)\) is polynomial.
- Every \(m_i\) is bounded by a polynomial in \(n\).
- The cost of creating each instance and combining answers is polynomial.

This is the model commonly seen in Turing reductions, where the algorithm is allowed to query the target solver multiple times, possibly adaptively. It differs from many-one reductions, which transform once into a single target instance.

## 12. Many-one reductions and Turing reductions

| Property | Many-one (Karp) | Turing |
|---|---|---|
| Number of target instances | One | Possibly many |
| Usage of target solver | One decision answer | Can be called as an oracle multiple times |
| Dependencies between calls | None | Can be adaptive |
| Polynomial preservation | Single transformation and polynomial size | Number of calls, each query's size, and processing are all polynomial |

For a many-one reduction of decision problems, a function \(f\) must be computable in polynomial time and satisfy:

\[
x\in A\iff f(x)\in B
\]

For a Turing reduction, the algorithm solving \(A\) is allowed to make multiple queries to solver \(B\). When analyzing time, one must not only count the number of queries; one must add the time to solve each query and the cost of creating and processing them.

## 13. Correctness of the solution-mapping step

A common error is proving that if the original problem has a solution then the target problem has a solution, without proving that an arbitrary solution returned by the target solver can be mapped back.

For search problems, one must prove the statement:

\[
\forall z\in Sol_B(f(x)):
\quad g(x,z)\in Sol_A(x)
\]

If we only have:

\[
\exists z\in Sol_B(f(x)):
\quad g(x,z)\in Sol_A(x)
\]

then the target solver might return a different solution that cannot be mapped back.

A good reduction design usually creates a structure such that every valid solution of the target instance contains enough information to recover an original solution.

## 14. Memory cost and intermediate data

Time is not the only quantity to account for. A reduction can create a large target instance, intermediate solutions, or mapping tables.

Let:

- \(M_f(n)\): memory needed when creating the target instance.
- \(M_B(m)\): memory used by the target solver.
- \(M_g(n,m,s)\): memory to convert a solution of size \(s\).

If memory regions are used sequentially and can be freed after each phase, peak memory can be bounded by:

\[
M_A=O(\max(M_f,M_B,M_g))
\]

If the original input, target instance, and target solution must be kept simultaneously, the live memory regions must be summed:

\[
M_A=O(n+m+s+M_B(m))
\]

Depending on implementation, a transformation may use references to original data to avoid copying. However, if the target solver needs an independent format or mutates data, the cost of materializing the structure must still be counted.

## 15. I/O cost and encoding

In the I/O model, data is transferred between external memory and internal memory in blocks. A reduction that produces a large target instance can require many writes and reads, even when the CPU operation count is low.

When evaluating:

- Count the number of bytes or blocks to write to create the target instance.
- Count the cost of reading the target instance into the solver.
- Check whether the solver can work in streaming mode or access by reference.
- Count the intermediate solution size and output-writing cost.
- Avoid creating full copies if a lazy representation can be used while keeping exact semantics.

A reduction that is polynomial in operation count may still be unsuitable for an I/O-bound system if it inflates the data by a very large factor. One must distinguish theoretical polynomial guarantees from implementation efficiency.

## 16. Empirical measurement of reduction cost

If implementing an algorithm via reduction, one should measure components separately:

1. Input parsing time.
2. Target instance construction time.
3. Target instance size in number of objects and bytes.
4. Target solver running time.
5. Size of the solution returned by the solver.
6. Time to map the solution back to the original problem.
7. Time to verify the final result.
8. Peak memory and number of I/O bytes.

Measuring total time is necessary for end-user evaluation, yet measuring each phase helps locate where the cost lies. A very fast target solver may not yield a fast original algorithm if instance creation or solution mapping takes most of the time.

One should test multiple input sizes and record the relationship between \(n\) and \(m\). If \(m\) grows nearly as \(n^2\), plotting time only against \(n\) can obscure why the target solver slows down.

## 17. Procedure for analyzing a reduction

When evaluating a reduction, follow these steps:

1. Identify the original problem \(A\) and target problem \(B\).
2. State the reduction type: decision, search, optimization, many-one, or Turing.
3. Define the input transformation function \(f\).
4. Prove \(f\) preserves the required answer or solution structure.
5. Compute the time to construct \(f(x)\).
6. Compute the encoding size \(m=|f(x)|\) in terms of \(n=|x|\).
7. Determine the number of target solver calls and the size of each query.
8. Define the result-mapping function \(g\).
9. Prove that every valid result of \(B\) is converted into a valid result of \(A\).
10. Compute the time and memory of the mapping step.
11. Sum all components to obtain an overall bound.
12. If it is an approximation problem, separately prove the solution-quality relationship.

A reduction can only be used to draw complexity conclusions after both correctness and full execution costs have been established.

## 18. Common mistakes

- **Proving only YES/NO equivalence while ignoring transformation cost.** A transformation can cost more time than the target solver.
- **Not accounting for target instance size.** Solver time \(O(m^3)\) must be rewritten in terms of \(n\).
- **Omitting the solution-mapping step.** Search problems need to return an original witness, not just an abstract answer.
- **Proving there exists one target solution that can be mapped.** The solver might return another valid solution; one must ensure every solution it can return can be mapped, or specify how to select.
- **Confusing parameter value with encoding length.** Creating \(K\) objects from a binary-encoded number \(K\) can take exponential time in the bit count of \(K\).
- **Assuming polynomial-time reduction only requires a polynomial-time target solver.** Transformation, size growth, and result mapping must also be polynomial.
- **Counting query count without summing query sizes.** Each oracle call can have a different cost.
- **Assuming exact reductions preserve approximation ratios.** Objective value relationships must be proved separately.
- **Ignoring intermediate memory.** The target instance and solution may coexist with original data.
- **Using CPU time to represent the entire cost.** Instance creation, file writing, and I/O can dominate actual time.

## 19. Self-practice exercises

**Exercise 1.** A reduction transforms an input of size \(n\) into a target instance of size \(m=O(n^2)\). The target solver runs in \(O(m^3)\), while both the initial and final transformations run in \(O(n^2)\). Give a bound on the total time in terms of \(n\).

**Answer hint:**

\[
T_A(n)=O(n^2+(n^2)^3+n^2)=O(n^6)
\]

**Exercise 2.** In the reduction from Independent Set to Vertex Cover, if the target solver returns the cover \(C\), how do we construct the independent set? What is the result-mapping cost?

**Answer hint:** Take \(S=V\setminus C\). Use an array marking vertices in \(C\), then scan \(V\) to take the complement. Cost \(O(|V|+|C|)=O(|V|)\).

**Exercise 3.** Why must a search reduction prove that every valid solution of the target problem can be converted back to an original solution?

**Answer hint:** The target solver may return any valid solution. If one only proves that there exists one convertible solution, the actual result returned by the solver might not be convertible. One must ensure the solution mapping applies to all valid solutions under the reduction rules.

**Exercise 4.** A parameter \(K\) is encoded in binary. The transformation creates \(K\) new vertices. Why is this step not necessarily polynomial-time in the input length?

**Answer hint:** The representation length of \(K\) is only \(O(\log K)\), whereas creating \(K\) vertices requires at least \(\Omega(K)\) operations. \(K\) can grow exponentially in the number of input bits, so the instance-creation step may not be polynomial in encoding size.

## Conclusion

A reduction creates an algorithm for the original problem by transforming the input to the target problem, solving the new instance, and mapping the solution back. A proper analysis must sum the costs of all three phases and measure the target solver's time in terms of the post-transformation size \(m\), not just the original size \(n\). For polynomial-time reductions, the transformation, size blow-up, number of solver calls, and solution-recovery step must all be polynomially controlled. For search and optimization problems, one must prove the solution mapping and the objective-value relationship, rather than only preserving YES/NO answers. Only when both correctness and all costs are proved does a reduction support a reliable complexity conclusion.
