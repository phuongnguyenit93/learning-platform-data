# FPT with cost f(k) * n^c where the exponent is independent of k

In many combinatorial problems, the input can be very large while a parameter describing the hard part of the problem is small. For example, we need to find a vertex cover of size at most \(k\) in a graph with millions of vertices. A brute-force algorithm can try every set of at most \(k\) vertices, yet the number of cases grows nearly as \(n^k\). Even for small \(k\), this approach is sometimes still too expensive because the exponent of the input size depends on \(k\).

Parameterized theory seeks to separate those two sources of growth. An algorithm is called **fixed-parameter tractable** (FPT) with respect to parameter \(k\) if its running time has the form:

\[
\boxed{T(n,k)=O(f(k)\,n^c)}
\]

where \(f\) is a function depending only on \(k\), and \(c\) is a constant independent of \(k\) and \(n\). The function \(f(k)\) can grow fast, even exponentially or faster; the deciding condition is that the exponent of the input size remains fixed as \(k\) changes.

This lesson explains how to read FPT formulas, distinguishes FPT from class XP, and shows why the condition “exponent independent of the parameter” is central. The Vertex Cover example demonstrates a branching algorithm in \(O(2^k(n+m))\) time, while \(O(n^k)\) brute force yields only an XP algorithm. We also examine parameter selection, practical cost analysis, multiple parameters, preprocessing, and common mistakes when claiming an algorithm is FPT.

## 1. Parameterized problems

A parameterized problem is typically represented by a pair:

\[
(x,k),
\]

where:

- \(x\) is the main problem data.
- \(k\) is a nonnegative parameter describing an aspect of interest of the input.

The encoding size of the input is denoted as:

\[
N=|x|+\text{encoding cost of parameter }k.
\]

In many examples, \(k\) is an integer encoded alongside the input and \(N\) is the bit-representation length. For a graph \(G=(V,E)\), we often write \(n=|V|\), \(m=|E|\), and use \(n+m\) as a structural size measure. One must state clearly whether \(n\), \(n+m\), or \(N\) is used in the time formula.

Parameters are usually chosen so that their values are small in cases that need to be solved quickly. Some examples:

- Size of the solution sought, such as number of vertices in Vertex Cover.
- Number of variables in a logical formula.
- Treewidth of a graph.
- Number of edges to delete so a graph enters a simple structural class.
- Number of exceptions relative to an easily solvable base case.
- Number of machines, special tasks, or constrained resources in a scheduling model.

A problem can have multiple parameterizations. FPT hardness depends on the chosen parameter, not solely on the problem name.

## 2. Goal of parameterized analysis

Standard analysis measures time in terms of input size \(n\). Parameterized analysis separates out the influence of \(k\):

\[
T(n,k).
\]

We want to know whether growth in \(n\) can be kept polynomial with a fixed exponent, while faster growth is isolated into a function of \(k\).

Example:

\[
T_1(n,k)=2^k n^3
\]

and:

\[
T_2(n,k)=n^k.
\]

In \(T_1\), the exponent of \(n\) is 3, unchanged when \(k\) changes. In \(T_2\), the exponent of \(n\) is \(k\) itself. The two expressions behave differently when the input is large and the parameter grows.

An FPT algorithm can handle large inputs as long as the parameter is small enough for \(f(k)\) to be acceptable. This is the “small parameter, large data” approach: we do not require the entire input to be small, but exploit the fact that the hard part measured by \(k\) is small.

## 3. Definition of class FPT

A parameterized problem is called **FPT with respect to parameter \(k\)** if there exists a deterministic algorithm and a computable function \(f:\mathbb{N}\to\mathbb{N}\), along with a constant \(c\ge0\), such that running time on every input \((x,k)\) is bounded by:

\[
\boxed{T(x,k)\le f(k)\,|x|^c}
\]

or in equivalent asymptotic form:

\[
\boxed{T(n,k)=O(f(k)n^c).}
\]

Important conditions:

1. \(f(k)\) depends only on parameter \(k\).
2. \(c\) is a fixed constant, independent of \(k\).
3. \(c\) is also independent of input size.
4. Function \(f\) must be computable; an uncomputable computation cannot be hidden inside \(f\).
5. The bound must hold uniformly across parameter values, with hidden constants not making the exponent of \(n\) depend on \(k\).

We call \(f(k)\) the **parameter function** or parameter-dependent cost component. The \(n^c\) part is the polynomial part in data size.

### 3.1. Fixed exponent is the central condition

Suppose there are two algorithms:

\[
T_A(n,k)=O(3^k n^2)
\]

and:

\[
T_B(n,k)=O(n^{k+2}).
\]

Algorithm A is FPT because we can pick \(f(k)=3^k\) and \(c=2\). Algorithm B is not proven FPT from this expression because the exponent \(k+2\) depends on the parameter.

One must not treat \(k\) as a constant merely because it is usually small in practical data. In the definition of FPT, \(k\) remains part of the input and can grow; the fixed-exponent condition must hold for the entire family of inputs.

## 4. How large can the function f(k) be?

The FPT definition does not require \(f(k)\) to be polynomial. Some common forms:

| Parameter function | Time example | Can it be FPT? |
|---|---|---|
| \(k^3\) | \(k^3n^2\) | Yes |
| \(2^k\) | \(2^kn^3\) | Yes |
| \(k!\) | \(k!n^2\) | Yes |
| \(2^{k^2}\) | \(2^{k^2}n\) | Yes |
| \(2^{2^k}\) | \(2^{2^k}n^2\) | Still can be FPT by definition |

This may seem broad, yet it is intentional. FPT theory classifies dependence on input size and parameter; it does not by itself claim an algorithm is practically fast for every value of \(k\).

For example, \(2^{2^k}n^2\) has the exponent of \(n\) fixed at 2, so it is an FPT bound. Yet if \(k=20\), \(2^{2^{20}}\) alone is already far too large to use. An algorithm that is FPT in theory can still be impractical.

## 5. Why must the exponent not depend on k?

Consider the running time:

\[
T(n,k)=n^k.
\]

For each fixed value of \(k\), this is a polynomial in \(n\). However, as \(k\) grows, the polynomial degree also grows. There exists no fixed exponent \(c\) usable for all \(k\) in this expression.

Meanwhile:

\[
T(n,k)=2^k n^3
\]

has exponent \(3\) for all \(k\). The parameter-dependent part is separated out into \(2^k\).

This difference is not merely notational. It determines how the algorithm scales when data grows:

- For FPT, holding \(k\) fixed, the \(n\)-part grows as the same polynomial for all \(k\).
- For \(n^k\), as \(k\) grows, the growth rate in \(n\) also changes.
- For large data, a small change in the exponent can increase cost by many orders of magnitude.

## 6. Distinguishing FPT and XP

Class **XP** consists of problems having an algorithm running in time:

\[
\boxed{T(n,k)=n^{g(k)}}
\]

or more generally:

\[
T(n,k)=f(k)n^{g(k)},
\]

where \(g(k)\) is a function of the parameter. For each fixed \(k\), the algorithm runs in polynomial time in \(n\), yet the polynomial degree can vary with \(k\).

FPT requires:

\[
T(n,k)=f(k)n^c
\]

with fixed \(c\). Therefore:

\[
\boxed{FPT\subseteq XP.}
\]

It is unknown whether the two classes are equal; in parameterized theory, FPT is believed to be strictly smaller than XP.

### 6.1. Brute-force example is XP

Consider the problem of finding a set of at most \(k\) elements out of \(n\) elements. Brute force tries every subset of size \(0,1,\ldots,k\):

\[
\sum_{i=0}^{k}\binom{n}{i}\le(k+1)n^k.
\]

After checking each set in polynomial time, time has the form:

\[
O((k+1)n^k\operatorname{poly}(n)).
\]

The \(k+1\) part can be absorbed into the parameter function, yet the exponent \(k\) of \(n\) still depends on the parameter. This is XP form, not yet an FPT bound.

### 6.2. Comparison table

| Property | FPT | XP |
|---|---|---|
| Typical time form | \(f(k)n^c\) | \(f(k)n^{g(k)}\) |
| Exponent of \(n\) | Constant independent of \(k\) | May depend on \(k\) |
| For each fixed \(k\) | Polynomial in \(n\) | Polynomial in \(n\) |
| Stronger requirement | Yes | No |
| Brute-force \(n^k\) | Insufficient to conclude FPT | Belongs to XP |

## 7. Main example: Vertex Cover parameterized by k

Given an undirected graph \(G=(V,E)\) and an integer \(k\). The **k-Vertex Cover** problem asks whether there exists a set \(S\subseteq V\), \(|S|\le k\), such that every edge has at least one endpoint in \(S\).

The parameter is \(k\), the maximum size of the vertex cover sought. The graph can be very large while \(k\) is small.

We will construct a branching algorithm with running time:

\[
\boxed{O(2^k(n+m))}
\]

with \(n=|V|\) and \(m=|E|\). This is FPT because the exponent of graph size is constant.

## 8. Idea of branching on an edge

Choose any edge \((u,v)\in E\). Every valid vertex cover must contain at least one of the two endpoints \(u\) or \(v\), because if neither is chosen, the edge \((u,v)\) is uncovered.

We have two branches:

1. Pick \(u\) into the cover, delete \(u\) and all edges incident to \(u\), reduce budget to \(k-1\).
2. Pick \(v\) into the cover, delete \(v\) and all edges incident to \(v\), reduce budget to \(k-1\).

If either branch finds a solution, the original input is YES. If both branches fail, no vertex cover of size at most \(k\) exists.

## 9. Pseudocode

~~~text
VERTEX-COVER(G, k):
    if k < 0:
        return NO

    if E(G) is empty:
        return YES

    if k == 0:
        return NO

    choose any edge (u, v) in E(G)

    G1 = G after selecting u and deleting u and its incident edges
    if VERTEX-COVER(G1, k - 1) == YES:
        return YES

    G2 = G after selecting v and deleting v and its incident edges
    if VERTEX-COVER(G2, k - 1) == YES:
        return YES

    return NO
~~~

In an implementation, we either track the chosen vertices or simply return a YES/NO decision. If outputting the cover is desired, each branch can carry the list of chosen vertices.

## 10. Correctness proof of branching

We prove by induction on \(k\).

### Base cases

- If \(k<0\), the algorithm returns NO before checking other conditions, because the branch has chosen more vertices than allowed.
- If \(k\ge0\) and the graph has no edges left, the empty set covers all remaining edges; returning YES is correct.
- If edges remain yet \(k=0\), no more vertices can be selected, so the remaining edge is uncovered; returning NO is correct.

### Inductive step

Assume the algorithm is correct for all budgets smaller than \(k\). Pick edge \((u,v)\).

**If the algorithm returns YES:** one branch found a cover for the graph after picking \(u\) or \(v\), using at most \(k-1\) vertices. Adding the chosen vertex to that set produces a set of size at most \(k\). Every edge incident to the chosen vertex is covered by it; remaining edges are covered by the subproblem solution. Thus, the original graph has a vertex cover of size at most \(k\).

**If the original graph has a vertex cover \(S\) of size at most \(k\):** since \((u,v)\) is an edge, \(S\) must contain \(u\) or \(v\). If \(u\in S\), after picking \(u\) and deleting edges incident to \(u\), the set \(S\setminus\{u\}\) covers all remaining edges and has size at most \(k-1\). By the inductive hypothesis, the branch picking \(u\) will return YES. A similar argument holds if \(v\in S\). Thus, at least one branch must succeed.

Both directions prove that the algorithm returns YES if and only if a vertex cover of size at most \(k\) exists.

## 11. Analyzing the number of nodes in the recursion tree

At each step, the algorithm creates at most two branches and decreases \(k\) by 1. The depth of the recursion tree does not exceed \(k\).

At depth \(i\), the maximum number of nodes is:

\[
2^i.
\]

Total number of nodes in the tree:

\[
\sum_{i=0}^{k}2^i
=2^{k+1}-1
=O(2^k).
\]

If each recursive node processes the graph in \(O(n+m)\) time, total time is:

\[
\boxed{T(n,k)=O(2^k(n+m)).}
\]

Written in terms of input size \(N=O(n+m)\):

\[
T(N,k)=O(2^kN).
\]

We choose \(f(k)=2^k\) and \(c=1\). The exponent of \(N\) does not depend on \(k\), so the algorithm is FPT with respect to the vertex cover size parameter.

### 11.1. Implementation improvements

If copying the entire graph at each recursive node, the per-node cost can be \(O(n+m)\). This is still the FPT bound just proven.

One can use a data structure that mutates state and undoes changes (backtracking), adjacency lists, and marker flags to reduce practical cost. These optimizations can improve constants or per-node cost, yet do not change why the algorithm belongs to FPT.

## 12. Why is subset brute force not enough?

A direct solution tries every set \(S\subseteq V\) of size at most \(k\), then checks whether every edge is covered.

Number of sets to examine:

\[
\sum_{i=0}^{k}\binom{n}{i}.
\]

For \(k\le n\), we have the simple bound:

\[
\sum_{i=0}^{k}\binom{n}{i}
\le(k+1)n^k.
\]

Each set can be checked in \(O(n+m)\), so:

\[
T(n,k)=O((k+1)n^k(n+m)).
\]

This is an XP algorithm. The exponent \(k\) of \(n\) grows with the parameter.

Comparison:

| Method | Typical time | Classification |
|---|---|---|
| Try every subset of size at most \(k\) | \(O((k+1)n^k(n+m))\) | XP |
| Branching on an edge | \(O(2^k(n+m))\) | FPT |

For \(k=5\), both may run on moderate graphs. Yet as \(k\) grows, \(n^k\) makes cost heavily dependent on graph size, while \(2^k n\) keeps the graph-size part linear.

## 13. A general FPT form

The definition does not require the parameter function to be \(2^k\). For example, the following running times all have FPT form:

\[
O(k^4n^3),
\]

\[
O(5^k n^2),
\]

\[
O(k!\,(n+m)^4),
\]

\[
O(2^{k^2}N).
\]

In each case, we can separate the \(k\)-only part into \(f(k)\), and the data part has a fixed exponent.

Conversely, the expressions:

\[
O(n^{k+1}),\qquad
O(n^{2k}),\qquad
O(k^n)
\]

do not by themselves give an FPT bound in \(k\). The expression \(k^n\) even has its exponent depending on input size; in general it does not have the form \(f(k)n^c\) with fixed \(c\).

One cannot conclude that a problem is definitely not FPT solely from a coarse analysis whose exponent depends on \(k\). Another better algorithm may exist. The right conclusion is: **the bound under consideration does not yet prove FPT.**

## 14. Parameters are not always solution size

In Vertex Cover, \(k\) is a bound on solution size. Yet many problems use structural parameters:

- Treewidth \(t\) of a graph.
- Number of vertices to delete so a graph belongs to a simple class.
- Number of allowed colors.
- Number of special variables or constraints.
- Deviation from a standard structure.

For example, some graph problems have dynamic programming algorithms over a tree decomposition running in time:

\[
O(f(t)n^c),
\]

where \(t\) is treewidth. If the exponent \(c\) does not depend on \(t\), the algorithm is FPT in treewidth.

A graph can have very many vertices yet small treewidth, so this structural parameter can be useful even when solution size is not small.

## 15. Choosing a suitable parameter

A good parameter should reflect the hard part of the problem and usually be small on practical inputs of interest.

When selecting a parameter, check:

1. Is the parameter clearly computable from the input?
2. Is its value typically small in the application domain?
3. Can the algorithm exploit the structure measured by the parameter?
4. Does \(f(k)\) grow too fast relative to practical values of \(k\)?
5. Does computing the parameter or supporting structure take significant time?

A parameter with small value that does not help reduce complexity may not be useful. Conversely, treewidth may not be as intuitive as vertex count, yet it enables many FPT dynamic programming algorithms.

## 16. FPT is a uniform guarantee

An important point of the definition is the existence of a single algorithm along with fixed constants applying to all values of \(k\). One cannot build a separate algorithm for each \(k\) and treat each such algorithm as proof of FPT without a uniform bound.

For example:

\[
T(n,k)\le 7\cdot 2^k n^3+12n^2
\]

can be bounded by:

\[
O(2^k n^3)
\]

because the exponent 3 is fixed.

However:

\[
T(n,k)=n^k
\]

cannot be written as \(f(k)n^c\) for a fixed \(c\) merely by putting \(n^{k-c}\) into \(f(k)\), because that part still depends on \(n\), not only on \(k\).

This is a useful sanity check when reading an FPT proof: every factor placed into \(f(k)\) must truly depend only on the parameter.

## 17. Multiple parameters

A problem can have a parameter vector:

\[
\mathbf{k}=(k_1,k_2,\ldots,k_r).
\]

An FPT algorithm with respect to a parameter vector has running time:

\[
T(N,\mathbf{k})
=f(k_1,\ldots,k_r)N^c,
\]

where \(c\) is a constant independent of all parameters.

For example, an algorithm may depend on both exception count \(k_1\) and treewidth \(k_2\). When evaluating, state clearly which parameter the algorithm is FPT in. An algorithm FPT in \(k_1+k_2\) is also FPT in that vector, yet does not automatically show it is FPT when considering only one parameter alone.

If replacing the vector by a sum parameter \(K=k_1+\cdots+k_r\), the function \(f(K)\) can absorb all dependence on components. However, choosing the sum parameter can make the parameter value larger and affect practicality.

## 18. FPT and preprocessing

Many FPT algorithms have two phases:

1. Preprocessing to reduce the input or find favorable structure.
2. Solving the remainder using a parameter-dependent algorithm.

If preprocessing runs in polynomial time in \(N\), and the second part runs in \(f(k)N^c\), total time still has FPT form after choosing suitable constants and parameter function.

A related concept is **kernelization**. This is a polynomial-time algorithm transforming input \((x,k)\) into an equivalent input \((x',k')\), such that output size is bounded by a function depending only on \(k\):

\[
|x'|+k'\le g(k).
\]

If \(g(k)\) is polynomial in \(k\), we have a polynomial kernel. Kernelization is a way to prove or implement FPT: reduce a large input to a core whose size depends only on the parameter, then solve the core.

Not every FPT algorithm requires a polynomial kernel. A kernel can have a very large size \(g(k)\) yet still be finite in terms of the parameter; and an FPT algorithm can achieve the bound directly without forming an explicit kernel.

## 19. Memory cost

The FPT definition usually speaks of running time, yet we should also analyze memory:

\[
S(N,k).
\]

In the Vertex Cover branching algorithm:

- Recursion depth does not exceed \(k\).
- If saving state at each level, auxiliary memory can grow as \(O(k)\) times state cost.
- If copying the entire graph at each level, simultaneous memory can be \(O(k(n+m))\).
- If mutating state in place and undoing, auxiliary memory can be reduced, depending on data structures.

An algorithm with FPT time yet excessive memory in \(f(k)\) can still be hard to deploy. When reporting an algorithm, state time bounds and memory bounds separately.

## 20. Practical cost of f(k)

Two algorithms can both be FPT yet differ greatly:

\[
T_1=2^kN^2,\qquad
T_2=2^{k^2}N.
\]

The second algorithm has a lower data exponent, yet its parameter part grows much faster. For tiny \(k\), it can be good; for larger \(k\), it can become infeasible.

When evaluating empirically, record:

- Maximum parameter value tested.
- Corresponding input size.
- Preprocessing time and solving time separately.
- Peak memory.
- Number of search nodes or dynamic states.
- Implementation constants and branching rules.

One should not simply write “the algorithm is FPT so it runs fast.” FPT is an asymptotic classification; practical performance depends on \(f(k)\), constants, data, and implementation.

## 21. Reading and proving an FPT bound

When given a time expression, perform:

1. Identify input size \(N\).
2. Identify parameter \(k\).
3. Find factors depending only on \(k\).
4. Find the exponent of \(N\).
5. Check whether the exponent stays fixed as \(k\) varies.
6. Check whether the parameter function is computable.
7. Check whether omitted costs could make the exponent depend on \(k\).
8. Conclude FPT, XP, or “insufficient information.”

Example:

\[
T(N,k)=O(4^k k^3N^2+N^4).
\]

Because \(k^3\le f(k)\) and \(N^4\) can also be absorbed by choosing \(f(k)\ge1\), we have:

\[
T(N,k)=O((4^kk^3+1)N^4).
\]

Therefore, the algorithm is FPT with \(c=4\).

Conversely:

\[
T(N,k)=O(N^{k}+k^2N)
\]

does not give an FPT bound from the stated expression. The term \(N^k\) has an exponent depending on \(k\). It may belong to XP, yet one must inspect the full algorithm and input definition.

## 22. Some ways to design FPT algorithms

Many techniques can produce \(f(k)N^c\) time:

### 22.1. Bounded search tree

Branch on a forced choice while reducing the parameter in each branch. If depth is bounded by \(k\) and branching factor per node is a constant \(b\), node count can be bounded by:

\[
1+b+b^2+\cdots+b^k=O(b^k).
\]

If each node is processed in polynomial time with a fixed exponent, an FPT algorithm is obtained.

### 22.2. Dynamic programming over structural parameters

When a structure has a decomposition with state count depending on \(k\), we can store a state table of size \(f(k)\) at each position or node of the decomposition. If the number of positions is polynomial in \(N\), time usually has the form:

\[
f(k)N^c.
\]

### 22.3. Kernelization

Reduce the input to a size depending only on \(k\), then solve the small part. Preprocessing must run in polynomial time and preserve the answer.

### 22.4. Algorithms parameterized by structure

Exploit a parameter such as treewidth, pathwidth, or number of special vertices to bound the number of states to consider.

Techniques can be combined. For example, preprocessing produces a kernel, and then a branching algorithm solves the kernel.

## 23. What happens when the parameter is large?

If \(k\) grows with \(N\), the function \(f(k)\) can make an FPT algorithm slow. For example:

\[
2^kN^2
\]

becomes exponential time in \(N\) if \(k=\Theta(N)\).

This does not contradict being FPT. FPT does not require polynomial time when the parameter can be as large as the input size; it separates parameter-dependent cost to exploit small-\(k\) cases.

An FPT algorithm can be combined with another polynomial algorithm:

- If \(k\) is small, run the FPT algorithm.
- If \(k\) is large yet the input has another structure, use a specialized algorithm.
- If no good method exists, apply resource limits and return an unsolved status within the deadline.

That is an implementation decision and does not change the theoretical definition.

## 24. FPT does not mean polynomial in the entire input

If \(f(k)=2^k\), the time:

\[
O(2^kN^3)
\]

is not a polynomial guarantee in \(N\) for all inputs, because \(k\) can grow with \(N\).

However, when \(k\) is bounded by a constant \(k_0\), we have:

\[
2^k\le2^{k_0},
\]

and time becomes \(O(N^3)\) with a constant depending on \(k_0\). This is what it means for an FPT algorithm to run in polynomial time in data size when the parameter is fixed.

The difference is that the FPT definition provides a uniform bound with a function \(f(k)\), rather than allowing the polynomial degree to vary for each parameter value.

## 25. Distinguishing from polynomial algorithms with parameter-dependent exponent

Suppose we write:

\[
T(N,k)=O(N^{2k+5}).
\]

For every fixed \(k\), this is polynomial in \(N\). Yet there exists no constant \(c\) independent of \(k\) such that:

\[
N^{2k+5}\le f(k)N^c
\]

for all \(N\), if \(f(k)\) may depend only on \(k\). When \(2k+5>c\), the ratio \(N^{2k+5-c}\) grows without bound in \(N\), so it cannot be absorbed into \(f(k)\).

This is the formal way to see why “moving the extra exponent” into the parameter function is impossible. Function \(f(k)\) must not depend on \(N\).

## 26. Some classification examples

Assume \(N\) is input size and \(k\) is the parameter:

| Time | Classification from given bound | Reason |
|---|---|---|
| \(7^kN^2\) | FPT | \(f(k)=7^k,c=2\) |
| \(k!N^5\) | FPT | \(f(k)=k!,c=5\) |
| \(N^{k+3}\) | XP | Exponent depends on \(k\) |
| \(k^N\) | No standard FPT/XP form from this bound | Grows with input size with \(k\)-dependent base |
| \(2^{k^2}N^4+N^7\) | FPT | Can choose \(f(k)=2^{k^2}+1,c=7\) |
| \(N^{\log k}\) | XP for \(k\ge2\) and expression validly interpreted | Exponent depends on \(k\) |
| \(N^3+2^kN\) | FPT | Choose \(f(k)=2^k+1,c=3\) |

The classifications above apply to the written time bound. If an expression is only a loose bound, it may not yet reflect the best possible algorithm.

## 27. Correctness must still be proven separately

An FPT time bound does not prove the algorithm answers correctly. For branching algorithms, one must prove:

- Every valid solution of the original input is represented in at least one branch.
- Every solution returned by the algorithm is actually valid.
- Stopping conditions handle cases properly.
- The parameter decreases or a progress measure decreases at each step to guarantee termination.

In Vertex Cover, edge \((u,v)\) forces every vertex cover to pick \(u\) or \(v\), so two branches are exhaustive. Deleting covered edges preserves the remainder of the problem. That is the correctness basis; the \(2^k\) bound is only the branch-count analysis.

## 28. Limitations and risks when using FPT

- Function \(f(k)\) may be too large for practical parameter values.
- A poorly chosen parameter may be large on most data.
- Cost of finding decompositions, kernels, or auxiliary structures can be substantial.
- A theoretical time bound may ignore large constants and memory costs.
- An algorithm FPT in one parameter is not automatically FPT in another parameter.
- An XP algorithm does not become FPT merely because experiments with small \(k\) run fast.
- An FPT bound for a decision problem does not automatically yield an optimization algorithm with the same cost if solution reconstruction requires extra steps.

When deploying, measure the parameter distribution on real data and determine the range of \(k\) values the algorithm can handle.

## 29. Common pitfalls

- **Assuming \(n^k\) is FPT because \(k\) is usually small.** This is XP form; the exponent of input size depends on \(k\).
- **Assuming \(f(k)\) must be polynomial.** The parameter function can be exponential, factorial, or faster-growing, as long as it depends only on \(k\) and is computable.
- **Letting a hidden exponent depend on \(k\).** Notation \(n^{O(k)}\) is not a standard FPT bound.
- **Putting a factor containing \(n\) into \(f(k)\).** The parameter function must not depend on input size.
- **Treating \(k\) as a constant across the whole problem.** The parameter is part of the input; the algorithm needs a uniform bound for all \(k\).
- **Confusing FPT with polynomial in \(N\).** FPT can have a super-polynomial \(f(k)\) part in \(k\).
- **Concluding an algorithm is practical solely from the FPT label.** Must examine \(f(k)\) values, constants, and memory.
- **Failing to state the parameterization.** The same problem may be FPT in one parameter yet lack a similar guarantee in another.
- **Counting only branches while omitting per-node cost.** Must multiply node count by processing cost at each node.
- **Failing to prove the parameter decreases.** If branching does not reduce the budget or a bounded measure, the search tree may not have depth \(k\).
- **Using an XP bound to claim FPT.** Must reduce the exponent of \(N\) to a constant independent of the parameter.

## 30. Workflow for evaluating whether an algorithm is FPT

When reading or designing a parameterized algorithm, follow this order:

1. Identify input \(x\), encoding size \(N\), and parameter \(k\).
2. State the meaning of the parameter and why it suits the problem.
3. Prove the algorithm is correct and always terminates.
4. Count states, branches, or iterations in terms of \(k\).
5. Compute the cost of processing one state in terms of \(N\).
6. Multiply the two parts to obtain the total bound.
7. Separate the bound into \(f(k)N^c\).
8. Check whether \(c\) is a constant independent of \(k\).
9. Analyze memory and preprocessing cost separately.
10. Evaluate whether \(f(k)\) fits the practical parameter range.

If the bound cannot be separated into this form, we may have proven only XP or lack sufficient information to classify.

## 31. Self-check exercises

**Question 1.** What is the definition of FPT time with respect to parameter \(k\)?

**Answer:** It has the form \(O(f(k)N^c)\), where \(f\) depends only on \(k\), and \(c\) is a constant independent of \(k\) and \(N\).

**Question 2.** Must function \(f(k)\) be polynomial?

**Answer:** No. It can be \(2^k\), \(k!\), or a faster-growing computable function; the condition is that it does not depend on \(N\).

**Question 3.** Why is \(N^k\) usually classified as XP rather than FPT?

**Answer:** Because the exponent of the input size is \(k\), which depends on the parameter. XP allows the exponent to depend on the parameter, whereas FPT requires a fixed exponent.

**Question 4.** How many branches and what maximum depth does the Vertex Cover algorithm branching on an edge have?

**Answer:** It has at most two branches, picking one of the two endpoints of the edge; each branch decreases budget \(k\) by one unit, so depth is at most \(k\).

**Question 5.** Why is running time \(O(2^k(n+m))\) FPT?

**Answer:** Choose \(f(k)=2^k\), \(N=n+m\), \(c=1\). The exponent of graph size does not depend on \(k\).

**Question 6.** Does FPT guarantee an algorithm runs fast when \(k\) is large?

**Answer:** No. \(f(k)\) can grow very quickly; FPT is mainly useful when the parameter is small or moderate in the data to be processed.

**Question 7.** If an algorithm runs in \(O(N^{2k+5})\), can \(N^{2k}\) be placed into \(f(k)\)?

**Answer:** No, because \(f(k)\) must not depend on \(N\). That bound has a parameter-dependent exponent, so it has XP form and does not prove FPT.

---

FPT separates algorithm cost into \(f(k)N^c\), where function \(f\) absorbs parameter growth while the exponent \(c\) of input size must be a constant independent of the parameter. This is what distinguishes FPT from XP: an \(N^k\) algorithm is polynomial when each \(k\) is held fixed yet has no common exponent for all \(k\). The Vertex Cover branching algorithm illustrates achieving FPT via a search tree of at most \(2^k\) nodes and polynomial cost at each node. The FPT label is a guarantee on growth form, not a promise of fast execution for all \(k\); one must analyze the parameter function, per-state cost, memory, and parameter values in real data.
